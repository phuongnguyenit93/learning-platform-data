# Distinguishing Algorithmic Efficiency from System-Wide Performance

In the **Performance and Reliability** chapter, it is important to distinguish between two questions that look similar:

- **Is the algorithm efficient?** As the input size grows, how much computation, memory, and resources does the solution consume within a chosen model?
- **Does the whole system respond well?** Under real hardware, data, user count, network, database, and actual load conditions, how fast, stable, and compliant with commitments do users receive results?

An algorithm with good time complexity does not necessarily produce a low-latency application. Conversely, an application may respond quickly at small scale even if it uses an algorithm whose cost grows very sharply as data scales up. To evaluate properly, one must connect **algorithmic thinking, data structures, and information representation** with how a program executes on **CPU, memory, operating system, network, database, and deployment infrastructure**.

## 1. Two levels of evaluation: algorithm and system

**Algorithmic efficiency** is usually studied by expressing the amount of work in terms of the input size `n`, for example:

- Time: number of comparisons, element accesses, or processing steps.
- Space: amount of auxiliary memory and how that memory grows with `n`.
- Number of I/O operations or external memory accesses when the model accounts for them.
- Average-case, worst-case, or amortized cost, depending on assumptions.

**System performance** measures the behavior of a service in an operational context:

- **Latency:** how long a single request takes to complete.
- **Throughput:** how many requests or units of work complete per unit of time.
- **Resource utilization:** CPU, RAM, disk I/O, network bandwidth, connections, and queues.
- **Tail latency:** latency at high percentiles, such as p95 or p99, reflecting the slow group of requests.
- **Scalability and stability:** behavior as request count or data size increases, as well as the ability to uphold commitments during failures or overload.

| Criterion | Algorithmic efficiency | System-wide performance |
| --- | --- | --- |
| Subject | Algorithms, data structures, specific operations | Request flow traversing multiple components |
| Primary inputs | `n`, data distribution, cost model | Workload, environment, concurrency, real data |
| Common metrics | `O(n)`, `O(n log n)`, `O(n)` memory | ms/request, requests/s, p95, CPU %, RAM, IOPS |
| Verification method | Analysis, proof, microbenchmark | Profiling, tracing, load testing, operational metrics |
| Typical question | “When `n` doubles, how does the work grow?” | “When 500 users access concurrently, does the API keep p95 within target?” |
| Easily overlooked aspects | Constant factors, locality, memory allocation, and I/O | Algorithmic causes driving up cost as data grows |

A complete evaluation usually requires **both perspectives**. Big-O guides solution selection and growth forecasting; system measurement shows what actually limits the service in an operational environment.

## 2. What does algorithmic complexity tell us?

Big-O notation describes an **asymptotic upper bound** of a cost function under stated assumptions. When saying “an algorithm takes `O(n)` time,” it means that for sufficiently large `n`, the step count is bounded above by a constant times `n`. Big-O is neither a runtime measurement in milliseconds nor does it automatically describe the average case or worst case if the author does not specify.

Common notations:

| Notation | Typical example | Meaning in a typical model |
| --- | --- | --- |
| `O(1)` | Accessing an array element by valid index | Number of operations does not grow with `n` |
| `O(log n)` | Binary search on a sorted sequence | Number of steps grows very slowly with scale |
| `O(n)` | Traversing all `n` elements | Number of steps grows linearly |
| `O(n log n)` | Some comparison-based sorting algorithms | Grows faster than linear but slower than quadratic |
| `O(n²)` | Comparing every pair of elements with two loops | Number of comparisons can grow quadratically |
| `O(2^n)` | Enumerating all subsets of `n` elements | Grows very rapidly when `n` is large |

Besides `O`, there are `Ω` (asymptotic lower bound) and `Θ` (asymptotic tight bound). For example, an algorithm that traverses all `n` elements once can take `Θ(n)` operations in an appropriate step-counting model. When analyzing, one must clearly state the unit of measurement, input type, and execution conditions.

### 2.1. Big-O ignores constant factors, but computers do not

Suppose two processing approaches have model costs:

```text
A(n) = 100n
B(n) = n²
```

For `n = 10`, we have `A(10) = 1,000` and `B(10) = 100`: approach `B` requires fewer steps under the model. For `n = 1,000`, `A(1000) = 100,000` while `B(1000) = 1,000,000`: the linear approach starts to have a clear advantage. These are only illustrative step counts, not directly converted to time.

This leads to two lessons:

1. **Small data and large data may have different optimal choices.** Data structure initialization, memory allocation, or library calls can dominate loop cost.
2. **Do not ignore constants in real benchmarks.** An integer comparison and a disk access might both be counted as one “step” in an overly simplistic model, yet their real-world time costs differ vastly.

### 2.2. Trade-off between time and memory

Consider checking whether multiple keys belong to a dataset:

```python
items = list(range(10_000))
queries = [9_999, -1, 2_500, 99_999]

# No auxiliary structure needed; each membership check can scan O(n).
results_list = [q in items for q in queries]

# Building a set takes O(n) time and O(n) auxiliary memory
# on average in the typical case.
lookup = set(items)
results_set = [q in lookup for q in queries]
```

With a Python list, checking `q in items` takes `O(n)` time in the worst case. With a `set`, lookups usually have `O(1)` average cost, though `O(1)` is not guaranteed in all cases, while paying construction and memory costs. For a **single lookup**, creating a `set` may not be worthwhile. For **thousands of lookups on the same data**, the preparation cost can pay off.

A simple decision table:

| Situation | Appropriate consideration |
| --- | --- |
| Single lookup on a few elements | A simple list may be good enough |
| Repeated lookups many times | Spending memory for a `set` or `dict` may be worthwhile |
| Sorted data, rarely changing | Binary search can help without an extra `set` |
| Limited memory, very large data | Factor in memory cost, cache, storage, or streaming algorithms |
| Data must be fetched from another service | Network time can outweigh differences between data structures |

**Algorithmic efficiency is not just about time.** Allocating too much memory can increase garbage collection pressure, reduce cache effectiveness, or even cause paging or out-of-memory errors. In that case, optimizing time by using more memory can degrade overall performance.

## 3. Why can a good algorithm still produce a slow API?

An HTTP request can pass through many components. The CPU time spent running a function is only one part of the total response time:

```mermaid
flowchart LR
    U[User] --> N[Internet / network]
    N --> G[Gateway / load balancer]
    G --> A[Application]
    A --> DB[(Database)]
    A --> X[External service]
    A --> C[(Cache)]
    DB --> A
    X --> A
    C --> A
    A --> G
    G --> U
```

Components can execute sequentially or in parallel. Along a purely sequential path, request latency is roughly the sum of each step's duration, including waiting time:

```text
T_request ≈ T_network + T_queue + T_application
          + T_database + T_external_services + T_serialization
```

This is an **explanatory model**, not a formula to apply mechanically to every system. Overlapping or parallel steps affect total time. When measuring, you must identify start/end boundaries and avoid double-counting nested intervals.

| Source of latency | Examples | Why Big-O of a single function is not enough |
| --- | --- | --- |
| CPU | Parsing data, computation, encryption | Execution also depends on instruction set, language, JIT, and constants |
| Memory | Allocation, copying, cache miss, garbage collection | Random access can be slower than contiguous access |
| Disk and OS | File read/write, sync, context switch | Depends on I/O, CPU scheduler, and filesystem |
| Network | Round trip, DNS, TLS, packets, packet loss | Network waiting is outside a function's operation count |
| Database | Scan, join, index, lock, transaction | Queries and contention depend on execution plan and data |
| Queues | Waiting for a free worker or connection | Latency rises with load level and serving capacity |
| External services | Payment, auth, messaging APIs | Limited by third-party services and timeouts |
| Caching | Cache hit/miss and refresh | Duration varies by cache state and data freshness |

An `O(1)` function can still take hundreds of milliseconds if each call has to wait on the network. Conversely, an `O(n)` loop over a few hundred elements in RAM can complete very quickly.

