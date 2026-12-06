# Monitoring API Server, Controllers, Nodes, Networking, and Storage Health

A Kubernetes workload may show a Ready status while users still experience errors. The API server might respond slowly even though application Pods are running; the scheduler might fail to place Pods onto nodes; a node might experience memory pressure; DNS or CNI might prevent requests from reaching a Service; volumes might fail to attach or suffer high I/O latency. Maintaining stable operations requires monitoring both applications and the underlying platform components they depend on.

Observability combines metrics, logs, traces, Kubernetes Events, and resource states to explain what is happening. Metrics reveal trends and impact severity; logs provide event details; traces link a request across components; Events and resource conditions show what controllers observed or executed. No single signal completely describes cluster health.

In the **DevOps Orchestration Fundamentals** module, learners study how Kubernetes orchestrates workloads through desired state, scheduling, discovery, storage, and Pod lifecycles. This lesson focuses on monitoring API server, controllers, nodes, networking, and storage health to detect incidents early, isolate root causes, and assess service impact.

## Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish health checks, resource state, and observability.
- Choose appropriate metrics, logs, traces, Events, and conditions for each Kubernetes layer.
- Monitor the API server, etcd, scheduler, and controller manager.
- Assess node health through capacity, pressure, kubelet, and container runtime signals.
- Detect DNS, CNI, Service, EndpointSlice, and network path issues.
- Monitor PVCs, PVs, CSI, volume attachments, and storage performance.
- Define actionable SLIs/SLOs, dashboards, and alerts.
- Apply a unified workflow to isolate and diagnose cross-layer incidents.

## 1. System Health and Observability

A health check answers a narrow question: is a component meeting its defined operating criteria? Observability is broader: from the system's external outputs, operators can infer internal state and explain the cause of abnormal behavior.

Examples:

- A Pod's readiness probe indicates whether the container is eligible to receive traffic.
- API server `/readyz` indicates whether the API server is ready to serve requests based on internal checks.
- Node condition `Ready` indicates whether Kubernetes considers the node ready.
- A request duration metric shows API latency rising over time.
- A trace shows a request slowing down at the database call step.
- A `FailedMount` Event indicates a Pod failed to mount a volume.

A `Ready` status does not prove every business transaction is succeeding. Conversely, a single metric alert does not automatically mean the service is down. Combine technical signals with SLIs/SLOs and real user impact.

### Four Primary Telemetry Groups

| Signal | Question answered | Example |
|---|---|---|
| Metrics | What is rising, falling, or crossing a threshold? | Request rate, error rate, latency, CPU, memory, queue depth |
| Logs | Which event or error did a component record? | API errors, controller reconcile failures, application exceptions |
| Traces | Which components did a request traverse and where did it slow down? | Gateway → API → service → database |
| Events and resource status | What did Kubernetes observe or perform? | FailedScheduling, BackOff, FailedMount, NodeNotReady |

Metrics generally suit alerting and long-term trends. Logs and traces are useful for detailed investigation. Events connect telemetry signals to Kubernetes actions, though Events have finite retention and can be aggregated or expire; do not use them as the sole audit log.

## 2. Collection and Correlation Architecture

A cluster observability architecture typically includes:

- **Metric sources:** API server, kubelet, cAdvisor, node exporter, kube-state-metrics, CoreDNS, CNI, CSI, and applications.
- **Collectors/agents:** Prometheus scrapers, OpenTelemetry Collector, Fluent Bit, or equivalent agents.
- **Storage and query:** Prometheus-compatible TSDB, log store, trace backend, and Event storage system.
- **Visualization:** dashboards by service, namespace, node, and control plane.
- **Alerting:** SLI/SLO rules, owner routing, and on-call workflows.

~~~mermaid
flowchart TD
    A[API server / etcd / scheduler / controllers] --> M[Metrics]
    B[Nodes / kubelet / runtime / CNI / CSI] --> M
    C[Application instrumentation] --> M
    C --> T[Distributed traces]
    A --> L[Logs]
    B --> L
    C --> L
    A --> E[Kubernetes Events / conditions]
    B --> E
    M --> O[Observability backend]
    T --> O
    L --> O
    E --> O
    O --> D[Dashboards and alerts]
    D --> R[On-call diagnosis and response]
~~~

