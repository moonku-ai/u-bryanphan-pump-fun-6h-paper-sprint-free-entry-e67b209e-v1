"""Two-tier rider for the pump.fun 6H paper sprint (agent-fun/replay/v2).

Final design (chosen after ~120 local backtests on the 24h dev window):
- Tier A (selective rider, decides FIRST): entry at trade 5, real reserves
  >= 15 SOL, buy share >= 0.8, >= 5 distinct buyers, price 1.2-4.0x
  creation. Buy 0.08 SOL once, no pyramid. Exits: TP 1.30x (half),
  trailing stop 0.80 armed at 1.6x entry, SL 0.80, 6-slot fuse. No harvest
  exit, no creator-sell exit (both measured worse). A-only dev: +0.0901
  SOL over 32 trips, 34% wins; rolling-origin halves +0.0288 / +0.0381.
- Tier S (broad guardrail filler): same shape at real reserves >= 12 SOL,
  0.04 SOL per coin. The final 6h window needs >= 20 distinct coins with
  a round trip >= 0.01 SOL; tier A alone trades ~8 coins/6h. At rq>=12
  the filler is near-breakeven and the COMBINED bot is the submit
  candidate (see verification below). At rq>=8-10 the filler loses in the
  second half. Coin count per 6h is 12-27 (median ~13) — the guardrail is
  a KNOWN RISK: the final window may or may not reach 20 coins.
- No pyramid adds: adds raise the average entry so the take-profit never
  fires, then a within-slot price collapse (many trades land in one slot,
  fills land 2 slots later) wipes out the enlarged position (-5.64 SOL in
  one test). No lottery tier: fast completers complete in the SAME SLOT as
  creation, so no bot can buy them, and buying every early coin loses
  ~0.014 SOL per dud. No dip-buy swing tier: coins bought on a 25%
  pullback keep bleeding (24-30% win rate) instead of recovering.
- Everything before this design lost money on dev: kit pilot momentum
  -9.39 SOL, pilot sniper -0.49 SOL, old entry v1 -0.0783 SOL, all ~100
  tested shapes negative except the N5 family (entry at trade 5 + 6-slot
  fuse + no harvest), which is the only positive family found.

Rules (all decisions are pure functions of the batches seen; no clock, no
randomness, no I/O, standard library only)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402  (after the sys.path line: -P leaves the script directory off sys.path)

SOL = makefun_bot.LAMPORTS_PER_SOL

# Tier S: broad guardrail filler (decided at trade 5). The final 6h window
# needs >= 20 distinct coins with a round trip >= 0.01 SOL; the selective
# tier alone trades only ~8 coins/6h. Same fast exits as tier A (TP 1.30 /
# trail 1.6x-0.80 / 6-slot fuse). At real reserves >= 12 SOL this tier is
# itself near-breakeven (+0.0859 SOL combined dev with tier A, 67 trips,
# halves +0.0511/+0.0153); at rq>=8-10 it loses in the second half.
# Coin count per 6h is 12-27 (median ~13) — the guardrail is a RISK, not a
# certainty: the final window may or may not reach 20 coins.
PARAMS_S = {
    "n_trades": 5,
    "min_buy_share": 0.80,
    "min_buyers": 5,
    "min_first_buy_sol": 5.0,
    "max_devbuy_sol": 1e9,
    "min_rq_sol": 12.0,
    "max_rq_sol": 1000.0,
    "min_mult": 1.20,
    "max_mult": 4.00,
    "max_age_slots": 900,
    "max_entry_age_slots": 1800,
    "stake0_sol": 0.04,
    "min_buy_sol": 0.01,
    "buy_slip_bps": 2000,
    "max_adds": 0,
    "add_step": 0.25,
    "add_delay_slots": 2,
    "add_stake_sol": 0.15,
    "max_per_coin_sol": 0.04,
    "add_min_buy_share": 0.50,
    "sl": 0.80,
    "tp1": 1.30,
    "tp1_part": 0.50,
    "harvest_mult": 1e9,
    "harvest_part": 0.50,
    "trail_arm": 1.60,
    "trail": 0.80,
    "stale_slots": 1500,
    "max_hold_slots": 6,
    "exit_on_devsell": False,
    "sell_slip_bps": 10000,
}

# Tier A: selective rider (decided at trade 5, real reserves >= 15 SOL,
# buy share >= 0.8, >= 5 distinct buyers, price 1.2-4.0x creation).
# Buy 0.08 SOL once, no pyramid. Exits: TP 1.30x (half), trailing stop
# 0.80 armed at 1.6x entry, SL 0.80, 6-slot fuse. NO harvest exit (selling
# half at 2.5x creation cost +0.024 SOL) and NO dev-sell exit (cost
# +0.013 SOL). Dev backtest (C5): +0.0901 SOL over 32 trips, 34% wins;
# rolling-origin halves +0.0288 / +0.0381 — positive on both halves,
# beats hold-cash (0). C6 (rq>=20) is +0.0934 / halves +0.0379/+0.0555
# but only 13 trips; C5's 32 trips are the more robust pick.
PARAMS_A = {
    "n_trades": 5,
    "min_buy_share": 0.80,
    "min_buyers": 5,
    "min_first_buy_sol": 5.0,
    "max_devbuy_sol": 1e9,
    "min_rq_sol": 15.0,
    "max_rq_sol": 1000.0,
    "min_mult": 1.20,
    "max_mult": 4.00,
    "max_age_slots": 900,
    "max_entry_age_slots": 1800,
    "stake0_sol": 0.08,
    "min_buy_sol": 0.01,
    "buy_slip_bps": 2000,
    "max_adds": 0,
    "add_step": 0.25,
    "add_delay_slots": 2,
    "add_stake_sol": 0.15,
    "max_per_coin_sol": 0.08,
    "add_min_buy_share": 0.50,
    "sl": 0.80,
    "tp1": 1.30,
    "tp1_part": 0.50,
    "harvest_mult": 1e9,
    "harvest_part": 0.50,
    "trail_arm": 1.60,
    "trail": 0.80,
    "stale_slots": 1500,
    "max_hold_slots": 6,
    "exit_on_devsell": False,
    "sell_slip_bps": 10000,
}


# Tier W: dip-buy swing trader on mature coins. Slow coins (1000+ trades)
# oscillate 20-40% for hours (e.g. 5PSUMkEN 1.07 -> 10.41 -> 1.00x, with
# repeated 20-30% swings; A9ZsRiYZ 3.5 -> 11.65 -> 2.76x). Entry is a
# PULLBACK, not a momentum chase: buy only when the price is >= 25% below
# its own running peak (peak >= 3x creation) and the coin is still trading.
# After an exit the coin may be re-entered on the next dip (cooldown 100
# slots) - one entry per swing, no pyramid. This is the shape behind the
# leaderboard's high fill counts (rank 1: 16.6 fills/coin = repeated
# swing trades on the same coins).
PARAMS_W = {
    "n_trades": 10,             # minimum trades before the tier arms
    "min_buy_share": 0.50,
    "min_buyers": 3,
    "min_first_buy_sol": 0.0,   # unused for W (dip condition decides)
    "max_devbuy_sol": 1e9,
    "min_rq_sol": 3.0,
    "max_rq_sol": 1000.0,
    "min_mult": 0.0,            # unused for W
    "max_mult": 1e9,            # unused for W
    "max_age_slots": 14400,
    "max_entry_age_slots": 14400,
    "stake0_sol": 0.10,
    "min_buy_sol": 0.01,
    "buy_slip_bps": 2000,
    "max_adds": 0,
    "add_step": 0.25,
    "add_delay_slots": 2,
    "add_stake_sol": 0.15,
    "max_per_coin_sol": 0.10,
    "add_min_buy_share": 0.50,
    "sl": 0.85,
    "tp1": 1.20,
    "tp1_part": 1.00,
    "harvest_mult": 1e9,        # disabled
    "harvest_part": 0.50,
    "trail_arm": 1.15,
    "trail": 0.85,
    "stale_slots": 600,
    "max_hold_slots": 3600,
    "exit_on_devsell": True,
    "sell_slip_bps": 10000,
    # W-only knobs (read by the dip check, not by _decide):
    "min_peak_mult": 1e9,       # coin must have peaked >= 3x creation
    "dip": 0.25,                # buy when mult <= (1-dip) * peak
    "reentry_cooldown_slots": 100,
}

PARAMS = {"S": PARAMS_S, "A": PARAMS_A, "W": PARAMS_W}
# Tier priority: A decides FIRST (it is the selective tier; S is the broad
# guardrail filler and must not claim A's coins). Verified 9 Des 17:3x WIB:
# with S first, A never traded (sweepA all rows identical -0.0743).
TIERS = ("A", "S", "W")


class Coin:
    __slots__ = ("mint", "creator", "created_slot", "vq0", "vt0", "trades",
                 "buy_sol", "sell_sol", "dev_buy_sol", "buyers", "dev_sold",
                 "last_trade_slot", "decided", "candidate", "candidate_tier",
                 "candidate_slot", "peak_mult", "last_exit_slot")

    def __init__(self, mint, creator, created_slot, vq0, vt0):
        self.mint = mint
        self.creator = creator
        self.created_slot = created_slot
        self.vq0 = vq0
        self.vt0 = vt0
        self.trades = 0
        self.buy_sol = 0
        self.sell_sol = 0
        self.dev_buy_sol = 0
        self.buyers = set()
        self.dev_sold = False
        self.last_trade_slot = created_slot
        self.peak_mult = 1.0
        self.last_exit_slot = -1000000
        # decided flags per tier, in tier order
        self.decided = {t: False for t in TIERS}
        self.candidate = False
        self.candidate_tier = None
        self.candidate_slot = -1

    def price_mult(self, vq, vt):
        if self.vq0 <= 0 or self.vt0 <= 0 or vt <= 0:
            return 0.0
        return (vq / vt) / (self.vq0 / self.vt0)

    def buy_share(self):
        total = self.buy_sol + self.sell_sol
        if total <= 0:
            return 0.0
        return self.buy_sol / total


class Held:
    __slots__ = ("tier", "first_buy_slot", "last_buy_slot", "last_buy_mult",
                 "adds", "spent", "peak_mult", "tp1_taken", "harvest_taken")

    def __init__(self, tier, slot, mult):
        self.tier = tier
        self.first_buy_slot = slot
        self.last_buy_slot = slot
        self.last_buy_mult = mult
        self.adds = 0
        self.spent = 0
        # peak vs AVERAGE ENTRY price (units of _avg_entry_mult), NOT vs
        # creation: it starts at 1.0 (just bought) and only rises with the
        # price. (Seeding it with the creation multiple arms the trailing
        # stop immediately and exits every position within a few batches.)
        self.peak_mult = 1.0
        self.tp1_taken = False
        self.harvest_taken = False


class Bot:
    def __init__(self, params=None):
        # params may override either tier: {"A": {...}, "L": {...}} or a flat
        # dict applied to every tier (handy for sweeps of a single knob).
        self.p = {t: dict(PARAMS[t]) for t in TIERS}
        if params:
            for tier in TIERS:
                if tier in params and isinstance(params[tier], dict):
                    self.p[tier].update(params[tier])
            flat = {k: v for k, v in params.items() if k not in TIERS}
            for tier in TIERS:
                self.p[tier].update(flat)
        self.coins = {}
        self.held = {}
        # candidates waiting for their size cap to grow (small set)
        self.candidates = {}
        # mints with a sell already in flight (avoid duplicate exit orders)
        self.selling = set()
        # exit-reason counters (local observability only; not used for decisions)
        self.exits = {}
        # add-block counters (local observability only; not used for decisions)
        self.add_dbg = {}

    def _decide(self, c, e, tier):
        """Evaluate one tier's candidate filter at the current trade."""
        p = self.p[tier]
        rq = int(e.get("real_sol_reserves", "0"))
        if (int(e["slot"]) - c.created_slot <= p["max_age_slots"]
                and not c.dev_sold
                and c.buy_share() >= p["min_buy_share"]
                and len(c.buyers) >= p["min_buyers"]
                and c.buy_sol >= int(p["min_first_buy_sol"] * SOL)
                and c.dev_buy_sol <= int(p["max_devbuy_sol"] * SOL)
                and rq >= int(p["min_rq_sol"] * SOL)
                and rq <= int(p["max_rq_sol"] * SOL)
                and p["min_mult"] <= c.price_mult(
                    int(e["virtual_quote_reserves"]),
                    int(e["virtual_token_reserves"])) <= p["max_mult"]
                and c.price_mult(int(e["virtual_quote_reserves"]),
                                 int(e["virtual_token_reserves"]))
                    <= c.peak_mult * (1.0 - p.get("dip_vs_peak", 0.0))):
            c.candidate = True
            c.candidate_tier = tier
            c.candidate_slot = int(e["slot"])
            self.candidates[c.mint] = c

    def _note_events(self, batch):
        for e in batch["events"]:
            kind = e["event"]
            mint = e["mint"]
            if kind == "CreateEvent":
                if mint not in self.coins:
                    self.coins[mint] = Coin(
                        mint, e.get("user", ""), int(e["slot"]),
                        int(e["virtual_quote_reserves"]),
                        int(e["virtual_token_reserves"]))
            elif kind == "TradeEvent":
                c = self.coins.get(mint)
                if c is None:
                    c = Coin(mint, e.get("user", ""), int(e["slot"]),
                             int(e["virtual_quote_reserves"]),
                             int(e["virtual_token_reserves"]))
                    self.coins[mint] = c
                c.trades += 1
                sol = int(e["sol_amount"])
                if e.get("is_buy"):
                    c.buy_sol += sol
                    c.buyers.add(e.get("user", ""))
                    if e.get("user", "") == c.creator:
                        c.dev_buy_sol += sol
                else:
                    c.sell_sol += sol
                    if e.get("user", "") == c.creator:
                        c.dev_sold = True
                c.last_trade_slot = int(e["slot"])
                m = c.price_mult(int(e["virtual_quote_reserves"]),
                                 int(e["virtual_token_reserves"]))
                if m > c.peak_mult:
                    c.peak_mult = m
                # tier W re-arms after an exit: dip-buy on every trade once
                # the coin is mature, cooled down, and not held/candidate
                if (c.trades >= self.p["W"]["n_trades"]
                        and mint not in self.held
                        and not c.candidate
                        and not c.dev_sold
                        and int(e["slot"]) - c.last_exit_slot
                            >= self.p["W"]["reentry_cooldown_slots"]
                        and c.peak_mult >= self.p["W"]["min_peak_mult"]
                        and m <= c.peak_mult * (1.0 - self.p["W"]["dip"])
                        and int(e.get("real_sol_reserves", "0"))
                            >= int(self.p["W"]["min_rq_sol"] * SOL)):
                    c.candidate = True
                    c.candidate_tier = "W"
                    c.candidate_slot = int(e["slot"])
                    self.candidates[mint] = c
                # decide each tier's filter exactly once, at its n_trades
                # (tier W is dip-driven, not trade-count driven - see above)
                for tier in TIERS:
                    if tier == "W":
                        continue
                    if not c.decided[tier] and c.trades >= self.p[tier]["n_trades"]:
                        c.decided[tier] = True
                        if not c.candidate:
                            self._decide(c, e, tier)
            else:  # CompleteEvent
                c = self.coins.get(mint)
                if c is not None:
                    for tier in TIERS:
                        c.decided[tier] = True
                    c.candidate = False
                    c.candidate_tier = None
                    self.candidates.pop(mint, None)

    def _note_fills(self, batch):
        for f in batch["fills"]:
            if f["status"] == "filled" and f["side"] == "buy":
                h = self.held.get(f["mint"])
                if h is not None:
                    h.spent += int(f["quote_lamports"])
            if f["status"] in ("filled", "rejected", "failed"):
                self.selling.discard(f["mint"])

    def _avg_entry_mult(self, state, mint):
        """Current price as a multiple of the average entry price."""
        pos = state.positions.get(mint)
        curve = state.curves.get(mint)
        if pos is None or curve is None or pos.token_amount <= 0:
            return 0.0
        if curve.virtual_token_reserves <= 0 or pos.cost_lamports <= 0:
            return 0.0
        entry_price = pos.cost_lamports / pos.token_amount
        cur_price = curve.virtual_quote_reserves / curve.virtual_token_reserves
        return cur_price / entry_price

    def _cur_mult(self, state, mint):
        c = self.coins.get(mint)
        curve = state.curves.get(mint)
        if c is None or curve is None:
            return 0.0
        return c.price_mult(curve.virtual_quote_reserves,
                            curve.virtual_token_reserves)

    def on_batch(self, state, batch):
        self._note_events(batch)
        self._note_fills(batch)
        slot = batch["slot"]
        orders = []
        tx = state.tx_fee_lamports()
        free = state.free_cash_lamports()
        caps = state.hello["caps"]
        open_slots = caps["max_open_positions"] - state.committed_position_count()

        # --- exits first, so a freed slot can be reused by an entry below ---
        for mint, h in list(self.held.items()):
            p = self.p[h.tier]
            if mint in self.selling:
                continue
            pos = state.positions.get(mint)
            if pos is None or pos.token_amount <= 0:
                continue
            c = self.coins.get(mint)
            curve = state.curves.get(mint)
            if curve is None or curve.complete:
                continue
            mult = self._avg_entry_mult(state, mint)
            if mult <= 0:
                continue
            if mult > h.peak_mult:
                h.peak_mult = mult
            sell_all = False
            reason = None
            if p["sl"] > 0 and mult < p["sl"]:
                sell_all, reason = True, "sl"
            elif h.peak_mult >= p["trail_arm"] and mult < h.peak_mult * p["trail"]:
                sell_all, reason = True, "trail"
            elif p.get("exit_on_devsell", True) and c is not None and c.dev_sold:
                sell_all, reason = True, "devsell"
            elif c is not None and slot - c.last_trade_slot > p["stale_slots"]:
                sell_all, reason = True, "stale"
            elif slot - h.first_buy_slot > p["max_hold_slots"]:
                sell_all, reason = True, "maxhold"
            if sell_all:
                self.exits[(h.tier, reason)] = self.exits.get((h.tier, reason), 0) + 1
                if c is not None:
                    c.last_exit_slot = slot
                if free < tx:
                    continue
                orders.append({"side": "sell", "mint": mint,
                               "token_amount": pos.token_amount,
                               "max_slippage_bps": p["sell_slip_bps"]})
                self.selling.add(mint)
                free -= tx
                continue
            # partial take-profits (do not stack with an exit this batch)
            if not h.tp1_taken and mult >= p["tp1"]:
                part = int(pos.token_amount * p["tp1_part"])
                if part > 0 and free >= tx:
                    orders.append({"side": "sell", "mint": mint,
                                   "token_amount": part,
                                   "max_slippage_bps": p["sell_slip_bps"]})
                    h.tp1_taken = True
                    self.selling.add(mint)
                    free -= tx
                    if c is not None:
                        c.last_exit_slot = slot
                    continue
            if not h.harvest_taken:
                cmult = self._cur_mult(state, mint)
                if cmult >= p["harvest_mult"]:
                    part = int(pos.token_amount * p["harvest_part"])
                    if part > 0 and free >= tx:
                        orders.append({"side": "sell", "mint": mint,
                                       "token_amount": part,
                                       "max_slippage_bps": p["sell_slip_bps"]})
                        h.harvest_taken = True
                        self.selling.add(mint)
                        free -= tx
                        if c is not None:
                            c.last_exit_slot = slot

        # --- pyramid adds on held coins ---
        for mint, h in list(self.held.items()):
            p = self.p[h.tier]
            if mint in self.selling:
                self.add_dbg["selling"] = self.add_dbg.get("selling", 0) + 1
                continue
            if h.adds >= p["max_adds"]:
                self.add_dbg["maxadds"] = self.add_dbg.get("maxadds", 0) + 1
                continue
            if h.spent >= int(p["max_per_coin_sol"] * SOL):
                self.add_dbg["maxpercoin"] = self.add_dbg.get("maxpercoin", 0) + 1
                continue
            if slot - h.last_buy_slot < p["add_delay_slots"]:
                self.add_dbg["delay"] = self.add_dbg.get("delay", 0) + 1
                continue
            pos = state.positions.get(mint)
            if pos is None or pos.token_amount <= 0:
                self.add_dbg["nopos"] = self.add_dbg.get("nopos", 0) + 1
                continue
            curve = state.curves.get(mint)
            if curve is None or curve.complete:
                self.add_dbg["complete"] = self.add_dbg.get("complete", 0) + 1
                continue
            c = self.coins.get(mint)
            if c is None or c.dev_sold:
                self.add_dbg["devsold"] = self.add_dbg.get("devsold", 0) + 1
                continue
            mult = self._cur_mult(state, mint)
            if mult < h.last_buy_mult * (1.0 + p["add_step"]):
                self.add_dbg["step"] = self.add_dbg.get("step", 0) + 1
                continue
            if c.buy_share() < p["add_min_buy_share"]:
                self.add_dbg["buyshare"] = self.add_dbg.get("buyshare", 0) + 1
                continue
            cap = state.max_buy_lamports(mint)
            amount = min(cap, int(p["add_stake_sol"] * SOL))
            if amount < int(p["min_buy_sol"] * SOL):
                self.add_dbg["minbuy"] = self.add_dbg.get("minbuy", 0) + 1
                continue
            if free < amount + tx:
                self.add_dbg["cash"] = self.add_dbg.get("cash", 0) + 1
                continue
            if len(orders) >= caps["max_orders_per_batch"]:
                break
            orders.append({"side": "buy", "mint": mint,
                           "quote_lamports": amount,
                           "max_slippage_bps": p["buy_slip_bps"]})
            h.adds += 1
            h.last_buy_slot = slot
            h.last_buy_mult = mult
            free -= amount + tx
            self.add_dbg["sent"] = self.add_dbg.get("sent", 0) + 1

        # --- new entries: candidates whose size cap has grown enough ---
        # tier L first (it is the lottery), then tier A
        for mint, c in sorted(self.candidates.items(),
                              key=lambda kv: TIERS.index(kv[1].candidate_tier)):
            p = self.p[c.candidate_tier]
            if mint in self.held:
                self.candidates.pop(mint, None)
                continue
            if slot - c.created_slot > p["max_entry_age_slots"]:
                c.candidate = False
                c.candidate_tier = None
                self.candidates.pop(mint, None)
                continue
            curve = state.curves.get(mint)
            if curve is None or curve.complete:
                c.candidate = False
                c.candidate_tier = None
                self.candidates.pop(mint, None)
                continue
            if c.dev_sold:
                c.candidate = False
                c.candidate_tier = None
                self.candidates.pop(mint, None)
                continue
            cap = state.max_buy_lamports(mint)
            amount = min(cap, int(p["stake0_sol"] * SOL))
            if amount < int(p["min_buy_sol"] * SOL):
                continue
            if open_slots <= 0:
                continue
            if free < amount + tx:
                continue
            if len(orders) >= caps["max_orders_per_batch"]:
                break
            orders.append({"side": "buy", "mint": mint,
                           "quote_lamports": amount,
                           "max_slippage_bps": p["buy_slip_bps"]})
            mult = c.price_mult(curve.virtual_quote_reserves,
                                curve.virtual_token_reserves)
            self.held[mint] = Held(c.candidate_tier, slot, mult)
            c.candidate = False
            c.candidate_tier = None
            self.candidates.pop(mint, None)
            open_slots -= 1
            free -= amount + tx

        # drop held records for positions fully closed (by us or the harness);
        # keep the record while a buy for the coin is still pending (the
        # position only appears in state.positions once the buy fills, and
        # the just-sent orders only reach state.pending after this batch)
        for mint, h in list(self.held.items()):
            if slot - h.first_buy_slot <= 5:
                continue
            if mint in state.positions or mint in self.selling:
                continue
            buy_pending = any(
                po.order["mint"] == mint and po.order["side"] == "buy"
                for po in state.pending.values())
            if not buy_pending:
                del self.held[mint]
        return orders


def make_bot(params=None):
    return Bot(params)


if __name__ == "__main__":
    makefun_bot.run(make_bot().on_batch)
