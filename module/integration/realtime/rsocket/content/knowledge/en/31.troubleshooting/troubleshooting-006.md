# Buffer Growth When Receivers Are Slow or Sources Ignore Demand

In a reactive pipeline, buffers commonly grow when data enters faster than downstream can process it. This situation can occur in RSocket request-streams, broker event streams, legacy library callbacks, or operators backed by asynchronous queues.

Two root causes must be distinguished:

- **Slow consumer:** the source honors Reactive Streams, yet the subscriber requests or processes data slowly. Demand/backpressure can slow the source down; however, asynchronous boundaries may still hold a prefetched batch of items.
- **Producer ignoring demand or unable to pause:** hot sources, callbacks, or external APIs continue emitting even when downstream has no demand. Data must be buffered, dropped, coalesced, or rejected under an explicit policy.

Backpressure does not make an infinite data stream disappear nor does it increase consumer capacity. If the producer's average rate permanently exceeds the consumption rate, an unbounded queue merely delays running out of memory. Locate the exact boundary accumulating data, measure ingress/egress rates, and enforce a bounded policy.

## 1. Understand Demand and Queues in Reactive Streams

In Reactive Streams, a subscriber sends request(n) to declare how many items it can accept. A compliant Publisher must not emit more items than total demand received. Once the subscriber finishes processing an item, it can request more.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant O as Reactive operator
    participant P as Publisher
    C->>O: request(2)
    O->>P: request(prefetch)
    P-->>O: onNext(A)
    P-->>O: onNext(B)
    Note over O: Hold requested items in queue if downstream has not pulled them
    O-->>C: onNext(A)
    O-->>C: onNext(B)
    C->>O: request(2)
    O->>P: request more
~~~

Operators may pre-request a batch of items to keep the pipeline fed smoothly. For example, publishOn switches signals to another scheduler using a queue at the thread boundary; flatMap can run multiple inner publishers concurrently and prefetch from each inner publisher.

Therefore, even when every Publisher honors demand, items can still sit in queues. What needs investigation is whether those queues are bounded, whether they drain over time, and whether they grow continuously under steady load.

## 2. Distinguish Slow Consumers from Demand-Violating Producers

Not every growing queue indicates a protocol violation. Identify what kind of source is emitting:

| Source type | Behavior | Primary handling |
|---|---|---|
| Reactive demand-compliant Publisher | Emits only within requested count | Check processing speed, prefetch, and operator queues |
| Hot source | Emits on external events without waiting for subscribers | Bounded buffer, drop, latest, or adapter-level throttling |
| Imperative callback API | Invokes callbacks regardless of downstream demand | Bridge callbacks via a bounded queue or pause/resume mechanism |
| Non-compliant Reactive Streams Publisher | Emits beyond demand | Fix source; if out of your control, isolate and guard at the adapter |
| Multiple subscribers sharing a source | Subscribers run at different speeds | Choose multicast semantics and slow-subscriber policies |

A producer emitting at a fixed rate is not necessarily violating Reactive Streams. It violates the contract only if it implements Publisher and emits onNext beyond demand. If the producer is an external non-reactive source such as a callback or UDP feed, the gap is that the adapter has not wrapped it into a backpressure-aware Publisher.

## 3. Signs of Growing Buffers

Common indicators:

- Heap or direct memory climbs over time while active request count remains flat.
- p95/p99 latency creeps upward while completion throughput stays flat.
- Queue depth rises continuously or fails to drain after input load drops.
- Consumer experiences high CPU, blocking I/O, or slow downstream service calls.
- Overflow errors appear when using bounded buffers.
- When clients cancel streams, server-side listeners or tasks keep running.
- One slow subscriber drags down other subscribers due to an unsuitable multicast policy.

Do not watch total heap alone. A queue can hold references to large payloads, Netty buffers, or deep object graphs. Counting elements is insufficient; track estimated bytes and payload sizes as well.

## 4. Trace Queue-Creating Boundaries

Read the pipeline from source to subscriber and mark every place where items can accumulate:

~~~mermaid
flowchart TD
    SRC[Source / callback / broker]
    A[map / filter]
    B[publishOn queue]
    C[flatMap inner queues]
    D[onBackpressureBuffer]
    E[serialize / transport]
    F[RSocket client demand]
    G[UI or downstream consumer]
    SRC --> A --> B --> C --> D --> E --> F --> G
    B -.-> Q1[Prefetch queue]
    C -.-> Q2[Concurrent inner queues]
    D -.-> Q3[Explicit buffer]
