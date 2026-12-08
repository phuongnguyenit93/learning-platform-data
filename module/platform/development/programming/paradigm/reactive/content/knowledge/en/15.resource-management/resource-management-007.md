# Avoiding Reference Retention Through Caches, Groups, and Shared Sources

In a reactive application, a pipeline can hold data in memory longer than the processing time of a single element. This commonly occurs when caching data for replay, grouping events by key, sharing a source among multiple Subscribers, or retaining a subscription after the component using it has finished.

The issue is not merely the number of elements. A single element can retain references to a large object graph such as a request, session, entity with many associations, or payload-bearing buffer. While a cache, group, or callback still holds a reference to that element, the garbage collector cannot reclaim objects reachable from it.

In Project Reactor, memory management therefore requires examining both the emitted data and the objects retaining that data: `Flux`, `GroupedFlux`, caches, replay buffers, queues, Subscribers, closures, and subscriptions. The goal is to define clearly which data must be retained, for how long, up to how many elements, and which component is responsible for ending consumption.

Types such as `AuditEvent`, `Customer`, `Quote`, `Notification`, `UserEvent`, and the services in the examples are illustrative application-defined domain types; abbreviated code snippets assume required imports are declared.

## 1. Why Can a Pipeline Retain References?

Java reclaims an object only when it is no longer reachable from GC roots. An object may have finished being processed at one step yet still be referenced by another component.

For example, an event has already been sent to the UI but remains inside a replay cache. Or a group keyed by `customerId` still exists because the event source has not terminated. Or a callback registered with a shared source still holds a reference to a closed controller.

Common places where references are retained:

| Location | Why data stays retained | Signals to watch |
|---|---|---|
| `cache()` or replay buffer | Holds signals to replay for later Subscribers. | Element count or retained heap grows over time. |
| `groupBy()` | Maintains groups by key and each group's element stream. | Distinct key count grows or groups go unconsumed. |
| Shared sources | Holds upstream and connected Subscribers. | Subscription outlives screen or request lifecycle. |
| Operator queues | Holds elements waiting for a scheduler or inner Publisher to process. | Queue grows when downstream is slow. |
| Closures and callbacks | Lambdas can capture outer objects they reference. | Controllers, requests, or sessions stay reachable after closing. |
| `collectList()` and `buffer()` | Holds multiple elements until a batch or the source completes. | Memory grows with stream or batch size. |

Not every long-lived reference is a memory leak. A cache retaining data according to policy is intentional behavior. It becomes a problem when retention duration, element count, or data scope exceeds business requirements and memory capacity.

## 2. Caching and Replay Can Retain the Entire History

`cache()` turns a Publisher into a source capable of replaying stored signals to Subscribers that subscribe later. With `Flux`, the overload without a history bound can retain every emitted element until the source terminates, as well as retain terminal signals for replay.

Example:

~~~java
Flux<AuditEvent> cachedEvents = auditClient.stream()
    .cache();
~~~

If `auditClient.stream()` is a long-lived source, the number of retained events can grow continuously. An event stream with millions of elements will cause the cache to retain a vast number of objects and everything they reference.

When you only need to replay a recent slice of history, apply an element-count limit:

~~~java
Flux<AuditEvent> recentEvents = auditClient.stream()
    .cache(200);
~~~

`cache(200)` caps the retained history at the 200 most recent elements. This is a bound by element count, not by total bytes. If each `AuditEvent` holds a large payload, 200 elements can still occupy significant memory.

For a single result such as customer details, you can use a TTL:

~~~java
Mono<Customer> customer = customerRepository.findById(customerId)
    .cache(Duration.ofMinutes(2));
~~~

The `Mono` result is shared and cached for the configured lifetime. TTL fits when data can be reused briefly and corresponding staleness is acceptable. If data changes must be reflected immediately, you need an invalidation strategy or should avoid caching at this layer.

This cache is tied to the specific `Mono` instance created. If each method call builds a new `Mono` pipeline, those calls do not automatically share one cache; to cache by ID across multiple calls, the application must store and manage entries by key with an appropriate eviction policy.

Key principles when using caches:

- Explicitly choose a history limit or TTL instead of defaulting to unbounded retention.
- Evaluate object size, not just element count.
- Do not cache an entire long-lived event stream merely to avoid re-subscribing.
- Define when stale data must be invalidated.
- Do not retain per-request caches without bounds on request count and lifetime.
- Monitor entry count, hit/miss ratio, eviction, and retained heap.

`cache(200)` bounds replay element count, but does not replace a business cache with TTL, byte sizing, invalidation, and key-based eviction policies. When caching by ID is needed, choose an explicitly bounded mechanism and manage entry lifecycles at the appropriate layer.

