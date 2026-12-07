# Choosing the OTLP Protocol and Comparing Defaults by Integration Method

A Java/Spring Boot application can send traces, metrics, and logs to the OpenTelemetry Collector using the OpenTelemetry Protocol (OTLP). Two common transports are **OTLP/gRPC** and **OTLP/HTTP with Protobuf**. Both carry data using the OpenTelemetry model, but differ in port, endpoint formatting, network requirements, and SDK configuration.

Protocol selection should be based on how the application initializes telemetry. The OpenTelemetry Java Agent and SDK autoconfigure typically use shared OTLP settings via `OTEL_EXPORTER_OTLP_*` variables. Spring Boot Actuator can export metrics via the Micrometer OTLP registry using `management.otlp.metrics.export.*` properties, which have their own endpoint and defaults. An application configuring the SDK in Java code selects the gRPC or HTTP exporter directly. Therefore, do not copy an endpoint from one integration method to another without checking the protocol and signal path.

## 1. OTLP Keeps the Data Model, Changes the Transport

OTLP defines how traces, metrics, and logs are represented and transmitted. Data still carries Resource, attributes, timestamps, span context, metric data points, or log records. The transport determines how the payload is sent to the receiver.

```mermaid
flowchart LR
    A[Java / Spring Boot] --> B[OpenTelemetry SDK or Micrometer registry]
    B --> C{OTLP Transport}
    C -->|gRPC| D[Collector OTLP gRPC receiver :4317]
    C -->|HTTP Protobuf| E[Collector OTLP HTTP receiver :4318]
    D --> F[Collector pipelines]
    E --> F
    F --> G[Traces backend]
    F --> H[Metrics backend]
    F --> I[Logs backend]
```

OTLP/gRPC and OTLP/HTTP are not two different observability data formats. They are two OTLP transports. A Collector can enable one or both receivers; the application and receiver must agree on protocol, address, TLS, and authentication.

## 2. OTLP/gRPC

OTLP/gRPC uses gRPC and Protobuf to send telemetry over HTTP/2. The common default port for the Collector's OTLP gRPC receiver is `4317`. An endpoint usually looks like:

```text
http://otel-collector:4317
```

With gRPC, the endpoint is the receiver address. Do not append `/v1/traces`, `/v1/metrics`, or `/v1/logs` to the URL as done in HTTP configuration. Each signal type is distinguished inside the gRPC request payload.

### When to Choose gRPC

gRPC fits when infrastructure supports HTTP/2 end-to-end and the Collector exposes a gRPC receiver. OpenTelemetry Java SDK autoconfigure typically defaults to gRPC; Java Agent 2.x defaults to HTTP/Protobuf, so specify the protocol explicitly if you want the Agent to send over gRPC. Some systems benefit from gRPC streaming and framing, though actual performance depends on payload, batching, network, proxies, and backend; do not choose it purely on the assumption that gRPC is always faster than HTTP.

Items to verify:

- Load balancers, ingress, or service mesh allow HTTP/2 and gRPC traffic to the Collector.
- Port `4317` is open in the direction from application to Collector.
- TLS, certificates, and authentication are compatible with the gRPC receiver.
- Network proxies do not block or rewrite gRPC traffic in a way that breaks requests.

If a proxy only supports HTTP/1.1 or handles gRPC poorly, the application might connect to the host while exports still fail. In that case, reconfigure the proxy or consider OTLP/HTTP.

## 3. OTLP/HTTP with Protobuf

OTLP/HTTP sends Protobuf payloads using HTTP POST. The common default port for the Collector's OTLP HTTP receiver is `4318`. Each signal has its own path:

| Signal | OTLP/HTTP Path |
|---|---|
| Traces | `/v1/traces` |
| Metrics | `/v1/metrics` |
| Logs | `/v1/logs` |

Example full endpoint for traces:

```text
http://otel-collector:4318/v1/traces
```

OTLP/HTTP Protobuf is often more convenient when networks and proxies are designed for standard HTTP traffic. It can route through HTTP ingress or gateways as long as they preserve POST method, content type, body, and the required paths. Confirm that proxies do not strip headers, enforce overly small body limits, or time out requests before the Collector finishes receiving a batch.

