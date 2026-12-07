# Context: an immutable set of values associated with a flow of work

In OpenTelemetry Java, Context is a set of contextual values attached to the work currently being executed. Context typically carries the current span, baggage, and information that cuts across multiple calls such as a request correlation ID. Thanks to Context, instrumentation at different layers can know which trace the current operation belongs to without needing to pass a Span through every method parameter.

Context has two characteristics that must be clearly understood. First, a Context object is immutable: adding or replacing a value creates a new Context rather than modifying the old Context. Second, an application can activate a Context within an execution scope using a Scope; when the Scope closes, the previous Context is restored. The combination of immutable data and controlled activation scopes makes Context suitable for nested processing and propagation across asynchronous tasks.

In a Java/Spring Boot application, understanding Context properly helps preserve parent spans across internal calls, avoid losing traces when switching threads, and distinguish in-process data from trace context propagated over the network. This lesson covers the structure of Context, ContextKey, current/root/with/get, Scope, how to propagate Context across executors, and key boundaries when integrating with Spring.

## What does Context store?

Context is a small container holding values accessed via typed keys. OpenTelemetry and instrumentation use it to carry the information needed across an execution flow, for example:

- The current span, so that a new span can inherit its parent by default and instrumentation calls continue the same trace.
- The current baggage, if the application has set baggage and the propagator supports propagating it.
- Custom application context values, such as a request correlation ID or non-sensitive workflow classification information.

Context is not a business data store, session store, or copy of the entire request. Only small values that remain stable within the processing scope and genuinely need to be accessed by other layers should be placed in it. Large data, mutable objects, business entities, or sensitive data should be passed through appropriate application mechanisms.

A Context can be pictured as a set of mappings from ContextKey to value:

~~~mermaid
flowchart TD
    A["Current Context"] --> B["Current Span"]
    A --> C["Baggage"]
    A --> D["Application ContextKey"]
    D --> E["Request correlation ID"]
    D --> F["Workflow information"]
~~~

Context carries multiple values simultaneously. Adding a custom value does not lose the current span if the new Context is derived from the current Context; conversely, creating from Context.root() intentionally starts from an empty Context and does not inherit previous values.

## Context is immutable

Methods such as with() do not modify an existing Context object. They return a new Context with the corresponding value added or replaced. The original Context remains unchanged:

~~~java
Context original = Context.current();
Context enriched = original.with(REQUEST_ID, "req-8421");

// original still does not have the new REQUEST_ID value.
// enriched contains REQUEST_ID = "req-8421".
~~~

Immutability provides several benefits:

- A Context can be retained for later use without worrying that another layer will directly mutate its data.
- Processing branches can derive their own Context from the same parent Context.
- When passing Context to an executor, the task receives a snapshot of the values at capture time.
- Nested Scopes can accurately restore the previous Context when a child scope ends.

Immutability applies to the mapping structure of Context, not automatically making the objects stored inside immutable. If a mutable object is stored and then modified elsewhere, Contexts holding references to that object can still observe the change. Therefore, prefer small, immutable values such as Strings, numbers, or identifiers.

## ContextKey: typed keys for context values

ContextKey identifies a kind of value in Context. Generic typed keys allow source code to retrieve the exact data type instead of casting from an untyped Map.

Example of declaring a shared key in an application:

~~~java
private static final ContextKey<String> REQUEST_ID =
    ContextKey.named("app.request_id");
~~~

You can then create a new Context and read the value back:

~~~java
Context context = Context.current()
    .with(REQUEST_ID, "req-8421");

String requestId = context.get(REQUEST_ID);
~~~

Declare ContextKey as a shared static constant for both writers and readers. Do not create a new key every time you need to access the same value; using the same key instance ensures components coordinate clearly and avoids confusion between keys with different purposes.

Name custom keys with an application namespace, such as app.request_id or app.tenant_tier. Do not use names that could collide with library conventions or internal keys. Values in Context are only for passing information within a process; if a value needs to leave the process, you must choose an appropriate propagation mechanism and data policy.

## Context.current(), Context.root(), with(), and get()

