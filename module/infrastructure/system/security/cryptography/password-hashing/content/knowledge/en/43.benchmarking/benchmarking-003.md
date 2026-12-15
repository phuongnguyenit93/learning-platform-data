# Parameter Benchmarking: Choosing Password KDF Work Factors with Empirical Data

**Parameter benchmarking** is the process of measuring the time, memory, and processing capacity of each password KDF configuration in the target deployment environment. The goal is to find a configuration expensive enough to deter offline password guessing, while still meeting login latency, RAM/CPU limits, and service concurrency demands.

You cannot pick a work factor merely by looking at a number on a blog or running a single measurement on a laptop. The exact same Argon2id configuration can have drastically different latencies across a developer machine, a CPU-throttled container, a production node, and ARM/x86 architectures. A configuration that runs fast at low concurrency can also exhaust a node's RAM when many users log in simultaneously.

This lesson belongs to the **Benchmarking** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module focuses on storing and verifying passwords against offline guessing threats, distinguishing password hashing from general encryption, comparing Argon2id/bcrypt/scrypt/PBKDF2, salting, tuning computational cost, upgrading hashes, and protecting the login flow. This lesson focuses on **designing experiments, sweeping parameters, reading metrics, and selecting KDF configurations**.

**Principle:** benchmarks must measure both hash and verify, both single requests and concurrent load; record hardware/runtime and container limits; compare configurations under identical conditions; and choose according to a defined latency/CPU/RAM budget. Values in examples are starting points for testing only, **not universal production configurations**.

## 1. Why Benchmark Work Factors?

Password KDFs intentionally make each hash creation or verification resource-intensive. As cost increases:

- Attackers need more time or memory per candidate when guessing offline.
- The server also needs more resources for each registration, login, password change, or password reset.
- Throughput can drop when CPU/RAM become bottlenecks.
- Tail latency can spike when multiple KDF operations contend for resources.

Therefore, parameter selection is a constrained optimization problem:

~~~text
Security objective:
  maximize the cost of each offline password guess

Service constraints:
  login latency <= product SLO
  per-node memory <= safe memory budget
  CPU utilization <= sustainable capacity
  concurrent KDF operations <= admission-control limit
  throughput >= expected peak demand
~~~

A configuration with 100 ms latency on a single request does not mean it is viable when 100 requests arrive simultaneously. Benchmarking must answer both **the cost of one KDF operation** and **the capacity to serve real load**.

### What Questions Does Benchmarking Answer?

1. For each algorithm, which parameters fit the latency budget?
2. As memory/time/iterations/cost increase, how do latency and RAM change?
3. How many KDF operations can a single node run concurrently without OOM?
4. Do p95/p99 spike sharply under higher concurrency or CPU throttling?
5. Can the smallest node in the fleet run the chosen configuration?
6. Will rehash migration push login traffic over capacity?
7. Do we need concurrency caps, queues, or a separate worker pool?

## 2. Parameters to Benchmark

Each KDF exposes different tuning knobs. Never directly compare Argon2id's `3` with bcrypt's `12` or PBKDF2's `600000`; their units and computational structures differ.

| KDF | Primary Parameters | Primary Effect | What to Observe |
|---|---|---|---|
| **Argon2id** | Memory `m`, time `t`, parallelism `p` | `m` controls memory; `t` increases passes; `p` controls parallel lanes | RAM per op, latency, throughput, contention |
| **bcrypt** | Cost factor | Work scales exponentially, roughly `2^cost` | Latency by cost, CPU, 72-byte input limit |
| **scrypt** | `N`, `r`, `p` | `N` is CPU/memory cost; `r` affects block size/memory; `p` increases parallel work | RAM, CPU, concurrency, and `maxmem` limits |
| **PBKDF2-HMAC** | PRF, iterations, derived-key length | HMAC round count dominates CPU work | Latency by iterations, throughput, PRF/runtime |

### 2.1. Argon2id: Memory, Time, and Parallelism

Encoded Argon2id typically contains:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

- `m`: memory cost, typically expressed in KiB in PHC strings.
- `t`: time cost, number of passes.
- `p`: parallelism, number of lanes.
- `salt`: per-credential salt.
- `digest`: KDF output.

When benchmarking:

- Increase `m` to observe how much hardware-optimization resistance can be achieved within the RAM budget.
- Next, test `t` to increase computational cost at the chosen memory configuration.
- Test `p` under real CPU quotas and concurrency; higher parallelism does not automatically improve latency.
- Record peak memory of the whole process, not just the parameter `m`.

Rough estimate:

\[
M_{\mathrm{KDF,total,KiB}} \approx m_{\mathrm{KiB}} \times C
\]

