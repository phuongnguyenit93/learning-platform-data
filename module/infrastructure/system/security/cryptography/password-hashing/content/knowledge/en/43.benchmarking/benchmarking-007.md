# Interpreting Benchmark Results: Explaining Password KDF Performance

An engineering team tests Argon2id, bcrypt, scrypt, and PBKDF2 on the same server. The results table lists p50, p95, p99, throughput, and RAM usage. One profile has the lowest p50, yet as concurrency increases, p99 spikes and pods approach memory limits. Choosing an algorithm based purely on a single average latency figure can lead to deploying a configuration that fails under real load or weakens offline guessing protection.

**Interpreting benchmark results** is the ability to understand timing, throughput, resource, and error measurements within the context of specific hardware, libraries, KDF parameters, and workloads. The goal is to identify a password-hashing configuration that runs stably within CPU/RAM budgets while still meeting the approved security baseline.

The **Security Cryptography Password Hashing** module teaches secure password storage and verification against offline guessing attacks and distinguishes password hashing from general encryption. The **“Interpreting Benchmark Results”** lesson belongs to the **Benchmarking** chapter and focuses on reading and interpreting benchmark metrics to pick an appropriate Argon2id, bcrypt, scrypt, or PBKDF2 profile.

Core principle: **benchmarks show how a configuration performs under measured conditions; they do not prove the configuration is cryptographically secure**. First establish the security baseline and threat model, then measure latency distributions, throughput, CPU, memory, concurrency, and overload behavior. Never choose a KDF merely because it was fastest in a test.

## 1. What Questions Do Benchmarks Answer?

A password KDF benchmark should help answer:

- How long does **hashing a new password** take?
- How long does **verifying a stored password** take?
- Do correct and wrong passwords exhibit comparable timing within the same profile?
- As concurrent requests increase, how far does throughput scale?
- At what load level do p95/p99 begin rising steeply?
- What are peak RAM per worker and total service RSS?
- Does CPU experience throttling, queue wait, or context switching?
- What are the error, timeout, admission rejection, and OOM rates?
- Which profile meets the latency SLO while preserving the approved work factor?
- Does the system stay stable when login, signup, reset, and rehash compete for resources?

Benchmarks are useful when tied to **concrete decisions**. For example: “With the approved Argon2id profile, how many concurrent verifications can a 2 GiB RAM pod sustain while keeping p99 under budget?” That question is far more actionable than “Is Argon2id faster than bcrypt?”.

## 2. Distinguish Hash, Verify, and Full Login

These three measurements carry distinct meanings:

| Measurement | Work Performed | When Used |
| --- | --- | --- |
| **Hash** | Generate new verifier, create salt, and run KDF | Signup, password change/reset, rehash |
| **Verify** | Read parameters/salt from verifier, run KDF, and compare | Login, step-up authentication |
| **End-to-end login** | Account lookup, rate limit, verify, MFA, session, and response | Evaluating real user experience and service capacity |

Never merge these measurements into a single average. Hash and verify can follow different code paths; end-to-end login is further shaped by databases, networks, KMS, MFA, session stores, and queues.

A successful login may execute:

1. Database lookup.
2. Password verification.
3. Rehash if the verifier needs upgrading.
4. MFA or risk check.
5. Session creation.

If you measure an entire login and call the result “Argon2id latency,” you have conflated multiple stages. Maintain separate spans/metrics for the KDF and a separate end-to-end measurement.

## 3. Latency Metrics to Read

Latency is the time required for an operation to finish. A good benchmark never reports only the mean.

| Metric | Meaning | Question Answered |
| --- | --- | --- |
| **p50 / median** | 50% of requests finish at or below this value | What is the typical experience? |
| **p90** | 90% of requests finish within this time | How much slower are slower requests than the median? |
| **p95** | 95% of requests finish within this time | Does the latency tail fit the SLO? |
| **p99** | 99% of requests finish within this time | Is a slow tail hitting queueing/GC/throttling? |
| **p99.9** | 99.9% of requests finish within this time | Are there severe tail spikes? |
| **Mean** | Total time divided by sample count | Useful for totals, but skewed by outliers |
| **Min / max** | Lowest and highest values | Useful for spotting outliers, not typical UX |

Example:

| Profile | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| Profile A | 120 ms | 145 ms | 170 ms |
| Profile B | 118 ms | 220 ms | 410 ms |

Both profiles have nearly identical medians, yet Profile B has a heavy latency tail. Investigate queueing, CPU throttling, memory pressure, GC, scheduler contention, or environmental jitter before concluding the cause.

### Reading Percentile Gaps

- **Low p50, high p95/p99:** possible contention, queueing, GC, noisy neighbors, or a mixed profile cohort.
- **Both p50 and p99 high:** KDF/profile may be too expensive for the latency budget, or the machine lacks steady resources.
- **Stable p50, rising p99 under concurrency:** sign of saturation or queueing.
- **p99 fluctuates widely between runs:** unstable benchmark environment or insufficient sample size.

