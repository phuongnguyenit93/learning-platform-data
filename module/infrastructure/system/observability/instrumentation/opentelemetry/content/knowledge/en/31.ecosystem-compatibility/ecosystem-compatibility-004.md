# Integrating Logging Systems Like Loki or Other Platforms via OTLP

## Learning Objectives

After this lesson, learners will be able to:

- Explain how an OpenTelemetry `LogRecord` carries Resource, Instrumentation Scope, timestamps, severity, body, attributes, and trace context.
- Distinguish log correlation via MDC from exporting logs as OpenTelemetry Logs over OTLP.
- Choose how to collect logs from Java/Spring Boot using the Java Agent, a Logback appender, or a stdout/file receiver.
- Configure the OpenTelemetry Collector to receive Logs and send them to Loki over OTLP/HTTP.
- Configure Loki native OTLP ingestion, Structured Metadata, and required storage schemas.
- Understand how Resource attributes, Scope attributes, and LogRecord attributes map into Loki labels, log lines, and Structured Metadata.
- Design a low-cardinality label strategy and query logs using LogQL.
- Send Logs to other OTLP-capable platforms while verifying endpoints, protocols, authentication, and tenants.
- Diagnose ingestion errors, dropped data, skewed timestamps, metadata limit overruns, and duplicated logs.
- Correlate logs with traces via Trace ID and Span ID to investigate cross-service requests.

## Context

This lesson belongs to the **Ecosystem Compatibility** chapter in the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context; designing spans, propagation, sampling, and semantic conventions; and exporting telemetry via the Collector to diagnose cross-service request flows.

Java applications commonly already use SLF4J, Logback, or Log4j for logging. OpenTelemetry does not require replacing these entire logging frameworks. Instead, the Logs API, SDK, and appenders/bridges can convert log events into `LogRecord`s following a unified data model, enrich them with Resource and trace context, and export them via OTLP.

Grafana Loki is a log storage and query system. Loki supports native OTLP ingestion over HTTP. The OpenTelemetry Collector can receive logs from Java/Spring Boot or other sources, process them, and forward them to Loki using the `otlphttp` exporter. Other logging platforms may accept OTLP/gRPC or OTLP/HTTP; verify each platform's protocols, endpoint paths, authentication, and signal support.

An important distinction is that **MDC correlation and OTLP log export are two different capabilities**. MDC can inject Trace ID/Span ID into log lines so operators can look up correlations. A Logback OpenTelemetry appender or Java Agent log instrumentation is what converts a log event into a `LogRecord` and sends it through the Logs pipeline.

## 1. Architecture of the Log Pipeline

A common pipeline for Java/Spring Boot:

```mermaid
flowchart LR
    A[Java / Spring Boot] --> B[SLF4J + Logback]
    B --> C[OpenTelemetry Log appender or Java Agent bridge]
    C --> D[OpenTelemetry Logs SDK]
    D --> E[OTLP exporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Loki OTLP HTTP endpoint]
    G --> H[Grafana Explore / LogQL]
    B --> I[stdout or file]
    I --> J[Collector filelog receiver]
    J --> F
```

There are two main collection paths:

- **Direct appender/bridge:** logging events are converted into `LogRecord`s in-process and sent via OTLP. This path preserves accurate trace context because the appender reads the active Context at the moment the log is emitted.
- **stdout/file collection:** the application writes logs to console or files; the Collector reads, parses, and converts them into `LogRecord`s. This suits legacy applications or system logs, but requires a stable format and accurate parsers.

The Collector usually serves as the central hub for batching, filtering, Resource enrichment, retry handling, authentication management, and multi-backend routing. In small environments, applications may send directly to an OTLP-capable backend, though each application must then manage endpoints, credentials, and retry policies.

## 2. OpenTelemetry Logs Data Model

OpenTelemetry standardizes logs as `LogRecord`s. Key fields:

| Component | Meaning | Example |
|---|---|---|
| `Timestamp` | Time when the event occurred | `2026-12-05T10:15:30Z` |
| `ObservedTimestamp` | Time when the collection system observed the log | Time the Collector received the log |
| `TraceId` | Trace containing the activity that emitted the log | Request ID |
| `SpanId` | Active span when the log was emitted | Span ID handling the request |
| `TraceFlags` | Trace context flags | Sampled flag |
| `SeverityText` | Textual log level | `INFO`, `WARN`, `ERROR` |
| `SeverityNumber` | Standardized numeric log level | OTel severity value |
| `Body` | Primary log content | `Payment authorization failed` |
| `Attributes` | Structured fields of the log event | `payment.provider`, `error.type` |
| `Resource` | Source emitting the log | `service.name`, `service.version` |
| `InstrumentationScope` | Library/module emitting telemetry | Instrumentation scope name |

Resource describes the service or process emitting logs; LogRecord attributes describe the specific event. Do not put request ID, user ID, or order ID into Resource attributes because they change per request. They belong in log attributes if they serve a legitimate purpose and conform to data classification policies.

### 2.1. Trace Correlation

When a request has an active span, a `LogRecord` can carry that span's `TraceId` and `SpanId`. This makes it possible to locate logs associated with a trace without guessing from timestamps or service names alone.

For correlation to work:

1. HTTP server instrumentation extracts trace context from the incoming request.
2. The server span becomes the active context during processing.
3. The logging bridge reads the context when the application emits a log.
4. A `LogRecord` is created with the corresponding `TraceId`/`SpanId`.
5. The OTLP exporter forwards the `LogRecord` through the Collector to the backend.

If a log is written from a thread or executor that did not receive context, `TraceId`/`SpanId` may be empty. Verify context propagation across async executors, `CompletableFuture`, Reactor, or message consumers.

## 3. Choosing How to Send Java/Spring Boot Logs to OpenTelemetry

### 3.1. Java Agent Log Instrumentation

The OpenTelemetry Java Agent provides instrumentation for several logging frameworks. With a compatible configuration, the agent can bridge log events to OpenTelemetry Logs using the SDK/exporter managed by the agent.

Application startup configuration example:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_LOGS_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

The example above explicitly sets the Logs exporter and the Collector's OTLP/HTTP endpoint. Java Agent 2.x uses `http/protobuf` as its default protocol; explicitly declaring the protocol is still good practice to keep configuration clear and avoid confusion with other SDK/autoconfigure versions.

The agent can also populate trace context into MDC so the application can render Trace ID/Span ID in console/file patterns. Seeing trace fields in MDC does not prove logs are being exported over OTLP; verify the Logs exporter and Collector pipeline.

### 3.2. Using the Logback OpenTelemetry Appender

If the application manages the OpenTelemetry SDK itself or uses a compatible Spring Boot starter, you can use the OpenTelemetry Logback appender to convert Logback events into `LogRecord`s.

Maven dependency format:

```xml
<dependency>
  <groupId>io.opentelemetry.instrumentation</groupId>
  <artifactId>opentelemetry-logback-appender-1.0</artifactId>
  <version>OPENTELEMETRY_VERSION</version>
</dependency>
```

Replace `OPENTELEMETRY_VERSION` with a version compatible with the SDK and instrumentation libraries in use. Do not arbitrarily mix alpha/stable versions or different release trains.

Logback configuration example:

```xml
<configuration>
  <appender name="CONSOLE"
            class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>%d{ISO8601} %-5level %logger - %msg%n</pattern>
    </encoder>
  </appender>

  <appender name="OTEL"
            class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender"/>

  <root level="INFO">
    <appender-ref ref="CONSOLE"/>
    <appender-ref ref="OTEL"/>
  </root>
</configuration>
```

The appender must be installed with the `OpenTelemetry` instance managed by the application or Spring Boot starter. With a manually configured SDK, installation looks like:

```java
OpenTelemetryAppender.install(openTelemetrySdk);
```

In production applications, ensure the SDK is initialized before Logback emits logs that need to be exported. If the Spring Boot starter already configures the appender and SDK automatically, do not install a second global SDK.

The OpenTelemetry appender should be attached directly to loggers. Placing it behind Logback's `AsyncAppender` can break trace correlation because logging thread context is not automatically propagated to the `AsyncAppender` worker thread. Use the SDK's `BatchLogRecordProcessor` for asynchronous exporting; console/file appenders can still use their own `AsyncAppender`.

### 3.3. Distinguishing the Export Appender from the MDC Appender

Two commonly encountered libraries:

| Library | Role |
|---|---|
| `opentelemetry-logback-appender-1.0` | Converts Logback events into OpenTelemetry LogRecords |
| `opentelemetry-logback-mdc-1.0` | Adds Trace ID, Span ID, and Trace Flags to MDC for log formatting |

The MDC appender helps console/file logs display trace fields. It does not replace the Logs SDK or OTLP exporter. Conversely, the OpenTelemetry Logback appender can export `LogRecord`s without injecting Trace ID into the text body.

Do not install multiple bridges with overlapping responsibilities without defining the pipeline clearly. The Java Agent may already instrument the Logback appender; adding a standalone appender simultaneously can cause logs to be sent twice. Pick one export mechanism and check actual `LogRecord` counts.

### 3.4. Collecting stdout/file Logs for Legacy Applications

If an application only writes logs to stdout or files, you can use the Collector `filelog` receiver or a log collection agent to read the data and convert it into OpenTelemetry Logs.

Advantages:

- No need to modify individual logging statements.
- Can collect from third-party or legacy applications.
- Can normalize JSON/text formats and enrich Resource attributes in the Collector.

Limitations:

- Free-form text logs are hard to parse accurately.
- Trace context is only available if log lines already contain trace fields or a valid enrichment mechanism exists.
- Log rotation, multiline stack traces, encoding, and file permissions must be handled.
- Ensure parsers do not collapse an entire message into a single unstructured attribute.

For modern Java/Spring Boot applications, a direct appender/bridge generally yields better-structured `LogRecord`s and context. For legacy systems, stdout/file collection is a practical transitional step.

## 4. Loki Native OTLP Ingestion

Loki receives OpenTelemetry Logs over an HTTP native OTLP endpoint. When using the OpenTelemetry Collector, Grafana instructs using the `otlphttp` exporter.

### 4.1. Loki Prerequisites

Native OTLP ingestion uses Structured Metadata to store attributes not selected as index labels or the log line. Therefore:

- Loki must allow Structured Metadata via `limits_config.allow_structured_metadata`.
- Structured Metadata is enabled by default starting in Loki 3.0.
- Structured Metadata requires the TSDB schema and schema version v13 or later.
- If Loki uses an older schema, plan a schema migration before enabling native OTLP ingestion.

Example limits configuration snippet:

```yaml
limits_config:
  allow_structured_metadata: true
```

This is only the limits snippet; a complete Loki deployment also requires `schema_config`, `storage_config`, compactor, and appropriate backend storage. Do not use this snippet by itself as a full server configuration.

### 4.2. Endpoint and Path

Loki's native OTLP endpoint uses the path:

```text
POST /otlp/v1/logs
```

When configuring the Collector `otlphttp` exporter, set the base endpoint to:

```text
http://loki:3100/otlp
```

The exporter automatically appends the signal path `/v1/logs`. Putting the full `/otlp/v1/logs` path into the base `endpoint` field may cause the exporter to append the path a second time and produce an invalid URL. This is a common misconfiguration when Loki returns HTTP 404.

Loki native OTLP ingestion uses HTTP. Do not assume OTLP/gRPC on port 4317 is also supported by Loki; applications can send gRPC to the Collector, and the Collector can then forward to Loki via OTLP/HTTP.

## 5. Configuring the OpenTelemetry Collector to Send Logs to Loki

Example pipeline receiving OTLP/gRPC or OTLP/HTTP from applications, processing, and sending Logs to Loki:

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
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  otlphttp/loki:
    endpoint: http://loki:3100/otlp

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/loki]
```

Explanation:

- The `otlp` receiver accepts Logs from the Java Agent/SDK. The same receiver can accept traces and metrics if the corresponding pipelines are declared.
- `memory_limiter` bounds Collector memory usage under load spikes.
- `batch` groups `LogRecord`s to reduce send calls and network overhead.
- `otlphttp/loki` sends Logs to Loki's native OTLP endpoint over HTTP.
- `service.pipelines.logs` enables the Logs processing pipeline; merely declaring components at the top of the file does not activate them.

The `0.0.0.0` endpoint opens a listener on all network interfaces. In production, restrict network access with firewalls, Kubernetes NetworkPolicy, service mesh, or bind to localhost if only local clients exist. Protect receivers with TLS/auth when receiving data over untrusted networks.

### 5.1. Basic Auth Authentication

If the Loki gateway or target service requires Basic Auth, the Collector can use the `basicauth` extension:

```yaml
extensions:
  basicauth/loki:
    client_auth:
      username: loki-writer
      password: REPLACE_WITH_SECRET