Where `m` is in KiB and `C` is the number of concurrent operations; the result is also in KiB. This only estimates the configured memory workspace; add overhead for the library, runtime, requests, database client, and OS.

Illustrative example: if one Argon2id operation uses 64 MiB and a node allows 8 concurrent operations, the workspace is roughly 512 MiB. If the container has only 1 GiB RAM, this may be too high once the rest of the application is included.

### 2.2. bcrypt: Cost Factor

bcrypt takes a cost factor commonly called `rounds` in library APIs. Work scales exponentially:

\[
W_{\mathrm{bcrypt}} \propto 2^{cost}
\]

Incrementing cost by 1 roughly doubles work on the same implementation/hardware. Therefore, benchmarks should step through cost incrementally and re-measure on real hardware.

Notes:

- Do not compare bcrypt cost with PBKDF2 iterations as if they shared the same unit.
- Preserve library version/prefix and behavior in benchmark results.
- Traditional bcrypt uses at most 72 bytes of input; benchmark tests should use synthetic passwords matching policy lengths and measure boundary cases separately.
- Never pick a lower cost just to achieve throughput under load; control concurrency or scale capacity instead.

### 2.3. scrypt: N, r, p

`N` is typically a power of 2 governing memory/CPU; `r` affects block size; `p` sets the parallelization level of the work.

ROMix memory estimate for one operation:

\[
M_{\mathrm{scrypt}} \approx 128 \times N \times r\ \text{bytes}
\]

This is a baseline estimate excluding overheads and may vary by implementation. `p` can raise total resource usage when an implementation executes multiple branches in parallel; measure actual RSS rather than deriving it strictly from the formula.

When benchmarking:

- Vary `N` across powers of 2 within safe bounds.
- Hold `r` fixed to see `N`'s effect, then test library-supported values of `r`.
- Increase `p` in a controlled manner; measure both peak memory and latency under concurrency.
- Configure `maxmem`/resource caps so no record or request can force unbounded memory allocation.

### 2.4. PBKDF2-HMAC: PRF and Iterations

PBKDF2 is commonly tuned via:

- PRF, e.g., HMAC-SHA-256.
- Iteration count.
- Derived key length.
- Unique salt per credential.

Increasing iterations increases CPU work nearly linearly within the same PRF/implementation. When benchmarking, measure multiple iteration counts and inspect the impact of the crypto library, runtime, and CPU architecture. Larger derived-key lengths may require additional block computations; keep it aligned with the format used by the application rather than inflating it arbitrarily.

PBKDF2 can be appropriate when environmental requirements or compliance standards restrict algorithm choices. Where no such constraint exists, evaluate Argon2id and memory-hard options against the threat model. Speed benchmarks alone do not determine which algorithm resists cracking better.

## 3. Set Budgets Before Running Benchmarks

Do not start with the question “how fast can this machine run?”. Define service limits first.

| Budget | Question to Answer |
|---|---|
| **Latency** | How much time can login spend on KDF at p50/p95/p99? |
| **Memory** | How much RAM at most can each node dedicate to concurrent KDFs? |
| **CPU** | How many cores or how much CPU quota can KDF use without starving other APIs? |
| **Concurrency** | How many hash/verify ops can run simultaneously on a single node? |
| **Throughput** | What is the peak login/register/reset request rate per second? |
| **Availability** | What happens when the KDF worker pool is full or the node is throttled? |
| **Fleet compatibility** | Does the config run on the smallest node/container? |

### Splitting the Latency Budget

End-to-end login also involves network, database, rate limiter, MFA, and session issuance. KDF should consume only a fraction of the total SLO:

~~~text
Login latency budget
  = edge/network
  + account lookup
  + rate-limit checks
  + password KDF verify
  + MFA / policy checks
  + session issuance
~~~

If the total login SLO is 800 ms, do not automatically allocate all 800 ms to the KDF. Reserve room for dependencies and tail latency. This number only illustrates how to split a budget, not a universal SLO.

### Distinguish Single Latency from Latency Under Load

- **Single-operation latency:** time for one hash/verify when the system is nearly idle.
- **Concurrent latency:** time when many KDFs execute simultaneously.
- **End-to-end latency:** time from API request to response.
- **Queueing latency:** time a request waits for a KDF slot.

A configuration with a 150 ms KDF that waits 1 second in a queue still makes login slow. Benchmarks need to measure components separately or use tracing in a test environment.

## 4. Prepare a Repeatable Benchmark Environment

Benchmark results are only meaningful when you know where and under what conditions they were captured.

### Record Environment Configuration

