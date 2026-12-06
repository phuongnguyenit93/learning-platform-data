# Batching, Sampling, and Throttling for Realtime Data Transmission

In a realtime system, a data source can emit thousands of events per second while a client only needs screen updates a few times per second. Sending every single event incurs the overhead of many frames, metadata, callbacks, encode/decode steps, and tiny processing cycles. Batching too many events or throttling too aggressively delays data and risks missing important changes.

Three common techniques to balance cost and latency are:

- **Batching**: combining multiple events into a single payload or processing unit.
- **Sampling**: selecting only a representative subset of data by time, count, or business rule.
- **Throttling / rate control**: limiting how often items are emitted or processed within a time interval.

These techniques serve different goals and can be combined. For example, a telemetry system might batch up to 100 samples or wait 200 ms, then send only the latest state every 250 ms to a dashboard. Meanwhile, threshold-breach alerts must still be sent immediately and must not be dropped by sampling.

## 1. When Should You Optimize a Data Stream?

Suppose a device sends 2,000 measurements per second. Each measurement has only a few fields, yet if every measurement triggers a separate request, the server has to perform routing, decoding, dispatching, and responding 2,000 times. If a dashboard only renders a chart 4 times per second, most intermediate updates add no display value.

Common situations:

- Telemetry, sensors, CPU, memory, or network metrics emitting continuously.
- Price boards or inventory states changing faster than the screen needs to refresh.
- Vehicle or device locations updating multiple times per second.
- High-volume operational logs and events that should be batched before forwarding to analytics services.
- Mobile clients or weak networks unable to consume every source event.

Before optimizing, clarify the goal: reducing message count, reducing bytes transmitted, reducing processing load, bounding latency, or preserving critical events. No single technique optimizes all goals at once.

## 2. Distinguishing Batching, Sampling, and Throttling

| Technique | How It Works | Data Dropped? | Primary Effect |
|---|---|---|---|
| Batching | Groups multiple events into one batch | No, if the batch is kept intact | Reduces send frequency and per-event overhead |
| Sampling | Selects a subset of events or representative values | Possibly | Reduces volume of data to transmit/process |
| Throttling | Limits emission count within a time window | Depends on policy: may drop, keep first, or keep latest | Limits update frequency |
| Aggregation | Computes min/max/avg/count or summary state from many events | Does not keep individual events; keeps summary info | Reduces data while preserving some statistical properties |
| Backpressure | Consumer requests how many elements it can process | Not necessarily; upstream is throttled if supported | Coordinates producer/consumer speeds |

Example: 500 measurements in one second can be grouped into 5 batches of 100 samples each. If a dashboard only needs one point every 250 ms, it can sample the latest state 4 times/second. If the goal is analyzing signal quality, rather than dropping samples, send `min`, `max`, `average`, `count`, and `last` for each window.

## 3. Choosing a Policy by Data Type

Not all realtime data may be reduced. Classify data before applying operators:

| Data Type | Appropriate Strategy | Why |
|---|---|---|
| Current state such as latest temperature or location | Sampling keeping the latest value | Clients usually only need the most recent state |
| Telemetry needing trends | Time-window aggregation | Keeps min/max/avg/count instead of every sample |
| High-volume logs or metrics | Count-and-time batching | Cuts overhead while preserving individual events |
| Mergeable UI updates | Throttling or debounce | Avoids overly frequent re-renders |
| Safety alerts, payments, control commands | No sampling/dropping; use appropriate delivery and acknowledgements | Losing one event can have business consequences |
| Auditable events | Persist durably, then distribute in batches | Original records must not be replaced by representative samples |

A common design separates two streams: the full stream is persisted or forwarded to reliable processing; the sampled/aggregated stream serves dashboards. Never use rate-reduced data as the source for auditing or reconciliation.

## 4. Batching by Count and Time

If you batch only by count, a batch can wait too long during low traffic. If you batch only by time, a batch can hold too many elements during traffic spikes. In practice, both conditions are used together:

- Send when `maxBatchSize` elements are reached.
- Or send when `maxWait` expires, even if the batch is not full.

For example: up to 100 events or 200 ms, whichever comes first triggers the batch. This bounds both batch size and batching wait latency.

### Using Reactor bufferTimeout

`bufferTimeout(maxSize, maxTime)` collects elements into a `List<T>`. A batch is emitted when the max size is reached or the wait time expires:

```java
Flux<List<MetricEvent>> batches = metricSource
    .bufferTimeout(100, Duration.ofMillis(200));
```

If the source emits steadily, batches usually fill before 200 ms elapses. If the source is sparse, the timer ensures small batches still get sent instead of waiting forever. Tune `maxSize` and `maxTime` to payload size, source rate, and latency SLAs.

### Creating a DTO Representing a Batch

Use an explicit schema for a batch rather than sending a contextless `List`:

```java
public record MetricEvent(
    String deviceId,
    long timestamp,
    double value
) {}

public record MetricBatch(
    String batchId,
    String deviceId,
    List<MetricEvent> events
) {}
```

Create batches from the event stream:

```java
Flux<MetricBatch> batches = metricSource
    .bufferTimeout(100, Duration.ofMillis(200))
    .filter(events -> !events.isEmpty())
    .map(events -> new MetricBatch(
        UUID.randomUUID().toString(),
        events.getFirst().deviceId(),
        events
    ));
```

This example uses `List.getFirst()`, which requires Java 21. If the project uses Java 17, replace it with `events.get(0)`. The snippet assumes `metricSource` is already scoped to one device/partition. In practice, only batch events from the same device/tenant/partition together; do not take the device ID from the first element if a batch might contain multiple devices. If you need to batch across multiple partitions, split the stream by key before buffering and cap the number of active partitions.

### Using windowTimeout for Windowed Processing

`windowTimeout(maxSize, maxTime)` creates inner `Flux<T>` windows instead of immediately collecting into `List<T>`. This is useful when you want to process elements in a window with reactive pipelines:

```java
Flux<MetricSummary> summaries = metricSource
    .windowTimeout(100, Duration.ofMillis(200))
    .concatMap(window -> window.collectList()
        .filter(events -> !events.isEmpty())
        .map(this::summarize));
```

`bufferTimeout` is convenient when the service needs a collection; `windowTimeout` fits when applying a pipeline to each window. Whichever operator you use, bound both the element count and byte size of the batch.

The windows of `bufferTimeout`/`windowTimeout` are based on subscription processing time, not aligned to wall-clock boundaries like the top of every minute. If you need buckets aligned to wall clock or event time, compute the bucket key from the timestamp and manage windows at the application layer.

## 5. Bounding Batch Byte Size

Bounding element count does not necessarily bound size. A batch of 100 short IDs differs vastly from 100 JSON payloads containing long text or binary data.

When designing batches, specify:

- `maxBatchSize`: maximum event count.
- `maxBatchBytes`: maximum total encoded size.
- `maxWait`: maximum time an event waits in a batch.
- Size limits for individual events and metadata.
- Policy for oversized events: reject, send individually if valid, or write to durable storage.

For example, if the max inbound payload is 64 KB, do not set the target batch size to exactly 64 KB because of serialization, metadata, and framing overhead. Leave headroom and check encoded size where appropriate. `bufferTimeout` only limits element count and time; it does not bound total bytes automatically.

If an event can be very large, check its size before adding it to a batch. Do not arbitrarily split a payload across multiple events without a reassembly protocol, because the server may not know the original order, integrity, or data boundaries.

## 6. Aggregation: Keeping Information Instead of Every Sample

Sampling discards a portion of events; aggregation computes a representative value for a group of events. For telemetry, useful statistics commonly include:

- `count`: number of samples in the window.
- `min` and `max`: range of variation.
- `average`: mean value.
- `last`: most recent value.
- `sum`: total, suitable for counters or cumulative quantities.

Example summary DTO:

```java
public record MetricSummary(
    String deviceId,
    long windowStart,
    long windowEnd,
    long count,
    double min,
    double max,
    double average,
    double last
) {}
```

Computing the summary for a batch:

```java
MetricSummary summarize(List<MetricEvent> events) {
    double min = events.stream().mapToDouble(MetricEvent::value).min().orElseThrow();
    double max = events.stream().mapToDouble(MetricEvent::value).max().orElseThrow();
    double average = events.stream().mapToDouble(MetricEvent::value).average().orElseThrow();
    MetricEvent last = events.getLast();

    return new MetricSummary(
        last.deviceId(),
        events.getFirst().timestamp(),
        last.timestamp(),
        events.size(),
        min,
        max,
        average,
        last.value()
    );
}
```

This example assumes events are already sorted by timestamp and belong to the same device. If data can arrive late or out of order, explicitly define `windowStart`, `windowEnd` by event time, and a late-event handling policy; do not assume the last element in the list is always the newest chronologically.

Aggregation suits dashboards and trend analysis. If detailed investigation of individual events is needed, persist raw events on a separate stream before aggregating.

## 7. Time-Based Sampling with Reactor

For fast-changing state where clients only need the latest value periodically, `sample(Duration)` is a suitable choice. The operator picks the most recent value in each sampling interval:

```java
Flux<MetricEvent> latestEvery250ms = metricSource
    .sample(Duration.ofMillis(250));
```

For example, if the source emits 50 values within 250 ms, the client receives the latest value of that interval. This fits display state, not events where every emission matters.

If you need to keep the first event in each interval and drop subsequent events for the rest of the window, use `sampleFirst`:

```java
Flux<MetricEvent> firstEvery250ms = metricSource
    .sampleFirst(signal -> Mono.delay(Duration.ofMillis(250)));
```

Two different policies:

| Operator | Retains | Appropriate Use Case |
|---|---|---|
| `sample(Duration)` | Latest value of each interval | Latest state for UI |
| `sampleFirst(...)` | First value, then drops values during the window | Only need to know an occurrence once per interval |

Time-based sampling generally emits fewer elements than the source. It does not guarantee emitting one element per window if no data arrived during that window.

## 8. Throttle, Debounce, and distinctUntilChanged

Rate-reduction operators are often confused:

| Technique | Behavior | Usage Example |
|---|---|---|
| Throttle-first | Lets the first event through, drops subsequent events during the cooldown window | Ignoring repeated rapid button clicks |
| Sample/throttle-last | Periodically emits the latest event | Updating UI state |
| Debounce | Emits an event only when no new events arrive within a quiet window | Waiting for a user to stop typing a search query |
| `distinctUntilChanged` | Drops consecutive unchanged values | Avoiding resending identical state |

Debounce example with `sampleTimeout`:

```java
Flux<String> searchTerms = keyStrokes
    .map(KeyStroke::text)
    .sampleTimeout(term -> Mono.delay(Duration.ofMillis(300)));
```

Each new character starts a timer. If another character arrives before the timer finishes, the previous timer is replaced; only the final value after 300 ms of silence is emitted. Debounce fits search input, but not continuous telemetry because if the source never stops emitting, values may never be emitted.

Example eliminating consecutive duplicate states:

```java
Flux<DeviceState> stateChanges = deviceStateSource
    .distinctUntilChanged();
```

For records, `distinctUntilChanged()` compares using `equals`. It only removes elements identical to the immediately preceding element; it is not a mechanism to deduplicate every event ever seen. If you need protection against resent events after reconnects, use event IDs and a TTL-bounded or durable dedup store, avoiding an unbounded set of IDs in memory.

## 9. Rate Reduction Is Not a Hard Rate Limiter

Several similarly named operators have different effects:

- `sample`/`sampleFirst` select or drop events by time window.
- `limitRate(n)` adjusts how many elements Reactor requests from upstream in prefetch batches; it does not enforce a fixed per-second rate limit.
- `delayElements(d)` inserts time spacing between emitted elements but can increase backlog and latency.
- Token-bucket / sliding-window rate limiters reject or delay requests when a quota in a time window is exceeded.
- RSocket `REQUEST_N` is credit-based flow control for a stream, capping how many payloads the responder may emit per demand; it does not limit new requests per second or payload byte size.

If the requirement is "at most 20 requests/second per user", use a rate limiter keyed by principal/tenant/route. If the requirement is "dashboard receives the latest state 4 times/second", use sampling. If the requirement is "at most 100 events per send", use batching.

## 10. Combining Batching and Sampling Before Sending Over RSocket

A telemetry pipeline can group events into batches and send them over `request-channel`:

```java
Flux<MetricBatch> batches = metricSource
    .bufferTimeout(100, Duration.ofMillis(200))
    .filter(events -> !events.isEmpty())
    .map(events -> new MetricBatch(
        UUID.randomUUID().toString(),
        events.getFirst().deviceId(),
        events
    ));

Flux<BatchAck> acknowledgements = requester
    .route("metrics.ingest")
    .data(batches, MetricBatch.class)
    .retrieveFlux(BatchAck.class);
```

The `metricSource` stream in this example should be scoped to one device/partition before batching. If the source mixes multiple devices, split by key and cap active groups; otherwise a batch might contain events from multiple devices while carrying only the first element's `deviceId`.

The server receives the stream of batches and processes them sequentially to preserve order:

```java
@Controller
public class MetricsController {

    @MessageMapping("metrics.ingest")
    public Flux<BatchAck> ingest(@Payload Flux<MetricBatch> batches) {
        return batches.concatMap(batch -> metricService.store(batch)
            .map(result -> new BatchAck(batch.batchId(), result.acceptedCount())));
    }
}
```

Here, one element of the request-channel is a `MetricBatch`; the responder returns one `BatchAck` per processed batch. `concatMap` ensures the next batch is processed only after the previous batch completes. If higher throughput is needed, `flatMap(..., concurrency)` can be used while accepting that response order may differ from input order.

If a dashboard only needs the latest state, sampling can happen before batching:

```java
Flux<MetricEvent> reduced = metricSource
    .sample(Duration.ofMillis(250));

Flux<MetricBatch> dashboardBatches = reduced
    .bufferTimeout(20, Duration.ofMillis(500))
    .filter(events -> !events.isEmpty())
    .map(this::toMetricBatch);
```

This pipeline suits display data where samples may be dropped. Do not apply it to control commands, alerts, or events requiring full persistence.

## 11. Backpressure and Buffer Limits in RSocket

RSocket uses `REQUEST_N` so the requester grants credit to the responder in `request-stream` and `request-channel`. When the client processes slowly, demand drops and reactive sources can be throttled if they support backpressure.

Credit is counted in RSocket payloads, not events inside a DTO. If one payload is a `MetricBatch` containing 100 events, it consumes one unit of demand; therefore `REQUEST_N` must be combined with limits on event count and total bytes per batch.

However, backpressure does not automatically slow down every data source. A hot publisher such as a sensor callback or event bus can keep emitting even when the subscriber requests no more. In that case, an explicit policy is required:

- Bounded buffer and reject when full.
- Drop old events if only latest state is needed.
- Sample or aggregate before sending.
- Write to a durable broker if events must not be lost.
- Separate critical and best-effort streams so a slow consumer does not block alerts.

Do not use an unbounded buffer to hide a producer rate higher than the consumer rate. Buffers only delay out-of-memory failure; they do not increase actual processing capacity.

## 12. Batch Acknowledgements, Retries, and Deduplication

When sending batches over request-channel, clearly define what an acknowledgement represents:

- `RECEIVED`: the server received the payload.
- `ACCEPTED`: the server accepted it and may process it later.
- `PERSISTED`: the batch was saved durably.
- `PROCESSED`: the events underwent business processing.

