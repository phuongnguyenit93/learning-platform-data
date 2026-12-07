# Explicit Context passing and implicit activation

## Learning objectives

After this lesson, learners can:

- Explain Context in OpenTelemetry Java and its role as an operation passes through multiple layers within the same process.
- Distinguish passing Context explicitly via parameters from activating the current Context implicitly for downstream code.
- Use Context, Scope, Span.current(), and ContextKey with proper lifecycles.
- Combine explicit Context passing with Scope so instrumented libraries continue the trace.
- Maintain Context across executors, thread pools, and asynchronous tasks.
- Recognize the boundary between in-process Context and propagation over HTTP or message brokers.
- Avoid Context leakage across requests, threads, and tasks in Java/Spring Boot applications.

## 1. What is Context in OpenTelemetry?

Context is an object carrying execution context along with an operation. In OpenTelemetry Java, Context typically contains the active span and may contain other contextual values that libraries or applications need to share within a processing scope.

For example, a request enters order-service. During processing, the request calls the validation service, queries the database, and then calls inventory-service. These components need to know which span is currently active to create child spans with the right relationship, correlate logs with the trace, and propagate trace context when calling other services.

Context allows sharing that information within the same process without passing every value individually through every function. However, Context can also be passed explicitly as a parameter when you want dependencies between components to be explicit.

In OpenTelemetry Java:

- Context is an immutable object containing typed key-value pairs.
- Context.current() returns the Context activated at the current execution point.
- Context.with(...) creates a new Context with a value added or replaced; the original Context is not modified.
- Context.makeCurrent() activates the Context and returns a Scope.
- Scope.close() restores the previous Context.
- Span.current() retrieves the span stored in the active Context.

Context is not a trace and is not data sent directly to the backend. It is a runtime context-passing mechanism while the program executes. A span stored in Context can be exported through the tracing pipeline; custom Context values do not automatically become span attributes or cross the network.

## 2. Two ways to use Context

There are two common ways to bring Context to where it is needed:

1. **Explicit propagation:** accept Context via a parameter or pass it between components. The dependency is visible in the method signature.
2. **Implicit activation:** set Context as the active Context using makeCurrent(). Downstream code can call Context.current() or Span.current() without taking Context in every method signature.

The two approaches are not mutually exclusive. An application can pass Context explicitly across layer boundaries, then activate it for a short scope so HTTP, JDBC, or other instrumented libraries can read the active span.

| Criterion | Explicit passing | Implicit activation |
|---|---|---|
| How it is accessed | Receive Context via parameter | Read Context.current() |
| Dependency visibility | Visible in method signature | Resides in execution context |
| Scope control | Caller decides which Context is passed | Scope determines which Context is active |
| Asynchronous tasks | Can pass Context directly to the task | Requires capturing and activating Context on the executing thread |
| Library integration | Can be passed to APIs accepting Context | Convenient for instrumentation reading active Context |
| Testability | Easy to pass a specific Context into a call | Must verify both active Context state and Scope restoration |

Explicit passing fits when Context is an explicit part of the processing contract. Implicit activation fits when multiple libraries need access to the active span without changing their API signatures.

## 3. Passing Context explicitly across layers

With explicit passing, a method receives Context and uses it as the parent when creating a new span. The child Context is derived from the parent Context by adding the newly created span.

Example:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public class OrderWorkflow {
    private final Tracer tracer;
    private final InventoryWorkflow inventoryWorkflow;

    public OrderWorkflow(
            Tracer tracer,
            InventoryWorkflow inventoryWorkflow) {
        this.tracer = tracer;
        this.inventoryWorkflow = inventoryWorkflow;
    }

    public void process(Context parentContext, String orderId) {
        Span span = tracer.spanBuilder("order.process")
            .setParent(parentContext)
            .startSpan();

        Context orderContext = parentContext.with(span);

        try (Scope scope = orderContext.makeCurrent()) {
            validate(orderContext, orderId);
            inventoryWorkflow.reserve(orderContext, orderId);
        } finally {
            span.end();
        }
    }

    private void validate(Context context, String orderId) {
        Span span = tracer.spanBuilder("order.validate")
            .setParent(context)
            .startSpan();
        Context validationContext = context.with(span);
        try (Scope scope = validationContext.makeCurrent()) {
            // Validate order data and rules.
        } finally {
            span.end();
        }
    }
}
~~~

