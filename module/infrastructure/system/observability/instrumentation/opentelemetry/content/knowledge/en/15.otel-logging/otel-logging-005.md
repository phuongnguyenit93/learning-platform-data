# Role of the Log Bridge API and Why Applications Continue Using Logging Frameworks

Java/Spring Boot applications typically already have a logging system before integrating OpenTelemetry. Code may use SLF4J, while Logback or Log4j2 handles level filtering, message formatting, console/file output, file rolling, and asynchronous processing. When adding OpenTelemetry, there is no need to rewrite every log statement to a new API.

The **OpenTelemetry Logs Bridge API** provides an interface for logging libraries or integrations to convert log events from existing frameworks into OpenTelemetry LogRecords. An appender, handler, or adapter receives log events, maps the required fields, and sends records through the Logs Bridge API to the OpenTelemetry SDK. Applications continue using their logging frameworks; OpenTelemetry provides the standardized data model, trace context correlation, and unified export pipeline.

## 1. Layers in a Java Logging System

Distinguish three roles that frequently appear together in an application:

| Component | Role | Example |
|---|---|---|
| Logging facade/API | API called by application code to write logs | SLF4J |
| Logging implementation/framework | Implements loggers, levels, filters, formatters, and appenders | Logback, Log4j2, JUL |
| OpenTelemetry Logs Bridge | Converts framework log events into OpenTelemetry LogRecords | Appender, Handler, or adapter integrating with the Logs Bridge API |

In Spring Boot, applications typically call loggers through SLF4J:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class OrderService {
    private static final Logger log =
        LoggerFactory.getLogger(OrderService.class);

    public void confirmOrder(String orderId) {
        log.info("Order confirmation started: orderId={}", orderId);
        // Business logic
    }
}
~~~

The log call flows through SLF4J and the configured logging implementation in the application. If Logback is the implementation, Logback creates an event and forwards it to registered appenders. An OpenTelemetry-integrated appender can receive that event and forward it into the Logs Bridge API.

Thus, business code still uses familiar loggers. OpenTelemetry integration sits at the connection layer between the framework and the telemetry pipeline.

## 2. What Does the Logs Bridge API Do?

The Logs Bridge API is the OpenTelemetry interface designed for connecting logging libraries to OpenTelemetry's Logs model. It enables integrations to convert log event details into standardized log records without coupling directly to a specific exporter.

A bridge integration typically performs these steps:

1. Receives a log event from a framework such as Logback, Log4j2, or JUL.
2. Reads timestamp, severity, message, logger name, and event metadata.
3. Maps the fields to an OpenTelemetry LogRecord.
4. Attaches trace context if there is a current span.
5. Attaches Resource and instrumentation scope managed by the OpenTelemetry SDK.
6. Sends the record to OpenTelemetry's LoggerProvider.
7. The SDK routes the record through LogRecordProcessor and exporter.

~~~mermaid
flowchart TD
    A["Application code"] --> B["SLF4J / logging API"]
    B --> C["Logback / Log4j2 / JUL"]
    C --> D["Appender / Handler / Bridge"]
    D --> E["OpenTelemetry Logs Bridge API"]
    E --> F["LoggerProvider / Logs SDK"]
    F --> G["LogRecordProcessor"]
    G --> H["OTLP LogRecordExporter"]
    H --> I["OpenTelemetry Collector"]
    I --> J["Logs backend"]
~~~

The bridge is the translation layer between two logging models. It allows framework events to enter the OpenTelemetry pipeline without forcing application code to manage OTLP, network connections, or exporter lifecycles.

Nor is the Logs Bridge API a full logging framework. It does not replace the logger system providing levels, filters, logger hierarchies, appenders, and file-writing policies for the application.

## 3. Distinguishing Logs API, Logs Bridge API, and Logs SDK

These components are related but serve different purposes:

| Component | Primary Consumer | Responsibility |
|---|---|---|
| OpenTelemetry Logs API / Bridge API | Instrumentation and especially logging library or integration authors | Provides LoggerProvider, Logger, and LogRecordBuilder to create log records; bridges use these interfaces to convert framework events |
| OpenTelemetry Logs SDK | Deployment component inside the application | Manages processors, Resource, configuration, and exporting log records |

The Logs Bridge API is the way logging libraries and integrations use the Logs API. It is not a separate SDK or a second export pipeline. In Java, a bridge integration accesses LoggerProvider via the `OpenTelemetry.getLogsBridge()` method, gets a Logger, and creates a LogRecordBuilder to emit records.

