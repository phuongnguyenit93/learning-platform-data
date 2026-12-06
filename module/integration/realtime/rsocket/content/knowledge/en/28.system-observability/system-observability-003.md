# Monitoring Buffers, Demand, and Slow Consumer Signals

An RSocket service can maintain a healthy connection while a specific stream is congested. A producer may emit data faster than a consumer can process it; payloads accumulate in queues, wait times increase, and memory is consumed. When a consumer propagates demand back to the producer properly, the emission rate can slow down and the backlog stays bounded. Therefore, monitoring only connection status or successful request counts is insufficient to tell whether the system is under pressure from slow consumers.

To observe this properly, track three signal groups simultaneously: **demand** shows how many more payloads the consumer allows the producer to send; **buffer/queue** shows where data is actually waiting and how many bytes it occupies; **processing/lag** shows how slowly the consumer is processing. For request-channel, these signals must be separated across both directions because each direction has its own consumer and demand.

This lesson guides you through designing metrics, instrumenting publishers/subscribers with Reactor and Micrometer, building a slow-consumer experiment, reading congestion signals, setting alerts, and building an incident runbook. Illustrative metrics are application-defined; specific protocol frame collection names and mechanisms depend on your RSocket implementation.

## 1. Observing the Data Path End to End

A payload may pass through several queues before processing finishes. Measuring only the application-layer queue can miss Reactor, transport, or reassembly buffers.

```mermaid
flowchart LR
    P[Producer] --> AQ[Application queue]
    AQ --> RP[Reactor operators / prefetch]
    RP --> TX[Outbound transport buffers]
    TX -->|RSocket PAYLOAD| RX[Inbound transport buffers]
    RX --> RQ[Reactor / application queue]
    RQ --> C[Processing consumer]
    C -->|Demand / REQUEST_N| P
    AQ -. queue depth/bytes .-> M[Metrics]
    RP -. outstanding demand .-> M
    RQ -. queue age/processing .-> M
    C -. latency/errors .-> M
```

At each boundary, identify:

- Which component creates the payload?
- Which component holds the payload if downstream is not ready?
- Is the queue bounded by item count, bytes, or time?
- Where does the consumer issue demand?
- When the buffer is full, does the system block, reject, drop, or emit an error?
- When the stream is cancelled or the connection closes, how are queued items released?

A queue depth of 0 does not necessarily mean the system is healthy. The producer may be idle, the consumer may not have subscribed yet, or buffering may be happening at another layer. Read queue metrics alongside demand, throughput, latency, and data source state.

## 2. Distinguishing Demand, Queue Depth, and Consumer Lag

These three concepts are related but not interchangeable:

| Signal | Question Answered | Common Unit |
|---|---|---|
| Demand/outstanding request | How many more payloads is the consumer allowing the producer to send? | Payloads |
| Queue depth | How many payloads are currently waiting in a specific queue? | Payloads |
| Queue bytes | How much memory is the queued data occupying? | Bytes |
| Consumer lag | How many payloads have arrived but not yet finished processing? | Payloads or bytes |
| Oldest item age | How long has the oldest payload been waiting? | Seconds |
| Processing latency | How long does the consumer take to process one payload? | Milliseconds/seconds |

Demand is permission to emit, not the number of items sitting in a queue. A subscriber may grant a demand of 100 while the producer only has 2 payloads; the queue remains 0 after those two payloads are processed. Conversely, a queue can grow if the source cannot pause and buffers data outside the backpressure-aware pipeline.

Consumer lag is often estimated as payloads received minus payloads processed. This figure can include in-flight payloads being processed, so do not call it queue depth unless you measure the queue directly. In systems with multiple streams or counter resets, compute lag within the same stream/partition/epoch or use a business sequence number.

A very useful signal is the age of the oldest payload in the queue. A queue depth of 100 may be normal if cleared in 10 ms; a queue depth of 5 may be severe if the first payload has been waiting 30 seconds against a 1-second SLO.

## 3. `REQUEST_N` and Demand in RSocket

