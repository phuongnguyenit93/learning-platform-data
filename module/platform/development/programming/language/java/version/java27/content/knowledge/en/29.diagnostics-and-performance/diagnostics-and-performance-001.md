# Defining Latency, Throughput, and Resource Utilization Targets

In Java 27, performance optimization does not start by adding threads, switching garbage collectors, or replacing a data structure. First, you must answer: **what workload must the system serve, how fast, and with what reliability and resource cost?**

The three core target groups are:

- **Latency:** the time from a clearly defined starting point until an operation completes, usually measured in milliseconds.
- **Throughput:** the amount of work completed per unit of time, such as requests/second, transactions/second, or MB/second.
- **Resource utilization:** consumption of CPU, heap, native memory, I/O, connections, threads, queues, and other finite resources.

An application with high throughput but very poor **p99 latency** can still deliver an unacceptable experience. Conversely, an application that is fast with only a single user can degrade sharply when queues fill up and the CPU or database becomes saturated.

This lesson belongs to the **Diagnostics and Performance** chapter of the **Java 27 and Related Knowledge** module. It focuses on how to **define measurable targets**, choose metrics, build test scenarios, collect data with current JDK tools, and interpret results without mistaking correlation for causation.

## 1. From Business Requirements to Technical Targets

Vague statement:

> "The API must run fast and not use too much RAM."

This statement cannot be used to determine whether a release passes or fails. A verifiable requirement must state at least:

1. **Scope:** endpoint, task type, component, or entire service.
2. **Workload:** incoming request rate, ratio of each request type, data size, number of users.
3. **Metrics:** latency, throughput, error rate, and resources.
4. **Thresholds:** for example, p95 under 200 ms.
5. **Time window:** for example, a 10-minute window or an entire 30-minute load test.
6. **Measurement conditions:** number of instances, allocated CPU/RAM, JVM version, cache state, and dependent systems.
7. **Acceptance rules:** all conditions that must hold simultaneously.

*Illustrative* target examples, not a universal standard:

| Component | Illustrative target | Conditions |
|---|---|---|
| Product lookup API | p95 ≤ 150 ms; p99 ≤ 400 ms | 300 requests/second, payload and data per scenario |
| Order creation API | p99 ≤ 700 ms | 50 requests/second, real test-environment database |
| Success | ≥ 99.9% of valid requests | Without arbitrarily excluding server errors |
| CPU | Process CPU retains headroom, no sustained saturation | Instance type and CPU limits clearly stated |
| Heap/GC | No unbounded growth in retained memory; GC pauses fit latency budget | During steady state and after load cycles |
| Queues | No unbounded growth; bounded with rejection policy | When load exceeds processing capacity |

**The numbers above are only examples to learn how to set targets.** Appropriate thresholds must come from user needs, architecture, cost, and real operational data.

## 2. Distinguishing SLI, SLO, and SLA

Three terms frequently appear in reliability and performance management.

| Concept | Meaning | Example |
|---|---|---|
| **SLI — Service Level Indicator** | Observable metric | Proportion of requests with latency no greater than 200 ms |
| **SLO — Service Level Objective** | Target placed on one or more SLIs | At least 99% of valid requests complete within 200 ms |
| **SLA — Service Level Agreement** | Committed agreement with consumers, possibly with contractual consequences | Terms of service and breach calculation |

An SLO is not necessarily an SLA. A team can set a **stricter internal SLO** to keep a safety margin before breaching external commitments.

### An SLI must define the denominator precisely

If choosing a latency SLI:

\[
SLI_{latency} = \frac{\text{number of valid requests with latency }\le T}{\text{total number of valid requests in measurement scope}}
\]

You must clarify what a "valid request" is. For example, are 5xx error requests counted? Are requests timed out at the gateway counted? Are rate-limited requests included?

You must not exclude all slow or failed requests from the denominator just to make the ratio look better. If a request times out and has no application-side completion latency, the system still needs to record it under the SLI contract from the appropriate observation point.

### Error budget

With a **99.9%** success SLO, the error budget portion is **0.1%**:

\[
Error\ budget = 1 - 0.999 = 0.001
\]

If there are 1,000,000 eligible requests in the period, the budget corresponds to **1,000 requests failing** the success criterion. This is an arithmetic example; it does not mean 1,000 errors are always acceptable from a business standpoint.

A latency SLO and an availability SLO can create **separate budgets**. A request that succeeds but is extremely slow may fail the latency SLO even if it is not counted as an application error.

## 3. Defining Latency Measurement Boundaries

Latency is **the time interval between two events**. Without defining those two points, the same endpoint can be reported with incomparable numbers.

Example:

~~~text
Client sends request
       |
       v
Load balancer receives
       |
       v
Queue at gateway
       |
       v
Java server receives
       |
       v
Wait for executor / connection
       |
       v
Read cache / query database
       |
       v
Build response
       |
       v
Client receives full response
~~~

Types of latency:

- **Client-observed latency:** from when the client starts sending until it receives the result according to the measurement protocol.
- **Gateway latency:** time the request spends within the gateway boundary.
- **Application latency:** time the Java application spends processing the request from the instrumented boundary.
- **Dependency latency:** time waiting on a database, downstream HTTP service, or another resource.
- **Queue wait time:** time spent waiting before work begins.
- **Service time:** time actually spent processing once the task is picked up.

**A latency measurement is only meaningful when tied to its start point, end point, and calculation scope.**

If users care about "button click to visible result," measuring only a fast 2 ms Java method is not enough to conclude the experience meets a 200 ms target.

## 4. Mean, Median, and Percentile Latency

Different ways of summarizing latency do not carry the same information.

- **Mean (arithmetic average):** sum of observed durations divided by the number of observations.
- **Median (p50):** roughly 50% of observations have latency no greater than this value according to the quantile definition.
- **p90:** roughly 90% of observations fall at or below the percentile threshold.
- **p95:** characterizes the tail of the slowest 5% of requests.
- **p99:** characterizes the tail of the slowest 1% of requests.
- **p99.9:** focuses on very rare observations; requires a substantial sample count.