~~~

Diagnostic questions:

1. Which operator or adapter owns the first queue that grows?
2. Does the source receive request(n) and honor that count?
3. Is downstream requesting slowly or has it stopped requesting?
4. Are there blocking calls inside map, doOnNext, or callbacks?
5. Are publishOn, flatMap, buffer, cache, replay, or collectList retaining data?
6. When the subscription cancels, do upstream sources and resources stop?

Do not slap onBackpressureBuffer() onto the end of a pipeline before knowing where data is backing up. Adding another queue can mask the cause and accelerate memory exhaustion.

## 5. Measure Ingress Rate, Egress Rate, and Demand

A straightforward diagnostic step is counting items at key boundaries:

~~~java
Flux<ProcessedOrderEvent> monitored = source
    .doOnRequest(n ->
        metrics.recordRequested(n)
    )
    .doOnNext(event ->
        metrics.incrementReceived()
    )
    .publishOn(Schedulers.parallel(), 32)
    .concatMap(event ->
        orderProcessor.process(event)
            .doOnSuccess(result -> metrics.incrementProcessed())
    );
~~~

This example assumes orderProcessor.process returns Mono<ProcessedOrderEvent>. recordRequested captures demand passing the doOnRequest point; since publishOn requests by prefetch, this is not necessarily the UI/client's original demand. That function should handle Long.MAX_VALUE as unbounded demand rather than adding it to a regular counter. The received counter increments as events leave the source, whereas processed increments only once business work completes.

Useful metrics:

| Metric | Interpretation |
|---|---|
| events received/s | Rate of incoming data |
| events processed/s | Rate of completed processing |
| queue depth | Number of waiting items |
| estimated queued bytes | Payload volume currently retained |
| outstanding demand | Requested but not yet received items |
| dropped events | Count of discarded items |
| overflow count | Number of times buffer capacity was exceeded |
| processing duration | Processing latency per item |
| active subscriptions | Count of live streams |
| cancelled subscriptions | Count of cancelled streams |

If ingress rate consistently exceeds egress rate, queues will grow. If average rates match yet short bursts occur, a finite buffer can absorb the burst. That is the difference between temporary bursts and sustained capacity imbalance.

You can estimate time until a buffer fills:

\[
T_{\text{full}} \approx \frac{C - Q_0}{R_{\text{in}} - R_{\text{out}}}
\]

Where C is item capacity, Q0 is current queued items, Rin is ingress rate, and Rout is egress rate. This formula only makes sense when Rin exceeds Rout and rates are fairly steady. For example, if a queue has 400 slots left and the producer outpaces the consumer by 200 events/second, the queue fills in roughly 2 seconds. With variable payload sizes, calculate a byte budget instead of counting events alone.

## 6. Inspect Operators with Prefetch

### publishOn

publishOn shifts downstream operators onto another scheduler. It needs a queue to hand off signals across threads. You can specify prefetch explicitly rather than relying on defaults:

~~~java
Flux<OrderEvent> events = source
    .publishOn(Schedulers.parallel(), 32)
    .map(this::transform);
~~~

Smaller prefetch reduces the number of pre-buffered items at that boundary, though it can reduce throughput if fast consumers wait frequently for replenishments. Tune the value through benchmarking while watching queue depth, latency, and CPU.

### flatMap

flatMap runs multiple inner publishers concurrently. Both concurrency and prefetch affect total items in flight or queued:

~~~java
Flux<PaymentResult> results = commands.flatMap(
    command -> paymentService.process(command),
    8,
    16
);
~~~

This example caps active inner publishers at 8 with a prefetch of 16 items per inner publisher. This is not a byte cap; if individual items are large, memory consumption can still be substantial. If ordering must be preserved, consider concatMap or another sequential strategy.

### Operators Retaining Large Amounts of Data

Operators such as collectList, cache, replay, buffer, or window retain data by design. On unbounded streams, collectList() never completes until the source finishes and can grow without bound. Never use full-history operators on long-lived streams without explicit bounds or retention policies.

## 7. Bound Buffers Instead of Using Unbounded Queues

Parameterless onBackpressureBuffer() can retain data waiting for downstream without a practical application limit. If a source keeps emitting while the consumer lags, the queue can exhaust memory.

Use a bounded buffer and define explicit behavior when full:

~~~java
Flux<OrderEvent> buffered = hotSource
    .onBackpressureBuffer(
        512,
        droppedOrOverflowed -> metrics.incrementBufferOverflow()
    );
~~~

