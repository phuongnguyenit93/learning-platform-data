# Choosing a Slow Receiver Policy Based on Business Requirements

In a realtime system, a receiver may process data slower than the sender produces it. Causes can include a weak network, a mobile device moving to the background, a consumer writing to a database, an overloaded downstream, or one subscriber having fewer resources than others.

Without an explicit policy, data accumulates in buffers, latency grows steadily, and eventually memory runs out or other streams are affected. However, dropping data is not always acceptable either. A price dashboard may only need the latest price; a payment command or audit record must be processed completely and verifiably.

Therefore, the policy for a slow receiver must come from business requirements: **whether data loss is allowed, to what extent ordering must be preserved, how important freshness is, whether replay is possible, and how many resources a slow receiver is allowed to hold**.

## 1. What Is a Slow Receiver?

A slow receiver (or slow consumer) is a subscriber that does not consume data as fast as the publisher produces it. In RSocket, this commonly appears in request-stream, request-channel, and streams where the server emits events to multiple clients.

Examples:

- A server generates 1,000 telemetry events per second, while a mobile device only processes 100 events per second.
- A client receives order state changes, but its local database writes slowly.
- A subscriber keeps a dashboard open on a poor network and experiences frequent interruptions.
- A service receives streams from many devices and writes each event to a data store.
- A channel continuously receives commands while the handler has to call an overloaded downstream service.

A producer running faster than a consumer for a brief period may just be a burst. If the mismatch persists, backlog grows continuously. No bounded buffer can solve a producer staying faster than a consumer indefinitely.

### Rate Model

Let:

- λ (lambda) be the rate at which the producer generates elements per second.
- μ (mu) be the rate at which the consumer processes elements per second.
- Q be the number of elements currently waiting in the queue.

If λ is greater than μ, the queue grows at approximately λ − μ. With a queue of capacity Qmax, the approximate time until the queue fills up at steady rates is:

\[
T_{\text{full}} \approx \frac{Q_{\max}-Q_0}{\lambda-\mu}
\]

Where Q0 is the number of elements already in the queue. This is a simple estimate; bursts, message sizes, retries, and fluctuating processing times will cause actual results to vary.

A buffer only absorbs finite bursts. If the producer's average rate remains higher than the consumer's, the system must slow down, persist durably, drop data, or disconnect the consumer.

## 2. Before Choosing a Policy, Define Business Requirements

Do not start by asking "how many elements should the buffer hold?". First answer what the data is used for.

| Requirement | Question to Answer |
|---|---|
| Completeness | Is losing a message acceptable? |
| Ordering | Must events be processed in the exact order they occurred? |
| Freshness | Is the latest value more important than intermediate values? |
| Latency | What is the maximum acceptable delay? |
| Replayability | Can data be retrieved again from a log, database, or cursor? |
| Durability | Must data survive restarts or is in-memory sufficient? |
| Isolation | May a slow subscriber slow down other subscribers? |
| Cost | How much memory, storage, and bandwidth can be allocated per subscriber? |

Some examples:

- Money transfer commands: must not be silently dropped; require acknowledgement, durable storage, and duplicate prevention.
- Audit records: must be retained in full, ordered within business scope, and traceable.
- Market prices on a dashboard: usually prioritize the latest price; intermediate values can be coalesced or sampled.
- Sensor telemetry: may allow sampling for display screens, while analytical storage streams may need full fidelity.
- Chat: usually needs ordering and message replay after reconnection; an overly slow client can be disconnected and resynchronized.
- Vehicle locations or device states: stale values quickly lose meaning; latest-value is usually more suitable than a queue holding every historical position.

## 3. Common Policies

There are six commonly used policy categories. They can be combined—for example, backpressure under normal conditions, a bounded buffer to absorb bursts, and disconnect/replay when a subscriber exceeds a lag threshold.

