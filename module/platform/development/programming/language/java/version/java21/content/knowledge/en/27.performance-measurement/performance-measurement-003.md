# Measuring Throughput Together with Percentile Latency and Error Rate

A meaningful performance measurement needs to answer three questions simultaneously: how much work does the system complete per unit of time, how long do users have to wait, and how many requests fail. High throughput accompanied by sharply rising p99 latency can indicate the system is approaching its limit; low latency with rising error rate is not a good result either.

In Java 21 applications, these metrics must be measured at the right business boundaries and cross-checked against real load, the JVM, GC, CPU, connection pools, and dependent services. JMH is suitable for measuring a small code snippet inside the JVM; only an end-to-end load test shows how many requests the complete system processes along with its latency and error rate.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish offered load, throughput, and goodput.
- Read p50, p95, and p99, and understand why average latency can obscure tail latency.
- Define error rate with a clear denominator and failure scope.
- Choose an open workload or closed workload appropriate for the measurement goal.
- Avoid coordinated omission and mistakes when aggregating percentiles across multiple instances.
- Measure latency with timers/histograms and design metrics with reasonable cardinality.
- Design a load test with warm-up, steady-state, ramp-up, and representative data.
- Combine JMH, Micrometer/Prometheus, and JFR to analyze Java 21 performance.

## 1. Three Metric Groups That Must Be Read Together

### 1.1. Throughput

Throughput is the number of operations completed per unit of time. For HTTP services, it is usually expressed as requests per second (RPS); for message-processing systems, messages per second; for batch jobs, records per second.

Over a measurement window of T seconds:

\[
\text{Throughput} = \frac{\text{Completed operations in window}}{T}
\]

For example, 120,000 requests completed in 60 seconds corresponds to 2,000 requests/second. State clearly whether all completed requests or only successful requests are counted.

### 1.2. Percentile Latency

Latency is the time from a chosen start point to a chosen end point of an operation. Percentiles describe the distribution of that duration:

- **p50:** 50% of operations have latency less than or equal to this value; close to the median.
- **p95:** 95% of operations complete at or below this value.
- **p99:** 99% of operations complete at or below this value; reflects the slower tail.
- **p99.9:** useful for systems with strict tail latency requirements, though it requires a sufficiently large sample size.

For example: p50 = 35 ms, p95 = 180 ms, p99 = 750 ms. Most requests respond quickly, yet a small group has to wait much longer. Looking only at average or p50 will not make this issue clear.

Percentiles always depend on the measurement boundary. You can measure from when the client sends the request until receiving the response, from when the server receives the request until returning the response, or the duration of a method. Do not compare two percentiles if they measure two different intervals.

### 1.3. Error Rate

Error rate is the proportion of failed operations out of a defined set of operations:

\[
\text{Error rate} = \frac{\text{Operations counted as errors}}{\text{Total operations in measurement scope}} \times 100\%
\]

Clearly define what counts as an error. For an HTTP API, this may include timeouts, connection errors, requests rejected due to overload, and server error responses; some systems also count business errors even when the HTTP status is 2xx. Do not assume every 4xx is a server error: invalid-input requests can be expected business outcomes.

For example, out of 100,000 sent requests, 1,200 timed out or failed under the SLI contract: error rate = 1.2%. If you only count 5xx responses and ignore client-side timeouts, the rate can appear artificially low.

## 2. Distinguishing Offered Load, Throughput, and Goodput

These three quantities are related but not synonymous:

| Quantity | Meaning | Example |
|---|---|---|
| Offered load / arrival rate | Operations clients attempt to send into the system per second | Generator emits 3,000 requests/s |
| Throughput | Operations the system completes per second | Server completes 2,700 requests/s |
| Successful throughput | Operations ending successfully per second | 2,650 successful responses/s |
| Goodput | Useful work completed according to business definition | 2,500 valid orders processed/s |

When the system is not yet saturated, throughput typically rises with offered load. Once CPU, database, pool, or queue limits are reached, throughput may plateau while latency and error rate climb. Continuing to increase offered load can lengthen queues without producing additional useful work.

```mermaid
flowchart LR
    A[Offered load increases] --> B{Capacity remaining?}
    B -- Yes --> C[Throughput rises roughly proportionally]
    B -- No --> D[Queues and latency increase]
    D --> E[Timeouts / rejections / errors increase]
    E --> F[Goodput may drop]
```

