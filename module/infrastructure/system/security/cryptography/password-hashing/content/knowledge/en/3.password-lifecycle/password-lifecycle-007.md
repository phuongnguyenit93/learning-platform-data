# Password Invalidation: Protecting Accounts Across the Lifecycle

## 1. What does password invalidation mean?

**Password invalidation** (or *password revocation*) is making **a password previously accepted by the system unusable for authentication**. It is a crucial operation in the password lifecycle: a user changes their password, forgets their password, suspects account compromise, an administrator mandates a reset, or the user transitions to another login method such as passkeys or SSO.

In a properly built password-storage system, the server does not know the original password and holds only a **password hash** created with a dedicated algorithm (Argon2id, bcrypt, scrypt, PBKDF2), random salt, and cost parameters. When invalidating, the system must alter the **password acceptance condition** in the authentication mechanism. There is no "decrypt password hash" operation to edit the old password directly.

Example: An logs in with password A. After An changes to password B, the system must reject password A on every subsequent login, even if a login request using A started right before the password change. Depending on security policy, previously created login sessions must also be revoked.

> **Distinction:** Password invalidation alters the validity of a **password credential**. It does not automatically mean deleting the account, locking the account, terminating all sessions, or disabling every login method. Each action has its own scope and purpose.

## 2. When is invalidation needed?

| Scenario | Desired outcome | Typical measure |
| --- | --- | --- |
| User proactively changes password | Old password can no longer log in | Verify requester, hash the new password, and replace the old hash |
| Forgot password | User regains access without knowing the old password | Verify through recovery flow, redeem single-use reset token, set new password |
| Suspected password exposure | Prevent anyone knowing the old password from continuing to use it | Transition to **reset required** state; revoke affected sessions and tokens |
| Administrator revokes password login capability | Account cannot log in using a password | Disable password login method; re-enable only via authorized process |
| Full migration to passkeys or SSO | Disable password method while preserving access via other methods | Verify the alternative method works, then disable password login |
| Multiple failed login attempts detected | Slow down online guessing | Rate limits, delays, or temporary lockouts; not necessarily permanent password invalidation |

**Key principle:** The system must explicitly define **what is being revoked**: the password, permission to use password login, login sessions, refresh tokens, or the entire account. Changing the hash alone will not automatically terminate active sessions.

## 3. States of a password credential

A clean design can use the following states:

| State | Meaning | Password login allowed? |
| --- | --- | --- |
| `ACTIVE` | A valid hash exists and the password method is enabled | Yes, after verifying password and additional conditions |
| `RESET_REQUIRED` | Current password is rejected for login; account owner must complete recovery/reset | **No** |
| `DISABLED` | Password login method is turned off, often because the account switched to other login factors | **No** |

Account lockouts (`ACCOUNT_LOCKED`), temporary rate-limit throttling, or general **account** deactivation should be managed separately. An account can be actively using passkeys while its password method is in `DISABLED`.

```mermaid
flowchart LR
    A["ACTIVE<br/>Password can be verified"] -->|"Password change succeeded"| A
    A -->|"Risk detected / security requirement"| B["RESET_REQUIRED<br/>Reject old password"]
    B -->|"Reset via verified flow"| A
    A -->|"Disable password method"| C["DISABLED<br/>Other methods only"]
    B -->|"Validly disable password method"| C
    C -->|"Set new password after verification"| A
```

In production systems, every state transition must enforce **authorization checks**, audit logging, and synchronization with login sessions. Never allow an API to flip `RESET_REQUIRED` or `DISABLED` back to `ACTIVE` merely by submitting a state string.

## 4. How password hashes relate to invalidation

A password record typically stores fields such as:

```text
user_id
password_state       = ACTIVE | RESET_REQUIRED | DISABLED
password_hash        = $argon2id$...   or NULL
credential_version   = credential version number
credential_updated_at = credential update timestamp
session_version      = version used to check session validity
```

