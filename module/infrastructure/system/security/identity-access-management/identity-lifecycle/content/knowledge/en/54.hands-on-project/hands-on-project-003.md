# Hands-on Project: Automated Account Provisioning from HR Events

> **Chapter:** Hands-on Project  
> **Topic:** Automate Account Provisioning  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` — IAM identity lifecycle management following Joiner–Mover–Leaver, from verification, account creation, and permission assignment to review, adjustment, and revocation upon role changes; connecting IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing.  
> **Difficulty:** Intermediate | **Duration:** 120–180 minutes | **Requirements:** Python 3.10+, SQLite (standard library).

## 1. Context and Expected Outcomes

A company has an HR system as its personnel data source, an IAM service, and multiple internal applications. When a new employee joins, the organization wants to **automatically create accounts in the right applications, on the right start date, with approved least-privilege permissions**. Doing this manually in each application is slow, risks missing people, creates duplicate accounts, or grants excessive permissions.

This project builds an **event-driven provisioning pipeline**: a verified Joiner event from HR is ingested by IAM; IAM creates a stable identity and policy-derived jobs; workers process each application independently, tolerate failures, store ACKs, and reconcile results. Network errors, lost ACKs, duplicate events, and future start dates must all be handled safely.

The exercise focuses on **automating account provisioning across multiple systems**, the operational step following identity design and provisioning configuration. There is no real IdP connection, real HTTP traffic, real tokens, or real accounts; all providers and HR data are simulated in a local lab.

Upon completion, you should be able to:

1. Convert an approved Joiner into an identity + multiple provisioning jobs within a single transaction.
2. Compute target applications and permissions from an **RBAC** matrix; use effective status and tenant as **ABAC** constraints.
3. Explain the automated flow `WAITING_START → QUEUED → DONE/RETRY/BLOCKED` and the meaning of each state.
4. Demonstrate that retrying after a 503 error or lost ACK **does not create duplicate accounts**.
5. Track accounts per application, compare desired state against actual state, and identify excess permissions.
6. Outline SCIM and IdP/SSO integration steps and an expansion plan for Mover–Leaver, including service accounts.

## 2. Automation Design

```mermaid
flowchart TD
    A["HR sends verified Joiner"] --> B["IAM checks source, approval, schema"]
    B --> C{"Valid and policy has mapping?"}
    C -- "No" --> X["Reject: do not create identity/job"]
    C -- "Yes" --> D["Single transaction: identity + inbox + outbox"]
    D --> E["Scheduled / queue worker"]
    E --> F{"start_date reached?"}
    F -- "No" --> G["WAITING_START"]
    F -- "Yes" --> H["Provision per application"]
    H --> I["IdP / API / SCIM adapter"]
    I --> J{"ACK and remote_id received?"}
    J -- "Yes" --> K["DONE"]
    J -- "Transient error / lost ACK" --> L["RETRY + reconciliation"]
    J -- "Ownership conflict" --> M["BLOCKED: manual handling"]
    L --> E
    K --> N["Metrics, audit, reconciliation"]
    M --> N
