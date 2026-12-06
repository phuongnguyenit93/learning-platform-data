# Correlating Signals Across Application, Workload, Node, and Release

## Why Correlate Signals Across Multiple Layers?

A service running on Kubernetes traverses multiple layers: requests reach the application, the application runs inside a Pod's container, the Pod is placed on a node, and cluster controllers maintain desired state. When latency rises or requests fail, looking solely at a node CPU dashboard or application logs is usually not enough to find the root cause.

For example, an API's p95 latency spikes after a release. The new code might be generating slow database queries; a group of Pods might be CPU-throttled; a node might be under memory pressure; DNS or networking might have issues; or the scheduler might have placed new Pods onto a different node group. If metrics, logs, traces, and Kubernetes events do not share common identifying context, operators struggle to connect the clues into a causal chain.

System observability is the ability to infer internal state from the data the system emits. In container orchestration environments, signals need to be correlated across these layers:

- **Application and service:** request rate, errors, latency, queues, database connections, and per-request traces.
- **Kubernetes workload:** Deployment, StatefulSet, Job, Pod, container, rollout, restarts, and Ready state.
- **Node and infrastructure:** CPU, memory, disk, network, pressure conditions, and kubelet/runtime health.
- **Release version:** image version/digest, release ID, commit, and rollout timestamp.
- **Control plane:** scheduler, controllers, API server, admission, and related events.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to design consistent identifier tagging for telemetry, collect signals across layers, and trace an incident from application symptoms down to the workload, node, or release causing the issue.

## Four Commonly Used Signal Types

An observability platform typically combines metrics, logs, traces, and events. Each type answers a different question.

| Signal | Question answered | Examples in Kubernetes |
| --- | --- | --- |
| Metrics | What is rising, falling, or crossing a threshold over time? | Request rate, p95 latency, CPU usage, memory working set, Pod restart count |
| Logs | What did a process record at a specific point in time? | Exceptions, database connection errors, startup messages, container logs |
| Traces | Which services and operations did a request pass through? | Gateway → API → database, duration of each span and slow dependencies |
| Events | What did Kubernetes perform or record? | FailedScheduling, BackOff, Pulled, Killing, ScalingReplicaSet |

**Profiles** can be added to see where CPU or memory is consumed inside a process. Profiling helps pinpoint CPU-intensive functions or heavy memory allocations, though it requires dedicated tooling and collection policies.

### Metrics: Measuring Trends and Impact

Metrics are timestamped measurements aggregated over time. Key application indicators typically include the four golden signals:

- **Traffic:** requests or messages processed per second.
- **Errors:** failure rate, errors by code or exception type.
- **Latency:** processing duration, typically tracked by percentiles such as p50, p95, and p99.
- **Saturation:** resource or queue fullness, such as CPU throttling, memory pressure, connection pool utilization, and queue depth.

At the Kubernetes layer, metrics add desired/current replicas, Ready Pods, restarts, Pending Pods, CPU/memory usage, node capacity, and PVC usage. When reading a metric, distinguish whether it represents usage, request, limit, or capacity. For instance, CPU usage below limit does not guarantee a Pod is free from throttling; quotas and CPU requests also affect how the scheduler places Pods.

Metrics help detect incidents and compare across time. However, an aggregate metric alone usually cannot tell which specific request caused latency; you need to drill down into logs and traces.

### Logs: Recording Events and Error Context

Logs describe what happened inside a process. Applications should emit structured logs, typically JSON, rather than unstructured prose. Common fields enable cross-system querying:

- timestamp and severity;
- service name, service version, and environment;
- cluster, namespace, Pod, container, and node;
- trace ID, span ID, and request ID if available;
- normalized operation or route;
- error type and error message stripped of sensitive data.

The container runtime typically writes stdout/stderr, and kubelet manages log files on the node according to rotation policies. `kubectl logs` reads container logs via the node; centralized logging systems typically use a node agent or collector to ship logs to a backend. Do not rely on log files inside a container as long-term storage because Pods can be replaced and local logs can rotate or be lost.

### Traces: Following the Path of a Request

