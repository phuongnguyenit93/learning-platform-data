# Record Resource and Instrumentation Scope

In OpenTelemetry Logs, each log record carries two metadata layers that identify its emitting source: **Resource** describes the entity producing the telemetry, while **instrumentation scope** describes the library or instrumentation module that created the record. A single service can emit logs from multiple different scopes while still belonging to the same Resource. Distinguishing these two layers properly helps the backend group logs by service/instance and identify the component that produced each record.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications need to collect logs with the same service identity as traces and metrics. This lesson covers the ResourceLogs/ScopeLogs/LogRecord structure, how to configure Resource in `SdkLoggerProvider`, how to create a Logger by instrumentation scope, how to distinguish scope from SLF4J/Logback logger names, and how to verify metadata alongside trace correlation when exporting through the Collector.

## 1. OpenTelemetry Logs Data Structure

OpenTelemetry organizes log data into three main layers:

1. **ResourceLogs:** groups log records by Resource, i.e., the entity emitting telemetry.
2. **ScopeLogs:** within a Resource, groups records by instrumentation scope.
3. **LogRecord:** an individual record containing timestamp, severity, body, attributes, and optionally trace/span context.

```mermaid
flowchart TD
    A[ResourceLogs] --> B[Resource attributes]
    A --> C[ScopeLogs: instrumentation scope A]
    A --> D[ScopeLogs: instrumentation scope B]
    C --> E[LogRecord 1]
    C --> F[LogRecord 2]
    D --> G[LogRecord 3]
    E --> H[Timestamp, severity, body, attributes, trace context]
    F --> I[Timestamp, severity, body, attributes, trace context]
    G --> J[Timestamp, severity, body, attributes, trace context]
```

One Resource can contain multiple ScopeLogs. One ScopeLogs can contain multiple LogRecords. By grouping in layers, shared metadata does not need to be treated as per-event data.

For example, a `checkout-api` process can emit logs from the `com.example.checkout` scope, a database instrumentation library scope, and an HTTP instrumentation scope. The log records still share the same Resource if they are emitted through the same `SdkLoggerProvider`.

## 2. Resource Describes the Entity Emitting Telemetry

`Resource` is a set of attributes describing the source generating telemetry. For logs, Resource usually represents the service instance or process running the application. Important attributes can include:

| Attribute | Meaning | Example |
|---|---|---|
| `service.name` | Logical name of the service | `checkout-api` |
| `service.namespace` | Namespace or service domain group | `commerce` |
| `service.version` | Application/service version | `2.8.0` |
| `service.instance.id` | Identifier of a specific instance | UUID or platform-assigned ID |
| `deployment.environment.name` | Deployment environment | `production`, `staging` |
| `host.name` | Hostname if meaningful in the environment | `node-17` |
| `cloud.region` | Cloud region | `ap-southeast-1` |
| `k8s.namespace.name` | Kubernetes namespace | `commerce-prod` |
| `k8s.pod.name` | Pod emitting telemetry | `checkout-api-7c9f...` |

Resource answers the question: “Which service or instance emitted this log?” It does not describe a specific request, a specific user, or the outcome of an operation.

### 2.1. Creating a Resource for the Java SDK

When the application configures the SDK itself, you can create a Resource once and use the same attributes for traces, metrics, and logs:

```java
Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "checkout-api",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "2.8.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    ))
);
```

`Resource.getDefault()` can contain attributes detected by the SDK or environment detectors, such as process, host, OS, or container. `merge()` combines the default Resource with service attributes provided by the application. If the same key appears in both Resources, the outcome depends on merge rules; choose the authoritative source for each attribute.

In production, `service.name` should be stable across replicas of the same service. `service.instance.id` distinguishes individual instances and usually comes from the deployment platform. Do not use request ID, trace ID, or user ID as a Resource attribute because they change per event.

### 2.2. Where should Resource be created?

Resource is typically determined during SDK initialization, before the application emits telemetry. Configuration sources can include:

- Service name and version values provided by release/deployment.
- Environment variables such as `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES` when using autoconfigure or a supporting agent.
- SDK/agent resource detectors to detect process, host, container, or Kubernetes metadata.
- Manual configuration in a factory when the application manages the SDK itself.

Do not create a new Resource for every request or every log record. If each request creates a different Resource, data will be fragmented into many Resource groups and hard to aggregate by service.

## 3. Instrumentation Scope Describes the Component Creating Logs

