# Choosing Between Per-Subscription and Shared Data Sources for Multiple Receivers

When an RSocket route returns a `Flux<T>`, each client subscribing to receive data can create its own processing stream, or multiple clients can receive data from a single shared source. These two approaches differ in cost, lifecycle, and semantics. Choosing the wrong one can cause the server to open too many queries, read the same source multiple times, keep resources alive after clients leave, or allow a slow subscriber to affect all remaining subscribers.

In the `INTEGRATION_REALTIME_RSOCKET` module, this problem commonly arises with telemetry, device state, system events, and realtime sessions. This article explains how to distinguish a per-subscription cold source from a hot/shared multicast source, how to implement them in Reactor and Spring RSocket, and the decisions around backpressure, security, and lifecycle.

## 1. Two Ways to Organize a Data Source

### 1.1. Per-Subscription Source

With a cold source, each time a new subscriber joins, the publisher performs the work to produce data for that subscriber. For example, each client opening a Request-Stream creates a separate R2DBC query or a separate subscription to a downstream API.

```text
Client A ── REQUEST_STREAM ──> Handler ──> Query A ──> Database
Client B ── REQUEST_STREAM ──> Handler ──> Query B ──> Database
Client C ── REQUEST_STREAM ──> Handler ──> Query C ──> Database
```

Each subscription has its own demand, cancellation, and state. When client A cancels the stream, query A can be stopped without cancelling query B or C.

### 1.2. One Shared Source for Multiple Subscribers

With a shared source, the application opens only one subscription to the upstream source and multicasts events to multiple RSocket subscribers.

```text
                         ┌──> Client A
Sensor / Broker ─> Shared feed ──> Client B
                         └──> Client C
```

For example, an adapter registers a device callback once and shares the events with multiple clients watching the same feed. This avoids creating one listener or one upstream consumer per client, but it requires policies for new subscribers, slow subscribers, and departing subscribers.

## 2. Comparing Per-Subscription and Shared Sources

| Criterion | Per-Subscription Source | Shared Source |
|---|---|---|
| Upstream subscriptions | Usually one per client | Usually one for the sharing group of subscribers |
| State | Independent per subscriber | Shared upstream state and per-downstream state |
| Demand | Each subscriber throttles its own source | Demand can be coordinated via multicast operators or require per-branch buffers/drops |
| Cancellation | Cancelling one subscriber usually stops that subscriber's own source | Cancelling one subscriber should not stop the source while others still use it; the source stops per lifecycle policy |
| Historical data | Each query can return its own snapshot | New subscribers usually only see events from the time they join, unless replay/cache is used |
| Resources | Can grow with the number of clients | Reduces upstream sources, but fan-out and buffers must be managed |
| Data isolation | Easy to attach separate queries/filters/transactions | Must enforce tenant, permissions, and filters on each subscriber branch |
| Best suited for | Personalized queries, permission-scoped data, queries with custom filters | Shared telemetry, event feeds, expensive callback sources, or shared broker subscriptions |

There is no single right choice for every route. Choose based on data semantics and how the upstream source behaves, then measure subscription counts, query costs, buffers, and the impact of slow subscribers.

## 3. Cold Sources: Creating Data per Subscription

In Reactor, many publishers from reactive databases or reactive HTTP calls are cold: work begins upon subscription. `Flux.defer(...)` defers creating the source publisher until the moment a subscriber subscribes, allowing each subscriber to receive a fresh query.

Example service creating a separate telemetry query:

```java
@Service
public class TelemetryHistoryService {
    private final TelemetryRepository repository;

    public TelemetryHistoryService(TelemetryRepository repository) {
        this.repository = repository;
    }

    public Flux<TelemetryReading> watch(
            String tenantId,
            String deviceId,
            Instant from) {

        return Flux.defer(() -> repository
            .streamForTenantAndDevice(tenantId, deviceId, from)
            .map(this::toReading));
    }

    private TelemetryReading toReading(TelemetryEntity entity) {
        return new TelemetryReading(
            entity.deviceId(), entity.capturedAt(), entity.value());
    }
}
```

