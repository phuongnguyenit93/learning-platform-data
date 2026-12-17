# Direct-Write Architecture to Storage

In a direct-write architecture, Jaeger v2 receives traces over OpenTelemetry Protocol (OTLP), processes data within a Collector pipeline, and sends spans straight to the storage backend. The write flow does not pass through an intermediate message broker such as Kafka. The query component reads data from that storage to serve Jaeger Query and the user interface.

This model fits when minimizing operational components, reducing latency from telemetry receipt to queryability, and keeping the trace path easy to observe are priorities. In exchange, ingestion capacity depends directly on storage write capability and Collector buffering, retries, and memory limits. When storage slows down or stops operating, backpressure pushes back against the ingest pipeline faster than in an architecture with a durable queue in between.

Jaeger v2 is built on the OpenTelemetry Collector. Therefore, the architecture should be understood in terms of receivers, processors, exporters, extensions, and service pipelines. Specific component names, backends, and configuration options depend on the deployed Jaeger v2 distribution. This article focuses on principles for organizing the write path and read path, without assuming every build includes the same set of storage plugins.

## 1. Overall data flow

An application instrumented with an OpenTelemetry SDK generates spans while handling requests. The SDK exports spans over OTLP/gRPC or OTLP/HTTP to a Jaeger v2 receiver. The receiver decodes telemetry and feeds data into the traces pipeline. Processors can limit memory, normalize attributes, filter data, sample, or batch spans. The storage exporter then writes spans directly into the configured storage backend.

```mermaid
flowchart LR
    A[Application and OTel SDK] -->|OTLP gRPC / HTTP| B[Jaeger v2 receiver]
    B --> C[Traces pipeline]
    C --> D[Processors<br/>memory limit, filter, batch]
    D --> E[Storage exporter]
    E -->|Direct write| F[(Trace storage)]
    F --> G[Jaeger Query]
    G --> H[Jaeger UI]
```

The write path and read path share the storage backend yet carry different responsibilities:

- **Write path** ingests, validates, processes, and writes spans. It is affected by application export rate, Collector processing capacity, and storage write latency.
- **Read path** searches traces, fetches span details, and serves data to the UI or Query API. It is affected by indexing, storage queries, retention duration, and user load.
- **Storage** is the shared data persistence boundary. If storage becomes unavailable, both new writes and queries can be impacted, though exact effects depend on the backend.

Direct write does not mean all components must live in a single process. Collector ingest and Jaeger Query can run in one process for small environments, or be split into separate deployments to scale and bound resources independently. The defining point is that the exporter writes straight to storage without an intermediate broker serving as a durable ingestion buffer.

## 2. Components in the write path

### 2.1. Applications and the OTLP receiver

Applications require instrumentation to create spans and populate Resources, especially `service.name`. SDKs send telemetry to the OTLP endpoint opened by the receiver. OTLP/gRPC commonly uses port 4317 and OTLP/HTTP commonly uses port 4318 in standard configs; actual ports must match the receiver, Service, and network policies in the deployment environment.

Example environment variables for an application sending OTLP/HTTP:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

The address above is merely an example for a correspondingly named Kubernetes Service. Replace it with the hostname, namespace, TLS settings, and endpoint path matching your environment. Some SDKs allow configuring a traces-specific endpoint; if using a shared endpoint, understand how the SDK constructs the OTLP/HTTP path.

The receiver is responsible for accepting and decoding OTLP. A functioning receiver does not equate to durably persisted traces. Data must still traverse processors and the exporter before the backend confirms writes. Thus, even when applications see successful OTLP requests, verify Collector metrics, logs, and export status as well as actual data inside Jaeger.

### 2.2. Processors

Processors operate on data after the receiver accepts it and before the exporter writes to storage. A pipeline typically uses several of the following processors:

| Processor or Processing Step | Purpose | Considerations |
|---|---|---|
| `memory_limiter` | Bounds Collector memory and applies backpressure near thresholds | Base limits on container bounds and reserve headroom for the runtime |
| `batch` | Groups multiple spans into batches to reduce storage calls | Larger batches raise write efficiency but increase latency and transient memory |
| Attribute/resource processors | Add, modify, or delete attributes | Avoid overwriting `service.name`, trace context, or troubleshooting metadata |
| Filter processor | Drops unwanted telemetry | Misconfigured rules can silently drop valid spans |
| Tail sampling processor | Decides whether to keep traces based on observed spans | Must retain spans of the same trace long enough and route them consistently |

Not every Jaeger v2 distribution packages every processor. Verify which components exist in the running binary/container image and configuration version. Add processors only after clarifying their purpose, data impact, and how outcomes will be monitored.

