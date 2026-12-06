# How Quotas Relate to Requests, Limits, and Workload Admission

A team creates a three-replica Deployment in a Kubernetes namespace. `kubectl apply` returns success, yet only two Pods appear. The ReplicaSet reports `FailedCreate` with the message `exceeded quota`. In another environment, a Pod is created by the API server yet stays `Pending` due to `Insufficient cpu`. In yet another case, a Pod runs and then gets `OOMKilled`. All three involve resources, yet they occur at **three completely different stages**.

To operate Kubernetes safely, you must understand:

- **ResourceQuota** caps **aggregate declared resources or object counts in a namespace**, typically evaluated when the **API server accepts object creation or updates**.
- **LimitRange** sets default requests/limits and validates **per-container, per-Pod, or per-PVC bounds** per configuration.
- **`resources.requests`** describes resource demand so the **scheduler** can decide placement; requests also affect QoS, HPA, and quota accounting.
- **`resources.limits`** are caps enforced by the runtime/kernel and related mechanisms depending on resource type; they **do not mean the scheduler reserves capacity up to the limit**.
- **Node allocatable, quotas, admission policy, scheduling constraints, and runtime** are distinct boundaries. Exceeding quota typically causes the API to **reject Pod creation**; lacking node capacity leaves created Pods **Pending**; exceeding a memory limit can cause a container to be **OOMKilled**.

This lesson belongs to the **Isolation and Quotas** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. The module scope covers Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and practicing deployment, updates, monitoring, and troubleshooting under the principles of **desired state and safe operations**. Here, the focus is the relationship between **namespace quotas, resource requests/limits, and whether the API server admits new workloads**.

**Learning objectives:**

1. Distinguish ResourceQuota, LimitRange, requests, limits, scheduler, kubelet, and container runtime.
2. Understand the sequence: API/admission → persist object → controller creates Pods → scheduling → startup/runtime.
3. Calculate quota `hard`, `used`, remaining budget, and the effect of sidecars and init containers.
4. Recognize quota keys such as `requests.cpu`, `limits.memory`, `pods`, `count/deployments.apps`, `requests.storage`, and `persistentvolumeclaims`.
5. Understand why missing requests/limits can be rejected by **ResourceQuota** and how **LimitRange defaulting** helps workloads obtain valid configurations.
6. Distinguish `403 Forbidden: exceeded quota`, `FailedCreate`, and `FailedScheduling: Insufficient cpu`.
7. Know why a Deployment or HPA can update `spec.replicas` yet **fail to create enough Pods**.
8. Understand Guaranteed/Burstable/BestEffort QoS, CPU throttling, memory OOM, and ephemeral-storage eviction.
9. Evaluate interactions with VPA, HPA, admission mutation, RuntimeClass overhead, StatefulSet/PVC, and storage quotas.
10. Practice quotas in a **dedicated namespace**, testing defaulting and two over-quota requests **using server-side dry-run** without disrupting shared resources.
11. Design a checklist for capacity, quota budgets, observability, and data-backed quota increase requests.

> **Core idea:** quotas govern the **right to consume resource budget in a namespace at object admission time**; the scheduler governs **placement by requests**; the runtime governs **actual consumption**. Passing one layer does not prove the other two layers will also succeed.

## 1. A Workload's Path Through Resource Layers

~~~mermaid
flowchart TD
    U["User or GitOps: apply Deployment"] --> AP["API server: authn/authz and admission"]
    AP --> L["LimitRange: default/validate per object"]
    L --> Q{"ResourceQuota: would adding usage exceed hard?"}
    Q -->|Yes| R["Reject create/update: exceeded quota"]
    Q -->|No| ET["Persist desired state to API"]
    ET --> D["Deployment / ReplicaSet controller"]
    D --> P["Create Pod via API admission/quota"]
    P --> C{"Pod create admitted?"}
    C -->|No| FC["ReplicaSet FailedCreate, replicas missing"]
    C -->|Yes| S["Scheduler evaluates requests and placement"]
    S --> N{"Suitable node has capacity?"}
    N -->|No| PE["Pod Pending / FailedScheduling"]
    N -->|Yes| K["Kubelet / CRI: start containers"]
    K --> RT["Runtime: CPU throttling, OOM, storage eviction..."]
~~~

This is a **conceptual** order, not a guarantee that every webhook runs in that exact order on every cluster. Mutating/validating admission, LimitRanger, ResourceQuota, and plugins interact based on API server configuration; when investigating, inspect the **final PodSpec after defaulting/mutation** and actual error messages.

### 1.1. A Successful `kubectl apply deployment` Does Not Guarantee All Pods Were Created

A Deployment is a **separate API object**. The API server can accept the Deployment, and then controllers asynchronously try to create a ReplicaSet and Pods. If a ResourceQuota limits Pod count or requests/limits, some Pod creation requests will be rejected even though the Deployment exists.

~~~text
Deployment spec.replicas: 5
ReplicaSet desired replicas: 5
Quota only has room for: 2 Pods

Possible outcome:
  Deployment API object: created
  Pod objects: 2
  3 Pod creation attempts: Forbidden / exceeded quota
  Deployment readyReplicas: at most 2 (if both Pods Ready)
~~~

**Continuous ReplicaSet retries** cannot bypass an active quota. You must free budget, reduce desired replicas, fix requests/limits properly, or raise quota through policy; never resolve this with repeated `kubectl delete pod`.

### 1.2. A `Pending` Pod Is a Different Problem from an Uncreated Pod

| Situation | Does a Pod Object Exist in API? | Primary Layer | How to Verify |
| --- | --- | --- | --- |
| API returns `exceeded quota` on Pod create | **No**, for the rejected creation | ResourceQuota admission | ReplicaSet Events, admission error, `describe quota` |
| Pod exists yet stays `Pending` with `Insufficient cpu` | **Yes** | Scheduler/node allocatable | `describe pod`, scheduler events, node requests |
| Pod exists yet image pull fails | **Yes** | Kubelet/runtime/registry | `ImagePullBackOff`, Pod Events |
| Container is `OOMKilled` | **Yes** | Runtime/kernel memory enforcement | `lastState.terminated.reason`, metrics/events |
| Container CPU is throttled | **Yes** | Cgroup CPU limit | Throttling metrics, throughput/latency |
| Deployment replica count has not converged | Varies by stage | Controller + layers above | Deployment/ReplicaSet status, Pods, Events |

Do not call every `Pending` Pod “out of quota” or every `FailedCreate` “out of nodes.” **Tracing the object's path** identifies which layer owns the failure.

## 2. Requests and Limits: Declaring Demand vs. Enforcing Runtime Caps

### 2.1. Single-Container Example

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 250m
    memory: 128Mi
~~~

Meaning:

- CPU request `100m` equals **0.1 logical CPU** as Kubernetes defines CPU resources.
- Memory request `64Mi` represents 64 mebibytes, used by the scheduler to sum requests against node allocatable capacity.
- CPU limit `250m` equals 0.25 CPU; under CPU contention or cgroup quota enforcement, processes may experience **CPU throttling**.
- Memory limit `128Mi` caps container memory enforcement; exceeding it can trigger an **OOM kill**.
- The scheduler normally places Pods based on **requests**, without requiring total Pod CPU/memory `limits` to stay below node allocatable.
- ResourceQuota can track **both requests and limits**, as two distinct budgets.

### 2.2. Why Do Requests Matter to the Scheduler?

Suppose a node's allocatable CPU for Pods is `2000m`. The scheduler has already accounted for `1600m` in requests from Pods assigned to that node. A new Pod requesting `500m` does not fit by CPU request:

~~~text
Node allocatable:         2000m
Accounted requests:       1600m
Remaining by requests:    400m
New Pod request:          500m
Result: Insufficient cpu (if no other suitable node exists)
~~~

Existing Pods may be **consuming very little actual CPU**, yet the scheduler still counts their declared requests when deciding placement. Conversely, multiple Pods with large limits but small requests can co-locate on a node and **contend for CPU** at runtime.

### 2.3. Quota Evaluates Declarations, Not Live CPU/RAM Usage

Suppose a ResourceQuota has `requests.cpu=500m` remaining. A Pod requesting `600m` CPU can be rejected at admission **even when `kubectl top nodes` shows nodes nearly idle**. Conversely, a namespace using 100% live CPU can still create Pods if requests/limits/object counts stay within quota and other admission rules allow.

~~~text
ResourceQuota.used.requests.cpu = sum of CPU requests under quota
NOT = sum of CPU utilization from metrics-server
~~~

`kubectl top` measures live resource usage from the metrics pipeline; `kubectl describe resourcequota` reports **caps and consumption per API server/quota controller accounting**. The two metrics must not be compared as the same quantity.

### 2.4. Easily Confused Units

| Value | Meaning | Note |
| --- | --- | --- |
| `cpu: 1` | 1 CPU | CPU is a resource unit, not necessarily one pinned physical core |
| `cpu: 500m` | 0.5 CPU | `m` is millicpu |
| `cpu: 100m` | 0.1 CPU | Avoid writing `500M` intending millicpu |
| `memory: 128Mi` | 128 × 2²⁰ bytes | `Mi` differs from decimal `M` |
| `memory: 1Gi` | 1024 MiB | Binary conversion |
| `memory: 500M` | 500 × 10⁶ bytes | `M` is SI decimal |
| `memory: 400m` | 0.4 byte in quantity syntax | Almost certainly **unintended**; do not use `m` as MiB |
| `ephemeral-storage: 1Gi` | Temporary storage request/limit per supported semantics | Not identical to PVC size |

A minor unit typo can invalidate a LimitRange, mislead scheduler capacity checks, or drain quotas unexpectedly. During JSON/YAML reviews, always check `m`, `Mi`, `Gi`, `M` suffixes against resource type.

## 3. ResourceQuota: Cumulative Namespace-Level Budgets

`ResourceQuota` is a **namespaced** Kubernetes API object defining `spec.hard` limits on tracked resource types or object counts. The system tracks `status.hard` and `status.used`; ResourceQuota admission typically rejects requests that push usage above `hard`.

### 3.1. Workload Quota Example

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-compute-budget
  namespace: team-a
spec:
  hard:
    pods: "10"
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
~~~

This quota enforces five **independent, simultaneous** constraints:

- At most **10 Pods** counted toward the quota under `pods` resource semantics.
- Total CPU requests not exceeding 2 CPU.
- Total memory requests not exceeding 4Gi.
- Total CPU limits not exceeding 4 CPU.
- Total memory limits not exceeding 8Gi.

A request can be rejected if **just one of the five** limits is exceeded; headroom in requests does not offset exceeding `pods`. Not every key must be specified; a quota checks only its configured keys/scopes alongside any other ResourceQuotas in the namespace.

### 3.2. `hard`, `used`, and Remaining Budget

~~~bash
kubectl -n team-a get resourcequotas
kubectl -n team-a describe resourcequota team-compute-budget
kubectl -n team-a get resourcequota team-compute-budget -o yaml
~~~

Example snapshot:

