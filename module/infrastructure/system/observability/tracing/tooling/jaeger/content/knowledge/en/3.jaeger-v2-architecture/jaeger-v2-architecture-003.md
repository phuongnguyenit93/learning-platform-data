# The Query Role in Providing UI and Data Read APIs

Jaeger has two operational paths that should be distinguished: the path for receiving and storing spans, and the path for reading traces when operators or external systems issue queries. In Jaeger v2, applications typically send spans over OTLP into pipelines built on the OpenTelemetry Collector. The read side is provided by the query component: the Jaeger UI and clients calling HTTP APIs, where the query service reads data from backend storage and returns results.

Query is the serving layer for observing persisted data. It does not generate spans on behalf of applications and is not an OTLP receiver. Therefore, when the UI displays no traces, you must determine whether the fault lies in the write path, the backend, or the read and query path. Understanding the query role clearly helps design Kubernetes deployments, access controls, and incident diagnostics.

## 1. Where does query sit in the Jaeger v2 architecture?

Jaeger v2 is built on the OpenTelemetry Collector and assembles components via configuration. A deployment configuration can run receivers, processors, storage exporters, and the query extension in the same process; larger environments can separate ingest, query, and storage into distinct workloads depending on configuration and backend.

Two main logical flows:

```text
WRITE PATH
Applications + OpenTelemetry SDK
        |
        | OTLP (gRPC or HTTP)
        v
OTLP receiver -> processors -> storage exporter -> trace storage

READ PATH
Users / dashboards / automation tools
        |
        | HTTP: Jaeger UI or Query API
        v
Query service -> storage reader -> trace storage
        |
        v
Trace results, service/operation lists, or metadata
```

Receivers accept spans. Processors can batch, filter, or apply configured transformations. Exporters write traces to the backend. The query service uses the read interface corresponding to that backend to find traces and metadata. Both paths work with storage, yet have distinct responsibilities and protocols.

| Component | Primary Role | Common Interface |
|---|---|---|
| OpenTelemetry SDK | Creates spans and exports from applications | OTLP gRPC or HTTP |
| OTLP receiver | Receives traces from SDKs or upstream collectors | OTLP |
| Processor | Processes data within the ingest pipeline | Internal Collector pipeline |
| Storage exporter | Writes spans to the configured backend | Backend-specific communication |
| Trace storage | Stores and indexes trace data | Backend API or protocol |
| Query service | Searches traces, services, operations, and returns data | Jaeger Query API over HTTP; other query interfaces may exist depending on config |
| Jaeger UI | Web interface to search and inspect trace timelines | Calls Query API |

The key point is that the Query service does not read directly from OTLP queues and does not complete a failed export on its own. If the exporter has not written a span into storage, query cannot return that span.

## 2. What does the Query service handle?

### Providing catalogs for search

Before opening a trace, users typically need to know which services and operations exist in the system. The Query API supplies these catalogs so the UI can populate search filters. The catalog is built from queryable data in storage; it reflects data that has been ingested and retained, not a complete inventory of all services running in Kubernetes.

Common read operations include:

- Listing services that have appeared in the data.
- Listing operations per service.
- Searching traces by service, operation, tags, time range, and duration.
- Fetching full details of a trace by trace ID.
- Fetching service dependency data when supported by the backend and configuration.

If a newly deployed service has not successfully sent spans yet, that service may not appear in the list. If old data has expired past retention, the corresponding service name or traces may likewise no longer appear in results.

### Searching and assembling traces

When receiving a search request, the query service interprets the criteria, calls the storage reader, and transforms results into the API response format. Results typically include the trace ID, spans, process/resource details, and relationships among spans. The UI uses this data to build the span tree and timeline.

The query service may need to read indexes to locate matching traces and then fetch detailed span data. Consequently, queries can take longer when the time window is wide, filters are unselective, trace volume is high, or the backend is under load. Limiting result counts and choosing selective filters helps reduce read cost.

### Serving both humans and machines

The Jaeger UI is one client of the query service. Dashboards, troubleshooting scripts, internal portals, or automation tools can also call the Query API provided they follow the API contract and environment access permissions. Thus, the same read layer serves both manual inspection and automated operational workflows.

The UI is not a trace storage layer. Refreshing a page or opening a trace in a browser triggers a new read request to the query service. If the API returns empty results, the UI cannot recover spans lost upstream.

