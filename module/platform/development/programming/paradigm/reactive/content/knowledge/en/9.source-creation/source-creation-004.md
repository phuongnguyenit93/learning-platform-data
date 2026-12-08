# Converting Callable, Supplier, Future, and CompletionStage into Sources

In the `REACTIVE_PROGRAMMING` module, we learn how to create and compose asynchronous event streams under the Publisher–Subscriber contract and Reactive Streams backpressure. In Reactor, `Mono` and `Flux` are the Publisher types commonly used to represent results and data streams. In Java applications, initial data or tasks may already be provided as `Callable`, `Supplier`, `Future`, or `CompletionStage`. Converting them properly brings them into reactive pipelines while clearly defining execution timing, error propagation, and work cancellation.

These types do not share the same semantics. `Callable` and `Supplier` describe an invocable task; `Future` represents the result of work that may complete in the future but typically only allows waiting for the result; `CompletionStage` describes computational steps that can be chained when a result becomes ready. Therefore, choosing a conversion API must be based on whether the task has already started, whether it can be re-executed per subscription, and whether a thread must block to obtain the result.

## 1. Mapping Java Source Types to Reactor APIs

| Java type | Common Reactor API | When result is obtained | Key notes |
|---|---|---|---|
| `Callable<T>` | `Mono.fromCallable(callable)` | When subscription consumes the source | Allows throwing checked exceptions; errors become `onError` |
| `Supplier<T>` | `Mono.fromSupplier(supplier)` | When subscription consumes the source | Does not declare checked exceptions; `null` yields an empty Mono |
| `CompletableFuture<T>` | `Mono.fromFuture(future)` | Future may already be running before subscribe | Subscribers sharing the wrapper observe the same Future |
| `Supplier<CompletableFuture<T>>` | `Mono.fromFuture(futureSupplier)` | Supplier is invoked per subscription | Can create a new Future for each subscriber |
| `CompletionStage<T>` | `Mono.fromCompletionStage(stage)` | Stage may already have been created before subscribe | Supports the broader CompletionStage abstraction |
| `Supplier<CompletionStage<T>>` | `Mono.fromCompletionStage(stageSupplier)` | Supplier is invoked per subscription | Defers stage creation for each subscriber |
| Plain `Future<T>` | `Mono.fromCallable(future::get)` | When subscription calls `get()` | `get()` is blocking; must be shifted to an appropriate scheduler |

These APIs create a `Mono` because a `Future`, `CompletionStage`, `Callable`, or `Supplier` normally represents at most one result. If the result is a collection and you want to emit each element, you can further turn `Mono<List<T>>` into `Flux<T>` once the collection is received.

## 2. `Callable`: deferring a task that may throw checked exceptions

`Callable<T>` has a `call()` method that returns a value and is allowed to declare exceptions. `Mono.fromCallable` invokes the callable when there is a subscription. If the callable returns a non-`null` value, the Mono emits that value and completes. If the callable returns `null`, the Mono completes without emitting `onNext`. If the callable throws an exception, Reactor propagates the error downstream via `onError`.

```java
Mono<Account> account = Mono.fromCallable(
    () -> repository.loadAccount(accountId)
);
```

Because the repository call is inside the callable, it does not run when the `account` variable is assigned. It runs when the subscription starts consuming the source. If two subscribers subscribe to this same Mono, the callable is invoked separately for each subscription:

```java
AtomicInteger executions = new AtomicInteger();

Mono<Integer> sequence = Mono.fromCallable(
    executions::incrementAndGet
);

StepVerifier.create(sequence)
    .expectNext(1)
    .verifyComplete();

StepVerifier.create(sequence)
    .expectNext(2)
    .verifyComplete();
```

`Callable` fits synchronous operations such as JDBC queries, file reads, or calling a Java library that returns a result directly. However, deferring until subscribe time does not by itself turn a blocking operation into a non-blocking one. If the callable waits on I/O, choose a scheduler so signal-processing threads are not blocked.

