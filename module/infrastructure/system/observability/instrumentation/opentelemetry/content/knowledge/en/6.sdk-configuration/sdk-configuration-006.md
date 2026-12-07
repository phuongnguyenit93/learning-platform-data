# Shared OTLP Endpoint vs. Per-Signal Endpoints

## Learning Objectives

After this lesson, learners can:

- Distinguish a shared OTLP endpoint from endpoints configured separately for traces, metrics, and logs.
- Choose the appropriate OTLP/gRPC or OTLP/HTTP transport and identify the corresponding port, scheme, and URL path.
- Explain URL construction rules when using a shared endpoint versus per-signal endpoints.
- Configure endpoint, protocol, headers, timeout, and TLS via environment variables or Java SDK configuration.
- Design a Collector receiving telemetry from one shared endpoint or multiple per-signal endpoints, and troubleshoot export errors.
- Avoid misconfigured HTTP paths, mismatched protocols, and duplicate data exports across multiple exporters.

## Context

This lesson belongs to module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context, then exporting telemetry through a Collector for cross-service request diagnostics.

An application can send all three signals to a single OpenTelemetry Collector. In larger systems, traces may go to a dedicated trace gateway, metrics to a separate metrics system, and logs to a centralized log platform. The OpenTelemetry OTLP exporter supports both models via a shared endpoint and per-signal endpoints.

Choosing the wrong endpoint or protocol can allow the application to start normally while telemetry never reaches the backend. Common mistakes include sending gRPC to an HTTP port, forgetting `/v1/traces` with a per-signal HTTP endpoint, using a backend web UI URL instead of the OTLP receiver, or setting environment variables that the active exporter does not read.

## 1. OTLP Endpoint and Transport

OTLP (OpenTelemetry Protocol) is the protocol for transmitting telemetry between SDKs/instrumentation, the Collector, and backends. OTLP defines data encoding and two common transports:

| Transport | Transmission | Common Collector Port | Characteristics |
|---|---|---:|---|
| OTLP/gRPC | Protobuf over gRPC/HTTP/2 | `4317` | Uses a gRPC target; does not append HTTP paths like `/v1/traces` to the endpoint. |
| OTLP/HTTP | HTTP POST with Protobuf | `4318` | Uses an HTTP URL; each signal has its own path such as `/v1/traces`. |

Ports `4317` and `4318` are common defaults for the Collector's OTLP receiver. Real deployments may change ports, hosts, TLS, or paths; always check against the running receiver.

An endpoint is the OTLP ingestion address, typically a Collector or gateway. It is not the URL of a dashboard or backend admin UI. A URL like `https://observability.example.com/ui` opens a web UI and is not necessarily an OTLP receiver.

### 1.1. Choosing the Right Protocol

In OpenTelemetry Java configuration, common values are:

- `grpc`: OTLP over gRPC.
- `http/protobuf`: OTLP over HTTP with Protobuf payload.

Select a protocol supported by the receiver. If the Collector only enables `otlp.protocols.http`, an application sending gRPC cannot connect. Similarly, if only the gRPC receiver is enabled, sending HTTP/Protobuf to that port will fail.

The scheme also matters:

- `http://` indicates an unencrypted connection.
- `https://` indicates a TLS connection.

Unencrypted connections can be used in controlled internal development environments. Production should use TLS, authentication, and appropriate network restrictions.

## 2. Shared OTLP Endpoint

The `OTEL_EXPORTER_OTLP_ENDPOINT` environment variable sets the base endpoint for signals exported by OTLP exporters. When traces, metrics, and logs go to the same Collector, a shared endpoint keeps configuration simple.

OTLP/HTTP example:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

With OTLP/HTTP, the exporter builds each signal's URL by appending the standard path to the base endpoint:

| Signal | Constructed URL |
|---|---|
| Traces | `http://otel-collector:4318/v1/traces` |
| Metrics | `http://otel-collector:4318/v1/metrics` |
| Logs | `http://otel-collector:4318/v1/logs` |

Thus, when using `OTEL_EXPORTER_OTLP_ENDPOINT` as a base endpoint for OTLP/HTTP, you normally provide only scheme, host, and port. The exporter appends each signal's path automatically.

### 2.1. Shared Endpoint with OTLP/gRPC

