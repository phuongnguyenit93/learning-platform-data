# Measuring and Tuning the Work Factor for Password Hashing

When storing passwords, picking the right algorithm is only half the job. The **work factor** (computational cost) determines how much time and resources each password hash creation or verification requires. If the cost is too low, an attacker who obtains the hash database can try huge numbers of candidate passwords offline. If the cost is too high, each legitimate login consumes too much CPU/RAM, slowing down the service and potentially leaving the system vulnerable to denial of service.

Therefore, rather than simply asking "How many iterations should Argon2id use?", ask: **"Given this system's hardware, traffic volume, latency targets, and threat model, which configuration raises attack cost within resource limits that can operate reliably?"** This lesson presents how to measure, select parameters, load-test, roll out changes, and upgrade stored hashes.

## 1. What Attack Type Does the Work Factor Defend Against?

Suppose an attacker obtains a backup containing account names, salts, algorithms, parameters, and password hashes. They can run an **offline** guessing program without sending a single request to the login server. Application login rate limiting has zero control over the number of guesses on their own equipment.

Dedicated password hashing makes testing each candidate password resource-intensive:

- **Argon2id:** tunes memory, processing passes, and parallelism; its memory-intensive design helps limit large-scale guessing advantages on specialized hardware.
- **scrypt:** also memory-intensive, with its own parameters tied to CPU/RAM cost and parallelism.
- **bcrypt:** has a cost parameter that raises processing cost; many implementations also carry a **72-byte** input limit that must be managed transparently.
- **PBKDF2:** repeats HMAC-based operations; higher iteration counts raise CPU cost. It is often used when compatibility or deployment standards require it.

**No work factor turns a weak password into a strong password.** If a user picks a password appearing in the first few guesses, an adversary can still find it. A unique random salt per record and a sufficiently high computational cost are necessary, yet must still be paired with hard-to-guess passwords, MFA, and backup protection.

### Distinguishing Work Factor from Entropy

| Component | Question addressed | Limitation |
| --- | --- | --- |
| **Password entropy or guessability** | How many candidates exist and in what order is an adversary likely to try them? | Common passwords can still be guessed immediately |
| **Unique salt** | Can computations / hash tables be reused across multiple records? | Salt need not be secret and does not noticeably slow a single computation |
| **Work factor** | How much CPU, memory, and time does each attempt cost? | Does not block every attempt and also consumes server resources |
| **Independently held pepper (if used)** | Does an adversary holding only the hash DB have enough secrets to test candidates? | Benefit drops sharply if the pepper or app server is compromised |
| **Rate limiting / MFA** | Can an adversary log in online or easily use a guessed password? | Does not directly slow offline hash guessing |

## 2. Work Factor Is Not a Single Number Shared Across Algorithms

Algorithms use different parameter names and cost mechanisms. You cannot deduce that "Argon2id time cost = 3" equals "bcrypt cost = 12" or "PBKDF2 300,000 iterations" by comparing numbers.

| Algorithm | Common parameters | What to understand when tuning |
| --- | --- | --- |
| **Argon2id** | `memory_cost` (`m`, KiB), `time_cost` (`t`), `parallelism` (`p`) | Raising `m` increases memory demand; raising `t` adds processing passes; `p` controls parallel lanes and affects execution depending on library/hardware |
| **scrypt** | `N` (CPU/memory cost), `r` (block size), `p` (parallelization) | In common configs, needed RAM is roughly `128 × N × r` bytes for main computation; timing depends on all three parameters and library |
| **bcrypt** | `cost` (logarithmic rounds) | Raising `cost` by one unit typically roughly doubles core work; measure real runtime |
| **PBKDF2-HMAC** | HMAC algorithm, iteration count, output length | Holding other factors fixed, raising iterations typically increases work nearly linearly |

### Reading Argon2id Units Correctly

An example Argon2id formatted string may carry parameters:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

- `m=65536` denotes **65,536 KiB = 64 MiB** of memory per Argon2 config, not 65,536 bytes.
- `t=3` is the algorithm's pass count, **not** literally 3 seconds.
- `p=1` is Argon2's parallelism parameter, **not** a statement that the system can only handle one login at a time.

This is an **illustrative configuration for benchmarking**, not an optimal value or rigid requirement for every server. Final parameter choices must rely on measurements, resource bounds, and current organizational security requirements.

### When to Increase Memory vs. Time