- CPU model, architecture, core/vCPU count, and CPU quota.
- Physical RAM, container memory limit, and memory pressure.
- OS/kernel, runtime/interpreter, and version.
- Versions of Argon2/bcrypt/OpenSSL/crypto providers.
- Container image, cgroup limits, VM type, or instance class.
- Storage/network if measuring end-to-end.
- Background applications running on the node and baseline background load.
- Commit/build identifier and policy code version.

### Execution Conditions

1. Use the same environment across configurations being compared.
2. Warm up before sampling to avoid measuring first-time startup/JIT/cache misses.
3. Run configurations across multiple trials, not just once.
4. Do not let builds, antivirus scans, or background jobs randomly alter CPU load.
5. Do not measure while the machine is thermally throttling without recording it.
6. Run on every node class capable of serving logins.
7. Save raw samples and metadata, not just a single average.

**A developer laptop is for testing harness code, not final proof of production capacity.**

## 5. Designing the Parameter Matrix

Do not sweep every parameter combination right away. With Argon2id, a large grid across memory/time/parallelism can produce many RAM-heavy tests and cause the benchmark to self-DoS.

### Stepwise Strategy

1. **Baseline:** measure the currently deployed or approved reference configuration.
2. **Memory sweep:** hold `t` and `p` fixed, increase `m` across valid levels.
3. **Time sweep:** pick a few viable `m` levels and vary `t`.
4. **Parallelism sweep:** test different `p` values under real CPU quotas.
5. **Concurrency sweep:** repeat strong candidates at 1, 2, 4, 8... concurrent operations per capacity.
6. **End-to-end validation:** run the full login flow, including database and limiter.
7. **Repeatability:** re-run on another node class or at another time to confirm.

### Illustrative Matrix

| KDF | Candidate A | Candidate B | Candidate C |
|---|---|---|---|
| Argon2id | m=64 MiB, t=2, p=1 | m=64 MiB, t=3, p=1 | m=96 MiB, t=2, p=1 |
| bcrypt | cost=11 | cost=12 | cost=13 |
| scrypt | N=2^14, r=8, p=1 | N=2^15, r=8, p=1 | N=2^14, r=8, p=2 |
| PBKDF2-HMAC-SHA-256 | 300k iterations | 600k iterations | 900k iterations |

This is an **illustrative matrix for organizing experiments**, not current cost recommendations or production configurations. Before running, verify that values lie within allowlists, RAM/CPU limits, and supported library versions.

### When to Use One-Factor-at-a-Time vs. Grid Search?

- **One-factor-at-a-time:** vary one parameter while holding others fixed. Easy to explain each variable's impact; good for the first pass.
- **Small grid search:** test narrowed-down combinations. Can uncover interactions among memory, time, parallelism, and concurrency.
- **Randomized order:** shuffle configuration order to reduce bias from changing thermals/CPU load over time.
- **Pareto analysis:** keep configurations not strictly dominated by another across security, latency, and RAM.

Do not use a massive grid without guardrails. An overly high memory configuration can make the machine swap/OOM and corrupt both results and the test environment.

## 6. Measure Hash and Verify Separately

The two paths can have different costs because libraries parse encoded hashes, generate salts, serialize, or process metadata differently.

### Hash Benchmark

Measure:

- Generating a fresh salt the way production does.
- Running the KDF with the candidate password.
- Serializing the encoded record if serialization is on the critical path.

Exclude out-of-scope work if the goal is pure KDF measurement; if the goal is measuring the registration API, run a separate end-to-end measurement.

### Verify Benchmark

Measure:

- Parsing the stored record.
- Preparing the candidate password per encoding policy.
- Executing KDF verify/derive.
- Comparing the result using the library's safe API.

For pure verify benchmarks, pre-create the record and reuse it across verify samples. Do not generate a new salt/hash on each verification if production verify does not do so.

### Why Both Are Needed

- Registration/reset/change typically create hashes.
- Login typically verifies.
- Post-login rehashing can perform both verify and hash within the same request.
- Bulk migration can create hashes in batches and contend with logins for resources.

If you only benchmark verify, you can miss registration/rehash costs. If you only benchmark hash, you may mismeasure the login path.

## 7. Sample Size and Statistics

One run is not enough. Collect multiple samples and report the distribution:

| Statistic | Meaning |
|---|---|
| **p50 / median** | Middle sample, representing typical latency |
| **p95** | 95% of samples are faster than or equal to this value |
| **p99** | Very slow tail latency; useful with sufficient samples |
| **min/max** | Helps spot outliers or anomalies |
| **mean** | Can be useful, but easily skewed by outliers |
| **standard deviation** | Dispersion; does not replace percentiles |

