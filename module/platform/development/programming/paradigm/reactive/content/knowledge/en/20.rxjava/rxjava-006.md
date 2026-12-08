# Choosing Equivalent Operators and Semantic Differences

When migrating a pipeline between Reactor and RxJava, identical operator names do not guarantee identical behavior in every case. Both libraries are built on the reactive model and share many similar transformations, yet their type systems, backpressure, ways of representing empty sources, and certain scheduler or error details differ. Choosing an equivalent operator should start from the data and signal contract the application intends, and only then map to the target library's API.

This lesson belongs to the **RxJava** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure mechanisms; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is comparing Reactor with RxJava 3, identifying equivalent operators, and checking differences that can alter outcomes when migrating pipelines.

After this lesson, you can:

- Map Reactor source types to the appropriate RxJava source types.
- Choose the right operators for map, flatMap, zip, fallback, and error handling.
- Distinguish Reactor's `subscribeOn`/`publishOn` from RxJava's `subscribeOn`/`observeOn`.
- Identify differences between `Flowable` and `Observable` regarding backpressure.
- Preserve semantics when a source is empty, errors, emits multiple elements, or is canceled.
- Design equivalent tests using `StepVerifier`, `TestObserver`, and `TestSubscriber`.

## 1. Start With the Source Type, Not the Operator Name

Reactor and RxJava have different Publisher types. Before replacing an operator, determine how many elements the source can emit and whether it supports backpressure.

| Need | Reactor | RxJava 3 | Semantics to preserve |
|---|---|---|---|
| Zero or one element | `Mono<T>` | `Maybe<T>` | Can complete empty or emit one value. |
| Exactly one element or error | No direct dedicated type; `Mono<T>` can still be empty | `Single<T>` | `Single` must emit exactly one value or an error. |
| Multi-element stream with backpressure | `Flux<T>` | `Flowable<T>` | Consumer throttles demand via Reactive Streams. |
| Multi-element stream without backpressure | No direct equivalent in Reactor Core | `Observable<T>` | Source does not participate in Reactive Streams' `request(n)` protocol. |
| Representing completion or error only | `Mono<Void>` | `Completable` | Emits no `onNext` values. |

Some common mappings:

```java
// Reactor
Mono<User> userMono = userRepository.findById(id);
Flux<Order> ordersFlux = orderRepository.findAll();
Mono<Void> saved = auditRepository.save(event).then();

// RxJava 3
Maybe<User> userMaybe = userRepository.findById(id);
Flowable<Order> ordersFlowable = orderRepository.findAll();
Completable savedCompletable = auditRepository.save(event).ignoreElements();
```

The snippets illustrate return types; exact repository APIs depend on the application. Do not mechanically convert `Mono<T>` to `Single<T>` if the Reactor source can be empty. In that case, explicitly define how to handle empty—such as converting to `Maybe<T>` or using `switchIfEmpty` before creating a `Single`.

### `Flux` and `Flowable` have backpressure; `Observable` does not

`Flux` and `Flowable` both implement Reactive Streams Publisher and support demand via `Subscription.request(n)`. RxJava's `Observable` does not implement the Reactive Streams protocol and has no backpressure under the `request(n)` contract.

Therefore:

- When migrating `Flux` to RxJava, `Flowable` is usually the closest choice.
- When using `Observable`, you must define a policy if the producer outpaces the consumer: buffer, sample, throttle, drop, or rate-limit at the application layer.
- When migrating `Observable` to Reactor, choose a conversion with an explicit backpressure policy; do not assume the source will automatically honor demand.

This is a contract difference, not merely a class name difference. A pipeline may compile after replacing `Flowable` with `Observable`, yet its behavior under high load can change significantly.

## 2. Data Sources and Representing Empty

Basic value-creating sources are quite similar:

| Intent | Reactor | RxJava 3 |
|---|---|---|
| Emit a single value | `Mono.just(value)` | `Maybe.just(value)`, `Single.just(value)`, or `Flowable.just(value)` |
| Emit no values and complete | `Mono.empty()` / `Flux.empty()` | `Maybe.empty()`, `Flowable.empty()`, or `Observable.empty()` |
| Emit an error | `Mono.error(error)` / `Flux.error(error)` | `Maybe.error(error)`, `Single.error(error)`, `Flowable.error(error)` |
| Create source per subscription | `Mono.defer(...)` / `Flux.defer(...)` | `Maybe.defer(...)`, `Single.defer(...)`, `Flowable.defer(...)` |
| Synchronous value that may throw | `Mono.fromCallable(...)` | `Maybe.fromCallable(...)`, `Single.fromCallable(...)`, or `Flowable.fromCallable(...)` |

