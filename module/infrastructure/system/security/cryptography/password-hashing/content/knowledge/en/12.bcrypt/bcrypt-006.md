# Benchmarking bcrypt: Measuring Password Verification Cost in Login Systems

## 1. Why Benchmark bcrypt?

**bcrypt** is a dedicated *password hashing* algorithm with a **work factor**—commonly called `cost` or `rounds`—to increase the effort required for each hash creation or verification. When a password database is stolen, attackers can run **offline** guessing against the hashes. Raising cost makes every guess more expensive.

In exchange, the application also pays that cost on every user login. If cost is too low, offline guessing resistance is weaker; if cost is too high, logins slow down, CPUs saturate, and attackers can exploit failed requests to disrupt service availability.

**Benchmarking bcrypt** is a repeatable, controlled measurement process to answer:

1. How long does a single hash creation or password verification take at each cost?
2. How does latency change when many users log in concurrently?
3. Given current CPUs and resource budgets, how many verifications per second can the system sustain?
4. Which cost balances offline guessing resistance with latency and availability targets?
5. When raising cost, how are older hashes verified and gradually upgraded?

Within the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, benchmarking is part of **storing and verifying passwords securely**. Measurement results must be paired with salts, password quality, login protection, and hash-upgrade plans; **security cannot be inferred from a single millisecond number alone**.

> **Lesson goal:** Design, execute, and interpret a repeatable bcrypt benchmark while avoiding mistakes with the 72-byte input limit, cost interpretation, test environments, and concurrent load.

## 2. Understanding Cost Before Measuring

bcrypt relies on an expensive key-setup mechanism and takes an integer cost parameter. In principle, the core computational workload scales roughly as a **power of 2** as cost increases.

\[
\text{Work}(c)\propto 2^c
\]

Consequently, bumping cost from 11 to 12 typically **roughly doubles** bcrypt computation time under identical hardware and conditions; increasing by two steps roughly quadruples the work. This is an **algorithmic trend**, not a guaranteed timing constant across all libraries or load levels.

| Illustrative cost | Relative work vs. cost 10 | Key takeaway |
| --- | ---: | --- |
| 10 | 1× | Baseline for comparison in experiments |
| 11 | ~2× | Typically nearly double the core work |
| 12 | ~4× | Typically nearly four times cost 10 |
| 13 | ~8× | Can noticeably impact login throughput |

**The costs above are purely an experimental test range, not default recommended settings.** Consult current security guidance and internal policies to select an initial cost range, then measure on real target infrastructure.

bcrypt primarily makes each guess spend **CPU time**, unlike *memory-hard* algorithms such as Argon2id or scrypt. Therefore, you cannot compare bcrypt's cost numerically against Argon2id's iterations, memory size, or parallelism parameters.

## 3. What Does a bcrypt Record Store?

The bcrypt library generates a unique random salt for every password hash. A record typically has the following structure:

~~~text
$2b$12$<22-char-salt><31-char-hash>
~~~

This is an **illustrative structural string**, not a usable hash. In the standard bcrypt format, total length is **60 ASCII characters**. The prefix carries the variant and cost; the 128-bit salt is encoded using bcrypt's custom alphabet and stored alongside the output.

| Component | Meaning |
| --- | --- |
| `$2b$` | Common bcrypt variant/format |
| `12` | Cost encoded in the record |
| Salt | Random value ensuring identical passwords produce distinct hashes |
| Hash | Data used to verify the password, not ciphertext that can be decrypted |

At login, `bcrypt.checkpw(password_bytes, stored_hash)` reads the **cost and salt from the stored record**. Never generate a new salt to check an old hash, and never hash with the current policy cost and compare strings against an old hash.

The salt is **not secret**; it prevents reusing precomputed tables such as rainbow tables. The work factor makes checking **each candidate** more expensive. Both matter if hashes leak.

## 4. Defining Benchmark Goals and Environment

Before running tests, agree on latency and resource budgets for the authentication flow. For instance, a goal might be keeping login p95 within the application's SLO **at peak load**, though no universal p95 number fits every system.

| Item to document | Details to record in the report |
| --- | --- |
| Hardware | CPU model, core/vCPU count, clock speed, RAM; whether container/VM CPU limits apply |
| Software | OS, Python/runtime version, `bcrypt` library version |
| Deployment topology | Worker/process/thread counts, shared resources with other services |
| Cost set | Range of values tested and rationale for choosing them |
| Load profile | Single sequential call, representative concurrency, peak load, and burst spikes |
| Metrics | p50/p95/p99, throughput, CPU, RSS/RAM, queue wait, timeouts, errors |
| Security policy | Weak-password blocking, rate limiting, MFA, legacy hash upgrade rules |