| Resource | Used | Hard | Arithmetic Remaining |
| --- | ---: | ---: | ---: |
| `pods` | 7 | 10 | 3 Pods |
| `requests.cpu` | 1500m | 2 | 500m |
| `requests.memory` | 3Gi | 4Gi | 1Gi |
| `limits.cpu` | 3 | 4 | 1 CPU |
| `limits.memory` | 6Gi | 8Gi | 2Gi |

If a new Pod declares:

~~~yaml
resources:
  requests:
    cpu: 600m
    memory: 256Mi
  limits:
    cpu: 800m
    memory: 512Mi
~~~

the `500m` remaining CPU request quota is exceeded; **admission can reject it**, even though every other row has budget remaining. In clusters with mutating admission, the final quantity must include any applicable sidecar/init/runtime overhead, not just one container in the source manifest.

### 3.3. Quota Is Not “Physically Reserved” Resources

`requests.cpu: "2"` in a ResourceQuota **does not grant two dedicated CPUs** to the namespace, replace reserved node capacity, or guarantee the scheduler will always find nodes. ResourceQuota is an **API request consumption boundary**, not a node pool or absolute tenant isolation layer.

For example, the cluster may have only 100m allocatable CPU left for scheduling while the namespace has 500m CPU quota remaining. A Pod requesting 400m can be **admitted by the API** and then sit Pending due to insufficient node space.

### 3.4. Object-Count Quotas Differ from Resource Quotas

ResourceQuota can also cap:

~~~yaml
spec:
  hard:
    pods: "30"
    persistentvolumeclaims: "10"
    services: "20"
    services.loadbalancers: "2"
    secrets: "30"
    configmaps: "50"
    count/deployments.apps: "8"
    count/jobs.batch: "15"
~~~

This is an **illustrative example configuration**, not for applying blindly to namespaces with live resources. Keys of the form `count/<resource>.<apiGroup>` apply object-count quotas to resources in that API group when supported; cluster version and API discovery determine which resources are supported.

**Common trap:** `count/deployments.apps: "8"` caps the number of **Deployment API objects**, **not total replicas** created by those Deployments. Controlling Pod count and requests/limits requires `pods` and resource quotas. A single Deployment with `replicas: 100` still counts as one Deployment object.

### 3.5. Storage and PVC Quotas

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: storage-budget
  namespace: team-a
spec:
  hard:
    persistentvolumeclaims: "5"
    requests.storage: 100Gi
~~~

This quota caps **PVC count and total PVC storage requests** within scope, rather than directly measuring bytes written by applications. A `50Gi` PVC consumes 50Gi of storage request quota even if the filesystem only holds 1Gi of data.

Kubernetes supports StorageClass-scoped quota keys—for example, total `requests.storage` or PVC count per StorageClass—depending on API, version, and driver. With dynamic provisioning, PVC quota does not **guarantee** cloud storage quota or CSI driver capacity remains. A PVC can be accepted by the API yet stay Pending due to StorageClass, provisioner, topology, or cloud quota limits.

## 4. LimitRange: Per-Object Rules Before Budget Accounting

**ResourceQuota** caps the namespace total; **LimitRange** ensures individual containers/Pods/PVCs have sensible resource specs by setting **defaults**, **min/max** bounds, or **`maxLimitRequestRatio`**. They complement rather than replace each other.

### 4.1. Container LimitRange Example

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: per-container-policy
  namespace: team-a
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 50m
        memory: 32Mi
      default:
        cpu: 100m
        memory: 64Mi
      min:
        cpu: 20m
        memory: 16Mi
      max:
        cpu: 500m
        memory: 256Mi
      maxLimitRequestRatio:
        cpu: "4"
        memory: "4"
~~~

These fields serve distinct purposes:

| LimitRange Field | Meaning |
| --- | --- |
| `defaultRequest` | Default request for containers omitting the corresponding request |
| `default` | Default limit for containers omitting the corresponding limit |
| `min` | Minimum accepted value per resource/type |
| `max` | Maximum accepted value per resource/type |
| `maxLimitRequestRatio` | Limit/request ratio must not exceed this threshold |
| `type: Container` | Policy for each container inside a workload |
| `type: Pod` | Policy applying to aggregate Pod resources for supported fields |
| `type: PersistentVolumeClaim` | Min/max storage request policy for PVCs |

The example above is not universal across clusters; a 50m CPU default can be too low for heavy apps, while a 500m limit can throttle high-throughput APIs. **Base numbers on workload measurements and SLOs** rather than copying illustrative numbers into production.

### 4.2. LimitRange Defaulting Changes the PodSpec Evaluated by Quota

Suppose a Pod declares:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-resource-fields
  namespace: team-a
spec:
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
~~~

If the namespace has the LimitRange from Section 4.1 and defaulting admission is active, the Pod can be **augmented** with:

~~~yaml
resources:
  requests:
    cpu: 50m
    memory: 32Mi
  limits:
    cpu: 100m
    memory: 64Mi
~~~

Thus, the Pod **no longer has empty requests/limits when ResourceQuota evaluates it**, even though the user's manifest omitted them. After creation, inspect the stored PodSpec:

~~~bash
kubectl -n team-a get pod no-resource-fields \
  -o jsonpath='{.spec.containers[0].resources}{"\n"}'
~~~

This illustrates policy interaction; **do not apply test Pods to production namespaces**. Overlapping LimitRanges can make defaulting unpredictable or create conflicts; manage them as one reviewed policy rather than relying on accidental ordering.

### 4.3. Request Without Limit vs. Limit Without Request

Scenarios:

| Input PodSpec | Does LimitRange Have `defaultRequest`/`default`? | Likely Post-Admission Result |
| --- | --- | --- |
| Has both requests and limits | No defaults needed | Uses declared values; still checks min/max/ratio/quota |
| Omits requests/limits | Has `defaultRequest` and `default` | Both can be populated |
| Specifies CPU/memory limit only | Lacks matching `defaultRequest` | Kubernetes may default request equal to limit in some cases, depending on admission defaulting |
| Specifies request only | Has `default` limit | Limit can be populated; request/limit ratio must be valid |
| Omits request in namespace with `requests.cpu` quota | No applicable defaulting | Admission may reject for missing required request |

Kubernetes has an important behavior: if a **limit** is specified without a **request** for CPU/memory and **no other admission mechanism sets the request**, the request can be copied from the limit. Never assume specifying only `limits.cpu: 200m` leaves the scheduler seeing request=0. Always check the **actual post-admission PodSpec**.

For production, **declare both requests and limits explicitly when policy requires them** so silent defaulting never alters scheduling, QoS, or HPA unexpectedly. If policy requires only requests without capping limits, understand CPU bursting, memory contention, and QoS rather than leaving limits unchecked.

### 4.4. LimitRange Does Not “Split Budgets” or Allocate Physical Resources

If LimitRange allows each container to request up to `500m`, the namespace may still have only a `requests.cpu: 1` quota. Three Pods requesting 500m each will fail quota on the third Pod, even though each Pod complies with LimitRange.

Conversely, a namespace may have 10 CPU of quota left while LimitRange caps each container at `max.cpu: 500m`; a container requesting 1 CPU is rejected for **exceeding the per-container max**, despite ample namespace quota.

### 4.5. Min/Max and Ratio Catch Unreasonable Configurations

If `maxLimitRequestRatio.cpu=4`, a container requesting 50m CPU with a 500m CPU limit has a 10:1 ratio and can be rejected even though neither value violates min/max. This ratio helps curb extreme overcommit, yet **does not replace load-based request/limit tuning**.

If `defaultRequest`/`default` contradict min/max/ratio, **defaulted Pods can also be rejected**. For example, `defaultRequest` CPU=50m with `default` limit=500m when max ratio=4 produces a 10:1 ratio after defaulting—which is invalid.

### 4.6. LimitRange Does Not Continuously Rewrite Existing Pods

LimitRange admission primarily validates/populates values **when a Pod or related resource is created**, and on supported operations. Adding or editing a LimitRange does not retroactively alter requests/limits on running Pods. Updating a Deployment Pod template creates new Pods that receive the new defaults/policies; plan quota and scheduling before rolling out.

## 5. Quota + LimitRange + Admission: Why Can a Pod Be Rejected?

### 5.1. Example Without Default Requests

The namespace has a ResourceQuota:

~~~yaml
spec:
  hard:
    requests.cpu: 1
    requests.memory: 1Gi
    limits.cpu: 2
    limits.memory: 2Gi
~~~

A user submits a Pod/container omitting those resources, with no defaulting configured to supply them. ResourceQuota admission cannot verify the tracked resource budget and can return an error like:

~~~text
Error from server (Forbidden): pods "demo" is forbidden:
failed quota: team-budget:
must specify requests.cpu, requests.memory, limits.cpu, limits.memory
~~~

Exact wording varies by resource, quota, and version; the meaning is that **the object did not declare enough resource fields for budget accounting**, not that the scheduler lacks nodes.

Remediation:

1. Specify requests/limits in the Pod template per operational standards.
2. Or deploy appropriate LimitRange `defaultRequest`/`default` when teams need a default policy.
3. Verify post-mutation values, min/max/ratio, quota `used/hard`, and sidecars.
4. Never delete ResourceQuotas or grant namespace-admin permissions just to bypass the error.

### 5.2. Example Exceeding `hard` When Requests/Limits Are Present

~~~text
ResourceQuota.requests.cpu:
  used: 900m
  hard: 1

New Pod:
  requests.cpu: 200m

Proposed new used: 1100m > 1000m
=> admission rejects Pod create
~~~

Even if the Pod sets `limits.cpu: 200m` and nodes are idle, **CPU request quota is exceeded**. If the Pod has multiple containers, CPU request counts all applicable components under the rules; do not inspect only the main application container.

### 5.3. Namespace With Multiple ResourceQuota Objects

A namespace can hold multiple ResourceQuotas, including quotas scoped to `BestEffort`, `NotBestEffort`, or `PriorityClass`. **Every quota applicable to the request must be satisfied**; there is no “more permissive” quota that overrides a lower cap.

~~~text
ResourceQuota A: pods <= 10
ResourceQuota B: requests.cpu <= 2
New Pod: fits pods, exceeds requests.cpu
=> still rejected
~~~

When reading `kubectl describe resourcequota`, **list every quota** in the namespace before drawing conclusions. Do not read just `team-default` and miss a `PriorityClass`-scoped quota.

### 5.4. Admission Mutation Runs Before Effective Accounting

A mutating webhook can inject a service-mesh proxy, init container, volume, or sidecar, or alter requests/limits. Actual accounting reflects the **Pod object evaluated by the API server after those mutations**. A Pod that barely fit quota in Git can exceed quota on actual creation.

~~~text
Source manifest:
  app CPU request = 150m

Sidecar injection:
  proxy CPU request = 100m

Accounted Pod request:
  150m + 100m = 250m (for concurrent containers,
                      excluding special factors like init/overhead)
~~~

If only 200m of quota remains, the Pod can be rejected even though the initial app container asked for only 150m. **Do not disable mesh/telemetry sidecars arbitrarily in production** just to pass quota; coordinate with owners to budget all containers and adjust quota properly.

### 5.5. Admission and Controllers Operate Asynchronously

A Deployment goes through **multiple distinct API requests**: create Deployment, create ReplicaSet, create Pods. Some checks only validate Deployment admission and do not guarantee the Pod template passes quota when the controller actually creates Pods.

