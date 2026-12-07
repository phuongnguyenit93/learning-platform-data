# Logs Missing Trace IDs or Collected Multiple Times

Logs help explain specific events, while traces describe a request's path and timing. When a log is emitted while a span is active, OpenTelemetry can attach the Trace ID and Span ID to the log record so operators can jump straight to the corresponding trace or span. When logs lack these fields, investigation falls back to timestamps, service names, and message text, which is harder and prone to mixing up requests. Conversely, when the same log is sent through multiple collection paths, the backend may show duplicate records, skewing event counts, raising costs, and creating noisy alerts.

These two symptoms must be diagnosed separately. Logs missing Trace IDs can stem from no active span, Context failing to cross async boundaries, logging integration not injecting Context into log records, or Collector/backend failing to map fields properly. Logs collected multiple times commonly result from an application both exporting via OTLP and writing to `stdout` picked up by Filelog, an appender attached multiple times, multiple pipelines exporting the same source, or retries/replays. Trace individual records from origin to backend to pinpoint where correlation disappears or duplicates arise.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Monitoring and Diagnostics chapter. It covers inspecting Trace ID/Span ID in OpenTelemetry Logs, configuring Java/Spring Boot logging correlation, handling Context in async execution, distinguishing propagation bugs from log mapping bugs, identifying duplicate collection paths, and verifying with a canary.

## 1. How Are Logs and Traces Linked?

An OpenTelemetry `LogRecord` has dedicated correlation fields:
- **Trace ID:** distributed trace identifier.
- **Span ID:** identifier of the span associated with the log event.
- **Trace flags:** flags associated with the trace context.

These are top-level metadata fields in the OpenTelemetry log data model, not just arbitrary strings inside the message. When a log is emitted within a Context carrying a valid span, logging integrations can populate Trace ID and Span ID on the record.

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Active server span"]
    B --> C["Java logger"]
    C --> D["LogRecord"]
    B --> D
    D --> E["Trace ID + Span ID"]
    E --> F["OTLP Logs"]
    F --> G["Collector"]
    G --> H["Log backend"]
    H --> I["Open trace / span"]
~~~

A log with a Trace ID but no Span ID can still link to the overall trace, though it is harder to identify the exact operation that emitted it. When both fields are present, backends can jump directly to the specific span if supported.

### 1.1 Not Every Log Must Have a Trace ID

Logs emitted outside a request context are legitimately without a Trace ID:
- Startup/shutdown logs.
- Scheduled jobs that have not started a span.
- Independent system health events.
- Background tasks not linked to an originating trace.
- Library logs running outside request Context.

The goal is that logs belonging to traced operations retain that correlation. Do not fabricate dummy spans for every log just to keep Trace ID populated. Decide which operations warrant tracing and which logs are standalone events.

### 1.2 Distinguishing Correlation Fields from Attributes

In OTLP Logs, Trace ID and Span ID are top-level `LogRecord` fields. A JSON log may include `trace_id` and `span_id` keys inside its body or attributes, yet that does not automatically mean the backend receives top-level trace context.

When using `stdout`/Filelog:
1. The application writes JSON with trace/span fields.
2. The Filelog receiver parses the JSON.
3. Keys may remain as attributes or body fields.
4. If the backend expects OTLP trace correlation, those keys must be mapped to the `LogRecord`'s Trace ID/Span ID fields.
5. Inspect post-Collector output to confirm mapping succeeded.

Field names and backend rendering vary. Inspect actual OTLP data rather than only inspecting raw JSON before sending.

## 2. Check Whether the Log Is Emitted Inside an Active Span

The first step is verifying that a Context containing a valid span exists when the logger is invoked.

Java/Spring Boot example:

~~~java
Span span = tracer.spanBuilder("orders.submit").startSpan();

