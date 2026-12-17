# Span Links and Graph Modeling Beyond Parent-Child Relationships

## Objectives

In a distributed system, parent-child relationships describe nested calls well: one request calls another service, that service queries a database, and then returns a result. However, many workflows do not follow a single call chain. A consumer may process a batch of messages produced by multiple producers; an aggregation step may wait on multiple independent jobs; a background job may run after the original request has already finished.

OpenTelemetry uses **span links** to record causal relationships in those scenarios. Jaeger v2 ingests OpenTelemetry data over OTLP and represents traces as directed acyclic graphs (DAGs), which can include links between spans beyond a parent-child tree structure. This article explains the model, how to create links, how to read them in Jaeger, and how to troubleshoot missing links.

After this lesson, you will be able to:

- Distinguish `ParentSpanId` from a span link.
- Choose the right relationship for asynchronous processing, batching, fan-out, and fan-in.
- Propagate `SpanContext` via message headers and create links using the OpenTelemetry SDK.
- Trace links in Jaeger v2 and identify causes when a trace graph is incomplete.

## Why Isn't a Parent-Child Tree Enough?

A span has at most one parent. A child span inherits the parent's `TraceId` and stores the parent's `SpanId` in `ParentSpanId`. This relationship expresses that an operation directly initiated the next operation. Consequently, parent-child edges form a tree within a single trace.

The tree model becomes forced when one operation depends on multiple independent sources. Suppose a consumer pulls three messages from a queue and processes them together in one transaction. Each message may have been produced in a different trace. Picking one producer as the parent drops the relationship to the other two producers; creating three child spans is also inaccurate because there is only one batch-processing operation. A span link lets the consumer reference all three source contexts without pretending they share a single parent.

## Two Relationship Types in a Trace

| Characteristic | Parent-child | Span link |
|---|---|---|
| Number of direct relationships | A span has at most one parent | A span can have zero, one, or many links |
| Trace ID | Child span uses the same `TraceId` as parent | Linked span can be in the same or a different trace |
| Semantics | Operation directly initiated the child operation | Causal relationship or supplementary correlation |
| Effect on membership | Determines the child span belongs to parent's trace | Does not alter trace membership |
| Relationship metadata | `ParentSpanId` | Target `SpanContext` and link attributes |

A link holds the referenced span's `SpanContext` and an optional set of attributes describing the relationship. `SpanContext` carries necessary identifiers such as `TraceId` and `SpanId`, plus trace state. A link does not modify `ParentSpanId`, does not make the target span a parent, and does not automatically merge two traces into one trace.

You can picture each individual trace maintaining its parent-child structure while links add causal edges across branches or across traces:

```text
Trace A                                  Trace B
  checkout                                  process-batch
    ├── publish message-1  ────────────────▶   ├── write database
    └── publish message-2  ────────────────▶   └── emit result
          link from consumer to producer
```

In this example, `process-batch` can be the root span of Trace B. Two links point back to the two producer spans in Trace A. The database write and result emission operations are children of `process-batch` because they run within that operation's scope.

### Choosing Parent or Link?

- Use **parent-child** when the current operation is a directly nested step inside an active operation, such as an HTTP client call made while handling an HTTP request.
- Use **link** when the operation has multiple causal sources, when work executes asynchronously outside the parent's lifecycle, or when you need to preserve an association with a context from another trace.
- You can use **both**. For example, an HTTP handler receiving a callback from a broker can keep the HTTP server span as its parent while linking to the message creation context. The parent describes the executing request; the link describes the message that triggered processing.

A link does not replace an event. Events record a point-in-time occurrence inside the current span; links reference another span context. Span attributes describe the operation, whereas link attributes describe each specific relationship.

## When to Use Span Links

### Consumer Processing Multiple Messages

This is the classic case. Producers place the message creation context into each message's headers. When a consumer receives a batch, it extracts each message's context and adds a corresponding link on the batch-processing span. Links can carry `messaging.message.id` to distinguish which message created each relationship.

Do not arbitrarily pick one message as the parent for the entire batch. If the batch has a valid ambient parent, such as an HTTP server span orchestrating batch reception, keep that parent and add links to each message. If no suitable ambient parent exists, create a new root span with multiple links.

### Fan-Out and Fan-In

An operation can spawn multiple independent tasks (fan-out), and later an aggregation step waits for results from all tasks (fan-in). The aggregation span can link to the task completion spans. This preserves the origin of each result without imposing an artificial parent-child ordering.

### Asynchronous Workflows and Trace Boundaries

