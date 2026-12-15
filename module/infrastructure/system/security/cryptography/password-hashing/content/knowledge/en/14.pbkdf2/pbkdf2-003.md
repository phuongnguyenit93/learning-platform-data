# Iteration Count in PBKDF2

## 1. What Is Iteration Count and Why Does It Matter?

**PBKDF2** (*Password-Based Key Derivation Function 2*) is a password-based key derivation function specified in PKCS #5 (RFC 8018). PBKDF2 combines a password, a **salt**, a pseudorandom function (*PRF*) such as HMAC-SHA-256, and an **iteration count** (denoted `c`) to produce a derived key. When used for password storage, a sufficiently large `c` ensures that **each guess against a password requires more computational work**.

In the **PBKDF2** chapter of module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, we learn how to store and verify passwords safely against **offline guessing**, distinguish password hashing from conventional encryption, compare Argon2id, bcrypt, scrypt, and PBKDF2, and practice salting, cost tuning, hash upgrades, and login-flow protection.

The iteration count acts as a **cost tuning knob**: increasing rounds forces an attacker with a copy of the password hashes to spend more resources testing candidates, though the server also pays a similar cost when users log in. Choosing `c` too low makes attacks cheap; choosing it too high can cause CPU exhaustion and DoS.

After this lesson, you will be able to:

1. Explain which PRF calls `c` counts and how it affects total computational work.
2. Distinguish iteration count from salt, derived key length, and password entropy.
3. Choose an iteration count using approved guidance and **real-infrastructure benchmarks**.
4. Store the iteration count alongside the hash to verify legacy records and perform controlled upgrades.
5. Recognize PBKDF2's limitations against offline attacks, API attacks, and operational failures.

> **Core principle:** Increasing the iteration count **raises the cost of checking one candidate**; it does not turn a weak password into an unguessable secret and does not replace MFA or rate limiting.

## 2. How Does PBKDF2 Compute With the Iteration Count?

### 2.1. Input Components

```text
DK = PBKDF2(
    PRF        = HMAC-SHA-256,
    password   = P,
    salt       = S,
    iterations = c,
    dkLen      = 32 bytes
)
```

| Component | Meaning | Implementation notes |
| --- | --- | --- |
| `P` | Password converted to bytes under a consistent policy | User secret; never store or log in plaintext |
| `S` | Unique random salt per hash | Can be public in the DB, but must be generated with a CSPRNG |
| `PRF` | Pseudorandom function such as HMAC-SHA-256 | Algorithm name must be stored with the verifier or unambiguously identified by format |
| `c` | Number of PRF rounds **per output block** | Must be a positive integer with resource-control bounds |
| `dkLen` | Requested derived key length | Not the number of bits of password entropy |
| `DK` | Derived result used for verification | Protect the DB because an attacker can guess offline if stolen |

PBKDF2 is a KDF, **not encryption with a key to decrypt passwords back**. When users forget their passwords, the system must provide a secure reset flow, not "decrypt" the verifier.

### 2.2. Single Output Block Formula

In PBKDF2 per RFC 8018, for the block with index `i`:

```text
U_1 = PRF(P, S || INT_32_BE(i))
U_2 = PRF(P, U_1)
U_3 = PRF(P, U_2)
...
U_c = PRF(P, U_(c-1))

T_i = U_1 XOR U_2 XOR ... XOR U_c
```

`INT_32_BE(i)` is the block index integer represented as 4 big-endian bytes. XOR produces `T_i`; blocks are concatenated and truncated to `dkLen`. **Each block requires exactly `c` PRF calls** by the structure of the algorithm.

With HMAC-SHA-256, each output block has `hLen = 32 bytes`. The corresponding block count and PRF call count are:

```text
blocks    = ceil(dkLen / hLen)
PRF_calls = c × blocks
```

**Example A:** `c=600000`, `dkLen=32`, HMAC-SHA-256: one block, **600,000 PRF calls**.

**Example B:** still `c=600000`, `dkLen=64`: two blocks, **1,200,000 PRF calls**.

