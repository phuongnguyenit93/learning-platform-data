# Revoking Old Tokens After a Password Change

## 1. Why Is Changing the Password Not Enough to Protect the Account?

In the **Password Change** chapter, the lesson **"Revoking Old Tokens"** addresses a classic scenario: a user suspects password compromise, changes to a new password, yet the attacker **remains signed in on another device**. If the system updates only the `password_hash` column, previously authenticated sessions can stay valid until expiration.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is storing and verifying passwords safely against offline guessing, distinguishing password hashing from general-purpose encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, applying salts, tuning costs, upgrading hashes, and securing the login flow. Token revocation is the **session-protection step** following password verification; it does not replace password hashing, but it determines whether a password change terminates prior access.

**Key takeaway:** the password hash is checked at **login or re-verification**; a valid session cookie or bearer token normally lets subsequent requests proceed **without re-entering the password**. Consequently, updating the password hash does not automatically invalidate old sessions or tokens.

After this lesson, you will be able to:

- Distinguish session IDs, access tokens, refresh tokens, reset tokens, and "remember-me" tokens by revocability.
- Define policies for **keeping the current session** versus **signing out all devices** after a password change, reset, or suspected account takeover.
- Design a **credential/session version (auth epoch)** to invalidate old tokens when the password hash changes.
- Explain the limitations of **self-verifying JWT access tokens** and why short-lived JWTs still leave a window of risk.
- Handle race conditions, caches, distributed systems, and failures across separate data stores.
- Write pseudocode/SQL for rotating the password hash, incrementing the auth version, revoking refresh tokens, and issuing a new session.
- Build a checklist and test suite confirming that old tokens are **actually rejected at protected APIs**.

## 2. What Types of Tokens May Exist?

"Old token" is a broad phrase. Before designing revocation, inventory every credential capable of granting or sustaining access:

| Credential Type | Typical Use | Risk After Password Change | Typical Invalidation Mechanism |
|---|---|---|---|
| **Session ID / session cookie** | Points to a server-stored login session | Old session can keep calling APIs | Delete/mark session record revoked, increment session epoch, and check in middleware |
| **Stateful access token** | Bearer token looked up or introspected server-side | Live token can still access resources | Mark token revoked in issuance/introspection store |
| **Self-verifying JWT access token** | API validates signature and claims locally | Valid JWT remains accepted until `exp` without server state checks | Check auth epoch, `jti` denylist, introspection, or use short TTL with explicit residual window |
| **Refresh token** | Mints new access tokens without re-entering password | Can generate unlimited or many new access tokens if still valid | Revoke token family/grant, delete or block record; use rotation and reuse detection |
| **Remember-me / persistent login token** | Maintains long-lived login across sessions | Restores a session after password change | Revoke long-lived grants/tokens per account/device |
| **Password-reset token** | Proves authority to reset password for a short time | Old reset link could be reused | Single-use, expiration, revoke prior reset requests, and atomic token consumption |
| **Magic link / email login token** | Short-lived link-based login | Stored link could create a new session post-change | Cancel unused tokens per policy/risk, or bind to auth epoch |
| **Trusted-device / MFA remember token** | Remembers device or skips an extra check | Could sustain trust on a compromised device | Evaluate revoking on suspected compromise; separate policy from session |
| **API key / personal access token** | Automation, service integrations | Keeps accessing regardless of user password change | Dedicated revocation policy considering integration impact; avoid arbitrarily breaking out-of-scope systems |

**Do not lump all token types together.** For example, a third-party OAuth grant has a different lifecycle and ownership than a web session; a password change may require revoking it during severe incidents, but never assume "password change" automatically means "revoke all API keys." Policies must enumerate affected objects, including SSO/Identity Provider login sessions.

### 2.1. Server-Side Revocation Differs from Clearing Browser Cookies

Calling `deleteCookie("session")` only asks **one browser** to drop the cookie value. If an attacker copied the session ID, deleting the cookie on the victim's device **does not invalidate the attacker's copy of the token**.

True revocation requires a **server-side** enforcement point: the session/token record is marked invalid, or middleware rejects credentials carrying a stale version compared to account state.

Conversely, **server-side revocation alone** without clearing/rotating the current cookie can create confusing UX and miss flows expecting a new session. The two actions serve different goals and usually belong together.

### 2.2. Tokens Issued Across Multiple Layers

A system may have:

- Web application cookies.
- Refresh tokens at the auth service.
- Access JWTs verified directly by microservices.
- Sessions at an Identity Provider (IdP), such as SSO/OIDC.
- Offline sessions on mobile devices.
- Background job or third-party service tokens.

**Revoking in one DB table does not automatically revoke across every layer.** Diagram the token flow and identify the **acceptance decision point** at each API.

## 3. Threat Model: Does the Attacker Know the Password or Hold a Token?

### 3.1. Knows Only the Old Password