Raising memory in Argon2id/scrypt can raise costs for adversaries trying to run many candidates in parallel on memory-constrained hardware. Raising pass counts also increases time per guess. However, the two changes impact server RAM/CPU differently. Never deduce defensive gains solely from laptop runtimes; understand the hardware classes an attacker might deploy.

With bcrypt or PBKDF2, there is no equivalent memory-hard knob like Argon2id/scrypt. Where platforms and requirements permit, picking the right algorithm family can matter more than endlessly increasing iteration counts.

## 3. Defining Measurement Goals Before Benchmarking

Measured latency must tie to an explicit **serving budget**. No single timing threshold fits every application because login loads, infrastructure, and desired protection differ.

Before measuring, document:

1. **Flows to protect:** registration, login, password change, password reset, and rehashing after successful login. These flows produce different counts of hash/verify operations.
2. **Real resources:** usable CPU and RAM of the container/VM, request-handling workers, concurrency levels, autoscaling policies, and memory limits.
3. **Load profile:** average and peak logins/second, burst traffic, registrations/password changes, wrong-password ratio, and potential endpoint spam.
4. **Experience targets:** `p50`, `p95`, `p99` targets for the full login API; how much of that budget may go to the KDF operation alone.
5. **Attack-resistance goals:** assumed DB/hash leak, current algorithm, password strength, risk of adversaries using hardware running massive trials.
6. **Operational limits:** RAM/CPU headroom, acceptable queue depths, latency under load, timeout risks, and acceptable resource cost per request.

**p50** is the median, **p95** is the threshold roughly 95% of samples do not exceed, and **p99** is the analogous threshold for roughly 99% of samples (using a stated percentile method). Reporting only **averages** can mask tail latency during CPU/RAM contention.

### What Must Be Measured Separately?

| Metric | Where to measure? | What decision does it inform? |
| --- | --- | --- |
| `hash()` duration | Inside registration, password change/reset, rehash handling | Cost of generating a new verifier |
| `verify()` duration (valid password) | Inside library function against a pre-created hash | Cost of checking a legitimate password |
| `verify()` duration (wrong password) | Inside library function with sample inputs | Detects timing/handling differences and load under wrong attempts |
| Full login API `p50/p95/p99` | Across HTTP layer and business logic | User experience and SLO targets |
| RSS / peak resident memory / container memory | At OS, container runtime, or APM | Sustainable concurrent verifications |
| CPU utilization, run queue, and wait times | At host/container level | Saturation and scaling capacity |
| Queue depth, busy workers, 429/503/timeouts | API tier, queues, load balancer | Detects bottlenecks or denial of service |
| Ratio of hashes needing upgrade | From hash metadata, never from plaintext passwords | Resource planning for rehashing |

**Do not blend KDF time with DB, network, MFA, or session-creation waits** when evaluating the work factor itself. Still, when finalizing the config, re-measure the **entire login flow**, because total experience is what users perceive.

## 4. A Reliable Benchmarking Workflow

A single measurement on a dev machine only catches glaring errors. To tune parameters, run a repeatable test sequence:

1. **Use a production-representative environment:** same CPU architecture, cgroup/container settings, RAM limit, library version, and service startup configuration. Record these details alongside results.
2. **Generate synthetic test passwords:** never use real passwords from databases, logs, or user data. Create a hash once under the test config and verify it repeatedly.
3. **Warm up:** run a few warm-up iterations before collecting samples to reduce process, memory, JIT/runtime, or library initialization noise.
4. **Measure hash and verify separately**, for both right and wrong passwords; record sample counts, load conditions, runtimes, and percentile calculation method.
5. **Measure multiple configurations** via controlled steps. With Argon2id, change memory, time, or parallelism deliberately to isolate which knob drives changes.
6. **Test under concurrent load** at typical traffic, peak traffic, and bursts; monitor real memory, queues, CPU, p95/p99 latency, and error rates.
7. **Repeat across multiple runs** to filter out noise from shared hosts, autoscaling, GC events, or background jobs. Compare results on identical hardware/limit baselines.
8. **Reserve headroom** for traffic anomalies, downstream failures, and co-located services; never choose a configuration that barely fits ideal conditions.

Never test massive memory-hard configs on production or in a job spawning hundreds of concurrent tasks without RAM limits. An unbounded load test itself can exhaust resources just like an attack.

### Illustrative Result Dataset

The table below contains **hypothetical figures** to illustrate analysis. They are **not real benchmarks** and not recommended default parameters.