This is a **PRF call count**, not a number of milliseconds, RAM bytes allocated, or security bits. Actual runtime depends on the HMAC algorithm, library implementation, CPU, and concurrent load. Do not confuse `c` with Argon2id's `t`, scrypt's `N`, or bcrypt's exponential cost factor.

### 2.3. Why Run Many HMAC Rounds?

A fast hash such as direct SHA-256 on passwords lets an attacker test vast numbers of candidates once they obtain the DB. PBKDF2 requires iterating a PRF so each candidate costs more CPU, creating an economic barrier against bulk guessing.

However, PBKDF2 is **not designed to be memory-hard** like Argon2id or scrypt. GPUs and specialized hardware can still run many guesses in parallel. The iteration count slows down attempts, **does not guarantee immunity against powerful hardware**, and cannot fix common passwords like `123456`.

## 3. How Does Raising the Iteration Count Change Cost?

Holding PRF, `dkLen`, library, and environment constant, the dominant PBKDF2 workload scales roughly **linearly** with `c`.

| Iteration count | PRF calls with HMAC-SHA-256, `dkLen=32` | Relative to 100,000 rounds |
| ---: | ---: | ---: |
| 100,000 | 100,000 | 1x |
| 300,000 | 300,000 | 3x |
| 600,000 | 600,000 | 6x |
| 900,000 | 900,000 | 9x |
| 1,200,000 | 1,200,000 | 12x |

Increasing from 300,000 to 600,000 rounds **doubles the PRF call count**. Increasing from 300,000 to 900,000 rounds **triples it**. This is only a model-level work ratio, not a measurement of p95 or p99 latency.

### Hypothetical Latency Example

Suppose on **one specific machine**, PBKDF2-HMAC-SHA-256 at 300,000 rounds takes roughly 100 ms of equivalent CPU time. At 600,000 rounds, PRF processing could take nearly twice as long; **200 ms is purely an illustrative estimate**, not a benchmark result.

If there are 50 concurrent verifications, each consuming roughly 200 ms of CPU, total compute work is around `50 × 0.2 = 10 CPU-seconds`. That figure does not mean every request waits exactly 10 seconds: CPU cores, queues, the scheduler, and resource utilization determine actual latency.

**Trade-off:** raising `c` makes offline guessing more expensive for attackers, while simultaneously increasing verification cost for **legitimate users and failed login attempts**.

## 4. Mapping Against the Threat Model

| Scenario | What does the attacker have? | How does iteration count help? | Other controls required |
| --- | --- | --- | --- |
| **Offline** guessing | Copied hashes, salts, and DB metadata | Raises PBKDF2 cost **per candidate** | Hard-to-guess passwords, unique salt, DB/backup protection; consider memory-hard KDF |
| **Online** guessing | Live login API | Not the primary barrier; server itself must run the KDF | Rate limiting, concurrency limits, credential-stuffing defense, MFA |
| **Credential stuffing** | Plaintext passwords leaked elsewhere | Cannot block entering a valid password | Unique passwords, breached-password blocklist, MFA/passkeys |
| **Phishing** | User submits secret to a fake site | Does not prevent credential/session theft | Phishing-resistant auth, session management, device protection |
| **DoS** via login | Adversary sends high request volume | High `c` can **overload the server** | Request throttling, KDF concurrency limits, monitoring, recovery controls |

A unique random salt per hash differentiates outputs and prevents sharing computations or precomputed hash tables across salts. **A public salt adds no secret entropy to the password.** If an attacker steals the hashes, they typically know `c` and the salt as well; they can still test weak passwords one by one.

A **pepper** is an *optional* additional secret key that, if used, must live outside the DB with a rotation/recovery plan. A pepper does not replace salts, iteration counts, hard-to-guess passwords, or MFA.

## 5. Choosing an Iteration Count for Production Systems

### 5.1. No Single Number Fits Every Application and Every Year

