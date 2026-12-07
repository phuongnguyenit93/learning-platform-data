# Correlating Logs with Trace ID, Span ID, and Trace Flags

In a Java/Spring Boot application, a log like “Unable to process payment” only describes an event at a single component. When a request traverses gateway, checkout, payment, and database, operations teams need to know which request the log belongs to and during which operation it was recorded. OpenTelemetry provides trace context to correlate logs with **Trace ID**, **Span ID**, and **Trace Flags**.

These three fields enable pivoting from logs to traces: Trace ID identifies the entire journey, Span ID identifies the specific operation writing the log, and Trace Flags carries trace control state such as the sampled decision. When a logging framework or the OpenTelemetry Logs SDK attaches these fields to a log record, the backend can find all logs for a trace, open the corresponding span, and compare them against spans in other services.

## 1. Meaning of Trace ID, Span ID, and Trace Flags

A trace consists of multiple spans. Each span represents an operation with a start and end time, such as handling an HTTP request, calling a payment service, or querying a database.

| Field | Meaning | Common Format |
|---|---|---|
| `trace_id` | Identifies the entire trace, shared across spans in the same journey | 32 hexadecimal characters |
| `span_id` | Identifies the current span, changing per operation | 16 hexadecimal characters |
| `trace_flags` | Control flags propagated with trace context, including the sampled bit | 2 hexadecimal characters |

Example of a log recorded during a payment processing span:

~~~json
{
  "timestamp": "2026-12-05T08:30:12.345Z",
  "severity": "ERROR",
  "message": "Payment authorization failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01"
}
~~~

Values in the example illustrate structure only. A trace can have many logs and many spans; logs in the same trace usually share `trace_id`, while `span_id` reflects the active span at the time each log was written.

### 1.1. Trace ID: linking the entire journey

Trace ID identifies a single trace across services. When gateway calls checkout, and checkout calls payment and the database, spans belonging to the same trace keep the same Trace ID if context is propagated properly.

By searching logs by Trace ID, operators can gather events emitted across multiple components during the same request. Trace ID is not a business request ID and should not be regenerated at each service if trace context was already propagated from upstream.

A valid Trace ID is 16 bytes long, typically displayed as 32 hexadecimal characters. An all-zero value is not a valid Trace ID.

### 1.2. Span ID: identifying the operation writing the log

Span ID identifies a specific span within a trace. A log written inside an HTTP server span can carry the server span's Span ID; a log written while calling payment can carry the client span's Span ID if instrumentation has made the client span current.

With Span ID, the backend can display logs right next to the span that generated them. With only Trace ID, operators can still find the trace, but they may have to inspect multiple spans to determine which step produced the log.

A valid Span ID is 8 bytes long, typically displayed as 16 hexadecimal characters. An all-zero value is not a valid Span ID.

### 1.3. Trace Flags: state of the trace context

Trace Flags is an 8-bit flags field in W3C Trace Context. The lowest bit is currently used as the **sampled flag**:

- `01`: sampled bit is set.
- `00`: sampled bit is unset.

These values are hexadecimal representations of the flags byte. Do not interpret the entire trace flags field solely as a boolean if future compatibility is needed; preserve the flags byte when propagating context and inspect only the sampled bit for sampling purposes.

The sampled flag indicates the sampling decision propagated in trace context. It does not prove that the exporter succeeded in sending or that the backend stored the trace. A trace with the sampled flag set can still be missing data due to exporter, Collector, or backend errors.

## 2. Trace Context in W3C traceparent

When one service calls another over HTTP, W3C Trace Context typically propagates context using the `traceparent` header.

Common structure:

~~~text
traceparent: version-trace-id-parent-id-trace-flags
~~~

Example:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Where:

- The leading `00` is the version.
- `4bf92f3577b34da6a3ce929d0e0e4736` is the Trace ID.
- `00f067aa0ba902b7` is the Parent ID of the span making the call.
- `01` is Trace Flags, with the sampled bit enabled.

When the target service receives the header and creates a server span, the Trace ID is preserved; a new Span ID is generated for the span in the target service. The `traceparent` header of the next outgoing call will carry the current span's Span ID as the Parent ID.

### 2.1. Why might the Span ID in a log differ from the Parent ID in the header?

During a request, the server span receiving the request has its own Span ID. When the application calls the payment service, client instrumentation creates a child client span. Logs written while the client span is active can carry that client span's Span ID.

The header sent to payment uses the client span's Span ID as the Parent ID. Therefore, the Span ID in checkout's log and the Parent ID in the outgoing header often match when the log is written inside the client span, whereas the original server span has a different Span ID.

This helps trace the exact operation that triggered the downstream call.