There is no universal p99 threshold for every application. SLOs must match the product, threat model, and infrastructure capacity.

## 4. Throughput: How Many KDF Ops Can Be Processed?

Throughput is the number of operations completed per unit time, typically operations per second (ops/s).

\[
\mathrm{Throughput}=
\frac{\mathrm{Completed\ operations}}{\mathrm{Elapsed\ seconds}}
\]

For instance, a worker finishing 300 verifications in 60 seconds:

\[
300/60=5\ \mathrm{ops/s}.
\]

Higher throughput is not automatically better. Check:

- How many workers or KDF operations were running concurrently?
- What were p95/p99 latencies at that throughput?
- Were CPU/RAM approaching their limits?
- What were the timeout/rejection/error rates?
- Did the work factor match the approved security profile?

A configuration can boost throughput by lowering cost, which is not a valid optimization if it weakens verifiers. Throughput comparisons are meaningful only when **the security profile and workload are explicitly defined**.

## 5. Concurrency, Queues, and Saturation Points

Concurrency is the number of operations running simultaneously. For Argon2id and scrypt, concurrency strongly impacts RAM; for bcrypt and PBKDF2, CPU contention usually dominates.

As concurrency increases, three regimes typically appear:

1. **Under-utilized:** spare CPU/RAM remain; adding concurrency raises throughput.
2. **Efficient operating range:** resources are well utilized while latency remains inside SLO.
3. **Saturation/overload:** queue wait and p95/p99 climb rapidly; throughput stops rising and may even drop from contention.

```mermaid
flowchart LR
    A[Low concurrency] --> B[Efficient range]
    B --> C[Saturation]
    C --> D[Overload]
    A1[Low throughput, low latency] --- A
    B1[Throughput rises, p99 controlled] --- B
    C1[Queue and tail latency rise] --- C
    D1[Timeouts, rejects, resource pressure] --- D
```

### Look Beyond Peak Throughput

The best operating point usually sits **before the saturation zone**, where throughput is high yet p95/p99 and error rates remain inside SLO. Picking the exact maximum-throughput point leaves no headroom to absorb traffic spikes.

### Little’s Law

In a stable system:

\[
L=\lambda W
\]

Where:

- \(L\): average number of requests inside the system.
- \(\lambda\): average throughput (requests/second).
- \(W\): average time a request spends inside the system (seconds).

If throughput is 20 req/s and average time in system is 0.25 s, roughly 5 requests are being processed or queued on average. This is an aggregate relationship and does not tell you active KDFs vs. queue wait separately; measure each component independently.

## 6. Reading CPU and RAM

### CPU

Monitor:

- Overall and per-container/process CPU utilization.
- CPU throttling from cgroup quotas.
- Run queue and context switching.
- CPU time per verify/hash.
- Worker utilization and queue wait.

bcrypt and PBKDF2 are typically CPU-intensive. Under tight CPU quotas, KDF duration can increase even when algorithm settings are unchanged. Always benchmark on the exact CPU class, core count, and quota planned for production.

### RAM

Monitor:

- Process and container RSS/working set.
- Peak memory while a KDF executes.
- Memory pressure, page faults, and swap.
- OOM kills/restarts.
- Number of concurrent memory-hard KDFs running.
- Memory remaining for runtime, DB pools, TLS, caches, and telemetry.

Argon2id and scrypt are memory-hard by design. Do not treat configured memory cost as exact total RSS; allocators, implementations, parallelism, and auxiliary buffers add overhead.

### Rough Estimate for Argon2id

Suppose an illustrative profile has a 64 MiB memory cost per KDF. With 8 concurrent operations:

\[
8\times64\ \mathrm{MiB}=512\ \mathrm{MiB}.
\]

This is only the approximate KDF memory cost. Pods still require RAM for runtime, stacks, requests, DB connections, telemetry, and headroom. Use load tests to measure actual peak RSS.

### Rough Estimate for scrypt

ROMix memory is commonly estimated as:

\[
M\approx128Nr\ \mathrm{bytes}
\]

for one calculation, excluding implementation overhead. Verify max memory limits and library profiles; parameter `p` also affects total work/parallelism.

## 7. Do Not Compare Parameters Directly Across Algorithms

Argon2id, bcrypt, scrypt, and PBKDF2 use different parameters:

| KDF | Common Parameters | Dominant Resource |
| --- | --- | --- |
| **Argon2id** | memory cost `m`, time cost `t`, parallelism `p` | RAM and CPU |
| **bcrypt** | cost/work factor | CPU |
| **scrypt** | `N`, `r`, `p` | RAM and CPU |
| **PBKDF2** | iteration count, PRF/hash, output length | CPU |

