# Benchmarking scrypt: Measuring CPU Cost, Memory, and Verification Latency

> **Chapter:** scrypt
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — securely storing and verifying passwords against offline guessing threats, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salts, cost tuning, hash upgrades, and login flow protection.
>
> **Lesson Objective:** Learn how to design scrypt benchmarks across parameters **N, r, p**, interpret latency and RAM measurements, recognize the effects of concurrent load, and select suitable configurations for authentication systems. The lesson provides runnable Python code; all specific latency numbers must be measured on your actual deployment environment.

## 1. Why Benchmark scrypt?

**scrypt** is a key derivation function designed to consume both computation time and memory (*memory-hard*). In password hashing, scrypt forces each password guess to use a substantial region of RAM, partially limiting the advantage of hardware optimized to run many parallel guesses. This property matters when an attacker obtains a copy of the password hash database and conducts **offline guessing**.

However, the legitimate authentication service must also execute scrypt whenever a user registers, logs in, changes a password, or resets a password. Too light a profile makes guessing cheap; too heavy a profile can slow down logins, consume excessive RAM, or turn the login endpoint into a denial-of-service vector.

**Benchmarking scrypt** is the process of measuring those trade-offs to answer concrete questions:

1. How long do a single hash creation and a single verification take at the chosen N, r, p settings?
2. How much RAM and CPU does one task consume? Do real measurements diverge significantly from estimates?
3. When 10, 20, or 40 requests arrive simultaneously, how do p95/p99 latency, queue depth, and error rates change?
4. Which parameter set meets recommended security levels while sustaining peak traffic?
5. When raising costs in the future, how will legacy hashes be verified and gradually upgraded without storing plaintext passwords?

Running a single test on a laptop and concluding “scrypt takes 100 ms” is not a generalizable finding. Hardware, OpenSSL/library builds, container limits, CPU/RAM contention, and real workload patterns all influence that number.

## 2. Reading the Three Parameters N, r, and p Correctly

In scrypt, the primary parameters are:

| Parameter | Meaning | Primary Effect When Increased |
| --- | --- | --- |
| **N** | CPU/memory cost parameter, must be a power of 2 greater than 1. | Increases both computation and memory required for the ROMix step, typically having the largest impact. |
| **r** | Block size parameter. | Increases memory region size along with computation; must be chosen validly per algorithm/library constraints. |
| **p** | Parallelization parameter. | Increases the number of independent work units; affects latency, throughput, and parallel execution depending on implementation. |

A key approximation commonly used for scrypt's **primary memory region**:

\[
M_{\mathrm{ROMix}} \approx 128 \times N \times r\ \text{bytes}.
\]

This formula gives a quick mental model of the memory-hard step's buffer; **it is not a guarantee of peak process RSS**. Libraries allocate auxiliary buffers, stacks, allocator overhead, and application structures. Parameter **p** can also alter how tasks and temporary buffers are scheduled; never assume actual RAM exactly matches the formula, and never blindly multiply total memory by p across every implementation.

For **r = 8**, the estimated table is:

| N | Estimated ROMix Region | Notes |
| ---: | ---: | --- |
| 2^14 = 16,384 | 16 MiB | Small profile, useful for initial exploration; may not be sufficient for security. |
| 2^15 = 32,768 | 32 MiB | Higher cost; check library memory limits. |
| 2^16 = 65,536 | 64 MiB | A single hash already demands a substantial memory region. |
| 2^17 = 131,072 | 128 MiB | Requires careful RAM and latency budgeting under concurrent load. |

These rows are **illustrative test levels**, not claims that every row meets production security thresholds. Consult current OWASP guidance or your organization's security standards. **N, r, p are scrypt parameters; do not directly equate N to Argon2id's time cost t, bcrypt's cost, or PBKDF2's iterations.**

### Work and Memory Example

Hold r = 8, p = 1 and raise N from 2^14 to 2^15: estimated ROMix memory doubles from 16 to 32 MiB, while computation typically increases substantially. If you only raise p from 1 to 2 with N and r fixed, total work increases clearly, yet **latency will not necessarily double** because implementations and CPU core counts vary.

If a server runs **20 concurrent scrypt calls** at N = 2^16, r = 8, the estimated ROMix buffers alone reach:

~~~text
20 x 64 MiB = 1,280 MiB = 1.25 GiB.
~~~

This covers only the ROMix regions. Measure actual RSS and add RAM budgets for runtime overhead, caches, active requests, and co-located services. When p differs from 1 or a different library is used, re-verify the actual budget.

## 3. Distinguishing Three Measurement Categories

