# Preventing Noisy-Neighbor Impact on Shared Resources Beyond Compute Quotas

> **Chapter:** Isolation and Quotas  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Focus:** Preventing *noisy neighbor* interference among teams/tenants sharing a Kubernetes cluster when contention lies **outside CPU and RAM**: networking, DNS, storage/I/O, the API server, logs and metrics, registries, databases, queues, egress services, and other infrastructure resources. Combines ResourceQuota, LimitRange, RBAC, Pod Security, NetworkPolicy, node isolation, traffic throttling, observability, and safe operational workflows.

In a Kubernetes cluster shared by multiple teams, each team may have its own namespace, CPU requests/limits, and memory quota. Yet **compute quotas do not equal full-system performance isolation**. One team running a Job that logs hundreds of megabytes per minute can saturate the logging pipeline. Another team opening too many connections to a shared database can cause timeouts for everyone else. A Pod with a low CPU limit can still generate high network request rates, create thousands of API objects/watches, or hammer node disk IOPS. Other applications can miss their SLOs even while every namespace's CPU/RAM quota chart looks “green.”

This is the *noisy neighbor* problem: **one tenant consumes a shared resource or dependency in a way that degrades another tenant**. The goal of this lesson is not to isolate every team completely with a single magic flag, but rather to:

1. Identify **actually shared resources** and propagation paths.
2. Understand what ResourceQuota, LimitRange, and the Kubernetes scheduler **do and do not constrain**.
3. Choose the right throttling/isolation mechanism per resource: **rate limits, concurrency caps, storage performance classes, API Priority and Fairness, node pools, network policies, backend quotas, and backpressure**.
4. Enforce permission and blast-radius boundaries across namespaces and workloads so teams cannot bypass guardrails via Pod specs.
5. Measure impact against the **affected team's SLOs**, not only the noisy team's request count or CPU usage.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish *resource accounting*, *admission quota*, *scheduler placement*, *runtime isolation*, and *fairness*.
2. Explain why `ResourceQuota` tracking CPU/memory/object counts/storage requests does not automatically guarantee **bandwidth, IOPS, DNS QPS, or API server latency**.
3. Classify shared resources across **nodes, the cluster control plane, and external services**.
4. Use `ResourceQuota` and `LimitRange` as baseline guardrails while understanding requests/limits/QoS and ephemeral-storage quota limitations.
5. Design namespace/tenant boundaries using RBAC, Pod Security, NetworkPolicy, ServiceAccounts, and admission controls.
6. Mitigate **network/Ingress/Egress/DNS** contention via rate limiting, connection caps, traffic shaping where supported by CNI/datapath, and layer-accurate observability.
7. Address **PVC capacity vs. IOPS/throughput**, local ephemeral disk, CSI/storage classes, and log write amplification.
8. Identify impact from Kubernetes API list/watch storms, webhooks, and CRD/object churn, and leverage **API Priority and Fairness (APF)** under platform governance.
9. Protect shared backends such as DBs, caches, queues, object storage, and registries with tenant-specific budgets, pools, and backpressure.
10. Understand how HPA and node autoscaling can **amplify** pressure on shared dependencies rather than solving it.
11. Build dashboards, isolation SLOs, and noisy-neighbor runbooks without falsely blaming other teams.
12. Practice a bounded lab in a dedicated namespace: inventory quotas/limits and observe admission behavior **without stressing networking, the API server, storage, or other teams**.

## 1. The Multi-Team Shared-Cluster Problem

### 1.1. There Is No “One Quota to Protect Everything”

Consider a cluster with three teams:

~~~text
Shared Kubernetes Cluster
├── namespace team-orders
│   ├── Deployment orders-api
│   └── HPA min=2 max=8
├── namespace team-analytics
│   ├── CronJob batch-report
│   └── Job export-data
└── namespace team-payments
    ├── Deployment payment-api
    └── StatefulSet payment-cache

Sharing:
  - worker nodes, NICs, node disks
  - CNI, DNS, Service routing, Ingress/Gateway
  - Kubernetes API server, etcd, admission webhooks
  - logging, tracing, monitoring backends
  - storage backend / CSI / object store
  - databases, caches, message brokers, external APIs
~~~

Each namespace has its own CPU/memory quota:

~~~yaml
# Example budget snippet, NOT a complete policy.
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.cpu: "8"
    limits.memory: 16Gi
~~~

These bounds **do not automatically cap**:

- HTTP requests/sec passing through gateways or hitting databases.
- IOPS/throughput of PVCs and node disks.
- DNS queries/sec or open TCP connection counts.
- Egress bandwidth or cloud egress cost.
- Log generation rates or metrics series cardinality.
- API server QPS or number of watchers/controllers.
- Connection pool capacity or queue depth on shared services.

**A tenant can be “within CPU quota” yet “over impact budget”** if controls are missing at those layers.

### 1.2. How Does a Noisy Neighbor Propagate?

~~~mermaid
flowchart TD
    T["Tenant A: load-generating workload"] --> NODE["Shared worker node\nCPU, memory, disk I/O, NIC"]
    T --> DNS["CoreDNS / DNS cache"]
    T --> API["Kubernetes API server / etcd"]
    T --> GATE["Ingress / Gateway / Egress"]
    T --> STORAGE["CSI / PV / storage backend"]
    T --> OBS["Logs, metrics, tracing pipeline"]
    T --> BACKEND["DB / cache / queue / external API"]
    NODE --> V["Tenant B: latency / errors / Pending"]
    DNS --> V
    API --> V
    GATE --> V
    STORAGE --> V
    OBS --> V
    BACKEND --> V
~~~

Example: Team A's report-export Job emits massive logs. Kubelet/container runtime, the DaemonSet log collector, and the logging backend saturate disk/network. Team B does not touch A's CPU quota, yet B's Pods slow down because they **share node I/O**, gateways, or the monitoring pipeline.

### 1.3. Three Sharing Scopes to Distinguish

| Scope | Examples of Shared Resources | Control Direction |
| --- | --- | --- |
| **Within a node** | CPU scheduling, memory pressure, ephemeral disk, local disk I/O, NIC, kubelet, container logs | Requests/limits/QoS, node pools, disk classes, runtime limits, placement |
| **Cluster-wide / control plane** | API server, etcd, scheduler, admission webhooks, CoreDNS, Ingress/Gateway, logging/monitoring | API Priority and Fairness, object-count quotas, rate limits, HA, admission, observability |
| **External to cluster** | DB, Redis, Kafka, object storage, container registry, partner APIs, cloud egress budgets | Tenant budgets, connection pools, consumer quotas, service-level rate limits, and chargeback |

**A namespace is an organizational/API boundary, not a dedicated VM.** Even when Pods sit in different namespaces, they can still share nodes or external backends.

### 1.4. “Isolation” Has Multiple Tiers

Not every environment requires physical isolation. A trade-off spectrum:

| Tier | Common Approach | Advantages | Remaining Risks |
| --- | --- | --- | --- |
| **Logical** | Namespaces + RBAC + quotas | Inexpensive, easy to manage | Shares nodes, control plane, and many backends |
| **Runtime/traffic** | NetworkPolicy + Pod Security + gateway/API limits | Reduces exposure surface | I/O, DB, and logs still shared unless capped |
| **Dedicated node pool** | Node affinity/taints + admission controlling placement | Reduces NIC/disk/node contention | Still shares API/DNS/logging/backends |
| **Dedicated cluster** | Dedicated cluster/control plane | Stronger operational boundary | Cloud services/backends may still be shared |
| **Dedicated infra/DB** | Isolated storage, DB tiers, networks | Eliminates shared bottlenecks | High cost and operational complexity |

For mutually untrusted tenants or specially regulated/sensitive workloads, **namespaces alone are not a strong enough security boundary**; dedicated node, cluster, or identity isolation may be needed.

## 2. ResourceQuota, LimitRange, and What They Do Not Guarantee

### 2.1. ResourceQuota Is an Aggregate Admission Cap

A `ResourceQuota` in a namespace can cap **total requests/limits** and **counts of certain object types**. When an API operation pushes usage over `hard`, admission can reject it:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-orders
spec:
  hard:
    requests.cpu: "4"
    limits.cpu: "8"
    requests.memory: 8Gi
    limits.memory: 16Gi
    requests.ephemeral-storage: 20Gi
    limits.ephemeral-storage: 40Gi
    pods: "40"
    services: "15"
    configmaps: "100"
    persistentvolumeclaims: "10"
    requests.storage: 100Gi
~~~

**This is an example, not a recommendation for specific values across teams.** Numbers must match load, headroom, cluster capacity, and workload profiles. Too tight a quota can block replacement Pods during rolling updates or HPA scaling.

`kubectl describe resourcequota` or `kubectl get resourcequota -o yaml` shows `used` and `hard`. However, `used` reflects resources **tracked by quota accounting**, not every runtime bottleneck.

### 2.2. Requests, Limits, and Quotas Are Not Interchangeable

| Concept | Used By | Purpose | Does Not Mean |
| --- | --- | --- | --- |
| **CPU request** | Scheduler; QoS/accounting, runtime CPU shares | Placement and relative resource share | Maximum CPU usage |
| **CPU limit** | Kubelet/container runtime (typically CFS quota) | Cgroup CPU cap, can throttle | Network, IOPS, or DB QPS is capped |
| **Memory request** | Scheduler, eviction prioritization | Placement and scheduling reservation | Hard memory cap |
| **Memory limit** | Runtime/cgroup | Can trigger OOMKill if exceeded | Does not protect disk or network |
| **ResourceQuota hard** | Admission/quota controller | Prevents aggregate declared resources from exceeding namespace budget | Runtime fairness outside tracked fields |
| **LimitRange** | Admission/namespace | Per-container/Pod/PVC defaults and min/max by type | Aggregate namespace quota or network QoS |

A low CPU request does not mean a workload uses little CPU at all times; nor does a low CPU limit stop an **I/O-bound** app from flooding the network with requests.

### 2.3. LimitRange Provides Defaults and Per-Container Bounds

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: team-orders
spec:
  limits:
    - type: Container
      min:
        cpu: 25m
        memory: 32Mi
      max:
        cpu: "2"
        memory: 2Gi
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
~~~

Defaults prevent missing requests/limits, especially when ResourceQuota tracks `requests.cpu`/`limits.cpu` or CPU HPA needs valid requests. Yet:

- `LimitRange` applies per-object admission rules; **it does not create node resources**.
- Multiple containers, Pods, or namespaces still need aggregate budgets.
- Defaults can diverge from explicit specs; inspect defaulted manifests.
- Incompatible min/max or defaults/limits can reject workloads.
- LimitRange does not cap DB queries, network bandwidth, or log volume.

### 2.4. Pod QoS Is Not QoS for Every Resource

Kubernetes commonly classifies Pod QoS as **Guaranteed**, **Burstable**, or **BestEffort** based on CPU/memory requests/limits. QoS influences node pressure and eviction handling, yet:

- **Guaranteed does not mean** storage IOPS or network bandwidth is guaranteed.
- BestEffort Pods can be evicted earlier under pressure, causing churn and impacting Services.
- CPU limits can cause throttling and higher latency even though the scheduler honored the CPU request.
- Memory requests/limits do not protect shared databases, caches, or backends.

**Never infer network or I/O isolation from QoS class.** It is not a multi-tenant bandwidth fair-share mechanism.

### 2.5. A Namespace Can Hold Multiple Quota Resources

If a namespace contains multiple ResourceQuota objects, operations must satisfy all applicable constraints and scopes. Never create a new quota with a higher `hard` limit to “offset” an existing quota; they do not add together into a larger pool.

Beyond CPU/memory, quotas can cap object counts, certain extended resources, PVCs, and StorageClass-scoped storage. Actual support depends on Kubernetes version and enabled resource types.

### 2.6. Quotas Are Per-Namespace, Not Automatically Aggregated Across a Team's Namespaces

Suppose Team A owns:

~~~text
team-a-dev:      requests.cpu quota = 4
team-a-staging:  requests.cpu quota = 4
team-a-prod:     requests.cpu quota = 8
~~~

The team's aggregate budget is **not automatically capped at 8 CPU** just because each namespace has its own quota. Enforcing a team-wide budget across multiple namespaces requires platform governance, hierarchical quotas, or automation with consistent ownership.

**Namespace quota is not an organization-level cost budget** or a cap on all cloud resources used by a team.

## 3. Storage: Capacity Quotas Do Not Guarantee IOPS

### 3.1. Separate Four Storage Resource Dimensions

| Resource | Example | Noisy-Neighbor Risk |
| --- | --- | --- |
| **PVC/PV capacity** | PVC requests 20Gi | Quota caps space, not IOPS |
| **Backend I/O** | Shared block array, NFS, distributed storage | One tenant's heavy reads/writes raise latency for others |
| **Ephemeral storage** | Container writable layer, logs, disk `emptyDir` | Node filesystem fills; eviction/GC and I/O hit the whole node |
| **Control-plane/CSI** | Volume provisioning, attach/detach, snapshot APIs | Bursts of PVC/Snapshot ops slow down other workloads |

Storage is the textbook example of why declared capacity quotas **do not guarantee performance**. Two `20Gi` PVCs—one doing large sequential writes and the other doing heavy 4KiB random I/O—impose vastly different IOPS and latency loads.

### 3.2. `requests.storage` Counts Requested Capacity

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: storage-budget
  namespace: team-analytics
spec:
  hard:
    persistentvolumeclaims: "8"
    requests.storage: 200Gi
~~~

This quota can cap **PVC count** and **total requested PVC capacity** in the namespace. It does not by default:

- Guarantee 1000 IOPS or 100MiB/s per PVC.
- Prevent excessive concurrent reads on an NFS share.
- Cap API operations against object storage.
- Prevent a volume from slowing down when the backend saturates or cloud disk throttling kicks in.
- Guarantee PVCs will provision if StorageClass, capacity, or topology fails.

**A Bound PVC proves only that a volume bound/provisioned per storage semantics**, not that throughput or latency meets SLOs.

### 3.3. StorageClass and Performance Tiers

A platform might offer:

~~~text
storageclass standard:
  general-purpose workloads

storageclass high-iops:
  databases / latency-sensitive workloads

storageclass archive:
  cost-optimized, not for low-latency access
~~~

These names are **examples**, not built-in StorageClasses. Actual IOPS/throughput/QoS support depends on the CSI driver, storage backend, and cloud provider. You can apply quotas per StorageClass using Kubernetes key syntax, e.g.:

~~~yaml
# Example quota for StorageClass named "fast".
# Meaningful only if this StorageClass exists and is supported by the platform.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: fast-storage-budget
  namespace: team-payments
spec:
  hard:
    fast.storageclass.storage.k8s.io/requests.storage: 100Gi
    fast.storageclass.storage.k8s.io/persistentvolumeclaims: "5"
~~~

This quota caps **PVC count and requested capacity** in class `fast`, yet still does not cap IOPS. Per-volume or per-tenant IOPS requires CSI/backend/storage-service design or dedicated storage pools.

### 3.4. A Heavy-Logging Tenant Pressures the Node

Kubelet/container runtime stores container stdout/stderr logs on the node; a log-agent DaemonSet reads and ships them. Excessive logging by Workload A:

~~~text
Pod A stdout → container log files → node filesystem writes
                                      ↓
                              log agent reads / retries
                                      ↓
                           shared network / log backend

Pod B on same node:
  image pulls, layer writes, emptyDir reads, kubelet ops
  → suffers disk latency or filesystem pressure
~~~

Even when Pod A has tiny `requests.cpu` and `limits.cpu`, its logging pipeline can generate heavy disk I/O and network load. Mitigations:

- Lower log levels and log only necessary events; use sampling and structured logging.
- Cap log volume via application log rate controls and log-agent policies.
- Enforce per-team quotas/lifecycles on the logging backend.
- Have platform owners configure runtime log rotation / kubelet `containerLogMaxSize` and `containerLogMaxFiles` where appropriate.
- Alert on node disk pressure, log-agent queues, dropped logs, and ingestion throttling.
- Move high-I/O workloads onto separate node/storage tiers when needed.

