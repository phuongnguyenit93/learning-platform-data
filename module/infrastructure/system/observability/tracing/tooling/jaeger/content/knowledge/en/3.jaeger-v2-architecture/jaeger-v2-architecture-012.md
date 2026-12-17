# Separating Read and Write Traffic and Failure Blast Radius

Jaeger serves two operational groups with very different load profiles. **Write traffic** brings spans from applications into the OTLP pipeline, processes them, and stores them. **Read traffic** comes from the Jaeger UI, Query API, dashboards, and investigation tools searching persisted traces. If both workloads share one process or resource pool, heavy queries can contend with ingestion for CPU, memory, and connections. A single failure or overload can also disrupt both simultaneously.

Jaeger v2 is built on OpenTelemetry Collector components and uses configuration to wire receivers, processors, exporters, storage, and the query extension. Multiple roles can run inside a single process, or separate processes/workloads can be deployed to isolate resources and lifecycles. The goal of separation is controlling blast radius: a query outage does not halt ingestion, an ingestion outage does not prevent reading older traces, and scaling one side does not force scaling the other. Final isolation still depends on shared services, especially storage, networking, and Kubernetes infrastructure.

## 1. Two traffic paths with different characteristics

### Write path: trace ingestion

Applications instrumented with OpenTelemetry generate spans and export them via OTLP. Requests reach Jaeger v2's receiver or an upstream collector, pass through configured processors, and go to the storage exporter and trace storage backend.

```text
Applications / OpenTelemetry SDK
          |
          | OTLP gRPC or HTTP
          v
Load balancer / Kubernetes Service
          |
          v
Jaeger v2 ingest Pods
  receiver -> processors -> storage exporter
                              |
                              v
                         Trace storage
```

Write traffic typically exhibits these characteristics:

- Arrives continuously from many applications, generally scaling with request volume and spans emitted.
- Sensitive to steady ingestion throughput, processing time, and storage write capacity.
- Can burst when many services export simultaneously or applications recover after outages.
- Requires backpressure controls, queues, retries, and memory limits to prevent exhausting collector resources.
- If spans are dropped by SDKs, processors, or sampling policies, they will not exist in storage for querying.

### Read path: trace querying

Users open the Jaeger UI or systems call the Query API. The query service parses filters, reads data from storage, and returns results to clients.

```text
Operators / Dashboards / Investigation tools
                    |
                    | HTTP: UI or Query API
                    v
          Ingress / API gateway
                    |
                    v
             Query Service Pods
                    |
                    | Storage reader
                    v
               Trace storage
```

Read traffic typically exhibits these characteristics:

- Can spike abruptly when multiple responders investigate the same incident or dashboards refresh concurrently.
- A single query with a wide time range, unselective filters, or many returned spans can consume heavy CPU, memory, and I/O.
- Reading many traces concurrently can issue many requests to storage.
- Users are typically sensitive to UI/API latency and responsiveness.
- Querying cannot recreate dropped spans and cannot read data not yet persisted or past retention.

Both paths differ in data direction, protocols, load profiles, and scaling drivers. They can share a backend storage cluster, yet should allow independent resource tuning and operations when load or availability targets demand it.

## 2. Separating roles in Jaeger v2

Jaeger v2 uses Collector configuration to enable required components. One process can run a traces pipeline with an OTLP receiver, processors, and storage exporter while also enabling the query extension to serve the UI/API. This combined model fits test environments, small installations, or setups where operational simplicity outweighs load isolation.

When separating read and write paths is needed, deploy Jaeger v2 process groups by role:

| Role | Required Components | Responsibility |
|---|---|---|
| Ingest | OTLP receiver, processors, storage exporter, and extensions required for the pipeline | Receives, processes, and writes spans |
| Query | Query extension and corresponding storage reader; UI/API per configuration | Searches and returns stored traces |
| Storage | Storage backend and backend supporting services | Stores data, indexes, and serves reads/writes |