The goal is not to push RPS as high as possible at any cost. Find the load region where throughput/goodput meets demand, latency percentiles remain within SLO, and error rate stays within acceptable thresholds.

## 3. Why Use Percentiles Instead of Only the Average?

Suppose 99 requests take 20 ms and one request takes 2,000 ms. The average is 39.8 ms, while p100 is 2,000 ms. The p99 value for this small set depends on the tool's quantile calculation rule; with only 100 observations, p99 is heavily influenced by the last one or two observations and is not yet a stable tail-latency estimate. If a small group of very slow requests appears more frequently under higher load, the average can hide that user group's experience.

Percentiles reveal the tail of the distribution. However, p99 does not mean "every request finishes within p99"; roughly 1% of observations lie above the p99 threshold depending on the quantile definition and interpolation rule of the tool.

At a minimum, track:

- p50 for the typical experience.
- p95 to see the tail affecting a larger group of users.
- p99 or p99.9 if SLOs and sample counts support them.
- Maximum as a supplementary signal, not relying on a single max value for a stable conclusion.
- Count and throughput to know how many observations the percentiles were computed over.

Percentiles in a window with few requests carry high uncertainty. With 100 observations, p99 is nearly dictated by one or two tail points depending on the quantile rule; a few outliers can shift the number dramatically. When evaluating tail latency, collect enough samples and run multiple times under equivalent conditions.

## 4. Define Latency Boundaries Before Measuring

Latency must start and end at two defined points. An end-to-end request may include:

1. Client preparing and sending the request.
2. Network and load balancer forwarding the request.
3. Server parsing, authenticating, and running middleware.
4. Application executing business logic and calling databases/other services.
5. Server serializing the response and sending it back.
6. Client receiving the full response according to the measurement criteria.

Client-side latency usually reflects user experience better because it includes the network and intermediate hops. Server-side latency is useful to isolate processing time inside the service. Measuring method-level latency helps locate bottlenecks in code. Name metrics according to clear boundaries, such as `http.server.request.duration` and `order.persistence.duration`.

Do not mix latency of successful requests with timeout durations without stating a clear policy. A request timing out after 2 seconds may have no server response to measure; yet from the client's perspective, it is still a failure that consumed 2 seconds. Track success latency, error latency, and timeouts separately so failed experiences are not obscured.

## 5. Measuring Time Correctly in Java

When measuring elapsed intervals in Java code, use `System.nanoTime()` because it is a monotonic time source suited for elapsed time. Do not use `System.currentTimeMillis()` to measure duration since the system wall clock can be adjusted.

```java
long started = System.nanoTime();
try {
    processOrder(orderId);
} finally {
    long elapsedNanos = System.nanoTime() - started;
    long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
    logger.debug("processOrder took {} ms", elapsedMillis);
}
```

Manual timing works for simple diagnostics, but you should not simply log every request to build a latency distribution under high load. Logging every operation can alter the very workload being measured, causing I/O and lock contention. Use metrics histograms or tracing sampling to collect aggregated data.

The resolution of `nanoTime()` does not mean the measurement has nanosecond accuracy. Results are still affected by the scheduler, JIT, GC, operating system, clock implementation, and measurement overhead itself.

## 6. Instrumenting Latency with Micrometer Timer

Micrometer `Timer` records the count and duration of operations. Percentiles and histograms can be configured depending on the backend:

```java
Timer successTimer = Timer.builder("order.process")
    .tag("outcome", "success")
    .publishPercentileHistogram()
    .register(registry);

Timer errorTimer = Timer.builder("order.process")
    .tag("outcome", "error")
    .publishPercentileHistogram()
    .register(registry);

void processMeasured(Order order) {
    Timer.Sample sample = Timer.start(registry);
    try {
        processOrder(order);
        sample.stop(successTimer);
    } catch (RuntimeException failure) {
        sample.stop(errorTimer);
        throw failure;
    }
}
```

This example separates timers by outcome so counts and latency of successful/failed requests can be viewed independently. In real applications, handle all relevant exception types according to the business contract and avoid lumping every exception into the same group if doing so loses necessary information.

Micrometer can publish percentiles computed in-process or histogram buckets for backend aggregation. Percentiles computed individually per instance cannot be summed or averaged to produce a cluster-wide percentile. When aggregated quantiles across multiple instances are needed, export histogram buckets and compute quantiles from the summed buckets.

