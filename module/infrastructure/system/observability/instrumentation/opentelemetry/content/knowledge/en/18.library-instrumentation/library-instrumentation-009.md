# Batch Operations, Multiple Sources, and Span Links

A Java library may receive multiple messages and process them in a batch, aggregate results from multiple services, or execute a fan-in task driven by multiple independent events. In these cases, a single processing span often has multiple context sources. The parent–child model only allows a single direct parent, so arbitrarily choosing one message as the parent causes the trace to misrepresent causal relationships for all the others.

OpenTelemetry solves this situation with **span links**. A link allows the current span to reference one or more other `SpanContext`s without turning those source spans into its parent. For library instrumentation, you need to determine when an operation has a true single parent versus when it aggregates multiple independent sources, how to extract context from each message, and how to create spans with links at initialization time.

## 1. Why Do Batching and Fan-In Need Span Links?

Suppose `order-worker` receives a batch of three messages. The first message originated from trace A, the second from trace B, and the third from trace C. The worker processes all three in one batch operation.

A span can have only one parent span ID. If you pick the first message as the parent, trace A will show the batch span as a child, while traces B and C lack an equivalent relationship. If you create three identical batch spans, each describes the same single execution and can inflate metrics needlessly.

Span links represent reference relationships from the batch span to all three source contexts:

```mermaid
flowchart TD
    A[Trace A: producer span A] -->|link| D[Batch consumer span]
    B[Trace B: producer span B] -->|link| D
    C[Trace C: producer span C] -->|link| D
    D --> E[Process batch]
```

The traces remain independent traces. A link merely records that the batch operation is related to or depends on the source spans; it does not merge the traces into one trace and does not alter the `trace_id` of the source spans.

## 2. Parent–Child and Links Express Different Relationships

Parent–child expresses an operation executed within the context of a parent operation. The child span inherits the parent's trace ID and has a parent span ID pointing to that span. A link expresses a reference relationship between spans without altering the parent–child tree structure.

| Scenario | Suitable Model |
|---|---|
| A consumer processes one message from one producer context | The consumer span can use the extracted context as its parent per the messaging instrumentation model |
| A batch contains messages from multiple independent traces | One batch span with links to each message's context; do not arbitrarily choose one message as parent |
| A current request invokes an aggregation across multiple earlier events | The aggregation span can be a child of the current request while simultaneously linking to the event sources |
| A scheduled job aggregates data from multiple completed workflows | A root span for the job run, accompanied by links to the source spans |
| An operation has one clear business parent plus additional reference data | Keep the true parent, add links for the other dependent sources |

Do not use links in place of a parent when the parent–child relationship is clear. Nor should you force multiple independent sources under one parent just to keep traces in a single tree. Choose the model matching the real causal relationships of the operation.

## 3. Each Message's Context Must Be Extracted Separately

Producers typically inject trace context into message headers. When a consumer receives a batch, the library must read each message's carrier and extract a separate context for that message. Do not extract once from batch-level headers if each message originates from a different trace.

The example below uses `Map<String, String>` as a simple carrier:

```java
record IncomingMessage(
    String id,
    Map<String, String> headers,
    byte[] body) {}

TextMapGetter<Map<String, String>> getter =
    new TextMapGetter<Map<String, String>>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier == null
                ? Collections.emptyList()
                : carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier == null ? null : carrier.get(key);
        }
    };

TextMapPropagator propagator = openTelemetry
    .getPropagators()
    .getTextMapPropagator();

List<SpanContext> sourceContexts = new ArrayList<>();
for (IncomingMessage message : messages) {
    Context extracted = propagator.extract(
        Context.root(), message.headers(), getter);

    SpanContext source = Span.fromContext(extracted).getSpanContext();
    if (source.isValid()) {
        sourceContexts.add(source);
    }
}
```

`Context.root()` creates a clean base context for each extraction, preventing the polling thread's current context from accidentally mixing into a message's source context. Real carriers may be Kafka headers, AMQP properties, or another broker's metadata; implement a `TextMapGetter` matching the broker's API and handle encoding and repeated headers properly.

