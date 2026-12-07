# ContextKey and custom contextual data

In a Java/Spring Boot application, a request passes through controllers, services, repositories, and supporting libraries. Multiple layers may need to share a small amount of metadata about the current execution, such as request classification or processing lane. Passing these values through numerous parameters can bloat method signatures, while using a custom `ThreadLocal` is error-prone when a request moves across executors or callbacks.

OpenTelemetry provides `Context` to carry data along with the execution flow and `ContextKey` to identify each custom value. Context is an immutable structure: adding a value creates a new Context without modifying the old Context. `makeCurrent()` sets that Context as the current context within a scope managed by `Scope`. This mechanism is well suited for small metadata that needs to be accessed across multiple layers within the same process.

## 1. What is Context?

`io.opentelemetry.context.Context` is a container holding values attached to the current execution flow. In OpenTelemetry, Context typically carries the active span and may carry additional data defined by the application or instrumentation.

There are two common ways to obtain a Context:

- `Context.current()` returns the Context active in the current execution flow.
- `Context.root()` returns the root Context, inheriting no values from the current context.

Context is not a map that can be mutated in place. Calling `context.with(key, value)` returns a new Context containing the new value. The original Context variable remains unchanged. This immutable design allows nested scopes to restore the previous context accurately.

```java
import io.opentelemetry.context.Context;

Context original = Context.current();
Context derived = original.with(RequestContextKeys.REQUEST_CLASS, "interactive");

// original remains unchanged; derived contains REQUEST_CLASS.
```

This snippet only creates a new Context; it does not make that Context current. For downstream layers to read it via `Context.current()`, you must call `makeCurrent()` and manage the Scope.

## 2. ContextKey identifies custom data

`ContextKey<T>` is a typed key used to read and write a value in Context. The type parameter `T` informs Java code of the expected value type, such as `String`, `Boolean`, or an immutable metadata class.

Declare a key once and reuse the same key for both writing and reading:

```java
import io.opentelemetry.context.ContextKey;

public final class RequestContextKeys {
    public static final ContextKey<String> REQUEST_CLASS =
            ContextKey.named("request-class");

    private RequestContextKeys() {}
}
```

`ContextKey.named(...)` creates a key. The name helps identify the key when reading code and debugging; it is not a mechanism for automatically sharing values across processes. Do not create a new key every time you need to read or write the same data. Keep the key in a shared constant so every component accesses the exact same slot in Context.

Setting and reading a value:

```java
import io.opentelemetry.context.Context;

Context enriched = Context.current()
        .with(RequestContextKeys.REQUEST_CLASS, "interactive");

String requestClass = enriched.get(RequestContextKeys.REQUEST_CLASS);
```

If the key is not present in Context, `get(key)` returns `null`. Reading code must handle missing values, such as using a default value or skipping optional logic. Avoid writing `null`; if data is absent, it is generally better to omit the key rather than treating null as a distinct state.

## 3. Making Context current with Scope

Context only becomes the active context after calling `makeCurrent()`. This method returns a `Scope`; when the Scope is closed, the previous Context is restored.

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context requestContext = Context.current()
        .with(RequestContextKeys.REQUEST_CLASS, "interactive");

try (Scope scope = requestContext.makeCurrent()) {
    String requestClass = Context.current()
            .get(RequestContextKeys.REQUEST_CLASS);
    handleRequest(requestClass);
}

// When leaving the block, Scope.close() restores the previous Context.
```

Try-with-resources ensures the Scope is closed even when `handleRequest` throws an exception. Do not store Scope in a field or shared variable; Scope belongs to the execution scope that opened it and must be closed within that scope.

### Nested Contexts

Each new Context can be derived from the current Context. When opening nested Scopes, closing the inner Scope restores the outer Scope's Context; closing the outer Scope restores the original Context.

```java
Context outer = Context.current()
        .with(RequestContextKeys.REQUEST_CLASS, "interactive");

