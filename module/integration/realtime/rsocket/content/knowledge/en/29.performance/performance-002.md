# Measuring Throughput and Latency Percentiles Instead of Only Average Time

## Context: A Single Average Can Hide Very Slow Experiences

An RSocket system can process thousands of requests per second while still forcing a subset of clients to wait a very long time. Most requests may finish in 20 ms, while some requests wait several seconds for a connection pool, event loop, database, or upstream service. The mean can still look good because fast requests pull the value down, even though users still experience slow tail outliers.

To evaluate performance, you need to measure at least two groups of metrics:

- **Throughput:** how much work the system completes per unit of time.
- **Latency percentiles:** within what time a given percentage of requests or payloads complete.

For RSocket, you must distinguish requests/interactions from payloads. A single request-stream may be just one interaction yet emit thousands of payloads; a request-channel may send and receive many payloads in both directions. Therefore, requests per second cannot substitute for payloads per second or bytes per second.

This lesson explains how to define measurement units, calculate throughput and goodput, read p50/p95/p99, design benchmarks that avoid bias, collect histograms using Micrometer/Prometheus, and analyze results under realistic load conditions.

## 1. Define Exactly What Needs to Be Measured

Before running a benchmark, describe a complete operation. For example, on a route fetching device status:

1. Client sends a request-response.
2. Server decodes payload and validates route.
3. Handler calls service and database.
4. Server encodes response.
5. Client receives and decodes response.

End-to-end latency should span the duration the caller actually waits, from sending the request until the response is ready to the application if that is the experience under evaluation. Measuring only inside the service method ignores transport, queues, codecs, and client-side processing.

With request-stream, an operation does not have a single completion timestamp. Measure separately:

- Time from sending the request to the first payload (time to first item).
- Interval between payloads (inter-arrival time).
- Stream lifetime until complete/error/cancel.
- Number of payloads and bytes emitted per second.
- Latency of each event if the source carries a trustworthy timestamp.

With request-channel, measure time from sending an input payload to its corresponding acknowledgement, throughput of inbound and outbound payloads, and total channel duration if the business domain has a concept of completion.

### Choosing Measurement Units by Interaction

| Interaction | Throughput units to track | Latencies to measure |
|---|---|---|
| Request-response | Completed requests/second | End-to-end latency per request |
| Fire-and-forget | Messages sent/second and messages processed/second if a business ACK exists | Send duration; processing duration can only be measured with separate confirmation |
| Request-stream | Streams opened/second, payloads/second, bytes/second | Time to first item, inter-arrival, stream duration |
| Request-channel | Channels opened/second, inbound payloads/second, outbound payloads/second | Input-to-ack latency, channel duration |
| Connections | Connections opened/second, active connections | Connect/SETUP latency, reconnect latency |

Do not lump all units into a single metric named request throughput. Name them clearly to avoid mistakenly comparing a request-response against a stream with 10,000 payloads.

## 2. Calculating Throughput and Goodput

Throughput is the number of completed operations within the measurement interval:

\[
\text{throughput} =
\frac{\text{completed operations}}{\text{measurement duration}}
\]

For example, in 60 seconds, 120,000 request-response operations complete:

\[
\frac{120\,000}{60}=2\,000\ \text{requests/second}
\]

However, a system can complete many requests while returning errors for a large fraction of them. Therefore you must measure **goodput**: the number of successful, business-valid operations per second.

\[
\text{goodput} =
\frac{\text{successful operations}}{\text{measurement duration}}
\]

Example:

| Result in 60 seconds | Count |
|---|---:|
| Requests sent | 126,000 |
| Requests ended within window (success/error/timeout/cancel) | 120,000 |
| Succeeded | 114,000 |
| Errored | 4,000 |
| Timed out or cancelled | 2,000 |
| Completed throughput | 2,000 requests/s |
| Goodput | 1,900 requests/s |
| Error rate over sent requests | 3.17% |
| Failure rate including error, timeout, and cancel | 4.76% |

Completed throughput and goodput answer two different questions. When comparing two versions, do not conclude the higher-throughput version is better if it also returns more errors.

### For Streams, Count Both Interactions and Payloads