### Percentiles Require Enough Data

With 20 samples, p99 virtually equals the single largest sample; do not call that a reliable p99 estimate. To evaluate tail latency, you need more samples, multiple independent batches, and a stable environment. Hundreds or thousands of measurements can be used in dedicated benchmarks depending on each KDF's cost.

Save raw samples so percentiles can be recomputed consistently, e.g., nearest-rank or a chosen estimator. Do not compare p95 from one tool with p95 from another if their percentile definitions differ.

### Do Not Report Only the Average

Illustrative example:

| Configuration | p50 | p95 | p99 |
|---|---:|---:|---:|
| A | 110 ms | 150 ms | 210 ms |
| B | 125 ms | 420 ms | 900 ms |

Configuration B has only a slightly slower median, yet its tail latency jumps sharply. Under concurrency, CPU contention, or memory pressure, tail latency often dominates login experience and SLO compliance.

## 8. Measuring Concurrency and Throughput

After obtaining single-operation results, test multiple concurrent KDF operations. Do not increase request rates without resource caps; benchmarks must have stop thresholds.

### Concurrency Matrix

Example levels to test depending on node capacity:

| Level | Objective |
|---|---|
| 1 worker | Single-operation baseline |
| 2 workers | Observe light contention |
| 4 workers | Check throughput scaling |
| 8 workers | Evaluate high-load region |
| Expected peak | Simulate peak hours |
| Peak + headroom | Verify capacity margin |

Do not assume these numbers suit every machine. For memory-hard KDFs, RAM may dictate the concurrency ceiling before CPU does.

### Throughput

\[
\text{throughput} = \frac{\text{completed operations}}{\text{elapsed seconds}}
\]

However, read throughput alongside latency and errors. High throughput achieved via unbounded queues or miscounted timeouts is not a valid result.

### Monitor Per Node

- Active KDF operations.
- KDF queue depth and queue wait.
- CPU usage/throttling.
- RSS/working set and memory pressure.
- OOM/restarts/swap.
- Request timeouts/rejections.
- p50/p95/p99 of KDF and end-to-end login.

In a multi-node cluster, aggregate capacity cannot save the smallest node if the load balancer continues routing requests to it. Every node must enforce local admission control.

## 9. Calculating the RAM Budget for Memory-Hard KDFs

For Argon2id, memory cost closely tracks the workspace of one run. Estimate:

\[
M_{\mathrm{node}} \approx M_{\mathrm{app}} + C \times M_{\mathrm{KDF}} + M_{\mathrm{overhead}}
\]

Where:

- `M_app`: baseline application memory.
- `C`: maximum KDF concurrency.
- `M_KDF`: memory cost per operation.
- `M_overhead`: runtime, native allocations, request buffers, and safety margin.

Illustrative example:

~~~text
Container limit:            2 GiB
Application baseline:       700 MiB
Safety reserve:             300 MiB
Available KDF workspace:    1024 MiB
Per-operation memory:       64 MiB
Theoretical upper bound:    16 concurrent operations
Operational limit:          lower than 16 after measuring overhead
~~~

Do not use the theoretical upper bound as production concurrency. Reserve headroom for spikes, garbage collection, database clients, and native allocations.

For scrypt, the `128 × N × r` bytes estimate for ROMix helps rule out oversized configurations early, but the final cap must still be verified via RSS/working set on the real implementation.

## 10. Measuring CPU and Container Impact

A container can see more logical CPUs than the CPU quota actually allocated to it. Containerized KDF benchmarks must record:

- CPU limit/request or effective quota.
- Throttled time if exposed by the platform.
- Visible vCPUs and runnable CPU allowance.
- Memory limits and OOM events.
- Node CPU architecture.

A container showing 8 vCPUs with a quota equivalent to 2 cores behaves differently from a real 8-core machine. As parallelism rises, threads can contend for quota and worsen tail latency.

Never benchmark on a machine running uncontrolled background load and treat those numbers as a baseline. If production nodes experience regular CPU throttling, recognize it as an operational characteristic to factor into capacity, not noise to ignore.

## 11. Python Benchmark Harness

The example below separately measures hash and verify for Argon2id, bcrypt, scrypt, and PBKDF2-HMAC-SHA-256. It uses a **synthetic password**, a fresh random salt per hash creation, and a pre-generated record for verification. Configurations are illustrative only; replace them with approved candidates and run in a resource-bounded test environment.

Install required packages in a virtual environment:

~~~bash
python -m pip install argon2-cffi bcrypt
~~~

Benchmark code:

~~~python
import hashlib
import hmac
import math
import os
import platform
import statistics
import time

