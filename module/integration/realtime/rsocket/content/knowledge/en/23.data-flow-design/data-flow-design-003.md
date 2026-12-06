# Distributing One Source to Multiple Receivers with Bounded Buffers

A realtime system often has a single data source that multiple consumers need to receive simultaneously. For example, a service collects temperature readings from devices and distributes them to a dashboard, an alerting service, and a history writer. Each receiver processes at a different speed: the dashboard may update slowly, the history writer may write in batches, while the alerting service needs to react quickly.

If each receiver subscribes directly to a cold publisher source, the source may run multiple times and open multiple identical connections or queries. If broadcasting occurs without rate control, a slow receiver can cause queues to grow without bound. Good fan-out design requires using a single shared source subscription, defining how demand is coordinated, and setting explicit limits on every buffer.

## 1. The Single-Source Fan-Out Problem

Suppose a `Flux<SensorReading>` emits sensor data. We want multiple subscribers to receive every reading:

```text
                    Sensor source
                         |
                         | one source subscription
                         v
                  Shared publisher
                    /     |      \
                   /      |       \
                  v       v        v
             Dashboard  Alert   History writer
               slow     fast      batched
```

For example, the receivers share the following data type:

```java
public record SensorReading(
        String sensorId,
        String tenantId,
        Instant measuredAt,
        double value
) {}
```

Fan-out has three requirements:

1. **One shared source:** do not repeatedly call the device, database, or upstream service for each subscriber.
2. **Rate control:** subscribers have their own demand; the source and branches must coordinate when a slow receiver is present.
3. **Bounded memory:** queues have finite capacity and a policy when full, such as backpressure, drop, error, or disconnecting the slow subscriber.

Fan-out is a broadcast: every active subscriber receives the same source element. It differs from the competing consumers model, where each element is delivered to only one worker in a group to share load. If the goal is distributing work, use a queue or broker with consumer group semantics; do not use multicast and expect Reactor to automatically split items across subscribers.

Reactive Streams expresses data reception capacity via `request(n)`. Subscribers request more elements when they can process them. Fan-out must decide how to aggregate demand from multiple subscribers so data does not accumulate indefinitely.

## 2. Why Subscribing Directly Multiple Times Can Be Wrong

A cold publisher typically executes fresh work for each subscription. For example:

```java
Flux<SensorReading> source = sensorGateway.readings();

source.subscribe(dashboard::update);
source.subscribe(alertService::evaluate);
source.subscribe(historyRepository::save);
```

If `sensorGateway.readings()` is a cold publisher, three subscriptions can create three independent read streams. The device might be polled three times, the database might be queried three times, or the upstream service might open three connections.

To read a source once and distribute it to multiple subscribers, you must turn the source into a shared multicast stream. In Reactor, `publish()` creates a `ConnectableFlux`; `refCount()` or `autoConnect()` manages when to connect to the upstream.

## 3. Sharing One Subscription with publish(prefetch)

`publish(prefetch)` creates a multicast stream with a bounded buffer/prefetch. Reactor coordinates subscriber demand: if one subscriber has no remaining demand (`request` has not been called or demand is 0), multicast pauses pulling data from upstream. When the subscriber requests more, the stream can resume.

Example sharing a source and automatically connecting when the first subscriber appears:

```java
Flux<SensorReading> sharedReadings = sensorGateway.readings()
        .publish(128)
        .refCount(1);
```

Then multiple components can subscribe to the same publisher:

```java
sharedReadings.subscribe(dashboard::update);
sharedReadings.subscribe(alertService::evaluate);
sharedReadings.subscribe(historyWriter::append);
```

Within the current connection lifecycle, the upstream is subscribed to only once and subscribers receive the same sequence of readings. `refCount(1)` starts connecting when there is at least one subscriber and disconnects upstream when all subscribers have cancelled. When a new subscriber joins after upstream has disconnected, Reactor can create a new source subscription.

