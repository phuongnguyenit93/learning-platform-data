# LimitRange: Setting Defaults and Per-Object Bounds

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners study Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and practice deploying, updating, monitoring, and troubleshooting workloads on a cluster following **desired state** and **safe operations**.

In the **Isolation and Quotas** chapter, this lesson focuses on the **`LimitRange`** API resource: a **namespaced** policy that enables Kubernetes to set **default CPU/memory requests and limits** while rejecting objects that violate **minimums, maximums, or limit-to-request ratios**. More than a YAML file setting a “quota,” `LimitRange` directly impacts how the scheduler places Pods, how HPA calculates CPU utilization, CPU throttling/OOM risks, and the application deployment experience.

After this lesson, you will be able to:

1. Explain what `LimitRange` is, the scope in which it applies, and why it is **different** from `ResourceQuota`.
2. Distinguish the three common `spec.limits[].type` values: `Container`, `Pod`, and `PersistentVolumeClaim`.
3. Understand `default`, `defaultRequest`, `min`, `max`, and `maxLimitRequestRatio`, and know which fields apply to each object type.
4. Calculate default CPU/memory values by hand, compare requests/limits against min/max, and detect limit/request ratios exceeding policy.
5. Describe the `LimitRanger` admission flow: **populating defaults when missing** and **validating/rejecting violating configurations** on applicable API operations.
6. Understand why a new policy **does not automatically modify existing Pods/PVCs**, and why multiple LimitRanges in the same namespace can make defaults unpredictable.
7. Analyze interactions with ResourceQuota, HPA/VPA, QoS, the scheduler, init containers, Pod overhead, PVCs/StorageClasses, and storage-class quotas.
8. Use `kubectl create --dry-run=server -o yaml` to inspect objects populated with default resources, and use intentionally invalid manifests to test admission denials **without creating real Pods/PVCs**.
9. Diagnose `minimum`, `maximum`, `maxLimitRequestRatio`, `exceeded quota`, Pod `Pending`, and inconsistent default configurations.
10. Design per-environment policies with clear ownership, canary testing, GitOps, and safe rollback.

> **Lab boundaries:** The lab creates only a dedicated namespace and a `LimitRange` with small bounds; all Pods/PVCs are submitted via **server-side dry-run**, without running real load or provisioning storage. Never alter LimitRanges/ResourceQuotas in production namespaces, run privileged Pods, escalate RBAC to bypass admission errors, or delete namespaces containing another team's data.

## 1. Why Does a Namespace Need a Per-Object Limit Policy?

Consider a cluster shared by multiple teams. Team A deploys an API with CPU request `50m`, Team B deploys a worker with memory request `32Mi`, and Team C forgets to declare `resources`. Without a policy:

- Containers lacking requests may be evaluated by the scheduler very differently from their actual needs.
- A single Pod may request excessive CPU/memory, making it hard for the scheduler to find a node or driving up costs.
- A container with an overly low limit can suffer CPU throttling or OOM under normal load.
- The same namespace accumulates inconsistent resource specs, making quotas and autoscaling hard to predict.
- A PVC may request more capacity than is reasonable for a sandbox environment.

`LimitRange` lets an organization define a **minimum resource contract** applied to objects inside a namespace.

Example policy for namespace `team-sandbox`:

```text
Each container:
  Default CPU request    = 100m
  Default CPU limit      = 200m
  Default memory request = 64Mi
  Default memory limit   = 128Mi
  Minimum CPU            = 50m
  Maximum CPU            = 500m
  Minimum memory         = 32Mi
  Maximum memory         = 512Mi
  Limit / request        <= 4, when applied

Each PVC:
  Storage request        from 100Mi to 2Gi
```

This is **not** a recommended configuration for every workload. A database, batch processor, or Java application with a large heap needs a tailored policy aligned with node capacity and SLOs.

### 1.1. Three Control Layers Commonly Work Together

```mermaid
flowchart TD
    A["Workload manifest\nPod / Deployment / PVC"]
    B["API server / LimitRanger\ndefaulting and per-object validation"]
    C["ResourceQuota admission\naggregate namespace budget"]
    D["Object persisted\nafter passing admission"]
    E["Scheduler / CSI / kubelet\nallocation and actual execution"]
    F["Metrics / HPA / VPA\nobservation and designed scaling"]
    A --> B --> C --> D --> E --> F
    B -. "Invalid" .-> X["API request rejected"]
    C -. "Exceeds quota" .-> X
```

This diagram shows the **conceptual** flow of related mechanisms; not every case executes steps in a single simple sequence. `LimitRanger` can default/validate objects; `ResourceQuota` applies namespace constraints; scheduler/CSI/kubelet act only once the required object is accepted.

### 1.2. LimitRange Does Not Set an Aggregate Namespace Budget

If a namespace has:

```text
Each container may request at most 500m CPU.
Deployment has 30 replicas.
```

The per-container policy can still accept **each 500m container** within bounds. Total CPU requests can reach:

```text
30 × 500m = 15 CPU
```

To control **total requests/limits**, Pod count, PVC count, and aggregate storage in a namespace, use **`ResourceQuota`**. Configuring LimitRange alone **does not stop** a team from creating many Pods that individually obey per-container limits.

### 1.3. A Namespace Is Not a Complete Security Boundary

LimitRange protects **resource policy**; it does not replace:

- Kubernetes RBAC and admission controls for ServiceAccounts/Pod privileges.
- Pod Security Admission and runtime policies.
- NetworkPolicy and cloud IAM.
- Node isolation, priority/preemption, and system resource reservations.
- ResourceQuota, Cluster Autoscaler, and observability.

A container with valid CPU requests/limits can still hold dangerous code or make unauthorized API calls if other layers are weak. Do not treat LimitRange as proof that a namespace is **completely isolated**.

## 2. What Resource Is `LimitRange`?

`LimitRange` is a core API object (`apiVersion: v1`) created **inside a namespace**. It holds a list of one or more `LimitRangeItem` entries under `spec.limits`. Each item sets constraints by `type`.

Structural example:

```yaml
# ILLUSTRATIVE ONLY; do not apply to a production namespace.
apiVersion: v1
kind: LimitRange
metadata:
  name: workload-resource-guardrails
  namespace: team-sandbox
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "500m"
        memory: "512Mi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
      maxLimitRequestRatio:
        cpu: "4"
        memory: "4"
    - type: PersistentVolumeClaim
      min:
        storage: "100Mi"
      max:
        storage: "2Gi"
```

Key fields:

| Field | Role | Key Reminder |
| --- | --- | --- |
| `metadata.namespace` | Namespace holding the policy | Does not apply cluster-wide automatically |
| `spec.limits[]` | List of rules by object type | May contain multiple items with different types |
| `type` | Selects `Container`, `Pod`, or `PersistentVolumeClaim` | Determines which object and resource fields are meaningful |
| `min` | Lowest allowed value for the corresponding resource | Applies to request/limit per type and enforcement rules |
| `max` | Highest allowed value | Prevents individual objects from requesting too much |
| `defaultRequest` | Default request for a **container** when omitted | Does not directly set total Pod/PVC requests |
| `default` | Default limit for a **container** when omitted | Does not mean “the node only allocates that much CPU” |
| `maxLimitRequestRatio` | Maximum limit/request ratio for supported resources | Needs a valid non-zero request denominator; does not replace quota |

You do not have to specify **all** fields. However, a policy whose defaults **conflict** with min/max/ratio can cause Pods omitting `resources` to be rejected immediately after defaulting.

### 2.1. Which Admission Plugin Enforces LimitRange?

The `LimitRange` API object only stores configuration. Applying it to Pods/PVCs is performed by the **`LimitRanger`** admission plugin on the API server.

When the plugin is enabled and a request matches:

1. Identify the namespace and relevant policy.
2. For containers missing corresponding requests/limits, apply declared defaults under supported conditions.
3. Validate `min`/`max`/`maxLimitRequestRatio` per applicable rules.
4. On violation, return an error and **reject the object**.

On managed clusters, this plugin is usually enabled, though actual behavior depends on version, distribution, and configuration. Do not assume LimitRange is active simply because the resource was created; verify using **server-side dry-run** and policy inspection.

### 2.2. LimitRange Applies Within Its Namespace, Not Across Namespaces

For example:

```text
Namespace team-a has LimitRange A.
Namespace team-b has LimitRange B.
Namespace kube-system has platform-specific policies.
```

A Pod in `team-b` **does not receive** defaults from `team-a`. Each namespace's policy must be managed according to its own requirements and ownership.

A `ClusterRole` or `ClusterRoleBinding` can grant permission to manage LimitRanges across multiple namespaces, yet **LimitRange itself remains namespaced**. There is no standard `kind: ClusterLimitRange` equivalent.

### 2.3. Not the Same as Runtime Throttling

`LimitRange` is an **admission-time policy**. The `resources.limits.cpu` values it defaults/validates are later enforced by the kubelet/container runtime when the Pod runs.

Distinguish:

```text
LimitRange:
  Governs which requests/limits are accepted when creating/modifying objects.

Scheduler:
  Evaluates requests to find a node with sufficient scheduled capacity.

Kubelet/container runtime:
  Enforces CPU quota/weights, memory limits, and runtime resource controls.
```

If an application suffers CPU throttling, investigate CPU usage/limits and real demand; editing LimitRange **does not directly change running Pods**.

## 3. Three LimitRangeItem Types

### 3.1. Type `Container` — Per-Container Policy

Most commonly used:

```yaml
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "500m"
        memory: "512Mi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
      maxLimitRequestRatio:
        cpu: "4"
        memory: "4"
```

Implications for multi-container Pods:

```text
Pod api-pod
  container app     → must satisfy Container LimitRange
  container sidecar → also evaluated under applicable policy
```

**Do not sum defaults for the whole Pod and assume that is each container's value.** Each container must meet the constraints; aggregate Pod resource calculation is a separate topic.

When a Pod has init containers, calculating **effective Pod requests/limits** must account for the init container model: it is not simply always the sum of all init + app containers. Native sidecars, Pod overhead, or Pod-level resources in newer versions add further nuances. Read the **actual post-admission Pod resource spec** for your Kubernetes version rather than multiplying every container by an unverified formula.

### 3.2. Type `Pod` — Pod-Level Resource Limits

Another LimitRangeItem can set min/max bounds on aggregate Pod resources:

```yaml
spec:
  limits:
    - type: Pod
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "2"
        memory: "2Gi"
```

This is a **Pod-level check**. For Pods containing only regular concurrently running app containers, you can think of the sum of their CPU/memory requests/limits. However:

- With init containers, effective Pod resources must account for init stages.
- With Pod overhead/runtime classes, overhead is added under scheduling/quota accounting.
- Pod-level resource declarations (if supported by API/version) have their own semantics.
- Kubernetes versions/distributions may differ in enforcement details.

