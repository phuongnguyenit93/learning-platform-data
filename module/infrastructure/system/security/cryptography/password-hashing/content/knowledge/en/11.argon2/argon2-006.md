# Benchmarking Argon2: From Single Measurements to Safe Login Configurations

Argon2 is a family of password-based key derivation functions designed to make every password attempt resource-intensive. For new login applications, **Argon2id** is usually the preferred variant because it combines properties of Argon2i and Argon2d to balance resistance against specialized hardware attacks and certain forms of side-channel leakage. However, picking the name `Argon2id` alone is not enough: memory, pass count, and parallelism parameters must be **measured on the actual authentication infrastructure**.

With a configuration that is too light, an attacker who obtains the hash database can test many candidate passwords **offline**. With a configuration that is too heavy, the server spends excessive CPU/RAM on every request, increasing login latency or creating an overload vector. Benchmarking turns the question "what cost should we set?" into a data-driven conclusion, along with the right boundaries for that conclusion.

This lesson focuses on the practical workflow: building an Argon2id configuration matrix, measuring `hash` and `verify`, evaluating p50/p95/p99 and resources, testing under concurrent logins, and planning deployment and legacy hash upgrades.

## 1. What Is a Benchmark Actually Measuring?

In a password hashing system, the two main operations are:

- **`hash(password)`:** runs during registration, password reset/change, or hash upgrades; the library generates a new salt and returns a hash string containing the algorithm and parameters.
- **`verify(stored_hash, candidate)`:** runs during login; the library uses the salt and parameters recorded in the old hash to check the candidate password.

These measurements are performed on the **server side**. Results do not directly prove the guessing speed of an attacker with GPUs, ASICs, or another cluster. They reveal **the cost your own system must pay**, establishing what configuration runs reliably while framing an appropriate level of offline-attack resistance.

| Question | Appropriate measurement | What cannot be inferred from that measurement alone |
| --- | --- | --- |
| How long does creating one hash take? | `hash` latency on synthetic passwords | Overall system login speed |
| How much does one successful verification cost? | `verify` latency with a valid password | Performance when many requests queue simultaneously |
| Does an invalid password take a different path? | `verify` latency with a wrong password and error paths | Account-enumeration resistance of the entire API |
| How much RAM does a configuration need? | RSS/peak memory of the process or container | Exact total RAM solely from parameter `m` |
| Can the API withstand peak hours? | Controlled load test, p95/p99, throughput, errors, queue | Cracking difficulty on an adversary's hardware |
| When raising cost, are old hashes upgraded? | Testing `check_needs_rehash` and DB update logic | That old hashes automatically update after a config change |

**Design point:** you must budget and measure **latency**, **memory**, **CPU**, **concurrent verifications**, and **availability**. The goal is not to make hashing as slow as possible, but to raise guessing cost within limits the system can sustainably serve.

## 2. Understanding Argon2 Variants and Parameters Properly

Three commonly encountered names:

- **Argon2d:** memory access depends on input data, targeting resistance against certain compute accelerations; requires caution in side-channel contexts.
- **Argon2i:** memory access does not depend on secrets by design, addressing a class of side-channel risks.
- **Argon2id:** combines both approaches and is usually the sensible default choice for **password hashing in login applications** when supported by a trusted library.

Do not assume Argon2id is "automatically strong" if configured parameters are very low. The core Argon2id parameters are:

| Parameter | Meaning | Effect when increased |
| --- | --- | --- |
| `memory_cost` or `m` | Configured memory amount in **KiB** | Increases memory per computation and can raise cost for an adversary running many guesses concurrently |
| `time_cost` or `t` | Number of memory passes | Increases work per hash/verify; not a number of seconds |
| `parallelism` or `p` | Number of internal parallel lanes in the algorithm | Affects work scheduling, CPU usage, and latency depending on hardware/library; not equivalent to concurrent requests |
| `hash_len` | Derived output length | Ties to format and application needs; not the primary knob to slow down guessing |
| `salt_len` | Random salt length | Ensures per-hash salt independence; does not replace m/t/p |

An Argon2id string can be encoded in PHC format as an **illustrative structural example only**:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

`m=65536` is **65,536 KiB = 64 MiB**. `t=3` denotes three passes; actual duration varies across machines. `p=1` configures one lane inside the computation and does not restrict the application to a single login request at a time. The algorithm name, version, parameters, and salt are normally stored with the hash output; they do not need to be secret.

