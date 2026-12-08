# Setting Requirements for Latency, Throughput, and Memory Limits

A service that returns the correct result but takes 12 seconds to complete a request usually does not provide a good experience. A service that responds in 30 milliseconds when there is only one user can also become unusable when hundreds of requests arrive at the same time. A system that achieves the desired speed for a few minutes but uses increasingly more memory until the operating system terminates the process also fails operational requirements.

In the **Performance and Resources** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we learn how to turn descriptions like "fast", "handles high load well", and "does not consume much RAM" into **measurable and verifiable performance contracts**. The goal of code quality is not merely to run correctly once, but also to be **reliable, understandable, and easy to change** under agreed-upon usage conditions.

## 1. Three Metrics Answer Three Different Questions

| Metric | Question to Answer | Common Units | Common Misconceptions |
| --- | --- | --- | --- |
| **Latency** | How long does a request take from start until the caller receives the result? | ms, s; percentiles p50, p95, p99 | A low average does not guarantee most users avoid slow requests |
| **Throughput** | How much work does the system complete per unit of time? | requests/s, transactions/s, records/s | Many requests sent does not mean many requests completed |
| **Memory** | How much memory resource does the process use during operation and under increased load? | MiB, GiB; heap, RSS, peak usage | A Java heap limit does not equal a limit on the entire process memory |

The three metrics are interrelated, but they cannot substitute for one another. Increasing the number of threads can improve throughput within a certain load range, but it increases memory overhead, CPU contention, and latency under overload. Caching can reduce read latency, yet it consumes additional memory and requires eviction and data refresh strategies.

**Algorithmic complexity** such as `O(n)` is also only part of the story. An `O(n)` algorithm may be fast enough for 20 items yet fail to meet requirements when the input grows to millions of items; an algorithm with good complexity can still be slow due to I/O, locks, memory allocation, or network calls.

## 2. A Good Performance Requirement Must Include Measurement Conditions

Statements like "the API must be fast", "the system handles many orders", or "memory is not too large" **lack clear acceptance criteria**. Developers cannot tell when the work is done, and testers also have difficulty determining the pass criteria.

A verifiable requirement typically includes:

1. **Function or flow:** which request is being measured, and where it starts and ends.
2. **Workload volume and distribution:** request rate, data size, ratio of heavy to light operations, and cache state.
3. **Metrics:** percentile latency, completed throughput, error rate, or memory usage.
4. **Target thresholds:** concrete numbers with clear units.
5. **Evaluation window:** over 5 minutes, 30 minutes, or a longer operational window.
6. **Environment and configuration:** CPU count, RAM/container limits, JDK version, database, connection settings, and network.
7. **Failure conditions:** errors, timeouts, overload rejections, and behavior when the system reaches its limit.

### 2.1. Example Contract for a Quote API

Suppose a team needs to verify the `POST /quotes` API that returns price quotes for orders. The numbers below are **hypothetical lesson targets**, not universal standards for every service.

**Scope and test load:**

- Each request has 1 to 20 line items; 90% of requests have at most 10 line items.
- 90% of requests belong to standard quotes, and 10% require additional complex discount rules.
- The load generator produces **300 arriving requests per second** during the steady phase; the request stream is distributed according to a confirmed business pattern.
- The test environment has 2 vCPUs and a 512 MiB container memory limit per instance; dependent services are configured and monitored separately.
- Start up and warm up the system first; then measure continuously for **30 minutes**.

**Illustrative acceptance criteria:**

| Requirement | Measurement Definition in This Example | Hypothetical Threshold |
| --- | --- | --- |
| p95 latency | From when the load generator sends the request until the full response is received, over completed requests in the 30-minute window | `p95 <= 200 ms` |
| p99 latency | Same measurement scope as p95; in addition, timeouts must be tracked separately | `p99 <= 500 ms` |
| Throughput | Number of **completed** requests per second, not merely sent requests | At least `300 requests/s` on average over the measurement window at an offered load of 300 requests/s |
| Error rate | Failed or timed-out requests divided by total requests sent in the window; classify expected business errors separately | No more than `0.5%` unexpected errors |
| Process memory | RSS of the process inside the container, observed throughout the test window | Must not exceed `384 MiB` |
| Stability | Monitor queues, wait time, CPU, GC, and memory throughout the entire window | No sustained backlog growth or process OOM/restarts |