## 3. Distinguishing Caching from Source Sharing

`cache` and `share` can both let multiple Subscribers share a single source, but their purposes and data-retention behaviors differ.

~~~java
Flux<Quote> cachedQuotes = quoteClient.stream()
    .cache(100);

Flux<Quote> sharedQuotes = quoteClient.stream()
    .share();
~~~

| Mechanism | Late Subscriber | Retained history | Source lifecycle |
|---|---|---|---|
| `cache(100)` | Receives up to the 100 most recent cached elements, then continues following the source. | Yes, bounded by element count. | Cache retains and replays data per the operator's policy. |
| `share()` | Joins the shared stream; does not receive full history from before subscribing. | Not used as a replay cache. | Connection is shared among active Subscribers; when no Subscribers remain, the active source may be cancelled per `share` semantics. |

`share()` fits when multiple components need to observe an ongoing live stream together without replaying full history. It does not replace a cache if late Subscribers require past data.

You can set a Subscriber threshold before connecting to the source using `publish().refCount(n)`:

~~~java
Flux<Quote> quotesForDashboard = quoteClient.stream()
    .publish()
    .refCount(2);
~~~

In the example, the source connects once two Subscribers are present. The `refCount` policy manages the connection based on Subscriber count; when the count drops below the threshold, the upstream connection may be cancelled. Pick a threshold matching the consuming components' lifecycles and test late-arriving or departing Subscribers.

Do not pick `cache()` merely to avoid creating multiple subscriptions. If the goal is simply sharing a live stream among active Subscribers, `share()` may be a better fit. If historical replay is required, use a bounded cache or bounded replay.

## 4. Sink Replay Buffers Also Retain Data

Reactor Sinks can multicast events to multiple Subscribers. With a replay sink, past data is retained so later Subscribers can receive it.

~~~java
Sinks.Many<Notification> notifications =
    Sinks.many().replay().limit(100);
~~~

This sink retains a bounded history of the 100 most recent notifications. If you use:

~~~java
Sinks.Many<Notification> notifications =
    Sinks.many().replay().all();
~~~

the entire history is retained for replay. For a long-running source, unbounded replay can cause memory to grow continuously.

Choose the sink type based on requirements:

- Use multicast when current Subscribers need new events and do not need full historical replay.
- Use bounded replay when new Subscribers need a recent number of events.
- Use replay-all only when history is genuinely finite and has clear resource limits.

Sinks can outlive a single request or screen, for example when held in a singleton service. In that case, evaluate the replay buffer size and each payload's object graph. Avoid pushing objects containing short-lived request contexts, security contexts, or sessions into a sink if Subscribers do not need them.

If only a small notification is needed, transform large business objects into a small immutable event containing only an ID and essential fields. Subscribers can load detailed data when needed rather than keeping entire entity graphs inside the replay buffer.

## 5. `groupBy` Retains State by Key

`groupBy` creates a `GroupedFlux` for each key appearing in the source. Groups are maintained to route elements to the right key for the lifetime of the source subscription.

~~~java
Flux<GroupedFlux<String, UserEvent>> groups =
    eventSource.events()
        .groupBy(UserEvent::userId);
~~~

If the source has only a few fixed keys, group creation is usually predictable. However, if grouping by request ID, session ID, or high-cardinality user IDs, the number of groups can grow over time.

With long-lived sources, a group does not complete automatically just because no events arrive temporarily. Groups typically end only when the source completes, errors, or is cancelled. Thus, if a source never ends and new keys keep appearing, the grouping structure can retain state long term.

Consume groups immediately as they are emitted:

~~~java
Flux<UserEvent> allEvents = eventSource.events()
    .groupBy(UserEvent::userId)
    .flatMap(group -> group, 64);
~~~

Do not create groups and store all `GroupedFlux` instances in a global collection for later processing. Retaining group objects means retaining references to their associated state and queues. Use `groupBy` when key count is controllable and downstream has a strategy to consume every group.

If you only need to process over time windows or element counts, `window` may fit better. If long-lived per-ID state is needed, a state store with TTL and eviction is usually easier to manage than keeping a permanent `GroupedFlux` per ID.

## 6. Consuming Every Group and Bounding Concurrency

A group emitted without being subscribed to can hold elements waiting to be consumed. Therefore, downstream must consume groups with enough concurrency to prevent undrained groups from stalling the source.

~~~java
Flux<AccountSummary> summaries = payments
    .groupBy(PaymentEvent::accountId)
    .flatMap(group ->
        group.reduce(BigDecimal.ZERO,
                (sum, event) -> sum.add(event.amount()))
            .map(total -> new AccountSummary(group.key(), total)),
        32
    );
