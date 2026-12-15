# Algorithm Benchmarking: Measuring Password KDF Performance to Choose a Secure Configuration

## 1. What Questions Does Benchmarking Answer?

In the **Benchmarking** chapter, the **"Algorithm Benchmarking"** lesson guides you through measuring and comparing password hashing algorithms to choose a configuration that both resists offline guessing attacks and meets the operational capacity of the authentication service.

The more resource-intensive a password KDF is, the more expensive each offline password-guessing attempt becomes for an attacker. However, that same cost is also incurred when legitimate users log in. If the configuration is too light, verifiers are easier to guess; if the configuration exceeds system capacity, login can suffer increased latency, queueing, RAM exhaustion, or exploitation causing denial of service.

Benchmarking must therefore simultaneously answer:

- How long does a single hash or verify operation take?
- How do p50, p95, and p99 latencies change under realistic load?
- How many logins/second can the system handle before the queue grows sharply?
- How much CPU and RAM does each worker consume?
- How many KDF operations can run concurrently without exceeding the budget?
- Which profile satisfies both the security policy and the SLO?
- When upgrading a profile or rehashing legacy hashes, how much does load increase?
- How does the system react when KDF workers are overloaded or a record has abnormal parameters?

The **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module focuses on storing and verifying passwords securely against offline guessing threats, distinguishing password hashing from general encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, practicing proper salting, tuning computational cost, upgrading hashes, and protecting the login flow. Benchmarking is the quantitative step used to select work factors and capacity for those requirements.

**Principle:** benchmarking is used to select a configuration for a specific environment and workload. A fast number on a laptop does not automatically represent a suitable configuration for production.

### Learning Objectives

After this lesson, learners can:

1. Distinguish benchmarking a single KDF operation from benchmarking the entire login flow.
2. Measure hash, verify, rehash, and dummy verification separately.
3. Collect latency percentiles, throughput, CPU, RAM, queue metrics, and error rates.
4. Design measurements with warm-up, multiple repetitions, and synthetic data.
5. Compare Argon2id, bcrypt, scrypt, and PBKDF2 using their exact parameters.
6. Estimate RAM/CPU when multiple KDF operations run concurrently.
7. Select a work factor based on the threat model, SLO, and resource limits.
8. Detect bottlenecks, queue saturation, and KDF denial-of-service.
9. Plan benchmarking for migration and legacy hashes.
10. Record results sufficiently to reproduce, review, and update profiles later.

## 2. Benchmarking Is Not a Race to Find the Fastest Algorithm

The goal of password hashing is to make password guessing expensive. Therefore, the fastest algorithm is not automatically the best choice.

A benchmark is only meaningful when comparing configurations that satisfy the same security requirements. For example, lowering PBKDF2 iterations or lowering Argon2id memory just to increase throughput changes the protection level. That result is not a fair comparison among policy-accepted profiles.

### 2.1. Three Levels of Benchmarking

| Level | What is measured? | Question answered |
|---|---|---|
| **Primitive / microbenchmark** | A single hash or verify through the KDF library | What is the cost of one computation? |
| **Service / capacity benchmark** | Login API with concurrency, DB, queue, rate limit, and session flow | How much load can the system sustain? |
| **Operational benchmark** | Rehash, migration, autoscaling, failover, peak traffic | Are operations and upgrades safe? |

Do not substitute one level for another. A good primitive benchmark does not reveal that the queue, connection pool, rate limiter, or session service is the bottleneck.

### 2.2. Separate the Operations

Measure separately:

- **Hash:** create a new verifier during signup or password change.
- **Verify:** check a candidate password against a stored encoded hash.
- **Rehash:** verify successfully and then create a verifier using the new profile.
- **Dummy verify:** execute the KDF for the account-not-found branch to reduce timing enumeration.
- **Malformed-record handling:** parse and reject invalid records before running the KDF.
- **End-to-end login:** account lookup, KDF, MFA/session, and response.

Hash and verify often have similar cost in some libraries, but you should not assume they are always identical. Rehash may perform two KDF operations within a single request; dummy verify also consumes capacity even though its result is not used for authentication.

## 3. Understand the Algorithms and Parameters to Measure

### 3.1. Argon2id

Argon2id is a memory-hard password KDF combining characteristics of Argon2i and Argon2d. Important parameters:

- **Memory cost (m):** amount of RAM required by the KDF, commonly expressed in KiB in libraries.
- **Time cost (t):** number of passes/iterations as defined by the implementation.
- **Parallelism (p):** number of lanes/parallelism level of the algorithm.
- **Output length:** length of the derived output.
- **Version:** format/algorithm version recorded in the encoded record.

Benchmarking must measure memory peak and concurrent execution capability, not just single-operation duration. Two profiles with similar latency but different memory costs can produce vastly different capacities.

### 3.2. bcrypt