from argon2 import PasswordHasher, Type
import bcrypt


PASSWORD = b"Synthetic-Benchmark-Password-42!"
SALT_LENGTH = 16
SAMPLES = 40
WARMUPS = 3


def percentile(values, percent):
    ordered = sorted(values)
    rank = max(1, math.ceil((percent / 100) * len(ordered)))
    return ordered[rank - 1]


def measure_ms(function):
    started = time.perf_counter_ns()
    result = function()
    elapsed = (time.perf_counter_ns() - started) / 1_000_000
    return elapsed, result


def summarize(name, operation, samples):
    for _ in range(WARMUPS):
        operation()

    timings = [measure_ms(operation)[0] for _ in range(samples)]
    return {
        "name": name,
        "p50_ms": round(statistics.median(timings), 2),
        "p95_ms": round(percentile(timings, 95), 2),
        "p99_ms": round(percentile(timings, 99), 2),
        "min_ms": round(min(timings), 2),
        "max_ms": round(max(timings), 2),
        "samples": samples,
    }


def benchmark_argon2id():
    hasher = PasswordHasher(
        type=Type.ID,
        time_cost=3,
        memory_cost=65536,  # KiB; example only
        parallelism=1,
        hash_len=32,
        salt_len=SALT_LENGTH,
    )

    def make_hash():
        return hasher.hash(PASSWORD.decode("utf-8"))

    stored = make_hash()

    def verify():
        return hasher.verify(stored, PASSWORD.decode("utf-8"))

    assert verify() is True
    return [
        summarize("argon2id.hash", make_hash, SAMPLES),
        summarize("argon2id.verify", verify, SAMPLES),
    ]


def benchmark_bcrypt():
    cost = 12

    def make_hash():
        salt = bcrypt.gensalt(rounds=cost)
        return bcrypt.hashpw(PASSWORD, salt)

    stored = make_hash()

    def verify():
        return bcrypt.checkpw(PASSWORD, stored)

    assert verify() is True
    return [
        summarize("bcrypt.hash", make_hash, SAMPLES),
        summarize("bcrypt.verify", verify, SAMPLES),
    ]


def benchmark_scrypt():
    n, r, p = 2**14, 8, 1
    derived_length = 32
    max_memory = 128 * 1024 * 1024

    def make_hash():
        salt = os.urandom(SALT_LENGTH)
        digest = hashlib.scrypt(
            PASSWORD, salt=salt, n=n, r=r, p=p,
            dklen=derived_length, maxmem=max_memory,
        )
        return salt, digest

    stored_salt, stored_digest = make_hash()

    def verify():
        candidate = hashlib.scrypt(
            PASSWORD, salt=stored_salt, n=n, r=r, p=p,
            dklen=derived_length, maxmem=max_memory,
        )
        return hmac.compare_digest(candidate, stored_digest)

    assert verify() is True
    return [
        summarize("scrypt.hash", make_hash, SAMPLES),
        summarize("scrypt.verify", verify, SAMPLES),
    ]


def benchmark_pbkdf2():
    iterations = 600_000
    derived_length = 32

    def make_hash():
        salt = os.urandom(SALT_LENGTH)
        digest = hashlib.pbkdf2_hmac(
            "sha256", PASSWORD, salt, iterations, dklen=derived_length,
        )
        return salt, digest

    stored_salt, stored_digest = make_hash()

    def verify():
        candidate = hashlib.pbkdf2_hmac(
            "sha256", PASSWORD, stored_salt, iterations,
            dklen=derived_length,
        )
        return hmac.compare_digest(candidate, stored_digest)

    assert verify() is True
    return [
        summarize("pbkdf2.hash", make_hash, SAMPLES),
        summarize("pbkdf2.verify", verify, SAMPLES),
    ]


if __name__ == "__main__":
    print("platform =", platform.platform())
    print("processor =", platform.processor())
    print("python =", platform.python_version())

    results = []
    results.extend(benchmark_argon2id())
    results.extend(benchmark_bcrypt())
    results.extend(benchmark_scrypt())
    results.extend(benchmark_pbkdf2())

    for result in results:
        print(result)
~~~

### Limitations of the Harness

- The harness measures sequential latency; it does not simulate concurrency or HTTP requests.
- `SAMPLES=40` is only enough for illustration; p99 from a small sample size is not a reliable tail estimate.
- Does not measure peak RSS/CPU; collect those metrics with OS/container/runtime tools.
- The scrypt/PBKDF2 functions in the example illustrate derive and compare; real applications need an explicit encoded record containing version/algorithm/parameters/salt/digest.
- The benchmark does not test the full login flow, MFA, rate limiter, or database.
- Do not run high-memory configurations without first checking memory limits and concurrency.

