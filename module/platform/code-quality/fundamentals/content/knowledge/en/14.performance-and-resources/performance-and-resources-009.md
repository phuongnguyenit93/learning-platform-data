# Distinguishing Local Measurements from Application-Wide Behavior

> **Chapter:** Performance and Resources  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understanding the properties that determine whether source code is reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between **measuring a method or code snippet in a controlled setting** and **measuring application behavior under real traffic**.
2. Choose the right metric: **latency**, **throughput**, **CPU time**, **memory allocation**, **retained memory**, **I/O operation count**, **error rate**, and resource utilization.
3. Recognize factors that distort Java measurements: **JIT**, warm-up, dead-code elimination of unobserved work, **GC**, caches, contention, and runtime environment.
4. Use **JMH** for microbenchmarks while understanding why `ns/op` does not automatically predict API p95/p99 or whole-system capacity.
5. Design application-level measurements with appropriate traffic, datasets, concurrency, and dependency states; read p50/p95/p99 and saturation signs accurately.
6. Use profiling, metrics, and tracing to connect **user-observed issues** with **evidence-backed bottlenecks**, then re-verify correctness and resource costs after optimizing.

## 1. Two Measurements Can Both Be Accurate Yet Tell Different Stories

Suppose a Java team replaces a cart-summing function with a faster version. A local benchmark reports average function time dropped from **200 ns to 100 ns**. Yet when calling the checkout API, p95 stays around **250 ms** and some requests even look slower than before.

These two results **do not contradict each other**:

- The microbenchmark measures **one small operation** under isolated data and conditions.
- The checkout API also authenticates, queries the database, checks inventory, processes payment, waits for resources, serializes JSON, and traverses the network.
- Under many concurrent requests, **queuing and resource contention** can dwarf the cost of the summing function.
- Object allocation, caching, garbage collection, or changes in threading can impact the wider system even when the isolated snippet is faster.

The numbers above are **illustrative only**, not project measurements. The core takeaway is:

> **Local measurements answer "how fast does this snippet run under benchmark conditions?"; application-wide measurements answer "what do users and the system observe when all components operate together?"**

From a code-quality perspective, well-targeted optimization improves performance while keeping correctness, understandability, and maintainability intact. Optimizing solely for a pretty local number that has no impact on product risk can make code harder to read without delivering real value.

## 2. Know What You Are Measuring Before Reading Results

Measurements fall into distinct scopes that complement rather than replace one another.

| Scope | Primary Question | Tools or Approach | What It Still Does Not Prove |
| --- | --- | --- | --- |
| **Microbenchmark** | How long does a method/algorithm take on predefined inputs? | JMH, appropriate benchmark harness | The full API speeds up proportionally |
| **Component benchmark** | How much work can a service/component handle with selected dependencies? | Component tests, controlled load, metrics | Full infrastructure and end-to-end journeys are healthy |
| **Integration benchmark** | What does real interaction with DB/cache/message broker cost? | Load against real dependencies or near-prod environment | End users experience identical latency |
| **Load/system test** | How does the application respond at specific traffic and concurrency? | Load generators, system metrics, tracing | Every seasonal surge and edge case is covered |
| **Production observability** | Where do real users encounter latency, errors, or saturation? | Controlled metrics, logs, distributed tracing, profiling | Causality is proven from correlation alone |

The word "benchmark" does not define scope by itself: always document **operation unit, runtime configuration, data, concurrency level, real vs. mocked components, and reported metrics**.

A measurement can be highly repeatable yet **unrepresentative** of the behavior you need to improve. Conversely, production observations are realistic yet require profiling or controlled experiments to isolate causes.

### Examples of "Unit of Operation"

- `ns/op`: nanoseconds per **benchmark-defined operation**, which might be just one transformation.
- `ms/request`: time to complete **one HTTP request** measured at a specific boundary.
- `requests/second`: throughput over a defined window and workload.
- `bytes/op`: memory allocated per operation in the benchmark environment, if tooling provides it.
- `CPU-seconds/second` or `% CPU`: CPU consumed over an interval; must know core count and how the tool defines percentages.
- `connections in use`, `queue depth`: active resource count or queued work.

Never take `ns/op` and convert it directly into "the API handles X requests/s" when each request spans multiple operations, I/O, and external limits.

## 3. Runtime, Latency, and Throughput Are Distinct Quantities

### 3.1. Latency Is More Than CPU Time

A request can pass through many intervals:

~~~text
Client
  ↓ network transit
API receives request
  ↓ waiting for turn / thread / connection
Authentication & computation
  ↓ waiting on DB / cache / external services
Further processing, response serialization
  ↓ response transit
Client receives result
~~~

