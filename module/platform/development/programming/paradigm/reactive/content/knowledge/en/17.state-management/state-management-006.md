# Choosing Synchronization Scope When Sharing Resources

In a reactive application, a pipeline can be subscribed to multiple times, multiple subscribers can observe a single source, and processing branches can execute concurrently across multiple schedulers. When those branches read or update a resource such as a counter, cache, state map, connection, or listener, the key question is: does the state belong to one subscription, to the entire pipeline, or is it shared across multiple components?

Choosing the right synchronization scope prevents race conditions, overwritten data, and premature resource release. Overly broad synchronization, on the other hand, can create bottlenecks, stall event loops while waiting on locks, or reduce concurrency. Therefore, before adding `synchronized` or a concurrent data structure, determine who owns the state and which execution paths can actually access it at the same time.

This lesson belongs to the **State** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; this content applies those principles when using Mono, Flux, operators, schedulers, error handling, and resource management in Java applications.

Examples use Project Reactor. Names such as eventSource, AccountState, repository, or logger represent application components; add the corresponding imports and domain types when applying them in a project.

## Learning objectives

After this lesson, you will be able to:

- Distinguish per-subscription state from state shared across multiple subscribers.
- Identify segments of a pipeline that can execute concurrently and access the same resource.
- Choose local variables, immutable state, atomics, concurrent collections, locks, or serializing schedulers according to scope.
- Understand the limits of `concatMap`, `flatMap`, `publishOn`, and `share` when protecting shared state.
- Manage the lifecycle of shared resources without closing them while other subscribers still use them.
- Test concurrent updates and confirm state is neither lost nor leaked.

## 1. Start from state ownership

Synchronization is only needed when multiple execution paths can access the same mutable state and at least one of them can write. If state is created and used strictly inside a single subscription with serialized signals, global locking is usually unnecessary.

Ownership scope falls into three categories:

| Scope | Examples | Usually appropriate management |
|---|---|---|
| Per-subscription | Single-run counter, accumulator in an isolated pipeline | Create fresh state on subscribe; prefer immutable data |
| Per-instance/service within one JVM | Shared cache, metrics, multi-request state | Atomics, concurrent collections, locks, or a single state-owning thread |
| Out-of-process or shared across multiple nodes | Database records, order state across multiple instances | Transactions, optimistic/pessimistic locking, or distributed coordination |

A variable declared `final` only means the reference cannot be reassigned; the object it points to can still be mutable. For instance, `final Map<String, Long> counts` does not automatically make the Map safe when multiple threads update it.

Also distinguish **data scope** from **resource scope**. A cache may be shared service-wide, whereas a connection borrowed from a pool should usually belong to a specific operation or transaction. Sharing one mutable connection across multiple concurrent subscriptions can violate driver assumptions and mix transactions.

## 2. Serialized signals do not protect all shared state

Reactive Streams requires signals delivered to the same Subscriber to be serialized: a subscription does not receive overlapping `onNext`, `onError`, or `onComplete` callbacks. This enables orderly processing of one signal stream, but it does not mean the entire application runs on one thread.

Many situations introduce concurrent access:

- Two HTTP requests create two independent subscriptions and update a shared cache simultaneously.
- `flatMap` subscribes to multiple inner Publishers, causing side-effect functions or inner work to run concurrently.
- `parallel()` splits data into multiple rails running on multiple workers.
- A callback from an SDK calls into the application on its own thread while the pipeline reads state.
- Multiple subscribers consume from a shared source and update the same mutable object.

Example:

~~~java
AtomicInteger completed = new AtomicInteger();

Flux<Result> results =
    Flux.fromIterable(requests)
        .flatMap(request ->
            service.call(request)
                .doOnSuccess(value -> completed.incrementAndGet()),
            16
        );
~~~

Here, up to 16 inner calls can be active concurrently. AtomicInteger suits a counter updated from multiple branches. If replaced with a shared `int` incremented directly, read-modify-write steps can overwrite one another and the final total will be smaller than the actual number of operations.

