# Testing Log Bridges, Severity Levels, and Correlation Information

In Java/Spring Boot applications, logs are typically produced through SLF4J and a logging backend such as Logback or Log4j2. OpenTelemetry Logs uses a separate data model to transport log records through the SDK and exporter to the Collector/backend. A log bridge or appender connects these two worlds. If the bridge is misconfigured, logs may go missing; if two bridges capture the same record or the same log is both sent via OTLP and scraped from stdout, the backend can receive duplicates.

Log integration testing must confirm four things: logs pass through the right bridge; severity is mapped accurately; records carry the expected body, Resource, and attributes; and Trace ID/Span ID are attached when logs are emitted inside a span context. You must also test filters, async context, duplicate paths, and the risk of logs containing sensitive data.

## 1. Understanding the path from logging framework to OpenTelemetry Logs

SLF4J is a logging facade: the application calls `logger.info(...)`, while Logback or Log4j2 typically acts as the concrete backend. The OpenTelemetry Logs SDK receives log records via the Logs API or a bridge/appender tailored to the logging backend.

```mermaid
flowchart LR
    A[Application code: SLF4J] --> B[Logback / Log4j2 backend]
    B --> C[OpenTelemetry appender / bridge]
    C --> D[OpenTelemetry LoggerProvider]
    D --> E[OTLP Logs exporter]
    E --> F[Collector OTLP receiver]
    F --> G[Logs pipeline]
    G --> H[Log backend]
```

An application selects the bridge matching its active backend. For example, a Logback appender forwards events from Logback to OpenTelemetry Logs; Log4j2 has its own appender/module; Java Util Logging (JUL) has a corresponding bridge. Exact artifact, package, class names, and how the `OpenTelemetry` instance is wired depend on the instrumentation version. Install only the bridge for the actual logging backend, never multiple bridges concurrently for the same event stream.

Do not confuse SLF4J with a backend: adding the SLF4J API does not automatically create an OTLP log exporter. Also do not confuse a bridge to OpenTelemetry with bridges between logging frameworks, such as Log4j-to-SLF4J or JUL-to-SLF4J. Inter-framework bridges route logs to a backend; the OTel appender/bridge feeds records into the OpenTelemetry Logs pipeline.

## 2. Choosing a single clear log export path

Two patterns are common:

| Pattern | Path | When appropriate |
|---|---|---|
| Direct OTel Logs | Logback/Log4j2 → OTel appender → OTLP → Collector | Need log records with trace context, severity, and structured attributes |
| stdout/file collection | Logback/Log4j2 → console JSON → node/Collector `filelog` receiver | Platform already collects stdout/container logs and has standard parsers/schemas |

Both paths can coexist intentionally, but if the same log event is sent through an OTel appender and also written to stdout where the Collector reads it again via `filelog`, the backend may receive two copies. Choose one canonical source per log stream or attach source metadata and route to two separate destinations.

Example Direct OTel Logs path in the Collector:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  otlp/log-backend:
    endpoint: logs-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/log-backend]
