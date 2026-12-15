# Hands-on Project: Adding MFA to the IAM Identity Lifecycle

> **Chapter:** Hands-on Project  
> **Topic:** Adding MFA (Multi-Factor Authentication)  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Context:** Identity lifecycle management following Joiner–Mover–Leaver, from HR verification, account creation, and permission assignment to review, role changes, and access revocation; integrating IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing to reduce residual access.  
> **Format:** Local lab with Python 3.10+ and SQLite; no real IdP system required.  
> **Suggested Duration:** 120–180 minutes.

## 1. Problem Statement and Objectives

A company already has an Identity Provider (IdP) for Single Sign-On (SSO), identity synchronization via SCIM, and Role-Based Access Control (RBAC). However, IAM administrators and invoice approvers still rely on a single login factor. If a password is compromised, an attacker can attempt to misuse accounts holding sensitive privileges.

Your task is to design and practice **adding MFA** into authentication and authorization flows, tied to Joiner–Mover–Leaver lifecycle states. It is not just about prompting for an OTP code: the system must also manage second-factor *enrollment*, proof of possession, authentication freshness, replay protection, brute-force rate limiting, recovery handling, and session invalidation when permissions or identity state change.

In this lab, a **mock** authentication service uses six-digit TOTP codes. Learners run the program locally to observe policy behavior. First-factor authentication is simulated via the learner-controlled `--primary-ok` flag; **there are no real passwords, real IdP, or real MFA assurance**. The option to print TOTP codes directly from the database is also purely educational and must be completely removed in production.

### Expected Outcomes

After completing this project, you will be able to:

1. Distinguish **authentication**, **authorization**, **account provisioning** (SCIM provisioning), **SSO**, and identity lifecycle states.
2. Explain why MFA requires **multiple independent factors** (e.g., password + security key) and why two passwords or a password + security question generally fail to meet strong two-factor requirements.
3. Implement simulated **TOTP enrollment and verification**; understand `otpauth` URIs, shared secrets, 30-second time steps, and clock skew.
4. Block **TOTP replay**, enforce attempt limits, apply temporary lockouts, and prevent recovery code reuse.
5. Enforce **step-up MFA** for sensitive RBAC permissions combined with ABAC conditions (tenant, identity state, effective date, and resource owner).
6. Describe how to configure policies in a real IdP/SSO, prioritizing **phishing-resistant WebAuthn/FIDO2 or passkeys** for administrators and high-risk operations.
7. Handle factor enrollment, recovery, rotation, and session invalidation during Mover/Leaver while maintaining auditing and access reviews.

## 2. Threat Model and Factor Selection

MFA reduces risk when a single factor is compromised, but actual protection depends on factor type, recovery paths, and where verification occurs.

| Method | Factor Type | Advantages | Risks / Limitations |
|---|---|---|---|
| Password | Something you know (*knowledge*) | Ubiquitous | Vulnerable to phishing, reuse, credential stuffing |
| TOTP in authenticator app | Possessed device/secret (*possession*) | Works offline, simple integration | Vulnerable to phishing or real-time code relaying, seed exposure, clock skew |
| WebAuthn/FIDO2 / passkey | Cryptographic key, domain-bound (*possession*, optional user verification) | Strong phishing resistance, no shared TOTP seed | Requires IdP/app support and enrollment/recovery processes |
| SMS OTP | Control of phone number | Easy rollout for some audiences | SIM swap, number hijacking, forwarding, carrier dependency |
| Recovery code | One-time backup code | Enables recovery if authenticator is lost | Leaked codes create a weaker bypass than standard MFA |

**Choice for this project:** TOTP clearly teaches code generation/verification principles and operational controls. For production applications—especially admin privileges—evaluate **phishing-resistant MFA (WebAuthn/FIDO2)** and configure policies so assurance cannot be downgraded via weak recovery paths.

### Separating MFA from Other IAM Components

```mermaid
flowchart TD
  HR["HR-verified Joiner"] --> IAM["Identity lifecycle registry"]
  IAM -->|"Provision User/Group via SCIM"| IDP["IdP"]
  USER["User"] -->|"First factor"| IDP
  USER -->|"MFA: WebAuthn/TOTP"| IDP
  IDP -->|"OIDC/SAML + verified session"| APP["Application"]
  IAM -->|"Role, state, tenant"| PDP["Policy Decision Point"]
  APP --> PDP
  PDP -->|"ALLOW / DENY"| APP
  AUD["Audit / Access review"] --> IAM
  IDP --> AUD
  APP --> AUD
```

- **SCIM** synchronizes accounts and groups; it does not verify that the user physically holds an MFA device.
- **SSO** reuses login results authenticated by the IdP; applications must verify token/assertion issuer, audience, signature, expiration, and authentication level.
- **RBAC** determines what permissions a role holds; **ABAC** adds identity state, tenant, login assurance, MFA age, and resource attributes.
- **Joiner** must enroll MFA via a secure bootstrap; **Mover** may require step-up when gaining new privileges; **Leaver** must lock login, sessions, and relevant authentication factors.
- **Service accounts** do not use employee TOTP for automated authentication; use workload identities or keys/credentials with an owner, scope, expiration, and rotation.

## 3. Business Flows to Implement

### 3.1. Enrolling and Activating MFA

```mermaid
flowchart TD
  A["Session past first factor (simulated)"] --> B{"Identity ACTIVE, start date reached?"}
  B -- "No" --> X["DENY"]
  B -- "Yes" --> C["Generate random TOTP seed"]
  C --> D["Display seed/otpauth once for enrollment"]
  D --> E["User enters TOTP code"]
  E --> F{"Valid and unused code?"}
  F -- "No" --> G["Increment failures, temporary lock on threshold"]
  G --> E
  F -- "Yes" --> H["Enable MFA and generate one-time recovery codes"]
  H --> I["Audit: MFA_ENROLLED, do not log seed/codes"]
```

Never treat "seed generated" as "MFA enrolled." Activate only after the user proves possession of the authenticator with a valid code. In production, factor enrollment and replacement must pass through a trusted session, appropriate strong authentication, and security notifications.

### 3.2. Step-Up MFA for Sensitive Operations

```mermaid
flowchart LR
  LOGIN["First-factor authentication"] --> SESSION["Session with random token"]
  SESSION --> AUTHZ["Access request"]
  AUTHZ --> POLICY{"Has RBAC permission + right tenant?"}
  POLICY -- "No" --> DENY["DENY"]
  POLICY -- "Yes" --> NEED{"Action needs fresh MFA?"}
  NEED -- "No" --> ALLOW["ALLOW"]
  NEED -- "Yes" --> MFA{"Recent and valid MFA?"}
  MFA -- "No" --> STEPUP["Prompt step-up TOTP/WebAuthn"]
  STEPUP --> AUTHZ
  MFA -- "Yes" --> ALLOW
```

