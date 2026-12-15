# Generating a New Hash on Password Change: From Verification to Safe Update

> **Chapter:** Password Change
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — securely storing and verifying passwords against offline guessing, distinguishing password hashing from general-purpose encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salts, cost tuning, hash upgrades, and protecting the login flow.
>
> **Lesson Goal:** Understand why every password change must **generate a new password hash from the new password**, using an appropriate salt and security parameters, while protecting the old-password verification step, updating data atomically, and managing sessions after the change.

## 1. What Does "Generating a New Hash" Mean in a Password-Change Flow?

A logged-in user wants to replace their old password with a new one. The server does not need and **must never store the old password in plaintext**. Instead, it keeps a password hash created in the past and uses the corresponding algorithm's verifier to check the old-password candidate the user just entered.

Once verification succeeds, the application must create **a new hash from the new password**. This hash must have a **fresh salt**, the current policy's cost parameters, and a storage format containing sufficient metadata for future verification.

~~~text
Before change:
    stored_hash = Argon2id(old_password, old_salt, old_m/t/p)

When user changes password:
    verify(old_password_input, stored_hash)
    validate(new_password_input)
    new_hash = Argon2id(new_password_input, new_random_salt, current_m/t/p)

After successful commit:
    stored_hash = new_hash
~~~

A new hash cannot legitimately be computed from the old hash because password hashing is a **one-way transformation**. Running **Argon2id(old_hash)** or manually editing parameters/salt inside the hash string is not equivalent to hashing the new password.

Password change also differs from **rehashing to upgrade cost**:

| Operation | What Does the User Supply? | Data Being Hashed | Purpose |
| --- | --- | --- | --- |
| **Password change** | Current password and new password (often with reauthentication/MFA). | **New password**. | Change the login secret the user knows. |
| **Work factor upgrade** | Current password during a valid login. | **Same password**, but with new cost/salt. | Increase offline-guessing resistance without changing the user's secret. |
| **Forgot password / reset** | Valid recovery proof and new password; old password need not be known. | **New password**. | Restore access via a separate flow with its own token/proof. |
| **Pepper rotation** | Design-dependent; pre-hash pepper typically requires a verified password or reset. | Password used with new pepper, fresh salt. | Rotate the additional server-managed secret. |

In all cases, **never send the raw password or hash for the client to verify**. Hashing and verification belong on the backend; the client submits requests over a TLS connection.

## 2. Preconditions Before Generating the Hash

A password-change flow is an operation with major impact on account control. Having only a valid session cookie is sometimes **not enough**, because the session may have been stolen or left open on a shared machine.

A workflow suited to most password-based systems:

1. **Authenticate the session and change authority:** identify the user accurately from the server-side session/access token; never trust a `user_id` self-declared in the request body.
2. **Protect the request:** use HTTPS/TLS, check CSRF for cookie-based sessions, verify origin where appropriate, and rate-limit password changes.
3. **Reauthenticate per policy:** require the current password or an accepted step-up mechanism; add MFA when risk is high or policy requires it. The current password **does not replace MFA**, and MFA does not necessarily allow bypassing all password-change verification policies.
4. **Fetch the latest credential state:** including scheme, encoded hash, and revision; avoid relying on a stale cached copy.
5. **Verify the current password** using the verify API matching the stored hash; if wrong, make no account changes.
6. **Validate the new password** against the current password policy; only then generate the new hash.

For example, when an account currently stores Argon2id, call **PasswordHasher.verify(stored_hash, current_password_input)**; the library reads the salt and m/t/p from the old record. If bcrypt, scrypt, or PBKDF2 was used previously, select the proper legacy verifier from server-trusted metadata; do not attempt to verify a bcrypt hash with Argon2id.

**Important boundary:** Never treat mere email access as silently proving the user knows the current password. If they genuinely do not remember the old password, apply a **separate reset flow** with recovery proof, a strong short-lived single-use token, and anti-takeover controls.

### Why Not Verify by Comparing a Newly Generated Hash?

~~~python
# WRONG: normal hash functions generate a fresh salt on every call.
candidate_hash = hasher.hash(current_password_input)
if candidate_hash == stored_hash:
    ...  # Likely fails even when the passwords match.
