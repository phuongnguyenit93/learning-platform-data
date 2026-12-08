# Converting CompletableFuture Without Blocking for Results

Java has many asynchronous APIs built around `CompletableFuture`. A legacy library may return a future for an HTTP call, data query, or background computation, while the rest of the application uses Project Reactor with `Mono` and `Flux`. When combining both models, you need to convert results without calling `get()` or `join()` to block the current thread.

Reactor provides `Mono.fromFuture` to bring a `CompletableFuture` into a reactive pipeline and `Mono.toFuture` to convert a `Mono` into a future when interfacing with imperative APIs. Conversion requires clarifying when execution begins, how results are shared, null handling, errors, cancellation, and execution threads.

Types such as `User`, `Order`, `Dashboard`, and clients in the examples are illustrative domain types defined by the application.

## 1. Why avoid get() or join() in the pipeline?

`CompletableFuture.get()` and `join()` block waiting for completion. Calling them on an event loop or a thread processing a reactive pipeline holds that thread until the future finishes. When many requests wait concurrently, occupied threads accumulate and reduce application capacity.

The following example blocks the calling thread:

~~~java
CompletableFuture<User> future = legacyClient.findUserAsync(userId);
User user = future.join();

return Mono.just(user);
~~~

Even though the underlying data source is asynchronous, `join()` turns the snippet into a synchronous wait. This can stall the event loop in Spring WebFlux or tie up worker threads unnecessarily.

Convert the future into a Mono so the pipeline registers to receive the result when the future completes:

~~~java
Mono<User> user = Mono.fromFuture(
    legacyClient.findUserAsync(userId)
);
~~~

`Mono.fromFuture` does not block the calling thread waiting for the future. It attaches a callback to receive completion and emits the value or error through the Reactive Streams protocol.

## 2. Converting CompletableFuture to Mono with fromFuture

A `CompletableFuture<T>` represents at most one future result. Therefore, its Reactor counterpart is typically `Mono<T>`.

~~~java
import java.util.concurrent.CompletableFuture;
import reactor.core.publisher.Mono;

CompletableFuture<User> future =
    legacyClient.findUserAsync(userId);

Mono<User> user = Mono.fromFuture(future);
~~~

When the future completes successfully with a value, Mono emits that value and completes. When the future completes exceptionally, Mono emits `onError`. If the future completes successfully with `null`, Mono does not emit `onNext(null)`; it completes empty because Reactive Streams forbids emitting null.

Distinguish wrapping an already-created future from creating the future at subscription time:

- `Mono.fromFuture(future)` accepts an existing future. If the call creating the future triggers I/O immediately, work has already started before the Mono is subscribed to.
- `Mono.fromFuture(() -> createFuture())` accepts a supplier. The supplier runs upon subscription, deferring future creation until consumption time.

Example using a supplier:

~~~java
Mono<User> user = Mono.fromFuture(
    () -> legacyClient.findUserAsync(userId)
);
~~~

This fits when you want to keep the pipeline lazy. Each subscription can create its own future and perform an independent call, depending on client behavior.

## 3. Lazy vs. eager: when work begins

In Reactor, building a pipeline normally does not start I/O until subscription. Many CompletableFuture APIs, however, start work immediately when the future-returning method is invoked.

Example:

~~~java
CompletableFuture<User> future =
    legacyClient.findUserAsync(userId); // Work may start right here.

Mono<User> user = Mono.fromFuture(future); // Only wraps the already-running future.
~~~

If work should begin only when a subscriber subscribes:

~~~java
Mono<User> user = Mono.fromFuture(
    () -> legacyClient.findUserAsync(userId)
);
~~~

This matters when a pipeline is constructed ahead of time, stored in a variable, or executed only if a request actually reaches consumption.

The supplier also affects invocation count:

~~~java
Mono<User> lazyUser = Mono.fromFuture(
    () -> legacyClient.findUserAsync(userId)
);
~~~