This is a simplified example using synchronous consumer callbacks. If `historyWriter.append` is a reactive operation returning a `Mono` or `Flux`, chain it into the branch using `flatMap` with bounded concurrency rather than ignoring the returned publisher. `share()` is shorthand for the `publish().refCount(1)` sharing pattern when an explicit prefetch does not need to be specified.

`prefetch` is the number of elements requested ahead from upstream. Pick a value large enough to absorb brief fluctuations in processing speed. A large value increases memory usage and potentially pending data; a small value causes upstream to pause more frequently.

### 3.1. When You Need to Wait for All Subscribers Before Emitting

If you want the dashboard, alert service, and history writer all subscribed before the source starts, you can control `ConnectableFlux` manually:

```java
ConnectableFlux<SensorReading> shared = sensorGateway.readings()
        .publish(128);

Disposable dashboard = shared.subscribe(dashboardService::update);
Disposable alerts = shared.subscribe(alertService::evaluate);
Disposable history = shared.subscribe(historyWriter::append);

Disposable upstreamConnection = shared.connect();
```

Call `connect()` after registering the required subscribers. Keep the returned `Disposable` to proactively disconnect the source subscription when the module or session ends. If you want automatic connection after reaching a certain subscriber count, use `autoConnect(n)`; unlike `refCount`, `autoConnect` does not automatically disconnect upstream when subscribers leave.

### 3.2. Late Subscribers

`publish().refCount(1)` is a live multicast: a new subscriber receives elements emitted after it subscribes. It does not automatically receive the full prior history.

If you need to send the latest state to new subscribers, use a bounded replay:

```java
Flux<SensorReading> latestReadings = sensorGateway.readings()
        .replay(1)
        .refCount(1);
```

`replay(1)` retains at most one most recent element to replay to new subscribers. You can use `replay(n)` or a time window if the business needs a short history. Avoid unbounded replay for long-running streams because memory grows over time.

## 4. How Do Slow Subscribers Affect Fan-Out?

With `publish(prefetch)`, Reactor coordinates demand according to the slowest subscriber. This is an appropriate choice when:

- Dropping readings is not allowed.
- Upstream can honor backpressure.
- One slow receiver temporarily slowing down the others is acceptable.

For example, the dashboard does not request more data for a while. When dashboard demand drops to 0, `publish` pauses pulling data. The bounded prefetch buffer absorbs incoming data; once capacity is exhausted, backpressure propagates back to upstream.

```text
Dashboard demand = 0
        |
        v
Shared publish pauses upstream pull
        |
        v
Bounded prefetch buffer gradually fills
        |
        v
Upstream receives backpressure
        |
        v
Dashboard requests more -> stream resumes
```

This is a lossless mechanism if the entire source and transport honor backpressure. If the source is a device callback, UDP feed, or an API that cannot pause emission, the edge adapter still needs a bounded queue and its own overflow policy.

## 5. Three Common Buffer Placement Patterns

There is no single buffer suitable for all fan-out cases. Where the buffer sits determines who is affected when a subscriber is slow.

| Pattern | Where Is the Buffer? | When One Subscriber Is Slow |
| --- | --- | --- |
| `publish(prefetch)` | One shared multicast buffer | Lowest demand drives upstream; all branches may slow down together |
| `Sinks.many().multicast().onBackpressureBuffer(capacity)` | Shared multicast buffer of the sink | Buffer serves lowest demand; overflow is reported to the producer |
| Per-branch buffer after each subscriber | A separate queue per subscriber | The slow branch can overflow and terminate individually; other branches continue |

Choose a pattern based on data semantics. For transactions or control commands where every party must receive the same sequence of events, choose shared backpressure or durable persistence. For telemetry that can tolerate losing some samples, isolate slow subscribers with separate queues and drop/disconnect when full.

## 6. Using a Multicast Sink with a Bounded Buffer

When data is pushed from a callback or an imperative component, `Sinks.Many` provides an API to safely emit data to multiple subscribers.

