# ResourceQuota: Limiting Total Resources and Object Counts in a Namespace

A Kubernetes cluster typically serves multiple applications, development teams, and environments simultaneously. Without limits, one team could accidentally create hundreds of Pods, request excessive CPU/memory, claim huge PVCs, or generate thousands of Secrets/ConfigMaps. Such events can exhaust infrastructure capacity, drive up costs, or prevent other teams from deploying workloads.

**`ResourceQuota`** is a **namespaced** resource that lets administrators cap the **aggregate declared/consumed resources under quota rules** and the **number of certain API object types** within a namespace. Rather than limiting only a single Pod, it checks the cumulative total of Pods, PVCs, or objects belonging to that namespace. If a request to create or update an object would exceed the limit, **admission can reject the request** before the change is persisted to the API.

For example, namespace `team-orders` has quota `requests.cpu: "2"`. Three Pods currently account for 1.8 cores of CPU requests. A new Pod requesting 500m CPU would raise the total to 2.3 cores, exceeding the 2-core cap, so Pod creation can be rejected. This **does not mean nodes are actually using 1.8 CPU cores**, nor does it guarantee the namespace has 2 physical CPU cores available to run all Pods.

This lesson belongs to the **Isolation and Quotas** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The module's goal is to master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and to practice deploying, updating, monitoring, and troubleshooting workloads following the principles of **desired state and safe operations**. Accordingly, this lesson connects quotas with Pod creation from Deployments/Jobs, HPA, PersistentVolumeClaims, admission, authorization, and system resilience.

**After this lesson, you will be able to:**

- Explain `ResourceQuota.spec.hard`, `status.hard`, and `status.used`, and understand how quotas are tracked per namespace.
- Distinguish quotas for **CPU, memory, and ephemeral-storage requests/limits**, **storage/PVC** quotas, and **object-count** quotas.
- Understand key distinctions between `pods` and `count/pods`, between `requests.storage` and actual stored data size, and between quotas and available node capacity.
- Read and design ResourceQuota manifests aligned with environment needs while avoiding mistakes with CPU `m`, memory `Mi/Gi`, and object counts.
- Understand the roles of `LimitRange`, default requests/limits, `ResourceQuota` scopes, and `scopeSelector`.
- Explain why a Deployment can exist while new Pods fail with `FailedCreate` when quota is exhausted, and how HPA/Job/CronJob/PVC can hit similar situations.
- Practice in a sandbox namespace: inspect `used/hard`, create a small Deployment, and test requests exceeding CPU quota and object-count quota using **server-side dry-run**.
- Diagnose quota errors without arbitrarily raising `hard`, deleting others' data, or confusing quota errors with scheduler, RBAC, or LimitRange errors.

## 1. What Problem Does ResourceQuota Solve?

Kubernetes uses multiple layers to control workloads:

```mermaid
flowchart TD
    DEV["Developer / GitOps / controller"] --> API["Kubernetes API server"]
    API --> AUTH["Authentication + RBAC authorization"]
    AUTH --> MUT["Mutation/defaulting, e.g. LimitRange"]
    MUT --> QUOTA{"ResourceQuota admission"}
    QUOTA -- "Exceeds quota" --> REJECT["Reject applicable CREATE / UPDATE"]
    QUOTA -- "Within quota" --> STORE["Persist object / desired change"]
    STORE --> CTRL["Deployment / StatefulSet / Job controllers"]
    CTRL --> POD["Create and manage Pods"]
    POD --> SCHED["Scheduler finds node with sufficient requests"]
    SCHED --> KUBE["Kubelet enforces cgroups, runtime, volumes"]
```

This diagram is conceptual: admission plugins, validation, and controllers have specific ordering details depending on request type and version. The key takeaway is that **quotas govern eligible API requests**, while the scheduler and kubelet handle Pod placement and execution afterward.

### 1.1. The Core Idea Is a *Shared Namespace Budget*

Suppose three applications share one namespace:

| Workload | Pod Count | CPU Request per Pod | Total CPU Request |
| --- | ---: | ---: | ---: |
| `orders-api` | 3 | 200m | 600m |
| `orders-worker` | 2 | 300m | 600m |
| running `orders-cron` | 1 | 100m | 100m |
| **Total** | **6** | — | **1,300m** |

If the quota is `requests.cpu: "1500m"`, the namespace has roughly **200m of CPU request budget** remaining in this example, before considering other Pods or quota scopes. No application gets a fixed slice of the budget just because of its Deployment name; this quota applies to the **aggregate resources in the namespace**.

### 1.2. ResourceQuota Is Not a CPU Scheduler

**Quota** evaluates total declared requests/limits and resources/objects counted under admission rules.

**The Scheduler** determines which node can host a Pod based on requests, node allocatable capacity, taints/affinity/topology, and related constraints.

**The Kubelet/container runtime** enforces limits and tracks runtime usage.

```text
Quota remaining:        Pod creation may be allowed
Node lacks capacity:    Pod remains Pending/Unschedulable
Node has ample CPU:     Pod still rejected if namespace exceeds quota
Low actual CPU usage:   Does not automatically increase requests.cpu quota
```

Consequence: **quotas do not guarantee cluster capacity**, do not reserve dedicated nodes for a tenant, and do not automatically allocate physical CPU across namespaces.

### 1.3. ResourceQuota Is Not an Isolation Tool for Every Layer

| Concern | Primary Tool |
| --- | --- |
| Total CPU/memory requests/limits of a namespace | ResourceQuota |
| Number of Pods/PVCs/Services/Secrets/Deployments in a namespace | ResourceQuota by supported resource |
| Min/max/default resources per container/Pod | LimitRange and corresponding admission |
| Authorization for who can create/edit/delete objects | RBAC/authorization |
| Whether Pods can use privileged, hostPath, or host namespaces | Pod Security Admission and validating policies |
| Which Pods can connect over the network to where | NetworkPolicy/CNI and egress controls |
| Which node a Pod runs on | Scheduler, node labels, taints/tolerations, affinity |
| Actual CPU/memory caps at runtime | Cgroups/kubelet/container runtime |
| SLO, backlog, metric-based replicas | HPA and application behavior |
| API request traffic fairness | API Priority and Fairness, not ResourceQuota |

**A namespace with a ResourceQuota is not yet a complete security sandbox.** Apply the other layers according to your multi-tenant model.

## 2. `ResourceQuota` Structure and Key Fields

A readable manifest:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-orders
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    requests.ephemeral-storage: 10Gi
    limits.ephemeral-storage: 20Gi
    requests.storage: 50Gi
    persistentvolumeclaims: "10"
    pods: "20"
    count/deployments.apps: "8"
    count/configmaps: "30"
    count/secrets: "20"
```

This is a **design example**, not parameters to apply to every team. These are hypothetical budget values and do not reflect real cluster capacity.

### 2.1. `spec.hard` Is the Declared Maximum Budget

`spec.hard` is a `resourceName: quantity` map. Different resource groups use different units:

- `requests.cpu`, `limits.cpu`: CPU cores; millicores like `500m` can be used.
- `requests.memory`, `limits.memory`: bytes, commonly `Mi`/`Gi`.
- `requests.ephemeral-storage`, `limits.ephemeral-storage`: temporary storage bytes under the resource model.
- `requests.storage`: total capacity **requested by matching PVCs**.
- `pods`, `count/deployments.apps`, `count/secrets`: integer counts of objects/Pods within quota scope.

CPU `"2"` means **2 CPU cores** in Kubernetes units; `"2000m"` is equivalent. `4Gi` differs from `4G`: binary suffix `Gi = 2^30 bytes`, decimal suffix `G = 10^9 bytes`.

### 2.2. `status.hard` and `status.used`

After a ResourceQuota is processed, the API server/controller reports status:

```yaml
# Illustrative status example, NOT output from a checked cluster.
status:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    pods: "20"
  used:
    requests.cpu: 1300m
    requests.memory: 1792Mi
    pods: "6"
```

Meaning:

| Field | Answers |
| --- | --- |
| `spec.hard` | What limits did the administrator request? |
| `status.hard` | What limits are currently reported by the quota status? |
| `status.used` | How much of the budget is currently counted against the quota? |
| `hard - used` | Remaining budget **by resource and observed state**; does not guarantee sufficient nodes |

For `requests.cpu` in this example: `2000m - 1300m = 700m`. A Pod needing `800m` can exceed the quota even if nodes have capacity. A Pod needing `500m` can pass quota yet remain Pending in scheduling.

### 2.3. Do Not Edit `status.used` Manually

`status` is managed by Kubernetes. If values do not match expectations, inspect existing objects, non-terminated Pods, PVCs, admission updates, and controller status.

**Do not patch `status.used` to “free resources.”** Investigate the cause of lingering usage and update workloads/objects properly; the system will update quota bookkeeping.

### 2.4. One Namespace Can Have Multiple ResourceQuotas

For example, you might have:

- `compute-budget` limiting `requests.cpu` and `requests.memory`.
- `object-budget` limiting `count/secrets` and `count/configmaps`.
- `storage-budget` limiting `requests.storage`/`persistentvolumeclaims`.

These quotas are **evaluated independently across the scopes they cover**—three 2-CPU quotas do not add up to 6 CPU. If multiple quotas constrain the same resource and a request matches all of them, the request must satisfy **each matching limit**.

**Do not create duplicate quotas just to increase capacity**; doing so makes behavior harder to reason about.

## 3. Capping Total CPU and Memory: Requests Differ from Limits

For Pods, Kubernetes distinguishes:

- **`requests`**: resources declared for scheduling and resource-model calculations.
- **`limits`**: runtime caps enforced on the container via cgroups/runtime; CPU may be throttled, and memory may trigger OOM when exceeding the enforced limit.

ResourceQuota can set separate budgets for total **requests** and **limits**.

### 3.1. Example Checking Total `requests.cpu`

Quota:

```yaml
spec:
  hard:
    requests.cpu: "1000m"
    limits.cpu: "2000m"
