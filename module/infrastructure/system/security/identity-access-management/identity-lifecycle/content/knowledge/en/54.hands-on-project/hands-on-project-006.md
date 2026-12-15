# Hands-on Project: Setting Up SSO with OpenID Connect

> **Chapter:** Hands-on Project  
> **Topic:** Setting Up SSO  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Learning Context:** Identity lifecycle management in IAM following Joiner–Mover–Leaver, from verification and identity creation to provisioning, access review, and revocation on role change. Connects HR, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and residual access.  
> **Suggested Duration:** 120–180 minutes | **Level:** Intermediate | **Environment:** Python 3.10+ and SQLite, running locally.

## 1. Real-World Problem

An organization operates two applications: **Work Portal** for employees and **Finance Console** for authorized finance staff. Currently each application has its own login system. When a new employee joins (Joiner), administrators must create and revoke passwords in multiple places. When an employee changes departments (Mover) or leaves (Leaver), old login sessions may persist. Therefore, the company wants to deploy **Single Sign-On (SSO)** via an Identity Provider (IdP).

You are tasked with building an **OpenID Connect (OIDC) Authorization Code Flow with PKCE S256**, featuring two applications acting as **Relying Parties (RPs)** and a simulated IdP. Users log in once at the IdP, then access another application using the valid IdP session. Each application independently verifies login claims and permissions before creating its own session.

The exercise must also demonstrate several details often overlooked when configuring SSO:

- **SSO does not replace authorization.** Valid authentication at the IdP does not mean the user is allowed into Finance Console.
- **SCIM does not replace OIDC.** SCIM synchronizes accounts, groups, and status; OIDC handles login and session identity.
- **MFA is an authentication assurance condition.** Sensitive applications need appropriate MFA policies; MFA results must come from a verified IdP.
- **Sessions must follow the identity lifecycle.** Role changes or departures must invalidate old sessions and permissions, even if initial tokens have not expired.

### Expected Outcomes

After this lab, you will be able to:

1. Identify **issuer**, **client ID**, **redirect URI**, **scope**, authorization/token endpoints, **ID token**, **nonce**, **state**, and **PKCE**.
2. Explain why each RP must be registered with an **exact redirect URI** and strictly validate the ID token's `iss`, `aud`, signature, expiration, and `nonce`.
3. Configure a simulation where two applications share the same IdP yet maintain **separate application sessions** and distinct access rules.
4. Demonstrate that a user can **SSO from Portal to Finance**, while Finance access remains blocked if role or MFA conditions are unmet.
5. Simulate failures: mismatched `state`, replayed authorization code, invalid PKCE, and ID tokens with invalid issuer/audience/nonce/signature/expiration.
6. Explain session revocation during **Mover/Leaver**, the impact of unexpired tokens, SCIM provisioning, and access reviews.
7. Plan the migration from mock to a real IdP with **OIDC Discovery, JWKS, phishing-resistant MFA, and auditing**.

**Scope:** This is a **local SSO model**—no HTTP server is started, no browser is opened, no real IdP tokens are issued, and no network connections occur. To help learners trace every step, the program simulates an ID token signed with **HS256 using a lab-only shared key**. A real OIDC deployment must use vetted libraries, IdP-published signing methods (typically asymmetric signatures), proper JWKS, HTTPS, and configured security checks; **never use the lab's JWT snippet as a production validator**.

## 2. Architecture and Coordination Across IAM–IdP–SSO

```mermaid
flowchart TD
    HR["HR: Joiner / Mover / Leaver"] --> IAM["IAM lifecycle + Role policy"]
    IAM -->|"Provision User / Group"| SCIM["SCIM adapter"]
    SCIM --> IDP["Identity Provider"]
    USER["User / Browser"] --> PORTAL["Work Portal (RP 1)"]
    USER --> FIN["Finance Console (RP 2)"]
    PORTAL -->|"OIDC Authorization Code + PKCE"| IDP
    FIN -->|"OIDC Authorization Code + PKCE"| IDP
    IDP -->|"ID token / auth claims"| PORTAL
    IDP -->|"ID token / auth claims"| FIN
    PORTAL --> AUTHZ["Authorization: RBAC + ABAC"]
    FIN --> AUTHZ
    IAM --> AUTHZ
    AUTHZ --> AUDIT["Audit + access review"]
    IDP --> AUDIT
```

| Component | Responsibility in This Lab |
|---|---|
| **HR / identity lifecycle** | Defines employee identifier, effective date, ACTIVE/DISABLED state, and approved role |
| **IAM** | Determines permissions to grant/revoke, IdP groups, and RBAC/ABAC policies |
| **SCIM / provisioning** | Creates, updates, disables accounts and memberships in IdP/target apps |
| **IdP** | Authenticates users, manages SSO sessions and MFA, issues authorization codes and tokens |
| **RP / application** | Initiates login, generates `state`, `nonce`, PKCE; exchanges code for token; validates ID token and creates its own session |
| **PEP/PDP** | Enforces role, tenant, lifecycle state, MFA, and resource-level permissions |
| **Audit / access review** | Records actor, session, authentication/authorization results, and revocation evidence |

Key point: **an IdP session is not an application session**. A user may already have an SSO session at the IdP, but each RP must still exchange an authorization code, verify the token, and establish its own session. On Leaver, you must address the IdP session, RP sessions, tokens, and residual permissions in downstream applications.

### 2.1. Authorization Code + PKCE Flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant RP as Relying Party
    participant OP as IdP / OpenID Provider
    B->>RP: Open /login
    RP->>RP: Generate state, nonce, code_verifier
    RP->>OP: /authorize with code_challenge (S256)
    OP->>B: Authenticate + MFA if required
    OP-->>RP: Redirect to registered URI, code + state
    RP->>RP: Validate state and initiating session context
    RP->>OP: /token: code + code_verifier + redirect_uri
    OP->>OP: Verify PKCE, code, client, redirect
    OP-->>RP: ID token and token response
    RP->>RP: Verify signature, iss, aud, exp, nonce
    RP->>RP: Check role / tenant / assurance
    RP-->>B: RP Session issued
```

**Controls to distinguish:**

- `state` binds the response to an RP-initiated login request, preventing CSRF/login injection; it must be random and bound to the initiating browser session. The IdP typically echoes this exact value without interpreting its contents.
- `nonce` binds the **ID token** to the current authentication request; the RP must compare it after verifying the token.
- `code_verifier` is a random secret kept by the RP and **never sent over the front channel**; `code_challenge=BASE64URL(SHA256(code_verifier))` is sent to the IdP. The token endpoint verifies the verifier.
- `redirect_uri` is the pre-registered callback URI; RP/IdP must match it **exactly** for the flow to prevent open redirects and code theft.
- `ID token` communicates the authentication result; do not treat an ID token as an **access token** to call resource APIs by default.
- `iss`, `aud`, `exp`, `iat`, `sub`, and `nonce` must be verified with trusted algorithms/keys. In production SSO, **issuer and signing algorithms** must be configured/pinned via OIDC Discovery and client policy.

## 3. Configuration of the Two Sample Applications

| Application | Client ID | Allowed Redirect URI | Access Conditions |
|---|---|---|---|
| Work Portal | `work-portal-client` | `https://portal.example.test/oidc/callback` | ACTIVE employee, matching tenant, permission `portal:view` |
| Finance Console | `finance-console-client` | `https://finance.example.test/oidc/callback` | Role `finance_approver`, IdP-verified MFA, matching tenant |

