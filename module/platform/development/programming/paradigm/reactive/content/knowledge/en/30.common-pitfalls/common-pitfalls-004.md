# Common Pitfalls

## Using map for Operations That Return a Publisher and Creating Nested Streams

In Project Reactor, **map** transforms an element into another value. If the mapping function itself returns a **Mono** or **Flux**, the new value is that Publisher itself. Reactor does not automatically subscribe to the inner Publisher. As a result, the output becomes a stream containing Publishers—such as **Mono<Mono<Profile>>** or **Flux<Mono<Profile>>**—instead of a stream containing **Profile** elements.

This is a common mistake when calling a repository, HTTP client, or reactive service inside `map`. The outer pipeline may complete normally while the inner Publishers have never been subscribed to, have performed no I/O, and have emitted no data. The right composition approach is usually **flatMap**, or another operator that explicitly expresses sequencing and result ordering requirements.

### 1. map Preserves Nested Types

Suppose a service looks up a profile by ID and returns **Mono<Profile>**:

~~~java
Mono<Profile> findProfile(String id) {
    return profileRepository.findById(id);
}
~~~

If this method is called inside `map`:

~~~java
Mono<Mono<Profile>> nested =
    Mono.just("user-42")
        .map(this::findProfile);
~~~

The resulting type is **Mono<Mono<Profile>>**. The outer Publisher emits one element, and that element is a **Mono<Profile>**. `map` does not unwrap the inner Publisher to obtain the **Profile**.

With a multi-element source, the analogous shape is **Flux<Mono<Profile>>**:

~~~java
Flux<Mono<Profile>> nestedProfiles =
    Flux.just("user-1", "user-2", "user-3")
        .map(this::findProfile);
~~~

Each element of the `Flux` is a `Mono`. A Subscriber to the `Flux` receives `Mono` objects, not the `Profile` values those `Mono`s might emit.

### 2. Why Does the Inner Publisher Not Run Automatically?

A Publisher describes a process that can be subscribed to and consumed. With common cold sources like **Mono.fromCallable**, **Mono.defer**, or reactive repositories, work typically begins when there is a subscription. Creating a Publisher does not mean subscribing to it.

~~~text
map:
  ID
  |
  v
findProfile(ID)
  |
  v
Mono<Profile>  --------------------+
                                  |
Outer Publisher emits Mono object |
                                  v
Subscriber receives Mono<Profile>
                                  |
                                  X
                     Inner Mono is not subscribed
~~~

When the outer Publisher emits an inner Publisher, Reactor treats the inner Publisher as the element's value. The Subscriber can receive it, store it, or subscribe to it later. If nothing subscribes to the inner Publisher, the lazy work it describes will not run.

There is an important detail to distinguish: the method called inside the mapper can still perform eager work before returning its Publisher. For example, it might construct objects, validate arguments, or accidentally call a blocking API. `map` does not defer side effects that already occurred while invoking the method. It simply does not subscribe to the returned Publisher.

### 3. Using flatMap to Flatten a Mono

**flatMap** takes an element, calls a function that produces a new Publisher, and flattens the signals from that Publisher into the outer stream:

~~~java
import reactor.core.publisher.Mono;

Mono<Profile> profile =
    Mono.just("user-42")
        .flatMap(this::findProfile);
~~~

The resulting type is **Mono<Profile>**. When the outer `Mono` emits the ID, `flatMap` subscribes to the `Mono` returned by `findProfile`. The `onNext`, `onError`, and `onComplete` signals of the inner Publisher are merged into the output subscription.

For a function returning a `Mono`, this is typically how I/O steps are chained:

~~~java
Mono<OrderView> findOrderView(String orderId) {
    return orderRepository.findById(orderId)
        .flatMap(order ->
            customerRepository.findById(order.customerId())
                .map(customer ->
                    new OrderView(order.id(), customer.name(), order.total())
                )
        );
}
~~~

Here, `flatMap` is used when an asynchronous customer lookup is needed. Once the customer is available, `map` constructs `OrderView` via a synchronous transformation. The final return type remains **Mono<OrderView>**, not **Mono<Mono<OrderView>>**.

### 4. Using flatMap to Flatten a Flux

When each element of a `Flux` produces a Publisher, `flatMap` flattens the inner Publishers into a single `Flux`:

~~~java
import reactor.core.publisher.Flux;

Flux<Profile> profiles =
    Flux.just("user-1", "user-2", "user-3")
        .flatMap(this::findProfile);
~~~

Each ID is transformed into a lookup Publisher. `flatMap` subscribes to the inner Publishers and forwards the `Profile` values they emit into the resulting `Flux`.