```

Creating accounts is a distributed operation. The transaction saving identity/outbox in IAM **cannot span** commits at the IdP or SaaS apps. Therefore, the system uses a **transactional outbox**, controlled retries, correlation keys, and reconciliation. Requests may be delivered at-least-once while minimizing duplicate provisioning side effects (*effectively-once provisioning*).

### 2.1. Application and Permission Matrix

| Department | Job Title | Applications and Permissions |
|---|---|---|
| Engineering | Developer | `work-portal: portal:read`; `source-control: repo:read` |
| Support | Agent | `work-portal: portal:read`; `ticket-system: ticket:read` |
| Finance | Analyst | `work-portal: portal:read`; `finance-ledger: ledger:read` |

Permissions are for simulation only and are all read-level. Do not accept `requested_groups` or `admin` lists from HR events. Sensitive permissions, privileged access, and service accounts require separate workflows with owners/approvals.

### 2.2. From Identity to Accounts

| Key | Source | Role |
|---|---|---|
| `event_id` | HR / event bus | Deduplicates messages; detects same ID with altered content |
| `employee_id` | HR | Personnel key, used as `externalId` for providers |
| `identity_id` | IAM | Stable internal UUID even if email or role changes |
| `work_email` | HR / IdP | Login attribute, mutable; not used as a durable identity key |
| `remote_id` | Target application | Account ID issued by each provider, stored alongside `app_id` and `tenant_id` |
| `tenant_id` | Organization | Boundary preventing cross-tenant queries and account creation |

One person has one identity in IAM but multiple target accounts. An account created at a provider does not mean IAM received the ACK; an existing identity does not mean target accounts exist or can log in via SSO.

## 3. Preparation and Input Event

Create a dedicated lab directory:

```text
auto-account-provision/
├── auto_provision.py
├── joiner-3001.json
└── auto-provision.sqlite     # auto-created when run
```

Save `joiner-3001.json`:

```json
{
  "event_id": "evt-300101",
  "event_type": "JOINER",
  "tenant_id": "tenant-a",
  "employee_id": "EMP-003001",
  "full_name": "Tran Minh Duc",
  "work_email": "duc.tran@example.test",
  "department": "Engineering",
  "job_title": "Developer",
  "start_date": "2020-01-01",
  "hr_verified": true,
  "manager_approved": true,
  "approval_ticket": "IAM-2026-3001"
}
```

A past date lets you run the lab at any time. The `example.test` domain and employee IDs are dummy data. The verification/approval flags in the JSON **are for simulation only**; production must authenticate the HR channel, approvals, and source permissions rather than trusting client-supplied booleans.

## 4. Provisioning Pipeline Source Code

Create `auto_provision.py` as shown below. The program uses SQLite to simulate the identity registry, outbox, audit log, and target applications simultaneously. Each job is processed independently with its own state, while the provider/ACK transaction pair is split to simulate lost acknowledgments.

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

DB = Path("auto-provision.sqlite")
FIELDS = {
    "event_id", "event_type", "tenant_id", "employee_id",
    "full_name", "work_email", "department", "job_title",
    "start_date", "hr_verified", "manager_approved", "approval_ticket",
}
POLICY = {
    ("Engineering", "Developer"): {
        "work-portal": ["portal:read"],
        "source-control": ["repo:read"],
    },
    ("Support", "Agent"): {
        "work-portal": ["portal:read"],
        "ticket-system": ["ticket:read"],
    },
    ("Finance", "Analyst"): {
        "work-portal": ["portal:read"],
        "finance-ledger": ["ledger:read"],
    },
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS inbox (
    event_id TEXT PRIMARY KEY,
    payload_sha256 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS identities (
    tenant_id TEXT NOT NULL,
    employee_id TEXT NOT NULL,
    identity_id TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    work_email TEXT NOT NULL,
    department TEXT NOT NULL,
    job_title TEXT NOT NULL,
    start_date TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('WAITING_START','ELIGIBLE')),
    approval_ticket TEXT NOT NULL,
    PRIMARY KEY (tenant_id, employee_id),
    UNIQUE (tenant_id, work_email)
);
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    employee_id TEXT NOT NULL,
    app_id TEXT NOT NULL,
    scopes_json TEXT NOT NULL,
    state TEXT NOT NULL
      CHECK(state IN ('WAITING_START','QUEUED','RETRY','DONE','BLOCKED')),
    attempts INTEGER NOT NULL DEFAULT 0,
    remote_id TEXT,
    last_error TEXT,
    UNIQUE (tenant_id, employee_id, app_id),
    FOREIGN KEY (tenant_id,employee_id)
      REFERENCES identities(tenant_id,employee_id)
);
CREATE TABLE IF NOT EXISTS remote_accounts (
    remote_id TEXT PRIMARY KEY,
    app_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    external_id TEXT NOT NULL,
    username TEXT NOT NULL,
    scopes_json TEXT NOT NULL,
    origin_event_id TEXT NOT NULL,
    UNIQUE (app_id,tenant_id,external_id),
    UNIQUE (app_id,tenant_id,username)
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at_utc TEXT NOT NULL,
    action TEXT NOT NULL,
    reference TEXT NOT NULL,
    detail TEXT NOT NULL
);
"""


def today_utc():
    return dt.datetime.now(dt.timezone.utc).date()


def audit(conn, action, reference, detail):
    conn.execute(
        "INSERT INTO audit_log(at_utc,action,reference,detail) VALUES (?,?,?,?)",
        (dt.datetime.now(dt.timezone.utc).isoformat(),
         action, reference, detail),
    )


def validate(raw):
    if not isinstance(raw, dict) or set(raw) != FIELDS:
        raise ValueError("INVALID_SCHEMA: missing or extra fields")
    e = raw.copy()
    for field in FIELDS - {"hr_verified", "manager_approved"}:
        if not isinstance(e[field], str) or not e[field].strip():
            raise ValueError(f"INVALID_FIELD: {field}")
        e[field] = e[field].strip()
    if e["event_type"] != "JOINER":
        raise ValueError("ONLY_JOINER_SUPPORTED")
    if not re.fullmatch(r"evt-[A-Za-z0-9-]{4,40}", e["event_id"]):
        raise ValueError("INVALID_EVENT_ID")
    if not re.fullmatch(r"EMP-[0-9]{6}", e["employee_id"]):
        raise ValueError("INVALID_EMPLOYEE_ID")
    if e["tenant_id"] not in {"tenant-a", "tenant-b"}:
        raise ValueError("INVALID_TENANT")
    if not re.fullmatch(r"IAM-[0-9]{4}-[0-9]{4,6}", e["approval_ticket"]):
        raise ValueError("INVALID_TICKET")
    if e["hr_verified"] is not True or e["manager_approved"] is not True:
        raise ValueError("NOT_VERIFIED_OR_APPROVED")
    e["work_email"] = e["work_email"].lower()
    if not re.fullmatch(r"[a-z0-9._%+-]+@example\.test", e["work_email"]):
        raise ValueError("INVALID_LAB_EMAIL")
    if len(e["full_name"]) > 120:
        raise ValueError("INVALID_FULL_NAME")
    if (e["department"], e["job_title"]) not in POLICY:
        raise ValueError("NO_APPROVED_ROLE_MAPPING")
    parsed = dt.date.fromisoformat(e["start_date"])
    if parsed.isoformat() != e["start_date"]:
        raise ValueError("INVALID_START_DATE")
    return e


def ingest(conn, path):
    e = validate(json.loads(Path(path).read_text(encoding="utf-8")))
    canonical = json.dumps(e, sort_keys=True, ensure_ascii=False,
                           separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    waiting = dt.date.fromisoformat(e["start_date"]) > today_utc()
    state = "WAITING_START" if waiting else "QUEUED"

    # Ingest one event and create all jobs in a single transaction.
    with conn:
        old = conn.execute(
            "SELECT payload_sha256 FROM inbox WHERE event_id=?",
            (e["event_id"],),
        ).fetchone()
        if old:
            if old["payload_sha256"] != digest:
                raise ValueError("EVENT_CONFLICT")
            print("EVENT_REPLAY_IGNORED")
            return

        same_person = conn.execute(
            "SELECT 1 FROM identities WHERE tenant_id=? AND employee_id=?",
            (e["tenant_id"], e["employee_id"]),
        ).fetchone()
        if same_person:
            raise ValueError("IDENTITY_EXISTS: Mover/Leaver required")

        identity_id = "sub-" + uuid.uuid4().hex
        conn.execute(
            """INSERT INTO identities(
               tenant_id,employee_id,identity_id,full_name,work_email,
               department,job_title,start_date,state,approval_ticket)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (e["tenant_id"], e["employee_id"], identity_id,
             e["full_name"], e["work_email"], e["department"],
             e["job_title"], e["start_date"],
             "WAITING_START" if waiting else "ELIGIBLE",
             e["approval_ticket"]),
        )
        apps = POLICY[(e["department"], e["job_title"])]
        for app_id in sorted(apps):
            scopes = json.dumps(sorted(apps[app_id]))
            conn.execute(
                """INSERT INTO jobs(
                   event_id,tenant_id,employee_id,app_id,scopes_json,state)
                   VALUES (?,?,?,?,?,?)""",
                (e["event_id"], e["tenant_id"], e["employee_id"],
                 app_id, scopes, state),
            )
        conn.execute(
            "INSERT INTO inbox VALUES (?,?)", (e["event_id"], digest),
        )
        audit(conn, "JOINER_ENQUEUED", e["event_id"],
              f"identity={identity_id};jobs={len(apps)}")
    print(f"INGESTED: {e['event_id']} jobs={len(apps)} state={state}")


def provider_upsert(conn, job):
    """Mock provider; origin_event_id is custom metadata, not SCIM core."""
    existing = conn.execute(
        """SELECT * FROM remote_accounts
           WHERE app_id=? AND tenant_id=? AND external_id=?""",
        (job["app_id"], job["tenant_id"], job["employee_id"]),
    ).fetchone()
    if existing:
        matches = (
            existing["origin_event_id"] == job["event_id"]
            and existing["username"] == job["work_email"]
            and json.loads(existing["scopes_json"]) ==
                json.loads(job["scopes_json"])
        )
        if not matches:
            raise ValueError("REMOTE_CONFLICT: account has different ownership/policy")
        return existing["remote_id"], "REUSED"

    remote_id = "remote-" + uuid.uuid4().hex
    conn.execute(
        """INSERT INTO remote_accounts(
           remote_id,app_id,tenant_id,external_id,username,
           scopes_json,origin_event_id) VALUES (?,?,?,?,?,?,?)""",
        (remote_id, job["app_id"], job["tenant_id"], job["employee_id"],
         job["work_email"], job["scopes_json"], job["event_id"]),
    )
    return remote_id, "CREATED"


def run_worker(conn, as_of, fail_app, lose_ack_app):
    jobs = conn.execute(
        """SELECT j.*,i.work_email,i.start_date FROM jobs j
           JOIN identities i ON i.tenant_id=j.tenant_id
                            AND i.employee_id=j.employee_id
           WHERE j.state IN ('WAITING_START','QUEUED','RETRY')
           ORDER BY j.id"""
    ).fetchall()
    failed_once = False
    ack_lost_once = False
    for job in jobs:
        if dt.date.fromisoformat(job["start_date"]) > as_of:
            print(f"WAITING_START: job={job['id']} app={job['app_id']}")
            continue

        with conn:
            conn.execute(
                """UPDATE identities SET state='ELIGIBLE'
                   WHERE tenant_id=? AND employee_id=? AND state='WAITING_START'""",
                (job["tenant_id"], job["employee_id"]),
            )
            conn.execute(
                "UPDATE jobs SET state='QUEUED' WHERE id=? AND state='WAITING_START'",
                (job["id"],),
            )

        # Transient error: app has not processed the request.
        if fail_app == job["app_id"] and not failed_once:
            failed_once = True
            with conn:
                conn.execute(
                    """UPDATE jobs SET state='RETRY', attempts=attempts+1,
                       last_error='MOCK_HTTP_503' WHERE id=?""",
                    (job["id"],),
                )
                audit(conn, "RETRY", str(job["id"]), "MOCK_HTTP_503")
            print(f"RETRY_503: job={job['id']} app={job['app_id']}")
            continue

        # Commit at (mock) provider independently of IAM's ACK.
        try:
            with conn:
                remote_id, mode = provider_upsert(conn, job)
                audit(conn, "REMOTE_" + mode, str(job["id"]), remote_id)
        except (ValueError, sqlite3.IntegrityError) as exc:
            with conn:
                conn.execute(
                    """UPDATE jobs SET state='BLOCKED', attempts=attempts+1,
                       last_error=? WHERE id=?""",
                    (str(exc), job["id"]),
                )
                audit(conn, "BLOCKED", str(job["id"]), type(exc).__name__)
            print(f"BLOCKED: job={job['id']} reason={exc}")
            continue

        if lose_ack_app == job["app_id"] and not ack_lost_once:
            ack_lost_once = True
            with conn:
                conn.execute(
                    """UPDATE jobs SET state='RETRY', attempts=attempts+1,
                       last_error='MOCK_ACK_LOST' WHERE id=?""",
                    (job["id"],),
                )
                audit(conn, "ACK_LOST", str(job["id"]), remote_id)
            print(f"ACK_LOST: job={job['id']} remote_id={remote_id}")
            continue

        # ACK recorded by IAM after the provider completes.
        with conn:
            conn.execute(
                """UPDATE jobs SET state='DONE', attempts=attempts+1,
                   remote_id=?, last_error=NULL WHERE id=?""",
                (remote_id, job["id"]),
            )
            audit(conn, "PROVISION_ACK", str(job["id"]), remote_id)
        print(f"PROVISIONED_{mode}: job={job['id']} app={job['app_id']}")


def status(conn, tenant, employee):
    person = conn.execute(
        """SELECT identity_id,tenant_id,employee_id,start_date,state
           FROM identities WHERE tenant_id=? AND employee_id=?""",
        (tenant, employee),
    ).fetchone()
    if not person:
        print("IDENTITY_NOT_FOUND")
        return
    jobs = conn.execute(
        """SELECT app_id,state,attempts,remote_id,last_error
           FROM jobs WHERE tenant_id=? AND employee_id=? ORDER BY app_id""",
        (tenant, employee),
    ).fetchall()
    print(json.dumps({
        "identity": dict(person),
        "jobs": [dict(job) for job in jobs]
    }, indent=2, ensure_ascii=False))


def remote(conn, app, tenant, employee):
    account = conn.execute(
        """SELECT remote_id,app_id,tenant_id,external_id,username,scopes_json
           FROM remote_accounts
           WHERE app_id=? AND tenant_id=? AND external_id=?""",
        (app, tenant, employee),
    ).fetchone()
    if not account:
        print("REMOTE_ACCOUNT_NOT_FOUND")
        return
    data = dict(account)
    data["scopes"] = json.loads(data.pop("scopes_json"))
    print(json.dumps(data, indent=2, ensure_ascii=False))


def reconcile(conn):
    jobs = conn.execute(
        "SELECT * FROM jobs WHERE state='DONE' ORDER BY id"
    ).fetchall()
    for job in jobs:
        person = conn.execute(
            """SELECT work_email FROM identities
               WHERE tenant_id=? AND employee_id=?""",
            (job["tenant_id"], job["employee_id"]),
        ).fetchone()
        account = conn.execute(
            """SELECT * FROM remote_accounts
               WHERE app_id=? AND tenant_id=? AND external_id=?""",
            (job["app_id"], job["tenant_id"], job["employee_id"]),
        ).fetchone()
        issues = []
        if not account:
            issues.append("MISSING_REMOTE_ACCOUNT")
        else:
            if account["remote_id"] != job["remote_id"]:
                issues.append("REMOTE_ID_DRIFT")
            if account["username"] != person["work_email"]:
                issues.append("USERNAME_DRIFT")
            if json.loads(account["scopes_json"]) != json.loads(job["scopes_json"]):
                issues.append("PERMISSION_DRIFT")
        print(f"JOB_{job['id']} {job['app_id']}: {','.join(issues) if issues else 'OK'}")
    if not jobs:
        print("NO_COMPLETED_JOBS")


def report(conn):
    rows = conn.execute(
        "SELECT state,COUNT(*) AS total FROM jobs GROUP BY state ORDER BY state"
    ).fetchall()
    total_accounts = conn.execute(
        "SELECT COUNT(*) FROM remote_accounts"
    ).fetchone()[0]
    print(json.dumps({
        "jobs_by_state": {r["state"]: r["total"] for r in rows},
        "remote_accounts": total_accounts,
    }, indent=2))


def main():
    parser = argparse.ArgumentParser(description="IAM auto provisioning lab")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    p = sub.add_parser("ingest")
    p.add_argument("file")
    p = sub.add_parser("run")
    p.add_argument("--as-of", help="YYYY-MM-DD; for lab testing only")
    p.add_argument("--fail-app", default="")
    p.add_argument("--lose-ack-app", default="")
    p = sub.add_parser("status")
    p.add_argument("employee_id")
    p.add_argument("--tenant", required=True)
    p = sub.add_parser("remote")
    p.add_argument("employee_id")
    p.add_argument("--tenant", required=True)
    p.add_argument("--app", required=True)
    sub.add_parser("reconcile")
    sub.add_parser("report")
    sub.add_parser("audit")
    args = parser.parse_args()

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        conn.executescript(SCHEMA)
        if args.command == "init":
            print("INITIALIZED: auto-provision.sqlite")
        elif args.command == "ingest":
            ingest(conn, args.file)
        elif args.command == "run":
            as_of = dt.date.fromisoformat(args.as_of) if args.as_of else today_utc()
            run_worker(conn, as_of, args.fail_app, args.lose_ack_app)
        elif args.command == "status":
            status(conn, args.tenant, args.employee_id)
        elif args.command == "remote":
            remote(conn, args.app, args.tenant, args.employee_id)
        elif args.command == "reconcile":
            reconcile(conn)
        elif args.command == "report":
            report(conn)
        elif args.command == "audit":
            for row in conn.execute(
                "SELECT at_utc,action,reference,detail FROM audit_log ORDER BY id"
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


## 5. Practicing the Normal Provisioning Flow

Run from the lab directory containing the newly created files:

```bash
python auto_provision.py init
python auto_provision.py ingest joiner-3001.json
python auto_provision.py status EMP-003001 --tenant tenant-a
python auto_provision.py report
```

**Expected results after ingest:**

- `ingest` outputs `INGESTED: evt-300101 jobs=2 state=QUEUED`.
- A single `identity_id` of the form `sub-...`.
- Two application jobs in `QUEUED` state: `source-control` and `work-portal`.
- Each job has `attempts=0`, `remote_id=null`; no target accounts exist yet.

Run the worker and inspect the results:

```bash
python auto_provision.py run
python auto_provision.py status EMP-003001 --tenant tenant-a
python auto_provision.py remote EMP-003001 --tenant tenant-a --app work-portal
python auto_provision.py remote EMP-003001 --tenant tenant-a --app source-control
python auto_provision.py reconcile
python auto_provision.py report
```

| Observation | Correct Output |
|---|---|
| Job `source-control` | `DONE`, `attempts=1`, has `remote_id` |
| Job `work-portal` | `DONE`, `attempts=1`, has a different `remote_id` |
| Account `source-control` | `external_id=EMP-003001`, `scopes=["repo:read"]` |
| Account `work-portal` | `external_id=EMP-003001`, `scopes=["portal:read"]` |
| Total remote accounts | **2** |
| Reconciliation | Both jobs `OK` |

Run `python auto_provision.py run` again: no pending jobs, no additional accounts created. Resubmit the event:

```bash
python auto_provision.py ingest joiner-3001.json
```

You should see `EVENT_REPLAY_IGNORED`. If you keep `event_id` but modify `full_name`, the program reports `EVENT_CONFLICT` and leaves identities and accounts unchanged.

In the lab, learners invoke `run` to observe behavior. Production uses schedulers, message consumers, or queue workers that **automatically process** new jobs or scheduled retries.

## 6. Testing Per-Application Failures and Lost ACKs

To run experiments from scratch, create a new lab folder containing the two script/JSON files, or delete only `auto-provision.sqlite` in your personal lab folder after closing the program, then re-run `init` and `ingest`. Never perform delete operations on company data.

### 6.1. One Provider Reports a Transient Error

With a fresh lab database:

```bash
python auto_provision.py init
python auto_provision.py ingest joiner-3001.json
python auto_provision.py run --fail-app source-control
python auto_provision.py status EMP-003001 --tenant tenant-a
python auto_provision.py report
```

| Application | Result |
|---|---|
| `source-control` | `RETRY`, `last_error=MOCK_HTTP_503`, `attempts=1`, no account yet |
| `work-portal` | `DONE`, `attempts=1`, account created |

Failure in the first application does not roll back completed work in the second application. Production must classify errors: `429` and `5xx` are usually retried with backoff; invalid schemas, missing approvals, or ownership conflicts must be routed for investigation.

### 6.2. Provider Created Account but IAM Lost the Response

Continuing from the state in Section 6.1:

```bash
python auto_provision.py run --lose-ack-app source-control
python auto_provision.py status EMP-003001 --tenant tenant-a
python auto_provision.py remote EMP-003001 --tenant tenant-a --app source-control
```

Results to observe:

- Job `source-control` remains `RETRY`, `attempts=2`, `last_error=MOCK_ACK_LOST`, and `remote_id` **on the job** is still `null`.
- The app already has a `source-control` account with a `remote_id` and scope `repo:read`.
- Job `work-portal` remains `DONE` and is not re-executed.

Note the account's `remote_id`. Then run:

```bash
python auto_provision.py run
python auto_provision.py status EMP-003001 --tenant tenant-a
python auto_provision.py remote EMP-003001 --tenant tenant-a --app source-control
python auto_provision.py reconcile
python auto_provision.py report
python auto_provision.py audit
```

The worker must print `PROVISIONED_REUSED` for `source-control`. The job transitions to `DONE`, `attempts=3`, and records **the exact existing remote_id**. Total accounts remain two.

**Design Point:** After a timeout, the client does not know whether the provider committed. Unconditionally re-calling User creation can cause duplicates. The worker must query/correlate the account by durable personnel key, tenant, application, and ownership before creating.

`origin_event_id` in the mock is used to prove creation provenance; it is **not a standard attribute** of SCIM User. Real systems need a reliable mapping table from HR identity to connector/tenant/remote ID.

## 7. Waiting for the Exact Start Date

Create `joiner-future.json` by copying `joiner-3001.json`, then simultaneously changing:

```text
event_id        = evt-300102
employee_id     = EMP-003002
work_email      = future.person@example.test
approval_ticket = IAM-2026-3002
start_date      = 2035-01-01
```

Execute:

```bash
python auto_provision.py ingest joiner-future.json
python auto_provision.py status EMP-003002 --tenant tenant-a
python auto_provision.py run
python auto_provision.py remote EMP-003002 --tenant tenant-a --app source-control
```

Before 2035-01-01, both jobs remain in `WAITING_START`, `attempts=0`, and the app returns `REMOTE_ACCOUNT_NOT_FOUND`. Being approved does not mean early provisioning is permitted.

You can **simulate the effective date in the lab** without modifying the system clock:

```bash
python auto_provision.py run --as-of 2035-01-01
python auto_provision.py status EMP-003002 --tenant tenant-a
python auto_provision.py remote EMP-003002 --tenant tenant-a --app source-control
```

When the worker processes on the simulated date, the jobs complete. `--as-of` is a testing flag and must never be exposed to untrusted clients in production. A trusted clock, scheduler, and timezone policy are required. If HR changes the date or revokes approval before the employee starts, a controlled update flow must cancel or reschedule pending jobs.


## 8. Reconciling Desired State Against Actual State

After jobs complete, run:

```bash
python auto_provision.py reconcile
python auto_provision.py report
python auto_provision.py audit
```

`reconcile` checks every `DONE` job: whether the account still exists, `remote_id` matches, username matches the registry, and actual permissions equal approved permissions.

| Symptom | Possible Cause | Appropriate Handling |
|---|---|---|
| `MISSING_REMOTE_ACCOUNT` | Admin deleted the account while IAM still marks DONE | Determine root cause, approve restoration if identity is still valid |
| `REMOTE_ID_DRIFT` | Account recreated or mapping corrupted | Verify ownership and source before updating mapping |
| `USERNAME_DRIFT` | Email changed outside Mover flow or HR out of sync | Cross-check latest HR record, do not overwrite with stale versions |
| `PERMISSION_DRIFT` | App permission added directly or stripped | Compare against policy, handle excess/missing permissions by ownership |
| Orphan account | Account exists at app without corresponding identity/job | Verify owner and follow quarantine/revocation workflow |

The lab currently reconciles only `DONE` jobs and does not auto-remediate the target database. A real reconciler must also scan for orphan accounts, overdue `RETRY/BLOCKED` jobs, active sessions after Leaver, and actual states across each SaaS app. When drift is detected, do not blindly delete every unfamiliar permission: there may be groups managed by another system or approved temporary permissions. Ownership policies and auditing are required.

### Operational Metrics to Track

- Total jobs by state: `QUEUED`, `WAITING_START`, `RETRY`, `BLOCKED`, `DONE`.
- Latency from HR approval or effective date until each application receives an ACK.
- Failed/overdue job counts, retry counts, errors by connector.
- Provisioning success rate, accounts with permission drift, orphan accounts, unowned accounts.
- Time to revoke permissions/sessions after Mover–Leaver and reconciliation success rate.

The lab's internal report only counts states; production dashboards need alerting thresholds, breakdowns by tenant/app, and incident tracking.

## 9. Transitioning from Mock Adapters to Real SCIM and IdP

### 9.1. Creating Users in Target Applications

When a job becomes due, a SCIM 2.0 connector can send a template request:

```http
POST /scim/v2/Users HTTP/1.1
Host: idp.example.test
Authorization: Bearer <access-token>
Content-Type: application/scim+json
Accept: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "externalId": "EMP-003001",
  "userName": "duc.tran@example.test",
  "displayName": "Tran Minh Duc",
  "active": true
}
```

`<access-token>` is a placeholder. `externalId` is supplied by IAM to correlate with HR; `id` in the response is issued by the service provider and must be stored durably. Tenant scope is enforced by the connector/endpoint and authorization context—do not assume `tenant_id` is a standard SCIM User core field. Each application may use its own proprietary API if it does not support SCIM.

### 9.2. Finding an Existing User After Timeout or Lost ACK

```http
GET /scim/v2/Users?filter=externalId%20eq%20%22EMP-003001%22 HTTP/1.1
Host: idp.example.test
Authorization: Bearer <access-token>
Accept: application/scim+json
```

For providers supporting filters, inspect the `ListResponse` including `Resources` and `totalResults`. Before accepting an existing account as the result of a retry, verify tenant, account ownership, approved HR record, and stored remote ID. Only if not found should you consider POST. If multiple results or an unmatched account appear, block and investigate. Providers may have different filtering and uniqueness rules; verify integration documentation and capabilities.

### 9.3. Assigning Permissions via Groups or Dedicated APIs

After determining `Group.id` and `User.id`, SCIM Group Patch can be used:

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

Values in angle brackets are placeholders for actual resource IDs; do not send them literally. `repo:read` or `portal:read` in the lab represent **RBAC-desired permissions**; they must be mapped to specific groups or authorization APIs. Not all providers support SCIM Groups, ETags, identical filters, or identical PATCH syntax.

### 9.4. Boundary with SSO and ABAC

Provisioning/SCIM manages accounts and permission groups. SSO uses OIDC/SAML to authenticate and issue login sessions. **A successful SCIM call does not guarantee SSO is secure or that the application has applied all permissions.** Application APIs still need to verify valid tokens/sessions, issuer, audience, signature, expiration, tenant, MFA, and authorized permissions on the resource.

```text
ALLOW if and only if:
  identity is in an allowed state and effective date has arrived
  AND session/token is verified, unexpired, and satisfies MFA conditions
  AND session tenant matches resource tenant
  AND RBAC/ABAC permissions at the application allow the operation
  AND no violation of Separation of Duties (SoD) policy