```

Two running Pods:

| Pod | CPU Request | CPU Limit |
| --- | ---: | ---: |
| A | 300m | 600m |
| B | 400m | 800m |
| **Total used** | **700m** | **1,400m** |

A Pod C declaring `requests.cpu: 400m` and `limits.cpu: 700m` raises totals to:

```text
requests.cpu: 700m + 400m = 1100m > 1000m
limits.cpu:  1400m + 700m = 2100m > 2000m
```

Pod C's request can be rejected for **exceeding both hard limits** before the scheduler ever evaluates which node fits.

### 3.2. Actual CPU Usage Does Not Free Request Quota

Even if Pod A is currently using only 5m of actual CPU, Pod A's `requests.cpu` is still counted in quota by its **declared request**. Kubernetes does not drop `status.used.requests.cpu` to 5m because a Pod is idle.

This is intentional: quota sets a **committed/declared budget**, preventing tenants from declaring unbounded requests while banking on “actual CPU is low right now.”

To right-size requests, use actual CPU metrics and multi-day usage graphs; changing requests requires testing and performance review, not blind reductions to slip past quota.

### 3.3. Memory Quota Does Not Guarantee OOM Prevention

A quota:

```yaml
hard:
  requests.memory: 2Gi
  limits.memory: 4Gi
```

limits the aggregate requests and limits of Pods matching the quota. It **does not** guarantee apps within the memory budget will never OOM, because runtime memory pressure, per-container memory limits, kernel/eviction behavior, and app behavior still apply.

At the same time, setting requests far below actual needs may **pass quota** yet allow the scheduler to pack nodes tightly, increasing eviction and latency risk under node pressure.

### 3.4. Why Can Missing Requests/Limits Be Rejected?

If a namespace sets quotas for `requests.cpu`/`limits.cpu` or memory and a Pod omits the corresponding fields, ResourceQuota admission generally requires the **tracked resource fields to be specified** so it can account for the budget.

For example, a Pod with:

```yaml
resources: {}
```

may fail admission in a namespace capping CPU/memory. In some cases, a **`LimitRange` configured with default requests/limits** supplies appropriate values before quota is evaluated.

Therefore, when you encounter an error like “must specify requests.cpu / limits.memory,” do not raise the quota hard limit. **Declare proper requests/limits** or deliberately design LimitRange defaults.

### 3.5. `limits` Without `requests`: Watch Defaulting

When Kubernetes applies defaulting, if a container specifies a limit without the corresponding request, the request may be **defaulted to equal the limit** if no other mechanism sets the request.

Example:

```yaml
resources:
  limits:
    cpu: 500m
    memory: 256Mi
```

The Pod may end up counting larger requests than expected if requests are not explicitly set, exhausting `requests.cpu`/`requests.memory` quota rapidly. **Do not assume a missing request counts as 0.**

Declare both requests and limits explicitly based on load measurements and environment policy.

### 3.6. Less Common Fields to Recognize

Depending on cluster capabilities, quotas can also support resource categories such as:

- `requests.ephemeral-storage`, `limits.ephemeral-storage`.
- Huge pages by page size, such as `hugepages-2Mi`.
- Extended resources such as GPUs, often tracked with keys like `requests.nvidia.com/gpu` when advertised by the cluster.

Do not copy GPU or huge-page keys into YAML if the cluster lacks those resources; verify the API, infrastructure, and quota rules of your Kubernetes version first.

## 4. Pod Count Quotas and Object Count Quotas — Not the Same

ResourceQuota also caps the **count** of Pods and objects in a namespace. This helps prevent API object/etcd abuse and curbs resource explosions when a pipeline or controller malfunctions.

### 4.1. `pods` Caps Non-Terminal Pods

```yaml
spec:
  hard:
    pods: "10"
```

Under standard `pods` quota, Kubernetes counts Pods in the namespace that are **not in a terminal phase (non-terminal)**. Pods in `Succeeded` or `Failed` phases are considered terminal and do not continue consuming the `pods` quota under these semantics; Pods in `Pending`, `Running`, or other non-terminal states can still consume quota.

**Pending Pods still consume quota** even though they have not been scheduled or started. This differs from live CPU usage tracking.

### 4.2. `count/pods` Is an Object-Count Quota

```yaml
spec:
  hard:
    count/pods: "15"
```

`count/pods` is an **object-count quota**, distinct from `pods`. It counts matching **Pod API objects**, including terminal Pods that still exist, under the cluster's object-count quota mechanism.

| Type | Primary Unit | Can Existing `Succeeded` Pods Consume It? |
| --- | --- | --- |
| `pods` | Non-terminal Pod | **No**, under `pods` quota semantics |
| `count/pods` | Pod API object | **Yes**, as long as the object has not been deleted |

**Operational takeaway:** a namespace with many completed Jobs whose Pods were never cleaned up may still have `pods` budget left while `count/pods` is full.

### 4.3. Object Counts by API Resource Type

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: objects-budget
  namespace: team-orders
spec:
  hard:
    count/deployments.apps: "10"
    count/statefulsets.apps: "3"
    count/jobs.batch: "20"
    count/cronjobs.batch: "5"
    count/configmaps: "50"
    count/secrets: "30"
    count/services: "20"
    count/persistentvolumeclaims: "10"
```

ResourceQuota can limit many namespaced API object types using keys of the form `count/<resource>[.<group>]` where supported.

**Use the exact plural API resource name.** `count/deployment.apps` (singular) is not equivalent to `count/deployments.apps`. Before using object-count quotas for a CRD, verify that the API server supports count quotas for that resource and check platform rules.

### 4.4. Object Counts Are Not Directly Tied to Container Counts

A Deployment object with `replicas: 15` is still **one Deployment object** in `count/deployments.apps`. Yet it can lead to a ReplicaSet and 15 Pods:

```text
count/deployments.apps: +1
count/replicasets.apps:  +1 or more during rollout
pods:                    +15 non-terminal Pods if created
requests.cpu:            +15 × CPU request per Pod
```

Thus, capping `count/deployments.apps: 3` **does not replace** `pods` or `requests.cpu` quotas. They are independent budgets.

### 4.5. Deleted Objects Held by Finalizers

An object with a `deletionTimestamp` that is held by a finalizer can remain in the API and continue consuming object-count quota until actually removed. When `used` does not drop:

- Check whether the object still exists and inspect its finalizers.
- Verify whether the controller owning the finalizer is running properly.
- Do not strip finalizers arbitrarily if doing so risks leaving orphaned infrastructure, volumes, or cloud resources.

### 4.6. Specialized Service Type Quotas

Kubernetes also supports legacy/specialized Service quotas such as:

```yaml
hard:
  services: "20"
  services.loadbalancers: "2"
  services.nodeports: "4"
```

These quotas help control demand for LoadBalancer/NodePort Services, but they do not guarantee exact costs or external IP counts; provider behavior and provisioning controllers also matter.

## 5. Storage Quotas: PVC Requests Differ from Written Bytes

### 5.1. `requests.storage` Caps Total Requested PVC Capacity

```yaml
spec:
  hard:
    requests.storage: 100Gi
    persistentvolumeclaims: "10"
```

Suppose the namespace currently has:

| PVC | Requested Storage |
| --- | ---: |
| `db-data` | 40Gi |
| `uploads` | 25Gi |
| `reports` | 10Gi |
| **Total quota used** | **75Gi** |

If an application requests a new 30Gi PVC, the total of 105Gi exceeds `requests.storage: 100Gi` and the PVC request can be rejected.

**The quota counts requested capacity**, not actual bytes written to the filesystem. A 40Gi PVC holding only 1Gi of data still normally counts as **40Gi** toward `requests.storage`.

### 5.2. PVC Count Is Also a Budget

`persistentvolumeclaims: "10"` limits PVC count via the legacy quota key; `count/persistentvolumeclaims` is the generic object-count form if supported by the cluster. Avoid configuring both redundantly without a clear operational reason.

A `Pending` PVC is still an object in the namespace with a storage request; do not assume an unbound PVC does not count toward quota.

### 5.3. Limits per StorageClass

A namespace using both fast and economical storage may want separate budgets per StorageClass:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: fast-storage-budget
  namespace: team-orders
spec:
  hard:
    fast-ssd.storageclass.storage.k8s.io/requests.storage: 20Gi
    fast-ssd.storageclass.storage.k8s.io/persistentvolumeclaims: "4"
```

**`fast-ssd` is an illustrative StorageClass name**: replace it with a real StorageClass provided by your platform. Keys like `<storage-class>.storageclass.storage.k8s.io/requests.storage` apply only to that matching class; an unscoped `requests.storage` quota can simultaneously apply to all matching PVCs.

### 5.4. Storage Quota Does Not Mean Storage Is Provisioned

A 5Gi PVC can pass quota yet remain Pending due to:

- Missing StorageClass or no default StorageClass.
- CSI provisioner failure or lack of capacity.
- `WaitForFirstConsumer` binding mode requiring a Pod to be scheduled first.
- Incompatible topology/zone/node affinity.
- CSI controller RBAC/permissions or cloud provider limits.

Conversely, available PV/StorageClass capacity does not allow a namespace to bypass ResourceQuota.

### 5.5. PVC Expansion Also Requires Quota

When increasing a PVC's `spec.resources.requests.storage` from 10Gi to 30Gi, admission evaluates the **requested increase** against the namespace budget. The operation can be rejected if total `requests.storage` exceeds `hard`, even if the StorageClass/CSI supports volume expansion.

Do not lower `requests.storage` in YAML assuming the PVC filesystem will shrink: resize/shrink semantics depend on Kubernetes and the storage driver, and shrinking volumes is not a safe way to free quota.

### 5.6. Ephemeral Storage Is Different from PVC Storage

Pod/container `requests.ephemeral-storage` and `limits.ephemeral-storage` pertain to kubelet-managed local ephemeral storage, such as writable layers, logs, and eligible `emptyDir` volumes. They are **not the same** as PersistentVolumeClaim `requests.storage`.

For applications writing many temporary files:

- Declare appropriate `ephemeral-storage` resources.
- Configure `emptyDir.sizeLimit` when capping a specific volume.
- Monitor node disk pressure and eviction.
- Do not use `hostPath` to evade storage quotas if data requires persistence.

**ResourceQuota does not replace real monitoring of node disk space or backend storage.**

## 6. Quota Admission Mechanism: Which Requests Are Checked?

ResourceQuota is integrated into the API server's admission pipeline. When an eligible CREATE/UPDATE request is processed, Kubernetes checks whether limits are declared and whether the namespace has sufficient budget for the accounted resources/objects.

### 6.1. Flow of a New Pod

```text
Client/ReplicaSet sends CREATE Pod
       ↓
Authentication and authorization
       ↓
Applicable mutation/defaulting:
requests/limits, ServiceAccount, other admission
       ↓
ResourceQuota admission checks:
pods used + 1 <= hard?
requests.cpu used + new request <= hard?
limits.memory used + new limit <= hard?
       ↓
Insufficient quota → CREATE request rejected
Sufficient quota   → continue admission/validation/storage
       ↓
