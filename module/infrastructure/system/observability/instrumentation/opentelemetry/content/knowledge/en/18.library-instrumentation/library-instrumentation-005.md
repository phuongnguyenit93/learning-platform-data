# Choosing an Extension Point, Wrapper, or Interceptor

## Learning Objectives

After this lesson, learners can:

- Identify appropriate boundaries for instrumenting a library or integration component.
- Distinguish built-in extension points, wrappers/decorators, interceptors/filters, and AOP.
- Choose an instrumentation approach based on source code control, operation lifecycle, and library support.
- Create spans, record attributes, and handle errors without altering the library's contract.
- Maintain accurate Context across synchronous and asynchronous calls.
- Avoid creating duplicate spans with the Java agent or existing instrumentation.
- Test instrumentation for trace relationships, lifecycle, exceptions, cancellation, and performance.

## 1. Why Choose the Right Extension Point?

In a Java/Spring Boot application, a library can perform many internal operations: sending HTTP requests, querying a database, publishing messages, reading files, or calling external services. To observe those operations, instrumentation must be placed where it accurately reflects the actual work boundary and lifecycle.

There are several approaches:

- Use an **extension point** provided by the library, such as a listener, lifecycle hook, plugin, or callback.
- Use a **wrapper/decorator** around the library's interface or object.
- Use an **interceptor/filter** inside a request-processing or call pipeline.
- Use **AOP** to apply instrumentation to a set of methods via a pointcut or annotation.

Each approach has different observability reach and limitations. A listener can receive exact start/end events but depends on the library's specific API. A wrapper is easy to control at an interface boundary but only covers calls passing through the wrapper. An interceptor applies uniformly to many requests but depends on pipeline ordering. AOP is convenient for declarative pointcuts but has limitations due to proxies and self-invocation.

Before writing manual instrumentation, check whether the library is already instrumented by the OpenTelemetry Java agent or an existing integration. If existing instrumentation already creates the right spans and propagation, adding a similar wrapper can produce duplicate spans and clutter traces.

## 2. Identifying the Boundary to Observe

A good instrumentation point typically corresponds to an operationally meaningful unit of work:

- Sending a request to another service.
- Calling a database or cache.
- Publishing or consuming a message.
- Executing a background task.
- Calling a library API that can fail, time out, or retry.
- Running a business step significant enough to measure duration and outcome.

There is no need to create spans for every small method. Overly granular spans fill traces with low-value noise, increase export costs, and obscure important dependencies.

Before choosing a technique, answer:

1. Where does the operation start and when is it considered complete?
2. Is there a stable public interface to wrap?
3. Does the library offer an official hook or interceptor?
4. Is the operation synchronous, returning a Future, or using callbacks/streams?
5. Is a Java agent or integration already instrumenting the same boundary?
6. Do you need to observe requests/responses, exceptions, retries, or cancellation?

The boundary must cover the actual duration you intend to measure. For example, if a wrapper only surrounds creating a Future and ends the span immediately, the span does not reflect the asynchronous task's execution time.

## 3. Comparing Extension Points, Wrappers, and Interceptors

| Approach | How It Works | Best Suited When | Main Limitation |
|---|---|---|---|
| Extension point | Registers a listener, hook, plugin, or callback provided by the library | Library has a complete and stable lifecycle API | Coupled to the library's API and version |
| Wrapper/decorator | Wraps an interface or object, forwarding calls to a delegate | Application controls dependency instantiation and injection | Observes only calls passing through the wrapper |
| Interceptor/filter | Inserts logic before/after an operation in a pipeline | Multiple calls flow through a shared pipeline | Depends on interceptor order and pipeline boundaries |
| AOP | Applies advice to methods matching a pointcut | Instrumenting internal methods following clear conventions | Limited by proxies, self-invocation, and method visibility |

No single option is always best. Prefer the library's official API if it exposes full lifecycle and Context. Otherwise, wrappers are often easier to control thanks to clear boundaries. Interceptors suit shared pipelines. AOP should be used selectively for business methods with stable annotations or conventions.

## 4. Using a Library-Provided Extension Point

An extension point is an API designed by the library for applications or integrations to add behavior. Common forms:

- Listeners receiving operation started, completed, or failed events.
- Callbacks invoked before/after a request.
- Plugins registered on a client or connection pool.
- Hooks allowing modification of requests, responses, or lifecycle.
- Event handlers receiving retry, reconnect, or transaction states.