If the attacker only knows the old password and **is not logged in with no session**, replacing the hash properly and verifying with the new password KDF blocks the old password at login. This assumes the login flow genuinely uses the new credential and has no insecure fallback.

Store the new password using a **dedicated password KDF** such as Argon2id, scrypt, bcrypt, or PBKDF2 per policy, with a **fresh random salt** and tuned parameters. Never keep the old password in a shadow column, never store plaintext, and never use reversible encryption.

### 3.2. Attacker Already Holds a Session/Refresh Token

If the adversary logged in before the password changed, their session or refresh token may still be accepted. Changing the hash **is not enough**. Revoke issued authority and close the refresh-token path for minting new sessions.

### 3.3. Attacker Controls Email, Device, or Current Session

Even after old tokens are revoked, an adversary might:

- Use a compromised email account to request another password reset.
- Create a new session from a malware-infected device.
- Abuse recovery codes/MFA bypasses or unrevoked trusted-device tokens.
- Reuse valid API keys, OAuth grants, or SSO sessions.

**Token revocation only addresses credentials the system controls.** When account takeover is suspected, escalate protections: independent identity verification, auditing recovery methods, MFA/passkeys, session locks, security logs, and incident response.

## 4. Post-Change Policy: Which Sessions Survive?

No single policy fits every product; clearly distinguish **password change while logged in** from **password reset after losing access**.

| Scenario | Typical Policy to Consider | Reason |
|---|---|---|
| Authenticated user proactively changes password | Revoke **other sessions**; may keep current session after token rotation and re-verification | Minimizes friction while cutting off other devices |
| User clicks "Sign out all devices" | Revoke all sessions/refresh tokens; if staying active here, create a safe new session per policy | Clear, communicable behavior |
| Forgot-password reset | Usually default to revoking **all existing sessions**, refresh/remember tokens, and unused reset tokens | Reset may stem from a compromised device or password |
| Detected/suspected account takeover | Revoke all relevant access, handle SSO/grants, and force step-up | Attacker may hold the active token |
| Service account with API keys | Separate rotation/revocation plan by incident severity | Indiscriminate revocation can cause production outages |

When **keeping the current session**, do not leave the pre-change session ID untouched without evaluating session fixation/copy risk. You can **rotate the session ID**, create a new session tagged with the new auth epoch, and revoke the old session.

Never allow a password-change request originating from a **just-revoked session** to keep granting access simply because the request began before the change.

### 4.1. Step-Up Before Changing the Password

Password change is a **sensitive action**. An older login session may require:

1. Re-entering the **current password** via the standard verifier, or policy-accepted authentication proof.
2. Additional MFA/reauthentication for high risk, unfamiliar devices, or organizational policy.
3. CSRF protection on cookie-based endpoints, Origin checks, and session validation.
4. Rate limiting/throttling on current-password attempts and password-change requests.
5. Validating the new password against strength/denylist policies and minimizing logging.

Never treat possession of a **session token** as absolute proof of authorization to change the password without additional verification.

## 5. Safe Workflow: Verify Old -> Hash New -> Revoke Tokens

```mermaid
sequenceDiagram
    participant U as User
    participant API as Auth service
    participant DB as Credential DB
    participant KDF as Password library
    participant S as Session/Token store
    U->>API: Change password (old, new)
    API->>API: Validate session, CSRF, rate limit, step-up
    API->>DB: Read hash, credential version, auth epoch
    DB-->>API: Current credential snapshot
    API->>KDF: Verify old password with stored salt/cost
    KDF-->>API: Match
    API->>KDF: Hash new password, FRESH salt, current cost
    KDF-->>API: New password hash
    API->>DB: Transaction: compare version + update hash + increment epoch
    DB-->>API: Commit succeeded
    API->>S: Revoke sessions/refresh grants by epoch
    S-->>API: Confirmed or durable retry handled
    API->>API: Rotate/create new session if policy allows
    API-->>U: Report success and session status
```

The diagram depicts **logical sequence**, not a guarantee that DB updates and an external token store commit atomically in one SQL transaction. If the session store lives in Redis or an IdP, enforce an auth-version mechanism **checked on token use** plus propagation/retry across participating systems.

**Success condition:** the system should only claim "signed out of all devices" when token checks at protected services actually reject old tokens per SLA—or else explicitly disclose residual delay/limits.

### 5.1. Do Not Reuse the Old Salt When Hashing the New Password

When verifying the current password, use the **stored hash's salt and parameters**. When hashing the new password, generate a **fresh random salt** with a CSPRNG and use the approved work factor and algorithm.

Store the new password hash as a self-describing string or record containing algorithm, version, cost, salt, and digest. Never store just `SHA256(new_password)`, never re-hash the old digest, and never write plaintext.

### 5.2. Do Not Issue a New Session Before Revocation State Is Established