For example, viewing the employee portal requires a logged-in session, whereas executing `iam:grant` or `invoice:approve` requires an MFA timestamp within a 5-minute window. A client-sent `mfa=true` flag is insufficient. In production, applications must rely on server-side sessions or verified `amr`/`acr` and `auth_time` claims from the IdP, binding those claims to the session and current policy.

### 3.3. Security Rules for the Lab

| Item | Policy in This Lab |
|---|---|
| First-factor result | Simulated via `--primary-ok`, local use only |
| TOTP | 6 digits, 30-second period, HMAC-SHA1 per RFC 6238 |
| Clock skew | Accepts current step and ±1 adjacent step, controlled |
| Replay prevention | Stores `last_step`, rejects any code from a used or older step |
| Failed attempts | Max 5 consecutive attempts; 5-minute temporary lock |
| Session | Random token, stored hashed; max 30-minute lifetime |
| Step-up | MFA verified within the last 5 minutes |
| Recovery | Random 128-bit backup codes, stored hashed, single-use |
| Permissions | `employee` views portal; `iam_operator` may request role grants; `finance_approver` may request invoice approvals |
| Tenant / lifecycle | ACTIVE only, start date reached, matching tenant |
| Leaver/Mover | Revoke sessions and increment auth version on state/role change |

**Important limitation:** TOTP HMAC-SHA1 remains common in standards-compliant deployments; do not mistake that for phishing-resistant MFA. The lab stores seeds in plaintext in SQLite for visibility; production must protect seeds via encryption/key management and restricted access, never exposing seeds to clients post-enrollment. The `demo-code` command is an educational shortcut absent from real authentication systems.

## 4. Preparation

Install Python 3.10 or newer. The project uses only the standard library and sends no HTTP, email, or SMS traffic. Create a working directory:

```text
iam-mfa-lab/
├── mfa_lab.py
└── mfa-lab.sqlite        # auto-created after init
```

Sample profiles created by `init`:

| Subject | Tenant | Role | State | Scenario |
|---|---|---|---|---|
| `sub-000101` | tenant-a | employee | ACTIVE | View employee portal |
| `sub-000102` | tenant-a | iam_operator | ACTIVE | Grant IAM roles, requires MFA |
| `sub-000103` | tenant-b | finance_approver | ACTIVE | Approve invoices, requires MFA |
| `sub-000104` | tenant-a | employee | PENDING_START | Employee before start date |
| `sub-000105` | tenant-a | employee | DISABLED | Leaver employee |
| `sub-000106` | tenant-b | employee | ACTIVE | Invoice creator in tenant-b |

## 5. Implementing the Simulated MFA System

Create `mfa_lab.py` with the code below. The `lab-move`, `lab-disable`, and `demo-code` commands exist solely to manipulate the simulated environment and are not production endpoints.

