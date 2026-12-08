# Per-Subscription State and Shared State

## A publisher can be subscribed to multiple times

In Project Reactor, `Mono` and `Flux` describe how data is emitted through a pipeline. When a subscriber calls `subscribe`, the publisher creates a subscription with its own demand and lifecycle. If the same publisher is subscribed to multiple times, subscriptions may run independently or observe a single shared source, depending on how the publisher was constructed.

This distinction directly affects state in an application. A counter, accumulator, cursor, cache, or configuration object may be created fresh per subscription, or accessed concurrently by multiple subscriptions. Without clearly defining ownership scope, state can be shared unintentionally, causing wrong results, race conditions, or data leaks between requests.

In the `REACTIVE_PROGRAMMING` module, state must be considered alongside the `Publisher`–`Subscriber` lifecycle, demand propagation, schedulers, and cancellation. A reactive pipeline can run across multiple threads or have multiple subscribers; therefore, where state is created is just as important as where it is used.

## Three common state scopes

| Scope | Lifecycle | Examples | Question to answer |
|---|---|---|---|
| Per-subscription | Created when a subscriber subscribes and ends with that subscription | Local counter, read cursor, single-execution accumulator | Does each subscriber need independent state? |
| Shared across subscriptions | Outlives a single subscription and can be accessed by multiple subscribers | Metrics, cache, configuration, service state | Does it need synchronization, per-user partitioning, or a time-to-live limit? |
| Shared publisher signals | Multiple subscribers receive signals from a single upstream execution | `share`, `publish`, `cache`, `Sinks.Many` | Should late subscribers receive history, and who owns the source lifecycle? |

The latter two scopes are frequently confused. Sharing a publisher or an emission does not automatically mean sharing a business state object. `share()` can share a single upstream subscription among active subscribers; an `AtomicLong` captured in a lambda can share a single counter across multiple independent subscriptions. These are two different decisions.

## Creating per-subscription state with defer

`defer` takes a supplier and invokes that supplier for each subscription. It is the direct way to create a publisher along with fresh state on every subscription:

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Flux;

Flux<Integer> sequencePerSubscriber = Flux.defer(() -> {
    AtomicInteger counter = new AtomicInteger();

    return Flux.range(1, 3)
        .map(ignored -> counter.incrementAndGet());
});
```

Each subscription invokes the `defer` lambda again, creating a new `AtomicInteger`. Thus, the first subscriber receives `1, 2, 3`, and the second subscriber also starts over at `1`. `AtomicInteger` in this example is not required for concurrent access protection inside a sequential subscription; it is used to make clear that a new object is created per subscription. If state is only accessed sequentially, a simple local variable is often sufficient.

If the counter is declared outside `defer`, the scope changes:

```java
AtomicInteger sharedCounter = new AtomicInteger();

Flux<Integer> sequenceSharedAcrossSubscribers = Flux.range(1, 3)
    .map(ignored -> sharedCounter.incrementAndGet());
```

`sharedCounter` is created at pipeline assembly time and captured by the lambda. Two independent subscriptions update the same counter: the first subscriber may receive `1, 2, 3`, and the next subscriber receives `4, 5, 6`. This is intentional shared state if a process-wide sequence number is needed; if you want per-request counting, the counter must be created inside `defer`.

### Distinguishing just, fromCallable, and defer

When an expression is evaluated can change state scope:

```java
Mono<Profile> captured = Mono.just(profileRepository.load(userId));

Mono<Profile> lazyPerSubscription = Mono.fromCallable(
    () -> profileRepository.load(userId)
);

Mono<Profile> publisherPerSubscription = Mono.defer(
    () -> profileClient.findById(userId)
);
```

- `Mono.just(expression)` evaluates `expression` immediately when Java constructs the publisher; subsequent subscribers receive the same precomputed value.
- `Mono.fromCallable(...)` defers the function call until subscription. With this publisher, each subscription invokes the callable again.
- `Mono.defer(...)` calls the supplier to create a publisher for each subscription; suitable when you need to choose a source, parameters, or new state at subscription time.

If `profileRepository.load` is a blocking API, `fromCallable` only defers the call; it must be scheduled on an appropriate scheduler, such as `subscribeOn(Schedulers.boundedElastic())`. Deferring execution does not turn a blocking API into a non-blocking one.

## Creating explicit state with Flux.generate

`Flux.generate` suits synchronous sources that need to maintain state across generator invocations. The overload taking a `stateSupplier` creates separate state for each subscription; the generator receives the current state and returns the next state. Each generator invocation may emit at most one `onNext` signal or one terminal signal.

```java
import reactor.core.publisher.Flux;

