# Preventing One Team from Exhausting Resources or Disrupting Other Teams

When multiple teams share a Kubernetes cluster, one team's workload can affect another team's workloads even when they run in separate namespaces. A team can spawn too many Pods, request more CPU/memory than the cluster can supply, exhaust PersistentVolumes, create too many LoadBalancers, or saturate networking and shared services. Unrelated applications may then get stuck `Pending`, suffer higher latency, or lose availability.

Kubernetes provides several mechanisms to govern resource consumption and separate team privileges: Namespaces, ResourceQuotas, LimitRanges, requests/limits, PriorityClasses, scheduling constraints, NetworkPolicies, RBAC, and Pod Security Admission. These mechanisms solve different layers of the problem. Namespaces organize and partition objects; quotas cap declared consumption; requests/limits drive scheduling and container usage limits; policies control access and network flows. Achieving fairness requires combining these controls with capacity planning, observability, and clear governance processes.

## Understanding Noisy Neighbor Risk in a Shared Cluster

A noisy neighbor occurs when one workload consumes excessive resources or generates excessive activity, degrading the service quality of other workloads sharing the same infrastructure. Causes can include traffic spikes, misconfigurations, retry loops, memory leaks, concurrent batch jobs, unbounded autoscalers, or a team deploying too many resources.

Resources and services prone to contention include:

| Resource / Service | How One Team Can Cause Impact | Symptoms in Other Teams |
|---|---|---|
| CPU | Creating many Pods, setting unsuitable requests/limits, or running CPU-bound batch jobs. | CPU throttling, higher latency, slower processing. |
| Memory | Exceeding expected memory usage, growing large caches, or leaking memory. | Node memory pressure, OOMKilled Pods, or evictions. |
| Disk and ephemeral storage | Writing unbounded logs, temporary files, or `emptyDir` data. | Disk pressure, Pod evictions, nodes unable to start new containers. |
| Persistent storage | Creating too many PVCs or requesting oversized volumes. | Storage quota/capacity exhaustion, PVCs failing to provision or attach. |
| Pods / IPs / LoadBalancers | Creating too many Pods, Services, or LoadBalancers. | Subnet IP exhaustion, provider limits, or API quota exhaustion. |
| Network | Opening many connections, retry storms, large data transfers, or network scans. | Saturated bandwidth, NAT, conntrack tables, or proxies. |
| API server / control plane | Creating excessive objects, watches, or continuous API requests. | Higher API latency, slow controllers, delayed rollouts and scheduling. |
| Shared services | Opening too many database connections or overloading external APIs. | Saturated databases, brokers, or SaaS services causing multi-app failures. |

A dedicated namespace does not isolate CPU, memory, disk, network, or nodes on its own. If teams share node pools, CNI, CSI, ingress, DNS, and databases, they can still impact each other. Identify which resource layer requires limits and which mechanism actually controls that layer.

## Establishing Tenancy Boundaries with Namespaces

Namespaces scope names for most Kubernetes objects and serve as the standard unit for permissions, quotas, and policies. A common pattern is assigning namespaces by team, environment, or workload boundary.

Example:

```text
cluster-production
├── team-orders
│   ├── orders-api
│   └── orders-worker
├── team-catalog
│   ├── catalog-api
│   └── catalog-indexer
└── team-platform
    ├── ingress-system
    └── observability
```

Namespaces help operations teams apply ResourceQuota, LimitRange, RBAC, NetworkPolicy, and Pod Security labels per team. However, namespaces are not absolute security boundaries: cluster-wide privileges can span multiple namespaces; Pods can communicate over the network without appropriate NetworkPolicies; and nodes, kernels, CNI, and the control plane remain shared infrastructure.

When choosing namespace boundaries, consider:

- Which team owns the workload and is accountable for costs and SLOs?
- Do workloads need to share Secrets, ServiceAccounts, or policies?
- Are separate caps needed on Pods, PVCs, Services, and resources?
- Is separation required between production and non-production environments?
- Do workloads share the same trust level and node access requirements?
- If a team experiences an incident, how tightly should the blast radius be contained?

Do not put all teams into a single namespace merely for convenience. Conversely, creating excessive namespaces for tiny components complicates policies and operations. Choose boundaries around ownership, trust levels, and deployment lifecycles.

## ResourceQuota: Capping Resources per Namespace

ResourceQuota limits total requested resources or object counts inside a namespace. The API server checks quotas when creating or updating relevant objects. If an operation exceeds quota, the request is rejected and Kubernetes returns a quota exceeded error.

Common quota types:

- Total CPU and memory requests/limits.
- Total ephemeral-storage requests/limits.
- Total requested storage capacity and PersistentVolumeClaim counts.
- Counts of Pods, Services, Secrets, ConfigMaps, Jobs, or other objects.
- Counts of LoadBalancer or NodePort Services.
- Extended resources such as GPUs if supported by the cluster and resource name.

### Example ResourceQuota for a Team

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-orders-quota
  namespace: team-orders
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 64Gi
    limits.cpu: "40"
    limits.memory: 96Gi
    requests.ephemeral-storage: 50Gi
    limits.ephemeral-storage: 100Gi
    requests.storage: 500Gi
    persistentvolumeclaims: "20"
    pods: "100"
    services: "30"
    services.loadbalancers: "2"
    count/secrets: "100"
    count/configmaps: "100"
```

This quota caps declared requests/limits and object counts in the `team-orders` namespace. These numbers are illustrative; base them on cluster capacity, priority, and actual team needs. `requests.storage` caps total requested PVC capacity; it does not mean the storage backend has pre-reserved that exact physical capacity.

When a quota includes `requests.cpu`, `requests.memory`, `limits.cpu`, or `limits.memory`, Pods must declare the corresponding fields or receive defaults from a LimitRange. Otherwise, Pod creation may be rejected because the quota cannot compute usage. Consequently, ResourceQuota is typically deployed alongside LimitRange.

### Quotas by StorageClass

If the cluster offers multiple storage tiers, PVCs can be capped per StorageClass using storage-class-prefixed quota keys:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-orders-storage-quota
  namespace: team-orders
spec:
  hard:
    fast.storageclass.storage.k8s.io/requests.storage: 200Gi
    fast.storageclass.storage.k8s.io/persistentvolumeclaims: "10"
    archive.storageclass.storage.k8s.io/requests.storage: 1Ti
```

The names `fast` and `archive` must match existing StorageClasses. Quotas limit a namespace's requests per storage tier; they do not replace quotas or capacity policies on the backend storage provider.

### Object Count Quotas

A team might use little CPU yet create excessive objects that burden the control plane or cloud services. You can limit counts of Pods, PVCs, Services, LoadBalancers, Secrets, ConfigMaps, Jobs, and other quota-supported objects.

For example, `services.loadbalancers: "2"` caps LoadBalancer Services in the namespace. This helps when each LoadBalancer provisions cloud resources or incurs direct costs. Check the list of quota-supported resources for your Kubernetes version.

### ResourceQuota Is Not a Reservation

A quota is an upper bound within a namespace, not a guarantee that the namespace will receive that capacity. If three namespaces each hold a 20 CPU quota while the cluster has only 30 allocatable CPUs remaining, all three may pass admission for 60 CPUs combined; some Pods will stay `Pending` because the scheduler cannot find suitable nodes.

Therefore, distinguish:

- **Quota:** maximum resources a namespace is allowed to request.
- **Request:** resources the scheduler uses to evaluate Pod placement.
- **Capacity/allocatable:** node resources available to schedule onto Pods.
- **Reservation/guarantee:** a dedicated mechanism or architecture reserving capacity for a workload or team; ResourceQuota alone provides no such guarantee.