Pod exists; scheduler and kubelet handle the rest
```

This is a conceptual model. **Do not rely on exact step ordering in the diagram to explain every mutating webhook or Kubernetes version.** What matters is that the object evaluated by quota carries the resource values after applicable defaulting steps.

### 6.2. `Quota exceeded` Is Usually an API Admission Error

Example message you might encounter:

```text
Error from server (Forbidden):
pods "over-budget" is forbidden:
exceeded quota: team-budget,
requested: requests.cpu=600m,
used: requests.cpu=100m,
limited: requests.cpu=500m
```

This is an **example message**, not live lab output. Exact wording can vary by API version, resource, and presentation.

Do not see the word `Forbidden` and immediately assume a RoleBinding is missing. Read the phrase **`exceeded quota`**, `requested`, `used`, and `limited`.

### 6.3. Quotas Are Checked on Applicable UPDATEs

Common cases requiring recalculation:

- Increasing CPU/memory requests or limits in a Pod template that creates new Pods.
- Creating additional Pods via scale-out.
- Creating or expanding a PVC.
- Creating additional Services/Secrets/ConfigMaps/Deployments/Jobs covered by object-count quotas.
- Changing Pod attributes so the Pod enters or leaves a quota scope when permitted.

Not every UPDATE to a Deployment immediately triggers Pod quota checks. For instance, updating `Deployment.spec.replicas` to 10 may succeed, while the **ReplicaSet's new Pod CREATE is rejected by quota**. Inspect controller Events, not just whether the scale command succeeded.

### 6.4. When Does Quota `used` Decrease?

Depending on the quota type:

- Successfully deleting a non-terminal Pod frees `pods` and CPU/memory requests/limits budgets once quota accounting updates.
- A Pod transitioning to a terminal phase normally stops counting against non-terminal `pods` quota; the remaining Pod object still counts toward `count/pods`.
- Actual deletion of a ConfigMap/Secret/PVC frees the corresponding object count or `requests.storage` once rules apply and bookkeeping converges.
- Deleting a Deployment does not immediately free every quota if Pods/PVCs are held by another controller or finalizers remain.

**Quota status can exhibit observation lag.** Check existing objects, namespace events, and allow controller/cache updates to converge before concluding Kubernetes miscalculated.

### 6.5. API Request Rate Is Not ResourceQuota

`ResourceQuota` limits **existing resources/objects**, not “at most 50 API requests/sec” for a user.

If an application repeatedly sends valid create/delete requests without exceeding simultaneous object counts, ResourceQuota does not replace **API Priority and Fairness**, auditing, or control-plane rate limiting.

## 7. ResourceQuota and LimitRange Complement Each Other

### 7.1. Comparing Scope

| Mechanism | Primary Scope | Example |
| --- | --- | --- |
| **ResourceQuota** | Aggregate namespace budget | Total `requests.cpu` ≤ 2 cores, max 10 PVCs |
| **LimitRange** | Limits/defaults on a single container, Pod, or PVC by supported type | Container max 500m CPU, default request 100m |
| **Scheduler** | Node placement based on requests | A 100m Pod can be placed on a node with sufficient allocatable capacity |
| **Runtime** | Per-container resource usage | CPU throttling when exceeding CPU limit |

Quota and LimitRange **do not share a single `hard` definition**. A container with a 500m limit across 20 replicas still demands 10 cores of aggregate limit, which must be governed by namespace quota if you want to stay within budget.

### 7.2. Example LimitRange Providing Defaults

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: sensible-defaults
  namespace: team-orders
spec:
  limits:
    - type: Container
      default:
        cpu: 300m
        memory: 256Mi
      defaultRequest:
        cpu: 100m
        memory: 64Mi
      min:
        cpu: 20m
        memory: 16Mi
      max:
        cpu: "1"
        memory: 1Gi
```

This is a **policy template** requiring review before production use. For a Pod without resource values, LimitRange can supply appropriate defaults so ResourceQuota can accurately account for the budget.

**Do not treat defaults as right for every application.** A batch Job using 20m CPU differs from a web server needing 500m and strict latency bounds. Production workloads should declare explicit requests/limits based on measurements.

### 7.3. Why Overly High Defaults Exhaust Quotas Quickly

Suppose quota `requests.cpu: "2"`, and LimitRange sets default CPU request to `500m` per container. Just 4 containers omitting requests consume 2 cores of CPU requests before counting any other Pods.

```text
4 containers × 500m default request = 2000m
Total requests.cpu quota            = 2000m
Creating a 5th container            → may exceed quota
```

This often surprises teams when a Deployment with multiple sidecars or injected containers rolls out. **Quotas sum requests across all applicable containers**, not just the main app container.

### 7.4. LimitRange Does Not Cap Total Pod Count

If LimitRange sets `max.cpu: 500m` per container, a Deployment can still request 100 replicas—consuming a large total amount of CPU. You need `ResourceQuota` `pods`/`requests.cpu` or other guardrails to cap the overall workload footprint.

### 7.5. The Cost of Conflicting Policies

Example:

- LimitRange `min.cpu: 100m` per container.
- Namespace ResourceQuota `requests.cpu: 50m`.

No container can simultaneously meet a **minimum of 100m** and a total budget of **50m**. This configuration is **operationally infeasible**. Before setting quotas, calculate the minimums for mandatory applications, spare replicas, and sidecars.

## 8. Scopes and `scopeSelector`: Quotas for a Subset of Pods

Not every quota applies to all Pods in a namespace. `ResourceQuota` supports `scopes` or `scopeSelector` to restrict matching objects to conditions supported by Kubernetes.

### 8.1. Common Scopes

| Scope | General Meaning |
| --- | --- |
| `BestEffort` | Pods classified as BestEffort QoS per relevant criteria |
| `NotBestEffort` | Pods not classified as BestEffort |
| `Terminating` | Pods with `activeDeadlineSeconds` set per scope definition |
| `NotTerminating` | Pods not matching Terminating |
| `PriorityClass` | Pods whose PriorityClass matches the selector expression |
| `CrossNamespacePodAffinity` | Distinguishes Pods using cross-namespace affinity per quota semantics |

Supported scopes, compatible quota keys per scope, and exact matching rules depend on the Kubernetes API and version. **Do not combine unsupported scopes with arbitrary `hard` keys** and expect admission to accept them.

### 8.2. Example Limiting BestEffort Pods

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: best-effort-pods
  namespace: team-orders
spec:
  scopes:
    - BestEffort
  hard:
    pods: "3"
```

This quota targets BestEffort Pods in the namespace, not all Pods. Understand QoS classification and environment constraints; only use this type of quota if the organization has a reason to permit BestEffort workloads.

**BestEffort does not mean “low-CPU Pod.”** QoS is derived from requests/limits according to Kubernetes rules. A Pod omitting resources is normally BestEffort, though LimitRange defaulting can change its QoS.

### 8.3. Example `PriorityClass` via `scopeSelector`

```yaml
# SAMPLE only usable when cluster has PriorityClass "business-critical".
apiVersion: v1
kind: ResourceQuota
metadata:
  name: critical-pods-budget
  namespace: team-orders
spec:
  hard:
    pods: "4"
    requests.cpu: "2"
  scopeSelector:
    matchExpressions:
      - scopeName: PriorityClass
        operator: In
        values: ["business-critical"]
```

This is a scoped quota for Pods using PriorityClass `business-critical`, **not all Pods**. PriorityClass is cluster-scoped; the name is illustrative, and who may use sensitive PriorityClasses must be governed by platform admission/RBAC policies.

### 8.4. Scopes Are Not Per-Deployment Quotas

The quota API does not natively understand “Deployment `orders-api` gets 1 CPU and Deployment `billing-api` gets 2 CPU” within the same namespace. It operates on namespace resources and supported scopes, **not arbitrary owner or label budgets**.

If two teams need reliably separate budgets, **creating separate namespaces** is usually simpler and provides clearer boundaries than trying to express per-Deployment quotas via arbitrary labels.

### 8.5. Multiple Scopes Must Be Designed Carefully

A ResourceQuota can use supported scope rules; do not combine **logically contradictory** scopes like `BestEffort` and `NotBestEffort` in the same scope expecting it to “apply to everything.”

If multiple scoped ResourceQuotas match a single Pod, each applicable limit is still enforced. When debugging, always inspect **`spec.scopes`, `spec.scopeSelector`, and `status.used`**, not just `spec.hard`.

## 9. HPA, Deployment, Job, and StatefulSet: Quotas in the Reconciliation Loop

Workload controllers reconcile object counts toward **desired state**. ResourceQuota gates object creation/updates. Because the two mechanisms are independent, quota exhaustion can prevent a controller from **reaching its desired state**.

### 9.1. A Deployment Can Exist While New Pods Are Blocked

Suppose:

```yaml
# Deployment.spec snippet
replicas: 5
```

The namespace has quota `pods: "3"` and already has 3 non-terminal Pods.

```text
Deployment.spec.replicas = 5
           ↓
ReplicaSet tries to create more Pods
           ↓
ResourceQuota admission: pods used=3, hard=3
           ↓
Pod CREATE rejected
           ↓
Deployment remains desired=5 while Ready may be only 3
           ↓
