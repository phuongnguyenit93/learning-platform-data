# Choosing Span Boundaries by Meaningful Operations

When instrumenting a Java/Spring Boot application, not every method call needs a span. If you create a span for every getter, setter, or small helper call, the trace will have too many nodes and make it hard to tell what is actually slowing down the request. Conversely, if you create only one span for the entire request, operators can tell how long the request took, but cannot identify which business step or dependency call caused the latency.

Span design is about choosing work boundaries that help explain application behavior. A span should represent a named, timed operation that is useful for diagnosis: receiving a request, creating an order, calling an inventory service, querying a database, or processing a message. Spans with parent-child relationships form a tree that describes the execution flow. Good design balances detail, trace readability, and telemetry collection cost.

## What Questions Do Spans Answer?

A span represents a unit of work over a time interval. It has a start time, an end time, a name, a kind, a context, attributes, events, and a status. When multiple spans are linked together, a trace helps answer:

- Which components did the request or task pass through?
- Which step took the most time?
- Which operation called an external service or dependency?
- At which boundary did an error occur?
- Did the processing steps run sequentially or overlap?

A span is useful when its duration and outcome help analyze a unit of work. For example, `order.create` describes the order creation operation; `inventory.reserve` describes the stock reservation call; `postgresql.query` or a DB span created by library instrumentation describes a database query. These names describe the work more clearly than a generic span named `process` or `execute`.

## Choosing Boundaries by Unit of Work

Start from the business flow and identify steps that can be explained independently. A boundary is usually worth instrumenting when it has at least one of the following characteristics:

- Has a significant enough duration to affect overall latency.
- Calls an external component such as an HTTP service, database, message broker, or cache.
- Can fail independently and needs root-cause identification.
- Represents a business step that the operations team needs to understand.
- Is a work handoff point between threads, processes, or services.

Example order creation flow:

```mermaid
flowchart TD
    A[POST /orders] --> B[order.create]
    B --> C[order.validate]
    B --> D[inventory.reserve]
    D --> E[HTTP call inventory-service]
    B --> F[order.persist]
    F --> G[Database call]
```

The diagram illustrates the units of work that may appear in a trace. `POST /orders` is typically a server span created by HTTP instrumentation; `inventory.reserve` can be a manual business span; HTTP and database calls may already be automatically instrumented by the agent. Before adding a span, check existing spans to avoid instrumenting the same operation twice.

## Parent-Child Span Trees Reflect Processing Structure

A child span should sit under the parent span representing the unit of work that initiated it. For example, `order.create` is a child span of the HTTP server request; `inventory.reserve` is a child span of `order.create`; an HTTP client span created by a library can be a child span of `inventory.reserve`.

```text
Trace: POST /orders
└── SERVER: POST /orders
    └── INTERNAL: order.create
        ├── INTERNAL: order.validate
        ├── INTERNAL: inventory.reserve
        │   └── CLIENT: HTTP GET /inventory/{sku}
        └── INTERNAL: order.persist
            └── CLIENT: database INSERT order
```

Parent-child relationships help viewers distinguish the duration of the overall operation from the duration of each internal step. A parent span's duration normally encompasses its child spans; do not sum parent and child durations as independent intervals, as that double-counts time.

Do not build span trees mechanically mirroring class structure or the call stack. The goal is to describe meaningful work and dependencies. One Java class can contain multiple business operations, and one business operation can span multiple classes.

## When to Use a Span, Event, Metric, or Log?

Telemetry signal types complement each other, but serve different questions:

| What to record | Appropriate approach | Example |
| --- | --- | --- |
| An operation with its own duration and outcome | Span | `inventory.reserve` |
| An instantaneous milestone within a running span | Span event | `inventory.reservation.completed` |
| Total operation count or duration distribution across many requests | Metric | `orders.created`, `order.processing.duration` |
| Event details requiring rich content and context | Log | `inventory reservation rejected` |

Do not create a span for every minor state change if you only need to mark a point in time; use an event. Do not create a span for every counter increment; use a metric. If you need to record detailed information for independent searching, use logs with trace context. Choosing the right data type keeps traces from bloating and enables efficient backend aggregation.

