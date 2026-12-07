# Base Endpoints, Per-Signal Endpoints, and HTTP Paths

The OpenTelemetry SDK can export traces, metrics, and logs via OTLP to a Collector or another OTLP receiver. When configuring exporters, you must distinguish between a **shared base endpoint** and a **per-signal dedicated endpoint**. These two configuration styles follow different path-handling rules, especially when using OTLP/HTTP.

With OTLP/HTTP, the base endpoint is a root URL; the exporter automatically appends the per-signal path such as `/v1/traces`, `/v1/metrics`, or `/v1/logs`. By contrast, a dedicated endpoint like `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` is used verbatim: the application must provide the full target path. Confusing these two rules often causes requests to hit the wrong route, receive HTTP 404, or land on a proxy path with no matching receiver.

## 1. OTLP and the three signal types

OTLP (OpenTelemetry Protocol) is the protocol for transmitting telemetry between the SDK/exporter and the receiving system. The three primary signals have separate HTTP routes:

| Signal | Default OTLP/HTTP path | Data |
|---|---|---|
| Traces | `/v1/traces` | ResourceSpans, ScopeSpans, and Spans |
| Metrics | `/v1/metrics` | ResourceMetrics, ScopeMetrics, and Metric data points |
| Logs | `/v1/logs` | ResourceLogs, ScopeLogs, and LogRecords |

Because each signal has its own route, a single base HTTP endpoint can serve all three signals. The exporter knows which data type it is sending and selects the right path. When each signal needs to go to a different receiver or route, a separate endpoint can be configured per signal.

```mermaid
flowchart TD
    A[OpenTelemetry SDK] --> B[OTLP exporters]
    B --> T[Traces]
    B --> M[Metrics]
    B --> L[Logs]
    T --> TT[POST /v1/traces]
    M --> MM[POST /v1/metrics]
    L --> LL[POST /v1/logs]
    TT --> C[OTLP HTTP receiver / Collector]
    MM --> C
    LL --> C
```

These paths are OTLP/HTTP routes. With OTLP/gRPC, the exporter invokes the corresponding RPC service/method; it does not append HTTP paths like `/v1/...` to a gRPC endpoint.

## 2. Shared base endpoint

`OTEL_EXPORTER_OTLP_ENDPOINT` is the shared endpoint configuration for OTLP exporters. For HTTP protocols, this is a base URL. The SDK appends the standard path for each signal to that URL.

Example OTLP/HTTP configuration:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Requests will be sent to:

```text
Traces  -> POST http://otel-collector:4318/v1/traces
Metrics -> POST http://otel-collector:4318/v1/metrics
Logs    -> POST http://otel-collector:4318/v1/logs
```

If the Collector sits behind a reverse proxy with an `/otel` prefix, the base endpoint can be:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://observability.example.com/otel
```

The exporter appends the per-signal route after the base path, such as `/otel/v1/traces`. The reverse proxy must route those paths to the corresponding OTLP/HTTP receiver.

Use a clear base URL and avoid manually adding `/v1/traces` to the shared base endpoint. If you place one signal's route in the base endpoint, the exporter may append the route again and produce an invalid URL like `/v1/traces/v1/metrics`.

## 3. Dedicated per-signal endpoints

OpenTelemetry supports dedicated endpoints for traces, metrics, and logs:

- `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`
- `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT`
- `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT`

These dedicated settings take precedence over the shared base endpoint. With OTLP/HTTP, the dedicated endpoint value is used verbatim; the exporter does not automatically append `/v1/traces`, `/v1/metrics`, or `/v1/logs`.

Example:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://trace-gateway.example.com/otlp/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=https://metrics-gateway.example.com/otlp/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=https://logs-gateway.example.com/otlp/v1/logs
```

Each endpoint already includes the full route for its signal. Use this approach when traces, metrics, and logs flow through different gateways, clusters, or pipelines.

### Precedence rules

