# Distinguishing Exporting Logs via OTLP from Injecting Trace ID into MDC

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish exporting LogRecords via OTLP from injecting trace ID/span ID into the logging framework's MDC.
- Describe the pipeline from an application log event to the OpenTelemetry Logs SDK, OTLP exporter, Collector, and backend.
- Explain how trace context is attached to a LogRecord and how MDC adds correlation fields to text/JSON logs.
- Configure log patterns in Java/Spring Boot to display `trace_id`, `span_id`, and `trace_flags`.
- Choose a suitable Java agent, MDC instrumentation, and OTLP logging appender without exporting duplicate logs.
- Handle MDC in thread pools, asynchronous logging, and reactive flows to avoid context leakage.
- Test log correlation and OTLP log export independently while controlling sensitive data.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context. When a request generates logs across multiple services, operators need to search logs by trace and view logs alongside related spans.

Two concepts are frequently confused:

- **Exporting logs via OTLP:** converting a log event into an OpenTelemetry `LogRecord` and sending it over OTLP to a Collector or backend. This is a log transport and storage pipeline.
- **Injecting trace ID into MDC:** adding trace ID/span ID into the Mapped Diagnostic Context of SLF4J/Logback/Log4j so text or JSON logs contain correlation fields. This is a way to make logs easier to link with traces in an existing logging setup.

Both can be implemented together, but they solve different needs. MDC does not automatically export logs via OTLP. Conversely, exporting LogRecords via OTLP does not mean console log patterns will display the trace ID.

## 1. Two Different Goals

| Criterion | Export logs via OTLP | Inject trace ID into MDC |
|---|---|---|
| Purpose | Transport log events as OpenTelemetry Logs. | Add correlation fields to logging framework log events. |
| Main components | LogRecord, LoggerProvider, LogRecordProcessor, OTLP exporter, Collector. | SLF4J/Logback/Log4j MDC and log pattern/JSON encoder. |
| Output | OTLP Logs signal to Collector/backend. | Text or JSON log lines, usually via stdout/file/appender. |
| Trace context | Can be stored in TraceId, SpanId, TraceFlags fields of LogRecord. | Usually represented by keys such as `trace_id`, `span_id`, `trace_flags`. |
| Impact | Establishes a log export and storage pipeline. | Helps search logs by trace/span ID in the logging system. |
| What it does not do automatically | Does not automatically change Logback console/file patterns. | Does not automatically create an OTLP exporter or LogRecord. |

For example, a console log line showing `trace_id=4bf...` is the result of MDC being rendered by a pattern or JSON encoder. For that log to appear in the OTLP Logs pipeline, the application still needs a logging appender/bridge together with a configured Logs SDK and exporter.

## 2. What Are OTLP Logs?

OpenTelemetry Logs represents logs as `LogRecord`. A LogRecord is structured data, not just a text string. Common fields include:

- **Timestamp:** time when the log event occurred according to the log source.
- **ObservedTimestamp:** time when the OpenTelemetry Collector/SDK observed the log, useful when the original timestamp is absent or to distinguish event time from receipt time.
- **SeverityText/SeverityNumber:** severity level such as INFO, WARN, or ERROR and the normalized severity number.
- **Body:** primary content of the log, which can be a string or AnyValue structure.
- **Attributes:** structured fields such as event type code, endpoint template, or safe business outcome.
- **Resource:** service/process/host/deployment emitting the log, e.g., `service.name` and `service.instance.id`.
- **Instrumentation Scope:** library or component creating the LogRecord.
- **TraceId, SpanId, TraceFlags:** associated trace context, if present.

When a backend supports OpenTelemetry Logs, logs can be queried by Resource, severity, attributes, and trace context rather than only substring-searching message text.

## 3. Pipeline for Exporting Logs via OTLP

A common pipeline:

```mermaid
flowchart LR
    A[SLF4J / Logback event]
    B[Appender or bridge]
    C[OpenTelemetry LogRecord]
    D[LoggerProvider and processor]
    E[OTLP Logs exporter]
    F[OpenTelemetry Collector]
    G[Logs backend]
    A --> B --> C --> D --> E --> F --> G
```

A logging framework appender/bridge converts log events into LogRecords using the OpenTelemetry Logs API. The SDK applies LogRecordProcessor, and the OTLP exporter sends the Logs signal to the Collector. The Collector can enrich Resource, filter attributes, batch, route, and export to the backend. The Logs API is a bridge contract for logging library/appender authors; regular Java applications continue using SLF4J/Logback/Log4j to log.

