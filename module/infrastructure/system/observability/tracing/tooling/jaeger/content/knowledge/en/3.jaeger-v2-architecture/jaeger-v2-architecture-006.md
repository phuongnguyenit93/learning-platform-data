# OpenTelemetry Collector Foundation Inside Jaeger v2

## Goals and Context

Jaeger v2 is built on the OpenTelemetry Collector framework. Consequently, Jaeger v2 configuration uses the Collector's familiar component and pipeline model: receivers ingest telemetry, processors process data, exporters forward data to destinations, and extensions provide supporting services for the process. Jaeger adds dedicated components to store traces, serve query APIs, and render the Jaeger UI.

Understanding this foundation helps operators read Jaeger v2 configurations according to actual processing flow, identify which component is responsible when ingest or query fails, and know when a standalone OpenTelemetry Collector is needed in front of Jaeger. This is foundational architecture knowledge for module `OBSERVABILITY_TRACING_TOOLING_JAEGER`: Jaeger v2 receives traces over OpenTelemetry/OTLP and manages processing pipelines, storage, and querying to support span analysis, sampling, service dependencies, Kubernetes deployment, and missing-data diagnostics.

## What does Jaeger v2 inherit from OpenTelemetry Collector?

OpenTelemetry Collector is a process that collects, processes, and forwards telemetry. The Collector is organized around components with well-defined lifecycles and per-signal pipelines. Jaeger v2 uses that framework as its runtime foundation while bundling the components needed for Jaeger's tracing backend functions.

The Collector framework handles foundational responsibilities such as:

- Reading configuration and instantiating declared components.
- Managing startup, execution, and shutdown lifecycles of components.
- Wiring receivers, processors, exporters, and connectors into pipelines.
- Passing telemetry data through components in configured order.
- Providing operational mechanisms and internal telemetry for the Collector process.

Jaeger handles tracing-specific responsibilities such as trace ingestion, persisting traces to storage, querying traces, and serving the Jaeger UI. In Jaeger v2, these capabilities are integrated into the Collector component model. As a result, a single Jaeger process can run an OTLP ingestion pipeline while also using an exporter to persist traces and an extension to serve query APIs.

An important distinction is that **Jaeger v2 is a Collector distribution customized as a tracing backend**. It does not mean every OpenTelemetry Collector distribution includes all Jaeger components, nor does it mean Jaeger v2 automatically contains every component in the Collector Contrib ecosystem. A component can only be used if the running binary includes that component packaged in it.

## The Collector component model

Collector divides pipelines into component types with distinct responsibilities. Each type occupies a specific place in the data flow or process lifecycle.

| Component | Role | Example in Jaeger v2 Architecture |
|---|---|---|
| Receiver | Receives telemetry from applications or other systems and feeds it into a pipeline | `otlp` receives traces over OTLP/gRPC or OTLP/HTTP |
| Processor | Transforms, filters, limits, or samples data inside a pipeline | `memory_limiter`, `attributes`, `filter`, `tail_sampling`, `batch` if packaged |
| Exporter | Sends telemetry out of a pipeline to a backend or another system | `jaeger_storage_exporter` writes spans into Jaeger-managed storage |
| Connector | Links two pipelines; acts as an exporter on the source pipeline and a receiver on the destination pipeline | Used when transferring data between pipelines or producing derived signals |
| Extension | Adds services or capabilities to the process outside individual span batches | `jaeger_storage`, `jaeger_query`, and appropriate operational extensions |

### Receiver: the data entry point

A receiver is where a pipeline ingests telemetry. A receiver can listen on a network endpoint such as OTLP/gRPC or OTLP/HTTP, read data from another source, or accept data pushed from an internal component. A receiver only takes effect when declared and referenced in the corresponding pipeline.

For applications instrumented with OpenTelemetry SDKs, the common flow is for the SDK to export spans via OTLP to Jaeger v2's `otlp` receiver. The receiver can enable both protocols or only the protocol the application uses. Common default ports are `4317` for gRPC and `4318` for HTTP; actual endpoints can be customized in configuration.