**Salt and password entropy remain independent of benchmarking.** Salts must be unique and random per record, generated by the library via a secure random source. A common password can still be guessed among the first few candidates even with Argon2id; good benchmarks do not replace password policies, MFA, or backup encryption.

## 3. Designing a Reproducible Benchmark

Before starting, document the context clearly and keep unintended variables constant:

1. **Environment:** CPU model/architecture, vCPU count and CPU quota, RAM/cgroup or container limits, OS, VM type, and resource sharing level.
2. **Software:** Python version, `argon2-cffi` and native library versions, how workers/servers are started, and thread pool configuration.
3. **Input data:** synthetic test passwords with consistent length and Unicode/UTF-8 rules. Never use real passwords or production DB exports.
4. **Algorithm parameters:** explicitly note Argon2id, `m`, `t`, `p`, salt/hash lengths, and verifier format.
5. **Measurement conditions:** idle vs. under load, concurrent request count, warm-up runs, sample size, and percentile calculation method.
6. **Targets:** a `p95`/`p99` latency target for the login API, RAM/CPU limits, peak throughput, and overload recovery time.

Do not mix results from a CPU-throttled container with results from an unconstrained machine and attribute all differences to Argon2id. CPU frequency scaling, power management, noisy neighbors, and autoscaling also introduce variance; record conditions for every run.

### Building a Candidate Matrix

Start with a few **illustrative configurations to measure**, then adjust to the set permitted by your organization:

| Test ID | `m` (KiB) | `t` | `p` | Observation goal |
| --- | ---: | ---: | ---: | --- |
| A | 19,456 (19 MiB) | 2 | 1 | Lower memory/time baseline for comparison |
| B | 65,536 (64 MiB) | 2 | 1 | Observe impact of raising `m` |
| C | 65,536 (64 MiB) | 3 | 1 | Observe impact of raising `t` with `m` fixed |
| D | 65,536 (64 MiB) | 3 | 2 | Observe impact of `p` on the active machine and quota |

This is **neither a ranking nor a production recommendation**. Every environment has its own memory budget, CPU capacity, and threat model. With this matrix, compare A→B, B→C, and C→D to see which parameter drives each change. Do not increase every parameter at once on initial runs, as it obscures cause and effect.

## 4. Single-Threaded Python Benchmark

This example uses `argon2-cffi`, `time.perf_counter_ns()`, and secrets generated with `secrets`. It measures **hash duration**, **valid verification**, and **invalid verification**, including warm-up and multiple samples. Output contains only configuration and metrics; it never prints passwords, hashes, or salts.

```python
import math
import secrets
import statistics
import time
from dataclasses import dataclass

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError


@dataclass(frozen=True)
class Config:
    m_kib: int
    t: int
    p: int


def percentile_nearest_rank(values: list[float], pct: int) -> float:
    if not values or not 0 < pct <= 100:
        raise ValueError("Invalid percentile input")
    ordered = sorted(values)
    position = math.ceil(pct / 100 * len(ordered)) - 1
    return ordered[position]


def summary_ms(values: list[float]) -> dict[str, float]:
    return {
        "mean_ms": round(statistics.mean(values), 2),
        "p50_ms": round(percentile_nearest_rank(values, 50), 2),
        "p95_ms": round(percentile_nearest_rank(values, 95), 2),
        "p99_ms": round(percentile_nearest_rank(values, 99), 2),
    }


def elapsed_ms(operation) -> float:
    started = time.perf_counter_ns()
    operation()
    return (time.perf_counter_ns() - started) / 1_000_000


def benchmark(config: Config, samples: int = 40) -> dict:
    hasher = PasswordHasher(
        type=Type.ID,  # Explicit Argon2id
        memory_cost=config.m_kib,
        time_cost=config.t,
        parallelism=config.p,
    )
    password = secrets.token_urlsafe(32)
    wrong_password = "wrong:" + password

    # Generate a valid verifier once to measure verify on the same hash.
    verifier = hasher.hash(password)

    # Warm-up operations separately; excluded from metrics.
    for _ in range(3):
        hasher.hash(password)
        assert hasher.verify(verifier, password)
        try:
            hasher.verify(verifier, wrong_password)
        except VerifyMismatchError:
            pass
        else:
            raise AssertionError("Wrong password unexpectedly matched")

    hash_ms = []
    verify_ok_ms = []
    verify_bad_ms = []
    for _ in range(samples):
        # Each hash() call uses a fresh salt generated by the library.
        hash_ms.append(elapsed_ms(lambda: hasher.hash(password)))
        verify_ok_ms.append(
            elapsed_ms(lambda: hasher.verify(verifier, password))
        )

        started = time.perf_counter_ns()
        try:
            hasher.verify(verifier, wrong_password)
        except VerifyMismatchError:
            pass
        else:
            raise AssertionError("Wrong password unexpectedly matched")
        verify_bad_ms.append(
            (time.perf_counter_ns() - started) / 1_000_000
        )

    return {
        "m_kib": config.m_kib,
        "t": config.t,
        "p": config.p,
        "samples": samples,
        "hash": summary_ms(hash_ms),
        "verify_ok": summary_ms(verify_ok_ms),
        "verify_bad": summary_ms(verify_bad_ms),
    }


if __name__ == "__main__":
    # Run in a test environment; increase samples when high confidence is needed.
    configs = [
        Config(m_kib=19456, t=2, p=1),
        Config(m_kib=65536, t=2, p=1),
        Config(m_kib=65536, t=3, p=1),
    ]
    for config in configs:
        print(benchmark(config, samples=40))
```