If a team requires guaranteed minimum capacity, combine quotas with dedicated node pools, reservations/overprovisioning, priorities, and capacity planning. Also avoid setting total allocated quotas far above cluster capacity when teams can scale concurrently.

## LimitRange: Setting Defaults and Bounds per Container or PVC

ResourceQuota governs namespace totals. LimitRange governs individual objects or containers by setting defaults, minimums, and maximums. It prevents a Pod from declaring unreasonably low requests or excessively high limits relative to team policy.

Example:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: team-orders-container-limits
  namespace: team-orders
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
        ephemeral-storage: 256Mi
      default:
        cpu: "1"
        memory: 1Gi
        ephemeral-storage: 2Gi
      min:
        cpu: 50m
        memory: 64Mi
      max:
        cpu: "4"
        memory: 8Gi
    - type: PersistentVolumeClaim
      min:
        storage: 1Gi
      max:
        storage: 200Gi
```

In this example, containers omitting requests/limits receive the default values. A container requesting CPU or memory below `min` or above `max` is rejected. PVCs smaller than 1Gi or larger than 200Gi are also rejected in this namespace.

LimitRange does not set an overall namespace quota. A team can still create many Pods—each within individual bounds—until ResourceQuota is hit. Thus, the two mechanisms complement each other.

Default values must suit the workload mix inside the namespace. If one namespace mixes tiny APIs, large batch jobs, and databases, one shared set of defaults may not fit. Consider separating namespaces by workload class or requiring explicit resource declarations while using LimitRange for min/max bounds and safe fallbacks.

## Requests, Limits, and QoS: Controlling CPU/Memory Contention

Kubernetes uses requests and limits for scheduling, capping, and handling resource pressure:

- **CPU request:** CPU amount counted by the scheduler when placing Pods; CPU shares are apportioned proportionally to requests under node contention.
- **CPU limit:** maximum CPU a container can use under runtime/kernel quota enforcement; containers may be throttled above this cap.
- **Memory request:** memory amount used by the scheduler to place Pods; not necessarily maximum consumption.
- **Memory limit:** cgroup memory threshold; containers may be OOM killed if exceeded.

Example:

```yaml
resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: "2"
    memory: 1Gi
```

The container is accounted at 0.5 CPU and 512Mi memory by the scheduler, yet when node capacity is available it can burst up to 2 CPUs and 1Gi memory. Setting CPU limits too low can trigger throttling and raise latency. Setting memory requests too low lets the scheduler pack too many Pods onto nodes; setting memory limits too low can trigger OOM kills.

### QoS Classes

Kubernetes classifies Pods as Guaranteed, Burstable, or BestEffort based on container requests/limits:

| QoS Class | General Condition | Characteristics |
|---|---|---|
| Guaranteed | Every container has CPU and memory requests/limits, and request equals limit for each respective resource. | Higher eviction protection under certain node pressure conditions; less burst flexibility. |
| Burstable | Pod has at least one request/limit but does not satisfy Guaranteed. | Can burst above requests if capacity exists; behavior under pressure depends on actual usage and node config. |
| BestEffort | No container declares CPU or memory requests/limits. | No resource requests; easily impacted under node pressure. |

Do not configure every workload as Guaranteed solely to avoid eviction. That reduces resource sharing and makes Pod placement harder for the scheduler. Choose requests/limits based on workload behavior and SLOs.

## Controlling Ephemeral Storage and Logs

Local node disk is used for writable container layers, container logs, and `emptyDir` volumes. If a Pod writes unbounded logs or temporary files, the node can enter `DiskPressure`, impacting other Pods and kubelet.

You can declare ephemeral-storage requests/limits:

```yaml
resources:
  requests:
    ephemeral-storage: 1Gi
  limits:
    ephemeral-storage: 4Gi