A request may schedule work to run minutes or hours later. By the time a worker starts, the original request span may already have ended. Creating a new trace for the background job and linking back to the scheduling context allows both independent lifecycles to be investigated together.

### Multiple Data Sources or Multiple Triggers

A reconciliation process may be triggered by multiple events; an analytics job may aggregate data from multiple pipelines. Each link records one concrete source. Attach attributes to individual links when metadata differs per source, rather than stuffing heterogeneous values into span-level attributes.

## Creating Links with the OpenTelemetry SDK

The Go example below illustrates a consumer receiving a batch of messages. Each message holds trace context in its headers according to the configured propagation mechanism. The consumer extracts `SpanContext`, skips invalid contexts, and creates links on the batch span.

```go
type Message struct {
    ID      string
    Headers propagation.TextMapCarrier
}

func processBatch(
    messages []Message,
    propagator propagation.TextMapPropagator,
    tracer trace.Tracer,
) {
    links := make([]trace.Link, 0, len(messages))

    for _, msg := range messages {
        extracted := propagator.Extract(context.Background(), msg.Headers)
        sc := trace.SpanContextFromContext(extracted)
        if !sc.IsValid() {
            continue
        }

        links = append(links, trace.Link{
            SpanContext: sc,
            Attributes: []attribute.KeyValue{
                attribute.String("messaging.message.id", msg.ID),
            },
        })
    }

    ctx, span := tracer.Start(
        context.Background(),
        "orders.process_batch",
        trace.WithNewRoot(),
        trace.WithSpanKind(trace.SpanKindConsumer),
        trace.WithLinks(links...),
        trace.WithAttributes(
            attribute.String("messaging.system.name", "kafka"),
            attribute.String("messaging.destination.name", "orders"),
            attribute.Int("messaging.batch.message_count", len(messages)),
        ),
    )
    defer span.End()

    processOrders(ctx, messages)
}
```

Specific imports and carrier types depend on the message broker library. `Headers` must implement `propagation.TextMapCarrier`; `propagator` must be compatible with how the producer injects context. This snippet focuses on creating links, not a complete Kafka consumer.

`trace.WithNewRoot()` in the example expresses the intent to start a new trace for the batch rather than picking one message as parent. If the batch is processed inside a meaningful ambient request or operation, pass that context into `tracer.Start` and omit `WithNewRoot()`. The batch span then keeps the ambient parent while still holding links to all message contexts.

### Creating Links at Span Start

When source contexts are known at span creation time, pass them via `trace.WithLinks(...)` right in the `tracer.Start` call. A head sampler can only evaluate information present when making its decision. Adding a link after a span has started still records the relationship, but the link may arrive too late to influence head sampling.

If contexts cannot be known upfront, an SDK may offer an API to add links after span creation. Use this deliberately and understand that initial sampling decisions cannot retroactively inspect newly added links.

## How Jaeger v2 Ingests and Displays Links

Jaeger v2 is built on the OpenTelemetry Collector framework. In a typical deployment, data flows through these components:

```text
Application / OpenTelemetry SDK
          │ OTLP gRPC :4317 or HTTP :4318
          ▼
Jaeger v2 Collector pipeline
  OTLP receiver → processors → Jaeger storage exporter
                                      │
                                      ▼
                                Trace storage
                                      │
                                      ▼
                         Jaeger Query API and UI
```

Links are created during instrumentation and carried in OTLP trace data. The receiver ingests spans; configured processors can batch, memory-limit, enrich, or filter data; the storage exporter writes spans to the backend. The query service reads stored data so the Jaeger UI renders traces. Jaeger v2 does not automatically infer links merely from service names or message IDs: the application or instrumentation must emit links in spans.

The Jaeger UI provides a timeline trace view and other views such as graph, flame graph, statistics table, or JSON. With OpenTelemetry data, Jaeger models a trace as a DAG thanks to span links, rather than treating traces solely as trees. A link can point to a span in the same trace or another trace; therefore, when investigating, inspect both the target `TraceId` and `SpanId` of a link instead of assuming all related spans reside in the same trace.

### How to Inspect a Link in Jaeger

1. Open the trace containing the consumer, worker, or aggregation span.
2. Select the span to inspect and check span details, the links section, or the corresponding JSON view in your running UI version.
3. Note the `TraceId` and `SpanId` of each linked context; cross-reference the source span if that trace is still stored.
4. Inspect attributes on the link, such as `messaging.message.id`, to identify the specific message or dependency.
5. If the link points to another trace, open the target trace by that `TraceId`. Do not look for the source span solely by restricting searches to the consumer's trace ID.

Label names and layout details may vary by UI version. Trace JSON is a useful way to verify the actual payload when the UI does not highlight a link type as expected.

