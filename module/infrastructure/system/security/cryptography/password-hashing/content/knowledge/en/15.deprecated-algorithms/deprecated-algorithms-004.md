# Single-Round Hashing: Why Is It Not Secure Enough for Storing Passwords?

**Chapter:** Deprecated Algorithms  
**Topic:** Single-Round Hashing  
**Module scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords securely against offline guessing; distinguishing password hashing from two-way encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, choosing cost parameters, upgrading hashes, and protecting the login flow.

## Learning Objectives

After this lesson, learners can:

1. Identify password storage using a **single fast hash** such as `SHA256(password)`, `SHA512(password)`, `MD5(password)`, or `SHA256(salt || password)`.
2. Explain why **preimage resistance** of a general-purpose hash function does not imply safety against **offline password guessing**.
3. Distinguish the roles of **salt**, **pepper**, **work factor**, and **memory-hardness**; understand why merely adding a salt does not fix single-round hashing.
4. Choose **Argon2id**, or scrypt/bcrypt/PBKDF2 when appropriate, instead of chaining unvetted hash functions.
5. Plan the migration of legacy single-round password verifiers to modern algorithms without disrupting user access or leaving weak login paths open.
6. Design tests and monitoring to detect both weak hash storage and authentication paths bypassing the new mechanism.

## 1. What Does "Single-Round Hashing" Mean?

A **general-purpose cryptographic hash function** like SHA-256 accepts arbitrary-length data and outputs a fixed-length digest. It is useful for data fingerprinting, detecting modifications, and serving as a building block in many cryptographic protocols.

In the context of passwords, **single-round hashing** means the application computes a fast digest once over the password, possibly with some extra data attached:

```text
Pattern 1 — unsalted:
  verifier = SHA256(password)

Pattern 2 — salted, yet still a single round of SHA-256:
  verifier = SHA256(salt || password)

Pattern 3 — longer digest:
  verifier = SHA512(password)

Pattern 4 — older hash algorithm:
  verifier = MD5(password)
```

None of these four patterns are **recommended password hashing** for a password verifier. Some systems may use `SHA1`, `SHA256`, or `SHA512` variants with different salt-and-password concatenation orders; the **actual format** must be identified before testing or upgrading.

**Why use the term "single-round"?** The point is not how many internal compression steps SHA-256 executes, but that **the application invokes a general-purpose hash function once** without a password KDF mechanism providing a **tunable cost**. "One SHA-256 call" is not equivalent to one "round" of PBKDF2, bcrypt, or Argon2id.

### Password Hashing vs. Data Encryption

- **Two-way encryption** allows decrypting plaintext if the corresponding key is available.
- **General-purpose cryptographic hashing** produces a one-way digest, typically optimized to process data **very fast**.
- **Password KDFs** produce a one-way verifier while intentionally consuming resources for each candidate password, usually with a salt and cost parameters.

Single-round hashing may still be a one-way transformation in a cryptographic sense, but it is **unsuitable as a verifier for human-chosen secrets**.

## 2. Core Problem: Passwords Form a Predictable Candidate Set

For sufficiently long random data, finding an arbitrary message matching a SHA-256 digest can be extraordinarily hard. However, user passwords **are not drawn uniformly at random from SHA-256's entire input space**.

Users often pick from one of these groups:

- Common strings, dictionary words, or variations with appended digits/punctuation.
- Proper names, years, languages, service names, or easily inferred details.
- Passwords leaked from other services.
- Multi-word passphrases that follow patterns or come from easily searched quotes.

An attacker **does not attempt to invert SHA-256 with some magic algorithm**. They pick high-probability candidate passwords, compute their hashes, and compare. The number of candidates typically needed can be vastly smaller than the \(2^{256}\) digest space.

Illustrative example, never use as a real password:

```text
Leaked record:
  verifier = SHA256(original_password)

Attacker:
  for candidate in candidate_list:
      if SHA256(candidate) == verifier:
          found_password(candidate)
          break
```

