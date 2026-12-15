# Revoking Old Sessions on Password Change

## 1. Why Is Changing the Password Not Enough to Protect the Account?

When a user **changes their password**, the server typically verifies the current password, validates the new password, and then creates a new **password hash** using Argon2id, bcrypt, scrypt, or PBKDF2 with an appropriate salt and cost parameters. This step is necessary to prevent anyone from logging in with the **old password**.

However, someone may already be logged in. After a successful login, the application typically issues a **session cookie**, **access token**, or **refresh token**. These credentials allow authenticated requests to be sent **without re-entering the password on every request**.

If an attacker has stolen a session token, updating the password hash in the database **does not automatically invalidate that token**. The attacker can keep using the hijacked session until the application explicitly rejects the session, the token expires, or it is revoked by an enforced mechanism.

Accordingly, within the **Password Change** chapter, this lesson answers:

1. Which sessions need to be revoked when a password changes?
2. How do we ensure old sessions **can no longer authorize requests**, even while the token still sits on a device?
3. What are the differences between server-side sessions, JWTs, and refresh tokens?
4. How do we prevent *race conditions*, stale caches, or multi-node deployments from letting old sessions continue working?
5. How do we test and prove that sessions are invalidated within the design's guarantees?

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, session revocation is the **post-authentication session defense layer**, complementing offline-resistant password hashing. A strong KDF does not replace session management.

> **Remember upfront:** **Changing a password does not automatically log out devices.** A separate **session/token revocation mechanism** must be designed and tested. When account takeover is suspected, revoke all at-risk sessions rather than only changing the password.

## 2. Distinguishing Password Hash, Session, and Refresh Token

| Component | What Does It Prove or Permit? | Where Is It Typically Stored? | Does Password Change Automatically Invalidate It? |
| --- | --- | --- | --- |
| **Password hash** | Used to verify a user-supplied password | Account database | **Changes** when a new hash is created from the new password |
| **Opaque session ID** | References a server-managed authenticated session | Client cookie; session state on server | **No**, unless the server deletes or marks it invalid |
| **Self-contained access token (JWT)** | Carries claims for APIs to verify permissions within token lifetime | Client or cookie, depending on architecture | **Not by default**; signature stays valid until expiry or a revocation check |
| **Refresh token** | Requests a new access token without re-entering password | Secure client storage; token/family record on server | **No**, unless the token or token family is revoked/disabled |
| **Persistent login / "Remember me"** | Maintains long-lived signed-in state | Long-lived cookie/token and server-side record | Requires **separate handling** if not sharing the revocation mechanism |
| **API key / app password** | Grants programmatic or device-specific access | Dedicated credential/token store | Not necessarily affected by a user's password change |
| **Open WebSocket connection** | Streams data over an authenticated connection | Live connection on server | Does not close automatically just because DB updated password hash |

A **password hash** is not a session token. Password KDFs like Argon2id use random salts and work factors to make each offline guess costly in CPU/RAM. By contrast, a **session token** must have enough randomness to be unguessable and be checked against current authorization state.

A 256-bit random session token can be stored as a **SHA-256 digest of the token** in the session store, because the input is a high-entropy CSPRNG-generated token. This is **completely different** from storing user passwords with `SHA256(password)`—which is far too fast for guessable human inputs.

## 3. Deciding the Revocation Policy by Scenario

There is no single session keep/revoke rule for every product. Publish an explicit policy by event type and risk level:

| Event | Typical Policy to Consider | Notes |
| --- | --- | --- |
| **Proactive password change**, after verifying old password and required factors | Revoke **all other sessions**; current session may **rotate its token** and stay signed in after re-check | Convenient UX, but requires protection against session fixation/hijack |
| **Password change under suspected session compromise** | Revoke **all old sessions**, including the current one; issue a new session only after proper verification | Prevents an attacker from keeping the hijacked session |
| **Forgot-password reset** via recovery token/email | Default toward **revoking all old sessions and refresh tokens** | Never assume the person resetting is logged in on all devices |
| **Forced post-incident / admin reset** | Revoke all in-scope session credentials, require reauthentication | Consider API keys, long-lived connections, and federated systems |
| **Work factor upgrade/rehash** where input password **did not change** | Not always necessary to log out every device | This upgrades verification data, not a secret change event |
| **Account locked, deleted, or disabled** | Immediately revoke or reject sessions per policy | Never let stale sessions bypass a blocked status |