A request-stream opens one interaction and then emits many payloads. With 100 streams per second, each emitting an average of 500 payloads, payload throughput is 50,000 payloads/second. These two numbers describe very different loads.

Record separately:

- Interactions started/s and completed/s.
- Payloads emitted/s and payloads received/s.
- Bytes emitted/s and bytes received/s.
- Stream duration and average payloads per stream.
- Number of streams cancelled or ended with error.

With fire-and-forget, `Mono<Void>` completing on the client only indicates that the client-side send call completed per the API. It does not prove the server handler finished the business work. If business goodput is required, you need an ACK, event log, or server-side completion metric.

## 3. Understanding p50, p95, and p99

Percentile pX is the value below or equal to which X percent of samples fall. For example:

- **p50:** half of requests finish in this time or faster; this is the median.
- **p95:** 95% of requests finish in this time or faster; 5% are slower.
- **p99:** 99% of requests finish in this time or faster; 1% are slower.

Suppose a measurement yields:

| Metric | Latency |
|---|---:|
| Mean | 42 ms |
| p50 | 18 ms |
| p95 | 95 ms |
| p99 | 420 ms |
| Max | 2,800 ms |

A 42 ms mean hides the fact that 1% of requests are slower than 420 ms and the slowest request takes nearly 3 seconds. For realtime applications, these distribution tails can make dashboards, device control, or user interactions stutter.

### Example of Distributions with the Same Mean but Different Tails

Two versions can have nearly equal means while having vastly different p99 values:

| Version | Mean | p50 | p95 | p99 |
|---|---:|---:|---:|---:|
| A | 40 ms | 35 ms | 60 ms | 90 ms |
| B | 40 ms | 20 ms | 75 ms | 600 ms |

Version B has many very fast requests, but a small group must wait much longer. Looking only at the mean misses this difference.

p95 and p99 are especially useful when a system experiences queues, GC pauses, pool contention, network retransmissions, or an occasionally slow upstream. Do not monitor only p99: check p50 as well to see the baseline, and p95/p99 to see tail latency.

### Choosing Percentiles by Service Goal

| Goal | Example metric |
|---|---|
| Common experience | p50 |
| Majority of requests | p95 |
| Critical tail latency | p99 |
| Rare incident analysis | p99.9, max, sample traces |
| System-wide stability | Percentiles by route, node, interaction, and time window |

No single percentile fits every route. A device-control route may require low p99; a long report-export route may care more about throughput and completion time.

## 4. Why Neither Mean Nor Max Is Enough

The mean aggregates all samples into one number. A group of very slow requests can be masked by a large volume of fast requests. Max captures the single slowest sample, yet is highly sensitive to outliers, sample count, and observation duration.

Percentiles reveal the shape of the distribution. Looking at mean, p50, p95, p99, and max together enables diagnostic questions:

- Mean and p50 both increase: most requests slowed down, possibly due to reduced processing capacity.
- p50 is stable while p99 increases: queueing, contention, or a dependency with a bad tail may be occurring.
- p95 increases while error rate rises: the system may be approaching saturation.
- Max spikes alone while other percentiles stay stable: check GC pauses, rare retries, or environmental outliers.
- Throughput drops while latency climbs: sign of growing queues or an exhausted resource.

Do not strip all outliers from data just to make charts look cleaner. A 5-second request is still a real caller experience. If test harness bugs must be excluded, document the exclusion rule explicitly and report the excluded sample count separately.

## 5. Measuring the Right Time Boundaries

For request-response, measure from when the client begins sending the request until the response is received and decoded at the application layer if that is the caller experience being evaluated.

Separate timers can be placed at each layer:

~~~mermaid
flowchart LR
    A["Client sends request"] --> B["Transport and framing"]
    B --> C["Decode / route"]
    C --> D["Service and database"]
    D --> E["Encode response"]
    E --> F["Client receives response"]
~~~

Additional measurements help pinpoint where latency arises:

- Client end-to-end latency: total time the caller waits.
- Server handler latency: processing time inside the handler and dependencies included in the handler.
- Database latency: query time.
- Serialization latency: payload encode/decode.
- Connect/SETUP latency: connection establishment time.
- Queue wait: wait time before work starts executing.