## 12. Concurrency Benchmarking with Admission Control

After sequential measurements, test multiple concurrent verifications. Do not use unbounded thread/process pools.

Pseudocode:

~~~text
for concurrency in approved_levels:
    create bounded worker pool(concurrency)
    prepare valid synthetic credential records
    warm up workers
    start synchronized measurement window
    submit a fixed number of verify operations
    record:
        operation latency
        queue wait
        completed operations
        failures/timeouts
        CPU utilization
        process/container memory
    stop if:
        memory safety threshold is crossed
        OOM/restart occurs
        error rate exceeds abort threshold
    report p50/p95/p99 and throughput
~~~

### Prevent the Benchmark from Causing Self-OOM

- Set a concurrency cap before running.
- Set a memory limit and monitor OOM/working set.
- Establish abort thresholds and an active observer.
- Step concurrency up gradually.
- Do not run all memory-hard candidates at maximum levels simultaneously.
- Do not let an unbounded queue accumulate test passwords in RAM.

Measure queue wait separately from KDF execution time. If total duration grows due to waiting for slots, increasing concurrency may worsen performance rather than raise throughput.

## 13. Comparing Algorithms Fairly

A benchmark table cannot turn every KDF into the same kind of work. Understand their goals and traits:

| KDF | Trait | Considerations When Benchmarking |
|---|---|---|
| **Argon2id** | Memory-hard, combines approaches resisting side-channels and GPU trade-offs | Sweep memory/time/parallelism; monitor RAM/concurrency |
| **scrypt** | Memory-hard | Monitor N/r/p, peak RAM, and `maxmem` |
| **bcrypt** | Long-standing password KDF, easy-to-understand work factor | Cost scales exponentially; 72-byte input limit |
| **PBKDF2-HMAC** | Iterated PRF, primarily increases CPU work | Sweep iterations/PRF; lacks memory hardness comparable to Argon2id/scrypt |

Do not conclude “algorithm X is more secure because it is 20% slower on this machine.” Cracking resistance also depends on memory hardness, algorithm design, attacker hardware, configuration, and implementation. Benchmarking is one input into the decision alongside current cryptographic standards and guidance.

### Comparing Within the Same Service Budget

A useful presentation filters configurations against the same constraints:

- Login p95 within budget.
- p99 within agreed threshold.
- Peak memory below allowance at target concurrency.
- CPU not continuously throttled.
- Throughput meets peak demand plus headroom.

Then evaluate the security properties of each KDF within the qualifying set. Never force algorithms with different cost structures into a single “universal work factor” number.

## 14. Reading Results with a Pareto Frontier

One configuration may be faster but use more RAM; another uses less RAM with higher latency. No single configuration dominates on every axis.

Dimensions to inspect:

1. **Security parameters:** memory/time/iterations/cost.
2. **Latency:** p50/p95/p99.
3. **Memory:** peak per operation and peak per node.
4. **CPU:** utilization and throttling.
5. **Capacity:** throughput at target concurrency.
6. **Operational risk:** OOM margin, tail latency, compatibility.

A configuration strictly outperformed by another in latency, RAM, and security guarantees within the same threat model can be eliminated. The remaining configurations form the **Pareto frontier**: improving one dimension generally requires trading off another.

~~~mermaid
flowchart TD
    A["Candidate parameter sets"] --> B["Reject invalid / unsafe bounds"]
    B --> C["Sequential hash + verify benchmark"]
    C --> D["Concurrent load benchmark"]
    D --> E["Filter by p95/p99, RAM, CPU and throughput"]
    E --> F["Compare security properties"]
    F --> G["Pareto shortlist"]
    G --> H["Validate on smallest production node class"]
    H --> I["Approve policy + version parameters"]
~~~

Do not pick a candidate solely because it tops a latency table. A configuration sitting near the RAM limit or exhibiting unstable p99 leaves little headroom for peak hours and incidents.

## 15. Example of Reading a Benchmark Table

Suppose a test environment produces these illustrative results:

| Candidate | Verify p50 | Verify p95 | Peak memory/node | Throughput at concurrency 4 |
|---|---:|---:|---:|---:|
| Argon2id A | 90 ms | 120 ms | 420 MiB | 28 ops/s |
| Argon2id B | 140 ms | 190 ms | 700 MiB | 18 ops/s |
| Argon2id C | 170 ms | 430 ms | 1.4 GiB | 9 ops/s |

These numbers are entirely hypothetical, merely illustrating how to read results:

- A is fastest and uses less RAM, but you must evaluate whether its memory cost meets offline protection goals.
- B is slower and uses more RAM, yet may be a strong candidate if it satisfies SLO/capacity and provides appropriate security benefits.
- C shows a sharp p95 spike and high peak memory; examine contention, memory pressure, and headroom before considering it.

Never select B solely because “slower means more secure.” You must know the exact parameters of each candidate and evaluate the threat model. If A uses a much lower memory cost, speed is not proof that it equals B in cracking resistance.

## 16. Selecting the Final Configuration

A decision workflow can include:

1. Eliminate configurations unsupported by the library/internal standards.
2. Eliminate configurations exceeding memory/CPU caps or cost bounds.
3. Eliminate configurations failing login p95/p99 at peak concurrency.
4. Confirm the smallest node/container in the fleet still meets requirements.
5. Compare cracking resistance properties and compliance requirements of the algorithms.
6. Reserve headroom for traffic spikes, rehashing, and dependency overhead.
7. Record the approved policy version and parameters.
8. Perform a canary rollout, monitor metrics, and keep a rollback plan to the approved policy.

**Do not automatically reduce cost when the server is busy.** When load exceeds capacity, the system should rely on bounded KDF pools, bounded queues, rate limiting, scale-out, or controlled rejections. Creating weaker hashes just to hit throughput leaves credential protection inconsistent.

## 17. Rehash and Migration Benchmarking

When upgrading policy, a successful login can trigger an extra KDF operation to rehash:

~~~text
login request:
  verify old hash
  if needs_rehash:
      hash candidate password with current parameters
      compare-and-swap credential record
~~~

Accordingly, login requests during migration can execute **verify + hash**, roughly doubling cost or more depending on algorithm/runtime. Benchmarks must simulate:

- Fraction of accounts needing rehash.
- Concurrent login traffic.
- Batch/background migration if present.
- CAS conflicts from concurrent password changes/resets.
- Impact on KDF queues and peak memory.

Never benchmark migration by hashing from an old encoded hash. Proper rehashing requires the newly verified plaintext password or a new password via a valid recovery flow.

### Policy-Versioned Rollout

Store the policy version or encoded parameters alongside the credential. This enables:

- Verifying legacy records with their exact parameters.
- Creating new records under the new policy.
- Measuring the percentage of accounts still using legacy formats/costs.
- Planning deprecation of legacy verifiers.

Re-benchmark when changing CPU architecture, runtime, KDF library, container limits, or traffic patterns; these factors can alter operational cost.

## 18. Common Parameter-Benchmarking Mistakes

| Mistake | Consequence | Right Approach |
|---|---|---|
| Measuring only once | Results easily skewed by noise | Collect multiple samples and batches |
| Reporting only the mean | Hides tail latency | Report p50/p95/p99 and raw samples |
| Benchmarking only on a laptop | Unrepresentative of production | Use production-like nodes/containers |
| Omitting CPU quota | Misinterprets parallelism effects | Record vCPU and actual quota |
| Ignoring RAM | Risk of OOM at higher concurrency | Measure peak RSS/working set |
| Measuring only hash | Misses login verify path | Measure hash and verify separately |
| Measuring sequentially only | Misses contention/queueing | Run bounded concurrency tests |
| Running an oversized grid | Benchmark self-DoS | Stepwise sweep with guardrails |
| Comparing KDF costs as identical units | Wrong conclusions | Understand each parameter and trait |
| Picking the fastest config | May fall below threat model | Filter by security objective and SLO |
| Increasing concurrency unboundedly | OOM/CPU starvation | Bounded worker pool, abort thresholds |
| Estimating p99 from too few samples | Unreliable tail estimate | Gather enough samples across batches |
| Skipping warm-up | Measures startup/JIT | Warm up before measurement |
| Omitting library versions | Irreproducible results | Record build/runtime/library versions |
| Benchmarking while throttling unrecorded | Invalid comparison | Log CPU/memory pressure |
| Leaving rehash out of measurements | Misses migration load | Benchmark verify+rehash separately |
| Reducing cost under overload | Newer hashes are weaker | Admission control/scale capacity |
| Running uncontrolled production benchmarks | Impacts real logins | Use staging or an approved load plan |

## 19. Safety When Running Benchmarks

KDF benchmarks can consume substantial CPU and RAM. A small script can cause OOM if memory cost is high and executed in parallel.

Before running:

- Choose a resource-bounded test/staging environment.
- Use synthetic passwords, synthetic accounts, and non-sensitive data.
- Define maximum concurrency, sample count, and memory cap.
- Assign someone to monitor CPU/RAM and stop thresholds.
- Never expose benchmarking on a public endpoint allowing arbitrary user parameters.
- Never accept cost parameters from external requests.
- Never use benchmarks to test production passwords/hashes.

