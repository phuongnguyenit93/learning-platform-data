# Distinguishing Attributes, Events, and Child Spans

When designing traces for a Java/Spring Boot application, a span can describe an order processing operation while many details happen inside that operation. OpenTelemetry provides three ways to represent these details: **attributes** describe characteristics of the span, **events** record occurrences at a point in time inside the span, and **child spans** represent sub-operations with their own duration and lifecycle.

Choosing the right representation keeps traces readable and answers diagnostic questions. If every minor milestone becomes a span, the trace gets too deep. If one attribute is overwritten repeatedly over time to track state, event history is lost. If an important database or HTTP call is recorded only as an event, there is no standalone duration to show where slowness occurred.

## 1. Three Representations, Three Purposes

| Element | Description | Has its own timestamp? | Has its own duration? | Answers |
|---|---|---:|---:|---|
| Span attributes | Key-value pairs describing the span or operation | No; values attach to the span | No | What characteristics does this operation have? |
| Span events | Milestones occurring during the span's lifecycle, with a timestamp and optional attributes | Yes | No; an event is a point in time | What happened while the operation was running? |
| Child spans | Sub-operations with independent spans and lifecycles, linked parent-child | Yes | Yes | Which sub-step took time or failed? |

```mermaid
flowchart TD
    P[Span: orders.process] --> A[Attributes: order.channel, order.priority]
    P --> E1[Event: validation.started]
    P --> C[Child span: inventory.reserve]
    C --> C1[Attributes: inventory.warehouse]
    C --> E2[Event: reservation.confirmed]
    P --> E3[Event: order.persisted]
```

A single span can contain all three simultaneously. They are not mutually exclusive: attributes describe context, events mark milestones inside the operation, and child spans separate sub-tasks that need independent timing or diagnosis.

## 2. Attributes: Describing Operation Characteristics

An attribute is a typed key-value pair attached to a span to describe the context or outcome of an operation. For example, on an `orders.process` span, attributes might include:

- `order.channel = "web"`: order intake channel.
- `order.priority = "express"`: priority level.
- `customer.type = "business"`: customer segment if allowed to be recorded.
- `payment.method = "card"`: payment method.

These values answer "what kind of request is this span related to?" or "under what conditions was the operation executed?". They are not intended to depict a sequence of changes over time.

In OpenTelemetry Java, attributes can be set when building a span with `SpanBuilder` or updated after the span starts with `span.setAttribute(...)`:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;

Span span = tracer.spanBuilder("orders.process")
        .setAttribute("order.channel", "web")
        .setAttribute("order.priority", "express")
        .startSpan();

try {
    span.setAttribute("payment.method", "card");
    processOrder();
} finally {
    span.end();
}
```

When the same key is set multiple times, the current attribute value is updated; the span does not retain a history of previous values. If you need to record multiple state transitions or occurrences, use events. If each phase is an independent operation requiring duration measurement, use child spans.

### Setting Attributes at Span Creation vs. After Start

Setting known attributes on `SpanBuilder` makes the data available as soon as the span is created. This is especially important if a custom sampler inspects initial attributes to make head sampling decisions. Attributes only known after the operation starts can be set with `setAttribute` once values become available.

Attributes do not replace Resource. `service.name` and `service.version` describe the telemetry source and belong on Resource; `order.channel` describes a specific operation and belongs on the span. Using the right scope ensures spans aggregated from multiple services still identify their originating service.

### Rules for Choosing Attributes

- Use clear, stable names and follow Semantic Conventions when a standard attribute fits.
- Keep the data type for a given key consistent across telemetry emissions.
- Only record values needed for querying or diagnosis; avoid serializing large objects into JSON strings.
- Do not record tokens, passwords, payment details, or sensitive personal information.
- Limit attribute sizes and counts to prevent traces from becoming too large.

Span attributes can hold higher-variety values than metric attributes, yet every value still increases telemetry size and can risk exposing data. Do not record `order.id`, emails, or full URLs by default; only record identifiers when there is a clear diagnostic need, data policies permit it, and appropriate controls are in place.

## 3. Events: Recording Milestones Inside a Span

An event is a named, timestamped record within a span's lifecycle. An event can carry its own attributes to describe event details. It fits significant milestones occurring within the same operation, but an event itself has no duration and creates no additional span.

Examples during order processing:

- `validation.started`: data validation started.
- `coupon.applied`: discount code applied.
- `inventory.reservation.confirmed`: inventory reservation confirmed.
- `order.persisted`: order was saved.

In Java, use `span.addEvent(...)`:

```java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.trace.Span;

Span span = Span.current();

