# Wrong Scope, Split Traces, and Missing Async Context

In Java/Spring Boot applications, traces can become split or miss spans when the active Context is not preserved properly across execution boundaries. Failures commonly appear when opening/closing `Scope` incorrectly, offloading work to thread pools, using `CompletableFuture`, `@Async`, Reactor, or spawning threads without propagating Context. Across HTTP or messaging boundaries, traces can also split if trace context is not injected/extracted correctly.

Two concepts sharing the word "scope" must be distinguished:

- **Context Scope** is the region in which an OpenTelemetry Context is set as current on the execution thread. It determines `Span.current()` and the Context seen by nested instrumentation.
- **Instrumentation Scope** identifies the library or component that created the telemetry, typically including name, version, and schema URL. It classifies the instrumentation source and does not determine parent-child span relationships.

This lesson focuses on diagnosing Context Scope and context propagation, while clarifying Instrumentation Scope so the two concepts are not confused.

## 1. Recognizing a Split Trace

A complete trace normally shares a single Trace ID, with spans linked via parent Span IDs. When Context is lost, common symptoms include:

- A downstream service creates a new Trace ID instead of continuing the caller's trace.
- An internal span becomes a root span even though it was created during request processing.
- Logs within the same request lack Trace ID/Span ID or carry another request's IDs.
- A span inside an async callback lacks its expected parent.
- A trace shows start and end spans while missing operations executed in a thread pool.
- Some spans share a Trace ID yet have incorrect parent-child relationships.
- A trace has all spans inside the application, yet the backend is missing part of it due to sampling or export failures.

Distinguish split traces from missing data. If Trace ID changes at a service boundary, suspect propagation. If Trace ID stays the same while spans are missing, check Context Scope, sampling, instrumentation, and exporters.

## 2. How Context, Span, and Scope Relate

OpenTelemetry Context stores values that must flow across operations, including the current span. Calling `span.makeCurrent()` attaches the span to the Context and makes that Context current for the duration of the Scope.

Typical sequence:

1. Obtain the current Context.
2. Create a child span from that Context.
3. Make the new span current via `makeCurrent()`.
4. Execute the operation and nested calls.
5. Close the Scope to restore the previous Context.
6. End the span with `end()`.

~~~mermaid
flowchart TD
    A[Current Context: parent span] --> B[Start child span]
    B --> C[span.makeCurrent]
    C --> D[Child Context becomes current]
    D --> E[Nested instrumentation reads Span.current]
    E --> F[Close Scope]
    F --> G[Restore previous Context]
    G --> H[End child span]
~~~

Scope manages making a Context current; it does not replace the span lifecycle. Closing a Scope does not automatically end the span, and calling `span.end()` does not replace restoring the Context.

## 3. What Breaks When Opening a Scope Without Closing It?

If a Scope is never closed, the Context can remain on the thread longer than intended. Subsequent operations executing on the same thread may see the stale span and become children of a prior request.

In a thread pool, this is especially dangerous because threads are reused across many requests. A leaked span can cause logs or spans from request B to carry the Trace ID of request A.

The safe pattern is always using try-with-resources:

~~~java
Span span = tracer.spanBuilder("order.validate").startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder(order);
    callInventory();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Upon leaving the `try` block, Scope closes automatically; `finally` ends the span. This guarantees the previous Context is restored even if the operation throws an exception.

Never keep a Scope open across an async wait or hand a Scope to another thread. A Scope belongs to the current execution frame; capture the Context and open a separate Scope inside the dispatched task.

## 4. Starting a Span While Forgetting makeCurrent

Another mistake is creating a span without making it current:

~~~java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
callPaymentProvider();
span.end();
~~~

The span is created and may be exported, yet nested instrumentation inside `callPaymentProvider()` will not necessarily treat this span as its parent because the current Context was never updated.

Fix by making the span current for the scope of the operation:

~~~java
Span span = tracer.spanBuilder("payment.authorize").startSpan();

try (Scope scope = span.makeCurrent()) {
    callPaymentProvider();
} finally {
    span.end();
}
~~~

When using the Java Agent, many framework spans are already created and made current automatically. You do not need to wrap every method in a custom span if auto-instrumentation already captures the right boundary. Add manual spans only when a meaningful business operation needs representation.

## 5. Do Not Use Context.root() for Child Spans

A span is normally created from the current Context. If code explicitly uses root Context or calls `setNoParent()`, the new span will not inherit a parent.

Example of intentionally creating a root span:

~~~java
Span root = tracer.spanBuilder("scheduled.reconciliation")
    .setNoParent()
    .startSpan();
~~~

This makes sense for an independent job unrelated to any request. However, if code runs inside a request and expects a child span, `setNoParent()` intentionally splits the trace.

When investigating split traces, search for `setNoParent()`, `Context.root()`, or APIs creating spans from an explicit Context. Use them only when independence is intentional and modeled appropriately, such as via a Span Link.

## 6. Why Thread Pools Lose Context

Default Context storage in Java is typically thread-bound. While code runs on the current thread, `Span.current()` reads the active span. However, an `ExecutorService` may execute tasks on another worker thread where the submitting thread's Context does not appear automatically.

~~~mermaid
sequenceDiagram
    participant R as Request thread
    participant P as Thread pool
    participant W as Worker thread
    R->>R: Current span = order.handle
    R->>P: submit(task)
    P->>W: execute(task)
    W->>W: Context may be empty
    W->>W: New span becomes a root
~~~

Do not assume thread pools automatically propagate `ThreadLocal` or OpenTelemetry Context. Thread pools reuse threads and do not inherit per-submission Context the way applications expect.

You must capture Context at dispatch time and restore it when the task executes. Never store Trace IDs in static variables or custom `ThreadLocal`s to reassign manually; that breaks easily under nested tasks, cancellation, or thread reuse.

## 7. Propagating Context Through Executor

The OpenTelemetry Java Context API provides wrappers for `Executor`. Example:

~~~java
Executor contextAwareExecutor =
    Context.taskWrapping(applicationExecutor);

CompletableFuture.supplyAsync(
    () -> inventoryService.lookup(sku),
    contextAwareExecutor
);
~~~

The wrapper captures the current Context when a task is submitted and makes that Context current while the task runs. Once the task finishes, the worker thread's previous Context is restored.

You can also wrap a specific `Runnable`:

~~~java
Context parentContext = Context.current();

applicationExecutor.execute(
    parentContext.wrap(() -> {
        Span span = tracer.spanBuilder("inventory.lookup").startSpan();
        try (Scope scope = span.makeCurrent()) {
            inventoryService.lookup(sku);
        } finally {
            span.end();
        }
    })
);
~~~

Capture Context before leaving the request thread. Calling `Context.current()` inside the worker after switching threads means the Context you needed to propagate may already be lost.

## 8. CompletableFuture and Callback Chains

With `CompletableFuture`, callbacks may execute on the calling thread, the thread completing the future, or the common `ForkJoinPool` depending on the method and executor. Do not rely on callbacks always running on the same thread as the request.

Example using a wrapped executor:

~~~java
Executor contextAwareExecutor =
    Context.taskWrapping(applicationExecutor);

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(
        () -> orderService.load(orderId),
        contextAwareExecutor
    );

CompletableFuture<Payment> paymentFuture =
    orderFuture.thenApplyAsync(
        order -> paymentService.authorize(order),
        contextAwareExecutor
    );
~~~

Ensure every async stage runs on a context-propagating executor. If a callback calls `thenApplyAsync(...)` without passing an executor, it may run on the common pool and lose Context if runtime instrumentation does not cover it automatically.

Methods without the `Async` suffix generally run on the thread that completes the prior stage or the thread registering the callback. Even so, never depend on scheduling details as a propagation mechanism; use verified wrappers or instrumentation.

## 9. Spring @Async and TaskDecorator

Spring `@Async` typically dispatches methods to a `TaskExecutor`. If the executor does not propagate OpenTelemetry Context, spans inside async methods can become roots or logs may lack Trace IDs.

You can configure a `TaskDecorator` to capture Context when the task is submitted:

~~~java
@Bean
TaskDecorator openTelemetryContextDecorator() {
    return task -> Context.current().wrap(task);
}
~~~

Attach the decorator to the executor used by `@Async`:

~~~java
@Bean
ThreadPoolTaskExecutor applicationTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(32);
    executor.setQueueCapacity(500);
    executor.setTaskDecorator(openTelemetryContextDecorator());
    executor.setThreadNamePrefix("app-async-");
    executor.initialize();
    return executor;
}
~~~

This example is illustrative; verify that Spring actually selects this executor bean for `@Async`. If the Java Agent or framework integration already instruments the executor to propagate Context, do not add a redundant decorator unnecessarily. Pick one clear mechanism and test nested async tasks.

## 10. Reactor and Spring WebFlux

Reactor can switch execution across multiple schedulers and threads. A reactive chain does not map to a single synchronous thread; Context cannot be managed by assuming a fixed `ThreadLocal`.