Logs supplement event content and detailed context; when logs carry `trace_id` or `span_id`, operators can pivot from a span to the related log records. Therefore, spans should focus on duration and work structure, while logs store detailed event information that needs to be searched independently.

## Naming Spans Stably and Meaningfully

A span name should describe the operation, not a specific entity instance. Some examples:

| Recommended | Avoid | Reason |
| --- | --- | --- |
| `order.create` | `order.create.123456` | Order ID is dynamic data and should not be in the name. |
| `inventory.reserve` | `reserve-SKU-ABC` | SKU changes per request. |
| `payment.authorize` | `authorize-user-42` | User ID makes the span name unstable. |
| `cache.lookup` | `cache.lookup.key-xyz` | Cache keys typically have high cardinality. |

Stable names allow grouping spans of the same kind, comparing latency across runs, and writing queries/dashboards. Use attributes to describe variable values if they are needed and permitted for collection. For spans created by HTTP/DB instrumentation, prefer Semantic Conventions and library naming rules rather than renaming them arbitrarily.

## Choosing SpanKind by Operation Role

OpenTelemetry defines five common span kinds:

| SpanKind | Used for | Example |
| --- | --- | --- |
| `SERVER` | Receiving and handling an incoming request | Spring MVC endpoint receiving `POST /orders` |
| `CLIENT` | Calling an external system or service | HTTP client calling `inventory-service` |
| `INTERNAL` | Internal work within a process | Validating an order, calculating total amount |
| `PRODUCER` | Sending a message or creating asynchronous work | Publishing `OrderCreated` to a broker |
| `CONSUMER` | Receiving and processing a message/task | Consumer processing `OrderCreated` |

SpanKind describes the span's role in communication, not merely a method name. Instrumentation libraries typically select the kind automatically for HTTP server, HTTP client, or messaging. When creating spans manually, choose the kind that accurately reflects the operation. Do not set every span to `INTERNAL` if the span actually represents a client call or server request handling.

## Attributes: Recording Necessary Diagnostic Information

Attributes are key-value pairs describing a span. You can record business type, object count, outcome, or processing mode. Prefer Semantic Conventions for standard attributes such as HTTP, database, and messaging; for custom business attributes, use a consistent namespace.

Examples of useful attributes:

- `order.item_count`: number of items in the order.
- `order.channel`: order creation channel with a bounded set of values.
- `inventory.result`: stock reservation result.
- `retry.attempt`: retry attempt number if this information is genuinely needed for investigation.

Avoid recording tokens, passwords, card details, sensitive request payloads, or unnecessary personal data. Do not put continuously varying identifiers into metric labels; for span attributes, also consider payload size, queryability, and data policies.

Resource describes the service generating telemetry, such as `service.name=order-service`; span attributes describe the specific operation, such as `order.channel=web`. Do not repeat Resource attributes on every span without a clear reason.

## Span Design Example in Java/Spring Boot

Assume the agent already instruments incoming HTTP requests in Spring MVC and HTTP client calls. The application only needs to add spans for the business steps `order.create` and `inventory.reserve` if these steps provide distinct diagnostic meaning.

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
public class OrderService {
    private final Tracer tracer;
    private final InventoryClient inventoryClient;

    public OrderService(Tracer tracer, InventoryClient inventoryClient) {
        this.tracer = tracer;
        this.inventoryClient = inventoryClient;
    }

