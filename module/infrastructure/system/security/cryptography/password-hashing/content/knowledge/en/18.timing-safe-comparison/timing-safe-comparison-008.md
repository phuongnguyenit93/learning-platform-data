# Limits of constant-time in password verification

## 1. Problem: a safe comparison does not make the entire login safe

In the **Timing and constant-time** chapter, the lesson **“Limits of constant-time”** answers a practical question: **If a system already uses a digest comparison whose timing does not depend on secret content, is the login flow completely free of timing-attack risks?**

**Not yet.** A *timing-safe* comparison function only reduces leaks within the **scope of the operation that function performs**. From the moment a request reaches the server until a session is issued, there are many steps: looking up the account, checking status, reading the hash, parsing metadata, deriving keys with a password KDF, handling exceptions, checking MFA/risk, querying the DB, calling external services, and sending the response. These steps can have differing latencies based on **data or state that needs protection**, even when the final digest comparison uses the right API.

This content belongs to the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module: storing and verifying passwords securely against offline guessing risks, distinguishing password hashing from general-purpose encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, using salts, tuning computational cost, upgrading hashes, and protecting the login flow. Constant-time is **one leak-control layer**, not a replacement for those components.

After this lesson, learners can:

1. Explain accurately the meaning and scope of a *constant-time* comparison.
2. Recognize the difference between leaks in digest comparison and leaks across the **entire authentication API**.
3. Properly use `hmac.compare_digest` or password hashing library verifiers, without hand-writing sensitive comparisons.
4. Analyze **existing vs. non-existent account** branches, hashes with differing costs, MFA states, parse errors, and timeouts.
5. Design KDF resource controls, *user enumeration* defenses, and secret-free error handling.
6. Plan timing-leakage testing methodically, without treating a single benchmark as absolute proof.

## 2. What does constant-time actually mean?

### 2.1. The goal is preventing secrets from steering observable behavior

In cryptographic programming, an algorithm or operation is called **constant-time** under a specific security model when its control flow and data access patterns do not expose values considered secret. For comparing two byte sequences of **the same fixed length**, the goal is to avoid stopping right at the first differing byte.

The code below has an **early-exit** pattern:

```python
# WRONG PSEUDOCODE FOR COMPARING SECRET DATA
def early_exit_equal(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False
    for index in range(len(a)):
        if a[index] != b[index]:
            return False
    return True
```

If the first byte differs, only one loop iteration runs; if only the last byte differs, more iterations run. That difference in work can expose the mismatch position through timing measurements in contexts with enough sensitivity and observation counts.

Using a dedicated comparison function:

```python
import hmac

left = bytes.fromhex("00112233445566778899aabbccddeeff")
same = bytes.fromhex("00112233445566778899aabbccddeeff")
other = bytes.fromhex("00112233445566778899aabbccddee00")

assert hmac.compare_digest(left, same)
assert not hmac.compare_digest(left, other)
```

**Scope of guarantee:** `compare_digest` reduces the risk of timing leaks caused by the **content of two byte strings during comparison**; it does not ensure every step before and after it takes identical time or follows identical execution paths.

### 2.2. “Constant” does not necessarily mean an exact number of nanoseconds

Execution time can fluctuate due to:

- CPU scheduling, frequency scaling, and resource contention.
- Caches and memory bandwidth.
- Garbage collectors or interpreters.
- Virtualization, container quotas, and the operating system.
- DB, network, proxy, and external service latencies.

Therefore, the security goal is not claiming **every request runs in exactly 180 ms**, but limiting how **secret values systematically affect observable behavior**, under an appropriate attack model.

Never take the label “constant-time” on one function to claim a system is completely immune to side channels across every microarchitecture or deployment environment.

### 2.3. Which parameters are allowed to affect timing?

Identify **what is secret** in the threat model. For example:

| Value or property | Must it be hidden via constant-time? | Notes |
|---|---|---|
| Digest content to match | Should avoid early-exit branches on secret digest bytes | Use appropriate library/primitive |
| Content of secret HMAC key/token | Especially requires careful comparison and side-channel handling | Do not use leaking operators/custom loops |
| Length of two buffers in a compare API | Many APIs still require type and length checks | Do not assume length is also hidden |
| PBKDF2 iteration count or bcrypt cost in stored hash | Usually public metadata of the record, yet can disclose credential status/age | Avoid leaking account details via timing |
| Whether an account exists | May be data to protect from unauthenticated callers | Address enumeration via messages and timing |
| Candidate password just supplied by request sender | Sender already knows what they sent | Still protect in logs, memory, and other channels |

