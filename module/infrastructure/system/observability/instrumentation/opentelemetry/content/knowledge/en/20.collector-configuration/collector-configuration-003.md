# YAML Structure: Receivers, Processors, Exporters, Connectors, and Extensions

The OpenTelemetry Collector is configured using YAML to describe the components that ingest, process, and forward telemetry. A configuration has two main parts: declaring components at the top level and assembling them into pipelines under `service`. For traces, metrics, and logs, pipelines define where data enters, which processors it passes through, and which exporters it is sent to. Connectors link pipelines together; extensions add operational capabilities to the Collector.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications typically send telemetry over OTLP to the Collector. This lesson explains YAML structure, component identification, how to declare and enable receivers/processors/exporters/connectors/extensions, how to read data flow in `service.pipelines`, along with a multi-signal configuration example and validation workflow.

## 1. Collector Configuration Model

A Collector configuration file typically has these top-level sections:

| Section | Role | Component examples |
|---|---|---|
| `receivers` | Receive telemetry from applications or other systems | `otlp`, `prometheus`, `filelog` |
| `processors` | Transform, filter, enrich, or throttle telemetry | `memory_limiter`, `batch`, `attributes`, `resource` |
| `exporters` | Send telemetry to backends or target systems | `otlp`, `otlphttp`, `debug`, `prometheus` |
| `connectors` | Connect pipelines, receiving data from one pipeline and emitting data to another | `spanmetrics`, `servicegraph`, `forward` |
| `extensions` | Add operational features outside the main signal flow | `health_check`, `pprof`, `zpages`, `file_storage` |
| `service` | Activate components and declare execution pipelines | `service.pipelines`, `service.extensions` |

These sections are declarative blocks, not steps that run automatically in the order they appear in the file. `service` is what specifies which components are used and how they are wired together.

```mermaid
flowchart TD
    A[OTLP applications / Prometheus targets] --> B[Receivers]
    B --> C[Processors in configured order]
    C --> D[Exporters]
    C --> E[Connectors]
    E --> F[Another signal pipeline]
    F --> G[Processors]
    G --> H[Exporters]
    I[Extensions] -. operational capabilities .-> J[Collector service]
    K[service.pipelines] --> B
    K --> C
    K --> D
    K --> E
```

## 2. Component Identification: Type and Name

Each component is declared by its component type and can have an optional custom name. The reference syntax typically follows:

```text
<component-type>/<component-name>
```

For example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

  otlp/edge:
    protocols:
      grpc:
        endpoint: 0.0.0.0:14317
```

In this example, `otlp` and `otlp/edge` are two instances of the same receiver type with separate configurations. Pipelines reference the exact component ID, such as `receivers: [otlp]` or `receivers: [otlp/edge]`.

One component type can have multiple instances with different names to receive from different sources, use different endpoints, or apply different policies. The name after `/` is a configuration identifier, not a new plugin name. The component type must still exist in the running Collector distribution.

Do not use the same ID for two different component types. When renaming an ID, update all references in `service.pipelines` or `service.extensions`.

## 3. Receivers: Entry Point for Telemetry

Receivers ingest data from applications or external systems. Common receivers include:

- `otlp`: receives traces, metrics, and logs via OTLP/gRPC or OTLP/HTTP.
- `prometheus`: scrapes metrics endpoints according to Prometheus configuration.
- `filelog`: reads logs from files, usually found in Collector Contrib or custom distributions.
- `hostmetrics`: collects metrics from the host machine, depending on the distribution.

OTLP receiver example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

This receiver enables both protocols. The application's exporter must use the matching protocol and port. The address `0.0.0.0` is the listener bind address inside the Collector, not the address applications use to connect.

A receiver can be referenced in multiple pipelines. For example, `otlp` can receive traces, metrics, and logs; each signal is routed into its corresponding pipeline if that pipeline references the receiver.

## 4. Processors: Processing Data Along the Way

Processors receive telemetry from a receiver or connector, perform operations, and pass data to the next component. Processors are declared at the top level and attached to pipelines in the order listed under `processors`.

Common processors:

| Processor | Purpose |
|---|---|
| `memory_limiter` | Limit memory usage and reduce the risk of Collector overload |
| `batch` | Group telemetry into batches before export |
| `attributes` | Add, update, delete, or hash record attributes |
| `resource` | Modify Resource attributes |
| `filter` | Drop telemetry based on conditions |
| `transform` | Transform telemetry using OTTL statements |

Example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024

  batch:
    timeout: 5s
    send_batch_size: 1024

  resource/add-environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
```