### 3.1. An exporter is not MDC

The OTLP exporter cares about LogRecords and transport configuration. It does not need MDC to send a log record. If trace context is attached to the LogRecord, the backend can link the log to the trace without parsing `trace_id` from message text.

MDC can be read by an appender/bridge and mapped to LogRecord attributes. However, mapping depends on the specific appender and configuration. Do not assume every OTLP exporter automatically captures all MDC or turns an MDC key into the LogRecord's standard `TraceId` field.

### 3.2. Choosing one clear export path

In Java/Spring Boot, logs can be collected in multiple ways:

- A logging framework appender/bridge converts log events into LogRecords and sends them to the OpenTelemetry Logs SDK.
- Logs are written to stdout/files, and then the Collector or an agent collects them from that source using an appropriate receiver.

These paths can coexist when there is a clear purpose, but avoid sending the same log event down multiple paths to the same backend. If a log is both exported directly by an appender and read from stdout by the Collector, the backend may see duplicate records.

## 4. Trace Context in a LogRecord

A LogRecord can carry TraceId, SpanId, and TraceFlags. These are OpenTelemetry Logs' structured trace context fields, unlike a `trace_id=...` string inside Body.

When a log occurs inside a current span, a suitable integration can attach that context to the LogRecord. The Logs API is a **Log Bridge API** for logging appender/bridge authors to convert log events from SLF4J, Logback, Log4j, or JUL into LogRecords. Regular Java/Spring Boot applications should keep logging with their familiar logging framework; the appender/bridge calls the Logs API.

When the appender creates a LogRecord, it can attach the current Context so the record carries TraceId, SpanId, and TraceFlags. In the Java API, `LogRecordBuilder` supports `setContext(Context.current())`, `setSeverity(...)`, `setBody(...)`, and `setAttribute(AttributeKey<T>, value)`. Mapping details depend on the appender. Do not use the Logs API as a replacement for SLF4J/Logback in business code.

### 4.1. Logs outside a span

Logs can be written when no span is current, such as startup logs or standalone scheduled tasks. In that case, the LogRecord still has Timestamp, Severity, Body, Attributes, and Resource, without necessarily having TraceId/SpanId. Do not create fake traces just so every log has a trace ID.

### 4.2. TraceId and SpanId have different meanings

- TraceId groups spans belonging to the same request or distributed workflow.
- SpanId identifies a specific span within the trace.
- TraceFlags contains trace flags, where the sampled flag indicates the propagated sampling decision.

A log inside a child span can share the same TraceId while having a different SpanId from a log in the parent span. This allows operators to view logs across an entire trace or focus on the exact operation.

## 5. What Is MDC?

MDC (Mapped Diagnostic Context) is a key-value map that a logging framework binds to the current execution flow. With SLF4J, the `MDC` API allows adding, reading, and removing values. Logback or Log4j2 can inject those values into log lines via patterns or JSON encoders.

Examples of commonly used correlation keys:

- `trace_id`: current trace ID.
- `span_id`: current span ID.
- `trace_flags`: current trace flags.

MDC is not OpenTelemetry Context. OTel Context carries spans and context values via OpenTelemetry propagation; MDC is the logging framework's context map. The two mechanisms can be bridged, but they are not automatically unified in every configuration.

## 6. Displaying Trace ID in Logback/Spring Boot

With Spring Boot defaulting to Logback, log patterns can read MDC keys using `%X{key}`.

Example `application.properties`:

```properties
logging.pattern.level=trace_id=%mdc{trace_id} span_id=%mdc{span_id} trace_flags=%mdc{trace_flags} %5p
```

Or in `logback-spring.xml`:

```xml
<configuration>
  <property name="CONSOLE_LOG_PATTERN"
            value="%d{yyyy-MM-dd'T'HH:mm:ss.SSS} %-5level [trace_id=%X{trace_id} span_id=%X{span_id}] %logger{36} - %msg%n" />

  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>${CONSOLE_LOG_PATTERN}</pattern>
    </encoder>
  </appender>

  <root level="INFO">
    <appender-ref ref="CONSOLE" />
  </root>
</configuration>
```

The pattern only reads values supplied to the logging event. If no instrumentation or bridge code has placed `trace_id` and `span_id` into the event context, the fields may be empty. A pattern neither creates trace context nor exports logs via OTLP.

