# OTLP: Data Format, Transport, and Telemetry Exchange Protocol

OpenTelemetry Protocol (OTLP) is the standard protocol for sending telemetry between SDKs, agents, the OpenTelemetry Collector, and receiving systems. OTLP defines how traces, metrics, and logs data are packaged, how they are transmitted over the network, and how responses are returned when data is accepted completely or only partially. By sharing a single protocol, a Java/Spring Boot application can export multiple telemetry types to the Collector without directly depending on the final backend.

OTLP has two common transport modes: **OTLP/gRPC** and **OTLP/HTTP**. Both use the same OpenTelemetry data model defined with Protocol Buffers (Protobuf), but they differ in transport, endpoints, request/response representation, and connection configuration. With OTLP/HTTP, Protobuf is the common encoding; the specification also defines a JSON representation following Protobuf JSON mapping, though not every exporter or receiver supports every encoding.

This article explains the OTLP data structure, the two transports, encodings, per-signal endpoints, headers, TLS, compression, timeouts, retries, and partial success. The examples focus on Java/Spring Boot sending traces, metrics, and logs to the OpenTelemetry Collector.

## Where does OTLP sit in an observability architecture?

An application instrumented with the OpenTelemetry API/SDK generates telemetry. The exporter converts data from the SDK into OTLP requests. The Collector receives requests via an OTLP receiver, processes them with processors, and forwards them to one or more exporters:

~~~mermaid
flowchart LR
    A["Java / Spring Boot"] --> B["OpenTelemetry SDK"]
    B --> C["Batch processors"]
    C --> D["OTLP exporter"]
    D -->|"gRPC or HTTP"| E["OTLP receiver"]
    E --> F["Collector processors"]
    F --> G["Backend traces"]
    F --> H["Backend metrics"]
    F --> I["Backend logs"]
~~~

OTLP is an exchange protocol between components. It is not a database, query language, or dashboard interface. The Collector can receive OTLP and then convert it into another format or protocol required by the backend.

Responsibilities should be clearly distinguished:

| Component | Responsibility |
|---|---|
| Instrumentation | Create spans, measurements, or log records |
| OpenTelemetry SDK | Manage Resource, sampling, aggregation, and processors |
| OTLP exporter | Encode and send data over OTLP |
| OTLP receiver | Receive and decode OTLP requests |
| Collector processor | Batch, filter, transform, enrich, or tail-sample as configured |
| Backend exporter | Forward data to the target storage system |

If the exporter in the application sends directly to the backend, a Collector is not required in between. However, the Collector is typically the central ingestion point for applying policies, routing, and managing credentials.

## OTLP data model

OTLP uses a shared OpenTelemetry data model for the three signals. Each signal has its own structure, but all can carry Resource and instrumentation scope:

- **Resource:** describes the telemetry source, such as `service.name`, `service.version`, `service.instance.id`, and deployment environment.
- **Instrumentation scope:** describes the library or component producing the data, usually including name and version.
- **Signal data:** span, metric data point, or log record.
- **Attributes:** typed key/value pairs describing the source, operation, and context.

Top-level messages in Protobuf:

| Signal | Root structure | Key data |
|---|---|---|
| Traces | ExportTraceServiceRequest → ResourceSpans → ScopeSpans → Span | Trace ID, Span ID, parent, timestamps, kind, status, events, links |
| Metrics | ExportMetricsServiceRequest → ResourceMetrics → ScopeMetrics → Metric | Counter, Gauge, Histogram, Summary, and data points |
| Logs | ExportLogsServiceRequest → ResourceLogs → ScopeLogs → LogRecord | Timestamp, severity, body, attributes, trace/span context |

~~~mermaid
flowchart TD
    A["OTLP Export Request"] --> B["Resource group"]
    B --> C["Instrumentation scope"]
    C --> D["Signal records"]
    D --> E["Attributes / timestamps / values"]
~~~

A single Resource can contain multiple scopes and multiple records. Because of this hierarchical structure, service information does not need to be repeated on every span or log record. Backends can use Resource and scope to distinguish telemetry sources.

### Traces

A Span in OTLP contains Trace ID, Span ID, Parent Span ID if present, span name, SpanKind, start/end timestamps, attributes, events, links, and status. Trace ID correlates spans belonging to the same trace; Span ID identifies a single span. Parent Span ID represents parent-child relationships within the trace.

Trace ID and Span ID are transmitted as bytes in Protobuf, though they are commonly displayed as hex strings in UIs and logs. Do not confuse the display string with the wire format data type.