~~~

The right approach is calling **verify()** on the stored hash, not generating an encoded hash with a new salt and comparing two strings. For KDFs where the application stores salt and cost separately, compute the candidate digest using the **old salt/cost** and compare digests with a timing-safe API or use the library's high-level verifier.

## 3. Validating the New Password Before Hashing

The new password must be strong enough and usable in practice. Appropriate checks include:

- **Length and validity:** encourage long passphrases; allow spaces and appropriate characters. Apply controlled request/input size limits to prevent resource exhaustion; never silently truncate long passwords.
- **Weak or breached passwords:** check against common/leaked password lists using an appropriate data-protection approach. Do not rely solely on requiring uppercase, digits, and special characters.
- **Consistent Unicode/encoding rules:** clearly define input handling. Never silently lowercase, trim whitespace, or transform user-entered passwords unless explicitly defined by policy.
- **New password differs from current password:** if required by policy, **verify(stored_hash, new_password_input)** can determine whether the user re-entered the same password. Do not compare encoded hash strings because their salts differ.
- **Password and confirmation password:** the client can compare both fields to reduce typos; the backend must still validate values per the API contract and never store the confirmation field.

A system that enforces password history checks must solve a separate problem: comparing the candidate password against **historical hashes stored per policy**, with controlled access and retention limits. Never store a list of plaintext passwords or fast hashes of old passwords just for history checks. Non-reuse rules should be weighed against the threat model rather than applied arbitrarily.

**Never write the new password into logs, telemetry, message queues, outboxes, broadly accessible crash dumps, or notification emails.** Pay attention to automatic request-body logging in web frameworks or reverse proxies.

## 4. Generating a New Hash with Argon2id

**Argon2id** is generally the preferred choice for new password hashing when the library and infrastructure support it. It is a *memory-hard* password hashing algorithm: each password test consumes both time and memory, raising the cost of **offline** guessing if the database is stolen.

An illustrative PHC-formatted hash string looks like:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
~~~

| Component | Meaning | Action at Password Change |
| --- | --- | --- |
| **argon2id** | Argon2 variant. | Use per current policy. |
| **v=19** | Argon2 algorithm version, not rehash count. | Modern libraries write the supported version. |
| **m** | Memory cost, in KiB in common APIs. | Choose per recommendations and resource benchmarks. |
| **t** | Time cost — iteration count, not seconds. | Tune alongside m/p, measuring actual latency. |
| **p** | Parallelism/lanes. | Choose based on infrastructure capacity and concurrent load. |
| **salt** | Random data, unique per **each hash**. | **Generate fresh**, do not reuse salt from old hash. |
| **digest** | Password hashing output. | Store with PHC metadata, never store plaintext password. |

An **illustrative** configuration:

~~~text
Argon2id: m = 65536 KiB (64 MiB), t = 3, p = 1
Salt: 16 random bytes per hash generation
~~~

This is not a claim that every system must use t = 3 or a fixed latency target. Consult current OWASP/RFC 9106 guidance, benchmark on the actual deployment environment, and evaluate latency under peak load.

### Python with argon2-cffi

~~~bash
pip install argon2-cffi
~~~

~~~python
from argon2 import PasswordHasher, Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def create_new_password_hash(new_password: str) -> str:
    # Generates a fresh salt using the library's secure RNG.
    return hasher.hash(new_password)


example_password = "Passphrase moi chi de minh hoa 2026!"
hash_a = create_new_password_hash(example_password)
hash_b = create_new_password_hash(example_password)

assert hasher.verify(hash_a, example_password)
assert hasher.verify(hash_b, example_password)
assert hash_a != hash_b  # Probability of random salt collision is negligible.
~~~

Store **either `hash_a` or `hash_b`** upon account creation or password change; the snippet simply demonstrates that two hashes of the same password normally differ thanks to distinct salts. Do not store both for one password change unless an explicit compatibility requirement calls for it.

Never generate salts from timestamps, emails, user IDs, or non-cryptographic RNGs. With high-level APIs like **PasswordHasher.hash()**, **do not manually prepend a salt** to the password; the library already handles salt generation and embeds it in the encoded hash.

