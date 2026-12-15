# bcrypt Input Length Limit: 72 Bytes and Security Implications

## 1. Why Care About Password Length When Using bcrypt?

In the **bcrypt** chapter, the **"Input length limit"** topic addresses a discrepancy that can directly impact login correctness: **many bcrypt implementations only use up to 72 bytes of input**. Older libraries or usage patterns may **truncate the excess without throwing an error**, whereas some newer versions/libraries actively **reject** passwords exceeding the limit.

As a result, a user can submit two different password strings yet a legacy system may treat them as equivalent if both share the same first 72 bytes. This is a **secret verification** risk, not merely a UI input-field detail.

Within the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is to store and verify passwords securely against offline guessing, distinguish password hashing from ordinary encryption, compare **Argon2id, bcrypt, scrypt, and PBKDF2**, apply salts, tune work factors, upgrade hashes, and protect the login flow. When deploying bcrypt, the input limit must be treated as part of authentication and algorithm migration design.

After this lesson, you will be able to:

- Explain **why 72 bytes does not equal 72 characters** and the impact of UTF-8.
- Distinguish bcrypt **silent truncation**, **explicit errors**, and variants with pre-processing steps.
- Design consistent length validation across **hash creation, login, and password changes**.
- Identify authentication risks for **legacy bcrypt hashes** created under silent truncation.
- Plan a migration to Argon2id or another suitable KDF without inadvertently validating an unverified password suffix.
- Account for salts, work factors, resource limits, and anti-abuse controls during migration.

## 2. What Does bcrypt Limit?

**The 72-byte limit applies to the password passed into the bcrypt function**, not the salt length, cost, or the length of the bcrypt hash string stored in the DB.

bcrypt is a password hashing scheme built around the Blowfish/EksBlowfish design, featuring configurable computational cost (cost/work factor) and a unique salt. Common formats such as `$2a$`, `$2b$`, or `$2y$` are stored as strings encoding version, cost, salt, and digest. A traditional bcrypt hash is represented in roughly **60 ASCII characters**; that length is **unrelated** to the 72-byte limit on password input.

Two aspects to keep separate:

| Element | Nature | Limit / relationship |
|---|---|---|
| **Password input** | Data entered by the user, converted to bytes by application convention | Many bcrypt implementations use at most **72 bytes** |
| **Salt** | Random bytes unique to each hash creation | Traditional bcrypt uses a **128-bit** salt encoded in the hash string |
| **Cost** | Parameter controlling workload | Affects computation time; **does not expand** the 72-byte input limit |
| **Digest and stored hash string** | One-way output plus metadata | Usually formatted as `$2b$<cost>$...`; not an encrypted password to decrypt |

**A proper salt, high cost, and the right bcrypt variant are all necessary**, but they do not fix a case where the application only checks the first 72 bytes of a long password.

### 2.1. What kind of bug does silent truncation cause?

Suppose two byte-encoded passwords take the form:

```text
P1 = [same 72 bytes] + [suffix A]
P2 = [same 72 bytes] + [suffix B]
```

In an implementation that **truncates to 72 bytes before hashing**, the differing suffix does not participate in verification. Thus both strings can be accepted as the same password against the **same stored bcrypt hash**, even though the user believes the entire long string is protected.

This equivalence is a consequence of the **input truncation rule**, not evidence of a cryptographic collision in the algorithm.

If an application inspects raw strings after storage or mixes verification rules across library versions, behavior can diverge. Always use the library's **official verify function** paired with a consistent input-length policy.

### 2.2. Do all libraries truncate at 72 bytes?

**No.** Behavior must be confirmed for the exact **library, version, API, and input type**:

- Some traditional implementations **use only the first 72 bytes** and may emit no warning.
- Some newer versions **throw an error** when input exceeds 72 bytes to prevent silent truncation.
- Certain API wrappers or specialized formats **pre-process the password before bcrypt**, altering both limits and compatibility; evaluate these separately.
- Different bindings have different conventions for NUL bytes, Unicode, or string-to-byte conversion.

Never rely on assuming "my bcrypt behaves like bcrypt in another language." Verify behavior in the **exact version you plan to deploy**, including whenever upgrading dependencies or switching runtimes.

