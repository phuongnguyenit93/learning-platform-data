# Correlating Log Records with an Active Span

## Learning Objectives

After this lesson, learners can:

- Explain how a LogRecord correlates with a trace and span via Trace ID, Span ID, and Trace Flags.
- Distinguish LogRecord context from MDC fields printed in plain-text or JSON logs.
- Identify the active span using OpenTelemetry Context and understand when a context is invalid.
- Configure the Java Agent or Spring Boot to populate trace context into Logback/Log4j logging events.
- Distinguish an MDC correlation appender from an appender that bridges log events to the OpenTelemetry Logs SDK.
- Preserve context across asynchronous execution, CompletableFuture, thread pools, and Reactor.
- Configure log patterns or JSON layouts to navigate from traces to logs and vice versa.
- Test log-span correlation across HTTP requests and the OTLP Logs pipeline while protecting sensitive data.

## Context

This lesson belongs to the **Signal Correlation** chapter in the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module teaches integrating OpenTelemetry into Java/Spring Boot to collect traces, metrics, and logs with unified context, designing spans, propagation, sampling, semantic conventions, and exporting telemetry through the Collector to diagnose request flows across services.

Traces show which steps a request passed through and how long each took. Logs record business details or errors at each step. When logs are correlated with an active span, operators can open a trace from an error log line, or filter logs by Trace ID when investigating a slow trace.

OpenTelemetry represents this relationship in a LogRecord using Trace ID, Span ID, and Trace Flags. In Java applications using SLF4J/Logback/Log4j, the corresponding fields can also be placed into the logging event's MDC for console or JSON output. The two mechanisms are related but not identical: seeing a Trace ID in log text does not prove the LogRecord carries trace context, and MDC correlation does not automatically export logs over OTLP.

## 1. How Does a LogRecord Correlate with a Span?

A LogRecord can carry:

- **Trace ID:** identifier of the trace containing the operation that emitted the log.
- **Span ID:** identifier of the active span at the moment the log was created.
- **Trace Flags:** flags of the trace context, including the sampled flag per W3C Trace Context.
- **Timestamp and Observed Timestamp:** when the event occurred and when the system observed the log.
- **Severity:** severity level.
- **Body:** log message content.
- **Attributes:** structured fields such as order ID, operation outcome, or error type.
- **Resource and Instrumentation Scope:** the service/process emitting the log and the component creating the record.

Example:

```text
Timestamp: 2026-12-05T09:30:15.125Z
SeverityText: ERROR
Body: Payment authorization failed
TraceId: 4bf92f3577b34da6a3ce929d0e0e4736
SpanId: 00f067aa0ba902b7
TraceFlags: 01
Attributes:
  app.payment.provider: acquirer-a
  app.payment.result: declined
```

Trace ID locates the entire trace; Span ID identifies the specific operation where the log was emitted. Trace Flags holds the flag state of the trace context; `01` indicates the sampled bit is set in this example.

### 1.1. Why Are Both Trace ID and Span ID Needed?

A single trace can contain multiple spans:

```mermaid
flowchart TD
    A[HTTP server span] --> B[Order service span]
    B --> C[Payment client span]
    C --> D[Payment service span]
    B --> E[Database client span]
```

Many logs may share the same Trace ID while belonging to different spans. Trace ID groups logs from the same request; Span ID pinpoints the exact operation that emitted the log.

### 1.2. LogRecord Context Differs from Regular Attributes

Trace ID and Span ID are dedicated fields in the OpenTelemetry LogRecord data model. If you only add an attribute named `trace_id` or concatenate the Trace ID into the Body, a backend may render that string as plain text without recognizing it as an official trace link.

When bridging a logging framework to OpenTelemetry, verify that the appender maps the active Context into LogRecord trace fields. When reading JSON/stdout in the Collector, parse and map log fields to Trace ID/Span ID using supported pipelines rather than leaving them as arbitrary attributes.

## 2. Active Span and OpenTelemetry Context

OpenTelemetry stores information about the current span in Context. When instrumentation activates a span, that span becomes current within the corresponding execution scope. Logging integrations can read the current Context when a log event is created.

