# CompletableFuture and Asynchronous Completion Stages

In a Java/Spring Boot application, a single request is often processed across multiple asynchronous stages: reading data, calling other services, transforming results, persisting data, and completing the response. `CompletableFuture` allows modeling these stages as a pipeline. However, each stage may run on a different thread, and callbacks may execute on the thread that completed the previous future or on a specified executor.

OpenTelemetry maintains the current `Context` along the execution flow. Relying solely on thread-locals can lose trace context when a pipeline switches threads. To keep proper parent-child relationships among spans across `CompletableFuture` stages, you need to capture `Context` at the right time and activate that `Context` inside each callback. At the same time, the parent span must have a lifecycle matching the actual duration of the asynchronous work.

This lesson belongs to module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` and focuses on `CompletableFuture` completion stages, choosing executors, propagating OpenTelemetry `Context` across callbacks, and handling errors, cancellation, fan-in, and background tasks.

## 1. CompletableFuture models an asynchronous pipeline

`CompletableFuture<T>` represents both a result available in the future and a mechanism to register actions dependent on that result. Each stage method produces a new future representing the next stage.

Commonly used method groups:

| Group | Representative methods | Role |
|---|---|---|
| Start | `supplyAsync`, `runAsync` | Run an asynchronous task to produce a value or execute an action |
| Transform | `thenApply`, `thenApplyAsync` | Transform the current result into another value |
| Chain future | `thenCompose`, `thenComposeAsync` | Invoke a task returning another future and flatten the result |
| Combine | `thenCombine`, `thenCombineAsync` | Combine results from two futures |
| Observe completion | `whenComplete`, `whenCompleteAsync` | Perform side effects on success or failure |
| Handle result/error | `handle`, `handleAsync`, `exceptionally` | Transform the result or recover from an error |

A simple pipeline:

~~~mermaid
flowchart LR
    A["supplyAsync<br/>Load order"] --> B["thenApplyAsync<br/>Validate"]
    B --> C["thenComposeAsync<br/>Call inventory"]
    C --> D["thenApplyAsync<br/>Calculate"]
    D --> E["whenComplete<br/>Record outcome"]
~~~

Each stage can execute at a different time and on a different thread. Completing a future does not mean all callbacks run on one fixed thread.

## 2. Execution threads of stages

A crucial detail when instrumenting `CompletableFuture` is understanding where callbacks will run.

### 2.1 Stages without the Async suffix

Methods such as `thenApply`, `thenCompose`, `thenAccept`, and `whenComplete` do not specify an executor. The callback can execute on the thread that completed the preceding stage or on the thread registering the callback if the future is already complete. Therefore, never assume callbacks always run on the request thread.

~~~java
CompletableFuture<Order> future = loadOrderAsync();

future.thenApply(order -> {
    // May run on the thread that completed loadOrderAsync().
    return order.withValidated(true);
});
~~~

If `loadOrderAsync()` completes on a worker thread, the callback may execute on that worker. If the future has already completed before the callback is registered, the callback may run immediately on the registering thread.

### 2.2 Stages with the Async suffix

Methods such as `thenApplyAsync` and `thenComposeAsync` schedule callbacks through an executor. If no executor is provided, they generally use the default asynchronous execution facility, typically `ForkJoinPool.commonPool()`.

~~~java
CompletableFuture<Order> future =
    CompletableFuture.supplyAsync(() -> orderRepository.load(orderId))
        .thenApplyAsync(order -> order.withValidated(true));
~~~

For resource control and observability, server applications should usually pass a dedicated executor suited to the workload type:

~~~java
CompletableFuture<Order> future =
    CompletableFuture.supplyAsync(
        () -> orderRepository.load(orderId),
        ioExecutor
    ).thenApplyAsync(
        order -> order.withValidated(true),
        cpuExecutor
    );
~~~

I/O-waiting tasks and CPU-bound tasks have different thread usage characteristics. Separating executors can help bound thread counts and prevent one workload class from starving another. Choosing pool sizes, queue bounds, and rejection policies should be based on actual load.

### 2.3 Do not equate threads with trace context

A single trace can span multiple threads. A thread ID is not a trace identifier, and a callback switching threads does not mean a new trace must be started. What needs to be preserved is the OpenTelemetry `Context` corresponding to the ongoing operation.

Conversely, two callbacks running on the same thread do not implicitly belong to the same trace. `Context` must be managed per task and scope, not inferred from thread names.

## 3. Why can Context be lost between stages?

OpenTelemetry Java typically stores the current `Context` in a thread-attached `ContextStorage`. Calling `Context.current()` reads the active context on the current thread. This works naturally in synchronous calls, whereas `CompletableFuture` can dispatch callbacks to other threads.

For example:

~~~java
Span span = tracer.spanBuilder("orders.process").startSpan();

try (Scope scope = span.makeCurrent()) {
    return CompletableFuture.supplyAsync(
        () -> orderService.load(orderId),
        ioExecutor
    );
} finally {
    span.end();
}
~~~

This snippet has two problems:

1. `supplyAsync` can run on another thread and does not automatically receive the calling thread's `Context`.
2. The `Scope` closes and the span ends as soon as the method returns the future, while the asynchronous work is still running.

As a result, the work's span may lack the expected parent, or the parent span may finish before child operations complete.

The solution has two parts: capture `Context` before leaving the current execution flow, then wrap callbacks so `Context` is activated when callbacks execute; meanwhile, tie span lifecycle to pipeline completion.

## 4. Capturing and wrapping Context for each callback

OpenTelemetry `Context` provides wrap methods for callbacks such as `Runnable`, `Supplier`, `Function`, `BiFunction`, `Consumer`, and `BiConsumer`. The wrapper activates the captured `Context` while the callback runs and restores the previous `Context` after the callback finishes.

### 4.1 Capture Context where the pipeline is created

While the request has an active span, grab the current `Context` before registering stages:

~~~java
Context captured = Context.current();
~~~

This is the `Context` to carry through the pipeline. Calling `Context.current()` inside a callback after switching to a worker thread may pick up the worker's `Context` instead of the originating request's `Context`.

### 4.2 Wrapping Supplier and Function

Two-stage example:

~~~java
Context captured = Context.current();

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(
        captured.wrap(() -> orderService.load(orderId)),
        ioExecutor
    ).thenApplyAsync(
        captured.wrap(order -> order.withValidated(true)),
        cpuExecutor
    );
~~~

`captured.wrap(...)` produces a callback capable of activating the captured `Context` during execution. When the callback completes, the wrapper restores the worker thread's prior `Context`. This matters because thread pools reuse threads across requests.

### 4.3 Wrapping completion callbacks

You can use `whenCompleteAsync` to record outcomes and errors under the same `Context`:

~~~java
CompletableFuture<Order> observed =
    orderFuture.whenCompleteAsync(
        captured.wrap((order, error) -> {
            if (error == null) {
                logger.info("Order processing completed");
            } else {
                logger.error("Order processing failed", error);
            }
        }),
        cpuExecutor
    );
~~~

If logging integration supports trace correlation, logs in the callback can carry the captured `Context`'s Trace ID and Span ID. There is no need to manually append IDs to log messages when the integration already populates those fields.

### 4.4 Wrap non-Async stages too when Context is needed

A stage without the `Async` suffix can still execute on the thread that completed the prior future. If the callback needs `Context`, wrap it even when no executor is specified:

~~~java
CompletableFuture<Order> validated =
    orderFuture.thenApply(
        captured.wrap(order -> validationService.validate(order))
    );
~~~

If the callback executes on a thread carrying a different `Context`, the wrapper temporarily activates the captured `Context` and restores the old `Context` once the callback finishes.

## 5. Choosing among thenApply, thenCompose, and thenCombine

Choosing the right stage keeps pipelines clear and avoids nested futures.

### 5.1 thenApply: transform a result

Use `thenApply` when a function takes a result `T` and returns a value `U`:

~~~java
CompletableFuture<OrderSummary> summary =
    orderFuture.thenApply(
        captured.wrap(order -> mapper.toSummary(order))
    );
~~~

The result type is `CompletableFuture<OrderSummary>`.

### 5.2 thenCompose: chain another future

Use `thenCompose` when a function returns a `CompletableFuture<U>`. It flattens the result instead of producing `CompletableFuture<CompletableFuture<U>>`.

~~~java
CompletableFuture<InventoryResult> inventoryFuture =
    orderFuture.thenComposeAsync(
        captured.wrap(order ->
            inventoryClient.reserveAsync(order.items())
        ),
        ioExecutor
    );
~~~

The wrapper ensures `Context` is active when `reserveAsync` is invoked. If the client is OpenTelemetry-instrumented, the client span can inherit the current context at call creation time. Callbacks on subsequent stages still need their own wrapping if they require `Context`.

Do not assume a single wrap on the `thenCompose` function automatically propagates `Context` into internal callbacks of the returned future. Every callback or executor boundary needs appropriate propagation.

### 5.3 thenCombine: combine two branches

When two independent tasks need to run in parallel, `thenCombine` merges their results:

~~~java
CompletableFuture<Customer> customerFuture =
    CompletableFuture.supplyAsync(
        captured.wrap(() -> customerService.load(customerId)),
        ioExecutor
    );

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(
        captured.wrap(() -> orderService.load(orderId)),
        ioExecutor
    );

CompletableFuture<CheckoutView> viewFuture =
    customerFuture.thenCombineAsync(
        orderFuture,
        captured.wrap((customer, order) ->
            checkoutMapper.toView(customer, order)
        ),
        cpuExecutor
    );
~~~

Both branches are created from the same captured `Context`, and the combining callback is also wrapped. If both branches genuinely belong to the same request, they can create child spans within the same trace. If they originate from independent workflows, evaluate the trace relationship and consider span links instead of forcing one branch to be the parent of the other.

## 6. Managing parent span lifecycle by completion

A common mistake is creating a parent span, opening a `Scope`, launching a future, and ending the span immediately when the method returns. The parent span must live long enough to describe the operation it represents.

Example of a service returning a future and ending the span when the pipeline completes:

~~~java
public CompletableFuture<Order> processAsync(String orderId) {
    Span span = tracer.spanBuilder("orders.process")
        .startSpan();

    Context parentContext;
    try (Scope scope = span.makeCurrent()) {
        parentContext = Context.current();
    }

    CompletableFuture<Order> pipeline =
        CompletableFuture.supplyAsync(
            parentContext.wrap(() -> orderService.load(orderId)),
            ioExecutor
        ).thenApplyAsync(
            parentContext.wrap(order -> validationService.validate(order)),
            cpuExecutor
        );

    return pipeline.whenComplete((order, error) -> {
        if (error != null) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
        }
        span.end();
    });
}
~~~

In this example:

1. The span is created once for the `orders.process` operation.
2. The `Scope` is opened only for the section needed to capture `Context`.
3. `Context` is retained after `Scope` closes.
4. Each callback uses a wrapper to activate `Context` on the execution thread.
5. The returned future completes only after the `whenComplete` callback, where the span ends.

In production code, ensure every path ends the span exactly once, including exceptions and cancellation. Do not call `span.end()` right after building the pipeline while work is still running.

### 6.1 When the HTTP request ends before a background job

There is an important distinction between an asynchronous response and a fire-and-forget job.

If the future is part of an asynchronous response supported by the framework, HTTP server instrumentation can keep the server span open until the response actually completes. Do not manually end or extend an agent-managed server span; let the framework integration manage its lifecycle and add business spans only when needed.

If the request merely enqueues a background job and returns a response immediately, the job can outlive the request. Do not hold the request `Scope` open on the request thread until the job completes. You can create a new trace for the job and add a link to the `SpanContext` of the request that enqueued it. A link preserves the reference without making the job a child of a long-ended span.

## 7. Handling exceptions in completion stages

An exception in a stage usually completes the corresponding future exceptionally. Downstream stages can skip success callbacks until an error-handling step is reached.

Commonly used methods:

- `exceptionally`: receives the error and returns a recovery value.
- `handle`: receives both the result and error, producing a new result.
- `whenComplete`: observes the result/error without intending to transform the result.
- `whenCompleteAsync`: similar, but executes the callback through an executor.

Error recovery example:

~~~java
CompletableFuture<Order> recovered =
    pipeline.exceptionally(
        captured.wrap(error -> {
            logger.warn("Using fallback order", error);
            return Order.empty();
        })
    );
~~~

Recording an error while preserving the pipeline outcome:

~~~java
CompletableFuture<Order> observed =
    pipeline.whenCompleteAsync(
        captured.wrap((order, error) -> {
            if (error != null) {
                logger.error("Pipeline failed", error);
            }
        }),
        cpuExecutor
    );
~~~

If errors need to be recorded on a span, ensure the callback runs in a `Context` containing that span or retains a reference to the span with the right lifecycle. `CompletionException` may wrap the original exception; when classifying errors, inspect the cause rather than comparing only the outermost exception class.

### 7.1 Setting span status in the right place

Do not mark `ERROR` for every recovered exception if the overall business operation ultimately succeeds according to system policy. You can record a specific stage's failure on that stage's span while the parent span reflects the overall outcome. Distinguish technical failures, valid business errors, and successful fallbacks.

### 7.2 Cancellation

`CompletableFuture.cancel(...)` completes the cancelled future with a cancellation status, but does not guarantee the underlying task or I/O call actually stops if the execution API does not support cancellation. When the root future is cancelled, a completion handler attached directly to it can handle span cleanup. Cancelling a dependent future does not automatically guarantee cancellation of all upstream stages; if your service API allows callers to cancel, clearly define how cancellation propagates back to the root pipeline and ensure the span ends exactly once. For external resources, use timeouts, cancellation tokens, or appropriate client abort mechanisms instead of relying solely on `CompletableFuture` state.

## 8. Executors and Context.taskWrapping

You can wrap individual callbacks with a captured `Context`, or wrap an executor so every task submitted through it activates the `Context` present at submission time.

~~~java
Executor contextualExecutor =
    Context.taskWrapping(ioExecutor);

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(
        () -> orderService.load(orderId),
        contextualExecutor
    );
~~~

`Context.taskWrapping(executor)` creates an executor wrapper that propagates context for tasks submitted through it. This helps when multiple tasks share an executor. Make sure `Context` is captured at task submission time; do not retain a fixed `Context` from an old request in a singleton executor.

Comparing the two approaches:

| Approach | Advantage | Note |
|---|---|---|
| Wrap each callback with `captured.wrap(...)` | Clear which `Context` each stage uses | Every callback depending on `Context` must be wrapped |
| Wrap executor with `Context.taskWrapping(...)` | Covers tasks submitted through the executor | Must ensure the wrapped executor is used in the right places |
| Combine both | Can be useful in complex pipelines | Avoid unnecessary double-wrapping; verify actual context |

Do not wrap an executor multiple times unintentionally. Use one consistent strategy within a pipeline to avoid confusion about capture timing and which `Context` is active.

## 9. Complete Spring Boot pipeline example

A Spring service can receive `Tracer`, `Executor`, and clients via constructor injection. The example below demonstrates a pipeline that loads an order, reserves inventory, and creates a checkout result:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

@Service
public class CheckoutService {
    private final Tracer tracer;
    private final Executor ioExecutor;
    private final Executor cpuExecutor;
    private final OrderClient orderClient;
    private final InventoryClient inventoryClient;

    public CheckoutService(
        OpenTelemetry openTelemetry,
        @Qualifier("ioExecutor") Executor ioExecutor,
        @Qualifier("cpuExecutor") Executor cpuExecutor,
        OrderClient orderClient,
        InventoryClient inventoryClient
    ) {
        this.tracer = openTelemetry.getTracer("com.example.checkout");
        this.ioExecutor = ioExecutor;
        this.cpuExecutor = cpuExecutor;
        this.orderClient = orderClient;
        this.inventoryClient = inventoryClient;
    }

    public CompletableFuture<CheckoutResult> checkout(String orderId) {
        Span span = tracer.spanBuilder("checkout.process")
            .startSpan();

        CompletableFuture<Order> orderFuture;
        Context captured;
        try (Scope scope = span.makeCurrent()) {
            captured = Context.current();
            orderFuture = orderClient.load(orderId);
        }

        CompletableFuture<CheckoutResult> pipeline =
            orderFuture.thenComposeAsync(
                captured.wrap(order ->
                    inventoryClient.reserve(order.items())
                ),
                ioExecutor
            ).thenApplyAsync(
                captured.wrap(reservation ->
                    CheckoutResult.from(reservation)
                ),
                cpuExecutor
            );

        return pipeline.whenComplete((result, error) -> {
            try {
                if (error != null) {
                    span.recordException(error);
                    span.setStatus(StatusCode.ERROR);
                }
            } finally {
                span.end();
            }
        });
    }
}
~~~

The clients in this example represent asynchronous APIs returning `CompletableFuture`. If the HTTP client is instrumented, outbound calls can produce client spans when invoked inside a callback with an active `Context`. If a client implements propagation itself, verify it uses the right OpenTelemetry `Context` and propagator.

In the example, the parent span ends when the pipeline completes. For asynchronous HTTP endpoints, check whether the framework integration manages its own server span; avoid adding a parent span covering the same request if it duplicates the agent-created server span's role.

## 10. Fan-in, retries, and detached background tasks

### 10.1 Fan-in from multiple futures

When multiple futures contribute to a single result, `thenCombine` or `allOf` can coordinate aggregation. Callbacks need the proper `Context`. If the branches come from the same request, sharing the same parent context makes sense. If each branch represents an independent trace, do not arbitrarily pick one branch as the parent for the entire aggregation operation; create a dedicated span and add links to the source `SpanContext`s if you need to represent the relationship.

### 10.2 Retry

Each retry can be a distinct attempt worth observing. You can create a child span for each attempt under the overall business span. Set the right `Context` for retry callbacks and avoid unintentionally picking up the `Context` of a scheduler or timer thread.

~~~java
Context captured = Context.current();

CompletableFuture<Response> attempt =
    CompletableFuture.supplyAsync(
        captured.wrap(() -> remoteClient.call()),
        ioExecutor
    );
~~~

If a retry is scheduled after a delay, the timer callback must also be wrapped or the scheduler executor must be configured for context propagation. Do not hold a `Scope` open while waiting on the timer; capture `Context` and open a `Scope` inside the callback when the task actually executes.

### 10.3 Fire-and-forget

If the caller does not wait for the future to complete, determine who owns the span lifecycle. Do not let a parent span end while child spans continue running if they are modeled as part of the same operation. For detached work, create a root span for the job and add a link to the original request context. This allows traces to show the relationship without artificially keeping the parent span alive.

## 11. Testing context propagation in CompletableFuture

Unit tests can verify that callbacks see the right `SpanContext` and that the prior `Context` is restored after the callback finishes. Use a dedicated executor in tests to deliberately force thread switches.

~~~java
Span parent = tracer.spanBuilder("test.parent").startSpan();
Context captured;
try (Scope scope = parent.makeCurrent()) {
    captured = Context.current();
}

CompletableFuture<String> result = CompletableFuture.supplyAsync(
    captured.wrap(() -> {
        SpanContext context = Span.current().getSpanContext();
        assertThat(context.isValid()).isTrue();
        assertThat(context.getTraceId())
            .isEqualTo(parent.getSpanContext().getTraceId());
        return "loaded";
    }),
    testExecutor
);

try {
    assertThat(result.join()).isEqualTo("loaded");
} finally {
    parent.end();
}
~~~

Additional checks to cover:

- Whether non-Async stages are wrapped when they require `Context`.
- Whether Async stages use the intended executor.
- Whether callback exceptions still restore the worker's `Context`.
- Whether nested stages preserve the right parent span.
- Whether cancellation and timeouts still end spans.
- Whether the parent span ends only after the pipeline completes.
- Whether each request keeps its own `Context` when multiple pipelines run concurrently on the same pool.

A useful concurrency test runs two pipelines in parallel with two distinct `Context`s on the same executor, then asserts that each pipeline's callbacks see their corresponding Trace ID. This catches bugs such as storing `Context` in a static field or holding a `Scope` across task boundaries.

## 12. Common pitfalls and fixes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Async stage lacks parent span | `Context` not captured/wrapped | Capture before pipeline and wrap callbacks |
| Another request's Trace ID appears | Worker thread `Context` leaked or shared mutable variable used | Use an immutable `Context` per pipeline and close `Scope`s |
| Parent span ends too early | `end()` called immediately after creating future | End span in the final completion stage |
| Callback runs on unexpected thread | Non-Async stage or default executor used | Choose Async stage and pass an explicit executor |
| `thenCompose` yields nested future | `thenApply` used with a function returning a future | Use `thenCompose` |
| Error lost or wrapped | Exceptional completion unhandled or cause ignored | Use `handle`/`exceptionally`/`whenComplete` appropriately |
| Retry lacks context | Scheduler callback not wrapped | Capture `Context` and wrap retry callback |
| Fire-and-forget prolongs request span | Parent-child used for independent job | Create a new trace and link to the request |
| Span never ends on cancel | Cleanup missing from completion path | Use completion handler and test cancellation |
| Logs missing Trace ID | Logging callback runs outside `Context` | Wrap callback or configure compatible integration |

Practical principles:

- Capture `Context` on a thread with the right context before creating asynchronous tasks.
- Wrap every callback needing `Context` access, including non-Async stages.
- Specify an explicit executor for work requiring resource control.
- Do not assume `CompletableFuture` propagates `ThreadLocal` automatically.
- Keep the parent span alive until the operation it represents actually completes.
- Do not keep `Scope` open across future waits or across multiple threads.
- Handle errors, cancellation, and timeouts along the completion path.
- Use span links for independent background work having a referential relationship to the request.
- Test multiple concurrent pipelines on the same thread pool.

## 13. Workflow for designing an instrumented pipeline

When instrumenting a `CompletableFuture` pipeline in Java/Spring Boot:

1. Identify which span represents the overall operation and which spans represent individual stages.
2. Determine whether the request awaits pipeline completion or only enqueues background work.
3. Capture `Context` while the parent span is active.
4. Select executors for I/O, CPU, and scheduling based on workload characteristics.
5. Wrap individual callbacks or use a contextual executor under one consistent strategy.
6. Use `thenApply` for synchronous transformations, `thenCompose` for chaining futures, and `thenCombine` for fan-in.
7. Handle exceptions, fallbacks, cancellation, and timeouts.
8. End the span cleanly when the future completes; guarantee `end()` is called once.
9. Verify Trace ID, parent-child links, and log correlation inside callbacks.
10. Test multiple pipelines concurrently to detect context leaks.

`CompletableFuture` lets a single request progress across multiple stages and threads. OpenTelemetry `Context` must be captured and activated in each relevant callback to keep trace relationships intact. By choosing the right stages, executors, and span lifecycles, a Java/Spring Boot application can trace the entire asynchronous pipeline, isolate errors per stage, and prevent one request's context from leaking into another.
