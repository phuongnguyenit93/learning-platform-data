# Hands-on Project: Provisioning Identity in the IAM Lifecycle

> **Topic:** Identity initialization (Joiner) in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** system.  
> **Context:** Identity lifecycle management following Joiner–Mover–Leaver, from verification, account creation, and entitlement assignment to access review and revocation upon role changes; integrating IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing.  
> **Level:** Intermediate | **Suggested Duration:** 90–150 minutes | **Format:** Local lab, no cloud services required.

## 1. Problem Statement and Expected Outcomes

A company has multiple internal applications. Previously, when a new employee joined, administrators manually created accounts in each application, assigned groups based on email, and sometimes granted access before the start date. This approach easily led to duplicate accounts, over-provisioning, and unmonitored residual access.

You are tasked with building an **identity initialization flow for new employees (Joiner)**. The system receives a verified event from HR, checks approvals, creates a stable internal identifier, determines permissions from policy, prepares provisioning requests for the Identity Provider (IdP), and stores audit evidence. If the start date has not yet arrived, the account remains in a pending state with no application permissions.

After completing this project, you will be able to:

1. Distinguish between **identity**, **account**, **authentication**, and **authorization**, especially why email is not a durable identifier key.
2. Process Joiner events according to the principles of **authoritative data sources**, **approval**, **idempotency**, and **fail closed**.
3. Apply **RBAC** to assign baseline permissions and **ABAC** to check status, tenant, and MFA in an access decision.
4. Prepare **SCIM 2.0**-style payloads to provision accounts to the IdP; understand the distinct roles of SCIM, SSO, and OIDC/SAML protocols.
5. Generate an audit trail and demonstrate safe rejection cases, while identifying the additional steps required for production deployment.

**Scope:** This lab implements an *IAM model and SCIM request preview* on a local machine. It does not connect to a real IdP, verify real identity documents, issue OIDC tokens, or automatically create service accounts. Those operations are represented by clear integration boundaries.

## 2. System Design

### 2.1. Joiner Flow

```mermaid
flowchart TD
    A["HR: Joiner event"] --> B{"Verified and approved?"}
    B -- "No" --> X["Reject, do not create identity"]
    B -- "Yes" --> C{"Event ID already processed?"}
    C -- "Duplicate, same payload" --> Y["Ignore safely"]
    C -- "Duplicate, different payload" --> Z["Report conflict error"]
    C -- "No" --> D["Create stable subject and internal profile"]
    D --> E{"Start date reached?"}
    E -- "No" --> F["PENDING_START: do not grant permissions"]
    E -- "Yes" --> G["ACTIVE: apply role matrix"]
    G --> H["Outbox: SCIM User + desired permissions"]
    F --> I["Audit log"]
    H --> I
    I --> J["Reporting / policy check"]
```

In a real deployment environment, an outbox processor sends provisioning commands via SCIM or an API supported by the IdP/application, records the result, and retries safely. The IdP manages login sessions via SSO (e.g., OIDC or SAML), while applications check access permissions according to roles and session attributes. **SCIM performs provisioning/synchronization; it does not replace SSO login functionality.**

### 2.2. Data Contract

| Field | Meaning | Rules |
|---|---|---|
| `event_id` | Key to prevent duplicate event processing | Same ID and same data: ignore; same ID and different data: error |
| `employee_id` | Employee identifier from HR source | Unique; used as `externalId` during SCIM sync |
| `subject` | Internal ID for the identity | UUID generated once; do not use email as the key |
| `work_email` | Login name / contact attribute | Normalized to lowercase; must be unique, may change during Mover |
| `tenant_id` | Organizational boundary | Must belong to the allowed set of tenants |
| `department`, `job_title` | Verified HR attributes | Looked up in RBAC matrix; do not accept arbitrary permission lists from the event |
| `start_date` | Effective date | Before this date: `PENDING_START`, no permissions |
| `hr_verified`, `manager_approved`, `approval_ticket` | Input condition evidence | Lab uses simulated flags; production must verify evidence/issuing source |
| `status` | Lifecycle state | `PENDING_START` → `ACTIVE`; Mover/Leaver steps extended later |

