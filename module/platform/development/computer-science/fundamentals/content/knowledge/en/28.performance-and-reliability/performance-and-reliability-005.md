# Benchmarking with Representative Load, Warm-up, and Reproducible Conditions

## 1. What questions does a benchmark answer?

In the **Performance and Reliability** chapter, **benchmarking** is the process of measuring a program or system's behavior under a **defined workload and controlled conditions**, then using the results to evaluate or compare. A benchmark is valuable when it answers a concrete question, such as:

- Does a new search algorithm reduce processing time on realistic data?
- Can the product API sustain 150 requests per second during peak hours?
- After adding caching, does latency for 95% of requests improve without increasing errors?
- Does the system maintain stable performance across an extended load window?

Those questions differ in **scope**, **load to generate**, and **metrics to observe**. Running a function on a laptop does not automatically prove a networked API will be faster. Conversely, a system-wide test rarely points directly to the slow line of code. Choose the measurement level matching the decision at hand.

A useful benchmark result must include at least four pieces of context:

1. **What was measured?** Code version, operations, and measurement boundaries.
2. **Under what load?** Data, request rate, concurrency level, and request distribution.
3. **Under what conditions?** Machine, configuration, environment, cache state, and warm-up phase.
4. **How were results summarized?** Measurement duration, collected samples, errors, variance, and comparison method.

There is no single “runtime” or “requests/sec” number valid for every situation. The goal is to produce **measurement evidence grounded in usage context**.

### 1.1. Distinguishing related activities

| Activity | Primary question | Example |
| --- | --- | --- |
| **Microbenchmark** | How long / what resources does a small operation take? | Comparing two lookup approaches in one data structure. |
| **Application/system benchmark** | How does the full application behave under a specific workload? | Measuring product-read API alongside database and cache. |
| **Load test** | How does the system handle expected traffic? | Generating 150 requests/second for 15 minutes. |
| **Stress test** | At what limit does the system start degrading or failing? | Ramping request rate until criteria are no longer met. |
| **Soak/endurance test** | Does performance degrade over long durations? | Monitoring memory, connections, and errors for many hours. |
| **Profiling** | Where are CPU time, memory, or I/O being spent? | Finding CPU-heavy functions or slow SQL queries. |

These activities can be combined: benchmarks measure differences, while profilers provide evidence to locate causes. This lesson focuses on three factors determining benchmark quality: **representative load**, **warm-up**, and **reproducible conditions**.

## 2. Designing representative load for real users and data

A benchmark is meaningful only within the bounds of the **workload** it simulates. If the real product executes reads, searches, and writes yet the test repeatedly hits a single cached URL, flattering numbers will not reflect real customer experience.

### 2.1. Workloads are multi-dimensional, not just request counts

| Load dimension | Question to answer | Example to specify |
| --- | --- | --- |
| **Operation types** | What actions do users perform? | View product, search, add to cart, checkout. |
| **Operation mix** | How often does each action occur? | 70% view, 20% search, 10% checkout. |
| **Input data** | What are size and diversity? | 1 million products; short/long queries; valid/invalid IDs. |
| **Accessed dataset** | Is access uniform or skewed toward certain records? | 20% of products get 80% of views, if real metrics support it. |
| **Arrival rate** | How many requests arrive over time? | 150 requests/sec average, with 300 requests/sec bursts. |
| **Concurrency** | How many requests or sessions are active at once? | Tens of in-flight requests; many sessions pausing between actions. |
| **User pacing** | Is there think time between actions? | Viewing a product then waiting several seconds before searching. |
| **Read/write ratio** | Do operations mutate data? | Reading catalog, creating orders, updating inventory. |
| **Dependencies** | Are database, network, cache, or other services involved? | Search calls search service; checkout hits DB and sandbox payment gateway. |
| **Data state** | Warm/cold cache; row counts; pagination? | First page differs from deep pages; cache hit differs from miss. |

The illustrative ratios in the table are **not default configs**. Build them from application logs, authoritative telemetry, business journeys, or documented forecast models. When sourcing data from production, scrub or anonymize sensitive fields before putting them into test environments.

### 2.2. Example: benchmarking an e-commerce application

Suppose a team needs to evaluate a retail system at a target load of **100 requests/second** in a staging environment. Illustrative scenario:

| Action | Expected share | Rate at 100 req/s | Input data variations |
| --- | ---: | ---: | --- |
| View product detail | 70% | 70 req/s | Popular/unpopular SKUs, cached/uncached products. |
| Search | 20% | 20 req/s | Frequent/rare keywords, result counts, result pages. |
| Place order | 10% | 10 req/s | Item counts, stock status, test payment methods. |
| **Total** | **100%** | **100 req/s** | Using prepared datasets and scripts. |

At 100 requests/second sustained accurately over a **10-minute steady measurement**, the load generator is expected to schedule **60,000 requests**. That is the count *scheduled to be sent*, not a guarantee the system will successfully complete all 60,000. Record sent, completed, failed, rejected, and dropped/unsent requests separately.

To keep the load representative, simulate additional real-world characteristics:

- **Access skew:** popular products are viewed far more often than rare ones; hitting a single product inflates cache hit rates artificially.
- **Dataset scale:** a database with 1,000 rows behaves very differently from millions of rows, especially if indexes mismatch or everything fits in RAM.
- **Business flows:** order creation must produce valid state; repeating one duplicate-key order endlessly may mostly test validation errors instead of success paths.
- **Independent test data:** each order uses a unique identifier; define reset/cleanup plans so data does not grow unboundedly across runs.
- **Error paths:** intentionally include a share of rejected, timed-out, or out-of-stock operations if in scope; report separately from happy paths.

Order creation or payment actions must run only in **test environments using sandbox accounts and mock services**, avoiding any impact on real transactions.

### 2.3. Arrival rate vs. virtual users

Two common load-generation models:

- **Closed-loop:** each virtual user sends a request, waits for a response, and only then sends the next (possibly with think time). When the server slows down, the request creation rate automatically drops.
- **Open-loop:** the load generator attempts to send requests on a schedule independent of response time, e.g., 100 new requests per second.

Closed-loop is useful for simulating interactive user behavior and active sessions. Open-loop is useful for testing service response to **external arrival rates**. Pick the model matching the question and ensure the generator has ample resources.

For instance, if a service stalls for 2 seconds, a closed-loop virtual user waits before sending its next request, reducing total incoming requests. If the tool only times started requests and ignores missed send slots, reports can **underestimate latency under overload**—a phenomenon commonly called **coordinated omission**. Under open-loop load, also record delayed or dropped sends if the generator falls behind schedule.

Under **steady-state** conditions, Little's Law links average work in the system with effective throughput and average residence time:

\[
L = \lambda W
\]

Where `L` is average requests currently in the system; `λ` is average completed requests per second when inflow and outflow balance; and `W` is average time a request spends in the system. For example, with **100 req/s** effective throughput and **0.3 seconds** average time in the system, we estimate about **30 requests** present on average. This relation **does not equate 100 req/s to 100 users** and must not be applied mechanically while queues grow continuously.

## 3. Choosing metrics: fast, stable, and correct

Reliable benchmarks measure both **performance** and **correctness/availability**. A system returning errors instantly can look low-latency, yet cannot be called responsive.

### 3.1. Core metrics

| Metric | Meaning | Pitfalls to avoid |
| --- | --- | --- |
| **Latency** | Duration of a request/unit of work | Specify start-to-end boundaries; separate client-perceived time from server processing. |
| **Throughput** | Work completed per unit time | Separate *offered load* (requests sent) from *achieved throughput* (actually completed). |
| **Error rate** | Share of failed or non-compliant requests | Record HTTP errors, timeouts, wrong outputs, and business errors by clear rules. |
| **Concurrency/in-flight** | Work currently executing simultaneously | Do not equate with logged-in users. |
| **CPU, memory, GC** | Processing resource usage and garbage collection | High CPU alone proves neither optimality nor failure; pair with throughput, latency, limits. |
| **Disk/network/database** | I/O, connections, queries, queues, lock waits | Missing these makes DB bottlenecks look like app CPU bugs. |

In web apps, name metrics explicitly: `latency_client` spans from generator send to receipt; `latency_server` may exclude network transit; `queue_wait` measures pre-processing queueing. These values are **not interchangeable**.

### 3.2. Percentiles and tail latency