The `resource/add-environment` processor has the full ID `resource/add-environment`; pipelines must reference that exact ID. A processor is not enabled merely by being declared in YAML.

### 4.1. Processor Order Affects Results

In a pipeline, processors execute in the listed order. Example:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/add-environment, batch]
      exporters: [otlp/backend]
```

Data passes through `memory_limiter`, then gets enriched with the Resource attribute, and is finally batched before export. Changing the order could cause batching to happen before data is transformed, which can alter efficiency or processing semantics.

A common deployment guideline is placing `memory_limiter` early in the pipeline, applying filtering/enrichment processors as needed, and placing `batch` near the exporter. However, the final order should match each processor's function and data requirements.

## 5. Exporters: Exit Point for Telemetry

Exporters send processed pipeline data to a backend or expose it for another collection system. Common types include:

- `otlp`: sends OTLP/gRPC to a backend or another Collector.
- `otlphttp`: sends OTLP/HTTP protobuf.
- `debug`: writes telemetry to logs for inspection in development environments.
- `prometheus`: exposes a metrics endpoint for Prometheus to scrape.

OTLP/gRPC exporter example:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: false
```

`insecure: false` requires a TLS connection per exporter configuration. Production needs a CA/trust chain and authentication matching the backend. If the backend is an internal test endpoint without TLS, use plaintext only in trusted environments with restricted network access.

A pipeline can send to multiple exporters—for instance, sending to a backend and `debug` simultaneously in a test environment. In that case, the same telemetry is fanned out to the declared exporters; do not enable the debug exporter with sensitive payloads in production.

## 6. Connectors: Connecting Two Pipelines

A connector is a component that can receive telemetry from one pipeline like an exporter, perform a specific function, and emit data to another pipeline like a receiver. A connector typically plays two roles:

- Listed in `exporters` of the source pipeline.
- Listed in `receivers` of the destination pipeline.

This allows connectors to convert one signal into another or chain pipelines without sending data out over the network to an intermediate backend.

### 6.1. Example: spanmetrics Connector

The `spanmetrics` connector receives spans from a traces pipeline and produces aggregated metrics such as span counts and latencies. Those metrics are fed into a metrics pipeline for export.

```yaml
connectors:
  spanmetrics:
    histogram:
      explicit:
        buckets: [2ms, 5ms, 10ms, 50ms, 100ms, 500ms, 1s]
    dimensions:
      - name: http.request.method
      - name: http.route
    metrics_flush_interval: 15s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, spanmetrics]

    metrics:
      receivers: [otlp, spanmetrics]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

In this configuration:

1. Traces from the `otlp` receiver flow through the traces pipeline processors.
2. Data is sent to the traces backend via `otlp/backend` and simultaneously to the `spanmetrics` connector.
3. The connector derives metrics from spans.
4. Metrics enter the metrics pipeline through the `spanmetrics` receiver.
5. Metrics pass through the metrics pipeline processors and are exported to the backend.

`spanmetrics` is available in distributions containing the corresponding component, typically Collector Contrib or custom builds. Verify component availability and schema for the Collector version in use. Dimensions in spanmetrics must have controlled cardinality; avoid adding unique IDs like user ID or order ID.

### 6.2. Do Not Confuse Connectors with Regular Exporters

A regular exporter sends data to an external destination. A connector bridges data flow between pipelines inside the Collector. Therefore, when reading a connector configuration, look for both references: where it receives data (as an exporter) and where it emits data (as a receiver). If referenced on only one side, pipeline chaining will not work as intended.

## 7. Extensions: Operational Capabilities of the Collector

Extensions provide capabilities for the Collector without being a telemetry processing step in a signal pipeline. Common extensions include:

| Extension | Function |
|---|---|
| `health_check` | Exposes an endpoint to check Collector health |
| `pprof` | Provides profiling endpoints for performance diagnostics |
| `zpages` | Exposes internal diagnostic pages for the Collector |
| `file_storage` | Persists state, such as exporter sending queues or receiver checkpoints when supported by components |

Declaring an extension at the top level is not enough to activate it. Its ID must be added to `service.extensions`:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

  pprof:
    endpoint: 127.0.0.1:1777

  zpages:
    endpoint: 127.0.0.1:55679

service:
  extensions: [health_check, pprof, zpages]
```