ReplicaSet Events: FailedCreate / exceeded quota
```

**Increasing `spec.replicas` is not necessarily rejected immediately by Pod quota.** The error usually appears when the controller attempts to CREATE new Pods. Inspect ReplicaSet Events, Deployment conditions, and quotas—not just whether `kubectl scale` returned success.

### 9.2. HPA Does Not Automatically Increase ResourceQuota

When CPU rises, HPA may ask a Deployment to scale replicas from 3 to 6. If the namespace has exhausted its CPU request or `pods` quota:

- HPA may successfully update `desiredReplicas`/the scale subresource.
- The Deployment/ReplicaSet tries to create more Pods.
- ResourceQuota rejects Pods exceeding the cap.
- The application remains capacity-starved, and request latency or queue backlogs may worsen.

**HPA's `maxReplicas: 20` does not mean the quota allows 20 Pods**, nor does it mean the cluster has enough nodes to run them.

### 9.3. Deployment Rollouts Can Need Temporary Extra Budget

A RollingUpdate with `maxSurge` allows creating new-version Pods before deleting old ones. For example, with desired=4 and `maxSurge=1`, at some moments up to **5 non-terminal Pods** may be needed to avoid disruption.

If quota `pods: "4"` or `requests.cpu` fits only the 4 current Pods, the rollout can stall trying to create the new Pod even if the Deployment ran stably at 4 replicas for a long time.

**Quota capacity planning must account for rollout surge**, not just steady-state `replicas`. Also check `maxUnavailable`, readiness, and Pod cleanup behavior during updates.

### 9.4. Jobs/CronJobs and Object Quotas

A CronJob running every minute can create many Jobs/Pods. If:

- `count/jobs.batch` limits the number of Job objects,
- `count/pods` limits the number of Pod objects (including lingering terminal Pods),
- `pods` limits the number of non-terminal Pods,

then a dense schedule or failing Jobs can fill up the quota. Appropriate measures include:

- `concurrencyPolicy` to prevent overlapping runs when business logic permits.
- CronJob `successfulJobsHistoryLimit`/`failedJobsHistoryLimit`.
- Job `ttlSecondsAfterFinished` when aligned with data lifecycle.
- Backoff/timeouts, monitoring Failed/Succeeded Pods, and cleanup policies.

Do not bulk-delete historical Jobs in production just to lower quota usage if audit, investigation, or retention requirements still apply.

### 9.5. StatefulSets and PVCs

A StatefulSet commonly creates a PVC per replica via `volumeClaimTemplates`. Scaling from 3 to 5 may require:

- Additional Pods and CPU/memory requests.
- Additional PVC objects.
- Additional `requests.storage` per claim size and StorageClass.

Exhausting any of those quotas can prevent Pod creation or PVC provisioning. When scaling down a StatefulSet, **PVCs may be retained** depending on retention policy and controller configuration; do not assume reducing replicas automatically frees storage quota.

### 9.6. Controller Failures Can Span Multiple Layers

```text
HPA desired increases
     ↓
Deployment spec updates
     ↓
ReplicaSet Pod CREATE rejected by quota? → admission quota
     ↓ if Pod exists
Pod Pending due to node capacity?        → scheduling/capacity
     ↓ if scheduled
ImagePull/PVC/CNI error?                 → kubelet/runtime/storage
     ↓ if Running
Pod not Ready?                           → readiness/application
```

**Do not raise quotas before identifying the failing layer.** Granting more `requests.cpu` will not fix registry certificates, image pull errors, affinity mismatches, or a missing PVC driver.

## 10. Designing a Namespace Budget Instead of Picking Arbitrary Numbers

An overly loose quota fails to constrain tenants; an overly tight quota blocks rollouts and self-healing. Determine **current consumption**, **peak load**, **rollout headroom**, and **actual capacity supply** before choosing `spec.hard`.

### 10.1. Start from Workload Inventory

Suppose an application namespace contains:

| Type | Steady-State Replicas | CPU Request / Pod | Memory Request / Pod |
| --- | ---: | ---: | ---: |
| Web API | 4 | 200m | 256Mi |
| Worker | 2 | 300m | 512Mi |
| Metrics sidecar counted inside Pod | — | +50m per web Pod | +64Mi per web Pod |
| Concurrent CronJob max | 1 | 100m | 128Mi |

**Do not double-count the sidecar.** Calculating:

```text
Web API per Pod: 200m + 50m = 250m CPU request
4 web Pods:      4 × 250m = 1000m
2 worker Pods:   2 × 300m = 600m
1 CronJob Pod:   1 × 100m = 100m

Steady-state total requests.cpu ≈ 1700m
```

Memory:

```text
Web per Pod: 256Mi + 64Mi = 320Mi
4 web Pods:  4 × 320Mi = 1280Mi
2 workers:   2 × 512Mi = 1024Mi
CronJob:     1 × 128Mi = 128Mi
Total ≈ 2432Mi
```

This calculation uses illustrative workloads. Pods with **init containers** and possibly Pod overhead (RuntimeClass) or specific request/limit rules require **effective Pod resource accounting** matching your Kubernetes version rather than blindly summing running containers.

### 10.2. Allowance for HPA and Rollouts

If HPA has `maxReplicas: 8` for the web API, maximum steady-scale Pods can double from 4 to 8. If Deployment RollingUpdate uses `maxSurge: 25%`, rollout time can require extra temporary Pods under Deployment integer rounding rules.

Assuming up to 8 web Pods plus 2 surge Pods:

```text
Web at scale peak + rollout: 10 Pods × 250m = 2500m CPU request
Worker:                       2 Pods × 300m =  600m
CronJob:                      1 Pod  × 100m =  100m
Theoretical peak total                         3200m
```

Thus, a quota of `requests.cpu: "2"` would be below the expected peak demand in this example, even though steady state is only about 1.7 CPU cores.

**Do not set `requests.cpu` equal to steady-state consumption when applications require HA and zero-disruption rollouts.** Provide calculated headroom rather than a blind 30% rule of thumb.

### 10.3. High Requests Do Not Equal High Performance

Setting Pod requests many times higher than reasonable usage “to avoid throttling” consumes quota rapidly and makes it harder for the scheduler to place Pods. CPU **limits** and requests play different roles; throttling must be measured via cgroups/metrics, not inferred from quotas.

Conversely, setting requests artificially low to “squeeze more Pods past quota” can cause:

- The scheduler to overpack nodes.
- Increased CPU contention and memory pressure.
- Unsuitable QoS/eviction behavior.
- Skewed HPA CPU utilization denominators, distorting scaling signals.

**ResourceQuota must rest on responsibly sized requests**, not incentivize misreporting to bypass budgets.

### 10.4. Quotas and Cluster Capacity Should Be Reviewed Together

Suppose a cluster has 40 allocatable CPU cores total, yet:

- Some capacity is used by system daemons/monitoring.
- Workloads in other namespaces also hold requests.
- Node affinity or taints restrict which nodes are eligible.
- A zone could be lost in a DR event.

You cannot conclude “10 namespaces × 4 CPU quota = 40 CPU, so the cluster definitely has enough.” Aggregate quotas **may exceed cluster capacity** under a controlled overcommit strategy, but when multiple namespaces peak simultaneously, Pod Pending and latency will appear. You need a capacity model, node autoscaling, and explicit SLOs/priorities.

### 10.5. Example Tiered Budgets

| Namespace | Purpose | Illustrative Quota |
| --- | --- | --- |
| `team-a-dev` | Experimental dev, low cost | `requests.cpu: 1`, `pods: 10` |
| `team-a-staging` | Rollout testing near production | `requests.cpu: 4`, `pods: 30` |
| `team-a-prod` | High SLO with HPA/rollout headroom | `requests.cpu: 16`, `pods: 100` |
| `team-a-batch` | Short Jobs, capped concurrency | `pods: 20`, `count/jobs.batch: 50` |

These figures are **purely illustrative** and must be calibrated against CPU/memory/network/storage, account quotas, and organizational budgets. A production namespace is not guaranteed physical resources simply because its quota is large.

## 11. ResourceQuota in Multi-Tenant and Security Models

### 11.1. Namespace Is the Quota Accounting Scope, Not a Complete Security Boundary

If teams share a namespace, they share the aggregate budget:

```text
shared namespace:
  ├─ team A creates 10 Pods → consumes CPU/pods quota
  ├─ team B creates 1 Job   → may be rejected by quota
  └─ quota does not automatically “reserve 20% for team B”
```

When strict budget separation is required, split namespaces per tenant/team/environment and assign separate quotas. Separating namespaces still also requires:

- Separate RBAC for users and ServiceAccounts.
- NetworkPolicies isolating traffic where appropriate.
- Pod Security Admission/admission rules restricting privileged/hostPath.
- Access controls for storage, image registries, and cloud identities as needed.
- A unified audit/quota/LimitRange strategy and aggregate capacity management.

**ResourceQuota does not prevent access to another namespace's Secrets** if RBAC/admission/identity are misconfigured. It only constrains the resources/objects within quota scope.

### 11.2. Who Should Have Permission to Create/Edit Quotas?

Quotas are typically managed by platform/SRE teams. For developer accounts, distinguish:

```bash
kubectl auth can-i get resourcequotas -n team-orders
kubectl auth can-i create resourcequotas -n team-orders
kubectl auth can-i update resourcequotas -n team-orders
kubectl auth can-i patch resourcequotas -n team-orders
kubectl auth can-i delete resourcequotas -n team-orders
```

If users can arbitrarily edit `ResourceQuota.spec.hard`, they can **raise their own budgets** without approval. If they can delete ResourceQuotas, they can remove quota enforcement for subsequent requests.

Therefore:

1. Platform manages quotas via reviewed GitOps/CI.
2. Developers may be granted `get/list` on quotas for self-visibility.
3. `create/patch/update/delete resourcequotas` permissions are restricted and audited.
4. Namespace labels, LimitRanges, admission policies, and RoleBindings also require clear ownership.

### 11.3. Quotas Do Not Prevent Abuse Within a Single Object

Suppose `count/secrets: "20"`—a user permitted to create Secrets can still store sensitive or invalid payloads inside a Secret, and `count/configmaps: "20"` does not replace size/validation/config checks.

Likewise, `count/deployments.apps: "5"` does not stop a single Deployment from spawning many Pods; you still need `pods`/CPU/memory quotas and replica-limiting policies where needed.

**Counts do not substitute for object quality or privilege controls.** RBAC, Pod Security, validation, and data governance remain essential.

### 11.4. Quotas Can Create Contention Within the Same Namespace

One workload consuming most of a namespace's quota can prevent another workload from creating new Pods:

```text
Namespace budget: requests.cpu 2 cores
Workload A requests: 1.8 cores
Workload B rollout needs +400m
→ B is rejected even if A's actual CPU usage is very low
```

This is **resource starvation at the namespace budget level**, not necessarily actual CPU starvation on nodes. Remedies include:

- Splitting namespaces by owner or criticality.
- Right-sizing requests and planning headroom.
- Reviewing fairness/priorities across workloads under platform policy.
- Approved quota adjustments backed by capacity planning.

Do not resolve this by giving Team B permission to raise quotas without bounds.

### 11.5. Quota Is a Guardrail, Not Full Cost Accounting

A `requests.cpu` cap controls declared budgets, **not the cloud bill**. Real costs depend on node uptime, cloud PVs, LoadBalancers, network egress, snapshots, or external services.

Chargeback/showback requires aggregating:

- CPU/memory requests, limits, and actual usage.
- PVC/PV provisioned capacity, class, snapshots/backups.
- Node, cluster, zone, idle capacity, and autoscaling data.
- Network/load balancer/cloud managed service costs.
- Owner labels, namespace allocations, and active durations.

**Quotas block technical budget overruns; cost management requires broader telemetry.**

## 12. Designing Quotas by Resource Category

A complete quota strategy should consider at least three categories.

### 12.1. Compute Budget

```yaml
# ResourceQuota.spec.hard snippet
requests.cpu: "4"
requests.memory: 8Gi
limits.cpu: "8"
limits.memory: 16Gi
pods: "30"
```

Questions to answer:

- What are steady-state and peak Pod totals?
- What are HPA max replicas and maximum rollout surge?
- How many containers/sidecars/init containers does each Pod have?
- Which workloads need PriorityClasses or special SLOs?
- Does the namespace use GPUs, hugepages, or ephemeral storage?

### 12.2. Storage Budget

```yaml
# ResourceQuota.spec.hard snippet
requests.storage: 200Gi
persistentvolumeclaims: "15"
fast-ssd.storageclass.storage.k8s.io/requests.storage: 40Gi
```

Questions to answer:

- How many PVCs are expected from StatefulSets/Jobs/apps?
- When HPA or StatefulSet scales, are new PVCs created?
- Which StorageClasses have distinct cost, performance, or zone characteristics?
- Is there a capacity management plan for backups and snapshots?
- Which PVCs must be retained when Pods/StatefulSets are deleted?

### 12.3. Object/API Inventory Budget

```yaml
# ResourceQuota.spec.hard snippet
count/deployments.apps: "15"
count/jobs.batch: "50"
count/cronjobs.batch: "10"
count/secrets: "40"
count/configmaps: "80"
count/services: "30"
```

Questions to answer:

- Do pipelines create **versioned** ConfigMaps/Secrets without cleaning up old ones?
- Do CronJobs have proper retention/TTL settings?
- Do operators generate many child CRD objects or Jobs?
- Would limits block recovery actions during an outage?
- Is there sufficient budget for temporary rollout objects and canaries?

### 12.4. Avoid Accidentally Tightening `count/resourcequotas`

Object-count quotas can apply to administrative resources, including `resourcequotas` or `limitranges` where supported by the platform. Blocking the platform from creating needed quotas/LimitRanges in new namespaces can break onboarding workflows.

Platform-generated objects created automatically in new namespaces (such as the `default` ServiceAccount or CA ConfigMap) also affect object-count quotas. **Do not set `count/configmaps: "0"` and expect default components to create cleanly.**

### 12.5. ResourceQuota Does Not Automatically Default Per-Pod Limits

A ResourceQuota with:

```yaml
hard:
  limits.memory: 4Gi