## 3. Jaeger UI and Query API

### Web interface

Jaeger UI is typically served alongside the query service's HTTP endpoint. The common default HTTP port is `16686`, though deployments may change the endpoint or port in configuration and Kubernetes Services. Users open the UI, pick a service, operation, time range, duration, or tags, and inspect matching traces.

When opening a trace, the UI calls the API to retrieve trace details and renders:

- Spans in their parent-child hierarchy.
- Start timestamps and durations of each span.
- Attributes, events, and statuses stored with spans.
- The service or process that created each span.
- A timeline showing sequential and parallel operations.

Displayed labels and details depend on the data instrumented by applications. The query service does not fabricate business attributes if SDKs did not send them.

### Commonly used HTTP endpoints

The Jaeger Query API exposes the following common read endpoints. Paths and parameter details should be cross-checked against the deployed Jaeger v2 release, especially when integrating custom clients.

| Endpoint | Purpose |
|---|---|
| `GET /api/services` | Retrieve the list of services with data |
| `GET /api/operations?service=...` | Retrieve operations for a service |
| `GET /api/traces` | Search traces by query criteria |
| `GET /api/traces/{traceID}` | Fetch a single trace by trace ID |
| `GET /api/dependencies` | Fetch service dependency data when supported by features and backend |

Example API calls in an environment exposing the query service at `localhost:16686`:

```bash
# List services
curl -sS http://localhost:16686/api/services

# List operations for a service
curl -sS --get http://localhost:16686/api/operations \
  --data-urlencode 'service=order-service'

# Fetch a trace by trace ID
curl -sS \
  http://localhost:16686/api/traces/4bf92f3577b34da6a3ce929d0e0e4736
```

Example searching traces by service and time window:

```bash
curl -sS --get http://localhost:16686/api/traces \
  --data-urlencode 'service=order-service' \
  --data-urlencode 'start=1796724000000000' \
  --data-urlencode 'end=1796727600000000' \
  --data-urlencode 'limit=20'
```

In the Jaeger Query API, `start` and `end` are typically represented in Unix microseconds. Values in the example only illustrate how parameters are passed; compute timestamps matching the target time window and verify units against the running API version. Do not pass Unix nanoseconds from OTLP directly into a parameter expecting microseconds.

Search parameters can include service, operation, tags, start, end, minDuration, maxDuration, and limit. Parameter names, tag encoding, default limits, and parameter support may vary across releases. When integrating systems, consult the OpenAPI/API reference matching the deployed Jaeger release rather than relying on behavior observed in another version.

### How the read API differs from OTLP

| Characteristic | OTLP Ingest | Jaeger Query API |
|---|---|---|
| Purpose | Send spans into the system | Read persisted traces and metadata |
| Data direction | Applications/collectors to Jaeger | Clients to query service |
| Protocol | OTLP gRPC or HTTP | Jaeger HTTP API |
| Operation | Export spans | List, search, and retrieve traces |
| When backend lacks data | May be pending receipt or write | May return empty results |

A transport-level successful OTLP request does not always mean the trace is immediately queryable. Processors, exporters, backends, and indexing can introduce delay before query sees the data.

## 4. How query integrates with storage

The query service must know which backend holds traces and use the corresponding storage reader. In Jaeger v2, storage configuration is declared for Jaeger storage/query components; the trace pipeline uses the storage exporter to write to the backend, while the query extension references the backend to read. Component names and configuration fields must match the distribution and release in use.

Condensed example following Jaeger v2 configuration structure, using an in-memory backend for testing:

```yaml
extensions:
  jaeger_storage:
    backends:
      demo_store:
        memory:
          max_traces: 10000

  jaeger_query:
    storage:
      traces: demo_store

exporters:
  jaeger_storage_exporter:
    trace_storage: demo_store

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

In the illustrated configuration, the exporter writes traces to `demo_store`, and the query extension reads traces from the same backend. If writes go to one storage while query points to a different backend, OTLP may be received and the exporter may still work, yet the UI will not find traces. The memory backend is suitable for short-term testing; in-memory data is not a durable storage option for production environments.

For production backends, configure endpoints, authentication, TLS, indexes/mappings or schemas, capacity, and retention per the backend's requirements. The query service needs appropriate read permissions; the ingest component needs write permissions. When sharing a backend, ensure schema versions and configurations are compatible between writer and reader.

Do not allow applications to access storage directly to read traces in routine workflows. The Query API abstracts backend details, standardizes search semantics, and returns results in the Jaeger model. Direct backend access should be reserved for controlled administrative tasks such as backup, recovery, or deep storage troubleshooting.

## 5. Deploying query in Kubernetes

### Single process or separate workloads?

In development or low-load environments, a single Jaeger v2 process can run ingest, storage, and query components together if configured to enable them. This is straightforward for testing the flow from OTLP to UI.

As traffic grows, roles can be split into workloads or deployments fitting how Jaeger v2 is packaged: collector/ingest receives OTLP, the query service serves the HTTP API and UI, and storage runs as a dedicated backend or managed service. The exact split depends on component configurations, charts, or manifests in use. Do not assume every image or chart automatically splits query into a separate deployment.

The benefit of separating roles is scaling ingest with span volume and scaling query with user count, dashboard refresh frequency, or investigation load. Operations teams can also set separate CPU/memory limits, rollout schedules, and network policies for each workload.

### Service and access path

In Kubernetes, the query service is typically exposed via an internal Service pointing to Pods running the query HTTP endpoint. Both the UI and API can share that HTTP endpoint. An Ingress or gateway can provide a stable URL for authorized users.

A high-level deployment layout:

```text
Applications
    |
    | OTLP
    v
Collector / Jaeger ingest Service
    |
    v
Shared trace storage
    ^
    |
Jaeger query Pods <- ClusterIP Service <- Ingress / internal gateway
    ^
    |