```java
Sinks.Many<SensorReading> readings = Sinks.many()
        .multicast()
        .onBackpressureBuffer(256, true);

Flux<SensorReading> broadcast = readings.asFlux();
```

Subscribers subscribe to the same `Flux` view:

```java
Disposable dashboard = broadcast.subscribe(dashboardService::update);
Disposable alerts = broadcast.subscribe(alertService::evaluate);
Disposable history = broadcast.subscribe(historyWriter::append);
```

The producer emits data via `tryEmitNext` and must check the result:

```java
void publishReading(SensorReading reading) {
    Sinks.EmitResult result = readings.tryEmitNext(reading);

    if (result.isFailure()) {
        handleEmitFailure(reading, result);
    }
}
```

With `onBackpressureBuffer(256, true)`:

- The sink supports multiple subscribers and holds up to 256 buffered elements.
- Demand is coordinated according to the subscriber with the lowest demand.
- If the lag between fast and slow subscribers exceeds capacity, `tryEmitNext` returns `FAIL_OVERFLOW`.
- The `autoCancel = true` parameter tells the sink to automatically close when the last subscriber cancels.
- New subscribers only receive data emitted after they subscribe, along with elements still in the buffer from backpressure or warm-up; the sink does not replay full old history.

Do not ignore `EmitResult`. If the producer keeps emitting without handling `FAIL_OVERFLOW`, data may be lost or the sink may enter an error state depending on the API called. With `emitNext`, an overflow error can terminate the sink with an overflow error. `tryEmitNext` lets the application proactively decide how to handle it.

Example handling emit results:

```java
private void handleEmitFailure(
        SensorReading reading,
        Sinks.EmitResult result) {

    switch (result) {
        case FAIL_OVERFLOW -> {
            metrics.counter("sensor.fanout.overflow").increment();
            overflowStore.record(reading);
        }
        case FAIL_NON_SERIALIZED -> {
            // Multiple producers called concurrently; route through a queue
            // or serialize emissions.
            producerQueue.offer(reading);
        }
        case FAIL_ZERO_SUBSCRIBER -> {
            // No subscribers yet: decide whether to store, drop, or wait for subscribers.
            metrics.counter("sensor.fanout.no_subscriber").increment();
        }
        default -> log.warn("Cannot emit reading: {}", result);
    }
}
```

`EmitResult` cases depend on sink state and Reactor version. In real applications, handle all values provided by the version in use. If multiple threads emit to the same sink, default sinks detect concurrent emission; serialize producers or handle `FAIL_NON_SERIALIZED` instead of retrying endlessly in a busy loop.

`Sinks.Many` is an in-memory emitter. It is not a durable queue and does not guarantee data survives process restarts.

## 7. Creating Per-Subscriber Buffers

A shared multicast buffer causes the slowest subscriber to affect the entire group. If you need to isolate individual clients, place a separate `onBackpressureBuffer` after the shared publisher.

Example building a shared source and then creating a separate branch per client:

```java
@Component
public class SensorFanout {

    private final Flux<SensorReading> sharedReadings;
    private final MeterRegistry metrics;

    public SensorFanout(SensorGateway gateway, MeterRegistry metrics) {
        this.metrics = metrics;
        this.sharedReadings = gateway.readings()
                .publish(128)
                .refCount(1);
    }

    public Flux<SensorReading> streamForClient() {
        return sharedReadings.onBackpressureBuffer(
                64,
                reading -> metrics.counter("sensor.client.buffer.overflow").increment()
        );
    }
}
```

Each time `streamForClient()` is called, it creates a branch with its own buffer of up to 64 elements. When an RSocket client does not request data fast enough, the branch holds data in its queue. If the queue fills up, the overflow callback is invoked, the branch cancels upstream, and it terminates with an overflow error. Other branches can continue receiving data from the shared publisher.

If each client may only see a specific subset of readings, filter by authenticated principal/tenant on the per-client branch before returning the publisher. Do not place user-dependent filters before `publish`, because the filtered result could be shared with other subscribers.