**Log rotation is not a runtime write-throughput cap**: a Pod can keep writing and rotating files rapidly, saturating disk and network I/O. Throttle at the source and apply downstream backpressure.

### 3.5. Ephemeral-Storage Requests/Limits Help Yet Do Not Replace Disk QoS

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 128Mi
    ephemeral-storage: 512Mi
  limits:
    cpu: 500m
    memory: 512Mi
    ephemeral-storage: 2Gi
~~~

`ephemeral-storage` requests can guide scheduler placement against allocatable storage, while limits can trigger eviction when local ephemeral usage exceeds kubelet measurements. However:

- It **does not guarantee or cap IOPS/MBps** when writing to ephemeral storage.
- Usage accounting depends on kubelet filesystem layout, monitoring mode, and version.
- Eviction may occur **after** disk pressure has already slowed neighboring workloads.
- Logs, writable layers, and `emptyDir` disks can contribute to usage, but check exact kubelet config to know which paths are accounted.
- `emptyDir.medium: Memory` uses RAM under tmpfs semantics rather than disk ephemeral storage, impacting memory instead.

Therefore, monitor **node-level disk throughput/latency and pressure**, not merely `ResourceQuota` `requests.ephemeral-storage`.

### 3.6. `emptyDir.sizeLimit` and Its Limits

Example:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 1Gi
containers:
  - name: worker
    volumeMounts:
      - name: scratch
        mountPath: /scratch
~~~

`sizeLimit` declares an intended capacity cap for the volume, not an IOPS fair-share control. Across multiple `emptyDir` volumes and container logs on one node, the underlying filesystem and kubelet remain shared.

Never mount `hostPath` to a large node disk just to evade accounting/limits: it breaks security boundaries and can fill the node filesystem or expose other workloads' data. Enforce Pod Security/admission to block `hostPath` for unapproved tenants.

### 3.7. Investigating When Storage Quota Has Room Yet PVCs Are Slow

Read-only runbook:

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pvc
kubectl -n TEN_NAMESPACE describe pvc TEN_PVC
kubectl get storageclass
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

Within your permissions/platform telemetry, correlate:

- IOPS, throughput, queue depth, and read/write latency from volume/CSI/backend.
- Node disk I/O wait, filesystem pressure, and ephemeral usage.
- PVC class, topology, expansion, and attach/detach warnings.
- Job start/finish times and batch concurrency.
- SLOs of the degraded application.

**Never conclude “the 20Gi PVC has 10Gi free, so storage cannot be bottlenecked.”** Free capacity does not measure I/O speed.

### 3.8. Shared Filesystems and Mount Contention

NFS/RWX shares can hit server-side throughput or connection limits. One tenant listing millions of files or issuing heavy small writes causes metadata contention across every client. When workloads have differing SLOs:

1. Separate shares/filesystems or storage pools.
2. Enforce backend bandwidth/IOPS QoS if supported.
3. Batch operations, cache metadata, and reduce random metadata ops.
4. Use per-team quotas or backend chargeback.
5. Run load tests in an isolated environment—never stress a production RWX share to measure capacity.

## 4. Networking, Gateways, and DNS: CPU Limits Do Not Stop Packet Storms

### 4.1. Three Traffic Paths

~~~text
North–south:
  Internet/client → Ingress/Gateway → Service → Pod

East–west:
  Pod A → Service/Pod B inside cluster

Egress:
  Pod → Internet, cloud API, DB, object storage, vendor endpoint
~~~

These flows share network datapaths, CNIs, NICs, nodes, gateways, NAT/conntrack, DNS, and backends. Kubernetes CPU/memory `ResourceQuota` does not automatically cap their **bytes/s, packets/s, or connections/s**.

### 4.2. What Does NetworkPolicy Do—and Not Do?

`NetworkPolicy` (when supported by the CNI) mainly controls **who can connect to whom** via selected Pods, namespace selectors, IP blocks, and ports/protocols:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: only-app-to-api
  namespace: tenant-a
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: ["Ingress"]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

In this example, the peer `podSelector` selects Pods in the **same namespace** because no `namespaceSelector` is present. This is an ingress allowlist example, not a full policy for DNS, API, or egress.

**Standard NetworkPolicy does not set a cap of 100 req/s or 10MiB/s.** It provides reachability isolation, not traffic shaping. For bandwidth/QPS control, use:

- Gateways/Ingress controllers supporting rate limits and connection limits.
- CNI/dataplane bandwidth management or egress shaping where deployed.
- Service mesh proxies or API gateway quotas keyed by tenant identity.
- Application-level backpressure and concurrency limits.
- Cloud network policies, NAT limits, and service quotas.

**Do not treat a default-deny NetworkPolicy as performance isolation if permitted flows can still saturate NICs or backends.**

### 4.3. Choosing the Right Throttling Layer by Signal Type

| Load to Control | Appropriate Layer | Example |
| --- | --- | --- |
| HTTP request rate from clients | API Gateway/Ingress | Per-client/tenant token bucket, burst |
| Concurrent requests to backend | App/service mesh | In-flight limits, queueing/backpressure |
| TCP connection churn | Proxy/network layer | Connection limits, keep-alive pooling |
| Egress bytes/s | CNI/cloud/network shaping | Egress bandwidth policy when supported |
| DNS QPS | App DNS cache / NodeLocal DNSCache / DNS control | Caching, retry budgets, rate limits |
| Cross-tenant east–west | NetworkPolicy + service auth | Allow only required sources/destinations |
| NAT/conntrack pressure | Node/network telemetry, connection reuse | Reduce short-lived connections, separate nodes |

Each tool acts on a different path. **HTTP rate limiting at the gateway does not govern TCP streams that bypass the gateway.** Pods may connect directly to Pods/Services if network policies permit, so align policies with actual traffic paths.

### 4.4. Token Buckets and Burst Budgets

Understanding HTTP rate limiting:

~~~text
Tenant A:
  sustained rate = 100 requests/second
  burst allowance = 200 requests

If A sends a 1000-request spike:
  gateway serves the in-budget portion,
  queues or returns 429 for the excess,
  and protects the shared DB from taking the entire spike.
~~~

Numbers above are **illustrative only**, not defaults. Rate limiters need unforgeable tenant keys, retry/backoff policies, shared counters across multi-replica gateways, and SLA-aligned fail-open/fail-closed behavior.

### 4.5. Request Rate and Concurrency Are Different

Little's Law in simple form:

\[
L = \lambda W
\]

In steady state, average concurrent requests in the system `L` equals throughput `λ` times average processing latency `W`. When backend latency rises, in-flight requests grow even if arrival rate stays constant. Therefore:

- **RPS limits** alone may not protect a backend from very slow requests.
- **Concurrency** and queue-depth limits directly protect thread pools and DB pools.
- Enforce timeouts and retries with exponential backoff + jitter.
- Prevent retry storms that amplify load on an already-degraded backend.

Do not treat the formula as a hard guarantee during traffic bursts; it is a useful steady-state mental model.

### 4.6. CoreDNS Can Also Become a Shared Bottleneck

A container performing a fresh DNS lookup per HTTP request instead of caching or reusing connections can overload CoreDNS. Symptoms:

~~~text
Tenant A generates high short-lived connections / DNS queries
    ↓
CoreDNS QPS, latency, or error rate spikes
    ↓
Tenant B times out resolving service names
    ↓
Pod B CPU/memory look normal while app still fails
~~~

Mitigations:

- Connection reuse and DNS caching respecting TTLs and DNS semantics.
- NodeLocal DNSCache if deployed and verified safe by the platform.
- CoreDNS replicas/capacity and telemetry for QPS/latency/SERVFAIL.
- Managed retry budgets; avoid DNS query loops.
- Node pool/tenant isolation when a specific workload drives extreme DNS load.

**Do not blindly scale CoreDNS replicas**: if the source of abnormal queries is left unchecked, control plane, network, or backends remain under stress.

### 4.7. API Gateways and CNIs Do Not Replace Authentication

If quotas key off a client-supplied `X-Tenant-ID` header, Tenant A can spoof Tenant B to bypass rate limits. Quota keys should come from gateway-authenticated identities or verified token claims, with strict protection on header forwarding and identity propagation.

Likewise, NetworkPolicy does not enforce application-level identity. Kubernetes API RBAC does not decide who may call an app's `/payments` endpoint; service authn/authz must handle that separately.

## 5. Kubernetes API Server, etcd, and Admission: Object Quotas Are Not Request Rate Quotas

### 5.1. A Team Can Saturate the API Without Touching CPU Quota

Suppose a controller in namespace `team-analytics` runs a tight loop:

~~~text
Every 100ms:
  list all Pods across 10 namespaces
  inspect, then create/delete ConfigMaps
  patch status on hundreds of custom resources
~~~

Even if the controller requests only `100m` CPU, that API call stream can:

- Drive up API server/etcd load.
- Trigger floods of object create/update notifications and watch events.
- Increase API latency for the scheduler, kubelet, and other controllers.
- Trigger massive admission webhook traffic.
- Inflate audit log volume and storage load.
- Slow down GitOps and other controllers' reconciliation.

**ResourceQuota `configmaps: 100` caps simultaneous ConfigMaps, not creating/deleting 100 ConfigMaps thousands of times per minute.** Object-count quota is not a rate limit.

### 5.2. List/Watch vs. Polling

| Observation Pattern | Characteristic | Risk |
| --- | --- | --- |
| **Continuous List** | Fresh request, potentially huge payloads | API CPU/bandwidth, etcd load, serialization cost |
| **Watch** | Streams updates after initial list | Too many watchers, event processing, reconnect storms |
| **Informer/shared cache** | Cache/watch with library-managed resync | Usually more efficient than polling if configured properly |
| **Continuous Patch/Write** | Each write triggers admission/storage/events | Write amplification, `resourceVersion` conflicts |

In controller applications:

- Use client libraries/informers and shared caches rather than cluster-wide `list` loops.
- Apply exponential backoff + jitter on `429`, timeouts, or connection resets.
- Never retry unboundedly; enforce retry budgets and timeouts.
- Narrow watch scopes to specific namespaces/labels where supported.
- Trim watch cardinality and redundant subscriptions.
- Avoid status writes when values have not changed.

**Do not grant a ClusterRoleBinding for cluster-wide list/watch** when a workload only needs its own namespace. That enforces least-privilege RBAC while bounding query blast radius.

### 5.3. What Is API Priority and Fairness (APF)?

Kubernetes provides **API Priority and Fairness** to classify and regulate request concurrency/queuing inside the API server so one client group cannot starve others. Relevant resources include:

~~~text
FlowSchema
PriorityLevelConfiguration
~~~

APF classifies requests using attributes like User/Group/ServiceAccount, verb, and resource per configured rules. However:

- APF is **not** a CPU/memory or Pod network bandwidth quota.
- APF governs **request handling inside the API server** per policy; it does not limit RPS to an application's database.
- Misconfiguring APF can starve critical kubelet/controller/scheduler requests.
- Individual teams must not edit `FlowSchema`/`PriorityLevelConfiguration` via broad ClusterRoleBindings.
- Watch requests behave differently from short-lived requests; understand your Kubernetes server version's semantics before tuning.

**APF is a platform-level control**, not a snippet developers deploy in their namespace to boost their own priority.

### 5.4. Example API Traffic Tiers

~~~text
Critical:
  essential node/kubelet/controller requests for cluster health

Managed workloads:
  approved CI/CD deploys and platform controllers

Tenant clients:
  developer kubectl, custom operators, standard automation

High-volume batch:
  reporting/export tools that can tolerate backoff/queuing
~~~

This is an **organizational model**, not a default APF configuration. Its goal is **fairness across teams and protection for essential control-plane traffic**, not guaranteeing fixed API bandwidth per team.

### 5.5. Containing Object Churn and CRD Amplification

A tenant can create CustomResources that drive a controller. One CRD event can trigger:

~~~text
Create CustomResource
  → admission validation
  → etcd write
  → watcher/controller reconcile
  → create Deployment/Service/PVC/Secret
  → create Pods and storage resources
  → logging/metrics emission
~~~

Additional guardrails:

- ResourceQuota object counts for supported resources, e.g., `count/widgets.example.com` where supported by API/quota.
- Admission policies restricting which users/namespaces/fields may be created.
- Concurrency/rate caps inside custom controllers.
- Workqueues, retry/backoff, and no-op reconciliation guards in controllers.
- Operator owners documenting “how many child objects one CR generates.”
- Auditing high-churn workloads against API server SLOs.

**Do not quota only Pods** if a single CustomResource spawns dozens of child resources or invokes external cloud APIs.

### 5.6. Webhooks and Admission Latency Are Shared Resources

Suppose a namespace uses platform admission webhooks:

~~~text
Tenant A bursts 500 Pod creations
  → 500 admissions
  → validating/mutating webhooks
  → webhook Service Pods, API server connections
  → Tenant B rollouts also wait on admission
~~~

If a webhook slows down or fails closed, Pod creations across multiple teams stall or get rejected. Mitigations:

- Narrow match scopes with namespace/object selectors and precise rules.
- Size webhook replicas, HA, PDBs, and capacity at the platform level.
- Base timeouts/`failurePolicy` on risk rather than opening blind bypasses.
- Optimize admission code; avoid blocking external API calls in the critical path where unsuitable.
- Enforce rate/admission budgets on batch jobs creating large Pod bursts.
- Monitor admission latency, errors, and request counts per policy.

Admission is not a private lane per namespace. **One slow broad-matching webhook can degrade the entire cluster.**

### 5.7. Symptoms of an API Server “Noisy Neighbor”

Example:

~~~text
Tenant B:
  kubectl get pods takes many seconds
  Deployment rollouts stall
  HPA metrics/Scale updates lag

Tenant A:
  controller logs heavy 429 Too Many Requests
  frequent LIST/WATCH reconnects, PATCH conflicts
~~~

Root-cause analysis requires API server request duration/long-running request/APF queue metrics (exact names vary by version), audit user-agents/identities, and event rates—not just Tenant A's controller CPU.

**Accessing API audit logs and APF configs usually requires platform/admin privileges.** Namespace owners should capture application-side symptoms and escalate to infrastructure rather than modifying cluster-wide APF to test.

## 6. Logs, Metrics, and Tracing: One Team Can Consume the Entire Cluster's Observability Budget

### 6.1. The Observability Pipeline Is a Shared Resource

~~~mermaid
flowchart LR
    APP["Tenant workload"] --> LOG["stdout / metrics / spans"]
    LOG --> AGENT["DaemonSet agents / OpenTelemetry"]
    AGENT --> QUEUE["Batching / buffering / retry"]
    QUEUE --> STORE["Logs, metrics, traces backends"]
    STORE --> USER["Tenant B queries / alerts / dashboards"]
~~~

If Tenant A emits excessive logs or spans:

- Node disk and agent CPU/network experience pressure.
- Collector buffers fill, triggering retry storms or backpressure.
- Backend ingestion rates or budgets are exceeded.
- Tenant B sees delayed metrics, dropped logs, or dashboard query timeouts.
- Cloud observability bills surge while Pod CPU quotas stay flat.

Some pipelines **drop logs/spans** when limits are exceeded. You must verify whether *resources were protected* or *critical operational data was silently lost*.

### 6.2. Metrics Cardinality Is a Hidden Cost Multiplier

Suppose an app attaches `user_id`, `request_id`, or `session_id` labels to a Prometheus metric:

~~~text
http_requests_total{
  service="orders",
  user_id="12345678",
  request_id="unique-per-request"
}
~~~

Each new label combination creates a new time series. This can:

- Drive up RAM, disk, network, and ingest CPU on the metrics backend.
- Cause high query latency or OOMs in shared monitoring infrastructure.
- Saturate remote-write queues.
- Inflate storage and retention costs.

To curb noisy neighbors:

- Use **low-cardinality labels** (service, method, route template, status class).
- Never use unique IDs, raw URLs, or session IDs as metric labels.
- Enforce per-tenant ingestion budgets, max series, query limits, and recording rules.
- Drop or relabel unbounded tags at the collector where appropriate.
- Keep trace IDs inside authorized/retention-managed traces and logs rather than unbounded metric labels.

**An app's memory ResourceQuota does not cap the metrics backend's memory when cardinality explodes.**

### 6.3. Per-Tenant Log/Tracing Budgets

An operational setup might specify:

~~~text
Tenant A:
  logs ingest budget: <x> MiB/min
  traces sampling ratio: <y>%
  query concurrency: <n>
  retention: <d> days

Tenant B:
  independent budgets aligned with criticality
~~~

These variables are placeholders, not Kubernetes resource fields. Implementation depends on your logging/tracing/metrics stack: Loki, Elasticsearch/OpenSearch, Grafana Mimir, Prometheus remote-write, OpenTelemetry Collector, SaaS vendors, etc.

Key needs:

- Choose enforcement points (collector, gateway, backend).
- Attach tenant identity where it cannot be easily forged.
- Alert whenever drops or throttling occur.
- Track costs/chargeback and gaps between sent vs. accepted ingest.
- Scrub Secrets/PII from logs rather than “debugging” by printing sensitive payloads.

### 6.4. Retention and Query Isolation

One team running a dashboard querying 90 days of raw logs can spike CPU/I/O across the search backend. To protect other teams:

- Enforce per-tenant query concurrency and cost limits.
- Cap time ranges or require aggregation for heavy queries.
- Use index lifecycle and retention tiers.
- Leverage caching, recording rules, and sampling rates.
- Separate RBAC/tenancy inside the observability backend.
- Give dashboards SLOs and slow-query alerts rather than watching cluster CPU alone.

**Permission for `kubectl get pods` does not grant access to every tenant's logs/traces**; observability systems need independent authn/authz, especially when PII is present.

### 6.5. Common Mistake: Leaving `DEBUG` Logging On in Production

A release enables `DEBUG` on every request, logging request bodies or bearer tokens. Double fallout:

1. **Performance:** spikes disk, network, and log backend load.
2. **Security:** exposes credentials, PII, and internal details.

Runbook: drop app log level, scrub PII/tokens, enable sampling, inspect ingestion/dropped counters, rotate exposed credentials if needed, and restore performance. Never simply raise log quotas.

## 7. Shared Databases, Caches, Queues, Object Storage, and External APIs

### 7.1. HPA Can Amplify Shared Backend Load

Suppose Team A shares Postgres with Team B:

~~~text
App A:
  3 replicas, each Pod pool max 30 DB connections
  → max 90 connections

HPA scales up:
  12 replicas × 30 connections/Pod
  → max 360 connections

Shared database:
  total budget roughly 250 connections
~~~

These figures are illustrative, not default limits. Team A stays fully within CPU/memory quota yet starves Team B of DB connections or drives up query latency. Therefore:

- **`maxReplicas`** must factor in **per-replica downstream costs**.
- Use a connection pooler with per-tenant pool caps where architecture permits.
- Set per-team concurrency budgets and queuing/backpressure.
- Use backend DB workload management/resource groups/quotas if supported.
- Monitor active/idle connections, wait times, lock contention, and slow queries.
- Consider separate DB instances, schemas, or clusters for strict SLO/isolation needs.

**Capping Pod counts does not cap queries**: a single Pod can emit thousands of queries/sec; enforce controls at the app/backend layer as needed.

### 7.2. Queue Consumers: One Team's Lag Spills Over

A shared Kafka/RabbitMQ/SQS broker can experience pressure:

~~~text
Tenant A producer publishes messages too fast
  → broker disk / network / partitions / API quota saturates
  → Tenant B consumer lag rises
  → Jobs delay even though B's Pods are Ready
~~~

Mitigations:

- Per-tenant producer/consumer rate quotas where the broker supports them.
- Dedicated topics/partitions/queues with clear ownership.
- Batching, acknowledgments, and backpressure.
- Consumer concurrency / max in-flight tuned to downstream capacity.
- DLQs and retries with jitter; avoid poison-message loops collapsing throughput.
- Cap message sizes and retention per tenant.
- Use separate broker pools/clusters when data sensitivity or SLOs demand it.

Scaling up B's HPA consumers may not reduce lag if **broker disks or the downstream DB** is the real bottleneck.

### 7.3. Shared Caches and Eviction Interference

A shared Redis/memcached instance can suffer when Tenant A:

- Writes excessive keys, driving up memory and evictions.
- Creates hot keys, bottlenecking network bandwidth.
- Runs `O(N)` commands blocking the event loop.
- Opens excessive connections or long Lua scripts.

Mitigations:

- Key namespacing and per-tenant quotas/capacity.
- Dedicated Redis instances/tiers for critical workloads (logical DB indexes alone rarely give strong isolation).
- Memory/eviction policies tailored per service and SLO.
- Avoid unbounded key cardinality; set proper key TTLs.
- Per-tenant connection/command limits where supported.

**Kubernetes namespaces do not protect Redis keys or shared cache instances.** Service authorization and backend isolation are still required.

### 7.4. Cloud Object Storage and Request Budgets

Tenant A uploading hordes of tiny objects can:

- Exhaust S3/GCS/Azure API rate or throughput budgets depending on architecture.
- Drive up egress bills or saturate NAT gateways.
- Throttle a shared credential/service account.
- Increase request latency for Workload B.

Solutions:

- Separate buckets, prefixes, accounts, or IAM identities per trust boundary.
- Per-tenant concurrency/rate limits at app gateways.
- Retries with exponential backoff + jitter, handling `429`/`503` properly.
- Object sizing/batching and multipart uploads where suitable.
- Owner-based budgets/chargeback and egress alerts.
- Never share a single static cloud key across all namespaces.

Cloud quotas generally apply per account, service, region, or credential rather than per Kubernetes namespace. **Define backend quota boundaries clearly** to prevent misattributing costs.

### 7.5. Container Registries Are Also Shared Dependencies

A batch job scaling hundreds of Pods needing large images can cause:

- Registry API throttling, rate limits, or bandwidth costs.
- Node network and disk contention.
- Slow Pod startups for unrelated teams.
- `ImagePullBackOff` across other workloads.

Solutions:

- Approved image caches or node pre-pulling compliant with supply-chain policies.
- Capping concurrent batch Pod creation.
- Optimizing image layers/size, digest pinning, and approved registry mirrors.
- Capacity planning for registry/NAT/cloud egress.
- Separate node pools or staged rollout waves.

Never disable image signature checks or scans just to pull faster. When a registry throttles, **raising HPA desired replicas will not make Pods Ready any faster**.

### 7.6. Shared External APIs Need Consumer-Identity Quotas

An external API gives Teams A and B a combined quota of `1000 requests/minute` on **one shared API key**. When A burns the budget, B gets `429 Too Many Requests`.

Better design:

1. Use distinct identities/API keys when the provider supports them.
2. Enforce per-tenant request budgets at the API gateway/client.
3. Implement a central budget allocator if one shared provider key is unavoidable.
4. Queue and apply backpressure before hitting the provider ceiling.
5. Respect `Retry-After` headers alongside exponential backoff + jitter.
6. Track per-tenant observability rather than aggregate requests alone.

CPU quotas cannot guarantee that one shared API key has sufficient headroom for two teams.

### 7.7. Backend Matrix: Who Enforces Which Ceiling?

| Shared Backend | What to Constrain | Proper Enforcement Point | Owner |
| --- | --- | --- | --- |
| Postgres/MySQL | Connections, query concurrency, IOPS | DB pooler/resource governance, app budgets | Database/platform + teams |
| Redis | Memory, commands/s, connections | Backend tier/quota, app rate limits | Cache/platform |
| Kafka/queue | Producer throughput, consumer lag, storage | Broker client quotas, queues/partitions | Messaging team |
| Object storage | API QPS, bytes, egress, storage | Cloud IAM/service quotas + gateway | Cloud/platform |
| Registry | Image pull QPS, bandwidth | Registry quotas/mirrors, scheduling waves | Platform |
| Partner API | Requests per identity, retries | Per-consumer rate limiter, token budgets | Integrations team |
| Observability | Ingest rate, cardinality, query concurrency | Collector/backend multi-tenancy controls | Observability team |

**Every budget above requires an explicit owner and telemetry**; none can be delegated solely to Kubernetes ResourceQuota operators.

## 8. Scheduling and Node Placement: Reducing Contention on Physical Resources

### 8.1. “Within Quota” Yet Contending on the Same Node

Two Pods with valid CPU requests land on the same node. Pod A continuously reads/writes to node disk, while Pod B needs low file latency. Disk I/O can bottleneck even when:

~~~text
Node CPU has free capacity
Namespace ResourceQuota is below hard
Pod B memory usage is normal
~~~

Scheduler placement evaluates **requests and scheduling constraints**, without automatically detecting every workload's IOPS or network QPS. Thus, node isolation by workload profile may be warranted.

### 8.2. Node Pools by Workload Profile

Example tiering:

~~~text
nodepool general:
  standard stateless APIs

nodepool io-heavy:
  batch exports, indexing, ETL

nodepool latency-critical:
  transactions requiring low p99

nodepool platform:
  CNI/CSI/monitoring/control add-ons per policy
~~~

Pool names are illustrative. The goal is not necessarily one node pool per team, but **separating workloads with incompatible resource-usage profiles**. Nodes still need adequate capacity, zone HA, autoscaling budgets, and lifecycle management.

### 8.3. How Node Affinity, Taints, and Tolerations Differ

**Node selector/affinity:** the workload requires or prefers nodes carrying matching labels.

~~~yaml
spec:
  nodeSelector:
    workload-tier: io-heavy
~~~

**Taint** on nodes, e.g.:

~~~text
dedicated=io-heavy:NoSchedule
~~~

**Toleration** on a Pod allows the scheduler to consider that tainted node:

~~~yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: io-heavy
      effect: NoSchedule
~~~

**A toleration does not force a Pod onto a tainted node.** To land on a specific pool, pair **`nodeSelector`/required `nodeAffinity`** with taint/toleration. For strict tenancy, platform must:

- Protect node labels and taints.
- Enforce admission so tenants cannot add tolerations/affinity to jump into other pools.
- Control `create/patch` permissions on Pods/Deployments.
- Enforce Pod Security blocking `privileged`/`hostPath`/`hostNetwork` boundary escapes.
- Maintain nodepool capacity/quotas to avoid unbounded scaling.

Taints/tolerations are a **scheduling mechanism**, not a strong security wall if untrusted actors can author arbitrary Pod specs.

### 8.4. Deployment Snippet Placing Workloads on an I/O-Heavy Pool

~~~yaml
# Illustrative Pod template excerpt; pool/labels must exist and be owner-approved.
spec:
  template:
    spec:
      nodeSelector:
        workload-tier: io-heavy
      tolerations:
        - key: dedicated
          operator: Equal
          value: io-heavy
          effect: NoSchedule
      containers:
        - name: batch
          image: example.invalid/batch:1.0
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
~~~

**Do not apply this partial snippet**; it omits metadata, Deployment selector, and image security fields. If no nodes match, Pods stay Pending—a risk to account for in capacity planning.

### 8.5. PriorityClass Is Not a Bandwidth Slicer

Kubernetes PriorityClass/Pod preemption lets the scheduler prioritize Pods when capacity is tight, yet:

- It does not grant IOPS or network bandwidth to high-priority Pods.
- High-priority Pods can preempt another tenant's workloads if misdesigned.
- It does not expand registry, DB, or storage backend capacity.
- You must restrict **who can use high PriorityClasses** so tenants cannot self-promote.

For critical workloads, prefer dedicated nodepool headroom and SLOs over making every Pod high priority.

### 8.6. PodDisruptionBudget and Availability

`PodDisruptionBudget` (PDB) limits **voluntary disruptions** (such as drains/maintenance) per policy, yet **does not block evictions** from node pressure or hardware failure, nor does it cap IOPS or noisy neighbors. If node disk pressure kills Pods, a PDB cannot turn an infrastructure failure into zero disruption.

Combine:

- Replicas and topology spread.
- Requests/limits.
- Dedicated pools where justified.
- Graceful shutdown and readiness probes.
- Node capacity/pressure monitoring.
- Backend service-level limits.

### 8.7. Separating Nodes Does Not Separate the Control Plane or Backends

Even when `team-a` and `team-b` run on distinct nodepools:

~~~text
Nodepool A ─┐
            ├─ shared API server, etcd, DNS, observability, DB
Nodepool B ─┘
~~~

An API storm or DB connection storm from A can still hurt B. **Node isolation is one layer**, not a complete cure for every noisy neighbor.

## 9. Security Isolation: Tenants Must Not Lower Each Other's Guardrails

### 9.1. Performance Isolation Depends on Permission Isolation

Rate limits or dedicated nodepools mean little if a user can:

- Edit their own ResourceQuota/LimitRange without review.
- Add tolerations/`nodeSelector`s to schedule onto another team's pool.
- Create `privileged`/`hostNetwork`/`hostPath` Pods and access node resources.
- Create ClusterRoleBindings or impersonate platform ServiceAccounts.
- Edit NetworkPolicies to open traffic to sensitive backends.
- Alter gateway annotations to disable rate limiting.
- Edit policy-engine exceptions to bypass checks.

Therefore, **RBAC and admission must protect the guardrails themselves from the tenants they govern**.

### 9.2. A Namespace Is Not an Absolute Security Sandbox

Kubernetes namespaces partition namespaced objects, RBAC, quotas, and several policies. However:

- Nodes and kernels can still be shared.
- Some resources are **cluster-scoped**: Node, ClusterRole, StorageClass, PriorityClass, etc.
- ServiceAccounts can receive ClusterRoleBindings or cross-namespace permissions.
- NetworkPolicy behavior varies by CNI and may not cover `hostNetwork`/`hostPath`.
- Image/host privileges or runtime bugs can cross intended boundaries.
- Shared cloud IAM credentials can grant access outside the cluster.

For mutually untrusted tenants, evaluate **dedicated nodes/clusters, sandboxed runtimes, or isolation tiers** rather than treating namespaces like VMs.

### 9.3. Baseline Controls per Tenant Namespace

An owner-designed baseline stack:

| Layer | Control | Purpose |
| --- | --- | --- |
| **Identity** | Dedicated ServiceAccounts, short-lived tokens | Avoid sharing one broad identity across apps |
| **RBAC** | Namespace-scoped Roles/RoleBindings, restricted cluster-scoped grants | Prevent tenants from altering others' quotas/NetworkPolicies |
| **Admission/Pod Security** | PSA `restricted` or equivalent policy | Block unapproved privileged/host-access Pods |
| **Network** | Default-deny with exact allow rules, verified CNI enforcement | Restrict cross-tenant reachability |
| **Scheduling** | Nodepool/taints/affinity + admission controls | Prevent entering restricted pools |
| **Quota/LimitRange** | CPU/mem/ephemeral/object-count/StorageClass budgets | Curb overconsumption of declared resources |
| **External identity** | Separate cloud workload identity per app | Avoid cluster-wide shared S3/DB credentials |
| **Audit** | API modifications, workload activity, policy events | Investigate changes and detect bypasses |

**Controls can scale with tenant sensitivity**, yet authentication and network isolation should never be skipped just because a namespace has a ResourceQuota.

### 9.4. Default-Deny NetworkPolicy and DNS/API Egress

A tenant namespace pattern:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress-egress
  namespace: team-orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Where the CNI enforces NetworkPolicy semantics, this selects all Pods in the namespace and **blocks new ingress/egress under NetworkPolicy rules** unless other policies allow them. **Never apply verbatim to a live namespace**: apps can lose DNS, API, or DB connectivity, fail readiness, and cause outages.

