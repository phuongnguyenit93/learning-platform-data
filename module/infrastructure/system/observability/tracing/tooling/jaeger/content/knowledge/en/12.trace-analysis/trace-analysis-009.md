# Tracking Span Links and Relationships Outside the Parent-Child Tree

## Objectives

In distributed tracing, parent-child relationships describe an operation executed within the scope of another operation. However, not all causal relationships fit neatly into a single parent-child tree. A message consumer might process multiple messages produced by different producers; a workflow might aggregate results from several independent requests; a background job might start after the originating request has already finished. In these scenarios, **span links** express relationships between spans without forcing them into the same tree.

OpenTelemetry lets a span hold multiple links to other `SpanContext`s. A link can point to a span in the same trace or a different trace. It expresses an association or causal relationship the application wants to preserve without changing the current span's Trace ID, Span ID, or Parent Span ID. Jaeger v2 ingests spans via OTLP, stores them, and queries them; analyzing links helps operators follow asynchronous workflows, fan-in, batch processing, and multi-input flows.

After this lesson, you will be able to:

- Distinguish parent-child relationships from span links.
- Identify when to use parent context and when to create a link.
- Model batch consumers, fan-in, and asynchronous jobs with links.
- Propagate SpanContext via message headers and create links in the OpenTelemetry SDK.
- Understand how links affect sampling and why links must be added before starting a span.
- Follow linked Trace IDs and analyze the data in Jaeger.
- Avoid assuming Jaeger automatically merges linked traces into a single trace.

## How Do Parent-Child and Span Link Differ?

Parent-child is a hierarchical span relationship. A child span shares the parent's Trace ID and carries a Parent Span ID pointing to the parent's Span ID. When rendered, these spans form a tree within a single trace.

A span link is a reference from the current span to another `SpanContext`. A link does not set the referenced span as parent. The current span retains its own parent context or can be a root span if created without a parent. Links therefore fit cases where you want to connect multiple independent activities without distorting timing structure or trace ownership.

| Aspect | Parent-child | Span link |
|---|---|---|
| Purpose | Represent hierarchical scope and execution containment | Represent association or causality between spans |
| Trace ID | Child inherits parent's Trace ID | Linked span may share or have a different Trace ID |
| Parent Span ID | Points to parent's Span ID | Does not modify the current span's Parent Span ID |
| Cardinality | A span has at most one direct parent | A span can have multiple links |
| Structure | Builds a span tree | Builds cross-references outside the tree |
| Typical scenario | Synchronous HTTP server calling HTTP client | Batch consumer processing messages from multiple producers |

For example, `checkout-service` receives an HTTP request and synchronously calls `inventory-service`. The client span calling inventory is normally a child of the checkout server span. That is parent-child because the downstream operation runs within the request's handling scope.

By contrast, a worker reads 100 messages from 100 separate requests and processes them in one batch. Making one consumer span a child of one arbitrary producer would falsely imply the remaining 99 messages belong to that same parent. A new root span holding 100 links to the producer message contexts accurately reflects the fan-in relationship.

## When Should You Use a Span Link?

### Batch Consumers and Fan-In

A consumer may pull multiple messages from a queue and process them together. Each message may originate in its own trace. The consumer span representing the batch can link to the contexts of all input messages.

```mermaid
flowchart TD
    P1[Producer A<br/>Trace A] -->|message A| Q[Message queue]
    P2[Producer B<br/>Trace B] -->|message B| Q
    P3[Producer C<br/>Trace C] -->|message C| Q
    Q --> W[Batch consumer span]
    W -. link .-> P1
    W -. link .-> P2
    W -. link .-> P3
    W --> R[Persist batch result]
```

The consumer span can be the root of the batch-processing trace and contain links to multiple producer contexts. Each link preserves the tie to a source message without picking a single producer as parent.

### Asynchronous Workflows

A request may enqueue work and immediately return a response. A worker processes the message later, potentially minutes or longer after the initial request. Making the worker span a direct child of the request span can create traces stretching over long intervals across processes or complicate trace lifecycles. Depending on semantics and timing, use parent propagation if the worker truly continues that operation; use a link if the worker starts an independent operation that still needs a reference back to the originating request.