**Important:** If an attacker **knows the new password**, revoking old sessions does not stop them from logging in again. If an attacker holds a **separate refresh token or API key**, changing only the password hash does not revoke those either. Map out the system's entire credential surface.

### What Does "Sign Out of All Devices" Mean?

A button labeled this must have a testable definition: upon completion, **every session within the revocation scope** must be rejected at the relevant authorization check within the published propagation window. Never promise "instant sign-out" if active JWTs remain usable until expiration with no revocation check.

If keeping the current session, **mint a new token** rather than retaining the pre-change session ID by default. For high-risk flows, require a full fresh login.

## 4. Password-Change and Session-Revocation Flow

A typical secure flow:

1. Client sends password-change request over **HTTPS** inside an active, permitted session.
2. Server checks **CSRF** if using auto-sent cookies, enforces rate limits, and confirms current session/authority.
3. For sensitive changes, require **re-verifying the current password** and/or **MFA/step-up authentication** per policy.
4. Validate the new password (length, common/breached passwords, input bounds) and generate a **new hash** with a fresh random salt and appropriate work factor.
5. In **a consistent transaction**, swap the password hash and update authentication state/version; revoke old sessions/refresh tokens within scope.
6. If permitted to remain signed in on the current device, create a **new session with a fresh random token** once security conditions are satisfied.
7. Return success only after mandatory security updates complete; notify of the password change via an appropriate channel **without sending passwords**.
8. APIs on old devices must reject revoked tokens, return appropriate auth errors, and require re-login.

~~~mermaid
sequenceDiagram
    actor U as User
    participant A as Password Change API
    participant D as Database/Session store
    participant K as Password KDF
    actor O as Device with old session
    U->>A: Change password over HTTPS + current session
    A->>D: Read credential + check session
    A->>K: Verify current password
    K-->>A: Valid
    A->>A: New password policy / MFA if required
    A->>K: Generate new hash with fresh salt
    K-->>A: New verifier
    A->>D: Transaction: update hash + increment auth_version + revoke old sessions
    D-->>A: Commit succeeded
    A-->>U: Confirmation; new session if policy allows
    O->>A: Send request using old session
    A->>D: Check revoked/auth_version
    D-->>A: Session invalid
    A-->>O: 401; require re-login
~~~

**Do not split "password changed" and "will revoke sessions later" into outcomes treated as equally safe** if policy requires concurrent revocation. A delayed or failed background job creates a window where the password has changed yet the attacker's session remains active.

## 5. Two Common Mechanisms: Session Store and Auth Version

### 5.1. Per-Session Revocation

With **server-side sessions**, the session table or store may contain:

~~~text
session_token_digest | user_id | issued_at | expires_at | revoked_at
~~~

On password change, the server locates all sessions for the user and either:

- Sets `revoked_at` for sessions in revocation scope; or
- Deletes session records from the store, if the storage model permits.

Every protected request must verify that the **session exists, is not revoked, is not expired, and the account remains valid**. Clearing the cookie only in the **operating browser** is insufficient: an attacker still holds a copy of the token on another device.

**Risk:** If the system caches sessions without checking the authoritative source or invalidating the cache, a token already revoked in the DB can still be accepted from cache.

### 5.2. Revocation via `auth_version` or `session_epoch`

A complementary mechanism stores a **monotonically increasing authentication version** per account:

~~~text
accounts:
  id = 42
  auth_version = 8

sessions:
  user_id = 42
  auth_version = 8
~~~

On password change, increment `auth_version` from 8 to 9. When verifying a request, the server accepts a session only if:

\[
\text{session.auth\_version}
=\text{account.auth\_version}
\]

Sessions carrying version 8 immediately become **stale relative to the authoritative state**. This invalidates sessions in bulk **even if an individual session record was missed**, provided every API checks the current version against a consistent source.

