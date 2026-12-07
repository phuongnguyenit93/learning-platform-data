# LoggerProvider and SdkLoggerProvider in the Integration Flow

In OpenTelemetry Logs, `LoggerProvider` is the API entry point for application code to create loggers by instrumentation scope, while `SdkLoggerProvider` is the SDK implementation that manages how log records are processed and exported. The two play different roles but follow one another in the same pipeline: the application obtains a Logger from the provider, creates a LogRecord, and the SDK sends the record through processors and exporters to the OpenTelemetry Collector.

In a Java/Spring Boot application, it is important to distinguish emitting logs directly through the OpenTelemetry Logs API from forwarding logs from SLF4J, Logback, or Log4j via a bridge/appender. Simply initializing `SdkLoggerProvider` does not automatically turn every framework `logger.info()` call into an OpenTelemetry LogRecord. For framework logs to enter the pipeline, a compatible integration or proper appender/bridge configuration is required.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, OpenTelemetry Logging chapter. It explains the roles of `LoggerProvider` and `SdkLoggerProvider`, configuring Resource, LogRecordProcessor, OTLP exporter, correlating logs with trace context, and managing lifecycle in Spring Boot.

## 1. Position of LoggerProvider in the Pipeline

OpenTelemetry Logs separates the API used by applications from the SDK components performing processing. `LoggerProvider` provides a Logger by instrumentation scope name. The Logger creates a LogRecordBuilder for the application to describe a log event. When the record is emitted, `SdkLoggerProvider` feeds the record into registered processors.

~~~mermaid
flowchart TD
    A["Java / Spring Boot code"] --> B["LoggerProvider"]
    B --> C["Logger"]
    C --> D["LogRecordBuilder"]
    D --> E["SdkLoggerProvider"]
    E --> F["LogRecordProcessor"]
    F --> G["OTLP LogRecordExporter"]
    G --> H["OpenTelemetry Collector"]
    H --> I["Log backend"]
~~~

Main components:

| Component | Role |
|---|---|
| `LoggerProvider` | API factory providing Loggers by instrumentation scope |
| `Logger` | Creates log records for an instrumentation component |
| `LogRecordBuilder` | Sets body, severity, attributes, and Context for the record |
| `SdkLoggerProvider` | SDK implementation holding Resource and processor list |
| `LogRecordProcessor` | Processes records when emitted or when batches are flushed |
| `LogRecordExporter` | Converts records to target format/export protocol, e.g., OTLP |
| OpenTelemetry Collector | Receives, processes, routes, and exports logs to backend |

`LoggerProvider` is neither a Logback appender nor an SLF4J logger. It is an OpenTelemetry Logs API abstraction. Integration with a logging framework is a separate connecting layer.

## 2. LoggerProvider: The API Applications Use

`LoggerProvider` is the abstraction used to obtain a Logger. Business code typically only needs to know this API, without depending directly on the `SdkLoggerProvider` implementation.

Example obtaining a Logger from an OpenTelemetry instance:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.LoggerProvider;

public class OrderAudit {
    private final Logger logger;

    public OrderAudit(OpenTelemetry openTelemetry) {
        LoggerProvider loggerProvider = openTelemetry.getLogsBridge();
        this.logger = loggerProvider.get("com.example.orders");
    }
}
~~~

The string `com.example.orders` is the instrumentation scope name. It describes the library or component generating telemetry, helping the backend distinguish logs coming from different parts of the application. Use a stable name based on package or component; do not put request IDs, user IDs, or dynamic values into the scope name.

### 2.1 Logger and instrumentation scope

A Logger obtained from the provider is tied to an instrumentation scope. Depending on the API/SDK, scope can include name, version, and instrumentation metadata. It differs from Resource:

- Resource describes the service/process emitting telemetry, e.g., `service.name=orders-api`.
- Instrumentation scope describes the component creating the log record, e.g., `com.example.orders`.
- Log attributes describe the specific event, e.g., `order.status=accepted`.