```

ResourceQuota can limit total `requests.ephemeral-storage` and `limits.ephemeral-storage` per namespace. Kubelet may evict Pods exceeding limits or when node disk space runs low according to eviction policies. Measurement and enforcement depend on node/filesystem configuration; check container logs, writable layers, and `emptyDir`.

Setting `emptyDir.sizeLimit` caps temporary volume size:

```yaml
volumes:
  - name: work
    emptyDir:
      sizeLimit: 2Gi
```

`sizeLimit` does not replace ephemeral-storage requests/limits and does not guarantee nodes always have free disk space. Combine it with log rotation, retention, quotas, and disk usage alerts.

## Scheduling and Separating Node Pools for Different Trust Levels

Quotas and requests cap demand, but do not prevent teams from contending on the same nodes. For workloads needing stronger isolation, use dedicated node pools and scheduling constraints:

- Node labels and `nodeSelector`/`nodeAffinity` to target pools.
- Taints to keep unsuitable workloads off dedicated nodes.
- Tolerations granted only to Pods permitted on the pool.
- Pod topology spread/anti-affinity to distribute replicas.
- PriorityClasses for critical workloads under shared policies.

Example dedicated batch node pool:

```bash
kubectl label node worker-batch-01 workload-pool=batch
kubectl taint node worker-batch-01 dedicated=batch:NoSchedule
```

Batch Pods allowed on that node pool:

```yaml
spec:
  nodeSelector:
    workload-pool: batch
  tolerations:
    - key: dedicated
      operator: Equal
      value: batch
      effect: NoSchedule
```

Tolerations do not force Pods onto batch nodes; `nodeSelector` restricts placement to matching labeled nodes. Conversely, `nodeSelector` does not bypass taints. Both are needed to dedicate a node pool to approved workloads.

Dedicated node pools reduce noisy neighbors between teams, but fragment capacity. Idle capacity in one pool does not automatically help Pods in another pool if affinity/taints prevent migration. Choose isolation granularity based on isolation needs, efficiency, cost, and autoscaling behavior.

### PriorityClass and Preemption

PriorityClass assigns priority to Pods. When the scheduler cannot fit a high-priority Pod, preemption can evict lower-priority Pods to free resources if doing so allows the new Pod to be scheduled.

Example:

```yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: platform-critical
value: 100000
globalDefault: false
description: "Reserved for approved essential platform workloads"
```

Pod reference:

```yaml
spec:
  priorityClassName: platform-critical
```

PriorityClass is a cluster-scoped resource. Do not allow every team to create or use arbitrary high priorities; one team could preempt another's Pods and cause outages. Use RBAC/admission policies to restrict allowed classes. `preemptionPolicy: Never` lets high-priority Pods wait in the scheduling queue without preempting running Pods.

Preemption does not create extra resources and cannot schedule a Pod if nodes still fail affinity, taint, volume, or resource request requirements. PDBs may be considered by the scheduler when selecting victims, but should not be treated as an absolute guarantee against preemption in all cases.

## Limiting Blast Radius with NetworkPolicy

ResourceQuota does not cap network traffic. NetworkPolicy controls which Pods can communicate with which Pods at L3/L4 if the CNI enforces policies. In multi-team clusters, you can default-deny ingress/egress and explicitly open required flows.

Example default-deny ingress and egress in a namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: team-orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This policy selects all Pods in the namespace and blocks ingress/egress under the NetworkPolicy model when enforced by the CNI. Afterward, add rules for DNS, internal Services, telemetry, and approved dependencies; omitting DNS can prevent applications from resolving names.

Example allowing team-orders Pods to reach DNS on UDP/TCP 53:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: team-orders
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

DNS Pod labels vary across distributions; verify actual labels in your cluster. If the cluster uses NodeLocal DNSCache or another DNS endpoint, rules must reflect the actual DNS path.

NetworkPolicy has additive semantics: allow rules from all applicable policies are combined. An allow policy does not override a deny policy by precedence because standard NetworkPolicy lacks ordered firewall rule priority. Design a cohesive policy set and verify CNI enforcement.

NetworkPolicy is not a bandwidth limiter or request rate limiter. To prevent a team from exhausting network/NAT/API quotas, you may need egress gateways, service mesh rate limits, CNI bandwidth controls, proxy quotas, or limits on destination services.

## RBAC: Limiting Each Team's Permissions

A team should manage objects only within its own namespace except for approved operations. Roles and RoleBindings scope permissions to namespaces; ClusterRoles/ClusterRoleBindings are broader and must be centrally governed.

Example Role allowing developers to manage Deployments, Pods, and Services in a namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: team-developer
  namespace: team-orders
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
```

