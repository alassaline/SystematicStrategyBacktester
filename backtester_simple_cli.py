### backtester_full.py
### Beginner-friendly daily backtester (no plots).
### - Hardcoded path to your CSV (SPY) — edit 'HARD_PATHS' if you want more files.
### - Robust CSV loader (encoding + auto date column detection).
### - Strategies: Momentum, Mean Reversion (z-score), MA Crossover.
### - No look-ahead: signals made on day t trade the next day.
### - Outputs: CAGR, Sharpe, InfoRatio (vs equal-weight buy&hold of loaded assets).
##
##import sys, math
##from pathlib import Path
##import numpy as np
##import pandas as pd
##
### =========================
### Hardcoded file paths
### =========================
##HARD_PATHS = [
##    r"C:/Users/alexl/OneDrive/Desktop/Backtest/SPY.csv",
##    # Add more CSVs here if you want, e.g.:
##    # r"C:/Users/alexl/OneDrive/Desktop/Backtest/AAPL.csv",
##]
##
##DEBUG = False  # set True for small debug prints
##
##
### =========================
### Metrics (simple)
### =========================
##def ann_vol(r, n=252) -> float:
##    return float(r.std() * math.sqrt(n))
##
##def sharpe(r, n=252) -> float:
##    v = ann_vol(r, n)
##    return float((r.mean() * n) / v) if v and not np.isnan(v) else np.nan
##
##def cagr(eq, n=252) -> float:
##    if len(eq) < 2:
##        return np.nan
##    total = float(eq.iloc[-1] / eq.iloc[0])
##    years = (len(eq) - 1) / n  # correct year count
##    return total ** (1 / years) - 1 if years > 0 else np.nan
##
##def info_ratio(r, bench, n=252) -> float:
##    ex = r - bench
##    v = ann_vol(ex, n)
##    return float((ex.mean() * n) / v) if v and not np.isnan(v) else np.nan
##
##
### =========================
### Robust CSV loader
### =========================
##def read_csv_robust(path: Path) -> pd.DataFrame:
##    """Read CSV with tolerant encodings, auto-detect date column, return OHLCV indexed by date."""
##    if not path.exists():
##        raise FileNotFoundError(f"File not found: {path}")
##
##    last_err = None
##    enc_used = None
##    for enc in ("utf-8", "utf-8-sig", "latin1"):
##        try:
##            df = pd.read_csv(path, encoding=enc, engine="python")
##            enc_used = enc
##            break
##        except Exception as e:
##            last_err = e
##            df = None
##    if df is None:
##        raise RuntimeError(f"Could not read CSV: {last_err}")
##
##    # Clean headers (strip spaces, remove BOMs in names)
##    df.columns = (
##        df.columns.astype(str)
##        .str.strip()
##        .str.replace("\ufeff", "", regex=False)
##    )
##
##    # If no header recognized (0..N-1), try with header row
##    if df.columns.tolist() == list(range(len(df.columns))):
##        df = pd.read_csv(path, encoding=enc_used, header=0, engine="python")
##        df.columns = (
##            df.columns.astype(str).str.strip().str.replace("\ufeff", "", regex=False)
##        )
##
##    # Find a date-like column
##    date_col = None
##    for cand in df.columns:
##        if cand.lower() in ("date", "datetime", "timestamp"):
##            date_col = cand
##            break
##    if date_col is None:
##        # Try first column as dates
##        first = df.columns[0]
##        if pd.to_datetime(df[first], errors="coerce", infer_datetime_format=True).notna().mean() > 0.8:
##            date_col = first
##        else:
##            # Try any column containing 'date' or 'time'
##            for cand in df.columns:
##                if "date" in cand.lower() or "time" in cand.lower():
##                    date_col = cand
##                    break
##    if date_col is None:
##        raise ValueError(f"Could not find a date column in: {path.name}. Columns: {list(df.columns)}")
##
##    # Parse & index by date
##    df[date_col] = pd.to_datetime(df[date_col], errors="coerce", infer_datetime_format=True)
##    df = df.dropna(subset=[date_col]).set_index(date_col).sort_index()
##
##    # Keep OHLCV if present
##    keep = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in df.columns]
##    if "Close" not in keep:
##        raise ValueError(f"'Close' column not found in {path.name}. Columns present: {list(df.columns)}")
##
##    return df[keep].copy()
##
##
##def manual_load_hardcoded() -> dict:
##    """Load all hardcoded CSV paths; returns dict[ticker] = DataFrame."""
##    data = {}
##    for raw in HARD_PATHS:
##        p = Path(raw)
##        try:
##            df = read_csv_robust(p)
##            data[p.stem] = df
##            print(f"✅ Loaded {p}")
##        except Exception as e:
##            print(f"❌ Skipped {p}: {e}")
##    if not data:
##        sys.exit("No valid CSVs loaded. Check HARD_PATHS.")
##    return data
##
##
### =========================
### Signals (very small/clear)
### =========================
##def sig_momentum(close: pd.Series, lookback: int, threshold: float) -> pd.Series:
##    """Binary momentum: long if lookback return > threshold."""
##    mom = close.pct_change(lookback)
##    return (mom > threshold).astype(float)
##
##def sig_meanrev(close: pd.Series, window: int, z_entry: float) -> pd.Series:
##    """Mean reversion on 1-day returns z-score: long when z <= -z_entry."""
##    r = close.pct_change()
##    mean = r.rolling(window).mean()
##    std = r.rolling(window).std()
##    z = (r - mean) / std
##    return (z <= -abs(z_entry)).astype(float)
##
##def sig_macross(close: pd.Series, fast: int, slow: int, buffer: float) -> pd.Series:
##    """MA cross with small buffer to avoid whipsaws."""
##    if fast >= slow:
##        # keep beginner-friendly: just enforce fast < slow
##        fast, slow = min(fast, slow-1), slow
##        if fast < 1:
##            fast = 1
##    fast_ma = close.rolling(fast).mean()
##    slow_ma = close.rolling(slow).mean()
##    return (fast_ma > slow_ma * (1 + buffer)).astype(float)
##
##
### =========================
### Backtest (simple & safe)
### =========================
##def run_backtest(data: dict, strat: str, params: dict) -> dict:
##    """
##    - Builds close->close daily returns per asset
##    - Builds a binary signal per asset
##    - Shifts the signal by 1 day (trade next day) to avoid look-ahead
##    - Equal-weights among assets with signal ON
##    - Computes portfolio metrics + EW benchmark
##    """
##    # Daily returns panel (close->close)
##    returns = pd.concat({t: df["Close"].pct_change() for t, df in data.items()}, axis=1).dropna()
##    idx = returns.index
##    tickers = list(returns.columns)
##
##    # Signals at day t
##    sig = pd.DataFrame(0.0, index=idx, columns=tickers)
##    for t in tickers:
##        close = data[t]["Close"].reindex(idx)
##        if strat == "momentum":
##            s = sig_momentum(close, params["lookback"], params["threshold"])
##        elif strat == "meanrev":
##            s = sig_meanrev(close, params["window"], params["z_entry"])
##        elif strat == "macross":
##            s = sig_macross(close, params["fast"], params["slow"], params["buffer"])
##        else:
##            raise ValueError("Unknown strat: use 'momentum', 'meanrev', or 'macross'")
##        sig[t] = s.astype(float)
##
##    # **** prevent look-ahead: trade the next bar ****
##    sig = sig.shift(1).fillna(0.0)
##
##    # Equal-weight among ON names (if none ON, all zero)
##    weights = sig.div(sig.sum(axis=1), axis=0).fillna(0.0)
##
##    if DEBUG:
##        print("\n[DEBUG] First rows of signals/weights:")
##        print(pd.concat([sig.head(3), weights.head(3)], axis=1, keys=["sig", "w"]))
##
##    # Portfolio returns & equity
##    port_ret = (weights * returns).sum(axis=1)
##    equity = (1 + port_ret).cumprod()
##
##    # Simple EW benchmark (daily)
##    bench = returns.mean(axis=1)
##
##    # Metrics
##    res = {
##        "start": idx[0].date(),
##        "end": idx[-1].date(),
##        "CAGR": cagr(equity),
##        "Sharpe": sharpe(port_ret),
##        "InfoR": info_ratio(port_ret, bench),
##    }
##    return res
##
##
### =========================
### Tiny interactive bits
### =========================
##def ask_strategy_and_params() -> tuple[str, dict]:
##    print("\nPick a strategy:")
##    print("  1) Momentum (lookback & threshold)")
##    print("  2) Mean Reversion (z-score window & entry)")
##    print("  3) Moving Average Crossover (fast, slow, buffer)")
##    choice = (input("Enter 1/2/3 (default 1): ").strip() or "1")
##
##    if choice == "2":
##        strat = "meanrev"
##        window = int(input("Z-score window (default 20): ") or 20)
##        z_entry = float(input("Z-entry (default 1.5): ") or 1.5)
##        params = {"window": window, "z_entry": z_entry}
##    elif choice == "3":
##        strat = "macross"
##        fast = int(input("Fast MA (default 10): ") or 10)
##        slow = int(input("Slow MA (default 50): ") or 50)
##        buffer = float(input("Buffer (0.001=0.1%) (default 0.001): ") or 0.001)
##        params = {"fast": fast, "slow": slow, "buffer": buffer}
##    else:
##        strat = "momentum"
##        lookback = int(input("Lookback days (default 120): ") or 120)
##        threshold = float(input("Threshold (0.02=2%) (default 0.02): ") or 0.02)
##        params = {"lookback": lookback, "threshold": threshold}
##
##    return strat, params
##
##
### =========================
### Main
### =========================
##def main():
##    data = manual_load_hardcoded()
##
##    strat, params = ask_strategy_and_params()
##
##    print(f"\nRunning {strat.upper()} ...")
##    res = run_backtest(data, strat, params)
##
##    print("\n=== RESULTS ===")
##    print(f"Period:  {res['start']} → {res['end']}")
##    print(f"CAGR:    {res['CAGR']:.2%}")
##    print(f"Sharpe:  {res['Sharpe']:.2f}")
##    print(f"InfoR:   {res['InfoR']:.2f}")
##
##if __name__ == "__main__":
##    main()