### Fan-In from Multiple Sources

A workflow aggregates outputs from several services or events. The aggregator span can link to the source spans. Links capture many-to-many reference relationships that a parent-child tree cannot faithfully represent.

### Scheduled Jobs or Reprocessing

A scheduled job or replay job may relate to one or more traces that produced the input data. Creating a root span for the new run and linking to the source contexts preserves investigative traceability without pretending the new job is a synchronous continuation of an old request.

### When Links Are Not Needed

Do not use links merely because a request crosses multiple services. For synchronous HTTP/RPC, propagate context and create parent-child spans as usual. Links are meant for non-tree relationships such as multiple inputs, asynchronous execution, or references that should be preserved without inheriting a parent.

## What Information Does a Span Link Contain?

A link references a `SpanContext`, containing Trace ID, Span ID, trace flags, and tracestate if present. A link can also carry its own attributes describing the relationship type or metadata useful for investigation.

Examples of link attributes:

| Illustrative attribute | Meaning |
|---|---|
| `messaging.operation.type=process` | Consumer is processing the message |
| `messaging.destination.name=orders` | Message came from destination `orders` |
| `app.link.role=primary-input` | Context treated as the primary input source by application logic |
| `app.batch.position=3` | Position of the message in the batch, if useful and controlled |

These attribute names are illustrative. When instrumenting messaging, prefer the OpenTelemetry semantic conventions for your library and version. Avoid putting message payloads, tokens, personal data, or high-cardinality IDs into link attributes unless strictly necessary.

A span can carry multiple links. Keep link count in mind because huge batches make span metadata heavy and raise storage cost. If a batch contains tens of thousands of messages, consider capping batch size, splitting into multiple operations, or storing detailed associations in a more suitable system.

## Creating Links with the OpenTelemetry Java API

In OpenTelemetry Java, add links to `SpanBuilder` before calling `startSpan()`. This matters because samplers can inspect links when making sampling decisions.

Conceptual example: a worker extracts context from a message's headers and starts a new root span linked to the producer span:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.Scope;

TextMapGetter<MessageHeaders> getter = new TextMapGetter<>() {
    @Override
    public Iterable<String> keys(MessageHeaders carrier) {
        return carrier.keys();
    }

    @Override
    public String get(MessageHeaders carrier, String key) {
        return carrier.get(key);
    }
};

Context producerContext = propagator.extract(
        Context.root(), message.headers(), getter);
SpanContext producerSpanContext = Span.fromContext(producerContext)
        .getSpanContext();

var builder = tracer.spanBuilder("orders.process-batch")
        .setNoParent();

if (producerSpanContext.isValid()) {
    builder.addLink(producerSpanContext);
}

var consumerSpan = builder.startSpan();
try (Scope scope = consumerSpan.makeCurrent()) {
    process(message);
} catch (RuntimeException error) {
    consumerSpan.recordException(error);
    consumerSpan.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    consumerSpan.end();
}
```

This is an API illustration; `MessageHeaders`, `message`, `propagator`, `tracer`, and importing `StatusCode` must be supplied by the application. In a batch worker, loop over each message, extract each context, and call `builder.addLink(...)` for every valid `SpanContext` prior to `startSpan()`.

If the business flow handles a single message and semantics dictate the consumer continues the producer's trace, use the extracted context as parent instead of `setNoParent()` and `addLink()`. The choice should mirror the true relationship, not just because the API supports multiple contexts.

### Creating Multiple Links for a Batch

```java
var builder = tracer.spanBuilder("orders.process-batch")
        .setNoParent();

for (Message message : batch) {
    Context messageContext = propagator.extract(
            Context.root(), message.headers(), getter);
    SpanContext context = Span.fromContext(messageContext)
            .getSpanContext();

    if (context.isValid()) {
        builder.addLink(context);
    }
}

