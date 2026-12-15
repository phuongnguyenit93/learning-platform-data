# Rehash After Verification: Upgrading Password Hashing Parameters Without Losing Passwords

## 1. The Problem: Right Password, Outdated Hash Configuration

A learning platform stores passwords securely under the policy active when users registered. Accounts created years ago may hold Argon2id hashes with lower memory cost than current configuration, older bcrypt costs, or PBKDF2 with fewer iterations. As hardware advances and the system raises security standards, those verifiers must be migrated to the new configuration.

There is an important constraint: **the database stores only password hashes, salts, and metadata—not the original passwords**. The system cannot produce `Argon2id(new_password)` from an old bcrypt/PBKDF2 verifier merely by editing the `algorithm` or `cost` column.

**Rehash after verification** (*rehash after successful verification*) solves this problem: when a user enters a password and the system has **successfully verified it using the old record's algorithm, salt, work factor, and input rules**, the application can use **that verified candidate password** to create a new verifier with the stronger configuration and a fresh random salt, then safely update the database.

The lesson **"Rehash after verification"** belongs to the **Parameter upgrade** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The entire module covers storing and verifying passwords against offline guessing risks, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, salting, tuning costs, upgrading hashes, and protecting the login flow.

After this lesson, you will be able to:

1. Distinguish **verify, rehash, password change, password reset, and algorithm migration**.
2. Explain clearly why rehashing is only possible with a **verified candidate password**, never from an old hash alone.
3. Decide **when a profile genuinely needs upgrading**, avoiding unintended work factor downgrades when library defaults change.
4. Design a verify-then-rehash flow with **historical input policies, MFA, rate limiting, and CPU/RAM bounds**.
5. Use **conditional updates/compare-and-swap** to prevent rehashing from overwriting concurrent password changes or resets.
6. Roll out in phases, measure impact, ensure rollback safety, and test older hash versions.

**Core takeaway:** verify passwords using the **old rules**, generate new hashes using the **approved target policy**, persist **conditionally**, and never conflate rehashing with a user changing their secret.

## 2. Distinguishing Actions Commonly Lumped Together as "Changing the Hash"

| Action | Where does password input come from? | Changes the secret the user remembers? | Metadata/lifecycle |
| --- | --- | --- | --- |
| **Verify password** | Candidate password from request | No | Uses historical salt/cost/encoding; generates no new salt |
| **Rehash same password** | Candidate password **just verified matching** | **No** | New verifier, fresh salt/cost; preserves `password_changed_at` |
| **Raising cost in metadata** without rehashing | No password | Does not produce a valid verifier | **Wrong**: never manually edit iterations/`m,t,p` in a hash |
| **Password change** | New password after sufficient user authentication | **Yes** | New hash, fresh salt, updates `password_changed_at` and credential version |
| **Password reset** | New password after verified recovery process | **Yes** | Purpose-bound, short-lived, single-use recovery token; handle sessions/MFA |
| **Algorithm migration** | Usually verified password or new password via reset | May keep secret unchanged | Moves bcrypt/PBKDF2/scrypt to Argon2id per migration strategy |
| **Pepper rotation** | Depends on formula/verify support and key management | Usually no | Requires key versioning, KMS/HSM, not just DB edits |

A new hash can be created today while the **password remains the passphrase the user chose two years ago**. Thus `hash_updated_at` and `password_changed_at` have different meanings.

### 2.1. Passwords Cannot Be "Decrypted" From Hashes

Wrong:

```text
stored_hash = bcrypt(password)
password = decrypt(stored_hash)          # Does not exist.
new_hash = Argon2id(password)
```

Wrong in another way:

```text
new_hash = Argon2id(stored_bcrypt_hash)
```

The second approach only hashes **a string representing the old hash**, not the original password. If a copy of the old verifier leaks, it could become a password-equivalent secret or break compatibility with what the user enters. Do not treat "hash of a hash" as standard migration.

Right:

```text
1. Receive candidate password over a secure channel.
2. Verify using stored_hash + exact historical algorithm/salt/cost/input policy.
3. If matching and policy permits upgrade:
      new_hash = Argon2id.hash(verified_password, fresh_salt, new_cost)
4. Conditional UPDATE, never overwriting newer changes.
```

## 3. Why Must Verification Use Historical Salt and Parameters?

A password verifier is an **output tied to the algorithm and parameters used at creation**. For Argon2id, the PHC format typically looks like:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

The string above is a **format template**, not a real verifier. It records variant, version, memory cost, time cost, parallelism, salt, and result. Bcrypt hashes typically carry version prefixes and cost; PBKDF2/scrypt may store metadata in custom formatted strings or separate columns depending on the library.

A proper verification takes the form:

```text
stored = (algorithm_old, salt_old, cost_old, digest_old, input_policy_old)
candidate = password just entered by user

prepared = transform(candidate, input_policy_old)
matched = verify_with_legacy_algorithm(stored, prepared)
```

Never:

- Generate a fresh random salt, hash the candidate, and **compare full hash strings** against the old record.
- Use current cost profile to **interpret** an old verifier with a different cost.
- Ignore legacy hash `input_policy` metadata and silently `trim()`, `casefold()`, or NFC/NFKC-normalize.
- Let clients send `algorithm=sha256` or `iterations=1` to choose the verifier.
- On old verifier failure, try every conceivable algorithm or normalization.

