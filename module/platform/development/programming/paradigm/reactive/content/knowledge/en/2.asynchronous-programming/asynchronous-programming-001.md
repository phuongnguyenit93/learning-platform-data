# Synchronous and Asynchronous Behavior in a Task Lifecycle

When an application handles a request, queries a database, or sends a notification, each of those activities can be viewed as a **task**. A task has a starting point, an execution duration, and a final outcome. The difference between synchronous and asynchronous processing lies in how the program's control flow proceeds while the task has not yet completed.

In Java, understanding this difference helps choose the right approach among direct method calls, `CompletableFuture`, `Mono`, or `Flux`. It is also the foundation for understanding event streams, the Publisher–Subscriber contract, and backpressure in Reactive Streams.

## 1. Looking at the Task Lifecycle

A task typically goes through the following stages:

1. **Initialization:** creating input data and defining the work to be performed.
2. **Start:** invoking the work directly or submitting it to an executor or a publisher.
3. **Execution:** reading data, performing computation, calling another service, or waiting on external resources.
4. **Completion:** the task returns a value, completes with no value, produces an error, or is cancelled.
5. **Continuation:** the program uses the result, forwards the error to a handler, or stops the workflow.

In the synchronous approach, the calling thread usually must wait for the task to finish before moving to the next step. In the asynchronous approach, the calling thread can continue doing other work while the task is running; the result is delivered to the program later through a completion mechanism, such as a callback, a future, or a reactive signal.

| Aspect | Synchronous | Asynchronous |
| --- | --- | --- |
| Control flow | Proceeds after the call finishes | Can proceed before the task finishes |
| Receiving the result | Direct return value or exception | Callback, future, or signal from a publisher |
| Ordering | Usually expressed directly via call order | Order must be described using sequential or coordination steps |
| Waiting | The call may hold the calling thread while waiting | The calling thread can be freed to do other work |
| Error handling | Usually stays within the current call stack | Must be propagated through an asynchronous completion mechanism |

## 2. Synchronous Tasks: Complete First, Then Continue

Consider an order-processing workflow consisting of loading an order, charging payment, and sending a receipt:

```java
Order order = orderService.loadOrder(orderId);
Payment payment = paymentService.charge(order);
Receipt receipt = receiptService.create(order, payment);
notificationService.send(receipt);
```

Each call returns before the next statement executes. If `loadOrder` takes two seconds, the calling thread cannot reach `charge` until order loading finishes. If a call throws an exception, the exception propagates back up the call stack and can be caught with `try/catch` on the caller side.

This approach is easy to read, easy to debug, and well suited when work is short, the result is needed immediately, or waiting does not cause significant waste. It becomes a problem when a thread must wait for long I/O, such as waiting for an HTTP response or a database query. While waiting, that thread cannot be used to handle another request.

Synchronous does not mean running on a single thread across the entire application. Multiple requests can still be processed concurrently on different threads; what matters here is the relationship between a call and the task that the call initiates.

## 3. Asynchronous Tasks: Separating Launch Time from Completion Time

With `CompletableFuture`, a program can submit work to an `Executor` and describe subsequent steps. The example below assumes `chargeAsync` returns a `CompletableFuture<Payment>`:

```java
CompletableFuture<Void> workflow = CompletableFuture
    .supplyAsync(() -> orderService.loadOrder(orderId), ioExecutor)
    .thenApply(orderService::enrich)
    .thenCompose(paymentService::chargeAsync)
    .thenAccept(notificationService::sendReceipt)
    .whenComplete((ignored, error) -> {
        if (error != null) {
            log.error("Failed to complete order workflow", error);
        }
    });
```

`ioExecutor` determines where the task submitted via `supplyAsync` runs. The operators `thenApply`, `thenCompose`, and `thenAccept` chain processing stages together:

- `thenApply` transforms the result synchronously once the previous stage has produced a result.
- `thenCompose` chains another asynchronous operation and flattens the nested future.
- `thenAccept` consumes the result to perform an action without returning a value.
- `whenComplete` observes the final result or error without turning a failed outcome into a successful one.

The call that constructs `workflow` returns a `CompletableFuture` to track progress. That does not mean every stage automatically runs in parallel. Sequential stages that depend on a previous result still wait for that result; the executor and asynchronous operators determine where and when they are executed.

When an error occurs in one stage, subsequent success-path stages will not run along the normal path. The future transitions to an exceptionally completed state and the error is propagated through the chain. You can use `exceptionally` or `handle` to recover, but you must decide clearly which errors can be turned into a fallback value and which errors must continue propagating to the caller.

## 4. Asynchronous, Non-Blocking, Concurrent, and Parallel Are Distinct Concepts

These concepts often appear together, yet they cannot be used interchangeably:

- **Asynchronous** describes how a program decouples the moment work is started from the moment the result is received. The caller can continue before the task finishes.
- **Non-blocking** describes waiting behavior: when a result is not yet available, the thread can return control instead of sitting idle waiting. An asynchronous API can still block internally if part of it performs synchronous I/O.
- **Concurrency** means multiple tasks have overlapping progress over time. They may take turns on the same thread.
- **Parallelism** means multiple tasks actually run at the exact same instant, typically across multiple cores or multiple threads.

For example, an event loop can accept many asynchronous requests on a single thread. While one request is waiting on I/O, the event loop handles another request. The system exhibits concurrency even though it does not necessarily execute two pieces of code at the same instant. Conversely, submitting a task to a thread pool does not by itself make the inner API non-blocking; if the task calls a synchronous file-reading function, the worker thread is still blocked during the read.

