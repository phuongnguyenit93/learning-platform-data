# Monitoring Cluster, Node, Workload, and Application Status Across Layers

## Lesson objectives

A Deployment can display `READY 3/3` while users still receive HTTP 500. Conversely, an API may respond normally for several minutes even when one Node is `NotReady`, because the remaining Pods continue serving traffic. These two examples show that a single signal **is not enough to represent overall system health**. Kubernetes observability must combine the state of the **cluster/control plane, nodes, workloads, and applications**, then correlate them with user experience, external dependencies, and service objectives.

This lesson belongs to the **Cluster Observability** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. Within the scope of orchestrating Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling, you need to **inspect desired state in the Kubernetes API, inspect observed state in controllers/runtime, and measure real application behavior**. The goal is not building a flashy dashboard, but finding the right signals, spotting changes, isolating root causes, and verifying safe recovery.

After completing this lesson, you can:

1. Explain the **four-layer observability model**: cluster/control plane, node/runtime, workload/Kubernetes objects, and application/user experience; identify boundaries and overlapping signals.
2. Distinguish **metrics, logs, traces, Kubernetes Events, audit records, and profiles**; know which questions each signal answers and its retention/sampling limits.
3. Read `NodeConditions`, `Capacity/Allocatable`, resource requests, usage, taints, and Node Leases without mistaking a low-CPU Node for one with enough scheduling capacity for a workload.
4. Track `PodPhase`, Pod conditions, container states, `restartCount`, `lastState`, exit codes, `OOMKilled`, readiness/liveness/startup probes, and Events.
5. Read the status of Deployments, ReplicaSets, StatefulSets, DaemonSets, Jobs, CronJobs, HPAs, Services/EndpointSlices, PVCs/CSI, and network/DNS along the **dependency chain**.
6. Use `kubectl get/describe/logs/events/top/rollout` with the right namespace, context, container, and time window; understand when `kubectl top` is unavailable.
7. Distinguish Metrics Server, kube-state-metrics, kubelet/cAdvisor, node exporter, Prometheus, OpenTelemetry, log pipelines, and tracing backends.
8. Design service-appropriate SLIs/SLOs, measure **latency, traffic, errors, saturation**, apply RED/USE methods, and prioritize alerts for affected users.
9. Use sample PromQL queries to monitor requests, resource usage, app errors, restarts, and latency histograms while avoiding false conclusions from missing data or scrape lag.
10. Practice an isolated kind lab: deploy a demo app with `/healthz`, `/readyz`, `/metrics`, and structured logs, inspect API state, and induce intentional 503 responses to compare Kubernetes state against SLIs.
11. Diagnose layer by layer from symptom → confirm blast radius → verify evidence → hypothesis → bounded action → verify recovery, with runbooks and rollbacks.
12. Identify risks around access permissions, cardinality, storage cost, sensitive data, and common observability pitfalls.

**Safety principles:** Production inspection commands in this lesson are primarily **read-only**; never run stress tests, drain Nodes, delete Pods/PVCs, or alter Prometheus configuration on a shared cluster just to generate charts. The lab uses a dedicated kind cluster and namespace belonging to the learner, with no sensitive data. When RBAC or a metrics backend is unavailable, document the exact observability limit instead of requesting unnecessary `cluster-admin` privileges.

## 1. Why must Kubernetes be observed across layers?

### 1.1. A system can have multiple valid states simultaneously

Suppose:

```text
Control plane:  API server responding
Node:           3/3 Ready
Deployment:     4/4 Ready
Service:        has EndpointSlices and endpoints
Application:    20% HTTP 500 when calling database
User:           unable to complete transactions
```

From the Kubernetes API perspective, many objects are **Ready**, yet business requests still fail. You cannot conclude "the system is healthy" from `kubectl get pods` alone.

Conversely:

```text
Control plane:  API server experiencing transient errors
Node:           one worker NotReady
Deployment:     still has 3 replicas on other workers
Application:    99.99% requests succeeding in the measurement window
User:           no disruption seen yet
```

That is still a **serious infrastructure risk** requiring attention, but incident priority and communications must account for both **user impact** and **remaining fault tolerance**.

### 1.2. The four-layer core model

**Layer 1 — Cluster/control plane:** Kubernetes API server, scheduler, controller managers, etcd, and ability to reconcile desired state. Question: are requests accepted, reconciled, and persisted?

**Layer 2 — Node/runtime:** kubelet, container runtime, Node conditions, OS, filesystem, CPU/memory, network interfaces, and underlying VM/host infrastructure. Question: does the Node have enough health and resources to run Pods and sustain processes?

**Layer 3 — Workload/Kubernetes objects:** Deployment/ReplicaSet/StatefulSet/Job, Pod conditions, HPA, Service/EndpointSlice, PVC/PV/CSI, CNI/DNS. Question: have controllers created and wired up the right number of workloads per spec?

**Layer 4 — Application/user experience:** HTTP/gRPC requests, business logic, DB queries, dependencies, latency, error rate, queue lag, SLI/SLO, and distributed traces. Question: **is the service serving users accurately, quickly, and reliably enough?**

### 1.3. Dependency diagram

```mermaid
flowchart TB
    U["Users / synthetic probes"] --> APP["Application<br/>success, latency, traffic"]
    APP --> W["Workload<br/>Deployment, Pods, probes, Service"]
    W --> N["Nodes<br/>kubelet, CRI, CPU/RAM/disk/network"]
    N --> CP["Control plane<br/>apiserver, scheduler, controllers, etcd"]
    W --> D["Dependencies<br/>DNS, CNI, CSI, DB, queues"]
    APP --> D
    CP -.-> W
    CP -.-> N
```

Arrows show **operational relationships**, not a packet flow diagram or a mandatory hop order when handling an HTTP request. A typical application request **does not** pass through the Kubernetes API server. Hence, control-plane issues can occur while Service traffic to already-running Pods continues uninterrupted.

### 1.4. From desired state to observed state

Kubernetes operates on reconciliation: in `spec` the user states **what is wanted**, while controllers/kubelet record **what has been observed** in `status`.

Example Deployment:

```yaml
spec:
  replicas: 3
status:
  replicas: 3
  readyReplicas: 2
  availableReplicas: 2
  updatedReplicas: 3
```

This is illustrative data. Meaning:

- `spec.replicas=3`: three Pod replicas are desired.
- `status.updatedReplicas=3`: number of new Pods matching the updated template revision counted in status.
- `status.readyReplicas=2`: only two Pods currently satisfy readiness.
- `status.availableReplicas=2`: only two Pods satisfy availability, which can be affected by `minReadySeconds`.

**Do not infer** that three updated replicas mean three Pods are actively serving. Check Pod conditions, Service endpoints, and request metrics to verify actual service state.

### 1.5. Status can lag and can be incomplete

API status updates happen asynchronously. Common cases:

- `metadata.generation` increased, while `status.observedGeneration` is still lower: the controller **has not yet observed/processed** the new spec for that resource's conditions.
- Kubelet stops sending heartbeats/Node Leases, so Node conditions may transition to `Unknown` after timeout.
- The metrics scraper has not collected fresh samples yet, so charts display stale values.
- The log pipeline is lagging or dropping records, or traces are sampled so a specific request is missing.

A summary view must state **timestamp, source, unit, and confidence level**, not just red/green colors.

### 1.6. A "healthy cluster" does not mean a "healthy business"

For example, a checkout API has:

- Deployment 5/5 Available.
- Nodes Ready with low CPU.
- Service EndpointSlice populated with endpoints.
- 15% of checkout requests failing due to payment gateway timeouts.

Users still cannot check out. The right observation order is:

1. Confirm checkout **success rate** dropped.
2. Slice by endpoint/operation, version, zone, and dependency.
3. Use traces/logs to verify the payment gateway call is slow/failing.
4. Check workloads, Nodes, and DNS/network for any infrastructure signs contributing to errors.

**Do not force every incident into Nodes/Pods** merely because the app runs on Kubernetes.

## 2. Observability signals: metrics, logs, traces, Events

### 2.1. Metrics: numeric measurements over time

**Metrics** are numeric series indexed by timestamp and labels:

```text
http_requests_total{service="checkout",code="200"} 10452
http_requests_total{service="checkout",code="500"} 152
container_memory_working_set_bytes{pod="checkout-abc"} 73400320
```

The values above are illustrative only, not measurements from any real cluster. They help measure:

- Traffic, error rate, throughput.
- p50/p95/p99 latency from proper histograms.
- CPU/memory, disk I/O, filesystem, and network.
- Replicas, readiness status, restart counts.
- SLOs/error budgets and alert thresholds.

A metric alone cannot always explain **why** requests failed; combine it with logs/traces and dependency conditions.

### 2.2. Logs: process event records

**Logs** are discrete event records emitted by a process/runtime:

```json
{"timestamp":"2026-11-29T04:17:01Z","level":"ERROR","service":"checkout","request_id":"demo-r1","event":"payment_failed","error_type":"gateway_timeout","duration_ms":1302}
```

The example uses synthetic values. Logs are well-suited to show:

- Which step a specific request/action reached.
- Exceptions, stack traces, error types.
- Config/version/feature flags when logged safely.
- Contextual details between the app and dependencies.

Drawbacks: high volume, incomplete if a process crashes before flushing, risk of leaking sensitive data, and need for indexing/retention policies.

### 2.3. Traces: the path of a single request

A distributed trace follows **spans** within one transaction:

```text
Trace T-123
  frontend GET /checkout       1.45 s
  ├─ cart-service              0.06 s
  ├─ inventory-service         0.09 s
  └─ payment-service           1.29 s
       └─ external gateway     1.21 s  timeout
```

Traces pinpoint which step caused latency or failure **along the causal path** better than an aggregate dashboard. They still have limits: sampling, propagation breaks, uninstrumented spans, clock skew, and attribution gaps.

**A Ready Pod does not prove a dependency span is healthy.** Linking traces with service/namespace/pod/version speeds up isolation.

### 2.4. Kubernetes Events: orchestration condition records

Events typically report:

```text
Scheduled
Pulling / Pulled
Created / Started
Unhealthy
BackOff
FailedScheduling
FailedMount
Killing
```

Events record **state transitions/activities of Kubernetes controllers and kubelet**. They can be aggregated/rate-limited and have short retention—not an audit store or durable application log.

Example:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp
```

When no Event appears, **do not state an event never happened**: Events may have passed TTL, hit API rate limits, not yet been collected, or be hidden by RBAC.

### 2.5. Kubernetes audit records are a distinct signal

API server audit records answer:

> Who sent which API request, to which object, when, and with what result?

For example: who updated a Deployment, modified RBAC, deleted a PVC, or changed a Namespace label. Auditing supports **governance and security change analysis**, distinct from app stdout/stderr logs and Kubernetes Events.

API audits are usually managed by platform teams/cloud providers; many namespace users **cannot read them directly**. Lacking audit access is not a valid reason to request `cluster-admin` while debugging an ordinary HTTP error.

### 2.6. Continuous profiling and crash data

Profiles (CPU/heap/allocations/locks) identify which functions consume resources, while heap/core dumps aid deep debugging. However:

- They can contain credentials, user data, and object contents.
- They add overhead and performance impact.
- They require matching toolchains/permissions.
- Always-on production runtime profiling should never be enabled without approval.

For foundational observability, metrics/logs/traces/Events form the core; use profiles only with a **clear hypothesis** and data-protection policies.

### 2.7. Signal selection table

| Question | Priority signal | Supplementary signal |
| --- | --- | --- |
| Are users seeing increased errors? | Error-rate metric/SLI | Per-request logs, traces |
| Which endpoint is slow? | Latency histogram by route | Trace spans, DB metrics |
| Why is a Pod Pending? | Pod Events/describe | Scheduler logs and Node capacity |
| Why did a container restart? | LastState/restartCount | Previous logs, kubelet Events, memory |
| Is a Node running out of RAM? | Node memory metrics/conditions | Process/container breakdown |
| Who changed the image when errors began? | API audit/change record | Deployment history, GitOps revisions |
| Does the Service have Ready backends? | EndpointSlice + Pod Ready | CNI/DNS probes, request metrics |
| Is volume mounting slow/failing? | Pod FailedMount events | CSI logs/storage metrics |
| Is the API server slow? | API server request latency/error metrics | etcd/control plane metrics |
| Is DB timeout caused by network or DB? | Traces + dependency metrics | Network/DNS, app logs |

**Never pick one signal for every incident type.** The operational question dictates which data to collect.

## 3. Observing the cluster and control plane layer

### 3.1. Components to understand

In self-managed clusters, operators can observe:

- **kube-apiserver:** serves API requests, authn/authz/admission, and reads/writes state.
- **etcd:** consistent state store backing the API server; latency, quorum, storage size, compaction/defragmentation follow dedicated procedures.
- **kube-scheduler:** selects Nodes for unassigned Pods based on constraints/capacity.
- **kube-controller-manager:** runs controllers reconciling desired/observed state.
- **Cloud controller manager** when cloud-integrated; provisions Nodes/LoadBalancers and provider-specific functions.
- **CoreDNS and add-ons:** though not core control plane, they govern name resolution and workload connectivity.

On managed Kubernetes, providers may **hide control-plane Pods/metrics/logs** or expose them via separate cloud services. Never assume kube-apiserver/etcd will show up in `kubectl -n kube-system get pods`.

### 3.2. Cluster liveness differs from API operability

Quick checks:

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> \
  cluster-info

kubectl --context <APPROVED_CONTEXT> \
  get --raw='/readyz'
```

**Interpretation:**

- `cluster-info` checks endpoint connectivity info, not that all controllers and workloads are healthy.
- `/readyz` reflects API server readiness checks at call time, not end-user service readiness.
- If `get --raw` returns `Forbidden`, that may be missing RBAC/non-resource URL permission; do not assume the control plane is down.
- On TLS/connection timeouts, distinguish wrong kubeconfig/context, local DNS/proxy/VPN, network issues, or an actual API server outage.

**Do not run `kubectl get --raw='/metrics'` in production** just to read raw telemetry when lacking permission or when metrics carry sensitive labels. Use the platform-operated metrics system.

### 3.3. Questions for kube-apiserver

Key signals:

1. **Availability:** request success rate, 5xx errors, admission failures, and overload state.
2. **Latency:** request latency distribution by verb/resource/subresource; distinguish p50 from p99.
3. **Traffic:** requests/second by method, resource, and client where available.
4. **Saturation:** inflight requests, API Priority and Fairness (APF) queues, flow-control drops/rejections, control-plane CPU/memory/network.
5. **Health:** readiness/liveness checks and etcd connection errors.
6. **Audit/change correlation:** changes to AdmissionPolicies, RBAC, CRDs, webhook configurations.

A metrics backend may expose series such as `apiserver_request_total` or latency histograms, though **metric names and labels can change across releases and providers**. Check actual metric exposition, recording rules, and supported dashboards.

### 3.4. Scheduler: is Pod Pending really due to scheduling?

If multiple Pods are Pending:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <PENDING_POD>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp
```

Look for `FailedScheduling`, e.g.:

```text
0/3 nodes are available: 2 Insufficient memory, 1 node(s) had untolerated taint
```

That is **evidence the scheduler could not find a suitable Node** given constraints at that moment. Pending Pods can also stem from volume binding or image setup; do not blame the scheduler for every Pending if `spec.nodeName` is already set or Events indicate another error.

Check alongside:

- CPU/memory/ephemeral-storage `requests` and extended resources.
- `nodeSelector`/affinity/anti-affinity, `topologySpreadConstraints`.
- Taints/tolerations and Node readiness.
- PVC volume topology and storage capacity.
- Pod density / node allocatable limits.
- CA/Karpenter provisioning decisions if used by the cluster.

**Never delete taints or relax hard affinity to preferred in production just to clear Pending.** Constraints may protect availability, data integrity, or isolation.

### 3.5. Controller lag and observedGeneration

To assess whether a controller picked up a new spec, check:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get deployment <DEPLOYMENT_NAME> -o yaml
```

Note:

```text
metadata.generation = 12
status.observedGeneration = 11
```

This signals controller status did not yet reflect spec generation 12 at read time. However, not all resources share identical fields/semantics, and status updates carry natural lag. **Evaluate over a time window alongside workload conditions** rather than paging instantly every time generation exceeds `observedGeneration` for a few seconds.

### 3.6. etcd: critical dependency, not for arbitrary direct access

etcd is the control plane's state store. Signals platform teams monitor:

- Member/quorum health and leader elections.
- Backend commit/WAL fsync latency.
- Disk capacity, fragmentation, and free space.
- Network latency between etcd members.
- Request timeouts, storage errors, and snapshot/restore readiness.

In managed services, you may see only summaries via provider metrics/support. **Never run `etcdctl snapshot restore`, defrag, or quorum edits on a production cluster** simply because a dashboard looks slow. Those are high-risk operations requiring dedicated platform runbooks.

### 3.7. API availability does not equal workload availability

During a brief control-plane partition, already-running Pods can keep serving on the dataplane, while:

- New Pods cannot be scheduled.
- Controllers cannot reconcile changes.
- `kubectl apply`, HPA, and controller updates stall.
- Node statuses report slowly or go `Unknown`.

Maintain two separate alert groups:

1. **Control-plane health:** protects orchestration and self-healing capability.
2. **Service SLOs:** measures transaction and user impact.

