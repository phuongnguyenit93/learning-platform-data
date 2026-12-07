# Setting an Explicit Parent and Starting a New Trace with setNoParent

In OpenTelemetry, parent-child relationships determine which trace a span belongs to and where it sits in the processing tree. When a new span is created, OpenTelemetry Java usually takes the parent from the current Context. This is convenient in synchronous processing flows, but it may not fit when code runs asynchronously, when continuing a previously saved Context, or when starting an independent trace.

The Tracing API provides two important choices:

- **setParent(Context)** explicitly specifies the Context containing the parent span for the new span.
- **setNoParent()** instructs the new span not to inherit a parent from the current Context, making the span the root of a new trace.

Choosing the right option helps control trace boundaries, maintain accurate causal relationships, and avoid accidentally connecting independent operations into the same trace. This lesson focuses on the OpenTelemetry Java Tracing API in Java/Spring Boot applications, covering Context, parent span, remote parent, new traces, links, and verification.

## Parent and Context in the tracing model

A trace represents the journey of a request or job. A trace usually consists of multiple spans in a parent-child hierarchy. Each span has a SpanContext containing identifying information and control flags:

- **Trace ID:** identifies the trace the span belongs to.
- **Span ID:** unique identifier of the span.
- **Trace flags:** flags such as sampled, indicating the sampling decision propagated in the context.
- **Trace state:** optional state data propagated alongside trace context in W3C format or the corresponding propagator.

A parent span is the span that directly spawns a child span. The child span keeps the same Trace ID as the parent and stores the parent's Span ID as its parent span ID. When a new span has no valid parent, it becomes a root span and starts a new trace with a new Trace ID.

Context is where the current Span and other contextual values are carried across application calls. Context in OpenTelemetry Java is immutable: setting a new value creates a new Context rather than mutating the old one. Activating a Span with makeCurrent() places that Span into the current Context within a Scope; closing Scope restores the previous Context.

~~~mermaid
flowchart TD
    A["Trace A"] --> B["Parent span"]
    B --> C["Child span 1"]
    B --> D["Child span 2"]
    D --> E["Child span 2.1"]
    F["New Trace B"] --> G["Independent root span"]
~~~

Two separate traces can be related in business logic without sharing a Trace ID. When you need to represent causal relationships across traces, use span links instead of assigning an artificial parent.

## Default parent: taking from the current Context

If neither setParent() nor setNoParent() is called, SpanBuilder uses the current Context to find a parent. This default behavior enables nested instrumentation to build a span tree automatically:

~~~java
Tracer tracer = openTelemetry.getTracer("com.example.orders");

Span requestSpan = tracer.spanBuilder("process-order").startSpan();
try (Scope scope = requestSpan.makeCurrent()) {
    // This span automatically takes requestSpan as its parent.
    Span inventorySpan = tracer.spanBuilder("reserve-inventory").startSpan();
    try (Scope childScope = inventorySpan.makeCurrent()) {
        reserveInventory();
    } finally {
        inventorySpan.end();
    }
} finally {
    requestSpan.end();
}
~~~

When requestSpan is made current via makeCurrent(), the next spanBuilder call sees requestSpan in Context.current(). Therefore inventorySpan becomes a child span without manually passing the parent.

The default behavior is appropriate when:

- Processing code runs in the same thread or execution context with properly managed Scopes.
- Framework instrumentation has already activated a server span before invoking business code.
- Child code is called within a Context where the parent has been made current.

However, if Context is not propagated across an asynchronous boundary, the new span may fail to find the expected parent or pick up the wrong current Context. In that case, capture the Context at the start of the work and use setParent(context) when creating the span later.

## Setting an explicit parent with setParent(Context)

setParent(Context) allows specifying the Context the new span should inherit from, independent of whichever Context is current at startSpan() time. This is useful when an operation executes elsewhere in the program, after a queue, callback, or executor, yet still needs to link back to the span that initiated the work.

Example of creating a child span from a saved Context:

~~~java
Tracer tracer = openTelemetry.getTracer("com.example.orders");

Span parent = tracer.spanBuilder("process-order").startSpan();
Context parentContext = parent.storeInContext(Context.root());

// At a later processing step, the current Context may have changed.
try {
    Span child = tracer.spanBuilder("write-order-audit")
        .setParent(parentContext)
        .startSpan();
    try {
        writeAuditRecord();
    } finally {
        child.end();
    }
} finally {
    parent.end();
}
~~~

The example uses storeInContext() to create a Context containing the parent without altering Context.current(). The parent is ended after the child work finishes, ensuring the timeline accurately reflects the operation's lifecycle. If business design requires the parent to end before the child begins, SpanContext can still serve as parent, though the timeline may show the parent ending earlier than the child; consider how the backend renders this relationship.

If you want a child span to both serve as parent for subsequent spans and provide Context for inner code, activate that span:

~~~java
Span child = tracer.spanBuilder("reserve-inventory")
    .setParent(parentContext)
    .startSpan();
try (Scope scope = child.makeCurrent()) {
    callInventoryService();
} finally {
    child.end();
}
~~~