Attach consistent labels such as `cluster`, `environment`, `namespace`, `workload`, `service`, `team`, and `region`. Traces should carry trace IDs across services; application logs should include trace ID or request ID to jump smoothly from dashboards to logs and traces.

Avoid creating unbounded-cardinality metric labels such as user ID, request ID, email, or full URL. Those values inflate storage and query costs; place them in logs or traces when needed and handle sensitive data appropriately.

## 3. Monitoring API Server Health

The API server is the gateway to the Kubernetes API. `kubectl`, controllers, the scheduler, kubelet, and automation systems all depend on it. When the API server is slow or unavailable, administrative actions and control loops stall; running workloads may continue serving for a while, but the cluster struggles to respond to changes.

### Key Signals

| Category | What to observe | Meaning when abnormal |
|---|---|---|
| Availability | `/livez`, `/readyz`, request success | API server may not be accepting or processing requests |
| Latency | Request duration by verb/resource/code | Controllers and clients wait longer; reconciliation slows |
| Errors | HTTP 4xx/5xx, timeouts, throttling | Authentication, authorization, admission, or backend failures |
| Saturation | In-flight requests, CPU, memory, connections | API server may be overloaded |
| Storage | etcd request latency, database size, leader/quorum health | Reading/writing cluster state is slow or unstable |
| Admission | Webhook latency, timeouts, and rejections | Resource creation/updates are blocked or delayed |

The API server typically exposes health endpoints such as `/livez` and `/readyz`. `/livez` checks whether the process is alive; `/readyz` indicates whether the API server is ready to serve requests per internal checks. On managed clusters, endpoints or access permissions may be restricted by the provider.

Check commands when access is permitted:

~~~bash
kubectl get --raw='/livez?verbose'
kubectl get --raw='/readyz?verbose'
kubectl get --raw='/metrics' > apiserver-metrics.txt
kubectl get --raw='/version'
~~~

Do not treat `/livez` returning success as proof that the entire control plane is healthy. A live process may not be ready to serve; combine `/readyz`, API request latency, error rates, and etcd health.

### Common API Server Metrics

In Kubernetes Prometheus exposition, commonly used metrics include:

- `apiserver_request_total`: total requests by verb, resource, code, and provided labels.
- `apiserver_request_duration_seconds`: request processing duration distribution.
- `apiserver_current_inflight_requests`: number of active in-flight requests, if provided by the version.
- `apiserver_storage_objects`: stored object count by resource.
- `apiserver_admission_webhook_admission_duration_seconds`: admission webhook latency on versions exposing this metric.

Metric names, labels, and deprecation status can change across Kubernetes versions and distributions. Inspect `/metrics` on the running cluster before writing alerts tied to specific metrics.

Example query for API server 5xx error ratio:

~~~promql
sum(rate(apiserver_request_total{code=~"5.."}[5m]))
/
clamp_min(sum(rate(apiserver_request_total[5m])), 1)
~~~

Interpret this ratio broken down by verb/resource and request type. Some 4xx responses reflect client or permission errors rather than API server faults. Alerts based solely on 5xx counts can be noisy under low traffic; combine latency, availability, and controller impact.

### Admission Webhooks Can Slow Down the API

When the API server sends requests to validating or mutating webhooks, slow or unavailable webhooks delay or reject resource creation and updates. Monitor:

- Latency and error rate of the webhook service.
- Endpoint/Pod readiness and certificate/TLS expiry.
- `failurePolicy` and `timeoutSeconds` in the webhook configuration.
- API request latency before and after webhook invocation.

`failurePolicy: Ignore` allows requests to proceed when the webhook fails, but skips the policy checks intended. `failurePolicy: Fail` enforces the policy strictly but can disrupt API operations during webhook outages. Choose based on control criticality and design webhooks for high availability.

## 4. Monitoring etcd and Control Plane Storage

`etcd` is the distributed datastore holding Kubernetes state in many self-managed cluster architectures. When etcd slows down, loses quorum, or runs out of disk space, the API server suffers read/write errors, preventing controllers from converging to desired state.

Indicators to monitor:

- Member health and quorum.
- Leader changes and leader election duration.
- Proposal commit/apply latency.
- Database size and quota usage.
- Disk I/O latency, fsync latency, and filesystem free space.
- Network latency between members.
- Snapshot/backup success and verified restore times.