## 3. Correlating Logs with the Current Context

OpenTelemetry Java uses `Context` to hold execution context. When a span is made current, `Span.current()` retrieves that span. A logging integration can read the current Context and attach Trace ID, Span ID, and Trace Flags to logs.

Example reading the current span's information:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

public void inspectTraceContext() {
    Span span = Span.current();
    SpanContext spanContext = span.getSpanContext();

    if (spanContext.isValid()) {
        String traceId = spanContext.getTraceId();
        String spanId = spanContext.getSpanId();
        String traceFlags = spanContext.getTraceFlags().asHex();

        logger.info(
            "Processing request traceId={} spanId={} traceFlags={}",
            traceId,
            spanId,
            traceFlags
        );
    } else {
        logger.info("Processing work without an active trace span");
    }
}
~~~

This snippet illustrates reading context for diagnostics. In production applications, let the logging integration attach correlation fields automatically rather than passing all three values into every log statement.

### 3.1. Context must be current at the moment the log is written

`Span.current()` only returns the span bound in the current execution's Context. It does not search for the most recent span across the entire JVM and does not automatically restore the original request context after work moves to another thread.

If an async task runs on an executor without propagating Context, logs in the worker may lack Trace ID/Span ID or carry an unrelated context. Use supporting instrumentation or wrap the task with the captured Context.

~~~java
import io.opentelemetry.context.Context;

public void scheduleAudit(Executor executor) {
    Context captured = Context.current();

    executor.execute(captured.wrap(() -> {
        logger.info("Writing audit record");
        auditService.write();
    }));
}
~~~

`Context.wrap()` binds the captured Context while the Runnable executes and restores the previous Context after the task finishes. This enables the logging integration to see the correct span context inside the callback.

### 3.2. No current span

A log may be written outside a trace, such as during application startup, a standalone scheduled job, or a background task not tied to a request.

When `SpanContext.isValid()` returns `false`, do not fabricate a fake Trace ID or Span ID to fill the log. You can omit correlation fields or record them as empty per your system schema. If a background task is an operation worth observing, create a meaningful root span for that task.

## 4. Attaching Correlation Fields to an OpenTelemetry LogRecord

The OpenTelemetry Logs Data Model supports trace context fields at the LogRecord level:

- `TraceId`
- `SpanId`
- `TraceFlags`

These are dedicated log record fields, separate from body and business attributes. When a LogRecord is created in a Context with a valid span, the logging bridge or API can attach the trace context so the backend links the log to the trace.

Example using the Logs Bridge API in supported OpenTelemetry Java versions:

~~~java
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.context.Context;

Logger otelLogger = openTelemetry
    .getLogsBridge()
    .get("com.example.checkout");

otelLogger.logRecordBuilder()
    .setContext(Context.current())
    .setSeverity(Severity.ERROR)
    .setBody("Payment authorization failed")
    .emit();
~~~

In the example, `Context.current()` provides the context at log record creation time. The Logs SDK can populate Trace ID, Span ID, and Trace Flags into the corresponding LogRecord fields. API and Logs Bridge support levels depend on the OpenTelemetry Java version; use aligned dependencies and an integration supported by your application version.

### 4.1. Trace context fields differ from log attributes

Do not put Trace ID and Span ID only into arbitrary attributes if your pipeline supports standard trace context fields. When a LogRecord has `TraceId`, `SpanId`, and `TraceFlags` in their proper places, the backend can treat them as correlation metadata rather than ordinary business labels.

For text or JSON logs from Logback/Log4j2, these values are usually written as fields like `trace_id`, `span_id`, `trace_flags`. The Collector or backend must map these fields to the corresponding correlation fields during ingest.

Do not use correlation fields as metric dimensions. Trace ID and Span ID have very high cardinality; they are suitable for looking up logs/traces, not as metric labels.

## 5. Integration with SLF4J, Logback, and Log4j2

Many Spring Boot applications log through SLF4J with Logback or Log4j2. The OpenTelemetry Java agent can instrument supported logging frameworks to inject trace context into MDC (Mapped Diagnostic Context) when a current span exists.

Common keys used in MDC are:

- `trace_id`
- `span_id`
- `trace_flags`

Whether MDC injection is available and how to enable/disable it depends on the Java agent version and the logging framework instrumentation. Check the configuration for your deployed agent version; do not assume every logging backend or framework is automatically supported.

### 5.1. Adding Trace ID, Span ID, and Trace Flags to a Logback pattern

With Logback, MDC keys can be added to the pattern:

~~~xml
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>
                %d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX}
                %-5level
                [%thread]
                [trace_id=%X{trace_id}]
                [span_id=%X{span_id}]
                [trace_flags=%X{trace_flags}]
                %logger{36} - %msg%n
            </pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

