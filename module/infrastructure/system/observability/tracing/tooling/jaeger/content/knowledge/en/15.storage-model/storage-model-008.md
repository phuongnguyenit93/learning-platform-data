# Extending Backends via the gRPC Remote Storage API

## Objectives

Jaeger v2 includes built-in storage backends, yet an organization may need to store traces in its own data system: an internal database, a standardized storage platform, a shared data service, or a specialized backend not natively supported by Jaeger. The **gRPC Remote Storage API v2** provides a contract to implement a backend as a standalone gRPC service and connect it to Jaeger.

The Remote Storage API establishes a clear boundary between Jaeger and the storage system. Jaeger continues ingesting spans via OpenTelemetry/OTLP, running the traces pipeline, and using the storage exporter to write data. When users search for traces or inspect the dependency graph, Jaeger Query calls the remote backend's read services. The remote backend owns durable storage, indexing, querying, and returning data according to the contract.

After this lesson, you will be able to:

- Explain why to use the Remote Storage API instead of modifying Jaeger directly.
- Distinguish the trace write path from trace read and dependency paths.
- Describe the roles of `TraceService`, `TraceReader`, and `DependencyReader`.
- Configure Jaeger v2 to use the `grpc` backend with read and write endpoints.
- Design a remote storage service with persistence, indexing, retention, and security.
- Deploy gRPC connectivity in Docker/Kubernetes and diagnose errors.
- Verify compatibility using storage integration tests.

## When Do You Need the Remote Storage API?

The Remote Storage API fits when the target backend is absent from the Jaeger distribution, yet the operations team still wants to use Jaeger for ingestion, querying, and UI. Examples include:

- The organization already runs an internal data platform with dedicated governance and authorization rules.
- A specialized storage engine needs an adapter to ingest and query traces.
- Multiple observability applications share a common storage service operated by a platform team.
- Jaeger's deployment lifecycle must be decoupled from the database or storage service lifecycle.

Do not deploy a remote backend just to add an extra network layer when a built-in storage backend already meets requirements. A remote service adds another component to operate, an extra gRPC hop, a compatibility contract, and another failure point. Use it when integration, governance, or scaling benefits outweigh that cost.

Jaeger v2 supports built-in backends such as Cassandra, Elasticsearch, and OpenSearch; other backends may carry different support or maturity levels by version. The Remote Storage API expands the ecosystem to custom backends. It is a storage integration mechanism—not an ingest format replacing OTLP, nor a public Query API for applications.

## Overall Architecture

Remote storage typically separates two independent flows: writing spans and reading data. Jaeger acts as a gRPC client calling the remote service. The backend can run reader and writer in one process or split them across distinct endpoints.

```mermaid
flowchart LR
    A[OpenTelemetry Apps] -->|OTLP gRPC/HTTP| B[Jaeger v2 traces pipeline]
    B --> C[jaeger_storage_exporter]
    C -->|gRPC write| D[TraceService]
    D --> E[(Custom storage)]
    F[Jaeger Query] --> G[jaeger_storage extension]
    G -->|gRPC read| H[TraceReader]
    G -->|gRPC dependencies| I[DependencyReader]
    H --> E
    I --> E
    F --> J[Jaeger UI / Query API]
```

Write path:

1. Applications instrument with OpenTelemetry and export spans via OTLP.
2. The Jaeger OTLP receiver ingests spans and forwards them to the traces pipeline.
3. Processors handle data as configured.
4. `jaeger_storage_exporter` sends data to the remote writer over gRPC.
5. The backend's `TraceService` validates requests, writes data, and returns responses per contract.

Read path:

1. Users search traces or open a Trace ID in the Jaeger UI.
2. Jaeger Query requests data from the storage extension.
3. The storage extension calls `TraceReader` to search and retrieve traces.
4. When a service dependency graph is needed, Jaeger calls `DependencyReader`.
5. The backend queries indexes/storage and returns results to Jaeger Query.

Separating the two paths lets readers and writers scale independently by workload. However, both must see consistent data: newly written traces must appear in queries within the consistency guarantees the system promises.

## Services in the gRPC Remote Storage API v2

Remote Storage API v2 defines the gRPC services Jaeger requires to work with a custom backend.

| Service | Role | Jaeger Component Using It |
|---|---|---|
| `TraceService` | Accepts trace data to write to storage | `jaeger_storage_exporter` via writer endpoint |
| `TraceReader` | Searches and reads stored traces | Jaeger storage extension/Query |
| `DependencyReader` | Reads caller/callee relationships across services | Jaeger Query when building dependency graphs |