An "API server down" alert is critical, yet **does not prove checkout error rate is elevated**; conversely, checkout 5xx can spike due to DB issues even when the API server is completely healthy.

### 3.8. Cluster-wide change conditions

When API latency jumps abruptly, correlate against:

- Controllers/operators recently installed or upgraded.
- Webhook timeouts, new admission policies, API Priority and Fairness queues.
- CRD update/list/watch load.
- Event storms or Pod churn from deployments/health checks.
- Cloud control-plane limits and maintenance events.

**Viewing dashboards alone is not conclusive**; combine audit/change logs, per-resource/verb metrics, and before/after timelines.

## 4. Observing the Node, kubelet, and container runtime layer

### 4.1. Distinguishing Capacity, Allocatable, Requests, and Usage

A Node shows:

```text
Capacity CPU:               4 vCPU
Allocatable CPU:            3800m
Total Pod CPU requests:     3300m
Instantaneous CPU usage:    700m
```

These numbers **do not contradict each other**:

- `Capacity`: physical/virtual resources reported by the Node.
- `Allocatable`: portion available for Pods after subtracting system/kubelet reservations and eviction headroom per platform config.
- **Requests**: figures the scheduler counts when deciding whether a Pod fits on the Node.
- **Usage**: actual measured consumption over a sampling interval, not reserved capacity for new Pods.

700m CPU usage does not mean the scheduler can place a Pod requesting 2000m: by requests, only 500m allocatable remains unrequested. Adding an oversized Pod can stay Pending even when CPU usage graphs look low.

### 4.2. Commands to inspect Node inventory

```bash
kubectl --context <APPROVED_CONTEXT> \
  get nodes -o wide

kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>

kubectl --context <APPROVED_CONTEXT> \
  get node <NODE_NAME> -o yaml
```

Read:

- `metadata.labels` and `spec.taints`.
- `spec.unschedulable`: is the Node cordoned?
- `status.conditions` and update timestamps.
- `status.capacity`, `status.allocatable`.
- The **Allocated resources** section of `describe node`: aggregated requests/limits.
- Non-terminated Pods on the Node and their namespaces.

**Do not equate `SchedulingDisabled` with `NotReady`.** A Ready yet cordoned Node will not normally be picked by the scheduler for new Pods, while running Pods can continue serving.

### 4.3. Common Node Conditions

| Condition | `True` typically means | Action needed |
| --- | --- | --- |
| `Ready` | Kubelet/Node can be considered Ready | Verify actual Pod/runtime health and network |
| `MemoryPressure` | Node is under memory pressure | Check usage/evictions and container OOMs |
| `DiskPressure` | Node is under disk or filesystem pressure per kubelet | Check ephemeral storage, image/container logs, inodes |
| `PIDPressure` | Process ID pressure | Check Pod churn/process leaks and Node limits |
| `NetworkUnavailable` | Network not ready per Node/network integration | Check CNI/Node network and routes |

For `Ready=False/Unknown`, inspect `node.kubernetes.io/not-ready`/`unreachable` taints, kubelet heartbeats, and provider events. `Unknown` usually means **loss of Node visibility** after timeout, not proof the VM was deleted.

### 4.4. Node Leases and heartbeats

Kubernetes uses Lease objects for Node heartbeats alongside NodeStatus updates:

```bash
kubectl --context <APPROVED_CONTEXT> \
  get leases -n kube-node-lease

kubectl --context <APPROVED_CONTEXT> \
  get lease <NODE_NAME> -n kube-node-lease -o yaml
```

**Run only if RBAC permits.** `renewTime` helps gauge the latest heartbeat; still consider clock skew, controller timeouts, kubelet status semantics, and network state. A recently renewed Lease does not prove every container on the Node is Ready or free of CPU/memory pressure.

### 4.5. Kubelet and CRI runtime

Kubelet manages container lifecycles and Pod volume setup on the Node. The CRI runtime (containerd, CRI-O, or another runtime) creates and runs containers. When a Pod fails to run:

```text
API scheduler assigned Node
    ↓
kubelet receives PodSpec
    ↓
image pull / sandbox / CNI / volumes
    ↓
runtime creates container
    ↓
process starts / probes
```

Failures can arise at:

- `ImagePullBackOff`: image, registry, credentials, network.
- `CreateContainerConfigError`: invalid Secret/ConfigMap/key/UID or `securityContext`.
- Prolonged `ContainerCreating`: CNI sandbox, CSI volume mount, runtime.
- `CrashLoopBackOff`: repeated app exits, restarts/backoff.
- `OOMKilled`: process killed due to memory limit/cgroup or pressure conditions.

**Do not try to read container logs before a container has been created.** Start with Pod Events and `containerStatuses`; image pull errors have no application stdout to read.

### 4.6. CPU and memory have multiple measurement dimensions

CPU:

- **Usage**: CPU consumed over time.
- **Requests**: basis for scheduling and CPU share allocation.
- **Limits**: cgroup runtime enforcement/throttling cap.
- **Throttling**: CPU limits can spike latency even when the Node has idle capacity.

Memory:

- **Working set/RSS/cache** are not identical; monitoring backends use differing semantics.
- **Request** is what the scheduler guarantees for placement, not the minimum the app actually uses.
- **Limit** triggers `OOMKilled` if the container exceeds its configured boundary.
- **Node MemoryPressure** can trigger kubelet evictions even if a container has not breached its own limit.

Never compare metrics with different units or sampling methods as equivalent. A dashboard showing "Memory 80%" must state **80% of what: allocatable, limit, request, or total machine capacity?**

### 4.7. When to use `kubectl top`

```bash
kubectl --context <APPROVED_CONTEXT> \
  top nodes

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  top pods

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  top pods --containers
```

These commands require the **Metrics API**, usually served by Metrics Server. In many bare kind clusters, **Metrics Server is not pre-installed**, so `kubectl top` may report:

```text
error: Metrics API not available
```

This indicates a **missing metrics source or API/permission issue**, not proof that Nodes have zero CPU usage or that the cluster is down.

**`kubectl top` is not a historical metrics system**: it provides near-current snapshots only, unsuitable for p99 latency, error budgets, or historical postmortems. Use Prometheus or a managed metrics backend for time series and alerting if available.

### 4.8. When a Node hits `DiskPressure`

Do not hastily delete images/caches/logs on hosts with commands whose impact is unclear. Inspect:

```bash
kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>

kubectl --context <APPROVED_CONTEXT> \
  get pods -A -o wide --field-selector spec.nodeName=<NODE_NAME>
```

Possibilities:

- Container logs growing rapidly, filling the node filesystem.
- Image layers or writable container layers consuming disk.
- Pod `emptyDir`/ephemeral storage exceeding budgets.
- Inode exhaustion despite free byte capacity.
- CSI mount/backend issues.

On managed Nodes, Node/infra owners must handle cleanup per policy. **Never run `rm -rf` inside host/container runtime directories** without understanding the data and kubelet GC behavior.

### 4.9. Node Ready yet one Pod still failing

Node Ready confirms infrastructure health only per Node conditions. A container can still:

- Fail to pull a private image.
- Fail mounting a Secret/PVC.
- Get OOMKilled from a low limit.
- Fail Ready due to probe timeouts.
- Hit application database connection errors.

Layered observability prevents **blaming the entire Node for a single Pod's bug**, while also preventing you from missing Node pressure when multiple Pods on the same Node fail together.

### 4.10. Investigating when multiple Pods on one Node restart

Suppose five Pods across different namespaces on Node A restart within a few minutes:

1. Check Node `Ready`/`MemoryPressure`/`DiskPressure`/`PIDPressure` and Events.
2. Compare container `lastState.terminated.reason` (`OOMKilled`, `Error`, `Completed`, ...).
3. Check timestamps for kubelet/runtime/Node maintenance and CNI/CSI errors.
4. Compare Pods on other Nodes running the same image/version.
5. Correlate deployment/change events and app request metrics.

If only one image revision fails across all Nodes, suspect the app/deployment. If unrelated workloads on a single Node fail simultaneously, prioritize node/runtime/network investigation. **Treat this as a hypothesis, not an automatic conclusion.**

### 4.11. Collecting evidence with least privilege

Node-level logs, profiles, and host filesystems are sensitive areas. App operators typically need only Pod status, Events, metrics, and namespace logs. For kubelet, CRI, or kernel faults, escalate to the platform team with **Node, Pod, timestamp, conditions, and redacted evidence**, rather than launching privileged host-mount Pods yourself.

## 5. Observing the workload layer: Pods and controllers

### 5.1. Pod Phase is only a high-level summary

Pod Phase values:

| Phase | Brief interpretation | Do not infer |
| --- | --- | --- |
| `Pending` | Pod accepted, not all containers ready/running yet | Not necessarily lack of Nodes |
| `Running` | Pod bound to Node, at least one container running/starting/restarting | Not guaranteed app Ready or HTTP 200 |
| `Succeeded` | All containers exited successfully and will not restart | Not an error when a Job finished |
| `Failed` | At least one container failed or Pod could not complete | Check exit code/reason |
| `Unknown` | Reliable Pod status unavailable, often due to lost Node contact | Does not prove Pod vanished from host |

**`CrashLoopBackOff`, `ImagePullBackOff`, and `ContainerCreating` are not Pod Phases.** They are container-related waiting statuses/display reasons typically shown in the `STATUS` column of `kubectl get pods`.

### 5.2. Pod Conditions matter more than STATUS column colors

Common conditions:

- `PodScheduled`: scheduler bound a Node, or recorded why scheduling failed.
- `Initialized`: init containers completed per Pod semantics.
- `ContainersReady`: relevant containers are Ready.
- `Ready`: Pod is ready to serve traffic per readiness gates and containers.
- `PodReadyToStartContainers` in supporting kubelet/Kubernetes versions: sandbox/network setup and container start readiness.

A Pod `Running` with `Ready=False` does not always indicate a runtime crash: a readiness probe may intentionally refuse traffic while a dependency is unavailable. Conversely, `Ready=True` can still return HTTP 500 on a business endpoint **not exercised by the probe**.

### 5.3. Reading full Pod state

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> -o yaml
```

Read:

1. `metadata.ownerReferences`: was the Pod created by a Deployment/ReplicaSet, StatefulSet, Job, or directly?
2. `spec.nodeName` and affinity/taints.
3. `status.phase` and `conditions[].type/status/reason/message`.
4. `status.containerStatuses[]`: ready, started, restartCount, imageID, state, lastState.
5. `status.initContainerStatuses[]`: which init step is failing?
6. `status.startTime` and container terminated timestamps.
7. Recent Pod Events emitted by kubelet/scheduler/CSI/CNI.

**Do not paste full `kubectl get pod -o yaml` output into public tickets** when specs contain env values, secretRefs, token metadata, or internal configs. Capture minimal fields and redact per policy.

### 5.4. JSONPath for reading Pod conditions

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" reason="}{.reason}{"\n"}{end}'
```

This JSONPath prints currently present conditions; not every API/Kubernetes version populates every condition. A missing condition **differs** from `False`: verify against Pod API schema, phase, and cluster version.

### 5.5. Container state, lastState, and restartCount

Example:

```yaml
status:
  containerStatuses:
    - name: api
      ready: false
      restartCount: 5
      state:
        waiting:
          reason: CrashLoopBackOff
      lastState:
        terminated:
          exitCode: 137
          reason: OOMKilled
```

This is an **illustrative status snippet**, not an input manifest. The container is waiting in backoff after terminating due to `OOMKilled`. Still, this alone does not tell you:

- Why memory climbed (leak, load, cache, config?).
- Whether the Pod hit Node-wide `MemoryPressure`.
- Whether the limit is too low or the app is consuming abnormal memory.
- Whether an image/traffic change happened at the same time.

Inspect resource limits, container metrics over time, app logs right before crash, Node conditions, and rollout history before raising memory limits.

### 5.6. Exit codes guide diagnostic direction

| Indicator | Possible meaning | Verify |
| --- | --- | --- |
| `exitCode: 0`, reason Completed | Process exited normally | Did a Job finish, or did a Deployment app exit prematurely? |
| `exitCode: 1` | General application error | Logs/stack trace/arguments |
| `exitCode: 137` | Often related to SIGKILL; may be OOM | `reason: OOMKilled`, cgroups, Node memory |
| `exitCode: 143` | Often related to SIGTERM | Rollout, drain, graceful shutdown path |
| `CrashLoopBackOff` | Kubernetes delaying restarts after repeated failures | LastState, previous logs, Events |
| `ImagePullBackOff` | Retrying failed image pull | Registry, image name, credentials, network |

**Never assume "137 is always OOM"**: SIGKILL has multiple causes. Rely on termination reason, Node Events, runtime evidence, and application timelines.

### 5.7. Liveness, readiness, and startup probes

The three probes answer different questions:

**Liveness:** does the process need restarting because it stopped making progress? When liveness fails past threshold, kubelet may restart the container.

**Readiness:** should this Pod currently be treated as a ready backend for Service endpoint selection? When readiness fails, the Pod can stay Running while marked not Ready.

**Startup:** has the application finished initializing? Protects slow-starting apps so liveness/readiness probes do not act prematurely.

Example:

```yaml
startupProbe:
  httpGet:
    path: /healthz
    port: 8080
  periodSeconds: 5
  failureThreshold: 24
livenessProbe:
  httpGet:
    path: /healthz
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
  periodSeconds: 5
  failureThreshold: 2
```

These are **container field excerpts**. Tune thresholds based on real startup times, latency, and timeouts rather than copying hardcoded values for every app.

**Classic design flaw:** a readiness probe checks an overly sensitive external dependency, causing all Pods to go NotReady together during a brief dependency hiccup even when the app could still serve independent functionality. SLOs and traffic behavior should drive the readiness contract.

### 5.8. Restart loops differ from deployment rollouts

One Pod's `restartCount` increments from a liveness failure; another Pod is deleted and replaced by a newly named Pod during a rollout. The new Pod's `restartCount` may read `0`, yet **the service experienced disruption**.

Therefore monitor:

- Total Pod restarts across remaining replicas.
- New Pods created / churn events / deletions.
- Deployment revisions and rollout duration.
- Readiness/available counts over time.
- Application error rates and latency.

**Never use current `restartCount` sum as your sole reliability metric**: when Pods are replaced, old counters disappear from `kube-state-metrics`.

### 5.9. Deployment desired state and rollouts

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get deployments -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe deployment <DEPLOYMENT_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get replicasets -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout status deployment/<DEPLOYMENT_NAME> --timeout=60s

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout history deployment/<DEPLOYMENT_NAME>
```

`rollout status` can wait and time out. A timeout **does not explain the cause by itself**; inspect Deployment conditions, ReplicaSets, Pods, Events, and images.

Observe:

- `spec.replicas`, `status.replicas`, `updatedReplicas`, `readyReplicas`, `availableReplicas`, and `unavailableReplicas` where present.
- `Available`, `Progressing` conditions and `ProgressDeadlineExceeded` reasons.
- `maxSurge`/`maxUnavailable` and `minReadySeconds`.
- Is HPA or another controller concurrently modifying replicas?

**Do not run `kubectl rollout undo` in production just because a command timed out**; verify revisions, readiness, data compatibility, and change ownership first.

### 5.10. StatefulSet: ordinals, PVCs, and data safety

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get statefulsets -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe statefulset <STATEFULSET_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -l app=<APP_LABEL> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc -o wide
```

Beyond Ready counts, monitor:

- Pod ordinals and stable identities/hostnames.
- PVC per ordinal, volume topology, and CSI attach state.
- Per-member readiness, leader/quorum, replication lag.
- Update strategy and rollout ordering.
- Application state recovery time.

**StatefulSet 3/3 Ready does not prove the database is synchronized or meets business quorum.** DB/replication/operator metrics must be reviewed alongside it.

### 5.11. DaemonSet: coverage across eligible Nodes

DaemonSets manage Node-level agents:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get daemonsets -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe daemonset <DAEMONSET_NAME>
```

Read `desiredNumberScheduled`, `currentNumberScheduled`, `numberReady`, `numberAvailable`, `numberMisscheduled`, and `updatedNumberScheduled` per version. Low Ready counts can stem from:

- Changed Node selectors/taints/tolerations.
- `ImagePullBackOff` on a specific architecture or zone.
- CNI/CSI/host resource errors.
- Node `NotReady` or Pod mid-update.

A failing CNI/CSI/log-collector DaemonSet can affect **multiple workloads on the same Node simultaneously**; correlate with Node conditions and Pod Events.

### 5.12. Job and CronJob: completion is not uptime

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get jobs,cronjobs -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe job <JOB_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -l job-name=<JOB_NAME>
```

For Jobs:

- `Complete`/`Failed` conditions, succeeded/failed/active counts.
- Duration vs. processing SLA.
- Retries/`backoffLimit`, `podFailurePolicy`, resource/time constraints.
- Were output artifacts actually written completely?

For CronJobs:

- Schedule, timezone, `concurrencyPolicy`, `suspend`, `startingDeadlineSeconds`.
- Were Jobs created on schedule?
- Job success ratio and completion time.

**A Job Pod in `Succeeded` phase is healthy when its task finished.** Do not build an alert claiming "every non-Running Pod is broken". For batch jobs, SLIs measure **on-time completion rate and output correctness**, not Pod uptime.