Common etcd metrics in self-managed environments can include `etcd_server_has_leader`, `etcd_server_proposals_committed_total`, `etcd_server_proposals_applied_total`, `etcd_disk_wal_fsync_duration_seconds`, `etcd_disk_backend_commit_duration_seconds`, and `etcd_mvcc_db_total_size_in_bytes`. Metric names vary by etcd version and vendor packaging.

Do not watch only etcd CPU. Disk latency, network, and quorum usually matter far more to commit times. On managed Kubernetes, providers may not expose etcd metrics; rely on API server latency/errors, control plane health signals, and provider support telemetry instead.

Backups must be validated with restore drills. A successful snapshot alone does not prove cluster recovery within required RTO/RPO; document versions, encryption keys, restore procedures, and dependencies.

## 5. Monitoring Scheduler and Controller Manager

Kubernetes relies on controllers to reconcile actual state toward desired state. The scheduler selects nodes for unscheduled Pods; Deployment, ReplicaSet, StatefulSet, Job, and other controllers create or adjust resources accordingly.

### Scheduler

The scheduler can encounter issues when:

- Pods lack eligible nodes due to insufficient CPU/memory or Pod slots.
- Node affinity, taints/tolerations, or topology spread rules cannot be satisfied.
- Volume topology or attach constraints conflict.
- Scheduler plugins or extenders run slowly.
- An overloaded API server delays Pod binding.

Observation signals:

- Pending Pod count and scheduling wait times.
- `FailedScheduling` Events by reason.
- Scheduling attempts and scheduling latency.
- Scheduler queue depth or pending queue if exposed by your version.
- Scheduler CPU, memory, and restarts.

Some scheduler versions expose metrics like `scheduler_pending_pods`, `scheduler_schedule_attempts_total`, and scheduling latency histograms. Exact names, labels, and stability depend on version; check scheduler `/metrics` before writing PromQL.

Check commands:

~~~bash
kubectl get pods -A --field-selector=status.phase=Pending
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -A --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

`FailedScheduling` events typically report reasons like `Insufficient cpu`, `Insufficient memory`, `node(s) had untolerated taint`, or `volume node affinity conflict`. These clues separate capacity shortages from placement constraints.

### Controller Manager and Reconciliation Loops

Controllers run a watch-reconcile loop: observe resources, compare desired state to actual state, and create/update/delete resources to converge. If the API server is slow, a controller lacks permissions, or reconciliation fails repeatedly, workload state may fail to converge.

Monitor:

- Workqueue depth and item queue duration.
- Workqueue retries and reconciliation error counts.
- Controller-specific metrics like sync counts or operation latency if exposed.
- Deployment/StatefulSet conditions and desired/current/ready/available replicas.
- Job active/failed/succeeded counts and CronJob missed schedules.

Common workqueue metrics across controllers may include `workqueue_depth`, `workqueue_queue_duration_seconds`, `workqueue_work_duration_seconds`, and `workqueue_retries_total`. Not all controllers or Kubernetes distributions expose the exact same set; verify the actual endpoints.

If queue depth climbs steadily, processing times lengthen, or retries spike, inspect controller logs, API server latency, RBAC, webhooks, and controller dependencies. Do not simply raise worker counts without identifying why reconciles are slow or failing repeatedly.

### Distinguishing Controller Failures from Application Failures

Suppose a Deployment desires five replicas but only three Pods are Ready:

- If the Deployment controller has not created a new ReplicaSet, inspect the controller/API server.
- If the ReplicaSet created Pods that stay Pending, inspect the scheduler, quotas, and node capacity.
- If Pods are running but failing readiness, inspect the application, config, dependencies, and probes.
- If Pods are Ready but receive no traffic, inspect Service selectors, EndpointSlices, networking, and gateways.

Categorizing by Pod lifecycle stage prevents fixing the wrong layer.

## 6. Monitoring Node Health

Nodes provide CPU, memory, storage, networking, and runtimes for Pods. A node can report `Ready` while under resource pressure; kubelet may evict Pods or containers may get throttled before the node flips to `NotReady`.

### Node Conditions

Key conditions:

- `Ready`: whether the node is ready to accept workloads.
- `MemoryPressure`: node is low on usable memory.
- `DiskPressure`: node is low on disk space or inodes.
- `PIDPressure`: node is nearing process limits.
- `NetworkUnavailable`: node networking is unconfigured or unavailable per reported status.