In an Argon2id record, the hash string normally embeds **algorithm, salt, and cost parameters**, enabling the library to verify passwords without storing plaintext. `credential_version` and `session_version` are application-managed fields, **not Argon2id parameters**.

### On password change

1. Verify the request comes from a fully verified account owner: e.g., valid session plus reauthentication with current password, passkey, or MFA per policy.
2. Validate the new password against policy: sufficient length, absent from common/breached password lists; avoid arbitrary scheduled rotation without security justification.
3. Call the password hashing library to produce a **new hash with a fresh random salt** and appropriate cost.
4. Inside a credential update transaction, replace the old `password_hash`, set state to `ACTIVE`, and increment the credential version.
5. Revoke sessions/tokens per policy, notify the change over a trusted channel, and never send the new password in email.

Once the record is updated and authentication reads only current state, the old password can no longer mint new sessions. If the system uses lagged read replicas or authentication caches, design a **consistent read path** so the old hash is not still accepted during propagation lag.

### When reset is mandatory

In high-risk scenarios, do not let someone holding the old password log in merely to change it. Transition to `RESET_REQUIRED`, revoke sessions, and require **independent verification through the recovery flow**. The old hash can be cleared from the active login record once no longer needed; retaining it for audit purposes requires justification, tight access controls, and an explicit retention policy.

### When disabling the password method

Once an account has enrolled and verified a passkey/SSO or other approved login method, the system can move `password_state` to `DISABLED`. When there is no longer a need to keep the password hash, remove it from active authentication data. Never auto-enable the password method simply because someone submitted a previously valid password.

## 5. Do not confuse "rehashing" with "password revocation"

**Rehashing** generates a new hash record, typically when raising computational cost or upgrading algorithms. If the user keeps using **the same password**, rehashing produces a different hash string (due to the new salt/algorithm/parameters), yet **the password remains valid**.

| Operation | Changes hash string? | Can old password still log in? |
| --- | --- | --- |
| Compute new hash with a different salt while **keeping the same password** | Yes | **Yes** |
| Upgrade bcrypt to Argon2id while **keeping the same password** | Yes | **Yes** |
| Set a new password **different from the old password** | Yes | **No**, if the record is replaced and all old verification paths are blocked |
| Transition to `RESET_REQUIRED` | May or may not | **No**, because the authentication gate rejects this state |
| Transition to `DISABLED` | May delete hash | **No**, because the login method is turned off |

This distinction matters during incident response. If an attacker knows the current password, raising Argon2id parameters or changing the salt **does not make that secret safe again**. You must switch to a new password or disable password login.

## 6. Secure password change flow

```mermaid
sequenceDiagram
    actor U as User
    participant A as Application
    participant H as Password hashing library
    participant D as Database
    participant S as Session manager
    U->>A: Request password change (with reauthentication)
    A->>D: Read current state and version
    A->>A: Check authorization and new password policy
    A->>H: Hash new password with random salt
    H-->>A: New hash (with parameters and salt)
    A->>D: Transaction: replace hash, bump version
    D-->>A: Updated
    A->>S: Revoke sessions/tokens per policy
    A-->>U: Confirm password change and send security notice
```

Critical change requests must be enforced on the **server**. Never rely on hiding a UI button, a browser flag, or a stale JWT asserting the account is still `ACTIVE`.

Key design decisions:

- **Reauthenticate** before sensitive operations, especially when a session is long-lived. Checking the old password alone may be insufficient if compromise is suspected; require another verification channel commensurate with risk.
- **Prevent reuse** of the old password if policy requires; verify the candidate new password against the current hash to block duplicates. Never store plaintext; if keeping hash history, enforce clear purpose, bounds, and commensurate protections.
- **Atomic updates**: check version numbers and let at most one update win if two change/reset requests run concurrently.
- **Session revocation**: define explicit policy for the current session, other devices, refresh tokens, and sessions minted mid-change.
- **Observability and notice**: log success/failure events without writing passwords, reset tokens, cookies, or sensitive info to logs.

