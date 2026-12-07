# Detached Work, Batch Processing, and Choosing a New Trace

In a Java/Spring Boot application, a request can initiate work that continues running after the HTTP response is returned. For example, an order service saves a new order and publishes a message to a queue to send an email, update a search index, or sync inventory. Another worker picks up the message seconds or minutes later. With batch processing, a worker may collect many messages from different requests and process them in a single run.

These scenarios raise a key question about trace structure: should background work continue the originating request's trace, start a new trace linked back to the triggering source, or start a completely independent trace? The answer depends on causal relationships, decoupling duration, input source count, and diagnostic goals.

## How does detached work change trace structure?

With synchronous calls, child spans naturally describe an operation nested inside the parent span's execution window. However, queued work may begin after the request span has already ended. Holding a request span open just to wait for a worker distorts request latency, ties up resources, and couples two separate process lifecycles.

For example, `order-service` receives a request, persists the order, and publishes a message. `notification-worker` processes the message later:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant Q as Message Broker
    participant W as Notification Worker
    C->>O: POST /orders
    Note over O: SERVER span: POST /orders
    O->>Q: Publish OrderCreated + trace context
    O-->>C: 202 Accepted
    Note over W: Worker starts when message is received
    Q->>W: Deliver OrderCreated
    W->>W: Process notification
```

The worker span can relate to the producer span in two primary ways:

- **Parent-child:** the worker span continues the original trace when the work is a direct continuation of the initial operation and a single parent accurately describes the relationship.
- **Span link:** the worker span starts its own trace while linking back to the producer span when the work is decoupled in time/lifecycle, or when multiple input messages combine into a single processing run.

For a batch containing many messages, one span cannot have multiple parents. Span links express multiple causal relationships without forcing messages into an artificial parent-child tree.

## When to continue a trace with parent-child?

Use parent-child when the background task is a direct part of the current operation and keeping one trace answers end-to-end questions. For instance, an async task triggered immediately by a request with short execution time, where the team wants to view it as a branch within the same trace.

```text
Trace: POST /orders
└── SERVER: POST /orders
    └── INTERNAL: order.create
        └── INTERNAL: order.prepare-receipt
```

In this case, `order.prepare-receipt` is a child span if the request context is captured at submission and restored when the worker executes. Parent-child lets operators see the background operation in the same trace as the request.

However, not every task triggered by a request should be a child span. If a worker processes after a long delay, has independent retries, is durably queued, or can run long after the request finished, a separate trace with a link to the work-producing source usually reflects the lifecycle better.

## When to start a new trace and use a span link?

Start a new trace when work has an independent lifecycle from the originating request, needs to be observed on its own, or can be triggered by multiple sources. The new span gets its own trace ID; the link records the relationship to the span that generated the work.

Suitable scenarios include:

- Messages processed after sitting in a broker queue for an extended delay.
- Tasks with independent retries or redeliveries after the original request has ended.
- A worker aggregating multiple messages from different traces into a batch run.
- A scheduled job that needs to link back to previously collected events or inputs.
- A multi-step pipeline where one step merges data from multiple sources.

Example of a batch worker receiving three messages from three different requests:

```text
Trace A: POST /orders ── producer span A ─┐
Trace B: POST /orders ── producer span B ─┼── links
Trace C: POST /orders ── producer span C ─┘
                                           |
                                           v
                                New trace: batch.process
```

The `batch.process` span is the root span of a new trace with links to the producer spans. Operators can inspect the batch trace to see overall batch handling, then follow links back to each message-producing trace.

## Propagating context through message metadata

For a consumer to either continue a trace or create a link, the producer must pass context in message headers or metadata. With HTTP, W3C Trace Context typically uses `traceparent` and `tracestate`; with message brokers, corresponding fields are written into the carrier exposed by the client library.

OpenTelemetry uses `TextMapPropagator` to inject context into a carrier and extract context from a carrier. Example of a producer injecting context into a headers map:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;

import java.util.Map;

public final class MessageTraceHeaders {
    private static final TextMapSetter<Map<String, String>> SETTER =
            (carrier, key, value) -> carrier.put(key, value);

    public static void inject(OpenTelemetry openTelemetry,
                              Map<String, String> headers) {
        openTelemetry.getPropagators()
                .getTextMapPropagator()
                .inject(Context.current(), headers, SETTER);
    }
}
```

This code uses the propagator configured in `OpenTelemetry` to inject fields like `traceparent`, `tracestate`, and baggage if the corresponding propagator is enabled. In practice, the carrier may be Kafka headers, RabbitMQ properties, or metadata of another messaging library; convert header types to match the client API.

