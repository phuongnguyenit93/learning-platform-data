# Calling block() on the Event Loop or Inside a Running Chain

In reactive Java applications, `Mono` and `Flux` describe an asynchronous processing workflow. Operators combine work without needing to hold onto a thread while waiting for results. Calling `block()` in the middle of that workflow forfeits this benefit: the current thread must stop until the Publisher emits a result or terminates.

A common mistake is calling `block()` inside a WebFlux controller, inside `map` or `flatMap`, inside a `subscribe` callback, or on a scheduler meant for non-blocking work. The consequences can be blocked event loops, reduced throughput, growing queues, cascading timeouts, and even deadlocks when the awaited work requires the very thread or scheduler being blocked.

This lesson highlights the dangerous places, shows how to chain Publishers using `map`, `flatMap`, `zip`, and `then`, explains how to isolate legacy blocking APIs with `fromCallable` and `boundedElastic`, and covers the rare cases where synchronous waiting at an imperative boundary is acceptable.

## 1. What Does block() Actually Do?

Methods such as `Mono.block()`, `Mono.block(Duration)`, `Mono.blockOptional()`, `Flux.blockFirst()`, and `Flux.blockLast()` subscribe to a Publisher and then block the calling thread until it receives a result or a terminal signal.

~~~java
Mono<User> userPublisher = userRepository.findById(userId);

// The calling thread stops here until the Mono emits a result or completes.
User user = userPublisher.block();
~~~

`block()` does not turn a source into a safe synchronous API. It simply creates a subscription and waits for the result on the current thread. If the Publisher needs the currently held thread to continue emitting signals, waiting can prevent the system from making progress.

Also keep in mind:

- Each call to `block()` creates a new subscription. With a cold Publisher, I/O or side effects may run again.
- If `Mono` completes empty, `block()` returns `null`; `blockOptional()` represents this case as `Optional.empty()`.
- If the Publisher emits an error, that error is thrown on the calling thread.
- `block(Duration)` sets a wait timeout, but it does not make the operation non-blocking. On timeout, Reactor requests cancellation of the subscription; whether the underlying I/O actually stops depends on the source and driver.
- For `Flux`, `blockFirst()` and `blockLast()` wait for the respective element; they are not an appropriate way to consume a stream inside a reactive pipeline.

A blocking call at an imperative boundary can be useful in a command-line program or a controlled synchronous adapter. In a reactive request path, it is usually a sign of a design flaw.

## 2. Why Must the Event Loop Never Wait?

WebFlux typically uses a small number of event loop threads to handle many connections. The event loop receives socket events, dispatches reads/writes, and resumes callbacks when data is ready. Each thread must return to serving other connections rather than sitting idle waiting on a database query or HTTP response.

~~~mermaid
flowchart TD
    A["Event loop receives request"] --> B["Run reactive handler"]
    B --> C{"Does it call block()?"}
    C -->|No| D["Register I/O and return thread to event loop"]
    D --> E["Event loop handles other connections"]
    E --> F["I/O completes, callback resumes pipeline"]
    C -->|Yes| G["Thread is held waiting for result"]
    G --> H["Other connections must wait"]
    H --> I["Queue and latency increase"]
~~~

If an event loop thread is blocked, the other connections assigned to that loop are affected as well. When many requests call `block()` concurrently, the number of available threads does not scale with request count; system throughput can drop even while CPU usage remains low.

Some Reactor threads are marked as non-blocking. If Reactor blocking APIs are called on those threads, Reactor may throw `IllegalStateException` to flag the mistake. Not receiving an exception does not prove the call is safe: a thread can still be blocked in an environment without such detection enabled.

## 3. Do Not Call block() in a WebFlux Controller

The following example blocks the thread executing the handler:

~~~java
@GetMapping("/users/{id}")
Mono<UserView> getUser(@PathVariable String id) {
    User user = userService.findById(id).block();
    return Mono.just(UserView.from(user));
}
~~~

The handler declares a `Mono` return type, yet it has already waited for the result before returning the Publisher. If the handler runs on an event loop, that thread is held for the entire duration of the query.

Return the Publisher and let WebFlux subscribe:

~~~java
@GetMapping("/users/{id}")
Mono<UserView> getUser(@PathVariable String id) {
    return userService.findById(id)
        .map(UserView::from);
}
~~~

If data may not exist, define the empty contract explicitly:

~~~java
@GetMapping("/users/{id}")
Mono<ResponseEntity<UserView>> getUser(@PathVariable String id) {
    return userService.findById(id)
        .map(UserView::from)
        .map(ResponseEntity::ok)
        .defaultIfEmpty(ResponseEntity.notFound().build());
}
~~~

This approach lets the server schedule I/O and respond according to the Publisher's signals. There is no need to call `subscribe()` or `block()` manually in the controller.

