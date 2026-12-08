# Does Each Subscription Create an Execution or Share One Source

In Reactive Streams, every call to `subscribe` creates a distinct subscription between the corresponding publisher and subscriber. However, that does not mean every subscription launches an independent data source. The outcome depends on how the publisher is constructed: a *cold* source usually creates a new data stream per subscriber, whereas a *hot* source can emit an ongoing stream of events for multiple subscribers to observe together.

This difference directly affects the number of service calls, whether past data is replayed, how subscriptions are cancelled, and how backpressure is coordinated. In the `REACTIVE_PROGRAMMING` module, learners practice asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while using `Mono`, `Flux`, operators, schedulers, error handling, and Java pipeline testing. Understanding subscription lifecycles properly helps choose the right source-sharing strategy for each pipeline.

## 1. Two Questions to Separate

When multiple subscribers exist, distinguish two things:

- **Downstream subscription:** each subscriber has its own `Subscription` and can call `request(n)` and `cancel()` independently.
- **Upstream subscription:** the publisher may create a new subscription to the source for each subscriber, or share a single upstream subscription across multiple subscribers.

Thus, two subscribers always have two separate downstream relationships, yet they can receive data together from a single upstream execution.

```text
Cold: each subscriber has its own source execution

Subscriber A <-- Subscription A <-- Source run 1
Subscriber B <-- Subscription B <-- Source run 2

Shared: multiple subscribers share one source execution

Subscriber A <-- Subscription A --+
                                  +--> Single upstream subscription --> Source
Subscriber B <-- Subscription B --+
```

The shared diagram illustrates how an upstream source is shared. Each subscriber still maintains its own downstream demand and lifecycle; the publisher is responsible for distributing signals according to the policy of the operator or sink.

## 2. Cold Sources: Each Subscriber Gets Its Own Data Stream

A cold publisher typically begins creating or fetching data when a subscriber arrives. Each new subscription creates a new upstream execution, and that subscriber receives its own sequence of data, usually starting from the beginning.

Sources like `Flux.range`, `Flux.fromIterable`, and `Mono.fromCallable` usually fit this model. Example:

```java
AtomicInteger execution = new AtomicInteger();

Flux<Integer> cold = Flux.defer(() -> {
    int runId = execution.incrementAndGet();
    System.out.println("Start source run " + runId);
    return Flux.range(1, 3)
        .map(value -> runId * 10 + value);
});

cold.subscribe(value -> System.out.println("A: " + value));
cold.subscribe(value -> System.out.println("B: " + value));
```

Each `subscribe` invokes the supplier inside `defer` once. Subscriber A receives `11, 12, 13`; subscriber B receives `21, 22, 23`. The source is created separately for each subscription.

### `defer` and Data Creation Timing

Not every expression placed next to `Mono` or `Flux` executes when a subscriber subscribes. Example:

```java
Mono<Profile> eager = Mono.just(loadProfile());

Mono<Profile> lazy = Mono.defer(() ->
    Mono.just(loadProfile())
);
```

`loadProfile()` inside `Mono.just(loadProfile())` is called immediately when the expression constructing the publisher runs. Subsequent subscribers receive the value captured at assembly time. `Mono.just` does not re-invoke `loadProfile()` for each subscriber.

With `Mono.defer`, the supplier is called upon subscription; each subscription invokes the supplier once. `Mono.fromCallable` is also suitable when you want to execute a synchronous call per subscription:

```java
Mono<Profile> lazyCall = Mono.fromCallable(this::loadProfile);
```

If `loadProfile` is a blocking operation, place it on a scheduler meant for blocking tasks, for example:

```java
Mono<Profile> profile = Mono.fromCallable(this::loadProfile)
    .subscribeOn(Schedulers.boundedElastic());
```

### When Should You Choose Cold?

- Each user or request needs its own result.
- Each subscriber must read the entire data from the beginning.
- An operation needs to re-execute per subscription, such as a query tied to an individual context.
- Cancelling one subscription should only affect its corresponding execution.

Pay attention to side effects. If a cold `Mono` wraps a database write, subscribing twice may execute the write twice. If a cold `Flux` calls an external API, each subscriber may generate another network request. Calling `subscribe` multiple times can therefore increase cost or repeat business operations.

