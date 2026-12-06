# Handling Non-Demand-Compliant Sources: Buffering, Dropping, or Keeping Latest

Reactive Streams uses backpressure so a subscriber tells a publisher how many items it wants to receive. When a data source respects demand, the publisher emits only within the limits requested by the subscriber. However, many realtime sources are hot sources or driven by external systems: sensors, callbacks, event listeners, or metrics collectors continue emitting data even while the consumer is busy.

When the source cannot be slowed down, the application must decide which data to keep. Reactor provides policies such as **buffer**, **drop**, and **latest** to handle items arriving faster than consumption capacity. Policy selection directly affects latency, memory, data ordering, and business correctness of an RSocket stream.

## Learning Objectives

After this lesson, learners can:

- Explain why a hot or non-demand-compliant source can overwhelm a consumer.
- Distinguish true backpressure from buffering or discarding data at a boundary.
- Choose among buffer, drop, drop-oldest, drop-latest, and latest based on data semantics.
- Configure the corresponding Reactor operators in a Java pipeline.
- Set memory limits, handle overflow, and measure dropped data.
- Integrate the appropriate policy with a `Flux` returned from an RSocket server or data sent over request-channel.

## 1. When the Source Emits Faster Than the Consumer

In a reactive pipeline, the subscriber sends `request(n)` to indicate how many items it is ready to receive. A Reactive Streams-compliant publisher will not emit more than the requested count. Demand can propagate backward through operators to throttle the data source.

However, not every source can pause. A sensor may emit samples on a hardware clock; a third-party library may invoke callbacks at its own pace; a hot event bus may emit events as soon as they occur. These sources may keep emitting even when downstream is processing slowly or temporarily has no demand.

For example, a device emits 1,000 measurements per second while an analytics service can process only 300 measurements per second. If every measurement is retained, queues grow steadily. If the device cannot be throttled, the application must decide whether to buffer, drop some samples, or keep only the latest sample.

```mermaid
flowchart LR
    SRC[Realtime source<br/>1,000 samples/sec] --> POLICY{Policy at boundary}
    POLICY --> BUF[Buffer<br/>hold pending items]
    POLICY --> DROP[Drop<br/>discard items without demand]
    POLICY --> LATEST[Latest<br/>keep latest value]
    BUF --> CON[Consumer<br/>300 samples/sec]
    DROP --> CON
    LATEST --> CON
```

No policy slows down the physical source. Reactor backpressure operators establish a boundary between source and downstream: they typically request unbounded demand from upstream, then apply a retention or discard policy while downstream lacks sufficient demand. This protects the rest of the pipeline; it does not replace genuine throttling at the source.

## 2. True Backpressure vs. Boundary Handling Policies

Two situations must be distinguished:

**Demand-compliant source:** when the subscriber has not requested more items, the source waits. There is no need to accumulate data unboundedly in between because emission speed can be throttled by the consumer.

**Source that cannot or does not comply with demand:** data keeps arriving. The application needs a policy deciding which items are forwarded and which are stored or discarded.

| Policy | When downstream lacks demand | Result when demand resumes |
|---|---|---|
| Buffer | Stores items in a queue | Re-emits retained items in order |
| Drop | Discards newly arriving items | Receives only items arriving when demand exists |
| Drop oldest | When buffer is full, discards oldest item to accept new item | Retains fresher data trend while keeping a bounded queue |
| Drop latest | When buffer is full, discards newly arriving item, keeping queued items | Items already in the buffer are preserved |
| Latest | Keeps only the single latest pending item | Emits latest value; older pending values are replaced |

Buffer, drop, and latest are data-semantics decisions. They are not interchangeable and should not be chosen merely based on which operator is easiest to write.

## 3. Buffer: Retaining Data for Later Processing

Buffering is appropriate when every event is valuable and the consumer slows down only for short intervals. Items are queued for downstream to process later when demand returns. Buffers generally preserve arrival order, letting the consumer continue processing the event sequence in its original order.