`TraceService` can run on its own endpoint/port. Splitting read and write endpoints enables separate network policies, capacity planning, and autoscaling per workload. A simple implementation can serve all three services on one gRPC server; larger deployments can run writers and readers as separate deployments.

### TraceService — Write Path

`TraceService` receives trace data from Jaeger. The backend converts the data into its internal schema and stores fields required for querying back. A solid implementation must handle:

- Trace ID, Span ID, and Parent Span ID.
- Start time, end time, and duration.
- Service/resource attributes and instrumentation scope.
- Span name, span kind, status, attributes, and events.
- Span links and metadata required for investigations.
- Data required for searching by service, operation, time, and tags.

Do not simply dump raw payloads while skipping indexes if the Query API needs filtering by service or time. The backend must design schemas and indexes serving the queries Jaeger requires. When transforming or normalizing data, preserve span semantics and avoid dropping important attributes.

Writes should be idempotent to handle retries cleanly. When a client receives no response due to a network timeout, it cannot know whether the server committed. If retries produce duplicates or inflate counts erroneously, query results and dependency data can become inaccurate. Use stable span keys (Trace ID + Span ID) and upsert/dedup strategies fitting the storage model.

### TraceReader — Query Path

`TraceReader` allows Jaeger to read stored data. Query needs to fetch traces by Trace ID and may filter by service, operation, time, duration, or tags depending on API and backend capabilities.

The backend must return results matching Jaeger's expected structure, preserving parent-child relationships and span fields. Design considerations:

- Index on Trace ID for direct trace lookup.
- Index on service and time for time-range trace searches.
- Support for querying operations and supported attributes/tags.
- Pagination or result limits to prevent oversized queries.
- Timeouts, cancellation, and resource limits for expensive queries.
- Sorting results and handling traces with many spans.

If a backend stores spans but lacks efficient queries, Jaeger UI trace loading slows down or searches return incomplete results. Query performance is part of the operational contract, not merely a future database tuning chore.

### DependencyReader — Service Relationships

`DependencyReader` provides data for Jaeger to render caller/callee relationships. The backend can compute dependencies from client/server spans, store time-bucketed aggregates, and return data matching requested queries.

Align on how caller, callee, service names, and time windows are derived. If the backend infers dependencies from client spans while server spans are missing—or vice versa—the graph can be incomplete. If traces are sampled or filtered, dependency counts reflect observed data rather than total real traffic.

Dependency data can be pre-computed for fast queries or calculated on read depending on the architecture. If pre-computed, handle late-arriving data, retries, duplicate spans, and retention aligned with trace storage. If calculated on read, ensure queries do not overload the backend.

## Configuring Jaeger v2 to Connect to Remote Storage

Jaeger configures remote storage using the `grpc` storage type and the remote gRPC server address. The storage extension declares the backend; Query references that backend for trace reads; the storage exporter references the same backend for trace writes.

Structural example:

```yaml
extensions:
  jaeger_storage:
    backends:
      custom_remote:
        grpc:
          endpoint: remote-storage:17271
          tls:
            insecure: true
          writer:
            endpoint: remote-storage:4316
            tls:
              insecure: true

  jaeger_query:
    storage:
      traces: custom_remote
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  jaeger_storage_exporter:
    trace_storage: custom_remote

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [jaeger_storage_exporter]
```

Values `remote-storage`, `17271`, and `4316` are illustrative. The main `grpc` endpoint handles read operations like `TraceReader` and `DependencyReader`. `writer.endpoint` specifies where the Jaeger storage exporter sends trace data to `TraceService`; the writer can listen on a separate port. If the backend serves both reads and writes on the same port, configure endpoints according to the remote storage service and running Jaeger version.

`insecure: true` is only appropriate for protected local/test environments. In production, configure TLS and certificate validation per internal policy; never expose gRPC storage endpoints to the Internet. Ensure Jaeger can resolve DNS, reach the right port, and verify server identity.

### Meaning of Configuration Sections

- `jaeger_storage.backends.custom_remote.grpc.endpoint`: remote storage gRPC address for read operations.
- `grpc.writer.endpoint`: gRPC address of `TraceService` for writing spans; can use a separate host/port.
- `tls`: gRPC security settings per component TLS configuration.
- `jaeger_query.storage.traces`: backend name used by Query to read traces.
- `jaeger_storage_exporter.trace_storage`: backend name used by the exporter to write traces.
- `service.extensions`: enables storage and query extensions.
- `service.pipelines.traces`: connects the OTLP receiver to the Jaeger storage exporter.