setParent() accepts a Context, not a Span directly. If you have a parent Span and want a Context holding it, use span.storeInContext(context) or activate the span and read Context.current(). The second approach is often easier to read in synchronous blocks; the first is useful when constructing an explicit Context without changing the current Context.

Crucially, the passed Context must contain the SpanContext of the desired parent. Passing Context.root() or a Context without a valid span results in the new span having no valid parent and becoming a root per SDK behavior.

## Starting an independent new trace with setNoParent()

In some situations, new work is business-related to the current request but should not belong to the same trace. Examples:

- A background aggregation task running after the request has completed.
- A batch job processing multiple records from different traces.
- A workflow triggered by multiple independent events.
- A verification or compensation operation that needs to be observed as its own unit of work.

If spanBuilder is called while the current Context still holds a span, the new span defaults to becoming a child of that span. Use setNoParent() to intentionally start a new trace:

~~~java
Span reconciliationSpan = tracer.spanBuilder("nightly-reconciliation")
    .setNoParent()
    .startSpan();

try (Scope scope = reconciliationSpan.makeCurrent()) {
    reconcilePendingOrders();
} finally {
    reconciliationSpan.end();
}
~~~

Even inside a request with an active span, setNoParent() instructs creation of an independent root span. The root span receives a new Trace ID and does not inherit parent span ID, trace flags, or trace state from the current Context. The sampler evaluates this span under the root span policy rather than making a parent-based decision from the old trace's parent.

setNoParent() does not disable tracing, skip exporting, or bypass sampling. It only changes the parent relationship of the new span. The root span is still evaluated by the sampler, recorded if sampled, and sent by the exporter per SDK configuration.

## Comparing setParent() and setNoParent()

| Span creation approach | Parent used | Trace ID | When to use |
|---|---|---|---|
| No parent method called | Span in current Context if present | Follows current trace; creates new trace if no valid parent | Normal nested processing flows |
| setParent(context) | Span in the specified Context | Inherits Trace ID of valid parent | Connecting a span back to a saved parent or Context passed across boundaries |
| setNoParent() | No parent | Generates a new Trace ID | Starting an independent trace, unrelated to current Context |

Do not call setParent() and then setNoParent() on the same SpanBuilder as a fallback pattern. Choose one clear parent strategy per span to avoid hard-to-read code and call-order dependencies. If an explicit parent is needed, provide a Context with the parent; if an independent root is needed, call setNoParent().

## Continuing a trace from Context extracted over the network

In distributed systems, the parent may originate from another service. A Propagator reads trace context from protocol headers or carriers and builds a Context holding the remote SpanContext. When manually creating a server span, pass the extracted Context into setParent():

~~~java
Context extractedContext = openTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(Context.root(), requestHeaders, getter);

Span serverSpan = tracer.spanBuilder("GET /orders")
    .setParent(extractedContext)
    .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    handleOrdersRequest();
} finally {
    serverSpan.end();
}
~~~

In the example, requestHeaders is the carrier holding context headers, and getter is the TextMapGetter matching the carrier type. For HTTP, W3C Trace Context typically uses traceparent and tracestate headers. Extraction must use the propagator configured on the running OpenTelemetry instance.

If using the Spring Boot starter or Java Agent that automatically instruments the server framework, instrumentation typically already extracts context and creates the server span. In that case, business code should simply create child spans from the current Context; avoid manually creating a second server span for the same request unintentionally. If writing custom instrumentation for a server or custom protocol, ensure only one component is responsible for creating the boundary span and extracting context.

Do not use setNoParent() for a server span just because you do not want to inherit an unverified Context. Doing so breaks cross-service traces. First check whether headers are propagated, whether the propagator reads the carrier properly, and whether the extracted Context has a valid SpanContext.

## Using links when new work has multiple causes

Parent-child represents a tree relationship: a span has at most one parent. However, a batch or workflow can be triggered by multiple messages, requests, or different traces. You should not arbitrarily pick one span as the parent if all causes matter.

You can create a new root span using setNoParent() and add links to the SpanContexts that triggered the work:

~~~java
SpanContext firstMessageContext = firstMessageSpan.getSpanContext();
SpanContext secondMessageContext = secondMessageSpan.getSpanContext();

Span batchSpan = tracer.spanBuilder("process-message-batch")
    .setNoParent()
    .addLink(firstMessageContext)
    .addLink(secondMessageContext)
    .startSpan();

try (Scope scope = batchSpan.makeCurrent()) {
    processBatch();
} finally {
    batchSpan.end();
}
~~~

Span links express relationships to other spans without turning them into parents. The batch span belongs to a new trace; the links preserve references to the source traces. This works well when an operation has multiple causes or when relationships cannot be represented by a single parent-child tree.

Links do not replace Context propagation. If an HTTP request simply continues one parent trace, use the extracted Context and setParent(). If a batch consolidates multiple independent messages, create a root span and use links to retain source relationships.

## How does parent affect sampling?