# backtester_full_plus.py
# Keeps your data logic EXACTLY the same (hardcoded path + robust loader).
# Adds many daily signals and supports cc/on/id return legs (applies signal from day t to NEXT leg).
# Outputs: CAGR, Sharpe, InfoRatio.

import sys, math
from pathlib import Path
import numpy as np
import pandas as pd

# =========================
# Hardcoded file paths (UNCHANGED)
# =========================
HARD_PATHS = [
    r"C:/Users/alexl/OneDrive/Desktop/Backtest/SPY.csv",
    # Add more CSVs here if you want
    # r"C:/Users/alexl/OneDrive/Desktop/Backtest/AAPL.csv",
]

DEBUG = False  # set True for small debug prints


# =========================
# Metrics (simple)
# =========================
def ann_vol(r, n=252) -> float:
    return float(r.std() * math.sqrt(n))

def sharpe(r, n=252) -> float:
    v = ann_vol(r, n)
    return float((r.mean() * n) / v) if v and not np.isnan(v) else np.nan

def cagr(eq, n=252) -> float:
    if len(eq) < 2:
        return np.nan
    total = float(eq.iloc[-1] / eq.iloc[0])
    years = (len(eq) - 1) / n  # correct year count
    return total ** (1 / years) - 1 if years > 0 else np.nan