Each process should enable only the components needed for its assigned role. This prevents every Pod from both ingesting OTLP and serving queries, which would cause scaling query to inadvertently duplicate ingest endpoints and write resources. Component names, extensions, exporters, and config syntax must follow the exact Jaeger v2 distribution in use; never copy configurations from legacy Jaeger versions without checking compatibility.

### Combined model vs. separated model

```text
COMBINED MODEL
OTLP ---> [Jaeger v2: ingest + query] ---> Storage
                  ^
                  |
              UI / API

SEPARATED MODEL
OTLP ---> [Ingest Deployment] ---------> Storage

UI / API ---> [Query Deployment] ------> Storage
```

| Criterion | Combined Ingest and Query | Separated Ingest and Query |
|---|---|---|
| Deployment | Fewer workloads and Services | More workloads and configurations |
| Resource contention | Reads and writes can contend for CPU, memory, I/O | Dedicated resource budgets can be set |
| Scaling | Scales the entire process even when only one side's load rises | Scales ingest and query independently |
| Process failures | A single restart can disrupt both reading and writing | Failure in one Deployment has minimal direct impact on the other |
| Storage | Shared backend | Typically still shares the backend |
| Operations | Simpler at small scale | Requires managing endpoints, configs, and policies between groups |

Separating workloads does not mean splitting storage into two independent systems. Typically ingest writes to and query reads from the same logical trace store. A backend cluster capable of scaling reads/writes separately may be used, provided it follows the consistency, replication, and reader/writer support model of that specific backend.

## 3. Isolating resources and network paths

### Separate Kubernetes resources

Creating distinct Deployments or workloads for ingest and query allows independent CPU requests/limits, memory requests/limits, replica counts, and rollout policies. Ingest needs enough resources to handle incoming span rates and bursts. Query needs resources sized for trace size, concurrent queries, and search complexity.

Do not assign identical CPU/memory numbers to both merely because both run Jaeger v2. Measure actual load. Under-provisioned ingest memory can cause queues to grow or processors to experience pressure; under-provisioned query memory can lead to timeouts or OOM kills when loading huge traces. Scaling query replicas helps only if storage and supporting services can handle the increased read request volume.

### Separate Services for ingest and query

Create dedicated internal endpoints for OTLP and the HTTP Query API. Applications only need permission to send to the ingest endpoint; operators and dashboards only need permission to call the query endpoint. This simplifies routing, authentication, and NetworkPolicies per traffic type.

```text
Namespace: observability

otel-ingest Service (OTLP)
          |
          v
    Ingest Deployment
          |
          v
       Storage

jaeger-query Service (HTTP)
          |
          v
     Query Deployment
          |
          v
       Storage
```

Service names and ports in the diagram are illustrative. Match `port`, `targetPort`, actual process listeners, and Ingress/gateway configurations. Never route the HTTP Query API to an OTLP receiver or vice versa.

### Network policies and access control

- Permit application workloads or upstream collectors to connect via OTLP to the ingest Service.
- Permit authorized users, dashboards, and tools to connect to the query Service.
- Permit both ingest and query to reach the intended storage endpoints with corresponding write/read privileges.
- Restrict administrative and metrics endpoints to internal networks.
- Enforce TLS and suitable authentication across paths traversing untrusted network zones.
- Do not expose OTLP receivers or the Query API to the Internet without necessary protection layers.

Separating Services isolates traffic flows but does not create authentication by itself. NetworkPolicies govern connectivity at the network layer; API and data access must be further protected at a gateway or appropriate layer. Traces can contain business details, URLs, errors, and sensitive attributes, so the query endpoint must be treated as an internal data-reading interface.

## 4. Blast radius when individual components fail

Separating ingest and query contains certain failures, yet does not eliminate shared dependencies. Understand clearly what continues working and what degrades when a component fails.