The mock IdP has issuer `https://idp.example.test`. The `example.test` domain is an example name and generates no real requests. Finance requires both a finance role and a fresh MFA signal by policy; a user who successfully signs into Portal via SSO is not automatically admitted to Finance.

### 3.1. Mock Identities

| Subject | Tenant | Role | State |
|---|---|---|---|
| `sub-100001` | tenant-a | employee | ACTIVE |
| `sub-100002` | tenant-a | finance_approver | ACTIVE |
| `sub-200001` | tenant-b | finance_approver | ACTIVE |
| `sub-100003` | tenant-a | employee | DISABLED |
| `sub-100004` | tenant-a | employee | PENDING_START |

ACTIVE status and an effective start date are baseline requirements. Changing tenant, role, or state must originate from verified HR/IAM workflows; modification commands in the lab merely simulate Mover/Leaver outcomes.

## 4. Preparation

Create a dedicated working directory and install Python 3.10 or newer. The program uses standard libraries only: `argparse`, `sqlite3`, `secrets`, `hashlib`, `hmac`, `base64`, `json`, `datetime`, and `urllib.parse`.

```text
oidc-sso-lab/
├── sso_lab.py
└── sso-lab.sqlite        # auto-created after running init
```

The model stores mock IdP and RP data in the **same SQLite database** for convenience, while separating tables along business boundaries. Production systems must isolate trust zones, store state/verifier securely on the RP side, transmit codes over HTTPS, and use the registered IdP token endpoint.

## 5. Implementing the Mock OIDC SSO

Create `sso_lab.py`. Supported commands:

| Command | Purpose |
|---|---|
| `init` | Create mock identities and lab-only JWT signing key |
| `start --app ...` | RP creates login request, stores `state`/`nonce`/PKCE |
| `provider-login --state ... --subject ... [--mfa]` | Simulates initial IdP login; issues code and IdP session |
| `provider-sso --state ... --idp-session ...` | Reuses IdP session to authenticate the second app |
| `callback --app ... --state ... --code ...` | RP exchanges code, checks PKCE/ID token, issues RP session |
| `access --rp-session ... --permission ... --tenant ...` | Checks application authorization |
| `inspect --subject ...` | Displays identity state and remaining DB sessions |
| `lab-move` / `lab-leaver` | Simulates Mover/Leaver and revokes sessions |
| `audit` | Displays event trail and outcomes (without printing tokens) |

**Setting test variables:** Printed values like `STATE`, `CODE`, `IDP_SESSION`, and `RP_SESSION` are random strings. In the instructions below, uppercase names are placeholders only. Copy the actual values from your run into the corresponding commands—do not enter the literal placeholder text.

### 5.1. Configuration, Schema, and Utilities