Do not parse `traceparent` manually with string operations. Use the configured `TextMapPropagator` to support standard propagation, validate format, and reconstruct the `SpanContext`. If a message lacks valid headers, `SpanContext` may be invalid; do not fabricate fake links to fill the gap.

## 4. Creating a Batch Span and Adding Multiple Links

`SpanBuilder.addLink()` attaches a `SpanContext` to the span being constructed. For a batch with multiple independent sources, add all required links before calling `startSpan()`:

```java
SpanBuilder builder = tracer.spanBuilder("orders process batch")
    .setSpanKind(SpanKind.CONSUMER)
    .setNoParent()
    .setAttribute("batch.message_count", messages.size());

for (SpanContext source : sourceContexts) {
    builder.addLink(source);
}

Span batchSpan = builder.startSpan();
try (Scope scope = batchSpan.makeCurrent()) {
    processMessages(messages);
} catch (RuntimeException exception) {
    batchSpan.recordException(exception);
    batchSpan.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    batchSpan.end();
}
```

`setNoParent()` marks the batch span as the root of a new trace when the batch runs as independent work. Message contexts are represented as links. If the batch actually executes inside an existing workflow with a clear parent, keep that parent instead of calling `setNoParent()`, and still add links to the source messages.

Critically, call `addLink()` before `startSpan()`. The SDK sampler receives link information when making sampling decisions upon span creation. If links are only known after the span starts, head samplers cannot factor them into the initial decision. `SpanBuilder` is where links are declared; a started `Span` provides no way to attach arbitrary links afterward.

## 5. When a Batch Has Both a Current Parent and Multiple Dependent Sources

Not every batch requires a root span. For example, an HTTP request invokes `reportService`, which gathers data from multiple prior messages or workflows. The current request is the true parent of the aggregation operation; the source messages represent additional dependency relationships.

```java
Context requestContext = Context.current();

SpanBuilder builder = tracer.spanBuilder("report.build")
    .setParent(requestContext)
    .setSpanKind(SpanKind.INTERNAL)
    .setAttribute("report.source_count", sourceContexts.size());

for (SpanContext source : sourceContexts) {
    builder.addLink(source);
}

Span span = builder.startSpan();
```

Here, the parent represents the request asking for the report; links represent the earlier workflows supplying data to the report. Both relationship types coexist without arbitrarily picking one message as the parent.

Only set the current parent when it genuinely owns the operation's lifecycle. If a task runs from a scheduler or queue poller and the thread retains stale context due to missing cleanup, do not blindly rely on `Context.current()`. Capture context intentionally or use `setNoParent()` for independent work.

## 6. Single Message vs. Multi-Message Batch

For a single message, the producer context is usually the natural parent of the consumer operation per the chosen messaging model. Example:

```java
Context producerContext = propagator.extract(
    Context.root(), message.headers(), getter);

Span consumerSpan = tracer.spanBuilder("orders process")
    .setParent(producerContext)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();
```

For a batch spanning multiple traces, a single parent cannot represent all sources. The batch span is typically created independently and linked to each message context. Even if a batch contains multiple messages all from the same workflow, consider the real relationship: there may be a clear business parent, or multiple messages produced by different producer spans within the same trace. Sharing a trace ID does not imply every message shares the same parent span ID.

Never pick a parent based on the first element in the list. Message order can shift across polls, retries, or partitions, causing the trace tree to change unpredictably even when business logic is unchanged.

## 7. Links Can Carry Attributes

`SpanBuilder.addLink()` has an overload taking a `SpanContext` along with `Attributes`. Link attributes describe the reference relationship, whereas span attributes describe the current operation.

```java
AttributeKey<String> sourceTypeKey =
    AttributeKey.stringKey("app.source.type");

builder.addLink(
    sourceContext,
    Attributes.of(sourceTypeKey, "message"));
```

Add only attributes necessary to understand the link. You can use a source name or event type from a bounded set of values. Avoid putting payloads, tokens, personal data, or sensitive metadata into link attributes.

