# Collector: Ingesting, Transforming, and Forwarding Signals

In a system consisting of multiple Java/Spring Boot applications, each service may emit traces, metrics, and logs in its own way. If every application had to independently configure connections, authentication, batching, retries, and backends, operations teams would repeat extensive configuration and struggle to apply shared policies. The OpenTelemetry Collector solves telemetry transport and processing in an independent layer: it receives data from applications or infrastructure systems, processes it through pipelines, and forwards it to storage or analysis systems.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, the Collector is the component bridging instrumentation in Java/Spring Boot applications with the observability platform. It standardizes how traces, metrics, and logs are ingested, applies centralized processing policies, and decouples applications from specific backends. The Collector does not invent business semantics that the application has not instrumented; it processes and forwards data emitted by sources.

## 1. Position of the Collector in the OpenTelemetry Architecture

An application can use the OpenTelemetry SDK or Java Agent to generate telemetry. The SDK provides the API and exporter configuration; the Java Agent can automatically instrument many popular libraries while allowing manual spans in application code. Data is then sent via OTLP to the Collector. The Collector receives the data, executes pipelines, and exports to the corresponding backends.

```mermaid
flowchart LR
    A[Java / Spring Boot<br/>SDK or Java Agent] -->|OTLP| B[OpenTelemetry Collector]
    C[Host / Container / Platform] -->|OTLP or matching receiver| B
    B --> D[Receivers]
    D --> E[Processors]
    E --> F[Exporters]
    F --> G[Trace backend]
    F --> H[Metrics backend]
    F --> I[Log backend]
```

The Collector can run as a standalone process, a per-host service, a sidecar, or a shared gateway pool. The deployment model depends on scale, network boundaries, security requirements, and operational capabilities. In every model, distinguish two responsibilities: instrumentation decides **what happened inside the application**, whereas the Collector decides **how telemetry is received, processed, and forwarded**.

The Collector is also not a storage backend. It typically holds data in memory or queues briefly for processing and forwarding. Historical querying, dashboards, alerting, and trace investigation are handled by downstream receiving systems.

## 2. Components That Make Up a Collector

Collector configuration is organized from components. A component is declared in its corresponding section and activated when referenced under `service`.

| Component | Role | Examples |
|---|---|---|
| Receiver | Ingests telemetry from applications or data sources | `otlp`, `prometheus`, `hostmetrics`, `filelog` |
| Processor | Inspects, enriches, filters, samples, or batches data | `memory_limiter`, `batch`, `attributes`, `filter`, `transform`, `tail_sampling` |
| Exporter | Sends telemetry to a backend or downstream system | `otlp`, `otlphttp`, `debug`, `prometheusremotewrite` |
| Connector | Links two pipelines and can convert signals | `spanmetrics`, `servicegraph` |
| Extension | Provides supporting capabilities for the Collector process | `health_check`, `pprof`, `zpages`, `file_storage` |

Available components can vary across Collector distributions. Some components belong to the core distribution, while others exist only in the contrib distribution or custom organization-built distributions. Before using a component name in configuration, confirm that the deployed binary actually includes that component.

### Receiver: Bringing Data into the Collector

A receiver is the entry point of a pipeline. A receiver can open an endpoint for applications to push telemetry to, or actively scrape a data source periodically.

- `otlp` receives traces, metrics, and logs over the OpenTelemetry Protocol. It supports gRPC and HTTP; Java applications typically use OTLP/gRPC or OTLP/HTTP depending on exporter configuration.
- `prometheus` scrapes Prometheus exposition format endpoints, useful when an application or system already exposes metrics in this format.
- `hostmetrics` collects host CPU, memory, disk, and network metrics.
- `filelog` reads logs from files per configuration and typically requires a distribution containing the corresponding component.

A receiver only accepts the signal types it supports. An OTLP receiver can serve multiple pipelines, though traces, metrics, and logs are still processed in separate pipelines. Common OTLP ports are `4317` for gRPC and `4318` for HTTP; this is a widespread convention, not a strict requirement if configurations use other ports.

