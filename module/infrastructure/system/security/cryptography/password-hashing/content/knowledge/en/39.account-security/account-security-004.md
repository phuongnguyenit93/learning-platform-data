# Credential rotation: replacing authentication credentials safely

An organization discovers that passwords for a group of users may have been exposed. Operations needs to rotate credentials, revoke active sessions, update the pepper key, and ensure legitimate users regain access safely. Simply running an SQL query to swap hash strings or forcing everyone to change passwords immediately without a plan can corrupt verifiers, lock out accounts by mistake, or open an easily hijacked reset flow.

**Credential rotation** is the process of replacing an authentication credential or secret used to prove identity, bounding how long the old credential remains valid, and controlling transitions across versions. In password hashing systems, one must clearly distinguish **password change**, **verifier rehash**, **pepper rotation**, **session/refresh token rotation**, **API key rotation**, and **data encryption key rotation**. They are related, yet they are not the same operation.

The **Security Cryptography Password Hashing** module covers storing and verifying passwords securely against offline guessing; distinguishing password hashing from general-purpose encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salting, work factors, hash upgrades, and securing login flows. The **“Credential rotation”** lesson belongs to the **Account security** chapter and focuses on replacing credentials in a controlled manner while preserving verification capability, session management, and account recovery.

Core principle: **you cannot turn a one-way password hash into a new verifier for the same password without having the original password again**. Use rehash-on-login when the user supplies a valid password, or authenticated recovery to set a new password. For peppers and tokens, maintain dedicated plans for key versions, overlap windows, revocation, auditing, and rollback.

## 1. What is a credential?

A credential is data or an authenticator used to prove a principal has access rights. In a system with password authentication, multiple credential types can coexist:

| Credential | Role | Examples | Common storage/management |
| --- | --- | --- | --- |
| **Password** | Secret the user knows | Passphrase | Never store plaintext; store a password verifier via KDF |
| **Password verifier** | Data to verify candidate passwords | Argon2id PHC string, bcrypt string | Credential DB, self-describing salt/cost |
| **Pepper** | Additional secret outside DB | HMAC key in KMS/HSM | Secret manager/HSM, versioned by key ID |
| **Session token** | Proves an authenticated session | Opaque cookie token | Random token; usually store digest/hash for lookup |
| **Refresh token** | Mints new access tokens | Opaque refresh token | Rotate on use, detect reuse, revoke family |
| **API key** | Allows apps/services to call APIs | Secret key with prefix and secret | Store digest, scope, owner, expiration, and status |
| **MFA factor** | Additional authentication factor | TOTP seed, passkey credential | Store and protect per protocol; never embed in password hash |
| **Data encryption key** | Protects data at rest/in transit | DEK/KEK | KMS/HSM, key hierarchy, and dedicated rotation flow |

**A password verifier is not a password**, and a session token is not a password hash. Applying the same rotation mechanism to every credential type leads to mistakes like “rehashing session tokens with Argon2id” or “rotating a pepper by editing a prefix in PHC.”

## 2. Distinguishing rotation operations

| Operation | What changes? | Plaintext password needed? | Impact on sessions |
| --- | --- | --- | --- |
| **Password change** | User picks a new password; new verifier created | New password required; usually verifies current password or step-up | Usually increments credential version and revokes sessions per policy |
| **Password reset** | Resets password after recovery | Old password not needed; requires verified recovery authority | Usually revokes sessions and old reset tokens |
| **Verifier rehash** | Same password, new algorithm/cost/salt | **Yes**, usually from a valid login | Can keep current session if policy allows; needs CAS/version |
| **Pepper rotation** | Replaces supplemental secret key | Depends on how pepper is applied; many designs need password at verify/reset | Does not necessarily alter sessions unless key was exposed |
| **Session rotation** | Replaces session ID/token | No password needed if session is valid | Old token invalidated or transitioned |
| **Refresh token rotation** | Issues new token on every use | No password needed per refresh | Old token marked consumed; reuse can revoke entire family |
| **API key rotation** | Issues new key, overlaps, then revokes old key | No | Affects clients/services using the API key |
| **Encryption key rotation** | Replaces data encryption keys | Not necessarily | Does not directly alter password verifiers or sessions |

### Three concepts that must not be conflated

1. **Rehashing** does not change the user's password. It updates the verifier representation of the same password after the application verifies it successfully.
2. **Password change/reset** replaces the secret the user uses to log in.
3. **Pepper rotation** replaces a supplemental system key. Whether it can be rotated without users logging in depends on the specific pepper construction; never assume it is always possible.

## 3. When should users be asked to change passwords?

Do not force users to change passwords on an arbitrary schedule without specific evidence or risk requirements. Frequent forced rotation encourages predictable passwords, sequential digits, or reusing old secrets.

Valid grounds for requiring a password change:

- Credible evidence or suspicion that the password was exposed.
- Credential stuffing or related unauthorized login detected.
- A system stored passwords improperly and needs risk remediation.
- A user reports password exposure or compromise of a device/recovery channel.
- Regulatory/approved policy requirements for a specific cohort.
- An account uses a legacy verifier that is too weak and reaches end-of-support.