### 6.1. JSON logging

If using a JSON encoder, map MDC keys to separate fields instead of concatenating them into message text. Example JSON log structure:

```json
{
  "timestamp": "2026-12-05T10:00:00.123Z",
  "level": "INFO",
  "message": "Order accepted",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01"
}
```

This is an example JSON log formatted by the logging framework. The trace fields here are data within the log event; they do not automatically become the TraceId/SpanId fields of an OTLP LogRecord unless a receiver/appender maps them properly.

## 7. Injecting Trace Context into MDC

### 7.1. Automatically via Java agent/instrumentation

The OpenTelemetry Java agent includes instrumentation for several logging frameworks to inject trace context into the MDC map attached to a logging event. When enabled and compatible with the Logback/Log4j version in use, keys like `trace_id`, `span_id`, and `trace_flags` can be added when the log event is created while a span is current.

With some instrumentations, keys are added to the MDC map that Logback passes to the appender/encoder; they are not necessarily written into the SLF4J `MDC` ThreadLocal. Consequently, the log pattern can read `trace_id` while calling `MDC.get("trace_id")` from application code still returns `null`. Exact capabilities and configuration depend on the agent version, framework, and enabled instrumentation. Check documentation for your exact deployed version and verify actual values in test logs. Do not infer that merely adding OpenTelemetry API/SDK dependencies populates MDC automatically.

If not using the Java agent, the `opentelemetry-logback-mdc-1.0` library provides an appender that wraps an existing appender and adds trace context to the logging event. Configuration example:

```xml
<appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
  <encoder>
    <pattern>%d{HH:mm:ss.SSS} trace_id=%X{trace_id} span_id=%X{span_id} trace_flags=%X{trace_flags} %msg%n</pattern>
  </encoder>
</appender>

<appender name="WITH_TRACE" class="io.opentelemetry.instrumentation.logback.mdc.v1_0.OpenTelemetryAppender">
  <appender-ref ref="CONSOLE" />
</appender>

<root level="INFO">
  <appender-ref ref="WITH_TRACE" />
</root>
```

This is an MDC appender, not an OTLP Logs exporter. It wraps `ConsoleAppender` to attach trace context to log events; logs still go to console via the inner encoder. Java agent MDC instrumentation likewise only attaches trace context to logging events without emitting Logs telemetry itself.

### 7.2. Manually via SLF4J MDC

Without automatic integration, the application can bridge from the current span to MDC at processing boundaries. Illustrative example:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import org.slf4j.MDC;