Example illustrating conversion inside a bridge:

~~~java
io.opentelemetry.api.logs.Logger otelLogger =
    openTelemetry.getLogsBridge().get("logback-bridge");

otelLogger.logRecordBuilder()
    .setBody("Order confirmation started")
    .setSeverity(Severity.INFO)
    .setSeverityText("INFO")
    .setAttribute(
        AttributeKey.stringKey("logger.name"),
        "com.example.orders.OrderService"
    )
    .emit();
~~~

This is how an integration can send records into the Logs API. Ordinary business code can continue calling SLF4J as in the previous example. The appender or adapter is responsible for converting the event to the Logs API.

An instrumentation scope name like `logback-bridge` helps identify the component creating the record. In real implementations, scope name and metadata should reflect the integration and its version.

## 4. Why Do Applications Continue Using Logging Frameworks?

Logging frameworks solve many operational concerns that a telemetry API does not aim to replace.

### 4.1. Keeping familiar APIs in code

Libraries and services already using SLF4J, Log4j2, or JUL can keep logging as they currently do. There is no need to modify large numbers of log statements or couple every module to the OpenTelemetry SDK.

Example:

~~~java
log.debug("Loading order {}", orderId);
log.info("Order accepted: {}", orderId);
log.warn("Retrying inventory request: attempt={}", attempt);
log.error("Order processing failed", exception);
~~~

Code still uses parameterized logging, per-class loggers, and exception overloads supported by the framework.

### 4.2. Preserving existing logging configuration

Logging frameworks manage settings such as:

- Logger hierarchy and per-package levels.
- Filters by level, marker, or condition.
- Pattern layouts and structured layouts.
- Console appenders, file appenders, and rolling policies.
- Async appenders and queues.
- MDC and per-thread metadata.
- Environment-specific configurations.

If all code moved to a new telemetry API, the application might have to rebuild these mechanisms itself. Using a bridge leverages the logging system already in place.

### 4.3. Decoupling business logic from telemetry infrastructure

Business code simply records what happened. The integration decides how the log event is converted into a LogRecord and where it is sent.

This makes it possible to:

- Swap exporters without editing business code.
- Switch backends through the Collector.
- Standardize logs across services using different frameworks.
- Manage pipelines centrally by deployment environment.
- Retain local logging when console or file output is needed.

### 4.4. Supporting third-party libraries

An application can use many Java libraries. Each library may log through SLF4J, JUL, or another logging API. When an appropriate bridge is present, logs from these libraries can also enter the OpenTelemetry pipeline without modifying library source code.

Capture capability depends on the framework, bridge, and integration version in use. Verify clearly which loggers are connected and which still write only to local appenders.

## 5. Mapping Log Events to OpenTelemetry LogRecords

OpenTelemetry LogRecord has a standardized data model to represent logs. The bridge converts corresponding fields from the framework event into record fields.

| OpenTelemetry Field | Common Data Source | Meaning |
|---|---|---|
| Timestamp | Event timestamp | When the event occurred |
| ObservedTimestamp | Time the bridge or SDK observed the record | When the system ingested the log |
| SeverityText | Framework's original level | Level name such as INFO, WARN, ERROR |
| SeverityNumber | Normalized level | Severity level per OpenTelemetry |
| Body | Message or structured message | Primary content of the log |
| Attributes | Logger name, marker, MDC, and selected metadata | Structured information for filtering and querying |
| TraceId / SpanId | Current OpenTelemetry Context | Links the log to trace and span |
| Resource | Configuration identifying service/process | Telemetry emitting source |
| InstrumentationScope | Metadata of the bridge/integration | Component emitting the log record |

A bridge does not necessarily forward all framework metadata. Mapping should follow clear rules to avoid overly large records, high cardinality, or leaking sensitive information.

## 6. Mapping Severity from Frameworks

Logging frameworks typically have levels like TRACE, DEBUG, INFO, WARN, and ERROR. OpenTelemetry standardizes severity using SeverityNumber and can retain the original level name in SeverityText.

Conceptual mapping example:

| Framework level | OpenTelemetry SeverityText | SeverityNumber |
|---|---|---:|
| TRACE | TRACE | 1–4 |
| DEBUG | DEBUG | 5–8 |
| INFO | INFO | 9–12 |
| WARN | WARN | 13–16 |
| ERROR | ERROR | 17–20 |
| FATAL | FATAL | 21–24 |