**The server's parser and registry** must select the right allowlisted historical verifier with cost bounds enforced before calling the KDF. Unknown formats or corrupt hashes require safe error handling and appropriate recovery paths, with no bypasses.

## 4. Which Parameters Are Upgraded in Common KDFs?

| Algorithm | Key parameters | Strengths and limits to review |
| --- | --- | --- |
| **Argon2id** | `memory_cost (m)`, `time_cost (t)`, `parallelism (p)`, salt, output length | Memory-hard; each verify/rehash can consume substantial RAM |
| **scrypt** | `N`, `r`, `p`, salt, derived-key length | Memory-hard; memory caps and concurrency must be evaluated |
| **bcrypt** | `cost` (logarithmic), salt, prefix/variant | Cost raises computation; many libraries have ~72-byte limit issues |
| **PBKDF2-HMAC-SHA256** | `iterations`, PRF, salt, output length | Used when policy/provider aligns; often requires many HMAC rounds |

**Salts must differ for new hashes** and be generated via CSPRNG, even when the password did not change. Salts need not be secret and can be stored inside the verifier string or metadata. **Work factors** must be chosen from policy, timing experiments, and system CPU/RAM capacity—not by simply picking the largest possible number.

### 4.1. No Absolute Universal Cost Yardstick

You cannot compare `bcrypt cost=12` against `PBKDF2 iterations=600000` by comparing two numbers; their computational models differ. Even within Argon2id, `m,t,p` present tradeoffs without a simple "which number is larger" ordering across all configurations.

Therefore, parameter upgrades should be expressed via **application-approved versioned profiles**, for example:

```text
legacy_argon2id_2023:   m/t/p per prior release profile
legacy_bcrypt_2b:       cost per historical record
current_argon2id_v3:    m/t/p per current benchmarks and policy
```

These are **illustrative names**, not a default parameter table for every service. The registry defines which profiles are allowed to verify, which are allowed to **create new**, and which migration transitions are valid.

### 4.2. A Newer Library Does Not Guarantee a Stronger Profile

When upgrading `argon2-cffi` or a runtime, library defaults can change. An API like `check_needs_rehash` may report "differs from current configuration", yet **different does not mean better**. If a new configuration accidentally lowered memory/time cost, blind auto-rehashing could weaken verifiers en masse.

The application must confirm an **approved target policy** before calling `hash()`. Check profile IDs, eligible source profiles, and migration versions rather than relying solely on the library reporting a difference.

## 5. Decision Rules: When Should Rehashing Happen?

Rehashing is **resource-intensive and mutates authentication data**, so it does not necessarily run on every login.

A sound policy typically checks:

1. **Password verification succeeded** against the current or an allowed legacy verifier.
2. Account is not in **compromised, forced-reset, suspended**, or special-workflow state.
3. Current hash belongs to a **known trustworthy profile** on an approved migration path.
4. New profile is **not weaker** per vetted policy.
5. System has **KDF budget** to run an extra hash without overloading.
6. Database write path uses **CAS/transactions** to avoid overwriting concurrent password changes/resets.
7. If switching algorithms/formats, both **rolling deployments and rollbacks** can read the new hash.

| Check outcome | Action |
| --- | --- |
| Wrong password | Reject; **do not rehash** |
| Right password, hash already at target profile | No rehash needed |
| Right password, legacy profile on allowlist | Rehash per policy if risk/load conditions allow |
| Right password, account suspected compromised | Prioritize step-up/recovery; never treat rehash as resolving compromise |
| Malformed hash or no trusted verifier | Do not guess blindly; recovery/investigation |
| KDF quota full | Defer upgrade per policy, do not lower cost; login still enforces auth checks |
| KMS/pepper unavailable | Do not omit pepper, do not report verification succeeded |

### 5.1. "Rehash After Verification" Is Not Always "Rehash Only After MFA"

**Verifying the password** and **completing MFA login** are distinct events. Two layouts must be weighed:

- **After password verify, before MFA:** the candidate password is still in-request; you can rehash immediately and clear plaintext early. However, an attacker knowing the password without passing MFA can trigger extra KDF load; account state and risk policy must still be checked, and **no full session may be issued**.
- **After full MFA/login:** cuts rehash work from incomplete attempts. However, **never persist plaintext passwords in sessions, databases, queues, or background jobs** waiting for MFA. If the secret is gone from memory, skip rehashing this time or re-prompt for the password in another valid flow.

There is no single order for all systems; choose based on threat model, secret lifetime, and compute capacity. **Invariant:** never rehash on failed verify, never rehash from an old hash, and never use rehashing to skip MFA.

## 6. End-to-End Flow From Verification to Upgrade

```mermaid
flowchart TD
    A["POST /login with password over TLS"] --> B["Validate body, rate limit, KDF quota"]
    B --> C["Lookup account + stored profile and input policy"]
    C --> D{"Hash/profile valid and allowed?"}
    D -->|No| E["Safe rejection or verified recovery"]
    D -->|Yes| F["Verify with historical algorithm, salt, cost"]
    F --> G{"Password matches?"}
    G -->|No| H["Generic error response, no session"]
    G -->|Yes| I["Evaluate credential state, MFA/risk policy"]
    I --> J{"Eligible for rehash?"}
    J -->|No| K["Continue per login policy"]
    J -->|Yes| L["Reserve KDF budget, hash verified password with new profile"]
    L --> M["Fresh salt; conditional update against old version"]
    M --> N{"Update succeeded?"}
    N -->|No| O["Conflict: reload state, do not overwrite"]
    N -->|Yes| P["Record minimal metrics/audit"]
    O --> K
    P --> K
    K --> Q["Issue session only after MFA/authorization/risk policy"]
```