```python
import argparse
import base64
import datetime as dt
import hashlib
import hmac
import json
import secrets
import sqlite3
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

DB = Path("sso-lab.sqlite")
ISSUER = "https://idp.example.test"
AUTH_TTL = 300
CODE_TTL = 120
SSO_TTL = 1800
RP_TTL = 900
FRESH_MFA_TTL = 300

CLIENTS = {
    "portal": {
        "client_id": "work-portal-client",
        "redirect_uri": "https://portal.example.test/oidc/callback",
        "required_role": None,
        "permissions": {"portal:view"},
        "require_mfa": False,
    },
    "finance": {
        "client_id": "finance-console-client",
        "redirect_uri": "https://finance.example.test/oidc/callback",
        "required_role": "finance_approver",
        "permissions": {"invoice:read", "invoice:approve"},
        "require_mfa": True,
    },
}

SEED_USERS = [
    ("sub-100001", "tenant-a", "employee", "ACTIVE", "2020-01-01"),
    ("sub-100002", "tenant-a", "finance_approver", "ACTIVE", "2020-01-01"),
    ("sub-200001", "tenant-b", "finance_approver", "ACTIVE", "2020-01-01"),
    ("sub-100003", "tenant-a", "employee", "DISABLED", "2020-01-01"),
    ("sub-100004", "tenant-a", "employee", "PENDING_START", "2099-01-01"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    name TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS identities (
    subject TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    role TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('ACTIVE','PENDING_START','DISABLED')),
    start_date TEXT NOT NULL,
    auth_version INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS auth_flows (
    state_hash TEXT PRIMARY KEY,
    app TEXT NOT NULL,
    redirect_uri TEXT NOT NULL,
    nonce TEXT NOT NULL,
    verifier TEXT NOT NULL,
    challenge TEXT NOT NULL,
    expires_at INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('STARTED','AUTHORIZED','CONSUMED'))
);
CREATE TABLE IF NOT EXISTS idp_sessions (
    token_hash TEXT PRIMARY KEY,
    subject TEXT NOT NULL REFERENCES identities(subject),
    amr_json TEXT NOT NULL,
    auth_time INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    auth_version INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS auth_codes (
    code_hash TEXT PRIMARY KEY,
    state_hash TEXT NOT NULL REFERENCES auth_flows(state_hash),
    app TEXT NOT NULL,
    redirect_uri TEXT NOT NULL,
    challenge TEXT NOT NULL,
    subject TEXT NOT NULL REFERENCES identities(subject),
    amr_json TEXT NOT NULL,
    auth_time INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    consumed INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS rp_sessions (
    token_hash TEXT PRIMARY KEY,
    app TEXT NOT NULL,
    subject TEXT NOT NULL REFERENCES identities(subject),
    tenant_id TEXT NOT NULL,
    amr_json TEXT NOT NULL,
    auth_time INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    auth_version INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at_utc TEXT NOT NULL,
    action TEXT NOT NULL,
    subject TEXT NOT NULL,
    detail TEXT NOT NULL
);
"""


def epoch():
    return int(time.time())


def sha(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def b64url(raw):
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def b64decode(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def pkce_challenge(verifier):
    return b64url(hashlib.sha256(verifier.encode("ascii")).digest())


def audit(conn, action, subject, detail):
    conn.execute(
        "INSERT INTO audit_log(at_utc,action,subject,detail) VALUES (?,?,?,?)",
        (dt.datetime.now(dt.timezone.utc).isoformat(),
         action, subject, detail),
    )


def fail(reason):
    raise ValueError(reason)


def identity(conn, subject):
    row = conn.execute(
        "SELECT * FROM identities WHERE subject=?", (subject,)
    ).fetchone()
    if row is None:
        fail("UNKNOWN_SUBJECT")
    return row


def eligible(row, now):
    start = dt.date.fromisoformat(row["start_date"])
    today = dt.datetime.fromtimestamp(now, tz=dt.timezone.utc).date()
    return row["state"] == "ACTIVE" and start <= today


def flow_by_state(conn, state):
    return conn.execute(
        "SELECT * FROM auth_flows WHERE state_hash=?", (sha(state),)
    ).fetchone()


def signing_key(conn):
    row = conn.execute(
        "SELECT value FROM settings WHERE name='mock_jwt_key'"
    ).fetchone()
    if not row:
        fail("INIT_REQUIRED")
    return bytes.fromhex(row["value"])


def jwt_sign_mock(claims, key):
    """Local HS256 simulation only; not a production JWT library."""
    header = {"typ": "JWT", "alg": "HS256"}
    h = b64url(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p = b64url(json.dumps(claims, separators=(",", ":")).encode("utf-8"))
    signing_input = h + "." + p
    mac = hmac.new(key, signing_input.encode("ascii"), hashlib.sha256).digest()
    return signing_input + "." + b64url(mac)


def jwt_validate_mock(token, key, expected_client, expected_nonce, now):
    """Verify syntax, MAC, and basic OIDC claims in mock."""
    parts = token.split(".")
    if len(parts) != 3:
        fail("BAD_TOKEN_FORMAT")
    h, p, signature = parts
    expected = b64url(hmac.new(
        key, (h + "." + p).encode("ascii"), hashlib.sha256
    ).digest())
    if not hmac.compare_digest(signature, expected):
        fail("INVALID_ID_TOKEN_SIGNATURE")
    header = json.loads(b64decode(h))
    if header != {"typ": "JWT", "alg": "HS256"}:
        fail("UNEXPECTED_JWT_ALGORITHM")
    claims = json.loads(b64decode(p))
    if not isinstance(claims, dict):
        fail("BAD_ID_TOKEN_PAYLOAD")
    if claims.get("iss") != ISSUER:
        fail("ISSUER_MISMATCH")
    if claims.get("aud") != expected_client:
        fail("AUDIENCE_MISMATCH")
    if claims.get("nonce") != expected_nonce:
        fail("NONCE_MISMATCH")
    if not isinstance(claims.get("exp"), int) or claims["exp"] <= now:
        fail("ID_TOKEN_EXPIRED")
    if (not isinstance(claims.get("iat"), int)
            or claims["iat"] > now + 30):
        fail("INVALID_ISSUED_AT")
    if (not isinstance(claims.get("auth_time"), int)
            or claims["auth_time"] > now + 30):
        fail("INVALID_AUTH_TIME")
    if not isinstance(claims.get("sub"), str) or not claims["sub"]:
        fail("INVALID_SUBJECT_CLAIM")
    if (not isinstance(claims.get("amr"), list)
            or not all(isinstance(v, str) for v in claims["amr"])):
        fail("INVALID_AMR")
    return claims


def init(conn):
    with conn:
        conn.execute(
            "INSERT OR IGNORE INTO settings(name,value) VALUES (?,?)",
            ("mock_jwt_key", secrets.token_hex(32)),
        )
        for subject, tenant, role, state, start in SEED_USERS:
            conn.execute(
                """INSERT OR IGNORE INTO identities(
                   subject,tenant_id,role,state,start_date)
                   VALUES (?,?,?,?,?)""",
                (subject, tenant, role, state, start),
            )
    print("INITIALIZED: sso-lab.sqlite")


def start_flow(conn, app):
    if app not in CLIENTS:
        fail("UNKNOWN_APP")
    cfg = CLIENTS[app]
    state = secrets.token_urlsafe(24)
    nonce = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(32)
    challenge = pkce_challenge(verifier)
    with conn:
        conn.execute(
            """INSERT INTO auth_flows
               (state_hash,app,redirect_uri,nonce,verifier,challenge,
                expires_at,status)
               VALUES (?,?,?,?,?,?,?,'STARTED')""",
            (sha(state), app, cfg["redirect_uri"], nonce, verifier,
             challenge, epoch() + AUTH_TTL),
        )
        audit(conn, "OIDC_START", app, "state_and_pkce_created")
    params = {
        "response_type": "code",
        "client_id": cfg["client_id"],
        "redirect_uri": cfg["redirect_uri"],
        "scope": "openid profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    print("AUTHORIZE_URL: " + ISSUER + "/authorize?" + urlencode(params))
    print("STATE: " + state)
    print("Protect state/verifier in RP session; do not put in audit logs")



def issue_authorization_code(conn, flow, person, amr, auth_time):
    """Mock provider issues a code bound to flow, app, and PKCE."""
    if flow["status"] != "STARTED" or epoch() >= flow["expires_at"]:
        fail("FLOW_NOT_STARTABLE")
    code = secrets.token_urlsafe(32)
    conn.execute(
        """INSERT INTO auth_codes(
           code_hash,state_hash,app,redirect_uri,challenge,subject,
           amr_json,auth_time,expires_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (sha(code), flow["state_hash"], flow["app"], flow["redirect_uri"],
         flow["challenge"], person["subject"], json.dumps(amr),
         auth_time, epoch() + CODE_TTL),
    )
    conn.execute(
        "UPDATE auth_flows SET status='AUTHORIZED' WHERE state_hash=?",
        (flow["state_hash"],),
    )
    audit(conn, "OIDC_CODE_ISSUED", person["subject"],
          "app=" + flow["app"])
    return code


def provider_login(conn, state, subject, mfa):
    """Initial IdP login: primary/MFA are SIMULATED via CLI."""
    flow = flow_by_state(conn, state)
    if not flow or epoch() >= flow["expires_at"]:
        fail("INVALID_OR_EXPIRED_STATE")
    person = identity(conn, subject)
    now = epoch()
    if not eligible(person, now):
        fail("IDENTITY_NOT_ELIGIBLE")
    # In real systems, the IdP must verify factors itself and set amr.
    amr = ["pwd", "otp"] if mfa else ["pwd"]
    idp_token = secrets.token_urlsafe(32)
    with conn:
        code = issue_authorization_code(conn, flow, person, amr, now)
        conn.execute(
            """INSERT INTO idp_sessions(
               token_hash,subject,amr_json,auth_time,expires_at,auth_version)
               VALUES (?,?,?,?,?,?)""",
            (sha(idp_token), subject, json.dumps(amr), now,
             now + SSO_TTL, person["auth_version"]),
        )
        audit(conn, "IDP_LOGIN_MOCK", subject, "mfa=" + str(mfa))
    print("IDP_SESSION: " + idp_token)
    print("CODE: " + code)
    print("CALLBACK_URI: " + flow["redirect_uri"]
          + "?" + urlencode({"code": code, "state": state}))


def provider_sso(conn, state, idp_token):
    """Reuse IdP session for a second RP without re-entering primary login."""
    flow = flow_by_state(conn, state)
    now = epoch()
    if not flow or now >= flow["expires_at"]:
        fail("INVALID_OR_EXPIRED_STATE")
    session = conn.execute(
        "SELECT * FROM idp_sessions WHERE token_hash=?",
        (sha(idp_token),),
    ).fetchone()
    if not session:
        fail("IDP_SESSION_UNKNOWN")
    person = identity(conn, session["subject"])
    if (now >= session["expires_at"]
            or session["auth_version"] != person["auth_version"]
            or not eligible(person, now)):
        fail("IDP_SESSION_EXPIRED_OR_REVOKED")
    with conn:
        code = issue_authorization_code(
            conn, flow, person, json.loads(session["amr_json"]),
            session["auth_time"],
        )
        audit(conn, "IDP_SSO_REUSED", person["subject"],
              "app=" + flow["app"])
    print("SSO_REUSED: no_new_primary_login")
    print("CODE: " + code)
    print("CALLBACK_URI: " + flow["redirect_uri"]
          + "?" + urlencode({"code": code, "state": state}))


def callback(conn, app, state, code, fault):
    """RP validates code binding/PKCE/token before creating an app session."""
    if app not in CLIENTS:
        fail("UNKNOWN_APP")
    cfg = CLIENTS[app]
    flow = flow_by_state(conn, state)
    now = epoch()
    if not flow or now >= flow["expires_at"]:
        fail("INVALID_OR_EXPIRED_STATE")
    if flow["app"] != app:
        fail("APP_MISMATCH")
    authorization = conn.execute(
        "SELECT * FROM auth_codes WHERE code_hash=?", (sha(code),)
    ).fetchone()
    if authorization is None:
        fail("UNKNOWN_CODE")
    if authorization["consumed"]:
        fail("CODE_REPLAY")
    if flow["status"] != "AUTHORIZED":
        fail("FLOW_NOT_AUTHORIZED")
    if authorization["expires_at"] <= now:
        fail("AUTHORIZATION_CODE_EXPIRED")
    if (authorization["state_hash"] != flow["state_hash"]
            or authorization["app"] != app
            or authorization["redirect_uri"] != cfg["redirect_uri"]
            or flow["redirect_uri"] != cfg["redirect_uri"]):
        fail("CODE_OR_REDIRECT_BINDING_MISMATCH")

    with conn:
        # Simulate IdP consuming the code: single-use even if token validation fails.
        conn.execute(
            "UPDATE auth_codes SET consumed=1 WHERE code_hash=?",
            (authorization["code_hash"],),
        )
        conn.execute(
            "UPDATE auth_flows SET status='CONSUMED' WHERE state_hash=?",
            (flow["state_hash"],),
        )
        verifier = flow["verifier"] + "tamper" if fault == "pkce" else flow["verifier"]
        if (pkce_challenge(verifier) != authorization["challenge"]
                or flow["challenge"] != authorization["challenge"]):
            audit(conn, "OIDC_DENIED", app, "PKCE_MISMATCH")
            print("OIDC_DENIED: PKCE_MISMATCH")
            return

        claims = {
            "iss": ISSUER,
            "aud": cfg["client_id"],
            "sub": authorization["subject"],
            "iat": now,
            "exp": now + AUTH_TTL,
            "auth_time": authorization["auth_time"],
            "nonce": flow["nonce"],
            "amr": json.loads(authorization["amr_json"]),
        }
        if fault == "issuer":
            claims["iss"] = "https://other-idp.example.test"
        elif fault == "audience":
            claims["aud"] = "unknown-client"
        elif fault == "nonce":
            claims["nonce"] = "wrong-nonce"
        elif fault == "expired":
            claims["exp"] = now - 1

        id_token = jwt_sign_mock(claims, signing_key(conn))
        if fault == "signature":
            header, payload, _ = id_token.split(".")
            id_token = header + "." + payload + "." + b64url(b"tampered")
        try:
            verified = jwt_validate_mock(
                id_token, signing_key(conn), cfg["client_id"],
                flow["nonce"], now,
            )
            if verified["sub"] != authorization["subject"]:
                fail("SUBJECT_MISMATCH")
            person = identity(conn, verified["sub"])
            if not eligible(person, now):
                fail("LIFECYCLE_NOT_ACTIVE")
            if cfg["required_role"] and person["role"] != cfg["required_role"]:
                fail("APP_ROLE_REQUIRED")
            if cfg["require_mfa"]:
                if "otp" not in verified["amr"]:
                    fail("MFA_REQUIRED")
                if now - verified["auth_time"] > FRESH_MFA_TTL:
                    fail("MFA_NOT_FRESH")

            rp_token = secrets.token_urlsafe(32)
            conn.execute(
                """INSERT INTO rp_sessions(
                   token_hash,app,subject,tenant_id,amr_json,
                   auth_time,expires_at,auth_version)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (sha(rp_token), app, person["subject"],
                 person["tenant_id"], json.dumps(verified["amr"]),
                 verified["auth_time"], now + RP_TTL,
                 person["auth_version"]),
            )
            audit(conn, "RP_SESSION_CREATED", person["subject"],
                  "app=" + app + ";id_token_verified")
        except ValueError as exc:
            audit(conn, "OIDC_DENIED", app, str(exc))
            print("OIDC_DENIED: " + str(exc))
            return

    print("OIDC_ID_TOKEN_VALIDATED_BY_RP")
    print("RP_SESSION: " + rp_token)
    print("RP_APP: " + app)


def access(conn, rp_token, permission, resource_tenant):
    now = epoch()
    row = conn.execute(
        "SELECT * FROM rp_sessions WHERE token_hash=?",
        (sha(rp_token),),
    ).fetchone()
    if row is None:
        print("POLICY_DENY: INVALID_RP_SESSION")
        return
    person = identity(conn, row["subject"])
    cfg = CLIENTS[row["app"]]
    reason = "POLICY_SATISFIED"
    if (row["expires_at"] <= now
            or row["auth_version"] != person["auth_version"]
            or not eligible(person, now)):
        reason = "SESSION_EXPIRED_OR_REVOKED"
    elif row["tenant_id"] != resource_tenant:
        reason = "TENANT_MISMATCH"
    elif cfg["required_role"] and person["role"] != cfg["required_role"]:
        reason = "ROLE_NO_LONGER_VALID"
    elif permission not in cfg["permissions"]:
        reason = "PERMISSION_NOT_ALLOWED"
    elif cfg["require_mfa"] and "otp" not in json.loads(row["amr_json"]):
        reason = "MFA_REQUIRED"
    elif cfg["require_mfa"] and now - row["auth_time"] > FRESH_MFA_TTL:
        reason = "MFA_NOT_FRESH"

    with conn:
        audit(conn, "ACCESS_CHECK", person["subject"],
              "app=" + row["app"] + ";permission=" + permission
              + ";result=" + reason)
    verdict = "POLICY_ALLOW" if reason == "POLICY_SATISFIED" else "POLICY_DENY"
    print(verdict + ": " + reason)


def inspect(conn, subject):
    person = identity(conn, subject)
    idp_count = conn.execute(
        "SELECT COUNT(*) FROM idp_sessions WHERE subject=?",
        (subject,),
    ).fetchone()[0]
    rp_count = conn.execute(
        "SELECT COUNT(*) FROM rp_sessions WHERE subject=?",
        (subject,),
    ).fetchone()[0]
    print(json.dumps({
        "subject": subject,
        "tenant_id": person["tenant_id"],
        "role": person["role"],
        "state": person["state"],
        "start_date": person["start_date"],
        "auth_version": person["auth_version"],
        "stored_idp_sessions": idp_count,
        "stored_rp_sessions": rp_count,
    }, indent=2, ensure_ascii=False))


def lab_move(conn, subject, role):
    """Only simulates an HR-approved Mover."""
    person = identity(conn, subject)
    if not eligible(person, epoch()):
        fail("IDENTITY_NOT_ELIGIBLE")
    if role not in {"employee", "finance_approver"}:
        fail("ROLE_NOT_ALLOWED")
    with conn:
        conn.execute(
            """UPDATE identities SET role=?,auth_version=auth_version+1
               WHERE subject=?""",
            (role, subject),
        )
        conn.execute("DELETE FROM idp_sessions WHERE subject=?", (subject,))
        conn.execute("DELETE FROM rp_sessions WHERE subject=?", (subject,))
        audit(conn, "LAB_MOVER", subject, "role_changed_sessions_revoked")
    print("LAB_MOVED: IDP_AND_RP_SESSIONS_REVOKED")


def lab_leaver(conn, subject):
    """Only simulates a Leaver from a valid HR source."""
    person = identity(conn, subject)
    if person["state"] == "DISABLED":
        print("ALREADY_DISABLED")
        return
    with conn:
        conn.execute(
            """UPDATE identities SET state='DISABLED',
               auth_version=auth_version+1 WHERE subject=?""",
            (subject,),
        )
        conn.execute("DELETE FROM idp_sessions WHERE subject=?", (subject,))
        conn.execute("DELETE FROM rp_sessions WHERE subject=?", (subject,))
        audit(conn, "LAB_LEAVER", subject, "identity_disabled_sessions_revoked")
    print("LAB_DISABLED: IDP_AND_RP_SESSIONS_REVOKED")


def show_audit(conn):
    for row in conn.execute(
        "SELECT at_utc,action,subject,detail FROM audit_log ORDER BY id"
    ):
        print(json.dumps(dict(row), ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="OIDC SSO local lab")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")

    p = sub.add_parser("start")
    p.add_argument("--app", choices=sorted(CLIENTS), required=True)

    p = sub.add_parser("provider-login")
    p.add_argument("--state", required=True)
    p.add_argument("--subject", required=True)
    p.add_argument("--mfa", action="store_true",
                   help="Simulates IdP having verified the second factor")

    p = sub.add_parser("provider-sso")
    p.add_argument("--state", required=True)
    p.add_argument("--idp-session", required=True)

    p = sub.add_parser("callback")
    p.add_argument("--app", choices=sorted(CLIENTS), required=True)
    p.add_argument("--state", required=True)
    p.add_argument("--code", required=True)
    p.add_argument("--fault", choices=[
        "none", "pkce", "issuer", "audience", "nonce", "signature", "expired"
    ], default="none", help="For callback verification testing only")

    p = sub.add_parser("access")
    p.add_argument("--rp-session", required=True)
    p.add_argument("--permission", required=True)
    p.add_argument("--tenant", required=True)

    p = sub.add_parser("inspect")
    p.add_argument("--subject", required=True)

    p = sub.add_parser("lab-move")
    p.add_argument("--subject", required=True)
    p.add_argument("--role", choices=["employee", "finance_approver"],
                   required=True)

    p = sub.add_parser("lab-leaver")
    p.add_argument("--subject", required=True)
    sub.add_parser("audit")
    args = parser.parse_args()

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        conn.executescript(SCHEMA)
        if args.command == "init":
            init(conn)
        else:
            signing_key(conn)  # All other commands require init to have run.
            if args.command == "start":
                start_flow(conn, args.app)
            elif args.command == "provider-login":
                provider_login(conn, args.state, args.subject, args.mfa)
            elif args.command == "provider-sso":
                provider_sso(conn, args.state, args.idp_session)
            elif args.command == "callback":
                callback(conn, args.app, args.state, args.code, args.fault)
            elif args.command == "access":
                access(conn, args.rp_session, args.permission, args.tenant)
            elif args.command == "inspect":
                inspect(conn, args.subject)
            elif args.command == "lab-move":
                lab_move(conn, args.subject, args.role)
            elif args.command == "lab-leaver":
                lab_leaver(conn, args.subject)
            elif args.command == "audit":
                show_audit(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, sqlite3.Error, UnicodeDecodeError) as exc:
        print("LAB_ERROR: " + str(exc), file=sys.stderr)
        sys.exit(2)
```