Each severity group has a numeric range to express finer levels of detail. The bridge must map appropriately to the framework's actual level. Do not merely convert the level name to a string and omit SeverityNumber if you want backends to process and filter severities consistently.

Frameworks may have custom levels or different representations. For custom levels, define an explicit mapping rather than arbitrarily assigning an unstandardized numeric value.

## 7. Trace Context Links Logs with Traces

A key advantage of bringing logs into OpenTelemetry is the ability to add trace ID and span ID.

Suppose an HTTP request is processed inside a SERVER span. When the application logs within that span's scope, the bridge can read the current context and attach linking information to the LogRecord.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["SERVER span"]
    B --> C["OrderService"]
    C --> D["log.info(...)"]
    D --> E["LogRecord"]
    B --> F["TraceId + SpanId"]
    F --> E
    E --> G["Collector / Logs backend"]
    B --> H["Trace backend"]
    G --> I["Open log by trace ID"]
    H --> I
~~~

When the backend supports correlation, operators can:

- Find logs emitted within a trace.
- Open the corresponding span from a log record.
- View logs by service, route, or severity.
- Compare exceptions in logs with span status.
- Follow the same request across multiple services.

Trace context must be active at the exact time the log is written. If a task runs on another thread without context propagation, logs may lack trace ID/span ID or link to an incorrect context.

Do not generate a trace ID by taking a request ID and assigning it to the TraceId field. Trace ID must come from a valid OpenTelemetry SpanContext.

## 8. MDC and Structured Logging

In Java, SLF4J MDC or similar mechanisms are commonly used to attach execution-flow metadata, such as tenant, order ID, or request correlation ID.

A bridge can map selected MDC entries into LogRecord attributes if supported and configured in the integration. However, do not assume every MDC key is safe or needs exporting.

Logging example:

~~~java
try {
    MDC.put("order.id", orderId);
    MDC.put("app.operation", "confirm");

    log.info("Confirming order");
} finally {
    MDC.remove("order.id");
    MDC.remove("app.operation");
}
~~~

If the bridge converts MDC into attributes, the LogRecord can carry keys like `order.id` and `app.operation`. Define an allowlist of necessary keys.

Notes:

- MDC can be thread-bound; when handing tasks to an executor, proper propagation and cleanup are needed.
- OpenTelemetry Context and MDC are two different mechanisms.
- Do not put access tokens, session cookies, passwords, or sensitive personal data into MDC.
- Avoid MDC keys with nearly unique values if they increase cardinality or log size.
- Use structured logging to preserve typed fields with clear semantics instead of just concatenating strings.

If the bridge automatically attaches trace ID/span ID, there is no need to write them manually via MDC unless there is a specific compatibility requirement. Two mechanisms adding the same field can create duplicate data or inconsistent mappings.

## 9. Logs SDK Pipeline and OTLP Exporter

After the bridge sends a LogRecord into the OpenTelemetry Logs API, the Logs SDK manages processing and exporting.

A typical pipeline:

1. Logging framework emits an event.
2. Bridge converts the event into a LogRecord.
3. LoggerProvider receives the record.
4. LogRecordProcessor processes the record.
5. LogRecordExporter sends the record over OTLP.
6. OpenTelemetry Collector receives and forwards to the backend.

Conceptual SDK configuration example:

~~~java
LogRecordExporter logExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkLoggerProvider loggerProvider =
    SdkLoggerProvider.builder()
        .addLogRecordProcessor(
            BatchLogRecordProcessor.builder(logExporter).build()
        )
        .setResource(resource)
        .build();

OpenTelemetrySdk openTelemetry =
    OpenTelemetrySdk.builder()
        .setLoggerProvider(loggerProvider)
        .build();
~~~

This example shows the Logs SDK side. The bridge integration must be configured to use the Logs Bridge API of the same OpenTelemetry instance. In a complete application, exporter, provider, Resource, and lifecycle should be centrally managed.

`BatchLogRecordProcessor` batches multiple records before exporting, reducing request overhead. When the application stops, close the provider per lifecycle to flush buffered data and release resources.

## 10. Integration in Spring Boot

Spring Boot typically uses SLF4J as the logging facade and Logback as the default implementation unless the application replaces the logging provider.

A common integration approach is:

- The application continues calling SLF4J.
- Logback or Log4j2 creates a logging event.
- The OpenTelemetry appender/bridge receives the event.
- The Logs Bridge API converts the event into a LogRecord.
- The Logs SDK exports the record via OTLP to the Collector.