def info_ratio(r, bench, n=252) -> float:
    ex = r - bench
    v = ann_vol(ex, n)
    return float((ex.mean() * n) / v) if v and not np.isnan(v) else np.nan


# =========================
# Robust CSV loader (UNCHANGED)
# =========================
def read_csv_robust(path: Path) -> pd.DataFrame:
    """Read CSV with tolerant encodings, auto-detect date column, return OHLCV indexed by date."""
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    last_err = None
    enc_used = None
    for enc in ("utf-8", "utf-8-sig", "latin1"):
        try:
            df = pd.read_csv(path, encoding=enc, engine="python")
            enc_used = enc
            break
        except Exception as e:
            last_err = e
            df = None
    if df is None:
        raise RuntimeError(f"Could not read CSV: {last_err}")

    # Clean headers
    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.replace("\ufeff", "", regex=False)
    )

    # If no header recognized, try header row
    if df.columns.tolist() == list(range(len(df.columns))):
        df = pd.read_csv(path, encoding=enc_used, header=0, engine="python")
        df.columns = (
            df.columns.astype(str).str.strip().str.replace("\ufeff", "", regex=False)
        )

    # Find a date-like column
    date_col = None
    for cand in df.columns:
        if cand.lower() in ("date", "datetime", "timestamp"):
            date_col = cand
            break
    if date_col is None:
        first = df.columns[0]
        if pd.to_datetime(df[first], errors="coerce", infer_datetime_format=True).notna().mean() > 0.8:
            date_col = first
        else:
            for cand in df.columns:
                if "date" in cand.lower() or "time" in cand.lower():
                    date_col = cand
                    break
    if date_col is None:
        raise ValueError(f"Could not find a date column in: {path.name}. Columns: {list(df.columns)}")

    # Parse & index by date
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce", infer_datetime_format=True)
    df = df.dropna(subset=[date_col]).set_index(date_col).sort_index()

    # Keep OHLCV if present
    keep = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in df.columns]
    if "Close" not in keep:
        raise ValueError(f"'Close' column not found in {path.name}. Columns present: {list(df.columns)}")

    return df[keep].copy()