The diagram shows **logical flow**, not a copy-paste endpoint. In production, if credential version changed between verification and session issuance, the application must **re-evaluate authentication validity before granting access**. A just-completed password reset can invalidate an earlier password verification even when the CAS rehash properly refused to overwrite.

### 6.1. Limiting Account Enumeration

The application must not return "hash too old, upgrading to Argon2id" for existing accounts and "no such account" for nonexistent identifiers. Public errors must be uniform, with profile details restricted to access-controlled internal logs/metrics.

Using a dummy verification to reduce timing differences still consumes CPU/RAM; enforce rate limits and concurrency budgets **before** executing it. Different runtimes between old and new hashes can leak account-type side channels; balance risk and performance for your environment.

## 7. Python Example: Verifying and Detecting Argon2id Rehash Need

This is an **educational** example using `argon2-cffi`, assuming the current profile is already **evaluated and approved**. It omits full database, MFA, session, limiter, and KMS components.

```python
from dataclasses import dataclass
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


# Values only illustrate how to PIN configuration.
# Must be re-benchmarked for real CPU/RAM, load, and policy.
CURRENT_ARGON2ID = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB ~ 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


@dataclass(frozen=True)
class VerificationOutcome:
    password_verified: bool
    proposed_rehash: str | None
    needs_rehash: bool


def verify_and_propose_argon2id_rehash(
    stored_hash: str,
    candidate: str,
    *,
    legacy_profile_is_approved: bool,
    target_profile_is_approved: bool,
    rehash_budget_available: bool,
) -> VerificationOutcome:
    # Assumes input_policy unchanged and valid Argon2id hash.
    # Production must validate profile, size, version, cost,
    # algorithm, and account state before calling KDF.
    if not legacy_profile_is_approved:
        return VerificationOutcome(False, None, False)

    try:
        CURRENT_ARGON2ID.verify(stored_hash, candidate)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return VerificationOutcome(False, None, False)

    # Different profile != stronger. Target policy is server-managed.
    different = CURRENT_ARGON2ID.check_needs_rehash(stored_hash)
    if not different:
        return VerificationOutcome(True, None, False)

    # Never silently downgrade cost due to changed library defaults.
    if not target_profile_is_approved or not rehash_budget_available:
        return VerificationOutcome(True, None, True)

    # API generates a fresh CSPRNG salt on every hash call.
    new_hash = CURRENT_ARGON2ID.hash(candidate)
    return VerificationOutcome(True, new_hash, True)
```

Concept check example:

```python
old_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=19456,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

synthetic_password = "Test-Only-Long-Passphrase!🔒"
old_hash = old_hasher.hash(synthetic_password)

result = verify_and_propose_argon2id_rehash(
    old_hash,
    synthetic_password,
    legacy_profile_is_approved=True,
    target_profile_is_approved=True,
    rehash_budget_available=True,
)
assert result.password_verified
assert result.needs_rehash
assert result.proposed_rehash is not None
assert CURRENT_ARGON2ID.verify(result.proposed_rehash, synthetic_password)
assert result.proposed_rehash != old_hash
```

**Limitations of the example:**

- `old_hasher` generates the old-profile hash **in the same runtime**. Real compatibility tests require fixtures **generated by the historical library versions actually used**.
- `legacy_profile_is_approved` and `target_profile_is_approved` are **server-side decisions**, not client-supplied booleans. Production should use profile IDs plus a trusted registry rather than bare flags.
- The function only proposes a hash string; **it does not write to the DB**. Never save `candidate` into background jobs, caches, logs, or sessions.
- `check_needs_rehash` checks parameter difference, **not strength**; migration policy owns the upgrade decision.
- If the new KDF fails due to insufficient RAM, monitor and follow availability policy; **never** fall back to a weaker hash to "let it through".
- For MFA-enabled accounts, `password_verified=True` does not issue a full session.

### 7.1. Do Not Overwrite Hash if Rehash Cost Was Not Reserved

A valid login may have to run **two KDF calls**: verifying the historical hash then rehashing under the new profile. Trying to rehash everyone simultaneously during rollout can breach latency and RAM thresholds. Reserve a dedicated budget or use a shared semaphore; bound queues; never store plaintext passwords in message queues for deferred processing.

## 8. Migration Path From bcrypt/scrypt/PBKDF2 to Argon2id

Not every upgrade merely tweaks parameters within one algorithm. You may want to retire outdated hashes:

```text
credential.profile_id = "bcrypt_2b_legacy"
credential.hash_value = "... bcrypt ..."

candidate_password is verified via legacy bcrypt adapter.

If valid and policy allows:
    new_record.profile_id = "argon2id_current"
    new_record.hash_value = Argon2id.hash(candidate_password)
    new_record.input_policy = consistently handled input policy
    CAS(old_record, new_record)
```

### 8.1. Verifier Registry Must Be Server-Controlled