All thresholds **must be met simultaneously**, rather than picking one of the three metrics. For example, a system that rejects half the requests to keep p95 looking good fails the error rate and throughput criteria. Similarly, achieving 300 requests/s for 20 seconds and then failing to process requests for the remaining 29 minutes fails the stability requirement.

**Note on definitions:** the table measures latency percentiles over **completed requests**, so timed-out or dropped requests **must not vanish from the report**: they are recorded in the total request denominator and in separate error/timeout metrics. Filtering only very fast successful requests while ignoring slow timed-out requests makes p95/p99 numbers misleading.

### 2.2. Separating SLIs, SLOs, and Test Acceptance Criteria

- **SLI (Service Level Indicator):** a measurement, such as p95 latency over a time interval, successful request rate, or RSS size.
- **SLO (Service Level Objective):** a target attached to an SLI over **an evaluation window**. For example, "the valid response rate over 7 days is at least 99.9%" is an operational objective if an organization chooses it.
- **Load test acceptance criteria:** criteria for a specific test run to pass, for example "300 requests/s for 30 minutes, p95 at most 200 ms, unexpected errors at most 0.5%".

A 30-minute test passing its targets **does not prove a seven-day SLO is met**; it only provides evidence under the specific test environment and load. Conversely, good operational SLOs do not replace periodic verification when algorithms, configurations, or databases change.

## 3. Latency: Measure the Tail of the Distribution

Latency is a **distribution** of many values, not a single fixed number. Suppose we observe 100 requests: most finish in 40–80 ms, while a small number take 500–800 ms waiting on the database. The average may still look relatively good, yet users in the tail have a poor experience.

| Metric | Practical Interpretation |
| --- | --- |
| `p50` (median) | Roughly half of the samples have latency no greater than this value |
| `p95` | Roughly 95% of the samples have latency no greater than this value |
| `p99` | Roughly 99% of the samples have latency no greater than this value |
| Maximum | The slowest measurement observed in the sample set |
| Average (mean) | Sum of latencies divided by sample count; sensitive to extreme values |

Percentiles are usually estimated from samples or histograms. There are multiple percentile interpolation conventions; different tools may report slightly different numbers on small sets. When comparing results, you must know **how samples are collected, aggregated, and how percentiles are computed**.

### 3.1. Defining Start and End Points

For an HTTP request, you can measure:

- **Client-observed latency:** from when the client sends the request until it receives the complete response, including network time under the test conditions.
- **Server-side latency:** from when the server receives the request until the measured processing finishes, not necessarily including all network time.
- **Dependency latency:** the time spent calling SQL, a payment service, or cache inside a request.

These three numbers help analyze **different parts** of the path. You should not compare client-side p95 directly with the p95 of a pure computation function and conclude that the function already "meets the API SLO". To verify a client-facing requirement, measure across the same client boundary.

End-to-end latency can be broken down conceptually as:

```text
Total request time ≈
    queue wait time
  + application processing time
  + dependency time (DB, network, I/O...)
  + response transmission time
```

This is a conceptual breakdown, not a formula for directly adding component p95 values. **The p95 of a sum does not equal the sum of the component p95s** in general, because delays do not necessarily occur simultaneously.

### 3.2. Measuring Time in Java

To measure **elapsed durations** inside the JVM, use `System.nanoTime()` instead of subtracting two `System.currentTimeMillis()` timestamps. `nanoTime()` is suited for relative elapsed time; it is not a calendar wall-clock timestamp.

Conceptual example:

```java
long startedNanos = System.nanoTime();
try {
    return quoteService.quote(request);
} finally {
    long elapsedNanos = System.nanoTime() - startedNanos;
    latencyRecorder.record(elapsedNanos);
}
```

Here, `quoteService`, `request`, and `latencyRecorder` are illustrative objects, not a standalone program. Using `finally` ensures the duration is recorded even when the operation throws an exception. Measurements should be tagged with the **outcome type** (success, business error, infrastructure error) rather than looking only at fast, successful cases.

In production environments, use appropriate observability mechanisms such as histograms with bounded buckets instead of keeping **an in-memory record for every request forever**. Avoid adding very high-cardinality metric labels like `requestId` or `userId` to every sample if the metrics system is not designed to handle that label cardinality.

## 4. Throughput: Completed Work, Not Offered Load

Throughput can be calculated over a window as:

```text
throughput = completed work items / observation duration
```

For example, 18,000 completed requests in 60 seconds corresponds to **300 requests/s on average** over that window. However, if 300 requests arrive every second while the server only finishes 220, the remaining requests can **accumulate in queues, time out, or get rejected**. Therefore, distinguish:

| Concept | Meaning |
| --- | --- |
| Offered load / arrival rate | Number of requests sent per second |
| Completed throughput | Number of requests that finish processing per second |
| Successful throughput | Number of requests that complete **successfully** per second |
| Error/rejection rate | Rate of errors, rejections, and timeouts with clear classification |
| Queue depth | Number of requests waiting for processing at a boundary |
| In-flight/concurrency | Number of operations currently executing or present in the system |

**Under overload**, queues can build up and cause latency to spike sharply even when CPU or a single component has not reached 100%. Database connection limits, shared locks, or external dependencies can be the bottleneck.

### 4.1. Relationship Between Load, Latency, and Concurrent Requests

In a **stable** system with a consistent boundary definition, **Little's Law** gives the relationship:

```text
L = λ × W

L: average number of work items in the system
λ: average throughput across the boundary (items/second)
W: average time a work item spends in the system (seconds)
```

Illustrative example: if the system genuinely completes an average of `300 requests/s` and the **average time** each request spends within the boundary is `0.12 s`, then the average number of requests inside that boundary is roughly `300 × 0.12 = 36`.

Do not substitute `p95` for `W` to infer a similar relationship: the law uses **averages**, not percentiles. When queues grow unboundedly, the load is not yet stable, or λ and W are measured across two different boundaries, this calculation is not a reliable predictor either.

### 4.2. Real-World Load Is Uneven

A test with a steady 300 requests/s can miss **burst** risks: for example, 600 requests/s for 30 seconds before returning to 300 requests/s. Beyond steady-state load, also specify:

- **Peak load to withstand:** how long the peak lasts, and how much latency increase is allowed?
- **Recovery capability:** after the peak passes, do queues drain and does latency return to expected levels?
- **Controlled rejection path:** when the system cannot accept more work, does it return clear overload errors without dropping already-accepted requests?
- **Correlation with errors:** if high throughput is achieved by returning many fast errors, does it meet the requirement?

Peak targets must be verified separately; you cannot assume an API that handles a steady 300 requests/s will handle a 600 requests/s burst well.

## 5. Memory: Specify What Is Being Limited

In Java, "maximum memory 512 MiB" can be interpreted in very different ways:

| Quantity | Includes or Reflects | Notes |
| --- | --- | --- |
| Java heap | Java objects in the heap, managed by GC | `-Xmx` sets the maximum heap size, **not** the entire process limit |
| Metaspace and native memory | Class metadata, JIT code, runtime structures, parts of native libraries | Can grow outside the heap |
| Thread stacks | Stack memory for each thread | Increasing thread count usually increases total memory cost |
| Direct/off-heap buffers | Off-heap buffers, I/O, and libraries | Low heap does not mean the process uses little RAM |
| RSS (*resident set size*) | Amount of process memory pages currently resident in RAM | Differs from heap and has OS/runtime-dependent characteristics |
| Container limit | Configured resource threshold the container is allowed to consume | Exceeding the limit may cause the process to be terminated, depending on the platform |