```python
import argparse
import base64
import datetime as dt
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import struct
import sys
import time
from pathlib import Path
from urllib.parse import urlencode, quote

DB = Path("mfa-lab.sqlite")
TOTP_STEP = 30
TOTP_DIGITS = 6
MAX_FAILURES = 5
LOCK_SECONDS = 300
SESSION_SECONDS = 1800
STEPUP_SECONDS = 300
BACKUP_COUNT = 5

PERMISSIONS = {
    "employee": {"portal:view"},
    "iam_operator": {"portal:view", "iam:grant"},
    "finance_approver": {"portal:view", "invoice:approve"},
}
SENSITIVE = {"iam:grant", "invoice:approve"}
SEED_USERS = [
    ("sub-000101", "tenant-a", "employee", "ACTIVE", "2020-01-01"),
    ("sub-000102", "tenant-a", "iam_operator", "ACTIVE", "2020-01-01"),
    ("sub-000103", "tenant-b", "finance_approver", "ACTIVE", "2020-01-01"),
    ("sub-000104", "tenant-a", "employee", "PENDING_START", "2099-01-01"),
    ("sub-000105", "tenant-a", "employee", "DISABLED", "2020-01-01"),
    ("sub-000106", "tenant-b", "employee", "ACTIVE", "2020-01-01"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    subject TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    role TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('ACTIVE','PENDING_START','DISABLED')),
    start_date TEXT NOT NULL,
    mfa_secret TEXT,
    mfa_enabled INTEGER NOT NULL DEFAULT 0,
    last_step INTEGER NOT NULL DEFAULT -1,
    failures INTEGER NOT NULL DEFAULT 0,
    lock_until INTEGER NOT NULL DEFAULT 0,
    auth_version INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    subject TEXT NOT NULL REFERENCES users(subject),
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    mfa_at INTEGER,
    auth_version INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS recovery_codes (
    subject TEXT NOT NULL REFERENCES users(subject),
    code_digest TEXT NOT NULL,
    PRIMARY KEY (subject, code_digest)
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at_utc TEXT NOT NULL,
    action TEXT NOT NULL,
    subject TEXT NOT NULL,
    detail TEXT NOT NULL
);
"""


def clock():
    return int(time.time())


def audit(conn, action, subject, detail):
    when = dt.datetime.now(dt.timezone.utc).isoformat()
    conn.execute(
        "INSERT INTO audit(at_utc,action,subject,detail) VALUES (?,?,?,?)",
        (when, action, subject, detail),
    )


def user_by_id(conn, subject):
    row = conn.execute(
        "SELECT * FROM users WHERE subject=?", (subject,)
    ).fetchone()
    if not row:
        raise ValueError("UNKNOWN_SUBJECT")
    return row


def is_active(user, now):
    today = dt.datetime.fromtimestamp(
        now, tz=dt.timezone.utc
    ).date()
    return (user["state"] == "ACTIVE"
            and dt.date.fromisoformat(user["start_date"]) <= today)


def token_digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def recovery_digest(subject, code):
    # High-entropy 128-bit code; digest contains no plaintext.
    raw = (subject + ":" + code.strip().lower()).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def live_session(conn, token, now):
    row = conn.execute(
        "SELECT * FROM sessions WHERE token_hash=?",
        (token_digest(token),),
    ).fetchone()
    if not row:
        raise ValueError("INVALID_SESSION")
    person = user_by_id(conn, row["subject"])
    if (now >= row["expires_at"]
            or row["auth_version"] != person["auth_version"]
            or not is_active(person, now)):
        raise ValueError("SESSION_EXPIRED_OR_REVOKED")
    return row, person


def generate_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def totp_for_step(secret_b32, step):
    padded = secret_b32 + "=" * ((-len(secret_b32)) % 8)
    key = base64.b32decode(padded, casefold=True)
    digest = hmac.new(
        key, struct.pack(">Q", step), hashlib.sha1
    ).digest()
    offset = digest[-1] & 0x0F
    code = int.from_bytes(digest[offset:offset + 4], "big") & 0x7FFFFFFF
    return f"{code % (10 ** TOTP_DIGITS):0{TOTP_DIGITS}d}"


def register_failure(conn, user, now):
    # Reset counter once lock expiration has passed.
    previous = 0 if now >= user["lock_until"] and user["lock_until"] else user["failures"]
    failures = previous + 1
    lock_until = now + LOCK_SECONDS if failures >= MAX_FAILURES else 0
    conn.execute(
        "UPDATE users SET failures=?, lock_until=? WHERE subject=?",
        (failures, lock_until, user["subject"]),
    )
    return "TEMPORARILY_LOCKED" if lock_until else "INVALID_FACTOR"


def verify_totp(conn, user, code, now):
    """Return (bool, reason). Persists replay protection and rate limit in DB."""
    if now < user["lock_until"]:
        return False, "TEMPORARILY_LOCKED"
    if not user["mfa_secret"] or not re.fullmatch(r"[0-9]{6}", code):
        return False, register_failure(conn, user, now)

    current = now // TOTP_STEP
    for step in (current, current - 1, current + 1):
        if step < 0:
            continue
        if hmac.compare_digest(totp_for_step(user["mfa_secret"], step), code):
            if step <= user["last_step"]:
                reason = register_failure(conn, user, now)
                return False, "OTP_REPLAY" if reason != "TEMPORARILY_LOCKED" else reason
            conn.execute(
                """UPDATE users
                   SET last_step=?, failures=0, lock_until=0
                   WHERE subject=?""",
                (step, user["subject"]),
            )
            return True, "TOTP_OK"

    return False, register_failure(conn, user, now)


def init(conn):
    with conn:
        for subject, tenant, role, state, start_date in SEED_USERS:
            conn.execute(
                """INSERT OR IGNORE INTO users(
                    subject,tenant_id,role,state,start_date
                   ) VALUES (?,?,?,?,?)""",
                (subject, tenant, role, state, start_date),
            )
    print("INITIALIZED: mfa-lab.sqlite")


def login(conn, subject, primary_ok):
    # Only simulates the IdP's first-factor authentication result.
    if not primary_ok:
        raise ValueError("PRIMARY_AUTH_REQUIRED")
    now = clock()
    person = user_by_id(conn, subject)
    if not is_active(person, now):
        raise ValueError("IDENTITY_NOT_ELIGIBLE")
    token = secrets.token_urlsafe(32)
    with conn:
        conn.execute(
            """INSERT INTO sessions
               (token_hash,subject,created_at,expires_at,auth_version)
               VALUES (?,?,?,?,?)""",
            (token_digest(token), subject, now, now + SESSION_SECONDS,
             person["auth_version"]),
        )
        audit(conn, "PRIMARY_LOGIN_MOCK", subject, "session_created")
    print("SESSION_TOKEN: " + token)
    print("PRIMARY_ONLY: MFA step-up not yet verified")


def enroll(conn, token):
    now = clock()
    _, person = live_session(conn, token, now)
    if person["mfa_secret"] or person["mfa_enabled"]:
        raise ValueError("MFA_ALREADY_ENROLLED_OR_PENDING")
    secret = generate_secret()
    with conn:
        conn.execute(
            """UPDATE users SET mfa_secret=?, mfa_enabled=0,
               last_step=-1, failures=0, lock_until=0 WHERE subject=?""",
            (secret, person["subject"]),
        )
        audit(conn, "MFA_ENROLL_STARTED", person["subject"], "TOTP")
    label = quote("IAM-Lab:" + person["subject"])
    query = urlencode({
        "secret": secret, "issuer": "IAM-Lab",
        "algorithm": "SHA1", "digits": "6", "period": "30",
    })
    print("DEMO_SECRET_ONCE: " + secret)
    print("OTPAUTH_URI: otpauth://totp/" + label + "?" + query)
    print("PENDING_CONFIRMATION: valid code required to activate MFA")


def demo_code(conn, subject):
    # NEVER deploy this command in production.
    person = user_by_id(conn, subject)
    if not person["mfa_secret"]:
        raise ValueError("TOTP_NOT_ENROLLED")
    print("DEMO_ONLY_TOTP: " + totp_for_step(
        person["mfa_secret"], clock() // TOTP_STEP
    ))


def confirm(conn, token, code):
    now = clock()
    session, person = live_session(conn, token, now)
    if person["mfa_enabled"] or not person["mfa_secret"]:
        raise ValueError("NO_PENDING_MFA_ENROLLMENT")
    with conn:
        valid, reason = verify_totp(conn, person, code, now)
        if not valid:
            audit(conn, "MFA_CONFIRM_DENIED", person["subject"], reason)
        else:
            codes = [secrets.token_hex(16) for _ in range(BACKUP_COUNT)]
            conn.execute(
                "UPDATE users SET mfa_enabled=1 WHERE subject=?",
                (person["subject"],),
            )
            for backup in codes:
                conn.execute(
                    "INSERT INTO recovery_codes VALUES (?,?)",
                    (person["subject"], recovery_digest(person["subject"], backup)),
                )
            conn.execute(
                "UPDATE sessions SET mfa_at=? WHERE token_hash=?",
                (now, session["token_hash"]),
            )
            audit(conn, "MFA_ENROLLED", person["subject"],
                  "TOTP_and_recovery_codes_created")
    if not valid:
        print("MFA_CONFIRM_DENIED: " + reason)
        return
    print("MFA_CONFIRMED: TOTP activated")
    print("BACKUP_CODES_DISPLAY_ONCE:")
    for backup in codes:
        print(backup)
    print("Store backup codes securely; do not place in audit logs or git")



def stepup(conn, token, code):
    now = clock()
    session, person = live_session(conn, token, now)
    if not person["mfa_enabled"]:
        raise ValueError("MFA_NOT_ACTIVE")
    with conn:
        valid, reason = verify_totp(conn, person, code, now)
        if valid:
            conn.execute(
                "UPDATE sessions SET mfa_at=? WHERE token_hash=?",
                (now, session["token_hash"]),
            )
            audit(conn, "MFA_STEPUP_OK", person["subject"], "TOTP")
        else:
            audit(conn, "MFA_STEPUP_DENIED", person["subject"], reason)
    print("MFA_STEPUP_OK" if valid else "MFA_STEPUP_DENIED: " + reason)


def recover(conn, token, code):
    """Use recovery code + primary session, then revoke MFA and sessions."""
    now = clock()
    _, person = live_session(conn, token, now)
    if not person["mfa_enabled"]:
        raise ValueError("MFA_NOT_ACTIVE")
    if now < person["lock_until"]:
        print("RECOVERY_DENIED: TEMPORARILY_LOCKED")
        return

    normalized = code.strip().lower()
    digest = recovery_digest(person["subject"], normalized)
    with conn:
        found = (re.fullmatch(r"[0-9a-f]{32}", normalized) is not None
                 and conn.execute(
                     """SELECT 1 FROM recovery_codes
                        WHERE subject=? AND code_digest=?""",
                     (person["subject"], digest),
                 ).fetchone() is not None)
        if not found:
            reason = register_failure(conn, person, now)
            audit(conn, "RECOVERY_DENIED", person["subject"], reason)
        else:
            # Do not downgrade privileges on recovery: revoke all sessions, clear factor,
            # and force re-enrollment with a fresh primary session.
            conn.execute(
                """UPDATE users SET mfa_secret=NULL, mfa_enabled=0,
                   last_step=-1, failures=0, lock_until=0,
                   auth_version=auth_version+1 WHERE subject=?""",
                (person["subject"],),
            )
            conn.execute(
                "DELETE FROM recovery_codes WHERE subject=?",
                (person["subject"],),
            )
            conn.execute(
                "DELETE FROM sessions WHERE subject=?",
                (person["subject"],),
            )
            audit(conn, "MFA_RECOVERY_RESET", person["subject"],
                  "all_sessions_and_backup_codes_revoked")
    if not found:
        print("RECOVERY_DENIED: " + reason)
    else:
        print("RECOVERY_RESET_OK: log in again and enroll new MFA")


def authorize(conn, token, permission, resource_tenant, owner, target):
    now = clock()
    try:
        session, person = live_session(conn, token, now)
    except ValueError:
        print("POLICY_DENY: SESSION_INVALID_OR_EXPIRED")
        return

    granted = PERMISSIONS.get(person["role"], set())
    reason = "POLICY_SATISFIED"
    if person["tenant_id"] != resource_tenant:
        reason = "TENANT_MISMATCH"
    elif permission not in granted:
        reason = "RBAC_DENIED"
    elif permission in SENSITIVE and (
        not person["mfa_enabled"]
        or session["mfa_at"] is None
        or not (0 <= now - session["mfa_at"] <= STEPUP_SECONDS)
    ):
        reason = "FRESH_MFA_REQUIRED"
    elif permission == "invoice:approve":
        if not owner:
            reason = "MISSING_INVOICE_OWNER"
        elif owner == person["subject"]:
            reason = "SELF_APPROVAL_FORBIDDEN"
        else:
            creator = conn.execute(
                "SELECT tenant_id FROM users WHERE subject=?", (owner,)
            ).fetchone()
            if not creator or creator["tenant_id"] != resource_tenant:
                reason = "UNKNOWN_OR_CROSS_TENANT_OWNER"
    elif permission == "iam:grant":
        if not target:
            reason = "MISSING_TARGET"
        elif target == person["subject"]:
            reason = "SELF_GRANT_FORBIDDEN"
        else:
            recipient = conn.execute(
                "SELECT tenant_id,state FROM users WHERE subject=?", (target,)
            ).fetchone()
            if (not recipient or recipient["tenant_id"] != resource_tenant
                    or recipient["state"] != "ACTIVE"):
                reason = "INVALID_TARGET"

    decision = "POLICY_ALLOW" if reason == "POLICY_SATISFIED" else "POLICY_DENY"
    with conn:
        audit(conn, decision, person["subject"],
              f"permission={permission};reason={reason}")
    print(f"{decision}: {reason}")


def inspect(conn, subject):
    person = user_by_id(conn, subject)
    backup_count = conn.execute(
        "SELECT COUNT(*) FROM recovery_codes WHERE subject=?", (subject,)
    ).fetchone()[0]
    active_sessions = conn.execute(
        """SELECT COUNT(*) FROM sessions
           WHERE subject=? AND expires_at>?""",
        (subject, clock()),
    ).fetchone()[0]
    print(json.dumps({
        "subject": person["subject"],
        "tenant_id": person["tenant_id"],
        "role": person["role"],
        "state": person["state"],
        "mfa_enabled": bool(person["mfa_enabled"]),
        "failed_attempts": person["failures"],
        "lock_until_unix": person["lock_until"],
        "auth_version": person["auth_version"],
        "remaining_recovery_codes": backup_count,
        "stored_sessions": active_sessions,
    }, indent=2, ensure_ascii=False))


def lab_move(conn, subject, new_role):
    # Simulates HR-approved Mover; NO real authorization checks.
    user = user_by_id(conn, subject)
    if not is_active(user, clock()):
        raise ValueError("ONLY_ACTIVE_USERS_CAN_MOVE")
    if new_role not in PERMISSIONS:
        raise ValueError("UNKNOWN_ROLE")
    with conn:
        conn.execute(
            """UPDATE users SET role=?, auth_version=auth_version+1
               WHERE subject=?""",
            (new_role, subject),
        )
        conn.execute("DELETE FROM sessions WHERE subject=?", (subject,))
        audit(conn, "LAB_MOVER", subject, "role_changed_sessions_revoked")
    print("LAB_MOVED: old sessions revoked; login again")


def lab_disable(conn, subject):
    # Simulates HR Leaver: destroys sessions, MFA seed, and backup codes.
    user = user_by_id(conn, subject)
    if user["state"] == "DISABLED":
        print("ALREADY_DISABLED")
        return
    with conn:
        conn.execute(
            """UPDATE users SET state='DISABLED',mfa_secret=NULL,
               mfa_enabled=0,last_step=-1,failures=0,lock_until=0,
               auth_version=auth_version+1 WHERE subject=?""",
            (subject,),
        )
        conn.execute("DELETE FROM sessions WHERE subject=?", (subject,))
        conn.execute("DELETE FROM recovery_codes WHERE subject=?", (subject,))
        audit(conn, "LAB_LEAVER", subject,
              "identity_disabled_factor_and_sessions_revoked")
    print("LAB_DISABLED: factor, recovery codes, sessions revoked")


def show_audit(conn):
    rows = conn.execute(
        """SELECT at_utc,action,subject,detail
           FROM audit ORDER BY id"""
    ).fetchall()
    for row in rows:
        print(json.dumps(dict(row), ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="IAM MFA local lab")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init")
    p = sub.add_parser("login")
    p.add_argument("subject")
    p.add_argument("--primary-ok", action="store_true",
                   help="Simulates IdP primary authentication result")
    p = sub.add_parser("enroll")
    p.add_argument("--session", required=True)
    p = sub.add_parser("demo-code")
    p.add_argument("subject")
    p = sub.add_parser("confirm")
    p.add_argument("--session", required=True)
    p.add_argument("--code", required=True)
    p = sub.add_parser("stepup")
    p.add_argument("--session", required=True)
    p.add_argument("--code", required=True)
    p = sub.add_parser("recover")
    p.add_argument("--session", required=True)
    p.add_argument("--code", required=True)
    p = sub.add_parser("check")
    p.add_argument("--session", required=True)
    p.add_argument("--permission", required=True)
    p.add_argument("--tenant", required=True)
    p.add_argument("--owner", default="")
    p.add_argument("--target", default="")
    p = sub.add_parser("inspect")
    p.add_argument("subject")
    p = sub.add_parser("lab-move")
    p.add_argument("subject")
    p.add_argument("--role", choices=sorted(PERMISSIONS), required=True)
    p = sub.add_parser("lab-disable")
    p.add_argument("subject")
    sub.add_parser("audit")
    args = parser.parse_args()

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        conn.executescript(SCHEMA)
        if args.command == "init":
            init(conn)
        elif args.command == "login":
            login(conn, args.subject, args.primary_ok)
        elif args.command == "enroll":
            enroll(conn, args.session)
        elif args.command == "demo-code":
            demo_code(conn, args.subject)
        elif args.command == "confirm":
            confirm(conn, args.session, args.code)
        elif args.command == "stepup":
            stepup(conn, args.session, args.code)
        elif args.command == "recover":
            recover(conn, args.session, args.code)
        elif args.command == "check":
            authorize(conn, args.session, args.permission,
                      args.tenant, args.owner, args.target)
        elif args.command == "inspect":
            inspect(conn, args.subject)
        elif args.command == "lab-move":
            lab_move(conn, args.subject, args.role)
        elif args.command == "lab-disable":
            lab_disable(conn, args.subject)
        elif args.command == "audit":
            show_audit(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, sqlite3.Error, OverflowError) as exc:
        print(f"LAB_ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
```

