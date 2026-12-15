# Fresh Salt on Password Change: Protecting Each Password Hash Version

When a user **changes their password**, the system does not merely swap a string and overwrite data. It creates **a new authentication record**, derived from the new password using an appropriate password hashing algorithm. This record must use a **fresh random salt**, even if the account already received a salt at registration or if the new password happens to match a previously used password.

A **salt** is random data unique to **each password hash generation**, not a secret to be hidden. The purpose of a salt is to make computing and comparing hashes of the same password across different generations independent: an attacker cannot take the output computed with an old salt and directly match it against a new hash with a different salt. However, salt **does not increase the inherent entropy** of a password and **does not eliminate the risk of an already-leaked old hash copy**.

This lesson belongs to the **Password Change** chapter in the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The overall module focuses on storing and verifying passwords safely against offline guessing; distinguishing password hashing from decryptable encryption; using Argon2id, bcrypt, scrypt, or PBKDF2 with appropriate salts and work factors; upgrading hashes, managing sessions, and protecting the login path. The focus here is **why a fresh salt must be generated whenever replacing a password hash**, and how to implement it properly without breaking verification or introducing race conditions.

## 1. Distinguishing Password, Salt, and Password Hash

A standard password design has three core components:

| Component | Role | Stored in the Database? |
|---|---|---|
| **Raw password** | Secret known by the user, supplied at registration/login/change | **Never** stored as plaintext or decryptable ciphertext |
| **Salt** | Random value used as auxiliary input for each hash | **Yes**; usually embedded directly in the hash string |
| **Password hash/KDF output** | Result of a computationally expensive derivation | **Yes**, along with algorithm, parameters, and metadata |
| **Pepper** (if used) | Server-managed secret adding a defense layer if only the DB leaks | **No**, never stored alongside the database; must live in a secret manager/KMS/HSM |

In an abstract example:

~~~text
credential_version = 7
password = P_old
salt = S_old                     # Securely generated during previous hash creation
stored_hash = KDF(P_old, S_old, cost_old)

After password change:
credential_version = 8
password = P_new
salt = S_new                     # Freshly randomly generated
stored_hash = KDF(P_new, S_new, cost_current)
~~~

`P_old` and `P_new` are variables in the diagram; plaintext passwords **must not be stored** as columns in real records. `credential_version` is a counter for update concurrency control, not the KDF algorithm version.

In implementation, never build a custom `KDF` by calling SHA-256 directly. Use a vetted password KDF and store complete metadata for verification: salt, version/algorithm, cost, and digest. With Argon2id or bcrypt, libraries typically produce a **self-describing hash string**.

## 2. Why Not Keep the Old Salt on Password Change?

A salt's job is to separate **hash generations**, not merely label an account. Therefore, the practical rule is **generate a fresh salt every time a new hash is created**, even though the user keeps the same account identity.

### 2.1. Avoiding Direct Computation Reuse and Cross-Version Correlation

Given the same password, algorithm, work factor, and salt, a deterministic derivation produces the **same output**. Suppose a system retains credential record history or snapshots:

~~~text
Snapshot T1: hash = KDF("ExamplePass", S0, cost)
Snapshot T2: hash = KDF("ExamplePass", S0, cost)
             # Same password + same salt/cost -> identical hash
~~~

When generating a fresh salt:

~~~text
Snapshot T1: hash = KDF("ExamplePass", S0, cost)
Snapshot T2: hash = KDF("ExamplePass", S1, cost)
             # S1 is generated separately; outputs normally differ
~~~

An adversary cannot conclude two passwords are identical **just because two hashes are equal**, since they now depend on different salts. Precomputed work prepared for `S0` also does not apply directly against `S1`.

This **does not mean** the system should let users set their exact old password again: policy may require the new password to differ from the current one, especially when changing due to suspected compromise. A fresh salt is a hash-isolation control, not a substitute for password-reuse controls.

### 2.2. Isolating Password Changes and Rehashes

Password changes, recovery resets, and **rehashes after a valid login** all produce a new derived record. Applying one universal rule helps prevent bugs:

> Every time the password-hash creation API is called to store a new credential version, the library must generate a fresh CSPRNG salt.

There is no need to retain the old salt "for account stability." **Normal login** is different: it only verifies using the stored old salt and **does not generate a new salt** unless a replacement hash is needed.