RSocket handler returning a publisher per request:

```java
@Controller
public class TelemetryHandler {
    private final TelemetryHistoryService service;
    private final TenantResolver tenantResolver;

    public TelemetryHandler(
            TelemetryHistoryService service,
            TenantResolver tenantResolver) {
        this.service = service;
        this.tenantResolver = tenantResolver;
    }

    @MessageMapping("telemetry.watch")
    public Flux<TelemetryReading> watch(
            @Payload WatchRequest request,
            Principal principal) {
        String tenantId = tenantResolver.tenantFor(principal);
        return service.watch(tenantId, request.deviceId(), request.from());
    }
}
```

Each time a client invokes the `telemetry.watch` route, Spring creates an interaction and the service returns a publisher. When the publisher is subscribed to, `defer` calls the repository to open the data source for that subscriber. Tenant filtering is performed on the server using the authenticated identity, without trusting a client-supplied tenant ID.

### 3.1. When Should You Create a Separate Source?

A separate source is usually appropriate when:

- Each client has different filters, time ranges, or access permissions.
- Each subscriber needs a consistent snapshot or its own transaction.
- The source supports per-subscriber cancellation, such as an R2DBC query cursor.
- Concurrent subscribers are low enough for the server to handle the corresponding number of queries or upstream requests.
- One slow subscriber must not slow down other subscribers.

On the other hand, if 2,000 clients call the same route concurrently and each opens a complex query, the database may have to process 2,000 queries. You need to limit concurrent subscriptions, restrict query time ranges, and monitor the connection pool.

## 4. Shared Sources: Multicasting One Upstream to Multiple Subscribers

When multiple clients need the same feed, you can share a single upstream publisher using `publish().refCount(1)`. The publisher connects to the source when the first subscriber joins; when the last subscriber cancels, the upstream is disconnected. A subsequent subscriber can trigger a new source connection.

```java
@Service
public class SharedTelemetryFeed {
    private final Flux<TelemetryEvent> sharedFeed;

    public SharedTelemetryFeed(SensorGateway gateway) {
        this.sharedFeed = Flux.defer(gateway::events)
            .publish()
            .refCount(1);
    }

    public Flux<TelemetryEvent> watch(
            String tenantId,
            String deviceId) {
        return sharedFeed.filter(event ->
            event.tenantId().equals(tenantId)
                && event.deviceId().equals(deviceId));
    }
}
```

`SensorGateway.events()` represents a publisher from a device SDK or broker. `Flux.defer` creates a new source subscription when a group of subscribers restarts after there were zero subscribers. `publish().refCount(1)` shares one upstream subscription among concurrent subscribers and disconnects when the last subscriber leaves.

The handler still creates a separate branch for each client:

```java
@MessageMapping("telemetry.live")
public Flux<TelemetryEvent> live(
        @Payload WatchRequest request,
        Principal principal) {
    String tenantId = tenantResolver.tenantFor(principal);
    return sharedFeed.watch(tenantId, request.deviceId());
}
```

Each subscriber has its own filter after the shared source. Make sure filtering is performed on the server before serializing and sending the payload; do not send the entire feed to the client and expect the client to filter it.

### 4.1. `share()`, `publish()`, and `refCount()`

Common Reactor APIs have different semantics:

| API | Primary Behavior | Points to Note |
|---|---|---|
| `publish()` | Creates a `ConnectableFlux` so multiple subscribers share one upstream once connected. | Requires deciding when to connect/disconnect. |
| `publish().refCount(1)` | Automatically connects on the first subscriber and disconnects when the last subscriber cancels. | Suitable for sources that only need to be active while there are receivers. |
| `share()` | Shorthand for the common shared/ref-count pattern. | Less explicit about connection policy; use `publish().refCount(...)` when you need to express a specific lifecycle. |
| `autoConnect(1)` | Connects after reaching the subscriber count; does not automatically disconnect just because subscribers leave. | Suitable for application-lifecycle sources, but requires explicit closing/disposing. |
| `replay(n)` | Retains up to the last `n` elements for late subscribers while the connection remains active. | Incurs memory cost and may retain sensitive/stale data. |
| `cache()` | Stores and replays emitted data according to the cache policy. | For unbounded sources, can retain data indefinitely and is unsuitable as a default live feed. |

