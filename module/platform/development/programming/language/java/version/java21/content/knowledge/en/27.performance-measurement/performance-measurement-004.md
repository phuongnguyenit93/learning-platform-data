# Modeling Arrival Rate, Concurrency, and Dependency Wait Time

When measuring the performance of a Java service, three quantities need to be examined together: **arrival rate** (the rate at which requests arrive), **concurrency** (the number of requests or operations existing simultaneously), and **dependency wait time** (the time a request waits on other resources or services). Looking only at throughput or average processing time is usually insufficient to explain why latency rises as load increases.

A service may process fast under low load yet slow down abruptly when queues, connection pools, or dependencies hit their limits. Modeling these quantities properly helps estimate in-flight requests, locate saturation points, and choose appropriate concurrency limits. The principles below apply to Java 21 for both platform-thread and virtual-thread applications.

## 1. Distinguishing Arrival Rate, Throughput, and Concurrency

These quantities are related but cannot be used interchangeably:

| Quantity | Meaning | Common unit |
|---|---|---|
| Offered arrival rate | Rate at which requests are sent to the system before admission control decides to accept or reject | requests/second (RPS) |
| Admitted arrival rate | Rate at which requests are accepted by the system for processing | requests/second |
| Throughput | Rate at which requests or operations complete | requests/second or operations/second |
| Concurrency / in-flight | Number of requests or operations that have started but not yet finished at a point in time | requests or operations |
| Latency / response time | Duration from a defined start point to a defined end point | milliseconds or seconds |

In a stable system, if throughput counts all finished requests (succeeded, failed, or canceled), throughput usually approaches the admitted arrival rate. If the metric counts only successes, error and cancellation rates must be tracked separately. When overloaded, offered arrival rate may exceed throughput; the excess is rejected, dropped, or accumulates in queues.

For example, a gateway receives 500 requests/second but admits only 350 requests/second. If only 340 requests/second finish during the same observation window, the 10 requests/second difference causes in-flight requests or queues to grow if the condition persists. You cannot use the 500 RPS figure to compute concurrency for the post-admission processing section; you must use the rate of requests actually entering the measured scope.

## 2. Using Little's Law to Calculate Average Concurrency

Little's Law describes the relationship between the average amount of work inside a stable system, the rate at which work flows through the system, and the average time a unit of work spends in the system:

\[
L = \lambda \times W
\]

Where:

- `L`: average number of requests or operations inside the measured scope (average concurrency).
- `λ` (lambda): arrival rate entering that scope, in requests/operations per second.
- `W`: average time a request/operation spends in that scope, in seconds.

For example, a service admits an average of 240 requests/second and the average duration from admission to completion is 0.25 seconds:

\[
L = 240 \times 0.25 = 60
\]

On average, around 60 requests are in-flight in this scope. This is an average, not a concurrency limit to configure, nor does it mean there are always exactly 60 requests at every instant.

### Must Use the Same Measurement Boundary

`λ` and `W` must describe the same scope. If `λ` is the rate of requests admitted into the service, `W` must be the time from admission until the request leaves the service. Do not multiply the entire gateway's arrival rate by the processing time of a single database query.

Little's Law generally applies to a stable system over a sufficiently long measurement window with finite averages. If queues grow continuously because incoming load exceeds processing capacity, the system is not in steady state; concurrency will keep climbing and a calculation from short-term averages can be misleading.

## 3. Measuring Each Request Stage Separately

A request typically passes through multiple stages: admission, waiting for a worker, CPU processing, waiting for a connection, calling dependencies, processing results, and returning a response. Measure each stage separately to see where time is consumed.

```text
Request arrives
    |
    v
Admission / rate limit
    |
    v
Queue waiting for worker
    |
    v
Application processing
    |
    +------> Wait for connection / permit
    |                  |
    |                  v
    |             Call dependency
    |                  |
    |                  v
    |             Receive result
    |                  |
    +<-----------------+
    |
    v
Build response and complete
```

At a high level:

\[
W_{request} = W_{admission} + W_{queue} + W_{application} + W_{dependency} + W_{response}
\]

This is a decomposition into non-overlapping time intervals. If dependencies are called in parallel, the time a request spends waiting for the dependency group does not equal the sum of individual call durations; it is usually close to the completion time of the slowest branch plus remaining coordination overhead. Therefore, measure using spans or timers along accurate boundaries, rather than summing metrics with overlapping intervals.