### 2.3. A Fresh Salt Cannot Fix a Past Incident

Suppose an old snapshot containing weak hashes was copied at time `T0`. At `T1`, the application raises the work factor and generates a fresh salt. The new hash is better protected from `T1` onward, but the adversary still holds the `T0` data and can continue guessing previously used passwords.

If the **new password equals the old password** that the adversary already cracked, generating a fresh salt **does not make an exposed password secret again**. After an incident, you may need to enforce choosing a different password, revoke sessions, strengthen MFA, and assess the scope of affected accounts.

## 3. Generating a Fresh Salt Correctly

Salts for password hashing must be generated by a **CSPRNG**, in the size and format supported by the algorithm/library. In many modern implementations, a **16-byte (128-bit)** salt is a common choice; bcrypt uses a 128-bit salt in its standard format. Never invent a custom salt generator when the library provides a standard API.

| Salt Generation / Storage Approach | Assessment | Reason |
|---|---|---|
| Let `argon2.hash(password)` generate the salt via library API | **Correct** | Library generates a fresh salt and encodes metadata |
| `bcrypt.hash(password, cost)` with library-generated salt | **Correct** | The bcrypt string embeds the salt and cost for verification |
| CSPRNG generates fresh salt bytes for scrypt/PBKDF2, stored with params | **Correct** | Low-level APIs often require the caller to supply the salt |
| Reusing the salt from the old hash for the new password | **Discouraged** | Breaks the principle of a unique salt per hash creation |
| `salt = SHA256(username)` or email | **Wrong** | Deterministic value, not a per-hash random salt |
| `salt = currentTimeMillis()` | **Wrong** | Predictable and prone to collisions, especially under concurrent requests |
| Using `Math.random()` or a non-cryptographic PRNG | **Wrong** | Lacks required cryptographic guarantees |
| Shared salt in an environment variable across the app | **Wrong** | Not unique; enables duplicate hashes and computation reuse |
| Generating a new salt during **verify** and comparing hash strings | **Wrong** | Valid passwords will routinely fail verification |

Salts do not need to be stored in a KMS, because the server must read them from the record during verification and salts are allowed to be public. If **pepper** is used, that is a separate secret key requiring isolated management and a rotation strategy; never confuse pepper with salt.

### Probability of Random Salt Collision

With 128-bit salts generated **independently and uniformly**, there are \(2^{128}\) possibilities. Over \(n\) generations, the tiny probability of at least one collision is approximated by the birthday-problem formula:

\[
P(\text{salt collision})\approx\frac{n(n-1)}{2^{129}}.
\]

For instance, at `n = 10^9` generations, the probability is around \(1.5\times10^{-21}\). This mathematical estimate assumes a **cryptographically secure random source**; an implementation using a fixed seed or a custom PRNG can collide far more often. With a proper CSPRNG, there is no need to scan the entire database to check whether each new salt is unique.

## 4. How the Password-Change Path Differs from Login and Reset

All three operations involve passwords, yet authorization and salt behavior differ:

| Operation | How Authority Is Confirmed | Salt Used | Outcome |
|---|---|---|---|
| **Login** | Verify entered password against existing record; MFA if needed | **Stored salt** | Match/mismatch; normally leaves hash unchanged |
| **Password change** | Authenticated session + **appropriate reauthentication**, potentially requiring current password/MFA | Verify current password with old salt; **hash new password with fresh salt** | Replaces credential and applies session policy |
| **Password reset** | Valid, unexpired, single-use recovery token/flow; possibly additional factors | **Fresh salt** for the newly set password | Replaces credential without needing the old password |
| **Rehash after valid verify** | Old password successfully verified and security conditions met | Verify with old salt; replacement hash uses **fresh salt** | Upgrades cost/algorithm/pepper per policy |

**Password change** is not a variant of **forgot password**. If the user does not know the current password, they must follow a controlled recovery flow rather than skipping reauthentication on the password-change endpoint.

Depending on risk, requiring the current password is not the sole option: an application may require **recent reauthentication**, MFA/phishing-resistant methods, or another confirmation step of equivalent assurance. A login session from days ago should not automatically carry enough authority for sensitive credential changes.

## 5. Step-by-Step Password-Change Workflow