Do not confuse OTLP/HTTP Protobuf with JSON. The default payload for the HTTP protocol in the OpenTelemetry Java exporters discussed here is Protobuf. Some ecosystems or tools may support other encodings depending on version; check the capabilities of the actual exporter and receiver.

## 4. Comparing the Two Transports

| Criterion | OTLP/gRPC | OTLP/HTTP Protobuf |
|---|---|---|
| Transport | gRPC over HTTP/2 | HTTP POST |
| Common Collector port | `4317` | `4318` |
| Signal paths | Do not append `/v1/...` to endpoint | `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| Traversal through standard HTTP proxies | Requires HTTP/2 & gRPC proxy support | Usually easier if proxies allow POST and Protobuf bodies |
| Java exporter config | OTLP gRPC exporter or `protocol=grpc` | OTLP HTTP exporter or `protocol=http/protobuf` |
| Key considerations | HTTP/2, gRPC, TLS, and ingress | Paths, HTTP headers, body size, and timeouts |

No single protocol fits every environment. If the internal network reliably supports gRPC and the Collector accepts gRPC, keeping gRPC works well. If applications traverse HTTP gateways supporting only standard HTTP, OTLP/HTTP Protobuf is typically easier to operate. Measure real load and verify transport reliability before standardizing system-wide.

## 5. Comparing Defaults of Java Agent and SDK Autoconfigure

OpenTelemetry Java Agent and SDK autoconfigure read standard `OTEL_EXPORTER_OTLP_*` properties or corresponding system properties. Default values depend on the integration method and version. Under current OpenTelemetry Java defaults, SDK autoconfigure defaults to `grpc`, whereas OpenTelemetry Java Agent 2.x and OpenTelemetry Spring Boot Starter default to `http/protobuf`. The default endpoint follows the corresponding protocol.

| Integration Method | Common Default Protocol | Corresponding Default Endpoint |
|---|---|---|
| OpenTelemetry Java SDK autoconfigure | `grpc` | `http://localhost:4317` |
| OpenTelemetry Java Agent 2.x | `http/protobuf` | `http://localhost:4318` |
| OpenTelemetry Spring Boot Starter | `http/protobuf` | `http://localhost:4318` |

These defaults apply to the integrations listed above and can change across versions. In particular, do not infer the Java Agent's default from SDK autoconfigure just because the agent uses the SDK underneath. In deployments, declare both protocol and endpoint explicitly to avoid version- or packaging-dependent behavior.

Example configuring Java Agent or SDK autoconfigure to send all three signals over gRPC:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

To use OTLP/HTTP Protobuf:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

When using HTTP with a shared endpoint, the SDK appends signal paths such as `/v1/traces`, `/v1/metrics`, and `/v1/logs`. If configuring separate per-signal endpoints, each signal-specific endpoint must include its full signal path.

### Shared Endpoint and Signal-Specific Endpoints

You can configure a shared endpoint:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Or configure each signal separately:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://metrics-gateway:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://logs-gateway:4318/v1/logs
```

A signal-specific endpoint takes higher precedence than the shared endpoint for that signal. With OTLP/HTTP, a signal-specific endpoint is used as the full URL; do not rely on the SDK appending the path again. This is a common cause of malformed URLs like `/v1/traces/v1/traces` or requests hitting the root path rejected by the receiver.

When specifying a shared HTTP endpoint, do not include `/v1/traces` in the shared endpoint if the SDK appends signal paths automatically. When using a per-signal endpoint, specify the exact path for that signal.

### Headers, TLS, and Authentication

Some Collectors or gateways require authentication headers. Java Agent and SDK autoconfigure support shared or per-signal OTLP headers depending on version:

```bash
OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer ${OTLP_TOKEN}"
```

This illustrates how headers are passed; the token must come from a secret store or platform secret manager. Never hard-code real tokens into images, source code, public manifests, or logs.

For TLS, configure certificates and server verification according to Collector/gateway requirements. When using a private CA or mutual TLS, check the certificate properties supported by your exporter version. Never disable TLS verification in production as a quick fix for certificate errors; fix the trust chain, hostname, or client certificate configuration instead.

## 6. Spring Boot Actuator and Micrometer OTLP Registry Have Separate Configuration

Spring Boot Actuator can export metrics through the Micrometer OTLP registry. This is a Micrometer export path with its own configuration, and it does not imply all OpenTelemetry SDK traces, metrics, and logs share that same endpoint.

Example Micrometer OTLP metrics exporter configuration:

```yaml
management:
  otlp:
    metrics:
      export:
        url: http://otel-collector:4318/v1/metrics
        step: 30s