InventoryWorkflow in the example receives Context by the same rule. setParent(parentContext) specifies which parent context the new span belongs to. parentContext.with(span) creates a new Context containing the newly created span; the parent Context remains unchanged.

This example combines both approaches: Context is passed explicitly between methods, while orderContext.makeCurrent() activates it for the processing scope. Activation allows instrumented libraries inside the workflow to read the active span.

### 3.1. When should you pass Context explicitly?

- When an internal API needs to create a child span from a specific Context.
- When handing work off to an executor or internal queue and wanting the task's Context to remain explicit.
- When multiple concurrent flows run simultaneously and each flow must preserve its own Context.
- When writing libraries or business components that want to avoid implicit reliance on thread-locals.
- When tests need to inject a specific Context into a method call.

You do not need to pass Context through every small method. If a layer does not emit telemetry, does not call APIs needing Context, and does not cross execution boundaries, adding Context to every signature can complicate internal APIs without benefit.

## 4. Activating Context implicitly with Scope

Implicit activation lets downstream code access the active Context. When a span is created, call makeCurrent() to place the span into the active Context for a bounded scope.

Example:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderService {
    private final Tracer tracer;
    private final InventoryClient inventoryClient;

    public OrderService(Tracer tracer, InventoryClient inventoryClient) {
        this.tracer = tracer;
        this.inventoryClient = inventoryClient;
    }

    public void createOrder(String orderId) {
        Span span = tracer.spanBuilder("order.create").startSpan();

        try (Scope scope = span.makeCurrent()) {
            validateOrder(orderId);
            inventoryClient.reserve(orderId);
        } finally {
            span.end();
        }
    }

    private void validateOrder(String orderId) {
        Span currentSpan = Span.current();
        // Validation steps may create child spans or record events.
    }
}
~~~

Once span.makeCurrent() is called, Span.current() within that scope returns that span. HTTP client instrumentation or other libraries supporting OpenTelemetry Context can also retrieve the active Context to create child spans or inject trace context.

Scope is the mechanism that manages activation duration. The try-with-resources block ensures Scope closes even on exceptions. After Scope closes, the previous Context is restored.

### 4.1. Nested Scopes

When creating multiple nested spans, each Scope must be closed in reverse order of opening:

~~~java
Span parent = tracer.spanBuilder("order.process").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("order.validate").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        // Span.current() is child.
        validateOrder();
    } finally {
        child.end();
    }

    // child's Scope has closed; Span.current() returns to parent.
    reserveInventory();
} finally {
    parent.end();
}
~~~

In the example, the child span's Scope closes before the parent span's Scope. The parent Context is restored before the workflow continues. When the parent Scope closes, the caller's original Context is restored.

Do not keep a Scope open longer than the work being instrumented. Do not pass a Scope to another thread to close it there; Scope must be closed in the execution scope where it was opened and in proper nesting order.

### 4.2. Why must Scope be closed?

If you forget to close Scope, the active Context can keep pointing to the span of a finished operation. Subsequent operations on the same thread may create incorrect child spans, attach logs to an unrelated trace, or propagate the previous request's trace context.

This bug is especially dangerous in server thread pools. A thread can be reused across many requests; an unrestored Context can leak context between requests.

Always prefer try-with-resources for Scope. If manual management is unavoidable, ensure close() sits in finally.

## 5. Context and Span.current()

Span.current() is a convenient way to obtain the active span. It reads the span stored in the active Context.

Example:

~~~java
Span current = Span.current();
if (current.getSpanContext().isValid()) {
    current.addEvent("order.validation.started");
}
~~~

If there is no valid span in the active Context, Span.current() returns a non-recording/invalid span per the API. Library code should handle this case safely rather than assuming every invocation happens inside a trace.

Some principles:

- Do not use Span.current() as a store for arbitrary business state.
- Do not assume an active span always exists in unit tests, background jobs, or during startup.
- When you need to create a child span from a specific Context, use SpanBuilder.setParent(context) rather than relying accidentally on thread-locals.
- Only activate a span for the duration in which the operation actually runs.

## 6. Storing custom values with ContextKey

