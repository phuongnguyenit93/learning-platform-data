# OpenTelemetry Protocol (OTLP) and Data Transport Boundaries

OpenTelemetry Protocol (OTLP) is the telemetry transport contract between OpenTelemetry components. Java/Spring Boot applications can produce traces, metrics, and logs using the OpenTelemetry API, SDK, or Java agent, and send those signals to an OpenTelemetry Collector or an OTLP-compatible backend. The protocol standardizes how data is packaged and exchanged; it does not dictate everything about how data is stored, queried, or used at the destination.

To design a reliable transport path, clearly define each boundary: from application code to the SDK, from the SDK over the network to the Collector, through processors and exporters, and into the backend. Each boundary has its own protocol, configuration, resource limits, and error handling.

## 1. What Problem Does OTLP Solve?

If every instrumentation library sent data using its own protocol, systems would have to maintain multiple exporters and configuration formats. OTLP provides a unified transport interface for all three signal types:

- **Traces:** spans, parent-child relationships, events, statuses, and attributes describing a workflow.
- **Metrics:** data points, attributes, timestamps, values, and aggregation metadata.
- **Logs:** log records with timestamps, severity, body, attributes, and correlation context such as trace ID and span ID.

OTLP-compatible components can exchange data under the same protocol model. Applications therefore do not need to know which storage or query engine the backend uses.

~~~text
Application → OpenTelemetry SDK → OTLP → Collector → Backend
~~~

This is the observability data transport path, distinct from the business request path between services.

## 2. OTLP Is Not a Trace Context Propagation Protocol

Two concepts that are frequently confused:

| Mechanism | Purpose | Example |
|---|---|---|
| OTLP | Sends telemetry data from the SDK or Collector to a receiving component | Exporting a batch of spans to the Collector |
| Context propagation | Carries trace and span identifiers across requests or messages between services | Forwarding the `traceparent` header over HTTP |

When service A calls service B, W3C Trace Context typically carries trace metadata in HTTP headers such as `traceparent` and optionally `tracestate`. Instrumentation reads that context to create a span continuing the same trace. Subsequently, each service's SDK exports its spans using OTLP.

Thus, a system with working OTLP can still have broken traces if gateways or HTTP libraries fail to propagate context. Conversely, context can propagate between two services even if they export telemetry to different Collectors.

Baggage also belongs to the propagation mechanism. It carries key-value pairs across services according to configured policies; baggage is not a separate OTLP signal. Only put necessary information in baggage and avoid secrets or personal data.

## 3. Protocol and Data Structure

OTLP uses Protocol Buffers (Protobuf) definitions to describe requests, responses, and telemetry data. Each signal has a corresponding export service: the Trace service exports resource spans, the Metrics service exports resource metrics, and the Logs service exports resource logs.

A single export request can contain multiple resources. Each resource describes the entity emitting telemetry, such as service name, service version, or deployment environment. Beneath the resource are instrumentation scopes and records belonging to the corresponding signal.

~~~text
Export Request
└── Resource*
    ├── Resource attributes
    └── Scope*
        ├── Scope name / version
        └── Signal records*
            ├── Trace: Span
            ├── Metrics: Metric / DataPoint
            └── Logs: LogRecord
~~~

A span contains a trace ID, span ID, parent span ID (if any), name, kind, start/end times, attributes, events, links, and status. A metric data point contains the measured value along with timestamps and attributes. A log record contains the body, severity, timestamp, and related attributes.

Resources and instrumentation scopes distinguish **who created the data** and **which library created the data**. OTLP does not inherently assign business semantics to every attribute. Semantic conventions standardize shared names and meanings; custom attributes still require organizational conventions.

## 4. Two Common OTLP Transport Types