Do not sum per-layer percentiles to derive end-to-end percentiles. Database p99 plus service p99 does not necessarily equal request p99 because distributions and slow events do not occur on the same samples. Measure end-to-end directly; use per-layer timers for investigation.

### Use a Monotonic Clock for Durations

Within the same process, measure durations using `System.nanoTime()`, not `System.currentTimeMillis()`. A monotonic clock does not jump when the system clock is synchronized or adjusted.

~~~java
long started = System.nanoTime();

return service.findStatus(deviceId)
    .doFinally(signal -> {
        long elapsedNanos = System.nanoTime() - started;
        latencyTimer.record(elapsedNanos, TimeUnit.NANOSECONDS);
    });
~~~

This example measures the time from subscription to terminal signal. If the publisher is created ahead of time and subscribed later, place the start timestamp inside `Flux.defer` or `Mono.defer` so each subscription gets its own starting mark.

Do not use `nanoTime` across two different machines to calculate one-way latency because the values do not share a clock domain. If you need to measure time from server event emission to client receipt, you need sufficiently accurate clock synchronization or an appropriate tracing/measurement design. For request-response, measuring round-trip at the client is usually simpler and more reliable.

## 6. Measuring Request-Stream Properly

A stream can live for milliseconds or hours. Recording a single timer from stream open to completion does not describe the latency of individual payloads.

Separate at least three metrics:

1. **Time to first item:** from when the client sends the request to the first payload.
2. **Inter-arrival latency:** elapsed time between two consecutive payloads, or latency from event source to client.
3. **Stream lifetime:** from subscription start to complete, error, or cancel.

Example measuring time to first item and stream lifetime on the client:

~~~java
Flux<ReadingEvent> measuredStream(RSocketRequester requester,
                                  SensorQuery query) {
    return Flux.defer(() -> {
        long started = System.nanoTime();
        AtomicBoolean firstItem = new AtomicBoolean();

        return requester.route("sensor.readings")
            .data(query)
            .retrieveFlux(ReadingEvent.class)
            .doOnNext(event -> {
                if (firstItem.compareAndSet(false, true)) {
                    long firstLatency = System.nanoTime() - started;
                    firstItemTimer.record(
                        firstLatency,
                        TimeUnit.NANOSECONDS
                    );
                }
                payloadReceivedCounter.increment();
            })
            .doFinally(signal -> {
                long lifetime = System.nanoTime() - started;
                streamLifetimeTimer.record(
                    lifetime,
                    TimeUnit.NANOSECONDS
                );
            });
    });
}
~~~

This is an illustrative example; the timers and counter must be injected from `MeterRegistry`. If a stream emits zero items, time-to-first-item produces no sample; track `stream-empty` or `first-item-timeout` separately so the case does not disappear from analysis.

Inter-arrival time can be measured by keeping the `nanoTime` mark of the previous payload. However, low inter-arrival time does not imply low event-source latency: the server might flush a burst of stale events after a congestion stall. If event freshness matters, include an event timestamp or sequence in the payload and measure source-to-consumer latency using synchronized clocks or watermarks.

## 7. Workload Design: Open-Loop and Closed-Loop

How load is generated directly affects measurement results.

### Closed-Loop Load

In a closed-loop model, each virtual user sends a new request after the previous one completes. If latency increases, the send rate drops automatically.

Example: each client keeps only one request in flight. When the server slows from 20 ms to 200 ms, the client sends fewer requests. This models a client waiting for a response before continuing, but can mask queueing when the system is overloaded.

### Open-Loop Load

In an open-loop model, the load generator emits requests on a schedule or target rate independent of previous response times. If the server slows down, requests keep arriving at the configured rate, exposing queues and tail latency.

Example: sending 1,000 requests/second throughout the measurement window. If the server only completes 700 requests/second, the backlog grows or the system begins rejecting/timing out. The results show that capacity cannot meet offered load.

~~~mermaid
flowchart TD
    A["Load generator"] --> B{"Load model"}
    B --> C["Closed-loop"]
    B --> D["Open-loop"]
    C --> E["Wait for response then send next"]
    D --> F["Send on schedule independent of response"]
    E --> G["May self-throttle offered load when server slows"]
    F --> H["Exposes queueing and tail latency under overload"]
