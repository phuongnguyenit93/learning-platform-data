# Placing Logs, Metrics, and Distributed Traces for Diagnostics

When an application fails or responds slowly, looking at a single log line is rarely enough to know what happened. A request may pass through a controller, application service, domain, repository, and multiple external services. To diagnose that flow, the system needs to record meaningful events, measure operational trends, and correlate processing steps across multiple components.

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, focusing on organizing software in a layered architecture. In the **Cross-Cutting Concerns** chapter, we examine the three main observability signals: logs, metrics, and distributed traces; how to place them appropriately in a Java/Spring application; and how to keep information useful without leaking sensitive data or creating unnecessary operational overhead.

## Three Observability Signals Answer Three Different Questions

Observability is the ability to understand the internal state of a system through the data it emits. Logs, metrics, and traces complement each other:

| Signal | Primary Question | Data Form | Example |
|---|---|---|---|
| Log | Which specific event occurred and with what context? | Timestamped event record, typically with level and data fields | Order `A123` was rejected due to insufficient stock |
| Metric | How is the system performing and how are trends changing? | Numeric values aggregated over time | Error request rate, orders per minute, p95 latency |
| Distributed trace | Which components did a request traverse and where was time spent? | Trace composed of multiple parent-child spans | Order API call to inventory service took 800 ms |

Logs help investigate an individual event. Metrics help detect trends, trigger alerts, and evaluate SLOs. Traces help follow the path of a distributed operation. Do not expect one signal type to completely replace the other two.

## Placing Instrumentation Along Architectural Boundaries

Instrumentation is the code or configuration that emits logs, metrics, and traces. Because it is a cross-cutting concern, it can appear in multiple places, yet each place should record what fits its responsibility.

- **Presentation/API:** record incoming requests, routes, response codes, sizes, or processing durations at an appropriate level. Do not log full bodies, cookies, or tokens by default.
- **Application:** measure use-case duration, success/rejection outcomes, key orchestration steps, and calls to external ports.
- **Domain:** emit meaningful business events when genuinely needed for diagnostics or auditing. Do not inject loggers, HTTP requests, or client metrics into every entity just for convenience.
- **Data access/infrastructure:** measure queries, connection errors, pools, and durations of calls to databases or external services. Logs must avoid exposing SQL statements containing sensitive data and credentials.

You can use common abstractions such as SLF4J for logging, Micrometer Observation/MeterRegistry for metrics and tracing, or the OpenTelemetry API for traces. Adapters and infrastructure configuration decide where data is sent: console, file, centralized logging system, Prometheus-compatible backend, or trace collector. Business/domain code should not depend on a specific observability vendor without a clear reason.

An overview flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[Controller]
    B --> C[Application service]
    C --> D[Domain operation]
    C --> E[Repository / HTTP client]
    E --> F[(Database or external service)]
    B -. logs / metrics / trace .-> G[Observability pipeline]
    C -. logs / metrics / trace .-> G
    D -. business events when useful .-> G
    E -. logs / metrics / trace .-> G
    G --> H[Log backend]
    G --> I[Metrics backend]
    G --> J[Trace backend]
```

## Structured and Contextual Event Logging

A useful log record typically includes timestamp, severity level, logger or service name, message, trace/span ID if present, and permitted business fields. Structured logging stores data fields separately rather than concatenating everything into a single prose sentence.

Example using SLF4J:

```java
@Service
class ConfirmOrderService {
    private static final Logger log =
        LoggerFactory.getLogger(ConfirmOrderService.class);

    public void confirm(UUID orderId) {
        log.info("order.confirm.started orderId={}", orderId);
        // Orchestrate use case...
        log.info("order.confirm.completed orderId={} outcome={}",
            orderId, "confirmed");
    }
}
```

This snippet uses event-named messages with separate parameters. In production, a JSON encoder can be configured so fields are indexed and searchable individually. Field names should be consistent across services, such as `service.name`, `environment`, `order.id`, `outcome`, and `error.type`.

Choose log levels according to purpose:

- `ERROR`: an important operation failed and needs investigation or action.
- `WARN`: an abnormal condition where the system can still continue, such as a retry succeeding after a transient failure.
- `INFO`: important operational or business events useful for tracking normal activity.
- `DEBUG`/`TRACE`: details for deep investigation, usually disabled or restricted in production due to high volume.

Do not log the same exception at every layer as it bubbles up through multiple classes. Choose the boundary responsible for handling or translating the error to log the stack trace once, adding necessary context. If every layer logs `ERROR` for the same failure, one incident creates multiple duplicate records and skews error counts.

### Trace ID and correlation ID in logs

A correlation ID helps locate logs related to the same request or task. A distributed trace has a `traceId` linking spans of the same flow; each span has its own `spanId`. When tracing integrates with logging, trace ID and span ID can be placed into MDC or log fields automatically.

Do not confuse an application-generated correlation ID with a standard tracing trace ID. If a request already has a valid trace context, continue that trace across services. If you only have a correlation ID for business purposes, give it a distinct name and do not substitute it for trace context.

## Metrics: Measuring Trends Instead of Logging Every Object

Metrics are numeric series collected over time. Useful metrics for an API or use case include:

- Request count and response rates by outcome code.
- Processing duration of requests or application services, including p50, p95, and p99.
- Error counts when calling databases or external services.
- Counts of orders accepted or rejected by a stable set of reason categories.
- Active connections in a connection pool or queued task counts.

With Micrometer, you can time a use case using `Timer`:

```java
@Service
class PlaceOrderService {
    private final MeterRegistry registry;