Minimal permission matrix used in this lab:

| Department | Job Title | Permissions when ACTIVE |
|---|---|---|
| Engineering | Developer | `base:employee`, `repo:read` |
| Support | Agent | `base:employee`, `ticket:read` |
| Finance | Analyst | `base:employee`, `ledger:read` |

No matching row in the matrix → **reject automatic provisioning** and route for policy review. There are no administrative privileges in the default Joiner flow.

## 3. Preparation

Install **Python 3.10 or higher**. Only standard libraries are used: `argparse`, `datetime`, `sqlite3`, `json`, `hashlib`, and `uuid`. Create a dedicated working directory, for example `iam-identity-lab`. All `.py`, `.json` files and the database below are created **inside the learner's lab directory**, not in repository configuration files.

Structure upon completion:

```text
iam-identity-lab/
├── identity_lab.py
├── joiner-001.json
└── identity-lab.sqlite       # automatically created after running
```

## 4. Building the Identity Provisioning Program

Create the file `identity_lab.py` with the full contents below. SQLite simulates the identity registry, permission group membership table, outbox, and audit log. The `BEGIN IMMEDIATE` transaction ensures duplicate checking and identity creation remain consistent within the single-process/database lab scope.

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

DB_PATH = Path("identity-lab.sqlite")
CORE_SCIM = "urn:ietf:params:scim:schemas:core:2.0:User"
ENTERPRISE_SCIM = "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"

ROLE_MATRIX = {
    ("Engineering", "Developer"): ("base:employee", "repo:read"),
    ("Support", "Agent"): ("base:employee", "ticket:read"),
    ("Finance", "Analyst"): ("base:employee", "ledger:read"),
}