Flux<Integer> countdown = Flux.generate(
    () -> 3,
    (remaining, sink) -> {
        if (remaining > 0) {
            sink.next(remaining);
            return remaining - 1;
        } else {
            sink.complete();
            return remaining;
        }
    }
);
```

Each subscription starts with state `3`, emits `3, 2, 1`, and then completes. The state here is an immutable integer, so no mutable object is shared. If the generator needs a resource or mutable object, create it inside `stateSupplier` rather than capturing it from outside.

You can provide a state consumer to release resources when the generator terminates or is cancelled:

```java
import reactor.core.publisher.Flux;

Flux<Integer> values = Flux.generate(
    () -> new Cursor(),
    (cursor, sink) -> {
        if (cursor.hasNext()) {
            sink.next(cursor.next());
        } else {
            sink.complete();
        }
        return cursor;
    },
    Cursor::close
);
```

`stateSupplier` is invoked separately for each subscription; `Cursor::close` cleans up the state resource when the subscription ends. This example assumes `Cursor` is an application class with `hasNext`, `next`, and `close` methods. In real code, ensure closing the cursor is safe whether the source completes, emits an error, or is cancelled.

## Accumulating state with scanWith and reduceWith

`scan` emits intermediate accumulated values, whereas `reduce` emits only the final result when the source completes. If the seed is a mutable object, do not pass a single instance created at assembly time and let multiple subscriptions mutate it. Use `scanWith` or `reduceWith` with a supplier to create a fresh seed for each subscription.

```java
import reactor.core.publisher.Flux;

Flux<Integer> runningTotals = Flux.just(2, 3, 5)
    .scanWith(() -> 0, Integer::sum);
```

`scanWith` calls the supplier to obtain a seed for each subscription. With seed `0`, the stream emits accumulated values `0, 2, 5, 10`. If you do not want to emit the initial seed, you can drop the first output element with an appropriate operator, while considering whether the source might be empty.

For aggregations that only need the final result:

```java
import reactor.core.publisher.Mono;

Mono<Long> totalBytes = byteSizes.reduceWith(
    () -> 0L,
    (total, size) -> total + size
);
```

`reduceWith` creates a per-subscription seed and emits one result after the source completes. If the source is empty, the seed is used as the result. Immutable accumulations such as integers or `BigDecimal` are usually easier to reason about than mutating a shared collection.

## Intentional shared state

Some state needs to be updated or read concurrently by multiple subscriptions, such as process-level metrics, shared caches, lookup tables, or total request counters. When sharing mutable state, choose a data structure with appropriate concurrency protection.

```java
import java.util.concurrent.atomic.LongAdder;
import reactor.core.publisher.Flux;

LongAdder processedEvents = new LongAdder();

Flux<Event> observedEvents = eventSource
    .doOnNext(event -> processedEvents.increment());
```

`processedEvents` is created outside the pipeline, so every subscription passing through the lambda updates the same metric. `LongAdder` fits statistical counters with high concurrent updates; it optimizes for write contention and does not provide a transactionally consistent snapshot with other operations. If you need to read/write an exact value atomically or use compare-and-set, consider `AtomicLong` or an appropriate synchronization mechanism.

For keyed state, a concurrent structure can be used:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

ConcurrentHashMap<String, LongAdder> countsByTenant = new ConcurrentHashMap<>();

void record(String tenantId) {
    countsByTenant
        .computeIfAbsent(tenantId, ignored -> new LongAdder())
        .increment();
}
```