Even when downstream receives serialized signals, functions inside inner Publishers can still run concurrently. Place protection wherever state is actually accessed, rather than inferring thread safety just because final results pass through one Subscriber.

## 3. Per-subscription state

If each subscriber needs an independent accumulator, create the state at subscription time. Reactor provides `defer` to build a fresh Publisher for each subscription:

~~~java
Flux<NumberedEvent> numberedEvents(Flux<Event> source) {
    return Flux.defer(() -> {
        AtomicLong sequence = new AtomicLong();

        return source.map(event ->
            new NumberedEvent(
                sequence.incrementAndGet(),
                event
            )
        );
    });
}
~~~

On each subscription, the `defer` supplier creates a new AtomicLong. Subscriptions do not share the counter, so no lock is needed to protect it across them. AtomicLong in this example also guards against the case where `map` is called from a source that might emit concurrently; for a source complying with signal serialization, a simple local variable can also suffice.

If state represents data accumulation, prefer the `scan` operator:

~~~java
Flux<AccountState> states =
    accountEvents
        .scan(AccountState.empty(), AccountState::apply)
        .skip(1);
~~~

Each subscription has its own accumulator inside `scan`. If `AccountState` is immutable, every update produces a new state and no old object is mutated in place. This lets many independent subscribers process the same source without accumulator contention.

However, if the source is shared, each subscriber still gets its own accumulator downstream of the sharing point. That may or may not be desired depending on business rules. Decide whether state must be per-consumer or a single shared result for the entire pipeline.

## 4. Placement of share determines whether state is computed once or many times

`share()` allows multiple subscribers to share a single upstream subscription while at least one subscriber remains active. Operator placement determines whether a side effect runs once for the shared stream or once per subscriber.

### Counting once on the shared source side

~~~java
AtomicLong sourceCount = new AtomicLong();

Flux<Event> sharedEvents =
    eventSource()
        .doOnNext(event -> sourceCount.incrementAndGet())
        .share();
~~~

`doOnNext` sits before `share()`. When multiple subscribers join a shared run, each event passes through upstream once and the counter increments once per source event.

### Counting separately per subscriber

~~~java
AtomicLong downstreamCount = new AtomicLong();

Flux<Event> sharedEvents =
    eventSource()
        .share()
        .doOnNext(event -> downstreamCount.incrementAndGet());
~~~

Here, `doOnNext` sits after `share()`. Each subscriber receiving an event executes its own hook. If three subscribers receive one event, the counter can increment three times.

Both placements are valid, yet they measure two different concepts: source event count versus total subscriber observation count. Do not place hooks or shared state updates before or after `share()` without deciding whether you are counting per source or per consumer.

`share()` is also not a lock protecting external object access. It shares the upstream subscription; if other code or another subscription still mutates the same cache, that cache still needs its own synchronization mechanism.

## 5. Atomics and concurrent collections for shared updates

For small state and simple operations, atomic classes are often suitable.

### AtomicInteger and AtomicLong

~~~java
AtomicLong total = new AtomicLong();

Flux<Void> writes =
    events.flatMap(event ->
        Mono.fromRunnable(() ->
            total.addAndGet(event.amount())
        )
    );
~~~

`addAndGet` performs an atomic update. Multiple branches can add concurrently without losing additions. For counters that only increment or decrement, `incrementAndGet`, `decrementAndGet`, or `getAndAdd` are straightforward.

### AtomicReference for multi-field state

When state spanning multiple fields must change consistently, hold an immutable object in an AtomicReference:

~~~java
AtomicReference<AccountState> state =
    new AtomicReference<>(AccountState.empty());

void apply(Event event) {
    state.updateAndGet(current ->
        current.apply(event)
    );
}
~~~

`updateAndGet` uses compare-and-set to update the reference. The update function may be retried under contention, so it must be pure: do not send emails, write to a database, or increment metrics inside it. Place side effects after the update outcome is finalized or in a separate pipeline with clear policies.