### Metrics

Metric data has a name, description, unit, aggregation type, and data points. Depending on the metric type, a data point may contain numeric values, count/sum, bucket counts, explicit bounds, exemplars, attributes, and temporality. Metric types in OTLP include Sum, Gauge, Histogram, ExponentialHistogram, and Summary; a Counter in the API is typically represented as a monotonic Sum.

For metric aggregations that have temporality, this field describes how values are represented over time:

- **Cumulative:** data points accumulate from a start time up to the current time.
- **Delta:** data points represent the change over an interval of time.

Exporters, the Collector, and backends must be compatible with the emitted temporality. Do not add delta and cumulative data directly as if they were the same kind of time series without proper conversion.

### Logs

A LogRecord can carry timestamp, observed timestamp, severity number/text, body, attributes, Resource, instrumentation scope, and trace context. When a log is emitted within an active span, Trace ID and Span ID link the log to the corresponding trace.

OTLP only transports LogRecords that have already entered the OpenTelemetry Logs pipeline. Enabling the OTLP logs exporter does not automatically turn every Logback or Log4j event into a LogRecord; the application needs an appropriate appender or bridge.

## Protobuf and JSON encoding

OTLP defines its schema using Protocol Buffers. Protobuf provides typed message structures, compact binary representation, and gRPC compatibility. OTLP/HTTP can also use Protobuf JSON mapping when both the exporter and receiver support it.

| Encoding | Characteristics | Commonly used with |
|---|---|---|
| Protobuf binary | Binary, compact, efficient for transmission | gRPC and HTTP |
| Protobuf JSON mapping | JSON following Protobuf mapping rules, preserving schema semantics | HTTP when supported by both ends |

Do not manually convert Protobuf into arbitrary plain JSON and send it to an OTLP endpoint. JSON must conform to OTLP's Protobuf JSON mapping. Certain byte fields, enums, `oneof` fields, and special values have specific representation rules.

With the Java SDK, the common options supported by the OTLP exporter are gRPC or HTTP with Protobuf. Do not assume the protocol property accepts `http/json` simply because the OTLP/HTTP specification describes JSON encoding. Verify the actual exporter implementation and version before choosing an encoding.

## Two transports: OTLP/gRPC and OTLP/HTTP

### OTLP/gRPC

OTLP/gRPC uses gRPC over HTTP/2. Requests and responses carry Protobuf messages; each signal is sent to a dedicated RPC service:

- Traces: `opentelemetry.proto.collector.trace.v1.TraceService/Export`
- Metrics: `opentelemetry.proto.collector.metrics.v1.MetricsService/Export`
- Logs: `opentelemetry.proto.collector.logs.v1.LogsService/Export`

The commonly used default port for OTLP/gRPC is 4317. An endpoint typically takes the form `host:port`, for example `otel-collector:4317`. gRPC supports metadata headers, TLS, deadlines, and HTTP/2-based transport mechanisms.

### OTLP/HTTP

OTLP/HTTP uses HTTP POST. Each signal has a default path:

| Signal | HTTP method | Default path |
|---|---|---|
| Traces | POST | /v1/traces |
| Metrics | POST | /v1/metrics |
| Logs | POST | /v1/logs |

The commonly used default port for OTLP/HTTP is 4318. Example traces request:

~~~http
POST /v1/traces HTTP/1.1
Host: otel-collector:4318
Content-Type: application/x-protobuf
Content-Encoding: gzip

<Protobuf payload>
~~~

In this example, `Content-Encoding` only appears when the payload is gzip-compressed. For uncompressed requests, omit this header. For Protobuf binary, the standard `Content-Type` is `application/x-protobuf`. If both the exporter and receiver support Protobuf JSON mapping, OTLP/HTTP can use `Content-Type: application/json`. Do not replace the Protobuf payload with custom-designed JSON; common Java OTLP exporters typically configure `http/protobuf`, and support for choosing JSON mapping depends on the implementation/version.

### Comparing the two transports

| Criterion | OTLP/gRPC | OTLP/HTTP |
|---|---|---|
| Transport | gRPC over HTTP/2 | HTTP POST |
| Common encoding | Protobuf binary | Protobuf binary |
| Default port | 4317 | 4318 |
| Routing | RPC service/method | Path per signal |
| Proxy/network | Requires proxy supporting gRPC/HTTP2 | Usually more compatible with HTTP infrastructure |
| Headers | gRPC metadata | HTTP headers |
| When to choose | Environments with solid gRPC support | Enterprise networks/proxies supporting HTTP only or needing simpler configuration |