```

does not give each container a `memory limit: 4Gi`. It sets the **aggregate declared limit ceiling** for the namespace.

Per-container defaults and bounds must be defined via **LimitRange** or appropriate admission defaulting. Confusing the two mechanisms can cause manifests omitting resources to be rejected even when ample quota remains.

## 13. Quota Operations Workflow: Inventory, Rollout, and Monitoring

### 13.1. Inventory Before Enforcing Quotas

An existing namespace may already run Pods without requests/limits. Before enabling CPU/memory quotas:

1. Inventory existing Pod templates and containers.
2. Measure CPU/memory/ephemeral usage under real load.
3. Define appropriate requests/limits and LimitRange defaults.
4. Calculate peak replicas, rollout surge, and Job concurrency.
5. Inventory PVC sizes/classes, object counts, finalizers, and retention.
6. Check controllers/operators creating objects implicitly.
7. Sum tenant budgets against node/pool capacity.
8. Prepare alerts and sandbox testing before enforcing quotas.

A new quota **does not necessarily kill running Pods**, but it can block **subsequent CREATE/UPDATE operations**. This is especially dangerous when a node fails and controllers try to recreate replacement Pods.

### 13.2. Reading Quota Status with Least Privilege

```bash
kubectl -n team-orders get resourcequotas
kubectl -n team-orders describe resourcequota team-budget
kubectl -n team-orders get resourcequota team-budget -o yaml
```

Example table output:

```text
Resource                 Used      Hard
--------                 ----      ----
requests.cpu             1300m     2
requests.memory          1792Mi    4Gi
limits.cpu               2700m     4
limits.memory            3584Mi    8Gi
pods                     6         20
count/deployments.apps   3         8
```

Numbers are illustrative only. **`Used` reflects quota-accounted totals**, not `kubectl top` CPU or memory working set.

### 13.3. Reading Quotas Alongside Workload State

```bash
kubectl -n team-orders get deployments,replicasets,pods
kubectl -n team-orders get jobs,cronjobs
kubectl -n team-orders get persistentvolumeclaims
kubectl -n team-orders get events \
  --sort-by=.metadata.creationTimestamp
```

RBAC note: an account allowed to view ResourceQuotas might not have permission to `list pods/jobs/secrets`. Do not request `cluster-admin` just to investigate; obtain data from the team owner or platform if permissions are limited.

### 13.4. Signals to Monitor

| Signal | Operational Alert |
| --- | --- |
| `used.requests.cpu / hard.requests.cpu` | Headroom for HPA/rollouts is running low |
| `used.requests.memory / hard.requests.memory` | Memory request budget is low |
| `used.pods / hard.pods` | Peak replicas/Job concurrency near cap |
| `used.count/jobs.batch / hard` | Job history may be accumulating |
| `used.count/configmaps / hard` | Config versioning may exhaust object count |
| `used.requests.storage / hard` | PVC expansion/restore/StatefulSet scaling at risk of rejection |
| Quota denial Events | Object creation/updates are actually being blocked |
| Deployment desired vs. Ready | Controller may be stuck on quota or scheduling |
| Pending PVCs and CSI Events | Distinguish quota from provisioning |

A threshold like “above 80%” is only meaningful relative to growth rate, load peaks, and rollout needs. In a namespace whose HPA needs to double capacity, **80% quota used may already be too late**.

### 13.5. Controlled Process for Increasing Quotas

When a team requests an increase:

1. Specify which quota resource is insufficient and include the API/Events error.
2. Confirm requests/limits are properly sized rather than inflated by overly high defaults.
3. Check whether redundant object counts can be cleaned up per retention rules.
4. Compare the increase against cluster/node pool/storage/cloud budget capacity.
5. Assess impact on other tenants and SLOs.
6. Update `spec.hard` via GitOps with approval, review, and rollback.
7. Monitor quota status, Pod Ready counts, Pending PVCs, node capacity, and costs after the change.

**Do not temporarily delete a ResourceQuota to “unblock” a deployment**: unenforced requests can flood in during the gap.

## 14. Sandbox Lab: Creating a ResourceQuota and a Bounded Workload

This lab creates a **dedicated namespace**, a small `ResourceQuota`, and a sample Deployment with explicit resources. It then sends **two server-side dry-run requests** to observe admission responses when exceeding `requests.cpu` and `count/deployments.apps`.

**Safety principles:**

- Practice only in a sandbox cluster or a namespace provisioned specifically for you by the platform.
- Do not modify quotas/LimitRanges of active projects and do not delete objects belonging to others.
- Do not create workloads with `privileged`, `hostPath`, `hostNetwork`, or unapproved images.
- The sample workload runs **1 replica** with 100m CPU request, 200m CPU limit, small memory, and token automount disabled.
- The two manifests demonstrating quota exceedance **must run only with `--dry-run=server`**, without creating real violating Pods/Deployments.
- If the cluster lacks compatible quota admission or enforces different policies, record actual results and consult the platform team rather than trying to force objects past limits.

### 14.1. Check Context and Permissions

```bash
kubectl config current-context
kubectl cluster-info

# These are permission checks only; they do not perform the target actions.
kubectl auth can-i create namespaces
kubectl auth can-i create resourcequotas -n default
kubectl auth can-i create deployments.apps -n default
kubectl auth can-i get resourcequotas -n default
```

If you cannot create namespaces, use a **dedicated sandbox namespace assigned to you** and substitute its name across all manifests and commands. Checking permissions on `default` does not mean you should run the lab inside `default`.

### 14.2. Create a Dedicated Owned Namespace

```bash
kubectl create namespace rq-budgets-lab

kubectl auth can-i create resourcequotas -n rq-budgets-lab
kubectl auth can-i create deployments.apps -n rq-budgets-lab
kubectl auth can-i create pods -n rq-budgets-lab
kubectl auth can-i get pods -n rq-budgets-lab
```

If a namespace with that name already exists and is **not owned by you**, do not proceed to apply quotas there. Pick an approved unique name to avoid impacting others' resources.

### 14.3. Save `01-resourcequota.yaml`

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: lab-budget
spec:
  hard:
    requests.cpu: "500m"
    requests.memory: 512Mi
    limits.cpu: "1000m"
    limits.memory: 1Gi
    pods: "2"
    count/deployments.apps: "1"
    persistentvolumeclaims: "2"
    requests.storage: 2Gi
```

Breakdown of each value:

| Resource | Hard | Meaning in Lab |
| --- | --- | --- |
| `requests.cpu` | 500m | Total accounted Pod CPU requests capped at 0.5 core |
| `requests.memory` | 512Mi | Total memory requests capped at 512Mi |
| `limits.cpu` | 1000m | Total declared CPU limits capped at 1 core |
| `limits.memory` | 1Gi | Total declared memory limits capped at 1Gi |
| `pods` | 2 | Max 2 non-terminal Pods under quota |
| `count/deployments.apps` | 1 | Only one Deployment object in the namespace |
| `persistentvolumeclaims` | 2 | Max 2 PVCs under corresponding quota |
| `requests.storage` | 2Gi | Total PVC requested storage |

The lab **does not create PVCs**; the storage fields illustrate quota structure without requiring a StorageClass or CSI provisioning.

**Why not cap `count/configmaps` in this lab?** Some clusters automatically create ConfigMaps like `kube-root-ca.crt` in namespaces with separate admission/controller management. To keep the lab repeatable without unintentionally blocking platform-created objects, the sample intentionally tests **Deployment object count** instead.

### 14.4. Dry-Run and Create the ResourceQuota

```bash
kubectl -n rq-budgets-lab apply --dry-run=server \
  -f 01-resourcequota.yaml

kubectl -n rq-budgets-lab apply -f 01-resourcequota.yaml

kubectl -n rq-budgets-lab get resourcequota
kubectl -n rq-budgets-lab describe resourcequota lab-budget
kubectl -n rq-budgets-lab get resourcequota lab-budget -o yaml
```

In a new namespace with no test workloads yet, `used` values are expected to start at 0 once quota status initializes. If `status.used` does not appear immediately, wait for the controller to update and check Events/quota—**never manually patch status**.

### 14.5. Save `02-small-deployment.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: quota-web
  labels:
    app: quota-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: quota-web
  template:
    metadata:
      labels:
        app: quota-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args: ["echo 'quota lab pod is running'; sleep 900"]
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