Commands to check conditions and resources:

~~~bash
kubectl get nodes
kubectl describe node <node-name>
kubectl top nodes
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
~~~

`kubectl top` relies on the Metrics API, typically served by Metrics Server. This is useful for quick CPU/memory checks but does not replace long-term time series, node exporter, or cAdvisor metrics.

### Capacity, Allocatable, and Requests

- Capacity is total resources reported by the node.
- Allocatable is the portion available for Pods after reserving resources for the system and kubelet.
- Requests are the resource amounts the scheduler uses to place Pods.
- Usage is actual real-time consumption.

A node with low CPU usage can still reject new Pods if remaining allocatable capacity is exhausted by requests. Conversely, excessive memory overcommit can trigger node OOM or Pod evictions when load spikes.

Monitor simultaneously:

- CPU usage, throttling, and load.
- Memory working set, available memory, OOM kills, and evictions.
- Filesystem usage, inodes, ephemeral storage, and container image filesystems.
- PID usage and process count.
- Network throughput, packet drops, errors, and retransmissions.
- Node `Ready` condition, kubelet heartbeats, and runtime health.

### Kubelet and Container Runtime

Kubelet manages Pods on each node, calls the container runtime via CRI, and reports status to the API server. When kubelet loses heartbeats or the runtime cannot create containers, Pods may fail to start even after scheduling.

Signals to observe:

- Kubelet process/service health and logs.
- Node leases and `Ready` condition.
- Pod startup latency, container creation errors, and image pull duration.
- Container restarts, waiting reasons, `OOMKilled`, and `CrashLoopBackOff`.
- Runtime disk usage, image garbage collection, and sandbox creation failures.

Commands:

~~~bash
kubectl describe node <node-name>
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get events -A --sort-by=.lastTimestamp
kubectl describe pod <pod-name> -n <namespace>
~~~

On self-managed nodes, inspect kubelet and runtime logs through host management tools. On managed Kubernetes, host access may be restricted; use node diagnostics, provider logs, and support channels as permitted.

## 7. Monitoring Network Health

Kubernetes networking spans multiple layers: Pod network, CNI, node routing, Service dataplane, DNS, ingress/gateway, and egress paths. Connectivity failures can originate at any layer.

### DNS and CoreDNS

DNS enables Pods to discover Services and external domains. When CoreDNS slows down or fails, applications can time out even when Pods and Services are Ready.

Monitor:

- DNS query rate, error rate, and latency.
- `SERVFAIL`, `NXDOMAIN`, and timeouts by query type.
- CoreDNS Pod readiness, restarts, CPU/memory, and replica distribution.
- Upstream resolver latency and forwarding errors.
- NetworkPolicy egress to DNS and UDP/TCP port 53.

Quick check from an eligible Pod:

~~~bash
kubectl get pods -n kube-system -l k8s-app=kube-dns
kubectl get svc -n kube-system kube-dns
kubectl logs -n kube-system -l k8s-app=kube-dns --tail=100
kubectl exec -n <namespace> <pod-name> -- nslookup kubernetes.default
~~~

CoreDNS label selectors vary by distribution. If the command finds no Pods, inspect the actual labels in the system namespace.

When CoreDNS enables the Prometheus plugin, common metrics include `coredns_dns_requests_total`, `coredns_dns_responses_total`, and `coredns_dns_request_duration_seconds`. You can view the ratio of non-`NOERROR` responses with:

~~~promql
sum(rate(coredns_dns_responses_total{rcode!="NOERROR"}[5m]))
/
clamp_min(sum(rate(coredns_dns_responses_total[5m])), 1)
~~~

Analyze this metric by `rcode`, zone, and query type. `NXDOMAIN` can be a valid result when a name does not exist; not every non-`NOERROR` response indicates an infrastructure outage.

### CNI and Pod Networking

CNI assigns IP addresses and configures Pod networking. Monitor:

- CNI agent readiness and restarts on every node.
- IPAM pool exhaustion and IP allocation errors.
- Pod sandbox/network setup failures.
- Packet drops, retransmissions, latency, and throughput.
- Routes, MTU, encapsulation, and conntrack pressure.
- NetworkPolicy enforcement and policy programming errors.