Neither transport is always faster in every environment. Performance depends on batch size, network latency, TLS, proxies, compression, the Collector, and the backend. Measure in a production-like environment.

## Endpoints and per-signal configuration

OTLP has both a shared endpoint configuration and per-signal endpoint configurations. Distinguish between a base endpoint and a signal-specific endpoint:

- The shared OTLP/HTTP endpoint is usually a base URL; the exporter appends the signal path such as `/v1/traces`.
- Dedicated endpoints for traces/metrics/logs are usually used verbatim, so you must include the corresponding path when the protocol requires it.
- With gRPC, the endpoint is typically the server address, without appending HTTP signal paths to the URL.

Example using OTLP/HTTP with a base endpoint:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

The exporter appends the per-signal paths. If setting dedicated endpoints:

~~~bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://otel-collector:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://otel-collector:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://otel-collector:4318/v1/logs
~~~

Example using OTLP/gRPC:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Supported variable names and protocol values may depend on the OpenTelemetry Java SDK/Agent version. With common Java exporters, the usual values are `grpc` and `http/protobuf`. Verify the deployed version if you need less common settings or signal-specific endpoints.

## Timeouts, compression, and exporter options

Common options are typically configured via environment variables:

| Variable | Meaning | Example |
|---|---|---|
| OTEL_EXPORTER_OTLP_TIMEOUT | Maximum wait time for an export call, in milliseconds | 10000 |
| OTEL_EXPORTER_OTLP_COMPRESSION | Request compression if supported by the exporter | gzip |
| OTEL_EXPORTER_OTLP_HEADERS | Headers sent with the request | Authorization=Bearer%20token |
| OTEL_EXPORTER_OTLP_CERTIFICATE | CA certificate used to verify the TLS server | /etc/otel/ca.pem |
| OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE | Client certificate for mTLS | /etc/otel/client.crt |
| OTEL_EXPORTER_OTLP_CLIENT_KEY | Private key for the client certificate | /etc/otel/client.key |

Some options have signal-specific variables such as `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT`. Signal-specific settings typically override the shared value for that signal. Exact variable names and support should be checked against the running Java SDK/Agent version.

Do not place private keys or tokens in committed configuration files. Mount secrets at runtime, restrict read permissions, and maintain a rotation process. Gzip compression can reduce bandwidth at the cost of higher CPU; measure both sides before enabling it across all environments.

## Java/Spring Boot configuration

### Using environment variables with Java Agent or autoconfigure

A basic configuration sending traces, metrics, and logs to the Collector over OTLP/HTTP:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
~~~

This configures the exporters for the three signals. For logs to actually be emitted, the application still needs a `LogRecord` source, such as an OpenTelemetry appender for Logback/Log4j or the corresponding logging instrumentation. Enabling `OTEL_LOGS_EXPORTER` alone does not automatically capture every log event.

With Spring Boot using the Micrometer Tracing OTel bridge and Spring Boot's own properties, the tracing endpoint can be set via Boot properties. Do not assume `management.otlp.tracing.endpoint` and `OTEL_EXPORTER_OTLP_ENDPOINT` are interchangeable aliases for the same setting; they belong to two different configuration mechanisms. Choose one mechanism to own the pipeline and verify the effective configuration.

### Using the Java SDK directly

Example initializing a span exporter over OTLP/gRPC:

~~~java
OtlpGrpcSpanExporter spanExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(
        BatchSpanProcessor.builder(spanExporter).build()
    )
    .setResource(resource)
    .build();
~~~

With OTLP/HTTP:

~~~java
OtlpHttpSpanExporter spanExporter =
    OtlpHttpSpanExporter.builder()
        .setEndpoint("http://otel-collector:4318/v1/traces")
        .build();
~~~

The exporter classes reside in the OpenTelemetry Java OTLP exporter module. The examples only illustrate traces; metrics and logs have corresponding exporters/readers/processors. In Spring Boot, register the SDK/provider as a bean or use autoconfiguration managed by a single integration. Do not create a second SDK if the Java Agent or a starter already owns the provider the application is using.

## Headers and authentication

OTLP may require headers for authentication or tenant routing. With Java autoconfigure, headers can be configured via an environment variable:

~~~bash
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20example-token
~~~