Commonly used APIs have distinct roles:

| API | Meaning | When to use |
|---|---|---|
| Context.current() | Retrieves the Context currently active on the current execution flow | Read the span or context values set by the calling layer |
| Context.root() | Retrieves the root Context, inheriting no values from the current Context | Intentionally start an independent context branch |
| context.with(key, value) | Creates a new Context with the value added or replaced | Attach a correlation ID or context value |
| context.get(key) | Reads a value by ContextKey | Retrieve a value placed into Context by a previous layer |
| context.makeCurrent() | Activates the Context and returns a Scope to restore the previous Context | Bound the duration for which a Context is in effect |

If no Context has been activated, Context.current() returns the root Context according to the active ContextStorage mechanism. When inside a Scope, Context.current() returns the Context activated by that Scope.

Example of creating a Context with a correlation ID and activating it within a processing scope:

~~~java
private static final ContextKey<String> REQUEST_ID =
    ContextKey.named("app.request_id");

public void handleRequest(String requestId) {
    Context requestContext = Context.current()
        .with(REQUEST_ID, requestId);

    try (Scope scope = requestContext.makeCurrent()) {
        processOrder();
        writeAuditLog();
    }
}
~~~

Within the Scope, called methods can obtain Context.current() and read REQUEST_ID without receiving requestId as a separate parameter. When the Scope closes, the previous Context is restored, even if processOrder() or writeAuditLog() throws an exception.

Do not use Context.root() arbitrarily in middleware or inside a request continuing a trace. Creating from root discards existing values, including the current span. Only use root when you genuinely want to start an independent context flow or when creating an initial Context for extracting data from a carrier.

## Scope and how long a Context remains active

Context is immutable data; Scope manages which Context is currently active within an execution scope. Calling makeCurrent() activates the Context and returns a Scope. Calling close() on the Scope restores the previously active Context.

~~~mermaid
sequenceDiagram
    participant A as Execution flow
    participant C as ContextStorage
    A->>C: Context.current() = Context A
    A->>C: Context B.makeCurrent()
    Note over A,C: Scope B is open
    A->>C: Context.current() = Context B
    A->>C: Scope B.close()
    A->>C: Context.current() = Context A
~~~

Always close Scope using try-with-resources:

~~~java
Context context = Context.current().with(REQUEST_ID, "req-8421");

try (Scope scope = context.makeCurrent()) {
    callInventoryService();
}
// The previous Context is restored here.
~~~

Do not keep a Scope open longer than necessary. Scope is typically backed by a ContextStorage bound to the current execution thread; leaving a Scope open across multiple tasks or closing it out of order can leak Context into other work. Try-with-resources ensures the Scope closes even on return or exception.

Contexts can be nested:

~~~java
try (Scope requestScope = requestContext.makeCurrent()) {
    processRequest();

    try (Scope childScope = childContext.makeCurrent()) {
        processChildOperation();
    }

    // The Context of requestScope is current again here.
}
~~~

When childScope closes, the Context of requestScope is restored. When requestScope closes, the Context that existed before requestScope is restored. Scopes must be closed in reverse order of opening.

## Context and the current Span

OpenTelemetry Java stores the current Span inside Context. When a span is activated via makeCurrent(), downstream instrumentation calls can obtain Span.current() or read the Span from Context.current(). When creating a new span without specifying an explicit parent, SpanBuilder uses the current Context to determine the parent.

Example:

~~~java
Span serverSpan = tracer.spanBuilder("handle-order").startSpan();
try (Scope scope = serverSpan.makeCurrent()) {
    Span current = Span.current();
    Span child = tracer.spanBuilder("load-customer").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        customerRepository.load();
    } finally {
        child.end();
    }
} finally {
    serverSpan.end();
}
~~~

Context is not SpanContext. SpanContext only holds trace/span identifiers and related flags; Context is a broader container that can hold a Span along with other values. When trace information needs to be propagated over HTTP or messaging, a propagator injects/extracts standardized fields such as traceparent, tracestate, and baggage. Do not serialize the entire Java Context to send over the network.