Useful benchmarks measure both **a single request** and **concurrent requests**:

| Category | How It Is Measured | Metrics to Record |
| --- | --- | --- |
| **Microbenchmark** | Run scrypt repeatedly with fixed N, r, p in a controlled harness. | Time per derivation, median, min/max; sample count and library version. |
| **Realistic API benchmark** | Register/login through the endpoint including password verification. | End-to-end latency, isolated verification time, error rate, DB pool wait, MFA, and session steps. |
| **Load/concurrency benchmark** | Multiple clients send traffic across varying RPS and concurrency levels. | p50/p95/p99, throughput, CPU, RSS/peak memory, queue depth, timeouts, and rejected requests. |

**Median** captures typical duration, whereas **p95/p99** expose slow outliers under resource contention. A handful of samples cannot yield reliable p99 estimates. Never extrapolate API latency directly from microbenchmarks, since real endpoints also perform validation, database queries, TLS/network handling, and queuing.

### Controlling Test Conditions

- Document CPU model and allocated cores, RAM capacity, container limits, OS, scrypt/OpenSSL library build, runtime version, and deployment environment.
- Measure first when the machine is quiet, then repeat under target load; include CPU/RAM contention scenarios matching production.
- Include warm-up calls to reduce cold-start noise; run enough iterations while keeping N, r, p constant within each test group.
- Use **sufficiently long synthetic passwords** and fresh random salts per hash; never benchmark with real user passwords.
- Set explicit memory and concurrency caps before increasing N, r, p to avoid crashing test hosts via OOM.
- Record **empirical results with units**; never treat one service's benchmark numbers as mandatory defaults for a different service.

## 4. Hands-On: Benchmarking scrypt with Standard Python

Python provides **hashlib.scrypt**, typically backed by the environment's OpenSSL build. Parameters N, r, p map to `n`, `r`, `p` in the API. The **maxmem** parameter caps memory the library is allowed to allocate; environment/OpenSSL defaults may reject large N values, so the example **explicitly sets maxmem**.

The code runs on Python builds supporting `hashlib.scrypt`. It is a **hands-on exercise for learners to execute locally**, not pre-measured results. It prints only parameters and timing statistics.

~~~python
import hashlib
import hmac
import secrets
import statistics
import time

# Synthetic test data only; never use real passwords.
TEST_PASSWORD = "MotPassphraseThuNghiemDuDai2026!".encode("utf-8")
REPEATS = 5
MAXMEM_BYTES = 256 * 1024 * 1024  # 256 MiB cap for this test run.

# Up to ~64 MiB ROMix region per hash in this list.
# (2**17, 8, 1) can be added after verifying your RAM budget.
CANDIDATES = [
    (2**14, 8, 1),
    (2**15, 8, 1),
    (2**15, 8, 2),
    (2**16, 8, 1),
]