You cannot claim “Argon2id cost 3 equals bcrypt cost 12” or “600,000 PBKDF2 rounds equal scrypt `N=2^15`.” The numbers do not share units and do not represent equal attack resistance.

To compare fairly:

1. Identify approved security profiles for each algorithm.
2. Benchmark on identical hardware/runtime and workload.
3. Measure hash and verify separately.
4. Measure latency distributions, throughput, CPU, peak RSS, and concurrency.
5. Determine which profiles operate within the SLO and resource budget.
6. Assess the security baseline independently of speed.

If a profile misses the SLO, first examine capacity, concurrency, hardware, and implementation. Never unilaterally cut cost just to make a benchmark table look good.

## 8. Reading Argon2id Results

Argon2id is commonly preferred for new password hashing when library and environment support exist. It combines GPU/ASIC-resistant memory-hard hashing with Argon2id's hybrid design.

Key parameters:

- **m (memory cost):** memory used per calculation, typically expressed in KiB.
- **t (time cost):** number of passes/time cost.
- **p (parallelism):** number of parallel processing lanes.
- **Salt:** unique random salt per verifier.
- **Output length:** length of derived KDF output.

When interpreting results:

- Higher memory cost increases RAM requirements and can increase latency.
- Higher time cost generally increases computation time.
- Parallelism changes CPU/lane usage and can shift latency/RSS depending on implementation.
- Increasing request concurrency differs from increasing `p` in one KDF call.
- Identical `m/t/p` across different libraries, versions, CPUs, and memory bandwidths can yield different numbers.

An Argon2id benchmark must record the full profile, library version, build/native backend, CPU, RAM, container quota, concurrency, and peak RSS. Never write “Argon2id: 100 ms” without parameters.

## 9. Reading bcrypt Results

bcrypt scales cost exponentially; incrementing cost by 1 roughly doubles the round count. Latency can therefore grow quickly as cost rises.

When reading results:

- Record exact cost and implementation/version.
- Measure CPU time and wall-clock latency.
- Watch for CPU throttling across multiple workers.
- Check the 72-byte input limit of traditional bcrypt implementations.
- Preserve legacy password-input semantics during migration.

bcrypt is not a memory-hard KDF like Argon2id/scrypt. Higher throughput on a given machine does not imply equivalent GPU/ASIC resistance.

## 10. Reading scrypt Results

scrypt uses ROMix to raise memory cost, governed by key parameters:

- **N:** cost parameter, typically a power of 2.
- **r:** block size parameter.
- **p:** parallelization parameter.
- **dkLen:** output length.

When reading results:

- Record `N/r/p/dkLen` and max memory limits.
- Track peak RSS as concurrency rises.
- Inspect CPU and memory bandwidth.
- Check whether the library rejects profiles exceeding resource caps.
- Do not benchmark only a single isolated run; test concurrent requests.

A scrypt profile with low single-request latency but high memory peak may not fit multi-worker pods. Examine total RAM and p99 under concurrency.

## 11. Reading PBKDF2 Results

PBKDF2 iterates a PRF for many rounds. Details to record:

- PRF/hash function, e.g., HMAC-SHA-256.
- Iteration count.
- Salt length.
- Output length.
- Implementation/library version.
- CPU model/quota and concurrency.

PBKDF2 is more CPU-bound than memory-hard. Consequently, p95/p99 can spike sharply when workers contend for CPU or containers hit throttling. When benchmarking PBKDF2, measure CPU time, wall-clock latency, and throughput at realistic concurrency.

PBKDF2 may be required by compliance standards or platform constraints. Fast benchmarks are not a reason to pick PBKDF2 over Argon2id when threat model and policy favor a memory-hard KDF.

## 12. Hypothetical Results Table Example

The table below shows **synthetic figures strictly for illustrating interpretation**—not real measurements, not parameter recommendations, and not proof of equivalent security across profiles.

Suppose one staging host, one worker, verifies a pre-generated verifier:

| Illustrative Profile | p50 | p95 | p99 | Approx. Throughput | Peak RSS per Process |
| --- | ---: | ---: | ---: | ---: | ---: |
| Argon2id m=64 MiB, t=3, p=1 | 145 ms | 172 ms | 195 ms | 6.8 ops/s | 78 MiB |
| bcrypt cost=12 | 210 ms | 235 ms | 260 ms | 4.7 ops/s | 9 MiB |
| scrypt N=2^15, r=8, p=1 | 125 ms | 158 ms | 184 ms | 8.0 ops/s | 46 MiB |
| PBKDF2-HMAC-SHA-256, 600,000 rounds | 82 ms | 96 ms | 110 ms | 12.0 ops/s | 4 MiB |

### Proper Interpretation