Choose `refCount` if the source only needs to run when subscribers are present. Choose an application-tied lifecycle if the source needs to run continuously even with no clients. In that case, you must have a hook to close the source on application shutdown.

## 5. Late Subscribers: Live-Only or Replay?

A multicast-style shared source typically only emits new events to currently joined subscribers. A client that connects later will not automatically receive events emitted before it subscribed.

| Requirement | Organization Approach |
|---|---|
| Only need new data from the time of subscription | Shared live feed, no replay. |
| Need a few most recent events | Replay buffer bounded by item count or time. |
| Need full history | Read snapshot/history from a database or event store, then switch to the live feed. |
| Need replay after disconnect | Use a sequence/cursor and durable storage; do not rely solely on `cache()` memory. |

If using replay, set clear limits on item count or retention time. A feed emitting 500 events/second with a 60-second replay can hold up to 30,000 events per replay region. If each event has a large payload, heap usage grows rapidly.

Do not use unbounded `cache()` for an infinite realtime stream. For per-tenant or per-user data, replay/cache must be partitioned by access permissions; do not let a global cache leak one tenant's data to another due to misconfigured filters or improper operator ordering.

### 5.1. Combining Snapshot and Live Feed

A screen often needs both initial history and new updates. You can read a snapshot up to a sequence boundary and then subscribe to the live feed from the next sequence:

```text
1. Read snapshot with watermark = 4200
2. Subscribe to live feed with afterSequence = 4200
3. Discard events <= 4200 if the source may emit duplicates
4. Merge snapshot with new events in sequence order
```

If you simply run a history query and then subscribe to the live feed afterward, events emitted between the two operations can be missed. You need a watermark, cursor, or subscribe-before-snapshot mechanism with deduplication rules to avoid gaps/duplicates.

## 6. Backpressure When Multiple Subscribers Share a Source

A separate source can be throttled independently based on each client's demand. With a multicast source, a single upstream publisher must serve multiple subscriber branches, so you must choose a policy when consumption rates differ.

### 6.1. A Slow Subscriber Can Affect the Entire Group

Reactor's `publish()` operator coordinates demand across subscribers. When one subscriber has no demand, the upstream may be paused so it does not emit beyond common demand. This preserves backpressure, but a slow subscriber can slow down the entire shared feed.

If every subscriber must receive every event in full and in order, coordinating demand may be the right choice. If the feed is latest-state telemetry and intermediate values can be dropped, you need per-branch buffer/drop policies.

### 6.2. Bounded Buffer per Branch

For example, a client tracking device location only needs the most recent state. You can add a bounded buffer and drop the oldest item when the client cannot keep up:

```java
public Flux<TelemetryEvent> watchLatest(
        String tenantId,
        String deviceId) {

    return sharedFeed
        .filter(event -> event.tenantId().equals(tenantId)
            && event.deviceId().equals(deviceId))
        .onBackpressureBuffer(
            128,
            dropped -> metrics.incrementDroppedTelemetry(),
            BufferOverflowStrategy.DROP_OLDEST
        );
}
```

The buffer sits on the subscriber branch, limited to a maximum of 128 elements. When the limit is exceeded, `DROP_OLDEST` discards old state and keeps newer data. This is acceptable for some telemetry or locations; it is not suitable for commands, financial transactions, or events that require complete processing.

A bounded buffer does not make data durable. When the buffer fills up, data is still discarded according to policy. You should measure dropped items and surface/record data loss if required by the business.

### 6.3. Do Not Use One Drop Strategy for All Data Types

