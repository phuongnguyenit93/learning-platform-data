# Context.current and how the current span is determined

In a Java/Spring Boot application, a request typically passes through many layers of code: HTTP filters, controllers, services, repositories, and libraries calling other services. When observing that journey, each layer needs to know which span represents the current work so it can create child spans, record attributes, or correlate logs with the trace. OpenTelemetry Java provides **Context** to hold in-process context and **Span.current()** to access the active span.

Context helps pass information across nested calls without adding parameters to every method. Context can also be carried across thread boundaries when the application proactively propagates it. To use it properly, you need to understand the difference between Context, SpanContext, and Scope; know when a span becomes current; and restore the previous context after the work finishes.

## 1. What is Context?

Context is a structure that carries values associated with the current execution flow. In OpenTelemetry, Context typically contains the current span, baggage, and may contain other contextual values added by libraries or the application.

Context has the following key characteristics:

- **Immutable:** adding or changing a value creates a new Context; the old Context is not modified.
- **Keyed and typed:** values are accessed through `ContextKey<T>`.
- **Can become current:** a Context is attached to an execution scope so downstream calls can access it via Context.current().
- **Can be propagated across thread boundaries:** the application can wrap a Runnable, Callable, or Executor to restore the Context when the task runs.
- **Not automatically a wire format:** values in Context are only transmitted over HTTP or messages when a corresponding propagator is present.

In Java, the Context API abstracts how context is stored. The default storage mechanism typically uses ThreadLocal, but applications should interact through Context.current() and Scope rather than reading or modifying ThreadLocal directly.

### 1.1. How do Context and SpanContext differ?

These two concepts have similar names but serve different roles:

| Concept | Contents | How it is used |
|---|---|---|
| Context | Set of values for the current execution, which may contain Span, Baggage, and other data | Propagate context between calls within a process |
| SpanContext | Identifying state of a span: Trace ID, Span ID, trace flags, and tracestate | Identify a span and link traces across systems |
| Scope | Handle managing the duration a Context is attached as current | Restore the previous Context when the scope closes |

SpanContext is not where the entire span is stored. It does not contain span name, timestamps, attributes, or events. A valid SpanContext indicates that the span has trace/span identifiers usable for linking; it does not necessarily mean the span is being recorded or is the current span.

### 1.2. Context carries the current span

When a span is placed into the current Context, layers called underneath can access that span without receiving it as a parameter:

~~~text
HTTP request
    |
    v
Context.current()
    |
    +-- Span: HTTP server request
           |
           +-- Controller
           |     |
           |     +-- Service
           |           |
           |           +-- Repository
           |
           +-- Child span for database call
~~~

If HTTP instrumentation has created a server span and placed it in Context, code in a controller or service can call Span.current() to retrieve that span. When a service creates a child span and makes the child span current, subsequent calls will see the child span until its scope is closed.

## 2. Retrieving the current Context and span

### 2.1. Context.current()

Context.current() returns the Context attached to the current execution. If no Context has been attached, the API returns the root context.

Example:

~~~java
import io.opentelemetry.context.Context;

public class RequestDiagnostics {
    public void inspect() {
        Context currentContext = Context.current();

        // currentContext can be passed to an API that needs context.
        inspectContext(currentContext);
    }

    private void inspectContext(Context context) {
        // Process the context according to application needs.
    }
}
~~~

Context is retrieved at the moment of the call. If an asynchronous task is scheduled, the appropriate Context must be captured before leaving the current thread and passed to the task. Calling Context.current() after switching to another thread may return that thread's Context rather than the original request's Context.

### 2.2. Span.current()

Span.current() is a convenient way to retrieve the span attached to the current Context. If the current Context does not contain a valid span, the method returns an invalid span (a default span that does not record data).

Example check:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

public class CurrentSpanInspector {
    public void inspect() {
        Span span = Span.current();
        SpanContext spanContext = span.getSpanContext();

        if (spanContext.isValid()) {
            String traceId = spanContext.getTraceId();
            String spanId = spanContext.getSpanId();

            System.out.println("traceId=" + traceId);
            System.out.println("spanId=" + spanId);
        } else {
            System.out.println("No valid span in the current context");
        }
    }
}
~~~

Span.current() does not search for the most recent span across the entire process. It only reads the span from the current Context of the running execution. If Context has not been set or was lost across a thread boundary, the result may be an invalid span even though the original request had a trace.

### 2.3. Distinguishing isValid() and isRecording()

Two checks are frequently confused:

- SpanContext.isValid() indicates whether the span has a valid Trace ID and Span ID.
- Span.isRecording() indicates whether the span is currently recording attributes, events, and status.