A good average can hide very slow requests. **Percentiles** expose the distribution:

- **p50:** ~50% of samples have latency no greater than this threshold, per the tool's percentile convention.
- **p95:** ~95% of samples are no greater than this threshold; useful for tracking the slower tail beyond most requests.
- **p99:** ~99% of samples are no greater than this threshold; highlights a small fraction of very slow requests.
- **Max:** highest observed value; sensitive to noise and sample size yet useful for outlier investigation.

For example, a run with `p50 = 90 ms`, `p95 = 280 ms`, `p99 = 800 ms` shows most requests respond fast while the tail lags considerably. Never interpret `p99 = 800 ms` as “every request is at most 800 ms,” because ~1% of samples can be slower. Also remember percentile interpolation varies across tools, so compare using the **same calculation method**.

Percentiles are meaningful only with adequate sample counts collected over clear windows. With 100 requests, p99 swings wildly on just one or two observations. With tens of thousands of requests, figures stabilize, though **not all samples are independent**: many requests may share a single GC pause or network hiccup. Best practice is inspecting histograms, time-series spikes, and run-to-run variance.

**Do not compute latency solely on successful responses while discarding timeouts.** Under overload, filtering out failures makes fast survivors look rosy while many requests receive no answer. Publish failure rates and counts, timeout accounting rules, and all sample-exclusion criteria.

### 3.3. Set acceptance criteria before running

An illustrative set of criteria for a product-read flow could be:

| Condition | Example threshold |
| --- | --- |
| Scheduled arrival rate | 100 req/s during steady measurement window |
| Technical error rate | Below 0.5% |
| Client-side p95 latency | Below 300 ms |
| Client-side p99 latency | Below 800 ms |
| Load generator | Not CPU-saturated, no dropped scheduled iterations |
| System resources | No unbounded memory growth trend during measurement |

These are **examples only**, not universal standards. Real thresholds must derive from user needs, SLOs/SLAs if any, and service constraints. When comparing two versions, keep criteria and measurement setups identical.

## 4. Warm-up: why does the first run often differ?

**Warm-up** is the process of bringing a system to a defined state before collecting samples used to evaluate a scenario. This matters because programs can run slower or faster depending on **prior state**.

Common causes:

| Component | What happens early in a run | Impact on measurement |
| --- | --- | --- |
| **Runtime/JIT** | Some runtimes compile or optimize hot code after initial executions | Early calls do not represent steady-state execution. |
| **Application cache** | Cache starts empty and gradually populates | Miss/hit ratios and latency shift over time. |
| **Database and OS** | Data/index pages are loaded into buffer pools/page caches | Initial accesses may require disk reads. |
| **Connections** | Building connection pools, TLS handshakes, authentication | Setup cost incurred before connection reuse begins. |
| **Container/app** | Loading modules, initializing objects, starting services | First invocations can be markedly slower. |
| **CPU and hardware** | Clock frequencies, thermals, power limits adapt under load | Results affected by power modes, heat, or throttling. |
| **GC and allocation** | Garbage collection cycles may not appear in very short runs | Short-run tail latency can differ from long-run tail latency. |

Not every runtime uses JIT; standard CPython, for instance, lacks JVM-style JIT optimization. Nor is warm-up a cure-all for noise: network, data, and background load can still fluctuate afterward.

### 4.1. Cold-start vs. steady-state measurement

**Cold-start benchmarks** measure fresh startup or unpopulated data/cache scenarios: e.g., time for a container to serve its first request or fetching uncached items. **Steady-state benchmarks** measure once initialization phases have passed under defined conditions.

Both are valid **when matched to the question**. A serverless function requiring fast first-request response must not discard cold starts. For long-running services, steady state may matter more for daily traffic sizing. Separate the two scenarios instead of warming up and claiming cold-start performance.

### 4.2. Controlled warm-up workflow

```mermaid
flowchart LR
    A["Prepare environment and data"] --> B["Start service"]
    B --> C["Gradual ramp-up"]
    C --> D["Warm-up at target load"]
    D --> E{"Steady-state criteria met?"}
    E -->|No| D
    E -->|Yes| F["Measure over fixed interval"]
    F --> G["Record results, resources, and errors"]
```