### Processor: Processing Data in Transit

Processors run between receivers and exporters. The declaration order in a pipeline is the execution order, so choose an order aligned with purpose and cost.

- `memory_limiter` protects the Collector when memory pressure rises. It is typically placed at the beginning of a pipeline to throttle incoming data as the process approaches limits.
- `batch` groups multiple records before sending, reducing overhead and improving export efficiency. It is typically placed near the end of a pipeline.
- `attributes` can add, modify, or delete attributes according to rules. For example, standardizing an environment attribute or stripping fields not permitted to be forwarded.
- `resource` or `resourcedetection` can enrich or detect attributes describing the emitting source, depending on the component and deployment environment.
- `filter` drops data based on conditions; `transform` mutates data according to supported rules.
- `tail_sampling` decides whether to keep a trace after observing its spans, such as prioritizing traces with errors or high duration.

Processors must be applied intentionally. Deleting attributes can protect sensitive data but can also strip diagnostic details. Adding attributes can help distinguish environments, but high-cardinality values in metrics still impose heavy costs on backends. Filtering too early can drop data needed by a connector or another pipeline.

### Exporter: Forwarding Data to Destinations

Exporters send data out of a pipeline. `otlp` typically uses gRPC to send to another Collector or compatible backend; `otlphttp` sends via HTTP; `debug` helps inspect data during development and verify configuration. One pipeline can have multiple exporters to send the same signal to multiple destinations.

When sending to a backend, configure appropriate endpoints, protocols, authentication, TLS, and retry/queue policies. Endpoints, headers, or tokens must be managed as sensitive configuration; never write secrets directly into repositories or logs. If the backend requires authentication, use secrets or securely managed environment variables.

### Connector: Linking Pipelines

A connector acts as both an exporter for a source pipeline and a receiver for a target pipeline. This allows data from one signal to generate or feed data into another pipeline. For example, the `spanmetrics` connector can aggregate span data into count and duration metrics; `servicegraph` can generate metrics describing relationships between services.

Connectors are useful for deriving an aggregated view from existing telemetry without manually instrumenting an extra metric in every service. However, generated metrics still need cardinality rules, attribute naming conventions, and retention policies. The connector must also be present in the active distribution.

### Extension: Process-Supporting Capabilities

An extension is not a standard telemetry processing step in a pipeline. It provides capabilities for the Collector process itself, such as health check endpoints (`health_check`), profiling (`pprof`), diagnostic pages (`zpages`), or state storage for certain queue mechanisms (`file_storage`). Administrative endpoints must be access-restricted since they can expose operational information.

## 3. Pipelines as Signal Paths

A pipeline defines which receivers ingest data, which processors handle it, and which exporters send it out. The Collector organizes separate pipelines for `traces`, `metrics`, and `logs`. One receiver can be used across multiple pipelines; one exporter can also be referenced by multiple pipelines if the component supports the corresponding signal.

```mermaid
flowchart TD
    R[OTLP receiver] --> T[Traces pipeline]
    R --> M[Metrics pipeline]
    R --> L[Logs pipeline]
    T --> TP[Memory limiter / sampling / batch]
    M --> MP[Memory limiter / attributes / batch]
    L --> LP[Memory limiter / filtering / batch]
    TP --> TE[Trace exporter]
    MP --> ME[Metrics exporter]
    LP --> LE[Logs exporter]
```

Independent pipelines allow applying policies per signal. For example, tail sampling applies only to traces; metrics may need to retain full aggregated measurements; logs may need sensitive field filtering under separate rules. If an application only sends traces and metrics, the logs pipeline will not automatically generate log records to fill the gap.

When a pipeline has multiple exporters, the Collector can fan out data to multiple destinations. When needing to send data from one pipeline to another, use an appropriate connector. Simply declaring a component under `receivers`, `processors`, or `exporters` is not enough to activate it; a pipeline must reference that component under `service.pipelines`.