| Policy | Behavior | When Suitable | Trade-off |
|---|---|---|---|
| Backpressure / lossless | Producer emits only per demand; no messages dropped | Consumer can throttle the source and all data must be kept | Producer may be slowed down accordingly |
| Bounded buffer | Temporarily stores up to N elements | Short bursts, bounded memory | Requires a follow-up action when queue fills |
| Drop newest | Discards incoming messages when space runs out | Preserve old backlog to complete an already started sequence | Consumer does not see newer updates |
| Drop oldest | Discards the oldest message to accept the newest | Prioritize freshness, tolerate losing intermediate history | Gaps appear in the event sequence |
| Latest-value / coalescing / sampling | Keeps only latest value, merges, or samples | Dashboards, telemetry, state | Unsuitable for events that each require processing |
| Disconnect / replay | Disconnects overly slow subscriber and replays from a cursor | Data must be complete but RAM queues cannot grow unbounded | Requires a durable data source and application-level resume protocol |

### Decision Diagram

~~~mermaid
flowchart TD
    A[Consumer slower than producer] --> B{Is message loss allowed?}
    B -->|No| C{Can source pause on demand?}
    C -->|Yes| D[Backpressure]
    C -->|No| E{Can it be stored durably?}
    E -->|Yes| F[Durable queue / log + cursor]
    E -->|No| G[Bounded buffer + reject / disconnect]
    B -->|Yes| H{Is latest value needed?}
    H -->|Yes| I[Latest-value / coalescing]
    H -->|No| J{Can samples be skipped?}
    J -->|Yes| K[Sampling]
    J -->|No| L[Drop oldest or drop newest]
    F --> M[Replay / resume by cursor]
    G --> M
~~~

No single policy fits every data type. One route may need a different policy from another route even though they share the same RSocket connection.

## 4. Backpressure: Throttling by Demand

Reactive Streams defines demand: a subscriber asks a publisher to emit a number of elements via request(n). The publisher must not emit beyond the total granted demand.

RSocket uses a corresponding flow control mechanism. With request-stream, the responder receives an initial request N and may receive additional REQUEST_N frames when the requester needs more elements. With request-channel, the two directions have independent demand: client demand for responses and server demand for requests.

When a consumer is slow, it grants demand more slowly. If the publisher honors Reactive Streams and the source can pause, pressure propagates back to the producer.

Advantages:

- No need to accumulate unbounded messages on the consumer side.
- The producer can slow down to match actual processing speed.
- Preserves data and ordering if the entire pipeline honors demand.
- Resources can be bounded more effectively.

Disadvantages:

- A hot source such as a device callback or broker might not stop emitting just because a subscriber is slow.
- Adapters from non-reactive APIs may have to buffer, drop, or temporarily pause receiving data.
- Backpressure can slow down upstream and increase latency for dependent components.
- Demand counts element count, not the byte size of each payload.

Backpressure only works properly if every stage in the pipeline propagates demand and handles cancellation. If one operator or adapter creates an unbounded queue, the system can still run out of memory despite RSocket flow control.

## 5. Bounded Buffer: Absorbing Finite Bursts

A buffer is useful when the producer has short bursts while the average rate can still be handled by the consumer. Buffer limits must be based on memory budgets and maximum latency.

Suppose:

- A queue holds at most 500 elements.
- Average element size is 2 KB.
- Counting payload alone, the queue needs about 1 MB; in practice there is also object overhead, references, allocator overhead, and other queues.

If there are 2,000 subscribers and each holds its own queue, cost can grow significantly. Therefore, calculate using total subscriber count and actual payload size, not just the capacity of a single queue.

### What Happens When the Buffer Is Full?

A bounded buffer always needs an overflow policy:

- Signal an error and terminate the stream.
- Drop the newest element.
- Drop the oldest element.
- Write to durable storage.
- Disconnect the subscriber and allow replay.

Do not use an unbounded buffer to mask a speed mismatch. It only delays when the system fails and usually causes latency to climb before memory runs out.

### Estimating Queue Size and Latency

If a consumer processes μ elements per second and the queue holds Q elements, the approximate wait time for the last element in the queue is:

\[
W_{\text{queue}} \approx \frac{Q}{\mu}
\]

For example, if a consumer processes 100 elements/second and the queue holds 1,000 elements, the element at the tail of the queue may wait roughly 10 seconds before being processed, excluding its own processing time. Larger buffers do not automatically make a system better; they can turn overload into very high latency.