1. In these illustrative profiles, PBKDF2 has the lowest latency and highest single-worker throughput.
2. Argon2id has a larger memory footprint than PBKDF2/bcrypt; concurrency will be RAM-bounded.
3. scrypt also has a notable memory footprint.
4. bcrypt has higher latency at this illustrative cost, with low RAM.
5. **You cannot conclude PBKDF2 is safer or preferable merely because it is faster.** Profiles differ in security baseline and resistance to parallel attacks.
6. Benchmark at target concurrency, load mix, and production-like hardware before choosing.

### Reading a Concurrent Load Table

Suppose the same profiles are measured at concurrency 8. If Argon2id p99 climbs from 195 ms to 900 ms while RSS approaches the memory limit, the issue may be memory contention/queueing. If PBKDF2 p99 spikes alongside CPU throttling, the bottleneck is likely CPU. If throughput stalls despite increasing concurrency, the system is nearing saturation.

Confirm these hypotheses with CPU/RSS/queue metrics rather than guessing from latency alone.

## 13. Designing Fair Benchmarks

A trustworthy benchmark holds comparison conditions consistent:

1. **Identical hardware:** CPU model, core count, RAM speed, architecture.
2. **Identical environment:** OS, kernel, container runtime, cgroup CPU/memory quotas.
3. **Record library versions:** packages, native backends, compiler/build options.
4. **Separate hash and verify:** never combine the two operations.
5. **Pre-prepare fixtures:** pre-generate verifiers/salts when measuring verify.
6. **Warm-up:** pre-run to stabilize runtime, caches, and native code.
7. **Multiple batches:** never rely on a single run.
8. **Randomize order:** avoid one algorithm always running first or last.
9. **Measure identical concurrency:** from 1 worker up to expected production range.
10. **Record errors and rejects:** never strip timed-out requests from reports.
11. **Monitor resources:** CPU, throttling, RSS, memory pressure, and queues.
12. **Save configuration:** profile, input encoding, output length, and policy version.

Never compare laptop measurements to production server measurements to conclude which algorithm is faster. CPU frequencies, memory bandwidth, and quotas can invert relative rankings.

## 14. Warm-Up, Randomization, and Repetitions

### Warm-Up

Warm-up dampens effects from:

- Cold starts and module loading.
- JIT/runtime initialization if present.
- Database connection pools and caches.
- Initial page faults or first-time memory allocations.
- CPU frequency scaling.

Exclude warm-up runs from the main dataset, while still recording the warm-up count and method.

### Randomization

Running all Argon2id tests first, then bcrypt, then scrypt, then PBKDF2 can bias results via CPU thermals, cache state, background processes, or throttling. Randomize execution order or run each profile in controlled independent batches.

### Repetitions

Run multiple independent batches and report median and spread across batches. If batches diverge substantially, investigate the environment rather than averaging away an underlying issue.

### Confidence Intervals and Percentile Reliability

Sample percentiles still carry sampling error. With 200 samples, p99 effectively hinges on a couple of slowest observations; it is not a stable estimator for production tails. Evaluating p99/p99.9 requires larger sample counts, multiple batches, and sampling aligned with offered load.

- Report sample count and batch count beside each percentile.
- Use bootstrap confidence intervals or appropriate statistical methods to show uncertainty.
- Choose the quantile method up front; tools interpolate percentiles differently.
- Do not interpret “no significant difference found” as “both profiles are equal.” Small sample sizes or high noise can deprive measurements of statistical power.
- If confidence intervals are wide or batches disagree, conclude the data is insufficient and re-measure.

## 15. Open-Loop vs. Closed-Loop Load Tests

These two load-testing models yield very different behaviors:

| Model | Load Generation | Advantage | Risk |
| --- | --- | --- | --- |
| **Closed-loop** | Client sends next request after previous finishes | Easy to drive a fixed concurrent client count | When server slows, clients slow down; can mask overload |
| **Open-loop** | Client emits requests at scheduled rate regardless of prior completion | Reflects offered load and queue growth | Can overwhelm capacity; needs safety limits |

Closed-loop fits evaluating a fixed pool of concurrent users. Open-loop tests whether the service sustains an expected arrival rate.

### Coordinated Omission

A load generator that waits for each request to finish before sending the next fails to capture the time requests would have queued when the server saturates. This phenomenon is commonly known as coordinated omission.

When evaluating p99, verify whether the load generator accounts for scheduled arrival times or only actual send-to-receive times. Use tools capable of measuring latency relative to offered load and check their documentation.

Never run open-loop load tests on production without approval, load caps, and a stop plan.

## 16. Python: Verify Benchmark for Four KDFs

The example below illustrates measuring **verify latency** using pre-generated synthetic fixtures. Parameters are test profiles merely demonstrating how to record configuration—not a security baseline or deployment recommendation.

Install the required packages in your benchmark environment: `argon2-cffi` and `bcrypt`; scrypt/PBKDF2 use Python’s `hashlib`.