### Key Takeaways from the Source Code

- TOTP is generated from a shared secret and time counter: `HMAC(secret, counter)` → dynamic truncation → 6 digits. Adjacent time steps are accepted for clock skew, while `last_step` blocks reuse of an already accepted code.
- `token_urlsafe(32)` generates a random session token; the database stores only the SHA-256 digest of the token, never using email or subject as a token.
- Sessions store `mfa_at` written by the **server** upon verification, distinguishing primary login from fresh step-up MFA. Sensitive permissions require `mfa_at` within 5 minutes.
- Changing roles or disabling an identity increments `auth_version` and deletes sessions. Sessions issued prior to the change become unusable even if unexpired.
- `recovery_codes` stores only hashes of long random backup codes. Using a recovery code in the lab **resets MFA and revokes all sessions**, forcing re-enrollment of a new factor; old codes cannot be reused.
- There is no endpoint for users to self-assign roles, switch tenants, or mark themselves ACTIVE. `lab-move` and `lab-disable` are direct hooks solely for **local individual testing**.


## 6. Running the Lab: Enrolling and Activating MFA

Run the commands below inside `iam-mfa-lab` using dummy data. Session tokens and TOTP codes change between runs, so replace placeholders with actual generated values.

### 6.1. Initializing and Creating a First-Factor Session