exporters:
  otlphttp/loki:
    endpoint: https://loki.example.internal/otlp
    auth:
      authenticator: basicauth/loki
    tls:
      ca_file: /etc/otel/certs/loki-ca.pem

service:
  extensions: [basicauth/loki]
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/loki]
```

This is a structural example. Replace credentials using secret injection from a secrets management system; do not commit passwords into repositories. The `basicauth` component must be present in the Collector distribution in use.

### 5.2. Multi-Tenancy

Some Loki deployments enable multi-tenancy and require the `X-Scope-OrgID` header. In that case, the Collector must send a valid tenant ID following system rules:

```yaml
exporters:
  otlphttp/loki:
    endpoint: https://loki.example.internal/otlp
    headers:
      X-Scope-OrgID: team-orders
```

Only use this header when the backend enforces tenants. Do not accept an arbitrary tenant ID from an application request and pass it straight through as a header; tenant routing must be authenticated at the gateway or Collector.

## 6. Mapping OpenTelemetry Logs into Loki

The OTLP data model and Loki data model differ. Loki relies on a label set to organize log streams, while high-cardinality attributes can be stored as Structured Metadata.

### 6.1. Index Labels

By default, Loki converts certain Resource attributes into index labels, such as:

- `service.name`
- `service.namespace`
- `deployment.environment.name`
- `cloud.region`
- `k8s.cluster.name`
- `k8s.namespace.name`
- `container.name`

Attribute names containing dots are converted to underscores in Loki. For example:

| OpenTelemetry Resource Attribute | Loki Label |
|---|---|
| `service.name` | `service_name` |
| `service.namespace` | `service_namespace` |
| `deployment.environment.name` | `deployment_environment_name` |
| `k8s.namespace.name` | `k8s_namespace_name` |
| `cloud.region` | `cloud_region` |

When writing LogQL, use the normalized names. Loki does not allow dots in label names.

### 6.2. Structured Metadata

Resource attributes not chosen as index labels, Scope attributes, and most LogRecord attributes are stored as Structured Metadata. Examples:

- `trace_id`
- `span_id`
- `severity_text`
- `severity_number`
- `thread_name`
- `exception_type`
- `request_id`
- `process_id`

Structured Metadata allows filtering on these fields without creating a new log stream per value. Trace ID, Pod name, or instance ID typically have high cardinality and should not become index labels.

Loki enforces limits on the number of index labels and the count/size of Structured Metadata per log entry. Current documentation lists default limits of 15 index labels, up to 128 structured metadata entries, and 64 KB total metadata size per log line. Verify the limits for your Loki version/tenant before deployment.

### 6.3. Log Line and Timestamp

Loki uses `LogRecord.Body` as the log line content. Non-string bodies are converted to strings according to Collector rules. The timestamp is taken from `LogRecord.TimeUnixNano` or `ObservedTimestamp` depending on which is set; if neither is present, Loki uses ingestion time.

This means:

- Emit `Timestamp` reflecting when the event actually occurred.
- `ObservedTimestamp` helps distinguish when the collection system observed the log.
- Late-arriving logs can still be ordered by event time.
- Avoid stuffing large JSON objects into the body if queryable fields should be represented as attributes.

### 6.4. Customizing the Mapping

Loki supports per-tenant OTLP attribute configuration to choose which Resource attributes become index labels, Structured Metadata, or are dropped. Example:

```yaml
limits_config:
  otlp_config:
    resource_attributes:
      ignore_defaults: true
      attributes_config:
        - action: index_label
          attributes:
            - service.name
            - service.namespace
            - deployment.environment.name