A safe password-change path can be broken into stages:

1. **Identify the account strictly from the authenticated session**, never trusting an arbitrary `accountId` sent by the client to change someone else's password.
2. **Verify HTTPS/TLS, CSRF, and session scope** if using cookies; bound input size and endpoint call rate.
3. **Require appropriate reauthentication**: current password, MFA, or an approved method based on risk and session freshness.
4. **Read the current credential along with its record version**, checking that algorithm/format/cost fall within allowed bounds.
5. **Verify the current password using the old salt and parameters**, calling the library's `verify` API without generating a new salt at this step.
6. **Validate the new password policy**: length, common/breached passwords, encoding compatibility, difference from the old password, and organizational rules.
7. **Generate the new hash with the current password KDF**, letting the library create a fresh CSPRNG salt; never keep or write plaintext passwords into queues/logs.
8. **Replace the credential via an atomic conditional update**, preventing overwrites if the password was changed or reset by another request.
9. **Adjust sessions and tokens** per policy: revoke other sessions, refresh tokens, remember-me cookies, or require re-login if needed.
10. **Record audit logs and send a safe notification** through an appropriate channel; never include old/new passwords, pepper, or secret tokens in notifications.

~~~mermaid
sequenceDiagram
    actor U as User
    participant API as Password Change API
    participant DB as Credential Store
    participant KDF as Password KDF
    participant S as Session Manager
    participant N as Secure Notification

    U->>API: Current/new password over TLS
    API->>API: Check session, CSRF, rate limit, and reauth/MFA
    API->>DB: Read old hash + credential_version
    DB-->>API: Algorithm, old salt, old cost, old hash
    API->>KDF: verify(current password, old hash)
    KDF-->>API: Match or mismatch
    alt Verification fails
        API-->>U: Appropriate error, credential unchanged
    else Verification succeeds
        API->>API: Validate new password policy
        API->>KDF: Hash new password with fresh CSPRNG salt
        KDF-->>API: New hash string with cost/metadata
        API->>DB: Update credential if version unchanged
        DB-->>API: Commit succeeded or conflict
        alt Commit succeeded
            API->>S: Adjust/revoke sessions per policy
            API->>N: Create secret-free notification event
            API-->>U: Confirm password change
        else Record already changed
            API-->>U: Require reauthentication / safe retry
        end
    end
~~~

Not every step needs to live inside one long database transaction: **password KDFs are expensive**, so hashing usually happens outside a short transaction, followed by a conditional update for consistency. Still, credential updates, session policies, and outbox events must be coordinated so the system never ends up in an undetected "changed password without audit/session revocation" state.

## 6. Pseudocode Example: Verify with Old Salt, Hash with Fresh Salt

The snippet below presents a **behavioral contract**, not a specific library API:

~~~text
function changePassword(authenticatedSession, oldPassword, newPassword, context):
    requireSecureTransportAndCsrfProtection(context)
    accountId = authenticatedSession.accountId
    requireValidSessionAndRecentReauthentication(accountId, context)
    enforcePasswordChangeRateLimits(accountId, context)

    previous = loadCredentialWithVersion(accountId)
    requireApprovedStoredHashFormatAndCostBounds(previous)

    withLimitedKdfPermit():
        oldPasswordValid = passwordHasher.verify(
            previous.encodedHash,
            encodeByStoredPasswordPolicy(oldPassword, previous.encodingVersion)
        )
    if not oldPasswordValid:
        auditFailedAttemptWithoutSecrets(accountId)
        return genericChangeFailure()

    requireAdditionalMfaIfPolicyRequires(accountId, context)
    validateNewPasswordPolicy(newPassword)
    requireNewPasswordDifferentFromCurrent(
        newPassword, oldPassword, previous.encodingVersion
    )

    # Generate hash from new password: library creates a FRESH SALT.
    withLimitedKdfPermit():
        replacementHash = passwordHasher.hash(
            encodeByCurrentPasswordPolicy(newPassword),
            currentPasswordHashPolicy
        )

    replaced = updateCredentialIfVersionMatches(
        accountId,
        expectedCredentialVersion = previous.version,
        newEncodedHash = replacementHash,
        newEncodingVersion = currentPasswordEncodingVersion,
        incrementCredentialVersion = true,
        changedAt = trustedServerTime()
    )
    if not replaced:
        return safeRetryAfterReauthentication()

    revokeOrRefreshSessionsAndTokensByPolicy(accountId, context)
    recordPasswordChangedSecurityEventWithoutSecrets(accountId)
    enqueueChangeNoticeWithoutPasswordsOrTokens(accountId)
    return passwordChangeSuccess()