try (Scope scope = span.makeCurrent()) {
    logger.info("Order accepted");
    orderService.submit(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

In this example, the span is made current inside try-with-resources. Logs emitted within this block can receive Trace ID/Span ID via configured logging integration. The Scope closes when exiting the block, and then the span ends.

Checking Context at the log site:

~~~java
SpanContext spanContext = Span.current().getSpanContext();

if (spanContext.isValid()) {
    logger.debug(
        "Active span exists; traceId={}, spanId={}",
        spanContext.getTraceId(),
        spanContext.getSpanId()
    );
} else {
    logger.debug("No active span at this log point");
}
~~~

This check is strictly for diagnostics in test environments or controlled technical logs. You do not need to manually interpolate Trace ID into every log message if an appender/bridge populates `LogRecord` context. Avoid duplicating the same values across body and attributes.

### 2.1 Check Lifecycle Order

Common mistakes:
- Logging before the span is started.
- Failing to call `makeCurrent` on the span.
- Closing the Scope before calling the logger.
- Ending the span before a background callback logs.
- Invoking the logger on a thread lacking the request's Context.

Place test logs at three points:
1. Immediately after the server span starts.
2. Inside the business operation.
3. Inside the callback/async task.

If the first two have IDs while the third lacks them, suspect Context propagation across the async boundary.

## 3. Configuring Java/Spring Boot to Add Trace Context to Logs

Two common approaches:

- Use the OpenTelemetry Logs API/SDK to create `LogRecord`s with Context.
- Use a logging framework such as SLF4J + Logback or Log4j with a correlation-supporting integration/appender.

With the Java agent, auto-instrumentation may populate trace context into MDC or logging integrations depending on framework, agent version, and logging backend. Verify supported versions and inspect actual keys in log output.

### 3.1 Logback Pattern and MDC

If an integration places trace/span IDs into MDC, a Logback pattern can print those keys. Illustrative example:

~~~xml
<configuration>
  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>
        %d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX}
        %-5level
        [%thread]
        trace_id=%X{trace_id}
        span_id=%X{span_id}
        %logger{36} - %msg%n
      </pattern>
    </encoder>
  </appender>

  <root level="INFO">
    <appender-ref ref="CONSOLE"/>
  </root>
</configuration>
~~~

MDC keys in this example are `trace_id` and `span_id`; other integrations may use different key names or populate OTLP `LogRecord`s directly without MDC. Check docs for your deployed Java agent/appender and inspect a real log line. A pattern only prints what is already in MDC; it does not create or propagate Context.

### 3.2 Structured JSON Logs

With JSON encoders, correlation fields should be emitted as dedicated fields rather than concatenated into the message:

~~~json
{
  "timestamp": "2026-12-05T10:30:00Z",
  "severity": "INFO",
  "message": "Order accepted",
  "service.name": "orders-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "app.log_event_id": "evt-test-001"
}
~~~

This is an illustrative payload. Exact field names and how encoders read MDC depend on the library. When Collector Filelog parses JSON, verify whether trace/span keys land in attributes or body. For backend correlation to work, map them into `LogRecord` Trace ID/Span ID rather than keeping them merely as text.

### 3.3 OpenTelemetry Logs API

When using the Logs API, you can attach the current Context directly to a `LogRecord`:

~~~java
Logger otelLogger = openTelemetry.getLogsBridge()
    .get("com.example.orders", "2.3.0");

otelLogger.logRecordBuilder()
    .setSeverity(Severity.INFO)
    .setBody("Order accepted")
    .setContext(Context.current())
    .setAttribute(
        AttributeKey.stringKey("app.operation"),
        "orders.submit"
    )
    .emit();
~~~

`setContext(Context.current())` lets the Logs SDK extract the active `SpanContext` if present. API/package names and `LoggerProvider` configuration must match your OpenTelemetry Java version. If the app already uses an SLF4J/Logback appender, you do not need to rewrite every log to the Logs API; pick one clear emission path and avoid emitting the same event through both unintentionally.

## 4. Checking the Java Agent and Logging Integration

When using the Java agent, verify:
- The right agent JAR version is attached to the JVM.
- The logging framework/version is supported by the agent.
- Logging instrumentation is not disabled.
- The appender/bridge is actually active.
- MDC keys are populated during requests with an active span.
- Pattern/JSON encoders actually output the keys.
- Agent and SDK do not accidentally configure two simultaneous log export paths.

Do not conclude the agent added correlation just because startup logs say instrumentation is enabled. Send a test request and inspect actual log output.

### 4.1 Separating Three Steps: Context, MDC, and Export

| Step | Question | Evidence |
|---|---|---|
| Context | Is there an active span when the log runs? | `Span.current().getSpanContext().isValid()` |
| MDC/LogRecord | Are Trace ID/Span ID attached to the record? | MDC dump in tests or OTLP `LogRecord` |
| Export | Does the record reach Collector/backend with those fields? | Collector output and backend query |

If Context is valid yet MDC is empty, check logging instrumentation/appender. If MDC has values yet the backend fails to correlate, check JSON parsers, OTLP mapping, and backend field mapping.

## 5. Context Lost in Async Execution

In Spring Boot applications, Context may not automatically cross every boundary:
- `@Async` and custom thread pools.
- `CompletableFuture` running on another executor.
- Library callbacks.
- Scheduled tasks.
- Reactive pipelines lacking supporting integration.
- Message consumers running on framework-managed threads.

A request thread's thread-local Context does not automatically become the Context of other threads. If logs are emitted on worker threads without propagated Context, Trace ID/Span ID can be empty.

### 5.1 Wrapping Tasks with the Current Context

With self-managed executors, capture Context before submitting the task and wrap the `Runnable`:

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    logger.info("Background task started");
    backgroundService.process();
}));
~~~