Processor ordering matters. For instance, a filter running ahead of sampling may drop spans that a tail sampling policy needs to detect error traces. A processor modifying Resources after derived attributes are created can leave fields inconsistent. Define ordering according to processing goals, then test with representative traces.

### 2.3. Storage exporter and backend

The storage exporter transfers span data from the pipeline to Jaeger's storage interface. The concrete backend can be a database or storage plugin supported by the distribution. The exporter and storage extension must reference the same logical backend configuration so the write path writes where the query path reads.

Check at this layer:

- Target backend, connection address, TLS, authentication, and write permissions.
- Whether schemas or index templates must be pre-created or are managed automatically by the component.
- Concurrent connections, request limits, batch sizes, and timeouts.
- Retry mechanisms when the backend returns transient errors.
- Behavior when storage rejects writes, runs out of space, or hits resource limits.

Do not deduce that because the receiver accepted spans, the exporter wrote them successfully. Export success/failure metrics, backend errors, and querying to confirm traces in storage are needed to verify the full outcome.

## 3. Pipeline configuration in the direct model

Jaeger v2 uses an OpenTelemetry Collector-style configuration structure. The conceptual example below shows how components connect; backend declaration details are omitted because they depend on the storage plugin and Jaeger build in use.

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        # Backend-specific configuration per supported storage plugin
        # e.g., endpoint, authentication, TLS, schema, and connection limits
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
    limit_percentage: 75
  batch:
    timeout: 1s

exporters:
  jaeger_storage:
    trace_storage: primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage]
```

This is a configuration sketch illustrating component relationships, not a ready-to-use production configuration. Component names, configuration fields, backend types, and support levels for `memory_limiter` or exporters must be verified against the exact Jaeger v2 version. Do not leave the backend section empty in real deployments; declare valid storage and verify extensions are enabled.

The two references that must match are the exporter's `trace_storage` and the query extension's `storage.traces`. If the exporter writes to backend `primary` while Query reads a different backend, applications may export successfully while users still find no traces in the UI.

## 4. Write path and read path can be deployed independently

In test environments, one Jaeger v2 process can run receiver, processors, exporter, storage extension, and query extension together. This is simple to start, though components share CPU, memory, and process lifecycle.

In larger environments, roles can be separated:

```mermaid
flowchart TB
    subgraph Ingest[Ingest Group]
      LB[OTLP Service / Load Balancer]
      C1[Jaeger v2 ingest replica 1]
      C2[Jaeger v2 ingest replica 2]
      LB --> C1
      LB --> C2
    end
    C1 -->|Storage exporter| S[(Shared trace storage)]
    C2 -->|Storage exporter| S
    subgraph Query[Query Group]
      Q1[Jaeger Query replica 1]
      Q2[Jaeger Query replica 2]
      UI[Jaeger UI / API clients]
      UI --> Q1
      UI --> Q2
    end
    S --> Q1
    S --> Q2