## 7. Example implementation of state checks and blocking invalidated passwords

The example below illustrates two control points: **checking credential state before verifying the password** and **updating credentials inside a transaction**. Code is simplified for learning; `db.*`, `sessions.*`, and `authorize_*` represent hypothetical application interfaces.

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError

hasher = PasswordHasher()


def check_password_credential(user, submitted_password: str) -> bool:
    # Session creation must also check the current version at issuance
    # time to avoid logging in with freshly invalidated credentials.
    if user.password_state != "ACTIVE" or not user.password_hash:
        return False
    try:
        return hasher.verify(user.password_hash, submitted_password)
    except (VerificationError, InvalidHashError):
        return False


def require_password_reset(actor, user_id: str) -> None:
    authorize_security_action(actor, user_id)
    with db.transaction() as tx:
        user = tx.get_user_for_update(user_id)
        if user.password_state == "DISABLED":
            return  # Do not re-enable a disabled method.
        tx.update_password_credential(
            user_id=user_id,
            password_state="RESET_REQUIRED",
            password_hash=None,
            credential_version=user.credential_version + 1,
            session_version=user.session_version + 1,
        )
        tx.revoke_refresh_tokens(user_id)
    # To revoke access tokens immediately, APIs must check
    # session_version/denylist or use server-side session state.
    sessions.propagate_revocation(user_id)
```

This is **pseudocode**: exact API names and error handling vary by library and database engine. Production applications must prevent session issuance from interleaving between verification and invalidation in a way that grants access from an old hash; one approach is checking `session_version` at both issuance and session use, combined with proper synchronization.

Illustrative data-level revocation using row locking:

```sql
BEGIN;
SELECT password_state, credential_version, session_version
FROM users WHERE id = :user_id FOR UPDATE;

UPDATE users
SET password_state = 'RESET_REQUIRED',
    password_hash = NULL,
    credential_version = credential_version + 1,
    session_version = session_version + 1,
    credential_updated_at = CURRENT_TIMESTAMP
WHERE id = :user_id AND password_state = 'ACTIVE';

-- Revoke active refresh tokens and reset tokens in the same
-- transaction or via a reliable synchronization mechanism.
UPDATE refresh_tokens SET revoked_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id AND revoked_at IS NULL;

COMMIT;
```

**Note:** This SQL is illustrative, not drop-in production code. Verify affected row counts and before/after states, handle retries, audit events, cache coherence, and avoid reporting success if the transaction fails to update credentials. Never claim server-unchecked self-contained JWT access tokens are revoked prior to expiration.

## 8. Resetting a password without knowing the old password

A system must support recovery **without exposing the original password**. With proper password hashing, the server cannot resend a forgotten password either; instead, the user sets a **new password** after proving account control through an appropriate process.

Reference flow:

1. The user submits a "Forgot password" request. The system returns a generic notice such as "If an account exists, instructions will be sent" to curb account enumeration.
2. After anti-abuse checks, the system creates a recovery token using a cryptographic random source (e.g., **32 random bytes**), single-use, short-lived, and **bound to the account and reset purpose**.
3. Store only the **token digest** server-side along with expiration, usage state, and account identifier; send the raw token over an appropriate recovery channel. Never log tokens or send them to analytics.
4. When the user visits the recovery link, the server validates token expiration/unused state and any risk-based verification steps.
5. In **one atomic transaction**, mark the token consumed, replace the password hash with the new value (fresh salt), set `password_state = ACTIVE`, increment credential version, and revoke related tokens.
6. Notify of the password reset over a trusted channel; let the user report if they did not initiate it.

```mermaid
flowchart TD
    A["Forgot password request"] --> B["Generate single-use random token"]
    B --> C["Store digest + expiration + account"]
    C --> D["Send recovery link"]
    D --> E["Check token and verification rules"]
    E --> F{"Token valid and unused?"}
    F -->|"No"| G["Reject / restart recovery flow"]
    F -->|"Yes"| H["Hash new password with fresh salt"]
    H --> I["Transaction: consume token, update hash and state, bump version"]
    I --> J["Revoke sessions per policy, send notice"]