The receiver does not decide which backend a trace is stored in. It simply injects data into the pipeline; subsequent processors and exporters determine how data is processed and where it is sent.

### Processor: handling spans before storage

A processor receives data from a receiver or preceding component, applies policies, and forwards the result to the next component. The order of processors in the configuration list matters because each processor sees data already modified by preceding components.

Common purposes include:

- Bounding memory usage and protecting the process against traffic spikes.
- Normalizing or enriching resource/span attributes, such as Kubernetes metadata.
- Deleting or transforming sensitive attributes before data leaves a trust boundary.
- Filtering unnecessary spans based on defined criteria.
- Performing tail sampling to retain traces based on information observed after spans reach the Collector.
- Batching spans to reduce export overhead.

For example, a pipeline may limit memory first, apply sampling or filtering rules, and then batch before writing data. When using tail sampling, spans sharing the same `trace_id` must be routed to the same sampler instance or shard; if spans of a single trace reach different instances, sampling decisions may be based on an incomplete trace. When reordering processors, re-evaluate both correctness and overload behavior.

### Exporter: the data exit point

An exporter forwards processed data to a backend or next system. In Jaeger v2, `jaeger_storage_exporter` is the component that writes spans to the backend declared in Jaeger's storage extension.

An exporter can also send telemetry to another system if the binary includes the corresponding component. However, an exporter only exists in a distribution when packaged into it; adding a component name to YAML does not install a new component into the binary.

The storage write path must be designed around durability requirements. A batch can be enqueued before the backend write completes. If ingestion acknowledgments must reflect storage write results, understand the exact queue, retry, and result-waiting behavior of the exporter in use. Do not assume a successful response from the receiver automatically means the trace is durably written to storage.

### Connector: linking pipelines

A connector joins two Collector pipelines. On the source pipeline, it receives data like an exporter; on the destination pipeline, it emits data like a receiver. Connectors are useful for separating processing by purpose or converting data between pipelines without introducing an intermediate network service.

A connector does not replace the OTLP receiver or Jaeger storage exporter in a basic trace-write flow. If you only need to ingest OTLP and store traces, a single traces pipeline is usually sufficient. Add a connector only when there is a clear requirement to chain pipelines or generate derived signals.

### Extension: capabilities bound to process lifecycle

Extensions provide services to the Collector, such as health checks, profiling, authentication, or distribution-specific features. Extensions do not sit inside the per-span processing chain like processors. An extension must be declared in the `extensions` section and typically enabled in `service.extensions` for the framework to start it.

In Jaeger v2, Jaeger-specific extensions play key roles:

- **`jaeger_storage`:** declares trace storage backends and backend access settings. Other Jaeger components reference the backend using the name defined here.
- **`jaeger_query`:** provides the Query API and Jaeger UI using the trace backend configured in the storage extension.
- **Remote sampling extension:** when supported by the binary and enabled in configuration, provides the API for SDKs to fetch centralized sampling policies.

Backend names act as configuration aliases. Exporter and query must reference the exact declared backend; if names do not match, the write or read path may fail to start or fail to access the intended data.

## Pipelines in the Collector framework

A pipeline is a processing path for telemetry of one signal type. The Collector can organize pipelines for traces, metrics, or logs depending on components and distribution. Jaeger focuses on tracing; the fact that a process runs the Collector framework does not automatically make Jaeger a full metrics backend or log backend.

A traces pipeline typically consists of three lists:

1. `receivers`: sources feeding spans into the pipeline.
2. `processors`: span processing steps in declared order.
3. `exporters`: destinations receiving processed data.

Basic flow diagram:

```mermaid
flowchart LR
    SDK[OpenTelemetry SDK] -->|OTLP| R[Receiver]
    R --> P1[Processor 1]
    P1 --> P2[Processor 2]
    P2 --> P3[Processor 3]
    P3 --> E[Jaeger storage exporter]
    E --> DB[(Trace storage)]
    DB --> Q[Jaeger query extension]
    Q --> UI[Jaeger UI / Query API]
```

Configuring a component does not automatically mean it is running. The framework must know which components belong to which pipelines, which extensions to start, and whether the component exists in the binary. The `service` section links isolated declarations into an execution graph.