```

The ingest group can scale with OTLP volume and span processing cost. The query group can scale with user count, query complexity, and dashboard load. Both depend on storage, so adding ingest replicas alone does not make the backend write faster; adding query replicas does not fix overloaded indexes or storage.

When deploying separated roles, ensure each group uses the right storage config and has network policies permitting required communication. The OTLP Service should route only to ingest replicas. The Query Service should expose the query UI/API only to authorized clients. Do not expose ingest ports publicly to the Internet without appropriate authentication, TLS, and access controls.

## 5. What happens during direct writes?

Having no durable broker in between means storage becomes a critical component on the exporter's synchronous write path. Some exporters or SDKs may provide in-memory queues and retries, yet these queues do not automatically become durable logs across restarts. Exact behavior depends on the exporter, queue configuration, and storage plugin.

### 5.1. Storage operating normally

When the backend handles steady load, the exporter writes span batches to storage. The query service can find traces once the backend finishes writing and indexing. Latency from SDK span creation to queryability depends on batch timeout, export schedule, network latency, write latency, and backend indexing time.

### 5.2. Storage slowdowns

If write times increase, the exporter may wait longer, internal queues grow, and Collector memory increases. Once queues fill or memory hits limits, the pipeline may start refusing or dropping data depending on component behavior. `memory_limiter` protects the process, yet adds no write capacity to storage.

Actions to consider:

- Measure p95/p99 write latency and pending request counts at the backend.
- Monitor queue size, enqueue failures, export failures, and retries on the Collector.
- Tune batch size and concurrency within storage tolerance.
- Check CPU, memory, IOPS, network, and connection pool limits.
- Intentionally shed telemetry load if needed, after reviewing sampling/filter policies.

### 5.3. Temporary storage unavailability

The exporter can retry transient errors as configured. If the outage lasts longer than the queue can hold data, the queue may fill and new spans may be refused or lost. When a Collector process restarts, data held only in memory can disappear.

If fault tolerance requires preserving data across restarts or prolonged storage disconnects, evaluate a persistent sending queue mechanism or an architecture with a durable message broker. Persistent queues must be supported by the exporter/Collector component, backed by persistent volumes, and sized adequately. They also require monitoring, backups, and recovery testing; enabling a queue does not guarantee zero data loss.

### 5.4. Storage rejecting data

The backend may reject writes due to invalid credentials, schema incompatibility, request size limits, exhausted disk, or exceeded quotas. Retries cannot fix persistent configuration errors. Distinguish transient errors from non-retryable errors to avoid creating retry loops that worsen load.

## 6. Backpressure, retries, and resource limits

Backpressure is how pressure from downstream propagates upstream when processing speed falls behind ingestion rate. In a direct-write architecture, slow storage slows exporter processing; Collector queues and memory grow; eventually the receiver may stop accepting new data.

Design principles:

1. Set Collector memory limits sufficiently below container limits to leave safety headroom for runtime and OS.
2. Use batching to balance write request count and latency; measure before enlarging batch sizes.
3. Configure timeouts and retries suited to transient errors, with exponential backoff and bounded retry duration.
4. Enable queues only when you know where the queue resides, its capacity, whether it is persistent, and how it recovers when full.
5. Do not scale Collector replicas indefinitely if storage is already the bottleneck.
6. Test slow-downstream behavior via controlled experiments before going to production.

Retries should not run indefinitely without bounds. When the backend cannot recover quickly, continuous retries can amplify load, tie up connections, and slow system recovery. Conversely, overly short retries can give up before transient errors clear. Choose policies based on acceptable data loss, tolerable latency, and storage capabilities.

## 7. Scaling write and query capacity

Overall write capacity is bounded by the slowest link in the chain: receiver, processor, exporter, network, or storage. When adding ingest replicas, evaluate load distribution and the backend's ability to handle more connections. If tail sampling is enabled, distributing spans of the same trace across replicas can leave policies without enough data to decide; use trace ID-based routing or a processor-compatible design.

Factors affecting storage include:

- Spans per second and average span size.
- Number of attributes, events, and stored value lengths.
- Sampling and filtering rates.
- Retention period and indexing overhead.
- Concurrency of queries and reports.

A rough daily raw data estimate can start from:

```text
bytes_per_day ~= spans_per_second
                 * average_span_bytes
                 * 86,400