A span can have a valid SpanContext while not recording, for example when sampling decides not to record the span. In that case, trace context can still be propagated onward to preserve cross-service linking. Therefore, do not use isRecording() as the sole condition to determine whether a current trace exists.

To check whether a span is associated with the current execution, check SpanContext. To know whether additional data can be recorded onto the span, check the recording state.

## 3. Making a span current with Scope

Creating a span with spanBuilder(...).startSpan() does not automatically make that span current. For downstream calls to pick up the span as their default parent and for Span.current() to return the newly created span, you must attach the span to Context using makeCurrent().

### 3.1. Using try-with-resources to close Scope

Example creating a span for an order validation step:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderValidator {
    private final Tracer tracer;

    public OrderValidator(Tracer tracer) {
        this.tracer = tracer;
    }

    public void validate(String channel) {
        Span span = tracer.spanBuilder("order.validate")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.channel", channel);

            Span current = Span.current();
            validateRules();
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Order validation failed");
            throw error;
        } finally {
            span.end();
        }
    }

    private void validateRules() {
        // Order validation logic.
    }
}
~~~

Sequence in the example:

1. Create a new span.
2. Call span.makeCurrent() to attach the span to the current Context.
3. Perform work inside the try block.
4. Upon leaving the block, Scope.close() restores the previous Context.
5. Call span.end() to finish the span.

The Scope must be closed even when an exception occurs. The try-with-resources construct guarantees close() is called automatically. span.end() must also be called in finally to complete the span lifecycle.

### 3.2. Why must the previous Context be restored?

Scope stores the state required to restore the Context that existed before it was opened. This is essential when spans are nested:

~~~text
Context before request
       |
       v
Scope A: HTTP request span
       |
       v
Scope B: order.validate span
       |
       v
Scope C: inventory.check span
       |
       v
Close Scope C -> back to order.validate span
       |
       v
Close Scope B -> back to HTTP request span
       |
       v
Close Scope A -> back to Context before request
~~~

If Scope is not closed, the thread can continue holding the old Context after the work has finished. In a server using a thread pool, that thread can be reused for another request, causing the subsequent request's telemetry to receive the wrong parent or carry unrelated baggage/context values.

Do not store a Scope to close it arbitrarily on another thread. Scope represents attaching Context to the current execution and must be closed in the right place and in proper nesting order.

### 3.3. Do not confuse span ending with closing Scope

Scope.close() restores Context; it does not end the span. Span.end() ends the span; it does not replace closing the Scope.

In the standard pattern, open the Scope before running the logic and close the Scope when the logic exits the block; then end the span in finally. As a result, child calls inside the logic see the current span, while the previous Context is restored before the flow continues with outer work.

## 4. Creating child spans from the current Context

By default, when creating a new span without specifying a parent or requesting root, SpanBuilder uses the current Context as the parent. Making the parent span current before creating a child span is therefore the natural way to maintain the trace tree.

Example:

~~~java
public void submitOrder() {
    Span parent = tracer.spanBuilder("order.submit").startSpan();

    try (Scope parentScope = parent.makeCurrent()) {
        checkInventory();
        chargePayment();
    } finally {
        parent.end();
    }
}

private void checkInventory() {
    Span child = tracer.spanBuilder("inventory.check").startSpan();

    try (Scope childScope = child.makeCurrent()) {
        inventoryClient.check();
    } finally {
        child.end();
    }
}
~~~

When checkInventory() is called, the order.submit span is current. Therefore inventory.check is created with order.submit as its parent span. When the child span's scope closes, Context returns to the parent span.

You can specify a parent explicitly using SpanBuilder.setParent(context) when you need to create a span from a saved Context. If you want to create an independent root trace, use setNoParent() intentionally. Do not use setNoParent() in normal request flows because doing so detaches the span from the current trace.

### 4.1. Capturing Context for later use

You can save the current Context before starting an asynchronous step:

~~~java
Context parentContext = Context.current();
~~~

Then use this Context to create a span with an explicit parent:

~~~java
Span child = tracer.spanBuilder("inventory.lookup")
    .setParent(parentContext)
    .startSpan();
~~~

Saving Context does not automatically make the span current. If logic inside the span requires Span.current() to return the child span, you must still open a Scope:

~~~java
try (Scope scope = child.makeCurrent()) {
    inventoryClient.lookup();
} finally {
    child.end();
}
~~~

## 5. Propagating Context across thread boundaries

In Java, thread pools reuse threads across many tasks. Context attached to one thread does not automatically follow a task when it is moved to another thread. Simply calling Context.current() inside a worker may see an empty Context or a leftover Context from the worker thread, rather than the Context of the request that submitted the task.

### 5.1. Wrapping Runnable with Context.wrap()

OpenTelemetry Context provides wrap(Runnable) to run a task with the Context captured at wrapping time:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Context;