**Always test on the target cluster** when combining `type: Pod` with `Container` or using init/native sidecar workloads. Do not assert that every Pod's effective request is `sum(containers)` without checking these factors.

### 3.3. Type `PersistentVolumeClaim` — Per-PVC Storage Bounds

Example:

```yaml
spec:
  limits:
    - type: PersistentVolumeClaim
      min:
        storage: "100Mi"
      max:
        storage: "2Gi"
```

When a client requests:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: reports
  namespace: team-sandbox
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: "1Gi"
```

`1Gi` lies between `100Mi` and `2Gi`, so it **satisfies LimitRange's storage constraint**; the PVC still must pass other validation/admission, StorageClass/provisioner checks, and cluster storage permissions.

If `requests.storage` is changed to `3Gi`:

```text
3Gi > max.storage 2Gi
→ API request may be rejected by LimitRanger.
```

Notes:

- PVC requests are **not filled in by Container `defaultRequest`**.
- `LimitRange` storage does not replace `StorageClass`, `PersistentVolume`, `CSI driver`, or namespace storage quota.
- An accepted PVC is not guaranteed to be `Bound` or provisioned.
- A PVC `max` limit does not control the **number of PVCs**; use ResourceQuota for that.

### 3.4. Support Matrix to Remember

| Item Type | Target | Meaningful Fields | Example |
| --- | --- | --- | --- |
| `Container` | Per-container resources | `min`, `max`, `default`, `defaultRequest`, `maxLimitRequestRatio` | 100m default CPU request, 500m max CPU limit |
| `Pod` | Effective Pod-level resources | `min`, `max`, and API/version-supported constraints | Pod must not exceed 2 CPU |
| `PersistentVolumeClaim` | PVC storage request | `min.storage`, `max.storage` | Each PVC from 100Mi to 2Gi |

Do not copy all fields into every item type without verifying the **API schema and LimitRanger behavior**. YAML acceptance does not prove a field carries the exact semantics the policy designer intended.

## 4. Understanding `default` and `defaultRequest` Through Hand Calculations

Suppose the namespace `LimitRange` specifies:

```yaml
defaultRequest:
  cpu: "100m"
  memory: "64Mi"
default:
  cpu: "200m"
  memory: "128Mi"
```

### 4.1. Container Declares No Resources

Input manifest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-resources
  namespace: team-sandbox
spec:
  containers:
    - name: api
      image: busybox:1.36
      command: ["sleep", "60"]
```

In a cluster with LimitRanger enabled and no interfering mutations, the post-admission Pod object may look like:

```yaml
# ILLUSTRATIVE EXCERPT of resources AFTER ADMISSION
spec:
  containers:
    - name: api
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "200m"
          memory: "128Mi"
```

**Kubernetes does not rewrite your Deployment/Git file on disk.** This mutation occurs on the API object during admission. Actual Pods may also contain fields added by other mutating webhooks/defaulting.

### 4.2. Container Declares Only Request

Input:

```yaml
resources:
  requests:
    cpu: "150m"
    memory: "96Mi"
```

If limits are omitted and `default` is present in LimitRange, defaults can be added:

```yaml
resources:
  requests:
    cpu: "150m"
    memory: "96Mi"
  limits:
    cpu: "200m"
    memory: "128Mi"
```

Here request/limit remain valid since `request <= limit`. If the user sets CPU request to `400m` while default CPU limit is only `200m`, the object can be **invalid** because request exceeds limit; LimitRange **does not promise to raise the limit to match the request**. Inspect admission output and set both requests and limits deliberately.

### 4.3. Container Declares Only Limit

Input:

```yaml
resources:
  limits:
    cpu: "300m"
    memory: "256Mi"
```

If LimitRange provides `defaultRequest`, it can add default CPU/memory requests:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "64Mi"
  limits:
    cpu: "300m"
    memory: "256Mi"
```

If there is **no** matching `defaultRequest`, Kubernetes has a mechanism that defaults request from limit in certain cases where request is omitted and no other defaulting applies. Therefore, to keep policy behavior clear, specify **both `default` and `defaultRequest`** appropriately and verify via server-side dry-run.

### 4.4. Container Declares Both Explicitly

Input:

```yaml
resources:
  requests:
    cpu: "200m"
    memory: "128Mi"
  limits:
    cpu: "400m"
    memory: "256Mi"
```

Defaults **do not overwrite developer-declared values**. `LimitRanger` validates compliance against `min`/`max`/ratio instead of replacing declared requests/limits with defaults. Other mutating policies may behave differently, so inspect the **actual Pod** when debugging.

### 4.5. Defaults Decision Table

| Submitted Container | `defaultRequest` | `default` | Basic Outcome |
| --- | --- | --- | --- |
| Missing request and limit | Present | Present | Populates both requests and limits from policy |
| Has request, missing limit | Present | Present | Keeps declared request, populates missing limit |
| Missing request, has limit | Present | Present | Populates missing request, keeps declared limit |
| Has both request and limit | Present | Present | Keeps declared values, checks constraints |
| Missing request, has limit | Absent | Absent | Kubernetes limit-to-request defaulting may apply per API semantics |
| Missing request and limit | Absent | Absent | No defaults from this LimitRange |

**This table shows the basic single-policy model.** Multiple LimitRanges, admission webhooks, Pod-level resource fields, or other API configurations can produce different concrete outcomes.

## 5. CPU, Memory, and Resource Quantities: Read Accurately Before Capping

### 5.1. CPU Is Measured in Cores/Millicores

```text
1 CPU      = 1000m
500m       = 0.5 CPU
250m       = 0.25 CPU
100m       = 0.1 CPU
50m        = 0.05 CPU
```

Example with default CPU request `100m`, limit `200m`:

```text
request = 100m = 0.1 CPU
limit   = 200m = 0.2 CPU
limit/request = 200/100 = 2
```

This does not mean “the app always uses 0.1 CPU.” Request is a scheduling/reservation and CPU-share signal; actual CPU usage varies with load. CPU limit can cause **throttling** if the container tries to use more CPU than allotted within a throttling period.

### 5.2. Memory Uses Binary and Decimal SI Suffixes

Common suffixes:

| Notation | Meaning | Example |
| --- | --- | --- |
| `Ki` | Kibibyte (1024 bytes) | `1024Ki = 1Mi` |
| `Mi` | Mebibyte (1024 Ki) | `64Mi` |
| `Gi` | Gibibyte (1024 Mi) | `1Gi = 1024Mi` |
| `M` | Megabyte, decimal | `64M` differs from `64Mi` |
| `G` | Gigabyte, decimal | `1G` differs from `1Gi` |

Example:

```text
memory request = 64Mi
memory limit   = 128Mi
limit/request  = 128/64 = 2
```

**Unit error warning:** `400m` in a `memory` field means **0.4 byte in decimal SI units**, not `400Mi`. Such a value is unintended and may be rejected by validation/schema. Always use `Mi/Gi` explicitly for memory/storage unless you have a specific reason.

### 5.3. CPU and Memory Do Not Share the Same Runtime Enforcement

- Exceeding **CPU limit** usually results in throttling; a container is not simply killed for trying to use more CPU.
- Exceeding **memory limit** can result in an OOM kill, or eviction under node memory pressure per Kubernetes rules.
- Memory requests influence scheduling and eviction prioritization; they do not guarantee sufficient memory under every failure mode.
- CPU requests influence scheduling and CPU shares/weights; they do not force CPU usage to stay equal to request.

LimitRange only governs **declared/defaulted** values; it does not replace measuring latency, GC, working set, OOMs, and application saturation.

## 6. `min`, `max`, and `maxLimitRequestRatio`

### 6.1. Min and Max Are Not Defaults

Suppose:

```yaml
min:
  cpu: "50m"
  memory: "32Mi"
max:
  cpu: "500m"
  memory: "512Mi"
```

A container whose request/limit is below `min` or above `max` per the corresponding checks can be **rejected**. LimitRanger does not “clamp down to 500m” a `700m` limit like an autoscaler might; it returns an error so the caller fixes the request.

Example:

```text
CPU request = 600m
CPU limit   = 800m
CPU max     = 500m

→ exceeds max; admission must reject per rule.
```

For memory:

```text
memory request = 16Mi
memory limit   = 64Mi
memory min     = 32Mi

→ request below min; should not be accepted if corresponding check applies.
```

Do not conflate `min` with `defaultRequest`: `min` defines a **validation threshold** and does not automatically populate missing requests.

### 6.2. What Is the Limit/Request Ratio?

`maxLimitRequestRatio` caps the ratio between **limit** and **request** for an applicable resource.

Example:

```yaml
maxLimitRequestRatio:
  cpu: "4"
  memory: "4"
```

When a container has:

```text
CPU request = 100m
CPU limit   = 400m
Ratio       = 400m / 100m = 4

→ ratio = 4, equal to maximum → passes ratio check.
```

If:

```text
CPU request = 100m
CPU limit   = 500m
Ratio       = 500m / 100m = 5

→ ratio = 5 > 4 → rejected by ratio policy.
```

`500m` does not exceed `max.cpu: 500m`, yet **it still violates the ratio**. These are two **independent** constraints: both absolute bounds and relative ratio bounds must be satisfied.

### 6.3. Memory Ratio Must Also Be Checked

Example:

```text
Memory request = 64Mi
Memory limit   = 512Mi
Ratio          = 512 / 64 = 8
Allowed max ratio = 4

