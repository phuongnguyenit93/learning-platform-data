# Credential Deletion in the Password Lifecycle

**Chapter:** Password Lifecycle  
**Topic:** Credential Deletion  
**Scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — secure password storage and verification, distinguishing password hashing from general encryption, managing salts, cost parameters, hash upgrades, and securing login flows.

## Learning objectives

After this lesson, learners can:

1. Identify **which authentication data must be deleted or invalidated** when users change passwords, log out, remove authentication methods, or delete accounts.
2. Distinguish three distinct outcomes: **stopping authentication acceptance**, **purging data in active systems**, and **handling remnants in replicas, caches, logs, and backups**.
3. Design a deletion workflow with identity verification, authorization, consistency, retry capability, audit evidence, and safeguards against accidentally restoring deleted data.
4. Explain the roles of password hashes, salts, peppers, tokens, TOTP, passkeys, sessions, and backups in deletion requirements.
5. Assess risks when authentication data persists after the UI reports "deleted".

## 1. What does deleting authentication data actually delete?

In a password-based login system, "authentication data" is not just the `password_hash` column. It also includes values that prove or reconstruct access, records used for account recovery, and session-state artifacts.

Example: a user changes their password, yet the system still accepts previously issued refresh tokens; or an account is removed from the users table, while TOTP secrets and password reset tokens remain in a separate service. In those cases, **deletion is incomplete from a security standpoint**.

Categorize data before implementation:

| Data type | Examples | Action when deleting related credentials |
| --- | --- | --- |
| Password verifiers | Argon2id/bcrypt/scrypt/PBKDF2 hashes, salts, and cost parameters | Delete corresponding verifier records; also remove old hash versions or hash history if retained |
| MFA secrets | TOTP seeds, MFA recovery codes, server-held device keys | Delete secrets, invalidate unused recovery codes; ensure no alternative factor path remains active |
| Passkey/WebAuthn data | Credential IDs, public keys, sign counters, and linked metadata | Deregister server credentials; note private keys usually reside on user devices outside server deletion reach |
| Recovery tokens | Reset-password tokens, email verification tokens, magic links, OTP codes | Invalidate and delete corresponding records/token hashes, including cached entries |
| Login sessions | Session IDs, refresh tokens, remember-me tokens, trusted devices | Revoke related sessions/tokens; enforce access-token validity rules |
| Anti-abuse data | Failed-login counters, throttling state, risk signals | Delete, minimize, or retain until expiry per defined purpose and policy; never retain indefinitely by default |
| Data copies | Caches, read replicas, search indexes, queues, reports, backups | Implement explicit purge/sync/retention policies; prevent reconstructing secrets from stale sources |
| Logs and audit trails | Login events, password changes, deletion requests | Never log secrets; retain only minimal metadata for the required window per applicable rules |

**Important distinction:** a password hash's salt is normally **not secret**; a pepper (if used) is typically a **shared secret managed outside the database**. Deleting an account does not mean deleting a shared pepper, as doing so can break verification for other accounts. Delete the **account's bindings and verifiers**, while pepper rotation follows a separate key management schedule.

## 2. Identifying the right event and deletion scope

Not every event requires deleting the same dataset. Define the intended outcome **before** writing SQL statements.

| Event | Data typically updated/deleted | Remaining access |
| --- | --- | --- |
| Single-device logout | Current session, refresh token, or device-bound remember-me token | Other devices may remain active per product design |
| Logout from all devices | All active sessions and refresh tokens | Requires signing in again on all devices |
| Password change | Replace old hash with new hash using fresh salt; revoke active reset tokens; handle old sessions per policy | Old sessions may require revocation, especially after suspected password exposure |
| Password reset after forgetting | Consume single-use reset token; replace hash; revoke risky access paths | Prevent used reset tokens from working again |
| Remove MFA/passkey method | Delete the specific credential or seed and linked recovery codes; update MFA status | Remaining methods must still satisfy authentication policy |
| Disable account | Block authentication and revoke sessions/tokens | Account may retain data for controlled restoration |
| Delete account | Block access; delete verifiers, tokens, MFA methods, and related data within defined scope; address copies | Old credentials cannot log in or restore the deleted account |
| Credential exposure response | Revoke sessions/tokens, force password or factor replacement, remove exposed credentials | Re-enable access only after new security conditions are met |