## 5. Fresh Salt, Pepper, and Cost: Which Parts Change?

On password change, the rule is **each hash creation uses a fresh random salt**. The salt need not be secret; it resides alongside the encoded hash. The new password might happen to match a string the user once used (if no history policy blocks it), yet the encoded hash must still have a fresh salt. Salt prevents reusing precomputed work across records; it **does not replace the work factor**.

**Pepper** is an additional secret stored outside the database in a secret manager/HSM/KMS. If the system already uses a pepper, the new-hash flow must follow the **same proven design**, such as HMAC pre-hashing with the active pepper version before calling Argon2id. In that case:

1. Verify the current password using the **old record's pepper version**.
2. Hash the new password using the **active pepper version**.
3. Save the new encoded hash and new `pepper_version` **in the same atomic update**.
4. Never store the pepper value in the DB, never place the pepper in URLs/logs, and never skip the pepper if the secret manager is temporarily down.

If the system **does not use a pepper**, there is no need to invent an ad-hoc mechanism just for password changes. A pepper does not turn `SHA-256(password)` into safe password hashing if the key leaks.

| Algorithm | When Generating a New Hash | Notes |
| --- | --- | --- |
| **Argon2id** | Generate fresh salt, use current m/t/p. | Preferred for new systems when appropriate. |
| **scrypt** | Generate fresh salt, configure N/r/p and store full metadata. | Memory-hard; requires RAM and concurrency bounds. |
| **bcrypt** | Use fresh salt/cost via library API. | Many implementations process at most 72 bytes; watch Unicode and long passphrases. |
| **PBKDF2-HMAC** | Fresh salt, approved PRF, current iterations. | Primarily CPU-bound; usable when compliance/deployment constraints require it. |
| **Plain SHA-1/SHA-256** | **Never use to store new passwords.** | Too fast against offline guessing even with timing-safe digest comparison. |

If the old record uses bcrypt or PBKDF2, a password change is an opportunity to **migrate to Argon2id**: verify the old password with the proper legacy verifier, then hash the new password directly with the current algorithm. **Never re-hash the old bcrypt/PBKDF2 string** in place of the new password.

## 6. Safe Password-Change Flow

A reference flow:

~~~mermaid
flowchart TD
    A["Receive password change request over TLS"] --> B["Check session, CSRF, rate limit, step-up"]
    B --> C["Load current hash/scheme/revision"]
    C --> D["Verify current password against stored hash"]
    D --> E{"Old password valid?"}
    E -- "No" --> F["Generic error, do not modify credential"]
    E -- "Yes" --> G["Validate new password policy"]
    G --> H{"New password valid?"}
    H -- "No" --> I["Return safe validation error"]
    H -- "Yes" --> J["Create new Argon2id hash, fresh salt"]
    J --> K["BEGIN short transaction"]
    K --> L["CAS update hash/revision + session policy"]
    L --> M{"Write succeeded and state still valid?"}
    M -- "No" --> N["ROLLBACK or recheck; do not overwrite"]
    M -- "Yes" --> O["Write notification outbox, COMMIT"]
    O --> P["Revoke/evaluate other sessions, reauthenticate if needed"]
    O --> Q["Worker sends notification post-commit"]
~~~

**Do not hold a database transaction open** while Argon2id is consuming CPU/RAM to compute a hash. Hashing should run after successful verification and validation, **before** the write transaction. The transaction updates only fields that must remain consistent: password hash, scheme, `pepper_version` if any, `password_revision`, password-changed timestamp, session/token revocation markers, and the outbox event.

If the request is interrupted **before commit**, the new hash has not taken effect. If the commit succeeded but the HTTP response was lost, a retried request must not blindly change the password again based solely on stale data; it must load the latest state and re-verify or handle idempotency per policy.

## 7. Python Practice: Verify Old Password Then Prepare New Hash

The sample below illustrates the **password hashing** portion independent of frameworks and databases. It assumes the account already uses Argon2id; a real system with multiple algorithms must have a server-trusted scheme router and corresponding verifiers.