If two Subscribers subscribe independently to `lazyUser`, the supplier runs twice and creates two futures. If multiple Subscribers should share one result, you can share the Mono:

~~~java
Mono<User> sharedUser = Mono.fromFuture(
        () -> legacyClient.findUserAsync(userId)
    )
    .cache();
~~~

`cache()` shares the result and retains signals for replay per cache semantics. Use it when sharing results is intentional and paired with an appropriate lifecycle policy. For data that must stay fresh per request or over time, do not cache indefinitely just to avoid calling the API multiple times.

Conversely, if you pass the same `future` instance to `Mono.fromFuture(future)` and subscribe multiple times, subscribers observe the same already-created future. Watch out for cancellation: one subscriber canceling can cancel the shared future by default, affecting other subscribers.

If you intentionally share a single future across subscribers and do not want one subscriber's cancellation to cancel the shared future, Reactor provides an overload accepting a `suppressCancel` flag:

~~~java
Mono<User> shared = Mono.fromFuture(sharedFuture, true);
~~~

With that flag, canceling one subscription does not propagate cancel to the underlying future. The application still needs an owner responsible for lifecycle and deciding when shared work terminates.

## 4. Combining multiple independent CompletableFutures

When several APIs return independent futures, convert each into a Mono and compose them with `Mono.zip`. This keeps the pipeline reactive without calling `join()` to fetch each result.

~~~java
import java.util.List;
import reactor.core.publisher.Mono;

record Dashboard(User user, List<Order> orders) {}

Mono<Dashboard> dashboard = Mono.zip(
    Mono.fromFuture(() -> userClient.findUserAsync(userId)),
    Mono.fromFuture(() -> orderClient.findOrdersAsync(userId)),
    Dashboard::new
);
~~~

Both suppliers are invoked upon subscription. The futures can progress concurrently depending on the clients and executors they use. Once both Monos produce values, the combinator builds the Dashboard.

If you prefer keeping composition inside CompletableFuture before bridging to Reactor, use `thenCombine`:

~~~java
CompletableFuture<Dashboard> dashboardFuture =
    userClient.findUserAsync(userId)
        .thenCombine(
            orderClient.findOrdersAsync(userId),
            Dashboard::new
        );

Mono<Dashboard> dashboard = Mono.fromFuture(dashboardFuture);
~~~

`thenCombine` merges the results of two futures once both complete normally. Neither approach blocks threads. Choose the first when subsequent logic lives in Reactor; choose the second when integrating an API already orchestrated with CompletableFuture.

Do not use `allOf(...).join()` inside a reactive pipeline to wait for multiple futures. Once in Reactor, `Mono.zip` usually expresses the intent of combining single results directly.

## 5. Chaining dependent operations

If the second future needs data returned by the first, use `flatMap` after converting the first future to a Mono:

~~~java
Mono<OrderDetails> details =
    Mono.fromFuture(() -> orderClient.findOrderAsync(orderId))
        .flatMap(order ->
            Mono.fromFuture(
                () -> customerClient.findCustomerAsync(order.customerId())
            ).map(customer ->
                new OrderDetails(order, customer)
            )
        );
~~~

Loading the customer is initiated only after receiving the order and extracting `customerId`. `flatMap` maintains the dependency inside the pipeline without blocking via `get()`.

If staying within the CompletableFuture API, the corresponding method is usually `thenCompose`:

~~~java
CompletableFuture<OrderDetails> detailsFuture =
    orderClient.findOrderAsync(orderId)
        .thenCompose(order ->
            customerClient.findCustomerAsync(order.customerId())
                .thenApply(customer ->
                    new OrderDetails(order, customer)
                )
        );

Mono<OrderDetails> details = Mono.fromFuture(detailsFuture);
~~~

`thenApply` transforms a result synchronously; `thenCompose` chains another future-returning operation. In Reactor, `map` and `flatMap` express those respective intents.

## 6. Converting Mono to CompletableFuture with toFuture