Message IDs can help when investigating a batch, but evaluate data policies, span size, and query capabilities first. Never put unique IDs or high-cardinality data into metric attributes; link attributes belong to trace data rather than metric labels, yet they still enlarge telemetry payloads and could expose sensitive information.

## 8. Limiting the Number of Links in Large Batches

A batch may contain thousands or millions of messages. Adding one link per message can make spans huge, inflating memory, OTLP payload size, and storage costs. The SDK enforces span limits to cap retained links; excess links may be dropped, and dropped link counts are recorded in span data per SDK behavior.

Establish an explicit policy for large batches:

- Cap batch size at the consumption layer if business requirements allow.
- Set span link limits aligned with telemetry budgets and monitor dropped link counts.
- If every message's relationship must be preserved, consider creating spans per smaller partition/chunk instead of one giant span.
- If the goal is simply showing representative sources, sample links deterministically and document that the set is representative.
- Record total source counts and batch size as span attributes so readers know how complete the links are.
- Do not claim traces capture every source if the SDK dropped links or instrumentation sampled them.

Exact span limits configuration depends on the OpenTelemetry Java SDK version. Check the `SpanLimits` API in your BOM and configure link limits on `SdkTracerProvider`; do not assume a single default number applies across all versions or backends.

## 9. Deduplicating Contexts Before Adding Links

A batch may contain multiple messages emitted from the same span or same context due to retries or republishing. Adding the same `SpanContext` repeatedly clutters the trace with duplicate links without adding new relationship data.

You can deduplicate by trace ID and span ID pairs:

```java
Set<String> seen = new HashSet<>();
List<SpanContext> uniqueSources = new ArrayList<>();

for (SpanContext source : sourceContexts) {
    if (!source.isValid()) {
        continue;
    }

    String key = source.getTraceId() + ":" + source.getSpanId();
    if (seen.add(key)) {
        uniqueSources.add(source);
    }
}
```

Do not deduplicate solely by trace ID. Two distinct spans within the same trace may represent different sources or business steps; linking to both carries distinct meaning. Likewise, do not collapse contexts simply because messages share an ID if they were truly emitted by different spans.

If you need both total message count and unique source count, record both as batch span attributes, such as `batch.message_count` and `batch.unique_source_count`. These are metadata on a single span; never use message IDs as metric dimensions.

## 10. Sampling and When Links Are Added

OpenTelemetry samplers are consulted when a span is created. In the Java API, `SpanBuilder.addLink()` must be called before `startSpan()` so links are included in sampling parameters. This matters when using custom samplers that decide based on source types or counts.

For root batch spans, the sampler can inspect links and attributes at decision time. For spans with a parent, parent-based samplers usually inherit the parent's sampling decision per configuration; links do not automatically force the sampler to keep either the source traces or the current trace.

Key points to remember:

- A link does not force the source span to be sampled.
- A link to a valid yet unsampled `SpanContext` can still be recorded; the backend may simply lack the source span to navigate to.
- A root batch span may be sampled independently of source traces.
- Head samplers do not know the batch's final outcome if errors occur later during processing; tail sampling at the Collector may fit better when policy depends on completion outcomes.
- If a sampler relies on links, add links before `startSpan()` and check span link limits alongside sampling policy.

Do not use links trying to stitch back together source traces that were dropped. Links store reference relationships; they do not reconstruct unexported telemetry.

## 11. Span Links Do Not Replace Context Propagation

Context propagation carries trace information across process boundaries using carriers such as HTTP headers or message headers. Span links record relationships between the current span and already known contexts. Both mechanisms can work together in a single consumer:

1. Producer injects context into headers.
2. Consumer extracts context from each message.
3. Consumer uses the extracted context as parent for a single-message span or as links for a batch span.
4. Consumer creates the span and runs processing.

If the producer fails to inject context or the broker strips headers, the consumer cannot infer the source `SpanContext` from the message body alone. Links do not replace inject/extract.

Similarly, links do not convert baggage into attributes and do not automatically propagate baggage downstream. If baggage is needed during processing, use the extracted context and an appropriate baggage policy; if only source relationships are needed, use links.