→ exceeds ratio, even though limit = max.memory (512Mi).
```

Ratio caps prevent Pods from declaring **tiny requests** to schedule easily while claiming **huge limits**. However, ratio caps do not guarantee node capacity or make memory overcommit safe.

### 6.4. What If Request Is 0 or Omitted?

The limit/request ratio requires a meaningful denominator. When `maxLimitRequestRatio` is set, configurations omitting request/limit or leaving values that make the ratio undefined can be rejected at admission depending on the case and defaulting. **Do not assume leaving request blank is always valid**; design `defaultRequest`, `default`, `min`, and ratio as a coherent policy and test it.

In namespaces with quotas, omitting requests/limits can also trigger ResourceQuota rejection before workloads ever run if no suitable defaults apply.

### 6.5. Hand-Calculating Cases

Suppose:

```text
min.cpu = 50m
max.cpu = 500m
defaultRequest.cpu = 100m
default.cpu = 200m
maxLimitRequestRatio.cpu = 4
```

| Request | Limit | Ratio | Per min/max | Per ratio | CPU Conclusion |
| ---: | ---: | ---: | --- | --- | --- |
| `100m` | `200m` | 2 | Valid | Valid | Valid |
| `200m` | `500m` | 2.5 | Valid | Valid | Valid |
| `100m` | `500m` | 5 | Valid | **Exceeds 4** | Rejected |
| `600m` | `800m` | 1.33 | **Exceeds max** | Valid | Rejected |
| `25m` | `100m` | 4 | **Below min** | Valid | Rejected |
| `200m` | `150m` | 0.75 | Within bounds | Invalid because limit is lower than request | Invalid object |

**Beware the last row:** API constraints on requests/limits must also be valid, not merely min/max/ratio. A checklist that only checks `maxLimitRequestRatio` is insufficient.

### 6.6. Do Not Pick One Ratio Formula for Every Workload

- CPU-heavy batch jobs have bursty CPU profiles unlike steady services.
- JVMs need memory headroom for heap, native memory, GC, and OOM margin.
- Sidecars/agents have different resource profiles than app containers.
- Dev sandbox namespaces have different cost goals than production.
- CPU throttling can hurt latency without ever hitting a memory limit.

Choose min/max/ratio based on **measurements and SLOs**, with a reviewed exception path rather than forcing every team onto identical numbers.

## 7. LimitRange vs. ResourceQuota: Per-Object or Namespace Total?

The two mechanisms are frequently deployed together but solve **two different problems**.

### 7.1. Comparison Table

| Question | LimitRange | ResourceQuota |
| --- | --- | --- |
| Scope | Within **one namespace** | Within **one namespace** |
| Unit of control | Container, Pod, PVC, and supported resource fields | Aggregate namespace resource consumption / object counts |
| Populates default requests/limits? | Yes, for `Container` via `default`/`defaultRequest` | **Not** a defaulting mechanism |
| Caps a single container's CPU request? | Can use `Container` `max.cpu` | Quota caps **total `requests.cpu`** |
| Caps total CPU requests across all Pods? | Not directly via one per-container rule | Uses `requests.cpu` |
| Caps total Pod count? | No | Uses `pods` or applicable count quota |
| Caps the size of one PVC? | `PersistentVolumeClaim` `min.storage`/`max.storage` | Total `requests.storage` and PVC count, optionally scoped by StorageClass |
| Handling when request violates policy | API admission can reject | API admission can reject |
| Does policy change rewrite old Pods? | No | No; quota gates requests/usage, does not auto-resize |

### 7.2. Example Namespace Quota

Suppose a ResourceQuota:

```yaml
# ILLUSTRATIVE, do not apply to production.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-sandbox
spec:
  hard:
    requests.cpu: "4"
    limits.cpu: "8"
    requests.memory: "8Gi"
    limits.memory: "16Gi"
    pods: "20"
    persistentvolumeclaims: "8"
    requests.storage: "20Gi"
```

Meaning:

- Total namespace CPU requests cannot exceed **4 CPU** per resource quota accounting.
- Total CPU limits cannot exceed **8 CPU**.
- Caps total memory requests/limits and Pod/PVC counts.
- Total requested PVC storage cannot exceed **20Gi**.

A LimitRange can block **a single container** requesting `900m` if `max` is `500m`, even when ResourceQuota has room left. Conversely, a container requesting `100m` that passes LimitRange can still be blocked by ResourceQuota if the namespace is out of CPU quota.

### 7.3. Why `defaultRequest` Affects ResourceQuota

Suppose namespace quota:

```text
requests.cpu hard = 2 CPU
requests.cpu used = 1.8 CPU
remaining         = 0.2 CPU
```

A Pod has **two containers**, neither declaring CPU requests. With a Container LimitRange:

```text
defaultRequest.cpu = 150m / container

2 containers × 150m = 300m = 0.3 CPU
```

The Pod creation request exceeds remaining quota:

```text
1.8 CPU + 0.3 CPU = 2.1 CPU > 2 CPU quota
```

Thus, the Pod can be rejected by ResourceQuota admission **even though each container complies with LimitRange**.

**Do not lower `defaultRequest` just to squeeze Pods under quota** if real workloads need more CPU. Doing so causes scheduler oversubscription and slow applications. Analyze sizing, replica counts, and namespace budgets instead.

### 7.4. ResourceQuota Requiring Requests/Limits and the Role of Defaults

Certain quota configurations require Pods to specify requests or limits for tracked resources; when a container leaves them blank, admission can reject it unless defaulting supplies them.

LimitRange helps:

1. Establish a baseline of requests/limits for undeclared workloads.
2. Reduce quota errors caused by missing resource fields in such configurations.
3. Ensure a minimum signal so the scheduler reserves approximate capacity.

Yet defaults have a downside: developers may **not notice their Git manifests lack resources** because the API silently populates them on Pod creation. In production, organizations commonly require explicit resources in the source of truth while keeping LimitRange as a **safety net**.

### 7.5. Storage Quota Differs from PVC Size Limits

Example:

```text
LimitRange PVC max.storage = 2Gi
ResourceQuota requests.storage = 10Gi
ResourceQuota persistentvolumeclaims = 5
```

- A PVC asking for `3Gi`: exceeds **LimitRange**.
- Five PVCs of `2Gi` each: total `10Gi` and 5 PVCs—satisfies these constraints absent other policies.
- A sixth PVC of just `100Mi`: can exceed **PVC count quota**.
- An accepted `1Gi` PVC does not guarantee a compatible StorageClass/CSI driver/PV exists.

This illustrates how **count and aggregate size limits** differ from **per-PVC size limits**.

## 8. Effects on Scheduler, HPA, VPA, and QoS

### 8.1. Defaults Change the CPU Requests Used by the Scheduler

Suppose a Deployment has 10 replicas, one container per Pod, previously omitting CPU requests. When LimitRange injects `100m`:

```text
10 Pods × 100m = 1000m = 1 CPU requests
```

The scheduler uses requests to check fit against node allocatable capacity. If policy later raises `defaultRequest.cpu` to `500m`, **newly created Pods** can request more CPU, while the 10 existing Pods do not change automatically.

During a rolling update, you may temporarily see:

```text
Old Pod: CPU request = 100m
New Pod: CPU request = 500m
```

If the node pool lacks capacity for the new Pods, the Deployment rollout can slow down or Pods can stay Pending with `FailedScheduling`, even though the LimitRange policy is valid.

### 8.2. CPU HPA Utilization Uses Request as Its Denominator

CPU HPA `averageUtilization` is **not** % of node CPU. In the basic case:

```text
CPU utilization = observed CPU usage / CPU request × 100%
```

Example:

```text
Pod actually uses 80m CPU.
LimitRange default request = 100m.
CPU utilization = 80/100 = 80%.

If new Pods have request = 200m and still use 80m:
CPU utilization = 80/200 = 40%.
```

HPA may propose a **different replica count** simply because the denominator changed. That is why changing LimitRange defaults must be treated as a **policy change impacting autoscaling**, not a harmless YAML edit.

### 8.3. VPA and LimitRange Can Disagree

Vertical Pod Autoscaler (VPA) can recommend higher requests to reflect actual usage. However, if the namespace Container LimitRange has:

```text
max.cpu = 500m
VPA CPU recommendation = 900m
```

New/recreated Pods updated by VPA may be **rejected for exceeding LimitRange**, depending on how VPA applies requests/limits and cluster version/state.

Similarly, VPA lowering requests too far can violate `min` or `maxLimitRequestRatio` if limits stay high. When using VPA, coordinate:

- VPA per-container `resourcePolicy.minAllowed/maxAllowed`.
- Namespace LimitRange min/max/default/ratio.
- Remaining ResourceQuota for Pod counts and new request totals.
- HPA metric types, avoiding controllers automatically altering HPA's CPU utilization denominator.
- Scheduler/node capacity and PodDisruptionBudgets with VPA update modes.

Do not raise `max` unboundedly just to accept VPA recommendations.

### 8.4. QoS Class Is Not Derived from a Single Field

Kubernetes classifies Pods as **Guaranteed**, **Burstable**, or **BestEffort** based on requests/limits and corresponding QoS rules.

Example defaulted container:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "64Mi"
  limits:
    cpu: "200m"
    memory: "128Mi"
```

For a regular Pod with only this container, request differs from limit so the Pod is usually **Burstable**, not Guaranteed. To achieve Guaranteed under applicable conditions across all relevant containers/resources, CPU/memory requests and limits must be declared strictly equal.

**Warning:** QoS alone does not determine every eviction outcome; Pod priority, node pressure, usage relative to requests, and other mechanisms also matter. LimitRange defaults can change the QoS class of **new Pods**, but modifying LimitRange will not switch the QoS of running Pods.

### 8.5. CPU Throttling and Memory OOM

If the default CPU limit is too low:

```text
default.cpu = 100m
App needs 400m CPU burst at peak
```

The container can experience CPU throttling, increasing latency and backlog even if CPU request is modest. If the memory limit is too low, the Pod can be `OOMKilled`. Never treat `default` as a “safe limit for the application”; it is merely a policy value that must be verified via telemetry.

### 8.6. Image Pull or Readiness Failures Are Not LimitRange Violations

If a Pod **already exists in the API** with `ImagePullBackOff`, `CrashLoopBackOff`, `FailedMount`, or `FailedScheduling`, the Pod creation request already passed applicable admission checks. Investigate kubelet/runtime/scheduler/CSI/app first; do not blame LimitRange for every non-Ready state.

Conversely, if a ReplicaSet has a `FailedCreate` Event citing a LimitRange violation, **the Pod was never created**. Fixing the PodTemplate resources or owned policy is the right path.

## 9. New LimitRanges Do Not Change Old Objects

### 9.1. Admission Is Not a Self-Resizing Reconciliation Loop

Timeline:

```text
Day 1: Pod A created with request 50m, limit 100m.
Day 2: Admin applies LimitRange defaultRequest=150m, default=300m.
Day 3: Pod A still has requests/limits from the old spec.
Day 4: Deployment creates new Pod B; Pod B can receive the new defaults.
```

This creates **temporary workload heterogeneity** during rollouts:

- Old and new replicas carry different resource requests.
- HPA computes utilization from each Pod's **actual** requests.
- The scheduler evaluates new Pods against the larger requests.
- Pod count stays constant yet quota `used` can shift during scale/recreate.

If an organization wants new defaults applied across the entire workload, the owner must perform a **controlled rollout/recreate**, rather than editing LimitRange and expecting old Pods to update themselves.

### 9.2. Fixing LimitRange Does Not Roll Back Already-Mutated Pods

If a bad admission default gave new Pods a `50m` CPU limit and you then fix LimitRange to `200m`:

```text
Existing Pods:
  resources.limits.cpu remains 50m (unless resources are updated via
  a supported mechanism with appropriate permissions/config).

New Pods:
  new default can be 200m.
```

Certain Kubernetes versions support in-place Pod resizing under specific conditions/limits, yet **changing a LimitRange does not automatically trigger resizing**. Do not run bulk `kubectl edit pod` in production without checking API/version support, owning controllers, and availability.

### 9.3. Old PVCs Do Not Shrink or Expand When LimitRange Changes

If a new PVC LimitRange `max` is lower than the requested size of an already-Bound PVC:

- The old PVC does not automatically shrink to the new max.
- Subsequent **PVC updates/expansions** may be checked against current admission/policy; clusters/CSI also have StorageClass and online/offline expansion rules.
- Changing LimitRange cannot be used to reclaim already-provisioned storage.

Actual PV capacity and stored data must be governed through storage lifecycle, backup, and reclaim policies.

## 10. Multiple LimitRanges in One Namespace: An Unpredictable Trap

### 10.1. Two Policies Both Setting Defaults

Suppose namespace `test` contains:

```text
LimitRange A:
  Container defaultRequest.cpu = 100m

LimitRange B:
  Container defaultRequest.cpu = 250m
```

Kubernetes **does not provide a stable precedence rule** to rely on when multiple LimitRanges define defaults. Kubernetes documentation notes that default selection across multiple LimitRanges **is not deterministic to depend on**.

Never design a scheme assuming:

```text
LimitRange A is named "00-defaults" so it always wins.
LimitRange B is named "99-overrides" so it applies only when A is absent.
```

YAML naming order or creation timestamps are not a conflict-resolution contract.

### 10.2. Different Constraints Can All Apply Simultaneously

Two LimitRanges can enforce incompatible min/max/ratio constraints:

```text
LimitRange A: max.cpu = 200m
LimitRange B: min.cpu = 300m
```

No CPU request/limit can simultaneously satisfy these conflicting rules for the target object. In practice this causes confusing admission errors, especially when a Pod receives defaults from one LimitRange and is then validated by another rule.

### 10.3. Governance Recommendations

- Prefer **one authoritative LimitRange** per resource group/namespace per platform design.
- If multiple LimitRanges are needed, document ownership, avoid overlapping defaults, and check for intersecting constraints.
- Track all LimitRanges in GitOps/IaC and alert on drift.
- Test with `kubectl create --dry-run=server -o yaml` after every policy change.
- Do not delete an unfamiliar LimitRange without checking its owner, inventory, and rollback plan.

### 10.4. Newly Provisioned Namespaces May Already Have Default Policies

A cluster may have controller/template automation that creates a LimitRange when provisioning a namespace. Adding your own policy “just to be sure” can create **multiple default sources**.

Before applying:

```bash
kubectl get limitranges -n YOUR_NAMESPACE
kubectl describe limitrange LIMITRANGE_NAME -n YOUR_NAMESPACE
```

If a policy already exists, inspect its owner and rules before adding another; do not assume a namespace is empty just because you didn't create a LimitRange yourself.

## 11. Policy Validity and Configuration Mistakes

### 11.1. Defaults Must Fall Within Min/Max

**Conflicting** example:

```yaml
# Counter-example, DO NOT APPLY.
spec:
  limits:
    - type: Container
      min:
        cpu: "200m"
      defaultRequest:
        cpu: "100m"
      default:
        cpu: "300m"
```

The policy's `defaultRequest` of `100m` is below `min.cpu: 200m`, causing containers omitting requests to be rejected during validation after defaulting.

**Redesigned**:

```yaml
# More consistent example.
spec:
  limits:
    - type: Container
      min:
        cpu: "100m"
      max:
        cpu: "500m"
      defaultRequest:
        cpu: "150m"
      default:
        cpu: "300m"
```

### 11.2. Defaults Must Satisfy Ratio

Unintended mismatch:

```text
maxLimitRequestRatio.cpu = 2
defaultRequest.cpu       = 100m
default.cpu              = 500m

default ratio = 500/100 = 5 > 2
```

Do not fix this by removing `maxLimitRequestRatio` without asking why the ratio exists. You can raise the default request to match demand, lower the limit, or pick an evidence-backed ratio.

### 11.3. Requests Cannot Exceed Limits

Counter-example:

```yaml
resources:
  requests:
    cpu: "400m"
  limits:
    cpu: "200m"
```

The object is invalid because CPU request exceeds CPU limit. If a manifest declares only request `400m` while LimitRange adds limit `200m`, the failure can surface **after mutation**, even though the input lacked a limit.

### 11.4. Unit Errors Have Major Impact

Example:

```text
cpu: "500"    = 500 CPU (not 500m)
cpu: "500m"   = 0.5 CPU
memory: "64M" = 64,000,000 bytes
memory: "64Mi"= 67,108,864 bytes
memory: "400m" does not mean 400Mi
```

Setting CPU max to `500` instead of `500m` allows objects to request massive resources. Use unit/schema tests and diff reviews for critical policies.

### 11.5. Syntactically Valid Values That Hurt SLOs

A LimitRange can pass API validation yet harm workloads:

- Default CPU request too high leaves Pods Pending due to node shortage.
- Default CPU limit too low causes throttling at peak.
- Default memory limit too low causes OOMs.
- PVC max too low starves databases of storage space.
- `maxLimitRequestRatio` too low prevents reasonable CPU bursting.
- `min` too high makes scale-out waste quota and money.

**Server dry-run validates admission policy**; it does not replace load testing, capacity planning, performance profiling, or storage sizing.

### 11.6. Other Policies Can Interfere

Even with a valid LimitRange:

- ResourceQuota can cap aggregate resources.
- Pod Security Admission can reject `securityContext`.
- Validating webhooks/CEL policies can require specific labels, registries, or requests.
- Other mutating webhooks can inject sidecars, changing total requests/limits.
- Namespace-specific operators may add annotations or other defaults.

So whenever you hit `Forbidden`, **read the verbatim API error** to pinpoint **which mechanism rejected it**, rather than tweaking LimitRange by guesswork.

## 12. Safe Lab: One LimitRange, Multiple Constraint Types, and Server-Side Dry-Run

### 12.1. Goals and Prerequisites

The lab demonstrates five scenarios:

1. A Pod **omitting resources** receives `defaultRequest`/`default` from `type: Container` at admission.
2. A container exceeding `max.cpu` is rejected.
3. A container within max yet having `limit/request > maxLimitRequestRatio` is still rejected.
4. A multi-container Pod can exceed `type: Pod.max.cpu` even when each individual container fits.
5. A `1Gi` storage PVC satisfies min/max bounds, while a `3Gi` PVC exceeds max and is rejected.

**Practice scope:**

- Run only in an approved sandbox/cluster.
- Use a dedicated namespace `limitrange-guardrail-lab` not owned by anyone else.
- Apply only **one new LimitRange** to the lab namespace; do not create other ResourceQuotas that could add noise.
- Use `kubectl create --dry-run=server` for Pods/PVCs; **create no real workload/storage resources**.
- Do not use production StorageClasses, mount real volumes, create LoadBalancer Services, or request large real resources.
- If the cluster enforces additional Pod Security/OPA/Kyverno/webhook policies, they may reject requests for reasons **unrelated to LimitRange**; read the error before concluding.
- Do not disable admission controls or request `cluster-admin` to run the lab.

Preflight:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get namespace limitrange-guardrail-lab
```

Only if the namespace name is unused and you are permitted:

```bash
kubectl create namespace limitrange-guardrail-lab
```

If a namespace with that name already exists and belongs to another team, **do not use or delete it**. Choose another unique name and update every `metadata.namespace` and command consistently.

Once the namespace is ready:

```bash
kubectl auth can-i create limitranges \
  -n limitrange-guardrail-lab
kubectl auth can-i create pods \
  -n limitrange-guardrail-lab
kubectl auth can-i create persistentvolumeclaims \
  -n limitrange-guardrail-lab

kubectl get limitranges \
  -n limitrange-guardrail-lab
kubectl get resourcequotas \
  -n limitrange-guardrail-lab
```

If the namespace already contains another LimitRange, **stop rather than adding overlapping defaults**. If you lack permission to create LimitRanges, ask the platform team for a managed lab namespace or do the hand-calculation exercises; do not escalate RBAC yourself.

### 12.2. Create the Lab LimitRange File

Save as `lr-lab-limits.yaml`:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: per-object-limits
  namespace: limitrange-guardrail-lab
  labels:
    lesson: limitrange-guardrails
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "500m"
        memory: "512Mi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
      maxLimitRequestRatio:
        cpu: "4"
        memory: "4"
    - type: Pod
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "1"
        memory: "1Gi"
    - type: PersistentVolumeClaim
      min:
        storage: "100Mi"
      max:
        storage: "2Gi"
```

Policy contract:

| Object | Rule |
| --- | --- |
| Container CPU | Request/limit within 50m–500m and max ratio 4 |
| Container memory | Constraints 32Mi–512Mi and max ratio 4 |
| Container defaults | Request 100m/64Mi, limit 200m/128Mi |
| Pod resources | CPU min 50m, max 1 CPU; memory min 32Mi, max 1Gi |
| PVC storage | From 100Mi to 2Gi |

Defaults satisfy min/max/ratio:

```text
CPU default ratio    = 200m / 100m = 2 <= 4
Memory default ratio = 128Mi / 64Mi = 2 <= 4
Single-container defaulted Pod:
  Effective CPU request/limit within 50m–1 CPU
  Effective memory request/limit within 32Mi–1Gi
```

Validate YAML against the API server, then apply **only to the lab namespace**:

```bash
kubectl apply --dry-run=server \
  -f lr-lab-limits.yaml

kubectl apply -f lr-lab-limits.yaml

kubectl get limitrange per-object-limits \
  -n limitrange-guardrail-lab -o yaml

kubectl describe limitrange per-object-limits \
  -n limitrange-guardrail-lab
```

If apply fails due to RBAC/validation, stop and record the cause; **do not modify production policies**.

### 12.3. Test A — Container Missing Resources: Mutation

Create `lr-lab-pod-defaults.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lr-defaults
  namespace: limitrange-guardrail-lab
  labels:
    lesson: limitrange-guardrails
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
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 60"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

The Pod omits `resources` in the manifest; this is **intentional**.

First run client dry-run:

```bash
kubectl create --dry-run=client \
  -f lr-lab-pod-defaults.yaml -o yaml
```

Client-side processing does not apply **namespace LimitRange admission defaults**, so do not use this output to determine final requests/limits.

Next run server dry-run:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pod-defaults.yaml -o yaml
```

When `LimitRanger` and the policy work properly, the container's resource section post-admission will look similar to:

```yaml
# EXPECTED EXCERPT ONLY FROM SERVER RESPONSE.
spec:
  containers:
    - name: demo
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 128Mi
```

Other Pod fields may be defaulted/normalized by the API server. Output does not need to match line-for-line; verify that **`resources.requests` and `resources.limits`** match expected values.

Verify **no Pod was persisted**:

```bash
kubectl get pod lr-defaults \
  -n limitrange-guardrail-lab
```

If no Pod with that name existed beforehand, `get` will return `NotFound`: that confirms server-side dry-run behavior. If a Pod already exists, stop and check its owner; do not delete someone else's Pod.

### 12.4. Test B — Exceeding Container CPU Max