**Increasing a work factor or switching libraries does not automatically require users to change passwords.** When a user successfully logs in with their current password, the app can rehash the verifier from that candidate. If the password was already exposed, rehashing only protects the new record better; it **does not make an adversary-known secret secret again**. In that case, change the password and evaluate session revocation.

## 4. Password change: changing passwords while signed in

A password change flow typically requires re-verifying the user before replacing credentials. For MFA-enabled accounts, policy may require **step-up authentication** or additional factor verification.

A typical workflow:

1. User submits a password change request over HTTPS.
2. Verify valid session, CSRF protection, and account status.
3. Require current password or step-up/MFA per policy.
4. Validate the new password against length rules, breached-password blocklists, and byte limits.
5. Create a new verifier using Argon2id or an approved password KDF with a fresh CSPRNG salt.
6. Within a transaction, update the verifier and increment `credential_version`.
7. Revoke or rotate sessions per policy; log an audit event without secrets.
8. Notify via a verified contact channel; never send the new password.

### Do not leak passwords during the change flow

- Do not put old/new passwords in logs, traces, analytics, or error reports.
- Do not push passwords onto a queue to be hashed later.
- Do not send the new password in emails or notification messages.
- Do not silently trim, lowercase, strip accents, or truncate passwords.
- Do not use the new password as a session token or reset token.
- Do not temporarily store passwords in a distributed cache for another worker to process.

**Password change must be atomic at the credential layer**: if updating the verifier succeeds while incrementing version or revoking state fails, the system can be left inconsistent. Use transactions and an outbox mechanism for dependent tasks where appropriate.

## 5. Password reset: recovery is an authentication path

Password reset is for users who no longer remember their current password or must replace it after an incident. It is not simply an email form that immediately lets anyone change the password.

A secure reset flow typically includes:

1. User requests recovery.
2. API returns a generic message without revealing whether the email/account exists.
3. System generates a high-entropy reset token via CSPRNG, bound to the account and purpose.
4. Store the token digest instead of the plaintext token; set a short TTL, single-use, and revocation state.
5. Deliver the link to a verified recovery channel; pin domain and route, use HTTPS.
6. GET renders the page only; never consume the token on GET because email scanners may prefetch links automatically.
7. POST validates the token, checks expiry, status, account, and new password.
8. Inside a transaction, update the verifier, increment `credential_version`, mark the token consumed, and emit a session revocation event.
9. Revoke other reset tokens and old sessions per policy; send a security change notice.

**Reset tokens are bearer credentials**: anyone holding a valid token can use it. Never put tokens in logs, referrers, analytics, traces, or URLs forwarded to third-party domains. If a token appears in a URL, configure `Referrer-Policy`, load no third-party assets on the reset page, and exchange the token safely for a narrowly scoped reset session.

### Do not drop MFA merely because a user forgot their password

If an account has MFA, recovery must account for lost MFA factors too. A single recovery email does not inherently provide assurance equal to password + MFA. Recovery design needs separate audited flows for lost devices, backup codes, identity verification, or manual support.

## 6. Password hashing cannot rotate itself offline

Suppose the old verifier is:

\[
V_{\mathrm{old}}=\operatorname{bcrypt}(P,s_{\mathrm{old}},c_{\mathrm{old}}).
\]

The target is the new verifier:

\[
V_{\mathrm{new}}=\operatorname{Argon2id}(P,s_{\mathrm{new}},m,t,p).
\]

If the system has only `V_old`, salt, and cost, **it cannot produce a canonical `V_new` of the same password via any general transformation**. Password hashing is designed as a one-way function; the database does not store passwords to read back.

### Two valid upgrade paths

| Path | Requirement | Outcome |
| --- | --- | --- |
| **Rehash-on-login** | User enters password and old verifier verifies successfully | Hash the same password with new algorithm/cost and new salt |
| **Password reset** | User completes recovery and chooses a new password | Hash the new password under current policy |

Never:

- Swap a bcrypt prefix for Argon2id.
- Edit cost numbers inside a PHC string while keeping the old digest.
- Pass an old hash into Argon2id and claim it is a standard verifier of the original password.
- Brute-force all user passwords to recover plaintexts for migration.
- Rehash when a candidate password did not match.

### Hash-of-hash is a different scheme

Computing `Argon2id(old_verifier)` is technically possible, but it creates a different verifier structure. Verification must compute the legacy hash of the candidate first and then verify the outer layer. This still depends on legacy algorithms, legacy formats, and legacy semantics; any legacy dump stolen prior to wrapping can still be cracked at the old cost.

**Do not use hash-of-hash as the default rotation strategy.** Rehash-on-login and forced resets are easier to explain, test, and retire legacy support from.

## 7. Rehash-on-login: upgrading without changing passwords

When a user enters the right password, the application holds the candidate inside a protected request. This is when a new verifier can be generated:

```mermaid
flowchart TD
    A[Receive password candidate over TLS] --> B[Read verifier and credential version]
    B --> C[Validate format/cost allowlist]
    C --> D[Verify using stored scheme and parameters]
    D --> E{Password matched?}
    E -->|No| F[Generic AUTH_FAILED]
    E -->|Yes| G{Rehash needed and allowed?}
    G -->|No| H[MFA and session policy]
    G -->|Yes| I[Hash candidate with new policy, fresh salt]
    I --> J[CAS update verifier/version]
    J --> K{CAS succeeded?}
    K -->|Yes| H
    K -->|No| L[Stale credential; reload and handle]
```

Key steps:

1. Read the verifier from the database and identify its scheme via an allowlist.
2. Check size, cost, memory, and version bounds before running the KDF.
3. Verify the candidate password using the **exact legacy algorithm, salt, cost, and input policy**.
4. Only after verification succeeds, evaluate `needs_rehash`.
5. Generate a new verifier from the verified candidate under current policy.
6. Update via CAS/version to avoid overwriting a concurrent password change/reset.
7. Complete MFA and account state checks before issuing a session.

### Do not use `check_needs_rehash()` as a downgrade command

A `check_needs_rehash()` API can return true whenever a verifier differs from the current writer configuration. If configuration was rolled back from Argon2id 128 MiB to 64 MiB, a 128 MiB hash might look “different from config” and get rehashed downward.

Separate:

- **Format/cost differs from writer:** informational only.
- **Verifier weaker than approved baseline:** eligible for upgrade.
- **Verifier stronger than writer due to rollback:** never automatically downgrade cost.
- **Unsupported algorithm/version or corrupted record:** handle as unavailable/recovery, never fail open.

No single simple comparison covers all combinations of Argon2id `m/t/p`, scrypt `N/r/p`, bcrypt cost, and PBKDF2 iterations. Upgrade policies require reviewing specific profiles.

## 8. Pepper rotation: key rotation differs from rehashing

Salts and peppers serve different roles:

| Component | Salt | Pepper |
| --- | --- | --- |
| Nature | Unique random value per verifier | Shared or scoped secret keyed by version |
| Where stored | Alongside verifier/metadata in DB | Separate from DB, e.g. secret manager/HSM |
| Purpose | Prevents duplicate hashes and defeats simple precomputed tables | Adds a defense layer if only the database is exposed |
| Must stay secret? | No | Yes |
| Rotation | Fresh salt whenever creating a new verifier | Dedicated key rotation process, construction-dependent |

### Where is a pepper applied?

A design may apply HMAC with a pepper before the password KDF, or apply an HMAC protecting the output after the KDF. These constructions are **not equivalent** and have different rotation properties.

- If the pepper is applied **before the KDF** to transform the password input, rotating to a new pepper normally requires the candidate password to recompute. Keep old keys verify-only during an overlap window and rehash on login/reset.
- If a MAC is applied on the **outer layer** and an intermediate value is stored to verify, MAC recomputation properties differ; this is a custom format requiring assessment of storing intermediates and the threat model.
- If data at rest is merely encrypted with DEK/KEK, that is encryption key rotation; it does not directly change the password KDF.

**Never assume every pepper can be rotated offline.** Before selecting a construction, document inputs/outputs, key IDs, encodings, legacy verification, key replacement, and behavior when KMS is unreachable.

### Dual-read, single-write

A pepper rotation procedure typically has these phases:

1. Provision a new key version in KMS/HSM and verify access permissions.
2. Deploy code capable of **reading/verifying** credentials under both old and new keys via `pepper_key_id`.
3. Switch all new verifier creation to the new key.
4. When users log in validly, verify under the old key and regenerate the verifier under the new key if the construction permits.
5. Track how many credentials still rely on the old key.
6. Once no records depend on the old key or recovery has handled stragglers, retire the old key per procedure.

Never let clients supply `pepper_key_id`. Key IDs are controlled server-side metadata—not secrets, yet never trusted from client input.

### KMS unavailable

If the required pepper cannot be accessed:

- Do not skip the pepper and attempt a weaker verification.
- Do not write a new unpeppered verifier when policy requires a pepper.
- Do not count KMS failures as password mismatches.
- Return a service-unable-to-verify state, monitor, and restore dependencies.
- Fall back to recovery only via verified procedures if necessary.

## 9. Session rotation and session revocation

After a password change/reset, the next question is: **do previously logged-in sessions remain valid?**

A system can:

- Revoke all sessions for the account.
- Keep the current session after step-up, while revoking all other sessions.
- Increment `credential_version` or `session_epoch` and require sessions to verify the version.
- Rotate the session ID after re-authentication to prevent session fixation.
- Revoke refresh token families and require fresh login.

The choice depends on incident severity, session types, devices, and UX. If password compromise is suspected, consider **revoking all sessions and refresh tokens**; changing the password while leaving old bearer tokens valid can be insufficient.

### Session tokens are not password verifiers

Session tokens are typically high-entropy random values, not user-chosen passwords. Storing a token digest for matching incoming requests is usually sufficient; running memory-heavy Argon2id on every token lookup is unnecessary if tokens have sufficient entropy and appropriate mechanisms are used.

Never log cookies or `Authorization` headers. Never use trace IDs, request IDs, or account IDs as session secrets.

### Credential version

A schema may include:

| Field | Meaning |
| --- | --- |
| `credential_version` | Incremented when password/verifier changes |
| `session_epoch` | Incremented when bulk session invalidation is needed |
| `password_changed_at` | Timestamp of password change/reset |
| `pepper_key_id` | Pepper version needed for verification, if applicable |

Sessions can record the version at issuance and verify it against the current version as needed. Checking on every request vs. using a TTL-bounded cache is a trade-off between performance and revocation latency; define this in the threat model.

## 10. Refresh token rotation and reuse detection

Refresh tokens outlive access tokens and can mint new access tokens. If stolen, an attacker can maintain persistent access.

A rotation pattern:

1. Client sends the current refresh token.
2. Server verifies the token and token family state.
3. Server issues a new refresh token and stores the new token's digest.
4. Marks the old token consumed/revoked within the same transaction.
5. If an already-used token is presented again, treat it as possible replay; revoke the entire family and require re-authentication per policy.

**Do not simply delete the old token after minting a new one without retaining reuse state** if the system needs replay detection. Token family, grace period, and retry handling must prevent legitimate network retries from falsely locking out users.

Refresh token rotation applies to bearer tokens; do not apply Argon2id password hashing to random tokens as if they were human passwords.

## 11. API key rotation for services and integrations

API keys are typically used by apps, jobs, or partners. A rotation workflow must avoid downtime:

1. Create a new key bound to the same required owner/scope.
2. Deliver the new key via an appropriate secret delivery channel.
3. Migrate clients to the new key; monitor usage via non-secret key IDs.
4. Confirm legitimate traffic is using the new key.
5. Revoke the old key after the approved overlap window.
6. If the old key was exposed, shorten overlap or revoke immediately and run incident response.

Store an API key digest if the token is randomly generated with high entropy; display the secret only once per policy. A non-secret prefix can be used for record routing. Never write keys to logs, traces, or source code.

API key rotation does not automatically rotate user password verifiers. The two credential systems require separate inventories, owners, expirations, and audits.

## 12. Incident procedure: compromised credentials

When signs indicate a password, pepper, or token leak, determine **which credential types are affected** before choosing actions:

| Situation | Potentially required actions |
| --- | --- |
| Plaintext password exposed | Force password change; check reuse; revoke sessions/tokens; notify per policy |
| Password DB dump exposed | Assess algorithm/cost and cracking exposure, require password changes by risk; secure backups; monitor account takeover |
| Pepper exposed while DB status unclear | Check key scope, dependent verifiers, rotate key, require password reset/rehash depending on construction |
| Session cookie/token exposed | Revoke session/token family, rotate sessions, investigate usage requests |
| Refresh token replayed | Revoke token family, require re-authentication and inspect devices |
| API key exposed | Revoke key, issue new key, restrict scope, and audit usage |
| KMS/HSM compromise | Trigger key management incident, identify dependent key versions/data, and execute recovery plan |

### Response steps

1. **Confirm signal and scope:** secret type, systems, timeline, affected accounts, key versions, and data copies.
2. **Containment:** disable compromised tokens/keys, block abuse sources, restrict access to credential stores.
3. **Preserve evidence:** secure audit logs and telemetry; do not create extra copies of passwords/verifiers.
4. **Rotate/recover:** execute password change/reset, pepper rotation, or session/API token revocation of the proper kind.
5. **Invalidate:** increment session epoch/credential version per policy, revoke old tokens.
6. **Notify:** alert via verified channels without sending new secrets in notices.
7. **Monitor:** watch for unusual logins, reset requests, refresh token reuse, and KDF errors.
8. **Review:** identify root cause, fix controls, and inspect backups/replicas that may still hold stale data.

**Rehashing password verifiers does not solve every credential leak.** If an adversary already knows the plaintext password, a new verifier of the same password will not block them from logging in. If tokens were stolen, changing the password without revoking tokens can leave the attacker logged in.

## 13. Database transactions and concurrency during rotation

A password change often updates multiple pieces of state:

- new verifier;
- credential version;
- password changed timestamp;
- reset token state;
- session epoch/revoke event;
- audit/outbox event.

If updated non-atomically step by step, partial states can occur—for instance, the new password is saved while the reset token remains usable, or the session revocation event fails while the system reports success.

### Illustrative CAS SQL

```sql
-- PostgreSQL pseudocode: new_verifier was already computed after
-- validating the new password and verifying authorization to rotate credentials.
BEGIN;

UPDATE local_password_credentials
SET password_verifier = :new_verifier,
    credential_version = credential_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :observed_version;

-- Application must verify exactly 1 row was updated.
-- If 0 rows: ROLLBACK and handle stale credential.

UPDATE password_reset_tokens
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_id = :token_id
  AND account_id = :account_id
  AND consumed_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP;

-- Confirm exactly 1 token consumed before COMMIT.
-- Write outbox event so workers revoke sessions post-commit.
INSERT INTO security_outbox(event_type, account_id, created_at)
VALUES ('credential.rotated', :account_id, CURRENT_TIMESTAMP);

COMMIT;
```