### 3.1. N+1 queries: a performance bug at the data boundary

Suppose you need to display a list of 50 orders along with customer names. The first implementation runs one query to fetch the orders, then one query per order to fetch the customer:

```python
# Pseudocode: 1 query for orders and N queries for customers
orders = db.fetch_orders(limit=50)
for order in orders:
    order.customer = db.fetch_customer(order.customer_id)
```

This is the **N+1 query** pattern. Even though the loop processing each order is simple, most of the time may be spent on round trips to the database and waiting for results. An alternative can be joining or fetching the needed customers in a batch:

```python
# Pseudocode: depends on data access layer capabilities and schema.
orders = db.fetch_orders(limit=50)
ids = {order.customer_id for order in orders}
customers = db.fetch_customers_by_ids(ids)
for order in orders:
    order.customer = customers[order.customer_id]
```

The batch approach still requires considering query size, parameter limits, missing data, pagination, and result assembly cost. Optimizing the number of round trips is often helpful, but concluding how much speed improves requires measuring on representative data.

### 3.2. Locality and memory access cost

Two algorithms with the same Big-O can differ significantly in runtime due to how they access data. Traversing a contiguous array generally leverages locality and CPU caches better than traversing linked structures scattered in memory. An algorithm performing fewer comparisons yet allocating very many objects can be slower than one performing more contiguous arithmetic steps.

Therefore, when processing large data, pay attention to:

- **Data layout:** whether data is contiguous or scattered; object size and data structure layout.
- **Cache:** the fraction of data served from CPU cache, RAM, application cache, or requiring external access.
- **Allocation:** frequency of allocations/deallocations and garbage collection pressure.
- **Vectorization and parallelism:** whether operations can exploit SIMD, multiple cores, or GPUs.
- **I/O:** whether data resides in RAM, on disk, or must travel over the network.

The simpler a Big-O model is, the more explicitly its limitations must be stated when interpreting experimental results.

## 4. Local speedup vs. system-wide improvement: Amdahl's Law

Speeding up one component does not speed up the entire program by the same factor. If the part to optimize accounts for a fraction `p` of the initial time, and that component is sped up by a factor `s`, while the other parts remain unchanged, **Amdahl's Law** gives the overall speedup:

```text
Speedup_total = 1 / ((1 - p) + p / s)
```

For example, a request takes 400 ms, consisting of:

- 120 ms of optimizable CPU processing, i.e., `p = 120/400 = 0.30`.
- The remaining 280 ms spent on I/O, queues, and unchanged steps.
- If the CPU part is sped up **4x**, the new CPU time becomes 30 ms.

Then the expected total time is `30 + 280 = 310 ms`; the overall speedup ratio is only about `400/310 ≈ 1.29x`, even though the CPU section is 4x faster. If the CPU part were sped up infinitely under the same assumptions, the upper bound on overall speedup would only be `1/(1 - 0.30) ≈ 1.43x`.

| Processing part | Before | After 4x CPU optimization |
| --- | ---: | ---: |
| CPU within optimization scope | 120 ms | 30 ms |
| Remaining parts | 280 ms | 280 ms |
| **Total** | **400 ms** | **310 ms** |

The core assumption is that the unoptimized portion **does not change** and steps do not overlap differently than before. In practice, reducing CPU usage can alter resource contention or load patterns, so re-measurement is required.

**Practical rule:** Before optimizing a function because its algorithm looks “ugly,” measure what share of time or resources it actually consumes across the entire workflow. This is why profiling and distributed tracing matter.

## 5. Latency, throughput, and queues are different concepts

**Latency** is the time a unit of work waits and is processed from a chosen start point to a chosen end point. **Throughput** is the number of units completed within a period of time. A system can have high throughput while some users still wait a very long time.

For instance, a service handling 1,000 requests/second with a p99 of 4 seconds can deliver a poor experience to the slowest 1% of requests, depending on the product type. Conversely, a compute-heavy operation can have high latency yet throughput well suited to business goals.

### 5.1. P50, p95, p99, and mean

Given the durations of completed requests within a measurement window:

- **p50** is the 50th percentile, representing the median of the measured set.
- **p95** is the 95th percentile, where roughly 95% of values do not exceed this threshold under the chosen percentile calculation method.
- **p99** describes the slower tail of the distribution.
- **Mean** is the arithmetic average, which can be skewed upward by a few extremely long waits.

No single metric captures every angle. You should inspect error rate, timeouts, traffic volume, segmented latency, and sample size. In particular, timed-out or rejected requests must not vanish from reports simply because they lack a successful completion duration.

Illustrative example: a service handles most requests in around 60 ms, yet a small number of requests wait for seconds due to table locks. The mean can obscure the experience of slow users; high percentiles and per-request tracing help reveal the issue.

### 5.2. Queues and rising load

When the request arrival rate approaches serving capacity, queues readily build up and waiting time surges, even though the algorithmic cost for **a single request** has not changed.

In a stable system, Little's Law expresses the relationship:

```text
L = λ × W

L: average number of work items in the system
λ: average arrival/completion rate at steady state (units/second)
W: average time an item spends in the system (seconds)
```

If `λ = 100 requests/second` and `W = 0.2 seconds`, then `L = 20 requests` on average are inside the measured system boundary (which may include both waiting and active processing). The number 20 **does not mean** exactly 20 CPUs or workers are needed; the nature of the work and how waiting occurs determine resource needs.

When traffic exceeds serving capacity over a sustained period, you cannot assume a steady state with bounded queues. In that situation, you need load shedding, concurrency limits, capacity scaling, backpressure, or feature adjustments rather than just optimizing a loop.

### 5.3. Is adding more workers always better?

No. Adding workers can increase throughput when spare resources exist and the work allows parallel execution. However, adding too many workers can increase:

- Contention on database connections, data locks, and caches.
- Context switching or CPU competition.
- Per-request memory usage and garbage collection pressure.
- Retries, timeouts, and extra traffic from cascading overload.

You need to find the suitable load region through testing while observing both latency and throughput. If the database is the bottleneck, adding application workers may simply push more requests into the database's queue.

## 6. Worked example: choosing optimizations based on the actual bottleneck

An API returns a list of orders. The team measures a representative request under stable test load and obtains **illustrative hypothetical** timings:

| Sequential step | Initial time |
| --- | ---: |
| Application algorithm processing | 2 ms |
| 10 sequential DB queries, ~15 ms each | 150 ms |
| External service call | 35 ms |
| Serialization and returning response | 8 ms |
| **Total** | **195 ms** |

Two options are proposed:

**Option A — Optimize the application algorithm:** reduce 2 ms down to 1 ms while other components remain unchanged. Expected total `194 ms`, only about 0.5% better.

**Option B — Optimize the database access path:** consolidate the queries reasonably into one query taking about 25 ms under test conditions, keeping other parts unchanged. Expected total `2 + 25 + 35 + 8 = 70 ms`, roughly a 64% reduction from the baseline.

Both post-optimization figures are meaningful only under **measured assumptions**. Consolidating queries can change CPU/DB load, memory, pagination, or execution plans; benchmarks and correctness tests must be run before drawing conclusions.

This example clarifies the difference between:

- **Optimizing an algorithm:** choosing a computation with fewer steps or less memory.
- **Optimizing a system:** reducing cost along the path users actually wait on, even if in-application computation stays the same.
- **Optimizing for load:** addressing bottlenecks that emerge under real traffic and data, which can differ from testing a single isolated request.

## 7. Measuring properly to avoid gut-feel optimization

Performance optimization should follow an evidence-driven loop:

```mermaid
flowchart TD
    A[Define goals and workload] --> B[Measure baseline]
    B --> C[Analyze profile / trace / metrics]
    C --> D[Form hypothesis about bottleneck]
    D --> E[Make controlled change]
    E --> F[Re-measure and test correctness]
    F --> G{Meets goal without degrading other metrics?}
    G -- No --> C
    G -- Yes --> H[Record results and monitor]
```

### 7.1. Describe the workload before measuring

A reliable measurement must specify:

1. **Data:** size, distribution, skew, duplicate record rate, and cache state.
2. **Traffic:** requests/second, concurrency rate, test duration, and load spikes.
3. **Operation mix:** reads/writes, searches/sorts, lightweight vs. resource-intensive requests.
4. **Environment:** CPU/RAM specs, network region, runtime version, DB, replica count, debug vs. production mode.
5. **Targets:** e.g., “p95 under 300 ms at 200 requests/s and error rate below 0.1%,” if that is the team's chosen commitment.
6. **Measurement boundary:** from when the gateway receives the request to when the response is returned, or just a single function's duration?

Do not compare two versions when one has a warm cache and the other a cold cache, or when small data is used for the new version and large data for the old version. If the software has multiple operational states, measure those states separately.

### 7.2. Microbenchmarking in Python

Microbenchmarking is useful when comparing two ways of doing the same task, but it does not replace end-to-end measurement. The following example compares lookup time on a `list` and a `set` in a repeated-query scenario:

```python
from timeit import repeat

items = list(range(10_000))
queries = [9_999, -1] * 100
lookup = set(items)

def search_list():
    return sum(value in items for value in queries)

def search_set():
    return sum(value in lookup for value in queries)

list_times = repeat(search_list, number=1, repeat=5)
set_times = repeat(search_set, number=1, repeat=5)

assert search_list() == search_set()
print("list (best s):", min(list_times))
print("set  (best s):", min(set_times))
```

Read the results in proper context:

- The `set` was created **before measurement**, so `search_set` time excludes construction cost and extra memory. To evaluate a single lookup, you must measure preparation too.
- `min` across runs is one way to view the best time in a small sample, not a confidence interval or production guarantee. Inspect the distribution across many runs when rigorous conclusions are needed.
- Results depend on Python/runtime, CPU, machine state, and data types; never claim a fixed speedup for every machine.
- For I/O-bound programs, microbenchmarks do not measure network, DB, queues, or behavior under concurrent load.

To measure a service, use appropriate load-generation tools and metrics/tracing collection. Do not take the runtime of a Python loop as representative of an API's response time.

### 7.3. When to use profiling, tracing, and metrics

| Tool | Question answered | Example signal |
| --- | --- | --- |
| **Profiler** | Which functions or call paths concentrate CPU time or resources? | Parsing function consumes a large share of CPU |
| **Distributed tracing** | Which step or service is the request waiting on? | 12 small DB spans executed sequentially |
| **Metrics/time series** | How does system behavior vary over time and load? | p99 rises alongside DB connection count |
| **DB query plan** | How does the query use indexes, scans, or joins? | Large table scan or costly sort |
| **Load test** | What are latency, throughput, errors, and resources under experimental load? | Above a certain load, queues grow rapidly |
| **Microbenchmark** | How does one local implementation differ from another? | `set` vs. `list` lookup on a chosen sample |

Distinguish **CPU time** from **wall-clock time**. A program waiting 100 ms on the network may use very little CPU, yet the user still waits 100 ms. A CPU-focused profiler may not reveal full I/O wait time; tracing and start-to-end timing at appropriate boundaries are more informative.

### 7.4. Controlled before-and-after comparison

A solid performance change report should include:

```text
Goal:
Workload + dataset:
Environment and version:
Baseline: p50/p95/p99 latency, throughput, errors, CPU/RAM/DB
Bottleneck hypothesis:
Change:
After change: same metrics, same measurement conditions
Delta and variance:
Correctness and compatibility tests:
Risks/side effects:
Applicability scope conclusion:
```

If an improvement is tiny relative to natural variance, do not conclude the new version is better. You can increase the number of runs, stabilize conditions, or test with another workload to separate signal from noise.

## 8. Relationship between performance and reliability

**Performance** and **reliability** are related but not synonymous. Reliability generally refers to the ability to deliver correct behavior and meet commitments over a period of time, including handling errors, disruptions, and recovery. A service that is very fast when working yet frequently returns errors or loses data is not considered reliable.

Several optimizations carry both expected benefits and trade-offs to verify:

| Measure | Expected benefit | Risks / conditions to check |
| --- | --- | --- |
| Cache | Fewer computations or DB queries | Stale data, out-of-memory, refresh policy |
| Retry after timeout | Higher success rate on transient errors | Extra load, duplicate side effects if not idempotent |
| Parallel execution | Shortens critical path if tasks are independent | Resource contention, race conditions, coordination overhead |
| Batch/bulk requests | Fewer round trips | Larger batch sizes, batching wait latency, partial failure handling |
| Data compression | Lower network bandwidth | Higher decompression CPU and memory |
| Rate limiting | Protects system from cascading overload | Some requests rejected per policy |
| Timeouts | Bounds unbounded waiting | Too short causes false errors; too long holds resources |
| Scaling replicas | Higher serving capacity if bottleneck suits it | State sync, shared DB, coordination cost |

For example, increasing retry counts can raise success rates during brief network glitches, but when a database is already overloaded, continuous retries can amplify the outage. Therefore, sensible timeouts, retry caps, backoff with jitter, retry budgets, and contractually safe idempotent operations are typically needed.

### 8.1. SLOs combining latency and correct results

A **Service Level Objective (SLO)** is a measurable target chosen by operations teams for service quality. Illustrative examples:

- Over a 30-day window, at least 99.9% of valid requests complete successfully as defined by the product.
- For a specific operation type at target load, p95 latency is under 300 ms.
- Data acknowledged as successfully written is not lost after restarts per the storage contract.

These are example targets, not universal thresholds for all applications. You must clearly define which requests count, which errors fall under the service's responsibility, the time window, measurement source, and how timed-out requests are handled. Improving p50 while error rate rises or p99 worsens can be an unacceptable trade-off.

### 8.2. When optimization changes correctness

Optimization is typically expected to be a **behavior-preserving** transformation. A new data structure might alter element order; a batch query might break record correspondence; a cache might return stale state; concurrency might introduce race conditions. Hence, regression and integration tests are needed to prove results remain correct, in addition to speed measurements.

Especially in financial or access-control systems, never trade data integrity or access enforcement just to achieve better latency numbers.

## 9. Decision workflow for prioritizing optimizations

A practical approach consists of the following steps:

1. **Define desired behavior:** what users need, latency/throughput limits, acceptable error rate, and target load.
2. **Measure baseline:** record p50, p95, p99, throughput, errors, CPU, RAM, DB, and network; define the window and sampling method.
3. **Locate the dominant constraint:** use profiles, traces, query plans, and queue metrics to see whether CPU, data, I/O, or external services are limiting.
4. **Examine algorithms at the bottleneck:** if CPU/computation is the issue, consider Big-O, data structures, allocation count, locality, and suitable algorithms.
5. **Examine architecture/path if the bottleneck is external:** round trip count, batching, caching, indexes, protocols, timeouts, controlled parallelism, and load limiting.
6. **Change only a separable set of factors:** makes it easier to attribute improvements and monitor other behavioral changes.
7. **Re-measure under identical conditions, test correctness, and assess risks:** avoid concluding from a single reading; inspect tail latency, error rate, and resource utilization.
8. **Monitor post-deployment:** track real-world data, detect regressions, and prepare rollback options if goals are missed.

There is no single “fastest algorithm” for every workload, nor a “fastest architecture” for every product. Sound choices stem from specific constraints and concrete evidence.

## 10. Common misconceptions