### 6.1. Counting Errors and Calculating Error Rate

You can use a separate counter for errors, or classify a `Timer` with an `outcome` tag. If using separate metrics, the denominator must count the exact same set of requests over the same time window:

```java
Counter failedOperations = Counter.builder("order.process.failures")
    .register(registry);

failedOperations.increment(); // Call on the branch classified as an error.
```

Increment the counter when an operation is classified as an error. When calculating error rate, divide the rate of increase of the error counter by the rate of increase of total operations. Do not divide errors in the last 5 minutes by cumulative total requests since process startup.

### 6.2. Metric Cardinality

Use only tags with a finite, controlled set of values, for example:

- `outcome=success|error|timeout`
- `method=GET|POST|PUT|DELETE`
- `route=/orders/{id}` rather than URLs containing real IDs
- `status=2xx|4xx|5xx` if that grouping suffices for the goal

Do not put `userId`, `requestId`, email, session ID, or dynamic URLs into labels/tags. Each new value can create a new time series, increasing memory usage and load on the metrics backend. Request IDs belong in logs or traces, not metric labels.

## 7. Histograms and Aggregating Percentiles Across Multiple Instances

Histograms divide latency into buckets. With classic Prometheus histograms, each bucket stores the number of observations less than or equal to the `le` boundary; buckets are cumulative. Bucket counts from multiple instances can be summed and then used to compute service-level quantiles.