An illustrative schedule for measuring an API at **100 req/s**:

1. **Preparation:** deploy the exact build, load data, and reset state per scenario.
2. **Ramp-up:** over 1 minute, climb smoothly from low load to 100 req/s to avoid an unintended startup spike.
3. **Warm-up:** run the workload with identical operation mix and data for at least an initial observation window, e.g., 3 minutes; **exclude these samples from steady-state results**.
4. **Stability check:** compare consecutive windows for throughput, latency, cache hit rate, CPU, and GC; check for systematic drift, growing backlog, or abnormal errors.
5. **Measurement:** once criteria are met, collect data for the planned 10 minutes; mark window boundaries clearly.
6. **Artifact capture:** record start/end timestamps of each phase, metrics, and environment state.

No fixed warm-up duration fits all software. “3 minutes” is purely illustrative; a workload might need seconds or longer. What matters is **predefined phase-transition criteria**. For example: cache hit ratio and latency across recent windows show no systematic trend, CPU is no longer rising from initialization, and pools are ready. If stability is not reached within the allotted time, report that finding instead of silently extending until numbers look pretty.

### 4.3. Warm-up must not alter the problem

Common distortions:

- Warming up on one product and measuring only that product: reflects a hyper-hot cache, not real access skew.
- Warming up with 100% reads while measurement includes heavy writes: database, indexes, and caches are not prepared under target conditions.
- Testing version A with a cold cache and version B with a warm cache: an unfair comparison.
- Excluding warm-up even though **real requirements** demand fast responses immediately post-deploy: hides an important piece of user experience.
- Overly long warm-up triggers CPU throttling or bloats test data: measurement inherits unintended artifacts.

Explicitly specify the **cache policy**: flush caches before each run for cold measurements, or populate caches via a defined distribution and conditions for warm measurements; collect cache hit rate to verify. Avoid flushing caches mid-measurement during steady state unless cache invalidation is part of the target workload.

## 5. Reproducible conditions: turning measurements into verifiable experiments

A trustworthy benchmark includes enough detail for others to **repeat the same procedure and understand reasonable variance**. Reproducibility does not mean every run yields identical digits: schedulers, hardware, networks, and background daemons introduce variance even when configuration is unchanged.

### 5.1. What must be fixed or recorded

| Condition group | Information to record |
| --- | --- |
| **Code and build** | Commit/tag, dependency versions, optimization flags, exact artifact/container image digest. |
| **Runtime** | Language and version, JVM/Node/Python runtime, GC settings, runtime flags. |
| **Machine and OS** | CPU model, core count, RAM, architecture, OS/kernel version, disk type, container limits. |
| **Allocated resources** | CPU quota, memory limit, replica count, thread pools, connection pools. |
| **App configuration** | Feature flags, timeouts, retries, batch sizes, cache policy, log level. |
| **Dependencies** | Versions/configs of database, search, queue, cache, mock or sandbox services. |
| **Data** | Scale, DB schema and indexes, key distribution, data generation seed, pre-test state. |
| **Load** | Tool version, scripts, RPS/concurrency, operation mix, think time, ramp-up/warm-up/measurement durations. |
| **Network** | Generator placement relative to server, network latency, bandwidth limits if any. |
| **Measurement context** | Timestamp, background jobs, shared tenancy load, power/thermal policy if impactful. |

On personal machines, at least try to close heavy background apps and keep consistent power settings. In the cloud, identical VM types do not guarantee identical underlying hardware or noisy-neighbor load; run multiple repeats and log environment metadata. **Never compare a dev laptop against a differently configured server as if only code changed.**

### 5.2. Benchmark run manifest template

Illustrative example of documented run settings; values are **hypothetical**:

```yaml
benchmark_id: catalog-100rps-2026-11-29
application:
  build: <specific-commit-or-digest>
  replicas: 2
  cpu_limit_per_replica: "2 vCPU"
  memory_limit_per_replica: "2 GiB"
dependencies:
  database: "PostgreSQL - specify version and config"
  cache: "Redis - specify version and config"
dataset:
  products: 1000000
  seed: 2026
  cache_policy: "warmed per workload"
workload:
  arrival_rate: "100 req/s"
  operation_mix: "read 70%, search 20%, checkout 10%"
  ramp_up: "1 min"
  warm_up: "3 min; verify stability before measuring"
  measurement: "10 min"
environment:
  generator: "dedicated host; specify specs and tool version"
  network: "specify generator and server placement"
results:
  offered_requests: "record scheduled and sent counts"
  completed_requests: "record completed count"
  errors: "record counts and error types"
```