This is **pseudocode**: adjust schema, isolation level, and row-count checks for your real database. Never hold transactions open while running Argon2id; compute the KDF outside the transaction, then use a short CAS/transaction to persist results.

### Concurrent rehash-on-login and reset

Scenario:

1. Request A reads the old verifier and verifies the password validly.
2. Request B completes a reset with a new password and increments `credential_version`.
3. Request A finishes hashing the old password.
4. A updates unconditionally and overwrites B.

CAS prevents A from overwriting B. If CAS fails, **never issue a session based on the stale credential**. Reload state and verify per policy or ask to retry.

### Transactional outbox

If session revocation occurs in another service, one DB transaction cannot span every service. A transactional outbox can record `credential.rotated` in the same transaction that updates the verifier; workers then execute revocations idempotently. Ensure retries, dead-letter handling, auditing, and time bounds so old sessions do not stay valid unexpectedly long.

## 14. Python: rehash-on-login with Argon2id and CAS contract

The example below demonstrates:

- Verifying the stored verifier.
- Rehashing only after the password matches.
- Generating a new verifier from the candidate with a fresh salt.
- Using a CAS callback for conditional updates.
- Distinguishing mismatch, unavailable, and credential stale.

This is educational code, not a complete production endpoint. It illustrates Argon2id-to-Argon2id only; legacy bcrypt/PBKDF2/scrypt must be handled with their respective libraries and formats.

```python
from dataclasses import dataclass
from enum import Enum
import re
from typing import Callable

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    HashingError,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class LoginStatus(str, Enum):
    PASSWORD_MATCH_PENDING_MFA = "password_match_pending_mfa"
    MISMATCH = "mismatch"
    UNAVAILABLE = "unavailable"
    CREDENTIAL_STALE = "credential_stale"


@dataclass(frozen=True)
class Credential:
    account_id: str
    verifier: str
    version: int


@dataclass(frozen=True)
class LoginResult:
    status: LoginStatus
    credential_version: int | None = None


old_policy = PasswordHasher(
    type=Type.ID,
    memory_cost=32768,  # KiB: example profile
    time_cost=2,
    parallelism=1,
)

current_policy = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: example profile; must benchmark
    time_cost=3,
    parallelism=1,
)

# Callback contract: update only if account, version, and verifier
# still match the read record; operation must be atomic in DB.
CasUpdate = Callable[[Credential, str], bool]

# Illustrative parser accepting only approved Argon2id profiles.
# Production requires a validated PHC parser and cost/resource caps.
PHC_PATTERN = re.compile(
    r"\$argon2id\$v=19\$m=(\d+),t=(\d+),p=(\d+)"
    r"\$[A-Za-z0-9+/]{22}\$[A-Za-z0-9+/]{43}"
)
APPROVED_PROFILES = {
    (32768, 2, 1),
    (65536, 3, 1),
    (131072, 3, 1),
}


def parse_profile(verifier: str) -> tuple[int, int, int]:
    if not isinstance(verifier, str) or len(verifier) > 180:
        raise ValueError("Invalid verifier size")
    match = PHC_PATTERN.fullmatch(verifier)
    if match is None:
        raise ValueError("Unsupported PHC format")
    profile = tuple(map(int, match.groups()))
    if profile not in APPROVED_PROFILES:
        raise ValueError("Unapproved KDF profile")
    return profile


def verify_and_rehash(
    candidate: str,
    row: Credential,
    cas_update: CasUpdate,
) -> LoginResult:
    if not isinstance(candidate, str):
        return LoginResult(LoginStatus.UNAVAILABLE)

    # Validate format/cost before KDF; admission control and input
    # byte caps must still be enforced at the service layer.
    try:
        stored_profile = parse_profile(row.verifier)
    except ValueError:
        return LoginResult(LoginStatus.UNAVAILABLE)

    try:
        matched = old_policy.verify(row.verifier, candidate)
    except VerifyMismatchError:
        return LoginResult(LoginStatus.MISMATCH)
    except (InvalidHashError, VerificationError, ValueError, MemoryError):
        return LoginResult(LoginStatus.UNAVAILABLE)

    if not matched:
        return LoginResult(LoginStatus.MISMATCH)

    try:
        # Example upgrades only a specific legacy profile to baseline.
        # Baseline hashes stay unchanged; stronger canary hashes are not downgraded.
        needs_upgrade = stored_profile == (32768, 2, 1)
        if not needs_upgrade:
            return LoginResult(
                LoginStatus.PASSWORD_MATCH_PENDING_MFA,
                row.version,
            )
        replacement = current_policy.hash(candidate)
    except (HashingError, InvalidHashError, VerificationError,
            ValueError, MemoryError):
        return LoginResult(LoginStatus.UNAVAILABLE)

    if not cas_update(row, replacement):
        return LoginResult(LoginStatus.CREDENTIAL_STALE)

    # Password step only. Service must still verify MFA,
    # account state, and session policy before granting access.
    return LoginResult(
        LoginStatus.PASSWORD_MATCH_PENDING_MFA,
        row.version + 1,
    )
```

### Limitations and adjustments before production