## 4. Do Not Call block() Inside map or flatMap

`map` is meant for fast, synchronous transformations on an already-available value. If the inner function needs to invoke another Publisher, use `flatMap` to connect the two workflows.

Wrong example:

~~~java
Mono<OrderView> view = orderRepository.findById(orderId)
    .map(order -> {
        Stock stock = inventoryClient.check(order.sku()).block();
        return new OrderView(order, stock);
    });
~~~

The mapper holds the thread emitting `orderRepository`'s signal to wait for `inventoryClient`. If the mapper runs on an event loop or a non-blocking scheduler, it blocks the very place where Reactor needs to continue processing.

Right approach:

~~~java
Mono<OrderView> view = orderRepository.findById(orderId)
    .flatMap(order ->
        inventoryClient.check(order.sku())
            .map(stock -> new OrderView(order, stock))
    );
~~~

`flatMap` accepts the inner Publisher and merges its signals into the parent pipeline. The thread does not need to wait synchronously; Reactor coordinates the subscription and result according to the reactive protocol.

If the next step simply transforms a value that is already in hand, keep `map`. If the next step returns a `Mono` or `Flux`, typically use `flatMap`, `concatMap`, or a combination operator matching the business ordering requirement.

## 5. Combining Independent Sources with zip

There is no need to call `block()` sequentially to fetch two independent results and build a composite object.

Wrong example:

~~~java
User user = userRepository.findById(userId).block();
List<Order> orders = orderRepository.findByUserId(userId).collectList().block();

return Mono.just(new Dashboard(user, orders));
~~~

This style creates two synchronous subscriptions and holds a thread while waiting for each source.

Combine both sources into a single Publisher:

~~~java
Mono<Dashboard> dashboard = Mono.zip(
    userRepository.findById(userId),
    orderRepository.findByUserId(userId).collectList(),
    Dashboard::new
);
~~~

`Mono.zip` waits for the sources to emit values and then invokes the combinator function. The sources can proceed asynchronously; the pipeline does not need to hold the calling thread to wait for each source.

If a source can complete empty, define its business meaning before combining. You can use `defaultIfEmpty` when a default value is genuinely valid, or `switchIfEmpty` to emit a domain error. Do not use `null` as a fallback value because Reactive Streams forbids `onNext(null)`.

## 6. When You Only Need to Wait for Multiple Operations to Complete

If the operations do not need to return values to combine, use `Mono.when` or `Mono.whenDelayError` instead of blocking each operation:

~~~java
Mono<Void> saveAll(Order order, AuditRecord audit) {
    return Mono.when(
        orderRepository.save(order),
        auditRepository.save(audit)
    ).then();
}
~~~

`Mono.when` completes when all sources complete and emits an error if a source errors according to the operator's semantics. If you need to hold off emitting errors until the other sources finish, consider `whenDelayError`.

Do not use `Mono.zip` to combine multiple `Mono<Void>` instances expecting a tuple: `Mono<Void>` normally completes empty without emitting a value to build a tuple. Choose the operator based on the data contract you need to receive.

## 7. Isolating Legacy Blocking APIs with fromCallable

Sometimes an application must call an older library that only provides synchronous methods, such as JDBC, a legacy SDK, or a blocking file API. You cannot make that method non-blocking merely by wrapping it in `Mono.just`.

Wrong example:

~~~java
Mono<Customer> customer = Mono.just(
    legacyClient.loadCustomer(customerId)
);
~~~

The argument to `Mono.just` is evaluated immediately when building the pipeline. The blocking call happens before the subscription begins, on the thread calling the method.

Use `Mono.fromCallable` and offload the call to `Schedulers.boundedElastic()`:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Customer> customer = Mono.fromCallable(
        () -> legacyClient.loadCustomer(customerId)
    )
    .subscribeOn(Schedulers.boundedElastic());
~~~

`fromCallable` defers invoking the method until subscription time. `subscribeOn(boundedElastic())` moves the blocking work to a scheduler designed for tasks that may wait for a long time. The event loop is returned to handle other requests.

If the legacy API returns a nullable value, `fromCallable` represents `null` as an empty completion. Handle it with `switchIfEmpty` or `defaultIfEmpty` per the domain contract.

For a single blocking call, this is the standard wrapping pattern. Do not wrap a reactive chain and call `block()` inside `fromCallable` if you can call the underlying blocking API directly; isolate the exact blocking operation that needs integration.

## 8. Choosing the Right Scheduler and Understanding Its Limits

`subscribeOn` affects where the subscription and source begin executing. `publishOn` switches processing of subsequent operators to the specified scheduler. Neither turns a blocking API into a non-blocking one; they only determine where work runs.