For example, with 1,000 requests, one percentile calculation method might yield:

| Metric | Illustrative value |
|---|---:|
| p50 | 35 ms |
| p90 | 80 ms |
| p95 | 120 ms |
| p99 | 480 ms |
| max | 2,400 ms |

Looking only at p50 = 35 ms can miss a group of requests with very high latency. Users hitting the p99 group are still impacted even though "on average it is fairly fast."

### Why can the average be misleading?

Suppose 99 requests take 10 ms and 1 request takes 2,000 ms:

\[
Mean = \frac{99\times10 + 2000}{100} = 29.9\text{ ms}
\]

The mean is just under 30 ms, yet the user experiencing the slowest request waits **2 seconds**. Therefore, when evaluating interactive services, measure appropriate percentiles as well rather than reporting only the mean.

**A percentile is not an absolute guarantee for every request.** A target of p99 ≤ 400 ms still allows a small fraction of requests to exceed the threshold, depending on the SLO definition and measurement window.

## 5. Understanding p99 and Sample Size Properly

In a set of 10,000 requests, p99 lies near the boundary between the faster 99% and the slowest 1%. However, measurement tools may use different quantile calculation methods, including nearest-rank, interpolation, or histograms.

Nearest-rank example on an ascending sorted list:

\[
rank(p) = \lceil p \times N \rceil
\]

With p = 0.99 and N = 100, rank = 99 (1-based indexing). The value at position 99 is p99 under this definition.

### Do not draw conclusions from p99 on too small a sample

If there are only a few dozen observations, "p99" essentially reflects one of the largest values and has high statistical uncertainty. When sample counts are low, display **N**, error count, max, and collection duration alongside the percentile.

With low traffic volume, you can choose a longer window, a more suitable metric, or explicitly report the uncertainty. Never turn an under-sampled p99 number into proof that a system meets a strict SLO.

### Do not average percentiles

If instance A has p99 = 100 ms and instance B has p99 = 900 ms, **(100 + 900)/2 = 500 ms is not the system-wide p99**.

Why?

- The two instances may process different numbers of requests.
- Their latency distributions have different shapes.
- Percentiles are not linear like request counts.

To compute cluster-wide p99, you must aggregate raw observations or mergeable histogram/bucket data properly. Never average p99 values across instances or minutes and claim the result is the overall percentile.

## 6. Tail Latency and the Request Critical Path

**Tail latency** refers to the upper tail of the response-time distribution, commonly tracked via p95, p99, or p99.9.

Common causes include:

- Queues growing under high load.
- Garbage collection pauses or allocation churn.
- Lock contention and scheduler delays.
- Database query spikes.
- Cache misses triggering calls to slower layers.
- Network retransmissions or timeouts in dependent services.
- Certain payloads being larger than average.
- Retries causing a request to go through multiple attempts.

### Fan-out tasks

If a request calls multiple services concurrently and waits for all of them to finish, the request's latency is usually governed by **the slowest branch**, not the average of the branches.

~~~text
Overall request
    |
    +---- Service A: 20 ms ---+
    |                        |
    +---- Service B: 45 ms ---+--> Aggregated after all three complete
    |                        |
    +---- Service C: 400 ms --+
~~~

Such a critical path can degrade tail latency even when most dependencies are fast. Track both **end-to-end latency** and per-dependency latency, and apply timeout/fallback policies aligned with business requirements.

Do not optimize a 1 ms method if the critical path regularly sits in a slow 300 ms database call.

## 7. Distinguishing Queue Wait, Service Time, and End-to-End

The total duration of a task typically consists of multiple components:

\[
W_{total} \approx W_{queue} + W_{service} + W_{transport}
\]

The breakdown depends on the system; some components may overlap in time, so simple addition is not strictly exact in every case.

Example:

~~~text
Arrival: 00 ms
         |
         | Queue wait 180 ms
         v
Start: 180 ms
         |
         | Work time 20 ms
         v
Done: 200 ms
~~~

If you only measure from when the worker starts processing, you report 20 ms, even though the task took **200 ms from entering the queue**.

Therefore, when setting latency SLOs, you usually need to keep at least two numbers:

1. **End-to-end** from the boundary the user/caller cares about.
2. **Service time** or segmented stages for root-cause investigation.

Measure timestamps using the same appropriate clock source. Within the same JVM process, use **System.nanoTime()** to measure elapsed intervals; do not use **System.currentTimeMillis()** for short duration calculations where the system clock may be adjusted.

## 8. Throughput: Measure Completion Rate, Not Just Arrival Rate

Throughput is typically calculated as:

\[
Throughput = \frac{\text{completed work}}{\text{elapsed time}}
\]

For APIs, units may include:

- **Requests per second (RPS):** requests per second.
- **Transactions per second (TPS):** business-defined transactions per second.
- **Messages per second:** messages processed per second.
- **MiB/s:** bytes of data processed or transferred per second.

Do not compare RPS with TPS if a single transaction consists of multiple requests.

### Arrival rate differs from completion rate

Suppose:

~~~text
Incoming load:         500 requests/s
Application completes: 350 requests/s
Difference:            150 requests/s
~~~

Without rejection or load shedding, the backlog can grow. **The number of requests sent into the system is not successfully processed throughput.**

Track three distinct metric streams:

| Metric | Question answered |
|---|---|
| **Offered/arrival rate** | How many requests arrive per second? |
| **Admitted rate** | How many requests are accepted by the system? |
| **Completed/success rate** | How many requests complete, and how many succeed? |

A load generator can send 1,000 RPS, but if the server only completes 400 RPS while most fail or time out, you cannot report successful throughput as 1,000 RPS.

## 9. Latency and Throughput Do Not Scale Linearly

At low load, an application may respond quickly and use little CPU. As load increases, throughput usually rises up to a threshold. Near resource limits, queue wait and tail latency can rise sharply while throughput improves very little or drops.