No knowledge of how to "decrypt" SHA-256 is required; only **testing candidates**. That is why using a single round of SHA-256/512 for password storage is wrong, even when SHA-256 itself is unbroken with respect to general preimage resistance.

## 3. Database Leak and Offline Guessing Scenario

Suppose an accounts table stores `username` and `SHA256(password)`. An attacker obtains a database copy via SQL injection, stolen DB credentials, a misconfigured backup, or another incident.

Once they hold a copy of the table, the adversary can:

1. Download lists of common passwords or context-tailored wordlists.
2. Compute SHA-256 for each candidate on **their own hardware**.
3. Compare against digests in the DB copy.
4. On a match, use the guessed password in the login flow or try it on other services if the user reused it.

```mermaid
flowchart TD
    A["Application stores single-round SHA-256"] --> B["DB contains password digests"]
    B --> C["DB copy is leaked"]
    C --> D["Attacker tests candidates offline"]
    D --> E["Fast hash function: low cost per candidate"]
    E --> F["Guessable passwords risk discovery"]
    F --> G["Login attempts / credential stuffing"]
    G --> H["Requires incident response, MFA, and credential rotation"]
```

**API rate limits do not apply to offline guessing.** Limits like "5 wrong logins/minute," CAPTCHAs, 30-second backoffs, or IP blocks only affect requests traversing the server. Those controls remain necessary against **online brute force**, but they do not fix an overly fast password storage design after a DB leak.

### How Does Fast Computation Differ from Slow Computation?

Suppose we compare two purely **hypothetical** storage methods:

| Illustrative Aspect | Single-Round Fast Hash | Work-Factored Password KDF |
| --- | --- | --- |
| Per candidate | Few operations, parallelizes easily on hardware | Many operations; may require substantial memory |
| Guessing rate on attacker hardware | Can be very high | Reduced depending on KDF, parameters, and hardware |
| Unique salt | Can be added, yet does not make each guess significantly expensive | Typically supported/stored in the format |
| Ability to raise cost over time | No standard parameter on raw SHA-256 | Has work factor or m/t/p parameters |
| Blocked offline by server rate limits | No | No; the KDF makes **each guess** costlier rather than enforcing remote limits |

Do not assign a fixed speed to all GPUs, ASICs, or CPUs from this table alone. **Throughput depends on hardware, implementation, and algorithm**. The design goal is to create per-candidate difficulty through a vetted mechanism, rather than relying on hiding the hash function name.

## 4. Why Are Single-Round SHA-256, SHA-512, SHA-1, and MD5 All Unsuitable?

| Single-Round Hash | Common Digest Length | Issue for Password Storage |
| --- | --- | --- |
| **MD5** | 128 bits | Fast hash; also has other cryptographic weaknesses. Do not use as a password verifier |
| **SHA-1** | 160 bits | Fast hash; has known collision weaknesses. Do not use as a password verifier |
| **SHA-256** | 256 bits | Modern hash useful in many contexts, yet **too fast** for direct password storage |
| **SHA-512** | 512 bits | A longer digest adds neither work factor nor password entropy; still unsuitable as a single round |

Distinguish **two classes of problems**:

1. **Hash collisions** (*collision*): finding two different messages with the same digest. This is an important group of cryptographic properties for MD5/SHA-1.
2. **Guessing passwords from candidates**: attackers try likely passwords and compute each candidate's digest. This attack does not require exploiting collisions.

Even when using SHA-256 with collision and preimage resistance suited for many applications, its speed **still exposes users with predictable passwords**. Therefore, concluding "SHA-256 is secure, so single-round SHA-256 for passwords is also secure" reflects a wrong **threat model**.

### Does Replacing SHA-256 with SHA-512 Fix the Problem?

It does not solve the root cause. Increasing digest length does not turn a common password into a strong random secret, nor does it introduce tunable verification cost. Attackers can still test candidates using a hash function optimized for high speed.

### Does Repeating SHA-256 in a Custom Loop Become PBKDF2?

No. An ad-hoc construct such as:

```text
x = SHA256(password)
repeat N times: x = SHA256(x)
```