```

This is an illustrative pipeline. `tls.insecure: true` is for test environments or controlled networks only; production requires TLS and proper authentication. The Collector binary must include an OTLP receiver and OTLP exporter supporting logs in the running version.

## 3. Key fields of an OpenTelemetry LogRecord

A `LogRecord` has several fields beyond message text. When testing a bridge, verify:

| Field | Meaning | What to check |
|---|---|---|
| `Timestamp` | Event occurrence time from log source | Preserved accurately and not overwritten by ingest time? |
| `ObservedTimestamp` | Time OpenTelemetry observed the record | Reasonable relative to source timestamp? |
| `SeverityText` | Textual log level from backend, e.g., `WARN` or `ERROR` | Preserves original level name? |
| `SeverityNumber` | Standardized OpenTelemetry severity number | Falls within the right severity range? |
| `Body` | Log content | Preserves message and appropriate data type? |
| `Attributes` | Extra event, logger, thread, or exception fields | Contains needed fields and no secrets? |
| `TraceId` / `SpanId` / `TraceFlags` | Tracing context associated with log | Present when a span is active? |
| `Resource` | Service/process/container emitting the log | Accurate `service.name`, environment, and instance identity? |
| `Instrumentation Scope` | Library/bridge creating the `LogRecord` | Identifies bridge and version? |

A log record can legitimately exist without a Trace ID/Span ID, such as startup logs before any request or logs from an untraced background task. Do not treat every log lacking trace context as an error; distinguish logs inside request context from standalone logs.

## 4. Testing severity mapping

OpenTelemetry standardizes severity into numeric ranges. Bridges usually preserve `SeverityText` from the backend level name and map it to the corresponding `SeverityNumber`.

| Common logging level | OpenTelemetry `SeverityNumber` | Group |
|---|---:|---|
| `TRACE` | 1–4 | `TRACE` |
| `DEBUG` | 5–8 | `DEBUG` |
| `INFO` | 9–12 | `INFO` |
| `WARN` / `WARNING` | 13–16 | `WARN` |
| `ERROR` | 17–20 | `ERROR` |
| `FATAL` | 21–24 | `FATAL` |

Specific numbers within each range may depend on the bridge's mapping; do not assume every framework uses the exact same integer for a given level. Assert both `SeverityText` and `SeverityNumber`, not merely color or label rendering in the backend UI.

Note: the logging level `TRACE` is a very detailed log level, not OpenTelemetry's Trace signal. The two concepts share a name but serve completely different purposes.

## 5. Testing logging backend thresholds and filters

A log record can be dropped before reaching the OTel appender due to logger level or appender filters. For example, if the root logger is set to `INFO`, `DEBUG` and `TRACE` events may not be created or forwarded even when the OTel Collector is working normally.

Check these layers:

- Level on specific loggers and the root logger.
- Logger additivity/inheritance in Logback or Log4j2.
- Filters on appenders and filters by marker/package.
- Async appender queue and discard policy.
- Minimum severity settings on the bridge/appender if configured separately.
- Collector filter processor or backend ingestion policy.

To diagnose missing logs, temporarily use an isolated test logger and emit one event at each level: `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR`. Inspect records at the capture point closest to the backend, then trace backward through the appender and Collector. Do not enable `TRACE`/`DEBUG` across production just to test the bridge, as that can generate huge log volumes and expose sensitive data.

## 6. Configuring the Logback appender for OpenTelemetry

With Logback, use an OpenTelemetry Logback appender compatible with your Logback version. Artifact and class names are published per instrumentation version line; a common class in the Logback appender module is:

```xml
<appender name="OTEL"
          class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender">
</appender>

<root level="INFO">
    <appender-ref ref="CONSOLE" />
    <appender-ref ref="OTEL" />
</root>
```

This is a structural example, not a complete configuration for every version. Add the matching dependency version and connect the appender to the `OpenTelemetry` instance per your module's documentation. Do not assume XML alone instantiates the SDK, `LoggerProvider`, or OTLP exporter. If the Java agent already installs a bridge/appender for the logging backend, avoid adding a second appender for the same events.

For Log4j2, use the appender/module built for your Log4j2 version line; do not copy Logback class names. Confirm which backend is actually loaded at runtime, because Spring Boot defaults to Logback while other dependencies might swap the backend.

## 7. Testing the SDK Logs API with InMemoryLogRecordExporter

Unit tests can build an independent `LoggerProvider` and use an in-memory exporter to inspect records without a Collector or real backend. OpenTelemetry Java SDK testing provides `InMemoryLogRecordExporter` in versions supporting the Logs testing API.

Example:

```java
// Test scope: io.opentelemetry:opentelemetry-sdk-testing
// Align this dependency with the OpenTelemetry SDK version used by the application.
import static org.assertj.core.api.Assertions.assertThat;

import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.SimpleLogRecordProcessor;
import io.opentelemetry.sdk.logs.data.LogRecordData;
import io.opentelemetry.sdk.testing.exporter.InMemoryLogRecordExporter;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import org.junit.jupiter.api.Test;