If a lookup can complete empty, the corresponding ID produces no `Profile` element in the output stream. If an inner Publisher emits an error, that error propagates downstream and terminates the stream according to Reactor's error semantics, unless a recovery operator is placed at the appropriate position.

### 5. Choosing Between flatMap, concatMap, and flatMapSequential

All three operators flatten inner Publishers, but they have different concurrency and ordering policies:

| Operator | How Inner Publishers Are Subscribed | Output Element Order | When Appropriate |
| --- | --- | --- | --- |
| **flatMap** | Can run multiple branches concurrently | Based on when branches emit; source order not guaranteed | Independent tasks, prioritizing throughput |
| **concatMap** | Subscribes and waits for each branch to complete before moving to the next | Preserves source order | Sequential tasks or order-dependent work |
| **flatMapSequential** | Can subscribe to multiple branches concurrently | Emits results in source order; may buffer early-completing branches | Need concurrency while preserving output order |

For example, independent profile lookups can use `flatMap`:

~~~java
Flux<Profile> profiles =
    Flux.fromIterable(userIds)
        .flatMap(this::findProfile, 8);
~~~

The parameter `8` limits how many inner Publishers are subscribed concurrently within this subscription. Results may arrive in a different order than `userIds` because each request has its own response time.

If order is part of the contract:

~~~java
Flux<Profile> orderedProfiles =
    Flux.fromIterable(userIds)
        .concatMap(this::findProfile);
~~~

`concatMap` only moves to the next ID after the current inner Publisher completes. This makes ordering predictable at the cost of reduced concurrency.

If you want concurrent execution while emitting in input order:

~~~java
Flux<Profile> orderedConcurrentProfiles =
    Flux.fromIterable(userIds)
        .flatMapSequential(this::findProfile, 8);
~~~

Branches may finish out of order, but results are held when necessary to emit in source order. Consequently, a slow earlier branch can cause ready results from later branches to wait in a buffer.

### 6. Do Not Use flatMap When Business Ordering Matters

Consider processing state-transition steps in event order:

~~~java
Flux<UpdateResult> results =
    Flux.fromIterable(events)
        .flatMap(event -> orderService.apply(event));
~~~

If updates affect the same order, the inner Publishers may run concurrently and complete in a different order than the input. This can leave an invalid intermediate state or wrong final state relative to the business event sequence.

When each event must be applied sequentially:

~~~java
Flux<UpdateResult> results =
    Flux.fromIterable(events)
        .concatMap(orderService::apply);
~~~

If events belong to multiple independent orders, you can group by key and process sequentially within each group while running in parallel across groups. Choose the operator and partitioning structure according to the specific consistency requirements; do not use `flatMap` simply because it generally offers higher throughput.

### 7. Set Concurrency Intentionally

`flatMap` has overloads allowing you to bound the number of concurrent inner branches and prefetch. Limiting concurrency makes sense when inner Publishers call a database, HTTP client, or another finite-capacity resource:

~~~java
Flux<EnrichedOrder> enriched =
    Flux.fromIterable(orderIds)
        .flatMap(
            id -> orderService.findById(id)
                .flatMap(this::enrichOrder),
            6
        );
~~~

Here at most six branches are subscribed concurrently within a single subscription. Concurrency is not an application-wide limit: multiple HTTP requests can create multiple separate subscriptions. If you need a global load limit, add limits at the pool, bulkhead, or admission control layer.

Do not increase concurrency without observing downstream dependencies. More concurrent requests can increase throughput when the database has spare capacity, but they can also increase queuing, lock contention, and timeouts.

### 8. When You Only Need to Wait for an Operation to Complete: Use then

Not every inner Publisher emits a value you need to keep. If a step returns **Mono<Void>** and you just need to wait for it to finish before proceeding, `then` expresses that intent clearly:

~~~java
Mono<Order> saveAndNotify(Order order) {
    return orderRepository.save(order)
        .flatMap(saved ->
            notificationService.sendCreated(saved)
                .thenReturn(saved)
        );
}
~~~

`sendCreated` returns `Mono<Void>`. `thenReturn(saved)` waits for the notification to complete and then re-emits the saved `Order`. If the notification errors, the error propagates downstream and the `Order` is not emitted as a successful result of this pipeline.

If you need to ignore the previous Publisher's value, care only about completion, and then run another `Mono`, use `then`:

~~~java
Mono<Receipt> receipt =
    auditRepository.write(order)
        .then(receiptService.create(order));
~~~

`then` discards elements emitted by the previous Publisher. It only subscribes to the next Publisher after the previous Publisher completes successfully.

### 9. Use thenMany When the Next Step Is a Flux