**Usage:** run on a test host with known resource limits, logging results and environment metadata. When testing multiple configurations back-to-back, watch for thermal/CPU throttling; you can repeat runs in different orders to minimize ordering bias. Never execute benchmark code inside a production request.

**Reading results properly:** `hash` includes generating a new salt and computing the hash; `verify_ok` and `verify_bad` use the salt/cost embedded in `verifier`. The match/mismatch paths may have close latency in the KDF step, but **that alone does not prove the overall API leaks no account-existence signal**. Paths like DB lookup and non-existent account handling must also be tested.

**Statistical limits:** with 40 samples, nearest-rank p99 is nearly the single maximum sample; it is insufficient to assert peak-hour p99. If accurate p99 evaluation is required, collect larger sample counts via load tests, document the percentile method, and report the full measurement conditions.

The sample code intentionally avoids catching `VerificationError` or `HashingError` so infrastructure/library failures are not ignored: unexpected errors must be surfaced clearly in benchmarks, not counted as "valid wrong passwords."

## 5. Measuring Real Memory: Do Not Look Only at `m`

Argon2id has a `memory_cost` parameter, yet **actual container/process memory** includes native libraries, runtime, thread stacks, buffers, DB connections, and much more. The configured value is not an RSS measurement.

Metrics to record:

- **RSS (resident set size)** or peak RSS of the authentication process at the OS level.
- **Container memory and memory pressure**, especially under cgroup/quota limits.
- **CPU utilization and throttling**; a worker seeing many logical cores can still be restricted by a CPU quota.
- **Number of concurrently executing Argon2id calls**, not just total HTTP requests.
- **OOM kills**, timeouts, queue wait time, and KDF execution time.

Do not rely solely on Python's `tracemalloc` to claim you measured total Argon2id RAM: allocations made by native libraries may fall outside Python's full tracking scope. OS tools, container metrics, or APM tools that measure native memory are more appropriate.

### Example Capacity Estimate by RAM

Suppose one Argon2id run uses `m=65536` (64 MiB). If 20 runs execute simultaneously, **just the configured working memory of the computations** is approximately:

```text
20 × 64 MiB = 1,280 MiB ≈ 1.25 GiB
```

This figure excludes overhead and other components. If a container only has 512 MiB of **actual budget reserved for KDF**, the arithmetic limit by configuration is `512 / 64 = 8` concurrent runs; in production, you must leave headroom, so the practical cap may be lower.

With Argon2id, **raising `p` does not equate to free throughput gains**. `p` splits lanes inside each hash; it can change CPU demand and duration, especially on machines with fewer cores or strict quotas. The number of requests a worker handles concurrently must be bounded separately.

## 6. Benchmarking Under Load: Latency, Throughput, and Queuing

Results on an idle process are only a **baseline**. In a real system, login, registration, and rehash requests share CPU and RAM. Under pressure, KDF execution can slow down and requests queue waiting for free workers.

