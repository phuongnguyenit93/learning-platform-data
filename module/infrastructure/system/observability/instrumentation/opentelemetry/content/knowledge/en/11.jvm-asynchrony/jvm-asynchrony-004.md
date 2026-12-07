# Callbacks and Span Completion Ownership When Work Finishes

In Java, an asynchronous operation typically returns control to the calling thread before the work actually finishes. For example, a controller sends a request to a payment service, registers a callback, and moves on to process other requests. If the span is ended right when the callback-registration method returns, the trace records the operation as finished even though the payment result has not arrived yet.

With OpenTelemetry, a span must cover the exact time interval of the work it represents. When work completes via callback, the final result-reporting callback branch is usually the place with sufficient information to end the span. This requires applications to manage clearly **who owns the span**, **which context must be restored inside the callback**, and **which success, error, timeout, or cancellation branches are responsible for ending the span**.

This lesson focuses on span lifecycles in callbacks and asynchronous APIs on the JVM, especially Java callbacks, `CompletableFuture`, and executor-driven tasks in Spring Boot applications.

## 1. Why does span ending time matter?

A span has a start timestamp and an end timestamp. Its duration is calculated from these two points. If a span ends too early, the trace shows a shorter duration than reality, and child operations may appear outside the parent span's time range. If it ends too late, the trace keeps the span open longer than the actual work, skewing latency analysis and consuming resources.

Consider a call to a shipping service:

~~~text
Controller
   |
   v
Create span: shipment.request
   |
   v
Send asynchronous request
   |
   +---- Send method returns immediately
   |
   v
Controller continues processing
   |
   |             ... network wait ...
   |
   v
Callback receives result
   |
   +---- Success: process result
   |
   +---- Failure: record error
   |
   v
End span shipment.request
~~~

The `shipment.request` span represents the entire operation of sending the request and receiving the response. Therefore, it must remain open while waiting for the callback and end only when a final result or an alternative terminal condition—such as timeout or cancellation—occurs.

### 1.1. Registering a callback does not mean work is complete

An asynchronous API may return right after queueing the task or writing the request to the network. Returning from the method only means registration succeeded, not that the business operation finished.

Common anti-pattern:

~~~java
Span span = tracer.spanBuilder("shipment.request").startSpan();

try {
    shipmentClient.sendAsync(request, callback);
} finally {
    span.end();
}
~~~

In this example, the span ends right after `sendAsync` returns. The callback might fire milliseconds or seconds later. The trace consequently fails to cover the wait and result-processing time.

The proper pattern retains ownership of the span until a clear terminal branch runs:

~~~java
Span span = tracer.spanBuilder("shipment.request").startSpan();

try {
    shipmentClient.sendAsync(request, result -> {
        try {
            processResult(result);
        } finally {
            span.end();
        }
    });
} catch (RuntimeException registrationError) {
    span.recordException(registrationError);
    span.setStatus(StatusCode.ERROR, "Could not schedule shipment request");
    span.end();
    throw registrationError;
}
~~~

This is an outline to clarify end timing. In a real application, the callback also needs to restore `Context`, handle error outcomes, and ensure the span ends only once if the API can emit multiple signals.

### 1.2. Define the work boundary the span represents

Before writing callbacks, identify which portion of work the span should cover:

- Cover only request submission time: end when the send API completes.
- Cover the entire asynchronous operation: end when the callback reports the final outcome.
- Cover a chain consisting of multiple callbacks: end after the last callback in the chain.
- Cover a long-lived data stream: end when the stream completes, errors, or is cancelled per the API contract.

There is no single span-ending location applicable to all callbacks. The rule is to choose the right business boundary and then ensure every path reaching that boundary manages the span lifecycle.

## 2. Who owns an asynchronous span?

A span should have a clear owner responsible for creating it, recording outcomes, and ending it. That owner is typically the component initiating the asynchronous operation, because it knows where the operation starts and which callback signals completion.

Clear ownership avoids two opposite mistakes:

- **Ending too early:** the calling thread ends the span right after registering the callback.
- **Never ending:** the callback processes the result, yet nothing calls `span.end()`.

You must also prevent multiple branches from ending the span without coordination. An operation might receive timeout, cancellation, and error-callback signals near-simultaneously; only one branch should win the right to end it.

### 2.1. Division of responsibilities