Measure at **two layers**:

- **KDF microbenchmark:** measure `hashpw()` and `checkpw()` in isolation to observe differences across costs.
- **Login-flow benchmark:** measure end-to-end from API request receipt to response, including account lookup, status checks, KDF, MFA, session creation, and queuing.

A fast microbenchmark **does not prove** the service can handle thousands of concurrent logins. Conversely, measuring only the full API makes it hard to tell whether latency spikes stem from bcrypt or from the database/network.

## 5. Python Practice: Benchmarking bcrypt by Cost

The example below uses Python's `bcrypt` library, **synthetic** test passwords, and costs 10, 11, and 12 to demonstrate measurement techniques. These costs are chosen to illustrate timing growth; **they are not universal security thresholds**.

Install the library:

~~~bash
python -m pip install bcrypt
~~~

Create the script in a learner test environment:

~~~python
import math
import statistics
import time

import bcrypt


# Synthetic benchmark data; never pull real user passwords from production.
PASSWORD = b"benchmark-only-do-not-use-as-real-password"
WRONG_PASSWORD = b"another-benchmark-password"
COSTS = (10, 11, 12)
REPETITIONS = 20
WARMUPS = 2

assert len(PASSWORD) <= 72
assert len(WRONG_PASSWORD) <= 72


def time_ms(work):
    start = time.perf_counter()
    result = work()
    return (time.perf_counter() - start) * 1000.0, result


def summarize(samples):
    ordered = sorted(samples)
    index_p95 = math.ceil(0.95 * len(ordered)) - 1
    return {
        "p50_ms": round(statistics.median(ordered), 1),
        "p95_ms": round(ordered[index_p95], 1),
        "min_ms": round(ordered[0], 1),
        "max_ms": round(ordered[-1], 1),
    }


for cost in COSTS:
    # One record at this cost used for repeated verification checks.
    stored_hash = bcrypt.hashpw(
        PASSWORD, bcrypt.gensalt(rounds=cost)
    )

    for _ in range(WARMUPS):
        assert bcrypt.checkpw(PASSWORD, stored_hash)

    measurements = {"hash": [], "verify_ok": [], "verify_bad": []}

    for _ in range(REPETITIONS):
        elapsed, _ = time_ms(
            lambda: bcrypt.hashpw(
                PASSWORD, bcrypt.gensalt(rounds=cost)
            )
        )
        measurements["hash"].append(elapsed)

        elapsed, valid = time_ms(
            lambda: bcrypt.checkpw(PASSWORD, stored_hash)
        )
        assert valid
        measurements["verify_ok"].append(elapsed)

        elapsed, valid = time_ms(
            lambda: bcrypt.checkpw(WRONG_PASSWORD, stored_hash)
        )
        assert not valid
        measurements["verify_bad"].append(elapsed)

    print(f"cost={cost}")
    for operation, samples in measurements.items():
        print(f"  {operation}: {summarize(samples)}")
~~~

Key details in the script:

1. **Hash creation per cost:** calls `gensalt(rounds=cost)` then `hashpw()`; each measured hash uses a fresh salt.
2. **Verify valid and invalid:** checks both matching and non-matching passwords against the same hash; both paths must execute full verification work.
3. **Warm-up:** runs a few calls before timing to reduce cold-start effects. Warm-ups do not replace controlled environments.
4. **Clock:** `time.perf_counter()` measures elapsed wall-clock time, not CPU time.
5. **Statistics:** reports p50/p95 and min/max instead of a bare average.
6. **No secret logging:** prints timings only; in real systems, never print user passwords or hash values.

With **20 repetitions**, p95 is only a rough estimate; the sample size is too small for reliable p99 claims. Increase sample counts in serious testing, run multiple rounds, and inspect variance. Never run sustained heavy benchmarks directly on a live production server without load isolation.

### What should you expect to see?

The numbers below are **purely hypothetical**, illustrating only how to read results, **not actual benchmark measurements**:

| Cost | Hypothetical `hashpw` p50 | Hypothetical `checkpw` p50 | Trend |
| --- | ---: | ---: | --- |
| 10 | 65 ms | 64 ms | Baseline |
| 11 | 129 ms | 128 ms | Roughly double |
| 12 | 258 ms | 257 ms | Roughly four times cost 10 |

Hashing and verification normally have similar bcrypt cost because both execute the core cryptographic work. Salt generation, CPU scheduling, library overhead, load, and OS effects can cause slight differences. **Wrong-password verification must not be assumed to take ~0 ms**: bcrypt still runs the full computation to decide mismatch.