Bind the Role to user groups or ServiceAccounts via RoleBinding. Do not grant broad `get/list/watch` Secret permissions unnecessarily; do not grant typical developers permission to create ClusterRoles, modify Namespaces, alter ResourceQuotas, or delete NetworkPolicies.

RBAC does not limit runtime resource consumption. It prevents users from modifying out-of-scope objects, while ResourceQuota/LimitRange control how many resources those objects may request. Both are required so a team cannot simultaneously over-consume resources and raise its own limits.

## Pod Security Admission and Restricting Node-Level Privileges

In shared clusters, Pods running privileged or mounting host filesystems can impact nodes and other workloads. Pod Security Admission (PSA) enforces `privileged`, `baseline`, and `restricted` levels per namespace.

Example labeling a namespace for the restricted level:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-orders
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

The restricted level enforces stricter Pod configurations—such as non-root execution, disallowing privilege escalation, and restricting capabilities and volume types under Pod Security Standards. Test your Kubernetes version and existing workloads before enabling enforce; use audit/warn first to catch violations prior to blocking.

PSA does not limit CPU/memory, replace NetworkPolicy, or protect against every kernel/runtime vulnerability. Workloads requiring host access—such as CNI/CSI plugins or node agents—should live in dedicated namespaces with restricted ownership and controlled exception policies.

## Controlling Quotas on Shared Services Outside the Namespace

A team can stay within its CPU/memory quota yet still overwhelm a shared database, broker, or API. ResourceQuota has no visibility into how many database connections a Pod opens or how many requests it sends to an external SaaS.

Additional safeguards:

- Cap connection pools per Pod and compute total connections across maximum replicas.
- Enforce per-team or per-tenant rate limits and concurrency limits at gateways or service meshes.
- Configure separate quotas and credentials per team on databases, brokers, or providers.
- Use bounded queues, backpressure, and dead-letter policies.
- Apply timeouts, retry budgets, exponential backoff, and jitter to prevent retry storms.
- Separate worker/batch workloads from latency-sensitive APIs where needed.
- Monitor provider quotas, NAT connections, database connections, and broker partitions.

For example, if each Pod opens up to 30 database connections and HPA can scale to 20 replicas, that workload can generate up to 600 connections. If the database allows only 500 connections across the entire application, pool sizes or max replicas must be bounded to avoid impacting other clients. Calculations must include rolling updates, surge Pods, workers, and administrative connections.

## Coordinating HPA with Quotas and Capacity

HPA scales replicas based on CPU, memory, or custom metrics. If a namespace has exhausted ResourceQuota, the ReplicaSet cannot create new Pods even when HPA requests a scale-up. If quota remains but the cluster lacks matching nodes, Pods remain `Pending`.

When designing HPA:

- Ensure quotas accommodate `maxReplicas` plus temporary surge Pods during rollouts if required.
- Multiply per-Pod requests by maximum replicas.
- Include sidecars, init containers, and Pod overhead per scheduler accounting rules.
- Reserve headroom for surges, Jobs, and platform workloads.
- Monitor HPA conditions, ReplicaSet events, quota usage, and scheduler events.
- Never set `maxReplicas` higher than downstream databases, brokers, or APIs can handle.