## 4. Example Collector Configuration Receiving OTLP and Exporting Data

The example below receives all three signals over OTLP/gRPC or OTLP/HTTP, limits memory, batches records, and exports via `debug`. The goal of this configuration is to verify the data path in development environments; `debug` is not a production storage backend.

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
    send_batch_size: 1024
    timeout: 5s

exporters:
  debug:
    verbosity: basic

extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
```

A Java application can point its OTLP exporter to the Collector. Environment variable example when using OTLP/gRPC:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
```

These variables specify the destination and signals the application will export. For the logs pipeline to receive data, the application needs a compatible logging integration or log bridge to convert log records into OpenTelemetry; enabling `OTEL_LOGS_EXPORTER` does not automatically turn every SLF4J call into a log record. Similarly, the SDK or Java Agent must be properly configured and loaded for the application to actually emit telemetry.

In production environments, replace `debug` with a backend-compatible exporter, add TLS and authentication, restrict receiver access, and consider sending queues and retries. Specific component configuration may vary by Collector version and distribution; validate the configuration against the exact binary to be deployed.

## 5. Enriching and Standardizing Data

The Collector can add metadata so multiple services are observed consistently. Examples include:

- Attaching resource attributes such as `deployment.environment.name`, `cloud.region`, `k8s.cluster.name`, or host details if the data source did not provide them.
- Normalizing attribute names or values across services so dashboards can group data consistently.
- Adding deployment environment details from the platform running the Collector, if resource detection components are appropriately configured.
- Removing or filtering attributes not permitted to leave the network zone or organization.

Distinguish resource attributes from span, log record, or metric datapoint attributes. Resource describes the telemetry-emitting source; record-level attributes describe a specific event or measurement. Attaching `service.name` as an arbitrary attribute on individual spans can create inconsistencies with the signal's resource.

OpenTelemetry semantic conventions standardize common names such as service, HTTP, database, and messaging attributes. When adding custom business attributes, use an application namespace and standardize naming across services. Do not arbitrarily rename standard attributes if backends or query tools rely on them.

The Collector is also a suitable place to enforce shared data policies, though it should not be treated as the sole safeguard. Applications should avoid instrumenting secrets in the first place; the Collector can filter further as a defense-in-depth layer. When stripping sensitive data, check traces, metrics, and logs alike because the same value can appear across multiple signal types.

## 6. Sampling and Trace Processing in the Collector

Head sampling is typically performed in the SDK or Java Agent where the trace starts. This decision reduces data at the source, meaning the Collector only receives traces that were sent. Tail sampling occurs after the Collector observes spans and can keep traces based on final outcomes, such as keeping traces with error status or durations exceeding a threshold.

Tail sampling requires an appropriate architecture:

1. Spans belonging to the same trace must reach the same Collector making the sampling decision.
2. The Collector must hold trace state long enough to receive related spans.
3. Limits must be placed on memory, pending trace counts, and wait times to prevent unbounded resource growth.
4. When running multiple gateways, a trace-ID-based routing mechanism—typically via a load-balancing layer supporting trace distribution—is required so spans of the same trace are not split across different Collectors.

Tail sampling does not replace metrics. If only error or slow traces are retained, remaining traces do not represent total traffic volume. Aggregated metrics still must be collected fully under an appropriate policy. Also verify processor and connector ordering so filtering or transformation prior to sampling does not strip attributes required by sampling rules.

## 7. Choosing a Deployment Model: Agent and Gateway

There are two common Collector deployment models. They can be used standalone or combined.

| Model | How It Works | Strengths | Considerations |
|---|---|---|---|
| Agent | Collector runs close to the application, e.g., host daemon, Kubernetes DaemonSet, or sidecar | Reduces network hops; aggregates data per node; easily collects local telemetry | Requires managing many instances and uniform configuration |
| Gateway | A shared pool of Collectors receiving data from multiple apps or agents | Centralizes authentication, processing, sampling, and routing | Needs scaling with load, endpoint protection, and avoiding bottlenecks |
| Agent plus gateway | Apps send to agents; agents forward to gateways | Separates local collection from centralized processing | Adds a network hop and an extra layer to monitor |