- The example does not handle multiple legacy algorithms. Dispatch by scheme/version from server-side records and an allowlist.
- `old_policy.verify()` uses parameters encoded in the verifier, yet **record input must still be bounded before the KDF** to prevent memory exhaustion.
- `check_needs_rehash()` in the example illustrates only an upward policy progression; on rollback, an independent upgrade policy is needed so costs are not downgraded.
- The CAS callback must verify account ID, credential version, and old verifier in one atomic UPDATE/transaction.
- Never store candidates in queues, sessions, logs, traces, or exceptions.
- `PASSWORD_MATCH_PENDING_MFA` is not a logged-in state; full sessions must not be issued yet.
- On CAS conflict, recheck credential state; never ignore conflicts to issue sessions.

## 15. Python: refresh token rotation API design

The condensed example below illustrates random refresh tokens stored as digests for lookup. It is **not password hashing** and does not replace your framework's OAuth/OIDC or session store design.

```python
import hashlib
import secrets


def issue_refresh_token() -> tuple[str, str]:
    # High-entropy token generated by CSPRNG; return plaintext once
    # over a protected channel to the client.
    raw = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw.encode("ascii")).hexdigest()
    return raw, digest


def rotate_refresh_token(current_token: str, token_store):
    # Generate new token first, but only return to client if
    # rotate_atomic confirms old token and stores new digest in one
    # atomic transaction (consume old + insert new + family).
    old_digest = hashlib.sha256(current_token.encode("ascii")).hexdigest()
    new_raw, new_digest = issue_refresh_token()
    if not token_store.rotate_atomic(
        old_digest=old_digest,
        new_digest=new_digest,
    ):
        return None
    return new_raw
```

**Note:** `rotate_atomic` is a hypothetical token store contract, not a built-in standard API. A production implementation must verify the old token is valid/unused/in the right family, consume it, and insert the new digest within **one atomic transaction**. Return the plaintext token to the client only after the transaction succeeds; never log or retain it.

Because refresh tokens have high entropy, a SHA-256 digest is usually sufficient to avoid storing plaintext tokens in the token store when properly designed. Never draw the same conclusion for user-chosen passwords; passwords require a slow password KDF such as Argon2id.

## 16. Overlap policies and retiring old credentials

Rotation often needs a window for clients or services to switch to new credentials. However, overly long overlap windows prolong the time an old credential can be abused.

| Credential type | Is overlap usable? | How to conclude |
| --- | --- | --- |
| Password | Should not allow two passwords to sign in as two independent secrets without special cause | New verifier replaces old verifier in a transaction |
| Pepper key | Can dual-read old/new during transition | No verifiers depend on old key; retire per key lifecycle |
| Session token | Policy-dependent; can keep current session or revoke all | Revoke by session epoch or token records |
| Refresh token | Old token consumed; reuse detected | Revoke token family on reuse per policy |
| API key | Can run new and old keys concurrently for a short period | Revoke old key after confirming clients migrated |
| Encryption key | May need to read old data and write with new key | Re-encrypt/rewrap per plan, then retire key |

**Dual-read/single-write** is a common pattern for key or format rotation: read both old and new versions during transition, while writing new records solely with the chosen version. It does not mean keeping every old key indefinitely.

### Deadlines and exceptions

Set a support end date for old credentials, monitor remaining counts, and define who may approve extensions. Every exception needs an owner, rationale, expiration, and compensating controls. Do not keep old keys alive merely because a dormant account has not been handled; forced recovery or an appropriate account lifecycle workflow may be needed.

## 17. Managing breached passwords and blocklists

Password rotation is effective only if new passwords **do not keep coming from predictable or leaked lists**.

When setting/changing passwords:

- Check new passwords against a blocklist of common/known-breached passwords per policy.
- Allow long passphrases and password managers.
- Do not impose arbitrary periodic forced rotation rules without risk justification.
- Do not truncate or trim input; Unicode/UTF-8 rules must remain consistent.
- Bound input bytes to protect resources, while avoiding unexpected lockouts on legacy accounts.
- Notify on successful password change/reset and provide a reporting channel if the user did not initiate it.

If using an external breached-password check service, protect queries so plaintext passwords are never sent. Privacy-preserving mechanisms such as k-anonymity range queries or suitable internal solutions can be used; never transmit full passwords to third parties.

## 18. Rate limiting and protecting rotation endpoints

| Endpoint | Risk | Control |
| --- | --- | --- |
| Login | Brute force, credential stuffing | Multi-dimensional rate limit, MFA/risk controls, KDF concurrency cap |
| Password change | CSRF, hijacked session, weak new password | Re-auth/step-up, CSRF, blocklist, audit |
| Password reset request | Email/SMS flooding, enumeration | Generic response, rate limit by account/source/device |
| Reset completion | Token brute force/replay, token leak | CSPRNG, TTL, one-time use, digest-at-rest, atomic consume |
| Pepper rotation operation | Wrong key version, loss of verify ability | RBAC, approval, audit, staged rollout |
| Session revoke | Abuse to mass-logout | Strict authorization, idempotency, audit |
| API key create/revoke | Privilege escalation or key leak | Least-privilege scope, step-up, one-time secret display |