If the first task only needs to complete before starting a multi-element stream, use `thenMany`:

~~~java
Flux<InventoryItem> inventory =
    inventoryService.refreshIndex()
        .thenMany(inventoryRepository.findAll());
~~~

`refreshIndex()` completes before `findAll()` is subscribed. If the refresh emits an error, the inventory read stream does not start and the error propagates downstream.

Do not use `map` to return a `Flux` in this situation. `thenMany` directly states that the previous value does not matter; you only need to await completion and switch to a multi-element Publisher.

### 10. Combining Multiple Independent Publishers with zip or when

When you need to combine values from multiple independent sources, avoid nesting Publishers with `map`:

~~~java
Mono<Mono<Tuple2<Customer, Address>>> customerAndAddress =
    customerRepository.findById(customerId)
        .map(customer ->
            addressRepository.findPrimaryByCustomerId(customer.id())
                .map(address -> Tuples.of(customer, address))
        );
~~~

The snippet above creates **Mono<Mono<Tuple2<Customer, Address>>>**. You can use `flatMap` to chain the dependent step:

~~~java
Mono<CustomerProfile> customerProfile =
    customerRepository.findById(customerId)
        .flatMap(customer ->
            addressRepository.findPrimaryByCustomerId(customer.id())
                .map(address ->
                    new CustomerProfile(customer, address)
                )
        );
~~~

If two queries are independent and need to run together, `Mono.zip` clearly expresses the combination:

~~~java
Mono<CustomerProfile> customerProfile =
    Mono.zip(
        customerRepository.findById(customerId),
        preferenceRepository.findByCustomerId(customerId)
    )
    .map(tuple ->
        new CustomerProfile(tuple.getT1(), tuple.getT2())
    );
~~~

`zip` pairs values emitted by the sources. If one source completes empty, the `zip` result may complete empty because there are not enough values to build a tuple. If the Publishers only represent completion, such as `Mono<Void>`, use `Mono.when(...)` instead of `zip`:

~~~java
Mono<Void> completed =
    Mono.when(
        auditRepository.write(event),
        metricsRepository.record(event)
    );
~~~

### 11. Errors and Cancellation in a Flattened Publisher

When you use `flatMap`, the inner Publisher becomes part of the pipeline. Therefore:

- Errors from the inner Publisher propagate into the downstream error channel.
- Cancellation from downstream propagates to active inner branches as supported by the source.
- Completion of inner branches contributes to determining when the outer `Flux` completes.
- Backpressure and concurrency are managed through the composition operator.

~~~java
Mono<Profile> profile =
    Mono.just(userId)
        .flatMap(this::findProfile)
        .onErrorResume(ProfileUnavailableException.class,
            error -> cachedProfile(userId)
        );
~~~

`onErrorResume` is placed after `flatMap`, so it can observe errors from the inner lookup operation. If you kept the **Mono<Mono<Profile>>** structure, errors from the inner `Mono` would only surface when another component subscribed to that inner `Mono`; an error-handling operator on the outer `Mono` will not catch errors from an unsubscribed Publisher.

### 12. Avoid Nested subscribe() Inside map

Another wrong fix is calling `subscribe()` directly inside `map`:

~~~java
// Avoid: creates a detached subscription.
Mono<String> result =
    Mono.just(userId)
        .map(id -> {
            profileService.findProfile(id)
                .subscribe(this::sendWelcomeMessage);
            return id;
        });
~~~

The inner subscription is disconnected from the outer Publisher's lifecycle. The outer `Mono` can complete before the lookup and notification finish. Errors from the inner subscription also do not travel through the error channel managed by `result`'s caller. Cancellation from the caller will not necessarily cancel that detached work.

Chain the work into the same pipeline:

~~~java
Mono<String> result =
    Mono.just(userId)
        .flatMap(id ->
            profileService.findProfile(id)
                .flatMap(profile ->
                    notificationService.sendWelcome(profile)
                        .thenReturn(id)
                )
        );
~~~

The caller receives a single Publisher representing the entire sequence of work. Upon subscription, the pipeline performs the lookup and then sends the notification; errors and completion are combined; cancellation can reach the active steps.

### 13. Use map for Synchronous Transformations

`map` remains the right operator when the function returns a regular value rather than a Publisher:

~~~java
Mono<OrderView> view =
    orderRepository.findById(orderId)
        .map(order ->
            new OrderView(
                order.id(),
                order.status(),
                order.total()
            )
        );
~~~

Constructing `OrderView` is synchronous and introduces no additional asynchronous stream, so `map` is appropriate. Using `flatMap` here would create an unnecessary Publisher and obscure intent.