Create `lr-lab-pod-max-rejected.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lr-max-rejected
  namespace: limitrange-guardrail-lab
  labels:
    lesson: limitrange-guardrails
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sleep", "60"]
      resources:
        requests:
          cpu: "600m"
          memory: "64Mi"
        limits:
          cpu: "800m"
          memory: "128Mi"
```

The CPU values exceed `max.cpu: 500m`. Because this is **dry-run only and never runs a Pod**, the manifest uses a sample image and simple command; these test Pods serve no traffic and use no credentials.

Submit to the API server:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pod-max-rejected.yaml -o yaml
```

Expected: **request rejected** due to CPU max. For example, the message may contain:

```text
maximum cpu usage per Container is 500m
```

Exact wording depends on version/plugin and may cite request or limit; read the entire message rather than expecting a fixed string across every cluster.

**Explanation:** `LimitRanger` does not lower an `800m` CPU limit to `500m` and proceed; the behavior here is **validation deny**.

### 12.5. Test C — Within Max Yet Exceeding Ratio

Create `lr-lab-pod-ratio-rejected.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lr-ratio-rejected
  namespace: limitrange-guardrail-lab
  labels:
    lesson: limitrange-guardrails
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sleep", "60"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "128Mi"
```

Calculation:

```text
CPU request 100m >= min 50m
CPU limit   500m <= max 500m

CPU limit/request = 500/100 = 5
maxLimitRequestRatio.cpu = 4

5 > 4 ⇒ RATIO VIOLATION
```

Command:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pod-ratio-rejected.yaml -o yaml
```

Expected: admission rejects **by ratio**, even though the container does not exceed CPU max. This demonstrates why you must check **both `max` and `maxLimitRequestRatio`** when diagnosing Forbidden errors.

### 12.6. Test D — Multi-Container Pod Exceeding Pod-Level Max

A single container requesting `400m` with a `400m` limit fits `Container.max.cpu: 500m`. With **three app containers** running concurrently:

```text
3 × 400m = 1200m = 1.2 CPU
Pod.max.cpu = 1 CPU
```

Create `lr-lab-pod-aggregate-rejected.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lr-aggregate-rejected
  namespace: limitrange-guardrail-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: app-a
      image: busybox:1.36
      command: ["sleep", "60"]
      resources:
        requests:
          cpu: "400m"
          memory: "64Mi"
        limits:
          cpu: "400m"
          memory: "128Mi"
    - name: app-b
      image: busybox:1.36
      command: ["sleep", "60"]
      resources:
        requests:
          cpu: "400m"
          memory: "64Mi"
        limits:
          cpu: "400m"
          memory: "128Mi"
    - name: app-c
      image: busybox:1.36
      command: ["sleep", "60"]
      resources:
        requests:
          cpu: "400m"
          memory: "64Mi"
        limits:
          cpu: "400m"
          memory: "128Mi"
```

Submit:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pod-aggregate-rejected.yaml -o yaml
```

For three regular app containers, total CPU request/limit of `1200m` exceeds `Pod.max.cpu: 1`; Kubernetes can reject it under the Pod-level LimitRange.

**Important distinction:** this is simple addition across concurrent app containers. When init containers, native sidecars, Pod overhead, or newer Pod-level resource semantics are present, effective resource calculation involves additional conditions. Do not copy this 3-container sum as a universal formula for every Pod.

### 12.7. Test E — PVC Storage Within Allowed Bounds

Create `lr-lab-pvc-valid.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: lr-pvc-valid
  namespace: limitrange-guardrail-lab
  labels:
    lesson: limitrange-guardrails
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: ""
  resources:
    requests:
      storage: "1Gi"
```

`storageClassName: ""` in this example avoids selecting a default StorageClass under standard mechanisms. This is an **admission test** requiring no real PV or provisioner.

Check:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pvc-valid.yaml -o yaml
```

`1Gi` sits between `100Mi` and `2Gi`, so it satisfies the PVC LimitRange portion. If the resource is still denied, check other policies—such as ResourceQuota or cluster admission webhooks. **Do not create a real PVC** just to verify LimitRange.

### 12.8. Test F — PVC Exceeding `max.storage`

Create `lr-lab-pvc-rejected.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: lr-pvc-rejected
  namespace: limitrange-guardrail-lab
  labels:
    lesson: limitrange-guardrails
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: ""
  resources:
    requests:
      storage: "3Gi"
```

Since `3Gi > 2Gi`, policy is expected to reject it:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pvc-rejected.yaml -o yaml
```

A large PVC is not inherently dangerous in every environment, yet it **exceeds the cap permitted by the lab policy**. In production, rather than raising `max` unchecked, perform storage sizing, capacity review, budgeting, and approval.

### 12.9. Test G — Valid Pod with Explicit Resources

Create `lr-lab-pod-valid.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lr-explicit-valid
  namespace: limitrange-guardrail-lab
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
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 60"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: "150m"
          memory: "96Mi"
        limits:
          cpu: "300m"
          memory: "192Mi"
```

Calculation:

```text
CPU request 150m, limit 300m → ratio 2
Memory request 96Mi, limit 192Mi → ratio 2
All values fall within Container min/max.
Single container also fits within Pod min/max.
```

Command:

```bash
kubectl create --dry-run=server \
  -f lr-lab-pod-valid.yaml -o yaml
```

When accepted, the explicitly declared `150m/300m` and `96Mi/192Mi` values **should not be replaced by the `100m/200m` or `64Mi/128Mi` defaults**.

### 12.10. Results Reference Table

| Test | Input Characteristic | Expected Result | Meaning |
| --- | --- | --- | --- |
| A — `lr-defaults` | Container omits resources | **Allow**, output includes defaults | Mutating defaulting |
| B — `lr-max-rejected` | CPU request/limit exceeds 500m | **Deny** | Container max |
| C — `lr-ratio-rejected` | CPU ratio 5 even though limit equals max | **Deny** | `maxLimitRequestRatio` |
| D — `lr-aggregate-rejected` | 3 app containers × 400m | **Deny** | Pod-level max |
| E — `lr-pvc-valid` | Storage request 1Gi | **Allow** | PVC storage within range |
| F — `lr-pvc-rejected` | Storage request 3Gi | **Deny** | PVC storage max |
| G — `lr-explicit-valid` | Valid explicit requests/limits | **Allow** | Defaults do not overwrite |

**Actual** results may be affected by other admission plugins, RBAC, webhook policies, namespace ownership, or cluster version. Only conclude the root cause after reading the server message.

### 12.11. Verify the Lab Created No Pods/PVCs

```bash
kubectl get pods -n limitrange-guardrail-lab
kubectl get persistentvolumeclaims -n limitrange-guardrail-lab
kubectl get limitranges -n limitrange-guardrail-lab
```

If the newly created namespace holds only the LimitRange, you should see no persisted Pods or PVCs from the dry-run steps. Do not confuse a **server dry-run response** with an existing persisted resource.

### 12.12. Owner-Aware Lab Cleanup

```bash
kubectl delete -f lr-lab-limits.yaml

# Only if you created the namespace exclusively and it holds no one else's resources:
kubectl delete namespace limitrange-guardrail-lab
```

Do not delete a namespace if you do not own it, and never delete platform LimitRanges or ResourceQuotas. If you were assigned a shared namespace, use unique resource names and delete only your own items per owner procedures.

### 12.13. What the Lab **Does Not** Prove

- It does not measure CPU throttling or OOMs because no real Pods run.
- It does not prove the scheduler can find a node, because Pods are not persisted.
- It does not prove a PVC provisions or binds, because only dry-run is used.
- It does not prove ResourceQuota is sufficient for real workloads as the namespace evolves over time.
- It does not prove default policies match production SLOs or cost goals.
- It does not prove new and old Pods share identical requests after a LimitRange change.

The lab only aims to **observe per-object admission defaulting and validation** safely before committing changes to GitOps/production.

## 13. Troubleshooting: Distinguishing LimitRange Errors from Quota and Scheduler Errors

### 13.1. Diagnostic Tree

```mermaid
flowchart TD
    A["Workload/PVC apply does not behave as expected"]
    B{"API request accepted,\nobject already exists?"}
    C["Read Forbidden/Invalid response\nand identify admission policy"]
    D{"Specific error from LimitRanger?"}
    E["min/max/default/ratio,\nmultiple LimitRanges"]
    F{"Exceeded namespace ResourceQuota?"}
    G["ResourceQuota used/hard,\nrequests/limits, PVC counts"]
    H["RBAC, PodSecurity,\nwebhook, schema, dry-run"]
    I{"Is Pod Pending /\nPVC Unbound?"}
    J["Scheduler, node allocatable,\nStorageClass/CSI, topology"]
    K["Kubelet/runtime/app:\nImagePull, CrashLoop, OOM"]
    A --> B
    B -->|"No"| C --> D
    D -->|"Yes"| E
    D -->|"No"| F
    F -->|"Yes"| G
    F -->|"No"| H
    B -->|"Yes"| I
    I -->|"Yes"| J
    I -->|"No"| K
```

The answer to the first question is decisive:

- **Object does not exist** because the API server rejected creation: investigate RBAC/admission/schema.
- **Pod exists yet stays Pending**: admission allowed Pod creation; check scheduler/node constraints.
- **PVC exists yet stays Pending**: check StorageClass/provisioner/PV/binding mode/topology.
- **Pod runs yet suffers throttling/OOM**: check limits and runtime demand rather than blindly altering policy.

### 13.2. Common Symptoms

| Symptom | Likely Cause | Where to Check |
| --- | --- | --- |
| `maximum cpu usage per Container is ...` | Container CPU limit/request exceeds `max` | Compare declared/defaulted Pod values against LimitRange |
| `minimum ...` | Request/limit below `min` | Check `m`, `Mi` units and `defaultRequest` |
| `max limit to request ratio ...` | Limit/request exceeds ratio | Calculate per-resource ratio after mutation |
| `must specify ... requests/limits` | Quota/policy requires explicit resource fields | ResourceQuota, LimitRange defaults, other policies |
| `exceeded quota` | Namespace total exceeded `hard` | `kubectl describe resourcequota`, used/hard |
| Pod omitted `resources` yet received requests after creation | LimitRanger/admission mutation | Compare Git manifest vs. Pod spec |
| New Pods have different requests than old Pods | LimitRange changed after old Pods were created, or new admission/webhook | Compare Pod creation timestamps and resources |
| HPA scales strangely after rollout | New Pods have different requests; CPU utilization denominator changed | HPA metrics, Pod requests/usage, LimitRange history |
| VPA Pod update denied | VPA recommendation exceeds LimitRange/Quota | VPA policy, Pod Events, LimitRange constraints |
| `FailedScheduling: Insufficient cpu` | CPU requests do not fit any node | Node allocatable, scheduling constraints, Cluster Autoscaler |
| `OOMKilled` | Memory limit / workload demand | Container status, memory usage, app behavior |
| CPU throttling | CPU limit too low for burst demand | Runtime metrics, latency, limit sizing |
| 3Gi PVC rejected | PVC `max.storage` smaller than request | `describe limitrange`, PVC manifest |
| PVC created yet stays Unbound | CSI/PV/StorageClass/topology, not an admission issue | PVC Events/StorageClass/CSI |
| New LimitRange has no effect on old Pods | Admission is not retroactive | Existing Pod specs, rollout plan |
| Defaults differ from expectations | Multiple LimitRanges or another mutating webhook | Inventory all policies in namespace |
| Client dry-run allows, server dry-run denies | Client does not execute server admission | Read server error; do not bypass |
| `Forbidden: User cannot create limitranges` | RBAC lacks LimitRange permissions | `kubectl auth can-i`, owner policy |

### 13.3. Permission-Scoped Observation Commands

```bash
kubectl config current-context