When a library or integration layer accepts only CompletableFuture, convert a Mono using `toFuture()`:

~~~java
Mono<User> user = userRepository.findById(userId);

CompletableFuture<User> userFuture = user.toFuture();
~~~

Calling `toFuture()` subscribes to the Mono and returns a future representing the result. Thus, it acts as a pipeline trigger boundary: calling `toFuture()` starts consumption.

Termination cases map as follows:

| Mono outcome | CompletableFuture outcome |
|---|---|
| Emits one value then completes | Future completes normally with that value. |
| Completes empty | Future completes normally with `null`. |
| Emits an error | Future completes exceptionally with the corresponding error. |
| Future is canceled | The Reactor subscription is requested to cancel. |

CompletableFuture has no separate representation for “completed with no value”. If you need to distinguish presence from absence, wrap in Optional:

~~~java
CompletableFuture<Optional<User>> userFuture =
    userRepository.findById(userId)
        .map(Optional::of)
        .defaultIfEmpty(Optional.empty())
        .toFuture();
~~~

This lets callers distinguish `Optional.empty()` from an error. Avoid relying on null as a business convention when a clearer state representation is possible.

## 7. Cancellation and work ownership

Cancellation must be considered in both conversion directions.

When using `Mono.fromFuture`, if the subscriber cancels, Reactor by default propagates cancel to the CompletableFuture. However, `CompletableFuture.cancel(true)` does not guarantee that the running thread is interrupted or that underlying I/O stops immediately. Actual termination depends on how the client implements the future and whether it supports request cancellation.

When using `Mono.toFuture()`, if the caller cancels the returned future, Reactor requests cancellation of the underlying subscription. This propagates cancellation back into the pipeline, though the source still needs cancellation support to halt real work.

Example with a request that may be canceled when a client disconnects:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;

Mono<Response> response = Mono.fromFuture(
    () -> legacyClient.callAsync(request)
);

return response
    .timeout(Duration.ofSeconds(3))
    .onErrorMap(TimeoutException.class,
        error -> new UpstreamTimeoutException(error));
~~~

On timeout, Reactor terminates the branch with a timeout error and requests upstream cancellation. If the future/client supports cancellation, the external request may be aborted. If the client merely marks the future canceled while continuing I/O, underlying resources may stay in use until the operation finishes on its own.

Do not treat future cancellation as certainty that the target server halted processing. For side-effecting operations, design idempotency keys or status-check mechanisms if you must handle cases where the caller times out while the target system completes.

## 8. Errors from CompletableFuture in a Reactor pipeline

A future can complete exceptionally. When bridged into a Mono, the failure becomes `onError`, so standard Reactor operators apply:

~~~java
Mono<User> user = Mono.fromFuture(
        () -> userClient.findUserAsync(userId)
    )
    .onErrorMap(error ->
        new UserLookupException("Failed to load user", error)
    );
~~~

If a valid fallback value exists, use `onErrorResume`:

~~~java
Mono<User> user = Mono.fromFuture(
        () -> userClient.findUserAsync(userId)
    )
    .onErrorResume(error -> {
        log.warn("Failed to load user {}", userId, error);
        return Mono.just(User.anonymous());
    });
~~~

Use fallback values only when business rules allow. If the error is an authentication failure or missing mandatory data, substituting a default user can mask real issues.

Some future APIs wrap root causes inside `CompletionException` or `ExecutionException`. Inspect the cause chain when logging and normalize errors in one place if the application requires consistent classification. Do not assume every library wraps exceptions identically.

If the operation has a timeout at the future layer, you can map it into a domain error in Reactor. Avoid configuring timeouts at multiple layers without a clear policy, as each layer may cancel or terminate at a different point.

## 9. Null values and empty Monos

Reactive Streams forbids `onNext(null)`. Therefore, if a CompletableFuture completes normally with `null`, `Mono.fromFuture` represents that result as `Mono.empty()`.

