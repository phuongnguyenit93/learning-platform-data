# Parent–Child Relationships and When Span Links Are Needed

A trace is often visualized as a tree of spans: a request enters the Order Service, runs business steps, queries a database, and then calls the Payment Service. A **parent–child** relationship shows within which operation's context another operation was executed. However, not every causal relationship is a nested relationship. A background task can be initiated by a request but execute after the request finishes; a consumer can process a batch of messages arriving from multiple different traces. In such scenarios, forcing every relationship into a single parent–child tree distorts the trace structure.

OpenTelemetry provides **span links** so a span can reference one or more other spans without turning them into its parent. Parent–child describes the hierarchical relationship of an execution flow; links express associations or origins between more independent activities. Designing both relationship types properly helps traces represent synchronous, asynchronous, and batch processing flows in Java/Spring Boot applications.

## 1. Parent–Child Represents Hierarchical Execution Flow

Each span has at most one parent. A span with no parent is a trace root span. When a span is created in a current context containing a valid span, the new span normally inherits the current span's `SpanContext` as its parent.

Example of an order creation request:

```mermaid
flowchart TD
    A[SERVER: POST /orders] --> B[INTERNAL: order.validate]
    B --> C[INTERNAL: order.calculate_total]
    B --> D[CLIENT: payment.authorize]
    D --> E[SERVER: Payment Service]
    B --> F[CLIENT: inventory.reserve]
    F --> G[SERVER: Inventory Service]
```

In this example, the HTTP request is the root span at the Order Service. Business steps are child spans. When Order Service calls Payment Service, the caller's `CLIENT` span propagates context over HTTP; Payment Service's `SERVER` span uses the extracted context as its remote parent. The spans share the same trace ID but have distinct span IDs.

Parent–child is appropriate when the child operation is part of the parent activity and grouping them in the same trace accurately expresses business meaning. Common examples:

- An HTTP server span containing controller and service processing steps.
- A business span creating child spans for important sub-operations.
- A client span representing an HTTP or RPC call; the receiving server span continues the propagated context.
- A consumer span processing a single message and continuing that message's context when the processing model fits.

Parent–child relationships do not require components to reside in the same class or the same process. Context can be propagated over the network and extracted in another service. What matters is that the parent context represents the activity that actually initiates or wraps the new operation.

## 2. Context Determines a New Span's Parent

In OpenTelemetry Java, `Context.current()` returns the current execution thread's context. `Span.makeCurrent()` places the span into the current context within a scope; when the `Scope` closes, the previous context is restored. If `startSpan()` is called without specifying a parent, the SDK uses the current context as the parent context.

```java
Span parent = tracer.spanBuilder("order.process")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("order.validate")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope childScope = child.makeCurrent()) {
        validateOrder(order);
    } finally {
        child.end();
    }
} finally {
    parent.end();
}
```

`order.validate` becomes a child span because it is created while `parent` is the current span. The scope allows instrumentation invoked inside `validateOrder()` to see the right context. Both spans are ended in `finally` blocks to avoid leaving spans open on exceptions.

### Specifying a Parent Explicitly

`SpanBuilder.setParent(Context)` lets you select a specific parent context. This is useful when context is saved and passed to a callback or asynchronous task:

```java
Context requestContext = Context.current();

executor.execute(requestContext.wrap(() -> {
    Span taskSpan = tracer.spanBuilder("order.generate_invoice")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = taskSpan.makeCurrent()) {
        generateInvoice(orderId);
    } finally {
        taskSpan.end();
    }
}));
```

`Context.wrap()` wraps the task so the captured context is restored when the task runs. Thus, spans created inside the task can continue the request's trace. If an executor, framework, or instrumentation already provides context propagation, use that mechanism rather than wrapping multiple times.

### Starting an Independent Trace

If an operation genuinely does not belong to the current trace, you can create a parentless span using `setNoParent()`:

```java
Span scheduledSpan = tracer.spanBuilder("inventory.reconcile")
    .setNoParent()
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();
```

This is the right choice for independent periodic jobs. Do not use `setNoParent()` to work around lost context symptoms in normal requests; doing so creates a new trace and hides propagation bugs.

## 3. Remote Parents in Cross-Service Communication

When Order Service calls Payment Service, the parent of Payment Service's server span lives in another process. It is propagated as a `SpanContext` via protocol metadata, typically W3C Trace Context in the `traceparent` header, optionally accompanied by `tracestate`.

The receiving-side flow includes:

1. Reading trace metadata from the request or message.
2. Using a propagator to extract metadata into a `Context`.
3. Creating a new processing span with the extracted context as its parent.
4. Making the new span current within the processing scope if child operations need to inherit it.

With Spring MVC, HTTP server instrumentation usually handles extracting context and creating the server span automatically. With HTTP clients, the corresponding instrumentation injects context into outbound requests. Avoid reimplementing this logic if the agent or framework already instruments the library properly.

When integrating a custom transport, extract context manually:

```java
Context extracted = openTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(Context.root(), headers, headerGetter);

Span serverSpan = tracer.spanBuilder("message.handle")
    .setParent(extracted)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    handleMessage(message);
} finally {
    serverSpan.end();
}
```

`headers` and `headerGetter` depend on the actual transport; the snippet is an API illustration skeleton. In messaging systems, clearly determine whether a message has one source context or multiple source contexts to choose between a parent or links. If the extracted context is invalid, establish a handling policy such as starting a new root span and recording appropriate diagnostic info.

## 4. What Are Span Links?

A **span link** references the `SpanContext` of another span. A link contains trace/span identification and may include attributes describing the relationship. It does not make the referenced span a parent, does not change the current span's trace ID, and does not place the two spans into the same parent–child tree.

One span can have multiple links. This matters when an operation is triggered by multiple sources, such as a consumer processing a batch of multiple messages or a task aggregating data from multiple requests.

```mermaid
flowchart TD
    A[Producer span - Trace A] -. link .-> C[Batch consumer span - Trace C]
    B[Producer span - Trace B] -. link .-> C
    D[Producer span - Trace D] -. link .-> C
```

In the diagram, the consumer span links to three producer spans. It has its own trace or another parent by design, while the links preserve the relationship to all input sources. Picking one message arbitrarily as the parent would fail to represent the remaining two sources equally in the hierarchy.

### Differences Between Parent and Link

| Aspect | Parent–child | Span link |
|---|---|---|
| Cardinality | At most one parent | Zero or more links |
| Meaning | Hierarchical/continuation relationship within a trace | Reference or origin relationship between activities |
| Trace ID | Child span usually shares parent's trace ID | Linked span may belong to a different trace |
| Effect on trace tree | Creates a parent–child branch | Does not create a parent–child branch |
| Typical scenarios | Request calling service, business step calling sub-step | Multi-message batch, independent task triggered by multiple sources |

A link is not a lightweight child span. Nor is it an event. An event records something occurring during the lifecycle of the current span itself; a link references the context of another span.

## 5. Creating Spans with Links Using SpanBuilder

In OpenTelemetry Java, links are declared on `SpanBuilder` before calling `startSpan()`. You can add a link with just a `SpanContext`, or include attributes describing the relationship:

```java
Span span = tracer.spanBuilder("report.aggregate")
    .setNoParent()
    .setSpanKind(SpanKind.INTERNAL)
    .addLink(sourceSpanContext)
    .startSpan();
```

With multiple sources:

```java
SpanBuilder builder = tracer.spanBuilder("report.aggregate")
    .setNoParent()
    .setSpanKind(SpanKind.INTERNAL);

for (SpanContext source : sourceContexts) {
    if (source.isValid()) {
        builder.addLink(source);
    }
}

Span aggregateSpan = builder.startSpan();
try (Scope scope = aggregateSpan.makeCurrent()) {
    aggregateReports();
} finally {
    aggregateSpan.end();
}
```

`sourceContexts` are `SpanContext` instances extracted from message metadata or saved from source activities. Validate contexts before adding links and bound the number of links according to operational needs, backend capabilities, and system data limits.

You can attach attributes to a link to describe the relationship, such as source type or message position in a batch:

```java
Attributes linkAttributes = Attributes.of(
    AttributeKey.stringKey("batch.source"), "kafka",
    AttributeKey.longKey("batch.position"), 12L);

Span aggregateSpan = tracer.spanBuilder("orders.batch_process")
    .setNoParent()
    .setSpanKind(SpanKind.CONSUMER)
    .addLink(sourceSpanContext, linkAttributes)
    .startSpan();
```

Link attributes should be concise and meaningful. Do not put message payloads, tokens, personal data, or large sets of IDs into link attributes. Use messaging semantic conventions when applicable and clearly defined business namespaces when custom attributes are needed.

## 6. Links in Batch Processing and Fan-In

A classic scenario is a consumer receiving multiple messages at once. Each message may have been published by a different request carrying its own `SpanContext`. The consumer creates only one span for the batch, so it cannot have multiple parents. Adding links to each message's context preserves relationships with all producers.