Otherwise: DENY
```

Additionally, `ELIGIBLE` in IAM only means the employee has reached their effective date; a job's `DONE` status proves the worker recorded an ACK, not necessarily that every downstream app has propagated changes immediately.

## 10. Expanding to Mover, Leaver, and Service Accounts

The pipeline currently handles only Joiner. To operate the full lifecycle, versioned events from HR must be processed while preventing stale events from overwriting newer states:

```mermaid
flowchart TD
    A["HR JOINER / MOVER / LEAVER event"] --> B["Verify source + version"]
    B --> C["Compute desired state per policy"]
    C --> D{"Event type"}
    D -- "JOINER" --> E["Create account after start_date"]
    D -- "MOVER" --> F["Revoke old permissions + grant new permissions"]
    D -- "LEAVER" --> G["Disable + revoke sessions/tokens/keys"]
    E --> H["Outbox per app + retry"]
    F --> H
    G --> H
    H --> I["Reconciliation, audit, access review"]
```

| Flow | Mandatory Conditions |
|---|---|
| **Joiner** | HR-verified, validly approved, provisioned on exact date, least privilege, duplicate prevention |
| **Mover** | Compute diff between old/new permissions, revoke old roles before or concurrently with granting new roles, maintain HR version |
| **Leaver** | Block SSO, revoke sessions/refresh tokens/keys, disable account, remove groups across all apps, and verify results |
| **Service account** | Dedicated owner, purpose, scope, and expiry; rotate credentials, never create via employee Joiner |
| **Access review** | Compare actual permissions against roles, owners, expirations, and approvals; remove residual permissions |

A critical scenario: Leaver arrives while a Joiner job is still in `RETRY`. The worker must check the **latest** lifecycle state before every provisioning attempt; stale jobs must be cancelled or marked superseded. Otherwise, a departed employee could have their account reactivated when the worker retries. Systems should prioritize denying at the access enforcement point while revoking asynchronously downstream and reconciling afterward.


## 11. Negative Test Suite and Boundary Conditions

Create copies of the sample JSON for each scenario. When creating a **new** identity, change `event_id`, `employee_id`, `work_email`, and `approval_ticket` simultaneously. When intentionally testing replay/conflict, retain the original event ID.

| Test Case | Action | Required Result |
|---|---|---|
| Valid Joiner | `ingest` then `run` | Two DONE jobs, two accounts with correct scopes |
| Intact replay | Re-`ingest` old JSON | `EVENT_REPLAY_IGNORED`, no new jobs |
| Conflicting Event ID | Keep `event_id`, change `full_name` | `EVENT_CONFLICT` |
| HR unverified | `hr_verified=false`, new IDs | `NOT_VERIFIED_OR_APPROVED` |
| Manager unapproved | `manager_approved=false`, new IDs | `NOT_VERIFIED_OR_APPROVED` |
| Self-request admin | Add `"requested_groups": ["admin"]` | `INVALID_SCHEMA`, no account created |
| Out-of-policy role | `job_title="Administrator"`, new IDs | `NO_APPROVED_ROLE_MAPPING` |
| Unsupported tenant | `tenant_id="tenant-x"` | `INVALID_TENANT` |
| Same employee, new event | Change `event_id`, keep `employee_id` in same tenant | `IDENTITY_EXISTS` |
| Duplicate email in tenant | New employee, keep old email | Unique constraint rejects, transaction rolls back |
| Future start date | `start_date="2035-01-01"`, new IDs | `WAITING_START`, no remote account yet |
| One app fails before commit | `run --fail-app source-control` | One job RETRY, other app's job DONE |
| Lost ACK after commit | `run --lose-ack-app source-control` | Target account exists, job stays RETRY |
| Retry after lost ACK | Subsequent `run` | `PROVISIONED_REUSED`, remote ID unchanged |
| Re-run after DONE | `run` when no pending jobs | Account count does not increase |
| Normal reconciliation | `reconcile` after DONE | Both jobs OK |

A test is marked **PASS** only if both the business outcome and side effects are correct. For instance, with the admin-request payload, you must verify no new account or job appeared; with timeouts, compare `remote_id` before and after retry. Retain `audit` output to prove the sequence: request accepted, error, provider created/reused, ACK.

### Scenarios Requiring Additional Design

The lab code implements a single sequential worker. A real system must also test two workers claiming the same job, out-of-order Mover/Leaver events, IdP returning `409`, `412`, `429`, batches of 10,000 users, retry scheduling, and accounts created outside IAM. These require explicit concurrency control, scheduling, connector authorization, and conflict resolution; never assume a mock fully proves production safety.

## 12. Transitioning from Lab to Operational Systems

| Area | Additional Design Needed |
|---|---|
| **HR source** | Signed or mTLS webhook/queue, verify source, approvals, and transport-level replay protection |
| **Event ordering** | HR version/sequence; prevent stale Joiners from reactivating after Leaver or overwriting Mover |
| **Multiple workers** | Job claiming via lease/lock, timeouts, concurrency limits, transactions, and provider-side unique constraints |
| **Retries** | Exponential backoff, jitter, retry caps, dead-letter queue, honor `Retry-After` |
| **SCIM and APIs** | Inspect `ServiceProviderConfig`, filtering, pagination, ETag/`If-Match`, `409/412/429/5xx` handling |
| **Access control** | Least-privilege RBAC matrix, ABAC on state/tenant/MFA, SoD, high-privilege approvals |
| **Secrets** | TLS, secret manager, least-privilege token scopes, credential rotation, never log secrets |
| **Metrics** | Provisioning success rate, job age, RETRY/BLOCKED counts, latency by app and tenant |
| **Reconciliation** | Compare HR–IAM–IdP–SaaS, detect orphan accounts and residual access |
| **Revocation** | Disable user, revoke sessions/tokens/keys, remove memberships, confirm downstream propagation |
| **Auditing and privacy** | Actor, source, ticket, event ID, remote ID, UTC timestamp; protect integrity and minimize PII |

Do not retry permanent errors indefinitely. A target account with the same email but a different `externalId`, or a role without an approved mapping, must be routed to exception handling. Automation means the system consistently **enforces verified policies and approvals**, not bypassing control steps.

## 13. Deliverables and Grading Rubric

Submit in a lab directory or technical report:

1. Files `auto_provision.py`, `joiner-3001.json`, and test JSON files containing dummy data only.
2. Outputs of `ingest`, `run`, `status`, `remote`, `report`, `reconcile`, and `audit` for the valid flow.
3. Table of results from Section 11 with **input, action, actual result, PASS/FAIL, and reasoning**.
4. Lost ACK evidence: record the remote ID before and after retry, proving total account count remains unchanged.
5. A diagram describing the flow HR → IAM/outbox → scheduler/worker → SCIM/API → IdP/app → access review.
6. A 200–300 word explanation: when a user transfers from Finance to Engineering, how do you revoke `ledger:read` and grant `repo:read` without leaving residual access?

| Criterion | Points |
|---|---:|
| Input contract, approval, and unique identity | 20 |
| Identity + outbox creation in one transaction; multi-app delivery | 20 |
| Start schedule, tenant isolation, and least privilege | 15 |
| Independent retries, lost ACK handling, no duplicates | 20 |
| Reconciliation, auditing, SCIM/SSO and Mover–Leaver understanding | 20 |
| Reproducible evidence | 5 |
| **Total** | **100** |

**Passing criteria:** A valid Joiner creates exactly one identity and the exact accounts defined in the matrix; employees before their start date have no accounts; replays/retries do not duplicate accounts; failure of one provider does not block others; every job has verifiable state and audit trail.

### Extended Discussion Questions

1. If a worker crashes immediately after the provider commits but before writing the ACK, which keys should be queried to recover safely?
2. Two workers process the same job simultaneously: how do leases, transactions, and unique constraints prevent race conditions?
3. If HR's `employee_id` can be reused, what additional durable ID must you introduce?
4. When a Joiner approval is revoked before the start date, which system is responsible for cancelling the job?
5. If an application supports SSO but does not support SCIM, how can account provisioning and reconciliation be automated?
6. If a Leaver arrives while a Joiner job is in RETRY, what condition prevents the worker from re-provisioning revoked permissions?

This hands-on project is complete when the pipeline demonstrates **automated provisioning according to policy, timing, and target applications**, and you prove **failure recovery, zero account duplication, and residual permission tracking**.
