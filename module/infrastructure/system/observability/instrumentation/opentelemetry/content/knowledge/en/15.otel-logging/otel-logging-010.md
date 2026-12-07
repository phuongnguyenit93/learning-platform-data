# Exceptions, Structured Content, and Severity Mapping

When a payment operation fails in a Java/Spring Boot application, operations teams need to know what happened, what type of error occurred, which request was affected, and how severe it is. A log line containing only the string `Payment failed` is insufficient for filtering by error type or linking to a trace. Conversely, logging the entire exception, request, and user data can expose sensitive information and sharply increase storage costs.

OpenTelemetry Logs provides a structured log record model. Each record can carry timestamp, severity, body, attributes, Resource, instrumentation scope, and trace context. When integrating with SLF4J, Logback, or Log4j, the application can continue using familiar logging APIs while the bridge/appender translates records into OpenTelemetry. What matters is standardizing how exceptions are recorded, how content is structured, and how log levels map to severity.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, logs add an event-level view for traces, metrics, and logs with unified context. Spans describe timing and execution relationships; log records describe specific events; metrics aggregate counts and distributions. The three signals complement each other and should not redundantly record the same information unnecessarily.

## 1. What Makes Up an OpenTelemetry Log Record?

An OpenTelemetry LogRecord contains these main information groups:

| Field | Meaning | Example |
|---|---|---|
| Timestamp | Time when the event occurred in the application | Time when error was received from payment gateway |
| Observed timestamp | Time when the SDK or Collector observed the record | Time when log bridge received the record |
| Severity text | Original level from the logging framework | `WARN`, `ERROR`, `FATAL` |
| Severity number | Normalized level for cross-framework comparison | Range `17–20` for ERROR |
| Body | Primary content of the log | `Payment authorization failed` |
| Attributes | Structured fields for filtering and querying | `error.type`, `payment.provider`, `app.operation.outcome` |
| Trace context | Trace ID, span ID, and trace flags if present | Links log to the current span |
| Resource | Service or process emitting the log | `service.name=orders-api` |
| Instrumentation scope | Library creating the log record | `com.example.orders.logging` |

Body typically contains a short, human-readable message. Attributes contain fields with stable names and types for backend queries. Resource and scope describe the emitting source, not the content of the event.

## 2. Distinguishing Log Records from Span Exception Events

When an exception occurs in a traced operation, information may need to be recorded in two places:

- **Exception event on a span:** records the exception as an event during the span's execution. It shows trace readers at which step the exception occurred.
- **Log record:** records an event with severity, body, and attributes for searching in the logging system, even when operators begin investigating from logs instead of traces.

For example, when a payment gateway call times out, the client span can call `recordException()` and set status `ERROR`; simultaneously, the application emits an `ERROR` log record with `error.type`, provider name, and trace context. Both signals serve different investigation paths.

You do not need to log the same long stack trace at every layer. Choose an exception owner and avoid re-logging when merely rethrowing or forwarding exceptions. If one attempt fails but a fallback succeeds, the attempt span may carry `ERROR`, the log may be `WARN` or `ERROR` per operational policy, while the overall business span can still succeed. Log severity and span status answer two different questions.

## 3. Structured Logging Instead of String Concatenation

Structured logging enables the backend to filter by fields without having to re-parse a sentence. Instead of:

```java
logger.info("Order " + orderId + " created for " + channel);
```

use placeholders and structured fields when supported by the logging integration:

```java
logger.atInfo()
        .addKeyValue("app.order.channel", channel)
        .addKeyValue("app.operation.outcome", "success")
        .log("Order created");
```

Or use parameterized logging APIs to avoid unnecessary string construction:

```java
logger.info("Order created; channel={}", channel);
```

The first example illustrates SLF4J fluent-API style structured logging. Whether key-value pairs are preserved as attributes depends on the SLF4J version and appender in use. If the appender only receives the formatted message, values may end up in the body as strings; inspect exported log records to confirm they remain typed attributes.

Field-naming rules:

- Use stable, namespaced names such as `app.order.channel` or `payment.provider`.
- Keep appropriate data types: boolean for flags, numbers for duration/count, string for enums or classification codes.
- Keep small value sets for fields frequently used in filters.
- Do not place unique IDs in indexed fields without a clear need.
- Do not put tokens, cookies, passwords, emails, or payment contents into body/attributes.

## 4. Body and Attributes Have Different Roles

Body is the primary content seen by readers. Attributes provide structured data. Example payment log record:

```json
{
  "body": "Payment authorization failed",
  "severity_text": "ERROR",
  "attributes": {
    "error.type": "PaymentTimeoutException",
    "payment.provider": "primary-gateway",
    "app.operation.outcome": "retrying",
    "retry.attempt": 2
  }
}
```

Body should not be a duplicate of all attributes. Frequently queried fields belong in attributes. Body can contain a short message explaining the event; avoid putting large objects or request payloads into body.

When logging an object, select the needed fields and turn them into explicit attributes. Do not call `toString()` on large entities or objects that may contain sensitive data.

## 5. Mapping Severity Number and Severity Text

OpenTelemetry defines SeverityNumber ranges to normalize levels from multiple logging frameworks. `SeverityText` retains the original level provided by the framework.

| Common Logging Level | SeverityNumber Range | Meaning |
|---|---:|---|
| TRACE | 1–4 | Very fine-grained detail, typically used for deep debugging |
| DEBUG | 5–8 | Information for debugging |
| INFO | 9–12 | Normal application events |
| WARN | 13–16 | Unusual situation, though execution can continue |
| ERROR | 17–20 | An operation or event failed |
| FATAL | 21–24 | Critical error that may prevent the process from continuing |

Specific values within each range are used to preserve relative ordering or finer distinction. When integrating a logging framework, the bridge typically maps the original level to its matching range and retains the level string in SeverityText. For instance, `WARN` maps into the WARN range, and `ERROR` into the ERROR range.

Do not turn every exception into `FATAL`. A failed request or dependency timeout is typically `ERROR`; a retry may be `WARN`; an unrecoverable error rendering the process unable to operate may suit `FATAL` per application convention.

## 6. Mapping Levels from SLF4J, Logback, and Log4j

Frameworks have slightly different level names:

| Framework | Original Level | Typical OpenTelemetry Range |
|---|---|---|
| SLF4J | TRACE | TRACE `1–4` |
| SLF4J | DEBUG | DEBUG `5–8` |
| SLF4J | INFO | INFO `9–12` |
| SLF4J | WARN | WARN `13–16` |
| SLF4J | ERROR | ERROR `17–20` |
| Logback | TRACE/DEBUG/INFO/WARN/ERROR | Matching ranges as above |
| Log4j 2 | TRACE/DEBUG/INFO/WARN/ERROR | Matching ranges as above |
| Log4j 2 | FATAL | FATAL `21–24` |

Logback and Log4j 2 do not necessarily share identical FATAL levels. If an application uses custom or inherited levels, check the bridge/appender mapping. `OFF` typically means logging is disabled, not an event severity; `ALL` is a threshold allowing all levels rather than a separate record severity.

Preserve the original `SeverityText` so operators can see the framework level, while using `SeverityNumber` for consistent comparison across Java services and other languages.

## 7. Emitting a LogRecord with the OpenTelemetry Logs API

If an application wants to emit logs directly through the OpenTelemetry Logs API, it can obtain a Logger from the Logs Bridge and create a LogRecordBuilder. Exact APIs depend on the OpenTelemetry Java version; the example below demonstrates attaching context, severity, body, and attributes:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.context.Context;

public final class PaymentTelemetry {
    private final Logger logger;

    public PaymentTelemetry(OpenTelemetry openTelemetry) {
        this.logger = openTelemetry.getLogsBridge()
                .get("com.example.payments.logging", "1.0.0");
    }