Do not put pod names or requests into instrumentation scope. Information that varies per deployment or request belongs in Resource or log attributes according to semantics.

### 2.2 Reusing a Logger

Obtain a Logger once during service initialization and reuse it across many log emissions. There is no need to create a new LoggerProvider or SdkLoggerProvider per request.

~~~java
public class PaymentService {
    private final Logger logger;

    public PaymentService(OpenTelemetry openTelemetry) {
        this.logger = openTelemetry.getLogsBridge()
            .get("com.example.payment");
    }

    public void authorize(String paymentMethod) {
        // Emitting LogRecord is shown in a later section.
    }
}
~~~

Keeping scope names stable helps group logs by component and avoids creating unnecessary scopes.

## 3. SdkLoggerProvider: The SDK Implementation

`SdkLoggerProvider` implements the LoggerProvider API and manages the log pipeline within the SDK. It is typically configured once for the entire application before the application begins emitting logs.

Important configurations:

- Resource describing the service/process emitting logs.
- LogRecordProcessor determining how records are processed.
- Exporter used by the processor to send records out.
- Shutdown/close ensuring processors flush pending data and release resources according to implementation capabilities.

Example initializing the provider with a Resource and batch processor:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import io.opentelemetry.sdk.resources.Resource;

Resource serviceResource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "orders-api",
        AttributeKey.stringKey("service.version"), "1.4.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    ))
);

OtlpGrpcLogRecordExporter exporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

BatchLogRecordProcessor processor =
    BatchLogRecordProcessor.builder(exporter)
        .build();

SdkLoggerProvider loggerProvider =
    SdkLoggerProvider.builder()
        .setResource(serviceResource)
        .addLogRecordProcessor(processor)
        .build();
~~~

The example uses OTLP gRPC. The endpoint must point to the OTLP gRPC address and port exposed by the Collector in your deployment environment. If using OTLP/HTTP, choose the corresponding exporter and endpoint.

### 3.1 Resource attached to log records

The Resource configured on the provider describes the emitting source for log records. Common attributes include:

| Resource attribute | Example | Meaning |
|---|---|---|
| `service.name` | `orders-api` | Logical name of the service |
| `service.version` | `1.4.0` | Application version |
| `deployment.environment.name` | `production` | Deployment environment |
| `service.namespace` | `commerce` | Service group/domain |
| `service.instance.id` | Pod UID or UUID | Distinguishes instances |

The same service should use a consistent service identity across traces, metrics, and logs. If each provider uses a different Resource, the backend may display the three signals as if they came from different services.

### 3.2 Attaching the provider to OpenTelemetrySdk

Applications typically use one shared OpenTelemetry SDK instance for traces, metrics, and logs. LoggerProvider is registered in the SDK via its builder:

~~~java
OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .build();
~~~

In the example, `tracerProvider` and `meterProvider` represent the providers configured for tracing and metrics. Registering `loggerProvider` makes the Logs API accessible through the same OpenTelemetry instance the application uses.

If the application uses a global instance, register it only once during startup. In Spring Boot, prefer dependency injection to manage lifecycle and avoid multiple components competing to register the global SDK.

## 4. Creating a LogRecord Using the Logs API

Once you have a Logger, create a LogRecordBuilder, set its fields, and call `emit()`.

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.context.Context;

Logger logger = openTelemetry.getLogsBridge()
    .get("com.example.orders");

logger.logRecordBuilder()
    .setSeverity(Severity.INFO)
    .setSeverityText("INFO")
    .setBody("Order accepted")
    .setContext(Context.current())
    .setAttribute(
        AttributeKey.stringKey("order.status"),
        "accepted"
    )
    .setAttribute(
        AttributeKey.stringKey("order.channel"),
        "web"
    )
    .emit();
~~~

Important fields:

| Field | Purpose |
|---|---|
| Timestamp | When the event occurred |
| Observed timestamp | When the system observed/received the record |
| Severity | Severity level on the OpenTelemetry severity scale |
| Severity text | Original log level label such as INFO, WARN, ERROR |
| Body | Primary content of the log |
| Attributes | Structured properties of the event |
| Resource | Service/process emitting the log |
| Instrumentation scope | Component creating the record |
| Trace context | Trace ID, Span ID, and trace flags when a valid Context exists |

Do not concatenate all metadata into a single body string. Use typed attributes so the backend can filter and query. Only include necessary information in records; avoid tokens, passwords, personal data, or sensitive payloads.

### 4.1 Severity and body

Severity helps the backend categorize logs by importance. Use a severity matching the event's meaning:

- TRACE/DEBUG: detailed diagnostic information, usually controlled in production environments.
- INFO: normal operational events of value.
- WARN: unusual situation where the system can still continue.
- ERROR: failed operation or condition requiring handling.
- FATAL: critical error preventing the component from continuing, if application conventions use this level.

Do not elevate every expected business error to ERROR. For example, a user entering invalid input may be a normal business outcome depending on the system. Severity should reflect operational impact.

### 4.2 Structured attributes

Example recording an outcome code and operation type:

~~~java
logger.logRecordBuilder()
    .setSeverity(Severity.INFO)
    .setBody("Payment authorization completed")
    .setContext(Context.current())
    .setAttribute(
        AttributeKey.stringKey("payment.operation"),
        "authorize"
    )
    .setAttribute(
        AttributeKey.stringKey("payment.result"),
        "approved"
    )
    .emit();
~~~

Use stable keys and meaningful values. Do not create dynamic keys based on order ID or request ID. High-cardinality values can make indexing hard for the backend and increase storage costs.

## 5. Correlating Log Records with Trace Context

A major advantage of OpenTelemetry Logs is correlating log records with the current trace. When a record is created with a Context that has a valid span, the SDK can attach Trace ID, Span ID, and trace flags to the log record.

~~~mermaid
sequenceDiagram
    participant HTTP as HTTP Server
    participant S as OrderService
    participant L as LoggerProvider
    participant SDK as SdkLoggerProvider
    participant C as Collector
    HTTP->>S: Request with active server span
    S->>L: Create LogRecordBuilder
    L->>L: Attach Context.current()
    L->>SDK: emit()
    SDK->>C: OTLP LogRecord
    Note over SDK,C: Log includes Trace ID and Span ID
~~~

Example inside a service:

~~~java
Span span = tracer.spanBuilder("orders.create").startSpan();

try (Scope scope = span.makeCurrent()) {
    try {
        logger.logRecordBuilder()
            .setSeverity(Severity.INFO)
            .setBody("Creating order")
            .setContext(Context.current())
            .setAttribute(
                AttributeKey.stringKey("order.operation"),
                "create"
            )
            .emit();

        orderRepository.save(order);
    } catch (RuntimeException error) {
        logger.logRecordBuilder()
            .setSeverity(Severity.ERROR)
            .setBody("Order creation failed")
            .setContext(Context.current())
            .setAttribute(
                AttributeKey.stringKey("error.type"),
                error.getClass().getSimpleName()
            )
            .emit();

        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    }
} finally {
    span.end();
}
~~~

In an application with HTTP server instrumentation, an active server span is usually already present. Using the current Context links the log to that span; there is no need to create a manual span just so logs have a Trace ID.

If there is no valid span, logs can still be emitted normally without trace correlation. Do not fabricate Trace ID or Span ID to fill gaps.

### 5.1 Trace correlation differs from MDC

SLF4J/Logback MDC is a mechanism for storing diagnostic values in the logging framework's execution context. An OpenTelemetry LogRecord has trace context fields in its own data model.

An integration can put Trace ID and Span ID into MDC to display in text log patterns. Adding IDs to MDC does not automatically prove that logs are being exported as OTLP LogRecords. Check both paths:

- Text logs have Trace ID/Span ID fields in the pattern.
- The log backend receives records with trace context and can navigate to the corresponding trace.