```bash
python mfa_lab.py init
python mfa_lab.py inspect sub-000102
python mfa_lab.py login sub-000102 --primary-ok
```

`init` creates six sample subjects. `inspect` shows `mfa_enabled: false` and displays no seed or recovery codes. `login` prints:

```text
SESSION_TOKEN: <a-random-string>
PRIMARY_ONLY: MFA step-up not yet verified
```

Save the token in a safe clipboard for the lab only. Hereafter refer to it as `TOKEN_A`; in commands, replace `TOKEN_A` with the actual string—**do not type the literal text TOKEN_A**. This token represents a session that passed first-factor auth **in the simulation**. In a real system, the server/IdP must verify a password, passkey, or primary auth method rather than trusting a self-declared flag like `--primary-ok`.

Right now, the operator holds the `iam_operator` role but **is not yet permitted to perform sensitive operations**:

```bash
python mfa_lab.py check --session TOKEN_A --permission iam:grant --tenant tenant-a --target sub-000101
```

Required result:

```text
POLICY_DENY: FRESH_MFA_REQUIRED
```

This proves RBAC allows the permission type, while ABAC/MFA blocks the action until sufficient assurance is present.

### 6.2. Enrolling TOTP

```bash
python mfa_lab.py enroll --session TOKEN_A
```

The program prints `DEMO_SECRET_ONCE` and an `otpauth://` URI. With an authenticator app supporting manual secret entry, you can add the lab account using that seed. Do not screenshot the seed into reports, commit it to Git, or share it. If not using a phone, the lab provides a testing-only code generator:

```bash
python mfa_lab.py demo-code sub-000102
```

It prints:

```text
DEMO_ONLY_TOTP: 123456
```

`123456` is an example only; actual codes differ and change every 30 seconds. **The `demo-code` command reads the TOTP secret directly from the database, so it provides no proof of independent factor possession.** It only verifies the algorithm in the lab. A real IdP must never expose an API for users to retrieve seeds or TOTP codes after enrollment.

Use the current six digits:

```bash
python mfa_lab.py confirm --session TOKEN_A --code 123456
python mfa_lab.py inspect sub-000102
```

Replace `123456` with the generated code. If the code expires mid-entry, generate a fresh one and retry within the rate limit. When valid, output prints `MFA_CONFIRMED`, displays **5 backup codes** once, and `inspect` shows `mfa_enabled: true` and `remaining_recovery_codes: 5`. Store backup codes securely offline without including them in submission screenshots.

Once `confirm` succeeds, `TOKEN_A` itself is marked server-side as MFA-verified at that timestamp. You can access sensitive functions **within the 5-minute window**:

```bash
python mfa_lab.py check --session TOKEN_A --permission iam:grant --tenant tenant-a --target sub-000101
```

Expected:

```text
POLICY_ALLOW: POLICY_SATISFIED
```

This result only permits entering the **role-granting workflow**. It has not actually assigned any role yet; a real workflow must still validate the role type, approval ticket, operator authority, SoD, and downstream impact.

## 7. Testing Step-Up, Replay Protection, and Temporary Lockout

### 7.1. A Fresh Primary Session Does Not Inherit MFA

After enrolling MFA, run:

```bash
python mfa_lab.py login sub-000102 --primary-ok
```

Save the new token as `TOKEN_B`. This is a new session with primary auth only, so:

```bash
python mfa_lab.py check --session TOKEN_B --permission portal:view --tenant tenant-a
python mfa_lab.py check --session TOKEN_B --permission iam:grant --tenant tenant-a --target sub-000101
```

Results in order: `POLICY_ALLOW` for `portal:view` and `POLICY_DENY: FRESH_MFA_REQUIRED` for `iam:grant`. In production, an enterprise might require MFA at login for all staff; this lab highlights **step-up** so primary sessions can access low-sensitivity resources.

Obtain a fresh code and step up:

```bash
python mfa_lab.py demo-code sub-000102
python mfa_lab.py stepup --session TOKEN_B --code 654321
python mfa_lab.py check --session TOKEN_B --permission iam:grant --tenant tenant-a --target sub-000101
```

Replace `654321` with the actual code. If the code still falls in the time step used during `confirm`, the system returns `OTP_REPLAY`; wait until the next TOTP interval and fetch a new code, since **each time step is accepted only once per account**. Once step-up succeeds, the sensitive operation is allowed for the policy window.