~~~bash
kubectl -n <NAMESPACE> get deployments,replicasets,pods
kubectl -n <NAMESPACE> describe deployment <DEPLOYMENT>
kubectl -n <NAMESPACE> describe replicaset <REPLICASET>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> describe resourcequota
~~~

**Debugging rule:** if a Deployment exists yet Pods do not appear, **read ReplicaSet Events** before running `kubectl top` or inspecting the scheduler. An uncreated Pod has **no Pod `FailedScheduling` event** for that failed creation attempt.

## 6. Calculating Pod Resources: Multiple Containers, Init Containers, and Overhead

### 6.1. App + Sidecar Normally Sum Requests/Limits

Example Pod with two concurrently running containers:

| Container | CPU Request | CPU Limit | Memory Request | Memory Limit |
| --- | ---: | ---: | ---: | ---: |
| App | 200m | 400m | 128Mi | 256Mi |
| Proxy sidecar | 50m | 100m | 32Mi | 64Mi |
| **Sum of concurrent containers** | **250m** | **500m** | **160Mi** | **320Mi** |

Across standard quota types and Kubernetes versions, these summed values enter Pod resource accounting. Low idle CPU usage by the sidecar **does not exclude the sidecar's request from quota**.

### 6.2. Standard Init Containers Do Not Simply Add to All Containers

**Standard sequential init containers that run to completion** have their own resource requests/limits. Scheduling and effective Pod resource accounting combine the **sum of regular containers** with the **maximum across init stages**, adjusted for native/restartable sidecar rules.

Simple example **without native sidecar init containers or Pod overhead**:

~~~text
Regular containers CPU requests:
  app 200m + proxy 50m = 250m

Sequential init containers CPU requests:
  init-a 400m
  init-b 100m

Effective Pod CPU request is roughly:
  max(250m, 400m, 100m) = 400m
~~~

Do not apply the naive formula `200+50+400+100=750m` to sequential init containers. With **restartable init containers/native sidecars** (`restartPolicy: Always`) and newer Pod-level resource features, the combination rules can differ; verify against your Kubernetes version and Pod resource calculation docs. Limits, quotas, scheduler, and QoS each have resource-specific details.

### 6.3. RuntimeClass Pod Overhead

Sandboxed runtimes or specialized runtime handlers can declare Pod overhead:

~~~yaml
# Conceptual RuntimeClass overhead example;
# DO NOT create this resource if the handler is not installed by the platform.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: example-sandbox
handler: REPLACE_WITH_INSTALLED_HANDLER
overhead:
  podFixed:
    cpu: 30m
    memory: 32Mi
~~~

**Pod overhead** is added in supported scheduling, quota, and resource accounting paths. If apps and containers already fill the quota, a Pod using a RuntimeClass with overhead can exceed `hard` even when the app manifest has not changed. Never create placeholder RuntimeClasses in a real cluster; handler config, node support, and overhead are managed by the platform owner.

### 6.4. Pod-Level Resources and Newer Versions

Some Kubernetes versions/features support declaring **Pod-level CPU/memory resources** alongside per-container resources. Do not apply syntax or formulas from another version's tutorial to a cluster that does not support them; verify API docs, feature gates, and LimitRange/ResourceQuota behavior on your target cluster. The arithmetic tables in this lesson use traditional **per-container resource requests/limits** to teach the core principles.

### 6.5. Quota Usage Can Spike When New Pods Replace Old Pods

During a Deployment rolling update, `maxSurge` allows Pods to **temporarily exceed `spec.replicas`**. If quota covers only steady-state replicas with zero headroom, the new ReplicaSet may fail to create surge Pods:

~~~text
Deployment replicas: 4
maxSurge: 1
Quota pods hard: 4
Existing: 4 old Pods
5th new Pod: quota rejects
~~~

Depending on `maxUnavailable` and rollout strategy, the controller may terminate old Pods to free capacity, or the rollout may stall. Always allocate **quota headroom** for rolling updates, HPA scale-ups, service mesh injection, and failover rather than multiplying `requests × desired replicas` at steady state.

## 7. Scopes and `scopeSelector`: Applying Quotas Only to Matching Resources

A ResourceQuota does not have to apply uniformly to every Pod in a namespace. Kubernetes supports **quota scopes**, such as **BestEffort/NotBestEffort**, **Terminating/NotTerminating**, **PriorityClass**, and others depending on API and version.

### 7.1. `BestEffort` and `NotBestEffort`

Traditionally, a Pod with no CPU/memory requests/limits has **BestEffort** QoS. If a Pod declares CPU/memory resources without meeting Guaranteed rules, it is usually **Burstable**; Guaranteed requires the strict conditions covered in Section 8.

Quotas can separate budgets:

~~~yaml
# SINGLE RESOURCEQUOTA EXAMPLE — illustrates NotBestEffort scope only.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: non-best-effort-budget
  namespace: team-a
spec:
  hard:
    pods: "10"
    requests.cpu: "2"
    requests.memory: 2Gi
  scopes:
    - NotBestEffort
~~~

This quota applies only to Pods matching that scope; it does not cap total Pods of all QoS classes in the namespace at ten. If an organization wants to prevent unlimited BestEffort Pods, it needs an appropriate quota/count/policy **covering that class as well**. Valid scope/resource combinations are governed by the Kubernetes API; you cannot pair arbitrary keys with arbitrary scopes.

### 7.2. `Terminating` and `NotTerminating` Do Not Mean “Being Deleted”

Two easily misunderstood scopes:

- `Terminating` normally matches Pods with `spec.activeDeadlineSeconds` set (time-bounded Pods).
- `NotTerminating` normally matches Pods without `activeDeadlineSeconds`.

These scope names **must not be misread** as “whether the Pod has a `deletionTimestamp`.” They separate budgets between bounded-lifetime jobs and unbounded workloads per scope definition; verify semantics for your version.

### 7.3. `PriorityClass` `scopeSelector`

A namespace may cap Pods using high PriorityClasses so developers cannot claim high priority without bounds:

~~~yaml
# SAMPLE QUOTA for Pods with PriorityClass named 'high-priority'.
# PriorityClass must exist and usage permissions must be controlled separately.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: high-priority-budget
  namespace: team-a
spec:
  hard:
    pods: "3"
    requests.cpu: "1"
  scopeSelector:
    matchExpressions:
      - scopeName: PriorityClass
        operator: In
        values: ["high-priority"]
~~~

A quota for a PriorityClass **is not by itself an admission policy restricting which users may use that class**; PriorityClass/PodSpec ownership, permissions, and tenant admission still need attention. PriorityClasses affect scheduling and preemption, so never treat them merely as accounting labels.

### 7.4. Overlapping Quotas and Scope Combinations

Suppose Quota A caps all Pods, Quota B caps `NotBestEffort`, and Quota C caps high `PriorityClass`:

~~~text
Pod NotBestEffort + high priority
  → must satisfy Quota A
  → must satisfy Quota B
  → must satisfy Quota C
~~~

Having a “dedicated” high-priority quota does not let a Pod **bypass Quota A** if Quota A also matches. Never sum `hard` values across multiple quotas as non-overlapping pools. Identify **scope match rules** and actual `used/hard` for every ResourceQuota.

## 8. QoS Classes and Runtime: Relationship to Requests/Limits

### 8.1. Three QoS Classes

| QoS | General CPU/Memory Condition Across Containers | Operational Meaning |
| --- | --- | --- |
| **Guaranteed** | Every applicable container sets CPU and memory requests equal to limits for both types, per Pod QoS rules | Higher relative protection during node resource-pressure eviction; not an absolute VM/memory reservation |
| **Burstable** | Not Guaranteed, yet has at least one applicable CPU/memory request or limit | Partial or unequal requests/limits; protection depends on requests vs. usage |
| **BestEffort** | No CPU/memory requests/limits per rules | Most exposed under node resource pressure; scheduling reserves no CPU/memory |

This describes the **traditional container resource model**; Pod-level resources, init/sidecars, and OS/version can affect QoS details. Use `kubectl get pod -o jsonpath='{.status.qosClass}'` to inspect the final class.

### 8.2. CPU Limits Can Throttle Even When the Node Has Spare Capacity

A container with request=100m and limit=200m can use CPU up to its enforced cap. When a process briefly needs 500m, CFS bandwidth control can throttle it, increasing latency even when the node has idle CPU in many setups. Setting very low limits is not a universal security fix; it is a performance/cost/isolation trade-off requiring measurement.

### 8.3. Memory Limits and OOM Differ from Quota Rejection

A Pod passes API admission, schedules onto a node, and starts normally, yet later exceeds its memory limit and is OOM-killed:

~~~text
Container state:
  lastState.terminated.reason: OOMKilled
  lastState.terminated.exitCode: 137  # common, though not unique
~~~

In that case, raising namespace `requests.memory` quota **does not automatically raise** the container's memory limit or node capacity. Investigate process heap/caches, limits, requests, node pressure, and rollouts. Never edit quota to “fix” a runtime OOM before finding the root cause.

### 8.4. `BestEffort` and Quotas Can Conflict Over Requirements

If a namespace has a ResourceQuota tracking `requests.cpu`/`limits.cpu` without defaults, a BestEffort Pod omitting CPU/memory can be rejected at admission. If LimitRange populates requests/limits, the Pod **is no longer BestEffort** in its final configuration.

This policy pattern encourages explicit requests/limits, yet should be transparent to users: a manifest containing only an image and command may receive default CPU/memory unlike a local dev environment.

### 8.5. Eviction and QoS Are Not a Rigid SLA Contract

Kubelet can evict Pods when a node faces memory, ephemeral-storage, or inode pressure. QoS influences eviction ordering/criteria alongside Pod priority and usage relative to requests. **Guaranteed does not mean “never evicted,”** nor does BestEffort always mean killed first in every scenario.

## 9. Controllers Meet Quota: Deployment, HPA, Job, StatefulSet

### 9.1. Deployments Have No Aggregate Preflight Quota Check for All Replicas

Creating a Deployment normally persists only the **Deployment object**, without pre-reserving budget for all replicas. The ReplicaSet controller creates Pods toward desired state; each Pod passes API/admission individually.

Example:

~~~text
Quota pods hard: 5
Accounted Pods: 4
New Deployment replicas: 3

Deployment object:
  → can be admitted

ReplicaSet:
  → creates at most 1 Pod unless other resources are freed
  → next 2 Pod creation requests blocked by pods quota
~~~

Thus Deployment `spec.replicas=3` does not guarantee `status.readyReplicas=3`. When `count/deployments.apps` quotas or admission webhooks apply, the Deployment object itself can also be rejected if object counts or policies are violated.

### 9.2. HPA Can Raise Desired Replicas Without Increasing Real Capacity

~~~text
HPA:
  desiredReplicas=8
Deployment:
  spec.replicas=8
ReplicaSet:
  Pod creation failed: exceeded quota requests.cpu
Pods:
  Ready=4
~~~

**HPA controls desired replicas**; it has no authority to exceed ResourceQuota. HPA cannot raise quotas or provision nodes, and sufficient quota does not guarantee scheduler capacity. When inspecting HPA, compare:

~~~bash
kubectl -n <NAMESPACE> get hpa
kubectl -n <NAMESPACE> get deployment,replicaset,pods
kubectl -n <NAMESPACE> describe resourcequota
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Set `maxReplicas` in line with **quota budgets, node capacity, and downstream limits**, leaving headroom for rollouts, sidecars, and other controllers. HPA `maxReplicas` is not a hard ceiling on temporary Pods during Deployment `maxSurge`.

### 9.3. CPU Requests Also Affect HPA CPU Utilization

HPA CPU utilization compares **CPU usage against `requests.cpu`**. For a container using 100m CPU:

~~~text
Request = 100m → utilization = 100%
Request = 200m → utilization = 50%
~~~

If LimitRange or VPA changes CPU requests, HPA utilization metrics shift **even when throughput and absolute CPU usage are unchanged**. Therefore, never inflate requests arbitrarily to “keep HPA from scaling”; review SLOs, requests, targets, and coordinated HPA/VPA strategy.

### 9.4. VPA and Quotas When Requests Change

Vertical Pod Autoscaler (VPA), if installed, can recommend or apply requests/limits depending on policy and mode. Changing requests can:

- Raise/lower `requests.cpu`/`requests.memory` quota usage when replacement Pods are created or resources are updated per version/capability.
- Cause new Pods to hit **quota rejection** or **Pending** in the scheduler.
- Alter the HPA utilization denominator if miscoordinated.
- Require Pod recreation/eviction under VPA update modes, introducing availability risk.

VPA is not a core component installed by default everywhere; in-place updates and API support vary by version and addon. When using VPA, inspect actual new Pod manifests and quota headroom prior to rollout/eviction.

### 9.5. Jobs and CronJobs Can Exhaust Budgets via Concurrent Runs

A CronJob can spawn multiple concurrent Jobs/Pods if its schedule, policy, and retries allow. Non-terminal Pods continue consuming `pods` quota and resource requests; Job objects can also consume `count/jobs.batch` until deleted.

Job design:

- Suitable `concurrencyPolicy` on CronJobs, recognizing it coordinates Jobs of **the same CronJob**, not a business-wide lock.
- `parallelism`/`completions` bounded within tenant capacity/quotas.
- `activeDeadlineSeconds`/`backoffLimit` to prevent unbounded retries.
- `ttlSecondsAfterFinished` or history limits to clean up finished Jobs/Pods when appropriate.
- Monitoring `FailedCreate`/`FailedScheduling` and schedule overlaps.

`Succeeded`/`Failed` Pods no longer count as active Pods under traditional `pods` quota, yet **object-count quotas** for Jobs/CRDs can remain occupied until objects are deleted. Do not confuse `pods` quota accounting with object retention.

### 9.6. StatefulSets and PVCs Are Two Distinct Quota Sources

StatefulSet `volumeClaimTemplates` can create a **separate PVC for each ordinal Pod**. Quotas may constrain:

- Pods and CPU/memory requests/limits.
- PVC count.
- Total `requests.storage`.
- StatefulSet object count if configured.

For example, a StatefulSet scales from 3 to 5 replicas, with each PVC requesting `20Gi`. If only `20Gi` of storage quota remains, one new ordinal PVC may succeed while the next is rejected—preventing its Pod from running. Even if the PVC is accepted, provisioning can stay Pending due to CSI/cloud storage capacity or topology.

**Never delete production PVCs to “free quota”** without evaluating data, reclaim policies, and backups. Distinguish `requests.storage` quota from PVs, CSI, and persistent StatefulSet data.

## 10. Lab: LimitRange Populates Defaults, ResourceQuota Gates Pod Creation

This lab uses **no dangerous workloads**, grants no ClusterRoleBindings, and runs no stress tests. Everything stays inside a test namespace `quota-admission-lab`, capped at **3 Pods** with BusyBox containers running `sleep`. Rejected requests use **`--dry-run=server`**, avoiding extra Pods and leaving shared namespace policies untouched.

### 10.1. Target Budget and Plan

| ResourceQuota Key | Hard |
| --- | ---: |
| `pods` | 3 |
| `requests.cpu` | 300m |
| `requests.memory` | 192Mi |
| `limits.cpu` | 600m |
| `limits.memory` | 384Mi |
| `count/deployments.apps` | 2 |

Planned steps:

1. Pod `defaulted` omits `resources` → LimitRange populates **50m/100m CPU** and **32Mi/64Mi memory** request/limit.
2. A test Pod requests **300m CPU** while 50m is used → server dry-run is rejected because creating it would reach 350m, exceeding hard 300m.
3. Deployment `two-workers` creates two Pods, each requesting **100m CPU/64Mi RAM** with limit **200m CPU/128Mi RAM**.
4. Totals after step 3: **3 Pods, 250m CPU requests, 160Mi memory requests, 500m CPU limits, 320Mi memory limits**.
5. A fourth Pod requests 50m/32Mi with limit 100m/64Mi. Resource sums exactly match hard caps, **yet Pod count would be 4 > 3** → rejected by quota.
6. Delete Pod `defaulted` in the lab to free budget, observe quota `used` updating, and optionally create Pod `fourth` to verify resources were freed.

**Note:** outcomes assume the lab namespace has **no extra quotas/policies**, admission supports LimitRange/ResourceQuota, and containers receive no injected sidecars. On clusters with default sidecar injection or stricter policies, quantities may differ; rely on actual `describe quota`/PodSpec output rather than escalating permissions.

### 10.2. Preflight

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i create namespaces
kubectl get namespace quota-admission-lab
kubectl get nodes
~~~

Proceed only when context points to an **approved test cluster**. `get namespace` returning `NotFound` before creation is normal. If the namespace already exists or belongs to someone else, **do not overwrite or delete it**: ask for another test namespace and update all references in the examples.

### 10.3. Create the Namespace

~~~bash
kubectl create namespace quota-admission-lab
kubectl -n quota-admission-lab get resourcequotas,limitranges
~~~

If you cannot create namespaces, ask the platform owner for a lab namespace via proper workflow. Do not ask for `cluster-admin` to run this exercise.

### 10.4. Apply ResourceQuota

Save `lab-quota.yaml`:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: sandbox-budget
  namespace: quota-admission-lab
spec:
  hard:
    pods: "3"
    requests.cpu: 300m
    requests.memory: 192Mi
    limits.cpu: 600m
    limits.memory: 384Mi
    count/deployments.apps: "2"
~~~

~~~bash
kubectl apply -f lab-quota.yaml
kubectl -n quota-admission-lab get resourcequotas
kubectl -n quota-admission-lab describe resourcequota sandbox-budget
~~~

Quota does not reserve node resources for you. It only caps namespace requests/limits and object counts via the API. If creating the quota is denied by organizational policy, stop the lab and consult the owner; do not modify quotas in other namespaces.

### 10.5. Apply LimitRange

Save `lab-limitrange.yaml`:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: quota-admission-lab
spec:
  limits:
    - type: Container
      min:
        cpu: 10m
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
      maxLimitRequestRatio:
        cpu: "4"
        memory: "4"
~~~

~~~bash
kubectl apply -f lab-limitrange.yaml
kubectl -n quota-admission-lab describe limitrange container-defaults
~~~

**Do not reorder the lab arbitrarily**: before LimitRange exists, ResourceQuota can reject Pods lacking requests/limits. The sequence is chosen to clearly show the link between defaulting and object admission.

### 10.6. Create a Pod Without Resources to Observe Defaults

Save `lab-defaulted.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: defaulted
  namespace: quota-admission-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      # Intentionally omits resources: LimitRange will populate defaults.
~~~

Run server-side dry-run first, then create the Pod if dry-run passes:

~~~bash
kubectl apply --dry-run=server -f lab-defaulted.yaml
kubectl apply -f lab-defaulted.yaml
kubectl -n quota-admission-lab get pod defaulted -o wide
kubectl -n quota-admission-lab get pod defaulted \
  -o jsonpath='{.spec.containers[0].resources}{"\n"}'
kubectl -n quota-admission-lab describe resourcequota sandbox-budget
~~~

Expected: the container receives `requests.cpu=50m`, `requests.memory=32Mi`, `limits.cpu=100m`, `limits.memory=64Mi`. The `get pod -o jsonpath` command inspects the **final post-admission PodSpec**, not the source file.

If quota `used` does not update immediately, allow controllers to converge and re-run the quota inspection command. Do not assume strictly synchronous updates after every API write.

### 10.7. Negative Test 1: CPU Requests Exceed Quota While Pod Count Has Room

Save `lab-too-much-cpu.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: too-much-cpu
  namespace: quota-admission-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 300m
          memory: 64Mi
        limits:
          cpu: 400m
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Run only:

~~~bash
kubectl apply --dry-run=server -f lab-too-much-cpu.yaml
~~~

Expected: ResourceQuota rejects it because `requests.cpu` currently has `used=50m` and the new request adds 300m → 350m > `hard=300m`, even though other metrics and Pod count still have room. This is an **admission quota rejection**, not `FailedScheduling`.

**Do not run `kubectl apply -f lab-too-much-cpu.yaml` without `--dry-run=server`.** If dry-run unexpectedly passes or returns another error, stop testing and inspect namespace quota usage, admission mutations, cluster version, and dry-run support; do not try to create an oversized Pod for real.

### 10.8. Two-Replica Deployment With Explicit Resources

Save `lab-deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: two-workers
  namespace: quota-admission-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: two-workers
  template:
    metadata:
      labels:
        app: two-workers
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: docker.io/library/busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["sh", "-c", "sleep 3600"]
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

~~~bash
kubectl apply --dry-run=server -f lab-deployment.yaml
kubectl apply -f lab-deployment.yaml
kubectl -n quota-admission-lab rollout status deployment/two-workers --timeout=180s
kubectl -n quota-admission-lab get deployment,replicaset,pods -o wide
kubectl -n quota-admission-lab describe resourcequota sandbox-budget
~~~

If the cluster has enough node CPU/memory and allows the image pull, both Pods can become Ready. If Pods stay `Pending`, **quota is not necessarily the issue**: check Pod Events/scheduler and distinguish it from ReplicaSet `FailedCreate`.

### 10.9. Calculate `used` After the Deployment

Assuming one `defaulted` Pod plus two Pods from the Deployment, with no sidecar injection or other workloads:

| Quota Key | Defaulted Pod | 2 Deployment Pods | Used | Hard |
| --- | ---: | ---: | ---: | ---: |
| `pods` | 1 | 2 | 3 | 3 |
| `requests.cpu` | 50m | 200m | 250m | 300m |
| `requests.memory` | 32Mi | 128Mi | 160Mi | 192Mi |
| `limits.cpu` | 100m | 400m | 500m | 600m |
| `limits.memory` | 64Mi | 256Mi | 320Mi | 384Mi |

**The first cap reached is `pods: 3/3`**; resource requests/limits still have spare room. `count/deployments.apps` is normally `1/2`, since this Deployment is one object even though it spawns two Pods.

### 10.10. Negative Test 2: Sufficient CPU/Memory Yet Too Many Pods

Save `lab-fourth.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: fourth
  namespace: quota-admission-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Run dry-run only while the three Pods already exist:

~~~bash
kubectl apply --dry-run=server -f lab-fourth.yaml
kubectl -n quota-admission-lab describe resourcequota sandbox-budget
~~~

Expected result: the **`pods`** quota rejects the fourth Pod. Checking requests/limits alone:

~~~text
CPU requests:    250m + 50m = 300m  (matches hard)
Memory requests: 160Mi + 32Mi = 192Mi (matches hard)
CPU limits:      500m + 100m = 600m  (matches hard)
Memory limits:   320Mi + 64Mi = 384Mi (matches hard)
Pod count:       3 + 1 = 4 > 3        (FAILS)
~~~

This proves **multiple quota dimensions are checked simultaneously**. Do not raise CPU/memory quotas when the real cap is `pods` hard, and vice versa.

### 10.11. Releasing Quota in the Lab

Only in your dedicated lab namespace, you can delete Pod `defaulted` to verify quota capacity releases:

~~~bash
kubectl -n quota-admission-lab delete pod defaulted --ignore-not-found=true
kubectl -n quota-admission-lab get pods
kubectl -n quota-admission-lab describe resourcequota sandbox-budget
~~~

Once the Pod is deleted and quota `used` reflects the change, you can **optionally** create Pod `fourth`:

~~~bash
kubectl apply --dry-run=server -f lab-fourth.yaml
kubectl apply -f lab-fourth.yaml
kubectl -n quota-admission-lab get pods -o wide
kubectl -n quota-admission-lab describe resourcequota sandbox-budget
~~~

Under expected lab conditions, Pod `fourth` takes the third slot and total requests/limits remain `250m/160Mi` and `500m/320Mi`, within hard limits. If it fails because quota has not converged or due to another admission rule, read Events/quota rather than repeatedly deleting Deployment Pods to force quota room.

### 10.12. Cleanup

Only once you confirm you created `quota-admission-lab` and it holds no one else's resources:

~~~bash
kubectl -n quota-admission-lab get pods,deployments,resourcequotas,limitranges
kubectl delete namespace quota-admission-lab
~~~

Deleting the namespace deletes all namespaced lab resources. The lab creates no PersistentVolumeClaims, LoadBalancer Services, or cluster-scoped objects, though image pulls and Pod scheduling still consume node/cloud resources while running; monitor quotas and cluster costs per policy before practicing.

## 11. Troubleshooting Along API → Controller → Scheduler → Runtime

### 11.1. Start From the Right Object and Namespace

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get resourcequotas,limitranges
kubectl -n <NAMESPACE> describe resourcequota
kubectl -n <NAMESPACE> describe limitrange
kubectl -n <NAMESPACE> get deployments,replicasets,pods -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Do not start with `kubectl top` when the error is **admission refusing to create Pods**. Read the exact API/ReplicaSet message; `top` only reports usage for already-created Pods/nodes when the metrics pipeline is available.

### 11.2. Read ReplicaSet Events When Deployment Lacks Pods

~~~bash
kubectl -n <NAMESPACE> describe deployment <DEPLOYMENT>
kubectl -n <NAMESPACE> get replicasets
kubectl -n <NAMESPACE> describe replicaset <REPLICASET>
~~~

Example message you may encounter:

~~~text
Warning  FailedCreate  replicaset-controller
Error creating: pods "web-..." is forbidden:
exceeded quota: team-budget,
requested: requests.cpu=200m,
used: requests.cpu=900m,
limited: requests.cpu=1
~~~

This is **Pod admission quota rejection**. The Deployment itself may have been created cleanly. Next steps: confirm quota `used/hard`, compute final resource requests and current Pod count; do not assume the Deployment controller is broken just because desired ≠ ready.

### 11.3. If the Pod Exists, Inspect the Scheduler

~~~bash
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl describe node <NODE_NAME>
~~~

Example:

~~~text
Warning FailedScheduling
0/4 nodes are available: 4 Insufficient cpu.
~~~

The Pod passed API admission and exists as an object, yet the scheduler cannot place it due to node allocatable vs. requests. You may need to:

- Adjust requests based on real measurements rather than under-declaring to “trick” the scheduler.
- Scale the node pool via platform procedures if an autoscaler is present.
- Inspect taints/tolerations, node affinity, topology spread, pod affinity/anti-affinity, and PVC topology.
- Check node reserved capacity, DaemonSet overhead, cloud quotas, and max node count.

**Raising ResourceQuota does not create physical CPU on nodes.** Conversely, expanding a node pool does not automatically expand ResourceQuota.

### 11.4. If the Pod Runs and Hits OOM or CPU Throttling

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.status.containerStatuses[*].lastState}{"\n"}'
kubectl -n <NAMESPACE> top pod <POD_NAME> --containers
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.spec.containers[*].resources}{"\n"}'
~~~

These are **runtime consumption/limit issues**, not directly ResourceQuota issues. Measure container memory usage, cgroup metrics, heap/caches, CPU throttling, and application SLOs. Adjust requests/limits in manifests via change control; if new needs exceed quota, plan quota **and** node capacity updates separately.

### 11.5. Diagnostic Table

| Symptom | Primary Layer | Likely Cause | Check |
| --- | --- | --- | --- |
| `must specify requests.cpu` | ResourceQuota/admission | Quota requires request; Pod lacks it/default | LimitRange, post-mutation PodSpec |
| `must specify limits.memory` | ResourceQuota/admission | Missing memory limit under limit quota | LimitRange `default`, container resources |
| `exceeded quota: requests.cpu` | ResourceQuota/admission | Total CPU requests exceed hard | `describe quota`, sum containers/init/overhead |
| `exceeded quota: pods` | ResourceQuota/admission | Accounted Pod count reached hard | `get pods`, quota used, terminating Pods |
| `exceeded quota: count/deployments.apps` | Object-count quota | Too many Deployment objects | `get deployments`, quota spec |
| `exceeded quota: requests.storage` | Storage quota | PVC request/resize exceeds cap | `get pvc`, storage quota |
| `maximum cpu usage per Container is ...` | LimitRange validation | Request/limit exceeds max | `describe limitrange`, Pod resources |
| `minimum memory usage per Container is ...` | LimitRange validation | Value below min | LimitRange, defaulting |
| `max limit to request ratio` | LimitRange validation | Limit/request ratio exceeds threshold | Per-container requests/limits |
| Deployment exists yet `readyReplicas` missing | Controller/Pod creation/scheduling/readiness | Quota reject, Pod Pending, image/startup | ReplicaSet Events, Pods |
| HPA desired grows while `readyReplicas` stalls | HPA + quota/scheduler | Max replicas exceed budget, nodes lacking | HPA, quota, ReplicaSet, nodes |
| Pod Pending with `Insufficient memory` | Scheduler | Node requests/affinity mismatch | Pod Events, node allocatable |
| Pod `OOMKilled` | Kubelet/runtime | Actual memory exceeds limit / node OOM | Container states, metrics |
| CPU throttling while namespace has quota left | Runtime | CPU limit too tight | CPU throttling metrics, latency |
| PVC Pending while `requests.storage` has room | CSI/provisioner/topology | StorageClass/cloud quota/topology/driver | PVC Events, StorageClass, CSI status |
| Rollout stuck when `maxSurge > 0` | Quota or scheduler | Missing headroom for surge Pod | Deployment strategy, quota, ReplicaSet |
| Pod blocked when sidecar is injected | Mutating admission + quota/LimitRange | Effective resources increased | Final PodSpec, webhook owners |
| Quota `used` does not drop right after delete | Async quota accounting/object lifecycle | Deletion incomplete or status lagging | `deletionTimestamp`, quota watch |
| BestEffort Pod unexpectedly has requests | LimitRange/defaulting | `defaultRequest` applied | PodSpec resources, LimitRange |
| Controller creates Job yet cannot create Pod | Object quota vs. Pod quota | Job object within quota, Pod create rejected | Job/Pod events, multiple quotas |

### 11.6. Read `status.used` Carefully

`status.used` reflects Kubernetes accounting. It may **not update instantaneously** because of controller/admission caches and object lifecycles; therefore:

- Do not estimate budget by counting YAML files in Git.
- Do not infer from `kubectl top` that quota `used` should have dropped.
- Inspect actual objects, `deletionTimestamp`, and overlapping quota objects.
- After deleting Pods/Jobs, wait for reconciliation before quota frees.
- Do not issue concurrent create bursts assuming every request reads one static snapshot; Kubernetes admission handles concurrency and quota updates per its own semantics.

### 11.7. Unequal Permissions Within a Namespace

ResourceQuota/LimitRange may be managed by **platform owners**, while developers can create Pods/Deployments without modifying quotas. That is sound design for multi-tenant clusters. If `kubectl apply resourcequota` returns `Forbidden`, do not switch to a shared `cluster-admin` kubeconfig; submit a budget-adjustment request backed by Pod requests, replicas, peaks, and rollout headroom.

## 12. Capacity Planning: From One Pod to Deployment and HPA Max

### 12.1. Computing Effective Pod Footprint

For a Pod with concurrently running regular containers, begin with:

\[
R_{cpu,pod}\approx\sum_{i=1}^{n}R_{cpu,container_i}
\]

\[
R_{mem,pod}\approx\sum_{i=1}^{n}R_{mem,container_i}
\]

Then incorporate **init containers (per effective resource rules), restartable sidecars, Pod overhead, and version-specific features**. The simple sum applies **only** to regular containers and is not sufficient for every Pod.

Example:

~~~text
App:
  requests.cpu = 200m
  requests.memory = 128Mi

Sidecar:
  requests.cpu = 50m
  requests.memory = 32Mi

Expected Pod (excluding init/overhead):
  requests.cpu = 250m
  requests.memory = 160Mi
~~~

### 12.2. Calculating Replica Capacity Under Current Quota

Assuming the namespace holds no other workloads:

~~~text
ResourceQuota.requests.cpu    hard=2
ResourceQuota.requests.memory hard=2Gi
ResourceQuota.pods            hard=10

Each Pod requests.cpu=250m, requests.memory=160Mi

By CPU requests:  floor(2000m / 250m) = 8 Pods
By memory:        floor(2048Mi / 160Mi) = 12 Pods
By pods count:    10 Pods

Effective limit across these three keys: min(8, 12, 10) = 8 Pods
~~~

This is an **estimated quota ceiling**, before considering CPU/memory **limits quotas**, other workloads, init/overhead, namespace quota scopes, rolling update headroom, scheduler/node capacity, or application SLOs. If `limits.cpu` runs out at 6 Pods, quota capacity is only 6 Pods even though requests allow 8.

### 12.3. Calculating Rolling Update Surge

For a Deployment with `N` replicas and integer `maxSurge: S`, Pods during a rolling update can temporarily reach roughly `N + S` per Deployment semantics. With percentage `maxSurge`, Kubernetes rounds **up** the allowed surge Pods from desired replicas.

Example:

~~~text
Deployment replicas: 6
maxSurge: 25% → ceil(6 × 0.25) = 2

Potential Pods during rollout ≈ 8
Pod request.cpu: 250m

Steady CPU request ≈ 6 × 250m = 1500m
Surge CPU request  ≈ 8 × 250m = 2000m
~~~