For example, a profile lookup that may find nothing:

```java
// Reactor: 0..1 result
Mono<User> user = repository.findById(id);

// RxJava: 0..1 result
Maybe<User> user = repository.findById(id);
```

If converting to `Single<User>`, decide whether empty becomes an error, a default value, or another branch. `Single` has no empty completion state: it must emit exactly one value or `onError`.

### Empty is not the same as null

Neither Reactor nor RxJava allows emitting `null` as a reactive element. Represent the absence of a result using an empty source or a data type describing state. Never turn `Mono.empty()` into `Maybe.just(null)` or try to emit null through `Flowable`/`Observable`.

### Completion-only sources

`Mono<Void>` is usually equivalent in intent to `Completable`: the caller only needs to know whether the operation completed or errored.

```java
// Reactor
Mono<Void> writeAudit = auditRepository.save(event).then();

// RxJava 3
Completable writeAudit = auditRepository.save(event).ignoreElement();
```

When combining multiple completion-only operations, Reactor typically uses `Mono.when(...)`; RxJava uses `Completable.merge(...)` or suitable Completable combining operators. Check the error and cancellation policies of the chosen operator rather than merely renaming it.

## 3. Mapping Basic Transformation Operators

One-to-one transformations have similar usage:

| Intent | Reactor | RxJava 3 |
|---|---|---|
| Transform value | `map` | `map` |
| Transform into Publisher and flatten | `flatMap` | `flatMap` |
| Chain sequentially, preserving order | `concatMap` | `concatMap` |
| Merge sources in arrival order | `flatMap` | `flatMap` |
| Filter elements | `filter` | `filter` |
| Skip initial elements | `skip` | `skip` |
| Limit element count | `take` | `take` |
| Emit only the first matching element | `next`, `filter(...).next()` | `firstElement`, `first`, or `take(1)` depending on source type |

Example of migrating an asynchronous lookup step:

```java
// Reactor
Flux<Profile> profiles = userIds
    .flatMap(userId -> profileClient.find(userId));

// RxJava 3
Flowable<Profile> profiles = userIds
    .flatMap(userId -> profileClient.find(userId));
```

In both libraries, `flatMap` can let inner Publishers run concurrently and emit results as they complete. If source order must be preserved, use `concatMap`. In RxJava, `concatMapEager` can subscribe to inner Publishers eagerly while emitting in source order; in Reactor, `flatMapSequential` provides a similar model of subscribing inner sources concurrently while preserving output order.

Do not replace `flatMap` with `concatMap` just to be “safe”. That changes concurrency and can reduce throughput. Conversely, do not use `flatMap` if the business requires results in input order.

## 4. `zip`, `combineLatest`, and `merge` Are Not Interchangeable

These three ways of combining sources have different semantics in both Reactor and RxJava.

| Operator | Combination behavior | When to use |
|---|---|---|
| `zip` | Pairs the n-th element of each source into a tuple/result | Need a tuple of values matched by position. |
| `combineLatest` | Once each source has emitted at least one value, combines the latest value of all sources whenever any source updates | Need an aggregated state always reflecting the newest data. |
| `merge` | Forwards elements from multiple sources as they arrive | Independent sources with no pairing required. |

`zip` example:

```java
// Reactor
Mono<Summary> summary = Mono.zip(
    loadCustomer(id),
    loadBalance(id),
    Summary::new
);

// RxJava 3
Maybe<Summary> summary = Maybe.zip(
    loadCustomer(id),
    loadBalance(id),
    Summary::new
);
```

If one `Mono` source completes empty, `Mono.zip` cannot form a complete tuple and the result completes empty. With `Maybe.zip`, if one source is empty then the combined Maybe is also empty. When switching to `Single.zip`, each source must emit exactly one value or an error, because `Single` cannot be empty.

`combineLatest` example suitable for a status-monitoring UI:

```java
// Reactor
Flux<DashboardState> state = Flux.combineLatest(
    cpuUsage,
    memoryUsage,
    DashboardState::new
);

// RxJava 3
Flowable<DashboardState> state = Flowable.combineLatest(
    cpuUsage,
    memoryUsage,
    DashboardState::new
);
```

Do not replace `zip` with `combineLatest` if each record must pair strictly by position. `combineLatest` can produce multiple states repeating the same latest value from one source as another source continues emitting.

## 5. Fallbacks: `switchIfEmpty`, `defaultIfEmpty`, and Error Handling