bcrypt uses a cost factor that controls the number of computation rounds exponentially. Points to measure:

- Hash and verify latency at each cost.
- CPU time and throughput under concurrency.
- Library behavior with long inputs.
- Variant/format and runtime compatibility.

Many bcrypt implementations have a 72-byte input limit or specific behavior for long inputs. Benchmarks must use synthetic passwords with well-defined encoding/byte length and test boundary cases according to the library version.

### 3.3. scrypt

scrypt is a memory-hard KDF. Key parameters:

- **N:** cost parameter, typically a power of two per API convention.
- **r:** block size parameter.
- **p:** parallelization parameter.
- **dkLen:** output length.
- **maxmem:** API/runtime memory limit, if applicable.

Memory usage depends significantly on N and r, in addition to implementation overhead and concurrency. Measure actual RSS/peak memory; do not infer capacity from CPU time alone.

### 3.4. PBKDF2-HMAC

PBKDF2 iterates a PRF, typically HMAC with a chosen hash function. Parameters to record and benchmark:

- PRF/hash function, for example HMAC-SHA-256.
- Iteration count.
- Salt length.
- Output length.
- Version/encoding format.

PBKDF2 primarily increases CPU cost via iterations and lacks the memory-hardness of Argon2id/scrypt. Benchmarking needs to measure CPU throughput and latency under many concurrent verifications.

### 3.5. Do Not Compare by Algorithm Name Alone

“Argon2id is faster than bcrypt” is not a complete conclusion without recording memory/time/parallelism, bcrypt cost, library, CPU, RAM, runtime, and concurrency. Each algorithm has different profiles; you must compare configurations that fall within your policy and threat model.

## 4. Choose Measurement Metrics

### 4.1. Latency

Latency is the time it takes for one operation to complete. Record:

- **p50 / median:** experience at the middle of the distribution.
- **p90 / p95:** tail portion significantly affecting most users.
- **p99:** tail latency, often critical when the system is under load.
- **Min/max:** used to observe the range, not as the sole conclusion.
- **Mean:** useful for calculating total cost, but easily skewed by outliers.

For login, p95/p99 are usually more operationally meaningful than an average. A profile with a good median but a sharply rising p99 under high concurrency can cause users to experience slow logins or timeouts.

### 4.2. Throughput

Throughput is the number of operations completed per unit of time, typically verify/second or login/second.

Do not measure throughput by running a sequential loop and extrapolating production capacity. Test across varying concurrency levels and request rates while tracking queue and error rates.

### 4.3. CPU and Memory

Measure:

- CPU utilization and CPU time per operation.
- Process RSS/working set.
- Peak memory while the KDF is running.
- Memory pressure, page faults, and swap.
- Number of workers executing KDF concurrently.
- Context switching and scheduler contention.

With Argon2id/scrypt, the memory budget can limit concurrency before CPU reaches 100%. If the container has a memory limit, benchmarking must run within that exact limit.

### 4.4. Queue and Saturation

Record:

- Queue depth and queue wait time.
- Worker busy/idle time.
- Timeouts, rejections, cancellations.
- Rate-limit responses.
- KDF errors/resource exhaustion.
- Database lookup and session issuance latency.

A system may show stable KDF latency at low load, yet queue wait spikes abruptly once the request rate exceeds capacity. That is the saturation point to identify.

### 4.5. Security and Correctness

A benchmark is only valid if the operation remains correct:

- Correct password verifies successfully.
- Incorrect password is rejected.
- Unique salt is generated and parsed properly.
- Parameters/profile are parsed and bounded.
- Malformed records fail closed.
- No secrets appear in output/logs.
- Rehash does not overwrite a concurrent password change.

Never trade off correctness or security for a better-looking throughput number.

## 5. Design Fair and Reproducible Benchmarks

### 5.1. Pin the Environment

Explicitly record:

- CPU model, core count, and instruction set where relevant.
- Physical RAM and container memory limit.
- OS/kernel, runtime, and version.
- KDF library version and compiler/build flags.
- CPU governor/power mode and virtualization.
- Number of processes/workers, threads, and concurrency.
- Database/queue/network if measuring end-to-end.
- Region and network distance if multiple services are involved.

Do not compare measurements from a laptop, a CI runner, and a production instance as if they shared the same conditions.

### 5.2. Fix Data and Profiles

Use synthetic passwords with deterministic encoding, unique random salts, and records generated by the exact library being benchmarked. Do not use production passwords or hashes.

For each algorithm, record full parameters and output format. When measuring verify, pre-generate encoded records outside the timed section so fixture generation time is not added to verify latency.

### 5.3. Warm-Up and Cold Start

Libraries/native runtimes may require warm-up, code loading, or initial memory allocation. Collect a few warm-up iterations separately before starting steady-state measurement.