If ResourceQuota CPU requests `hard=1600m`, steady state runs fine, yet the **first surge Pod can be rejected by quota**. Fixes include increasing quota/node headroom, lowering `maxSurge`, or adjusting rollout strategy while respecting `maxUnavailable` and availability SLOs. Never manually delete traffic-serving Pods to “free quota” before evaluating downtime.

### 12.4. Budgeting for HPA `maxReplicas`

If HPA sets `minReplicas=3, maxReplicas=12` and each Pod requests 250m CPU:

~~~text
Steady at minReplicas: 3 × 250m = 750m
Scale to maxReplicas: 12 × 250m = 3000m
HPA max plus rollout may need additional maxSurge headroom
~~~

A namespace `requests.cpu` hard limit of 2 will **not suffice** for HPA max=12 even with no other workloads. Quotas should reflect the real approved budget; if the team is not granted 3 CPU requests due to cluster/node cost, redesign HPA max, per-Pod footprint, autoscaling signal, or the application before deploying.

### 12.5. Checking All Four Compute Resource Budgets

For CPU/memory quotas, minimal planning table:

| Metric | Per Pod | Expected Peak Pods | Budget Needed Before Headroom |
| --- | ---: | ---: | ---: |
| CPU requests | 250m | 8 | 2000m |
| Memory requests | 160Mi | 8 | 1280Mi |
| CPU limits | 500m | 8 | 4000m |
| Memory limits | 320Mi | 8 | 2560Mi |
| Pod count | 1 | 8 | 8 |

This is an arithmetic example, not a default recommendation. With init containers/overhead/sidecar injection or other workloads in the namespace, **recalculate from the effective PodSpec** rather than copying table numbers straight to production.

### 12.6. Quotas and the Scheduler Are Two Separate Capacity Tables

Every scaling decision must check **two levels**:

1. Namespace quota: do total object counts, requests/limits, and storage requests have budget?
2. Cluster capacity: does the scheduler have nodes matching node affinity, taints, topology, resources, and storage/network needs?

Even if both pass, the app can still be bottlenecked by databases, caches, queues, readiness, startup time, or networking. **Sufficient quota ≠ higher throughput; sufficient nodes ≠ data safety or met SLOs.**

## 13. Boundaries ResourceQuota Does Not Replace

### 13.1. ResourceQuota Is Per-Namespace, Not Hard Node Partitioning

ResourceQuota is by default a **namespaced policy**. Two namespaces each with a 4-CPU `requests.cpu` quota do not mean the cluster has 8 CPUs available or each namespace gets its own node. If the cluster has only 4 allocatable CPUs for workloads, both namespaces can create Pods up to their respective quotas while the scheduler decides which Pods fit onto nodes.

Stronger tenant isolation may require node pools, taints/affinity, admission controls, governed PriorityClass/preemption, platform-level tenant quotas, or dedicated clusters. Quotas are not a security boundary for networking, Secrets, or the Linux kernel.

### 13.2. Quotas Do Not Prevent Every DoS

Capping Pods/CPU/memory is insufficient if workloads can still:

- Generate excessive Kubernetes API requests or churn objects continuously.
- Write excessive stdout/stderr, pressuring log storage.
- Open floods of connections/DNS queries, saturating downstream services.
- Saturate network bandwidth or storage IOPS not directly capped by Pod resources.
- Misuse `hostPath`, GPUs/devices, cloud IAM, or network egress.

You also need **RBAC, Pod Security Standards, NetworkPolicy, API Priority and Fairness, workload concurrency controls, network policies, runtime/node resource monitoring, and cloud budgets**. Quotas are one piece of a multi-tenancy model, not the sole defense.

### 13.3. Quotas Do Not Guarantee Fair Sharing When Multiple Pods Run Simultaneously

Requests/limits, cgroup shares/quotas, Pod priority, QoS, node allocation, and cluster contention determine runtime behavior. ResourceQuota mainly blocks API objects/resource budgets from exceeding limits; it **does not continuously re-throttle processes** so that live namespace CPU stays equal to `requests.cpu hard`.

A namespace with CPU requests quota=1 can schedule Pods totaling 1 CPU request while carrying 2 CPU total limits or no limits (if policy permits). Actual CPU usage can exceed requests whenever nodes have spare capacity. That is **not inherently a quota bug**.

### 13.4. Quotas Do Not Scale Automatically with Time or Node Count

Scaling a node pool from 3 to 8 nodes **does not automatically raise** namespace quotas. Over-quota namespaces remain rejected. Conversely, shrinking a node pool or losing an Availability Zone does not automatically lower `hard` in ResourceQuota, so the API can still admit Pods that have nowhere to schedule.

### 13.5. Quotas Do Not Cap Total Cloud Spend

Even when Pod CPU/memory quotas cap declared requests, other items incur costs: LoadBalancer Services, PVCs/cloud disks, object storage, network egress, log retention, autoscaled nodes, or managed control planes. Enforce appropriate object/storage quotas and external cloud billing budget alerts.

### 13.6. Quotas Are Not Arbitrary Field-Level Admission Policies

ResourceQuota counts/accounts supported resources, yet cannot natively express:

~~~text
Allow images only from the internal registry
Allow only Service type ClusterIP
Forbid Pods from mounting Secret X
Require runtimeClassName=sandboxed
Allow only non-privileged containers
Allow patching only one field in a Deployment
~~~

Those rules require Pod Security Admission, ValidatingAdmissionPolicy/webhooks, and platform policy tooling. ResourceQuota is just one layer in the **admission policy stack**.

## 14. Case Study 1 — Deployment Applies Successfully Yet Some Replicas Never Appear

**Context:** a team has namespace quota `pods=6` and `requests.cpu=2`. Four existing Pods consume 1.2 CPU total requests. A new Deployment specifies four replicas, each requesting 300m CPU.

### Calculation

~~~text
Initial state:
  pods used = 4 / 6
  requests.cpu used = 1200m / 2000m

Deployment Pod #1:
  pods = 5, CPU requests = 1500m → within quota

Pod #2:
  pods = 6, CPU requests = 1800m → within quota

Pod #3:
  pods = 7 > 6 and CPU requests = 2100m > 2000m
  → quota rejects (both thresholds can cause rejection)

Pod #4:
  unless another Pod frees up, also rejected by quota
~~~

A Kubernetes controller may issue API requests in varying order due to concurrency; the arithmetic above illustrates the principle. **Result:** the Deployment object exists with `spec.replicas=4`, yet only a subset of Pods are created because of quota.

### Remediation

1. Read `ReplicaSet FailedCreate` and `describe quota`.
2. Distinguish `pods` quota from `requests.cpu`; here the third Pod **exceeds both caps**. Do not guess which single key appears in the error message; read the actual message.
3. Identify who owns the four existing Pods and whether any can be legitimately reclaimed.
4. If all four replicas are required, budget the new quota for **at least 8 Pods and 2.4 CPU requests**, before rollout headroom and sidecars.
5. Check node capacity/scheduler; raising quota does not guarantee nodes exist.
6. Roll out adjustments via owner/GitOps after approval, monitoring readiness and SLOs.

**Lesson:** never treat `kubectl apply deployment successful` as proof that quota admitted **all Pod replicas**.

## 15. Case Study 2 — LimitRange Defaults Make Requests Larger Than Expected

**Context:** locally, a Pod omitting `resources` runs fine. On the shared cluster, LimitRange fills CPU request=250m and memory request=256Mi per container. The Pod has a main app plus a sidecar added by a mutating webhook.

~~~text
Expected from main app YAML: "no requests declared"
Actual post-admission:
  app:   cpu 250m, memory 256Mi
  proxy: cpu 250m, memory 256Mi (if sidecar also receives defaults)
Pod:     cpu 500m, memory 512Mi
~~~

The team tries creating four Pods against a ResourceQuota of `requests.cpu=1`:

~~~text
2 Pods × 500m = 1000m (quota exhausted)
Subsequent Pods → ResourceQuota rejection
~~~

**Neither the scheduler nor runtime is consuming excess CPU**; defaulting combined with the sidecar doubled the declared footprint. Remediation:

- Inspect the **Final PodSpec** (if created), or run server-side dry-run / admission evaluation if blocked.
- Declare explicit requests matched to measured workload needs while obeying LimitRange min/max/ratio.
- Configure approved sidecar requests/limits rather than disabling injection against policy.
- Request justified quota increases if more capacity is genuinely needed, after checking the cluster.

**Lesson:** defaulting makes effective resource configuration differ from developer-authored YAML; quota evaluates **values after applicable admission mechanisms run**.

## 16. Case Study 3 — Quota Has Room, Yet Pods Stay Pending Due to Node Shortage

**Context:** namespace `analytics` has quota `requests.memory=16Gi`, `used=4Gi`. A new Pod requests 8Gi RAM; total 12Gi fits within quota. However, cluster nodes have at most 4Gi unrequested allocatable memory left on any single eligible node.

~~~text
ResourceQuota: 12Gi / 16Gi → Pod admitted by API
Scheduler: no node has 8Gi remaining by requests
Pod: Pending
Event: FailedScheduling / Insufficient memory
~~~

### Remediation

1. Do not raise memory quota because it is **not the bottleneck**.
2. Inspect Node allocatable, existing requests, node affinity/taints, and storage topology.
3. Choose an appropriate node instance type or lower memory requests **if benchmarks prove it safe**.
4. If the cluster uses a node autoscaler, check pool max size, cloud quotas, and instance availability.
5. Monitor Pod scheduling and startup; only once Pods are Ready is application capacity added.

**Lesson:** quota is a **necessary API admission check**, not a guarantee of **fit on a node**.

## 17. Case Study 4 — HPA Scales Replicas and Hits Quota

**Context:** an API service has HPA CPU target 60%, `maxReplicas=10`. Namespace CPU requests quota is 2 CPU. App + sidecar request 250m per Pod. Initially six Pods use 1500m; traffic spikes and HPA requests 10 Pods.

~~~text
HPA desired=10
Quota max by requests.cpu: floor(2000m/250m)=8 Pods
Deployment spec.replicas may rise to 10
ReplicaSet can create at most 8 Pods if no other workloads exist
~~~

If other workloads share the namespace, HPA may get fewer than 8 Pods. If `pods`/limits quotas are tighter, the ceiling hits even sooner.

### Lesson

HPA does not pre-reserve quota up to `maxReplicas`. In design, quotas need budget for peaks and rollouts, while HPA targets/behavior must account for node capacity, workload readiness, database bottlenecks, and cost. Never set unbounded `maxReplicas` or quotas just to survive peaks without capacity planning.

## 18. Case Study 5 — StatefulSet Cannot Scale Replicas Due to PVC Storage Quota

**Context:** a StatefulSet uses one 50Gi PVC per Pod. Two replicas currently exist, totaling `requests.storage=100Gi`. Namespace storage quota hard limit is 150Gi. The team scales from two to four.

~~~text
PVC ordinal #2 requests +50Gi → total 150Gi, admitted
PVC ordinal #3 requests +50Gi → total 200Gi, rejected by quota
~~~

The StatefulSet ends up missing Pods/PVCs; even admitted PVCs must still undergo storage provisioning and binding. Never delete older ordinal PVCs to free budget without a backup/retention plan; PVC data may hold database state.