Reactor and RxJava have operators with identical or similar names, but the source type determines available overloads and final results.

| Intent | Reactor | RxJava 3 |
|---|---|---|
| Replace empty source with another Publisher | `switchIfEmpty` | `switchIfEmpty` on supported types |
| Emit a default value if empty | `defaultIfEmpty` | `defaultIfEmpty` |
| Replace error with a fixed value | `onErrorReturn` | `onErrorReturnItem` or `onErrorReturn` |
| Replace error with another Publisher | `onErrorResume` | `onErrorResumeNext` |
| Map error to another exception | `onErrorMap` | `onErrorResumeNext` returning a new error source or error mapping depending on source type |

Example fallback when cache is empty:

```java
// Reactor
Mono<User> user = cache.find(id)
    .switchIfEmpty(remote.find(id));

// RxJava 3
Maybe<User> user = cache.find(id)
    .switchIfEmpty(remote.find(id));
```

Example fallback when source errors:

```java
// Reactor
Mono<User> user = remote.find(id)
    .onErrorResume(TimeoutException.class,
        error -> cache.find(id));

// RxJava 3
Maybe<User> user = remote.find(id)
    .onErrorResumeNext(error -> {
        if (error instanceof TimeoutException) {
            return cache.find(id);
        }
        return Maybe.error(error);
    });
```

Both snippets recover from a timeout using the cache. RxJava's `onErrorResumeNext` takes a function returning a fallback source; if you only want to emit a default value, `onErrorReturnItem` may be clearer. Check overloads per source type (`Maybe`, `Single`, `Flowable`, `Observable`) because the API is not completely uniform across types.

### Error and empty must have separate policies

`switchIfEmpty` handles `onComplete` with no elements. `onErrorResume`/`onErrorResumeNext` handles `onError`. No fallback operator automatically treats cancellation as an error. When migrating pipelines, keep three cases distinct:

- Data not found: empty or a business-defined default value.
- Service failure: error, potentially retried or routed to a fallback source.
- Caller canceled: stop work and release resources.

## 6. `subscribeOn` and `publishOn` vs `subscribeOn` and `observeOn`

This is a key difference when migrating code with schedulers.

| Purpose | Reactor | RxJava 3 |
|---|---|---|
| Schedule source subscription | `subscribeOn(scheduler)` | `subscribeOn(scheduler)` |
| Shift downstream signal processing at a given point | `publishOn(scheduler)` | `observeOn(scheduler)` |

Example:

```java
// Reactor
Mono<Result> result = Mono.fromCallable(this::blockingCall)
    .subscribeOn(Schedulers.boundedElastic())
    .publishOn(Schedulers.parallel())
    .map(this::calculate);

// RxJava 3
Single<Result> result = Single.fromCallable(this::blockingCall)
    .subscribeOn(Schedulers.io())
    .observeOn(Schedulers.computation())
    .map(this::calculate);
```

The intent is equivalent: run the blocking call on a scheduler meant for I/O, then shift the result to a computation scheduler. However, the specific schedulers and pool policies differ. Reactor's `boundedElastic` has configurable resource bounds; RxJava's `Schedulers.io()` has its own I/O pool semantics. Do not swap schedulers based solely on similar names; inspect thread limits, queues, configuration, and lifecycles in each library.

Both `publishOn` and `observeOn` create a boundary for downstream signal processing, but prefetch, queue, fusion, and overload details differ. A pipeline can preserve the exact same output while exhibiting different latency or memory usage after migration. Measure under real load if performance matters.

## 7. Side Effects and Callback Order

Side-effect observation operators have very similar names:

| Purpose | Reactor | RxJava 3 |
|---|---|---|
| Observe element before forwarding downstream | `doOnNext` | `doOnNext` |
| Observe after downstream processes element | `doAfterNext` | `doAfterNext` |
| Observe error | `doOnError` | `doOnError` |
| Observe subscription | `doOnSubscribe` | `doOnSubscribe` |
| Observe cancellation | `doOnCancel` | `doOnCancel` |
| Hook on completion/error/cancel termination | `doFinally` | `doFinally` |

Example:

```java
// Reactor
Flux<Event> observed = events
    .doOnNext(event -> metrics.received())
    .doAfterNext(event -> metrics.afterDownstream(event));

// RxJava 3
Flowable<Event> observed = events
    .doOnNext(event -> metrics.received())
    .doAfterNext(event -> metrics.afterDownstream(event));
```

Equivalent operator names do not make side effects safe under concurrent execution. If downstream runs across multiple threads or multiple subscriptions, shared counters and structures still need atomics, locks, or an appropriate state-ownership strategy.