~~~text
Latency
   ^
   |                      /
   |                    /
   |                 __/
   |______________--/
   +----------------------------> Offered load
                   near-saturation region

Throughput
   ^
   |             __________
   |          __/
   |       __/
   |______/
   +----------------------------> Offered load
~~~

This is an **illustrative trend diagram**, not a guaranteed quantitative curve for every system.

Performance targets should usually select an **operating point with headroom**, not the maximum throughput point right before the application collapses.

Example requirements:

- At 300 RPS load, p99 ≤ 400 ms and success ≥ 99.9%.
- CPU/connection pools retain spare capacity to handle short traffic bursts.
- Load beyond the threshold is throttled or explicitly rejected rather than letting queues grow indefinitely.

## 10. Little's Law: Relating Concurrency, Throughput, and Latency

In a relatively stable system, **Little's Law** states:

\[
L = \lambda \times W
\]

Where:

- **L**: average number of work items currently inside the system (*in flight*).
- **λ**: average steady-state completion/arrival rate, in items/second.
- **W**: average time each item spends in the system, in seconds.

Example:

\[
\lambda = 400\ \text{requests/s},\quad
W = 0.25\ \text{s}
\]

Then:

\[
L = 400 \times 0.25 = 100
\]

There are roughly **100 requests in the system on average** under steady-state conditions, across the same measurement boundary.

### Do not confuse in-flight work items with CPU core count

A request waiting on the network can still count as in-flight even though it is not occupying a CPU core to execute continuously. Virtual threads do not turn the formula into "each request needs one core" either.

### Conditions of applicability

Little's Law applies to **averages and consistent measurement boundaries**, when the system is sufficiently stable during the observation interval. If queues are growing without bound and arrival rate differs from completion rate, using a few instantaneous measurements to infer "capacity" can be very misleading.

The formula serves to **sanity-check your measurements**, not to prove by itself that the application can sustain every level of concurrency.

## 11. Concurrency, Parallelism, and Resource Limits

These two terms are not synonymous:

- **Concurrency:** multiple tasks in progress or waiting to complete during the same period.
- **Parallelism:** multiple tasks genuinely executing simultaneously on CPUs or other resources.

A Java application can handle 1,000 concurrent requests while having only 8 CPU cores; many requests are waiting on the database or network.

Notable limits:

- Number of CPU cores and container CPU quota.
- Number of connections to the database or external systems.
- Concurrent request limits of dependencies.
- Number of file descriptors/sockets.
- Queue capacity, memory holding tasks, and caches.
- Disk IOPS and storage device throughput.
- Network bandwidth and external service limits.

### Virtual threads do not eliminate bottlenecks

Virtual threads are a modern Java feature that makes representing many waiting tasks in a thread-per-task model more convenient. However, increasing the number of virtual threads **does not automatically increase CPU, database connections, or downstream capacity**.

For example, if a connection pool only allows 20 concurrent active queries, creating 5,000 more virtual threads may simply increase the number of requests waiting on the pool. Measure **pool wait time**, queue depth, and latency before concluding "not enough threads."

## 12. Measuring CPU Utilization Accurately

CPU utilization answers how much CPU capacity was used over a time interval. However, a CPU percentage is only meaningful when you know **the denominator**:

- Per core or across the entire machine?
- Relative to container quota or host?
- JVM process only or the whole system?
- Over a 1-second, 30-second, or 5-minute window?

A process using 200% CPU in a tool that counts 100% per core may simply be consuming the equivalent of two cores—not necessarily a bug. In container environments, the CPU quota may be lower than the number of host cores visible to the OS.

### Related signals

| Signal | Possible implication |
|---|---|
| Sustained high process CPU | CPU-bound load, busy loop, or heavy GC/background work |
| Low CPU but high latency | Waiting on locks, database, I/O, queues, or dependencies |
| High CPU throttling in container | Constrained by CPU quota |
| CPU rises alongside allocation rate | Possibly heavy allocation/GC; cross-check with JFR |
| High CPU but flat throughput | Near saturation, contention, or redundant work |

**100% CPU does not by itself prove a bug**, and 30% CPU does not by itself prove the system has 70% spare capacity. A single dependency may already be saturated while application CPU remains idle.

CPU targets should act as **guardrails** interpreted alongside throughput, latency, errors, and headroom, rather than using one fixed threshold for all system types.

## 13. Heap Utilization, Allocation Rate, and GC

For the JVM, **heap used** is only one part of the memory story.

Different quantities:

- **Heap used:** heap memory currently in use according to the corresponding metric.
- **Heap committed:** heap memory the JVM has reserved/committed.
- **Heap max:** maximum heap limit per configuration/environment.
- **Allocation rate:** amount of object memory allocated per unit of time.
- **Live set:** data that remains alive after an appropriate collection.
- **GC pause duration:** time during which parts of application work are paused by the corresponding GC phases.
- **GC CPU/work:** CPU resources spent on GC; not just pause time.

Example application with a 4 GiB heap:

~~~text
Heap max:          4.0 GiB
Heap committed:    3.0 GiB
Current heap used: 2.2 GiB
~~~

You must not conclude the program **uses exactly 2.2 GiB of OS RAM**. The process also includes native memory, metaspace, code cache, thread stacks, direct buffers, and other JVM structures.

### High allocation rate does not equal a memory leak

A service handling many requests can allocate many short-lived objects. They are reclaimed normally by GC. By contrast, a memory leak can cause the **live set or retained memory** to grow steadily even under stable load.

When investigating:

1. Compare at the same workload level.
2. Observe memory across multiple GC cycles.
3. Track allocation rate and object allocation profiles.
4. Check whether queues/caches are growing unboundedly.
5. Correlate latency spikes with GC pauses and CPU.

Do not tune the heap by looking at a single snapshot of **used** memory.

## 14. GC Pauses and the Latency Budget

GC can contribute to tail latency, but **not every slow request is caused by GC**.

