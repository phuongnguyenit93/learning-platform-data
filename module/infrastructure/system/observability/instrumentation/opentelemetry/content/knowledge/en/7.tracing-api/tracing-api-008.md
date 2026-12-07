# Recording Milestones with addEvent

A span in OpenTelemetry describes an operation with a start time and an end time. While that operation runs, the application may go through several notable milestones: starting input validation, receiving a response from the inventory service, retrying a call, or moving to payment confirmation. Looking only at the span's total duration tells operators how long the operation took, but not when important events occurred.

`Span.addEvent` lets you record a **timestamped event occurring within the span's lifecycle**. An event belongs to the current span, with a name, timestamp, and optional attributes. When viewing a trace, operators can place those milestones along the span timeline to understand execution progress without creating a child span for every minor state transition.

## Where do Events sit in the trace model?

A trace consists of spans with parent-child relationships. Each span represents a unit of work with a duration; an event marks a meaningful point in time within that unit of work.

```text
Trace: POST /orders
└── Span: order.create ------------------------------
    | start                                          | end
    |                                                |
    |-- Event: order.validation.started              |
    |-- Event: order.validation.completed            |
    |-- Event: inventory.reservation.requested       |
    |-- Event: inventory.reservation.completed      |
    |-- Event: order.persisted                       |
```

An event has no duration of its own and is not a child span. It does not open a new unit of work; it records something that happened inside an existing span. If a sub-operation has significant duration or needs independent tracking, create a child span. If you only need to mark a state change or a milestone in a workflow, an event is usually more appropriate.

## Structure of a span event

An event typically has three parts:

| Component | Meaning | Example |
| --- | --- | --- |
| Name | Describes the event type; should stay stable across runs. | `inventory.reservation.completed` |
| Timestamp | When the event occurred. | `2026-12-05T08:30:00Z` |
| Attributes | Extra details about the event at that moment. | `inventory.result=reserved` |

The event name describes what happened; attributes provide details needed to understand that milestone. Avoid putting dynamic values such as order codes or user IDs into event names. If identifying data is needed for diagnosis and security policies allow it, use an appropriate attribute rather than creating countless distinct event names.

## Using Span.addEvent in Java

The OpenTelemetry Java API provides commonly used overloads:

```java
span.addEvent("order.validation.completed");

span.addEvent(
        "inventory.reservation.completed",
        Attributes.of(
                AttributeKey.stringKey("inventory.result"), "reserved"));

span.addEvent(
        "payment.authorization.requested",
        Attributes.of(AttributeKey.stringKey("payment.provider"), "gateway-a"),
        Instant.now());
```

The first call records only the event name; the SDK assigns the timestamp at call time. The second adds attributes. The third passes an explicit timestamp via `Instant`, which is useful when the application already has an event time from another source or needs to record the milestone according to a known clock. Only use an explicit timestamp when the time semantics are clear; avoid synthesizing timestamps from unreliable data.

Events are added to a recording span. Therefore, call `addEvent` before ending the span and within the operation's proper context. If the span is not recording or was dropped by sampling, events may not appear in the data exported to the backend.

## Example in a Spring Boot workflow