is not equivalent to PBKDF2-HMAC or Argon2id. Such a construct may burn CPU, but it lacks the design, format, scrutiny, salt handling, and parameter management of a standard password KDF. If you need an iteration-based KDF, use **library-supported PBKDF2-HMAC**, not a custom "SHA-256 of SHA-256 ...".

## 5. Single-Round Salted Hashing: Better Than Unsalted, Still Not Enough

A salt is random data **unique to each password**. With a salt, two accounts with the same password generally produce different digests, and attackers can no longer easily apply one shared precomputed table across all records.

```text
Unsalted:
  A.password = "example123" -> SHA256("example123")
  B.password = "example123" -> SHA256("example123")
  => identical digests

Salted:
  A.salt = random_A -> SHA256(random_A || "example123")
  B.salt = random_B -> SHA256(random_B || "example123")
  => normally different digests
```

Salts deliver real benefits, yet **do not turn each candidate's SHA-256 evaluation into an expensive computation**. An attacker who holds the DB also typically holds the salts and only needs to compute:

```text
SHA256(account_salt || candidate)
```

for candidates targeting that account. Per-guess speed still depends on a single fast hash invocation.

| Storage Method | Prevents Direct Duplicate-Hash Matching? | Has Appropriate Work Factor Against Offline Guessing? |
| --- | --- | --- |
| `SHA256(password)` | No | No |
| `SHA256(salt || password)` with unique salt | Yes, if salt is generated properly | **No** |
| `PBKDF2-HMAC(password, salt, iterations)` | Yes | Has tunable CPU cost |
| `Argon2id(password, salt, m, t, p)` | Yes | Has memory and time cost |
| `scrypt(password, salt, N, r, p)` | Yes | Has memory and CPU cost |
| `bcrypt(password, cost, salt)` | Yes | Has CPU work factor; must handle 72-byte limit |

If a database already uses salts while hashes remain single-round, **do not mark the system as "password hashing vulnerability completely resolved."**

## 6. Can a Pepper Fix Single-Round Hashing?

A **pepper** is a system secret kept **outside the DB** that can be combined into a password hashing algorithm. For instance, using HMAC with a pepper key can prevent a standalone DB copy from being sufficient to test candidates offline.

However:

- If the pepper leaks alongside the DB, a single-round SHA-256/HMAC system still **tests passwords very quickly**.
- If the application allows unlimited calls to the peppered check, an attacker compromising the app or API access can abuse the service as a guessing oracle.
- Peppers introduce key lifecycle, access control, rotation, and loss risks; they must never be stored beside password hashes in the same database.
- A pepper **does not replace per-record salts** and **does not replace a password KDF work factor**.

A sound pepper design keeps the pepper **outside the DB** and uses a vetted combination scheme with Argon2id, scrypt, bcrypt, or PBKDF2. Never patch single-round hashing by concatenating a secret string into SHA-256 and claiming modern KDF brute-force resistance.

## 7. Understanding Replacement Algorithms Properly

### 7.1. Argon2id: Often Preferred for New Systems

Argon2id is a **memory-hard** password KDF with three main parameters:

- `m` / `memory_cost`: working memory size.
- `t` / `time_cost`: number of passes.
- `p` / `parallelism`: degree of parallelism per KDF call.

An illustrative configuration `m=65536 KiB`, `t=3`, `p=1` uses about **64 MiB of main memory per operation**, before overhead. This is **not** a mandatory parameter set; validate against current guidance and real-environment benchmarks.

Argon2id forces adversaries to pay CPU and memory costs rather than a single fast SHA-256, while requiring servers to bound concurrent hash/verify operations to avoid RAM exhaustion.

### 7.2. scrypt: Another Memory-Hard Password KDF

scrypt takes parameters `N`, `r`, `p`, designed to increase memory and compute demands. It is a sound option in many environments where Argon2id is unavailable. Never apply Argon2id parameters directly to scrypt; follow the specific library's documentation and benchmarks.

### 7.3. bcrypt: Has a Work Factor, Mind Input Behavior