`ConcurrentHashMap` protects concurrent map accesses; `LongAdder` protects per-tenant counter updates. However, a concurrent structure does not automatically satisfy all business rules. If you need to bound the number of tenants, evict stale keys, update multiple fields atomically, or persist state across restarts, you need lifecycle policies and an appropriate storage mechanism.

### Avoiding unintended capture of mutable state

Lambdas in a pipeline are usually created once at assembly time and can be reused across many subscriptions. If a lambda captures a mutable collection or counter, that object becomes shared state even if the author assumed each subscriber had its own pipeline.

```java
import java.util.ArrayList;
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

// Shared state because it is created outside the publisher:
List<String> seen = new ArrayList<>();
Flux<String> unsafe = source.doOnNext(seen::add);

// Fresh state for each subscription:
Flux<List<String>> isolated = Flux.defer(() -> {
    List<String> localSeen = new ArrayList<>();
    return source
        .doOnNext(localSeen::add)
        .then(Mono.fromCallable(() -> List.copyOf(localSeen)));
});
```

The first example can cause a race condition if multiple subscriptions run concurrently and add to the `ArrayList` at the same time. The second creates the list inside `defer`, so each subscription gets its own list. `then(...)` only creates the result after the source completes; if the source is infinite, that result will never be emitted. In practice, if you need to store elements from an unbounded source, you must set limits or process in batches.

Not all mutable state is wrong. Mutable state can be appropriate when it has a clear owner, proper synchronization, and a bounded lifecycle. The problem lies in implicit sharing across multiple subscriptions or threads without protective rules.

## Sharing a single execution with share and publish

A cold publisher normally re-executes the source for each subscription. If multiple subscribers need to listen to the same live event stream, the upstream subscription can be shared:

```java
import reactor.core.publisher.Flux;

Flux<Event> sharedEvents = eventSource.events().share();

sharedEvents.subscribe(this::updateDashboard);
sharedEvents.subscribe(this::updateMetrics);
```

Active subscribers can receive signals from a single upstream execution. `share()` fits live streams when multiple parties need to observe the same events. It does not keep history to replay past `onNext` signals to late subscribers. When no subscribers remain, the upstream source may be cancelled via reference counting; a new subscriber may trigger a new connection depending on the source's behavior.

`publish()` creates a `ConnectableFlux`, allowing subscribers to register first and then explicitly calling `connect()` to start the source. This is useful when you need to guarantee multiple recipients are ready before emitting data. Connecting returns a `Disposable`, which should be managed for long-lived sources.

## Caching shared results and replaying signals

`cache()` has different semantics from `share()`: it stores emitted signals so later subscribers can receive them. With `Mono`, this is a common way to share the result of an expensive call for a period of time:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<ExchangeRate> sharedRate = Mono.defer(
        () -> exchangeClient.fetchRate("USD", "VND"))
    .cache(Duration.ofSeconds(30));
```

Subscribers while the cache is valid receive the same loaded result; the source does not need to be called again for every subscriber. After the TTL expires, a new subscription can trigger a fresh load. `Mono.cache()` can also cache empty or error signals; decide whether errors should be replayed and place retries before or after the cache according to your goal.

With `Flux`, `cache` can retain emitted elements to replay to new subscribers. If the source is infinite, retaining the entire history can cause memory to grow continuously. Use a cache with an appropriate limit/TTL or a non-replaying live sharing mechanism if late subscribers do not need history.

| Mechanism | Shared upstream | Replays past data | Lifecycle to manage |
|---|---|---|---|
| `share()` | Active subscribers share one source | Does not replay `onNext` history | Ref-count and source cancellation |
| `publish().connect()` | Multiple subscribers use a manually controlled connection | No automatic replay | Connection `Disposable` handle |
| `cache()` | One execution is shared within the cache scope | Yes, according to cached signals | TTL, capacity, and caching of errors/empty |

## Publishing shared events with Sinks

When an application needs to actively emit events to multiple subscribers, Reactor provides `Sinks`. A multicast sink can broadcast signals to currently subscribed subscribers:

```java
import reactor.core.publisher.Sinks;

Sinks.Many<DomainEvent> eventBus = Sinks.many()
    .multicast()
    .onBackpressureBuffer();