Client-side measurements normally include network and server processing; in-service measurements cover only the boundary chosen inside the service. **Never compare two numbers as the same metric if their start/end boundaries differ.**

Distinguish:

- **Wall-clock / elapsed time:** real time elapsed between two points; may include I/O waits, scheduler delays, locks, or network transit.
- **CPU time:** time the CPU spent executing thread/process work within the tool's scope; can stay low even when requests take long due to waiting.
- **Queueing time:** time spent waiting for service before processing begins.
- **Service/processing time:** active handling duration once admitted per component definition; may still include dependency waits.

The phrase "service time" varies in meaning across tools. In reports, specify **exact boundaries** rather than inferring from metric names.

### 3.2. Throughput Is Not the Direct Reciprocal of Latency

If a single-threaded benchmark runs one calculation in 1 ms, you **cannot conclude** the application handles 1,000 requests/s. Each request may execute many calculations, tasks run concurrently, CPU contention or I/O waits occur, and thread/connection limits and client demand patterns differ.

Throughput is commonly reported as `requests/s`, `jobs/minute`, or `messages/s`. Always read it **alongside latency, error rate, and resource state**.

Illustrative example:

| Offered Load | Completed Throughput | p95 Latency | Errors | Interpretation |
| ---: | ---: | ---: | ---: | --- |
| 50 requests/s | 50 requests/s | 80 ms | 0% | System handles this load well |
| 200 requests/s | 198 requests/s | 230 ms | 0.5% | Latency rises; inspect distribution and resources |
| 400 requests/s | 250 requests/s | 2,000 ms | 12% | Signs of saturation; 400 cannot be claimed as capacity |

**This table is illustrative**, not a real benchmark. Errors, throughput, and p95 also depend on test duration, how sent/completed requests are counted, and timeout policies. Document methodology fully to prevent misinterpretation.

### 3.3. Tail Latency Matters to Users

**p50** is the median; **p95** and **p99** reflect the distribution tail. For instance, p99 at 900 ms means roughly 99% of measured values **do not exceed** 900 ms under the tool's percentile convention; it gives **no absolute guarantee** for every request, and the remaining tail can be far slower.

Two builds can share the same average yet have very different distributions:

| Build (Illustrative) | p50 | p95 | p99 | Observation |
| --- | ---: | ---: | ---: | --- |
| A | 70 ms | 190 ms | 420 ms | Shorter latency tail |
| B | 60 ms | 280 ms | 1,500 ms | Better median, yet slowest requests suffer heavily |

When comparing p99, ensure adequate sample counts, matching time windows, and matching request cohorts. Never take the **arithmetic mean of per-instance p99s** as the system-wide p99; accurate aggregation requires distribution/histogram data and proper merging methods.

**Do not sum per-dependency p99s to estimate end-to-end p99.** Branches may run in parallel, latencies may correlate, and percentiles do not add linearly like averages under simple conditions.

## 4. Why Java Microbenchmarks Easily Yield Misleading Results

The JVM does not execute every statement in fixed time. Runtime optimizations and environmental factors cause the exact same method's timing to vary substantially.

### 4.1. JIT and Warm-Up

The JVM compiles and optimizes "hot" code paths dynamically during execution. First calls may also incur class loading, initialization, metadata decoding, or unoptimized interpretation. Measuring the first call and claiming steady-state performance is rarely valid.

Benchmarks require a **warm-up phase**, measurement iterations, repeats, and isolated forks. Even a warm-up cycle does not match every production traffic shape; shifting data distributions or hot paths can alter JIT decisions.

### 4.2. Dead-Code Elimination and Constant Folding

If a calculation's result goes unused, the JIT compiler can eliminate part or all of the work:

~~~java
// Anti-example: result is unobserved, unsuitable for manual timing.
for (int i = 0; i < 1_000_000; i++) {
    int ignored = 42 * 42;
}
~~~

This snippet does not measure the true cost of one million multiplications. JMH supports observing benchmark results (returning values or using `Blackhole`) to prevent trivial dead-code elimination.

Constant values can also be precomputed at compile time. Benchmarking against a hardcoded constant behaves differently from receiving live inputs from requests, databases, or networks.

### 4.3. Object Allocation, Escape Analysis, and GC

A code variant that appears to allocate many objects may be optimized by JIT escape analysis in certain scopes, or conversely increase allocation pressure and trigger more frequent GCs. Allocation rate and live memory retained after GC are not the same metric.

To understand the impact:

- Track **allocation rate** and bytes allocated per operation where tooling supports it.
- Distinguish **heap used**, **live set**, **committed heap**, **RSS/process memory**, and **off-heap/direct buffers**.
- Inspect **GC pause** frequency/duration and its impact on tail latency, not just micro-method timing.
- Check whether local optimizations inflate retained memory or promote long-lived objects.