A system must clearly define **the secrets to protect** and **the adversary's observation surface** before choosing controls. Not every operation needs “equal time”, though branches tied to account status can create unwanted side-channel signals.

## 3. Two distinct layers of leakage

The timing surface can be divided into two layers.

**Layer A — local cryptographic operations:** digest comparison, MAC processing, verification algorithms for a secret value, or internal library paths. Here, an appropriate constant-time primitive has direct effect.

**Layer B — application workflow:** reading the DB, finding an account, selecting hash/KDF, checking quotas, account locks, MFA, logging, issuing cookies, calling external APIs, throwing exceptions, and returning HTTP. A timing-safe comparison function **cannot mask** differences from these steps.

```mermaid
flowchart TD
    A["HTTP login request"]
    B["Anti-abuse / validate input"]
    C["Lookup user + credential"]
    D{"Account exists?"}
    E["No record or use dummy hash"]
    F["Has real stored hash"]
    G["Read scheme/cost, check bounds"]
    H["Password KDF / verify"]
    I["Timing-safe digest comparison"]
    J["MFA, account status, session"]
    K["HTTP response"]
    A --> B --> C --> D
    D -- "No" --> E --> G
    D -- "Yes" --> F --> G
    G --> H --> I --> J --> K
```

The diagram deliberately places comparison near the end. **Even if I is completely constant-time, steps C, D, G, H, J, and K can still differ.**

In many Argon2id/bcrypt libraries, digest derivation and comparison are bundled into one `verify` API, without two steps that the application separates manually as in the conceptual diagram. In practical design, **prefer the official verify API**.

## 4. Limit #1: data of differing lengths or types

### 4.1. Timing-safe functions can still leak length

For Python, `hmac.compare_digest` is designed to reduce **content**-dependent timing differences, yet its documentation does not promise to hide every difference related to argument **length or type**.

This means:

- Use two values of compatible data types, preferring **bytes** for digests.
- Use digests of **fixed, validated length**.
- If a stored digest is missing or malformed, do not invoke the API as if it were a valid digest.
- Do not interpret checking length before compare as making the entire request constant-time.

Primitive-layer example:

```python
import hmac

def equal_fixed_digest(actual: bytes, expected: bytes) -> bool:
    # Assumes a scheme with a fixed 32-byte digest.
    if not isinstance(actual, bytes) or not isinstance(expected, bytes):
        return False
    if len(actual) != 32 or len(expected) != 32:
        return False

    return hmac.compare_digest(actual, expected)
```

This checks **type and length** before comparing digests. It **does not** hide timing differences if the record is malformed; record errors must be handled safely at the application layer.

### 4.2. Node.js: timingSafeEqual also requires matching inputs

In Node.js, `crypto.timingSafeEqual(a, b)` compares two compatible buffers/typed arrays and requires both inputs to have the **same byte length**. It can throw an error if lengths differ. Handle that condition upfront and prevent exceptions from becoming an information-leaking response path.

Example for a **32-byte digest**, not a complete login flow:

```javascript
const { timingSafeEqual } = require("node:crypto");

function equalDigest32(actual, expected) {
  if (!Buffer.isBuffer(actual) || !Buffer.isBuffer(expected)) {
    return false;
  }
  if (actual.length !== 32 || expected.length !== 32) {
    return false;
  }
  return timingSafeEqual(actual, expected);
}
```

**Do not invent “padding” to make two raw password strings equal length** before calling timingSafeEqual: that does not replace a password KDF and can alter password semantics. Trying to hide length with a custom adapter can also introduce other side channels.

### 4.3. Constant-time does not guarantee consistent string and Unicode handling

If hash creation uses UTF-8 while verification silently runs `trim()`, Unicode normalization, or another encoding, digests change or distinct passwords collide. Final timing-safe comparison **cannot fix input-handling mistakes**.

- Define an explicit encoding policy before the KDF.
- Do not strip whitespace, lowercase, or normalize Unicode unless the original hashing scheme did so.
- When changing rules, track metadata/versions and test legacy hashes.
- For bcrypt, note many implementations process at most **72 bytes** of input or reject longer ones; constant-time compare cannot recover suffixes that were ignored.