import java.util.concurrent.Executor;

public class AsyncOrderService {
    private final Executor executor;

    public AsyncOrderService(Executor executor) {
        this.executor = executor;
    }

    public void scheduleInventoryCheck() {
        Context captured = Context.current();

        executor.execute(captured.wrap(() -> {
            // Context is restored while the Runnable runs.
            Span current = Span.current();
            checkInventory();
        }));
    }

    private void checkInventory() {
        // Work running on the worker thread.
    }
}
~~~

Context.wrap() creates a task capable of attaching the captured Context when running and restoring the previous Context when the task completes. This prevents the previous request's Context from leaking into the next task on the same worker thread.

### 5.2. Wrapping Callable for tasks returning results

For tasks that return a result, you can wrap a Callable:

~~~java
import io.opentelemetry.context.Context;

import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;

public Future<String> loadCustomer(ExecutorService executor) {
    Context captured = Context.current();

    Callable<String> task = captured.wrap(() -> customerRepository.load());
    return executor.submit(task);
}
~~~

Context is attached while the Callable executes. The returned result does not carry Context automatically; if a subsequent processing step needs the same context, continue propagating or wrapping Context for that step.

### 5.3. Wrapping an Executor when shared across many tasks

If multiple tasks are submitted through the same executor and all need to inherit the caller's Context, you can use the Context.taskWrapping(executor) utility from the OpenTelemetry Context API:

~~~java
import io.opentelemetry.context.Context;

Executor contextAwareExecutor = Context.taskWrapping(delegateExecutor);
~~~

The wrapped executor captures the current Context at the moment a task is submitted and attaches that Context when the task runs. Create and use the wrapper in the right place to avoid wrapping in multiple layers or inadvertently altering Context scope.

### 5.4. Do not pass Scope across threads

Context can be passed across threads; Scope should not be used as an object carried to another thread. Scope attaches a Context to the current execution and is responsible for restoring the prior state. On the target thread, wrap the task with Context or attach the captured Context via makeCurrent() in a new Scope.

## 6. Context in Spring Boot applications

In a Spring MVC application, the Java agent or corresponding instrumentation can create a server span around the request and attach that span as current during processing. Controllers, services, and repositories called synchronously in the same execution can use Span.current() to access the active span.

Example of a service retrieving the current span to add an attribute:

~~~java
import io.opentelemetry.api.trace.Span;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    public void checkout(String channel) {
        Span.current().setAttribute("checkout.channel", channel);
        validate();
    }

    private void validate() {
        Span current = Span.current();
        // Business validation operations.
    }
}
~~~

This snippet assumes the request has already had a span created and Context properly set by instrumentation. If the service is invoked outside a request, such as from an uninstrumented scheduled job, Span.current() may be an invalid span. In that case, create a span for the background task or check SpanContext before recording attributes.

### 6.1. With @Async and custom executors

When Spring dispatches an @Async method to another executor, Context should not be assumed to propagate automatically across every configuration. You can use an OpenTelemetry-wrapped executor, or configure a TaskDecorator to capture Context at task submission time and reattach it at execution time.

Determine who owns the executor and whether the active instrumentation already propagates Context through that executor. The Java agent can instrument several common libraries and executors, though coverage depends on the version and executor type. If both automatic instrumentation and manual executor wrapping are present, check carefully to avoid duplicate spans or redundant context propagation.

### 6.2. With Spring WebFlux and reactive pipelines

A reactive pipeline can switch execution across multiple threads and schedulers. ThreadLocal alone does not fully represent logical execution in a reactive flow. Therefore, calling Context.current() in an arbitrary callback may not return the request's Context if context propagation integration is not active.

With WebFlux, use an instrumentation version that supports Reactor and verify how Context is bridged with Reactor Context. Do not manually keep a Scope open across multiple asynchronous callbacks or multiple threads. Scopes should be opened and closed within each appropriate execution segment; reactive instrumentation is responsible for restoring context for supported callbacks.

### 6.3. When should you create spans manually?

If server/client instrumentation already creates spans for HTTP requests and dependency calls, do not create a duplicate manual span for the same operation. Add manual spans for meaningful business steps that automatic instrumentation does not understand, such as pricing calculations, quota checks, or routing decisions.

A manual span should be made current while the work runs so child spans, log correlation, and Context-reading APIs see the right span.

## 7. Context keys for internal application data

Context can carry internal data across layers without expanding every method signature. Use `ContextKey<T>` to declare a typed key:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.ContextKey;
import io.opentelemetry.context.Scope;

public final class RequestClassification {
    private static final ContextKey<String> REQUEST_CLASS =
        ContextKey.named("request-class");