```java
public Flux<SensorReading> streamForTenant(String authorizedTenantId) {
    return sharedReadings
            .filter(reading -> reading.tenantId().equals(authorizedTenantId))
            .onBackpressureBuffer(64,
                    ignored -> metrics.counter("sensor.client.buffer.overflow").increment());
}
```

`authorizedTenantId` must come from the server-side authenticated and authorized security context, not directly from an unverified client query parameter or metadata.

This has two consequences:

- One slow client does not necessarily slow down every other client.
- When a client's buffer fills up, that client must be notified, disconnected, or reconnected per policy. `onBackpressureBuffer(64, callback)` does not silently drop elements and continue; this overload signals overflow and terminates the branch.

If you want to drop instead of terminating the branch, use `onBackpressureDrop` or `onBackpressureLatest` per branch. Record metrics on dropped elements to identify which clients consistently fail to keep up.

## 8. Distributing the Same Source Over RSocket request-stream

Spring RSocket can return a `Flux` from `@MessageMapping`. Each client opening the `sensors.live` route creates a subscription to a branch of the shared publisher:

```java
@Controller
public class SensorStreamController {

    private final SensorFanout fanout;

    public SensorStreamController(SensorFanout fanout) {
        this.fanout = fanout;
    }

    @MessageMapping("sensors.live")
    public Flux<SensorReading> live() {
        return fanout.streamForClient();
    }
}
```

Clients receive the stream via request-stream:

```java
Flux<SensorReading> readings = requester
        .route("sensors.live")
        .retrieveFlux(SensorReading.class);
```

When multiple clients subscribe, all branches read from `sharedReadings`, so `SensorGateway` only has a single upstream subscription while `refCount` is connected. RSocket flow control propagates demand from each client back to its respective stream. The per-client server queue absorbs short mismatches; if a client is too slow and the queue fills up, only that stream terminates according to the overflow policy.

Do not create a new `SensorGateway.readings()` on every handler invocation and subscribe separately. That would open one source per client and defeat the goal of distributing a single source to multiple receivers.

## 9. Choosing a Policy When the Buffer Is Full

Bounded buffers only solve retaining data over a short interval. When the input rate continues to exceed the consumption rate, the buffer will inevitably fill up. The application must choose what happens then.

| Policy | Behavior | Suitable When |
| --- | --- | --- |
| Backpressure | Stop requesting upstream until demand arrives | Upstream can slow down and no data may be lost |
| Buffer then error | Hold at most N elements, then terminate branch or report error | Want to detect lagging clients and require reconnect |
| Drop | Discard new elements when consumer is slow | Some telemetry samples may be lost |
| Latest | Keep only the newest value, discard old data | Dashboards only need current state |
| Disconnect slow consumer | Disconnect clients exceeding threshold and free queues | Protecting the system from persistently slow clients |
| Durable queue | Write data to durable store and consumer reads later | Events must not be lost and replay after reconnect is needed |

Reactor offers bufferless multicast options:

- `directAllOrNothing()`: if any subscriber has no demand, the element is dropped for all subscribers.
- `directBestEffort()`: subscribers with demand still receive; slow subscribers miss that element.

These two options do not keep a queue to make up for dropped elements. Use them only when the business tolerates data loss.

## 10. Calculating Buffer Capacity and Memory Budgets

Do not pick capacity by guesswork. Estimate the arrival rate, maximum tolerated lag, and element size.

A simple estimate:

```text
capacity ≈ arrival_rate × tolerated_lag
```

For example, if the source emits 200 readings/second and you want to absorb 0.5 seconds of lag:

```text
capacity ≈ 200 × 0.5 = 100 readings
```

For per-client buffers:

```text
memory ≈ client_count × buffer_capacity × average_event_size
```

For example, 500 clients, each with a 64-reading queue and an average size of 1 KB:

```text
500 × 64 × 1 KB ≈ 32 MB payload data
```