## 6. LogRecordProcessor: Processing Records After Emission

`SdkLoggerProvider` uses LogRecordProcessor to process records. A processor receives records from the SDK and decides how to forward, batch, or flush them to the exporter.

Two common choices:

| Processor | How It Works | Best Suited For |
|---|---|---|
| SimpleLogRecordProcessor | Forwards each record immediately to the exporter on the processor's synchronous path | Testing or simple diagnostics |
| BatchLogRecordProcessor | Buffers records and exports in batches/on schedule or upon reaching thresholds | Production applications needing reduced per-record export overhead |

A batch processor reduces the number of exporter calls at the cost of a small delay before records appear in the backend. Configure batch size, queue size, export timeout, and schedule delay according to actual load if those parameters are supported in your SDK version.

### 6.1 Processing flow of BatchLogRecordProcessor

~~~mermaid
flowchart TD
    A["LogRecordBuilder.emit()"] --> B["SdkLoggerProvider"]
    B --> C["BatchLogRecordProcessor"]
    C --> D["Queue"]
    D --> E["Batch / flush"]
    E --> F["OTLP exporter"]
    F --> G["Collector"]
~~~

The queue has a fixed capacity. When the application emits logs faster than the export rate, the queue can fill up and some records may be dropped. Therefore, monitor export errors, queue utilization, and dropped records using the internal telemetry capabilities of the SDK/Collector.

### 6.2 Simple and Batch in different environments

Simple processor is helpful in unit tests or small programs because records can be observed immediately. However, exporting synchronously for every log record can increase business thread latency and generate many small requests.

Batch processor is usually suited for production. On shutdown, the provider should be closed to flush pending batches. Do not exit the JVM immediately after sending the last log without giving the SDK a chance to shut down cleanly.

## 7. LogRecordExporter and OTLP

An exporter transfers log records from the SDK to the target protocol. With OTLP, applications can send logs to the OpenTelemetry Collector over gRPC or HTTP.

gRPC exporter example:

~~~java
OtlpGrpcLogRecordExporter exporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

BatchLogRecordProcessor processor =
    BatchLogRecordProcessor.builder(exporter)
        .build();
~~~

The endpoint must match the Collector's listener. gRPC and HTTP ports are typically different; do not use an HTTP port with a gRPC exporter or vice versa. In production, configure appropriate TLS, authentication, and network policies.

### 7.1 Separating endpoints by signal

OpenTelemetry supports both shared endpoints and per-signal endpoints. If configuring via environment variables, verify exact variable names and precedence for your exporter version. When configuring directly via builder, specify the endpoint for the logs exporter explicitly.

Do not assume that trace endpoint configuration automatically applies to logs if the application creates exporters separately. Check each signal's configuration.

### 7.2 Collector receiving logs

A minimal Collector pipeline includes an OTLP receiver, batch processor, and appropriate exporter:

~~~yaml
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
  debug:
    verbosity: basic

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

The example uses the debug exporter for verification in a development environment. Production needs an exporter to a log backend, endpoint protection, and retention controls. The Collector can apply processors to filter, transform, detect resources, or route before exporting.

## 8. Integrating Logs from SLF4J, Logback, and Log4j

Many Java applications do not call the OpenTelemetry Logs API directly. Application code uses a facade like SLF4J, while the actual backend may be Logback or Log4j2.

For framework logs to enter the OpenTelemetry Logs pipeline, a corresponding integration is needed, such as an appender or bridge compatible with your logging backend and OpenTelemetry version.

~~~mermaid
flowchart TD
    A["SLF4J API"] --> B["Logback / Log4j2"]
    B --> C["OpenTelemetry appender / bridge"]
    C --> D["LoggerProvider"]
    D --> E["SdkLoggerProvider"]
    E --> F["Processor + OTLP exporter"]
    F --> G["Collector"]
~~~

Distinguish three steps:

1. Logging framework creates a log event.
2. Appender/bridge converts the event into an OpenTelemetry LogRecord.
3. SdkLoggerProvider processes and exports the record.