span.addEvent("coupon.applied", Attributes.of(
        AttributeKey.stringKey("coupon.type"), "seasonal",
        AttributeKey.booleanKey("coupon.stackable"), false));

span.addEvent("order.persisted");
```

The SDK assigns a timestamp to the event when `addEvent` is called. The API also has overloads accepting an explicit timestamp; use them only when the timestamp truly represents when the event occurred and adheres to the API's time conventions. Do not fabricate arbitrary timestamps to reorder events.

### When to Use Events Instead of Attributes?

Suppose an order goes through three states: `created`, `validated`, `persisted`. If the same `order.state` attribute is set three times, the final span data retains only the last value. When you need to see the state transition milestones, events are a better fit:

```java
span.addEvent("order.created");
validateOrder();
span.addEvent("order.validated");
persistOrder();
span.addEvent("order.persisted");
```

Events are suitable for notable milestones, not for every log line or minor step. A span with too many events makes the trace large and hard to read. If you need to record high-frequency repetitive info or search individual records, consider structured logs or another appropriate signal.

## 4. Child Spans: Separating Sub-Operations with Independent Duration

A child span is a span created while another span is current or explicitly passed as parent. A child span has its own `SpanContext`, name, attributes, events, status, and start/end times. It measures the duration of a meaningful piece of work within a larger operation.

For example, `orders.process` might create child spans for:

- `inventory.reserve`: calling the inventory service to reserve stock.
- `payment.authorize`: requesting authorization from the payment gateway.
- `orders.persist`: saving the order to the database.

Each child span shows the duration and outcome of that piece of work. When a trace reveals `payment.authorize` taking unusually long, operators can pinpoint the slowdown without guessing from an event.

Java example:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class OrderWorkflow {
    private final Tracer tracer;

    public OrderWorkflow(Tracer tracer) {
        this.tracer = tracer;
    }

    public void processOrder(String orderId, String channel) {
        Span parent = tracer.spanBuilder("orders.process")
                .setSpanKind(SpanKind.INTERNAL)
                .setAttribute("order.channel", channel)
                .startSpan();

        try (Scope parentScope = parent.makeCurrent()) {
            parent.addEvent("order.validation.started");
            validateOrder(orderId);
            parent.addEvent("order.validation.completed");

            Span child = tracer.spanBuilder("inventory.reserve")
                    .setSpanKind(SpanKind.CLIENT)
                    .startSpan();
            try (Scope childScope = child.makeCurrent()) {
                child.setAttribute("inventory.operation", "reserve");
                reserveInventory(orderId);
                child.addEvent("inventory.reservation.confirmed");
            } catch (RuntimeException exception) {
                child.recordException(exception);
                child.setStatus(StatusCode.ERROR);
                throw exception;
            } finally {
                child.end();
            }

            persistOrder(orderId);
            parent.addEvent("order.persisted");
        } catch (RuntimeException exception) {
            parent.recordException(exception);
            parent.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            parent.end();
        }
    }

    private void validateOrder(String orderId) { /* ... */ }
    private void reserveInventory(String orderId) { /* ... */ }
    private void persistOrder(String orderId) { /* ... */ }
}
```

In this example, `parent.makeCurrent()` allows the child span to inherit the context of `orders.process`. `child.makeCurrent()` makes the inventory span current during the inventory service call. When the child `Scope` closes, the parent span's context is restored; `child.end()` ends the inventory span independently. After the entire workflow completes, `parent.end()` ends the parent span.

In a Spring Boot application already using the Java agent, HTTP client or JDBC instrumentation may automatically create spans for those calls. Before creating a manual child span around the same operation, check whether the agent already creates a span to avoid two spans describing the same call. You can add a higher-level business span if it provides a distinct meaningful boundary.

## 5. Choosing Between Attribute, Event, and Child Span

Start from the question to answer:

| Diagnostic question | Appropriate representation | Example |
|---|---|---|
| What category does this operation belong to? | Attribute | `order.channel=web` |
| When did a key milestone occur? | Event | `coupon.applied` |
| How long did a sub-task take? | Child span | `payment.authorize` |
| Did a value change multiple times during the operation? | Event per change; attribute if only the final state matters | `order.status.changed` with `from`/`to` |
| Multiple independent tasks contributing to one result? | New span with links when relationship is not parent-child | Processing a batch from multiple messages |

A practical rule of thumb:

- **Attribute** for "characteristics".
- **Event** for "milestones".
- **Child span** for "work with duration".

Do not create a child span just to record a note like "coupon applied"; an event is more suitable. Do not record payment call duration in a `payment.duration` attribute if independent latency analysis is needed; a child span is more suitable. Do not create a `request.started` event if the span already captures the request start time and the event adds no diagnostic value.