If an invariant requires updating multiple objects or multiple systems together, a single AtomicReference does not replace a transaction. For example, debiting one account and crediting another requires an atomicity mechanism at the corresponding business scope.

### ConcurrentHashMap and LongAdder

For keyed statistics:

~~~java
ConcurrentHashMap<String, LongAdder> counts =
    new ConcurrentHashMap<>();

void record(String category) {
    counts.computeIfAbsent(
        category,
        key -> new LongAdder()
    ).increment();
}
~~~

ConcurrentHashMap protects map structure when multiple threads insert or look up keys. LongAdder fits counters with high concurrent updates and usually reduces contention compared to a single atomic variable under heavy write load. `sum()` is a snapshot total at read time, not a transactional synchronization point with ongoing updates.

If each key needs to update multi-field state, use `compute` to replace the value for that key:

~~~java
ConcurrentHashMap<String, AccountState> accounts =
    new ConcurrentHashMap<>();

void apply(String accountId, Event event) {
    accounts.compute(accountId, (key, current) -> {
        AccountState previous =
            current == null ? AccountState.empty() : current;

        return previous.apply(event);
    });
}
~~~

The remapping function in `compute` executes atomically with respect to that key. Keep it short and avoid I/O, waiting on other locks, or long-running side effects inside it. If multiple keys must change as a transaction, use another mechanism.

## 6. When are locks or synchronized needed?

Atomics fit single updates or replacing one reference. Concurrent collections fit operations supported by the data structure. Sometimes, however, an invariant involving multiple steps must be protected as one unit.

For example, a capacity limit requires checking remaining slots before incrementing used slots. If two threads both check before either updates, both may see available capacity and exceed the limit. A small lock region can be used:

~~~java
private final Object capacityLock = new Object();
private int used;
private final int capacity = 100;

boolean tryAcquireSlot() {
    synchronized (capacityLock) {
        if (used >= capacity) {
            return false;
        }

        used++;
        return true;
    }
}

void releaseSlot() {
    synchronized (capacityLock) {
        if (used > 0) {
            used--;
        }
    }
}
~~~

Checking and incrementing sit inside the same critical section, so no other thread can interleave between the two operations. In real applications, a Semaphore can be used if the problem is strictly limiting concurrent tasks; this example illustrates a multi-step invariant.

Principles when using locks in reactive pipelines:

- Keep lock sections as short as possible.
- Never make HTTP calls, database calls, or await Publishers inside a synchronized block.
- Never hold a lock across an asynchronous boundary or while waiting on a Future.
- Avoid acquiring multiple locks in inconsistent orders to reduce deadlock risk.
- Never use JVM locks to protect state accessed by multiple processes or pods.

Blocking while waiting on a lock can stall scheduler threads. Under high contention on an event loop, other requests sharing that event loop can slow down. Consider changing the ownership model or serializing updates instead of wrapping an entire pipeline in a coarse lock.

## 7. Serializing updates with schedulers or operators

One way to avoid multiple threads mutating state concurrently is to funnel all updates through a sequential execution stream. In Reactor, a dedicated single scheduler can be used:

~~~java
Scheduler stateScheduler =
    Schedulers.newSingle("account-state");

Flux<AccountState> states =
    accountEvents
        .publishOn(stateScheduler)
        .scan(AccountState.empty(), AccountState::apply);
~~~

Signals downstream of `publishOn` are processed on that scheduler. If all related state reads/writes pass through the same scheduler, they execute sequentially on one worker rather than contending across threads.

A single scheduler does not automatically protect state from external code. If another thread directly updates the same object, or another pipeline bypasses that scheduler, race conditions can still occur. Establish a single point of ownership and route all update commands through it.

Application-created schedulers must be disposed when the owning component shuts down:

~~~java
stateScheduler.dispose();
~~~