| Characteristic | OTLP/gRPC | OTLP/HTTP |
|---|---|---|
| Transport | gRPC over HTTP/2 | HTTP POST |
| Common payload | Binary Protobuf | Binary Protobuf |
| Common default endpoint | Port 4317 | Port 4318 |
| Paths | Per-signal export RPC | `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| Operational traits | Requires HTTP/2 support across intermediate network layers | Easy integration with HTTP infrastructure and HTTP inspection tools |

Both transports can carry the exact same OTLP data model. Choosing a transport depends on compatibility across the SDK, Collector, backend, and network infrastructure. An open port does not imply the corresponding transport is properly configured.

### 4.1. OTLP/gRPC

gRPC uses HTTP/2 and export methods defined in Protobuf. The SDK sends per-signal export requests to the Collector address, for example:

~~~text
otel-collector:4317
~~~

When deploying behind proxies, ingresses, or service meshes, verify that intermediate layers support HTTP/2 and do not disrupt gRPC. An upstream proxy supporting only HTTP/1.1 can cause gRPC connections to fail even when DNS and TCP succeed.

### 4.2. OTLP/HTTP

OTLP/HTTP sends HTTP POST requests to per-signal endpoints. With Protobuf, common paths are:

~~~text
POST /v1/traces
POST /v1/metrics
POST /v1/logs
~~~

Base address example:

~~~text
http://otel-collector:4318
~~~

When using a shared endpoint, the SDK can append the corresponding signal path. If configuring a separate endpoint for a single signal, check the rules of the SDK in use because the individual value may need to include the full path. Misconfigured paths easily lead to HTTP 404 even when server connectivity succeeds.

OTLP/HTTP typically uses binary Protobuf. Some implementations support Protobuf JSON mapping, though you must verify the format supported by both client and server.

## 5. Telemetry Path Across Boundaries

~~~mermaid
flowchart LR
    A["Java / Spring Boot Application"] --> B["OpenTelemetry API / Agent"]
    B --> C["SDK: batching and exporter"]
    C -->|"OTLP over network"| D["Collector Receiver"]
    D --> E["Processors"]
    E --> F["Collector Exporter"]
    F -->|"OTLP or target protocol"| G["Observability Backend"]
~~~

### 5.1. From Application to API or Java Agent

Instrumentation creates spans, metric instruments, and log records where activities occur. The Java agent can automatically instrument many libraries; business code can use the OpenTelemetry API to add custom spans and metrics.

At this boundary, the team must determine which libraries are automatically instrumented, which business code manually records telemetry, which resource attributes are attached to data, whether context is preserved across executors/schedulers/reactive pipelines/message listeners, and whether duplicate instrumentation is occurring.

### 5.2. From SDK to Collector

The SDK receives data from instrumentation, applies processor/exporter configuration, and sends OTLP requests. For traces, the Batch Span Processor typically groups spans before exporting to reduce request counts. Metrics are usually exported periodically; logs can be forwarded via an appropriate bridge or appender.

This network boundary depends on DNS, TCP connectivity, TLS, certificates, authentication, timeouts, request size, queues, batching, retries, and load capacity. Successful network connectivity only proves the client reached the endpoint; the Collector can still reject requests due to invalid data, missing pipelines, or resource limits.

### 5.3. At Collector Receiver and Processor

Receivers accept data according to the configured protocol, decode requests, and route data into the corresponding pipelines. Processors can batch, limit memory, add or strip attributes, filter, sample, or route data.

The Collector processes traces, metrics, and logs via separate pipelines. One receiver can feed multiple pipelines, though each pipeline must still declare the appropriate signal, processors, and exporters.

### 5.4. From Collector Exporter to Backend

Exporters forward telemetry from the Collector to the destination. The destination may support OTLP or another protocol for which the Collector has a matching exporter. Check endpoints, transports, certificates, authentication, write permissions, ingest limits, rate limits, preservation of critical attributes, and retry/queue/timeout policies during backend outages.

The Collector decouples applications from backend endpoints, but the Collector itself remains an operational component that must be monitored and scaled appropriately.

## 6. Configuring Java/Spring Boot to Send OTLP

A common deployment pattern is running the OpenTelemetry Java agent alongside a Spring Boot application. Environment variables configure endpoints without embedding backend addresses into business code.

Example using OTLP/HTTP with Protobuf:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

If using OTLP/gRPC, configure the protocol and endpoint accordingly:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Notes:

- `OTEL_EXPORTER_OTLP_ENDPOINT` is the shared endpoint for signals. Separate `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT`, or `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` can be configured when different routing is required.
- `OTEL_EXPORTER_OTLP_PROTOCOL` must match the protocol the Collector accepts.
- `OTEL_SERVICE_NAME` and resource attributes distinguish data sources; do not put user IDs or per-request values in resources.
- For HTTPS endpoints, configure certificates and authentication per environment. Never commit tokens, API keys, or private keys into repositories.
- Variable names, supported protocols, and defaults may vary by agent or SDK version. Pin versions and consult documentation for the exact deployed version.

## 7. Configuring the Collector to Receive and Forward OTLP

The following example creates an OTLP receiver for both gRPC and HTTP, applies memory limiting and batching, and sends all three signals to an OTLP backend:

~~~yaml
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
  otlp/backend:
    endpoint: telemetry-backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

This is an illustrative configuration. Endpoints, TLS, authentication, resource limits, and components must be tuned for the deployment environment. The Collector distribution must actually contain the declared components. Depending on the version, the exporter may need additional sending queue, retry, or authentication extension settings.

Pipeline design principles:

1. Place memory limiter early to protect the Collector during traffic spikes.
2. Use batching to reduce export overhead, while choosing timeouts and batch sizes suited to latency and payload limits.
3. Separate pipelines by signal to apply tailored policies for traces, metrics, and logs.
4. When routing to multiple backends, specify which signals go to each destination and how to handle exporter failures.
5. Protect receivers via internal networking, TLS, or authentication whenever endpoints can be reached from untrusted networks.

Avoid exposing receivers on all interfaces unless required. In containers or Kubernetes, the listening endpoint and the service address applications call may differ; distinguish the bind address inside the Collector from the address exposed via a Service or load balancer.

## 8. Reliability, Batching, and Error Handling

OTLP is an export protocol, but the protocol alone does not guarantee telemetry always reaches the backend. Reliability depends on the SDK, Collector, network, and backend.

### 8.1. Batching and Request Size

Batching groups multiple spans or data points into a single request to reduce network overhead. Too-small batches increase request volume; too-large batches can exceed payload limits, increase memory usage, or cause timeouts.

Monitor batch sizes, export duration, request counts, retry counts, and queue wait times. Balance throughput with latency and resilience.

### 8.2. Timeouts and Retries

Timeouts cap how long to wait for a response from a receiver or backend. Retries help recover from transient failures such as brief connection drops or temporary backend overload. However, retries do not replace sufficient queue capacity and policies for extended destination outages.

There are cases where the client sends a request, the backend ingests the data, but the response is lost on the return path. The client may retry after a timeout. Therefore, do not assume the entire transport path provides exactly-once delivery. Account for potential duplicate data, retry limits, and queue retention times.

### 8.3. Queues and Backpressure

Queues absorb load fluctuations or brief backend disruptions. Finite queues fill up if ingest rate exceeds export rate long enough. When that occurs, new data may be dropped or rejected depending on components and configuration.

Determine whether queues reside in the SDK, Collector, or both; whether queues persist across restarts or live purely in memory; capacity and outage duration to withstand; behavior when queues fill; and capacity to drain backlogs after backend recovery.

### 8.4. Partial Success Responses

An export response may indicate the request was partially processed—for instance, some spans, metric data points, or log records were rejected. Therefore, an HTTP or RPC success status does not always prove every record was stored.

When investigating, inspect partial success responses, Collector logs, exporter metrics, and backend statistics. Checking only connection status can miss data dropped due to schemas, limits, or invalid attributes.

## 9. Security at Data Transport Boundaries

Telemetry can contain URLs, operation names, business attributes, exception messages, and identifiers. This data can be sensitive even without full request payloads.

- **Encrypt in transit:** use TLS between applications and the Collector, as well as between the Collector and backends when data crosses untrusted networks.
- **Authenticate and authorize:** restrict which components may send telemetry to receivers and which exporters may write data to backends.
- **Manage secrets:** fetch tokens and certificates from a secret manager or platform secret mechanism; restrict read permissions and rotate periodically.
- **Minimize data:** never log or record passwords, access tokens, session cookies, or unnecessary personal data in spans, metric attributes, logs, or baggage.
- **Filter at appropriate boundaries:** use processors or instrumentation policies to remove, mask, or normalize data before it leaves trusted zones.
- **Restrict network exposure:** open OTLP ports only to required workloads; never expose unauthenticated receivers publicly.

TLS protects data in transit but does not automatically strip sensitive fields from telemetry. Filtering and access control remain necessary at both the Collector and backend.

## 10. Common Errors When Integrating OTLP

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Connection refused | Collector not listening, wrong port, or Service not ready | Check receiver, port mapping, and service address |
| DNS lookup failure | Service name cannot resolve in current namespace or network | Check DNS, namespace, and endpoint |
| gRPC unavailable | Proxy lacks HTTP/2 support, wrong TLS, or wrong gRPC endpoint | Check HTTP/2, certificates, and gRPC receiver |
| HTTP 404 | Wrong signal path or misjoined endpoint path | Check base endpoint and `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| HTTP 401/403 | Missing or invalid credentials, insufficient write permissions | Check headers, token scopes, and auth extensions |
| TLS handshake failure | Untrusted CA, expired certificate, or hostname mismatch | Check certificate chain and SANs |
| Export timeout | Slow backend, congested network, oversized batch, or short timeout | Check latency, queues, batching, and payload limits |
| Data arrives for only one signal | Missing pipeline for corresponding signal or SDK exporter disabled | Check traces, metrics, logs pipelines and SDK config |
| Missing subset of records | Backend rejected data, partial success, or cardinality/ingest limits | Check responses, Collector logs, and backend ingest metrics |

