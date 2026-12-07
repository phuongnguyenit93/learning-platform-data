# Logback or Log4j Appenders Forwarding Records to OpenTelemetry

Java/Spring Boot applications typically log through SLF4J with Logback or use Log4j 2 as the logging backend. Meanwhile, OpenTelemetry has its own Logs API and SDK to standardize LogRecords, attach Resource, trace context, and attributes, and export logs over OTLP to the Collector or backend. An OpenTelemetry appender bridges the two systems: it receives logging events from Logback or Log4j, converts the content into LogRecords, and feeds them into the OpenTelemetry Logs pipeline.

An appender allows development teams to keep using familiar loggers, levels, layouts, and logging configurations in the application while bringing logs into the same observability system as traces and metrics. To implement this properly, configure an appender compatible with the logging framework version, connect it to the running OpenTelemetry instance, ensure LogRecordProcessor/exporter are ready, and avoid exporting the same event redundantly across multiple pipelines.

This lesson covers appender architecture, configuring Logback and Log4j 2, correlating logs with the current trace/span, mapping severity and exceptions, handling MDC/attributes, integrating in Spring Boot, preventing duplicates, and testing log export.

## From Logging Framework to OpenTelemetry Logs

Logback and Log4j are logging backends. They receive calls from loggers, apply levels/filters/formats, and forward logging events to one or more appenders. The OpenTelemetry Logs API models records as LogRecords containing timestamp, severity, body, attributes, Resource, instrumentation scope, and trace correlation details.

The OpenTelemetry appender sits between the two systems:

~~~mermaid
flowchart LR
    A["Java Application / SLF4J"] --> B["Logback or Log4j 2"]
    B --> C["OpenTelemetry Appender"]
    C --> D["OpenTelemetry Logs API"]
    D --> E["LoggerProvider / LogRecordProcessor"]
    E --> F["OTLP LogRecord Exporter"]
    F --> G["OpenTelemetry Collector"]
    G --> H["Log backend"]
~~~

The processing flow typically includes these components:

- **Logger:** application code calls `logger.info()`, `logger.warn()`, or `logger.error()`.
- **Logging event:** Logback/Log4j creates an event containing level, message, marker, throwable, and framework fields.
- **Appender:** receives the event and converts supported fields into a LogRecord.
- **LoggerProvider:** provides the OpenTelemetry Logger and manages Logs SDK configuration.
- **LogRecordProcessor:** processes the log record, e.g., batch or simple processing.
- **Exporter:** sends the LogRecord to the Collector or receiving system.

An appender does not replace Logback/Log4j and does not automatically guarantee a working exporter. If LoggerProvider has not been configured or the appender is not connected to the right OpenTelemetry instance, logs may still appear on the console without reaching the OpenTelemetry backend.

## What Information Does a LogRecord Contain?

A LogRecord can carry these fields:

| Field | Meaning | Example |
|---|---|---|
| Timestamp | Time when the event occurred according to the log source | 2026-12-05T10:15:30Z |
| ObservedTimestamp | Time when OpenTelemetry observed the record | Time when the appender received the event |
| SeverityText | Original or textual level | INFO, WARN, ERROR |
| SeverityNumber | Normalized severity level | INFO, WARN, ERROR |
| Body | Primary content of the log | Order created |
| Attributes | Accompanying structured fields | order.type=express |
| Resource | Source emitting the log | service.name=orders-service |
| Instrumentation Scope | Component emitting the LogRecord | Logback appender |
| TraceId / SpanId | Link to the current trace/span, if present | Trace of the HTTP request |
| TraceFlags | Trace context flags | sampled |

The appender can map the message to Body, level to SeverityText/SeverityNumber, MDC or markers to attributes, and throwables to exception details. Which exact fields are captured depends on the appender version and configuration.

Do not assume every Logback/Log4j field is automatically converted into attributes. Inspect actual LogRecords at the Collector or backend, especially when relying on MDC, markers, key-value pairs, or stack traces in dashboards.

## Preparing the Logs SDK and Exporter

The appender needs an OpenTelemetry instance with a configured LoggerProvider. When managing the SDK manually, the application can create an OTLP exporter, LogRecordProcessor, and SdkLoggerProvider:

~~~java
OtlpGrpcLogRecordExporter logExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .addLogRecordProcessor(
        BatchLogRecordProcessor.builder(logExporter).build()
    )
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setLoggerProvider(loggerProvider)
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .build();
~~~