This carries the Context at submission time into the task. Verify API and behavior for your OpenTelemetry Context version. If the Java agent or framework already instruments the executor, avoid wrapping propagation multiple times unnecessarily.

### 5.2 Do Not Store Trace IDs in Global Variables

Never store Trace IDs in static fields or singletons and read them in other requests. Concurrent requests will overwrite one another and attach logs to the wrong trace.

Never set MDC manually and forget to clear it after the request. Thread pools reuse threads; stale MDC values can leak into the next request. Prefer supported Context propagation and verify cleanup when tasks finish.

### 5.3 Reactive and Coroutine Boundaries

In Reactor/WebFlux, execution can hop threads across operators. Context propagation requires compatible integration between OpenTelemetry and Reactor. For coroutines or other async frameworks, verify the matching bridge. Relying solely on `ThreadLocal` can cause downstream operator logs to lose or use the wrong trace context.

Test a single request across:
- Controller.
- Service method.
- `publishOn`/`subscribeOn` or async boundaries.
- Completion callbacks.
- Error handlers.

Every log belonging to the same operation needs a consistent Trace ID; Span ID may differ if logged inside different child spans.

## 6. Trace ID Not Propagated Across Services

A downstream log can lack the expected Trace ID because the downstream service started a new trace instead of continuing the caller's trace. Verify distributed propagation:

1. Does the inbound request carry a valid `traceparent` header?
2. Does HTTP server instrumentation extract Context?
3. Does the outbound HTTP client inject Context?
4. Do gateways/proxies strip or rewrite headers?
5. Do messaging producers/consumers propagate trace context in metadata?
6. Is Baggage being confused with Trace Context?

W3C Trace Context uses `traceparent` and optionally `tracestate`. Baggage is a separate mechanism and does not replace Trace ID/Span ID. Never invent custom trace ID headers if your system uses W3C propagation.

### 6.1 Testing Across Two Services

Use a test request with a known Trace ID. Verify:
- Service A's server span has Trace ID `T`.
- Service A's client span has Trace ID `T`.
- Service B's server span has Trace ID `T`.
- Logs in service B carry Trace ID `T` and the active span's Span ID.
- Service B's Parent Span ID points to service A's corresponding client span.