~~~

Neither model is universally right. Closed-loop fits when users genuinely wait for a result before the next action. Open-loop fits for verifying whether the system sustains a fixed incoming event rate. Test both when production traffic mixes both behaviors.

### Coordinated Omission

Coordinated omission happens when a load generator pauses creating samples while the system is slow, then only measures requests sent after the previous response returns. Intervals during which the system stalled are underrepresented in the histogram.

To mitigate bias:

- Use a request schedule independent of responses when simulating a fixed arrival rate.
- Record both the intended send time and the actual send time.
- Use a load generator capable of recording corrected latency accounting for skipped intervals where appropriate.
- Report offered rate, achieved rate, and pending request count together.

If using closed-loop, explicitly state the model and do not compare directly against open-loop results as though they measured the same workload.

## 8. Using Little's Law to Understand Concurrency and Queues

In a stable system, Little's Law relates the average number of items in the system, throughput, and residence time:

\[
L = \lambda W
\]

Where:

- \(L\): average number of in-flight operations in the system.
- \(\lambda\): average throughput, operations/second.
- \(W\): average time an operation spends in the system, in seconds.

For example, a system completes an average of 2,000 requests/second with an average latency of 50 ms:

\[
L = 2\,000 \times 0.05 = 100
\]

On average, roughly 100 requests are in flight. If average latency rises to 200 ms while throughput stays at 2,000 requests/second, average in-flight requests rise to roughly 400.

This relationship holds in steady state and uses means; do not plug p95 or p99 into W. When backlog grows continuously, the system is not in steady state; measure queue depth and arrival/completion rates to see the imbalance.

Little's Law helps set sensible concurrency. Increasing clients or streams will not increase throughput if database, CPU, or network is already saturated. It may only grow queues and tail latency.

## 9. Measuring with Micrometer Timers and Histograms

Micrometer `Timer` is well-suited to record durations and completion counts. A `Timer` can export count, total time, max, and histograms depending on the registry/configuration.

Example creating a timer for a request-response route:

~~~java
Timer requestTimer = Timer.builder("rsocket.request.latency")
    .description("End-to-end RSocket request latency")
    .tag("route", "sensor.status")
    .tag("interaction", "request-response")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(10),
        Duration.ofMillis(25),
        Duration.ofMillis(50),
        Duration.ofMillis(100),
        Duration.ofMillis(250),
        Duration.ofMillis(500),
        Duration.ofSeconds(1)
    )
    .register(meterRegistry);
~~~

`publishPercentileHistogram()` tells Micrometer to export histogram buckets when the registry supports them. `serviceLevelObjectives(...)` adds bucket boundaries aligned with service targets. Thresholds should span the latency range under analysis; avoid adding excessive arbitrary buckets since every tag/bucket adds cardinality and storage cost.

Measuring a publisher across its lifecycle:

~~~java
Mono<DeviceStatus> measuredStatus(String deviceId) {
    return Mono.defer(() -> {
        Timer.Sample sample = Timer.start(meterRegistry);

        return deviceService.findStatus(deviceId)
            .doFinally(signal -> sample.stop(
                timerForOutcome(signal)
            ));
    });
}

private Timer timerForOutcome(SignalType signal) {
    String outcome =
        signal == SignalType.ON_ERROR ? "error" :
        signal == SignalType.CANCEL ? "cancelled" :
        "completed";

    return Timer.builder("rsocket.request.latency")
        .tag("route", "sensor.status")
        .tag("interaction", "request-response")
        .tag("outcome", outcome)
        .publishPercentileHistogram()
        .register(meterRegistry);
}
~~~

In production applications, create and cache `Timer` instances over a finite tag set instead of building one on every request. This example illustrates recording complete, error, and cancel outcomes. Place `Timer.Sample` inside `defer` so each subscription gets its own start timestamp.

### Client Latency and Server Latency Are Different Metrics

To measure caller experience, wrap the requester on the client side with a timer. To know how long a handler takes, put a timer on the server. Do not give both the same latency metric name.