If the client receives "password changed successfully" while the DB changed the hash yet session revocation is still failing, old tokens remain usable for a window. The design must have a **clear safety boundary**, such as middleware checking the active auth epoch on every protected request.

If the system cannot guarantee immediate revocation, state the consistency model explicitly, handle errors/alerts properly, and avoid asserting "all old tokens are invalid" before that becomes true.

## 6. Approach 1: Server-Side Session Revocation

With stateful sessions, the cookie holds only a random session ID with sufficient entropy; session state resides in a server store.

Example logical schema:

```text
sessions (
    session_id_hash,
    user_id,
    auth_epoch_at_issue,
    created_at,
    expires_at,
    revoked_at,
    device_label
)
```

**Do not store raw session IDs** if you can look them up via a secure hash suitable for high-entropy tokens. In the illustrative schema, `session_id_hash` is a lookup key for a random token—**do not use a password KDF** to hash high-entropy random tokens unless architecture specifically requires it.

Revoking all sessions for an account can set `revoked_at`, delete session rows, or increment **auth epoch** so middleware rejects any session with an older `auth_epoch_at_issue`.

### 6.1. Delete or Mark Revoked?

- **Delete:** shrinks active rows; may require keeping audit events outside the session table for investigations.
- **Mark revoked:** convenient for auditing and access control, but requires a cleanup job and sensible retention window.
- **Auth epoch:** enables bulk rejection of old tokens without updating every row, provided **every request checks the active epoch**.

You can combine mechanisms: auth epoch acts as the immediate rejection gate in middleware, while a session revocation/cleanup job tidies records and backs the device-list UI.

### 6.2. How to Keep the Current Session?

A policy allowing the user to remain signed in after password change can:

1. Increment auth epoch to invalidate **all** old sessions.
2. Create a **new session ID** for the freshly reauthenticated session, stamped with the new auth epoch.
3. Return the new cookie with protective attributes and invalidate the old cookie.
4. Reject the old session ID from both the current device and any stolen copy.

Cookies should be set over TLS with `Secure`, `HttpOnly`, and an appropriate `SameSite`; enforce CSRF protection on state-changing operations, control domain/path, and prevent session fixation. `SameSite` is a supporting layer and **does not replace** application-appropriate CSRF defenses.

## 7. Approach 2: Auth Epoch / Credential Version

An easily verifiable model for bulk revocation stores a **monotonically increasing authentication version** per account:

```text
users (
    user_id,
    password_hash,
    credential_version,
    auth_epoch,
    ...
)
```

When minting a session/access token, embed `auth_epoch_at_issue = users.auth_epoch`. On every protected request, middleware must compare against the **current epoch**:

```text
valid_session =
    signature_or_session_id_is_valid
    AND token_not_expired
    AND account_is_active
    AND token.auth_epoch_at_issue == current_account.auth_epoch
    AND token_not_individually_revoked_if_applicable
```

On password change, increment `auth_epoch` in a transaction consistent with swapping `password_hash`. All previously issued tokens carrying a lower epoch are rejected.

### 7.1. Use Monotonic Integers Instead of Timestamp Comparisons

Some designs store `password_changed_at` and reject tokens with `iat < password_changed_at`. This can work if carefully engineered, yet easily trips over:

- Coarse timestamp resolution (two events in the same second).
- Clock skew between nodes or between signer and consumer.
- Timestamp rounding rules in JWTs or databases.
- Concurrent states when two password changes happen closely together.

A **monotonically increasing integer auth epoch** is usually cleaner to check for bulk invalidation. If using timestamps, account for resolution and clock skew rather than doing a naive comparison and claiming instant revocation.

### 7.2. Where Must Auth Epoch Be Read?

This constraint determines actual revocation effectiveness:

- If every API reads the active epoch from an authoritative store or introspection endpoint, old tokens are rejected once the change commits, within the system's consistency bounds.
- If the epoch is **cached for 5 minutes**, a node can keep accepting old tokens **until the cache refreshes**, unless reliable invalidation exists.
- If a microservice verifies only the JWT signature and **never checks the epoch**, incrementing the epoch in the Auth service has **zero effect** on that microservice.

Define a **revocation latency commitment** and design lookup/invalidation to match. Never label an architecture "immediate revocation" if uncontrolled stale caches remain.

### 7.3. Difference Between Credential Version and Auth Epoch

The two counters can be separated:

- `credential_version`: changes on password-hash updates, password changes, or rehashes; used for **compare-and-swap**.
- `auth_epoch`: increments when **invalidating prior sessions/tokens**, such as password changes, resets, security incidents, or logout-all.

**Do not automatically increment auth epoch for every technical rehash.** If you simply upgrade Argon2id cost after a valid login, the product may prefer keeping valid sessions alive instead of forcing all devices to sign in again. Separating the two versions expresses policy cleanly.

Conversely, when a **user genuinely changes their password**, increment both in the same transaction so the new credential never coexists with privileged old sessions.