Argon2id/scrypt consume RAM; login and reset endpoints require admission control. Do not let a bot force the service to run thousands of concurrent KDFs. When resources are exhausted, return unavailable/rate-limited states for the right cause; never lower work factors or bypass verification.

## 19. Logging, tracing, and auditing in rotation

Rotation is a critical security action that requires auditing **without recording secrets**.

### Safe to log/trace

- Event name: `password.changed`, `password.reset.completed`, `pepper.version.activated`, `session.family.revoked`.
- Outcome: `success`, `denied`, `conflict`, `unavailable`.
- Service, environment, policy version, and timestamp.
- Random request/trace ID for correlation.
- Internal account reference inside a **controlled audit store** if truly necessary.
- Credential type and key version, never key values.

### Never log

- Old/new passwords or candidates.
- Full encoded verifiers, or salts when unnecessary.
- Peppers, HMAC keys, KMS plaintext outputs.
- Reset tokens, OTPs, recovery codes, session/refresh tokens, API keys.
- Cookies, `Authorization`, request bodies, or SQL parameter values.

Trace sampling is no substitute for auditing. Password changes, session revocations, and API key rotations need durable audit events per policy, even when traces are dropped.

## 20. Sample runbook: rotating password verifier policy

Suppose an organization migrates from legacy bcrypt cost to a benchmarked Argon2id baseline.

### Pre-deployment

1. Inventory verifier counts by scheme/version/cost; never export passwords or hashes into reports.
2. Verify library versions, input encoding, bcrypt 72-byte behavior, and legacy prehashes/peppers.
3. Choose the Argon2id policy and benchmark p50/p95/p99, peak RSS, and concurrency on representative hardware.
4. Expand schema to store PHC strings; verify byte-exact driver/ORM round-tripping.
5. Deploy readers able to verify both legacy and Argon2id; test every version a rollback could hit.
6. Set up write-policy feature flags, read allowlists, KDF concurrency caps, and metrics.
7. Prepare recovery for dormant accounts and an incident process if password compromise is discovered.

### During deployment

1. Enable Argon2id for new signups, password changes, and resets.
2. Enable rehash-on-login for legacy verifiers upon successful verification.
3. Update via CAS, increment credential version, and preserve MFA.
4. Monitor login success, mismatch, unavailable, rehash count, CAS conflicts, p99, RSS, and 429/503s.
5. Never automatically downgrade stronger hashes if the writer policy rolls back.
6. On incident, stop **new writes** under the canary policy while preserving verification of already-written records.

### Post-deployment

1. Track legacy verifier ratio per account, not merely per login attempt.
2. Send notices and execute forced resets upon deadlines or incidents.
3. Revoke old keys/sessions/tokens per credential type.
4. Once dependencies reach zero, retire legacy algorithms/keys with approval.
5. Check whether backups, replicas, and telemetry still retain old data.
6. Document decisions, owners, and test evidence.

## 21. Credential rotation test matrix

| Scenario | Expected result |
| --- | --- |
| Password change with right current password | New verifier created, version incremented |
| Password change with wrong current password | Credential unchanged |
| New password in blocklist | Rejected and not saved |
| Unicode new password | Encoded/normalized consistently per policy |
| Rehash-on-login right password | New verifier built from candidate, fresh salt |
| Rehash-on-login wrong password | No rehash |
| Legacy bcrypt/PBKDF2/scrypt | Verified using exact stored metadata and semantics |
| Tampered cost/hash format | Rejected before KDF or returns unavailable |
| `check_needs_rehash` after rollback | Does not downgrade stronger verifiers |
| Expired reset token | Password not changed |
| Reused reset token | Fails on second use |
| Two requests consume same token | Only one request succeeds |
| Concurrent reset and login/rehash | CAS prevents overwriting new credential |
| Successful password change | Sessions revoked/rotated per policy |
| Incomplete MFA | Full session not issued |
| Old pepper during overlap | Verified under old key ID |
| New pepper creates verifier | Writer uses new key version only |
| KMS unavailable | Does not skip pepper or count as mismatch |
| Old pepper reaches zero dependency | Key retired per approval and recovery plan |
| Refresh token reuse | Replay detected and family revoked per policy |
| API key overlap | Clients migrate to new key, old key revoked on schedule |
| Outbox worker failure | Idempotent retries; no lost revoke events |
| Trace/log redaction | No passwords, verifiers, peppers, or tokens emitted |
| Rate limiting | Unbounded KDF concurrency disallowed |
| Deployment rollback | Rolled-back build verifies all written formats |
| Dormant accounts | Recovery/forced reset ready when legacy support ends |

## 22. Self-assessment scenarios

### Scenario A — Does changing cost require changing passwords?

A system raises Argon2id memory cost from baseline to a new level. The product team wants to force every user to pick a new password.

**Question:** Is that necessary?

**Suggested answer:** Not necessarily. When users log in validly, the app can rehash the same password with a fresh salt and cost. Password changes are needed only when there is evidence of password exposure or risk policy demands it.

### Scenario B — Password DB dump stolen

An attacker steals old bcrypt verifiers. The system rehashes-on-login to Argon2id, yet users keep their old passwords.

