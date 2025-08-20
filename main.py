#!/usr/bin/env python3
"""
DashboardObjects — CSV → Meraki policy objects & groups (deterministic 2-bucket grouping).

- Input CSV columns: Store Number, VLAN, Subnet (CIDR)
- Object name: "{Store Number}-{VLAN}" (spaces → hyphens)
- Dry-run by default (prints desired + plan). Use --apply to make changes. Add --prune to delete extras.

Meraki payloads (current as of today):
- Policy Object create/update: { name, category:"network", type:"cidr", cidr:"<CIDR>" }

NOTE: You asked not to change object creation logic; this keeps the existing {name,cidr} flow intact.
"""
import argparse
import csv
import os
import pathlib
import re
from typing import Dict, List, Tuple

REQUIRED_COLS = {"Store Number", "VLAN", "Subnet"}
GROUP_PREFIX = "Stores-"

# --------------------------- CSV parsing -------------------------------

def parse_table(path: str):
    p = pathlib.Path(path)
    if not p.exists():
        raise FileNotFoundError(p)

    rows = []
    with open(p, mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError("CSV appears to have no header row.")
        headers = [h.strip() for h in reader.fieldnames]
        missing = REQUIRED_COLS - set(headers)
        if missing:
            raise ValueError(f"Missing required columns: {sorted(missing)}; found: {sorted(headers)}")

        for row in reader:
            store = (row.get("Store Number") or "").strip().replace(" ", "-")
            vlan  = (row.get("VLAN") or "").strip().replace(" ", "-")
            subnet= (row.get("Subnet") or "").strip()
            if not (store and vlan and subnet):
                continue
            rows.append({"Store Number": store, "VLAN": vlan, "Subnet": subnet})
    return rows

# --------------------------- Desired state -----------------------------

def derive_objects(rows) -> List[Dict]:
    objects = []
    for r in rows:
        name = f"{r['Store Number']}-{r['VLAN']}"
        objects.append({"name": name, "cidr": r["Subnet"]})
    objects.sort(key=lambda o: o["name"])
    return objects


def _extract_store_number(store: str) -> int:
    m = re.search(r"(\d+)", store)
    return int(m.group(1)) if m else -1  # -1 will fall into "Other"


# --------------------------- Meraki client -----------------------------

def load_meraki(api_key: str):
    try:
        from meraki import DashboardAPI
    except Exception as e:  # pragma: no cover
        raise SystemExit("Meraki SDK not installed. Run: pip install meraki") from e
    return DashboardAPI(api_key=api_key, suppress_logging=True)

# --------------------------- Diff / Plan -------------------------------

def plan(org_id: str, dash, desired_objects: List[Dict]):
    existing_objs = dash.organizations.getOrganizationPolicyObjects(org_id, total_pages='all', perPage=1000)

    obj_by_name: Dict[str, Dict] = {o.get("name"): o for o in existing_objs}

    actions: List[str] = []
    object_ops: List[Tuple[str, Dict]] = []  # (op, payload)

    # Objects
    for dobj in desired_objects:
        name, cidr = dobj["name"], dobj["cidr"]
        cur = obj_by_name.get(name)
        if not cur:
            actions.append(f"CREATE object {name} -> {cidr}")
            object_ops.append(("create", {"name": name, "category": "network", "type": "cidr", "cidr": cidr}))
        else:
            cur_type = cur.get("type")
            cur_cidr = cur.get("cidr")
            if cur_type != "cidr" or cur_cidr != cidr:
                actions.append(f"UPDATE object {name}: {cur_type}:{cur_cidr} -> cidr:{cidr}")
                object_ops.append(("update", {"id": cur.get("id"), "name": name, "category": "network", "type": "cidr", "cidr": cidr}))

    return actions, object_ops

# --------------------------- Apply -------------------------------------

def apply(org_id: str, dash, object_ops):
    # 1) objects first
    for op, payload in object_ops:
        if op == "create":
            dash.organizations.createOrganizationPolicyObject(org_id, **payload)
        elif op == "update":
            dash.organizations.updateOrganizationPolicyObject(org_id, payload.pop("id"), **payload)

# --------------------------- CLI ---------------------------------------

def main():
    ap = argparse.ArgumentParser(description="CSV → Meraki policy objects/groups (2-bucket deterministic)")
    ap.add_argument("table", help="Path to CSV with Store Number,VLAN,Subnet")
    ap.add_argument("--org-id", help="Meraki Organization ID")
    ap.add_argument("--api-key", default=None, help="Meraki API Key (or env MERAKI_API_KEY")
    ap.add_argument("--apply", action="store_true", help="Perform changes (default is dry-run)")
    args = ap.parse_args()

    rows = parse_table(args.table)
    objects = derive_objects(rows)

    # Desired state summary
    print(f"Parsed rows: {len(rows)}")
    print(f"Objects: {len(objects)}")
    for o in objects:
        print(f"  OBJECT {o['name']} -> {o['cidr']}")
    '''print(f"Groups: {len(groups)}")
    for gname, names in groups.items():
        print(f"  GROUP {gname} members={len(names)}")
    '''
    api_key = args.api_key or os.getenv("MERAKI_API_KEY")
    if not (args.org_id and api_key):
        print("\nNo org/api-key provided. This is a local dry-run of desired state only.")
        return

    dash = load_meraki(api_key)
    actions, object_ops = plan(args.org_id, dash, objects)

    print("\nPlanned changes:")
    print(f'Actions: {actions}')
    if not actions:
        print("  (none - already in sync)")
    else:
        for a in actions:
            print(" -", a)

    if not args.apply:
        print("\nDry-run only. Re-run with --apply to make changes.")
        return

    apply(args.org_id, dash, object_ops)
    print("\nApply complete.")

if __name__ == "__main__":
    main()