## 5. Limit #2: differing account lookup times

Suppose an application uses this simple logic:

```text
# PSEUDOCODE WITH ACCOUNT ENUMERATION RISK
record = database.find_user(identifier)
if record is None:
    return "Invalid login credentials"

matches = password_library.verify(record.hash, candidate_password)
if not matches:
    return "Invalid login credentials"
```

Even though **both branches return the same message**, the “account does not exist” path skips the KDF. If the KDF takes tens or hundreds of milliseconds, an adversary can observe a systematic discrepancy across repeated measurements.

This is a form of **user enumeration via timing**. It does not necessarily expose passwords, yet can expose whether an account exists, was registered earlier, or uses a different hash scheme.

### 5.1. Dummy hash is a conditional mitigation

One implementation choice is keeping a **valid, pre-generated dummy password hash** under an approved algorithm/cost. When an account does not exist, the application verifies against the dummy hash to narrow the work gap.

```text
record = credential_store.lookup(normalized_identifier)

if record exists:
    hash_to_check = record.password_hash
else:
    hash_to_check = PRECOMPUTED_DUMMY_HASH

matches = approved_verifier.verify(hash_to_check, candidate_password)

if not record exists or not matches:
    return generic_failure()

continue_risk_checks_and_required_factors()
```

**What not to do:** call `hash(candidate_password)` to generate a new dummy hash per request. That both adds extra cost, wastes new salts, and does not directly mirror the desired verification path.

**However, a dummy hash does not make the entire API constant-time:**

- DB lookups can differ between hits/misses, cache hits/cache misses, and error conditions.
- Real accounts might hold legacy bcrypt hashes, low-cost PBKDF2, or Argon2id at a different cost than the dummy.
- States such as account locked, password expired, reset required, MFA enrolled, and user disabled can create divergent branches.
- Dummy hashes consume **real RAM/CPU**, so they must sit within KDF bounds to prevent DoS.
- When supporting multiple legacy schemes, no single dummy hash matches every timing profile.

Hence this is strictly a **signal-reduction measure** that must be combined with uniform error messages, anti-abuse controls, account policy handling, and empirical testing.

### 5.2. Avoid confusing the objective

Do not let efforts to equalize timing lock out legitimate users or cause the API to bypass resource limits. If a service is overloaded, controlled load-shedding responses are safer than running unbounded KDFs just to “keep timing even”.

The goal is reducing the ability to infer **secrets or sensitive state from observable differences**, not forcing every business outcome to take identical time at all costs.

## 6. Limit #3: password KDFs and varying cost profiles

### 6.1. Constant-time compare does not replace a password KDF

Timing-safe digest comparison affects only the **final matching step**. It does not make a `SHA256(salt || password)` record hard to guess offline, and cannot replace Argon2id, bcrypt, scrypt, or PBKDF2 with appropriate costs.

| Algorithm | Role during verification | Timing-related limits |
|---|---|---|
| **Argon2id** | Memory-hard password KDF; verifier parses variant/version/memory/time/parallelism and salt | Overall timing still depends on cost, hardware, resources, and error paths; does not imply full HTTP constant-time |
| **bcrypt** | Primarily CPU-costly password KDF; verifier reads cost and salt | Differing costs affect timing; verify input byte behavior, version, and legacy handling |
| **scrypt** | Memory-hard password KDF with N/r/p | Memory/CPU and concurrency strongly affect it; metadata must be bounded before KDF |
| **PBKDF2** | Derives via PRF/HMAC with iterations and salt | Differing iteration counts cause timing gaps; when comparing digests manually, use an appropriate primitive |

Argon2id was designed with resistance to various side-channel attacks in mind, yet **that does not mean every Argon2id library binding, parser, and auth flow is constant-time in every environment**. Timing side-channel evaluation must examine the algorithm, implementation, and runtime system.

### 6.2. Same function, different parameters, different latency

Hypothetical store holding concurrent cohorts:

| Account cohort | Stored hash | Illustrative parameters | Expected impact |
|---|---|---|---|
| A | Legacy bcrypt | Lower cost | Verify may be faster |
| B | Current bcrypt | Higher cost | Verify may be slower |
| C | Argon2id | Upgraded memory/time | Cost and RAM/CPU variance differ |
| D | PBKDF2 | Legacy iterations | Timing differs from new profile |