RSocket uses demand-based flow control. The consumer requests the number of payloads it wants to receive; the producer may only emit within the granted demand. Demand is transmitted via `REQUEST_N` frames at the protocol layer.

Key principles when observing:

- `REQUEST_N` counts payloads, not bytes.
- `initialRequestN` grants initial demand for the response direction when opening a request-stream or request-channel.
- When more payloads are needed, the consumer can send additional `REQUEST_N` frames.
- New demand adds to remaining demand per Reactive Streams semantics.
- The producer may emit fewer items than demand if data is not yet available.
- `request(n)` at the Reactor layer is a demand signal inside the publisher/subscriber pipeline; the runtime may coalesce or translate requests into protocol frames. Do not assume every `doOnRequest` invocation maps one-to-one to a wire `REQUEST_N` frame.
- Unbounded demand (`Long.MAX_VALUE`) means the subscriber requests an unlimited number of items; this can neutralize backpressure protection if downstream layers buffer unboundedly.

In a request-channel, the two directions have independent demand:

| Data Direction | Producer | Consumer | Who Grants Demand? |
|---|---|---|---|
| Client → Server | Client | Server | Server sends `REQUEST_N` to request more commands |
| Server → Client | Server | Client | Client sends `REQUEST_N` to request more events/responses |

Do not combine both directions into a single `demand` metric. The server may consume commands quickly while the client processes events slowly, or vice versa. Observe `client_to_server` and `server_to_client` separately.

## 4. Minimal Metric Set

Divide metrics into counters, gauges, and timers/histograms.

### 4.1. Counters: What Has Happened

| Suggested Metric | Meaning |
|---|---|
| `app_rsocket_payload_requested_total` | Total payloads requested at the instrumented publisher boundary |
| `app_rsocket_payload_emitted_total` | Total payloads emitted by the publisher |
| `app_rsocket_payload_received_total` | Total payloads received by the subscriber at the application layer |
| `app_rsocket_payload_processed_total` | Total payloads finished processing by the consumer |
| `app_rsocket_payload_dropped_total` | Number of payloads dropped per policy |
| `app_rsocket_buffer_overflow_total` | Number of times the buffer reached capacity or overflowed |
| `app_rsocket_stream_cancelled_total` | Number of cancelled streams |
| `app_rsocket_stream_error_total` | Number of streams terminated by error |

Counters should increase monotonically over the process lifetime. When calculating rates, use the metrics system's `rate()`/`increase()` functions rather than storing current rates in a gauge.

### 4.2. Gauges: Current State

| Suggested Metric | Meaning |
|---|---|
| `app_rsocket_demand_outstanding` | Remaining demand at the instrumented pipeline boundary |
| `app_rsocket_buffer_depth` | Number of items currently waiting in a specific queue |
| `app_rsocket_buffer_bytes` | Estimated total bytes currently waiting |
| `app_rsocket_buffer_capacity` | Maximum queue capacity |
| `app_rsocket_oldest_item_age_seconds` | Age of the oldest item in the queue |
| `app_rsocket_in_flight_payloads` | Payloads emitted/received whose processing has not yet completed |
| `app_rsocket_active_streams` | Number of active streams |
| `app_rsocket_active_connections` | Number of open RSocket connections |

Gauges must reflect current state. If using `AtomicLong` or `AtomicInteger`, update them across success, error, cancel, and overflow paths to avoid gauges getting stuck at stale values.

### 4.3. Timers and Histograms: Processing Speed

| Suggested Metric | Meaning |
|---|---|
| `app_rsocket_processing_duration` | Time taken by the consumer to process a payload |
| `app_rsocket_queue_wait_duration` | Time a payload spends in the queue before processing |
| `app_rsocket_stream_lifetime` | Lifetime of a stream |
| `app_rsocket_payload_size_bytes` | Distribution of payload sizes |
| `app_rsocket_request_latency` | Time from sending request to response per contract |

Monitor p50/p95/p99 instead of just averages. A low average can hide a subset of payloads waiting a very long time or a few congested consumers.

## 5. Choosing Labels to Prevent Metric Cardinality Explosion

Useful labels typically have small value sets:

- `route`: normalized RSocket route.
- `interaction`: `request_response`, `request_stream`, `request_channel`, or `fire_and_forget`.
- `direction`: `client_to_server` or `server_to_client`.
- `transport`: `tcp` or `websocket`.
- `outcome`: `success`, `error`, `cancel`, `overflow`.
- `consumer_group` or `service`: use only if the value set is controlled.

Avoid putting `connectionId`, `streamId`, `deviceId`, `userId`, `transferId`, tokens, or correlation IDs in metric labels. These values usually have very high cardinality, increase metrics backend memory usage, and may expose sensitive information. Use sampled and masked logs/traces to investigate an individual session.

If you have many dynamic routes, normalize the route to a template or capability group, such as `devices.status`, instead of embedding device IDs in the route name.

### 5.1. Registering Metrics with Micrometer

For application-managed queues, register gauges for depth/bytes/capacity and counters/timers for processing events. Register metrics once during component initialization; update the backing objects at runtime:

```java
AtomicInteger queueDepth = new AtomicInteger();
AtomicLong queuedBytes = new AtomicLong();
AtomicInteger queueCapacity = new AtomicInteger(512);

Gauge.builder("app.rsocket.buffer.depth", queueDepth, AtomicInteger::get)
    .tag("route", "telemetry.watch")
    .tag("direction", "server_to_client")
    .register(meterRegistry);

Gauge.builder("app.rsocket.buffer.bytes", queuedBytes, AtomicLong::get)
    .tag("route", "telemetry.watch")
    .tag("direction", "server_to_client")
    .register(meterRegistry);

Gauge.builder("app.rsocket.buffer.capacity", queueCapacity, AtomicInteger::get)
    .tag("route", "telemetry.watch")
    .tag("direction", "server_to_client")
    .register(meterRegistry);

Counter processed = Counter.builder("app.rsocket.payload.processed")
    .tag("route", "telemetry.watch")
    .tag("direction", "server_to_client")
    .register(meterRegistry);

Timer processing = Timer.builder("app.rsocket.processing.duration")
    .tag("route", "telemetry.watch")
    .tag("direction", "server_to_client")
    .publishPercentileHistogram()
    .register(meterRegistry);
```

`queueDepth`, `queuedBytes`, and `queueCapacity` must be updated alongside enqueue/dequeue/drop operations so gauges reflect true state. The example uses fixed tags for illustration; in an application, route/direction should come from configuration with finite cardinality. Do not register new meters per connection or stream.

## 6. Instrumenting Demand and Payloads in Reactor

`doOnRequest` and `doOnNext` can help observe demand and emitted items at a publisher boundary. The following example illustrates outstanding demand within a subscription:

```java
static long addCap(long current, long n) {
    long sum = current + n;
    return sum < 0L ? Long.MAX_VALUE : sum;
}

Flux<TelemetryPoint> observeDemand(
        Flux<TelemetryPoint> source,
        AtomicLong outstandingDemand,
        Counter requestedCounter,
        Counter emittedCounter,
        Counter unboundedRequestCounter) {

    return Flux.defer(() -> {
        AtomicLong demand = new AtomicLong();

        return source
            .doOnRequest(n -> {
                if (n == Long.MAX_VALUE) {
                    demand.set(Long.MAX_VALUE);
                    unboundedRequestCounter.increment();
                } else {
                    requestedCounter.increment(n);
                    demand.getAndUpdate(current -> addCap(current, n));
                }
                outstandingDemand.set(demand.get());
            })
            .doOnNext(point -> {
                emittedCounter.increment();
                demand.updateAndGet(current ->
                    current == Long.MAX_VALUE
                        ? current
                        : Math.max(0L, current - 1L)
                );
                outstandingDemand.set(demand.get());
            })
            .doFinally(signal -> outstandingDemand.set(0L));
    });
}
```

`Flux.defer` creates a separate demand tracker for each subscription. `addCap` prevents overflow when adding large demand values or `Long.MAX_VALUE`. Upon emitting an item, the counter decrements by one unless demand is unbounded.