eventBus.asFlux().subscribe(this::updateDashboard);
eventBus.asFlux().subscribe(this::updateAuditView);

Sinks.EmitResult result = eventBus.tryEmitNext(new DomainEvent("ORDER_CREATED"));
if (result.isFailure()) {
    logger.warn("Failed to emit event: {}", result);
}
```

`asFlux()` provides the publisher for subscribers. With a multicast sink, currently active subscribers receive new events; the sink does not automatically replay history to subscribers that register later. `tryEmitNext` returns an `EmitResult`, so the application must decide how to handle failure cases such as no subscribers, a terminated sink, or non-serialized concurrent emissions.

Sinks detect certain concurrent emission cases. If multiple threads can call `tryEmitNext`, handle `FAIL_NON_SERIALIZED` by serializing emissions or using an emission API with an appropriate retry handler. Never ignore `EmitResult`, as doing so can cause the application to silently drop events.

`onBackpressureBuffer()` lets a multicast sink buffer signals when subscribers have not requested enough, but the buffer still needs bounds and proper operational policies. Do not treat a sink as a durable message broker: in-memory data can be lost when the process stops and does not replace persistent messaging or acknowledgment at the infrastructure layer.

If you need to replay partial history to new subscribers, choose a replay sink with an explicit bound, such as `Sinks.many().replay().limit(100)`. Define how many items to retain, retention duration, and the scope of data permitted to be shared.

## Context is per-subscriber data, not a global variable

Reactor `Context` provides data bound to a subscription, commonly used for request IDs, authentication info, tenant, locale, or tracing. `Context` is immutable: operators create a new context rather than mutating a global map. Each subscriber can carry a different context through the same publisher:

```java
import reactor.core.publisher.Mono;

Mono<String> requestInfo = Mono.deferContextual(context ->
    Mono.just("request=" + context.get("requestId"))
);

requestInfo
    .contextWrite(context -> context.put("requestId", "req-A"))
    .subscribe(System.out::println);

requestInfo
    .contextWrite(context -> context.put("requestId", "req-B"))
    .subscribe(System.out::println);
```

Both subscriptions use the same publisher yet receive different `requestId` values. `contextWrite` places data into the subscriber's context; `deferContextual` reads the context upstream. This is the right choice for per-request metadata without capturing mutable variables or relying on `ThreadLocal`.

Context is not a shared state store. Do not put a mutable collection inside Context and let multiple branches mutate it concurrently. Use Context for immutable per-subscription metadata; use concurrent structures or dedicated data stores for shared state.

## Schedulers and mutable state

A single subscription can hop across multiple threads when using `publishOn`, `subscribeOn`, or asynchronous publishers. Never assume callbacks always run on the same thread. If mutable state is accessed concurrently from multiple branches or callbacks, proper protection is required.

For example, `flatMap` can execute multiple inner publishers concurrently:

```java
Flux<Result> results = requests.flatMap(
    request -> remoteClient.fetch(request),
    8
);
```

If each branch only produces a local value and returns a result, combining them is usually easy to control. If branches update a captured `ArrayList` or `HashMap` from outside, there is a risk of a race condition. Use `collectList()` at the end if you want to gather pipeline results, or use a concurrent structure if shared updates are genuinely needed.

`publishOn` shifts downstream processing to the selected worker; it does not make a mutable object safe when accessed by multiple subscriptions. `Schedulers.parallel()` can run multiple tasks across multiple workers, while `boundedElastic` isolates blocking work. Choosing a scheduler is no substitute for designing state ownership scope.

`ThreadLocal` is particularly error-prone in reactive pipelines because a single subscription can resume on another thread and a single thread can serve multiple subscriptions. Use Reactor Context or integrated context propagation mechanisms instead of relying on fixed-thread assumptions.

## Testing per-subscription state and shared state

You can test per-subscription state by subscribing multiple times and verifying that each run starts from its own initial value:

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Integer> perSubscription = Flux.defer(() -> {
    AtomicInteger counter = new AtomicInteger();
    return Flux.range(1, 3).map(ignored -> counter.incrementAndGet());
});

StepVerifier.create(perSubscription)
    .expectNext(1, 2, 3)
    .verifyComplete();

StepVerifier.create(perSubscription)
    .expectNext(1, 2, 3)
    .verifyComplete();
```