```

### Why can SHA-256 be stored for reset tokens but not for passwords?

Reset tokens are generated **randomly with very high entropy**, such as 256 bits, leaving no small dictionary for attackers to search. Storing `SHA256(token)` to match incoming tokens can be suitable; HMAC with a server key can be used if required by design. By contrast, human-chosen passwords are often guessable and require **Argon2id, scrypt, bcrypt, or PBKDF2** with appropriate cost.

Protect recovery links with HTTPS, prevent token leaks via analytics URLs, referrers, or logs, rate-limit token issuance and attempts, and apply stronger verification for high-risk accounts. Email possession is not absolute proof of identity: if email is also compromised, recovery flows must consider MFA, passkeys, backup codes, or controlled support channels.

## 9. Password revocation does not equal session revocation

After login, servers typically issue **session cookies**, **access tokens**, or **refresh tokens**. These values prove an authenticated session; they **do not require the old password on every request**. Replacing only `password_hash` allows someone holding a stolen session to continue accessing the account.

| Component | Action needed after a security event |
| --- | --- |
| Password hash | Replace with new password hash or disable password method |
| Server-side sessions | Delete or mark sessions slated for revocation as invalid |
| Refresh tokens | Revoke in token store alongside token rotation policies |
| Self-contained access tokens (JWT) | Revoked immediately only if APIs check version/denylist/introspection; otherwise valid until expiry |
| Sessions on other devices | Display and revoke via a "sign out of all devices" policy |
| Old password reset tokens | Invalidate used, expired, or superseded reset tokens |
| Independent API keys or grants | Evaluate separately; not automatically revoked by a password change |

One design pattern stores `session_version` on the account and embeds it in each session/token. When a password changes due to an incident, increment the version; at protected access points, compare the session's version against the current version. This requires a **server-side validation path**; embedding a version in a JWT without checking it achieves nothing.

Not every password change must kill the current session: some apps retain the current session after reauthentication. However, for suspected compromise, prioritize revoking **all at-risk sessions**, including the current one, and require re-authentication with new credentials.

## 10. Handling race conditions, replicas, and partial failures

Consider two nearly simultaneous requests:

```text
T0: Session X reads the old hash and verifies the old password successfully.
T1: Account owner invalidates the password.
T2: Session X attempts to mint a session using the verification result from T0.
```

If the system only checks the password at T0 and issues a session at T2, the revoked password can still create a new session. **Re-check state/version at session issuance** or use synchronization/locking ensuring stale verification results cannot grant new access. Similarly, password change/reset APIs must resolve concurrent updates via transactions and version checks.

Pay special attention to:

- **Caches and replicas:** avoid reading stale password hashes or states from lagged replicas; read from a source with the consistency required for authentication decisions.
- **Partial success:** if the hash changes yet session revocation fails, use reliable synchronization such as a transactional outbox, retry jobs, or per-request version validation on sensitive actions.
- **Restores/replay:** old backups must not reactivate invalidated hashes upon system restoration; versions and revocation states must be reconciled consistently.
- **Idempotency:** repeated revocation requests must never inadvertently re-enable states or downgrade versions.
- **No shortcuts:** legacy APIs, alternate login portals, or "fallback" paths must never keep verifying old hashes after a state change.

## 11. What if password hashes were already stolen?

Invalidating a database record **does not erase the copy an attacker already extracted**. They can still run offline guessing against the old hash, especially if it used raw SHA-256/MD5, lacked salts, or used dedicated algorithms with overly low cost.

If an incident involves passwords:

1. Determine exposure scope: algorithm, salt, cost, affected accounts, timeframe, and whether secret keys/peppers or session data were exposed.
2. Block suspected passwords via `RESET_REQUIRED` or a mandatory reset flow while revoking at-risk sessions/tokens.
3. Require users to set **new passwords**, not merely rehash exposed ones; block reuse of weak or breached passwords.
4. Notify users and advise changing passwords on other services if they reused that password.
5. Remediate the leak vector, tighten data access controls, monitoring, and hashing parameters.

Random salts defeat precomputed lookup/rainbow tables; Argon2id or dedicated KDFs make offline guessing resource-intensive. Yet **no technical measure can make an already-compromised old password secret again**.

## 12. Common misconceptions

**"Deleting the hash from the database logs out every device."** False. Already-issued cookies, sessions, JWTs, or refresh tokens may remain active.

**"Raising Argon2id cost invalidates the old password."** False. Without changing the underlying secret, users can still log in with the same prior password.

**"After setting `RESET_REQUIRED`, still let users log in with the old password to change it."** Dangerous in password-leak scenarios. Recovery flows need proper verification rather than relying solely on the revoked password.

**"Email the current password back to the user."** Impossible when properly storing hashes, and exposes secrets. Systems must provide a **reset** flow.

**"Delete the password permanently after several wrong login attempts."** Can create denial-of-service opportunities against legitimate users. Rate limiting, delays, and step-up verification are usually more suitable.

**"Updating the primary database means replicas are instantly right."** False if authentication reads caches or lagged replicas; authorization decisions need commensurate consistency.

## 13. Pre-production checklist

- [ ] Clearly separate credential state (`ACTIVE`, `RESET_REQUIRED`, `DISABLED`), account state, and session state.
- [ ] Enforce authorization and appropriate reauthentication before sensitive changes; preserve recovery paths when disabling password login.
- [ ] Generate new password hashes with a dedicated library, fresh salts, and benchmarked cost parameters; never store plaintext.
- [ ] Permit password login only when `ACTIVE`, a valid hash exists, and current login permissions apply.
- [ ] Prevent in-flight old-hash verification requests from creating sessions after credentials are invalidated.
- [ ] Update credential versions transactionally, handling concurrent races and lagged read replicas.
- [ ] Revoke sessions, refresh tokens, JWTs, and recovery tokens per policy; define clearly when revocation takes effect.
- [ ] Reset tokens are sufficiently random, single-use, expiring, stored as digests, and excluded from logs.
- [ ] Write audit logs with timestamps, actors/components, and outcomes without leaking passwords/tokens.
- [ ] Maintain an incident response plan if old hashes are stolen, including notifications and preventing reuse of exposed secrets.

## 14. Self-check questions

1. **After raising Argon2id cost and rehashing the same password, is the old password invalidated?** No. Rehashing changes the stored string, yet still verifies the exact same secret.
2. **Why should password reset never resend the old password?** Because the system holds no plaintext and cannot decrypt hashes; the proper flow verifies access authority and sets a new password.
3. **How does `RESET_REQUIRED` differ from `DISABLED`?** The first requires recovery before using password login again; the second disables password login completely until re-enabled through a valid process.
4. **Why can unauthorized access persist after a password change?** Because previously issued sessions or tokens may remain valid if the system fails to revoke or check versions.
5. **Is using SHA-256 for reset tokens always wrong because SHA-256 is fast?** No. High-entropy random tokens differ from user-chosen passwords; storing a token digest can be appropriate, while passwords require dedicated password hashing.
6. **Does deleting an old hash invalidate a stolen hash copy?** No. That copy can still be guessed offline; password rotation, incident response, and reuse risk must be addressed.

**Takeaway:** Password invalidation is the decision to **stop accepting an old secret**, enforced consistently across every authentication path. Good design pairs dedicated password hashes, salts, and cost parameters with credential states, transactional updates, secure recovery, session revocation, and incident response.