**Why is this manifest sandbox-safe?**

- Only one Deployment with one Pod; exposes no Services or Ingress externally.
- No `hostPath`, `privileged`, host namespaces, or real Secret data.
- Container runs non-root, seccomp `RuntimeDefault`, drops capabilities, and uses a read-only root filesystem.
- Explicit requests/limits well below the quota budget.
- `automountServiceAccountToken: false` avoids mounting Kubernetes API tokens when the container only runs `sleep`.

The image could be blocked by registry policy or fail to pull; image pull or Pod readiness failures are **distinct from quota errors**. If the platform requires mirrored/approved images, substitute an approved equivalent while preserving all security and resource fields.

### 14.6. Dry-Run, Create Deployment, and Wait for Pod

```bash
kubectl -n rq-budgets-lab apply --dry-run=server \
  -f 02-small-deployment.yaml

kubectl -n rq-budgets-lab apply -f 02-small-deployment.yaml

kubectl -n rq-budgets-lab rollout status deployment/quota-web \
  --timeout=180s

kubectl -n rq-budgets-lab get deployments,replicasets,pods -o wide
kubectl -n rq-budgets-lab describe resourcequota lab-budget
```

Expected after the Pod is created and quota status updates:

```text
count/deployments.apps → used roughly 1 / hard 1
pods                   → used roughly 1 / hard 2
requests.cpu           → used roughly 100m / hard 500m
requests.memory        → used roughly 64Mi / hard 512Mi
limits.cpu             → used roughly 200m / hard 1000m
limits.memory          → used roughly 128Mi / hard 1Gi
```

These are **theoretical values** for a simple Pod excluding cluster Pod overhead/injection. If a mutating webhook injects a sidecar or RuntimeClass overhead, totals will differ. Inspect the **created Pod and actual `status.used`** to verify accounting in your environment.

## 15. Lab Continued: Two Over-Quota Requests, Observation, and Cleanup

### 15.1. Case A — Single Pod CPU Request Larger Than Entire Quota

Save `03-over-cpu-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: over-cpu-pod
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 60"]
      resources:
        requests:
          cpu: 600m
          memory: 64Mi
        limits:
          cpu: 700m
          memory: 128Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

The Pod requests **600m CPU**, exceeding the entire namespace's `requests.cpu` quota of **500m**. It clearly **cannot fit within the sample CPU request budget**, even if the initial Deployment were deleted.

**Run server-side dry-run only:**

```bash
kubectl -n rq-budgets-lab apply --dry-run=server \
  -f 03-over-cpu-pod.yaml
```

Expected when ResourceQuota admission is active: the request is **rejected** with a message showing `requests.cpu` exceeds `hard`. There is no need—and **you must not attempt—to apply** this manifest for real just to verify.

Interpretation:

- **Quota rejection**: CPU request exceeds budget prior to scheduling.
- **Not CPU throttling**: the Pod does not exist for kubelet to enforce CPU limits.
- **Not node CPU shortage**: even a 100-core node would not let a request pass a 500m quota.
- **Not missing RBAC permissions** if the message states `exceeded quota`; read the full message to distinguish.

### 15.2. Case B — Deployment Object Count Already at Hard Limit

Save `04-second-deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: second-quota-web
  labels:
    app: second-quota-web
spec:
  replicas: 0
  selector:
    matchLabels:
      app: second-quota-web
  template:
    metadata:
      labels:
        app: second-quota-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: busybox:1.36
          command: ["sleep", "60"]
          resources:
            requests:
              cpu: 20m
              memory: 16Mi
            limits:
              cpu: 50m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

**Why `replicas: 0`?** To demonstrate the **Deployment object** count quota without creating any actual Pods. The `count/deployments.apps: "1"` quota is already used by `quota-web`; creating a second Deployment can be rejected **at Deployment object creation**, regardless of replica count.

**Run server-side dry-run only:**

```bash
kubectl -n rq-budgets-lab apply --dry-run=server \
  -f 04-second-deployment.yaml
```

Expected when quota status/controller has recorded one Deployment and quota admission is active: rejected because `count/deployments.apps` has reached its limit of **1**. If the request is not rejected, **do not apply for real**; inspect ResourceQuota `spec.hard`/`status.used`, resource names, and sandbox admission configuration.

### 15.3. Confirm Both Dry-Run Requests Created No Objects

```bash
kubectl -n rq-budgets-lab get pod over-cpu-pod \
  --ignore-not-found

kubectl -n rq-budgets-lab get deployment second-quota-web \
  --ignore-not-found

kubectl -n rq-budgets-lab get resourcequota lab-budget -o yaml
kubectl -n rq-budgets-lab get deployments,replicasets,pods
```

Under the lab plan, **only the `quota-web` Deployment and its Pod are created for real**. The two quota-test files used server-side dry-run and should leave no persisted objects named `over-cpu-pod` or `second-quota-web`.

If they already existed beforehand or belong to someone else, do not delete them arbitrarily. Ensure lab names/namespaces are not shared with other workloads.

### 15.4. Observe Quota Used Before and After Testing

```bash
kubectl -n rq-budgets-lab describe resourcequota lab-budget
kubectl -n rq-budgets-lab get resourcequota lab-budget \
  -o jsonpath='{.status.used}'
```

Server-side dry-run **does not persist target objects**, so these two requests leave no lasting quota usage. If numbers change simultaneously, check other controllers/webhooks and status update lag rather than assuming dry-run created an object.

### 15.5. Verify HPA/Rolling-Update Hypotheses on Paper

With `pods hard=2` and the Deployment currently at 1 replica:

| Hypothetical Action | Max Non-Terminal Pods Needed | Consideration |
| --- | ---: | --- |
| Keep 1 replica | 1 | Within Pod budget |
| HPA requests 2 replicas | 2 | May fit Pod quota; still check CPU/memory and nodes |
| HPA requests 3 replicas | 3 | 3rd Pod CREATE can be rejected by `pods` quota |
| RollingUpdate from 2 replicas with `maxSurge: 1` | 3 temporarily | Risks stalling rollout even though steady-state 2 fits quota |

**There is no need to actually scale to 3 to prove this.** The table shows why `pods` and resource budgets must be sized for peak/HPA/rollout rather than steady state alone.

### 15.6. Practice Reading Controller Errors (Without Intentionally Causing One)

If a natural quota error already exists in **another sandbox**, an operator can inspect:

```bash
kubectl -n rq-budgets-lab describe deployment quota-web
kubectl -n rq-budgets-lab get replicasets -o wide
kubectl -n rq-budgets-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Common reasons to identify:

- `FailedCreate` on ReplicaSet/Job controller with `exceeded quota` message.
- `FailedScheduling` if the Pod was created but nodes lack capacity.
- `FailedMount` or provisioning events if PVC/CSI failed.
- `FailedGetResourceMetric`/HPA conditions if the autoscaler cannot read metrics.

**Do not lump all “Failed…” reasons into a single quota error.** Read the message, namespace, object, and timestamp.

### 15.7. Scoped Cleanup

```bash
kubectl -n rq-budgets-lab delete -f 02-small-deployment.yaml \
  --ignore-not-found

kubectl -n rq-budgets-lab delete -f 01-resourcequota.yaml \
  --ignore-not-found
```

Only delete the namespace if **you created it exclusively** and are certain no one else's objects exist inside:

```bash
kubectl delete namespace rq-budgets-lab
```

**Do not delete the two dry-run files via `kubectl`**, since they never created Kubernetes objects. If the lab namespace is shared under platform policy, delete only objects you own and leave the namespace intact.

### 15.8. If You Lack Permission to Create ResourceQuotas

In many clusters, developers cannot create `ResourceQuota` objects because they are platform-managed resources. In that case:

1. **Do not ask for `cluster-admin` just to complete the lab.**
2. Use the manifests as configuration-reading and budget-calculation exercises on paper.
3. Use `kubectl get resourcequotas -n YOUR_NAMESPACE` if your account has read access.
4. Ask the platform team for a pre-configured sandbox namespace with quotas and safe dry-run instructions.
5. Never apply quotas into another team's production namespace just because you happen to have permission there.

A successful lab does not require triggering a live quota error; the goal is understanding the mechanics and **verifying safely when conditions permit**.

## 16. Troubleshooting: Symptoms, Evidence, and Remediation

| Symptom | Possible Cause | Evidence and Action |
| --- | --- | --- |
| `exceeded quota: ... requests.cpu` | Total CPU requests exceed hard | Check `describe quota`, Pod CPU requests, and headroom |
| `exceeded quota: ... limits.memory` | Total memory limits exceed hard | Check per-container limits, sidecars, and quota |
| `must specify requests.cpu` | Quota requires resource values; Pod lacks them and no default applies | Specify requests or review LimitRange defaults |
| `must specify limits.memory` | Same for memory limit | Specify appropriate limits; do not drop quota |
| `pods quota exceeded` | Too many non-terminal Pods | Check Pending/Running Pods, HPA/Job concurrency |
| `count/pods quota exceeded` while most Jobs finished | Terminal Pod objects still exist | Check Job TTL/retention and objects; clean up under control |
| `count/deployments.apps` full | Too many Deployment objects | Inventory/decommission by ownership; do not delete live apps |
| `count/secrets` full | Secret versioning/rotation leaves old ones or too many workloads | Audit ownership and rotate/delete safely |
| `count/configmaps` exhausted quickly | Each release creates new ConfigMaps without cleanup | Versioning/retention and object inventory |
| `requests.storage quota exceeded` | Total PVC requested storage exceeds hard | Check PVC sizes, retention, and storage budget |
| PVC `Pending` while quota remains | CSI/StorageClass/topology/node capacity | `describe pvc`, events, and StorageClass |
| PVC expand rejected | Requested increase exceeds storage quota | Calculate new total; request reviewed budget increase |
| Deployment apply succeeded, no Pods | ReplicaSet Pod CREATE blocked by quota | `describe rs` and `get events` |
| HPA desired replicas rises, Ready stays flat | Pod/CPU quota or scheduler/readiness | HPA conditions, quota, ReplicaSet Events, Pods |
| Rollout stuck creating new Pod | Quota lacks `maxSurge` headroom | Calculate peak Pod/request budget, review Deployment strategy |
| Job/CronJob fails to create new run | Job object count or Pod quota | CronJob Events, Job history, TTL, concurrency |
| StatefulSet scale-up fails on PVC | PVC count/storage quota or CSI | StatefulSet/PVC Events, class/binding |
| Quota `used` does not drop after delete | Object not fully deleted, finalizer, accounting delay | Check finalizers/`deletionTimestamp` and wait for convergence |
| Pod Pending while quota has room | Node allocatable, taints/affinity, unrelated other quota | `describe pod`, scheduler Events |
| Pod OOM while quota not full | Container memory limit/app runtime, node pressure | Container status/metrics and memory sizing |
| App CPU slow despite remaining quota | Throttling, contention, app/database bottleneck | CPU usage/throttling and request latency |
| One namespace passes quota, another is blocked | Separate per-namespace quotas, different scopes | Compare namespaces/ResourceQuotas/LimitRanges |
| Pod rejected by quota A despite quota B having room | Multiple ResourceQuotas apply independently | Inspect all quotas and scopes in the namespace |
| `Forbidden` without the word quota | RBAC, other admission policy, or malformed request | Read original message and `kubectl auth can-i` |
| ResourceQuota created but `status.used` empty | Quota controller/status not yet converged or control-plane issue | Check status/events; contact platform if prolonged |
| Pod with PriorityClass blocked by separate quota | PriorityClass `scopeSelector` or multiple quotas | Inspect `scopeSelector` and Pod PriorityClass |
| Storage quota does not match actual data usage | Quota tracks PVC requests, not actual filesystem usage | Inspect PVC requests and backend usage separately |

### 16.1. Runbook 1 — Confirm the Right Cluster and Namespace

```bash
kubectl config current-context
kubectl -n rq-budgets-lab get resourcequotas
kubectl -n rq-budgets-lab get limitranges
```

Do not draw conclusions about `orders-prod` from the `default` namespace's quota. If a team operates across multiple clusters or stages, record both context and timestamp in the ticket.

### 16.2. Runbook 2 — Read All Quotas and Scopes

```bash
kubectl -n rq-budgets-lab get resourcequotas -o yaml
kubectl -n rq-budgets-lab describe resourcequota lab-budget
```

Check:

- Which resources does `spec.hard` constrain?
- How much is currently accounted in `status.used`?
- Do **multiple ResourceQuotas** match simultaneously?
- Do `spec.scopes` and `spec.scopeSelector` filter specific Pods?
- Is there a storage-class quota for specific PVCs?
- Are LimitRange default requests/limits inflating totals beyond expectations?

### 16.3. Runbook 3 — Identify Which Step Rejected the Request

```text
Object creation command returns exceeded quota
  → ResourceQuota admission