Actual figures also include object overhead, references, queue nodes, codec buffers, network buffers, and in-flight data. Therefore, measure heap and direct memory under realistic load. If payload sizes vary widely, bounding element count alone is insufficient; you must bound individual payload size or total retained bytes.

When calculating budgets, sum all queue layers: `publish` prefetch, per-subscriber buffers, transport queues, source adapter queues, and queues in downstream services. A 64-element buffer at each layer does not mean the overall system only holds 64 elements.

## 11. Monitoring Slow Subscribers and Operations

Production fan-out requires observing the state of each branch:

- Active subscriber count and subscribe/cancel counts.
- Queue depth or overflow count per branch.
- Dropped or latest-replaced element counts.
- Latency from source emission to client receipt.
- Reconnect count after overflow or network disconnect.
- Source emission rate versus consumption rate per client group.

Attach client ID or tenant ID to metrics/logs in a controlled manner. Avoid using high-cardinality IDs as metric tags if the metrics system does not support them. You can log per-client details and use aggregated metrics by group.

When overflow occurs, do not just keep increasing capacity. First determine whether clients actually need every event, whether upstream can honor backpressure, and whether the queue is masking a chronically broken consumer.

## 12. Subscriber Lifecycle and Handling Zero Receivers

`refCount(1)` connects the source when the first subscriber appears and disconnects when the last subscriber cancels. This saves resources when no clients are watching.

If the source must always run even with zero subscribers, you can use `autoConnect(1)` or manage `connect()` according to the application lifecycle. In that case, decide whether data emitted when there are no subscribers is dropped, buffered, or persisted elsewhere.

With `Sinks.many().multicast().onBackpressureBuffer`, the sink can warm up and hold some elements before the first subscriber. It does not replay full history after subscribers have left. The `autoCancel` parameter determines whether the sink closes completely when the last subscriber cancels.

If a newly connected client needs the latest state, use a bounded replay such as `replay(1)`. If a client can go offline for minutes and then receive all unprocessed events, use a durable log/message broker or database outbox; do not use unbounded in-RAM replay.

## 13. Testing Fan-Out and Overflow

Tests should verify that a source is subscribed to only once, multiple subscribers receive the same events, and buffers do not exceed capacity.

Example verifying two subscribers receive data from a single source subscription:

```java
@Test
void subscribersShareOneUpstreamSubscription() {
    AtomicInteger upstreamSubscriptions = new AtomicInteger();
    List<Integer> first = new ArrayList<>();
    List<Integer> second = new ArrayList<>();

    Flux<Integer> shared = Flux.range(1, 3)
            .doOnSubscribe(ignored -> upstreamSubscriptions.incrementAndGet())
            .publish(8)
            .autoConnect(2);

    shared.subscribe(first::add);
    shared.subscribe(second::add);

    assertThat(upstreamSubscriptions).hasValue(1);
    assertThat(first).containsExactly(1, 2, 3);
    assertThat(second).containsExactly(1, 2, 3);
}
```

`autoConnect(2)` waits for the second subscriber before connecting the source. Because `Flux.range` emits synchronously in this example, both lists are populated before the assertions run.

Example testing a bounded multicast buffer:

```java
@Test
void multicastBufferReportsOverflow() {
    Sinks.Many<Integer> hub = Sinks.many()
            .multicast()
            .onBackpressureBuffer(2, true);

    StepVerifier.create(hub.asFlux(), 0)
            .then(() -> {
                assertThat(hub.tryEmitNext(1)).isEqualTo(Sinks.EmitResult.OK);
                assertThat(hub.tryEmitNext(2)).isEqualTo(Sinks.EmitResult.OK);
                assertThat(hub.tryEmitNext(3))
                        .isEqualTo(Sinks.EmitResult.FAIL_OVERFLOW);
            })
            .thenRequest(2)
            .expectNext(1, 2)
            .thenCancel()
            .verify();
}
```

