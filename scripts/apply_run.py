#!/usr/bin/env python3
"""
apply_run.py — merge one price-check run into the dashboard data files.

Usage:
    python3 scripts/apply_run.py runs/incoming.json

Run file format (produced by whatever performs the actual price check —
a Claude scheduled task, a scraper, or a manual edit):

{
  "date": "2026-07-15",
  "results": [
    {"model": "DW735X", "retailer": "Home Depot", "price": 699.00,
     "status": "verified", "url": "https://www.homedepot.com/p/...", "note": null},
    {"model": "DW735X", "retailer": "Amazon", "price": null,
     "status": "not_verified"},
    {"model": "DW735X", "retailer": "Acme Tools", "price": null,
     "status": "map_hidden"}
  ]
}

Rules enforced (verification methodology):
  - "verified" requires a non-null price; it sets price + verified_date.
  - "not_verified" clears the current price (no stale carry-forward) but does
    NOT clear the last verified_date, so the tag can show when it was last good.
  - "map_hidden" clears the price and marks the MAP tag.
  - Every verified price is appended to history; history entries older than
    RETENTION_YEARS are pruned.
  - Retailers present in prices.json but absent from the run are marked
    not_verified for this run (price cleared).
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRICES = ROOT / "data" / "prices.json"
HISTORY = ROOT / "data" / "history.json"
RETENTION_YEARS = 5


def main(run_path: str) -> None:
    run = json.loads(Path(run_path).read_text())
    prices = json.loads(PRICES.read_text())
    history = json.loads(HISTORY.read_text())

    run_date = run["date"]
    results = {(r["model"], r["retailer"]): r for r in run["results"]}
    seen = set()

    for model_id, model in prices["models"].items():
        for row in model["retailers"]:
            key = (model_id, row["retailer"])
            r = results.get(key)
            if r is None:
                # Not checked this run -> current price is unknown.
                row["price"] = None
                row["status"] = "not_verified"
                continue
            seen.add(key)
            status = r.get("status", "not_verified")
            if status == "verified":
                if r.get("price") is None:
                    raise ValueError(f"verified result without price: {key}")
                row["price"] = round(float(r["price"]), 2)
                row["status"] = "verified"
                row["verified_date"] = run_date
                history["entries"].append({
                    "date": run_date,
                    "model": model_id,
                    "retailer": row["retailer"],
                    "price": row["price"],
                    **({"note": r["note"]} if r.get("note") else {}),
                })
            elif status == "map_hidden":
                row["price"] = None
                row["status"] = "map_hidden"
                row["verified_date"] = run_date
            else:
                row["price"] = None
                row["status"] = "not_verified"
            if r.get("url"):
                row["url"] = r["url"]
            if "note" in r:
                row["note"] = r["note"]

    unknown = set(results) - seen
    if unknown:
        print(f"WARNING: run contains retailers not in prices.json: {sorted(unknown)}",
              file=sys.stderr)

    # Prune history beyond retention window.
    cutoff = (date.fromisoformat(run_date)
              - timedelta(days=int(RETENTION_YEARS * 365.25))).isoformat()
    before = len(history["entries"])
    history["entries"] = [e for e in history["entries"] if e["date"] >= cutoff]
    pruned = before - len(history["entries"])

    prices["last_check"] = run_date
    PRICES.write_text(json.dumps(prices, indent=2) + "\n")
    HISTORY.write_text(json.dumps(history, indent=2) + "\n")
    print(f"Applied run {run_date}: {len(seen)} retailers updated, "
          f"{pruned} history entries pruned (cutoff {cutoff}).")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