## 3. Hot Sources: Subscribers Join an Ongoing Event Stream

A hot source represents an event stream that exists independently of individual subscribers. An event may be emitted when no subscriber is present or before a new subscriber joins. Later subscribers typically only receive events from the time they join, unless the source has a mechanism to store and replay history.

Common examples include mouse events, price updates, connection status notifications, or events from a message broker. In Reactor, `Sinks` can be used to create an actively emitting source:

```java
Sinks.Many<String> bus = Sinks.many()
    .multicast()
    .onBackpressureBuffer();

Flux<String> liveEvents = bus.asFlux();

liveEvents.subscribe(value -> System.out.println("A: " + value));

Sinks.EmitResult first = bus.tryEmitNext("order-created");
if (first != Sinks.EmitResult.OK) {
    throw new IllegalStateException("Cannot emit first event: " + first);
}

liveEvents.subscribe(value -> System.out.println("B: " + value));

Sinks.EmitResult second = bus.tryEmitNext("order-shipped");
if (second != Sinks.EmitResult.OK) {
    throw new IllegalStateException("Cannot emit second event: " + second);
}
```

Subscriber A receives both `order-created` and `order-shipped`. Subscriber B joins after the first event and therefore only receives `order-shipped`. This multicast sink emits to current subscribers; it does not automatically replay the full history to late subscribers.

### Hot Does Not Necessarily Mean Dropping All History

If new subscribers need a portion of the most recent history, a replay sink can be used:

```java
Sinks.Many<String> recentEvents = Sinks.many()
    .replay()
    .limit(2);

recentEvents.tryEmitNext("created");
recentEvents.tryEmitNext("paid");
recentEvents.tryEmitNext("shipped");

recentEvents.asFlux().subscribe(System.out::println);
```

A subscriber that subscribes later will receive the two most recent events (`paid`, `shipped`) and then continue receiving new events. Limiting history helps control memory usage and clearly defines which data can still be replayed.

## 4. Sharing a Cold Source Using `publish`, `share`, and `cache`

A cold source can be turned into a shared source. In that case, multiple subscribers participate in a single upstream execution instead of each launching a separate run. Sharing operators have different connection and history-retention policies.

### `publish`: Proactively Deciding When to Connect

`publish()` creates a `ConnectableFlux`. Subscribers can subscribe beforehand, and then the application calls `connect()` to start the upstream source:

```java
ConnectableFlux<Integer> connectable = Flux.range(1, 3)
    .doOnSubscribe(s -> System.out.println("Upstream subscribed"))
    .publish();

connectable.subscribe(value -> System.out.println("A: " + value));
connectable.subscribe(value -> System.out.println("B: " + value));

connectable.connect();
```

The source is subscribed to only when `connect()` is called. Because both A and B subscribed before connecting, both receive values `1, 2, 3` from the same upstream execution. If a subscriber arrives after the source has already emitted some elements, `publish()` does not automatically replay earlier elements.

`connect()` is useful when the application needs precise control over when emission begins, such as waiting until all observing subscribers are ready.

### `share`: Auto-Connecting When a Subscriber Arrives

`share()` shares an upstream subscription across subscribers joining a running source. The source connects when the first subscriber arrives. For an active source, late subscribers join the ongoing stream and do not receive events emitted prior to their subscription time.

```java
Flux<Long> sharedClock = Flux.interval(Duration.ofMillis(500))
    .doOnSubscribe(s -> System.out.println("Clock source subscribed"))
    .share();

Disposable first = sharedClock.subscribe(value ->
    System.out.println("A: " + value)
);

Disposable second = sharedClock.subscribe(value ->
    System.out.println("B: " + value)
);
```

Two subscribers observe a single running clock source together. Each subscriber can cancel its subscription via `dispose()`. When the last subscriber leaves an active source, the `refCount` mechanism underneath `share()` can disconnect the upstream subscription. For a finite source that has already terminated, the terminal signal behavior and lifecycle of that connection should be considered separately.

### `autoConnect` and `refCount`: Controlling Connection Lifecycle

You can adjust the number of subscribers required before the source starts:

```java
Flux<Event> sharedAfterTwoSubscribers = eventSource
    .publish()
    .autoConnect(2);
```

`autoConnect(2)` connects upstream once two subscribers are present. After connecting, it does not automatically disconnect just because the subscriber count drops below two.

If you want to connect and disconnect based on the number of active subscribers, use `refCount`:

```java
Flux<Event> sharedWhileObserved = eventSource
    .publish()
    .refCount(2);
```

With `refCount(2)`, the source connects when the subscriber count reaches two and disconnects when the subscriber count drops below the threshold. `share()` is shorthand for sharing with a one-subscriber threshold. Some `refCount` overloads allow adding a grace period before disconnecting to avoid repeated reconnections when subscribers arrive and leave closely together.

### `cache`: Execute Once and Replay Results

`cache()` retains received signals so later subscribers can receive them again. The first subscriber triggers the source; subsequent subscribers receive cached data and continue receiving new signals if the source is still active.

```java
Mono<Configuration> cachedConfig = Mono.fromCallable(this::loadConfiguration)
    .cache();

cachedConfig.subscribe(config -> System.out.println("A: " + config));
cachedConfig.subscribe(config -> System.out.println("B: " + config));
```

With `Mono.cache()`, the terminal result of the source is stored so subsequent subscriptions receive it again. This can avoid re-invoking a configuration load operation, though it also means data can become stale if the configuration changes.

With `Flux`, you can bound the number of retained history elements:

```java
Flux<Event> recent = eventSource.cache(100);
```

Late subscribers receive at most the 100 most recently stored elements and then follow new elements. Consider a TTL or history limit when data can grow continuously. An unbounded `cache()` on an infinitely long `Flux` can retain too much data in memory.

## 5. Comparing the Options

| Source creation approach | Upstream execution | Late subscriber | Shared lifecycle |
|---|---|---|---|
| Cold publisher | Each subscriber usually creates a separate execution. | Receives its own data sequence, usually from the start. | Each subscription has its own upstream lifecycle. |
| Hot multicast | Source emits according to an ongoing event stream. | Usually only receives events from the moment of joining. | Source can continue emitting independently of a specific subscriber. |
| `publish().connect()` | Once per connection. | Does not automatically receive previously emitted signals. | Application explicitly calls `connect()`. |
| `share()` | Shares an active upstream run. | Joins the remainder of the stream. | Auto-connects; may disconnect when the last subscriber leaves a running source. |
| `publish().autoConnect(n)` | Once after reaching the subscriber threshold. | Receives data from the moment of joining. | Connects after the threshold and stays connected afterward. |
| `publish().refCount(n)` | Once during each connected phase. | Receives data from the moment of joining. | Connects upon reaching threshold, disconnects when subscriber count drops below threshold. |
| `cache()` | Source is triggered to populate cache; later subscribers use stored data. | Replays history within cache bounds. | History is retained according to cache/TTL policy. |

Do not choose based solely on execution count. Determine whether subscribers need the full data or only new events, what the source cost is, and when the source is allowed to stop.

## 6. Backpressure When Multiple Subscribers Share a Source

Each subscriber still has its own demand. For example, subscriber A calls `request(10)` while subscriber B has only called `request(1)`. When two subscribers share one upstream source, the publisher must coordinate their demands according to the sharing policy.

With backpressure-aware multicast operators like `publish` and `share`, subscriber demand can influence the upstream emission rate. A slow subscriber may cause the source to pause or increase the number of queued elements, depending on the operator and configuration. With `Sinks`, behavior also depends on the sink type and overflow strategy.

Common options include:

- **Buffer:** holds elements for slow subscribers; capacity must be bounded or an overflow policy defined.
- **Drop:** discards elements that cannot be delivered downstream according to the chosen policy; suitable only if event loss is acceptable to the business logic.
- **Latest:** retains the most recent value, suitable for state where newer values supersede older ones such as temperature or current location.
- **Error:** signals an error when no more data can be accepted.

For order, payment, or audit events, dropping events can corrupt business data. Choose a bounded buffer, durable storage, or producer throttling. For continuous state data, `LATEST` is sometimes preferable because the subscriber only needs the latest state.