If service B has a different Trace ID, check extraction/propagation. If trace spans share the Trace ID yet logs lack IDs, the bug is in logging Context or mapping rather than HTTP propagation.

## 7. Filelog Preserves JSON Fields Yet Backend Lacks Correlation

A common scenario: the app writes JSON to `stdout` containing `trace_id` and `span_id`, Collector Filelog reads the log line, yet the backend shows no trace link.

Causes:
- The JSON parser stores keys as log attributes.
- Top-level `LogRecord` Trace ID/Span ID are never assigned.
- The transform processor is missing mapping or maps wrong types/hex formats.
- The backend reads correlation only from OTLP fields rather than parsing attributes.
- JSON key names do not match keys expected by transform rules.

Verification steps:
1. Read a raw JSON line from `stdout` in a test environment.
2. Verify the Filelog receiver parsed the JSON properly.
3. Inspect the `LogRecord` right after the receiver.
4. Check whether trace/span sit in attributes or top-level fields.
5. If needed, use a supporting transform processor to map the exact fields.
6. Inspect output after the processor and before the exporter.
7. Confirm the backend opens the trace from the log.

Do not merely rename an attribute to `trace_id` and assume correlation works. Inspect the data model after transformation.

## 8. Distinguishing Logs Missing Trace IDs from Missing Traces

Four cases exist:

| Observation | Likelihood | Investigation Direction |
|---|---|---|
| Log has Trace ID and trace exists | Correlation works | Check Span ID if needed |
| Log has Trace ID yet trace not found | Trace dropped by sampling, different tenant, or retention expired | Check sampler, Collector, and backend |
| Log lacks Trace ID yet request has trace | Context or log mapping lost | Check active span, MDC, and appender |
| Log lacks Trace ID and no trace exists | Uninstrumented request, missing Context, or non-request log | Check instrumentation and operation boundaries |

Sampling can drop a trace while logs are retained. In that case, logs legitimately hold a Trace ID not found in the trace backend. That is not a missing-ID bug; it reflects differing log retention and trace sampling policies. Decide whether to retain traces for error logs or align log correlation with sampling policies.

## 9. Why Is the Same Log Collected Multiple Times?

Duplicates arise when the same event travels down more than one collection path or gets resent after a retry.

Common causes:

1. App exports logs via OTLP while also writing to `stdout`; Collector ingests OTLP and also tails `stdout` with Filelog.
2. One log event goes through two OTLP appenders.
3. The same appender is attached to both a child logger and root logger while additivity remains enabled.
4. Java agent logging integration and a custom appender both export the same event.
5. A sidecar and a DaemonSet both read the same log file/container log.
6. One receiver feeds multiple pipelines whose branches export to the same backend/tenant.
7. Two Collector deployments ingest the same source.
8. Filelog re-reads files after restart because checkpoints/offsets were not persisted properly.
9. Exporter retries after timeout or lost acknowledgement, causing the backend to ingest a retransmission.
10. Backend query searches across two datasets/indices containing copies of the same event.

~~~mermaid
flowchart TD
    A["Single log event in app"] --> B["OTLP appender"]
    A --> C["Console / stdout"]
    B --> D["OTLP receiver"]
    C --> E["Filelog receiver"]
    D --> F["Backend"]
    E --> F
    F --> G["Same event appears twice"]
~~~

In the diagram, both branches are technically valid yet forward the same event to the same backend. Pick one authoritative source per log category or separate event sets cleanly between sources.

## 10. Choosing a Clear Log Collection Strategy

Two common models:

### 10.1 Application Sends OTLP Logs

- Logging bridge/appender creates OpenTelemetry `LogRecord`s.
- Log records carry Resource and trace context.
- OTLP exporter sends to Collector OTLP receiver.
- Collector processes and exports to backend.