Naming examples:

| Metric | Location | Meaning |
|---|---|---|
| rsocket.client.request.latency | Client | Time caller waits for response |
| rsocket.server.handler.latency | Server | Handler processing duration |
| rsocket.connection.setup.latency | Client/server | Connection establishment duration |
| rsocket.stream.time.to.first | Client | Time to first payload |
| rsocket.stream.lifetime | Client/server | Interaction lifetime |
| rsocket.payload.received | Client | Number of payloads received |
| rsocket.payload.bytes | Client/server | Number of bytes transferred |

Do not tag histogram timers with `deviceId`, `userId`, `requestId`, or `eventId` when those values can be numerous. High-cardinality tags can blow up Prometheus or metrics backend time-series counts. Use logs or traces to inspect individual requests; metrics should use bounded tags such as route template, interaction, outcome, and region.

## 10. Reading Percentiles from Prometheus Histograms

When using the Micrometer Prometheus registry with histogram buckets, you can compute p99 across multiple instances by summing buckets before computing the quantile.

For example, a `Timer` named `rsocket.request.latency` exported as a histogram:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(rsocket_request_latency_seconds_bucket[5m])
  )
)
~~~

Similarly, p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(rsocket_request_latency_seconds_bucket[5m])
  )
)
~~~

Completed throughput can be estimated from the rate of count:

~~~promql
sum by (route) (
  rate(rsocket_request_latency_seconds_count[1m])
)
~~~

Actual metric names depend on the `Timer` name, registry, and naming conventions. Check the application's metrics endpoint before using queries in dashboards.

### Do Not Average Per-Instance p99 Values

Suppose Node A has a p99 of 50 ms and Node B has a p99 of 500 ms. Averaging the two p99 values to 275 ms is not the cluster-wide p99.

Percentiles are not additive. To compute an aggregated quantile, sum the corresponding histogram buckets first and then apply `histogram_quantile`. If you only have client-side percentiles computed individually on each instance, they cannot be accurately combined into a system-wide percentile.

### Histogram Buckets Affect Accuracy

Histograms quantize latency into buckets. If buckets are too wide around the p99 region, quantile estimates lose accuracy. Place denser buckets in SLO-critical ranges and track sample counts per window.

Micrometer client-side percentiles can be useful per process, but generally cannot be accurately aggregated across instances. Histogram buckets are better suited when aggregating via Prometheus.

## 11. Sample Count and Time Window

Tail percentiles require enough samples. With only 100 requests, p99 depends almost entirely on the single highest sample; it is not a stable estimate. With 10,000 samples, the 1% tail corresponds to roughly 100 samples, though stability still depends on the distribution and sampling method.

Consider:

- Collect enough requests per route and per interaction.
- Use a time window suited to traffic, such as 1–5 minutes for operational dashboards and longer windows for benchmarks.
- Do not pool one hour of low traffic with a one-minute spike if the goal is analyzing the spike.
- Display sample counts alongside percentiles so readers know confidence levels.
- Repeat benchmarks multiple times and report variance across runs.

For p99.9, significantly larger sample counts are needed to have enough tail observations. Do not report p99.9 from a few hundred requests and treat it as a reliable figure.

Percentiles over short windows can swing wildly when traffic is light. You can use longer histograms or supplement with sample traces for diagnosis, while explicitly documenting the window and request count.

## 12. Repeatable RSocket Benchmark Procedure

A meaningful benchmark requires holding influencing factors constant. Suggested workflow:

### Step 1: Define the workload

Specify:

- Interaction model: request-response, request-stream, request-channel, or fire-and-forget.
- Route and business logic being measured.
- Payload and metadata sizes.
- Expected success/error ratio.
- Connection count, concurrent stream count, and offered rate.
- Run duration, warm-up, and cooldown intervals.
- Transport TCP or WebSocket, and whether TLS is enabled.

### Step 2: Separate setup from steady-state

Measure connection setup separately if that is the objective. For steady-state throughput benchmarks, establish connections ahead of time, wait until ready, and then start the measurement window. Opening a new connection per operation when production reuses connections yields results unrepresentative of real workloads.