The size-bounded overload in this example emits an overflow error when the buffer exceeds capacity; the callback records the overflowing element. Verify the exact overload and behavior for your Reactor version. When the buffer fills, handle the error at the appropriate layer and surface metrics/alerts.

Bounding by item count does not bound memory when payload sizes vary. For large or variable payloads, cap message size, estimate retained bytes, and enforce limits at the adapter or in a byte-budgeted queue.

Finite buffers absorb brief bursts. They cannot fix a producer that is permanently faster than its consumer.

## 8. Choose a Policy for Slow Consumers

No single overflow strategy fits every data type. Decide whether data may be dropped and whether consumers need full history or only the latest state.

| Strategy | Reactor operator / approach | When appropriate | Trade-off |
|---|---|---|---|
| Keep all items within a limit | onBackpressureBuffer(maxSize, ...) | Short bursts, zero loss allowed within cap | Overflow must be handled; full buffer errors the stream |
| Drop newest when no demand | onBackpressureDrop(...) | Telemetry or droppable updates | Loses new data |
| Keep only latest item | onBackpressureLatest() | Snapshots, current state values | Drops intermediate states |
| Slow down producer | Propagate demand or pause/resume source | Producer supports throttling | Can slow the entire pipeline |
| Persist then read by cursor | Durable broker/log/database | Replay needed without holding all in RAM | Higher complexity and I/O |
| Reject early | Overflow/error or ingress rejection | System needs explicit load limits | Caller must retry or handle error |

Example dropping items when downstream is unready:

~~~java
Flux<MetricEvent> metricsStream = hotMetrics
    .onBackpressureDrop(event ->
        metrics.incrementDropped()
    );
~~~

Example keeping only the latest snapshot:

~~~java
Flux<AccountSnapshot> latestSnapshot = hotSnapshots
    .onBackpressureLatest();
~~~

Never use drop or latest for payment commands, inventory updates, or audit events if business requirements prohibit data loss. For data that must never be lost, use producer flow control or durable storage instead of hoping RAM suffices.

## 9. Handle Hot Sources or Callbacks Without Backpressure

A callback API can invoke listeners at any time regardless of subscriber demand. When bridging such sources into Reactor, establish a bounded boundary and inspect emit outcomes.

Example using a unicast sink backed by a bounded queue:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;

public final class EventBridge {

    private final Sinks.Many<OrderEvent> sink =
        Sinks.many().unicast()
            .onBackpressureBuffer(new ArrayBlockingQueue<>(256));

    public Flux<OrderEvent> events() {
        return sink.asFlux();
    }

    public void onExternalEvent(OrderEvent event) {
        Sinks.EmitResult result = sink.tryEmitNext(event);

        if (result.isFailure()) {
            handleEmitFailure(result, event);
        }
    }

    private void handleEmitFailure(
        Sinks.EmitResult result,
        OrderEvent event
    ) {
        // Record metrics and apply reject, retry, or drop policy.
    }
}
~~~

A unicast sink allows only one subscriber. ArrayBlockingQueue caps how many events are buffered. When the queue fills, tryEmitNext can return FAIL_OVERFLOW; the producer adapter must inspect and handle that outcome. Outcomes like FAIL_ZERO_SUBSCRIBER, FAIL_CANCELLED, FAIL_TERMINATED, or FAIL_NON_SERIALIZED must also be classified by scenario. In particular, if multiple callback threads emit concurrently, serialize emissions or handle FAIL_NON_SERIALIZED with a bounded retry policy. Never ignore EmitResult, or data may vanish without metrics or logs.

If the callback source supports pause/resume, wire queue depth to the source's throttling API: pause at a high-water mark and resume at a low-water mark. If the source cannot pause, choose between dropping, rejecting, persisting, or controlled failure.

For multiple subscribers, select an appropriate multicast sink and determine how a slow subscriber affects others. Do not mechanically swap unicast for multicast, because buffering and late-subscriber semantics differ.

## 10. Distinguish Application Queues from RSocket Flow Control

RSocket request-stream and request-channel propagate demand across the wire via REQUEST_N. When a subscriber asks for more data, the sender may continue emitting within that demand. When the subscriber cancels the stream, CANCEL ends the interaction.

This does not mean TCP/WebSocket transports know when the application finishes processing a payload. TCP flow control paces bytes between sockets; RSocket demand paces payloads between RSocket peers; application queues can exist before or after both layers.