```mermaid
flowchart TD
    A[Login traffic arrives at API] --> B[Rate limiting and input validation]
    B --> C[Bounded queue]
    C --> D[Password verification worker]
    D --> E[Argon2id verify]
    E --> F{Password valid?}
    F -->|Yes| G[Check MFA and create session]
    F -->|No| H[Return generic auth error]
    I[CPU and RAM] -. Capacity limit .-> D
    J[Metrics: KDF p95, API p99, queue, OOM] -. Observe .-> D
```

Run a **controlled load test** with representative account counts, valid/invalid login ratios, and peak traffic. Enforce caps on total requests, duration, load-generating clients, and abort thresholds if the system becomes unstable. Use synthetic accounts in a test environment, never customer passwords.

| Test | What to record |
| --- | --- |
| Single sequential request | Baseline KDF latency, RAM/CPU with minimal contention |
| Steady load near typical traffic | KDF and API p50/p95/p99; CPU/RAM, throughput |
| Peak load within expected bounds | Queue wait, active tasks, timeout/503 rate, memory pressure |
| Bounded short bursts | Admission throttling and latency recovery once the burst ends |
| High rate of invalid attempts | Verification cost and rate-limiter effectiveness, ensuring no unbounded KDF traffic |
| Post-upgrade with many legacy hashes | Double cost when verifying an old hash then rehashing a new one |

### Concurrency Estimation Formula

Under steady traffic, Little's Law provides an estimate:

```text
Average concurrent KDFs ≈
    request rate requiring KDF per second × average KDF duration (seconds)

Hypothetical example: 50 verifies/sec × 0.15 sec ≈ 7.5 concurrent executions
```

This is a **steady-state average estimate**, not a guarantee for peaks or p99. Bursts, queuing, rehash ratios, CPU throttling, and shared resources can substantially increase waiting requests or completion times.

### Why Are Both p95/p99 and Throughput Needed?

In an isolated benchmark, a configuration giving 120 ms for `verify` may appear to meet targets. Under load, if all CPUs saturate and queues grow, API p99 can climb to several seconds even though KDF compute time once scheduled remains roughly unchanged. Adding more workers will not solve insufficient RAM.

For diagnosis, break down at least:

- **Queue wait time before KDF execution starts.**
- **KDF execution time.**
- **Remaining time** for account lookup, MFA checks, session handling, and networking.

From there, decide whether to tune KDF parameters, add resources, cap concurrent tasks, adjust queuing, or fix other bottlenecks. Never assume every login delay comes from the hashing algorithm.

## 7. Interpreting Results and Choosing Parameters

Suppose a team has a predefined budget: login API p95 must stay below an **approved internal threshold**, containers must always preserve RAM headroom, and peak-hour errors must not spike. After load testing, they obtain **hypothetical** results:

| Configuration | Light-load verify p50 | High-load API p95 | Peak RSS/container | Observation |
| --- | ---: | ---: | ---: | --- |
| A: 19 MiB, t=2, p=1 | 35 ms | 220 ms | 0.9 GiB | Lighter, plenty of budget remaining |
| B: 64 MiB, t=2, p=1 | 95 ms | 340 ms | 1.6 GiB | Higher cost while keeping headroom |
| C: 64 MiB, t=3, p=1 | 145 ms | 710 ms | 1.8 GiB | Needs check against API threshold and peak load |
| D: 64 MiB, t=3, p=2 | 125 ms | 860 ms | 1.9 GiB | Faster standalone than C, but worse API tail due to CPU contention |

**All numbers in this table are illustrative scenarios for learning how to read results**, not measured data or configuration recommendations. Case D demonstrates how increasing internal parallelism can help one standalone run while hurting throughput when multiple requests compete for CPU.

The final decision should have a short record covering:

1. Library/algorithm version and tested configuration set.
2. Test environment: CPU, RAM, quotas, concurrency, traffic rate, and valid/invalid login ratio.
3. Results for p50/p95/p99, throughput, peak RAM/CPU, error rates, and queue wait times.
4. Selected configuration, rationale, limitations, and protection level relative to the threat model.
5. Monitoring thresholds, rollout stop criteria, and a review schedule when hardware/load changes.

Do not pick a configuration merely because it had the "fastest" benchmark; nor raise hash time endlessly to compensate for weak passwords. **A viable configuration is one the system sustains reliably while imposing meaningful cost on offline guessing adversaries**.

## 8. Benchmarking the Hash Transition Phase