Cost numbers cannot be compared directly across algorithms. **Per-account latency differences** can become a signal of **record age, scheme, or migration state**, even when every digest is compared with a timing-safe primitive.

Nevertheless, never “balance timing” by **verifying an old hash with a new cost**. Each record must be verified with the **exact scheme, salt, and cost that created it**. Only after successful verification can a new hash be created with current parameters and a new salt.

### 6.3. Can we try to synchronize all costs?

Measures to narrow path discrepancies can be considered, though they carry trade-offs:

- Adding dummy work or fixed delays can raise load, be abused by bots, and still leave residual differences.
- Standardizing all new hashes on one scheme/cost is a sound long-term operational direction, **without immediately erasing legacy records**.
- Upgrading hashes upon successful login reduces profile dispersion over time, though rehashing itself adds load and can introduce response differences.
- If policy demands hiding an account state, design the **entire flow** and assess real risk rather than swapping a single comparison.

Never unconditionally run multiple different KDFs on every request just to force latencies “to match”; that widens the DoS surface without creating a constant-time guarantee.

## 7. Limit #4: metadata, errors, and non-compare branches

### 7.1. Parsing hashes and cost fields

A self-describing Argon2id hash can look like:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

This is a **syntax template**, not a valid hash because `<...>` are placeholders. Stored records typically contain algorithm, version, work factor, salt, and digest. When the verifier parses metadata, missing/malformed fields or extreme parameters can trigger an error branch distinct from normal verification.

**Do not skip validation to equalize timing.** Checking schemas and resource bounds *before* running the KDF is essential to prevent DoS.

A system may return the same failure message to clients while still distinguishing internally:

- Password mismatch against a valid hash.
- Corrupted hash, wrong version, unsupported cost.
- Worker pool exhausted, out of RAM, timeout, or KDF failure.
- Account locked or failing another policy.

These differences should be recorded via safe telemetry, never putting passwords, intact hashes, or tokens into logs.

### 7.2. A “correct password” does not equal session issuance

After verification come steps like account eligibility, MFA, high-risk login checks, new device checks, required password change, consent, or session issuance. Certain branches may only run for valid accounts; in such cases, simulating every step for wrong-password requests is not always reasonable.

Protect sensitive information in context. For example, public login screens should avoid telling unauthorized callers “account X has MFA” or “X is locked” if that info should stay private. Still, never drop MFA to make execution paths more uniform.

### 7.3. Timing leaks in tokens and MACs differ from password hashes

When verifying a **secret HMAC or token**, an early-exit comparison against the expected MAC can directly create a byte-by-byte verification oracle under certain access models. Using timing-safe primitives is therefore critical.

With **slow-KDF password hashes**, digest comparison may be a tiny fraction of total time. That **does not permit using early-exit comparison**—sound design requires safe components—but helps explain why risks differ across password verify APIs, HMAC APIs, and reset-token endpoints.

Do not use a password-hash digest comparison function in place of **MAC signature validation, key management, expiration checks, or replay protection** in token systems.

## 8. Limit #5: DB, caching, OS, and network infrastructure

Even when code has no explicit secret-dependent branches, end-to-end timing measurements can still be affected by:

| Source of difference | Example | Lesson |
|---|---|---|
| **DB lookup** | User exists, different indexes, cold data not cached | Test account hit/miss paths under varied conditions |
| **Caching** | Credential or policy already cached vs. fetched from DB | A system can leak cache signals even with safe comparison |
| **CPU scheduler** | Process preempted while running KDF | Non-uniform latency is normal; use statistics |
| **Memory contention** | Multiple Argon2id/scrypt jobs allocating RAM simultaneously | KDF timing depends on load, worker count, and memory limits |
| **GC and allocation** | Runtime pauses or differing object allocations | Heap metrics do not capture native libraries |
| **Network/proxy** | RTT, TLS, retries, load balancer, cold starts | Remote measurements are noisier, yet noise does not ensure safety |
| **Logging/telemetry** | One branch emits events or extra queries | Inspect telemetry write/flush paths too |
| **Error handling** | Exceptions, stack traces, differing HTTP status/size | Can create non-timing side channels |

**Distinguish three statements:**