| Failing Component | Impact on Writes | Impact on Reads | Service Degradation |
|---|---|---|---|
| Jaeger ingest Pod | Spans sent to the failing Pod may fail; Service with healthy Pods keeps ingesting | Independent Query Pods still read older traces | Partial ingest loss or slowdown while Pod recovers; new traces may be missing |
| Query Pod | Ingest keeps writing when in a separate workload | UI/API hitting the failing Pod may fail; healthy replicas still serve | Users may lose partial or full lookup capability temporarily |
| Query Ingress/API gateway | No impact on OTLP if using separate network paths | Users cannot reach UI/API via that gateway | Query service may remain internally healthy while external clients cannot reach it |
| OTLP load balancer/Service | Applications cannot reach the ingest endpoint | Query still reads persisted traces | New data interrupted; historical data remains available |
| Storage backend | Writes may fail or queue/retry if configured | Reads may also fail or time out | Can degrade both paths simultaneously; severity depends on backend fault tolerance |
| Network between ingest and storage | Exporter cannot write | Query still reads already stored data if backend and read path are healthy | New traces missing or delayed; older traces remain readable |
| Network between query and storage | Ingest can keep writing | Query errors or times out | Cannot query while storage reader lacks connectivity |
| Kubernetes node/zone | Pods on that node/zone are affected | Query Pods on that node/zone are affected | Impact depends on replicas, anti-affinity, and zone spread |

### Query failure does not mean ingest stops

If the Query Deployment or query gateway fails while ingest and storage remain healthy, applications can still emit spans and the backend keeps persisting data. Operators temporarily cannot view traces via the UI/API, yet can query them once query recovers. This is a major benefit of separating processes and resources.

### Ingest failure does not mean old traces disappear

If ingest cannot receive OTLP or write to storage, query can still read previously stored traces. However, the outage window may lack new data. Once ingest recovers, do not assume failed spans automatically reappear; only data retained in queues/buffers and successfully retried can reach storage.

### Storage is the critical shared dependency

When ingest and query share a backend, a storage outage can affect both. Query may time out or return errors; exporters writing spans may also error, retry, or build up queues. Thus, separating two Deployments alone is not enough to keep the system operating through a storage failure. Design HA, backup/restore, capacity, replication, and monitoring for the backend according to the chosen storage technology's capabilities.

## 5. Backpressure, queues, and limits during ingest failures

When storage slows down or loses connectivity, ingest may fail to write spans as fast as it receives them. If the pipeline has queues and retries, data can be held temporarily within configured bounds. Once queues fill or retry budgets expire, new spans may be refused or lost depending on components and exporters.

Controls to govern:

- **Queue capacity:** large enough to absorb expected bursts and brief outages without exhausting memory.
- **Retry policy:** bounded duration and backoff to avoid retry storms when the backend is down for an extended period.
- **Memory limiter:** protects the collector from unbounded memory growth; thresholds set too low can trigger data refusals.
- **Batching:** cuts overhead via batch writes, though it can add slight latency before data persists.
- **Persistent buffering:** if survival across restarts or long outages is required, use a durable queue/buffer solution supported by the components and deployment architecture.

Not every Jaeger v2 storage exporter offers identical queue, retry, or persistent queue options. Check the documentation and configuration of the exact exporter/backend in use. Never assume a default queue always exists or persists across restarts. If durable buffering is needed, place a collector/message queue tier designed for that purpose ahead of the backend, accepting the added operational complexity and potential latency.

When ingest is overloaded, sampling can reduce pipeline span volume, though that is an intentional reduction in observability data. Sampling changes must be deliberate, documented, and evaluated for impact on troubleshooting. Never use sampling to mask an underlying storage or queue failure without finding the root cause.

## 6. Protecting query from heavy queries

Query can be overwhelmed by a few broad searches or many concurrent clients. A search with a long time window, unselective filters, and a high result limit forces the backend to scan large volumes of data. When several such queries run concurrently, API latency and errors climb.

Mitigations:

1. Enforce sensible time-range limits, result limits, and timeouts at the API or gateway.
2. Encourage clients to filter by specific service, operation, tags, and time range.
3. Bound dashboard polling frequencies and avoid overly aggressive auto-refreshes.
4. Rate-limit concurrent requests per user or client if supported by the gateway.
5. Monitor percentile latencies, request rates, timeouts, CPU, memory, and backend connection counts.
6. Scale query replicas when query CPU or concurrency is the bottleneck and storage has headroom for extra read load.