| Component | Responsibility |
|---|---|
| Initiating method | Create span, establish parent, and capture `Context` |
| Asynchronous API | Perform work and deliver outcomes per callback contract |
| Callback | Restore `Context`, process result, and record errors |
| Terminal branch | Mark final status and call `span.end()` |
| Timeout/cancel coordinator | Ensure the operation has an exit path if the callback never arrives |

If a client library already creates a span for the network call, the application should not manually create a duplicate span for the exact same call. You can create a business span wrapping the overall flow, while client instrumentation creates a child span for the network request.

### 2.2. Parent span must outlive child spans

Suppose a business operation creates a parent span and launches two asynchronous calls:

~~~text
order.submit
   |
   +-- inventory.reserve
   |
   +-- payment.authorize
~~~

The `order.submit` span needs to span both branches if it represents the full order submission workflow. If the parent span ends right after launching the child branches, the trace may show child spans starting or ending outside the parent span's time bounds.

When multiple branches run in parallel, end the parent span only after all in-scope branches reach a terminal state, or after a cancellation policy finishes stopping and reclaiming any remaining branches.

## 3. Preserving Context during callback registration and execution

Callbacks typically run on library-managed threads, such as an event loop, I/O thread, or executor. That thread may differ from the thread that initiated the operation. `Context` attached to the original thread does not automatically follow onto the callback thread in all cases.

For a callback to create child spans, correlate logs, or read `Span.current()` accurately, capture `Context` when initiating the operation and restore `Context` inside the callback.

### 3.1. Capture Context while the span is current

After creating the span, call `makeCurrent()` to place it into the current `Context`. Grab `Context` inside that scope and close `Scope` before the method returns:

~~~java
Span span = tracer.spanBuilder("shipment.request").startSpan();

Context callbackContext;
try (Scope scope = span.makeCurrent()) {
    callbackContext = Context.current();
}

// Context is captured; Scope on the calling thread is closed.
// callbackContext can be passed into the callback.
~~~

`Context` is immutable, so references to it can be held and used across threads. `Scope`, on the other hand, binds `Context` to the current execution; do not keep `Scope` open while waiting for a callback and do not pass `Scope` across threads.

### 3.2. Restore Context inside the callback

When the callback fires, open a new `Scope` from the captured `Context`:

~~~java
shipmentClient.sendAsync(request, result -> {
    try (Scope scope = callbackContext.makeCurrent()) {
        Span current = Span.current();
        processResult(result);
    } finally {
        span.end();
    }
});
~~~

Inside the callback, `Span.current()` returns the span stored in `callbackContext`. When `Scope` closes, the callback thread's prior `Context` is restored. This prevents the request's `Context` from leaking into subsequent work on shared threads.

The snippet above illustrates a success callback. A production callback also needs to handle errors, timeouts, and cancellation before ending the span.

### 3.3. Do not hold Scope open while waiting

Avoid writing:

~~~java
try (Scope scope = span.makeCurrent()) {
    shipmentClient.sendAsync(request, callback);
    waitForResult();
}
~~~

This keeps `Context` on the calling thread during the wait. If the thread is reused for other work or the wait violates the concurrency model, `Context` can linger too long and cause correlation bugs.

With asynchronous callbacks, open a brief `Scope` around registration only if the registration call itself requires the current span; then close `Scope`. The callback opens its own `Scope` during execution. `Context` is handed off between the two moments, while `Scope` always belongs to a specific synchronous execution block.

## 4. Callback pattern with success and failure

A callback typically has two outcomes: returning data or returning an error. Both are valid terminal paths of the operation.

The example below assumes the client API invokes the callback exactly once for each accepted request:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public void requestShipment(ShipmentRequest request) {
    Span span = tracer.spanBuilder("shipment.request").startSpan();

    Context callbackContext;
    try (Scope scope = span.makeCurrent()) {
        callbackContext = Context.current();
    }

    try {
        shipmentClient.sendAsync(request, (response, error) -> {
            try (Scope scope = callbackContext.makeCurrent()) {
                if (error != null) {
                    span.recordException(error);
                    span.setStatus(
                        StatusCode.ERROR,
                        "Shipment request failed"
                    );
                    handleFailure(error);
                    return;
                }

                span.setAttribute("shipment.status", response.status());
                handleResponse(response);
            } catch (RuntimeException callbackError) {
                span.recordException(callbackError);
                span.setStatus(
                    StatusCode.ERROR,
                    "Shipment callback processing failed"
                );
                throw callbackError;
            } finally {
                span.end();
            }
        });
    } catch (RuntimeException registrationError) {
        span.recordException(registrationError);
        span.setStatus(
            StatusCode.ERROR,
            "Could not register shipment callback"
        );
        span.end();
        throw registrationError;
    }
}
~~~