### 5.13. HPA: desired/current and metric quality

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get hpa -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe hpa <HPA_NAME>
```

Inspect:

- Current/desired replicas and `minReplicas`/`maxReplicas`.
- Current metrics, target metrics, missing/unavailable metrics.
- `ScalingLimited`/`AbleToScale`/`ScalingActive` status conditions.
- Stabilization policies/cooldowns.
- Pod requests and metrics availability (CPU utilization is computed relative to requests).

If HPA does not scale, causes may include:

- Metrics API/adapter unavailable.
- Missing or zero CPU requests.
- `maxReplicas` already reached.
- Scale target disallowed or conflicting with another controller.
- Scheduler/Cluster Autoscaler unable to provision Nodes for new Pods.

**Do not confuse rising HPA desired replicas with rising Ready Pods.** HPA may ask for more replicas and the Deployment creates Pods, yet scheduling, storage, or image pulls keep them Pending.

### 5.14. PDB and availability during maintenance

PodDisruptionBudgets bound **voluntary evictions** within a budget, without guaranteeing app health:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pdb -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pdb <PDB_NAME>
```

Observe `currentHealthy`, `desiredHealthy`, `disruptionsAllowed`, selectors, and actual replica counts. `ALLOWED=0` may intentionally protect quorum, or may block node drains when Pods are NotReady. **Never lower a PDB just to speed up node maintenance** without checking SLOs and data safety.

### 5.15. Status table by workload type

| Workload | Desired/observed state to watch | Application signal to add |
| --- | --- | --- |
| Deployment | updated/ready/available replicas, rollout conditions | HTTP/gRPC success, latency |
| StatefulSet | ordinals Ready, PVC attachment, update revisions | DB quorum, replication lag, durability |
| DaemonSet | coverage/ready across eligible Nodes | Agent heartbeats / collector drops |
| Job | completions, failed/active, duration, retries | Output correctness, deadline success |
| CronJob | schedule → Job creation, missed schedules | Business outcome and on-time SLA |
| HPA | current/desired replicas, metrics, scaling conditions | Service saturation and demand |
| Service | EndpointSlices/addresses/ports/readiness | Synthetic request success |
| PDB | available budget, selected Pods | Maintenance safety / app SLO |

Resource types should not share a single naive threshold like "Ready replicas = desired" when a Job is meant to exit or a DaemonSet targets only eligible Nodes.

## 6. Dependencies across workloads, networking, DNS, and storage

### 6.1. A Service runs no process

A Kubernetes Service is an access abstraction pointing to backend Pods. To debug "Service returning errors", inspect:

1. Service name/namespace/type/port/targetPort.
2. Does selector match Pod labels?
3. Do EndpointSlices list accurate Pod addresses, ports, and ready conditions?
4. Is the app process listening on the right interface/port?
5. Are CNI/kube-proxy or the dataplane handling the connection path?
6. Do NetworkPolicies/firewalls/meshes permit the traffic?
7. Is the app returning 2xx or 5xx to requests?

**A Service existing with a ClusterIP does not prove a Ready backend exists.**

### 6.2. Commands to inspect Service and EndpointSlice

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get services -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe service <SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -l kubernetes.io/service-name=<SERVICE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --show-labels -o wide
```

On modern clusters, **EndpointSlice** is preferred over relying solely on the legacy Endpoints API. Still, having an endpoint only shows the controller published backends; **actual connectivity** must be verified with appropriate requests.

### 6.3. Tracing the chain from Pod to Service

```mermaid
flowchart LR
    D["Deployment desired 3"] --> RS["ReplicaSet"]
    RS --> P1["Pod A Ready"]
    RS --> P2["Pod B NotReady"]
    RS --> P3["Pod C Ready"]
    P1 --> ES["EndpointSlice<br/>ready backends"]
    P3 --> ES
    ES --> S["Service"]
    S --> CL["Client"]
```

In this example, Pod B is NotReady so it is excluded from normal Ready backend selection, depending on Service settings and endpoint conditions. **Do not assume every endpoint includes only Ready Pods**: check `publishNotReadyAddresses`, `terminating`/`serving`/`ready` conditions, and headless/StatefulSet Service differences.

### 6.4. DNS: distinguishing resolution from application failure

A client reports:

```text
temporary failure in name resolution
```

Check:

- Pod `dnsPolicy` and resolver configuration.
- CoreDNS availability/logs/metrics within permissions.
- Accuracy of Service name, namespace, and FQDN.
- Network path to DNS Service, CNI, and NetworkPolicies.
- Node resolver / upstream DNS health.

For Service `api` in namespace `shop`, internal hostnames often take the form `api.shop.svc.cluster.local`, though **cluster domain can differ**. Never hardcode `cluster.local` as a universal truth.

If DNS resolves properly yet TCP connections time out, look at network policies, endpoints, routing, or the app. Never edit CoreDNS configuration because an HTTP endpoint returned 500.

### 6.5. NetworkPolicy is intent; the CNI enforces it

Kubernetes NetworkPolicy describes ingress/egress rules. Enforcement depends on the **network plugin/CNI and its capabilities**. Clusters whose CNI does not enforce NetworkPolicy may accept the object without enforcing rules as expected.

To diagnose:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get networkpolicies -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe networkpolicy <POLICY_NAME>
```

Do not assume `NetworkPolicy exists = traffic is definitely blocked`; verify via approved network tests, CNI/flow logs, or network policy reports.

**Never attempt to bypass NetworkPolicy with privileged or `hostNetwork` Pods** in shared environments. That breaks isolation and violates authorized debugging boundaries.

### 6.6. PVC/CSI: a Pod can be scheduled and still stay NotReady

If a Pod has a Node assigned yet lingers in `ContainerCreating`, check:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pvc <PVC_NAME>
```

Indicators:

- `FailedMount`, `FailedAttachVolume`, Multi-Attach.
- PVC `Pending` due to StorageClass/provisioner/volume binding.
- PV `nodeAffinity`/zone mismatching the target Node.
- CSI driver/backend outage or credential/secret errors.
- File permissions/`fsGroup` ownership blocking app writes after mount.

**A Pod Pending with `FailedScheduling` differs from a scheduled Pod failing mount.** Use Pod events and `spec.nodeName` to choose the right investigation path.

### 6.7. PVs and StorageClasses are cluster-scoped

Read-only deep checks:

```bash
kubectl --context <APPROVED_CONTEXT> \
  get persistentvolumes -o wide

kubectl --context <APPROVED_CONTEXT> \
  get storageclasses
```

Run only if RBAC permits. Otherwise, ask storage/platform owners for topology/CSI events. **Never edit `PV.nodeAffinity`, reclaim policies, or delete a PVC** to "test" a mount error; that risks data loss.

### 6.8. Dependency health is a horizontal layer

A failing request can stem from:

- Exhausted database connection pools.
- Queue backlogs and consumer lag.
- Falling cache hit rates.
- DNS/upstream timeouts.
- External payment/auth provider latency.
- Cloud disk/network degradation.

These dependencies intersect workloads and applications. Inspect **dependency latency/error signals** alongside Pod Ready and Node status. Good observability links request/trace IDs, service versions, namespaces, regions, and deployment change IDs where appropriate.

### 6.9. Safe connectivity testing

With permission and owner consent, you can use:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  port-forward service/<SERVICE_NAME> 18080:<SERVICE_PORT>
```

Then in a **separate terminal** on the practitioner's machine:

```bash
curl -i --max-time 5 http://127.0.0.1:18080/healthz
```

**Do not assume every Service exposes `/healthz`**, and never target production Services handling sensitive data for ad-hoc testing. Port-forwarding tests **one specific path**, bypassing components like Ingress, external LBs, and egress policies from other workloads. It does not substitute for end-to-end probes along real user paths.

### 6.10. E2E probes must be independent of the observed path

If probes run **only inside the cluster**, a cluster-wide failure can knock out both the app and the probe, leaving a blind spot. For public SLOs, consider **external synthetic probes** across multiple regions with isolated dependencies.

External probes can also produce false positives from DNS, Internet transit, or probe-provider issues. Combine multiple independent sources and keep a **verification runbook** before declaring a service down.

## 7. Application layer: measuring what users actually experience

### 7.1. Health endpoints and business success differ

An application might expose:

```text
/healthz   → process is not deadlocked, able to run
/readyz    → ready to accept requests per contract
/metrics   → internal telemetry for scraping
/checkout  → real transaction with DB and payment provider
```

Never build a blocking `/healthz` checking every external dependency, or liveness will restart all Pods continuously during DB maintenance. Conversely, a `/readyz` that always returns 200 before configs load will falsely advertise readiness.

**Depending on the app and SLO**, readiness should reflect preconditions to serve **traffic routed to that backend**, while synthetic/business probes measure business logic beyond Pod readiness.

### 7.2. Golden signals

Four signals commonly applied to request-serving systems:

1. **Latency:** time to complete a request or transaction, including p50/p95/p99 distributions.
2. **Traffic:** rate of requests/s, transactions/s, or messages/s.
3. **Errors:** rate of requests failing the service contract, not HTTP 500 alone.
4. **Saturation:** proximity to resource limits—queue length, concurrency, thread pools, DB pools, rate limits.

For example, a gateway handling 200 req/s with 150ms p95 and 0.1% errors can still be experiencing **saturation** as the DB pool nears exhaustion at peak hour. Monitor both leading signals (queue depth) and lagging signals (5xx).

### 7.3. RED and USE

**RED** suits request-driven services:

- **Rate**: request rate.
- **Errors**: error rate.
- **Duration**: latency distribution.

**USE** suits resources:

- **Utilization**: usage during the measurement period.
- **Saturation**: queuing, throttling, or pressure as resources near or pass capacity.
- **Errors**: resource/disk/network/device errors.

Application:

| Component | RED | USE |
| --- | --- | --- |
| HTTP API | req/s, 5xx, p95 | CPU/throttling, thread/DB pool saturation |
| Database | query/s, timeouts/errors, query latency | Connections, disk I/O wait, buffer pool |
| Queue consumer | message rate, failed messages, processing duration | Backlog, consumer lag, busy workers |
| Node | Less directly applicable if not a service | CPU/memory/disk/network usage, pressure, errors |
| Kubernetes API server | API req/s, errors, latency | APF queues, inflight requests, CPU/memory |

**Never substitute API RED for Node USE**, or infer low API p99 from a 20% CPU reading.

### 7.4. Defining SLIs by service contract

An **SLI (Service Level Indicator)** is a quantitative measurement of service behavior, e.g.:

```text
Availability SLI =
  valid successful requests / total valid requests

Latency SLI =
  valid requests completed under 300ms / total valid requests

Batch success SLI =
  jobs completed within SLA / total due jobs
```

Defining "valid request" is crucial:

- Do client-side HTTP 4xx errors count as service errors?
- Does a request succeeding on its 3rd retry count as one attempt or three?
- How are dependency errors accounted for?
- Should `/healthz` or `/metrics` endpoints be excluded from user SLIs?
- For gRPC, examine gRPC status codes and app error contracts, not HTTP transport codes alone.

**Never assume all 4xx are server errors or all 2xx represent successful business transactions.**

### 7.5. SLOs and error budgets

An **SLO (Service Level Objective)** sets a target for an SLI over a window, e.g.:

> Over 30 days, at least 99.9% of valid checkout requests must succeed.

The matching error budget is 0.1% of valid requests over that window. Under a continuous-time model with uniform traffic, 0.1% of 30 days equals **43.2 minutes**, though that is only an intuitive conversion; true request-based SLOs must be calculated from **event counts and traffic distributions**.

An **SLA** is a contractual commitment with terms/penalties; never conflate internal SLOs with legal SLAs.

### 7.6. Burn rate and multi-window alerts

A service with a 99.9% SLO has an allowed error-budget ratio of 0.001. If the recent error ratio hits 0.0144, the budget consumption rate (**burn rate**) is roughly **14.4x** the sustainable rate.

Distinguish:

- **Fast outage/major incident:** high error rate over a short window.
- **Sustained degradation:** moderate error rate persisting over hours/days.
- **Noise:** a few errors during a low-traffic minute swinging ratios sharply.

Multi-window, multi-burn-rate alerting pairs short and long windows to suppress false alarms while catching severe incidents. **Thresholds and windows must be tailored to each SLO and sample size**, never copied blindly from another service.

### 7.7. Percentiles vs. averages

Suppose 100 requests:

- 95 requests take under 100ms.
- 5 requests take 5 seconds.

Averages and p95/p99 tell very different stories; averages hide long-tail latency. With histograms:

- Buckets must span critical latency thresholds.
- Windows need enough samples.
- Aggregate buckets across appropriate dimensions before calling `histogram_quantile`.
- Never take a simple arithmetic mean of per-Pod p99s to estimate Service p99.

**If the metrics backend records only averages without histograms or distributions**, never fabricate a "p99" from an average.

### 7.8. Queue and batch metrics

Async systems need metrics distinct from HTTP APIs:

- Enqueue rate and dequeue/processing rate.
- Queue backlog and age of oldest message.
- Consumer lag, retry counts, and DLQ counts.
- Business event completion rate and missed deadlines.
- Idempotency/conflict rate and data processing accuracy.

Kubernetes Pod Ready/CPU can look completely fine while queue backlogs surge. A `Succeeded` batch Job can still produce **incorrect** reports or incomplete data. Use business SLIs.

### 7.9. Dependency correlation

When latency rises, ask:

1. Which endpoint, user segment, or region?
2. When did the change begin? Any rollout, feature flag, or network change?
3. Which Pod versions, Nodes, or zones are affected?
4. Which traces show slow spans and which dependencies?
5. Do dependency metrics independently confirm degradation?
6. Does the failure correlate with CPU throttling, DB pool exhaustion, or DNS/CSI events?

A timeline with **synchronized clocks, consistent timezones, and request IDs** reduces guesswork. Correlation does not prove causation; confirm with tests or additional evidence.

### 7.10. Alert on actionable impact, not dashboard counts

A good alert specifies:

- **Meaningful symptom:** high SLO burn rate, rising 5xx, missed job deadlines, Node `DiskPressure` affecting workloads.
- **Evaluation window** and noise guards.
- **Owner/on-call team** and priority tier.
- **Runbook:** commands and dashboards to inspect.
- **Actionability:** the recipient can act directly or route cleanly to the owner.
- **Bounded-cardinality labels** so it does not fire thousands of separate alerts per request ID.

Never page on-call because **CPU crossed 60% for 30 seconds** if the app remains healthy and autoscaling has headroom; that may be normal valid load.

## 8. Observability collection architecture

### 8.1. Data sources are not identical

```mermaid
flowchart LR
    AP["Kubernetes API<br/>object statuses / Events"] --> KSM["kube-state-metrics<br/>(if installed)"]
    KL["kubelet / cAdvisor"] --> SCR["Metrics scraper"]
    N["Node OS"] --> NE["node exporter / agent<br/>(if installed)"]
    APP["App /metrics"] --> SCR
    KSM --> SCR
    NE --> SCR
    SCR --> TS["Prometheus / managed TSDB"]
    APP --> OT["OTel SDK/Collector<br/>traces/metrics/logs"]
    APP --> LG["stdout/stderr → log agent"]
    OT --> BK["OTLP / tracing backend"]
    LG --> LB["Log backend"]
    TS --> DASH["Dashboards/alerts"]
    BK --> DASH
    LB --> DASH
```

This diagram shows a **selectable architecture**, not a claim that every cluster runs every component. Managed providers often substitute their own services. Kubernetes out of the box **does not automatically provide full Prometheus, log retention, and tracing backends**.

### 8.2. What does Metrics Server serve?

**Metrics Server** collects near-real-time resource usage metrics from kubelet and serves the metrics API (typically `metrics.k8s.io`) to power:

- `kubectl top node/pod`.
- HPA scaling on CPU/memory resource metrics.

It is **not** a long-term time-series database, does not automatically provide HTTP error rates or tracing, and does not replace Prometheus.

If a kind lab lacks Metrics Server, **do not install an unvetted add-on** just to complete an exercise. You can observe kube objects, logs, and app metrics directly.

### 8.3. kube-state-metrics does not measure live CPU

**kube-state-metrics (KSM)** exposes metrics derived from Kubernetes API object states:

```text
kube_deployment_spec_replicas
kube_deployment_status_replicas_available
kube_pod_status_phase
kube_pod_container_status_restarts_total
kube_node_status_condition
```

These are **example metric families**, varying by KSM version, enabled collectors, and label conventions. KSM does not measure live CPU usage or HTTP p99 latency; it observes **desired/observed API state**.

### 8.4. Kubelet/cAdvisor and node exporter

Kubelet/cAdvisor can export container resource metrics such as:

```text
container_cpu_usage_seconds_total
container_memory_working_set_bytes
container_network_receive_bytes_total
```

Node exporter or Node-level telemetry provides:

```text
node_cpu_seconds_total
node_filesystem_avail_bytes
node_network_receive_errs_total
```

**Never assume exact metric names, labels, or filters exist in a given stack.** Container metrics may differ in cgroup hierarchies, relabeling drops, or runtime/cgroup v2 changes. Avoid treating short container IDs or Pod names as durable identities across rollouts.

### 8.5. Prometheus and scraping

Prometheus typically polls metric endpoints on a schedule:

```text
Target /metrics
    ↓ scrape every N seconds
Time series with labels
    ↓ rules / queries
Dashboards, alerting, recording rules
```

Key signals for **observability health**:

- `up` per target in scrape config.
- Scrape duration and scrape sample counts/errors.
- Ingestion rate, TSDB disk/retention, remote-write queue.
- Recording/alert rule evaluation status.
- Target discovery / `ServiceMonitor` / `PodMonitor` when CRDs are installed.

**`up=1` only states that Prometheus scraped the target successfully**, not that the service returns 200 on business endpoints or that logs/traces are flowing. `up=0` can result from auth/network/scrape-endpoint errors while the app still serves requests.

### 8.6. Prometheus Operator CRDs are not built into Kubernetes

Some stacks use:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
```

or `PodMonitor` to declare scrape targets. These **are not Kubernetes core APIs**; they exist only if Prometheus Operator/stack installed those CRDs.

If `kubectl get servicemonitors` reports "the server doesn't have a resource type", **the cluster is not broken**. Use existing discovery or monitoring architecture instead of deploying a production Operator yourself.

### 8.7. Structured application logs

A useful JSON record:

```json
{
  "timestamp": "2026-11-29T04:30:05Z",
  "level": "WARN",
  "service": "orders",
  "environment": "staging",
  "trace_id": "demo-trace-id",
  "request_id": "demo-request-2",
  "route": "POST /orders",
  "status_code": 503,
  "duration_ms": 500
}
```

Design rules:

- Normalized UTC timestamps in a parseable format.
- Consistent severity and structured event names.
- Service/version/namespace/pod enriched by the collector.
- Route templates instead of raw URLs with IDs (limits cardinality and PII leaks).
- Trace ID/request ID **only when legitimately propagated**; never call random strings traces.
- Defined retention and restricted read access, excluding secrets/passwords/access tokens.

### 8.8. Log pipelines are not the same as `kubectl logs`

Containers write stdout/stderr → CRI/kubelet manage log files → agents/collectors ship to a log backend (if deployed). `kubectl logs` reads container logs **still retained by the Node/runtime**, and does not substitute for centralized logs after Pod deletion/rotation.

On fast crashes, run:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  logs <POD_NAME> -c <CONTAINER_NAME> --previous \
  --timestamps --tail=100
```

`--previous` only helps when a prior container instance's logs are still retained by the runtime. If the Pod was deleted and garbage-collected, query the log backend if collected earlier.

### 8.9. OpenTelemetry, context propagation, and tracing

**OpenTelemetry (OTel)** provides SDKs, instrumentation conventions, protocols (OTLP), and the Collector to process telemetry. A typical pipeline:

```text
App SDK / auto-instrumentation
    ↓ OTLP
OTel Collector agent/gateway
    ↓ processors: batch, filter, resource attrs, sampling
Tracing backend / metrics backend / log backend
```

Connecting spans across services requires propagating **trace context** over HTTP/gRPC/message headers (e.g., W3C `traceparent`). If service A fails to propagate context to B, one transaction splits into disconnected traces.

Trace sampling can be head-based or tail-based depending on backend; **missing spans** do not prove a request never occurred. Never sample away all critical errors without a clear policy and cost evaluation.

### 8.10. Service metadata and correlation

Attach structured attributes:

```text
service.name
service.version
deployment.environment.name
k8s.namespace.name
k8s.pod.name
k8s.node.name
trace_id
span_id
```

These names reflect common OTel conventions; **still verify your exact semantic convention versions and collector mappings**.

Principles:

- Use route templates `/orders/{id}` rather than raw URLs with millions of IDs.
- Avoid user IDs, session IDs, arbitrary IPs, or full stack traces as metric labels.
- Keep high-cardinality correlation IDs in logs/traces with suitable storage.
- Never push sensitive metadata into publicly accessible backends.

### 8.11. Observability pipelines can break too

During an incident:

```text
App keeps serving 1000 req/s
Prometheus target up=0 due to scraper network
Log collector experiencing backpressure
Trace sampling too low
Dashboard: blank, zero errors shown
```

**An empty dashboard is not a healthy state.** Monitor **the pipeline itself**: scrape/ingest lag, dropped samples, exporter queues, remote-write failures, log agent drops, and telemetry gaps.

Alert on loss of critical data sources, while avoiding confusing missing metrics with application downtime when independent synthetic probes remain healthy.

### 8.12. Planning retention, cardinality, and cost

Cost drivers include:

- Overly frequent scrape intervals on every metric.
- Labels with unique values per request, Pod ID, token, or user.
- Histograms with excessive buckets and dimensions.
- Production-wide DEBUG logging on every request.
- 100% trace sampling on high-traffic services.
- Excessively long retention without tiering or privacy reviews.

Set retention based on investigation, SLO, and compliance needs. Keep PII/secrets out of labels, logs, and trace attributes. **Observability must be sustainable and secure**, rather than collecting every byte first and worrying about governance later.

## 9. Querying metrics: sample PromQL and interpretation

**Preconditions:** The examples below **work only when the cluster runs Prometheus or a PromQL-compatible backend scraping the necessary sources**. Kubernetes does not guarantee these exact metric names or labels appear in every cluster. Substitute `namespace`, `job`, `service`, and `route` with **actual labels** emitted by your instrumentation/collector rather than assuming they exist.

### 9.1. Checking scrape targets

```promql
up{job="kubernetes-pods"}
```

Common meaning: `1` if the last scrape succeeded, `0` if it failed. A missing series can mean a **different job name, target not discovered, relabel drop, or broken metrics pipeline**.

**Do not conclude `up=1` means application endpoints return 200**, as an exporter sidecar can still serve metrics while the main app fails.

### 9.2. Deployment desired vs. available

If KSM exports:

```promql
kube_deployment_spec_replicas{namespace="shop", deployment="checkout"}
```

and:

```promql
kube_deployment_status_replicas_available{namespace="shop", deployment="checkout"}
```

Compare both series for desired vs. available. A simple gap expression:

```promql
kube_deployment_spec_replicas{namespace="shop", deployment="checkout"}
-
kube_deployment_status_replicas_available{namespace="shop", deployment="checkout"}
```

**Limits:** KSM scrapes have lag; absent metrics do not automatically equal 0 replicas. Extra labels such as `cluster` or `instance` can affect vector matching, so test against real series and aggregate by appropriate labels.

### 9.3. Node Ready condition

```promql
kube_node_status_condition{condition="Ready", status="true"} == 1
```

This reflects Node Ready from KSM if present. With this filter, non-matching series are dropped; **a missing Node in the output does not distinguish `NotReady` from a Node lacking metrics**. Query all status/condition values or add absence alerts to be certain.

Read further:

```promql
kube_node_status_condition{condition=~"Ready|MemoryPressure|DiskPressure|PIDPressure"}
```

Full interpretation checks `status=true/false/unknown` per condition rather than plotting a single line.

### 9.4. Container CPU usage rate

Example from kubelet/cAdvisor:

```promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="shop",
    container!="",
    container!="POD"
  }[5m])
)
```

Counter `container_cpu_usage_seconds_total` tracks cumulative CPU seconds; `rate(...[5m])` approximates average CPU cores consumed over that window.

A value of `0.7` means roughly 0.7 CPU cores over the window, **not 70% of Node CPU** unless the Node happens to have 1 core and matching basis.

**Limits:** labels and pseudo-containers vary across exporters; inspect actual series before filtering, and do not confuse a 5m rate with instantaneous spikes.

### 9.5. Container memory working set

```promql
sum by (namespace, pod) (
  container_memory_working_set_bytes{
    namespace="shop",
    container!="",
    container!="POD"
  }
)
```

This is a point-in-time **gauge**, so do not wrap it in `rate()` like a counter. Working set differs from RSS, total usage, and limits. To assess OOM risk, compare against:

- Cgroup memory limit/usage semantics.
- Process/heap metrics and GC behavior.
- Node `MemoryPressure`.
- Termination reason `OOMKilled`.
- Short memory spikes falling between scrape intervals.

**High working-set memory alone does not prove a memory leak**; it may reflect caches or active workload demand.

### 9.6. RestartCount over time

KSM may export:

```promql
increase(kube_pod_container_status_restarts_total{
  namespace="shop"
}[15m])
```

This query estimates restarts over 15 minutes **for container series still in view**. However, Pod churn causes series to appear and vanish, so it **does not capture every restart across deleted Pods**. To catch Pod replacement during rollouts or node failures, combine Events, Deployment status, and historical logs.

Adjust metric/label names for your KSM version. Avoid false alarms on Jobs expected to restart per policy or normal Pod replacements.

### 9.7. Application request rate

Assuming app instrumentation:

```promql
sum by (route) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

This computes **request throughput by route** if matching series/labels exist. `http_requests_total` is a common illustrative name, **not a metric built into Kubernetes**.

Never place raw URLs containing user/customer/order IDs into the `route` label; use `/orders/{id}` to control cardinality.

### 9.8. Error ratio by status code

If the app instruments `http_requests_total` with label `code` and HTTP 5xx counts as errors:

```promql
sum(rate(http_requests_total{
  service="checkout",
  code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout"
}[5m]))
```

This gives the 5xx share of request rate in the window. **It is only an SLI proxy** if business failure definitions differ from HTTP 5xx. With gRPC, business errors/timeouts may not match HTTP status codes.

When traffic is zero (`denominator=0`), the result may be empty/NaN/NoData. **Never replace missing data with 100% success.** Define explicit `NoData` rules and minimum traffic guards for alerts.

### 9.9. p95 latency via histograms

Assuming the app exports classic histogram `http_server_request_duration_seconds_bucket` with labels `route` and `le`:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_server_request_duration_seconds_bucket{
      service="checkout"
    }[5m])
  )
)
```

Meaning: estimates p95 per route from aggregated buckets. Watch for:

- Buckets must cover the latency thresholds being evaluated.
- Overly short windows or low traffic cause noisy quantiles.
- Classic vs. native histograms have differing query syntax and capabilities.
- Never average per-Pod p95s; aggregate buckets first, then compute the quantile.
- Do not treat one route's p95 as the latency of all business transactions.

### 9.10. Measuring success per business contract, not just HTTP status

An app may return HTTP 200 with JSON:

```json
{"result":"declined","reason":"payment-provider-unavailable"}
```

If business logic requires payment completion, HTTP 200 is not enough. Instrument:

```text
checkout_attempts_total{result="success"}
checkout_attempts_total{result="payment_failed"}
```

In production, classify failures by **cause/business contract**, avoiding overcounting "success" from client retries or intermediate steps before transaction commit.

### 9.11. Counter vs. gauge vs. histogram

| Type | Characteristics | Common queries |
| --- | --- | --- |
| Counter | Increments on events, resets on process restart | `rate`, `increase` |
| Gauge | Can go up or down | current value, `avg_over_time`, `max_over_time` |
| Classic histogram | Bucket counters + sum/count | `rate` on buckets then `histogram_quantile` |
| Native histogram | Newer histogram representation per backend support | Corresponding native histogram functions |
| Summary | Client-side quantiles/sum/count per library | Cannot aggregate quantiles directly across Pods |

**Never apply `rate` to a memory gauge** or `sum` per-replica p99 values directly. Pick operations matching the **metric type**.

### 9.12. Rates and counter resets

Container/app restarts reset counters to 0. `rate`/`increase` handle counter resets within a range; however, if series identity changes completely or scrapes have wide gaps, data can still be missing.

Example:

```text
t=0  counter=100
t=1  counter=120
t=2  process restart, counter=0
t=3  counter=10
```

Never compute requests as `counter(t3) - counter(t0)` and get `-90` as "negative traffic". Use proper range functions and watch restarts/churn.

### 9.13. Label matching and aggregation

One metric may carry a `cluster` label while another lacks it. Direct subtraction can return empty due to mismatched label sets. Always:

- Inspect actual labels and series.
- Group with `by (cluster,namespace,deployment)` where appropriate.
- Use PromQL vector matching `on()/ignoring()/group_left` **only after understanding cardinality**.
- Never drop `cluster` labels in a way that merges production and staging data together.

**Mixing multiple production/staging environments in one recording rule** can trigger false alerts or hide incidents.

### 9.14. Alerting on missing metrics

A chart may show no data because:

- Target scrapes failed or the exporter is down.
- Metric names/labels changed during an upgrade.
- Query filters the wrong namespace/job.
- The resource was deleted.
- Collector pipeline lag or remote-write drops.

Never treat an empty vector as zero by default for every metric. For some signals, **absence itself is the incident** (probe/collector outage); for others, absent series are normal (Pods scaled to 0).

### 9.15. From PromQL to safe action

A "container CPU usage rising" alert should lead to:

1. Checking app request rate/latency and SLOs.
2. Inspecting CPU throttling, CPU requests/limits, and Node allocatable.
3. Correlating against new deployments or traffic patterns.
4. Investigating CPU hotspots if profiling permissions exist.
5. Adjusting config/scale via owner/runbook and verifying metrics afterward.

**Never bump CPU limits/replicas or delete production Pods** based solely on a high CPU graph.

## 10. Practical `kubectl` commands and when to use them

### 10.1. Verify context before every query

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> \
  cluster-info

kubectl --context <APPROVED_CONTEXT> \
  get namespaces
```

**In production, specifying the right context is mandatory.** Never rely on whichever context happens to be active or shown in a terminal prompt; multiple clusters often share identical namespace and workload names.

### 10.2. Namespace overview snapshot

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get deployment,statefulset,daemonset,job,cronjob,pods,hpa,pdb -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get service,ingress,pvc -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -o wide
```

This provides a **snapshot**, does not guarantee RBAC allows every resource type, and cannot replace long-term trends. Custom CRDs such as custom autoscalers/operators will not appear in this list.

### 10.3. Viewing ordered Event history

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>
```

Distinguish object creation time from last observed occurrence of an Event; Events may be aggregated or expired. Read Events **together with** current Pod and controller status rather than relying on one stale Event line to claim a failure is still active.

### 10.4. Viewing logs for a Pod/container

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  logs <POD_NAME> -c <CONTAINER_NAME> \
  --since=15m --timestamps --tail=200
```

Flags:

- `-c` specifies the container when a Pod has sidecars or init containers.
- `--since=15m` bounds the window, avoiding streaming millions of lines.
- `--timestamps` prepends log stream timestamps.
- `--tail` returns the most recent lines, not necessarily everything from the last 15 minutes if output is large.

**Never run unbounded `logs` commands in production** on Pods emitting massive or sensitive output; it adds load and risks exposing data.

### 10.5. Viewing logs from the previous container instance

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  logs <POD_NAME> -c <CONTAINER_NAME> \
  --previous --timestamps --tail=200
```

Helpful for `CrashLoopBackOff` when a previous container instance exists; not always available. If the Pod was deleted and garbage-collected by the runtime, use the centralized log backend if collected earlier.

### 10.6. Following logs in labs or when approved

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  logs -f <POD_NAME> -c <CONTAINER_NAME> \
  --since=1m --timestamps
```

Following opens a long-lived stream; stop with Ctrl+C. Use only with clear debugging intent and authorization. **Never open hundreds of follow streams against the API server** during an incident.

### 10.7. Watching Pod changes over time

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --watch
```

Watch shows transitions while active, **not a complete historical timeline**; disconnects/compaction can occur, and events prior to starting watch are not fully replayed.

### 10.8. Inspecting revisions instead of rolling back blindly

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout history deployment/<DEPLOYMENT_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe deployment <DEPLOYMENT_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get replicasets -o wide
```

If `updatedReplicas` increased at the same time error rates spiked, that is **correlative evidence** to investigate the revision. Rollbacks require change approval to avoid breaking DB schema migrations or data compatibility.

### 10.9. When `kubectl top` fails

```bash
kubectl --context <APPROVED_CONTEXT> \
  get apiservices | grep metrics
```

The command above relies on shell `grep`; where unavailable, omit filtering and inspect `get apiservices`. Optional check:

```bash
kubectl --context <APPROVED_CONTEXT> \
  api-resources --api-group=metrics.k8s.io
```

An API service can exist yet be unhealthy or restricted by RBAC, causing `top` to fail. **Never deploy Metrics Server into production yourself** just to fix a read-only command, as it touches kubelet TLS/network settings and cluster resources.

### 10.10. Capturing minimal evidence in a ticket

A solid incident ticket records:

```text
UTC timestamp and local timezone:
Cluster/context (excluding credentials):
Namespace / workload / owner:
Service SLI/error/latency symptom:
Affected replicas / pods / nodes / zones:
Pod conditions / lastState / events:
Deployment revision / change window:
Traffic / dependency metrics:
Hypotheses and evidence:
Actions taken / not taken:
Rollback/verification plan:
Links to authorized dashboards/traces/logs:
```

**Never paste kubeconfigs, Bearer tokens, Secret values, or user PII** into tickets. When sharing logs, redact sensitive fields and apply policy-compliant retention/access limits.

## 11. Kind lab: contrasting Kubernetes Ready with an app returning 503

### 11.1. Objectives and principles

In this lab, the learner deploys a minimal HTTP app inside a **dedicated kind cluster** with:

- `/healthz`: returns 200 for liveness.
- `/readyz`: returns 200 for readiness.
- `/`: returns 200 for successful requests.
- `/fail`: **intentionally returns 503** solely to observe application-level failure signals, **without** failing readiness.
- `/metrics`: exposes a Prometheus-style counter by HTTP status for **demo business requests**.
- Structured JSON logs for each demo request excluding health/ready/metrics.

Key takeaway to demonstrate:

> A Pod can report `Ready=True` and a Deployment `READY 1/1` while a business request to `/fail` returns 503. Both **Kubernetes workload status** and **application success/SLI** are needed.

**The lab includes no Prometheus or OTel collector by default**; you read `/metrics` directly via port-forward. This verifies an instrumented endpoint, **not scraping, storage, or alerting**.

### 11.2. Safety boundaries

```text
kind cluster:         observe-lab
kubectl context:      kind-observe-lab
namespace:            observability-lab
Deployment:           demo-web
Service:              demo-web (ClusterIP)
HTTP port:            8080
Image:                python:3.12-alpine (demo; production requires digest pinning)
App:                  Python standard library, no DB or external API calls
Data:                 in-memory counters only
Secrets/PVC/hostPath: none
Stress/load:          not required
```

**Never run on production or multi-user clusters**, and never expose this app publicly. Send only a few requests via `localhost` to generate signals; never generate traffic storms or run `kubectl delete pod` to manufacture failures.

### 11.3. Checking tools and cluster ownership

```bash
kubectl version --client
kind version
kind get clusters
```

If `observe-lab` already exists and you do not know its owner, **stop and pick a different cluster name**; never delete an unknown cluster to reuse the name. For a new dedicated cluster:

```bash
kind create cluster --name observe-lab

kubectl config get-contexts

kubectl --context kind-observe-lab cluster-info

kubectl --context kind-observe-lab get nodes -o wide
```

`kind create cluster` provisions local infrastructure and requires a container engine and kubeconfig. This step is **executed by the learner**; the lesson text does not claim the lab has already been run.

If no container engine is available, cluster creation is restricted, or CPU/RAM is limited, you can still complete exercises by **reading manifests and predicting outputs** without touching shared clusters.

### 11.4. Creating an isolated namespace

```bash
kubectl --context kind-observe-lab \
  get namespace observability-lab
```

Only if the namespace does not exist and you own the cluster:

```bash
kubectl --context kind-observe-lab \
  create namespace observability-lab
```

Never use the `default` namespace for experiments when a cluster hosts other workloads. Verify context before every write command.

### 11.5. `demo-app.yaml` manifest

Save locally as `demo-app.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: observability-lab
  labels:
    app: demo-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: python:3.12-alpine
          imagePullPolicy: IfNotPresent
          command: ["python", "-u", "-c"]
          args:
            - |
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
              import json
              import threading
              import time

              counts = {"200": 0, "404": 0, "503": 0}
              lock = threading.Lock()

              class Handler(BaseHTTPRequestHandler):
                  def log_message(self, format, *args):
                      return

                  def reply(self, status, payload, content_type="text/plain"):
                      body = payload.encode("utf-8")
                      self.send_response(status)
                      self.send_header("Content-Type", content_type)
                      self.send_header("Content-Length", str(len(body)))
                      self.end_headers()
                      self.wfile.write(body)

                  def do_GET(self):
                      started = time.perf_counter()
                      route = self.path.split("?", 1)[0]
                      if route in ("/healthz", "/readyz"):
                          self.reply(200, "ok\n")
                          return

                      if route == "/metrics":
                          with lock:
                              snapshot = dict(counts)
                          lines = [
                              "# HELP demo_http_requests_total Demo HTTP requests",
                              "# TYPE demo_http_requests_total counter",
                          ]
                          for code, value in snapshot.items():
                              lines.append(
                                  'demo_http_requests_total{code="' +
                                  code + '"} ' + str(value)
                              )
                          self.reply(200, "\n".join(lines) + "\n")
                          return

                      status = 503 if route == "/fail" else (
                          200 if route == "/" else 404
                      )
                      with lock:
                          counts[str(status)] += 1

                      self.reply(
                          status,
                          json.dumps({"route": route, "status": status}) + "\n",
                          "application/json"
                      )
                      print(json.dumps({
                          "ts_unix": time.time(),
                          "level": "ERROR" if status >= 500 else "INFO",
                          "event": "demo_request",
                          "route": route,
                          "status_code": status,
                          "duration_ms": round(
                              (time.perf_counter() - started) * 1000, 3
                          )
                      }), flush=True)

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
          ports:
            - containerPort: 8080
              name: http
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 2
          resources:
            requests:
              cpu: 25m
              memory: 48Mi
            limits:
              memory: 192Mi
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: observability-lab
spec:
  type: ClusterIP
  selector:
    app: demo-web
  ports:
    - name: http
      port: 8080
      targetPort: http
```

**Design notes:**

- This is a **public learning image** with a mutable tag and no digest pin: production requires image scanning, signature/trust checks, and digest pinning.
- `python:3.12-alpine` runs a single HTTP process using the Python standard library; it makes no external DB calls and stores no credentials.
- Non-root `securityContext`, dropped capabilities, `RuntimeDefault` seccomp, and read-only rootfs avoid needing a privileged Pod.
- `PYTHONDONTWRITEBYTECODE=1` avoids creating bytecode caches inside the read-only root filesystem.
- API probes call only `/healthz` and `/readyz`; `/fail` is **excluded** from probe checks.
- The app **excludes probe and `/metrics` calls from demo business counters** so health checks do not skew success ratios.
- Metrics use only a fixed three-value `code` label: keeps cardinality minimal and interpretation clear.
- `counts` lives solely in **one process's** memory; restarts or Pod replacements reset the counters.
- `ThreadingHTTPServer` and a mutex keep concurrent counter updates safe across a few simultaneous requests.
- NGINX, service mesh, Ingress, and OTel are omitted from this lab to focus cleanly on distinguishing layers.

**Compatibility risks:** image/runtime/platform policies may differ; if the Pod does not become Ready, inspect Events, Pod logs, and Node before relaxing policies. Never turn this lab into disabling `SecurityContext` or installing out-of-scope monitoring stacks.

### 11.6. Dry-run and apply

```bash
kubectl --context kind-observe-lab -n observability-lab \
  apply --dry-run=server -f demo-app.yaml -o name

kubectl --context kind-observe-lab -n observability-lab \
  diff -f demo-app.yaml
```

`kubectl diff` can exit with code `1` simply because differences exist. Server dry-run validates API admission/schema, **not image pulls or process runtime success**.

After confirming cluster/context and namespace:

```bash
kubectl --context kind-observe-lab -n observability-lab \
  apply -f demo-app.yaml

kubectl --context kind-observe-lab -n observability-lab \
  rollout status deployment/demo-web --timeout=180s

kubectl --context kind-observe-lab -n observability-lab \
  get deployment,pods,service -o wide
```

If rollout times out, **do not claim the lab succeeded**. Inspect `describe` Events and logs per the troubleshooting steps; never run stress/load tests.

### 11.7. Observing from Deployment down to Pod

```bash
kubectl --context kind-observe-lab -n observability-lab \
  describe deployment demo-web

kubectl --context kind-observe-lab -n observability-lab \
  get pods -l app=demo-web -o wide

kubectl --context kind-observe-lab -n observability-lab \
  get pods -l app=demo-web \
  -o custom-columns=NAME:.metadata.name,PHASE:.status.phase,NODE:.spec.nodeName

kubectl --context kind-observe-lab -n observability-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Expected once the image pulls successfully:

- Deployment `READY 1/1`.
- One Pod Running/Ready.
- Pod bound to a Node.
- Events may include `Scheduled`, `Pulling`/`Pulled`, `Created`/`Started`; not all Events are guaranteed depending on retention/aggregation.

**Do not conclude application SLIs are healthy just from `1/1 Ready`.** Next we intentionally hit a failing endpoint.

### 11.8. Checking EndpointSlice

```bash
kubectl --context kind-observe-lab -n observability-lab \
  get endpointslices -l kubernetes.io/service-name=demo-web -o wide

kubectl --context kind-observe-lab -n observability-lab \
  describe service demo-web
```

Expect an EndpointSlice listing the demo Pod's endpoint. If empty, check Pod readiness, selectors/labels, Service `targetPort`, and namespace. **A Service existing does not guarantee Ready endpoints.**

### 11.9. Opening port-forward without exposing to the Internet

In **terminal A**:

```bash
kubectl --context kind-observe-lab -n observability-lab \
  port-forward service/demo-web 18080:8080
```

Keep terminal A running; `kubectl port-forward` opens a temporary tunnel rather than creating an Ingress or public LoadBalancer. Do not switch to `--address 0.0.0.0` unless required; localhost is safer.

In **terminal B** on the same machine:

```bash
curl -sS -i --max-time 5 http://127.0.0.1:18080/healthz

curl -sS -i --max-time 5 http://127.0.0.1:18080/readyz

curl -sS -i --max-time 5 http://127.0.0.1:18080/
```

Expect 200 responses when the app is healthy. If local port 18080 is already taken, pick another free local port and update `curl` commands rather than killing other processes.

### 11.10. Inducing a controlled application error

Still in terminal B:

```bash
curl -sS -i --max-time 5 http://127.0.0.1:18080/fail
```

Expected:

```text
HTTP/1.0 503 Service Unavailable
...
{"route": "/fail", "status": 503}
```

**This is an intentional demo-endpoint error**, not a Node, Service, PSA, or CSI outage. `/fail` returns 503 while `/healthz` and `/readyz` stay 200, so the Pod stays Ready. That is the core lesson: **workload health does not mean every business request succeeds**.

Never hit `/fail` on any production service; this endpoint exists only in the lab code.

### 11.11. Reading application metrics directly

```bash
curl -sS --max-time 5 http://127.0.0.1:18080/metrics
```

Example after one `/` request and one `/fail` request:

```text
# HELP demo_http_requests_total Demo HTTP requests
# TYPE demo_http_requests_total counter
demo_http_requests_total{code="200"} 1
demo_http_requests_total{code="404"} 0
demo_http_requests_total{code="503"} 1
```

**Actual counts may differ** if you made extra calls or the process restarted. How to read:

- Counter 200 increments on successful demo requests.
- Counter 503 increments when calling `/fail`.
- Health checks and metric scrapes **do not** increment demo counters in the code.
- These are **single-process/Pod** metrics, not Service-wide aggregates or Prometheus time series.

If counters reset to 0, check Pod replacements/restarts; **do not conclude traffic vanished** while forgetting in-memory counters are ephemeral.

### 11.12. Reading JSON logs for the requests

```bash
kubectl --context kind-observe-lab -n observability-lab \
  logs deployment/demo-web -c app --since=10m --timestamps --tail=100
```

With one Pod, `logs deployment/demo-web` picks that Pod cleanly. With multiple Pods, target **a specific Pod name** to avoid thinking you retrieved all logs.

Sample log:

```json
{"ts_unix":1795926000.0,"level":"ERROR","event":"demo_request","route":"/fail","status_code":503,"duration_ms":0.324}
```

Timestamp, duration, and numbers above are illustrative. Correlation summary:

| Source | Observed | Conclusion |
| --- | --- | --- |
| Deployment | 1/1 Ready | Kubernetes workload satisfied readiness |
| Pod | Running, Ready | Process/Pod serving per probes |
| EndpointSlice | Backend present | Service has published endpoints |
| curl /healthz | HTTP 200 | Health endpoint responding |
| curl /fail | HTTP 503 | Intentional application request failure |
| /metrics | Counter 503 incremented | Application error signal instrumented |
| stdout log | `demo_request` event, status=503 | Failing request context captured |

**Do not say "Kubernetes health checks are broken"**: they are answering the `/healthz`/`/readyz` questions defined by the app. For business success, build proper SLIs/probes.

### 11.13. Is `kubectl top` needed in the lab?

You can try **read-only**:

```bash
kubectl --context kind-observe-lab top nodes

kubectl --context kind-observe-lab -n observability-lab top pods
```

In a bare kind cluster, Metrics Server is usually absent, so the command may report `Metrics API not available`. **That is a valid finding**: you verified telemetry limits.

Do not install Metrics Server with TLS verification disabled or overly broad permissions just to "pass". The lesson already covers app metrics, Pod state, and logs without needing `metrics-server`.

### 11.14. Optional: comparing replicas before and after scaling

To observe desired-state reconciliation, **only inside the kind lab cluster**:

```bash
kubectl --context kind-observe-lab -n observability-lab \
  scale deployment/demo-web --replicas=2

kubectl --context kind-observe-lab -n observability-lab \
  rollout status deployment/demo-web --timeout=180s

kubectl --context kind-observe-lab -n observability-lab \
  get pods -l app=demo-web -o wide
```

With two replicas:

- Deployment can reach `2/2 Ready`.
- Each Pod maintains **its own in-memory counters**.
- Port-forwarding to the Service connects to **one backend**; hitting `/metrics` repeatedly does not aggregate counters across both Pods.
- A real metrics backend must scrape all Pods/targets and sum across appropriate labels to measure Service totals.

Restore lab scale:

```bash
kubectl --context kind-observe-lab -n observability-lab \
  scale deployment/demo-web --replicas=1

kubectl --context kind-observe-lab -n observability-lab \
  rollout status deployment/demo-web --timeout=180s
```

**Scaling down deletes a Pod along with its counters**: they live in memory only, unpersisted. That illustrates the gap between API state, local app metrics, and long-term observability backends.

### 11.15. Safe cleanup

Stop `port-forward` in terminal A with **Ctrl+C**. On **your own kind cluster**, verify:

```bash
kubectl --context kind-observe-lab cluster-info

kubectl --context kind-observe-lab -n observability-lab \
  get deployment,service,pods
```

Delete the two objects in the manifest:

```bash
kubectl --context kind-observe-lab -n observability-lab \
  delete -f demo-app.yaml
```

If the namespace belongs exclusively to the lab and holds no other data/resources:

```bash
kubectl --context kind-observe-lab \
  delete namespace observability-lab
```

Only when the **entire kind cluster** is your own disposable resource:

```bash
kind delete cluster --name observe-lab
```

The last command deletes the entire kind cluster, not just a namespace. **Never run it on shared clusters or without confirming ownership.**

### 11.16. What the lab proves, and what it does not prove

When executed successfully, the lab **proves**:

- Desired replicas and observed Pod readiness are visible from the Kubernetes API.
- Service/EndpointSlice shows backends linked to Pods.
- HTTP 503 can occur while a Pod remains Ready.
- Structured app logs and app counters capture the same business error.
- Metrics Server may be absent in kind, yet observability extends well beyond `kubectl top`.

The lab **does not prove**:

- Prometheus/OTel is scraping or shipping metrics/traces.
- Production SLOs, availability, or error budgets.
- Real user Ingress/LB/network paths.
- Multi-zone HA, HPA, or Cluster Autoscaler.
- Control-plane/etcd latency or cloud provider metrics.
- Enforced NetworkPolicy, CSI, or security telemetry.

Document actual outputs and skipped steps honestly. **Never mark "lab passed" after only reading the manifest.**

## 12. Layered incident troubleshooting workflow

### 12.1. From user symptom to infrastructure hypothesis

Upon receiving "checkout errors" or "Pending Pods rising", first:

1. **Confirm impact:** are error rate, latency, or failed transactions actually rising, or is telemetry simply missing?
2. **Determine scope:** one route, one version, one namespace, one Node/zone, or cluster-wide?
3. **Pinpoint timeline:** when did errors start relative to deployments, infra changes, or traffic peaks?
4. **Inspect outside-in:** user/app → Service/Pod/workload → Node/CSI/CNI → control plane, or start from the layer with clear symptoms.
5. **Form falsifiable hypotheses:** what evidence supports or weakens each hypothesis?
6. **Take small, owned, reversible actions:** never change multiple controls at once.
7. **Verify recovery across both app SLOs and workload/infrastructure.**

**Never open an incident by "deleting all Pods to retry".** That destroys evidence, risks losing ephemeral state, and increases disruption.

### 12.2. General decision tree

```mermaid
flowchart TD
    A["Alert or user error report"] --> B{"Do app SLIs and synthetic probes<br/>confirm the issue?"}
    B -->|"No / missing data"| C["Check telemetry gaps,<br/>scope, and timestamps"]
    B -->|"Yes"| D{"Affects one service<br/>or multiple services?"}
    D -->|"One service"| E["Deployment revision, Ready Pods,<br/>Service endpoints, app traces/logs"]
    D -->|"Multiple services"| F["Shared Node/zone/CNI/DNS/CSI,<br/>control plane, external deps"]
    E --> G{"Pods NotReady<br/>or restarting?"}
    G -->|"Yes"| H["Pod conditions, lastState,<br/>events, previous logs, limits"]
    G -->|"No"| I["App endpoints/DB/queues,<br/>errors, latency, traces"]
    F --> J{"Multiple Pods on same Node<br/>with pressure?"}
    J -->|"Yes"| K["Node kubelet/CRI, disk/memory,<br/>platform investigation"]
    J -->|"No"| L["Shared network, provider,<br/>DNS, storage, dependencies"]
    C --> M["Verify metric/log/tracing sources<br/>and fallback observations"]
    H --> N["Hypothesis → approved action → verify"]
    I --> N
    K --> N
    L --> N
    M --> N