Instrumentation scope identifies the library or instrumentation module emitting telemetry. A scope usually includes:

- **Name:** stable name of the library or instrumentation module.
- **Version:** version of the instrumentation component, if available.
- **Schema URL:** URL of the semantic convention schema the scope adheres to, if declared.
- **Attributes:** metadata describing the scope in versions/data models that support scope attributes.

Scope answers the question: “Which instrumentation component created this log record?” For example, the same `checkout-api` service can have logs from `com.example.checkout`, `io.opentelemetry.instrumentation.jdbc`, or a messaging library.

The scope name is not `service.name`. A service has one Resource but can have multiple instrumentation scopes. Setting scope per request or per ID increases the number of scope groups needlessly and makes metadata difficult to manage.

### 3.1. Creating a Logger by scope in OpenTelemetry Java

The application obtains a `Logger` from the Logs API bridge of the configured `OpenTelemetry` instance:

```java
Logger logger = openTelemetry.getLogsBridge()
    .get("com.example.checkout", "2.8.0");
```

`com.example.checkout` is the instrumentation scope name; `2.8.0` is the version of the instrumentation module in the example. This is not necessarily the service version declared in Resource. The two values may match if the instrumentation module is released alongside the service, but they describe two different concepts.

Create the Logger once in a bean or instrumentation component and reuse it. Do not call `get()` with a scope name containing a request ID or username.

### 3.2. Library scope and application code scope

A library can use its own scope name to mark telemetry generated by the library itself. Application code can also choose its own scope for business instrumentation. When viewing logs, operators can distinguish logs from application code from logs produced by library instrumentation without creating a new Resource for every component.

If multiple classes within the same module emit logs through one Logger, they can share a scope. There is no need to create a separate scope for every class unless there is a specific instrumentation management requirement.

## 4. Distinguishing Resource Attributes, Scope Metadata, and Log Record Attributes

These three metadata groups have different scopes and lifecycles:

| Group | Scope | Example | Should it change per request? |
|---|---|---|---|
| Resource attributes | Service/process/instance emitting telemetry | `service.name`, `service.version`, `k8s.pod.name` | No |
| Instrumentation scope | Library/module creating telemetry | scope name, version, schema URL | Usually no |
| Log record attributes | One specific event | `order.status`, `http.route`, `error.type` | Possible, if controlled |

For example, an “Order accepted” log can be represented as follows:

- Resource: `service.name=checkout-api`, `deployment.environment.name=production`.
- Scope: `com.example.checkout`, version `2.8.0`.
- Record body: `Order accepted`.
- Record attributes: `order.channel=web`, `order.status=accepted`.
- Trace context: trace ID and span ID of the current request, if present.

Do not put `order.id` or `request.id` into Resource or scope because they do not identify the service or instrumentation. If an ID is needed for investigation, consider a record attribute under security and retention policies; do not automatically include every ID in every log.

## 5. Configuring Resource in SdkLoggerProvider

`SdkLoggerProvider` manages Loggers and the log record processing pipeline. Resource is attached at the provider level, so records emitted through Loggers belonging to that provider share the Resource.

Example configuring an OTLP/gRPC exporter:

```java
OtlpGrpcLogRecordExporter logExporter = OtlpGrpcLogRecordExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

BatchLogRecordProcessor logProcessor = BatchLogRecordProcessor.builder(logExporter)
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .addLogRecordProcessor(logProcessor)
    .build();
```

Then attach the provider to `OpenTelemetrySdk`:

```java
OpenTelemetrySdk openTelemetrySdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .setPropagators(propagators)
    .build();
```

`resource` in the example is the Resource created earlier. For logs, metrics, and traces to identify the same service, configure the same Resource or the same Resource detection source for all providers. If the three providers are initialized independently with different Resources, the backend may group the three signals as different entities.

When using the Spring Boot starter or Java agent, that mechanism may already own the SDK and Resource. Obtain the Logger from the `OpenTelemetry` instance provided by the integration and configure Resource through the integration's mechanism; avoid building a second `SdkLoggerProvider` just to change metadata.

## 6. Emitting Log Records with Logger

A Logger represents an instrumentation scope. Each time a log is emitted, the application creates a `LogRecordBuilder`, populates the event information, and calls `emit()`:

```java
Logger logger = openTelemetry.getLogsBridge()
    .get("com.example.checkout", "2.8.0");

logger.logRecordBuilder()
    .setSeverity(Severity.INFO)
    .setBody("Order accepted")
    .setAttribute(AttributeKey.stringKey("order.channel"), "web")
    .setAttribute(AttributeKey.stringKey("order.status"), "accepted")
    .emit();
```

Record attributes describe the specific event. They do not replace Resource or instrumentation scope. `Severity` indicates the log level; body is the main content for readers to understand the event. In production applications, event names and attributes should be consistent, have stable data types, and follow semantic conventions where applicable.

### 6.1. Timestamps and severity

A log record can contain the event timestamp and observed timestamp when the telemetry system observed the record. The two timestamps can differ if the log is buffered or passed through a pipeline before the Collector receives it.

Severity can be represented by severity number and severity text. When bridging from SLF4J/Logback, integrations typically map levels such as TRACE, DEBUG, INFO, WARN, and ERROR to corresponding severities. Check the mapping of the bridge/appender in use so dashboards filter accurately.

### 6.2. Scope is not log level or logger name

Instrumentation scope identifies the component generating telemetry. Severity determines the level of the record. A logger name in SLF4J/Logback is typically the application category, package, or class name. These fields may be mapped or stored separately by the integration, but they are not synonymous.

Example:

- Resource `service.name=checkout-api`.
- Scope `com.example.checkout`.
- SLF4J logger name `com.example.checkout.OrderService`.
- Severity `WARN`.
- Body `Payment retry scheduled`.

Each field answers a different question. Do not put severity or changing class names into Resource.

## 7. Correlating Log Records with the Current Trace

A log record can carry trace ID, span ID, and trace flags to link the log to the span processing the operation. When a log is emitted in a Context with a current span and the logging integration propagates context properly, the backend can allow navigating from the log to the related trace.

For example, a service emits a log inside the `order.submit` span. The log body and record attributes describe the result; Resource identifies the service; scope identifies the module emitting the log; trace context connects the record to the running request.

When using the Logs API directly, you can attach Context using the API of the version in use if explicit specification is needed. With a logging framework bridge/appender, check whether the integration captures the current OpenTelemetry Context. If a log is emitted from another thread without context propagation, trace/span IDs may be missing or incorrect.

Do not turn trace ID and span ID into Resource or instrumentation scope attributes. They belong to the context of individual records and are represented in the trace context fields of LogRecord. Also do not use trace ID as a metric attribute.

## 8. Integrating SLF4J/Logback and OpenTelemetry Logs

Most Spring Boot applications log through SLF4J with Logback or Log4j2. Adding the OpenTelemetry Logs SDK does not automatically cause every `logger.info(...)` call to be sent over OTLP. A compatible bridge, appender, or integration is required to convert framework log events into the OpenTelemetry Logs pipeline.

Common approaches:

- Use an OpenTelemetry appender for Logback/Log4j2 to forward events to the Logs SDK.
- Use Java agent instrumentation or a compatible logging integration to attach trace context and export logs per configuration.
- Use a collector/agent to collect stdout/stderr if the application outputs structured text or JSON logs.
- Use the OpenTelemetry Logs API directly for log records created by dedicated instrumentation.

Choose one intentional collection flow. If the same log event is both sent via an OTLP appender and collected by the Collector from stdout, the backend may receive duplicate records. Define the official pipeline and deduplication approach if two paths coexist.

### 8.1. Scope when bridging from a logging framework

When an appender converts a log event from SLF4J/Logback, the logging framework's category name may be kept as an attribute or separate metadata depending on the integration. Instrumentation scope may represent the appender or instrumentation module. Do not assume the SLF4J logger name automatically becomes the scope name under the exact same rule across every appender.

Verify actual data at the Collector/backend:

- Does Resource have the right service name/version?
- Are scope name/version stable and meaningful?
- Is logger category preserved in the right field if needed?
- Are severity and body mapped accurately?
- Are trace ID/span ID present when logs are emitted inside a current span?

## 9. Keeping Resource Consistent Across Traces, Metrics, and Logs

A goal of OpenTelemetry is to enable correlation across the three signals. If traces use `service.name=checkout-api` while logs use `service.name=checkout` or lack a service name, querying and correlating data becomes harder.

Standardize the main Resource attributes:

| Attribute | Traces | Metrics | Logs |
|---|---|---|---|
| `service.name` | Same value | Same value | Same value |
| `service.version` | Same release | Same release | Same release |
| `deployment.environment.name` | Same environment | Same environment | Same environment |
| `service.instance.id` | Same instance | Same instance | Same instance |

