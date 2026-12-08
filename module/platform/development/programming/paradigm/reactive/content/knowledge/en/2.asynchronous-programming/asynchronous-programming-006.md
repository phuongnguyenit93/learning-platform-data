# Future and CompletableFuture: One Result vs. Multiple Elements

In Java, `Future<T>` and `CompletableFuture<T>` model a task that will yield **a single completion outcome** in the future. That outcome may be a value, `null`, or an error. They fit well when a program calls a service, queries data, or runs a computation and expects one result back once the work finishes.

An event stream carrying multiple elements has a different lifecycle: items may arrive one by one over time and need rate control according to the receiver's processing capacity. `Future` and `CompletableFuture` do not natively provide such a multi-element streaming model. In Reactive Programming, `Mono<T>` typically represents a single result, whereas `Flux<T>` represents a stream of zero to many elements. Distinguishing the two models helps pick the right tool in the Java ecosystem and avoids treating a single future as if it were a stream.

## 1. Future Represents a Not-Yet-Ready Result

`Future<T>` is an interface in the Java Concurrency API. It represents the result of a task executing elsewhere. The caller can check whether the task is done, wait for the result, wait up to a timeout, or request cancellation:

```java
Future<User> userFuture = executor.submit(
    () -> userRepository.findById(userId)
);

if (userFuture.isDone()) {
    // The task has finished; the outcome may be success, error, or cancellation.
}

User user = userFuture.get();
```

`submit` returns a `Future<User>` immediately. When `get()` is called, the current thread waits if the task has not completed yet. This is a key point: launching the task may be asynchronous, yet retrieving the result via `get()` is still a blocking operation.

Key methods of `Future`:

| Method | Meaning |
| --- | --- |
| `get()` | Waits and retrieves the result; throws `InterruptedException` or `ExecutionException` as applicable |
| `get(timeout, unit)` | Waits at most the specified duration; may throw `TimeoutException` |
| `isDone()` | Checks whether the task has completed, including success, error, or cancellation |
| `isCancelled()` | Checks whether the task was cancelled |
| `cancel(mayInterruptIfRunning)` | Requests cancellation; parameter specifies whether to interrupt a running thread |

When using `get()`, handle all three common outcomes. `InterruptedException` indicates the waiting thread was interrupted; usually you should restore the interrupt status before propagating or terminating. `ExecutionException` wraps the exception thrown inside the task, whose root cause is accessible via `getCause()`. `TimeoutException` indicates the wait timed out, though it does not by itself cancel the background task.

```java
try {
    User user = userFuture.get(2, TimeUnit.SECONDS);
    process(user);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Waiting thread was interrupted", e);
} catch (ExecutionException e) {
    throw new UserLookupException("Failed to load user", e.getCause());
} catch (TimeoutException e) {
    userFuture.cancel(true);
    throw new UserLookupTimeoutException(userId, e);
}
```

Calling `cancel(true)` only requests cancellation and interrupts the executing thread if the execution mechanism supports it. A task stuck in a library or I/O call that ignores interrupts may keep running. Therefore, a caller-side wait timeout and a client connection timeout to a remote service are two separate configurations.

## 2. CompletableFuture Adds Completion Control and Step Chaining

`CompletableFuture<T>` implements both `Future<T>` and `CompletionStage<T>`. In addition to retrieving results like `Future`, it allows registering steps to run once a result becomes available. As a result, callers can describe a processing chain without blocking a thread via `get()` after each step.

```java
CompletableFuture<User> userFuture = CompletableFuture.supplyAsync(
    () -> userRepository.findById(userId),
    ioExecutor
);

CompletableFuture<UserView> viewFuture = userFuture
    .thenApply(userMapper::toView);

viewFuture.thenAccept(view -> responseSender.send(view));
```

`supplyAsync` launches a value-producing function and completes the future with that value. `thenApply` registers a transformation receiving the prior result and produces a new stage. `thenAccept` consumes the result to perform an action without returning a value.

When a stage completes, the next callback may run on the thread that completed that stage or on the thread registering the callback if the future already finished before attachment. Variants with the `Async` suffix dispatch the callback asynchronously; if no executor is provided, they typically use `ForkJoinPool.commonPool()`. When work has distinct characteristics, pass an explicit executor to control resources and avoid putting blocking I/O onto the shared common pool.

```java
CompletableFuture<UserView> viewFuture = userFuture.thenApplyAsync(
    userMapper::toView,
    cpuExecutor
);
```

Here, `ioExecutor` and `cpuExecutor` can be configured separately: the first for I/O operations, the second for CPU-intensive data transformations. Separating executors limits blast radius when one group of tasks becomes slow or overloaded.

## 3. Chaining Dependent Tasks and Combining Independent Tasks

When the next step returns a `CompletableFuture`, two chaining styles must be distinguished:

- `thenApply` transforms a value into a new value. If the function returns `CompletableFuture<X>`, the result becomes `CompletableFuture<CompletableFuture<X>>`.
- `thenCompose` chains the future returned by the function into the current pipeline and flattens it into `CompletableFuture<X>`.

For example, load an order first and then load delivery details for that order:

```java
CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(() -> orderClient.find(orderId), ioExecutor);

CompletableFuture<Delivery> deliveryFuture = orderFuture.thenCompose(
    order -> deliveryClient.findForOrderAsync(order.getId())
);
```

`thenCompose` fits dependent relationships: you need `order` before knowing which delivery to fetch. If two services are independent, both can be started together and combined with `thenCombine`:

```java
CompletableFuture<Customer> customerFuture =
    CompletableFuture.supplyAsync(() -> customerClient.find(customerId), ioExecutor);

CompletableFuture<List<Order>> ordersFuture =
    CompletableFuture.supplyAsync(() -> orderClient.findByCustomer(customerId), ioExecutor);

CompletableFuture<CustomerSummary> summaryFuture = customerFuture.thenCombine(
    ordersFuture,
    CustomerSummary::new
);
```

The two calls are launched independently. `thenCombine` builds the result once both futures succeed. This coordinates multiple single-result tasks: each future still has one final result, and `summaryFuture` likewise produces a single `CustomerSummary`.

For a group of tasks, `allOf` creates a future that completes once all input futures complete:

```java
List<CompletableFuture<Order>> orderFutures = orderIds.stream()
    .map(id -> CompletableFuture.supplyAsync(
        () -> orderClient.find(id), ioExecutor
    ))
    .collect(Collectors.toList());

CompletableFuture<List<Order>> allOrders = CompletableFuture
    .allOf(orderFutures.toArray(new CompletableFuture<?>[0]))
    .thenApply(ignored -> orderFutures.stream()
        .map(CompletableFuture::join)
        .collect(Collectors.toList())
    );
```

`allOf` returns `CompletableFuture<Void>`, so the example uses `thenApply` to collect results from each future once all have finished. Here `join()` does not wait sequentially on running tasks; it is called only after `allOf` completes. If any input future completes exceptionally, the combined future also completes exceptionally and the success collector will not run.

`anyOf` completes when the first of the input futures finishes, whether that first outcome is a value or an error. It returns `CompletableFuture<Object>` because input futures can have different types. If a specific type is needed, validate or cast appropriately.

`allOf` and `anyOf` still coordinate only finite single outcomes. They do not turn input futures into a continuous element-emitting stream, nor do they introduce demand-based data flow.

## 4. Error Handling in CompletableFuture Chains

An error thrown inside a stage's function usually completes that stage exceptionally. Downstream success-path stages are skipped until an error-handling operator is encountered. Three common methods serve distinct purposes:

| Method | When to Use | Outcome |
| --- | --- | --- |
| `exceptionally` | Convert an error into a fallback value | Can recover onto the success path with a fallback |
| `handle` | Handle both a normal value and an error | Always produces a new stage from the handler function |
| `whenComplete` | Log, time, or observe the outcome | Preserves the previous stage's result/error unless the callback itself throws |

```java
CompletableFuture<UserView> viewFuture = loadUserAsync(userId)
    .thenApply(userMapper::toView)
    .exceptionally(error -> {
        log.warn("Failed to load user profile {}", userId, error);
        return UserView.unavailable(userId);
    });
```

The example above selects a fallback value so the chain continues as a success. If an error must propagate to the API or caller layer, do not silently replace it with a default object. Use `handle` when both cases must be distinguished in one function:

```java
CompletableFuture<Result> resultFuture = loadDataAsync()
    .handle((data, error) -> {
        if (error != null) {
            return Result.failure(unwrap(error));
        }
        return Result.success(data);
    });
```

`get()` typically wraps task errors in `ExecutionException`; `join()` typically throws `CompletionException`. When logging or translating domain errors, inspect the underlying cause rather than logging only the wrapper. Errors can also occur in subsequent callbacks, so place error handling at the appropriate segment of the chain.

## 5. Manual Completion, Timeouts, and Cancellation

A `CompletableFuture` can also be completed externally by another component. This is useful when bridging legacy callback APIs or when an adapter receives completion signals from an external library:

```java
CompletableFuture<Reply> replyFuture = new CompletableFuture<>();

legacyClient.send(request, new Callback() {
    @Override
    public void onSuccess(Reply reply) {
        replyFuture.complete(reply);
    }

    @Override
    public void onFailure(Throwable error) {
        replyFuture.completeExceptionally(error);
    }
});
```

