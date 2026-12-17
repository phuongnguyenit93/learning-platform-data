# How Receiver, Processor, Exporter, Connector, and Extension Relate

Jaeger v2 is built on the OpenTelemetry Collector platform. Consequently, Jaeger v2 configuration uses the Collector's component model to receive, process, forward, and serve telemetry data. The five common component types are **receiver**, **processor**, **exporter**, **connector**, and **extension**. They serve different roles but are wired together in the `service` section to form a complete running system.

For traces, the basic flow is that a receiver accepts spans, processors transform or filter spans in declared order, and an exporter writes or sends spans to a destination. A connector can bridge two pipelines, for example turning traces into metrics. Extensions supply shared services or capabilities for the Collector process, such as health checks, Jaeger storage configuration, or the query interface. Understanding these relationships helps read Jaeger v2 configurations, determine which component is active, and pinpoint where data loss occurs.

## 1. Component and pipeline model

A Collector configuration file typically has two major parts:

- Component declaration sections such as `receivers`, `processors`, `exporters`, `connectors`, and `extensions`. Each section describes the component type, instance identifier, and specific settings.
- The `service` section specifies which extensions are enabled and which pipelines run. Declaring a component at the top does not mean it is participating in data processing; it must be referenced in `service.extensions` or in a pipeline.

For a traces pipeline, the typical model is:

```text
                    +--------------------+
                    |      Receiver      |
                    | accepts OTLP from  |
                    | apps / Collectors  |
                    +---------+----------+
                              |
                              v
                    +--------------------+
                    |     Processor      |
                    | filter, sample,    |
                    | batch, enrich data |
                    +---------+----------+
                              |
                              v
                    +--------------------+
                    |      Exporter      |
                    | writes or sends    |
                    | traces             |
                    +---------+----------+
                              |
                              v
                       Trace storage
```

In real configurations, a pipeline can have multiple receivers and multiple exporters. A receiver can feed multiple pipelines; a pipeline can fan out to multiple exporters. A connector adds a bridge between pipelines, while extensions provide services outside this data flow.

## 2. Receiver: telemetry ingestion point

A receiver accepts data from applications, agents, or another telemetry system. It is responsible for opening an endpoint or connecting to a data source, decoding the protocol, and passing data into a pipeline of the matching signal type.

In Jaeger v2, the most common receiver for traces is `otlp`. OTLP supports gRPC and HTTP; the commonly used default ports are `4317` and `4318`, respectively. Actual ports depend on the configured endpoint and how Services, Ingresses, or proxies map them in the deployment environment.

Example OTLP receiver declaration:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

The declaration above only defines configuration for the receiver. For the receiver to actually accept traces, it must be added to a pipeline under `service.pipelines`:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

A receiver can be used across multiple pipelines. For example, if the same OTLP source feeds two pipelines with different goals, reference the receiver in both pipelines and account for processing cost, sampling, and potential data duplication at destinations.

When traces do not appear in Jaeger, verify that applications send to the right endpoint, protocol, and network path; the receiver is enabled in the traces pipeline; ports are properly exposed; and receiver logs/metrics show no errors or data rejections. A receiver that is only declared without being referenced in a pipeline produces no useful ingestion flow.

## 3. Processor: processing data between input and output

A processor receives telemetry from a receiver or connector, processes the data, and forwards it to the next processor or exporter. Processors are applied in the exact order listed in the pipeline's `processors` array. Ordering can change outcomes: for instance, data should be normalized before filtering by attribute; batching is typically placed after transformation or filtering processors.

Several common processors:

| Processor | Role | Use Case |
|---|---|---|
| `memory_limiter` | Bounds memory usage and applies backpressure when the process nears thresholds | Protects the Collector during traffic surges or backend slowdowns |
| `batch` | Groups multiple spans into batches before export | Reduces send calls and improves exporter efficiency |
| `attributes` | Adds, updates, or deletes span attributes | Standardizes or strips unnecessary fields |
| `resource` | Modifies resource attributes | Normalizes metadata such as environment or namespace |
| `filter` | Drops telemetry matching conditions | Reduces unneeded storage or blocks unwanted data |
| `tail_sampling` | Decides whether to keep or drop traces based on received trace data | Prioritizes retaining error traces or high-latency traces |

Component names and availability depend on the Collector distribution packaged in Jaeger v2. Only declare processors compiled into the running binary; if a component is not built in, the Collector may fail on startup with an unknown component error.

Example pipeline using `memory_limiter` before `batch`:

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

In this example, data passes through `memory_limiter` first and is then batched. Memory limits and batch sizes are illustrative; compute them from container limits, actual traffic, and span sizes. Batching can introduce a small export delay while waiting to fill a batch or reach the flush timeout.

