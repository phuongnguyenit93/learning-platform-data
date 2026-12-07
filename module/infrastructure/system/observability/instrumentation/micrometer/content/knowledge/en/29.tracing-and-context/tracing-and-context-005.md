# Correlating trace_id or span_id with Logs While Keeping Metric Tags Bounded

When investigating a distributed request, logs need to carry `trace_id` and `span_id` so operators can find log lines belonging to the same trace or span. Meanwhile, metrics need to keep the number of tag values bounded so the backend does not create millions of time series. Therefore, trace ID and span ID should be recorded into the logging context, usually via MDC, while metric tags only contain aggregate dimensions such as service, operation, route template, method, and outcome.

Micrometer Tracing connects Observation to the tracer; tracing integration can put the current span's trace ID and span ID into the logging context while the span is in scope. Spring Boot supports log correlation when Micrometer Tracing is configured. Business code does not need to manually add trace IDs to every `Counter` or `Timer`.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, Counters, Gauges, Timers, DistributionSummaries, and controlled tags provide an aggregate view of service behavior. Trace context adds the ability to find logs and follow a specific request across multiple services; the two data types complement each other while keeping their identification schemes separate.

## 1. Trace ID and Span ID Connect Logs to Traces

A trace describes a request's journey across multiple components. A trace has one shared `trace_id` throughout the journey, while each span has its own `span_id`.

| Field | Scope | Used for |
| --- | --- | --- |
| `trace_id` | Entire trace across multiple services | Finding all spans and logs belonging to the same distributed request. |
| `span_id` | A specific operation within a trace | Identifying which span emitted a log line. |
| `parent_span_id` | Relationship between a child span and its parent span | Understanding where the current operation was called from in the trace. |

For example, an order creation request might pass through `api-gateway`, `order-service`, `inventory-service`, and `payment-service`. The services can record the same `trace_id`, while each span has its own `span_id`. When logs contain both IDs, operators can search for all logs of a request and then distinguish which logs belong to which operation.

```mermaid
flowchart TD
    A[API Gateway<br/>trace_id=T1, span_id=S1] --> B[Order Service<br/>trace_id=T1, span_id=S2]
    B --> C[Inventory Service<br/>trace_id=T1, span_id=S3]
    B --> D[Payment Service<br/>trace_id=T1, span_id=S4]
    B --> E[Logs with trace_id and span_id]
    C --> E
    D --> E
```

`trace_id` groups logs across services; `span_id` narrows logs down to a single processing segment. Do not generate new IDs inside the logger. Obtain IDs from the current span managed by the tracer.

## 2. MDC Is the Standard Place to Put Trace Context into Logs

SLF4J's MDC (Mapped Diagnostic Context) allows attaching key-value pairs to the current logging context. Logging backends such as Logback can output these values on every log line.

With Micrometer Tracing properly integrated, the tracing bridge and scope decoration can synchronize the current span's `traceId` and `spanId` into MDC. When a scope opens, the corresponding values are present in logs; when the scope closes, the previous context is restored.

Execution flow:

1. HTTP server instrumentation receives or creates trace context.
2. The tracing handler creates a span for the request and puts the span into the current scope.
3. Tracing integration updates MDC with that span's trace ID and span ID.
4. Calls to `logger.info(...)`, `logger.warn(...)`, or `logger.error(...)` emit logs that can read those MDC values.
5. When the scope closes, MDC is restored so the thread does not carry stale IDs into the next request.

This is why you should use Spring's built-in Observation and tracing instrumentation rather than building a custom ThreadLocal holding IDs.

## 3. Configuring Micrometer Tracing in Spring Boot

Spring Boot can auto-configure ObservationRegistry, tracing handlers, bridges, and exporters when the corresponding dependencies are present. Example with the OpenTelemetry bridge and OTLP exporter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
</dependency>
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
</dependency>
```

If the system uses Brave, choose `micrometer-tracing-bridge-brave` with the corresponding reporter/exporter. Configure only the bridge matching the tracer the application uses; let Spring Boot dependency management manage compatible versions.

Set the service name so logs and traces can identify the emitting source:

```yaml
spring:
  application:
    name: order-service

management:
  tracing:
    sampling:
      probability: 0.1
```

`probability` is the target sampling rate for traces per the version's tracing configuration. Sampling determines which traces are recorded/exported; it does not change the cardinality rules for metric tags.

OTLP endpoints, TLS, authentication, and batch exporter settings must be configured per backend. Log correlation working inside the application does not prove spans are exported successfully; verify the tracing pipeline separately.

## 4. Putting trace_id and span_id into the Logging Pattern

With Spring Boot and a logging backend supporting MDC, you can customize the correlation part of the pattern:

```yaml
logging:
  pattern:
    correlation: "[${spring.application.name:},%X{traceId:-},%X{spanId:-}] "