~~~python
from dataclasses import dataclass

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class StoredCredential:
    user_id: str
    encoded_hash: str
    password_revision: int


class InvalidCredentialRecord(Exception):
    """Hash record is corrupted or unsupported."""


class PasswordPolicyViolation(Exception):
    """New password does not meet application requirements."""


hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def check_password_hash(stored_hash: str, password: str) -> bool:
    try:
        return hasher.verify(stored_hash, password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError) as exc:
        raise InvalidCredentialRecord("Cannot verify stored hash") from exc


def prepare_password_change(
    credential: StoredCredential,
    current_password: str,
    new_password: str,
) -> str | None:
    # Session auth, CSRF, step-up/MFA, and rate limiting
    # must be enforced in the orchestration layer before calling this.
    if not check_password_hash(credential.encoded_hash, current_password):
        return None

    # Production validation must check length, breached/weak passwords,
    # Unicode policy, and related rules.
    if not new_password or len(new_password.encode("utf-8")) > 4096:
        raise PasswordPolicyViolation("Invalid password input")

    # Disallow reusing the exact current password if required by policy.
    if check_password_hash(credential.encoded_hash, new_password):
        raise PasswordPolicyViolation("New password must be different")

    # Generate hash ONLY from the NEW password, with fresh salt/current cost.
    return hasher.hash(new_password)
~~~

In the example, the 4,096-byte cap is an **illustrative operational limit**, not a universal standardized threshold. Production validation must align with the API and password policy; never silently truncate. Verifying the new password to check for reuse also consumes resources and must be budgeted into CPU/RAM and request quotas.

The return value is the **prepared new hash** or `None` if the current password is wrong. **Do not** treat the returned hash as a committed password change. The orchestration layer must perform a conditional database update, revoke sessions, record a notification event, and return success only after the durable change is written.

### Notes on Errors and Timing

- **VerifyMismatchError** means the candidate password did not match; do not generate a new hash.
- Corrupted hashes, unsupported algorithms, or missing peppers must **fail closed** and trigger operational alerts; never bypass the current-password verification step.
- External APIs can return a generic error when reauthentication fails without leaking hash/pepper metadata. Never use differing errors to hint whether an account exists.
- Enforce rate limiting and concurrent hashing caps to curb online brute force and DoS. **Rate limiting does not prevent offline guessing** once an attacker holds a copy of the database.
- **Never log** current passwords, new passwords, encoded hashes, HMAC pre-hashes, or pepper secrets.

## 8. Atomic Updates to Prevent Race Conditions

A dangerous scenario: a user triggers a password change from two devices, or a reset request runs concurrently. Both requests may verify the old password before the first writes the new hash.

If the application updates solely by `user_id`:

~~~sql
-- INSUFFICIENTLY SAFE against concurrent changes.
UPDATE password_credentials
SET encoded_hash = :new_hash
WHERE user_id = :user_id;
~~~

The slower request can **overwrite the faster request's new password**, leaving the user uncertain which password is actually active.

Use a conditional update (**compare-and-swap, CAS**) predicated on the revision and/or old hash:

~~~sql
BEGIN;

UPDATE password_credentials
SET scheme = 'argon2id',
    encoded_hash = :new_phc_hash,
    pepper_version = :new_pepper_version,
    password_revision = password_revision + 1,
    password_changed_at = now()
WHERE user_id = :user_id
  AND password_revision = :old_password_revision
  AND encoded_hash = :previous_hash;

-- The application MUST check the updated row count:
-- if not exactly 1 row -> ROLLBACK, do not write outbox or commit success.

-- If exactly 1 row updated:
-- write password_revoked_after/session epoch in the same DB if designed;
-- INSERT outbox notification event containing no passwords/hashes.

COMMIT;
~~~

This is **conceptual SQL pseudocode**, not a standalone runnable script: checking the row count and deciding COMMIT/ROLLBACK must be performed by the application or a DB procedure. The `pepper_version` column applies only when the system actually uses a pepper; omit it if the schema has no pepper.

If CAS affects **0 rows**, recheck state: another request may have just changed/reset the password or upgraded the hash. **Never** retry with an unconditional `UPDATE`, and do not issue additional sessions based on the old password that was just invalidated.

