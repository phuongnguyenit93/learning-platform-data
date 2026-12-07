# Integrating Logging Frameworks and Context Correlation

Spring Boot applications typically log through SLF4J and a logging implementation such as Logback or Log4j2. These frameworks manage loggers, levels, filters, layouts, appenders, MDC, and console or file output. When integrating OpenTelemetry, the application can continue using its familiar logging mechanism while adding trace ID, span ID, and service metadata so operators can link logs with traces for the same request.

Two tasks must be distinguished: **correlating logs with traces** and **exporting log records via OpenTelemetry**. Correlation is commonly achieved by injecting trace context into MDC or structured log fields. Log export is sending events into the OpenTelemetry Logs pipeline, typically via a bridge/appender and OTLP. Both can be deployed together, yet they are not the same mechanism; adding trace IDs to a console pattern does not automatically ship logs to the Collector.

## 1. Logging Layers in Spring Boot

Spring Boot usually uses SLF4J as its facade and Logback as its default implementation. Application code calls loggers through SLF4J; the implementation receives events and forwards them to appenders.

| Component | Responsibility | Example |
|---|---|---|
| Logging facade | API called by code to emit logs | SLF4J |
| Logging implementation | Manages loggers, levels, filters, and events | Logback, Log4j2 |
| Appender | Sends events to a destination | Console, file, OpenTelemetry appender |
| MDC / ThreadContext | Holds metadata tied to execution context | SLF4J MDC, Log4j2 `ThreadContext` |
| OpenTelemetry | Provides trace context and the Logs pipeline | Context, Logs API/SDK, OTLP |

Example of a service continuing to use SLF4J:

~~~java
@Service
public class OrderService {
    private static final Logger log =
        LoggerFactory.getLogger(OrderService.class);

    public void confirm(String orderId) {
        log.info("Order confirmation started: orderId={}", orderId);
        // Execute business logic
    }
}
~~~

Log statements pass through the configured facade and implementation. OpenTelemetry integration typically occurs at the appender, Java Agent instrumentation, or corresponding bridge. Business code does not need to know whether logs are written to console, files, or forwarded to the Collector.

## 2. How Do OpenTelemetry Context and MDC Differ?

OpenTelemetry `Context` is the mechanism carrying contextual data during execution, typically including the current span and baggage. `Context.current()` reads the context active on the current execution flow. When a span is activated via `makeCurrent()`, operations within that scope can access the right `SpanContext`.

MDC (Mapped Diagnostic Context) is the logging framework's mechanism for attaching key-value pairs to log events. SLF4J provides `MDC`; Log4j2 provides `ThreadContext`. These values are usually stored per thread and formatted by the logging framework into layouts or structured events.

| Aspect | OpenTelemetry Context | MDC / ThreadContext |
|---|---|---|
| Purpose | Propagates spans, baggage, and context data | Attaches metadata to log events |
| Access API | `Context.current()` | `MDC.get()` or `ThreadContext.get()` |
| Typical data | `SpanContext`, baggage | `trace_id`, `span_id`, `order.id`, `tenant` |
| Scope | OpenTelemetry Context scope | Typically tied to thread or logging event |
| Across thread switches | Requires proper context propagation | Requires copying/restoring if framework does not handle it |
| Primary target | Tracing, propagation, and instrumentation | Patterns, structured logs, and log filtering |

Both mechanisms can work together. For example, OpenTelemetry `Context` holds the current span; logging instrumentation reads `SpanContext` and populates trace ID/span ID into MDC when a log event is emitted. MDC then lets Logback print these values into the log line.

Do not treat MDC as the source of truth for trace context. If code manually writes a trace ID into MDC, that value does not establish parent-child relationships and does not replace W3C Trace Context propagation.

## 3. Trace ID and Span ID in Logs

A request typically traverses multiple spans. Trace ID identifies the entire trace; Span ID identifies a specific span. When a log is emitted within a span's scope, the log can carry both IDs to link with the trace backend.

Commonly used fields:

- `trace_id`: ID of the current trace.
- `span_id`: ID of the active span when the log is written.
- `trace_flags`: trace status flags, often indicating the sampled flag.
- `service.name`: name of the service emitting the log.
- `service.version`: application version if configured.
- `deployment.environment.name`: deployment environment if the system uses this attribute.

