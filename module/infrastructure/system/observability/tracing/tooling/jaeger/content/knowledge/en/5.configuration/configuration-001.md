# Jaeger v2 YAML Structure Following the OpenTelemetry Collector Model

Jaeger v2 uses the OpenTelemetry Collector architecture to ingest and process telemetry. Therefore, the Jaeger v2 configuration file is organized according to the Collector's component and pipeline model: declaring receivers, processors, exporters, connectors, and extensions; then wiring them together in the `service` section to define the data flows that actually run.

For distributed tracing, a traces pipeline typically receives spans over OTLP, processes them with processors, and writes them to a backend. Jaeger Query reads traces from that backend to serve the API and UI. The configuration can also include metrics or logs pipelines, connectors to link pipelines, and extensions to provide storage, query, or health checks. Understanding the YAML structure helps determine where data flows, which components are enabled, and why traces might not appear in the UI.

## 1. High-Level Layout of the Configuration File

A Jaeger v2 configuration file typically has the following main sections:

| YAML Section | Role |
|---|---|
| `extensions` | Declares supporting services for the Collector process, including Jaeger's storage and query extensions or health check |
| `receivers` | Declares telemetry ingestion endpoints such as OTLP/gRPC and OTLP/HTTP |
| `processors` | Declares data processing steps such as memory limiting, batching, filtering, and sampling |
| `exporters` | Declares export destinations, for example an exporter that writes traces to Jaeger storage |
| `connectors` | Declares pipeline-linking components that can aggregate or convert signals such as spans into metrics |
| `service` | Enables extensions and connects receivers, processors, exporters, and connectors into active pipelines |

General overview diagram:

```text
jaeger.yaml
|
+-- extensions       Storage, Query, Health check...
+-- receivers        OTLP, Zipkin (if supported/configured)...
+-- processors       Memory limiter, batch, filter, sampling...
+-- exporters        Jaeger storage exporter, OTLP exporter...
+-- connectors       Span metrics and other connectors...
|
+-- service
    |-- extensions   Enable the required extensions
    |-- pipelines
        |-- traces   Receivers -> Processors -> Exporters
        |-- metrics  Receivers -> Processors -> Exporters
        |-- logs     Receivers -> Processors -> Exporters
```

Not every Jaeger build includes every OpenTelemetry Collector component. Only use components present in the deployed binary or distribution; if the configuration references an unbundled component, Jaeger may stop at startup and report an unrecognized component.

## 2. Component IDs and Reference Rules

In YAML, a component is declared by an ID consisting of a component type and an optional name. For example:

```yaml
receivers:
  otlp:                 # receiver type: otlp, default name
  otlp/secondary:       # same type, instance named secondary

exporters:
  otlp/forward:         # exporter type: otlp, instance named forward
```

`otlp` and `otlp/secondary` are two separate instances. When referencing them in a pipeline, you must use the exact declared ID. The name after the `/` allows creating multiple instances of the same type with different endpoints, protocols, or purposes. You must not reference an undeclared ID or misspell the name.

A pipeline name indicates the signal type and is typically `traces`, `metrics`, or `logs`. A component only processes the signal types it supports. For example, the OTLP receiver can accept multiple signal types, but the traces pipeline and metrics pipeline are still declared separately to control the path of each data type.

## 3. OTLP Receiver Configuration

A receiver is the entry point of a pipeline. In Jaeger v2, OTLP is typically the primary protocol for OpenTelemetry applications to send spans. Both gRPC and HTTP can be enabled:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

Ports `4317` and `4318` are the standard default ports for OTLP/gRPC and OTLP/HTTP. In Docker or Kubernetes, container ports can be mapped via host ports or a Service. The `0.0.0.0` endpoint allows the receiver to listen on the container's interfaces; when access needs to be restricted, configure appropriate network, firewall, TLS, and exposure policies.