The advantage is trace context sits directly in the `LogRecord`. Verify appender, exporter, and SDK lifecycle.

### 10.2 Application Writes stdout/File, Collector Uses Filelog

- Application writes structured JSON.
- Container runtime stores `stdout`/`stderr`.
- Filelog receiver reads file/container logs.
- Collector parses JSON and maps correlation fields if needed.
- Collector exports `LogRecord`s to backend.

The advantage is the application need not export logs over OTLP itself. However, JSON fields must parse cleanly and trace/span keys may need mapping into `LogRecord` context.

### 10.3 Do Not Collect the Same Event Through Both Paths Unintentionally

Example pipeline with two receivers:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
  filelog/app:
    include:
      - /var/log/containers/orders-api*.log

processors:
  batch: {}

exporters:
  otlp/backend:
    endpoint: logs-backend:4317

service:
  pipelines:
    logs/otlp:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
    logs/files:
      receivers: [filelog/app]
      processors: [batch]
      exporters: [otlp/backend]
~~~

This illustrates two separate pipelines. If the same app sends a log via OTLP and also writes that same log to `stdout`, the backend can receive two copies. If both sources are used, partition event types or implement deliberate deduplication.

The Filelog component name and schema must exist in your running Collector distribution; verify version/component support before deploying.

## 11. Checking Logging Framework Additivity and Appenders

Logback and Log4j allow attaching appenders to specific loggers and the root logger. If a child logger emits to its own appender and propagates upward to root, the same event can be written twice depending on config.

Configuration at risk of duplicates:

~~~xml
<logger name="com.example.orders" level="INFO">
  <appender-ref ref="OTLP"/>
</logger>

<root level="INFO">
  <appender-ref ref="OTLP"/>
</root>
~~~

With additivity still enabled, events from `com.example.orders` hit the appender at both the child logger and root. Fix by attaching the appender at one appropriate level or disabling additivity on the child logger when there is a clear reason.

Illustrative example:

~~~xml
<logger name="com.example.orders"
        level="INFO"
        additivity="false">
  <appender-ref ref="OTLP"/>
</logger>
~~~

Do not apply `additivity="false"` indiscriminately. Doing so can drop logs meant for console/file appenders. Inspect the entire logger hierarchy and active appender list.

### 11.1 Checking Actual Active Appenders

In a test environment:
- List appenders attached to the root logger.
- Check whether package loggers define dedicated appenders.
- Check additivity settings.
- Check whether appenders initialize once or multiple times.
- Check whether the same event writes to both console and OTLP.
- Check whether the agent attaches its own appender/bridge.

A log appearing twice in console output is not necessarily a Collector duplicate; the logging framework may have emitted it twice before leaving the process.

## 12. Duplicates Caused by Collector Pipelines or Exporters

After entering the Collector, a log can branch:
- Receiver referenced in multiple `logs` pipelines.
- One pipeline with multiple exporters pointing to the same backend.
- Two different pipelines sending to the same tenant/index.
- Connectors or routing creating duplicate branches.
- Two Collector instances ingesting the same source.

Map the topology from receivers to exporters down to final backend/tenant/index. Fan-out to two distinct backends can be intentional; two paths reaching the same dataset usually require review.

### 12.1 Distinguishing Fan-Out from Duplicates

| Situation | Assessment |
|---|---|
| One event sent to logs backend and separate archive | Intentional fan-out |
| One event sent to two different tenants per policy | Potentially valid |
| One event reaching the same tenant/index via OTLP and Filelog | Duplicate to resolve |
| Two pipelines exporting to the same endpoint/tenant | Duplicate risk |
| One message retried after timeout | May create duplicates depending on backend |

Do not remove an exporter solely because multiple exporters exist. First verify each destination's purpose and whether they feed the same query scope.

## 13. Duplicates from Retries, Restarts, and Checkpoints

Exporters can retry on transient errors. If the backend wrote the event yet the response was lost, the sender does not know it succeeded and resends. OTLP/Collector does not provide end-to-end exactly-once guarantees across all backends.