Illustrative log line:

~~~text
2026-12-05T10:15:30.412+07:00 INFO
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7
OrderService - Order confirmation started
~~~

When the backend supports correlation, operators can jump from logs to traces or search all logs sharing a trace ID. Span ID helps pinpoint which step in the trace produced the log.

Trace ID and Span ID must come from a valid OpenTelemetry `SpanContext`. Do not take a request ID, session ID, or business UUID and assign it to the trace ID field; those identifiers serve different purposes.

## 4. The Java Agent and Populating Trace Context into MDC

The OpenTelemetry Java Agent includes instrumentation for certain logging frameworks to populate the current trace context into MDC or the corresponding context map. Under supported configurations and versions, common keys are `trace_id`, `span_id`, and `trace_flags`.

This lets logging patterns reference those keys without modifying every `log.info(...)` call. When a span is active, log events emitted within that scope receive the corresponding trace values.

Verify the following in your deployed agent version:

- Whether your logging framework and version are supported by instrumentation.
- Whether the corresponding instrumentation is enabled.
- Which MDC key names are used.
- Whether baggage is populated into MDC and whether a separate setting must be enabled.
- Whether logs written on other threads receive the right context.

Do not assume every agent version or logging framework uses the exact same key names or behavior. Check startup logs and a real log event before modifying production layouts.

## 5. Adding Trace Context to Logback Patterns

If Spring Boot uses Logback, you can add MDC fields to the console pattern. Example configuration in `application.yml`:

~~~yaml
logging:
  pattern:
    console: "%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [trace_id=%X{trace_id} span_id=%X{span_id} trace_flags=%X{trace_flags}] [%thread] %logger{36} - %msg%n"
~~~

Or configure directly in `logback-spring.xml`:

~~~xml
<configuration>
    <appender name="CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [trace_id=%X{trace_id} span_id=%X{span_id}] [%thread] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

`%X{key}` reads the value from MDC. When no span is active or instrumentation did not populate the key, the corresponding field remains empty. That is normal for startup logs, standalone scheduled tasks, or logs outside requests.

A pattern only formats logs on that appender. It does not configure an OTLP exporter and does not create OpenTelemetry `LogRecord`s.

## 6. Log4j2 and ThreadContext

If the application uses Log4j2, you can include `ThreadContext` values in `PatternLayout`. Example:

~~~xml
<Configuration>
    <Appenders>
        <Console name="Console" target="SYSTEM_OUT">
            <PatternLayout
                pattern="%d{ISO8601} %-5p [trace_id=%X{trace_id} span_id=%X{span_id}] [%t] %c - %m%n"/>
        </Console>
    </Appenders>

    <Loggers>
        <Root level="info">
            <AppenderRef ref="Console"/>
        </Root>
    </Loggers>
</Configuration>
~~~

Log4j2 uses the `ThreadContext` map to supply key-values to the pattern. When OpenTelemetry instrumentation supports the Log4j2 version in use, trace context is populated into the map when log events are created.

Do not configure both Logback and Log4j2 as logging implementations in the same application unintentionally. Spring Boot typically selects one logging system; inspect actual dependencies and configuration before adding appenders.

## 7. Structured Logging for Trace Correlation

Text patterns suit consoles and development environments. In production, structured logging such as JSON is usually more convenient for searching and filtering.

A JSON log record might look like:

~~~json
{
  "timestamp": "2026-12-05T10:15:30.412+07:00",
  "severity": "INFO",
  "message": "Order confirmation started",
  "service.name": "orders-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01",
  "order.id": "order-742"
}
~~~

This is an illustrative structure; field names and types must align with your JSON encoder and backend. Avoid logging entire request objects. Keep only attributes with diagnostic value that are permitted for export.

With JSON logging, inspect actual output to ensure trace fields are separate top-level/structured fields rather than concatenated into a hard-to-query string. If the Collector parses stdout/files, parser rules must accurately map timestamp, severity, body, and attributes.

## 8. Trace Correlation Does Not Equal Log Export via OTLP

There are two common log deployment approaches:

1. **Structured stdout/file:** the framework writes JSON logs to stdout or a file; the Collector ingests via an appropriate receiver, parses, and forwards to the backend.
2. **OpenTelemetry Logs pipeline:** an appender or bridge converts framework events into OpenTelemetry `LogRecord`s; the Logs SDK exports records over OTLP to the Collector.