If a container has a **512 MiB** limit, setting `-Xmx512m` leaves no explicit budget for thread stacks, metaspace, native buffers, or other runtime memory. Therefore, you need a **whole-process memory budget**, not just a heap budget.

Lesson example:

```text
Container memory limit:     512 MiB
Target RSS under load test: <= 384 MiB
Minimum headroom
below container limit:      128 MiB at target RSS
```

This is how you **set a target**; it does not prove that 128 MiB of headroom will be sufficient across every GC cycle, startup phase, thread count change, or traffic burst. To choose an appropriate `-Xmx` and headroom, you must measure live heap after GC, allocation rate, native memory, peak RSS, and behavior under realistic load.

### 5.1. Bounding Inputs and Queues

A queue can grow almost without bound when arrival rate exceeds processing capacity. If each task retains a reference to a large payload, the queue itself drives memory growth. Likewise, calling `readAllBytes()` on user-uploaded files without a size limit can create unpredictable memory pressure.

Places that should have explicit limits:

1. Request size, number of line items, and accepted payload size.
2. Number of concurrently executing tasks.
3. Waiting queue depth, timeouts, and rejection policy.
4. Cache size, time-to-live (TTL), key count, and memory per entry.
5. Number of results held in RAM, especially for report exports or batch processing.
6. Connection and thread counts, and scope of resource cleanup on failure.

A **queue limit** protects the system from unbounded accumulation, though it alone does not guarantee latency SLOs. If too many requests are left waiting, users may time out before their task is even processed.

## 6. Java 17 Example: Bounding Waiting Work

Consider a component running short CPU-bound tasks. Using a thread pool with an unbounded queue under rapid load spikes can retain large numbers of tasks and attached data, driving up memory and latency. One option is to **bound both worker count and queue capacity**, rejecting work when no capacity remains.

### 6.1. Bounded Executor

Example file `BoundedTaskRunner.java`:

```java
package com.example.performance;

import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedTaskRunner implements AutoCloseable {
    private final ThreadPoolExecutor executor;

    public BoundedTaskRunner(int workerCount, int waitingCapacity) {
        if (workerCount <= 0 || waitingCapacity <= 0) {
            throw new IllegalArgumentException("pool sizes must be positive");
        }
        this.executor = new ThreadPoolExecutor(
                workerCount,
                workerCount,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(waitingCapacity),
                new ThreadPoolExecutor.AbortPolicy());
    }

    public void submit(Runnable task) {
        // May throw RejectedExecutionException when the pool is full or closed.
        executor.execute(Objects.requireNonNull(task, "task"));
    }

    @Override
    public void close() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

**Contract of the example:** the number of running tasks does not exceed `workerCount`, and the number of waiting tasks in the internal queue does not exceed `waitingCapacity`. When both workers and queue are full, `AbortPolicy` causes `submit` calls to be rejected with `RejectedExecutionException` rather than continuing to enqueue tasks without limit.

`close()` attempts a controlled shutdown; if tasks remain after the wait period, `shutdownNow()` requests interruption and returns the list of tasks that had not started. **It does not guarantee that every task stops immediately**: task code must handle interruption appropriately. When used in a real application, you must decide how to record and handle cancelled or incomplete tasks rather than assuming they succeeded.

### 6.2. JUnit 5 Verifies the Limit Works

A unit test should not try to "prove p99 under 200 ms" on a laptop or shared CI runner. However, it can verify the **functional property** of the safeguard: a full queue rejects new work.

Example file `BoundedTaskRunnerTest.java`:

```java
package com.example.performance;

import static java.util.concurrent.TimeUnit.SECONDS;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import org.junit.jupiter.api.Test;

class BoundedTaskRunnerTest {
    @Test
    void rejectsWorkWhenWorkersAndQueueAreFull() throws Exception {
        CountDownLatch started = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);