| Historical profile | How to handle |
| --- | --- |
| Old Argon2id profile | Verify using `m/t/p` in PHC hash, then rehash when permitted |
| Old bcrypt variant | Verify with version-accurate library/semantics, especially long inputs |
| Old scrypt profile | Verify using stored `N/r/p`, salt, and input policy, with memory cap |
| Old PBKDF2-HMAC-SHA256 | Verify using historical PRF, salt, and iterations; constant-time compare if custom verifier |
| Hash missing metadata/unknown | **Never guess** the algorithm; investigate or use verified reset/recovery |

Never allow frontends to submit `algorithm="bcrypt"` or `iterations=1` to steer verification. If historical metadata is corrupted, never "try every algorithm until one matches"; that is an unauditable fallback that can weaken policy and enable DoS.

### 8.2. PBKDF2/scrypt Require Dedicated Metadata Without a Standard Format

PBKDF2 record example:

```text
algorithm: pbkdf2_hmac_sha256
input_policy: raw_utf8_v0
salt: binary or defined encoding
iterations: actual round count used
digest: fixed-length output
```

During verification, **never substitute current iterations** for the old iterations. Once matched, generate a new Argon2id hash with its own fresh salt and target profile. If the system operates under compliance rules mandating a specific KDF/provider, the target algorithm must satisfy those rules.

### 8.3. Bcrypt and the 72-Byte Issue

Many historical bcrypt implementations consume at most **72 input bytes**, not 72 characters. Example:

```python
password = "🔒" * 19
assert len(password) == 19
assert len(password.encode("utf-8")) == 76
```

Some older library versions **silently truncate**; newer versions throw an exception on long passwords. When verifying legacy bcrypt, know exactly how your app originally processed strings and provide an **approved, bounded** compatibility path. Never keep generating new bcrypt hashes with silent truncation.

When migrating to Argon2id after legacy verification, using the **exact candidate password** or exact bytes per historical input policy must be specified explicitly. Blindly changing normalization or dropping truncation changes the set of accepted passwords. Cases with unresolvable ambiguity may require a **verified password change/reset** rather than silently "patching" across variants.

## 9. Input Policy and Unicode Must Remain Compatible

Password KDFs process **byte sequences**. Users may enter precomposed/decomposed Vietnamese letters, emoji, whitespace, combining characters, or NULs. If the old profile used raw UTF-8 and the new uses NFC, you cannot claim "rehash same password" while changing the input policy without assessing impact.

```python
import unicodedata

composed = "\u00e9"
decomposed = "e\u0301"

assert composed != decomposed
assert composed.encode("utf-8") != decomposed.encode("utf-8")
assert (
    unicodedata.normalize("NFC", composed)
    == unicodedata.normalize("NFC", decomposed)
)
```

### 9.1. Two Choices That May Need Separation

| Legacy state | During KDF rehash | During user password change/reset |
| --- | --- | --- |
| `raw_utf8_v0` | May preserve **input policy** and change only algorithm/cost | May switch to `nfc_utf8_v1` per current policy |
| `nfc_utf8_v1` | Apply NFC identically to verify, changing only KDF/cost | Follow current policy or approved migration |
| Unknown custom encoding | Do not guess by eye/regex | Analyze provenance or verified reset |

Changing input policy during rehash can make a string that was **rejected by the old verifier** become valid, or lock users out on another device. That change is a **password-semantics migration** requiring dedicated design/testing, not a side effect of raising Argon2id memory cost.

### 9.2. Do Not Silently Strip Whitespace or Case-Fold

Avoid unversioned `strip()`, `trim()`, `lower()`, `casefold()`, accent removal, or Unicode conversions; these transformations can collapse distinct passwords together. Logins against legacy hashes must apply the exact historical input policy. Never apply a **new** password-length minimum to reject legacy password verification before users can migrate cleanly.

## 10. Database: Rehash Updates Must Prevent Overwriting Concurrent Changes

This is the most dangerous bug commonly introduced when writing rehash-on-login naively.

### 10.1. Race Scenario

```text
T1: Request A fetches hash of OLD password and verifies successfully.
T2: Request A starts computing Argon2id hash under new profile.
T3: Request B completes password reset, writes hash for NEW password.
T4: Request A finishes, runs UPDATE password_hash WHERE account_id.

If UPDATE is unconditional:
    NEW password hash is overwritten by OLD password hash.
    => Old password works again; reset is negated.
```

Do not write:

```sql
-- ANTI-PATTERN: ignores read state.
UPDATE accounts
SET password_hash = :rehash_result
WHERE account_id = :account_id;
```

### 10.2. Illustrative Compare-and-Swap (CAS)

Suppose the system stores:

- `password_hash` — current verifier string.
- `credential_profile_id` — profile defining algorithm and encoding.
- `password_secret_version` — increments when the **user actually changes/resets their password**, or credential is revoked per policy.
- `hash_revision` — increments when the verifier record changes due to rehash; used for CAS and maintenance history.
- `password_changed_at` — when user chose a new secret; **does not** change on rehash.
- `hash_updated_at` — when verifier was regenerated.

Illustrative SQL statement:

```sql
-- Run after password verified against the read record.
-- new_hash was generated with target Argon2id profile and fresh salt.

UPDATE accounts
SET password_hash = :new_hash,
    credential_profile_id = :target_profile_id,
    hash_revision = hash_revision + 1,
    hash_updated_at = :now
WHERE account_id = :account_id
  AND password_hash = :observed_old_hash
  AND credential_profile_id = :observed_old_profile
  AND password_secret_version = :observed_secret_version
  AND hash_revision = :observed_hash_revision
  AND must_reset_password = FALSE;

-- Check affected row count:
-- 1 row: rehash written against still-valid version.
-- 0 rows: conflict / state changed / migration already occurred.
--         Do not overwrite with old password. Re-check state.
```