When a request has an active span and MDC instrumentation is working, logs may appear as:

~~~text
2026-12-05T08:30:12.345Z ERROR [http-nio-8080-exec-4]
[trace_id=4bf92f3577b34da6a3ce929d0e0e4736]
[span_id=00f067aa0ba902b7]
[trace_flags=01]
c.e.checkout.PaymentService - Payment authorization failed
~~~

When there is no active span, MDC fields may be empty or absent. That is normal for logs outside a trace.

### 5.2. Logback with a JSON encoder

If the backend ingests JSON logs, output the correlation fields as top-level properties instead of combining everything into a single message string.

Example desired JSON structure:

~~~json
{
  "timestamp": "2026-12-05T08:30:12.345Z",
  "level": "ERROR",
  "logger": "com.example.checkout.PaymentService",
  "message": "Payment authorization failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01"
}
~~~

You can configure the logging framework's JSON encoder to extract MDC keys and emit them as fields. Exact configuration names depend on the chosen encoder. Verify the actual JSON after a test run, as some encoders nest MDC inside an `mdc` object instead of promoting fields to the top level.

If the Collector parses logs from stdout, configure the parser to preserve all three fields and map them properly to trace context. Do not parse only message text if correlation data is already in MDC or JSON.

### 5.3. Log4j2 and Thread Context

Log4j2 uses Thread Context Map to store values similar to MDC. Pattern layouts can reference the keys:

~~~xml
<PatternLayout
    pattern="%d %-5p [trace_id=%X{trace_id}] [span_id=%X{span_id}] [trace_flags=%X{trace_flags}] %c - %m%n"/>
~~~

When the Java agent supports and instruments Log4j2, context values can be populated into the Thread Context Map while a span is active. Verify key names and instrumentation status for your agent version.

Do not enable automatic MDC injection while also manually overwriting those keys on every request. The two mechanisms may conflict or leave stale values if cleanup is improper.

## 6. Distinguishing Log Correlation from Trace Propagation

Log correlation and trace propagation relate to the same Context but solve two different problems:

| Mechanism | Purpose | Where Used |
|---|---|---|
| Trace propagation | Passes Trace ID, parent span, and flags across service boundaries | HTTP headers, message metadata |
| Log correlation | Associates logs with the active trace/span | LogRecord fields, MDC, or JSON fields |

When service A calls service B, the propagator injects trace context into the request. When service B receives the request, the propagator extracts context and instrumentation creates a server span. Logs in service B can then use this new Context to record the right Trace ID and Span ID.

Simply adding Trace ID to logs does not propagate trace context to another service. Conversely, working propagation does not mean the logging framework automatically outputs correlation fields. Both paths must be configured.

### 6.1. Do not generate a new Trace ID in each service

If each service generates its own Trace ID for logging, a cross-service request will be split into multiple unlinked log groups. Let W3C Trace Context or your chosen propagator pass context, and use the extracted context when logging.

If an incoming external request has no `traceparent`, the service can start a new trace. Downstream services must then inherit that Trace ID via propagation.

## 7. Correlating Logs with Spans in Different Scenarios

### 7.1. Synchronous requests

In a synchronous flow, server instrumentation typically creates a span and binds it as current while the controller/service executes. Logs written within that scope can receive Trace ID and Span ID automatically.

~~~text
HTTP request
   |
   v
Server span (trace_id=T, span_id=S1)
   |
   +-- Controller log      -> T / S1
   |
   +-- Service span (S2)
          |
          +-- Service log  -> T / S2
          |
          +-- DB client span (S3)
                 |
                 +-- DB log -> T / S3
~~~

Span ID changes when instrumentation opens a child span and makes it current. Trace ID remains the same within the trace.

### 7.2. Asynchronous requests

When work is submitted to an executor, callbacks may execute on a different thread. If Context is not propagated, logs in the callback lack correlation or have the wrong correlation.

Check instrumentation for the executor, CompletableFuture, or async framework you use. If the integration does not propagate Context automatically, capture Context at submission time and use `Context.wrap()` or an equivalent mechanism when executing the callback.

Do not keep a Scope open on the submitting thread for the entire time waiting for the callback. Scope should only cover synchronous execution on the current thread; the callback opens its own Scope from the captured Context.

### 7.3. Scheduled jobs and consumers

A scheduled job can run outside any request trace. You can create a root span for a job run if duration and outcome need tracking. For message consumers, instrumentation can extract trace context from message headers and create a consumer span.

Logs in these jobs should correlate with the span representing the run or message processing. If a message has no valid context, logs without trace fields are reasonable; do not use a static Trace ID for every run.