```

This tree does not imply every incident has a single root cause. For example, Node `DiskPressure` and application write errors can both stem from surging log volume; fixing log retention poorly can trigger a repeat incident.

### 12.3. P0/P1: major user impact

When SLO burn rate spikes:

- Verify the **alert source** and request volume.
- Check for concurrent deploys, rollouts, or config changes.
- Check Ready Pods, Service endpoints, and shared infrastructure.
- Engage app, platform, storage/network/dependency on-call as needed.
- Prioritize restoring service per approved runbooks.
- Freeze non-essential changes if directed by the incident commander.
- Save minimal evidence before failing Pods disappear.

**Do not wait to gather every possible metric before taking an obviously safe mitigating action** during severe user impact. Observability informs decisions—it must not delay recovery.

### 12.4. Pod Pending: separating scheduling from runtime

Sequence:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> \
  -o jsonpath='{.spec.nodeName}{"\n"}{.status.phase}{"\n"}'
```

- **No Node, `FailedScheduling`:** check resource requests, taints, affinity, topology spread, volume binding.
- **Node assigned, `ContainerCreating`:** check image pull, CNI/sandbox, volume attach/mount, runtime.
- **Started then `CrashLoop`:** check process exit, config, probes, OOM, app dependencies.

**Never add Nodes blindly** if Pods are Pending because a PVC only binds in a zone lacking eligible Nodes, or required affinity blocks placement on new Nodes.

### 12.5. Pod CrashLoopBackOff: clear diagnostic path

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  logs <POD_NAME> -c <CONTAINER_NAME> \
  --previous --timestamps --tail=200
```

Read:

- `lastState.terminated.reason/exitCode/finishedAt`.
- `OOMKilled` vs. app error vs. liveness kill.
- Environment/config/Secret mounts (without printing Secret values).
- Startup/readiness/liveness thresholds and logs.
- Image version/command/workingDirectory and filesystem permissions.
- Node pressure and deployment events.

`CrashLoopBackOff` can be a **downstream symptom**: Pods restart because a liveness probe checks an external DB while the DB is the true root cause.

### 12.6. ImagePullBackOff: application has not started

When Events report registry auth, manifest not found, rate limit, or network timeout:

- Check image repository/tag/digest in spec.
- Verify `imagePullSecret` exists and ServiceAccount/Pod references match (without printing secrets).
- Check registry availability, proxies, DNS, and network.
- Check image architecture vs. node OS mismatches.
- Correlate with image promotion pipelines and deployment revisions.

**Do not look to app logs as a primary source** when the container could not be pulled or created.

### 12.7. OOMKilled and Node MemoryPressure

Observed OOM:

```text
Pod lastState: reason=OOMKilled
Container limit: 128Mi
Usage before death: 120Mi, sampled every 30s
Node Ready, MemoryPressure=False
```

Valid conclusion: the container was OOM-killed per runtime/kubelet evidence. **You cannot rule out a spike past 128Mi between samples.** Next:

1. Review app memory profiles, GC, heaps, and caches.
2. Compare requests, limits, and actual peaks.
3. Check request rate / traffic spikes.
4. Decide whether to fix a leak, lower concurrency, or adjust limits.
5. Canary test and monitor p95 and error rate post-change.

If `Node MemoryPressure=True` and multiple Pods are evicted, expand investigation beyond a single container's limit.

### 12.8. Service has endpoints yet HTTP returns errors

Observed:

```text
Deployment: 3/3 Ready
Service: 3 ready endpoints
Client: 10% HTTP 503
```

Prioritize:

- Classify whether 503 comes from the app, gateway/mesh, or external LB.
- Inspect error rates by route, version, and zone.
- Cross-check trace spans and app logs.
- Check timeout/retry policies, connection pool saturation, and queues.
- Check whether newly rolled-out endpoints have not warmed up yet.
- Test along the **real user path**, not just `port-forward`.

Never restart all Pods solely because a Service errors; if root cause is DB pool saturation, mass restarts trigger a connection storm.

### 12.9. DNS failures

If multiple applications report resolution timeouts:

1. Check CoreDNS endpoints/Pods and health metrics within permissions.
2. Check recent NetworkPolicy/CNI changes around failure onset.
3. Check upstream DNS / Node resolvers and network reachability.
4. Distinguish one service's typoed FQDN from cluster-wide DNS errors.
5. Check DNS request latency/errors and app retry behavior.

If only one Pod has unusual DNS settings, inspect its `dnsPolicy`/`dnsConfig` before altering CoreDNS cluster-wide.

### 12.10. Volume mounts and data corruption are separate layers

A Pod stuck in `ContainerCreating` with `FailedAttachVolume` may stem from CSI/backend issues, topology, or a volume still attached elsewhere. **Never force-detach an RWO volume** while the prior writer may still be active.

A `Running` Pod whose DB cannot read data files may hit **permissions, filesystem corruption, or schema mismatches**. Successful volume mounting does not guarantee data integrity; engage storage/app owners and follow backup/restore procedures.

### 12.11. kube-apiserver failing while the app keeps serving

If `kubectl get pods` times out for a minute while external synthetic probes stay green:

- Distinguish kubeconfig/VPN/client network issues from API server outages.
- Use platform monitoring for the API server, admission webhooks, and etcd.
- Track independent app SLIs for user impact.
- Watch controller ability to reconcile, scale, or replace Pods during the disruption.

**Never declare "no incident" just because users see no errors yet**, as control-plane loss strips away the cluster's self-healing ability.

### 12.12. Dashboard exists yet queries return no data

If today's charts go blank:

- Check whether metric names, labels, or schemas changed after an upgrade.
- Check target `up`, scrape errors, and collector logs.
- Check retention, remote-write backlogs, and TSDB capacity.
- Verify dashboard timestamps and time range.
- Cross-check with read-only Kubernetes API commands and synthetic probes.

**Never fill missing gaps with zeros**, as that turns lost telemetry into fake "zero traffic / zero latency".

### 12.13. Classifying by blast radius

| Scope | Priority suspect | Evidence |
| --- | --- | --- |
| One endpoint, multiple Pods | App code/dependency/feature flag | Traces, route metrics, logs |
| One image revision | Rollout/config/image regression | ReplicaSet/deployment history |
| One Pod | Crash/OOM/config/volume/local dependency | LastState, previous logs, Pod events |
| One Node, multiple namespaces | kubelet/CRI/Node pressure/CNI/CSI | Node conditions, co-located Pod events |
| One zone | Capacity, PV topology, provider network | Node labels/zone, CSI/storage |
| Multiple namespaces sharing a DB | Shared dependency outage | DB metrics, tracing |
| Entire cluster API failing | API server/etcd/admission/APF | Control-plane metrics/audit |
| Dashboard blank, app healthy | Collector/scrape/TSDB | `up`, ingest lag, synthetic probes |

**Tables generate hypotheses, not proof.** A global network fault can look like a single-route failure if only that route calls the impacted dependency.

## 13. Alerting, dashboards, and useful correlations

### 13.1. Three alerting tiers

Classify alerts into:

1. **User-impact paging:** SLO burn rate, checkout error ratio, objective-breaching latency with sufficient traffic.
2. **Risk/capacity alerts:** Node `DiskPressure`, PDB budget exhausted before maintenance, HPA pinned at `maxReplicas` under rising load, PVC nearing full.
3. **Telemetry health alerts:** critical scrape target loss, log collector drops, trace ingestion failures, API audit pipeline stalled.

Each tier has different urgency and recipients. **Never page app on-call every time a single Pod restarts once** when the Deployment has healthy replacements and SLOs hold.

### 13.2. Decision-flow dashboard layout

Order a service dashboard top to bottom:

```text
Top row: SLO / user impact
  availability, latency, traffic, errors, error budget

Second row: application internals
  endpoint breakdown, dependency latency, queue lag

Third row: Kubernetes workload
  desired/ready/available replicas, Pod restarts, rollouts

Fourth row: infrastructure
  Node pressure, CPU/memory/disk, CSI/CNI metrics

Fifth row: telemetry integrity
  scrape health, ingest lag, missing signals
```

Do not stack infrastructure graphs at the top, burying user-facing symptoms. Moving from user SLIs down to Node metrics clarifies **how an infrastructure shift affects user experience**.

### 13.3. When to alert on resource thresholds

Resource alerts should reflect concrete consequences:

- `NodeDiskPressure=True` persisting with Pods affected.
- Low PVC free space **and** projected exhaustion faster than response time.
- HPA at `maxReplicas` **and** rising latency, errors, or saturation.
- Rising CPU throttling alongside tail latency, not raw CPU usage alone.

A flat 80% memory threshold cannot apply uniformly across **RSS, working set, JVM heap, Node memory, and cgroup memory**. Define denominator and metric semantics before alerting.

### 13.4. Alert routing and inhibition

A CNI failure can generate hundreds of Pod warnings. Alerting systems should:

- Group alerts by cluster/zone/service/root symptom.
- Surface one root-cause infrastructure alert when evidence and ownership are clear.
- Inhibit clearly dependent alerts when a parent alert fires, without suppressing user SLO alerts.
- Use time-bounded, audited silences during planned maintenance.
- Include dashboard and runbook links, not just "FIRING".

**Never silence all production alerts indefinitely** to cut noise; that blinds you to real outages.

### 13.5. Observability changes require controlled rollouts too

Changing scrape intervals, histogram buckets, labels, or OTel sampling can:

- Spike ingest/storage costs.
- Break existing alert rules or dashboard queries.
- Exhaust collector CPU/memory.
- Alter SLI meanings via route/status cardinality changes.
- Break correlation with traces and logs.

Process: source review → staging/canary → measure volume and cost → versioned rollout → verify alerts → rollback if signals drop. Observability is **production infrastructure**, not just a dashboard page.

### 13.6. Protecting privacy

Avoid:

- Raw URLs containing customer IDs, phone numbers, or emails in Prometheus labels.
- Query parameters, Authorization headers, or Secret values in logs.
- Trace attributes holding tokens or banking details.
- Unencrypted/unrestricted/unexpired heap dumps.
- Node-wide log access for users responsible for one namespace.

Enforce route templates, redaction, attribute filtering, RBAC, encryption, and retention. Incident analysis must never cause a data breach.

### 13.7. Two-layer recovery verification

After fixing an incident, verify both:

**Kubernetes:** Pod Ready/Available counts, Node conditions, EndpointSlices, CSI/CNI, and controllers stable.

**Application/user:** error ratios and latency back within SLO, synthetic transactions succeeding, queue lag falling, DB replication/quorum healthy, and no dangerous backlog remaining.

If Pods show 3/3 Ready while payment errors remain 10%, **you cannot declare the incident resolved**.

## 14. Production runbook: layer-by-layer health check

### 14.1. Preconditions before inspecting data

This runbook focuses on **read-only observation**, not arbitrary cluster mutations. Before starting:

- Confirm cluster/context, environment, and namespace.
- Confirm you hold read permissions for the right resources/logs; never escalate to `cluster-admin` simply because access is narrow.
- Align incident time in UTC and dashboard timezone.
- Identify workload and monitoring owners.
- Capture user impact if known: success ratio, latency, failed business operations.
- Check data sensitivity before sharing PodSpecs, logs, or traces.

**Any mutating action**—scaling, `rollout undo`, uncordon, deleting Pods/PVCs, editing probes, or changing policies—requires a change/incident owner following established procedures. Never execute mutations blindly from learning materials.

### 14.2. Step 1 — Check SLIs and external signals

Fill in:

```text
Service / route / business transaction:
Expected SLO:
Observed success ratio:
Observed p95/p99 latency:
Current request rate / sample volume:
Affected regions / user segments:
Independent synthetic probe:
Start time and duration:
Recent changes:
```

If error rate spikes on a single route, do not assume the entire region's cluster is broken. If dashboards lack data, inspect collector pipelines and independent probes.

### 14.3. Step 2 — Snapshot Kubernetes workloads

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get deployment,statefulset,daemonset,job,cronjob,pods,hpa,pdb -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get service,ingress,pvc -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -o wide
```

Not every resource type exists in every namespace; `No resources found` for one type is not automatically an error. On `Forbidden`, record the RBAC limit rather than claiming the resource is down.

### 14.4. Step 3 — Deployment, ReplicaSets, and revisions

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe deployment <DEPLOYMENT_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get replicasets -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout history deployment/<DEPLOYMENT_NAME>
```

Answer:

- How do spec replicas compare to Ready/Available?
- Which update revision is rolling out?
- Are new Pods hitting probe failures, image pull errors, or OOMs?
- Is `ProgressDeadlineExceeded` or `minReadySeconds` slowing convergence?
- Is HPA adjusting replicas concurrently?
- Is GitOps/Helm/an operator reconciling changes back?

### 14.5. Step 4 — Pod/container investigation

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  logs <POD_NAME> -c <CONTAINER_NAME> \
  --since=15m --timestamps --tail=200

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp
```

If a container restarted, try `logs ... --previous` if retained. Cross-check Pod conditions, `lastState`, `restartCount`, image/version, `volumeMounts`, probes, and Node assignment.

**Do not hunt for app stack traces in a container that never started.** `ImagePullBackOff`/`FailedMount` require Events, runtime, registry, and CSI evidence.

### 14.6. Step 5 — Nodes and resources

```bash
kubectl --context <APPROVED_CONTEXT> \
  get nodes -o wide

kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>

kubectl --context <APPROVED_CONTEXT> \
  top nodes
```

`top` works only when the Metrics API is available. If absent, check the platform's resource metrics dashboard or note "cannot read usage from metrics.k8s.io". Do not mistake a `top` error for a dead Node.

Compare:

- Node pressure, readiness, taints, maintenance state.
- `Capacity`/`Allocatable` vs. Pod requests.
- CPU/memory usage over time.
- Disk/storage saturation, PID pressure.
- Whether co-located Pods share the failure pattern.