| Work Type | Common Pattern |
|---|---|
| Non-blocking reactive I/O, such as R2DBC or WebClient | Keep the pipeline reactive; usually no extra scheduler is needed just to "run in the background." |
| Unavoidable blocking API | `fromCallable(...).subscribeOn(Schedulers.boundedElastic())`. |
| CPU-bound computation | `publishOn(Schedulers.parallel())` or a dedicated CPU scheduler. |
| Server event loop dispatching | Do not call blocking APIs on that thread. |

Do not switch a Publisher to `Schedulers.parallel()` and then call `block()` inside `map`. `parallel` is meant for CPU-bound work and its threads are marked non-blocking; Reactor's blocking APIs may throw an exception there.

Nor should `boundedElastic` be treated as a dumping ground for everything. The scheduler has worker and queue limits. If you push more blocking tasks than its capacity, tasks will wait in the queue and latency will increase. Measure and configure limits matching the legacy system's capacity.

## 9. Deadlock When Waiting for Work That Needs the Same Scheduler

A dangerous scenario occurs when a thread running a task blocks while waiting for a Publisher that needs that very same scheduler to execute.

~~~mermaid
sequenceDiagram
    participant W as Single Worker
    participant P as Outer Pipeline
    participant I as Inner Publisher

    W->>P: Run callback
    P->>I: Subscribe inner Publisher
    P->>W: block() waits for result
    Note over W: Worker is held, cannot run other tasks
    I--xW: Needs the same worker to emit result
    Note over P,I: No progress until timeout or cancellation
~~~

Illustrative example:

~~~java
Mono<String> result =
    Mono.just("start")
        .publishOn(Schedulers.single())
        .map(value ->
            Mono.delay(Duration.ofMillis(10), Schedulers.single())
                .map(tick -> value + "-done")
                .block()
        );
~~~

The `map` callback runs on the single scheduler and then blocks waiting for a Publisher whose timer needs that exact same scheduler to emit a signal. The single thread is held by `block()`, so the timer cannot be processed until the thread is released. In configurations with blocking detection, Reactor may throw `IllegalStateException` before the hang persists.

Connect the inner Publisher with `flatMap` so the thread does not have to wait:

~~~java
Mono<String> result =
    Mono.just("start")
        .flatMap(value ->
            Mono.delay(Duration.ofMillis(10))
                .map(tick -> value + "-done")
        );
~~~

This example illustrates why the pipeline must remain composed: the scheduler can process signals once the preceding task yields control.

## 10. Do Not Block Inside subscribe or doOnNext Callbacks

Callbacks of `subscribe`, `doOnNext`, `doOnSuccess`, and `doOnEach` typically run on the thread emitting the signal. Calling a blocking API there can block the thread emitting data.

Example to avoid:

~~~java
source.subscribe(value -> {
    AuditResult audit = auditClient.write(value).block();
    log.info("audit={}", audit);
});
~~~

If the audit is a required step in the workflow, bring it into the pipeline:

~~~java
Mono<Result> result = source
    .flatMap(value ->
        auditClient.write(value)
            .thenReturn(Result.from(value))
    );
~~~

If you are only logging or recording metrics, callbacks should be short and never wait on I/O. For asynchronous side effects, use operator composition so errors and cancellation remain part of the same pipeline.

Also avoid calling nested `subscribe()` inside business methods just to kick off an inner Publisher and discard the result. A detached subscription prevents the caller from coordinating errors, cancellation, or completion timing of the inner work.

## 11. Use block() Only at Controlled Imperative Boundaries

There are programs without an external reactive runtime, such as CLIs, migration utilities, or adapters that must return a synchronous type. At that boundary, waiting for the result can be a deliberate choice.

If waiting is unavoidable:

- Perform it only on a thread belonging to an imperative caller, never on an event loop or non-blocking scheduler.
- Set a finite timeout using `block(Duration)` so it never waits indefinitely.
- Define how `Mono.empty()` and errors are handled.
- Understand that each call to `block` creates a new subscription.
- Do not hold locks or transactions unnecessarily while waiting.
- Verify whether cancelling the source on timeout actually stops the underlying work.

Example in a synchronous adapter called from a dedicated worker thread:

~~~java
User loadUserForLegacyCaller(String userId) {
    return userService.findById(userId)
        .block(Duration.ofSeconds(2));
}
~~~

This is a boundary converting from reactive to imperative; the caller must ensure the method is never invoked from an event loop or non-blocking thread. If the imperative API can accept a `CompletableFuture`, `Mono.toFuture()` often preserves asynchrony across the boundary without blocking.

Do not put `block()` into a WebFlux controller, reactive repository, reactive service, or pipeline callback merely because a calling layer wants a direct value. Let the outermost layer bear responsibility for choosing how to consume the result.

## 12. Converting to CompletableFuture Without Synchronous Waiting

If an integration API requires a `CompletableFuture`, you can convert a `Mono` using `toFuture()`:

~~~java
CompletableFuture<User> future =
    userService.findById(userId).toFuture();