In Java, you can inspect the active span:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

Span currentSpan = Span.current();
SpanContext spanContext = currentSpan.getSpanContext();

if (spanContext.isValid()) {
    String traceId = spanContext.getTraceId();
    String spanId = spanContext.getSpanId();
    String traceFlags = spanContext.getTraceFlags().asHex();
}
```

`Span.current()` returns the span bound to the current Context of the execution flow. If there is no valid span, there is no Trace ID/Span ID to link. Do not generate random Trace IDs inside logging code to fill empty fields; those identifiers do not exist in the trace backend.

### 2.1. Activating a Span with Scope

When creating a span manually, make it current within the appropriate scope and close the Scope with try-with-resources:

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();

try (Scope scope = span.makeCurrent()) {
    logger.info("Starting payment authorization");
    paymentClient.authorize();
    logger.info("Payment authorization completed");
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    logger.error("Payment authorization failed", exception);
    throw exception;
} finally {
    span.end();
}
```

Logs inside the Scope can correlate with the `payment.authorize` span if the logging integration reads OpenTelemetry Context. Logs emitted after the Scope closes will no longer have that current span. In applications already using the Java Agent or Spring Boot tracing auto-configuration, server/client instrumentation typically creates and activates spans automatically; only create manual spans at uninstrumented business boundaries.

### 2.2. A Valid Span Does Not Guarantee the Span Is Stored in the Backend

A valid SpanContext can have its sampled flag turned off. Logs may still carry the Trace ID/Span ID, while the corresponding trace may not be exported due to the sampling policy. Conversely, a log may carry a Trace ID, yet if the Logs exporter is not running, the log backend will not receive the record.

Distinguish between:

- **Valid SpanContext:** has trace/span identifiers.
- **Recording span:** the SDK is recording events/attributes according to the sampler and lifecycle.
- **Exported trace:** the trace passed sampling and the export pipeline.
- **Exported log:** the Logs SDK/appender and Logs pipeline operate independently.

## 3. Three Approaches to Correlating Logs with Spans

| Approach | Outcome | When to use |
|---|---|---|
| Java Agent MDC auto-instrumentation | Adds trace context to the logging event's MDC map for text/JSON output | The app already uses Logback/Log4j and needs correlation IDs in existing logs |
| Standalone MDC/context appender | Wraps a logging appender or injects context into events to add Trace ID/Span ID | Not using the Java Agent, but want file/console logs to include trace context |
| OpenTelemetry Logs appender/bridge | Converts logging events into LogRecords and sends them via the Logs SDK/exporter | Want logs exported via OTLP Logs with native TraceId/SpanId/TraceFlags fields |

MDC correlation and OTLP Logs export can be used simultaneously if each pipeline is configured properly. However, avoid configuring multiple appenders/agents that export the same log event and cause duplicates.

## 4. Java Agent Injecting Trace Context into MDC

The OpenTelemetry Java Agent supports logging instrumentation for certain versions of Logback and Log4j. When a valid span is active, the agent populates values from the current span into the logging event's MDC map:

| Default key | Value |
|---|---|
| `trace_id` | Current Trace ID |
| `span_id` | Current Span ID |
| `trace_flags` | Trace flags in hexadecimal |

These keys can be included in patterns or JSON encoders. If the current span is invalid, the agent does not inject trace context. Supported frameworks/versions depend on the Java Agent release; check the supported libraries list for your exact release before enabling in production.

### 4.1. Configuring Spring Boot with Logback

In Spring Boot with Logback, correlation fields can be added via `logging.pattern.level`:

```properties
logging.pattern.level=trace_id=%mdc{trace_id} span_id=%mdc{span_id} trace_flags=%mdc{trace_flags} %5p
```

Or in `logback-spring.xml`:

```xml
<configuration>
  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSS} %-5level %logger{36} - trace_id=%X{trace_id:-} span_id=%X{span_id:-} trace_flags=%X{trace_flags:-} %msg%n</pattern>
    </encoder>
  </appender>

  <root level="INFO">
    <appender-ref ref="CONSOLE"/>
  </root>
</configuration>
```