Notes:

1. This SQL is **illustrative**; field names and syntax depend on the DB; production requires constraints, transactions, indexes, error handling, and tests.
2. Rehashing **does not update `password_changed_at`**, clear compromise/forced-reset flags, or revoke/restore sessions like a **password change**.
3. On a **real password change/reset**, increment `password_secret_version`, update `password_changed_at`, and handle sessions/refresh tokens per policy.
4. If hash metadata spans multiple tables/columns, all changes must be **atomic**; never leave a new `password_hash` paired with an old profile.
5. Never retry by dropping `WHERE` conditions after CAS fails. Simply read current state and re-decide via trusted logic—usually **no further rehash is needed**.

### 10.3. CAS Failure Does Not Mean a Session Can Still Be Issued

Suppose a real password reset occurred in Request B while Request A still holds an **old** password verification result. CAS rehash refuses to overwrite—good. Yet if the app still issues a full session to A from the stale result, it causes a **race against password revocation**.

Therefore, before issuing a session or completing authentication, check that secret/credential versions still match. If `password_secret_version` changed since verification, **discard the stale auth evidence or require re-verification per policy**, never using a pre-reset match to bypass a new credential.

## 11. CPU/RAM Budgeting for Verify + Rehash

A normal login requires one KDF verification. When rehashing, it may need **an extra hash at a higher cost**. With a large pool of legacy accounts, rollout can trigger load spikes right at peak hours.

### 11.1. Rough Argon2id RAM Estimate

For illustration only, suppose an Argon2id profile uses about **64 MiB working RAM per hash** and an instance allows at most **24 concurrent KDF tasks**:

```text
24 × 64 MiB = 1,536 MiB ≈ 1.5 GiB
```

This excludes memory overhead, runtime, queues, connections, other verify tasks, native allocators, and page cache. Never pick concurrency caps from this arithmetic alone; measure **peak RSS, CPU, p95/p99 latency, throughput, timeouts, and OOMs** on a production-like image.

### 11.2. Defensive Layers to Include

| Layer | Purpose |
| --- | --- |
| Per-account, source, and global rate limits | Curb brute force, spraying, credential stuffing, and rehash abuse |
| Pre-KDF admission control | Prevent running KDFs for unbounded requests |
| Semaphore/concurrency cap | Bound instantaneous RAM/CPU |
| Dedicated rehash quota | Prevent migration from starving login capacity |
| Bounded timeouts/queues | Prevent long queues and keeping passwords in RAM too long |
| Benchmarked target profile | Control latency instead of trusting unvetted defaults |
| Metrics and feature flag | Pause rehashing under overload while continuing to verify accurately |

### 11.3. When Resources Are Insufficient

Never **lower cost** on Argon2id/scrypt or PBKDF2 rounds just to rehash faster. You can:

- Permit verification and complete valid authentication **without rehashing that time** if policy allows.
- Throttle rehash rates or per-instance/tenant quotas.
- Upgrade when the user logs in next.
- Plan capacity expansion or deployment changes.

**Never push plaintext passwords into background jobs** to rehash "when the server is idle". Job queues, retries, logs, persisted payloads, and worker memory all widen the leak surface. If separating execution, design so secrets are never persisted and authentication validity is enforced—never treat a queue as password storage.

## 12. Secret Leakage Risks During Rehashing

Rehashing is when the candidate password sits in memory for both verify and rehash. Never store this value in DBs, logs, traces, error reports, event buses, or telemetry.

### 12.1. What Commonly Gets Copied?

```text
HTTP body
  -> parser allocates string/bytes
  -> normalization/UTF-8 allocates another byte buffer
  -> legacy verify library may make native copies
  -> new Argon2id library may make native copies
  -> GC/heap may retain freed data temporarily
```

In Python, `str` and `bytes` are immutable and hard to zeroize; `bytearray` lets application-owned buffers be overwritten but **does not guarantee clearing native/runtime copies**. Best practice is **keeping plaintext lifetimes short, minimizing copies, never logging secrets, and controlling heap/core dumps**.

### 12.2. Password Hashing Does Not Replace TLS, MFA, or Session Security

Accurate verify/rehash does not stop attackers from stealing cookies, phishing OTPs, or hijacking recovery channels. Login flows still need:

- TLS/HTTPS, input bounds, rate limiting, and account state checks.
- MFA/step-up when account or action requires it.
- Secure cookies/sessions, rotated/revoked as needed.
- High-entropy, short-lived, purpose-bound, single-use reset tokens.
- Minimal logs free of passwords, peppers, full verifiers, or tokens.

Never treat an upgraded hash as proof that "the account is completely safe", especially if the user's password is guessable or already leaked.

## 13. Rehashing Does Not Make Weak Passwords Hard to Guess

Suppose a user picked `12345678`. Argon2id with a salt and strong work factor makes testing a candidate far more costly than direct SHA-256, yet **does not make the passphrase `12345678` any less predictable as a human choice**.