An impressive `ns/op` achieved by keeping an unbounded cache can be a net loss for the system overall.

### 4.4. CPU Caches, Branch Prediction, Contention, and Environment

Results also depend on data size relative to CPU caches, branch predictability, OS scheduling, CPU frequency scaling, thermal throttling, core counts, and competing processes. Multi-threaded apps add lock contention, false sharing, and thread pool limits.

A single-threaded benchmark running in hot CPU cache **does not represent** 200 concurrent requests handling large datasets. Document configuration and pick representative inputs for your target.

## 5. Using JMH Deliberately for Local Measurement

**JMH (Java Microbenchmark Harness)** is a Java/JVM benchmarking framework providing warm-up, measurement iterations, JVM forks, state scoping, and safe result consumption. Configure JMH dependencies and run via the project's harness; the snippet below **is not** a standalone Java program runnable directly with `javac`.

Example benchmarking summing `long` amounts; it measures loop cost over pre-allocated data, **not the checkout API**:

~~~java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Fork(2)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
public class SumBenchmark {
    @Param({"16", "1024"})
    public int size;

    private long[] amounts;

    @Setup(Level.Trial)
    public void prepare() {
        amounts = new long[size];
        for (int i = 0; i < size; i++) {
            amounts[i] = i + 1L;
        }
    }

    @Benchmark
    public long sumAmounts() {
        long total = 0L;
        for (long amount : amounts) {
            total += amount;
        }
        return total; // Harness consumes the benchmark result.
    }
}
~~~

Here:

- `@Param` forces testing at least two input sizes, avoiding conclusions from one sample size.
- `@State(Scope.Thread)` gives each benchmark thread private state; it does **not** measure cross-thread contention.
- `@Setup(Level.Trial)` builds the array outside the timed operation; if the real app **allocates a new array per request**, you need a measurement including that cost.
- `@Fork(2)` runs trials in separate JVM processes per JMH configuration, reducing carryover state from earlier benchmarks, though variance never vanishes completely.
- `@Warmup` and `@Measurement` separate JVM stabilization from metric collection.
- Returning the sum prevents the computation from being dropped as unobserved; for multiple outputs, use `Blackhole` properly.

**What this answers:** "In the specified environment, what is the average cost per invocation to sum an array of 16 or 1,024 `long`s?"

**What it does not answer:** "How much faster will the checkout API become?", "can it handle high traffic?", "did total app memory drop?", or "are payment amounts still business-correct?".

### Note on Correctness in This Example

The snippet uses plain `long` addition, so overflowing `Long.MAX_VALUE` wraps silently. Benchmark inputs stay small enough to avoid overflow, yet production monetary code must **validate domains, units, and arithmetic rules**. A faster implementation that fails on valid inputs **is not an acceptable optimization**.

When comparing two production algorithms, verify **both return identical correct results** across representative inputs, especially boundary values. Benchmarks are only meaningful when both variants do equivalent work.

### Avoid Using Manual Timing Loops as Sole Evidence

~~~java
long start = System.nanoTime();
for (int i = 0; i < 100_000; i++) {
    calculate();
}
long elapsed = System.nanoTime() - start;
~~~

This is insufficient to establish `calculate()`'s speed: work may be eliminated, inputs are constant, JIT optimizes unpredictably across loops, GC or OS interrupts intrude. `System.nanoTime()` is right for measuring **elapsed durations** inside a process, yet hand-rolled loops do not replace a proper benchmark harness.

## 6. From Faster Locally to Faster Overall: Amdahl's Limit

A useful formula for keeping expectations grounded is **Amdahl's Law**, modeling work where one part speeds up while the remainder stays fixed:

\[
S_{\text{overall}}=\frac{1}{(1-p)+p/s}
\]

Where:

- `p` is the fraction of total time occupied by the optimizable segment before the change;
- `s` is the speedup factor of that segment;
- `S_overall` is the theoretical maximum speedup under this simplified model.

**Illustrative example:** if the summing method takes **5%** of total path time and you make it **twice as fast**, overall speedup is:

\[
S_{\text{overall}}=\frac{1}{0.95+0.05/2}
                 \approx 1.0256
\]

That is only roughly **2.56%** faster overall in the model before considering other effects.

Real outcomes may be lower or differ due to contention, GC, caching, I/O, parallel branches, and changing workloads. **Never plug "5% CPU" into `p` to predict end-to-end latency when most time is I/O wait**; both numerator and denominator must share the same basis.

### One Optimization Can Improve Throughput Without Cutting Low-Load Latency

If a small CPU step runs frequently in a **CPU-saturated** system, trimming CPU per request can raise capacity. Observing latency only at light load might miss that benefit.