~~~mermaid
flowchart TD
    P[Producer in service]
    Q[Server queue/operators]
    RS[RSocket stream]
    NET[TCP or WebSocket transport]
    CQ[Client queue]
    C[Consumer/UI]
    P --> Q --> RS --> NET --> CQ --> C
    C -. REQUEST_N .-> RS
    C -. CANCEL .-> RS
~~~

If a client receives payloads quickly yet renders UI slowly, the client may have pre-requested too many items. Inspect subscriber demand, client prefetch, and application-level queues. If server queues grow, inspect demand received from the peer and server-side operators. If client queues grow, inspect client processing speed and how many items the client requested.

In Spring RSocket, a Flux returned from `@MessageMapping` is wired to the interaction's demand. Avoid calling subscribe() inside handlers, as detached subscriptions lose RSocket request cancellation and demand propagation.

## 11. Handle Multiple Subscribers Running at Different Speeds

A multicast stream may serve multiple subscribers, with one fast and one slow. Choose an explicit policy:

- All subscribers must receive every event: a slow subscriber can raise buffering or throttle the shared publisher.
- Independent subscribers: each subscriber gets its own queue and cap; total memory must be budgeted across subscriber count.
- Subscribers only need the latest snapshot: use latest/coalescing semantics.
- Subscribers may drop events: drop per subscriber and track per-subscriber metrics.

Never let one slow subscriber hold an unbounded queue for the whole group. For large fan-outs, budget memory as subscriber count × queue capacity × payload size, and enforce connection or subscriber limits.

When one subscriber cancels, check whether the shared source still has other subscribers. Close upstream only when no consumers remain according to an explicit ownership policy such as ref-counting or a connection manager.

## 12. Throttle Producers with High-Water and Low-Water Marks

For sources supporting pause/resume, use two thresholds to avoid rapid oscillation:

- **High-water mark:** when queue depth reaches this threshold, ask the producer to pause.
- **Low-water mark:** when queue depth drops to this lower threshold, allow the producer to resume.

~~~java
if (queueDepth >= HIGH_WATER_MARK && producer.isRunning()) {
    producer.pause();
}

if (queueDepth <= LOW_WATER_MARK && producer.isPaused()) {
    producer.resume();
}
~~~

This snippet is pseudocode since pause/resume APIs depend on the broker or external source. Set the low-water mark below the high-water mark to introduce hysteresis. When pausing, account for in-flight data or callbacks already queued but not yet executed.

If a source lacks pause/resume, throttle at ingress using semaphores, concurrency caps, rate limits, or overload errors. Signal back to producers when the system cannot accept more work rather than silently growing queues.

## 13. Use Concurrency Limits and Batching

A slow consumer can be overwhelmed by excessive parallel tasks. Limiting concurrency is often more effective than increasing prefetch:

~~~java
Flux<PaymentResult> results = paymentCommands
    .flatMap(
        command -> paymentService.process(command),
        8,
        1
    );
~~~

Here at most 8 commands run concurrently, each inner publisher prefetching 1 item. Real values should reflect downstream database/service capacity and ordering requirements. If strict ordering matters, consider concatMap.

If the consumer can process in batches, collect bounded batches:

~~~java
import java.time.Duration;
import java.util.List;

Flux<List<OrderEvent>> batches = events.bufferTimeout(
    100,
    Duration.ofMillis(50)
);
~~~

Batching cuts per-item consumer overhead, yet increases latency for the first item in a batch and holds multiple items in memory simultaneously. Set both item-count and time limits, and factor in byte size if payloads are large.

## 14. Test Non-Compliant Sources with TestPublisher

Reactor's TestPublisher has a non-compliant mode to intentionally simulate publishers that violate Reactive Streams. For example, REQUEST_OVERFLOW lets the source emit onNext beyond demand:

~~~java
import reactor.test.StepVerifier;
import reactor.test.publisher.TestPublisher;

TestPublisher<Integer> source =
    TestPublisher.createNoncompliant(
        TestPublisher.Violation.REQUEST_OVERFLOW
    );

StepVerifier.create(source.flux(), 0)
    .then(() -> source.next(1))
    .expectNext(1)
    .thenCancel()
    .verify();
~~~

This is a defensive test showing how a violating source can push data even when the subscriber has not requested anything. Do not use non-compliant TestPublishers for normal business tests. In production, prefer fixing the publisher or isolating external sources with bounded, overflow-checked adapters.

## 15. Diagnose by Symptom