### New Hash and Notifications Must Be Consistent

Within the same transaction you can update:

1. The new credential record and `password_revision`.
2. The marker that invalidates old sessions/tokens per system policy.
3. A `password_changed` outbox event containing user ID/event ID and non-secret metadata needed for notification.

User notification emails/SMS **do not run inside the transaction**. A worker reads the outbox **post-commit** and delivers notifications on an at-least-once model with retries/deduplication. Never include the new password, old password, or encoded hash in the email.

If the system uses a session/token store separate from the DB, revocation may not be atomic with the new hash. A strategy is needed to ensure enforcement (e.g., `session_epoch`/`password_revision` checked on every request, or an outbox pushing to the session store with monitored latency). Do not claim all devices are logged out while revocation is still merely queued.

## 9. Sessions After a Password Change

Changing a password is not just writing a hash. It also involves active sessions, refresh tokens, logged-in devices, and security alerts.

| Component | Decision Needed | Risk If Omitted |
| --- | --- | --- |
| **Current session** | Keep session after step-up or require re-login? | A stolen session may continue operating. |
| **Sessions on other devices** | Revoke immediately, let user choose, or handle per risk/policy. | Someone holding an old session retains access despite the new password. |
| **Refresh tokens** | Rotate/revoke corresponding old tokens? | Old devices can mint new access tokens. |
| **API keys / app authorizations** | Affected by design or not? | Password changed but independent credentials stay valid. |
| **Security notification** | Send post-commit, containing no password. | User fails to notice unauthorized change. |
| **Audit event** | Record timestamp, user, action type, and bounded risk info. | Difficult incident investigation; must not record secrets. |

In suspected takeover or password-reset cases, policy usually favors **revoking other sessions and requiring reauthentication**. Regardless, the choice must be explicitly defined and enforced consistently across the session database, cache, access tokens, or external authentication systems.

**Especially with self-contained JWTs:** changing the hash in the database **does not automatically invalidate already-issued JWTs**. If immediate revocation is required, design short token lifetimes alongside revocation-state/session-epoch checks or an appropriate revocation infrastructure.

## 10. Argon2id Performance and Overload Risk

Argon2id uses memory hardness to make each password guess more expensive for an offline attacker. However, the server must also execute those verify/hash operations.

With **m = 64 MiB**, concurrent computations require corresponding memory budgets:

~~~text
1 hash operation            ~64 MiB hashing memory
10 concurrent hashes        ~640 MiB hashing memory
20 concurrent hashes        ~1,280 MiB (~1.25 GiB)
40 concurrent hashes        ~2,560 MiB (~2.5 GiB)
~~~

This is **only the hashing-region estimate**, excluding application RAM, threads, DB clients, and caches. A password-change request may run **multiple verifies plus one new hash**; do not overlook the total cost when benchmarking.

Set limits:

- **Rate limiting** by user, IP, and risk context on the password-change endpoint.
- **Concurrency cap** on password hashing tasks based on available memory/CPU.
- **Request length and password size limits** per published policy to block anomalous input; never silently truncate password strings.
- **Controlled request/queue timeouts**, avoiding holding DB connections open while the KDF runs.
- **Measure p50/p95/p99 latency, CPU, and RSS/peak RAM** on real infrastructure before raising work factors.

Never "optimize" by lowering cost per user, substituting SHA-256 for Argon2id, or skipping current-password verification to raise throughput. If infrastructure is overloaded, scale capacity, queues, and load shedding rather than silently downgrading security.

## 11. When Accounts Currently Use bcrypt, scrypt, or PBKDF2

A long-lived system may hold hashes from multiple algorithms. **Password change** is an ideal time to migrate legacy records to Argon2id:

1. Read trusted metadata of the old record: algorithm, salt, iterations/cost, format version, and pepper version if any.
2. Verify the **current password** with the exact algorithm and input handling of the old data; never guess a scheme randomly from character count.
3. Validate the new password against current policy. Where appropriate, disallow reusing the current password.
4. Hash the **new password** directly with Argon2id using a fresh salt and current cost. Never use the old bcrypt/scrypt/PBKDF2 hash as the input.
5. Atomically update **scheme + encoded_hash + pepper_version + revision** via CAS.
6. Stop producing legacy hashes across all write paths; track un-upgraded accounts and maintain a reset process for inactive accounts.