Conversely, if the bottleneck is the database connection pool, saving a few CPU microseconds will not improve capacity. Always examine **speed, resources, and load level** together.

## 7. Queuing and Concurrency Can Dominate the Entire Application

As request arrival rates approach serving capacity, resource wait times can climb sharply. A fast function can still sit inside a slow request if it waits on threads, connections, locks, or queues.

~~~mermaid
flowchart LR
    A["Request traffic"] --> Q["Queue / thread pool"]
    Q --> S["Business logic"]
    S --> DB["Connection pool / database"]
    DB --> EXT["External service"]
    EXT --> R["Response"]
    Q -. "Waits spike at saturation" .-> M["p95 / p99 rises"]
    DB -. "Connection limits" .-> M
~~~

### Little's Law and How to Interpret It Properly

For a system stable over the measurement window, **Little's Law** relates average in-system items, average arrival/completion rate, and average residence time:

\[
L=\lambda W
\]

For example, if a stable system completes **200 requests/s** with each request staying inside the boundary for **0.25 s** on average, average in-flight requests within that boundary equal:

\[
L=200\times 0.25=50
\]

This helps cross-check in-flight requests, throughput, and response times. However, the formula **does not compute maximum capacity**, does not predict p99, and requires consistent boundaries and stable averages; when traffic climbs faster than completion and backlogs grow, do not apply it mechanically.

### Do Not Confuse Concurrency with Throughput

Raising threads from 20 to 200 can help if workloads wait on I/O and dependencies have spare capacity. Yet it can also cause:

- Higher lock contention;
- Exhausting the DB connection pool;
- Extra CPU context switching;
- More stack memory and live objects;
- Longer queues and timeouts;
- Overloading external systems past quotas.

"More threads" does not automatically mean faster. Watch **saturation at the bottleneck** and downstream limits.

## 8. Whole-Application Measurement Needs Representative Load and Data

Evaluating a user-facing API requires describing the **workload** clearly rather than just saying "send 10,000 requests".

A minimal specification should state:

| Test Component | What to Document |
| --- | --- |
| **Target** | E.g., checkout p95 under 300 ms at 150 requests/s with error rate below 0.5% |
| **Observation boundary** | Client, gateway, or server; which steps are included? |
| **Operation mix** | Ratios of reads, writes, checkouts, lookups, uploads, and admin actions |
| **Dataset** | Order counts, small/large carts, warm/cold caches, new-user share |
| **Traffic shape** | Requests/s or virtual users, ramp-up, bursts, steady state |
| **Concurrency** | In-flight requests, threads, connections, tenants, and dependency caps |
| **Environment** | JVM version, core count, memory limits, DB, network, pool and GC configs |
| **Duration** | Warm-up phase, steady measurement window, and stop criteria |
| **Metrics** | p50/p95/p99, completed throughput, errors, timeouts, CPU, heap, GC, queues, DB |
| **Decision criteria** | What counts as improvement, regression, or inconclusive requiring re-test? |

Thresholds in this table are **illustrative hypotheses**, not defaults for every application.

### Open-Loop vs. Closed-Loop: Be Careful How Load Is Generated

- **Closed-loop:** virtual clients send a request, wait for the response, then send the next. When the server slows down, **the send rate drops too**. This fits some interactive user models, yet can conceal behavior under fixed external arrival rates.
- **Open-loop:** requests follow a schedule or target arrival rate independent of response times. Better reflects fixed external arrival streams, provided the load generator has enough capacity to maintain the schedule.

Some tools suffer from **coordinated omission** in latency reporting if they record only actually sent requests and skip timestamps where requests *should* have arrived while the server stalled. Interpreting tail latency requires knowing how your tool schedules requests, records slow/timed-out requests, and handles unsent arrivals.

### Warm Cache Differs from Cold Cache

Measuring a freshly booted app captures unstabilized data loading, JIT, and cold caches. Conversely, repeating just 100 IDs makes caches unrealistically effective compared to millions of real IDs.

Pick scenarios matching your goal: **cold start**, steady state, post-invalidation bursts, or uncached misses. Never blend all states into one "average".

## 9. Connecting Metrics with Profiling and Tracing

Suppose dashboards show `GET /orders` p99 jumped from 300 ms to 1,200 ms at peak hours. You cannot yet tell whether the culprit is a Java algorithm or the database.

An evidence-based investigation sequence:

1. **Verify the symptom:** which route, request cohort, time window, error rate, and throughput?
2. **Check resources:** CPU saturation, GC, heap, queue depth, thread pools, connection pools, DB latency, network, rate limits.
3. **Use tracing to segment boundaries:** time in service, repositories, external calls, and measurable waits.
4. **Profile appropriately:** CPU profile for suspected CPU; allocation profile for suspected allocation; thread/lock diagnostics for contention.
5. **Form a falsifiable hypothesis:** e.g., "each request reads 50 rows and issues 50 extra DB queries."
6. **Test a minimal change:** batching or a tuned query in a controlled environment.
7. **Re-measure on the same workload:** inspect latency, throughput, errors, memory, and behavioral correctness.

### Matching Telemetry Signals to Hypotheses

| Symptom | Signals to Check | Plausible Hypotheses |
| --- | --- | --- |
| High CPU & rising latency | CPU profile, hot methods, saturation | Algorithms, serialization, loops, or CPU contention |
| Low CPU yet slow requests | Trace spans, thread states, pool waits | Waiting on DB, network, locks, or queues |
| Sudden p99 spikes | GC pauses, safepoints, dependency outliers, queues | Stop-the-world pauses, upstream spikes, or timeouts |
| RSS rising over time | Retained/live heap, native/off-heap, thread counts | Unbounded caches, native allocations, or leaks |
| Exhausted DB connections | Pool active/idle/pending, query durations | Slow queries, connection leaks, or undersized pool |
| Throughput rises then errors spike | Queues, error codes, CPU, dependency quotas | Saturation or external rate limits |
| Slow startup | Class loading, initialization, JIT, cache warm-up | Init overhead, dependency health, or thundering boot |

**Correlation does not prove causation.** GC rising alongside p99 may both be side effects of heavy traffic rather than GC being the primary cause. Combine traces, profiles, and controlled experiments.

### Tracing Does Not Replace System-Wide Metrics

Per-request traces reveal execution flow and instrumented waits, though sampling can miss rare outliers. Histogram metrics capture distributions across large volumes over time windows; logs investigate discrete events. Observable systems typically **combine** all three according to risk, keeping instrumentation overhead controlled.

Never put user IDs, order IDs, or sensitive payloads into high-cardinality metric labels. That bloats monitoring infrastructure and risks data exposure.

## 10. End-to-End Case Study: Fast Calculation, Yet Slow API

A Java service displays a list of 50 orders. It sums each order's total very quickly, yet the API slows under load.

### 10.1. Local Measurement

JMH shows a new summing algorithm runs noticeably faster on 50-element arrays. That provides evidence **only for the arithmetic loop**.

### 10.2. Whole-Application Observation

Distributed tracing might show an execution profile like this (**hypothetical numbers**, not additive measurements from every real request):

~~~text
GET /orders
  ├─ Auth / permission check                   5 ms
  ├─ Query order list                         30 ms
  ├─ Per order: query line details         ~50 × 8 ms
  ├─ Sum totals in Java                       <1 ms
  └─ Serialize & return response               3 ms
~~~

The glaring signal is **N+1 queries**: fetching a list, then querying each item separately. Rather than speeding up the loop further, investigate fetching details via batching or a suitable query—while avoiding turning N+1 into an overly huge result payload.

Code illustrating the problematic flow:

~~~java
// Pseudocode: interfaces/types omitted to highlight I/O call counts.
List<Order> orders = orderRepository.findRecentOrders(50);

for (Order order : orders) {
    List<OrderLine> lines = lineRepository.findByOrderId(order.id());
    long total = totalCalculator.sum(lines);
    // Attach total to response.
}
~~~

Candidate approach to evaluate:

~~~java
// Pseudocode: adapter must enforce authorization and pagination rules.
List<Order> orders = orderRepository.findRecentOrders(50);
Map<Long, List<OrderLine>> linesByOrder =
        lineRepository.findByOrderIds(
                orders.stream().map(Order::id).toList());

for (Order order : orders) {
    List<OrderLine> lines =
            linesByOrder.getOrDefault(order.id(), List.of());
    long total = totalCalculator.sum(lines);
    // Attach total to response.
}
~~~

This illustrates **I/O and data-boundary risk**, not runnable complete code; repository and calculator types are undeclared. A batch query can enlarge returned payloads, retained heap, or break ordering/pagination if designed carelessly. In real implementations, verify:

- Does the query preserve **tenant isolation and read permissions**?
- Can orders or lines duplicate due to joins or fetch strategies?
- Are empty orders and multi-line orders handled accurately?
- Does returning many rows inflate heap pressure?
- How do `queries/request`, DB time, p95/p99, and DB load change?

### 10.3. Designing Measurements to Confirm the Hypothesis