Do not automatically treat a **password change** as an **account deletion**. Conversely, when a user requests "delete account", merely setting a `deleted_at` flag in the `users` table while keeping password hashes and refresh tokens **is not** credential deletion.

## 3. Threat model of incomplete deletion

Ask: through which paths could an attacker retain or reuse old data?

**Scenario A — Tokens remain valid after a password change.**  
A user realizes a device was lost and changes their password. If old refresh tokens can still mint new access tokens, whoever holds that device retains access without knowing the new password.

**Scenario B — Old hashes persist in history records.**  
A system migrates from bcrypt to Argon2id and updates the primary hash, yet retains old bcrypt hashes indefinitely in audit tables, logs, or snapshots. If that copy leaks, attackers gain an offline guessing target at the legacy hash's cost.

**Scenario C — Account deleted in one service, retained in another.**  
The user management service deletes an account, while the identity service, Redis cache, or MFA store retains credentials. Sync lag, fallback logic, or backup restores can bring old credentials back to life.

**Scenario D — Deletion endpoint hijacked.**  
If deletion relies purely on an aged session, an attacker holding a stolen session could remove MFA methods or delete the victim's account. Therefore, **deletion itself is a sensitive operation that must be protected**.

**Scenario E — Logs accidentally become a secret store.**  
An application logs `POST /reset-password` request bodies containing new passwords or reset tokens. Deleting hashes in the DB fails to remove sensitive values already captured in observability systems.

A complete threat model must cover both **secret exposure after users think data was deleted** and **unauthorized abuse of deletion endpoints**.

## 4. Three outcome layers: revocation, active-data purge, and copy handling

### 4.1. Access revocation (*revocation*)

The first objective is **stopping old credentials from granting new access**. For accounts being deleted, the server must transition the account to a non-authenticatable state, then revoke sessions, refresh tokens, reset tokens, and related factors.

For server-side sessions or opaque tokens checked on every request, revocation can delete records or mark them invalid in the central store. Account for caches, replicas, and in-flight requests started just before revocation.

**Self-contained JWT access tokens** are typically verified by signature and expiration without hitting the DB. Deleting refresh tokens stops minting **new** access tokens, yet **already-issued** access tokens remain acceptable until expiry. If near-instant revocation is required, add a mechanism such as:

- Checking user status or `auth_version` at critical authentication/authorization boundaries.
- Revoked token lists, revoked session IDs, or a time-bounded shared state store.
- Short-lived access tokens paired with revocation controls commensurate with risk.

"Revoked" must be defined by the **actual behavior of the entire system**, not merely when a `DELETE` statement returns success.

### 4.2. Active-data purge (*active-data purge*)

After blocking access, remove password verifiers and access-recovery records from live stores serving the application. This may include primary DBs, session stores, caches, search indexes, and separate authentication services.

A SQL `DELETE` does not prove disk bytes were immediately overwritten. Databases may retain old data in WAL/transaction logs, unrecycled pages, snapshots, and replicas. Distinguish accordingly:

- **Logical deletion:** records are no longer accessible via business paths.
- **Physical deletion over storage lifecycle:** storage engines and retention policies gradually purge old data across replicas.
- **Cryptographic erasure (*cryptographic erasure*):** in an architecture encrypted with dedicated keys, destroying the decryption key can render remaining ciphertext unreadable; effectiveness depends on key management, key copies, and key scope. This method **does not automatically apply** to password hashes, which are not two-way encrypted data.

### 4.3. Handling copies, logs, and backups

Backups may be designed as read-only and unable to purge single records immediately. This requires **defined backup retention windows**, encryption and access controls, backup expiration/destruction workflows, and mechanisms to re-apply deletion requests after a restore.

Never claim "permanently deleted from all copies immediately" if backups, logs, external providers, or other storage locations remain outside immediate purge scope.

## 5. End-to-end secure deletion workflow

Suppose a user requests account deletion and removal of all deletable authentication data per applicable policy. A standard flow can follow these stages.