| Data Type | Usually Appropriate Policy |
|---|---|
| Cursor position, latest-state telemetry | Can use `DROP_OLDEST` or latest-value if dropping intermediate states is acceptable. |
| Observable metrics that can be sampled | Sampling, aggregation, or bounded buffer. |
| Device control commands | Do not drop silently; require confirmation, sequence numbers, and bounded queues. |
| Transaction/audit events | Durable log/broker, offsets, or acknowledgements; do not rely on in-memory multicast. |
| Re-queryable notifications | Persist state durably and allow clients to re-read by cursor. |

If a slow subscriber must not affect other subscribers and must not lose events either, consider separating a dedicated consumer/queue per subscriber or using a broker with retention/offsets. An in-memory shared `Flux` cannot provide all delivery guarantees on its own.

## 7. Multicast Differs from Competing Consumers

Sharing a source across multiple receivers usually means **each subscriber receives a copy of every event**. This is multicast/pub-sub.

In the competing consumers or consumer group model, multiple workers share the load of processing events; each event is typically delivered to one worker in the group per broker semantics. The two models serve different purposes:

| Goal | Model |
|---|---|
| Every client viewing a dashboard receives the same update | Multicast/pub-sub |
| Multiple workers share the load of processing a work queue | Competing consumers/consumer group |
| Each user has separate history and state | Per-user subscription/queue or query |
| Need to store and replay events after a client goes offline | Durable topic/log with cursor or offset |

Do not use an in-memory multicast to replace a work queue. If every consumer receives every event and processes side effects, the system may execute the same work multiple times.

## 8. Security and Data Isolation When Using Shared Sources

A shared source reduces the number of upstream subscriptions but increases isolation requirements on each downstream branch. A filter bug can cause events from another tenant or device to be emitted to an unauthorized client.

Key principles:

- Obtain the tenant/principal from the server's authentication mechanism; do not trust a client-supplied tenant ID.
- Apply tenant and resource filters on the server before serializing events.
- Do not cache or replay personal data through a global cache region without permission-based partitioning.
- Check permissions when opening a stream and when permissions can change while the stream is alive.
- Cancel the subscriber branch when the client leaves or access is revoked.
- Do not log raw events containing personal data/credentials just to debug fan-out.

For example, `sharedFeed` might contain events from many devices. Each handler must extract the tenant from the authenticated `Principal` and filter on the server. Do not send the entire feed to a client and let the client decide which events belong to it.

## 9. Upstream Source Lifecycle

A shared source needs a clear lifecycle owner. With `publish().refCount(1)`, the source connects when the first subscriber joins and is cancelled when the last subscriber leaves. Verify whether `gateway.events()` actually unregisters listeners/closes the broker consumer upon cancellation.

For a source tied to the application lifecycle, you can actively connect and retain the `Disposable` to dispose of on shutdown:

```java
@Component
public class ApplicationTelemetryFeed implements DisposableBean {
    private final Disposable connection;
    private final Flux<TelemetryEvent> shared;

    public ApplicationTelemetryFeed(SensorGateway gateway) {
        ConnectableFlux<TelemetryEvent> connectable =
            Flux.defer(gateway::events).publish();

        this.shared = connectable;
        this.connection = connectable.connect();
    }

    public Flux<TelemetryEvent> stream() {
        return shared;
    }

    @Override
    public void destroy() {
        connection.dispose();
    }
}
```

In this example, the source connects as soon as the bean is created and remains active until application shutdown. Even with zero subscribers, the source may stay active and consume resources. Only use this approach when the feed truly must run continuously; if the source is only needed when viewers are present, `refCount` is usually more appropriate.

When the server restarts, the in-memory source is recreated and existing RSocket subscribers will lose their connections. If data must continue across restarts, use a durable broker/event store and sequences/cursors; do not treat an in-memory `Flux` as recoverable state.

## 10. Combining Per-Subscription and Shared Sources

An application does not need to pick a single strategy for every route. You can use a shared source for the raw feed and per-subscription sources for historical queries or personal filters:

```text
                         ┌─> subscriber A filter tenant/device
Gateway / Broker ─> Shared live feed ─┼─> subscriber B filter tenant/device
                         └─> subscriber C filter tenant/device

Client D ── REQUEST_STREAM ──> Separate history query ──> Database
Client E ── REQUEST_STREAM ──> Separate history query ──> Database
```

Example route separation:

- `telemetry.live`: uses a shared source to receive new events.
- `telemetry.history`: separate query per device, time range, and subscriber permissions.
- `telemetry.snapshot`: Request-Response returning state at a point in time.

If you need to combine history and live data, use sequences/watermarks as described earlier so no events are missed at the transition boundary. This organization avoids duplicating expensive live sources while keeping historical queries and access permissions independent.

## 11. Decision Matrix

| Condition | Choose Per-Subscription Source | Choose Shared Source |
|---|---|---|
| Each client has different queries/filters | Yes | Only share the raw source and filter separately if safe |
| Upstream source has expensive connection/listener setup | Consider limiting client count | Usually suitable |
| Need separate transaction/snapshot | Suitable | Should not share transaction results |
| Clients join and leave continuously | Created/destroyed per source | Use `refCount` if source is only needed when receivers exist |
| Every subscriber needs the same events | Separate sources may duplicate work | Multicast is suitable |
| One slow subscriber must not slow others | Easy to isolate demand | Requires per-branch buffer/drop/queue |
| Events must not be lost | Need dedicated durable source/queue or cursor | In-memory shared is insufficient; use durable broker/log |
| Tenant-private data | Easy to isolate queries | Requires strict partitioning/filtering and authorization checks |

Before implementing, estimate concurrent subscriber counts, event rates, payload sizes, stream lifetimes, source startup costs, and acceptable data loss. Use these numbers to pick a model rather than choosing solely for shorter code.

## 12. Testing and Observability

Test both the number of upstream subscriptions and the behavior of individual subscribers:

1. For a cold source, create two subscribers and verify the source is subscribed to twice.
2. Cancel the first subscriber; verify only that subscriber's query/source is cancelled.
3. With `publish().refCount(1)`, create multiple concurrent subscribers and verify there is only one upstream subscription.
4. Cancel one subscriber while keeping another; verify the shared source remains active.
5. Cancel the last subscriber; verify the upstream source is cancelled/unregistered.
6. Have a new subscriber join after the feed has emitted events; verify live-only does not replay old events.
7. Verify replay/cache is bounded and does not retain data past the configured retention.
8. Slow down one subscriber; verify the publish/backpressure/buffer/drop policy behaves as designed.
9. Emit events from multiple tenants; verify each subscriber only receives authorized data.
10. Restart the source/server; verify reconnect, snapshot, and cursor handle gaps/duplicates as required.

Metrics to monitor:

- Active RSocket subscribers per route.
- Upstream subscription count and source connect/disconnect counts.
- Event throughput, fan-out bytes, and emitted copy count.
- Buffer occupancy, dropped events, and slow subscriber count.
- Query count, query duration, connection pool usage, and cancellation count.
- Subscriber join/leave counts, stream lifetime, and upstream source errors.
- Duplicate or sequence-gap event counts if replay/snapshot is used.

In integration tests, verify behavior through a real `RSocketRequester` to confirm multiple clients exhibit the expected per-subscription/shared semantics; unit tests on `Flux` are not enough to verify routes, cancellation, and network disconnects.

## 13. Conclusion

Choose a per-subscription source when each client needs independent queries, permissions, transactions, or cancellation. Choose a shared source when multiple clients need the same feed and opening upstream sources is expensive; use a multicast with a clear lifecycle such as `publish().refCount(1)` if the source only needs to run while receivers are present. With a shared source, you must decide whether late subscribers get replay, how to handle slow subscribers, buffer limits, tenant isolation, and behavior on source/server restarts. For events that must not be lost or require durable processing, use a broker/event store with a cursor rather than relying solely on an in-memory publisher.
