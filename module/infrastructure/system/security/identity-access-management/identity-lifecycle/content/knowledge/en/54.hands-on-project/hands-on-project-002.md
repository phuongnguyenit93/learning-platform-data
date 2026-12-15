# Hands-on Project: Identity Provisioning via SCIM and Access Reconciliation

> **Chapter:** Hands-on Project  
> **Topic:** Provision Identity  
> **Module Scope:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` — identity lifecycle management in IAM following Joiner–Mover–Leaver, from verification, account creation, and permission assignment to review and revocation upon role changes; connecting IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access.  
> **Format:** Local lab with Python 3.10+ and SQLite; no real IdP account required.  
> **Suggested Duration:** 120–180 minutes.

## 1. Context

A company has an HR system as its personnel data source, an Identity Lifecycle service receiving **Joiner** events, an Identity Provider (**IdP**), and multiple SaaS applications integrated with Single Sign-On (**SSO**). When HR verifies and a manager approves a new employee, the IAM service must:

1. Store a provisioning request traceable to the approval ticket.
2. Provision only when the start date has arrived.
3. Create exactly **one account** on the IdP; return the IdP's resource ID.
4. Assign only the **least-privilege groups** based on the HR-verified role.
5. Handle network failures, duplicate requests, lost acknowledgments, and detect permission drift.
6. Retain evidence for future **Mover** or **Leaver** operations, especially for removing old groups/permissions.

This lab focuses on **provisioning** (account and permission provisioning and synchronization) after identity initialization. Distinguish three concepts:

| Concept | Responsibility |
|---|---|
| **Identity registry / IAM** | Decides *who* joins the system, *when*, what the *desired permissions* are, and tracks request status. |
| **SCIM / provisioning adapter** | Translates desired state into User/Group creation or update operations at the IdP or applications, handling retries and reconciliation. |
| **IdP / SSO / OIDC or SAML** | Authenticates users, enforces MFA, issues assertions/tokens or SSO sessions; does not automatically guarantee the application has received all SCIM permissions. |

One identity can map to multiple accounts across applications. Never equate "identity exists" with "target account was provisioned successfully" or "user can log in."

### Learning Outcomes

Upon completing this lab, you must be able to explain and demonstrate:

- The difference between `employee_id`/`externalId` from HR, mutable `userName`, and IdP-issued `id`.
- Why provisioning commands require **idempotency**, durable correlation identifiers, tenant boundaries, and an **outbox**.
- Why retrying after a 503 error differs from retrying when the IdP created the User but the ACK was lost.
- How to map **RBAC → managed groups**, and why **ABAC** attributes such as tenant, effective date, and MFA must still be enforced.
- How to detect drift: missing permissions, excess permissions, and mismatched `active` state.
- The limitations of a mock compared to SCIM 2.0 and production deployment requirements.

## 2. Flow Diagram

```mermaid
flowchart LR
    HR["HR / Personnel Verification"] --> J["IAM: Approve Joiner"]
    J --> OB["Provisioning Outbox"]
    OB --> W["Worker / SCIM Adapter"]
    W -->|POST /Users, PATCH /Groups| IDP["IdP / SCIM"]
    IDP -->|resource id, ETag, status| W
    W --> OB
    IDP --> APP["SaaS Applications"]
    APP -. "SSO OIDC/SAML" .-> IDP
    R["Reconciler"] -->|Compare desired / actual| OB
    R --> IDP
    R --> AUD["Audit / Alerts"]
    W --> AUD
```

**Key Principle:** saving the "provisioning intent" is an internal transactional action, whereas calling the IdP is an external network operation that can fail. When a shared distributed transaction is impossible, use a **transactional outbox + idempotent retry + reconciliation** instead of assuming a single HTTP call completes cleanly.

### 2.1. Contract and Trust Boundaries

A sample Joiner event contains:

| Field | Meaning | Control |
|---|---|---|
| `request_id` | Business request ID used for replay protection | Same ID / same payload → ignore; same ID / different payload → conflict |
| `employee_id` | Key from HR system | Used as `externalId` when provisioning; not replaced by email |
| `tenant_id` | Organizational scope | Every query and provisioning operation must be tenant-scoped |
| `work_email` | Login name at applications | Checked for uniqueness within tenant; may change in Mover flow |
| `department`, `job_title` | Approved attributes | Allowed groups computed from RBAC matrix |
| `start_date` | Employment start date | Date not reached → `WAITING_START`, do not provision |
| `hr_verified`, `manager_approved` | Verification/approval signals | Lab simulates via booleans; production verifies from HR/workflow |
| `approval_ticket` | Approval reference | Used for lookup and audit; does not replace authentication |
| `remote_id` | Resource ID returned by IdP | Never inferred from email; stored durably for future PATCH/DELETE |

The source code **does not accept arbitrary permissions from the event JSON**. Only roles defined in the matrix are permitted:

| Department / Job Title | Desired Provisioning Groups |
|---|---|
| Engineering / Developer | `group:all-employees`, `group:engineering-read` |
| Support / Agent | `group:all-employees`, `group:support-read` |
| Finance / Analyst | `group:all-employees`, `group:finance-read` |

These groups are **mock groups**; in real integrations, they must map to the IdP's **Group IDs** and corresponding permissions in target applications. A group with the same name in two tenants is not necessarily the same resource.

## 3. Lab Environment

Requirements: Python 3.10 or higher, standard library only (`argparse`, `sqlite3`, `json`, `uuid`, `hashlib`, `datetime`, `re`). Create a dedicated lab folder:

```text
identity-provisioning-lab/
├── provision_identity.py
├── joiner-2001.json
└── provision-lab.sqlite       # Auto-created when running the program
```

The lab intentionally stores both the **internal outbox** and the **mock IdP state** in a single SQLite file for easy inspection. The program still separates the "provider commits change" transaction from the "IAM records ACK" transaction to simulate lost ACKs. In real systems, both sides reside in separate services/databases communicating over HTTPS.

Do not use real employee data, tokens, or passwords. Sample emails belong to the `example.test` domain.

## 4. Writing the Provisioner and Mock IdP

Create `provision_identity.py` with the following contents.

```python
import argparse
import datetime as dt
import hashlib
import json
import re
import sqlite3
import sys
import uuid
from pathlib import Path

