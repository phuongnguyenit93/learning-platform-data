# Benchmarking PBKDF2

When an application stores passwords using **PBKDF2-HMAC-SHA-256**, the question "how many iterations should we use?" cannot be answered accurately by copying a number from an online example. Too few iterations allow anyone with a copy of the password verifiers to test far more password candidates; too many iterations slow down logins and burn CPU, which can be abused to cause overload. **Benchmarking PBKDF2** is a controlled measurement process to understand the real-world cost of configurations and select them alongside security guidance and operational constraints.

This lesson belongs to the **PBKDF2** chapter of module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. The module focuses on storing and verifying passwords against offline guessing threats, distinguishing password hashing from two-way encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, and practicing salting, cost tuning, hash upgrades, and login-path protection. The focus here is **designing reliable PBKDF2 benchmarks, interpreting metrics, evaluating concurrent load, and migrating configurations without breaking old hashes**.

## 1. What Does PBKDF2 Do and What Does a Benchmark Measure?

**PBKDF2** (*Password-Based Key Derivation Function 2*) takes a password, salt, iteration count, pseudorandom function (*PRF*), and output length to produce a deterministic byte sequence. A common configuration uses **HMAC-SHA-256** as the PRF.

```text
DK = PBKDF2(
    PRF = HMAC-SHA-256,
    password_bytes,
    salt_bytes,
    iterations,
    dk_len
)
```

If all inputs and parameters match, the output matches. This lets the server verify a submitted password by re-deriving the result and comparing it with the stored value, instead of storing plaintext passwords.

A valid benchmark must specify **which step is being measured**:

| Measurement | What is measured? | Question answered by the result |
| --- | --- | --- |
| **Single — derive** | Time for one PBKDF2 computation with fixed config | Processing time on the tested machine/library |
| **Single — verify** | Time to re-derive and compare results | Cost closer to the actual login path |
| **Concurrent load** | Latency and request throughput during many simultaneous verifications | Does the server have enough CPU, workers, and response headroom? |
| **End-to-end login** | Total API time, including DB, app logic, KDF, and other steps | Will real users hit latency exceeding the SLO? |
| **Offline risk evaluation** | Guessing cost on hardware an attacker could use | How much does the parameter slow guessing in the threat model? |

**Benchmarks on a server CPU do not automatically measure an attacker's cracking speed on GPUs/ASICs.** Server latency results primarily describe your own system's load capacity. Evaluating offline guessing risk requires combining knowledge of the algorithm, specialized hardware, password distributions, and current recommendations.

## 2. Parameters That Must Be Recorded During Benchmarking

PBKDF2 involves more than just the iteration count:

| Parameter | Illustrative example | Effect |
| --- | --- | --- |
| **PRF** | HMAC-SHA-256 | Determines how each round is computed and single-block output length |
| **iterations** | 100,000, 200,000, 400,000 | Increases PRF work; typically near-linear when other conditions hold |
| **salt** | 16 random bytes | Separates records; keep constant **within a single benchmark comparison** |
| **password bytes** | A predefined sample UTF-8 string | Input to the derivation; encoding must be documented |
| **dkLen** | 32 bytes | Number of derived key bytes; can affect block count |
| **library/version** | Python and OpenSSL in the runtime environment | Governs execution path and performance |
| **hardware/resources** | CPU model, vCPU count, container limits, background load | Governs latency and throughput |

### How Does Runtime Change as Iterations Increase?

With the same PRF, output length within the same block count, same password/salt, and similar hardware, core computational cost is **roughly proportional to `iterations`**:

```text
work(C) ≈ C × work_one_PRF_step

work(C2) / work(C1) ≈ C2 / C1
```

| LAB config (not a production recommendation) | Relative work vs. 100,000 rounds |
| ---: | ---: |
| 100,000 iterations | roughly `1x` |
| 200,000 iterations | roughly `2x` |
| 400,000 iterations | roughly `4x` |
| 800,000 iterations | roughly `8x` |

This is a **work model**, not a guaranteed millisecond runtime. Libraries, hardware, CPU contention, and overhead can shift measured ratios slightly. The iteration counts in the table are strictly for comparison; production choices must consult current guidance and applicable compliance mandates.

### `dkLen` Can Also Alter Cost