## 8. Approach 3: Refresh Tokens and Token Families

### 8.1. Why Must Refresh Tokens Be Revoked?

In many mobile/web apps, access tokens are short-lived while refresh tokens live longer to mint new access tokens without re-entering the password.

If you block access tokens at one API yet **the old refresh token can still mint new access tokens**, an attacker regains access once the old token expires. This is a common failure when implementing "sign out of all devices."

After a password change under revocation policy, affected refresh tokens/grants must be invalidated, and the **refresh endpoint** must also verify auth epoch, revocation status, expiration, and rotation state.

### 8.2. Refresh Token Rotation

**Rotation** means each valid use of a refresh token issues a new refresh token and retires the previous one. If an already-replaced refresh token is presented again, it may indicate token theft.

Depending on design, **reuse detection** can revoke the entire token family or grant and force re-login. However, handle races when two tabs/apps send refresh requests nearly simultaneously; not every reuse proves an attacker. Test policies against retries, network failures, and multi-worker apps.

### 8.3. Revoking at Password Change Time

Example:

```text
refresh_token_families (
    family_id,
    user_id,
    session_id,
    auth_epoch_at_issue,
    revoked_at,
    current_token_hash,
    expires_at
)
```

When the password changes, incrementing auth epoch renders all old families unusable while marking them revoked for auditing and cleanup.

**Avoid storing raw refresh tokens.** Tokens must have sufficient entropy, controlled storage and lookup, and stay out of logs or query strings. For random bearer tokens, storing the token hash instead of the raw value is typically appropriate.

## 9. Approach 4: Self-Verifying Access JWTs and Revocation Limits

### 9.1. Why Can a Properly Signed JWT Remain Valid After a Password Change?

A JWT access token typically contains `sub`, `iat`, `exp`, plus audience, issuer, and permission claims signed by the Authorization Server. A resource server can verify the signature and expiration **entirely locally**.

If verification checks only:

```text
signature_valid
AND exp_not_reached
AND issuer_and_audience_valid
```

then the resource server **does not know** the account just changed its password. The old JWT stays usable until `exp` unless state checks are added.

Incrementing `auth_epoch` in the DB **does not alter an old JWT's signature**. Likewise, revoking a refresh token cannot retroactively "delete" an already-issued access JWT.

### 9.2. Technical Options

| Solution | Ability to Reject Old Access Tokens | Trade-offs |
|---|---|---|
| **Epoch check on every request** | Rejects once new epoch is observed | Adds DB/cache/introspection lookups; depends on consistency |
| **Denylist by JWT `jti`** | Rejects specific tokens when resource server checks denylist | Must store/propagate `jti`, TTLs, and ensure all APIs check |
| **Introspection / token gateway** | Centralized token status decision | Network overhead, availability dependency, and caching |
| **Short-lived access token + refresh revocation** | Bounds how long old tokens work; **does not immediately invalidate** issued access tokens | Residual risk window until `exp` without state checks |
| **Rotate signing key** | Invalidates many JWTs under the retired key | Broad blast radius; unsuitable for revoking a single account |

If the requirement is **immediate revocation of all old access**, you cannot rely solely on long-lived self-verifying JWTs without state checks. Add a stateful mechanism honored by every resource server.

### 9.3. Basic Claims and Checks Remain Mandatory

Even with auth epoch, resource servers must still validate **allowed signing algorithms, valid signature, issuer, audience, expiration, subject, scopes/permissions, and required claims**. Never trust an `epoch` read from an unverified JWT.

With a `jti` denylist, retain entries until tokens definitely expire (plus needed clock skew) before pruning; with epoch checks, handle locked/deleted accounts and invalid versions cleanly.

**Never log raw JWTs**, even for debugging; copied bearer tokens grant access.

## 10. Password-Reset Tokens and One-Time Codes

A forgot-password flow typically issues a **reset token** via a separate controlled channel with a short TTL. Though not a login session, it holds authority to change the secret and must be revoked promptly.

### 10.1. Single-Use and Atomic Consumption

When a valid reset token is used:

1. Check scope, expiration, unused status, and security constraints.
2. Confirm the user per the designed recovery workflow.
3. Use a password KDF to create a new hash with a fresh salt.
4. **Mark the reset token used in the same consistent transaction as the credential change** if possible.
5. Revoke related reset tokens, recovery links, or login authorizations per policy.
6. Increment auth epoch, revoke old sessions/refresh tokens, and send a security alert.

If two requests submit the same reset token concurrently, at most **one request** may succeed; use transactions, conditional updates/unique constraints, or equivalent mechanisms rather than reading `used=false` and updating later.

### 10.2. Preventing Old Reset Tokens from Re-Use After Password Change

A useful technique binds reset tokens to `reset_generation` or `auth_epoch`. When a password change or reset succeeds, incrementing the generation invalidates older tokens.