| Setting | Role | Usage |
|---|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Shared base endpoint | Base URL for HTTP; the exporter appends per-signal routes |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Dedicated traces endpoint | Overrides shared endpoint for traces; HTTP uses the exact configured URL |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` | Dedicated metrics endpoint | Overrides shared endpoint for metrics; HTTP uses the exact configured URL |
| `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` | Dedicated logs endpoint | Overrides shared endpoint for logs; HTTP uses the exact configured URL |

Example setting a base endpoint and overriding only traces:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://trace-gateway.example.com/otlp/v1/traces
```

Result:

- Traces are sent to the declared dedicated URL without appending `/v1/traces`.
- Metrics continue to be sent to `http://otel-collector:4318/v1/metrics`.
- Logs continue to be sent to `http://otel-collector:4318/v1/logs`.

This is useful when only one signal needs to go through a separate gateway or receiver.

## 4. Distinguishing OTLP/HTTP from OTLP/gRPC

OTLP supports transport over HTTP and gRPC. The endpoint must match the protocol exposed by the Collector receiver.

| Characteristic | OTLP/HTTP | OTLP/gRPC |
|---|---|---|
| Protocol config | `http/protobuf` | `grpc` |
| Common Collector port | `4318` | `4317` |
| Signal route | `/v1/traces`, `/v1/metrics`, `/v1/logs` | Protocol-defined RPC methods |
| Base endpoint | Base URL; HTTP exporter appends signal route | gRPC service address; does not append `/v1/...` HTTP routes |
| Per-signal endpoint | Must provide full URL including route | Configures target address per gRPC exporter semantics; do not add HTTP routes |
| Ease of routing via HTTP reverse proxy | Often more direct if proxy supports POST/protobuf | Proxy must properly support HTTP/2 and gRPC |

Example OTLP/gRPC:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

With gRPC, the exporter invokes OTLP RPCs such as `TraceService` `Export`, `MetricsService` `Export`, and `LogsService` `Export`. Do not configure a gRPC endpoint as `http://otel-collector:4317/v1/traces`; that string is an OTLP/HTTP route, not how gRPC RPCs are addressed.

Ports `4317` and `4318` are common Collector defaults, though actual deployments can vary. Confirm which interface, port, and protocol the receiver is listening on.

## 5. Configuring endpoints with Java system properties

The Java agent and SDK autoconfigure generally support both environment variables and system properties following OpenTelemetry configuration conventions. System properties use dots and lowercase:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -Dotel.service.name=checkout-api \
  -jar checkout-service.jar
```

Per-signal endpoints take the form:

```bash
-Dotel.exporter.otlp.traces.endpoint=https://trace-gateway.example.com/otlp/v1/traces
-Dotel.exporter.otlp.metrics.endpoint=https://metrics-gateway.example.com/otlp/v1/metrics
-Dotel.exporter.otlp.logs.endpoint=https://logs-gateway.example.com/otlp/v1/logs
```

Exact property names and support may depend on the Java agent/SDK version. When using a Spring Boot starter or manually configuring exporters via Java builders, determine where the integration reads its configuration; not every Spring property maps automatically to an OTLP exporter.

## 6. Configuring endpoints directly with Java builders

When creating exporters manually, the endpoint is set on the exporter builder. With OTLP/HTTP, an exporter's dedicated endpoint must be the full URL for that signal.

Example traces via OTLP/HTTP:

```java
import io.opentelemetry.exporter.otlp.http.trace.OtlpHttpSpanExporter;
import io.opentelemetry.sdk.trace.export.SpanExporter;

SpanExporter spanExporter = OtlpHttpSpanExporter.builder()
        .setEndpoint("https://trace-gateway.example.com/otlp/v1/traces")
        .build();
```

With OTLP/gRPC:

```java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.export.SpanExporter;

SpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();
```

These builders illustrate exporters for traces. Metrics and logs have corresponding exporters; each exporter must be wired into the appropriate provider/reader/processor. When configured manually, no environment variable automatically alters the builder's endpoint unless the application explicitly reads and applies it.

If the application already uses the Java agent or a starter that autoconfigures exporters, do not create an additional manual exporter just to override the endpoint without reviewing overall SDK ownership. Use one consistent configuration mechanism.

## 7. Paths behind a reverse proxy or gateway

In production environments, the Collector may not be exposed directly. Requests pass through an ingress, API gateway, or reverse proxy with a path prefix. Distinguish:

1. External path prefix, for example `/observability`.
2. Per-signal OTLP/HTTP route, for example `/v1/traces`.
3. Upstream route that the proxy forwards to the Collector.

Example where a proxy exposes `/observability/v1/traces` externally and forwards to `/v1/traces` on the Collector:

```text
Exporter URL:
https://telemetry.example.com/observability/v1/traces

Reverse proxy:
/observability/v1/traces  ->  http://otel-collector:4318/v1/traces
```

If using a shared base endpoint:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://telemetry.example.com/observability
```

The HTTP exporter automatically appends `/v1/traces`, producing `/observability/v1/traces`. If using a dedicated endpoint for traces, declare it in full:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://telemetry.example.com/observability/v1/traces
```

Do not set the dedicated endpoint to only `https://telemetry.example.com/observability` expecting the exporter to append `/v1/traces`; dedicated endpoints are used verbatim.

The proxy must forward the POST body, content type, and valid OTLP responses. If the proxy rewrites paths, check the external path and upstream path independently. With gRPC, the proxy must support HTTP/2 and gRPC; HTTP `/v1/...` rewrite rules do not apply to gRPC RPCs.

## 8. Matching Collector receiver configuration

The Collector must enable a receiver with the right protocol and port. Example minimal configuration for OTLP/gRPC and OTLP/HTTP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: []
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: []
      exporters: [debug]
```

This example illustrates the receiver and pipelines; a real configuration needs backend-appropriate exporters, necessary processors, TLS/authentication, and resource limits. Do not expose the receiver on all interfaces if network policy requires accepting traffic only from internal networks or a sidecar.

If the receiver only enables `grpc`, an HTTP exporter targeting port 4318 will fail. If it only enables `http`, a gRPC exporter targeting port 4317 will fail. Application-side endpoint settings and Collector-side receiver settings must match in protocol.

## 9. Headers, authentication, and TLS

When a Collector or gateway requires authentication, exporters may need to send headers. Both shared and per-signal configurations may be supported depending on the SDK/exporter. Never place tokens or API keys in configuration files committed to a repository.

Illustrative header environment variable example:

```bash
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20example-token
```

Actual header values must follow the encoding syntax required by the exporter. Protect environment variables using a secret manager or the deployment platform's secret mechanism. Never print authentication headers to startup logs or debug logs.

With TLS, use `https://` for OTLP/HTTP or the corresponding TLS configuration for gRPC. Ensure the certificate chain, hostname/SAN, and trust store are aligned. With mTLS, the exporter needs a client certificate/key and the Collector/proxy must require and verify the client certificate. Specific TLS settings may vary across the Java agent, SDK autoconfigure, and exporter builders; follow documentation for your exact version.

## 10. Per-signal endpoints can route data to different destinations

Dedicated endpoints allow separate routing, such as traces going to a trace gateway, metrics to a metrics gateway, and logs to a log pipeline. This is helpful when each signal has a different backend, retention policy, or access control.

However, splitting endpoints increases operational configuration overhead:

- Each destination needs its own DNS, TLS, authentication, and network policy.
- Each pipeline must be monitored for export errors and ingestion latency.
- One signal may reach its backend while another fails.
- Endpoint changes must be rolled out consistently across instances.

If a single Collector can receive all three signals and route them to their respective backends, a shared base endpoint is usually simpler. Only split endpoints when there is a clear architectural or security requirement.