| Hypothetical Argon2id config | Low-load `verify` p50 | Loaded `verify` p95 | Theoretical memory for 40 concurrent ops |
| --- | ---: | ---: | ---: |
| `m=19456 KiB, t=2, p=1` | 35 ms | 65 ms | ~760 MiB |
| `m=65536 KiB, t=2, p=1` | 95 ms | 190 ms | ~2.5 GiB |
| `m=65536 KiB, t=3, p=1` | 145 ms | 310 ms | ~2.5 GiB |

Do not pick the "fastest" or "slowest" row from the table alone. Determine whether a config meets the **full-API latency budget and RAM headroom**; then weigh appropriate guessing resistance. Figures must be replaced with measurements from your own system before deciding.

## 5. Python Example: Measuring Argon2id with Synthetic Data

This example uses `argon2-cffi`, `time.perf_counter()`, and synthetic passwords generated with `secrets`. The goal is **repeatable, comparable** measurement, not a full production benchmarking harness.

```python
import math
import secrets
import statistics
import time

from argon2 import PasswordHasher


def nearest_rank_percentile(samples_ms: list[float], percentile: int) -> float:
    if not samples_ms:
        raise ValueError("Need at least one sample")
    ordered = sorted(samples_ms)
    rank = math.ceil(len(ordered) * percentile / 100)
    return ordered[max(0, rank - 1)]


def benchmark_argon2id(
    memory_cost_kib: int,
    time_cost: int,
    parallelism: int,
    samples: int = 30,
) -> dict[str, float | int]:
    hasher = PasswordHasher(
        memory_cost=memory_cost_kib,
        time_cost=time_cost,
        parallelism=parallelism,
    )

    # Use test data only; never log passwords or hashes.
    password = secrets.token_urlsafe(24)
    encoded_hash = hasher.hash(password)

    # Warm-up; measure verify only after hash exists.
    for _ in range(3):
        assert hasher.verify(encoded_hash, password)

    durations_ms: list[float] = []
    for _ in range(samples):
        started = time.perf_counter()
        assert hasher.verify(encoded_hash, password)
        durations_ms.append((time.perf_counter() - started) * 1000)

    return {
        "m_kib": memory_cost_kib,
        "t": time_cost,
        "p": parallelism,
        "samples": samples,
        "mean_ms": round(statistics.mean(durations_ms), 2),
        "p50_ms": round(nearest_rank_percentile(durations_ms, 50), 2),
        "p95_ms": round(nearest_rank_percentile(durations_ms, 95), 2),
        "p99_ms": round(nearest_rank_percentile(durations_ms, 99), 2),
    }


if __name__ == "__main__":
    # Two illustrative configs for comparison on a test host.
    configs = [
        (19456, 2, 1),
        (65536, 3, 1),
    ]
    for memory_kib, passes, lanes in configs:
        result = benchmark_argon2id(
            memory_cost_kib=memory_kib,
            time_cost=passes,
            parallelism=lanes,
        )
        print(result)  # Print metadata and metrics only; never print secrets.
```

**How to read the output:** the config is printed alongside the mean and percentiles of `verify` in one process under current run conditions. With only 30 samples, nearest-rank `p99` basically picks the single slowest sample and is **insufficiently reliable** for judging production API tail latency. Evaluating p99 requires more samples as well as measuring **under real load**.

The snippet above **does not measure `hash()` duration**, does not track true RAM, does not simulate concurrent requests, does not test network/DB connections, and reveals nothing about adversary GPU cost. Add process/container observability tools and resource-bounded load tests to complete the parameter-selection process.

Avoid using Python's `tracemalloc` as proof that all Argon2id memory was measured: most working memory is allocated in the native library and may not be fully captured by Python-level trackers. Use OS-level RSS, peak memory, or container metrics.

## 6. Capacity Planning for Concurrent Verifications

For memory-intensive password hashing, measuring single-request latency is insufficient. If the app permits many concurrent KDF operations, memory and CPU consumption can spike rapidly.

A rough estimate for Argon2id:

```text
RAM for concurrent KDFs (estimate) ≈ active computations × memory_cost

Example: 100 concurrent verifies × 64 MiB ≈ 6,400 MiB ≈ 6.25 GiB
```

This is an **estimate of KDF memory**, not an exact prediction of total RSS. The process also needs memory for runtime, requests, connection pools, TLS, buffers, thread stacks, and other services. Libraries can add their own overhead; measure real peak memory. Never divide physical RAM by `memory_cost` and treat every slot as usable.