### 7.2. Reusing a Verified TOTP

Immediately after a successful `stepup`, resend **that exact code** with the same token:

```bash
python mfa_lab.py stepup --session TOKEN_B --code 654321
```

Expected: `MFA_STEPUP_DENIED: OTP_REPLAY` (or `TEMPORARILY_LOCKED` if too many failed attempts occurred previously). `mfa_at` must not be updated to a new timestamp. Meanwhile, the session may retain its earlier valid MFA timestamp until the 5-minute window expires; rejecting a replay does not necessarily revoke an already authenticated session immediately.

TOTP is checked against the current step and two adjacent steps; this window tolerates clock skew while expanding the set of acceptable codes. Therefore, it must be combined with **replay protection**, attempt rate limiting, monitoring, and time synchronization. In distributed systems, replay protection state must be consistent across nodes.

### 7.3. Rate Limiting and Temporary Lockout

Submit five malformed codes, e.g., `ABCDEF`, on a valid MFA-enabled session:

```bash
python mfa_lab.py stepup --session TOKEN_B --code ABCDEF
```

Repeat the command **five times** in the lab. Early attempts fail as invalid factor; upon reaching the threshold, the system reports `TEMPORARILY_LOCKED`. `inspect` displays the failed attempt count and `lock_until_unix`.

```bash
python mfa_lab.py inspect sub-000102
python mfa_lab.py demo-code sub-000102
```

Even a valid TOTP code is rejected until the lockout duration elapses. **You do not need to wait for the lock to expire to complete the lab**: record the state and use a fresh lab directory for subsequent exercises. Production systems need rate limiting by identity, device, IP, and risk, avoiding indefinite lockouts that can be abused for denial of service.

### 7.4. Step-Up Freshness Expiration

`SESSION_SECONDS=1800` means a session can live 30 minutes, while `STEPUP_SECONDS=300` means sensitive MFA verification is valid for at most 5 minutes. When `mfa_at` becomes stale, `check` must return `FRESH_MFA_REQUIRED` for sensitive operations even though the session has not expired. After a new `stepup` with a valid TOTP, the 5-minute window resets.

This is a **fresh authentication** policy. For ultra-high-risk actions, real systems may require re-authentication at the exact moment of action, transaction binding, or explicit confirmation of action details; checking that MFA occurred minutes ago may not suffice.

## 8. Testing Tenant, RBAC, and Dynamic SoD

### 8.1. Blocking Cross-Tenant Access

With a valid session for `sub-000102` in `tenant-a`, invoke:

```bash
python mfa_lab.py check --session TOKEN_B --permission iam:grant --tenant tenant-b --target sub-000106
```

Expected: `POLICY_DENY: TENANT_MISMATCH`, even immediately after valid MFA. This shows MFA does not replace **authorization**. Tenant in the lab is a CLI argument; production must fetch the resource's tenant from verified backend data.

### 8.2. Preventing Self-Privilege Granting

```bash
python mfa_lab.py check --session TOKEN_B --permission iam:grant --tenant tenant-a --target sub-000102
```

When session MFA is fresh, the result is `POLICY_DENY: SELF_GRANT_FORBIDDEN`. If MFA has expired, you will see `FRESH_MFA_REQUIRED` first; step up again before verifying the self-grant restriction. Real systems must also check the **requested role**, approval policy, and Separation of Duties.

### 8.3. Invoice Approval Requires MFA and a Different Creator

Create a separate primary session for `sub-000103` (Finance Approver in `tenant-b`), enroll TOTP, and confirm with a fresh code as in Section 6. Call this session token `TOKEN_FIN`. Then run:

```bash
python mfa_lab.py check --session TOKEN_FIN --permission invoice:approve --tenant tenant-b --owner sub-000106
python mfa_lab.py check --session TOKEN_FIN --permission invoice:approve --tenant tenant-b --owner sub-000103
python mfa_lab.py check --session TOKEN_FIN --permission invoice:approve --tenant tenant-a --owner sub-000101
```

With fresh MFA, the respective results are:

| Request | Result |
|---|---|
| `tenant-b` Manager approves invoice created by someone else in same tenant | `POLICY_ALLOW: POLICY_SATISFIED` |
| Manager self-approves own invoice | `POLICY_DENY: SELF_APPROVAL_FORBIDDEN` |
| `tenant-b` Manager approves `tenant-a` resource | `POLICY_DENY: TENANT_MISMATCH` |

`--owner` only simulates the invoice creator attribute; a production application must load the owner directly from the invoice record and check status, amount, limits, and approval history. Never trust a client-supplied owner field.

## 9. MFA Recovery, Mover, and Leaver

### 9.1. Recovery Using One-Time Backup Codes

Use a code from `BACKUP_CODES_DISPLAY_ONCE` in Section 6 for `sub-000102`. A valid primary session belonging to that exact subject is required—do not use an expired or revoked token.

```bash
python mfa_lab.py recover --session TOKEN_B --code SAVED_BACKUP_CODE
python mfa_lab.py inspect sub-000102
python mfa_lab.py check --session TOKEN_B --permission portal:view --tenant tenant-a
```

Replace `SAVED_BACKUP_CODE` with the actual hex code. Valid results:

- `RECOVERY_RESET_OK`: TOTP secret cleared, `mfa_enabled=false`.
- All recovery codes deleted; old codes cannot be reused.
- Active sessions deleted, `auth_version` incremented.
- Old token `TOKEN_B` returns `POLICY_DENY: SESSION_INVALID_OR_EXPIRED` even for `portal:view`.
- The user must log in again via the first factor and enroll a new authenticator; sensitive actions still require fresh MFA.

**Important:** This is **mock recovery** illustrating why recovery codes must not silently bypass MFA. Production recovery workflows need risk-appropriate identity proofing, alerts to previous contact channels, waiting periods or extra approvals for admins, auditing, and blocks preventing support staff from resetting their own MFA. Exposed recovery codes remain a risk; storage, verification, and attempt rates must be controlled.

### 9.2. Mover: New Permissions Must Re-Evaluate Sessions

Use another lab directory or run after completing the admin-role tests:

```bash
python mfa_lab.py lab-move sub-000102 --role employee
python mfa_lab.py inspect sub-000102
python mfa_lab.py check --session TOKEN_A --permission iam:grant --tenant tenant-a --target sub-000101
```

Results: role changes to `employee`, `auth_version` increments, old sessions are revoked so `check` returns `SESSION_INVALID_OR_EXPIRED`. Log in again in the simulation and test:

```bash
python mfa_lab.py login sub-000102 --primary-ok
```

With the new token, `portal:view` can ALLOW per the new role, while `iam:grant` must return `RBAC_DENIED` **even after fresh MFA**, because the privilege was revoked.