| Control | Risk reduced | What it does not solve |
| --- | --- | --- |
| Rehash to stronger Argon2id | Brute-force cost on leaked hash DB | Passwords leaked via phishing or reuse |
| Unique per-hash CSPRNG salt | Prevents duplicate verifiers and shared precomputed tables | Does not add entropy to the password itself |
| Weak/leaked password blocklist on set | Reduces guessable passwords | Does not replace online guessing defenses |
| Phishing-resistant MFA/passkeys | Reduces account takeover from password alone | Does not replace system password KDF |
| Rate limiting | Reduces online password attempts | Does not limit offline attackers with hash dumps |
| Incident response/password reset | Addresses evidence of compromise | Must not skip MFA/recovery policies |

If a password is confirmed leaked or an account shows compromise signs, **rehashing the same secret** does not address that attackers already know it. Require **verified password change/reset, session revocation, MFA review, and notifications**.

## 14. Pepper and Key Versioning During Rehash

A system may add a **pepper** stored outside the database, such as an HMAC/secret-key step per an approved design. A pepper is not a salt: it is a secret requiring access control and lifecycle management in KMS/secret manager/HSM.

### 14.1. Version Metadata

```text
credential_profile_id = legacy_argon2id_with_pepper_v1
pepper_key_id         = password-pepper-key-v1
password_hash         = <verifier>

Target:
credential_profile_id = argon2id_with_pepper_v2
pepper_key_id         = password-pepper-key-v2
password_hash         = <new-verifier>
```

This is a **metadata template**; exact pepper construction depends on system design. There is no "swap key ID string" in the database to turn an old hash into a new one.

### 14.2. Principles When Rotating Pepper Alongside Rehash

1. Verify using the **historical formula and pepper key version**, if policy still permits.
2. With a verified candidate password, create the new verifier using the **approved target formula/secret version**.
3. Write **new hash, new profile, and new pepper key version in the same transaction/CAS**.
4. Retain the old key until no records depend on it or a safe reset path exists; never delete old keys before readers can handle remaining accounts.
5. If KMS fails, **do not omit the pepper** or silently fall back to an unpeppered hash.

Never let callers choose key IDs or pass pepper secrets in requests; those belong strictly inside the backend trust boundary.

## 15. Multi-Version Deployment: Reader First, Writer Second

During rolling deployments, some instances run old builds while others run new builds. If a new instance **writes an Argon2id profile that older builds cannot verify**, a user may log in on Node A yet fail on Node B.

### 15.1. Compatibility Matrix

| State | Old node | New node | Policy |
| --- | --- | --- | --- |
| Verify old hash | Yes | Must have | Keep compatibility tests |
| Verify new hash | Possibly not | Yes | Do not enable new writer until all required readers support it |
| Rehash-on-login | Not yet | Available | Server-side feature flag, controlled rollout |
| Code rollback | May not understand new hash | Yes | Keep rollback builds able to read written formats |
| New schema metadata | Lacks column | Uses column | Additive/expand-contract schema where appropriate |

### 15.2. Suggested Rollout Procedure

1. Inventory current profiles/hashes, legacy account counts, input policies, pepper versions, and compatibility constraints.
2. Prepare **synthetic fixtures from historical libraries**; test old/new verifiers and KDF budgets.
3. Deploy **new readers** able to verify both old and new formats, while **keeping writers on the old format** until nodes are compatible.
4. Check metrics, login/MFA/reset APIs, and written data.
5. Enable rehash/new-hash writers via a **server-managed feature flag**, optionally canarying a slice of traffic.
6. Monitor exceptions, rehash rates, memory, latency, CAS conflicts, and remaining legacy accounts.
7. Once stable, expand rollout; retire legacy verifiers only when no accounts depend on them or verified resets exist.

### 15.3. Code Rollback Does Not Undo Written Hashes

Reverting the application to an older image **does not revert** verifiers already rehashed with a new algorithm or cost. If the rollback image cannot read the new format, it locks users out. Therefore, rollback plans must **preserve readability of already-written data**, or delay enabling new writers until outside the rollback window.

Never downgrade all hashes to weak configurations for easy rollback, never delete new profile metadata, and never "recover" by skipping password verification.

## 16. Observing and Operating Parameter Migrations

To verify rehashing works, collect **aggregated metadata metrics** without exporting verifiers or passwords.

| Metric | Meaning |
| --- | --- |
| `credential_profile_distribution` | Account shares in current/legacy/unknown profiles |
| `rehash_proposed`, `rehash_succeeded` | How many upgrades were proposed/committed |
| `rehash_skipped_due_to_budget` | KDF load capping migration rate |
| `rehash_cas_conflict` | Races with password change/reset or other nodes |
| `password_verify_failure_by_profile` | Detect regressions per historical algorithm |
| `password_verify_exception_rate` | Malformed hashes, library incompatibility, KMS outages |
| `password_verify_p95_p99` | Latency impact after raising cost |
| `argon2_memory_peak`, `kdf_concurrent_jobs` | RAM/CPU exhaustion risk |
| `mfa_completion_rate` | Do not confuse password verified with login completed |
| `account_recovery_request_rate` | Are users locked out by migration bugs? |
| `app_version`, `kdf_library_version` | Pinpoint failing canary/node |

Never log **passwords**, full salt+hash strings, peppers, reset tokens, session cookies, or OTPs. Cost/profile metadata helps internal auditing but requires access controls and retention limits. Very small profile cohorts can inadvertently reveal account identity; aggregate reporting must respect privacy policies.