```

This example demonstrates specifying which Resource attributes are indexed while ignoring the default list. Remaining Resource attributes are stored under the default Structured Metadata rules. Verify the Loki configuration schema and tenant overrides before applying; global and per-tenant settings may differ.

## 7. Designing Label Strategy and Cardinality

Loki indexes log streams based on their label sets. High cardinality creates many streams, bloating index and chunk storage, degrading query performance, and increasing cost.

Use labels with small, stable value sets:

- `service_name`
- `service_namespace`
- `deployment_environment_name`
- Clusters or namespaces with bounded counts
- `cloud_region`

Keep as Structured Metadata or LogRecord attributes:

- `trace_id` and `span_id`
- `user_id`, `order_id`, `request_id`
- `session_id`
- `k8s_pod_name` and `service_instance_id` if values change frequently
- Exception stack traces and per-request details

Do not use log level, message text, or timestamps as labels. Do not create a label per full URL if URLs contain dynamic IDs. Use stable route templates or structured attributes.

## 8. Querying Logs with LogQL

### 8.1. Finding Logs by Service and Environment

Example finding errors for `orders-api` in production:

```logql
{service_name="orders-api", deployment_environment_name="production"} |= "payment failed"
```

The selector inside curly braces uses only low-cardinality index labels. The `|=` filter searches for the substring in the log line.

### 8.2. Filtering by Severity

Severity text is typically stored as Structured Metadata:

```logql
{service_name="orders-api"} | severity_text="ERROR"
```

### 8.3. Finding Logs by Trace ID

With native OTLP ingestion, `TraceId` is stored as Structured Metadata `trace_id`. Query:

```logql
{service_name="orders-api"} | trace_id="0123456789abcdef0123456789abcdef"
```

`trace_id` is placed in the pipeline filter after `|`, not inside the stream selector. This prevents every trace from spawning a separate log stream.

### 8.4. Counting Error Logs Over Time

```logql
sum by (service_name) (
  count_over_time(
    {deployment_environment_name="production"} | severity_text="ERROR" [5m]
  )
)
```

Ensure actual labels and Structured Metadata match the tenant's mapping. If a field does not exist or was dropped, the query will not return the expected results.

## 9. Correlating Logs with Traces in Grafana

If logs contain `trace_id` and `span_id`, Grafana can link Loki with Tempo or another trace datasource.

Two navigation directions should be configured:

- **Trace to logs:** from a span in Tempo, open a Loki query filtered by service name, time range, and `trace_id`.
- **Logs to trace:** from a log entry, extract `trace_id` and generate a derived field link to the trace datasource.

With Loki native OTLP, `TraceId` is stored as Structured Metadata `trace_id`. Use `service_name` as the selector and `trace_id` as a pipeline filter. Do not turn `trace_id` into an index label.

When configuring Grafana:

1. Add the Loki datasource and confirm LogQL queries work.
2. Add Tempo or the trace datasource.
3. In the Tempo datasource, configure trace-to-logs targeting Loki and map `service.name` to `service_name`.
4. Enable filtering by trace ID when log records carry `TraceId`.
5. In the Loki datasource, add a derived field extracting `trace_id` and linking to the Tempo datasource.
6. Test both directions with a known trace ID.

Trace-to-logs links only work if the span contains the mapped tags and the log carries the same Trace ID. If a log was written outside an active span or context was lost across an async boundary, the link may fail to find the log.

## 10. Sending Logs to Other Platforms via OTLP

Many observability platforms provide an OTLP Logs endpoint. The architecture remains similar:

```mermaid
flowchart LR
    A[Java / Spring Boot] --> B[OTel Logs SDK]
    B --> C[OTLP]
    C --> D[Collector]
    D --> E[Loki]
    D --> F[Grafana Cloud Logs]
    D --> G[Vendor OTLP endpoint]
    D --> H[Self-hosted log platform]