PBKDF2 derives output block by block. Using HMAC-SHA-256, one output block is **32 bytes**. With `dkLen=32`, only one block is needed; `dkLen=64` requires two blocks and roughly twice the core work for the same iteration count.

```text
hLen = 32 bytes when PRF is HMAC-SHA-256
output blocks = ceil(dkLen / hLen)

dkLen = 16 or 32 bytes  ->  1 block
dkLen = 33 or 64 bytes  ->  2 blocks
```

Therefore, **do not compare "100,000 rounds, 64 bytes" against "200,000 rounds, 32 bytes" and attribute the entire difference to iterations**. To study the impact of iterations, hold `dkLen` and PRF constant. Output length should match what the verifier or downstream key consumer needs, not simply because more bytes look "stronger."

## 3. Preparing a Fair Benchmark

Before running, lock down the measurement scope and record the environment:

1. **Choose the PRF and execution path:** e.g., `hashlib.pbkdf2_hmac("sha256", ...)` in Python backed by OpenSSL. Never mix libraries or PRFs on the same iteration-comparison chart.
2. **Use a test password and a single generated salt for the run:** never use real user passwords. Fixing the salt is *only for a fair comparison* of iterations within one benchmark; production applications must still generate a unique random salt per new verifier.
3. **Hold `dkLen` constant:** e.g., 32 bytes across all configurations.
4. **Warm up:** run a few computations before starting the timer to reduce library and system initialization artifacts.
5. **Repeat measurements:** measure multiple samples using a high-resolution monotonic clock like `time.perf_counter_ns()`, reporting median and latency distribution. Never rely on a single measurement.
6. **Record machine conditions:** CPU model, actual allocated vCPUs, RAM, OS, Python/OpenSSL versions, container limits, background load, and active processes.
7. **Separate single-run and concurrent tests:** single-request latency does not reveal throughput when many users log in simultaneously.

**Never benchmark by firing thousands of logins at production or real accounts.** Test environments must be authorized, resource-bounded, and free of user secrets.

## 4. Python Practice: Benchmarking PBKDF2-HMAC-SHA-256 Iterations

The snippet below uses Python's standard library, holding all parameters constant except `iterations`. Values in `TEST_ITERATIONS` are **lab configurations**, not advice for direct production use.

```python
import hashlib
import math
import secrets
from statistics import median
from time import perf_counter_ns

# Test data; NEVER pull user passwords from DB/logs.
PASSWORD_BYTES = b"lab-only-sample-password"
SALT = secrets.token_bytes(16)
PRF = "sha256"
DK_LEN = 32
TEST_ITERATIONS = (100_000, 200_000, 400_000)
SAMPLES = 11


def derive(iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac(
        PRF,
        PASSWORD_BYTES,
        SALT,
        iterations,
        dklen=DK_LEN,
    )


def nearest_rank_p95(values_ms: list[float]) -> float:
    ordered = sorted(values_ms)
    rank = math.ceil(0.95 * len(ordered))
    return ordered[rank - 1]


for iterations in TEST_ITERATIONS:
    # Warm-up excluded from timing.
    for _ in range(2):
        derive(iterations)

    samples_ms = []
    for _ in range(SAMPLES):
        start = perf_counter_ns()
        dk = derive(iterations)
        elapsed_ms = (perf_counter_ns() - start) / 1_000_000
        assert len(dk) == DK_LEN
        samples_ms.append(elapsed_ms)

    middle = median(samples_ms)
    print(
        "iterations=", iterations,
        "median_ms=", round(middle, 2),
        "p95_demo_ms=", round(nearest_rank_p95(samples_ms), 2),
        "max_ms=", round(max(samples_ms), 2),
    )

# Do not print PASSWORD_BYTES, SALT, or derived key bytes.
```

In each run, the script:

- Generates one 16-byte salt via `secrets.token_bytes` and reuses it **only inside the benchmark**.
- Fixes `PASSWORD_BYTES`, HMAC-SHA-256, and `DK_LEN=32`.
- Performs two warm-up passes, then times 11 separate passes per configuration.
- Prints median, illustrative p95, and max time; never prints passwords or derived key bytes.

**11 samples are far too few to publish an official service p95.** Under nearest-rank, the p95 of 11 samples equals the maximum value. Reliable p95/p99 SLO evaluation requires large sample sizes, varied load conditions, and end-to-end observation. This sample merely demonstrates a repeatable experiment structure, not a complete performance test suite.