Avoid placing critical business logic solely inside `doOnNext` if retries, transactions, or execution guarantees are needed. `doOn...` operators are primarily for observation; transforming results or controlling flow should be expressed with functional operators.

## 8. Timeout, Retry, and Cancellation

Reactor and RxJava both have timeout and retry operators, yet backoff configuration, error filtering, schedulers, and overload behavior can differ.

```java
// Reactor
Mono<Response> response = client.call()
    .timeout(Duration.ofSeconds(2))
    .retryWhen(Retry.max(2)
        .filter(TransientException.class::isInstance));

// RxJava 3 (illustrative)
Single<Response> response = client.call()
    .timeout(2, TimeUnit.SECONDS)
    .retry(2, error -> error instanceof TransientException);
```

Both snippets share the goal of bounding duration and retrying transient errors, but do not treat the configurations as strictly equivalent: Reactor's `Retry` and RxJava's `retry` have distinct APIs, backoff handling, and attempt counting. If delay, jitter, or total duration bounds are needed, configure the specific policy in the target library.

Cancellation must also be preserved properly. Reactor subscriptions and RxJava `Disposable`/`Subscription` have different APIs depending on source type. `Flowable` uses Reactive Streams Subscription; `Observable`, `Single`, `Maybe`, and `Completable` usually return `Disposable` when subscribed via consumer APIs. When migrating code, ensure dispose/cancel is wired to request and resource lifecycles.

Never turn cancellation into a retry or fallback. If the caller has already canceled, restarting the source can continue doing work when no one is left to receive the result.

## 9. Converting Between Reactor and RxJava

When both libraries coexist in one application, you may need to pass Publishers across API boundaries.

### From Reactor to RxJava

`Flux` and `Mono` implement Reactive Streams Publisher, so they can be converted to `Flowable` with `Flowable.fromPublisher`:

```java
Flux<Order> reactorOrders = orderService.findAll();

Flowable<Order> rxOrders = Flowable.fromPublisher(reactorOrders);
```

For `Mono<T>`, decide how empty should be represented:

```java
Mono<User> reactorUser = userService.find(id);

Maybe<User> rxUser = Maybe.fromPublisher(reactorUser);
```

`Maybe` fits 0..1 elements. If `Single` is required, ensure the source emits exactly one element or convert empty to an error/default value before converting.

### From RxJava to Reactor

`Flowable` implements Reactive Streams Publisher, so `Flux.from` can be used:

```java
Flowable<Order> rxOrders = orderService.findAll();

Flux<Order> reactorOrders = Flux.from(rxOrders);
```

`Maybe<T>` is also a Publisher and can be converted to `Mono<T>`:

```java
Maybe<User> rxUser = userService.find(id);

Mono<User> reactorUser = Mono.from(rxUser);
```

`Observable<T>` does not implement Reactive Streams Publisher because it has no demand protocol. To convert to Reactor, choose an explicit bridge or conversion policy to handle source rate and overflow. Never cast `Observable` directly to `Publisher`.

### Conversion boundaries do not automatically sync Context

Reactor Context and RxJava context mechanisms are not the same metadata store. When crossing a Publisher boundary, request ID, tracing, or security metadata are not automatically copied between the two libraries. Pass metadata explicitly, use a compatible bridge, or configure context propagation at the integration boundary.

## 10. Equivalent Testing in Both Libraries

Reactor typically uses `StepVerifier`; RxJava provides `TestObserver` for non-backpressured source types and `TestSubscriber` for `Flowable`.

### Testing values and completion

```java
// Reactor
StepVerifier.create(Flux.just(1, 2, 3).map(value -> value * 2))
    .expectNext(2, 4, 6)
    .verifyComplete();

// RxJava 3
Flowable.just(1, 2, 3)
    .map(value -> value * 2)
    .test()
    .assertResult(2, 4, 6);
```

### Testing empty sources

```java
// Reactor
StepVerifier.create(Mono.<String>empty())
    .verifyComplete();

// RxJava 3
Maybe.<String>empty()
    .test()
    .assertResult();
```

### Testing error fallback

```java
// Reactor
StepVerifier.create(
        Mono.<String>error(new TimeoutException())
            .onErrorResume(error -> Mono.just("backup"))
    )
    .expectNext("backup")
    .verifyComplete();

// RxJava 3
Maybe.<String>error(new TimeoutException())
    .onErrorResumeNext(error -> Maybe.just("backup"))
    .test()
    .assertResult("backup");
```

### Testing demand