During the run:

- Step concurrency up gradually.
- Stop if memory pressure, throttling, or error rates exceed limits.
- Save configuration and raw results.
- Never write candidate passwords, real salts/digests, or peppers into reports.

After the run:

- Clean up temporary fixtures/artifacts per policy.
- Document hardware, runtime, library versions, and container limits.
- Approve policy parameters and update the policy version.
- Set up dashboards monitoring latency/queue/CPU/RAM post-rollout.

## 20. Benchmark Results to Store in Reports

A report sufficient for others to reproduce the experiment should contain:

~~~yaml
benchmark_id: password-kdf-2026-01
run_date: "2026-11-29"
environment:
  cpu_model: "<cpu model>"
  architecture: "<x86_64 or arm64>"
  cpu_quota: "<effective quota>"
  memory_limit: "<container limit>"
  runtime: "<runtime and version>"
  library_versions:
    argon2: "<version>"
    bcrypt: "<version>"
    crypto_provider: "<version>"
method:
  warmup_runs: 3
  measured_samples: 100
  concurrency_levels: [1, 2, 4]
  operations: ["hash", "verify"]
candidate:
  algorithm: "argon2id"
  parameters:
    memory_kib: 65536
    time_cost: 3
    parallelism: 1
results:
  verify_p50_ms: "<measured>"
  verify_p95_ms: "<measured>"
  verify_p99_ms: "<measured>"
  peak_memory_mib: "<measured>"
  throughput_ops_per_second: "<measured>"
decision:
  outcome: "pending-review"
  policy_version: "<approved version>"
~~~

Values in YAML are report placeholders, not actual measured results. Never fill in estimates or copy results from another machine. Reports must not contain passwords, encoded hashes, peppers, or keys.

## 21. Parameter Benchmarking Checklist

- [ ] Define login SLO and the budget share allocated to KDF.
- [ ] Define peak request rate, concurrency, and headroom.
- [ ] Record CPU model/architecture, CPU quota, and RAM limit.
- [ ] Record OS, runtime, container, and library versions.
- [ ] Use synthetic passwords/accounts.
- [ ] Measure hash and verify separately.
- [ ] Generate records before measuring verify.
- [ ] Warm up before collecting samples.
- [ ] Collect multiple samples and multiple batches.
- [ ] Report p50/p95/p99, min/max, and raw samples.
- [ ] Do not treat p99 from tiny sample counts as reliable.
- [ ] Sweep Argon2id memory/time/parallelism with guardrails.
- [ ] Sweep bcrypt cost incrementally.
- [ ] Sweep scrypt N/r/p and configure max memory.
- [ ] Sweep PBKDF2 PRF/iterations per policy.
- [ ] Validate cost bounds before benchmarking candidates.
- [ ] Run concurrency sweep with a bounded worker pool.
- [ ] Measure CPU, RSS/working set, queue wait, throughput, and error rate.
- [ ] Run on the smallest node/container capable of serving production.
- [ ] Benchmark login with rehashing and migration load separately.
- [ ] Do not reduce work factor to hit throughput.
- [ ] Set abort thresholds near OOM or excessive CPU throttling.
- [ ] Save benchmark report with enough metadata for reproduction.
- [ ] Review security properties, compliance, and SLO before approving policy.
- [ ] Version parameters and monitor post-rollout.

## 22. Conclusion

Parameter benchmarking enables choosing password KDF configurations based on **evidence from the deployment environment**, rather than copied numbers. Argon2id requires sweeping memory/time/parallelism; bcrypt requires sweeping cost factor; scrypt requires sweeping N/r/p and memory; PBKDF2 requires sweeping PRF/iterations. Because each parameter has distinct units and characteristics, they cannot be compared directly using a single number.

A valid benchmark must measure **hash and verify, latency percentiles, throughput, CPU/RAM, and concurrency** in an environment matching production constraints. It requires warm-up, multiple samples, recorded hardware/library versions, smallest-node validation, and simulation of the rehash phase. A good median with poor p99, or high throughput sitting right at the memory limit, are signals demanding investigation.

**Conclusion:** choose KDF configurations by combining **offline-guessing resistance goals, latency budgets, RAM/CPU, concurrent load, and operational viability**. Benchmarking provides the measurements; the threat model, cryptographic standards, and security reviews determine what is strong enough. Version the policy, roll out with monitoring, and re-benchmark whenever hardware or runtime changes to ensure the choice remains sound over time.
