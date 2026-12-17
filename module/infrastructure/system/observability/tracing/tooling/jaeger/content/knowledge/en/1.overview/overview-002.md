# Jaeger's Role in the Trace Collection, Processing, Storage, and Analysis Flow

Jaeger is an open-source platform for collecting, storing, querying, and visualizing distributed traces. In a microservices system, a single request may traverse an API Gateway, order service, payment service, inventory service, and multiple infrastructure components. Each service's logs show what happened at one point; traces link the spans of the same request together to reveal the entire path, wait times, and call relationships between services.

Jaeger v2 handles the backend portion of the tracing flow. Applications are instrumented with the OpenTelemetry SDK to create spans and propagate context; the SDK sends data over OTLP to Jaeger or an OpenTelemetry Collector sitting in front of it. Jaeger ingests data, processes it through a pipeline, writes spans to storage, and provides an API and UI to search and analyze traces. Jaeger v2 is built on the OpenTelemetry Collector framework, so its configuration and pipeline use the familiar Collector model of receivers, processors, exporters, connectors, and extensions.

This lesson explains Jaeger's position in the overall data flow, the role of each component, how data travels from applications to the query interface, and what to check when traces are missing or incomplete.

## Learning Objectives

After this lesson, you will be able to:

- Describe the flow from the OpenTelemetry SDK to Jaeger's OTLP receiver, pipeline, storage, and Query/UI.
- Distinguish the collector, query, ingester, and all-in-one roles in Jaeger v2.
- Explain receivers, processors, exporters, and extensions in a Jaeger configuration.
- Choose a storage backend and recognize the limitations of in-memory storage.
- Understand head-based sampling, remote sampling, and tail-based sampling.
- Read traces, analyze spans, and inspect relationships between services.
- Identify points where spans can be lost when deploying Jaeger on Kubernetes.

## 1. Where Does Jaeger Sit in an Observability Architecture?

Jaeger is the destination for ingesting and analyzing traces. It does not automatically generate spans on behalf of applications, nor is it a general-purpose store for logs or metrics. Applications must be instrumented using the OpenTelemetry API/SDK or compatible libraries before telemetry data can be sent.

The typical flow can be represented as follows:

```mermaid
flowchart LR
    A["Application A<br/>OpenTelemetry SDK"] -->|OTLP| C["OpenTelemetry Collector<br/>optional"]
    B["Application B<br/>OpenTelemetry SDK"] -->|OTLP| C
    C -->|OTLP| D["Jaeger Collector pipeline"]
    A2["Application bypassing Collector"] -->|OTLP| D
    D --> E["Trace storage"]
    E --> F["Jaeger Query API"]
    F --> G["Jaeger UI"]
    F --> H["Tools / API clients"]
    I["Sampling policy"] -.-> A
    I -.-> B
```

You can deploy a Collector in the middle or send directly to Jaeger:

- **Application → Jaeger:** suitable for small environments, setups with few processing steps, or when Jaeger handles OTLP ingestion directly.
- **Application → OpenTelemetry Collector → Jaeger:** suitable when collecting traces, metrics, and logs simultaneously; enriching Kubernetes attributes; filtering data; applying tail sampling; or routing telemetry to multiple backends.
- **Application → Collector gateway → Kafka → Jaeger ingester → storage:** suitable when a durable queue is needed to absorb traffic spikes and decouple data ingestion rate from storage write speed.

An OpenTelemetry Collector in front of Jaeger is optional. Jaeger v2 already bundles many OpenTelemetry Collector components and can receive, process, and export traces itself. If an organization already operates a Collector to handle multiple telemetry types or normalize data, that Collector can sit in front of Jaeger.

### How Does Jaeger v2 Differ Architecturally?

Jaeger v2 uses a single binary that can be configured to take on different roles:

| Role | Responsibility |
|---|---|
| Collector | Receives spans from applications and writes them to storage |
| Query | Provides the API and Jaeger UI to search, read, and visualize traces |
| Ingester | Reads spans from Kafka and writes them to storage |
| All-in-one | Runs collector and query functions in the same process |
| Agent | Runs close to applications to forward data; for new deployments, Jaeger recommends considering the standard OpenTelemetry Collector for this role |