Do not reuse a single word like "success" for all these states if callers need to know data durability. If a client retries a batch after a timeout, the server may already have persisted the batch while the acknowledgement was lost. Therefore:

- Attach a unique `batchId` and an `eventId` to each event.
- Store idempotency keys alongside processing results.
- Track which batches have been durably acknowledged.
- Only retry transient errors and use backoff.
- Do not treat sampling as deduplication; the two techniques solve different problems.

For best-effort telemetry, losing a few batches may be acceptable while recording metrics on dropped samples. For business data, use durable queues/outboxes and appropriate acknowledgements.

## 13. Choosing Time Windows and Handling Late Data

Time-based batching must clearly define which clock is used:

- **Processing time**: when the server/client receives and processes the event.
- **Event time**: the timestamp generated by the source, reflecting when the event actually occurred.

`bufferTimeout` and `windowTimeout` operate on pipeline processing time. They do not sort or group by event timestamp. If devices can send late data or clocks are unsynchronized, handle event time at the application layer:

- Attach timestamps and sequence numbers at the source.
- Allow a defined lateness window.
- Re-update buckets if events arrive late within the allowed grace period.
- Record or discard excessively late events per policy.
- Synchronize device clocks if absolute time comparisons are required.

Do not rely on client timestamps for security or absolute ordering if clients are untrusted. For ordering within a single device, monotonically increasing sequence numbers usually make detecting missing or duplicate events easier.

## 14. Testing Batching and Sampling

Test low traffic, high traffic, and abrupt source termination:

1. Emit fewer events than `maxBatchSize` and verify the batch flushes per `maxWait`.
2. Emit rapidly so the batch fills before the timeout and verify size does not exceed the threshold.
3. Complete the source with a partial batch and verify the pipeline's remaining-item flush behavior.
4. Send large events to verify byte limits, not just element-count limits.
5. Verify sampling keeps the first or latest value according to policy.
6. Verify debounce when events keep arriving and when the source goes quiet.
7. Simulate a slow consumer to test `REQUEST_N`, buffers, and overflow.
8. Cancel a request-channel mid-stream and verify resources are released.
9. Retry a batch after a lost acknowledgement and verify idempotency.
10. Feed late or out-of-order events to test the event-time policy.

With Reactor, use `StepVerifier.withVirtualTime(...)` to test time-based operators without waiting in real time. Add load tests to measure throughput, p95/p99 latency, batch size, queue depth, dropped event counts, and heap/direct memory.

## 15. Realtime Stream Design Checklist

- [ ] Classify which events may be sampled/dropped and which must be preserved in full.
- [ ] Choose `maxBatchSize`, `maxBatchBytes`, and `maxWait` per SLA.
- [ ] Only batch events from the same partition/device/tenant when required by contract.
- [ ] Include batch ID, event ID, and sequence numbers if retries or gap/duplicate detection are needed.
- [ ] Choose aggregations retaining required statistics such as min/max/avg/count/last.
- [ ] Use `sample` for latest values; use debounce for input waiting on quiet periods.
- [ ] Do not confuse `limitRate` or `REQUEST_N` with a per-second rate limiter.
- [ ] Bound concurrency and buffers by both element count and total bytes.
- [ ] Define acknowledgement semantics: received, accepted, persisted, or processed.
- [ ] Have policies for event time, late events, and data ordering.
- [ ] Test slow consumers, cancellation, retries, and overflow.
- [ ] Monitor batch size, flush delay, dropped events, queue depth, and latency.

Batching reduces overhead when sending many events; sampling and throttling reduce updates when consumers only need a subset of data; aggregation retains statistical summaries rather than individual samples. Combining these techniques properly with backpressure, bounded buffers, and explicit acknowledgements enables realtime RSocket streams to achieve strong throughput while controlling latency, memory, and data integrity.

## References

- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html)
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/)
- [Spring Framework — RSocketRequester](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [RSocket Protocol — Flow Control and REQUEST_N](https://rsocket.io/about/protocol/)