Without step 2, creating an SdkLoggerProvider does not automatically capture logs from the framework.

### 8.1 Avoiding duplicate log exports

A log event can be sent twice if it simultaneously passes through a direct OTLP appender, an OpenTelemetry appender, and another pipeline. When configuring, define a single export path for each log category or filter/tag appenders to prevent duplicates.

If the Java agent already installs logging instrumentation or an appender, inspect the agent configuration before adding a manual integration. Two mechanisms capturing the same log event can create duplicate records.

### 8.2 Text logs and OTLP logs

You can continue writing text logs to console or file for local operational needs while also sending OpenTelemetry LogRecords to the Collector. However, both outputs should share consistent policies for severity, timestamps, trace correlation, and sensitive data.

Do not assume every line in a log file has a copy in the OTLP backend. Verify appender configuration and check received data at the Collector.

## 9. Managing SdkLoggerProvider in Spring Boot

The provider should be created once when the application starts and closed when the Spring context stops. Do not create a new provider or processor for each request.

Example configuring an OpenTelemetrySdk bean with a logger provider:

~~~java
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import io.opentelemetry.sdk.resources.Resource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenTelemetryLogsConfiguration {

    @Bean(destroyMethod = "close")
    OpenTelemetrySdk openTelemetrySdk(Resource serviceResource) {
        OtlpGrpcLogRecordExporter exporter =
            OtlpGrpcLogRecordExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .build();

        BatchLogRecordProcessor processor =
            BatchLogRecordProcessor.builder(exporter)
                .build();

        SdkLoggerProvider loggerProvider =
            SdkLoggerProvider.builder()
                .setResource(serviceResource)
                .addLogRecordProcessor(processor)
                .build();

        return OpenTelemetrySdk.builder()
            .setLoggerProvider(loggerProvider)
            .build();
    }

}
~~~

This condensed example focuses on logs. The `OpenTelemetrySdk` bean also implements the `OpenTelemetry` abstraction, so services can inject this bean directly via the `OpenTelemetry` type without declaring an additional alias bean. In a complete application, the same OpenTelemetrySdk instance should also be configured with TracerProvider, MeterProvider, and appropriate propagators if the application manages those signals itself. If the Java agent already owns the global SDK, do not create an additional standalone SDK in the Spring context.

Spring invokes `close()` on OpenTelemetrySdk when the context stops. The SDK shuts down the providers and processors attached to it. Do not register the same SdkLoggerProvider in multiple beans with independent close lifecycles.

### 9.1 Injecting LoggerProvider into a service

A service can accept the OpenTelemetry abstraction and obtain a Logger by scope:

~~~java
@Service
public class OrderLogService {
    private final Logger logger;

    public OrderLogService(OpenTelemetry openTelemetry) {
        this.logger = openTelemetry.getLogsBridge()
            .get("com.example.orders");
    }

    public void accepted(String channel) {
        logger.logRecordBuilder()
            .setSeverity(Severity.INFO)
            .setBody("Order accepted")
            .setContext(Context.current())
            .setAttribute(
                AttributeKey.stringKey("order.channel"),
                channel
            )
            .emit();
    }
}
~~~

Injecting the abstraction keeps the service decoupled from SdkLoggerProvider directly. When swapping exporters or processors, business code does not need to change.

## 10. Dependencies and Version Alignment