If the user requested multiple reset tokens in parallel, explicitly decide whether **all old tokens** or only the redeemed token are invalidated. Policies should minimize attack surface and prevent stale links from changing the password again.

Store recovery tokens as controlled hashes with expiration/single-use and rate limiting; unlike passwords, high-entropy random tokens do not need PBKDF2 if stored via an appropriate token-hashing scheme.

## 11. Illustrative SQL: Changing Password and Incrementing Auth Epoch

Suppose password hashes and auth epoch live in the same transactional **credential database**. This can be modeled as:

```sql
-- ILLUSTRATIVE LOGICAL SCHEMA, NOT FOR DIRECT PRODUCTION EXECUTION.
CREATE TABLE account_credentials (
    user_id            BIGINT PRIMARY KEY,
    password_hash      TEXT NOT NULL,
    credential_version BIGINT NOT NULL,
    auth_epoch         BIGINT NOT NULL,
    updated_at         TIMESTAMP NOT NULL
);

CREATE TABLE refresh_token_families (
    family_id           BIGINT PRIMARY KEY,
    user_id             BIGINT NOT NULL,
    auth_epoch_at_issue BIGINT NOT NULL,
    revoked_at          TIMESTAMP NULL,
    expires_at          TIMESTAMP NOT NULL
);
```

A conceptual transaction for **changing password after identity verification**, using version checks against concurrency:

```sql
BEGIN;

-- New password hash was already computed with password KDF + fresh salt.
-- Accept only if credential did not change since read/verify.
UPDATE account_credentials
SET password_hash = :new_hash,
    credential_version = credential_version + 1,
    auth_epoch = auth_epoch + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND credential_version = :expected_version;

-- MUST verify updated row count = 1;
-- if 0: ROLLBACK and require re-verification against new state.

-- Depending on schema, mark old refresh grants revoked.
UPDATE refresh_token_families
SET revoked_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND revoked_at IS NULL;

COMMIT;
```

**Important:** the SQL illustrates transaction logic, yet **the application must check row count between statements**; never commit when the credential update fails. Additionally, this example omits full locking/concurrency details, external session stores, and user notifications.

### 11.1. Why Conditional Updates?

Two password-change operations can overlap:

- Request A verifies old password and computes new hash A.
- Request B also verifies before A commits, computing new hash B.
- Without checking `credential_version`, the later write overwrites the earlier one, producing unpredictable state.

With `WHERE credential_version = :expected_version`, only one operation based on that version can succeed; the other hits a **conflict** and must reauthenticate per policy. Incrementing the epoch must be tightly coupled to the successful credential swap.

Never hold a long DB transaction open while an expensive Argon2id/scrypt run executes. Normally read snapshot/version, verify/hash outside any long transaction, and apply the conditional update inside a short transaction.

### 11.2. Technical Rehash vs. User Password Change

When the system upgrades hash cost **without the user changing their password**, you can increment only `credential_version` to guard the conditional update, **without incrementing `auth_epoch`** if policy does not want to sign out other sessions.

Conversely, user-initiated password changes or resets after suspected compromise typically require incrementing the epoch and revoking prior access per published policy.

## 12. Pseudocode: Password Change Without Minting Stale Sessions

This is design pseudocode, not a production-ready endpoint to copy verbatim:

```text
change_password(session, current_password, new_password):
    assert request_over_TLS()
    assert csrf_protection_if_cookie_based()
    assert anti_abuse_and_rate_limits_pass()

    principal = authenticate_current_session(session)
    require_recent_reauthentication_or_step_up(principal)

    snapshot = credential_store.read_current(principal.user_id)

    if not password_verifier.verify(current_password, snapshot.password_hash):
        record_failed_reauthentication()
        return generic_failure()

    validate_new_password_policy(new_password)
    new_hash = approved_password_hasher.hash(new_password)
    # Dedicated algorithm + FRESH salt + current cost.

    result = credential_store.atomic_change_if_version_matches(
        user_id=principal.user_id,
        expected_version=snapshot.credential_version,
        new_password_hash=new_hash,
        increment_credential_version=True,
        increment_auth_epoch=True,
        revoke_refresh_families=True,
        record_durable_revocation_event=True
    )

    if result == CONFLICT:
        return require_reauthentication_again()
    if result != COMMITTED:
        return controlled_failure_without_claiming_revocation()

    # Every protected API must check the new epoch or equivalent.
    propagate_revocation_event_with_retry()

    if policy.keep_this_device_authenticated:
        new_session = create_new_session(
            user_id=principal.user_id,
            auth_epoch=result.new_auth_epoch
        )
        revoke_old_session_id(session)
        set_secure_new_cookie(new_session)
    else:
        revoke_current_session(session)
        clear_session_cookie()

    notify_user_of_password_change_without_secrets()
    return success_with_truthful_revocation_status()
```

Mandatory behaviors to complete in a real implementation:

- KDF verify/hash must have CPU/RAM limits, concurrency caps, and timeouts/backpressure.
- Every token consumption path must respect the committed `auth_epoch`; otherwise calling "revoke refresh family" is not enough.
- If the token store is an independent system, use an **outbox and durable retry mechanism** or per-request state checks; do not treat `propagate_revocation_event_with_retry()` as a magic distributed transaction.
- If an attacker hijacked the **session performing the password change**, enforce proper step-up and policy-based full revocation so they cannot mint a fresh session for themselves.
- Security notices must state only what is guaranteed: if old access JWTs have a validity window until `exp`, align the user message with the technical model.

## 13. Distributed Systems: Why Is "Immediate" Revocation Hard?

A multi-service system might store:

- Password hashes/epochs in PostgreSQL.
- Sessions in Redis.
- Refresh grants in an Authorization Server.
- JWTs on devices and at the API Gateway.
- Epoch caches across multiple microservices.

On password change, **you cannot assume** a single SQL transaction automatically reaches all other components.

### 13.1. State-Check Pattern as the Control Boundary

One approach treats the **epoch in the authoritative store** as the decision point. Every access/refresh checks the epoch before acceptance via DB, reliably invalidated cache, or introspection.

**Trade-off:** adds lookup latency and availability coupling to that store. Define failure behavior if the epoch store is unreachable; when strict revocation is required, allowing stale caches indefinitely can break the security promise.

### 13.2. Transactional Outbox

When emitting `CredentialChanged` / `RevokeSessions` events to other components, write an **outbox record in the same transaction** that updates the password hash and epoch. A reliable worker publishes events to the message bus and retries on failure.

```mermaid
flowchart TD
    A["Verified password change"]
    B["DB transaction: new hash + new epoch + outbox"]
    C{"Commit succeeded?"}
    D["Do not report completion; handle error"]
    E["New epoch is authoritative state"]
    F["Outbox worker publishes event"]
    G["Session/refresh stores revoke idempotently"]
    H["APIs check epoch or updated state"]
    A --> B --> C
    C -- "No" --> D
    C -- "Yes" --> E --> F --> G
    E --> H
    G --> H
```

An outbox ensures **revocation intent is not lost when publishing fails**. However, post-commit events can arrive late; **an outbox alone does not guarantee old tokens are rejected immediately** by a resource server reading a stale cache.

Design for idempotency: reprocessing the same event must not keep incrementing the epoch or re-open grants. Events should carry only minimal needed version and identity data, never passwords or hashes.

### 13.3. Races Between Login, Refresh, and Password Change

Suppose:

1. A refresh request reads auth epoch = 8.
2. A password change increments epoch to 9 and commits.
3. The refresh request mints a token stamped with epoch 8.

If resource servers check the active epoch, the epoch-8 token is rejected as soon as 9 is seen. If resource servers only check signatures, the newly minted token **may still work**.

Coordinate refresh issuance with credential changes—for instance, re-checking epoch right before committing the grant/token in an appropriate transaction, or ensuring **stale-epoch tokens are rejected at point of use**. Never read epoch once at request start and treat state as immutable.

### 13.4. In-Flight Requests After Password Change

An API request authenticated **before** the epoch incremented may be executing a long operation. Token revocation usually blocks **new authentication checks**; it does not automatically abort started work or roll back completed transactions.

For especially sensitive actions like money transfers, email changes, MFA edits, or adding API keys, consider **re-checking session/epoch state right before irreversible actions** alongside proper transaction/authorization controls.

Never claim "all running requests cancel immediately" if the system cannot enforce that.

## 14. User Experience and Security Notifications

### 14.1. Clearly Communicate Revocation Scope

Users need to know whether the system:

- Signed out all other devices.
- Kept the current session using a **new** session.
- Left certain apps/integrations unaffected.
- Requires re-login on mobile/desktop.
- Provides alerts or next steps if compromise is suspected.

Never present a "complete success" notice if old access tokens are not yet guaranteed to be rejected. Where a JWT TTL window exists, communicate the security guarantee accurately and prioritize tightening it if rapid revocation is required.

### 14.2. Notify Through an Independent Channel

After a password change, send a security notice to a managed channel **containing no passwords, reset tokens, or session IDs**. If the user **did not make** the change, include incident remediation steps and official support channels.

Never accidentally expose personal data through unverified addresses in notifications. Never send new credentials automatically in email or SMS.

### 14.3. Preserve Account Recoverability

Revoking all sessions without a safe re-login/recovery path can lock users out during network outages or MFA loss. In your design, include:

- A reliable, well-authenticated re-login/recovery flow.
- Support procedures for users who lost a device or MFA access.
- Rate limits and anti-account-takeover controls in support flows.
- Incident playbooks when token stores, email, or the IdP fall out of sync.

**Never weaken identity verification merely to lower post-revocation error rates.**