## 8. Querying Logs and Opening Traces from the Backend

When logs are ingested with correlation fields, operations teams can:

1. Search by Trace ID to gather logs across the entire journey.
2. Filter by Span ID to view logs for a specific operation.
3. Inspect Trace Flags to understand the sampled state carried with the log.
4. Open the corresponding trace in the tracing backend.
5. Compare log timestamps with span events and durations.
6. Navigate from a slow or failed span to logs within the same span.

Field names can vary across systems. For example, a backend may normalize to `trace_id`, `span_id`, `trace_flags`, or store internal fields `TraceId`, `SpanId`, `TraceFlags`. Standardize mappings in ingest pipelines and dashboards.

If the backend has a “Logs in context” or “View trace” feature, configure it to use the right Trace ID and Span ID. Storing values only inside message text is usually insufficient for the backend to create automatic links.

## 9. Security and Quality of Correlation Data

Trace ID and Span ID are technical identifiers and should not be treated as containers for business data or secrets. Do not encode user IDs, emails, tokens, or personal data into these fields.

Principles to follow:

- Do not fabricate fake IDs when no valid span exists.
- Do not log access tokens, cookies, or authorization headers alongside log correlation.
- Do not put Trace ID/Span ID into metric attributes.
- Keep standard hexadecimal formatting; do not truncate IDs in fields used for linking.
- Do not modify trace flags when simply formatting logs.
- Restrict log access because logs may contain other sensitive information.
- Apply appropriate sampling and retention policies; the sampled flag is not a security policy.

Trace ID and Span ID can appear in logs across many services. Apply retention and access controls appropriate for system-wide log data.

## 10. Common Mistakes

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Log has no `trace_id` | No active span or MDC injection not working | Check `Span.current()` and logging instrumentation |
| Has `trace_id` but missing `span_id` | Log created outside span scope or parser dropped field | Check Context at log time and JSON mapping |
| Services log different Trace IDs | Propagation missing or overwritten | Check traceparent inject/extract |
| Log has Span ID not matching operation | Context not propagated across async or Scope leaked | Check executor and Scope closing |
| `trace_flags` is always `00` | Trace not sampled or field mapped wrong | Check sampler and traceparent flags |
| Trace flags is `01` but trace not found | Exporter, Collector, or backend failed to store trace | Check trace pipeline; sampled flag does not guarantee export |
| JSON log has fields inside `mdc` object | Encoder keeps MDC as nested object | Configure field mapping or corresponding parser |
| Backend does not create log-trace links | Fields not mapped to standard correlation fields | Check ingest schema and field names |
| Async log carries another task's Trace ID | Context/ThreadLocal misused or cleanup missing | Propagate Context properly and check thread reuse |
| Two identical log entries | Log sent via both stdout collector and OTel appender | Choose one ingest path or configure deduplication |

When troubleshooting, check in order: active span in the application, Context on the logging thread, MDC/LogRecord, JSON data after the encoder, Collector parsing, and finally backend mapping. This helps pinpoint the exact boundary where correlation was lost.

## 11. Log Correlation Implementation Checklist

- [ ] Identify the logging framework in use: Logback, Log4j2, or JUL.
- [ ] Enable and verify corresponding MDC instrumentation if using the Java agent.
- [ ] Logs contain a 32-character hexadecimal Trace ID when a valid span is present.
- [ ] Logs contain the 16-character hexadecimal Span ID of the current span.
- [ ] Trace Flags are preserved as a hexadecimal byte.
- [ ] LogRecords use standard TraceId, SpanId, and TraceFlags fields when exported via OTel Logs.
- [ ] Logback/Log4j2 pattern or JSON encoder outputs all three fields.
- [ ] Context is propagated across executors and asynchronous callbacks.
- [ ] Scheduled jobs or consumers have their own spans when correlation is needed.
- [ ] Logs outside a trace are not given fake IDs.
- [ ] Collector parser and backend mapping preserve correlation fields properly.
- [ ] Trace ID/Span ID are not placed into metric attributes.
- [ ] Logs are not sent redundantly across multiple pipelines unintentionally.
- [ ] Tested searching logs by Trace ID and opening the right trace/span in the backend.

## Conclusion

Trace ID links a log to the entire trace; Span ID identifies the specific operation emitting the log; Trace Flags carries control state such as the sampled bit. In Java/Spring Boot, logging integrations can read these values from the current Context and place them into LogRecord or Logback/Log4j2 MDC. For accurate correlation, preserve Context across async boundaries, propagate trace context between services, and map all three fields through the Collector to the backend. When no valid span exists, logs should reflect the absence of correlation rather than fabricating fake IDs.