        try (BoundedTaskRunner runner = new BoundedTaskRunner(2, 2)) {
            try {
                // Two tasks running, intentionally waiting for the release signal.
                for (int i = 0; i < 2; i++) {
                    runner.submit(() -> {
                        started.countDown();
                        try {
                            release.await();
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                        }
                    });
                }
                assertTrue(started.await(5, SECONDS));

                // Next two tasks fill the two waiting slots.
                runner.submit(() -> {});
                runner.submit(() -> {});

                assertThrows(RejectedExecutionException.class,
                        () -> runner.submit(() -> {}));
            } finally {
                // Always release tasks even if an assertion above fails.
                release.countDown();
            }
        }
    }
}
```

The test verifies the condition **2 running + 2 waiting → 5th task rejected**, using latches to deterministically construct the observed state. It does not check actual RSS, does not simulate the full HTTP request pipeline, and is not a throughput test. If the HTTP layer has accepted a request and `submit` rejects it, the system still needs to **map the rejection to a clear response**, emit metrics, and handle retries according to business semantics.

### 6.3. Adding a Limit Does Not Automatically Meet Performance Requirements

Choosing `workerCount = 2` and `waitingCapacity = 2` is purely illustrative. Appropriate worker counts depend on whether tasks are **CPU-bound or I/O-bound**, container CPU allocation, dependency wait times, and concurrent request volume. A large queue may reduce short-term rejections while increasing wait time and memory; too few queue slots may raise rejections during legitimate bursts.

The rejection policy must be evaluated alongside **committed response times and error rates**. Meeting a memory limit by rejecting most requests does not simultaneously satisfy latency, throughput, and availability requirements.

## 7. Designing Load Tests for Credible Evidence

A meaningful test must simulate the **workload model** instead of simply repeating a single endpoint with minimal data. Process:

### Step 1 — Describe Scenarios and Expected Mix

List meaningful requests, their proportions, line item counts per order, cache state, database data, and participating dependencies. Define invalid inputs, timeouts, and acceptable rejections under overload.

If testing a quote API, include **small orders**, **multi-line orders**, **orders with complex discounts**, and **orders near discount thresholds**, in proportions matching the target usage scenario. Do not use a single pre-cached request and extrapolate the result to all cases.

### Step 2 — Fix Environment Configuration

Document the JDK, instance count, vCPU and memory limits, heap flags, connection pool settings, database version, network, and load generator configuration. The load generator must not become the bottleneck; monitor its own CPU, network, and errors.

### Step 3 — Warm Up Before Official Measurement

The JVM has startup, class loading, JIT compilation, and cache warming phases. Steady-state evaluation should have an explicitly specified warm-up. However, **startup performance** can be a separate requirement, especially for services that frequently scale up and down; do not accidentally exclude it if users require measuring it.

### Step 4 — Generate Load Matching the Target Model

Distinguish:

- **Open workload:** load is issued at a predetermined arrival rate, such as 300 requests/s on average, without automatically slowing down just because the server responds slowly.
- **Closed workload:** a fixed number of virtual clients send a new request only after the previous one completes; when the server slows down, the arrival rate typically drops as well.

Choosing the wrong model can mask overload. For a requirement to "sustain 300 arriving requests per second", using a closed workload and only observing achieved throughput when the system slows down may fail to verify the real target. Watch out for **coordinated omission**: the load generator skips timestamps where requests should have arrived while the server was stalled, making the latency distribution look better than reality.

### Step 5 — Measure Latency, Throughput, Errors, and Resources Together

Do not record only a single line saying "average = 70 ms". At minimum, capture time-series data for arrival/completion rate, windowed p50/p95/p99, timeouts/errors/rejections, CPU, RSS/heap, GC, connection pool, and queue depth. Document how the tool accounts for requests still in flight when the measurement window ends.

### Step 6 — Run Steady, Ramp-Up, and Peak Tests

| Test Type | Objective |
| --- | --- |
| **Baseline** | Verify latency and memory at low load, and validate measurement tooling accuracy |
| **Load test** | Verify behavior at the exact target load and committed duration |
| **Stress test** | Increase load to find the degradation point, rejection behavior, and recovery |
| **Spike test** | Observe behavior when load rises and drops abruptly |
| **Soak test** | Sustain load longer to uncover accumulation, memory leaks, queue growth, or degradation over time |

You do not need to run every test type after every single-line change. Choose based on change risk, but always **state clearly what evidence exists and what is still missing**.

### Step 7 — Conclude Against All Criteria

A report should answer: were p95 and p99 met; how many completed requests/second were achieved; how many errors/timeouts occurred; how did RSS and heap behave; were queues stable; which CPU or dependency was the limit; did the system recover after peak load; and is the measurement reproducible?

When targets are missed, classify the cause by evidence: CPU bottleneck, wait/lock, I/O, network, GC, cache miss, pool saturation, or retry strategy. Do not default to increasing thread counts or adding caches without identifying the root cause.

## 8. Sample Requirements and Results Report

The following table uses **simulated numbers to practice reading results**, and is not measurement output from a running service:

| Metric | Target | Simulated Result | Assessment |
| --- | --- | --- | --- |
| Incoming request load | 300 requests/s | 300 requests/s for 30 minutes | Matches load condition |
| Completed throughput | At least 300 requests/s average | 298.8 requests/s | **Failed** |
| p95 latency | No more than 200 ms | 170 ms | Passes this metric alone |
| p99 latency | No more than 500 ms | 620 ms | **Failed** |
| Unexpected errors/timeouts | No more than 0.5% of sent requests | 0.4% | Passes this metric alone |
| Process RSS | No more than 384 MiB | Peak 410 MiB | **Failed** |
| Queues | No sustained backlog growth | Grew steadily toward end of test | **Failed** |

In this example, meeting p95 is not enough to declare the API compliant. p99 latency, throughput, RSS, and backlog all signal risk. You should also reconcile how completed requests and requests still pending at the end of the test are counted; a simulated table cannot serve as engineering evidence without accompanying logs, configuration, and measurement methodology.

**Actual measurement recording template:**

```text
Function: POST /quotes
Code version and config: [record commit hash/JDK/container]
Load setup: [arrival rate, request mix, test data]
Warm-up period: [duration]
Measurement window: [start/end, timezone]

