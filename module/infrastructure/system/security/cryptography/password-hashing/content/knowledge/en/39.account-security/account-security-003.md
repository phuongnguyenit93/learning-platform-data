# Session invalidation

**Session invalidation** is the process of making an active login session or credential token **no longer accepted** before its natural expiration. In password-authenticated systems, this is required after events such as changing or resetting a password, suspected account compromise, revoking MFA/passkeys, locking an account, or changing privileges. The goal is to ensure someone holding an old session/token cannot continue accessing the system merely because they still possess a cookie, access token, or cryptographically valid refresh token.

This article belongs to the **Account security** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module focuses on storing and verifying passwords securely against offline guessing, distinguishing one-way password hashing from general-purpose encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, using unique salts, tuning costs, upgrading hashes, and protecting login flows. Password KDFs protect **stored credentials**; session invalidation protects **already-issued access**. Both layers are closely related but address different stages of the account lifecycle.

> **Principle:** changing a password hash does not automatically make all old sessions disappear. Applications need an explicit revocation mechanism — server-side session state, credential/session epochs, refresh-token family revocation, denylists, or appropriate token lifetimes — and every node must check revocation state with corresponding consistency. Never issue a session from a password verification that has become stale due to a concurrent reset or disablement.

## 1. Password hashing and session invalidation protect two different things

When a user registers or changes a password, the server uses a password KDF to produce a password hash:

```text
User password
      |
      v
Argon2id / bcrypt / scrypt / PBKDF2
      + unique random salt
      + cost parameters
      |
      v
Password hash stored in credential database
```

Upon successful login, the system typically issues a **session cookie**, **opaque session ID**, **access token**, or **refresh token**. These values represent authenticated authority and remain usable after the login request ends.

```mermaid
flowchart TD
    A["Enter password"] --> B["Verify KDF against password record"]
    B -->|Mismatch/error| C["Deny authentication"]
    B -->|Match| D["Check account, MFA, and credential version"]
    D --> E["Create session / token"]
    E --> F["Subsequent request uses session"]
    G["Password reset / account compromise"] --> H["Increment credential epoch / revoke sessions"]
    H --> I["Session validation checks new state"]
    I -->|Stale or revoked| J["Reject and require re-authentication"]
    I -->|Still valid| K["Allow per scope/assurance"]
```

**A password hash is not a session token.** Updating `password_hash` in the database cannot by itself revoke a signed self-contained JWT, nor does it delete a cookie sitting in a browser. Likewise, deleting a session in Redis does not alter the password hash. The two lifecycles must be linked via events and revocation state.

| Component | Purpose | Examples |
| --- | --- | --- |
| Password KDF | Make offline password guessing expensive | Argon2id, bcrypt, scrypt, PBKDF2 |
| Password record | Store verifier and metadata | Scheme, salt, cost, tag, text profile |
| Session | Maintain logged-in state | Opaque session ID, server-side session |
| Access token | Carry short-lived access authority | JWT or opaque token |
| Refresh token | Request new access tokens | Rotating refresh token |
| Credential version/epoch | Detect credential changes | `credential_version=18` |
| Revocation state | Reject revoked sessions/tokens | Revoked session row, denylist, session family state |

## 2. When should sessions be invalidated?

Not every database update requires logging out all devices. Define the **security event**, blast radius, and revocation guarantee.

| Event | Commonly considered revocation scope | Rationale |
| --- | --- | --- |
| User actively changes password and re-authenticates | Other sessions; current session may stay per policy | Old credential may have been shared or leaked |
| Password reset via email/recovery | Usually revoke all old sessions | The person resetting may be handling a hijacked account |
| Password leak / credential stuffing detected | All sessions, refresh tokens; may force password reset | Attackers may already hold active sessions |
| Account disabled/suspended | All sessions and access-granting tokens | Account state no longer permits access |
| MFA/passkey or recovery factor revoked | Sessions whose assurance depended on that factor; often evaluate all sessions | Removing a factor may lower assurance level |
| Recovery email/phone changed | Sensitive sessions and pending challenges per policy | Account recovery channel changed |
| Role/admin privilege changed | Sessions with stale scopes/claims | Tokens may retain revoked elevated privileges |
| Logout on one device | Corresponding session/family | User wants to close a specific session |
| Logout everywhere | All sessions belonging to the account | Revoke all login state |
| Rehash same password to new cost | Usually **no need** to revoke all sessions | Verifier storage changed, password secret did not |

**Rehashing does not mean password change.** If a user logs in correctly and the application upgrades legacy bcrypt to Argon2id with a fresh salt, the actual password remains identical. Incrementing `password_record_version` for CAS does not need to increment `credential_version` used for session revocation.

### Policy must be explicitly stated

The application should decide and clearly document:

- Does changing a password log out other devices?
- Does password reset revoke the current session as well?
- Does logging out one device revoke that device's refresh-token family?
- Does logout everywhere invalidate issued JWTs immediately or upon expiry?
- Do admin sessions or MFA-verified sessions follow different rules?

There is no single answer for every product. What matters is that behavior is **consistent, testable, and does not silently weaken in distributed setups**.

## 3. Session types and revocation limits

### Opaque server-side session

The client holds an unguessable random ID. The server stores the session record in a database or session store:

```text
Cookie: __Host-session=<random-session-secret>

Server-side store:
  session_id_hash
  account_id
  credential_version
  created_at / expires_at
  revoked_at
  auth_level / MFA state
  device metadata
```

When a request arrives, the server looks up session state. Logout/revoke marks the record revoked or deletes it. This makes **centralized revocation** straightforward to express, but requires protecting the session store, handling caches, and ensuring requests cannot keep using revoked sessions.

### Self-contained JWT access token

A JWT typically carries claims like `sub`, `exp`, `iat`, `jti`, `scope`, `credential_version` and is signed. APIs can verify signature and expiry without querying a DB. This reduces lookups but makes **immediate revocation hard** if the token does not reference server-side state.

### Refresh token

Refresh tokens live longer than access tokens and can mint new tokens. If a refresh token is stolen, an attacker can retain access after short-lived access tokens expire. Thus **rotation**, reuse detection, and revoking the entire token family on compromise indicators are necessary.

| Credential type | Request verification | Revocation method |
| --- | --- | --- |
| Opaque session ID | Look up session store | Revoke/delete session record |
| Stateless JWT access token | Check signature, issuer, audience, expiry | Hard to revoke immediately; wait for expiry or add denylist/version check |
| JWT with `jti` denylist | Check signature and `jti` status | Add `jti` to denylist until token expires |
| JWT with credential epoch | Compare claim against current epoch | Increment epoch and check per request or on sensitive operations |
| Rotating refresh token | Check token hash and family state | Revoke token/family, increment refresh/session epoch |

**A JWT signature proves the token was issued by the issuer and has not been tampered with; it does not prove the token has not been revoked.** That is why even stateless token designs need explicit revocation decisions.

## 4. Credential version and session epoch

A common approach for bulk session revocation is storing account-level version counters:

- `credential_version`: incremented when a password or critical authentication factor changes;
- `session_epoch`: incremented to invalidate all sessions from earlier epochs;
- `password_record_version`: incremented when the password hash record changes, including same-password rehashes;
- `refresh_family_version`: manages refresh token lifecycles per device or token family.

These names are a reference model; some fields can be merged if semantics are clearly defined. **Do not merge everything into a single counter without distinguishing intent**, because a technical rehash could accidentally log out all users or a password reset might fail to revoke sessions as intended.

### Example

```text
Account:
  credential_version = 12
  session_epoch = 7

Session A:
  credential_version = 12
  session_epoch = 7

Session B:
  credential_version = 12
  session_epoch = 7

Password reset:
  credential_version = 13
  session_epoch = 8

Session A/B still carry 12/7 -> rejected per policy.
New session after full authentication carries 13/8.
```

A token or session is valid only if its embedded versions still match the **current state** and the account remains permitted access.

### Do not use timestamps alone in place of versions

`password_changed_at` can help with audits or policy, but timestamp comparisons suffer from clock skew, precision issues, transaction ordering, and multi-node differences. A monotonically increasing counter within a transaction is generally clearer for determining whether a session was issued before or after a credential change. If using epochs/timestamps, define time sources and consistency.

## 5. Session store design

A session table can store:

| Field | Purpose |
| --- | --- |
| `session_id_hash` | Digest/HMAC of session secret for lookup without storing raw tokens |
| `account_id` | Session owner |
| `credential_version` | Credential version at issuance |
| `session_epoch` | Session epoch at issuance |
| `created_at`, `expires_at` | Lifecycle bounds |
| `revoked_at`, `revocation_reason` | Revocation status |
| `auth_level` | Password-only, MFA, phishing-resistant MFA… |
| `mfa_factor_version` | Link to authentication factor state |
| `device_label` | User-managed or sanitized display label |
| `last_seen_at` | Device management / idle timeout |
| `token_family_id` | Link to refresh-token family if using rotation |

### Do not store raw session secrets unnecessarily

Opaque session IDs should be generated with a CSPRNG with sufficient entropy, sent in a secure cookie, and **stored as a lookup hash/HMAC** in the server-side store when design allows. If the session database is exposed, an attacker should not immediately obtain raw replayable bearer tokens.

A session secret is a bearer credential: anyone holding it can use the session within its privileges. Never write it to logs, analytics, crash reports, URLs, or referrers. For web cookies, consider `Secure`, `HttpOnly`, `SameSite`, the `__Host-` prefix, avoiding overly broad `Domain` attributes, and CSRF protections fitting the application model.

### Illustrative SQL

```sql
-- PSEUDOCODE PostgreSQL-style DDL; adapt to real schema/DB.
CREATE TABLE account_security_state (
    account_id          BIGINT PRIMARY KEY,
    credential_version  BIGINT NOT NULL DEFAULT 1,
    session_epoch       BIGINT NOT NULL DEFAULT 1,
    disabled_at         TIMESTAMPTZ NULL,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE auth_sessions (
    session_id_hash      BYTEA PRIMARY KEY,
    account_id           BIGINT NOT NULL,
    credential_version   BIGINT NOT NULL,
    session_epoch        BIGINT NOT NULL,
    auth_level           TEXT NOT NULL,
    token_family_id      UUID NULL,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at           TIMESTAMPTZ NOT NULL,
    revoked_at           TIMESTAMPTZ NULL,
    revocation_reason    TEXT NULL
);

CREATE INDEX auth_sessions_account_active
ON auth_sessions(account_id, expires_at)
WHERE revoked_at IS NULL;
```

