# Exporter: Transferring Data from the SDK to the Receiving Endpoint

In a Java/Spring Boot application using OpenTelemetry, instrumentation creates spans, measurements, and log records. The SDK ingests this data, applies processing configurations, and forwards it to storage or analysis systems. The component responsible for sending data out of the SDK is called the **exporter**.

The exporter is the link connecting internal application observability to external telemetry ingestion systems. It determines how data is encoded, the transport protocol, and the destination. An application can export directly to a backend, though in multi-service systems the common approach is sending telemetry through the OpenTelemetry Collector to centralize processing, routing, and backend connection management.

## 1. Where Does the Exporter Sit in the Architecture?

The overall telemetry flow consists of these steps:

1. Instrumentation in the application generates observability data, such as a span for an HTTP request, a measurement for processing duration, or a log record for a business error.
2. The OpenTelemetry SDK receives the data, attaches the Resource and required attributes, and applies the processor or reader corresponding to each signal.
3. The exporter converts the data prepared by the SDK into a format and protocol supported by the receiver.
4. The Collector or backend receives the telemetry, performs further processing, and stores it for querying, visualization, or alerting.

```mermaid
flowchart LR
    A[Application Instrumentation] --> B[OpenTelemetry SDK]
    B --> C[Span / Log processors<br/>Metric reader]
    C --> D[SDK Exporter]
    D --> E[Collector receiver]
    E --> F[Collector processors]
    F --> G[Collector exporter]
    G --> H[Traces / Metrics / Logs Backend]
```

In the diagram, there are two components named exporter. The **SDK exporter** runs inside the application process and sends data outward. The **Collector exporter** runs inside the Collector and sends received data to the backend. Both may use the same OTLP protocol, but they belong to separate pipelines with different configurations and responsibilities.

An exporter does not create spans, decide which spans are sampled, or propagate context between services. Instrumentation creates telemetry; the sampler decides trace recording according to policy; the propagator transmits trace context across requests or messages; the exporter transports telemetry prepared by the SDK to the destination. Distinguishing these roles helps isolate faults accurately.

## 2. How the SDK Organizes Exporting by Signal

OpenTelemetry maintains separate pipelines for traces, metrics, and logs. They share the Resource and can all export via OTLP, but their processing mechanisms and export timing differ.

| Signal | Coordinating Component in SDK | Role of Exporter |
|---|---|---|
| Traces | `SpanProcessor` in `TracerProvider` | Receives ended spans and sends them to the destination |
| Metrics | `MetricReader` in `MeterProvider` | Reads metric data periodically or per reader mechanism and exports it |
| Logs | `LogRecordProcessor` in `LoggerProvider` | Receives log records and forwards them to the destination |

Not all exporters use the same processor abstraction. For traces, the exporter is typically attached to a `SpanProcessor`. For metrics, the exporter is used via a `MetricReader`, such as `PeriodicMetricReader`. For logs, the exporter is attached to a `LogRecordProcessor`. Each pipeline has its own lifecycle and configuration.

### Traces: SpanExporter and SpanProcessor

When a span ends, `SpanProcessor` is notified of that span. `SimpleSpanProcessor` passes each span to the exporter as soon as it ends, suitable for testing or low-traffic development environments. In production applications, `BatchSpanProcessor` is typically used to group multiple spans into batches and send them asynchronously.

Batch processing reduces the number of network calls and prevents request-handling threads from waiting on the exporter for every span. In exchange, data may sit in a queue for some time before being sent. Thus, queue limits, batch sizes, timeouts, and full-queue policies must be configured.

### Metrics: MetricReader and MetricExporter

Metrics are usually aggregated before export. `MetricReader` instructs `MeterProvider` to collect data at read time; `PeriodicMetricReader` does this on a schedule and calls the exporter. Too short an interval increases export frequency and backend load; too long an interval delays dashboard updates.

Metric exporters must also match the data types and temporality supported by the backend. Some pipelines export using cumulative temporality, while some systems support delta temporality. Keep configuration consistent across SDK, Collector, and backend so rate, sum, or histogram calculations remain meaningful. Do not assume every exporter supports every aggregation type and temporality.

### Logs: LogRecordProcessor and LogRecordExporter

Logging instrumentation converts application log events into OpenTelemetry log records. `LogRecordProcessor` ingests records and passes them to the exporter. Like traces, you can use a simple processor or a batching processor. When correlating logs with traces, log records can carry the trace ID and span ID of the active context; the exporter must preserve these fields when encoding and transmitting data.

## 3. OTLP as the Common Export Protocol

OpenTelemetry Protocol (OTLP) is the standard protocol for transmitting traces, metrics, and logs across SDKs, Collectors, and compatible systems. OTLP defines the data schema and transmission over supported transports. When both the application and Collector use OTLP, the application does not need to know which storage technology the final backend uses.

Two common transport options are:

- **OTLP/gRPC:** uses gRPC to send telemetry, commonly connecting to port `4317` in standard Collector default configurations.
- **OTLP/HTTP with Protobuf:** sends Protobuf payloads over HTTP, commonly using port `4318`; standard signal paths are `/v1/traces`, `/v1/metrics`, and `/v1/logs`.