Actual configuration depends on whether the application uses the Java Agent, the OpenTelemetry starter, or manual SDK management. These options may provide different ways of registering appenders or handlers.

Example logger in a service without depending on OpenTelemetry:

~~~java
@Service
public class PaymentService {
    private static final Logger log =
        LoggerFactory.getLogger(PaymentService.class);

    public void authorize(String paymentId) {
        log.info("Payment authorization started");
        // Call payment provider
    }
}
~~~

When integrated with a bridge, events flow through the OpenTelemetry pipeline per the logging configuration. Business code still uses SLF4J.

Do not create another independent LoggerProvider if the Java Agent or starter already owns the Logs SDK. Multiple providers can lead to multiple pipelines, mismatched Resources, or logs being exported down multiple paths.

## 11. Choosing a Bridge and Configuration by Logging Implementation

Each logging implementation has its own extension mechanism:

| Framework | Common Integration Point | What to Check |
|---|---|---|
| Logback | Appender | Level, layout, MDC mapping, and async behavior |
| Log4j2 | Appender | Logger configuration, filters, context data, and plugin version |
| JUL | Handler | Logger hierarchy, parent handlers, and level mapping |
| SLF4J | Facade | Actual binding/provider and underlying implementation |

SLF4J is a facade, not where logs are stored or exported. To forward logs through a bridge, identify the actual implementation behind SLF4J and the appropriate attachment point for the appender.

Do not configure multiple bridges simultaneously for the same event if they export into the same pipeline. If an application has both Logback and JUL, clarify which bridge receives each log source and check forwarding between frameworks to avoid duplication.

## 12. Avoiding Sending Logs Twice

An application can output logs through multiple paths:

- Framework appenders sending logs to console or file.
- OpenTelemetry appenders sending logs over OTLP.
- The Collector reading log files with a file receiver.
- The Java Agent or another integration also bridging the same log event.

If the same log event is both bridged via OTLP and read again by the Collector from a file, the backend may receive two identical records.

~~~mermaid
flowchart TD
    A["SLF4J / Logback event"] --> B["Console appender"]
    A --> C["OpenTelemetry appender"]
    C --> D["OTLP exporter"]
    D --> E["Collector"]
    B --> F["stdout / container log"]
    F --> G["File or container log receiver"]
    G --> E
~~~

In the diagram, the same event travels down two branches and can reach the Collector twice if both branches are enabled. Choose one primary export path or implement appropriate identification and deduplication.

Checkpoints:

- Which appender is exporting directly over OTLP?
- Is the Collector simultaneously tailing a file or stdout containing the same logs?
- Does the Java Agent automatically bridge the logging framework?
- Is there a custom appender forwarding events back to a parent logger?
- Is there an additivity setting causing events to traverse an appender multiple times?

Do not turn off console/file logging mechanically. Local outputs may still be needed for operations; avoid having the same event ingested twice unintentionally.

## 13. Data Filtering, Security, and Log Size

Logs often contain free-form data, exception messages, and metadata generated by the application or libraries. Bringing logs into OpenTelemetry does not automatically make the data safer.

Before exporting, ensure you:

- Do not log passwords, tokens, private keys, or session cookies.
- Mask personal and payment data according to policy.
- Allowlist MDC keys and structured attributes to be exported.
- Limit overly large stack traces or messages when unnecessary.
- Control log levels in production.
- Avoid putting entire request/response bodies into logs.
- Check filters in both the framework and the Collector to know where data is dropped.

If a bridge passes messages and MDC verbatim into a LogRecord, sensitive data inside events can be sent to the Collector and backend. Configuring filters at the appender or logging layer prevents data from entering the pipeline from the start.

Limiting the count or length of LogRecord attributes does not replace redaction. A truncated token can still be a secret.

## 14. Async Logging and Context Propagation

Logging frameworks can use async appenders to offload log events to a separate processing thread. When doing so, verify whether the bridge preserves the timestamp, MDC, and trace context from the time the log event was created.

Common issues:

- MDC is not copied to the worker thread.
- The bridge reads current context too late, after the request scope has ended.
- Async queue fills up and drops logs.
- Appender closes before the queue is flushed.
- Exceptions in the appender are not reported back to the application.

The bridge should capture context information at the appropriate event boundary and not rely on a thread-local that may change after event creation. Exact behavior depends on the integration and logging framework version.