### 16.1. Runbook When Error Rates Rise

1. Stop expanding rollout; if appropriate, **disable the rehash writer** via feature flag while retaining verification of already-written profiles.
2. Compare exceptions/login failures by profile and app version; reproduce with synthetic fixtures.
3. Inspect CPU/RAM, KDF queues, concurrency caps, timeouts, and KMS health.
4. Check Unicode/bcrypt >72-byte bugs, metadata parsers, and CAS scenarios.
5. If rolling back, ensure the **rollback build reads all written verifiers**.
6. Never resolve errors by returning "login success" on verify exceptions, skipping MFA, or silently lowering costs.

## 17. Test Suite for Rehash After Verification

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| RH-01 | Valid login with old Argon2id profile | Verifies against old hash, proposes rehash |
| RH-02 | Wrong password on old profile | Creates no new hash; issues no session |
| RH-03 | Hash already meets target profile | Does not rehash on every login |
| RH-04 | Library lowers default cost | Does not auto-downgrade due to `check_needs_rehash` |
| RH-05 | Historical bcrypt hash | Verifies exact variant/cost/encoding then migrates when eligible |
| RH-06 | Legacy bcrypt input > 72 bytes | Behaves per published policy; no silent truncation for new hash |
| RH-07 | Old PBKDF2 iterations | Verifies with historical iterations/salt, not new default |
| RH-08 | Historical scrypt N/r/p | Verifies exact metadata with memory cap |
| RH-09 | Malformed hash or unknown scheme | Safe failure, does not guess across algorithms |
| RH-10 | Argon2id metadata requesting excessive RAM | Rejected before KDF, no OOM |
| RH-11 | Composed/decomposed Unicode input | Follows historical input policy, no silent conversion |
| RH-12 | Password with leading/trailing spaces | Never silently trimmed/lowercased |
| RH-13 | Salt of new hash | Different CSPRNG salt per hash |
| RH-14 | Successful rehash of right password | Password still logs in using new verifier |
| RH-15 | Rehash of same password | `password_changed_at` unchanged |
| RH-16 | User resets password between verify and rehash | CAS fails, new hash not overwritten |
| RH-17 | User resets password before session issued | Old verify result invalidated by credential version |
| RH-18 | Two concurrent requests rehash same account | At most one CAS updates expected record; metadata intact |
| RH-19 | Rehash quota full | Plaintext not queued in background; skip/delay policy works |
| RH-20 | High KDF concurrency | Memory cap/queue/timeout keep load safe |
| RH-21 | Account with incomplete MFA | Rehash does not grant full session |
| RH-22 | Account with evidence of compromise | Rehash alone does not clear incident flag; reset/step-up enforced |
| RH-23 | Pepper v1 to v2 | Verifies with historical key, updates hash/key ID atomically |
| RH-24 | KMS unavailable | Does not omit pepper or grant login |
| RH-25 | Old node receives new hash | Reader compatibility or new writer still disabled |
| RH-26 | Rollback after canary | Rollback build still reads new format/profile |
| RH-27 | App interrupted between hash and DB update | Old hash still works, no half-written state |
| RH-28 | Hash and profile in two columns | Atomic update, no metadata drift |
| RH-29 | Request rate-limited before KDF | Runs neither verify nor rehash for blocked request |
| RH-30 | Logger/debugger on errors | Contains no password/full hash/pepper/token |
| RH-31 | Nonexistent account | Does not leak existence via body/status or noticeable timing |
| RH-32 | Long-dormant account | Verified reset/recovery path ready when retiring legacy support |

### 17.1. Tests for the Illustrative Helper

```python
def test_verified_password_can_be_rehashed():
    old = old_hasher.hash("Synthetic-passphrase-123!🔒")
    outcome = verify_and_propose_argon2id_rehash(
        old,
        "Synthetic-passphrase-123!🔒",
        legacy_profile_is_approved=True,
        target_profile_is_approved=True,
        rehash_budget_available=True,
    )
    assert outcome.password_verified
    assert outcome.proposed_rehash is not None
    assert CURRENT_ARGON2ID.verify(
        outcome.proposed_rehash, "Synthetic-passphrase-123!🔒"
    )


def test_wrong_password_never_produces_new_hash():
    old = old_hasher.hash("Synthetic-passphrase-123!🔒")
    outcome = verify_and_propose_argon2id_rehash(
        old,
        "wrong-password",
        legacy_profile_is_approved=True,
        target_profile_is_approved=True,
        rehash_budget_available=True,
    )
    assert not outcome.password_verified
    assert outcome.proposed_rehash is None


def test_rehash_budget_can_be_skipped_without_weakening_verify():
    old = old_hasher.hash("Synthetic-passphrase-123!🔒")
    outcome = verify_and_propose_argon2id_rehash(
        old,
        "Synthetic-passphrase-123!🔒",
        legacy_profile_is_approved=True,
        target_profile_is_approved=True,
        rehash_budget_available=False,
    )
    assert outcome.password_verified
    assert outcome.needs_rehash
    assert outcome.proposed_rehash is None
```

**Limitations of these unit tests:** they exercise illustrative code branches, not compatibility with hashes produced by libraries years ago. Test with **synthetic historical fixtures**, DB CAS transactions, MFA, session versions, concurrency, Unicode, pepper/KMS, and real load. Never run heavy benchmarks or fuzz production endpoints without authorization.