The Filelog receiver can also re-read logs when offsets/checkpoints are not persisted durably or when file rotation/restarts are mishandled. Verify storage extensions and checkpoint behavior for your receiver version.

Distinguish:
- **Source duplicate:** application emits the same event multiple times.
- **Collection duplicate:** same file/log read by two receivers.
- **Pipeline duplicate:** same input routed down multiple branches.
- **Delivery duplicate:** retry/replay causes repeated ingestion.
- **Query duplicate:** dashboard/query merges multiple indices holding copies.

Each category has a different fix. Backend deduplication does not substitute for removing duplicate collection paths.

## 14. Determining Whether a Log Is a Duplicate or Two Valid Events

Two logs with identical messages are not necessarily duplicates. For example, two different requests can both log `"Order accepted"`. Compare multiple fields:

| Field | How Used |
|---|---|
| Application-generated Event ID | Strong key if each emission has a distinct ID stable across retries |
| Source identifier | Identifies OTLP appender, `stdout`/Filelog, audit stream |
| Timestamp | Compares original event occurrence time |
| Observed timestamp | Shows when the Collector observed the record |
| Trace ID/Span ID | Determines same operation vs. different operation |
| Resource | Service, instance, environment |
| Body/severity | Compares message content and level |
| Attributes | Compares permitted business/technical metadata |

There is no universal log ID automatically generated by every framework and backend. You can add a stable event ID for critical events, without using this ID as a metric label. Without an event ID, fingerprinting from source, timestamp, trace/span, body, and attributes is only a heuristic; avoid accidentally dropping two valid identical-looking events.

### 14.1 Distinguishing Timestamp and ObservedTimestamp

`Timestamp` represents when the event occurred at the source. `ObservedTimestamp` represents when the telemetry system observed the record. When a record is resent, these two values can help detect replays, though backends/receivers may handle them differently. Inspect actual values in `LogRecord` rather than assuming timestamps stay untouched across every pipeline.

## 15. Diagnostic Procedure for Logs Missing Trace IDs

Proceed in order to isolate:

1. Create a test request with valid trace context.
2. Confirm a server span is created with a non-empty Trace ID.
3. Emit a log directly inside the active span.
4. Check `Span.current()` at the logger call site.
5. Check whether MDC or `LogRecord` contains Trace ID/Span ID.
6. If logs travel via Filelog, check JSON parsing and mapping.
7. Inspect `LogRecord` right after the Collector receiver.
8. Inspect records after processors.
9. Check the OTLP export payload or backend fields.
10. For cross-service requests, check `traceparent` at inbound/outbound boundaries.
11. For async tasks, check Context propagation and cleanup.
12. Check backend tenant, retention, and sampling before concluding the trace does not exist.

~~~mermaid
flowchart TD
    A["Log missing Trace ID"] --> B{"Active span at log point?"}
    B -->|No| C["Check lifecycle / instrumentation"]
    B -->|Yes| D{"MDC or LogRecord has IDs?"}
    D -->|No| E["Check appender / bridge / Context"]
    D -->|Yes| F{"Collector LogRecord has top-level IDs?"}
    F -->|No| G["Check Filelog parse and mapping"]
    F -->|Yes| H{"Backend correlates?"}
    H -->|No| I["Check export, tenant, backend mapping"]
    H -->|Yes| J["Correlation works"]
~~~

Do not edit Collector config before verifying whether Trace ID existed inside the process. If Context is missing at the source, a transform processor cannot infer the right span from an arbitrary message.

## 16. Diagnostic Procedure for Duplicate Logs