## 3. `Supplier`: producing a value per subscription

`Supplier<T>` is a function that takes no arguments and returns a value. Unlike `Callable`, its `get()` method does not declare checked exceptions. Reactor provides `Mono.fromSupplier` to invoke the supplier upon subscription.

```java
Mono<String> requestId = Mono.fromSupplier(
    () -> UUID.randomUUID().toString()
);
```

Each subscription calls the supplier once, so each subscriber can receive a different request ID. If the supplier returns `null`, the Mono completes empty rather than emitting `null`, because Reactive Streams does not allow `null` as a data element.

`fromSupplier` fits when the work returns a value and does not need to declare checked exceptions. If the task can throw checked exceptions, use `fromCallable` to express that error possibility explicitly.

```java
Mono<Instant> timestamp = Mono.fromSupplier(Instant::now);
Mono<Config> config = Mono.fromCallable(configReader::read); // read may throw IOException
```

Do not confuse `Mono.just(supplier.get())` with `Mono.fromSupplier(supplier)`. In the first approach, `get()` runs immediately when Java evaluates the argument to `just`; in the second approach, the supplier runs only when there is a subscription.

## 4. `CompletableFuture`: converting an existing asynchronous task

`CompletableFuture<T>` implements both `Future<T>` and `CompletionStage<T>`. It can complete in the future and allows registering processing steps when the result is ready. If you already have a `CompletableFuture`, use `Mono.fromFuture` to convert the result into a `Mono`:

```java
CompletableFuture<User> future = userClient.fetchAsync(userId);
Mono<User> user = Mono.fromFuture(future);
```

In the example, `fetchAsync` is called before creating the Mono. If that call starts a network request, the request may already be running even without a subscriber. `Mono.fromFuture(future)` wraps the existing Future; it does not recreate the work for each subscriber. Multiple subscribers to the same Mono observe the outcome of that same Future. A subscriber arriving after the Future completes can receive the completed result immediately.

If you want to create a separate Future for each subscription, pass a supplier:

```java
Mono<User> user = Mono.fromFuture(
    () -> userClient.fetchAsync(userId)
);
```

The supplier is called when there is a subscription. Each subscription can receive a new `CompletableFuture`, so each subscriber launches its own asynchronous call. This is the right choice when you want to defer invoking the client and keep subscriptions independent.

### Subscription cancellation and Future

When converting a `CompletableFuture` with `Mono.fromFuture`, Reactor by default propagates cancellation from the subscription to the Future by cancelling the Future. If you need to keep the Future running even when the subscriber cancels, you can use the overload with `suppressCancel`:

```java
Mono<User> user = Mono.fromFuture(
    () -> userClient.fetchAsync(userId),
    true // do not propagate cancellation to the Future
);
```

Disable cancellation propagation only when there is a clear reason, for example when a request must continue because another component uses the same result. Cancelling a `CompletableFuture` also does not guarantee that every external operation such as an HTTP request or database query stops immediately; the ability to stop depends on how the client implements cancellation.

If multiple subscribers share a single pre-created Future, cancellation from one subscription can cancel the Future that other subscribers are waiting on. When lifecycle isolation is needed, consider a supplier to create separate Futures or an intentional sharing policy.

## 5. `CompletionStage`: converting a general asynchronous abstraction

`CompletionStage<T>` represents a computation step that can complete in the future. `CompletableFuture` is the common implementation, but library APIs may return only the `CompletionStage` type. Reactor supports converting this type directly with `Mono.fromCompletionStage`.

```java
CompletionStage<Profile> stage = profileClient.fetchProfile(userId);
Mono<Profile> profile = Mono.fromCompletionStage(stage);
```

Like the overload accepting an existing Future, this snippet wraps an already-created stage. If `fetchProfile` has already started the work, creating the Mono does not defer that request. Subscribers to the same Mono observe the same stage.

To create a stage per subscription, pass a supplier:

```java
Mono<Profile> profile = Mono.fromCompletionStage(
    () -> profileClient.fetchProfile(userId)
);
```

The supplier is invoked per subscription, deferring even the stage-creation step. You can build up stages with composition methods before converting to Reactor:

```java
CompletionStage<User> userStage = userClient.fetchAsync(userId);

CompletionStage<UserView> viewStage = userStage.thenApply(
    user -> UserView.from(user)
);

Mono<UserView> view = Mono.fromCompletionStage(viewStage);
```

Or move the transformation into the Reactor pipeline after conversion:

```java
Mono<UserView> view = Mono.fromCompletionStage(
        () -> userClient.fetchAsync(userId)
    )
    .map(UserView::from);
```

The second approach allows continuing to compose with Reactor operators such as `map`, `flatMap`, `timeout`, `onErrorMap`, and `retry`. With `CompletionStage` in general, do not assume that cancelling the subscription can stop the underlying task; that behavior depends on the implementation and whether the stage can be converted into a cancellable Future.

## 6. Converting a Plain `Future` Without Blocking the Event Loop

Basic `Future<T>` does not provide completion callbacks. The common way to retrieve the result is calling `get()`, which blocks the thread until the Future finishes. Reactor has no general non-blocking adapter for arbitrary `Future` instances through this interface alone.

You can wrap `get()` in `Mono.fromCallable`, then use `subscribeOn(Schedulers.boundedElastic())` so the waiting operation runs on a scheduler intended for blocking work:

```java
Future<Report> future = reportService.startReport();

Mono<Report> report = Mono.fromCallable(() -> {
        try {
            return future.get();
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Thread bị ngắt khi chờ báo cáo", error
            );
        }
    })
    .subscribeOn(Schedulers.boundedElastic());
```

`ExecutionException` thrown by `get()` is still converted by `fromCallable` into `onError`. If the business layer needs to inspect the root cause, you can map the error to extract `getCause()` in `onErrorMap`. When catching `InterruptedException`, the example restores the interrupt flag before wrapping the failure into an exception so the thread's interruption status is preserved.

The snippet above only moves the waiting operation onto `boundedElastic`; it does not turn `Future` into a truly asynchronous API. If you can change the source API, prefer `CompletableFuture` or `CompletionStage` to receive completion callbacks rather than occupying a worker thread just to wait.

### Cancellation with a plain `Future`

Cancelling the subscription of `Mono.fromCallable(future::get)` does not automatically call `future.cancel(...)`. You can explicitly wire cancellation to the Future:

```java
Mono<Report> report = Mono.fromCallable(() -> future.get())
    .subscribeOn(Schedulers.boundedElastic())
    .doOnCancel(() -> future.cancel(true));
```

`cancel(true)` requests interruption of the task if the implementation supports it. It does not guarantee immediate termination. If the Future is shared across multiple subscribers, one subscriber cancelling may affect all remaining subscribers; wire cancellation this way only when Future ownership and sharing policies are clear.

## 7. Handling Empty Results and Errors

`Mono` sources do not emit `null`. When a callable or supplier returns `null`, the Mono completes without emitting an element. Likewise, a stage or Future that completes normally with a `null` result cannot emit `null` to the subscriber. If `null` carries business meaning, convert it into an explicit representation such as `Optional<T>` or a dedicated result object.

```java
Mono<Optional<User>> user = Mono.fromCallable(
    () -> repository.findOptional(userId)
);
```

Here, the Mono can always emit an `Optional`, including `Optional.empty()`, because `Optional.empty()` is a non-`null` object. This distinguishes “not found” from “Publisher completed empty”.

Synchronous exceptions raised when the callable or supplier is invoked become `onError`. If a Future or CompletionStage completes exceptionally, the error is also propagated as `onError`. You can process it further with Reactor operators:

```java
Mono<User> user = Mono.fromFuture(
        () -> userClient.fetchAsync(userId)
    )
    .onErrorMap(
        error -> new UserFetchException(userId, error)
    )
    .onErrorResume(
        UserFetchException.class,
        error -> cache.findUser(userId)
    );
```