This illustrative schema omits foreign keys, partitioning, retention, tenant boundaries, RLS, or specific session ID hash/HMAC schemes. In production, add indexes matching session validation and bulk revocation queries, and purge expired sessions via bounded jobs.

## 6. Revoking all sessions after password reset

A successful password reset is usually a high-impact security event. A transaction can:

1. Consume the one-time reset token;
2. Write the new password hash per current KDF policy;
3. Increment `password_record_version`;
4. Increment `credential_version` and/or `session_epoch`;
5. Revoke refresh-token families or mark old sessions invalid;
6. Record an audit event;
7. Commit before reporting reset success.

### Illustrative transaction

```sql
-- PSEUDOCODE SQL. Password KDF runs in the auth service before the transaction;
-- never send plaintext passwords to the database.
BEGIN;

UPDATE password_reset_tokens
SET consumed_at = now()
WHERE token_id = :token_id
  AND account_id = :account_id
  AND consumed_at IS NULL
  AND expires_at > now();

-- Application must confirm exactly one row was consumed.

UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    password_scheme = :new_scheme,
    hash_policy_id = :new_policy_id,
    password_record_version = password_record_version + 1
WHERE account_id = :account_id;

UPDATE account_security_state
SET credential_version = credential_version + 1,
    session_epoch = session_epoch + 1,
    updated_at = now()
WHERE account_id = :account_id
  AND disabled_at IS NULL;

INSERT INTO security_audit_events(
    account_id, event_type, created_at
)
VALUES (:account_id, 'PASSWORD_RESET_COMMITTED', now());

COMMIT;
```

This is a **pseudocode transaction**, not complete production SQL. Verify row counts on token consumption and updates, manage lock ordering to prevent deadlocks, verify reset authorization before the transaction, and keep credential changes within the same consistency boundary. If the session store or refresh tokens live in a separate system, use an outbox/transactional event or equivalent protocol.

**Do not send “password changed” notifications before the transaction commits.** If the transaction fails, the token must not be considered consumed and no partial reset status should be emitted.

### Do individual session rows need to be deleted?

Not necessarily if session validation always checks epoch/version. You can:

- Increment `session_epoch`, causing all older sessions to mismatch;
- Mark/revoke individual sessions to display device history and support audits;
- Revoke refresh-token families while keeping access tokens short-lived;
- Combine epochs with asynchronous cleanup.

If epoch is incremented but session validation reads an overly stale cache/replica, old sessions can still be accepted. **Epoch enforcement matters more than merely writing a number.**

## 7. Single-device logout and logout everywhere

### Single-device logout

The server identifies the current session from the cookie/token, verifies ownership, and marks only that session or refresh family revoked. Never accept an arbitrary `session_id` from the client and delete it without checking ownership, or users could revoke other people's sessions.

### Logout everywhere

Increment the session epoch/credential version in the authoritative source or revoke all sessions for the account. If the session store supports bulk operations, verify transaction semantics and handle cache invalidation.

### Device management UI

Users can view devices, creation time, last active time, approximate location, and auth level. Avoid exposing overly detailed fingerprints or full IPs unnecessarily. Every revocation action must be re-authenticated per risk policy, especially for admin sessions.

```text
Logout this device:
  revoke(session_id_hash, owner=authenticated_account)

Logout all devices:
  increment(account.session_epoch)
  revoke all refresh token families
```

**Do not confuse clearing a browser cookie with server-side revocation.** Deleting a cookie only stops the current browser from sending the token; an attacker who copied the cookie can keep using the token until the server rejects it.

## 8. JWTs: stateless tokens and the revocation problem

JWT access tokens typically contain a signature, `iss`, `aud`, `sub`, `iat`, `exp`, `jti`, and optionally `credential_version`/`session_epoch`.

```json
{
  "iss": "https://auth.example.test",
  "aud": "api.example.test",
  "sub": "account-123",
  "iat": 1790000000,
  "exp": 1790000900,
  "jti": "random-token-id",
  "credential_version": 14,
  "session_epoch": 9,
  "scope": ["profile:read"]
}
```

Claims are illustrative only. Tokens must be signed with a fixed configured algorithm and verified for issuer/audience/expiry and key rotation; **never accept a token-selected algorithm** or decode the payload without verifying the signature.

### Four strategies

| Strategy | Revocation method | Trade-off |
| --- | --- | --- |
| Short access token TTL | Wait for token expiry | Simple, but not immediate |
| `jti` denylist | Add specific token to list until expiry | Lookup per request or via cache; must guard against stale cache |
| Credential/session epoch | Compare claim against current epoch | Bulk revocation; needs epoch lookup/cache with suitable consistency |
| Opaque token/introspection | Query auth service/session store | Centralized revocation, adds network dependency and latency |

### Short TTL does not mean immediate revocation

If an access token lives 10 minutes, after a password reset an old token can remain usable for up to nearly 10 minutes (depending on issuance time), **if APIs check only signature and expiry**. For high-risk operations, epoch/revocation checks or opaque sessions may be needed.

### Denylist must persist at least until token expiration