When changing Argon2id parameters, old hashes **still retain prior m/t/p values**. Verification must use the parameters stored in the hash string, while new hashes use the updated parameters. During migration, a successful login with an old hash can cost **two computations**: verifying the old hash, then computing the new hash.

```mermaid
flowchart TD
    A[User submits password] --> B[Read hash and metadata]
    B --> C[Verify using params stored in old hash]
    A --> C
    C --> D{Match?}
    D -->|No| E[Return auth error]
    D -->|Yes| F{Needs rehash?}
    F -->|No| G[Continue auth/MFA]
    F -->|Yes| H[Rehash from submitted password]
    H --> I[Conditional update keyed on old hash]
    I --> G
```

Python example with `argon2-cffi`:

```python
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError


current_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,
    time_cost=3,
    parallelism=1,
)


def verify_and_rehash_if_needed(
    candidate: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        current_hasher.verify(stored_hash, candidate)
    except (VerificationError, InvalidHashError):
        return False, None

    if current_hasher.check_needs_rehash(stored_hash):
        # Rehash only after the password has been verified valid.
        return True, current_hasher.hash(candidate)
    return True, None
```

If a new hash is returned, persist it with a **conditional update** so it does not overwrite a concurrent password change:

```sql
UPDATE users
SET password_hash = :new_hash
WHERE id = :user_id
  AND password_hash = :old_hash;
```

Placeholders are query parameters and must be bound via a DB API supporting parameterized queries. If 0 rows are updated, the record may have changed; do not overwrite.

**Algorithm transition note:** `check_needs_rehash` does not verify bcrypt, scrypt, or custom PBKDF2 formats. When migrating algorithms, you need record-classification logic and an appropriate verifier for the legacy algorithm; create Argon2id only after successful verification. If safe verification is impossible, use a password reset flow. Do not treat running Argon2id on the old hash string as an equivalent substitute for hashing the original password.

### Measuring Transition Cost Directly in Load Tests

Suppose 30% of successful logins in the first week belong to accounts still holding old hashes. Those logins can trigger an extra new hash computation, raising CPU/RAM usage and latency. Simulate that ratio during rollout benchmarks instead of testing only already-upgraded accounts.

In multi-node deployments, all nodes must understand both old and new hash versions. If a **pepper** or Unicode normalization rule changes at the same time, each record must be verified under its matching preprocessing version and secret; those are separate migrations and are not automatically solved by bumping m/t/p.

## 9. Defense Layers Beyond Benchmarking

A well-benchmarked Argon2id configuration still protects only part of an authentication system:

- **Offline guessing defense:** unique random salts, dedicated algorithm, appropriate cost; DB/backup encryption and access controls to reduce the risk of adversaries obtaining hashes.
- **Online login defense:** multi-signal rate limiting, bounded queuing, preventing arbitrary inputs from triggering unbounded KDF tasks, MFA, and anomaly monitoring.
- **Password data protection:** HTTPS/TLS, never logging passwords, no silent Unicode truncation, no plaintext storage; hash format carrying full metadata for accurate verification.
- **Session and recovery protection:** properly scoped session token lifecycles, single-use time-limited password reset tokens, and anomalous account activity detection.
- **Operational protection:** tracking p95/p99, CPU/RAM, OOMs, timeouts, config changes, attack patterns, and the share of accounts still on legacy hashes.

During overload, never dynamically lower cost per request to "save" the API, as that produces weak hashes or inconsistent policy. Instead, enforce admission control, concurrency limits, controlled errors when overloaded, and scale capacity according to measured plans.

## 10. Common Benchmarking Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Measuring once on a laptop and picking production cost | Unrepresentative of production CPU quota, RAM, load, and library | Use equivalent test infrastructure and multiple runs |
| Measuring only averages, ignoring p95/p99 | Masks queuing delays when queues or CPUs saturate | Collect large samples and measure tail latency under load |
| Using 30 samples and claiming exact p99 | p99 is nearly the single max sample, high noise | Use sufficient sample size and document percentile method |
| Mistaking `m=65536` for 64 KB or 65,536 bytes | Misestimates RAM demand | Read KiB properly: 65,536 KiB = 64 MiB |
| Raising `p` expecting guaranteed throughput gains | Multiple lanes inside one hash can contend with other requests for CPU | Measure under concurrent load and actual quotas |
| Measuring RSS with `tracemalloc` alone | Can miss memory allocated natively by Argon2 | Use OS RSS/peak/container metrics |
| Logging passwords or encoded hashes to inspect | Creates extra sensitive data vulnerable to leakage | Log only sanitized config, durations, and metrics |
| Testing wrong passwords while ignoring all exceptions | Hides library errors, corrupted hashes, or OOMs | Treat only expected mismatch as the valid failure case |
| Changing config and claiming all hashes are now stronger | Old hashes still carry old cost | Rehash after valid verify with a migration plan |
| Maximizing cost without capping concurrency | Can trigger OOM or API denial of service | Measure resources and cap active tasks and queues |
| Picking strong hashing while allowing common passwords | Adversaries can still hit on early guesses | Block common passwords, support password managers, and use MFA |