The backend name must match identically across declaration, Query, and exporter. If Query points to a different backend than the exporter, traces may be written in one place while searched in another.

## Implementing a Remote Storage Service

A remote storage service must be built and operated as a platform service with an independent lifecycle. Before connecting it to Jaeger, clarify:

1. **API contract:** use the version-matched Remote Storage API v2 IDL/protobufs; implement the required services.
2. **Storage schema:** store spans, trace metadata, indexes, and dependency data.
3. **Read/write endpoints:** decide single port vs. separate endpoints and define network policies.
4. **Consistency:** define when a write is considered successful and when data becomes readable.
5. **Retention:** define TTLs for traces, indexes, and dependency aggregates.
6. **Capacity:** estimate ingest rate, query concurrency, storage growth, and compaction.
7. **Security:** TLS/mTLS, authentication, authorization, secret management, and auditing.
8. **Operations:** health/readiness, metrics, logs, backups, restores, and upgrade strategies.

### Data Organization

A trace consists of multiple spans sharing a Trace ID. The backend can store spans as individual records and index Trace IDs to retrieve full traces. Search queries typically require indexes on service, operation, time, and tags. Balance ingest speed, query speed, and index cost.

A reference design might separate:

- Main span table/collection holding normalized payloads.
- Trace ID and Span ID index for trace retrieval.
- Service + start time + operation index for Search.
- Index on a curated set of tags/attributes to support filtering.
- Dependency aggregate table/collection keyed by caller, callee, and time bucket.

This is a logical model suggestion, not a mandatory API schema. Choose data types suited to your backend. Do not unconditionally index every attribute; dynamic attributes can bloat indexes and increase write amplification.

### Idempotency and Duplicate Writes

Exporters or networks may retry when responses are lost. The backend should key each span stably and ensure repeated writes do not create logical duplicates. If the storage supports upserts by `(trace_id, span_id)`, use it to update or ignore duplicates per policy. If the same span arrives with a differing payload on retry, define handling rules and monitor anomalies.

### Read-After-Write Consistency

Once `TraceService` returns success, Query may immediately be called to read the trace. If the backend uses eventual consistency, traces may not appear right away. Document this in SLAs and test it. For near-real-time investigations, measure the delay from write acknowledgment to query visibility.

## Security and Networking

Remote storage often contains sensitive architectural details, service names, routes, database operations, and business attributes. Protect connections and data in both directions:

- Allow only Jaeger to connect to the gRPC reader/writer endpoints.
- Use TLS; consider mTLS to authenticate both client and server.
- Manage certificates and secrets via a secret manager or controlled Kubernetes Secrets.
- Use network policies to restrict traffic between Jaeger and remote storage.
- Never log full span payloads or sensitive data at debug level in production.
- Encrypt data at rest and protect backups.
- Enforce authorization on the storage service by workload identity where supported.
- Audit read/delete operations or access to restricted trace data.

In Kubernetes, endpoints can use Service DNS, such as `remote-storage.observability.svc.cluster.local:17271`. If the writer is separated, use a distinct DNS/port for `writer.endpoint`. Ensure backend readiness before sending heavy ingest traffic from Jaeger.

## Performance and Scalability

Remote storage load falls into two main categories:

- **Write path:** span ingestion, batch/stream writes, index updates, dependency aggregation, and retention cleanup.
- **Read path:** trace searches, Trace ID fetches, loading large traces, and dependency queries.

Measure throughput, latency, error rates, and queues separately per path. A backend can write quickly yet query slowly for lack of indexes; or query fast while writes stall under heavy indexing.

Factors to evaluate:

- Spans/second and average/p95 payload size.
- Concurrent traces and average spans per trace.
- Ratio of service/time-range searches vs. Trace ID lookups.
- Fraction of queries requiring tags/attributes.
- Query concurrency and result limits.
- Batch sizes, gRPC message size limits, and streaming behavior if supported.
- Exporter queues, retries, timeouts, and backpressure.
- Storage compaction, index maintenance, and TTL cleanup.

Do not grow queues unboundedly to mask a slow backend. Queues only absorb bursts; if sustained write throughput lags behind ingest, queues fill up. Bound memory, monitor exporter failures, and define explicit backpressure policies.