bcrypt provides a cost scaling roughly as `2^cost`, making each guess CPU-expensive. bcrypt appears widely in existing systems and can still be used properly to **verify legacy hashes**.

Many traditional bcrypt implementations only process up to **72 bytes of input**; some library versions reject longer inputs rather than truncating silently. Therefore, bcrypt requires careful design for Unicode, length bounds, and migration, especially with long passphrases.

### 7.4. PBKDF2-HMAC: Uses Iterations, Not Memory-Hard

PBKDF2 iterates an HMAC (e.g., HMAC-SHA256) by `iterations` with a unique salt. It provides tunable CPU cost and a long-standardized ecosystem. However, PBKDF2 **does not allocate large memory by design** like Argon2id/scrypt, so an adversary's parallel guessing capacity must be evaluated.

PBKDF2 can fit environments constrained by standards, libraries, or compatibility. Never deduce "600,000-round PBKDF2 is stronger than Argon2id t=3" by comparing two numbers; the units and mechanisms differ.

### Summary Decision Table

| Need | Option to Evaluate |
| --- | --- |
| New project, supporting library and RAM available | **Argon2id** |
| Cannot use Argon2id, memory-hard password KDF supported | **scrypt** |
| Service holds legacy bcrypt records | Keep **bcrypt verify** branch and plan upgrades |
| Specific compliance or compatibility constraints | **PBKDF2-HMAC** with compliant parameters and implementation |
| Single-round SHA-256/512/MD5 or SHA-1 for password storage | **Stop creating new verifiers**; plan migration |

## 8. Python Example: Single-Round SHA-256 vs. Argon2id

The following **insecure** code is solely to recognize an anti-pattern. **Do not use it to create password verifiers in new systems.**

```python
import hashlib

def insecure_password_hash(password: str) -> str:
    # WRONG for password storage: single SHA-256, no salt, no cost.
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

# Illustrative example with synthetic data:
print(insecure_password_hash("synthetic-password-only"))
```

Adding a salt above stops duplicate records from matching each other, yet **each candidate still takes only one SHA-256 call**:

```python
import hashlib
import secrets

def still_insecure_password_hash(password: str) -> tuple[bytes, bytes]:
    salt = secrets.token_bytes(16)  # Unique random salt.
    digest = hashlib.sha256(salt + password.encode("utf-8")).digest()
    return salt, digest

# STILL WRONG for password storage: no password work factor.
```

### Argon2id Creation and Verification Pattern

Using `argon2-cffi`, let the library generate a unique salt and format the hash containing algorithm, version, parameters, and verification data:

```python
# python -m pip install argon2-cffi
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: 64 MiB, illustrative only
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

def create_password_verifier(password: str) -> str:
    # Prior to this step: enforce password policy, input size,
    # Unicode normalization (if any), breached-password checks, and abuse protection.
    return hasher.hash(password)

def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        # The verify API reads salt/parameters from encoded_hash.
        return hasher.verify(encoded_hash, password)
    except (InvalidHashError, VerificationError):
        return False
```

An Argon2id string typically has this illustrative structure:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

`<salt-encoded>` and `<hash-encoded>` are placeholders, **not real usable hashes**. Do not try to "decrypt" hash strings or compare two newly generated hashes with `==`: unique salts make two hashes of the same password differ.

**Example limitations:** does not include HTTP body limits, rate limits, MFA, password reset, session management, peppering, or concurrent DB updates. Those must be handled in application architecture. `64 MiB, t=3` is a learning example; do not adopt as production config before benchmarking and assessing security requirements.

## 9. Where Is Single-Round SHA-256 Still Appropriate?

Concluding "do not store passwords with single-round hashing" **does not mean all uses of SHA-256/512 are wrong**.

### Case A — Integrity Checking

SHA-256 can create digests to detect data alterations when the trust model and integrity requirements align. If you must defend against an adversary **actively modifying** both data and digest, an unkeyed hash is not enough; a MAC or digital signature is needed depending on the model.

### Case B — High-Entropy Random Reset Tokens