If cold start is part of the SLO, measure and report it as a separate scenario. Do not skip cold start and claim the benchmark reflects every request.

### 5.4. Repetitions and Trial Ordering

- Run multiple independent rounds.
- Interleave profile ordering to reduce bias from temperature/cache/load.
- Avoid running all measurements for one algorithm first and then another if the machine experiences drift.
- Maintain identical sample counts and load conditions.
- Report distributions, medians/percentiles, and confidence intervals where needed.
- Record outliers and potential causes; do not arbitrarily delete bad samples.

### 5.5. Separate Hash Setup from Verify Timing

For example: pre-generate 1,000 encoded hashes before measuring verify. Then benchmark verify over the created records. If you generate hashes inside the verify measurement loop, the result is no longer a verify-only benchmark.

## 6. KDF Comparison Matrix

| Algorithm | Cost Focus | Key Metrics to Watch | Prominent Capacity Risk |
|---|---|---|---|
| **Argon2id** | Memory + time + parallelism | Latency, peak RAM, concurrent workers | RAM/queue saturation |
| **bcrypt** | CPU cost via rounds | Latency by cost, CPU throughput | CPU saturation, input length semantics |
| **scrypt** | Memory + CPU via N/r/p | Peak RAM, latency, maxmem | RAM and memory pressure |
| **PBKDF2-HMAC** | CPU iterations | CPU time, throughput, latency | CPU saturation at high concurrency |

This table describes general characteristics, not an absolute security ranking. Use a maintained implementation and a policy-accepted profile.

### 6.1. Select Candidate Profiles

Prepare a candidate table before running:

| Candidate | KDF | Parameters to Record | Purpose |
|---|---|---|---|
| A | Argon2id | m, t, p, output length, version | Target profile |
| B | bcrypt | variant, cost, input handling | Legacy system compatibility |
| C | scrypt | N, r, p, dkLen, maxmem | Memory-hard candidate |
| D | PBKDF2-HMAC | PRF, iterations, salt length, dkLen | Policy-compatible candidate |
| E | Legacy | Actual scheme and parameters | Measure verification cost of legacy data |

Do not invent a weak candidate just to act as a “very fast” baseline and then adopt it for production. If a baseline is needed, clearly mark it as a reference measurement only, never permitted for storing new credentials.

## 7. Step-by-Step Benchmarking Procedure

### 7.1. Step 1 — Define Objectives and Limits

Record the login SLO, peak request rate, expected concurrency, memory budget, CPU budget, timeouts, and security policy requirements. Set success criteria before running.

For example, goals might be: p95 login within SLO at peak traffic, KDF workers within memory budget, stable queue, and profile meeting the internal security baseline. Do not apply a universal latency number to every system.

### 7.2. Step 2 — Generate Synthetic Fixtures

Create a set of synthetic records for each candidate profile. Keep fixtures in memory or test storage, and do not print passwords/hashes to the console or artifacts. Verify fixture correctness before benchmarking.

### 7.3. Step 3 — Measure a Single Operation

Measure hash and verify separately. Use a high-resolution monotonic timer. Run warm-up, collect sufficient samples, compute percentiles, and record error counts.

### 7.4. Step 4 — Increase Concurrency

Test increasing concurrency levels, such as 1, 2, 4, 8, and 16 workers if appropriate for the machine. Do not treat these levels as fixed recommendations. Record throughput, latency, RAM, and queue metrics at each level.

### 7.5. Step 5 — Sustained-Load Testing

Maintain load long enough to observe memory growth, garbage collection, CPU throttling, queue accumulation, and autoscaling. A short burst can miss issues that only emerge after several minutes.

### 7.6. Step 6 — Overload and Recovery Testing

Increase load in a controlled manner close to saturation, then drop back to normal levels. Observe whether the system drains the queue, recovers latency, and releases memory. Do not use this benchmark to cause a production DoS.

### 7.7. Step 7 — Synthesize and Decide

Compare against the pre-defined criteria. Choose a profile that satisfies security policy, SLO, and capacity; document trade-offs, owner, benchmark date, and re-benchmark triggers.

## 8. Measurement Workflow and Data Flow