## Errors and Delivery Guarantees

Remote storage is a network dependency. Common failures include DNS failures, connection refused, TLS handshake failures, deadline exceeded, gRPC status errors, backend overload, and commit failures.

Distinguish:

- **Connection errors:** Jaeger fails to establish a gRPC connection.
- **Request errors:** server receives the request but rejects it due to invalid data or policy.
- **Storage errors:** server receives the request but database/index write fails.
- **Ambiguous timeouts:** client does not know if the server committed before the connection broke.
- **Read-after-write delay:** write succeeded, yet queries cannot see data yet due to the consistency model.

Exporter queues and retries help survive transient glitches, but do not replace backend durability. The remote service should only return success per the durability semantics it actually guarantees. Returning success before data is durably persisted leads Jaeger to treat spans as saved while risking data loss on a backend crash.

Clarify:

- When does `TraceService` return gRPC success?
- Is a durable commit guaranteed or merely an in-memory queue append?
- Are retries idempotent?
- What queue and wait-for-result policy does the Jaeger exporter use?
- When the backend goes down, will Jaeger retry, block, drop, or return errors?
- Upon recovery, how is queued backlog replayed?

Exact queue/batch options on `jaeger_storage_exporter` depend on version and delivery guarantee goals. Follow Jaeger v2 docs for the specific storage mode; never copy batch settings from another backend without checking write-acknowledgment semantics.

## Compatibility Testing

Jaeger provides storage integration tests for gRPC remote storage. Backend implementations should be verified against the matching test suite to confirm writes, reads, and dependencies follow the contract.

General workflow:

1. Deploy the remote storage server implementing `TraceService`, `TraceReader`, and `DependencyReader`.
2. Expose reader and writer endpoints to the integration test.
3. Provide a purge/reset mechanism for test data so tests run independently.
4. Run Jaeger's storage integration test suite with storage type `grpc` and remote endpoint configuration.
5. Verify span writes, Trace ID reads, trace searches, and dependency retrieval.
6. Re-run with larger datasets to measure throughput, query latency, and memory.
7. Test timeouts, server restarts, and retries to validate idempotency/durability.

Example environment variables used in Jaeger's integration test workflow look like:

```bash
STORAGE=grpc \
CUSTOM_STORAGE=true \
REMOTE_STORAGE_ENDPOINT=storage-reader:17271 \
REMOTE_STORAGE_WRITER_ENDPOINT=storage-writer:4316 \
PURGER_ENDPOINT=http://storage-admin:8080/purge \
make jaeger-v2-storage-integration-test
```

Exact variable names and commands must match the test harness/scripts of the Jaeger version under test. `PURGER_ENDPOINT` is a test utility to reset data, not a required production service in the Remote Storage API. This article describes the process; no builds or integration tests are executed during content authoring.

## Deploying in Kubernetes

One deployment pattern runs the remote storage server as a dedicated Deployment and Service. If reader and writer use two ports:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: remote-storage
  namespace: observability
spec:
  selector:
    app: remote-storage
  ports:
    - name: grpc-reader
      port: 17271
      targetPort: 17271
    - name: grpc-writer
      port: 4316
      targetPort: 4316
