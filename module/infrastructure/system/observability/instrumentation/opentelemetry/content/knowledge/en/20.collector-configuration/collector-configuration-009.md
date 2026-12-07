# `service.pipelines`: Declaring Pipelines for Traces, Metrics, and Logs

The OpenTelemetry Collector receives telemetry from applications, processes data, and forwards it to backends. The `service.pipelines` section defines which components are actually wired together for each signal. A pipeline typically consists of receivers to ingest data, an ordered list of processors, and exporters to send the results out.

With Java/Spring Boot applications, the SDK or Java Agent typically sends OTLP to the Collector over gRPC or HTTP Protobuf. The Collector can use the same OTLP receiver to ingest traces, metrics, and logs, and then route each data type into its corresponding pipeline. Clear pipeline configuration keeps telemetry paths controlled, prevents dropped signals or duplicate sends, and simplifies pinpointing errors at each stage.

## 1. What Is a Pipeline?

A pipeline is a telemetry processing path for one signal type. In the Collector, the three main pipeline types are:

- `traces`: processes spans and trace data.
- `metrics`: processes metric data points.
- `logs`: processes log records.

A pipeline has three component groups:

1. **Receivers** ingest data from OTLP, Prometheus scrape, files, or other sources.
2. **Processors** transform, filter, throttle, or batch data before export.
3. **Exporters** send data to a backend, gateway, or next destination.

```mermaid
flowchart LR
    A[Application Java / Spring Boot] -->|OTLP| B[Receiver]
    B --> C[Processor 1]
    C --> D[Processor 2]
    D --> E[Exporter]
    E --> F[Telemetry backend]
```

The order of receiver, processors, and exporter in a pipeline represents the processing flow. Receivers accept data; processors run in their declared order; exporters receive data after all processors finish.

## 2. Structure of `service.pipelines`

The Collector declares component configurations in top-level sections such as `receivers`, `processors`, `exporters`, and `connectors`. The `service.pipelines` section references those components to enable and wire them into pipelines.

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

In this example, the same `otlp` receiver handles all three signals. Each pipeline declares the signal type it processes, uses the `batch` processor, and sends to the `debug` exporter. This is a test configuration for inspecting data in Collector logs; `debug` is not a production storage backend.

### Three Points to Distinguish

- Declaring `receivers.otlp` defines the component config, but is not enough to make the component run.
- Referencing `otlp` inside `service.pipelines` puts the receiver into an active pipeline.
- One component can be referenced in multiple pipelines if it supports those signal types.

Similarly, declaring `processors.batch` or `exporters.debug` at the top level does not activate them automatically. They only participate in a pipeline when listed inside `service.pipelines`.

## 3. Component IDs and Pipeline Names

The Collector identifies components using IDs of the form `type` or `type/name`. The part before `/` is the component type; the part after is an optional instance name.

| ID | Meaning |
|---|---|
| `otlp` | Unnamed OTLP receiver |
| `otlp/backend` | OTLP exporter with instance name `backend` |
| `otlp/archive` | Another OTLP exporter with separate configuration |
| `batch` | Default batch processor |
| `batch/metrics` | Batch processor with instance name `metrics` |

Pipeline names are typically `traces`, `metrics`, `logs`; custom names can follow after `/`, such as `traces/critical` or `metrics/archive`. The prefix of the pipeline name specifies the signal type. Component IDs referenced in a pipeline must match the IDs declared in the component configuration sections verbatim.

Example:

```yaml
processors:
  batch/default:
    timeout: 5s
  batch/fast:
    timeout: 1s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch/default]
      exporters: [otlp/backend]
    metrics/fast:
      receivers: [otlp]
      processors: [batch/fast]
      exporters: [otlp/backend]
```

The IDs are illustrative examples. The `otlp` receiver and `otlp/backend` exporter must be declared in their corresponding sections of the complete configuration. Clear naming makes configurations easier to read when a Collector has multiple pipelines or export destinations.

## 4. Traces Pipeline

The `traces` pipeline processes span data sent by applications. For Java/Spring Boot, common sources are the OpenTelemetry Java Agent, Spring Boot starter, or a custom SDK configured to send OTLP to the Collector's receiver.