The `health_check` endpoint can be probed by orchestration platforms. `pprof` and `zpages` contain internal diagnostic information, so restrict access to loopback or a protected management network. Do not expose these endpoints publicly without appropriate protection.

### 7.1. File Storage Extension

`file_storage` provides a storage extension allowing certain components to persist state across restarts. For example, an exporter can use a persistent sending queue if supported by the exporter and version:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage

service:
  extensions: [file_storage]
```

The directory must exist or be creatable with the Collector process's permissions, have sufficient capacity, and be mounted on a persistent volume if state must survive container/pod replacement. Persistent queues reduce the risk of data loss during temporary backend outages, but they do not guarantee infinite storage or eliminate all possibility of data loss.

## 8. `service.pipelines`: Where Components Are Assembled

Each pipeline is declared by signal and can have a custom name. Standard signals are `traces`, `metrics`, and `logs`.

```yaml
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
```

Here, the same receiver and exporter are used across all three signals, while each pipeline has its own processing chain. This does not mean traces, metrics, and logs are mixed into one data type; the Collector preserves the respective signal types.

Pipelines can have custom names, such as `traces/ingest` or `metrics/derived`. When referenced, pipeline names must be unique within the signal group and component IDs must exist.

### 8.1. Pipeline Fan-out

A pipeline can reference multiple exporters. Data after processors is sent to each declared exporter. A receiver can also be referenced by multiple pipelines. This is useful when splitting processing by signal or sending one source to multiple destinations, though duplicate ingestion and processing overhead must be considered.

If two pipelines export to the same backend and input data overlaps, the backend may receive duplicates. Sketch the data flow before adding new pipelines or exporters.

## 9. Complete Sample Configuration for Traces, Metrics, and Logs

The example below combines an OTLP receiver, shared processors, an OTLP exporter, the `spanmetrics` connector, and operational extensions:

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
    limit_mib: 1024
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: false

  debug:
    verbosity: basic

connectors:
  spanmetrics:
    histogram:
      explicit:
        buckets: [5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s]
    metrics_flush_interval: 15s

extensions:
  health_check:
    endpoint: 0.0.0.0:13133
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [health_check, pprof]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, spanmetrics]

    metrics:
      receivers: [otlp, spanmetrics]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

This is an architectural example, not a production-ready configuration to apply verbatim. Verify that the Collector distribution contains `spanmetrics`, `debug`, and the declared extensions; configure certificates for the OTLP backend; restrict access to health/profiling endpoints; and tune memory, batching, and histogram buckets based on load. The `debug` exporter must not be attached to production pipelines if it could expose telemetry data.

## 10. Environment Variables and Configuration Management

The Collector supports substituting configuration values with environment variables using the syntax supported by the version, for example:

```yaml
exporters:
  otlp/backend:
    endpoint: ${env:OTEL_BACKEND_ENDPOINT}