Fields in the YAML block above are a **documentation template**, not a universal configuration for any specific tool. During real runs, substitute exact values and archive raw results, active configs, scripts, and sample-handling rules. For factors intentionally varied between A and B, record each version separately.

### 5.3. Isolating independent variables from confounders

Suppose you want to know whether **changing a database index** speeds up product queries. The independent variable is the index set; factors like data volume, key distribution, database config, load rate, and cache state must be held equivalent or controlled. If you simultaneously add an index, double RAM, and cut load from 100 req/s to 50 req/s, you cannot attribute the improvement to the index.

In practice, hard-to-control variables like thermals, cloud noise, or GC still fluctuate. Handle this by **running multiple independent trials**, saving raw data, comparing distributions rather than single averages, and acknowledging uncertainty.

## 6. Hands-on: a simple Python microbenchmark

The following example times processing integer lists using Python's standard library. Its goal is illustrating **seeded input preparation, warm-up, repeated trials, and result summary**. This is an in-process microbenchmark and **does not simulate API load, network, database, or concurrent users**.

```python
import random
import statistics
import time


def sort_and_get_min(items):
    # Create a sorted list and read the first element.
    return sorted(items)[0]


def generate_data(seed=42):
    rng = random.Random(seed)
    return [rng.sample(range(100_000), 500) for _ in range(100)]


def run_batch(dataset):
    # Perform 100 operations per batch to reduce the relative
    # impact of single clock-read overhead.
    checksum = 0
    for items in dataset:
        checksum += sort_and_get_min(items)
    return checksum


dataset = generate_data()
expected_checksum = run_batch(dataset)

# Warm-up phase: execute with identical data shape, excluded from results.
for _ in range(5):
    assert run_batch(dataset) == expected_checksum

durations_ms = []
for _ in range(20):
    start = time.perf_counter_ns()
    result = run_batch(dataset)
    end = time.perf_counter_ns()
    assert result == expected_checksum
    durations_ms.append((end - start) / 1_000_000)

print(f"Median per batch (100 ops): {statistics.median(durations_ms):.3f} ms")
print(f"Observed range: {min(durations_ms):.3f} - {max(durations_ms):.3f} ms")
print(f"Batches measured: {len(durations_ms)}")
```

Here `perf_counter_ns()` is an appropriate timer for durations; only the **difference** between two readings is meaningful. Each entry in `durations_ms` is the **duration of 100 operations**, not single-request latency. `median(durations_ms)` gives a typical batch time; min-to-max range shows observed spread, not a statistical confidence interval.

**Limitations of this example:**

- A 5-iteration warm-up merely demonstrates the step and does not prove runtime stability; inspect trends over time to choose suitable criteria.
- Keeping input fixed helps compare algorithms, yet can make CPU caches and branch predictors behave differently than under varying real data.
- `sorted(items)[0]` incurs allocation and sorting costs; if the goal is merely finding the minimum element, this is not the optimal algorithm. To compare against `min(items)`, use identical input, verify equivalent results, and run multiple trials.
- For very short snippets, loop, interpreter, and timer overhead can dominate; increase batch size or use a specialized benchmarking tool.
- Repeated runs inside one process are not wholly independent; repeat across fresh process invocations if assessing launch-to-launch variance.

A complementary option is `timeit` for comparing small expressions, as it reduces common timing pitfalls. Still, `timeit` does not replace representative data, warm-up phases, correctness checks, or system-level benchmarking.

## 7. Hands-on: building a system load-testing pipeline

For a retail API, design a **repeatable execution script** rather than clicking manually a few times. Tools such as k6, JMeter, or internal load generators can execute the plan; the specific tool matters less than answering the right measurement question.

### 7.1. Phased load profile