## 3. Why Is 72 Bytes Different from 72 Characters?

The length a user sees is measured in **characters** or grapheme clusters. bcrypt typically operates on a **byte sequence**. Under UTF-8, a single Unicode character can take **1 to 4 bytes**, and a character that looks like one accented letter may be composed of multiple code points.

| Example mock password | Unicode character count via Python `len(str)` | UTF-8 byte count | Impact on 72-byte limit |
|---|---:|---:|---|
| `"a" * 72` | 72 | 72 | At the limit when purely ASCII |
| `"a" * 73` | 73 | 73 | Exceeds limit |
| `"a" * 71 + "é"` | 72 | 73 | **72 characters yet 73 bytes** |
| `"đ" * 36` | 36 | 72 | Exactly 72 bytes since UTF-8 `đ` uses 2 bytes |
| `"🔒" * 18` | 18 | 72 | Exactly 72 bytes since this emoji uses 4 bytes |
| `"🔒" * 19` | 19 | 76 | Exceeds limit despite only 19 characters |

These examples are strictly for **encoding illustration**, not real password suggestions. The "visible" character count can also differ from `len(str)` when combining marks or multi-code-point emoji sequences are used.

**Common pitfall:** Frontend code checks `password.length <= 72` in JavaScript, where `length` counts **UTF-16 code units**, while backend bcrypt processes **UTF-8 bytes**. The two sides can disagree.

### 3.1. Measuring byte length properly

In Python:

```python
def utf8_length(password: str) -> int:
    return len(password.encode("utf-8"))

assert utf8_length("a" * 72) == 72
assert utf8_length("a" * 71 + "é") == 73
assert utf8_length("đ" * 36) == 72
assert utf8_length("🔒" * 19) == 76
```

In modern browser JavaScript:

```javascript
const utf8ByteLength = (password) =>
  new TextEncoder().encode(password).length;

console.assert(utf8ByteLength("a".repeat(71) + "é") === 73);
console.assert(utf8ByteLength("🔒".repeat(19)) === 76);
```

**The backend must enforce the authoritative check** using the exact encoding convention passed to bcrypt. Frontend checks only provide early UX feedback, never a security boundary.

### 3.2. Should you normalize Unicode automatically?

Do not arbitrarily `trim()`, lowercase, substitute characters, convert to NFC/NFKC, or strip accents before hashing, as those operations **alter the secret the user chose**. If the application adopts a Unicode normalization policy, define it clearly from the outset and apply it identically at both hashing and verification time.

Pay special attention during migration: if the legacy system did not normalize and the new system begins normalizing, the same user-entered password can yield different byte sequences than before. Version your policy and test compatibility; avoid modifying data blindly before calling legacy verification.

You may set a **reasonable maximum input length** to prevent DoS and oversized strings, provided that limit aligns with the chosen algorithm. Do not let bcrypt's 72-byte constraint dictate an overly restrictive service-wide policy if your architecture can move to an algorithm supporting long passwords.

## 4. Authentication Risks of Silent Truncation

Silent truncation in bcrypt has at least four serious consequences.

### 4.1. Distinct passwords can be treated as equivalent

A user might believe a 100-byte password protects all 100 bytes. If only the first 72 bytes are checked, **the remaining 28 bytes have no effect on the outcome**. Anyone who knows the prefix can type a different suffix and still pass the password check on a silently truncating system.

This does not mean the first 72 bytes are easy for an attacker to guess. Actual risk depends on **prefix unpredictability, password quality, leaked data, and additional authentication factors**.

### 4.2. Password changes may leave the effective secret unchanged

If a user changes their password from:

```text
[same first 72 bytes] + suffix_1
```

to:

```text
[same first 72 bytes] + suffix_2
```

then on a silently truncating system, the portion bcrypt actually verifies **has not changed**. A new salt makes the new hash string look different, yet **the user's effective secret retains the same prefix**. Changing only the suffix cannot be considered a remediation if the prefix was compromised.

### 4.3. Breakage when upgrading libraries

A system that previously accepted long passwords via silent truncation can suddenly **reject those exact passwords** after upgrading to a library version that detects and throws errors on inputs over 72 bytes. This can manifest as widespread login failures even though the database records did not change.