Do not blindly cache every trace response. Traces may have just been ingested, and stale caching shows users outdated results or misses newly arrived spans. If caching service/operation catalogs or query responses, select TTLs and invalidation rules aligned with ingest lag, consistency needs, and operational requirements.

## 7. Designing for availability on Kubernetes

### Replicas and Pod placement

Ingest and query should maintain replica counts suited to load and availability goals. With multiple replicas, Services distribute requests across healthy Pods. For ingest, verify client and load-balancer retry behavior when a Pod terminates. For query, requests can generally retry another replica, though clients/gateways need bounded timeouts and retries to avoid amplifying load.

To reduce the risk of a single node or zone halting an entire role:

- Use topology spread constraints or pod anti-affinity to distribute replicas.
- Configure an appropriate PodDisruptionBudget to cap simultaneous Pod disruptions during maintenance.
- Align readiness probes with a Pod's ability to accept traffic.
- Use liveness probes to detect truly unrecoverable processes; avoid restarting Pods merely because a shared backend is briefly degraded.
- Set resource requests/limits from measured load and track OOMKilled events, throttling, and restart counts.
- Use rolling updates with suitable maxUnavailable/maxSurge settings to minimize disruption during rollouts.

PDBs and multiple replicas do not substitute for storage HA. If every Pod relies on a single failing backend endpoint, adding Jaeger replicas will not restore the backend.

### Readiness and liveness

Readiness determines whether a Pod enters Service endpoints to receive traffic. Liveness determines whether the process should be restarted. The two probes serve different goals.

If query liveness depends directly on a storage backend undergoing maintenance, Kubernetes may repeatedly restart every query Pod even though the process itself is healthy. If readiness fails to reflect severe query errors, the Service may keep routing requests to an unable Pod. Choose health check endpoints and probe thresholds based on the actual behavior of the Jaeger v2 distribution and backend; avoid restart loops driven by external dependencies.

### Separating deployment policies

Ingest usually requires careful rollouts to avoid interrupting span ingestion; query can often roll out more independently as long as healthy replicas remain. Maintenance windows, autoscaling rules, and resource limits can differ. However, storage schema changes or component version upgrades must be checked for writer/reader compatibility before rolling out simultaneously.

## 8. Observing and verifying blast radius

To verify that traffic separation is effective, measure each role and shared dependency separately.

| Signal Group | Ingest | Query | Storage / Shared |
|---|---|---|---|
| Throughput | OTLP requests, accepted/refused spans | HTTP requests, concurrency | Read/write operations |
| Latency | Export and pipeline processing | Percentile API latency | Read/write latency |
| Errors | Receiver refused, exporter failures, retries | HTTP 4xx/5xx, timeouts | Backend errors, connection failures |
| Resources | CPU, memory, queues/buffers | CPU, memory, in-flight requests | CPU, memory, disk, connection pools |
| Data completeness | Spans accepted and successfully written | Traces found, traces missing spans | Index lag, replication lag, retention |

Exact metric names vary by component, Collector distribution, and backend. Verify metrics emitted by your actual version. Combine metrics with logs, Kubernetes events, and test-request trace IDs to pinpoint loss points.

### Controlled failure testing

A simple test can verify isolation levels:

1. Send a batch of test requests and confirm traces appear in Jaeger.
2. Temporarily stop a query Pod or make the query endpoint unavailable in a test environment. Verify ingest still accepts and saves new traces.
3. Restore query, then search for traces generated during the query outage.
4. Temporarily stop an ingest Pod. Verify OTLP requests route to healthy replicas or fail observably; query still reads older traces.
5. Inspect retries, queues, and refused/failed counts to determine whether data was lost or merely delayed.
6. Run storage failure tests separately in a safe environment, since the backend is a shared dependency that can affect both reads and writes.