```mermaid
flowchart TD
    subgraph Workloads
      A[Spring Boot service A] --> AG1[Node agent]
      B[Spring Boot service B] --> AG2[Node agent]
      C[Spring Boot service C] --> AG3[Node agent]
    end
    AG1 --> GW[Collector gateway pool]
    AG2 --> GW
    AG3 --> GW
    GW --> TB[Trace backend]
    GW --> MB[Metrics backend]
    GW --> LB[Log backend]
```

In Kubernetes, agents are commonly deployed as a DaemonSet to receive telemetry from workloads on each node or collect node metrics. Gateways are commonly a multi-replica Deployment fronted by an internal Service. If gateways perform tail sampling, the routing layer in front must ensure spans of the same trace reach the same replica. Without tail sampling, simpler distribution strategies can be chosen depending on exporters and operational requirements.

Not every system needs both agents and gateways. A small application can send directly to a gateway. A single host can use a local Collector. Base the model on trust boundaries, throughput, infrastructure data collection needs, and operational capacity, rather than adding extra layers without clear benefit.

## 8. Reliability, Load, and Scalability

Because the Collector sits on the telemetry transport path, it must be designed to handle traffic spikes and temporary backend outages. Key mechanisms to consider:

- **Batching:** groups data to reduce send calls and network overhead. Too-large batches increase memory and latency; too-small batches increase request counts.
- **Memory limiter:** limits memory pressure and helps the Collector respond when load exceeds processing capacity.
- **Sending queue:** holds data waiting to be sent when backends are slow or temporarily unavailable. Queue sizing must be based on traffic volume and expected outage durations.
- **Retry:** retries transient failures with bounded limits and backoff. Retries cannot resolve persistent configuration or authentication errors.
- **Persistent storage:** if needing to survive Collector restarts, disk-backed queues can be used where supported by the exporter/component. Disk capacity, permissions, and data lifecycle on disk must be managed.
- **Scaling:** increase replica counts or split pipelines by load and signal type. When scaling, understand state requirements of processors like tail sampling and how data is routed.

No queue has infinite capacity. If a backend stops accepting data longer than the queue can absorb, the Collector may have to reject or drop telemetry. Set clear limits and alerts, and decide which signals have higher priority. Unbounded retries can fill queues and destabilize the process.

When capacity planning, measure average and peak throughput per signal, record sizes, number of pipelines, number of exporters, and processing complexity. Transform processors, tail sampling, and multi-exporter fan-out all consume CPU or memory. Load-test with realistic data rather than relying solely on application request counts.

## 9. Securing Ingress and Egress Paths

The Collector often sits between multiple network zones and can ingest data from many applications. Protect both receiving endpoints and outgoing connections:

1. Expose receivers only on internal networks or required interfaces; use firewalls or network policies to restrict senders.
2. Use TLS or mTLS when telemetry crosses untrusted networks. Authenticate clients to prevent unauthorized sources from sending data to the Collector.
3. Use authentication with backends and manage tokens, certificates, and private keys via a secret manager or platform secret mechanism.
4. Do not put sensitive data in baggage, span attributes, log bodies, or metric attributes. Apply filtering at the source and re-verify at the Collector.
5. Restrict access to administrative endpoints such as health, profiling, and diagnostic pages.
6. Treat data stored in disk queues as sensitive: restrict file permissions, encrypt volumes if needed, and define deletion policies.

A receiver listening on `0.0.0.0` in example configurations accepts connections on all interfaces. In real environments, ensure only authorized workloads can reach that port. For a Collector serving only applications on the same machine, consider binding to loopback; in Kubernetes, use internal Services and appropriate network policies.

## 10. Observing the Collector Itself