```

Jaeger can point to the Service DNS within the same namespace or via FQDN. If using two separate Services, configure `grpc.endpoint` and `grpc.writer.endpoint` accordingly. TLS/certificate settings must match the server listener and certificate hostname/SANs.

In operations:

- Use readiness probes so traffic routes only when the backend is ready to serve the API.
- Use liveness probes to detect hung processes; avoid overly sensitive liveness checks tied directly to database dependencies.
- Set resource requests/limits based on ingest/query workloads.
- Autoscale writers and readers on relevant metrics if the backend supports horizontal scaling.
- Manage gRPC connection counts and load balancing.
- Use PodDisruptionBudgets and rollout strategies to minimize disruption.
- Enforce network policies allowing only Jaeger and administrative workloads to reach endpoints.
- Monitor storage saturation, index lag, queue depth, and query latency.

If the adapter fronts a stateful database, the adapter's Deployment/Service does not replace that database's HA, backup, and recovery requirements.

## Troubleshooting

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Jaeger fails to start storage extension | Wrong storage type, endpoint, or YAML structure | Inspect loaded config and startup logs |
| OTLP receiver gets spans but traces do not appear | Wrong writer endpoint or `TraceService` errors | Check `grpc.writer.endpoint`, gRPC statuses, and backend logs |
| Traces written but Query finds nothing | Wrong reader endpoint, stale index, or Query points to wrong backend | Compare `trace_storage` with `jaeger_query.storage.traces` |
| Direct Trace ID open fails | `TraceReader` lacks proper lookup or ID encoding mismatch | Check Trace ID/Span ID encoding and `TraceReader` responses |
| Search by service/time range slow or empty | Missing indexes or incomplete query implementation | Check service, operation, and start time indexes |
| Dependency graph empty | `DependencyReader` unimplemented or aggregate data absent | Inspect service, caller/callee mapping, and time window |
| `Unavailable` or `connection refused` | Wrong DNS, port, listener, or network policy | Check Service endpoints, DNS, and gRPC ports |
| `DeadlineExceeded` | Slow backend, oversized query/write, or low timeout | Measure backend latency, index performance, and payload sizes |
| TLS handshake failure | Mismatched CA, SAN, certificate, or TLS policy | Inspect certificate chain, hostname, and trust store |
| Duplicate traces after retries | Non-idempotent writes or timeout after commit | Key by Trace ID + Span ID and test retry behavior |
| Jaeger reports write success yet data lost on restart | Backend returns success prior to durable commit | Verify commit semantics and durability contract |
| Writer healthy while reader fails | Split endpoint or reader deployment issue | Check reader service and readiness independently |

Isolation workflow:

1. Verify Jaeger loaded the expected `jaeger_storage` backend and Query extension.
2. Test connectivity to the reader endpoint and writer endpoint separately.
3. Send a test trace and confirm `TraceService` receives/commits it.
4. Read it back by Trace ID via `TraceReader`.
5. Search traces by service/time range to verify indexing.
6. Query dependencies to verify `DependencyReader`.
7. Correlate gRPC status codes, latencies, server logs, and storage metrics.
8. Test timeouts, retries, and restarts to ensure zero data loss or duplication.

## Design and Operations Checklist

- [ ] Confirmed Remote Storage API v2 suits the backend requirements.
- [ ] Using matching Jaeger v2 protobuf/IDL and contracts.
- [ ] Implemented `TraceService` for the write path.
- [ ] Implemented `TraceReader` for trace queries.
- [ ] Implemented `DependencyReader` if dependency graphs are needed.
- [ ] Reader endpoint and writer endpoint are configured accurately.
- [ ] Query and storage exporter reference the exact same backend name.
- [ ] Backend preserves Trace ID, Span ID, Parent Span ID, timestamps, attributes, events, status, and links.
- [ ] Indexes exist for Trace ID lookups and service/time-range searches.
- [ ] Writes are idempotent against retries and ambiguous timeouts.
- [ ] Write acknowledgment and durability semantics are explicitly defined.
- [ ] Retention, backup, restore, and capacity plans are in place.
- [ ] gRPC traffic is protected by TLS/mTLS and network policies.
- [ ] Health/readiness checks, metrics, logs, and alerts exist for readers/writers.
- [ ] Storage integration tests and network/restart failure tests passed before production.

## Key Principles to Remember

The gRPC Remote Storage API v2 lets Jaeger integrate custom backends via a remote gRPC service. `TraceService` handles writes, `TraceReader` serves trace queries, and `DependencyReader` supplies service relationships. Jaeger v2 continues receiving OTLP via the traces pipeline; the storage exporter sends spans to the writer while Query uses the reader. Preserve the data model, design explicit indexing, idempotency, consistency, and durability, and secure both endpoints with TLS and network policies.

## References

- [Jaeger Storage Backends — Remote Storage](https://www.jaegertracing.io/docs/2.23/storage/) — Remote Storage API v2 and `grpc` backend configuration.
- [Jaeger Remote Storage API](https://pkg.go.dev/github.com/jaegertracing/jaeger/internal/storage/v2/grpc) — `TraceReader`, `DependencyReader`, and `TraceService` gRPC services.
- [Jaeger Remote Storage Example Configuration](https://github.com/jaegertracing/jaeger/blob/main/cmd/jaeger/config-remote-storage.yaml) — read endpoint, writer endpoint, and storage exporter configuration.
- [Jaeger APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/) — ingest/query APIs and compatibility status.
- [Jaeger Storage Integration Tests](https://pkg.go.dev/github.com/jaegertracing/jaeger/internal/storage/v2/grpc) — how to test compatible remote storage implementations.