`%X{key:-}` is Logback syntax to read MDC and fall back to an empty/default value when the key is absent. The pattern only formats values supplied to the logging event; it does not create spans, inject context into requests, or export OTLP Logs.

### 4.2. MDC Event Map and SLF4J ThreadLocal Are Not the Same

An important detail of Java Agent Logback MDC instrumentation: the agent adds trace fields to the MDC property map copy that Logback passes to appenders/encoders. These values are not necessarily written into the SLF4J MDC `ThreadLocal`.

Therefore:

- `%X{trace_id}` or `%mdc{trace_id}` can print the correct Trace ID.
- `MDC.get("trace_id")` called from application code may still return `null`.
- Do not rely on `MDC.get()` to drive business logic or authorization.
- Inspect the output of the logging event/encoder when verifying agent instrumentation.

This is why "values added to the log event" must be distinguished from "values in the application's ThreadLocal".

### 4.3. Customizing Key Names

The Java Agent allows customizing MDC key names using these properties:

```text
otel.instrumentation.common.logging.trace-id-key
otel.instrumentation.common.logging.span-id-key
otel.instrumentation.common.logging.trace-flags-key
```

Older property names without the `-key` suffix are deprecated in newer releases. Check the configuration reference for your exact Java Agent release; do not copy properties from old examples without verifying them.

## 5. Spring Boot Micrometer Tracing and MDC Key Names

When Spring Boot uses Micrometer Tracing, it often automatically adds correlation IDs to logs. By default, MDC keys are `traceId` and `spanId` in camelCase, whereas Java Agent MDC instrumentation uses `trace_id`, `span_id`, and `trace_flags` in snake_case.

Example Spring Boot correlation pattern:

```properties
logging.pattern.correlation=[%X{traceId:-},%X{spanId:-}]
```

Key names can be customized via:

```properties
management.tracing.mdc.trace-id-key=traceId
management.tracing.mdc.span-id-key=spanId
```

Do not mix up the two key naming systems. If the pattern expects `trace_id` while Spring Boot/Micrometer only writes `traceId`, the field will be empty. If the pattern uses `traceId` while the Java Agent only injects `trace_id`, the result is the same.

If using the Spring Boot OpenTelemetry starter alongside the Java Agent, clearly define the tracer/instrumentation owner. Do not let two mechanisms create duplicate spans or correlation fields without a tested integration design. Choose a single consistent key naming convention for the log pipeline.

## 6. Do Not Use MDC to Propagate Traces Across Services

MDC serves logging event context within a process. Trace propagation across HTTP/RPC/message brokers uses OpenTelemetry Context propagators, typically W3C Trace Context with `traceparent` and `tracestate`.

Typical flow:

1. Server instrumentation receives `traceparent` from the request.
2. The extractor restores the Trace ID and parent context.
3. A server span is created and activated as current.
4. The logging integration reads the current span to attach Trace ID/Span ID to logs.
5. HTTP client instrumentation injects context into the downstream request.
6. The downstream service continues the trace and logs with the same Trace ID.

MDC does not replace extract/inject. Adding a `trace_id` string to logs or custom request headers does not automatically create parent-child relationships between spans.

### 6.1. Verifying HTTP Propagation

Send a request with a W3C header in a test environment:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

If ingress trusts remote context according to policy, the server span and logs inside the request should carry the Trace ID:

```text
4bf92f3577b34da6a3ce929d0e0e4736
```

When the service calls downstream, the client span and next server span preserve the Trace ID while each span gets its own Span ID. If the trust policy starts a new trace at ingress, the expected outcome differs; tests must reflect that policy.

## 7. Preserving Context Across Asynchronous Execution

ThreadLocal MDC and current Context are typically bound to the execution thread. When work moves to a thread pool, context can be lost unless captured and restored. Logs on worker threads will then lack a Trace ID or carry another request's context if cleanup is wrong.