```python
import hashlib
import hmac
import random
import secrets
import statistics
import time

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError


PASSWORD = "synthetic-benchmark-password"
WRONG_PASSWORD = "synthetic-wrong-password"
SAMPLES_PER_CASE = 200
WARMUP_PER_CASE = 10

# Profiles for measurement example only. Replace with profiles approved
# by security review and benchmarked on target hardware.
argon = PasswordHasher(
    memory_cost=65536,  # KiB
    time_cost=3,
    parallelism=1,
)
argon_verifier = argon.hash(PASSWORD)

bcrypt_salt = bcrypt.gensalt(rounds=12)
bcrypt_verifier = bcrypt.hashpw(
    PASSWORD.encode("utf-8"),
    bcrypt_salt,
)

scrypt_salt = secrets.token_bytes(16)
scrypt_params = {
    "n": 2**15,
    "r": 8,
    "p": 1,
    "dklen": 32,
    "maxmem": 128 * 1024 * 1024,
}
scrypt_verifier = hashlib.scrypt(
    PASSWORD.encode("utf-8"),
    salt=scrypt_salt,
    **scrypt_params,
)

pbkdf2_salt = secrets.token_bytes(16)
pbkdf2_iterations = 600_000
pbkdf2_verifier = hashlib.pbkdf2_hmac(
    "sha256",
    PASSWORD.encode("utf-8"),
    pbkdf2_salt,
    pbkdf2_iterations,
    dklen=32,
)


def verify_argon(candidate):
    try:
        return argon.verify(argon_verifier, candidate)
    except VerifyMismatchError:
        return False


def verify_bcrypt(candidate):
    return bcrypt.checkpw(
        candidate.encode("utf-8"),
        bcrypt_verifier,
    )


def verify_scrypt(candidate):
    derived = hashlib.scrypt(
        candidate.encode("utf-8"),
        salt=scrypt_salt,
        **scrypt_params,
    )
    return hmac.compare_digest(derived, scrypt_verifier)


def verify_pbkdf2(candidate):
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        candidate.encode("utf-8"),
        pbkdf2_salt,
        pbkdf2_iterations,
        dklen=32,
    )
    return hmac.compare_digest(derived, pbkdf2_verifier)


verifiers = {
    "argon2id": verify_argon,
    "bcrypt": verify_bcrypt,
    "scrypt": verify_scrypt,
    "pbkdf2": verify_pbkdf2,
}


def percentile(values, q):
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1,
                       round((len(ordered) - 1) * q)))
    return ordered[index]


def summarize_ms(values):
    total_seconds = sum(values) / 1000
    return {
        "samples": len(values),
        "p50_ms": round(statistics.median(values), 3),
        "p95_ms": round(percentile(values, 0.95), 3),
        "p99_ms": round(percentile(values, 0.99), 3),
        "sequential_ops_per_second": round(
            len(values) / total_seconds, 2
        ),
    }


cases = {}
for name, verify in verifiers.items():
    cases[name + "_match"] = (verify, PASSWORD)
    cases[name + "_mismatch"] = (verify, WRONG_PASSWORD)

# Warm-up each case separately.
for verify, candidate in cases.values():
    for _ in range(WARMUP_PER_CASE):
        verify(candidate)

measurements = {name: [] for name in cases}
schedule = [
    name
    for name in cases
    for _ in range(SAMPLES_PER_CASE)
]
random.shuffle(schedule)

for name in schedule:
    verify, candidate = cases[name]
    started = time.perf_counter_ns()
    verify(candidate)
    elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
    measurements[name].append(elapsed_ms)

for name, values in measurements.items():
    print(name, summarize_ms(values))
```

### Example Limitations

- Runs sequentially in one process; does not measure concurrency, queues, or end-to-end login.
- 200 samples per case merely demonstrates harness execution; p99 from this sample size is not stable enough for production approval.
- Does not measure peak RSS; use OS/container tools to record actual memory.
- Does not measure CPU throttling or native worker utilization.
- Profiles are not security-equivalent; never rank cryptographic strength by throughput.
- Every verification uses the same verifier fixture; hash creation requires a separate benchmark.
- Uses synthetic passwords; never use real credentials.
- Production systems must validate format/cost allowlists before invoking KDFs and enforce admission control.

Valid and invalid passwords are recorded separately to reveal whether an API has differing timing branches. If a library raises an exception on mismatch, the benchmark must include exception-handling overhead because that is the real application path.

## 17. Measure Hash Creation Separately

Hash creation typically generates a fresh salt every time. Do not benchmark by generating one verifier and repeating a loop that fails to mirror real execution.

When measuring hash creation:

- Generate synthetic passwords in RAM.
- Use the library's random salt generation API.
- Do not reuse a fixed salt across fixtures.
- Measure verifier creation duration separately.
- Monitor peak RSS and allocations.
- Ensure outputs are consumed so compilers/runtimes do not optimize work away (in low-level benchmarks).
- Never print full verifiers to logs or reports.