Suppose the end-to-end p99 target is 200 ms. If some requests already spend 170 ms in queues and database calls, little margin remains for JVM processing, serialization, transport, and events such as GC pauses.

You can draw up an illustrative **latency budget**:

| Component | Planned budget |
|---|---:|
| Gateway/transport | 15 ms |
| Queue wait | 20 ms |
| Application logic | 35 ms |
| Database | 80 ms |
| Serialization/response | 15 ms |
| Variance buffer | 35 ms |
| **Total** | **200 ms** |

This table is a planning model, not proof that components can simply be summed in all parallel fan-out scenarios. Total distributions and per-component percentiles do not add linearly.

**Do not sum per-dependency p99s to infer end-to-end p99**, and do not subtract database p99 from end-to-end p99 to infer an exact "remaining p99." To understand the critical path, use timelines/traces and actual distribution analysis.

### Choosing a collector based on measurements

Modern Java offers GC options tailored to throughput, latency, and footprint needs. Do not switch GCs based on generic advice without knowing your workload, heap, CPU quota, and targets. Use JFR/GC log data and controlled tests under identical conditions to evaluate.

## 15. Native Memory, RSS, and Container Limits

A Java process can use memory outside the heap for:

- Direct buffers and native/off-heap regions.
- Thread stacks.
- Metaspace and runtime structures.
- JIT code cache.
- Native libraries and memory allocated by those libraries.
- Other internal JVM components.

**RSS (resident set size)** reflects an OS-level physical memory concept for the process; it is not synonymous with **heap used** and is not a simple sum of all fields reported by the JVM.

Hypothetical example:

~~~text
Heap used:       1.5 GiB
Heap committed:  2.0 GiB
Direct buffers:  0.3 GiB
Other regions:   variable
Process RSS:     can be significantly larger than heap used
~~~

A service can hit container memory limits even when the heap has not reached **-Xmx**, because non-heap/native regions also consume resources.

### Resource targets to state clearly

- Heap limits (if applicable) and live-set behavior.
- RSS or container working set under an appropriate budget.
- Reasonable allocation rate that does not cause GC overhead beyond target.
- Connection, thread, and file descriptor counts do not grow without bound.
- Bounded queue depths and caches with eviction policies.

**Do not set Xmx equal to the entire container memory limit** and ignore native memory and JVM overhead.

## 16. I/O, Database Pools, and Contention

When latency rises while CPU is not saturated, look at **waiting** and **contention**.

Common wait points:

~~~text
HTTP request
    |
    +--> Wait in executor queue
    |
    +--> Wait to acquire DB connection
    |
    +--> Wait on database query
    |
    +--> Wait on synchronized lock
    |
    +--> Wait on network call
    |
    +--> Return response
~~~

Useful metrics:

| Area | Metrics |
|---|---|
| Database pool | Active/idle connections, pending borrowers, wait time |
| HTTP client | Connection acquisition, DNS/connect/TLS/read durations |
| Worker queue | Queue length, enqueue/dequeue rate, wait time, rejections |
| Locking | Contention duration, blocked threads, lock owner |
| Storage | Read/write latency, throughput, IOPS, queue depth |
| Network | Request latency, retries, timeouts, errors, bytes |
| Downstream API | p95/p99, availability, rate limiting |

Adding threads only helps if the missing concurrency type is actually the bottleneck. If the cause is a small connection pool or an exhausted database, adding threads usually creates more queued work.

## 17. Tying Error Rate to Performance Targets

A system that fails immediately can show low latency and high completion throughput, yet **fail service targets**.

Example:

~~~text
10,000 requests sent
 9,000 responses are 503 errors in 2 ms
 1,000 requests succeed in 100 ms
~~~

If you only compute response latency across all requests, the numbers may look "good" because errors return very quickly.

Separate:

- **Total completed request rate**.
- **Successful request rate**.
- **Error rate by category** (4xx, 5xx, timeouts, rejections, or business errors).
- **Latency of requests meeting criteria** and end-to-end latency of all requests per the SLI definition.
- **Pending** or abandoned requests.

Throughput targets **must include quality conditions**, such as "at least 300 successful requests/second with p99 ≤ 400 ms and error rate ≤ 0.1%," rather than merely "return 300 responses/second."

Error classification needs a clear contract: a 4xx error caused by invalid user input may not reflect a server availability failure, though it still needs to be tracked for operations and security.

## 18. Timeouts, Retries, and Load Amplification

Suppose a request requires one downstream call. When downstream slows down, the client automatically retries up to three times. For the same incoming request rate, the actual number of calls reaching downstream can rise substantially.

~~~text
Request from caller
      |
      +-- Attempt 1: timeout
      |
      +-- Attempt 2: timeout
      |
      +-- Attempt 3: success / failure
~~~

If many clients retry immediately at once, load can surge just when downstream is weakened, worsening tail latency further.

When setting SLOs and designing performance experiments:

1. State explicitly whether retries are enabled or disabled.
2. Count **attempt rate** separately from **logical request rate**.
3. Track retry, timeout, and rejection rates.
4. Enforce an overall deadline, backoff/jitter, and an attempt cap.
5. For operations with side effects, require appropriate idempotency mechanisms.
6. Do not treat the latency of the final attempt as the end-to-end latency of the overall request.

**A timeout at the CompletableFuture layer does not automatically stop the background task**; if the request timed out while the task still holds a connection or CPU, actual load can exceed the observed successful request rate.

## 19. Setting SLOs by Workload Class

Do not mix request groups with vastly different costs and use a single combined percentile to conclude every endpoint passes.

For example, a service has:

- **GET /products/{id}**: short, high-frequency lookup.
- **POST /orders**: data write and multi-step validation.
- **POST /reports**: large report generation.

If 95% of traffic consists of very fast lookups, a service-wide p95 can hide that **POST /orders** is consistently slow.

Targets should be broken down by:

- Endpoint or **request class**.
- Synchronous or asynchronous; background jobs have separate completion times.
- Payload size or data volume.
- Region, tenant, or customer tier requiring observation.
- Cache hit/miss.
- Outcome type (success, timeout, error).
- Environment and instance count.