Cancelling a downstream subscription must also be understood in a shared context. With a cold source, cancelling a subscriber usually cancels that subscriber's own upstream execution. With `share`/`refCount`, cancelling one subscriber should not stop the source while other subscribers remain active; the source disconnects according to the configured lifecycle threshold. With `autoConnect`, the connection may continue even when no subscribers remain. With cache, the goal is to retain results for future subscriptions, so cancellation and caching policies differ from direct sharing.

## 7. Testing Execution Count and Replay Behavior

You can use `AtomicInteger` to observe how many times a supplier is invoked, combined with `StepVerifier` to verify the results.

### Cold: Each Subscription Calls the Supplier Once

```java
AtomicInteger executions = new AtomicInteger();

Mono<Integer> cold = Mono.defer(() ->
    Mono.just(executions.incrementAndGet())
);

StepVerifier.create(cold)
    .expectNext(1)
    .verifyComplete();

StepVerifier.create(cold)
    .expectNext(2)
    .verifyComplete();

assertEquals(2, executions.get());
```

Two verifications create two subscriptions, so the supplier is called twice.

### Cache: Subscriptions Share the Loaded Result

```java
AtomicInteger loads = new AtomicInteger();

Mono<Integer> cached = Mono.defer(() ->
    Mono.just(loads.incrementAndGet())
).cache();

StepVerifier.create(cached)
    .expectNext(1)
    .verifyComplete();

StepVerifier.create(cached)
    .expectNext(1)
    .verifyComplete();

assertEquals(1, loads.get());
```

The first subscription triggers the supplier. The second subscription receives the cached result, so `loads` remains equal to one.

When testing `share()` or a multicast sink, test subscriber join timing as well. A useful test should verify which events the first subscriber receives, which events a late subscriber misses, and whether the source stops when the last subscriber cancels. For asynchronous sources, use a virtual scheduler or appropriate synchronization signals to avoid depending on nondeterministic runtime timing.

## 8. Real-World Scenario: Multiple Screens Tracking Order Status Together

A service receives order status events from a message broker. Multiple admin screens track the same order simultaneously. Each screen does not need its own broker connection; they need to observe the same update stream while the screen is active.

One possible design is as follows:

1. Create an adapter source from the message broker that emits events via hot multicast.
2. Share the upstream subscription within the scope of an order or a group of observing subscribers.
3. Each screen has its own downstream subscription and can cancel when the user leaves the screen.
4. If a newly opened screen needs the current state immediately upon opening, provide a snapshot or bounded replay before continuing to receive new events.
5. Choose a backpressure policy so a slow subscriber neither causes loss of critical data nor lets buffers grow unboundedly.

Another option is to keep the repository source cold when each request needs to load an independent snapshot, then combine the snapshot with a hot stream containing subsequent updates. This cleanly separates two needs: retrieving the current state and tracking new events.

## 9. Process for Choosing a Subscription Model

Before calling `subscribe` in multiple places, answer in order:

1. Does each subscriber need to receive all data from the beginning? If yes, keep the source cold.
2. Does the source represent ongoing events that subscribers only need to observe from when they join? If yes, use hot multicast.
3. Do multiple concurrent subscribers need to share a single upstream call? Consider `share`, `publish`, or `refCount`.
4. Do late subscribers need to receive history? Consider `replay` or `cache` with an appropriate limit/TTL.
5. When the last subscriber leaves, should the source continue or stop? Choose `autoConnect`, `refCount`, or the corresponding sink lifecycle.
6. If a subscriber processes slowly, should the source buffer, drop, keep latest, or error? Choose a policy based on data requirements and resource limits.

An important practical principle is to call `subscribe` only at the boundary where processing truly needs to begin or connect to an external system. In most application pipelines, return `Mono` or `Flux` so the calling layer decides when and how many times to subscribe. Calling `subscribe` prematurely inside a service can take away lifecycle, error, and backpressure control from the consuming layer.

By clearly distinguishing downstream subscriptions from upstream subscriptions, designers can decide precisely when separate execution is needed, when a source should be shared, and when history must be replayed. This forms the basis for managing cost, consistency, and lifecycles of reactive pipelines.