If Pods on the same node communicate while cross-node Pods fail, inspect node routing, overlay/underlay paths, firewalls, and MTU. If only one namespace or Pod pair fails, check NetworkPolicies, label selectors, and endpoints before assuming CNI is broken.

### Services and EndpointSlices

Services provide stable addresses for groups of endpoints. EndpointSlices represent selected endpoints along with readiness/serving/terminating conditions depending on version.

Commands:

~~~bash
kubectl get svc -n <namespace>
kubectl describe svc <service-name> -n <namespace>
kubectl get endpointslice -n <namespace> -l kubernetes.io/service-name=<service-name>
kubectl get pods -n <namespace> --show-labels
~~~

If a Service has no endpoints, check whether its selector matches Pods, whether Pods are Ready, and whether EndpointSlices have updated. If endpoints exist but requests still fail, inspect the dataplane (kube-proxy or equivalent implementation), CNI, NetworkPolicies, `port`/`targetPort`, and the application itself.

### Ingress, Gateway, and Egress

Monitor:

- Request rate, status codes, and latency at ingress/gateway.
- Upstream connection errors, timeouts, and TLS handshake failures.
- Gateway controller reconciliation errors and route programming latency.
- Certificate expiry and DNS records.
- Egress policies, NAT/SNAT port exhaustion, firewalls, and external dependency latency.

A gateway can return 502/503 even with Ready Pods if upstream endpoints, TLS, routes, or connection pools fail. Link request IDs from the edge into application traces to tell whether errors originate at the gateway or backend.

## 8. Monitoring Storage Health

Kubernetes storage traverses multiple components: PVC, PV, StorageClass, CSI controller, CSI node plugin, storage backend, and container filesystems. Pods may remain Pending if volumes cannot bind or attach; Pods may be Running while applications stall on high I/O latency or full filesystems.

### PVC, PV, and StorageClass

States to observe:

- PVC `Pending`, `Bound`, or `Lost`.
- PV `Available`, `Bound`, `Released`, or `Failed`.
- Provisioning and binding latency.
- Volume attach/detach errors.
- Topology/zone constraints and access modes.
- Requested capacity versus remaining capacity.

Commands:

~~~bash
kubectl get pvc -A
kubectl describe pvc <pvc-name> -n <namespace>
kubectl get pv
kubectl get storageclass
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

A Pending PVC may be caused by a missing StorageClass, failing provisioner, storage quota, topology mismatch, or unsupported access mode. Events are usually the first clue.

### CSI Controller and Node Plugin

The CSI controller handles provisioning, attach, and volume control-plane operations; the CSI node plugin performs mount/stage/publish on nodes. A failing CSI controller can affect many new PVCs; a failing node plugin may affect only volumes on specific nodes.

Monitor:

- CSI controller/node Pod readiness, restarts, and logs.
- `CreateVolume`, `DeleteVolume`, `ControllerPublish`/`Unpublish` latency and errors.
- `NodeStageVolume`/`NodePublishVolume` errors.
- Attach/detach queues and volume attachment limits.
- Storage backend API rate limits and timeouts.

Exact metrics depend on the CSI driver; many drivers expose Prometheus metrics or log gRPC operations. Use the driver's and backend's dashboards/metrics rather than assuming all CSI drivers share identical metric names.

### Capacity and I/O Performance

For mounted volumes, monitor:

- Available bytes and inodes.
- Read/write throughput and IOPS.
- Read/write latency, queue depth, and throttling.
- Filesystem errors, read-only remounts, and device timeouts.
- Volume expansion status and completion time.

Common kubelet metrics:

- `kubelet_volume_stats_available_bytes`
- `kubelet_volume_stats_capacity_bytes`
- `kubelet_volume_stats_used_bytes`
- `kubelet_volume_stats_inodes_free`
- `kubelet_volume_stats_inodes`

Exposition of these metrics depends on version, driver, and configuration. Kubelet metrics report filesystem space; backend metrics are needed to evaluate latency, IOPS, throttling, and device errors.

### Resource State Metrics from kube-state-metrics

kube-state-metrics reads the Kubernetes API and turns resource state into metrics. Commonly used metrics:

| Metric | Observed data |
|---|---|
| `kube_node_status_condition` | `Ready`, `MemoryPressure`, `DiskPressure`, and node conditions |
| `kube_pod_status_phase` | Pod counts by `Pending`, `Running`, `Succeeded`, `Failed`, or `Unknown` |
| `kube_pod_container_status_waiting_reason` | Container waiting reasons like `ImagePullBackOff` |
| `kube_pod_container_status_restarts_total` | Total container restarts |
| `kube_deployment_spec_replicas` | Desired replicas of a Deployment |
| `kube_deployment_status_replicas_available` | Available replicas |
| `kube_persistentvolumeclaim_status_phase` | PVC phase such as `Pending` or `Bound` |

kube-state-metrics is an add-on component, not a built-in Kubernetes metrics API. Metrics and labels can change across kube-state-metrics versions; inspect the exporter endpoint before relying on them in production rules.

## 9. Application Health Remains the End-to-End Signal

Infrastructure observability must connect back to user outcomes. A cluster with Ready nodes, a healthy API server, and Bound PVCs can still run failing applications due to bugs, misconfiguration, or dependency issues.

For API services, track the four golden signals:

- **Latency:** request processing duration, p50/p95/p99 percentiles.
- **Traffic:** request rate, throughput, and active connections.
- **Errors:** error rate by status/exception.
- **Saturation:** utilization and limits of pools, queues, and connections.

For workers or background jobs, track:

- Queue depth and age of the oldest message.
- Processing rate, success rate, and retry rate.
- Job duration, missed schedules, and failed completions.
- Dead-letter queues and duplicate/idempotency conflicts.
- Dependency latency and active connections.

Readiness, liveness, and startup probes serve distinct roles:

- Startup probe gives slow-starting applications time to initialize.
- Readiness determines whether a Pod is added to serving endpoints.
- Liveness detects unrecoverable processes and can trigger restarts.

Do not make liveness probes overly sensitive to external dependencies. A transient database glitch can cause every Pod to restart continuously and worsen the outage. Readiness can reflect ability to serve traffic, while liveness should focus on whether the process itself is irrecoverably wedged.

## 10. Building SLIs, SLOs, and Alerts

An SLI measures service quality; an SLO sets the target for an SLI over a time window. Good alerts fire when an SLO is at risk of violation or when a platform fault impacts multiple workloads.

SLI/SLO examples:

| Scope | SLI | Example SLO |
|---|---|---|
| API application | Successful request ratio | 99.9% of non-excluded requests succeed over 30 days |
| API latency | Ratio of requests under threshold | 95% of requests complete under 300 ms |
| Control plane | API request availability/latency | 99.9% of critical API requests complete within threshold |
| Scheduling | Time from Pod creation to binding | 99% of standard Pods schedule within 30 seconds when capacity exists |
| Storage | Volume operation success ratio | 99.9% of provision/attach operations complete within defined bounds |
| DNS | Internal query success ratio | 99.9% of service discovery queries succeed |

These numbers illustrate target-setting, not universal defaults for every cluster. SLOs should reflect product requirements, load, dependencies, and provider capabilities.

### Symptom-Based and Cause-Based Alerts

Prioritize alerts for user- or workload-impacting symptoms:

- API error rate or latency exceeds threshold.
- Pods remain unscheduled for prolonged periods.
- Node `NotReady` or multiple nodes reporting pressure.
- DNS error rate rises and disrupts service discovery.
- PVC attach/mount failures prevent workloads from starting.
- Storage latency or filesystem usage risks crossing thresholds.

Cause-based alerts assist isolation:

- API server 5xx or request duration spikes.
- Abnormal etcd quorum/disk latency.
- Growing controller workqueue backlogs.
- Kubelet/runtime errors or image pull failures.
- CNI IPAM exhaustion or packet drops.
- CSI operation timeouts.

Do not alert simply because CPU crossed a threshold briefly. Combine sustained duration, saturation, request latency, and error budgets. Use multi-window, multi-burn-rate alerts for SLOs where appropriate to catch both fast burns and slow degradations.

### Example PromQL for Unavailable Node Memory

Node exporter metrics can calculate the proportion of memory no longer available:

~~~promql
1 -
(
  node_memory_MemAvailable_bytes
  /
  node_memory_MemTotal_bytes
)
~~~