`lab-move` bypasses approval workflows solely to test lifecycle transitions. In production, Mover must come from authenticated/versioned HR, recompute RBAC roles, check SoD, revoke old groups/permissions via SCIM, and update the IdP/apps. If a Mover increases privilege, require appropriate enrollment/step-up assurance rather than merely updating a database role.

### 9.3. Leaver: Locking the Account and Revoking Sessions

```bash
python mfa_lab.py lab-disable sub-000102
python mfa_lab.py inspect sub-000102
python mfa_lab.py login sub-000102 --primary-ok
python mfa_lab.py audit
```

`lab-disable` sets `state=DISABLED`, deletes the TOTP seed, recovery codes, and all sessions, and increments `auth_version`. Subsequent login attempts must be rejected with `IDENTITY_NOT_ELIGIBLE`. Audit logs retain the `LAB_LEAVER` action without storing plaintext OTPs or tokens.

In real systems, Leaver must also disable the user at the IdP, terminate SSO/sessions/refresh tokens, remove SCIM groups, disable direct permissions in SaaS apps, revoke API keys and credentials, reassign service accounts owned by the departing user, and **reconcile residual access**. Clearing TOTP alone does not invalidate downstream sessions and accounts.

### 9.4. Employees Before Start Date or Already Departed

From the initial database, test:

```bash
python mfa_lab.py login sub-000104 --primary-ok
python mfa_lab.py login sub-000105 --primary-ok
```

Both must return `LAB_ERROR: IDENTITY_NOT_ELIGIBLE`. Do not enroll MFA or issue sessions for employees who have not reached their start date, unless the organization has a **dedicated pre-boarding workflow** separated from application access with explicit approval and controls.

## 10. Mandatory Test Suite

Use a separate database or lab directory when running tests that cause irreversible state changes such as Leaver, resets, or temporary lockouts. Record output and PASS/FAIL verdicts, ensuring tokens/OTPs are **redacted** in screenshots or reports.

| Case | Input / Action | Required Result |
|---|---|---|
| Primary unverified | `login` without `--primary-ok` | `PRIMARY_AUTH_REQUIRED` |
| Subject not ACTIVE | `login sub-000104` or `sub-000105` | `IDENTITY_NOT_ELIGIBLE` |
| Sensitive role without MFA | `check iam:grant` in new primary session | `FRESH_MFA_REQUIRED` |
| New enrollment | `enroll` with valid primary session | Seed generated, not yet activated |
| Duplicate enrollment | Second `enroll` while pending/active | `MFA_ALREADY_ENROLLED_OR_PENDING` |
| Confirmation wrong code | `confirm` with wrong OTP | `MFA_CONFIRM_DENIED`, not activated |
| Valid confirmation | `confirm` with valid OTP | MFA enabled, 5 recovery codes created |
| Valid step-up | `stepup` with unused TOTP | `MFA_STEPUP_OK` |
| Replayed TOTP | Resend an already accepted TOTP | `OTP_REPLAY` or locked if too many failures |
| Repeated wrong codes | Submit 5 wrong codes | `TEMPORARILY_LOCKED` |
| Access valid role/tenant/MFA | IAM operator with fresh MFA, different target | `POLICY_ALLOW` |
| Access wrong role | Employee requests `iam:grant` | `RBAC_DENIED` |
| Cross-tenant access | `tenant-a` operator requests `tenant-b` | `TENANT_MISMATCH` |
| Operator self-grant | `target` equals subject | `SELF_GRANT_FORBIDDEN` |
| Finance self-approval | `owner` equals subject | `SELF_APPROVAL_FORBIDDEN` |
| Valid Finance approval | Different owner, same tenant, fresh MFA | `POLICY_ALLOW` |
| Valid recovery | Use backup code in primary session | Factor reset, all sessions revoked |
| Reused recovery code | Reuse code after reset/re-enroll | Rejected |
| Mover | Change operator to employee | Tokens revoked, new role lacks `iam:grant` |
| Leaver | `lab-disable` | No sessions/seed/recovery left, login blocked |
| Audit | `audit` | Event type, subject, result present; no plaintext OTP/token |

**Grading tests:** Do not check only the ALLOW/DENY output. Verify data state introduces no unintended privileges. For instance, an invalid OTP must not update `mfa_at`; successful recovery must destroy old sessions; Leavers must remain unable to log in even if they still know prior TOTP codes.


## 11. Designing Real MFA Deployment with IdP and SSO

The lab demonstrates algorithms and state controls. In enterprise systems, use centrally managed **IdP MFA** so each application does not store seeds and reinvent recovery workflows. Key decisions include:

### 11.1. Policies by Role and Risk

| User Group | Recommended Policy | Rationale |
|---|---|---|
| Regular employees | MFA at SSO login, prefer phishing-resistant methods where feasible | Reduces password leak and phishing risk |
| IAM/Security admins | WebAuthn/FIDO2 or passkeys with user verification, step-up before privilege changes | Operations impact many identities |
| Finance approvers | Fresh MFA before approval, check creator, limits, and tenant | Prevents compromised accounts from self-approving |
| Emergency (*break-glass*) accounts | Dedicated design, strong authentication, oversight, and immediate alerts | Needed if IdP is down without creating default bypasses |
| Service / workload accounts | Machine credentials or federation, owner/scope/rotation | Never enroll interactive human TOTP for automation |

With **OIDC SSO**, you can use `amr`, `acr`, and `auth_time` signals, and request re-authentication via `max_age` or `acr_values` as supported by the IdP. With **SAML**, inspect `AuthnContext` and authentication timestamps if provided and required by policy. Signals are trustworthy only after full token/assertion verification, bound to the right client/audience, session, and context. Never assume an `amr=mfa` string automatically satisfies phishing-resistant requirements; policy must know the specific method and its assurance level.

When step-up is needed for a sensitive action, the application redirects the user to the IdP authentication flow, receives verified results bound to the matching session, and **re-evaluates current permissions and state** before executing the action. Never use a UI "MFA Done" checkbox as a source of truth.

### 11.2. Joiner–Mover–Leaver Cycle and Factor Management

```mermaid
stateDiagram-v2
  [*] --> PENDING_START: HR verified and approved
  PENDING_START --> ENROLLMENT_REQUIRED: Effective date reached
  ENROLLMENT_REQUIRED --> MFA_ACTIVE: Enrolled and proof of possession verified
  MFA_ACTIVE --> STEP_UP: Resource requires high assurance
  STEP_UP --> MFA_ACTIVE: Authentication succeeded
  MFA_ACTIVE --> RECOVERY_REVIEW: Lost authenticator / reset request
  RECOVERY_REVIEW --> ENROLLMENT_REQUIRED: Identity proofed and sessions revoked
  MFA_ACTIVE --> MFA_ACTIVE: Mover, re-evaluate assurance and roles
  MFA_ACTIVE --> DISABLED: Leaver
  DISABLED --> [*]
```

