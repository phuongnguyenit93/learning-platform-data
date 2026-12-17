# Scaling Collectors and Queries Independently by Read and Write Load

Jaeger v2 can deploy trace ingestion and writing roles separately from query roles. When splitting these two paths into separate Deployments, operations teams can scale collector replicas based on OTLP rate and write-path capacity, while scaling query replicas based on user count, search requests, and read-path latency. Both roles still use the same Jaeger v2 distribution and the same logical storage backend according to their respective configurations.

Independent scaling prevents dashboard query loads from competing for CPU and memory with trace ingestion in the same group of Pods. However, splitting Deployments does not automatically give storage more capacity. Scaling out collectors increases the write rate the backend must handle; scaling out queries increases concurrent queries and read load. Storage, network, indices, connection pools, and sampling policies still govern overall capacity.

This article focuses on organizing ingest/collector and query into two workload groups, measuring read/write load, configuring Kubernetes, scaling horizontally, handling tail sampling, and verifying after rollout.

## 1. Distinguishing Write Load and Read Load

Jaeger v2 is built on the OpenTelemetry Collector. Applications instrumented with the OpenTelemetry SDK send traces over OTLP to receivers. The collector pipeline receives and processes spans, and the storage exporter writes data to the backend. Jaeger Query reads data from the backend to search traces, fetch span details, and serve the UI/API.

The two paths have different load characteristics:

| Processing path | Key components | Load type | Signals to monitor |
| --- | --- | --- | --- |
| Write path | OTLP receiver, processors, storage exporter | Spans/second, write batches, connections, and retries | Receiver throughput, rejected spans, export errors, queues, memory, storage write latency |
| Read path | Jaeger Query, query API/UI, storage read | Queries/second, concurrent queries, search time range | Request rate, query latency, timeouts, API errors, storage read latency |
| Shared dependency | Storage backend, network, credentials | Both reads and writes share resources | CPU, IOPS, disk, connection pool, index lag, cache, and capacity |

A system can bottleneck on the write path even while Query still responds quickly; for instance, the storage exporter retries and its queue grows. Conversely, ingest can remain stable while trace queries slow down due to indexing or broad searches. Measuring each path separately helps identify which group needs scaling.

## 2. Architecture for Separating Collector and Query

Jaeger v2 uses one primary Jaeger binary/image. Roles are enabled by configuring the corresponding components and services. You can run roles in a single process for small environments, or deploy two Pod groups with separate configurations when independent scaling is required.

~~~mermaid
flowchart TB
    APP[OpenTelemetry Applications] -->|OTLP gRPC / HTTP| OTLP[OTLP Service]
    subgraph INGEST[Collector / ingest group]
      OTLP --> C1[Collector replica 1]
      OTLP --> C2[Collector replica 2]
      OTLP --> C3[Collector replica N]
      C1 -->|Storage exporter| S[(Shared trace storage)]
      C2 -->|Storage exporter| S
      C3 -->|Storage exporter| S
    end
    subgraph QUERY[Query group]
      UI[Users / dashboards] --> QSvc[Query Service]
      QSvc --> Q1[Query replica 1]
      QSvc --> Q2[Query replica 2]
      QSvc --> Q3[Query replica N]
      Q1 --> S
      Q2 --> S
      Q3 --> S
    end
~~~

In this model:

- The OTLP Service routes telemetry only to collector replicas.
- Collector replicas run the traces pipeline: receiver, processors, and storage exporter.
- The Query Service routes UI/API requests to query replicas.
- Query replicas read the same logical storage backend that collectors write to.
- Storage is a shared dependency and must be sized for combined read and write load.

Using the same Jaeger v2 image does not mean both Deployments use the same configuration file. The collector config needs OTLP receivers, necessary processors, and the storage exporter enabled. The query config needs the storage extension and query extension enabled. If a process only runs query, it does not need to open OTLP listeners unless specifically required by the architecture.

Do not point the query Service at collector replicas or the OTLP Service at query replicas. Separating Services by role helps scope ports, network policies, and HPA to each load type.

## 3. Designing Configurations for Each Role