A single Jaeger process can run as all-in-one for testing. When using external storage, collector and query can be separated into distinct workloads and scaled independently: collector handles write load, and query handles read load. Collector and query are stateless components; trace state resides in storage.

All-in-one with in-memory storage is suitable for development and testing. In-memory data is lost when the process restarts and is bounded by configured capacity limits. This configuration should not be used to store production traces that need long-term retention.

## 2. From Application to the OTLP Receiver

### 2.1 Applications Create Traces and Spans

A trace represents a logical execution journey, typically corresponding to a request or a workflow. A trace contains multiple spans. Each span describes an operation with its own start time, duration, status, and context.

A span typically includes:

- **Trace ID:** identifies the trace, linking spans belonging to the same journey.
- **Span ID:** unique identifier of the span.
- **Parent Span ID:** links the current span to its parent span when a parent-child relationship exists.
- **Span name and kind:** for example, `HTTP GET /orders` or a database query operation.
- **Start time and duration:** helps pinpoint which part consumes time.
- **Resource attributes:** describe the entity emitting telemetry, such as `service.name`, `service.version`, `deployment.environment.name`, `k8s.namespace.name`, and `k8s.pod.name`.
- **Span attributes:** describe the request or operation, such as HTTP method, route, status code, or query type.
- **Events and status:** record point-in-time events within a span, errors, or processing outcomes.
- **Links:** link to other spans when the relationship does not fit a parent-child model, such as asynchronous tasks or fan-in/fan-out.

The OpenTelemetry SDK creates spans and propagates trace context across service boundaries. Over HTTP, W3C Trace Context is commonly represented via the `traceparent` header and optionally `tracestate`. If a service fails to extract or forward context, a trace can split into separate traces even though the requests are logically related.

Service names should be stable and meaningful. Setting `service.name=checkout` groups spans by service; using a pod or container name as `service.name` creates unnecessary service identities. Pod, namespace, version, and environment should be separate attributes.

### 2.2 Sending Traces with OTLP

Jaeger v2 receives traces via the OpenTelemetry Protocol (OTLP). Two common default ports are:

| Protocol | Default Port | Transport |
|---|---:|---|
| OTLP/gRPC | 4317 | Calls OTLP TraceService over gRPC |
| OTLP/HTTP | 4318 | Sends Protobuf or JSON to the `/v1/traces` endpoint |

Example application-side OTLP/HTTP exporter configuration:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://jaeger-collector:4318/v1/traces
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
OTEL_SERVICE_NAME=checkout
```

The hostname in the example is a Kubernetes Service DNS name or an address reachable from the application. When using OTLP/gRPC, the endpoint is typically `jaeger-collector:4317`. Match the SDK protocol with the receiver enabled on Jaeger.

Jaeger v2 can still enable receivers compatible with legacy Jaeger or Zipkin formats to support migrating systems. For new deployments, prefer OTLP to standardize instrumentation and avoid depending on legacy Jaeger protocols that have been deprecated.

Jaeger only ingests trace data over OTLP. An SDK exporting metrics or logs to the same endpoint does not mean Jaeger will store those telemetry types. Metrics and logs require appropriate backends; an OpenTelemetry Collector can be used to route them to separate backends.

## 3. Jaeger v2 Ingestion and Processing Pipeline

Jaeger v2 uses a YAML configuration in OpenTelemetry Collector format. A trace pipeline typically has the structure:

```text
Receiver → Processor(s) → Exporter
```

- **Receiver** opens an endpoint and decodes incoming data, such as OTLP/gRPC or OTLP/HTTP.
- **Processor** transforms spans before export—for example, batching, limiting memory, adding or removing attributes, filtering spans, or tail-based trace sampling.
- **Exporter** sends spans to a destination, such as Jaeger storage or Kafka.
- **Connector** connects pipelines or transforms telemetry flows between pipelines.
- **Extension** provides shared capabilities such as storage configuration, query API/UI, health checks, or remote sampling.

In Jaeger, project-specific components bridge the OpenTelemetry pipeline with trace querying capabilities:

| Jaeger Component | Function |
|---|---|
| `jaeger_storage` extension | Declares and shares trace storage backend configurations |
| `jaeger_storage_exporter` | Writes spans to a backend declared in the storage extension |
| `jaeger_query` extension | Exposes the Query API and Jaeger UI, reading data from storage |
| `remote_sampling` extension | Serves centralized sampling configuration to SDKs |
| `adaptive_sampling` processor | Computes adaptive sampling probabilities based on service and endpoint traffic |

### Minimal All-in-One Configuration Example

The following configuration illustrates a pipeline receiving OTLP, batching, writing to memory, and serving the UI. It is useful for understanding how components connect or for local testing; the memory backend is not a production storage choice.

```yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_query:
    storage:
      traces: local_memory
    http:
      endpoint: 0.0.0.0:16686

  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory
```

Save the configuration to a file, mount it if running inside a container, and start Jaeger with the `--config` flag:

```bash
jaeger --config /etc/jaeger/config.yaml
```

In the example above, the name `local_memory` must be used consistently in three places: the backend in `jaeger_storage`, the storage read by `jaeger_query`, and the storage written to by the exporter. If the three components reference mismatched names or query reads from a different backend, the collector may accept spans while users find no traces in the UI.

### Choosing Processors by Purpose

- **Batch processor:** groups multiple spans before sending to reduce write operations and improve processing efficiency. Batching adds a small amount of latency while waiting to group data.
- **Memory limiter:** helps the pipeline react when memory approaches its limit, reducing the risk of the process being OOM-killed. Set limits aligned with the container memory limit.
- **Attributes processor:** normalizes, adds, or deletes attributes. Can be used to attach environment metadata or strip sensitive fields before storage.
- **Filter processor:** drops spans or events matching conditions. Misconfiguring a filter can break traces by dropping links and mislead investigations.
- **Tail sampling processor:** keeps or drops a trace after collecting enough spans to make a decision.

Processor order matters. For example, memory limiting should typically be applied early; attribute manipulation, sampling, or batching follow according to pipeline design. Do not add a filter solely to cut costs before confirming the filtered spans are not needed for investigations.

Jaeger v2 configuration is supplied as a YAML file via `--config`; environment variables do not automatically replace Jaeger v1's configuration mechanism. The YAML file can still reference environment variables using OpenTelemetry Collector syntax. The `OTEL_*` variables in the exporter example above configure the application SDK, not the Jaeger backend.

## 4. Trace Storage

After the pipeline exports spans, the Jaeger Storage Exporter writes data to the backend registered in `jaeger_storage`. The query extension uses the same storage configuration to search traces, load spans, and display results.

Common storage options include:

| Backend | When to Consider | Things to Note |
|---|---|---|
| Memory | Local development, demos, and tests | Data is lost when the process stops; limited capacity |
| Badger | Small deployments, single instance, or testing with disk persistence | Tied to local disk and cannot scale horizontally like distributed backends |
| OpenSearch | Production systems needing search and cluster scaling | Requires managing indices, shards, replicas, capacity, security, and retention |
| Elasticsearch | Systems already operating Elasticsearch | Requires controlling mappings, index lifecycle, and read/write capacity |
| Cassandra | Systems already operating Cassandra with distributed storage needs | Requires schema design, capacity planning, and cluster operations |
| ClickHouse | Systems evaluating a columnar analytical backend | Support status may depend on version and feature gates; check docs for the deployed version |
| Remote Storage API | Integrating a custom backend over gRPC | Must implement a service conforming to the corresponding storage API |

The Jaeger 2.23 documentation notes OpenSearch as recommended by the Jaeger team over Cassandra for large-scale production deployments. The final decision still depends on operational capability, search workload, retention, cost, and organizational experience.

### Primary Storage and Archive Storage

Jaeger supports two storage roles:

- **Primary storage:** stores newly ingested traces and serves daily searches. Typically configured with relatively short retention to control costs.
- **Archive storage:** retains manually selected traces, such as incident-related traces or those needed for long-term analysis. Data does not move to archive automatically; operators explicitly archive traces they want to preserve.

The two roles can use different backend types. For example, primary storage can use OpenSearch with short retention, while archive storage uses a backend with a longer retention window.

### Data Durability and Queuing

Two common patterns exist:

1. **Collector writes directly to storage:** simple, fewer components, and easier to operate. Storage must sustain both average and peak traffic. In-memory queues can absorb short fluctuations, but do not protect data if the process crashes or storage is overloaded for an extended period.
2. **Collector writes to Kafka, ingester reads Kafka and writes to storage:** Kafka acts as a durable queue, decoupling span ingestion speed from storage write speed and allowing ingester scaling. Consumer lag, topic capacity and retention, replication, write errors, and retry handling must be monitored.

It is important to understand when a span is considered durably stored. With `jaeger_storage_exporter`, a queue can acknowledge a span as soon as it is enqueued, before storage finishes writing. If the pipeline must wait for the write result, configure `wait_for_result: true` according to Jaeger's Data Durability guidance; this setup also imposes constraints on using the batch processor. Do not assume enabling a queue guarantees zero data loss.

To design for durability, clearly define acceptable data loss targets, how long storage outages can be tolerated, buffer sizing, retry policies, dead-letter handling, and post-incident recovery procedures. No sampling configuration replaces a durable storage mechanism.

## 5. Querying and Analyzing Traces

Jaeger Query reads data from storage and provides both an API and a web UI. Important default ports:

| Port | Function |
|---:|---|
| 16686/HTTP | Jaeger UI and HTTP query API |
| 16685/gRPC | QueryService gRPC |
| 4317/gRPC | OTLP trace ingestion |
| 4318/HTTP | OTLP trace ingestion |
| 13133/HTTP | Health check when the healthcheck extension is enabled |
| 8888/HTTP | Backend metrics for Prometheus-compatible scraping |

The recommended gRPC query API for programmatic integration is QueryService v3 on port 16685. The HTTP API v3 uses the `/api/v3/` path on port 16686. The Jaeger UI also reads traces through this query API.

### Reading a Trace Step by Step

When investigating a slow request, move from the high-level overview down to individual spans:

1. Search traces by service, operation, time, duration, status, or tags.
2. Open a trace and examine the timeline. Each span is plotted by its start time and duration, revealing wait gaps and parallel execution branches.
3. Find spans with long durations, error statuses, or unusual events.
4. Open span details to inspect service, operation, parent, attributes, events, status, and links.
5. Follow parent-child relationships or span links to determine which components the request traversed.
6. Correlate timestamps, logs, and metrics of the same service to verify root-cause hypotheses.

A long child span can be caused by internal processing, calling another service, querying a database, or waiting in a queue. Do not conclude a service is the root cause solely because its span appears near the end of the trace; check causal relationships and actual wait times.

### Service Relationships

Jaeger can display the System Architecture graph representing call relationships between services. These are single-hop relationships observed from traces. If the graph shows A–B and B–C, that only proves calls A→B and B→C were observed; it is not enough to conclude a specific trace followed the chain A→B→C.

With distributed storage in production, building the service dependency graph may require a separate aggregation job—such as the `spark-dependencies` Spark job—to compute and write relationships into storage. Therefore, an empty service graph in the UI does not necessarily mean the receiver is not receiving traces. Check the aggregation job's configuration and schedule.

A trace can be a directed acyclic graph (DAG), not strictly a parent-child tree. Span links represent relationships between asynchronous jobs or logically related traces that do not share a single parent.

### Service Performance Monitoring

Jaeger can aggregate trace data into service performance metrics such as request rate, error rate, and latency. This feature is commonly called Service Performance Monitoring (SPM) and requires a Prometheus-compatible metrics backend configured to store metrics derived from spans. Jaeger remains a trace backend; it should not be treated as a replacement for Prometheus or log management systems.

## 6. Sampling: Controlling Which Traces Are Kept

Sampling decides which traces are recorded and forwarded. The goal is to reduce instrumentation, network, processing, and storage costs while retaining enough data for investigation.

### Head-Based Sampling

Head-based sampling decides as soon as a trace starts, usually inside the OpenTelemetry SDK. For example, a probability of 0.1 means roughly one in ten traces is selected on average. Deciding early reduces load from the application onward, but the SDK does not yet know whether the request will succeed or fail when making the decision.

Remote sampling is a way to manage head sampling centrally. SDKs fetch policies from Jaeger via the `remote_sampling` extension. Policies can be read from a file or computed adaptively based on traffic, and can be set per service or operation. Common types include probabilistic samplers and rate-limiting samplers.

### Tail-Based Sampling

Tail-based sampling waits until spans of a trace have been collected before deciding whether to keep or drop it. Because the final outcome is known, policies can prioritize:

- Traces with error spans or unsuccessful status.
- Traces exceeding a latency threshold.
- Traces belonging to critical services or operations.
- A small percentage of normal traces as a baseline sample.

Tail sampling requires applications to record and export more data before deciding. The Collector must buffer trace state in memory until decision criteria are met, consuming higher CPU and RAM. Decision wait times, memory limits, concurrent trace counts, and processing capacity must be tuned carefully.

When running multiple tail-sampling collector replicas, spans of the same trace must be routed to the same replica so a single processor has complete data to decide. Load balancing that routes by Trace ID can be used. If spans of the same trace are split across replicas, each replica may see only a partial trace and make an inaccurate sampling decision.

### Choosing the Right Strategy

| Need | Suggested Strategy |
|---|---|
| Reduce load early for applications and storage | Head-based sampling |
| Apply consistent rates per service/operation | Remote sampling |
| Prioritize error or slow traces after outcome is known | Tail-based sampling |
| Keep a target trace volume based on per-endpoint traffic | Adaptive sampling |

Sampling is intentional data dropping. When investigating missing traces, check the sampling policy before concluding the pipeline or storage lost data. If rare incidents must be investigated, ensure the policy retains error traces or follow an operational procedure to temporarily raise sampling.

## 7. Running Jaeger v2 on Kubernetes

Jaeger v2 can run in containers and be configured via YAML. Project documentation supports managing Jaeger v2 on Kubernetes with the OpenTelemetry Operator or Helm chart.

A typical production architecture may include:

```mermaid
flowchart TB
    subgraph Workloads["Application namespace"]
      A["Service Pods<br/>OpenTelemetry SDK"]
      B["OpenTelemetry Collector<br/>DaemonSet or sidecar"]
      A --> B
    end
    B -->|OTLP| C["Jaeger Collector<br/>Deployment + Service"]
    C -->|direct write| D["OpenSearch / Cassandra<br/>Storage cluster"]
    D --> E["Jaeger Query<br/>Deployment + Service"]
    E --> F["Ingress / Internal UI"]
    C -.-> G["Prometheus"]
    E -.-> G
    C -->|Kafka exporter, optional| H["Kafka"]
    H -->|Kafka receiver| I["Jaeger Ingester<br/>Deployment"]
    I -->|write traces| D