**Common traps:**

| Legacy System | Issues to Watch When Verifying Current Password |
| --- | --- |
| bcrypt | Version prefix and 72-byte limit in many implementations; legacy encoding/pre-hashing. Never truncate blindly without knowing original rules. |
| scrypt | N/r/p and salt must match the record; bound memory parsed from metadata to prevent over-allocation. |
| PBKDF2 | HMAC PRF, iterations, salt, digest length, and encoding must match the old record. |
| Legacy SHA-1/SHA-256 | Fast hashes, unsuitable for new storage; consider prioritized resets if breach risk is high. |
| Old Argon2id v/cost | Verify using parameters in the PHC string; create new hash under current policy. |

A **bulk update** cannot legitimately convert all old hashes to Argon2id if the server does not know the original passwords. For long-dormant accounts, use an identity-verified reset flow rather than retaining obsolete verifiers indefinitely.

## 12. Testing: What Counts as a Successful Password Change?

Good practice requires testing both functionality and operational safety:

| Case | Expected Result |
| --- | --- |
| Correct current password, policy-compliant new password | Generates Argon2id hash with fresh salt, CAS/commit succeeds, session policy applied. |
| Wrong current password | No credential change, no privilege granted; safe error message. |
| New password too weak or breached | Rejected per policy, no new hash written. |
| New password matches current password | Handled per reuse policy; do not compare encoded hashes with different salts. |
| Password contains valid spaces/Unicode | Value preserved under consistent rules, no silent trim/truncate. |
| Two concurrent password-change requests | At most one CAS on the old revision succeeds; no overwriting newer data. |
| Password reset occurs between verify and commit | CAS fails, no session issued from stale credential. |
| Legacy bcrypt/PBKDF2 record, right current password | Verified with legacy verifier, then Argon2id hash generated from the **new** password. |
| Corrupted old hash or missing pepper | Fail closed, internal alert, route to appropriate recovery flow. |
| DB failure before commit | Old password hash remains intact, change is not reported as successful. |
| Commit succeeds but email sending fails | New password is active; outbox retries notification post-commit. |
| Other device sessions required by policy to be revoked | Old sessions lose access once revocation state takes effect. |
| High concurrent KDF load | Configured RAM/CPU budget not exceeded; rate limiting and queuing work. |

### Pre-Production Checklist

1. Password-change endpoint enforces **valid session, CSRF protection, rate limiting, and reauthentication/step-up** commensurate with risk.
2. Current password is verified using the **exact stored algorithm and salt/cost**; never compare two encoded hashes with different salts.
3. New password is checked for length, quality, breached data, and input rules; never truncated or logged.
4. New hash is created **directly from the new password** using Argon2id or an approved dedicated algorithm; **fresh salt every time**.
5. m/t/p or cost configuration is benchmarked on target infrastructure, with hash concurrency limits.
6. If pepper is used, key stays outside DB, version updates **alongside** the new hash, and no pepper-less fallback exists.
7. Atomically update **scheme/hash/revision** via CAS to prevent overwriting concurrent changes.
8. Policies exist for session/refresh-token revocation and post-commit security notifications, via outbox if appropriate.
9. Legacy bcrypt/scrypt/PBKDF2 are verified properly and upgraded to the current format; never re-hash an old digest as a stand-in password.
10. Tested failures, concurrency, retries, hijacked accounts, and recovery when the database/secret manager experiences an outage.

**Remember:** Safe password change means **verifying change authority, verifying the current password against the old hash, then hashing the new password directly with a fresh salt and current cost**. The new record must be written atomically, must not overwrite concurrent changes/resets, and must be paired with a session revocation policy. Generating a new hash protects against offline guessing; it **does not replace** session authentication, MFA, CSRF protection, rate limiting, and login-flow defenses.

**References:** [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html). Review current library documentation and security policy before real-world deployment.