### How to read component types and instance names

In Collector configuration, component identifiers typically take the form `type` or `type/name`. The part before `/` is the component type; the part after is an optional instance name. For example, `otlp` and `otlp/edge` refer to the same OTLP receiver type as two distinct configured instances.

Pipelines reference the exact declared instance identifier. If `otlp/edge` is declared while a pipeline references `otlp`, the framework will not automatically treat the two names as identical. Keep keys under receivers/processors/exporters consistent with references in `service.pipelines`.

## Configuring Jaeger v2 under the Collector model

The following example receives traces over OTLP, processes them with a batch processor, and writes them to in-memory storage. This is an illustrative learning configuration; data in memory is not durable across restarts.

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
  jaeger_storage_exporter:
    trace_storage: demo_store

extensions:
  jaeger_storage:
    backends:
      demo_store:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: demo_store

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Reading the configuration layer by layer:

- `receivers.otlp` declares the trace receiver. Both protocols are enabled on separate endpoints.
- `processors.batch` declares the batching step before export.
- `exporters.jaeger_storage_exporter` writes spans to the backend aliased as `demo_store`.
- `extensions.jaeger_storage` declares the `demo_store` backend with type memory.
- `extensions.jaeger_query` configures query to read traces from that same `demo_store` backend.
- `service.extensions` instructs the framework to start both extensions.
- `service.pipelines.traces` wires receiver, processor, and exporter into the traces processing path.

The name `demo_store` in exporter and query must match the backend name in `jaeger_storage`. If exporter writes to backend A while query reads backend B, data may be ingested yet remain unfindable in the UI.

The example above includes the `batch` processor to illustrate pipeline structure. When designing for strict durability requirements, evaluate the exporter's acknowledgment and queue behavior; the standard batch processor may acknowledge after handing data off for background processing before storage completes writing. Apply the durability guidelines of the running Jaeger version rather than copying learning configs into production.

## Execution lifecycle of a configuration

When Jaeger v2 starts with a configuration file, the Collector framework reads the configuration, resolves components and instances, instantiates components from factories compiled into the binary, and connects them into pipelines and extensions. Once configuration is validated, the process starts required services and receivers. On shutdown, the framework coordinates closing components so they can flush or release resources according to supported behavior.

The lifecycle can be visualized at a high level as follows:

```mermaid
flowchart TD
    A[Read configuration file] --> B[Parse components and instances]
    B --> C{Component in binary?}
    C -->|No| X[Startup failed: unknown component]
    C -->|Yes| D[Validate references and pipelines]
    D --> E{Configuration valid?}
    E -->|No| Y[Startup failed: configuration error]
    E -->|Yes| F[Instantiate components and wire pipelines]
    F --> G[Start extensions and receivers]
    G --> H[Receive and process telemetry]
    H --> I[Coordinated shutdown / flush]
```

This is a high-level mental model for reading errors, not an exact specification of every internal detail across framework versions. Exact ordering and graceful shutdown capabilities depend on the packaged components and framework version.

## Jaeger-specific components in the architecture

Collector provides a general-purpose telemetry processing framework. Jaeger adds components that turn the pipeline into a tracing backend.

| Jaeger Component | Where It Participates | Responsibility |
|---|---|---|
| `jaeger_storage` | Extension | Defines trace backends and connection/storage settings. |
| `jaeger_storage_exporter` | Exporter in traces pipeline | Writes processed spans to the selected backend. |
| `jaeger_query` | Extension | Serves Query API and Jaeger UI from the trace backend. |
| Corresponding remote sampling extension | Extension, if supported by distribution and enabled in config | Serves centralized sampling configurations to SDKs. |

By decoupling storage from query and ingestion, Jaeger can use the same backend for write and read paths. In scaled deployments, collector and query roles can run as separate workloads, yet they must still use compatible storage configurations and access the required shared data.

## Jaeger v2 and standalone OpenTelemetry Collector

A frequent question is whether a separate OpenTelemetry Collector is still needed alongside Jaeger v2. The answer depends on what intermediate processing the system requires.