A traces pipeline typically needs:

- A receiver supporting traces, usually `otlp`.
- Processors for resource limiting, Resource/attribute normalization, data filtering, or sampling policies if needed.
- A `batch` processor to group spans before sending.
- An exporter to a trace backend or gateway.

Example traces pipeline exporting to a backend:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  otlp/traces_backend:
    endpoint: traces-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces_backend]
```

`insecure: true` is only appropriate for controlled test environments. Production requires TLS and authentication matching the backend. If the backend accepts OTLP over HTTP Protobuf, use the corresponding exporter/protocol and endpoint instead of keeping this gRPC config.

## 5. Metrics Pipeline

The `metrics` pipeline processes metric data points such as Sum, Gauge, Histogram, and ExponentialHistogram. Data is typically aggregated by the SDK before the Collector receives it; the Collector can enrich Resources, adjust attributes, filter metrics, or forward to a backend.

Example using an OTLP receiver, memory limiter, batch processor, and dedicated exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 10s

exporters:
  otlp/metrics_backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics_backend]
```

Do not interpret all metrics identically. Ensure the backend properly understands temporality, monotonicity, units, and histogram types. If the Collector includes processors that transform metrics, verify counts, sums, buckets, and attributes before and after transformation.

## 6. Logs Pipeline

The `logs` pipeline processes log records following the OpenTelemetry data model. Sources may be applications sending OTLP directly, logging bridges/appenders, or receivers reading logs from files/containers. When using the OTLP receiver, log records can share the receiver with traces and metrics while being routed into the `logs` pipeline.

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  otlp/logs_backend:
    endpoint: logs-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs_backend]
```

The `logs` pipeline only processes log records supplied by a receiver. It does not automatically read all log files or stdout. If the source is a file/container, you need an appropriate receiver and read permissions for the log source. If the application only adds `trace_id` to MDC without emitting log records over OTLP or a log receiver, the `logs` pipeline will not generate those records on its own.

## 7. A Complete Configuration for All Three Signals

A single Collector can share one OTLP receiver and a common set of processors for traces, metrics, and logs. Exporters can share a single OTLP gateway or split per signal.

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
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, debug]
```

In this example, each pipeline has the same receiver, processors, and exporters. `debug` helps observe data during testing; in production, it is usually removed or enabled only during active investigations. Replace the backend exporter config with real endpoints, TLS, and authentication.

## 8. Processor Order Matters

Processors execute in the order listed in `processors`. This order can change outcomes and processing cost.

A common rule of thumb:

1. Place `memory_limiter` early to reduce memory pressure when the Collector is overloaded.
2. Place processors that normalize Resource or attributes before steps relying on those values.
3. Place filter/transform processors according to the logic of what data should be kept or dropped.
4. Place `batch` near the end to group data after transformation steps.

Example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  attributes/remove_sensitive:
    actions:
      - key: user.email
        action: delete
  batch:
    timeout: 5s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/remove_sensitive, batch]
      exporters: [otlp/backend]
```

The example above illustrates deleting a sensitive attribute before export. In a full configuration, the referenced receiver and exporter must be declared. Verify the processor and syntax for your Collector distribution; components or options may vary by version.

Do not place `batch` before a processor that needs to inspect or filter individual records if that processor requires unbatched data. Read component documentation and test ordering with sample data.

## 9. One Receiver and Exporter Can Be Used Across Multiple Pipelines

A receiver supporting multiple signals can be referenced in their corresponding pipelines. The OTLP receiver is a common example: the same endpoint can ingest traces, metrics, and logs, while the Collector routes data by signal pipeline.

An exporter supporting multiple signals can also be referenced in multiple pipelines. For example, `otlp/backend` can receive data from all three pipelines and send to the same gateway. If traces, metrics, and logs backends are different systems, declare separate exporters such as `otlp/traces_backend`, `otlp/metrics_backend`, and `otlp/logs_backend`.

When reusing components, check:

- Does the component support the pipeline's signal type?
- Does the component ID in the list match the top-level declaration?
- Are the target exporter's endpoint and protocol appropriate for the signal?
- Can the processor reuse that config without breaking another signal's semantics?
- Should Resource and attributes be normalized uniformly or per signal?

Do not assume an arbitrary processor supports all three signals. Each component has a documented signal scope; pipelines must reference compatible types.

## 10. One Pipeline Can Send to Multiple Exporters

The `exporters` list can contain multiple exporters. This is fan-out: the same data after processors is sent to multiple destinations.

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/primary, otlp/archive]
```