var batchSpan = builder.startSpan();
```

Each message adds a link to its corresponding producer context. Confirm that the producer actually injects Trace Context into message headers and that the consumer extracts using the same propagation format. If headers are stripped or middleware drops trace context, links cannot be created.

## Sampling and When Links Are Added

OpenTelemetry samplers can inspect links when making sampling decisions. Therefore, the SDK requires links to be provided during span creation before `startSpan()` completes its decision. If you start a span first and try to record relationships afterward via regular attributes, the sampler will not see the links at start time.

The `ParentBased` sampler relies on parent context. A root span without a parent uses the root sampler; links do not automatically promote one of the linked spans to parent. If you need a sampler that inspects link contexts or link attributes, pick a sampler supporting that logic and verify your SDK's behavior.

For a batch consumer, some linked producer contexts may be sampled while others are unsampled. Do not arbitrarily set one message as the parent just to inherit its sampled flag. Define a deliberate sampling policy for batch spans: root sampling, a link-aware sampler, or tail sampling in the Collector may fit better depending on requirements.

Head sampling happens in the SDK before Jaeger receives spans. If the batch consumer span is dropped at the source, its links are never sent to Jaeger either. Tail sampling can decide after receiving spans, but only based on data that actually reaches the Collector. If you need to keep traces tied to certain producers, design sampling and retention for both source traces and batch-processing traces.

## Observing Links in Jaeger

Jaeger v2 receives OTLP spans containing links and stores those relationships according to the data model and backend/UI version's capabilities. When opening trace detail, select the span acting as consumer or aggregator and check the References/Links section or link info in span details if supported by your Jaeger UI version.

When inspecting a link, record:

- Trace ID and Span ID of the current span.
- Parent Span ID of the current span, if any.
- Trace ID and Span ID of the linked context.
- Link attributes describing the relationship.
- Status and timestamps of both the current span and the referenced span.

If the UI does not render links clearly, inspect the span data via the Query API or OTLP payload in a test environment to verify links were sent and stored. Exact display depends on Jaeger and UI version; do not assume a link was lost just because the span tree does not draw a parent-child edge.

### A Link Does Not Automatically Merge Two Traces

If span A in Trace ID `T1` links to span B in Trace ID `T2`, Jaeger still stores two separate traces. A link is a reference between them, not a command to merge two Trace IDs into one trace. Find the consumer trace first, then use the Trace ID inside the link to locate the corresponding producer trace. You may need to open two separate traces and compare timings, services, operations, and link attributes.

If a link points to a span within the same Trace ID, the trace still has a single parent-child tree and the link adds a cross-reference. Do not treat a link as part of the parent-child tree when analyzing the critical path; a link does not prove the linked span executed nested inside the current span.

## Workflow for Investigating Asynchronous Workflows

Suppose `order-api` writes order events to Kafka. A worker batches multiple events and processes them together. When a batch fails, operators need to know which requests produced the messages in that batch.

1. Find the worker trace by service and batch processing timestamp.
2. Open the `orders.process-batch` span.
3. Inspect Links/References in span details.
4. Record the referenced Trace IDs and Span IDs.
5. Look up each producer trace by Trace ID.
6. Inspect the message-producing operation, attributes, and corresponding events.
7. Compare when messages were created with when the worker received and processed the batch.
8. Identify which source message relates to the error or latency.

If a batch has many links, a script or query tool may be needed to enumerate related Trace IDs. Do not assume the Jaeger UI automatically opens all linked traces or displays them as a single tree.

## Diagnosing When Links Do Not Appear

| Symptom | Possible cause | How to check |
|---|---|---|
| Consumer span has no links | Producer did not inject context or consumer did not extract it | Check message headers and propagators on both sides |
| Only one link despite multi-message batch | Code only extracted first message or capped links | Check the batch loop and `builder.addLink` |
| Link has wrong Trace ID | Message headers overwritten, reused, or wrong context grabbed | Cross-check headers against producer span context |
| Consumer span became child of an arbitrary producer | One message was picked as parent for the whole batch | Use a root span with multiple links when batch has independent sources |
| Links missing in Jaeger UI | UI/version does not render them or exporter/storage mapping dropped data | Check span details, Query API, and OTLP payload |
| Linked trace not found | Source trace was not sampled/exported or expired past retention | Check SDK sampling, export logs, and retention |
| Sampler ignored link | Links added after `startSpan` or sampler lacks link logic | Add links before `startSpan` and verify sampler implementation |
| Trace has links but no parent | Span intentionally created with `setNoParent` | Verify batch/fan-in design; this may be the intended structure |

Isolation steps:

1. Verify the producer injects Trace Context into message headers.
2. Verify the consumer extracts using the right propagation format and gets a valid `SpanContext`.
3. Confirm all links are added before `startSpan()`.
4. Check the span processor/exporter sending spans to the OTLP receiver.
5. Check the Jaeger pipeline and storage exporter.
6. Confirm your UI or Query API version can read links.
7. Query the linked Trace ID individually to confirm whether the source trace was stored.

## Guided Practice

### Exercise 1: Comparing Parent vs. Link

1. Create a producer span and inject context into a message header.
2. On the consumer, try creating a span using the extracted context as parent.
3. Send a message and locate the trace in Jaeger.
4. Repeat using a consumer root span with `addLink(producerSpanContext)`.
5. Compare Trace ID, Parent Span ID, and link references.
6. Explain how the two models represent two different semantics.

### Exercise 2: Batch Consumer with Multiple Links

1. Generate three messages from three independent requests, each carrying its own W3C context.
2. Have the consumer receive all three messages in one batch.
3. Extract each context and add three links to the `process-batch` span before `startSpan()`.
4. Export the span via OTLP to Jaeger v2.
5. Inspect link contexts in span details or Query API output.
6. Look up the three producer traces using the referenced Trace IDs.

### Exercise 3: Testing Sampling and Context Loss

1. Run a root sampler with a low sampling rate in a local environment.
2. Send a batch containing producer contexts with mixed sampled flags.
3. Observe how the sampler decides on the batch span.
4. Omit header propagation on one message and confirm it fails to create a valid link.
5. Restore the header and compare.
6. Note the distinction between link not created, link created while source trace was not stored, and link not displayed in the UI.

**Expected outcome:** understand that links preserve cross-references without replacing parent-child, and enable tracing back to multiple sources behind an asynchronous workflow.

## Review Checklist

- [ ] Determined whether the real relationship is parent-child or link.
- [ ] Used parent context for operations genuinely continuing within the same trace.
- [ ] Used links for fan-in, batch, or independent relationships needing multi-source references.
- [ ] Producer injects context into message headers.
- [ ] Consumer extracts context with a compatible propagator.
- [ ] Links are added to `SpanBuilder` before `startSpan()`.
- [ ] Current span does not mistakenly inherit a single parent from multiple independent messages.
- [ ] Link attributes are meaningful and free of sensitive data.
- [ ] Evaluated link count and span metadata size.
- [ ] Sampling policy suits both root spans and linked contexts.
- [ ] Verified links in Jaeger UI or Query API data.
- [ ] Queried referenced Trace IDs separately and verified retention.
- [ ] Did not assume Jaeger automatically merges linked traces.

## Key Takeaways

Parent-child establishes a tree structure and defines execution scope; span links establish reference relationships without altering the current span's parent or Trace ID. Links are valuable for batch consumers, fan-in, and multi-source asynchronous workflows. Inject/extract context properly, add links before starting the span so samplers can inspect them, and verify referenced Trace IDs in Jaeger. A link neither merges two traces automatically nor guarantees that the source trace was stored.

## References

- [OpenTelemetry Trace API — Span Links](https://opentelemetry.io/docs/specs/otel/trace/api/#link) — link definition and adding links at span creation.
- [OpenTelemetry Trace SDK — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling) — samplers, parent context, and how links affect sampling.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — injecting/extracting context across service and message boundaries.
- [OpenTelemetry Messaging Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/) — span and link models for messaging producers/consumers.
- [OpenTelemetry Java API](https://opentelemetry.io/docs/languages/java/api/) — creating spans, context, and using the SDK in Java.
- [Jaeger v2 Documentation](https://www.jaegertracing.io/docs/2.23/) — OTLP ingestion, trace storage, and analysis in Query/UI.