## 6. Drop Newest: Keeping the Old Backlog

Drop newest retains elements already in the queue and discards incoming elements when the queue is full.

Example:

- The queue currently holds events 101, 102, 103.
- The consumer has not caught up.
- Event 104 arrives while the queue is full.
- Event 104 is dropped, and the old backlog continues to be processed in order.

This policy may be suitable when:

- The order of the sequence currently being processed matters.
- Older queued messages must finish first.
- Newer data can be resent from the source later.
- The system wants to avoid altering the order of the current backlog.

The downside is that the consumer keeps processing increasingly stale data. For dashboards or device states, processing an old value when a newer value has already arrived is usually unhelpful.

Drop newest is only safe when losing newer data is permitted by the business or when a detection and recovery mechanism exists.

## 7. Drop Oldest: Prioritizing Fresh Data

Drop oldest removes the oldest element in the queue when space is needed for a new element. The queue always retains the most recent window of data.

Example:

- The queue holds events 101, 102, 103.
- Event 104 arrives when the queue is full.
- Event 101 is evicted; the queue becomes 102, 103, 104.

This policy fits:

- Telemetry displaying the latest state.
- Continuously updating dashboards.
- Vehicle locations, device states, or sensor readings.
- Data where newer values supersede the meaning of older values.

Do not use drop oldest for:

- Money transfer commands or device control commands requiring complete execution.
- Audit logs.
- Events causing state transitions where every step matters.
- Data needed for reconciliation or history reconstruction.

When dropping data, the system should record a metric for dropped elements and may attach sequence numbers so clients know gaps occurred.

## 8. Latest-Value and Coalescing: Keeping State Instead of Every Event

Some streams actually transmit continuous state rather than independent events. In that case, keeping every intermediate value is wasteful.

For example, a temperature sensor emits:

~~~text
28.1, 28.2, 28.3, 28.4, 28.5, 28.6
~~~

If the dashboard only needs to show the current temperature, it can keep only 28.6 when the consumer is ready. Old values do not need to be queued.

**Latest-value** keeps the newest unconsumed value. When the consumer next requests an item, it receives the most recent value available.

**Coalescing** merges multiple updates into a single result. For example, instead of emitting 100 order-quantity changes in 1 second, they can be merged into the final total quantity for that interval.

Distinctions:

- Latest-value discards intermediate values, keeping only the final state.
- Coalescing combines multiple changes using a business function, such as summing deltas.
- Debounce waits for a quiet period before emitting the final value.
- Throttle caps the maximum emission frequency.
- Sampling takes one value per fixed period.

Do not coalesce events that lack a valid merge operation. For example, you cannot sum or drop money transfer commands; whereas newer location updates can replace older locations on a map UI.

## 9. Sampling: Reducing Data Frequency

Sampling is suitable when the consumer does not need every sample. For example, a sensor sends 1,000 samples/second, but the screen only needs updates 10 times/second.

If sampled every 100 ms, the consumer receives at most around 10 values/second. You must define the sampling rule:

- Take the last sample in the interval to prioritize fresh state.
- Compute mean, min/max, or percentiles to retain statistical information.
- Sample randomly if distribution analysis is needed.
- Sample by critical events when alert thresholds apply.

Sampling reduces load but can miss brief spikes. For threshold alerts, check the condition on the source before sampling or send alerts on a separate unsampled stream.

## 10. Disconnect and Replay: When Data Must Be Complete Without Waiting Forever

For critical data, an overly slow consumer should not be kept alive with an unbounded RAM queue. One option is to disconnect the stream when lag exceeds a threshold, then have the consumer reconnect and replay from a cursor.

A typical workflow:

1. Each event has a sequence number or offset.
2. The server tracks the last position the consumer confirmed processing.
3. When lag exceeds the limit, the server cancels the stream or closes the subscription.
4. The consumer reconnects and sends the last processed cursor.
5. The server replays events after the cursor.
6. The consumer processes idempotently and acknowledges the new cursor.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant L as Durable Log
    participant S as RSocket Server
    participant C as Slow Consumer
    P->>L: Append event 101..N
    L->>S: Read by cursor
    S->>C: Stream events
    Note over C: Consumer processes slowly, lag exceeds threshold
    S-->>C: Cancel / close stream
    C->>S: Reconnect with last committed cursor
    S->>L: Replay after cursor
    L-->>S: Unacknowledged events
    S->>C: Replay stream
    C-->>S: Ack cursor after commit