When an extension point provides both start and completion points, it can measure an operation's lifecycle accurately without replacing the library object.

Illustrative general listener API example:

~~~java
libraryClient.addOperationListener(new OperationListener() {
    @Override
    public void onStart(Operation operation) {
        // Create span and store state per operation.
    }

    @Override
    public void onComplete(Operation operation, Result result) {
        // Record result and end the corresponding span.
    }

    @Override
    public void onFailure(Operation operation, Throwable error) {
        // Record exception, error status, and end the span.
    }
});
~~~

`OperationListener`, `Operation`, and `Result` in the example are illustrative types, not a specific library's API. When applying this pattern, use the exact hooks and lifecycle rules of the library being integrated.

### 4.1. Storing State Across Callbacks

With asynchronous listeners, `onStart` and `onComplete` may run on different threads. You need a way to correlate start events with completion events:

- Use an operation handle or context object provided by the library.
- Store span state keyed by an internal operation ID with a bounded lifecycle.
- Attach state to a callback closure if the API permits.
- Clean up state upon completion, failure, or cancellation.

Never share a single `Span` variable across all operations. Concurrent requests will write attributes to the same span or prematurely end another request's span.

If the library provides terminal callbacks for success, failure, and cancellation, end the span exactly once upon reaching a terminal state. If multiple callbacks can race, use a mechanism ensuring only one terminal transition is processed.

### 4.2. Pros and Cons

Extension points are typically minimally invasive and can offer rich semantic metadata. However, hooks might not cover the entire lifecycle, might not expose the root exception, or might execute on a specific thread. Always read the library's API contract and test behavior during retries, timeouts, reconnects, and shutdown.

## 5. Using a Wrapper or Decorator

A wrapper encloses an interface used by the application. It accepts a delegate, performs instrumentation, and forwards the call to the delegate.

For example, suppose the application has an interface:

~~~java
public interface CatalogClient {
    CatalogItem find(String itemId);
}
~~~