    public void createOrder(int itemCount, String channel) {
        Span span = tracer.spanBuilder("order.create")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.item_count", (long) itemCount);
            span.setAttribute("order.channel", channel);

            validate(itemCount);

            Span reserveSpan = tracer.spanBuilder("inventory.reserve")
                    .setSpanKind(SpanKind.INTERNAL)
                    .startSpan();
            try (Scope reserveScope = reserveSpan.makeCurrent()) {
                inventoryClient.reserve(itemCount);
            } catch (RuntimeException exception) {
                reserveSpan.recordException(exception);
                reserveSpan.setStatus(StatusCode.ERROR);
                throw exception;
            } finally {
                reserveSpan.end();
            }
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void validate(int itemCount) {
        if (itemCount <= 0) {
            throw new IllegalArgumentException("itemCount must be positive");
        }
    }
}
```

In this example, the `order.create` span represents the overall business step; `inventory.reserve` is a child unit of work that can fail independently. Because `reserveSpan.makeCurrent()` is called while `order.create` is current, the reservation span becomes a child span. If `InventoryClient` is instrumented by the agent, the HTTP call inside can create an additional `CLIENT` span under `inventory.reserve`.

This example illustrates boundary design; in a real application, ensure injected `Tracer` instances share the configured SDK and do not initialize a new SDK inside the service. If the agent already creates a span for the HTTP call, do not add a second manual span around the same call just to duplicate technical information.

## Error Handling and Span Status

A span should end on every execution path, including when an operation throws an exception. Use `try/finally` or `try-with-resources` for the scope and call `span.end()` in `finally`. When a technical error causes the operation to fail, record the exception using `recordException` and set status to `ERROR`.

Not every unsuccessful business outcome is a technical error. For example, a request rejected due to out-of-stock inventory can be a valid business outcome; the team needs to decide the status based on operation semantics and system conventions. Avoid marking every non-2xx response as `ERROR` if it represents an expected business state.

If a parent span fails because of a child operation, record the error on the span that accurately reflects the failure boundary. You may record the error on both the child span and the parent span if both units of work actually failed; avoid mechanically recording duplicate exceptions at every layer.

## Designing Spans for Asynchronous Processing

In Spring Boot, a request can initiate tasks running on an executor, `CompletableFuture`, scheduler, or message broker. Span boundaries should reflect asynchronous work and context must be propagated properly.

For tasks initiated from a request, you can create a child span wrapping the task when the current context is propagated to the executor. When the task runs, restore the context so the child span maintains its relationship with the parent span. If tasks are processed via a message broker, producer and consumer typically have separate spans; trace context is injected into message headers and extracted when the consumer receives the message.

Do not keep a span open longer than the work lifecycle just to attach every callback to a single request. If a task continues after the HTTP response is returned, decide clearly whether the span represents only the initiation or the entire background work. Span links can be used when the relationship between tasks does not fit a simple parent-child tree, such as a batch processing multiple independent messages.

## Avoiding Over-Instrumentation

Creating more spans does not mean better observability. Too many spans can increase CPU, memory, bandwidth, and storage costs; traces become hard to read because tiny operations obscure important steps.

Several principles help keep traces readable:

1. Start from the request or message entry point, then add meaningful dependencies and business steps.
2. Create spans for operations with duration, boundaries, or outcomes that need independent analysis.
3. Use events for instantaneous milestones instead of creating spans for every minor state change.
4. Use metrics for counts and distributions measured across many requests.
5. Leverage library instrumentation before writing manual instrumentation.
6. Use stable names, selective attributes, and appropriate sampling.
7. Inspect traces with real requests to eliminate duplicate spans or spans that add no useful information.

## Verifying Span Design with a Real Trace

After instrumenting an order creation flow, inspect the trace in the backend or Collector:

- Does the root span accurately represent the incoming HTTP request or message?
- Do child spans show the business steps and dependencies that need analysis?
- Are span names stable and free of dynamic IDs?
- Does `SpanKind` match the server, client, internal, producer, or consumer role?
- Do parent-child relationships reflect execution flow and context propagation?
- Are parent and child durations reasonable, without being misinterpreted as additive intervals?
- Do attributes aid filtering and diagnosis without containing sensitive data or excessively high cardinality?
- Do exceptions and statuses accurately reflect failure boundaries?
- Are any spans duplicated by both the agent and manual code?

If the trace is too large, identify spans that answer no operational questions and remove them or convert them into events/metrics. If the trace has too little detail, add spans at missing business steps or dependencies. Evaluate based on the ability to explain a real request, not merely the number of spans created.

Good span design helps traces tell the processing story in meaningful units of work. For Java/Spring Boot, keep spans at request, dependency, and diagnostic business step boundaries; let the agent instrument supported libraries, supplement with the OpenTelemetry API where custom semantics are needed, and verify the span tree on end-to-end requests. Combining traces with metrics and logs carrying trace context enables operators to pivot from overall trends to a specific execution and its related details. This approach keeps traces detailed enough to find causes of slowness or errors while remaining readable and cost-effective.
