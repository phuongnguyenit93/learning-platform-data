# Designing Measurements by Payload Size, Connection Count, and Stream Count

RSocket performance cannot be evaluated by a single requests-per-second number. A system may handle many small requests very well on an already-open connection, yet degrade when payloads grow large, connection count increases rapidly, or many long-lived streams run concurrently.

For measurement results to be meaningful, three independent load dimensions must be controlled:

1. **Payload size:** the number of data and metadata bytes sent in each interaction.
2. **Connection count:** the number of concurrently open TCP/WebSocket connections and RSocket sessions, along with the connection open/close rate.
3. **Stream count:** the number of active interactions, streams per connection, and payloads emitted/received per stream.

These three variables affect different resources. Large payloads increase bandwidth, copying, encode/decode work, and buffer memory. Many connections increase sockets, TLS state, event-loop bookkeeping, and baseline memory. Many streams on a single connection increase state, subscriptions, demand, and multiplexing work. Good measurements vary each variable intentionally first, and only then test realistic combinations.

## 1. Goals of Performance Measurement

An RSocket benchmark needs to answer specific questions:

- How many stable connections can the server maintain?
- How many streams can each connection multiplex before latency rises sharply?
- How do throughput and CPU change when payload size increases from 1 KB to 64 KB?
- How do the performance profiles of request-response and request-stream differ?
- When a consumer is slow, does backpressure reduce throughput or build up a backlog?
- At what point do CPU, heap, direct memory, network, and the event loop saturate?
- Does the maximum throughput still satisfy p95/p99 latency and error rate SLOs?

The goal is not just to find the highest number. You need to find the **operable saturation point**, where the system still keeps latency, errors, and resource usage within acceptable limits.

## 2. Distinguishing Benchmarks, Load Tests, and Capacity Tests

| Test type | Purpose | Example |
|---|---|---|
| Microbenchmark | Measure a small operation in a controlled environment | JSON encode/decode, payload creation, codec |
| Interaction benchmark | Compare the cost of each interaction model | Request-response vs. request-stream |
| Load test | Measure the system under expected load | 500 connections, 2,000 streams |
| Stress test | Increase load until the system crosses thresholds | Increase connections/streams until p99 or errors spike |
| Capacity test | Find the maximum load that still meets SLOs | Sustainable connection and stream count within CPU/memory limits |
| Soak test | Verify stability over a long duration | Hold steady load for several hours to find leaks or drift |
| Spike test | Verify response to bursts | Sudden jump from 100 to 2,000 connections |

Do not use codec microbenchmark results to conclude the server's maximum connection count. A fast encode operation does not prove that transport, scheduler, flow control, and domain handlers can sustain the corresponding load.

## 3. Load Model: Three Primary Variables

Let:

- P be the data payload size in bytes.
- C be the number of open connections.
- S be the number of active streams/interactions.
- S/C be the average number of streams per connection.
- R be the number of payloads emitted or received per second.
- L be the latency of an interaction or a payload.
- B be the observed payload bandwidth.

A workload must describe at least:

~~~text
Workload =
  transport
  + payload size distribution
  + active connection count
  + connection open/close rate
  + active stream count
  + interaction model mix
  + payload rate per stream
  + producer/consumer demand
  + business processing cost
~~~

For example, two workloads with the same 1,000 requests/second can be very different:

- 1,000 request-response interactions, each payload 256 bytes, across 20 connections.
- 100 request-stream interactions, each stream emitting 10 payloads/second, each payload 16 KB, across 5 connections.

The second workload opens fewer new interactions, but transfers more bytes, holds more stream state, and has longer lifetimes.

## 4. Measuring Payload Size: Data and Metadata Separately

Payload size should be measured in bytes, not just in character count or heap object size.

An RSocket payload has data and metadata. Record separately:

- Data bytes: the main content of the request/response.
- Metadata bytes: route, authentication, tracing, or custom metadata.
- Encoded bytes: size after serialization by the codec.
- Wire bytes: total bytes actually sent over the transport, including framing and relevant protocol parts.

These quantities are not identical. For example, a Java DTO might occupy 2 KB on the heap, while its UTF-8 JSON after encoding is 3 KB long. RSocket frames also have their own overhead; WebSocket/TCP can add transport overhead.

### Payload Test Suite

Start with representative tiers, then adjust to the application's actual limits:

| Tier | Data payload | Purpose |
|---|---:|---|
| Tiny | 64–256 B | Metadata, small events, simple commands |
| Small | 1 KB | Typical request/response |
| Medium | 8 KB | DTO with many fields |
| Large | 64 KB | Large content, small batches |
| Very large | 256 KB–1 MB | Limit, memory, and fragmentation testing if supported/configured |

Do not test only a fixed size. Production workloads usually have a distribution, such as 70% 1 KB payloads, 25% 8 KB payloads, and 5% 64 KB payloads. A rare large payload can still dominate p99 latency and memory pressure.

### What to Measure by Payload Size

- Encode duration and decode duration.
- Data bytes and metadata bytes.
- Payload throughput in bytes/second.
- p50/p95/p99 interaction latency by payload tier.
- CPU time and allocation rate.
- Heap/direct memory and GC pauses.
- Error rate from exceeding frame/payload limits.
- Copy count or buffer allocation count if supported by the profiler.

Byte throughput can be estimated by:

\[
B \approx R \times \overline{P}
\]

Where R is the number of payloads per second and average P is the payload byte count. This is payload throughput, excluding protocol/transport overhead, and must be calculated separately for inbound and outbound directions.

### Distribution Matters More Than Average

If most payloads are 1 KB but a small group is 1 MB, the average can hide the cost of the large group. Use a histogram or `DistributionSummary` to observe percentiles, max, and count by low-cardinality route/interaction type tags.

## 5. Measuring Connection Count and Connection Churn

Connection count is the number of TCP/WebSocket/RSocket sessions open at the same time. Separate three metrics:

- **Active connections:** the number of currently existing connections.
- **Connection churn:** the rate of opening and closing connections.
- **Connection setup latency:** the time from starting the connection until RSocket SETUP completes.

A server may hold 10,000 long-lived connections easily yet struggle when 10,000 clients reconnect within a few seconds. Therefore, capacity tests must measure both connection count and open/close rate.

### Connection Scenarios

| Scenario | Objective |
|---|---|
| One connection, increasing streams | Measure multiplexing and stream overhead |
| Many connections, few streams per connection | Measure socket/session overhead |
| Many connections, many streams per connection | Measure combined load |
| Slow ramp-up | Find the stable load-increase limit |
| Connection churn | Measure handshake, TLS, and cleanup |
| Reconnect storm | Measure recovery capability after an outage |
| Idle connections | Measure baseline memory and keepalive |
| Long-lived connections | Detect resource leaks over time |

TCP and WebSocket must be benchmarked separately. WebSocket has an HTTP upgrade handshake and its own framing; TLS/WSS adds encryption overhead. Comparisons are meaningful only when TLS, proxy, codec, and workload configurations are clearly documented.

### Per-Connection Resources

Track alongside connection count:

- File descriptors/socket count.
- Heap and direct/native memory.
- TLS session/context memory if TLS is used.
- Event-loop utilization and pending tasks.
- Socket send/receive buffers.
- Connection setup latency and timeouts.
- Keepalive timeout, disconnect, and reconnect rates.

Do not infer connection capacity from heap alone. Some buffers and network allocations may reside off-heap; observe direct memory and container memory as well.

## 6. Measuring Stream Count and Multiplexing

Stream count is the number of active interactions at a given moment. It differs from connection count and differs from the number of transmitted payloads.

A single connection can carry many concurrent streams. Therefore, measure:

- Total active streams.
- Active streams per connection.
- Stream open rate and completion/cancellation rate.
- Stream lifetime.
- Time to first item.
- Items/second per stream and system-wide.
- Demand/request-N and actual emitted payload count.
- Buffer/queue depth and slow-consumer count.

### Stream Test Matrix

| Connection count | Streams per connection | Total streams |
|---:|---:|---:|
| 1 | 1 | 1 |
| 1 | 10 | 10 |
| 1 | 100 | 100 |
| 10 | 10 | 100 |
| 100 | 10 | 1,000 |
| 100 | 50 | 5,000 |
| 500 | 20 | 10,000 |

These are illustrative test points, not default RSocket limits. Actual limits depend on server, transport, workload, resources, and configuration.

To isolate multiplexing overhead, compare two workloads with the same total stream count:

- 100 connections × 1 stream.
- 1 connection × 100 streams.

The total stream count is identical, while socket count, connection state, and event-loop distribution differ.