| Mechanism | Advantage | Limitation |
| --- | --- | --- |
| Delete/mark each session | Granular per-device management; can revoke individual sessions | Must know every store and handle caches/replicas |
| Account-level `auth_version` | Simple bulk revocation; defense-in-depth if a session is missed | Requires checking version on every authorization or proper cache invalidation |
| Combine both | Per-device management **and** full invalidation on password change | Increases operational and synchronization responsibilities |

**Atomically incrementing versions** generally avoids pitfalls of timestamp comparisons like `issued_at < password_changed_at`. Timestamps can suffer from coarse resolution, clock skew across nodes, or boundary bugs when two operations occur within the same second.

## 6. Python Example: Argon2id + SQLite Revoking All Old Sessions

This example simulates **a single process** with an **in-memory SQLite** database. Its goal is to demonstrate four things:

1. Passwords are stored with **Argon2id**, never plaintext.
2. Session tokens come from a cryptographic random source, storing only the **SHA-256 digest of the random token**.
3. Password change increments `credential_version` and `auth_version` while marking all old sessions revoked.
4. The new session (if policy permits) receives a **new token** and new version; old tokens are rejected.

**Illustrative example, not a production login server.** Package: `python -m pip install argon2-cffi`. A real application also requires CSRF checks, MFA/step-up, rate limiting, password policy enforcement, secure DB connections, multi-node distribution, and cookie/refresh-token controls.

~~~python
import hashlib
import secrets
import sqlite3
import time

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB: benchmark candidate only.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

db = sqlite3.connect(":memory:", isolation_level=None)
db.row_factory = sqlite3.Row
db.execute("PRAGMA foreign_keys = ON")
db.executescript("""
CREATE TABLE accounts (
    id INTEGER PRIMARY KEY,
    password_hash TEXT NOT NULL,
    credential_version INTEGER NOT NULL DEFAULT 1,
    auth_version INTEGER NOT NULL DEFAULT 1,
    account_state TEXT NOT NULL DEFAULT 'ACTIVE'
);
CREATE TABLE sessions (
    token_digest BLOB PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES accounts(id),
    auth_version INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    revoked_at INTEGER
);
""")


def digest_token(raw_token: str) -> bytes:
    # Token is 256-bit random, NOT a user password.
    return hashlib.sha256(raw_token.encode("ascii")).digest()


def active_session(raw_token: str, now: int):
    if (
        not isinstance(raw_token, str)
        or not raw_token.isascii()
        or len(raw_token) > 256
    ):
        return None
    return db.execute(
        """SELECT s.user_id, s.auth_version, a.credential_version
           FROM sessions AS s
           JOIN accounts AS a ON a.id = s.user_id
           WHERE s.token_digest = ?
             AND s.revoked_at IS NULL
             AND s.expires_at > ?
             AND s.auth_version = a.auth_version
             AND a.account_state = 'ACTIVE'""",
        (digest_token(raw_token), now),
    ).fetchone()


def issue_demo_session(user_id: int, now: int) -> str:
    # Demo only: production must verify credentials and check
    # version/issuance context inside a transaction.
    row = db.execute(
        "SELECT auth_version FROM accounts WHERE id = ?",
        (user_id,),
    ).fetchone()
    token = secrets.token_urlsafe(32)
    db.execute(
        """INSERT INTO sessions(
             token_digest, user_id, auth_version, expires_at, revoked_at)
           VALUES (?, ?, ?, ?, NULL)""",
        (digest_token(token), user_id, row["auth_version"], now + 3600),
    )
    return token