| Misconception | Why it is inaccurate | Better way to evaluate |
| --- | --- | --- |
| “`O(1)` is always faster than `O(n)`” | Constant factors, setup cost, and small data can flip the order | Consider `n`, preparation cost, and appropriate benchmarks |
| “Optimize an algorithm 10x and the API becomes 10x faster” | The algorithm may be only a small fraction of request time | Use profiling, tracing, and Amdahl's Law |
| “Low CPU means the application is fast” | CPU can be idle while waiting on DB, network, or queues | Measure wall time, I/O, latency, and waits |
| “A good average means everyone gets good speed” | The distribution tail can be very slow | Measure p95/p99 and timeout rates |
| “Adding workers always boosts throughput” | Can hit DB, lock, or shared-resource bottlenecks | Load test with gradually increasing concurrency |
| “Indexes make every query fast” | Indexes have write/update overhead and do not fit every query | Inspect query plans, data selectivity, and measure |
| “Cache always speeds things up without changing behavior” | Data can become stale and hard to synchronize | Verify consistency policies, TTL, and invalidation |
| “One benchmark run is enough” | Noise from CPU, caches, GC, and environment | Repeat runs, record distribution, and control conditions |
| “Green functional tests mean optimization succeeded” | Latency, load, memory, or error rates remain unverified | Combine correctness tests with performance measurement |
| “Good complexity means the system scales well” | Can be constrained by network, DB, locks, and external services | Evaluate the entire path at target load |

## 11. Practice exercises

### Exercise A — Which algorithm fits?

You need to validate 10,000 product codes, with roughly 100,000 lookups per day, and the code dataset changes rarely. Compare scanning a list versus building a `set` for lookups. Analyze:

1. Data construction cost and per-query time.
2. Total cost for a single lookup versus very many lookups.
3. Auxiliary memory and impact on RAM limits.
4. How to design a benchmark for a practical decision.

### Exercise B — Applying Amdahl

A request takes 500 ms; 100 ms of that is optimizable computation and the remaining 400 ms stays unchanged. If you speed up the computation by 5x, calculate the new request time and overall speedup factor. Then explain why the result does not reach 5x.

*Reference answer:* `100/5 + 400 = 420 ms`, speedup factor `500/420 ≈ 1.19x`. Only 20% of the original time was in the improved portion.

### Exercise C — Finding an API bottleneck

An API has p50 of 90 ms and p99 of 2,000 ms as traffic grows. Service CPU stays under 30%, yet waiting DB connections surge. State at least three hypotheses to test, such as connection pool waits, query locks, or inefficient queries. Propose metrics, spans, and tests to distinguish each hypothesis. Explain why optimizing the JSON processing algorithm is not the top priority here.

### Exercise D — Relationship between load and wait time

A stable system completes an average of 200 requests/second with an average time per request of 0.15 seconds (measured from entry to exit of the boundary). Use Little's Law to compute the average number of requests present within this boundary. Distinguish the count inside the system from the number of actively executing workers.

*Reference answer:* `L = 200 × 0.15 = 30` requests on average. This is the number of requests inside the system per the measurement boundary, and does not directly determine worker count.

### Exercise E — Speed and reliability

The team applies caching to lower p95 from 320 ms to 140 ms. After deployment, some users see stale inventory and place orders for out-of-stock items. Identify the violated data contract, list caching risks, and propose suitable regression tests or consistency mechanisms. Do not declare the optimization successful solely from the p95 figure.

### Exercise F — Writing a measurement plan

Pick a familiar application (product search, grade lookup, or library management). Describe:

- One concrete workflow and latency/throughput targets with units.
- Representative data and load distribution.
- Two bottleneck hypotheses: one algorithmic, one infrastructure/I/O-related.
- Tools or signals to validate each hypothesis.
- Tests protecting correctness during optimization.
- Acceptance criteria, including both performance and error rate.

**Self-assessment criteria:** Able to explain numerically why local optimization may barely affect total latency; able to distinguish asymptotic cost from real runtime; able to choose measurements matching the bottleneck and never trade correctness for speed.

## 12. Key takeaways

**Algorithmic efficiency** gives us a model of how compute or memory cost grows with problem size. **System performance** is the combined outcome of algorithms along with hardware, runtime, memory, I/O, network, database, load level, queues, and dependent services. Thus, a sound solution needs both sensible computation and verification under the workload and boundaries users care about.

When facing a slow system, start with **goals and measurements**, identify what actually dominates, and only then choose optimizations to algorithms, data structures, queries, or architecture. After changing anything, re-measure latency, throughput, resources, error rate, and test correctness. That is how computer science thinking connects to sustainable performance improvements in real systems.