The header format is a key/value list following the exporter's configuration rules. Escaping commas, equal signs, or special characters may differ between the shell and the exporter; use a secret manager or the platform's secure configuration mechanism rather than writing tokens directly into the repository.

With signal-specific endpoints, per-signal headers can be configured if supported by the exporter. Never send API keys or bearer tokens to untrusted endpoints. Verify that proxies do not log authorization headers in access logs.

## TLS, mTLS, and transport security

In production, OTLP should generally be transmitted over TLS. TLS protects data in transit and authenticates the server. With mutual TLS (mTLS), the client also presents a certificate so the server can authenticate the workload.

Items to verify:

- The endpoint uses `https` or the corresponding gRPC TLS configuration.
- The JVM trust store trusts the Collector/gateway certificate chain.
- The certificate hostname/SAN matches the endpoint.
- If using mTLS, the client certificate and private key are securely mounted.
- Certificate rotation does not require embedding private keys in images or source control.
- Proxies/load balancers preserve HTTP/2 properly when using gRPC.

Only disable certificate verification or use insecure transport in isolated development environments. Do not use an insecure configuration as a production default just to work around certificate errors.

## Compression and batch size

OTLP can use gzip compression to reduce bytes transmitted over the network. With HTTP, requests can use `Content-Encoding: gzip`; with gRPC, compression is negotiated via gRPC mechanisms. The Java exporter supports compression configuration depending on version.

Compression reduces bandwidth but consumes CPU. Large batches can reduce request counts but increase temporary memory usage and latency before data is sent. Batches that are too small increase connection and request overhead.

When tuning, observe concurrently:

- Number of spans/metrics/log records per batch.
- Payload size before and after compression.
- CPU usage of the application and Collector.
- Export latency, queue size, and retry count.
- Number of records dropped when the queue is full or on shutdown.

Do not size batches solely based on the proxy's maximum payload size. You must account for receiver limits, memory limiters, queues, and the actual data size of each signal.

## Timeouts, retries, and transport errors

Exports can fail due to temporary Collector unavailability, network interruptions, timeouts, rate limits, or invalid payloads. Exporters typically use timeouts and retry policies with backoff to handle transient errors.

Error classification:

| Scenario | Examples | Handling |
|---|---|---|
| Transient error | Collector unavailable, HTTP 503, gRPC UNAVAILABLE | Retry with backoff, bounding total time and queue |
| Overload | HTTP 429, gRPC RESOURCE_EXHAUSTED | Reduce rate, honor Retry-After if present, check capacity |
| Timeout | Request exceeds deadline or slow network | Check batch size, timeout, Collector, and network |
| Data error | Payload fails schema validation or invalid request | Do not retry blindly; fix instrumentation or version mismatch |
| Authentication error | HTTP 401/403 or gRPC UNAUTHENTICATED/PERMISSION_DENIED | Check tokens, certificates, headers, and permissions |

Retries can resend a request if the client does not receive the response even though the server already processed it. Backends and pipelines must tolerate at-least-once delivery across transport boundaries; do not assume every exporter/receiver provides exactly-once delivery.

`BatchSpanProcessor`, metric readers, and `LogRecordProcessor` have their own queues, flush schedules, and limits. When a queue fills up, telemetry may be dropped. Monitor exporter errors and dropped data, and invoke shutdown/close properly to flush remaining data when the application stops.

## Partial success

An OTLP response can indicate that a request was partially processed. For example, a receiver accepts most spans but rejects a few, or some metric/log records are invalid. A partial success response includes fields describing the rejected count and an error message.

Partial success differs from a transport error:

- The request reached the receiver and was partially processed.
- The response may still be a success at the HTTP/gRPC layer.
- The exporter must not retry the request merely because the response reports partial success; the receiver has already acknowledged processing the request, and retrying could duplicate the accepted portion.
- The rejected count and error message should be monitored to find why data was dropped.

If the Collector reports partial success, check receiver/processor and backend logs. Some records may have been rejected due to limits, invalid data, or conversion errors. Do not look only at HTTP status 200 and conclude all telemetry was received.

With OTLP/HTTP, a successful response typically uses HTTP 200 and may carry a Protobuf Export response (or JSON mapping if supported by both ends). With gRPC, a successful RPC may contain a `partial_success` field in the response message. Inspect both the status code and the response content; partial success is not the same as a retryable transport error response.

## Configuring the OTLP receiver in the Collector

The Collector must enable a receiver matching the transport used by the application. Example enabling both gRPC and HTTP:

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
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