~~~

In practice, checking that `newPassword` differs from `oldPassword` relies on **consistent byte/Unicode rules**; never log or return passwords in responses to report "by how many characters they differ." Some policies require password-history checks; those must be designed separately without storing plaintext or unsalted SHA-256 of old passwords.

Note that reauthentication might require the current password itself; re-verifying inside the function illustrates the common flow. If a system permits passkeys or an equivalent factor for reauthentication, acceptance criteria must be explicitly defined by assurance level and policy—never skip all reauth merely because an access token is present.

## 7. Python Example with argon2-cffi

With high-level libraries like `argon2-cffi`, `PasswordHasher.hash` **automatically generates a fresh salt**. `verify` reads the salt and parameters from the stored hash string. This example focuses strictly on KDF behavior:

~~~python
from argon2 import PasswordHasher, exceptions

# Real parameters must come from an approved and benchmarked policy.
hasher = PasswordHasher()

def verify_current_password(stored_hash: str, supplied: str) -> bool:
    try:
        return hasher.verify(stored_hash, supplied)
    except (exceptions.VerifyMismatchError,
            exceptions.VerificationError,
            exceptions.InvalidHashError):
        return False

def produce_replacement_hash(new_password: str) -> str:
    # EVERY call to hash uses a fresh random salt.
    return hasher.hash(new_password)

def demonstrate():
    current_password = "ExampleCurrentPassword!"
    new_password = "ExampleNewLongUniquePassword!"

    old_hash = produce_replacement_hash(current_password)
    assert verify_current_password(old_hash, current_password)

    new_hash = produce_replacement_hash(new_password)
    assert new_hash != old_hash
    assert verify_current_password(new_hash, new_password)
    assert not verify_current_password(new_hash, current_password)

    # Same password produces two different hashes thanks to FRESH SALT.
    another_hash = produce_replacement_hash(new_password)
    assert new_hash != another_hash
    assert verify_current_password(another_hash, new_password)
~~~

This is an educational example, not a complete password-change endpoint. Real code requires input limits, reauth/MFA, authorization checks, KDF concurrency caps, atomic hash storage, session management, auditing, and controlled errors. **Never use example passwords as real passwords.** When catching exceptions, logs must distinguish data/infrastructure errors for operations without returning internal details or granting privileges to the client.

If multiple legacy hash policies exist, the library/router must verify according to stored metadata and determine `needs_rehash`; only after verification succeeds should a new hash be created with a fresh salt.

## 8. How Each Algorithm Handles Salts

| Algorithm | Salt Handling When Hashing New | When Verifying Old Record | Notes on Password Change |
|---|---|---|---|
| **Argon2id** | High-level libraries usually auto-generate salt; PHC string stores salt and m/t/p | Call `verify` with the old hash string | Benchmarked memory/time cost; fresh salt for replacement hash |
| **bcrypt** | `hash(newPassword, cost)` usually generates a fresh 16-byte salt embedded in the bcrypt string | `compare(oldPassword, storedHash)` reads old salt/cost | Many versions process only the first 72 bytes; never truncate silently |
| **scrypt** | Caller or wrapper generates a fresh CSPRNG salt, storing N/r/p and digest | Compute with stored salt/cost, compare output safely | Watch peak memory, concurrency limits, and record-derived params |
| **PBKDF2-HMAC** | Caller generates a fresh CSPRNG salt, storing PRF/iterations/dkLen | Compute with old salt/iterations/PRF, compare digest timing-safely | Primarily CPU-bound; never replace with direct SHA-256 |

Do not assume "bcrypt's 22-character salt must stay the same on change to preserve structure." A new bcrypt string contains **a different salt encoded into 22 characters**, while the **format length** of the hash remains compatible. Likewise, Argon2id can use a fresh salt and raise m/t/p simultaneously without needing a separate salt column if the hash string is self-describing.

### Input Length and Encoding