```

This is only an estimate of incoming span payloads. Actual footprint can be much larger due to indexes, replicas, metadata, WAL, compaction, and backend overhead; it can also shrink via sampling, compression, or retention policies. Measure real span sizes and benchmark the backend rather than treating this formula as final sizing.

Query workloads can compete for resources with ingest when sharing a storage cluster. Searching long traces, filtering on high-cardinality tags, or rapid dashboard refreshes can strain indexes. Enforce default query time limits, retention, search permissions, and dashboard refresh bounds; monitor read and write latencies separately.

## 8. Required monitoring points

Monitoring a direct-write architecture must cover all three tiers: applications, Collector, and storage.

| Tier | Signals to Monitor | Anomaly Signs |
|---|---|---|
| Application/SDK | Spans created, export count, export errors, shutdown/flush time | App creates spans but exporter fails to send |
| Receiver | OTLP requests, decode errors, refused requests | Wrong protocol, wrong endpoint, or incompatible client |
| Processor | Spans in/out, filtered spans, sampling decisions, memory | Unexpected data drops or memory pressure |
| Exporter | Spans sent/failed, retries, queue size, export latency | Slow storage, auth errors, or full queue |
| Storage | Read/write latency, errors, connection pool, disk, CPU, memory, index lag | Bottleneck or backend nearing resource exhaustion |
| Query | Trace search latency, API errors, timeouts, and concurrent load | Slow UI even while ingest remains healthy |

Specific metric names vary by Collector version, exporter, and backend. Inspect the metrics endpoint of your actual deployment, chart key metrics on dashboards, and set baseline alerts. Never label metrics with Trace ID or Span ID because cardinality explodes rapidly.

## 9. Troubleshooting along the data path

When traces do not appear, determine sequentially how far data traveled. Avoid starting by tweaking sampling or adding replicas before locating the failure point.

| Symptom | Check | Initial Remediation |
|---|---|---|
| No requests reaching receiver | OTLP endpoint, DNS, port, TLS, network policy, and receiver protocol | Fix endpoint or network path; confirm receiver is listening |
| Receiver accepts but pipeline has no spans | Traces pipeline config, processor filters, and decode errors | Verify pipeline activation and filter rules |
| Processor receives but exporter does not write | Exporter backend reference, credentials, TLS, and component errors | Fix storage configuration or write permissions |
| Exporter reports success but UI finds no traces | Whether Query points to the right backend; index/visibility delay and time range | Compare exporter/query storage configs and search by Trace ID |
| Trace appears missing spans | Sampling, filters, queue overflow, SDK flush, and export errors | Inspect per-layer in/out span counts and sampling policies |
| Traces appear delayed | Batch timeout, retries, queue backlog, storage index lag | Measure per-layer latency and relieve bottlenecks |
| Collector memory grows or restarts | Queues, batches, memory limiter, container limits | Shed load safely, tune batching, and scale capacity appropriately |
| Storage rejects writes continuously | Quotas, disk space, schema, batch size, and connection limits | Resolve backend root cause; classify errors before retrying |
| Query slows down as ingest rises | Shared read/write load, indexes, broad queries, and retention | Optimize queries/indexes or isolate query and ingest resources |

A useful test is generating a test trace with a known Trace ID containing a root span and several child spans, then tracking it across receiver, processor, exporter, and storage metrics. If the exporter reports errors, focus on the write path. If the exporter writes successfully yet Query sees nothing, verify the logical backend and read path. If spans never reach the exporter, check processors and sampling. This narrows the fault domain without changing multiple components simultaneously.

## 10. Security and durability of the write path

Both the OTLP path and storage connections carry observability data that may be sensitive. Enable TLS over untrusted networks, enforce proper authentication, restrict ingest to write permissions, and restrict query to read permissions. Avoid exposing OTLP endpoints and admin interfaces more broadly than needed.

Principles to follow:

- Use TLS/mTLS or equivalent transport protection between applications, Collectors, and storage per environment requirements.
- Apply least privilege: ingest gets write-only access; query gets read-only access if the backend supports role separation.
- Strip tokens, cookies, passwords, and personal data from span attributes, events, and baggage.
- Set retention and deletion policies matching operational and data-protection requirements.
- Test backup/restore and storage recovery; temporary queues do not replace backups.
- Monitor certificates, credential rotation, authentication failures, and schema changes.

Data durability depends on more than the exporter receiving a success response. Understand when the backend acknowledges writes, how backend replication and durability are configured, and how recovery works after failures. For systems requiring zero data loss during storage outages, define clear RPO/RTO targets and test that the architecture meets them.

## 11. When should you use direct write?

| Criterion | Direct Write to Storage |
|---|---|
| Ingest-to-storage latency | Generally lower due to fewer intermediate layers |
| Operational complexity | Fewer components; no separate broker to operate |
| Storage dependency | High; slow or failing storage directly impacts ingest |
| Buffering during backend outages | Depends on configured queues/retries; in-memory queues do not survive restarts |
| Data replay capability | Limited without persistent queues or durable logs |
| Best suited for | Environments with stable storage, lean operations, and acceptance of corresponding backpressure behavior |

Direct write is a sensible choice when the backend has adequate capacity and availability, networking is reliable, and operations teams prefer architectural simplicity. If absorbing large bursts, isolating ingest from storage, replaying data, or surviving extended backend outages is required, evaluate persistent queues or an intermediate broker architecture. Base the decision on actual data-loss tolerance, latency, throughput, and operational cost.

## 12. Deployment and verification workflow

A deployment workflow can follow this sequence:

1. **Select the storage backend.** Confirm the Jaeger v2 distribution supports it, and evaluate capacity, retention, indexing, authentication, and availability.
2. **Declare storage.** Configure the storage extension and test connectivity from the Jaeger v2 environment.
3. **Wire exporter and query.** Ensure the storage exporter writes to the exact logical backend that the Query extension reads.
4. **Enable the OTLP receiver.** Open only required protocols and ports; configure Service, TLS, and access controls.
5. **Add minimal processors.** Start with memory protection and batching; add filters or sampling only after test traces work.
6. **Send sample traces.** Generate traces with multiple spans, Resource `service.name`, attributes, and statuses to verify both write and read paths.
7. **Test storage failures.** In a lab environment, induce backend slowness or brief disconnects to observe retries, queues, backpressure, memory, and data-loss behavior.
8. **Load test and scale.** Ramp throughput incrementally while watching export latency, storage, and query before scaling replicas.
9. **Configure alerts.** Alert on export errors, rising queues, memory nearing limits, high storage latency, or query timeouts.
10. **Document operational limits.** Record RPO/RTO, retention, recovery procedures, and storage ownership.

Upon completion, operators must be able to prove a span travels from an application through the OTLP receiver, processors, and storage exporter to the right backend, and is subsequently retrieved via Jaeger Query. At the same time, they must know what happens when storage slows down, disconnects, or rejects writes. That provides the basis for deciding whether direct-write architecture satisfies the system's latency, fault-tolerance, and operational cost requirements.