Therefore, when evaluating an API, ask separately: does the call return before the work finishes, is a thread held while waiting, and how many tasks actually run at the same time?

## 5. Lifecycle in Reactive Streams

Reactive Programming represents one or more results over time as a stream of signals. In Project Reactor within the Java ecosystem:

- `Mono<T>` represents at most one element of type `T`, or completes empty, or terminates with an error.
- `Flux<T>` represents zero to many elements of type `T`, then completes or terminates with an error.
- `Publisher` emits signals; `Subscriber` registers to receive signals and controls demand through a `Subscription`.

In Reactor, describing a pipeline usually does not execute the data source immediately. The operator chain is assembled first; when a subscriber subscribes, processing begins according to how that publisher is defined. A source such as `Mono.just(value)` holds a value already computed before creating the publisher, whereas `Mono.fromCallable(...)` can defer invoking the function until subscription time.

The Reactive Streams contract follows this basic sequence:

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe(subscriber)
    P-->>S: onSubscribe(subscription)
    S->>P: request(2)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    S->>P: request(1)
    P-->>S: onNext(item 3)
    P-->>S: onComplete()
```

`onSubscribe` provides the `Subscription` object. The subscriber calls `request(n)` to signal how many items it is ready to receive. The publisher emits at most the requested number of items, may receive additional requests during processing, and then sends a terminal signal of `onComplete` or `onError`. The subscriber can also call `cancel()` to indicate that it no longer wants to receive data.

This demand-driven mechanism is **backpressure**. It regulates data emission rate according to downstream capacity, preventing a fast producer from pushing unbounded items into a slower consumer. Backpressure is part of the signaling contract; it does not automatically make all I/O operations non-blocking, nor does it replace setting memory limits, timeouts, or queue-full handling policies.

## 6. Example of an Asynchronous Task with Mono

Suppose an application uses a repository whose order-lookup method is blocking. That call can be wrapped in a `Mono` with an appropriate scheduler assigned:

```java
Mono<Receipt> workflow = Mono
    .fromCallable(() -> orderRepository.findByIdBlocking(orderId))
    .subscribeOn(Schedulers.boundedElastic())
    .switchIfEmpty(Mono.error(new OrderNotFoundException(orderId)))
    .flatMap(paymentService::charge)
    .map(Receipt::from)
    .doOnError(error ->
        log.error("Failed to create receipt for order {}", orderId, error)
    );
```

In this example, `fromCallable` defers the repository call until subscription. If the method returns `null`, Reactor turns that result into an empty `Mono`; `switchIfEmpty` converts that case into a business error. If the repository throws an exception, the error is converted into an `onError` signal. `flatMap` chains the payment operation that returns a `Mono`, while `map` transforms the payment result into a receipt.

`subscribeOn(Schedulers.boundedElastic())` offloads execution of the blocking source onto a scheduler suited for tasks with wait time. This helps avoid holding an event-loop thread while the repository waits on I/O. With a reactive repository that is already non-blocking, use the repository's publisher directly instead of wrapping it in `fromCallable` or mechanically shifting it onto `boundedElastic`.

When you need to trigger the pipeline manually in a standalone program, you can register a subscriber:

```java
workflow.subscribe(
    this::deliverReceipt,
    this::reportFailure
);
```

In a WebFlux application, a controller normally returns the `Mono` or `Flux` to the framework so the framework manages the subscription. Calling `subscribe()` manually inside a controller or service can detach the work from the request lifecycle, making error propagation, cancellation, and resource management harder to control.

## 7. Schedulers, Errors, and Cancellation Are Part of the Lifecycle

Asynchronous execution does not eliminate the need to choose where work runs. In Reactor, `subscribeOn` affects subscription and source execution; `publishOn` switches processing of downstream operators to the specified scheduler. You can use `Schedulers.parallel()` for short CPU-bound computations and `Schedulers.boundedElastic()` to isolate blocking calls. Avoid running blocking I/O directly on an event loop because one slow call can delay many other tasks sharing that thread.

Errors also follow the asynchronous lifecycle. A `try/catch` around the line creating a `Mono` will not catch errors that occur later when the publisher is subscribed to. Handle errors inside the pipeline using appropriate operators such as `doOnError` to observe, `onErrorResume` to switch to an alternative publisher, or `retryWhen` to retry under a clear policy. Only retry operations that can be safely repeated; a non-idempotent payment command or write operation can cause duplicate side effects.

Subscription cancellation is also a lifecycle event. When a subscriber calls `cancel`, item requests stop and the cancellation signal propagates upstream as supported by the publisher. However, cancellation does not guarantee that every external call stops immediately: a blocking library or remote system may not support mid-flight interruption. Therefore, timeouts, resource limits, and I/O client cancellation mechanisms still need proper configuration.

## 8. Choosing a Processing Approach Based on Task Characteristics

Synchronous processing is usually the clearest choice for short calculations, code paths needing immediate results, or small workflows that do not wait on external resources. Asynchronous processing is useful when tasks must wait on I/O, when many requests need to make progress concurrently, or when results arrive over time as an event stream.

Before converting a workflow to asynchronous execution, clearly determine who owns the result, where errors are forwarded, when the task times out, what happens when the receiver cancels, and how data rate is controlled. For a single value, `CompletableFuture` or `Mono` can express the result lifecycle. For multiple items emitted over time, `Flux` together with backpressure models both the data and the receiver's demand.

When reading a pipeline, trace three things: when the task starts, which steps carry the completion signals, and what happens if an error or cancellation occurs mid-way. Mastering these three points helps distinguish synchronous, asynchronous, and reactive processing accurately in a Java application.