Latency: [p50, p95, p99, timeouts, calculation method]
Throughput: [arrived, completed, succeeded, rejected]
Resources: [RSS/heap/GC/CPU/queue/connections]
Functional correctness: [success/expected error counts]
Acceptance criteria: [pass/fail per criterion]
Evidence files: [logs, charts, load generator config]
Limitations: [untested conditions or mocked dependencies]
```

## 9. Trade-Offs Must Be Stated Explicitly

| Option | Can Improve | Cost or Risk |
| --- | --- | --- |
| Increase worker count | Throughput if most time is spent waiting on I/O and resources remain available | Increases thread stack memory, contention, and dependency pressure |
| Add cache | Read latency and DB load | Consumes memory, stale data, unpredictable eviction |
| Process in batches | Per-record overhead | Can increase single-item latency and temporary buffer size |
| Asynchronous processing | Wait time at ingress if contract accepts incomplete results | Adds queues, state tracking, retries, and reconciliation |
| Bounded queues | Prevents unbounded accumulation and enables backpressure | Increases rejected requests when load exceeds capacity |
| Reduce allocations | Can reduce GC pressure | Increases code complexity if hand-optimized too early |
| Add instances | Distributes load if architecture supports it | Increases cost, pressure on shared dependencies, and coordination complexity |

**Do not optimize one metric while violating the remaining constraints.** For example, a 1 GiB cache might bring p95 down to 80 ms, but it is invalid if the container limit is 512 MiB. Saving memory by serializing all processing on a single thread can collapse throughput. Code understandability and modifiability are themselves costs that must be weighed.

## 10. Common Misconceptions

| Misconception | Why It Is Insufficient | Appropriate Practice |
| --- | --- | --- |
| "60 ms average means most users get fast responses." | A small number of very slow requests can be hidden by the average | Measure percentiles, timeouts, and errors |
| "300 requests/s sent means the server processed 300 requests/s." | Requests may be queued, failing, or rejected | Report arrival, completed, and success rates separately |
| "`-Xmx256m` means the container only uses 256 MiB." | Thread stacks, metaspace, direct buffers, and native memory also consume RAM | Measure both RSS/container usage and heap |
| "If p95 is good, p99 does not matter." | A long tail can cause timeouts and poor user experience | Choose targets based on service risk |
| "A unit test with `assertTimeout` is a load test." | It does not generate realistic workload or measure real resource usage | Use load/stress tests with documented environment and load |
| "Adding workers always increases throughput." | It can worsen contention, GC, and dependency bottlenecks | Measure the bottleneck before tuning |
| "Passing a single run is enough." | Results depend on warm-up, caches, load generator, and environment | Repeat under controlled conditions and save configuration |
| "No OOM in 5 minutes means no memory leak." | Small leaks only appear under sustained load | Run soak tests and observe memory over time |
| "Rejecting many requests makes p99 prettier, so it is optimized." | Sacrifices availability and throughput | Evaluate all targets together |
| "The sum of dependency p95s equals end-to-end p95." | Percentiles do not add linearly | Measure end-to-end directly |

## 11. Practice Exercise

A course search API currently serves 120 requests/s. The team wants to support **350 requests/s** at the start of registration. Traffic mix: 80% search by name, 15% multi-criteria filtering, and 5% large list exports. Each container has a 1 GiB RAM limit. A prior ad-hoc test only recorded a 90 ms average and noted "CPU is still low".

Complete the following on your own:

1. **Write a verifiable contract:** propose thresholds for p95/p99, successful throughput, errors/timeouts, and RSS; clarify whether 350 requests/s is offered load or completed throughput; choose measurement duration and load model.
2. **Define measurement boundaries:** does the user need the full JSON or only time to first byte? Should large exports be combined with short searches? If split into groups, explain separate targets for each group.
3. **Design the workload:** how will you simulate the 80/15/5 split, data sizes, warm/cold caches, query parameters, and concurrent users?
4. **Memory budget:** propose maximum RSS relative to the 1 GiB container, limits on large export results, queues, caches, and thread counts; explain why `-Xmx` is insufficient.
5. **Measurement plan:** specify metrics to collect during load, spike, and soak tests; list signs of overload or memory leaks.
6. **Interpret results:** if p95 is 180 ms but p99 is 2,000 ms, process memory hits the limit, and 8% of requests are rejected, can you claim "350 requests/s target achieved"? Why or why not?

**Self-check hints:** targets must be chosen from product requirements—there is no single p95 or RSS threshold right for every system. Distinguish arrival rate from completion rate; for the 5% large export requests, define separate resources and targets or state clearly how they are counted in aggregate metrics. From a 90 ms average at 120 requests/s, you **cannot conclude** the service handles 350 requests/s. If many requests fail or memory exceeds the limit, a good p95 alone is not enough to declare success.

## 12. Key Takeaways

- **Latency** requires defining the observation boundary and percentiles (p95, p99), not just averages.
- **Throughput** must measure completed work alongside offered load, error rates, queues, and peak bursts.
- **Memory limits** must distinguish heap, RSS, and container budget; bound queues, caches, payloads, and concurrent tasks.
- **Testable requirements** must specify function, workload, environment, duration, thresholds, collection method, and overload behavior.
- **One green run does not prove all loads are safe**: load testing requires clear scope, evidence, and stated limitations.

Setting performance requirements means establishing **a contract for behavior under load and resource limits**, rather than picking an arbitrary "fast" number. With a clear contract, the team has a solid basis for prioritizing improvements, catching regressions, and balancing performance with correctness, understandability, and long-term maintainability.