A reset token generated from **32 random bytes via CSPRNG** carries 256 bits of entropy before encoding. Unlike user passwords, it has no predictable structured candidate dictionary. For genuine tokens like this, storing a **SHA-256 digest** for lookup/verification can be appropriate, subject to:

- Short expiration, clear purpose, single use, and binding to the account/flow.
- Never logging the raw token in logs, analytics, email template debug output, or exposed referrer paths.
- Rate-limiting issuance and verification attempts; atomic token consumption against races.
- Never applying this mechanically to **6-digit OTPs** or low-entropy recovery codes; those need protections suited to their small code space.

```python
import hashlib
import secrets

def create_high_entropy_reset_token() -> tuple[str, bytes]:
    token = secrets.token_urlsafe(32)
    stored_digest = hashlib.sha256(token.encode("ascii")).digest()
    return token, stored_digest

# Illustrative example generating a random token and digest only.
# Real systems need TTL, attempt limits, atomic consumption, and secure delivery.
```

### Case C — As a Building Block Inside a Password KDF

PBKDF2-HMAC-SHA256 **uses SHA-256 inside HMAC**, yet the overall PBKDF2 construction applies a salt and many iterations. That is **not equivalent** to `SHA256(password)`.

Similarly, other algorithms use common cryptographic primitives as building blocks. Security must be judged by the **entire KDF scheme**, not merely because the string SHA-256 appears in source code.

## 10. Detecting Single-Round Password Hashes in Legacy Systems

Before fixing, engineering must inventory where password verifiers are created and checked. Indicators (not standalone proof):

| Indicator | What to Check |
| --- | --- |
| Code contains `hashlib.sha256(password.encode()).hexdigest()` | Is it creating a verifier for DB storage or hashing for another purpose? |
| `password_hash` column consistently holds 64 hex chars | Could be SHA-256; **do not conclude from length alone** |
| Column holds 32 or 40 hex chars | May relate to MD5/SHA-1; confirm via actual creation/verify paths |
| `salt` field exists without a work factor | May be storing single-round `SHA256(salt || password)` |
| Code invokes SHA-256 inside a custom loop | Evaluate the custom scheme; do not treat as a standard password KDF |
| One endpoint uses bcrypt while another still writes SHA-256 | Risk of a remaining **weak password-creation path** |
| Verification compares identical SHA-256 hex across services | Inventory policy/format across applications |

**Do not classify algorithms solely by hash length.** 64 hex characters can come from different encodings or constructions. Rely on versioned formats, creation/verification code, and confirmed legacy data.

Paths to audit within authorized scope: registration, login, password change, forgot password, reset tokens, admin-created accounts, SSO bridges, import jobs, and legacy mobile/API services. One overlooked weak path can keep generating guessable verifiers.

## 11. Migrating Single-Round Hashes to a Password KDF

### Why Can't You "Upgrade All Hashes" with SQL Alone?

For a user's password `P`, the legacy DB holds `H = SHA256(P)`. To generate `Argon2id(P, salt, m, t, p)`, the system needs **P**; it cannot decrypt `H` back to P.

A common mistaken approach:

```text
new_verifier = Argon2id(old_sha256_digest, new_salt)
```

This is not equivalent to `Argon2id(P, new_salt)`. If an attacker already holds a legacy DB copy with `old_sha256_digest`, that value acts as a **substitute secret** for the wrapped scheme; this does not erase the consequences of prior fast-hash exposure and complicates compatibility and verification.

### Recommended Approach: Verify Legacy, Rehash the Real Password

A typical migration flow:

1. **Stop creating single-round hashes** in registration, password change, reset, and all other endpoints; new verifiers use the current KDF.
2. Assign or identify a **`scheme_version`** for legacy data, such as `legacy_sha256_unsalted_v1` or `legacy_sha256_salted_v1`; never guess across every 64-character string.
3. On login, verify the candidate password using the **exact legacy rules** that produced the record: byte encoding, salt placement, Unicode normalization, prefix, and algorithm variant.
4. **Only after successful verification**, create an Argon2id hash from the **just-proven original candidate password**, a fresh random salt, and current parameters.
5. Update the password verifier conditionally so you do not overwrite a password changed/reset concurrently.
6. Log the transition event without unnecessarily writing raw passwords, salts, or hashes into logs.
7. For accounts that never log in, consider **mandatory password resets** via a secure recovery flow. If a DB breach occurred, evaluate dedicated incident response rather than waiting for organic migration.