Key elements illustrated by this pattern:

1. The span is created before registering the work.
2. `Context` containing the span is captured so the callback can restore it.
3. The callback handles both success results and errors.
4. Exceptions thrown during callback processing are recorded.
5. The span ends in the callback's `finally` block.
6. If registration fails synchronously, the `catch` branch ends the span.

This example assumes the API calls the callback once once the request is accepted. If a library can fire callbacks multiple times, or provides separate callbacks for progress and completion, distinguish progress notifications from completion callbacks. Only a terminal callback should end the span.

### 4.1. Guarding when multiple terminal signals exist

Some APIs allow timeout, cancellation, and result callbacks to occur almost concurrently. Use an `AtomicBoolean` so only one branch executes terminal finalization:

~~~java
AtomicBoolean finished = new AtomicBoolean(false);

Runnable endOnce = () -> {
    if (finished.compareAndSet(false, true)) {
        span.end();
    }
};
~~~

In a real implementation, recording the final status and calling `endOnce` should happen inside the same terminal procedure. Do not let one branch write status after another branch has already ended the span.

You can encapsulate terminal handling into a single method shared by all branches. That method accepts the outcome type, records relevant attributes or exceptions, and calls `end` once. If a callback can race with a timeout, synchronize status recording and winner selection consistently.

### 4.2. Progress callbacks must not end the span

A file upload API might deliver multiple progress callbacks before a completion callback. Progress callbacks can update attributes or record events:

~~~java
span.addEvent("upload.progress");
span.setAttribute("upload.bytes_sent", bytesSent);
~~~

The span remains open throughout the upload. Only the callback signaling completion, error, or cancellation enters the terminal branch. Ending the span on the first progress callback leaves the remainder of the operation unmeasured.

## 5. Using CompletableFuture and CompletionStage

`CompletableFuture` represents a result that can complete in the future. Methods like `thenApply`, `thenCompose`, `handle`, and `whenComplete` register callbacks for different stages.

With OpenTelemetry, preserve `Context` for callbacks and end the span at the final stage of the chain that the span represents.

### 5.1. thenApply and thenApplyAsync

`thenApply` may run its callback on the thread completing the previous stage or right on the registering thread if that stage is already complete. `thenApplyAsync` dispatches the callback via the specified executor or the default executor.

Do not rely on which thread executes a callback to infer `Context`. Restore `Context` explicitly inside callbacks:

~~~java
CompletableFuture<Reservation> reservationFuture =
    CompletableFuture.supplyAsync(
        () -> runWithContext(callbackContext, inventoryClient::reserve),
        executor
    );

CompletableFuture<Order> orderFuture =
    reservationFuture.thenApplyAsync(
        reservation -> runWithContext(
            callbackContext,
            () -> orderRepository.create(reservation)
        ),
        executor
    );
~~~

`runWithContext` can be written as:

~~~java
private <T> T runWithContext(Context context, Supplier<T> action) {
    try (Scope scope = context.makeCurrent()) {
        return action.get();
    }
}
~~~

Each callback opens a `Scope` strictly around its execution. The `Scope` closes once the callback returns or throws an exception.

### 5.2. Ending the span at the final stage

Example of an asynchronous order submission method:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.function.Supplier;

public CompletableFuture<Order> submitOrder() {
    Span span = tracer.spanBuilder("order.submit").startSpan();

    Context callbackContext;
    try (Scope scope = span.makeCurrent()) {
        callbackContext = Context.current();
    }

    try {
        CompletableFuture<Reservation> reservationFuture =
            CompletableFuture.supplyAsync(
                () -> runWithContext(
                    callbackContext,
                    inventoryClient::reserve
                ),
                executor
            );

        CompletableFuture<Order> orderFuture =
            reservationFuture.thenApplyAsync(
                reservation -> runWithContext(
                    callbackContext,
                    () -> orderRepository.create(reservation)
                ),
                executor
            );

        return orderFuture.whenComplete((order, error) -> {
            try (Scope scope = callbackContext.makeCurrent()) {
                if (error != null) {
                    Throwable cause = unwrapCompletionError(error);
                    span.recordException(cause);
                    span.setStatus(
                        StatusCode.ERROR,
                        "Order processing failed"
                    );
                }
            } finally {
                span.end();
            }
        });
    } catch (RuntimeException schedulingError) {
        span.recordException(schedulingError);
        span.setStatus(
            StatusCode.ERROR,
            "Could not schedule order processing"
        );
        span.end();
        throw schedulingError;
    }
}