Do not create countless unique-label metrics: high-cardinality labels can consume excessive RAM and storage in observability systems. Choose bounded, meaningful labels.

## 20. Designing Acceptance Targets with a Load Matrix

One average load level is not enough to test behavior as load rises. You can design a **load envelope**:

| Illustrative scenario | Offered load | Duration | Objective |
|---|---:|---:|---|
| Idle | 5 RPS | 5 minutes | Check baseline and stability |
| Normal | 150 RPS | 15 minutes | Meet latency and success SLOs |
| Peak | 300 RPS | 20 minutes | Meet SLOs, CPU/heap/queues within budget |
| Short burst | 600 RPS | 30 seconds | Limit overload, avoid collapse; recover quickly |
| Soak | 200 RPS | 2 hours | No unbounded resource growth |
| Overload | Step increases past threshold | Controlled | Explicit rejection/throttling, no unbounded queues |

These values only illustrate how to construct the matrix. If an application processes a 10 GiB nightly batch, appropriate metrics may be **MiB/s, total batch duration, and peak memory**, not RPS.

### Defining environmental conditions

A load report should include:

- Java/JDK version, GC, and relevant JVM options.
- CPU quota, RAM limit, and instance count.
- Dataset size, record count, and warm/cold cache state.
- Database type and load level of dependencies.
- Pool, connection, and queue configurations.
- Retry, timeout, rate limit, and circuit breaker states.
- Load generator placement and network latency.
- Calculation definitions for success, latency, and measurement duration.

Without context, comparing two runs can lead to false conclusions.

## 21. Measuring Duration with System.nanoTime()

Within the same JVM, **System.nanoTime()** is the standard API for measuring **elapsed time**, not for generating wall-clock calendar timestamps.

~~~java
long start = System.nanoTime();

try {
    performOperation();
} finally {
    long elapsedNanos = System.nanoTime() - start;
    double elapsedMillis = elapsedNanos / 1_000_000.0;

    recordLatency(elapsedMillis);
}
~~~

The snippet assumes `performOperation()` and `recordLatency(...)` are defined. Recording in **finally** ensures both successful and exception-throwing operations are observed, though you still need to record the success/error status.

### Do not use System.currentTimeMillis() for short benchmarks

**System.currentTimeMillis()** is wall-clock calendar time subject to clock adjustments, making it unsuitable compared to `nanoTime` for short interval measurements.

**System.nanoTime()** is only meaningful when taking **the difference between two readings from the same source**; it cannot be converted directly into a date/time or compared as an independent timestamp.

### Avoid measurements that alter the workload

Logging every single request on the hot path can introduce logging overhead larger than the code being measured. In high-load applications, use appropriate histogram/aggregation metrics and avoid retaining every raw event unboundedly in memory.

Do not treat a single 100 ns method call as a reliable benchmark: JIT, dead-code elimination, warm-up, and timer resolution heavily influence microbenchmarks. When benchmarking small code snippets, consider **JMH**, covered later.

## 22. Standalone Java Example: Counting RPS, Error Rate, and Percentiles

The following example illustrates collecting metrics from **the same measurement window**. It uses only Java SE and compiles with a modern JDK. The program uses simulated work so results do not depend on a database or network.

Save as **PerformanceTargetsDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

public final class PerformanceTargetsDemo {
    private PerformanceTargetsDemo() {}

    private static final class Window {
        private final List<Long> durationsNanos = new ArrayList<>();
        private int errors;

        void record(long durationNanos, boolean success) {
            durationsNanos.add(durationNanos);

            if (!success) {
                errors++;
            }
        }

        int completed() {
            return durationsNanos.size();
        }

        int errors() {
            return errors;
        }

        double errorPercent() {
            if (completed() == 0) {
                return Double.NaN;
            }

            return 100.0 * errors / completed();
        }

        double percentileMillis(double p) {
            if (durationsNanos.isEmpty()) {
                return Double.NaN;
            }

            if (!(p > 0.0 && p <= 1.0)) {
                throw new IllegalArgumentException(
                        "Percentile must be in (0, 1]");
            }

            List<Long> sorted = new ArrayList<>(durationsNanos);
            Collections.sort(sorted);

            int rank = (int) Math.ceil(p * sorted.size());
            long nanos = sorted.get(rank - 1);

            return nanos / 1_000_000.0;
        }
    }

    private static void simulatedRequest(int requestId)
            throws InterruptedException {

        // Simulates processing time only; not a real benchmark.
        Thread.sleep(2 + (requestId % 5));

        if (requestId % 25 == 0) {
            throw new IllegalStateException("simulated failure");
        }
    }

    public static void main(String[] args)
            throws InterruptedException {

        // Illustrative warm-up, excluded from the measurement window.
        for (int i = 1; i <= 10; i++) {
            simulatedRequest(i);
        }

        Window window = new Window();
        long windowStart = System.nanoTime();

        for (int id = 1; id <= 100; id++) {
            long start = System.nanoTime();
            boolean success = true;

            try {
                simulatedRequest(id);
            } catch (IllegalStateException exception) {
                success = false;
            } finally {
                window.record(System.nanoTime() - start, success);
            }
        }

        long elapsedNanos = System.nanoTime() - windowStart;
        double seconds = elapsedNanos / 1_000_000_000.0;

        double completedRps = window.completed() / seconds;
        double successfulRps =
                (window.completed() - window.errors()) / seconds;

        System.out.printf(
                Locale.ROOT,
                "completed=%d, errors=%d, errorRate=%.2f%%%n",
                window.completed(),
                window.errors(),
                window.errorPercent()
        );

        System.out.printf(
                Locale.ROOT,
                "completedRps=%.1f, successfulRps=%.1f%n",
                completedRps,
                successfulRps
        );

        System.out.printf(
                Locale.ROOT,
                "p50=%.2f ms, p95=%.2f ms, p99=%.2f ms%n",
                window.percentileMillis(0.50),
                window.percentileMillis(0.95),
                window.percentileMillis(0.99)
        );
    }
}
~~~