### 7.1. Using Context.wrap for Runnable

```java
Context parentContext = Context.current();

executor.execute(parentContext.wrap(() -> {
    logger.info("Processing asynchronous payment task");
    paymentProcessor.process();
}));
```

`Context.wrap` creates a callback that activates the captured Context during execution and restores the previous Context once the callback finishes. This is an explicit approach for application-managed executors when instrumentation does not propagate automatically.

### 7.2. Using CompletableFuture

```java
Context parentContext = Context.current();

CompletableFuture.supplyAsync(
    parentContext.wrapSupplier(() -> {
        logger.info("Loading payment details asynchronously");
        return paymentRepository.load();
    }),
    executor
).thenAccept(parentContext.wrapConsumer(payment -> {
    logger.info("Payment details loaded");
    paymentProcessor.process(payment);
}));
```

Every callback running on a different executor must be verified for context propagation. Do not assume subsequent callbacks always run on the same thread or automatically retain MDC. If using Java Agent instrumentation for `CompletableFuture`/executors, avoid wrapping multiple times without understanding how the integration behaves.

### 7.3. Manual MDC Cleanup

If application code populates MDC manually, it must save the previous state and restore it in a `finally` block:

```java
Map<String, String> previous = MDC.getCopyOfContextMap();
try {
    MDC.put("trace_id", traceId);
    MDC.put("span_id", spanId);
    logger.info("Processing request");
} finally {
    if (previous == null) {
        MDC.clear();
    } else {
        MDC.setContextMap(previous);
    }
}
```

This snippet only illustrates managing `ThreadLocal` MDC. In OpenTelemetry applications, prefer built-in Context propagation over manually reading trace IDs and writing MDC in every method. Cleanup is mandatory if manipulating `ThreadLocal` directly to prevent subsequent requests from receiving stale values.

## 8. Context Propagation in Reactor/WebFlux

Reactor can switch execution across schedulers. `ThreadLocal` is not a reliable context source across an entire reactive chain. When using Spring WebFlux, compatible instrumentation is required to bridge Reactor Context with OpenTelemetry Context.

With the Java Agent, verify that Reactor instrumentation is enabled and that the Reactor/Spring versions are compatible. With Spring Boot/Micrometer, verify the context-propagation integration and proper configuration for the running version.

A test should:

1. Create a span for the HTTP request.
2. Execute a reactive chain with `publishOn` or `subscribeOn`.
3. Log before and after the scheduler switch.
4. Verify LogRecord/MDC on logs belong to the same trace.
5. Verify Span ID updates properly when entering a child span.
6. Run two concurrent subscriptions and verify contexts do not mix.

Do not call `MDC.put` once at the start of a controller and expect MDC to flow through every operator. If log correlation is lost after a scheduler switch, investigate the Reactor Context bridge before adding manual `ThreadLocal` handling.

## 9. Standalone Logback MDC Appender

If not running the Java Agent, the `opentelemetry-logback-mdc-1.0` library can wrap an existing appender to add Trace ID, Span ID, and Trace Flags to logging events.

Illustrative Maven dependency:

```xml
<dependency>
  <groupId>io.opentelemetry.instrumentation</groupId>
  <artifactId>opentelemetry-logback-mdc-1.0</artifactId>
  <version>OPENTELEMETRY_INSTRUMENTATION_VERSION</version>
</dependency>
```

Replace the placeholder with a verified version compatible with your project's Logback/OpenTelemetry API versions.

Example `logback-spring.xml`:

```xml
<configuration>
  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>%d{HH:mm:ss.SSS} trace_id=%X{trace_id:-} span_id=%X{span_id:-} trace_flags=%X{trace_flags:-} %msg%n</pattern>
    </encoder>
  </appender>

  <appender name="WITH_TRACE"
            class="io.opentelemetry.instrumentation.logback.mdc.v1_0.OpenTelemetryAppender">
    <appender-ref ref="CONSOLE"/>
  </appender>

  <root level="INFO">
    <appender-ref ref="WITH_TRACE"/>
  </root>
</configuration>
```