```mermaid
sequenceDiagram
    participant P1 as Order Service A
    participant P2 as Order Service B
    participant P3 as Order Service C
    participant Q as Message Broker
    participant W as Batch Worker
    P1->>Q: Publish message A + context A
    P2->>Q: Publish message B + context B
    P3->>Q: Publish message C + context C
    Q->>W: Deliver batch A, B, C
    Note over W: One CONSUMER span with links to A, B and C
```

Abbreviated code example:

```java
SpanBuilder builder = tracer.spanBuilder("orders.consume_batch")
    .setNoParent()
    .setSpanKind(SpanKind.CONSUMER)
    .setAttribute("messaging.system", "kafka")
    .setAttribute("messaging.operation.type", "process");

for (Message message : batch) {
    Context messageContext = propagator.extract(
        Context.root(), message.headers(), messageHeaderGetter);
    SpanContext source = Span.fromContext(messageContext).getSpanContext();
    if (source.isValid()) {
        builder.addLink(source);
    }
}

Span batchSpan = builder.startSpan();
try (Scope scope = batchSpan.makeCurrent()) {
    processBatch(batch);
} finally {
    batchSpan.end();
}
```

This illustrates collecting context from each message; `Message`, `headers()`, and `messageHeaderGetter` should be replaced with the APIs of the broker/client in use. If messaging instrumentation already creates spans and handles propagation, use the context data provided by the instrumentation rather than extracting redundantly.

Not every batch needs a single span. If each message is processed independently and requires individual error/latency visibility, you can create a span per message. If the worker performs a single collective operation across the entire batch, one batch consumer span with links to the source messages usually represents it more accurately.

## 7. Asynchronous Tasks and Background Jobs

Not every task launched by a request needs to be a child span. Examine the actual relationship:

- **Direct continuation:** the request spawns a task and the task is part of the request's result; propagating context so the task span is a child can be appropriate.
- **Decoupled lifecycle:** the request only submits a schedule request, while the task runs later with an independent lifecycle; a new root span linked to the initiating span preserves the origin relationship without stretching the request trace across background work.
- **Multiple sources:** an aggregation task triggered by multiple requests or events; use multiple links.

Example of a request scheduling a background processing task. At request time, save the initiating span's `SpanContext` alongside job metadata. When the worker executes, create a separate root span and add a link to the saved context:

```java
SpanContext schedulingContext = Span.current().getSpanContext();
jobStore.save(jobId, schedulingContext);

// In the worker when the job starts:
Span jobSpan = tracer.spanBuilder("invoice.generate")
    .setNoParent()
    .setSpanKind(SpanKind.INTERNAL)
    .addLink(schedulingContext)
    .startSpan();

try (Scope scope = jobSpan.makeCurrent()) {
    generateInvoice(jobId);
} finally {
    jobSpan.end();
}
```

In production implementations, `SpanContext` must be serialized into a compatible format for storage in a queue or database; do not store Java objects in memory if the worker runs in a different process. Only store trace ID, span ID, trace flags, and trace state as needed by the chosen propagation format. Protect this metadata as telemetry data and apply appropriate retention limits.

If the task truly needs to continue the same trace and the parent still makes sense, propagate context and create a child span. If the task is temporally independent or you need to bound request traces, a link is usually clearer. Do not choose links merely because async context propagation is inconvenient to configure; fix propagation if the business flow requires a parent relationship.

## 8. Fan-Out, Fan-In, and Distributed Workflows

In fan-out, one parent operation spawns multiple child tasks. If the tasks are direct execution steps of the parent operation, they can be child spans in the same trace. If each task is decoupled into an independent workflow or processed at another time, each can create its own trace and link back to the initiating span.

In fan-in, an aggregation operation receives results from multiple branches. A span can have only one parent and thus cannot represent all branches with a parent–child tree. Links let the aggregation span reference the completed spans across those different branches.

```mermaid
flowchart TD
    A[Request: build dashboard] --> B[Fetch sales]
    A --> C[Fetch inventory]
    A --> D[Fetch payments]
    B -. link .-> E[Aggregate dashboard]
    C -. link .-> E
    D -. link .-> E
```

If the three branches remain synchronous child tasks of the request, parent–child can be kept. If the dashboard is aggregated after separate workflows complete, the aggregation span can be a new root span linking to the three source results. The model should reflect lifecycles and business boundaries, not just code structure.

## 9. Sampling When Using Links