## 7. Distinguishing Interaction Count, Stream Count, and Payload Count

The following counts are not interchangeable:

- A request-response typically has one interaction and one response payload.
- A request-stream has one interaction but many response payloads.
- A request-channel has one interaction with many payloads in both directions.
- Fire-and-forget has no response payload for business confirmation.

When benchmarking, record:

| Metric | Unit |
|---|---|
| Interaction rate | interactions/second |
| Stream concurrency | active streams |
| Payload rate | payloads/second |
| Byte throughput | bytes/second |
| Business throughput | completed business operations/second |

For example, a request-stream emitting 500 items/second across 10 streams can produce 5,000 payloads/second while having only 10 active interactions. Looking only at request rate underestimates the actual load.

## 8. How Interaction Models Affect Performance Profiles

Benchmark each interaction model separately before running mixed workloads.

| Interaction | Costs to observe |
|---|---|
| Request-response | Round-trip latency, bidirectional encode/decode, handler duration |
| Fire-and-forget | Inbound throughput, queueing, async processing, and business confirmation |
| Request-stream | Time to first item, items/second, stream lifetime, cancellation |
| Request-channel | Bidirectional throughput, independent demand, buffering, and concurrent processing |

Request-response is usually suitable for measuring round-trip latency. Request-stream needs both time to first item and emission rate measured. Request-channel needs both directions measured separately because producer and consumer can run at different speeds.

With fire-and-forget, when the client finishes the send operation does not prove the server has finished processing. If business throughput is needed, count on the server side after the business operation completes or commits.

## 9. Latency: Measuring the Right Start and End Points

Latency can be measured at multiple boundaries:

- Client-side round-trip latency: from sending the request to receiving the response.
- Server handler latency: from when the handler starts until the result is emitted.
- Setup latency: time to open a connection and complete SETUP.
- Time to first item: time from opening a stream to the first payload.
- Inter-arrival time: interval between consecutive payloads.
- Stream lifetime: from when the interaction starts to complete/error/cancel.
- Business latency: from receiving the command until the business transaction commits.

Do not mix different latency types in the same metric. When measured from the client, latency can include network, queue, server, response network, and scheduler time. When measured inside the handler, latency does not include the full round trip.

### Use Percentiles Instead of Only Average

Report:

- p50: median experience.
- p90/p95: majority of requests.
- p99/p99.9: tail latency.
- max: slowest case in the measurement window.
- error/timeout rate: fraction of requests failing to complete per contract.

A low average can still accompany a very high p99. Tail latency typically climbs when connections, streams, queues, or dependencies approach saturation.

## 10. Throughput and Load Limits

Throughput must carry a unit:

- Requests/second.
- Interactions/second.
- Payloads/second.
- MB/second.
- Business operations/second.

Do not compare 10,000 payloads/second against 10,000 requests/second if each request-stream emits many payloads.

A system can increase throughput as concurrency is added, but beyond a certain point latency and error rate rise rapidly. That is the saturation region. Capacity should be chosen before this point, leaving headroom for bursts, failovers, and reconnects.

### Using Little's Law to Estimate Concurrency

For a stable system, the approximate relationship is:

\[
L = \lambda W
\]

Where:

- L is the average number of in-flight interactions.
- λ is the completed throughput per second.
- W is the average latency in seconds.

For example, a system completing 2,000 requests/second with an average latency of 50 ms:

\[
L = 2000 \times 0.05 = 100
\]

There are approximately 100 in-flight requests on average. This is a steady-state estimate, not a maximum stream limit and not a replacement for actual measurement.

## 11. Resource Metrics to Measure Concurrently

A benchmark that records only throughput and latency cannot explain why the system degrades. Collect concurrently:

| Resource | Metrics |
|---|---|
| CPU | Process/container CPU, CPU throttling |
| Heap | Used/committed heap, allocation rate |
| GC | Pause duration, frequency, promotion |
| Native/direct memory | Direct buffer usage, process RSS |
| Network | Bytes in/out, packet rate, retransmits, socket errors |
| Event loop | Busy time, pending tasks, blocked thread detection |
| Scheduler | Active workers, queue depth, rejected tasks |
| Database | Pool active/idle, wait time, query latency |
| Downstream | Request rate, latency, timeout/error |
| Reactor | Queue/buffer, dropped signals, cancellation |