The test starts with demand 0, emits two elements into a buffer with capacity 2, and verifies the third element is rejected with `FAIL_OVERFLOW`. The subscriber then requests two elements and receives the buffered data.

Other tests should cover:

1. Two subscribers register before the source connects; verify both receive the same sequence and upstream has only one subscription.
2. One slow subscriber, one fast subscriber; verify the shared policy or per-branch queue works as designed.
3. One client's separate buffer fills up; that client's stream terminates while remaining clients keep receiving data.
4. All subscribers cancel; verify `refCount` disconnects upstream or the sink auto-cancels as configured.
5. A late subscriber joins; verify it receives only new data or the bounded number of replayed items.
6. The source emits faster than the consumer; verify queue depth does not exceed capacity and overflow/drop metrics increment properly.
7. The source errors or completes; all branches receive the terminal signal and release resources.

Do not use `Thread.sleep` to test buffers. Use `StepVerifier`, `TestPublisher`, `Sinks.Many`, and `PublisherProbe` to control demand and verify subscription counts.

## 14. Common Design Mistakes

**Subscribing to the source separately for each client.** This creates multiple upstream subscriptions, duplicates work, and can generate load larger than the client count.

**Using `share()` without understanding the slowest subscriber.** Multicast coordinates demand; a single subscriber that stops requesting can pause upstream.

**Using unbounded buffers.** When consumers are slow for long periods, memory grows over time and can exhaust the process heap.

**Putting a buffer before fan-out thinking it isolates individual clients.** A shared buffer absorbs for the group; the lowest demand still governs it.

**Ignoring `FAIL_OVERFLOW`.** The producer is unaware that data was rejected and the system can lose events with no metric or alert.

**Using `directBestEffort` for data that must be complete.** Slow subscribers will lose elements; this mechanism is only suitable for droppable data.

**Unbounded replay.** Late subscribers can cause the entire history to remain in memory indefinitely.

**Bounding only by element count.** A single element can carry a very large payload; you need to bound individual message size and total bytes.

## 15. Implementation Checklist

- [ ] Create one shared source publisher and verify there is only one upstream subscription.
- [ ] Choose `publish(prefetch).refCount(...)`, `autoConnect(...)`, or `Sinks.Many` according to the desired lifecycle.
- [ ] Decide whether a slow subscriber backpressures the whole group or has its own queue.
- [ ] Set finite capacities for prefetch and each subscriber queue.
- [ ] Choose an explicit overflow policy: error, drop, latest, disconnect, or durable storage.
- [ ] Check `Sinks.EmitResult` when emitting manually.
- [ ] Determine whether late subscribers need replay and bound the history.
- [ ] Bound payload size and total memory across all queues.
- [ ] Manage cancellation, reconnection, and the zero-subscriber case.
- [ ] Monitor queue depth, overflow, drops, latency, and subscriber count.
- [ ] Test single-source multiple subscribers, slow consumers, overflow, and upstream cancellation.

Distributing one source to multiple receivers is effective when upstream is subscribed to only once, demand is properly coordinated, and every buffer is bounded. `publish(prefetch)` fits when shared backpressure is desired; multicast sinks fit when imperative event emission is needed; per-branch buffers fit when isolating slow clients. Choose the policy based on the level of data loss the business permits and test full-buffer behavior before putting the system under production load.

## References

- [Project Reactor — Broadcasting to Multiple Subscribers with ConnectableFlux](https://projectreactor.io/docs/core/3.6.7/reference/html/#advanced.broadcasting)
- [Project Reactor — Sinks](https://projectreactor.io/docs/core/3.6.7/reference/html/#sinks)
- [Reactor `Flux.publish(int prefetch)` API](https://projectreactor.io/docs/core/3.6.16/api/reactor/core/publisher/Flux.html)
- [Reactor `Sinks.MulticastSpec` API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Sinks.MulticastSpec.html)
- [Reactor `Flux.onBackpressureBuffer` API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html)