### Concurrency Limiting Example

Suppose a worker receives **2 GiB RAM**, yet after subtracting runtime, DB clients, buffers, and reserve headroom, operations allocates only **512 MiB** for concurrent Argon2id calls. If each call uses 64 MiB, the theoretical cap by memory budget is:

```text
512 MiB / 64 MiB = 8 concurrent KDF computations
```

The number **8 is only a theoretical upper bound**, excluding overhead and CPU; production settings may require fewer. When traffic exceeds capacity:

- Enforce a **cap on concurrent KDF tasks** at the application/worker-pool tier or an equivalent contention-control mechanism.
- Use **queues with finite size and wait time**, avoiding holding connections or pending requests forever.
- Combine **rate limiting** by address/IP, account, or appropriate risk signals; be cautious with single-IP thresholds that penalize many legitimate users behind shared NAT.
- Distinguish overload errors from wrong passwords; never auto-lower the work factor to survive load or return auth success when the KDF fails.
- Monitor CPU pressure, memory pressure, OOM-kills, p95/p99, timeouts, and autoscaling effectiveness.

You cannot solve this problem simply by raising Argon2id's `parallelism`. Parallelism inside a single computation differs from **system-wide concurrent logins**.

## 7. Selecting a Config Through Controlled Measurement Rounds

A practical decision process can follow these steps:

**Step 1 — Pick candidates.** Start from an algorithm supported and recommended in your deployment context, usually Argon2id for new systems. Prepare several configs of increasing cost, noting library version, password encoding, and RAM bounds.

**Step 2 — Measure KDF in isolation.** On a production-equivalent host, measure `hash`, `verify`, and memory usage. If a candidate immediately exceeds budget, discard it before load testing.

**Step 3 — Run representative load tests.** Generate traffic with realistic right/wrong login ratios, password changes, and rehashes, plus controlled bursts. Determine how many concurrent KDF tasks the service sustains.

**Step 4 — Evaluate security and operations together.** Compare candidates by cost per password guess and capacity to serve legitimate traffic. Prefer the config with appropriate guessing resistance **within** established p95/p99 and resource limits.

**Step 5 — Roll out in phases.** Enable the config for a slice of traffic or hosts, watching CPU/RAM, errors, login latency, and rehash volume before expanding. Define abort/rollback thresholds back to an approved config version if instability appears.

**Step 6 — Review periodically.** Regularly reassess hardware, traffic, security guidance, and legacy hash share. A work factor that fits today may become too low in the future.

### Making Decisions When Candidates Involve Trade-Offs

| Observed situation | Adjustment to consider |
| --- | --- |
| Low KDF time, ample spare RAM/CPU, steady load | Consider testing higher memory or pass counts and re-measuring |
| Peak RAM near limit, yet CPU still has headroom | Review memory per verify, concurrency, and worker architecture; do not only raise `m` |
| CPU constantly saturated, growing queues, high p99 | Reduce contention, optimize serving efficiency, scale appropriately; re-evaluate cost per policy |
| Good `p50` but high `p99` on bursts | Inspect queues, CPU steal/throttling, memory, and downstream systems; verify concurrency caps |
| Many old records needing rehash right after launch | Budget for rehash overhead, roll out gradually, limit concurrent rehashes |
| New parameters meet SLO only on a laptop | Do not conclude; re-run on production-equivalent resources and load |

If a config changes post-release, document **why** it changed: SLOs, resource evidence, attack risks, and hash-upgrade plan. This keeps decisions auditable during security reviews.

## 8. Upgrading the Work Factor for Stored Hashes

Every password hash should store enough metadata about algorithm, salt, and cost parameters so the corresponding library version can re-verify it. When the default config increases, older hashes **do not change automatically**. True rehashing can only occur from a **just-entered password that verified successfully**, or when a user resets their password.

```mermaid
flowchart TD
    A[User enters password] --> B[Read existing hash]
    B --> C[Verify per algorithm and parameters stored in hash]
    A --> C
    C --> D{Verification valid?}
    D -->|No| E[Reject login]
    D -->|Yes| F{Needs higher cost or algorithm change?}
    F -->|No| G[Continue login]
    F -->|Yes| H[Create new hash from entered password, fresh salt]
    H --> I[Conditionally update DB matching old hash]
    I --> G
```