## 6. The 72-Byte Limit: Must Be Controlled Before Benchmarking

bcrypt has an important historical limit: in many formats/implementations, password input is **processed up to at most 72 bytes**. Older library versions **silently truncate anything past 72 bytes**; newer versions of Python's `bcrypt` may **reject** longer inputs with an error. Always confirm the behavior of the **exact version in use**, especially during library upgrades.

**72 bytes is not 72 characters.** Vietnamese text and emoji often take multiple bytes in UTF-8:

~~~python
plain = "a" * 72
accented = "á" * 40

assert len(plain) == 72
assert len(plain.encode("utf-8")) == 72

assert len(accented) == 40
assert len(accented.encode("utf-8")) > 72
~~~

If you benchmark with a long string and the library **silently truncates it**, measurements may look normal while failing to reflect the input path the application expects.

For new systems needing long Unicode passwords/passphrases, choosing **Argon2id** is usually preferable; scrypt or PBKDF2 can also be evaluated depending on requirements. If you must retain bcrypt, publish an explicit policy, handle bytes consistently, **never silently truncate passwords**, and plan a migration off this inconvenient restriction. Never improvise naive pre-hashing/concatenation formulas and assume the problem is safely solved.

Especially when migrating a legacy bcrypt system that truncated at 72 bytes, preserve verification compatibility for existing credentials during the transition window. **Abruptly changing byte-handling rules can lock out accounts or alter which passwords are accepted.**

## 7. Concurrent Load Benchmarking and CPU Limits

Microbenchmarks typically measure one KDF call at a time. In live applications, many users logging in or bots guessing passwords can trigger many bcrypt operations simultaneously.

~~~mermaid
flowchart TD
    A["Burst of login requests hits API"] --> B["Size check + rate limit"]
    B --> E["Credential lookup / status check"]
    E --> C["Bounded queue / KDF execution permit"]
    C --> D["bcrypt verification worker pool"]
    D --> F{"Credentials valid?"}
    F -->|"Yes"| G["Check MFA and issue session"]
    F -->|"No"| H["Generic error response"]
~~~

This diagram shows a conceptual processing model: the application fetches the hash and account status before verifying; for non-existent accounts, a suitable dummy-hash path may be used. The objective is to bound request rate and concurrency before running expensive KDF work.

Metrics to observe:

| Metric | Interpretation |
| --- | --- |
| **Login requests/second** | Incoming request rate, including both valid and invalid attempts |
| **Successful verifications/second** | Verification completions per second |
| **Concurrent KDF count** | Workers/processes/threads actively running bcrypt |
| **CPU utilization** | Actual CPU consumed relative to vCPU/core budget |
| **Queue wait time** | Time requests wait before starting bcrypt |
| **End-to-end p50/p95/p99** | User-perceived latency, including DB, queuing, bcrypt, MFA, and response |
| **Timeouts, rejected, throttled** | Share of requests limited or dropped under overload |

If a single verification takes **0.2 seconds wall-clock sequentially**, you cannot automatically conclude the system tops out at 5 logins/second. Multiple cores can run KDFs in parallel; conversely, resource contention, worker counts, and queuing can reduce throughput below expectations.

In steady state, **Little's Law** relates throughput, duration, and average in-flight work:

\[
L = \lambda W
\]

Where `L` is the average number of tasks in the measured boundary, `λ` is throughput per second, and `W` is average time per task in that boundary. This is a **capacity estimation** tool, not a formula giving required core counts without knowing CPU cost and queuing behavior.

### End-to-end load testing procedure

1. Prepare safe test accounts and hash fixtures at candidate costs.
2. Match worker counts, CPU limits, and rate limits to the deployment environment.
3. Ramp load across normal, peak, burst, and overload levels.
4. Measure p95/p99, **completed** throughput, CPU, queue wait, timeouts, and throttled requests.
5. Separately test high failed-login ratios and logins triggering **rehashing** to expose worst-case bounds.
6. Keep unrelated work (DB, network, mocked MFA) constant across runs; avoid attributing all latency to bcrypt.

Do not simply increase thread counts and guess. For your specific runtime and library, verify true parallelism; more threads do not guarantee CPU-bound work scales across cores effectively.

## 8. Selecting Cost Based on Benchmark Results

Choose cost using a structured process:

1. **Define the minimum security floor:** based on current guidance, organizational policy, and risk level; never pick a cost merely because an example looks fast.
2. **Benchmark candidate costs:** hold data, environment, and methodology constant; record comparable results.
3. **Eliminate configurations that fail load goals:** if p95/p99, CPU, queues, or errors exceed budgets, adjust capacity, worker counts, and cost.
4. **Pick an approved configuration:** balance offline guessing resistance against latency, CPU budget, and abuse resilience.
5. **Plan upgrades:** store cost in each hash, verify legacy-hash compatibility, and monitor post-deployment performance.