Context can hold additional values beyond a span. OpenTelemetry Java provides `ContextKey<T>` for typed access to values.

Example:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.ContextKey;
import io.opentelemetry.context.Scope;

public class RequestClassification {
    private static final ContextKey<String> REQUEST_CLASS =
        ContextKey.named("com.example.request-class");

    public void handle() {
        Context context = Context.current()
            .with(REQUEST_CLASS, "priority");

        try (Scope scope = context.makeCurrent()) {
            String requestClass = Context.current().get(REQUEST_CLASS);
            process(requestClass);
        }
    }

    private void process(String requestClass) {
        // Process according to the classification carried in Context.
    }
}
~~~

ContextKey should be declared stably with a sufficiently distinct name to avoid collisions across libraries. Values stored in Context should be small, immutable, and have a lifecycle aligned with the operation.

Custom Context is an in-process sharing mechanism. The requestClass value in the example does not automatically show up in the backend, nor is it automatically sent to another service. If it needs to appear in the backend, record an appropriate attribute on a span or log. If it needs to cross service boundaries, use a propagation mechanism designed for that data and evaluate security carefully.

Do not store large request/response objects, connections, transactions, mutable maps, or secrets in Context. Context can be retained across asynchronous tasks; holding references to large objects can prolong data lifetimes and cause memory leaks.

## 7. Context in asynchronous tasks and thread pools

In Java, active Context is typically stored using a thread-bound mechanism. When a thread calls Context.current(), it receives the Context activated on that thread. When work moves to another thread, Context does not automatically follow every executor or callback.

For example, a request thread creates a task and submits it to a thread pool:

~~~text
Request thread
  |
  | Context.current() = request context
  |
  +---- submit task --------------------+
                                        |
                                        v
                                  Worker thread
                                  Separate context
~~~

If the task runs on the worker thread without carrying Context from submission time, a span created inside the task can become a root span or attach to an unrelated Context.

### 7.1. Capturing and wrapping Runnable

OpenTelemetry Context provides wrap(Runnable) to wrap a task with the Context at wrap time. When the Runnable runs, the Context is activated during execution and restored afterward.

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.api.trace.Span;
import java.util.concurrent.Executor;

public class OrderAsyncService {
    private final Executor executor;

    public OrderAsyncService(Executor executor) {
        this.executor = executor;
    }

    public void submit() {
        Context capturedContext = Context.current();

        executor.execute(capturedContext.wrap(() -> {
            processInBackground();
        }));
    }

    private void processInBackground() {
        // The captured Context will be the active Context inside the task.
        Span current = Span.current();
        processOrder();
    }
}
~~~

The key is capturing Context on the thread submitting the work. Do not call Context.current() inside the Runnable expecting the request thread's Context; at that point the call happens on the worker thread.

### 7.2. Manual activation inside the task

If direct control is needed, you can capture Context and use Scope inside the task:

~~~java
Context capturedContext = Context.current();

executor.execute(() -> {
    try (Scope scope = capturedContext.makeCurrent()) {
        processInBackground();
    }
});
~~~

This achieves the same goal as capturedContext.wrap(...): Context is activated while the task runs and restored upon completion. Do not wrap the same task multiple times if executor or framework instrumentation already handles propagation, unless you have a reason and have verified the outcome.

### 7.3. Callable and tasks returning results

For tasks using Callable, you can wrap the callable with the captured Context:

~~~java
Context capturedContext = Context.current();
Future<Result> future = executorService.submit(
    capturedContext.wrap(() -> calculateResult())
);
~~~

Wrapping preserves Context while the callable executes. When using CompletableFuture, callbacks may run on various executors; capture and activate Context for each callback that needs to continue the trace, or use an integration supporting propagation for the library in use.

Do not assume a Context activated on the thread calling thenApply will automatically be present in all subsequent callbacks. Verify the actual executor and how the library schedules callbacks.

## 8. Context in Spring Boot

Spring Boot typically handles requests on servlet container threads, then may hand work off to @Async, executors, schedulers, or reactive pipelines. Each execution boundary may require its own propagation mechanism.

### 8.1. Synchronous requests

For synchronous servlet requests, the OpenTelemetry Java agent or compatible instrumentation can create a server span and activate Context during request processing. HTTP client, JDBC, or instrumented library calls can use the active Context to create child spans.