## 11. Common configuration errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| HTTP 404 at `/v1/traces/v1/traces` | A signal path was included in the base endpoint, so the exporter appended it again | Set the base endpoint to only the base URL or use a full dedicated endpoint |
| HTTP 404 at `/` | Dedicated endpoint is missing `/v1/{signal}` | Add the full route to the dedicated endpoint |
| HTTP 404 through ingress | Reverse proxy is not routing the path prefix or rewrote it incorrectly | Compare external URL and upstream path |
| HTTP 415 Unsupported Media Type | Receiver/proxy does not accept OTLP content type or protocol mismatch | Verify `http/protobuf`, receiver, and proxy |
| Connection refused on 4318 | Collector has not enabled OTLP/HTTP or wrong port | Check receiver and listening port |
| gRPC UNAVAILABLE on 4317 | gRPC receiver not enabled, network/TLS, or HTTP/2 proxy error | Check gRPC receiver, DNS, TLS, and proxy |
| Traces work but metrics/logs are missing | Only traces endpoint/receiver configured or pipeline missing signal | Check per-signal endpoints, exporters, and Collector pipelines |
| Dedicated endpoint does not use base path as expected | Signal-specific endpoints are used verbatim | Specify the full path in the dedicated endpoint |
| 401/403 | Missing or invalid auth headers/credentials | Check secrets, header syntax, and gateway permissions |
| TLS handshake failure | Certificate, hostname, trust store, or mTLS mismatch | Verify certificate chain and TLS settings on both ends |

## 12. Endpoint verification procedure

When a signal does not reach the Collector, check in order:

1. Determine whether the exporter is using OTLP/gRPC or OTLP/HTTP.
2. Determine the effective endpoint: is a signal-specific setting overriding the shared endpoint?
3. For HTTP, determine the final URL after path appending; for dedicated endpoints, do not expect automatic path appending.
4. Check whether the Collector enables a receiver with the right protocol, port, and interface.
5. If a proxy is present, inspect the external path, rewrite rules, and upstream path.
6. Check DNS, network policies, TLS, and authentication.
7. Check Collector receiver logs/metrics and the corresponding signal pipeline.
8. Confirm the backend receives the expected Resource and signal data.

You can test an HTTP endpoint using a test request with a valid OTLP payload from a test environment. An empty request or malformed payload may receive a 400 error even when routing and connectivity succeed; distinguish routing errors, protocol errors, and payload errors. Do not use `curl` with a dummy body to conclude that the exporter or Collector pipeline is fully operational.

## Configuration checklist

- [ ] Choose OTLP/gRPC or OTLP/HTTP and configure the protocol explicitly.
- [ ] When using a shared base endpoint with HTTP, set only the base URL; the exporter appends `/v1/traces`, `/v1/metrics`, `/v1/logs`.
- [ ] When using per-signal dedicated endpoints with HTTP, provide the full URL including the corresponding route.
- [ ] Remember that dedicated endpoints take precedence over the base endpoint and are used verbatim.
- [ ] Do not add `/v1/{signal}` to the shared base endpoint.
- [ ] Do not add HTTP `/v1/...` routes to a gRPC endpoint.
- [ ] Ensure the Collector enables the matching receiver, port, and protocol.
- [ ] When behind a reverse proxy, verify path prefixes and upstream rewrites.
- [ ] Configure TLS, authentication, and secrets per platform policy.
- [ ] Verify traces, metrics, and logs separately; success for one signal does not prove the others work.
- [ ] Monitor exporter and Collector errors to detect data loss or ingestion delays.

Base endpoints let you use a single root URL for multiple signals; dedicated endpoints let you route each signal independently. With OTLP/HTTP, the base endpoint gets the standard route appended, whereas dedicated endpoints must contain the full route and are used verbatim. With OTLP/gRPC, the exporter uses the gRPC service endpoint and protocol-defined RPC methods. Understanding these rules helps align Java/Spring Boot configuration with the Collector, reverse proxies, and backends—preventing path errors, protocol mismatches, and lost telemetry.