If using the OpenTelemetry Java Agent, check its context capture support for the enabled logging integration. If building a custom appender, capture required metadata upon receiving the event and manage queues/shutdown cleanly.

## 15. When to Use the OpenTelemetry Logs API Directly?

A specialized integration or instrumentation can use the Logs API to emit structured telemetry records without going through a logging framework. For ordinary business logs, continue using the application's logging facade/framework.

Example:

~~~java
io.opentelemetry.api.logs.Logger otelLogger =
    openTelemetry.getLogsBridge().get("com.example.payment.instrumentation");

otelLogger.logRecordBuilder()
    .setSeverity(Severity.WARN)
    .setSeverityText("WARN")
    .setBody("Payment provider returned a retryable response")
    .setAttribute(
        AttributeKey.stringKey("payment.provider"),
        "gateway-a"
    )
    .setAttribute(
        AttributeKey.stringKey("error.type"),
        "RATE_LIMITED"
    )
    .emit();
~~~

This approach is useful when writing a bridge or instrumentation that needs to emit records with structured attributes and clear semantics. However, it does not automatically provide a full logger system such as logger hierarchies, file rolling, pattern layouts, or async appenders.

Do not replace every SLF4J call with the Logs API just to send logs to OpenTelemetry. Use the logging framework for regular logging and the Logs API when there is a need to emit telemetry-native log records or build a bridge.

## 16. Common Pitfalls When Integrating the Log Bridge

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Logs appear on console but do not reach Collector | Bridge/appender not registered or exporter not working | Check implementation, appender, and OTLP pipeline |
| Logs reach backend but lack trace ID | Logs written outside span scope or context not propagated | Check current span and async context propagation |
| Same log appears twice | OTLP bridge and file/stdout receiver both ingest event | Check all log paths and appender additivity |
| MDC attributes missing | Bridge does not support it or mapping not configured | Check integration and MDC allowlist |
| Incorrect severity | Wrong mapping from framework level to SeverityNumber | Check mapping and custom levels |
| Log record too large | Message, exception, or MDC contains large data | Filter and limit at the logging layer |
| Logs lost on shutdown | Async queue or processor not flushed | Close appender/provider in proper lifecycle order |
| Library logs not collected | Library uses another framework lacking a bridge | Identify logger implementation and add compatible integration |
| Inconsistent Resource | Multiple LoggerProviders or SDK instances | Use a single centrally managed provider |

When diagnosing, trace the path from logger to backend: framework event, bridge/appender, LoggerProvider, processor, exporter, Collector, and backend. This identifies at which step logs are being dropped.

## 17. Logs Bridge API Implementation Checklist

- [ ] Identified the actual logging facade and implementation of the application.
- [ ] Application continues using an appropriate logging framework such as SLF4J, Logback, or Log4j2.
- [ ] Selected a bridge/appender/handler compatible with the framework and version.
- [ ] Bridge converts log events into OpenTelemetry LogRecords.
- [ ] SeverityText and SeverityNumber are mapped accurately.
- [ ] Body, timestamp, attributes, and instrumentation scope are clearly defined.
- [ ] TraceId and SpanId are populated when the current context is valid.
- [ ] MDC mapping uses an allowlist and contains no secrets.
- [ ] Logs SDK, processor, and OTLP exporter are managed per application lifecycle.
- [ ] No second LoggerProvider is created when the Agent/starter already owns the SDK.
- [ ] Same event is not exported across multiple paths unintentionally.
- [ ] Async logging preserves context and flushes queues on shutdown.
- [ ] Tested logs from both application code and third-party libraries.
- [ ] Collector receives logs and backend can query by service, severity, and trace ID.

## 18. Conclusion

The Logs Bridge API connects existing logging frameworks with OpenTelemetry's Logs model. An appender, handler, or adapter converts log events into LogRecords, enriches them with appropriate metadata, and feeds records into the Logs SDK for processing and export over OTLP to the Collector.

Java/Spring Boot applications still have clear reasons to use SLF4J, Logback, Log4j2, or JUL: they provide logging APIs, levels, filters, formatters, appenders, MDC, and operational mechanisms already integrated into the Java ecosystem. OpenTelemetry adds a standardized data model, Resource, trace correlation, and a cross-service export pipeline. By selecting the right bridge, managing one clear export path, and controlling context as well as sensitive data, both systems can work together without forcing business code to change how it logs.