When using Spring WebFlux:

- Check whether the Java Agent includes instrumentation compatible with your Reactor/Spring WebFlux version.
- Use instrumentation and Reactor versions tested together.
- Keep the reactive chain intact instead of calling `subscribe()` inside a service to spin off a detached flow.
- Avoid switching to custom executors without Context propagation.
- If instrumenting manually, use the Context bridging mechanism appropriate for your Reactor and OpenTelemetry versions.
- Verify Context both before and after `publishOn`/`subscribeOn` operators.

In reactive pipelines, Reactor Context and OpenTelemetry Context are distinct concepts. An integration can bridge them, yet you should not assume values in Reactor Context automatically appear in `Context.current()` without instrumentation or a bridge.

## 11. Do Not Call Nested subscribe() to Detach Execution Flows

An anti-pattern in WebFlux is calling `subscribe()` inside a service method and returning immediately. The new work can run outside the request lifecycle, lose cancellation/backpressure, and lose trace context.

Instead of:

~~~java
public Mono<Order> createOrder(Command command) {
    paymentService.authorize(command).subscribe();
    return orderRepository.save(toOrder(command));
}
~~~

Compose the reactive publishers:

~~~java
public Mono<Order> createOrder(Command command) {
    return paymentService.authorize(command)
        .then(orderRepository.save(toOrder(command)));
}
~~~

Composition keeps execution inside the same reactive chain so instrumentation can link Context and handle cancellation/errors according to Reactor semantics.

If you genuinely need fire-and-forget work, create a background task with explicit lifecycle, Context propagation, and error handling rather than calling `subscribe()` ad hoc.

## 12. HTTP Client/Server: Traces Split Across Service Boundaries

Even when in-JVM Context is intact, traces can still split across service calls if trace context is not transmitted over HTTP.

With W3C Trace Context, requests typically carry headers:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
~~~

HTTP client instrumentation injects trace context into outbound requests. HTTP server instrumentation extracts context and creates a server span as a child of the client span.

If service B generates a new Trace ID, check:

- Is client instrumentation enabled?
- Is server instrumentation extracting headers?
- Is a proxy/API gateway stripping or modifying the `traceparent` header?
- Are services using compatible propagators?
- Is the request going through an uninstrumented client library?
- Is a custom interceptor overwriting trace headers?

Never generate a fresh Trace ID for outbound calls when the goal is continuing the current trace.

## 13. Mismatched Propagators Between Services

One service may inject W3C Trace Context while another only extracts B3 or a proprietary format. Without a shared format, parent context cannot be recognized.

The Java Agent lets you configure propagators via the corresponding property, for example:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

Ensure all services and intermediate gateways support the chosen format. If a system requires B3 compatibility, configure the matching propagator per Java Agent/SDK docs and test both inject and extract directions.

Do not enable multiple propagators "just in case" without defining precedence and behavior when multiple headers coexist. A system should follow clear propagation conventions.

## 14. Baggage Does Not Replace Span Context

Baggage carries key-value metadata across service boundaries. It does not replace Trace ID, Span ID, or parent-child relationships.

For example:

- Trace Context links spans in a trace.
- Baggage can carry a key like `tenant.tier=gold` if policy allows.
- Span attributes record data describing the current operation.

Never use baggage to build a custom correlation ID or store sensitive data. Baggage can propagate widely across services and be recorded into telemetry depending on instrumentation.

If Trace IDs split, check trace context propagation; the presence of baggage does not prove the parent span was linked.

## 15. Async Messaging and Queue Consumers

With messaging, producers inject trace context into message headers. Consumers extract context and create corresponding processing spans.

Basic flow:

~~~mermaid
sequenceDiagram
    participant P as order-service
    participant Q as Message broker
    participant C as inventory-worker
    P->>P: PRODUCER span
    P->>Q: Publish + trace context
    Q->>C: Deliver message
    C->>C: Extract context
    C->>C: CONSUMER span
~~~

If the broker or a custom serializer drops trace headers, consumers can start new traces. Check producer/consumer instrumentation, header mapping, message batching, and context extraction.

For a consumer processing a batch of messages from multiple traces, you cannot choose a single parent for every source. The batch-processing span can use Span Links to the source `SpanContext`s according to appropriate semantics.

## 16. Span Links for Independent or Fan-In Tasks

Not every asynchronous relationship should be parent-child. If a job is scheduled independently yet relates to an earlier request, or a batch aggregates multiple messages, a Span Link expresses the relationship without forcing them into one tree.