### 14.7. Step 6 — Network/Service and storage

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe service <SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -l kubernetes.io/service-name=<SERVICE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get networkpolicies

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc -o wide
```

Questions:

- Does the Service have valid ready backends?
- Is there a `port`/`targetPort` mismatch?
- Did CNI/NetworkPolicy/mesh rules change near incident onset?
- Is DNS resolution failing or is the app timing out?
- Is the PVC `Bound`/mounted cleanly, or are driver/backend reporting `Multi-Attach`/`FailedMount`?

**Never alter network policies or delete PVCs in production to test an unverified hypothesis.**

### 14.8. Step 7 — Application request and dependency signals

Inspect:

- Error ratio and latency by **route and version**.
- Trace IDs for a sample of failing requests.
- Structured app logs with request IDs, without exposing secrets.
- Dependency errors/latency: DB, cache, queue, external providers.
- Thread pools, concurrency, connection pools, queue depth.
- Response distributions, especially tail latency.

If errors occur on just one route after a feature flag toggle, Kubernetes infrastructure is likely unrelated background. Investigate code/config/dependencies before restarting Pods.

### 14.9. Step 8 — Compare with control plane

If multiple namespaces or Nodes are impacted:

- Kubernetes API server errors, latency, and admission status.
- Scheduler `Pending`/`FailedScheduling` trends.
- Controller `observedGeneration` lag and reconciliation errors.
- etcd health via platform dashboards.
- API audit/config changes when authorized.

In managed Kubernetes, read only provider-exposed telemetry; never assume access to etcd or control-plane hosts.

### 14.10. Step 9 — Build a hypothesis and take controlled action

Template:

```text
Symptom:
Scope/time:
Hypothesis A:
Evidence supporting A:
Evidence against A:
Safest read-only next check:
Proposed change and owner:
Expected positive effects:
Failure/stop conditions:
Rollback:
Verification SLI and Kubernetes status:
```

If remediation is needed, make **one clear, targeted change at a time** per approved runbooks. Rolling back an image revision may help, unless the older image is incompatible with a newer database schema.

### 14.11. Step 10 — Verify true recovery

Closure criteria:

- User-facing app success and latency stable across an adequate observation window.
- Queue/dependency backlogs and retries back to acceptable levels.
- Deployment/StatefulSet desired vs. available stable, Pod restarts normal.
- Node pressure, CSI, CNI, and DNS confirmed stable by evidence.
- Telemetry pipeline operating normally—not "blank charts".
- If rolled back, source of truth (GitOps/Helm) reconciled with running state.
- Postmortem/follow-up actions recorded to prevent recurrence.

**Never close an incident just because `kubectl get pods` shows all `Running`** if request errors or business failures continue.

### 14.12. Dedicated workflow for missing telemetry

If Prometheus or the log backend is down:

1. Distinguish a collector outage from an application outage via synthetic probes and `kubectl`.
2. Check target discovery, scrape, ingest, and remote-write metrics if available.
3. Rely on surviving sources: Events, API status, provider health, app logs, external probes.
4. Never let `NoData` evaluate to `OK` on SLO alerts.
5. Follow the observability platform's incident process; restore telemetry and mark the blind-spot gap.

**Never fabricate fake "success" by interpolating over gaps without annotation.** Document data coverage gaps in the post-incident timeline.

### 14.13. On-call handoff checklist

| Item | Verified | Owner |
| --- | --- | --- |
| Right cluster/context | Exact context and namespace recorded | App on-call |
| Business SLI impacted? | SLO/error/latency/traffic | Service owner |
| Deployment rollout state | Revisions, ready/available | App owner |
| Pod/container failures | LastState/Events/logs | App + platform |
| Node conditions | Ready/pressure/requests/usage | Platform |
| Service endpoints | EndpointSlice/port readiness | App/network |
| DNS/CNI | Resolution/policies/connectivity | Network/platform |
| PVC/CSI | Mount/data integrity | Storage |
| Dependencies | DB/queue/external calls | Dependency owner |
| Control plane | API/scheduler/controller/etcd | Platform/provider |
| Telemetry health | Scrape/ingest/logs/traces | Observability |
| Recovery verification | User SLI + workload state | Incident commander |

## 15. Operational scenarios across layers

### 15.1. Scenario A — Pod Running yet readiness false

Deployment `READY 0/3` while Pods stay in `Running` phase. Liveness passes, while readiness probe `/readyz` returns 503 because the app failed to load configuration.

**Analysis:** The process is alive yet unready for traffic; it may be missing a ConfigMap, Secret, or dependency. Read Pod conditions, readiness failure Events, and logs. **Never raise liveness thresholds to "fix readiness"** when the causes are unrelated.

### 15.2. Scenario B — Deployment 3/3 yet checkout errors

All Pods are Ready and EndpointSlices full, yet checkout error ratio is 15%. Traces show rising payment provider latency.

**Analysis:** Kubernetes health does not guarantee business success. SLIs, tracing, and dependency metrics lead to root cause; restarting the Deployment will not fix the provider.

### 15.3. Scenario C — Node Ready yet Pod Pending

Node reports Ready with low CPU usage. A new Pod requests 4 CPU while the Node has only 1 CPU Allocatable left after requests; `FailedScheduling: Insufficient cpu`.

**Analysis:** The scheduler evaluates requests vs. allocatable and constraints, not instantaneous CPU usage. Plan sizing and capacity properly rather than faking smaller resource requests arbitrarily.

### 15.4. Scenario D — Pod CrashLoopBackOff from process exit 1

Container repeatedly exits with code 1 due to a missing env var, increasing Pod `restartCount`. Previous app logs report `config validation failed`.

**Analysis:** This is an app/config startup failure, not a `NotReady` Node. Inspect ConfigMap/Secret references (without printing values) and source manifests.

### 15.5. Scenario E — Exit 137 is not always OOM

Container terminated with exit code 137; responder assumes a memory leak. Yet `reason` is not `OOMKilled`, and the Pod was force-terminated during maintenance.

**Analysis:** Exit code 137 typically indicates SIGKILL; confirm with termination reason, Events, and Node timeline. Never assume OOM from exit code alone.

### 15.6. Scenario F — Repeated OOMKilled even though Node has free memory

Container limit is 128Mi; Node has gigabytes of free RAM, yet the app consumes 200Mi and gets OOMKilled.

**Analysis:** Container memory limits are enforced regardless of idle Node RAM. Profile app memory or right-size limits instead of judging by total Node capacity.

### 15.7. Scenario G — Liveness restarts app when DB is unavailable

Every Pod's liveness probe queries the DB; a brief DB outage restarts every Pod, slowing recovery.

**Analysis:** Misdesigned probe contracts turn dependency hiccups into restart storms. Separate liveness (process progress) from readiness (ability to serve) and business SLIs.

### 15.8. Scenario H — Overly permissive readiness causes 500s

`/readyz` always returns 200 before routes and caches load. EndpointSlice marks the Pod Ready, and client calls hit HTTP 500.

**Analysis:** Tie readiness to actual app readiness conditions and add synthetic business probes; do not blame Kubernetes for app-defined probe logic.

### 15.9. Scenario I — Kube API slow while Service keeps responding

`kubectl get pods` takes 10 seconds, while Ingress traffic to Pods stays smooth.

**Analysis:** Control plane and dataplane are decoupled. Check apiserver latency/APF/etcd while monitoring user SLIs and autoscaling/reconciliation responsiveness.

### 15.10. Scenario J — One Node NotReady while app keeps 4/5 Pods

Node A loses heartbeats; one Pod on A goes `Unknown`, while 4 Pods on B/C stay Ready and SLIs show no errors.

**Analysis:** Infrastructure carries risk and reduced redundancy even before users feel impact. Watch Node recovery, Pod rescheduling, PDBs, and capacity ahead of traffic growth.

### 15.11. Scenario K — Node DiskPressure from container logs

Node filesystem nears full and Pod evictions begin. One service's logs surged after enabling DEBUG.

**Analysis:** Observability can create infrastructure pressure. Reduce log volume via controlled config/rotation changes rather than deleting runtime directories manually.

### 15.12. Scenario L — `kubectl top` reports Metrics API not available

In kind, `kubectl get pods` works while `kubectl top pod` errors.

**Analysis:** Metrics Server may be missing, unhealthy, or blocked by RBAC. Do not conclude the cluster lacks resources or workloads aren't running; inspect statuses, logs, and synthetic probes.

### 15.13. Scenario M — Prometheus target `up=1` yet app returns HTTP 500

Exporter serves metrics normally (`up=1`), while service request metrics show surging 5xx.

**Analysis:** Scrape health does not equal application health. Rely on SLI metrics and traces; an exporter can stay alive independently of failing business handlers.

### 15.14. Scenario N — Blank dashboard while service serves normally

Prometheus remote-write queue suffers backpressure, leaving dashboards empty for 15 minutes while external synthetic probes still return 200.

**Analysis:** Prioritize fixing the telemetry pipeline and document the data gap. Probes alone don't guarantee perfection, nor should you declare a user outage without evidence.

### 15.15. Scenario O — Pod `restartCount=0` yet service suffered disruption

A Deployment rollout replaces all Pods; every new Pod shows `restartCount=0`, yet user errors spiked during rollout due to slow warmup.

**Analysis:** `restartCount` tracks within a single container/Pod lifetime; track Pod churn, EndpointSlice readiness, rollout history, and SLIs over time.

### 15.16. Scenario P — Kubernetes Events past TTL

The next morning, a Pod that hit `FailedScheduling` has no Events left. An operator concludes no scheduling failure ever happened.

**Analysis:** Events have limited retention and aggregation; use long-term event collection, audits, and metrics for multi-day postmortems.

### 15.17. Scenario Q — StatefulSet 3/3 yet heavy DB replication lag

Three Pods are Ready and PVCs Bound, yet a follower lags 10GB behind the leader after 10 minutes.

**Analysis:** Pod Ready does not replace application-level consistency. Track DB quorum/replication metrics, lag alerts, and runbooks; never roll or delete PVCs just to shrink lag.

### 15.18. Scenario R — Job Succeeded yet output data incomplete

Kubernetes Job shows `Complete=1`, exit 0, yet the output CSV misses 20% of records because the app swallowed batch errors.

**Analysis:** Job completion measures process exit only. Business SLIs must verify output correctness, completeness, and validation checks.

### 15.19. Scenario S — HPA raises desired replicas while Pods stay Pending

Traffic climbs; HPA sets desired=12, Deployment ready=6, and 6 new Pods sit Pending due to `nodeAffinity`/requests lacking matching Nodes.

**Analysis:** HPA requests desired replicas, while scheduler/Cluster Autoscaler/CSI provide placement; watch SLOs and topology. Never equate HPA activity with successful scaling.

### 15.20. Scenario T — Service has ClusterIP yet zero endpoints

Service selector `app=api` while Pods carry `app=api-v2`. The Service exists, yet EndpointSlice has zero ready backends.

**Analysis:** Compare Service selectors against Pod labels and readiness conditions rather than debugging DNS over missing endpoints.

### 15.21. Scenario U — DNS resolution fails in a single namespace

One namespace recently applied an egress NetworkPolicy denying DNS, while other namespaces resolve normally.

**Analysis:** Egress network policy on an enforcing CNI likely blocks DNS; inspect policy rules, namespace selectors, and ports. Never restart CoreDNS cluster-wide when evidence isolates one namespace.

### 15.22. Scenario V — PVC Bound yet Pod stuck in ContainerCreating

PVC Bound to an RWO disk in zone A; Pod scheduled onto Node A2 while the volume has not detached from Node A1, reporting `Multi-Attach`/`FailedAttachVolume`.

**Analysis:** Scheduling succeeded; CSI attach/detach is the blocker. Never force-detach while the previous writer might still be running.

### 15.23. Scenario W — Zone-specific errors after rollout

A new app revision runs only in zone B due to topology. Zone B error rate spikes while zone A stays healthy, leaving overall Service error rate at 3%.

**Analysis:** Aggregate SLIs mask localized failures. Slice by zone/revision within reasonable cardinality and compare Node/CNI/CSI/dependency metrics.

### 15.24. Scenario X — Histogram p99 wrong from averaging Pods

A dashboard averages the p99s of 10 Pods when one Pod receives 90% of traffic.

**Analysis:** Percentiles do not aggregate linearly by averaging. Aggregate histogram buckets/distributions first before computing quantiles.

### 15.25. Scenario Y — Counter drops after restart

App `http_requests_total` drops from 10,000 to 0 on Pod restart; a dashboard taking raw end-minus-start reports `-10,000` requests.

**Analysis:** Counter resets require `rate`/`increase`, plus handling churn/series identity. Never subtract raw start/end counter snapshots across restarts.

### 15.26. Scenario Z — Metric cardinality explosion

A developer adds raw `user_id` and `request_id` as Prometheus labels. TSDB swells by millions of series and Prometheus lags.

**Analysis:** Use route templates and low-cardinality labels for metrics, keeping correlation IDs in logs/traces; enforce budgets and label filtering instead of dumping every request attribute into metric labels.

### 15.27. Scenario AA — Missing trace due to broken propagation

Trace from API gateway stops at service A, while service B logs errors at the same time. The HTTP client between A and B did not forward `traceparent`.

**Analysis:** Distributed tracing requires end-to-end instrumentation and context propagation. Missing span B does not mean B wasn't called; cross-check logs, request IDs, and network evidence.

### 15.28. Scenario AB — Thousand Pod restart alerts after a Node outage

One Node fails, rescheduling hundreds of Pods. Per-Pod alerts flood channels despite a single shared Node/CNI root cause.

**Analysis:** Group/inhibit alerts by root cause while keeping user SLO alerts active; never silence all notifications or mask independent outages.

### 15.29. Scenario AC — API audit reveals config change

Error rate jumps after Service `targetPort` changed. API audit shows a pipeline updated the Service at 12:05.

**Analysis:** Change timestamp is strong correlative evidence; verify actual Service endpoints/ports, app listeners, and rollback plans without blaming individuals prior to reviewing the change process.

### 15.30. Scenario AD — Synthetic probe green while customers report errors

The probe calls only `GET /healthz`, whereas real `POST /checkout` requests require the database and payment gateway.

**Analysis:** The probe does not exercise the real business path. Build isolated, controlled synthetic journeys without using real payment accounts or triggering unintended side effects.

## 16. Practice, analysis, and design exercises

### 16.1. Exercise 1 — Draw the four-layer diagram

Draw a diagram for the `orders` service:

- Clients call `GET /orders/{id}` through Ingress/LB.
- Service routes to two Deployment Pods.
- Pods run on different Nodes.
- The app calls a database and a queue.
- Control plane manages Pods/Nodes.

List **one metric signal, one log/Event, and one status check** at each relevant layer. Why should you not draw the Kubernetes API server as an inline hop traversed by **every HTTP request**?

### 16.2. Exercise 2 — Classify signals

Classify:

```text
kube_node_status_condition
http_requests_total
kubectl logs pod-x
kubectl get events
API audit log: user PATCH deployment
OpenTelemetry span payment-service
heap profile
```

Which signal answers "are there errors", "where is the error", "who made the change", and "which function uses CPU"? Which signals lack long default retention?

### 16.3. Exercise 3 — Running differs from Ready

Pod phase `Running`, `ContainersReady=False`, Deployment `READY 1/2`. The app configures a readiness probe hitting `/readyz`.

1. How many containers could currently be running?
2. Which fields in Pod conditions should you inspect?
3. Are Service endpoints guaranteed to include both Pods?
4. If `/healthz` returns 200, does that explain why readiness is false?

### 16.4. Exercise 4 — Deployment desired vs. available

Given:

```yaml
spec:
  replicas: 5
status:
  replicas: 5
  readyReplicas: 3
  availableReplicas: 2
  updatedReplicas: 5