Reactor provides `onBackpressureBuffer()` to buffer items when downstream lacks demand. The unbounded variant can let queued items grow without limit if the source keeps emitting and the consumer cannot catch up. With hot or long-running sources, this risks running out of memory.

Prefer bounded buffers:

```java
Flux<Reading> bufferedReadings = sensorSource
        .onBackpressureBuffer(
                512,
                dropped -> overflowCounter.increment()
        );
```

This example retains up to 512 pending items. When the buffer fills up, Reactor emits an overflow error; the callback is invoked for the item that could not be added to the buffer. The application must observe the error and decide whether to terminate the stream, report an error, or restart the pipeline.

If a full-buffer policy is needed, Reactor supports `BufferOverflowStrategy`: 

```java
import reactor.core.publisher.BufferOverflowStrategy;

Flux<Reading> keepRecentQueue = sensorSource
        .onBackpressureBuffer(
                512,
                dropped -> overflowCounter.increment(),
                BufferOverflowStrategy.DROP_OLDEST
        );
```

Common strategies:

- `ERROR`: signals an error when an item cannot be added because the buffer is full.
- `DROP_OLDEST`: discards the oldest item in the buffer to make room for the new item.
- `DROP_LATEST`: discards the newly arriving item when the buffer is full, keeping items already queued.

The name `DROP_LATEST` here refers to dropping the newly arriving item when the buffer is full; it differs from the `onBackpressureLatest()` operator, which replaces the single pending item with the newest value.

### Choosing Buffer Capacity

Buffer capacity should be based on source speed and how long the consumer may lag. An initial estimate:

```text
capacity >= peak rate * maximum pause + burst margin
```

For example, a source may peak at 200 items/second and a consumer may pause for 2 seconds. The pause alone needs roughly 400 items; add margin for bursts and load variance. This is only an estimate and must be validated against actual per-item sizes and memory bounds.

Unbounded buffers suit only finite streams with clear bounds or cases where external capacity controls already exist. For infinite sources, always consider capacity and overflow behavior.

## 4. Drop: Discarding Items Without Demand

Dropping is appropriate when individual samples do not strictly require processing. If the consumer is busy, newly arriving items are discarded rather than queued. When downstream has demand again, the source resumes forwarding new items.

```java
Flux<Reading> sampledReadings = sensorSource
        .onBackpressureDrop(dropped -> droppedCounter.increment());
```

The `onBackpressureDrop()` operator can take a callback to record dropped items. Measuring drop counts is vital: using drop without observability can silently lose data during high load.

Drop suits:

- High-frequency telemetry samples where only a subset is needed to observe trends.
- Frequently updated metrics where older values quickly lose relevance.
- UI events or intermediate states that can be skipped while the consumer is busy.

Do not use drop for commands requiring execution, transactions, audit events, or state changes where every item matters. For such data, use durable queues, batch processing, or acknowledged protocols.

## 5. Drop Oldest and Drop Latest When Buffer Is Full

Both strategies keep the buffer within a defined limit, but choose different items to discard:

| Strategy | Buffer before new item arrives | Discarded item | Buffer after receiving new item |
|---|---|---|---|
| `DROP_OLDEST` | `[1, 2, 3, 4]` | `1` | `[2, 3, 4, 5]` |
| `DROP_LATEST` | `[1, 2, 3, 4]` | `5` | `[1, 2, 3, 4]` |

`DROP_OLDEST` usually suits state or telemetry data where values closer to the present matter more than distant history. `DROP_LATEST` suits cases where already-queued items must be processed first while new samples can be skipped during temporary overload.

Example configuring `DROP_OLDEST`: 

```java
Flux<Reading> recentQueue = sensorSource
        .onBackpressureBuffer(
                256,
                dropped -> droppedCounter.increment(),
                BufferOverflowStrategy.DROP_OLDEST
        );
```

Do not confuse `DROP_LATEST` with `onBackpressureLatest()`. The buffer strategy can still retain many older items; `onBackpressureLatest()` retains only a single pending item and replaces it whenever a new value arrives.