Conceptual example:

~~~java
Span processingSpan = tracer.spanBuilder("batch.process")
    .addLink(messageSpanContext)
    .startSpan();

try (Scope scope = processingSpan.makeCurrent()) {
    processBatch();
} finally {
    processingSpan.end();
}
~~~

A Span Link does not restore Context and does not replace propagation. It simply describes a link between the new span and another `SpanContext`. The backend must support rendering links for investigators to see the connection.

If a task is genuinely a direct continuation of one request with a single logical parent, continuing Context via parent-child is usually more appropriate.

## 17. Distinguishing Context Scope from Instrumentation Scope

Instrumentation Scope describes the instrumentation source that created telemetry, typically with name and version. Example:

~~~java
Tracer tracer = openTelemetry.getTracer(
    "com.example.orders",
    "1.4.0"
);
~~~

This scope helps backends identify which library or module emitted spans. It does not store the current parent span and does not determine Trace ID.

| Concept | Question Answered | Impact |
| --- | --- | --- |
| Context Scope | Which Context/span is current on the thread or execution context? | Parent-child, log correlation |
| Instrumentation Scope | Which library/module created the telemetry? | Attribution, grouping, and schema metadata |
| Resource | Which service/instance emitted the telemetry? | Service identity and grouping |
| Trace ID | Which trace do these spans belong to? | Linking one request/workflow |
| Span ID | Which specific span is this? | Parent-child and log correlation |

If spans have different Instrumentation Scopes yet share a Trace ID and valid parent relationships, the trace can still be completely valid. If Instrumentation Scopes are identical yet Context is lost, the trace will still split.

## 18. Sampling Can Make a Trace Look Split

If a trace shares a Trace ID yet some spans are missing, the cause may be sampling or export failure rather than Context propagation.

Check:

- Does the parent-based sampler preserve the parent's decision?
- Was the child span created in a Context carrying the parent sampled flag?
- Do Java Agent and SDK have conflicting sampler settings across services?
- Is Collector tail sampling dropping part of the trace or not retaining enough spans?
- Does the exporter have send failures or queue drops?

With W3C Trace Context, the sampled flag travels in `traceparent`. Downstream services typically honor sampling decisions per chosen policy. Never alter propagation to work around an issue actually caused by sampling or export.

## 19. Diagnosing via Trace ID, Parent Span ID, and Span Kind

When opening a split trace, inspect each span:

| Sign | Possible Interpretation | What to Check |
| --- | --- | --- |
| Trace ID changes at service boundary | Remote context not extracted or not injected | `traceparent` header, propagator, proxy |
| Same Trace ID yet empty parent ID | Span is a root or created without parent | `setNoParent`, `Context.current`, scope lifecycle |
| Parent ID points to non-existent span | Parent dropped by sampling/drop/export failure or incomplete trace | Sampling, exporter, Collector |
| Async span has right service Resource yet new trace | Resource unrelated to parent context | Executor/`TaskDecorator`/Reactor propagation |
| Log has different Trace ID from active span | Leaked scope or async log ran on thread without right Context | Scope close, async context capture |
| `CLIENT` exists yet `SERVER` is missing | Request missed server, server instrumentation missing, or server export failed | Network, agent, inbound instrumentation |
| `SERVER` exists yet `CLIENT` is missing | Client instrumentation/export failed or client span dropped | Outbound client config and sampling |

Span Kind identifies the span's role: `SERVER`, `CLIENT`, `PRODUCER`, `CONSUMER`, or `INTERNAL`. Use it to understand the flow instead of relying on span names alone.

## 20. Checklist for Investigating Lost Context

- [ ] Confirm Trace ID before and after async/service boundaries.
- [ ] Check parent Span ID of the suspected split span.
- [ ] Confirm the span is created from the current Context.
- [ ] Verify every `makeCurrent()` has a matching closed `Scope`.
- [ ] Use try-with-resources for `Scope`.
- [ ] Never keep a `Scope` open across a thread hop or async wait.
- [ ] Avoid `setNoParent()` or `Context.root()` unless intentional.
- [ ] Wrap `Executor`/`ExecutorService` or use instrumentation supporting propagation.
- [ ] Check every callback in `CompletableFuture` chains.
- [ ] Confirm `@Async` uses the right `TaskExecutor` and `TaskDecorator` if needed.
- [ ] Check Reactor Context bridging and scheduler transitions.
- [ ] Avoid nested `subscribe()` detaching work from the reactive chain.
- [ ] Confirm HTTP client injects and server extracts `traceparent`.
- [ ] Check compatible propagators across services and gateways.
- [ ] Check message headers and consumer extraction.
- [ ] Use Span Links for fan-in/batching when parent-child does not fit.
- [ ] Distinguish Context Scope from Instrumentation Scope.
- [ ] Check sampling, exporter queues, and Collector send failures.
- [ ] Confirm log TraceId/SpanId match the active span.