This snippet is for a single observed subscription; `outstandingDemand` is a gauge tied to that subscription. If a route has multiple concurrent streams, maintain separate demand state per subscription and aggregate with an aggregator that handles unbounded/cancel cases properly, or export only histograms/counters per route. Do not record `Long.MAX_VALUE` as if the consumer requested a huge finite number of payloads; the example separates it into `unboundedRequestCounter`.

This observes the publisher boundary where you place the operator. It is not a protocol frame decoder and is not guaranteed to match wire `REQUEST_N` frames one-to-one. If the publisher has prefetch or buffer operators before or after the instrumentation point, the observed value may reflect that operator's demand rather than the application's final consumer demand. Document the measurement boundary clearly in dashboard titles and operational docs.

For long-lived streams, scope gauges by subscription/route with controlled cardinality. Do not register a new gauge tagged with stream ID for every subscription and leave it in the registry after the stream terminates.

## 7. Measuring Queue Depth, Queue Bytes, and Data Age

Counting items alone is not enough when payloads vary in size. A 100-item queue might occupy a few KiB or hundreds of MiB. For application-managed queues, maintain at least:

- `depth`: number of items currently waiting.
- `queuedBytes`: estimated total bytes of waiting items.
- `capacity`: maximum item count or byte capacity.
- `oldestEnqueueTime`: timestamp when the oldest waiting payload entered the queue.
- `overflowCount`: number of times a new item could not be added.

Example timestamped wrapper:

```java
record QueuedPayload<T>(T value, int sizeBytes, Instant enqueuedAt) {}
```

On enqueue, increment depth and queuedBytes; on dequeue or drop, decrement by the corresponding amounts. If the queue has multiple consumers, updates must be thread-safe and avoid double-decrementing along cancel/error paths. `LongAdder` can be used for high-throughput counters, while gauges need a read consistent enough for observation.

Age of the oldest item:

\[
age_{oldest} = now - enqueuedAt_{oldest}
\]

Approximate queue wait latency can be estimated from backlog and processing throughput:

\[
wait_{estimate} \approx \frac{queueDepth}{processingRate}
\]

This is only an approximation when processing rate is relatively steady. Under bursty workloads or skewed processing times, `oldestEnqueueTime` and a queue-wait histogram are more reliable.

If the queue resides inside an operator/runtime without a direct inspection API, do not fabricate queue depth from another counter. You can observe payloads received/emitted, in-flight counts, demand, and memory; explicitly label these as proxy metrics rather than exact queue sizes.

## 8. Measuring Processing Latency and In-Flight Counts

A consumer can be slow due to CPU, blocking I/O, lock contention, databases, thread starvation, or downstream APIs. Measure processing time at the right boundary:

```java
Mono<ProcessedEvent> process(TelemetryPoint point) {
    return Mono.defer(() -> {
        Timer.Sample sample = Timer.start(meterRegistry);

        return telemetryService.store(point)
            .doOnNext(ignored -> metrics.processedCounter().increment())
            .doFinally(signal -> sample.stop(metrics.processingTimer()));
    });
}

Flux<ProcessedEvent> handle(Flux<TelemetryPoint> inbound) {
    return inbound.concatMap(this::process, 1);
}
```

This example measures from when processing begins on an item until the inner publisher's terminal signal. `concatMap(..., 1)` preserves order and prefetches one item in the illustrative pipeline. If using `flatMap` with concurrency, measure both active tasks and waiting queues; throughput may rise, but memory and downstream pressure rise too.

`in_flight` can be incremented when processing begins and decremented in `doFinally`, covering complete, error, and cancel. Do not decrement only in `doOnSuccess`, because errors or cancellations will leave the gauge stuck.

## 9. Building a Slow Consumer Experiment

An easily reproducible experiment creates a source emitting 100 payloads/second and a consumer processing roughly 10 payloads/second. The goal is to observe how demand and buffers change when the two sides operate at mismatched speeds.

```java
Flux<Long> source = Flux.interval(Duration.ofMillis(10))
    .onBackpressureBuffer(
        256,
        dropped -> metrics.bufferOverflowCounter().increment()
    );

Flux<Long> slowConsumer = source
    .doOnRequest(n -> metrics.recordRequested(n))
    .concatMap(sequence ->
        Mono.delay(Duration.ofMillis(100))
            .thenReturn(sequence),
        1
    )
    .doOnNext(sequence -> metrics.recordProcessed());
```