| Criterion | Jaeger v2 Receives OTLP Directly | Standalone Collector in Front of Jaeger |
|---|---|---|
| Deployment topology | Applications → Jaeger v2 | Applications → Collector → Jaeger v2 |
| Processing tier | Built-in pipeline inside Jaeger | Independent intermediate pipeline, then Jaeger ingests |
| Suitable when | Trace ingestion and storage flow is relatively simple | Normalization, enrichment, filtering, tail sampling, routing, or multi-backend fan-out is needed |
| Operations | Fewer layers and fewer network hops | Additional workload, configuration, queues, and monitoring surface |
| Scaling | Scale Jaeger with ingest/query/storage capacity | Telemetry processing tier can scale independently of the Jaeger backend |

A standalone Collector can run as an agent/DaemonSet near applications or as a centralized gateway Deployment. Agents fit workload-adjacent collection and node/pod metadata enrichment; gateways fit centralized processing, routing, or tail sampling. When tail sampling is enabled, spans must be distributed by `trace_id` so all spans of a trace are processed together.

Do not add a Collector merely because Jaeger v2 uses the Collector framework. Jaeger v2 already includes internal ingestion and processing pipelines. Add a separate tier only when it solves a concrete operational need such as redaction, enrichment, buffering, fan-out, or unified telemetry policy across multiple backends.

## Extending components and distribution limits

The Collector framework follows a component factory design. Each binary is compiled from a chosen list of components. Therefore, Collector documentation may describe a receiver or exporter that a particular Jaeger v2 binary does not contain.

When a new component is needed:

1. Identify the component type, signal type, and version compatible with the framework Jaeger v2 uses.
2. Check whether the component is included in the current Jaeger distribution.
3. If absent, evaluate placing another OpenTelemetry Collector distribution in front or building a custom distribution using supported builder tooling.
4. Verify compatibility across components, configurations, storage, and Collector framework version.
5. Trial in a test environment, verifying pipeline startup, ingestion, error handling, and controlled shutdown.

A component cannot be installed simply by adding a YAML block. If the framework cannot find the matching factory, configuration will fail during component instantiation. In production, manage image and binary versions as part of architectural change control.

## Diagnosing configuration and pipeline errors

When Jaeger v2 fails to start or traces do not appear, inspect layer by layer instead of changing multiple parts at once.

| Symptom | Layer to Inspect | Common Cause |
|---|---|---|
| `unknown component` or factory not found | Component registry/binary | Component not compiled into the image or wrong type name. |
| Receiver not listening on endpoint | Receiver and service pipeline | Receiver not referenced in pipeline, protocol disabled, or wrong bind endpoint. |
| Pipeline reports missing component | References in `service.pipelines` | Instance name does not match the declared component key. |
| Spans reach receiver but not exporter | Processor chain | Filter drops spans, sampler decides to drop, or processor errors out. |
| Exporter fails to initialize | Exporter and storage extension | Wrong backend alias, undeclared backend, or component missing from binary. |
| Ingest appears successful but UI finds no traces | Storage and query extension | Query points to another backend, wrong time range, or data expired past retention. |
| Query API/UI unavailable | Query extension and endpoint | `jaeger_query` not enabled, wrong storage config, or port/service not exposed. |
| Data lost on restart | Storage backend | Using in-memory storage or non-persistent volume/backend. |
| Data drops under high load | Receiver, processor, exporter, and backend | Full queues, memory limits, backpressure, retries, or overloaded storage. |

### Data-path investigation workflow

1. **Verify configuration and binary:** confirm component types exist in the image, instance names match, and YAML structure is valid.
2. **Verify receiver:** check ports, protocols, TLS, DNS/Service, and OTLP ingestion logs.
3. **Verify pipeline:** confirm the `traces` pipeline references the right receiver, processors, and exporter; review every filter/sampling policy.
4. **Verify storage exporter:** check write errors, retries, queues, backpressure, and backend alias.
5. **Verify storage:** confirm the backend is healthy, has sufficient capacity, and data has not expired past retention.
6. **Verify query:** confirm `jaeger_query` reads the intended backend, UI/API reaches the right endpoint, and time range is appropriate.
7. **Send a controlled trace:** generate an identifiable request, follow it through logs/metrics across each tier, and look up the trace in Jaeger.