Guidance from OWASP, NIST, internal standards, or compliance mandates may specify different numbers or parameter-selection methods depending on **PRF and context**. Iteration levels must be reviewed periodically as hardware and attacker capabilities evolve.

In the example code below, `600000` is an **illustrative parameter for practice**, not an assertion that every service or current guideline requires that exact number. Before deploying, check applicable standards and run real benchmarks; if compliance applies, verify the **approved cryptographic modules and libraries**, not just the PBKDF2 algorithm name.

### 5.2. Selection Process

1. **Define objectives:** service type, DB leak risk, peak login rate, node/pod count, available CPU, SLA, and compliance obligations.
2. **Lock down algorithm parameters:** choose exact `PBKDF2-HMAC-SHA-256` (or approved PRF), salt length, `dkLen`, password encoding, and storage format.
3. **Pick a starting iteration baseline** from active guidance documents; never use 1 round or an arbitrary number in production.
4. **Benchmark on a production-like environment:** run multiple hash and verify passes; collect p50/p95/p99, CPU, throughput, and queue length.
5. **Load test under concurrency:** simulate login attacks, traffic spikes, and single-node loss; cap concurrent KDF tasks.
6. **Pick a balanced operating point:** costly for offline guessing while preserving login UX and availability.
7. **Document the decision:** algorithm, iteration count, library/version, benchmark data, approver, and review date.

Do not use a single run on a personal laptop to size an entire cluster; and do not benchmark only registration while ignoring **failed verifications** that can spike unexpectedly.

### 5.3. When FIPS or Specific Standards Apply

PBKDF2-HMAC appears in many environments requiring compatibility or compliance. However, an implementation **does not automatically achieve FIPS compliance simply by calling PBKDF2**: you must evaluate the applicable standard version, certified or approved cryptographic modules/libraries, operating modes, and system configuration.

In greenfield systems without such constraints, **Argon2id** is generally preferred because it allows tuning **memory** cost alongside time. If PBKDF2 must be used, ensure iteration counts, salts, and surrounding controls meet your objectives rather than treating iterations as the sole line of defense.

## 6. Storing Iteration Count in the Password Verifier

A PBKDF2 record must contain or reliably reference:

- KDF/PRF (for example `pbkdf2_sha256`).
- Iteration count `c` used when creating the hash.
- The record's unique random salt.
- Derived key / verifier and formatting info sufficient to determine `dkLen`.
- Password encoding rule version if input processing has changed over time.

Example **illustrative application-defined format** — **not a universal PHC format for PBKDF2**:

```text
pbkdf2_sha256$600000$<salt-base64>$<derived-key-base64>
```

Base64 is merely a byte representation, **not secret encryption**. Prefer formats natively supported by established libraries/frameworks where available. Even with salt and iterations, hashes remain sensitive data; protect DBs/backups and never expose them in API responses or logs.

Suppose account A stores `c=200000`, while new hash policy has moved to `c=600000`. When A logs in, the server must **verify using the stored 200,000 rounds**, and only then generate a new hash with current iterations if the password matches. **You cannot upgrade by editing the digits in the DB**: the old output was computed at the old cost.

### Verification and Upgrade Flow

```mermaid
flowchart TD
    A["Login: user enters password"] --> B["Read algorithm, c, salt, and verifier"]
    B --> C["Validate format and cost bounds"]
    C --> D{"Record supported?"}
    D -- "No" --> E["Reject safely and emit secret-free metric"]
    D -- "Yes" --> F["Compute PBKDF2 with stored c and salt"]
    F --> G{"Safe comparison succeeded?"}
    G -- "No" --> H["Reject and throttle attempts"]
    G -- "Yes" --> I{"Below current cost?"}
    I -- "Yes" --> J["New salt + new hash with current c"]
    J --> K["Conditional update without overwriting password changes"]
    I -- "No" --> L["Check MFA/account status and issue session"]
    K --> L
```

**Verifying an old hash** and **creating a new hash** are two separate operations. When changing cost or algorithms, legacy verifiers must remain supported per policy during migration; there is no way to transform an old `DK` into a new `DK` for the original password without knowing that password.