REQUIRED_FIELDS = {
    "event_id", "event_type", "employee_id", "full_name",
    "work_email", "tenant_id", "department", "job_title",
    "manager_id", "start_date", "hr_verified", "manager_approved",
    "approval_ticket",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS identities (
    subject TEXT PRIMARY KEY,
    employee_id TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    work_email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    tenant_id TEXT NOT NULL,
    department TEXT NOT NULL,
    job_title TEXT NOT NULL,
    manager_id TEXT NOT NULL,
    start_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('PENDING_START','ACTIVE')),
    approval_ticket TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS roles (
    subject TEXT NOT NULL REFERENCES identities(subject),
    role TEXT NOT NULL,
    PRIMARY KEY (subject, role)
);
CREATE TABLE IF NOT EXISTS processed_events (
    event_id TEXT PRIMARY KEY,
    payload_sha256 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT NOT NULL UNIQUE REFERENCES identities(subject),
    payload TEXT NOT NULL,
    delivery_state TEXT NOT NULL DEFAULT 'PENDING'
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at_utc TEXT NOT NULL,
    action TEXT NOT NULL,
    subject TEXT NOT NULL,
    detail TEXT NOT NULL
);
"""


def utc_today():
    return dt.datetime.now(dt.timezone.utc).date()


def audit(conn, action, subject, detail):
    timestamp = dt.datetime.now(dt.timezone.utc).isoformat()
    conn.execute(
        "INSERT INTO audit_log(at_utc, action, subject, detail) VALUES (?,?,?,?)",
        (timestamp, action, subject, detail),
    )


def validate(raw):
    if not isinstance(raw, dict) or set(raw) != REQUIRED_FIELDS:
        raise ValueError("Invalid event schema: missing or extra fields")
    e = raw.copy()
    for field in REQUIRED_FIELDS - {"hr_verified", "manager_approved"}:
        if not isinstance(e[field], str) or not e[field].strip():
            raise ValueError(f"Invalid field: {field}")
        e[field] = e[field].strip()

    e["work_email"] = e["work_email"].lower()
    if e["event_type"] != "JOINER":
        raise ValueError("This lab only processes JOINER events")
    if not re.fullmatch(r"evt-[A-Za-z0-9-]{6,36}", e["event_id"]):
        raise ValueError("Invalid event_id")
    if not re.fullmatch(r"EMP-[0-9]{6}", e["employee_id"]):
        raise ValueError("Invalid employee_id")
    if not re.fullmatch(r"EMP-[0-9]{6}", e["manager_id"]):
        raise ValueError("Invalid manager_id")
    if e["employee_id"] == e["manager_id"]:
        raise ValueError("Employee cannot be their own manager")
    if not re.fullmatch(r"[a-z0-9._%+-]+@example\.test", e["work_email"]):
        raise ValueError("Lab email must belong to example.test")
    if e["tenant_id"] not in {"tenant-a", "tenant-b"}:
        raise ValueError("Unsupported tenant")
    if (e["department"], e["job_title"]) not in ROLE_MATRIX:
        raise ValueError("No RBAC policy defined for this position")
    if e["hr_verified"] is not True or e["manager_approved"] is not True:
        raise ValueError("Missing HR verification or manager approval")
    if not re.fullmatch(r"IAM-[0-9]{4}-[0-9]{4,6}", e["approval_ticket"]):
        raise ValueError("Invalid approval_ticket")
    dt.date.fromisoformat(e["start_date"])
    if len(e["full_name"]) > 120:
        raise ValueError("Full name too long")
    return e


def scim_preview(row):
    """Generates payload only; does not send over network or create a real account."""
    return {
        "operation": "UPSERT_USER_PREVIEW",
        "scim_user": {
            "schemas": [CORE_SCIM, ENTERPRISE_SCIM],
            "externalId": row["employee_id"],
            "userName": row["work_email"],
            "displayName": row["full_name"],
            "active": True,
            ENTERPRISE_SCIM: {
                "employeeNumber": row["employee_id"],
                "department": row["department"],
            },
        },
        "desired_app_roles": list(ROLE_MATRIX[
            (row["department"], row["job_title"])
        ]),
    }


def provision_intent(conn, row):
    for role in ROLE_MATRIX[(row["department"], row["job_title"])]:
        conn.execute(
            "INSERT OR IGNORE INTO roles(subject, role) VALUES (?,?)",
            (row["subject"], role),
        )
    conn.execute(
        "INSERT OR IGNORE INTO outbox(subject, payload) VALUES (?,?)",
        (row["subject"], json.dumps(scim_preview(row), ensure_ascii=False)),
    )


def joiner(conn, filename):
    e = validate(json.loads(Path(filename).read_text(encoding="utf-8")))
    canonical = json.dumps(e, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        old = conn.execute(
            "SELECT payload_sha256 FROM processed_events WHERE event_id=?",
            (e["event_id"],),
        ).fetchone()
        if old:
            if old["payload_sha256"] != digest:
                raise ValueError("CONFLICT: event_id already exists with different payload")
            print("REPLAY_IGNORED: event already processed")
            return

        existing = conn.execute(
            "SELECT subject FROM identities WHERE employee_id=?",
            (e["employee_id"],),
        ).fetchone()
        if existing:
            raise ValueError("DUPLICATE: employee_id already exists; Mover flow required")

        subject = "id-" + uuid.uuid4().hex
        status = "ACTIVE" if dt.date.fromisoformat(e["start_date"]) <= utc_today() else "PENDING_START"
        conn.execute(
            """INSERT INTO identities
            (subject,employee_id,full_name,work_email,tenant_id,department,
             job_title,manager_id,start_date,status,approval_ticket)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (subject, e["employee_id"], e["full_name"], e["work_email"],
             e["tenant_id"], e["department"], e["job_title"], e["manager_id"],
             e["start_date"], status, e["approval_ticket"]),
        )
        conn.execute(
            "INSERT INTO processed_events VALUES (?,?)",
            (e["event_id"], digest),
        )
        if status == "ACTIVE":
            row = conn.execute(
                "SELECT * FROM identities WHERE subject=?", (subject,)
            ).fetchone()
            provision_intent(conn, row)
        audit(conn, "JOINER_CREATED", subject, f"ticket={e['approval_ticket']};status={status}")
    print(f"CREATED: {e['employee_id']} subject={subject} status={status}")


