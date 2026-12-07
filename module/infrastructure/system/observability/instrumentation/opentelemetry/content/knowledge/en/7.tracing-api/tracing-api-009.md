# Adding Links with addLink and Choosing the Right Start Time

In Java/Spring Boot applications, not every relationship between operations fits a parent-child span model. A task might aggregate multiple messages arriving from different traces; a background job might continue after the initial request has finished; or a span might need to reference a related operation without becoming a child of that operation. OpenTelemetry provides **span links** to represent these relationships.

With the OpenTelemetry Java API, you declare links using the addLink method on SpanBuilder before calling startSpan(). At the same time, setStartTimestamp lets you set the actual start time when a span is created later than the event it represents. Choosing properly among parent-child, links, and timestamps helps traces accurately reflect causal relationships and processing times, especially in asynchronous and messaging systems.

In the OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY module, this lesson focuses on using addLink and timestamps in Java/Spring Boot to troubleshoot cross-service request flows. Examples assume the application already has the OpenTelemetry API/SDK or Java agent providing a Tracer, context propagation, and exporter.

## 1. Parent-child and links express two different relationship types

A trace normally has a tree structure. A child span created in the current context inherits the parent span. This structure fits when one operation directly invokes or performs part of the work of another operation.

A span link represents an association with another span without turning the linked span into a parent. A span can hold multiple links, making links suitable for one-to-many or many-to-one relationships that a parent-child tree cannot express clearly.

~~~mermaid
flowchart TD
    A["Trace A: HTTP request"] --> B["Span A1: publish message"]
    C["Trace B: HTTP request"] --> D["Span B1: publish message"]
    E["Trace C: HTTP request"] --> F["Span C1: publish message"]
    G["Trace D: Batch consumer span"]
    B -. link .-> G
    D -. link .-> G
    F -. link .-> G
~~~

In the diagram, the batch consumer is a new span linked to three source spans. It does not have three parents, nor is it a child of a single request.

| Characteristic | Parent-child | Span link |
|---|---|---|
| Meaning | Child span is part of the parent's execution flow | Span has a relationship with another span |
| Cardinality | A span has at most one parent | A span can have many links |
| Trace ID | Child span normally shares Trace ID with parent | Link can point to spans in different traces |
| Structure | Forms a span tree within a trace | Creates reference relationships across spans |
| Example | Controller calls service, then service calls database | Batch processing messages from multiple independent traces |

Do not use links just to add metadata. If two operations truly execute in the same flow and have a parent-child relationship, propagate context and create a child span. Links are for meaningful relationships that do not fit parent-child.

## 2. When should you use addLink?

Common scenarios include:

- **Batch or fan-in:** a consumer gathers multiple messages from different requests and processes them in one task. The batch processing span can link to each message's context.
- **Background work decoupled from request:** a request schedules background work, which a worker later processes independently. If the worker starts a new trace, a link preserves the association to the request that initiated the work.
- **Workflow coordinating multiple sources:** a step aggregates results from multiple services or independent traces.
- **Referencing a related operation:** a span needs to point to the work that triggered it without inheriting that work's parent.

For a single message, if the consumer continues the context propagated from the producer, you usually extract the context and set it as the parent of the consumer span. If a batch contains multiple messages with multiple contexts, you cannot pick all of them as parents; use a new span and add a link for each context.

### 2.1 Example relationships for a single message vs. a batch

~~~text
Single message:
Producer span
  └── Consumer span             (parent-child via propagation)

Multiple messages from different traces:
Trace A: Producer A ─────────┐
Trace B: Producer B ─────────┼── Batch consumer span (multiple links)
Trace C: Producer C ─────────┘
~~~

The first model fits when one message has one clear source context. The second model fits when one processing operation aggregates multiple independent sources. Do not arbitrarily choose one message as the parent for the entire batch, because the remaining messages lose their direct reference relationship.

## 3. Using SpanBuilder.addLink in Java

In the Java API, addLink is called on SpanBuilder. There are two common forms:

~~~java
SpanBuilder builder = tracer.spanBuilder("batch.process");
builder.addLink(sourceSpanContext);
~~~

Or with attributes describing the relationship:

~~~java
builder.addLink(
    sourceSpanContext,
    Attributes.of(
        AttributeKey.longKey("batch.item.index"), 0L
    )
);
~~~

The first parameter is a SpanContext, containing the Trace ID, Span ID, and trace flags of the linked span. The second parameter is optional Attributes for the link. Link attributes should describe the relationship, such as the message index in the batch or the relationship type. Avoid putting payloads, tokens, personal data, or sensitive information into attributes.