Password KDFs operate on bytes. The same Unicode password can encode differently if registration and verification follow different rules. A password-change flow must:

- Verify the **old** password using encoding rules compatible with the **old record**.
- Hash the **new** password using the documented **current** encoding rules.
- Never silently `trim`, alter case, or normalize passwords differently across endpoints.
- Enforce byte-length checks when using traditional bcrypt; 72 bytes does not equal 72 Unicode characters.
- Set input limits sufficient to protect resources without unreasonably blocking long passphrases.

If the system changes its encoding policy, never assume every legacy hash can verify under the new encoding without a compatibility step.

## 9. Why Hash Replacement Must Be Atomic and Race-Safe

Consider two parallel requests:

~~~text
T0: credential_version = 7, password = OldP

Request A: verifies OldP, prepares hash for NewP_A.
Request B: verifies OldP, prepares hash for NewP_B.

If updated unconditionally:
  A writes NewP_A
  B writes NewP_B
=> A may be told the change succeeded, yet only NewP_B ends up working.
~~~

Or Request A performs a **password change**, while Request B logs in with the old hash and performs a **cost-upgrade rehash**. If B overwrites after A, the old password could unintentionally be restored.

The solution is attaching `credential_version` or a hash-matching condition to the update and using **compare-and-swap (CAS)**:

~~~sql
-- Illustrative SQL: the application ensures safe parameter binding.
UPDATE account_credential
SET password_hash      = :new_hash,
    encoding_version   = :new_encoding_version,
    credential_version = credential_version + 1,
    changed_at         = :server_time
WHERE account_id = :account_id
  AND credential_version = :observed_version;
~~~

If the updated row count is **0**, the record changed or the account is no longer in the expected state. Never report password change success merely because the new hash was computed; **fail safely**, require reauthentication, or resolve conflicts per policy. If the update succeeds, the new version must be recorded so active sessions or in-flight tasks detect that the credential changed.

### Do Not Hold Database Locks While Running the KDF

Argon2id, scrypt, bcrypt, or PBKDF2 are designed to be resource-intensive. Starting a transaction and locking the credential row throughout the KDF run invites lock contention, timeouts, or DoS. Typically:

1. Read the credential and version.
2. Run verification/hashing outside any long transaction, under compute-rate limits.
3. Commit **one short conditional update**.
4. Handle session revocation and outbox notifications under a consistent protocol.

If business rules require audit or session revocation to be tightly coupled with the update, store version/epoch markers and outbox events in the same transaction, then execute session invalidation synchronously or asynchronously per the threat model. **Simply enqueuing an event does not prove every token is immediately revoked**; define effective timing and failure handling explicitly.

## 10. Session Management After Password Change

Changing credentials is a major security event. An account may have multiple devices, refresh tokens, remember-me cookies, or temporary MFA sessions. Policy must specify how each is handled:

| Session / Object Type | Decision to Define |
|---|---|
| Current session used to change password | Keep with appropriate reauthentication, require re-login, or reissue session ID? |
| Sessions on other devices | Revoke all, or offer an option to sign out all devices? |
| Refresh tokens / remember-me | Invalidate when `credential_version` increments? |
| Self-contained access tokens | Is there an epoch/version check or denylist to revoke validity? |
| In-progress MFA/challenge sessions | Require restart if the credential changes mid-authentication? |
| Open connections / long-running tasks | Use credential version or revocation signals to reject stale authority? |

**There is no single behavior for every product.** However, if a password change responds to suspected account takeover, leaving all old sessions active indefinitely is a severe risk. The system must be able to revoke sessions and tokens commensurate with risk, and keep credential changes consistent with authorization checks across other APIs.

### Credential Epoch Example

~~~text
account:
  credential_version = 9

session:
  authenticated_credential_version = 8

If policy requires sessions to always match credential version:
  version 8 != version 9 -> session requires reauthentication/revocation
~~~

This model only works if verification points check the version at an appropriate cadence rather than trusting a long-lived self-contained access token with no revocation capability. Incrementing the version does not automatically invalidate an offline token if the consumer never checks for changes.

## 11. New Password Differing from Old: Is a Fresh Salt Enough?

No. **A fresh salt makes the hash differ**, but does not ensure the new plaintext differs from the old plaintext. To prevent "no-op" password changes, the application can require `P_new != P_current` per policy, or check that the new password is not among breached passwords.