Do not run destructive tests in production without control and recovery plans. The goal is validating failure-domain assumptions via repeatable scenarios backed by correlated logs and metrics.

## 9. Example design for a Kubernetes cluster

Suppose a platform has many services emitting OTLP and an operations team regularly inspecting traces. Components can be laid out as follows:

```text
                 +----------------------+
Applications -->| otel-ingest Service  |----+
                 +----------------------+    |
                                             v
                                  +---------------------+
                                  | Ingest Deployment   |
                                  | Jaeger v2 + OTLP    |
                                  +---------------------+
                                             |
                                             v
                                  +---------------------+
                                  | Shared Trace Store  |
                                  +---------------------+
                                             ^
                                             |
Users / Dashboards                        Query readers
       |                                     ^
       v                                     |
+----------------------+          +---------------------+
| Query Ingress/Gateway|--------->| Query Deployment   |
+----------------------+          | Jaeger v2 Query     |
                                  +---------------------+
```

In this design:

- Applications only need to know the ingest Service's OTLP endpoint.
- Users reach the UI/API through the query gateway; the query endpoint can be restricted to internal networks.
- Ingest and query have dedicated Deployments, replicas, resources, and rollouts.
- Both access the same logical trace store; write and read permissions are granted by role.
- Storage is deployed with HA, backups, retention, and monitoring specific to the backend technology.
- Dashboards enforce timeouts and query limits to avoid exhausting query resources.

If storage supports read replicas or dedicated read endpoints, consider routing query to the read pool following backend guidance. Evaluate replication lag and consistency: a newly written trace might not appear immediately on a read replica. Do not configure read/write splitting at the Jaeger layer if the backend or storage extension does not support that model.

## 10. Flow-based troubleshooting workflow

When an incident occurs, classify symptoms first to avoid inspecting the wrong component.

### No new traces visible, but old traces still open

Likely an issue on the write path or ingestion delay. Check application OTLP exports, receiver, processors, storage exporter, queues/retries, and backend write permissions. Verify the query time range covers trace start times and sampling policies did not drop requests.

### UI/API unreachable, yet applications still export

Check query Pods, query Service, Ingress/gateway, DNS, TLS, authentication, and storage reader connectivity. If ingest and storage are healthy, new traces may still be persisted during the query outage.

### Both reads and writes fail

Prioritize checking shared dependencies: storage backend, DNS/networking, credentials, certificates, nodes/zones, and infrastructure services. Check whether the backend is refusing connections, out of disk, or overloaded. Separating ingest and query does not shield either path from a failing shared backend.

### Slow only when many people investigate

Check concurrency, query latency, time ranges, result sizes, query Pod CPU/memory, and storage read latency. Cap queries, reduce polling, or scale query if storage still has headroom. Never scale query endlessly when storage is already the bottleneck.

## 11. Design principles to remember

- Clearly distinguish OTLP ingest from HTTP query: the two flows have different purposes, protocols, and load profiles.
- Combine components where appropriate for small environments; separate ingest and query when scaling or blast-radius containment is needed.
- Enable only role-appropriate components in Jaeger v2 configuration; avoid accidentally running every function on every workload.
- Create dedicated Services, NetworkPolicies, access permissions, and resource budgets for ingest and query.
- Treat storage as a shared dependency capable of impacting both reads and writes; design HA and recovery for the backend.
- Govern queues, retries, and backpressure; verify whether your actual exporter supports those features and whether queues are persistent.
- Use replicas, topology spread, PDBs, and well-tuned probes to minimize disruption from Pod or node failures.
- Monitor ingest, query, and storage metrics separately; validate failure domains through controlled testing.

Separating read and write traffic makes Jaeger v2 more flexible to operate: ingest focuses on receiving and persisting spans, while query focuses on serving users and APIs. When both roles have independent resources, endpoints, and lifecycles, failures on one side rarely spill over to the other. Nevertheless, overall system availability still rests on storage and shared infrastructure. Good design pairs workload separation with backend protection, per-path observability, and testing how the system degrades when a component fails.