`complete(value)` and `completeExceptionally(error)` win only if the future has not already completed; both return `true` if the current call completed the future and `false` if a result was already set. Avoid checking `isDone()` followed by `complete(...)` to synchronize threads, because another thread may complete the future between the two calls.

Since Java 9, `orTimeout` can complete a future exceptionally with `TimeoutException` when time expires; `completeOnTimeout` can complete it with a fallback value. These are future-completion policies and do not guarantee that underlying I/O operations have stopped. Configure timeouts on the HTTP client, database driver, or relevant library to bound actual execution time.

`CompletableFuture.cancel(...)` completes the future in a cancelled state, represented as an exceptional completion. The `mayInterruptIfRunning` parameter has no effect on `CompletableFuture` because the class does not directly control the computation producing the result. Cancelling a future therefore does not guarantee interrupting a background task already started. If work genuinely must stop, the underlying task and library must support cancellation or interruption.

## 6. One Result Is Not Like a Multi-Element Stream

The difference can be visualized via timing and signal counts:

```mermaid
flowchart TD
    A[Launch task] --> B[Future or CompletableFuture]
    B --> C{Completion}
    C -->|Success| D[Single value]
    C -->|Failure| E[Single error]
    C -->|Cancel| F[Cancellation]

    G[Subscribe to stream] --> H[Publisher: Flux or Flow.Publisher]
    H --> I["Subscription and request(n)"]
    I --> J[onNext: items 1..N]
    J --> K{Continue?}
    K -->|New demand| I
    K -->|End| L[onComplete or onError]
    K -->|Cancel| M[cancel]
```

`Future<T>` and `CompletableFuture<T>` have a single final completion. They have no repeated `onNext`, no `Subscription.request(n)`, and no backpressure protocol. A `CompletableFuture<List<T>>` may hold a list of many items, yet that list is still delivered as **one single result** when the entire task completes. The receiver cannot request one element at a time while the list is being produced.

By contrast, a `Publisher<T>` in Reactive Streams can emit multiple `onNext` signals over time, then terminate with `onComplete` or `onError`. The subscriber controls demand via `request(n)` and can stop early with `cancel()`. This mechanism coordinates rate between producer and consumer. In Reactor, `Mono<T>` models at most one item and `Flux<T>` models zero to many items.

| Need | Suitable Type | Reason |
| --- | --- | --- |
| Load a user profile and receive the result later | `Future<User>` or `CompletableFuture<User>` | Single final result |
| Chain multiple asynchronous steps to produce one report | `CompletableFuture<Report>` | Steps can depend or combine before yielding one result |
| Wait for whichever of several single tasks finishes first | `CompletableFuture.anyOf(...)` | Selects the first completed outcome |
| Receive many records emitted gradually over time | `Flux<Record>` or `Publisher<Record>` | Multiple elements with demand regulation |
| Process continuous events from a source | `Flux<Event>` or `Flow.Publisher<Event>` | Event stream with subscribe, emit, and cancel lifecycle |

## 7. Combining CompletableFuture with Reactor

In an application using Reactor, a single future can be converted to `Mono` using `Mono.fromFuture`. This helps integrate legacy API calls returning `CompletableFuture` into a reactive pipeline:

```java
Mono<UserView> userView = Mono
    .fromFuture(userClient.findAsync(userId))
    .map(userMapper::toView)
    .onErrorResume(error -> {
        log.warn("Failed to load user {}", userId, error);
        return Mono.just(UserView.unavailable(userId));
    });
```

`Mono.fromFuture` turns a single completion outcome into a publisher of at most one item. The pipeline can continue with Reactor operators and propagate errors via reactive signals. When integrating, note that the future may already be running before `Mono` is subscribed to, depending on how the future was created. If you need to defer creating the future until subscription, use the supplier overload when supported by your Reactor version.

If a source genuinely produces multiple events, use a multi-element publisher such as `Flux` or `Flow.Publisher` rather than one `CompletableFuture` spanning the source's lifetime. Converting a completed `List<T>` via `Flux.fromIterable(list)` merely replays an in-memory list; it does not turn the original list-fetching operation into a streaming source.

## 8. Choosing a Model According to the Data Source Contract

Before selecting an API, identify what the data source promises. If the source returns one result after a task completes, `Future` or `CompletableFuture` is the natural model. If you need to chain asynchronous steps, recover from errors, or combine multiple single results, `CompletableFuture` and `CompletionStage` offer clear combinators. If the source emits multiple elements over time and the receiver needs rate control, use `Publisher`, `Flux`, or `Flow.Publisher`.

Do not confuse the number of elements inside a result object with the number of emitted signals. `CompletableFuture<List<Event>>` has one completion carrying a list; `Flux<Event>` can emit each event individually, allowing downstream stages to process incrementally and issue new demand. This is the core distinction between coordinating single-result tasks and processing asynchronous event streams in Reactive Programming.