Example PromQL for p95 by route:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
```

The metric name in the example is illustrative; actual names depend on instrumentation and exporter. With native histograms or other backends, query syntax may differ.

Do not do the following:

```text
(p95_instance_A + p95_instance_B + p95_instance_C) / 3
```

Averaging individual p95 values is not the cluster-wide p95. Similarly, do not average pod p99 values to report service p99. Aggregate histogram buckets or raw observations as supported by your backend.

### 7.1. Differences Between Percentile Summaries and Histograms

| Data type | Aggregatable across instances? | Notes |
|---|---|---|
| Pre-computed percentiles per instance | Not by simple addition/averaging | Each instance has different distributions and sample counts |
| Histogram bucket counts | Yes | Sum corresponding buckets before calculating quantiles |
| Raw observations | Yes, if the backend can store and process all data | Higher storage and bandwidth cost |
| Average/total count/total time | Aggregatable | Insufficient to reconstruct p95/p99 |

Histogram bucket boundaries should reflect SLO thresholds and the system's latency characteristics. If buckets are all too wide in the region of interest, estimated percentiles will be inaccurate. If there are too many buckets, cardinality and storage costs increase.

## 8. Defining Error Rate According to Business Semantics

Before building dashboards or SLIs, determine:

- **Unit of measurement:** HTTP request, RPC, message, transaction, or business operation.
- **Denominator:** requests sent, requests received by the server, or completed operations.
- **Exclusion rules from denominator:** health checks, synthetic checks, client-canceled requests, or requests rejected before entering the service?
- **Error criteria:** timeouts, network errors, server errors, validation errors, business rejections, or incorrect results?
- **Retries:** count per attempt or per logical request? Track both if retries affect load.

If measured from the client, the denominator may include every scheduled or sent operation, including operations that time out before the server records them. If measured on the server, the denominator typically includes only requests reaching the instrumentation point. Document this perspective so two dashboards do not report unexplained differing error rates.

Example for an order-creation API:

| Outcome | Possible classification | Reason |
|---|---|---|
| Order created successfully | Success | Business operation completed |
| Invalid input returning 400 | Client/business error | May be a valid validation outcome; depends on SLI |
| Insufficient inventory returning 409 | Business rejection | Not necessarily a system failure |
| Server returning 500 | Error | Operation failed to complete as promised |
| Client timeout | Error from client perspective | User did not receive a result in time |
| Connection reset | Error | Transaction did not complete |
| Rate-limited request | Rejected | Track separately; may count as error depending on SLO |

If the server finishes processing but the client times out before receiving the response, client and server may classify the outcome differently. For user-experience SLOs, measure from the client or gateway and count timeouts as failures.

### 8.1. Retries Can Mask Error Rates

Suppose there are 1,000 logical requests, each averaging 1.2 attempts due to retries. If 100 initial attempts fail but retries succeed, attempt-level error rate can be high while logical-operation success rate stays good. Conversely, retries can increase load on dependencies and push the system into saturation.

Track separately:

- Logical request success/error rate.
- Attempt count and retry rate.
- Timeout/rejection rate.
- Successful throughput/goodput.

Do not report only attempt success rate if users care about the final outcome of a business operation.

## 9. Choosing a Load Model: Open Workload and Closed Workload

### 9.1. Closed Workload

In a closed model, a fixed number of clients send a request and wait for the response before sending the next request. When the server slows down, clients automatically send fewer requests.

This model is useful for simulating a pool of users who wait for responses, but it can mask latency when the system begins to overload.

### 9.2. Open Workload

In an open model, the generator creates requests according to a defined arrival rate, without waiting for previous requests to finish before issuing the next one. This model is suitable when simulating incoming request volume independent of server processing speed.

When the server slows down, the number of waiting requests rises. This reveals queueing and saturation more clearly, but the load generator must have sufficient capacity and must record missed or delayed requests.

| Characteristic | Closed workload | Open workload |
|---|---|---|
| Next request trigger | After the previous request finishes | According to arrival schedule |
| When server slows down | Offered load drops automatically | Offered load stays on schedule if generator has capacity |
| Useful for | User models with think time | APIs receiving traffic by arrival rate |
| Measurement risk | Can underestimate tail latency as load drops | Generator can overload or create huge queues |

Choose the model based on production traffic. Both may be needed to answer different questions.

## 10. Coordinated Omission

Coordinated omission occurs when a load generator only measures the duration of requests actually sent and omits the time during which requests should have been sent but were delayed because the generator was waiting on an earlier response.

For example: the generator intends to send 100 requests/s using a synchronous client. When the server takes 2 seconds to respond, the client sends no new requests during those 2 seconds. A report containing only the sent requests can miss that waiting period and fail to reflect the experience under the intended arrival rate.

To reduce bias:

- Use a load generator supporting an open model or arrival-rate schedule when that is the goal.
- Choose tools with documented handling of coordinated omission.
- Record scheduled time and actual send time when evaluating delays relative to the schedule.
- Monitor generator CPU, network, connection limits, and dropped iterations to see if the generator itself is bottlenecked.
- Do not raise concurrency indefinitely to compensate for an underpowered generator; investigate the cause first.

Coordinated omission does not mean every closed workload is wrong. It means results must be interpreted according to the load model used. If the goal is to predict behavior when incoming traffic is independent of latency, use an open workload and state the arrival rate clearly.

## 11. Little's Law and the Relationship Between Concurrency, Throughput, and Latency

In a stable system, Little's Law states:

\[
L = \lambda W
\]

Where:

- L: average number of operations inside the system (in-flight/concurrency).
- lambda: average throughput, operations/second.
- W: average latency, seconds.

For example, a service completes an average of 500 requests/s with an average request duration of 0.2 seconds. The average number of requests in the system is approximately 100.

Do not substitute p95 or p99 for W in this formula; the law uses averages in a stable system. If the system is unstable, queues are growing continuously, or the workload is throttled by the generator, apply it with caution.

Little's Law helps sanity-check concurrency and throughput, but does not by itself reveal maximum capacity. Load tests are needed to locate the point where throughput plateaus and latency/errors climb rapidly.

## 12. Designing a Reliable Load Test

A test run should have distinct phases:

1. **Environment check:** lock down JDK 21 vendor/build, heap, container CPU/memory limits, GC settings, dependencies, and data.
2. **Warm-up:** send enough load for the JVM to load classes, JIT-compile, and stabilize caches; exclude this phase from steady-state results.
3. **Ramp-up:** gradually increase arrival rate or concurrency to avoid an unrepresentative spike.
4. **Steady-state:** hold the target load long enough to collect counts, throughput, histograms, and error rates.
5. **Stress/capacity:** increase load in a controlled manner to find the saturation point and behavior beyond capacity.
6. **Soak:** sustain load over a long period to uncover memory retention, queue growth, connection leaks, or degradation.
7. **Cool-down:** reduce load and check whether the system recovers and drains its backlog.

Keep data, endpoint mix, payload sizes, auth, TLS, cache state, and dependency configuration identical when comparing two builds. If any variable changes, record it to avoid misattributing the cause to code.

### 12.1. Do Not Let the Load Generator Become the Bottleneck

Verify the load generator has enough CPU, memory, sockets/ephemeral ports, file descriptors, and network bandwidth. If the generator hits CPU throttling or fails to maintain the target arrival rate, the server may appear faster than it actually is.

Record:

- Target arrival rate and actual arrival rate.
- Iterations/requests scheduled, sent, completed, and dropped.
- Generator CPU and memory.
- Connection reuse and socket limits.
- Client-side latency, not just server-side timers.

## 13. JMH and End-to-End Load Tests Answer Different Questions

JMH is a harness for JVM microbenchmarks. It handles many issues such as warm-up, measurement iterations, forks, and dead-code elimination. Use JMH to measure a method or data structure under controlled conditions.

Minimal benchmark example:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class PricingBenchmark {
    @Param({"120", "240", "360"})
    public int quantity;

    @Param({"15", "20"})
    public int discount;

    @Benchmark
    public long calculatePrice() {
        return Pricing.calculate(quantity, discount);
    }
}
```