The appender wraps `ConsoleAppender` to inject context into logging events; logs are still written to the console. This is an MDC correlation integration, not an OTLP Logs export appender. If using a JSON encoder, configure the encoder to write MDC keys as structured JSON fields.

## 10. Exporting Log Events as OpenTelemetry LogRecords

To export logs via OTLP Logs, a logging appender/bridge must forward events from Logback/Log4j into the OpenTelemetry Logs SDK. MDC correlation and OTLP export are two separate concerns.

### 10.1. Logback OTLP/OpenTelemetry Appender

The `opentelemetry-logback-appender-1.0` library converts Logback events into the OpenTelemetry Log SDK. Maven dependency:

```xml
<dependency>
  <groupId>io.opentelemetry.instrumentation</groupId>
  <artifactId>opentelemetry-logback-appender-1.0</artifactId>
  <version>OPENTELEMETRY_INSTRUMENTATION_VERSION</version>
</dependency>
```

Example configuration:

```xml
<configuration>
  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>%d %-5level %logger - %msg%n</pattern>
    </encoder>
  </appender>

  <appender name="OpenTelemetry"
            class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender"/>

  <root level="INFO">
    <appender-ref ref="CONSOLE"/>
    <appender-ref ref="OpenTelemetry"/>
  </root>
</configuration>
```

The appender must be installed with an OpenTelemetry instance configured with the Logs SDK and processor/exporter during startup:

```java
OpenTelemetryAppender.install(openTelemetrySdk);
```

In Spring Boot with the OpenTelemetry starter, follow the starter's integration guide and place configuration in `logback-spring.xml` if access to Spring configuration is needed. Do not construct an independent second SDK if the starter/agent already owns the SDK; use the managed instance to avoid duplicate providers/exporters.

### 10.2. AsyncAppender and Context Correlation

With the standalone Logback OTLP appender, attach the OpenTelemetry appender directly under the logger/root. If placed behind a Logback `AsyncAppender`, the worker thread may no longer have the logging thread's OpenTelemetry Context and trace correlation is lost.

For asynchronous export, use the Logs SDK's `BatchLogRecordProcessor`. The appender can run on the logging thread to build the LogRecord, while the batch processor handles export asynchronously. Console/file appenders can still use async according to their own configuration.

Java Agent log capture has its own integration mechanism; do not generalize standalone appender limitations to every agent mode. Check the documentation for the specific instrumentation path in use.

### 10.3. Logs API as a Log Bridge API

In Java, `LoggerProvider`/`Logger` in the OpenTelemetry Logs API is intended as a Log Bridge API for logging appender authors. Business applications should continue using SLF4J/Logback/Log4j; the appender calls the Logs API to convert events into LogRecords. Do not replace every `logger.info` in business code with the Logs API just to obtain trace correlation.

## 11. Creating a LogRecord Directly with Context

An instrumentation library or logging bridge can build a LogRecord directly and attach the current Context:

```java
Logger otelLogger = openTelemetry.getLogsBridge()
    .get("com.example.orders");

otelLogger.logRecordBuilder()
    .setSeverity(Severity.INFO)
    .setSeverityText("INFO")
    .setBody("Order accepted")
    .setAttribute(
        AttributeKey.stringKey("app.order.outcome"),
        "accepted")
    .setContext(Context.current())
    .emit();
```

`setContext(Context.current())` attaches the context containing the active span to the record. When the context holds a valid `SpanContext`, the Logs SDK can populate `TraceId`, `SpanId`, and `TraceFlags` in the corresponding LogRecord fields. This example assumes `openTelemetry` is configured with a `LoggerProvider` and Logs pipeline.

This example is intended for instrumentations/bridges that require direct control over LogRecords. For typical Spring Boot applications, continuing to use the logging framework with an appropriate appender integrates more cleanly with existing logging configurations.

## 12. Correlating Stdout/File Logs with the Collector

Another architecture is having the application write JSON logs to stdout or a file, which an agent/Collector then reads, parses, and exports. In this case:

1. The logging framework must write Trace ID/Span ID into JSON fields.
2. The receiver/parser must recognize the field names and data types correctly.
3. The pipeline must map trace context into LogRecord fields according to receiver/processor capabilities.
4. The OTLP Logs exporter must preserve trace context fields to the backend.

Example JSON:

```json
{
  "timestamp": "2026-12-05T09:30:15.125Z",
  "level": "ERROR",
  "message": "Payment authorization failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01",
  "service.name": "orders-api"
}
```

Having these fields in JSON is only the first step. If the receiver parses the entire JSON into attributes without mapping `trace_id`/`span_id` into LogRecord trace context, the backend may not display formal trace links. Inspect the data model after the Collector using a debug/test exporter or backend query.

## 13. Collector Logs Pipeline

When an appender sends LogRecords over OTLP, the Collector receives them through the OTLP receiver and forwards them along the Logs pipeline:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 400
  batch:

exporters:
  otlp/backend:
    endpoint: telemetry-backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

The configuration above illustrates a Logs pipeline. The application must actually export Logs via an appender/bridge and the Logs SDK. Enabling only the traces exporter or adding Trace ID to MDC does not automatically send logs into the Logs pipeline. If using the stdout/file route, a separate `filelog` receiver/parser and trace context mapping are required.

## 14. Log Correlation in JSON and the Backend

In production environments, structured JSON is typically easier to query than plain-text logs. Recommended fields when correlation is enabled:

| Field | Meaning | Notes |
|---|---|---|
| `trace_id` | Trace ID | 32 hex characters per W3C format |
| `span_id` | Span ID | 16 hex characters |
| `trace_flags` | Trace flags | Typically 2 hex characters |
| `service.name` | Service emitting the log | Should align with trace Resource |
| `severity` | Log severity level | Use consistent enum/level |
| `timestamp` | Event time | Standardize timezone/format |
| `message` or `body` | Log content | Do not embed secrets or sensitive payloads |

In the backend, Trace ID is an appropriate field for looking up logs by trace. Avoid using Trace ID as a high-cardinality label in metric systems or expensive log indexes. Use searchable/filterable fields, while label dimensions should have bounded value sets like service, environment, and severity.

If the backend supports trace-to-logs integration, configure the datasource and field mapping to match the log field names. Whether the UI provides a "Logs for this trace" button depends on the backend and datasource; OpenTelemetry provides context fields but does not configure every product's UI automatically.

## 15. Baggage and Business Data in Logs

OpenTelemetry Baggage can be propagated across services according to the configured propagator. Some logging integrations offer an option to copy baggage into MDC with a prefix, e.g., `baggage`. This choice requires careful control:

- Only propagate keys that are valuable for diagnostics.
- Do not put tokens, passwords, session secrets, emails, or PII into baggage without clear justification and policy.
- Limit the size and number of baggage entries.
- Do not treat baggage as storage for authentication or authorization data.
- Verify that log encoders/appenders do not inadvertently print all baggage.

Trace ID/Span ID are also not credentials. Never use them to grant access to resources.

## 16. Sampling and Log Correlation

Trace sampling and log export are two pipelines that can behave differently:

- A trace dropped by a sampler may be absent in the backend even though logs still carry its Trace ID.
- Logs may be exported in full while traces are only sampled at a percentage.
- A LogRecord having `TraceId`/`SpanId` does not guarantee the trace backend holds the corresponding span.
- A kept trace does not guarantee the log exporter delivered the record.

When designing incident investigation workflows, decide log retention and trace sampling together. If logs must remain searchable even when traces are sampled out, keep Trace ID in log fields and accept that querying the trace may yield no results. Do not raise trace sampling to 100% merely to work around an MDC issue.

## 17. Testing LogRecord Correlation with an Active Span

### 17.1. Testing Logs Inside an Active Span

Create a test span, activate the Scope, emit a log, and verify:

- The log's Trace ID equals the span's Trace ID.
- The log's Span ID equals the active span's Span ID.
- Trace Flags match the `SpanContext`.
- Logs emitted outside the Scope do not retain the old Span ID.