def activate(conn, employee_id):
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT * FROM identities WHERE employee_id=?", (employee_id,)
        ).fetchone()
        if row is None:
            raise ValueError("employee_id not found")
        if row["status"] == "ACTIVE":
            print("ALREADY_ACTIVE")
            return
        if dt.date.fromisoformat(row["start_date"]) > utc_today():
            raise ValueError("start_date not yet reached; early activation forbidden")
        conn.execute(
            "UPDATE identities SET status='ACTIVE' WHERE subject=?",
            (row["subject"],),
        )
        updated = conn.execute(
            "SELECT * FROM identities WHERE subject=?", (row["subject"],)
        ).fetchone()
        provision_intent(conn, updated)
        audit(conn, "JOINER_ACTIVATED", row["subject"], "start_date_reached")
    print(f"ACTIVATED: {employee_id}")


def inspect(conn, employee_id):
    row = conn.execute(
        "SELECT * FROM identities WHERE employee_id=?", (employee_id,)
    ).fetchone()
    if row is None:
        raise ValueError("employee_id not found")
    roles = conn.execute(
        "SELECT role FROM roles WHERE subject=? ORDER BY role", (row["subject"],)
    ).fetchall()
    outbox = conn.execute(
        "SELECT delivery_state FROM outbox WHERE subject=?", (row["subject"],)
    ).fetchone()
    summary = {
        "subject": row["subject"],
        "employee_id": row["employee_id"],
        "status": row["status"],
        "tenant_id": row["tenant_id"],
        "roles": [item["role"] for item in roles],
        "outbox": outbox["delivery_state"] if outbox else "NONE",
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))


def authorize(conn, employee_id, tenant, role, mfa):
    """Simulates policy check; does not verify real MFA/tokens."""
    row = conn.execute(
        "SELECT subject, tenant_id, status FROM identities WHERE employee_id=?",
        (employee_id,),
    ).fetchone()
    has_role = bool(row and conn.execute(
        "SELECT 1 FROM roles WHERE subject=? AND role=?",
        (row["subject"], role),
    ).fetchone())
    allowed = bool(row and row["status"] == "ACTIVE"
                   and row["tenant_id"] == tenant and has_role and mfa)
    print("POLICY_ALLOW" if allowed else "POLICY_DENY")


def dispatch_preview(conn):
    with conn:
        pending = conn.execute(
            "SELECT id, payload FROM outbox WHERE delivery_state='PENDING' ORDER BY id"
        ).fetchall()
        for item in pending:
            print(json.dumps(json.loads(item["payload"]), indent=2, ensure_ascii=False))
            conn.execute(
                "UPDATE outbox SET delivery_state='SIMULATED' WHERE id=?",
                (item["id"],),
            )
    print(f"SIMULATED_COUNT={len(pending)}")