## 7. Python Practice: PBKDF2-HMAC-SHA-256

Python provides `hashlib.pbkdf2_hmac`. The example below uses explicit metadata, a random salt, iteration bounds checking, and byte comparison via `hmac.compare_digest`. This is **illustrative core hash/verify code**, not a complete production login flow.

```python
import base64
import binascii
import hashlib
import hmac
import secrets

SCHEME = "pbkdf2_sha256"
CURRENT_ITERATIONS = 600_000   # Illustrative; must benchmark and check standards.
MIN_SUPPORTED_ITERATIONS = 100_000  # Approved legacy hash range (example).
MAX_SUPPORTED_ITERATIONS = 2_000_000  # Prevents malformed records causing DoS.
SALT_LEN = 16
DK_LEN = 32


def password_bytes(password: str) -> bytes:
    if not isinstance(password, str):
        raise TypeError("Password must be a string")
    # Do not trim, lowercase, or truncate passwords.
    return password.encode("utf-8")


def derive(password: str, salt: bytes, count: int) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes(password),
        salt,
        count,
        dklen=DK_LEN,
    )


def create_hash(password: str) -> str:
    salt = secrets.token_bytes(SALT_LEN)
    result = derive(password, salt, CURRENT_ITERATIONS)
    salt_b64 = base64.b64encode(salt).decode("ascii")
    result_b64 = base64.b64encode(result).decode("ascii")
    # Illustrative format: scheme$iterations$salt$derived_key
    return "$".join((SCHEME, str(CURRENT_ITERATIONS), salt_b64, result_b64))


def parse_hash(stored: str):
    if not isinstance(stored, str) or len(stored) > 256:
        return None
    parts = stored.split("$")
    if len(parts) != 4 or parts[0] != SCHEME:
        return None
    count_text = parts[1]
    if not count_text.isascii() or not count_text.isdigit():
        return None
    if len(count_text) > 9:
        return None
    count = int(count_text)
    if not MIN_SUPPORTED_ITERATIONS <= count <= MAX_SUPPORTED_ITERATIONS:
        return None

    try:
        salt = base64.b64decode(parts[2], validate=True)
        expected = base64.b64decode(parts[3], validate=True)
    except (ValueError, binascii.Error):
        return None
    if len(salt) != SALT_LEN or len(expected) != DK_LEN:
        return None
    return count, salt, expected


def verify_and_plan_upgrade(stored: str, candidate: str):
    parsed = parse_hash(stored)
    if parsed is None:
        return False, None
    count, salt, expected = parsed
    try:
        actual = derive(candidate, salt, count)
    except (TypeError, UnicodeError):
        return False, None
    if not hmac.compare_digest(actual, expected):
        return False, None

    # Only upgrade iteration count after the password verifies successfully.
    if count < CURRENT_ITERATIONS:
        return True, create_hash(candidate)
    return True, None
```

### 7.1. Understanding the Example Correctly

1. `secrets.token_bytes(16)` generates a fresh random salt **for every hash creation**. The salt is stored alongside the verifier.
2. `hashlib.pbkdf2_hmac` is provided by the library; **do not hand-roll PBKDF2/HMAC/XOR** for production.
3. `hmac.compare_digest` reduces information leakage about mismatched byte positions when comparing equal-length byte strings; it **does not eliminate all timing differences across the entire API**.
4. `MIN_SUPPORTED_ITERATIONS` and `MAX_SUPPORTED_ITERATIONS` are **illustrative bounds**. Production systems must inventory legacy hash costs before setting thresholds so valid accounts with lower `c` are not accidentally locked out.
5. `count` comes from **server-managed metadata**, never from client requests. The parser still bounds length and cost so corrupted or tampered records cannot consume unbounded CPU.
6. If changing PRF, `dkLen`, salt length, or Unicode rules, introduce a corresponding scheme/verifier and test legacy records rather than reinterpreting old hashes under new rules.
7. Input size bounds, attempt rate limits, and concurrent KDF limits belong at the API layer; nonexistent-account and wrong-password errors should not reveal account existence.