**Lesson:** CPU/memory quotas are not everything. Stateful workloads also depend on **PVC object count and storage request budgets**, and persistent data must be managed separately.

## 19. Case Study 6 — Quota Fits Steady State Yet Blocks a Rolling Update

**Context:** Deployment `replicas=4`, each Pod requests 300m CPU, CPU requests quota hard=1200m. Four Pods consume all 1200m. The team updates the image, with Deployment `maxSurge=1`.

~~~text
Steady 4 Pods: 4 × 300m = 1200m / 1200m
Rolling update tries to create 5th Pod:
  5 × 300m = 1500m > 1200m
=> new Pod can be rejected by quota
~~~

If the strategy allows `maxUnavailable` to terminate old Pods first, the rollout may progress by freeing quota. Yet reducing old replicas can cause downtime if availability margin is thin.

### Options

- Reserve quota headroom for surge along with matching node capacity.
- Or choose a rollout strategy suited to availability needs and resource bounds.
- Check `progressDeadlineSeconds`, ReplicaSet Events, and ready/available replicas.
- Never solve this by randomly deleting production Pods manually.

**Lesson:** capacity planning must cover **temporary controller peaks during rollouts**, not steady state alone.

## 20. Quota Operations Runbook and Handling Quota-Increase Requests

### Step 1 — Identify Which Stage the Symptom Belongs To

Distinguish:

~~~text
API create/update rejected?
  → Admission, ResourceQuota, LimitRange, RBAC, validating policy.

Deployment exists yet Pods are missing?
  → Check ReplicaSet FailedCreate, quota, admission.

Pod exists yet stays Pending?
  → Check scheduler/node/storage constraints.

Pod Running yet crashes/OOMs/throttles?
  → Runtime limits, requests, app behavior.
~~~

Do not troubleshoot a `Forbidden: exceeded quota` error by restarting kubelets or scaling node pools. Likewise, never raise namespace quota to fix a container `OOMKilled` if the container's own limit remains too low.

### Step 2 — Read All Effective Quotas and LimitRanges

~~~bash
kubectl -n <NAMESPACE> get resourcequotas,limitranges
kubectl -n <NAMESPACE> describe resourcequota
kubectl -n <NAMESPACE> describe limitrange
~~~

Record each `hard/used`, scopes/`scopeSelectors`, `defaultRequest`/`default`/min/max/ratio values, and object-count resources. Ensure no overlapping quota still blocks requests after raising the first quota.

### Step 3 — Read the Effective PodSpec and Mutation Sources

Inspect the app, sidecars, init containers, RuntimeClass overhead, Pod-level resources if version-supported, per-container resource requests/limits, LimitRange defaulting, and admission injections. If a Pod is blocked by quota before existing, use **server-side dry-run on a test cluster** plus API/ReplicaSet messages to deduce its footprint; never create an unsafe Pod or strip security controls.

### Step 4 — Identify Which Resource Hits Its Ceiling First

Build a table:

| Quota Key | Current Used | Workload Delta | Projected Used | Hard | Fits? |
| --- | ---: | ---: | ---: | ---: | --- |
| `pods` | 8 | +3 | 11 | 10 | No |
| `requests.cpu` | 1600m | +600m | 2200m | 3 | Yes |
| `requests.memory` | 3Gi | +768Mi | 3.75Gi | 4Gi | Yes |
| `limits.cpu` | 3 | +1200m | 4.2 | 5 | Yes |
| `limits.memory` | 5Gi | +1536Mi | 6.5Gi | 8Gi | Yes |

In this example, **`pods`** is the bottleneck even though CPU/memory budgets have room. Numbers are illustrative and do not reflect a specific cluster. If sidecars/init containers exist, use the **effective delta** rather than naively multiplying main container `requests`.

### Step 5 — Check Downstream and Scheduler Capacity

Even when raising quota is justified, verify scheduler/node capacity, PVC/StorageClass provisioning, pod placement, node autoscalers/cloud quotas, app readiness, and downstream saturation. Never grant 100 CPU of quota just because HPA proposes 100 Pods if the cluster has only a few nodes and the database cannot handle that load.

### Step 6 — Account for Surge, HPA Peaks, and Concurrent Jobs

A budget should cover:

~~~text
Application steady-state demand
+ Approved HPA / traffic peaks
+ Rollout surge / temporary migration Pods
+ Sidecars / RuntimeClass overhead / init stages
+ CronJob/Job concurrency, retries, terminal retention
+ Other workloads in the namespace
+ A small headroom margin per risk and cost policy
~~~

Do not multiply current replicas with 0% reserve. Too tight a quota stalls rollouts; too large a quota lets tenants consume beyond intended cost budgets.

### Step 7 — Decide Whether to Change the Workload or the Quota

Appropriate choices include:

- **Lower overly high requests** backed by benchmarks and live CPU/memory usage; never under-declare just to “evade quota.”
- **Tune limits** if causing throttling/OOM, while evaluating quota, QoS, and cost.
- **Adjust rollout strategy** to reduce surge if availability allows.
- **Limit Job concurrency** or clean up obsolete Jobs/PVCs, without deleting production data recklessly.
- **Raise specific quota keys accurately** aligned with demand and tenant policy.
- **Expand node/storage capacity** if quota is not the bottleneck; sometimes both are needed.

### Step 8 — Manage Changes via Desired-State Source of Truth

ResourceQuota/LimitRange are usually managed by platform IaC/GitOps. Update the configuration source with owner, approval, rollout, and rollback. Temporary `kubectl patch resourcequota` edits can be overwritten by GitOps controllers or create drift; coordinate with owners during incidents before direct edits.

### Step 9 — Observe After Changing

~~~bash
kubectl -n <NAMESPACE> describe resourcequota
kubectl -n <NAMESPACE> get deployments,replicasets,pods -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> top pods --containers
~~~

Verify quota rejections stop, Pods are created, the scheduler places them, and Pods reach Ready; then verify latency/error SLOs. If enough Pods are Ready yet the app still fails, stop increasing quota by guesswork.

### Step 10 — Lower Quotas Carefully

Lowering `spec.hard` below current `used` **does not mean Kubernetes automatically deletes or evicts running Pods**. Under standard quota mechanics, existing objects remain while new creations or usage increases are blocked until usage drops below `hard`. Never treat lowering quota as a kill switch or immediate runtime CPU/memory reclamation tool.

To reclaim resources, follow the owner's lifecycle (scale down, drain, valid Job/PVC cleanup) while weighing availability and data retention. When `used` sits very close to `hard`, even a harmless rollout or update can hit rejection.

### Step 11 — Respect Permissions and Tenant Responsibility

Permissions to edit ResourceQuota/LimitRange or namespace policies belong to controlled admin/platform roles. Workload teams can inspect quotas/LimitRanges (per RBAC) and request adjustments via tickets with capacity calculations. Never use “escalate Kubernetes privileges” as a workaround for resource budgets.

### Step 12 — Review Periodically

Review quotas whenever:

- Enabling HPA/VPA or changing CPU/memory requests.
- Adding service mesh, telemetry, or security sidecars.
- Changing RuntimeClass, kernel/runtime overhead, or Pod-level resource features.
- Changing rollout `maxSurge`/`maxUnavailable`.
- Scaling StatefulSet replicas, resizing PVCs, or switching StorageClasses.
- Adding Jobs/CronJobs or raising parallelism.
- Node pool capacity, cost, or tenant counts change.
- New quotas/`scopeSelector`s or GitOps policies are updated.

## 21. Useful Dashboards and Alerts

| Category | Signal to Monitor | Purpose |
| --- | --- | --- |
| Quota | `used/hard` per resource | Know which key is nearing exhaustion |
| Quota | Used/Hard ratio and headroom | Alert before rollouts or scaling fail |
| Admission | `exceeded quota` and missing resource-field rejections | Catch API creation failures |
| LimitRange | Defaulting/validation errors | Catch manifests missing requests/limits or violating min/max/ratio |
| Controller | Deployment `spec.replicas` vs. `readyReplicas` | Detect desired state failing to converge |
| Controller | ReplicaSet `FailedCreate` events | Catch Pods failing to be created |
| Scheduler | Pod `Pending`/`FailedScheduling` | Distinguish node capacity/placement bottlenecks |
| Kubelet/runtime | `OOMKilled`, CPU throttling, memory/ephemeral pressure | Spot runtime/resource limit problems |
| HPA | Desired/current replicas, scaling conditions | Check whether autoscaling hits real capacity limits |
| Storage | PVC requests, Pending PVCs, CSI errors | Separate storage quota from backend capacity |
| Workload | Actual CPU/memory usage and SLOs | Right-size requests/limits accurately |
| Cost | Node hours, cloud storage, LoadBalancers, egress | Quota is not the entire billing budget |

An `80% used/hard` alert is meaningful only alongside **upcoming deltas**. With `hard=3 Pods`, `used=2` is 66.7% yet a Deployment wanting two more replicas already fails; with a 100-Pod quota and a +1 delta, 80% may not be urgent. Base alerts on **expected peak/rollout + policy lead time** rather than one generic percentage.

### 21.1. Monitoring “Quota Available Yet Replicas Not Increasing”

~~~text
HPA desiredReplicas increases?
  ↓
Deployment spec.replicas increases?
  ↓
ReplicaSet creates enough Pod objects?
  No → Admission/quota events.
  Yes
  ↓
Pods Scheduled/Running/Ready?
  No → Scheduler, image, CSI, readiness.
  Yes
  ↓
Service endpoints and application SLO improved?
  No → Networking, traffic distribution, downstream bottleneck.
~~~

Do not watch only `quota.used/hard` while ignoring `FailedCreate`. A workload may be **hitting quota continuously** in controller retries, firing alarms while operators only notice “the namespace still has spare actual CPU.”

## 22. Self-Check Questions

**1. How do ResourceQuota and LimitRange differ?**  
ResourceQuota caps **aggregate namespace budgets** per configured keys/scopes; LimitRange sets defaults/min/max/ratios for **individual containers, Pods, or PVCs** per policy.

**2. Namespace has 1 CPU of request quota left, while nodes have 0 CPU available per the scheduler. Can a Pod requesting 500m be created?**  
The Pod can be admitted by the API if quota and other admission rules allow, yet it will stay **Pending** if the scheduler finds no suitable node capacity.

**3. Nodes have 10 free CPUs, while `requests.cpu` quota has 200m left. Can a Pod requesting 500m be created?**  
Normally **rejected by ResourceQuota admission**, because the new request exceeds quota despite idle node CPU.

**4. Does `requests.cpu=100m` lock a container to at most 100m CPU?**  
No. Request is demand evaluated by the scheduler/accounting; containers can burst CPU above request when available and permitted by policy/limits.

**5. Does `limits.cpu=200m` mean the scheduler always reserves 200m CPU?**  
No. The scheduler normally uses **requests**, while limits govern runtime enforcement.

**6. Does `memory: 200m` mean 200MiB?**  
No. `m` is milli-units in quantity syntax; use `200Mi` or `200M` for memory.

**7. Is `ResourceQuota.used.requests.cpu` the sum of `kubectl top` CPU metrics?**  
No. `used` is **quota-accounted resource requests**, not utilization measured by the metrics pipeline.