1. Pick a canary event with a unique ID.
2. Count how many times the logging framework emits the event.
3. Identify which appenders receive the event.
4. Check whether the event enters both OTLP and `stdout`/file simultaneously.
5. Check which sources Collector receivers read from.
6. Map out `logs` pipelines and exporter destinations.
7. Check whether both sidecar and DaemonSet read the same file.
8. Check Filelog checkpoints and restart behavior.
9. Check retries/export failures and backend ingestion responses.
10. Check whether queries combine multiple indices/tenants holding copies.
11. Remove one collection path in testing and confirm count drops to one.
12. Retest across a restart to detect replay duplicates.

~~~mermaid
flowchart TD
    A["One canary log appears multiple times"] --> B["Count at application"]
    B --> C{"Emitted multiple times by app?"}
    C -->|Yes| D["Check logger hierarchy / appender"]
    C -->|No| E["Check receivers / sources"]
    E --> F{"Multiple collection paths?"}
    F -->|Yes| G["Pick one source or partition event sets"]
    F -->|No| H["Check pipelines / exporters"]
    H --> I{"Retries or replays?"}
    I -->|Yes| J["Check acknowledgements / checkpoints"]
    I -->|No| K["Check backend ingest and query"]
    D --> L["Rerun canary"]
    G --> L
    J --> L
    K --> L
~~~

Counting records at each boundary identifies the first point where counts multiply. If the app emits once while the Collector receives twice, look for two receivers/sources. If the Collector receives once while the backend holds two copies, inspect exporters, retries, backend ingestion, and queries.

## 17. Using a Canary to Verify Correlation and Duplicates

Emit a test log with a unique identifier:

~~~java
logger.info(
    "OTel correlation canary app.log_event_id={}",
    "evt-test-001"
);
~~~

Emit the log inside an active span of a test request. When testing multiple collection paths, use the same event ID to detect duplicates of that single event.

Expected outcomes:
- One log event emitted by the application.
- Request-scoped log carries Trace ID and Span ID.
- Collector receives expected record count per source design.
- Backend holds exact expected copy count in the right tenant/index.
- Trace ID opens the trace when the trace is retained.
- No unintended duplicates from `stdout`/OTLP.

You can attach a stable `app.log_source` attribute like `otlp` or `stdout` during testing to identify the path. Never place dynamic source identifiers or event IDs into metric dimensions.

### 17.1 Testing Requests With and Without Spans

Use two test cases:
1. Log inside an active span: must have Trace ID/Span ID.
2. Startup or non-request log: may lack IDs, which is expected.

This prevents treating every log without a Trace ID as a bug. Only logs belonging to operations needing correlation require strict assertions.

### 17.2 Testing Async Boundaries

Create a request with a server span, submit a task via an executor, and emit a log inside the task. Run two variants:
- Executor with Context propagation.
- Executor without Context propagation (control test).

Confirm logs in the wrapped task carry the right Trace ID; the control test demonstrates Context does not appear automatically across uninstrumented/unwrapped thread boundaries.

## 18. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
|---|---|---|
| All logs lack Trace ID | Missing logging correlation integration | Configure Java agent/appender/Logs API |
| Only async logs lack IDs | Context not propagated | Instrument/wrap executor or framework |
| MDC has IDs yet OTLP logs do not | Appender does not copy MDC into `LogRecord` | Check logging bridge/mapping |
| JSON has `trace_id` yet backend does not link | Field stays inside attributes/body | Map to top-level `LogRecord` Trace ID |
| Downstream service has a different trace | `traceparent` not extracted/injected | Check HTTP/messaging propagation |
| Trace ID exists yet trace not found | Sampling, retention, tenant, or trace export failure | Check sampling and backend |
| Every log appears twice | OTLP + `stdout`/Filelog | Pick one path for the same events |
| Logs duplicate only in one package | Appender on both child and root logger | Check additivity |
| Duplicates after restart | Filelog checkpoint/replay or persistent queue | Check storage/offsets and restarts |
| Duplicates after timeout | Export retry after ambiguous acknowledgement | Check retries/backend idempotency |
| Duplicates only in dashboards | Query merges multiple indices | Check datasource and index overlap |
| Count grows inside Collector pipeline | Receiver reuse/fan-out to same backend | Review pipeline graph and exporter targets |