### 7.2. Testing Salt and Verification Properties

```python
sample = "Mat-khau-minh-hoa-khong-dung-that"
record_a = create_hash(sample)
record_b = create_hash(sample)

assert record_a != record_b   # Fresh salt, negligible collision probability.
assert verify_and_plan_upgrade(record_a, sample)[0]
assert verify_and_plan_upgrade(record_b, sample)[0]
assert not verify_and_plan_upgrade(record_a, "sai-mat-khau")[0]
```

Two different hashes are expected because the salts differ; it does not mean the password changed or gained strength. Only use dummy passwords in tests; never print real hashes or passwords to logs.

### 7.3. Benchmarking in a Test Environment

```python
import hashlib
import statistics
import time

sample_password = b"benchmark-only-no-real-password"
sample_salt = b"example-salt-001"  # Fixed only inside this benchmark.

for count in (200_000, 400_000, 600_000, 900_000):
    times_ms = []
    for _ in range(5):
        start = time.perf_counter()
        hashlib.pbkdf2_hmac(
            "sha256",
            sample_password,
            sample_salt,
            iterations=count,
            dklen=32,
        )
        times_ms.append((time.perf_counter() - start) * 1000)
    print(count, round(statistics.median(times_ms), 1), "ms")
```

**Note:** a fixed salt in this benchmark snippet **is not how real password hashes are created**. When storing verifiers, use a CSPRNG and a fresh salt. Results here reflect only the median of single runs on a test machine; measure p95/p99 and concurrent load on production-like infrastructure before deciding.

## 8. Upgrading Iteration Counts Without Locking Out Users

Suppose legacy data has `c=200000`, and the system moves to `c=600000`. This is a **simulated scenario**, not a claim that a specific value is required by current standards.

### Phase A — Inventory and Preparation

- Count accounts by **algorithm and iteration count** without exposing real hashes on dashboards.
- Identify every flow that creates or verifies passwords: registration, login, reset, password change, mobile apps, and auxiliary services.
- Benchmark the new configuration under load with KDF concurrency limits and latency monitoring.
- Ensure the schema includes PRF, cost, salt, and derived key; legacy verifiers remain supported.

### Phase B — Deploy Readers Before Writers

- Deploy all nodes capable of **verifying both 200,000- and 600,000-round hashes**.
- Once every node is ready, switch **new hash creation** to 600,000 rounds.
- Registrations and password changes use fresh salts and the new iteration count.

### Phase C — Rehash on Successful Login

- When encountering an old hash, verify using the **stored 200,000 rounds**.
- If valid, generate a fresh salt, compute the 600,000-round hash, and persist via a conditional update.
- If the user enters the wrong password, **do not rehash**.
- Accounts that never log in cannot be upgraded from the hash alone; keep legacy verification supported within policy limits or require a secure password reset.

Example *compare-and-swap* database update:

```sql
UPDATE users
SET password_hash = :new_hash
WHERE id = :user_id
  AND password_hash = :previous_hash;
```

If zero rows are updated, another request may have already rehashed or changed the password. Do not overwrite blindly; issuing a session must also consider credential state after a conflict to avoid accepting a password that was concurrently replaced.

**You cannot upgrade a hash by editing `200000` to `600000` directly in the DB**: the derived key must be recomputed from the password at the new cost. Changing cost also does not mean forcing users to pick a different password every few months.

## 9. Resource Limits and DoS Defense

PBKDF2 is intentionally CPU-intensive and can become a **bottleneck** if an API receives a flood of invalid requests. To keep a high iteration count from becoming a denial-of-service vulnerability:

- Rate-limit requests by account and risk signals, not by IP alone. Avoid permanent hard lockouts after just a few wrong attempts.
- Bound **concurrent** PBKDF2 operations using a worker pool/semaphore and a capped queue size.
- Bound input sizes before running the KDF, rejecting explicitly instead of **silently truncating passwords**.
- Validate metadata: PRF name and iteration count must be within approved allowlists and thresholds.
- Return appropriate generic responses to reduce account enumeration; never write passwords, full hashes, or tokens to logs/traces.
- Monitor CPU, p95/p99, queue length, timeouts, error/failure rate, and remaining legacy hash ratio.
- Protect databases and backups: rate limiting has no effect once hash records are copied.