```

The variable value must exist in the Collector's runtime environment. If the variable is missing or invalid, the Collector may fail to start or the exporter may fail to connect. Do not put tokens, passwords, or private keys directly into committed YAML files; use a secret manager or the platform's secret injection mechanism.

Separate configurations per environment using files/ConfigMaps or platform configuration management tools. Keep component IDs and the pipeline graph consistent where possible, changing only endpoints, credentials, resource policies, and limits appropriate to each environment.

## 11. Distinguishing Component Declaration and Component Activation

A common mistake is declaring a component and forgetting to reference it under `service`.

| Declaration | Activation reference |
|---|---|
| `receivers.otlp` | `receivers: [otlp]` in one or more pipelines |
| `processors.batch` | `processors: [batch]` in a pipeline |
| `exporters.otlp/backend` | `exporters: [otlp/backend]` in a pipeline |
| `connectors.spanmetrics` | Present in exporters of source pipeline and receivers of destination pipeline |
| `extensions.health_check` | `service.extensions: [health_check]` |

A declared but unreferenced component will not participate in processing flows. When a component ID is renamed, all corresponding references must be updated.

## 12. Common Configuration Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Collector fails to start | YAML indentation error, invalid key, or component missing from distribution | Run validate with the exact binary and read startup errors |
| Receiver runs but receives no telemetry | Receiver not attached to a pipeline or wrong bind address/port | Check `service.pipelines` and listener |
| Processor has no effect | Declared but not referenced in pipeline | Check the exact component ID in `processors` |
| Exporter does not send data | Exporter not in pipeline or wrong endpoint/TLS | Check `exporters` and Collector logs |
| Connector produces no metrics | Missing reference on one side of the pipelines | Check traces pipeline exporters and metrics pipeline receivers |
| Extension inactive | Not added to `service.extensions` | Check the list of enabled extensions |
| Component ID not found | Misspelled name or wrong type | Compare IDs at top-level and in pipelines |
| Collector runs out of memory | Missing/misplaced memory limiter, queue, or batch | Check processor order and capacity |
| Duplicated metrics | Overlapping receiver/pipeline/exporter fan-out | Sketch the data flow and inspect export paths |
| Collector Contrib component does not exist | Running core distribution without the component | Use a distribution with the component or build a custom one |

## 13. Validating Configuration Before Deployment

The validation process should use the exact Collector version and distribution planned to run:

1. Check YAML syntax and indentation.
2. Confirm all component types exist in the Collector binary/container.
3. Cross-check top-level component IDs against references in `service`.
4. Check receiver endpoints and port bindings.
5. Check processor order in each signal pipeline.
6. Check exporter endpoint, protocol, TLS, and authentication.
7. Check connectors are referenced in both source and destination pipelines.
8. Check extensions are enabled via `service.extensions`.
9. Run the validate command for the Collector version in use, e.g., `otelcol validate --config=collector.yaml` or the equivalent command for the binary distribution.
10. Start in a staging environment, send test traces/metrics/logs, and verify data in the backend.

The binary name may be `otelcol`, `otelcol-contrib`, or a distribution-specific name. Use the exact deployed binary; a configuration valid for Contrib may not be valid for Core.

## 14. Collector YAML Design Workflow

When creating or modifying configuration for the module:

1. Identify telemetry sources: OTLP from Java/Spring Boot, Prometheus scrape, file logs, or other sources.
2. Declare receivers and bind/listeners matching the network topology.
3. Select needed processors for memory, batching, filtering, and enrichment.
4. Declare exporters per backend and configure TLS/authentication.
5. Add connectors only when chaining pipelines or generating derived signals.
6. Add extensions only for health, profiling, zpages, or persistent storage.
7. Assemble components in `service.pipelines` per signal.
8. Enable extensions in `service.extensions`.
9. Verify component IDs, processor order, and all fan-out paths.
10. Validate with the target distribution binary, then test end-to-end in staging.

## 15. Key Takeaways

- Top-level YAML declares receivers, processors, exporters, connectors, and extensions.
- `service.pipelines` wires components into separate flows for traces, metrics, and logs.
- Component IDs typically take the form `type` or `type/name`; pipelines must reference exact IDs.
- Receivers ingest data; processors run in order; exporters send data out.
- Connectors are typically used as an exporter in the source pipeline and a receiver in the destination pipeline.
- Extensions provide operational features and must be enabled via `service.extensions`.
- Declaring a component is not enough to activate it; it must be referenced under `service`.
- Processor order, fan-out, and the connector graph determine how data actually traverses the system.
- Component availability depends on the Collector distribution; Core and Contrib do not share the same component set.
- Validate with the exact binary/version before deployment and verify end-to-end after startup.