def change_password(
    old_session_token: str,
    old_password: str,
    new_password: str,
    now: int,
) -> str | None:
    # Demo: production must enforce password policy and MFA/step-up.
    if len(new_password.encode("utf-8")) < 12:
        return None

    session_before = active_session(old_session_token, now)
    if session_before is None:
        return None

    user_id = session_before["user_id"]
    account = db.execute(
        "SELECT password_hash, credential_version FROM accounts WHERE id = ?",
        (user_id,),
    ).fetchone()
    if account is None:
        return None

    try:
        hasher.verify(account["password_hash"], old_password)
    except (VerificationError, InvalidHashError):
        return None

    # Heavy KDF runs BEFORE the transaction to avoid holding locks too long.
    new_hash = hasher.hash(new_password)
    replacement_token = secrets.token_urlsafe(32)

    db.execute("BEGIN IMMEDIATE")
    try:
        # Re-check to prevent races with concurrent password changes,
        # revocations, or account locks occurring during verify/hash.
        current = active_session(old_session_token, now)
        if (
            current is None
            or current["user_id"] != user_id
            or current["credential_version"]
               != account["credential_version"]
        ):
            db.rollback()
            return None

        changed = db.execute(
            """UPDATE accounts
               SET password_hash = ?,
                   credential_version = credential_version + 1,
                   auth_version = auth_version + 1
               WHERE id = ?
                 AND credential_version = ?
                 AND account_state = 'ACTIVE'""",
            (new_hash, user_id, account["credential_version"]),
        )
        if changed.rowcount != 1:
            db.rollback()
            return None

        # All old sessions, including the current one, are revoked.
        db.execute(
            """UPDATE sessions SET revoked_at = ?
               WHERE user_id = ? AND revoked_at IS NULL""",
            (now, user_id),
        )

        # Demo policy: recreate current session with a new token.
        db.execute(
            """INSERT INTO sessions(
                 token_digest, user_id, auth_version,
                 expires_at, revoked_at)
               VALUES (?, ?, ?, ?, NULL)""",
            (
                digest_token(replacement_token),
                user_id,
                current["auth_version"] + 1,
                now + 3600,
            ),
        )
        db.commit()
        return replacement_token
    except Exception:
        db.rollback()
        raise


now = int(time.time())
db.execute(
    "INSERT INTO accounts(id, password_hash) VALUES (?, ?)",
    (42, hasher.hash("mat-khau-cu-chi-dung-demo")),
)
old_session_a = issue_demo_session(42, now)
old_session_b = issue_demo_session(42, now)

new_session = change_password(
    old_session_a,
    "mat-khau-cu-chi-dung-demo",
    "mat-khau-moi-rieng-cho-demo",
    now + 10,
)
assert new_session is not None
assert active_session(old_session_a, now + 11) is None
assert active_session(old_session_b, now + 11) is None
assert active_session(new_session, now + 11) is not None

updated_hash = db.execute(
    "SELECT password_hash FROM accounts WHERE id = 42"
).fetchone()["password_hash"]
assert hasher.verify(updated_hash, "mat-khau-moi-rieng-cho-demo")
db.close()
~~~

### Why Does the Code Re-Check State Inside the Transaction?

Verifying Argon2id and generating a new hash take noticeable time. During that interval:

- Another request may have changed the password.
- The account owner may have reset the password and revoked sessions.
- The account may have been locked by a risk engine.

If the server updates **without re-checking**, a slow operation could overwrite a newer credential or reissue a session against a revoked state. Hence, the sample uses `credential_version` to guard the update and `auth_version` to invalidate old sessions.

**Limitation:** In-memory SQLite only simulates atomicity at demo scope. Production requires real DB transactions/locking and consistency policies; separate session stores, multiple services, event buses, caches, and other safeguards may be involved. MFA/CSRF/cookie handling are not implemented in this snippet.

## 7. Self-Contained JWTs: Why Changing Password Hash Does Not Revoke Them?

A **validly signed JWT** can be verified by an API using its signature, `exp` claim, and other claims **without reading the account's database**.

Suppose:

~~~text
T0: JWT for user 42 is issued, exp = T0 + 15 minutes.
T1: User 42 changes password, server increments auth_version.
T2: API checks only JWT signature + exp, ignoring auth_version.
T3: Old JWT can still be accepted by the API until expiry.
~~~

Changing the password hash **does not make an old JWT's signature invalid**. Revoking prior to `exp` requires an additional mechanism:

| Mechanism | How It Works | Trade-offs |
| --- | --- | --- |
| **Token version / `auth_version` claim** | Embed version in token and compare against current version at an authoritative source | Requires checking state on every request or reliable cache invalidation |
| **Denylist by `jti`** | Mark specific JWTs revoked until expiry | Must store and check revocation list; manage TTLs and sync |
| **Short access-token TTL** | Shrinks the usage window of old tokens | **Does not revoke immediately**, only bounds remaining lifetime |
| **Token introspection / central gateway** | Every API queries an auth component for token validity | Increases availability dependency, latency, and caching needs |
| **Rotating JWT signing key** | Invalidates all tokens signed by the retired key | Broad blast radius; not a normal solution for a single user's password change |

**Design example:** JWT carries claim `auth_version=7`; after password change, DB has `auth_version=8`. APIs must compare and **reject** version 7 tokens. If an API does not check current state, the version claim alone **provides no revocation**.

You cannot simultaneously promise **completely stateless JWTs with zero state lookups** and **immediate per-user revocation of all issued JWTs**. This architectural trade-off must be explicitly stated.

## 8. Refresh Tokens and "Remember Me" Require Separate Revocation

A short-lived access token can still be renewed if an **old refresh token** stays valid. Therefore, revoking only access tokens while neglecting refresh tokens allows an attacker to maintain access.

Systems commonly track refresh tokens by **token family** or per device:

~~~text
account_id | token_family_id | token_digest | issued_at | expires_at
           | rotated_at      | revoked_at  | auth_version
~~~

When the password changes and policy requires signing out all devices:

1. Invalidate **all old refresh tokens/token families** for the account.
2. Invalidate corresponding persistent login / "Remember me" tokens.
3. Prevent old access tokens from authorizing post-revocation, via version/introspection/denylist per target guarantees.
4. If the user keeps their current session, mint a **new refresh token** bound to the new authentication version and protect it properly.
5. If reuse of a rotated refresh token is detected, trigger replay detection and revoke the token family per policy.

**Refresh token rotation** usually means each valid token use mints a new token and invalidates the prior one. With concurrent refresh requests, handle races, token families, and atomicity carefully; do not let two "latest" refresh tokens stay long-lived unexpectedly.

For mobile apps, deleting tokens on the client **is not enough** if a copy of the token on another device remains valid. Rejection state must be enforced at the server or shared auth component.

## 9. Race Conditions: How Can Old Sessions Come Back to Life?

### 9.1. Password Change Concurrent with Login

~~~text
Request A: verifies old password       -> valid
Request B: changes to new password     -> commits + increments auth_version
Request A: issues new session          -> if not re-checked,
                                          may grant access from stale credential
~~~

**Solution:** After password verification, at the moment of **issuing the session**, confirm that the account and `credential_version`/`auth_version` still match the verified record. If the credential changed, **do not issue a session** from the stale verify result.

Merely incrementing `auth_version` is **not enough** if a late login request reads the new version to stamp onto a session while still relying on an **old password verified before the change**.

### 9.2. Two Simultaneous Password-Change Requests

If two requests read the same old password hash and both verify successfully, both can compute different new hashes. With blind writes, the slower request overwrites the newer result.

**Solution:** Use `credential_version` and version predicates in a transaction (*optimistic locking* / compare-and-swap); only one update matching the observed version is accepted. The other request must fail cleanly or require re-verifying against the new state.

### 9.3. In-Flight Request When Revoked

If a request passed session validation **before revocation occurred**, it can continue running even after the session was invalidated. This means:

- Checking the token at request entry **does not automatically abort work already started**.
- For sensitive actions (funds transfers, email changes, API key creation, password changes), you may need to **re-check authority/state right before commit** or use consistent transactions.
- For WebSockets and background jobs, design connection termination, version re-checks at meaningful checkpoints, or revocation event propagation.

**Never promise "instant revocation" if pre-authorized in-flight requests can still finish.** Define enforcement boundaries clearly and test them.

## 10. Caches, Multiple Nodes, and Multi-Region Deployments

In multi-instance systems, sessions may be verified via local caches, Redis, primary databases, read replicas, or auth gateways.