### 3.1 Getting SpanContext from an extracted Context

When receiving a message, the application typically extracts context from headers using a propagator, then retrieves the SpanContext:

~~~java
Context extractedContext = propagator.extract(
    Context.root(),
    message.headers(),
    getter
);

SpanContext sourceSpanContext =
    Span.fromContext(extractedContext).getSpanContext();

if (sourceSpanContext.isValid()) {
    // Can use sourceSpanContext as a parent or link.
}
~~~

Span.fromContext(...) retrieves the span sitting in the context. If the context holds no valid span, SpanContext will be invalid; skip that link rather than creating a fake link. Never generate random strings as Trace IDs or Span IDs to fabricate a context.

### 3.2 Creating a batch span with multiple links

The following example creates a new consumer span for a batch and links to each message's context:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanBuilder;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.List;

public void processBatch(List<Message> messages, Tracer tracer) {
    SpanBuilder builder = tracer.spanBuilder("orders.process-batch")
        .setNoParent()
        .setSpanKind(SpanKind.CONSUMER);

    for (int index = 0; index < messages.size(); index++) {
        Context messageContext = extractContext(messages.get(index));
        SpanContext source = Span.fromContext(messageContext)
            .getSpanContext();

        if (source.isValid()) {
            builder.addLink(
                source,
                Attributes.of(
                    AttributeKey.longKey("batch.item.index"),
                    (long) index
                )
            );
        }
    }

    Span span = builder.startSpan();
    try (Scope scope = span.makeCurrent()) {
        handleMessages(messages);
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
~~~

The extractContext and handleMessages methods and the Message type represent application adapters. Key points are:

1. Create a builder for a single batch operation.
2. Use setNoParent() so it does not inherit an arbitrary message context as parent.
3. Extract context from each message.
4. Only add a link when SpanContext is valid.
5. Add links before startSpan().
6. Start the span and process the batch within Scope.
7. End the span even if processing encounters an error.

If the batch is empty or no message carries a valid context, the span can still be created to measure the batch operation; it simply has no source links. Do not add links to invalid SpanContexts.

### 3.3 Link attributes and cardinality limits

Link attributes can help distinguish the roles of links. For example, batch.item.index indicates the message's position in the batch. Pick meaningful, small attributes. Do not add full message payloads or highly variable values if the backend must index them.

A span link already contains the Trace ID and Span ID of the source span. You do not need to manually copy these IDs into attributes. If you need to associate a message ID for lookup, evaluate storage, authorization, and sensitive-data policies before recording.

## 4. Links must be added before startSpan

An important detail of the Java API is that addLink belongs to SpanBuilder, so links must be provided before calling startSpan(). Once the span has been created, the builder no longer controls the running span.

Correct sequence:

~~~java
SpanBuilder builder = tracer.spanBuilder("batch.process")
    .setNoParent()
    .setSpanKind(SpanKind.CONSUMER);

builder.addLink(sourceSpanContext);

Span span = builder.startSpan();
~~~

There is no equivalent operation to call span.addLink(...) on an already-started span in this API. If source relationships are only discovered after the span is running, consider redesigning when the span is created or representing that information with an appropriate event/attribute. Avoid creating a dummy span just to attach late links.

### 4.1 Why can link timing affect sampling?

The sampler is invoked when a span is created. Information available at that point can include parent context, SpanKind, name, attributes, and links supplied to the builder. A custom sampler can use links to decide whether to record the span.

Therefore, if a sampling policy needs to know which traces a batch originates from, links must be added before startSpan(). Adding links after sampling has already decided is too late. Default samplers do not necessarily inspect links to decide; this capability is for custom policies.

### 4.2 Links do not replace context propagation

Propagation transfers context across process boundaries so the receiving service can continue the trace. Links only describe relationships between spans that already have context. Without injecting/extracting context, the receiving service will not have the source SpanContext to add a link.

For HTTP or messaging, use the configured TextMapPropagator standard, usually W3C Trace Context. Do not manually parse the traceparent header using string operations and do not fabricate IDs.

## 5. Choosing the right span start time

By default, startSpan() records the start time near when the API is called. setStartTimestamp(...) allows specifying a different start time when the application knows the actual operation started earlier.

This is useful when instrumentation code creates the span later than the event the span represents, for example:

- A callback is only invoked after a task has already begun.
- A system receives events that already carry a source timestamp.
- A batch is accumulated first, and instrumentation creates the span afterward using the stored start time.
- An adapter receives the start time from an external API or system.

### 5.1 setStartTimestamp with epoch time

The Java API lets you set the start time using a timestamp and unit:

~~~java
import java.util.concurrent.TimeUnit;

Span span = tracer.spanBuilder("checkout.calculate")
    .setStartTimestamp(startedAt.toEpochMilli(), TimeUnit.MILLISECONDS)
    .startSpan();
~~~

In the example, startedAt is the Instant saved when the operation actually began. The timestamp must represent epoch time (wall-clock calendar time), not a relative counter from an arbitrary clock.

You can also end the span with an actual completion time if instrumentation observes completion late:

~~~java
span.end(finishedAt.toEpochMilli(), TimeUnit.MILLISECONDS);
~~~

Use the same clock domain and consistent units for start and end. If you only need to measure duration inside one process, you can use System.nanoTime() to compute elapsed duration for metrics; never pass System.nanoTime() values directly as span timestamps because they are not epoch times.

### 5.2 Example creating a span after a task has started

Suppose an order-processing callback runs after the system already recorded when the work started. You can pass that Instant along with the task:

~~~java
import java.time.Instant;
import java.util.concurrent.TimeUnit;

public void onTaskStarted(Task task) {
    Instant startedAt = Instant.now();

    scheduler.submit(() ->
        completeTask(task, startedAt)
    );
}

private void completeTask(Task task, Instant startedAt) {
    Span span = tracer.spanBuilder("orders.complete-task")
        .setStartTimestamp(
            startedAt.toEpochMilli(),
            TimeUnit.MILLISECONDS
        )
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        orderService.complete(task);
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
~~~

This example is appropriate when startedAt is the exact start time of the operation the span is meant to describe. If wait time in the scheduler is not part of the measured operation, record the timestamp when the worker actually starts processing instead of when the task was enqueued. You can create a separate span for queue wait if you need to observe wait time separately.

## 6. Choosing timestamps based on operation semantics

You should not always use the earliest event timestamp the system knows. Identify which phase the span describes.

| Span describes | Start time to choose | Reason |
|---|---|---|
| HTTP server request | Time server receives the request | Measures request processing time in the service |
| Queue consumer processing | Time consumer begins processing the message | Measures consumer execution time |
| Queue wait | Time message was enqueued | Measures wait time in queue if sufficient data exists |
| Batch processing | Time batch processing operation begins | Measures the exact batch operation scope |
| Callback completing an earlier task | Time task actually started, if reliably stored | Avoids artificially shortening span duration due to late span creation |

With messaging, producer and consumer timestamps can come from two different hosts. If the two hosts' clocks are skewed, using publish time as start and consume time as end can produce inaccurate or negative durations. A clearer model is creating separate producer and consumer spans, propagating context or linking per actual relationships, and measuring queue delay using metrics or timestamps with proper clock synchronization.

### 6.1 Do not confuse timestamps with elapsed time

These two concepts differ:

- **Timestamp** is a point on the wall-clock calendar timeline, typically expressed relative to epoch. It is used to set a span's start/end.
- **Elapsed time** is the interval between two events within the same process. It should be measured using a monotonic clock such as System.nanoTime().

Example measuring duration with a monotonic clock:

~~~java
long startedNanos = System.nanoTime();

try {
    paymentGateway.authorize();
} finally {
    long elapsedNanos = System.nanoTime() - startedNanos;
    double elapsedSeconds = elapsedNanos / 1_000_000_000.0;
    authorizationDuration.record(elapsedSeconds);
}
~~~

Do not use System.currentTimeMillis() to compute elapsed intervals when a monotonic clock is available, because the system clock can be adjusted. Conversely, do not use System.nanoTime() as an absolute span timestamp.

### 6.2 Precision and clock synchronization

Instant.toEpochMilli() rounds precision down to milliseconds. If a system requires higher resolution and the API/version supports nanosecond timestamps, convert carefully to epoch nanoseconds to avoid overflow. Even with high resolution, clocks across hosts can still drift.

To compare timestamps across services:

- Synchronize host time using infrastructure time-sync mechanisms.
- Do not derive queue duration from two hosts' timestamps without accounting for clock skew.
- Use start/end of each span in the same process for local duration.
- Use dedicated metrics for queue latency when tracking wait-time distributions.

## 7. Combining addLink and timestamps in a batch consumer

A batch consumer may both need to link to multiple producer spans and set a timestamp reflecting when batch processing began. Both pieces of information are supplied to the builder before creating the span:

~~~java
Instant batchStartedAt = batch.startedAt();

SpanBuilder builder = tracer.spanBuilder("orders.consume-batch")
    .setNoParent()
    .setSpanKind(SpanKind.CONSUMER)
    .setStartTimestamp(
        batchStartedAt.toEpochMilli(),
        TimeUnit.MILLISECONDS
    );

for (int i = 0; i < batch.messages().size(); i++) {
    Context sourceContext = extractContext(batch.messages().get(i));
    SpanContext source = Span.fromContext(sourceContext).getSpanContext();

    if (source.isValid()) {
        builder.addLink(
            source,
            Attributes.of(
                AttributeKey.longKey("batch.item.index"),
                (long) i
            )
        );
    }
}

Span span = builder.startSpan();
try (Scope scope = span.makeCurrent()) {
    process(batch);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

In the example, batch.startedAt() must be the start time matching the span's scope. If the batch was assembled from messages with varying publish times, do not pick the earliest publish timestamp as the consumer span's start time unless the span is explicitly defined to measure the full batch lifecycle from the first message. Normally, a consumer span should measure the phase where the consumer actually processes; queue delay is measured separately.

## 8. Sampling and link counts

A span can carry multiple links, though you should not put thousands or millions of links on a single batch span. High link counts increase span size, bandwidth, memory, and storage cost. For very large batches, consider limiting batch size, sampling, or using an alternative aggregate observability model.

The sampler receives link information at span creation time. If a custom sampler needs to retain a batch whenever one of the source spans has an important attribute, links must be added before startSpan(). However, the sampler itself must bound its cost and should not scan or process large payloads.

Head sampling decides early in the SDK. Tail sampling at the Collector can select traces based on received data, though spans of the same trace must be routed properly by design. A link between two traces does not automatically merge them into a single trace in the backend; it creates a reference relationship that observability tools can display or navigate if supported.

## 9. Common errors

| Symptom | Possible cause | Fix |
|---|---|---|
| Batch span has only one arbitrary parent | Picking one message context as parent for the whole batch | Use setNoParent() and add links for each source context |
| Links missing in trace | Calling addLink after startSpan() or invalid source context | Add links on builder before start and verify SpanContext.isValid() |
| Span not kept by sampler | Links added after sampler decision point | Declare links before startSpan() |
| Trace splits at single-message consumer | Failing to extract and propagate parent context | Use propagator and setParent(extractedContext) |
| Span duration negative or huge | Mixing timestamps from skewed hosts or wrong clock | Use timestamps from the right clock domain; measure local duration with monotonic clock |
| Span starts later than real operation | Span created after callback or completion runs | Save actual start time and use setStartTimestamp |
| Span contains too much data | Adding too many links or large link attributes | Bound batch size, keep attributes small and stable |
| Unreasonable queue latency | Using producer timestamp as consumer span start ignoring clock skew | Separate producer/consumer spans and measure queue delay separately |

Principles to remember:

- Use parent-child for execution flows with direct relationships.
- Use links for reference relationships, fan-in, or multiple independent sources.
- Call SpanBuilder.addLink before startSpan().
- Validate SpanContext before adding a link.
- Choose timestamps according to the scope of work the span represents.
- Use epoch timestamps for start/end and monotonic clocks for elapsed duration.
- Do not mix timestamps from multiple hosts without controlling clock skew.
- Limit link count and link attribute sizes.

## 10. Workflow for choosing relationships and timing

When instrumenting an asynchronous or batch flow in Java/Spring Boot, answer these questions:

1. Is the new operation truly a sub-task of an active span? If yes, propagate context and use parent-child.
2. Does the new operation have multiple independent sources or just need to reference another trace? If yes, create a new span and use links.
3. Does a sampling policy need to inspect links before deciding? If yes, add links to the builder before starting.
4. Does the span describe wait time, processing time, or the full task lifecycle? Choose the start time matching that exact scope.
5. Are timestamps from the same clock domain or across multiple hosts? If multiple hosts, assess time synchronization and skew.
6. Do you need only duration or an absolute timestamp? Use a monotonic clock for duration and epoch timestamps for span start/end.
7. Does the batch have too many sources? Limit link count and avoid putting payloads into link attributes.

addLink lets OpenTelemetry describe relationships between operations without forcing them into a parent-child tree. setStartTimestamp lets spans reflect actual start times when instrumentation creates spans late. When both capabilities are used with clear semantics, traces for batches, workers, and messaging become easier to understand while supporting accurate sampling and diagnostics in Java/Spring Boot systems.