~~~

RSocket Resumption can help recover sessions and frames in some cases, but it does not replace durable cursors or business acknowledgements. If the application must guarantee zero event loss across process restarts, events and cursors must be stored at the application layer or in a durable broker.

Replay can re-deliver events that the consumer received but had not yet acknowledged. Therefore handlers need an idempotency key, event ID, or sequence number to avoid duplicate side effects.

## 11. Applying Policies in Reactor

Reactor provides operators to express policies when downstream cannot request fast enough. Choose operators based on data semantics and understand upstream behavior.

### Dropping New Elements

~~~java
Flux<Telemetry> stream = telemetrySource()
    .onBackpressureDrop(dropped ->
        metrics.incrementDropped("telemetry"));
~~~

This operator drops elements arriving when downstream has no demand and invokes the callback to record it. Suitable for droppable data; unsuitable for commands or audits requiring completeness.

onBackpressureDrop does not create a queue to hold old backlog. If you want to keep up to 256 earlier elements and only drop new elements when the buffer is full, use a bounded buffer with DROP_LATEST:

~~~java
Flux<Event> keepOlderPending = eventSource()
    .onBackpressureBuffer(
        256,
        dropped -> metrics.incrementDropped("new-event"),
        BufferOverflowStrategy.DROP_LATEST
    );
~~~

### Keeping the Latest Value

~~~java
Flux<PriceTick> latestPrices = priceSource()
    .onBackpressureLatest();
~~~

When downstream is not ready, this operator keeps the latest value and replaces the previously unconsumed value. The consumer receives the most recent state on its next demand.

### Bounded Buffer and Dropping Oldest Elements

~~~java
Flux<DeviceState> states = deviceStateSource()
    .onBackpressureBuffer(
        256,
        dropped -> metrics.incrementDropped("device-state"),
        BufferOverflowStrategy.DROP_OLDEST
    );
~~~

The queue holds at most 256 elements. When full, the oldest element is evicted to make room for the new value. The callback helps observe data loss.

If you use BufferOverflowStrategy.ERROR or the onBackpressureError() operator, the stream can emit an error when it cannot accept more elements. The client must handle the error and may reconnect per policy.

### Sampling

~~~java
Flux<TemperatureSample> sampled = sensorSource()
    .sample(Duration.ofMillis(100));
~~~

For example, sampling up to roughly 10 times/second, keeping the last value in each sampling period. This is a policy for display or analytics data that accepts reduced frequency, not a mechanism for keeping complete history.

### Throttling Upstream Requests with limitRate

~~~java
Flux<Event> controlled = eventSource()
    .limitRate(64);
~~~

limitRate splits downstream demand into batched upstream requests. It helps pace how elements are requested from a backpressure-supporting publisher. It does not drop events on its own, does not bound byte size, and does not replace a bounded queue for hot sources that ignore demand.

### Limiting Processing Concurrency

~~~java
Flux<Result> processed = commands
    .flatMap(command -> process(command), 8, 16);
~~~

For example, allowing up to 8 concurrent processing tasks with prefetch 16. If command order must be preserved, use concatMap or flatMapSequential as required. Concurrency and prefetch are also part of the memory budget.

Important note: onBackpressureDrop, onBackpressureLatest, and onBackpressureBuffer typically request unbounded from upstream and apply drop, latest, or buffering locally at the operator. They handle fast producers with a local policy; they do not slow down the upstream source themselves. limitRate is what splits demand into batched requests to throttle a backpressure-aware upstream publisher. Measure buffers, allocations, dropped counts, and latency under realistic workloads.

## 12. Combining Multiple Policy Layers

In practice, a pipeline can combine multiple mechanisms:

- RSocket demand throttles the number of responses sent over the network.
- Reactor limitRate throttles batched requests to upstream.
- Bounded buffers absorb short bursts from hot sources.
- Latest-value or sampling reduces unnecessary data.
- Timeouts and lag thresholds disconnect subscribers that cannot keep up.
- Durable logs allow replaying critical data.