**Question:** Does rehashing make an already-cracked password secret again?

**Suggested answer:** No. The attacker may already know plaintexts from the old dump. Evaluate forced password resets, session revocation, and incident response; rehashing only protects new records better.

### Scenario C — Offline pepper rotation

A team applies an HMAC pepper before Argon2id and wants to rotate the pepper across all verifiers using a script that only reads the database.

**Question:** Can valid new verifiers be computed without passwords?

**Suggested answer:** Normally no. You must verify with the old pepper when users enter their passwords and then create verifiers with the new pepper; or use recovery/reset. Retain old keys only during a controlled overlap window.

### Scenario D — Sessions survive after reset

A user resets their password due to suspected takeover, yet old session cookies keep working.

**Question:** Is rotation complete?

**Suggested answer:** Not if the threat model requires revocation. Revoke session/refresh token families, increment session epoch or check credential version, and investigate pre-reset activity.

### Scenario E — Reset token opened by email scanner

An email gateway automatically fetches reset links with GET, consuming the token before the user clicks.

**Question:** What must change in the design?

**Suggested answer:** GET must only display the page; only a CSRF-protected POST with a valid token consumes the token. Use one-time tokens, TTL, digest-at-rest, and transactional checks.

### Scenario F — Rehash overwrites new password

Login A verifies the old password. Reset B updates to a new password. A finishes Argon2id hashing and issues an unconditional UPDATE.

**Question:** What mechanism prevents this?

**Suggested answer:** CAS on `credential_version`/old verifier. If version changed, A must neither overwrite nor issue a session from the stale credential.

### Scenario G — KMS outage

The pepper key is unreachable. The team temporarily drops the pepper so users can keep logging in.

**Question:** Why is this unsafe?

**Suggested answer:** The verification path changed semantics and can allow weaker verification. Return unavailable, restore KMS, or use verified recovery; never fail open.

### Scenario H — API keys and passwords share a table

A dev team wants to run Argon2id on API keys for uniform rotation.

**Question:** Is the same mechanism needed?

**Suggested answer:** No. Human-chosen passwords have low entropy and need slow password KDFs. API keys should be randomly generated with high entropy, stored as appropriate digests, and managed with dedicated scopes/owners/expiries and overlap/revocation.

## 23. Credential rotation checklist

1. **Classify credentials:** passwords, verifiers, peppers, sessions, refresh tokens, API keys, and encryption keys.
2. **Identify triggers:** user request, suspected compromise, policy expiry, algorithm/work-factor upgrade, or key incident.
3. **Pick the right action:** password change/reset differs from verifier rehash; pepper rotation differs from session revocation.
4. **Never expect to reverse a hash:** rehash the same password only with a verified candidate; otherwise, recovery/reset.
5. **Preserve legacy semantics:** bcrypt 72-byte limits, Unicode, prehashes, salts, costs, and pepper key IDs.
6. **Build new verifiers safely:** Argon2id or approved KDF, unique salt, benchmarked cost.
7. **Do not downgrade:** keep upgrade policy independent; never rely on `needs_rehash` alone during rollbacks.
8. **Protect recovery:** CSPRNG tokens, TTL, one-time use, digest-at-rest, CSRF, and anti-enumeration controls.
9. **Atomic updates:** transactions, CAS, credential versions, and outbox for revoke events.
10. **Manage sessions:** revoke/rotate cookies, refresh token families, and credential/session epochs per policy.
11. **Pepper lifecycle:** KMS/HSM, dual-read/single-write, key versions, overlap, and retirement.
12. **API key lifecycle:** least-privilege scopes, one-time secret display, short overlap, usage tracking, and revocation.
13. **Rate limiting:** login/reset/change/refresh/revoke, KDF concurrency caps, and bounded queues.
14. **Audit/logging:** log actions and outcomes without logging passwords, verifiers, peppers, or reset/session tokens.
15. **Monitoring:** rehash counts, legacy fraction by account, CAS conflicts, KMS errors, token reuse, and login p95/p99.
16. **Incident response:** distinguish exposures of passwords, DB hashes, peppers, session tokens, and API keys.
17. **Rollback:** keep readers compatible with already-written formats/keys; stop canary writes without breaking the read path.
18. **Testing:** reset replay, concurrent requests, KMS failures, MFA, rollbacks, Unicode, and redaction.
19. **Handle dormant accounts:** deadlines, notices, forced recovery, and clear owners.
20. **Retire safely:** drop old keys/algorithms/tokens only once zero dependencies remain or remaining accounts are handled.

**Credential rotation is an authentication lifecycle process, not a single command to rehash all data.** Password verifiers can only be properly upgraded when the application has a verified password or the user sets a new password via recovery. Peppers require their own key lifecycle; sessions and refresh tokens require rotation/revocation; API keys require scoping, overlap, and revocation; every credential update must prevent races via versions/CAS and preserve MFA. Combining these steps with Argon2id or an appropriate password KDF, unique salts, rate limiting, auditing, and incident planning allows systems to replace old credentials safely without leaking secrets or accidentally preserving attacker access.