| Yardstick | Before (Illustrative) | After (Illustrative) | What to Inspect |
| --- | --- | --- | --- |
| DB queries per request | 51 | 2 | Was N+1 eliminated across tested scenarios? |
| CPU summing time | 1.0 ms | 0.5 ms | Only a tiny share of the request |
| API p95 at same load | 600 ms | 190 ms | Did it improve under equivalent load and data? |
| API p99 at same load | 1,400 ms | 390 ms | Tail dropped; check sample count and stability |
| Peak heap/RSS | Baseline | Measure | Did batching retain too much data in memory? |
| Error rate & business results | Baseline | Must not regress | Never trade accuracy for speed |

**Never present numbers in an illustrative table as real test results**: they merely show what evidence to collect. In real projects, record measurements from matching workloads, operational conditions, versions, and tools.

Lesson: local optimization helps in its niche, yet when I/O dominates, fixing data-access boundaries produces far greater user impact.

## 11. Timing Code in Java: Right Spot and Right Semantics

When instrumenting a synchronous operation, `System.nanoTime()` fits **elapsed duration measurement within a process**; never treat its absolute value as a UTC timestamp.

Java 17 example wrapping a **synchronous** checkout operation:

~~~java
record CheckoutCommand(String customerId) {}
record Receipt(String orderId) {}

interface CheckoutOperation {
    Receipt execute(CheckoutCommand command);
}

interface DurationRecorder {
    void recordNanos(String operation, long elapsedNanos);
}

final class TimedCheckout {
    private final CheckoutOperation delegate;
    private final DurationRecorder recorder;

    TimedCheckout(CheckoutOperation delegate, DurationRecorder recorder) {
        this.delegate = java.util.Objects.requireNonNull(delegate);
        this.recorder = java.util.Objects.requireNonNull(recorder);
    }

    Receipt execute(CheckoutCommand command) {
        long startedAt = System.nanoTime();
        try {
            return delegate.execute(command);
        } finally {
            long elapsed = System.nanoTime() - startedAt;
            recorder.recordNanos("checkout", elapsed);
        }
    }
}
~~~

This illustrates **placing measurement across both normal returns and exceptions**. A production `DurationRecorder` should be non-blocking and never break business execution if metrics fail; guard metric recording errors properly. The example leaves that implementation detail out.

**Important caveats:**

- If `delegate.execute` returns a `CompletableFuture`, timing until the method **returns the future** fails to measure async completion. Complete timing when the future resolves per contract.
- Running inside the API server **excludes** client-side network latency.
- If metric recording becomes costly, measurement itself perturbs the system. Assess instrumentation overhead.
- Never use wall-clock `Instant.now()` for micro-durations; it represents calendar instants and can jump with clock adjustments.

For observability, use **metric histograms** with appropriate units and buckets rather than only sums and averages. Where tracing is enabled, link spans and metrics without leaking sensitive data into labels.

## 12. Local Memory Metrics vs. Application Memory

Suppose a method is rewritten to cut allocations from 200 bytes/op to 80 bytes/op according to a profiler or benchmark. That can reduce GC pressure, yet it does not guarantee application RSS drops proportionally.

Memory levels to distinguish:

| Measurement Level | What It Reflects | What Not to Infer |
| --- | --- | --- |
| **Allocated bytes/op** | Object bytes allocated per operation per tool | Memory still retained after the operation ends |
| **Allocation rate** | Bytes allocated per second under a workload | That heap is growing forever |
| **Live/retained heap** | Data still reachable per measurement method | Total RAM consumed by the process |
| **Committed heap** | Heap capacity committed from the OS by the JVM | That all committed bytes hold live objects |
| **RSS / process memory** | Physical RAM pages attached to the process per OS/container | That it is only Java heap; includes native, stacks, code cache, etc. |
| **GC pause / overhead** | Garbage collection cost for the chosen collector/config | That every p99 spike is caused by GC |

Permanently caching precomputed data can speed up repeated reads while inflating live set, startup cost, invalidation complexity, and staleness risk. Measure **hit rate, entry count, lifetimes, data mutation rates, and miss costs**.

**Resources are not just RAM:** threads, file descriptors, sockets, DB connections, disk bandwidth, network, and external quotas can all become bottlenecks or leak sources.

## 13. Designing a Before/After Comparison Experiment

A good report lets others understand **what was measured, how it was measured, and how far conclusions extend**.

### Practical Workflow