If a revoked `jti` is stored and then purged from the denylist before `exp`, the JWT can become accepted again. The denylist TTL should cover the **token's remaining lifetime**, plus any clock skew/delay margin required by policy. Denylist entries do not need to be kept forever once the token has expired and can no longer be used.

## 9. Refresh token rotation and reuse detection

Refresh tokens live longer and can mint new access tokens. Use **rotation**:

1. Client sends the current refresh token;
2. Server verifies token hash, expiry, family state, and binding;
3. Server marks the current token as used;
4. Generates a new refresh token via CSPRNG;
5. Writes the new token inside the same transaction or an atomic protocol;
6. If an already-used token is presented again, treat it as a sign of token copying and **revoke the entire family** per policy.

```mermaid
flowchart TD
    A["Refresh token R1"] --> B["Verify digest + family state"]
    B --> C{"R1 active and unused?"}
    C -->|Yes| D["Atomically consume R1"]
    D --> E["Issue R2 + new access token"]
    C -->|No, already consumed| F["Possible reuse"]
    F --> G["Revoke token family / session epoch"]
    G --> H["Require fresh authentication"]
```

### Refresh token family

Each rotation chain can track `family_id`, `parent_token_id`, `consumed_at`, `expires_at`, `revoked_at`. When an old token is replayed, the server needs to know which family it belongs to in order to revoke descendant tokens.

**Race condition:** two concurrent refresh requests can both read the token as active. Use a conditional update/CAS or a transaction with a unique constraint so only one request consumes successfully. If both issue new tokens, the system creates two refresh branches that are hard to revoke.

### Store refresh tokens as digests

Refresh tokens are server-generated with high entropy, so a digest/HMAC can be stored for lookup instead of the raw token. Do not apply a slow password KDF like Argon2id to high-entropy random tokens without a specific reason; use an appropriate hash/HMAC and manage the key if using HMAC. This differs from human-chosen passwords, which require guessing-resistant KDFs.

## 10. Race between password verification and session issuance

A subtle bug occurs when a password was valid at verify time, but the credential changed before the session was created.

```text
t0 Login A reads password record H_old, credential_version=8
t1 A verifies old password successfully
t2 Reset B writes H_new, credential_version=9, session_epoch=6
t3 A issues session containing credential_version=8, session_epoch=5
t4 If version is not checked, the stale session may be accepted
```

**Solution:** run KDF verification outside long transactions, then recheck credential version/disabled state in the authoritative store before issuing a session or password-verified state. Issue a session bound to the current version only if the verified record is still the accepted one.

This is a form of **TOCTOU (time-of-check to time-of-use)**: state valid at check time may have changed before being used to grant authority. The recheck must be tied to session issuance via an explicit transaction/consistency contract; reading the version and then waiting a long time before signing a token still leaves a race window.

### Pseudocode: verify and recheck

```python
# PSEUDOCODE: repository/session functions are application adapters.
async def password_login(account_id, candidate, deps):
    await deps.rate_limit.check_before_kdf(account_id)
    record = await deps.credentials.read_authoritative(account_id)
    if record is None or record.disabled:
        return deps.generic_auth_failure()

    deps.password_policy.validate_record_before_kdf(record)
    await deps.kdf_slots.acquire()
    try:
        matched = await deps.password_verifier.verify(candidate, record)
    finally:
        deps.kdf_slots.release()

    if not matched:
        return deps.generic_auth_failure()

    # Recheck in authoritative source after KDF, before creating session.
    async with deps.credentials.short_transaction() as tx:
        current = await tx.read_security_state_for_update(account_id)
        if current.disabled:
            return deps.generic_auth_failure()
        if current.credential_version != record.credential_version:
            return deps.generic_auth_failure()
        if current.password_record_version != record.password_record_version:
            return deps.generic_auth_failure()

        # Create password-step state only; MFA may still be required.
        pending = await tx.create_pending_auth(
            account_id=account_id,
            credential_version=current.credential_version,
            session_epoch=current.session_epoch,
            auth_level="password_verified",
        )
    return deps.continue_mfa_or_policy(pending)
```

This is pseudocode, not a complete endpoint. Determine transaction isolation/locking, whether the session store shares the database, timeouts, KDF resource controls, and post-MFA session issuance. If a reset occurs after this transaction, session/revocation enforcement must still detect the new version when the session is used or promoted from pending to active.

**Do not hold database row locks while Argon2id/scrypt runs.** KDFs can consume significant RAM/CPU; holding long transactions increases lock contention and can be exploited for DoS. The common pattern is verify → short transaction rechecking version → issue pending session → complete MFA → issue full session per policy.

## 11. Does rehashing a password require invalidating sessions?

Do not lump every password record update together as a password change.

| Event | `password_record_version` | `credential_version` / `session_epoch` |
| --- | --- | --- |
| Rehash bcrypt to Argon2id after valid verify, password unchanged | Increment | Usually unchanged |
| Increase Argon2id cost and generate new salt for same password | Increment | Usually unchanged |
| User actively changes password | Increment | Increment per policy |
| Password reset via recovery | Increment | Usually increment and revoke old sessions |
| Admin forces reset due to compromise | Increment | Increment, revoke sessions/refresh families |
| Account disabled | Hash may remain unchanged | Increment epoch/disable state, revoke |

### Why is the distinction important?