def main():
    parser = argparse.ArgumentParser(description="IAM Joiner local lab")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    p = sub.add_parser("joiner")
    p.add_argument("file")
    p = sub.add_parser("activate")
    p.add_argument("employee_id")
    p = sub.add_parser("inspect")
    p.add_argument("employee_id")
    p = sub.add_parser("authorize")
    p.add_argument("employee_id")
    p.add_argument("--tenant", required=True)
    p.add_argument("--role", required=True)
    p.add_argument("--mfa", action="store_true")
    sub.add_parser("dispatch")
    sub.add_parser("audit")
    args = parser.parse_args()

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        conn.executescript(SCHEMA)
        if args.command == "init":
            print(f"INITIALIZED: {DB_PATH}")
        elif args.command == "joiner":
            joiner(conn, args.file)
        elif args.command == "activate":
            activate(conn, args.employee_id)
        elif args.command == "inspect":
            inspect(conn, args.employee_id)
        elif args.command == "authorize":
            authorize(conn, args.employee_id, args.tenant, args.role, args.mfa)
        elif args.command == "dispatch":
            dispatch_preview(conn)
        elif args.command == "audit":
            rows = conn.execute(
                "SELECT at_utc,action,subject,detail FROM audit_log ORDER BY id"
            ).fetchall()
            for row in rows:
                print(dict(row))
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, sqlite3.Error, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
```

### Why Does the Code Have These Controls?

- **Authoritative source:** only fields belonging to the HR contract are permitted; events with extra fields such as `requested_roles` are rejected so callers cannot self-assign `admin`. In a real environment, the `hr_verified` and `manager_approved` flags must be verified via the HR channel/approval workflow, not trusted from user-submitted JSON.
- **Idempotency:** the `processed_events` table stores a hash of the canonicalized payload; replaying the same event does not generate additional accounts or outbox entries. Reusing an event ID with altered data is rejected.
- **Stable identifier:** `subject` is generated once, independent of name, email, and job title; `employee_id` links the identity with HR.
- **Least privilege:** roles are derived solely from the `(department, job_title)` matrix; `PENDING_START` accounts have no roles yet.
- **Outbox pattern:** storing the provisioning intent and profile in the same transaction prevents saving an identity while forgetting the sync request. A real dispatcher also requires timeouts, retries, reconciliation, and ACK handling.
- **Auditing:** creation/activation events carry UTC timestamps and ticket references. The lab does not claim that SQLite logs are tamper-proof; real systems must store logs in tamper-resistant storage with access controls and a retention policy.

## 5. Creating a Sample Joiner Event

Create the file `joiner-001.json`:

```json
{
  "event_id": "evt-JOIN-000421",
  "event_type": "JOINER",
  "employee_id": "EMP-000421",
  "full_name": "Nguyen Minh An",
  "work_email": "an.nguyen@example.test",
  "tenant_id": "tenant-a",
  "department": "Engineering",
  "job_title": "Developer",
  "manager_id": "EMP-000100",
  "start_date": "2020-01-01",
  "hr_verified": true,
  "manager_approved": true,
  "approval_ticket": "IAM-2026-0421"
}
```

The year 2020 ensures the start date has already passed when you run the lab. `example.test` is an example domain, not a real mailbox. The approval flags here only simulate valid HR input.

Run from the lab directory:

```bash
python identity_lab.py init
python identity_lab.py joiner joiner-001.json
python identity_lab.py inspect EMP-000421
```

Key results you must observe:

- `CREATED: EMP-000421 ... status=ACTIVE`.
- `subject` has the form `id-...` and is not equal to the email.
- `roles` contains exactly `base:employee` and `repo:read`.
- `outbox` is `PENDING` before simulating dispatch.

Next, run:

```bash
python identity_lab.py dispatch
python identity_lab.py inspect EMP-000421
python identity_lab.py audit
```

The `dispatch` command prints the simulated request containing `scim_user.schemas`, `externalId`, `userName`, `active`, and `desired_app_roles`. The outbox state transitions to `SIMULATED`, meaning **the preview was printed**, with no confirmation from a real IdP.

**Note on SCIM:** `scim_user` is the representation of the SCIM User object; `desired_app_roles` is adapter-specific authorization policy information. In a real integration, roles must be mapped to SCIM Groups, dedicated authorization APIs, or IdP-specific mechanisms; do not assume Groups/roles are written directly into User attributes across all providers. Use `externalId` as the correlation key while also storing the resource ID returned by the IdP.

## 6. Testing Access Conditions

Use the `authorize` command to test ABAC rules layered on top of RBAC. In the lab, the `--mfa` flag represents **an MFA-verified session**; it does not perform MFA itself.

```bash
# Has role, correct tenant, ACTIVE status, and MFA flag: allowed
python identity_lab.py authorize EMP-000421 --tenant tenant-a --role repo:read --mfa