```mermaid
flowchart TD
    A["User logs in"] --> B["Read verifier scheme/version"]
    B --> C{"Verifier type?"}
    C -->|Legacy single-round hash| D["Verify using exact legacy rule"]
    C -->|Current Argon2id| E["Verify Argon2id"]
    C -->|Unsupported| F["Reject / controlled recovery"]
    D --> G{"Password correct?"}
    E --> G
    G -->|No| H["Generic rejection, rate limit"]
    G -->|Yes| I{"Upgrade needed?"}
    I -->|Yes| J["Argon2id from verified password + new salt"]
    J --> K["Conditional DB update; drop legacy scheme"]
    K --> L["Proceed to MFA / session checks"]
    I -->|No| L
```

### Controlled Upgrade Pseudocode

```text
login(account_id, candidate_password):
    record = load_verifier(account_id)

    if record.scheme == "legacy_sha256_v1":
        # Allow only well-known legacy schemes; never try every hash type.
        ok = verify_exact_legacy_sha256(candidate_password, record)
    elif record.scheme == "argon2id_v1":
        ok = argon2id_verify(candidate_password, record.password_hash)
    else:
        reject_unsupported_scheme()

    if not ok:
        record_failure_and_apply_rate_limit()
        reject_login()

    if needs_rehash(record):
        new_hash = argon2id_hash(
            candidate_password,
            fresh_random_salt,
            current_m_t_p,
        )
        compare_and_swap_password_hash(
            account_id,
            expected_old_record=record,
            replacement=new_hash,
        )

    complete_mfa_and_session_checks()
```

This is **pseudocode**, not runnable production code. Real systems may use a separate scheme column or self-describing hash formats. When password resets, password changes, or account revocations happen concurrently, check record versions to avoid **overwriting newer state with stale login results**.

### Should You Force Immediate Resets for Every Account?

It depends on risk. If **a DB containing single-round hashes was breached**, password cracking risk may be high; merely rehashing at the next login does not revoke original passwords attackers already guessed. Mass password resets, session/refresh-token revocation, and stronger MFA may be needed under the incident response plan.

If there is no sign of DB exposure and you need to improve the system, plan a phased migration prioritizing privileged accounts and proactively handling inactive accounts. Either way, stopping **new weak hashes** is mandatory.

## 12. Why Not Just Change Metadata or Declare It Fixed?

| Wrong "Fix" | Problem |
| --- | --- |
| Rename column from `sha256_hash` to `password_hash` | Changes only the name, not the verifier |
| Change `scheme` to `argon2id` while keeping the SHA-256 digest | New verification algorithm will fail to match |
| Add a salt column in the DB without recomputing the verifier | Old hashes lack proper salt incorporation |
| Repeat `SHA256(old_hash)` 100 times | Not equivalent to a KDF of the original password and still depends on old weak data |
| Keep both legacy SHA-256 and new Argon2id in the DB as permanent fallback | A lingering weak verifier provides an easier offline target |
| Add rate limits after a DB leak | Does not stop offline candidate testing |
| Use a pepper stored in the same DB | Loses the extra secret boundary |
| Silence "weak hash" warnings without fixing password creation | Risk continues unchecked |

During migration, temporarily keeping a legacy verification branch **for unmigrated records** may be necessary, but **two independent verifiers for the same password** should not remain longer than needed. After successful migration, delete the legacy verifier and ensure copies of weak raw hashes are not left casually accessible in caches, exports, logs, or auxiliary systems.

## 13. API-Layer Guessing Defenses Remain Essential

Using Argon2id/scrypt/bcrypt/PBKDF2 makes each verify call expensive, meaning attackers can also abuse the API itself to exhaust CPU/RAM if unprotected.