```mermaid
flowchart TD
    A["User requests deletion"] --> B["Verify current session, authorization, and step-up auth"]
    B --> C{"Request valid?"}
    C -->|No| D["Reject safely; log minimal event"]
    C -->|Yes| E["Record unique request; set account to deleting"]
    E --> F["Block authentication and revoke sessions/tokens"]
    F --> G["Delete credentials in primary store"]
    G --> H["Write outbox event to purge related systems"]
    H --> I["Workers purge caches, MFA store, indexes, integrations"]
    I --> J{"All mandatory steps confirmed?"}
    J -->|Not yet| K["Bounded retry, alert, and error handling"]
    K --> I
    J -->|Yes| L["Mark completed; handle copies per retention"]
```

### Step 1 — Authenticate the deletion requester

At the API layer, verify the user has authority to delete **that exact account**. For sensitive actions like deleting an account or removing the last MFA factor, enforce **recent reauthentication** or appropriate step-up authentication. Validate CSRF if using auto-sent cookies; never accept a `user_id` from the request and delete arbitrary accounts without server-side authorization.

If confirming via a link/token, generate the token with a secure RNG, bind it to the account and action, expire it quickly, enforce single-use, and exclude it from logs.

### Step 2 — Lock login paths before distributed deletion

Transition account state to `deleting` or `disabled`; every authentication and token-issuance endpoint must verify this state. This lowers the risk of **new sessions or credentials** being created while workers purge individual data stores.

Establish clear conventions for in-flight requests: prevent concurrent password-change or login requests from recreating hashes/tokens right after a worker deletes them.

### Step 3 — Delete/revoke credentials at the authoritative source

Identify the authoritative store for each credential type, such as `password_credentials`, `refresh_tokens`, `mfa_credentials`, `password_reset_tokens`, and `sessions`. If tables live in one DB, updates can be grouped in a transaction. If data spans multiple services, a single SQL transaction cannot span everything.

Ensure **hash history**, pending tokens, recovery codes, remember-me tokens, and orphaned credentials linked to the deleted account are all covered. Explicitly test cases where an account holds multiple passkeys, multiple devices, and multiple authentication methods.

### Step 4 — Propagate to caches, replicas, and external services

Use outbox events or reliable task dispatch to instruct linked systems to purge data. Every operation should be **idempotent**: running a second time produces the same clean state without restoring or creating authentication data.

Deletion events should carry only minimal internal IDs and correlation IDs for processing; **never include passwords, hashes, salts, peppers, or tokens**. If a target fails to delete, the system must retry and alert; never mark "completed" while mandatory steps are failing.

### Step 5 — Prove completion and close out

Transition the request to `completed` only once defined completion criteria are met. Retain minimal audit records such as request timestamp, action type, status, verified actor, task IDs, and per-system outcomes. Avoid storing sensitive content merely "as proof".

Backups and logs should accurately reflect retention-based handling; if mandatory retention exceptions exist, apply strict access controls, isolate them from login paths, and document the retained scope.

## 6. SQL example: locking login and deleting at the primary data store

This example uses PostgreSQL-like syntax and an **illustrative schema**. Table names, constraints, and retention rules must be adapted to real applications. It assumes the request has passed authorization and step-up checks; operations require transactions, concurrency control, and idempotency.

```sql
BEGIN;

-- Lock the account under processing to curb concurrent modifications.
SELECT id, status
FROM accounts
WHERE id = :account_id
FOR UPDATE;

-- All authentication paths must reject accounts in the deleting state.
UPDATE accounts
SET status = 'deleting'
WHERE id = :account_id
  AND status <> 'deleted';

-- The tables below illustrate a sample data model only.
DELETE FROM password_credentials
WHERE account_id = :account_id;

DELETE FROM password_hash_history
WHERE account_id = :account_id;

DELETE FROM password_reset_tokens
WHERE account_id = :account_id;

DELETE FROM mfa_recovery_codes
WHERE account_id = :account_id;

DELETE FROM totp_credentials
WHERE account_id = :account_id;

DELETE FROM webauthn_credentials
WHERE account_id = :account_id;

DELETE FROM refresh_tokens
WHERE account_id = :account_id;

DELETE FROM login_sessions
WHERE account_id = :account_id;

-- Record cross-system sync request inside the same transaction.
-- event_id must be unique and reused when retrying the same request.
INSERT INTO auth_deletion_outbox
    (event_id, account_id, event_type, created_at)
VALUES
    (:event_id, :account_id, 'AUTH_CREDENTIALS_PURGE', NOW())
ON CONFLICT (event_id) DO NOTHING;

COMMIT;
```

