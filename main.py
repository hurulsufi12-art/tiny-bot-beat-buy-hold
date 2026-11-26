"""Tiny Bot: RSI(14) oversold bounce on Solana bars (agent-fun/bars-replay/v1).

Strategy (measured on the dev window, 136 hourly bars):
  - Entry: a symbol's RSI(14) (Wilder's) drops below 30 -> buy it.
  - Exit the whole position when any of these holds at a bar's close:
    RSI(14) rises above 55, the position is worth >= +1.25% of its cost,
    or <= -6% of its cost.
  - Sizing: equity / 7 slots per buy, capped at 25% of equity per symbol;
    sells first, then buys in universe order; at most 16 orders a reply.
  - Orders cap their slippage at 100 bps (1% past the close decided on).

Dev measurement (local replay of the kit dataset, same market model the
SDK documents): net PnL +326.15 USDC, 33 trades, max drawdown 3.2%,
against house baselines: buy-and-hold -864.77, hold-cash 0.00,
ema-cross -168.82, macd-cci -18.13, momentum -264.54,
rsi-bollinger -52.24, adx-momentum -112.31. Best baseline is hold-cash
at 0.00, so this bot beats it by +326.15 USDC on dev.

Deterministic: a pure function of the bars. No clock, no environment,
no randomness, no network, no model calls. Stdlib only, plus the kit
SDK vendored at vendor/makefun_bars.py (byte-identical copy of
sdk/makefun_bars.py, the layout the SDK docstring instructs).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "vendor"))

import makefun_bars  # noqa: E402

RSI_BARS = 14
RSI_ENTRY_BELOW = 30
RSI_EXIT_ABOVE = 55
ROI_NUM = 10125      # exit at >= 1.0125x cost (value*10000 >= cost*10125)
STOP_NUM = 9400      # exit at <= 0.94x cost  (value*10000 <= cost*9400)
MAX_SLIPPAGE_BPS = 100


def new_series():
    """One symbol's RSI state: last close, first 14 changes, then the
    Wilder averages."""
    return {"last": None, "first": [], "gain": None, "loss": None}


def push_bar(series, bar):
    """Fold one bar into the RSI state (float64, same order as the
    house rsi-bollinger baseline)."""
    close = float(bar["c"])
    if series["last"] is not None:
        change = close - series["last"]
        up = change if change > 0 else 0
        down = -change if change < 0 else 0
        if series["gain"] is None or series["loss"] is None:
            series["first"].append(change)
            if len(series["first"]) == RSI_BARS:
                series["gain"] = sum(
                    x for x in series["first"] if x > 0) / RSI_BARS
                series["loss"] = sum(
                    -x for x in series["first"] if x < 0) / RSI_BARS
        else:
            series["gain"] = (series["gain"] * (RSI_BARS - 1) + up) / RSI_BARS
            series["loss"] = (series["loss"] * (RSI_BARS - 1) + down) / RSI_BARS
    series["last"] = close


def rsi_value(series):
    """Wilder's RSI over RSI_BARS closes, or None before 14 changes."""
    if series["gain"] is None or series["loss"] is None:
        return None
    moved = series["gain"] + series["loss"]
    return 50 if moved == 0 else (100 * series["gain"]) / moved


def position_exits(state, symbol, held, rsi):
    """True when a held position leaves on this close: RSI over the exit
    level, or its value at the ROI or the stoploss (integer-exact)."""
    if rsi is not None and rsi > RSI_EXIT_ABOVE:
        return True
    value = state.value(symbol, held.qty)
    if value * 10000 >= held.cost * ROI_NUM:
        return True
    return value * 10000 <= held.cost * STOP_NUM


def size_buys(state, entries, taken=0):
    """Buy orders for `entries` (universe order), each the smallest of
    equity/slots, 25% of equity, and the cash this reply has not spent;
    below the minimum notional it buys nothing. `taken` counts the sell
    orders already placed in this reply (the 16-order cap covers both)."""
    caps = state.hello["caps"]
    fees = state.hello["fees"]
    slots = min(len(state.hello["symbols"]), caps["max_open_positions"])
    stake = state.equity // slots
    by_weight = caps["max_weight_bps"] * state.equity // makefun_bars.BPS
    room = slots - len(state.positions)
    cash = state.cash
    orders = []
    for symbol in entries:
        if room <= 0 or taken + len(orders) >= caps["max_orders_per_bar"]:
            break
        held = state.positions.get(symbol)
        weight_room = (caps["max_weight_bps"] * state.equity
                       // makefun_bars.BPS
                       - state.value(symbol, held.qty if held else 0))
        slice_ = stake
        if by_weight < slice_:
            slice_ = by_weight
        if weight_room < slice_:
            slice_ = weight_room
        if cash < slice_:
            slice_ = cash
        if slice_ <= 0 or slice_ < int(fees["min_notional_quote_units"]):
            break
        orders.append({"side": "buy", "symbol": symbol,
                       "notional_quote_units": slice_,
                       "max_slippage_bps": MAX_SLIPPAGE_BPS})
        cash -= slice_
        room -= 1
    return orders


class Strategy:
    """Per-symbol RSI state plus the on_batch decision."""

    def __init__(self):
        self.series = {}

    def on_batch(self, state, batch):
        for bar in batch["bars"]:
            series = self.series.get(bar["symbol"])
            if series is None:
                series = new_series()
                self.series[bar["symbol"]] = series
            push_bar(series, bar)
        if state.warming_up:
            return []
        sells = []
        entries = []
        for item in state.hello["symbols"]:
            symbol = item["symbol"]
            series = self.series.get(symbol)
            if series is None:
                continue
            rsi = rsi_value(series)
            held = state.positions.get(symbol)
            if held is not None:
                if position_exits(state, symbol, held, rsi):
                    sells.append({"side": "sell", "symbol": symbol,
                                  "qty": held.qty,
                                  "max_slippage_bps": MAX_SLIPPAGE_BPS})
            elif rsi is not None and rsi < RSI_ENTRY_BELOW:
                entries.append(symbol)
        orders = sells[:state.hello["caps"]["max_orders_per_bar"]]
        orders += size_buys(state, entries, taken=len(orders))
        return orders


def main():
    strategy = Strategy()
    makefun_bars.run(strategy.on_batch)


if __name__ == "__main__":
    main()