After default-deny, explicitly allow DNS, the API server, DBs, log/metrics exporters, required internal service ports, and approved external endpoints. “Allow DNS” is not “allow all egress”; CoreDNS/NodeLocal DNSCache addressing varies by cluster, and CNIs treat `hostNetwork` specially.

**NetworkPolicy is no wall against traffic the CNI does not enforce**, nor does it cap QPS/bytes.

### 9.5. Protecting Quotas and NetworkPolicies from Self-Service Bypass

A team granted `create/patch deployments` does not inherently need:

~~~text
patch namespaces
delete resourcequotas
create clusterrolebindings
update priorityclasses
patch networkpolicies in other namespaces
modify policy exceptions
create serviceaccounts/token for sensitive SAs
~~~

Those rights belong to platform/security owners with approvals. Note also that **permission to create Pods/Deployments can indirectly leverage a privileged ServiceAccount** if such an SA exists in the namespace without admission constraints. Keep privileged identities isolated from normal tenant namespaces.

### 9.6. Cross-Namespace Access Should Rely on Identity, Not Only Service Names

Suppose backend `payments-db` accepts connections from two tenants:

~~~text
Tenant A: team-analytics/analytics-worker
Tenant B: team-payments/payment-api
~~~

NetworkPolicy can filter source Pods/namespaces by labels, yet the database still needs **separate authentication and permissions**. Sharing one DB credential allows:

- A to exhaust B's connection pool.
- A to read/modify B's data if DB roles are unseparated.
- Attribution/chargeback to break down.
- Revoking A's credential to sever B's connectivity.

Solution: distinct identities, separate DB roles, per-tenant pool budgets, and telemetry; network controls are only the reachability layer.

### 9.7. Beware Tenant-Editable Metadata Labels

If a namespace can assign itself `tenant=platform`, and APF, admission, or rate limiters trust that label alone for priority treatment, the tenant can escalate indirectly. Identity keys driving budget enforcement must come from trusted sources (ServiceAccount, IdP, Gateway mTLS, verified JWT) with label editing locked down.

**Fairness must key off trusted identity**, never arbitrary headers or labels.

## 10. HPA, Batch Jobs, and Node Autoscaling Can Amplify Impact

### 10.1. HPA Solves App Pod Shortage, Not Shared Backend Bottlenecks

~~~mermaid
flowchart TD
    TRAFFIC["Tenant A traffic rises"] --> HPA["HPA increases replicas"]
    HPA --> P["More Pods and connections"]
    P --> DB["Shared DB / queue / registry / DNS"]
    DB --> SAT["Backend saturation"]
    SAT --> LAT["Tenant A/B latency rises"]
    LAT --> RETRY["Retries spike"]
    RETRY --> TRAFFIC
~~~

This loop creates **positive feedback**: load rises → HPA adds Pods → connections/queries rise → backend slows → clients retry → load rises further. Namespace CPU ResourceQuota caps Pod creation, yet does not stop the backend from saturating well below that cap.

### 10.2. Calculate Downstream Budgets by Replica Count

Example:

~~~text
HPA maxReplicas = 12
Each Pod DB pool size = 25 connections
Tenant A DB connection budget = 200

Configured app maximum = 12 × 25 = 300 > 200
~~~

To fit the budget, you can:

- Lower per-Pod pool size based on actual concurrency (e.g., 15 connections/Pod → 180) if throughput suffices.
- Place a DB proxy/pooler in front with hard per-tenant caps.
- Lower HPA `maxReplicas` aligned with capacity testing.
- Use queues/backpressure when peaks exceed budget.
- Split DB backends if SLOs require higher capacity.

**Values are illustrative**; never assume pool size 15 is optimal without measuring latency, throughput, lock contention, and DB guardrails.

### 10.3. HPA `maxReplicas` Is Not a Rate Limit

`maxReplicas: 10` caps **HPA desired replicas**; it does not cap:

- Per-Pod request rates.
- Temporary Pod count during Deployment rolling-update surge.
- Traffic from non-HPA Jobs/CronJobs.
- API calls from tight loops inside an app.
- Log volume or DB connections if per-Pod settings are not scaled to max.

Furthermore, Pod/count/CPU quotas can freeze Deployment Available replicas below HPA desired replicas; that is a **capacity guardrail**, not a latency guarantee. Monitor HPA desired vs. current alongside Pending and admission denials.

### 10.4. CronJob Concurrency Matters Too

Suppose a CronJob fires every minute while each Job runs for 10 minutes. Allowing overlapping runs produces:

~~~text
00:00 start Job #1
00:01 start Job #2
00:02 start Job #3
...
00:09 up to 10 Jobs running concurrently
~~~

`concurrencyPolicy: Forbid` prevents **the same CronJob's** runs from overlapping, yet does not coordinate across all CronJobs of every tenant:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report
  namespace: team-analytics
spec:
  schedule: "0 * * * *"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: example.invalid/report:1.0
              resources:
                requests:
                  cpu: 100m
                  memory: 128Mi
                limits:
                  cpu: 500m
                  memory: 512Mi
~~~

This is an **illustrative manifest** with a placeholder image; do not apply it. `Forbid` does not create a global rate limit or FIFO scheduling across Jobs; you may need batch queues/controllers, namespace quotas, and separate node pools.

### 10.5. Node Autoscaling Also Has Ceilings

When HPA or Jobs produce Pending Pods, a node autoscaler can add nodes if configured. However:

- Cloud quotas, node pool max size, instance types, and topology impose caps.
- Provisioning time may exceed SLO tolerance.
- Each new node adds DaemonSet overhead, image pulls, and log-agent load.
- Node autoscaling cannot fix API server, DB, or registry bottlenecks.
- Unreasonable namespace quotas reject Pods at admission before the node autoscaler ever sees Pending Pods.

Coordinate **HPA `maxReplicas` + requests + quotas + nodepool budgets + downstream budgets**. Never treat a node autoscaler as an “infinite capacity machine.”

### 10.6. Priority/Preemption Can Push Contention onto Other Teams

A Pod with a very high PriorityClass can preempt lower-priority Pods when capacity runs short. If Team A selects high priority itself:

~~~text
Tenant A high-priority batch Pod appears
  → some Tenant B Pods get preempted
  → B loses endpoints, restarts, warms caches again
  → B's SLO degrades
~~~

Platforms should restrict who can use high PriorityClasses and define fairness rules. For batch jobs, favor queues, scheduling windows, and capacity budgets over “high priority for everything.”

### 10.7. Non-Interchangeable Ceilings

| Mechanism | What It Caps | Does Not Directly Block |
| --- | --- | --- |
| HPA `maxReplicas` | Workload desired replicas | Request rate, DB IOPS |
| ResourceQuota `pods` | Accounted Pod count in namespace | Latency between co-located Pods |
| ResourceQuota CPU/mem | Total declared requests/limits | DNS QPS, network bytes |
| Nodepool max | Pool node count/capacity | DB connections, API event rate |
| Ingress rate limit | Requests through controlled gateway path | Traffic bypassing gateway |
| NetworkPolicy | Pod traffic reachability per CNI | Throughput on allowed flows |
| DB connection budget | Tenant connections to DB | Pod CPU quota |
| Storage IOPS tier | Storage throughput/IOPS per backend contract | DNS, logging, Kubernetes API |

**Protecting multiple teams requires ceilings across every distinct pressure path.**

## 11. Designing Multi-Dimensional Tenant “Impact Budgets” Around SLOs

### 11.1. From Resource Quotas to Multi-Dimensional Budgets

ResourceQuota is one piece of a **tenant budget**:

~~~text
Tenant "team-analytics"
├── Kubernetes:
│   ├── CPU/memory requests/limits
│   ├── Pod/PVC/Service/object counts
│   └── ephemeral-storage requests/limits
├── Scheduling:
│   ├── batch nodepool
│   ├── max concurrent Jobs
│   └── allowed PriorityClasses
├── Network:
│   ├── egress budget
│   ├── gateway requests/s + max concurrency
│   └── allowed destinations
├── Storage:
│   ├── PVC capacity
│   ├── IOPS/throughput tier
│   └── object storage request/bytes budgets
├── Control plane:
│   ├── API calls/controller backoff
│   └── platform-managed APF classification
├── Shared backends:
│   ├── DB connection/query budgets
│   └── queue producer/consumer budgets
└── Observability:
    ├── log bytes, trace sampling
    └── metrics series/query concurrency
~~~

Not all fields above are configured via native Kubernetes YAML. Many budgets **live in gateways, DBs, storage systems, or the cloud platform**. Documenting the owner and real enforcement point at each layer is essential.

### 11.2. SLOs Belong to the Impacted Team Too

Example:

~~~text
Tenant B payment API SLO:
  p99 < 250 ms for 99.9% successful requests

Shared DB budget:
  B must acquire a connection in <= 25 ms

Shared storage SLO:
  read latency p99 < 20 ms within workload envelope
~~~

Illustrative figures must derive from capacity tests and business SLOs. Measuring noisy-neighbor impact:

1. **Baseline:** B latency/throughput while A runs no heavy jobs.
2. **Normal overlap:** B while A runs normal permitted levels.
3. **Controlled peak:** A exercises up to its approved budget in a sandbox/dedicated test.
4. **Recovery:** After A stops load, B recovers within acceptable time.

Never fire stress loads into Tenant B's production to “prove” isolation. Peak tests require proper environments, consent, observers, and strict bounds.

### 11.3. Fairness Varies by Use Case

| Goal | Strategy | Misapplication Risk |
| --- | --- | --- |
| **Fair sharing across tenants** | Per-tenant quotas, weighted fair queues | Critical tenants may lack needed priority |
| **Protect critical SLOs** | Priority tiers, dedicated capacity, reserved budgets | Batch workloads can starve without a fairness floor |
| **Reduce cost** | Burst allowances, scheduled batch windows, autoscaling budgets | Aggressive scale-down causes cold-start latency |
| **Security isolation** | Namespace/RBAC/PSA/network/node isolation | Higher ops cost; shared cloud dependencies remain |
| **Simplify governance** | Shared platform defaults + reviewed exceptions | Defaults may misfit specialized workloads |

No single CPU threshold suits every application. SLO-critical payments and long-running ETL require **different profiles**, paired with accountability/chargeback so the loudest team doesn't monopolize priority forever.

### 11.4. Tenant Profile Model

Example **design document**, not a Kubernetes API object:

~~~yaml
tenantId: team-analytics
owner: data-platform
environment: staging
kubernetes:
  namespaces:
    - analytics-staging
  cpuRequestsBudget: "4"
  memoryRequestsBudget: 8Gi
  podCountBudget: 30
  pvcCapacityBudget: 100Gi
scheduling:
  nodePool: batch
  maxConcurrentJobs: 4
network:
  gatewayRps: 100
  gatewayMaxInFlight: 20
  egressBudgetMiBPerHour: 1024
storage:
  performanceClass: standard
  backendIopsBudget: "platform-defined"
database:
  maxConnections: 40
observability:
  logIngestMiBPerHour: 512
  maxActiveSeries: 50000
approvals:
  - tenant-owner
  - platform-owner
~~~

Fields like `tenantId`, `backendIopsBudget`, and `gatewayRps` belong to a **custom governance schema**—Kubernetes does not read or enforce them automatically. Map each field to its actual enforcing controller/API and test enforcement. Where backend enforcement is lacking, explicitly label it **“monitor-only”** rather than pretending a hard cap exists.

### 11.5. Matrix: “Enforced” vs. “Monitored Only”

| Budget | Policy Declared? | Enforcement Point | Evidence |
| --- | --- | --- | --- |
| CPU requests | Yes | ResourceQuota admission | `used/hard`, quota denies |
| Per-tenant API server fairness | Per APF config | API server APF | Queue/request latency, `429` |
| Gateway RPS | Per gateway policy | Ingress/API Gateway | `429`/throttles per tenant |
| DB max connections | Per DB/app config | Pooler/DB | Active/wait counts |
| Storage IOPS | Per backend tier | CSI/storage service if supported | IOPS/throttling/latency |
| Log ingest | Per collector/backend | Pipeline tenancy limits | Drop/throttle counters |
| DNS QPS | Possibly monitor-only | CoreDNS/NodeLocal DNS or app cache | QPS/latency, cache hits |

Where **no enforcement exists**, document who owns remediation if monitoring flags an overrun. Writing “max IOPS=1000” in a YAML spec doc will not cap actual volume IOPS if the backend does not enforce it.

### 11.6. Tenant IDs and Chargeback Must Be Trustworthy

If log costs attribute to tenants via a self-editable `team` label, a team could change its label to shift charges. A trustworthy model needs:

- Platform-managed namespace → owner mapping.
- Separate ServiceAccount/cloud IAM identities for backends.
- Standardized labels with admission validation and restricted edit permissions.
- Git sources, billing reports, and audit reconciliation.
- Handling for unowned resources or cross-namespace moves.

**Chargeback is only credible when attribution is verifiable.** Do not charge all network egress to a Pod's namespace if NAT/gateways are shared without per-tenant telemetry identity.

## 12. Observing Noisy Neighbors: Cause, Victim, and Shared Dependency

### 12.1. Three Perspectives

A shared dashboard should track:

| Perspective | Data | Question |
| --- | --- | --- |
| **Suspected source tenant** | CPU, mem, disk writes, network tx, API QPS, log ingest, DB calls | Who ramped up demand and when? |
| **Shared resource** | NIC saturation, disk latency, CoreDNS, API server APF, storage backend, DB queues | Where is saturation occurring? |
| **Impacted tenant** | p95/p99, error rate, queue age, Pod Ready, HPA desired vs. available | How badly are user experience/SLOs affected? |

**Correlation is not causation.** Two teams' traffic may climb simultaneously due to a marketing campaign; never blame Team A merely because “A's CPU rose when B slowed down.” Correlate along dependency paths and timelines.

### 12.2. Node-Level Signals

Depending on stack capabilities:

- Node disk utilization, read/write latency, IOPS, queue depth, and filesystem pressure.
- Network interface throughput, packets/drops, conntrack entries/errors.
- Kubelet pod start/eviction timings, image pull latency.
- Node memory pressure, PID pressure, OOMs/restarts.
- Logging/monitoring DaemonSet CPU/memory/queue backlogs.
- Pending Pods per pool/node pressure.
- Storage mount/CSI attach/provision timings.

Metric names vary across exporters, CNIs, CSIs, and cloud providers. **Do not assume any specific metric exists on every cluster.** If telemetry is missing, platform must instrument it before asserting root cause.

### 12.3. Control-Plane Signals

- API request rate/latency broken down by verb, resource, and user-agent where possible.
- APF queues/rejects, priority-level utilization.
- Etcd latency, size, and compaction health.
- Admission webhook request latency and errors.
- CoreDNS QPS, cache hit rate, and SERVFAILs.
- Controller reconcile errors/retries and watch reconnect storms.
- API `429` responses and client backoff behavior.

The aim is distinguishing “Pod B was not created due to quota” from “controller stalled because the API server was saturated.”

### 12.4. Backend/Egress Signals

- DB active/waiting connections, transaction latency, query wait, locks.
- Broker lag, queue depth, producer throttling.
- Object storage `429`/`503`, request latency, bytes, cloud cost.
- Gateway `429`/`503`, in-flight requests, and upstream saturation.
- Log ingestion dropped/throttled, trace sampling, active metrics series.
- Registry pull throttling and image pull failures.

Backend metrics should carry identity/tenant attribution where supported. Where separation is impossible, consider splitting backends or inserting a controlling gateway/proxy.

### 12.5. Sample Incident Timeline

~~~text
10:00  Tenant A launches batch-report (high I/O load)
10:02  Shared storage p99 latency spikes
10:03  Tenant B payment-db query latency rises
10:04  Tenant B API p95 breaches SLO, retry rate jumps
10:05  B HPA scales from 3 → 6 Pods
10:06  DB connections climb further; B slows down more
10:08  A batch is paused per approved runbook
10:10  Storage latency drops; B gradually recovers
~~~