**Limitations of this example:** the transaction above covers data in **one** DB only. It does not automatically revoke self-contained access JWTs, purge Redis, identity providers, backups, or copies in other systems. In many architectures, `deleting` must be committed **before** large deletion jobs begin so logins are blocked immediately; grouping operations here illustrates which tables to handle rather than forcing every system into one long transaction.

When building outbox workers, use idempotency keys and a progress table to track per-destination results. Example:

```text
deletion_id = 6f9...           # Request ID, not a password or token
account_id  = internal-123
state       = deleting
steps:
  primary_credentials = done
  sessions            = done
  cache               = done
  identity_provider   = retryable_error
  search_index        = pending
final_state = pending
```

Avoid storing emails, phone numbers, or hashes in progress records when an internal ID suffices for lookups. If an external identity provider fails, keep state `pending` and keep login blocked rather than marking the operation finished.

## 7. Distinguishing hash deletion from encryption and key destruction

**Password hashing** (Argon2id, bcrypt, scrypt, PBKDF2) produces a **one-way verifier**. The hash contains the parameters, salt, and output needed to check candidate passwords. The system never decrypts hashes to recover passwords.

**Encryption** transforms data using a key so it can be decrypted when needed. Key destruction **can** act as cryptographic erasure in a sound encryption design, provided all key copies and plaintext copies are controlled.

With password hashing, proper deletion centers on **removing verifiers from every in-scope data store**, combined with revoking other credentials usable for login. There is no "decrypt then delete plaintext password" step in a proper password-hashing design; plaintext **is never stored** to require later deletion.

Common areas of confusion:

- **Salt:** stored with the hash; deleting the hash record should remove its attached salt data as well. Deleting only a salt while leaving the hash is rarely a verifiable deletion workflow.
- **Shared pepper:** held in a secret manager or HSM per architecture; do not destroy it when a single user deletes an account. If a pepper is compromised, execute a separate rotation/response procedure.
- **Old password hashes:** if retained to block password reuse, enforce explicit retention limits and access controls. Account deletion must cover that history as well, not just the latest hash.
- **Hashed tokens:** a reset token may be stored hashed in the DB; it remains authentication data and must be invalidated/deleted once no longer valid.

## 8. Backups, WAL, caches, and data resurrection risks

### 8.1. Do not equate "record deleted" with "zero bytes left anywhere"

Many systems use WALs, snapshots, point-in-time recovery, offline backups, and cross-region replicas. Storage layers may not physically reclaim deleted blocks immediately upon deletion. Deletion policy should therefore state:

- When active DB and API data are invalidated/deleted.
- How long backups are retained, how they are encrypted, and who has access.
- When restoring an older backup, how deletions occurring after the backup snapshot are **re-applied** before opening the service to users.
- What separate retention and lifecycle policies govern logs, monitoring tools, exports, and external services.

### 8.2. Credential "resurrection" after restore

Example: on day 10, a user deletes their account. On day 12, ops restores day 8's backup to recover from an outage. If the restored DB serves live traffic immediately, the system may inadvertently resurrect password hashes and refresh tokens of deleted accounts.

One preventive design maintains a **controlled deletion event ledger** or trusted independent state source to replay deletions after a restore, while keeping logins blocked until reconciliation finishes. Reconciliation records must minimize data and obey their own retention lifecycle.

### 8.3. Caches, jobs, and delayed events

A notification or identity-sync job may still be running with a stale payload. Workers should check `deleting/deleted` state before creating credentials or issuing new tokens. Caches need explicit invalidation or appropriate TTLs, along with immediate revocation if security demands it. Never rely solely on TTL expiration if stale credentials could still authenticate during that window.