With gRPC, the endpoint is the connection target for the gRPC receiver:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

The exporter uses the corresponding OTLP RPC methods after connecting. Do not append `/v1/traces`, `/v1/metrics`, or `/v1/logs` to a gRPC endpoint.

### 2.2. When to Use a Shared Endpoint

A shared endpoint fits when:

- One Collector or gateway receives traces, metrics, and logs.
- Signals share transport, authentication, and network policies.
- The team wants to manage the endpoint in a single configuration setting.
- The Collector handles splitting pipelines and routing each signal to the appropriate backend.

This model minimizes application-side configuration. The Collector can ingest all three signals and then use separate pipelines to process and export them.

## 3. Per-Signal Endpoints

OpenTelemetry lets you set separate endpoints per signal via these variables:

| Signal | Endpoint Variable |
|---|---|
| Traces | `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` |
| Metrics | `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` |
| Logs | `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` |

A signal-specific endpoint has higher precedence than the shared endpoint for that signal. If you only set a dedicated endpoint for metrics, traces and logs can still use the shared endpoint.

### 3.1. OTLP/HTTP Example Sending to Three Gateways

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://traces-gateway.example.com/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=https://metrics-gateway.example.com/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=https://logs-gateway.example.com/v1/logs
```

In this example, each signal goes to a dedicated gateway. Per-signal endpoints for OTLP/HTTP must include the signal path. The exporter uses the declared signal-specific URL verbatim and does not append `/v1/traces`, `/v1/metrics`, or `/v1/logs` again.

### 3.2. Key Difference in URL Path Handling

OTLP/HTTP URL rules depend on which variable is used:

| Configuration | Path Handling |
|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318` | Exporter appends signal path, e.g., `/v1/traces`. |
| `OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318/otlp/` | Exporter appends relative signal path, e.g., `/otlp/v1/traces`. |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://collector:4318/v1/traces` | Uses the declared URL verbatim for traces. |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://collector:4318` | Uses root path `/`; does not append `/v1/traces`. |

This is the most common cause of 404 errors. When using a per-signal endpoint for OTLP/HTTP, specify the full path expected by the receiver. When using the shared endpoint, let the exporter append the signal path.

### 3.3. Per-Signal Endpoints with OTLP/gRPC

With gRPC, per-signal endpoints specify only the target for each signal. Do not use HTTP paths:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://traces-gateway.example.com:4317
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=https://metrics-gateway.example.com:4317
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=https://logs-gateway.example.com:4317
```

The receiver at each gateway must support OTLP/gRPC and the signal being sent. If the gateway requires TLS or authentication, configure certificates and headers accordingly.

## 4. Overriding Both Endpoint and Protocol Per Signal

Besides endpoints, protocols can also be configured globally or per signal:

| Scope | Endpoint | Protocol |
|---|---|---|
| Shared | `OTEL_EXPORTER_OTLP_ENDPOINT` | `OTEL_EXPORTER_OTLP_PROTOCOL` |
| Traces | `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | `OTEL_EXPORTER_OTLP_TRACES_PROTOCOL` |
| Metrics | `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` | `OTEL_EXPORTER_OTLP_METRICS_PROTOCOL` |
| Logs | `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` | `OTEL_EXPORTER_OTLP_LOGS_PROTOCOL` |

For example, traces can use gRPC while metrics and logs use HTTP/Protobuf if each receiver supports it:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc

OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=https://metrics-gateway.example.com/v1/metrics
OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf

OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=https://logs-gateway.example.com/v1/logs
OTEL_EXPORTER_OTLP_LOGS_PROTOCOL=http/protobuf
```

In this example, traces use the shared endpoint/protocol. Metrics and logs override both endpoint and protocol. When a signal has per-signal settings, verify the endpoint/protocol pair together; do not assume the shared protocol is always compatible with a per-signal endpoint.

## 5. Shared and Per-Signal Exporter Options

Many OTLP exporter options also provide shared and per-signal variables:

| Option | Shared | Traces-Specific | Metrics-Specific | Logs-Specific |
|---|---|---|---|---|
| Headers | `OTEL_EXPORTER_OTLP_HEADERS` | `OTEL_EXPORTER_OTLP_TRACES_HEADERS` | `OTEL_EXPORTER_OTLP_METRICS_HEADERS` | `OTEL_EXPORTER_OTLP_LOGS_HEADERS` |
| Timeout | `OTEL_EXPORTER_OTLP_TIMEOUT` | `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT` | `OTEL_EXPORTER_OTLP_METRICS_TIMEOUT` | `OTEL_EXPORTER_OTLP_LOGS_TIMEOUT` |
| Compression | `OTEL_EXPORTER_OTLP_COMPRESSION` | `OTEL_EXPORTER_OTLP_TRACES_COMPRESSION` | `OTEL_EXPORTER_OTLP_METRICS_COMPRESSION` | `OTEL_EXPORTER_OTLP_LOGS_COMPRESSION` |
| Certificate | `OTEL_EXPORTER_OTLP_CERTIFICATE` | `OTEL_EXPORTER_OTLP_TRACES_CERTIFICATE` | `OTEL_EXPORTER_OTLP_METRICS_CERTIFICATE` | `OTEL_EXPORTER_OTLP_LOGS_CERTIFICATE` |

Client certificate and client key options also have corresponding shared and per-signal variables in SDKs supporting mTLS. Each signal-specific option overrides its shared counterpart.

### 5.1. Headers and Authentication

Headers are often used to send API keys or authentication credentials to a gateway. Example:

```bash
OTEL_EXPORTER_OTLP_HEADERS=x-tenant-id=commerce,api-key=REDACTED
OTEL_EXPORTER_OTLP_TRACES_HEADERS=api-key=TRACE_KEY_FROM_SECRET_STORE
```

Shared headers apply across signals; traces-specific headers replace the shared header configuration as supported by the exporter. Header syntax is a comma-separated list of `key=value` pairs. Values containing commas or special characters must follow OTLP exporter encoding rules.

Never commit API keys or bearer tokens directly to a repository. Pull values from a secret manager, secret mount, or the deployment platform's secret management mechanism.

### 5.2. Timeout and Compression

Timeout bounds how long the exporter waits for an export attempt, including retries and retry backoff as defined by the exporter. If the timeout is too short, batches can fail when the Collector is busy or network latency spikes. If too long, data can remain buffered too long when an endpoint is unreachable.

`gzip` compression reduces bandwidth at the cost of CPU. Measure real load before enabling it across every signal. High-volume logs may benefit more than small-payload traces, depending on workload.

## 6. Configuration in OpenTelemetry Java

OpenTelemetry Java supports configuring exporters via environment variables or system properties when using a compatible autoconfigure mechanism. System properties follow a matching structure, for example:

| Environment Variable | Java System Property |
|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `otel.exporter.otlp.endpoint` |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | `otel.exporter.otlp.protocol` |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | `otel.exporter.otlp.traces.endpoint` |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` | `otel.exporter.otlp.metrics.endpoint` |
| `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` | `otel.exporter.otlp.logs.endpoint` |

Example running the Java agent with a shared endpoint:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Example configuring per-signal endpoints:

```bash
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://traces.example.com/v1/traces
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=https://metrics.example.com/v1/metrics
export OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=https://logs.example.com/v1/logs

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Environment variables take effect only when the running agent or SDK autoconfigure supports and reads them. If the application builds `OpenTelemetrySdk` via manual builders, setting environment variables does not automatically configure exporters; the application must initialize exporters with those endpoints or switch to autoconfigure.

### 6.1. Programmatic Exporter Configuration in the Java SDK

When configuring the SDK manually, each signal has its own exporter. With the Java API, the endpoint is set directly on each exporter. Illustrative example:

```java
OtlpHttpSpanExporter spanExporter = OtlpHttpSpanExporter.builder()
    .setEndpoint("https://traces.example.com/v1/traces")
    .build();

OtlpHttpMetricExporter metricExporter = OtlpHttpMetricExporter.builder()
    .setEndpoint("https://metrics.example.com/v1/metrics")
    .build();