If a node rehashes after login and increments `credential_version`, all sessions across devices could be logged out even though the user never changed their password. Conversely, if a password reset updates `password_hash` without updating epoch/revocation state, old tokens may remain usable.

**Each event must have clear semantics.** Do not add a database trigger like “every UPDATE on `password_hash` increments session epoch” if the system performs technical rehashes and does not intend them as secret changes. Use stored procedures/domain services to distinguish `PASSWORD_CHANGED`, `PASSWORD_RESET`, and `PASSWORD_REHASHED`.

## 12. MFA/passkeys and session assurance

A session represents not just “password matched”; it can represent the **assurance level** achieved:

- Password-only;
- Password + TOTP;
- Password + phishing-resistant MFA/passkey;
- Recent step-up authentication completed for a sensitive operation.

When an MFA factor is removed, a passkey is revoked, or a recovery code is used, sessions created under the old factor state should be re-evaluated.

### Factor version example

A session can store:

```text
credential_version = 12
session_epoch = 4
mfa_factor_version = 7
auth_level = "password+webauthn"
```

When a user revokes a passkey, `mfa_factor_version` increments. An older session might still be allowed to read normal content, yet **not permitted to perform actions requiring a current passkey**, depending on policy. For compromise incidents, all sessions can be revoked rather than merely downgrading assurance.

### Do not automatically remove MFA after password reset

Password reset and MFA recovery are two separate workflows. An email reset token should not automatically delete passkeys/TOTP or revert MFA to unconfigured. If a user loses a factor, provide a dedicated recovery flow with identity verification, attempt limits, one-time tokens, and auditing.

### Step-up authentication

Even when the current session is valid, actions such as changing recovery email, adding a passkey, creating an API key, exporting data, or modifying admin roles may require **recent re-authentication** or strong MFA. Store `auth_time`, `auth_level`, factor version, and `step_up_at` for policy evaluation rather than relying solely on cookie presence.

## 13. Distributed caches, pub/sub, and invalidation propagation

Many systems use Redis/caches to cut session lookups or publish logout events. Distinguish **invalidation signals** from the **authoritative source of revocation state**.

```mermaid
flowchart TD
    A["Password reset transaction"] --> B["Update credential/session epoch in DB"]
    B --> C["Write outbox event in same transaction"]
    C --> D["Outbox publisher"]
    D --> E["Pub/Sub / event bus"]
    E --> F["Auth node A evicts cache"]
    E --> G["Auth node B evicts cache"]
    E --> H["API gateway evicts cache"]
    I["Request validation"] --> J["Check cache/version freshness"]
    J -->|Stale/unknown| K["Authoritative lookup or deny"]
    J -->|Current| L["Continue session validation"]
```

**Pub/sub can drop or delay events.** Simply sending a `logout_everywhere` message and assuming every node received it allows a partitioned node to keep accepting old sessions. You need:

- Durable storage of revocation epoch/version in the authoritative source;
- An outbox or transactional event to avoid committing the DB while losing the event;
- Bounded cache TTL/freshness guarantees;
- Reconnecting nodes to sync current versions before serving sensitive traffic;
- Fallback to the authoritative store or fail-closed per policy when cache is missing or expired;
- Metrics for event lag, consumer lag, cache age, and stale-session rejections.

### Cache invalidation is not proof of revocation

A published message does not prove all consumers processed it. A deleted cache entry on node A says nothing about node B. **The authoritative state source and per-request validation rules** determine whether a token/session remains valid.

### Per-account cache keys

If caching epoch by account, keys might look like `auth:epoch:{account_id}`. Avoid putting PII in keys unnecessarily, set TTLs, and implement refresh mechanisms. On a cache miss, never default the epoch to 0 when real state may be higher; fetch from the authoritative source.

## 14. Outbox pattern to avoid losing revocation events

A common failure mode:

1. Database commits password reset and increments epoch;
2. Process crashes before publishing `SESSION_REVOKED`;
3. Other nodes never receive the event;
4. Caches retain the old epoch.

**Transactional outbox** records the event in the same transaction as the credential update:

```sql
-- PSEUDOCODE: same transaction as password reset.
BEGIN;

UPDATE account_credentials
SET password_hash = :new_hash,
    password_record_version = password_record_version + 1
WHERE account_id = :account_id;

UPDATE account_security_state
SET credential_version = credential_version + 1,
    session_epoch = session_epoch + 1
WHERE account_id = :account_id;

INSERT INTO event_outbox(
    event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
    :event_id, :account_id, 'ACCOUNT_SESSIONS_REVOKED',
    :minimal_payload, now()
);

COMMIT;
```

A publisher reads the outbox and delivers events at least once. Consumers must be **idempotent** because events can be redelivered. Never include passwords, encoded hashes, raw tokens, or peppers in the payload; only include account reference, version/epoch, event ID, and reason class.

**An outbox alone does not guarantee instantaneous revocation.** When properly implemented, it guarantees the event is not lost between DB commit and publish; consumer lag still creates a window. For sensitive operations, request validators must check authoritative versions or use another consistency contract.

## 15. Refresh-token families and logout everywhere

If an account has multiple devices, each device can have its own refresh-token family:

```text
Account A
  session epoch = 9
  |
  +-- Device 1: family F1 -> R1 -> R2 -> R3
  +-- Device 2: family F2 -> R4 -> R5
  +-- Device 3: family F3 -> R6

Logout Device 2: revoke F2
Logout everywhere: increment epoch + revoke F1/F2/F3
```