Example telemetry stream for a dashboard:

~~~java
Flux<DeviceState> dashboardStream(String deviceId) {
    return telemetrySource(deviceId)
        .sample(Duration.ofMillis(200))
        .onBackpressureLatest()
        .limitRate(16);
}
~~~

This example prioritizes the latest state and reduces update frequency. If the dashboard needs unmissable alerts, separate alerts into a dedicated stream with durable storage or evaluate thresholds on the producer side.

Example commands that must be preserved in full:

~~~java
Flux<CommandResult> commandStream(Flux<Command> commands) {
    return commands
        .concatMap(command ->
            commandStore.persist(command)
                .then(commandService.execute(command))
                .flatMap(result ->
                    commandStore.markCompleted(command.id(), result)
                        .thenReturn(result)
                )
        );
}
~~~

This example serializes commands and persists state before/after execution. A real implementation needs transactions, idempotency keys, bounded retries, and state handling if the process crashes between steps. Do not use drop operators for commands.

## 13. Request-Stream and Request-Channel in RSocket

RSocket flow control operates per stream. With request-stream, the requester sends an initial request and then grants demand for responses. The responder emits only within the granted demand.

With request-channel, the two directions have independent demand:

- The client grants demand for the responses it receives.
- The server grants demand for the requests it consumes.

This ensures a slow direction does not automatically force the other direction to run at the same speed. However, application logic may still couple the two directions. For instance, the server only emits an acknowledgement after processing a command; if command processing slows down, responses slow down too.

Fire-and-forget has no response payload to confirm business processing. If you need to know whether the server persisted or executed a command, design an acknowledgement via request-response, request-channel, or queryable state. Do not infer durable processing merely from the client having finished sending.

RSocket flow control limits the number of payloads emitted per demand, but payloads can vary widely in size. Combine it with max frame size, max payload size, metadata limits, and per-stream/principal quotas.

## 14. Isolating Slow Subscribers

In fan-out systems, a single publisher may emit the same data to multiple subscribers. If all share one queue or one pipeline blocked by a slow subscriber, one weak client can impact all users.

Isolation strategies:

- Separate bounded queues per subscriber.
- Per-subscriber-type overflow policies.
- Disconnecting subscribers exceeding a lag threshold.
- Grouping subscribers by quality of service or data type.
- Preventing one subscriber requesting unbounded data from inflating a shared buffer.
- Separating realtime pipelines from full-persistence pipelines.

For example: a dashboard only needs latest-value; an audit system needs to store every event. Do not use the same multicast policy for both because their data goals differ.

If using a shared hot source, verify the semantics of sinks, multicast, and backpressure in your deployed Reactor version. A sink may buffer according to configuration or reject emissions when subscribers fail to keep up. Handle emission results and bound buffers rather than ignoring overflow signals.

## 15. Measuring Lag and Setting Action Thresholds

You cannot choose a good policy without knowing how far behind consumers are. Measure:

- Queue depth or pending element count.
- Bytes currently held in buffers.
- Time from event creation to consumer completion.
- Latest sequence number and last confirmed sequence.
- Drop, overflow, and timeout rates.
- Count of subscribers disconnected for excessive lag.
- Replay duration and replayed event count.
- Producer and consumer rates per route.

Sample thresholds you can use:

| Condition | Reference Action |
|---|---|
| Queue under 50% and latency normal | Continue |
| Queue above 70% for a sustained period | Alert, throttle producer or concurrency |
| Queue full | Apply chosen overflow policy |
| Lag exceeds allowed event count | Disconnect stream and require replay |
| Latency exceeds SLA | Apply sampling, latest-value, or reduce frequency |
| Consumer making no progress | Timeout and cleanup |

Do not set thresholds based on a single snapshot. Use time windows, percentiles, and trends to avoid overreacting to brief bursts.

## 16. Choosing Policies by Business Category