def manual_load_hardcoded() -> dict:
    """Load all hardcoded CSV paths; returns dict[ticker] = DataFrame."""
    data = {}
    for raw in HARD_PATHS:
        p = Path(raw)
        try:
            df = read_csv_robust(p)
            data[p.stem] = df
            print(f"✅ Loaded {p}")
        except Exception as e:
            print(f"❌ Skipped {p}: {e}")
    if not data:
        sys.exit("No valid CSVs loaded. Check HARD_PATHS.")
    return data


# =========================
# Indicators (daily)
# =========================
def rsi(close, n=14):
    d = close.diff()
    up = d.clip(lower=0)
    dn = -d.clip(upper=0)
    rs = up.ewm(alpha=1/n, adjust=False).mean() / dn.ewm(alpha=1/n, adjust=False).mean()
    return 100 - 100/(1+rs)

def stoch_k(high, low, close, n=14):
    ll = low.rolling(n).min()
    hh = high.rolling(n).max()
    return 100 * (close - ll) / (hh - ll)

def atr(high, low, close, n=14):
    pc = close.shift(1)
    tr = pd.concat([(high-low).abs(), (high-pc).abs(), (low-pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1/n, adjust=False).mean()

def boll_bands(close, n=20, k=2.0):
    mid = close.rolling(n).mean()
    sd  = close.rolling(n).std()
    return mid + k*sd, mid, mid - k*sd

def parkinson_vol(high, low, n=20, ann=252):
    # daily sigma estimator using hi/lo ranges
    c = np.sqrt(1/(4*np.log(2)))
    sig_d = c * np.log(high/low).rolling(n).std()
    return sig_d * np.sqrt(ann)

def garman_klass_vol(open_, high, low, close, n=20, ann=252):
    # GK variance per day: 0.5*(ln(H/L))^2 - (2ln2 - 1)*(ln(C/O))^2
    lhl = np.log(high/low)
    lco = np.log(close/open_)
    var = 0.5*(lhl**2) - (2*np.log(2)-1)*(lco**2)
    std_d = var.rolling(n).mean().clip(lower=0).pow(0.5)
    return std_d * np.sqrt(ann)

def vol_zscore(series, n=60):
    mu = series.rolling(n).mean()
    sd = series.rolling(n).std()
    return (series - mu) / sd


# =========================
# Return legs (NEXT-leg)
# =========================
def compute_return_legs(df):
    """
    Returns NEXT-leg returns, indexed by today's date t:
      cc[t] = C[t+1]/C[t] - 1
      on[t] = O[t+1]/C[t] - 1
      id[t] = C[t+1]/O[t+1] - 1
    Signal at t is applied to these NEXT returns.
    """
    C, O = df["Close"], df["Open"]
    cc_next = C.shift(-1)/C - 1
    on_next = O.shift(-1)/C - 1
    id_next = C.shift(-1)/O.shift(-1) - 1
    return {"cc": cc_next, "on": on_next, "id": id_next}


# =========================
# Signals
# =========================
def sig_momentum(close, lookback=120, threshold=0.02):
    mom = close.pct_change(lookback)
    return (mom > threshold).astype(float)

def sig_gap_fill_reversal(df, gap_thr=0.02):
    # Fade big gap-downs: gap% at t = O[t]/C[t-1]-1 <= -gap_thr
    gap = df["Open"]/df["Close"].shift(1) - 1
    return (gap <= -abs(gap_thr)).astype(float)

def sig_donchian_breakout(df, n=20):
    hi = df["High"].rolling(n).max()
    return (df["Close"] > hi.shift(1)).astype(float)

def sig_range_contraction(df, n=20, pct=0.2):
    # Identify squeeze: today's True Range relative to its rolling window in bottom pct
    tr_now = (df["High"] - df["Low"]).abs()
    tr_roll = tr_now.rolling(n)
    rank = tr_roll.apply(lambda x: pd.Series(x).rank(pct=True).iloc[-1], raw=False)
    return (rank <= pct).astype(float)  # long after squeeze (combine with breakout filter if you want)

def sig_range_expansion_breakout(df, n=20, k=1.5, pos_cut=0.7):
    rng = (df["High"] - df["Low"])
    avg = rng.rolling(n).mean()
    near_high = (df["Close"] - df["Low"]) / rng.replace(0, np.nan)
    cond = (rng > k*avg) & (near_high > pos_cut)
    return cond.fillna(False).astype(float)

def sig_atr_breakout(df, n=14, k=1.0, trend_filter=False, fast=10, slow=50, buffer=0.0):
    a = atr(df["High"], df["Low"], df["Close"], n)
    breakout = df["Close"] > df["Close"].shift(1) + k * a.shift(1)
    if trend_filter:
        fast_ma = df["Close"].rolling(fast).mean()
        slow_ma = df["Close"].rolling(slow).mean()
        trend = fast_ma > slow_ma * (1 + buffer)
        cond = breakout & trend
    else:
        cond = breakout
    return cond.astype(float)

def sig_bb_reversion(close, n=20, k=2.0):
    upper, mid, lower = boll_bands(close, n, k)
    return (close < lower).astype(float)

def sig_rsi_reversion(close, n=14, level=30):
    return (rsi(close, n) < level).astype(float)

def sig_stoch_reversion(high, low, close, n=14, level=20):
    kline = stoch_k(high, low, close, n)
    return (kline < level).astype(float)

def sig_volume_adj_momentum(df, lookback=120, vol_win=60, z_thr=0.0):
    close, vol = df["Close"], df["Volume"]
    mom = close.pct_change(lookback)
    vz = vol_zscore(vol.fillna(0), vol_win)
    score = mom * (1 + vz.clip(lower=0))   # boost when volume above average
    return (score > z_thr).astype(float)

def sig_volume_spike_fade(df, vol_win=60, z_thr=2.0, ret_thr=0.0):
    # Contrarian: large volume spike & negative day -> fade
    vol = df["Volume"].fillna(0)
    vz = vol_zscore(vol, vol_win)
    ret1 = df["Close"].pct_change()
    cond = (vz > z_thr) & (ret1 < -abs(ret_thr))
    return cond.astype(float)

def sig_vol_regime_switch_parkinson(df, vol_win=20, vol_thr=0.25, rsi_n=14, rsi_lvl=30, ma_fast=10, ma_slow=50):
    pv = parkinson_vol(df["High"], df["Low"], n=vol_win)  # annualized
    low_vol = (pv < vol_thr).astype(int)
    fast = df["Close"].rolling(ma_fast).mean()
    slow = df["Close"].rolling(ma_slow).mean()
    trend = (fast > slow).astype(int)           # trend in low-vol
    mr = (rsi(df["Close"], rsi_n) < rsi_lvl).astype(int)  # mean-rev in high-vol
    sig = (low_vol*trend + (1-low_vol)*mr) > 0
    return sig.astype(float)

def sig_vol_regime_switch_gk(df, vol_win=20, vol_thr=0.25, rsi_n=14, rsi_lvl=30, ma_fast=10, ma_slow=50):
    gk = garman_klass_vol(df["Open"], df["High"], df["Low"], df["Close"], n=vol_win)
    low_vol = (gk < vol_thr).astype(int)
    fast = df["Close"].rolling(ma_fast).mean()
    slow = df["Close"].rolling(ma_slow).mean()
    trend = (fast > slow).astype(int)
    mr = (rsi(df["Close"], rsi_n) < rsi_lvl).astype(int)
    sig = (low_vol*trend + (1-low_vol)*mr) > 0
    return sig.astype(float)

def sig_overnight_mom(df, on_lookback=5, thr=0.0):
    on = df["Open"]/df["Close"].shift(1) - 1
    on_mom = on.rolling(on_lookback).mean()
    return (on_mom > thr).astype(float)

def sig_intraday_reversal(df, on_lookback=5, thr=0.0):
    # go long if recent overnight has been weak (reversal idea)
    on = df["Open"]/df["Close"].shift(1) - 1
    on_mom = on.rolling(on_lookback).mean()
    return (on_mom < thr).astype(float)

def sig_overnight_mom_intraday_rev(df, on_lookback=5, gap_rev_thr=0.0):
    on = df["Open"]/df["Close"].shift(1) - 1
    on_m = on.rolling(on_lookback).mean()
    return (on_m < gap_rev_thr).astype(float)

def sig_ma_trend(close, fast=10, slow=50, buffer=0.0):
    fast_ma = close.rolling(fast).mean()
    slow_ma = close.rolling(slow).mean()
    return (fast_ma > slow_ma * (1 + buffer)).astype(float)

def sig_ensemble_simple(df, min_votes=2):
    """
    Simple 4-signal ensemble:
      - momentum(120, 0.0)
      - ma_trend(10,50)
      - rsi_reversion(14, 30)
      - bb_reversion(20, 2)
    Long if votes >= min_votes.
    """
    c = df["Close"]
    votes = pd.DataFrame({
        "mom": sig_momentum(c, 120, 0.0),
        "ma":  sig_ma_trend(c, 10, 50, 0.0),
        "rsi": sig_rsi_reversion(c, 14, 30),
        "bb":  sig_bb_reversion(c, 20, 2.0),
    })
    return (votes.sum(axis=1) >= min_votes).astype(float)


# =========================
# Backtest (NEXT-leg; no look-ahead)
# =========================
def run_backtest(data: dict, signal_name: str, params: dict, return_leg: str) -> dict:
    """
    return_leg ∈ {'cc','on','id'}
    Build signals on day t (using info up to t), apply to NEXT-leg returns.
    """
    # Prepare returns panel for chosen leg
    retkey = return_leg.lower()
    if retkey not in ("cc","on","id"):
        retkey = "cc"

    legs = {}
    for t, df in data.items():
        rl = compute_return_legs(df)
        legs[t] = rl[retkey]
    returns = pd.concat(legs, axis=1).dropna()
    idx = returns.index
    tickers = list(returns.columns)

    # Build signals (per ticker)
    sig = pd.DataFrame(0.0, index=idx, columns=tickers)
    for tkr in tickers:
        df = data[tkr].reindex(idx)
        c = df["Close"]
        if signal_name == "momentum":
            s = sig_momentum(c, **params)
        elif signal_name == "gap_fill_reversal":
            s = sig_gap_fill_reversal(df, **params)
        elif signal_name == "donchian_breakout":
            s = sig_donchian_breakout(df, **params)
        elif signal_name == "range_contraction":
            s = sig_range_contraction(df, **params)
        elif signal_name == "range_expansion_breakout":
            s = sig_range_expansion_breakout(df, **params)
        elif signal_name == "atr_breakout":
            s = sig_atr_breakout(df, **params)
        elif signal_name == "bb_reversion":
            s = sig_bb_reversion(c, **params)
        elif signal_name == "rsi_reversion":
            s = sig_rsi_reversion(c, **params)
        elif signal_name == "stoch_reversion":
            s = sig_stoch_reversion(df["High"], df["Low"], df["Close"], **params)
        elif signal_name == "volume_adj_momentum":
            s = sig_volume_adj_momentum(df, **params)
        elif signal_name == "volume_spike_fade":
            s = sig_volume_spike_fade(df, **params)
        elif signal_name == "vol_regime_switch_parkinson":
            s = sig_vol_regime_switch_parkinson(df, **params)
        elif signal_name == "vol_regime_switch_gk":
            s = sig_vol_regime_switch_gk(df, **params)
        elif signal_name == "overnight_momentum":
            s = sig_overnight_mom(df, **params)
        elif signal_name == "intraday_reversal":
            s = sig_intraday_reversal(df, **params)
        elif signal_name == "overnight_mom_intraday_rev":
            s = sig_overnight_mom_intraday_rev(df, **params)
        elif signal_name == "ensemble_simple":
            s = sig_ensemble_simple(df, **params)
        else:
            raise ValueError("Unknown signal name.")
        sig[tkr] = s.reindex(idx).fillna(0.0).astype(float)

    # Equal-weight among ON names (if none ON, all zero)
    w = sig.div(sig.sum(axis=1), axis=0).fillna(0.0)

    if DEBUG:
        print("\n[DEBUG] sample signals/weights:")
        print(pd.concat([sig.head(3), w.head(3)], axis=1, keys=["sig","w"]))

    # Portfolio returns & equity
    port_ret = (w * returns).sum(axis=1)
    equity = (1 + port_ret).cumprod()

    # Simple EW benchmark (daily CC of same names, just for InfoR)
    # (Use CC returns as benchmark for comparability.)
    cc_bench = pd.concat({t: data[t]["Close"].pct_change() for t in data.keys()}, axis=1).reindex(idx).dropna()
    bench = cc_bench.mean(axis=1)

    res = {
        "start": idx[0].date(),
        "end": idx[-1].date(),
        "CAGR": cagr(equity),
        "Sharpe": sharpe(port_ret),
        "InfoR": info_ratio(port_ret, bench),
    }
    return res


# =========================
# Tiny interactive menu
# =========================
def ask_strategy_and_params() -> tuple[str, dict, str]:
    print("\nPick a signal:")
    choices = [
        "momentum",
        "gap_fill_reversal",
        "donchian_breakout",
        "range_contraction",
        "range_expansion_breakout",
        "atr_breakout",
        "bb_reversion",
        "rsi_reversion",
        "stoch_reversion",
        "volume_adj_momentum",
        "volume_spike_fade",
        "vol_regime_switch_parkinson",
        "vol_regime_switch_gk",
        "overnight_momentum",
        "intraday_reversal",
        "overnight_mom_intraday_rev",
        "ensemble_simple",
    ]
    for i, c in enumerate(choices, 1): print(f"  {i}) {c}")
    sel = input("Enter number (default 1): ").strip() or "1"
    try:
        name = choices[int(sel)-1]
    except:
        name = "momentum"

    params = {}
    # default return leg
    ret = "cc"

    # ask minimal params
    if name == "momentum":
        look = int(input("Lookback days (default 120): ") or 120)
        thr  = float(input("Threshold (e.g. 0.02) (default 0.02): ") or 0.02)
        params = {"lookback": look, "threshold": thr}
        ret = (input("Return leg [cc/on/id] (default cc): ").strip() or "cc").lower()

    elif name == "gap_fill_reversal":
        gap = float(input("Gap-down threshold (e.g. 0.02) (default 0.02): ") or 0.02)
        params = {"gap_thr": gap}
        ret = (input("Return leg [cc/on/id] (default id): ").strip() or "id").lower()

    elif name == "donchian_breakout":
        n = int(input("Donchian window (default 20): ") or 20)
        params = {"n": n}; ret = "cc"

    elif name == "range_contraction":
        n = int(input("Range window (default 20): ") or 20)
        pct = float(input("Bottom percentile as decimal (default 0.2): ") or 0.2)
        params = {"n": n, "pct": pct}; ret = "cc"

    elif name == "range_expansion_breakout":
        n = int(input("Avg range window (default 20): ") or 20)
        k = float(input("Expansion factor k (default 1.5): ") or 1.5)
        pos = float(input("Close-near-high cutoff 0-1 (default 0.7): ") or 0.7)
        params = {"n": n, "k": k, "pos_cut": pos}; ret = "cc"

    elif name == "atr_breakout":
        n = int(input("ATR window (default 14): ") or 14)
        k = float(input("ATR multiplier (default 1.0): ") or 1.0)
        tf = input("Apply MA trend filter? [y/N]: ").strip().lower() in ("y","yes")
        fast = int(input("  Fast MA (default 10): ") or 10) if tf else 10
        slow = int(input("  Slow MA (default 50): ") or 50) if tf else 50
        buf  = float(input("  Buffer (0.0-0.01, default 0.0): ") or 0.0) if tf else 0.0
        params = {"n": n, "k": k, "trend_filter": tf, "fast": fast, "slow": slow, "buffer": buf}
        ret = "cc"

    elif name == "bb_reversion":
        n = int(input("BB window (default 20): ") or 20)
        k = float(input("BB stdevs (default 2.0): ") or 2.0)
        params = {"n": n, "k": k}; ret = "cc"

    elif name == "rsi_reversion":
        n = int(input("RSI length (default 14): ") or 14)
        lvl = float(input("RSI level (default 30): ") or 30)
        params = {"n": n, "level": lvl}; ret = "cc"

    elif name == "stoch_reversion":
        n = int(input("Stoch length (default 14): ") or 14)
        lvl = float(input("K level (default 20): ") or 20)
        params = {"n": n, "level": lvl}; ret = "cc"

    elif name == "volume_adj_momentum":
        look = int(input("Momentum lookback (default 120): ") or 120)
        vwin = int(input("Volume z window (default 60): ") or 60)
        zthr = float(input("Score threshold (default 0.0): ") or 0.0)
        params = {"lookback": look, "vol_win": vwin, "z_thr": zthr}
        ret = (input("Return leg [cc/on/id] (default cc): ").strip() or "cc").lower()

    elif name == "volume_spike_fade":
        vwin = int(input("Volume z window (default 60): ") or 60)
        zthr = float(input("Volume z threshold (default 2.0): ") or 2.0)
        rthr = float(input("Negative return threshold (default 0.0): ") or 0.0)
        params = {"vol_win": vwin, "z_thr": zthr, "ret_thr": rthr}
        ret = "cc"

    elif name == "vol_regime_switch_parkinson":
        vwin = int(input("Vol window (default 20): ") or 20)
        vthr = float(input("Vol threshold (annualized, default 0.25): ") or 0.25)
        params = {"vol_win": vwin, "vol_thr": vthr}
        ret = "cc"

    elif name == "vol_regime_switch_gk":
        vwin = int(input("Vol window (default 20): ") or 20)
        vthr = float(input("Vol threshold (annualized, default 0.25): ") or 0.25)
        params = {"vol_win": vwin, "vol_thr": vthr}
        ret = "cc"

    elif name == "overnight_momentum":
        lb = int(input("Overnight lookback (default 5): ") or 5)
        thr = float(input("Overnight mean threshold (default 0.0): ") or 0.0)
        params = {"on_lookback": lb, "thr": thr}
        ret = "on"

    elif name == "intraday_reversal":
        lb = int(input("Overnight lookback (default 5): ") or 5)
        thr = float(input("Overnight mean threshold (default 0.0): ") or 0.0)
        params = {"on_lookback": lb, "thr": thr}
        ret = "id"

    elif name == "overnight_mom_intraday_rev":
        lb = int(input("Overnight lookback (default 5): ") or 5)
        thr = float(input("Overnight mean threshold (default 0.0): ") or 0.0)
        params = {"on_lookback": lb, "gap_rev_thr": thr}
        ret = "id"

    elif name == "ensemble_simple":
        mv = int(input("Min votes out of 4 (default 2): ") or 2)
        params = {"min_votes": mv}; ret = "cc"

    # Validate leg
    ret = {"cc":"cc","on":"on","id":"id"}.get(ret, "cc")
    return name, params, ret


# =========================
# Main
# =========================
def main():
    data = manual_load_hardcoded()

    signal_name, params, return_leg = ask_strategy_and_params()

    print(f"\nRunning {signal_name} on leg '{return_leg}' ...")
    res = run_backtest(data, signal_name, params, return_leg)

    print("\n=== RESULTS ===")
    print(f"Period:  {res['start']} → {res['end']}")
    print(f"CAGR:    {res['CAGR']:.2%}")
    print(f"Sharpe:  {res['Sharpe']:.2f}")
    print(f"InfoR:   {res['InfoR']:.2f}")

if __name__ == "__main__":
    main()