Declaring a receiver is not enough for data to enter processing. The receiver must be referenced in a pipeline under `service.pipelines`. For example, `otlp` must appear in the `receivers` list of the traces pipeline. If an application sends to a port that is not open or uses the wrong protocol, the receiver cannot ingest spans.

## 4. Processor Configuration and Processing Order

Processors are declared at the top level and then listed in order inside a pipeline. Common processors for traces include:

| Processor | Purpose |
|---|---|
| `memory_limiter` | Keeps memory usage within bounds, reducing the risk of Collector OOM during traffic spikes |
| `batch` | Groups spans into batches to reduce the number of writes or sends |
| `attributes` | Adds, updates, or deletes span attributes |
| `resource` | Normalizes resource attributes such as environment or namespace |
| `filter` | Drops telemetry based on conditions |
| `tail_sampling` | Decides whether to keep a trace based on attributes or status observed within the trace |

Example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

The pipeline runs processors in the listed order: `memory_limiter` first, `batch` second. The `limit_mib` and `send_batch_size` values in the example are illustrative only; they must be tuned according to memory limits, span rate, data size, and backend capacity. Not every processor is included in every build, so verify component availability for the Jaeger v2 version in use.

Processing order directly affects the outcome. For example, if a sensitive attribute needs to be removed before exporting data, the attribute-removal processor must come before the exporter. If a filter is placed before an attribute-normalization step, the filter condition must use the exact attribute names and values present at that point. For tail sampling, spans belonging to the same trace must be routed to the same stateful processor so the sampling policy can observe complete data.

## 5. Jaeger Storage and Exporter Configuration

Jaeger v2 separates storage backend configuration from the data-writing component. The storage extension declares named backends; the Jaeger storage exporter references that backend to write spans. Jaeger Query must also read from the same backend.

Example using memory storage for local testing:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
```

Here, `primary` is the backend name. The exporter uses `trace_storage: primary` to write traces to that backend. The memory configuration is suitable for quick testing or temporary environments; data is not persistent across process restarts and is not suitable for production where traces need long-term retention.

When using a distributed backend, the configuration under `backends` depends on the storage plugin and Jaeger version. For example, Elasticsearch/OpenSearch requires cluster URLs, authentication credentials, TLS, and appropriate index options; other backends have their own schemas. Do not copy one plugin's configuration to another plugin. Refer to the exact storage documentation for the deployed version and manage passwords using secrets or environment variables.

## 6. Jaeger Query and Health Check Configuration

Jaeger Query provides the search API and user interface. Query must point to the backend containing the traces. Example:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
```

The name `primary` must match the backend declared in `jaeger_storage`. If the exporter writes to backend `primary` but Query reads from another backend or a non-existent backend, traces may be written elsewhere and not appear in the open UI.

You can enable the health check extension so Kubernetes or monitoring systems can check process status:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check, jaeger_storage, jaeger_query]
```

Extensions must be declared and enabled in `service.extensions`. Expose the health check port outside the cluster only when needed; normally this endpoint should be restricted to the internal network. Health check reports the status provided by the extension and does not replace checking receivers, exporters, storage, and end-to-end queryability.

## 7. Complete Jaeger v2 Configuration Example for Local Use

The following example combines the sections covered above into a simple configuration. It uses memory storage for testing, receives traces over OTLP, processes them with memory limiter and batch, writes traces using the Jaeger storage exporter, and enables Query and health check.

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
  jaeger_storage:
    backends:
      primary:
        memory: {}
  jaeger_query:
    storage:
      traces: primary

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
    send_batch_size: 1024

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  extensions: [health_check, jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Reading the configuration by data flow:

1. `receivers.otlp` opens gRPC and HTTP endpoints for applications to send traces.
2. The `traces` pipeline receives data from `otlp`.
3. `memory_limiter` controls memory usage, then `batch` groups spans into batches.
4. `jaeger_storage_exporter` writes spans into the `primary` backend.
5. `jaeger_query` reads traces from the `primary` backend to serve the API and UI.
6. `health_check`, `jaeger_storage`, and `jaeger_query` are enabled by `service.extensions`.

This is an illustrative configuration for a local environment; verify that the components are present in the specific distribution before running. Do not use memory storage for systems requiring persistent data. In production environments, replace the backend with an appropriate storage backend, add TLS/authentication, and configure resources, retention, monitoring, and access policies.

## 8. Connecting the Traces Pipeline to Metrics Using a Connector

Jaeger can use a connector to generate aggregated metrics from spans. An example is `spanmetrics`, which receives data from the traces pipeline and emits metrics to a metrics pipeline. The traces pipeline can simultaneously write traces to storage and send spans to the connector.

```yaml
connectors:
  spanmetrics:
    namespace: traces