## 11. Self-Assessment Exercises

### Scenario A — Misreading Units

A developer sees `m=65536,t=3,p=1` and assumes Argon2id only needs 64 KB of RAM. They allow 100 concurrent KDF tasks on a 2 GiB container.

**Suggested answer:** `m` is measured in KiB. Each computation requests 64 MiB, so just the KDF portion for 100 runs is roughly **6.25 GiB**, before overhead. Redesign concurrency limits, measure peak memory, and check container budgets before load testing.

### Scenario B — Fast Standalone Benchmark but High Login p99

Isolated verify time is 100 ms, yet API p99 hits 3 seconds during peak hours. The team considers raising `p` to speed up each hash.

**Suggested answer:** Identify how much time is spent in the KDF versus waiting in queues, DB calls, CPU throttling, or MFA. Raising `p` can cause requests to contend even harder for CPU. Measure throughput, queue depth, and real RAM under load before deciding.

### Scenario C — Changing Cost Does Not Change Old Hashes

The application increases `time_cost` from 2 to 3. Checking the DB shows most hash strings still contain `t=2`.

**Suggested answer:** This is expected: raising the setting only applies when creating new hashes. Use `verify` with the parameters in the stored record, then `check_needs_rehash` and rehash after successful password verification. Inactive accounts need a handling policy or password reset flow.

### Scenario D — Measured Load Does Not Reflect Migration

The team only benchmarked accounts already on the new Argon2id settings, yet post-release 70% of accounts hold old hashes.

**Suggested answer:** Successful logins for legacy accounts may need to verify and then create a new hash, raising real-world load above the benchmark. Simulate the upgrade percentage and re-measure CPU/RAM, p95/p99, errors, and contention limits during migration.

### Scenario E — Benchmarking with Customer Data

Someone proposes pulling 1,000 passwords from production login logs to benchmark "realistic password lengths."

**Suggested answer:** Unacceptable. Passwords must never appear in logs, and using real secrets increases exposure risk. Generate synthetic passwords across policy-allowed lengths and Unicode characteristics, test input encoding behavior, and record only non-secret metrics.

## 12. Practical Checklist Before Locking Parameters

1. **Document the threat model:** assume hashes and salts can leak; evaluate user passwords and compensating controls.
2. **Select Argon2id and a suitable library:** never implement the algorithm yourself; specify m/t/p, version, salt/hash lengths, and UTF-8 handling.
3. **Design a test matrix:** vary parameters deliberately and record hardware/software environment details.
4. **Benchmark hash/verify individually:** synthetic data, warm-up, adequate samples, accurate timers, and clearly stated percentile methodology.
5. **Measure real RAM/CPU:** RSS/peak/container metrics; do not confuse `memory_cost` with total RSS or `parallelism` with request count.
6. **Test under representative load:** end-to-end API p50/p95/p99, queue wait, timeouts/503s, throughput, CPU throttling, and OOMs.
7. **Account for rehash cost:** simulate the legacy hash ratio and logins requiring verify + new hash.
8. **Choose parameters with headroom:** set abort thresholds and concurrency limits so the service remains available during bursts.
9. **Roll out safely:** monitor staged rollouts, persist version/hash metadata, apply conditional DB updates, and prepare a rollback plan.
10. **Re-benchmark periodically:** whenever infrastructure, user volume, libraries/algorithms, or security recommendations change.

A trustworthy Argon2id benchmark must answer **"how much does one hash or verify cost?"** and **"does the authentication service stay stable when many computations occur at once?"** Evaluating latency, resources, and the hash upgrade plan helps select a meaningful work factor against offline guessing while preserving safety and availability for legitimate users.