### How to Compare New and Old Passwords?

If the user provides both current and new passwords, the system can check the "differs from current" condition inside the protected processing context. Alternatively, it can call `verify(newPassword, currentHash)` to see whether the new password matches the current record, though that costs an extra KDF run and must fit within the resource budget.

Illustrative logic:

~~~text
old password verified = true
candidate new password passes policy = true

if new password is equivalent to old password under encoding policy:
    reject password change under no-reuse policy
else:
    create NEW hash with NEW salt
~~~

Note: with bcrypt's 72-byte limit in certain implementations, plaintext comparisons by character count that ignore byte truncation may fail to reflect **the password actually processed by the KDF**. Control length/encoding upfront and avoid hashes with silent truncation risks.

### Should a List of Old Passwords Be Stored?

If an organization restricts reusing a number of previous passwords, **never store plaintext or unsalted fast hashes** of those passwords. You can store a bounded history of individually salted password hashes and verify the candidate password sequentially using the library; this increases KDF cost and data sensitivity, so bound the record count, retention period, read permissions, and compute budget while aligning with policy. Never retain history indefinitely just because "more feels safer."

In many cases, long/unique password policies, common/breached password checks, password managers, and MFA deliver greater security value than arbitrary, non-risk-based scheduled password rotations.

## 12. When the Old Password Hash Uses an Obsolete Algorithm

A single table may hold records from multiple eras:

~~~text
user A: bcrypt $2b$10$...
user B: Argon2id m=...,t=...,p=...
user C: PBKDF2-HMAC-SHA-256, iterations=...
user D: legacy SHA256(password), unsalted
~~~

When the user changes their password:

1. **Verify the current password using an allowed legacy algorithm**, matching the record's salt/cost/encoding. For unsalted legacy records, verify only within a controlled compatibility path.
2. **Hash the new password under current policy**, such as Argon2id with a fresh CSPRNG salt; never reuse the old salt or use `SHA256(password)` for new storage.
3. **Store the complete self-describing hash string** or full metadata schema, and increment `credential_version`.
4. **Never re-hash a legacy digest string as if it were the new password.** That is not equivalent to `Argon2id(password)`.
5. Plan for accounts that never return and for incidents where old hashes leaked; changing algorithms after an incident does not erase old copies in an adversary's hands.

Password change is a good opportunity to upgrade algorithm, cost, and salt **all at once**. If pepper is used, the new record must use the active pepper version per the evaluated design, while verifying the old hash still uses its corresponding pepper version. Rotating pepper also carries operational cost, unlike rotating public salts.

## 13. Performance: One Change Can Run Two or More KDFs

Unlike registration, which only hashes the new password, a password-change endpoint typically runs:

~~~text
1. KDF verify current password   --> cost of old record
2. KDF hash new password         --> cost under current policy
3. (optional) history verifies   --> added cost per checked hash
~~~

With Argon2id, each operation can consume tens of MiB of RAM or more depending on parameters. Running two operations **sequentially** has a different peak memory footprint than running two **concurrently**; benchmarks must measure the full password-change path, not just a single `hash` call.

### Controlled Budget Example

Assume **strictly for capacity planning**:

- Argon2id configured with memory cost \(M=64\) MiB per hash operation.
- Server allows at most \(C=6\) concurrent KDF tasks.
- Each task averages \(W=0.2\) seconds on measured infrastructure.

Configured working memory when all six slots are busy:

\[
RAM_{\text{KDF}}\approx C\times M=6\times64=384\ \mathrm{MiB}.
\]

This is not total RSS or minimum RAM for the whole application; overhead, threads, heap, caches, OS, and headroom still apply. 0.2 seconds is an **illustrative benchmark assumption**; real cost depends on CPU/RAM quotas, contention, library, and load conditions.

If each change requires both verify and hash, sequentially the KDFs alone take about `0.4 s` **under the example assumptions**, excluding I/O, MFA, queuing, or concurrency. Cap changes/second, concurrent KDF operations, and queue depth. Never auto-lower cost under high CPU, as doing so can mint weak hashes during abuse spikes.

## 14. Common Mistakes with Salts on Password Change