### Interpreting Results

Suppose **purely for illustration** that one 100,000-round derivation takes 40 ms on machine A; under identical environment and `dkLen`, a rough preliminary expectation would be around 80 ms for 200,000 rounds and 160 ms for 400,000 rounds. That is an **arithmetic example**, not a built-in Python/PBKDF2 measurement, and should not serve as a production benchmark.

If measurements do not scale nearly linearly, check for background load noise, CPU throttling, differing libraries, initialization captured inside the timed window, or changes in `dkLen`/PRF. Tiny differences over short runs can also just be noise.

## 5. Benchmarking Valid and Invalid Password Verifications

In an authentication app, the meaningful operation is not just key creation, but **reading a stored verifier, computing PBKDF2 with legacy parameters, and comparing results**.

A PBKDF2 verifier must carry:

| Field | Example | Meaning |
| --- | --- | --- |
| `algorithm` | `pbkdf2` | Identifies the derivation algorithm |
| `prf` | `hmac-sha256` | Identifies the PRF |
| `iterations` | Integer selected by policy | Cost used at creation time |
| `salt` | 16 random bytes, encoded for storage | Must be read back identically during verification |
| `hash` | Result bytes, encoded for storage | Comparison data without the original password |
| `format_version` | e.g., 1 | Supports safe parsing and migration |

Python snippet illustrating low-level verification:

```python
import hashlib
import hmac


def verify_pbkdf2(
    password_bytes: bytes,
    salt: bytes,
    expected: bytes,
    iterations: int,
) -> bool:
    # Caller must validate source, format, and parameter bounds beforehand.
    if not (100_000 <= iterations <= 10_000_000):
        raise ValueError("Unsupported PBKDF2 iteration count")
    if len(salt) != 16 or len(expected) != 32:
        raise ValueError("Invalid verifier fields")

    actual = hashlib.pbkdf2_hmac(
        "sha256", password_bytes, salt, iterations, dklen=32
    )
    return hmac.compare_digest(actual, expected)
```

Thresholds `100_000` and `10_000_000` here only demonstrate **bounding inputs to avoid unbounded resource consumption**, not a production security policy. Properly verifying older records requires a list of legacy configs actually supported; never impose a bound that locks valid legacy accounts out of login. In real applications, prefer high-level password-hashing libraries that manage verifiers and rehash detection rather than hand-building the whole storage layer.

Every valid or invalid verification normally runs the same PBKDF2 operation, so derivation times are close when format, parameters, and input passwords are similar. Still, the **overall API** can leak account status through divergent code paths, messages, or timing for nonexistent accounts. Test the login path end-to-end and return appropriate generic errors.

```mermaid
flowchart TD
    A[Login: entered password] --> B[Fetch verifier for account]
    B --> C[Validate format, PRF, iterations, salt]
    C --> D[PBKDF2 with stored parameters]
    D --> E[Safe comparison of results]
    E --> F{Match?}
    F -->|No| G[Reject with generic error]
    F -->|Yes| H[Check rehash and continue auth]
```

### Why Must Stored Parameters Be Used?

If account A stores a `200,000`-round verifier while current policy is `400,000` rounds, checking A's password **must use 200,000 rounds first**. Changing the round count in metadata without knowing the original password produces a mismatched hash and fails verification. Only after the password verifies can the app rehash with the new round count and a fresh salt.

## 6. Benchmarking Concurrent Load and Login Throughput

Latency of a **single derivation** is insufficient to finalize deployment settings. PBKDF2 primarily consumes compute resources; under many concurrent logins, KDF tasks contend for CPU, lengthening queues and driving up p95/p99.

Consider a **hypothetical** example, not real measurements:

```text
Single verification latency with no CPU contention: 250 ms
Assumed number of verifications that can run independently: 8

Ideal ceiling if each worker handles 4 ops/s:
8 × (1 / 0.25 s) = 32 ops/s
```

32 ops/second is merely an **arithmetic ceiling assuming eight uncontended workers**. If the server only has two CPU cores, eight workers cannot execute like eight independent processors; real throughput and latency can be substantially worse. Conversely, scaling across independent machines or using different setups changes results.

Metrics to collect across load levels:

| Metric | Purpose |
| --- | --- |
| `p50`, `p95`, `p99` of **KDF verify** | Password-processing latency distribution |
| `p50`, `p95`, `p99` of **login API** | User experience and end-to-end SLO |
| Login attempts/s and successful logins/s | Throughput and traffic behavior |
| CPU utilization, CPU throttling, run queue | Identifying compute bottlenecks |
| Queue depth, KDF worker count, wait time | Controlling concurrency and backpressure |
| Timeouts, 429/503 errors, failure rate | Behavior at capacity limits |
| RAM usage, GC, DB operations | Checking non-PBKDF2 factors and app health |

Never record passwords, verifiers, or key bytes in metrics/traces. For load testing, use synthetic data and authorized infrastructure; simulate both high normal traffic and anomalous bursts of failed logins.

### What Does Rate Limiting Help With—and What Doesn't It?

Rate limiting, bounded queues, backpressure, anomaly monitoring, and MFA protect the **online login path**. They also prevent online requests from forcing the server into unbounded CPU-heavy KDF work.

However, if hashes/salts are copied, an attacker can run PBKDF2 **offline** on their own machines. API rate limits cannot slow that down. That is why applications need **both an appropriate cost and online controls**, without treating either as a replacement for the other.

## 7. PBKDF2 Against GPUs: Never Use CPU Benchmarks to Predict Crack Times

PBKDF2-HMAC performs many PRF calls. When a verifier copy leaks, checks across **different candidate passwords run independently**, making them well-suited to parallel execution across many CPU cores or parallel compute devices. PBKDF2 lacks a large, flexible memory parameter like Argon2id or scrypt.

| Approach | Primary defense when verifier leaks | Analytical limitation |
| --- | --- | --- |
| **PBKDF2** | Many PRF rounds raise compute cost per candidate | Parallel hardware can achieve throughput far beyond server CPUs |
| **bcrypt** | Exponential power-of-two cost raises work per candidate | Cost is not in iteration units; note common 72-byte input limit |
| **scrypt** | Uses memory and compute per `N,r,p` | Must evaluate memory peak, bandwidth, config, and hardware |
| **Argon2id** | Tunes memory, time, and parallelism | Usually preferred for new designs when infra and libraries allow |
| **SHA-256(password)** | No password-oriented work factor | Unsuitable for password storage even though SHA-256 is secure elsewhere |

You cannot conclude "600,000-round PBKDF2-HMAC-SHA-256 equals Argon2id `m=...`" from two numbers. Guessing resistance also depends on hardware, per-guess cost, memory, password strength, account count, and candidate-ordering strategy.

**Weak passwords can still be guessed early despite high cost.** Password managers, per-service unique passwords, checks against common/leaked passwords, and MFA remain vital. Salts must be uniquely random per verifier; they are not secret and add no entropy to the underlying password.

```mermaid
flowchart LR
    A[User-chosen password] --> B[Predictability / entropy]
    C[PBKDF2: PRF and iterations] --> D[Cost per offline attempt]
    B --> E[Guessing risk]
    D --> E
    F[Rate limiting and MFA] --> G[Reduces online login abuse risk]
```

## 8. Choosing Iterations: Combining Guidance, Benchmarks, and SLOs

A verifiable process:

1. **Identify standards constraints and threat model.** Check current security guidance (such as OWASP, NIST), organizational mandates, and the risk of DB/backup verifier exposure. Never assume an older doc or blog post reflects today's recommended floor.
2. **Select the PRF and justified candidate configs.** For example, PBKDF2-HMAC-SHA-256 if suited to the system. Do not guess iteration counts intuitively, and do not treat lab examples as baseline requirements.
3. **Measure each config on production-equivalent hardware.** Hold `PRF`, `dkLen`, sample password, and salt constant to isolate iteration impact; measure both hashing and verification.
4. **Measure concurrency and end-to-end.** Track CPU, workers, queues, p95/p99, timeouts, authentication failures under heavy load, and DoS risk via login/reset.
5. **Pick a config balancing security and resource budgets.** A login SLO must leave room for DB, network, sessions, MFA, and other steps—not just PBKDF2.
6. **Store metadata and prepare upgrades.** Keep verifying legacy hashes, create new hashes from verified passwords, and track conversion progress.
7. **Re-evaluate periodically upon major changes.** Hardware, traffic, guidance, and algorithms evolve; iteration count is not a set-and-forget parameter.