To use the Logs API, SDK, and OTLP exporter, a Maven project typically needs the corresponding artifacts. Manage versions with the OpenTelemetry BOM so API, SDK, and exporter stay on the same version line.

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>${otel.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
~~~

If using a Java agent or logging framework appender, add the integration matching your selected backend and version. Artifacts, packages, and appender configuration syntax can change across instrumentation lines; consult documentation for the exact version rather than copying configuration from a different version.

Do not add separate individual versions for Logs API, SDK, and exporter when the BOM already manages them. Version conflicts can cause class linkage errors or missing methods at startup.

## 11. Testing and Verifying the Logs Pipeline

You can test using an in-memory exporter or the testing exporter in the OpenTelemetry SDK testing artifact. The goal is to confirm records are emitted with the right Resource, severity, body, attributes, and trace context.

Scenarios to verify:

- Logger is obtained from the right instrumentation scope.
- Record has the expected body, severity, and attributes.
- Resource has the right `service.name` and `service.version`.
- When a span is active, the record carries the corresponding Trace ID/Span ID.
- When no span is active, the record is still emitted without fabricating trace context.
- Batch processor flushes on shutdown.
- Application exceptions do not break provider cleanup/lifecycle.
- Framework appenders do not send duplicate records.
- The Collector receives logs via the right OTLP protocol and endpoint.

### 11.1 Verifying trace correlation

A practical workflow:

1. Send a request to a Spring Boot endpoint managed by tracing instrumentation.
2. Inside the service, emit a LogRecord with `Context.current()`.
3. Inspect the log record in the backend and check Trace ID/Span ID.
4. Open the corresponding trace and confirm the log belongs to the right span or trace.
5. Make a request without span context to verify logs do not carry fake IDs.
6. Check framework logs through the appender separately if the application uses SLF4J/Logback.

If logs appear in the console but not in the OTLP backend, check the bridge/appender, processor, exporter, and Collector. If logs appear in the backend but are not linked to traces, check the Context attached when emitting and whether a span is active.

## 12. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| SLF4J logs not seen in OTLP | Bridge/appender not configured | Check logging backend integration |
| Logs API emits but Collector does not receive | Wrong exporter endpoint or protocol | Check gRPC/HTTP port and Collector receiver |
| Logs sent twice | Multiple appenders/agents exporting the same event | Define one export path per event |
| Logs missing Resource | Provider has no Resource set or uses a different provider | Attach the same service Resource to SdkLoggerProvider |
| Logs missing Trace ID | Context has no span or was not attached to the record | Check `Span.current()` and `setContext(Context.current())` |
| Logger scope has strange values | Dynamic names used when obtaining Logger | Use stable instrumentation scope names |
| Logs appear slowly | Batch processor hasn't flushed or long schedule delay | Check batch config and shutdown |
| Logs lost on application stop | SDK did not shut down cleanly | Close OpenTelemetrySdk/provider in lifecycle |
| Backend receives body but cannot filter properties | Data concatenated into body string | Use typed log attributes |
| Logs contain sensitive data | Payload/tokens logged directly | Remove or mask data before emitting |

## 13. Workflow for Integrating LoggerProvider in an Application

When bringing OpenTelemetry Logs into Java/Spring Boot:

1. Choose how logs are emitted: direct Logs API or logging framework bridge/appender.
2. Choose a stable instrumentation scope name for each component.
3. Create a Resource shared with traces and metrics.
4. Configure an OTLP LogRecordExporter pointing to the Collector.
5. Choose `BatchLogRecordProcessor` for production or `SimpleLogRecordProcessor` for controlled testing/diagnostics.
6. Create `SdkLoggerProvider` and attach the processor.
7. Register `LoggerProvider` in `OpenTelemetrySdk`.
8. Inject `OpenTelemetry`/`LoggerProvider` into services and reuse `Logger`.
9. Attach `Context.current()` when trace correlation is needed.
10. Configure a bridge/appender if logs from SLF4J/Logback/Log4j need to be captured.
11. Verify Resource, severity, attributes, trace context, and absence of duplicate records.
12. Close the SDK properly in lifecycle to flush pending data.

`LoggerProvider` provides a stable API for log-emitting code; `SdkLoggerProvider` connects that API to Resource, processors, and exporters to form the actual pipeline. When integrated into the same OpenTelemetrySdk as tracing and metrics, log records carry a consistent service identity and trace context. In Spring Boot, managing the provider as an application-level resource, configuring the right bridge for the logging framework, and shutting down cleanly ensure logs reach the Collector complete, structured, and correlated with traces.