Suppose `order-service` processes an order creation request. The `order.create` span describes the entire operation; events mark the validation and stock reservation steps. The example below assumes `Tracer` is configured and injected into the Spring bean via the OTel SDK or Java agent.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class OrderWorkflow {
    private final Tracer tracer;
    private final InventoryClient inventoryClient;

    public OrderWorkflow(Tracer tracer, InventoryClient inventoryClient) {
        this.tracer = tracer;
        this.inventoryClient = inventoryClient;
    }

    public void createOrder(int itemCount) {
        Span span = tracer.spanBuilder("order.create")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.addEvent("order.validation.started");
            validateOrder(itemCount);
            span.addEvent("order.validation.completed");

            span.addEvent("inventory.reservation.requested",
                    Attributes.of(AttributeKey.longKey("order.item_count"),
                            (long) itemCount));
            inventoryClient.reserve(itemCount);
            span.addEvent("inventory.reservation.completed",
                    Attributes.of(AttributeKey.stringKey("inventory.result"),
                            "reserved"));
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void validateOrder(int itemCount) {
        if (itemCount <= 0) {
            throw new IllegalArgumentException("itemCount must be positive");
        }
    }
}
```

In this example:

- `order.create` is a span with duration representing the whole order-creation step.
- `order.validation.started` and `order.validation.completed` mark two milestones of the validation step.
- `inventory.reservation.requested` and `inventory.reservation.completed` record inventory reservation progress.
- `order.item_count` and `inventory.result` are event attributes describing the context of each milestone.
- `makeCurrent()` places the span into context so instrumentation invoked inside can create child spans with the right relationship.
- `recordException` records exceptions and `setStatus(ERROR)` marks the span as failed; `finally` guarantees the span ends.

If `InventoryClient` is already instrumented by the Java agent, the HTTP call may create a child `CLIENT` span. The `inventory.reservation.requested` and `inventory.reservation.completed` events remain useful because they express the business meaning wrapping that technical call. Avoid creating an extra manual span just to duplicate the exact HTTP span created by the agent.

## Choosing between an event and a child span

Choose based on the question operators need to answer:

| Scenario | Recommended | Reason |
| --- | --- | --- |
| Marking start or completion of input validation | Event | It is an instantaneous milestone within the parent operation. |
| Recording a cache hit or cache miss | Event | Usually an instant result explaining the span's behavior. |
| An HTTP call to another service | Child span (usually created by client instrumentation) | Has its own duration, endpoint, result, and dependency relationship. |
| A database query with duration | Child span | Needs its own timing and result measurement for the DB call. |
| A long-running business step needing independent analysis | Child span | Has its own start/end boundaries. |
| A retry attempt executed | Event or child span depending on goal | An event marks the retry milestone; a child span fits if measuring attempt duration. |

Events add detail without making the span tree too deep. However, if you record every loop iteration or every processed element as an event, the span may accumulate too many events and become hard to read. For high-volume iterative work, use metrics to aggregate counts or selectively create child spans for calls requiring investigation.

## Event attributes and span attributes

Span attributes describe the whole operation or general context of the span. Event attributes describe the specific event milestone. For example, `service.name` belongs to Resource; `http.request.method` can describe the request span; and `inventory.result` can describe the outcome at the `inventory.reservation.completed` event.

Place attributes at the smallest scope that still satisfies query needs:

- Attributes constant across the entire operation go on the span.
- Details true only at one milestone go on the event.
- Numbers needing aggregation over time are recorded with metrics.
- Event details needing independent search or verbose content may fit logs, correlated with trace context when needed.

Prefer Semantic Conventions when standard attributes exist. For custom business attributes, pick clear names, stable data types, and consistency across services. Do not record tokens, passwords, payment data, or personal information in event attributes. Do not put unique identifiers into event names; high-cardinality names make traces harder to search and increase storage costs.

## Timestamps and event ordering

When no timestamp is passed, the API records the time when `addEvent` is called. If the application passes an `Instant`, the event uses the specified timestamp. This is helpful when the application receives a callback or message carrying a reliable timestamp and wants to represent when the event actually occurred rather than when the callback was processed.

When using timestamps from another system, understand the clock source, time zone, and precision. Clocks across machines can drift; event timestamps do not automatically correct clock skew. When comparing events across services, combine trace context, timestamps, and system info to interpret accurately.

Do not use events as a substitute for duration. If you need to know how long stock reservation took, create a span for the reservation operation or use the client span created by instrumentation. Two events marking `requested` and `completed` only show two points in time; backends do not necessarily compute their duration the way they compute a span's duration.

## Recording exceptions

When an operation throws an exception, the OTel Java API provides `span.recordException(exception)` to record the exception as an event following exception conventions. Normally, use this API instead of manually creating an event named `exception` with custom attributes, because the API standardizes the representation.

```java
try {
    paymentClient.authorize();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
}
```

`recordException` does not automatically decide that every exception must turn the span into ERROR; application code must set status according to operation semantics. For instance, a valid business-rule rejection might not be a technical error. Avoid calling `recordException` and then creating a duplicate exception event with the same stack trace.

## Sampling and event limits

Events are stored with the span. If a span is dropped by sampling or is non-recording, events cannot be exported independently as a standalone trace. Therefore, when designing sampling, consider retaining traces containing important events such as retries, errors, or state transitions.

The SDK may enforce limits on the number of events per span and attribute sizes to control memory and telemetry volume. If an application adds too many events, some events may be dropped according to configured limits. Exact property names and limits depend on the SDK version; check the `SpanLimits` configuration of the version in use and monitor indicators of dropped data if available.

Do not use events to record high-frequency operations. A trace with thousands of events can consume excessive memory and bandwidth and make trace UIs hard to use. Use metrics for aggregate statistics; use logs for events requiring rich detail; use events for a handful of meaningful milestones in a span's lifecycle.

## Verifying events at the Collector

When an application exports OTLP to an OpenTelemetry Collector with a debug exporter, events appear inside the printed span section. You can verify in steps:

1. Trigger a request passing through the operation that calls `addEvent`.
2. Inspect Collector logs and locate the `order.create` span.
3. Check the `Events` list in the span for `order.validation.started`, `inventory.reservation.requested`, and corresponding milestones.
4. Confirm event timestamps fall within the span's start and end interval.
5. Verify event attributes have the expected values and data types.
6. With a test exception, verify the exception event and span status reflect the actual outcome.

Example output structure may resemble:

```text
Span: order.create
  TraceID: ...
  SpanID: ...
  Events:
    - Name: order.validation.started
      Time: ...
    - Name: inventory.reservation.requested
      Attributes:
        order.item_count: 2
      Time: ...
    - Name: inventory.reservation.completed
      Attributes:
        inventory.result: reserved
      Time: ...
```

Exact display formatting depends on the Collector and backend. What matters is confirming that events are attached to the right span, have sensible order/timestamps, and carry accurate attributes. If events are missing, check whether the span is recording, whether `addEvent` runs before `span.end()`, whether the exporter sends traces, and whether the Collector receives them.

## Common design mistakes

- **Creating spans for every small milestone:** makes the trace tree deep with unnecessary spans. Use events for instantaneous milestones within a parent span.
- **Recording everything as events:** creates spans bloated with events, hard to read and costly. Pick milestones that aid diagnosis.
- **Putting dynamic values in event names:** makes names unstable and hard to aggregate. Keep names fixed and move appropriate details into attributes.
- **Using events instead of metrics:** events are unsuitable for high-volume time-series aggregation. Use counters or histograms for aggregated metrics.
- **Calling addEvent after the span ends:** the event is no longer within the valid recording lifecycle of the span. Add events before `end()`.
- **Recording duplicate exceptions:** use `recordException` and set status by semantics; avoid emitting identical extra events.
- **Ignoring sampling and limits:** events may not be retained or may be truncated by SDK limits. Account for sampling and SpanLimits during design.

`Span.addEvent` is well-suited for recording significant milestones inside an ongoing operation. When used properly, events help a trace show not only how long an operation lasted, but also when noteworthy steps occurred. In Java/Spring Boot applications, place events at business state transitions relevant to troubleshooting, keep names stable, add attributes selectively, and verify events appear on the right span in the Collector or backend.