### Step 3: Warm up the JVM

The JVM needs time for class loading, JIT compilation, profiling, and code optimization. Run warm-up before collecting measurements. Do not use the first few seconds as steady-state results.

### Step 4: Ramp load in steps

For example, run 100, 250, 500, 1,000, 1,500, and 2,000 requests/second. Hold each step long enough to observe throughput, latency distribution, errors, and resources. Do not jump straight to peak load before knowing the saturation point.

### Step 5: Measure during the steady window

Record offered rate, completed rate, goodput, p50/p95/p99, error/timeout, active connections, active streams, CPU, heap, GC, and queue depth. If throughput keeps climbing while p99 spikes sharply, the system may be nearing saturation.

### Step 6: Repeat and document environment

Record JDK, Spring, Reactor, RSocket, Netty versions, heap config, CPU, memory, OS, kernel, transport, TLS, network path, and database/broker configuration. Run multiple times under equivalent conditions to separate real changes from environmental noise.

## 13. JMH and End-to-End Load Tests Serve Different Purposes

JMH is well-suited for measuring small pieces of JVM code such as:

- DTO encode/decode.
- Payload conversion.
- Metadata or route construction.
- Applying operators on publishers in an isolated benchmark scope.
- Comparing data structures or algorithms.

JMH by itself does not replace an RSocket load test over the network. If the benchmark needs to measure TCP/WebSocket, connection multiplexing, backpressure, network latency, server queues, and multiple concurrent clients, an end-to-end load generator capable of opening connections and emitting real interactions is needed.

| Tool/method | Used to measure | Should not be used to conclude |
|---|---|---|
| JMH | CPU/memory cost of a JVM code snippet | RSocket cluster capacity over a network |
| Unit benchmark | Mapping, codecs, small operators | Production tail latency |
| RSocket integration test | Interaction correctness and lifecycle | Peak throughput |
| End-to-end load test | Throughput, latency, saturation on a real system | Micro-cost of a single method |
| Production metrics/tracing | Behavior under real traffic | Fair comparisons if the environment changed |

If the codec is the bottleneck, use JMH to isolate encode/decode cost and then use a load test to confirm end-to-end impact. Do not extrapolate a microbenchmark speedup ratio directly into a whole-system throughput gain.

## 14. Avoid Making the Load Generator the Bottleneck

The load generator also consumes CPU, heap, network, and event loops. If the load-generating machine saturates before the server, measured throughput is merely the generator's limit.

Check:

- Load generator CPU and GC.
- Connection and socket limits.
- Network interface and bandwidth.
- Event loop/thread counts.
- Ability to emit requests at the offered rate.
- Internal queues inside the generator.
- Delay between scheduled emit time and actual send time.

You can run multiple load generators on separate machines to increase offered load. Use identical configurations and partition load cleanly; avoid placing generators on the same contended CPU or weak network interface.

If measuring one-way latency across multiple hosts, clock synchronization and knowing clock skew are required. For round-trip latency, measure on the client with a monotonic clock to avoid depending on cross-host clock synchronization.

## 15. Monitoring Saturation and Causes of Tail Latency

When throughput stops climbing despite increasing offered load, the system may have reached saturation. Common signs:

- CPU near 100% or a hot event-loop thread.
- Heap growth, long GC pauses, or high allocation rate.
- Exhausted database connection pool.
- Rising pending acquires or queue depth.
- Blocked Netty event loop.
- Slow upstream `WebClient` or broker.
- Rising network bandwidth usage or packet retransmissions.
- Active streams increasing while payload consumption drops.
- Rising timeouts, cancellations, and reconnects.

Latency percentiles must be examined alongside resource metrics. A rising p99 does not pinpoint the cause by itself; it is a signal to drill down by route, node, dependency, and trace.

### Do Not Optimize Throughput by Ignoring the Tail

For example, increasing prefetch or buffers can boost short-term throughput, yet also deepen queues and worsen p99. Increasing concurrency can keep CPUs busier while lengthening database wait times. Optimization requires evaluating throughput, goodput, latency, and errors together.

A healthy operating point usually sits before the saturation zone: throughput nears the target while queues stay flat, p95/p99 remain within bounds, and the system retains capacity for bursts.