### 5.2. Understanding the Three Session Layers

- **RP flow:** `auth_flows` stores hashed state, nonce, and PKCE verifier to correlate the callback with the initial login request. In the mock, a flow is consumed exactly once. Calling callback for a different app or with a different state cannot issue a session.
- **IdP session:** `idp_sessions` records the authenticated identity, `amr`, `auth_time`, identity version, and expiration. This session allows the user to SSO into a second RP without re-entering primary credentials.
- **RP session:** `rp_sessions` is created only after validating the ID token and applying application policy. The RP stores a snapshot of the identity version and authentication assurance level. During Mover/Leaver, old RP sessions must become invalid.
- **Authorization code:** `auth_codes` stores bindings to the flow, app, redirect URI, and PKCE. Codes are single-use with a 120-second TTL. This is a short-lived handoff code, not an access token for calling APIs.
- **Audit:** The program logs IDs, action types, and reasons, without logging codes, states, session tokens, or signing keys in the audit table. A local database offers no tamper resistance; production requires dedicated audit infrastructure.

**CLI values are simulated:** `--subject` and `--mfa` in `provider-login` allow the learner to drive the mock IdP response. Production must never let a browser choose the authenticated subject or self-assert "MFA done." A real OIDC flow relies on IdP-controlled credentials, sessions, and authentication challenges; tokens are trusted only after full RP validation.