## 6. Parent-Child Is Not the Only Relationship Between Spans

In asynchronous processing, fan-in, or batching, a span may relate to multiple source contexts without having a single parent that accurately reflects the business relationship. OpenTelemetry supports **span links** to express relationships between spans without forcing them into a parent-child tree.

For example, a worker aggregates a batch from multiple messages. Each message has its own trace context. The batch-processing span can be a new span that creates links to each message's context. Links are also useful when a task is triggered by multiple causes or when causal relationships do not match a direct parent.

Do not use links in place of ordinary child spans. If an operation is a sub-task executed within the scope of a parent request, parent-child is usually the clearest model. Use links when relationships among tasks are associative rather than ownership or temporal containment.

## 7. Attributes and Events Should Follow Semantic Conventions

OpenTelemetry Semantic Conventions define consistent names and meanings for attributes in HTTP, database, RPC, messaging, and other domains. When an applicable convention exists, use the exact name, data type, and meaning rather than inventing a similar key.

For custom business attributes, use a clear namespace such as `order.channel`, `payment.method`, or `inventory.warehouse`. Event names should describe what happened, typically using a consistent format across the system, such as `order.validation.completed` or `inventory.reservation.confirmed`. Document event meanings and attributes so services follow the same conventions.

Both span attributes and event attributes must maintain stable data types. Never use the same key as a number in one place and a string in another. Do not stuff sensitive data into spans or events merely because the backend can store it. Baggage and context propagated across services must be controlled separately; an attribute on a span is not automatically propagated to other services.

## 8. Keeping Traces Useful and Cost-Effective

Traces can become oversized if every internal method creates a child span or every log line becomes an event. Span design must balance detail with readability and processing cost:

- Create spans for meaningful boundaries: requests, service calls, database operations, or independent business steps needing latency measurement.
- Use events for key milestones within the same operation, rather than recording every execution line.
- Use attributes for data needed to filter or group traces; prefer stable keys with diagnostic value.
- Avoid repeating the same data across parent, child, and events without a specific querying purpose.
- Limit attribute/event sizes and counts; review SDK and Collector limit configurations.
- Do not assume sampling reduces instrumentation cost to zero; span creation and attribute computation code may still run before data is dropped.

In particular, metrics are much more sensitive to high-cardinality grouping dimensions. Avoid putting transaction identifiers into metric attributes; in traces, record identifiers only when there is a clear investigative goal and data protection policies allow it.

## 9. Diagnosing Poor Design

| Symptom in trace | Possible cause | Improvement |
|---|---|---|
| Parent span has too many tiny child spans | Instrumenting every method or trivial operation | Keep spans for business/technical boundaries worth measuring |
| Cannot tell which states an operation passed through | Only keeping a final state attribute | Record events for state transition milestones needing investigation |
| Cannot tell which part was slow | Only using events for service/database calls | Create child spans for operations with independent duration |
| Trace has many repetitive events, hard to read | Using events instead of logs or recording every loop iteration | Pick meaningful milestones; move repetitive details to appropriate logs/metrics |
| Two identical spans for the same call | Overlapping auto-instrumentation and manual instrumentation | Inspect existing instrumentation; keep one span per boundary |
| Batch span has misleading parent | Forcing multiple source messages into one parent | Create an appropriate span and use links to source contexts |

When reviewing a trace, read from the root span down through child spans and ask: does each span represent an operation with its own duration; does each event record a milestone worth knowing; does each attribute describe a characteristic needed for filtering? If you cannot answer one of these questions, remove or change its representation to make the trace clearer.

## Design Checklist

- [ ] Attributes describe span characteristics and maintain consistent data types.
- [ ] Events record meaningful milestones with clear names and necessary attributes.
- [ ] Child spans represent sub-work with duration or outcomes needing independent diagnosis.
- [ ] Parent-child relationships are created from current context or an explicitly passed parent.
- [ ] Scopes are properly closed and all spans are ended at the right time.
- [ ] Links are used when the relationship is not a natural parent-child tree.
- [ ] Semantic Conventions are applied to standard attributes; custom fields are namespaced.
- [ ] Spans/events are not overly granular or duplicated with auto-instrumentation.
- [ ] Sensitive data and telemetry size are controlled.

Attributes tell what characteristics an operation has, events tell which milestones occurred, and child spans tell what sub-work was done and how long it took. Choosing the right representation preserves business context in traces while pinpointing exactly which step slowed down or failed in Java/Spring Boot execution flows.
