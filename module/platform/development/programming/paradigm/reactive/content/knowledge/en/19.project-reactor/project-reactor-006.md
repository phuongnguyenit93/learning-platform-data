# ConnectableFlux, share, and cache in Managing Shared Sources

In Project Reactor, a cold publisher typically creates or executes a separate data source for each subscription. This suits cases where each consumer needs an independent query or computation. However, there are cases where multiple consumers need to observe the same data emission, such as multiple screens tracking the same event feed or multiple components using the same configuration load result. In such cases, subscribing multiple times to a cold source can create duplicate connections, requests, or tasks.

Reactor provides `ConnectableFlux`, `share()`, and `cache()` to control how multiple subscribers share a single source. These tools have different semantics regarding connection timing, disconnection, data replay, and retention of terminal signals. Choosing the right tool requires determining whether consumers need live data from the moment they subscribe or need to see older data, who owns the upstream lifecycle, and how long data stays in memory.

## 1. Why Share a Source?

A cold publisher typically starts work when a subscriber arrives. Each subscription can trigger a new execution:

~~~java
Mono<Configuration> configuration = webClient.get()
    .uri("/configuration")
    .retrieve()
    .bodyToMono(Configuration.class);

configuration.subscribe(this::updateDashboard);
configuration.subscribe(this::updateAuditView);
~~~

If this publisher is cold, two subscriptions can produce two separate HTTP requests. That may be reasonable if each consumer needs fresh independent data. But if both need the same configuration load result, calling the source twice wastes resources and can produce two different results if configuration changes between requests.

A shared source can help:

- Create only a single upstream subscription for multiple concurrently participating subscribers.
- Distribute the same event stream to multiple consumers.
- Control when the source starts running.
- Retain some or all signals so late subscribers can receive them.
- Reduce service calls or computations when multiple consumers need the same result.

However, sharing a source also changes semantics. A consumer no longer necessarily owns an independent execution. A subscriber can miss elements emitted before it subscribed; one consumer canceling its subscription can affect the upstream connection if the policy is ref-counting; cached data can become stale or inappropriate for a security context. Therefore, choose based on lifecycle and data freshness requirements.

## 2. ConnectableFlux Defers Connection Timing

The `publish()` operator turns a Flux into a `ConnectableFlux`. Calling `subscribe()` on a `ConnectableFlux` registers the consumer but does not start the upstream source on its own. The source only starts when the caller invokes `connect()`.

~~~java
ConnectableFlux<Long> sharedTicks = Flux.interval(Duration.ofSeconds(1))
    .publish();

Disposable first = sharedTicks.subscribe(
    tick -> System.out.println("A: " + tick)
);

Disposable second = sharedTicks.subscribe(
    tick -> System.out.println("B: " + tick)
);

Disposable connection = sharedTicks.connect();
~~~

Both subscribers are registered before the source starts. When `connect()` is called, Reactor establishes one upstream connection and distributes ticks to the participating subscribers. `connect()` returns a `Disposable` representing the connection; the caller can dispose it to request disconnecting the shared source.

Lifecycle model:

~~~mermaid
sequenceDiagram
    participant A as Subscriber A
    participant B as Subscriber B
    participant C as ConnectableFlux
    participant P as Upstream
    A->>C: subscribe
    B->>C: subscribe
    Note over C,P: Source not connected yet
    C->>P: connect()
    P-->>C: onNext(...)
    C-->>A: onNext(...)
    C-->>B: onNext(...)
    Note over C,P: Single shared source
~~~

### When Is Manual connect Control Needed?

`ConnectableFlux` is useful when the application wants to wait until a set of subscribers has registered before starting the source. For instance, a dashboard has multiple widgets that need to receive the same feed; the application can create the subscriptions first and then call `connect()` once the screen is ready.

It is also useful when separating pipeline assembly timing from source activation timing. The caller decides when to start, holds the connection handle, and actively disconnects when the usage scope ends.

If no component takes responsibility for calling `connect()`, subscribers will receive no data from the source. This is a common mistake when using `publish()` and forgetting the connect step.

## 3. autoConnect Connects Automatically Once Enough Subscribers Arrive

If manual `connect()` is unnecessary, you can use `autoConnect(n)`. This operator automatically connects upstream when the subscriber count reaches the threshold `n`.

~~~java
Flux<Long> sharedTicks = Flux.interval(Duration.ofSeconds(1))
    .publish()
    .autoConnect(2);