Combine:

- **Multi-dimensional rate limiting** by account, traffic origin, anomalous behavior, and risk level; avoid relying solely on IP blocks or permanent lockouts after a few bad tries.
- **Input size and HTTP body limits**; do not truncate passwords silently, while still permitting adequately long passphrases per policy.
- **Concurrency limits on password KDF calls**, bounded queues, timeouts, and backpressure to prevent DoS under invalid login bursts.
- **MFA/passkeys** to mitigate guessed or reused passwords; protect recovery and reset flows separately.
- **Prevent account enumeration** via error messages; design timing-equalization measures carefully while considering DoS risks.
- **Session/refresh-token management** and revoking access after incidents, password changes, or resets.
- **Monitoring** remaining weak hash counts, rehashed records, p95/p99 verify duration, error rates, and traffic anomalies.

Resource note: if Argon2id uses **64 MiB** of main memory per verification, **40 concurrent calls** can need around **2,560 MiB (2.5 GiB)** for the KDF alone, before overhead. Work factors must be chosen based on **threat model and benchmarks**, not blindly maximized.

## 14. Testing for Single-Round Hashes and Migration

| Test Scenario | Expected Behavior |
| --- | --- |
| New account creation | Never produces single-round `SHA256(password)`, MD5, or SHA-1; uses current KDF |
| Password change / reset | Produces no legacy verifier; uses fresh salt and current KDF parameters |
| Correct password on known legacy SHA-256 hash | Verifies under exact legacy policy, then computes new KDF hash |
| Wrong password on legacy hash | Verification fails; **does not** upgrade hash |
| Legacy hash salted under old rules | Verifies with exact concatenation order, encoding, and historical normalization |
| Unknown scheme hash | Does not guess format or open "try all" fallback branches |
| Login after rehash | Verifies exclusively with new KDF; no SHA-256 branch for that record |
| Migrated hash with leftover `legacy_hash` column | Drops or disables weak verifier per migration plan |
| Two concurrent logins attempting rehash | CAS/transaction prevents overwrites and data corruption |
| Concurrent reset changing password | Rehash from stale login never overwrites the new password |
| Simulated DB/hash breach scenario | Incident response accounts for offline guessing, not just enabling CAPTCHA |
| Unicode, spaces, long strings | Consistent input handling policy; no silent trimming or truncation |
| Surge of failed logins | Rate limits / concurrency caps prevent CPU/RAM exhaustion |
| Legacy hashes remaining in backups | Retention policy, restricted access, and recovery procedures that do not reactivate old schemes |
| Logs / traces / analytics | Contain no plaintext passwords, prehashes, peppers, reset tokens, or unnecessary verifiers |

Beyond automated code tests, run periodic CI/review checks for **fast hash calls used as password verifiers**. However, finding `sha256` in code **is not enough to declare a bug**: SHA-256 also has valid uses such as digesting high-entropy tokens. Evaluate the **purpose of use**.

## 15. Scenario Exercise

A long-running service has 150,000 accounts. Records store `username`, a 16-byte `salt`, and `SHA256(salt || UTF8(password))`. Engineering proposes three options:

- **A:** keep SHA-256 and increase salt length from 16 to 32 bytes.
- **B:** switch to single-round SHA-512 because the digest is longer.
- **C:** verify legacy records using the old rule; when a user enters the right password, compute a new Argon2id hash with a fresh salt and current parameters; stop creating legacy hashes everywhere.

**Question 1.** Which option addresses the root weakness?

**Hint:** **C**. A longer salt does not make a single SHA-256 operation noticeably costlier; single-round SHA-512 is still fast. A password KDF with an appropriate work factor increases the cost of testing each candidate.

**Question 2.** If the DB leaks and the attacker also holds the salt, does Option A stop them from testing a candidate password with SHA-256?

**Hint:** No. They compute `SHA256(account_salt || candidate)` very quickly whether the salt is 16 or 32 bytes. Salts isolate records; they do not replace work factors.

**Question 3.** Can you take the stored `SHA256(salt || password)` as input to Argon2id to migrate all accounts without waiting for users to log in?