The sampler is invoked when a span starts. With head sampling, information available on `SpanBuilder` prior to `startSpan()` can be inspected by the sampler, including parent context, span kind, initial attributes, and links. Therefore, add links before starting if the sampling policy relies on them.

An important distinction: a link does not turn the referenced context into a parent. With a `ParentBased` sampler, the decision for a new span is determined by its parent context; links do not automatically cause a span to inherit the sampled flag from every linked span. If a span is created with `setNoParent()`, the root sampler applies. To sample based on link information, you need a custom sampler that inspects the passed links and must test that behavior.

Tail sampling in the Collector can evaluate traces after receiving multiple spans, but a linked span may belong to a different trace. Having a link does not guarantee the Collector automatically retains both the source trace and the target trace. If related traces must be retained together, design sampling policies and backend querying accordingly; do not assume a link creates a shared sampling unit.

## 10. Links Do Not Replace Context Propagation

Propagation carries context across process boundaries so a receiving service knows about prior activity. Parent–child is the typical outcome when the receiving service extracts context and creates a new span with that context. Links are reference relationships recorded inside the new span.

The two mechanisms solve two different needs:

| Need | Appropriate mechanism |
|---|---|
| Downstream service continues the same request | Inject/extract context and create span with extracted parent |
| Consumer processes a single message in a continuing flow | Propagate message context; choose parent per processing model |
| Consumer processes a batch from multiple traces | Extract each message context and add links to the sources |
| Background task runs independently but needs traceability to the scheduling request | Save source `SpanContext` and add a link to the task's root span |
| Multiple workflows contribute to one aggregation operation | Links to the source spans |

You cannot fix a broken trace over HTTP by manually adding links if the actual relationship is a synchronous call requiring a parent. Inspect `traceparent`, propagators, HTTP instrumentation, and the current context. Conversely, do not force a multi-source batch into a single parent–child trace just to avoid configuring links.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating a root span with `setNoParent()` inside a request that has context | Trace splits from the original request | Use current context or extracted parent |
| Picking an arbitrary message as the batch parent | Other source messages are not represented equally | Create a batch span and add links to producer contexts |
| Using links instead of propagation in synchronous HTTP | Trace lacks needed parent–child relationships | Fix inject/extract and client/server instrumentation |
| Creating a child span for a multi-hour task just to keep a link | Request trace becomes overly long or hard to read | Consider a separate root span with a link to the scheduling span |
| Adding links after the span has started | Initial links cannot be provided to the sampler via builder | Collect contexts and add links before `startSpan()` |
| Adding too many links or large attributes | Increases span size and storage cost | Bound sources, pick minimal metadata, and monitor size |
| Using links like events | Blurs internal milestones with relationships to other spans | Use span events for events inside a span; links for another `SpanContext` |
| Assuming links automatically propagate the sampled flag | Sampling and traceability behave unexpectedly | Understand parent-based sampling and test custom policies |

Another issue is holding `SpanContext` too long or storing it without an explicit format. When linking across time or processes, serialize context according to propagation standards and protect the stored data. Do not fabricate trace IDs to replace invalid contexts.

## 12. Process for Designing Span Relationships

When designing traces for a workflow, answer these questions in order:

1. Is the new operation genuinely part of a parent activity?
2. Does a single parent accurately represent the new operation?
3. Is current or remote context properly propagated and extracted?
4. Does the operation run synchronously, asynchronously, independently, or aggregate from multiple sources?
5. If there are multiple sources, which `SpanContext`s should links target?
6. Which links and attributes must be present before `startSpan()` for sampler evaluation?
7. Can the backend and sampling policy retain related traces as required for investigation?

After implementation, inspect traces in the backend using representative requests. Verify trace IDs and parent span IDs for synchronous spans; verify links point to the right source trace/span in async or batch workflows; check that spans are not duplicated by the Java Agent and manual instrumentation. For background jobs, confirm separate traces can trace back to the initiating request via links.

## 13. Design Principles

Use parent–child when an operation truly continues or falls within the scope of a parent activity and has one appropriate parent. Use links when you need to maintain references to one or more other activities without creating a hierarchical relationship, especially for batches, fan-in, and background tasks with independent lifecycles. Propagate context properly across HTTP, messaging, and thread boundaries; add links before starting the span; and choose sampling policies that account for the difference between parents and links.

Following these principles, traces in Java/Spring Boot applications can clearly depict synchronous request flows, asynchronous work, and multi-source aggregation workflows. Operators can both read the main execution tree and follow related links without distorting the trace structure.