| Mistake | Consequence | Fix |
|---|---|---|
| Reusing registration salt for new hash | Violates per-hash isolation rule | Generate a fresh CSPRNG salt on every `hash` |
| Generating a new salt before verifying old password | Valid passwords fail to match | Verify using the **stored hash**, including old salt and cost |
| Using email, timestamp, or account ID as salt | Deterministic/predictable salt, reusable | Let the password KDF library generate a unique salt |
| Hiding salt in KMS and sharing across the system | Confuses salt with pepper, loses per-hash uniqueness | Public salt in record; separate secret pepper if used |
| Assuming different hash implies plaintext changed | Fresh salt alone makes hashes differ | Enforce password-reuse checks separately |
| Using plain SHA-256 because password change is CPU-heavy | Hash too fast against offline guessing | Standard KDF, benchmarked work factor, and rate limits |
| Generating new hash but updating DB unconditionally | Race can overwrite concurrent change/reset | CAS/transaction on `credential_version` |
| Reporting success once hash computes, before commit | False notice to user, credential unchanged | Report success only after confirmed update |
| Ignoring prior sessions/tokens | Attacker retains hijacked session | Revocation policy, epoch, and verified reauthentication |
| Holding plaintext password in a queue to hash later | Increases exposure risk in durable storage | Hash inside a controlled request path, never persist plaintext |
| Manually editing `$2b$10$` to `$2b$12$` in a bcrypt hash | Hash no longer matches any real derivation | Hash from user-supplied plaintext with fresh salt |
| Believing a fresh salt neutralizes leaked old hashes | Adversary still holds the historical copy | Assess incident, force real password change, revoke sessions |

## 15. Practice Scenarios

### Scenario A — Password Change Reusing the Salt

An application reads the salt from the current Argon2id hash and reuses that exact salt to hash the new password.

**Assessment:** The new hash will still compute and verify, but the design breaks the rule of a unique salt for **each credential generation**. Have the library generate a fresh random salt. There is no need to query the database to confirm the new salt differs from all historical salts because a properly seeded 128-bit CSPRNG suffices.

### Scenario B — User Changes to the Exact Old Password

The system creates a new hash with a fresh salt, sees the hash string looks completely different, and concludes the user picked a different password.

**Assessment:** Wrong conclusion. **Different hashes** can stem from **different salts**. If policy requires the new password to differ from the current password, verify that condition directly in a secure context rather than comparing new/old hash strings.

### Scenario C — Two Devices Change Simultaneously

Device A sets `NewA`, Device B sets `NewB`, and both verify the old password before either commits.

**Assessment:** Only one request should commit if both observed the same `credential_version`. The other encounters a conflict and must reauthenticate. Without CAS, reporting success to both produces unpredictable behavior and can override the account owner's action.

### Scenario D — Password Change After a Database Leak

Last month's database containing low-cost bcrypt hashes was exfiltrated. Today the application increases cost and generates a fresh salt, but allows users to keep the same password.

**Assessment:** New hashes are better protected, yet the old copy remains crackable by the adversary. If a password was exposed/cracked, a fresh salt is not enough. Evaluate forcing a distinct password, notifying users, checking for takeover, and revoking sessions appropriately.

### Scenario E — Password Changed While Keeping All Refresh Tokens

A user changes their password after spotting an unfamiliar login session. The backend updates only the hash and leaves all issued refresh tokens intact.

**Assessment:** The password change may fail to stop an adversary holding a refresh token. The design must invalidate tokens/sessions per the threat model and clarify when credential changes take effect across token-based APIs.

### Scenario F — Verifying Old Password with New Parameters

An old bcrypt record stores cost 10, while the application now uses cost 12. The password-change endpoint tries to recompute the old hash at cost 12 to verify the current password.

**Assessment:** Wrong. Verification must read **cost and salt from the old record**. After verification succeeds, hash the new password at cost 12 with a fresh salt; never alter old hash metadata before verifying.

### Scenario G — Skipping Current Password Because a Cookie Exists

The password-change page permits this sensitive operation using a week-old session cookie without requiring reauthentication.

**Assessment:** If the cookie is stolen or the victim leaves a device unlocked, an adversary can change the password. Require sufficiently fresh reauthentication and MFA/appropriate methods, CSRF protection, and credential-change monitoring; never implicitly trust long-lived sessions.

## 16. Acceptance Test Suite