### Revoking a family

When a user logs out a specific device or refresh-token family replay is detected:

- Set `revoked_at` on the family;
- Mark the current token and descendants inactive;
- Disallow refresh tokens in that family from minting new access tokens;
- Consider revoking associated access tokens via `jti`/epoch or relying on short TTL per policy;
- Audit and notify the user if reuse was detected.

### Detecting refresh token reuse

If a refresh token with `consumed_at` reappears, an attacker may be using a copied old token. However, network retries or client bugs can also cause duplicate requests. Safely distinguish idempotency/retries from true reuse—for example, with carefully designed request IDs or rotation grace windows—without opening long windows where stolen tokens remain usable.

**Do not simply delete the current refresh token** if descendant tokens have been issued in that family. Track lineage/family state to revoke the entire branch when needed.

## 16. Session invalidation in multi-region systems

When APIs serve from multiple regions, session epochs or denylists may replicate with lag. A password reset in region A must take effect when a token is used in region B according to the consistency contract.

| Design | Pros | Limitations |
| --- | --- | --- |
| Global authoritative session store | Centralized state | Latency/availability tied to network path |
| Strongly consistent datastore/quorum | Can provide latest version per semantics | Cost and operational complexity |
| Regional cache + pub/sub | Fast during normal operation | Event/replication lag can keep old sessions alive |
| Short access token TTL | Bounds exposure without lookups | Not immediate revocation |
| Regional epoch with control plane | Partitionable by account/region | Must handle partitions, failover, and monotonic versions |

### Rules when a region loses connectivity

If region B cannot check current revocation state, the organization must decide whether to:

- Reject sensitive operations until the version can be verified;
- Allow only low-scope access for a very short evaluated period;
- Or use another token/epoch mechanism with an accepted consistency guarantee.

Do not automatically **fail open** on admin/sensitive APIs just for availability. If accepting an eventual-consistency window, explicitly document its scope and duration, with appropriate monitoring and user notices.

### Credential versions must be monotonic

During database failover or restore, epochs must not roll back to older values that revive revoked tokens. An independently protected **revocation watermark/epoch** or recovery/reconciliation mechanism may be required. Never rely solely on per-node timestamps.

## 17. Session issuance after login and after MFA

Login has multiple steps:

```text
Password verified
    |
    v
Pending authentication state
    |
    +--> MFA challenge (if required by policy)
    |
    v
Recheck account/credential/session epoch
    |
    v
Issue full session / access + refresh token
```

Issuing a full session immediately after password verification and prompting for MFA on the next request allows a client to hit APIs before MFA completes if middleware does not differentiate scopes. Use a **pending/partial session** authorized only to complete MFA/challenges, not to access user data.

Before upgrading a pending session to a full session:

1. Verify the challenge was validly consumed;
2. Verify the MFA factor has not been revoked;
3. Verify the account is still active;
4. Recheck credential/session epoch;
5. Create a new session/token with `auth_level`, `auth_time`, and factor version;
6. Atomically revoke or mark the pending session consumed.

**Never upgrade an old pending session** after an account has been disabled or the session epoch changed.

## 18. Cookies, CSRF, and session fixation

Session invalidation works only if tokens cannot be easily stolen or fixed beforehand.

### Secure cookies

For web session cookies, typically consider:

- `Secure`: transmitted over HTTPS only;
- `HttpOnly`: inaccessible directly from JavaScript;
- `SameSite=Lax` or `Strict` depending on navigation flows; `None` requires `Secure` and CSRF review;
- `Path=/` if needed site-wide;
- `__Host-` prefix when requirements are met (`Secure`, `Path=/`, no `Domain`);
- Never put session IDs in URLs.

Cookie attributes **do not replace CSRF protection**. For state-changing requests, enforce CSRF tokens/origin checks matching the architecture, and never treat GET as a state-mutating operation.

### Session fixation

After login or step-up, the server must **rotate the session ID** rather than keeping an ID known to the client pre-login. On privilege/auth-level changes, issue a new session and invalidate the prior one per policy.

### Proper logout

- Server revokes session/token state;
- Browser clears cookie using the exact matching attributes/path/domain;
- Do not merely clear UI or local storage;
- Revoke refresh families and invalidate cache/epoch where applicable;
- Audit server-side outcome without logging tokens.

## 19. Password reset, incident response, and user notifications

During an account incident, session invalidation is part of incident response:

| Signal | Potentially needed actions |
| --- | --- |
| Password hash dump exposed | Assess offline cracking, reset at-risk passwords, revoke sessions if compromise suspected |
| Successful credential stuffing | Revoke sessions/refresh families, force password change, increase MFA/risk checks |
| Lost device | Revoke that device's session/family |
| Recovery email/phone hijacked | Revoke sensitive sessions, change recovery channel after verification |
| MFA seed/passkey exposed or lost control | Revoke factor, increment epoch/factor version, re-enroll safely |
| Admin account compromise | Revoke all sessions/API tokens, rotate keys, review audit logs |
| Password reset token replayed | Revoke token family/challenge, investigate, ensure one-time consumption |

### Notifications must not create new vulnerabilities

