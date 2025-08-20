# DashboardObjects — CSV → Meraki Policy Objects (idempotent sync)

Create/align **Meraki Policy Objects** from a simple CSV.  
This tool parses rows like `Store Number,VLAN,Subnet` and ensures a corresponding **policy object** exists in your Meraki organization, named deterministically as:

```
{Store Number}-{VLAN}
```

Spaces in the store/VLAN fields are replaced with hyphens. The script is **dry-run by default** and prints a plan; add `--apply` to make changes.

> ✅ Intent: keep object creation logic minimal and deterministic (name + CIDR only), as requested.

---

## What it does (today)

- Reads a CSV with required columns: **`Store Number`**, **`VLAN`**, **`Subnet`** (CIDR).
- Derives desired objects:  
  `name = "{Store Number}-{VLAN}"`, `cidr = Subnet`
- Diff against your Meraki org’s existing policy objects:
  - **CREATE** when name not found
  - **UPDATE** when an existing object’s `type` or `cidr` differs
- Prints a **human-readable plan** before any change
- **Applies** the plan only if you pass `--apply`

> Note: Group logic is intentionally out of scope in this version (you’ll see commented scaffolding). Only **policy objects** are managed.

---

## Meraki API details

This script uses the official Meraki Python SDK to call:

- `organizations.getOrganizationPolicyObjects`
- `organizations.createOrganizationPolicyObject`
- `organizations.updateOrganizationPolicyObject`

Payloads (current as of script comments):

```json
{
  "name": "<Object Name>",
  "category": "network",
  "type": "cidr",
  "cidr": "<CIDR>"
}
```

---

## Requirements

- Python 3.9+ recommended
- Meraki SDK:
  ```bash
  pip install meraki
  ```
- A Meraki **API Key** with access to the target Organization
- Your **Organization ID**

---

## CSV format

**Headers (must match exactly):**

```
Store Number,VLAN,Subnet
```

**Example:**

```csv
Store Number,VLAN,Subnet
001,10,10.10.10.0/24
001,20,10.10.20.0/24
002,10,10.20.10.0/24
```

**Derived names from the example:**

- `001-10` → `10.10.10.0/24`
- `001-20` → `10.10.20.0/24`
- `002-10` → `10.20.10.0/24`

Notes:

- Leading/trailing whitespace is trimmed.
- Spaces in `Store Number`/`VLAN` are replaced with `-`.
- Rows missing any required value are skipped.

---

## Usage

```bash
# Dry-run (plan only)
python dashboard_objects.py path/to/objects.csv

# With org/API (still dry-run)
python dashboard_objects.py path/to/objects.csv \
  --org-id <ORG_ID> \
  --api-key <MERAKI_API_KEY>

# Apply changes
python dashboard_objects.py path/to/objects.csv \
  --org-id <ORG_ID> \
  --api-key <MERAKI_API_KEY> \
  --apply
```

You may also set the API key via environment variable:

```bash
export MERAKI_API_KEY=<MERAKI_API_KEY>
python dashboard_objects.py path/to/objects.csv --org-id <ORG_ID> --apply
```

---

## Example output

**Desired state summary**
```
Parsed rows: 3
Objects: 3
  OBJECT 001-10 -> 10.10.10.0/24
  OBJECT 001-20 -> 10.10.20.0/24
  OBJECT 002-10 -> 10.20.10.0/24
```

**Planned changes**
```
Planned changes:
 - CREATE object 001-10 -> 10.10.10.0/24
 - UPDATE object 001-20: cidr:10.10.21.0/24 -> cidr:10.10.20.0/24
 - (no-op for 002-10 if already matches)
```

If you omit `--apply`, you’ll see:
```
Dry-run only. Re-run with --apply to make changes.
```

---

## Behavior & guarantees

- **Idempotent**: re-running with the same CSV converges the org to the same state.
- **Deterministic naming**: every row produces the same object name (`{Store Number}-{VLAN}`).
- **Minimal writes**: only creates/updates when the current object differs in `type` or `cidr`.
- **No destructive actions**: there is **no prune/delete** in this version, even if extra objects exist in the org.

---

## Error handling & validation

- File not found → exits with a clear message.
- Missing headers → shows which columns are missing.
- Empty/malformed rows → skipped silently (by design).
- Missing `--org-id` or API key → runs **local dry-run** only.

---

## Permissions & scoping

Ensure the provided API key has:

- Read/write access to **Policy Objects** in the target Organization.
- Access limited to the intended org (least privilege recommended).

---

## Tips for large orgs

- Start with a small pilot CSV (a few rows) and dry-run.
- Apply in a maintenance window if you expect many updates.
- Consider version-controlling your CSV to track change history.

---

## Roadmap / non-goals (for now)

- **Groups**: The original brief mentioned “group objects”; this version focuses solely on **policy objects**. Group derivation and membership management can be added later if/when required.
- **Pruning**: No deletion of “orphan” objects yet.
- **Validation beyond CIDR**: The script doesn’t verify subnet overlaps or routing correctness—only that Meraki objects reflect the CSV.

---

## Troubleshooting

- **`Meraki SDK not installed`**  
  Run `pip install meraki`.

- **No changes applied**  
  Confirm you passed `--apply` and that your API key/org id are correct.

- **Updates not appearing in Dashboard**  
  Check that you’re in the correct **organization** in the UI, and that your account with the API key has write privileges.

- **Unexpected names**  
  Remember spaces are converted to hyphens in `Store Number` and `VLAN`.

---

## Why this approach?

- **Clarity over cleverness**: Single source of truth (the CSV), deterministic naming, and minimal mutation logic make audits simple.
- **Safe by default**: Dry-run mode prevents surprises; `--apply` is explicit.
- **Composable**: Easy to drop into a CI job or a scheduled sync.

---

## License

Cisco Sample Code License, Version 1.1