    public void authorizationFailed(
            RuntimeException exception,
            String provider,
            int attempt) {
        logger.logRecordBuilder()
                .setContext(Context.current())
                .setSeverity(Severity.ERROR)
                .setSeverityText("ERROR")
                .setBody("Payment authorization failed")
                .setAttribute(
                        AttributeKey.stringKey("exception.type"),
                        exception.getClass().getName())
                .setAttribute(
                        AttributeKey.stringKey("payment.provider"),
                        provider)
                .setAttribute(
                        AttributeKey.longKey("retry.attempt"),
                        (long) attempt)
                .emit();
    }
}
```

The example attaches `Context.current()` to the log record so the record carries the trace/span context of the current operation. `exception.type` describes the exception type; if `exception.message` or `exception.stacktrace` are needed, add them only after filtering sensitive data and bounding size. Method names or overloads can vary across API versions; align `opentelemetry-api`, SDK, and Logs SDK using a compatible BOM.

If the application already uses SLF4J/Logback with an OpenTelemetry appender, there is usually no need to create the same log record again via the Logs API. Pick one emission path per event to avoid duplicate logs.

## 8. Logging Exceptions Properly

An exception can be represented in logs using standard attributes such as:

| Attribute | Meaning |
|---|---|
| `exception.type` | Exception type name |
| `exception.message` | Reviewed and sanitized exception message |
| `exception.stacktrace` | Filtered stack trace, if genuinely needed |

Example with SLF4J:

```java
try {
    paymentGateway.authorize(command);
} catch (PaymentTimeoutException exception) {
    logger.atWarn()
            .addKeyValue("payment.provider", providerName)
            .setCause(exception)
            .log("Payment provider timed out");
    throw exception;
}
```

When a logging backend/appender receives a trailing Throwable, it may convert the exception into structured fields or append the stack trace to log body/attributes depending on the implementation. Inspect actual records to see the mapping in use; do not assume every appender automatically produces the right `exception.*` fields.

If writing directly via the Logs API, extract the error type and a safe message:

```java
logRecordBuilder
        .setAttribute(
                AttributeKey.stringKey("exception.type"),
                exception.getClass().getName())
        .setAttribute(
                AttributeKey.stringKey("exception.message"),
                sanitizeMessage(exception.getMessage()));
```

Only log stack traces when they help investigation and are allowed by data policy. Stack traces can expose class names, internal paths, SQL statements, or input values. Do not log exception messages verbatim if they can contain tokens, URLs with sensitive query parameters, personal data, or payloads.

## 9. Correlating Logs with Traces and Spans

Log records can carry TraceId, SpanId, and TraceFlags taken from OpenTelemetry Context. When a log is emitted while a current span is active, the Logs Bridge or logging instrumentation can automatically attach the corresponding context.

Example inside a service method:

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    logger.info("Payment authorization started");
    paymentGateway.authorize(command);
    logger.info("Payment authorization completed");
} catch (RuntimeException exception) {
    logger.error("Payment authorization failed", exception);
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

When the logging integration supports context correlation, log records emitted inside `Scope` can contain the same trace ID and span ID. The backend can open the trace from a log or filter logs by trace. If a log is written on another thread, ensure OpenTelemetry Context is propagated before emitting; an MDC carrying a stale trace ID does not replace real context.

Do not fabricate `trace_id` from an order ID or request ID. Trace ID and span ID must come from OpenTelemetry Context; a business request ID can be a separate attribute if needed and permitted.

## 10. Integrating SLF4J/Logback/Log4j with OpenTelemetry

There are two common approaches:

1. **Direct Logs API:** application code obtains an OpenTelemetry Logger and creates LogRecords. This gives direct control over body, severity, and attributes, but requires calling the API explicitly.
2. **Bridge/appender from logging framework:** the application keeps calling SLF4J/Logback/Log4j; an appender or bridge translates events to the OpenTelemetry Logs SDK/exporter. This fits codebases that already have many log statements.

General flow:

```mermaid
flowchart TD
    A[Application code] --> B[SLF4J / Logback / Log4j]
    B --> C[OTel appender or bridge]
    C --> D[OpenTelemetry Logs SDK]
    D --> E[OTLP log exporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Logs backend]