In this scenario, business code can create manual spans:

~~~java
Span span = tracer.spanBuilder("order.calculate").startSpan();
try (Scope scope = span.makeCurrent()) {
    return calculateOrder();
} finally {
    span.end();
}
~~~

Scope guarantees the manual span is the active span while calculateOrder() runs. Library calls inside can continue the trace if their instrumentation supports Context.

### 8.2. @Async and application-managed executors

With @Async or custom executors, propagation depends on how the executor is configured and the active instrumentation. The Java agent can support several common executors; Spring integration or a context propagation mechanism can also provide Context transfer.

Before adding manual wrappers, verify:

- Is the executor instrumented by the Java agent or an integration?
- Is Context captured at submit time or when the task starts running?
- Are multiple wrapper layers activating Context simultaneously?
- Is Scope closed after the task completes or throws an exception?

If the framework supports TaskDecorator or its own propagation mechanism, configure it on the shared executor so all tasks follow the same rule. Do not assume every @Async implementation automatically propagates OpenTelemetry Context.

### 8.3. Reactive pipelines

Reactor has its own Context model, bound to the subscription rather than relying solely on thread-locals. A pipeline can switch threads across schedulers, so calling Context.current() arbitrarily in any callback may not return the expected Context without a bridge mechanism.

With Spring WebFlux or Reactor, use compatible OpenTelemetry instrumentation and context propagation versions. Do not treat Reactor Context and OpenTelemetry Context as the same object; the integration must transfer or restore context between the two models.

When debugging, trace execution across operators and scheduler boundaries. If a span splits or logs lose trace IDs after publishOn/subscribeOn, review instrumentation, the context bridge, and library versions before adding manual ThreadLocals.

## 9. In-process Context vs. cross-service propagation

In-process Context exists only within a single JVM. When an application calls another service over HTTP or sends a message via a broker, Context does not cross the network merely because it is Context.current().

At communication boundaries, OpenTelemetry uses propagators to inject required information into a carrier and extract it on the receiving side. Over HTTP, W3C Trace Context typically uses headers like traceparent and tracestate; Baggage can carry additional permitted values.

~~~text
In order-service
Context.current()
  |
  | HTTP client instrumentation inject
  v
HTTP headers: traceparent / tracestate
  |
  | network
  v
inventory-service
  |
  | HTTP server instrumentation extract
  v
New Context in inventory-service
~~~

These are two related yet distinct layers:

- In-process context holds the span and contextual values within a single process.
- Distributed context propagation transfers part of that context across a protocol or message metadata so another process can continue the trace.

When supported HTTP client/server instrumentation is used, injection and extraction usually happen automatically. For custom protocols or message brokers, the application may need TextMapPropagator to inject/extract. Only propagate permitted fields; do not use Baggage to carry tokens, passwords, or sensitive personal data.

## 10. Context boundaries and capture timing

Context must be captured at the exact time work is created. This timing determines which parent span the asynchronous task attaches to.

For example, a request spawns two background tasks. Both tasks must continue that request's trace, so capture Context before submitting each task:

~~~java
Context requestContext = Context.current();

executor.execute(requestContext.wrap(this::updateSearchIndex));
executor.execute(requestContext.wrap(this::sendOrderNotification));
~~~

If the second task is created inside a different child Context, capture that child Context to reflect the true relationship. Do not use one shared global Context for all tasks, as concurrent requests must keep separate trace contexts.

For periodic tasks not originating from a request, you can use the root Context or create a new root span for each run. Do not retain a prior request's Context in a shared scheduler.

When a task is queued and executes much later, evaluate whether keeping the entire original Context is appropriate. You may propagate only the necessary info or start a new trace with a link to the prior context, depending on job semantics. Holding Context should not unintentionally extend the lifetime of a request or large data.

## 11. Common mistakes when using Context