class OTelLogRecordTest {
    @Test
    void logInsideSpanCarriesTraceAndSpanContext() {
        InMemoryLogRecordExporter logExporter = InMemoryLogRecordExporter.create();
        InMemorySpanExporter spanExporter = InMemorySpanExporter.create();

        Resource resource = Resource.create(io.opentelemetry.api.common.Attributes.of(
                AttributeKey.stringKey("service.name"), "checkout-test"));
        SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
                .setResource(resource)
                .addLogRecordProcessor(SimpleLogRecordProcessor.create(logExporter))
                .build();
        SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
                .setResource(resource)
                .addSpanProcessor(SimpleSpanProcessor.create(spanExporter))
                .build();

        OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
                .setLoggerProvider(loggerProvider)
                .setTracerProvider(tracerProvider)
                .build();

        Logger logger = openTelemetry.getLogsBridge().get("checkout-test");
        Tracer tracer = openTelemetry.getTracer("checkout-test");
        Span span = tracer.spanBuilder("POST /orders").startSpan();

        try (Scope scope = span.makeCurrent()) {
            logger.logRecordBuilder()
                    .setContext(Context.current())
                    .setSeverity(Severity.INFO)
                    .setSeverityText("INFO")
                    .setBody("Order accepted")
                    .setAttribute(AttributeKey.stringKey("order.id"), "ORD-1001")
                    .emit();
        } finally {
            span.end();
        }

        assertThat(logExporter.getFinishedLogRecordItems()).hasSize(1);
        assertThat(spanExporter.getFinishedSpanItems()).hasSize(1);

        LogRecordData record = logExporter.getFinishedLogRecordItems().get(0);
        assertThat(record.getSeverity()).isEqualTo(Severity.INFO);
        assertThat(record.getSeverityText()).isEqualTo("INFO");
        assertThat(record.getAttributes().get(AttributeKey.stringKey("order.id")))
                .isEqualTo("ORD-1001");
        assertThat(record.getSpanContext().getTraceId())
                .isEqualTo(span.getSpanContext().getTraceId());
        assertThat(record.getSpanContext().getSpanId())
                .isEqualTo(span.getSpanContext().getSpanId());
        assertThat(record.getResource().getAttributes()
                .get(AttributeKey.stringKey("service.name")))
                .isEqualTo("checkout-test");

        openTelemetry.close();
    }
}
```

This example illustrates setting up a test pipeline. The Logs SDK API, testing exporter, and record getters may vary across OpenTelemetry Java versions; align SDK/testing modules on the same release line and verify method names in your project's version. In real tests, retrieve exported records and assert `SeverityText`, `SeverityNumber`, `Body`, attributes, Resource, and `SpanContext`. Always close providers/exporters after tests to prevent leaking threads or state across tests.

## 8. Testing Trace ID and Span ID on logs

One of the core benefits of an OTel log bridge is linking logs to the active trace. Test two contrasting cases:

1. Log emitted within a span's scope: the `LogRecord` should carry the corresponding Trace ID, Span ID, and `TraceFlags` if the bridge supports context correlation.
2. Log emitted outside a span: the record must not inherit a stale Trace ID/Span ID from a previous request.

Manual check example:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

Logger slf4jLogger = LoggerFactory.getLogger(OrderService.class);
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    slf4jLogger.info("Payment authorized");
}
finally {
    span.end();
}
```

With a logging facade/backend, how the bridge reads the current context depends on the integration. Some appenders read OpenTelemetry `Context` directly; some logging setups also populate `trace_id` and `span_id` into MDC for JSON/console formatting. Do not treat MDC as the sole source of OTel `LogRecord` context: MDC fields and `LogRecord` TraceId/SpanId are two separate mechanisms and must be tested independently if both are used.

Verify:

- Trace ID is 32 hex characters and Span ID is 16 hex characters when rendered as text.
- Trace ID/Span ID on the log match the active span in the test.
- `TraceFlags` reflects the context's sampled state.
- Logs outside context do not inherit old IDs after the request ends.
- Context is preserved across executor/reactive callbacks if supported by the integration.

## 9. Testing severity mapping and thresholds

Create a test matrix for every level the application uses:

| Log call | Expected backend level | Expected OTel `SeverityText` | Expected OTel `SeverityNumber` range |
|---|---|---|---:|
| `logger.trace(...)` | `TRACE` | `TRACE` | 1–4 |
| `logger.debug(...)` | `DEBUG` | `DEBUG` | 5–8 |
| `logger.info(...)` | `INFO` | `INFO` | 9–12 |
| `logger.warn(...)` | `WARN` | `WARN` | 13–16 |
| `logger.error(...)` | `ERROR` | `ERROR` | 17–20 |

If using Log4j2 `FATAL` or JUL `SEVERE`, add tests for those backend-specific mappings. Assert both emitted logs and logs dropped by thresholds. For instance, root level `INFO` must suppress `TRACE`/`DEBUG` while still emitting `INFO`/`WARN`/`ERROR` unless further filtered by appenders or Collector.

Do not just assert the string `INFO` inside the body. `SeverityText` and `SeverityNumber` reside in dedicated `LogRecord` fields; backends may render different labels depending on mapping.

## 10. Testing Resource and attributes

The log bridge should retain the emitting service's Resource, such as:

- `service.name`
- `service.version`
- `deployment.environment.name`
- `service.instance.id` if configured

These fields distinguish logs across instances and environments. Do not put request-specific values into Resource, because Resource describes the emitter, not an individual event.

Verify attributes against the application's logging schema:

- Logger name and thread name if provided by the bridge.
- Exception type/message/stack trace per policy.
- Event attributes have proper data types.
- MDC fields contain only approved keys.
- No `Authorization`, cookies, passwords, API keys, or sensitive payloads.

Body can be a string or a structured value depending on the Logs API and bridge. Avoid serializing entire request objects into the body; prefer clean diagnostic information.

## 11. Testing MDC and structured logging

Many Spring Boot apps use MDC to attach fields to log patterns, such as request ID, trace ID, or tenant label. MDC is typically thread-bound; when moving to an executor or reactive scheduler, values may be dropped or leak to the next task if the integration does not manage them properly.

Test:

- MDC set in request A does not appear in request B.
- Context propagates across `@Async`, `CompletableFuture`, executors, or Reactor per the active mechanism.
- MDC is cleared/restored when the scope ends.
- The log bridge does not automatically copy all MDC keys into attributes without an allowlist.
- JSON encoders preserve consistent data types and field names.

OpenTelemetry trace correlation should rely on `Context` propagation. MDC is a helper layer for human-readable or JSON log formatting; it does not replace W3C Trace Context.

## 12. Testing async and reactive context

A log during an HTTP request may be emitted on another thread after work hops to an executor or Reactor. If context propagation fails, the log still appears without Trace ID/Span ID or carries the wrong context.

Write a test with these steps:

1. Start a server span or test span.
2. Dispatch work through the real executor/reactive pipeline used by the application.
3. Emit a log inside the callback.
4. Wait for completion and read records from the test exporter.
5. Assert Trace ID/Span ID match the parent or active span per design.
6. Emit a subsequent log outside context and verify no stale IDs remain.

Do not patch propagation with a hand-rolled `ThreadLocal` if OpenTelemetry `Context`/`ContextStorage` or framework instrumentation already provides an appropriate mechanism. Test against the same executor/reactive integration used in production; testing a synchronous `Runnable` does not prove async context works.

## 13. Testing for duplicate logs and bridge recursion

Logs can be duplicated when:

- The same event is attached to two OTel appenders.
- The Java agent automatically configures a bridge while the application adds a manual appender.
- Logback/Log4j2 additivity routes events through both a child logger appender and the root appender unintentionally.
- The same log is exported directly via OTLP and also collected from stdout/filelog.
- The Collector receives the same record from two receivers/pipelines and exports to the same backend.
- Retries/replay create re-ingested copies downstream.

Recursion loops can occur if internal logs from the exporter/bridge itself are captured by the appender and sent through that same exporter. When export fails, the bridge logs an error via the logging backend, the appender exports that error log, and the loop repeats.

To detect these issues:

1. Emit exactly one test log with a unique marker like `bridge-test-<uuid>`.
2. Check record counts at the capture appender, Collector receiver, and backend.
3. Compare timestamp, body, Trace ID, Resource, and instrumentation scope.
4. Temporarily disable each ingest path (OTLP appender, stdout/filelog, Collector pipeline) in staging to isolate where the duplicate originates.
5. Inspect OTel SDK/exporter loggers and configure filters to prevent recursion.

Never use a dynamic marker as a metric label. The marker is solely for log testing and must be excluded from production telemetry.

## 14. End-to-end testing with Spring Boot

`@SpringBootTest` can boot the application context and send a real request to a controller. Tests should verify logs emitted within request context, not only direct logger calls.

Test structure example:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderLoggingIntegrationTest {
    @Autowired TestRestTemplate http;

    @Test
    void requestLogIsCorrelated() {
        ResponseEntity<String> response = http.getForEntity("/test/log-order", String.class);
        assertThat(response.getStatusCode().is2xxSuccessful()).isTrue();

        // Read LogRecords from test exporter/capture appender.
        // Assert body, severity, service.name, and trace/span context.
    }
}
```

To test the real bridge, configure the test application with the same logging backend and OTel appender/agent integration as production. Use a test profile with an in-memory exporter or capture appender; avoid sending test logs to production backends. If using the Java agent, run tests in a forked JVM with the exact `-javaagent` and properties under test, since agent instrumentation cannot be fully simulated by unit tests in an already-started JVM.

## 15. Inspecting logs at the Collector

Once the bridge passes at the SDK/appender level, verify the Collector receives and forwards records:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    logs:
      receivers: [otlp]
      exporters: [debug]
```

The debug exporter is useful in test environments to inspect severity, body, attributes, Resource, and trace context. Do not leave high verbosity enabled long-term in production, as log output may contain sensitive data and add high volume. If the pipeline uses filter/transform processors, inspect both before and after processors to see where records are modified or dropped.