A “your password was recently changed” notice helps users spot unauthorized activity, but never include passwords, reset tokens, or overly detailed session info. Email/SMS is a notification channel, not sole proof to authorize revocations/recovery.

When a user selects “log out of all devices,” inform them the current device's session may end and require re-login/MFA. For compromise-driven resets, revoke all sessions including the current one and require fresh authentication.

## 20. Observing and auditing session invalidation

A system must measure **revocations committed, propagated, and enforced**.

| Metric/event | Meaning | Never record |
| --- | --- | --- |
| `session_revoke_committed_total{reason}` | Count of committed revoke events | Raw session token |
| `session_epoch_advanced_total` | Epoch increments by account event | Email/account ID as label |
| `session_old_epoch_rejected_total` | Requests rejected for stale epoch | Intact cookie/JWT |
| `refresh_reuse_detected_total` | Consumed refresh token replayed | Raw refresh token |
| `session_cache_age_seconds` | Age of cached epoch data | Unnecessary PII |
| `revocation_event_lag_seconds` | Outbox/pubsub consumer lag | Tokens or passwords |
| `credential_version_mismatch_total` | Session/token version mismatch | Password hash |
| `session_issue_after_reset_race_total` | Detected issuance using stale version | Candidate password |
| `pending_auth_expired_total` | Expired pending MFA/auth state | OTP |

### Audit events to record

- `PASSWORD_RESET_COMMITTED`;
- `PASSWORD_CHANGED`;
- `PASSWORD_HASH_REHASHED` (not a credential change);
- `SESSIONS_REVOKED`;
- `SESSION_REVOKED_DEVICE`;
- `REFRESH_TOKEN_REUSE_DETECTED`;
- `MFA_FACTOR_REVOKED`;
- `ACCOUNT_DISABLED`;
- `SESSION_OLD_EPOCH_REJECTED`.

Audits should record a controlled account reference, actor/source, event ID, timestamp from a trusted source, before/after versions, and outcome. **Never log plaintext passwords, full encoded hashes, session IDs, refresh tokens, access tokens, OTPs, reset tokens, or peppers.**

### Distinguish commit from publish

Do not log `SESSIONS_REVOKED` as complete the moment event publishing starts. Track stages such as:

1. `revoke_requested`;
2. `credential_epoch_committed`;
3. `outbox_published`;
4. `consumer_acknowledged` or cache refreshed;
5. `old_session_rejected_observed`.

These states show operations teams whether the DB changed while a consumer lagged, or whether stale requests are actively being blocked. Do not equate “event published successfully” with “every node has finished revoking.”

## 21. Practical scenario: password reset succeeds yet old JWT still grants access

**Hypothetical scenario:** an app stores passwords with Argon2id, access JWTs have a 60-minute TTL, and refresh tokens live 30 days. After a user resets their password, the backend updates only `password_hash`; it does not increment credential version or revoke refresh families. API resource servers check only signature and `exp`.

Sequence of events:

1. An attacker holds the victim's access JWT and refresh token;
2. The victim completes a password reset and the new hash is saved;
3. The old JWT still has a valid signature and has not expired;
4. The attacker continues calling the API;
5. Once the JWT expires, the attacker uses the refresh token to fetch a new JWT.

### Diagnosis

| Symptom | Root cause |
| --- | --- |
| Old JWT still works | APIs do not check epoch/denylist/session state |
| Refresh token still mints access tokens | Token family was not revoked/rotated on reset |
| Password hash updated yet attacker retains access | Password KDF and session lifecycle are separate layers |
| Logout only clears the browser cookie | Attacker's copied token remains valid |
| Some nodes accept old JWTs longer | Cache/revocation propagation or region lag |

### Remediation plan

**Step 1:** inside the reset transaction, write the new hash, increment `credential_version`/`session_epoch`, consume the reset token, and write an outbox event.

**Step 2:** revoke refresh-token families; if using a JWT denylist, add unexpired `jti`s or enforce epoch checks.

**Step 3:** APIs check session/credential versions with appropriate consistency, at least on sensitive operations; define a maximum access token TTL if caching.

**Step 4:** publish invalidation via outbox/pubsub, measure consumer lag; nodes with overly stale caches must do authoritative lookups or fail closed.

**Step 5:** handle races between an in-flight login verify and a just-committed reset; recheck version before issuing a full session.

**Step 6:** notify the user, review devices/sessions, audit refresh reuse, and require fresh MFA if risk policy demands.

### Discussion questions

1. Why does changing `password_hash` not automatically invalidate an old JWT?
2. If the access token TTL is 60 minutes but the 30-day refresh token is not revoked, how can an attacker retain access?
3. What good is `credential_version` inside a JWT if APIs do not check the current version?
4. Why is publishing `logout_everywhere` over pub/sub alone insufficient?
5. Should rehashing the same password to a newer Argon2id profile increment the session epoch?
6. How do you ensure a login that just verified an old password does not issue a session after a reset commits?

## 22. Test matrix and checklist

### Session invalidation test matrix