### Distinguishing Dependency Wait Time and Service Time

A dependency call may consist of several parts:

- Waiting to acquire a connection from a pool.
- Waiting on a semaphore or client concurrency limit.
- Establishing a connection if connections are not reused.
- Network round trip.
- Dependency server processing time.
- Reading and decoding the response.

If a timer starts before acquiring the connection and ends after reading the response, it measures total client-observed duration. To tell whether the pool is the bottleneck, measure `connection acquisition wait` and `remote call duration` separately.

Do not call the entire duration "server processing time." The client usually cannot accurately separate network time from the server's internal processing time unless the dependency provides corresponding telemetry.

## 4. Dependency Arrival Rate Differs from Service Arrival Rate

An incoming request might call a dependency multiple times, zero times, or call multiple dependencies in parallel. Therefore, arrival rate at each dependency must be calculated individually.

If each request calls a dependency an average of `k` times and requests are admitted at rate `λ_request`, the operation arrival rate to that dependency is approximately:

\[
\lambda_{dep} = \lambda_{request} \times E[k]
\]

For example, a service receives 200 requests/second. Each request calls inventory an average of 1.2 times (some requests require an extra check). Then:

\[
\lambda_{inventory} = 200 \times 1.2 = 240\ operations/second
\]

If one inventory operation in the measured scope averages 0.12 seconds:

\[
L_{inventory} = 240 \times 0.12 = 28.8
\]

This means an average of about 29 inventory operations exist concurrently. If measured from acquiring a connection to returning it, this number can be used to estimate connection demand; if pool wait time is also included, it represents operations waiting for or using the pool within that scope.

### Parallel Fan-Out

Suppose each request concurrently calls three services: profile, pricing, and inventory. Each dependency receives approximately one operation per request, yet each dependency has its own response time and limits. At 100 requests/second:

| Dependency | Arrival rate | Average latency | Estimated average concurrency |
|---|---:|---:|---:|
| Profile | 100 op/s | 40 ms | 4 |
| Pricing | 100 op/s | 180 ms | 18 |
| Inventory | 100 op/s | 90 ms | 9 |

Pricing has the highest average concurrency because its operation duration is longest. For a request calling three dependencies in parallel, request completion time is largely governed by the slowest branch, even if the other branches have already returned.

If a request calls the same dependency multiple times, use the actual average call count rather than assuming it is always one. If only a fraction of requests call the dependency, use that probability in `E[k]`.

## 5. Retries and Hedging Increase Internal Arrival Rate

Retries do not create more user requests, yet they generate more operations toward dependencies. If each request makes one initial call and an average of `r` retries, operation count can increase roughly by a factor of `1 + r`.

For example, 200 requests/second call a dependency once; on average there are 0.3 retries per request:

\[
\lambda_{dep} \approx 200 \times (1 + 0.3) = 260\ operations/second
\]

In practice, retries typically surge right when a dependency is slow or failing. That is the moment the dependency is least capable of accepting extra load. Synchronized retries can trigger a retry storm and slow down system recovery.

When designing retries:

- Set a maximum retry count and an overall request deadline.
- Use exponential backoff with jitter to spread out retry attempts.
- Retry only transient errors and operations with safe retry semantics; use idempotency keys when needed.
- Set a retry budget or cap the retry ratio relative to original requests.
- Record original requests, attempts, and succeeded/failed operations separately.

Hedged requests (sending a duplicate to another replica when the first request is slow) also raise operation arrival rates. Use them only when the tail-latency reduction outweighs the extra load cost, and cancel redundant requests once one branch succeeds.

## 6. Modeling Pools and Resource Utilization

Suppose a dependency client has `m` connections or concurrently active slots. If the average slot hold time is `S` seconds, the pool's theoretical serving capacity is approximately:

\[
Capacity \approx \frac{m}{S}\ operations/second
\]

For example, a pool has 24 connections and each operation holds a connection for an average of 0.12 seconds:

\[
Capacity \approx \frac{24}{0.12} = 200\ operations/second
\]

If the dependency receives 240 operations/second over an extended period, the arrival rate exceeds the pool's theoretical capacity. Operations must wait for connections, time out, or get rejected. Increasing the connection count may help if the database still has capacity, but it can also overload the database further.

For a pool of `m` similar workers, average service time `S`, and arrival rate `λ`, approximate utilization is:

\[
\rho = \frac{\lambda \times S}{m}
\]