1. **State question and hypothesis:** "N+1 queries cause high `GET /orders` p95 when pages contain 50 orders."
2. **Pick deciding metrics:** p95/p99 at identical request rate, queries/request, DB duration, error rate; add CPU and memory to catch side regressions.
3. **Establish baseline:** commit hash, JVM/DB config, dataset, runtime environment, warm-up, load, window, and tools.
4. **Make small targeted changes:** avoid changing algorithm, pool, cache, and schema simultaneously if isolating causes.
5. **Run controlled repeats:** measure multiple iterations where practical; avoid comparing an idle server run against a run competing with background jobs.
6. **Compare distributions and costs:** not just averages; check p95/p99, throughput, errors, CPU, GC, peak memory, and dependency limits.
7. **Verify correctness:** returned data, permissions, null/empty handling, and edge cases remain within spec.
8. **Validate in production:** controlled load tests do not replace post-rollout observability; use canaries and explicit rollback criteria.
9. **Document bounded conclusions:** "Under config/load X, queries/request dropped from A to B and p95 improved; cold starts and 100x datasets were not tested."

### Avoid Unfounded Comparisons

- Never compare laptop A against container B and credit the code for all differences.
- Never run baseline with cold caches and candidate with warm caches without stating it.
- Never cherry-pick the fastest run and discard runs with errors.
- Never conclude from tiny windows with too few tail samples.
- Never alter test datasets across versions without accounting for differences.
- Never "optimize" throughput by silently returning faster errors; **error rate is part of the result**.
- Never ignore resource costs or correctness just because request times fell.

### Minimal Experiment Record Template

~~~text
Goal:
  Reduce GET /orders p95 at 150 requests/s without increasing errors.

Measurement boundary:
  Test client side, from request send to full response receipt.

Environment:
  JVM/DB/container and fixed configuration per experiment log.

Workload:
  50-order pages, tenant and data distribution as specified, 10-minute run
  after warm-up; identical dataset or equivalent conditions.

Metrics:
  p50/p95/p99, completed throughput, error rate, queries/request,
  CPU, DB pool wait, GC, RSS.

Conclusion:
  Accept only if targets are met with no regression in correctness,
  security, error rate, or defined resource budgets.
~~~

This is a **measurement record template**, not a completed run report.

## 14. Local Optimizations Can Make the Whole System Worse

Micro-changes can backfire when amplified across concurrent traffic.

### 14.1. Optimizing with Unbounded Caches

Lookups get faster on the second call, yet retaining huge caches bloats live heap, lengthens GCs, consumes RAM, and risks stale data. Evaluate **hit and miss** latency, TTLs, size bounds, and invalidation.

### 14.2. Reducing Lock Contention by Spawning More Threads

Local steps avoid waiting on locks, yet raising total threads drives CPU context switching, stack memory, and DB pool contention. System-wide p99 can worsen even when an isolated step looks faster.

### 14.3. Oversized Batches

Cutting I/O round trips via huge batches holds more objects per batch, extends connection hold times, and stalls small requests. Measure **optimal batch size** for the workload instead of picking the maximum from a single-call benchmark.

### 14.4. Dropping Validation to Trim CPU Time

Skipping input checks saves nanoseconds yet lets bad data or unauthorized actions through. **Correctness and security are hard constraints**, not optional costs to strip away unless requirements explicitly change.

### 14.5. Switching Data Structures in Ways That Hurt Maintainability

Specialized structures can shave access time while raising memory, breaking serialization, or making code hard to maintain. Confirm measured gains justify the added complexity.

**Review principle:** every optimization should answer "where is the bottleneck, what evidence confirms it, what are the measurement limits, and are there regressions in correctness, resources, or maintainability?".

## 15. Performance Review and Diagnosis Checklist

Before concluding "this code is fast/slow", verify:

- [ ] I know the **measurement scope**: method, component, API server, client, or full journey.
- [ ] I know the metric units and exact start/end boundaries.
- [ ] I separate elapsed time, CPU time, queue wait, throughput, and latency.
- [ ] I record inputs, dataset sizes, cache states, concurrency, and error rates.
- [ ] For Java microbenchmarks, I accounted for JIT/warm-up, forks, data, dead-code elimination, and JMH.
- [ ] I do not extrapolate `ns/op` directly into API requests/s or system p99.
- [ ] I inspect p50/p95/p99 alongside throughput, errors, and saturation.
- [ ] I understand how the load generator works and checked for coordinated omission or generator bottlenecks.
- [ ] I inspect CPU, heap, GC, connection pools, threads, I/O, or resources matching my hypothesis.
- [ ] I have traces, profiles, or metrics locating the bottleneck instead of guessing from method names.
- [ ] I compare baseline and candidate under equivalent conditions across multiple runs when needed.
- [ ] I verified the change does not break data, permissions, error handling, or resources.
- [ ] I have post-rollout re-measurement criteria and a rollback path if regressions occur.

A measurement without boundaries or load conditions **cannot serve as a performance promise**. Stating gaps helps teams make sounder decisions.

## 16. Common Misconceptions

**"If a method is twice as fast, the API is twice as fast."** True only under rare assumptions; check critical-path share and real bottlenecks.