    PlaceOrderService(MeterRegistry registry) {
        this.registry = registry;
    }

    public PlaceOrderResult place(PlaceOrderCommand command) {
        return Timer.builder("orders.place.duration")
            .description("Processing duration of the place-order use case")
            .tag("channel", command.channel())
            .record(() -> doPlace(command));
    }

    private PlaceOrderResult doPlace(PlaceOrderCommand command) {
        // Load data, apply rules, and save order.
        return ...;
    }
}
```

This is an abbreviated example; `PlaceOrderResult` and `PlaceOrderCommand` belong to the example's application contract. `Timer` records invocation count and duration, from which backends can compute percentiles or histograms depending on configuration. In Spring Boot projects, Micrometer Observation can also connect instrumentation to metrics and tracing via configured handlers/bridges.

### Choosing low-cardinality tags

Every combination of tags can create a separate time series. Therefore, tags must have a bounded and controlled set of values. Suitable tags often include `method`, templated `route`, `status`, `outcome`, `operation`, or `region` with small value sets.

Never use `userId`, `orderId`, email, full URLs with dynamic IDs, or exception messages as metric tags. Those values create very high cardinality, drive up memory and backend costs, and may expose sensitive data. If you need to investigate a specific order, use logs or trace attributes governed by appropriate protection policies.

For example, the tag `route="/orders/{orderId}"` has far lower cardinality than a tag containing `/orders/8f...` for every order. Similarly, `error.type="TimeoutException"` is far more stable than exception message text that varies per request.

## Distributed Traces: Following a Request Across Multiple Components

A trace is a collection of spans describing segments of work within a distributed request. A span typically has an operation name, start/end timestamps, attributes, status, and relationship to a parent span. The trace ID links spans belonging to the same flow.

For example, an order creation request can produce a trace like this:

```mermaid
flowchart TD
    A[HTTP POST /orders - root span] --> B[PlaceOrderService]
    B --> C[Load customer]
    B --> D[Check inventory - HTTP client]
    B --> E[Save order - database]
    B --> F[Publish order event]
```

Once collected, operators can see that the inventory check span took 900 ms out of 1.1 seconds total, pinpointing where to investigate. Span names should describe stable operations such as `inventory.check` or `orders.save`; do not embed order IDs in span names.

OpenTelemetry provides APIs and SDKs to create spans, attach attributes, and propagate context. Example:

```java
Span span = tracer.spanBuilder("inventory.check").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("inventory.channel", "warehouse-api");
    return inventoryClient.checkAvailability(productIds);
} catch (RuntimeException ex) {
    span.recordException(ex);
    span.setStatus(StatusCode.ERROR);
    throw ex;
} finally {
    span.end();
}
```

Here `tracer` is an injected or application-configured OpenTelemetry `Tracer`; `Scope` makes the span current for the block. In Spring Boot applications, automatic instrumentation for web servers, HTTP clients, JDBC, or messaging may already create spans; add manual spans only for business steps with diagnostic value to avoid excessive duplicate spans.

### Propagating trace context across service boundaries

When service A calls service B, trace context must be propagated over the protocol, typically using W3C Trace Context with `traceparent` and optionally `tracestate` headers. OpenTelemetry-compatible instrumentation can automatically inject context into outbound requests and extract context on inbound requests.

```text
Client -> API Gateway -> Order Service -> Inventory Service -> Database
          trace context propagated throughout all calls