Do not measure only on the server. The load generator can become the bottleneck before the server due to CPU, sockets, NIC, or ephemeral port limits. Use multiple load-generator machines if needed and check their resources.

## 12. Designing the Workload Matrix

Do not run every combination of payload size × connections × streams × interaction type × transport right from the start. The number of combinations explodes quickly.

It can be divided into three phases:

**Phase A – Isolate each variable**

| Test | Payload | Connections | Streams |
|---|---|---:|---:|
| P1 | 256 B | 1 | 1 |
| P2 | 1 KB | 1 | 1 |
| P3 | 8 KB | 1 | 1 |
| P4 | 64 KB | 1 | 1 |
| C1 | 1 KB | 10 | 1 |
| C2 | 1 KB | 100 | 1 |
| C3 | 1 KB | 500 | 1 |
| S1 | 1 KB | 1 | 10 |
| S2 | 1 KB | 1 | 100 |
| S3 | 1 KB | 10 | 100 |

**Phase B – Realistic combinations**

Select a few profiles based on production traffic, for example:

- Many small connections, few streams per connection.
- Few connections, many multiplexed streams.
- Mixed payloads and predominantly request-response.
- Long-lived request-stream, steady payload rate.
- Bidirectional request-channel with a slow consumer.

**Phase C – Boundaries and recovery**

- Payloads near configured limits.
- Connection count near capacity.
- Stream count near saturation.
- Burst/reconnect storm.
- Slow consumers and cancellation.
- Server restart or slow downstream.

## 13. Phases of a Benchmark Run

A measurement run should have predefined phases:

~~~mermaid
flowchart LR
    A[Baseline] --> B[Warm-up]
    B --> C[Ramp-up]
    C --> D[Steady-state]
    D --> E[Spike / Stress]
    E --> F[Recovery]
    F --> G[Soak]
    G --> H[Report]
~~~

| Phase | Goal | Execution |
|---|---|---|
| Baseline | Establish initial state | No load or very low load |
| Warm-up | Stabilize JVM/JIT/caches | Run representative load without taking primary measurements |
| Ramp-up | Increase load in a controlled manner | Increase connections/streams in steps |
| Steady-state | Measure sustained capability | Hold fixed load for a sufficiently long window |
| Spike/stress | Determine high-load behavior | Increase rapidly or exceed expected capacity |
| Recovery | Measure ability to return to normal | Reduce load, observe queues and resources |
| Soak | Find leaks and degradation over time | Hold representative load over a long period |
| Report | Summarize results | Record environment, config, percentiles, and limits |

Warm-up is critical for the JVM because JIT compilation, class loading, connection pools, and caches can make initial runs slower. Do not treat warm-up measurements as the performance baseline.

## 14. Open-Loop and Closed-Loop Load Generation

The two load-generation approaches yield different results:

- **Closed-loop:** the client sends a new request after the previous one completes. When the server slows down, the request generation rate automatically drops.
- **Open-loop:** the client emits requests at a predetermined arrival rate, independent of response time. When the server slows down, backlogs and latency show up more clearly.

Closed-loop is easy to use but can hide overload because the generator slows itself down. Open-loop is appropriate when verifying the system under a fixed arrival rate, but it must have a backlog limit and handling for when the generator cannot keep up.

Use both if production traffic has both interactive users and event producers emitting at a fixed rate. Clearly state the model in the report to compare properly.

## 15. Keeping the Workload Stable and Avoiding Coordinated Omission

Coordinated omission occurs when a load generator only measures the next request after the previous request finishes. When the server is slow, the generator sends fewer requests and omits the intervals during which requests should have been sent. Reported latency can look better than reality.

To reduce bias:

- For open-loop, schedule requests by independent arrival time.
- Record both scheduled time and actual send time.
- Report client-side queueing delay if the generator falls behind.
- Use a histogram capable of recording latency according to the appropriate workload model.
- Do not exclude timeouts or incomplete requests when aggregating.
- Check the load generator's CPU/network.

If the generator cannot maintain the configured arrival rate, the benchmark no longer represents the intended workload.

## 16. Measuring Payloads with Real Codecs

Test payloads must use the same serializer, MIME type, and schema as the production application. If production uses JSON while the benchmark sends raw byte arrays, the results only measure byte-array transport, not JSON encode/decode cost.

Factors to keep fixed:

- Codec and version.
- Data MIME type and metadata MIME type.
- Serialized size.
- Whether compression is enabled.
- Schema and object nesting depth.
- Field count, collection length, and Unicode strings.
- Ratio of valid/error payloads.
- Payload fragmentation or frame size if configuration applies.

Example of measuring JSON size before sending:

~~~java
byte[] encoded = objectMapper.writeValueAsBytes(request);
payloadSizeSummary.record(encoded.length);
~~~

This snippet only tells you the JSON size produced by `ObjectMapper`. If the RSocket requester uses a different codec or `ObjectMapper`, the actual byte count may differ. To measure wire payload, instrument at the codec/frame boundary or use transport-level captures/metrics as appropriate.

## 17. Example of Recording Timer and DistributionSummary

A metrics class can record latency and payload size:

~~~java
@Component
public class RSocketPerformanceMetrics {

    private final MeterRegistry registry;
    private final Timer interactionTimer;
    private final DistributionSummary payloadBytes;

    public RSocketPerformanceMetrics(MeterRegistry registry) {
        this.registry = registry;
        this.interactionTimer = Timer.builder(
                "rsocket.benchmark.interaction.duration")
            .description("RSocket interaction duration")
            .tag("route", "benchmark.echo")
            .register(registry);

        this.payloadBytes = DistributionSummary.builder(
                "rsocket.benchmark.payload.bytes")
            .baseUnit("bytes")
            .description("Encoded data payload size")
            .register(registry);
    }

    public <T> Mono<T> measure(
            Mono<T> operation,
            int encodedPayloadBytes) {

        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);

            payloadBytes.record(encodedPayloadBytes);

            return operation.doFinally(signal ->
                sample.stop(interactionTimer));
        });
    }
}
~~~

This example measures duration from when subscription starts to the terminal signal. If you need to separate success/error/cancel, use an `outcome` tag with a fixed value set and register corresponding `Timer` instances. Do not add `requestId`, `connectionId`, or `streamId` as metric tags because cardinality grows with every interaction.

## 18. Creating Multiple Streams on One RSocket Connection

With Spring `RSocketRequester`, a single requester can be reused to open multiple interactions over an established connection. `flatMap` with concurrency can be used to create multiple concurrent streams:

~~~java
Flux<BenchEvent> runConcurrentStreams(
        RSocketRequester requester,
        int streamCount,
        int itemsPerStream) {

    return Flux.range(0, streamCount)
        .flatMap(streamIndex ->
            requester
                .route("benchmark.stream")
                .data(new BenchStreamRequest(
                    streamIndex,
                    itemsPerStream))
                .retrieveFlux(BenchEvent.class)
                .take(itemsPerStream),
            streamCount
        );
}
~~~

This snippet illustrates multiplexing multiple request-streams on a single requester. `streamCount` is the number of streams created; `flatMap` concurrency limits how many inner publishers are subscribed concurrently. If each stream completes after `itemsPerStream` elements, total test duration also depends on producer and consumer speeds.

To test multiple connections, create multiple independent clients/requesters and distribute streams across them. Do not increase requester count by creating a new one per payload if the goal is to measure multiplexing over long-lived connections.

## 19. Measuring Bidirectional Request-Channel

Request-channel requires measuring inbound and outbound separately:

- Request items/second from client to server.
- Response items/second from server to client.
- Demand in each direction.
- Command processing time.
- Response latency and queueing.
- Buffered item count when one side is slow.

Do not combine bidirectional bytes into a single total if you need to identify the bottleneck. For example, the client sends 1 KB commands while the server returns 64 KB snapshots; outbound bandwidth may be the limit.

A good channel workload should cover at least three situations:

1. Both sides have roughly equal speed.
2. Client sends fast, server processes slowly.
3. Server emits responses fast, client consumes slowly.

When one side is slow, check demand, bounded buffers, cancellation, and resource usage. Backpressure throttles element counts via demand, but does not limit the byte size of a single payload.

## 20. Measuring Combined Load with Business Processing

A benchmark that only echoes payloads measures transport and codec, but does not reflect business cost. There should be at least two groups:

- **Transport/codec benchmark:** handlers return or trivially transform payloads to measure RSocket and codec overhead.
- **Business benchmark:** handlers call services/databases/downstreams like production to measure end-to-end capacity.

Do not mix results from the two groups. If a business benchmark depends on a database, document the connection pool, dataset, cache state, and query plan. If using a mock downstream, clearly mark it as a synthetic workload.