For instance, a workload requesting 500m CPU and 512Mi memory with HPA max 20 replicas requires roughly 10 CPU requests and 10Gi memory requests across 20 Pods, excluding sidecars, init containers, DaemonSets, and Pod overhead. Both namespace quota and allocatable capacity on eligible nodes must be sufficient.

If HPA fails to scale, inspect in order: HPA metrics and desired replicas; ResourceQuota; ReplicaSet events; Pod Pending reasons; node pool/autoscaler; and downstream dependencies. Do not immediately raise quotas or node counts if the root cause is a bad metric or an overloaded downstream dependency.

## Fairness Policies and Team Budget Allocation

Kubernetes ResourceQuota provides per-namespace hard limits, not a complete cross-team fair-share model. One namespace with a large quota may sit mostly idle while another needs capacity; quotas do not automatically lend unused capacity to other teams or guarantee every team receives a fixed share of CPU.

A governance model can combine:

1. **Base allocation:** minimum request budgets agreed upon from service levels and demand.
2. **Burst allowance:** extra headroom allowing teams to handle spikes while cluster capacity remains.
3. **Hard ceiling:** ResourceQuota blocking requests above maximum approved budgets.
4. **Node pools or reservations:** capacity reserved for workloads with dedicated SLOs or trust boundaries.
5. **Priority policies:** protecting platform and essential workloads during capacity shortages.
6. **Usage reporting:** measuring requests, actual usage, peaks, idle capacity, and costs per team/namespace.
7. **Review cycles:** adjusting budgets based on utilization and growth plans.

Do not confuse quotas with fair scheduling. The default scheduler places individual Pods onto suitable nodes; it does not automatically allocate proportional CPU shares across namespaces. If queue fairness or weighted sharing at the workload level is needed, use additional mechanisms such as scheduler plugins, batch schedulers, or dedicated workload management platforms.

## Designing Policies by Trust Level and Workload Class

Not every team requires the same level of isolation. Workloads can be categorized as follows:

| Workload Class | Suggested Management | Rationale |
|---|---|---|
| Production API | Dedicated namespace, quota/LimitRange, NetworkPolicy, PSA restricted, approved priorities. | Protects latency and limits blast radius. |
| Batch/analytics | Dedicated quota, batch node pool, concurrency limits, lower priority than APIs. | Batch jobs can consume heavy CPU/memory for extended periods. |
| Platform agents | Platform namespace, strict RBAC/priority, node selectors/tolerations. | Essential cluster components carrying elevated node privileges. |
| Development/test | Small quotas, TTL/cleanup, limits on LoadBalancers and expensive storage classes. | Prevents test resources from lingering or growing unbounded. |
| Untrusted workloads | Dedicated node pools or separate clusters if threat model demands, strict PSA/NetworkPolicy. | Namespaces are not strong security boundaries against high-risk workloads. |

If untrusted workloads require stronger kernel, runtime, or data isolation, consider sandboxed runtimes, dedicated nodes, or separate clusters. Namespaces and NetworkPolicies do not replace hardware or cluster boundaries when the threat model demands them.

## Example Policy Set for a Team

A team namespace typically needs multiple policies together. The sample below illustrates the structure and must be adapted to your actual cluster and workloads:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-catalog
  labels:
    owner: team-catalog
    environment: production
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-catalog-quota
  namespace: team-catalog
spec:
  hard:
    requests.cpu: "12"
    requests.memory: 48Gi
    limits.cpu: "24"
    limits.memory: 72Gi
    requests.storage: 300Gi
    persistentvolumeclaims: "12"
    pods: "60"
    services.loadbalancers: "1"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: team-catalog-defaults
  namespace: team-catalog
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: "1"
        memory: 1Gi
      min:
        cpu: 50m
        memory: 64Mi
      max:
        cpu: "4"
        memory: 8Gi