def derive(password: bytes, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(
        password,
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=32,
        maxmem=MAXMEM_BYTES,
    )


def benchmark_one(n: int, r: int, p: int) -> None:
    estimated_romix_mib = (128 * n * r) / (1024 * 1024)
    # One warm-up run before collecting measurements.
    derive(TEST_PASSWORD, secrets.token_bytes(16), n, r, p)

    create_ms = []
    verify_ms = []
    for _ in range(REPEATS):
        salt = secrets.token_bytes(16)

        start = time.perf_counter()
        stored_hash = derive(TEST_PASSWORD, salt, n, r, p)
        create_ms.append((time.perf_counter() - start) * 1000)

        start = time.perf_counter()
        candidate_hash = derive(TEST_PASSWORD, salt, n, r, p)
        verified = hmac.compare_digest(stored_hash, candidate_hash)
        verify_ms.append((time.perf_counter() - start) * 1000)
        assert verified

    print(
        f"N={n}, r={r}, p={p}, "
        f"ROMix≈{estimated_romix_mib:.0f} MiB, "
        f"create median={statistics.median(create_ms):.1f} ms, "
        f"verify median={statistics.median(verify_ms):.1f} ms, "
        f"verify max={max(verify_ms):.1f} ms"
    )


if __name__ == "__main__":
    for params in CANDIDATES:
        try:
            benchmark_one(*params)
        except (ValueError, MemoryError) as exc:
            # Configuration unsupported by environment or exceeded resources.
            # This itself is valuable benchmark data.
            print(f"Skipped N/r/p={params}: {type(exc).__name__}")
~~~

### How to Read the Output

Each line reports **N, r, p**, the estimated ROMix footprint, and median **hash creation** / **verification** latency in milliseconds. There are no fixed sample outputs: run it on your target host and hold environment settings steady when comparing.

If doubling N noticeably increases median latency alongside doubled ROMix memory, that is expected behavior that must next be tested under concurrency. If raising p decreases or barely changes median latency, the library or hardware may be scheduling branches differently; never infer that higher p makes cracking cheaper in general.

If **ValueError** occurs regarding memory or parameters, it is not necessarily an algorithm bug: the library may enforce `maxmem`, parameters may be invalid, or resources may be exhausted. **Do not “fix” errors by disabling all limits and raising N arbitrarily**. Re-examine the memory budget and library constraints before continuing.

**Limitation of the lab script:** the script measures wall-clock duration via `perf_counter` and does not report peak RSS. To measure real memory, use appropriate platform monitors (such as container/process peak memory metrics or a validated profiler). Process RSS may not drop immediately after each call because allocators retain freed pools, so interpret RSS carefully.

## 5. Designing Benchmarks with Trustworthy Measurements

Individual runs can be skewed by CPU frequency scaling, OS scheduling, virtualization noise, garbage collection in co-located apps, or RAM allocation jitter. A good experimental plan records **parameters, environment, methodology, and load level** together:

~~~text
Run ID:            synthetic test run, contains no secrets
Algorithm:         scrypt
N, r, p:           32768, 8, 1
Derived-key size:  32 bytes
Salt size:         16 random bytes
Hash library:      Python hashlib.scrypt / exact OpenSSL version
CPU / RAM limit:   record exact host or container quotas and limits
Warm-up:           1 or more runs per plan
Samples:           number of measured invocations
Latency metrics:   median, p95, p99 with sufficient samples
Concurrency:       1, 5, 10, 20... within resource budget
Resources:         peak RSS, CPU, queue depth, timeouts
Observations:      rejected parameters, reasons, maxmem limits
~~~

For example, to isolate **N**'s impact: hold r = 8, p = 1 and vary only N. To isolate **p**: hold N, r constant and vary p. Avoid changing N, r, and p simultaneously when trying to diagnose the cause of a shift. Afterward, compare complete candidate **profiles** under consideration for deployment.

At the API level, helpful scenarios to test include: existing user with right password, existing user with wrong password, nonexistent account, concurrent login bursts, active rehashing traffic, traffic spikes, database connection loss, and full paths including MFA or session creation. Wrong-password and nonexistent-account paths must defend against account enumeration, and benchmarks must never overload unauthorized environments.

### Estimating RAM Budget Under Concurrency

Let **C** be the number of scrypt operations actually running concurrently and **M** be the estimated ROMix footprint per call. Then:

\[
M_{\text{ROMix, concurrent}} \approx C \times 128 \times N \times r.
\]

Example with N = 2^16 and r = 8:

| Concurrent Calls C | Estimated Total ROMix Region |
| ---: | ---: |
| 1 | 64 MiB |
| 8 | 512 MiB |
| 16 | 1 GiB |
| 32 | 2 GiB |

This estimates **the algorithmic memory component alone**, not total peak RSS. A 2 GiB web process likely cannot sustain 32 parallel calls of this profile even if a single-call microbenchmark succeeds. Concurrency caps must typically sit well below raw division bounds to leave room for the OS and application.

## 6. Comparing scrypt Benchmarks Against Argon2id, bcrypt, and PBKDF2

Common requirement: every properly implemented choice requires a **unique salt**, tuned cost parameters, and a verification API compatible with stored records. Key difference: each algorithm consumes resources differently.

| Algorithm | Primary Cost Parameters | Resource Profile | Benchmarking Notes |
| --- | --- | --- | --- |
| **scrypt** | N, r, p | Memory-hard; main ROMix RAM roughly 128 × N × r bytes. | Measure wall-clock time, peak memory, and p/concurrency behavior. |
| **Argon2id** | m, t, p | Memory-hard; m sets memory, t sets iterations/passes. | Compare latency and RAM on identical hardware; do not equate t to scrypt's N. |
| **bcrypt** | cost / log rounds | Primarily increases CPU work on a near-exponential scale; not memory-hard like scrypt. | Benchmark performance and note the 72-byte input limit in many implementations. |
| **PBKDF2-HMAC** | Iteration count, PRF | Primarily CPU-bound; generally not memory-hard. | High iteration counts do not automatically match scrypt's GPU resistance. |

**Never conclude algorithm A is stronger than B simply because one call takes more milliseconds on your machine.** The threat is offline cracking, where adversaries use hardware and optimizations very different from application servers. Interpret benchmark numbers alongside current cryptographic guidance, attacker hardware economics, resource limits, and operational maintainability.

For greenfield systems, Argon2id is typically preferred when well supported; scrypt is a strong memory-hard alternative where Argon2id is unavailable. PBKDF2 can fit when mandated by specific compliance rules. Algorithm choice must reflect system requirements and applicable standards, not blindly copied parameter sets.

## 7. From Benchmarks to Production Configuration

Once test data is collected, parameter selection should prioritize **security first, then operational feasibility**, against pre-agreed criteria:

1. **Establish a secure baseline:** consult current OWASP scrypt guidance, RFC 7914, and library docs. Small N values in learning exercises may fall **below production policy**.
2. **Pick candidate N, r, p sets:** start from recommended tiers; benchmark on realistic infrastructure, not just personal laptops.
3. **Record API latency and resource consumption:** evaluate both single-request and peak load; assign a RAM budget per scrypt call.
4. **Set operational safeguards:** rate limits, maximum concurrent hashes, bounded wait queues, and input length limits; monitor overload behavior.
5. **Select a viable configuration:** if secure parameters exceed current capacity, scale infrastructure or adjust queuing and admission controls rather than weakening parameters unilaterally.
6. **Plan future cost increases:** track hardware/attack shifts, version hash metadata, and enable post-login rehashing.

There is no **single latency target** appropriate for every organization. A consumer-facing service's responsiveness needs differ from a low-traffic admin portal, and a 2 GiB single instance differs greatly from an autoscaling cluster. Define concrete latency/throughput SLOs in your operational plan and measure compliance.

### Defending Against Login-Induced Overload

Slow hashing is intentional to defeat offline guessing, yet login endpoints can also be abused to **burn CPU/RAM**. Control both incoming traffic and active KDF execution:

~~~mermaid
flowchart TD
    A["Login request over HTTPS"] --> B["Check input size and rate limits"]
    B --> C{"Budget available for scrypt task?"}
    C -- "No" --> D["Bounded queue or controlled rejection"]
    C -- "Yes" --> E["Fetch stored hash, salt, and parameters"]
    E --> F["Verify password with scrypt"]
    F --> G{"Verification succeeded?"}
    G -- "No" --> H["Generic error response; emit safe metrics"]
    G -- "Yes" --> I["Check MFA, policies, and session"]
    I --> J["Upgrade hash if needed and eligible"]
~~~

Rate limiting curtails **online** guessing via the API, yet has zero effect on an attacker testing hashes **offline** from a database dump. Salts, scrypt parameters, and password quality must still be enforced by strong policies.

## 8. Storing Configuration Alongside Hashes and Upgrading After Benchmarking

A frequent mistake is running benchmarks to pick new N, r, p values, then **updating the global configuration and expecting every existing hash to verify under the new settings**. Every record must be verified using **the exact parameters and salt used to create it**.

Illustrative application-defined format (not a default format built into `hashlib.scrypt`):

~~~text
algorithm = scrypt
version   = 1
N         = 32768
r         = 8
p         = 1
salt      = <16 random bytes, encoded for storage>
digest    = <32 output bytes, encoded for storage>
~~~

Store metadata and output together, enforce a versioned format, and constrain allowed parameter values when parsing. **Never** accept arbitrary N/r/p supplied by a client or an untrusted record that could force massive memory allocation. During verification, validate algorithm, version, and resource limits for permitted legacy hashes.

Example verifying a candidate password from stored data:

~~~python
import hashlib
import hmac


def verify_scrypt(
    candidate_password: str,
    stored_salt: bytes,
    stored_digest: bytes,
    stored_n: int,
    stored_r: int,
    stored_p: int,
) -> bool:
    # Parameters must already be validated by the server as allowed
    # and within resource bounds before calling this function.
    calculated = hashlib.scrypt(
        candidate_password.encode("utf-8"),
        salt=stored_salt,
        n=stored_n,
        r=stored_r,
        p=stored_p,
        dklen=len(stored_digest),
        maxmem=256 * 1024 * 1024,
    )
    return hmac.compare_digest(calculated, stored_digest)
~~~

This shows **only the verification step**; production code must bound digest length, salt length, parameters, handle library exceptions, and apply consistent Unicode/encoding rules beforehand. Using a high-level password-hashing library with a standard storage string minimizes custom serialization bugs.

When raising N/r/p:

- **Registration or password reset:** use the current parameter set and a fresh random salt.
- **Login with a legacy hash:** verify using stored record parameters; on success, policy can rehash **the newly submitted password** with the updated parameters and a fresh salt.
- **Database updates:** perform conditional updates keyed on the previous hash/version so concurrent password changes are not overwritten.
- **Dormant accounts:** retain legacy verifiers for a bounded window or transition to secure password resets; legacy hashes cannot be upgraded without the original password.

When migrating from bcrypt/PBKDF2 to scrypt or from scrypt to Argon2id, the rule remains identical: rehash only from a **validly verified password**; never hash an old hash string while treating it as the original password.

## 9. Common scrypt Benchmarking Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Measuring a single hash on a laptop. | Fails to represent production latency and load capacity. | Run repeated tests in the target environment and inspect medians and distributions. |
| Treating N as an iteration count like PBKDF2. | N also sizes the ROMix memory region; mechanics differ from iterations. | Interpret N alongside r/p and estimate 128 × N × r bytes. |
| Always multiplying all estimated RAM by p, or ignoring p completely. | Depending on implementation, p affects task scheduling and scratch memory. | Measure actual peak memory and CPU for each combination. |
| Picking the fastest configuration as the best. | scrypt must consume enough resources to deter offline guessing. | Start from security guidance and benchmark to verify operational viability. |
| Ignoring maxmem and allocation failures. | Configurations may be rejected by OpenSSL or trigger OOMs. | Set explicit limits, measure real memory, and handle errors gracefully. |
| Treating median as equivalent to p99. | Typical timings hide tail spikes and queuing delays. | Collect enough samples, test concurrency, and track p95/p99. |
| Reusing one fixed salt system-wide because benchmarks look stable. | Salts must be random and unique per hash creation. | Generate fresh salts and reuse stored salts during verification. |
| Raising cost without a rehashing mechanism. | Existing hashes do not update themselves. | Store metadata, verify at legacy cost, and upgrade upon valid password login. |
| Switching login to SHA-256 because scrypt is slow. | Plain SHA-256 is far too fast against offline cracking. | Manage traffic, provision adequate capacity, and keep proper password hashing. |
| Logging passwords, hypothetical secret salts, or hashes in benchmark logs. | Leaks credential data and creates new attack paths. | Log only parameters, summary statistics, and error codes; never log passwords/hashes/peppers. |

## 10. Case Study: Choosing N/r/p for a Login API

A service evaluates four profiles: (2^14, 8, 1), (2^15, 8, 1), (2^15, 8, 2), and (2^16, 8, 1). The login process has a fixed RAM limit and must handle bursts of concurrent login requests.

**Approach:** First, verify which parameter sets satisfy current security recommendations; if all four fall short, **expand the test matrix** rather than choosing a weak profile just because it is fast. Next, measure median, p95/p99, peak RSS, throughput, and error rates as concurrency rises. Estimate baseline memory from 128 × N × r and cap concurrent hashes below what the process actually tolerates.

Suppose in this illustrative exercise N = 2^16, r = 8: one call's ROMix buffer is roughly 64 MiB. If the RAM budget dedicated exclusively to hashing is 512 MiB, **8 concurrent calls already consume the entire estimated ROMix budget** before overhead; thus you cannot set the concurrency cap to 8 from simple division alone. Choose a lower cap, measure peak memory, and consider scaling out or bounded queuing.

Increasing p can raise total work without enlarging N; test under real load to see whether it helps or degrades throughput. A single task's “best ms” figure is never enough to decide.

### Pre-Finalization Benchmark Checklist

1. Using **scrypt from a trusted, maintained library**, never custom ROMix or plain SHA-256.
2. Documented N, r, p, salt/digest sizes, maxmem, CPU, RAM, and runtime versions.
3. Distinguished **128 × N × r ROMix estimate** from real process RAM.
4. Measured multiple samples with warm-up and concurrent API load tests; never inferring p99 from 5 samples.
5. Checked target configurations against current security standards and offline guessing risks.
6. Configured rate limiting, hash concurrency caps, input size limits, and overload handling.
7. Stored salt/algorithm/parameters with hashes and prepared conditional post-login hash upgrades.
8. Excluded real passwords, peppers, hashes, and personal data from benchmark logs and reports.

**Remember:** scrypt benchmarking must prove two things simultaneously: the profile imposes **sufficient CPU/memory cost** to hinder offline password guessing, and the service has **the resource budget and load controls** to verify legitimate logins reliably. N, r, p are meaningful only when paired with real infrastructure measurements, unique salts, hash upgrade mechanisms, and end-to-end login protections.

**References:** [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [Python hashlib.scrypt](https://docs.python.org/3/library/hashlib.html#hashlib.scrypt), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Always consult documentation matching your exact runtime and library version before finalizing production parameters.