Fan-out is suitable when sending one copy to an interactive query backend and another to long-term archive storage. Each exporter must be declared under `exporters` with its own endpoint and authentication configuration.

Fan-out also increases bandwidth and processing load. If one exporter is slow or failing, understand the retry, timeout, and backpressure behavior of both the pipeline and individual exporters. Do not leave a `debug` exporter enabled long-term in production if logged data could contain sensitive details or inflate costs.

## 11. Multiple Pipelines of the Same Signal

The Collector allows declaring multiple pipelines for the same signal using custom names, such as `traces/critical` and `traces/archive`. This is helpful when the same data source requires different processing policies or export destinations.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch/primary:
    timeout: 2s
  batch/archive:
    timeout: 10s

exporters:
  otlp/primary:
    endpoint: traces-primary:4317
    tls:
      insecure: true
  otlp/archive:
    endpoint: traces-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces/primary:
      receivers: [otlp]
      processors: [batch/primary]
      exporters: [otlp/primary]
    traces/archive:
      receivers: [otlp]
      processors: [batch/archive]
      exporters: [otlp/archive]
```

When a receiver is used in two pipelines, data can be delivered into both paths. This is intentional fan-out, meaning backends receive two copies for two storage purposes. If both pipelines export to the same backend and tenant without differentiation, traces can be duplicated.

Multiple pipelines of the same signal may also need separate processors. Do not assume two pipelines using the same processor name share runtime state or instances; each pipeline gets its own processing chain. Give components distinct names to clarify intent and avoid configuration mix-ups.

## 12. Pipelines and Connectors

A connector is a special component type that bridges two pipelines. It acts as an exporter in the source pipeline and a receiver in the destination pipeline. For example, a connector can derive metrics from trace data and feed the result into a metrics pipeline.

Conceptual flow:

```mermaid
flowchart LR
    A[OTLP receiver] --> B[Traces pipeline]
    B --> C[Span processor]
    C --> D[Connector]
    D --> E[Metrics pipeline receiver]
    E --> F[Metric processor]
    F --> G[Metrics exporter]
```

Connectors must be declared under `connectors` and referenced on both ends of the pipelines matching the signal types supported by the connector. Not every connector accepts every signal or emits the same data type; verify the specific component and Collector version. If you only need to forward traces/metrics/logs to backends, standard receiver–processor–exporter pipelines suffice.

## 13. `service.extensions` Is Not a Pipeline

Extensions provide auxiliary capabilities for the Collector, such as health checks, `pprof`, or `zPages`. They are declared in the top-level `extensions` section and enabled in `service.extensions`, not inside a pipeline's receivers/processors/exporters lists.

Example:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
```

Extensions do not replace pipelines. A Collector with a health check endpoint still needs `service.pipelines` to ingest and process telemetry. Conversely, working pipelines do not mean the health check extension is enabled.

## 14. Common Pipeline Configuration Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Collector starts but ingests no telemetry | Receiver declared but not referenced in pipeline | Check `service.pipelines.*.receivers` |
| Pipeline fails to initialize | Wrong component ID or undeclared component | Match IDs between top-level and pipeline |
| Traces work but metrics/logs are missing | Only traces pipeline declared or receiver lacks signal support | Check each signal pipeline and receiver capabilities |
| Exporter unused | Exporter declared but not added to pipeline | Check `service.pipelines.*.exporters` |
| Processor does not run | Not listed or placed in wrong order | Check `processors` list and execution order |
| Data exported twice | Same receiver fanned out to multiple pipelines or multiple exporters share target | Diagram routing and inspect backend/tenant |
| Pipeline receives wrong signal | Invalid pipeline name type or component lacks signal support | Check `traces`, `metrics`, `logs` names and component docs |
| Collector reports nonexistent component | Binary distribution lacks component or misspelled name | Check distribution and component ID |
| Backend receives no data | Wrong endpoint, TLS, authentication, or network | Check exporter logs and connectivity from Collector |
| Collector overloaded | Inappropriate batch/queue, memory limit, or pipeline count | Monitor memory, queues, export latency, and dropped data |