~~~mermaid
flowchart TD
    A["Select threat model + SLO"]
    B["Select KDF/profile candidates"]
    C["Create synthetic password/hash fixtures"]
    D["Warm-up"]
    E["Microbenchmark hash / verify"]
    F["Load test concurrency"]
    G["Measure latency, CPU, RAM, queue, errors"]
    H["Compare against security/capacity limits"]
    I{"Meets policy and SLO?"}
    J["Select profile + record version"]
    K["Adjust candidate / capacity"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -- "Yes" --> J
    I -- "Not yet" --> K --> B
~~~

### 8.1. Recording Results

A result row should include:

- KDF and profile ID.
- Full parameters.
- Operation (hash/verify/rehash).
- Environment/build/library version.
- Concurrency and request rate.
- Sample count and warm-up policy.
- p50/p95/p99 and throughput.
- CPU, RSS/peak RAM, and queue wait.
- Error/timeout/rejection count.
- Correctness test result.

Do not store passwords, raw salts/digests, or full encoded hashes in benchmark reports.

## 9. Python Harness Example for Single-Operation Latency

The example below is a harness for measuring a pre-prepared callable. The operation function must perform exactly one type of work, such as verifying a synthetic encoded record. This is not a production benchmark and does not automatically select a secure profile.

~~~python
import statistics
import time

def percentile(sorted_values, q):
    if not sorted_values:
        raise ValueError("No samples")
    index = round((len(sorted_values) - 1) * q)
    return sorted_values[index]

def benchmark_operation(operation, warmup=10, samples=100):
    for _ in range(warmup):
        operation()

    durations_ms = []
    errors = 0

    for _ in range(samples):
        start = time.perf_counter_ns()
        try:
            operation()
        except Exception:
            errors += 1
        finally:
            elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
            durations_ms.append(elapsed_ms)

    ordered = sorted(durations_ms)
    return {
        "samples": len(ordered),
        "errors": errors,
        "median_ms": statistics.median(ordered),
        "p95_ms": percentile(ordered, 0.95),
        "p99_ms": percentile(ordered, 0.99),
    }
~~~

### 9.1. Proper Usage

- Generate synthetic encoded hashes before calling the benchmark.
- Use the correct password for the verify-success scenario; measure the wrong-password scenario separately if needed.
- Do not generate new salts/hashes inside the verify operation.
- Do not print exception messages or encoded records.
- Run benchmarks separately for each profile and operation.
- Save aggregate results; do not store input data.

The code skeleton above measures the wall-clock latency of a callable. It does not measure CPU/RAM, concurrent throughput, queueing, or network. Do not use this result in place of a load test.

### 9.2. Preparing Separate Operations per Library

The snippets below illustrate creating two separate callables: one hash callable and one verify callable. Use an approved profile or a dedicated test profile for the harness; do not treat illustrative values as production recommendations.

**Argon2id — argon2-cffi library:**

~~~python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

password = "synthetic-password-for-benchmark"
ph = PasswordHasher(
    time_cost=APPROVED_TIME_COST,
    memory_cost=APPROVED_MEMORY_KIB,
    parallelism=APPROVED_PARALLELISM,
)
argon_record = ph.hash(password)  # create fixture before measuring verify

def argon_hash_operation():
    return ph.hash(password)

def argon_verify_operation():
    try:
        return ph.verify(argon_record, password)
    except VerifyMismatchError:
        return False
~~~

**bcrypt — separate fixture creation and verify:**

~~~python
import bcrypt

password_bytes = b"synthetic-password-for-benchmark"
bcrypt_record = bcrypt.hashpw(
    password_bytes,
    bcrypt.gensalt(rounds=APPROVED_BCRYPT_COST),
)

def bcrypt_hash_operation():
    fresh_salt = bcrypt.gensalt(rounds=APPROVED_BCRYPT_COST)
    return bcrypt.hashpw(password_bytes, fresh_salt)

def bcrypt_verify_operation():
    return bcrypt.checkpw(password_bytes, bcrypt_record)
~~~

**scrypt — store salt and parameters with digest:**

~~~python
import hashlib
import hmac
import secrets

password_bytes = b"synthetic-password-for-benchmark"
scrypt_salt = secrets.token_bytes(16)

def scrypt_derive(salt):
    return hashlib.scrypt(
        password_bytes,
        salt=salt,
        n=APPROVED_SCRYPT_N,
        r=APPROVED_SCRYPT_R,
        p=APPROVED_SCRYPT_P,
        dklen=APPROVED_SCRYPT_DKLEN,
        maxmem=APPROVED_SCRYPT_MAXMEM,
    )

scrypt_digest = scrypt_derive(scrypt_salt)

def scrypt_hash_operation():
    fresh_salt = secrets.token_bytes(16)
    return scrypt_derive(fresh_salt)

def scrypt_verify_operation():
    candidate = scrypt_derive(scrypt_salt)
    return hmac.compare_digest(candidate, scrypt_digest)
~~~

**PBKDF2-HMAC — fix PRF/iterations in fixture:**

~~~python
import hashlib
import hmac
import secrets

password_bytes = b"synthetic-password-for-benchmark"
pbkdf2_salt = secrets.token_bytes(16)

def pbkdf2_derive(salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes,
        salt,
        APPROVED_PBKDF2_ITERATIONS,
        dklen=APPROVED_PBKDF2_DKLEN,
    )

pbkdf2_digest = pbkdf2_derive(pbkdf2_salt)

def pbkdf2_hash_operation():
    fresh_salt = secrets.token_bytes(16)
    return pbkdf2_derive(fresh_salt)

def pbkdf2_verify_operation():
    candidate = pbkdf2_derive(pbkdf2_salt)
    return hmac.compare_digest(candidate, pbkdf2_digest)
~~~

### 9.3. Limitations of the Illustrative Adapters

- The `APPROVED_*` constants are placeholders; take parameters from a security-reviewed profile and document them clearly in the report.
- The scrypt/PBKDF2 examples illustrate the primitive, not a production storage format. Applications must serialize scheme, version, salt, PRF/parameters, and digest using a versioned format.
- Production verification should use a tested password-hashing adapter, a parser that bounds parameters, and the official API if provided by the library.
- The hash operation generates a new salt each time; the verify operation uses a pre-prepared fixture with a fixed salt.
- Measure hash and verify in two separate runs. Do not compare raw digests across algorithms or print encoded records to the console.
- For Argon2id/bcrypt, the fixture must be generated before the verify timing region. For scrypt/PBKDF2, deriving and comparing inside the verify callable simulates verification work; test the production adapter separately.
- If you want to measure wrong-password verification, create a separate callable and normalize mismatch handling according to the library API; do not let exception handling dominate the success-case measurement.
- Do not benchmark with passwords, hashes, or salts taken from a production database.

## 10. Application-Level Concurrency Load Test Example

You can use a suitable load-testing tool or an internal harness to send requests to staging. Simple model:

~~~text
for concurrency in approved_levels:
    start N workers
    each worker:
        send login request with synthetic account
        record status, latency and outcome
    wait until test window completes
    collect:
        requests_per_second
        p50 / p95 / p99
        queue_wait
        CPU / RSS
        timeout / 429 / 5xx
    stop workers and verify system recovers
~~~

### 10.1. Scenarios to Separate

1. Login success with one KDF profile.
2. Login failure with wrong password.
3. Unknown account passing through dummy KDF.
4. Legacy account requiring verification of an old profile.
5. Successful login followed by rehashing to the new profile.
6. MFA/session issuance after KDF.
7. Rate-limited requests not executing KDF if designed that way by policy.
8. Slow or unavailable credential store.

Do not lump all scenarios into a single “login throughput” number without knowing the mix proportions. Realistic workloads need request proportions close to production while using synthetic fixtures only.

## 11. Calibrate Work Factors Against Security Objectives and SLOs

The work factor is not a parameter to minimize for lowest latency. It is part of the defense against offline guessing. Start from an organizationally approved security baseline, then benchmark to determine whether the system can operate that profile at expected load.

### 11.1. Selection Procedure

1. Identify allowed password KDFs and current baseline parameters.
2. Select a few candidates within policy or a reviewed roadmap.
3. Benchmark on production-equivalent machine types and memory limits.
4. Measure verify p50/p95/p99 at low and peak load.
5. Measure maximum concurrency before queue/RAM/CPU exceed guardrails.
6. Choose a profile that meets the SLO with operational headroom.
7. Record the profile ID/version so new credentials use it consistently.
8. Schedule re-benchmarking when hardware, runtime, libraries, or load change.

### 11.2. Do Not Lower Cost Just to Fix Overload

If Argon2id causes overload, first inspect the queue, concurrency, worker count, autoscaling, request rate, and memory limit. You can increase capacity or adjust the architecture. Lowering memory/time cost reduces offline guessing resistance and requires a security review; it should never be an automatic reaction by an autoscaler.

### 11.3. Do Not Increase Cost Without Measuring Tail Latency

Increasing cost can improve resistance to guessing, but it also increases p95/p99 and RAM usage. Set guardrails for both the security baseline and the login SLO. Bulk rehashing must run in batches, cap concurrency, and avoid competing for workers with interactive logins.

## 12. Estimating KDF Capacity

### 12.1. CPU Budget

A rough estimate for required CPU:

\[
\text{CPU cores consumed} \approx
\text{verify operations per second} \times
\text{CPU seconds per verify}
\]

Hypothetical example: if load requires 40 verifications/second and each verify consumes 0.05 CPU-seconds, the workload corresponds to roughly 2 CPU cores before adding overhead and headroom. This is only a planning calculation; actual throughput depends on scheduling, parallelism, contention, and runtime.

### 12.2. Memory Budget

For memory-hard KDFs, an initial estimate:

\[
\text{KDF memory} \approx
\text{active KDF workers} \times
\text{memory per operation}
\]

Add memory for the application, database client, queue, runtime, and operating system. Argon2id memory cost is typically configured in KiB; scrypt depends on N/r and overhead. Use actual RSS/peak memory to confirm.

### 12.3. Worker Pool and Backpressure

Cap the number of concurrent KDF executions according to the CPU/RAM budget. Use bounded queues, appropriate deadlines, cancellation, and backpressure. Do not spawn an unbounded thread/process per request.

If the queue is full, the system must reject or delay in a controlled manner per policy. Never skip verification, never fall back to a lower cost automatically, and never issue a session before KDF finishes.

### 12.4. Rehash Capacity

Upon successful login with a legacy profile, rehashing may require an additional KDF operation. Options include:

- Performing synchronous rehash when the latency budget allows.
- Enqueueing rehash into a separate bounded queue after authentication, provided credential storage design guarantees safety.
- Deferring rehash during low capacity and retrying on a subsequent login.
- Requiring a controlled password reset for profiles that are too weak.

Do not let background rehashing exhaust the memory/CPU reserved for normal logins. Update records with compare-and-swap/versioning to avoid overwriting concurrent password changes.

## 13. Benchmarking Memory-Hard KDFs Under Concurrent Load

Argon2id and scrypt require close memory observation. A configuration that runs well with one worker can fail with 20 concurrent requests.

Measure at increasing concurrency levels and record:

- RSS and peak RSS.
- Container memory working set/limit.
- Allocation failures and OOM events.
- Swap/page faults.
- Queue depth/wait.
- CPU utilization/throttling.
- KDF latency p95/p99.

### 13.1. Avoid Oversubscription

If each operation requires significant RAM, the worker count cannot be based solely on CPU core count. An 8-core server does not mean running 8 or 32 Argon2id operations concurrently is always safe.

Internal parallelism inside the KDF and request-level concurrency are two distinct concepts. Increasing both simultaneously can cause oversubscription. Benchmark a bounded matrix of combinations rather than assuming each request can use the entire CPU.

### 13.2. Test Real Container Limits

Benchmarking on a host machine with large RAM does not represent a production container with a lower memory limit. Run inside identical cgroup/container limits, worker configurations, and runtime flags.

## 14. Evaluating Each Algorithm in Realistic Workloads

### 14.1. Argon2id

Measure the matrix of policy-allowed memory/time/parallelism settings. Observe latency and memory peak across concurrency levels. Argon2id is typically preferred for new systems where good libraries exist, though the specific profile must be benchmarked and reviewed.

Do not choose the highest memory cost a machine can run once. Leave enough headroom for peak logins, dummy verification, rehashing, and other services.

### 14.2. bcrypt

Measure approved costs and observe latency/CPU growth as cost increases. Cost scales exponentially, so a single-unit change can make a large difference. Verify input byte-length behavior and variants in the library.

bcrypt can be useful for legacy compatibility. Do not rely on a single benchmark to decide migration if format, long-password, or implementation-version issues remain.

### 14.3. scrypt

Measure N/r/p along with maxmem. Do not record throughput alone; record peak memory and safe worker count. If the runtime/API imposes a default memory limit, document it so results are reproducible.

### 14.4. PBKDF2-HMAC

Measure iterations, PRF, and output length. PBKDF2 can fit environments requiring compatibility or mandated profiles, though it lacks memory-hardness. Do not raise iterations arbitrarily without accounting for CPU capacity and DoS.

### 14.5. Evaluate Migration, Not Just Fresh Hashes

If the system already holds bcrypt or PBKDF2 hashes, benchmark realistic legacy record verification (synthetic fixtures mimicking format/profile) and the rehash path to the new profile. A system supporting multiple profiles can have wide latency variance; inventory the profile distribution.

## 15. Benchmarking Against Denial-of-Service

Password KDFs are inherently resource-intensive; attackers may try to force the server to run many verifications. Test:

- Multi-dimensional rate limiting before the KDF.
- Bounded KDF worker pools and queues.
- Input length limits before the KDF.
- Hash record parsers bounding algorithms and parameters.
- Rejecting out-of-policy costs before allocating resources.
- Timeout/deadline and cancellation semantics.
- Load shedding when the queue is full.
- Ensuring dummy KDF cannot be triggered unboundedly outside quotas.
- Ensuring autoscaling does not cause cost or memory storms.

### 15.1. Record Parameters Are Untrusted Input

If an attacker can alter the database or inject an encoded hash via an API path, huge parameters could force verification to consume abnormal RAM/CPU. Parse and validate scheme, version, cost, salt length, and output length before invoking the KDF. Never let the client choose the algorithm or cost.

### 15.2. Controlled Overload Testing

Use staging with quotas and step-by-step ramp-up. Stop when exceeding guardrails for error rate, memory, latency, or queue depth. Do not run flood tests on production without an approved plan.

## 16. Benchmarking End-to-End Login

A login request comprises multiple components:

~~~mermaid
flowchart LR
    A["HTTP request"]
    B["Rate limit"]
    C["Account lookup"]
    D["KDF verify"]
    E["MFA challenge"]
    F["Session/token"]
    G["Response"]
    A --> B --> C --> D --> E --> F --> G
~~~

Measure per-phase spans/durations using telemetry that contains no secrets. Total latency can be modeled as:

\[
T_{\text{login}} =
T_{\text{network}} +
T_{\text{rate-limit}} +
T_{\text{lookup}} +
T_{\text{KDF}} +
T_{\text{MFA}} +
T_{\text{session}} +
T_{\text{response}}
\]

This formula is only a decomposition model. Phases may overlap or be cached depending on architecture. Measure empirically rather than summing individual percentiles to infer the total percentile.

### 16.1. Distinguish KDF Latency from Request Latency

If login is slow, do not assume KDF is the cause by default. DB pools, network, MFA providers, session signing, or queues can also dominate. Measure phase durations separately with independent correlation IDs.

### 16.2. Dummy Verify Counts Toward Capacity

If unknown accounts execute a dummy KDF to reduce account enumeration, benchmarks must include that traffic. During enumeration attempts or credential stuffing, dummy verification can significantly increase KDF load. Rate limiting and worker budgets must cover both existing and unknown candidates.

## 17. Benchmark Results and Profile Decisions

A useful report should include:

| Field | Content |
|---|---|
| Benchmark ID | Measurement run identifier |
| Date/build | Date, commit/release, and build |
| Hardware | CPU, RAM, container limit |
| Runtime/library | OS, runtime, KDF library/version |
| KDF profile | Scheme, version, and all parameters |
| Operation | Hash, verify, rehash, dummy verify, or end-to-end |
| Load | Concurrency, request rate, test duration |
| Latency | p50/p95/p99 |
| Capacity | Throughput, worker count, queue |
| Resources | CPU, RSS/peak RAM, throttling |
| Reliability | Errors, timeouts, OOM, rejected requests |
| Security gate | Is the profile within approved policy? |
| Decision | Selected, rejected, or retest needed; rationale and owner |

Do not put passwords, encoded hashes, salts, digests, peppers, or tokens into the report. If a record must be referenced, use a credential-free fixture ID.

### 17.1. Illustrative Results Table Example

The numbers below are **entirely hypothetical**, solely illustrating how to read a report, not cost recommendations or production targets:

| Candidate | Verify p50 | Verify p95 | Peak memory/worker | Throughput in concurrency test | Sample Conclusion |
|---|---:|---:|---:|---:|---|
| Argon2id profile A | 90 ms | 125 ms | 64 MiB | 42/s | Meets SLO in fixture |
| bcrypt profile B | 105 ms | 150 ms | 4 MiB | 37/s | Easy legacy compatibility |
| scrypt profile C | 110 ms | 170 ms | 96 MiB | 30/s | RAM limits workers |
| PBKDF2 profile D | 95 ms | 140 ms | 2 MiB | 39/s | High CPU, low memory |

Do not infer which algorithm is most secure from a hypothetical table. Security properties, implementation, profile, and threat model must still be evaluated independently.

### 17.2. Decision Criteria

Select a profile when all of the following hold:

- Accepted by policy/security review.
- Meets latency SLO at peak traffic.
- RAM/CPU retain operational headroom.
- Queue and error rates remain stable.
- Capable of serving dummy verification and rehashing.
- Has a legacy migration plan.
- Has secret-free observability.
- Has an assigned profile ID/version and accountable owner.

## 18. Common Benchmarking Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Measuring only once | Noisy results | Warm-up, multiple samples, multiple rounds |
| Reporting only the average | Hides tail latency | Report p50/p95/p99 |
| Measuring hash but calling it verify | Wrong operation | Separate hash/verify/rehash |
| Creating fixtures inside the verify loop | Latencies get conflated | Pre-generate records |
| Comparing profiles from different policies | Unfair benchmark | Compare only approved candidates |
| Omitting parameters | Not reproducible | Record all m/t/p, cost, N/r/p, iterations |
| Not measuring RAM | Misses memory-hard KDF limits | Measure RSS/peak and concurrency |
| Measuring only one worker | Misses queueing/oversubscription | Load test multiple concurrency levels |
| Benchmarking on a laptop | Does not represent production | Use staging/equivalent instances |
| Running weakest profile for pretty throughput | Lowers offline guessing protection | Security baseline first, benchmark second |
| Ignoring legacy profiles | Blind to cohort latency | Inventory and test each profile |
| Unbounded rehashing | Competes with logins and causes OOM | Batch, bounded queue |
| Logging full hashes | Creates another credential store | Aggregate metrics, fixture IDs |
| Flooding production | Causes a real outage | Staging/quotas/approval |
| Treating one number as permanent | Hardware/load change over time | Re-benchmark on schedule and triggers |

## 19. CI, Performance Regression, and Benchmark Schedule

### 19.1. CI Is Not the Only Place to Benchmark

CI runners often vary in CPU sharing, memory, virtualization, and background load. Use CI for correctness tests, config validation, and lightweight regression signals. Meaningful performance baselines should run on dedicated runners or staging instances with documented configurations.

### 19.2. Separate Performance Tests from Unit Tests

Do not run heavy KDF benchmarks on every unit-test invocation. You can maintain:

- Unit tests verifying profile IDs/parameters.
- Integration tests verifying hash/verify correctness.
- A dedicated performance suite on a schedule or before major releases.
- Capacity tests when hardware/runtime/libraries change.
- Security reviews when changing algorithms or reducing cost.

### 19.3. Triggers to Re-Run Benchmarks

Re-run when:

- Changing KDF library/version or runtime.
- Changing CPU/RAM/container limits.
- Peak login traffic or concurrency increases.
- Changing the rate limiter, queue, database, or MFA dependency.
- Adding dummy verification or changing account-enumeration mitigations.
- Starting large-scale legacy migration/rehashing.
- SLO or threat model changes.

Never automatically lower the work factor simply because of a benchmark regression. Open an incident/performance review and evaluate capacity, implementation, and rollout first.

## 20. Pre-Profile-Lock Benchmarking Checklist

### 20.1. Scope and Data

- [ ] Benchmark objective and threat model are clearly documented.
- [ ] Synthetic passwords/accounts/hashes are used.
- [ ] Hash, verify, rehash, dummy verify, and end-to-end login are measured separately.
- [ ] Candidate profiles comply with policy or have security approval.
- [ ] Full KDF parameters, library/version, and output format are recorded.

### 20.2. Environment and Methodology

- [ ] CPU, RAM, OS, runtime, and container limits are recorded.
- [ ] Warm-up/cold-start scenarios are clearly defined.
- [ ] Multiple samples and multiple runs are collected.
- [ ] Profile ordering is interleaved to reduce drift.
- [ ] p50/p95/p99 and throughput are reported.
- [ ] CPU, RSS/peak memory, queue wait, and error rates are measured.
- [ ] Concurrency and sustained-load tests are performed.
- [ ] Overload/recovery tests are performed in staging with guardrails.

### 20.3. Decision and Operations

- [ ] Profile meets security baseline and login SLO.
- [ ] Headroom exists for peak, dummy KDF, and rehashing.
- [ ] KDF workers/queues are bounded.
- [ ] Cost/parameters from records are validated before invoking the KDF.
- [ ] Migration plan exists for legacy profiles.
- [ ] Report contains no passwords/hashes/salts/tokens/peppers.
- [ ] Profile ID/version, owner, and next review date are assigned.
- [ ] Re-benchmark triggers exist for library, hardware, or workload changes.

## 21. Self-Check Questions

1. Why is password KDF benchmarking not just about finding the fastest algorithm?
2. What are the differences between a microbenchmark, a service capacity benchmark, and an operational benchmark?
3. Why should hash, verify, rehash, and dummy verify be measured separately?
4. What aspects of latency do p50, p95, and p99 describe?
5. Why can throughput at high concurrency drop even if single-operation latency is stable?
6. What do Argon2id memory cost, time cost, and parallelism affect?
7. How does the bcrypt cost factor affect latency?
8. How should scrypt N/r/p and maxmem be recorded?
9. Why does PBKDF2 need to store the PRF and iteration count?
10. Why can you not compare two algorithm names while ignoring parameters and hardware?
11. What bias does warm-up help avoid?
12. Why should candidate benchmark order be interleaved?
13. How can a memory-hard KDF become RAM-limited before CPU-limited?
14. How do you roughly estimate CPU cores consumed from verify rate and CPU time?
15. How do you roughly estimate KDF memory from active workers and memory per operation?
16. Why must container memory limits match production?
17. Why must rehash and dummy KDF be included in capacity planning?
18. Why should cost not be lowered automatically when a server is overloaded?
19. Which controls help defend against KDF denial-of-service?
20. Why must parameters in an encoded record be validated before running the KDF?
21. Why should you not sum phase percentiles to infer the overall login percentile?
22. What metadata must a benchmark report store for reproducibility?
23. Why should full encoded hashes not be written into reports?
24. What limitations do shared CI runners have for performance benchmarking?
25. When must benchmarks be re-run, and who is responsible for reviewing profiles?

**Remember:** **Password KDF benchmarking must balance offline guessing cost, login experience, and system capacity.** Measure hash/verify/rehash/dummy verify separately; record p50/p95/p99, throughput, CPU, RAM, queueing, and errors; test concurrency in a production-equivalent environment. Argon2id and scrypt require special attention to memory, while bcrypt and PBKDF2 require tracking CPU cost. Select work factors from an approved security baseline and then use benchmarking to confirm SLOs and headroom. Never lower cost merely to speed things up, never benchmark with real credentials, and never store hashes/passwords in reports.