# Wrong tenant: denied
python identity_lab.py authorize EMP-000421 --tenant tenant-b --role repo:read --mfa

# Missing MFA flag: denied
python identity_lab.py authorize EMP-000421 --tenant tenant-a --role repo:read

# Lacks requested permission: denied
python identity_lab.py authorize EMP-000421 --tenant tenant-a --role ledger:read --mfa
```

The expected outputs in order are:

```text
POLICY_ALLOW
POLICY_DENY
POLICY_DENY
POLICY_DENY
```

In a production system, tenant and session state must come from verified sources (tokens with verified signature/issuer/audience, session, or policy decision point), not directly from caller-supplied CLI arguments.

## 7. Mandatory Failure Scenarios

Copy `joiner-001.json` into separate test files in the lab directory, edit them for each scenario, and compare the results. Use a new **event_id** and **employee_id** for each new identity; reuse the event ID only when intentionally testing replay or conflict.

| Scenario | Action | Required Result |
|---|---|---|
| Valid replay | Re-run `joiner joiner-001.json` without modifying the file | `REPLAY_IGNORED`, no identity or outbox entry added |
| Conflicting Event ID | Keep the old `event_id`, change `full_name` | `CONFLICT` error, processed data is not updated |
| Same employee, new event | Change `event_id` while keeping `employee_id` | `DUPLICATE` error; employee updates belong to the Mover flow |
| Unverified | Use new IDs, set `hr_verified: false` | Error, no identity created |
| Unapproved | Use new IDs, set `manager_approved: false` | Error, no identity created |
| Unknown permission request | Add `"requested_roles": ["admin"]` | Schema error, no permissions granted |
| Role not in matrix | Use new IDs, change `job_title` to `Administrator` | Policy error, no self-granted permissions |
| Future start date | Use new IDs, set `start_date: "2099-01-01"` | `PENDING_START`, empty roles, no outbox entry |
| Early activation | Call `activate` on a `PENDING_START` employee | Error "start_date not yet reached", status unchanged |
| Duplicate email | Use a new employee while keeping the old email | SQLite rejects uniqueness; transaction is rolled back |

To verify the pending state, for example, create `joiner-future.json` by copying the sample file and changing `event_id`, `employee_id`, `work_email`, `approval_ticket`, and `start_date` simultaneously as follows:

```text
event_id        = evt-JOIN-000422
employee_id     = EMP-000422
work_email      = future.nguyen@example.test
approval_ticket = IAM-2026-0422
start_date      = 2099-01-01
```

Then run:

```bash
python identity_lab.py joiner joiner-future.json
python identity_lab.py inspect EMP-000422
python identity_lab.py activate EMP-000422
python identity_lab.py authorize EMP-000422 --tenant tenant-a --role repo:read --mfa
```

Observe `PENDING_START`, `roles: []`, `outbox: NONE`, the early activation error, and `POLICY_DENY`. You can practice the valid activation flow with **a simulated future event whose date has arrived** in an isolated test environment or by adding a controlled mock clock; do not edit the database directly to bypass policy.

## 8. Extended Architecture for Production Systems

The lab focuses on Joiner, but the data is designed in the spirit of **identity lifecycle management**. When deploying to a real environment, the adjacent flows must be addressed:

| Component / Flow | Required Implementation |
|---|---|
| **HR and verification** | Use authenticated webhooks, digital signatures/mTLS, transport-level replay protection; confirm employee, manager, and ticket from authoritative sources |
| **IdP and SSO** | Correlate `externalId` with a stable subject; configure MFA, OIDC/SAML, session policies, and token lifecycle |
| **SCIM / provisioning** | Safe upsert, store SCIM resource `id`, handle 409/429/5xx errors, retry with backoff, dead-letter queue, and reconciliation |
| **RBAC / ABAC** | Separation of Duties policies, approval for sensitive permissions, tenant/device/MFA checks, periodic access reviews |
| **Mover** | Update HR attributes; recompute roles; **revoke old permissions** before or concurrently with granting new ones; control residual access |
| **Leaver** | Disable accounts and sessions, revoke refresh tokens/keys, remove memberships, strip application access, retain audit records per policy |
| **Service accounts** | Assign owner, purpose, expiration date, dedicated scope, secret rotation, and revocation procedure; do not create service accounts as employees |
| **Auditing / security** | Forward logs to an immutable SIEM or tamper-restricted system; minimize PII, restrict read access, monitor anomalies |

A real access decision should take the following form:

```text
ALLOW if and only if:
  identity.status == ACTIVE
  AND session.authenticated == true
  AND session.mfa_satisfied == true
  AND identity.tenant_id == resource.tenant_id
  AND requested_permission belongs to effective permissions
  AND no violation of risk / separation of duties policy