DB = Path("provision-lab.sqlite")

ROLE_GROUPS = {
    ("Engineering", "Developer"): ("group:all-employees", "group:engineering-read"),
    ("Support", "Agent"): ("group:all-employees", "group:support-read"),
    ("Finance", "Analyst"): ("group:all-employees", "group:finance-read"),
}

FIELDS = {
    "request_id", "employee_id", "tenant_id", "work_email", "full_name",
    "department", "job_title", "start_date", "hr_verified",
    "manager_approved", "approval_ticket",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS requests (
    request_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    employee_id TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    payload TEXT NOT NULL,
    state TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    remote_id TEXT,
    last_error TEXT,
    UNIQUE(tenant_id, employee_id)
);

CREATE TABLE IF NOT EXISTS provider_users (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    external_id TEXT NOT NULL,
    username TEXT NOT NULL,
    display_name TEXT NOT NULL,
    department TEXT NOT NULL,
    active INTEGER NOT NULL CHECK (active IN (0, 1)),
    origin_request_id TEXT NOT NULL,
    UNIQUE(tenant_id, external_id),
    UNIQUE(tenant_id, username)
);

CREATE TABLE IF NOT EXISTS provider_groups (
    user_id TEXT NOT NULL REFERENCES provider_users(id) ON DELETE CASCADE,
    group_name TEXT NOT NULL,
    PRIMARY KEY (user_id, group_name)
);

CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at_utc TEXT NOT NULL,
    action TEXT NOT NULL,
    reference TEXT NOT NULL,
    detail TEXT NOT NULL
);
"""


def today_utc():
    return dt.datetime.now(dt.timezone.utc).date()


def log(conn, action, reference, detail):
    conn.execute(
        "INSERT INTO audit(at_utc, action, reference, detail) VALUES (?,?,?,?)",
        (dt.datetime.now(dt.timezone.utc).isoformat(),
         action, reference, detail),
    )


def validate(raw):
    if not isinstance(raw, dict) or set(raw) != FIELDS:
        raise ValueError("BAD_SCHEMA: missing or extra fields")

    e = raw.copy()
    for key in FIELDS - {"hr_verified", "manager_approved"}:
        if not isinstance(e[key], str) or not e[key].strip():
            raise ValueError(f"INVALID_FIELD: {key}")
        e[key] = e[key].strip()

    if e["hr_verified"] is not True or e["manager_approved"] is not True:
        raise ValueError("NOT_APPROVED: missing HR verification/approval")
    if not re.fullmatch(r"REQ-[0-9]{4,8}", e["request_id"]):
        raise ValueError("INVALID_REQUEST_ID")
    if not re.fullmatch(r"EMP-[0-9]{6}", e["employee_id"]):
        raise ValueError("INVALID_EMPLOYEE_ID")
    if not re.fullmatch(r"IAM-[0-9]{4}-[0-9]{4,6}", e["approval_ticket"]):
        raise ValueError("INVALID_APPROVAL_TICKET")
    if e["tenant_id"] not in {"tenant-a", "tenant-b"}:
        raise ValueError("TENANT_NOT_ALLOWED")

    e["work_email"] = e["work_email"].lower()
    if not re.fullmatch(r"[a-z0-9._%+-]+@example\.test", e["work_email"]):
        raise ValueError("EMAIL_NOT_ALLOWED")
    if (e["department"], e["job_title"]) not in ROLE_GROUPS:
        raise ValueError("ROLE_MAPPING_NOT_APPROVED")
    if len(e["full_name"]) > 120:
        raise ValueError("INVALID_FULL_NAME")

    # fromisoformat rejects invalid dates like 2026-02-30.
    date = dt.date.fromisoformat(e["start_date"])
    if date.isoformat() != e["start_date"]:
        raise ValueError("INVALID_START_DATE")
    return e


def expected_groups(e):
    return set(ROLE_GROUPS[(e["department"], e["job_title"])])


def submit(conn, file_path):
    raw = json.loads(Path(file_path).read_text(encoding="utf-8"))
    e = validate(raw)
    payload = json.dumps(e, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"))
    sha = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    state = "WAITING_START" if dt.date.fromisoformat(
        e["start_date"]) > today_utc() else "PENDING"

    with conn:
        old = conn.execute(
            "SELECT payload_sha256 FROM requests WHERE request_id=?",
            (e["request_id"],),
        ).fetchone()
        if old:
            if old["payload_sha256"] != sha:
                raise ValueError("REQUEST_CONFLICT: request_id reused with different payload")
            print("REPLAY_IGNORED: request already exists")
            return

        other = conn.execute(
            "SELECT request_id FROM requests WHERE tenant_id=? AND employee_id=?",
            (e["tenant_id"], e["employee_id"]),
        ).fetchone()
        if other:
            raise ValueError("JOINER_ALREADY_SUBMITTED: Mover/Leaver workflow required")

        conn.execute(
            """INSERT INTO requests(request_id, tenant_id, employee_id,
                payload_sha256, payload, state)
               VALUES (?,?,?,?,?,?)""",
            (e["request_id"], e["tenant_id"], e["employee_id"],
             sha, payload, state),
        )
        log(conn, "REQUEST_ACCEPTED", e["request_id"],
            f"ticket={e['approval_ticket']};state={state}")
    print(f"ENQUEUED: {e['request_id']} state={state}")


def provider_upsert(conn, e):
    """
    Simulates adapter sending SCIM and checking state at the IdP.
    origin_request_id is a MOCK-ONLY marker to verify provenance;
    standard SCIM User does not have this attribute.
    """
    old = conn.execute(
        "SELECT * FROM provider_users WHERE tenant_id=? AND external_id=?",
        (e["tenant_id"], e["employee_id"]),
    ).fetchone()

    if old:
        # Only allow retries of the exact prior Joiner; Mover/Rejoiner needs separate approval.
        same_request = old["origin_request_id"] == e["request_id"]
        same_profile = (
            old["username"] == e["work_email"]
            and old["display_name"] == e["full_name"]
            and old["department"] == e["department"]
            and old["active"] == 1
        )
        if not same_request or not same_profile:
            raise ValueError("REMOTE_CONFLICT: will not overwrite existing account")
        remote_id, mode = old["id"], "REUSED"
    else:
        remote_id = "scim-" + uuid.uuid4().hex
        conn.execute(
            """INSERT INTO provider_users(
                id, tenant_id, external_id, username, display_name,
                department, active, origin_request_id
            ) VALUES (?,?,?,?,?,?,?,?)""",
            (remote_id, e["tenant_id"], e["employee_id"],
             e["work_email"], e["full_name"], e["department"], 1,
             e["request_id"]),
        )
        mode = "CREATED"

    for group in sorted(expected_groups(e)):
        conn.execute(
            "INSERT OR IGNORE INTO provider_groups(user_id, group_name) VALUES (?,?)",
            (remote_id, group),
        )
    return remote_id, mode


def process(conn, fail_once=False, lose_ack=False):
    jobs = conn.execute(
        """SELECT * FROM requests
           WHERE state IN ('PENDING', 'RETRY', 'WAITING_START')
           ORDER BY request_id"""
    ).fetchall()
    failure_injected = False
    ack_lost = False

    for job in jobs:
        e = json.loads(job["payload"])
        if dt.date.fromisoformat(e["start_date"]) > today_utc():
            with conn:
                conn.execute(
                    "UPDATE requests SET state='WAITING_START' WHERE request_id=?",
                    (job["request_id"],),
                )
            print(f"WAITING_START: {job['request_id']}")
            continue

        # 503 occurs before the IdP processes the request.
        if fail_once and not failure_injected:
            failure_injected = True
            with conn:
                conn.execute(
                    """UPDATE requests SET state='RETRY',
                       attempts=attempts+1, last_error='SIMULATED_HTTP_503'
                       WHERE request_id=?""",
                    (job["request_id"],),
                )
                log(conn, "PROVIDER_RETRY", job["request_id"], "HTTP_503")
            print(f"RETRY_503: {job['request_id']}")
            continue

        # Transaction 1: mock IdP commits the account and groups.
        try:
            with conn:
                remote_id, mode = provider_upsert(conn, e)
                log(conn, "PROVIDER_" + mode, job["request_id"], remote_id)
        except (ValueError, sqlite3.IntegrityError) as exc:
            with conn:
                conn.execute(
                    """UPDATE requests SET state='BLOCKED',
                       attempts=attempts+1, last_error=?
                       WHERE request_id=?""",
                    (str(exc), job["request_id"]),
                )
                log(conn, "PROVISION_BLOCKED", job["request_id"], type(exc).__name__)
            print(f"BLOCKED: {job['request_id']} {exc}")
            continue

        # Simulates IdP succeeding but IAM failing to receive the ACK.
        if lose_ack and not ack_lost:
            ack_lost = True
            with conn:
                conn.execute(
                    """UPDATE requests SET state='RETRY',
                       attempts=attempts+1, last_error='SIMULATED_ACK_LOST'
                       WHERE request_id=?""",
                    (job["request_id"],),
                )
                log(conn, "ACK_LOST", job["request_id"], remote_id)
            print(f"ACK_LOST: {job['request_id']} remote_id={remote_id}")
            continue

        # Transaction 2: IAM saves the ACK after knowing the target resource ID.
        with conn:
            conn.execute(
                """UPDATE requests SET state='DONE',
                   attempts=attempts+1, last_error=NULL, remote_id=?
                   WHERE request_id=?""",
                (remote_id, job["request_id"]),
            )
            log(conn, "PROVISION_ACK", job["request_id"], remote_id)
        print(f"PROVISIONED_{mode}: {job['request_id']} remote_id={remote_id}")


def request_status(conn, request_id):
    row = conn.execute(
        """SELECT request_id, tenant_id, employee_id, state,
           attempts, remote_id, last_error FROM requests WHERE request_id=?""",
        (request_id,),
    ).fetchone()
    if not row:
        print("REQUEST_NOT_FOUND")
    else:
        print(json.dumps(dict(row), indent=2, ensure_ascii=False))


def inspect(conn, tenant, employee):
    row = conn.execute(
        "SELECT * FROM provider_users WHERE tenant_id=? AND external_id=?",
        (tenant, employee),
    ).fetchone()
    if not row:
        print("NOT_PROVISIONED")
        return
    groups = sorted(r["group_name"] for r in conn.execute(
        "SELECT group_name FROM provider_groups WHERE user_id=?",
        (row["id"],),
    ).fetchall())
    print(json.dumps({
        "id": row["id"], "tenant_id": row["tenant_id"],
        "externalId": row["external_id"], "userName": row["username"],
        "active": bool(row["active"]), "groups": groups
    }, indent=2, ensure_ascii=False))


def reconcile(conn):
    jobs = conn.execute(
        "SELECT * FROM requests WHERE state='DONE' ORDER BY request_id"
    ).fetchall()
    for job in jobs:
        e = json.loads(job["payload"])
        row = conn.execute(
            "SELECT * FROM provider_users WHERE tenant_id=? AND external_id=?",
            (e["tenant_id"], e["employee_id"]),
        ).fetchone()
        problems = []
        if not row:
            problems.append("MISSING_USER")
        else:
            if row["id"] != job["remote_id"]:
                problems.append("REMOTE_ID_MISMATCH")
            if row["username"] != e["work_email"]:
                problems.append("USERNAME_DRIFT")
            if row["department"] != e["department"]:
                problems.append("DEPARTMENT_DRIFT")
            if row["active"] != 1:
                problems.append("DISABLED_UNEXPECTEDLY")
            actual = {r["group_name"] for r in conn.execute(
                "SELECT group_name FROM provider_groups WHERE user_id=?",
                (row["id"],),
            ).fetchall()}
            if actual != expected_groups(e):
                problems.append("GROUPS_DRIFT")
        result = ",".join(problems) if problems else "OK"
        print(f"{job['request_id']}: {result}")
    if not jobs:
        print("NO_ACKNOWLEDGED_REQUESTS")


def simulate_drift(conn, tenant, employee, add_group, remove_group):
    if bool(add_group) == bool(remove_group):
        raise ValueError("Choose only one of --add-group / --remove-group")
    row = conn.execute(
        "SELECT id FROM provider_users WHERE tenant_id=? AND external_id=?",
        (tenant, employee),
    ).fetchone()
    if not row:
        raise ValueError("Account not found in mock IdP")
    with conn:
        if add_group:
            conn.execute(
                "INSERT OR IGNORE INTO provider_groups VALUES (?,?)",
                (row["id"], add_group),
            )
        else:
            conn.execute(
                "DELETE FROM provider_groups WHERE user_id=? AND group_name=?",
                (row["id"], remove_group),
            )
        log(conn, "LAB_SIMULATED_DRIFT", row["id"],
            "add" if add_group else "remove")
    print("LAB_DRIFT_APPLIED")


def main():
    parser = argparse.ArgumentParser(description="Identity provisioning / SCIM local lab")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    p = sub.add_parser("submit")
    p.add_argument("file")
    p = sub.add_parser("process")
    p.add_argument("--fail-once", action="store_true")
    p.add_argument("--lose-ack", action="store_true")
    p = sub.add_parser("status")
    p.add_argument("request_id")
    p = sub.add_parser("inspect")
    p.add_argument("employee_id")
    p.add_argument("--tenant", required=True)
    sub.add_parser("reconcile")
    p = sub.add_parser("simulate-drift")
    p.add_argument("employee_id")
    p.add_argument("--tenant", required=True)
    p.add_argument("--add-group", default="")
    p.add_argument("--remove-group", default="")
    sub.add_parser("audit")
    args = parser.parse_args()

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        conn.executescript(SCHEMA)
        if args.command == "init":
            print("INITIALIZED: provision-lab.sqlite")
        elif args.command == "submit":
            submit(conn, args.file)
        elif args.command == "process":
            process(conn, args.fail_once, args.lose_ack)
        elif args.command == "status":
            request_status(conn, args.request_id)
        elif args.command == "inspect":
            inspect(conn, args.tenant, args.employee_id)
        elif args.command == "reconcile":
            reconcile(conn)
        elif args.command == "simulate-drift":
            simulate_drift(conn, args.tenant, args.employee_id,
                           args.add_group, args.remove_group)
        elif args.command == "audit":
            for row in conn.execute(
                "SELECT at_utc, action, reference, detail FROM audit ORDER BY id"
            ):
                print(json.dumps(dict(row), ensure_ascii=False))
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, sqlite3.Error, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
```

### 4.1. Why Is This Model Safer Than Standalone User Creation Commands?

- **Accepts only valid requests:** the JSON contract has no `roles` or `groups` fields. Permissions are calculated from an IAM-approved matrix; `group:super-admin` cannot be injected via the HR payload.
- **Prevents duplicate creation from the source:** unique `request_id`, hash detection of same ID with altered content; `(tenant_id, employee_id)` uniqueness prevents a second Joiner from silently changing roles.
- **Prevents takeover of target accounts:** the mock treats an existing account as a valid retry only if `origin_request_id` matches and core attributes have not changed. In real SCIM, `origin_request_id` is not a standard attribute; the connector must maintain a reliable correlation table checking `externalId` and the stored `id`.
- **Limits blast radius:** default role mappings are read-only; no administrative privileges are granted. Identities whose start date has not arrived only have a `WAITING_START` outbox state and no target account.
- **Separates the two commits:** the provider may commit successfully before IAM records the ACK. An idempotent query/provision worker ensures retries do not create a second account.
- **Two-way reconciliation:** "desired" data comes from approved requests; "actual" groups and accounts at the provider must be periodically checked. Discrepancies must be investigated and revoked according to ownership.

## 5. Creating the Input Request

Create the file `joiner-2001.json`:

```json
{
  "request_id": "REQ-2001",
  "employee_id": "EMP-002001",
  "tenant_id": "tenant-a",
  "work_email": "linh.nguyen@example.test",
  "full_name": "Nguyen Thi Linh",
  "department": "Engineering",
  "job_title": "Developer",
  "start_date": "2020-01-01",
  "hr_verified": true,
  "manager_approved": true,
  "approval_ticket": "IAM-2026-2001"
}
```

A past start date lets you run the lab immediately regardless of the execution date. Verification flags are simulated only: **in production, workers must not trust booleans sent by an arbitrary client**; approval results must be supplied by an authenticated HR/workflow service.

Run from the directory containing both files:

```bash
python provision_identity.py init
python provision_identity.py submit joiner-2001.json
python provision_identity.py status REQ-2001
```

Expected output:

```text
INITIALIZED: provision-lab.sqlite
ENQUEUED: REQ-2001 state=PENDING
```

The `status` command must show `state = PENDING`, `attempts = 0`, and `remote_id = null`. At this point **no account exists on the IdP**.

## 6. Testing Three Delivery Scenarios

### 6.1. Provider Returns a Transient Error

```bash
python provision_identity.py process --fail-once
python provision_identity.py status REQ-2001
python provision_identity.py inspect EMP-002001 --tenant tenant-a
```

Expected: `RETRY_503`, `state = RETRY`, `last_error = SIMULATED_HTTP_503`, `attempts = 1`; no target user yet (`NOT_PROVISIONED`). In production this is an example of a **retryable failure**. Exponential backoff, jitter, retry limits, dead-letter queues, circuit breakers, and monitoring are required; the lab code does not schedule retries automatically.

### 6.2. Provider Commits Successfully but ACK Is Lost

```bash
python provision_identity.py process --lose-ack
python provision_identity.py status REQ-2001
python provision_identity.py inspect EMP-002001 --tenant tenant-a
```

Expected: `ACK_LOST`, request remains `RETRY`, but the provider now has a User with:

- `externalId = EMP-002001`.
- `userName = linh.nguyen@example.test`.
- `active = true`.
- Two groups: `group:all-employees` and `group:engineering-read`.

This is the situation that commonly causes duplicate account creation if a worker unconditionally sends `POST /Users`. The target resource must be queried by `externalId`/mapping before deciding to POST or update.

### 6.3. Retrying and Recording the ACK

```bash
python provision_identity.py process
python provision_identity.py status REQ-2001
python provision_identity.py inspect EMP-002001 --tenant tenant-a
python provision_identity.py process
python provision_identity.py reconcile
python provision_identity.py audit
```

Expected:

| Observation | Correct Value |
|---|---|
| Retry command | `PROVISIONED_REUSED` |
| Outbox state | `DONE`, `attempts = 3`, `remote_id` saved |
| Target account | Still **one** account with the same `id` as after step 6.2 |
| Permission groups | Two expected groups, no extra permissions |
| Process command after DONE | Does not reprocess `DONE` jobs |
| Reconcile | `REQ-2001: OK` |
| Audit | Trail of accepted, 503/retry, provider created, lost ACK, provider reused, ACK |

**Note:** `attempts = 3` is the total number of times the lab worker attempted processing: 503, lost ACK, successful ACK. It does not reflect actual HTTP request counts to every endpoint, as the mock simplifies networking.

Resubmit the original request:

```bash
python provision_identity.py submit joiner-2001.json
```

The result must be `REPLAY_IGNORED`; the number of accounts and groups remains unchanged.

## 7. Simulating Access Drift from Policy

In multi-application environments, employees may be assigned permissions directly in an app or have a group removed by mistake. Use the **lab-only** command to introduce drift:

```bash
python provision_identity.py simulate-drift EMP-002001 --tenant tenant-a --add-group group:root-admin
python provision_identity.py inspect EMP-002001 --tenant tenant-a
python provision_identity.py reconcile
```

`reconcile` must report `REQ-2001: GROUPS_DRIFT`. This is an example of **residual or unapproved access** requiring investigation. Do not automatically delete permissions belonging to another system without determining ownership; for groups managed exclusively by the provisioning adapter, excess permissions must be revoked per policy and audited.

To revert **in the mock**, run:

```bash
python provision_identity.py simulate-drift EMP-002001 --tenant tenant-a --remove-group group:root-admin
python provision_identity.py reconcile
```

The result returns to `REQ-2001: OK`. Try removing `group:engineering-read`, running reconcile to detect missing permissions, then re-adding the mock group and reconciling again. The `simulate-drift` commands **do not correspond to any production management API**: they merely modify the simulated database for testing.

### Note on Reconcile

The demonstration code compares **all** groups of the user because the mock IdP only contains groups created by the lab. A real organization may have groups belonging to multiple owners. A production reconciler must distinguish **IAM-managed** groups from out-of-scope groups, verify sensitive permissions, and avoid unapproved revocations. Detecting drift does not automatically mean every change should be auto-remediated.

## 8. Mapping to SCIM 2.0

The lab uses SQLite tables to simulate the provider. When working with a real IdP, the adapter must follow the SCIM 2.0 API **actually supported by the provider**, including `ServiceProviderConfig`, `ResourceTypes`, `Schemas`, filtering, pagination, ETag, and error codes. Do not assume two providers share identical support.

### 8.1. Distinguishing Identifier Fields

| Field | Issued By | Mutable? | Purpose |
|---|---|---|---|
| `employee_id` | HR | Usually kept stable within HR | Source key to identify personnel |
| SCIM User `externalId` | Provisioning client | Maintained stably per integration contract | Look up client-managed resources |
| SCIM User `id` | SCIM service provider | Must be treated as an opaque provider ID | GET/PATCH the exact resource |
| `userName` | Login policy / IdP | Mutable | Username; do not use as a unique internal key across the lifecycle |
| `Group.id` | SCIM service provider | Provider identifier | Update membership without depending on group display name |

`externalId` is a client-supplied attribute, and filter/uniqueness capabilities must be checked per provider. `id` is a server-issued attribute; the adapter must store it alongside tenant/connector scope because the same ID may not be globally meaningful across systems.

### 8.2. User Creation Template

Example request illustrating the logic once provisioning is permitted; URI and token are placeholders only:

```http
POST /scim/v2/Users HTTP/1.1
Host: idp.example.test
Authorization: Bearer <access-token>
Content-Type: application/scim+json
Accept: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "externalId": "EMP-002001",
  "userName": "linh.nguyen@example.test",
  "name": { "formatted": "Nguyen Thi Linh" },
  "displayName": "Nguyen Thi Linh",
  "active": true,
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "employeeNumber": "EMP-002001",
    "department": "Engineering"
  }
}
```

A successful response typically returns HTTP `201 Created` and the SCIM User object containing `id`; it may include `Location` and `meta.version`/ETag depending on provider support. Store the exact `id` returned.

**Tenant is not a standard field in SCIM User core:** tenant scope in the lab example is bound at the **connector, endpoint, or target organization**, rather than adding `tenant_id` to the core schema and assuming every IdP understands it.

### 8.3. Querying Before Creation or After Lost ACK

```http
GET /scim/v2/Users?filter=externalId%20eq%20%22EMP-002001%22 HTTP/1.1
Host: idp.example.test
Authorization: Bearer <access-token>
Accept: application/scim+json
```

The response is a `ListResponse` containing `Resources` and `totalResults`. After `409 Conflict`, timeout, or lost ACK, **do not immediately retry POST indefinitely**. Correlate `externalId`, stored accounts, tenant, and approved HR data; if multiple results or a mismatched account are found, route to investigation.

### 8.4. Assigning Membership via Group

After finding the real `Group.id` and `User.id`:

```http
PATCH /scim/v2/Groups/<group-id> HTTP/1.1
Host: idp.example.test
Authorization: Bearer <access-token>
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [{ "value": "<user-id>" }]
    }
  ]
}
```

Do not send literal `<group-id>`/`<user-id>`; these are placeholders. Check membership before re-issuing PATCH, and handle cases where the group is deleted, the user changes tenant, or the app does not support Groups. Some applications sync users via SCIM but manage authorization via a separate application API.

### 8.5. Changing State Without Deleting Trails

Leaver typically requires immediate access blocking and cleanup of application permissions. Example partial SCIM operation:

```http
PATCH /scim/v2/Users/<user-id> HTTP/1.1
Host: idp.example.test
Authorization: Bearer <access-token>
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    { "op": "replace", "path": "active", "value": false }
  ]
}
```

Do not assume setting `active: false` invalidates all sessions, API keys, refresh tokens, direct grants, or downstream accounts. A production Leaver workflow must include session/token revocation, membership/permission removal, SaaS reconciliation, and audit evidence retention. When modifying versioned resources, use `If-Match`/ETag if supported by the provider to avoid overwriting concurrent updates.

## 9. Negative Tests and Boundary Conditions

Operate on a **copy** of `joiner-2001.json`, saved under a different filename. Avoid reusing the same `request_id`/`employee_id` outside of conflict tests. Test sequentially and record outputs:

| Case | Action | Expected Result |
|---|---|---|
| No approval | Change `manager_approved` to `false`, use new IDs | `NOT_APPROVED`; no request added |
| No HR verification | Change `hr_verified` to `false`, use new IDs | `NOT_APPROVED` |
| Self-request admin permission | Add field `"groups": ["group:root-admin"]` | `BAD_SCHEMA`; no permissions granted |
| Invalid role | Change `job_title` to `Owner`, use new IDs | `ROLE_MAPPING_NOT_APPROVED` |
| Unknown tenant | Change `tenant_id` to `tenant-x`, use new IDs | `TENANT_NOT_ALLOWED` |
| Replay | Resubmit original file after DONE | `REPLAY_IGNORED`; no second User created |
| Same request ID, altered data | Keep `REQ-2001`, edit `full_name` | `REQUEST_CONFLICT` |
| New Joiner for same employee | Use different `request_id`, keep `tenant_id` + `employee_id` | `JOINER_ALREADY_SUBMITTED` |
| Same email, different employee | Use different request/employee but same email in `tenant-a` | After process: `BLOCKED` due to provider uniqueness |
| Same email in another tenant | Use different request/employee and `tenant-b` | Allowed in mock because uniqueness is tenant-scoped; production must follow specific IdP policy |
| Future start date | Use new IDs and `start_date = 2099-01-01` | `WAITING_START`; still `NOT_PROVISIONED` after `process` |
| Lost ACK | Run `process --lose-ack` on a pending request | Provider has user, request stays RETRY; next run must reuse |
| Out-of-policy group assigned | Use `simulate-drift --add-group` | `GROUPS_DRIFT` on reconcile |
| Missing valid group | Use `simulate-drift --remove-group` | `GROUPS_DRIFT` on reconcile |

**Future date test tip:** copy the template, change `request_id` to `REQ-2002`, `employee_id` to `EMP-002002`, `work_email` to `new.person@example.test`, `approval_ticket` to `IAM-2026-2002`, and `start_date` to `2099-01-01`. Run:

```bash
python provision_identity.py submit joiner-2002.json
python provision_identity.py process
python provision_identity.py status REQ-2002
python provision_identity.py inspect EMP-002002 --tenant tenant-a
```

Result: request stays pending, attempts equals 0, and target account does not exist yet. On the actual start date, a production scheduler re-runs the worker; the lab does not alter the system clock and does not activate early.

## 10. From Lab to Production IAM Systems

The lab simulates core mechanisms but does not include the network stack, MFA, real tokens, or IdP operational security guarantees. When deploying:

### 10.1. Provisioning State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING: Valid Joiner, start date reached
    [*] --> WAITING_START: Valid Joiner, before start date
    WAITING_START --> PENDING: start_date reached
    PENDING --> IN_FLIGHT: Worker claims job
    IN_FLIGHT --> DONE: IdP confirms and remote_id saved
    IN_FLIGHT --> RETRY: Timeout / 429 / 5xx / ACK lost
    RETRY --> IN_FLIGHT: Backoff and correlation check
    IN_FLIGHT --> BLOCKED: 409 / unresolvable policy violation
    BLOCKED --> PENDING: Investigated, retry approved
    DONE --> [*]
```

This diagram represents the **recommended production workflow**; the lab code simplifies `IN_FLIGHT`. When an organization runs multiple workers, jobs must be claimed with a lease/lock, idempotency key, timeout, and recovery to prevent two workers from provisioning concurrently. Never retry permanent errors indefinitely.

### 10.2. Boundaries and Controls

| Topic | Requirement |
|---|---|
| **HR source** | Authenticate webhook/queue, verify signatures or mTLS, validate approval authority and HR record version |
| **Secrets / SCIM tokens** | Retrieve from secret manager, least-privilege scopes, rotation, never log tokens; transmit over TLS |
| **SCIM API** | Use pagination on searches, handle `409`, `412`, `429`, `5xx`, retry with backoff, respect rate limits and ETags |
| **Identity mapping** | Store `source employee_id ↔ connector/tenant ↔ remote id`, never infer ID from email; handle existing accounts via ownership checks |
| **Permission approval** | Standard permissions from RBAC, sensitive permissions require approval and SoD; ABAC enforces tenant, status, session, MFA, and context |
| **SSO** | OIDC/SAML requires configuring issuer, audience, signature, expiry; SCIM success does not guarantee a secure login session |
| **Mover** | Compute diff between old and new groups; revoke invalid groups before or concurrently with granting new ones per policy; reconcile residual permissions |
| **Leaver** | Disable, revoke tokens/sessions/keys, remove memberships and direct grants, verify all target applications |
| **Service accounts** | Separate lifecycle, owner, purpose, scope, credential rotation, and expiration date; do not create service accounts via employee Joiner |
| **Audit** | Record event, approver/source, status, errors, target ID, and revocation trail; protect integrity and minimize PII |
| **Reconciliation** | Scheduled runs comparing HR and IdP/apps, detecting orphan accounts, disabled users with active sessions, or excess permissions |

**Distinguishing RBAC from ABAC:** the `group:engineering-read` group provisioned via RBAC is not sufficient to allow all requests. Applications must still verify authenticated tokens/sessions, MFA if required by policy, matching tenant, identity status, and resource attributes. For sensitive permissions, enforce additional contextual conditions and Separation of Duties.

### 10.3. Production Readiness Checklist

- Durable mapping and policy for duplicate/missing `externalId`.
- Separate ACK state tracking; distinguish "sent", "provider received", "synced", and "user can access".
- Retry backoff, job age alerts, dead-letter queue, and provisioning success rate dashboards.
- Tests for lost ACKs, 429 rate limits, concurrent updates, and group drift.
- Group ownership policy and rollback plan for mis-provisioned permissions.
- State verification procedures for Joiner–Mover–Leaver and residual access reviews.

## 11. Deliverables and Evaluation Criteria

Submit a lab folder containing `provision_identity.py`, `joiner-2001.json`, and the test JSON files, accompanied by a brief report including:

1. **Test table** for the cases in Section 9, recording commands, actual states, and PASS/FAIL.
2. **Pre/post-provisioning evidence**: output of `status`, `inspect`, `reconcile`, `audit`; explicitly showing that the remote ID remains unchanged on retry after a lost ACK.
3. **Architecture diagram or screenshot** explaining the flow HR → IAM outbox → SCIM adapter → IdP → SaaS/SSO.
4. **Mapping table** of the three roles to groups, approval basis, and tenant rules.
5. **A 200–300 word paragraph** analyzing how to add Mover/Leaver, manage service accounts, and remediate residual access.

| Criterion | Points |
|---|---:|
| Input contract, verification/approval, blocking early provisioning | 20 |
| Outbox, transient errors, lost ACK, and idempotency | 25 |
| Accurate account/group provisioning, tenant isolation, overwrite protection | 20 |
| Drift reconciliation and understanding of permission revocation | 15 |
| Explanation of SCIM, IdP/SSO, RBAC/ABAC, and auditing | 15 |
| Practical evidence and presentation of results | 5 |
| **Total** | **100** |

**Passing criteria:** A valid Joiner request creates exactly one target account, group permissions match the matrix, replays do not create duplicate accounts, errors/lost ACKs recover safely, excess permissions are detected, and requests before the start date are not provisioned.

### Advanced Discussion Questions

1. A user is created at the IdP, but the request fails to record `remote_id` due to a network drop. What data do you use to distinguish a valid retry from hijacking an existing account?
2. An account transfers from Engineering to Finance and the old group was not revoked. Which components must be updated to remove `group:engineering-read` at both the IdP **and** downstream applications?
3. If a provider does not support filtering by `externalId` or the SCIM Group API, what safe correlation mechanism can the adapter use?
4. A service account belongs to a disbanded team, yet its token still works. What auditing and owner/expiry/revocation processes must be added?
5. Why is "SCIM returned 200/201" still insufficient to guarantee that permissions across all SaaS apps are synchronized and secure?

Building on these project results, you can proceed to design the **Mover** flow to update memberships by role, **Leaver** to revoke access, and a periodic **reconciliation** task to reduce residual permissions across the system.