## 15. Validating Configuration Before Deployment

Before restarting the Collector, check the configuration layer by layer:

1. Components are declared at the top level under the right kind: receiver, processor, exporter, connector, or extension.
2. Component IDs are referenced accurately in pipelines.
3. Every pipeline has a valid signal name: `traces`, `metrics`, or `logs`, optionally with a custom suffix.
4. Receivers support the pipeline's signal.
5. Processors support the signal and are in the right order.
6. Exporters support the signal and have valid endpoints/protocols.
7. Pipelines are enabled under `service.pipelines`.
8. Required extensions are enabled separately under `service.extensions`.
9. There is no unintended fan-out to the same backend.
10. Resource, attributes, sampling, temporality, and security align with system policies.

Use the validate command of the exact deployed Collector binary, for example:

```bash
otelcol validate --config=/etc/otelcol/config.yaml
```

If using the contrib distribution, replace `otelcol` with the corresponding binary name. The `validate` command checks structure and component initialization against that binary; it does not prove the backend endpoint is reachable or that data is queried properly.

Once the config is valid, run the Collector in staging and send a test request from the Java/Spring Boot application. Inspect Collector logs, the debug exporter, or the backend to confirm each signal flows through the right pipeline. Deploy to production only after verifying both ingestion and export paths.

## 16. Example Connecting with a Java/Spring Boot Application

Suppose the application sends all three signals via OTLP HTTP Protobuf to the Collector:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

The Collector enables the HTTP receiver and references it in all three pipelines:

```yaml
receivers:
  otlp:
    protocols:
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
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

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

The application sends HTTP Protobuf to port `4318`; the Collector forwards to the backend over OTLP gRPC port `4317`. Both ends can use different protocols. In production, configure TLS and authentication for the backend exporter; `insecure: true` here is only to illustrate a test environment.

If the application only enables the traces exporter, the metrics/logs pipelines will not automatically receive data. Enable the corresponding instrumentation and exporters in the application as well, and verify the Collector-side pipelines.

## 17. `service.pipelines` Design Checklist

- [ ] Identified data sources for traces, metrics, and logs.
- [ ] Every component is declared at the top level and referenced under `service`.
- [ ] Separate pipelines exist for each signal to be ingested.
- [ ] Pipeline names match signals and component IDs match declarations.
- [ ] Receivers support the declared signals.
- [ ] Processors are of the right types and in the right order.
- [ ] `batch` is placed after necessary filter/transform steps.
- [ ] Exporters have appropriate endpoints, protocols, TLS, and authentication.
- [ ] Fan-out and multiple pipelines per signal are intentional.
- [ ] Connectors, if any, are connected properly in source and destination pipelines.
- [ ] Extensions are enabled separately in `service.extensions`.
- [ ] Configuration validated with the exact Collector distribution.
- [ ] Test data sent and verified at Collector/backend for each signal.
- [ ] Export failures, queue pressure, memory, and dropped telemetry are monitored.

## 18. Design Principles

`service.pipelines` is where receivers, processors, and exporters are enabled and wired per signal. The `traces` pipeline processes span data; `metrics` processes metric data points; `logs` processes log records. Components must be declared in their corresponding configuration sections and referenced by exact ID in pipelines. Processors execute in the listed order; exporters receive data after processing steps.

With Java/Spring Boot, a single OTLP receiver can accept all three signals, yet the Collector still needs corresponding pipelines and the application must actually emit each signal. Only create multiple pipelines, fan-out, or connectors when routing goals are clear; check component support, duplicate paths, endpoints, and processor order. Validate configuration with the exact binary, then send test data across each signal to verify the end-to-end path before production deployment.