Hash creation occurs during signup, password change/reset, and rehashing. In a login involving rehash, the system may run verify followed by a new hash; measure both operations separately to see which drives latency.

## 18. Service-Level Benchmarking

A library microbenchmark does not capture the full service. End-to-end benchmarks should include:

- Production-like API gateway/TLS path.
- Database lookup and connection pool.
- Realistic credential formats by cohort.
- Rate limiter/admission controller.
- KDF worker pool.
- Pepper/KMS if used.
- MFA and session store per flow.
- Telemetry/audit pipeline.

Instrument spans to isolate:

| Span | Metrics |
| --- | --- |
| `auth.rate_limit` | Decision latency, reject count |
| `auth.credential.lookup` | DB latency, pool wait |
| `auth.password.verify` | KDF wall time, scheme/profile |
| `auth.password.rehash` | Hash creation time, CAS result |
| `auth.mfa` | Provider latency, timeouts |
| `auth.session.issue` | Session store latency |
| `http.server` | End-to-end latency, status |

Never record passwords, verifiers, peppers, tokens, or PII in span attributes. Metric labels must only use low-cardinality enums/profile buckets.

## 19. Reading Results Under Concurrency

A results table should record at least:

| Concurrency | Throughput | p50 | p95 | p99 | CPU | Peak RSS | Errors/rejects |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | ... | ... | ... | ... | ... | ... | ... |
| 2 | ... | ... | ... | ... | ... | ... | ... |
| 4 | ... | ... | ... | ... | ... | ... | ... |
| 8 | ... | ... | ... | ... | ... | ... | ... |
| 16 | ... | ... | ... | ... | ... | ... | ... |

Read the table in sequence:

1. Does throughput increase as concurrency rises?
2. At what level does throughput begin to plateau?
3. From which concurrency level do p95/p99 climb sharply?
4. Does CPU or RAM hit its threshold first?
5. Are there admission rejections, queue waits, timeouts, or OOMs?
6. Where does safe concurrency sit before saturation?
7. Is there enough headroom for traffic spikes and other tasks?

If throughput doubles while p99 increases 10x, that operating point may violate the SLO. If CPU is low while RAM nears exhaustion, a memory-hard KDF is likely RAM-concurrency-limited rather than CPU-limited.

## 20. Separate Service Time and Queue Time

End-to-end latency can be decomposed as:

\[
T_{\mathrm{total}}=
T_{\mathrm{queue}}+
T_{\mathrm{KDF}}+
T_{\mathrm{other}}.
\]

Where:

- \(T_{\mathrm{queue}}\): waiting for a slot/worker/connection.
- \(T_{\mathrm{KDF}}\): KDF execution duration.
- \(T_{\mathrm{other}}\): lookup, serialization, network, and other steps.

A KDF may take 150 ms in isolation while a request takes 900 ms when the pool is saturated. Measuring only end-to-end could mislead you into thinking the KDF itself slowed down. Always measure queue wait and service time separately.

Similarly, if the database connection pool is exhausted, requests may stall prior to reaching KDF. Add explicit spans to distinguish them.

## 21. Evaluating Profiles Against SLOs and Security Baselines

Profile selection must follow two constraints:

1. **Security baseline:** algorithm and work factor satisfy approved security policy.
2. **Operational envelope:** latency, throughput, CPU, RAM, and concurrency fit infrastructure/SLO.

If a profile meets the SLO yet falls below the security baseline, it must not be chosen merely for speed. If a profile satisfies the security baseline yet misses the SLO, you can:

- Add CPU/RAM or memory bandwidth.
- Optimize native libraries/runtimes and deployment settings.
- Tune concurrency and admission control.
- Separate pools for login, signup/reset, and rehash.
- Scale out in a controlled manner if global capacity allows.
- Trim non-essential telemetry overhead.
- Negotiate more suitable SLO/UX expectations after product review.

Every work-factor change requires security review and versioning. Never adjust parameters dynamically based on request load at runtime.

## 22. Reading Benchmarks with Multiple Verifier Types

During migration, the database may contain:

- Current Argon2id profile.
- Older bcrypt cost.
- Older scrypt profile.
- Legacy PBKDF2 iteration count.

End-to-end login latency will be a mixture across cohorts. Viewing only aggregate latency can let newer accounts mask a slow legacy cohort.

Analyze by:

- Scheme bucket.
- Policy/profile version.
- Hash verify latency.
- Rehash attempted/succeeded/skipped.
- CAS conflicts.
- Errors/unavailable.

Never attach account IDs, emails, or full verifiers to metric labels. To shrink profile sprawl, use rehash-on-login after valid verification and set deprecation deadlines for legacy schemes. Dormant accounts may require recovery/reset; a modern verifier cannot be derived from an old hash without a candidate password.

## 23. Common Mistakes When Interpreting Benchmarks