## 16. Recommended test matrix

| Category | Test case | Expected result |
|---|---|---|
| Bridge wiring | Single event through Logback/Log4j2 appender | One OTel `LogRecord` created |
| Severity | `TRACE`/`DEBUG`/`INFO`/`WARN`/`ERROR` | `SeverityText` and `SeverityNumber` mapped properly; thresholds work |
| Body | Plain messages and structured events | Body/attributes preserve expected schema |
| Trace correlation | Log inside active span | `TraceId`/`SpanId`/`TraceFlags` match context |
| No context | Log outside span | No stale IDs or fabricated context |
| Resource | Multiple services/instances | `service.name` and instance identity accurate |
| MDC | Request A and Request B | No MDC leak across requests; only allowlisted keys emitted |
| Async | Executor/Reactor callback | Context preserved or omitted per intended policy, never misassigned |
| Exception | Error log with throwable | Useful exception fields without leaking secrets |
| Filtering | Root/appender/Collector thresholds | Records kept/dropped per policy |
| Duplicate | OTel appender and stdout/filelog both enabled | Unintended ingest path detected and removed |
| Recursion | Exporter/bridge logs an error | No infinite recursion loop |
| Shutdown | App stops with flush | Enqueued records flush within design timeout |

## 17. Troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| No logs in backend | Bridge/appender missing, wrong backend, or exporter misconfigured | Check runtime backend, appender status, and OTLP exporter |
| Logs appear in console but not OTel | Only console appender present or threshold/filter blocks OTel appender | Check appender refs, logger levels, and bridge wiring |
| Logs sent twice | Two appenders, agent + manual bridge, stdout/filelog + OTLP, or Collector fan-out | Use marker test and trace each ingest path |
| Severity always `INFO` | Broken bridge mapping or backend renders simplified label | Inspect `SeverityText`/`SeverityNumber` in `LogRecord` |
| Log missing Trace ID/Span ID | Emitted outside active context or bridge does not read `Context` | Test inside span scope, check propagation and bridge support |
| Trace ID in MDC but missing in `LogRecord` | MDC integration and OTel `LogContext` are separate paths | Check bridge context correlation; assert `LogRecord` `SpanContext` |
| Async logs lose correlation | Context not propagated across executor/reactive scheduler | Check framework instrumentation/context wrapping |
| Previous request's MDC appears on next request | MDC not cleared/restored | Check `finally`/scope cleanup and async appender behavior |
| Logs lost at shutdown | Async appender/SDK queue did not flush | Check shutdown hooks, `forceFlush`, and grace period |
| Exporter error causes infinite logs | Bridge captures internal logs of the exporter itself | Exclude/filter internal loggers and prevent recursive reporting |
| Wrong or empty Resource | SDK provider/agent uses different Resource than expected | Check `service.name`, environment, and provider config |

## Implementation checklist

- [ ] Identify the SLF4J facade and concrete logging backend in the Spring Boot runtime.
- [ ] Select exactly one OTel bridge/appender matching the backend and version.
- [ ] Verify the Java agent/starter does not auto-install a duplicate bridge alongside a manual appender.
- [ ] Pick one canonical log export path (direct OTLP or stdout/filelog) or clearly separate two destinations.
- [ ] Test `TRACE`/`DEBUG`/`INFO`/`WARN`/`ERROR` and `SeverityText`/`SeverityNumber`.
- [ ] Check logger thresholds, additivity, and appender filters.
- [ ] Assert body, Resource, attributes, exceptions, and instrumentation scope.
- [ ] Assert Trace ID/Span ID/`TraceFlags` inside active spans and their absence outside context.
- [ ] Test MDC and async/reactive context separately from OTel `LogRecord` context.
- [ ] Emit a unique marker to detect duplicates and bridge recursion.
- [ ] Check the Collector logs pipeline before/after processors and backend ingestion.
- [ ] Redact tokens, cookies, passwords, PII, and sensitive payloads.
- [ ] Flush/close providers and async appenders within the shutdown timeout.

A log bridge is reliable only when records follow a single path, severity maps accurately, and context is attached at the right moment. Verify `LogRecord` at the SDK layer first, then inspect the Collector and backend; compare `SeverityText`/`SeverityNumber`, Resource, attributes, and `TraceId`/`SpanId` rather than eyeballing message text. For Java/Spring Boot, inventory the logging backend, agent/starter/appender, and stdout collection to eliminate duplicate bridges, preserve log correlation across async boundaries, and prevent recursion loops when exporters encounter errors.