## 6. Practicing SSO Setup for Work Portal

All commands below run from `oidc-sso-lab` containing `sso_lab.py`. At every step, replace `STATE_PORTAL`, `CODE_PORTAL`, and token names with the **strings printed by the preceding command**. Do not use fixed values from documentation.

### 6.1. Initializing and Registering the Client

```bash
python sso_lab.py init
python sso_lab.py inspect --subject sub-100002
python sso_lab.py start --app portal
```

`init` outputs `INITIALIZED: sso-lab.sqlite`. `inspect` shows Finance user `sub-100002` in `tenant-a`, ACTIVE, with no sessions in the database yet.

`start` prints **AUTHORIZE_URL** containing OIDC parameters:

```text
response_type=code
client_id=work-portal-client
redirect_uri=https://portal.example.test/oidc/callback
scope=openid profile
state=<random string>
nonce=<random string>
code_challenge=<SHA256 of verifier, Base64URL encoded>
code_challenge_method=S256
```

The full address is URL-encoded. The command also prints `STATE` for the next step; do not log this value or share it over public channels. **code_verifier does not appear in the authorize URL**; it stays in RP state (here the `auth_flows` table).

In production, clients must be registered at the IdP with their exact client ID, client type, redirect URIs, and OIDC scopes. Never accept dynamic redirects from free-form parameters; avoid wildcards unless supported with provider-specific protections.

### 6.2. User Authenticates with the IdP

Using `STATE` generated by `start --app portal`, run:

```bash
python sso_lab.py provider-login --state STATE_PORTAL --subject sub-100002 --mfa
```

The program simulates `sub-100002` completing primary auth and TOTP at the IdP. It prints:

```text
IDP_SESSION: <random-IdP-token>
CODE: <random-authorization-code>
CALLBACK_URI: https://portal.example.test/oidc/callback?code=...&state=...
```

Temporarily save the actual `IDP_SESSION` and `CODE`. `IDP_SESSION` represents logged-in state at the IdP; `CODE` is a short-lived authorization code bound to the Portal client, redirect URI, PKCE challenge, and subject. They **are not the same type of token** and cannot be substituted for one another.

With a real IdP, authentication happens in the browser on the IdP's HTTPS site. Users cannot pass `--mfa` or claim to be `sub-100002` from a CLI.

### 6.3. RP Handles Callback and Creates App Session

```bash
python sso_lab.py callback --app portal --state STATE_PORTAL --code CODE_PORTAL
```

Result:

```text
OIDC_ID_TOKEN_VALIDATED_BY_RP
RP_SESSION: <random-Portal-token>
RP_APP: portal
```

At this step, the model verified the single-use code, flow/app/redirect binding, PKCE, mock ID token, and identity state before issuing the Portal session. **RP_SESSION** is Work Portal's own session.