```text
Goal: measure steady state at 100 req/s

Phase 0 - Preflight
  - Verify health, app version, test dataset.
  - Verify load generator can issue full rate with spare resources.

Phase 1 - Ramp-up (1 minute, no conclusion sampling)
  - Gradually increase rate to 100 req/s.

Phase 2 - Warm-up (e.g., 3 minutes, or until stability threshold)
  - Operation mix: view 70%, search 20%, checkout 10%.
  - Watch cache hit rate, CPU, errors, latency, connection pools.

Phase 3 - Measure (10 minutes, primary sampling)
  - Maintain send schedule and operation mix from Phase 2.
  - Collect latency, throughput, timeouts, business errors, resources.
  - Record sends falling behind schedule or dropped.

Phase 4 - Post-run
  - Lock measurement window strictly to Phase 3 timestamps.
  - Archive manifest, raw data, logs, dashboards, data state.
```

To avoid accidentally measuring only the load generator, monitor both **load generator hosts** and **server hosts** simultaneously. If the generator runs out of CPU, fails to keep the request schedule, or saturates its network, the test does not prove server limits. If incoming load causes queues to grow continuously, record that state instead of calling the system “stable.”

### 7.2. Verify correctness alongside latency

A script must not check only HTTP `200`. Validate business-appropriate invariants:

- API returns valid schema, required fields, and matching product IDs.
- Search queries do not return stale cached results outside policy or mismatched datasets.
- Order-creation flow returns valid order IDs, accurate totals, and no duplicate orders on retries.
- Request timeouts, network errors, and malformed responses are counted under clear rules.

An optimization test ignoring wrong outputs misses the goal. “Faster” is meaningful only when **functional equivalence** and reliability still hold.

## 8. Comparing baseline and new version fairly

A **baseline** is the control result on a chosen configuration/version. To conclude a code change improves performance, test both versions with the **same workflow, same workload, and near-equivalent conditions**.

Illustrative hypothetical results at target **100 req/s**, post-warm-up:

| Metric | Version A (baseline) | Version B (modified) |
| --- | ---: | ---: |
| Offered load | 100 req/s | 100 req/s |
| Completed throughput | 99.8 req/s | 99.9 req/s |
| p50 latency | 85 ms | 70 ms |
| p95 latency | 270 ms | 170 ms |
| p99 latency | 560 ms | 330 ms |
| Error rate | 0.2% | 0.1% |
| Average CPU | 68% | 61% |

In this example, p95 drops from 270 ms to 170 ms, corresponding to:

\[
\text{p95 reduction} = \frac{270 - 170}{270} \times 100\% \approx 37.0\%.
\]

This is only a **hypothetical data table**; a single run cannot establish that the change will consistently yield that improvement. Nor can lower CPU alone prove version B is always cheaper without considering configuration, provisioned resources, and processing volume.

### 8.1. Multiple repeats and order control

A comparison plan might follow:

1. Run benchmark A after environment reset/prep, warm-up, and measurement.
2. Run B with identical workflow and conditions.
3. Repeat multiple times, optionally alternating **A–B–B–A** to mitigate time-drift effects.
4. Aggregate **per run**: median and spread of p95, p99, throughput, error rate; retain raw measurements for investigation.
5. If run-to-run variance is high, increase trials, investigate causes, or apply suitable statistical methods before concluding.

Never compare B's fastest run against A's slowest run. Never report “B is 37% faster” while hiding increased errors, lower throughput, or testing only one query path. If offered load fails to meet criteria on a run, mark it **invalid benchmark conditions** rather than silently discarding it without pre-defined exclusion rules.

### 8.2. Interpretations requiring caution

**Latency drops while throughput stays flat:** may improve user experience at fixed load, yet does not prove maximum capacity rose. Run limit-finding tests if that is the question.

**Throughput rises while p99 worsens:** the system processes more total work yet the slowest requests suffer worse experiences; evaluate against SLOs and importance of those requests.

**System-wide p95 looks better:** could simply reflect a higher share of cheap requests. Report per operation/endpoint alongside the defined workload mix.

**Zero errors over 10 minutes:** does not prove stability over days. If concerned about memory leaks, backlog accumulation, connections, or data growth, run an appropriately long soak test.