These ports and endpoints are common defaults, not rigid requirements. Collector configuration, proxies, service meshes, or deployment platforms may change them. The SDK and receiver must agree on transport, address, TLS, and authentication.

OTLP preserves telemetry structure and fields such as Resource, span attributes, events, metric data points, log bodies, and trace context. When needing to forward to a backend with a proprietary protocol, the Collector can ingest OTLP and use an appropriate exporter to send it onward.

## 4. Configuring Exporters in a Java/Spring Boot Application

In a Spring Boot environment, prefer the OpenTelemetry integration mechanism chosen by the project, such as the Java Agent or a compatible starter. These mechanisms can typically configure endpoints and protocols via environment variables while automatically instrumenting supported libraries. Check the documentation for the exact agent or starter version in use because property names and support levels can change across versions.

Common configuration example when the application sends OTLP to the Collector:

```properties
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

If using OTLP/HTTP, configure the matching protocol and an endpoint pointing to the HTTP receiver. When using a shared HTTP endpoint, the SDK typically constructs signal-specific paths; if setting separate endpoints per signal, verify that the paths match the receiver. Do not copy a gRPC endpoint directly into an HTTP configuration without updating the transport and port.

Environment variables only take effect when read by the OpenTelemetry initialization mechanism the application uses. If the application initializes the SDK manually in code, configure the exporter directly or load the corresponding configuration explicitly. Avoid letting both the Java Agent and application code initialize two independent SDKs for the same instrumentation, as this can cause duplicate spans, double-exported data, or inconsistent context.

### Example Configuring BatchSpanProcessor with OTLP/gRPC

When manually configuring the SDK, you can build an exporter and attach it to a processor. The following example focuses on traces:

```java
OtlpGrpcSpanExporter spanExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(
        BatchSpanProcessor.builder(spanExporter).build())
    .setResource(Resource.getDefault().merge(
        Resource.create(Attributes.of(
            AttributeKey.stringKey("service.name"), "order-service"))))
    .build();