| Test Case | Expected Result |
|---|---|
| Successful change from password A to B | A no longer verifies on new credential; B verifies; fresh salt used |
| Hashing the same password and policy twice | Hashes normally differ due to fresh salt; both verify against that password |
| Wrong current password entered | Hash/version unchanged; safe error returned, attempts rate-limited |
| Missing session or session too stale for sensitive action | Change blocked until sufficient reauth occurs, even if new password is valid |
| CSRF with session cookie | Requests lacking valid token/origin blocked per policy |
| New password violates policy or matches old | Properly rejected; no insecure credential created |
| Old hash uses low-cost bcrypt/Argon2id/PBKDF2 | Verified accurately per old metadata; new hash uses current policy and fresh salt |
| Corrupted hash record or unknown cost/algorithm | Fail closed, no crash or unbounded memory allocation |
| Unicode, long byte sequences, whitespace passwords | Consistent encoding, no silent trim/truncate; bcrypt 72-byte limit checked |
| Two concurrent password-change requests | CAS prevents overwrite; conflicting request is not reported as succeeded |
| Password change overlapping login rehash | Rehash overwrite does not restore the old password |
| Hash updated successfully but notification fails | Credential remains consistent, controlled outbox/retry without infinite duplicates |
| Post-incident password change | Sessions/tokens handled per policy; leaked old hash copy is not treated as retroactively safe |
| KMS/pepper unavailable (if configured) | Never drop pepper to accept verification or mint a weaker hash |
| Concurrent change/login/signup load | KDF/CPU/RAM bounds and finite queues respected, work factor never silently lowered |
| Inspect logs, queues, crash reports, and audits | Contain no plaintext passwords, pepper, tokens, or unnecessary full hashes |
| Post-change login from another device | Behavior matches session/refresh-token revocation policy and credential epoch |

Tests must not check only `oldHash !== newHash`, because two hashes can differ **solely due to salt**, even when plaintext did not change. Verify **change authorization, verification correctness, fresh salt, atomic update, and session handling**. Load tests must measure the real path including old-password verification, new-password hashing, MFA, database writes, and overload handling.

## 17. Pre-Production Checklist for Password Change

- [ ] New hash always uses a **fresh CSPRNG salt**; never reuse salts per account or copy salt from the previous hash.
- [ ] Current password is **verified using the stored salt/cost/algorithm**, never generating a fresh salt during verification.
- [ ] New password is hashed by Argon2id, bcrypt, scrypt, or PBKDF2-HMAC per **current policy**, never plain SHA-256.
- [ ] Never store plaintext passwords, decrypt hashes to recover passwords, or transmit passwords in logs/queues/emails.
- [ ] Unicode, byte length, and bcrypt 72-byte rules are documented and consistent across versions.
- [ ] Enforce recent reauthentication, risk-based MFA, session/CSRF checks, and rate limiting on the change endpoint.
- [ ] Enforce password reuse prevention when required; never compare two differently salted hashes to conclude plaintext changed.
- [ ] Store full algorithm, salt, and cost in self-describing strings/schemas and support verifying valid legacy hashes.
- [ ] Implement `credential_version` or CAS, short transactions, and conflict handling for concurrent changes/resets/rehashes.
- [ ] Define policies for session/refresh-token revocation and credential epoch checks; report success only after valid commit.
- [ ] Emit audit events, secret-free security notifications, and failure handling for notification delivery.
- [ ] Benchmark verify + new hash cost, cap concurrent KDFs, and never reduce cost under overload.
- [ ] If old hashes ever leaked, separately assess old-copy risk and require genuine password changes/incident response.
- [ ] Test fresh salts, wrong old passwords, expired sessions, CSRF, races, migrations, Unicode, KMS, and revocation.

**Conclusion:** A **fresh salt on password change** is a simple yet vital principle: whenever the application **creates a replacement password hash**, generate a fresh random salt via CSPRNG, use a vetted password KDF, and store complete verification metadata. Meanwhile, **verifying the current password must use the exact stored old salt and parameters**, never a new salt. A secure design also requires reauthenticating change authority, curbing password reuse, updating credentials atomically, managing sessions post-change, and planning hash upgrades. A fresh salt isolates records; **work factors, unpredictable passwords, and account lifecycle protection** complete the defense.