The example assumes Resource, TracerProvider, and MeterProvider have been created per application configuration. In real deployments, OTLP/HTTP can be used instead of gRPC if it suits the endpoint and Collector. Manage shutdown so the SDK flushes buffered logs in batches before the process exits.

If the Java Agent or Spring Boot starter has already initialized the OpenTelemetry SDK, use the instance/provider managed by that integration. Do not create a second LoggerProvider and expect the appender to automatically send through the Agent's pipeline. Having multiple providers in an application can result in logs not being sent, mismatched resources, or data split into independent pipelines.

## Configuring the Logback Appender

For Logback, OpenTelemetry Java instrumentation provides an appender matching the Logback version line. A commonly used dependency is the `opentelemetry-logback-appender-1.0` artifact under group `io.opentelemetry.instrumentation`. Manage versions using the OpenTelemetry Instrumentation BOM and verify compatibility with your application's Logback version.

Maven dependency example when the project has already imported the BOM:

~~~xml
<dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-logback-appender-1.0</artifactId>
</dependency>
~~~

In `logback-spring.xml` or `logback.xml`, declare the appender and attach it to the root logger:

~~~xml
<configuration>
    <appender name="OTEL"
              class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender"/>

    <root level="INFO">
        <appender-ref ref="OTEL"/>
    </root>
</configuration>
~~~

The appender must be installed with the configured OpenTelemetry instance. Using the corresponding appender API, this can be done during initialization once the SDK is ready:

~~~java
import io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender;

OpenTelemetryAppender.install(openTelemetry);
~~~

Artifact name, package, and install API depend on the chosen instrumentation version line. Follow the documentation accompanying your exact BOM version instead of copying packages from another version. The appender may cache a number of logs emitted before install and replay them after receiving the OpenTelemetry instance; the cache has a limit and is configurable. Therefore, still initialize the SDK and call install early, and do not assume all bootstrap logs will be retained if volume exceeds the cache or if the appender is never installed.

You can keep the console appender simultaneously so logs still appear in the terminal:

~~~xml
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{ISO8601} %-5level [%thread] %logger - %msg%n</pattern>
        </encoder>
    </appender>

    <appender name="OTEL"
              class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender"/>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
        <appender-ref ref="OTEL"/>
    </root>
</configuration>
~~~

The console appender and the OpenTelemetry appender are two destinations receiving the same logging event. This is not necessarily a duplicate in the backend: one copy displays on the console, and one copy is sent over OTLP. Duplicates occur when the same event enters multiple OpenTelemetry appenders or passes through both an appender and another bridge/export pipeline to the same backend.

### Logback and asynchronous logging

Do not place `OpenTelemetryAppender` behind a Logback `AsyncAppender` if trace/span correlation must be preserved. `AsyncAppender` hands logging events off to a worker thread; the logging thread's Context is not automatically propagated to that worker. Attach `OpenTelemetryAppender` directly to the logger and use `BatchLogRecordProcessor` to perform asynchronous exporting. Console or file appenders can still be placed behind `AsyncAppender`:

~~~xml
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{ISO8601} %-5level [%thread] %logger - %msg%n</pattern>
        </encoder>
    </appender>
    <appender name="ASYNC-CONSOLE" class="ch.qos.logback.classic.AsyncAppender">
        <appender-ref ref="CONSOLE"/>
    </appender>
    <appender name="OTEL"
              class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender"/>
    <root level="INFO">
        <appender-ref ref="OTEL"/>
        <appender-ref ref="ASYNC-CONSOLE"/>
    </root>
</configuration>
~~~

Here Logback passes the event to the OpenTelemetry appender directly on the logging thread, while `BatchLogRecordProcessor` handles batching and exporting logs in the background. Do not confuse these two types of asynchrony.

## Configuring the Log4j 2 Appender

For Log4j 2, use the appender module corresponding to the Log4j 2 version your application runs. Some OpenTelemetry instrumentation artifacts are named after the Log4j 2 line, such as `opentelemetry-log4j-appender-2.17`. Check the compatibility matrix and BOM version before adding the dependency.

Maven dependency example when the project has imported the OpenTelemetry Instrumentation BOM:

~~~xml
<dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-log4j-appender-2.17</artifactId>
</dependency>
~~~

