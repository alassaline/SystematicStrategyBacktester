Overview

backtester_simple_cli.py is a beginner-friendly command-line backtesting tool for equities. It supports a wide range of technical trading signals, robust CSV loading, and no look-ahead bias.
The script lets users interactively select a strategy, tune parameters, and outputs CAGR, Sharpe ratio, and Information ratio versus an equal-weight benchmark.

Features

 - Plug-and-play CSV input: Auto-detects date columns and common encodings.

 - Multiple signal families: Momentum, Mean Reversion, Moving Average, Bollinger, RSI, ATR, Volatility-Regime, Volume, Donchian, and Ensemble systems.

 - Return legs: Supports close-to-close, overnight, and intraday testing.

 - Equal-weight portfolio construction with look-ahead prevention.

 - Interactive CLI: Choose signals and parameters easily.

Usage:

 - Place your CSV(s) in the specified directory and update HARD_PATHS with their paths.

 - Run the script

 - Choose a signal strategy and input parameters when prompted.

 - View performance metrics in the console output.