To pinpoint which tier is dropping data, compare spans accepted by the receiver, spans exiting processors, and spans successfully written by the exporter. Collector/Jaeger internal metrics, component logs, and health checks help locate bottlenecks. Specific metric names may vary by version, so inspect telemetry emitted by the running image.

## Deploying on Kubernetes

In Kubernetes, Jaeger v2's component model remains unchanged: receivers, processors, exporters, and extensions are still configured inside the process. Kubernetes provides packaging, networking, configuration, and storage for that process.

A simple deployment can run Jaeger v2 as a workload receiving OTLP directly from applications. For larger systems, collector and query can be split into separate workloads for independent scaling. If a standalone OpenTelemetry Collector is used, it can run as a DaemonSet or gateway Deployment depending on processing requirements.

Key areas to define:

- **Config:** mount configuration files into Pods or manage via Operator/Helm mechanisms supported by the version in use. ConfigMap updates require a rollout strategy so processes load the new config.
- **Service:** expose only OTLP ports needed by applications; restrict Query API/UI access per internal network policy.
- **Storage:** use durable storage outside Pod lifecycles or volumes with appropriate characteristics. In-memory storage is for testing only.
- **Secrets:** store credentials and TLS material in Kubernetes Secrets or an equivalent secret manager; never embed sensitive data in public YAML.
- **Resources:** set CPU/memory requests and limits based on traffic, span size, queues, and enabled processors.
- **Health:** configure readiness/liveness/startup probes using endpoints supported by the image; monitor logs and Collector/Jaeger internal telemetry.
- **Scaling:** scale collector by ingest and query by read load; with tail sampling, ensure trace ID-based distribution and enough memory for the wait window.

Reference diagram:

```mermaid
flowchart TB
    subgraph APPS[Application workloads]
        A1[checkout Pod / OTel SDK]
        A2[payment Pod / OTel SDK]
    end
    subgraph OBS[Observability namespace]
        OTEL[Optional OTel Collector agent/gateway]
        J[Jaeger v2 Collector pipeline]
        Q[Jaeger query extension / UI]
    end
    DB[(Persistent trace storage)]
    A1 -->|OTLP| OTEL
    A2 -->|OTLP| OTEL
    OTEL -->|OTLP| J
    A1 -. direct OTLP when no separate Collector .-> J
    A2 -. direct OTLP when no separate Collector .-> J
    J -->|jaeger_storage_exporter| DB
    Q --> DB
```

This diagram shows architectural options. When applications send directly to Jaeger, omit the standalone Collector tier; do not configure both paths simultaneously for the same spans unintentionally, as that can duplicate data.

## Principles to maintain in operations

- Read Jaeger v2 as a distribution built on the Collector framework: component and pipeline configs dictate the processing flow.
- Receivers ingest data; processors transform or keep/drop it; exporters forward data; connectors link pipelines; extensions provide process-bound services.
- `jaeger_storage`, `jaeger_storage_exporter`, and `jaeger_query` are the components connecting Collector pipelines to Jaeger's tracing backend.
- A component works only if the running binary includes that component's factory.
- `service.pipelines` and `service.extensions` activate declared components; a component configuration block alone does not enroll it in the process.
- Successful ingestion does not automatically equate to durable storage writes; understand queues, retries, and storage write acknowledgments.
- Jaeger v2 can ingest OTLP directly; add a standalone Collector when explicit intermediate policies or processing are required.
- On Kubernetes, verify config, endpoints, storage, resources, health, and trace-ID routing for tail sampling together.

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): Jaeger v2 architecture and process roles.
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): component, storage, query, and pipeline configuration.
- [Jaeger v2 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/): queues, write acknowledgments, and durability limits.
- [OpenTelemetry Collector – Architecture](https://opentelemetry.io/docs/collector/architecture/): receiver, processor, exporter, connector, and extension model.
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/): pipeline and service configuration structure.
- [OpenTelemetry Collector – Components](https://opentelemetry.io/docs/collector/components/): component categories and usage.