## 12. When Should You Create a Span Per Message?

A single batch span cleanly represents one batch execution, yet can obscure per-message failures or latencies. In some cases, you can create a parent span for the batch and child spans for individual messages. However, if messages arrive from multiple traces, consider linking producer contexts on either the batch span or individual message spans according to messaging instrumentation semantics.

| Model | Advantages | Cost / Risk |
|---|---|---|
| One batch span with links | Fewer spans, clearly represents multiple sources | Hides per-message timing details |
| One batch span with child spans per message | Per-message timing and error analysis | Higher span volume; requires careful context and link handling |
| Independent span per message | Each message gets its own processing trace | Batch-level coordination is harder to see; span count rises |

Choose based on diagnostic needs and telemetry cost. Do not create per-message spans merely to get individual trace IDs if metrics and logs already provide element-level visibility. For large batch sizes, one batch span with bounded links and batch metrics is often more balanced.

## 13. Library Instrumentation Should Maintain Clear Boundaries

Reusable libraries should provide instrumentation without dictating the application's entire observability configuration. A batch processing library can accept `OpenTelemetry` or `Tracer` via constructor, but should not instantiate SDKs, exporters, samplers, or Resources itself.

```java
public final class BatchProcessor {
    private final Tracer tracer;
    private final TextMapPropagator propagator;

    public BatchProcessor(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.batch", "1.0.0");
        this.propagator = openTelemetry.getPropagators()
            .getTextMapPropagator();
    }

    public void process(List<IncomingMessage> messages) {
        // Extract source contexts, create batch span with links,
        // then process the messages.
    }
}
```

In a Spring Boot application, you can inject the `OpenTelemetry` bean provided by the Java Agent adapter or Spring Boot starter. In a framework-neutral library, a constructor accepting the API lets the application control the SDK and exporters. Avoid calling `GlobalOpenTelemetry.get()` deep inside library code when dependency injection is possible; this clarifies ownership and simplifies testing.

Do not add a dependency on `opentelemetry-sdk` if the library only needs the API. Use `opentelemetry-api` to create tracers/spans and let the SDK-owning application decide exporters, samplers, Resources, span limits, and lifecycle. If the library requires framework-specific instrumentation modules, separate them into integration adapters rather than forcing every application to depend on a framework.

## 14. Handling Errors and Ending Batch Spans

The batch span must surround the work it describes. Record exceptions and error status when the entire batch fails; if elements can succeed or fail independently, clearly define how the batch status reflects the overall result.