Map<String, String> previous = MDC.getCopyOfContextMap();
try {
    MDC.remove("trace_id");
    MDC.remove("span_id");
    MDC.remove("trace_flags");
    SpanContext spanContext = Span.current().getSpanContext();
    if (spanContext.isValid()) {
        MDC.put("trace_id", spanContext.getTraceId());
        MDC.put("span_id", spanContext.getSpanId());
        MDC.put("trace_flags", spanContext.getTraceFlags().asHex());
    }

    orderService.submit(request);
} finally {
    if (previous == null) {
        MDC.clear();
    } else {
        MDC.setContextMap(previous);
    }
}
```

This snippet must be placed within the scope where the span has already been activated as current. `MDC.getCopyOfContextMap()` saves the prior state for restoration; `finally` prevents the current request's values from leaking into subsequent work on the same thread. This example writes directly to the SLF4J MDC ThreadLocal. It differs from Java agent Logback MDC instrumentation, which may add keys to the logging event's MDC map without mutating the ThreadLocal. In production, encapsulate the bridge in a filter/interceptor or wrapper with a clear lifecycle rather than repeating it in every method.

### 7.3. Adding MDC alone does not replace Context propagation

Injecting trace ID into MDC only helps the logging framework display correlation fields. When a request calls another service, OpenTelemetry Context propagation is required to inject/extract trace context over HTTP/RPC/messaging. Do not use MDC as the authoritative source for creating downstream parent spans.

## 8. Thread Pools, Async Logging, and Reactive Flows

MDC is typically based on ThreadLocal. Thread pools reuse threads, so MDC values must be restored after each task. Otherwise, logs of a subsequent request may carry the trace ID of a previous request.

### 8.1. Executor and CompletableFuture

When offloading work to an executor:

- Capture the OpenTelemetry `Context` at the submission site.
- Use agent/framework instrumentation or `Context.wrap(...)` to activate the context inside the callback.
- Bridge context to MDC within the callback's scope if log patterns need MDC.
- Restore MDC and close `Scope` on the proper thread when the callback ends.

Do not copy only the MDC map while ignoring OTel Context. If code needs to create child spans, the current OTel Context must be propagated properly.

### 8.2. Async appender

With asynchronous logging, log events are typically created on the business thread and handed off to an appender thread. Check whether the encoder/appender snapshots MDC at event creation time. If the appender reads MDC later on the log-processing thread, values may have been lost or belong to another task.

Prefer logging framework mechanisms that store context in the event before enqueueing. Test with a real `AsyncAppender` rather than testing synchronous logging only.

### 8.3. Spring WebFlux/Reactor

Reactive pipelines can switch threads when using `publishOn`, `subscribeOn`, or schedulers. MDC ThreadLocal does not automatically follow Reactor signals. Use a propagation integration compatible with your Reactor/OpenTelemetry version; if bridging manually, activate MDC only within the executing callback and restore it afterward.

Do not leave MDC or `Scope` open from pipeline declaration until pipeline completion on another thread.

## 9. Combining OTLP Logs and MDC

A system can use both mechanisms simultaneously:

1. The Java agent or Logback MDC appender puts trace context into the logging event's MDC map so console/file/JSON logs have `trace_id` and `span_id`.
2. A separate Logback OTLP/OpenTelemetry appender converts log events into LogRecords and feeds them into the Logs SDK pipeline.
3. LogRecords carry structured TraceId/SpanId/TraceFlags fields if the integration maps context properly.
4. The Collector receives OTLP Logs, enriches Resource, and forwards to the backend.

In that setup, text logs remain useful for developers reading directly; OTLP Logs provide a centralized pipeline and structured correlation. Verify whether MDC fields are mapped to LogRecord attributes or trace context fields, and avoid assuming presence in text guarantees the backend receives the proper standard fields.

### 9.1. Two styles of correlation

| Style | What must the backend do? | Advantage |
|---|---|---|
| LogRecord TraceId/SpanId fields | Read standard trace context fields in OTLP Logs. | Structured correlation without parsing Body. |
| `trace_id`/`span_id` in Body or Attributes from MDC | Parse/index log fields per configuration. | Useful for text/JSON logs and existing logging systems. |

If the backend supports both, prefer standard trace context fields for log-to-trace linking; keep MDC fields if needed for compatibility with console, files, or existing log pipelines.

## 10. Choosing an Integration Approach in Java/Spring Boot

| Need | Suitable Implementation | What to Check |
|---|---|---|
| Only want trace ID to appear on console | Java agent MDC instrumentation or manual bridge + Logback pattern. | Framework/version, key names, and cleanup. |
| Want text/JSON logs collected by existing log system | MDC + structured logging encoder + collector/agent reading stdout/files. | Parser, field mapping, and duplicate ingestion. |
| Want log events to flow through OpenTelemetry Logs pipeline | Compatible logging appender/bridge + LoggerProvider/OTLP exporter. | Resource, severity, timestamps, attributes, and trace context. |
| Want both text logs and OTLP Logs | Combine MDC instrumentation with OTLP logging appender. | Avoid duplicate exports and verify context mapping. |
| Want minimal application code changes | Java agent and supported instrumentation. | Agent version, logging framework, and autoconfiguration. |

### 10.1. Using the OpenTelemetry Logs API via an appender

The Logs API is the bridge contract an appender uses to convert log events into LogRecords. With Spring Boot/Logback, a compatible appender can forward SLF4J/Logback events to the OpenTelemetry Logs SDK while the application keeps logging via `logger.info(...)`, `logger.warn(...)`, or `logger.error(...)`.

Example export appender configuration:

```xml
<appender name="OpenTelemetry"
          class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender" />

<root level="INFO">
  <appender-ref ref="CONSOLE" />
  <appender-ref ref="OpenTelemetry" />
</root>
```

The appender must be installed with an `OpenTelemetry` instance configured with the Logs SDK and OTLP exporter during application startup. Class name, install method, and artifact version must match the `opentelemetry-logback-appender-1.0` version in use. This configuration illustrates the Logs export path; it differs from the MDC appender that only adds trace fields to log events.

Example installing the appender using the initialized SDK instance:

```java
import io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender;