Compile and run:

~~~text
javac PerformanceTargetsDemo.java
java PerformanceTargetsDemo
~~~

Fixed results determined by the program logic:

~~~text
completed=100, errors=4, errorRate=4.00%
~~~

**RPS and percentiles do not have fixed values**, as they depend on execution, sleep precision, OS scheduling, and machine load. Never copy a hypothetical p99 value and claim it is a JDK 27 benchmark.

### What is being measured?

1. **System.nanoTime()** records start and end times for each operation.
2. **finally** records latency even when `simulatedRequest` throws an exception.
3. **completed()** counts all completed calls in the window, not just successful ones.
4. **errors()** counts the exact four requests whose ID is divisible by 25.
5. **completedRps** uses the actual elapsed duration of the entire measurement loop.
6. **successfulRps** excludes failed requests from the numerator.
7. **percentileMillis()** sorts samples and computes nearest-rank under a clear definition.
8. The warm-up in the example does not guarantee the JVM reached optimal state; it only illustrates separating the measurement phase.

### Limitations of the example

- Single-threaded; does not measure concurrency or queue wait.
- Latency values are small and artificial; not representative of real HTTP requests.
- Retains all samples in a `List`, unsuitable for unbounded production metrics.
- Does not measure CPU, GC, memory, or external resources.
- Does not simulate open-loop arrival rates or overload.
- Does not prove a production SLO is satisfied.

This is an **example of metric definition and calculation**, not a load-testing framework.

## 23. Histograms, Buckets, and Rolling Windows

A production application cannot store every latency forever in a `List` and sort them all. Observability tools commonly use:

- **Counter:** request, error, retry, and timeout counts.
- **Gauge:** queue depth, active connections, heap used at sampling time.
- **Histogram:** distribution of latency or payload size across buckets.
- **Timer:** measures operation duration, typically combining count and histogram.
- **Tracing:** path of a single request across services, suited for investigating specific slow requests.

### Bucket histogram example

~~~text
latency <=  50 ms : 850 requests
latency <= 100 ms : 940 requests
latency <= 200 ms : 980 requests
latency <= 500 ms : 997 requests
latency >  500 ms :   3 requests
Total              1000 requests
~~~

The numbers in the table are an example of **request distribution by interval**, not the standard cumulative histogram of a specific monitoring product. When implementing Prometheus-style cumulative histograms, each bucket holds the count **≤ threshold**, so it must be interpreted accordingly.

### Time windows

Metrics can be viewed across:

- 1 minute to detect rapid fluctuations.
- 5–15 minutes to reduce noise at moderate request volume.
- 1 hour or a long SLO period to evaluate trends.
- Pre/post-deployment comparison intervals.

When setting an SLO, specify the **window** clearly. Do not compare p99 over 1 minute of very low traffic with p99 over 30 minutes of high load as equivalent measurements.

### Do not aggregate percentiles incorrectly

Aggregate **buckets/counts/sums or raw samples per your tooling contract**, then compute quantiles, rather than averaging per-instance p95/p99 values. With bucket histograms, percentiles are typically estimates whose accuracy depends on bucket widths.

## 24. JDK Flight Recorder (JFR): Observing Root Causes

**Java Flight Recorder (JFR)** is a built-in diagnostic event-recording capability in the modern JDK. It helps observe performance-related activities such as:

- CPU execution samples.
- Garbage collection and pause events.
- Object allocation events.
- Thread scheduling, blocking, and lock contention within enabled events.
- Various I/O and other JVM events depending on version/configuration.
- Application custom events if you actively instrument with the **jdk.jfr** API.

JFR **does not automatically know "what is the checkout API's p99 latency"** unless the application tags requests and measures the corresponding duration. Endpoint-level metrics still need instrumentation at the appropriate boundary.

### Enabling JFR at startup

A command-line example:

~~~text
java -XX:StartFlightRecording=filename=app.jfr,duration=60s,settings=profile -jar app.jar
~~~

This command creates a recording for the specified duration using the profile event configuration. Replace **app.jar** with your actual application artifact; the recording path must have write permissions and sufficient disk space.

### Enabling JFR on a running JVM

~~~text
jcmd -l
jcmd <PID> JFR.start name=perf settings=profile duration=60s filename=perf.jfr
~~~

Replace **<PID>** with the actual process ID. Attaching and running diagnostic commands depends on permissions, runtime, and JVM configuration.

JFR events and configurations have overhead. The overhead is typically suitable for many diagnostic scenarios, yet **it is not zero**; evaluate using the `profile` configuration in production according to operational policy.

### Java Mission Control

**Java Mission Control (JMC)** is a tool commonly used to analyze JFR recordings, inspect allocations, threads, GC, and performance issues. It is a separate tool in the Java ecosystem; do not assume every JDK distribution bundles the JMC GUI.

Use JFR/JMC to **form causal hypotheses**, then cross-check them against actual application latency and throughput.

## 25. `jcmd`, JMX, and JVM Statistics

Alongside JFR, the JDK provides **jcmd** to query diagnostic information from a JVM process.

Examples:

~~~text
jcmd -l
jcmd <PID> GC.heap_info
jcmd <PID> Thread.print
jcmd <PID> JFR.check
~~~

Meanings:

- **GC.heap_info:** heap information for the corresponding GC/runtime.
- **Thread.print:** thread information for investigating waiting states, locks, and deadlocks where applicable.
- **JFR.check:** checks the status of active JFR recordings.

Depending on version, permissions, and configuration, some commands may be unavailable or require different parameters. Do not automatically collect bulk thread dumps or JFR recordings in sensitive environments without assessing overhead and the operational data they may contain.

### Native Memory Tracking (NMT)

If you need to investigate native memory managed by the JVM, you can enable **Native Memory Tracking** at startup with the appropriate option, for example:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Then view information with:

~~~text
jcmd <PID> VM.native_memory summary
~~~

**NMT must be enabled at startup and has overhead**, and it does not track all allocations performed by third-party native code. It does not replace RSS/container metrics or leak checks in external libraries.

### MXBeans

Java provides MXBeans via **java.lang.management** to read runtime metrics programmatically.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage heap =
        ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

double usedMiB = heap.getUsed() / 1_048_576.0;

System.out.printf("heapUsedMiB=%.1f%n", usedMiB);
~~~

**MemoryUsage.getUsed()** returns heap used at the time of the call, not total RSS or the container memory limit. When exporting metrics periodically, combine runtime measurements with OS/container and dependency metrics.

## 26. Symptom Analysis: CPU, GC, Lock, or Dependency?

Certain observation patterns help form **hypotheses**, though they are not sufficient for definitive conclusions:

| Observation | Initial hypothesis | Follow-up measurements |
|---|---|---|
| CPU rises, throughput rises | System is utilizing CPU capacity | p95/p99 and headroom at higher load |
| High CPU, flat throughput | CPU-bound or contention | JFR CPU samples, lock profile, GC |
| Low CPU, high p99 | Waiting on I/O/queues/locks | Pool wait, thread states, dependency p99 |
| Heap used rises steadily | Cache/backlog or live-set growth | Post-GC heap, allocation profile, queue/cache sizes |
| GC pause spikes align with slow requests | GC may contribute to tail latency | JFR timeline/traces at the same timestamps |
| Error rate rises as RPS increases | Overload or downstream limits | Rejections, timeouts, pools, network |
| Stable p50, worsening p99 | Tail amplification/queues/hotspots | Per-endpoint latency, queue time, downstream traces |
| High client RPS, low successful RPS | Many errors, timeouts, or rejections | Completion/error classification |
| RSS rises while heap is stable | Native/off-heap or environment | NMT, direct buffers, thread stacks, OS metrics |

**Correlation does not by itself prove causation.** For example, GC pauses and p99 rising together may both be driven by a large traffic surge. Controlled experiments or timeline analysis are necessary next steps.

## 27. Designing Reproducible Load Tests

A good test does not merely generate many requests; it reproduces the conditions users experience.

### Preparation phase

1. Define the SLOs and resource thresholds to verify.
2. Choose test data with realistic size, distribution, and cache hit/miss ratios.
3. Configure matching instance count, CPU/RAM quotas, and dependency settings.
4. Confirm the load generator itself does not become the bottleneck.
5. Specify retries, timeouts, and load-control mechanisms.
6. Prepare metrics for latency, success, errors, throughput, CPU, GC, memory, and queues.
7. Define how to restore state after tests if write operations are involved.

### Execution phases

~~~text
Warm-up ----> Steady state ----> Peak/burst ----> Recovery
   |                |                |             |
   v                v                v             v
JIT/caches     Measure SLOs     Measure overload  Measure recovery
stabilize      normally         and backpressure  time
~~~

- **Warm-up:** generate enough activity for JIT compilation, caches, and connection pools to reach a steady state.
- **Steady state:** collect stable measurements at the target load level.
- **Peak/burst:** increase load in a controlled manner; observe saturation regions and rejection policies.
- **Recovery:** reduce load; observe whether queues, latency, and memory return to normal levels.
- **Soak:** run longer to detect resource accumulation and issues that only surface over time.

Do not use results solely from the warm-up phase to judge steady-state throughput.

### Repeatability and comparison

For every run, record configuration, date/time, commit/build, JDK, load level, dataset, and environment changes. When comparing two options, keep unrelated variables as identical as possible, repeat enough times, and inspect variance.

A 1–2% improvement in a test with 10% noise is insufficient evidence to conclude an optimization is effective.

## 28. Open-Loop, Closed-Loop, and Coordinated Omission

There are two common ways to model load:

- **Closed-loop:** each client/worker sends the next request after the previous request finishes.
- **Open-loop:** requests are scheduled to arrive at a target input rate, relatively independent of when previous requests finish.

Closed-loop can be useful for certain user models, but when the server slows down, the client's sending rate drops as well. This can cause measurements to **mask slow periods or the requests that would have arrived**, if the real workload has an independent arrival rate.

### Coordinated omission

A load generator that sends the next request only **after** the previous one completes can skip the moments when another independent client would have sent requests while the server was stalled/slow. Reported latencies can look artificially optimistic.

This phenomenon is commonly known as **coordinated omission**. To avoid it:

1. Choose a load model that reflects the real workload.
2. For independent arrival rates, use a tool that schedules requests at the configured pace.
3. Clearly define whether the start timestamp is when **the request was scheduled to arrive**, **actually sent**, or **received by the server**.
4. Count missed, rejected, or unsent requests caused by an overloaded load generator.
5. Do not exclude queue time from end-to-end latency if the queue is part of the request journey being measured.

Not every test has to be open-loop, but reports must describe the load generation model and the limitations of the measurement.

## 29. Microbenchmarks with JMH vs. End-to-End Testing

**JMH (Java Microbenchmark Harness)** is a benchmarking tool in the OpenJDK ecosystem commonly used to measure small Java operations under appropriate warm-up, forking, and measurement methodology.

JMH **is not an API automatically included in every Java SE application**. To use it, integrate JMH's dependencies/plugins into your benchmark workflow and run with appropriate settings.

### When to use JMH?

Examples of suitable questions:

- How much faster is one parsing method than another on the same input?
- Which `Map` implementation has appropriate lookup cost in a specific scenario?
- How does an allocation or data-conversion approach affect allocation?

Questions JMH alone cannot answer:

- Does the checkout API meet p99 400 ms at 500 RPS?
- Does database pool contention occur with 200 concurrent users?
- How long does recovery take after a downstream timeout?

Those questions require **load tests or integration tests on the full system**.

### Avoid hand-rolling a microbenchmark loop

~~~java
// Do not treat this as a reliable benchmark:
long start = System.nanoTime();