This is a **hypothetical timeline**, not proof against a specific Job. Confirming root cause requires workload IDs, node/backend metrics, and trace/query telemetry; concurrent unrelated causes can exist.

### 12.6. Defining a Cross-Tenant Impact Metric

If B's baseline p99 is 150ms and during A's batch run B's p99 reaches 300ms:

\[
\text{B latency degradation ratio}
=\frac{300-150}{150}\times100\%=100\%.
\]

This metric only shows **B ran twice as slow during the measurement window**; it does not prove A caused it or distinguish B's own traffic shifts. Compare input load and dependency metrics over the same window.

### 12.7. Base Alerts on SLOs Rather Than Isolated Utilization

Example condition:

~~~text
IF:
  shared DB connection wait > threshold
  AND tenant B p99 latency breaches SLO
  AND tenant A connection usage nears budget
THEN:
  alert on backend contention
  link runbook and dashboards
~~~

Replace **threshold** with values from capacity tests; never invent production thresholds. Alerts should not automatically kill Tenant A's Pods on mere correlation. Disruptive mitigations require authorization, owners, and rollback plans.

## 13. Safe Lab: Namespace Quotas/Limits and Reasoning Beyond Quotas

### 13.1. Goals and Boundaries

This lab **uses no stress tests**. Learners create at most two nearly zero-CPU Pods to observe ResourceQuota/LimitRange **at admission**. Afterward, inspect node placement and NetworkPolicy info and analyze why Pod/CPU/memory/ephemeral-storage quotas **do not guarantee** bandwidth, IOPS, DNS QPS, or backend isolation.

You will:

1. Verify context and permissions on a new lab namespace.
2. Create a `ResourceQuota` capping Pod count and small budgets.
3. Create a `LimitRange` supplying CPU/memory defaults.
4. Create an idle non-root Pod with explicit resource requests/limits.
5. Observe `used/hard`.
6. Submit a second Pod **only inside the lab namespace**, expecting quota rejection once the Pod count budget is full; if not rejected, the Pod merely sleeps without generating load and must be cleaned up.
7. Use read-only commands to separate quota admission from node/network/storage telemetry.
8. Delete **only the resources created by the lab**.

**Never run network floods, `dd` on PVCs, disk benchmarks, DNS storms, DB queries, log spam, or API-list loops.** Those actions can harm other teams and are unnecessary for this lesson.

### 13.2. Prerequisites

- An **approved** sandbox/lab cluster and a dedicated namespace owned by the learner.
- Permission to create/delete ResourceQuotas, LimitRanges, and Pods **only inside the lab namespace**, or platform-assisted setup.
- Permission to inspect Pods/quotas/events; if lacking node/metrics read access, inspect namespace scope only.
- `busybox:1.36` permitted by admission/registry without pulling from unapproved endpoints.
- Capacity for one Pod requesting **50m CPU and 32Mi memory**, limit 100m/64Mi, running only `sleep`.
- No other teams' applications in the lab namespace; confirm ownership if the namespace name already exists.
- Do not modify kubelet, CNI, quota controller, API server APF, StorageClasses, or node taints for this lab.

If prerequisites are missing, complete the **YAML calculation exercise** in Section 13.10 without applying.

### 13.3. Read-Only Preflight

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace quota-noisy-neighbor-lab

# Check permissions scoped to the lab namespace:
kubectl auth can-i create resourcequotas -n quota-noisy-neighbor-lab
kubectl auth can-i create limitranges -n quota-noisy-neighbor-lab
kubectl auth can-i create pods -n quota-noisy-neighbor-lab
kubectl auth can-i delete pods -n quota-noisy-neighbor-lab
~~~

If the namespace does not exist yet, `get namespace` may return `NotFound`. When permitted and the name belongs to no one else:

~~~bash
kubectl create namespace quota-noisy-neighbor-lab
kubectl -n quota-noisy-neighbor-lab get pods,resourcequotas,limitranges
~~~

**Never create namespaces in production.** Check owners, existing quotas, and admission policies before applying.

### 13.4. Quota and LimitRange File

Save as `tenant-lab-budget.yaml`:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: small-budget
  namespace: quota-noisy-neighbor-lab
  labels:
    app.kubernetes.io/name: quota-noisy-neighbor-lab
spec:
  hard:
    pods: "1"
    requests.cpu: 100m
    limits.cpu: 300m
    requests.memory: 128Mi
    limits.memory: 256Mi
    requests.ephemeral-storage: 256Mi
    limits.ephemeral-storage: 512Mi
    services: "2"
    configmaps: "3"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: quota-noisy-neighbor-lab
  labels:
    app.kubernetes.io/name: quota-noisy-neighbor-lab
spec:
  limits:
    - type: Container
      min:
        cpu: 25m
        memory: 16Mi
      max:
        cpu: 500m
        memory: 256Mi
      defaultRequest:
        cpu: 50m
        memory: 32Mi
      default:
        cpu: 100m
        memory: 64Mi
~~~

Quota permits at most **one Pod counted by `pods`** in the namespace under ResourceQuota semantics (noting terminal Pods do not count the same as active Pods). CPU/memory/ephemeral budgets retain headroom to show **Pod count can block before CPU does**.

`LimitRange` provides CPU/memory defaults for containers omitting them, though sample Pods below **declare resources explicitly** for straightforward math and to avoid defaulting surprises. These values are for the lab only, not production recommendations.

### 13.5. Pod A: Sleeps Only, Generates No Load