kubectl get limitranges -n YOUR_NAMESPACE
kubectl describe limitrange LIMITRANGE_NAME \
  -n YOUR_NAMESPACE
kubectl get resourcequotas -n YOUR_NAMESPACE
kubectl describe resourcequota QUOTA_NAME \
  -n YOUR_NAMESPACE

kubectl get deployment,pods -n YOUR_NAMESPACE
kubectl get pvc -n YOUR_NAMESPACE
kubectl get events -n YOUR_NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

For HPA/Pod runtime:

```bash
kubectl get hpa -n YOUR_NAMESPACE
kubectl describe hpa HPA_NAME -n YOUR_NAMESPACE
kubectl top pods -n YOUR_NAMESPACE
kubectl describe pod POD_NAME -n YOUR_NAMESPACE
```

`kubectl top` may fail if Metrics Server is absent or RBAC denies access. **Do not request `cluster-admin`** just to read one metric for a lab. Use approved monitoring sources.

### 13.4. Rejected for Request or Limit?

When you see a message like:

```text
maximum cpu usage per Container is 500m, but limit is 800m
```

do not inspect `requests.cpu` alone. LimitRanger can check multiple fields: `requests`, `limits`, `maxLimitRequestRatio`, and Pod-level totals. The offending value might even come from **admission defaults** rather than the Git manifest.

Procedure:

1. Read the full error message.
2. Inspect the namespace LimitRange and every `Container`/`Pod` item.
3. Check the resources of **every container** in the PodTemplate.
4. Use server-side dry-run to inspect defaults if allowed; if denied, compare your input directly against policies and check for other webhooks/defaulting.
5. Adjust requests/limits deliberately based on load profile and SLOs.

Do not simply “raise `max`” when the true cause is an overly low request tripping the ratio cap.

### 13.5. Exceeding Quota Is Not Exceeding Per-Object Max

Suppose:

```text
Container LimitRange max.cpu = 500m
New Pod request.cpu = 100m
ResourceQuota requests.cpu used = 3.95 CPU
ResourceQuota requests.cpu hard = 4 CPU
```

The new Pod's `100m` request pushes total to `4.05 CPU > 4 CPU`: it is rejected by quota even though a single container only asks for 100m. That is **namespace budget exhaustion**.

Next steps:

- Are obsolete Pods/Jobs still holding requests?
- Do replica counts and HPA min/max exceed the budget?
- Did VPA increase requests compared to before?
- Was the namespace quota set too low by platform for actual needs?
- Did a unit typo unexpectedly inflate `used`?

Do not increase ResourceQuota if the node pool lacks capacity, cloud budget is unapproved, or workloads remain unsized.

### 13.6. Deployment Apply Succeeds While Pods Hit `FailedCreate`

A Deployment can be accepted by the API server because LimitRange checks **Pod creation** performed by the ReplicaSet controller, and does not necessarily validate the full PodTemplate during Deployment admission.

```text
Developer creates Deployment → success
ReplicaSet creates Pods      → LimitRanger admission denies
Deployment available replicas=0
```

Inspect:

```bash
kubectl get deployments,replicasets,pods -n YOUR_NAMESPACE
kubectl describe deployment DEPLOYMENT_NAME \
  -n YOUR_NAMESPACE
kubectl describe replicaset REPLICASET_NAME \
  -n YOUR_NAMESPACE
kubectl get events -n YOUR_NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

If ReplicaSet Events report `exceeded quota` or a LimitRange violation, fix the **Deployment PodTemplate** and upstream pipeline. **Never edit a Deployment-managed Pod directly** expecting future rollouts to retain the change.

### 13.7. Can LimitRange Cause a Pod to Go Pending After Acceptance?

A Pod whose CPU request increases after defaults can still **pass admission** if `request <= max`, yet fail to schedule because nodes lack capacity.

```text
Container max.cpu=1000m
Container defaultRequest.cpu=800m
Node remaining allocatable CPU=400m for new Pod

Admission: may allow 800m (within max).
Scheduler: cannot fit a node with 400m available.
```

Here `FailedScheduling` is a scheduler signal. You may need to adjust requests based on demand, reduce Pod concurrency, scale node pools in a controlled manner, or fix affinity/taints—**not merely alter `max`**.

### 13.8. Two LimitRanges With Conflicting Defaults

If:

```text
LimitRange A default.cpu=200m
LimitRange B default.cpu=500m
```

there is no reliable rule guaranteeing A always overrides B. In an environment with multiple controllers, Pods created at different times can receive unexpected resource values.

Prioritize:

1. Inventory policies and owners.
2. Establish a single approved source of defaults.
3. Check for conflicting policies.
4. Canary Pods via server dry-run.
5. Roll out/update GitOps manifests if needed.

**Do not blindly delete** a LimitRange with an unknown owner just to “fix randomness.”

## 14. Designing LimitRange for Real Environments

### 14.1. Start with Measurements and Workload Classification

Do not build policy around one arbitrary number for every namespace. Gather:

| Workload Group | Data to Review | Policy Direction |
| --- | --- | --- |
| Stateless API | CPU p95, latency, RPS, memory working set, HPA target | Stable requests and limits that do not over-throttle |
| Batch/Job | CPU bursts, runtime, concurrency, retry cost | Controlled burst ratios/limits, total Job quota |
| JVM app | Heap, non-heap, GC, OOMs, startup spike | Sufficient memory margin instead of tiny defaults |
| Service mesh sidecar | Sidecar requests/limits, network overhead | Include agent/injected container resources |
| Data/stateful app | PVC size/growth, backup/RPO, IOPS, storage topology | Planned PVC bounds and storage quotas |
| Dev/test sandbox | Cost, short lifespan, TTL | Small defaults, moderate per-object max, namespace quota |
| Platform/system | Critical components, priority, availability | Separate policy; do not copy sandbox limits |

The goal of LimitRange is not “make every Pod as tiny as possible,” but rather **preventing absurd resource configurations** and giving valid workloads a predictable runway.

### 14.2. Choosing `defaultRequest` and `default` from Measurements

Example:

```text
Normal API:
  CPU usage p50 = 60m
  CPU usage p95 = 180m
  Memory working set = 90Mi

Suggested starting policy for testing:
  request.cpu = 100m
  limit.cpu   = 400m
  request.memory = 128Mi
  limit.memory   = 256Mi
```

This is **only a design example**, not production validation. Test request rate/latency, GC, throttling, OOMs, CPU bursts, node overcommit, cost, and HPA behavior before enforcing. CPU limits may be omitted in certain environments/configurations due to throttling; LimitRange policies should reflect organizational architecture rather than forcing CPU limits on every container.

### 14.3. LimitRange Cannot Replace Per-Application Sizing

A default gives an application that **omits** resources some baseline values. However, if the API server fills them silently without developer awareness, teams may assume the app has enough memory for peaks.

Recommendations:

- In sandboxes, defaults ease getting started.
- In staging/prod, prefer manifests/GitOps with explicit requests/limits.
- Treat LimitRange as a **guardrail**, not the sole sizing source.
- Provide managed exceptions for large or specialized workloads.
- Review default changes as changes to scheduling and HPA behavior.

### 14.4. Choosing `maxLimitRequestRatio` per Resource Type

A high CPU ratio allows bursting yet risks node runtime CPU contention if many workloads burst simultaneously. A high memory ratio lets Pods have high memory limits relative to requests, increasing memory overcommit risk when multiple Pods grow usage at once.

Do not assume identical ratios:

```yaml
# ILLUSTRATIVE choice requiring data validation.
maxLimitRequestRatio:
  cpu: "5"
  memory: "2"
```

A latency-sensitive namespace or JVM workload may need a different design; there is no “magic” ratio for every case.

### 14.5. Designing Policies Around Namespace Ownership

Example:

```text
Namespace team-a-dev
  owner=team-a
  LimitRange=dev-defaults
  ResourceQuota=small-budget

Namespace team-a-prod
  owner=team-a-platform
  LimitRange=prod-guardrails
  ResourceQuota=prod-budget

Namespace platform-system
  owner=platform
  dedicated policy, never copy sandbox defaults