Only dispose schedulers that your component created and owns. Never arbitrarily dispose global shared schedulers such as `Schedulers.parallel()` or `Schedulers.single()`.

### concatMap and flatMap do not offer the same level of serialization

~~~java
Flux<WriteResult> orderedWrites =
    events.concatMap(repository::save);

Flux<WriteResult> concurrentWrites =
    events.flatMap(repository::save, 8);
~~~

`concatMap` subscribes to the next inner Publisher only after the current one completes, so save operations within one subscription execute sequentially in source order. `flatMap` allows up to eight inner Publishers to run concurrently in this example, and results can interleave.

That does not mean `concatMap` creates a global lock. Two independent subscriptions using `concatMap` can still call the repository concurrently. If serialization across multiple requests is required, route them through a shared coordinator or apply protection at the owning resource.

`flatMapSequential` can preserve output emission order matching the source while inner Publishers still execute concurrently. Thus, preserving output order does not mean inner side effects were serialized.

## 8. Concurrent emitters and Sinks

When multiple callbacks emit into the same sink, distinguish between a sink supporting multiple subscribers and a sink accepting multiple concurrent producers. A sink can detect overlapping emissions and return `FAIL_NON_SERIALIZED`.

~~~java
Sinks.Many<Event> sink =
    Sinks.many().multicast().onBackpressureBuffer();

Sinks.EmitResult result = sink.tryEmitNext(event);

if (result == Sinks.EmitResult.FAIL_NON_SERIALIZED) {
    // Route event through a sequential queue or apply bounded retry.
}
~~~

If multiple threads can call `tryEmitNext`, choose an explicit strategy:

- Dispatch emissions onto a single owning executor or scheduler.
- Serialize at the callback adapter before calling the sink.
- Use an EmitFailureHandler with retry for emission contention if retrying suits latency and data policies.

Do not ignore `EmitResult`. For critical events, a failed emit can mean data never enters the pipeline. Decide whether to retry, write to a durable queue, or report an error back to the producer. Do not use unsafe sink variants unless the application already guarantees external serialization.

## 9. Shared resources and subscription lifecycle

A shared resource should not be closed just because one subscriber finishes. For instance, if a listener is created at service level and serves multiple subscribers, one cancelling subscriber must not arbitrarily dispose the shared listener while other subscribers still need it.

There are two common ownership models:

### Per-subscription resource

Use `using` or `usingWhen` to allocate and release a resource per subscription:

~~~java
Flux<String> records =
    Flux.using(
        this::openReader,
        reader -> Flux.fromStream(reader.lines()),
        BufferedReader::close
    );
~~~

Each subscription receives its own Reader. When the subscription completes, errors, or is cancelled, cleanup closes the corresponding Reader. This model is straightforward when resources are not shared across subscribers.

### Service-lived resource

If a listener or connection is shared, the service owns registering and unregistering it. Subscribers only subscribe to data from the shared Publisher; a single subscriber cancelling only ends that subscriber's consumption.

There must be rules for stopping the resource when the service shuts down or when no subscribers remain if that is the desired policy. Reference counting or component lifecycle can be used, but races between arriving new subscribers and the last departing subscriber must be handled. Never attach service-wide resource cleanup to an individual subscriber's `doFinally`.

For connection pools, usually borrow a connection per operation or transaction and return it when that operation ends. The pool manages the shared set of connections; a borrowed connection still has one specific owner. Avoid using the same mutable connection across multiple concurrent pipelines if the driver does not support it.

## 10. Single-JVM state vs. distributed state

`AtomicLong`, `ConcurrentHashMap`, `synchronized`, and single schedulers only coordinate threads within the same JVM process. If the application runs multiple instances, each instance holds its own copy of those objects.

For example, two pods each using an AtomicLong to count orders will have two separate counters. In-memory atomics cannot guarantee cluster-wide order totals or shared inventory limits.

For state that must remain consistent across nodes, place synchronization where shared ownership resides:

- Use database transactions to update multiple records atomically.
- Use optimistic locking with version numbers to detect conflicting updates.
- Use conditional atomic updates in the database, such as deducting stock only when available quantity suffices.
- Use distributed locks only when exclusive ownership is genuinely required and timeout, lease, and fencing token policies are in place.
- Partition messages by key so events for the same entity are processed sequentially by one consumer at a time.

Do not use distributed locks as the default solution for every update. A conditional update statement or transaction is often simpler and more reliable if it satisfies business invariants.

## 11. How to choose synchronization scope

Use the following table as an initial guide:

| Scenario | Ownership scope | Suggested mechanism |
|---|---|---|
| Each request has its own accumulator | Subscription | `defer`, `scan`, immutable state |
| A counter updated from multiple branches | Service/JVM | `AtomicLong` or `LongAdder` |
| Keyed cache with independent per-key updates | Service/JVM | `ConcurrentHashMap`, `compute` |
| Multiple fields must change together in one invariant | Service/JVM | Immutable aggregate in `AtomicReference` or short lock |
| All update commands must follow a single order | Single ownership point | Single scheduler or queue/actor |
| Multiple inner Publishers must write sequentially in one subscription | Subscription | `concatMap` |
| One listener serves multiple subscribers | Service | Service owns listener; subscribers only cancel their own subscription |
| Inventory or balance shared across multiple pods | System-wide | Database transactions or atomic updates |
| Multiple callbacks emit into the same sink | Producer boundary | Serialize emits and check `EmitResult` |

The table is a guide, not a substitute for analysis. An in-JVM cache might simply mirror canonical database data; in that case, define sync latency and policies when two nodes update concurrently.

## 12. Testing isolated state and concurrent updates

Tests should verify both data results and the intended ownership scope.

### Each subscription has its own accumulator

~~~java
Flux<Integer> numbered =
    Flux.defer(() -> {
        AtomicInteger sequence = new AtomicInteger();
        return Flux.range(1, 3)
            .map(value -> sequence.incrementAndGet());
    });

StepVerifier.create(numbered)
    .expectNext(1, 2, 3)
    .verifyComplete();

StepVerifier.create(numbered)
    .expectNext(1, 2, 3)
    .verifyComplete();
~~~

Both subscriptions start again from one because `defer` creates a fresh counter on every subscription.

### Safe updates when flatMap runs concurrently

~~~java
AtomicInteger processed = new AtomicInteger();

Mono<Void> work =
    Flux.range(1, 1_000)
        .flatMap(value ->
            Mono.fromRunnable(processed::incrementAndGet)
                .subscribeOn(Schedulers.parallel()),
            16
        )
        .then();

StepVerifier.create(work)
    .verifyComplete();

assertEquals(1_000, processed.get());
~~~

Multiple tasks can run on the parallel scheduler, yet AtomicInteger guarantees every increment is recorded. This test illustrates a counter safely shared within one JVM. For more complex business logic, test invariants rather than just invocation counts.

### Testing an invariant with ConcurrentHashMap

~~~java
ConcurrentHashMap<String, AtomicInteger> inventory =
    new ConcurrentHashMap<>();

Mono<Void> updates =
    Flux.range(1, 500)
        .flatMap(value ->
            Mono.fromRunnable(() ->
                inventory.computeIfAbsent(
                    "SKU-1",
                    key -> new AtomicInteger()
                ).incrementAndGet()
            ).subscribeOn(Schedulers.parallel()),
            12
        )
        .then();

StepVerifier.create(updates)
    .verifyComplete();

assertEquals(500, inventory.get("SKU-1").get());
~~~

StepVerifier confirms all tasks completed before checking the total. ConcurrentHashMap protects fetching or creating the counter for the key, and AtomicInteger protects value increments. If checking inventory limits rather than counting operations, test the check-and-update as an atomic unit.

When testing code with schedulers or external callbacks, avoid `Thread.sleep`. Use StepVerifier, TestPublisher, virtual schedulers, or latches with explicit timeouts to synchronize tests.