| Data Type | Recommended Policy | Additional Conditions |
|---|---|---|
| Payment/transfer commands | Lossless, backpressure, durable queue, ack | Idempotency, audit, processing state |
| Device control commands | Lossless or explicit reject | Sequence, expiry, device confirmation |
| Audit logs | Durable append, replay | No silent drops, retention |
| Order events | Lossless or durable replay | Ordering by order ID, dedup |
| Market prices on dashboard | Latest-value or sampling | Sequence to detect gaps |
| Telemetry dashboard | Sampling/latest-value | Separate full-storage stream |
| Vehicle location | Latest-value or drop-oldest | Timestamp to discard stale data |
| Chat | Bounded buffer then disconnect/replay | Message ID, ordering, cursor |
| System metrics | Sampling/aggregation | Keep critical alerts separate |
| Realtime video frames | Drop-oldest or latest-frame | Prioritize low latency over completeness |

This table is a starting point. A system may have multiple consumers for the same event: a dashboard uses latest-value, while a data lake receives full fidelity via a durable log.

## 17. Testing Slow Receiver Policies

Every policy should be tested with fast, slow, stalled, and reconnecting consumers.

| Scenario | What to Verify |
|---|---|
| Normal consumer processing | No unexpected drops, latency within SLA |
| Slow consumer during brief burst | Buffer absorbs burst and returns to normal |
| Producer continuously faster | Queue does not grow unbounded; overflow policy triggers |
| Drop newest | New elements are dropped per rule, metric increments |
| Drop oldest | Oldest element is evicted, new values still arrive |
| Latest-value | Consumer receives newest value when demand arrives |
| Sampling | Emission rate stays within limit |
| Disconnect/replay | Persisted events are not lost; duplicates are deduplicated |
| Cancellation | Source and buffers are cleaned up |
| Multiple subscribers | Slow subscriber does not stall other subscribers |
| Large payloads | Byte limits take effect even with low message counts |
| Server restart | Durable cursor and replay operate per contract |

Use StepVerifier to test demand and cancellation at the publisher level. Integration tests should run real RSocket clients/servers to verify REQUEST_N, bidirectional channels, cancellation, and error propagation across the transport.

Example testing latest-value with a test source that can emit faster than demand:

~~~java
StepVerifier.create(
        Flux.just(1, 2, 3)
            .onBackpressureLatest(),
        0
    )
    .thenRequest(1)
    .expectNext(3)
    .thenCancel()
    .verify();
~~~

This test illustrates the latest-value policy: when there is no demand yet, older values are replaced and the consumer receives the latest value when it requests one element.

## 18. Pre-Deployment Checklist

- Data is classified: command, event, state, telemetry, or metric.
- Whether data loss is permitted has been determined.
- Required ordering, freshness, latency, and durability are defined.
- Whether the source supports backpressure or is a hot source is identified.
- Buffers are bounded by both element count and bytes.
- Behavior when queues fill up is chosen.
- Metrics exist for lag, queue depth, bytes, drops, and replay.
- Limits exist on concurrency, prefetch, and active streams.
- Slow subscribers are isolated or disconnected per policy.
- Critical data has durable logs/cursors and idempotency.
- Cancellation and timeouts release resources.
- Slow, stalled, reconnecting, and multi-subscriber scenarios are tested.

## 19. Conclusion

Choosing a slow receiver policy is a business decision about completeness, ordering, freshness, latency, and data recoverability. Backpressure fits when the source can throttle on demand and data must be preserved. Bounded buffers absorb short bursts; when a queue fills up, an explicit overflow policy is required. Drop newest, drop oldest, latest-value, and sampling fit streams that allow data loss or prioritize fresh state. For data that must be complete while consumers can lag for long periods, use durable logs, cursors, disconnect, and replay.

RSocket REQUEST_N throttles payload counts per stream, and request-channel has independent demand in both directions. However, flow control does not bound the byte size of individual payloads and does not replace quotas, bounded queues, persistence, or authorization. Measure lag, set thresholds, isolate subscribers, and test every overflow/cancellation branch so a single slow receiver does not degrade the entire realtime system.

References:
- [Reactive Streams Specification](https://www.reactive-streams.org/)
- [Project Reactor Reference – Backpressure](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html)
- [RSocket Protocol](https://rsocket.io/about/protocol/)