Test the application API:

```bash
python sso_lab.py access --rp-session RP_PORTAL --permission portal:view --tenant tenant-a
python sso_lab.py access --rp-session RP_PORTAL --permission invoice:approve --tenant tenant-a
python sso_lab.py access --rp-session RP_PORTAL --permission portal:view --tenant tenant-b
```

Results in order:

| Request | Decision | Reason |
|---|---|---|
| View Portal in tenant-a | `POLICY_ALLOW` | `POLICY_SATISFIED` |
| Use Portal session to invoke Finance permission | `POLICY_DENY` | `PERMISSION_NOT_ALLOWED` |
| Use Portal session to view tenant-b resource | `POLICY_DENY` | `TENANT_MISMATCH` |

A valid login session does not grant cross-tenant access or exceed the application's allowed permissions.

## 7. SSO to Finance Console Without Logging In Again

This step distinguishes **SSO** from two independent login flows. You hold an unexpired IdP session after logging into Portal as `sub-100002`. Start a new flow for Finance:

```bash
python sso_lab.py start --app finance
```

Save the new `STATE` as `STATE_FINANCE`. Keeping the `IDP_SESSION` from Section 6, run:

```bash
python sso_lab.py provider-sso --state STATE_FINANCE --idp-session IDP_SESSION
```

Output:

```text
SSO_REUSED: no_new_primary_login
CODE: <new-authorization-code>
CALLBACK_URI: https://finance.example.test/oidc/callback?code=...&state=...
```

Save the new code as `CODE_FINANCE`. **No re-entry of first factor or MFA** occurs here because the IdP session is still valid and sufficiently fresh per mock policy.

```bash
python sso_lab.py callback --app finance --state STATE_FINANCE --code CODE_FINANCE
```

While the Finance role holds and MFA is within 5 minutes, output is:

```text
OIDC_ID_TOKEN_VALIDATED_BY_RP
RP_SESSION: <random-Finance-token>
RP_APP: finance
```

Save this RP token as `RP_FINANCE` and test:

```bash
python sso_lab.py access --rp-session RP_FINANCE --permission invoice:read --tenant tenant-a
python sso_lab.py access --rp-session RP_FINANCE --permission invoice:approve --tenant-a
python sso_lab.py access --rp-session RP_FINANCE --permission invoice:approve --tenant-b
```

| Case | Expected Result |
|---|---|
| User with Finance role, fresh MFA session, same tenant, view invoice | `POLICY_ALLOW: POLICY_SATISFIED` |
| User with Finance role, fresh MFA session, same tenant, approve permission check | `POLICY_ALLOW: POLICY_SATISFIED` |
| `tenant-a` user requests action on `tenant-b` resource | `POLICY_DENY: TENANT_MISMATCH` |

**Important:** `access` checks permissions at the simulated application layer; **it does not actually approve an invoice**. Production must still verify invoice state, creator, limits, Separation of Duties (SoD), record-level authorization, and transaction approval; MFA or a Finance role alone does not replace those checks.

### 7.1. Evidence You Must Observe

- `IDP_SESSION` is issued **once** when logging into Portal, then reused when moving to Finance.
- Each application receives **a distinct authorization code** and creates **a distinct RP_SESSION**.
- Portal and Finance have different `client_id`, `redirect_uri`, and permission scopes.
- Finance RP rejects an ACTIVE employee who lacks the Finance role or fails MFA policy.
- Mover/Leaver must revoke sessions at both the IdP and RPs, not just edit groups in a UI.

An SSO session may expire before the user accesses the next RP. When invalid, the IdP must require fresh authentication rather than bypassing safeguards.

## 8. Testing Permissions and MFA per Application

### 8.1. User Without the Finance Role

Using `sub-100001` (`tenant-a` employee), start a brand-new Finance flow:

```bash
python sso_lab.py start --app finance
python sso_lab.py provider-login --state STATE_NEW --subject sub-100001 --mfa
python sso_lab.py callback --app finance --state STATE_NEW --code CODE_NEW
```

Replace `STATE_NEW` and `CODE_NEW` with the newly generated values. Even though the mock IdP reported MFA, Finance RP must return:

```text
OIDC_DENIED: APP_ROLE_REQUIRED
```

No Finance `RP_SESSION` is issued. This is an **application authorization denial**, not an IdP login failure.

### 8.2. User with Finance Role but Missing MFA

Start a fresh flow again, logging in as `sub-100002` **without** `--mfa`:

```bash
python sso_lab.py start --app finance
python sso_lab.py provider-login --state STATE_NO_MFA --subject sub-100002
python sso_lab.py callback --app finance --state STATE_NO_MFA --code CODE_NO_MFA
```

The result must be:

```text
OIDC_DENIED: MFA_REQUIRED
```

This shows that having the right role is insufficient when strong authentication requirements are unmet. In real systems, the RP can ask the IdP for **step-up** via appropriate OIDC policies and proceed only upon receiving verified results. Assurance levels of `amr`/`acr` must follow the IdP contract; an arbitrary string value does not prove phishing-resistant MFA.

### 8.3. Stale MFA

In the lab, `FRESH_MFA_TTL = 300` seconds. If an IdP session is older than 5 minutes and you try reusing it to enter Finance, callback returns `OIDC_DENIED: MFA_NOT_FRESH`. Once a Finance RP session is created, `access` also re-checks `auth_time` age for Finance permissions. Production apps can route users through re-authentication with `max_age`/`acr_values` or IdP-supported mechanisms.

**No need to wait 5 minutes to finish the lab:** timeout tests can be described via diagrams/sequences; the required portion is demonstrating allow/deny choices by role and MFA result on fresh sessions. Do not alter system clocks or edit the database to fake submission outputs.

## 9. Testing OIDC Protections: State, PKCE, and ID Token

Each callback test below requires a **new flow** and a **new authorization code**, because codes are single-use. If you reuse a consumed code to test token errors, the result will be `CODE_REPLAY` before reaching token validation.

### 9.1. State Mismatch

Create a Portal flow and new code as in Section 6, then invoke callback replacing `state` with a different string:

```bash
python sso_lab.py callback --app portal --state WRONG_STATE --code CODE_VALID
```

Expected:

```text
LAB_ERROR: INVALID_OR_EXPIRED_STATE
```

The RP finds no initiated flow matching that state, so no session is issued. In real browsers, `state` must also be bound to **the exact user session that initiated login**, rather than relying solely on a global lookup by state value.

### 9.2. Reused Authorization Code

After a successful callback, resubmit that exact `CODE` and `STATE`:

```bash
python sso_lab.py callback --app portal --state STATE_USED --code CODE_USED
```

Output:

```text
LAB_ERROR: CODE_REPLAY
```

Authorization codes must be short-lived and **accepted at most once by the IdP**. A previously issued RP session does not make an old code valid for a second login.

### 9.3. Tampered PKCE Verifier

Create a new Portal flow + code and pass the testing option:

```bash
python sso_lab.py callback --app portal --state STATE_NEW --code CODE_NEW --fault pkce
```

Expected:

```text
OIDC_DENIED: PKCE_MISMATCH
```

`callback` injects an invalid verifier so `SHA256(code_verifier)` does not match the stored challenge. In production, this check resides at the **IdP's token endpoint**, along with client ID, redirect URI, and single-use code checks.