```

Components are typically arranged as follows:

- **OpenTelemetry Collector as a DaemonSet or sidecar:** collects telemetry near workloads, enriches Kubernetes metadata such as namespace, pod, and node, and forwards to a gateway or Jaeger.
- **OpenTelemetry Collector as a gateway (optional):** centralizes processing, routing, and tail sampling before sending to Jaeger.
- **Jaeger Collector Deployment:** receives OTLP and writes traces. Replicas can be scaled up as ingest load increases.
- **Jaeger Query Deployment:** serves the UI and API. Can scale independently from the collector when many users run queries.
- **Storage:** OpenSearch, Elasticsearch, or Cassandra operated as a separate service or stateful cluster. Monitor disk capacity, shards, replicas, I/O, and retention.
- **Kafka (optional):** sits between collector and ingester to buffer data when ingestion needs to be decoupled from storage.
- **Ingress or internal gateway:** controls UI/API access, TLS, and authentication.

### Key Configuration Points

1. **ConfigMap:** stores the Jaeger v2 YAML file and mounts it into the container. Start the binary pointing to the mounted config path with `--config`.
2. **Secret:** stores storage passwords, TLS certificates, and credentials. Never embed credentials directly in ConfigMaps or images.
3. **Service and DNS:** applications must target the correct Jaeger Collector Service and OTLP port. Check NetworkPolicies, DNS, Ingress, and firewalls if connections fail.
4. **Resource requests/limits:** allocate sufficient CPU and RAM for collectors, especially when using tail sampling or large queues. Watch for OOMKilled and CPU throttling.
5. **Autoscaling:** scale collectors by ingest traffic and query by read load. Scaling tail-sampling collectors requires preserving Trace-ID-based routing.
6. **Probes:** enable the healthcheck extension and configure appropriate readiness/liveness probes. Default v2 health checks are typically served on port 13133 at path `/status`.
7. **Metrics and logs:** scrape backend metrics on port 8888; collect container stdout/stderr to observe receiver, processor, exporter, and query errors.
8. **Security:** use TLS or mTLS for connections requiring protection; restrict network access to UI and OTLP; enable authentication on the query endpoint or place it behind an authenticating proxy.
9. **Retention and backup:** set retention periods suited to investigation needs, privacy requirements, and cost. Maintain a storage recovery plan and verify data readability after upgrades.

When deploying all-in-one on Kubernetes for demos, remember that pod replacement wipes in-memory data. For production, separate workloads and use a persistent backend with clear backup/retention policies.

## 8. Diagnosing Missing or Incomplete Traces

When traces do not appear in the UI, isolate which stage dropped the data: application, OTLP transport, receiver, processor, exporter, storage, or query. Checking boundary by boundary narrows down the root cause faster.

| Symptom | Area to Check | How to Verify |
|---|---|---|
| No new traces | SDK and OTLP connectivity | Check instrumentation, exporter endpoint, protocol, DNS, ports 4317/4318, TLS, and application export errors |
| Only partial services appear | Context propagation | Check the `traceparent` header, middleware instrumentation, and span creation in each service |
| Trace has spans but misses some operations | Sampling or processors | Check head/tail sampling, filter processor, attribute filtering conditions, and tail sampling wait time |
| Collector receives data but UI finds nothing | Exporter, storage, and query | Check write error logs, retries, queues, storage access permissions, indices, aliases, and storage config used by query |
| Traces disappear under higher load | Pipeline/storage capacity | Check CPU, RAM, OOMs, full queues, exporter retries, storage latency, Kafka consumer lag, and dropped-span metrics |
| Traces appear only after a delay | Batch, queue, or backend | Check batch timeout, queue depth, retry/backoff, Kafka lag, and storage refresh/indexing time |
| Service graph is empty | Dependency aggregation | Check trace data between services, service names, and dependency aggregation jobs |
| Timeline has unusual chronological order | Clocks and span relationships | Check NTP/clock drift, parent context, and Jaeger clock skew adjustment warnings |

### Recommended Investigation Workflow

**Step 1 — Generate a reproducible request.** Record the timestamp, service, operation, and Trace ID if the application logs trace context. Use a test request to compare before and after each change.

**Step 2 — Confirm the application created spans.** Temporarily enable a logging or debug exporter in the SDK/Collector as appropriate. Verify `service.name`, Trace ID, span count, and sampling decision. If the SDK did not create spans or dropped the trace during head sampling, Jaeger cannot display that data.

**Step 3 — Check the path to the receiver.** Verify Service DNS, port, protocol, HTTP `/v1/traces` endpoint, TLS, and NetworkPolicy. Verify the receiver is enabled under `service.pipelines.traces`.

**Step 4 — Check the pipeline.** Read receiver, processor, and exporter logs; inspect accepted spans, exported spans, processing errors, queue capacity, and retries. Review filter/attributes processors for conditions that might drop spans.

**Step 5 — Check storage.** Verify Jaeger can connect and write to the backend, indices are created, disk space is sufficient, credentials are valid, and retention policies have not deleted the data. If using Kafka, inspect topics, replication, retention, and ingester consumer lag.

**Step 6 — Check Query/UI.** Ensure `jaeger_query.storage.traces` points to the exact backend the exporter writes to. Widen the search time range, verify the exact service name, and use the Query API if needed to distinguish UI issues from query issues.

**Step 7 — Cross-check sampling and context.** If a trace has a root span but misses downstream services, confirm trace context is propagated across HTTP, gRPC, message queues, or async tasks. If only some traces are missing, check the sampling policy before investigating write failures.

An important note: the filter processor can intentionally drop spans and break a trace; tail sampling may not yet have decided if spans are incomplete or the wait timeout expired; storage may receive data while query reads from the wrong backend. These three scenarios produce nearly identical symptoms in the UI but require different fixes.

## 9. Example Analysis of a Slow Checkout Request

Suppose a user submits a checkout request and the trace shows the following spans:

| Service | Operation | Duration | Observation |
|---|---|---:|---|
| api-gateway | `POST /checkout` | 1.8 s | Root span |
| order-service | `CreateOrder` | 1.6 s | Calls payment and inventory |
| payment-service | `AuthorizePayment` | 1.2 s | Has a child span calling the payment provider |
| inventory-service | `ReserveStock` | 120 ms | Completes quickly |
| database | `SELECT inventory` | 15 ms | Not the major time consumer |

How to analyze:

1. Open the trace and look at the timeline to see which span accounts for most of the 1.8 seconds.
2. Expand `AuthorizePayment` and its child span to determine whether the time is spent in internal processing or an external call.
3. Inspect attributes such as HTTP status, retry count, endpoint, and deployment region; avoid recording tokens or personal data in spans.
4. Compare successful traces with slow traces to spot differences in retries, upstream errors, or wait times.
5. Check logs and metrics of `payment-service` in the same time window to confirm the root cause.

In this example, `payment-service` has the longest duration and the inventory database query takes only 15 ms. That is where further investigation should focus, though child spans and related signals should be checked before concluding. If error traces are missing from Jaeger, verify whether the sampling policy retains error spans.

## 10. Operations Checklist

Before taking Jaeger v2 into production, verify:

- [ ] Applications use the OpenTelemetry SDK and set a stable `service.name`.
- [ ] Trace context is propagated across HTTP, gRPC, and asynchronous boundaries.
- [ ] OTLP endpoint, port, protocol, and TLS match the receiver.
- [ ] Pipelines declare the correct receivers, processors, and exporters.
- [ ] `jaeger_storage`, the exporter, and `jaeger_query` reference the same trace backend.
- [ ] The storage backend has appropriate retention, capacity, replicas, and backups.
- [ ] The sampling policy is clearly understood and retains critical error traces.
- [ ] Queues, retries, Kafka lag, and dropped spans are monitored.
- [ ] Collector and query can scale independently when needed.
- [ ] Kubernetes probes, resource limits, Secrets, NetworkPolicies, and TLS are configured.
- [ ] The UI/API is exposed only to authorized user groups.
- [ ] Periodic synthetic test requests run to detect ingestion or query failures early.

## Conclusion

Jaeger v2 sits on the backend of distributed tracing: it receives spans created by instrumented applications, processes data through an OpenTelemetry Collector-style pipeline, writes traces to storage, and provides a Query API/UI for investigation. Understanding the boundaries between SDK, receiver, processor, exporter, storage, and query is foundational to designing a scalable system and accurately diagnosing missing traces. When operating on Kubernetes, pay simultaneous attention to OTLP routing, collector capacity, storage durability, sampling, security, and monitoring.

## References

- [Jaeger v2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23 — APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2.23 — Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2.23 — Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2.23 — Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/)
- [Jaeger v2.23 — Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/data-durability/)