## 6. Latest: Retaining Only the Most Recent Pending Value

`onBackpressureLatest()` suits data representing current state. When downstream has no demand, each new value replaces the previous pending value. When downstream is ready to receive, it receives the most recent value at that moment.

```java
Flux<DeviceState> currentState = stateUpdates
        .onBackpressureLatest();
```

For example, a dashboard displaying a robot's latest position. If the UI is busy rendering, replaying 200 old positions is usually unhelpful; it only needs the latest position to refresh the screen. Latest retains one pending value, keeping pending-item memory very small.

Latest suits:

- Current device state.
- Current position, current price, or latest measurement.
- Configuration or progress snapshots where new values supersede old ones.
- Dashboards prioritizing data freshness over replaying full history.

Latest does not suit cases where every item is an independent event requiring processing, such as valve-open commands, transactions, or individual workflow steps. Keeping only the last value can lose critical intermediate state transitions.

## 7. Choosing a Policy by Data Semantics

```mermaid
flowchart TD
    A[Source emits faster than consumer] --> B{Must every item be processed?}
    B -->|Yes| C{Can persist durably / slow source?}
    C -->|Yes| D[Bounded queue or durable broker]
    C -->|No| E[Bounded buffer + explicit overflow<br/>or error and adjust source]
    B -->|No| F{Does new value replace old value?}
    F -->|Yes| G[onBackpressureLatest]
    F -->|No| H{Prioritize new samples or queued samples?}
    H -->|New samples| I[Buffer + DROP_OLDEST]
    H -->|Queued samples| J[Buffer + DROP_LATEST]
    H -->|No queue needed| K[onBackpressureDrop]
```

| Data Type | Suggested Policy | Reason |
|---|---|---|
| Control commands or transactions | Durable queue / acknowledged requests | Every operation must be processed and reconciled |
| Ordered business events | Bounded buffer; overflow must be handled | Preserves order within queue bounds; no silent discards |
| High-frequency telemetry where sample history helps | Bounded buffer or metered drop | Balances completeness and resources |
| Current state | Latest | Newer values supersede older values |
| UI snapshots under overload | Drop-oldest or latest | Prioritizes near-real-time data |
| Queued batch that must finish first | Drop-latest when buffer is full | Preserves queued items, discards later samples |

If every item must be processed yet the source cannot slow down, in-memory buffering does not solve the long-term problem. You need durable storage, producer rate limiting, or error feedback so upstream adjusts.

## 8. Applying with RSocket and Spring Boot

RSocket flow control propagates receiving demand between peers. With `request-stream`, the client sends the initial request along with receiving demand; when more items are needed, it sends `REQUEST_N`. With `request-channel`, both sides can send payload streams and each direction must be consumed according to its demand.

If a handler returns a Reactive Streams-compliant `Flux`, demand from RSocket can propagate back to the publisher. Yet when the `Flux` is backed by a hot source that cannot pause, the server must choose a policy at that source boundary.

Example handler providing the latest sensor state:

```java
@Controller
public class DeviceStreamController {

    private final DeviceStateService stateService;

    public DeviceStreamController(DeviceStateService stateService) {
        this.stateService = stateService;
    }

    @MessageMapping("devices.{deviceId}.state")
    public Flux<DeviceState> state(
            @DestinationVariable String deviceId) {
        return stateService.hotUpdates(deviceId)
                .onBackpressureLatest();
    }
}
```

The client receives the state stream via `retrieveFlux(DeviceState.class)`. If the client is slow, RSocket demand throttles the publisher; at the hot-source boundary, `onBackpressureLatest()` retains the latest pending value. Intermediate states may be skipped, so use this only when business semantics allow.

Another example, retaining short-term telemetry before processing:

```java
@MessageMapping("devices.{deviceId}.readings")
public Flux<Reading> readings(
        @DestinationVariable String deviceId) {
    return telemetryService.hotReadings(deviceId)
            .onBackpressureBuffer(
                    1024,
                    dropped -> overflowCounter.increment()
            );
}
```