### 17.2. Testing MDC Patterns

With Java Agent/Logback, send a real HTTP request through an instrumented server and verify the output contains:

```text
trace_id=<32-hex-character-id> span_id=<16-hex-character-id> trace_flags=<2-hex-character-flags>
```

Check logs both before and after a downstream call to confirm child spans change the Span ID while preserving the Trace ID. Do not assert only `MDC.get`, as the Java Agent may populate values on the logging event's MDC copy.

### 17.3. Testing OTLP Logs

Use a test receiver or test backend to confirm:

- LogRecords are received.
- `TraceId`, `SpanId`, and `TraceFlags` are dedicated context fields.
- Body, severity, Resource, and attributes are mapped accurately.
- No duplicates occur from running both agent log capture and a standalone appender export.
- Log events created outside an active span are not assigned stale context.

### 17.4. Testing Async and Reactive Flows

Run tests across executors, `CompletableFuture`, and Reactor scheduler switches. Emit logs at each boundary and verify context is preserved accurately without leaking into the next task/subscription. Add negative tests where tasks run without a parent Context.

### 17.5. Testing Errors and Cancellation

Trigger exceptions, timeouts, retries, and cancellations. Error logs should sit inside the appropriate span; if a retry creates a new child span, logs for each attempt should carry its corresponding Span ID. Do not leave an ended Span as current in callbacks executing afterward.

## 18. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Empty `trace_id` in logs | No active span, agent MDC instrumentation disabled/unsupported for framework, or wrong pattern key | Check `Span.current()`, agent startup logs, framework/version, and key names |
| Log has `trace_id` but backend cannot find trace | Trace was head/tail sampled out or trace export failed | Check sampler and trace pipeline |
| Backend has trace but logs are missing | Only MDC was configured, Logs appender/exporter not configured | Check Logs SDK, appender, and Collector Logs pipeline |
| `MDC.get("trace_id")` returns null but log pattern prints value | Agent injects into the event's MDC map, not ThreadLocal | Check event/encoder; do not use `MDC.get` in business logic |
| Log has Trace ID but wrong Span ID | Context was lost or a different span was current when the event was created | Check Scope lifecycle and async propagation |
| Logback appender exports without trace context when async | OTLP appender placed behind `AsyncAppender` and worker lacks Context | Place OTel appender directly under logger/root; use `BatchLogRecordProcessor` |
| Log has `traceId` while pattern uses `trace_id` | Spring Boot/Micrometer and Java Agent use different key conventions | Align MDC keys and log pattern |
| Logs exported twice | Both agent and standalone OTLP appender capture logs | Choose one primary export path |
| Logs from Reactor lack context | Reactor Context is not bridged to OTel Context | Check Reactor instrumentation/context propagation |
| Subsequent request receives old Trace ID | MDC ThreadLocal not restored in custom code | Use Context propagation and cleanup in `finally` |
| JSON has fields but UI does not link trace | Parser mapped them as attributes instead of populating LogRecord trace fields, or datasource mapping is wrong | Inspect LogRecord after Collector and check backend configuration |
| Trace ID is corrupted | Encoder altered casing, truncated string, or parsed wrong type | Preserve exact 32/16 hex characters and check JSON schema |

## 19. Adoption Workflow in Spring Boot

1. **Choose the tracer owner.** Java Agent or Spring Boot/Micrometer/OpenTelemetry starter based on architecture.
2. **Confirm the logging framework.** Logback, Log4j 2, or another framework and supported version.
3. **Choose the correlation mechanism.** Agent MDC, standalone MDC appender, or compatible bridge.
4. **Standardize key names.** Distinguish `trace_id`/`span_id` from `traceId`/`spanId`.
5. **Configure patterns/JSON.** Include trace fields in structured log output.
6. **If OTLP Logs are needed, install the logging appender.** Configure the correct OpenTelemetry SDK instance and Logs processor/exporter.
7. **Preserve Context across async/reactive boundaries.** Test executors, `CompletableFuture`, and Reactor.
8. **Configure the Collector Logs pipeline.** Verify `TraceId`/`SpanId`/`TraceFlags` remain dedicated context fields.
9. **Test cross-service requests.** Compare Trace ID, Span ID, log fields, and the trace backend.
10. **Protect data.** Filter baggage/MDC fields and avoid PII and secrets.
11. **Monitor duplicates and sampling.** Distinguish log export from trace export.