Each `StepVerifier.create` creates a new subscription; the supplier in `defer` creates a new counter so both runs receive `1, 2, 3`.

Conversely, test shared state with a counter created outside the publisher:

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

AtomicInteger sharedCounter = new AtomicInteger();
Flux<Integer> sharedState = Flux.range(1, 2)
    .map(ignored -> sharedCounter.incrementAndGet());

StepVerifier.create(sharedState)
    .expectNext(1, 2)
    .verifyComplete();

StepVerifier.create(sharedState)
    .expectNext(3, 4)
    .verifyComplete();
```

The source publisher remains cold and runs again per subscription, yet the lambda shares the external `AtomicInteger`. The test confirms the captured state outlives each individual subscription. In multithreaded tests, also verify concurrency safety rather than testing only sequential value sequences.

## Choosing a state model by business requirement

| Requirement | Appropriate organization | Notes |
|---|---|---|
| Each request has its own counter or accumulator | Create inside `defer`, `generate` state supplier, or `scanWith` | Do not capture mutable state from assembly |
| Each subscription owns its own cursor or resource | Create in `using`/`usingWhen` or state supplier and clean up on termination | Cover complete, error, and cancel |
| Process-wide metrics | `LongAdder` or shared metrics registry | Avoid using metrics as a business source of truth |
| Shared data cache | Keyed cache with TTL and size limit | Partition by tenant/user if data is context-dependent |
| Multiple subscribers listen to the same live stream | `share`, `publish`, or `Sinks.Many` | Define late-subscriber behavior and connection lifecycle |
| Subscribers need previously produced results | `Mono.cache`, replay sink, or dedicated cache | Bound TTL/history and handle cached errors |
| Per-request metadata | Reactor `Context` | Use immutable values; do not treat as global mutable state |

## Common mistakes

- **Creating a counter outside `defer` while expecting per-subscriber counters:** the lambda captures the same object across all subscriptions.
- **Using `Mono.just(methodCall())` to defer a call:** Java evaluates the call immediately when constructing the publisher; use `fromCallable` or `defer` if lazy evaluation is required.
- **Using a shared mutable seed in accumulation:** multiple subscriptions may mutate the same object; use a supplier such as `scanWith` or `reduceWith` to create separate seeds.
- **Assuming `share()` replays past events:** live sharing is not replay; late subscribers may miss already emitted signals.
- **Using unbounded `cache()` on long-lived streams:** history and signals can retain memory longer than intended.
- **Assuming `AtomicInteger` solves all shared-state issues:** atomics protect single operations on a variable, but do not provide atomicity across multiple fields or entire business rules.
- **Using `ThreadLocal` in pipelines with schedulers:** threads can change between steps; use Reactor Context for per-subscription metadata.
- **Failing to clean up resource-bound state:** cancellation or errors can leave listeners, cursors, or connections dangling if the source does not tie cleanup to subscription lifecycle.
- **Using a single `BaseSubscriber` or stateful subscriber for multiple subscriptions:** internal state and subscription handles can be overwritten; create a separate instance per subscription.

## Reactive state design workflow

Before adding a variable or accumulator to a pipeline, determine who owns it and how long it lives. If the data belongs to a single subscription, create it inside `defer`, the state supplier of `generate`, `scanWith`, or `using`. If the data must be shared, choose a thread-safe structure, partitioning rules, retention period, and how concurrent subscriber updates are handled.

Next, determine whether subscribers should execute the source independently, listen to a single live stream, or receive previously computed results. Use cold publishers for independent execution; use `share`/`publish` to share live signals; use `cache` or replay when storing and replaying is needed; use `Context` for per-subscriber metadata. Finally, test multiple subscriptions, cancellation, errors, and concurrent access to confirm the state scope matches business requirements.

Clearly managing per-subscription state and shared state helps Reactor pipelines prevent cross-request data leaks, minimize race conditions, and control resource lifecycles. This is the foundation for reactive applications to handle many concurrent subscriptions while keeping data consistent and behavior predictable.