Dependency upgrades must therefore include **long-input compatibility testing** and a plan for legacy hashes.

### 4.4. Risk of upgrading a password without valid proof

If a legacy hash verified only the **first 72 bytes**, a user entering `prefix + suffix` and getting a "password valid" result **does not prove that the suffix matched the original password**. If the application automatically creates an Argon2id hash of the entire entered string, it may establish a **new password based on an unverified suffix**.

In particular, an attacker who knows the 72-byte prefix but not the suffix could still pass the truncated legacy check and alter the credential if the application rehashes the full input indiscriminately. **Never automatically trust bytes beyond 72 just because legacy bcrypt returned a match.**

## 5. Policy Design for New Systems Using bcrypt

If an application **must** continue using standard bcrypt for new passwords, the most verifiable approach is:

1. Receive the password string over a protected connection and preserve it verbatim within policy limits.
2. Convert to **UTF-8 bytes** using a consistent convention.
3. **Reject with a clear message** when input exceeds the limit supported by the library; never silently truncate.
4. Use a reputable bcrypt library, letting it generate a **unique random salt** and hash with a benchmarked work factor.
5. Store the full bcrypt hash string verbatim; never store plaintext or reversibly encrypted passwords.
6. During verification, apply the same byte policy and call the library's **official verify function**.
7. Maintain a roadmap to support longer passphrases by migrating to **Argon2id or another suitable password KDF**, rather than locking in an inconvenient limit forever.

The UI can state clearly: "This password exceeds the byte limit supported by the current system; please choose a password within the limit." If the product wants to permit long passwords, the long-term solution is **upgrading the algorithm/credential layer**, not silently discarding part of the user's secret.

Never enforce a "maximum 72 characters" rule, as that still allows passwords **exceeding 72 bytes** when Unicode characters are present.

## 6. Python Example: bcrypt with Explicit Length Validation

This snippet uses the `bcrypt` package and checks UTF-8 byte length **before hashing or verifying**. It illustrates a **new-credential path under a no-silent-truncation policy**. It does not provide database storage, rate limiting, MFA, distributed handling, or migration logic on its own.

```python
import bcrypt

BCRYPT_MAX_BYTES = 72

def password_bytes_for_bcrypt(password: str) -> bytes:
    raw = password.encode("utf-8")
    if len(raw) > BCRYPT_MAX_BYTES:
        raise ValueError("Password exceeds bcrypt's 72-byte limit")
    return raw

def create_bcrypt_hash(password: str) -> str:
    raw = password_bytes_for_bcrypt(password)
    # rounds=12 is for illustration only; benchmark before deploying.
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=12)).decode("ascii")

def verify_bcrypt_password(password: str, stored_hash: str) -> bool:
    try:
        raw = password_bytes_for_bcrypt(password)
        return bcrypt.checkpw(raw, stored_hash.encode("ascii"))
    except ValueError:
        # Covers oversized passwords and malformed hashes.
        # Real applications should classify errors safely in internal telemetry.
        return False

stored_hash = create_bcrypt_hash("mat-khau-vi-du-khong-dung-production")

assert verify_bcrypt_password(
    "mat-khau-vi-du-khong-dung-production", stored_hash
)
assert not verify_bcrypt_password("sai-mat-khau", stored_hash)

try:
    create_bcrypt_hash("a" * 71 + "é")
except ValueError:
    pass  # Correct: 73 bytes, not silently truncated.
else:
    raise AssertionError("Inputs over 72 bytes must be rejected")
```

**Important notes:**

- `bcrypt.gensalt(...)` generates a fresh salt for each hash; never pass a fixed salt across multiple accounts.
- The cost in the example **is not a universal recommended setting**. Choose the work factor based on current guidance, hardware, latency targets, and CPU budget.
- The `verify` function returns `False` for oversized inputs **under the new system policy**; for legacy hashes created with silent truncation, you need a **separate**, controlled migration path rather than enforcing this check directly if it would lock out legitimate users.
- In a real system, handle invalid data types and technical errors, return generic login failures, and ensure library error messages never leak account details.
- **Never log passwords, full hashes, MFA codes, or session tokens** during debugging.

### Essential length test cases