Deployment creation succeeds, ReplicaSet FailedCreate Pod
  → Quota/admission at controller's Pod CREATE

Pod object exists and Pending: FailedScheduling
  → Scheduler/capacity/affinity/taints

PVC created and Pending
  → CSI/StorageClass/provisioning/topology, or other error in Events

Pod Running but OOM/high latency
  → Runtime/resource sizing/app, not inherently quota
```

Do not look solely at `kubectl get deployment` to judge whether ResourceQuota is right or wrong. A controller may be attempting to create child objects and getting rejected by the API server.

### 16.4. Runbook 4 — Find Which Objects Hold the Budget

```bash
kubectl -n rq-budgets-lab get pods -o wide
kubectl -n rq-budgets-lab get deployments,replicasets,jobs,cronjobs
kubectl -n rq-budgets-lab get persistentvolumeclaims
kubectl -n rq-budgets-lab get events \
  --sort-by=.metadata.creationTimestamp
```

For storage, check `PVC.spec.resources.requests.storage` and StorageClass, not just `df -h` inside a container. For compute, check **actual Pod resource requests/limits after admission**, including sidecars and Pod overhead if present.

### 16.5. Runbook 5 — Choose the Lowest-Risk Remediation

1. If only requests/limits are missing: declare proper resource values or adjust LimitRange defaults after review.
2. If historical objects remain: apply valid retention/TTL policies; never delete resources with unknown owners.
3. If HPA/rollouts lack headroom: calculate peak needs and request quota aligned with capacity.
4. If redundant PVCs exist: review ownership/backups/retention before deleting data.
5. If quota status fails to converge: ask platform to check the quota controller/admission; do not patch status.
6. If scheduler/PVC/registry failed: fix the actual failing layer rather than raising quota.

**Never disable ResourceQuota in production** because of a single failing request; doing so alters control-plane policy for the entire namespace.

## 17. Design Scenarios and Operational Trade-Offs

### 17.1. Case A — HPA Needs 12 Pods, Quota Only Fits 8

**Context:** a stateless app has `HPA.maxReplicas: 12`, each Pod requests 200m CPU. Quota has `requests.cpu: "1600m"`, ignoring other workloads here.

**Reasoning:**

```text
12 Pods × 200m = 2400m requests.cpu
Total quota    = 1600m
→ Budget is insufficient even without other workloads
```

**Action:** calculate peak CPU/memory/pods, right-size HPA targets/requests based on measurements and capacity, and request an appropriate quota or separate workloads into distinct namespaces. Do not arbitrarily slash requests to squeeze 12 Pods past admission.

### 17.2. Case B — Deployment Rolling Update Hangs Though Replicas Are Unchanged

**Context:** desired replicas=4, quota `pods: 4`, rollout `maxSurge: 1`.

**Reasoning:** creating a new Pod before deleting an old one can require up to 5 non-terminal Pods. Because quota is 4, the new Pod is blocked; if the strategy and readiness conditions prevent releasing an old Pod, the rollout can stall.

**Action:** review quota headroom, CPU/memory requests, `maxSurge`/`maxUnavailable`, and SLOs. If changing rollout strategy, evaluate availability impact; do not lower `minReplicas` or randomly delete production Pods.

### 17.3. Case C — CronJob Accumulates Objects and Stops Creating New Jobs

**Context:** a CronJob runs frequently, many completed Jobs remain, and `count/jobs.batch: 30` is full.

**Reasoning:** `count/jobs.batch` counts uncleaned Job API objects; completing execution does not automatically delete the Job object.

**Action:** verify retention/audit requirements and configure appropriate `successfulJobsHistoryLimit`/`failedJobsHistoryLimit` and `ttlSecondsAfterFinished`. Do not delete history still needed for debugging or reconciliation.

### 17.4. Case D — PVC Pending Because of CSI, Team Requests Quota Increase

**Context:** `requests.storage` quota has 50Gi free; a 10Gi PVC is created by the API server but stays Pending because the StorageClass fails to provision.

**Reasoning:** if the PVC already exists, its request is likely already counted in quota; the problem lies in CSI/topology/provisioner, not “quota too small.”

**Action:** inspect `describe pvc`, Events, StorageClass, CSI controller/node plugins, and capacity/topology. Do not raise quotas when the real fault is a missing provisioner.

### 17.5. Case E — New Namespace Blocks Pods for Missing Requests

**Context:** platform just applied `requests.cpu`/`limits.memory` quota; app manifests omit `resources`.

**Reasoning:** quota admission lacks sufficient resource values to calculate usage and can reject CREATE. This is neither an HPA bug nor a node CPU shortage.

**Action:** add explicit `resources.requests`/`resources.limits` and/or appropriate LimitRange defaults. Test in staging before rolling out.

### 17.6. Case F — Very High Namespace Quota Yet Pods Remain Pending

**Context:** `requests.cpu` quota is 100 cores with `used=20`; a Pod requesting 8 cores stays Pending because no node has 8 allocatable cores free.

**Reasoning:** quotas do not split a single Pod's CPU request across nodes, and the scheduler must find a node that fits the **entire Pod request**. Having 80 cores of quota remaining does not compensate for nodes lacking per-node capacity.

**Action:** review actual requests, node flavors, scheduler Events, node autoscaler pools/quotas, and taints/affinity; do not treat quota as proof of sufficient infrastructure.

### 17.7. Case G — Two Quotas Both Limit CPU

**Context:** `compute-a.spec.hard.requests.cpu=2` and `compute-b.spec.hard.requests.cpu=3` both apply to the namespace/scope. The team assumes a combined 5 CPU budget.

**Reasoning:** quotas do not add into one pool. A request must satisfy **each matching quota**, so the 2-CPU quota is the tighter constraint.

**Action:** consolidate/present budgets clearly; remove unnecessary duplicate quotas through change review if appropriate. Never delete a quota without knowing who manages it.

### 17.8. Case H — Teams Split Namespaces but Cannot Split Node Capacity

**Context:** teams A and B have two namespaces, each with an 8-CPU quota on a node pool that has only 10 allocatable CPUs left.

**Reasoning:** each namespace is permitted to request up to 8 CPU under its quota, but a combined 16-CPU peak exceeds the 10-CPU capacity. The scheduler will leave some Pods Pending absent node autoscaling or additional capacity.

**Action:** perform cluster-wide capacity planning, peak concurrency modeling, priorities, node autoscaling, and cost controls; namespace quota is a **budget policy**, not a hard node reservation.

## 18. Production Checklist and Self-Check Questions

### 18.1. ResourceQuota Implementation Checklist

1. **Identify tenants and namespace owners** before assigning quotas; avoid mixing budgets across teams without shared accountability unless justified.
2. **Inventory all Pod templates**, including sidecars/init containers, Jobs, CronJobs, and operators that create Pods.
3. **Declare evidence-based requests/limits**, grounded in measurement rather than artificially shrinking them to bypass quota.
4. **Sum `requests.cpu`/`requests.memory`** across steady state, HPA peak, and Job concurrency.
5. **Include rollout surge** and headroom so new Pods can be created before old ones terminate.
6. **Review total CPU/memory limits**, without confusing request quotas with runtime caps.
7. **Account for Pod QoS and LimitRange defaults**, since defaulting can make quota usage higher than expected.
8. **Distinguish `pods` from `count/pods`**; lingering terminal Pods can consume object-count quotas.
9. **Set appropriate object-count quotas** for Deployments, Jobs, CronJobs, ConfigMaps, Secrets, Services, and supported CRDs.
10. **Account for platform-auto-created objects** in namespaces so overly tight caps do not break bootstrap.
11. **Check `requests.storage`/PVC counts** against StatefulSets, snapshots/restores, and volume expansion plans.
12. **Separate StorageClass budgets** when fast and slow tiers differ in cost and capacity.
13. **Consider ephemeral storage separately** alongside node disk pressure rather than merging it with PVC requests.
14. **Do not sum multiple ResourceQuotas into one pool**; check every applicable quota and scope.
15. **Review `scopes`/`scopeSelector`** before extrapolating Used/Hard across the entire namespace.
16. **Protect quota modification permissions**: restrict `create/patch/update/delete resourcequotas` and manage via GitOps.
17. **Do not treat a namespace as an absolute security sandbox**; pair with RBAC, NetworkPolicy, Pod Security, and admission controls.
18. **Balance aggregate quotas against node/storage capacity**, including concurrent peaks across namespaces.
19. **Monitor `status.used`/`status.hard`** and alert on headroom, not just live CPU usage.
20. **Monitor quota admission denials and controller Events**, especially ReplicaSet/Job `FailedCreate`.
21. **Distinguish Pending Pods from rejected requests**: if the Pod exists, investigate scheduler/CSI/runtime.
22. **Handle completed objects and finalizers** per retention policy; never delete others' data to free quota.
23. **Test in a sandbox** with small resources, and use server-side dry-run for over-quota requests.
24. **Maintain a quota change workflow** with owner, capacity/cost review, approval, audit, and rollback.
25. **Do not rush to delete quotas or raise `hard` on error**; first pinpoint the source of the overrun and side effects.
26. **Verify post-rollout state**: Pod Ready, HPA desired, Jobs completed, PVCs bound, and quota headroom.
27. **Re-evaluate actual needs periodically**: an idle namespace's quota differs from a high-SLO peak namespace.
28. **Document quota limitations**: it does not guarantee node CPU, data durability, network isolation, or API access control.

### 18.2. Quick Calculation Exercises

**Exercise A — CPU request budget:**

A namespace has `requests.cpu: "2500m"`. Two Deployments are running: 4 Pods × 300m and 2 Pods × 400m. A new Job needs 700m. Assuming no other Pods, exact numbers as stated, and no special quota scopes:

```text
Used:      4 × 300m + 2 × 400m = 2000m
Remaining: 2500m - 2000m = 500m
New Job needs: 700m > 500m
→ Job Pod request can be rejected by quota.
```

**Exercise B — Pod count and rollout:**

Namespace quota `pods: "6"`. A Deployment currently has 6 non-terminal Pods, and its update strategy needs one surge Pod. What happens if old Pods are not deleted first? **Hint:** New Pod CREATE can be rejected by quota; review rollout strategy and headroom.

**Exercise C — Storage budget:**

`requests.storage: 80Gi`. PVC A: 30Gi; PVC B: 20Gi; PVC C: 10Gi. Will a new 25Gi PVC fit?

```text
Already requested: 30Gi + 20Gi + 10Gi = 60Gi
After new PVC:     60Gi + 25Gi = 85Gi > 80Gi
→ Can be rejected at admission due to requests.storage.
```

**Exercise D — Object count:**

A namespace has `count/jobs.batch: "3"`. Three Jobs are `Complete` yet their objects still exist. A CronJob is about to create the next Job. **Hint:** object-count quota can block Job CREATE even though old Jobs finished; check retention/TTL, not just `pods`.

### 18.3. Self-Check Questions

1. Is ResourceQuota a namespaced or cluster-scoped resource?
2. How does `spec.hard` differ from `status.used`?
3. How many millicores equal `requests.cpu: "2"`?
4. Is `1Gi` of memory identical to `1G`?
5. Does ResourceQuota track per-second live CPU usage or aggregate declared/accounted requests and limits?
6. Does a Pod's CPU request automatically drop when `kubectl top` shows it barely using CPU?
7. Why can a Pod pass quota yet stay `Pending`?
8. Why can a Pod be rejected by quota when nodes still have abundant free resources?
9. Does a `limits.memory` quota guarantee no container will ever OOM?
10. In a namespace with a `requests.cpu` quota, what can happen to a Pod that omits resource requests?
11. How can a LimitRange help a namespace handle missing requests/limits?
12. Why do overly large LimitRange default requests exhaust quotas rapidly?
13. How do ResourceQuota and LimitRange differ in scope of impact?
14. How do `pods` and `count/pods` differ when `Succeeded` Pods still exist?
15. Can a `Pending` Pod consume `pods` quota?
16. Does `count/deployments.apps: "2"` guarantee the namespace runs at most 2 Pods?
17. Why can a single Deployment object spawn multiple Pods/ReplicaSets and consume multiple quota types?
18. Does `count/jobs.batch` drop immediately when a Job reaches `Complete`?
19. What resource/cost does `count/secrets` limit, and does it replace Secret data security?
20. Does `requests.storage` measure PVC requested capacity or actual filesystem bytes used?
21. Can a `Pending` PVC still consume storage quota?
22. Can increasing a PVC's `spec.resources.requests.storage` be blocked by quota?
23. Why can a PVC pass quota yet still fail to be provisioned by CSI?
24. What is the general key format for quotas per StorageClass?
25. How does `requests.ephemeral-storage` differ from `requests.storage`?
26. When HPA raises desired replicas while `pods` quota is full, which controller normally receives the error when creating Pods?
27. Why do rollouts with `maxSurge` need a higher budget than steady state?
28. If `kubectl scale` succeeds yet new Pods do not appear, which Events should you read?
29. Which quota categories can increase when scaling up a StatefulSet?
30. Does a `pods` quota replace `CronJob.concurrencyPolicy` limits?
31. What are `BestEffort`, `NotBestEffort`, and `PriorityClass` used for in quotas?
32. Does `scopeSelector` let you create a custom quota for any arbitrary Deployment label?
33. Do two ResourceQuotas in one namespace capping 2 CPU and 3 CPU add up to 5 CPU?
34. If namespace A has unused quota, can namespace B automatically borrow that leftover quota?
35. Does ResourceQuota guarantee the sum of all namespace quotas fits within node allocatable capacity?
36. Does having a `requests.cpu: 4` quota mean the team has 4 CPU cores reserved on nodes?
37. Does an `exceeded quota` error with HTTP Forbidden necessarily mean a RoleBinding is missing?
38. Why should you never manually edit `ResourceQuota.status.used`?
39. Why might quota `used` not drop immediately after a user deletes an object?
40. Who should manage `resourcequotas`, and why must patch/delete permissions be restricted?
41. Does an object-count quota restrict a Pod's network access?
42. Why shouldn't you arbitrarily slash requests just to “get past quota”?
43. Why does the lab use only `--dry-run=server` for the two over-quota manifests?
44. If server-side dry-run unexpectedly succeeds when you thought it would exceed quota, what sources should you inspect?
45. Which data and owners must review a decision to raise a production quota?

### 18.4. Suggested Answers

1. **Namespaced**.
2. `hard` is the budget cap; `used` is the amount currently counted by the system.
3. **2000m**.
4. No: `Gi` is binary, `G` is decimal.
5. Primarily **declared requests/limits** and objects counted under the resource quota model, not live CPU usage.
6. No.
7. Scheduler/nodes/taints/affinity/capacity may be insufficient.
8. Quota is a namespace budget independent of node capacity.
9. No; OOM/eviction/runtime issues can still happen.
10. Admission may reject it for lacking the request needed for quota accounting.
11. Provides default requests/limits per policy.
12. Multiple Pods/containers accumulate defaults, exhausting quota quickly.
13. ResourceQuota is an aggregate namespace budget; LimitRange constrains/defaults individual supported objects/containers/PVCs.
14. `pods` counts non-terminal Pods; `count/pods` counts undeleted Pod objects.
15. Yes, Pending is non-terminal.
16. No; each Deployment can have multiple replicas.
17. Controllers create ReplicaSets/Pods; each object/request consumes its respective budgets.
18. No; an undeleted Job object still consumes object-count quota.
19. Number of Secret objects; does not replace RBAC/Secret protection.
20. Requested capacity, not actual bytes.
21. Yes.
22. Yes, when total requested storage exceeds `hard`.
23. CSI/StorageClass/capacity/topology/binding operate independently.
24. `<storage-class>.storageclass.storage.k8s.io/requests.storage` and supported storage-class quota keys.
25. Ephemeral storage relates to Pod/node temporary filesystems; `requests.storage` is for PVCs.
26. The ReplicaSet/controller creating Pods receives admission `FailedCreate`.
27. Surge permits old + new Pods to exist concurrently.
28. ReplicaSet/Deployment Events, `FailedCreate`, and quota messages; plus scheduler Events if Pods exist.
29. Pod count, CPU/memory requests/limits, PVC count, and requested storage.
30. No, quotas do not coordinate overlapping runs.
31. Selecting subsets of Pods matching scoped quotas.
32. No; `scopeSelector` uses Kubernetes-supported scopes only.
33. No, quotas apply independently; requests must satisfy both.
34. There is no automatic “quota borrowing” across a cluster-wide pool.
35. No.
36. No, quotas do not grant dedicated nodes or guaranteed physical CPU.
37. No; admission `exceeded quota` differs from an RBAC denial.
38. It is system-managed status, not a way to free resources.
39. Finalizers/object lifecycle/status controllers need time to converge.
40. Platform/SRE/GitOps with review, since patch/delete can remove or raise caps.
41. No; NetworkPolicy/CNI is needed.
42. Scheduler/HPA/performance are misled, risking contention and eviction.
43. To avoid creating actual over-budget workloads or unnecessary side effects.
44. Check `spec.hard`/`status.used`, quota scopes, request attributes, namespace, admission/defaulting, and convergence status.
45. Peak/HPA/rollout/Job/PVC demand, actual usage, node/storage capacity, cost, and approvals from application/platform/SRE owners.

### 18.5. Summary

**ResourceQuota is a cumulative budget at the namespace level.** It constrains total CPU/memory requests and limits, ephemeral/storage requests, Pod counts, and counts of many Kubernetes object types; exceeding the cap can cause the API server to **reject applicable CREATE/UPDATE operations** even when node capacity remains. Two key distinctions are **`pods` (non-terminal Pods) versus `count/pods` (Pod objects)** and **PVC `requests.storage` versus actual stored data size**. Quotas must be paired with LimitRanges, RBAC, Pod Security, NetworkPolicies, capacity planning, and telemetry; they **do not** provision nodes, partition physical CPU, or form a complete security boundary.

**Key takeaway:** **Set ResourceQuotas according to actual workload peaks—including HPA, rollout surge, Jobs, and PVCs—and monitor `status.used`/`status.hard` alongside controller Events.** When a Deployment is persisted yet Pods do not appear, check `FailedCreate / exceeded quota` before blaming the scheduler. When Pods exist yet remain Pending, investigate node/CSI capacity. In all cases, **never delete quotas or raise `hard` as a “quick fix”** without analyzing budgets, ownership, and impact on other workloads. Practice using **a dedicated namespace, small resources, and server-side dry-run for over-quota requests**.