```

If each service starts a fresh trace without linking the parent context, operators see fragmented traces and lose causal relationships. With message brokers, context must also be injected into message metadata/headers and extracted at the consumer if supported by platform instrumentation.

For asynchronous tasks, context does not always propagate automatically across thread pools or executors. Use library/framework-supported context propagation, or capture and restore context explicitly. Never store a `Span` or context in a shared static variable across requests; doing so can cross-link data between users.

## Using Micrometer Observation to Combine Signals

In the Spring ecosystem, Micrometer Observation provides an abstraction for recording an observed operation. With appropriate handlers, a single Observation can produce both metrics and a span from one instrumentation point. This reduces direct backend coupling in application code.

```java
@Service
class ConfirmOrderService {
    private final ObservationRegistry observationRegistry;

    ConfirmOrderService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public void confirm(UUID orderId) {
        Observation.createNotStarted("orders.confirm", observationRegistry)
            .contextualName("confirm-order")
            .lowCardinalityKeyValue("operation", "confirm")
            .observe(() -> doConfirm(orderId));
    }

    private void doConfirm(UUID orderId) {
        // Execute the use case.
    }
}
```

`lowCardinalityKeyValue` is suitable for attributes with small value sets that can become metric tags. Data meaningful only in traces should be added as high-cardinality key values if supported by the API and configuration in use. Never put user IDs or order IDs into low-cardinality key values. Observation only emits metrics/traces when the registry has corresponding handlers configured; creating an Observation object does not send data to an unconfigured backend by itself.

Choose a consistent instrumentation approach across the project. If Spring Boot already auto-creates Observations for HTTP servers and clients, leverage those signals and add observations only for needed use cases. Avoid enabling auto-instrumentation while simultaneously writing a manual span wrapping the exact same operation without purpose, as traces become duplicated and hard to read.

## Security and Quality of Observability Data

Logs, metrics, and traces can contain sensitive data or information that reveals user behavior. Apply protection rules at the point of emission and within the pipeline:

- Never log passwords, access tokens, refresh tokens, session cookies, secret keys, or payment details.
- Restrict or omit PII such as email addresses, phone numbers, home addresses, and personal identifiers unless there is a valid purpose.
- Control access permissions, retention periods, storage regions, and export capabilities of the observability system.
- Sanitize input data before logging to prevent log injection via newlines or forged content.
- Cap sizes for messages, exception details, and span attributes.
- Use trace sampling when storing 100% of traces is too expensive; consider retaining error traces or slow traces per backend policy.

Do not turn off logs or traces completely whenever sensitive data exists. Instead, pick safe fields, mask or deliberately hash when correlation is required, and restrict access. Hashing does not automatically anonymize data if the value space is small or reversible via lookup.

## Reading Signals Together During Diagnostics

Suppose metrics show the error rate for `POST /orders` jumped from 0.2% to 8% after a release. An investigation workflow might be:

1. Inspect metric dashboards by route, status, and version to determine start time and blast radius.
2. Pick an error trace to locate the failing span or a span with abnormal latency, such as `inventory.check`.
3. Use the trace ID or span ID to look up corresponding logs and see the exception type, outcome code, or permitted business context.
4. Compare against successful traces and dependency metrics to determine whether the fault lies in the application, database, or external service.
5. After remediation, monitor metrics and logs to verify error rates and latencies return to expected levels.

Metrics show the scale of the problem; traces show the path and where time is spent; logs explain the specific event. Connecting all three signals via trace context, service name, environment, and timestamp shortens diagnostic time.

## Avoiding Common Mistakes

| Design Mistake | Consequence | Fix |
|---|---|---|
| Logging every step in every layer | Duplicate records, high cost, hard to find important events | Choose logging boundaries and levels by purpose |
| Metric tags containing user/order IDs | Cardinality explosion, overloaded backend | Use bounded tags; move IDs to logs/traces when appropriate |
| Every service creates an independent trace | Loss of causal relationships across calls | Propagate and extract trace context across services |
| Logs only, no metrics | Hard to detect trends or alert early | Measure key counts, error rates, and latencies |
| Manual spans duplicating auto-instrumentation | Cluttered traces and higher overhead | Check existing spans before adding manual spans |
| Logging tokens or sensitive bodies | Data exposure risk | Select safe fields, mask, and restrict access |

Not every layer needs to emit all three signal types. Place instrumentation where it is meaningful and follow shared conventions so data across services can be compared. For a small application, structured logs plus core request/latency metrics may suffice; distributed tracing gains value as requests cross multiple services or asynchronous dependencies.

## Conclusion on Cross-Cutting Responsibilities

Logs, metrics, and distributed traces are cross-cutting concerns because they support operating the entire application, yet they should not blur architectural boundaries. Presentation records protocol behavior; application measures use cases and orchestration; domain emits only genuinely needed business events; infrastructure observes resource access and integrations. Using consistent abstractions and conventions, propagating context properly, controlling cardinality, and protecting data keep the system diagnosable while keeping business code focused on domain rules.