| Test case | Expected result under a no-silent-truncation policy |
|---|---|
| 71 ASCII bytes | Created and verified successfully |
| 72 ASCII bytes | Created and verified successfully |
| 73 ASCII bytes | Explicitly rejected on creation |
| 71 ASCII letters + `é` (73 UTF-8 bytes) | Explicitly rejected on creation |
| 18 `🔒` emoji (72 bytes) | Within byte limit, if other policy rules permit |
| 19 `🔒` emoji (76 bytes) | Explicitly rejected on creation |
| Malformed hash or unsupported cost | No session issued; technical error classified safely |
| Same password hashed twice | Two hash strings generally differ due to unique salts; both verify |

Never test using real user credentials. Use synthetic test data and the exact library/version running in production.

## 7. If You Need to Support Passwords Longer Than 72 Bytes

There are two approaches with very different operational characteristics.

### 7.1. Prefer migrating to another password KDF

For new systems or when upgrades are feasible, **Argon2id** is usually the preferred choice where library and infrastructure support exist. **scrypt** is another memory-hard option. **PBKDF2** can fit specific compatibility or compliance mandates.

These schemes still need **reasonable input length limits to prevent overload**, but they do not share the historical 72-byte silent truncation trap common to bcrypt.

Comparison from a length perspective:

| Solution | Long-password handling | Constraints to watch |
|---|---|---|
| **Standard bcrypt** | Many implementations limit to 72 bytes; may truncate or error depending on version | Needs explicit byte policy and legacy compatibility |
| **Argon2id** | Supports long inputs within API/library bounds | Memory cost, time cost, parallelism, request and concurrency limits |
| **scrypt** | Supports long inputs within API/library bounds | N/r/p parameters, memory and verification cost |
| **PBKDF2** | Supports long inputs within API/library bounds | Iteration count, HMAC variant, compliance and performance |

**Never choose an algorithm based solely on maximum length.** Offline guessing risk and RAM/CPU costs remain decisive; simply removing the length cap while storing raw SHA-256 is never secure.

### 7.2. Pre-hashing before bcrypt is a custom scheme, not a quick fix

Some systems use a **pre-hash + bcrypt** variant to accept long passwords. This **is not drop-in standard bcrypt**, but rather a **distinct credential scheme** requiring consistent versioning, encoding, and verification rules.

Avoid mistakes such as:

- Hashing the password with SHA-256 and passing **raw binary bytes** to a bcrypt API expecting NUL-terminated strings; input may be unexpectedly truncated.
- Using an unkeyed fast digest arbitrarily as bcrypt input; assess *password shucking* risks and compatibility with external hash sources.
- Calling `hash(password)` and string-encoding it without pinning the algorithm, encoding, or version, leading to verification mismatches during migration.
- Calling a framework's `bcrypt_sha256` mechanism while storing it under the same prefix as standard bcrypt, making the system unable to tell the two computations apart.
- Treating pre-hashing as an excuse to skip random salts, proper cost, or login-flow protections.

If a pre-hash scheme is strictly required, choose one designed and vetted by a reputable library or framework. Incorporating a pepper/HMAC requires an independently managed secret key, a rotation/recovery plan, and safe output encoding; **do not invent ad-hoc algorithm combinations** to work around the 72-byte limit.

When a system can deploy Argon2id, **algorithm migration is usually cleaner and easier to maintain** than building a custom pre-hashing layer in front of bcrypt.

## 8. Legacy Hashes That Silently Truncated: How to Identify Them

A bcrypt record **generally carries no information about "how many bytes the user entered"** when the hash was generated. Thus, inspecting `$2b$...` alone cannot tell whether the original password was 50 bytes or 100 bytes, nor whether silent truncation occurred.

Sources of evidence you can examine when assessing legacy data:

- The library version and bindings running at the time hashes were generated.
- Application length-validation and encoding rules in that release.
- Change history for registration, password reset, and credential-update APIs.
- Stored credential policy version metadata, if available.
- Simulation test suites against the old library using **synthetic** passwords of 72, 73, and 100 bytes.

Never collect real user passwords to investigate; hashes and audit logs are also sensitive assets and should only be inspected under authorized access.

### 8.1. What counts as "verified" from a legacy hash?

If the old implementation truncated at 72 bytes, a successful `verify` only proves **input equivalence under the old verification semantics**. It **does not prove that all bytes beyond the limit** match the password the user entered when creating the hash.