Targets should be stated concretely—such as "at representative peak load, end-to-end latency stays within SLO with CPU headroom"—rather than "bcrypt runs under 100 ms on a laptop."

### Example decision summary table

| Cost | Measured KDF p95 | Login p95 under load | Peak CPU | Decision |
| --- | --- | --- | --- | --- |
| A | Fill measured result | Fill measured result | Fill measured result | Check against security requirement |
| B | Fill measured result | Fill measured result | Fill measured result | Check against SLO |
| C | Fill measured result | Fill measured result | Fill measured result | Check against capacity |

This table is a template for real measurements, **with no fabricated numbers claiming to be real**. Once cost is chosen, keep a decision log recording test date, infrastructure, library version, worker count, CPU/RAM limits, load profile, and rationale.

## 9. When Increasing Cost: How to Upgrade Hashes

Each stored bcrypt hash embeds its own cost in its prefix. If policy changes **target cost** from 11 to 12, old hashes continue verifying at cost 11 until **regenerated from the user's password**.

Safe upgrade flow:

1. Receive user password over TLS, enforce rate limits, and verify account status.
2. Call `bcrypt.checkpw(submitted_bytes, stored_hash)` against the stored hash.
3. Only when verification **succeeds**, compare the hash's cost/variant against approved policy.
4. If an upgrade is needed and the password satisfies current processing rules, generate a new hash via `bcrypt.hashpw(submitted_bytes, bcrypt.gensalt(rounds=new_cost))`. A fresh salt is generated automatically.
5. Write the new hash with a conditional update (checking version/old hash) so concurrent password changes are not overwritten.
6. Monitor upgrade progress and latency; logins with rehashing pay **both old verification and new hashing costs**.

**You cannot compute a new hash for the same password simply by editing the cost digits in the old string.** Never store plaintext passwords for batch rehashing. For long-inactive accounts, require a password reset through a secure recovery flow.

If migrating from bcrypt to Argon2id, verify the legacy bcrypt hash first, then compute the Argon2id hash using the **just-entered password**, replace the record, and update the algorithm marker. If a password was compromised, **rehashing does not invalidate the old secret**: require a password change or reset and revoke risky sessions.

### Preventing accidental cost downgrades

Do not blindly rehash every hash whose cost **differs** from current config if that could cause a **downgrade**. Newly deployed libraries or config defaults can shift; manage target values, variants, and upgrade-only rules explicitly.

## 10. How Benchmarking bcrypt Differs from Benchmarking Argon2id, scrypt, and PBKDF2

| Algorithm | Core cost driver | What to benchmark | Limitations / notes |
| --- | --- | --- | --- |
| **bcrypt** | CPU, exponential `cost` parameter | Hash/verify times, CPU, throughput, and latency under concurrency | ~**72-byte** input limit; may truncate or error depending on library |
| **Argon2id** | **Memory**, iterations, and parallelism | p95/p99, RSS/RAM, and memory pressure across concurrent KDFs | Generally preferred for new systems when environment permits |
| **scrypt** | CPU and memory, parameters `N, r, p` | Peak RAM, CPU, queuing, and throughput | Memory budget must be tightly managed |
| **PBKDF2** | Repeated PRF/HMAC rounds, primarily CPU | Iteration count, CPU, and verification time | Fits environments with strict compatibility/compliance constraints |

Never compare `bcrypt cost=12` directly against `Argon2id t=3` by numeric value. When evaluating an algorithm switch, compare **security-valid configurations** and measure CPU, RAM, latency, and throughput **on the same target system**.

bcrypt is not automatically "broken" just because it is older: with proper salts and cost, it protects passwords far better than direct SHA-256. However, for new projects needing long passphrases and memory-hard resistance against parallel offline cracking, **Argon2id is usually preferable** when library and infrastructure support exist.

## 11. Protecting the Login Flow Against KDF Cost

Making bcrypt CPU-expensive creates the inverse risk: bots can flood invalid attempts, forcing the server to compute bcrypt until overloaded. Therefore, **benchmarking does not end at picking a cost**.

- **Pre-KDF controls:** enforce request and password size caps, rate limits, and anomaly detection.
- **Concurrency bounds:** use a bounded worker pool or semaphore; avoid unbounded queues and protect CPU for other services.
- **Uniform responses:** prevent error codes or timing differences from leaking account existence; dummy hashes may be used with proper load budgeting.
- **MFA and credential-stuffing defenses:** stop account takeovers using leaked passwords; bcrypt and rate limits alone are insufficient.
- **Session management:** revoke sessions/tokens on password change or suspected compromise; bcrypt does not log out existing sessions.
- **Operational observability:** monitor p95/p99 latency, failed-login rates, throttle rates, CPU, queue wait, and rehash rates.