## 19. Operational Metrics and Logs to Watch

To distinguish correlation failures from collection duplication, monitor:
- Number of log records emitted by the application per source.
- Number of OTLP log records accepted by the receiver.
- Number of Filelog records read.
- Number of records entering and leaving processors.
- Exporter `sent`, `send_failed`, and `enqueue_failed`.
- Queue size, retry count, and storage errors.
- Percentage of log records having Trace ID/Span ID when expected.
- Unique canary event IDs vs. occurrences per ID.
- Backend rejected records and ingest latency.

Internal metric names vary by Collector/exporter version. Use your deployment's internal telemetry and compare `accepted`/`sent`/`dropped` across each stage. Never infer duplicates solely from total ingest bytes.

### 19.1 Segmenting by Source

Attach stable source labels where feasible:
- `app.otlp`
- `container.stdout`
- `filelog.application`
- `audit.pipeline`

These values reveal which path delivered a record. Avoid creating source labels holding pod UIDs or request IDs in metrics, as cardinality can explode quickly.

## 20. Safe Fixing and Rollout Procedure

Once root cause is identified:
1. Fix the exact boundary: Context, logging integration, appender, receiver, pipeline, or backend.
2. Keep one authoritative path per log event category.
3. If two paths are needed, cleanly separate event types or datasets.
4. Ensure trace/span fields map properly into the data model.
5. Add canary tests for both correlation and duplicate count.
6. Deploy to one service/replica first.
7. Monitor log volume, missing-correlation ratio, and duplicate ratio.
8. Expand rollout after verification.
9. Keep rollback steps ready for appender/receiver/pipeline configs.
10. Document the standard collection path in the runbook.

Never enable multiple logging exporters and Filelog receivers simultaneously in production just to "see which path works." Compare paths in staging fixtures, then choose a clear architecture.

## 21. Acceptance Checklist

### Trace Correlation
- [ ] Requests needing tracing create a valid active span.
- [ ] Loggers are invoked inside the right Context.
- [ ] Logging integration populates Trace ID/Span ID on `LogRecord` or MDC.
- [ ] Async tasks propagate Context properly.
- [ ] W3C `traceparent` crosses service boundaries.
- [ ] Filelog JSON fields map into `LogRecord` context when collecting files.
- [ ] Backend opens traces/spans from logs when traces are retained.

### Collection Path
- [ ] Each log event category has one authoritative collection source.
- [ ] OTLP and `stdout`/Filelog do not collect the same events unintentionally.
- [ ] Logger hierarchy does not attach duplicate appenders.
- [ ] Sidecars and DaemonSets do not read the same file twice.
- [ ] Collector pipelines do not export the same event twice to the same dataset.
- [ ] Filelog checkpoint/restart behavior is verified.
- [ ] Retries/replays and backend query overlap are checked.

### Verification
- [ ] Canary logs carry unique event IDs.
- [ ] Logs inside active spans carry Trace ID/Span ID.
- [ ] Logs outside spans are allowed to omit IDs.
- [ ] Record counts are reconciled at each boundary.
- [ ] Backend holds the exact expected record count.
- [ ] Missing-correlation and duplicate metrics are monitored.
- [ ] Regression tests run after agent/appender/Collector changes.

Logs missing Trace IDs typically trace back to lacking an active span, losing Context across async/service boundaries, or logging integrations failing to place trace context into `LogRecord`s. Duplicate logs typically trace back to multiple appenders, combining OTLP with `stdout`/Filelog, duplicated pipelines/exporters, replays, or retries. Inspect boundary by boundary, confirm Trace ID/Span ID in the right `LogRecord` fields, and use canary event IDs to count occurrences. When an application has a clear log collection strategy, tested Context propagation, and reconciled export paths, backends deliver reliable correlation without unintended duplicates.