`ρ` is the estimated utilization. As `ρ` approaches 1, the system has little headroom left to absorb bursts or service-time variance; queueing delay usually grows rapidly. If `ρ` stays greater than or equal to 1 over time, queues cannot stabilize without admission control, load shedding, or increased serving capacity.

This is an approximate model for homogeneous pools, not an exact predictor for every system. Service times follow distributions, workers may differ, requests can fan out, and dependencies have their own limits. Use the formula to spot risks, then verify with load tests and real metrics.

## 7. Why Does Latency Spike Near Saturation?

Under low load, a worker or connection can usually take work immediately. At high utilization, a newly arriving request has a much higher probability of waiting. Small fluctuations in service time or arrival rate can lengthen queues considerably.

Symptoms that often appear together:

- Throughput grows slowly or plateaus even as offered arrival rate keeps rising.
- p95/p99 latency climbs much faster than the median.
- Queue depth and queue wait time increase.
- Connection pools accumulate waiters or semaphores frequently exhaust permits.
- Timeouts, cancellations, and retries rise alongside.
- CPU may be high, or it may stay low if workers are mostly waiting on dependencies.

Do not conclude a system still has capacity just because CPU has not reached 100%. An application can be constrained by database connections, external API rate limits, lock contention, network, or queue admission before CPU saturates.

## 8. Open Workload vs. Closed Workload in Load Testing

The load generation model strongly affects conclusions about arrival rate and concurrency.

### Closed Workload

A closed workload typically simulates a fixed number of clients. Each client sends the next request only after the previous one completes, possibly plus think time.

For example: 100 virtual users, each having only one pending request. When the server slows down, users finish more slowly, so arrival rate drops automatically. This model is useful when the real system has a bounded number of concurrent clients, yet it can hide a service's inability to keep up with a fixed external arrival rate.

With `N` active users, average response time `R`, and average think time `Z`, arrival rate is approximately:

\[
\lambda \approx \frac{N}{R + Z}
\]

When `R` rises, the arrival rate produced by a closed workload falls even though the user count stays unchanged. This is why a closed model is unsuitable for representing external traffic sources that continue sending requests on a fixed schedule.

### Open Workload

An open workload emits requests according to an arrival schedule independent of previous response times, such as 200 requests/second. When the server slows down, new requests continue arriving on schedule; queues and concurrency grow, exposing load-handling capacity and overload behavior.

| Model | What is held constant | Useful for measuring |
|---|---|---|
| Closed | Number of clients/virtual users | Experience of a bounded client group |
| Open | Arrival rate or request schedule | Ability to handle incoming traffic independent of response time |

If the goal is to determine RPS capacity or simulate API traffic, an open workload is usually more appropriate. Ensure the load generator is powerful enough not to become the bottleneck itself.

### Avoiding Coordinated Omission

In some load tests, the generator only sends a new request after the previous request finishes. When the server slows down, the generator pauses sending as well, so the latency histogram may omit requests that should have arrived while the system was busy. This phenomenon is commonly called *coordinated omission*.

To reduce bias:

- Choose an open arrival model when request rate must remain independent of response times.
- Record scheduled requests that were delayed because the generator or client could not keep up.
- Use measurement tools that support coordinated omission correction when appropriate.
- Track offered rate, admitted rate, completed throughput, and rejected rate separately.

## 9. Measuring Latency Properly

Do not record only a single average number. Response times usually have a skewed distribution: most requests are fast, while some are very slow. Track histograms and percentiles:

| Metric | How to read it |
|---|---|
| p50 | Half of requests are faster than or equal to this value |
| p90 | 90% of requests are faster than or equal to this value |
| p95 | 95% of requests are faster than or equal to this value |
| p99 | 99% of requests are faster than or equal to this value; sensitive to tail latency |
| max | Highest observed value; easily affected by outliers and sample size |

If p50 is 40 ms while p99 is 2 seconds, the average can obscure issues affecting the slow request group. For dependencies, record separate histograms by operation and success/failure status when needed.

Do not add individual dependency p99 values to infer overall request p99. The percentile of the total duration depends on the distributions and correlation across branches. Use distributed traces to see where a specific request waited and measure an overall histogram at the request boundary.

### Measuring Elapsed Time with `System.nanoTime`

In Java, use `System.nanoTime()` to measure elapsed time. Do not use `System.currentTimeMillis()` for duration because the wall clock can be adjusted:

```java
long started = System.nanoTime();
try {
    callDependency();
} finally {
    long elapsedNanos = System.nanoTime() - started;
    recordDependencyLatency(elapsedNanos);
}
```

Place start and end markers at the exact boundary to measure. To measure connection wait time, start before acquiring the connection and stop right after acquiring it; to measure the remote call, start after obtaining the connection and stop when the response completes.

## 10. Example of Concurrency and Dependency Timing Metrics in Java

`AtomicInteger` can count in-flight operations; `LongAdder` suits counters and total durations updated by multiple threads. The following code illustrates wrapping a dependency call:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

final class DependencyMetrics {
    private final AtomicInteger inFlight = new AtomicInteger();
    private final LongAdder finished = new LongAdder();
    private final LongAdder succeeded = new LongAdder();
    private final LongAdder failures = new LongAdder();
    private final LongAdder totalLatencyNanos = new LongAdder();

    <T> T measure(Callable<T> operation) throws Exception {
        inFlight.incrementAndGet();
        long started = System.nanoTime();
        try {
            T result = operation.call();
            succeeded.increment();
            return result;
        } catch (Exception e) {
            failures.increment();
            throw e;
        } finally {
            totalLatencyNanos.add(System.nanoTime() - started);
            finished.increment();
            inFlight.decrementAndGet();
        }
    }

    int inFlight() {
        return inFlight.get();
    }

    long finished() {
        return finished.sum();
    }

    long succeeded() {
        return succeeded.sum();
    }

    long failures() {
        return failures.sum();
    }