Example Log4j 2 configuration using the appender plugin:

~~~xml
<Configuration status="WARN"
               packages="io.opentelemetry.instrumentation.log4j.appender.v2_17">
    <Appenders>
        <Console name="Console" target="SYSTEM_OUT">
            <PatternLayout pattern="%d %-5p [%t] %c - %m%n"/>
        </Console>
        <OpenTelemetry name="OpenTelemetry"/>
    </Appenders>

    <Loggers>
        <Root level="info">
            <AppenderRef ref="Console"/>
            <AppenderRef ref="OpenTelemetry"/>
        </Root>
    </Loggers>
</Configuration>
~~~

The Log4j 2 appender also needs to be installed with the OpenTelemetry instance:

~~~java
import io.opentelemetry.instrumentation.log4j.appender.v2_17.OpenTelemetryAppender;

OpenTelemetryAppender.install(openTelemetry);
~~~

When using Log4j 2, the appender plugin and the OpenTelemetry install API must come from the exact matching artifact/version. The `packages` attribute in the example helps Log4j discover the appender plugin under the corresponding module; follow the plugin discovery guide for your version. Do not put Log4j 2 plugin configuration in `logback-spring.xml`, nor use Logback appender classes in Log4j configuration.

### Log4j 2 and asynchronous logging

With `AsyncRoot`, `AsyncLogger`, or `AsyncAppender`, Log4j creates a `LogEvent` on the application thread and then calls the appender on a background thread. For `OpenTelemetryAppender` to receive the full Context from the application thread, configure the OpenTelemetry context data injector before Log4j initializes:

~~~properties
log4j2.ContextDataInjector=io.opentelemetry.instrumentation.log4j.appender.v2_17.OpenTelemetryAppenderContextDataInjector
~~~

You can set this property in JVM arguments or in `log4j2.component.properties` on the classpath. Do not configure it inside `log4j2.xml` because Log4j may have already initialized components by that point. If the application uses a custom `ContextDataInjector`, configure the custom injector as a delegate per the appender's documentation.

If the application uses SLF4J as a facade with Log4j 2 as the backend, the appender must be attached to Log4j 2. Verify the dependency tree to ensure only one logging backend is active. Accidentally bringing both Logback and Log4j 2 onto the runtime classpath can cause the appender configuration to load in a backend that does not actually receive logs.

## Choosing the Right Appender by Logging Backend

| Application | Logging Backend | Appender to Choose |
|---|---|---|
| Default Spring Boot | Logback | OpenTelemetry Logback appender |
| Spring Boot using Log4j 2 starter | Log4j 2 | OpenTelemetry Log4j 2 appender |
| Application calling SLF4J | Backend chosen by the actual binding | Appender for that backend |
| Application using Log4j API directly | Log4j 2 | OpenTelemetry Log4j 2 appender |

SLF4J is a facade, not a backend. Configure the appender based on the backend actually receiving logging events, not merely on the logger API imported in source code. Check startup logs and dependency resolution to confirm the actual backend.

## Correlating Logs with the Current Trace and Span

A major benefit of OpenTelemetry Logs is attaching Trace ID and Span ID to LogRecords when the appender sees an OpenTelemetry Context with a current span. This lets operators open related logs from a span, or jump from a log to the corresponding trace. For an appender running synchronously on the log-emitting thread, the current Context can be read directly. For asynchronous logging, use the backend's dedicated Context propagation mechanism; otherwise, logs may still be exported but lose trace/span correlation.

Example inside a service:

~~~java
private static final Logger logger =
    LoggerFactory.getLogger(OrderService.class);

public void createOrder(Order order) {
    Span span = tracer.spanBuilder("create-order").startSpan();
    try (Scope scope = span.makeCurrent()) {
        logger.info("Creating order");
        orderRepository.save(order);
        logger.info("Order created successfully");
    } catch (RuntimeException error) {
        logger.error("Order creation failed", error);
        throw error;
    } finally {
        span.end();
    }
}
~~~

When the appender reads the current Context, logs emitted within the span's `Scope` can be attached with the corresponding Trace ID and Span ID. Logs emitted outside a span may not have trace correlation. This is normal for startup logs, standalone scheduled jobs, or tasks outside a trace.

If the Java Agent or Spring instrumentation has already created a server span and activated Context for the request, logs in controllers/services can automatically correlate with that span. Do not create a manual span solely to add a trace ID to logs if a request span already exists.