### Example of Safe Verification and Rehashing

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Measured and approved on real infrastructure (values below are illustrative).
current_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
)


def verify_and_propose_rehash(
    candidate: str,
    stored_hash: str,
) -> tuple[bool, str | None]:
    try:
        current_hasher.verify(stored_hash, candidate)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    if current_hasher.check_needs_rehash(stored_hash):
        # Password verified; compute new hash with fresh salt.
        return True, current_hasher.hash(candidate)

    return True, None
```

In a real application, if `new_hash` is not `None`, update only if the record still holds the verified old hash:

```sql
UPDATE users
SET password_hash = :new_hash
WHERE id = :user_id
  AND password_hash = :old_hash;
```

Execute via parameterized queries in the DB library and check the affected row count. If zero rows changed, the account may have changed its password in a parallel flow; **do not overwrite the newer record**. In systems using optimistic locking/versioning, record version can replace hash comparison.

**Important limitation:** an Argon2id library's `check_needs_rehash` handles cost/format states recognized by that library. It does not automatically handle migrating from a custom bcrypt/PBKDF2 format to Argon2id. When supporting legacy algorithms, use a **versioned verifier dispatcher**, verify with the exact old algorithm, and create a new Argon2id hash only after password verification succeeds. Records that cannot be verified safely must go through a password reset flow, rather than pretending `Argon2id(old_hash)` is "upgraded."

### Rehashing Also Consumes Resources

Logging in with a legacy hash may require **one old verification and one new hash**. During migration, CPU/RAM costs and latency can rise above normal. Therefore, gather statistics on legacy hash proportions, limit concurrent rehashes, and check SLO impact before rolling out broadly.

If Unicode rules, salt formats, peppers, or library APIs change alongside the work factor, each change needs its own compatibility plan; never assume tweaking one parameter leaves all legacy records verifiable.

## 9. Work Factor and the Real-World Login Flow

Password hashing strength is only one slice of attack resistance. An authentication endpoint running Argon2id can still be abused to drive high load by sending massive request volumes. Therefore:

- **Rate-limit and block online guessing:** track multiple signals beyond IP alone; handle bulk wrong-password bursts and account enumeration.
- **Ensure nonexistent-account verification leaks no info:** design reasonably consistent responses and execution paths without letting attackers force arbitrary unbounded KDF work.
- **Control inputs:** allow Unicode/passphrases per policy while enforcing reasonable byte-length limits with explicit rejection; never silently truncate.
- **Protect stored data:** encrypt backups, apply least privilege for reading hashes, isolate peppers in a secret manager when used; if only a backup leaks, adversaries must not obtain all supplemental secrets.
- **Protect sessions and MFA:** one guessed password must not automatically grant full account takeover, especially for privileged users.
- **Keep secrets out of telemetry:** never log plaintext passwords, peppers, intermediate HMACs, or data sufficient to forge verifiers.

Never arbitrarily lower the work factor **per request** under overload: doing so creates weak, inconsistent hashes and gives attackers a low-cost path. Instead, use concurrency caps, traffic controls, measured capacity, and approved config-change processes.

## 10. Mistakes When Measuring and Tuning

| Mistake | Why is it wrong or risky? | Appropriate practice |
| --- | --- | --- |
| Picking parameters from a blog post without benchmarking | Hardware, load, and RAM budgets differ | Measure on representative environments and save test specs |
| Measuring only the average of a single verify | Misses p95/p99 and burst bottlenecks | Take many samples and run concurrent load tests |
| Mistaking `memory_cost=65536` for 65 KiB | Misreads memory budget and load limits | Use exact KiB units: 65,536 KiB = 64 MiB |
| Adding workers without counting RAM per KDF | Can cause OOMs and login failures | Set concurrency limits from peak RSS and reserve headroom |
| Measuring one config and applying numbers to all algorithms | Costs across bcrypt, PBKDF2, scrypt, and Argon2id are not equivalent | Compare via actual measurements and security goals |
| Using `tracemalloc` and concluding full Argon2id RAM was measured | Native libraries can allocate outside Python's tracker | Measure RSS/peak memory or container metrics |
| Changing work factor and claiming all stored hashes are stronger | Old records still carry old parameters | Rehash after valid verification or password reset |
| Rehashing immediately on failed login | Hashes wrong passwords, wastes resources, and risks corrupting data | Rehash only after `verify` succeeds |
| Auto-lowering cost as load climbs | Produces unstable security policy and weak hashes | Control load and change config through approval |
| Choosing ultra-high cost to make up for common passwords | Still guessed immediately; introduces system DoS risk | Combine strong passwords, salts, proper KDF, rate limiting, and MFA |
| Testing on real accounts or logging benchmark passwords | Leaks secrets beyond test scope | Use synthetic passwords and log metrics only |

## 11. Analytical Exercises

### Scenario A — Enough RAM for One Computation, Not Enough for Bursts

An auth service configures Argon2id at ~64 MiB per call. A container has 256 MiB of RAM left for KDF after subtracting app memory and headroom. The dev team wants 20 concurrent verifications.

**Question:** Is this viable?

**Hint:** Configured memory alone for 20 calls is roughly `20 × 64 = 1,280 MiB`, exceeding 256 MiB. Reduce concurrent calls or revise the budget/architecture, then measure peak memory; 256/64 = 4 is only a theoretical upper bound excluding overhead.

### Scenario B — Good p50, Excessive p99

At light load, `verify` has a p50 around 80 ms. Under high concurrent logins, full-API p99 climbs to several seconds, with timeouts and request queues.

**Question:** Should you immediately conclude "Argon2id is too slow"?

**Hint:** Not yet. Break down KDF time versus queue wait time, inspect CPU throttling, memory, worker pools, DB connections, and MFA. Adjust the work factor only after pinpointing the root cause and re-testing under representative load.

### Scenario C — Raising Cost Yet Forgetting to Rehash

A system upgrades Argon2id from `t=2` to `t=3`, keeping `memory_cost` unchanged. Operations announces all passwords are now protected at the new level.

**Question:** What is inaccurate?

**Hint:** Old records still hold `t=2` in their hash strings. The system must detect hashes needing upgrade and rehash after successful user login or password reset; older backups do not update automatically either.

### Scenario D — Calling One Small Dataset "Standard"

A developer runs 10 `verify` iterations on a laptop and sees a 120 ms average. They use that result to set the cost for a system serving hundreds of concurrent logins on memory-limited containers.

**Question:** What steps are missing?

**Hint:** You need a production-representative environment, sufficient sample count and reliable p95/p99 calculation, peak memory/native RSS measurement, concurrent load, request queues, CPU limits, and full-API testing. A 10-sample average is not enough to decide capacity.

### Scenario E — Secure Password Hashes, Weak User Passwords

An app tuned Argon2id with high cost and unique salts. After a backup leaks, several accounts with very common passwords are compromised.

**Question:** Should you solve this solely by raising `time_cost`?

**Hint:** No. Raising cost can make guessing pricier, yet common passwords can still sit right at the top of candidate lists. Restrict guessable/breached passwords, support password managers or random passphrases, enable MFA, and protect backups.

## 12. Pre-Deployment Tuning Checklist

1. **Gather context:** current algorithm, count/share of legacy hashes, login volume, latency budget, and infrastructure CPU/RAM limits.
2. **Pick candidate configs:** explicitly declare Argon2id `m/t/p`, scrypt `N/r/p`, bcrypt `cost`, or PBKDF2 iterations; never compare parameter numbers directly across algorithms.
3. **Benchmark with dummy data:** warm up, collect multiple `hash()` and `verify()` samples, report p50/p95/p99 with environment and sample size.
4. **Test concurrency:** measure peak RSS, CPU saturation, full-API p95/p99, queues, errors, and burst survivability.
5. **Cross-check threat model:** assume DB or backup exposure; evaluate password guessing cost and user tendency to pick weak passwords.
6. **Decide config with headroom:** avoid exhausting RAM/CPU in best-case conditions; bound KDF tasks and auth load.
7. **Version and upgrade:** store hashes with algorithm/salt/cost, verify legacy records accurately, rehash after valid auth, and update conditionally.
8. **Monitor post-release:** watch login latency, RAM/CPU load, errors, rehash rate, attack patterns, and rollback readiness upon SLO breaches.
9. **Review periodically:** update security guidance, evaluate new hardware, password policies, and future cost increases.

**The work factor is both a security decision and an operational decision.** The metric to optimize is not simply "the longest hash duration possible," but **sufficiently high offline guessing cost within an authentication service that still meets latency, resource, and availability targets**. Measuring on real infrastructure, configuring within budget, bounding concurrent load, and upgrading hashes in a controlled way are the steps to achieve both goals.