~~~mermaid
flowchart LR
    U["Client holding old token"] --> G["API Gateway"]
    G --> A["API node A"]
    G --> B["API node B"]
    A --> C["auth_version cache"]
    B --> C
    C --> D["Authoritative auth state store"]
    D --> E["Password change + increment auth_version"]
    E --> F["Cache invalidation event / state update"]
    F --> C
~~~

**Risk:** Node A reads a stale version from cache and keeps accepting sessions after Node B changed the password hash and version in the DB.

Mitigate this risk by:

1. Identifying the **authoritative source of state** for versions/revocation and the required consistency model.
2. Ensuring every API accessing sensitive data **enforces** session/token checks—not just frontend screen checks.
3. Implementing **cache invalidation** (pub/sub, event bus, versioned cache keys) and bounded TTLs. Evaluate propagation lag, dropped events, and stale caches.
4. For high-security operations, consider reading state from a **sufficiently consistent** source and rejecting cleanly if the revocation system is unavailable (*fail closed* when required by policy).
5. Measuring **the time from password-change commit until every API rejects old sessions**, including across regions/nodes.
6. Auditing long-lived connections, API gateways, queues, and workers to see if they retain authority derived from old sessions.

If a version cache has a 60-second TTL without invalidation, **the acceptance window for old sessions can last until the cache expires**. Document this limit in the design; never label it "instant revocation."

## 11. Cookies, CSRF, and Protecting the New Session

Revoking old sessions only helps if the **new session** is not leaked or bound to an attacker-controlled session.

In cookie-based web apps:

- Prefer session cookies with `HttpOnly` and `Secure`, choosing `SameSite` to fit real login flows.
- Consider `__Host-` cookie prefixes if browser requirements are met: `Secure`, `Path=/`, and **no** `Domain` attribute.
- Never place session tokens in URLs, logs, analytics, or JS-readable cookies unnecessarily.
- Protect password-change POSTs with **CSRF tokens** or appropriate anti-CSRF defenses. `SameSite` is a supporting layer, not a universal substitute for all CSRF controls.
- **Rotate the session ID/token after sensitive events** to curb session fixation; if issuing a new refresh token, store it per token security policy.
- Never resurrect an old session by restoring cookies from local storage or syncing historical tokens across devices.
- Enforce session expiration, inactivity controls, device tracking, and a "sign out of other devices" feature where supported.

Example header for **a new session cookie**:

~~~http
Set-Cookie: __Host-session=<new-token>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

This is an illustrative template. In real bearer-cookie deployments with path/redirect configurations, review domain policies, CSRF, cross-site logins, reverse proxies, and XSS risk. A single fixed `SameSite` setting does not suit every service.

## 12. Notification Emails and Post-Change Incident Handling

After a successful password change, send a notification to a verified channel per policy:

- Confirm that the password changed, when it happened, and relevant device/activity details.
- Clearly state whether all old sessions were signed out, or only sessions on other devices—**matching actual behavior**.
- If the user did not perform the action, guide them to safe account locking/recovery steps.
- Never include the new/old password, password hash, session cookie, refresh token, or details sufficient to hijack the account in the email.

If the password change responded to **suspected compromise**, consider:

1. Revoking all sessions, refresh tokens, and dependent credentials at risk.
2. Evaluating rotating/revoking API keys, app passwords, and third-party tokens per granted scope.
3. Checking whether recovery info, email/phone, MFA, and registered devices were altered without authorization.
4. Reviewing anomalous activity, login history, and any sensitive operations that occurred.
5. Blocking login with the old password; ensuring the user sets an unguessable, unique new password hashed properly by a password KDF.

Notification emails are **not a revocation mechanism**. Revocation must happen server-side; email delivery can run asynchronously once the security state change has committed.

## 13. With IdP/SSO, OAuth, and Third-Party Services

In an architecture with an **Identity Provider (IdP)**, changing a password in one place may **not automatically revoke** sessions across all connected apps:

| Component | What to Verify |
| --- | --- |
| **IdP session** | Does the IdP enforce a session revocation policy on password change/reset? |
| **OIDC/SAML apps** | Do apps keep local sessions after SSO? Do they receive and enforce logout/back-channel events? |
| **OAuth access/refresh tokens** | Is there a revocation endpoint and token/grant revocation policy? |
| **Authorized third-party apps** | Should grant access be revoked when an account is compromised? |
| **Mobile/offline clients** | How are tokens cached, when is re-auth forced, and how far do logout commands reach? |
| **WebSockets and background jobs** | Is authority derived from old sessions still usable post-revocation? |

Do not claim "changing your password logs you out of all apps" if the system lacks integration and verified enforcement. Some services even use **password-independent API keys** requiring separate revocation workflows.

For sensitive access, maintain an **inventory of credential types** and a revocation contract for each; document the responsible component and effective window.

## 14. Testing Old Session Revocation

A solid test suite must establish multiple sessions **using test data**, change the password, and retry from old sessions through **real authentication paths** (not just checking DB row counts).

| Test Scenario | Expected Outcome |
| --- | --- |
| Two devices A and B signed in; A changes password | Per chosen policy, B is rejected; A is also revoked or rotated to a new token |
| Reusing old cookie/session ID after password change | Rejected across all protected APIs |
| Logging in with old password after change | Fails verification |
| Logging in with new password | Succeeds if account and other factors are valid |
| Old refresh token requests a new access token | Rejected after revocation |
| Unexpired old JWT with version-checking API | Rejected because `auth_version` incremented |
| Unexpired old JWT, API does **not** check version | May remain valid until `exp`; document as a design limit |
| Multiple API nodes with separate caches | Rejects old tokens within the defined propagation window |
| Two concurrent password-change requests | Newer password not overwritten by stale verify result |
| Login with old password concurrent with password change | No new session issued from replaced credential |
| Sensitive request started prior to revocation | Re-checks authority before commit if required by policy |
| Account locked during password-change processing | No new session issued and no unintended unlock |
| WebSocket opened before password change | Closed or blocked from privileged actions per design |
| Logout-all with stale cache data | System detects, rejects cleanly, or documents exact propagation window |
| Forgot password / email reset | All in-scope old sessions and refresh tokens revoked |
| User only rehashed for cost upgrade, password unchanged | Revocation behaves per policy; no accidental mass sign-out |

### Operational Metrics to Track

- Count of revoked sessions/refresh tokens by **event category** and revocation failure rate.
- Latency from **password-change commit** until every API rejects old sessions.
- Count of stale tokens retried, refresh replay detections, and suspicious behavior.
- Password-change latency covering password KDF, transaction, and session store.
- Rate of 401/403 responses on protected APIs post-revocation, without logging tokens.
- Cache/event invalidation lag across multi-node and multi-region setups.

**Never measure security solely by whether the frontend redirects to the login screen.** Attackers can send requests directly with old tokens; rejection must be verified **server-side**.

## 15. Common Implementation Mistakes

**"Once the Argon2id hash changes, old sessions break immediately."** False. The hash verifies passwords; existing sessions require a dedicated revocation mechanism.

**"Deleting the cookie in the current browser signs out all devices."** False. Copies of the token on other devices can still be accepted by the server.

**"JWTs have `exp`, so revocation is immediate."** False. A short `exp` bounds exposure; it does not immediately invalidate old JWTs on password change.

**"Putting `auth_version` in the JWT without API checks is enough."** False. Claims do not magically track newer versions; APIs must check against an authoritative state source.

**"Revoke only the access token, no need to touch refresh tokens."** False. A valid refresh token can mint new access tokens.

**"Comparing password-changed timestamps is always safer than versions."** Not necessarily. Clock skew and timestamp resolution cause edge bugs; atomically incremented versions are clearer.

**"Cost-upgrade rehashing is the same as changing a password."** Inaccurate. Rehashing the same password does not invalidate the old secret; revocation policies must distinguish the two events.

**"If the user changes password from device A, keeping cookie A as-is is fine."** Risks session fixation; if keeping the user logged in, rotate the session ID/token after reauthentication per policy.