~~~

The source only starts once at least two subscribers have subscribed. This is useful when a stream should only run once all required consumers are present. With `autoConnect(1)`, the source starts when the first subscriber subscribes.

`autoConnect` fits when you want a one-time automatic activation and want the connection to remain active afterward. It is not a policy that automatically disconnects when all subscribers leave. If you need upstream to disconnect automatically when too few subscribers remain, consider `refCount` or `share`.

You can obtain the connection handle via an overload accepting a callback:

~~~java
Flux<Long> sharedTicks = Flux.interval(Duration.ofSeconds(1))
    .publish()
    .autoConnect(2, connection ->
        connectionRegistry.register(connection)
    );
~~~

This example assumes `connectionRegistry` manages the `Disposable` according to the application lifecycle. There must be a clear owner for this handle if the source can run indefinitely; otherwise, the connection may stay active longer than needed.

## 4. refCount Manages Connection by Active Subscriber Count

`refCount(n)` connects upstream when the subscriber count reaches threshold `n` and disconnects when the number of active subscribers drops below that threshold.

~~~java
Flux<Long> sharedTicks = Flux.interval(Duration.ofSeconds(1))
    .publish()
    .refCount(2);
~~~

In this example, two subscribers must participate for the source to start. If one subscriber cancels and the remaining subscriber count falls below two, the upstream connection is disconnected according to the ref-count policy.

| Mechanism | When Does It Connect? | When Subscribers Leave |
| --- | --- | --- |
| Manual `connect()` | When the caller calls `connect()` | Caller manages the connection `Disposable` |
| `autoConnect(n)` | When at least `n` subscriptions are reached | Does not auto-disconnect merely because subscriber count drops |
| `refCount(n)` | When active subscriber count reaches `n` | Disconnects when subscriber count drops below `n` |
| `share()` | When the first subscriber subscribes | Uses ref-counting to disconnect when no subscribers remain |

`refCount(1)` is commonly used to express sharing that starts on the first subscriber and disconnects when the last subscriber cancels. `share()` is shorthand for this sharing pattern in standard cases.

Some `refCount` overloads allow configuring a grace period before disconnecting. A grace period is useful when a subscriber might leave briefly and resubscribe, such as switching screens or reconnecting. During the wait window, the connection can be kept alive to avoid repeatedly recreating the source. Verify overloads and semantics against your specific Reactor version.

## 5. share Shares a Live Stream

`share()` lets multiple subscribers share a single upstream subscription. The source starts when the first subscriber joins; the connection is managed by active subscriber count. Subscribers arriving once the stream is already running typically receive only elements emitted from the time they subscribe onward.

~~~java
Flux<MarketPrice> prices = marketDataClient.prices()
    .share();

Disposable screenA = prices.subscribe(this::renderPrice);
Disposable screenB = prices.subscribe(this::updateWatchlist);
~~~

Two concurrently active consumers can receive data from one upstream source. If screen B subscribes after some prices have already been emitted, B does not automatically receive older prices. `share()` focuses on live distribution, not retaining history.

### Which Data Suits share?

Suitable examples:

- Price feeds or telemetry where current consumers only need new updates.
- A shared event source for multiple open widgets.
- A polling source shared while at least one consumer is present.
- A transient notification stream where late subscribers do not need history.

If each consumer needs full history or needs the latest value immediately upon subscribing, `share()` alone does not suffice. Consider `replay`, `cache`, or a snapshot from a state store.

### share Is Not a Cache

`share()` does not save emitted elements to replay for late subscribers. Nor does it guarantee a result remains stored after all subscribers leave. If the connection is closed and a new subscription appears later, the source may be resubscribed according to ref-count lifecycle rules. Do not rely on `share()` to store results or ensure data survives restarts.

## 6. cache Stores Signals to Replay to Later Subscribers

`cache()` turns a publisher into a shared source that retains signals. When the first subscriber triggers the source, Reactor subscribes upstream and caches the signals; subsequent subscribers can receive the stored signals instead of triggering a new upstream execution.

With `Mono`, `cache` is often suitable for sharing a single result:

~~~java
Mono<Configuration> cachedConfiguration = configClient.load()
    .cache();
~~~

The first subscriber triggers loading the configuration. Subsequent subscribers receive the cached signal. For `Mono`, the cached signal can be a value, empty completion, or an error. Thus, `cache()` does not only store successful results.

You can bound how long a result is retained:

~~~java
Mono<Configuration> cachedConfiguration = configClient.load()
    .cache(Duration.ofMinutes(2));
~~~

After the cache TTL expires, a subsequent subscription can trigger a fresh load. The TTL must match the data's rate of change and freshness requirements. If data changes faster than two minutes, consumers may receive stale configuration within the TTL window.

### Cache for Flux

For `Flux`, `cache` can store emitted signals so new subscribers receive the retained history. Some overloads allow limiting the number of history elements:

~~~java
Flux<AuditEvent> recentEvents = auditEventSource
    .cache(100);
~~~

New subscribers can receive up to the 100 most recent cached elements, along with the terminal signal if the source has terminated. Unbounded-history `cache()` can retain all elements for the source's lifetime; with an infinite stream, this can cause unbounded memory growth. Use unbounded history caching only for finite sources of controlled size.

## 7. Distinguishing share, replay, and cache

These three usages are often confused because all three can make multiple subscribers observe the same source.

| Mechanism | Current Subscribers | Late Subscribers | Data Retention |
| --- | --- | --- | --- |
| `share()` | Receive new elements from shared source | Usually receive only elements emitted after joining | Does not replay history |
| `replay()` via `ConnectableFlux` | Receive new elements | Can replay history up to replay limit | Retains signals per replay policy |
| `cache()` | Share the source execution | Receive cached signals | Retains signals per chosen semantics and limits |

Example using bounded replay:

~~~java
ConnectableFlux<AuditEvent> replayed = auditEventSource
    .replay(50);

replayed.connect();
~~~

The source is connected and keeps up to the 50 most recent elements for late subscribers. With `replay()`, choose an appropriate bound; replaying full history of an infinite source carries the same risk of memory growth as unbounded caching.

`replay()` on `ConnectableFlux` lets you control connection timing just like `publish()`, while differing by replaying retained elements. `cache()` is more convenient when you want the source to start automatically on the first subscription and store signals for subsequent subscriptions. If manual connection management is needed, a replay `ConnectableFlux` may fit better.

## 8. Cache and Cancellation Have Different Semantics from Ref-Count

With `share()`/`refCount`, the number of active subscribers governs when upstream is connected or disconnected. When the last subscriber cancels, ref-count can cancel upstream.

With `cache()`, the goal is to capture and store signals for replay. Especially with `Mono.cache`, once the first subscription triggers the source, loading and caching the signal is not canceled merely because the first subscriber disposes. This ensures subsequent subscribers can still receive the result, but it also means callers must not use `cache` as a lifecycle mechanism for a source that must stop immediately when no consumers remain.

Choose by ownership:

- If the source should only run while consumers are present and must stop when the last consumer leaves, use `share()` or `refCount`.
- If the source should start on the first consumer and continue producing data to retain for later subscribers, consider `cache()` with appropriate bounds.
- If the caller wants to decide when to connect and disconnect the source, use `ConnectableFlux` together with its `Disposable` handle.

For `Flux.cache`, check the semantics of the specific overload and Reactor version before relying on cancellation or TTL behavior. Do not assume `cache` shares the same lifecycle as ref-count.

## 9. Placement of retry, timeout, and fallback

Operator order directly determines whether errors are cached or retried. For example:

~~~java
Mono<Configuration> retriedThenCached = configClient.load()
    .retry(2)
    .cache(Duration.ofMinutes(1));
~~~

Here, `retry` comes before `cache`. The source can be retried according to the retry policy; the final signal after retries is cached. Subsequent subscribers receive the cached result or error during the TTL.

Conversely:

~~~java
Mono<Configuration> cachedThenRetried = configClient.load()
    .cache(Duration.ofMinutes(1))
    .retry(2);
~~~

If the cache has stored an error, a `retry` placed afterward may resubscribe to the cache and receive the same stored error again, rather than issuing a new source request. Thus, `retry` placed after `cache` typically does not retry the source in the way readers might expect.

Fallback should also be placed according to intended semantics:

~~~java
Mono<Configuration> configuration = configClient.load()
    .onErrorResume(error -> loadDefaultConfiguration())
    .cache(Duration.ofMinutes(1));
~~~

This pattern caches the fallback result as well. If fallback should only apply per consumer, place error handling after `cache` instead of caching the recovered result. Operator placement must clearly reflect whether fallback is part of the shared data or each consumer's individual policy.