A **dummy hash** for non-existent accounts helps equalize failure timings, yet **also consumes CPU** and can become an abuse vector. Never let bots sending random usernames force unbounded bcrypt computations.

## 12. Common Pitfalls When Benchmarking bcrypt

**"Cost 12 means bcrypt takes 12 milliseconds."** False. Cost scales workload exponentially; real duration must be measured on target hardware.

**"If one verify takes 100 ms, the max is 10 logins/sec."** You cannot conclude that from a single sequential measurement. Core count, parallelism, CPU quotas, and queuing all shape throughput.

**"Benchmarking hash creation at signup is enough."** Not enough. Login calls verification far more often; measure valid/invalid passwords and rehashing as well.

**"Wrong-password verify is much faster because no session is created."** False for the KDF portion: the library still performs the full cryptographic check. Downstream steps differ and should be measured separately.

**"Changing salt or bumping stored cost makes a weak password strong."** No. Salts prevent shared precomputation and cost raises per-guess price; common passwords are still guessed early.

**"72 characters is the bcrypt limit."** Inaccurate. It is **72 bytes** in many implementations; UTF-8 characters can span multiple bytes.

**"A new library will definitely keep truncating long passwords like the old one."** False. Behavior can switch to throwing errors; test compatibility paths before upgrading.

**"10 samples are enough for reliable p99."** False. Tail percentiles require larger sample sizes and representative load; tiny microbenchmarks only give initial signals.

**"Updating config immediately strengthens all existing hashes."** False. Cost lives inside each record and requires a safe rehashing strategy.

## 13. Practical Benchmarking Checklist

- [ ] Defined security targets, login SLOs, peak traffic, and CPU/RAM budgets before measuring.
- [ ] Documented hardware, container quotas, runtime, and bcrypt library version.
- [ ] Selected a reasonable candidate cost range without treating sample numbers as mandatory standards.
- [ ] Used non-sensitive test passwords within valid UTF-8 byte bounds for the library.
- [ ] Measured `hashpw()`, valid `checkpw()`, invalid `checkpw()`, and rehash scenarios.
- [ ] Included warm-ups, repeated trials, p50/p95 with variance, and large enough samples for p99.
- [ ] Tested the full login pipeline under normal, burst, and near-limit loads, tracking queues and CPU.
- [ ] Verified the **72-byte** limit and truncation/rejection behavior on the exact deployed bcrypt version.
- [ ] Enforced rate limiting, concurrency caps, and backpressure **before** bcrypt consumes heavy CPU.
- [ ] Verified against stored hashes rather than generating fresh salts during legacy checks.
- [ ] Designed rehashing on successful login with conditional updates and downgrade prevention.
- [ ] Planned a bcrypt-to-Argon2id migration path if long passphrases or stronger offline resistance are required.
- [ ] Excluded real passwords, real hashes, and sensitive login data from benchmark reports.

## 14. Self-Check Questions

1. **What tends to happen when bcrypt cost increases from 11 to 12?** Core computational work roughly doubles when the environment stays fixed; actual duration must be measured.
2. **Why benchmark invalid-password verification too?** Because every verification still pays the KDF cost and can be abused to cause overload.
3. **Why are laptop timings insufficient for selecting production cost?** Because CPU quotas, concurrency, background load, runtime, and queuing differ.
4. **Does bcrypt process up to 72 characters or 72 bytes in many implementations?** 72 **bytes**; Unicode characters can occupy multiple bytes each.
5. **When verifying a cost-10 hash while new policy specifies cost 12, which cost is used?** The library reads cost 10 from the stored hash; after successful verification, a new hash can be generated at cost 12.
6. **Can you raise cost by editing two digits in the hash string?** No. It must be recomputed from the user's verified password and a fresh salt.
7. **Why enforce rate limiting before bcrypt?** To avoid burning heavy CPU on bursts of out-of-quota requests.
8. **Does one rehash make a leaked password secret again?** No. If the underlying password is unchanged, it must be changed or revoked to invalidate the exposed secret.

**Remember:** Benchmarking bcrypt means measuring **both KDF expense and end-to-end login behavior under realistic conditions**, not merely picking a cost number. Understand exponential cost scaling, measure latency percentiles and concurrency, verify the 72-byte limit, guard resources against bad traffic, and upgrade hashes safely.