exporters:
  otlp/metrics:
    endpoint: metrics-collector:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter, spanmetrics]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [otlp/metrics]
```

The snippet above only illustrates how to connect two pipelines. It must be integrated into a complete configuration file, ensuring that `otlp`, `memory_limiter`, `batch`, and `jaeger_storage_exporter` are already declared. `metrics-collector:4317` is a sample endpoint; TLS settings must match the actual destination. Supported connector components and configuration fields depend on the bundled Collector version. The metrics pipeline requires a metrics-receiving backend; generating metrics does not automatically allow Jaeger UI to query metrics unless a corresponding metrics backend is configured.

A connector acts as an exporter in the traces pipeline and as a receiver in the metrics pipeline. Therefore, the exact same ID `spanmetrics` must be referenced on both sides. If either side is missing, metrics will not be forwarded to the target pipeline.

## 9. Environment Variables and Per-Environment Configuration Management

Backend addresses, passwords, or endpoints that differ between local, staging, and production should not be hardcoded in the same YAML file. OpenTelemetry Collector supports environment variable interpolation in configuration. For example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: ${env:OTLP_GRPC_ENDPOINT}

exporters:
  otlp/forward:
    endpoint: ${env:UPSTREAM_OTLP_ENDPOINT}
```

At runtime, the process must be provided with the `OTLP_GRPC_ENDPOINT` and `UPSTREAM_OTLP_ENDPOINT` variables. Syntax and variable resolution capabilities must match the Collector version in use. Do not write secrets directly into committed configuration files; use Kubernetes Secrets, a secret manager, or security mechanisms supported by the environment. Environment variables must also be protected from being printed to logs or exposed through diagnostic info.

You can maintain a shared structure and supply different values for each environment:

| Environment | Storage | OTLP Ingestion Endpoint | Goal |
|---|---|---|---|
| Local | Memory or test backend | Published localhost ports | Quick verification of pipeline and UI |
| Staging | Shared testing backend | In-cluster Service DNS | Integration testing and near-realistic load |
| Production | Durable backend with HA and retention | Internal endpoint with access control | Continuous operation and incident investigation |

Environment-specific values should be managed centrally and reviewed alongside configuration changes. Avoid creating multiple nearly identical YAML files with uncontrolled differences, as this easily causes pipelines across environments to drift apart.

## 10. Deploying Configuration in Docker and Kubernetes

In Docker, the YAML file is typically mounted into the container as read-only and passed to the Jaeger process using the configuration-loading mechanism of the binary in use. Publish the OTLP and Query ports that the host machine needs to access. If applications also run on the Docker network, they usually use the service name and internal port instead of `localhost`.

In Kubernetes, configuration can be stored in a ConfigMap and mounted into Pods. Receiver endpoints should bind to an appropriate interface so other Pods can reach them via a Kubernetes Service. Storage backends and credentials should be configured separately; Secrets are mounted or injected into the environment according to cluster policy. When updating a ConfigMap, verify whether Jaeger supports configuration reload or requires a Pod rollout for the process to load the new configuration.

Key considerations when putting YAML into Kubernetes:

- ConfigMaps should only contain non-secret configuration; passwords, tokens, and certificate private keys should be stored in Secrets or a secret manager.
- Services should only expose necessary ports, such as OTLP/gRPC, OTLP/HTTP, Query UI/API, and health check if needed.
- Readiness/liveness probes must check the right endpoint and have timeouts suited to startup time.
- Resource requests/limits must be compatible with the memory limiter and expected span volume.
- Multiple Collector replicas require considering trace-ID-based routing when using tail sampling so spans from the same trace reach the same processor.
- Backends must be configured persistently with retention; do not use memory storage if traces must survive Pod restarts.

## 11. Validating Configuration and Diagnosing YAML Errors

When Jaeger fails to start or traces do not appear, check in this order:

1. **YAML syntax:** consistent space indentation, no tabs, correct key names and data types.
2. **Component availability:** receivers, processors, exporters, connectors, and extensions must exist in the running Jaeger v2 binary.
3. **Valid reference IDs:** every ID in pipelines or `service.extensions` must match a declared component.
4. **Complete pipeline components:** the traces pipeline must have an appropriate receiver and exporter; processors can be an empty list if allowed by configuration, though batching and memory limiting must be considered.
5. **Consistent backend:** exporter and Query must point to the same logical backend.
6. **Endpoints and networking:** ports are bound, published, and accessible from the data-sending source.
7. **Version compatibility:** configuration fields and components must be supported by the deployed Jaeger v2 version.

| Symptom | Possible Cause | Inspection Direction |
|---|---|---|
| Jaeger exits immediately at startup | Invalid YAML syntax, non-existent component, or invalid field | Read startup logs, fix structure, and check against version schema |
| Receiver does not accept traces | Receiver not wired into pipeline, wrong endpoint, or port closed | Check `service.pipelines.traces.receivers`, protocol, and network |
| Spans received but not written | Processor drops data or exporter/storage error | Check processor order, exporter logs, and sent/failed metrics |
| Traces written but missing from UI | Query reads wrong backend, retention, or unsuitable time range | Compare `trace_storage` and `jaeger_query.storage.traces`, expand Lookback |
| Metrics do not appear | Connector not wired in both pipelines or metrics exporter/backend error | Check traces `exporters`, metrics `receivers`, and metrics endpoint |
| Health endpoint unreachable | Extension not enabled or bound to wrong address/port | Check `service.extensions`, endpoint, and Kubernetes Service/probe |

Do not modify multiple sections at once before isolating the issue. Change one configuration group, restart or reload using the supported mechanism, and inspect logs and metrics to see the result. Keep a working configuration version so you can roll back when needed.

## 12. Pre-Application Review Checklist

- [ ] YAML structure is valid and validated with the exact Jaeger v2 binary/version.
- [ ] All declared components are present in the deployed distribution.
- [ ] Receivers are wired into the traces pipeline and endpoints match clients.
- [ ] Processors are in the right order; sampling and filtering align with observability goals.
- [ ] Exporters write to the intended backend with required connection configuration.
- [ ] Jaeger Query reads the exact backend used by the exporter.
- [ ] Connectors are wired into both source and target pipelines if used.
- [ ] Required extensions are enabled in `service.extensions`.
- [ ] Secrets, TLS, access permissions, and network ports are securely configured.
- [ ] Memory, CPU, retention, batching, and scaling meet expected traffic.
- [ ] Metrics and logs are in place to detect receiver refused, exporter failed, storage errors, and query errors.

When reading a Jaeger v2 configuration file, start from `service` to understand which pipelines are running and which components are enabled, then trace each ID back to its top-level declaration. This reading method clearly reveals the trace path from the OTLP receiver through processors to the storage exporter, while clarifying how Query, connectors, and extensions participate in the system. YAML only describes configuration; actual operation also depends on components existing in the binary, reachable endpoints, ready backends, and data being sent using the right protocol.