A `timeout` placed before `cache` can cause the timeout error itself to be cached; a `timeout` placed after `cache` bounds an individual consumer's wait time without necessarily altering the cached source result. Determine whether the timeout belongs to the data-loading operation or to each consumer's wait requirement.

## 10. Cache Does Not Solve Invalidation Automatically

Cache only holds signals according to the configured policy. It does not know when business data changes. For frequently changing data, you need an invalidation or refresh strategy:

- Short TTL to limit how long stale data is used.
- Refresh the cache when a configuration-change event arrives.
- Create a new cached publisher when the data version changes.
- Use an external cache with explicit keys, TTL, and invalidation if managing multiple entities.
- Read fresh state from the primary source when high freshness is required.

Do not cache mutable or evolving data indefinitely without a refresh mechanism. A cache that retains an error indefinitely can also turn a transient failure into a persistent error for all subsequent subscribers.

## 11. Memory Risks and Shared Data

Sharing and caching reduce duplicate work, but can extend object lifetimes. If a cache holds a mutable object, multiple subscribers can receive the same reference and mutate data that another consumer is reading. Prefer immutable DTOs or copy data at the consumer boundary if modification is needed.

For data depending on tenant, user, or access permissions, do not share a single cached publisher across different contexts if the cache key does not represent the full scope. For example, do not use a global `Mono<UserProfile>` variable to cache the current user's profile; another subscriber could receive the wrong user's data. Key caches by tenant/user or tie them to an appropriate request/session lifecycle.

Key risks:

- Unbounded cache: retains too many elements or object graphs on the heap.
- Overly long TTL: consumers receive stale data.
- Missing invalidation: updates from the primary source are not reflected.
- Error caching: transient errors are replayed to many consumers.
- Sharing mutable objects: one consumer modifies data used by another consumer.
- Wrong security scope: data from one tenant/user leaks to another tenant/user.
- Infinite sources: replaying or caching an entire continuous stream causes memory growth.

## 12. Examples of Choosing a Mechanism by Problem

### Multiple Widgets Viewing One Live Feed

~~~java
Flux<MarketPrice> livePrices = marketDataClient.prices()
    .share();
~~~

Choose `share()` if widgets only need new prices from when they join and the source should stop when no widgets remain subscribed. If new widgets need the latest price immediately, combine with a snapshot or replay latest.

### A Shared Configuration Load for a Short Period

~~~java
Mono<Configuration> configuration = configClient.load()
    .cache(Duration.ofMinutes(2));
~~~

Choose `Mono.cache(Duration)` if multiple consumers need the same result within the TTL. Clarify whether caching includes errors/empty and whether the TTL meets freshness needs.

### A Source Starting Only When Two Consumers Are Ready

~~~java
Flux<Alert> alerts = alertSource.alerts()
    .publish()
    .autoConnect(2);
~~~

Choose `autoConnect(2)` if the source should only start once two subscribers have registered and does not need to disconnect merely because subscribers leave. If automatic disconnection when subscriber count drops is needed, use `refCount(2)`.

### Controlling a Source by Component Lifecycle

~~~java
ConnectableFlux<Metric> metrics = metricSource.metrics()
    .publish();

Disposable connection = metrics.connect();

// When the component owning the source shuts down:
connection.dispose();
~~~

Choose manual connection if the component has explicit responsibility for starting and stopping the source. Do not lose the connection handle if the source can run indefinitely.

## 13. Testing Source Sharing

You can use `AtomicInteger` to count how many times a cold source is subscribed to. For example, `cache()` should trigger the source only once while the cache remains valid:

~~~java
AtomicInteger subscriptions = new AtomicInteger();

Mono<Integer> cached = Mono.fromSupplier(() -> {
    subscriptions.incrementAndGet();
    return 42;
}).cache();

StepVerifier.create(cached)
    .expectNext(42)
    .verifyComplete();

StepVerifier.create(cached)
    .expectNext(42)
    .verifyComplete();

assertEquals(1, subscriptions.get());
~~~

The test verifies that two sequential subscribers receive the same value and the supplier is called only once. You can add tests for empty and error to verify that terminal signals are also cached according to `Mono.cache` semantics.

### Testing ConnectableFlux

~~~java
ConnectableFlux<Integer> connectable = Flux.range(1, 3)
    .publish();

List<Integer> firstValues = new ArrayList<>();
List<Integer> secondValues = new ArrayList<>();

connectable.subscribe(firstValues::add);
connectable.subscribe(secondValues::add);

Disposable connection = connectable.connect();