```

The `management.otlp.metrics.export.url` property sets the URL for the Micrometer OTLP metrics registry. In Spring Boot/Micrometer versions supporting this setting, a common default is `http://localhost:4318/v1/metrics`, with a common default export step of one minute. Check reference documentation for your exact Spring Boot and Micrometer versions before relying on defaults.

This Micrometer export path typically uses OTLP/HTTP and handles only metrics. It is not governed by `OTEL_EXPORTER_OTLP_PROTOCOL` in the way OpenTelemetry Java Agent/SDK autoconfigure is. Thus, an application might have:

- Traces sent by the Java Agent via OTLP/gRPC to port `4317`.
- Micrometer metrics sent by Actuator via OTLP/HTTP to `/v1/metrics` on port `4318`.
- Logs forwarded through a logging appender or separate log pipeline.

This architecture can work cleanly as long as the Collector opens both receivers and pipelines receive the intended signals. However, align Resource attributes and ensure two paths are not exporting the same metric simultaneously.

If you want metrics routed through the OpenTelemetry SDK instead of the Micrometer OTLP registry, select the appropriate bridge or instrumentation and configure `MeterProvider`/metric exporter. Do not enable both paths for the same meters unintentionally.

## 7. Configuration When Initializing the OpenTelemetry Java SDK Manually

When the application manages the SDK in code, select the appropriate exporter class rather than only changing the endpoint. Example trace exporters:

```java
OtlpGrpcSpanExporter grpcExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

OtlpHttpSpanExporter httpExporter =
    OtlpHttpSpanExporter.builder()
        .setEndpoint("http://otel-collector:4318/v1/traces")
        .build();
```

These are two alternatives for a traces pipeline. Pick one exporter and attach it to `BatchSpanProcessor` in `SdkTracerProvider`. For metrics, use a metric exporter with `MetricReader`; for logs, use a log exporter with `LogRecordProcessor`. Do not use `SpanExporter` to export metrics or logs.

Example attaching the gRPC exporter to the provider:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(
        BatchSpanProcessor.builder(grpcExporter).build())
    .setResource(resource)
    .build();
```

If choosing HTTP, replace `grpcExporter` with `httpExporter`. When configuring the SDK manually, endpoint, TLS, headers, timeout, and retry settings must be set on the exporter's builder or configuration. Standard environment variables apply automatically only when the application uses SDK autoconfigure or an integration that reads them.

## 8. Enabling Matching Receivers in the OpenTelemetry Collector

The Collector must expose the transport used by the application. Both gRPC and HTTP can be enabled on the same OTLP receiver:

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
```

This example uses the `debug` exporter to confirm data reaches the Collector in a test environment. In real deployments, replace it with backend exporters and configure appropriate TLS/authentication. Endpoint `0.0.0.0` listens on all container interfaces; restrict exposed ports to the required network scope and apply firewall/network policies. If only local connections are needed, bind to loopback.

If the Collector enables only `grpc`, HTTP/protobuf applications cannot send to that receiver. If it enables only `http`, gRPC exporters will fail. Opening both receivers simplifies migration, though it is optional if the entire system standardizes on one protocol.

## 9. Choosing a Protocol by Deployment Environment

When deciding on an OTLP standard across services, evaluate the following factors:

| Condition | Recommendation |
|---|---|
| Internal network reliably supports HTTP/2 and gRPC | OTLP/gRPC is a good fit |
| Ingress/proxy supports only standard HTTP | Prefer testing OTLP/HTTP Protobuf |
| Backend or gateway supports only one transport | Use the transport supported by the receiver |
| Need to route traces, metrics, and logs to different gateways | Configure per-signal endpoints |
| Need simple configuration across many services | Use a shared endpoint and uniform protocol if infrastructure permits |
| Using Spring Boot's Micrometer OTLP metrics registry | Configure Micrometer's dedicated URL, typically HTTP `/v1/metrics` |

In multi-service systems, you can standardize on one transport for Java Agent/SDK and let the Collector forward data to backends. If some components still use the Micrometer OTLP registry, document their separate export path clearly for operations and troubleshooting.

## 10. Common Configuration Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `connection refused` on port `4317` | Collector has not opened gRPC receiver or wrong host/port | Check receiver and network policy |
| HTTP `404` on `/v1/traces` | Wrong path or HTTP receiver not enabled | Check full URL and OTLP HTTP receiver |
| HTTP `415 Unsupported Media Type` | Content type or payload unsupported by receiver | Confirm exporter uses compatible OTLP/HTTP Protobuf |
| gRPC `UNAVAILABLE` | Collector not listening for gRPC, proxy, or HTTP/2 issue | Check port, gRPC routing, and HTTP/2 |
| Only traces appear | Only traces exporter configured or metrics/logs pipelines disabled | Check each provider/reader/processor and Collector pipeline |
| HTTP calls `/v1/traces/v1/traces` | Shared endpoint already includes path while SDK appends path | Use base endpoint or per-signal endpoint with full path, never mix both |
| `401` or `403` | Missing or incorrect auth header | Check headers and credentials in secret store |
| TLS handshake error | CA, hostname, client certificate, or TLS mode mismatch | Check trust chain and TLS config on both ends |
| Micrometer metrics do not follow Java Agent protocol | Micrometer registry has its own endpoint/protocol settings | Check `management.otlp.metrics.export.*` |

Do not switch protocols simply because telemetry does not show up. First identify which component emits data, which exporter is initialized, which protocol is active, and which receiver is listening. A single application can have multiple pipelines with different endpoints.

## 11. End-to-End OTLP Verification Workflow from App to Backend

Verify a deployment using this sequence:

1. Identify telemetry sources: Java Agent, SDK autoconfigure, manual SDK, or Micrometer OTLP registry.
2. Document the protocol, host, port, and full endpoint for each signal.
3. Verify the Collector enables the right receivers and ports; confirm traces, metrics, and logs pipelines reference the matching receiver.
4. Send a test request to generate a span, record an easily recognizable metric value, and emit a log record if the logs pipeline is enabled.
5. Check application exporter logs and Collector logs/telemetry to verify the receiver ingested data.
6. Confirm the backend preserves `service.name`, Resource attributes, trace context, metric attributes, and required log fields.
7. Simulate a paused Collector or slow network to observe timeouts, retries, batch queues, and dropped telemetry.
8. Restart the application and confirm shutdown/flush avoids losing buffered data beyond accepted limits.

To inspect HTTP endpoints, check request paths and status codes at the gateway or Collector. For gRPC, check RPC status codes, HTTP/2 errors, and receiver logs. A successful TCP connection does not prove OTLP payloads were accepted; confirm the Collector receives the exact signal and the pipeline processes it.

## 12. Configuration Principles

Choose OTLP/gRPC when infrastructure supports HTTP/2 and the gRPC receiver; choose OTLP/HTTP Protobuf when integrating over standard HTTP paths or HTTP-only gateways. With Java Agent and SDK autoconfigure, explicitly declare `OTEL_EXPORTER_OTLP_PROTOCOL` alongside the matching endpoint. With Micrometer OTLP registry in Spring Boot, configure `management.otlp.metrics.export.url` and export interval for your version. With manual SDK configuration, choose the matching exporter class and attach it to each signal's pipeline.

When defaults are verified against the integration method, endpoints are not confused between gRPC and HTTP ports, and the Collector enables the right receivers, traces, metrics, and logs can be transported consistently to the observability system. This provides the foundation for verifying Resource, sampling, and signal correlation across the entire Java/Spring Boot application.