This estimates unavailable memory as reported by the kernel's `MemAvailable`; it is not a direct measurement of the `MemoryPressure` node condition. Cross-check with node conditions, kubelet eviction signals, container working sets, and OOM events.

### Example PromQL for Pod Restarts

~~~promql
sum by (namespace, pod) (
  increase(kube_pod_container_status_restarts_total[15m])
)
~~~

`kube_pod_container_status_restarts_total` typically comes from kube-state-metrics. Rising restarts can stem from application errors, liveness probes, OOM, or node disruptions; check waiting/last termination reasons and logs to pinpoint the cause.

## 11. Layered and Request-Journey Dashboards

A useful dashboard suite provides views for:

1. **Cluster overview:** Ready node count, Pending Pods, namespace quotas, API availability, control plane latency, and overall resource pressure.
2. **Control plane:** API request rate/errors/latency, etcd health, scheduler queue, controller workqueues, and admission webhooks.
3. **Node:** CPU, memory, disk, inodes, network, kubelet/runtime, node conditions, and Pod distribution.
4. **Network:** CoreDNS, CNI, Service endpoints, ingress/gateway, packet loss, and egress.
5. **Storage:** PVC/PV phases, provisioning/attach latency, CSI errors, capacity, IOPS, and volume latency.
6. **Service:** request rate, error rate, latency, saturation, dependencies, and SLO burn.
7. **Workload:** desired/current/ready replicas, rollout status, restarts, pending Pods, and HPA decisions.

Dashboards should allow drilling from cluster → namespace → workload → Pod/node and linking directly to logs/traces. Owner labels route alerts to the right team; distinguishing cluster-wide symptoms from localized faults shortens investigation time.

## 12. Workflow for Diagnosing from Symptom to Root Cause

When an alert fires, follow this sequence:

1. **Assess impact:** which service, which user group, when did it start, and is an SLO violated?
2. **Isolate scope:** single Pod, single node, single namespace, single zone, or cluster-wide?
3. **Check workload lifecycle:** Pod `Pending`, `ContainerCreating`, `Running`, `Ready`, or `CrashLoopBackOff`?
4. **Check control plane:** are API requests, scheduler, controllers, or admission webhooks slow or failing?
5. **Check nodes:** `Ready` condition, pressure, kubelet, runtime, and capacity.
6. **Check networking:** DNS, CNI, Service selectors, EndpointSlices, ingress, and egress.
7. **Check storage:** PVC/PV, CSI, mounts, filesystems, and I/O.
8. **Correlate logs/traces:** look up request IDs, trace IDs, event timestamps, and failing dependencies.
9. **Recover and verify:** apply mitigation, confirm SLIs return to normal, and record root cause.

~~~mermaid
flowchart TD
    A[Alert or user report] --> B[Assess SLI and impact scope]
    B --> C{Single workload or multiple workloads?}
    C -->|Single workload| D[Pod / app / config / dependency]
    C -->|Multiple workloads| E[API / controller / node / network / storage]
    D --> F[Logs + traces + Events]
    E --> G[Control plane + infrastructure metrics]
    F --> H[Mitigation and SLO verification]
    G --> H
    H --> I[Root cause and follow-up]
~~~

### Symptom Matrix

| Symptom | First suspect layer | Next checks |
|---|---|---|
| Multiple Pending Pods | Scheduler/capacity | `FailedScheduling`, quotas, allocatable, taints, PVC topology |
| Pods Ready but requests time out | Network/app/dependency | EndpointSlice, DNS, CNI, traces, gateway, database |
| Multiple Deployments fail to converge | API/controller | API latency, controller logs, workqueues, admission webhooks |
| Multiple Pods on one node restart | Node/runtime | `MemoryPressure`, disk, kubelet, runtime, OOM |
| DNS slow across namespaces | CoreDNS/network | CoreDNS metrics/logs, upstream resolvers, egress policies |
| PVCs Pending or mount errors | Storage/CSI | PVC events, StorageClass, CSI controller/node, topology |
| API server slow cluster-wide | Control plane/etcd | API duration/errors, etcd health, admission latency |
| Ingress returning 502/503 | Gateway/upstream | Routes, endpoints, TLS, upstream connect timeouts |

Avoid changing multiple layers simultaneously without a clear hypothesis. Log timestamps and mitigation actions so observed outcomes can be tied back to changes.

## 13. Common Diagnostic Commands