This creates an important distinction when the application wants to:

1. Allow the user to log into their old account.
2. Migrate the hash from bcrypt to Argon2id.
3. Claim it has verified the entire long string and adopt it as the new secret.

Step (1) can be handled via a risk-managed legacy authentication path. Step (3) **cannot be inferred from a truncated bcrypt verify alone**.

### 8.2. Controlled migration path

An architectural design option:

```mermaid
flowchart TD
    A["Receive password and identify credential scheme"]
    B{"Argon2id or new scheme hash?"}
    C["Verify full input under new scheme"]
    D["Legacy bcrypt: identify policy/version"]
    E{"UTF-8 input exceeds 72 bytes?"}
    F["Legacy verify under controlled mechanism"]
    G["Require additional verification and set new password"]
    H["If password valid and eligible: consider safe upgrade"]
    I["Issue session only after required auth checks pass"]

    A --> B
    B -- "Yes" --> C --> I
    B -- "No" --> D --> E
    E -- "Yes" --> F --> G --> I
    E -- "No" --> F --> H --> I
```

**Branch where password exceeds 72 bytes:** if legacy verification only checked the prefix, do not automatically rehash the **entire** submitted string into Argon2id based solely on that match. Require **independent step-up MFA, proof of ownership through a secure flow, and then a new password choice**. Whether to grant a restricted session or enforce an immediate reset depends on your product's risk model.

**Branch where password does not exceed 72 bytes:** once the legacy scheme verifies accurately and policy allows, the application may consider rehashing to Argon2id after a valid login. However, if the application historically permitted passwords >72 bytes, a matching 72-byte candidate could merely be the **prefix** of an originally longer password; sensitive accounts warrant additional risk evaluation and extra verification before replacing the credential.

**There is no general algorithm to recover a discarded suffix** from a legacy bcrypt hash. If the application needs the new password to cover the entire string, the user must **choose a new password** in an authenticated flow with an appropriate level of assurance.

### 8.3. Upgrading the library in a live system

Before changing a bcrypt library or wrapper version:

1. Test inputs >72 bytes on **both old and new versions** using synthetic test data.
2. Determine the proportion of hashes/credentials using legacy schemes (if metadata exists).
3. Ensure all instances during rollout/rollback can verify valid hashes in supported formats.
4. Standardize UTF-8 encoding and Unicode handling rules.
5. Design user notifications and recovery flows for legacy long passwords to avoid widespread lockouts.
6. Monitor `verify` errors, byte-length errors, reset rates, and performance during canary/phased rollout.

Never enable global silent truncation on a new system merely to mask compatibility errors. Keep the migration path scoped, monitored, and paired with clear sunset criteria.

## 9. Migrating from bcrypt to Argon2id and Other KDFs

A system can store multiple credential schemes during a transition period, provided each record includes full **algorithm, version, cost parameters, salt, and digest** or relies on trusted metadata to select the correct verifier.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Auth service
    participant DB as Credential store
    participant K as Password KDF
    U->>A: Login
    A->>A: Anti-abuse, input limit checks
    A->>DB: Read hash and scheme metadata
    DB-->>A: Legacy bcrypt or new hash
    A->>K: Verify under exact scheme/version
    K-->>A: Result + legacy limit warning if applicable
    alt Legacy truncated and needs extra verification
        A->>U: Step-up / secure recovery
        U->>A: Additional proof, set new password
        A->>K: Hash new password with Argon2id, fresh salt
        K-->>A: New hash
        A->>DB: Conditional update
    else Eligible for upgrade from verified input
        A->>K: Rehash with current algorithm/cost
        K-->>A: New hash
        A->>DB: Conditional update
    end
    A->>A: Check account status and remaining MFA/risk checks
    A-->>U: Issue session after full authentication