try (Scope outerScope = outer.makeCurrent()) {
    Context inner = Context.current()
            .with(RequestContextKeys.REQUEST_CLASS, "background");

    try (Scope innerScope = inner.makeCurrent()) {
        // Context.current() has request-class = background.
        runBackgroundStep();
    }

    // Context.current() has request-class = interactive again.
    continueInteractiveFlow();
}
```

The value in the outer Context is not overwritten. The inner Context simply creates a new variant for the child scope. This is why you should not use a shared mutable map to modify metadata across layers.

## 4. Accessing Context across application layers

One layer can read metadata without adding parameters to every method. For example, a controller or filter sets the request classification, and a deeper service reads the value when needed:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public final class RequestClassifier {
    public void runAsInteractive(Runnable action) {
        Context context = Context.current()
                .with(RequestContextKeys.REQUEST_CLASS, "interactive");

        try (Scope scope = context.makeCurrent()) {
            action.run();
        }
    }
}

public final class PricingService {
    public void annotateCurrentSpan() {
        String requestClass = Context.current()
                .get(RequestContextKeys.REQUEST_CLASS);

        if (requestClass != null && Span.current().isRecording()) {
            Span.current().setAttribute("app.request.class", requestClass);
        }
    }
}
```

This example illustrates passing metadata through a synchronous call scope to enrich telemetry with context. In real-world design, do not put critical business decisions such as pricing, access permissions, or transaction state into Context just to avoid passing parameters. Context is better suited for auxiliary metadata for logging, tracing, operational classification, or processing options that are not a business source of truth.

If a value directly affects business correctness, prefer passing it explicitly via parameters or a typed request object. That makes dependencies visible, easy to test, and resilient when code is invoked outside a Context scope.

## 5. ContextKey is in-process only

`ContextKey` stores data in the current process's Context. Custom values are not automatically serialized into HTTP headers, gRPC metadata, or message headers. When a request travels from service A to service B, a custom ContextKey in A does not automatically appear in B's Context.

To propagate metadata across service boundaries, choose a propagation mechanism with a clear format and policy:

| Need | Appropriate mechanism | Scope |
|---|---|---|
| Carry the active span and trace ID over HTTP | W3C Trace Context propagator | Cross-process |
| Carry permitted key-value metadata across multiple services | W3C Baggage propagator | Cross-process, requires data control |
| Carry custom metadata used only across layers within one process | `ContextKey<T>` | In-process |
| Describe an operation in a trace | Span attributes | Recorded in telemetry when the span is recording |

If `request-class` needs to be transmitted to another service, you can use Baggage with an allowed key, configure the baggage propagator, and restrict allowed values. On the receiving service, the application can read baggage and then place a validated value into an internal ContextKey. Do not serialize the entire Context into headers yourself.

## 6. ContextKey does not automatically become a span attribute or log field

Context is a metadata container; it does not automatically write custom values onto spans, metrics, or logs. If a value needs to appear in a trace, instrumented code must read the value and set it as a span attribute intentionally:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Context;

String requestClass = Context.current()
        .get(RequestContextKeys.REQUEST_CLASS);

if (requestClass != null && Span.current().isRecording()) {
    Span.current().setAttribute("app.request.class", requestClass);
}
```

Similarly, a logging framework can be integrated to automatically inject trace ID and span ID into the log context, but it does not automatically know every custom ContextKey in the application. If you want to put a custom value into MDC or a log record, integrate it explicitly and clean up the value after processing to prevent leaking between requests.

Do not copy every Context value into spans or logs mechanically. Only emit fields that have a clear querying purpose, stable type and name, and are permitted by data policy.

## 7. Propagating Context across asynchronous tasks

The current Context is typically stored according to OpenTelemetry's ContextStorage mechanism; in common Java configurations, it is bound to the current thread. When a task moves to another thread via an executor, do not assume the new thread automatically has the submitting thread's Context.

You can capture Context and wrap the Runnable with `Context.wrap(...)`:

```java
import io.opentelemetry.context.Context;

Context taskContext = Context.current()
        .with(RequestContextKeys.REQUEST_CLASS, "background");