~~~bash
# Cluster, nodes, and resources
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl top nodes
kubectl get pods -A -o wide
kubectl get pods -A --field-selector=status.phase=Pending

# Events and workloads
kubectl get events -A --sort-by=.lastTimestamp
kubectl get deployment,statefulset,daemonset -A
kubectl get hpa -A
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --all-containers --since=30m

# Network and discovery
kubectl get svc -A
kubectl get endpointslice -A
kubectl get networkpolicy -A

# Storage
kubectl get pvc -A
kubectl get pv
kubectl get storageclass

# API health (if permissions allow)
kubectl get --raw='/livez?verbose'
kubectl get --raw='/readyz?verbose'
~~~

These commands report instantaneous or near-real-time state. Investigating past incidents requires time-series metrics, centralized logs, traces, and archived Events with synchronized timestamps.

## 14. Time Synchronization, Retention, and Telemetry Protection

To correlate data across the API server, nodes, Pods, and external services, clocks must be synchronized. Clock skew scrambles log/trace ordering, breaks certificates, and distorts latency measurements.

Principles:

- Synchronize clocks on nodes and management hosts using NTP or equivalent.
- Use standard timestamps and consistent timezones across pipelines.
- Set retention based on investigative needs, compliance, and cost.
- Store critical logs/audits outside Pod lifecycles so they survive Pod deletion.
- Restrict access to dashboards, logs, and traces containing sensitive data.
- Redact tokens, passwords, session cookies, PII, and sensitive payloads before storage.
- Protect collector credentials and ingest endpoints from untrusted workloads.
- Monitor the observability pipeline itself: scrape failures, dropped logs, collector queues, and backend ingestion latency.

The observability pipeline is itself a dependency. If a collector overloads or a backend stops ingesting, dashboards can show stale numbers and mislead operators into believing the cluster is healthy. Set dedicated alerts for telemetry freshness and ingestion failures.

## 15. Common Misconceptions

**Pod Ready means the service is healthy.** Readiness checks only configured criteria; monitor error rates, latency, and business outcomes.

**Node Ready means the node has spare capacity.** A node can be Ready while out of allocatable requests or suffering memory/disk pressure.

**API server `/livez` succeeding means the entire control plane is healthy.** Also verify `/readyz`, API request latency, etcd, and controller progress.

**`kubectl top` is a complete monitoring system.** It provides quick Metrics API snapshots, not long-term time series, logs, traces, or extended retention.

**Events are audit logs.** Events have finite retention and can be coalesced; use dedicated audit logs for long-term action histories.

**PVC Bound means storage is working properly.** A Bound volume can still fail to attach/mount, fill its filesystem, or suffer slow backend I/O.

**Service having a ClusterIP means networking works.** Verify EndpointSlices, CNI, dataplane, DNS, policies, and the application.

**One giant dashboard solves everything.** Dashboards must be layered and link symptoms to owners, logs, traces, and SLOs.

## 16. Operational Principles

- **Monitor both symptoms and causes:** SLIs/SLOs reflect user experience; infrastructure metrics narrow down causes.
- **Use multiple signals:** combine metrics, logs, traces, Events, and resource conditions.
- **Observe every layer:** API/control plane, scheduler/controllers, node/runtime, network, and storage.
- **Track trends and saturation:** capacity, queue depth, latency, errors, and resource pressure.
- **Correlate telemetry:** standardize cluster/namespace/workload labels, trace IDs, and timestamps.
- **Set actionable alerts:** attach owners, severity, runbooks, and SLO-based thresholds.
- **Retain data long enough:** store logs, audits, metrics, and Events per investigative requirements.
- **Protect telemetry:** restrict access and scrub credentials or sensitive data.
- **Monitor the observability pipeline:** detect stale data, missed scrapes, dropped logs, and ingest errors.
- **Run diagnostic drills:** test API, node, DNS, network, and storage failure modes to validate dashboards and runbooks.

Monitoring API server, controller, node, networking, and storage health gives operators visibility across the entire path from API requests to Pods and dependencies. Metrics expose trends, logs and traces explain details, and Events plus resource conditions show orchestration progress. When signals are tied to SLIs/SLOs, layered dashboards, and a consistent diagnostic workflow, operations teams can spot degradation early, isolate the right fault domain, and restore services with far less guesswork.