## 15. Testing: What Counts as Successful Revocation?

Do not test only whether the DB has `revoked_at`; test **real authentication behavior** at token-consuming endpoints.

| Test Scenario with Synthetic Account / Credentials | Expected Result |
|---|---|
| Valid password change from device A | New hash created with fresh salt; auth epoch increments per policy |
| Re-login with old password | Rejected after commit; no fallback |
| Login with new password | Succeeds if account/MFA/policy valid |
| Use old session ID from device B | Rejected by middleware per policy |
| Use A's own old session ID | Rejected after rotation, if system created a new session |
| Use old refresh token | Cannot mint a new access token |
| Use old access JWT | Rejected if immediate state-check required; if TTL-only, verify exact residual validity window |
| Re-submit already-used reset token | Rejected; token is single-use |
| Two concurrent reset requests with same token | At most one request succeeds |
| Two password-change requests on same version | At most one update succeeds; other receives conflict |
| Refresh token racing with password change | Old grant cannot sustain access past committed revocation point |
| Redis/session service unavailable | Must not fail open to old-epoch tokens |
| One API pod caches stale epoch | Verify propagation bound; never claim immediate if stale cache persists |
| Account disabled after password change | Active tokens cannot bypass account status |
| User chooses to keep session A | A gets a new session ID; old session A and device B are invalid |
| User chooses logout all | Old session A is not retained; next login requires authentication |
| Automated KDF rehash without password change | Does not unintentionally increment auth epoch and trigger mass logout |
| Password change with IdP-issued sessions | Confirm IdP/SSO policy and which portions the app can revoke |

### 15.1. Testing Consistency Under Failure

Actively inject faults **in authorized test environments**:

1. KDF hash failure after verifying the old password.
2. DB transaction failure before commit.
3. DB commits successfully, but Redis/session-store misses the event.
4. Outbox message delivered twice or out of order.
5. Client connection drops after commit before receiving the response.
6. Password-change retry when the client does not know if the first attempt succeeded.
7. Password change overlapping an active login or refresh request.

In every case, the system must maintain an **authoritative source of truth**, never mint sessions from stale info outside policy, and never accidentally restore revoked tokens' access.

### 15.2. Essential Metrics and Audit Events

- `password_change_success`, `password_change_conflict`, policy/reauth failures.
- `session_revocation_count` and number of revoked sessions.
- `refresh_revocation_count`, refresh-token reuse detections.
- `stale_epoch_rejection` and count of rejected stale token requests.
- `revocation_event_lag`, outbox backlog, and retry counts.
- Latency of password KDF, login, and refresh; CPU/RAM usage; KDF queue depth.
- Count of reauthentication and account-recovery incidents.

Audit events must record the actor (by internal identity), timestamp, authentication method, revocation scope, and outcome **without containing passwords, raw tokens, password hashes, or OTPs**. Enforce read permissions and retention on audit logs.

## 16. Practice Scenario: Password Changed, Yet Old JWT Still Enters APIs

An application uses:

- Argon2id to hash passwords.
- Access JWTs with a **30-minute** lifetime.
- Refresh tokens with a **30-day** lifetime stored in the DB.
- Resource servers verifying JWT signatures locally without querying the DB or checking `auth_epoch`.
- Password-change code that updates only `password_hash`.

A user loses their phone, suspects someone copied the access JWT and refresh token, and changes their password on a laptop.

### 16.1. Analysis

**First**, the old password can no longer pass login if the hash changed and the verifier is sound.

**Second**, the copied access JWT **can still be accepted by resource servers until `exp`**, since neither its signature nor expiration changed. If the refresh token was not revoked, the adversary can even mint new access tokens for weeks.

**Third**, changing the salt or raising Argon2id cost **does not affect** already-issued sessions/JWTs. Password hashing and session management are separate layers.

### 16.2. Recommended Fix

1. Add an **auth epoch** to account data and bind it to tokens/sessions.
2. On password change with verification/step-up, atomically update the new hash and increment the epoch.
3. Revoke old refresh token families/grants and check the epoch at the **refresh endpoint**.
4. At resource servers, add state checks/denylist/introspection matching revocation requirements; do not verify signatures alone.
5. Treat short access TTLs as a **window-reduction measure**, not immediate revocation.
6. If keeping the laptop session, rotate the session/token to the new epoch; never reuse the old value.
7. Ensure all APIs and microservices enforce consistent checks; test old tokens from device B.
8. Monitor propagation, cache lag, and distributed errors; add an outbox if revoking external stores.