| Mistake | Why Is It Wrong? | Fix |
| --- | --- | --- |
| Picking the KDF with the lowest mean | Mean hides tail latency and ignores security | Read p50/p95/p99 and baseline |
| Comparing parameters directly across algorithms | Cost parameters have different units/semantics | Compare reviewed profiles on identical workloads |
| Measuring only a single request | Misses variance and contention | Warm-up, multiple batches, randomized order |
| Measuring only hash creation | Logins mainly perform verify | Measure hash, verify, and end-to-end separately |
| Measuring only single verify | Misses saturation | Step concurrency up incrementally |
| Dropping timeouts/rejects from results | Inflates apparent throughput | Record all errors, rejects, and timeouts |
| Omitting CPU quota | Results are irreproducible | Record hardware/cgroup/runtime |
| Recording only configured memory cost | Hides real peak RSS | Measure RSS and memory pressure |
| Using a laptop to predict production | Different hardware and quotas | Benchmark on target infrastructure |
| Using closed-loop alone | Can mask offered load and coordinated omission | Supplement with bounded open-loop tests |
| Failing to isolate queue time | Misattributes latency root cause | Measure queue and KDF service time separately |
| Treating high throughput as secure | May stem from weaker work factors | Hold the security baseline fixed |
| Skipping match vs. mismatch checks | Can mask timing branches | Measure both match and mismatch |
| Mixing legacy cohorts | Aggregate masks individual profiles | Stratify by scheme/version |
| Ignoring rehash | Successful logins can run a second KDF | Measure rehash separately and end-to-end |
| Benchmarking on a noisy service | Unexplained jitter in results | Isolate, warm up, repeat |
| Looking only at CPU | Argon2id/scrypt can be RAM-limited | Measure CPU and memory together |
| Optimizing by lowering runtime cost | Weakens verifiers and creates inconsistent profiles | Approved policy changes only, never adaptive downgrades |

## 24. Benchmark Report Template

A report can use this structure:

| Field | Required Content |
| --- | --- |
| Objective | Decision supported: profile selection, capacity, or regression |
| Environment | CPU, cores, RAM, OS/kernel, container quota, region |
| Runtime | Language, versions, native backend, and libraries |
| KDF profile | Algorithm, full parameters, salt/output format |
| Operation | Hash, verify match, verify mismatch, or end-to-end |
| Workload | Synthetic inputs, request mix, account cohorts |
| Load model | Closed/open-loop, arrival rate, concurrency |
| Method | Warm-up, sample count, batch count, randomization, quantile method |
| Latency | p50, p90, p95, p99, p99.9, mean |
| Statistical confidence | Confidence intervals, spread across batches, sample limits |
| Throughput | Completed ops/s and offered load |
| Resources | CPU, throttling, peak RSS, memory pressure |
| Stability | Errors, rejects, timeouts, OOM, retries |
| Interpretation | Bottlenecks, saturation point, trade-offs |
| Decision | Pass/fail against SLO and security baseline |
| Limitations | Environment differences, non-equivalent profiles, insufficient samples |

Never include passwords, full verifiers, salts, peppers, session tokens, or account PII in reports. Use synthetic fixtures and profile identifiers.

## 25. Benchmark Test Matrix

| Test Case | Metrics to Read | Expectation |
| --- | --- | --- |
| Hash Argon2id | Latency, RSS, CPU | Verifier created within resource budget |
| Verify Argon2id match/mismatch | p50/p95/p99 | No abnormal comparison branches |
| Hash/verify bcrypt | Latency, CPU, cost | Accurate cost and input semantics recorded |
| Hash/verify scrypt | RSS, CPU, N/r/p | Within memory cap |
| Hash/verify PBKDF2 | CPU, iterations, latency | Accurate PRF and iteration count recorded |
| Concurrency 1 | Service time, throughput | Single-worker baseline |
| Increasing concurrency | Throughput, p99, RSS | Saturation point identified |
| Full queue | Queue wait, reject rate | Bounded queue/admission works |
| CPU throttling | CPU time, p95/p99 | Quota bottleneck detected |
| Memory pressure | RSS, OOM, swap | Stays within resource limits |
| Hash vs. verify | Two separate latency distributions | Operations not conflated |
| End-to-end login | Span durations, p95/p99 | DB/KDF/MFA/session isolated |
| Rehash-on-login | Verify + hash + CAS | Cost of second KDF quantified |
| Legacy cohorts | Scheme/profile buckets | Slow or failing groups not masked |
| Open-loop load | Offered/completed rate, queue | Overload and coordinated omission exposed |
| Closed-loop load | Concurrent clients, latency | User concurrency evaluated |
| Timeouts/errors | Error rate and latency | Failed samples not dropped |
| Multiple batches | Spread/CI | Results reproducible |
| Release regression | Baseline comparison | Abnormal regressions caught |
| Failover/scale-out | Capacity, downstream latency | Global budget respected |

## 26. Self-Assessment Scenarios