## 16. Building a Benchmark Report Table

A minimal report should look like:

| Offered rate | Completed/s | Goodput/s | p50 | p95 | p99 | Error rate | CPU |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 250/s | 250 | 249 | 12 ms | 20 ms | 35 ms | 0.1% | 22% |
| 500/s | 500 | 498 | 14 ms | 28 ms | 55 ms | 0.2% | 35% |
| 1,000/s | 998 | 990 | 18 ms | 45 ms | 110 ms | 0.8% | 58% |
| 1,500/s | 1,420 | 1,380 | 35 ms | 180 ms | 620 ms | 2.8% | 82% |
| 2,000/s | 1,510 | 1,420 | 90 ms | 520 ms | 1,900 ms | 6.0% | 96% |

The numbers above only illustrate the presentation format, not actual RSocket benchmark results.

The table shows that at 1,500–2,000 offered requests/s, completed throughput no longer scales proportionally, while p95/p99 and error rate climb sharply. This point may indicate the saturation region. Looking only at peak throughput makes it easy to pick an unstable load level.

A thorough report also includes:

- Sample counts and window duration.
- Payload sizes and interaction model.
- Connection/stream concurrency.
- Transport and TLS.
- JVM, CPU, memory, and GC.
- Nodes with errors or outliers.
- Offered rate and achieved rate.
- Histograms or latency distribution charts.
- Notes on warm-up and run iterations.

## 17. Common Measurement Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Reporting only the mean | Masks tail latency | Report p50, p95, p99, and max |
| Counting only requests/second for streams | Hides actual payload volume | Measure interactions, payloads, and bytes separately |
| Measuring only the server handler | Misses network, queues, and client codecs | Measure end-to-end on the client plus per-layer metrics |
| Using `currentTimeMillis` for duration | Affected by system clock adjustments | Use `System.nanoTime` |
| Using closed-loop for a fixed arrival rate | Offered load throttles when server slows | Use open-loop or state load model explicitly |
| Ignoring coordinated omission | Histogram underestimates stall periods | Record emit schedule and use an appropriate load generator |
| Averaging per-node p99s | Incorrect aggregated quantile | Aggregate histogram buckets before computing quantiles |
| Measuring too few samples for p99 | Unstable tail estimate | Increase sample count and report sample count |
| Insufficient warm-up | Results skewed by JIT/class loading | Warm up before the measurement window |
| Opening a connection per request | Benchmark diverges from production reuse | Measure setup separately and reuse connections when appropriate |
| Saturated load generator | Underestimates server capacity | Monitor generator and distribute load |
| Omitting failed requests from reports | Goodput mistaken for throughput | Report errors, timeouts, and cancellations separately |
| Tagging metrics with `userId`/`eventId` | High cardinality explosion | Use bounded tags; use traces/logs for per-request detail |
| Summing per-layer percentiles | Invalid end-to-end inference | Measure end-to-end directly |
| Optimizing only throughput | p99 or error rate can degrade | Evaluate throughput, goodput, latency, and saturation together |

## Conclusion

Throughput tells you how much work a system completes per second; latency percentiles tell you how long the majority and the slowest group of requests must wait. The mean helps describe overall trends, but is insufficient for evaluating realtime experience. Track p50, p95, and p99 alongside error rate, timeouts, throughput, and goodput.

With RSocket, measure interactions, payloads, bytes, and stream lifetimes separately. Use end-to-end timers on the client, per-layer timers for investigation, histograms to aggregate percentiles across nodes, and a load model suited to the workload. Warm up the JVM, avoid coordinated omission, verify the load generator, and document the benchmark environment. When throughput plateaus while p95/p99 rise, look for the saturation point rather than merely increasing concurrency or buffers.

## References

- [Micrometer — Timers and Distribution Statistics](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [OpenJDK JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh)
- [HdrHistogram — High Dynamic Range Histogram](https://github.com/HdrHistogram/HdrHistogram)
- [Project Reactor — Metrics and instrumentation](https://projectreactor.io/docs/core/release/reference/)
- [RSocket Protocol](https://rsocket.io/about/protocol/)