```java
Span span = builder.startSpan();
try (Scope scope = span.makeCurrent()) {
    BatchResult result = processMessages(messages);
    span.setAttribute("batch.success_count", result.successCount());
    span.setAttribute("batch.failure_count", result.failureCount());

    if (result.failureCount() > 0) {
        span.setStatus(StatusCode.ERROR);
    }
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

This example treats a batch with any failing item as an error outcome. Other applications may treat partial success as a distinct state and record attributes/events without marking the whole span as `ERROR`. Apply a consistent convention and avoid putting sensitive message contents into exception events or attributes.

If creating child spans per message, each child span must have its own scope and end in `finally`. Never share a `Scope` across threads or close a scope on a different thread.

## 15. Testing Span Links for Multi-Source Batches

Unit tests should verify span structure and links, not merely confirm the batch handler returns the right result. You can use the OpenTelemetry SDK testing in-memory span exporter to capture `SpanData`.

A sample test scenario:

1. Create three producer spans with different trace IDs.
2. Inject each producer's context into separate headers for three messages.
3. Pass all three messages into one batch handler.
4. Extract each message's context using the propagator.
5. Create a batch span with `setNoParent()` and add links before `startSpan()`.
6. Collect span data and assert the batch span has kind `CONSUMER`.
7. Assert the batch span is a root by design and did not arbitrarily pick one producer as parent.
8. Assert links reference the exact three source trace ID/span ID pairs.
9. Add a message with missing or invalid headers; assert no fake link is added.
10. Add duplicate messages sharing the same context; assert deduplication works.
11. Throw an exception during processing; assert the span ends and status/events reflect the error.
12. Test a batch exceeding link limits; assert SDK drop/coarsening behavior matches configuration.

For custom sampling tests, verify the sampler receives links added before `startSpan()`. If the sampler decides based on sources, test both sampled and unsampled link cases.

## 16. Integration Testing with a Broker

Unit tests over a `Map` do not prove a real broker preserves headers properly. Run integration tests against the deployed client/broker:

- Producer instrumentation or injection code writes `traceparent`/`tracestate` onto the right message.
- Broker preserves metadata according to its header rules.
- Consumer reads message headers accurately, including encoding and repeated headers.
- Batch receives messages from multiple distinct producer traces.
- Consumer span holds links pointing to the exact source contexts.
- Retry, redelivery, and dead-letter paths neither lose nor misattach context.
- Messages lacking context are handled per policy without unexpectedly failing the batch.

If the Java Agent or messaging instrumentation already handles inject/extract automatically, do not add a manual layer writing the same headers unless required. Inspect live traces to avoid duplicate spans or overwritten metadata.

## 17. Common Pitfalls

| Symptom | Possible Cause | Fix |
|---|---|---|
| Batch span has only one parent despite multiple traces | Picked the first message as parent | Use a semantically valid root/current parent and link to sources |
| No links present | Context not extracted, invalid context, or `addLink()` omitted | Check headers, getter, and `SpanContext.isValid()` |
| Sampler misses links | Links added after span creation | Call `SpanBuilder.addLink()` before `startSpan()` |
| Links point to wrong trace | Used current context for all messages instead of extracting each carrier | Extract each message separately using a clean base context |
| Duplicate links | Multiple messages carried the same producer context | Deduplicate by trace ID and span ID where appropriate |
| Single batch span grows too large | Linking every message in unbounded batches | Bound batch/link counts or split batches into chunks |
| Trace UI does not show links | Backend/UI lacks span link display or query hides links | Inspect OTLP payload and backend capabilities |
| Link exists but source trace cannot be opened | Source trace was unsampled/unexported or expired retention | Check sampling and retention; links do not recreate source spans |
| Consumer span has unrelated parent | Worker thread had leftover context or arbitrary parent | Use `setNoParent()` for independent batches or an explicitly captured parent |
| Batch failed but span shows OK | Status/events not updated per error policy | Record exception/status or suitable partial-result attributes |

## 18. Design Workflow for a Batch Processing Library

When adding tracing to a Java library receiving multiple sources, follow this sequence:

1. Define the unit of work: single message, batch, aggregation, or workflow.
2. Determine causal relationships: one true parent or multiple independent sources?
3. Identify carrier and propagator; extract context per message.
4. Filter invalid contexts and deduplicate sources by trace ID/span ID when meaningful.
5. Choose parent: producer context for a single message, current parent for an owning workflow, or root span for an independent batch.
6. Add links to dependent sources before `startSpan()`.
7. Set span kind and batch-describing attributes; keep payloads and sensitive IDs out of telemetry.
8. Pick link limits and batch sizes fitting your data budget.
9. Define sampling strategy; consider tail sampling if decisions depend on batch outcomes.
10. Test trace tree, links, errors, retries, duplicate contexts, and broker headers.

## 19. Design Principles

Parent–child is for relationships with one true parent; span links are for reference relationships to one or more sources without distorting trace structure. For multi-trace batches or fan-in operations, extract context separately from each message, create a span with a semantically accurate parent or root span for independent work, and attach links via `SpanBuilder.addLink()` before `startSpan()`.

Bound link counts via batch size and span limits, discard invalid contexts, consider deduplication, protect data in link attributes, and verify sampling as well as backend visualization. Libraries should use an injected OpenTelemetry API and leave SDK/exporter ownership to the application. This design lets batch processing in Java/Spring Boot faithfully represent all contributing sources without warping parent–child trees or creating duplicate spans for a single operation.