**There is no need to maximize `c` at all costs.** A configuration that frequently breaks login availability undermines operational security, while common passwords remain easy candidates to guess.

## 10. Comparing Iteration Count With Other KDF Costs

| Algorithm | Key parameter | Tuned resource | Do not confuse with |
| --- | --- | --- | --- |
| **PBKDF2-HMAC** | `c` (PRF calls per block) | Primarily CPU work | Bits of password entropy, Argon2 memory |
| **bcrypt** | Exponential cost `2^cost` | Key-expansion work, scaling exponentially | One PBKDF2 round; note 72-byte limit in many implementations |
| **scrypt** | `N, r, p` | Time, memory, and processing per algorithm | Argon2's `p` |
| **Argon2id** | `m, t, p` | Memory, passes, and lanes | Argon2's `t` is not equivalent to PBKDF2's `c` |

You cannot conclude "one million rounds of PBKDF2 is stronger than three passes of Argon2id" from raw numbers alone. You must consider libraries, attacker hardware, memory hardness, user password distributions, and server budgets.

In greenfield environments free of compliance or compatibility constraints, Argon2id is typically preferred because memory cost can be tuned. PBKDF2-HMAC remains relevant in environments needing compatibility or approved cryptographic modules, provided it is configured and operated carefully.

## 11. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "More iterations give the password more entropy." | `c` raises testing cost, without changing how the password was generated. |
| "With a salt, we can set `c=1`." | Salt stops shared precomputation; an appropriate cost is still essential. |
| "High-iteration PBKDF2 is immune to GPUs/ASICs." | PBKDF2 is primarily CPU-bound, not memory-hard like Argon2id/scrypt. |
| "bcrypt cost 12 equals 12 PBKDF2 rounds." | The two parameters have different algorithmic semantics. |
| "Old hashes automatically upgrade when server config changes." | Must verify with old `c`, then rehash from a valid password. |
| "Editing `c` in the DB upgrades the hash." | No; the derived key must be recomputed. |
| "Increasing `dkLen` from 32 to 64 bytes makes the password twice as hard to guess." | `dkLen` adds no entropy; it may simply double the PRF blocks computed. |
| "Clients can request an arbitrary iteration count." | Verification round counts are server-managed metadata and must be bounded. |
| "If the API slows down, drop `c` to one round under heavy load." | Never silently downgrade; throttle load, tune policy, and upgrade methodically. |
| "Using PBKDF2 automatically achieves FIPS compliance." | Also depends on module, mode, standard version, and approved configuration. |
| "With PBKDF2, MFA and credential-stuffing defenses aren't needed." | Password KDFs do not replace login-layer defenses. |

## 12. Worked Exercises

### Exercise 1 — Counting PRF Operations

**Prompt:** PBKDF2-HMAC-SHA-256, `dkLen=32` bytes, `c=450000`. How many blocks and PRF calls are needed?

**Solution:** `hLen=32`, blocks = `ceil(32/32)=1`. Needs **450,000 PRF calls**.

### Exercise 2 — Changing Output Length

**Prompt:** Still using `c=450000`, HMAC-SHA-256, but `dkLen=64`. How does the PRF call count change?

**Solution:** There are `ceil(64/32)=2` blocks, totaling **900,000 PRF calls**. This **does not make the password twice as strong**.

### Exercise 3 — Comparing Two Iteration Levels

**Prompt:** A system increases from 300,000 to 900,000 rounds with the same PRF and `dkLen`. What is the primary PBKDF2 work ratio?

**Solution:** `900000/300000=3`, so **3x** as many PRF operations. Do not conclude production p99 is exactly triple without benchmarking under load.

### Exercise 4 — Salt and Guessable Passwords