You can create a wrapper:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class InstrumentedCatalogClient implements CatalogClient {
    private final CatalogClient delegate;
    private final Tracer tracer;

    public InstrumentedCatalogClient(
            CatalogClient delegate,
            Tracer tracer) {
        this.delegate = delegate;
        this.tracer = tracer;
    }

    @Override
    public CatalogItem find(String itemId) {
        Span span = tracer.spanBuilder("catalog.find")
            .setSpanKind(SpanKind.CLIENT)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("catalog.operation", "find");
            return delegate.find(itemId);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

`CatalogItem` and `CatalogClient` are application types. The example assumes `find` calls a remote catalog system; hence the span uses `CLIENT`. If the wrapper merely surrounds an internal in-process computation, `INTERNAL` may be more appropriate.

Characteristics of a wrapper:

- The delegate still performs the original work.
- The span starts immediately before the call and ends after the synchronous call finishes.
- The Scope activates the span so downstream instrumentation can read the current Context.
- Exceptions are recorded and rethrown to preserve the delegate's behavior.
- Never return a default value when the delegate fails just so telemetry does not fail.

### 5.1. Preserving the Delegate's Contract

A wrapper must preserve the semantics callers expect:

- Preserve return type and return value.
- Rethrow exceptions according to the interface contract.
- Do not change call order or invocation count of the delegate.
- Do not swallow cancellation or interrupts.
- Do not alter timeout, retry, or transaction semantics.
- Do not modify requests/responses unless explicitly part of an authorized API responsibility.

If the interface declares checked exceptions, the wrapper must declare and propagate those types properly. If the interface returns a streaming response or closable resource, the span should reflect the actual resource lifecycle rather than only stream creation time.

### 5.2. Choosing Meaningful Attributes

Attributes should describe the operation using stable and helpful values. When applicable semantic conventions exist, use standard attribute names instead of inventing custom ones.

Examples:

- `server.address` and `server.port` for peer addresses when applicable.
- Database attributes per semantic conventions for database operations.
- RPC/HTTP attributes per their respective conventions.
- Low-cardinality custom attributes such as `catalog.operation`.

Do not put `itemId`, `customerId`, tokens, or full queries into span names. If an identifier is needed for investigation, evaluate data policies, access permissions, and appropriate storage; avoid recording sensitive identifiers by default.

## 6. Using an Interceptor or Filter

An interceptor sits in a shared pipeline and can observe many operations without wrapping individual dependencies. It usually provides before/after lifecycle hooks, can read request/response metadata, and has access to exceptions.

A general interceptor might look like:

~~~java
public Response intercept(Request request, Chain chain) {
    Span span = tracer.spanBuilder("remote.call")
        .setSpanKind(SpanKind.CLIENT)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        addRequestAttributes(span, request);
        Response response = chain.proceed(request);
        addResponseAttributes(span, response);
        return response;
    } catch (IOException | RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
~~~

This is pseudocode demonstrating lifecycle, not the signature of a specific interceptor framework. In real applications, use the exact request, response, and exception types of your client.

### 6.1. Determining Exactly What Duration an Interceptor Measures

An interceptor may finish as soon as response headers arrive, while the body is still read or decoded after the interceptor returns. In that case, the span measures exchange time until response headers, excluding full body consumption time.

If you need to measure the entire operation:

- Use the client's official instrumentation if it manages the full response body lifecycle.
- Wrap the response body/stream and end the span when the body is read or closed.
- Place a wrapper at the business client layer where deserialization completes.

Do not claim a span measures the entire request if it only surrounds one segment of the pipeline.

### 6.2. Interceptor Ordering

Interceptor order can affect what gets observed:

- An authentication interceptor may add headers after instrumentation has read the request.
- A retry interceptor may invoke the chain multiple times.
- A logging interceptor may read or buffer the body.
- An instrumentation interceptor may finish before the body is consumed.

Decide whether you want one span for the whole logical operation or one span per network attempt. If retries produce multiple attempts, each attempt may warrant its own span per client semantics, with a parent span representing the overall operation.

## 7. Spring AOP as a Selective Pointcut

Spring AOP can instrument methods marked with an annotation or matched by a pointcut. This is useful when measuring a group of business methods following a clear convention without editing every call site.

Annotation example:

~~~java
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
public @interface TracedOperation {
    String value();
}
~~~

Illustrative synchronous advice:

~~~java
@Aspect
@Component
public class TracingAspect {
    private final Tracer tracer;

    public TracingAspect(Tracer tracer) {
        this.tracer = tracer;
    }

    @Around("@annotation(tracedOperation)")
    public Object trace(
            ProceedingJoinPoint joinPoint,
            TracedOperation tracedOperation) throws Throwable {
        Span span = tracer.spanBuilder(tracedOperation.value()).startSpan();

        try (Scope scope = span.makeCurrent()) {
            return joinPoint.proceed();
        } catch (Throwable error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            span.end();
        }
    }
}
~~~

This example is for synchronous methods. For methods returning `CompletableFuture`, `Publisher`, or streams, advice must not end the span immediately when the method returns the async handle. You must hook completion lifecycle or use an integration supporting that return type.

### 7.1. Proxy Limitations

Spring AOP is usually proxy-based. Some cases bypass the proxy:

- Self-invocation: one method inside the same object calling another method directly.
- `private` methods or methods that cannot be overridden under the proxy mechanism.
- Constructor calls or code running before the bean is proxied.
- Objects instantiated manually outside the Spring container.

Verify in tests that methods are actually intercepted. Never assume an annotation automatically instruments every call appearing in source code.

## 8. Choosing Span Kind and Span Name

Span kind describes the operation's role in a trace:

| Span kind | When Appropriate |
|---|---|
| `INTERNAL` | Internal work within the process |
| `CLIENT` | Outbound call to another system or service |
| `SERVER` | Receiving and handling an external request |
| `PRODUCER` | Creating or sending a message |
| `CONSUMER` | Receiving or processing a message |

Do not pick `CLIENT` simply because you are calling a library method. If the method performs local computation, `INTERNAL` fits better. If a wrapper surrounds an HTTP client call, `CLIENT` is usually appropriate when automatic instrumentation is not already handling it.

Span names should be stable and describe the operation:

- `catalog.find`
- `inventory.reserve`
- `cache.lookup`
- `orders.publish`

Avoid names containing dynamic data like `catalog.find.12345` or URLs with user IDs. Dynamic identifiers must not inflate span name cardinality.

## 9. Context and Parent-Child Relationships

When a wrapper or interceptor is invoked within a request that already has an active span, `startSpan()` typically takes the current Context as its default parent. After creating the span, call `makeCurrent()` within a Scope so downstream calls continue using the new span's Context.

~~~text
HTTP server span
      |
      v
order.load span
      |
      v
catalog.find span
      |
      v
HTTP client instrumentation
~~~

If the library runs work on an executor or callback, Context does not necessarily transfer across threads automatically. Capture Context at submission time and activate it inside the task. Otherwise, child spans may become root spans or attach to an unrelated worker thread's Context.

Never store a request's Context in a static variable. Every request and every task must have its own Context. Use try-with-resources to close the Scope and restore the previous Context.

## 10. Instrumenting Asynchronous Calls

For APIs returning `CompletableFuture`, the span must stay open until the Future completes. Ending the span right after the delegate returns the Future measures only task submission time, not execution time.

Example wrapper for an async API:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.concurrent.CompletableFuture;

public CompletableFuture<CatalogItem> findAsync(String itemId) {
    Context parentContext = Context.current();
    Span span = tracer.spanBuilder("catalog.find")
        .setParent(parentContext)
        .setSpanKind(SpanKind.CLIENT)
        .startSpan();

    Context spanContext = parentContext.with(span);
    CompletableFuture<CatalogItem> operation;

    try (Scope scope = spanContext.makeCurrent()) {
        operation = delegate.findAsync(itemId);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        span.end();
        throw exception;
    }

    return operation.whenComplete((result, error) -> {
        try (Scope scope = spanContext.makeCurrent()) {
            if (error != null) {
                span.recordException(error);
                span.setStatus(StatusCode.ERROR);
            }
        } finally {
            span.end();
        }
    });
}
~~~

This snippet is illustrative and must be adapted to the delegate's actual contract. If the Future supports cancellation, the completion callback typically receives an exceptional/cancelled state; verify that every terminal path ends the span exactly once. For callback or stream APIs, use corresponding mechanisms to end the span on complete, error, or cancel.

Do not keep a Scope open while waiting for a Future. Scope should only wrap task submission or active callback execution; Context is captured and activated separately at each thread boundary.

## 11. Instrumentation Must Not Alter Business Behavior

Instrumentation is an observational add-on. It must preserve the library's outcomes and behavior:

- Do not swallow exceptions so traces look error-free.
- Do not alter return values or callback ordering.
- Do not invoke the delegate an extra time.
- Do not alter retries or timeouts.
- Do not hold business locks longer.
- Do not block threads waiting for telemetry export.
- Do not let telemetry errors fail requests.

The Span API typically permits recording telemetry on non-recording spans without failing. If preparing attributes is expensive, check `span.isRecording()` before computing them. Never use `isRecording()` as a condition for validation, authorization, or business processing.

Only mark `ERROR` when the operation described by the span actually fails according to its semantics. A business outcome such as "item not found" may be a normal result rather than an exception or `ERROR`. Do not set status `OK` on every successful span unless needed; the default `UNSET` status is usually sufficient.

## 12. Avoiding Duplicate Instrumentation with the Java Agent

The Java agent may already instrument the HTTP client, JDBC, gRPC, messaging client, or framework your wrapper targets. If both the agent and your wrapper create spans for the same operation, traces may show two equivalent client spans.

Before adding instrumentation:

1. Check if the library and version are on the agent's supported list.
2. Send a sample request and inspect the current trace.
3. Identify which spans are already created automatically and what boundaries they cover.
4. If additional business context is needed, consider creating an `INTERNAL` span at the business layer rather than recreating an identical `CLIENT` span.
5. If replacing automatic instrumentation, configure disabling the specific instrumentation before adding a wrapper.
6. Inspect traces after changes to confirm no duplicate spans remain.

Do not disable instrumentation globally just to resolve one duplicate span. Disable the exact conflicting instrumentation or pick a distinct, meaningful boundary.

## 13. Choosing an Extension Point by Scenario

| Scenario | Option to Consider First | Reason |
|---|---|---|
| Library has complete listeners for start/complete/error | Extension point | Clear lifecycle with minimal call changes |
| Application injects a client interface via DI | Wrapper/decorator | Wraps the exact dependency and is easy to test |
| Many requests go through a shared HTTP client pipeline | Interceptor | Applies consistently across the entire pipeline |
| Multiple business methods share an annotation | Spring AOP | Avoids repeating instrumentation in every method |
| Library is already instrumented by Java agent | Use existing instrumentation | Avoids duplicate spans |
| API returns a Future or stream | Lifecycle hook or async wrapper | Must end span at the true terminal moment |
| Method call sites are not controlled | Interceptor or global extension point | Can observe from the shared pipeline if supported |

The final choice should be driven by the real lifecycle, not merely the fewest lines of code.

## 14. Testing Instrumentation

Tests must verify both telemetry output and the library's original behavior.

Recommended test cases:

1. Successful call creates the expected span with correct name and kind.
2. Span has the right parent and trace ID linked to the caller.
3. Attributes follow semantic conventions and contain no sensitive data.
4. Delegate is invoked exactly once.
5. Return values and exceptions are preserved intact.
6. Failures creating spans or recording attributes do not alter business outcomes.
7. With Futures, the span only ends when the task completes, fails, or is cancelled.
8. With callbacks/streams, every terminal path ends the span exactly once.
9. Context is restored after Scope closes and does not leak to subsequent requests on a thread pool.
10. No duplicate spans are produced alongside the Java agent or existing instrumentation.
11. Instrumentation adds no I/O, blocking, or long locks to the request path.

You can use `InMemorySpanExporter` or a test exporter compatible with your OpenTelemetry SDK version to inspect finished spans. For async APIs, check state both before and after Future completion.

## 15. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Trace has two spans for one HTTP call | Java agent and interceptor both instrument it | Inspect existing instrumentation and disable the duplicate |
| Span is too short relative to the work | Wrapper ends when Future is constructed | End at completion/error/cancel |
| Child span becomes root | Context was not propagated across executor | Capture and activate Context on the worker |
| Request Contexts mix together | Using a shared Span/Context variable | Store state per individual operation |
| Span never ends on error | Missing `finally` or terminal callback | Ensure `end()` on every termination path |
| Span ends twice | Multiple terminal callbacks both trigger | Guard so only one terminal transition runs |
| Wrapper changes exceptions | Swallows or wraps original exception | Record telemetry and rethrow exact error |
| Interceptor misses body read time | Span ends when response headers return | Wrap body lifecycle or instrument deserialization layer |
| AOP misses self-invocation | Call bypasses the proxy | Change boundary or use an appropriate mechanism |
| High-cardinality metrics/traces | Dynamic IDs in names or attributes | Standardize names and bound attributes |

## 16. Selection and Implementation Process

A practical workflow:

1. Identify the operation to observe and its true completion point.
2. Check the Java agent or existing integrations.
3. Look for an official library extension point.
4. If no suitable hook exists, evaluate a wrapper around the injected interface.
5. If operations flow through a shared pipeline, evaluate an interceptor/filter.
6. Use AOP only when pointcuts are well-scoped and proxies cover call sites.
7. Pick span kind, span name, and attributes per semantic conventions.
8. Design Context handling for synchronous and asynchronous paths.
9. Preserve exceptions, cancellation, retries, return values, and resources.
10. Test traces, lifecycle, performance, and edge cases.

## 17. Principles for Java/Spring Boot

Instrument at a boundary that fully captures a complete operation. If the library offers stable lifecycle hooks, use extension points. If the application controls a client interface, wrappers/decorators are usually easy to control and test. If multiple calls traverse a shared pipeline, an interceptor can be a logical central spot. Spring AOP fits groups of methods with clear conventions, provided proxy limitations and async APIs are accounted for.

In all cases, preserve library semantics, keep Context isolated per operation, end spans according to lifecycle, and check existing instrumentation to avoid duplicate spans. With the Java agent, prefer letting the agent instrument supported libraries; add business spans at an appropriate layer when you need context automatic instrumentation cannot supply.

## References

- [OpenTelemetry Java instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/)
- [OpenTelemetry Java API — Tracing](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry Trace API specification](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
- [Spring AOP reference](https://docs.spring.io/spring-framework/reference/core/aop.html)

## Conclusion

Extension points, wrappers, and interceptors are different ways to place instrumentation at library boundaries. Extension points fit when libraries offer complete lifecycle hooks; wrappers fit application-controlled interfaces; interceptors fit shared pipelines; AOP helps with groups of methods sharing clear conventions. Choices must reflect true operation duration, preserve original behavior, carry Context across async boundaries, and avoid duplicating the Java agent. When both traces and library contracts are tested, instrumentation delivers useful context without altering application behavior.