for (int i = 0; i < 1_000; i++) {
    calculateSomething();
}

System.out.println(System.nanoTime() - start);
~~~

JIT may optimize away or eliminate work, and warm-up effects and background noise can dominate the reading. If a microbenchmark is genuinely needed, use a dedicated experimental harness like JMH and ensure computed results are not unintentionally optimized away.

## 30. Performance Targets and Operational Cost

Increasing throughput by doubling CPU, tripling heap, or adding more instances may be a sound decision, provided the trade-offs are documented.

Useful measures:

- **Successful requests/second/instance** while meeting the defined SLOs.
- **CPU-seconds/request** for an equivalent workload.
- **Bytes allocated/request**.
- **Infrastructure cost per million successful requests**.
- **Minimum instances** required for peak traffic plus headroom.
- **Recovery time** after an overload burst or dependency degradation.

Do not optimize cost by eliminating all headroom. During unexpected traffic spikes or an instance failure, the system still needs reserve capacity to uphold SLOs or shed load cleanly.

### Capacity planning

You can make a rough estimate:

\[
Instances_{theoretical} \approx
\frac{\text{target successful RPS}}{\text{measured sustainable RPS per instance}}
\]

This is **not a ready-to-deploy formula**: you must account for replication, traffic variability, failure domains, instance loss, network latency, databases/shared services, and headroom. Sustainable RPS must be measured **while latency, error, and resource targets are met**, not as maximum throughput from a short burst run.

## 31. Common Pitfalls

| Pitfall | Consequence | Better practice |
|---|---|---|
| Setting targets like "faster" without units/thresholds | Impossible to verify | Write measurable SLIs/SLOs |
| Reporting only average latency | Hides tail latency | Track p50, p95, p99, and N |
| Averaging p99 across multiple instances | Statistically invalid | Aggregate histograms or raw samples properly |
| Not separating endpoints/payloads | Fast operations mask slow endpoints | Segment workloads meaningfully |
| Measuring only service time, ignoring queues | Users still experience slowness | Measure end-to-end and queue wait |
| Measuring only successful requests | Misses timeouts/errors | Record all completions and SLI rules |
| Calling offered RPS "successful throughput" | Overstates capacity | Separate offered, admitted, completed, and successful |
| Increasing threads whenever CPU is low | Bottleneck may be a dependency | Measure pools/queues/locks/I/O |
| Concluding a leak from high heap used | Confuses heap usage with live set | Observe post-GC heap over time |
| Treating heap used as RSS | Ignores native memory | Track process/container memory |
| Using `sleep` to "wait until tasks finish" | Does not guarantee completion | Use `Future`/`join` and proper synchronization |
| Benchmarking un-warmed JIT and comparing | Skewed by startup | Separate warm-up from steady state |
| Saturated load generator | Cannot tell what the server actually handles | Monitor load generator health |
| Using closed-loop without noting coordinated omission | Reports overly optimistic latency | Specify arrival model and timestamps |
| Using JMH to claim system-wide p99 | Wrong experimental scope | Run end-to-end load tests |
| Optimizing a benchmark while ignoring error rate | Fast because it returns errors | Tie SLOs to quality |
| Allowing unbounded load into growing queues | Latency and memory collapse | Apply backpressure, capacity limits, rejection |
| Aggressive retries under heavy load | Amplifies overload | Deadlines, backoff, attempt limits |
| Changing GC/JVM flags without a baseline | Hard to attribute impact or cause | Run controlled comparative tests |
| Looking at a single JVM snapshot | Misses trends and spikes | Use time series, JFR, and multiple windows |

## 32. Checklist Before Concluding Targets Are Met

- Have you defined which operations **users or callers** care about?
- Does each SLI have clear **measurement boundaries, units, denominator, and time window**?
- Does latency distinguish **end-to-end, queue wait, service time, and dependency latency**?
- Are appropriate percentiles tracked alongside **sample count** and error rate?
- Have you avoided averaging percentiles across nodes or windows?
- Does throughput separate **offered, admitted, completed, and successful**?
- Are latency/throughput targets tied to **load level, payload, instance count, and configuration**?
- Is CPU measured appropriately **per process/container/quota**?
- Are heap used/committed/max, allocation, GC pauses, and live set measured as needed?
- Are RSS/native memory, direct buffers, threads, and off-heap resources tracked?
- When CPU is low but latency is high, have locks, queues, database pools, and network been checked?
- Have you accounted for the difference between **concurrency and parallelism**?
- Have recovery behavior, overload handling, timeouts, and retries been measured?
- Do you know whether the test is **open-loop or closed-loop**, and the risk of coordinated omission?
- Does the load generator have enough capacity to emit requests at the required rate?
- Have **warm-up, steady state, peak, soak, and recovery** been separated?
- Are JFR/jcmd/metrics/tracing used for their appropriate investigative purpose?
- Have you avoided treating microbenchmark p99 as an end-to-end SLO?
- Were tests repeated, full configurations saved, and noise identified?
- Are conclusions based on **multiple metrics under identical load conditions**, rather than a single flattering chart?

## Conclusion

Setting performance targets for Java 27 requires combining **latency, throughput, error rate, and resource utilization** within the same workload context. **p95/p99** expose slow requests, **successful throughput** demonstrates quality serving capacity, and **CPU, heap, GC, native memory, queue, and dependency metrics** show whether the system is approaching its limits.

A good target is verifiable: **which operation, at what load, over what time window, with what percentile, error, and resource thresholds**. Measure at the right boundaries, do not sum or average percentiles improperly, separate offered load from completed throughput, and always preserve headroom for load fluctuations.

With **System.nanoTime()**, **JFR**, **jcmd**, **MXBeans**, suitable load-testing tools, and reproducible experimental workflows, engineering teams can move from gut feelings that "the program is fast" to evidence-based technical decisions. Performance optimization is meaningful only when it improves **defined business objectives** without compromising reliability or causing uncontrolled resource costs.