## 9. Common benchmark design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Dataset too small or uniform | High cache hits, hides index or hard-query costs | Build data with representative scale and distribution. |
| Measuring a single request or run | Results dominated by noise and initial state | Collect many samples, multiple runs, track variance. |
| Mixing warm-up into measurement | Startup overhead pollutes steady-state metrics | Record phase boundaries and filter samples by objective. |
| Always discarding cold starts | Fails to assess first requests post-deploy | Measure cold start as its own scenario when needed. |
| Changing CPU/RAM or config between A and B | Conflates code impact with environment changes | Hold constant or log every changed variable. |
| Not verifying actual sent load | Good numbers because generator under-delivered | Track offered load, actual send rate, and dropped iterations. |
| Looking only at successful latency | Timeouts and failures are masked | Report errors, timeouts, and wrong results too. |
| Using only averages | Tail latency is hidden | Inspect p50/p95/p99, histograms, and time trends. |
| Saving dashboard screenshots without configs | Impossible to repeat or verify results | Archive scripts, commits, inputs, manifests, raw samples. |
| Blending diverse request types | Fast paths drown out slow paths | Break down by endpoint, task type, and total mix. |

Above all, **benchmarking and optimization must preserve correctness**. If a code change returns wrong prices or skips authentication, lower latency numbers do not represent a better version.

## 10. Pre-publication checklist

Before comparing or sharing a report, answer these questions:

1. **Goal:** is the benchmark measuring an algorithm, an API, or a full system? What decision rests on it?
2. **Workload:** are data, operation mix, arrival rate, and concurrency clearly documented? Why are they representative?
3. **Path:** are relevant dependencies—database, cache, network—exercised accurately?
4. **Warm-up:** are cold start and steady state separated? What are warm-up duration and exit criteria?
5. **Environment:** are source code, runtime, infra, data, configs, and tool versions recorded?
6. **Measurement integrity:** did the generator send full target load without saturating? Did the system accumulate backlog?
7. **Metrics:** are tail latency, actual throughput, timeouts, error rate, and resources reported?
8. **Reproducibility:** are raw results, rerun instructions, and multi-run comparisons included?
9. **Interpretation:** are limitations, noise sources, and inter-run differences disclosed?
10. **Correctness:** do both baseline and modified versions satisfy functional requirements?

## 11. Review questions and practice exercises

### Question 1 — Unrepresentative load

A team tests 500 req/s by repeatedly calling one URL returning cached static data. From that result, can they conclude the checkout service handles 500 orders/second?

**Hint:** No. Those are two different workloads in code paths, writes, dependencies, error rates, and cache behavior. Test the checkout flow at target load and verify business outcomes.

### Question 2 — Reading p99 figures

A measurement reports `p99 = 900 ms` and `p50 = 80 ms`. What does this indicate about user experience? Can you claim no request exceeded 900 ms?

**Hint:** Most requests are fast while the tail is slow; you cannot guarantee every request stays below p99.

### Question 3 — Comparing two versions

Version A is measured with a cold cache; version B is measured after 30 minutes of hitting the same product. B shows 40% lower p95. State two reasons you cannot attribute the full reduction to code changes and propose a fairer measurement.

**Hint:** Cache state and warm-up are unequal; reset or standardize caches before each run, measure cold/warm separately, and run controlled repeats.

### Question 4 — Send rate vs. concurrent requests

A steady-state service completes 80 req/s on average, with each request staying in the system 0.25 seconds on average. Use Little's Law to estimate average concurrent requests inside the system.

**Hint:** `L = 80 × 0.25 = 20` requests on average. This is not the number of logged-in users.

### Question 5 — Designing a repeatable benchmark

Write a benchmark manifest for a search API covering commit, database size, keyword distribution, arrival load, warm-up and measurement durations, p50/p95/p99 results, errors, and tool versions. If possible, propose at least three independent runs and how to assess variance across them.

**Hint:** Document which factors are held constant and which are intentionally varied; keep scripts and per-run results rather than a single final number.

## 12. Summary

**Representative load** answers questions about real-world usage rather than just an easy best-case path. **Warm-up** defines the measured system state and separates startup costs from steady state when required. **Reproducible conditions** enable fair comparisons, variance investigation, and verification of conclusions. Combining these three pillars with correctness checks, tail-latency statistics, actual throughput, error rates, and repeated trials yields trustworthy benchmarks for performance and reliability decisions.