~~~

The limit `32` is only an example. If there are more than 32 concurrent groups and some active groups do not complete, unsubscribed groups can accumulate data. With long-lived sources, `reduce` also waits for the group to complete before emitting the final sum.

Before using `groupBy`, know:

- Maximum cardinality or range of keys that can appear.
- How long a group can live.
- Whether every group is consumed.
- Whether concurrency is high enough to drain active groups.
- Whether data inside groups stays queued for too long.

Do not increase concurrency indefinitely to cure a stall. Higher concurrency increases concurrent requests and active in-flight data. Limit key count, choose finite partitions, or change the processing model if cardinality cannot be controlled.

## 7. Shared Sources Can Retain Subscribers and Callbacks

A shared source is often held in a service that outlives individual requests. When a screen subscribes to the source, the callback can retain a reference to the controller or view:

~~~java
final class DashboardController {
    private Disposable subscription;

    void open(Flux<DashboardEvent> events) {
        subscription = events
            .subscribe(this::render);
    }

    void close() {
        if (subscription != null) {
            subscription.dispose();
            subscription = null;
        }
    }

    private void render(DashboardEvent event) {
        // Update the UI.
    }
}
~~~

The lambda `this::render` captures a reference to the `DashboardController` instance. If the subscription stays alive after the screen closes, the shared source can continue retaining the controller and every object the controller references.

Bind the subscription to the exact lifecycle of the component:

- Store the handle returned by `subscribe`.
- Dispose it when the screen, request, or task ends.
- Set the handle to `null` after disposal if the component itself stays alive.
- Avoid subscribing multiple times when reopening the same component without disposing the previous subscription.
- Do not store callbacks or Subscribers in a global registry without an unregister mechanism.

Closures can also accidentally capture large object graphs:

~~~java
RequestContext context = currentRequestContext();

Flux<Result> result = source
    .map(value -> transform(value, context));
~~~

If the pipeline is stored in a cache or long-lived service, the lambda can retain `context` longer than the request. If only `tenantId` or `locale` is needed, extract those small immutable values and pass them instead of capturing the entire request context.

## 8. Queues and Operators Also Retain Pending Data

Even without explicit caching, asynchronous operators can hold elements in queues. For example, `publishOn` has prefetch, and `flatMap` maintains multiple inner Publishers where each branch can hold pending data.

~~~java
Flux<EnrichedEvent> enriched = source
    .publishOn(Schedulers.parallel(), 32)
    .flatMap(this::enrich, 8, 16);
~~~

In this example, data can be held in `publishOn`'s queue and across `flatMap` inner branches. Estimating pending element counts cannot look at just one parameter; you must account for queues at each stage, active branches, and payload sizes.

Operations like `collectList()` retain all elements until the source completes:

~~~java
Mono<List<AuditEvent>> allEvents = auditClient.stream()
    .collectList();
~~~

For an unbounded source, `collectList()` can never emit the final list and the list can grow forever. Use it only when the source is finite or has an explicit batch boundary.

`buffer(n)` bounds the elements per batch, but if downstream processes batches slowly and multiple batches queue up, total memory can still grow. Combine demand limits, concurrency limits, and integration-layer queuing bounds.

## 9. Reducing the Size of Retained Objects

An effective way to reduce retained heap is avoiding storing large payloads when only a few fields are needed.

Instead of caching full entities with many associations:

~~~java
Flux<CustomerEntity> cachedCustomers = repository.findAll()
    .cache(100);
~~~

you can map to a small DTO before caching:

~~~java
record CustomerCard(String id, String displayName) {}

Flux<CustomerCard> recentCustomerCards = repository.findAll()
    .map(customer -> new CustomerCard(
        customer.id(),
        customer.displayName()
    ))
    .cache(100);
~~~

A small DTO reduces the objects retained by the cache. However, if `CustomerCard` still holds a reference to the original entity or collection, that benefit vanishes. Create independent, immutable values containing only required data.

For event streams, prefer small events such as `userId`, `eventType`, `occurredAt`, and a few essential fields. Subscribers can fetch detailed payloads by ID if needed.

## 10. Managing Subscription-Bound Resources

Some items carry resources that must be closed, such as file handles, cursors, or connections. Simply dropping references to a Publisher is not always enough to close resources properly.

For synchronous resources, use `Flux.using` or `Mono.using` to tie cleanup to the subscription lifecycle:

~~~java
Flux<String> lines = Flux.using(
    () -> openReader(path),
    reader -> readLines(reader),
    reader -> closeQuietly(reader)
);
~~~

For asynchronous cleanup, you can use `usingWhen`:

~~~java
Mono<Result> result = Mono.usingWhen(
    connectionFactory.create(),
    connection -> query(connection),
    connection -> connection.close(),
    (connection, error) ->
        connection.rollback().then(connection.close()),
    connection -> connection.close()
);
~~~

This mechanism binds resource release to completion, error, and cancellation. It is helpful when a subscription may be cancelled before work finishes.

For elements filtered out or dropped from queues, certain Reactor operators support discard hooks. You can use `doOnDiscard` when the data type requires cleanup and upstream operators support discard:

~~~java
source
    .filter(this::isRequired)
    .doOnDiscard(ReferenceCountedBuffer.class, ReferenceCountedBuffer::release);
~~~

Place the hook at the appropriate position per the operator's and resource type's guidance. `doOnDiscard` is not a general cleanup mechanism for every object and does not replace `using`/`usingWhen` for resources with explicit lifecycles.

## 11. Observing and Diagnosing Retention

When memory grows, first determine whether it is a temporary load spike or prolonged retention caused by unreleased references.

Useful investigation steps:

1. Observe heap usage, Subscriber count, group count, queue depth, and cache entry count.
2. Compare heap after load subsides and after requests or screens have closed.
3. Capture a heap dump while memory remains elevated.
4. Use dominator tree and retained size views to find the objects retaining the most memory.
5. Follow reference paths to GC roots to identify which cache, sink, group, callback, or subscription is holding the objects.
6. Check whether that object still belongs to an active business lifecycle or has been retained too long.

Some indicative symptoms:

| Symptom | Where to check |
|---|---|
| Event count in heap grows over time | `cache()`, replay sinks, `collectList()` |
| Number of `GroupedFlux` instances or keys grows continuously | `groupBy()` and key cardinality |
| Old controllers remain in heap | Subscriber callbacks, closures, undisposed Disposables |
| Queues grow when downstream is slow | `publishOn`, `flatMap`, buffers, and integrated sources |
| Heap does not drop after requests finish | Per-request caches, static collections, registries, or retained subscriptions |

Do not conclude there is a memory leak from a single heap increase. Inspect which objects remain reachable, who holds the references, and whether retention duration matches policy.

## 12. Testing Bounds and Lifecycle Policies

Tests should verify observable behavior: caches replay only bounded history, subscriptions are cancelled when components close, and groups are fully consumed.

Example testing bounded cache history:

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void cacheChiPhatLaiLichSuDaGioiHan() {
    Flux<Integer> cached = Flux.range(1, 5).cache(2);

    StepVerifier.create(cached)
        .expectNext(1, 2, 3, 4, 5)
        .verifyComplete();

    StepVerifier.create(cached)
        .expectNext(4, 5)
        .verifyComplete();
}
~~~

The first Subscriber receives the full source. The second Subscriber receives only the two most recent elements kept in the cache, followed by the cached terminal signal.

Testing component subscription disposal:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.Disposable;
import reactor.core.publisher.Flux;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void dongThanhPhanHuyNguonDangTheoDoi() {
    AtomicBoolean cancelled = new AtomicBoolean();

    Disposable subscription = Flux.<Long>never()
        .doOnCancel(() -> cancelled.set(true))
        .subscribe();

    subscription.dispose();

    assertTrue(cancelled.get());
}
~~~

With `groupBy`, test a source with a finite number of keys, verifying every group is consumed and the stream completes. For long-lived sources, test cardinality limits, lifetimes, and cancellation rather than only verifying the output of a small source.

Do not rely on tests based on `System.gc()` to prove an object was reclaimed. Garbage collection has no guarantee of running at an exact moment. To diagnose retention, use heap dumps, retained size, and reference paths to GC roots.

## 13. Pre-Production Pipeline Checklist

- Do caches have explicit element limits, TTLs, or invalidation policies?
- Do replay sinks retain unbounded history?
- Is `share()` or `cache()` suited to late Subscribers' needs?
- Does `groupBy` have predictable cardinality and are all groups consumed?
- Are subscriptions disposed when requests or screens terminate?
- Do lambdas capture large request contexts, sessions, or entity graphs?
- Are queues, prefetch, concurrency, and buffers appropriately bounded?
- Is `collectList()` used on any unbounded source?
- Are resources closed on completion, error, and cancellation?
- Are metrics or heap-dump procedures in place to pinpoint retention under increased load?

Avoiding reference retention in reactive pipelines is about managing the lifecycles of data and Subscribers. Caches need bounds; replay needs proper scope; groups need controllable cardinality and must be consumed; shared sources must tie into Subscriber lifecycles; callbacks must avoid capturing unnecessary object graphs. When these boundaries are clearly designed, Java applications can leverage Mono, Flux, and source-sharing mechanisms without unexpected memory growth.