This example uses the `debug` exporter to inspect data in a development environment. In production, replace it with an exporter suitable for the backend and configure authentication/TLS. Binding `0.0.0.0` allows the Collector to listen on network interfaces inside the container/host; combine it with firewalls, network policies, and authentication to restrict access sources.

If the Collector runs on the same container network, applications usually call the Collector's service DNS name such as `otel-collector`, rather than `localhost`, because `localhost` inside a container refers to the application container itself. If the Collector runs on the same host, choose an address reachable from the JVM.

## Diagnosing when an exporter fails to send data

Check in order:

1. **SDK:** confirm the signal is generated and the exporter is registered.
2. **Endpoint:** verify host, port, path, and protocol.
3. **Network:** check DNS, routing, firewall, proxy, and container network.
4. **TLS/auth:** check certificate chain, hostname, token, and headers.
5. **Receiver:** confirm the Collector has enabled the corresponding OTLP protocol and is listening on the right interface.
6. **Pipeline:** confirm the receiver is wired into the pipeline for the right signal.
7. **Processor:** check whether filter, transform, memory limiter, or sampling is dropping data.
8. **Target exporter:** confirm the backend exporter is functioning and has write permissions.
9. **Response:** inspect status, partial success, retries, and error messages.

Common symptoms:

| Symptom | Possible cause | Check |
|---|---|---|
| Connection refused | No receiver listening or wrong port | Collector endpoint and port 4317/4318 |
| HTTP 404 | Wrong signal path or reverse proxy stripped path | `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| HTTP 415 | Content-Type/encoding not supported by receiver | Protobuf or JSON mapping per exporter/receiver |
| HTTP 401/403 | Missing or invalid credentials | Headers, token, auth extension |
| TLS handshake failure | Certificate, trust store, hostname, or protocol | CA chain, SAN, and TLS config |
| gRPC UNAVAILABLE | Collector/network/proxy unreachable | DNS, port, HTTP/2, receiver |
| Export timeout | Large batch, overloaded Collector, or slow network | Timeout, queue, CPU, memory, and payload |
| Partial success | Some records rejected by receiver/processor | Rejected count, error message, and Collector logs |
| Only one signal missing | Pipeline or exporter for that signal not enabled | Separate traces/metrics/logs pipelines |

## Testing OTLP end-to-end

An integration test should verify from the SDK to the Collector:

- Create a span with an easily identifiable name and attribute.
- Record a metric measurement with a deterministic value.
- Emit a `LogRecord` if the Logs SDK/appender is configured.
- Export using the intended transport: gRPC or HTTP.
- Verify the Collector receives the expected signal and Resource.
- Check trace/span context, metric unit/temporality, and log severity/body.
- Send large payloads or increase load to observe batching, timeouts, and queues.
- Temporarily stop the Collector in staging to verify retry and shutdown behavior.

Do not only check whether the TCP port is open. The port can be open while the path, protocol, TLS, or pipeline is still misconfigured. Verify that an actual record flows through the receiver and reaches the target exporter.

## Checklist for selecting and operating OTLP

- Choose OTLP/gRPC or OTLP/HTTP based on network/proxy capabilities and exporter support.
- Use Protobuf binary as the supported default; only select JSON when both ends confirm support for Protobuf JSON mapping.
- Use the standard ports 4317 for gRPC and 4318 for HTTP unless configured otherwise.
- With HTTP, verify `/v1/traces`, `/v1/metrics`, and `/v1/logs` paths.
- Distinguish base endpoints from signal-specific endpoints.
- Configure headers and credentials through a secret manager.
- Use TLS/mTLS in production and manage certificate rotation.
- Weigh gzip against CPU, bandwidth, and payload size.
- Tune batches, timeouts, and retries according to application/Collector capacity.
- Monitor partial success and rejected record counts.
- Verify receivers, processors, and exporters separately for each signal.
- Ensure shutdown flushes remaining data in queues.
- Test end-to-end with real records instead of only checking open ports.

OTLP provides a unified protocol for transporting traces, metrics, and logs from the OpenTelemetry SDK to a Collector or backend. Protobuf defines the structured data model; gRPC and HTTP provide two transports with different endpoints and operational characteristics. When protocol, encoding, paths, TLS, headers, and retries are configured properly—and partial success and queues are monitored—Java/Spring Boot applications can ship telemetry reliably and diagnose issues cleanly across the entire observability pipeline.