### 3.1. Collector / Ingest Configuration

The collector needs OTLP receivers, resource-protection processors, and a storage exporter. Simplified structural example:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        # Declare backend according to the Jaeger release storage plugin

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
  jaeger_storage_exporter:
    trace_storage: primary

service:
  extensions: [jaeger_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

This is an illustrative structure. Backend fields, processor fields, and component IDs must match the exact Jaeger v2 release/image in use. The collector role does not need to enable the query extension if it does not serve queries.

### 3.2. Query Configuration

The query role needs to declare the storage backend and enable the query extension:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        # Same logical backend and connection details compatible with ingest
  jaeger_query:
    storage:
      traces: primary

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

A real configuration may also need endpoints, TLS, authentication, UI options, and supporting components. The mandatory requirement is that `jaeger_query.storage.traces` references the exact logical backend used by the collector's storage exporter. If the collector writes to `primary` while query reads another backend, data can be written successfully yet never appear in the Jaeger UI.

If using separate credentials for reads and writes, confirm the storage plugin supports that permission split. Do not assume every backend or Jaeger release supports two independent credentials in the same extension config.

### 3.3. Keeping Shared Configuration Controlled

Certain values should remain consistent across both roles:

- Backend type and logical backend name.
- Endpoints, TLS trust chains, and authentication mechanisms.
- Schema/indices or keyspace in use.
- Tenant mapping and authorization policies.
- Resource/attribute conventions required for searching.

Ingest-only settings like OTLP listeners, batching, and memory limiter belong only in the collector. Query-only settings like HTTP UI/API listeners, query timeouts, and query limits belong only in query. Maintain two separate configuration files, but validate them as a pair to prevent storage reference drift.

## 4. Separating Kubernetes Deployments and Services

Create two independent Deployments using the same pinned Jaeger v2 image, mounting role-specific configurations. Example resource map:

| Kubernetes resource | Role | Pod selection by label |
| --- | --- | --- |
| jaeger-collector Deployment | Receives OTLP and writes traces | app: jaeger-collector |
| jaeger-collector-otlp Service | Exposes internal OTLP endpoint | app: jaeger-collector |
| jaeger-query Deployment | Queries storage and serves UI/API | app: jaeger-query |
| jaeger-query-http Service | Exposes Query HTTP/UI | app: jaeger-query |
| jaeger-collector-config ConfigMap | YAML for collector role | Mounted into collector |
| jaeger-query-config ConfigMap | YAML for query role | Mounted into query |

Abbreviated Deployment manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-collector
  namespace: observability
spec:
  replicas: 3
  selector:
    matchLabels:
      app: jaeger-collector
  template:
    metadata:
      labels:
        app: jaeger-collector
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:<pinned-version-or-digest>
          args: ["--config=/etc/jaeger/config.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
          volumeMounts:
            - name: config
              mountPath: /etc/jaeger
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: jaeger-collector-config
~~~

The Query Deployment uses its own configuration and the HTTP/UI port declared in the query config:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-query
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: jaeger-query
  template:
    metadata:
      labels:
        app: jaeger-query
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:<pinned-version-or-digest>
          args: ["--config=/etc/jaeger/config.yaml"]
          ports:
            - name: query-http
              containerPort: 16686
          volumeMounts:
            - name: config
              mountPath: /etc/jaeger
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: jaeger-query-config
~~~

These examples are deployment skeletons, not complete production manifests. Verify config flags, default ports, command/entrypoint, and UI/API configuration according to the exact Jaeger image release. If the image has a different default entrypoint or args, do not override them without verifying. Add resource requests/limits, `securityContext`, probes, TLS/Secret mounts, ServiceAccount, NetworkPolicy, and PodDisruptionBudget appropriate for your environment.

OTLP Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-collector-otlp
  namespace: observability
spec:
  selector:
    app: jaeger-collector
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
~~~

Query Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-query-http
  namespace: observability
spec:
  selector:
    app: jaeger-query
  ports:
    - name: http
      port: 16686
      targetPort: query-http
~~~

If the query UI is exposed via an ingress, point the ingress to `jaeger-query-http`. The OTLP Service should stay internal and accept traffic only from authorized workloads/gateways.

## 5. Scaling Collector by Write Load

Collector load depends on spans/second, span size, attribute/event counts, sampling rate, batch size, and storage write speed. Scale replicas up when CPU, memory, receiver throughput, or exporter queues indicate the collector is the bottleneck.

### 5.1. Scaling Replicas and OTLP Distribution

The Collector Deployment can scale horizontally by increasing Pod count. The OTLP Service distributes connections across ready Pods. However, with OTLP/gRPC, clients typically maintain long-lived HTTP/2 connections; a single connection can keep sending many batches to the same backend Pod. Therefore, adding replicas does not guarantee load will be balanced immediately.

To distribute load more evenly:

- Check client connection counts and per-replica request/byte distribution.
- Use client-side load balancing or a gRPC-aware L7 gateway when needed.
- Ensure readiness probes remove unready Pods from endpoints.
- Account for connection draining and graceful shutdown during rollouts.
- Check network topology and storage connection limits.

With OTLP/HTTP, shorter connections can allow the Service to distribute requests more flexibly, though effectiveness still depends on keep-alive, client behavior, and ingress/load balancers.

### 5.2. Tuning Processors and Exporters

Before scaling indefinitely, measure processing and export times. The batch processor groups spans to reduce per-request overhead to the backend. Oversized batches can increase memory usage and wait times. The memory limiter protects the process when memory climbs, but does not increase storage capacity.

If the exporter supports a sending queue and retries, monitor queue size, enqueue failures, and export failures. An in-memory queue is not durable across restarts. During storage outages, collector replicas can run out of memory or reject telemetry. If higher fault tolerance is required, evaluate a persistent queue or message broker suited to your architecture; test replay behavior and trace affinity.

### 5.3. Tail Sampling and Trace Affinity

Tail sampling needs to observe enough spans of a trace before deciding whether to keep or drop it. If spans with the same Trace ID are sent to multiple collector replicas with no shared state, each replica may only see part of the trace and make wrong decisions.

When using tail sampling, you need a routing layer keyed by Trace ID so all spans of the same trace reach the same sampler instance, or a sampling architecture supported by your Jaeger/Collector release documentation. Standard collector scaling via round-robin Service does not automatically guarantee trace affinity. When changing sampler replica counts, evaluate state distribution, decision wait times, and in-memory traces.

If using only head sampling at the SDK, the decision is made early and downstream spans typically follow trace flags. In that case, collector scale-out is simpler, though you cannot retroactively keep a trace only after detecting a slow request if the head sampler already dropped it at the start.

## 6. Scaling Query by Read Load

Query replicas serve trace searches, span detail fetches, service/operation lookups, and other UI/API requests provided by the release. As user counts, dashboard refreshes, or automation grow, query CPU, memory, and storage connection counts can rise.

### 6.1. Scaling Query Independently

Increase `jaeger-query` replicas without changing collector replica counts. The query Service continues routing requests to ready Pods. If the query role stores no local user state and all replicas read the same backend, horizontal scaling is generally simpler than for the ingest role.

Still, inspect any release-specific local caches or state. If caches live in each replica's memory, cache hit rates and warm-up behavior can differ across Pods. Do not assume adding query Pods scales performance linearly.

### 6.2. Limiting Broad Queries

A search over a long time range, multiple services, or high-cardinality attributes can consume far more storage resources than opening a single trace by ID. To protect the query path:

- Limit default time ranges and returned result counts.
- Use stable route/service names; avoid operation names containing dynamic IDs.
- Evaluate indexing for frequently searched attributes.
- Control dashboard refresh frequency and automated queries.
- Set timeouts and concurrency limits if supported by the query component/backend.
- Enforce authentication, tenant scoping, and rate limiting at the gateway/API layer.

### 6.3. Query Cache and Storage Read Path

If the release or backend supports caching, measure hit rate, eviction, and memory before increasing cache size. Caching does not replace proper indexing or storage read capacity. With backends supporting read replicas, you can separate read and write endpoints, but verify consistency, replication lag, and whether the Jaeger storage driver supports that topology.

Query scale-out can increase total connections and queries hitting storage. If storage read latency climbs alongside query replica count, the bottleneck may be the backend rather than Query CPU.

## 7. Storage Is the Shared Limit

Separating collector and query isolates resources at the application tier, but both may still share the same storage cluster. Higher collector write throughput can increase merges/indexing, WAL, compaction, and disk I/O. Higher query concurrency can increase cache misses, segment scans, and read I/O.

Monitor storage from both directions:

| Signal | Meaning for write path | Meaning for read path |
| --- | --- | --- |
| Write latency / indexing latency | Exporter slows down, queue grows | Newly indexed data may appear late in queries |
| Read latency | May contend for I/O with writes | Query UI/API slows down |
| CPU and disk utilization | Ingest exceeds indexing/flush capacity | Search and fetch contend for resources |
| Connection pool | Collector exporter may wait for connections | Query replicas may exceed connection limits |
| Shard/partition count | Too many partitions increase write overhead | Broad query fan-out and result merging |
| Retention/disk usage | Writes may be throttled near disk capacity | Larger indices make queries more expensive |

Do not scale collector or query if storage is already saturated without addressing the root cause. Optimize schema/indices, retention, shards/partitions, connection pools, read/write tiers, or expand backend capacity per storage vendor documentation.

## 8. Autoscaling with Kubernetes

### 8.1. Horizontal Pod Autoscaler for Collector

HPA can scale collectors using CPU utilization or custom/external metrics. CPU is a simple signal, but does not fully reflect queue backlogs or exporter latency. For the write path, consider custom metrics such as spans received per second, exporter queue utilization, rejected spans, or combined CPU/memory.

CPU-based HPA example:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: jaeger-collector
  namespace: observability
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: jaeger-collector
  minReplicas: 2
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 30
    scaleDown:
      stabilizationWindowSeconds: 300
~~~

This is a starting policy example. Min/max values and targets must be grounded in benchmarks, cluster quotas, and storage capacity. Container `resources.requests.cpu` must be set for HPA to compute utilization. Do not rely on CPU target as the sole signal when the bottleneck is network, storage, or queues.

### 8.2. HPA for Query

Query can use CPU, request rate, in-flight requests, or latency if provided by a metrics adapter. CPU HPA example:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: jaeger-query
  namespace: observability
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: jaeger-query
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 30
    scaleDown:
      stabilizationWindowSeconds: 300
~~~

Query HPA must be tuned independently of collector HPA. If storage is under heavy load, adding query replicas can worsen the situation. Set a lower `maxReplicas` or use custom metrics that account for storage saturation.

### 8.3. Controlled Scale-Down and Shutdown

Scaling down collectors can drop OTLP connections or stop processes while batches are waiting to export. Configure an appropriate termination grace period, use readiness to stop receiving traffic before shutdown, and verify exporter shutdown/flush behavior. Flush and queue persistence behavior depends on the component; do not assume every in-memory span will be written in time.

Query scale-down must remove the Pod from Service endpoints before finishing active requests. Use readiness probes and graceful termination to reduce 5xx errors during rollouts or autoscaling.

## 9. Resource Allocation and Availability

Each role needs requests/limits based on its own benchmarks. Collectors are typically sensitive to CPU, memory, and network when receiving/exporting spans; Query is sensitive to CPU, memory, and storage latency when handling searches/fetches. Do not copy a single resource profile across both Deployments.

Principles:

- Set requests reflecting normal load as the baseline for scheduling and HPA.
- Set memory limits high enough to avoid OOM while still protecting the node; configure the Collector's internal memory limiter to match container limits.
- Monitor CPU throttling, GC/memory pressure, and restart counts.
- Use topology spread or pod anti-affinity to avoid placing all replicas on one node/zone.
- Use PodDisruptionBudgets to limit simultaneous replica disruptions.
- Configure readiness/liveness probes against endpoints actually exposed by the release.
- Restrict ServiceAccount permissions and network access per role.

A PDB does not replace capacity planning: if there are only two replicas and one is consistently overloaded, a PDB can still permit disruptions that cause severe impact. Maintain enough headroom so that losing one replica leaves the remaining pool able to handle expected load.

## 10. Independent Read and Write Load Testing

Benchmarks must separate the two load types to pinpoint which path is the bottleneck. Use synthetic traces and test datasets; do not generate heavy load directly against production without a plan.

### 10.1. Testing the Write Path

1. Start with a small number of collector replicas and a known OTLP spans/second rate.
2. Step up load incrementally; record throughput, CPU, memory, exporter queues, export errors, and storage write latency.
3. Increase collector replicas while keeping query replicas and the workload constant.
4. Compare throughput and latency before/after scale-out.
5. Monitor storage to identify when the backend becomes the bottleneck.
6. Simulate a rollout or loss of one collector replica to observe retries, load redistribution, and lost/rejected data.
7. If using tail sampling, test trace affinity and the rate of traces missing spans.

### 10.2. Testing the Read Path

1. Load a trace dataset whose size and distribution resemble expected workloads.
2. Generate queries by Trace ID, service/operation, and time range.
3. Increase query client concurrency while keeping collector replicas and write workload steady.
4. Record request rate, p50/p95/p99 latency, timeouts, CPU, memory, and storage read latency.
5. Increase query replicas while keeping the workload constant to measure gains.
6. Test wide queries and dashboard refreshes to identify storage/index limits.
7. Confirm query replicas return consistent results matching retention and replication models.

### 10.3. Test Matrix

| Test | Collector replicas | Query replicas | Objective |
| --- | ---: | ---: | --- |
| Baseline | 2 | 2 | Record initial load and latency |
| Write scale-out | 4, then 6 | 2 | Measure ingest capacity when scaling collectors only |
| Read scale-out | 2 | 4, then 6 | Measure query capacity when scaling queries only |
| Mixed workload | Vary each group separately | Vary each group separately | Find storage saturation point |
| Replica failure | Remove one collector/query | Keep the other group | Verify fault tolerance and graceful shutdown |
| Storage pressure | Fixed replicas | Fixed replicas | Measure backpressure and impact on both paths |

Record image digest, config revision, storage version, node type, resource requests/limits, sampling policy, and dataset for every benchmark run. Without holding these factors constant, results across runs are hard to compare.

## 11. Operational Signals and Alerting

Exact metric names may vary by Jaeger v2 release and Collector components. Inspect the metrics endpoint of the running binary and confirm labels and units before building dashboards/alerts. Do not assume metric names from another Collector build exist in your Jaeger image.

| Group | Metrics/symptoms | Alert when |
| --- | --- | --- |
| Collector receiver | Request/accepted spans, refused/rejected spans | Throughput drops abnormally or rejections rise |
| Collector processor | Dropped spans, memory limiter activation | Data is dropped or memory pressure persists |
| Collector exporter | Export failures, retries, queue size/capacity, export latency | Queue approaches capacity or write errors rise |
| Collector Pod | CPU, memory, throttling, restarts | Saturation or repeated restarts |
| Query API | Request rate, p95/p99 latency, 5xx, timeouts | Latency or errors breach SLO |
| Query Pod | CPU, memory, concurrency | Sustained high load or OOM |
| Storage | Read/write latency, connection errors, disk, IOPS, indexing lag | Backend becomes a bottleneck or nears capacity |
| End-to-end | Ingest-to-query visibility delay, trace completeness | Traces appear late or miss spans |

Alert on trends and SLOs rather than arbitrary single thresholds. For instance, continuously rising queues paired with increasing export latency signal that the write path cannot keep up with storage. Rising Query p99 alongside rising storage read latency indicates investigating the backend or query shape before adding replicas.

## 12. Common Issues When Scaling Independently

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Adding collectors does not raise throughput | Storage is saturated, gRPC connections stick to a few Pods, or CPU is not the bottleneck | Measure per-Pod load, storage write latency, and connection distribution |
| Exporter queue grows after scale-out | Storage cannot keep up with aggregate write speed | Optimize backend, batch/concurrency, and control ingest rate |
| Tail-sampled traces miss spans | Spans of the same trace hit multiple sampler replicas | Route by Trace ID or use a suitable sampling design |
| Adding query replicas does not lower p99 | Storage read/index is the bottleneck or queries are too broad | Optimize indices/queries and backend capacity |
| Query timeouts after scaling collectors | Write workload contends with reads in storage | Check read/write I/O, backend tier, and ingest limits |
| Collector Pod OOM on scale-down | Unflushed batches/queues or misconfigured memory limiter | Graceful shutdown, tune queue/batch, and add memory headroom |
| UI intermittently finds traces | Query replicas have inconsistent backend/config or storage visibility lag | Match configs/digests and check consistency/index lag |
| HPA oscillates continuously | Noisy metrics, stabilization too short, or brief spikes | Adjust stabilization, scaling policies, and metric windows |
| One replica receives most OTLP | Long-lived gRPC connections or L4 load balancing | Use gateway/client-side balancing and inspect connection reuse |
| Rollouts cause 5xx spikes | Pods terminated before requests finish or wrong readiness | Graceful termination and proper probes |

## 13. Rollout Procedure

Changing replica counts or separating roles should follow a sequence:

1. Verify the Jaeger image digest, collector/query configs, and running storage backend.
2. Check that collector and query reference the same logical backend.
3. Deploy the separate query role in staging; verify API/UI and storage permissions.
4. Deploy the separate collector role; send OTLP traces and confirm traces are written.
5. Create dedicated Services for OTLP and Query; verify selectors match only the intended Pod role.
6. Set resource requests/limits, probes, PDB, topology spread, and NetworkPolicy.
7. Run independent write and read benchmarks to establish baselines.
8. Enable HPA or scale replicas in increments while monitoring storage and end-to-end visibility.
9. Test graceful shutdown, retries, tail sampling affinity, and single-Pod loss behavior.
10. Canary the new configuration before rolling out across the full workload.
11. Document the rollback plan including replica counts, image digest, ConfigMap revision, and storage compatibility.

When splitting roles from an all-in-one Deployment, migrate traffic one path at a time. First route query traffic to the new Query Service and verify searches; then shift OTLP traffic to the new collector Service. Scale down or stop the old Deployment only after both paths are working and no dependent traffic remains. Avoid switching both ingest and query simultaneously unless both streams are fully observable.

## 14. Design and Operations Checklist

- [ ] Collector and Query are deployed as separate Deployments/roles when independent scaling is needed.
- [ ] Both use a pinned Jaeger v2 image and release-compatible configurations.
- [ ] Collector enables OTLP receivers, processors, and required storage exporter.
- [ ] Query enables the storage extension and query extension.
- [ ] Collector exporter and Query read the same logical backend.
- [ ] OTLP Service selects only collector Pods; Query Service selects only query Pods.
- [ ] Ports, TLS, authentication, and NetworkPolicies match each role.
- [ ] Requests/limits are benchmarked separately for collector and query.
- [ ] HPA uses appropriate metrics; CPU is not the sole signal if queues/storage are the bottleneck.
- [ ] Tail sampling has verified trace affinity or a distributed state architecture.
- [ ] Storage is sized for combined write and read load; read/write latencies are monitored.
- [ ] Readiness, graceful shutdown, PDB, and topology spread are configured.
- [ ] Write scale-out and read scale-out have been benchmarked independently.
- [ ] Replica loss, storage pressure, and rollouts have been tested.
- [ ] Canary, rollback plan, and release records exist for every change.

## 15. Operational Conclusion

Splitting collector and query into independent workload groups enables Jaeger v2 to respond more effectively to two distinct load patterns. Collectors can scale with OTLP volume and write capacity; Query can scale with concurrency and query complexity. This separation only pays off when both roles share consistent storage configurations, Services route accurately, resources are measured separately, and storage still has sufficient headroom.

Treat storage as a shared dependency, verify trace affinity when using tail sampling, and measure both write latency and read latency before scaling replicas. A good scaling design does not merely increase Pod counts; it proves improvements in throughput, latency, trace completeness, and fault tolerance in repeatable benchmarks.