Operators, UI users, dashboards
```

Configuration points to verify:

- The query Service selects the right Pods and `targetPort` matches the actual HTTP endpoint.
- Ingress/gateway forwards paths, headers, and protocols accurately without breaking `/api/...` routes.
- Query Pods can reach storage and share the same backend configuration as the writer.
- NetworkPolicies allow legitimate clients to call query and query Pods to reach storage.
- Readiness probes report ready only when query can serve requests under deployment criteria; liveness probes should not depend on a flaky backend in a way that triggers cascading restarts.
- Resource requests/limits are sized for large queries while capping usage so a single query cannot exhaust node resources.

For internal-only deployments, `ClusterIP` is typically appropriate for the query Service. If external cluster access is required, use a controlled ingress or gateway. Avoid exposing the query port directly to the Internet without appropriate authentication and access controls.

### Securing the API and trace data

Traces can contain URLs, usernames, error details, business attributes, and sensitive data emitted by instrumentation. The Query API must therefore be protected on par with an operational interface that can read internal data.

- Use TLS for traffic over untrusted networks.
- Enforce authentication and authorization at the ingress, API gateway, or appropriate protection layer for the environment.
- Restrict access sources using NetworkPolicies, firewalls, or equivalent network controls.
- Grant read access only to teams and workloads that need it; avoid leaving the query API public by default.
- Do not log full trace response payloads in access logs if responses may contain sensitive data.
- Filter or redact sensitive data at instrumentation and in the pipeline per organizational policy.

Do not treat hard-to-guess URLs as an authentication measure. If the query service does not provide built-in auth in the deployed configuration, place an access-control layer in front of it.

## 6. Optimizing query performance

Query performance depends on both the query service and storage. Adding more query Pods cannot solve every issue if the backend is the bottleneck or queries scan excessive data.

### Choosing effective filters

- Select the exact service and operation before broadening other criteria.
- Narrow the time range around when the request occurred.
- Use min/max duration and tags when known to exist on the spans.
- Limit the number of returned traces for automated searches.
- Avoid overly frequent API polling or repeatedly running identical heavy queries across multiple dashboards.

Tags are only effective if applications emitted the corresponding attribute and storage/query supports searching that field. Querying by a nonexistent tag name can yield empty results even when traces are stored.

### Isolating query load from ingest

Ingest prioritizes steady ingestion and storage writes. Query generates read load, which can spike when multiple users open large traces or dashboards refresh concurrently. If both share one process or resource pool, heavy queries can degrade span ingestion. When load demands it, separating workloads and enforcing distinct resource budgets limits cross-impact.

### Monitoring operational metrics

Monitor the following signals alongside storage and Kubernetes metrics:

| Signal | What to Watch |
|---|---|
| Query request success and error rates | Whether the API returns errors or timeouts |
| Percentile latencies | How slow queries affect users |
| Concurrent requests | Whether the query service is queuing up |
| Query Pod CPU and memory | Whether large queries create resource pressure |
| Storage connections, latency, and errors | Whether the backend is the bottleneck |
| Result size and spans read | Whether queries return overly large datasets |
| Ingest lag or index delay | Whether newly written traces are not immediately searchable |

Exact metric names depend on Jaeger v2, the Collector distribution, exporters, and backends. Verify the metrics actually emitted in your deployment rather than copying names from another version.

## 7. Diagnosing UI or Query API failures

When users report "no traces found," first determine whether the UI can reach the query service. Then separate query errors from ingest errors.

| Symptom | Area to Inspect |
|---|---|
| UI fails to open | Ingress, DNS, TLS, Service, Pods, and HTTP endpoint |
| UI opens but API returns 404 | Path rewrites, API routing, base path, or endpoint version |
| API returns 401/403 | Authentication, authorization, or gateway policies |
| API returns 5xx or timeout | Query Pods, storage reader, backend, and resource limits |
| API returns 200 with empty list | Service/operation, time range, tags, sampling, ingest, storage, and retention |
| Valid Trace ID exists but API does not return trace | Wrong backend/cluster, wrong trace ID, retention, or writer has not persisted to the storage query reads |
| New traces appear slowly | Batching, exporter, backend indexing, and ingest latency |

Recommended inspection sequence:

1. Call `/api/services` directly from a network that can reach the query service. If unreachable, check DNS, Service, endpoints, and Pods first.
2. Call `/api/operations?service=...` for a known service. If empty, confirm the query service reads the right storage and that storage holds data.
3. Use a known trace ID to call `/api/traces/{traceID}`. If the trace loads, the query path works; the issue may lie in search filters.
4. Search by service with a wider time range and temporarily remove tag or duration filters.
5. Inspect logs and metrics of the query service, storage backend, and ingest exporter over the same time window.
6. Confirm writer and query reader point to the same backend, environment, and compatible schema configuration.

If the UI fails while direct API calls succeed, focus on UI serving paths, proxies, base paths, or the browser. If both UI and API fail, inspect the query service and storage. If the API works but shows no new data, trace back to the OTLP ingest path.

## 8. Hands-on example: verifying the full read path

Suppose `order-service` sends traces via OTLP and an operator needs to inspect a request's trace.

1. Generate a test request and capture the trace ID from application logs if trace context logging is enabled.
2. Confirm the collector received spans and the storage exporter wrote data successfully.
3. Reach the query endpoint from an internal network or use `kubectl port-forward` with the deployment's actual Service name:

   ```bash
   kubectl -n observability port-forward svc/jaeger-query 16686:16686
   ```

4. Open `http://localhost:16686` for the UI or call the API:

   ```bash
   curl -sS http://localhost:16686/api/services
   curl -sS --get http://localhost:16686/api/operations \
     --data-urlencode 'service=order-service'
   curl -sS \
     http://localhost:16686/api/traces/4bf92f3577b34da6a3ce929d0e0e4736
   ```

   The Service name `jaeger-query` is an example; replace it with the actual Service name in the cluster.

5. If the trace ID loads directly yet search cannot find it, check time range, timestamp units, service, operation, and tag filters.
6. If the API cannot find the trace ID, verify query reader and ingest exporter point to the same backend, then check sampling, export errors, and retention.

This exercise validates the read path from client to storage. It also distinguishes a non-functioning query API from a working query API where data was not written or has expired.

## 9. Design and operational principles

- Treat ingest and query as two distinct logical paths, even if they run within the same process.
- Configure the storage writer and query reader to point to the intended shared backend.
- Use Jaeger UI for interactive trace exploration and the Query API for automated integrations; keep clients compatible with the running API version.
- Enforce limits on time ranges, result counts, and API call rates to avoid oversized queries.
- Isolate query resources from ingest when read load could impact span ingestion.
- Protect HTTP endpoints with TLS, authentication, authorization, and appropriate network policies.
- Monitor latency, API errors, query Pod load, storage latency, and ingest lag.
- When results are empty, inspect filters and backends before concluding the application is not emitting traces.

The query service makes stored trace data actionable for operators and integrated systems. It exposes a consistent read API, serves the UI, searches traces, and renders span details. Understanding query as a read layer logically independent from OTLP ingest allows operators to configure endpoints properly, control access, and trace faults from UI to storage without confusing them with span generation or delivery issues.