### 9.4. Invalid Token Issuer, Audience, Nonce, Signature, and Expiration

For each `--fault` value in the table, create a new flow + code and invoke callback:

```bash
python sso_lab.py callback --app portal --state STATE_NEW --code CODE_NEW --fault issuer
```

Replace `issuer` sequentially with `audience`, `nonce`, `signature`, and `expired` (each time using a fresh flow's state/code).

| Simulated Fault | Required Result |
|---|---|
| `issuer` | `OIDC_DENIED: ISSUER_MISMATCH` |
| `audience` | `OIDC_DENIED: AUDIENCE_MISMATCH` |
| `nonce` | `OIDC_DENIED: NONCE_MISMATCH` |
| `signature` | `OIDC_DENIED: INVALID_ID_TOKEN_SIGNATURE` |
| `expired` | `OIDC_DENIED: ID_TOKEN_EXPIRED` |

These errors must create no `RP_SESSION`. The lab's fault code **deliberately alters the mock ID token** before the verifier reads it. That is not a production IdP interface. With real tokens, validation must use an audited OIDC/JWT library, JWKS keys matching the issuer, and allowed algorithms; never accept `alg=none`, suffer algorithm confusion, or skip signature checks.

### 9.5. Mismatched App and Redirect URI

Create a flow for Portal, then try:

```bash
python sso_lab.py callback --app finance --state STATE_PORTAL_NEW --code CODE_PORTAL_NEW
```

Expected: `LAB_ERROR: APP_MISMATCH`. The mock also compares the redirect URI stored in the flow against the app's configuration and the code. On a real IdP, **the redirect URI in the authorization request, token request, and client registration** must match consistently; never infer the client from a user-supplied email or host.

## 10. Mover, Leaver, and SSO Session Revocation

### 10.1. Mover: Changing Roles Right After Obtaining a Finance Session

While `sub-100002` holds valid IdP and Finance RP sessions, simulate HR verifying their transfer out of `finance_approver`:

```bash
python sso_lab.py lab-move --subject sub-100002 --role employee
python sso_lab.py inspect --subject sub-100002
python sso_lab.py access --rp-session RP_FINANCE --permission invoice:approve --tenant tenant-a
python sso_lab.py provider-sso --state STATE_OTHER --idp-session IDP_SESSION
```

`STATE_OTHER` can be the state of a pending new flow. If none is created, invalid input is still rejected; to specifically verify **IDP_SESSION_UNKNOWN**, run a fresh `start --app portal` and pass that state.

Key results:

- `sub-100002`'s role changes to `employee`, and `auth_version` increments.
- Existing IdP and RP sessions are deleted; the old RP token returns `POLICY_DENY: INVALID_RP_SESSION`.
- The old IdP token no longer works for new SSO (`LAB_ERROR: IDP_SESSION_UNKNOWN` with a valid new state).
- After logging in again, they can access Portal but **no longer hold the Finance role**; Finance callback rejects with `APP_ROLE_REQUIRED` even with MFA.

Session deletion in the mock is instantaneous. Production must coordinate HR source, event versioning, IdP revocation, RP session invalidation, token TTLs, and SCIM application group sync. Never leave **residual Finance permissions** via stale tokens or caches.

### 10.2. Leaver: Preventing New Sessions for Departed Employees

Simulate this user leaving the company:

```bash
python sso_lab.py lab-leaver --subject sub-100002
python sso_lab.py inspect --subject sub-100002
python sso_lab.py start --app portal
python sso_lab.py provider-login --state STATE_AFTER_LEAVER --subject sub-100002 --mfa
```

The program must reject with `LAB_ERROR: IDENTITY_NOT_ELIGIBLE`. Meanwhile, old sessions no longer exist.

In real systems, Leaver requires multiple steps: disabling the user in the IdP, revoking SSO sessions/refresh tokens, application sessions, groups and direct grants, API tokens/credentials, syncing SCIM downstream, reconciling orphan accounts, and auditing logs. **SSO logout does not mean every session across every SaaS app has been revoked.**

### 10.3. Joiner: Login Only After Effective Date

For `sub-100004` in `PENDING_START` with a future date:

```bash
python sso_lab.py start --app portal
python sso_lab.py provider-login --state STATE_FUTURE --subject sub-100004
```

Expected: `LAB_ERROR: IDENTITY_NOT_ELIGIBLE`. In production, some organizations have a pre-boarding workflow to enroll security factors prior to the start date, but **application access** must be separated from bootstrap steps with dedicated policies. Never assume an account provisioned via SCIM allows immediate SSO login.

## 11. Acceptance Test Suite

Record commands in your report along with inputs, expected results, and actual results. Redact `STATE`, `CODE`, `IDP_SESSION`, and `RP_SESSION` when taking screenshots or sharing reports. Create a fresh flow for each test involving codes/ID tokens.

| Test | Method | PASS Criterion |
|---|---|---|
| Normal Portal login | `start portal → provider-login → callback` | Portal RP session issued, `portal:view` allowed for matching tenant |
| Two-app SSO | Reuse IdP session with `provider-sso` for Finance | No new primary login; separate Finance RP session created |
| Portal lacks Finance rights | Call `invoice:approve` using Portal session | `PERMISSION_NOT_ALLOWED` |
| Wrong tenant | `tenant-a` RP accesses `tenant-b` resource | `TENANT_MISMATCH` |
| Lacks Finance role | Employee + MFA logs into Finance | `APP_ROLE_REQUIRED` |
| Missing MFA | Finance role without `--mfa` | `MFA_REQUIRED` |
| Not yet started | `PENDING_START` subject logs in | `IDENTITY_NOT_ELIGIBLE` |
| Departed user | `DISABLED` subject logs in | `IDENTITY_NOT_ELIGIBLE` |
| Wrong state | Callback with different state | `INVALID_OR_EXPIRED_STATE` |
| Reused code | Second callback with old code | `CODE_REPLAY` |
| Callback to wrong app | Portal flow, Finance callback | `APP_MISMATCH` |
| Wrong PKCE | `--fault pkce` | `PKCE_MISMATCH` |
| Spoofed issuer | `--fault issuer` | `ISSUER_MISMATCH` |
| Spoofed audience | `--fault audience` | `AUDIENCE_MISMATCH` |
| Wrong nonce | `--fault nonce` | `NONCE_MISMATCH` |
| Bad signature | `--fault signature` | `INVALID_ID_TOKEN_SIGNATURE` |
| Expired token | `--fault expired` | `ID_TOKEN_EXPIRED` |
| Mover | `lab-move`, try pre-change tokens | Old IdP/RP sessions revoked, Finance access gone |
| Leaver | `lab-leaver`, retry login and access | No new session created, old token denied |
| Audit | `audit` | Trail and reasons present; no raw tokens/codes logged |

A test passes only when **no unauthorized session or permission is created**. For example, in the `--fault signature` test, printing DENIED is insufficient: you must verify no `RP_SESSION` was created and no access succeeds using that failed flow.

## 12. From Simulation to Production OIDC Deployment

### 12.1. Registering the IdP and Applications

On an OIDC-compliant IdP, configure each application:

| Item | Production Design |
|---|---|
| **Issuer** | Exact URL from OIDC Discovery, HTTPS; pinned in trusted app config |
| **Discovery** | `/.well-known/openid-configuration` to retrieve authorization/token/JWKS endpoints per issuer |
| **Client ID** | Distinct Client IDs for Portal and Finance; distinguish public vs. confidential clients |
| **Client authentication** | Confidential clients authenticate per IdP-supported method; store credentials in secret manager |
| **Response type** | Authorization Code; enable PKCE S256, avoid legacy implicit flow |
| **Redirect URI** | Exact HTTPS registered URI; no wildcards or user-controlled redirects |
| **Scopes** | `openid` mandatory for OIDC; add profile/email only when truly needed |
| **State and nonce** | Random, bound to RP session; single-use and expiration-checked |
| **PKCE** | 43–128 character verifier from CSPRNG, S256 challenge, verified at token endpoint |
| **ID token** | Verify signature via issuer-matched JWKS, `iss/aud/exp/iat/nonce`, `azp` where needed, and allowed-algorithm policy |
| **MFA** | Based on trusted `amr/acr/auth_time`; use WebAuthn/FIDO2 or passkeys for sensitive privileges |
| **Session** | `Secure`, `HttpOnly`, appropriate `SameSite` cookies, TTL, CSRF protection, and session rotation |
| **Logout** | RP logout; OIDC RP-Initiated Logout / Front/Back-Channel Logout if supported by IdP and clients |
| **Provisioning** | SCIM User/Group lifecycle, RBAC mapping, tenant isolation, reconciliation, and revocation |
| **Audit** | Logins, callback denials, session issuance, role/MFA decisions, logouts, and revocations |

To stand up a real environment, you need an IdP test tenant, two registered applications, development redirect URIs, TLS, compliant secret storage, and a reputable OIDC SDK. This lab uses `example.test` hosts purely as architectural examples; no actual logins occur against those URLs.

### 12.2. Limitations to Address Before Deployment

**Mock ID token uses HS256 in a single database.** In real OIDC, RPs must never simulate an issuer or trust an arbitrary app-controlled shared key. Securely fetch metadata and JWKS, implement controlled key caching/rotation, restrict allowed algorithms, and use an SDK for edge cases. Never roll your own JWT parser or callback handler in production.

**State in the lab is looked up solely by hash in SQLite.** This illustrates validating a random value but lacks full binding to the initiating browser session/cookie. Production must tie flows to the same user-agent and properly handle multiple tabs, state expiry, callback replay, and CSRF.

**Provider and RP run inside the same process.** This checks logical ordering but omits full network boundaries: browser CSRF, cookies, TLS, reverse proxies, code interception, token substitution, IdP mix-up, back-channel calls, rate limits, and key rotation. Test all of these in an integration environment.

**MFA is simulated via the `--mfa` flag.** That flag verifies neither a device nor a user. Production uses IdP-supported methods, prioritizing phishing resistance for admins and checking appropriate assurance before privileged access. Never accept client-asserted `mfa=true` parameters.

**Roles are read from the mock IAM DB.** Production RPs must determine roles/permissions from authoritative sources rather than relying on emails or stale token groups. Combine RBAC/ABAC to enforce tenant, Joiner–Mover–Leaver state, resource permissions, Separation of Duties, and session validity.

**Logout/revocation is just deleting DB rows.** Real systems must account for independent IdP and RP sessions, access/refresh token lifetimes, SaaS sessions, back-channel logout if supported, and post-Leaver reconciliation. When the IdP is unavailable, systems must not bypass authentication or MFA to continue privileged access.

### 12.3. Integrating Identity Lifecycle and Service Accounts

```mermaid
flowchart TD
    H["HR: JOINER / MOVER / LEAVER"] --> I["IAM: verify, version, role policy"]
    I --> Q["Provisioning outbox"]
    Q --> SCIM["SCIM IdP and SaaS"]
    SCIM --> SSO["SSO + MFA"]
    I --> PD["RBAC/ABAC decision"]
    PD --> APP["Application / PEP"]
    SSO --> APP
    I --> REV["Revoke sessions/tokens on role or state change"]
    REV --> SSO
    REV --> APP
    APP --> AUD["Audit + Reconciliation"]
    SCIM --> AUD
```

- **Joiner:** Open application login only after identity is verified, approved, effective date reached, provisioned, and required assurance satisfied.
- **Mover:** Recompute permissions, revoke old memberships/roles and invalidated sessions; update apps and check for residual access.
- **Leaver:** Disable at IdP, revoke RP and downstream sessions/tokens, remove direct grants, protect audit data, check for orphan accounts.
- **Service account:** Never use interactive employee SSO screens to authenticate automation; prefer workload federation, OAuth 2.0 client credentials, or suitable token issuance with owner, scope, rotation, and expiration.
- **Review:** Reconcile HR–IAM–IdP–applications; identify unrevoked accounts, excess groups, and live sessions following permission changes.

## 13. Deliverables and Evaluation Criteria

Submission package includes:

1. `sso_lab.py`, descriptions of Portal/Finance OIDC client configurations, and the authorization code + PKCE diagram.
2. Output of the normal Portal flow and **SSO from Portal to Finance** using the same IdP session, documenting that each RP holds its own session.
3. Test table from Section 11 with **command, input, expected result, actual result, PASS/FAIL**; redact all state/code/session tokens before sharing.
4. Evidence that callbacks reject wrong state, code replay, bad PKCE, invalid issuer/audience/nonce/signature/expiry without issuing unauthorized sessions.
5. Evidence that Finance blocks users lacking role/MFA or from another tenant, and that Mover/Leaver revoke old sessions.
6. Production deployment proposal: client registration, OIDC Discovery/JWKS, secret management, MFA, logout/revocation, SCIM, access reviews, and separation of service accounts.

| Criterion | Points |
|---|---:|
| Understanding of issuer, client, redirect, flow, and SSO boundaries | 20 |
| Authorization Code + PKCE, state/nonce, token validation | 25 |
| Multi-app SSO, separate sessions, role/tenant/MFA enforcement | 20 |
| Callback and security error testing with evidence | 15 |
| Joiner–Mover–Leaver, session revocation, SCIM, and auditing | 15 |
| Documentation, diagrams, and reproducibility | 5 |
| **Total** | **100** |

**Passing criteria:** An ACTIVE user can SSO from Portal to Finance via a valid IdP session; each RP issues a session only after validating the flow and token; users lacking Finance role/MFA are denied; invalid callbacks issue no sessions; Mover/Leaver invalidate old sessions with a downstream revocation plan.

### Advanced Discussion Questions

1. Why is using PKCE alone without validating `state` or binding the browser session insufficient against login CSRF?
2. If an ID token has `aud` matching a different client ID but a valid signature, may the RP accept it? Why or why not?
3. If a user's email changes during Mover, how should `sub`, SCIM `externalId`, and SCIM `id` be managed to avoid duplicate accounts?
4. If an employee already signed in via SSO at the IdP when their Finance permissions are revoked, how should the application handle existing sessions to minimize revocation lag?
5. When an IdP supports `amr` and `acr`, what conventions must applications establish to verify a session satisfies phishing-resistant MFA policy?
6. If an application supports only SAML rather than OIDC, what equivalent checks must apply to assertion, audience, recipient, destination, InResponseTo, and validity period?
7. When a service account needs automated API access, why should an employee's SSO browser session and OTP code never be used as credentials?

This hands-on lab is complete when you can explain and simulate **secure SSO with Authorization Code + PKCE, separated IdP/RP sessions, proper token validation, and identity-lifecycle-driven access checks**.