OpenTelemetryAppender.install(openTelemetrySdk);
```

`openTelemetrySdk` must already have LoggerProvider/LogRecordProcessor and an OTLP LogRecord exporter configured before the appender emits logs. The export appender and the MDC appender share the same simple class name `OpenTelemetryAppender` but reside in two different packages/artifacts; be sure to use the right fully qualified class name.

### 10.2. Using a logging appender/bridge

For applications already using SLF4J/Logback, `opentelemetry-logback-appender-1.0` converts existing log events into LogRecords. Configure the appender with an installed `OpenTelemetry` instance and pick an implementation compatible with your logging framework/version. Verify how the appender maps MDC, markers, exceptions, timestamps, severity, and trace context.

Do not install multiple appenders that export the same event without explicit filters/routing.

### 10.3. Java agent

The Java agent can automatically instrument frameworks, propagate context, and support MDC correlation for recognized libraries. Certain log export features depend on specific instrumentation, extensions, or appenders. Check capabilities per version; do not equate “MDC correlation is enabled” with “OTLP Logs exporter is configured.”

## 11. Resource and Log Attributes

Resource describes where logs are emitted from. Useful attributes often include:

- `service.name`: service name, e.g., `orders-api`.
- `service.version`: application version.
- `service.instance.id`: instance identifier.
- `deployment.environment.name`: environment such as `production` or `staging`.

Log attributes describe the specific event, e.g.:

- `app.order.outcome=accepted`.
- `app.payment.provider=card-gateway` if the value is non-sensitive.
- `http.route=/orders/{orderId}` instead of a URL with a concrete ID.
- `error.type` per semantic conventions when the log describes an error.

Do not put passwords, access tokens, cookies, session secrets, payment details, or personal data into Body, Attributes, or MDC. Trace ID and Span ID are not authentication secrets, nor should they be turned into high-cardinality metric labels.

## 12. Avoiding Duplicate Logs and Severity Mismatches

When combining multiple log paths, define one primary export path for each log event. For example, if a Logback appender sends OTLP directly while the Collector simultaneously reads stdout containing the same event, the backend may receive two records.

Severity also needs consistent mapping:

- DEBUG/TRACE typically map to low severity.
- INFO maps to normal informational events.
- WARN maps to warnings.
- ERROR maps to errors.

Exact mapping depends on the appender/bridge and the OpenTelemetry severity model. Do not infer severity from the Body string when the logging framework already provides a dedicated level. Exceptions should be mapped to attributes or appropriate exception events; avoid merely appending stack traces into an unstructured string if the backend needs to query exception fields.

## 13. Testing OTLP Export and MDC Separately

Test these two goals separately because one can work while the other fails.

### 13.1. Testing MDC correlation

1. Create a span and activate it as current.
2. Emit a log via SLF4J.
3. Verify console/JSON output contains the expected `trace_id` and `span_id`.
4. Close the Scope and verify logs outside the span do not retain stale values.
5. Run two consecutive tasks on the same worker thread to catch context leakage.

### 13.2. Testing OTLP Logs export

1. Configure the Logs SDK or logging appender/bridge with an OTLP exporter.
2. Emit a log event with severity, body, attributes, and current span context.
3. Capture OTLP using a Collector test receiver or suitable in-memory exporter.
4. Verify Resource, Instrumentation Scope, Timestamp/ObservedTimestamp, Severity, Body, and Attributes.
5. Verify structured TraceId/SpanId/TraceFlags if the integration is expected to pass them.

### 13.3. End-to-end testing

Send a request across two services. Verify logs in each service carry the same TraceId, SpanId matches the active span, the trace is exported, logs are exported exactly once, and the backend can open the trace from logs or open logs from the trace.

### 13.4. Testing async and reactive flows

Run tasks across executors, CompletableFuture, and Reactor schedulers. Verify OTel Context is propagated, MDC is set inside callbacks, MDC is restored after callbacks, and no trace ID from an earlier task appears in a later task's logs.

## 14. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Console lacks trace ID | MDC not populated or pattern uses wrong key. | Check Java agent/integration, current span, and `%X{trace_id}`. |
| Console has trace ID but OTLP backend does not link trace | ID only in Body/MDC, not mapped into LogRecord trace fields. | Check appender/bridge and `LogRecord` context mapping. |
| Logs exported via OTLP but console lacks trace ID | OTLP pipeline works, MDC correlation not enabled. | Configure MDC instrumentation or dedicated log pattern. |
| Logs appear twice | Same event goes through OTLP appender and stdout/file collector. | Choose one export path or filter one branch. |
| Previous request's Trace ID appears in next request's log | MDC not cleared/restored when thread is reused. | Use `finally`, wrapper, or supporting instrumentation. |
| Log in async task missing trace ID | OTel Context or MDC not propagated to worker. | Capture/wrap Context and bridge MDC inside callback. |
| WebFlux logs intermittently miss MDC | ThreadLocal does not follow reactive signal across scheduler switches. | Use compatible Reactor context propagation. |
| Log has trace ID but trace does not exist | Trace sampled out, export failed, or ID manually logged by app. | Check sampled flag, trace pipeline, and MDC source. |
| OTLP log missing severity/resource | Appender mapping or SDK Resource misconfigured. | Check LogRecord mapping and LoggerProvider. |

## 15. Implementation Workflow

1. **Clarify the goal.** Do you need text logs with trace ID, centralized OTLP Logs, or both?
2. **Inventory logging frameworks.** Identify SLF4J binding, Logback/Log4j2, existing appenders, and collectors.
3. **Choose the MDC mechanism.** Use agent instrumentation if supported; if bridging manually, manage Scope and per-thread cleanup.
4. **Choose the OTLP Logs path.** Use a compatible logging appender/bridge; configure LoggerProvider and OTLP exporter for the SDK.
5. **Verify trace mapping.** LogRecords need TraceId/SpanId/TraceFlags when a span is current; standalone MDC fields do not replace this mapping.
6. **Configure Resource and log schema.** Standardize `service.name`, version, environment, severity, and attributes.
7. **Check for duplicates.** Ensure a single log event is not exported through multiple paths unintentionally.
8. **Test async/reactive.** Verify Context and MDC are neither lost nor leaked between tasks.
9. **Control data.** Remove secrets/PII, limit attributes, and set appropriate retention.
10. **Monitor the pipeline.** Watch export failures, queues, dropped logs, and log-to-trace navigation.

## 16. Common Misconceptions

- **Putting trace ID into MDC means OTLP Logs are exported.** MDC only supplies key-values to the logging framework; a separate exporter/appender/bridge is required.
- **Enabling OTLP Logs makes the console automatically show trace ID.** The log pattern must read MDC or the encoder must have matching mappings.
- **Trace ID in Body is the same as the LogRecord TraceId field.** The backend may have to parse Body; standard trace context fields carry dedicated semantics.
- **MDC and OpenTelemetry Context are the same object.** They are two different mechanisms and require bridging/propagation.
- **MDC follows thread pools automatically.** ThreadLocal can leak data if not restored after each task.
- **MDC can be used as parent context for downstream spans.** Use OpenTelemetry Context propagation, not MDC strings as the authoritative source.
- **The Java agent always exports logs via OTLP once it adds trace ID to MDC.** MDC instrumentation and Logback/Log4j OTLP appenders are distinct capabilities.
- **The same log can be sent through every appender without impact.** Multiple collection paths can produce duplicates.

## 17. Self-Assessment Checklist

- [ ] I can distinguish OTLP Logs export from MDC trace correlation.
- [ ] I can explain LogRecord, LoggerProvider, processor, and OTLP exporter.
- [ ] I know TraceId/SpanId/TraceFlags are context fields of LogRecord.
- [ ] I can configure a Logback pattern to read MDC keys.
- [ ] I know Java agent MDC instrumentation depends on framework/version.
- [ ] I restore MDC after requests/tasks to avoid thread leakage.
- [ ] I propagate OTel Context across executor/reactive boundaries.
- [ ] I verify whether MDC is properly mapped to LogRecord.
- [ ] I avoid duplicate exports across appenders and the Collector.
- [ ] I test MDC, OTLP export, and end-to-end correlation separately.

## Conclusion

Exporting logs via OTLP and injecting trace ID into MDC are complementary mechanisms. An OTLP logging appender converts log events into structured LogRecords and sends them through the exporter and Collector to the backend; MDC instrumentation puts trace ID/span ID into text or JSON logs so human readers and existing logging systems can find logs by trace. For structured correlation in OpenTelemetry Logs, LogRecords must carry actual TraceId/SpanId/TraceFlags; a string in MDC or Body does not guarantee that. In Java/Spring Boot, explicitly choose an OTLP logging appender for export and the Java agent or MDC appender for log correlation, propagate OTel Context across async/reactive boundaries, and check for duplicate exports. When both pipelines are configured and tested separately, logs remain both human-readable in the application and accurately linked to traces in the backend.