When debugging, verify sequentially from source to destination: does the SDK produce data, does the exporter send requests, does the receiver ingest them, does the pipeline process them, and does the final exporter send successfully? Boundary-by-boundary checks isolate whether faults lie in configuration, networking, protocol, or backend.

## 11. End-to-End Transport Testing

A practical test should emit all three signals and prove they traverse the intended boundaries:

1. Start the Spring Boot application with a clear service name and OTLP endpoint.
2. Send an identifiable business request in a test environment.
3. Confirm instrumentation creates spans and valid trace IDs.
4. Verify the Collector receives traces, metrics, and logs; monitor receiver and exporter metrics.
5. Verify the backend stores the data, preserves critical resource attributes, and allows querying.
6. Trigger a controlled error scenario to verify exceptions, status, and log correlation.
7. Simulate a brief backend outage to observe retries, queues, timeouts, and alerts.
8. Separately verify context propagation over HTTP or messaging to ensure spans belong to the same trace.

In development environments, the Collector's `debug` exporter can inspect received data. This is a quick way to validate payloads and attributes; it does not replace testing against a real backend, TLS, authentication, or realistic load.

## 12. OTLP Boundary Design Checklist

- [ ] OTLP/gRPC or OTLP/HTTP selected based on component compatibility.
- [ ] Endpoints and ports for applications, Collector, and backends clearly declared.
- [ ] SDK exports traces, metrics, and logs as configured.
- [ ] Resource attributes and instrumentation scopes have consistent values.
- [ ] OTLP export is distinguished from W3C context propagation.
- [ ] Collector has receivers, pipelines, and exporters for every required signal.
- [ ] Batching, timeouts, retries, queues, and memory limits fit the load.
- [ ] Partial success handling and detection of rejected records are in place.
- [ ] TLS, authentication, secrets, and data filtering policies are configured at necessary boundaries.
- [ ] End-to-end testing and monitoring of the Collector itself are established.

## 13. Conclusion

OTLP establishes a unified transport contract for traces, metrics, and logs. OTLP/gRPC and OTLP/HTTP offer two common transports; the OpenTelemetry SDK packages and exports telemetry, while the Collector ingests, processes, and forwards data to backends.

System reliability depends on the entire path, from instrumentation and exporter configuration to networking, queues, Collector pipelines, and backend ingest capacity. When responsibilities are clearly defined at each boundary, development teams can systematically configure, secure, test, and diagnose telemetry flows.