```

This template covers only part of resource and security governance. Pair it with NetworkPolicy, RBAC, node scheduling, storage class quotas, and appropriate admission policies. Quota values must be derived from real capacity rather than copied verbatim across every namespace.

## Rolling Out Policies Without Disrupting Workloads

Applying overly strict quotas or policies immediately can break subsequent deployments. Roll them out in stages:

1. Inventory existing workloads, requests/limits, PVCs, Services, and objects per namespace.
2. Measure usage and peaks over a representative window; account for batch runs and rollout surges.
3. Agree on owners, base allocations, burst allowances, and hard ceilings with each team.
4. Apply LimitRanges and initial quotas at suitable levels; verify existing objects and ability to create new Pods.
5. Enable audit/warn modes for Pod Security and NetworkPolicy before enforcing if migration is needed.
6. Verify HPA maxReplicas, Deployment maxSurge, Job parallelism, and PVC expansion.
7. Run controlled over-quota workload tests to confirm the API server rejects them properly.
8. Confirm valid workloads still schedule and receive traffic.
9. Monitor quota usage, Pending Pods, evictions, throttling, and admission errors.
10. Tune based on data and record exceptions with owner, justification, and expiration date.

Do not lower quotas below active usage without a remediation plan. New quotas can block new objects or updates that increase usage; existing objects are not necessarily deleted immediately simply because a quota was lowered. Verify exact admission and controller behavior on your cluster version.

## Observability and Cost Allocation per Team

Preventing resource exhaustion requires measuring both declared requests and actual usage. These two metrics answer different questions:

- Requests show how much capacity the scheduler accounted for Pods.
- Usage shows how much workloads are actually consuming at measurement time.
- Limits show the declared ceiling per container.
- Quota usage shows how much namespace budget remains under hard limits.

Signals to monitor:

| Metric / Event | Meaning |
|---|---|
| CPU/memory requests per namespace | Requested capacity accounted by the scheduler. |
| CPU/memory usage and throttling | Actual utilization and signs of overly tight CPU limits. |
| OOMKilled and Pod evictions | Memory/disk pressure or misconfigured limits. |
| ResourceQuota used/hard | Remaining budget per resource type. |
| Pod Pending and FailedScheduling | Capacity shortage or unsatisfied scheduling constraints. |
| PVC usage and storage capacity | Storage consumption and exhaustion risk. |
| Network throughput, conntrack, NAT connections | Pressure on shared network paths. |
| API request rate and object counts | Load imposed on the control plane. |
| Database connections, queue depth, provider 429s | Contention on shared downstream dependencies. |

Attach owner/team/environment labels to namespaces and workloads to aggregate usage. Avoid arbitrary high-cardinality labels as metric labels. Chargeback/showback reports should distinguish requested capacity, actual usage, idle node cost, and shared service costs.

## Diagnosing When One Team Affects Another

When an application slows down after another team deploys, do not jump to blaming the other team for "hogging resources." Identify which resource or dependency is saturated and correlate changes over time.

Basic commands:

```bash
# Check namespace quotas and usage
kubectl get resourcequota -n team-orders
kubectl describe resourcequota team-orders-quota -n team-orders

# Check LimitRange
kubectl describe limitrange -n team-orders

# Check Pods and node placement
kubectl get pods -n team-orders -o wide

# Check workload requests/limits
kubectl describe pod <pod-name> -n team-orders

# Check resource usage if Metrics Server is available
kubectl top pods -n team-orders
kubectl top nodes

# Check PDBs and NetworkPolicies in namespace
kubectl get pdb,networkpolicy -n team-orders