The interval source ticks roughly 100 times/second; the consumer processes sequentially at roughly 10 times/second. A bounded buffer of 256 items makes backlog behavior with an explicit capacity observable. When the buffer fills, the operator signals overflow according to the chosen overload policy; the application must record the error and handle the terminal signal.

For comparison, run additional scenarios:

1. Consumer faster than source: queue stays near 0, demand is granted steadily.
2. Slow consumer with demand-aware publisher: emission rate slows to match demand, memory stays stable.
3. Unpausable source with bounded buffer: queue grows to capacity, then overflows/drops per policy.
4. Unpausable source with unbounded buffer: run only briefly in a lab environment to observe backlog and memory growth; never use this configuration in production.
5. Multiple concurrent streams: step up concurrency to find capacity limits.

Do not use `Thread.sleep()` on the event loop to simulate a slow consumer. Use asynchronous delays like `Mono.delay` or a downstream test service with controlled latency.

## 10. Observing Request-Channel Directions Separately

In a request-channel, a single stream ID carries two payload streams and two consumers:

```mermaid
flowchart TB
    subgraph Up[Client sends commands upstream]
        CP[Client producer] -->|PAYLOAD| SC[Server consumer]
        SC -->|REQUEST_N| CP
    end
    subgraph Down[Server sends events downstream]
        SP[Server producer] -->|PAYLOAD| CC[Client consumer]
        CC -->|REQUEST_N| SP
    end
```

Design metrics by direction:

| Metric Dimension | Client → Server | Server → Client |
|---|---|---|
| `payload_received` | Server receives command | Client receives event/response |
| `payload_processed` | Server finishes processing command | Client finishes processing event |
| `demand_outstanding` | Demand server grants for commands | Demand client grants for events |
| `buffer_depth/bytes` | Command queue on server | Event queue on client/server at actual location |
| `processing_duration` | Command processing time | Event processing time |
| `overflow_total` | Commands rejected/dropped | Events rejected/dropped |

Avoid generic names like `inbound_queue` unless dashboards specify inbound from which side. Metric names and tags should tell on-call engineers which producer, consumer, and direction is congested.

For example, the server might process commands quickly while the client UI consumes events slowly: the command queue stays steady while response demand from the client drops and the event buffer grows. Looking only at total channel payloads hides the problem.

## 11. Correlating with Heap, Direct Memory, and Netty

Rising queue depth usually drives memory growth, though memory may also sit in serialization, reassembly, Netty ByteBufs, or resumption replay buffers.

Monitor simultaneously:

- JVM heap used and live set after GC.
- Allocation rate and GC pauses/counts.
- Direct buffer used/capacity via JMX `BufferPoolMXBean`.
- Netty allocator metrics if exposed by the implementation.
- Process RSS and container memory.
- Queue depth/bytes and in-flight payload count.
- Replay bytes and sessions awaiting resume if resumption is enabled.

Stable heap alongside rising RSS/direct memory can point to Netty direct buffers or native allocations. RSS not dropping immediately after a queue drains is not automatically a leak, because pooled allocators retain arenas for reuse. Examine trends across multiple load cycles, outstanding buffer counts, and allocator metrics.

With large payloads, demand counts payloads rather than bytes. Thus, even a small demand can permit a very large payload to enter reassembly. Enforce payload size limits, fragment/reassembly concurrency, and total in-flight bytes separately.

## 12. Dashboards and Questions to Answer

A dashboard segmented by route/interaction/direction should include panels for:

1. Payloads requested, emitted, received, and processed over time.
2. Current outstanding demand.
3. Queue depth, queued bytes, and capacity.
4. Oldest item age and p95/p99 queue wait time.
5. Processing latency p50/p95/p99.
6. In-flight payloads and active streams.
7. Overflow/drop/error/cancel rates.
8. Heap, direct memory, RSS, and GC.
9. Connection count, reconnect/resume, and stream lifetime.