## 18. Case Study: Rehashing Resurrects a Just-Reset Password

A service uses this pattern:

```python
# ANTI-PATTERN: never use in production.
def login(username, password):
    account = load_account(username)
    if verify_old_hash(account.password_hash, password):
        if needs_rehash(account.password_hash):
            new_hash = hash_with_new_cost(password)
            save_hash(account.id, new_hash)  # UPDATE without CAS!
        return create_session(account)
    return unauthorized()
```

The dev team believed the code was "safe" because it verified the password before rehashing. However, when rehashing takes several hundred milliseconds, the user can complete a password reset in another concurrent request.

### 18.1. Three Bugs to Spot

1. **No CAS:** `save_hash` can overwrite the newly reset password with a hash of the old password.
2. **No credential version check before session issuance:** a stale verify result can still issue a session after the password was revoked.
3. **No MFA/risk policy visible:** `create_session` may grant a full session on password match alone or when the account requires a forced reset.

### 18.2. Fixing Layer by Layer

**Verifier layer:** verify only with allowed historical algorithms/metadata, bounded KDFs. On mismatch, stop; never hash anew.

**Policy layer:** select target profile from an approved allowlist, account state, and risk; rehash quotas must not exhaust RAM.

**Persistence layer:** use CAS comparing old hash/profile/version, updating atomically. On CAS failure, discard the rehash result—never overwrite.

**Session layer:** before issuing a full session, check that password secret version still matches and complete MFA/step-up; revoke sessions on real password changes/resets.

**Operations layer:** reader before writer, canary, metrics, and rollbacks able to verify new hashes.

### 18.3. Practice Questions

1. Why do two Argon2id hashes created from the same password normally differ?
2. Which salt/cost is used when verifying a legacy record? Which when creating a new hash?
3. Is `check_needs_rehash()` returning `True` sufficient proof that the new profile is stronger?
4. If the password matched but MFA is incomplete, should a session be issued?
5. Why can keeping passwords in a background queue to rehash later be dangerous?
6. How can updating `password_changed_at` on rehash affect expiration policies and audits?
7. How does CAS prevent overwrites, and why check version again before issuing a session?
8. If the new release already wrote hashes that the old release cannot verify, is a code rollback safe?
9. If a password was leaked, does rehashing the same secret fully resolve the incident?
10. When an account does not log in for years, can rehash-on-login upgrade that account automatically?

## 19. Deployment Checklist and Conclusion

- [ ] Distinguish verify, rehash, password change/reset, and algorithm migration.
- [ ] **Hashes cannot be decrypted** or converted from old hashes without a verified candidate password.
- [ ] Verify using **historical** algorithm, salt, cost, and input policy—not new defaults.
- [ ] Legacy verifier registry has an allowlist and checks parameters/bytes prior to KDF.
- [ ] Target profile is **approved**, never blindly treating `check_needs_rehash` as "stronger".
- [ ] New hashes use an appropriate KDF, **fresh CSPRNG salt**, and benchmarked parameters.
- [ ] Never rehash on failed verify, when accounts need special recovery, or when policy forbids it.
- [ ] Rehashing must never clear compromise/forced-reset flags or alter `password_changed_at`.
- [ ] Track `hash_updated_at`, profile ID, and versions for CAS/audit.
- [ ] CAS/transactions prevent rehash from overwriting concurrent password changes/resets.
- [ ] Re-check credential version before issuing sessions to avoid using stale verification evidence.
- [ ] Never grant full sessions before MFA/step-up/account-state checks finish.
- [ ] Preserve historical Unicode/input policy; maintain a separate plan if changing normalization.
- [ ] Handle legacy bcrypt's 72-byte limit properly, without silent truncation on new hashes.
- [ ] KDF quotas, rate limits, concurrency limits, and bounded queues protect CPU/RAM.
- [ ] Never persist plaintext passwords in queues/logs/caches/sessions or telemetry.
- [ ] Peppered verifiers require key version management and must not fail open on KMS errors.
- [ ] Reader-first/writer-later deployments, canaries, and rollbacks able to read written data.
- [ ] Maintain synthetic fixtures of historical libraries/profiles, plus race, MFA, Unicode, and performance tests.
- [ ] When hashes are unknown/unverifiable or secrets are compromised, use verified reset/recovery.

**Key takeaway:** rehashing after verification lets a system raise offline guessing costs **without forcing all users to rotate passwords periodically**. It is safe only when using a **candidate password verified against historical metadata**, generating a **fresh salt and approved strong target profile**, updating **conditionally to prevent races**, preserving password-change semantics, and continuing to enforce MFA/session protections. Rehashing does not replace password policies, rate limiting, recovery, or incident response when a password is truly compromised.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id/scrypt/bcrypt/PBKDF2, salts, work factors, peppers, and hash upgrades.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — password verification, reauthentication, rate limiting, account state, and MFA.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — verified resets, one-time tokens, and handling lost credentials.
- Python, [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — `verify()`, `hash()`, and `check_needs_rehash()`.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2id parameters and security model.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt and memory costs.
- RFC 8018, [PKCS #5: Password-Based Cryptography Specification v2.1](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2 and derivation parameters.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — storing memorized secrets, assurance levels, and authentication policies.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA, recovery, and preventing bypasses during credential updates.