A distributed trace represents a single request across multiple services or components using parent/child spans. Each trace has a trace ID; each span has a span ID. If applications propagate trace context via HTTP headers or message metadata, operators can open a trace and see which operation consumed time.

Example of an order placement request:

~~~text
Trace: POST /orders
  gateway.receive_request       12 ms
  order-api.validate_order      18 ms
  inventory.reserve_stock      240 ms
    inventory-db.query         218 ms
  payment.authorize             95 ms
  order-api.write_order         32 ms
Total                           397 ms
~~~

The trace reveals that most of the time was spent in the database query inside the inventory service. Metrics might show inventory p95 rising; logs might explain a query timeout; the trace ties the operations together within that exact request.

Not every request needs a full trace stored. Sampling controls costs, but you must retain enough samples for errors, high latency, and critical flows. Tail-based sampling can select traces after observing all spans; head-based sampling decides early at the start of the request and consumes fewer resources.

### Events: Understanding Control Plane Changes

Kubernetes Events record occurrences such as the scheduler failing to find a node, image pull failures, failed probes, volume mount errors, or controllers changing replica counts. Events have retention limits and detail levels depending on cluster configuration; they do not replace logs or audit logs.

You can inspect events by namespace and time:

~~~bash
kubectl get events -A --sort-by=.lastTimestamp
kubectl describe pod <pod-name> -n <namespace>
kubectl describe node <node-name>
kubectl rollout history deployment/<name> -n <namespace>
~~~

During an investigation, align event timestamps with metrics and logs. For example, Pod restarts occurring at the same time a node reports `MemoryPressure` suggest node memory exhaustion; however, check the exit reason and container status to confirm whether it was `OOMKilled`.

## Common Identifiers to Correlate Layers

Signal correlation starts with a consistent set of attributes/labels. Distinguish identities for the service, workload, instance, and infrastructure.

| Attribute | Example | Used to |
| --- | --- | --- |
| cluster | prod-ap-southeast-1 | Distinguish Kubernetes clusters |
| namespace | commerce-prod | Separate environments and ownership |
| workload kind/name | Deployment/order-api | Identify the controller managing Pods |
| service.name | order-api | Identify the service at the application level |
| service.namespace | commerce | Group services by application domain |
| deployment.environment.name | production | Distinguish dev, staging, and production |
| service.version | 3.2.0 | Compare application versions |
| Pod name / UID | order-api-7c8d... | Drill down to a specific instance |
| container.name | api | Distinguish containers within a Pod |
| node.name | worker-07 | Relate workload to node |
| image digest | sha256:... | Identify the exact running image |

OpenTelemetry defines semantic conventions for resource attributes such as `service.name`, `service.version`, `deployment.environment.name`, and Kubernetes attributes such as `k8s.cluster.name`, `k8s.namespace.name`, `k8s.pod.name`, and `k8s.node.name`. Convention names and stability status can change across library versions; pin a conventions version and standardize it in your telemetry pipeline.

### Distinguishing Service, Workload, and Instance

A service may be deployed by a Deployment, a StatefulSet, or multiple different workloads. A Deployment may create multiple ReplicaSets across rollouts. Each Pod is an ephemeral instance; its name and UID change when replaced. A node is where a Pod runs, not the identity of the application.

Therefore, do not use Pod name as the service identifier. A useful relational hierarchy is:

~~~text
cluster
  └── namespace
       └── workload (kind + name)
            └── Pod (name + UID)
                 ├── container
                 └── node

service.name + service.version
  └── linked to the workload and Pod instances serving the service
~~~

When a Pod is replaced, `service.name` and workload name remain stable; Pod UID distinguishes old and new instances. When a service spans multiple workloads, include `workload.kind` and `workload.name` attributes to trace back to the specific controller.

### Version Identifiers Must Be Immutable