```

This snippet illustrates wiring an exporter to a processor. In a complete application, manage `SdkTracerProvider` within the application lifecycle, configure endpoints and TLS per environment, and close the provider when the application stops. If the starter or Java Agent already manages the SDK, do not create an additional global provider just to add an exporter.

Metrics and logs require their own exporters and readers/processors. A `SpanExporter` cannot be used to export metrics or log records. When enabling multiple signals, confirm that all three pipelines are configured with matching destinations.

## 5. Collector as Receiver and Telemetry Router

The OpenTelemetry Collector is typically placed between applications and backends. Applications send OTLP to the Collector's receiver; the Collector ingests each signal, runs processors, and forwards to its own exporters.

A minimal illustrative configuration can receive all three signals via OTLP/gRPC and OTLP/HTTP, batch data, and export onward via OTLP to a compatible backend:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/backend:
    endpoint: observability-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

This is an illustrative configuration for a test environment. The backend address must be replaced with a real address; `insecure: true` disables TLS verification and is only appropriate in controlled test networks. For production deployments, configure TLS, certificates, and authentication per backend requirements. A Collector also needs appropriate processors and resource limits for actual load; this minimal configuration is not yet a complete operational setup.

The Collector can route each signal to different backends. For instance, traces go to a tracing system, metrics to a time-series system, and logs to a log platform. It is important to preserve Resource attributes and correlation fields so operators can still jump from a log or a metric exemplar to the corresponding trace.

## 6. Attributes to Preserve During Export

An exporter does not just transmit payloads; it also determines whether observability attributes reach the backend. When inspecting data post-export, check:

- **Resource attributes:** such as `service.name`, `service.version`, and `deployment.environment.name` to identify the emitting service, version, and environment.
- **Span context:** `trace_id`, `span_id`, parent-child relationships, status, and trace flags to assemble spans within the same trace.
- **Span attributes and events:** describe operations, errors, or in-flight events; should follow corresponding semantic conventions.
- **Metric attributes and temporality:** govern how measurements are grouped, aggregated, and interpreted; avoid attributes with uncontrolled cardinality.
- **Log body and attributes:** preserve event content, severity, timestamp, and correlation fields like trace ID/span ID when present.
- **Exemplars:** if supported by the metrics pipeline, retain trace references to pivot from a measurement to a specific request example.

Not every backend supports all fields or features. An exporter may succeed in sending data while the backend drops certain attributes or fails to display exemplars. Therefore, verifying export success on the SDK side alone is insufficient to conclude data is usable in the query interface.

## 7. Performance, Reliability, and Exporter Lifecycle

Exporting telemetry is I/O outside the business thread. If misconfigured, exporters can increase latency, consume excessive memory, or lose data on abrupt application shutdown.

### Batch, Queue, and Backpressure

Batch processors group multiple records and send them in batches, reducing network overhead and requests to the Collector. Queues are bounded to avoid unbounded memory growth when the Collector or backend is slow. When a queue fills up, new data may be dropped. Monitor dropped span/log counts, export failure counts, and export latency to detect this condition.

Batch sizes that are too small increase request counts; batch sizes that are too large consume more memory and may exceed the receiver's payload limits. Queues that are too small risk dropping data during brief backend slowdowns; queues that are too large can consume significant heap without solving an extended backend outage. Tune based on traffic volume, resource limits, and actual ingestion capacity.

### Timeouts and Retries

Exporters need timeouts so a single send call does not wait indefinitely. Retries can overcome transient network errors, but must have bounded limits and appropriate backoff. If retries drag on while the backend is unreachable, queues can fill up. Do not treat retries as absolute delivery guarantees: data can still be lost if queues overflow, timeouts expire, or the process terminates.

When the Collector can ingest faster than the final backend, it creates a buffer layer and shields applications from some backend fluctuations. However, the Collector also has memory, queue, and export capacity limits. Monitor both the application side and the Collector to pinpoint where data is delayed or dropped.

### Shutdown and Flush

When the application stops, processors need an opportunity to flush queued data. With a manually configured SDK, call `forceFlush()` when needed to actively push pending data and call `close()` or shut down providers in line with the application lifecycle to release resources. Allocate sufficient shutdown time in Spring Boot or container environments so flushing completes before the process is terminated.

If the application is killed immediately, loses power, or exceeds its termination grace period, unsent batches may be lost. Therefore, shutdown duration, metric intervals, and batch timeouts must be weighed alongside the deployment platform's termination policy.

### Securing the Export Path

Telemetry can contain internal information about services, endpoints, errors, and business data. When transmitting over a network, use TLS and authentication required by the Collector or backend. Manage credentials via a secret store or secure configuration mechanism; avoid putting tokens in source code, logs, or baggage. Only expose receivers on necessary networks and restrict ingestion permissions by workload.

Do not place sensitive data in span attributes, log attributes, or metric labels just because the exporter can send them. Apply filtering and masking policies where appropriate, and verify that Collector processors do not inadvertently strip fields needed for diagnostics.

## 8. Distinguishing Exporter Errors from Instrumentation and Propagation Errors

A trace missing from the backend can have multiple causes. Pinpointing the right layer avoids unnecessary configuration changes.

| Symptom | Layer to Check First | Investigation Direction |
|---|---|---|
| Application does not create spans | Instrumentation or sampler | Confirm library is instrumented, spans are ended, and sampling policy allows recording |
| Spans exist in app but do not reach Collector | SDK exporter or network | Check endpoint, protocol, TLS, timeout, retry, and export errors |
| Collector receives data but it does not reach backend | Collector processor/exporter | Check pipeline, exporter endpoint, authentication, and send status |
| Trace is split into multiple parts | Propagation | Check context inject/extract in HTTP client, server, or message headers |
| Logs not correlated with trace | Logging instrumentation or context | Check if log records contain trace ID/span ID and context is active when logging |
| Metrics lack links to trace | Metric reader/exporter/backend | Check if exemplars are generated, preserved through pipeline, and supported by backend |

A practical diagnostic workflow:

1. Generate an identifiable test request and confirm the application creates spans.
2. Check SDK export error logs, along with the endpoint and protocol the application is using.
3. Verify the Collector receives telemetry at its receiver and that the matching signal pipeline is running.
4. Verify the Collector's exporter sends successfully to the backend, including TLS and authentication.
5. Search for data by `service.name`, time range, and trace ID; confirm the backend retains needed correlation fields.
6. If traces break between services, investigate propagation separately rather than just changing the exporter.

When applications send OTLP to the Collector, errors can be observed at both ends: internal application logs or metrics regarding export failures, and Collector operational telemetry/logs regarding receivers, processors, exporters, or queues. If the Collector is not receiving data, troubleshoot the application side and connectivity first. If the Collector receives data but the backend shows nothing, focus on the Collector's export pipeline.

## 9. Choosing an Appropriate Export Strategy

Exporting directly from applications to backends can be simple in small experiments, but each service must maintain separate backend configurations, credentials, and retry policies. As the number of services grows, changing backends or adjusting routing requires updating many applications.

Sending OTLP from applications to the Collector is generally better suited for multi-service systems. Applications only need to know the Collector endpoint and a uniform protocol; the Collector handles processing, filtering, routing, and exporting to backends. This model also centralizes backend credential management and reduces direct application coupling to storage technologies.

When choosing a configuration, consider: number of services, telemetry throughput, security requirements, Collector operational capacity, acceptable latency, and data retention requirements. Whether exporting directly or via a Collector, maintain consistent Resources, accurate endpoints, compatible protocols, sensible timeouts, and shutdown flushing.

The exporter fulfills its role when data from the SDK is delivered to the intended destination with the necessary structure and attributes. Combining exporters with the Collector, instrumentation, propagation, and consistent semantic conventions enables operations teams to trace requests across services, pivot from traces to related logs, and use metrics to spot abnormal trends.