Real benchmarks need proper configuration for warm-up, measurement, forks, inputs, and result consumption. Do not use a hand-written `System.nanoTime()` loop to replace JMH when reliable microbenchmarking is required.

JMH does not measure end-to-end HTTP throughput, network latency, database pools, load balancers, or multi-service behavior. Use an appropriate load testing tool to measure the complete system. Then use JMH to inspect a method identified as hot by profiling.

| Question | Appropriate tool |
|---|---|
| How many operations/s does a method handle inside the JVM? | JMH |
| How many requests/s does the API complete at what p95/p99? | End-to-end load test and metrics |
| Which methods is the CPU running? | JFR/Profiler |
| Where are objects being allocated? | JFR allocation events and profiler |
| Where do databases/pools increase latency? | Tracing, pool metrics, and database telemetry |

## 14. Java 21 Virtual Threads and Interpreting Load Results

Virtual threads help organize many blocking tasks with lower thread cost across many I/O-bound workloads. However, using virtual threads does not automatically increase the capacity of databases, remote APIs, CPU, or connection pools.

When comparing platform threads and virtual threads:

- Use the same workload, data, arrival rate, and timeouts.
- Keep connection pool limits and downstream resource caps unchanged.
- Track virtual thread count, carrier/platform threads, queues, and actual concurrency.
- Measure throughput, p50/p95/p99, and error rate simultaneously.
- Track CPU, allocation, GC, pinning, and pool wait time.
- Do not create a small pool of virtual threads just to reuse them; use the virtual-thread-per-task model and limit scarce resources at the proper layer.

If throughput does not rise while tasks waiting for connections increase, the bottleneck may lie in the pool/database. If CPU is high and p99 rises, profile code and GC. If latency is high while CPU is low, investigate I/O, locks, queues, and downstream dependencies.

## 15. Dashboards and PromQL Examples

A performance dashboard should place these metrics on the same timeline:

- Offered request rate.
- Completed request throughput.
- Successful throughput/goodput.
- p50, p95, and p99 latency.
- Error rate, timeout rate, rejection rate, and retry rate.
- In-flight requests and queue depth.
- CPU, memory, GC, thread, and pool utilization.

PromQL examples using classic histograms and illustrative metric names:

Throughput by route:

```promql
sum by (route) (
  rate(http_server_request_duration_seconds_count[1m])
)
```

p99 by route:

```promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
```

Error rate if the metric has label `outcome="error"`:

```promql
sum(rate(http_server_request_duration_seconds_count{outcome="error"}[5m]))
/
sum(rate(http_server_request_duration_seconds_count[5m]))
```

Metric names and labels must match the actual exporter. If metrics only include status codes, define the status groups counted as errors according to the application's SLI. Avoid dividing by zero on dashboards or during zero-traffic periods; display "no data" rather than interpreting it as a 0 error rate.

## 16. How to Read a Load Test Result

Suppose a 10-minute test produces:

| Metric | Result |
|---|---:|
| Offered load | 2,500 requests/s |
| Completed throughput | 2,350 requests/s |
| Successful throughput | 2,310 requests/s |
| p50 | 42 ms |
| p95 | 210 ms |
| p99 | 920 ms |
| Error rate | 1.7% |
| Timeout rate | 0.9% |

These numbers are illustrative examples only. Investigation questions you can derive include:

- Throughput lower than offered load: are there queues, dropped requests, or incomplete requests?
- p99 much higher than p50: which request group causes the tail latency? Are there slow dependencies, locks, or GC events coinciding at those timestamps?
- 1.7% error rate: is the failure portion timeouts, server errors, rejections, or business rejections?
- Successful throughput lower than completed throughput: how many operations finished yet failed?
- 0.9% timeout rate: did timeouts occur at the client, gateway, server, or downstream?

Causes cannot be concluded from the summary table alone. Break down by route, dependency, instance, status class, and traces; also check whether the load generator achieved the target arrival rate.

## 17. Common Mistakes

| Mistake | Why it misleads | Better practice |
|---|---|---|
| Reporting only average latency | Hides tail latency | Report p50/p95/p99 along with count |
| Averaging per-pod p95 values | Percentiles cannot be summed or averaged | Aggregate histogram buckets then compute quantiles |
| Counting only HTTP 5xx | Misses timeouts, network failures, or rejections | Define errors per SLI and measure from client when needed |
| Ignoring retries | Masks failed attempts and generated load | Track logical operations and attempts separately |
| Using closed-loop for every goal | Offered load drops when server slows down | Choose open/closed model based on real traffic |
| Ignoring coordinated omission | Underestimates latency under high load | Use arrival schedules and load generators with support |
| Measuring during warm-up | JIT/class loading makes results unstable | Separate warm-up from the measurement window |
| Underpowered load generator | Server never receives target load | Measure actual arrival rate and generator resources |
| Using JMH to conclude API capacity | Microbenchmarks exclude network/dependencies | Use end-to-end load tests |
| Attaching request ID as a metric label | Unbounded cardinality growth | Use logs/traces for IDs, bounded tags for metrics |

## 18. Checklist for Measuring Throughput, Latency, and Error Rate

- Define the operation and end-to-end measurement boundaries.
- Define offered load, completed throughput, and successful throughput.
- Define numerator/denominator for error rate; include timeouts according to the measurement perspective.
- Collect p50/p95/p99 and sample counts within the same measurement window.
- Use histograms if percentiles must be aggregated across multiple instances.
- Do not average percentiles computed separately on individual instances.
- Choose an appropriate open or closed workload and document the model.
- Control coordinated omission and track dropped/scheduled requests.
- Separate warm-up, ramp-up, steady-state, stress, and soak phases.
- Verify the load generator is not the bottleneck.
- Use JMH for microbenchmarks, load tests for complete systems.
- Measure on exact JDK 21, JVM configuration, containers, data, and production-like dependencies.
- With virtual threads, monitor pools and downstream capacity rather than just raising concurrency.
- Correlate metrics with JFR, GC logs, tracing, and logs to identify root causes.

## 19. Design Principles

- Evaluate performance using throughput, percentile latency, and error rate together.
- Always distinguish offered load from throughput and goodput.
- Measure latency along declared boundaries and use `System.nanoTime()` for elapsed time in Java code.
- Track tail latency using histograms and sufficient sample sizes.
- Aggregate histogram buckets before computing cluster-wide percentiles.
- Define errors according to user experience and business commitments, not solely HTTP status.
- Choose the appropriate workload model; understand the impact of coordinated omission.
- Use JMH and end-to-end load tests for two distinct measurement goals.
- Do not treat virtual threads as a way to infinitely scale dependency capacity.
- Cross-check metrics with JFR, GC, CPU, queues, and dependency telemetry before optimizing.

Throughput tells you how much work the system completes, percentile latency tells you how long users wait, and error rate tells you how many operations fail to meet the expected outcome. Measuring these three metric groups together within a controlled load model and aggregating histograms properly produces results that reliably reflect real capacity and user experience.

## References

- [OpenJDK JMH](https://github.com/openjdk/jmh): current harness for JVM microbenchmarks, including warm-up, measurement, and forks.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring duration, counts, percentiles, and histograms.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): aggregating histograms and calculating quantiles; limitations of summary percentiles.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()` and `histogram_quantile()`.
- [OpenTelemetry — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): histograms, aggregation, and metric temporality.
- [Gil Tene — How NOT to Measure Latency](https://www.youtube.com/watch?v=lJ8ydIuPFeU): coordinated omission and pitfalls in latency measurement.
- [Java SE 21 API — `System.nanoTime()`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime()): measuring elapsed time with a monotonic clock.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual thread model in Java 21 and its impact on organizing blocking tasks.