    public void handle() {
        Context enriched = Context.current().with(REQUEST_CLASS, "interactive");

        try (Scope scope = enriched.makeCurrent()) {
            process();
        }
    }

    private void process() {
        String requestClass = REQUEST_CLASS.get(Context.current());
        // Use the internal value within the processing scope.
    }
}
~~~

Because Context is immutable, with() returns a new Context. The value is only active while the new Context is attached as current within a Scope. When the Scope closes, the previous Context is restored and the added value is no longer present in outer execution.

Only store small, immutable data with an appropriate lifecycle. Avoid storing large objects, shared mutable objects, request/response bodies, credentials, or unnecessary personal data. Context can be retained across many layers and asynchronous tasks; storing large or sensitive objects increases memory usage and data leakage risks.

### 7.1. Context keys are not automatically sent over the network

A custom ContextKey only has meaning within the process unless the application defines its own propagation mechanism. When sending HTTP requests or messages to another service, OpenTelemetry uses TextMapPropagator to inject and extract supported fields.

If you need to propagate classification information across services, consider Baggage or an explicitly defined business header. Do not assume a value added with Context.with() will automatically appear in the target service. Also do not put secrets or personal data into Baggage because it can be transmitted and recorded across many components.

## 8. Context and log correlation

With a supporting logging bridge or instrumentation, the Trace ID and Span ID from the current Context can be placed into MDC or structured log fields. This allows a log recorded in a service to be correlated with its corresponding trace.

Conditions for accurate correlation:

- The span must be made current when logging occurs.
- Context must be properly propagated across executors or async callbacks.
- The logging bridge must read the right Context and map Trace ID/Span ID.
- Correlation fields must be exported along with the log record to the backend.

If logs are written on a worker thread without Context propagation, logs may lack a Trace ID or carry a different Context. In that case, check async boundaries and logging integration before concluding that the trace was lost at the backend.

There is no need to copy Trace ID into a custom Context key. The current span already provides SpanContext; use Span.current().getSpanContext() to read Trace ID and Span ID when genuinely needed.

## 9. Common mistakes when using Context

| Symptom | Possible cause | Resolution |
|---|---|---|
| Span.current() is invalid in a service | No span is attached as current or instrumentation did not create a span | Check server instrumentation and Scope boundaries |
| Child span unexpectedly becomes a root | Parent span was not made current when creating the child span | Call makeCurrent() on the parent span before creating the child span |
| Subsequent request has the wrong parent trace | Scope was not closed or closed out of order | Use try-with-resources and keep Scopes short |
| Async task loses Trace ID | Context was not propagated across the thread boundary | Capture Context and use Context.wrap() or an executor wrapper |
| Logs missing trace correlation | Logs written outside Context or bridge is not integrated | Check Context propagation and the logging bridge |
| Span is valid but not recording | Sampling or a non-recording span implementation | Distinguish SpanContext.isValid() from Span.isRecording() |
| Context key does not appear in another service | Internal Context key has no propagator | Use Baggage or an appropriate TextMapPropagator |
| WebFlux callback sees a different Context | Reactive scheduler switches threads without propagation integrated | Check Reactor instrumentation and context bridge |

When diagnosing, identify where the issue occurs: within the same synchronous call, when opening/closing a Scope, when switching threads, or when crossing a network boundary. Each boundary requires its corresponding Context propagation approach.

## 10. Checklist for using Context in production

- [ ] Use Context.current() to get the Context of the running execution.
- [ ] Use Span.current() to get the active span.
- [ ] Check SpanContext.isValid() when needing to know if a span has valid identifiers.
- [ ] Use Span.isRecording() when needing to know if a span is recording data.
- [ ] Call makeCurrent() within the scope of work where the span should be current.
- [ ] Close Scope with try-with-resources and maintain proper nesting order.
- [ ] End the span with end() in finally.
- [ ] Capture and propagate Context when submitting a Runnable or Callable to another executor.
- [ ] Do not carry a Scope across threads or hold a Scope open across async callbacks.
- [ ] Verify instrumentation for executors, Spring @Async, and Reactor before adding custom wrappers.
- [ ] Do not put large, mutable, or sensitive data into Context.
- [ ] Use propagators or controlled Baggage when information must cross the network.
- [ ] Verify Trace ID/Span ID in logs after both a synchronous request and an async task.

## Conclusion

Context.current() returns the context of the running execution; Span.current() retrieves the span attached to that Context. A span only becomes current after being placed into Context, typically via makeCurrent(), and the Scope must be closed to restore the previous context. When work switches to another thread, Context must be propagated explicitly; when crossing the network, an appropriate propagator is needed. Understanding these boundaries ensures child spans, log correlation, and telemetry in Java/Spring Boot applications maintain accurate relationships.