**"If JMH looks good, production will be good."** JMH measures one isolated operation under benchmark conditions; production adds queues, I/O, concurrency, real data, and GC.

**"Using `System.nanoTime()` in a loop is a reliable benchmark."** JIT can eliminate dead code; warm-up, inputs, and system noise must be controlled.

**"Low CPU time means the system is fast."** Requests can wait on DB, network, locks, or connection pools while CPU sits mostly idle.

**"Average latency fully describes user experience."** p95/p99 and failed/stalled requests often matter far more than averages.

**"Raising concurrency always raises throughput."** Once a bottleneck saturates, adding in-flight work increases tail latency and timeouts.

**"Allocating fewer objects guarantees lower process RAM."** Allocation rate, live heap, committed heap, and RSS are distinct metrics.

**"The single fastest benchmark run reflects real performance."** Account for variance, environment, and proper statistics/percentiles.

**"Slow end-to-end proves the recently edited method is at fault."** Application slowness is a symptom; use traces, profiling, and experiments to prove causality.

**"Optimizing always means rewriting Java algorithms."** Bottlenecks often live in SQL, cache misses, networking, DB pools, locks, or deployment config.

**"As long as latency drops, error rate doesn't matter."** Failing faster can lower average latency while delivering worse service.

## 17. Practice Exercises

### Exercise A — Interpreting a Benchmark

A JMH benchmark reports:

~~~text
Version A: 300 ns/op
Version B: 120 ns/op
Input: array of 32 longs
Benchmark: 1 thread, data prepared outside measured scope
~~~

Answer:

1. What can you conclude about the **benchmarked operation**?
2. What details are missing to judge statistical reliability?
3. Why can you not conclude endpoint p95 will drop proportionally?
4. If measurements show this method takes roughly 2% of the path under review, what improvement limit does Amdahl suggest?
5. What correctness tests are required before replacing A with B in production?

### Exercise B — Locating a Bottleneck

An API returning a 100-order page takes 900 ms. App CPU is low, DB pool is nearly exhausted, and traces show 101 queries per request. How will you:

1. Form a **testable hypothesis**?
2. Measure further to separate N+1, slow queries, and pool contention?
3. Try the smallest targeted change first?
4. Monitor **secondary risks** when switching to batch/fetch?
5. Write acceptance criteria covering p95/p99, throughput, errors, and data correctness?

### Exercise C — Reading a Load Result

A team reports: "The system handles 500 requests/s because the generator was set to send 500 requests/s." Yet results show 320 completed requests/s, 15% timeouts, and very high p99.

Distinguish **send rate**, **completed throughput**, **latency**, and **error rate**, then explain why 500 does not prove system capacity.

### Exercise D — Memory Optimization

A cache speeds up a lookup by 80%, yet container RSS climbs steadily until hitting the limit and restarting. Propose memory/cache metrics to measure, bounding policies, and regression tests to balance speed with reliability.

## 18. Self-Check Questions

1. How do microbenchmarks and system/load tests answer two different questions?
2. Why cannot `ns/op` convert directly into API p95 latency or requests/s?
3. How do JIT, constant folding, and dead-code elimination affect Java measurements?
4. Why must input data and cache state be documented when comparing two algorithms?
5. Distinguish wall-clock time, CPU time, and queueing time on a request waiting on the database.
6. Why can lowering p50 coincide with p99 getting worse? How does that affect optimization decisions?
7. If a segment accounts for 5% of total time and runs twice as fast, how much overall speedup does Amdahl's simple model suggest?
8. When throughput stops climbing while queues and p99 surge, which resources will you inspect?
9. Which three quantities does Little's Law connect, and why should it not be used alone to deduce capacity?
10. How can a closed-loop load generator mask a latency issue?
11. In the N+1 example, why can fixing queries matter far more than speeding up the price-summing method?
12. Does lowering allocation rate guarantee lower RSS? Give two reasons why the answer is "no".
13. Is a benchmark result with low p99 but high error rate considered an improvement? Why or why not?
14. When tracing shows a long DB span, what extra evidence is needed before blaming the database engine?
15. Write an experiment log template covering goal, environment, workload, metrics, baseline, candidate, limits, and correctness verification.

## Takeaways

**Local measurements and application-wide behavior represent two distinct tiers of evidence.** Microbenchmarks clarify single-operation costs under controlled conditions; whole-system measurements reveal the impact of I/O, queues, concurrency, GC, resource limits, and user experience. Start from real symptoms or risks, measure across accurate boundaries, pinpoint bottlenecks with evidence, make controlled changes, and re-measure latency, throughput, errors, resources, and correctness. Performance is a quality improvement only when **observed gains justify costs without breaking other reliability attributes**.