An image tag like `latest` is insufficient for investigating a release because the tag can point to different contents over time. Use explicit version tags and record the actual image digest. You can record the release ID or commit SHA in annotations/labels and telemetry resources.

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce-prod
  labels:
    app.kubernetes.io/name: order-api
    app.kubernetes.io/version: "3.2.0"
    platform.example.com/team: commerce
  annotations:
    platform.example.com/release-id: "rel-2026-12-02.4"
    platform.example.com/git-revision: "a1b2c3d4"
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: order-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: order-api
        app.kubernetes.io/version: "3.2.0"
        platform.example.com/team: commerce
    spec:
      containers:
        - name: api
          image: registry.example.com/commerce/order-api:3.2.0
~~~

The example uses placeholder version and release ID values. Pipelines should populate these values with actual build and release metadata. For exact traceability, collect `imageID`/digest from container status rather than relying solely on the image tag in the spec. Git revision fits logs/traces or deployment metadata; avoid putting every commit SHA into labels of high-volume metrics if it creates excessive time series.

## Designing a Telemetry Pipeline for Kubernetes

A typical architecture collects data from applications, nodes, and the Kubernetes API, then enriches metadata and routes it to the appropriate backends.

~~~mermaid
flowchart LR
    App[Application instrumentation] --> OTEL[OpenTelemetry Collector]
    Pod[Container stdout/stderr] --> Agent[Node log agent]
    Kubelet[Kubelet / cAdvisor] --> Prom[Prometheus]
    KSM[kube-state-metrics] --> Prom
    Node[Node exporter] --> Prom
    Events[Kubernetes Events] --> Agent
    Agent --> Logs[Log backend]
    OTEL --> Metrics[Metrics backend]
    OTEL --> Traces[Trace backend]
    Prom --> Dash[Dashboards and alerts]
    Metrics --> Dash
    Logs --> Dash
    Traces --> Dash
~~~

Common components:

- **Application instrumentation:** metrics and tracing libraries in the application, such as the OpenTelemetry SDK.
- **OpenTelemetry Collector:** receives OTLP, batches, enriches metadata, and exports telemetry.
- **Prometheus:** scrapes metrics from applications and exporters; can remote-write to long-term storage.
- **kube-state-metrics:** converts Kubernetes object states into metrics, such as desired replicas, ready replicas, Pod phase, and container restarts.
- **Node exporter:** provides OS-level metrics such as CPU, memory, filesystem, and network.
- **Kubelet/cAdvisor metrics:** provide container resource measurements.
- **Log agent:** collects stdout/stderr and Kubernetes metadata from nodes.
- **Trace backend:** stores and queries distributed traces.
- **Dashboard/alerting:** combines signals to view service, workload, node, and release health.

These components are architectural examples, not defaults preinstalled in every cluster. Check API permissions, metrics endpoints, kubelet configuration, CNI, and security policies before deploying.

### Enriching Kubernetes Metadata

The Collector can add namespace, Pod, node, container, and labels from the Kubernetes API using a processor like `k8sattributes`. Metadata enrichment lets logs or traces identify the Pod instance even when the application does not know its node name.

An abbreviated illustrative configuration:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.node.name
        - k8s.deployment.name
  resource/cluster:
    attributes:
      - key: k8s.cluster.name
        value: prod-ap-southeast-1
        action: upsert
  batch: {}