Otherwise: DENY
```

Internal identity management systems and IdPs can experience **synchronization lag**. Therefore, an internal `ACTIVE` status and `SIMULATED` outbox state must not be treated as proof that the account exists, that the user can log in, or that permissions are effective in the target application. A production system must store distinct provisioning states such as `PENDING`, `ACKNOWLEDGED`, and `FAILED` and run periodic reconciliation.

## 9. Deliverables and Completion Criteria

Submit in the lab directory or a short report:

1. The `identity_lab.py` file, one valid Joiner JSON, and the negative test JSONs (using dummy data).
2. Screenshots or command transcripts of `joiner`, `inspect`, `dispatch`, and `audit`; redact personal data if replacing sample data.
3. A results table for the scenarios in Section 7, recording **PASS/FAIL**, actual output, and root cause.
4. A diagram or 150–300 word description explaining the responsibilities of HR, IAM service, IdP, SCIM, SSO, and applications when an employee starts work.
5. Answers to two design questions: **(a)** Why must changing an email not change `subject`? **(b)** Why should an already succeeded Joiner event not be reused to update permissions when that person transfers departments?

Self-assessment rubric:

| Criterion | Points |
|---|---:|
| Valid data, unique identifier, correct state creation | 25 |
| Idempotency, conflict prevention, and rollback | 20 |
| Least-privilege RBAC + ABAC constraints | 20 |
| Understanding of SCIM payload, outbox, and IdP/SSO boundaries | 20 |
| Auditing, failure testing, and Mover/Leaver explanation | 15 |
| **Total** | **100** |

**Passing criteria:** Valid flows create a single unique identity; all error scenarios grant no additional permissions; future identities remain inactive; authorization checks role/tenant/MFA accurately; the learner can explain why permission revocation is required during Mover and Leaver.

### Extension Questions

- If two Joiner events for the same employee arrive concurrently with different `event_id` values, what do uniqueness and transactions handle? At multi-service scale, what locking or unique constraint mechanisms do you need?
- If the IdP receives the account creation command but the system loses connection before recording the ACK, how can you retry without creating two accounts?
- If HR modifies the start date or manager approval is revoked while the identity is pending, what workflow ensures status and permissions are recomputed?
- When an employee transfers from Finance to Engineering, how do you detect and remove the previously granted `ledger:read` permission at both the IdP and target applications?

This hands-on lab is complete when you have demonstrated both **correct initialization** and **safe rejection**, establishing the foundation to expand into Mover, Leaver, and residual access reviews.