```

In a Logback pattern, `%X{traceId:-}` reads the MDC key `traceId`, and `%X{spanId:-}` reads the MDC key `spanId`. The `-` is the fallback value when the key does not exist, such as for logs emitted outside an active trace.

Depending on the Spring Boot version and logging configuration, the correlation pattern may be included in the default console/file pattern or overridden by `logging.pattern.console`/`logging.pattern.file`. If IDs do not appear in logs, check the effective pattern and actual MDC keys.

An illustrative log line:

```text
[order-service,4bf92f3577b34da6a3ce929d0e0e4736,00f067aa0ba902b7] INFO  OrderService - Order accepted
```

The values above are format examples only. When there is no current span, the placeholders can display `-` instead of IDs.

## 5. Log Correlation Does Not Require Attaching Trace IDs to Metric Tags

Metrics and logs serve two different purposes:

| Data | Purpose | Suitable attributes |
| --- | --- | --- |
| Metrics | Aggregate trends, rates, and distributions | `service`, `operation`, `method`, `route`, `status`, `outcome` |
| Logs | Record events and details for investigation | `trace_id`, `span_id`, `message`, `exception`, safe business fields |
| Traces | Represent paths and timing relationships between operations | Trace ID, span ID, parent, span attributes, and events |

Do not add `trace_id` or `span_id` as tags on a Counter, Timer, or DistributionSummary. Each request normally has its own trace ID; putting that ID in a metric label can create a new time series for every request. The number of series will grow with traffic and uptime, increasing memory, ingestion cost, and query load.

Appropriate metric example:

```java
Timer.builder("shop.order.process")
        .tag("operation", "process")
        .tag("result", "success")
        .register(registry);
```

Inappropriate example:

```java
// Do not put dynamic trace IDs into meter tags.
Timer.builder("shop.order.process")
        .tag("trace_id", currentTraceId)
        .register(registry);
```

Metrics should use tag values from a finite set. If you need to jump from a metric sample to a specific trace, use exemplars when supported by the registry/backend or use log correlation; do not turn trace IDs into metric labels.

## 6. Using Structured Log Fields for Trace Context

Structured logs help logging systems index individual fields instead of parsing message strings. A log event might look like:

```json
{
  "timestamp": "2026-11-23T10:15:30.123Z",
  "level": "INFO",
  "service": "order-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "Order accepted",
  "order_status": "accepted"
}
```

This is a schema example, not a complete encoder configuration. With structured logging, map MDC keys `traceId` and `spanId` to fields `trace_id` and `span_id` per your log backend's conventions. Standardize field names across services so cross-service queries do not require multiple variants.

Do not put tokens, passwords, emails, payment details, or sensitive payloads into logs just because logs have trace IDs. Correlation IDs help find the right logs; they do not make sensitive data safe.

## 7. Reading Current Trace Context When Manual Logging Is Needed

In most Spring Boot applications, let tracing integration update MDC automatically per span scope. There are cases where reading trace context directly is needed, such as adding fields to a log event or passing correlation metadata to an internal logging API.

You can inject Micrometer `Tracer` and read the current span:

```java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.TraceContext;
import io.micrometer.tracing.Tracer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class OrderAuditLogger {
    private static final Logger log =
            LoggerFactory.getLogger(OrderAuditLogger.class);

    private final Tracer tracer;

    public OrderAuditLogger(Tracer tracer) {
        this.tracer = tracer;
    }

    public void logAccepted(String orderReference) {
        Span span = tracer.currentSpan();
        if (span == null) {
            log.info("Order accepted: reference={}", orderReference);
            return;
        }

        TraceContext context = span.context();
        log.info("Order accepted: reference={}, traceId={}, spanId={}",
                orderReference,
                context.traceId(),
                context.spanId());
    }
}
```

This example reads IDs from the current span and puts them into the message/structured arguments. It does not generate new IDs and does not register metrics. In systems with automatic MDC correlation, repeating IDs in the message is usually unnecessary; do so only if the target log schema or API requires explicit fields.

If `tracer.currentSpan()` returns `null`, the current operation has no span in context. Do not generate a random trace ID to fill the gap; check propagation or accept that the log has no attached trace.

## 8. Manual MDC Must Restore Context

If automatic scope decoration cannot be used and MDC must be added manually, save the old values and restore them in `finally`. MDC is thread-bound; thread pools reuse workers, so failing to clear/restore properly can cause a subsequent request's logs to carry the previous request's trace ID.

Illustrative example for a synchronous scope:

```java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.TraceContext;
import io.micrometer.tracing.Tracer;
import java.util.Map;
import org.slf4j.MDC;