**Hint:** That should not be treated as migrating to `Argon2id(password)`. It creates a different scheme using the legacy digest as the input secret and fails to mitigate exposure if legacy digests were already leaked.

**Question 4.** Why must the system retain a scheme version during migration?

**Hint:** To know which records verify under legacy SHA-256 rules and which already use Argon2id; prevents encoding/salt mismatches and format confusion that break logins.

**Question 5.** If evidence shows a DB backup with single-round hashes was copied, is quietly rehashing on login sufficient?

**Hint:** Not necessarily. Password compromise risk must be evaluated—potentially requiring resets, stronger MFA, and session revocation alongside data protection and incident monitoring. Rehashing does not revoke passwords an adversary already cracked from the dump.

**Question 6.** If a user picks a very predictable password, does Argon2id guarantee the adversary cannot find it?

**Hint:** No. Argon2id raises per-candidate cost, yet if the password sits among the earliest guesses, it can still be found. Good password policies, breached-password checks, and MFA/passkeys are required.

## 16. Self-Check Questions

**1. Does "single-round hash" mean SHA-256 internally has only one processing step?**  
No. Here the term describes an application making **one general-purpose fast hash call** rather than using a password KDF with a tunable work factor.

**2. Can SHA-256 be secure for integrity checks yet unsuitable for password storage?**  
Yes. A primitive can suit one goal and not another. Password guessing exploits structured candidates and does not require breaking SHA-256's general preimage resistance.

**3. Does SHA-512 solve offline guessing risk simply because of its 512-bit digest?**  
No. A longer digest adds no entropy to passwords and still lacks tunable password KDF cost.

**4. With a unique salt, is single-round SHA-256 secure enough?**  
No. Salt stops reusing precomputed results across records, yet each candidate still costs little to hash.

**5. Is PBKDF2-HMAC-SHA256 the same as single-round `SHA256(password)`?**  
No. PBKDF2 uses a salt, an HMAC PRF, and iteration counts to create a work factor; use a vetted library and appropriate parameters.

**6. How does Argon2id resist brute force?**  
By imposing controlled computation and memory usage for each candidate password; actual resistance depends on configuration, passwords, and the attack model.

**7. Can you change `scheme` in the DB from SHA-256 to Argon2id without recomputing the hash?**  
No. A new verifier must be computed from a verified password or from a new password in a trusted reset flow.

**8. Why doesn't a limit of 5 logins/minute save a leaked SHA-256 table?**  
Attackers can test candidates offline without calling the login API.

**9. Is single-round SHA-256 ever acceptable in a password reset workflow?**  
It can store the digest of a **sufficiently random reset token**, such as a 256-bit token, alongside TTL, single-use enforcement, and attempt limits. Do not extend that conclusion to human passwords or short OTPs.

**10. Why delete legacy SHA-256 verifiers after migrating to Argon2id?**  
If weak raw verifiers remain in DBs, caches, logs, or exports, they still offer an easy offline target if those sources leak later.

## Conclusion

**Single-round hashing is a deprecated password storage method, even with SHA-256 or SHA-512.** The primary reason is **unacceptably low candidate-testing cost**, not merely whether an algorithm has collisions. A unique salt prevents reusing precomputed results but does not replace a work factor; a pepper likewise does not replace a password KDF. Systems should stop creating single-round verifiers, adopt **Argon2id** or another suitable password KDF, benchmark parameters, protect login endpoints, and migrate legacy hashes by **verifying valid passwords and rehashing with a fresh salt**. If weak hashes were exposed, perform incident response rather than only upgrading algorithms in the DB.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — avoiding single-round fast hashes for passwords; choosing Argon2id, scrypt, bcrypt, PBKDF2, salts, peppers, and migration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — online brute-force defense, credential stuffing, MFA, and login flow protection.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — guidance on password verifiers, key derivation algorithms, and authentication policy.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id structure and parameters.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2 and password-based key derivation parameters.
- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html) — general-purpose hashes and the standard-library PBKDF2-HMAC API.