```

Principles to maintain:

- **Verify using the exact parameters of the old hash.** Never apply a new salt and compare two hash strings.
- **Rehash from a new password or one verified with adequate assurance.** Never re-hash a legacy bcrypt digest itself and treat it as a proper password hash replacement.
- **Generate a unique salt for every new hash.** Salts do not need to be secret, but must come from a cryptographic random source.
- **Benchmark KDF parameters.** Memory-hard Argon2id requires RAM/CPU and concurrency bounds; scrypt also needs a memory budget, while bcrypt and PBKDF2 primarily consume CPU work factor.
- **Ensure atomic/conditional updates** so a rehash does not overwrite a password changed in another session, e.g., by comparing credential version or old hash value in the update.
- **Keep new-hash verification working during code rollbacks.** Reverting hash-creation settings in a deployment will not automatically revert already-upgraded records to the old algorithm.

If a password is suspected of being compromised, merely raising the cost or switching hash algorithms **does not** eliminate the risk of an attacker using that same password at login. In that case, require a password change, protect sessions, enforce MFA/passkeys, and run incident response.

## 10. Input Constraints and Denial-of-Service Protection

bcrypt's 72-byte limit is distinct from a **request-size limit** designed to prevent abuse. With any KDF, applications must reject huge inputs, throttle requests, and prevent verifications from exhausting CPU or RAM.

Useful controls:

| Control | Purpose |
|---|---|
| Request / password size limit before KDF | Avoid processing gigantic strings or unnecessary allocations |
| bcrypt byte-length check | Prevent silent truncation or create/verify inconsistencies |
| Rate limiting per account, source, and global traffic | Curb online brute force, credential stuffing, and distributed bots |
| Concurrent KDF task cap | Prevent CPU/RAM exhaustion during bursts of verify and rehash |
| Bounded queues and backpressure | Prevent unbounded request queuing |
| Generic login failure responses | Reduce leakage of account existence and scheme errors |
| MFA/passkeys, session controls | Limit impact if a password is guessed or leaked |
| Monitoring library and migration errors | Catch compatibility issues during upgrades |

Never log raw passwords, 72-byte prefixes, full hashes, OTPs, reset tokens, or session tokens. If you need to measure how many users hit length errors, collect only **aggregate counts/length buckets** and policy version metadata as strictly needed, respecting privacy.

Note that differing responses between "account does not exist," "password too long," and "wrong password" can inadvertently become an **account enumeration** channel. Tailor responses by context: on authenticated create/change-password screens, explain limits clearly; on public login screens, use safe generic messages and evaluate timing behavior.

## 11. Practice Scenario: Upgrading the bcrypt Library After Years in Production

A learning application has three groups of accounts:

- **Group A:** bcrypt hashes created on an old system that allowed UTF-8 passwords longer than 72 bytes and may have silently truncated them.
- **Group B:** bcrypt hashes created more recently, where the app already rejected strings over 72 bytes.
- **Group C:** Argon2id deployed for new accounts.

The team plans to upgrade the bcrypt library to reject all inputs >72 bytes while automatically **rehashing every password after login** to Argon2id.

### Analysis

**Group B:** policy is consistent; passwords can be verified with bcrypt and migrated to Argon2id when security criteria are met.

**Group C:** continue verifying with Argon2id. If older parameters need upgrading, rehash under policy; long passwords can be accepted within safe API bounds.

**Group A:** if you simply switch to a new bcrypt function that rejects >72 bytes, users with previously accepted long passwords may be locked out. Conversely, if you emulate silent truncation and automatically hash the entire input with Argon2id, the app may adopt an unverified suffix as a valid secret.

### Rollout plan

1. Test old and new behavior using synthetic 72-, 73-, and 100-byte passwords and Unicode inputs.
2. Distinguish scheme or policy versions if available; if groups cannot be reliably separated, treat legacy bcrypt conservatively.
3. For Group A, provide a controlled **additional verification and password-reset flow**, prioritizing an independent authentication factor where suffix verification is uncertain.
4. For Groups B and C, upgrade conditionally once the password verifies under the proper policy.
5. Monitor login and reset errors without exporting passwords or hashes; prepare user support for affected accounts.
6. Ensure all running application versions can verify both retained legacy bcrypt and new Argon2id hashes throughout the transition.
7. Once ready, stop creating new bcrypt hashes and schedule retirement of the legacy verifier path based on actual migration rates.

No "trick" involving extra salts, higher cost, or encrypting additional DB columns can recover password bytes discarded by an old bcrypt function.

## 12. Mistakes to Avoid

| Misconception / wrong action | Consequence | Correct approach |
|---|---|---|
| "bcrypt supports up to 72 **characters**" | Unicode can exceed 72 bytes with fewer characters | Check byte length after consistent encoding |
| "A 100-byte password is stronger because it's longer" | Under truncating bcrypt, byte 73 onward is unverified | Avoid silent truncation; move to a KDF supporting long inputs |
| "High cost fixes the 72-byte limit" | Guessing cost rises, yet the suffix is still ignored | Handle input limits and compatibility separately |
| "A different hash after password change means the secret changed" | A new salt changes the hash even if the effective 72 bytes stayed identical | Review password-change policies and legacy truncation |
| "Every bcrypt library silently truncates" | Some versions throw errors, breaking logins on upgrade | Test the exact library, version, and API |
| "`len(password)` gives the byte length" | Counts code points or UTF-16 code units instead of UTF-8 bytes | Measure `len(password.encode("utf-8"))` or equivalent |
| "Just pre-hashing with SHA-256 before bcrypt solves it" | Can create hard-to-manage schemas, NUL/encoding bugs, and other risks | Use a vetted scheme or migrate to Argon2id |
| "A legacy bcrypt match proves the full long suffix" | May accept or reset credentials from unproven input | Require step-up/password reset per policy |
| "Just hash the old bcrypt digest with Argon2id" | Does not match hashing the actual password and fails to eliminate legacy weaknesses | Rehash from a new/verified password, or trigger a reset |
| "MFA removes the need for secure password hashing" | Passwords can still be cracked and reused on other services | Combine a strong KDF with MFA/passkeys and anti-abuse controls |

## 13. Implementation Checklist and Self-Check Questions

**Checklist:**

- [ ] Verified >72-byte behavior of the exact bcrypt library/version deployed.
- [ ] New bcrypt hash creation **never silently truncates** and enforces an explicit byte-length policy.
- [ ] Frontend and backend understand the difference between Unicode characters, UTF-16 code units, and UTF-8 bytes.
- [ ] No silent trimming, normalization, or encoding mismatch between create and verify.
- [ ] Classified or prepared a safe strategy for legacy bcrypt hashes that previously allowed >72-byte inputs.
- [ ] Never automatically treat a >72-byte suffix as proven just because a legacy verify succeeded.
- [ ] Step-up, reset, and safe recovery flows exist when upgrading libraries or algorithms.
- [ ] bcrypt hashes use unique random salts, benchmarked cost, and complete storage formatting.
- [ ] Roadmap exists for Argon2id/scrypt or a suitable KDF for long passwords, with resource bounds.
- [ ] Login flow enforces rate limiting, concurrent verification limits, and MFA/passkeys where appropriate.
- [ ] Never log passwords, password prefixes, full hashes, OTPs, or tokens.
- [ ] Canary/rollback deployments preserve the ability to verify hashes created by the new algorithm.

**Self-check questions:**

1. Why does `"a" * 71 + "é"` exceed the 72-byte limit despite having 72 characters in Python?
2. If two passwords share the first 72 bytes but have different suffixes, what may a silently truncating legacy bcrypt verifier return?
3. Why does raising cost or changing salt not fix ignored suffixes?
4. Why shouldn't you rely solely on JavaScript's `password.length` to enforce a UTF-8 bcrypt limit?
5. When a new bcrypt library begins throwing errors on >72-byte passwords, which users can be affected?
6. What remains unproven if a legacy bcrypt verify succeeds on a 100-byte input?
7. Why can automatically rehashing all 100 bytes into Argon2id change the secret without verifying it?
8. When should you migrate to Argon2id rather than building a custom pre-hashing mechanism before bcrypt?
9. Does a 60-character bcrypt hash reveal the original password's length?
10. Why must algorithm migration preserve verification compatibility during application rollbacks?

**Remember:** bcrypt's historical limit is **72 input bytes** in many common implementations. Bytes differ from characters; silent truncation can allow distinct long passwords to verify identically. Safe design requires confirming exact library behavior, enforcing explicit byte-length checks, avoiding silent edits to user secrets, and **exercising special care with legacy hashes during upgrades**. Salts, cost, MFA, and stronger KDFs are complementary layers, yet none can prove bytes of a password that the old verifier never checked.