```mermaid
flowchart TD
    A[Threat model and current guidance] --> B[Select PRF, dkLen, and iteration set]
    B --> C[Benchmark single derive/verify]
    C --> D[Benchmark concurrent load and login API]
    D --> E{Meets security and SLO/resource goals?}
    E -->|No| F[Adjust cost or infrastructure capacity]
    F --> B
    E -->|Yes| G[Deploy, monitor, schedule review]
```

### Compliance Mandates Do Not Automatically Equal Secure Configs

PBKDF2 fits environments needing standardization or validated implementations. Yet picking HMAC-SHA-256 or a library supporting it **does not automatically prove FIPS compliance**. Where required, confirm the approved cryptographic module version, config, deployment environment, and applicable validation scope.

## 9. Storing Verifiers for Future Benchmarking and Upgrades

A PBKDF2 record can be stored with a structure like:

```json
{
  "format_version": 1,
  "algorithm": "pbkdf2",
  "prf": "hmac-sha256",
  "iterations": 400000,
  "dklen": 32,
  "salt": "<encoded-salt>",
  "hash": "<encoded-hash>"
}
```

This is a **data-model example**, not a valid verifier: `<...>` strings are placeholders. `iterations=400000` is illustrative, **not a production recommendation**. Real structures need consistent data-encoding rules, field/size bounds, and must reject arbitrary PRFs or iteration counts from untrusted sources.

When policy upgrades from C_old to C_new:

```text
saved = database.get_verifier(user_id)
params = validate_supported_verifier(saved)

# MUST verify with the stored PRF, salt, iterations, dkLen.
if not verify_password(password_input, params, saved.hash):
    return generic_login_failure()

if policy.needs_rehash(params):
    fresh = create_verifier(
        password_input, random_salt(), current_prf, current_iterations
    )
    database.update_if_unchanged(user_id, old=saved, new=fresh)

continue_mfa_and_establish_session()
```

This is **pseudocode**. Only after the password is verified can the verifier be recomputed with a fresh salt and new iterations; never edit just the `iterations` field in the database. Conditional updates prevent overwriting a concurrent password change from another session. When running multiple nodes, deploy **read/verify support for the new format across all nodes first**, then enable creating verifiers under the new config.

Raising iterations **cannot patch existing hashed values directly** without the actual password input. For accounts that rarely log in, maintain a controlled legacy-format policy or require a password reset via a valid recovery flow.

## 10. Common Mistakes When Benchmarking PBKDF2

| Mistake | Why is it wrong? | How to fix |
| --- | --- | --- |
| Running one timing test and taking the ms as truth | Results suffer from startup, CPU, OS, and background noise | Warm up, take many samples, report distribution |
| Changing iterations, PRF, and `dkLen` at once | Cannot isolate what drove the runtime change | Hold all parameters constant except the one under test |
| Assuming 400,000 iterations is "twice as strong" as 200,000 in every sense | PRF work roughly doubles, yet overall security or entropy does not double | Separate per-guess cost, password strength, and threat model |
| Using `time.time()` for short benchmarks | Wall-clock time can jump or drift | Use `perf_counter_ns()` or an equivalent monotonic clock |
| Measuring single-thread latency and extrapolating server throughput | Ignores CPU cores, contention, queues, and concurrency | Measure concurrent/end-to-end load on real infrastructure |
| Inferring from 200 ms CPU that attackers can only try five passwords/second | Attackers can use GPUs, multiple CPUs, and clusters | Treat CPU benchmarks as operational data, not attacker throughput |
| Benchmarking with real passwords and logging KDF outputs | Creates credential exposure risk | Use synthetic data; never log sensitive inputs/outputs |
| Accepting huge iterations from verifiers without checks | Can trigger CPU exhaustion if a tampered record is verified | Accept only evaluated configs/bounds with version control |
| Editing iterations on stored hashes to upgrade | Can no longer verify old passwords | Verify at old cost, then rehash upon success |
| Assuming salts increase PBKDF2 work by strengthening passwords | Salts block precomputation reuse, adding zero password entropy | Use unique salts, tune cost, and promote hard-to-guess passwords |
| Picking single-round SHA-256 over PBKDF2 because it benchmarks faster | Eliminates password-checking cost defense | Use a proper password hasher and size resources properly |
| Signing off SLOs using p95 from 5–11 samples | Sample size too small to represent real load | Collect sufficient samples under controlled load scenarios |

## 11. Applied Scenarios