## 9. Preventing abuse of deletion features

Deletion functions are part of the attack surface. Someone holding a stolen session might try to remove MFA methods or render a victim's account unrecoverable. Design safeguards commensurate with sensitivity:

1. **Server-side authorization:** users may act only on accounts/credentials they own; administrative endpoints need scoped permissions and separate accountability tracking.
2. **Reauthentication/step-up:** require fresh authentication close to account deletion or removing the last MFA factor; select strong factors matching risk.
3. **CSRF and replay protection:** protect cookie-based requests; confirmation tokens must bind to the exact action, expire quickly, and be single-use.
4. **Prevent enumeration:** responses must not inadvertently confirm whether emails/usernames exist via deletion/recovery paths.
5. **Rate limiting and anomaly detection:** curb denial-of-service risks from floods of deletion or confirmation requests.
6. **Do not needlessly prompt for and log plaintext passwords:** when reauthentication is needed, transmit over TLS straight to the verifier, never storing plaintext in logs or queues.
7. **Least-privilege workers:** workers may delete only resources belonging to server-approved requests; audit and alert on anomalous operations.

In particular, when someone removes their last MFA method, check remaining authentication policy and valid recovery options. Never let a single simple request turn a hardened account into one hijackable via an old password.

## 10. Clear API design and processing states

A deletion API might use `DELETE /account/credentials/{credential_id}` to remove one factor, or a dedicated workflow for account deletion. Choose HTTP methods per API contract while preserving all security requirements.

Example **asynchronous account deletion** flow:

```http
POST /v1/account/deletion-requests
Authorization: Bearer <access-token>
Idempotency-Key: <random-request-id>
Content-Type: application/json

{"confirmation_token":"<one-time-token>"}
```

Illustrative response:

```json
{
  "request_id": "req_internal_abc",
  "status": "deleting"
}
```

```http
GET /v1/account/deletion-requests/req_internal_abc
Authorization: Bearer <authorized-token>
```

In production, if sessions are revoked right upon requesting deletion, the status endpoint needs a **scoped, secure lookup mechanism** (such as a separate scoped receipt) so it does not depend on an already-invalidated access token. Never let predictable `request_id` values allow reading other users' status. Some products opt to send confirmation exclusively over a verified channel rather than exposing a public status endpoint.

Useful status values include:

| Status | Meaning | Security behavior to maintain |
| --- | --- | --- |
| `requested` | Request received, eligibility checks in progress | Do not claim data is deleted yet |
| `deleting` | Valid request, revoking and purging across stores | Block authentication and new credential issuance |
| `pending_retry` | One or more systems have not completed deletion | Keep logins blocked; retry and alert |
| `completed` | Completion criteria met across active systems | No old auth paths remain; backups/logs follow published retention |
| `rejected` | Request failed authorization or prerequisites | Never accidentally delete someone else's data |

The `completed` status must clearly define **scope and retention exceptions**. If legal or contractual obligations require retaining certain records, define a process specifying exact subjects, rationale, and retention windows rather than an uncontrolled "delete everything immediately" rule.

## 11. Testing and acceptance criteria

Every credential type should have at least one test covering the case where **it was revoked yet another path remains usable**.

| Scenario | Expected outcome |
| --- | --- |
| Single-device logout | Target device's session/refresh token is revoked; other sessions follow policy |
| Account deletion while logged in on two devices | Neither device can obtain new privileges after the committed invalidation point |
| Password change | New hash verifies, old hash is unusable; sessions/tokens follow policy |
| Pending password reset request when account is deleted | Reset link/token fails; cannot recreate password on a deleted account |
| Account with two passkeys and TOTP | Account deletion removes all server credentials without missing a factor |
| Job delivers deletion event twice | Both executions are safe, create no new credentials, and delete nothing unintended |
| Stale record remains in cache | Auth service still rejects users in `deleting`/`deleted` states |
| External deletion worker encounters transient failure | Status stays incomplete, retries occur, and ops alerts fire |
| Backup restored from before deletion time | Deletion requests are re-applied before the system serves logins |
| Attacker attempts to delete another account's credential | Rejected by server-side authorization checks |
| CSRF or reused confirmation token | Request causes no unauthorized deletion |
| Inspect logs and queues | No plaintext passwords, password hashes, TOTP secrets, reset tokens, or refresh tokens in telemetry payloads |