**Lesson:** claiming "Password changed and signed out of all devices" is trustworthy only if every token verification point **actually rejects** old tokens within the promised timeframe.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| "Changing password hash automatically logs out all sessions" | Old sessions/access tokens keep working | Revocation state/epoch and middleware checks |
| Clearing cookie only on the current device | Copied cookies on other devices remain valid | Server-side token revocation |
| Revoking access tokens without refresh tokens | Refresh token can mint new tokens | Revoke family/grant and check state on refresh |
| Revoking refresh only, ignoring long-lived access JWTs | Old JWT stays usable until `exp` | State-check, denylist/introspection, or explicit TTL acceptance |
| Incrementing auth epoch without APIs checking it | DB update has no effect on bearer JWTs | Enforce epoch checks at every resource server |
| Caching epoch indefinitely | Old tokens accepted longer than promised | Cache invalidation and bounded TTLs |
| Combining password change and cost rehash under logout policy | Silent rehash logs out all devices unexpectedly | Separate `credential_version` and `auth_epoch` |
| Using low-resolution timestamps for revocation | Races and bugs when `iat` is in the same second | Monotonic auth epoch or proper time design |
| Minting new tokens before transaction commits | Tokens mismatch authoritative state, messy rollbacks | Tie issuance to commit and version |
| Relying solely on an outbox yet promising immediate revocation | Event sits in queue while API accepts token | State-check at resource boundaries |
| Signing out all sessions with no recovery path | Hard recovery when MFA/device is lost | Safe recovery workflow |
| Not testing logout across multiple services | One microservice ignores epoch | End-to-end tests across every boundary |
| Logging raw refresh/access tokens for debug | Copied tokens can be abused | Log safe IDs/metadata, apply redaction |
| Ignoring old reset tokens | Old link can change password again | One-time reset and generation invalidation |
| Ignoring in-flight requests | Sensitive action finishes post-revocation | Re-check authorization before commit when needed |

## 18. Implementation Checklist and Self-Check Questions

**Checklist:**

- [ ] Map every credential type: session, access, refresh, remember-me, reset, magic link, API key/grant.
- [ ] Define policies for proactive password change, reset, logout-all, and account takeover.
- [ ] Treat password change as a sensitive action with reauthentication/step-up, CSRF protection, and rate limiting.
- [ ] Store the new password with an approved password KDF, **fresh salt**, and policy cost.
- [ ] Update hash and increment auth epoch consistently in a transaction with conditional version checks.
- [ ] Server-side sessions are revoked or rejected by epoch; old session IDs are never reused.
- [ ] Old refresh token families/grants are revoked; rotation/reuse detection operates per policy.
- [ ] Old JWT access tokens do not pass verification when immediate revocation is required; every resource server runs state-check/denylist or equivalent.
- [ ] Reset tokens are single-use and old links are invalidated per policy.
- [ ] Caching and event propagation lag are bounded; outbox has retry/idempotency where needed.
- [ ] DB/Redis/IdP outages do not fail open to accepting revoked tokens.
- [ ] In-flight requests and login/refresh/password-change races are tested.
- [ ] When policy keeps the current session, issue a **new token**; never keep the old session ID.
- [ ] Send security change notifications and provide safe recovery without leaking passwords/tokens.
- [ ] Audit/metrics track rejected tokens, revocation lag, conflicts, and system errors.
- [ ] Never log plaintext passwords, full hashes, bearer tokens, OTPs, or reset tokens.
- [ ] Integration tests cover multiple devices, multiple APIs, and distributed environments.

**Self-check questions:**

1. Why does changing the password hash in the DB not automatically invalidate an old session cookie?
2. How does clearing cookies in a browser differ from revoking a session on the server?
3. When should the current session be kept, and why rotate the session ID after a password change?
4. How does `auth_epoch` invalidate old tokens? What must every API do for it to take effect?
5. Why does revoking a refresh token not mean an active access JWT is immediately void?
6. If a JWT is accepted solely on signature and `exp`, what immediate effect does changing the password at the Auth service have on that JWT?
7. What risk does a 5-minute epoch cache create when the system promises "logout all immediately"?
8. What is the difference between `credential_version` for rehash CAS and `auth_epoch` for logout?
9. Why can a monotonically increasing integer be safer than comparing a second-resolution `password_changed_at` timestamp?
10. What does a transactional outbox guarantee, and what does it **not** guarantee?
11. If a refresh request starts before a password change and issues a token post-commit, how must that race be handled?
12. Why must reset tokens be consumed atomically, and why may old reset links need revocation?
13. In a suspected account takeover, what grants/tokens beyond web sessions must be reviewed?
14. Why might an in-progress sensitive operation need to re-check epoch right before committing?
15. When must users be informed that an access token may stay valid within a TTL window instead of claiming instant revocation?
16. Why does raising Argon2id cost on the same password not replace token revocation or changing a compromised password?

**Remember:** secure password change has **two independent yet connected goals**: (1) the old password no longer passes password verification, achieved by creating a new hash with proper salt and cost; and (2) **previously granted access** is no longer accepted per policy, achieved by revoking session/refresh/reset tokens and checking access token state. Neither a single `password_hash` update statement nor clearing one browser cookie can substitute for all of this work.