- “Timing fluctuates” **does not prove** an exploitable side channel.
- “Timing between two groups differs steadily in testing” is a **signal requiring investigation**, though not yet proof that secrets can be inferred under real adversary conditions.
- “The network has lots of noise” **does not prove** remote timing attacks are impossible; an adversary may gather many samples or sit closer on the network.

Assessment conclusions must tie to the threat model, observation vantage point, access rights, and sampling capacity of the adversary.

## 9. Python example: proper recomputation and scoped digest compare

To illustrate the mechanics without building a production password-hashing system from scratch, the example below uses standard-library **PBKDF2-HMAC-SHA-256**. It demonstrates only functions to create and verify one record under a fixed profile.

When creating a hash, a unique salt is generated. When verifying, the program **reuses the stored salt and iterations**, recomputes the digest, and compares via `hmac.compare_digest`. Bounding schema, length, and cost prevents untrusted parameters from consuming unbounded CPU.

```python
import base64
import binascii
import hashlib
import hmac
import secrets

# API illustration configuration, NOT a production benchmark/policy.
ITERATIONS = 240_000
SALT_SIZE = 16
DIGEST_SIZE = 32
MAX_PASSWORD_BYTES = 2048

def password_bytes(value: str) -> bytes:
    raw = value.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password input too long")
    return raw

def b64encode(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")

def b64decode_fixed(value: str, expected_size: int) -> bytes:
    if not isinstance(value, str) or len(value) > 128:
        raise ValueError("Invalid encoding")
    raw = base64.b64decode(value, validate=True)
    if len(raw) != expected_size:
        raise ValueError("Invalid data length")
    return raw

def create_hash(password: str) -> dict:
    salt = secrets.token_bytes(SALT_SIZE)  # NEW salt at creation time.
    digest = hashlib.pbkdf2_hmac(
        "sha256", password_bytes(password), salt,
        ITERATIONS, dklen=DIGEST_SIZE,
    )
    return {
        "scheme": "pbkdf2-hmac-sha256",
        "version": 1,
        "iterations": ITERATIONS,
        "salt": b64encode(salt),
        "digest": b64encode(digest),
    }

def verify_hash(candidate: str, record: dict) -> bool:
    try:
        if not isinstance(record, dict):
            return False
        if record.get("scheme") != "pbkdf2-hmac-sha256":
            return False
        if type(record.get("version")) is not int or record["version"] != 1:
            return False
        if type(record.get("iterations")) is not int:
            return False
        # In production: use a controlled profile allowlist for legacy.
        if record["iterations"] != ITERATIONS:
            return False

        salt_saved = b64decode_fixed(record["salt"], SALT_SIZE)
        digest_saved = b64decode_fixed(record["digest"], DIGEST_SIZE)
        candidate_digest = hashlib.pbkdf2_hmac(
            "sha256", password_bytes(candidate), salt_saved,
            record["iterations"], dklen=DIGEST_SIZE,
        )
        return hmac.compare_digest(candidate_digest, digest_saved)
    except (ValueError, TypeError, KeyError, binascii.Error):
        return False

record = create_hash("vi-du-mat-khau-khong-su-dung-that")
assert verify_hash("vi-du-mat-khau-khong-su-dung-that", record)
assert not verify_hash("mat-khau-sai", record)
```

### 9.1. What leaks did the code reduce?

- Compares the **32-byte digest** with a dedicated primitive instead of an early-exit loop.
- Normalizes both digests to bytes and verifies size.
- Does not pull arbitrary iteration counts from a record and immediately invoke the KDF.
- Salt is generated only on hash creation; verification uses the **stored salt**.

### 9.2. What does the code NOT guarantee?

- Does not hide **schema-parsing** duration on malformed records.
- Does not hide differences between **existing and non-existent users**, as there is no DB lookup or dummy verifier.
- Does not enforce concurrency caps, rate limiting, timeouts, MFA, or session issuance.
- Does not guarantee PBKDF2 at the illustrative iteration count meets organizational standards.
- Does not prove the entire Python function compiles/executes constant-time in every environment.
- Does not classify technical errors for real telemetry; simply returns `False` to illustrate fail-closed behavior.

For real products, **prefer a password-hashing framework with vetted storage/verify mechanisms**. When using Argon2id/bcrypt/scrypt/PBKDF2, avoid writing custom parsers, HMAC compares, or new record formats if a library already provides suitable capabilities.