**Scenario A — Comparing 200,000 and 400,000 iterations.** Both configs use HMAC-SHA-256, `dkLen=32`, identical password/salt, and identical environment. Expect core work of the second config to be roughly **2x**. Still measure latency; **do not conclude** guessing resistance doubles across every hardware model.

**Scenario B — Two teams get different measurements.** Team A uses HMAC-SHA-256, `dkLen=32`; Team B uses HMAC-SHA-512, `dkLen=64` on a different machine. Do not compare millisecond figures directly since multiple variables changed. Standardize PRF, output length, hardware, and benchmark methodology before drawing conclusions.

**Scenario C — Staging shows 150 ms, yet production login is slow.** PBKDF2 in staging ran on an idle CPU; production handles heavy traffic and experiences CPU throttling. Fix by measuring end-to-end p95/p99, CPU, workers, queues, and concurrent load rather than optimizing only median KDF runtime.

**Scenario D — Wanting to change iterations directly in the DB.** Doing so breaks verifier matching against original passwords. Verify using stored parameters, then rehash with a fresh salt and new cost once the password matches.

**Scenario E — Setting very low iterations because CAPTCHA exists.** CAPTCHA/rate limiting only partially mitigate online attacks; given a copied DB, attackers guess offline. Keep PBKDF2 or a dedicated password hasher with an appropriate cost.

**Scenario F — Migrating to Argon2id.** First deploy verification support for both old PBKDF2 and new Argon2id across all nodes. When a user logs in validly with PBKDF2, create an Argon2id verifier under the new policy; never equate Argon2id time/memory parameters directly with PBKDF2 iterations.

## 12. Pre-Signoff Benchmark Checklist

| Question | Required evidence |
| --- | --- |
| Is the PRF fixed and explicitly recorded? | Exact HMAC name and library version |
| Is `dkLen` identical across compared configs? | Yes; block counts understood if output length changes |
| Are salt and sample password held steady when comparing iterations? | Yes, in lab only; production still generates a fresh salt per verifier |
| Are a monotonic clock and warm-up used? | Yes, multiple samples with clear statistics |
| Are derive, verify, and login API latencies distinguished? | Reported at each layer without conflating timings |
| Are execution environment and background load recorded? | CPU/vCPU, OS, Python/OpenSSL, container limits |
| Are throughput and concurrent load measured? | p95/p99, CPU, queues, timeouts, worker bounds |
| Is offline attack risk evaluated separately? | Not treating server CPU ms as GPU crack speed |
| Are parameters read from verifiers bounded? | Validation of PRF, iterations, salt/hash lengths, and version |
| Are salt, PRF, iterations, and hash saved for safe rehashing? | Complete metadata per account |
| Are rate limiting, MFA, and guessable-password checks applied? | Online defenses and account-takeover reduction |
| Is it clear which parameters are LAB vs. official policy? | Prevents unvetted educational numbers from entering production |

## 13. Takeaways

- **PBKDF2 benchmarks must hold PRF, salt, sample password, and `dkLen` fixed when testing iterations.** Higher rounds usually raise core compute work nearly linearly without increasing password entropy.
- **Measure multiple runs and report distributions**, never a single millisecond figure. Distinguish derive, verify, concurrent load, and full login API latency.
- **PBKDF2 primarily raises computational cost**, unlike Argon2id/scrypt with large memory configurations. Never convert iterations to bcrypt cost or memory-hard parameters via a fixed multiplier.
- **Server benchmarks do not directly predict GPU/ASIC guessing rates.** Account for offline threat models, hardware, user-chosen password quality, and attacker budgets.
- **Salt and metadata must be stored alongside the verifier.** When raising cost, verify with stored parameters first, then rehash from the verified password using a new salt.
- **Safe operation requires resource bounds and observability.** Rate limiting, worker/queue caps, MFA, data access controls, and load monitoring serve as critical complementary layers.

### References

- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2 construction, PRF, salt, iteration count, and derived key length.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): selecting PBKDF2/Argon2id/scrypt/bcrypt, work factors, salts, and hash upgrades.
- [Python — hashlib.pbkdf2_hmac](https://docs.python.org/3/library/hashlib.html#hashlib.pbkdf2_hmac): PBKDF2-HMAC API and parameters `hash_name, password, salt, iterations, dklen`.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): requirements for storing password verifiers and protecting authentication.