Do not manually concatenate trace IDs or span IDs into custom header formats. Always use propagators to ensure format, flags, and state stay compatible across services.

## Consumer continuing a trace with parent context

For a single message where continuing the producer's trace is desired, the consumer extracts the context and sets it as the consumer span's parent:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;

import java.util.Map;

public void consumeOne(Map<String, String> headers, Message message) {
    TextMapGetter<Map<String, String>> getter = new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier == null ? null : carrier.get(key);
        }
    };

    Context extracted = openTelemetry.getPropagators()
            .getTextMapPropagator()
            .extract(Context.root(), headers, getter);

    Span span = tracer.spanBuilder("orders.process")
            .setSpanKind(SpanKind.CONSUMER)
            .setParent(extracted)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        process(message);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(io.opentelemetry.api.trace.StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

`Context.root()` serves as the base context for extraction, avoiding accidentally inheriting unrelated context from the worker thread. `setParent(extracted)` sets the producer context as parent, placing the consumer and producer spans in the same trace. This abbreviated snippet omits dependency declarations and the `Message` type; in real applications, reuse the getter and propagator rather than instantiating them per message.

## Consumer starting a new trace and linking to producer via span link

If the work needs an independent trace, the consumer still extracts context to obtain a `SpanContext`, without setting it as parent. Instead, it starts a new span with `setNoParent()` and adds a link:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context extracted = propagator.extract(Context.root(), headers, getter);
SpanContext producerContext = Span.fromContext(extracted).getSpanContext();

var builder = tracer.spanBuilder("orders.process-detached")
        .setSpanKind(SpanKind.CONSUMER)
        .setNoParent();

if (producerContext.isValid()) {
    builder.addLink(producerContext);
}

Span span = builder.startSpan();
try (Scope scope = span.makeCurrent()) {
    process(message);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

`setNoParent()` tells the SDK to create a parentless span; `addLink()` records the link to the producer span. The consumer span receives a new trace ID while the link retains the source trace/span identifiers. Add links only when `SpanContext` is valid. If a message lacks valid context, the consumer can still start a new trace without a source link.

A link is not a parent and does not make the consumer span a child in the producer's trace tree. Backends display links in the span's links section; querying or navigating across links depends on backend capabilities.

## Batch processing with multiple input sources

When a worker receives a batch of multiple messages, each message may carry a different context. Never arbitrarily select the first message's context as the parent for the entire batch, because the remaining messages may belong to other traces.

The standard pattern is a new root span for the batch execution with one link per valid source context:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public void processBatch(List<Message> messages) {
    var builder = tracer.spanBuilder("orders.batch.process")
            .setSpanKind(SpanKind.CONSUMER)
            .setNoParent();

    for (Message message : messages) {
        Context extracted = extractContext(message.headers());
        SpanContext source = Span.fromContext(extracted).getSpanContext();
        if (source.isValid()) {
            builder.addLink(source);
        }
    }

    Span batchSpan = builder.startSpan();
    try (Scope scope = batchSpan.makeCurrent()) {
        batchSpan.setAttribute("messaging.batch.message_count", messages.size());
        processMessages(messages);
    } catch (RuntimeException exception) {
        batchSpan.recordException(exception);
        batchSpan.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        batchSpan.end();
    }
}
```

This example uses a root span for the batch and adds links to each producer span. The message count attribute describes the batch; avoid placing payloads or sensitive message data onto the span. For very large batches, link counts should also be capped and evaluated against SDK/backend limits.

If processing individual messages inside a batch has durations or outcomes worth inspecting separately, you can create child spans per unit of work or subgroup. Balance span counts against batch size so traces do not become oversized. Another option is recording events for aggregate milestones—such as batch started, batch completed, or failed message count—while using metrics for counts and success rates.

## Choosing parent, link, or independent trace

| Scenario | Appropriate model | Rationale |
| --- | --- | --- |
| Short async task directly part of request | Parent-child | Same end-to-end execution, single clear parent source. |
| Message processed after request ended | New trace + link | Worker has an independent lifecycle, yet needs traceability to producer. |
| Batch aggregating messages from multiple traces | New trace + multiple links | One span cannot have many parents; links capture multiple sources. |
| Periodic job without a triggering request/message | Independent new trace | No source parent; each run is a fresh execution. |
| Background task with source context that needs no back-reference | Independent new trace | Use only when operations intentionally need no source link; weigh loss of causal debugging. |
| Consumer processes message immediately for one producer-consumer trace | Parent-child | Trace captures the entire message journey. |

There is no fixed time threshold dictating parent vs. link. Consider business lifecycle, retry likelihood, queue latency, source count, and how the team investigates incidents. A fast-running message can still be detached work; a longer task can still be parent-child if it genuinely continues one operation and keeping the request span open fits the operational model.

## Retries, redelivery, and idempotency

Messages can be redelivered multiple times due to timeouts, worker crashes, or retry policies. Each processing attempt should have its own span to distinguish attempts, durations, and outcomes. You can link retry spans to the original producer context or to the prior attempt span depending on what questions need answering.

Never reuse an already-ended span across multiple attempts. Each attempt is a new execution requiring a fresh span. Use bounded attributes such as attempt count or outcome type; avoid putting high-cardinality message IDs into metric labels. Ensure business logic is idempotent, because tracing only observes—it does not prevent duplicate message processing.

When each retry starts a new trace, links preserve connections to the producer or prior attempts. When retries happen within a single ongoing execution, child spans can represent each attempt. Pick a consistent model and clear span naming, such as `orders.process` with an attribute like `messaging.message.delivery_attempt` if defined by your Semantic Conventions version.

## Context and Baggage in detached work

Trace context establishes span relationships. Baggage can carry small metadata such as `workflow.name=checkout` or `request.class=priority` when downstream services genuinely need it. Across message brokers, propagators can inject both trace context and baggage into headers.

Never pass tokens, sessions, personal data, or business payloads in Baggage. Message brokers may persist metadata far beyond a request's lifetime; unnecessary data can linger in queues, logs, and downstream systems. Enforce an allowlist and header size limits.

If a consumer starts a new trace yet needs a Baggage value for processing, extract the context, read only permitted keys, and copy them into the new context per policy. Do not copy all source Baggage into every new trace by default.

## Common design mistakes

- **Holding request spans open to wait on a queue:** skews request latency with worker wait time, ties up resources, and couples two lifecycles needlessly.
- **Always using parent-child for every message:** multi-source batches cannot be modeled accurately with one single parent.
- **Not propagating context in messages:** consumers lose correlation with producers even though both sides generate traces.
- **Using the first message's context as parent for the whole batch:** messages from other traces get attached to the wrong tree.
- **Creating a new trace without a source link:** work runs independently yet loses traceability back to its trigger.
- **Reusing spans across retries:** an ended span cannot represent a new execution.
- **Creating too many per-record spans:** bloats batch traces; consider grouping, events, or metrics.
- **Putting payloads or sensitive data into headers/Baggage:** increases leak risk and message size.

## Verifying the trace model

In a test environment, trigger a request that publishes a message and inspect the consumer trace in the Collector or backend:

1. Verify the producer injects `traceparent` into message headers.
2. Verify the consumer extracts a valid `SpanContext`.
3. For parent-child, verify producer and consumer spans share the same Trace ID and have the right parent span ID.
4. For new trace + link, verify the consumer span gets a new Trace ID and its link points to the producer Trace ID/Span ID.
5. For batches, verify one batch span holds links to valid source contexts without an arbitrary parent representing all messages.
6. Test messages missing context, malformed context, and redeliveries to confirm safe consumer handling.
7. Verify spans end on success, exception, timeout, and cancellation.

Inspect both producer and consumer sides. If Trace ID is discontinuous, check header mapping and propagators. If links are missing, verify `SpanContext.isValid()` and that the builder is configured before `startSpan()`. If a batch generates too many links, cap source counts or split batches into meaningful groups.

## Implementation principles in Java/Spring Boot

- Use parent-child for direct async tasks with one clear parent source and tightly coupled lifecycles.
- Use a new trace with span links for detached work, delayed processing, or multi-source inputs.
- Use a root span per independent job run; never reuse spans across runs.
- Inject/extract context in message headers using OpenTelemetry propagators rather than custom header formatting.
- For batches, collect valid `SpanContext`s and add links instead of choosing an arbitrary parent.
- Create separate spans for each retry attempt and keep business logic idempotent.
- Bound batch sizes, link counts, attributes, and Baggage to control cost.
- End spans on every path and verify actual traces on both producer and consumer sides.

Detached work and batch processing need trace models that capture true causal relationships. Parent-child fits when work directly continues a single operation; a new trace with span links fits when a worker has an independent lifecycle or merges multiple messages. In Java/Spring Boot, propagate context in message metadata via propagators, choose parent vs. link based on work semantics, and verify end-to-end traces so operators can trace from processing outcomes back to the exact triggering sources.