## 10. Argon2id example: using the library's verifier

Argon2id can be stored as a self-describing PHC string. The `argon2-cffi` library provides a verifier that reads salt/parameters from the stored hash. Example:

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

hasher = PasswordHasher()

stored_hash = hasher.hash("mat-khau-gia-lap")

try:
    matches = hasher.verify(stored_hash, "mat-khau-gia-lap")
except VerifyMismatchError:
    matches = False
except (InvalidHashError, VerificationError):
    # Data/KDF error: log internally, never issue a session.
    matches = False

assert matches
```

`verify` avoids manually calling `hash(password)` with a new salt and comparing strings, or assembling salt/digest yourself. **Still, do not treat the verify API as a guarantee for the entire login flow:** checking tampered metadata, bounding concurrent KDF runs, account lookups, rate limiting, and MFA remain application-design responsibilities.

In particular, self-describing hash strings can hold high costs; a corrupted or tampered record must never make the server allocate unbounded RAM. Define allowed profiles/bounds and legacy handling at the credential-management layer.

## 11. Should you add sleep or random delay to “fight timing”?

A common band-aid is:

```text
# Unbacked idea — NOT a replacement for timing controls
if login_failed:
    sleep(random_delay())
return generic_failure()
```

Adding random delay can make single-request measurements noisier, **but does not prove systematic discrepancies are gone**. If group A is consistently faster than group B before jitter, an adversary with many samples can still separate the timing distributions. Jitter also increases wait times, ties up connections/workers, and introduces other side effects.

**Fixed delay up to a deadline** also has limits:

- When backend load exceeds the deadline, timings still diverge.
- Branches with different real work still consume different CPU/RAM and can create side channels elsewhere.
- Fixed waiting does not fix **differing HTTP statuses, bodies, headers, or cookies**.
- Bots can exploit prolonged work to increase resource pressure.

If delay is used as an auxiliary control for UX or signal damping, assess DoS impact, run statistical tests, and **never advertise it as proof of constant-time**. The fundamental controls remain sound auth architecture and proper primitives.

## 12. How to test and interpret timing leakage

Timing testing is **statistical and root-cause analysis**, not a simple claim from a few measurements.

### 12.1. Formulate hypotheses about secrets and adversaries

Examples to test:

- Can an unauthenticated adversary tell **whether an identifier exists** from response time?
- Can **legacy hashes and new hashes** be distinguished externally, and is that information sensitive under the threat model?
- Does a hash-parse error path produce overly distinct responses on malformed data?
- Does any custom function use early-exit comparison on **secret MACs/tokens**?

Specify whether the **adversary measures from the Internet, internal network, or same host**, how many requests they can send, how rate limits apply, and whether they know labels of test accounts.

### 12.2. Controlled test environment

Use **synthetic accounts and passwords** in an authorized environment. Evaluate:

1. Existing account with wrong password.
2. Non-existent account.
3. Accounts with legacy hashes and current hashes.
4. Valid hashes and malformed records (in test environment).
5. Locked states, reset required, pending MFA.
6. Idle load, normal load, and high load.
7. Hot/cold caches, multiple instances, and DB latency scenarios.

Inspect internal durations of **KDF, DB lookup, queue wait, policy checks** to pinpoint causes, while measuring client-side to assess remotely observable signals.

### 12.3. Do not rely on a single average

Collect enough samples under comparable conditions, interleaving groups to limit warm-up bias, and compare timing **distributions** (median, tails, dispersion, confidence intervals, or suitable statistical tests). Differences across 1–2 samples say nothing. Conversely, responses with identical bodies can still exhibit differing timing.

**There is no fixed threshold** like “under 5 ms difference is safe”. Thresholds depend on noise levels, sample counts an adversary can collect, vantage point, and sensitivity of the leaked information.

### 12.4. Distinguish local and system-level verification

- **Constant-time primitives:** can be evaluated via documentation, audited source code, implementation-level analysis, and appropriate specialized tools.
- **HTTP flows:** require external measurement and internal tracing; observing a difference does not automatically mean an exploitable side channel.
- **No difference detected in tests:** means only that **the test did not detect** a signal under its stated conditions; it does not prove the system has zero timing side channels across all environments.

Especially in Python/JavaScript, never use a language-level loop to claim constant-time. Interpreters/JITs, runtimes, and compilers can alter behavior; prefer primitives from trusted cryptographic libraries.

## 13. Operating safely while reducing timing leakage

Trying to synchronize every branch by running a password KDF even on invalid requests can let bots exhaust server resources. Designs must balance **both sides of the risk**: timing-based info leakage and denial of service from expensive computation.

```mermaid
flowchart TD
    A["Receive request"]
    B["Early input bounds and anti-abuse"]
    C{"Eligible to process?"}
    D["Safe reject/challenge"]
    E["Acquire KDF pool permit"]
    F{"Slot available?"}
    G["Controlled backpressure"]
    H["Read record or dummy"]
    I["Verify per approved scheme/cost"]
    J["Classify mismatch / internal technical error"]
    K["MFA/risk/account policy as appropriate"]
    L["Secret-free response"]
    A --> B --> C
    C -- "No" --> D
    C -- "Yes" --> E --> F
    F -- "No" --> G
    F -- "Yes" --> H --> I --> J --> K --> L