private <T> T runWithContext(Context context, Supplier<T> action) {
    try (Scope scope = context.makeCurrent()) {
        return action.get();
    }
}

private Throwable unwrapCompletionError(Throwable error) {
    Throwable current = error;
    while (current instanceof CompletionException && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
~~~

In this example, the `order.submit` span stays open until `orderFuture` completes. `whenComplete` is the terminal callback of the chain created by this method. It records any error and always ends the span in `finally`.

If a method returns another stage to a caller, define clearly how far the span extends. In this example, the span ends after the inventory and persistence chain owned by `submitOrder`. Further callbacks attached by the caller to the returned `CompletableFuture` fall outside this span's scope unless the business contract defines them as part of `order.submit`.

### 5.3. Distinguishing thenApply, thenCompose, and whenComplete

| Method | Role | Impact on span |
|---|---|---|
| `thenApply` | Synchronously transforms result into a new value | Callback remains part of the chain if attached before the terminal stage |
| `thenCompose` | Chains another asynchronous stage onto the pipeline | Parent span must wait for the chained stage to complete |
| `handle` | Handles both result and error, optionally producing a new result | Suitable when error recovery or error mapping is required |
| `whenComplete` | Observes result and error without intending to alter the result | Commonly used to record final status and end the span |

Do not end the span inside a mid-chain `thenApply` if work continues through `thenCompose` or later callbacks. Pick the final terminal stage of the work the span represents.

### 5.4. Do not end a span upon merely creating a Future

A common mistake:

~~~java
Span span = tracer.spanBuilder("customer.load").startSpan();

CompletableFuture<Customer> future =
    CompletableFuture.supplyAsync(customerRepository::load, executor);

span.end();
return future;
~~~

The future was just created and returned; the work may not even have started or finished yet. Consequently, the span does not measure actual execution duration.

End the span in the future's terminal callback while restoring `Context` for that callback.

## 6. Fan-out: multiple parallel callbacks

A business operation may launch multiple parallel tasks, such as checking inventory and authorizing payment. The parent span representing the overall operation must live until all in-scope branches finish.

Example using `CompletableFuture.allOf`:

~~~java
CompletableFuture<Inventory> inventoryFuture =
    CompletableFuture.supplyAsync(
        () -> runWithContext(context, inventoryClient::check),
        executor
    );

CompletableFuture<Payment> paymentFuture =
    CompletableFuture.supplyAsync(
        () -> runWithContext(context, paymentClient::authorize),
        executor
    );

CompletableFuture<Order> orderFuture =
    CompletableFuture.allOf(inventoryFuture, paymentFuture)
        .thenApplyAsync(
            ignored -> runWithContext(
                context,
                () -> createOrder(
                    inventoryFuture.join(),
                    paymentFuture.join()
                )
            ),
            executor
        );
~~~

The parent span ends inside `orderFuture`'s `whenComplete`, after both branches have finished and the combination step has run. `allOf` completes when all input futures complete; if an error occurs, the combining stage completes exceptionally.

If business logic requires fail-fast behavior, you can cancel the remaining branch when one branch fails. However, ensure cancellation is processed and remaining tasks reach a final state before ending the parent span. Calling `cancel` does not guarantee all background tasks stop immediately; behavior depends on the API and executor.

### 6.1. Each branch can have its own child span

When branches are independent operations with diagnostic value, create a child span for each branch:

~~~text
order.submit
   |
   +-- inventory.check
   |
   +-- payment.authorize
   |
   +-- order.persist
~~~

Each child span ends when its corresponding branch completes. The parent span ends after the entire workflow completes. If client instrumentation already creates spans for the inventory or payment calls, do not create manual spans duplicating those client spans; add supplemental business spans only when needed.

## 7. Timeouts, cancellation, and asynchronous errors

Not every asynchronous operation finishes with a success callback. Spans need exit paths for timeouts, cancellation, synchronous registration failures, and errors occurring inside callbacks.

### 7.1. Timeout

If the API supports timeouts, timeouts must yield a clear terminal result. With `CompletableFuture`, `orTimeout` can complete the future with `TimeoutException` if the deadline is exceeded:

`CompletableFuture.orTimeout()` has been available since Java 9. Applications still running on Java 8 need HTTP client timeouts or a `ScheduledExecutorService` to complete/cancel the task upon deadline.

~~~java
CompletableFuture<Response> responseFuture =
    client.callAsync(request, executor)
        .orTimeout(3, TimeUnit.SECONDS);

return responseFuture.whenComplete((response, error) -> {
    try (Scope scope = context.makeCurrent()) {
        if (error != null) {
            Throwable cause = unwrapCompletionError(error);
            span.recordException(cause);
            span.setStatus(StatusCode.ERROR, "Remote call did not complete");
        }
    } finally {
        span.end();
    }
});
~~~

The timeout in this example completes the future exceptionally and triggers `whenComplete`. However, a future timeout does not necessarily halt the underlying network activity or background work. If actual resources must be stopped, invoke the client's `cancel`/`abort` API and handle its corresponding termination callback.

Choose timeouts according to SLAs, expected processing times, and retry policies. Never leave a span open indefinitely just because a library might never invoke a callback.

### 7.2. Cancellation

Cancellation can come from the caller, server shutdown, or a fail-fast policy. Distinguish expected cancellations from unexpected failures.

- If a user legitimately cancels an operation, you can record an attribute like `async.cancelled` and keep status aligned with business conventions.
- If cancellation happens due to a timeout or system error, record the reason and mark the span as an error.
- If cancellation only cancels the `Future` while background work continues, end the span per the application-defined boundary after handling the remaining work's state.

Do not automatically treat every `CancellationException` as a system error. Base it on the operation's semantics and the service's observability policy.

### 7.3. Exceptions inside callbacks

Exceptions can occur while processing results, transforming data, or calling a downstream dependency. Record the exception on the span and set the appropriate status before ending it.

If a callback runs inside a library that forbids exceptions from escaping, catch the exception, record the error, and route it to the application's error-handling mechanism. Do not swallow exceptions without recording status; otherwise traces can show an operation as successful even though its callback failed.

### 7.4. Errors during callback registration

Some asynchronous APIs may throw synchronous exceptions directly on `sendAsync`—for example, when an executor rejects a task or arguments are invalid. When an error occurs before a callback is registered, the callback never gets a chance to end the span.

Therefore, wrap the registration call in a `catch` block that records the error and ends the span. If an API can both throw an exception and invoke a callback under a race condition, use a single-completion guard so two branches do not both run terminal cleanup.

## 8. Streaming and multi-invocation callbacks

Some APIs emit multiple events: data chunks, progress updates, heartbeats, or stream items. Not every callback signals completion.

File download example:

~~~text
download.start
   |
   +-- chunk 1 callback
   |
   +-- chunk 2 callback
   |
   +-- progress callback
   |
   +-- chunk N callback
   |
   +-- completion callback
          |
          v
       span.end()
~~~

You can record events or update attributes for significant milestones, but avoid creating an event for every byte or every item if it bloats the trace. A stream span typically ends on stream completion, error, or cancellation.

For streams lasting minutes or hours, consider splitting spans by meaningful phases while using metrics to measure throughput and item counts. An overly long span is hard to query and expensive to retain, whereas ending the span before the stream actually finishes produces wrong durations.

## 9. Callbacks in Spring Boot

### 9.1. Spring MVC with async requests

Spring MVC can process requests asynchronously using `Callable`, `DeferredResult`, or `CompletionStage` depending on configuration. Server instrumentation can manage the HTTP span across supported async request lifecycles. Check your instrumentation and container versions to know precisely when the server span ends.

If the application creates manual business spans, end them in the business work's terminal callback or stage. Do not assume the HTTP span has ended just because a controller returns a `DeferredResult` or `Future`.

### 9.2. @Async and executors

`@Async` methods run on another executor. `Context` must be propagated across that executor via a supported integration—such as agent instrumentation, `Context.taskWrapping`, or `TaskDecorator`.

Business spans should end inside the terminal branch of the returned `Future` or callback. Do not end a span immediately after calling an `@Async` method if its work is still running.

### 9.3. WebClient and WebFlux

`WebClient` typically returns reactive types like `Mono` or `Flux`. In a reactive pipeline, callbacks may run on different schedulers. Use Reactor-compatible instrumentation and verify `Context` propagation for your version. Do not hold a `Scope` open across subscription waits or across multiple callbacks.

For `Mono`, the span covering the operation usually ends when the publisher completes, errors, or cancels per instrumentation policy. For `Flux`, clarify whether a span represents the entire stream or individual units of work. Avoid manually creating spans that duplicate spans already provided by `WebClient` or server instrumentation.

## 10. Testing asynchronous span lifecycles

Tests should verify that the span does not end before the terminal callback and always ends across all final branches.

Basic test scenario:

1. Initialize a tracer provider with `InMemorySpanExporter` or an equivalent test exporter.
2. Create the span and register the callback, leaving the callback incomplete.
3. Assert that the exporter has not yet received a finished span.
4. Trigger the success callback.
5. Assert that the span appears and its duration covers the waiting interval.
6. Repeat for error callback, timeout, and cancellation.
7. Assert that each operation produces one terminal span whose status reflects the outcome.

Scenarios to test:

| Scenario | Expected verification |
|---|---|
| Success callback | Span ends after result processing |
| Error callback | Exception recorded and span has appropriate status |
| Registration throws exception | Span is still ended |
| Timeout before callback | Timeout branch ends span and records reason |
| Cancellation | Span ends according to cancellation policy |
| Callback arrives after timeout | Does not end or write status a second time |
| Multiple progress callbacks | Span stays open until terminal callback |
| Multiple parallel branches | Parent span ends only when in-scope branches finish |
| Callback runs on another thread | `Span.current()` and log correlation use the right `Context` |

Use a latch or test-controlled future to control callback timing in tests. Do not rely on fixed sleeps, as results can flake depending on machine load and scheduler timing.

## 11. Common mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Span shorter than actual request time | Span ended right after registering callback | End in terminal callback |
| Span never ends | Missing error, timeout, or cancellation branch | Add all terminal paths and deadlines |
| Callback lacks current span | `Context` not propagated to callback thread | Capture `Context` and open `Scope` in callback |
| Logs in callback lack Trace ID | Logging bridge misses `Context` or callback runs out of scope | Restore `Context` before logging |
| Span ended twice | Both callback and timeout handle termination | Use a single-completion coordinator |
| Parent span ends before child spans | Parent ended while async branches still running | Wait for all in-scope branches |
| Progress callback ends span early | Progress event confused with completion | End only on terminal callback |
| Callback error absent from trace | Exception swallowed or unrecorded | Call `recordException` and set status before `end` |
| Timeout yet task keeps running | Future timeout does not halt background work | Invoke `cancel`/`abort` API and handle remaining state |

## 12. Pre-production checklist for callbacks

- [ ] Identify precisely what work the span represents and its terminal moment.
- [ ] Create the span before launching asynchronous work.
- [ ] Capture `Context` while the span is made current.
- [ ] Restore `Context` inside every callback needing child spans or log correlation.
- [ ] Close `Scope` inside the callback itself; do not hold `Scope` across waiting periods.
- [ ] Do not end the span immediately after registering a callback or creating a `Future`.
- [ ] Provide terminal branches for success, error, timeout, cancellation, and registration failure.
- [ ] Guarantee only one branch executes terminal logic and calls `span.end()`.
- [ ] For parallel branches, wait for in-scope branches to finish before ending the parent span.
- [ ] Distinguish progress callbacks from completion callbacks.
- [ ] Do not create manual spans that duplicate auto-instrumented spans.
- [ ] Test callbacks running on different threads, failing callbacks, and late callbacks arriving after timeout.

## Conclusion

With asynchronous work, callback registration time is not completion time. A span must remain open until a terminal callback, final `Future`, or complete/error/cancel signal confirms the operation finished. `Context` must be captured at initiation and restored inside callbacks so child spans and log correlation maintain accurate links. Only when every success, failure, timeout, and cancellation branch has a clear terminal path will traces accurately reflect the duration and outcome of JVM operations.