assertEquals(List.of(1, 2, 3), firstValues);
assertEquals(List.of(1, 2, 3), secondValues);

connection.dispose();
~~~

Both subscribers subscribe before `connect`, so both receive all three elements. With a finite synchronous source, the source may complete immediately during the `connect()` call. With an infinite source, retain the connection handle and dispose it when the test finishes so background work is not left running.

### Testing share and Subscriber Lifecycle

With `share()`, verify how many times the source is subscribed to, behavior when the first subscriber arrives, when the last subscriber cancels, and when a new subscriber joins afterward. You can use `TestPublisher`, `doOnSubscribe`, and `doOnCancel` to observe the lifecycle. Control subscription/emission order explicitly; do not use `Thread.sleep` to assume a subscriber has joined in time.

Cases to cover:

1. Two active subscribers share a single upstream emission.
2. A late subscriber does not receive history when using `share()`.
3. The last subscriber canceling causes ref-count to disconnect upstream as configured.
4. A new subscriber after disconnection triggers a new lifecycle per the semantics of the version in use.
5. `autoConnect(n)` does not connect before reaching the threshold.
6. Cache replays value, empty, or error according to the selected policy.
7. TTL expiration triggers reloading the source as expected.
8. Retry placed before/after cache behaves consistently with the error policy.

## 14. Quick Selection Table

| Requirement | Suitable Mechanism |
| --- | --- |
| Register multiple subscribers first and manually decide when to start the source | `publish()` + `connect()` |
| Automatically connect once enough subscribers arrive and keep connection afterward | `autoConnect(n)` |
| Connect when enough subscribers arrive and disconnect when count drops below threshold | `refCount(n)` |
| Live sharing, connect on first subscriber and disconnect when no consumers remain | `share()` |
| Replay retained history to late subscribers while controlling connect manually | `replay()` + `connect()` |
| Cache a Mono result for reuse, optionally with TTL | `Mono.cache(...)` |
| Cache partial Flux history | `Flux.cache(history)` or bounded replay |
| Need data to survive restarts or be shared across instances | External cache/broker/store, not only in-memory Reactor |

## 15. Common Mistakes

- Calling `publish()` and forgetting `connect()`: the source never starts, so subscribers receive no data.
- Using `autoConnect` and expecting the source to stop on its own: `autoConnect` is not a ref-count policy; manage the connection or use `refCount`/`share`.
- Using `share()` when history replay is required: late subscribers do not automatically receive previously emitted elements.
- Using unbounded `cache()` for an infinite source: history can accumulate on the heap and grow indefinitely.
- Assuming `cache` stores only successful values: `Mono.cache` can cache empty and error as well.
- Placing `retry` after `cache` and expecting the source to re-run: cache may replay the stored error; retry may repeat on the same error signal.
- Omitting TTL or invalidation: consumers can receive stale data for a long time.
- Sharing caches across multiple tenants/users: risks serving wrong data or violating access boundaries.
- Putting mutable objects in a cache: multiple subscribers can observe the same mutated object.
- Failing to manage the `Disposable` from `connect`: infinite sources can keep running after the owning component shuts down.
- Treating `cache` as persistent storage: in-memory cache is lost when the process stops and does not replace a database/event store.

## 16. Checklist for Choosing and Operating Shared Sources

Before choosing an operator, determine:

1. Does each subscriber need an independent execution, or do all share one execution?
2. Do late subscribers need history, the latest value, or only future data?
3. Who decides when the source connects?
4. When the last subscriber cancels, should upstream keep running or stop?
5. Is the source finite or infinite? Are history and memory bounded?
6. What TTL, invalidation, or event-driven refresh does the cache need?
7. Should value, empty, and error be cached the same way?
8. Should retry and fallback be placed before or after cache for the intended semantics?
9. Does the data depend on tenant, user, or access permissions?
10. Who owns the connection `Disposable` and is responsible for disposing it?
11. Do tests verify subscription count, replay, disconnect, TTL, and terminal signals?

`ConnectableFlux` allows explicit control over connection timing; `autoConnect` connects automatically when enough subscribers arrive; `refCount` and `share` tie source lifecycle to active consumer count; `cache` stores signals to replay to later subscribers. They solve distinct needs. Choose based on how data must be shared, when consumers join, cancellation policy, and retention duration. Bounding caches, managing connection handles, protecting data scope, and testing lifecycles will keep shared Reactor sources resource-efficient while preserving application semantics.