```

Identify which number represents:

- Desired.
- New template Pods.
- Ready.
- Available.

Why does `updatedReplicas=5` not prove the rollout succeeded cleanly? If `minReadySeconds` is configured, why can Ready and Available differ?

### 16.5. Exercise 5 — ObservedGeneration

Deployment `metadata.generation=17`, `status.observedGeneration=16`. What can this indicate? Why is a brief lag not necessarily an incident? When should you inspect controller metrics/logs?

### 16.6. Exercise 6 — Resource requests vs. usage

A Node has:

```text
CPU capacity:        8 cores
CPU allocatable:     7500m
Current requests:    6800m
CPU usage:           2100m
Pending Pod request: 1000m
```

Assuming no other constraints, do CPU requests fit? Why is "CPU usage is only 2100m so it must fit" flawed reasoning? What else besides CPU could still block the Pod?

### 16.7. Exercise 7 — Analyzing Node conditions

Node A:

```text
Ready=True
MemoryPressure=False
DiskPressure=True
PIDPressure=False
spec.unschedulable=False
```

Identify Pod risks, what platform owners need to handle, and which read-only commands to run. Why must you not immediately run `rm -rf /var/lib/containerd`?

### 16.8. Exercise 8 — Node Ready yet cordoned

A Node is `Ready=True` and `SchedulingDisabled`. Existing Pods keep serving while new Pods do not schedule onto it.

Explain the difference between `NodeCondition Ready` and `spec.unschedulable`. In what maintenance scenario does this state make sense? When must you not `uncordon` it yourself?

### 16.9. Exercise 9 — Exit 137, 143, and OOMKilled

Given three Pod terminations:

```text
Pod A: exitCode=137, reason=OOMKilled
Pod B: exitCode=137, reason=Error
Pod C: exitCode=143, reason=Error
```

Which case provides the clearest OOM evidence? What additional Events, Node details, or rollout timelines are needed for the other two? Why is an exit code alone insufficient to determine absolute root cause?

### 16.10. Exercise 10 — Readiness, liveness, startup

An app needs 90 seconds to load a model at startup before serving HTTP.

Design `startup`/`liveness`/`readiness` probes so it does not restart repeatedly before becoming ready. Should liveness probe DB readiness? Explain using each probe's purpose and workload SLOs.

### 16.11. Exercise 11 — CrashLoopBackOff with no previous logs

A Pod is in `CrashLoopBackOff`, and `kubectl logs --previous` errors because the prior container instance has no retained logs.

List the next steps:

- Pod `describe`/`lastState`.
- Events and image/config.
- Log backend if collected beforehand.
- Kubelet/runtime observations via platform.
- Distinguishing missing logs from an error-free app.

### 16.12. Exercise 12 — Service with zero Ready backends

Service selector `app=orders`, Pod labels `app=orders-v2`.

1. Which command inspects the Service selector?
2. Which command lists EndpointSlices?
3. Which command checks Pod readiness?
4. Why does the Service ClusterIP still exist?
5. Where should the label/selector fix be applied per source of truth and approvals?

### 16.13. Exercise 13 — Distinguishing networking from app timeouts

A client reports:

```text
name resolution failed
```

in one namespace while other namespaces succeed. List five causes to verify before altering CoreDNS (`dnsPolicy`, `NetworkPolicy`, Service FQDN, CNI, Node DNS). Identify a read-only command supporting each check.

### 16.14. Exercise 14 — PVC Pending vs. FailedMount

Two Pods:

```text
A: Pending, spec.nodeName empty, Event FailedScheduling due volume binding
B: spec.nodeName=worker-b, ContainerCreating, Event FailedMount
```

Why do these two Pods require different investigations? How do you inspect PVC/PV/StorageClass/CSI Events with least privilege? Why must you not force-detach or delete the PVC immediately?

### 16.15. Exercise 15 — HPA desired does not equal app capacity

HPA `desired=10`, `current=6`, Deployment `available=6`, four Pods Pending due to `Insufficient memory`.

Explain the controllers/metrics involved and how to measure user impact. If Node CPU usage is low while requests are high, how does that affect scheduling new Pods?

### 16.16. Exercise 16 — Job Complete yet SLA failed

A CronJob runs hourly; the Job hits `Complete=True` yet finishes 45 minutes past deadline with incomplete output records.

Propose three SLIs suited for Jobs and business pipelines. Why should you not page on "Pod phase Succeeded" as an error?

### 16.17. Exercise 17 — SLIs and SLOs

An API records:

```text
10,000 valid requests in window
9,950 successes
50 failures
SLO success target: 99.9%
```

Compute:

- Success ratio.
- Error ratio.
- Allowable error budget across 10,000 requests per SLO.
- By how many requests the budget was exceeded.

Explain how to interpret this if all 50 failures happened in one minute and traffic is unevenly distributed.

### 16.18. Exercise 18 — HTTP status vs. business success

An application returns HTTP 200 with payload:

```json
{"state":"failure","reason":"inventory_unavailable"}
```

If business requires successful order placement, which SLI fits? Should HTTP 200 unconditionally count as success? How do you instrument a counter without putting order IDs into metric labels?

### 16.19. Exercise 19 — PromQL counters and gauges

Classify:

```text
http_requests_total
container_cpu_usage_seconds_total
container_memory_working_set_bytes
kube_deployment_status_replicas_available
http_server_request_duration_seconds_bucket
```

Which metrics need `rate`/`increase`, and which are gauges? Why must you not apply `rate` to working-set memory like you do to CPU seconds?

### 16.20. Exercise 20 — Error rate query

Given:

```promql
sum(rate(http_requests_total{service="orders",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="orders"}[5m]))
```

Explain numerator/denominator, zero traffic (`denominator=0`), and why not all 4xx count as app errors. If the app uses gRPC, what must be watched?

### 16.21. Exercise 21 — p95 latency and histograms

You have 3 Pods receiving 10%, 20%, and 70% of traffic. A dashboard averages their three p95 values.

Why does that average fail to represent Service-wide p95? Explain how to compute `histogram_quantile` after aggregating buckets by `le` and `route`.

### 16.22. Exercise 22 — Missing metrics

A Prometheus dashboard for `container_cpu_usage_seconds_total` goes blank after a kubelet upgrade.

Checklist:

- Check target `up`/scrape errors.
- Check changed metric names and labels.
- Check relabel/drop rules and remote write.
- Check access permissions and endpoint availability.
- Cross-check with `kubectl` status and synthetic probes.

Why is interpreting `NoData = 0 CPU` dangerous?

### 16.23. Exercise 23 — Logs, traces, and request correlation

A transaction calls:

```text
gateway → orders → inventory → payment
```

List fields needed in structured logs/traces to connect spans without leaking PII. What role does W3C `traceparent` play? Why can sampling omit a span?

### 16.24. Exercise 24 — Metric cardinality

A developer adds labels:

```text
user_id
request_id
url_full_path
pod_uid
```

to every request counter. Identify which labels pose cardinality risks and propose alternative `route`/`service`/`status`/`cluster`/`namespace` labels. Which layer belongs for correlation IDs?

### 16.25. Exercise 25 — Lab HTTP 503 scenario

Following §11, record:

1. Actual cluster/context/namespace used.
2. Deployment desired/Ready before testing.
3. Pod conditions and Node assignment.
4. Whether EndpointSlice is populated.
5. Output of `/healthz` and `/readyz`.
6. Output of `/fail` returning HTTP 503.
7. `/metrics` counter incrementing for `code="503"`.
8. Matching JSON log with route/status.
9. Whether the Pod remained Ready after the failing request.
10. Cleanup on the dedicated cluster.

**Never mark test PASS without running on a real cluster.** Explain why HTTP 503 here is an **intentional demo app response**, not a cluster-down condition.

### 16.26. Exercise 26 — Two replicas, per-process counters

After scaling the demo Deployment from one to two Pods:

- How does `port-forward` to the Service pick a backend?
- Why can two calls to `/metrics` return different counts?
- Which backend can a Prometheus scraping the Service via one endpoint miss?
- Design target discovery/aggregation to measure total requests across the entire Deployment.

Never assume summing raw live-Pod counters is exact unless Pod churn/restarts are handled.

### 16.27. Exercise 27 — User impact vs. infra risk

Node A is `NotReady`, yet SLO success is 99.99% with traffic served by Pods on B/C. Determine:

- Is a user outage proven yet?
- What headroom/HA risks remain?
- Which team should be alerted at what severity?
- How to monitor Node recovery, rescheduling, PDBs, and available replicas?

### 16.28. Exercise 28 — Multi-layer incident

After a rollout:

```text
Deployment desired=6, Ready=4
2 Pods Pending due to PVC zone topology
HTTP 5xx: 8%
Node B: DiskPressure=True
Prometheus target: up=1
```

Formulate three falsifiable hypotheses. Specify what app, workload, Node, and storage data to inspect before making edits. Why does `up=1` not disprove a user outage?

### 16.29. Exercise 29 — Designing user-first alerts

Design three alerts:

1. Fast checkout error-budget burn rate.
2. Queue backlog rising steadily without yet breaching SLA.
3. Log collector losing connection to the backend on one Node.

Each alert needs metric, scope, window, rationale for threshold, owner, severity, and runbook. Explain how to prevent alert storms when a Node outage fires hundreds of Pod alerts.

### 16.30. Exercise 30 — Timeline-based incident report

Suppose:

```text
10:00 Deployment revision incremented
10:03 Error rate jumped from 0.1% to 12%
10:04 Ready replicas dropped from 5 to 3
10:05 Two Pods CrashLoopBackOff
10:06 Previous logs report missing config
10:12 Owner rolls back per change plan
10:18 Ready 5/5, Error rate back to 0.1%
```

Write a concise report covering:

- Trigger, timeline, and timezone.
- User impact and window.
- Evidence from SLIs, Deployment, Pods, and logs.
- Root-cause hypothesis and verification.
- Action, rollback, and verification.
- Follow-ups such as canary config validation, rollout monitoring, and alert improvements.

**Do not equate timestamp correlation with proven root cause without inspecting the actual image/config diff and detailed logs.**

## 17. Common misconceptions about Kubernetes observability

**False:** "Healthy cluster means every application is definitely healthy."  
**True:** Control plane, Nodes, and Pods can all be Ready while business requests fail due to dependencies, code, or data.

**False:** "Deployment `READY 3/3` proves 100% of requests succeed."  
**True:** Ready counts reflect probes and controller state; verify success ratios, latency, and synthetic transactions.

**False:** "Pod phase `Running` means containers have no errors."  
**True:** A Running Pod can still be NotReady, have restarting containers, and serve HTTP 5xx.

**False:** "`CrashLoopBackOff` is a Pod Phase."  
**True:** It is a container waiting/backoff state, not one of the standard Pod phases.

**False:** "A non-Running Pod is always an incident."  
**True:** A Job Pod in `Succeeded` is normal completion; interpret relative to workload/controller semantics.

**False:** "Pod exit code 137 always proves a memory leak."  
**True:** Verify `reason: OOMKilled`, Node/cgroup status, memory usage, and timeline.

**False:** "Container `OOMKilled` means the Node ran out of RAM."  
**True:** Containers enforce their own memory limits and can OOM even with plenty of free Node RAM.

**False:** "Node Ready means the scheduler can place any Pod on it."  
**True:** The Node could be cordoned, lack allocatable requests, or fail taints/affinity/volume topology.

**False:** "Node CPU usage at 10% leaves plenty of room to schedule a 4-core Pod."  
**True:** The scheduler checks resource requests vs. allocatable and constraints, not instantaneous usage alone.

**False:** "`SchedulingDisabled` and `NotReady` are the same state."  
**True:** Cordon/unschedulable and Node readiness have independent meanings.

**False:** "A recent Node Lease proves all Pods are Ready."  
**True:** Node heartbeats reflect only Node liveness, not application/path-level readiness.

**False:** "`kubectl top` errors mean the cluster is down."  
**True:** Metrics Server/Metrics API may be missing, unhealthy, or blocked by RBAC.

**False:** "Metrics Server is Prometheus."  
**True:** Metrics Server mainly serves a near-real-time resource metrics API, not a time-series history or tracing backend.

**False:** "kube-state-metrics measures live CPU usage."  
**True:** KSM turns Kubernetes API object state into metrics; live CPU usage comes from kubelet/cAdvisor or other resource collectors.

**False:** "Prometheus `up=1` means the app has 100% success."  
**True:** `up` reflects scrape target reachability, not transaction success.

**False:** "Missing metric on a dashboard means the value is 0."  
**True:** It can mean bad queries, failing exporters, remote-write lag, or vanished time series.

**False:** "Averaging each Pod's p99 produces the Service p99."  
**True:** Percentiles do not aggregate linearly; use proper histogram/distribution aggregation.

**False:** "Counters always increase, so end-minus-start needs no restart handling."  
**True:** Counter resets, Pod churn, and scrape gaps must be handled with proper range functions and data.

**False:** "Kubernetes Events are a permanent historical log archive."  
**True:** Events have short TTLs, aggregation, and rate limits; build a dedicated pipeline for long-term retention.

**False:** "API audit records and application stdout logs are the same thing."  
**True:** Audit logs record API control operations; app logs record application execution.

**False:** "Service has a ClusterIP, so clients can reach it successfully."  
**True:** Ready endpoints may be missing, or NetworkPolicies, port mismatches, or app errors may break traffic.

**False:** "EndpointSlice has endpoints, so the request path cannot fail."  
**True:** CNI, network, mesh, TLS, app, and dependencies can still fail, and Ready endpoints do not measure business success.

**False:** "PVC Bound means the app can definitely read/write data."  
**True:** CSI mounts, filesystem permissions, topology, and app schemas can still fail.

**False:** "NetworkPolicy YAML exists, so the CNI definitely enforces it."  
**True:** Enforcement depends on the CNI plugin and configuration; verify via tests, traces, or flow logs.

**False:** "Liveness probes should check every dependency to guarantee health."  
**True:** One dependency outage would trigger a restart storm; design probes around their specific purpose.

**False:** "`Readiness=True` proves the checkout endpoint works."  
**True:** Only if the readiness contract genuinely covers it, and business SLIs are still usually required.

**False:** "With tracing enabled, every request has a complete span tree."  
**True:** Sampling, propagation breaks, and instrumentation gaps leave traces incomplete.

**False:** "Every `request_id` belongs in a Prometheus label for easy search."  
**True:** Causes cardinality explosions; keep correlation IDs in logs/traces with appropriate storage and filtering.

**False:** "More alerts are always better."  
**True:** Alert fatigue hides real incidents; prioritize actionable SLO alerts routed to clear owners.

**False:** "High CPU automatically means scale out, no need to check errors."  
**True:** Legitimate load raises CPU; evaluate saturation, throttling, SLOs, and headroom first.

**False:** "Leaving DEBUG on indefinitely across all Pods speeds up troubleshooting."  
**True:** Log costs, Node disk pressure, and privacy risks can cause incidents; scope levels and retention carefully.

**False:** "`kubectl port-forward localhost` proves Internet traffic to Ingress works."  
**True:** Port-forward uses a separate internal path, bypassing external load balancers, WAFs, DNS, and some NetworkPolicy rules.

**False:** "Restoring 3/3 Ready means the incident is resolved."  
**True:** Verify SLOs, queue lag, dependencies, data consistency, and telemetry integrity.

**False:** "Seeing an old warning Event proves the error is still happening."  
**True:** Verify timestamps, current state, occurrence counts, and fresh signals.

**False:** "One metric scrape provides enough data to judge trends."  
**True:** Most rates, quantiles, and SLOs require time windows and sufficient samples.

**False:** "Lacking RBAC? Just enable `cluster-admin` to debug."  
**True:** Maintain least privilege and collaborate with owners to retrieve Node, control-plane, or audit data.

## 18. Acceptance checklist for layered observability

### 18.1. Functional verification table

| Layer | Must be observable | Verification signals |
| --- | --- | --- |
| Control plane | API errors/latency/availability | API metrics/provider dashboards, health checks |
| Controllers | Desired vs. observed reconciliation, lag | Conditions, `observedGeneration`, events |
| Scheduler | `Pending`/`FailedScheduling` reasons | Pod Events, resource fit |
| Node | `Ready`/pressure/allocatable/taints | Node conditions, `describe`, time series |
| Runtime | Container lifecycle/restarts/OOM | `ContainerStatuses`, previous logs |
| Workload | Replicas, rollouts, job outcomes | Deployment/StatefulSet/Job status |
| HPA | Desired/current, metric errors | HPA conditions, adapter metrics |
| Network | Service/EndpointSlice/Policy | Ready backends, CNI/DNS/connectivity tests |
| Storage | PVC Bound/CSI mounts/data integrity | PVC/PV/Events + app storage metrics |
| Application | Rate/errors/latency/saturation | RED / Golden signals |
| Dependencies | DB/queue/cache/external latency/errors | Traces/metrics/health checks |
| User | Success ratio/SLO/synthetic journeys | External/user-facing SLIs |
| Telemetry itself | Scrape/ingest/logs/traces health | `up`, queue/drop/latency metrics |
| Security | Data access/audit/retention | RBAC, redaction, audit policy |

### 18.2. Go/No-go for declaring "observability is sufficient"

**Go** when:

1. User-impact SLIs/alerts measure **real user experience**, not just Node/Pod health.
2. Sources, owners, and retention of metrics, logs, traces, and Events are documented.
3. Dashboards separate desired/observed Kubernetes state from app behavior.
4. Node pressure, scheduler, rollouts, HPA, and CSI/CNI data match infrastructure needs.
5. Context links across service/namespace/version/trace ID without unbounded metric cardinality.
6. Alerting prioritizes actionable symptoms with clear owners, runbooks, and windows.
7. Alerts catch missing telemetry so `NoData` is never mistaken for healthy.
8. RBAC, log redaction, sensitive attributes, and retention are audited.
9. Fallback procedures exist when Metrics API/backends are unavailable.
10. Staging/lab evidence confirms dashboards, queries, and alerts track real events accurately.

**No-go** when:

- Dashboards show only CPU/memory without application success/latency.
- Every `Running` Pod displays green regardless of `Ready=False` and 5xx.
- No way to tell Pod restarts, Pod replacements, and completed Jobs apart.
- Log/trace pipelines can drop data silently with no monitoring.
- Metric labels carry request/customer IDs creating cost and privacy risks.
- No change timeline/audit exists when a policy or Deployment rollout breaks things.
- Unclear which cluster context or environment a dashboard is querying.
- The team plans to "fix" every outage by restarting Pods without a hypothesis.

### 18.3. Service-specific checklist

```text
Service name, owner, environment, namespace
Critical user-facing routes/transactions
Availability/latency SLI definition
SLO target and window
Error budget policy
Traffic volume and minimum sample thresholds
RED metrics / dependency metrics
Health/readiness/startup probe contracts
Deployment/HPA/Pod/EndpointSlice status dashboards
Node/CSI/CNI dependencies
Structured logs / trace propagation
SLO alert thresholds and routing
Telemetry pipeline monitoring
Release/change annotations/timeline
Runbook and tested rollback
Privacy/retention/RBAC controls
```

Never let a generic dashboard with arbitrary labels replace **service ownership** and each application's **business contract**.

### 18.4. Four quick verification questions during an incident

1. **Are users truly impacted?** Check SLIs, synthetic probes, and request volume—not Kubernetes status alone.
2. **Where are errors concentrated?** One route, version, Pod, Node, zone, dependency, or everywhere?
3. **Which evidence sources are trustworthy right now?** Are metrics scraping, logs/traces complete, and Events still within retention?
4. **What is the minimal recovery action and how will we prove it worked?** Do we have an owner, rollback plan, and both Kubernetes + SLO verification?

If question 3 cannot be answered because the telemetry pipeline is failing, **explicitly document the uncertainty** and rely on independent sources instead of assuming zero errors.

### 18.5. Post-incident handoff and long-term improvement checklist

After an incident, review:

- Which alarm caught it first—was it too slow or noisy?
- Did any dashboard go `NoData` unnoticed?
- Were Pod restart histories or Events lost due to retention?
- Did we lack route-level SLIs or trace propagation?
- Did any label cause excessive cardinality?
- Was overly broad privileged access used just to debug?
- Did any query/alert mix multiple clusters or versions?
- Did missing canary/rollout annotations obscure root cause?
- Should synthetic user journeys test the real path?
- Is the runbook updated, owned, and scheduled for re-drilling?

**Observability improves through post-incident feedback loops**; it is never a one-time checkbox finished when Prometheus dashboards are installed.

## 19. Summary

**Observing Kubernetes must span from infrastructure up to user experience while linking every layer together.** At the cluster/control-plane layer, watch the API server, scheduler, controllers, and etcd to verify orchestration and desired-state updates. At the Node layer, inspect kubelet/runtime, `Ready`/Pressure conditions, `Capacity`/`Allocatable`, requests, usage, and disk/network health. At the workload layer, read controller statuses, Pod conditions/container states, probes, rollouts, HPA, Services/EndpointSlices, and PVCs/CSI. At the application layer, measure **traffic, errors, latency, saturation, SLIs/SLOs, and dependency outcomes**.

**Metrics, logs, traces, Kubernetes Events, audit records, and profiles each play distinct roles.** Metrics catch trends and SLO breaches, logs supply error context, traces follow request paths, Events record controller/kubelet decisions, and audits track API changes. Any signal can go missing due to RBAC, retention, sampling, scrape errors, or collector backlogs; **never turn missing data into a healthy conclusion**.

Common tools also serve distinct purposes: `kubectl get/describe/events/logs/rollout` read current state and recent evidence, `kubectl top` relies on Metrics Server, `kube-state-metrics` exposes object states, kubelet/cAdvisor and node exporter report resource usage, Prometheus stores/queries time series, and OpenTelemetry handles instrumentation/telemetry pipelines. No cluster includes the entire stack by default; verify APIs, resources, exporters, labels, retention, and permissions.

The kind lab demonstrated an app whose Deployment and Pod stayed **Ready** while a business endpoint intentionally returned **HTTP 503**, captured in dedicated JSON logs and counters. This offers practical proof of the distinction between **Kubernetes state** and **service quality**; the lab neither assumes Prometheus/OTel is installed nor implies long-term metric retention.

Safe operations follow **verify user impact → isolate blast radius → read layered evidence → form hypothesis → apply minimal owned/reversible change → verify both infrastructure and SLO recovery**. Never use restarts, deleting Pods/PVCs, changing Nodes/policies, or requesting `cluster-admin` as default guesswork; and never declare an incident over solely because `READY 3/3`.

**Conclusion:** A well-observed Kubernetes system does not just show **what is running**, but also **what users experience, why it changed, and how to recover verifiably**. Connecting cluster, node, workload, and application signals properly is the foundation for deploying, updating, monitoring, and troubleshooting workloads safely under desired-state principles.