## Propagating Context across executors and thread pools

In Java, the default ContextStorage is typically ThreadLocal-based. Context.current() is therefore tied to the running thread. When submitting a Runnable to a thread pool, the receiving thread's ThreadLocal does not automatically carry the Context from the submitting thread.

Without Context propagation, a new span created inside the Runnable may become a root span or attach to a leftover Context on the receiving thread. Capture the Context where the task is created and wrap the Runnable with that Context:

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    Span child = tracer.spanBuilder("process-background-task").startSpan();
    try (Scope scope = child.makeCurrent()) {
        processBackgroundTask();
    } finally {
        child.end();
    }
}));
~~~

Context.wrap(Runnable) creates a Runnable wrapping the original task. When the task runs, the captured Context is activated during execution and restored when the task finishes, even if an exception occurs.

Context can be passed explicitly to a Callable in the same way:

~~~java
Context captured = Context.current();

Future<OrderResult> future = executor.submit(
    captured.wrap(() -> orderService.processInBackground())
);
~~~

The critical point is capturing at the right time. If the task needs to inherit the current request, call Context.current() and wrap the task before leaving the request's Context scope. If you wrap after the request Scope has closed, the captured Context may no longer contain the expected parent span.

Do not keep the request's Scope open waiting for the thread pool to finish. Pass a Context snapshot through the wrapper; the request Scope and task Scope are managed independently on their respective threads. When using a framework with instrumentation or its own context propagation mechanism, prefer the supported integration instead of wrapping multiple times manually.

## Context in CompletableFuture and callbacks

CompletableFuture may execute callbacks on the calling thread or on another thread pool depending on the method and future state. Do not assume callbacks always run on the thread that created the future.

Example of passing Context to an asynchronous task:

~~~java
Context captured = Context.current();

CompletableFuture<Void> result = CompletableFuture.runAsync(
    captured.wrap(() -> {
        Span span = tracer.spanBuilder("generate-invoice").startSpan();
        try (Scope scope = span.makeCurrent()) {
            invoiceService.generate();
        } finally {
            span.end();
        }
    }),
    executor
);
~~~

Context is captured before submitting the task. When the Runnable runs, the wrapper activates that Context, so the generate-invoice span can continue the trace active at capture time. If the task needs a new independent trace, configure the span's parent explicitly rather than accidentally inheriting Context.

For callbacks that cannot be wrapped directly, Context can be activated inside the callback:

~~~java
Context captured = Context.current();

future.whenComplete((value, error) -> {
    try (Scope scope = captured.makeCurrent()) {
        if (error != null) {
            recordFailure(error);
        } else {
            continueWorkflow(value);
        }
    }
});
~~~

The Scope closes immediately after the callback finishes and restores the previous Context on the callback thread. If the callback spawns another async task, capture Context within that callback's scope and propagate it intentionally.

## Context in Spring MVC and Spring WebFlux

With Spring MVC running on a servlet and thread-per-request model, the Java Agent or Spring Boot instrumentation can automatically create a server span, activate Context during request processing, and restore Context when the request completes. Business code typically only needs to create child spans or read Span.current() within the instrumented scope.

Spring WebFlux and reactive applications can switch processing across multiple threads. Reactor has its own Reactor Context; do not treat Reactor Context and OpenTelemetry Context as the same object. Appropriate instrumentation is responsible for bridging Context between reactive operators and ContextStorage at callback execution time. If you write custom operators or schedulers, verify the active context propagation mechanism and what the current integration supports.

Before wrapping every callback manually in a Spring application, determine whether the Java Agent, starter, or instrumentation already handles context propagation for the framework. Adding redundant Context propagation layers can make code harder to understand and cause incorrect activation scopes if wrappers are placed at the wrong time.

## In-process Context vs. cross-service propagation

Context is a Java object used within the current process. It does not travel automatically over HTTP, gRPC, Kafka, or a message broker. To continue a trace across services, OpenTelemetry uses a TextMapPropagator to inject the required information into a carrier on the sender side and extract it on the receiver side.