~~~mermaid
flowchart TD
    A["SLF4J logger"] --> B["Logback / Log4j2"]
    B --> C["Logging event"]
    C --> D["MDC / ThreadContext"]
    D --> E["Console or JSON file"]
    E --> F["Collector log receiver"]
    C --> G["OpenTelemetry appender / bridge"]
    G --> H["Logs API / SDK"]
    H --> I["OTLP exporter"]
    I --> J["Collector OTLP receiver"]
    F --> K["Logs backend"]
    J --> K
~~~

Both branches can operate concurrently, but if both send the same event to the backend, logs will be duplicated. Define the primary export path per environment and verify which receivers/appenders are active.

Seeing a Trace ID in a console line does not automatically mean logs are exported via OTLP. Conversely, `LogRecord`s sent over OTLP can carry trace context even when the console pattern does not print those fields.

## 9. Configuring Resource and Service Identity

Trace correlation is only useful when logs also identify the emitting service. OpenTelemetry `Resource` provides process/service metadata, typically including:

- `service.name`: stable service name.
- `service.version`: build or release version.
- `service.instance.id`: instance identifier if the architecture distinguishes individual instances.
- `deployment.environment.name`: environment such as `dev`, `staging`, or `production`.

When using the Java Agent, service name and endpoint can be configured via environment variables:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_RESOURCE_ATTRIBUTES=service.version=2.4.1,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

If logs flow through the OpenTelemetry Logs SDK, `Resource` is attached to the pipeline per provider configuration. If logs are collected from stdout/files, the Collector must enrich or map matching service metadata. Do not assume `service.name` in a JSON body and the `Resource` attribute automatically match; align with your backend schema.

Avoid using a pod ID or request ID as `service.name`. Service name should remain stable across instances so dashboards and queries aggregate properly.

## 10. Preserving Trace Context with @Async and Executors

Spring `@Async` and executors can run work on different threads. Both OpenTelemetry `Context` and MDC must be accounted for across this boundary.

If using the OpenTelemetry Java Agent or compatible framework instrumentation, context may already propagate automatically. If managing executors yourself, you can use a `TaskDecorator` to capture `Context` at submission time and activate it during execution.

~~~java
@Bean
TaskDecorator openTelemetryTaskDecorator() {
    return task -> Context.current().wrap(task);
}

@Bean(name = "applicationTaskExecutor")
ThreadPoolTaskExecutor applicationTaskExecutor(
        TaskDecorator openTelemetryTaskDecorator) {

    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(32);
    executor.setQueueCapacity(200);
    executor.setTaskDecorator(openTelemetryTaskDecorator);
    executor.setThreadNamePrefix("app-async-");
    return executor;
}
~~~

The `TaskDecorator` above propagates OpenTelemetry `Context`. When the task runs, the current span is restored within the wrapper's scope; logging instrumentation can read that context and populate trace fields into MDC when logging.

Do not add a custom `TaskDecorator` if the agent/starter already propagates context for that executor without verifying first. Overlapping propagation layers obscure when capture happens and create redundant configuration.

## 11. Propagating Custom MDC Keys and Avoiding Thread Leakage

Business keys such as `order.id` or `tenant.tier` may need to travel with tasks. Because MDC is typically thread-bound, custom keys cannot be assumed to appear on worker threads automatically.

If an executor does not support MDC propagation, capture and restore the map at submission boundaries:

~~~java
@Bean
TaskDecorator mdcTaskDecorator() {
    return task -> {
        Map<String, String> captured = MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (captured == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                task.run();
            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    };
}
~~~

This example handles custom MDC values. To propagate OpenTelemetry spans, use dedicated `Context` propagation; do not rely on copying `trace_id` and `span_id` strings in MDC as a substitute for `Context`.

When combining both decorators, capture both OpenTelemetry `Context` and custom MDC at submission time, activate both on the worker, and always restore prior state in `finally`. Never let a previous request's MDC linger on a reused thread.

Do not copy sensitive or unnecessary keys. Use an allowlist of business keys, and let instrumentation populate trace fields from OpenTelemetry `Context` wherever possible.

## 12. CompletableFuture and Callbacks

`CompletableFuture` can run continuations on different threads, especially when using async methods or the common pool. If a callback logs without context propagation, logs may lack trace ID/span ID or attach the wrong context.

Capture context when registering the callback and wrap it with the appropriate API:

~~~java
Context captured = Context.current();

return future.whenComplete(
    captured.wrapBiConsumer((result, error) -> {
        if (error != null) {
            log.error("Order processing failed", error);
        } else {
            log.info("Order processing completed");
        }
    })
);
~~~

Wrapper names and overloads must match the OpenTelemetry API version in use. If the callback executes on a custom executor, ensure that executor also propagates context upon submission.

Do not call `Context.current()` for the first time inside the callback hoping to retrieve the originating request's context; by then the callback may already be running on a different thread.

## 13. Reactor and Spring WebFlux

Spring WebFlux uses a reactive model. A pipeline can switch schedulers or threads many times; Reactor `Context` and OpenTelemetry `Context` are not the same mechanism.

With WebFlux:

- Prefer the Java Agent or instrumentation compatible with your Spring/Reactor versions.
- Verify trace context across `publishOn`, `subscribeOn`, callbacks, and error branches.
- Do not rely on `ThreadLocal` MDC as the sole context source for reactive pipelines.
- If MDC is needed for log patterns, use a context propagation mechanism compatible with Reactor and the logging framework in use.
- Check trace ID/span ID in logs emitted across different schedulers.

If manually bridging Reactor `Context` to MDC, restore MDC after each callback and prevent one subscriber's data from leaking to another. Do not enable multiple context propagation hooks simultaneously without understanding their ordering and ownership.

## 14. Scheduled Tasks and Background Jobs

Scheduled tasks typically lack a parent HTTP request span. Logs from the job still require service identity and can have their own span for correlation.

Example:

~~~java
@Scheduled(fixedDelayString = "PT1M")
public void refreshInventory() {
    log.info("Inventory refresh started");
    inventoryService.refresh();
    log.info("Inventory refresh completed");
}
~~~

If instrumentation does not automatically create a span for scheduled executions, you can create an `INTERNAL` span wrapping the work. Logs inside that span will carry trace context when OpenTelemetry `Context` is properly activated.

For background tasks triggered by a request that run independently after the response returns, design a separate span lifecycle. You can create a root span for the job and add a link to the source `SpanContext`. Do not keep a request span open for a long duration solely to log background job work.

## 15. Severity, Logger Levels, and Filters

Logging frameworks typically filter events before appenders receive them. If the logger level is `INFO`, `DEBUG` calls do not produce events and bridges cannot export logs dropped at the framework layer.

Distinguish:

- Logger level determines which events are emitted.
- Appender filter determines which events are forwarded to a specific destination.
- OpenTelemetry `SeverityNumber` standardizes `LogRecord` severity.
- Collector/backend may perform further filtering or routing.

A production configuration should retain enough detail for investigation without exporting excessive debug logs. Do not raise the entire root logger to `DEBUG` just to verify trace correlation; enable detailed levels only for a specific package or appender during the needed window.

## 16. Protecting Data and Controlling Log Size

MDC and structured log fields can hold request- or user-supplied data. When adding correlation, avoid inadvertently dumping entire request contexts into logs.

Before exporting:

- Do not log passwords, tokens, session cookies, or private keys.
- Do not put payment details or sensitive personal data into MDC.
- Retain only allowlisted business keys.
- Avoid logging full request/response bodies.
- Bound message and stack trace sizes as needed.
- Normalize routes to avoid dynamic IDs in filterable fields.
- Inspect both console/file output and OTLP `LogRecord`s.

Trace ID and Span ID are not authentication secrets, yet they remain identifiers capable of correlating activity. Share logs only with personnel and systems authorized to access telemetry.

## 17. Avoiding Duplicate Logs Across Multiple Paths

A single log event can traverse a console appender, an OpenTelemetry appender, and a Collector file receiver. If multiple paths export that event, the backend receives duplicate records.

For example, the application writes JSON to stdout and the Collector ingests stdout; meanwhile another appender sends the same event via OTLP. Both pipelines can deliver the same log into the backend.

Map out log routing and clearly establish:

- Which framework appenders are active.
- Whether the Collector ingests logs via stdout/files or OTLP.
- Whether the Java Agent or starter automatically bridges logging.
- Whether appender additivity causes events to be sent multiple times.
- Whether filters or processors identify the log source.

Keeping console output may still be needed for container runtimes and local troubleshooting. What must be controlled is duplicate ingestion into the same backend, not deleting every local log destination.

## 18. Testing Log Correlation

Test correlation on real requests rather than merely checking that the pattern contains `%X{trace_id}`.

A testing workflow:

1. Send an HTTP request to a Spring Boot endpoint.
2. Confirm a `SERVER` span is created with a valid `TraceId`.
3. Emit a log inside the service while the span is active.
4. Check console/JSON output for accurate `trace_id` and `span_id`.
5. Call a downstream service and verify the trace ID persists across services.
6. Run an `@Async` task and verify worker logs carry the right trace context when the task belongs to the request.
7. Run an independent scheduled job and verify logs do not carry stale trace IDs.
8. Send concurrent requests to detect MDC leakage across threads.
9. If exporting via OTLP, confirm the backend receives one record and the `LogRecord` contains trace context.
10. Verify logs contain no secrets or disallowed attributes.

In automated tests, you can use an in-memory exporter for traces/logs or inspect appender output. Use assertions rather than arbitrary substring matching; compare trace ID and span ID against the expected `SpanContext`.

## 19. Common Mistakes

| Symptom | Possible cause | Direction for resolution |
|---|---|---|
| Logs lack trace ID | No active span or logging instrumentation disabled | Check current span, agent, and MDC keys |
| Trace ID present but span ID empty | Log emitted outside span scope or incomplete mapping | Check logging timing and scope |
| Async logs carry another request's trace ID | MDC not restored on worker thread | Use context propagation and cleanup in `finally` |
| WebFlux logs lose correlation | `ThreadLocal` does not follow Reactor schedulers | Use compatible instrumentation/context bridge |
| Console shows trace ID but backend lacks logs | Only added MDC to pattern without configuring log export | Configure OTLP bridge or Collector receiver |
| Backend receives duplicate logs | OTLP appender and stdout/file receiver both ingesting | Choose a primary export path and inspect appenders |
| Custom MDC key disappears | Executor does not propagate MDC | Capture/restore required keys |
| Inconsistent service name | Resource and JSON fields configured differently | Standardize service identity in agent/SDK and Collector |
| Logs missing on shutdown | Async appender or batch processor not flushed | Close appenders/providers per proper lifecycle |

## 20. Checklist for Logging Integration and Context Correlation

- [ ] Identified actual SLF4J facade and logging implementation.
- [ ] Selected one compatible OpenTelemetry instrumentation/bridge mechanism.
- [ ] Pattern or JSON layout includes required trace correlation fields.
- [ ] `trace_id`, `span_id`, and `trace_flags` originate from OpenTelemetry `Context`.
- [ ] MDC/`ThreadContext` is not used as a replacement for trace propagation.
- [ ] Resource has consistent `service.name`, version, and environment.
- [ ] Executors and `@Async` propagate `Context` across task boundaries.
- [ ] Custom MDC keys are allowlisted and cleaned up.
- [ ] Reactor/WebFlux uses a compatible propagation mechanism.
- [ ] Scheduled/background tasks have appropriate span lifecycles.
- [ ] Distinguished log correlation from log export via OTLP.
- [ ] Collector does not ingest the same event over multiple paths unintentionally.
- [ ] Logs contain no secrets or sensitive personal data.
- [ ] Concurrent tests exist to detect context/MDC leakage.

## 21. Conclusion

Logging integration in Spring Boot requires coordinating the existing logging framework with OpenTelemetry `Context`. SLF4J, Logback, or Log4j2 continue managing loggers, levels, layouts, and appenders; OpenTelemetry supplies trace context and the ability to populate trace ID/span ID into log events via MDC or structured fields.

Distinguish printing trace context from exporting `LogRecord`s via OTLP. When running `@Async`, `CompletableFuture`, or Reactor, verify propagation at the exact execution boundary and restore MDC to prevent logs from carrying stale contexts. Standardizing Resource, controlling sensitive data, avoiding duplicate ingestion, and testing concurrent requests will keep logs accurately correlated with traces throughout Java/Spring Boot applications.