**"Revocation can run in a background job whenever."** Unsuitable when security requires revocation upon commit. Delayed/failed jobs leave an exposure window.

**"Add a cache for `auth_version` with no invalidation."** False. Stale cache entries can keep revoked tokens accepted for a window of time.

**"After password change succeeds, all WebSockets close automatically."** Not by default. Close events or periodic re-authorization checks must be designed explicitly.

**"Checking the DB count of revoked sessions completes testing."** Insufficient. Test old tokens against real APIs, refresh endpoints, and distributed gateways/caches.

## 16. Session-Revocation Design Checklist on Password Change

- [ ] Clearly distinguish password change, reset, suspected takeover, and cost-upgrade rehash.
- [ ] Publish revocation policy: all sessions or other sessions only; how the current session is handled.
- [ ] Require an active session, current-password verification, and risk-based MFA/step-up.
- [ ] Use HTTPS, rate limiting, and CSRF protection suited to client/cookie type.
- [ ] Hash the new password with Argon2id or an approved KDF, fresh random salt, and benchmarked cost.
- [ ] Update password hash and increment auth version/revoke sessions in a consistent workflow.
- [ ] Every protected API must check session expiration, non-revoked status, and current `auth_version`.
- [ ] If keeping current device signed in, rotate session token and bind the new version; never reuse old session ID.
- [ ] Invalidate refresh tokens/token families, "Remember me", and secondary credentials within policy scope.
- [ ] If using JWTs, define pre-`exp` revocation checks or clearly document remaining lifetime limits.
- [ ] Prevent races across login, password change, reset, and session issuance using versions/transactions/CAS.
- [ ] Synchronize caches, gateways, DB replicas, and nodes; define a revocation propagation SLO.
- [ ] Handle open connections, long-running tasks, and sensitive requests started prior to revocation.
- [ ] Protect cookies with `Secure`, `HttpOnly`, and appropriate `SameSite`; keep tokens out of URLs/logs.
- [ ] Send password-change notifications with a response flow if the user does not recognize the activity.
- [ ] Test with at least two sessions and one old refresh token; confirm server rejection after password change.
- [ ] Record metrics for revocations, propagation lag, and failures without logging passwords, session tokens, or refresh tokens.

## 17. Self-Check Questions

1. **Does a successful password change automatically revoke session cookies on other devices?** No. Changing the password hash does not directly affect the session store unless the application implements revocation.
2. **Why must refresh tokens be revoked alongside access tokens?** Because a valid refresh token can mint new access tokens after old access tokens expire or are blocked.
3. **How does `auth_version` enable bulk revocation?** Incrementing the account's version causes sessions/tokens carrying older versions to be rejected when APIs check current state.
4. **Can self-contained JWTs be revoked immediately solely by changing the password hash?** No. State lookups/denylist/introspection or accepting the remaining lifetime until `exp` is required.
5. **Why re-check credential version when issuing a session?** So a login request that verified an old password earlier cannot mint a valid session after the password has changed.
6. **If keeping the user signed in on the device performing the change, what should happen to its current token?** Revoke the old token and issue a fresh random token tied to the new auth version after appropriate re-verification.
7. **Why is deleting cookies in the browser insufficient for "logout all"?** The server can still accept copied tokens from other devices or attackers.
8. **What problem occurs if an old session is still accepted from cache post-commit?** A consistency/propagation risk; cache invalidation or authoritative-source checks are needed.
9. **Why is cost-upgrade rehashing not the same as a password change?** Rehashing the same secret does not change the underlying password, so it does not neutralize an exposed password.
10. **How do you verify revocation truly works?** Replay old tokens against protected APIs, test refresh flows, multiple nodes, and concurrency cases; never rely solely on UI logout redirects.

**Remember:** **Revoking old sessions** is an independent but essential safeguard after **password change or reset**. Updating the hash with Argon2id/bcrypt/scrypt/PBKDF2 stops the old password from verifying, yet **does not make already-issued session/refresh tokens vanish**. Revoke via session stores and/or `auth_version`, rotate retained tokens, handle transactions and races, synchronize caches/JWTs, and test rejection of old tokens directly at the API.