```

This snippet illustrates endpoint configuration for traces and metrics. You also need a span processor, metric reader, Resource, providers, a log exporter if using the OTel Logs SDK, and proper shutdown lifecycle handling. Class and package names must match the project's `opentelemetry-exporter-otlp` version.

### 6.2. Spring Boot and Micrometer

If the application uses Spring Boot Actuator/Micrometer Tracing, identify which component owns each exporter. `OTEL_EXPORTER_OTLP_*` is used by compatible OpenTelemetry agent/SDK autoconfigure; a Micrometer `MeterRegistry` or Spring Boot exporter may use its own property namespace.

For example, the Micrometer Tracing bridge connects the tracing abstraction to OpenTelemetry, but it does not automatically configure the metrics export path for every `MeterRegistry`. If metrics go through a separate registry, configure the endpoint on that registry and verify data reaches the right place. Do not assume the OTel SDK's shared endpoint automatically applies to all registries or logging appenders in the application.

## 7. Configuring the Collector to Receive OTLP

The Collector must enable receivers matching the transports used by the application. Example configuration receiving both gRPC and HTTP:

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

This is a minimal test config; `debug` prints data to Collector logs for inspection and is not a production storage backend. Syntax and components may vary across Collector distributions. In production, configure TLS, authentication, network limits, memory limiter, retry/queue, and exporters to the target backends.

If the application uses a shared endpoint, the Collector can ingest all three signals at one receiver and split them into separate pipelines. If the application uses per-signal endpoints, each target gateway/Collector must enable a receiver for the corresponding protocol and signal.

### 7.1. Splitting Pipelines on the Collector Side

A shared OTLP endpoint does not mean all signals must follow the same downstream processing path. The Collector can:

- Batch traces and send them to a trace backend.
- Normalize or filter metrics and send them to a metrics backend.
- Redact, rate-limit, or route logs to a log backend.

Splitting pipelines inside the Collector often keeps application endpoint configuration simple while letting the observability platform control routing centrally.

## 8. Choosing Shared Endpoint vs. Per-Signal Endpoints

| Criterion | Shared Endpoint | Per-Signal Endpoints |
|---|---|---|
| Config entries on application | Few | More |
| Routing | Collector/gateway routes downstream | Application picks destination at export time |
| Authentication policy | Can be shared | Can differ per signal |
| Network boundary | Signals go to the same ingestion point | Can traverse different networks/gateways |
| Operations | Simple on app, centralized on Collector | Flexible, but more endpoints to monitor |
| Best suited when | One Collector receives all signals | Signals have independent backends, network zones, or policies |

Prefer a shared endpoint when a single Collector can receive all signals and route by pipeline. Choose per-signal endpoints when there are real requirements for network separation, authentication, separate backends, or distinct processing policies. Each separate endpoint adds operational points to monitor: DNS, TLS certificates, credentials, timeouts, retries, and ingestion capacity.

## 9. Diagnosing Endpoint and Export Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Connection refused | Collector not running, wrong host/port, or receiver not bound | Check Collector status, DNS, port, and receiver protocol |
| Timeout | Slow network, overloaded gateway, timeout too short, or blocked queue | Check exporter logs, Collector queue, latency, and timeout |
| HTTP 404 | Wrong path; per-signal endpoint missing `/v1/{signal}`; reverse proxy misrouted | Check final URL and OTLP receiver route |
| HTTP 401/403 | Missing or wrong auth header, expired credential, or policy denial | Check shared/per-signal headers and credential permissions in secret store |
| HTTP 415 or decode error | Protocol/payload does not match receiver | Check `http/protobuf`, content type, and receiver config |
| gRPC unavailable | Sending gRPC to HTTP port, receiver disabled, or network policy blocking | Check `grpc` protocol, port 4317, and Collector logs |
| TLS handshake failed | Untrusted certificate, hostname mismatch, or missing mTLS config | Check CA, certificate, client key/cert, and hostname |
| Only one signal missing | Per-signal endpoint, protocol, or exporter misconfigured/disabled | Check `TRACES`, `METRICS`, `LOGS` exporters and override variables |
| Data exported twice | Agent, manual SDK, Micrometer registry, or appender exporting simultaneously | Audit exporters and instrumentation owners per signal |

Do not rely on a TCP connectivity check to conclude telemetry exports are succeeding. Verify the exporter sends the right protocol, the Collector receives the signal, and the pipeline forwards data to the backend.

## 10. Endpoint Configuration Testing Workflow

1. **Identify signals to export.** List which of traces, metrics, and logs are enabled; do not test one signal and assume the others work.
2. **Choose transport.** Select gRPC or HTTP/Protobuf based on receiver and network path.
3. **Verify receiver endpoint.** Check host, port, scheme, TLS, and signal paths supported by the Collector/gateway.
4. **Choose shared or per-signal endpoints.** For per-signal HTTP, specify `/v1/traces`, `/v1/metrics`, or `/v1/logs`.
5. **Verify precedence.** Confirm signal-specific endpoint/protocol/headers override shared settings as expected.
6. **Verify auth and timeouts.** Use a secret store; confirm TLS, headers, timeouts, and compression.
7. **Run the application and generate data.** Trigger an HTTP request, metric measurement, and intentional log record.
8. **Cross-check Collector/backend.** Verify each signal arrives at the expected pipeline with the expected service resource.
9. **Test retries and shutdown.** Temporarily stop the test endpoint or gracefully shut down the app to observe export errors, flushing, and shutdown.

### 10.1. Testing a Shared Endpoint

In a test environment, configure one shared OTLP/HTTP endpoint pointing to the Collector, enable all three pipelines, and emit at least one span, one metric, and one log record. Confirm the Collector receives all three signals at the standard paths.

### 10.2. Testing Per-Signal Endpoints

Point traces, metrics, and logs endpoints to different test receivers/gateways. Use Collector logs or mock servers to confirm each signal reaches the intended host, port, and path. Try removing the path from one per-signal endpoint to verify the test catches root-path errors rather than merely checking that the app starts cleanly.

### 10.3. Testing Override Configuration

Set the shared endpoint to Collector A and the metrics-specific endpoint to Collector B. Emit traces and metrics. Expected outcome: traces arrive at A; metrics arrive at B. Repeat similarly for protocol and headers if the application uses per-signal overrides.

## 11. Common Misconceptions

- **Shared endpoints and per-signal endpoints follow the same path rule.** With OTLP/HTTP, a shared endpoint is a base URL to which the exporter appends the path; a per-signal endpoint is used as-is.
- **You can add `/v1/traces` to a gRPC endpoint.** Those paths are for OTLP/HTTP; gRPC uses target service methods after connecting.
- **Setting a per-signal endpoint for metrics changes the traces endpoint.** A signal-specific endpoint overrides only that signal.
- **Ports 4317 and 4318 are interchangeable.** Typically 4317 is gRPC and 4318 is HTTP; match the actual receiver.
- **Setting `OTEL_*` works for every exporter in Spring Boot.** Only compatible agent/SDK autoconfigure reads these variables; Micrometer registries or appenders have their own settings.
- **Once the Collector receives OTLP, the backend has stored the data.** The receiver only ingests it; the pipeline needs processors and exporters to reach the backend.
- **Successful app startup means export succeeded.** Inspect exporter logs and verify data in the Collector/backend.

## 12. Self-Assessment Checklist

- [ ] I can distinguish OTLP/gRPC and OTLP/HTTP.
- [ ] I know a shared endpoint acts as a base URL for HTTP and the exporter appends the signal path.
- [ ] I know a per-signal HTTP endpoint must include the full signal path.
- [ ] I do not add `/v1/{signal}` to gRPC endpoints.
- [ ] I understand per-signal endpoints/protocols override shared configuration for that signal.
- [ ] I can configure headers, timeout, compression, and TLS appropriately.
- [ ] I know Java agent/SDK autoconfigure and Spring Boot/Micrometer may read different configurations.
- [ ] The Collector enables the right receivers and pipelines for traces, metrics, and logs.
- [ ] I verify each signal individually at the Collector/backend.
- [ ] I can diagnose path, protocol, authentication, TLS, and unreachable-endpoint errors.

## Conclusion

OTLP supports a shared endpoint to simplify configuration when traces, metrics, and logs go to one Collector, while allowing per-signal endpoints when signals need separate gateways, backends, or network policies. With OTLP/HTTP, a shared endpoint is a base URL to which the exporter appends standard paths; a per-signal endpoint must specify the full signal URL. With OTLP/gRPC, the endpoint is a gRPC target without HTTP paths. In Java/Spring Boot, identify which exporter owns each signal, configure protocol, endpoint, headers, and TLS accordingly, and verify end-to-end data at the Collector and backend. When path rules, precedence, and transport are clearly understood, telemetry routing becomes straightforward and reliable to operate.