## 21. Identifying the Saturation Point

The saturation point usually appears when one or more resources approach their limit:

- CPU near 100% or experiencing container throttling.
- Heap/direct memory climbing continuously.
- GC pauses and allocation rate rising.
- Event loop having pending tasks or becoming blocked.
- Queue depth increasing even though throughput stops increasing.
- p95/p99 latency rising rapidly.
- Timeouts, resets, or rejected executions increasing.
- Completed throughput no longer growing as connections/streams are added.

Do not simply pick the point with the highest throughput. Choose a load level that still maintains SLOs, preserves headroom, and recovers from bursts.

### Headroom

If measured capacity at the SLO threshold is 10,000 interactions/second, do not default production to always run at 10,000. Reserve headroom for bursts, deploys, node failures, and reconnect storms. The exact headroom depends on traffic variance and system availability targets.

## 22. Comparing TCP and WebSocket

To compare transports:

- Use the same payload distribution.
- Use the same connection and stream counts.
- Use the same interaction mix.
- Use the same codec and business handler.
- Keep TLS/WSS and proxy topology fixed.
- Run equivalent warm-up and steady-state phases.
- Measure both client and server.

WebSocket has an HTTP upgrade handshake and framing; TCP transport has a different connection lifecycle. Comparing WSS against unencrypted TCP yields results that do not accurately reflect security and production deployment trade-offs.

Record setup latency and steady-state latency separately. Large handshake costs can be obscured if measuring only requests over already-open connections.

## 23. Reporting Benchmark Results

A report can follow this structure:

~~~text
Environment:
  application version:
  JDK / JVM:
  Spring Framework / RSocket version:
  transport: TCP | WebSocket | WSS
  TLS: enabled | disabled
  codec / MIME type:
  server CPU / memory:
  client generator nodes:

Workload:
  payload distribution:
  data bytes / metadata bytes:
  active connections:
  connection open rate:
  active streams:
  streams per connection:
  interaction mix:
  arrival rate:
  duration:

Results:
  interactions per second:
  payloads per second:
  business operations per second:
  payload MB/s in/out:
  p50 / p95 / p99 latency:
  time to first item:
  error / timeout / cancel rate:
  CPU / heap / direct memory:
  network throughput:
  queue depth / consumer lag:

Conclusion:
  saturation point:
  limiting resource:
  safe operating range:
  headroom:
  known limitations:
~~~

The report must include both configuration and workload. A figure such as "RSocket achieved 50,000 requests/second" is meaningless without knowing payload size, connection count, stream count, interaction type, TLS, latency, and hardware.

## 24. Pre-Benchmark Checklist

- Objective defined: latency, throughput, capacity, or soak.
- Payload distribution recorded in bytes.
- Data size and metadata size separated.
- Codec, MIME type, and transport fixed.
- Connection count and connection churn defined.
- Total stream count and streams per connection defined.
- Interaction model mix defined.
- Payload rate and byte throughput measured.
- Warm-up, ramp-up, and steady-state configured.
- Open-loop or closed-loop selected and documented.
- Load generator is not the bottleneck.
- CPU, heap, direct memory, GC, and network collected.
- p50/p95/p99, error rate, and cancellations measured.
- SLOs and saturation point identified.
- Benchmark repeated to verify stability.

## 25. Conclusion

Designing RSocket performance measurements requires separating payload size, connection count, and stream count because each variable stresses a different set of resources. Payloads affect bandwidth, codecs, and memory; connections affect sockets, handshakes, and session state; streams affect multiplexing, demand, buffers, and concurrency.

Measure each variable in isolation first, then run combined workloads modeled on production traffic. Combine latency percentiles, throughput, error rate, CPU, heap/direct memory, network, and queue depth to locate the saturation point. A repeatable benchmark must specify transport, codec, payload distribution, connection count, stream count, interaction mix, and load-generation model.

The valuable outcome is not the largest throughput number, but the load region where the system remains stable, meets its SLOs, and keeps enough headroom to recover when traffic spikes or a component fails.

References:
- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [Spring Framework Reference – RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Project Reactor Reference](https://projectreactor.io/docs/core/release/reference/)
- [Micrometer Reference](https://docs.micrometer.io/micrometer/reference/)
- [OpenJDK JMH](https://openjdk.org/projects/code-tools/jmh/)