With Reactor, `StepVerifier` can start with demand `0` and request batches via `thenRequest`. With RxJava `Flowable`, `TestSubscriber` lets you control requests:

```java
TestSubscriber<Integer> subscriber = new TestSubscriber<>(0L);

Flowable.range(1, 3).subscribe(subscriber);

subscriber.assertNoValues();
subscriber.request(1);
subscriber.assertValues(1);
subscriber.request(2);
subscriber.assertValues(1, 2, 3);
subscriber.assertComplete();
```

This is an important test when migrating from `Flux` to `Flowable`: verify demand and ensure no more elements than requested are emitted. `Observable` cannot be tested with the same request contract because it has no backpressure.

When migrating a real pipeline, build a shared test suite covering: empty sources, errors, fallbacks, shorter sources in zip, `flatMap`/`concatMap` ordering, timeouts, cancellation, and demand. Testing the same inputs across both implementations surfaces semantic differences early.

## 11. Quick Selection Table When Migrating Operators

| Business intent | Choose in Reactor | Choose in RxJava 3 | What to verify |
|---|---|---|---|
| Source with 0..1 values | `Mono<T>` | `Maybe<T>` | Should empty be preserved or converted to default/error? |
| Source with exactly 1 value | `Mono<T>` with explicit invariant | `Single<T>` | Can the Reactor source ever be empty? |
| Multi-element source with demand | `Flux<T>` | `Flowable<T>` | Prefetch, buffer, and request semantics. |
| Completion-only source | `Mono<Void>` | `Completable` | Is only completion needed, or is a payload required? |
| Pair items by position | `zip` | `zip` | How should an empty or shorter source terminate the result? |
| Combine latest state | `combineLatest` | `combineLatest` | When have all sources emitted their first value? |
| Replace empty source | `switchIfEmpty` | `switchIfEmpty` | Empty is distinct from error. |
| Replace error with another source | `onErrorResume` | `onErrorResumeNext` | Which error types should be recovered? |
| Shift downstream execution context | `publishOn` | `observeOn` | Prefetch, queues, and schedulers differ. |
| Schedule source subscription | `subscribeOn` | `subscribeOn` | On which scheduler is the source actually subscribed? |

## 12. Common Mistakes

| Incorrect practice | Consequence | Fix |
|---|---|---|
| Converting a potentially empty `Mono<T>` to `Single<T>` without handling empty | The 0..1 contract is changed to strictly 1 or error. | Use `Maybe<T>` or define a fallback before converting. |
| Replacing `Flowable` with `Observable` | Loses backpressure protocol and demand throttling. | Keep `Flowable` when Reactive Streams is needed, or define an explicit overflow policy. |
| Treating `zip` and `combineLatest` as equivalent | Data can be mis-paired or emit unwanted repeated states. | Choose by positional pairing vs combining latest values. |
| Changing `flatMap` to `concatMap` without checking concurrency | Changes ordering and throughput. | Serialize only when business logic requires it. |
| Changing `publishOn` to `observeOn` without re-measuring | Queues, prefetch, and schedulers may differ. | Test demand, latency, and memory on the target library. |
| Recovering from all errors with a fallback | Unrecoverable errors get hidden. | Filter error types and record primary source failures. |
| Assuming Context crosses the boundary between both libraries automatically | Request metadata or tracing can be lost. | Bridge or pass metadata explicitly. |
| Testing only output values | Misses differences in demand, cancellation, and terminal signals. | Add protocol tests with StepVerifier/TestSubscriber. |

## 13. Pre-Migration Pipeline Checklist

- Have you determined whether the source is 0..1, exactly 1, 0..N with backpressure, or 0..N without backpressure?
- Should empty be preserved or converted into a default value/error?
- Are `zip`, `combineLatest`, and `merge` used according to their exact semantics?
- Are concurrency and ordering of `flatMap`, `concatMap`, or eager variants preserved?
- Do fallbacks handle only permitted errors and avoid confusing them with empty or cancellation?
- Have scheduler, prefetch, and queue settings been re-evaluated in the target library?
- Are resources released on complete, error, and cancel?
- Are Context, tracing, and security metadata propagated across library boundaries?
- Do tests verify values, terminal signals, demand, ordering, and cancellation?

When migrating between Reactor and RxJava, preserve source contracts, signals, and backpressure before renaming operators. `Mono` is close to `Maybe` in the 0..1 case, `Flux` is close to `Flowable` when demand is needed, and composition and error-handling operators must be chosen by concrete semantics. Testing identical scenarios on both libraries ensures the migrated pipeline preserves behavior, including empty cases, errors, high load, and cancellation.