```

Clear namespace boundaries are important, though they must work alongside RBAC, Pod Security, and cloud/network isolation. Permission to modify `LimitRange` controls whether other workloads **are accepted or rejected**, so it should belong to the owner/platform.

### 14.6. Who Should Be Permitted to Edit LimitRange?

A principal holding:

```text
create/update/patch/delete limitranges
```

in a namespace can alter sizing and admission policies for workloads inside it. Dangerous actions include:

- Deleting LimitRange to remove defaults and max caps.
- Setting `max` so low that rollouts are blocked.
- Setting `defaultRequest` so high that quota drains prematurely.
- Creating conflicting `defaultRequest`/limits causing widespread `FailedCreate`.

**RBAC reviews must cover LimitRange management permissions**, not just Deployment/Pod permissions. Manage policies in GitOps/IaC with protected branches, approvals, change history, and audits.

### 14.7. Consider Namespace/System Workloads During Rollout

Never apply sandbox CPU/memory defaults to:

- CoreDNS or critical cluster networking systems.
- Admission webhook/control-plane support workloads.
- CSI/CNI/node agents.
- Monitoring and log ingestion services.
- Specialized controllers with distinct resource requirements.

Each environment has critical services and capacity constraints. If a new policy prevents system Pods from being created, it can hinder **cluster recovery** right during an incident.

### 14.8. Canaries, Rollback, and Source of Truth

Recommended workflow:

1. **Inventory** current workloads/requests/limits/quotas in the namespace.
2. **Measure** CPU/memory/storage usage and peak scenarios.
3. **Design** consistent min/max/defaultRequest/default/ratio values.
4. **Test via server-side dry-run** using Pods with/without resources, max ratios, init/sidecars, and PVCs.
5. **Canary** in a namespace without production workloads.
6. **Apply via GitOps/IaC** after owner/security/platform review.
7. **Monitor** `FailedCreate`, quota used/hard, Pending Pods, HPA/VPA, OOMs, CPU throttling, and PVC failures.
8. **Expand scope** after confirming no regressions.
9. **Roll back** the policy if needed and review Pods created with defaults while the new policy was active.

Rolling back a LimitRange file **does not automatically roll back resources injected by admission into existing Pods**. Restoring workloads requires a rollout/Pod lifecycle plan and adequate capacity.

## 15. Practical Scenarios Requiring Reasoning

### 15.1. Idle API Yet HPA Scales Out Prematurely

**Context:** HPA uses CPU `averageUtilization: 60`, Pod default CPU request drops from `200m` to `100m` after a LimitRange update; actual CPU usage per Pod is around `90m`.

```text
With 200m request: CPU utilization = 45%
With 100m request: CPU utilization = 90%
```

**Consequence:** HPA may request extra replicas even though traffic did not rise, because the utilization denominator shrank. Check actual Pod requests, Pod rollout times, and HPA metrics before changing target or `maxReplicas`.

### 15.2. Batch Worker Needs CPU Bursts

**Context:** a batch worker normally uses 100m yet bursts to 600m during batch runs. The namespace LimitRange CPU max is 300m.

**Options:** measure workload/SLO/cost, check permissions to adjust limits in a separate sandbox, or accept longer runtime. Do not raise `max` to multiple CPUs while ignoring nodes/quotas. You can design a dedicated namespace/policy for batch jobs.

### 15.3. JVM Pod Repeatedly `OOMKilled` Despite Valid LimitRange

**Context:** default memory limit is `128Mi`, while the JVM app's combined heap and native memory exceeds that level.

**Consequence:** admission allows the Pod, yet runtime triggers OOM. Fix application sizing and memory limits/requests deliberately using GC logs/OOM metrics; do not blame LimitRange admission.

### 15.4. PVC Request Exceeds Max While Storage Quota Has Room

**Context:** ResourceQuota storage has `30Gi` left, LimitRange caps each PVC at `2Gi`, and the app needs one `5Gi` PVC.

**Interpretation:** leftover aggregate quota **does not** validate a PVC exceeding the per-object max. Request an approved exception/policy per application/class or design appropriate storage; do not awkwardly split across multiple PVCs if the app needs one consistent filesystem.

### 15.5. Many Small Valid PVCs Exhaust Namespace Quota

**Context:** each PVC is `500Mi`, well below the `2Gi` max; namespace quota allows at most 10 PVCs and 10 already exist.

**Consequence:** the next PVC is rejected by quota. Clean up unused resources under the proper reclaim policy, or request a quota increase with budget/owner approval; do not edit LimitRange since it does not govern PVC count.

### 15.6. Team Adds a Sidecar and Pod Exceeds Pod Max

**Context:** app Pod uses `800m` request, a new sidecar needs `300m`, and Pod max CPU is `1`.

```text
800m + 300m = 1100m > 1000m
```

**Consequence:** new Pods can be denied at admission even though the app container itself fits per-container max. Review sidecar sizing and Pod-level policy; run server-side dry-run on the post-injection Pod where possible.

### 15.7. Team Changes LimitRange and Rolling Update Stalls

**Context:** defaults raise CPU request per Pod from 100m to 400m, and the node pool lacks capacity for surge Pods.

**Consequence:** ReplicaSet Pod creation passes admission yet hits scheduler `FailedScheduling`; Deployment rollout stalls. Inspect node allocatable, rollout `maxSurge`/`maxUnavailable`, quota, PDB, and autoscaler; do not blame LimitRange validation.

### 15.8. Multiple LimitRanges Set Different Default Memory

**Context:** one LimitRange sets memory limit 128Mi while another sets 256Mi. New Pods receive unexpected resource values.

**Action:** inventory all LimitRanges in the namespace, eliminate duplicate defaults, and test admission after changes. Do not rely on “file named A runs before B” as precedence.

### 15.9. Quota Requires Resource Fields While App Omits Them

**Context:** namespace has `requests.cpu` and `limits.memory` quotas; app YAML omits `resources`.

**Options:** use LimitRange defaults if organizational policy permits, or require explicit requests/limits via validation/GitOps. Verify server-side dry-run output and quota budget.

### 15.10. Bound PVC Does Not Shrink When Policy Changes

**Context:** a 10Gi PVC is Bound, and the admin lowers LimitRange `max.storage` to 2Gi.

**Conclusion:** the policy does not shrink existing PVCs/PVs or delete data. New requests and operations are evaluated under current policy; storage migration/reclaim requires its own plan. Never claim changing LimitRange frees existing storage.

### 15.11. Tiny “Default CPU Limit” Degrades SLO

**Context:** an API omits CPU limits; LimitRange attaches `100m`. Previously the app could burst several hundred millicores during peaks.

**Consequence:** CPU throttling rises, degrading p95 latency and backlogs even though CPU dashboards look low. Check throttling metrics, requests/limits, and SLOs; pick a CPU limit policy suited to your architecture.

### 15.12. Pod Has a Resource-Intensive Init Container

**Context:** app container uses 200m, while a migration init container needs 1 CPU during startup.

**Risk:** a small per-container max can block the init container at admission; with Pod-level max, account for effective Pod resources and non-concurrency between init and app containers. Do not blindly sum init and app containers for scheduling; follow Kubernetes version semantics and check server dry-run/Events.

### 15.13. HPA Scales Replicas and Exhausts Namespace Quota

**Context:** HPA `maxReplicas=30`, each Pod post-LimitRange has a 200m CPU request, and namespace ResourceQuota `requests.cpu=4`.

```text
30 × 200m = 6000m = 6 CPU requests
6 CPU > 4 CPU quota
```

HPA may ask for 30 replicas yet new Pods are rejected by quota; HPA desired replicas does not mean all Pods are created/Ready. Align HPA limits, quotas, and node capacity with budgets.

### 15.14. VPA Recommendation Exceeds Per-Container Max

**Context:** VPA recommends an 800m CPU request while LimitRange `max.cpu` is 500m.

**Risk:** VPA updates/recreations may create Pods rejected by admission, or recommendations fail to apply per policy. Synchronize VPA `minAllowed/maxAllowed` with LimitRange and quotas rather than raising cluster-wide max arbitrarily.

### 15.15. Policy-Populated Resources Obscure GitOps Drift

**Context:** the Pod manifest in Git omits `resources`, while the live Pod has requests/limits added by admission.

**Interpretation:** this can be normal API mutation rather than manual user edits to the Deployment. When comparing the source of truth against the live Pod:

```text
Git Deployment PodTemplate
  → Admission on Deployment create/update
  → ReplicaSet creates Pod
  → LimitRanger/admission mutates Pod resources
  → Pod spec persisted