A function used with `map` must also never return `null`. Reactive Streams forbids emitting `null` as an element. If a function can return `null` from a legacy API, convert the nullable value to an appropriate reactive type using `Mono.justOrEmpty` or handle `null` before emitting.

### 14. Testing to Catch Nested Streams

The declared variable type often reveals the problem immediately:

~~~java
Flux<Mono<Profile>> nested =
    Flux.fromIterable(userIds)
        .map(this::findProfile);
~~~

If the goal is to emit `Profile`, the required type is **Flux<Profile>**:

~~~java
Flux<Profile> flattened =
    Flux.fromIterable(userIds)
        .flatMap(this::findProfile);
~~~

You can use `StepVerifier` to verify the elements actually emitted:

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(
        Flux.just("user-1", "user-2")
            .flatMap(this::findProfile)
    )
    .expectNextCount(2)
    .verifyComplete();
~~~

If ordering is part of the contract, use `concatMap` or `flatMapSequential` and verify the exact order:

~~~java
StepVerifier.create(
        Flux.just("user-1", "user-2")
            .concatMap(this::findProfile)
    )
    .expectNextMatches(profile -> profile.id().equals("user-1"))
    .expectNextMatches(profile -> profile.id().equals("user-2"))
    .verifyComplete();
~~~

### 15. Proving That Inner Publishers Are Not Subscribed

A small test can clarify the difference between `map` and `flatMap`. Use `Mono.fromCallable` to track when inner work actually runs:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

import static org.junit.jupiter.api.Assertions.assertEquals;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

AtomicInteger executions = new AtomicInteger();

Function<Integer, Mono<Integer>> loadValue =
    id -> Mono.fromCallable(() -> executions.incrementAndGet() + id);

Flux<Mono<Integer>> nested =
    Flux.just(1, 2)
        .map(loadValue);

StepVerifier.create(nested)
    .expectNextCount(2)
    .verifyComplete();

assertEquals(0, executions.get());
~~~

The outer `Flux` emits two `Mono`s, yet the callable has not run because nothing subscribed to them. When `map` is replaced with `flatMap`, the inner `Mono`s are subscribed and the callable executes:

~~~java
Flux<Integer> flattened =
    Flux.just(1, 2)
        .flatMap(loadValue);

StepVerifier.create(flattened)
    .expectNextCount(2)
    .verifyComplete();

assertEquals(2, executions.get());
~~~

In a complete test suite, place the two cases in separate tests or recreate `AtomicInteger` for each test. Make sure to `import static` `assertEquals` from JUnit Jupiter. The example uses a counter to illustrate subscription; avoid putting such mutable counters into production logic.

### 16. Common Mistakes and Fixes

| Pattern | Problem | Fix |
| --- | --- | --- |
| `map` with a function returning `Mono` | Creates a nested `Mono` | Use `flatMap` |
| `map` with a function returning a Publisher inside `Flux` | Creates a `Flux` containing Publishers | Use `flatMap` or an ordered variant |
| `subscribe()` inside `map` | Creates a detached subscription, hard to manage errors and cancellation | Return the Publisher and chain with `flatMap` |
| `flatMap` for updates requiring sequential execution | Branches may run concurrently and finish out of order | Use `concatMap` |
| Need concurrency while preserving order | `flatMap` does not guarantee source order | Use `flatMapSequential` |
| Using `zip` for `Mono<Void>` instances | No values available to build a tuple | Use `Mono.when` |
| Using `map` for a function that may return `null` | May error because Publishers cannot emit `null` | Use `Mono.justOrEmpty` or represent results explicitly |

### 17. Operator Selection Workflow

Before adding a step to a pipeline, check what that step's function returns:

1. If it returns a synchronous value, use `map`.
2. If it returns a `Mono` or Publisher and you need to flatten its result into the stream, use `flatMap` or an appropriate variant.
3. If each inner task must run sequentially, use `concatMap`.
4. If you want concurrent execution while emitting in source order, use `flatMapSequential`.
5. If you only need to wait for an operation to finish and then continue, use `then` or `thenMany`.
6. If you need to combine values from multiple independent sources, use `zip`.
7. If multiple operations only need to complete, use `Mono.when`.
8. Verify that concurrency, ordering, errors, and cancellation match the business contract.

In the `REACTIVE_PROGRAMMING` module, avoid nested streams by choosing operators according to each step's return type. `map` transforms synchronous values; `flatMap` composes asynchronous Publishers; `concatMap` and `flatMapSequential` add ordering policies; `then`, `thenMany`, `zip`, and `when` express other coordination patterns. When all work resides inside one pipeline, the subscriber can properly manage data, errors, backpressure, and cancellation from end to end.