An appender exporting LogRecords and a context bridge injecting trace context into MDC/ThreadContext are two related but distinct capabilities. If the goal is for console/file patterns to display `trace_id`, `span_id`, and `trace_flags`, a separate context bridge module may be needed:

| Logging Backend | Context Bridge Module | Purpose |
|---|---|---|
| Logback | `opentelemetry-logback-mdc-1.0` | Injects trace context into MDC so patterns/layouts can display it |
| Log4j 2 | `opentelemetry-log4j-context-data-2.17-autoconfigure` | Injects trace context into Log4j ThreadContext/context data |

Example Logback pattern in Spring Boot reading MDC keys:

~~~properties
logging.pattern.level=trace_id=%mdc{trace_id} span_id=%mdc{span_id} trace_flags=%mdc{trace_flags} %5p
~~~

With Log4j 2, layouts can read context data using `%X{trace_id}`, `%X{span_id}`, and `%X{trace_flags}`. The appender module forwards logs to OpenTelemetry; the context bridge module supports text logs on console/file or other layouts. Do not assume that adding only the appender will make console patterns automatically include these keys.

## Severity, Body, and Exceptions

The appender converts the logging framework's level into OpenTelemetry severity. High-level mapping table:

| Logback / Log4j level | Common SeverityText | SeverityNumber by Group |
|---|---|---|
| TRACE | TRACE | TRACE |
| DEBUG | DEBUG | DEBUG |
| INFO | INFO | INFO |
| WARN | WARN | WARN |
| ERROR / FATAL | ERROR / FATAL | ERROR |

SeverityNumber has finer standard numeric levels; the table above shows groups for easy reference. The specific appender determines detailed mapping per version. Do not rely on the `SeverityText` string to completely replace `SeverityNumber` when querying or normalizing log filters.

Body usually holds the message formatted by the logging framework. If the log has parameters:

~~~java
logger.info("Order {} created for channel {}", orderId, channel);
~~~

The appender can receive the formatted message as a string. For structured logging, keep important values as attributes instead of embedding everything into a sentence. How key-value pairs are captured depends on the appender's API and configuration; verify the actual output data.

When passing a throwable:

~~~java
try {
    paymentService.authorize(order);
} catch (PaymentException error) {
    logger.error("Payment authorization failed", error);
}
~~~

The appender can convert exception type, message, and stack trace into exception attributes or corresponding fields per Logs conventions. Do not log exception messages mechanically if the message can contain tokens, payment details, personal data, or request contents. Stack traces can also expose internal packages, paths, or sensitive values.

## MDC, Markers, and Structured Attributes

SLF4J/Logback MDC (Mapped Diagnostic Context) or Log4j 2 ThreadContext is often used to attach values such as request key, tenant code, or job name to logs. An appender can support converting a subset of these values into LogRecord attributes.

Example with SLF4J MDC:

~~~java
MDC.put("request.kind", "checkout");
try {
    logger.info("Starting checkout");
} finally {
    MDC.remove("request.kind");
}
~~~

MDC is usually thread-bound and may need dedicated propagation when tasks move to an executor. Do not assume MDC automatically follows `CompletableFuture` or thread pools. If MDC holds request data, remove or restore it after the task to avoid leaking data to subsequent requests.

Only forward MDC fields with operational meaning and controlled cardinality. Do not put the entire MDC or ThreadContext onto every LogRecord if it can contain user IDs, emails, tokens, or arbitrary values. Use attribute allowlists when supported by the appender or filter in the Collector pipeline per data policy.

Example Logback appender allowing selected MDC keys and excluding sensitive keys:

~~~xml
<appender name="OTEL"
          class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender">
    <mdcAttributesIncluded>request-*,tenant-*</mdcAttributesIncluded>
    <mdcAttributesExcluded>*-secret</mdcAttributesExcluded>
    <structuredAttributesExcluded>*-secret</structuredAttributesExcluded>
</appender>
~~~

With the Log4j 2 appender, you can configure `contextDataAttributesIncluded`/`contextDataAttributesExcluded` and `structuredAttributesIncluded`/`structuredAttributesExcluded`. Included/excluded filters typically support globs depending on version; excluded should take precedence to drop sensitive fields. Verify exact option names for your artifact version.