- **Joiner:** HR creates a verified identity; IdP provisions via SCIM; guide MFA enrollment via anti-hijacking bootstrap and confirm factor via challenge; open access only after policy requirements are met.
- **Mover:** if the new role is more sensitive, require elevated MFA assurance before granting the role; if privileges decrease, update groups/policies and revoke/re-evaluate sessions to prevent residual access.
- **Leaver:** disable SSO, sessions, refresh tokens, related keys/credentials, and permissions in each app; delete or retain factor metadata per retention policy. Reconcile applied states.
- **Lost factor / recovery:** re-verify the requester via risk-appropriate workflows; privileged accounts require independent approval, security alerts, and potentially a cooling-off period before sensitive actions.
- **Service identity:** use workload identity, mTLS, or short-lived federation tokens; enforce explicit owners, rotation policies, and expirations; avoid human-held TOTP codes for automated pipelines.

### 11.3. Threat Model Review

| Threat | Design Control |
|---|---|
| Password compromise | Independent MFA; prefer phishing-resistant methods for high privilege |
| Phishing / real-time TOTP proxy | Origin-bound WebAuthn/FIDO2, session verification, and step-up policies |
| OTP code reuse | Shared `last_step`, atomic transactions, rate limiting |
| Continuous OTP brute-force | Account/IP/device rate limits, temporary lockouts, and alerts |
| Lost device or fraudulent reset | Identity-proofed recovery, strong verification, approval, and notifications |
| TOTP seed exposure | Encryption at rest and key management; never log or re-display seeds |
| Cookie or session theft | Secure cookies, session rotation, TTL caps, and revocation on Mover/Leaver |
| Role changed while token retains old rights | Short-lived tokens, live state/permission checks, revocation or introspection |
| MFA bypassed on an API route | Centralized policy enforced at backend/PEP for every sensitive action |
| Clock skew across nodes | NTP, reasonable tolerance, skew auditing, cluster-wide replay protection |
| Downgrade to weak SMS/recovery | Restrict fallback methods, require approved exception processes and monitoring |
| MFA fatigue / push bombing | Context-rich number matching/challenges, rate limits, and phishing-resistant methods |

**Resilience note:** If the IdP is unavailable, do not fall back to bypassing MFA for sensitive operations. Maintain an approved contingency plan with controlled, independently monitored break-glass accounts. Avoid building a global "disable MFA for all users" switch as a default recovery mechanism.

## 12. Lab Limitations and Next Steps

The program intentionally simplifies several areas so learners can read it end to end:

- `--primary-ok` is **learner-controlled input** without real first-factor authentication; production requires IdP/credential verification and spoofing protection.
- `demo-code` reads the seed from the DB to generate TOTP; it **breaks factor independence** and exists solely to verify the algorithm. Never use this pattern in a production-deployable app.
- SQLite stores TOTP seeds in plaintext; production requires encrypting seeds at rest, separating keys from the DB, restricting access, and never exposing seeds post-enrollment.
- CLI flags `--code`/`--session` may appear in shell history or process listings; real interfaces must use secure channels and avoid logging secrets.
- Attempt rate limiting uses single-DB state. Distributed multi-instance deployments need atomic transactions, race protection, and synchronized replay counters/rate limits.
- There is no WebAuthn verification, origin-bound phishing resistance, OIDC tokens, trusted device checks, or attestation. Those require standards-compliant libraries/protocols and IdPs.
- Recovery codes self-reset the factor given a primary session and backup code. Production requires identity proofing and support policies before re-enrollment, especially for admins.
- `lab-move` and `lab-disable` do not authenticate HR sources. In production, only authenticated lifecycle services with event versioning, auditing, and approvals may modify roles/states.
- Audit logs in SQLite can be altered by anyone with host admin access. Production requires centralized audit storage with access controls, integrity protection, and retention policies.
- `invoice:approve` and `iam:grant` only perform **permission checks**, not business transaction processing. Backends must still enforce limits, SoD, idempotency, resource policies, and record outcomes.

To extend this exercise, build an isolated test environment using a sandbox IdP and WebAuthn, replace the mock primary login with a verified authorization flow, inspect assurance claims, and build reconciliation across HR–IAM–IdP–applications.

## 13. Deliverables and Acceptance Criteria

Submissions should include:

1. `mfa_lab.py` plus diagrams/descriptions of enrollment, primary login, step-up, recovery, and trust boundaries.
2. Command outputs for `init`, `login`, `enroll`, `confirm`, `stepup`, `check`, `inspect`, and `audit` with tokens, seeds, OTPs, and recovery codes **redacted**.
3. Test results table from Section 10 showing **initial state, command, expected result, actual result, PASS/FAIL**.
4. Evidence that TOTP codes are rejected on replay, temporary lockouts trigger after repeated failures, and fresh MFA is mandatory for `iam:grant` / `invoice:approve`.
5. Evidence that upon recovery/Mover/Leaver, old tokens stop working and permissions are properly revoked.
6. Production MFA policy proposal specifying where passkeys/FIDO2 are prioritized, recovery mechanics, admin rules, session/step-up lifetimes, and service account handling.
7. A 200–300 word analysis: why successful MFA **does not** prove RBAC/ABAC permissions are valid and why Leaver must revoke both sessions/tokens and application-level permissions.

| Criterion | Points |
|---|---:|
| Proper boundaries for primary auth, MFA, IdP/SSO, and RBAC/ABAC | 15 |
| Enrollment, TOTP, proof of possession, and secure recovery | 20 |
| Replay protection, rate limiting, sessions, and step-up freshness | 20 |
| ALLOW/DENY decisions by permission, tenant, state, and SoD | 20 |
| Mover/Leaver, session revocation, auditing, and residual access | 15 |
| Evidence, report, and production deployment proposals | 10 |
| **Total** | **100** |

**Passing criteria:** Only eligible identities can log in and enroll; valid TOTP is verified and non-reusable; sensitive operations require fresh MFA; tenant and role checks cannot be bypassed by MFA; recovery and Leaver revoke old sessions; learners can explain how IdP/SSO and WebAuthn/FIDO2 provide stronger assurance.

### Discussion Questions

1. Why can a valid TOTP code still be phished within its 30-second window? What security property does WebAuthn change?
2. If two verifier instances receive the same OTP simultaneously, how do you ensure the replay counter commits only once?
3. If an administrator loses both their authenticator and recovery codes, how should recovery be designed without creating a policy-bypass backdoor?
4. A user completed MFA at the IdP, but their admin privileges were just removed due to Mover. What must the application check before executing a command?
5. Why should automated service accounts never use TOTP tied to an operator's personal phone?
6. When Leaver is processed, how do you reconcile to confirm no SaaS accounts, permission groups, refresh tokens, or active sessions remain outside IAM?

This lab is complete when you can **integrate and control MFA as part of the identity lifecycle**, rather than merely bolting an OTP prompt onto a login screen.