The dashboard should quickly answer:

- Does the producer have data while the consumer is not granting demand?
- Is the consumer granting demand while the producer is not emitting data?
- In which queue are received-but-unprocessed payloads accumulating?
- Is the queue growing by item count or by bytes?
- Is the consumer slow due to long processing or blocked threads/dependencies?
- Is only one route/tenant affected or the entire process?
- Is memory growing with the queue or due to another buffer/allocator?
- Is the issue on client → server or server → client?

## 13. Alerting Based on SLO and Capacity

No single queue depth threshold fits every route. A telemetry route might tolerate seconds of buffering; a device-control route may require responses within hundreds of milliseconds. Set thresholds based on SLO, capacity, and payload size.

Useful alert conditions:

- Queue depth or queued bytes exceeding 80% of capacity continuously over an interval.
- Oldest item age exceeding the route's latency threshold.
- Processing p95/p99 steadily rising above baseline.
- Outstanding demand staying at 0 while queue depth or received-but-not-processed grows.
- Overflow/drop counter greater than 0 within the alert window.
- Consumer lag growing continuously and failing to drain after source load subsides.
- Direct memory/RSS approaching container limits alongside rising in-flight bytes.
- Active streams or connections exceeding configured quotas.

Example PromQL queries using custom metrics:

```promql
app_rsocket_buffer_depth / app_rsocket_buffer_capacity > 0.8
```

```promql
increase(app_rsocket_buffer_overflow_total[5m]) > 0
```

```promql
app_rsocket_oldest_item_age_seconds > 2
```

These expressions are illustrative; add label filters, `for` durations, zero-capacity guards, and route-specific thresholds. Do not alert merely because demand is 0: that can be a normal idle state when no data is waiting.

## 14. Interpreting Signal Patterns

| Observation | Possible Interpretation | Next Check |
|---|---|---|
| Low demand, rising queue, rising oldest age | Consumer is not requesting more or pipeline is blocked | Processing latency, threads, downstream, and cancellation |
| Low demand, queue at 0, producer has no data | System is idle or source has not emitted | Source rate and data generation schedule |
| High demand, low emitted | Producer/source is slow or has no data | Source health, database, scheduler |
| High emitted/received, low processed | Slow consumer or intermediate queue accumulating | Queue bytes, processing time, concurrency |
| Low queue but high processing p99 | Consumer takes long per payload; backlog may not have formed yet | CPU, blocking I/O, locks, downstream latency |
| Queue and memory rising together | Backpressure not end-to-end or unbounded buffer | Operator prefetch, unpausable source, payload size |
| Stable heap, high direct memory/RSS | Netty/native buffers or allocator pool | BufferPoolMXBean, allocator metrics, multiple load cycles |
| Only one channel direction congested | Consumer for that direction is slow | Split metrics by `direction` |
| Rising overflow while latency stays low | Buffer is dropping/rejecting to protect the system | Drop policy, business impact, and source rate |
| High demand and low queue but rising timeouts | Issue may be in network or downstream handler | Transport latency, request timers, traces |

Do not conclude “backpressure is working well” simply because the queue is low. The consumer might have stopped granting demand and the system could be stalled. Always cross-check throughput/processed rate against input rate and SLO.

## 15. Tracing and Structured Logs

Metrics show aggregate trends; traces and logs help locate a specific request or stream. Useful fields:

- Route and interaction type.
- Payload direction.
- Transport and service peer.
- Protected correlation ID or trace ID.
- Bucketed payload size, without logging sensitive payloads.
- Queue wait, processing duration, and outcome.
- Cancel/error/overflow reason.

For long-lived streams, you do not need to keep a single span open for hours. You can create a span when opening the stream, rely on metrics for throughput/lifetime, and emit spans/events per batch or major operation. Sampling must be bounded so every payload does not generate an expensive trace.

Do not log resume tokens, access tokens, secrets, or raw metadata that may hold credentials. When diagnosing a specific stream, use an obfuscated ID stored in logs with appropriate retention rather than turning it into a metric label.

## 16. Slow Consumer Remediation Runbook