The sampler decides whether a span is recorded and exported. With a parent-based sampler, a child span's sampling decision typically follows the parent's sampled flag. When calling setParent(context) with a valid parent, the new span continues the parent trace's sampling decision per the parent-based configuration.

When calling setNoParent(), the new span does not inherit the sampling decision of the current Context. The sampler treats it as a root span, typically applying the configured root sampler branch. This allows a background task to be sampled independently from the request that spawned it.

Do not use setNoParent() merely to try to increase the retention rate of traces. Creating a new root trace alters causal relationships and can break cross-service troubleshooting. Configure the sampler to match your observability goals; only split traces when business boundaries or processing models genuinely require it.

## Safe handling pattern with try/finally

Every started span must be ended exactly once, even when exceptions occur. When a span needs to serve as parent for child operations, open a Scope to place the span in Context for the necessary scope:

~~~java
Span span = tracer.spanBuilder("calculate-shipping")
    .setParent(parentContext)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    calculateShipping();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

For an independent root span, replace setParent(parentContext) with setNoParent(). Do not keep a Scope open longer than the processing scope because the current Context can leak into other work, especially in thread pools or asynchronous flows. Closing Scope restores the previous Context; end() finishes the span lifecycle.

If a task is handed off to an executor or callback, capture the Context at the point of work submission and pass it explicitly, or use the context propagation mechanism of the library/framework. Do not rely on a ThreadLocal automatically following a task to another thread.

## Testing parent relationships and independent traces

You can use InMemorySpanExporter in tests to verify trace IDs and parent span IDs without an external backend. Example checking a child span attached with an explicit parent:

~~~java
Span parent = tracer.spanBuilder("parent").startSpan();
Context parentContext = parent.storeInContext(Context.root());

Span child = tracer.spanBuilder("child")
    .setParent(parentContext)
    .startSpan();
child.end();
parent.end();

// Retrieve SpanData from the exporter to check:
// child.traceId == parent.traceId
// child.parentSpanId == parent.spanId
~~~

Checking an independent root span:

~~~java
Span active = tracer.spanBuilder("active-request").startSpan();
try (Scope scope = active.makeCurrent()) {
    Span independent = tracer.spanBuilder("background-task")
        .setNoParent()
        .startSpan();
    independent.end();
} finally {
    active.end();
}

// When inspecting SpanData:
// independent.traceId differs from active.traceId
// independent.parentSpanId is the invalid/root value
~~~

The test snippets describe the conditions to verify; the exact API methods to retrieve SpanData and configure the exporter depend on how the test SDK is set up. Beyond checking IDs, verify:

- The child span has the expected parent span ID and trace ID.
- The root span does not pick up an unintended parent from Context.current().
- Links contain the right source SpanContexts when using batches or multi-cause workflows.
- The span is ended even when the operation throws an exception.
- The old Context is restored after Scope closes.
- Sampling and the exporter work properly for both continued traces and new traces.

## Common pitfalls

| Symptom | Possible cause | Fix |
|---|---|---|
| Child span appears as root | Context not activated or not propagated across thread/executor | Capture Context and use setParent(context), or fix context propagation |
| New span mistakenly joins running request | SpanBuilder defaults to Context.current() | Use setParent(context) with right parent, or setNoParent() if a new trace is truly needed |
| Cross-service trace is broken | Calling setNoParent() at request ingress or failing to extract headers | Check propagator, carrier, and extracted Context |
| Background job lacks relation to originating request | Context lost when moving to executor or queue | Pass Context or SpanContext via job metadata |
| Batch span has one unrepresentative parent for remaining messages | Picking one message as parent despite multiple sources | Create root span with setNoParent() and addLink() to each source |
| Unexpected Trace ID | Passed Context lacks a valid SpanContext or root was intentionally created | Check parent context and SpanBuilder parent method |
| Long-lived spans or Context leaks | Scope not closed or span not ended | Use try-with-resources for Scope and finally for end() |

## Checklist when choosing a parent

- Determine whether the new span is a continuation of an existing trace or an independent piece of work.
- If continuing, identify the Context containing the parent span and use setParent(context) when explicit assignment is needed.
- If calling no parent method, confirm Context.current() holds the desired parent.
- If starting an independent trace, use setNoParent() to ignore the current Context.
- If there are multiple triggering sources, consider a new root span with links rather than an arbitrary parent.
- At service boundaries, extract W3C Trace Context or the matching propagator before manually creating a server span.
- Do not create duplicate server spans when the Java Agent or Spring Boot instrumentation already does so.
- Close Scope and end spans properly throughout the lifecycle, including on exceptions.
- Test Trace ID, Span ID, parent span ID, links, and sampling against actual span data.

setParent(Context) lets Java code explicitly specify which parent span an operation should attach to, which is especially useful when Context is stored or passed across asynchronous boundaries. setNoParent() creates a new root span and Trace ID, even when the current Context holds an active span. Use the default parent for normal nested flows, explicit parents for flows needing Context control, and independent roots for work with distinct boundaries. When multiple traces trigger a single task, links preserve causal relationships without forcing them into a single parent-child tree.