## 20. Common Misconceptions

- **Trace ID in log text means LogRecord has TraceId.** It might only be a string in Body or an attribute.
- **MDC correlation automatically exports OTLP Logs.** MDC only enriches logging events with context; an appender/bridge and Logs SDK are needed for export.
- **OTLP Logs appender automatically adds MDC to all loggers.** Export appenders and MDC context appenders serve different purposes.
- **`Span.current()` always holds a valid span.** Outside instrumented requests/operations, the current span may be invalid.
- **Trace ID and Span ID are the same.** Trace ID is shared across the trace; Span ID is specific to each operation.
- **Sampled flag off means Trace ID is invalid.** The context can be valid even when the trace is not exported.
- **MDC ThreadLocal crosses every thread automatically.** Async executors and Reactor schedulers require context propagation.
- **Java Agent and Spring Boot use the same MDC key names.** The agent defaults to snake_case; Spring Boot/Micrometer often uses camelCase.
- **`AsyncAppender` is safe for correlation everywhere.** The standalone OTel Logback appender has limitations when placed behind `AsyncAppender`.
- **Baggage is a safe place to store user data.** Baggage is propagated and may appear in logs; it must be bounded and filtered.

## 21. Self-Assessment Checklist

- [ ] I can explain `TraceId`, `SpanId`, and `TraceFlags` in a LogRecord.
- [ ] I distinguish LogRecord context from MDC text/JSON fields.
- [ ] I can identify the active span and know when `SpanContext` is invalid.
- [ ] I configure Java Agent MDC or a standalone MDC appender for the logging framework in use.
- [ ] I distinguish `trace_id`/`span_id` keys from `traceId`/`spanId`.
- [ ] I preserve Context across executors, `CompletableFuture`, and Reactor.
- [ ] I do not use MDC as a substitute for W3C trace propagation.
- [ ] I configure an OTLP Logs appender separately when log events need to be exported.
- [ ] I verify that the appender does not lose context under async execution.
- [ ] I confirm `TraceId`/`SpanId` remain dedicated fields after Collector parsing/export.
- [ ] I test trace sampling and log export independently.
- [ ] I filter PII, secrets, and baggage before logging/exporting.

## Conclusion

Correlating a LogRecord with an active span relies on the OpenTelemetry Context at the time the log is created. Trace ID identifies the trace, Span ID identifies the operation, and Trace Flags carries the context's flag state. In Java/Spring Boot, the Java Agent or an MDC appender can populate these values into logging events for easy console/JSON lookup; a separate logging appender converts events into LogRecords for export over OTLP Logs. Preserve Context across thread pools and Reactor, align key names between the agent and Spring Boot, and verify that trace fields actually populate LogRecords after passing through the Collector. MDC correlation, trace propagation, and OTLP Logs export work together, yet each must be configured and tested independently.

## References

- [OpenTelemetry Logs API](https://opentelemetry.io/docs/specs/otel/logs/api/)
- [OpenTelemetry Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)
- [OpenTelemetry Java — Logger MDC auto-instrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/docs/logger-mdc-instrumentation.md)
- [OpenTelemetry Java — Logback MDC appender](https://github.com/open-telemetry/opentelemetry-java-instrumentation/tree/main/instrumentation/logback/logback-mdc-1.0/library)
- [OpenTelemetry Java — Logback OTLP appender](https://github.com/open-telemetry/opentelemetry-java-instrumentation/tree/main/instrumentation/logback/logback-appender-1.0/library)
- [Spring Boot — Tracing and logging correlation IDs](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [OpenTelemetry Java instrumentation ecosystem](https://opentelemetry.io/docs/languages/java/instrumentation/)