| Symptom | Likely cause to check | Action |
|---|---|---|
| Queue climbs steadily under steady load | Producer rate exceeds consumer rate | Reduce ingress rate, scale processing, or persist |
| Queue grows after publishOn | Slow downstream scheduler or excessive prefetch | Measure processing latency and try smaller prefetch |
| Queue grows with inner publisher count | High flatMap concurrency/prefetch | Cap concurrency and prefetch |
| Heap climbs on long-running streams | Unbounded buffer, collectList, cache, or replay | Enforce capacity/retention and audit object retention |
| One slow client slows the whole group | Multicast policy paced to slowest subscriber | Isolate per-subscriber queues/policies or use latest/drop |
| Overflow on broker/callback bursts | Adapter lacks bounded queue or pause/resume | Bound queue and handle emit failures |
| Queue keeps growing after CANCEL | Detached subscription or missing cleanup | Compose pipeline; verify cancellation and resource cleanup |
| Low CPU yet high latency | Queueing or slow external dependency | Measure queue wait time and downstream latency |
| High CPU and flat throughput | Excessive concurrency, context switching, or serialization | Profile CPU and lower concurrency/prefetch |

## 16. Incident Troubleshooting Workflow

When detecting growing queues or memory, proceed in order:

1. Record timestamp, route, stream count, ingress/egress event rates, and payload sizes.
2. Locate whether the queue lives in an operator, adapter, broker client, RSocket peer, or UI.
3. Inspect demand and request patterns; confirm whether the source honors demand.
4. Measure processing time, queue wait time, CPU, heap/direct memory, and GC.
5. Audit operators with prefetch, buffering, replay, or high concurrency.
6. If the source is a callback/hot source, add a bounded queue and handle overflow.
7. Choose buffer, drop, latest, pause/resume, persist, or reject per data guarantees.
8. Verify cancellation and cleanup when clients disconnect.
9. Retest with short bursts and sustained load to distinguish burst absorption from chronic imbalance.

Do not resolve the incident by increasing heap size before understanding ingress/egress rates. Larger heaps delay OOM, lengthen GC pauses, and leave unbounded queues unfixed.

## 17. Test Limits and Overflow

Tests should verify both normal behavior and full-buffer behavior. For hot sources, use TestPublisher to emit step by step and StepVerifier to verify drop or error policies:

~~~java
TestPublisher<Integer> source = TestPublisher.create();

StepVerifier.create(
        source.flux().onBackpressureBuffer(2),
        0
    )
    .then(() -> source.next(1, 2, 3))
    .expectError()
    .verify();
~~~

This example illustrates a source emitting three items while downstream has requested none. The operator requests from the source and buffers up to two items; the third overflows the buffer, terminating the pipeline with an error. The test only verifies the overflow error without assuming the two buffered items are emitted prior to the terminal signal. In project tests, explicitly verify prefetch and initial requests so assertions do not rely on false assumptions.

Cases worth testing:

- Bursts smaller than capacity are retained completely.
- Bursts exceeding capacity trigger overflow per policy.
- Drop/latest discard only according to chosen semantics.
- Queues drain once consumers resume requesting.
- Cancel stops the source and releases resources.
- One slow subscriber does not leak data or hold an unbounded queue.
- Large payloads stay within byte budgets even when item count is below capacity.

## 18. Prevention Checklist

- Every application-created queue has a capacity or retention policy.
- Unbounded buffers are never used for long-lived streams or uncontrolled hot sources.
- Prefetch and concurrency are configured deliberately.
- Ingress rate, processing rate, queue depth, and overflow are instrumented.
- External sources are bridged through adapters with bounded queues.
- Emit failures are never silently ignored.
- Drop/latest is chosen only where business rules allow data loss.
- Data requiring zero loss is throttled or persisted durably.
- RSocket handlers compose publishers and respect demand/cancellation.
- Cancellation frees upstream listeners, queues, and resources.
- Tests cover bursts, sustained overload, overflow, and slow consumers.

## 19. Conclusion

Buffer growth indicates data waiting longer than current consumption capacity can drain it. For Reactive Streams-compliant Publishers, inspect demand, prefetch, schedulers, and concurrency. For hot sources or callbacks without backpressure, build bounded boundaries and decide explicitly among buffering, dropping, keeping latest, pause/resume, persisting, or rejecting.

Buffers only absorb brief bursts. If producers consistently outrun consumers, throttle ingress, increase processing capacity, or change persistence patterns. In RSocket, track stream demand, application queues, and TCP/WebSocket flow control separately to pinpoint where items accumulate. Bounding queues, measuring ingress/egress rates, and testing overflow keep realtime systems memory-stable under rising load.