public final class ManualMdcLogging {
    private final Tracer tracer;

    public ManualMdcLogging(Tracer tracer) {
        this.tracer = tracer;
    }

    public void runWithCorrelation(Runnable action) {
        Map<String, String> previous = MDC.getCopyOfContextMap();
        try {
            Span span = tracer.currentSpan();
            if (span != null) {
                TraceContext context = span.context();
                MDC.put("traceId", context.traceId());
                MDC.put("spanId", context.spanId());
            }
            action.run();
        } finally {
            if (previous == null) {
                MDC.clear();
            } else {
                MDC.setContextMap(previous);
            }
        }
    }
}
```

Use this pattern only when automatic integration cannot handle updating MDC. If a tracing scope decorator is already active, manually overwriting and restoring MDC can conflict with or mask bridge-managed context.

Do not set MDC manually on the submitting thread and expect worker threads to pick up those values automatically. You need context propagation across the executor or to open the corresponding scope on the executing thread.

## 9. Propagating Trace Context Over HTTP

Log correlation is only useful across services if services participate in the same trace. With HTTP, tracing instrumentation uses a propagator to inject trace context into request headers and extract it on the receiving side.

W3C Trace Context typically uses the `traceparent` header and optionally `tracestate`. When service A calls service B:

1. Service A has a current span.
2. HTTP client instrumentation retrieves that span's trace context.
3. The propagator injects the context into the HTTP request.
4. Service B extracts the context upon receiving the request.
5. Server instrumentation creates a new span linked to the received context.
6. Service B's MDC is updated for its current span, so logs continue carrying the same trace ID and service B's new span ID.

Do not manually concatenate `traceparent` or pass `trace_id` via query parameters if tracing instrumentation already manages propagation. Use instrumented HTTP clients/servers and configure a compatible propagation format.

## 10. Propagating Across Executors and Asynchronous Tasks

MDC and the current span are typically bound to a thread's execution context. When submitting a task to an executor, the worker thread may differ from the request-handling thread. If context is not propagated, logs inside the task can lack trace IDs or see stale context.

Common options:

- Use context propagation configured by Spring Boot/Micrometer for the executor.
- Use Spring Framework's `ContextPropagatingTaskDecorator` when applicable for your version to capture and restore context around tasks.
- With Micrometer Context Propagation, register appropriate accessors and snapshots to carry context across execution boundaries.
- With Reactor, use reactive-pipeline-compatible context propagation instead of assuming MDC ThreadLocals are always present across every operator.

A task decorator must restore context after the task completes. Do not leave trace IDs in MDC on a worker thread after the task returns to the pool.

When testing async logging, test both cases: a task with trace context propagated accurately, and a task running without a trace not accidentally inheriting the previous request's ID.

## 11. Keeping Metric Tags Low-Cardinality

A metric time series is typically identified by metric name and a combination of tags/labels. Adding `trace_id` or `span_id` can create a new series per request or operation. Use stable classification dimensions:

| Suitable tag | Example value set | Why suitable |
| --- | --- | --- |
| `service` | `order-service`, `payment-service` | Finite number of services in the system. |
| `operation` | `create-order`, `authorize-payment` | Stable operation names. |
| `method` | `GET`, `POST`, `PUT` | Small set of HTTP methods. |
| `route` | `/orders`, `/orders/{id}` | Use URI templates rather than URLs containing IDs. |
| `outcome` | `success`, `error`, `rejected` | Standardized finite set of outcomes. |
| `status` | Bounded status codes or classes | Do not use free-form response messages. |

Avoid the following tags:

- `trace_id`, `span_id`, `request_id`;
- `user_id`, `customer_id`, `order_id`;
- full URLs with path variables or query strings;
- emails, exception messages, or free-form data.

If you need to know which trace caused a latency spike, open the related logs or traces. Metrics tell you which operation group has a problem; traces tell you about a specific execution.

## 12. Using Exemplars When Supported by the Metrics Backend

Some metrics backends support exemplars: metric samples can carry a reference to a trace context without turning trace IDs into metric labels. With end-to-end support across the registry, exporter, and backend, exemplars create a link from a point on a histogram/counter to its corresponding trace.

Exemplars are optional and depend on the registry/backend, sampling configuration, and how trace context is supplied. Do not assume every Micrometer registry exports exemplars or every dashboard has a button to open traces. If the stack does not yet support them, log correlation with `trace_id` and `span_id` remains an effective way to link signals.

Do not simulate exemplars by adding trace IDs as tags. That increases cardinality and defeats the aggregation purpose of metrics.

## 13. Querying Logs by trace_id or span_id

When logs are stored with structured fields, querying by trace ID retrieves logs across services. Query syntax varies by logging system, but the idea is:

```text
trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
```

To narrow down to one span:

```text
trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
AND span_id = "00f067aa0ba902b7"
```

In some systems, fields may be named `traceId`/`spanId` instead of `trace_id`/`span_id`. Normalize the schema at ingestion so queries do not need to know which MDC names each service uses.

A typical investigation workflow is:

1. Find a metric with anomalous latency or error rate by `service`, `route`, and `outcome`.
2. Pick a sample log within that time window.
3. Copy `trace_id` from the log and open the corresponding trace.
4. Use `span_id` to identify which operation emitted the log.
5. Compare durations and statuses across spans to locate a slow or failing dependency.

## 14. Testing Log Correlation

Tests should verify that MDC is updated while a span is in scope and restored after the scope closes. How tracers and test exporters are created depends on the specific bridge; a test span handler or in-memory exporter can be used.

A simple check in code that has a current span:

```java
Span span = tracer.currentSpan();
assertThat(span).isNotNull();
assertThat(span.context().traceId()).isNotBlank();
assertThat(span.context().spanId()).isNotBlank();
```

To test MDC, verify the keys while the scope is open:

```java
try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
    assertThat(MDC.get("traceId")).isEqualTo(span.context().traceId());
    assertThat(MDC.get("spanId")).isEqualTo(span.context().spanId());
}
```

The assertions above only hold when the tracing bridge/configuration includes MDC scope decoration. If the application uses a different configuration, test the actual logging integration rather than assuming every tracer populates MDC automatically.

After closing the scope, verify MDC returns to its previous state. With an executor, submit two tasks sequentially: the first runs within trace A, the second has no trace; the second task must not see the first task's trace ID.

## 15. Common Pitfalls

- **Putting `trace_id` in metric tags:** each request can create a separate series and cause cardinality to surge.
- **Generating trace IDs manually in the logger:** IDs do not link to the trace backend.
- **Missing tracing bridge or handler:** Observations do not create spans and MDC lacks correlation IDs.
- **Spans exist but exporter is missing:** logs have IDs, yet traces do not appear in the backend.
- **Logging pattern does not read MDC:** trace IDs are in context but not printed on log lines.
- **Mismatched MDC key names:** pattern reads `trace_id` while the bridge writes `traceId`, or vice versa.
- **MDC not restored:** thread pool reuses a worker and the next request's logs carry old IDs.
- **Not propagating across executor/reactive boundaries:** logs inside async tasks have missing or wrong trace context.
- **Passing trace IDs manually in URLs or payloads:** leaks information and creates incompatible propagation.
- **Putting sensitive data into span/log fields:** correlation does not replace data protection policies.
- **Expecting exemplars to always exist:** the feature requires aligned support from the registry, exporter, and backend.

## 16. Log-Trace Correlation Implementation Checklist

- [ ] Configure the appropriate Micrometer Tracing bridge and exporter.
- [ ] Confirm the tracing handler and ObservationRegistry are configured by Spring Boot.
- [ ] Use a stable `spring.application.name` to identify the service.
- [ ] Include `traceId` and `spanId` from MDC in the logging pattern or structured log fields.
- [ ] Verify MDC keys match the bridge and logging backend in use.
- [ ] Keep `trace_id`/`span_id` in logs and trace context, not as metric tags.
- [ ] Use metric tags with finite value sets such as service, operation, route template, and outcome.
- [ ] Let HTTP instrumentation inject/extract trace context via headers.
- [ ] Configure context propagation across executor and reactive boundaries.
- [ ] Restore MDC when scopes/tasks finish.
- [ ] Test logs inside spans, after closing scopes, and on reused worker threads.
- [ ] Use exemplars if the entire metrics stack supports them; do not simulate them with dynamic tags.

Log correlation and metric cardinality must be designed at two separate layers. `trace_id` and `span_id` are identifiers with distinct values per trace/span, suited for finding logs and opening traces. Metric tags need stable values for aggregating trends. Let Micrometer Tracing manage span context and MDC, configure logging patterns or structured fields to surface the IDs, and use logs/traces or exemplars to move from an aggregate issue to a specific execution without increasing metric series per request.