```

Before choosing an exporter, verify:

- Whether the backend accepts the Logs signal or only traces/metrics.
- Whether OTLP/gRPC, OTLP/HTTP, or both are supported.
- Endpoint path, such as `/v1/logs` or a custom base path.
- Authentication headers, API tokens, Basic Auth, or OAuth.
- TLS CA, mTLS, and certificate rotation.
- Tenant/project/org IDs and ingestion limits.
- How LogRecord attributes are preserved, renamed, dropped, or converted into labels.
- Whether `TraceId`/`SpanId` and trace-to-logs correlation are supported.

For backends following standard OTLP/HTTP conventions, the Collector `otlphttp` exporter can be configured with the service's base endpoint. For Loki, the base endpoint is `/otlp` per its own documentation; do not assume every backend uses the same path.

If the backend requires gRPC, use the OTLP gRPC exporter and configure the corresponding endpoint/port. Do not switch protocols merely by changing the port; client and receiver must agree on transport.

### 10.1. Routing One Logs Pipeline to Multiple Backends

The Collector can fan out Logs to multiple exporters:

```yaml
exporters:
  otlphttp/loki:
    endpoint: http://loki:3100/otlp
  otlphttp/archive:
    endpoint: https://logs-archive.example.internal

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/loki, otlphttp/archive]
```

This is an illustrative example; the second exporter requires valid endpoints and authentication for the actual archive platform. Fan-out increases network traffic and storage consumption. Monitor queues/retries/failures per exporter individually because one backend may succeed while the other fails.

## 11. Security and Log Data Governance

Logs often contain more sensitive data than metrics. Before exporting:

- Do not log passwords, access tokens, cookies, authorization headers, or private keys.
- Avoid logging full request/response bodies if they contain PII or payment data.
- Redact sensitive query parameters and SQL bind values.
- Keep only the attributes needed for investigation.
- Restrict query/export access by service, environment, and tenant.
- Use TLS when sending over untrusted networks.
- Protect Collector credentials and tenant headers.
- Configure retention and deletion policies at Loki/the target backend.

Do not turn `trace_id`, `user_id`, or `request_id` into index labels just for query convenience. Those values belong in Structured Metadata or log attributes.

## 12. End-to-End Ingestion Testing

Verify stage by stage:

1. Send a test request into Spring Boot with an active span.
2. Emit a log event inside the request handler.
3. Confirm console/file still receives the log if that is an operational requirement.
4. Check that the Java Agent/Logback appender created a `LogRecord` containing `TraceId`/`SpanId`.
5. Check that the Collector received Logs and did not drop them via processors/filters.
6. Check that the exporter sent requests to Loki or the target backend.
7. Query by `service_name` and log content.
8. Query by `trace_id` to confirm correlation.
9. Verify timestamps, severity, Resource attributes, and Structured Metadata.
10. Send a larger batch to observe retries, queues, and ingestion limits.

If using the Collector `filelog` receiver, also test multiline stack traces, file rotation, and file read permissions. If using a direct appender, verify the shutdown hook flushes batches before the JVM exits.

## 13. Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Loki returns HTTP 404 | Endpoint path appended twice or wrong port used (query port) | Set Collector base endpoint to `/otlp`; inspect actual requests |
| Loki returns HTTP 400 malformed | Structured Metadata disabled or unsupported schema | Check `allow_structured_metadata`, TSDB, and schema v13+ |
| Loki returns HTTP 401/403 | Invalid Basic Auth, token, or tenant | Check auth extension, credentials, and gateway policy |
| Loki returns HTTP 429 | Tenant exceeded ingestion/rate limit | Check quotas, batch rates, and retry policies |
| Loki returns HTTP 413 | OTLP request or log entry too large | Reduce batch size/body/stack trace; check request limits |
| Some logs are dropped | Structured Metadata too large or too many entries | Inspect `exception.stacktrace`, metadata size, and entry count |
| Logs appear in console but not Loki | Logs exporter disabled, appender not installed, or logs pipeline missing | Check Java Agent, SDK, receiver, and `service.pipelines.logs` |
| Duplicate logs | Java Agent and standalone appender both bridge the same Logback event | Choose one export mechanism; check agent instrumentation toggles |
| Logs arrive with empty `TraceId` | No active span or context propagation lost | Check request instrumentation, async executors, and Reactor context |
| Logs found but trace link broken | Trace not sent/stored or Grafana datasource mapping wrong | Check `trace_id`, Tempo datasource, and derived fields |
| Query by service returns no data | `service.name` not set or normalized label name differs | Inspect Resource and `service_name` label |
| Query by attribute returns nothing | Field dropped or stored in Structured Metadata instead of labels | Check OTLP mapping and use pipeline filters |
| Sharp cardinality spike | Pod ID, instance ID, user ID, or trace ID indexed | Move dynamic fields to Structured Metadata |
| Skewed log timestamps | Incorrect `Timestamp`/`ObservedTimestamp` or timezone parsing error | Inspect `LogRecord` timestamps and parsers |
| Exporter queue grows continuously | Loki/backend slow, network error, or non-terminating retries | Check exporter failures, queue capacity, and backend health |

## 14. Migrating from the Legacy Loki Exporter to Native OTLP

Legacy pipelines may use the Loki exporter to convert `LogRecord`s into JSON/logfmt and push via the Loki push API. Loki 3.x native OTLP ingestion keeps `LogRecord.Body` as the log line and stores remaining attributes as labels or Structured Metadata.

When switching to native OTLP:

1. Confirm the Loki version and schema support Structured Metadata.
2. Enable the native OTLP endpoint and check `allow_structured_metadata`.
3. Replace the Loki-specific exporter with the Collector `otlphttp` exporter pointing to `/otlp`.
4. Check which Resource attributes become index labels.
5. Migrate legacy queries from JSON parsing to Structured Metadata filters where appropriate.
6. Verify `TraceId`, `SpanId`, `SeverityText`, and timestamp mappings.
7. Update Grafana dashboards, alerts, and trace-to-logs correlations.
8. Compare ingestion volume and query performance before retiring the old pipeline.

The two formats store and query data differently. For example, legacy queries might need a `json` parser to extract a trace ID; native OTLP uses Structured Metadata `trace_id` directly. Do not switch backends without reviewing LogQL dashboards and alert rules.

## 15. Deployment Checklist

- [ ] Identify the log source: Java Agent, Logback appender, stdout, or file.
- [ ] Distinguish MDC correlation from OpenTelemetry Logs export.
- [ ] Choose a single export mechanism to avoid duplicate `LogRecord`s.
- [ ] Set `service.name`, `service.version`, and `deployment.environment.name`.
- [ ] Verify `LogRecord`s include appropriate `Timestamp`, `Severity`, `Body`, and attributes.
- [ ] Confirm `TraceId`/`SpanId` are attached when logs originate inside active spans.
- [ ] Configure the OTLP Logs exporter and Collector logs pipeline.
- [ ] For Loki, use the `otlphttp` exporter and `/otlp` base endpoint.
- [ ] Enable Structured Metadata and verify TSDB/schema v13+.
- [ ] Keep labels few and low-cardinality.
- [ ] Store `trace_id`, `span_id`, and dynamic values in Structured Metadata.
- [ ] Configure TLS, authentication, tenant isolation, and secret management.
- [ ] Test LogQL queries by `service_name`, `severity_text`, and `trace_id`.
- [ ] Test ingestion, retries, queues, limits, and shutdown flushes.
- [ ] Update dashboards, alerts, and trace-to-logs links after migration.

## Conclusion

OpenTelemetry Logs lets Java/Spring Boot applications keep their existing logging frameworks while standardizing `LogRecord`s and shipping logs via OTLP. The Java Agent or Logback appender can bridge log events; MDC only adds Trace ID/Span ID to log lines and does not replace exporting on its own. Loki ingests native OTLP Logs over HTTP, with the Collector using the `otlphttp` exporter targeting the `/otlp` base endpoint. Loki maps selected Resource attributes into index labels while storing most Scope/LogRecord attributes as Structured Metadata. Keep labels low-cardinality, place `trace_id`/`span_id` in metadata, configure schemas and security properly, and verify both ingestion and LogQL queries. Other backends can share the same OpenTelemetry Logs data model, provided endpoints, protocols, authentication, and mappings are verified against each platform's documentation.

## References

- [OpenTelemetry — Logs data model and correlation](https://opentelemetry.io/docs/specs/otel/logs/)
- [OpenTelemetry — Java instrumentation ecosystem](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Java — Logback appender](https://github.com/open-telemetry/opentelemetry-java-instrumentation/tree/main/instrumentation/logback/logback-appender-1.0/library)
- [OpenTelemetry Java — Logback MDC instrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/tree/main/instrumentation/logback/logback-mdc-1.0/library)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [Grafana Loki — Ingesting logs using OpenTelemetry Collector](https://grafana.com/docs/loki/latest/send-data/otel/)
- [Grafana Loki — Understand labels](https://grafana.com/docs/loki/latest/get-started/labels/)
- [Grafana Loki — Structured Metadata](https://grafana.com/docs/loki/latest/get-started/labels/structured-metadata/)
- [Grafana Loki — Native OTLP versus Loki exporter](https://grafana.com/docs/loki/latest/send-data/otel/native_otlp_vs_loki_exporter/)
- [Grafana — Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/)