The Collector itself can fail: receivers not ingesting data, processors overloaded, exporters unable to connect to backends, queues growing, or data being dropped. Therefore, monitor the Collector's health using internal metrics, operational logs, and health check endpoints.

Indicators to track include:

- Volume of spans, metric points, and log records received, exported, and refused.
- Send failure counts, retries, timeouts, and exporter status.
- Queue size, queued item count, and wait times if components expose those metrics.
- CPU usage, memory usage, file descriptors, and queue storage capacity.
- Processor drop counts or sampling keep/drop trace counts.
- Health check status and Collector restart counts.

Health checks only indicate that the process or extension is responding under configured conditions; they do not necessarily prove the final backend is receiving all data. Combine internal Collector metrics with exporter statuses and backend data checks. Avoid using the failing pipeline itself as the sole path for alerting on that failure.

## 11. Troubleshooting Collector Pipeline Issues

| Symptom | Area to Check | Resolution Direction |
|---|---|---|
| Application cannot connect | Receiver, DNS, port, protocol, TLS, and auth | Verify endpoint, gRPC/HTTP port, certificates, and network permissions |
| Collector running but no traces visible | Traces pipeline, receiver, and exporter | Confirm components are declared and referenced in `service.pipelines.traces` |
| Only logs are missing | Logging bridge/appender and logs pipeline | Verify the application actually exports log records over OTLP |
| Backend has no data | Exporter, endpoint, auth, retry, and queue | Check send errors, credentials, and backend status |
| Data dropped under high load | Memory limiter, queue, batch, and CPU/memory | Measure load, adjust capacity, and review limits |
| Traces split into multiple segments | Propagation and gateway routing | Check trace context and trace-ID-based span distribution if using tail sampling |
| Metric cardinality increasing | Attributes, connectors, and source instrumentation | Remove near-unique dimensions; normalize value sets |
| Collector reports healthy but backend lacks data | Exporter and internal metrics | Cross-check received/exported counts, exporter errors, and backend data |

When investigating, start by identifying the missing signal and time window. Then trace the path: is the application emitting data, is the receiver ingesting it, is a processor filtering or refusing it, is the exporter sending successfully, and is the backend storing it? This step-by-step approach narrows down the fault location without changing multiple configurations at once.

Before deploying a new configuration, validate syntax and component availability using the validate tool of the exact distribution binary in production. Command names and flags may differ across distributions, such as core versus contrib binaries. After deployment, verify receivers, exporters, and internal metrics with an identifiable test telemetry flow.

## 12. Workflow for Designing a Spring Boot Service Pipeline

For a service such as `orders-api`, design in the following sequence:

1. **Identify sources and signals.** The application emits traces and metrics via the OpenTelemetry SDK/Java Agent; logs are sent via logging integration if needed. Infrastructure sources can use dedicated receivers.
2. **Choose the receiving point.** Decide whether the application sends directly to a gateway or first to a local agent. Choose OTLP/gRPC or OTLP/HTTP and define internal endpoints.
3. **Set resource identity.** Ensure consistent `service.name`, version, and environment to analyze by service and deployment version.
4. **Create separate pipelines per signal.** Traces, metrics, and logs need matching receivers, processors, and exporters. Only declare pipelines for signals actually being sent.
5. **Order processors purposefully.** Place memory protection early, normalize or filter per policy, apply trace sampling if needed, and batch near export.
6. **Choose exporters and delivery policies.** Configure backend endpoints, TLS, authentication, retries, and queues per reliability requirements.
7. **Secure and monitor the Collector.** Restrict receiver access, manage secrets, and track queues, exporter errors, and process resources.
8. **Verify end-to-end.** Send a test request, confirm the trace appears in the backend, metrics increment accurately, and logs carry trace context if logging integration is enabled.

A good pipeline preserves three properties: data reaches the right destination, processing policies are explainable, and transport health is observable. When those conditions are met, the Collector becomes a reliable infrastructure layer enabling Java/Spring Boot applications to send consistent telemetry to observability systems and support cross-service request investigation.