~~~

`toFuture()` subscribes to the Mono and returns a future. The caller can chain subsequent steps with `thenApply`, `thenCompose`, or `thenCombine` without calling `get()`:

~~~java
CompletableFuture<UserView> view =
    userService.findById(userId)
        .toFuture()
        .thenApply(UserView::from);
~~~

If you need to convert from a `CompletableFuture` into Reactor, use `Mono.fromFuture`. Do not call `join()` to get the result before creating the Mono:

~~~java
Mono<User> user =
    Mono.fromFuture(() -> legacyClient.findUserAsync(userId));
~~~

The supplier defers creating the future until subscription time. This keeps the pipeline lazy if the client starts work as soon as the future is created.

## 13. Testing Without Blocking Inside the Pipeline

Use `StepVerifier` to verify values, empty completions, errors, and completion. `verifyComplete()` awaits the terminal signal in the test harness; there is no need to call `block()` inside application logic.

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void serviceComposesInnerPublisher() {
    Mono<String> result = Mono.just("order-1")
        .flatMap(orderId ->
            Mono.just(orderId + "-checked")
        );

    StepVerifier.create(result)
        .expectNext("order-1-checked")
        .verifyComplete();
}
~~~

You can verify that a blocking API only runs on subscription and executes on the intended scheduler:

~~~java
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void blockingApiRunsOnIsolatedScheduler() {
    AtomicReference<String> executingThread = new AtomicReference<>();
    Scheduler io = Schedulers.newBoundedElastic(2, 10, "blocking-test");

    try {
        Mono<String> legacy = Mono.fromCallable(() -> {
                executingThread.set(Thread.currentThread().getName());
                return "loaded";
            })
            .subscribeOn(io);

        StepVerifier.create(legacy)
            .expectNext("loaded")
            .verifyComplete();

        assertTrue(executingThread.get().startsWith("blocking-test"));
    } finally {
        io.dispose();
    }
}
~~~

This example creates a named scheduler to verify the execution thread and disposes it after the test. In an application, schedulers should be managed as part of a bean or owning component's lifecycle rather than created per request.

## 14. Calls to Inspect During Code Review

| Smell | Risk | Fix |
|---|---|---|
| `block()` in a WebFlux controller | Blocks the event loop | Return `Mono` or `Flux`. |
| `block()` inside `map` | Waits on inner Publisher on the signal-emitting thread | Use `flatMap`. |
| `block()` in `doOnNext` or `subscribe` | Blocks callback and detaches side effect from pipeline | Compose side effect with operators. |
| `Mono.just(blockingCall())` | Blocking happens immediately when building pipeline | Use `fromCallable` and `boundedElastic`. |
| `future.join()` or `future.get()` in handler | Synchronous wait on request thread | Use `Mono.fromFuture` or stay with `CompletableFuture`. |
| `block()` on `single` or `parallel` | May be rejected by Reactor or cause starvation | Avoid blocking; isolate blocking APIs on `boundedElastic`. |
| Multiple `block()` calls on the same cold Publisher | Creates multiple subscriptions and may repeat I/O | Combine once with `zip` or share results intentionally. |
| Using `block(Duration)` as a universal fix | Timeout does not make the API non-blocking | Fix composition and manage cancellation. |

During code review, look for all blocking variants: `block`, `blockOptional`, `blockFirst`, `blockLast`, `toIterable`, `toStream`, `Future.get`, `CompletableFuture.join`, `CountDownLatch.await`, and similar synchronous APIs. Inspect the thread on which they are called, not just the name of the method containing them.

## 15. Checklist for Keeping Pipelines Non-Blocking

Before approving a reactive change, check:

1. Do reactive controllers and services return Publishers instead of waiting for results?
2. Is every call returning `Mono` or `Flux` combined with the appropriate operator?
3. Does `map` perform only synchronous transformations, while inner Publishers are chained with `flatMap` or an equivalent operator?
4. Are legacy blocking APIs wrapped in `fromCallable` and executed on an appropriate scheduler?
5. Are event loops and non-blocking schedulers free of `block`, `get`, `join`, or `await`?
6. Have nested subscriptions and detached side effects been avoided?
7. Are empty, error, timeout, and cancellation policies clearly defined?
8. If an imperative boundary is unavoidable, does it have a dedicated thread and a finite timeout?
9. Do tests use `StepVerifier` to assert signals instead of calling `block` in business code?

Reactive Programming preserves scalability only when threads are not held waiting on work that is already asynchronous. Compose Publishers with `map`, `flatMap`, `zip`, and `then`; isolate blocking APIs with `fromCallable` and `boundedElastic`; and use `block` only at controlled imperative boundaries. Reviewing execution threads, subscription lifecycles, and cancellation properly prevents event loop starvation, scheduler starvation, and deadlocks in reactive Java applications.