    double averageLatencyMillis() {
        long count = finished.sum();
        return count == 0 ? 0.0
                : totalLatencyNanos.sum() / 1_000_000.0 / count;
    }
}
```

This snippet illustrates counters and average latency, though it does not replace a production metrics library:

- `inFlight` is an instantaneous snapshot and may change immediately after being read.
- `LongAdder.sum()` under concurrent updates does not guarantee an atomic snapshot across all ongoing updates; it fits aggregate metrics rather than business synchronization.
- Averages do not reveal p95/p99; a histogram/timer with appropriate buckets or percentiles is needed.
- If an `Error` escapes `Callable`, `finally` still runs, yet the `failures` counter in this example counts only `Exception`; adjust classification according to application metrics policy.
- Do not tag metrics with request IDs, user IDs, or unbounded-cardinality URLs. Use tags with finite value sets such as dependency name, operation, and outcome.

In production applications, use Micrometer or OpenTelemetry Metrics/Tracing per your chosen observability stack. Metrics show overall trends; traces show which span a specific request spent time in.

## 11. Applying to Virtual Threads in Java 21

Virtual threads allow handling many blocking tasks with lower thread overhead than platform threads, yet they do not reduce dependency response times and do not increase database or external API capacity.

For instance, 5,000 virtual threads can wait on a database simultaneously. That does not mean the database can process 5,000 queries concurrently. If the connection pool has only 30 connections, the remaining tasks wait on the pool, hold request context, and increase latency.

Therefore, measure and bound separately:

- In-flight requests at ingress/service.
- Operations holding a connection.
- Operations waiting on the connection pool.
- Concurrent calls to each dependency.
- Waiting virtual threads and their wait durations.

Do not use carrier thread count as a proxy for waiting requests. Carriers are the platform threads executing virtual threads; a parked virtual thread is still an in-flight unit of work at the application layer even though it holds no carrier.

If using `Executors.newVirtualThreadPerTaskExecutor()`, add admission control or semaphores for bounded dependencies. Set timeouts and deadlines so tasks do not wait indefinitely, and propagate cancellation down to I/O operations when APIs support it.

## 12. Workflow for Pinpointing Bottlenecks from Metrics

When latency rises, check in order to locate where requests are slowing down:

1. **Offered/admitted/rejected rate:** does traffic exceed admission capacity? Are rejections increasing?
2. **Throughput:** does completion rate scale with offered load or has it plateaued?
3. **In-flight and queue depth:** are requests piling up at ingress, worker queues, or dependency pools?
4. **Queue wait:** is wait time before processing rising?
5. **Dependency latency:** which dependency shows rising p95/p99? Is pool wait or remote call duration increasing?
6. **Utilization and resources:** what are CPU, heap, GC, connections, file descriptors, network, and external service limits at?
7. **Retries/timeouts:** are increased attempts making the internal arrival rate higher than original requests?
8. **Traces:** inspect several slow requests to confirm which span consumes the largest share of time.

Adjust one limit at a time and re-measure with the same workload. Increasing queue capacity may lower short-term rejections but increase queue wait and memory usage; enlarging a connection pool may boost throughput if the database has spare capacity, yet overload it if it does not.

## 13. Designing Load Tests to Validate the Model

A useful measurement workflow includes:

- **Warm-up:** let the JVM and application stabilize before taking numbers; avoid comparing a cold-start run with a warmed-up run.
- **Baseline:** measure at low load to understand baseline latency and resource costs.
- **Load steps:** raise offered arrival rate in steps, holding each step long enough to observe queues and throughput.
- **Saturation test:** find the point where throughput stops rising proportionally while tail latency and rejections climb steeply.
- **Burst test:** simulate short-lived traffic spikes to evaluate burst absorption.
- **Soak test:** sustain steady load longer to uncover creeping queue growth, leaks, unreturned connections, or memory retention.
- **Recovery test:** lower load and observe whether queues drain, latency recovers, and retries stop exerting pressure.

Record offered rate, admitted rate, throughput, in-flight count, queue wait, dependency latency, timeouts, rejections, CPU, heap, and connection pools together. The load generator must have sufficient CPU/network so it does not skew results.

JMH suits microbenchmarking a small code snippet or JVM operation. It does not replace open/closed workload load tests for measuring service arrival rates, queueing, and dependency latency.

## 14. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using offered RPS instead of admitted rate in Little's Law | Incorrect concurrency estimate when rejections occur | Measure arrival rate at the exact processing boundary |
| Using total request latency to calculate concurrency of one dependency | Overestimates or mismatches scope | Measure arrival rate and residence time separately for the dependency |
| Measuring only average latency | Hides tail latency | Track histograms and p50/p95/p99 |
| Summing p99 of individual dependencies | Does not accurately reflect total percentile | Measure overall request latency and use traces to break down branches |
| Enlarging queues when throughput is saturated | Only increases wait time and retained memory | Limit admission, fix bottleneck, or shed load |
| Looking only at CPU to assess capacity | Misses pool, network, and dependency bottlenecks | Monitor queues, connections, semaphores, and remote latency |
| Unbounded retries | Amplifies arrival rate while dependency is failing | Retry budgets, backoff, jitter, and deadlines |
| Assuming virtual threads solve overload automatically | Many tasks still hold memory and wait on finite resources | Bound in-flight work and each dependency |
| Using closed load tests to determine RPS capacity | Arrival rate drops when server slows down | Use open workloads and watch for coordinated omission |

## 15. Checklist for Modeling Arrival Rate and Dependency Wait

- [ ] Clearly define boundaries for requests and each dependency operation.
- [ ] Measure offered rate, admitted rate, completed throughput, and rejected rate separately.
- [ ] Apply Little's Law using arrival rate and average duration of the same boundary.
- [ ] Confirm the system is sufficiently stable before interpreting average concurrency.
- [ ] Calculate each dependency's arrival rate from average call count, fan-out, and retries.
- [ ] Measure queue wait, connection acquisition wait, and remote call duration separately.
- [ ] Track in-flight counts and queue depth alongside p50/p95/p99 latency.
- [ ] Estimate pool capacity from slot count and hold time, then validate with load tests.
- [ ] Use open workloads when determining capacity for independent arrival rates.
- [ ] Limit retries, timeouts, request deadlines, and dependency concurrency.
- [ ] With virtual threads, do not confuse virtual thread count with carrier count or dependency capacity.
- [ ] Test step-load, bursts, soak, and recovery using repeatable workloads.

## References

- [ThreadPoolExecutor — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): pool size, queues, and rejection behavior when load exceeds capacity.
- [Semaphore — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html): bounding concurrent operations using permits.
- [LongAdder — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): low-contention counter for statistics updated by many threads.
- [System.nanoTime — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime()): measuring elapsed time in the JVM.
- [Virtual Threads — Java SE 21 Guide](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): virtual thread model, scheduler, and resource limits to manage.
- [OpenTelemetry Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/): measuring counters, histograms, and aggregated signals.
- [OpenTelemetry Traces](https://opentelemetry.io/docs/concepts/signals/traces/): analyzing per-span duration and relationships among dependency calls.
- [JMH — Java Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/): microbenchmarking JVM code snippets; does not replace system load testing.