### Sampling and processors

Sampling can occur in the application SDK or in the Collector. Head sampling in the SDK decides early when a trace starts; unsampled data is typically never sent to Jaeger. Tail sampling in the Collector needs to observe enough spans of a trace before deciding, so it typically retains state and memory for a window of time.

When using `tail_sampling`, ensure spans belonging to the same trace are routed to the same collector or stateful processing group. If spans of a single trace scatter across independent instances, the processor may see only part of the trace and make inaccurate sampling decisions. Configure policies, wait times, memory limits, and routing mechanisms appropriate to the deployment scale.

Processors can intentionally drop data—for example, filters or sampling dropping certain spans. Therefore, when a trace is missing a segment, check both the receiver and the processor order and sampling policies before concluding that the exporter or storage is failing.

## 4. Exporter: sending telemetry to a destination

An exporter receives processed data from processors and sends it to a target system. The destination can be a trace storage backend, another Collector, or a metrics/logs system. In Jaeger v2, the Jaeger storage exporter is typically configured to write traces to the backend declared in the storage extension.

Example Jaeger exporter referencing a backend named `primary`:

```yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: primary
```

The value `primary` is the backend name defined in Jaeger's storage configuration. The exporter must be referenced in the traces pipeline; if it is only declared without appearing in `service.pipelines.traces.exporters`, it receives no spans from that pipeline.

A single pipeline can have multiple exporters. For instance, traces can be written to storage for querying in Jaeger while also forwarded to another Collector for additional processing. This fan-out increases traffic and cost; account for retries, timeouts, backpressure, and the risk of a slow exporter impacting the pipeline.

Exporters can report errors due to an unavailable backend, wrong credentials, TLS mismatches, exhausted connections, capacity limits, or timeouts. Monitor exporter sent/failed metrics and error logs. If receiver accepted rises while exporter sent does not, inspect the processing path downstream of the receiver.

## 5. Connector: linking pipelines and converting signals

A connector is a special component that acts as an exporter on an output pipeline and a receiver on an input pipeline. This allows it to consume data from one pipeline, aggregate or convert it, and feed data into another pipeline. A connector is not simply a processor placed between two processors; it forms a boundary between pipelines.

A common example is `spanmetrics`: the connector receives spans from the traces pipeline, aggregates metrics such as request counts, errors, and latency histograms, and emits metrics into a metrics pipeline.

```text
Traces pipeline
  OTLP receiver
      |
  processors
      |
  +---+----------------------------+
  |                                |
  v                                v
jaeger_storage_exporter        spanmetrics connector
  |                                |
  v                                v
Jaeger trace storage         Metrics pipeline
                                  |
                              metrics exporter
                                  |
                                  v
                           Metrics backend
```

Declare the connector and reference it in both pipelines in its two roles:

```yaml
connectors:
  spanmetrics:
    namespace: traces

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

In a complete configuration, also declare the `otlp/metrics` exporter with the endpoint of the metrics Collector or backend. Connector configuration and supported fields vary by component version; the example above illustrates pipeline relationships rather than a complete drop-in production file. The `spanmetrics` connector must also exist in the running Collector distribution.

Connectors are useful when generating metrics from traces or chaining signal pipelines. The traces pipeline can continue sending spans to Jaeger storage while the same data passes through the connector to generate metrics. Both branches serve distinct purposes: traces preserve per-execution details, while metrics provide time-series aggregations.

## 6. Extension: services supporting the Collector lifecycle

Extensions provide supporting capabilities for the Collector process and other components. Extensions do not sit inside the pipeline's receiver → processor → exporter chain. They are enabled in `service.extensions` and typically start, serve, and stop alongside the Collector process.

Common extensions include `health_check`, `pprof`, and `zpages` for health checks, profiling, or internal inspection. Jaeger v2 also uses dedicated extensions to configure storage and provide query functionality.

In Jaeger v2 configurations, you may encounter the following roles:

| Component | Role in Jaeger v2 | Related Components |
|---|---|---|
| `jaeger_storage` extension | Declares named trace storage backends for Jaeger components to reference | `jaeger_storage_exporter`, `jaeger_query` |
| `jaeger_storage_exporter` exporter | Writes spans to the selected backend | Backend declared by `jaeger_storage` |
| `jaeger_query` extension | Provides Query API and Jaeger UI backed by configured storage | Trace backend and query config |
| `health_check` extension | Exposes a process health check endpoint | Kubernetes probes or monitoring systems |

Remember that the same backend can be used by the exporter for writing and by Query for reading. If the exporter writes to backend `primary` while Query reads another backend, data may be saved successfully yet users still find nothing in the UI.

## 7. Assembling components in a Jaeger v2 configuration

The following example illustrates a minimal configuration for traces: an OTLP receiver ingests data, processors limit memory and batch spans, an exporter writes to a memory backend, and extensions provide storage, query, and health check.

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

Read the configuration in this order:

1. `extensions.jaeger_storage` creates a backend named `primary`; in this example the backend is memory, suitable for short-term testing.
2. `extensions.jaeger_query` configures trace querying from backend `primary`.
3. `receivers.otlp` opens endpoints to accept OTLP/gRPC and OTLP/HTTP.
4. `processors` defines two data processing steps; the pipeline order is `memory_limiter` then `batch`.
5. `exporters.jaeger_storage_exporter` writes traces to backend `primary`.
6. `service.extensions` enables all three extensions; `service.pipelines.traces` wires receiver, processors, and exporter into the active trace flow.

The memory backend is generally unsuitable for durable production storage because data depends on process lifetime and memory limits. In real deployments, choose a supported backend and configure appropriate capacity, authentication, TLS, retention, and resources. Components and configuration fields must exist in the exact Jaeger v2 version in use; verify against version docs and the deployed binary.

## 8. Declaring a component vs. activating a component

A common configuration mistake is seeing a component present in YAML and assuming it is running. In the Collector model, distinguish two steps:

- **Declaration:** configuring a component under `receivers`, `processors`, `exporters`, `connectors`, or `extensions`.
- **Activation and wiring:** referencing the component in `service.pipelines` or `service.extensions`.

For example, the `otlp` receiver may be properly declared, yet if the traces pipeline omits `otlp` from `receivers`, that pipeline does not use it. Likewise, `health_check` must appear in `service.extensions` to be started. A connector must appear in the source pipeline's exporters list and the destination pipeline's receivers list.

Components are identified by type and name. For example, `otlp` is an OTLP-type receiver with the default name; `otlp/metrics` is another instance of the same OTLP exporter type. The identifier is used when referencing inside pipelines. This allows configuring multiple instances of the same type with different endpoints or purposes, provided names do not collide and the component is supported.

## 9. Troubleshooting based on component relationships

| Symptom | Where to Check | How to Verify |
|---|---|---|
| Applications fail to send OTLP | Receiver, endpoint, protocol, and Service/Ingress | Check endpoint config, receiver logs, ports, and network connectivity |
| Receiver ingests but no traces appear in UI | Traces pipeline, processors, exporter, and storage/query | Verify components are referenced in `service`, check processor/exporter logs, and verify read/write backends |
| Part of the spans disappear | Filters, sampling, tail sampling, and trace routing | Check processor order, sampling policies, memory pressure, and trace distribution across collectors |
| Exporter reports errors | Endpoint/backend, TLS, authentication, timeouts, and retries | Read exporter logs, sent/failed metrics, and backend health |
| No metrics generated from traces | Connector, metrics pipeline, and metrics exporter | Confirm connector is in traces exporters and metrics receivers; check metrics backend |
| Health check does not work | Extension not enabled or endpoint unreachable | Check `service.extensions`, bind address, port, and Kubernetes probes |
| Traces written but Query finds nothing | Exporter and Query backend configs mismatched | Compare backend names referenced in exporter and `jaeger_query` |

Trace the flow across each boundary: application → receiver → processor → exporter → storage → Query. If metrics from traces are expected, also inspect connector → metrics pipeline → metrics exporter. At each hop, use internal logs and metrics to identify where data was accepted, processed, sent, or refused.

## 10. Pipeline design checklist

- Receiver is declared, enabled in the right pipeline, and exposes endpoints matching applications.
- Processors are declared in the right pipeline; ordering fits filtering, sampling, enrichment, and batching needs.
- Exporters point to the right destinations; timeout, retry, TLS, and authentication settings are appropriate.
- Connectors are wired in both source and destination pipelines, and the component exists in the distribution.
- Required extensions are enabled in `service.extensions` and their endpoints are properly secured.
- Jaeger storage exporter and Jaeger Query reference the same intended backend.
- CPU/memory resources, queue bounds, sampling, and storage capacity match expected traffic.
- Internal logs and metrics suffice to detect receiver refused, exporter failed, processor errors, and overloaded backends.
- Component names, YAML structure, and configuration fields are verified against the deployed Jaeger v2 release.

Once you grasp the relationships among components, you can read a Jaeger v2 configuration as a processing graph: receivers provide inputs, processors transform data, exporters forward data to targets, connectors bridge pipelines, and extensions supply supporting services. `service` is where those parts are activated and wired into a working system.