Save as `tenant-lab-pod-a.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: idle-a
  namespace: quota-noisy-neighbor-lab
  labels:
    app.kubernetes.io/name: quota-noisy-neighbor-lab
    role: idle
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  activeDeadlineSeconds: 600
  terminationGracePeriodSeconds: 5
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: idle
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
          ephemeral-storage: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

The Pod disables token automounting, runs non-root, exposes no Services, mounts no PVCs/hostPath/hostNetwork, and only sleeps. `activeDeadlineSeconds: 600` bounds task runtime—it does not guarantee Pod object deletion after 600 seconds; clean up resources in the final step.

### 13.6. Apply Quota Before Pod

~~~bash
kubectl config current-context
kubectl -n quota-noisy-neighbor-lab get pods,resourcequotas,limitranges

kubectl apply -f tenant-lab-budget.yaml
kubectl -n quota-noisy-neighbor-lab describe resourcequota small-budget
kubectl -n quota-noisy-neighbor-lab describe limitrange container-defaults

kubectl apply -f tenant-lab-pod-a.yaml
kubectl -n quota-noisy-neighbor-lab get pod idle-a -o wide
kubectl -n quota-noisy-neighbor-lab describe resourcequota small-budget
~~~

**Expected** after Pod A is created and non-terminal:

~~~text
ResourceQuota pods: Used 1 / Hard 1
requests.cpu:       Used 50m / Hard 100m
limits.cpu:         Used 100m / Hard 300m
requests.memory:    Used 32Mi / Hard 128Mi
limits.memory:      Used 64Mi / Hard 256Mi
~~~

Actual output may vary due to admission defaults, status sync lag, sidecar injection, and cluster policies. **Stop if someone else's workloads/Pods appear or the Pod is mutated with unexpectedly large resources.**

### 13.7. Pod B: Test the Object-Count Guardrail

Create `tenant-lab-pod-b.yaml` identical to Pod A, **changing only `metadata.name: idle-b`**, keeping `activeDeadlineSeconds` and small resource limits. For reproducible execution, save the full file:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: idle-b
  namespace: quota-noisy-neighbor-lab
  labels:
    app.kubernetes.io/name: quota-noisy-neighbor-lab
    role: idle
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  activeDeadlineSeconds: 600
  terminationGracePeriodSeconds: 5
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: idle
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
          ephemeral-storage: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Before applying:

~~~bash
kubectl -n quota-noisy-neighbor-lab describe resourcequota small-budget
kubectl -n quota-noisy-neighbor-lab get pods
~~~

When `pods: Used 1 / Hard 1` and Pod A is still non-terminal, creating Pod B for real **is expected to be rejected at admission** due to the `pods` quota. Only in an approved sandbox, you may run:

~~~bash
# Run only after confirming idle-b does not exist and Pod A is still active.
kubectl apply -f tenant-lab-pod-b.yaml

kubectl -n quota-noisy-neighbor-lab get pods
kubectl -n quota-noisy-neighbor-lab describe resourcequota small-budget
~~~

If the request reports `exceeded quota: small-budget` for `pods`, that is the **expected result**. If Pod B gets created because quota was unenforced, Pod A terminated, or config differed from expectations, **do not create additional Pods**; stop and investigate. Pod B also only sleeps, yet must be deleted during cleanup.

**Note:** `--dry-run=server` can validate schemas/admission, yet should not be relied upon alone as exact proof of **concurrent-object quota accounting**. Testing Pod B is a bounded Pod creation attempt in a dedicated namespace—never apply this pattern to real workloads.

### 13.8. Why Couldn't the Lab Measure IOPS or DNS QPS?

The quota proved:

~~~text
Pod count hard = 1 → second Pod can be rejected
CPU/memory requests/limits are accounted
ephemeral-storage has requests/limits
~~~

Yet it proved **nothing** about:

~~~text
Per-tenant NIC bandwidth
Node disk IOPS cap
PVC read/write latency guarantee
CoreDNS QPS ceiling
Per-team API server request fairness
Log backend ingestion budget
DB connection/queue/object-storage quotas
~~~

There is no reason to generate synthetic stress to “prove quotas are missing.” That follows from the **API scope of ResourceQuota and shared-resource architecture**; real performance testing belongs to a separately planned capacity test.

### 13.9. Additional Read-Only Commands

~~~bash
kubectl -n quota-noisy-neighbor-lab get resourcequota small-budget -o yaml
kubectl -n quota-noisy-neighbor-lab get limitrange container-defaults -o yaml
kubectl -n quota-noisy-neighbor-lab get pod idle-a -o yaml
kubectl -n quota-noisy-neighbor-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n quota-noisy-neighbor-lab get networkpolicies

# Subject to permissions / metrics-server installation:
kubectl -n quota-noisy-neighbor-lab top pods
~~~

**Never run `kubectl get secrets -o yaml` or dump kubeconfigs/tokens** to analyze quotas. If you lack permissions to read nodes, StorageClasses, or APF, ask the platform owner for the needed telemetry rather than requesting `cluster-admin`.

### 13.10. Offline Calculation Alternative Without a Cluster

Quota:

~~~text
pods hard:             1
requests.cpu hard:     100m
limits.cpu hard:       300m
requests.memory hard:  128Mi
limits.memory hard:    256Mi
~~~

One active Pod:

~~~text
requests.cpu:     50m
limits.cpu:       100m
requests.memory:  32Mi
limits.memory:    64Mi
~~~

Question: with two identical Pods, CPU requests = 100m (within cap), memory = 64Mi (within cap), CPU limits = 200m (within cap)—why is the second Pod blocked?

**Answer:** Because **`pods hard=1`**, an object-count cap independent of CPU/memory thresholds. All applicable quota conditions must be satisfied simultaneously.

Follow-up: if that single Pod opens 10,000 short-lived HTTP connections to a backend, does the lab's ResourceQuota reject individual connections?

**Answer:** No. Kubernetes CPU/memory/object quotas do not define connection-rate limits. Appropriate gateway/network/backend controls are needed.

### 13.11. Safe Cleanup

~~~bash
kubectl config current-context
kubectl -n quota-noisy-neighbor-lab get pods,resourcequotas,limitranges

# Delete both sample Pods first, even if Pod B was never created.
kubectl delete -f tenant-lab-pod-b.yaml --ignore-not-found
kubectl delete -f tenant-lab-pod-a.yaml --ignore-not-found

# Delete only the lab's ResourceQuota/LimitRange.
kubectl delete -f tenant-lab-budget.yaml --ignore-not-found

kubectl -n quota-noisy-neighbor-lab get pods,resourcequotas,limitranges
~~~

If you never created `tenant-lab-pod-b.yaml`, `kubectl delete -f` will error reading the file; skip it and delete Pod `idle-b` directly if it exists and belongs to you. Only delete `quota-noisy-neighbor-lab` if you created it exclusively, verified no one else's resources exist inside, and have permission:

~~~bash
kubectl delete namespace quota-noisy-neighbor-lab
~~~

**Deleting a namespace deletes everything inside it**; never run it on a shared namespace or when others' PVCs/Secrets/workloads exist. Never touch nodes, cluster policies, or shared backends when cleaning up a lab.

## 14. Runbook: Tenant B Is Slow While CPU/Memory Quotas Are All Green

### 14.1. Start From Victim Symptoms and SLOs

When Team B reports p99 latency spikes or Pod restarts, do not immediately assume “Tenant A is exceeding quota.” Steps:

1. Confirm **timestamp, request type, service, and impacted SLO**.
2. Check Tenant B's own recent changes: deploys, configs, HPA, DB migrations.
3. Inspect pod/node placement, DNS, network, storage, backends, and API control plane for saturated shared resources.
4. Identify **which workload correlates in time** with the bottleneck by identity/tenant.
5. Distinguish **symptoms**, **root cause**, and **missing limit policy**.
6. Apply **scoped** pressure relief approved by owners; never delete others' Pods before gathering evidence.
7. Verify B recovers and A remains within negotiated budgets.

### 14.2. Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["Tenant B SLO degrades"] --> B{"Are B Pods Ready/Available?"}
    B -->|No| C["Pod status, scheduler, quota, storage mounts, admission, image pull"]
    B -->|Yes| D{"Latency in app or dependency?"}
    D -->|App| E["CPU throttling, GC, queues, concurrency, retries"]
    D -->|Dependency| F{"Which dependency is saturated?"}
    F --> NET["Ingress/Egress/NIC/DNS"]
    F --> IO["PVC/CSI/node disk IOPS"]
    F --> API["API server/APF/webhook"]
    F --> DB["DB/cache/queue/external API"]
    F --> OBS["Logs/metrics/tracing backend"]
    NET --> G["Correlate timeline, tenant attribution, quota enforcement"]
    IO --> G
    API --> G
    DB --> G
    OBS --> G
    E --> G
    C --> G
    G --> H["Scoped mitigation + verify SLO recovery"]
~~~

### 14.3. Step 1 — Inspect Context and Tenant Namespace

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get deployments,statefulsets,daemonsets,jobs
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
kubectl -n TEN_NAMESPACE get resourcequota
kubectl -n TEN_NAMESPACE get limitrange
~~~

If you lack permission for a resource, stay within authorized bounds and ask the platform owner. Never read secrets, cluster-wide audit logs, or another tenant's data outside your permissions.

### 14.4. Step 2 — Is Quota Actually Blocking Admission?

~~~bash
kubectl -n TEN_NAMESPACE describe resourcequota TEN_QUOTA
kubectl -n TEN_NAMESPACE describe limitrange TEN_LIMITRANGE
kubectl -n TEN_NAMESPACE describe replicaset TEN_REPLICASET
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

If the message shows:

~~~text
exceeded quota: tenant-budget
requested: pods=1
used: pods=40
limited: pods=40
~~~

This is a **Pod-count quota admission denial** in this example. HPA/Deployment may want more replicas while the API rejects Pod creation. Next steps:

- Check terminal/stale Pods and clean up with owner approval.
- Check rollout `maxSurge`, HPA desired vs. quota hard, and live Pod counts.
- Evaluate raising quota if the cluster/backends have capacity and approval.
- Or reduce workload footprint, rebalance resources, or fix batch concurrency.

**Never delete ResourceQuotas** to test without confirming tenant ownership and impact.

### 14.5. Step 3 — HPA Desired Rises While Available Stays Flat

~~~bash
kubectl -n TEN_NAMESPACE get hpa
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o wide
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

Classify:

| HPA/Deployment | Signal | Investigation Path |
| --- | --- | --- |
| High HPA desired, quota rejects Pod | `exceeded quota` | Object/resource quotas, requests/defaults |
| Pod Pending | `FailedScheduling` | Nodes/affinity/taints/PVCs/requests |
| Pod ContainerCreating long | `Pulling`/CSI events | Registry, network, storage, secrets |
| Pod Running yet not Ready | Probe/dependency errors | App startup/DB/DNS |
| Ready Pods rise yet B stays slow | p99/DB/storage/gateway saturation | Shared dependencies |

**HPA only adjusts replica count; it cannot promise real backend capacity to serve requests.** Raising `maxReplicas` can worsen shared backend saturation without downstream budgets.

### 14.6. Step 4 — Disk I/O or Ephemeral Pressure

Symptoms:

- Slow Pod image pulls, high filesystem latency.
- Kubelet reports disk pressure or evictions.
- CSI read/write latency spikes while PVCs remain Bound.
- Log-collector lag, node filesystem filling or churning.

Ask:

1. Which tenant spiked disk reads/writes, log volume, or PVC activity?
2. Are workloads co-located on the same node or shared storage backend?
3. Are `requests.ephemeral-storage`/`limits.ephemeral-storage` declared?
4. Does the StorageClass use an appropriate performance tier?
5. Is there a shared RWX/NFS metadata bottleneck?
6. Did a batch window overlap B's traffic peak?

**Never diagnose solely from free disk capacity.** Check throughput, IOPS, latency, and queue depth—not just used GiB.

### 14.7. Step 5 — Network / DNS / NAT

Symptoms:

~~~text
App B connect timeouts / DNS SERVFAIL
Pod B CPU/memory look normal
Ingress 5xx, upstream connect errors climb
~~~

Check:

- CoreDNS/NodeLocal DNS query latency, error rate, and cache hit rate.
- NIC bytes/s, dropped packets, conntrack/NAT entries.
- NetworkPolicy changes or gateway routing/endpoint health.
- Retry storms, short-lived connections, per-request DNS lookups.
- Cloud NAT/network/egress quotas and gateway rate-limit counters.

**A default-deny NetworkPolicy causes timeouts by blocking packets**, which differs from network saturation. If traffic is policy-denied, adjust allowlists accurately; if allowed traffic is excessive, apply rate/concurrency/throughput controls.

### 14.8. Step 6 — Kubernetes API and Admission/Webhook Bottlenecks

Symptoms:

- Elevated Kubernetes API request latency.
- Frequent `429 Too Many Requests` or client throttling.
- Controllers/Operators/GitOps reconcile slowly.
- ReplicaSets fail to create Pods despite free quota.
- Webhook timeouts or validation failures.

Inspect via platform telemetry:

- APF classification/queues, request duration, rates per actor/UserAgent.
- Controller reconciliation/backoff and watch reconnects.
- Etcd latency, object counts/churn.
- Admission webhook latency/errors, certificates/DNS/Service health.
- Controllers creating/updating excessive CRDs.

Mitigation:

- Switch polling loops to scoped informers/watches.
- Throttle object creation/reconciliation and retries in tenant controllers.
- Narrow RBAC access scope; avoid unnecessary cluster-wide lists.
- Platform adjusts APF/HA/capacity with evidence and change approval.

**Never alter production `FlowSchema`s/`PriorityLevelConfiguration`s** just to raise your team's priority; doing so can starve cluster-critical traffic.

### 14.9. Step 7 — Shared Backends

If App B is waiting on DB/queue/Redis/external APIs:

| Evidence | Likely Bottleneck | Control |
| --- | --- | --- |
| DB pool waits rise, `429` or connection errors | Too many connections | Pool budgets, concurrency, DB capacity |
| Query latency / lock waits rise | DB saturation/contention | Query profiling, isolation/maintenance windows |
| Queue lag rises while worker CPU stays low | Broker/disk/backend slow | Broker quotas, batching, downstream capacity |
| Redis evictions / hot-key spikes | Cache contention | Cache tiers/keys/tenant limits |
| Object store `503`/`429` | Provider throttling | Per-identity rates, retry budgets, queuing |
| Registry image pull errors | Registry quota/network | Pull waves, caches/mirrors, smaller images |

Do not scale up frontend Pods when the root cause is a saturated DB server. You may need to **rate-limit or pause batch runs** under an approved runbook.

### 14.10. Step 8 — Log and Metrics Pipeline

Team A turns on DEBUG:

~~~text
T+00: A's log rate jumps
T+03: node log-agent queues back up
T+05: log backend throttles ingestion
T+07: B's monitoring lags, dashboards time out
~~~

Solutions:

- Lower log verbosity or enable sampling on A.
- Enforce per-tenant ingest budgets and fair queuing.
- Adjust retention/indexing and metrics cardinality.
- Alert on dropped logs, not only accepted ingestion.
- Protect sensitive data in debug logs.

If trimming logs risks losing incident-investigation telemetry, prioritize critical streams and retention rather than dropping security audit logs to cut cost.

### 14.11. Step 9 — Pick the Least-Disruptive Mitigation

**Priority order:**

1. Stop the abnormal source with owner approval: tight retry loops, DEBUG logs, batch concurrency.
2. Apply targeted rate/concurrency budgets at gateways, DBs, queues, or backends.
3. Reschedule batch loads or prioritize critical traffic.
4. Separate nodepools, storage tiers, or backends if shared contention recurs.
5. Tune requests/limits/quotas/capacity where they are the true constraint.
6. Platform expands shared infrastructure if raw capacity is truly exhausted.

Every mitigation carries side effects: throttling batch delays Team A's jobs; raising quotas raises bills; editing network policies can expose paths; moving nodepools can leave Pods Pending. **Document owner, rollback, and SLO recovery criteria.**

### 14.12. Step 10 — Verify Recovery and Prevent Recurrence

After the change, verify:

- B's SLOs recover—not merely that CPU looks normal.
- Shared backend latency and queues subside.
- Tenant A continues operating within its agreed budget.
- No elevated error/drop rates or SLO regressions appear in another tenant.
- Enforcements/budgets are persisted in the source of truth.
- Alerts fire if the condition returns.
- Postmortem pinpoints missing controls: requests/limits, APF, DB budgets, log quotas, nodepool isolation, or identity attribution.

**Do not close an incident just because some of A's Pods were deleted** if a shared query, gateway, or upstream API remains clogged.

## 15. Case Study: Tenant A's Batch Job Spikes Tenant B's Latency Despite Valid Quotas

### 15.1. Architecture

Cluster setup:

~~~text
team-analytics namespace:
  CronJob export-daily
  6 worker Pods when active
  each Pod requests 100m CPU, 256Mi memory
  50Gi PVC on StorageClass standard
  ResourceQuota requests.cpu hard=2, requests.memory hard=4Gi
  ResourceQuota requests.storage hard=100Gi

team-payments namespace:
  Deployment payment-api, 3 replicas
  StatefulSet payment-db with PVC on shared storage backend
  ResourceQuota requests.cpu hard=6, requests.memory hard=12Gi

Shared:
  "standard" tier storage backend
  node network + log collection
  observability backend
~~~

This is a **hypothetical architecture** for analyzing performance isolation, not a real cluster.

### 15.2. Hypothetical Timeline

| Time | Observation | Key Detail |
| --- | --- | --- |
| 09:00 | A starts `export-daily`, 6 Pods all within quota | No quota breached |
| 09:02 | A ramps up storage writes and metadata ops | Shared storage I/O |
| 09:03 | Shared storage read p99 climbs 8ms → 60ms | Backend saturating |
| 09:04 | B `payment-db` query latency climbs | B shares the backend |
| 09:05 | B `payment-api` p99 rises 180ms → 640ms | B breaches SLO |
| 09:06 | B HPA scales 3 → 6 (if CPU/signals trigger) | More Pods, I/O bottleneck remains |
| 09:07 | A log rate spikes, collector queues back up | Shared observability pressure |
| 09:10 | Platform confirms I/O contention; A owner lowers batch concurrency per runbook | Approved mitigation |
| 09:15 | Storage latency drops; B p99 returns near baseline | Recovery verified |

Values are **illustrative only**. Do not infer causation from a timeline alone; correlate storage backend IOPS/latency metrics and reliable volume-to-tenant mappings.

### 15.3. Why Didn't ResourceQuota Prevent This?

Tenant A used:

~~~text
CPU requests = 6 × 100m = 600m < 2 CPU quota
Memory requests = 6 × 256Mi = 1536Mi < 4Gi quota
PVC requested storage = 50Gi within granted quota
~~~

Yet **PVC I/O rates** saturated the backend shared with B. CPU/memory/PVC-capacity quotas do not cap random read/write IOPS.

That does not make ResourceQuota useless—it still blocked several forms of resource hoarding. It is simply **insufficient** for this specific bottleneck.

### 15.4. Why Didn't Scaling B's HPA Solve It?

When `payment-api` slows down because `payment-db` queries take 60ms instead of 8ms, adding API Pods can:

- Open more DB connections.
- Increase in-flight queries to the database.
- Trigger more timeout retries.
- Add zero IOPS to the storage backend.
- Lengthen queues even further.

HPA scales capacity at one tier while the root bottleneck sits in storage at another tier. **No replica formula can fix a saturated backend without load control or backend capacity.**

### 15.5. Verify Evidence Before Acting

Runbook:

1. B confirms p99/5xx/query latency jumped at 09:04.
2. A confirms the 09:00 scheduled Job and a post-release write-pattern change.
3. Platform maps `StorageClass` to shared backend volumes/pools.
4. Volume metrics show A's I/O jumping alongside total backend queue depth.
5. Rule out network outages, CPU throttling, DNS failures, or unrelated DB lock storms.
6. A's owner agrees to lower concurrency or shift the batch window.
7. Observe shared storage latency falling and B's p99 recovering.

**Never inspect A's or B's PVCs or data outside your authorization just to assign blame.** Volume IOPS/latency/namespace/Pod-UID metrics are sufficient without viewing data contents.

### 15.6. Immediate Mitigation

Options:

- Reduce `export-daily` `parallelism` or worker concurrency to approved levels.
- Cap I/O at the backend/storage tier if CSI/cloud supports it safely without surprises.
- Shift batch jobs to off-peak hours if business deadlines allow.
- Tune B's HPA and DB pools to avoid amplification when the DB slows.
- Trim unnecessary batch log verbosity.
- Perform a controlled rollback of the batch release if it altered I/O patterns.

**Never have platform immediately delete A's Pods** unless incident command and runbooks authorize it; abrupt kills can corrupt job state or require complex recovery.

### 15.7. Long-Term Preventive Design

Postmortem actions:

| Issue | New Control | Evidence |
| --- | --- | --- |
| Shared I/O contention | Separate storage performance pools or per-tenant IOPS budgets | Volume metrics, I/O throttling |
| Batch overlaps peak | Job scheduling windows / concurrency caps | Job start/active concurrency |
| Log burst | Per-tenant log ingest budgets, sampling | Collector dropped/throttled, retained events |
| B API scales when DB slows | Downstream-aware concurrency limits | DB pool wait and p99 |
| Missing IOPS attribution | Reliable volume/PVC → tenant mapping | Dashboards and chargeback |
| Lack of early warning | Alert on storage queue depth + B p99 | Detection before SLO breach |
| Many teams on one small backend | Capacity planning / service-tier segmentation | SLO tests under overlap profiles |

**Separating node pools** reduces node-local disk contention, yet if both PVCs hit the **same storage array**, node separation will not isolate backend IOPS. Verify **which resource is actually shared**.

### 15.8. Acceptance Criteria After Changes

In a controlled test:

~~~text
A completes batch within the new deadline
B p99 stays within SLO error budget
Storage I/O queues remain within backend capacity
Log ingestion causes no data loss for B
No unexpected Pod/PVC evictions occur
Quotas and RBAC are not left permanently loosened
~~~

Maximum possible throughput is not required. The goal of multi-tenancy is **predictable service levels without unreasonable cross-tenant interference**.

### 15.9. Takeaway

A tenant can:

1. Comply with CPU/memory quotas.
2. Stay within PVC capacity.
3. Have zero Pending Pods.
4. Still severely degrade another team via I/O, DNS, networking, or shared backends.

**Preventing noisy neighbors requires multi-dimensional budgeting and isolation**, not just tweaking `requests.cpu` or `limits.memory`.

## 16. Common Misconceptions About Isolation and Quotas

**“If each namespace has a CPU/memory quota, teams cannot affect each other.”** False. They still share NICs, disk I/O, the API server, DNS, storage, logging, and backends.

**“ResourceQuota is a comprehensive runtime limiter.”** False. It primarily governs admission/resource accounting for supported resources and does not cap all live Pod activity.

**“A 100m CPU limit means a Pod can only send a few requests/sec.”** False. I/O-bound workloads can open many network connections or API calls using tiny CPU.

**“A memory limit prevents a Pod from saturating node bandwidth.”** False. Memory limits are not network bandwidth limits.

**“ResourceQuota `pods=10` guarantees the API server will never see a request storm.”** False. One Pod can emit heavy API calls, events, and watcher load.

**“Quota `configmaps=100` caps the create/delete rate of ConfigMaps.”** False. It caps current object counts under quota accounting, not API write QPS.

**“LimitRange caps total namespace resources.”** False. LimitRange governs per-object defaults/min/max; aggregate budgets require ResourceQuota or other controls.

**“Guaranteed QoS guarantees IOPS, network bandwidth, and p99.”** False. Kubernetes QoS classes relate primarily to CPU/memory requests/limits and eviction semantics.

**“PVC `requests.storage: 20Gi` guarantees 20Gi and dedicated IOPS.”** False. Requested space does not equal performance isolation.

**“A Bound PVC proves the volume is not bottlenecked.”** False. Bound indicates provisioning/binding status, not throughput or latency.

**“An `ephemeral-storage` limit blocks I/O throttling from byte one.”** False. Kubelet accounting/eviction is not IOPS shaping and carries monitoring/layout caveats.

**“`emptyDir.sizeLimit` is an MB/s cap.”** False. It relates to capacity, not throughput.

**“Separating nodepools eliminates all noisy neighbors.”** False. API server, DNS, cloud storage, logging backends, and DBs can still be shared.

**“A toleration forces a Pod onto tainted nodes.”** False. A toleration merely permits scheduling there; forced placement requires affinity/`nodeSelector`.

**“Taints/tolerations are a strong security boundary even if tenants edit Pod specs.”** False. Admission/RBAC must restrict placement and node/SA privileges.

**“A high PriorityClass protects an app from disk I/O contention.”** False. Scheduler priority/preemption creates neither IOPS nor cloud quotas.

**“PodDisruptionBudget blocks all Pod evictions.”** False. PDBs govern voluntary disruptions such as drains, not node resource-pressure evictions or hardware failures.

**“A default-deny NetworkPolicy caps the request rate of allowed connections.”** False. Standard NetworkPolicy controls reachability, not RPS or bandwidth shaping.

**“NetworkPolicy always treats `hostNetwork` Pods like normal CNI Pods.”** Uncertain. Depends on the CNI/datapath; test empirically.

**“Gateway rate limits protect all cluster traffic.”** False. East–west or egress flows can bypass gateways unless constrained properly.

**“Limiting RPS alone always keeps the backend safe.”** False. Slow requests and concurrency/queue depth can exhaust connection/thread pools.

**“CPU quotas protect CoreDNS.”** False. Apps can send high DNS lookups on low CPU; use caching, retry budgets, and DNS telemetry.

**“Scaling CoreDNS infinitely fixes DNS loops.”** False. Abusive query sources/retries continue straining shared networking and backends.

**“APF is a per-namespace ResourceQuota.”** False. API Priority and Fairness regulates API server request concurrency/queuing via `FlowSchema`/`PriorityLevelConfiguration`, unlike CPU/object quotas.

**“APF also governs request rates to Postgres.”** False. APF belongs to the Kubernetes API server, not a database gateway.

**“Using informers eliminates all API load.”** False. Informers still list/watch/reconnect; bad designs cause excessive watches and events.

**“No high Pod CPU means no noisy neighbor.”** False. Contention can stem from I/O, network, API, observability, or external backends.

**“Log rotation caps log write rates.”** False. Rotation manages file size/lifecycle; a Pod can still write and rotate rapidly.

**“Adding `user_id`/`request_id` labels to metrics aids debugging for free.”** False. High cardinality can saturate or OOM the metrics backend.

**“Namespace RBAC grants read access to all backend logs/traces.”** False. Observability requires independent multi-tenant authn/authz.

**“HPA `maxReplicas=8` means the DB can never see more than 8 connections.”** False. Each Pod opens a multi-connection pool, and Jobs/other workloads also connect.

**“When HPA scales properly, the workload SLO will be met.”** False. Ready replicas can climb while a downstream backend stays saturated.

**“Node autoscaling adding nodes speeds up a PVC backend.”** Uncertain. Adding compute nodes does not raise storage array or DB limits.

**“CronJob `concurrencyPolicy: Forbid` caps all Jobs in the namespace.”** False. It coordinates Jobs of that single CronJob per controller semantics.

**“One namespace quota acts as a team budget across multiple namespaces.”** False. Multi-namespace budgets require governance, hierarchical quotas, or aggregation.

**“Separate namespace ServiceAccounts create separate cloud API rate limits.”** Uncertain. If they map to the same cloud IAM role/API key, the provider sees one consumer.

**“Deleting Team A's Pods is how you confirm A caused the incident.”** Inappropriate. Can destroy business state/data; gather evidence, approvals, and use low-risk mitigations.

**“Two metrics rising together proves causal impact.”** False. Check dependency traces, backend saturation, controls, and input loads.

**“Raising every resource quota fixes Pending.”** False. Pending can come from nodes, affinity, or PVCs; quota admission is a different layer.

**“Raising `maxReplicas` is always safe when a tenant has CPU quota.”** False. Scaling out increases DB connections, registry pulls, logs, and API traffic.

**“Checking only Team A's SLOs suffices to evaluate noisy neighbors.”** False. Monitor Team B and shared dependencies too.

**“Adding a `tenant-id` label is enough for chargeback/enforcement.”** No, if tenants can self-edit labels; rely on verified identity and ownership sources.

**“Namespaces provide security equivalent to dedicated clusters, so dedicated clusters are never needed.”** False. High-trust boundaries may require dedicated nodes, clusters, or backends.

## 17. Self-Check Exercises and Suggested Answers

### Exercise 1 — Counting Resources Against Quota

A namespace has:

~~~yaml
hard:
  requests.cpu: "2"
  requests.memory: 4Gi
  pods: "5"
~~~

Four active Pods exist, each requesting 200m CPU and 256Mi memory. A fifth Pod requests 500m CPU and 1Gi memory. Do these three quotas exceed `hard`?

**Suggested answer:** Total CPU `4×200m+500m=1300m ≤ 2000m`; memory `4×256Mi+1024Mi=2048Mi ≤ 4096Mi`; Pod count = 5, equal to `hard`. **Does not exceed these three quotas** absent other quotas/admission rules. Scheduling/capacity can still block it.

### Exercise 2 — One Quota Blocks Everything

Keep the `hard` quota from Exercise 1, except 5 active Pods already exist while only 800m CPU is used. Can a Pod requesting 50m CPU and 32Mi memory be created?

**Suggested answer:** No under `pods hard=5` if the Pod counts as active and `used=5`; remaining CPU/memory headroom does not override the Pod-count quota.

### Exercise 3 — Do Compute Quotas Cap DB QPS?

A Pod has a 100m CPU limit and runs heavy I/O-bound SQL queries. CPU stays at 80m while the cluster-wide DB saturates. Is Kubernetes ResourceQuota ensuring DB fairness?

**Suggested answer:** No. You need pooling, per-tenant connection/query budgets, app/DB throttling/backpressure, and possibly separate backends.

### Exercise 4 — LimitRange Differs from ResourceQuota

A namespace has a LimitRange default CPU request of 100m/container and no ResourceQuota. Are total namespace CPU requests automatically capped at 10 CPU?

**Suggested answer:** No. LimitRange defaults/validates per container/Pod; it does not impose an aggregate 10-CPU budget. Use ResourceQuota or other tenant governance.

### Exercise 5 — QoS and IOPS

A `Guaranteed` Pod sets CPU/memory requests equal to limits. Can you promise 500 IOPS to its PVC based solely on QoS class?

**Suggested answer:** No. Kubernetes QoS classes do not guarantee storage IOPS; you need storage backend performance tiers/QoS and monitoring.

### Exercise 6 — PVC Capacity vs. Latency

A `20Gi` PVC uses only 4Gi, yet read p99 latency hits 120ms. Is that plausible?

**Suggested answer:** Yes. Capacity usage and I/O latency are distinct; backend IOPS/queues, network/storage topology, and workload patterns can cause contention.

### Exercise 7 — Ephemeral Storage

A container has an `ephemeral-storage: 1Gi` limit. Can it write at 100MiB/s briefly before reaching 1Gi?

**Suggested answer:** Likely yes. A storage size limit is not a throughput cap; kubelet accounting and eviction follow separate intervals and conditions.

### Exercise 8 — Log Rotation

Platform configures 10MiB/file container log rotation. A Job keeps writing 100MiB/min. Will node disk I/O automatically drop to 10MiB/min?

**Suggested answer:** No. Rotation caps file retention/size, not source write rates. Adjust log level, sampling, and agent ingest budgets.

### Exercise 9 — NetworkPolicy

A NetworkPolicy allows only frontend Pods to call backend Service TCP/8080. Does that guarantee frontend sends at most 100 req/s?

**Suggested answer:** No. NetworkPolicy governs reachability/ports; rate limiting requires gateway/mesh/app/proxy/backend controls if supported.

### Exercise 10 — Default-Deny Does Not Fix Everything

Tenant B hits DNS timeouts right after default-deny egress is applied. Should you raise B's CPU quota?

**Suggested answer:** First check DNS/NodeLocal DNSCache allow rules, CNI, endpoints, and policies; raising CPU quota does not restore network connectivity.

### Exercise 11 — DNS Noisy Neighbor

Tenant A runs a fresh DNS lookup per HTTP request, CoreDNS latency spikes, and Tenant B sees SERVFAILs. Name three mitigations.

**Suggested answer:** Connection reuse / TTL-respecting DNS caching, backoff/retry budgets, CoreDNS/NodeLocal DNSCache telemetry, platform scaling, or workload isolation where appropriate.

### Exercise 12 — API List Storm

Controller A holds cluster-wide `list pods` permission and polls every 100ms. Does `pods: 10` in namespace A limit the controller's API QPS?

**Suggested answer:** No. Pod quota caps object count, not API LIST rate. Use scoped informers/watches, client backoff, and platform APF/capacity controls.

### Exercise 13 — API Priority and Fairness

Does APF cap DB connections between Tenants A and B?

**Suggested answer:** No. APF regulates Kubernetes API server requests, not Postgres traffic. DBs need their own limits, pools, and backend controls.

### Exercise 14 — Object-Count Quotas and Churn

A namespace always holds 20 ConfigMaps, yet a Job creates and deletes 20 ConfigMaps thousands of times an hour. Can `configmaps: 30` stay green?

**Suggested answer:** Yes. Counting concurrent existing objects differs from write QPS/churn; the API server, etcd, admission, and audit logs still carry the load.

### Exercise 15 — Admission Webhook Bottleneck

Tenant A spawns thousands of Pods, slowing a validating webhook and delaying Team B's rollout. Which layer should you inspect?

**Suggested answer:** Webhook Service health/latency/timeouts/match scope, API requests, event rates, client backoff, and batching—not B's CPU quota right away.

### Exercise 16 — Metrics Cardinality

An app emits a metric with a unique `request_id` label. What happens across 100,000 requests with 100,000 distinct values?

**Suggested answer:** It creates at least 100,000 series/label combinations for that metric (depending on other labels), driving up memory, ingest, and query cost. Keep low-cardinality route/method/status labels on metrics and put `request_id` in authorized traces/logs.

### Exercise 17 — Monitor-Only Log Quota

A tenant doc lists a 500MiB/day log budget, yet the backend has no ingestion limit or alerting. Is a hard quota enforced?

**Suggested answer:** No. That is only a budget on paper. Enforce via collector/backend with evidence, or label it monitor-only.

### Exercise 18 — NodeSelector and Toleration

A Pod has toleration `dedicated=batch:NoSchedule` without a `nodeSelector`. Will it definitely run on the batch nodepool?

**Suggested answer:** No. A toleration permits scheduling onto tainted nodes without forcing it; add required node affinity/`nodeSelector` and protect via admission.

### Exercise 19 — Nodepool Does Not Separate Storage

Tenants A and B run in separate nodepools yet their PVCs share one storage backend. Can B still suffer from A's IOPS?

**Suggested answer:** Yes. Nodepools reduce node-local contention without changing backend IOPS. Use separate storage pools/tiers/QoS or concurrency budgets.

### Exercise 20 — PDB and Node Disk Pressure

Pod B has PodDisruptionBudget `minAvailable: 2`; its node hits disk pressure and evicts the Pod. Does PDB guarantee eviction cannot happen?

**Suggested answer:** No. PDB regulates voluntary disruptions like drains; it does not stop evictions from node resource pressure or hardware failures.

### Exercise 21 — PriorityClass and Fairness

Tenant A's batch Job sets a very high PriorityClass, preempting Pod B when CPU runs tight. Is that default “fair sharing”?

**Suggested answer:** No. Priority/preemption favors critical workloads yet degrades other teams' SLOs if abused. Govern PriorityClass permissions, nodepool headroom, and batch scheduling.

### Exercise 22 — DB Pool and HPA

HPA `maxReplicas=12`, each Pod opens up to 25 DB connections, and the tenant's DB budget is 200. Is there a potential budget breach?

**Suggested answer:** Yes. `12×25=300>200`; reduce per-Pod pool/concurrency, lower max replicas, or add a tested pooler/tenant budget. 300 is the configured ceiling, not necessarily live open connections.

### Exercise 23 — RPS vs. Concurrency

A gateway limits 100 RPS, yet each request holds a DB connection for 10 seconds. Roughly how many requests can be in-flight at steady state at 100 RPS?

**Suggested answer:** By Little's Law, `L ≈ 100 × 10 = 1000` in-flight requests. Thus RPS limits **do not replace** concurrency budgets; add in-flight/queue caps and timeouts.

### Exercise 24 — Retry Storm

An external API returns `429`, and controller A retries immediately without backoff. Tenant B sharing that API key fails too. What needs fixing?

**Suggested answer:** Retries with backoff + jitter, honoring `Retry-After`, shared/per-tenant budgets, circuit breakers, and separate identities where supported.

### Exercise 25 — Shared Cloud Identity

Two namespaces use different Kubernetes ServiceAccounts yet map to one cloud IAM role/API key. The provider throttles by IAM identity. Are quotas independent?

**Suggested answer:** Unlikely; the provider may treat them as one consumer. Separate backend identities/quota attribution when true isolation is required.

### Exercise 26 — Registry Pull Spike

One team creates 200 Pods simultaneously pulling a 1Gi image, throttling the registry. Other teams see slow image pulls. Did CPU/memory quotas protect the registry?

**Suggested answer:** No. Use rollout waves, concurrent Pod-creation caps, image optimization/caches/mirrors, registry/network capacity, and identity-aware pull budgets.

### Exercise 27 — CronJob `concurrencyPolicy`

Two CronJobs in the same namespace each set `concurrencyPolicy: Forbid`. Can at most one Job run in the entire namespace at once?

**Suggested answer:** No. `Forbid` governs Jobs belonging to each individual CronJob, not a namespace-wide concurrency quota. Use batch queues, tenant quotas, or external schedulers.

### Exercise 28 — Node Autoscaling

HPA desired jumps from 4 to 20, leaving 16 Pods Pending. The node autoscaler provisions nodes. Are DB and observability backends guaranteed to handle 20 Pods?

**Suggested answer:** No. Node capacity differs from downstream capacity. Size DB pools, log ingest, DNS, registry, request/concurrency budgets, and SLOs.

### Exercise 29 — Cross-Namespace Tenant Budgets

Team A owns three namespaces, each with `requests.cpu=4` CPU quota. Is Team A's aggregate ceiling 4 CPU?

**Suggested answer:** No. Combined request potential reaches 12 CPU across independent quotas, subject to other constraints. Enforcing a team-wide ceiling requires governance, hierarchical quotas, or aggregation.

### Exercise 30 — RBAC Isolation vs. Storage

Tenant A has its own namespace and RBAC blocking reads of B's Pods, yet both share an NFS server. Can A slow down B via heavy metadata operations?

**Suggested answer:** Yes. API RBAC does not isolate NFS performance. Use server quotas/performance tiers, I/O fair-sharing, or separate shares/pools.

### Exercise 31 — NetworkPolicy and Security

A batch nodepool has a taint, yet users can set tolerations/`nodeSelector`s themselves and run privileged Pods. Is that nodepool a strong tenancy boundary?

**Suggested answer:** Not yet. Admission must restrict placement alongside RBAC, Pod Security, ServiceAccount/host-access controls, and potentially dedicated clusters for untrusted tenants.

### Exercise 32 — Noisy Neighbor vs. Network Error

Pod B DNS lookups time out right after a NetworkPolicy change while CoreDNS QPS looks normal. What should you suspect first?

**Suggested answer:** Egress policy / DNS reachability, NodeLocal DNSCache addresses, or CNI enforcement—not DNS saturation. Inspect recent policy changes and network telemetry.

### Exercise 33 — Label-Based Policy Bypass

A gateway rate limiter reads tenant identity from a client-supplied `X-Team` header. Why is this dangerous?

**Suggested answer:** Clients can impersonate another team to bypass budgets. Quota keys must derive from authenticated identities or verified claims, never untrusted headers.

### Exercise 34 — Admission Quota Passing Yet Pod Slow

Pod A's ResourceQuota is within limits, yet Pod B is slow. Should raising B's ResourceQuota be your first move?

**Suggested answer:** Not without evidence that quota is blocking B's Pods/resources. Investigate shared network, storage, API, backends, app bottlenecks, and SLOs.

### Exercise 35 — Misconfigured APF

An operator in A causes a request storm, so an admin elevates all of Group A to the highest APF priority. Can that worsen Team B's experience?

**Suggested answer:** Yes. Improper APF tuning can starve other teams and cluster-critical traffic. Fix client polling/backoff/scope first, and review platform APF changes with monitoring.

### Exercise 36 — Log Drops and System Health

After enabling an ingest rate limit on Team A, backend congestion clears yet A's security audit logs are dropped. Is the mitigation complete?

**Suggested answer:** No. Protect critical audit streams, classify telemetry by criticality, alert on drops, and tune retention/priority and costs appropriately.

### Exercise 37 — Calculating Latency Degradation

Tenant B baseline p99 is 120ms; during A's batch run it climbs to 300ms. What is the percentage increase?

**Suggested answer:** `(300 − 120) / 120 × 100% = 150%`. This quantifies degradation in the window; it does not by itself prove A caused it without backend and input-load correlation.

### Exercise 38 — Choosing the Protection Layer

A shared API Service is saturated by Tenant A flooding HTTP requests through a gateway. Name two controls other than NetworkPolicy.

**Suggested answer:** Per-tenant gateway rate limits and max concurrency/queue backpressure, keyed by authenticated tenant identity with retry budgets and app/backend capacity controls. NetworkPolicy does not cap RPS.

### Exercise 39 — SLO-Based Prioritization

Analytics A must finish a batch in 2 hours; Payments B requires p99 under 250ms. The shared storage backend cannot serve both concurrently. What should you do?

**Suggested answer:** Evaluate batch windows/rate caps or separate storage tiers/pools, reserved IOPS for B, cost/SLO trade-offs, and dual-owner approvals. Never preempt or delete A's Pods without evidence.

### Exercise 40 — Synthesis Scenario

Namespace A has CPU/memory/PVC quotas; a CronJob spikes log/metrics cardinality; HPA in namespace B scales out yet B still times out because both the DB pool and metrics backend are saturated. Propose a remediation sequence.

**Suggested answer:** Verify B's SLOs and dependency latencies; isolate log ingest/cardinality, DB connection waits, and gateway retries; correlate A's CronJob changes and backend identities; curb log/cardinality emissions and batch concurrency with A's owner; enforce ingest budgets and DB pool/concurrency caps; align HPA max; verify B recovers and A meets its deadline; update tenant budgets/GitOps/alerts and complete a postmortem. Do not merely raise ResourceQuotas or node counts.

## 18. Quick Decision Table: Bottleneck → Control → Evidence

| Symptom | Is CPU/Mem Quota Enough? | Control to Inspect | Reliable Evidence |
| --- | --- | --- | --- |
| Pod hits `exceeded quota pods` | **No**; object quota | ResourceQuota/LimitRange, Pod counts, HPA/rollout surge | Quota `used/hard`, Events |
| CPU throttling in Tenant A | Compute adjustment may help | Requests/limits, capacity, QoS | cgroup CPU throttling, latency |
| Node disk pressure / ephemeral writes | **No** | Ephemeral requests/limits, log rate, node capacity | Disk write latency, filesystem pressure, evictions |
| PVC has free space yet p99 slow | **No** | Storage performance tier/QoS, IOPS budget | Volume/backend latency, queue depth |
| Egress bandwidth/NAT saturated | **No** | Egress shaping, per-tenant budgets, connection reuse | NIC/NAT drops, bytes, connection metrics |
| Ingress `429` while DB is healthy | Not directly | API gateway rate/connection limits | Gateway reject/budget counters |
| API server `429`/slow | Not directly | APF, controller client backoff, API capacity | APF queues, request duration, client identity |
| High CoreDNS SERVFAILs | Not directly | DNS caching/backoff, CoreDNS capacity | DNS QPS/SERVFAIL/cache hits |
| Log backend ingestion throttled | Not directly | Collector budgets, sampling, log levels | Dropped/accepted bytes, lag |
| Metrics backend OOM / slow queries | Not directly | Series cardinality / query limits | Active series, query concurrency |
| DB connection pool exhausted | **No** | Per-tenant pools/concurrency, DB limits | Active/wait/timeout counts |
| Queue broker throughput saturated | **No** | Broker quotas, producer rates, batching | Lag, producer throttling, disk throughput |
| Ready Pods rise while SLO stays bad | Not necessarily | Downstream saturation, gateway routing, retry storms | Tracing, p99, DB/storage/network metrics |
| Batch hurts another team on same node | Partially | Nodepool, scheduling, I/O/network controls | Co-location and resource-pressure metrics |
| Batch hurts via shared DB despite separate nodes | **No** | Backend tenant quotas / split backends | Per-identity DB query/connection metrics |

**Use this table to steer investigation**, not as an automatic diagnosis from one symptom. For instance, `429` can come from the API server, gateway, or an external API; verify the response source via authorized logs/headers/traces without printing credentials.

### 18.1. Priority Order of Mitigations

When compute shortages and external bottlenecks occur together:

1. **Protect integrity and security:** prevent tenants from bypassing namespaces, RBAC, or Pod Security.
2. **Protect critical SLOs:** enforce budgeted backpressure/rate limits on shared backends.
3. **Throttle load at the source:** batch concurrency, log/metrics emission, retries.
4. **Add capacity at the right layer:** raise DB IOPS or gateway throughput once measured—do not add compute nodes for a DB bottleneck.
5. **Long-term separation:** dedicated nodepools, storage pools, backend instances, or clusters where justified.
6. **Governance:** budget source of truth, identity attribution, alerts, and expiring exceptions.

“Add nodes” should never be the reflex response to every Kubernetes incident.

### 18.2. Namespace, Nodepool, or Dedicated Cluster?

| Question | If Yes | Suggestion |
| --- | --- | --- |
| Need only team ownership / API separation? | Yes | Namespace + RBAC/quotas/policies |
| Workloads have vastly different node I/O or network profiles? | Yes | Dedicated nodepool/placement protected by admission |
| Need control-plane / API server isolation? | Yes | Evaluate a dedicated cluster |
| Need strict data / identity isolation? | Yes | Dedicated cluster/credentials/backends per threat model |
| Shared DB/storage bottleneck? | Yes | Backend tiers/QoS or dedicated instances/pools |
| Need cost reduction with flexible batch? | Yes | Batch windows, priority fairness, rate/queue budgets |

**Splitting clusters does not automatically split cloud databases or egress API quotas.** Map every dependency before investing.

## 19. Multi-Team Shared-Cluster Operations Checklist

### 19.1. Pre-Onboarding Tenant Inventory

- [ ] Documented owner for tenant, namespaces, ServiceAccounts, and backends.
- [ ] Identified workload profile: interactive, batch, stateful, latency-critical, platform agents.
- [ ] Defined SLO/criticality and known peak traffic/concurrency.
- [ ] ResourceQuota CPU/memory/object counts aligned with node capacity.
- [ ] LimitRange defaults/min/max aligned with workloads and sidecars.
- [ ] PVC/capacity/StorageClass quotas where needed, with explicit awareness that **they do not cap IOPS**.
- [ ] Managed ephemeral storage/logging to prevent disk pressure.
- [ ] Listed shared dependencies: DNS, API server, Ingress/Gateway, storage, DB, cache, queue, object storage, registry, observability.
- [ ] Escalation contacts for platform, network, storage, DB, and observability owners.
- [ ] Tenants are never given `cluster-admin` to edit quotas or node placement.

### 19.2. Compute and Scheduler Controls

- [ ] CPU/memory requests and limits grounded in profiling/capacity, never under-declared to “beat” the scheduler.
- [ ] HPA `maxReplicas` aligned with quotas, rollout surge, and downstream capacity.
- [ ] Pod-count quota leaves room for expected recovery and rolling updates.
- [ ] Jobs/CronJobs use appropriate concurrency, retry, and backoff policies.
- [ ] Nodepools maintain capacity/headroom, HA topology, and autoscaling budgets.
- [ ] I/O-heavy and latency-critical workloads use separated placement when backed by evidence.
- [ ] Taints/tolerations/`nodeSelector` protected via admission/RBAC so tenants cannot select privileged pools.
- [ ] PriorityClasses cannot be self-elevated to preempt other teams.
- [ ] PDBs configured properly for voluntary disruptions, without assuming protection from all evictions.
- [ ] Telemetry covers node disk, NIC, kubelet, CNI, and CSI pressure.

### 19.3. Network and DNS Controls

- [ ] NetworkPolicies permit only required traffic and CNI enforcement is verified.
- [ ] Tested default-deny + explicit DNS/API/DB allows in staging.
- [ ] Understood `hostNetwork`/NodeLocal DNSCache/CNI semantics and exceptions.
- [ ] Gateway rate limits key off authenticated tenant identity, not spoofable headers.
- [ ] Configured RPS, burst, and max in-flight/concurrency where suitable.
- [ ] Egress budgets/bytes/connection churn monitored or enforced via CNI/cloud/gateway where supported.
- [ ] Configured retry budgets, backoff + jitter, connection reuse, and timeouts.
- [ ] CoreDNS QPS/latency/SERVFAIL and NAT/conntrack metrics monitored.
- [ ] NetworkPolicy is never cited as proof of rate limiting.

### 19.4. Storage and Observability Controls

- [ ] PVC `requests.storage` quotas sized to demand, without assuming IOPS guarantees.
- [ ] StorageClass/CSI/backend provides workload-appropriate performance tiers.
- [ ] IOPS/throughput/latency/queue depth measurable per volume or tenant.
- [ ] Shared RWX/NFS metadata operations capacity-tested with fairness strategies.
- [ ] Ephemeral-storage requests/limits applied where appropriate, with kubelet accounting understood.
- [ ] Container logs have rotation, volume caps, and source sampling where needed.
- [ ] Per-tenant log ingest/quota/dropped events monitored.
- [ ] Metric label cardinality controlled; avoid random IDs and full URL paths.
- [ ] Trace sampling and query concurrency managed per SLO/cost.
- [ ] Logs/traces/metrics enforce authn/authz, retention, and PII/Secret scrubbing.

### 19.5. Control-Plane and API Controls

- [ ] Controllers use properly scoped client libraries, backoff, and informers rather than continuous LIST polling.
- [ ] API server/APF latency, queues, and `429`s have telemetry.
- [ ] API requests carry identity/user-agent attribution where possible.
- [ ] Object-count ResourceQuotas cover relevant CRDs/high-churn resources.
- [ ] Admission webhooks are HA with sound timeouts/`failurePolicy` and narrow match scopes.
- [ ] RBAC avoids unnecessary cluster-wide list/watch.
- [ ] Tenants cannot alter APF, admission, or policy Namespace labels/quotas.
- [ ] GitOps/CRD controllers enforce reconcile rate/queue caps and avoid no-op write loops.
- [ ] Runbook distinguishes tenant API storms from backend/control-plane failures when API latency spikes.

### 19.6. Shared Backend Controls

- [ ] App/tenant DB connection pools align with HPA `maxReplicas`.
- [ ] Backend concurrency/lock/query budgets or isolation tiers in place.
- [ ] Queue/broker quotas/lag/retention partitioned by producer/consumer identities.
- [ ] Object-storage API rates and egress costs tracked per cloud identity/tenant.
- [ ] Container registry pull rates/capacity handle reasonable rollouts/spikes.
- [ ] Gateway/external API quotas avoid single shared credentials when SLOs require independence.
- [ ] Retries cannot amplify backend outages.
- [ ] Clear owner accountability when a tenant exceeds budget, rather than relying solely on auto-deleting Pods.

### 19.7. Security and Governance

- [ ] Namespace RBAC/ServiceAccount identities separated per workload/tenant.
- [ ] PSA `restricted` or admission controls aligned with the trust model.
- [ ] Tenants cannot modify ClusterRoleBindings, PriorityClasses, or others' quotas/limits.
- [ ] Pod/Deployment creation permissions cannot indirectly leverage overly privileged ServiceAccounts.
- [ ] Nodepool labels, taints, and placement policies controlled.
- [ ] Cloud IAM identities/backend roles not shared carelessly.
- [ ] Tenant identities for rate limiting and chargeback derive from trusted sources.
- [ ] Policy-as-code/GitOps and audits track budget changes.
- [ ] Quota/rate-limit/placement exceptions carry owner, timebox, approval, and risk mitigations.
- [ ] Untrusted tenants or sensitive data evaluated for stronger node/cluster/backend isolation.

### 19.8. Investigation and Incident Response

- [ ] Per-tenant SLOs and shared dependency latency metrics in place.
- [ ] Dashboards separate **load-generating tenant — shared bottleneck — impacted tenant**.
- [ ] Ability to correlate Pod UID, PVC, node, backend identity, and timeline within permissions.
- [ ] Runbooks ready for storage latency, DNS, APF, gateway, DB, and observability.
- [ ] Alerts avoid blaming root cause from correlation alone.
- [ ] Load-shedding actions carry owner/rollback; never arbitrarily delete other teams' Pods.
- [ ] Post-mitigation, measure SLOs for both noisy and impacted teams.
- [ ] Update root cause and budgets via review/source of truth.
- [ ] Never run benchmarks/stress tests on production clusters or shared backends without approval.

## 20. Summary: Protecting Shared Resources Layer by Layer

### 20.1. The Five-Question Rule

Before onboarding an application or when a noisy neighbor appears, ask:

1. **Which resources are actually shared?** CPU, RAM, disk IOPS, PVC backend, NIC/NAT, DNS, API server, log collector, DB, broker, registry, or cloud APIs?
2. **What quantity does the current quota measure and block?** Object count, CPU request, storage capacity, RPS, IOPS, connection count, active series, or network throughput?
3. **Is the enforcement point real?** Kubernetes admission, CNI/gateway, CSI/backend, DB pooler, message broker, APF, or observability platform?
4. **Who can alter or bypass the guardrail?** Developer RBAC, ServiceAccounts, admission exceptions, gateway headers, PriorityClasses, node tolerations, or cloud identities?
5. **How do we verify other teams are unaffected?** Per-tenant SLOs, shared backend latency/queues, negative tests, controlled capacity tests, and rollbacks.

If you cannot answer the third question, do not call a configuration value a **hard quota**; it may still be only an **intended/monitor-only budget**.

### 20.2. Layered Design Thinking

~~~mermaid
flowchart TB
    TENANT["Tenant / workload identity"] --> SEC["RBAC + Pod Security + admission"]
    TENANT --> QUOTA["ResourceQuota + LimitRange"]
    SEC --> PLACE["Scheduling / nodepool isolation"]
    QUOTA --> PLACE
    PLACE --> NETWORK["NetworkPolicy + gateway/egress budgets"]
    PLACE --> STORAGE["StorageClass/PVC + backend IOPS governance"]
    NETWORK --> SERVICES["DB/cache/queue/external API budgets"]
    STORAGE --> SERVICES
    TENANT --> CONTROL["API Priority and Fairness + controller backoff"]
    TENANT --> OBS["Logs/metrics/traces tenancy limits"]
    SERVICES --> SLO["SLOs and shared dependency telemetry"]
    CONTROL --> SLO
    OBS --> SLO
    SLO --> REVIEW["Capacity, policy review, remediation"]
    REVIEW --> TENANT
~~~

Each layer has a distinct job:

- **Quota/LimitRange** bounds declared compute and object resources at admission.
- **Node isolation** reduces physical node-level contention when pools are properly enforced.
- **NetworkPolicy** limits allowed connection paths, not traffic volume on permitted paths.
- **Gateway/rate/concurrency limits** protect specific service request paths.
- **Storage performance governance** protects throughput/latency beyond PVC capacity.
- **APF** manages Kubernetes API fairness, not external services.
- **DB/queue/observability budgets** stop cascading impact across shared dependencies.
- **RBAC/admission/cloud identity** keep tenants from bypassing guardrails.
- **Telemetry and SLOs** verify whether the design actually protects impacted teams.

### 20.3. A Conceptual Formula for Blast Radius

There is no standard Kubernetes formula for total tenant impact, yet qualitatively:

~~~text
Maximum potential tenant impact
≈ aggregate demand over time
  × scope of accessible resources
  × degree of dependency sharing/utilization
  ÷ effectiveness of rate limits, fairness, and isolation
~~~

This is a **conceptual model**, not a quantitative formula for guaranteed percentages. The point: the more shared dependencies exist and the fewer per-layer limits you enforce, the more easily one tenant's behavior ripples beyond its namespace.

### 20.4. Conclusion

**ResourceQuota and LimitRange are necessary foundations yet insufficient alone to isolate teams sharing Kubernetes.** They govern CPU/memory requests and limits, object counts, PVC capacity, and declared resources; they **do not guarantee** IOPS, network bandwidth, DNS QPS, Kubernetes API fairness, log ingestion, metrics cardinality, DB connections, or queue/registry/cloud API throughput.

To prevent *noisy neighbors*, first map **resource-sharing paths**, then enforce controls at the right layer: nodepools and placement for node-local interference; storage QoS/backend tiers for I/O; gateway/mesh/app limits for request rate and concurrency; CoreDNS caching for DNS; APF and controller backoff for the API server; observability budgets for logs/metrics; and DB/queue/cloud quotas for downstream dependencies. Every limit requires **an owner, trusted identity, real enforcement, telemetry, and a safe change workflow**.

In Kubernetes orchestration, Pods, Deployments, HPA, the scheduler, networking, and storage together form a desired-state delivery chain. One team can stay completely inside its CPU/memory quota while still slowing down or breaking another team via shared resources. **Effective isolation is measured by the SLOs of both the load-generating team and the impacted team**, not solely by the `Used/Hard` column of a ResourceQuota. Combine least privilege, multi-dimensional budgets, backpressure, observability, and verification so teams can share a cluster **without passing uncontrolled performance or security risks to one another**.