Capturing MDC attributes in a LogRecord is not the same as injecting `trace_id` into MDC. Trace context is managed by the OpenTelemetry context bridge; application-owned MDC fields are separate data and need an independent allowlist.

Markers can represent event types or log categories. If the appender supports Marker capture, use stable marker names and do not create new markers per request. Markers do not replace severity and are not trace context.

## Avoiding Duplicate Log Sending

An application may have multiple paths sending logs to a backend:

- Logback/Log4j OpenTelemetry appender.
- Java Agent or another logging bridge.
- File/console collector agent reading logs from stdout or files.
- A separate OTLP appender from the logging backend.

If the same event travels down two paths that both export to the same log store, the backend may show duplicate records. Before enabling an appender, map out log sources and destinations.

Control steps:

1. Identify the actual logging backend.
2. Inspect existing appenders in `logback-spring.xml` or `log4j2.xml`.
3. Determine which Logs exporter or logging instrumentation the Java Agent configures.
4. Check whether the Collector has receivers tailing stdout/files in parallel with OTLP logs.
5. Choose one primary export path for each event source.
6. Emit a log with a unique message and check record count at the Collector/backend.

Do not delete console/file logging if it is an operational platform requirement. You can keep multiple appenders for different destinations, as long as the same event is not sent to the same backend through multiple unintended paths.

## Filtering Logs and Controlling Data

Appenders typically receive logs per the logging framework's level/filters. You can set INFO for the root logger and DEBUG for packages under investigation. However, DEBUG/TRACE can produce massive data volume, especially when each request emits many logs.

Considerations:

- Set an appropriate production level and enable DEBUG only for specific packages/time windows.
- Do not log secrets, authorization headers, cookies, tokens, passwords, or payloads containing personal data.
- Standardize messages for stable querying.
- Use typed, clearly named attributes instead of stuffing data into messages.
- Avoid creating attribute keys or values with excessively high cardinality if the backend indexes them.
- Use Collector processors to filter, redact, or transform according to centralized policy.
- Monitor retries, queues, and exporter errors to avoid losing logs when the Collector is temporarily unavailable.

Do not treat logs as the sole storage for critical business events. Logging pipelines can sample, filter, batch, or drop data under overload; data requiring transactional integrity must be stored via appropriate business mechanisms.

## Spring Boot Configuration and Initialization Order

Spring Boot typically initializes the logging system very early, before the `ApplicationContext` and application beans are created. If the appender needs an OpenTelemetry instance provided by a Spring bean, design clearly how to connect the instance once the SDK is ready. Official appenders may cache a number of early logs before install and replay them after receiving the OpenTelemetry instance; cache capacity depends on the appender/version and has its own configuration. Do not assume all bootstrap logs are retained indefinitely.

Guidelines:

- Initialize the OpenTelemetry SDK/LoggerProvider before installing the appender that uses it.
- If the appender is declared in logging XML at startup, ensure the install/bridge step runs before logs that need exporting.
- With Logback, attach `OpenTelemetryAppender` directly to the logger; use `BatchLogRecordProcessor` for async exporting instead of placing the appender behind `AsyncAppender`.
- With Log4j 2 async loggers, configure `OpenTelemetryAppenderContextDataInjector` before Log4j initializes to preserve the application thread's Context.
- Do not create a separate LoggerProvider in a bean if the Java Agent already provides a global instance.
- If using `logback-spring.xml`, only use Spring extension features when the file is managed by Spring Boot; plain `logback.xml` lacks the same capabilities.
- Check logs emitted during bootstrap; logs before the SDK/appender is ready may go only to console.

The OpenTelemetry Spring Boot starter may automatically enable some logging instrumentation, including the Logback appender, depending on version and configuration. Before adding an appender manually, check whether instrumentation is already enabled by the starter/Agent to avoid exporting the same log event twice.

If using the Java Agent, usually configure the exporter and SDK through the agent and connect the appender to the corresponding OpenTelemetry instance. If using the starter or self-configured SDK, define a single owner for the OpenTelemetry instance and pass that instance to the appender. Avoid calling `GlobalOpenTelemetry.set()` multiple times or swapping the global instance after instrumentation has obtained a reference.

## Testing the Appender and LogRecords

Test end-to-end from the actual logger to the captured LogRecord:

1. Create a test OpenTelemetry SDK with `InMemoryLogRecordExporter` or the corresponding testing exporter.
2. Configure `LoggerProvider` and `LogRecordProcessor`.
3. Install the appender with the test OpenTelemetry instance.
4. Emit an INFO, WARN, and ERROR log.
5. Emit a log inside an active span.
6. Emit a log with a throwable and a log with MDC.
7. Collect exported LogRecords and inspect body, severity, attributes, exception, and trace/span context.
8. Detach/reset the appender after tests so static state does not affect subsequent tests.

Example scenarios to verify:

| Case | Expectation |
|---|---|
| `logger.info("Order created")` | Correct body and INFO severity |
| `logger.warn("Retrying")` | WARN severity |
| `logger.error("Failed", exception)` | ERROR severity and appropriate exception details |
| Log inside active span | Trace ID/Span ID match the current span |
| Log outside span | No valid trace context |
| Allowlisted MDC | Only expected attributes are captured |
| One event, one appender | No duplicate records at backend |

Test exporter APIs and how `LogRecordData` is accessed may differ across SDK versions. Use testing artifacts on the same version line as the OpenTelemetry SDK and instrumentation appender. When testing appenders with static install state, always clean up in teardown so parallel tests do not pick up the wrong OpenTelemetry instance.

## Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Logs appear on console but missing in backend | Appender not installed, LoggerProvider/exporter unconfigured, or wrong OpenTelemetry instance | Check appender attachment, install call, and OTLP exporter |
| Startup logs missing | Logs emitted before appender connected to SDK | Check initialization order of logging and OpenTelemetry |
| Trace ID missing in LogRecord | Log emitted outside active span or appender does not read current Context | Check `Scope`/`Span.current` and integration version |
| Logback async loses trace correlation | `OpenTelemetryAppender` placed behind Logback `AsyncAppender` | Attach OTel appender directly and use `BatchLogRecordProcessor` |
| Log4j async loses trace correlation | Async logger not using OpenTelemetry context data injector | Configure `ContextDataInjector` before Log4j initializes |
| Console/file does not display `trace_id` | Only log appender installed, missing context-to-MDC/ThreadContext bridge | Install matching bridge module and update pattern/layout |
| Logback appender fails to load | Dependency or class incompatible with Logback/instrumentation version | Check artifact, package, and actual logging backend |
| Log4j 2 reports plugin not found | Missing appender module or wrong plugin configuration | Check dependency and plugin name for exact version |
| Log appears twice | Multiple appenders/bridges/collector pipelines exporting same event | Trace a unique message through every export path |
| MDC missing | Appender not capturing MDC or values lost on thread switch | Check capture config and MDC propagation |
| Logs contain sensitive data | Unfiltered message, MDC, or stack trace | Redact at source or Collector and reduce captured fields |
| Logs lost during Collector outage | Insufficient queue/batch/export retries or shutdown did not flush | Check processor, exporter errors, queue, and shutdown |

## Production Deployment Checklist

- Identify the actual logging backend: Logback or Log4j 2.
- Choose a compatible appender artifact and manage versions via BOM.
- Configure the appender in the right logging file and attach to needed loggers.
- Connect the appender to an OpenTelemetry instance with an active LoggerProvider and exporter.
- Ensure the appender is installed before logs need to be collected.
- Verify Resource has the right `service.name`, `service.version`, and deployment environment.
- Check SeverityText, SeverityNumber, Body, and exception attributes.
- Check Trace ID/Span ID when logs are emitted inside active spans.
- Select MDC/Marker attributes using an allowlist and control cardinality.
- Avoid duplicates across appender, Java Agent, stdout/file collector, and OTLP bridge.
- Filter DEBUG/TRACE appropriately for production load.
- Redact secrets, tokens, personal data, and sensitive payloads.
- Check Collector pipeline, exporter errors, retries, and shutdown flush.
- Write tests for INFO/WARN/ERROR, exceptions, trace correlation, MDC, and duplicates.

A Logback or Log4j appender serves as the bridge bringing application logging events into the OpenTelemetry Logs pipeline. The appender converts levels, body, attributes, and exceptions into LogRecords; the Logs SDK attaches Resource, processes through processors, and exports via OTLP. When the appender uses the right OpenTelemetry instance and logs are emitted in a Context with a span, records link directly to the active trace. Managing versions, initialization order, MDC, sensitive data, and duplicate export paths ensures logs are collected consistently in a Java/Spring Boot observability system.