exporters:
  otlp:
    endpoint: telemetry-backend.example.com:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [k8sattributes, resource/cluster, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [k8sattributes, resource/cluster, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [k8sattributes, resource/cluster, batch]
      exporters: [otlp]
~~~

This is an abbreviated illustrative configuration; endpoints, TLS certificates, discovery, namespace scope, and export settings must be tailored to each environment. For example, setting the cluster name with a resource processor per cluster configuration requires updating the value for each environment. A Collector running in Kubernetes needs a ServiceAccount with read-only RBAC for required metadata. Do not grant `cluster-admin` solely to enrich telemetry. If the Collector cannot identify the Pod from IP or connection context, configure resource detection or pass metadata from instrumentation appropriately.

### Standardizing Metadata Across Sources

One metric source might use the label `namespace` while another uses `k8s_namespace_name`, making it hard for dashboards to join data. Define standard attribute names and map them in the collector or ingestion pipeline.

Example convention:

| Concept | Proposed standard name | Source |
| --- | --- | --- |
| Cluster | k8s.cluster.name | Collector/resource detection |
| Namespace | k8s.namespace.name | Kubernetes metadata |
| Workload | workload.kind, workload.name | Enrichment or controlled labels |
| Service | service.name | Application instrumentation |
| Environment | deployment.environment.name | Deployment config/resource |
| Version | service.version | Build metadata |
| Pod | k8s.pod.name, k8s.pod.uid | Kubernetes metadata |
| Node | k8s.node.name | Kubernetes metadata |
| Image | container.image.name, container.image.tag, container.image.id | Container runtime metadata |

Not every backend supports direct joins across metrics, logs, and traces. Standardizing attributes at collection time ensures queries, dashboards, and alerts share consistent semantics.

## Metrics at Application, Workload, and Node Layers

A useful dashboard should flow from user-facing impact signals down to underlying technical layers.

### Application and Service

Core metrics:

- request count by service, normalized route, status class, and version;
- request duration histogram;
- error count/rate;
- in-flight requests;
- queue depth and oldest message age;
- database pool usage, query duration, and connection errors;
- retries and timeouts to dependencies.

Routes should use templates such as `/orders/{id}`, not raw URLs containing order IDs. Dynamic URLs inflate cardinality and may expose sensitive data.

Example PromQL query for 5xx error ratio:

~~~promql
sum(rate(http_server_requests_total{service="order-api",status=~"5.."}[5m]))
/
sum(rate(http_server_requests_total{service="order-api"}[5m]))
~~~

Metric and label names depend on instrumentation; the example assumes `http_server_requests_total` has `service` and `status` labels. Replace them with your system's actual names.

p95 latency by service and version, if the application emits a histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, version) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

If using OpenTelemetry histograms with Prometheus translation, metric or label names may differ. Verify metric exposition before copying queries into dashboards.

### Workload and Pod

Metrics from kube-state-metrics help compare desired state with actual state:

- Deployment desired replicas and available/ready replicas;
- StatefulSet ready replicas and current replicas;
- Pod count by phase;
- container restart count;
- Job status and active duration;
- HPA scaling events and current/desired replicas;
- PVC pending, bound, and requested capacity.

Example query for container restarts over 15 minutes:

~~~promql
sum by (namespace, pod, container) (
  increase(kube_pod_container_status_restarts_total[15m])
)
~~~

This example is useful for drill-down, though the `pod` label can generate many time series. Overview dashboards should group by namespace, workload, and container; expand to Pods only when investigating.

Comparing desired replicas to available replicas detects workloads lacking capacity. Exact metric names depend on the kube-state-metrics version and controller type being monitored.

### Node and Container Runtime

Node-level metrics help determine whether a workload is being affected by infrastructure:

- CPU usage by mode, load, and CPU throttling;
- memory available, working set, page faults, and pressure;
- filesystem usage, inodes, and disk latency;
- network throughput, drops, and errors;
- kubelet/runtime health;
- Node Ready condition and taints;
- pod capacity, allocatable resources, and requested resources.

Example node CPU busy percentage from node exporter:

~~~promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
~~~

Example container memory working set:

~~~promql
sum by (namespace, pod, container) (
  container_memory_working_set_bytes{container!=""}
)
~~~

Do not rely solely on CPU usage to conclude a node is overloaded. Cross-check CPU throttling, requests/limits, scheduler events, and Pod contention on the node. Similarly, high memory working set must be compared against limits and node available memory; `OOMKilled` can occur when a container hits its limit even if the node still has free memory.

## Logs and Traces Accessible from the Same Context

To pivot from dashboards to logs or traces, data must share correlation attributes. A JSON log record might look like:

~~~json
{
  "timestamp": "2026-12-02T10:15:30.120Z",
  "severity": "ERROR",
  "message": "Database query timed out",
  "service.name": "order-api",
  "service.version": "3.2.0",
  "deployment.environment.name": "production",
  "k8s.cluster.name": "prod-ap-southeast-1",
  "k8s.namespace.name": "commerce-prod",
  "k8s.pod.name": "order-api-7c8d9f6b8d-k2m4p",
  "k8s.container.name": "api",
  "k8s.node.name": "worker-07",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "error.type": "QueryTimeout"
}
~~~

Values are sample data. Never write passwords, tokens, cookies, payment details, or sensitive personal data to logs. A Request ID helps search logs in a single system, whereas a trace ID links spans across multiple services.

When viewing traces, include attributes such as:

- `service.name` and `service.version`;
- namespace, Pod, and node;
- HTTP method and normalized route;
- status code or error type;
- target dependency/service;
- database system and normalized operation;
- release ID or deployment metadata when comparing versions.

Do not include raw SQL with sensitive parameters, query strings containing tokens, or user payloads in span attributes. Record only enough information to identify the operation type and where slowness occurs.

### Trace Context Across HTTP and Message Queues

Over HTTP, services should accept and forward W3C Trace Context headers (`traceparent` and `tracestate`) via client/server instrumentation. With message brokers, the producer must attach context to message metadata and the consumer must restore context during processing. If a worker starts a new trace without linking to the original message, the task's execution path breaks.

A trace can span multiple services and timeframes. For asynchronous tasks, span links can be used when the relationship does not fit a simple parent/child tree, such as a batch job processing multiple independent messages.

### Exemplars Connecting Metrics to Traces

Histogram metrics show latency distributions. An exemplar can attach a trace ID to an observed sample, allowing operators to open a representative trace directly from a latency chart. Exemplars do not replace metric labels and are stored according to client/backend capabilities.

This approach avoids adding trace IDs to every metric time series, which would cause extreme cardinality growth. Using exemplars or dashboard links is a better way to drill down from metrics to traces.

## Correlating Workloads with Nodes

When a service dashboard shows only a subset of replicas failing, check which nodes those Pods are scheduled on. Pods can be affected by:

- Node NotReady or missed heartbeats;
- CPU contention or throttling;
- memory pressure and eviction;
- disk pressure or full filesystems;
- CNI, DNS, or node network path issues;
- kubelet/container runtime errors;
- slow or failing volume attach/mount operations.

A node dashboard should list running Pods, namespaces, workloads, CPU/memory requests, usage, and restarts. A Pod dashboard should link to node details, image digest, events, logs, and related traces.

You can start investigating with:

~~~bash
kubectl get pods -n commerce-prod -o wide
kubectl describe pod <pod-name> -n commerce-prod
kubectl describe node <node-name>
kubectl get nodes -o wide
kubectl get events -A --sort-by=.lastTimestamp
~~~

If all Pods of a service on the same node fail, the node or network path is a priority suspect. If only one version across multiple nodes fails, application or release configuration changes are more likely involved. Treat these as investigative hypotheses; confirm with timestamps, logs, traces, and events.

## Correlating Versions with Service Quality Changes

Every service dashboard should show which versions are running and when they were deployed. When latency or error rates change, compare before and after a release or between two versions running side by side.

Information to collect:

- `service.version` from build metadata;
- image tag and image digest;
- release ID;
- commit SHA;
- deployment start time or rollout revision;
- environment, cluster, and namespace;
- canary outcomes or rollout status.

Never use a label that takes a new value per request, user, or trace. Version can be used as an analysis dimension if the number of concurrent versions is controlled; commit SHA and release ID are often better suited for logs/traces or deployment metadata to avoid unnecessary cardinality.

Example query for error rate by version:

~~~promql
sum by (version) (
  rate(http_server_requests_total{service="order-api",status=~"5.."}[5m])
)
/
sum by (version) (
  rate(http_server_requests_total{service="order-api"}[5m])
)
~~~

If only version 3.2.0 exhibits a high error rate after rollout, drill down into traces/logs for that version, inspect the Pod template, image digest, and nodes running the new version. If all versions fail simultaneously, the cause may lie in a shared dependency or shared infrastructure.

### Canary and Before/After Comparisons

During a canary rollout, dashboards need to split traffic and SLOs by version or deployment cohort. Compare p95 latency, error ratio, saturation, and business success rate between canary and stable. Ensure both groups receive comparable traffic; if the canary only receives heavier requests, raw comparisons can lead to false conclusions.

Do not rely solely on CPU when deciding to roll back. A version with low CPU but rising business errors is still a bad release. Combine technical signals with business metrics such as order success rate or messages processed successfully.

## Cardinality: Keeping Query Performance and Costs Under Control

Every combination of metric labels creates a time series. Adding high-churn values such as user ID, request ID, trace ID, full URL, session ID, or commit SHA to metrics can cause time series counts to explode.

Guidelines for selecting dimensions:

- **Metrics:** use dimensions with finite, stable value sets such as service, environment, namespace, workload, status class, and active versions.
- **Logs:** can include Pod UID, request ID, trace ID, and release ID for investigation; still bound payload size and scrub sensitive data.
- **Traces:** use trace/span IDs designed specifically for per-request identification; control cost via sampling and retention.
- **Events:** use object reference, reason, namespace, and timestamp to locate related events.

Pod name can be useful for metric drilldown, but Pod churn creates series churn. For overview metrics, prefer grouping by workload and namespace. When hunting an anomalous Pod, use dashboard filters or query logs/traces to isolate the specific instance.

Monitor active series count, ingestion rate, dropped samples, log volume, trace sampling, and retention capacity. When cardinality spikes, identify which new label is generating many values and remove it or move it to logs/traces.

## Layered Dashboards to Navigate from Symptoms to Root Cause

An easy-to-use observability system should have linked dashboards sharing common filter variables for cluster, namespace, service, and version.

### Cluster and Node Dashboard

Displays:

- Ready and NotReady node counts;
- CPU, memory, disk, network, and pressure conditions;
- allocatable versus requests/limits;
- Pending Pods, evictions, and scheduling latency;
- kubelet/runtime health;
- PVC and storage health.

Goal: identify whether an incident affects the entire cluster, a node pool, or a single node.

### Namespace and Workload Dashboard

Displays:

- desired/available/ready replicas;
- Pod phase, restart count, and reason;
- CPU/memory usage versus requests/limits;
- HPA current/desired replicas;
- Job/CronJob success, failure, and duration;
- NetworkPolicy, PVC, and rollout status;
- top workloads by resource consumption.

Goal: identify which controller or workload is not reaching desired state and which Pods are affected.

### Service and Version Dashboard

Displays:

- traffic, error rate, latency percentiles, and saturation;
- business success rate;
- dependency latency and errors;
- queue depth, retries, and timeouts;
- breakdown by version/release;
- links from metrics to traces and logs;
- rollout timestamps and release annotations.

Goal: identify user impact, involved versions, and slow dependencies.

Do not cram every metric onto a single dashboard. Dashboards should share consistent filters and navigation links so operators can move from cluster to workload, and then to service and trace.

## Alerting Based on Impact and Signal Relationships

Good alerts should detect actionable impact rather than firing on every minor fluctuation. Examples:

- Service error ratio exceeds threshold over a sufficiently long window.
- p95 latency exceeds SLO while traffic volume is significant.
- Deployment fails to reach available replicas within the rollout window.
- Continuous container restarts or `OOMKilled` Pods.
- Node `NotReady`, `MemoryPressure`, or `DiskPressure`.
- PVC nearing full or failing to mount.
- Queue age rising while worker throughput drops.
- HPA hitting `maxReplicas` while request latency or queue depth continues climbing.

Alerts should include owner, severity, runbook, dashboard link, and service/namespace/cluster labels. Infrastructure alerts should only page when there is clear impact or imminent risk; for instance, brief node CPU spikes lasting a few seconds with no workload impact may only need to be recorded.

Use SLOs to prioritize alerts via error budgets. A single error or self-recovered Pod restart may not warrant a page, whereas sustained request failures and multiple replicas losing Ready state require immediate response.

## End-to-End Multi-Layer Incident Investigation Workflow

Suppose users report that the order API is slow after a release. Investigate in this order:

1. **Confirm impact:** check traffic, error ratio, p95/p99, and business success rate for the service.
2. **Isolate version:** compare stable and new versions, aligning with the rollout timestamp.
3. **Open slow traces:** find spans with high duration, target dependencies, and error types.
4. **Read correlated logs:** filter by trace ID, service version, Pod, and time.
5. **Inspect workload:** check Pod Ready status, restarts, CPU throttling, memory, HPA, and rollout events.
6. **Inspect node:** map affected Pods to nodes, pressure conditions, filesystems, networking, and kubelet.
7. **Inspect dependencies:** check latency/errors of databases, caches, brokers, or external services.
8. **Verify hypothesis:** use queries, events, or controlled tests to prove the cause.
9. **Recover and monitor:** roll back or update configuration per procedure; monitor signals until stable.
10. **Capture lessons learned:** link timeline, release ID, traces, dashboards, and remediation actions in the incident review.

The table below suggests how to combine signals:

| Symptom | Metrics to check | Logs/traces/events to check | Investigation direction |
| --- | --- | --- | --- |
| p95 rises on one version | Latency by service/version | Slow trace spans, error logs for that version | Code, config, or dependency call changes |
| Pod restarts increase on one node | Restarts, memory, CPU throttling, node pressure | Previous container logs, OOMKilled, kubelet events | Node, resource limits, or process bugs |
| Pods Pending after rollout | Pending count, allocatable, quota | FailedScheduling event, PVC events | Capacity, taints, affinity, quota, or storage |
| Errors rise across all versions | Error rate by service and dependency | Traces to dependencies, timeout logs | Database, network, DNS, or shared service |
| Queue age grows while API is healthy | Queue depth/age, worker throughput | Consumer logs, message traces, Job events | Worker capacity, poison messages, or broker |
| Only Pods on one node fail | Node and Pod metrics | Kubelet/CNI events, Pod logs | Node-local issue or network path |

## Practice: Connecting a Request to Pod, Node, and Release

Suppose `order-api` runs 3 replicas on a production cluster. After releasing version `3.2.0`, p95 latency climbs from 180 ms to 650 ms.

Practice steps:

1. Open the service dashboard and filter `service.name=order-api`, `environment=production`.
2. Compare request rate, error ratio, and latency by `service.version`.
3. Determine whether version `3.2.0` has higher p95 than the previous version.
4. Open a slow trace from the new version and find the database or service dependency span taking the longest.
5. From the trace, open logs by trace ID; verify Pod, namespace, and node are populated in resource attributes.
6. From the Pod name, inspect the Deployment, image digest, restart count, events, and resource usage.
7. Compare Pods of the new version across multiple nodes to determine whether the issue follows the version or a node.
8. Inspect database metrics, connection pool, NetworkPolicies, and related events.
9. Form an evidence-backed hypothesis; if rollback is needed, follow the release procedure and continue monitoring.
10. Record the incident timeline with release ID, sanitized trace IDs, and relevant dashboards.

Completion criteria:

- A request trace can be traced back to its service and version.
- Logs contain trace ID/span ID and appropriate Kubernetes metadata.
- Pods can be mapped to their workload and node.
- Dashboards distinguish old and new versions.
- Concurrent changes across application, workload, or node signals can be identified.
- The timeline and evidence can be saved so others can reproduce the investigation.

## Operational Principles

- Standardize resource attributes for cluster, namespace, workload, Pod, container, node, service, environment, and version.
- Keep service identity stable across Pod replacements; use Pod UID to distinguish instances.
- Attach release ID, version, and image digest to tie telemetry to releases.
- Combine metrics, logs, traces, and Kubernetes events; each signal type answers a different question.
- Propagate trace context over HTTP and message brokers so request flows do not break.
- Use exemplars or dashboard links to jump from metrics to traces rather than putting trace IDs into metric labels.
- Bound cardinality and scrub sensitive data before shipping telemetry.
- Build dashboards at cluster/node, namespace/workload, and service/version levels with unified filters.
- Alert on SLO impact, with clear owners and runbooks.
- Align timestamps across releases, metrics, logs, traces, and events during investigations.

Kubernetes observability is effective when signals across application, workload, node, and release share the same context. Metrics reveal what is changing; logs record events; traces show paths and slow spots; events show what the control plane did. With consistent identifiers, dashboards guide operators from user impact down to the exact Pod, node, dependency, and release involved, enabling faster diagnosis backed by clear evidence.