When an alert fires, follow this sequence:

1. **Identify scope:** route, interaction, direction, client/tenant group, and start time.
2. **Check throughput:** compare payloads received against payloads processed, not just request rate.
3. **Check demand:** is the consumer granting demand, or has demand stayed at 0?
4. **Locate the queue:** identify which queue is growing; inspect depth, bytes, capacity, and oldest age.
5. **Inspect processing:** check processing p95/p99, CPU, threads, blocking calls, and downstream dependencies.
6. **Inspect memory:** heap, direct memory, RSS, GC, in-flight payloads, and replay buffers.
7. **Relieve pressure:** cap concurrency, throttle producer rate, pause the source if possible, or shed load per policy.
8. **Preserve critical data:** for important commands, reject explicitly or persist durably; do not drop silently.
9. **Verify recovery:** confirm queues drain and oldest age returns within SLO after load subsides.
10. **Record root cause:** adjust capacity, prefetch, buffer limits, source rate, or downstream sizing based on measurements.

Do not immediately enlarge buffers upon seeing overflow without calculating your memory budget. Increasing capacity can delay failures while increasing payload wait times and heap/direct memory usage. If the consumer is persistently slower than the producer, throttle the source, scale consumer capacity, or adjust data semantics.

## 17. Testing Observability

A solid test suite must prove metrics change accurately as load conditions change:

1. Fast consumer: demand, emitted, and processed rise in sync; queue remains steady.
2. Slow consumer: processing latency rises, and demand drops or buffer grows depending on the source.
3. Demand-aware source: producer does not emit beyond demand; queue does not grow unboundedly.
4. Unpausable source: bounded buffer grows to capacity and overflows/drops per policy.
5. Stream cancellation: active stream and in-flight gauges decrement; resources are released.
6. Request-channel: metrics for the two directions change independently when slowing each consumer.
7. Large payloads: queued bytes and direct/heap memory reflect data size better than queue depth alone.
8. Multiple streams: metric labels do not create cardinality per stream/client ID.
9. Slow dependency: processing timer and queue age pinpoint the congested downstream service.
10. After load stops: queue depth/bytes return to 0 or baseline; allocator memory may remain pooled without growing indefinitely over multiple cycles.

You can use `StepVerifier` to verify Reactor-layer demand and RSocket client/server integration tests to validate actual stream behavior. When inspecting `REQUEST_N` frames, enable selective protocol logging in test environments; do not rely on `doOnRequest` to assert exact wire frame counts.

## 18. Implementation Checklist

- [ ] Every critical route/interaction has received and processed counters.
- [ ] Demand is measured at an appropriate publisher boundary with its meaning documented.
- [ ] Request-channel has metrics separated by both directions.
- [ ] Queues are bounded and have depth/capacity metrics.
- [ ] Payloads have size limits; queues track bytes as well.
- [ ] Oldest item age or a queue-wait histogram is present.
- [ ] Processing latency tracks p95/p99.
- [ ] Counters exist for overflow/drop/reject/cancel/error.
- [ ] Heap, direct memory, RSS, and GC metrics are collected.
- [ ] Metric labels have low cardinality and contain no IDs/tokens.
- [ ] Alerts are tied to SLO/capacity and do not fire solely on demand == 0.
- [ ] Dashboards distinguish slow producers, slow consumers, and slow networks.
- [ ] Tests cover slow consumers, fast sources, cancellations, and bidirectional channels.

## 19. Conclusion

Monitoring slow consumers requires combining demand, queues, consumer lag, processing latency, and memory. Demand reveals how many payloads the consumer permits the producer to emit; queue depth/bytes show waiting data; oldest item age and processing histograms show latency impact. For request-channel, the two directions must be separated because client and server act as different consumers in each direction.

Instrument at meaningful boundaries, document which publisher or queue each metric reflects, enforce bounded buffers, and watch both heap and direct memory. When congestion signs appear, compare input rate, processed rate, outstanding demand, queue age, and dependency latency before increasing buffers or concurrency. Good observability does more than detect growing queues—it pinpoints the producer, consumer, data direction, and resource creating the bottleneck.