```

In practice, certain schema checks or account lookups may run before acquiring a slot; the diagram depicts **architectural components**, not a rigid sequence for every system.

### 13.1. Bounding concurrent KDF work

- For **Argon2id/scrypt**, multiply per-op RAM budget by true concurrency; include overhead.
- For **bcrypt/PBKDF2**, CPU/latency and throughput under load are typically the main bounds.
- KDF pools need **concurrency caps, bounded queues, and timeouts/backpressure**.
- If an HTTP request cancels while native KDF work is still running, the permit **must not be released early**.
- Dummy hashes, registrations, password changes, and rehashes also consume budget.

Never lower password KDF cost or drop to plain SHA-256 just to make “timing equalization” cheaper. When changing cost, benchmark both security and capacity.

### 13.2. Protecting recovery and MFA paths

- Do not expose “account does not exist” via **forgot-password** flows or MFA code dispatch.
- Avoid overly specific messages on public screens, while keeping UX clear in authenticated contexts.
- Reset tokens must have strong entropy, expiration, scoped usage, and safe verification. Constant-time compare **does not replace** token lifecycle management.
- MFA/passkeys reduce risk when passwords are guessed or leaked; constant-time cannot block someone who already knows the right password without an extra authentication factor.

## 14. Practical scenario: same message, different timing

An application uses Argon2id for new accounts and bcrypt for legacy accounts. On wrong passwords, the API always returns:

```json
{"error":"Invalid login credentials"}
```

The engineering team believes the API is safe from timing attacks because the password-hash branch uses a timing-safe digest comparison.

A test team (with synthetic accounts in an authorized environment) observes:

| Branch | Work performed | Risks to review |
|---|---|---|
| Identifier not in DB | DB lookup then return error | Can expose account existence |
| Identifier has legacy bcrypt | DB lookup, bcrypt verify | Latency may differ from Argon2id |
| Identifier has Argon2id | DB lookup, memory-hard verify | Latency depends on m/t/p and RAM load |
| Identifier has corrupted hash | Parse fails then return error | May have short error path and ops fault |
| Identifier right password, needs MFA | Runs extra policy and challenge | Avoid exposing state prematurely |

**Assessment:** Safe digest comparison in one spot **cannot resolve** these path differences. Still, one cannot conclude passwords can be inferred from a synthetic timing table alone. Establish a threat model, assess whether account existence is a secret to hide, gather samples, and test external distinguishability.

**Logical remediation sequence:**

1. Keep proper verifiers for each original scheme and cost; never swap to another cost during verify.
2. Unify public failure responses; audit HTTP status/headers/body and login branches.
3. Evaluate using a dummy hash on the missing-account path with a bounded KDF pool.
4. Isolate legacy profiles; rehash from verified valid passwords with a **new salt** to gradually reduce cost dispersion.
5. For corrupted hashes, fail closed, emit internal telemetry, and provide safe recovery where needed; never skip validation.
6. Measure end-to-end across load levels; never use a single laptop benchmark to promise timing-safety.
7. Maintain rate limiting, MFA/passkeys, CPU/RAM bounds, and login monitoring.

**What not to do:** add a `sleep(random())` and conclude the API is constant-time, or force every request to unconditionally run multiple KDFs and invite DoS.

## 15. Common misconceptions

| Misconception | Reality |
|---|---|
| “Using `compare_digest` makes the whole login constant-time” | Only the compare operation limits content leaks within API scope |
| “Using one error message prevents user enumeration” | Timing, HTTP status, headers, and side branches can still differ |
| “Same-type digests of differing lengths are completely constant-time” | Type/length checks can be observable; require validation and threat modeling |
| “Network jitter renders all remote timing attacks useless” | Noise makes measurement harder, not proven safe |
| “Just sleep a few milliseconds to hide timing” | Delays do not remove systematic differences and can raise load |
| “Strong password hashes need no timing-safe compare” | KDF and comparison primitives protect different stages |
| “Timing-safe compare can replace Argon2id/scrypt/bcrypt/PBKDF2” | A digest comparison does not increase offline guessing cost |
| “Dummy hash always gives every account identical timing” | DB, legacy costs, MFA, caches, and resources still differ |
| “Constant-time also hides the cost stored inside a hash” | Metadata/cost can affect execution time and reveal account state |
| “Running every KDF on every request is the safest option” | Easy DoS vector; does not necessarily erase remaining differences |
| “Tests finding no difference mean no side channel exists” | Means only not detected under test conditions |
| “bcrypt/Argon2id `verify` makes the entire HTTP endpoint safe” | Libraries do not control DB, MFA, sessions, proxies, or app responses |

## 16. Checklist and self-check questions

**Checklist:**

- [ ] Clearly defined **secrets to hide** and what an adversary can measure on the login endpoint.
- [ ] Never hand-wrote digest/MAC comparisons with early-exit loops; used standard primitives or verify APIs.
- [ ] For self-managed digests, validated type and fixed length before appropriate comparison.
- [ ] Did not confuse using `compare_digest` with claiming **end-to-end constant-time login**.
- [ ] Audited existing vs. non-existent account branches, DB lookups, and user enumeration.
- [ ] If using a dummy hash, measured cost and capped concurrency; never generated a new dummy hash per login.
- [ ] Hashes verified with **stored salt, algorithm, and cost**, validating metadata and legacy policy.
- [ ] Audited Unicode, encoding, bcrypt's 72-byte limit, and scheme transitions.
- [ ] Never turned corrupted-hash errors, extreme costs, OOM, or timeouts into login success.
- [ ] Deployed multi-dimensional rate limiting, KDF worker pools, bounded queues, and backpressure.
- [ ] Enforced MFA/passkeys, protected recovery/session flows, and controlled public error responses.
- [ ] Tested timing on synthetic data at both function and HTTP layers with sufficient samples and a threat model.
- [ ] Monitored timing disparities, resources, and errors via safe statistics; never logged passwords or full hashes.
- [ ] Established a path to rehash legacy schemes/costs with new salts upon valid verification.

**Self-check questions:**

1. What class of leaks does constant-time comparison aim to prevent when comparing secret data?
2. Why does `hmac.compare_digest` not guarantee an authentication API runs in constant time end to end?
3. If an endpoint returns the same wrong-password message yet skips the KDF for missing accounts, what can leak?
4. Why can a single dummy hash not mask all differences between legacy bcrypt and memory-hard Argon2id?
5. How does Node.js `timingSafeEqual` behave when buffers have differing lengths, and what must the application do?
6. Why should you not write custom Python/JavaScript loops and declare them constant-time?
7. Why is adding random delay not proof that a timing side channel has been eliminated?
8. If a DB hash declares an abnormally large cost, why must it be validated before the KDF even though that makes the error branch faster?
9. What is the difference between reusing the **old salt on verify** and generating a **new salt on rehash**?
10. What data and assumptions are needed to evaluate a timing discrepancy over the Internet?
11. Why does constant-time compare not improve security against offline password cracking when using plain SHA-256?
12. Why must password resets, MFA, sessions, and anti-DoS still be protected even when using a standard verifier?

**Takeaway:** *Constant-time* is not a property that automatically propagates from one function to an entire system. Timing-safe digest comparison plays a vital role, especially when checking secret data, yet **it does not mask lookup, parsing, KDF cost, MFA, DB, cache, or network branches**. Use dedicated password-hashing libraries with proper salts/costs, choose the right verifier, analyze timing against a threat model, and test across layers; simultaneously bound resources, curb account enumeration, protect sessions, and plan safe hash upgrades.