| Test case | Expected behavior |
| --- | --- |
| Login succeeds, session active | Requests permitted per scope/auth level |
| Logout one device | That session is rejected; other devices remain active per policy |
| Logout everywhere | Session epoch increments; all older sessions are rejected |
| Password reset | New password hash commits and session/refresh policy is applied |
| Password change | Revocation scope matches published policy |
| Rehash bcrypt → Argon2id, password unchanged | Password record version increments; does not inadvertently revoke all sessions unless policy requires |
| Password reset races concurrent login KDF | Login rechecks version and refuses to issue session from stale record |
| Account disabled | Sessions/tokens are no longer accepted |
| MFA/passkey revoked | Sessions relying on that factor are downgraded/revoked per policy |
| Refresh token rotation | Old token consumed, new token issued atomically |
| Refresh token reuse | Family revoked or handled per anti-replay policy |
| Two concurrent refresh requests | Only one consume/rotation wins; no uncontrolled token branching |
| Revoked JWT `jti` | Resource server rejects until token expiry |
| Stale JWT epoch | Rejected once credential/session epoch advances |
| Cache misses pub/sub event | Validator detects stale cache or falls back to authoritative lookup |
| Region partition | Does not fail open on sensitive operations when revocation cannot be verified |
| Concurrent password reset and rehash | CAS prevents overwriting the new password hash |
| Reset token replay | Only one request consumes successfully |
| Pending MFA session expires | Cannot be promoted to full session |
| Session fixation | Session ID rotated after login/step-up |
| Client clears cookie while server did not revoke | Test demonstrates copied token still works, then confirms server-side revoke fixes it |
| KMS/DB/session store outage | Degraded policy enforced; security never bypassed |
| Audit/metrics | No passwords, raw tokens, OTPs, reset secrets, or peppers |

### Implementation checklist

- [ ] Clearly separated password hashes, opaque sessions, access tokens, refresh tokens, and credential versions?
- [ ] Policy defines which events revoke one session, one token family, or the whole account?
- [ ] Password reset/change updates password record and revocation state under a transaction/consistency contract?
- [ ] Technical rehash of the same password is not accidentally treated as a password change?
- [ ] Appropriate `credential_version`/`session_epoch` or server-side session revocation in place?
- [ ] Opaque session IDs/refresh tokens have high entropy, client protections, digest storage where appropriate, and zero log exposure?
- [ ] Cookies have `Secure`/`HttpOnly`/`SameSite` and appropriate CSRF protection?
- [ ] Session ID rotated after login/step-up to prevent session fixation?
- [ ] JWT verifies signature, issuer, audience, expiry; revocation strategy explicitly documented?
- [ ] Denylist persists until expiry; epoch checks read sufficiently fresh sources?
- [ ] Refresh tokens implement rotation, family lineage, atomic consumption, and reuse detection?
- [ ] Credential version rechecked after KDF and before issuing a full session?
- [ ] MFA pending state lacks full-session API access?
- [ ] MFA/passkey and recovery token revocations handled atomically and audited?
- [ ] Outbox/pubsub has idempotency, lag monitoring, and fallback when cache is stale?
- [ ] Multi-region partitions/failovers cannot roll back epochs or resurrect revoked sessions?
- [ ] Rate limiting/admission control runs before KDF and does not rely on stale counters?
- [ ] Audits/metrics exclude passwords, full hashes, cookies, access/refresh tokens, OTPs, and peppers?
- [ ] Tested reset/login races, refresh reuse, logout everywhere, cache misses, DB/KMS outages, and unexpired JWTs?
- [ ] Users clearly understand the effects of single-device logout, logout everywhere, and password reset?

### Self-check questions

1. Which two phases of the account lifecycle do password KDFs and session invalidation protect?
2. Why does updating a password hash not automatically revoke self-contained JWTs?
3. What are the differences among `password_record_version`, `credential_version`, and `session_epoch`?
4. When should a technical rehash avoid logging out all devices?
5. What advantage does an opaque session ID offer when immediate revocation is needed?
6. Why does a short JWT TTL only bound the exposure window rather than provide immediate revocation?
7. How long must a `jti` denylist retain entries?
8. How does refresh-token rotation prevent replay, and why is a token family needed?
9. What race can two concurrent refresh requests create if consumption is not atomic?
10. Why is rechecking credential version necessary after Argon2id verify completes?
11. Why should DB row locks not be held while running a memory-hard KDF?
12. What failure between DB commit and publishing a revocation event does the outbox pattern solve?
13. How can dropped pub/sub events leave old sessions active?
14. When a region loses connectivity to the authoritative session store, which operations should fail closed?
15. Why must a pending MFA session not share the scope of a full session?
16. Does logging out by clearing only the browser cookie revoke an attacker's copied cookie?
17. After an MFA factor is revoked, which sessions need their assurance re-evaluated?
18. Why should audits distinguish revoke requested, committed, propagated, and observed?
19. Does rate limiting replace session invalidation after a password reset?
20. Design a logout-everywhere flow for a system using JWT access tokens and rotating refresh tokens.

**Key takeaway:** password hashing with **Argon2id, bcrypt, scrypt, or PBKDF2** protects password records against offline guessing; **session invalidation** ensures already-issued authority can no longer be used once credentials or account state change. Explicitly define events and revocation scopes, separate rehashes from password changes, use appropriate session stores/credential epochs/refresh-token families, recheck versions before issuing sessions, handle caches and multi-region setups under a consistency contract, and test race conditions. Combine secure cookies, MFA/passkeys, rate limiting, auditing, and recovery procedures to protect the entire account lifecycle.