~~~mermaid
flowchart LR
    A["Context in service A"] --> B["Propagator inject"]
    B --> C["HTTP headers / message metadata"]
    C --> D["Propagator extract"]
    D --> E["New Context in service B"]
~~~

On the sending side, the propagator takes the SpanContext and configured data to write into the carrier, such as HTTP headers. On the receiving side, the propagator reads the carrier and creates a new Context containing the remote SpanContext. Service B activates the extracted Context and creates a server/consumer span continuing the trace.

Do not send the Java Context object itself over the network or persist it into a database for later restoration. If you need to store correlation information for a long-running task, store the supported propagation fields and comply with security policies; when processing resumes, extract them into a new Context using the propagator.

## Distinguishing Context and Baggage

Context is an in-process container; Baggage is a set of key-value pairs that can be propagated across service boundaries when the baggage propagator is configured. Baggage is typically stored inside Context but has its own API and rules.

| Concept | Purpose | Automatically propagated over the network? |
|---|---|---|
| Context | Carries the current span and in-process context values | No; requires a propagator for supported fields |
| SpanContext | Identifies trace/span, trace flags, and trace state | Can be injected/extracted via the Trace Context propagator |
| Baggage | Carries key-value pairs to propagate between services | Yes, if the baggage propagator is enabled and configured |
| Custom ContextKey | Accesses custom values in the application's Context | Not automatic; must be explicitly mapped to a carrier if propagation is truly needed |

Do not put secrets, access tokens, emails, phone numbers, or personal data into Baggage without a clear protection design. Baggage can travel through multiple services and appear in components outside the original scope. For correlation IDs, evaluate whether they are needed only in-process or across services; if cross-service propagation is needed, use appropriate headers/propagators and validate incoming data.

## Common mistakes when using Context

| Symptom | Possible cause | Resolution |
|---|---|---|
| Span in thread pool becomes a root | Receiving thread lacks the submitting thread's Context | Capture Context and use Context.wrap(Runnable/Callable) |
| Span attaches to a previous request | Scope was not closed or ContextStorage was misused | Use try-with-resources and check Scope closing order |
| Custom key value cannot be read | Writer and reader use different ContextKeys or Context was not activated | Use a shared static key and verify the current Context |
| New Context created but other code does not see the value | Called with() without activating the new Context or passing it | Call makeCurrent() in the appropriate scope or pass Context explicitly |
| Trace lost when calling another service | Confusing in-process Context with network propagation | Check propagator inject/extract and carrier |
| Context lost in WebFlux | Callback switches threads without working Reactor/OpenTelemetry context propagation | Check instrumentation and Reactor integration |
| Context contains stale data | Context captured at the wrong time or holding a mutable object reference | Capture at task creation time and prefer immutable values |

## Design principles for Context in Java/Spring Boot applications

- Use Context.current() to read the active Context in the execution scope.
- Use Context.with() to create a new Context instance; remember that with() does not activate that Context automatically.
- Use typed ContextKeys and declare shared keys once.
- Activate Context using makeCurrent() in short, clear Scopes and always close Scopes.
- Capture Context before submitting a Runnable/Callable to an executor or async callback.
- Do not keep a Scope open across threads, waiting periods, or unnecessarily across the request lifecycle.
- Do not use Context as a business data store or container for large/mutable objects.
- Distinguish Context, SpanContext, and Baggage.
- Use propagators to transmit trace context over HTTP or messaging; do not serialize Java Context.
- Check Spring MVC, WebFlux, Java Agent, or starter instrumentation before implementing context propagation manually.
- Avoid putting secrets and personal data into Context or Baggage.

Context enables layers in a Java/Spring Boot application to share information related to the same flow of work without passing every value through every call. Immutability enables safe snapshots; Scope determines which Context is active; Context.wrap propagates snapshots across asynchronous tasks. When crossing service boundaries, propagators transfer supported fields into a carrier and construct a new Context on the receiving side. Clearly distinguishing these three mechanisms keeps traces flowing along the right path, prevents Context leakage between requests, and keeps contextual data within its proper scope.