**8. Why do Pods omitting `resources` sometimes still end up with requests/limits?**  
LimitRange defaulting or other admission/defaulting mechanisms may populate values. Inspect the post-admission PodSpec.

**9. A namespace has a `requests.cpu` quota, yet a Pod has no request and no defaults apply. What happens?**  
Admission can reject it for missing `requests.cpu` needed for quota accounting.

**10. LimitRange `max.cpu=500m`, `requests.cpu` quota has 2 CPU left. Can a container requesting 1 CPU be created?**  
No, if LimitRange enforces `max.cpu=500m`, even though aggregate quota has room.

**11. LimitRange sets `default` limit 500m and `defaultRequest` 50m with `maxLimitRequestRatio=4`. What is wrong?**  
Defaults produce a 10:1 ratio, exceeding 4; Pods receiving defaults can be rejected by policy.

**12. Does `count/deployments.apps=3` cap total Pod replicas at 3?**  
No. It counts **Deployment API objects**, not replicas; you still need Pod/CPU/memory quotas.

**13. `kubectl apply` on a Deployment succeeds, yet only 2/5 Pods exist. Why?**  
The Deployment object is admitted first, while the ReplicaSet creates Pods asynchronously. Pod creations may be rejected by quota/admission or Pods may fail to schedule/start/become Ready; check ReplicaSet Events.

**14. Does the `pods` quota count every `Succeeded`/`Failed` Pod forever?**  
Traditional `pods` quota counts **non-terminal** Pods; object-count quotas for Jobs/other objects have separate semantics and need proper lifecycle cleanup.

**15. Can you read CPU request from just the main container when a Pod has a sidecar?**  
No. Account for all regular containers, init container semantics, runtime overhead, and admission injections.

**16. Do sequential init containers simply add onto all regular containers?**  
No. Effective resource accounting typically takes the max between the regular sum and each init stage, with adjustments for native sidecars/overhead and version.

**17. Does a `requests.cpu=1` quota allow total CPU limits of 2 CPU?**  
Yes, unless blocked by a `limits.cpu` quota, LimitRange, or other policy; requests and limits are distinct budgets.

**18. Does HPA automatically increase ResourceQuota when CPU rises?**  
No. HPA changes desired replicas via the Scale API; Pod creations remain gated by quota and the scheduler.

**19. Why can editing `requests.cpu` change HPA CPU utilization even when live CPU usage does not change?**  
HPA CPU utilization divides CPU usage by **CPU request**, so altering the denominator changes the ratio.

**20. What effects can VPA increasing CPU requests trigger?**  
Pod replacements or resource updates may exceed quota or fail to fit nodes; HPA interactions and availability must also be checked.

**21. Why must you reserve quota headroom for `maxSurge`?**  
Deployments can create new Pods before removing old ones, temporarily raising resource requests and Pod counts.

**22. ResourceQuota has budget left, yet a PVC stays Pending. What could be the cause?**  
StorageClass, CSI provisioner, backend capacity, cloud quotas, topology, or mount constraints; `requests.storage` quota is only one layer.

**23. Does `requests.storage` quota measure actual file bytes used inside a PVC?**  
Not directly. It normally tracks **storage requested** by PVCs, not bytes written by applications.

**24. `pods` quota has 0 left while CPU quota has 500m left. Can a new Pod requesting 50m be created?**  
No, if Pod count reached `hard` within scope; all applicable quota keys must pass.

**25. Two ResourceQuota objects in one namespace: one allows a request, the other denies it. Does the request succeed?**  
No. Requests must satisfy **every applicable quota object**.

**26. Does `scope: Terminating` in ResourceQuota mean Pods with `deletionTimestamp`?**  
Do not interpret it that way. That scope matches **Pods with `activeDeadlineSeconds`** per quota semantics.

**27. Does a BestEffort Pod have `requests.cpu`?**  
Under traditional QoS classification, BestEffort has no CPU/memory requests or limits. Defaulting requests/limits can turn it into Burstable.

**28. Does Guaranteed QoS guarantee a Pod is never evicted?**  
No. Node pressure and other factors can still trigger eviction or disruption.

**29. Does a `requests.cpu=2` quota mean the node pool reserves 2 dedicated CPUs for the namespace?**  
No. ResourceQuota provides neither physical resources nor node isolation.

**30. When a Pod reports `OOMKilled`, is raising ResourceQuota the direct fix?**  
No. Inspect runtime memory limit, usage, app behavior, and node pressure; raising quota only helps if you need higher requests/limits and the old quota blocks them.

**31. When ReplicaSet reports `FailedCreate: exceeded quota`, should you debug `FailedScheduling` first?**  
No. The Pod was never created, so the scheduler has no Pod to schedule; inspect quota/admission errors first.

**32. Does lowering quota `hard` below `used` automatically delete running Pods?**  
No. Quotas do not automatically evict existing objects; subsequent creations or usage increases are blocked.

**33. Does `ResourceQuota` prevent all DoS, network, and billing abuses?**  
No. You also need network/egress controls, API rate controls, storage policies, cloud budgets, platform quotas, and monitoring.

**34. Why is `kubectl apply --dry-run=server` useful before creating a Pod?**  
It checks supported server-side validation/admission **without persisting objects**, safely catching many quota/LimitRange errors; however, it does not reserve quota or guarantee controllers can create all future replicas.

**35. If dry-run passes, is a real Pod guaranteed to be created and Ready?**  
No. Quota/node capacity can change between dry-run and create, and controllers/scheduler/registry/CSI/readiness can still fail.

**36. Why does a namespace containing both a CronJob and a Deployment easily hit quota at peak?**  
Job concurrency/retries can create Pods simultaneously with Deployment rollouts or HPA scaling, sharing the same scoped quota budget.

**37. What must you do before raising quota for a new service?**  
Compute effective resources per Pod, max replicas/concurrency/surge, existing `used`, PVC storage, node capacity, and cost/SLO impact; review and apply via owner/GitOps.

**38. Should you set requests ultra-low just to squeeze in more Pods?**  
Not if disconnected from real usage. Doing so overpacks nodes, skews HPA utilization, and increases latency, OOMs, and evictions.

**39. Does deleting a Deployment Pod always free quota long-term?**  
No. The Deployment/ReplicaSet controller can recreate a replacement Pod per desired state, continuing to consume budget; update desired workload state through proper channels.

**40. Why must you monitor both `quota.used/hard` and `readyReplicas`?**  
Quota shows admission headroom; `readyReplicas` shows actual serving capacity. Both metrics answer different questions.

## 23. Final Checklist and References

| Item | Verification Question or Checkpoint |
| --- | --- |
| Correct context/namespace? | `kubectl config current-context`, verified namespace |
| Complete ResourceQuotas? | List **all** quota objects, `spec.hard`, `status.used`, scopes |
| LimitRange understood? | `defaultRequest`, `default`, `min`, `max`, `maxLimitRequestRatio` |
| Explicit requests? | CPU/memory requests aligned with scheduler and HPA |
| Appropriate limits? | CPU throttling and memory OOM evaluated against SLOs |
| Sidecars/init accounted for? | Regular container sum, init stages, Pod overhead if present |
| Defaulting verified? | Final PodSpec or server-side dry-run |
| Pod count quotas? | Distinguish `pods` from `count/deployments.apps`/`count/jobs.batch` |
| Scope/quota overlap? | BestEffort/NotBestEffort, Terminating, PriorityClass, and overlapping quotas |
| QoS understood? | Guaranteed, Burstable, BestEffort; not an availability guarantee |
| Deployment has enough budget? | Desired replicas + `maxSurge` + update/retry headroom |
| HPA has room to scale? | `maxReplicas` × resource footprint, quota, and scheduler |
| VPA compatible? | Request changes, quota/scheduler/HPA side effects |
| Job/CronJob concurrency? | `parallelism`, retries, deadlines, and history/TTL |
| StatefulSet storage? | `volumeClaimTemplates`, PVC count, `requests.storage` quota, CSI |
| Node capacity? | Scheduler allocatable, taints/affinity/topology, node autoscaler |
| Multi-tenant risk? | Never mistake quota for security/network/kernel isolation |
| Admission errors? | `must specify`, `exceeded quota`, LimitRange validation |
| Controller errors? | ReplicaSet `FailedCreate`, Deployment spec vs. ready |
| Scheduling errors? | Pod Pending, `FailedScheduling`, node fit |
| Runtime errors? | `OOMKilled`, CPU throttling, ephemeral-storage evictions |
| Safe testing? | Dedicated namespace, `--dry-run=server` for rejection cases |
| Change management? | Owner, GitOps, quota headroom, staged rollout, rollback |
| Monitoring? | Used/Hard + `FailedCreate` + Pending + Ready + SLO + costs |
| Safe cleanup? | Never delete shared Pods/PVCs/namespaces to free quota |

Official references to verify against your **actual Kubernetes version, admission plugins, runtime, StorageClass, and cluster configuration**:

- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — quota resources, object counts, scopes, admission behavior.
- [Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — defaulting, min/max, and ResourceQuota policy interactions.
- [Configure CPU and Memory Quotas for a Namespace](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/quota-memory-cpu-namespace/) — hands-on CPU/memory quotas.
- [Configure Default CPU Requests and Limits](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/cpu-default-namespace/) — LimitRange CPU defaulting.
- [Configure Default Memory Requests and Limits](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/memory-default-namespace/) — LimitRange memory defaulting.
- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests, limits, scheduler, and runtime.
- [Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/) — Guaranteed/Burstable/BestEffort.
- [Pod Overhead](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-overhead/) — RuntimeClass overhead and resource accounting.
- [Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/) — runtime handlers and overhead.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — ReplicaSets, rolling updates, `maxSurge`/`maxUnavailable`.
- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — CPU requests, HPA replicas, and metrics.
- [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — scheduler constraints beyond quota.
- [Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — eviction under node resource pressure.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PVC/PV, storage requests, and provisioning.
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — dynamic provisioning and topology.
- [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — parallelism, deadlines, retries, and cleanup.
- [Priority and Preemption](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-priority-preemption/) — PriorityClass and scheduling effects.
- [API Dry Run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run) — server-side admission validation without persisting objects.

**Conclusion:** ResourceQuota checks **aggregate namespace budgets by keys/scopes**, while LimitRange can **default and validate per-object bounds** before Pods are evaluated against quota. CPU/memory `requests` drive the scheduler, HPA, and quota accounting; `limits` affect quota budgets and runtime enforcement, not a limit-sized scheduler reservation. A Deployment or HPA can update desired replicas cleanly yet see its ReplicaSet **rejected by quota when creating Pods**, while an admitted Pod can still sit `Pending` due to node shortage or get `OOMKilled` from its memory limit. To scale and update workloads safely, calculate **effective aggregate resources across app/sidecar/init/overhead, every quota's `hard/used`, HPA peak, rollout surge, Job concurrency, PVC storage, and node capacity**; verify with lab dry-runs, deploy via owned GitOps, and monitor from admission through Ready Pods and SLOs. **Raise quotas accurately only after confirming quota is the true bottleneck—never substitute quotas for capacity planning or multi-tenant security.**