```

When configuring a bridge/appender:

- Select only one appender responsible for exporting a given log event to OpenTelemetry.
- Avoid loops: an appender logging to another SLF4J logger whose events route back to the original appender.
- Set appropriate level filters to avoid sending DEBUG/TRACE in production unless needed.
- Verify throwable mapping, structured arguments, and MDC mapping.
- Verify context correlation when requests switch threads or run asynchronously.
- Confirm the appender does not simultaneously send the same event through another OTLP pipeline.

Not every Java Agent automatically converts all framework logs into OTLP log records. Some instrumentations only inject trace context into MDC or support correlation; exporting logs requires the Logs SDK, an appender/bridge, or corresponding logging integration.

## 11. MDC and Correlation Fields

SLF4J MDC is commonly used to add trace ID, span ID, request ID, or tenant to log patterns. OpenTelemetry logging integrations can synchronize trace context with MDC, though MDC and OpenTelemetry Context remain two separate mechanisms.

If the application manages MDC itself:

- Only add keys owned by the component.
- Restore or remove keys in `finally` after the request/task.
- Do not clear the entire MDC if other components still rely on keys like request ID.
- When using thread pools, ensure MDC is propagated and cleaned up per task.
- Do not use MDC as the sole source for creating trace/span context.

With Spring MVC or WebFlux, prefer integrations compatible with the runtime. With WebFlux/Reactor, ThreadLocal MDC may not follow subscriptions across scheduler thread switches; a context propagation bridge and real testing are needed.

## 12. Consistent Severity Mapping Across the Entire System

Services may use multiple frameworks and languages. Standardize mappings so dashboards do not interpret one service's `WARN` as another service's `ERROR`.

Sample operational convention:

| Scenario | Suggested Severity | Example |
|---|---|---|
| Normal operation start/completion | INFO or DEBUG | Order created |
| Retry in progress after transient failure | WARN | Primary provider timeout, retrying |
| Dependent operation failed requiring attention | ERROR | Payment authorization failed |
| Process cannot continue operating | FATAL | Startup failed due to invalid critical configuration |
| Very detailed diagnostic data | TRACE/DEBUG | Filtered headers or non-sensitive internal state |

Severity reflects the importance of the log event, not necessarily the span status or HTTP response. For example, a successful retry can be logged as WARN to warn about dependency degradation, while the overall business span still completes normally.

## 13. Exporting Logs via OTLP and Collector

When the SDK/appender emits log records via OTLP, the Collector ingests them in the `logs` pipeline. The `logs` pipeline is independent of `traces` and `metrics` pipelines:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp:
    endpoint: logs-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

This is a minimal pipeline example. Real environments need TLS/authentication, resource limits, and a backend-compatible exporter. Do not use `tail_sampling` for logs; that processor is for traces. You can filter or transform log attributes with appropriate processors if sensitive data must be stripped or fields standardized.

On the Java side, exporter endpoint and protocol must match the Collector's receiver. If using the Java Agent or SDK Autoconfigure, configure the logs exporter per your deployed version; if using manual SDK builders, configure the Logs SDK/provider and corresponding exporter. Setting `OTEL_LOGS_EXPORTER=otlp` alone does not guarantee Logback/SLF4J is wired into the Logs SDK.

## 14. Avoiding Duplicate Logs Between Framework and Logs API

A common mistake is logging the same exception via SLF4J and also creating a manual LogRecord. If both paths export, the backend receives two nearly identical log records.

Clarify the emitting source for each event:

- If the codebase already uses SLF4J with an OpenTelemetry appender, log through SLF4J; do not emit the same record again via the Logs API.
- If a component emits logs directly via the Logs API, do not configure a second appender to forward that same event.
- If you want a separate business log record outside framework logs, give it a distinct body/attributes and document its purpose clearly.
- Avoid configuring appenders to send simultaneously to console, a file collector agent, and OTLP if those routes later converge on the same backend without a deduplication policy.

Do not rely on the backend for automatic deduplication. Many log systems store two identical records as two separate events because they lack a shared idempotency key.

## 15. Filtering and Protecting Data in Logs

Logs generally contain more free-form content than metrics and traces, making data exposure risk higher. Before exporting, determine which fields are allowed and which must be removed or masked.

Do not log:

- Passwords, access tokens, refresh tokens, API keys, cookies, or session secrets.
- Payment card information or unnecessary personal identifying data.
- Entire request/response bodies unless classified and filtered.
- Full URLs containing sensitive query parameters.
- SQL statements with interpolated user values if they can leak data.
- Uncontrolled Baggage or MDC contents.

Prefer error codes, exception types, provider names, route templates, outcomes, and enum values. If an identifier must be stored for investigation, use a pseudonymized ID or approved correlation ID, and restrict access permissions and retention duration.

Filtering at the source before logging is an essential line of defense. The Collector can apply additional redaction/filtering as a second layer, but secrets should not leave the application while relying solely on the Collector to strip them.

## 16. Common Mistakes

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Logs missing in backend | Missing Logs SDK/appender or logs exporter disabled | Check logging integration and Collector logs pipeline |
| Log has message but no attributes | Appender only forwards formatted string | Check structured arguments and LogRecord output |
| All logs have incorrect severity | Unsuitable bridge level mapping | Compare SeverityText and SeverityNumber per framework |
| Log cannot be linked to trace | Context not activated or not propagated across threads | Check trace/span context and async propagation |
| Single exception appears twice | Both SLF4J and Logs API emit records | Check appenders and call sites |
| Stack trace too large | Entire exception logged across multiple layers | Choose one logging site and bound content |
| Logs contain sensitive data | Body/attributes contain raw request or exception message | Filter at source and add redaction in Collector |
| Log from later request carries stale trace ID | MDC/ThreadLocal not cleaned up | Check Scope, MDC, and thread-pool reuse |

## 17. End-to-End Logging Test Procedure

1. Make a successful request and verify the INFO log has the right body, severity, and Resource.
2. Trigger a controlled dependency error; verify the log record has appropriate severity and filtered exception attributes.
3. Verify the corresponding span has an exception event/status matching the operation's outcome.
4. Check that trace ID/span ID in the log match the active span.
5. Test a request with a successful retry/fallback and verify WARN/ERROR logs do not misrepresent the end-to-end outcome.
6. Verify level mapping across TRACE, DEBUG, INFO, WARN, ERROR, and FATAL if supported by the framework.
7. Check that structured key-values remain typed attributes rather than being flattened into body.
8. Confirm each event is exported only once via the logging bridge/appender.
9. Send records through the Collector and confirm the backend preserves Resource, scope, severity, body, attributes, and trace context.
10. Verify logs do not contain tokens, cookies, personal data, or sensitive payloads.

## 18. Logging Design Checklist for Java/Spring Boot

- Choose direct Logs API or logging framework bridge/appender per log source.
- Use concise, readable body and structured attributes for querying.
- Keep original SeverityText and map SeverityNumber to the right range.
- Distinguish span exception events from log records.
- Log exceptions at the responsible owner, avoiding repeated stack traces across layers.
- Attach OpenTelemetry Context so logs correlate with the current trace/span.
- Ensure context and MDC are propagated/cleaned up across executors, `@Async`, and Reactor.
- Do not let SLF4J/appender and Logs API export the same event twice.
- Filter sensitive data before logging and bound body/stack trace sizes.
- Verify OTLP logs pipeline and backend preserve metadata accurately.

With `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, structured log records make events searchable; span exception events place errors in the right position on a trace; unified severity enables consistent comparison across frameworks. When the logging bridge preserves OpenTelemetry Context and the pipeline exports a single record per event, logs can open the exact trace for investigation while keeping cardinality, cost, and sensitive data under control.