## 21. Propagation Test Scenario

Create a Spring Boot endpoint performing three steps: synchronous processing, dispatching a task via an `Executor`, and calling another HTTP service.

Scenario:

1. Send a request to `order-service`.
2. Confirm the server span has Trace ID `T`.
3. Create internal span `order.validate`; verify parent-child relationship.
4. Dispatch `inventory.lookup` via a context-aware executor; confirm Trace ID remains `T`.
5. Call `payment-service`; confirm the request carries `traceparent`.
6. Inspect the server span in `payment-service`: Trace ID is `T` and parent is `order-service`'s client span.
7. Emit logs inside each span; confirm matching TraceId/SpanId.
8. Temporarily remove the executor wrapper to verify the test detects a split trace.
9. Temporarily strip `traceparent` at the gateway to verify the test detects a remote root.
10. Verify no `Scope` leaks into the next request on the same thread.

Run tests with multiple concurrent requests to catch thread-reuse bugs. Single-threaded tests may miss Context leakage or race conditions.

## 22. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Child span becomes root | Context not current or `setNoParent` used | Call `makeCurrent` and inspect parent Context |
| Next request carries old Trace ID | `Scope` not closed | Use try-with-resources and inspect exception paths |
| `CompletableFuture` starts new trace | Callback runs on non-propagating executor | Use `Context.taskWrapping` or agent instrumentation |
| `@Async` loses Trace ID | `TaskExecutor` lacks Context propagation | Configure `TaskDecorator` or instrumentation |
| WebFlux loses context after `publishOn` | Missing Reactor/OTel Context bridge or version mismatch | Check Reactor instrumentation and context bridge |
| Downstream service creates new Trace ID | `traceparent` not injected/extracted | Check HTTP instrumentation, proxies, and propagators |
| Messaging consumer not linked to producer | Trace headers lost or not extracted | Check producer/consumer instrumentation |
| Trace has same ID yet missing span | Sampling, queue drop, or exporter failure | Check sampler and exporter/Collector counters |
| Log attached to wrong span | Leaked context or async log failed to capture Context | Check scope and logging integration |
| Span Link interpreted as parent | Confusing links with parent-child | Check trace model and backend visualization |

## 23. Production Checklist

- [ ] Use one clear Context propagation mechanism per executor type.
- [ ] Verify auto-instrumentation before adding manual wrappers.
- [ ] Never create multiple root spans for the same request unintentionally.
- [ ] Close `Scope` across all success and error branches.
- [ ] Ensure Context is captured when tasks are submitted.
- [ ] Configure the exact executor bean used by Spring `@Async`.
- [ ] Verify Reactor integration for WebFlux.
- [ ] Enable compatible propagators across HTTP/messaging services.
- [ ] Do not assume `ThreadLocal` propagates automatically across thread pools.
- [ ] Do not use baggage instead of Trace Context.
- [ ] Use Span Links for fan-in or independent async relationships where appropriate.
- [ ] Distinguish Instrumentation Scope, Context Scope, and Resource.
- [ ] Monitor sampling/export failures so they are not confused with propagation bugs.
- [ ] Test concurrent requests and thread reuse.
- [ ] Confirm logs retain accurate TraceId/SpanId.

Split traces and missing async context typically stem from Context failing to follow work across threads or service boundaries. Context Scope must be opened and closed over the right bounds; executors, `CompletableFuture`, Spring `@Async`, and Reactor require compatible propagation; HTTP and messaging must inject and extract trace context. By clearly distinguishing Context Scope from Instrumentation Scope, inspecting Trace ID/Parent Span ID, and ruling out sampling/export failures, you can locate the exact layer breaking the relationship without inventing extra root spans or synthetic correlation.

## References

- [OpenTelemetry Context specification](https://opentelemetry.io/docs/specs/otel/context/)
- [OpenTelemetry Java Context API](https://javadoc.io/doc/io.opentelemetry/opentelemetry-context/latest/io/opentelemetry/context/Context.html)
- [OpenTelemetry Java instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/)
- [W3C Trace Context](https://www.w3.org/TR/trace-context/)
- [OpenTelemetry trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