~~~java
CompletableFuture<User> future =
    CompletableFuture.completedFuture(null);

Mono<User> user = Mono.fromFuture(future);
~~~

You can handle empty results with `switchIfEmpty`:

~~~java
Mono<User> user = Mono.fromFuture(
        () -> userClient.findUserAsync(userId)
    )
    .switchIfEmpty(Mono.error(
        new UserNotFoundException(userId)
    ));
~~~

Clarify what null means in the legacy API. It might signify record not found, no content, or an API design flaw. Turning it into `Mono.empty()` is technical behavior; business decisions belong explicitly at the calling layer.

In the reverse direction, `Mono.empty().toFuture()` completes the future normally with null. If the caller needs to detect emptiness explicitly, convert to Optional as shown earlier.

## 10. Threads and Executors during conversion

CompletableFuture typically uses an executor chosen by the library creating the future. Non-Async methods like `thenApply` may execute on the thread that completed the future or the thread registering the continuation, depending on completion state and timing. `thenApplyAsync` lets you select an executor for the continuation.

When converting a future to Mono, the callback receiving the result may run on the thread completing the future. Subsequent synchronous operators may run on that thread until a scheduler boundary is reached.

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> result = Mono.fromFuture(
        () -> legacyClient.fetchAsync(id)
    )
    .publishOn(Schedulers.parallel())
    .map(this::cpuIntensiveTransform);
~~~

`publishOn` switches subsequent operators onto the designated scheduler. This is how you separate CPU processing from the future-completion thread.

If the supplier constructs a future from a blocking API, you can shift when the supplier executes onto `boundedElastic`:

~~~java
import java.util.concurrent.CompletableFuture;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<User> user = Mono.fromFuture(
        () -> CompletableFuture.completedFuture(
            legacyBlockingClient.findUser(userId)
        )
    )
    .subscribeOn(Schedulers.boundedElastic());
~~~

The snippet above illustrates where the supplier runs, yet if the API is blocking, it is usually clearer to use `Mono.fromCallable` with `subscribeOn(boundedElastic())`, since there is no need to allocate a CompletableFuture just to wrap a synchronous call:

~~~java
Mono<User> user = Mono.fromCallable(
        () -> legacyBlockingClient.findUser(userId)
    )
    .subscribeOn(Schedulers.boundedElastic());
~~~

`subscribeOn` can control where the `fromFuture` supplier is invoked; it does not change the executor the future library uses for work it already launched. `publishOn` controls where downstream operators process signals. Pick the right boundary rather than scattering schedulers arbitrarily.

## 11. Do not create detached subscriptions with subscribe

Once you have a Mono from a future, keep composing the pipeline and let the application boundary decide consumption:

~~~java
Mono<OrderView> view = Mono.fromFuture(
        () -> orderClient.findOrderAsync(orderId)
    )
    .flatMap(order ->
        Mono.fromFuture(
            () -> inventoryClient.checkAsync(order.productId())
        ).map(stock -> new OrderView(order, stock))
    );
~~~

Do not call `subscribe()` inside a business method just to extract a value and return `void` or mutate a field:

~~~java
void loadOrder(String orderId) {
    Mono.fromFuture(() -> orderClient.findOrderAsync(orderId))
        .subscribe(order -> this.currentOrder = order);
}
~~~

This creates a detached subscription; the caller cannot compose its errors, cancellation, or lifecycle. Return `Mono<Order>` or `CompletableFuture<Order>` according to the caller's contract. Only convert to a future at the boundary where that API is genuinely required.

## 12. Testing conversions with StepVerifier

`StepVerifier` tests the behavior of a Mono created from a future without blocking via `get()` or `join()`.

The test methods below belong to the same test class and share these imports:

~~~java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.Exceptions;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
~~~

Testing a future completing normally:

~~~java
@Test
void fromFuturePhatGiaTriKhiFutureHoanTat() {
    CompletableFuture<String> future =
        CompletableFuture.completedFuture("ready");

    StepVerifier.create(Mono.fromFuture(future))
        .expectNext("ready")
        .verifyComplete();
}
~~~

Testing that the supplier runs only on subscription:

~~~java
@Test
void fromFutureSupplierChiChayKhiSubscribe() {
    AtomicInteger calls = new AtomicInteger();

    Mono<String> result = Mono.fromFuture(() -> {
        calls.incrementAndGet();
        return CompletableFuture.completedFuture("ok");
    });

    assertEquals(0, calls.get());

    StepVerifier.create(result)
        .expectNext("ok")
        .verifyComplete();

    assertEquals(1, calls.get());
}
~~~

Testing errors:

~~~java
@Test
void fromFutureChuyenLoiThanhOnError() {
    CompletableFuture<String> future = new CompletableFuture<>();
    future.completeExceptionally(
        new IllegalStateException("remote failed")
    );

    StepVerifier.create(Mono.fromFuture(future))
        .expectErrorMatches(error ->
            Exceptions.unwrap(error) instanceof IllegalStateException
                && Exceptions.unwrap(error).getMessage().equals("remote failed")
        )
        .verify();
}
~~~

Testing empty Mono when a future returns null:

~~~java
@Test
void fromFutureNullHoanTatRong() {
    CompletableFuture<String> future =
        CompletableFuture.completedFuture(null);

    StepVerifier.create(Mono.fromFuture(future))
        .verifyComplete();
}
~~~

For cancellation, create a test future that records `cancel` calls or use a fake client that observes canceled requests. Avoid long waits or `Thread.sleep` to test race conditions; drive future completion from the test and assert behavior through signals.

## 13. Testing conversion from Mono to CompletableFuture

`toFuture()` subscribes to the Mono, so you can assert the completed future without blocking threads:

~~~java
@Test
void toFutureChuyenGiaTriMonoSangCompletableFuture() {
    CompletableFuture<String> future = Mono.just("done").toFuture();

    assertTrue(future.isDone());
    assertEquals("done", future.getNow(null));
}
~~~

For an empty Mono, the future completes normally with null. To express emptiness explicitly:

~~~java
CompletableFuture<Optional<String>> future =
    Mono.<String>empty()
        .map(Optional::of)
        .defaultIfEmpty(Optional.empty())
        .toFuture();
~~~

At the imperative boundary, callers can continue processing with non-blocking continuations:

~~~java
CompletableFuture<String> response =
    service.loadResult()
        .toFuture()
        .thenApply(this::formatResponse);
~~~

There is no need to call `get()` to chain the two steps. `thenApply` attaches a continuation that executes when the future completes.

## 14. Rules for choosing a conversion approach

| Scenario | Approach |
|---|---|
| Legacy API returns a CompletableFuture | `Mono.fromFuture(future)` |
| Need to create the future only on subscription | `Mono.fromFuture(() -> createFuture())` |
| Multiple independent futures to combine in Reactor | Convert each to Mono and use `Mono.zip` |
| Second future depends on the first future's result | `flatMap` with `Mono.fromFuture` |
| Imperative API requires CompletableFuture | `mono.toFuture()` |
| Mono may be empty and future caller needs to detect empty | Map to `Optional` before `toFuture()` |
| Need to shift downstream processing thread | `publishOn` after the conversion point |
| Future wraps a blocking API | Prefer `fromCallable(...).subscribeOn(boundedElastic())` |
| Need to halt work when downstream cancels | Check cancellation support of the future and client |

Converting between CompletableFuture and Reactor lets you integrate legacy asynchronous libraries into reactive pipelines without occupying threads waiting for results. Use `Mono.fromFuture` to bring a future result into a pipeline; use a supplier when future creation must wait for subscription; use `Mono.toFuture` at imperative API boundaries. Understanding empty/null behavior, errors, cancellation, and executors lets an application bridge both asynchronous models while preserving composability, testability, and lifecycle control.