## 13. Common design mistakes

**Using shared mutable variables without protection.** Two subscriptions or multiple inner Publishers can overwrite updates. Determine scope first, then use immutable state, atomics, or serialization mechanisms.

**Assuming serialized signals to a Subscriber mean all callbacks in the pipeline run sequentially.** `flatMap`, `parallel`, and external callbacks can execute concurrently. Protect state at the actual point of access.

**Using concatMap as a global lock.** concatMap serializes inner Publishers within one subscription. Two subscriptions can still run concurrently.

**Placing share on the wrong side of a side effect.** Hooks before share run per shared source event; hooks after share can run per subscriber. Choose placement based on intended metrics or updates.

**Holding synchronized during I/O calls.** Waiting inside a critical section can block threads and create bottlenecks. Separate state decisions from I/O execution.

**Sharing a mutable connection or reader across multiple subscribers.** Resources have their own lifecycles and access rules. Borrow per operation or manage at an owning service with an explicit contract.

**Using in-memory atomics to protect multi-node data.** JVM atomics and locks do not coordinate across processes. Use transactions or synchronization at the shared data tier.

**Ignoring a sink's EmitResult.** A failed emission can drop events. Define retry, buffering, or rejection behavior.

## 14. Decision workflow before adding synchronization

Before adding locks, atomics, or a single scheduler, answer these questions:

1. **Who owns the state?** One subscription, one service, one JVM, or the entire system?
2. **How many writers exist?** One sequential branch, multiple inner Publishers, multiple subscribers, or external callbacks?
3. **What invariants must hold?** One independent counter, or multiple fields that must change together?
4. **Can mutable state be avoided?** Use scan, map, and immutable objects to reduce locking needs.
5. **Can updates be routed to one ownership point?** A single scheduler or sequential queue can simplify synchronization.
6. **Are side effects blocking?** Do not hold locks or event loops while waiting on I/O.
7. **How long does the resource live?** Per subscription or per service; who is responsible for cleanup?
8. **Are there multiple nodes?** If so, in-JVM synchronization is insufficient.
9. **Has contention been tested?** Verify update counts, invariants, cancellation, and cleanup under concurrent load.

Add synchronization only after identifying scope and invariants. Locking an entire pipeline often reduces throughput while still missing access paths from external code.

## 15. Practice exercise

An account limit service receives concurrent requests. Each request checks the remaining limit and deducts the corresponding amount. Multiple subscriptions can update the same account simultaneously; the application runs on three instances.

Design the state management approach and answer:

1. Why can an `AtomicLong` inside each instance not protect the account's shared limit?
2. When processing strictly within a single subscription, how can `scan` with immutable state help?
3. If multiple requests in the same JVM update a shared cache concurrently, should you use AtomicReference, ConcurrentHashMap, or a lock? Which invariant drives the choice?
4. Why does `concatMap` inside each request not guarantee two separate requests are processed sequentially?
5. What must database transactions or conditional updates guarantee so the total deducted amount never exceeds the limit?
6. If the service broadcasts limit events via Sinks.Many, who owns the sink and how are concurrent emissions from multiple callbacks handled?
7. When a client cancels a request after the transaction has committed, how should business state be handled so cancellation is not confused with rollback?

Write a test for two concurrent updates on the same account verifying the post-update total never exceeds the limit. Add a test for multiple subscriptions with isolated accumulators and a test confirming subscriber cancellation does not close a service resource still shared by others.

## Conclusion

Synchronization scope must match state ownership scope. Per-subscription data can usually rely on isolated accumulators and immutable state; state shared within a JVM requires atomics, concurrent collections, short locks, or a single sequential update point; state across multiple nodes requires transactions or coordination at the shared data tier. Reactive operators coordinate workflows but do not automatically make every mutable object thread-safe. By clearly identifying subscribers, producers, schedulers, and resource owners, you can protect invariants while preserving pipeline concurrency.