### Scenario A — Good p50, Poor p99

Profile A has p50 100 ms and p99 900 ms. Profile B has p50 125 ms and p99 180 ms.

**Question:** Which profile should be investigated first?

**Answer hint:** Profile A has severe tail latency despite a better median. Check queues, CPU throttling, memory pressure, and outliers. If the SLO targets p99, Profile B may be preferable despite a slower p50.

### Scenario B — PBKDF2 Has Highest Throughput

PBKDF2 hits 12 ops/s while Argon2id hits 6 ops/s in a single-worker benchmark.

**Question:** Can you conclude PBKDF2 is better?

**Answer hint:** No. The profiles do not prove equivalent attack resistance; evaluate the security baseline, hardware, concurrency, memory/CPU, and workload. Throughput is strictly an operational metric.

### Scenario C — Argon2id OOMs at Higher Concurrency

Single-worker latency looks good, but 16 workers trigger pod OOM.

**Question:** Should you reduce memory cost immediately?

**Answer hint:** No. Measure peak RSS, calculate RAM budget/headroom, cap concurrency, add admission control, and scale capacity. Change work factors only through a policy review.

### Scenario D — Fast Verify, Slow Login

KDF verify p50 is 140 ms, while end-to-end login p50 is 600 ms.

**Question:** Where is the bottleneck?

**Answer hint:** You cannot tell from these two numbers alone. Measure DB lookup, queue wait, KMS, MFA, session store, and networking separately; decompose total latency.

### Scenario E — Omitting Timeouts from the Table

A benchmark sends 1,000 requests with 100 timeouts, yet the report averages only the 900 successful requests.

**Question:** Is the report trustworthy?

**Answer hint:** No. It hides a 10% failure rate and makes throughput/latency look artificially good. Reports must record offered load, completed requests, rejects, timeouts, and error rates.

### Scenario F — Comparing Laptop to Production

A laptop runs PBKDF2 faster than Argon2id, whereas the production server has different memory bandwidth and a tight CPU quota.

**Question:** Can you select the algorithm from laptop results?

**Answer hint:** No. Benchmark on production-like hardware/runtime and quotas; document the environment and repeat runs.

### Scenario G — Forgotten Rehash

Legacy login verify takes 100 ms, while rehashing adds 150 ms. The team reports only verify latency.

**Question:** What is missing from the report?

**Answer hint:** Rehash cost and end-to-end login impact. Measure verify, hash creation, CAS update, and rehash frequency separately.

### Scenario H — Closed-Loop Masks Overload

The load generator sends the next request only after the previous response finishes. As the server slows down, offered load drops automatically.

**Question:** What needs to be added?

**Answer hint:** A bounded open-loop test to verify the projected arrival rate, recording offered/completed rates and avoiding coordinated omission.

## 27. Checklist for Reading and Approving Benchmarks

1. **Clear objective:** does the benchmark inform profile selection, capacity, or regression?
2. **Fixed security baseline:** which profiles were pre-approved before measuring?
3. **Exact operations:** hash, verify match, verify mismatch, and end-to-end measured separately.
4. **Complete profile:** algorithm, cost, salt/output, library version.
5. **Complete environment:** CPU, cores, RAM, OS, container quota, and region.
6. **Latency distribution:** p50, p90, p95, p99, and p99.9 when needed.
7. **Throughput:** completed ops/s and offered load.
8. **Concurrency:** measured from low load to saturation, not just one point.
9. **Queue/service time:** waiting time separated from KDF time.
10. **CPU:** utilization, throttling, and worker utilization.
11. **Memory:** peak RSS, memory pressure, swap, and OOM.
12. **Error accounting:** timeouts, rejections, mismatches, and unavailable errors tracked separately.
13. **Methodology:** warm-up, randomization, multiple batches, and monotonic clocks.
14. **Load model:** open-loop/closed-loop and coordinated omission accounted for.
15. **Realistic workload:** proportions of login, reset, signup, rehash, and legacy cohorts.
16. **Proper comparison:** no direct comparison of cost parameters across different algorithms.
17. **No downgrades:** never select a weaker profile solely to meet latency targets.
18. **Reproducibility:** report contains versions/config and scope limitations.
19. **Data protection:** synthetic passwords only; no verifiers/secrets emitted.
20. **Evidence-based decision:** satisfies security baseline, SLO, and resource budget.

**Interpreting benchmark results means reading the full latency distribution, throughput, concurrency, CPU, RAM, and errors within the proper workload context.** Measure hash, verify, and end-to-end login separately; examine p95/p99 alongside the saturation point; distinguish queue wait from KDF service time; and compare Argon2id, bcrypt, scrypt, and PBKDF2 under security-reviewed profiles. A profile is suitable only when it satisfies both the security baseline and the operational envelope. Benchmarks guide deployment choices and capacity planning; they are never an excuse to cut work factors or bypass cryptographic evaluation.