# Check namespace events
kubectl get events -n team-orders --sort-by=.metadata.creationTimestamp
```

Common symptoms and initial checks:

| Symptom | First Checks |
|---|---|
| New Pod rejected on creation | ResourceQuota, LimitRange, admission policies, and API errors. |
| Pod `Pending` with `Insufficient cpu/memory` | Requests, allocatable, node pools, taints/affinity, and capacity. |
| Pod `OOMKilled` | Memory usage, memory limits, requests, node pressure, and leaks. |
| High CPU throttling | CPU limits, usage, latency, and headroom to raise requests/limits. |
| PVC fails to create | Storage quota, StorageClass, provider quotas, and capacity. |
| Service unreachable | NetworkPolicy, DNS, CNI, endpoints, and egress rules. |
| Database slow despite low Pod CPU | Connection pools, queries, DB saturation, network latency, and per-team quotas. |
| Node `DiskPressure` | Container logs, writable layers, `emptyDir`, image caches, and ephemeral storage. |

`kubectl top` requires Metrics Server or a compatible metrics source and provides only a current snapshot. Investigating peaks or cross-team correlations requires a historical metrics system.

## Noisy Neighbor Incident Runbook

When one team disrupts other workloads:

1. Identify the saturated node, namespace, workload, or shared dependency.
2. Compare usage, requests, limits, quotas, and replica counts before and after the incident onset.
3. Check recent rollouts, HPA activity, Jobs/CronJobs, retry storms, memory leaks, and log growth.
4. Determine whether the impact lies in CPU, memory, disk, storage, network, API server, or an external dependency.
5. Apply temporary limits per runbook: lower concurrency/parallelism, pause batch jobs, cap replicas, or rate limit.
6. If necessary, adjust ResourceQuota/LimitRange or move workloads to appropriate node pools through the approval process.
7. Protect critical workloads using pre-defined priority/capacity policies; avoid ad-hoc priority boosts mid-incident.
8. Verify affected workloads recover latency/error rates and Pods are no longer Pending or evicted.
9. Document root cause, owner, resource levels, and preventive actions.
10. Update quotas, alerts, and team budgets once full data is reviewed.

Do not simply add nodes if the bottleneck is database quotas, NAT, API rate limits, or an unbounded retry loop. Adding nodes can allow more replicas to scale up and worsen downstream load. Identify the bottleneck before scaling.

## Common Mistakes

- Assuming namespaces automatically isolate CPU, memory, disk, and networking.
- Treating ResourceQuota as pre-reserved capacity for a namespace.
- Setting aggregate quotas without LimitRange, leaving individual containers misconfigured.
- Setting requests artificially low to pack more Pods onto nodes, causing contention.
- Setting CPU limits too low and increasing latency via throttling.
- Leaving ephemeral storage and logs uncapped, causing DiskPressure.
- Letting all teams pick high PriorityClasses and preempt other workloads.
- Using dedicated node pools without accounting for capacity fragmentation and autoscaling.
- Enabling default-deny NetworkPolicy while forgetting DNS or mandatory dependencies.
- Treating NetworkPolicy as a rate limiter or bandwidth quota.
- Limiting only Kubernetes resources while ignoring database, broker, NAT, and SaaS quotas.
- Setting HPA maxReplicas higher than namespace quota or downstream capacity.
- Lowering quotas below active usage without a transition plan.
- Omitting owner/team labels and historical usage measurement.

## Key Takeaways

In a multi-team cluster, Namespaces create administrative boundaries; ResourceQuota caps aggregate resources and object counts; LimitRange sets per-container or per-PVC defaults and min/max bounds; requests/limits govern scheduling and consumption; PriorityClasses, taints/affinity, and node pools control priority and placement. NetworkPolicy, RBAC, and Pod Security Admission reduce cross-team risk over networking, API privileges, and node access.

No single mechanism guarantees fairness or absolute isolation. ResourceQuota is not a reservation, NetworkPolicy does not cap bandwidth, PDBs do not govern every scale-down scenario, and namespaces do not replace cluster boundaries for untrusted workloads. Allocate budgets based on capacity, control bursts, cap shared external services, measure usage by owner, and maintain a noisy neighbor runbook. Sound policies protect critical workloads while allowing teams to use remaining capacity in a controlled way.