| Mistake | Consequence | Fix |
|---|---|---|
| Forgetting to close Scope | Old operation's Context leaks to the next operation on the same thread | Use try-with-resources and close Scopes in proper order |
| Calling Context.current() inside task without capturing first | Task receives worker thread's Context or root Context | Capture on submitting thread and wrap task |
| Holding Scope across multiple threads | Context activated/restored on wrong thread or out of order | Each thread activates Context independently within task scope |
| Creating child span without setting parent properly | Trace splits or parent-child relationship is wrong | Pass Context explicitly or activate Context at the right moment |
| Treating custom Context as auto-exported telemetry | Values do not appear in backend | Record appropriate attributes/events or use propagators when needed |
| Storing large or mutable objects in Context | Retains references long-term, hard to control mutations | Store only small, immutable, necessary values |
| Sharing one Context across multiple requests | Trace data can become cross-linked | Capture separate Context per request/task |
| Assuming Reactor Context equals ThreadLocal Context | Context lost on scheduler switch | Use compatible instrumentation or bridge |
| Sending secrets via Baggage | Secrets can spread to other services and backends | Do not place credentials into propagatable Context |
| Wrapping repeatedly when agent already instruments executor | Hard to predict scope and can cause redundant behavior | Verify existing propagation before adding wrappers |

## 12. Verifying Context propagation

After implementation, test across every execution boundary rather than checking only that the first request produces a trace.

A verification workflow:

1. Send an HTTP request to Spring Boot and verify a server span is created.
2. In a business method, create a child span and verify its trace ID matches the parent span.
3. Call an HTTP client or query the database; verify instrumentation spans sit under the right business span.
4. Submit a Runnable to an executor; verify the span created inside the task continues the captured trace.
5. Run two concurrent requests; verify their spans and logs do not mix Contexts.
6. Have a task throw an exception; verify Scope still closes and the next request on the worker thread does not receive the old Context.
7. Test a request flowing to another service; verify trace context is injected/extracted via headers or message metadata.
8. Verify custom ContextKeys do not appear in the backend unless converted into telemetry attributes.

In unit tests, you can check Span.current() inside and outside Scope and use a test exporter to verify span relationships. In integration tests, use a real executor and simulate multiple requests to uncover Context leaks caused by thread reuse.

An important check is the state after Scope:

~~~java
Context before = Context.current();
Span span = tracer.spanBuilder("scope.check").startSpan();

try (Scope scope = span.makeCurrent()) {
    assert Span.current() == span;
} finally {
    span.end();
}

assert Context.current() == before;
~~~

This snippet illustrates the assertion; in real tests use your project's assertion library. What must be verified is that the prior Context is restored after Scope closes.

## 13. Guidelines for choosing between explicit and implicit

Passing Context explicitly makes dependency boundaries clear, especially when crossing business layers, executors, or internal APIs. Implicit activation lets instrumented libraries and code needing the active span operate conveniently without forcing method signature changes.

A balanced design typically does the following:

- Pass Context explicitly at boundaries where the processing flow needs explicit relationship tracking.
- Activate Context in short scopes around calls needing active Context.
- Use Scope to guarantee Context restoration, even on exceptions.
- Capture Context at the time asynchronous work is submitted.
- Use supported integrations for executors and reactive frameworks.
- Use propagators at network or message boundaries; do not confuse with in-process Context.
- Store only small, immutable, non-sensitive metadata in custom Context.

For Java/Spring Boot applications, map out the boundaries clearly: request thread, service method, executor, scheduler, reactive pipeline, and cross-service call. When each boundary has the right Context-passing strategy, spans, metrics, and logs maintain unified context without misattributing requests or leaking state between tasks.

## References

- [OpenTelemetry Context API](https://opentelemetry.io/docs/specs/otel/context/)
- [OpenTelemetry Java API — Context](https://javadoc.io/doc/io.opentelemetry/opentelemetry-context/latest/io/opentelemetry/context/Context.html)
- [OpenTelemetry Java API — Scope](https://javadoc.io/doc/io.opentelemetry/opentelemetry-context/latest/io/opentelemetry/context/Scope.html)
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)

## Conclusion

Context preserves execution context in-process so layers and libraries can continue the same trace. Explicit passing supplies Context through parameters and clarifies dependencies; implicit activation uses makeCurrent() with Scope so downstream code reads Context.current() or Span.current(). Both can work together, provided Scopes are closed in the right order and Context is captured when moving to executors or asynchronous tasks. In-JVM Context does not cross the network automatically; HTTP and message propagation require dedicated propagators. Designing these boundaries properly helps Java/Spring Boot applications maintain accurate trace context across requests, threads, and services.