`onErrorMap` translates the error into a domain error type; `onErrorResume` subscribes to a fallback source if the error matches the type. Note that `retry` on a supplier-backed source can re-invoke the supplier and launch a new Future or stage. With a pre-created Future, retry only re-subscribes to that same Future; it does not restart the original work.

## 8. Expanding a Single Collection Result into a `Flux`

`Future` and `CompletionStage` normally return a single result. If that result is a list, you can use `flatMapMany` to turn `Mono<List<T>>` into `Flux<T>`:

```java
Mono<List<Order>> ordersStage = Mono.fromCompletionStage(
    () -> orderClient.fetchOrdersAsync(customerId)
);

Flux<Order> orders = ordersStage.flatMapMany(Flux::fromIterable);
```

`fromCompletionStage` receives a list as a single value of the Mono. `flatMapMany` then emits each element of the list as an `onNext` signal of the Flux. Downstream demand applies to the elements Flux emits from the iterable; however, the initial remote request already returned the entire list, so the list-loading step itself does not necessarily have per-order backpressure.

If the remote API supports true pagination or data streaming, convert each page or item into a demand-driven Publisher instead of loading the entire list into memory before turning it into a Flux.

## 9. Testing Execution Timing and Signals

You can test that `Callable` and `Supplier` are invoked only upon subscription:

```java
AtomicInteger calls = new AtomicInteger();
Mono<Integer> source = Mono.fromCallable(calls::incrementAndGet);

assertEquals(0, calls.get());

StepVerifier.create(source)
    .expectNext(1)
    .verifyComplete();

assertEquals(1, calls.get());
```

For `CompletableFuture`, create an incomplete Future and complete it during the test steps:

```java
CompletableFuture<String> future = new CompletableFuture<>();
Mono<String> source = Mono.fromFuture(future);

StepVerifier.create(source)
    .then(() -> future.complete("done"))
    .expectNext("done")
    .verifyComplete();
```

Testing a `CompletionStage` error:

```java
CompletableFuture<String> future = new CompletableFuture<>();
Mono<String> source = Mono.fromCompletionStage(future);

StepVerifier.create(source)
    .then(() -> future.completeExceptionally(
        new IllegalStateException("remote failure")
    ))
    .expectError(IllegalStateException.class)
    .verify();
```

These tests verify the result and terminal signals observed by the subscriber. For supplier-based overloads, add checks verifying that the supplier is invoked once per subscription. For shared Futures, verify that subscribers receive the same outcome and evaluate the cancellation policy so one subscriber does not cancel work that another subscriber still needs.

## 10. Choosing a Conversion API

Before bringing a Java task into a pipeline, identify which case the existing source falls into:

1. **Have a synchronous computation returning a value?** Use `Mono.fromCallable` if checked-exception support is needed; use `Mono.fromSupplier` for a simple supplier.
2. **Already have a running or completed `CompletableFuture`?** Use `Mono.fromFuture(future)` and remember that subscribers share that Future.
3. **Want to launch a Future per subscription?** Use the supplier overload of `Mono.fromFuture`.
4. **API returns a `CompletionStage`?** Use `Mono.fromCompletionStage`; use the supplier overload if stage creation should be deferred.
5. **Only have a `Future` with no callbacks?** Wrap `get()` using `fromCallable` on `boundedElastic`, and define interruption and cancellation policies.
6. **Result is a collection?** Keep it as `Mono<Collection<T>>` if the whole result is needed, or convert to `Flux<T>` with `flatMapMany` if you want to process elements individually.

When converted properly, the pipeline can manage results, errors, and consumption demand under the reactive contract. The key is keeping clear boundaries between task creation, task execution, and Publisher subscription: `Callable`/`Supplier` can defer execution, `Future`/`CompletionStage` may already be running before being wrapped, and `Future.get()` can block threads unless placed on an appropriate scheduler.