When the buffer fills, the pipeline emits an overflow error. The system should monitor this error and decide whether to close the stream, signal an error to the client, or switch to durable storage. Do not leave an unbounded buffer running long-term on realtime connections.

## 9. Operator Placement and Other Queues in the Pipeline

Placing the policy closer to the non-demand-compliant source makes it clearer which boundary is responsible for holding or dropping data:

```java
Flux<Reading> readings = externalSensorSource
        .onBackpressureBuffer(512, dropped -> overflowCounter.increment())
        .publishOn(Schedulers.parallel())
        .map(this::enrich);
```

In this example, the buffer policy sits immediately after the source. Downstream operators can still have their own prefetch or queues, such as `publishOn`. Hence, total pending items can exceed the declared buffer capacity. When designing, account for all queues, prefetches, subscriber counts, and item sizes, not just the single number `512`.

Avoid stacking multiple large buffers without a clear purpose. If downstream remains slow, enlarging buffers only postpones overload and increases latency. A single bounded queue with overflow metrics is easier to operate than a chain of unobserved queues.

## 10. Testing and Observability

When testing policies, create a source emitting faster than subscriber demand to verify proper behavior:

| Test | What to verify |
|---|---|
| Buffer has space | Items are retained and emitted in order when demand returns |
| Buffer reaches capacity | Overflow emits an error or applies the chosen drop strategy |
| Drop without demand | Newly arriving items are dropped and callback/metrics update |
| Drop-oldest | Oldest pending item is replaced when buffer is full |
| Drop-latest | Newly arriving item is dropped when buffer is full |
| Latest | Only the latest pending value is emitted when demand returns |
| Subscription cancellation | Source listener is unregistered or resources are released cleanly |
| Multiple subscribers | Policy and resources are scoped properly per subscriber/connection |

Track the following metrics:

- Items emitted by the source and items received by the consumer.
- Items dropped, replaced, or rejected when the buffer is full.
- Overflow counts and streams terminated due to overflow.
- Latency from event creation to consumer processing.
- Queue depth, memory usage, emission rate, and consumption rate.
- Active subscribers/connections and average processing duration.

For RSocket, combine pipeline metrics with payload demand counts via flow control and connection status. If the consumer receives insufficient data, distinguish among: source not emitting, subscriber lacking demand, operator dropping, buffer overflowing, or connection closed.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using an unbounded buffer for an infinite source | Memory grows continuously, eventually risking heap exhaustion | Use finite capacity and an overflow policy |
| Using drop for critical commands | Business operations lost | Durable queue or acknowledged requests |
| Using latest for ordered events | Intermediate state transitions lost | Buffer or persist durably |
| Picking overly large buffers to mask slow consumers | Latency rises and memory pressure persists | Tune producer/consumer, bound queues |
| Not measuring dropped item counts | Silent data loss | Metrics and alerts on drop rate |
| Placing policy too far from hot source | Intermediate queues can grow before policy applies | Place backpressure boundary close to source |
| Retrying after overflow without event IDs | Duplicate processing risk | Idempotency and deduplication |

## Conclusion

When a realtime source cannot obey demand, the application must decide which data is retained at the backpressure boundary. Buffering holds items for later processing but requires bounds and an overflow policy. Dropping discards new items while downstream is unready. Drop-oldest favors newer samples within a finite queue; drop-latest keeps queued items. `onBackpressureLatest()` retains only the most recent pending value, suiting state snapshots. Choose based on business semantics, resource bounds, and observable metrics; for data that must be processed, use source throttling or durable storage rather than silently discarding samples.

## References

- [Project Reactor Reference – Backpressure](https://projectreactor.io/docs/core/release/reference/)
- [Reactive Streams Specification](https://www.reactive-streams.org/)
- [RSocket Protocol – Flow Control](https://rsocket.io/about/protocol/)