Not every backend stores or displays Resource identically, but the input data must share the same semantics and values. If configuring the SDK manually, create one Resource and pass it to all three providers. If using an agent/starter, manage attributes through the same Resource detection configuration.

## 10. Schema URL and Semantic Convention Changes

Resource and instrumentation scope can carry a schema URL to indicate the schema version used for the corresponding metadata. The schema URL helps downstream systems know how to interpret attributes when semantic conventions change.

When updating OpenTelemetry instrumentation or semantic conventions:

- Check whether attribute names and types have changed.
- Check the scope schema URL if provided by the library.
- Avoid manually attaching a schema URL that does not match the actual conventions used.
- Ensure the Collector and backend do not interpret data under a different schema.
- Keep Resource attributes stable across versions unless the meaning genuinely changes.

Scope version usually describes the instrumentation library version, while `service.version` describes the service version. The two values can differ and should not be used interchangeably.

## 11. Security and Metadata Quality

Resource and scope metadata are frequently repeated or used to group many log records, so do not put sensitive data in these two layers. Log record attributes also need control because they can contain data from requests or exceptions.

Practical guidelines:

1. Only include service identity, deployment metadata, and necessary runtime metadata in Resource.
2. Keep instrumentation scope name/version stable; do not include user IDs or request IDs.
3. Use record attributes for event-specific values with a clear purpose.
4. Do not log passwords, tokens, cookies, private keys, or sensitive personal data.
5. Control attribute cardinality and size.
6. Do not put entire request/response payloads into body or attributes.
7. Restrict log access permissions and set retention per data policy.

Resource can reveal topology such as host, pod, namespace, or cloud region. Only enable metadata detectors appropriate for operational requirements and sharing permissions in the environment.

## 12. Common Mistakes

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Logs cannot be grouped by service | Missing or inconsistent `service.name` | Check LoggerProvider Resource and detectors |
| Logs have a different service name from traces | Three providers configured with inconsistent separate Resources | Use the same Resource or same autoconfigure source |
| Scope name changes constantly | Scope created per class/request/ID | Use stable instrumentation module names |
| Scope version confused with service version | Using `service.version` as scope version or vice versa | Identify the exact component each version describes |
| SLF4J logs missing in OTLP | Missing bridge/appender or agent integration | Check logging integration and SDK pipeline |
| Duplicate logs | Same event sent via appender and stdout collection | Establish one primary pipeline or deduplicate |
| Logs missing trace ID | Context not current or not propagated across async | Check Scope, executors, and logging bridge |
| Metadata leaked | Resource/scope/record attributes contain secrets or PII | Audit data sources and pre-export filters |

## 13. Implementation Workflow in Java/Spring Boot

1. Choose the SDK ownership model: Spring Boot starter, Java agent, or manual configuration.
2. Define the Resource shared with traces and metrics: service name, version, environment, and instance.
3. Configure `SdkLoggerProvider` with Resource, log processor, and exporter if managing the SDK manually.
4. Create Loggers using stable instrumentation scope names/versions.
5. Distinguish scope metadata from SLF4J logger categories and log record attributes.
6. Choose direct Logs API or a bridge/appender for the logging framework; avoid duplicate ingestion.
7. Verify trace context is attached to log records when logs are emitted in operations with spans.
8. Confirm ResourceLogs/ScopeLogs are grouped properly at the Collector/backend.
9. Review schema URL, severity, body, attributes, and sensitive data.
10. Test logs from multiple modules in the same service and confirm they share Resource while having appropriate scopes.

## 14. Key Takeaways

- Resource describes the service/process/instance emitting telemetry; instrumentation scope describes the library or module creating logs.
- One Resource can contain multiple ScopeLogs; each ScopeLogs can contain multiple LogRecords.
- Resource attributes such as `service.name` and `service.version` should be consistent across traces and metrics.
- Scope name/version describe the instrumentation library/module, not the service identity.
- Log record attributes describe individual events; do not use them in place of Resource or scope metadata.
- Loggers are created from the Logs API with stable scopes and should be reused.
- SLF4J/Logback logs need a bridge/appender/integration to enter the OpenTelemetry Logs pipeline.
- Trace/span context belongs to each log record and depends on Context propagation.
- Schema URL and scope version should accurately reflect the actual schema/instrumentation.
- Protect Resource, scope, and record attributes from secrets, PII, and unnecessary cardinality.