Beyond functional tests, monitor operational metrics: pending deletion requests, time from invalidation to completion, retry rate, unconfirmed systems count, rejected auth attempts using stale credentials, restore test outcomes, and orphaned credential records.

A KPI like "100% of API calls return HTTP 200" **is not enough**; verify actual data state and real authentication outcomes.

## 12. Case study

A service stores:

- Argon2id password hashes and salts in PostgreSQL.
- Refresh tokens in Redis; access JWTs with a max lifetime of 15 minutes.
- TOTP secrets and recovery codes in a standalone MFA service.
- Daily DB backups retained for 30 days; the system can restore any backup within that window.

A user requests account deletion. The API deletes the `users` row and returns `200 OK` in 30 ms.

**Question 1.** Why does API success not prove authentication data was fully deleted?

**Suggested answer:** Refresh tokens in Redis, TOTP secrets/recovery codes, and issued JWTs may still work depending on implementation; backups still retain data; the deletion has not propagated everywhere. Those grant paths must be controlled and deletion verified against the committed scope.

**Question 2.** What is needed to stop unexpired access JWTs from being used?

**Suggested answer:** To revoke before natural expiration, resource servers must additionally check account status, auth version, or a token/session revocation list. Deleting refresh tokens alone does not immediately revoke already-issued JWTs.

**Question 3.** Does deleting the pepper stored in the secret manager delete this specific user's password?

**Suggested answer:** No. A pepper can be shared across many users; deleting it would break authentication for other accounts. Delete the user's hash/salt records and related credentials; peppers follow a separate key management lifecycle.

**Question 4.** If yesterday's backup is restored, how do you avoid bringing back deleted credentials?

**Suggested answer:** Reconcile against a securely managed deletion event/state source, re-apply deletion requests, and verify completion before opening login paths on the restored environment. Backups must be protected and retention-bounded.

**Question 5.** How do you ensure a retrying worker after an error does not accidentally delete a newly registered account with the same email?

**Suggested answer:** Bind deletion requests to an **immutable internal identifier of the account record** and an operation idempotency key, never targeting solely by reusable email/username. Workers must verify scope and state before acting.

## 13. Self-check questions

**1.** Does merely setting `deleted_at` on a user satisfy credential deletion requirements?  
**Answer:** No. If hashes, reset tokens, MFA data, sessions, or refresh tokens remain and can still be used, credentials have not been handled completely. A full invalidation and multi-store purge workflow is required.

**2.** Why should password hashes not be saved in audit logs for investigation?  
**Answer:** Hashes are verifiers that can be targeted for offline guessing if exposed. Copying them into logs expands attack surface and makes deletion hard to verify. Log only minimal events, actors, and timestamps.

**3.** Does deleting refresh tokens immediately revoke all access JWTs?  
**Answer:** Not necessarily. Self-contained JWTs already issued may remain valid until expiry unless token verification includes an additional revocation check.

**4.** Why does a distributed deletion workflow require idempotency?  
**Answer:** Because messages and workers may replay after timeouts, retries, or failures. Repeating the operation must remain safe without recreating data or deleting the wrong target.

**5.** Is destroying a shared encryption key a safe account deletion strategy?  
**Answer:** No. It can render other users' data undecryptable, and password hashes are not ciphertext anyway. Cryptographic erasure works only when key architecture, copies, and data boundaries actually meet the requirements.

## Core takeaway

In the password lifecycle, **credential deletion is a cross-component security process**, not merely deleting one database row. Verify deletion authority; block login paths and revoke tokens; purge hashes, MFA data, and recovery records; address caches, external services, logs, and backups per policy; verify outcomes; and prevent data resurrection after restores. A secure design must also prevent the deletion endpoint itself from being abused to hijack or destroy accounts.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — storing password hashes, salts, peppers, and derivation algorithms.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — session lifecycle management and revocation.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — protecting authentication operations and sensitive flows.
- [NIST SP 800-63B, Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — requirements and guidance for digital authentication.