executor.execute(taskContext.wrap(() -> {
    String requestClass = Context.current()
            .get(RequestContextKeys.REQUEST_CLASS);
    processInBackground(requestClass);
}));
```

`Context.wrap(Runnable)` activates the captured Context while the Runnable runs and restores the executor thread's prior Context when the task finishes. Do not pass an open Scope from the submitting thread to the receiving thread. If you create a span for an asynchronous task, end the span when the work finishes and handle submission failures, task cancellation, or thrown exceptions.

With `CompletableFuture`, Spring `@Async`, Reactor, or reactive frameworks, use a context propagation integration compatible with the deployed version. Callbacks running on different threads must be wrapped or have context propagated by framework instrumentation. Do not store Context in a static variable shared across requests.

## 8. Which data should be placed in Context?

Context is appropriate for small, immutable, or safely shareable data that needs to be accessed across many layers without adding it to every method signature. For example:

- Request classification such as `interactive`, `batch`, or `scheduled`.
- Non-sensitive processing group IDs or cohorts for observability.
- Technical metadata used to select instrumentation branches or attach to log context.
- An internal correlation label validated for format and access permissions.

Avoid putting into Context:

- Large request/response objects, ORM entities, or mutable object graphs.
- Mutable data modified concurrently by multiple threads.
- Passwords, access tokens, session secrets, or payment data.
- Entire principals or authorization details used in place of authorization checks.
- Core business data that code readers need to see explicitly in parameters.

An immutable Context does not make the objects inside it immutable. If you store a mutable object and modify it after sharing the Context, callers holding the same reference can still see the changes. Prefer simple, immutable, small types; if a custom object is needed, use an immutable class with controlled fields.

## 9. ContextKey vs. plain ThreadLocal

`ThreadLocal` manages per-thread values directly, but the application must handle passing values across thread switches and cleaning up data when threads are reused. Forgetting `remove()` or failing to restore state can leave a previous request's data in a thread pool.

OpenTelemetry Context provides a unified model for setting and restoring context, along with task-wrapping APIs to propagate context across asynchronous boundaries. Instrumentation libraries can also integrate with this Context. Therefore, when data needs to travel with a trace or be consumed by observability libraries, use OpenTelemetry Context instead of creating a separate custom ThreadLocal.

Context does not replace all storage types. It is not a cache, session store, transaction manager, or cross-process shared data store. Use it only for execution-scoped metadata.

## 10. Testing ContextKey and Scope boundaries

Context behavior can be verified without needing a Collector or backend:

1. Create a new Context with a ContextKey and verify `get(key)` returns the expected value.
2. Verify the original Context is unchanged after calling `with`.
3. Open a Scope and verify `Context.current()` reads the new value.
4. Close the Scope and verify the previous Context is restored.
5. Test nested Scopes to verify the inner value restores to the outer value.
6. Wrap a Runnable with `Context.wrap` and verify the task sees the captured Context while the executor thread returns to its prior Context after completion.
7. Test the missing-key case and handle the returned `null` value safely.

In parallel tests, avoid mutating a shared ContextKey or using a mutable value shared across tests. The key can be a global constant, while Context and Scope should be created per execution.

## 11. Common mistakes

- **Calling `with` without `makeCurrent()`**: only creates a new Context; `Context.current()` downstream still returns the old context.
- **Creating a ContextKey on every read/write**: writer and reader may use different key instances. Declare a shared key and reuse it.
- **Not closing Scope**: context can leak into another request on a reused thread. Use try-with-resources.
- **Assuming ContextKey is sent over HTTP**: custom data stays in-process; use Baggage or a controlled application protocol when cross-service propagation is needed.
- **Assuming ContextKey automatically appears in spans/logs**: must explicitly copy values to attributes or log fields if needed.
- **Storing mutable or oversized objects**: increases risk of unintended data sharing and unpredictable mutations.
- **Using Context as a source of security/business decisions**: Context is execution-flow metadata, not a trust boundary or authoritative data store.
- **Forgetting to propagate context across executors**: tasks on other threads may lose metadata or the active span. Use `Context.wrap` or an appropriate integration.

## Implementation checklist

- [ ] Each custom value has a shared `ContextKey<T>` with a clear data type.
- [ ] Use `Context.with(key, value)` to create a new Context, without expecting it to mutate the old Context.
- [ ] Use `makeCurrent()` when downstream layers need to read via `Context.current()`.
- [ ] Close Scope with try-with-resources to restore the previous Context.
- [ ] Store only small, immutable, or safely shareable metadata.
- [ ] Do not put secrets, personal data, or core business state into Context.
- [ ] Use Baggage or a dedicated propagation mechanism when data must cross processes.
- [ ] Copy values into span attributes or log fields intentionally.
- [ ] Wrap asynchronous tasks so Context is activated and restored on the right thread.
- [ ] Test nested Contexts, missing keys, and executor thread reuse.

`ContextKey` lets components within the same process share metadata under a typed contract. `Context.with` creates a new Context instance, while `makeCurrent` and `Scope.close` manage the scope in which that Context is active. When data needs to be sent to another service, recorded in a trace, or included in logs, the application must select the corresponding mechanism explicitly. Keeping Context small, immutable, and properly scoped allows Java/Spring Boot instrumentation to maintain context without cluttering business logic.