**Prompt:** An account uses password `123456`, a random salt, and PBKDF2 with a high iteration count. Can the password be considered strong?

**Solution:** **No.** Cost raises the price per guess, yet `123456` remains a top candidate. You still need blocklists, long/unique passwords, MFA where appropriate, and DB protection.

### Exercise 5 — Upgrading Old to New

**Prompt:** A record stores `c=200000`; the new configuration is 600,000. The user enters the right password. What steps should run?

**Solution:** Verify with **200,000 rounds** and the old salt; if valid, generate a new salt, compute a 600,000-round verifier, and update conditionally. Do not edit old metadata without rehashing; do not upgrade on a failed password.

### Exercise 6 — CPU Exhaustion Attack

**Prompt:** A service accepts 1,000 concurrent login requests, each PBKDF2 taking roughly 200 ms of CPU. Estimate the total work and how to mitigate the risk.

**Solution:** Roughly **200 CPU-seconds** for that batch; apply rate limiting, concurrency limits, bounded queues, load distribution, monitoring, and benchmarks.

### Exercise 7 — Corrupted Metadata

**Prompt:** A record has `c=999999999`. If the verifier runs that value verbatim, what could happen?

**Solution:** CPU could be tied up for an extended time, causing DoS. Enforce cost bounds, format validation, alerts, and handling for corrupted hashes. Never fall back to verifying under a weaker config.

### Exercise 8 — When to Consider Argon2id?

**Prompt:** A new application has no obligation to pick PBKDF2, yet the dev team says "one million PBKDF2 rounds is definitely better than three Argon2id passes." Comment on this.

**Solution:** Round counts cannot be compared directly across two KDFs. Evaluate memory, time, hardware, library support, compliance needs, and benchmark results; Argon2id is usually preferred when usable.

## 13. Implementation Checklist and Completion Criteria

- [ ] Select PBKDF2-HMAC from a trustworthy library; do not hand-roll PRF/XOR loops.
- [ ] Explicitly record PRF, `c`, salt length, `dkLen`, input encoding, and format version.
- [ ] Generate random salts **unique per hash creation**; never use static salts or user IDs.
- [ ] Choose iteration counts based on **active** applicable guidance and production-like benchmarks.
- [ ] Bound concurrent PBKDF2 tasks and request sizes to prevent DoS.
- [ ] Store algorithm/cost/salt/verifier so old hashes remain verifiable when config changes.
- [ ] Validate input data/metadata and reject excessive iteration counts or unsupported formats.
- [ ] Compare results with a safe function; never emit real passwords/hashes in logs or APIs.
- [ ] Do not confuse CPU-heavy PBKDF2 with memory-hard KDFs or treat hashes as decryptable encryption.
- [ ] Deploy rate limiting, credential-stuffing detection, session management, and risk-based MFA/passkeys.
- [ ] Rehash **only after successful verification** with a fresh salt and conditional update; plan for inactive accounts.
- [ ] Monitor p50/p95/p99, CPU, queues, errors, low-cost hash ratio, and review schedules.

**Completion criteria:** You can explain iteration count as the **number of PRF invocations per output block**, calculate cost trends when changing `c` or `dkLen`, select parameters via benchmarks and applicable standards, store/verify metadata-rich hashes, and upgrade cost safely—while distinguishing PBKDF2's limits relative to Argon2id, bcrypt, and scrypt.

### References

- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2 formula, PRF, salt, iteration count, derived key length.
- [NIST SP 800-132 — Recommendation for Password-Based Key Derivation](https://csrc.nist.gov/pubs/sp/800/132/final): password-based key derivation principles; verify scope before applying to login.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): up-to-date PBKDF2 guidance, Argon2id/scrypt/bcrypt selection, salts, and hash upgrades.
- [Python hashlib — pbkdf2_hmac](https://docs.python.org/3/library/hashlib.html#hashlib.pbkdf2_hmac): PBKDF2-HMAC API in Python.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): password verifier guidance, passwords, and layered authentication defenses.