```

GitOps governance should distinguish **server-side defaults/admission mutation** from unintended actor drift, while still encouraging explicit resources in production manifests.

## 16. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “LimitRange is the aggregate quota for a namespace.” | LimitRange sets defaults/constraints per Container, Pod, or PVC; ResourceQuota manages aggregate budgets. |
| “A 500m/container limit means the namespace cannot exceed 500m.” | Multiple containers/replicas can sum requests far beyond that figure. |
| “`defaultRequest` equals `min`.” | Defaults populate missing fields; `min` is an admission validation floor. |
| “`default` is the default CPU request.” | `default` specifies the default container **limit**; `defaultRequest` is the default request. |
| “Min/max automatically clamps values to valid bounds.” | Violations are typically rejected at admission, not clamped to max/min. |
| “Ratio is limit divided by actual CPU usage.” | `maxLimitRequestRatio` compares limit against **declared/defaulted request**, not live usage. |
| “If limit does not exceed max, it must be valid.” | It can still violate `min`, ratio, `request<=limit`, Pod-level bounds, quota, or other policies. |
| “Lowering requests is harmless because it saves CPU.” | Overly low requests cause scheduler overpacking and erratic HPA utilization. |
| “A 500m CPU request means the container always uses 0.5 CPU.” | Request is a scheduling/reservation signal; live usage varies with load. |
| “A 500m CPU limit applies to the entire Pod.” | Per-container limit differs from Pod-level bounds and the sum across containers. |
| “Small CPU limits only save money and never hurt latency.” | CPU throttling can increase latency and backlogs. |
| “Exceeding a memory limit only throttles.” | Memory pressure/limits can trigger OOM kills or evictions. |
| “`400m` memory means 400Mi.” | `m` is milli-units, not `Mi`. |
| “PVC max 2Gi means the namespace only has 2Gi of storage.” | That is a per-PVC constraint; aggregate storage uses ResourceQuota. |
| “An admission-accepted PVC is guaranteed to Bind.” | StorageClass, provisioner, PV, CSI, and topology still apply. |
| “An admission-accepted Pod is guaranteed to schedule.” | The scheduler must still find a node with sufficient allocatable capacity and matching constraints. |
| “A new LimitRange updates all running Pods.” | Admission does not automatically resize existing Pods. |
| “Lowering `max.storage` shrinks Bound PVCs.” | LimitRange does not shrink volumes or delete data. |
| “With two LimitRanges, the alphabetically first file wins.” | Default selection across multiple LimitRanges has no reliable precedence to depend on. |
| “ResourceQuota automatically populates CPU requests.” | ResourceQuota enforces totals; defaulting belongs to LimitRanger or similar mechanisms. |
| “Having LimitRange removes the need for ResourceQuota.” | Per-object max does not stop users from creating excessive Pods/PVCs. |
| “Raising LimitRange max fixes `exceeded quota`.” | Aggregate quota is a separate denial source. |
| “Pod Pending means LimitRange is wrong.” | If the Pod already exists, check scheduler/other resources; admission already passed. |
| “Kubernetes applies LimitRange `default.cpu` to the entire Pod.” | `type: Container` populates per container; aggregate Pod resources are separate. |
| “Init containers always add directly to app containers.” | Effective Pod resources follow lifecycle-specific semantics for init/native sidecars. |
| “A LimitRange in namespace A applies to namespace B.” | LimitRange is namespaced. |
| “A namespace with LimitRange is an absolute security sandbox.” | RBAC, Pod Security, NetworkPolicy, IAM, and node/runtime isolation are still required. |
| “When HPA scales strangely, just adjust the target.” | Changing default CPU requests alters the utilization denominator. |
| “VPA recommendations override all limits.” | LimitRange/Quota can still block Pod updates/recreations. |
| “Passing server dry-run guarantees production workloads will work.” | Dry-run does not prove readiness, CSI binding, capacity, or SLOs. |
| “Passing client dry-run means server admission passes.” | Client dry-run does not execute LimitRanger on the API server. |
| “LimitRange in Git is just metadata and needs no review.” | Defaults/constraints alter scheduling, HPA, and availability. |
| “RBAC allowing Pod creation means LimitRange must accept it.” | RBAC and admission are two independent layers. |
| “Deleting LimitRange is the fastest way to recover a cluster.” | Removing policy drops guardrails and affects multiple workloads; use owner/approval/rollback. |

## 17. Pre-Apply LimitRange Checklist

### 17.1. Policy Scope and Ownership

- [ ] Confirmed correct kubeconfig context, cluster, and namespace.
- [ ] Namespace has a clear owner, environment, and workload type.
- [ ] Sandbox defaults are not applied to out-of-scope system/production namespaces.
- [ ] Listed **all LimitRanges** in the namespace to avoid duplicate defaults.
- [ ] Listed ResourceQuotas and other relevant admission policies.
- [ ] Confirmed create/edit/delete LimitRange permissions are restricted to responsible owners.
- [ ] Policy is managed in IaC/GitOps with review and a rollback plan.
- [ ] Large resource exceptions follow an approval process rather than removing guardrails.

### 17.2. Container Defaults Verification

- [ ] `defaultRequest.cpu` and `default.cpu` use accurate millicore units.
- [ ] `defaultRequest.memory` and `default.memory` use proper `Mi/Gi` units.
- [ ] Every default sits within its corresponding min/max.
- [ ] Default request does not exceed default limit.
- [ ] `default / defaultRequest <= maxLimitRequestRatio` for each ratio-bounded resource.
- [ ] Defaults do not cause severe CPU throttling under load profiles.
- [ ] Memory limit includes headroom for heap/native memory and peak usage.
- [ ] HPA CPU utilization stays aligned with resulting CPU requests.
- [ ] VPA `minAllowed/maxAllowed` are synchronized with LimitRange if VPA is used.
- [ ] Sidecars/init containers are factored into sizing.

### 17.3. Pod and PVC Bounds Verification

- [ ] Pod-level min/max fit node capabilities and effective Pod resources.
- [ ] Evaluated `initContainers`, native sidecars, and Pod overhead if used by workloads.
- [ ] `PersistentVolumeClaim.min/max.storage` matches sizing, backup, and storage growth.
- [ ] PVC bounds are not confused with total `requests.storage` quota.
- [ ] No assumption that LimitRange provisions StorageClasses/PVs/CSI or reclaims storage.
- [ ] Tested both valid and over-max PVC requests via server dry-run.
- [ ] Considered storage-class quotas or special topologies if present in the cluster.

### 17.4. Quota, Capacity, and Autoscaling

- [ ] ResourceQuota has sufficient `requests.cpu/memory` and `limits.cpu/memory` for max Pods.
- [ ] HPA min/max replicas fit within quota and node capacity.
- [ ] Analyzed aggregate requests across multiple containers and replicas.
- [ ] Node allocatable, taints/affinity, PodDisruptionBudgets, and Cluster Autoscaler evaluated.
- [ ] When changing defaults, planned for old and new Pods having differing resources.
- [ ] Do not assume admission allowance guarantees Pod Ready or PVC Bound.
- [ ] Telemetry covers CPU throttling, OOMs, working set, scheduling failures, and storage usage.
- [ ] Budgets/alerts cover quota exhaustion and workload costs.

### 17.5. Testing and Troubleshooting

- [ ] Used server-side dry-run with a Pod omitting resources to observe mutation.
- [ ] Used server-side dry-run with CPU/memory outside min/max to observe denial.
- [ ] Tested ratio independently even when values stay within `max`.
- [ ] Tested multi-container Pods if Pod-level bounds exist.
- [ ] Positive test with valid explicit requests/limits.
- [ ] Read verbatim admission errors without attributing every `Forbidden` to LimitRanger.
- [ ] Distinguished `exceeded quota`, `FailedScheduling`, `OOMKilled`, and `FailedMount`.
- [ ] Inspected the **post-admission** Pod spec, not only the Deployment template.
- [ ] Prepared rollback and verified the new policy does not break core workload rollouts.
- [ ] Never escalated RBAC, disabled admission, deleted ResourceQuotas, or deleted others' namespaces to “pass tests.”

## 18. Self-Check Questions

1. How do `LimitRange` and `ResourceQuota` differ in their unit of control?
2. Is `LimitRange` a namespaced or cluster-scoped resource?
3. What `apiVersion` and `kind` does `LimitRange` use?
4. What are the three common `spec.limits[].type` values?
5. Which field sets the default CPU request for a container?
6. Which field sets the default CPU limit?
7. If a container declares valid explicit requests and limits, does LimitRange overwrite them with `default` values?
8. Is `min` a default request or a minimum validation threshold?
9. With `maxLimitRequestRatio.cpu=4`, request `100m`, limit `500m`, is the ratio valid?
10. Why can a `500m` limit equal to `max` `500m` still be rejected?
11. What is the ratio for memory request `64Mi` and limit `512Mi`?
12. What ratio do `defaultRequest.cpu=100m` and `default.cpu=200m` produce?
13. What is wrong with `defaultRequest.cpu=100m` when `min.cpu=200m`?
14. Are CPU request `400m` and CPU limit `200m` valid?
15. How many CPUs equal `cpu: "500m"`?
16. Is `cpu: "500"` the same as `cpu: "500m"`?
17. Does `memory: "400m"` mean `400Mi`?
18. What actions can `LimitRanger` perform on Pod CREATE?
19. Can you create a `LimitRange` without enabling the `LimitRanger` admission plugin and assume it enforces?
20. Why can new Pods receive different requests than running Pods after a policy change?
21. Does editing LimitRange automatically update resources on existing Pods?
22. How do `type: Container` and `type: Pod` differ?
23. For three 400m app containers, what is the total CPU request?
24. If `Pod.max.cpu` is 1 CPU, do three 400m app containers exceed it?
25. Why shouldn't you blindly add init containers and app containers to compute effective Pod requests?
26. Will a 3Gi PVC request pass a PVC `max.storage` constraint of 2Gi?
27. If a 1Gi PVC is accepted, does that prove the PVC is Bound?
28. What does `ResourceQuota.requests.storage` control differently from `LimitRange` PVC max?
29. If a namespace has a quota of at most 5 PVCs and every PVC fits LimitRange, can the 6th PVC still be rejected?
30. Can a Pod requesting 100m CPU be created if the namespace is out of CPU quota?
31. Why does every container staying under 500m not mean the namespace stays under 500m?
32. In HPA CPU `averageUtilization`, what value divides CPU usage?
33. With 80m CPU usage, if request rises from 100m to 200m, utilization changes from what to what?
34. If VPA recommends a 900m request while LimitRange `max.cpu=500m`, what is the risk?
35. If the default CPU limit is too low, what symptom might the application show?
36. If the default memory limit is too low, what can happen to the container?
37. What QoS class do differing LimitRange `defaultRequest`/limit usually create on a simple Pod?
38. With multiple LimitRanges setting CPU defaults, is one policy guaranteed to win by name?
39. What should you inspect when Pod defaults differ from the Git manifest?
40. How do client dry-run and server dry-run differ when testing LimitRange?
41. What can a server-side dry-run of a Pod omitting resources prove?
42. Why does a valid Pod server dry-run not prove the scheduler has a node?
43. If Deployment apply succeeds yet ReplicaSet reports `FailedCreate`, where should you inspect?
44. Is `FailedScheduling: Insufficient cpu` an admission error or a scheduler error?
45. Is `exceeded quota` necessarily a `maxLimitRequestRatio` error?
46. Does changing LimitRange PVC max automatically shrink a Bound PVC?
47. How can a developer with permission to edit LimitRange affect another team's rollout?
48. Which workload groups should never copy a sandbox LimitRange verbatim?
49. Why are `kubectl top` and SLO monitoring still necessary even when every object passes admission?
50. When raising `max` for a large application, what additional quotas, node capacity, and costs must be reviewed?

**Suggested answers:** (1) per-object vs. aggregate namespace; (2) namespaced; (3) `v1`/`LimitRange`; (4) `Container`/`Pod`/`PersistentVolumeClaim`; (5) `defaultRequest.cpu`; (6) `default.cpu`; (7) no, explicit fields are kept and validated; (8) threshold; (9) no, ratio is 5; (10) ratio exceeds 4; (11) 8; (12) 2; (13) default request is below min, easily causing denials; (14) no; (15) 0.5 CPU; (16) no, 500 CPU differs from 0.5 CPU; (17) no; (18) populate defaults and validate min/max/ratio; (19) no, must verify empirically; (20) policy applies when new Pods are created; (21) no; (22) per-container vs. aggregate/effective Pod; (23) 1.2 CPU; (24) yes; (25) init containers follow lifecycle-based resource semantics; (26) no; (27) no; (28) total requested storage; (29) yes; (30) can be denied by quota; (31) sum of multiple containers/replicas; (32) CPU request; (33) 80% down to 40%; (34) VPA-created Pods can be denied at admission; (35) CPU throttling/latency; (36) `OOMKilled`; (37) usually Burstable when requests differ from limits; (38) no; (39) LimitRanger, multiple LimitRanges, mutating webhooks, Pod spec, and creation timestamp; (40) client does not run API admission, server does; (41) resource defaults added by admission; (42) scheduler/node is a subsequent stage; (43) `describe replicaset` and Events; (44) scheduler; (45) no, ResourceQuota differs from LimitRange; (46) no; (47) can cause new Pods to be denied or alter default requests/limits; (48) control plane/CSI/CNI/monitoring and production apps with distinct needs; (49) passing admission does not guarantee runtime performance; (50) aggregate quota, allocatable/node autoscaler, budgets, and IAM/owner approvals where relevant.

## Summary

**`LimitRange` is the admission mechanism that enforces sensible per-object requests and limits within a namespace.** With `type: Container`, it can populate **`defaultRequest`** and **`default`** when omitted; with `Container`/`Pod`, it bounds resources by `min`/`max` and applicable constraints; with `PersistentVolumeClaim`, it can bound **the storage size of an individual PVC**. `maxLimitRequestRatio` sets the maximum limit-to-request ratio, so a container **within max** can still be rejected if its request is too small relative to its limit.

**LimitRange differs from ResourceQuota.** LimitRange governs declared values **per container/per Pod/per PVC**; ResourceQuota governs **aggregate** namespace requests/limits, Pod/PVC counts, and requested storage. Defaults injected by LimitRanger affect the scheduler, QoS, HPA/VPA, and quota accounting, yet **never retroactively alter existing Pods/PVCs**. When multiple LimitRanges define defaults, selection order is not a reliable contract for applications to depend on.

Safe practice means **reading CPU/memory units accurately → designing defaults consistent with min/max/ratio → checking ResourceQuota and node capacity → observing via server-side dry-run → rolling out to canary namespaces via GitOps → monitoring `FailedCreate`, Pending, CPU throttling, OOMs, and PVC binding**. When errors occur, clearly distinguish whether a request was **denied by LimitRanger**, **rejected by ResourceQuota**, or **accepted as an object yet stalled in scheduler/CSI/kubelet**. That distinction lets you enforce resource policies safely without sacrificing workload availability.