## Sampling, Limits, and Graph Completeness

Span links record causal relationships; they do not guarantee all spans at both ends are stored. Producers and consumers can be sampled independently. As a result, a consumer span may exist while the referenced producer span was dropped from trace storage, or vice versa. In that case, the link remains valuable as a reference to the source context, though operators cannot open the full target span.

Points to check:

- **Head sampling:** If sampling decisions need to consider links, create links at span start. Late-added links cannot affect completed head sampling decisions.
- **Tail sampling:** The Collector can decide to keep traces after observing data, but policies and trace partitioning must be designed accordingly. Traces connected by links are not automatically kept or dropped together.
- **SDK limits:** SDKs may cap the number of links recorded per span. Check link limits and dropped link counts in exportable data if you suspect a large batch was truncated.
- **Processors and filters:** Span-filtering processors can drop a vertex from the graph. Review filters, sampling processors, and transform steps on the ingest path when link or span counts do not match the application side.
- **Retention and storage:** Source spans may have expired, been deleted, or failed to write. A valid link does not guarantee the target span remains available in storage.

## Diagnosing Missing or Unopenable Links

| Symptom | Common Cause | How to Check |
|---|---|---|
| Consumer has no links | Instrumentation did not create links or only set message ID as a span attribute | Inspect span creation code and OTLP payload before sending |
| Link exists but target span is missing | Producer was sampled out, retention expired, or export failed | Search using `TraceId`/`SpanId` in the link; compare sampling and ingest status |
| Only one link in a batch | Only one message header was injected/extracted successfully or SDK hit link limit | Check each carrier, `SpanContext.IsValid()`, and dropped link count |
| Link points to wrong workflow | Header overwritten, reused, or stale context attached to wrong message | Check message lifecycle, inject/extract sites, and message ID on link |
| Trace breaks after collector | Processor filtered spans or data dropped in pipeline | Check filter/sampling configs and Collector logs and metrics |
| Link has IDs but trace not found | Confused `SpanId` with `TraceId`, or source trace no longer in storage | Use the exact `TraceId` to search the trace, then locate `SpanId` inside |

An effective investigation compares three checkpoints: context injected into the message at the producer, context extracted at the consumer, and links exported over OTLP. If the first two match while the last is missing, focus on instrumentation or the SDK. If the OTLP payload already contains links yet Jaeger fails to store or query them, check the collector pipeline, storage, and component versions.

## Hands-On Exercise: Tracing a Batch of Messages

Suppose the `checkout` service publishes two messages `order-101` and `order-102` to the `orders` topic. The `fulfillment` consumer receives both in one batch and writes data to a database.

1. At the producer, ensure message context is injected separately into each message's headers. Each message must preserve the exact context of the operation that produced it.
2. At the consumer, extract context from each message. Verify valid `TraceId` and `SpanId` before adding a link.
3. Create an `orders.process_batch` span, set the `SpanKind` fitting the processing operation, and attach a link for each message. Add the message ID to each link's attributes.
4. Export over OTLP to Jaeger v2. Verify the receiver listens on the right endpoint and the traces pipeline has an exporter writing to storage.
5. In Jaeger, open the consumer trace, inspect both links, and follow both producer traces. Confirm database spans are children of the batch span, while producer spans are vertices connected by links.
6. Test sampling out or filtering one producer span in a test environment to observe the difference between an existing link and an unqueryable target span.

The expected outcome is that a single consumer span preserves multiple source relationships while internal consumer operations stay organized via parent-child hierarchy. This combined graph accurately reflects both execution structure and causal relationships across workflows.

## Key Principles to Remember

- Parent-child answers: **which operation directly created this operation?**
- Span link answers: **which other span contexts is this operation causally related to?**
- A span has at most one parent, yet can have multiple links.
- Links can connect different traces and do not change the current span's `TraceId` or `ParentSpanId`.
- Context must be injected, carried across the message or asynchronous boundary, and extracted accurately before creating links.
- Jaeger v2 stores and renders OpenTelemetry data; link accuracy starts in instrumentation and is preserved through the pipeline, sampling, and storage.

## References

- [Jaeger v2 Features](https://www.jaegertracing.io/docs/2.23/features/) — trace DAG, span links, and visualization modes in the Jaeger UI.
- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — collector/query roles, pipelines, and OpenTelemetry Collector components.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/) — `Link`, `SpanContext`, parent structure, and span creation rules.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — differences between parent-child and links in the trace model.
- [OpenTelemetry Messaging Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/) — propagation, batch receiving, and producer/consumer linking.
