# Signal Conflicts When Combining HPA and VPA

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and practice deploying, updating, monitoring, and troubleshooting workloads based on **desired state** and **safe operations**.

In the **Autoscaling** chapter, a key question is: **Can you use both Horizontal Pod Autoscaler (HPA) and Vertical Pod Autoscaler (VPA) on the same workload?**

The answer is not simply "yes" or "no." Both can coexist, yet if HPA relies on **CPU utilization computed against CPU requests** while VPA simultaneously modifies **CPU requests**, both controllers act on **the same ratio from two opposite sides**. The system may oscillate replica counts, unexpectedly resize Pods, or pressure the scheduler and cluster without improving real latency.

After this lesson, you will be able to:

1. Describe the difference between HPA **scale out/in** and VPA **per-Pod scale up/down**.
2. Explain HPA's replica formula and why CPU request sits in the **denominator** of CPU utilization.
3. Analyze control conflicts when VPA changes CPU requests while HPA uses CPU `averageUtilization`.
4. Distinguish **direct metric conflicts** from **indirect coupling** via the scheduler, Cluster Autoscaler, quotas, PodDisruptionBudgets, and CPU/memory limits.
5. Choose low-conflict patterns: **VPA `Off` + CPU HPA**, **memory-only VPA + CPU HPA**, or **HPA on request-independent metrics + controlled VPA**.
6. State the limits and risks of VPA `updateMode` values: `Off`, `Initial`, `Recreate`, `Auto`, and in-place updates when supported by the platform.
7. Inspect `kubectl describe hpa`, `kubectl top pods`, Pod requests/limits, and VPA recommendations to diagnose root causes instead of just raising `maxReplicas`.
8. Practice deploying a CPU HPA and a **recommendation-only** VPA in a dedicated lab namespace; run paper math scenarios over time without letting both controllers fight over CPU requests simultaneously.

> **Safety scope:** HPA is built into Kubernetes; VPA typically requires **separately installed CRDs and VPA components**. Never assume a cluster already has VPA, Metrics Server, or advanced metrics adapters. This lab **does not install controllers/CRDs**, does not enable VPA to alter CPU requests on a workload already driven by a CPU HPA, and never disrupts production Pods just to "watch autoscaling." Apply manifests strictly within authorized lab namespaces and quotas.

## 1. Three questions answered by three autoscalers

A workload typically has three dimensions of "size":

1. **How many resources does each Pod need?** — CPU/memory requests and limits.
2. **How many Pods are needed?** — replica count.
3. **How many nodes/capacity does the cluster need?** — compute to run the created Pods.

The corresponding mechanisms:

| Component | Primary decision | Typical inputs | Modified target |
| --- | --- | --- | --- |
| **HPA** | Workload replica count | CPU/memory utilization, resource values, custom/external metrics | `scale` subresource, e.g., Deployment replicas |
| **VPA** | CPU/memory requests/limits **per container/Pod** | Historical resource usage, min/max policies, workload traits | Pod resources at admission/update, per VPA mode/controller |
| **Cluster Autoscaler / node provisioning** | Available node count/classes | Resource-Pending Pods, scheduler constraints, node group bounds | Node groups / nodes |

HPA and VPA are not "two versions of the same scale-up button." They control **two distinct variables** and observe metrics with **different latencies**.

### 1.1. Control loop diagram

```mermaid
flowchart LR
    U["Traffic and workload"]
    P["Pod(s)\nCPU usage, memory usage"]
    M["Metrics Server / metrics adapters"]
    H["HPA controller\nadjusts replicas"]
    V["VPA recommender\nproposes requests"]
    A["VPA admission/updater\nwhen mode permits"]
    D["Deployment/ReplicaSet"]
    S["Scheduler + quotas\nnode capacity"]
    C["Node autoscaler\nwhen Pods unschedulable"]
    U --> P
    P --> M
    M --> H
    P --> V
    V --> A
    A -->|"can create new Pods/edit resources"| P
    H -->|"scale"| D --> P
    P --> S
    S --> C
    C -. "add/remove nodes per conditions" .-> S
```

**Core insight:** VPA can modify CPU requests, which is an input to HPA's CPU utilization ratio. When VPA alters resources or replaces Pods, HPA observes a changed Pod population. The two controllers become **coupled control loops** rather than independent optimizers.

### 1.2. Order-processing application example

A worker processes queue messages:

- HPA sees the queue grow and scales from 3 to 8 replicas.
- VPA sees each worker running near its CPU request and recommends a higher CPU request.
- The scheduler needs enough node capacity for 8 larger Pods.
- The node autoscaler may have to add nodes.

If HPA uses **queue length**, VPA changing CPU requests does not directly alter the queue formula, though scheduling/capacity are still affected. If HPA uses **CPU utilization**, VPA raising CPU requests can **drop the utilization percentage even when CPU usage has not changed**. That is the central conflict covered in this lesson.

## 2. How does HPA measure CPU?

HPA typically declares:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api-hpa
  namespace: demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
```

This snippet is **illustrative**; do not apply directly unless the namespace and Deployment exist. `averageUtilization: 60` targets average CPU utilization around **60% of CPU requests**, not "60% of total node CPU" or "60% of the CPU limit."

### 2.1. CPU utilization has CPU request in the denominator

Example for one Pod:

```text
Container CPU request: 500m = 0.5 CPU
Observed CPU usage:    400m = 0.4 CPU

CPU utilization = 400m / 500m × 100% = 80%
```

If CPU request increases to 800m while **keeping CPU usage at 400m** in a controlled comparison:

```text
CPU utilization = 400m / 800m × 100% = 50%
```

Not a single line of application code ran faster; only **the metric's denominator changed**.

### 2.2. HPA replica formula

In the basic case:

```text
desiredReplicas = ceil(
  currentReplicas × currentMetricValue / desiredMetricValue
)
```

With a 60% CPU utilization target:

```text
currentReplicas        = 4
current CPU utilization = 80%
target utilization     = 60%

desiredReplicas = ceil(4 × 80 / 60) = ceil(5.333...) = 6
```

HPA then enforces `minReplicas`, `maxReplicas`, tolerance, readiness/missing-metric rules, stabilization, and scaling policies. The formula illustrates the **core mechanism**, not a guarantee that replicas change immediately.

### 2.3. Different HPA metric types

| HPA metric type | Target | Depends on resource requests? |
| --- | --- | --- |
| CPU `type: Utilization` | Average ratio of CPU usage / CPU request | **Yes — directly** |
| Memory `type: Utilization` | Average ratio of memory usage / memory request | **Yes — directly** |
| CPU `type: AverageValue` | Absolute average CPU usage per Pod, e.g., `300m` | **Does not use CPU request as denominator** |
| Memory `type: AverageValue` | Absolute average memory usage per Pod, e.g., `256Mi` | **Does not use memory request as denominator** |
| Custom metric | Per measurement/adapter and `Value`/`AverageValue` | Depends on metric design; not request-dependent by default |
| External metric | E.g., queue length, backlog, traffic metric | Not directly dependent on CPU request, though indirectly coupled |

**Common confusion:** `averageUtilization: 60` does not mean `averageValue: "600m"`. One is a **ratio relative to requests**, while the other is an **absolute CPU amount**.

### 2.4. When a container lacks a CPU request

For an HPA using CPU `Utilization`, omitting a CPU request on a relevant container can prevent HPA from **calculating a valid utilization** due to the missing denominator. HPA may display `<unknown>` and emit conditions/events about missing requests or unusable metrics.

```yaml
# Container CPU request required when using CPU utilization-based HPA.
resources:
  requests:
    cpu: "200m"
    memory: "128Mi"
```

Having a CPU limit or spare node CPU **does not substitute** for a CPU request here. For multi-container Pods, evaluate how HPA aggregates container usage/requests and consider appropriate metric types.

### 2.5. CPU limits can distort the signal

If a CPU limit is too low, the container experiences **CPU throttling**. While backlogs and latency climb, reported CPU usage gets capped by the quota. Utilization-based CPU HPA may not see the **unserved CPU demand**.

Example:

```text
Request: 100m
Limit:   150m
App demand under high load: 500m
Actual CPU usage observed: ~150m due to throttling
```

HPA observes usage lower than true demand; inspect **throttling, latency, queue depth, and saturation** rather than blindly tweaking CPU targets or adding replicas. VPA altering requests/limits can shift this pattern too.

## 3. How does VPA adjust per-Pod resources?

Vertical Pod Autoscaler typically includes:

- **Recommender:** observes historical resource usage and computes request recommendations.
- **Updater:** decides which Pods need updating when the mode allows; depending on implementation, may trigger Pod recreation.
- **Admission controller:** applies recommended resources when new Pods are created, per supported policies/modes.

VPA normally uses the `autoscaling.k8s.io` API group via **CRDs**; it is not installed out of the box on every Kubernetes cluster.

### 3.1. Minimal VPA manifest

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: api-vpa
  namespace: demo
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  updatePolicy:
    updateMode: "Off"
```

With `updateMode: "Off"`, VPA **recommends without modifying Pod resources**. This mode is especially helpful when CPU HPA is running and you want to study Pod sizing without introducing an automatic feedback loop.

### 3.2. Reading VPA recommendations accurately

A VPA status may look like:

```yaml
# ILLUSTRATIVE DATA, not a complete object.
status:
  recommendation:
    containerRecommendations:
      - containerName: web
        target:
          cpu: "450m"
          memory: "180Mi"
        lowerBound:
          cpu: "200m"
          memory: "96Mi"
        upperBound:
          cpu: "900m"
          memory: "512Mi"
        uncappedTarget:
          cpu: "450m"
          memory: "180Mi"
```

Meaning:

- `target`: target resource recommendation per model and applied bounds.
- `lowerBound`, `upperBound`: algorithmic confidence/recommendation bounds, **not hard SLOs**.
- `uncappedTarget`: recommendation before policy caps; can exceed `target` when `maxAllowed` caps it.

Present fields, math, and exact meanings vary by VPA version; **never assume resources are applied** merely because `target` exists in status. Inspect live **`Pod.spec.containers[].resources`** after admission/update to verify actual requests.

### 3.3. VPA update modes

| `updateMode` | Typical effect | Notes |
| --- | --- | --- |
| `Off` | Generates recommendations only | Safe for observation before accepting changes |
| `Initial` | Applies resources at **Pod creation**, leaves running Pods alone | Still changes requests on rollouts, reschedules, or HPA scale-outs |
| `Recreate` | Can **evict/recreate Pods** to apply requests/limits | Causes disruption; depends on PDBs and scheduler |
| `Auto` | Automatic update per VPA version behavior | Historically similar to `Recreate` in many releases; **never assume in-place** |
| `InPlaceOrRecreate` | Prefers in-place resize when platform/version supports it, falling back to recreate | Depends on Kubernetes/VPA feature support and constraints; test carefully |

**Do not hardcode one `updateMode` description across all versions.** VPA is a separately installed CRD/controller system, and in-place Pod resizing and newer modes depend on Kubernetes versions, feature gates, and CSI/runtime support. Inspect your cluster's **actual CRD/schema and release docs** before enabling mutating modes.

### 3.4. VPA updating requests does not instantly give a Pod more CPU

CPU request drives scheduler reservations and CPU shares; **CPU limits**, quotas, node capacity, and app parallelism govern execution. Increasing requests can:

- Drop HPA's utilization ratio even while usage stays flat.
- Make Pods **harder to schedule** onto nodes with tight allocatable CPU.
- Push a namespace over its **ResourceQuota** if requests grow too large.
- Change QoS classes when request/limit relationships shift.
- Raise costs or trigger node autoscaling as Pods go Pending.
- Fail to improve latency when the real bottleneck is a database, network, or I/O.

For memory, VPA may adjust requests and/or limits depending on `controlledValues`/policy. Changing memory requests/limits does not prevent OOMs if the app leaks memory or processes unbounded data.

## 4. Direct conflict: CPU request is both VPA's "output" and HPA's "denominator"

Suppose a Deployment has 4 Pods and an HPA CPU utilization target of `60%`.

### 4.1. Before VPA intervenes

```text
Pod count            = 4
CPU request per Pod  = 500m
CPU usage per Pod    = 400m
CPU utilization      = 400 / 500 = 80%
HPA target           = 60%

HPA recommendation = ceil(4 × 80 / 60) = 6 Pods
```

### 4.2. VPA raises requests while load stays unchanged

Suppose VPA raises each Pod's CPU request to `800m` based on historical peaks. In this comparison, **hold Pod count and CPU usage constant** to isolate the denominator effect:

```text
Pod count            = 4
CPU request per Pod  = 800m
CPU usage per Pod    = 400m (held constant for comparison)
CPU utilization      = 400 / 800 = 50%
HPA target           = 60%

HPA recommendation = ceil(4 × 50 / 60) = 4 Pods
```

Two different decisions (**6** vs. **4** Pods) appear despite **identical CPU usage**. The shift came purely from altering the denominator, not from disappearing demand.

### 4.3. VPA lowering requests can push HPA to scale out

Suppose VPA lowers CPU request to `250m` while assumed usage remains `400m`:

```text
CPU utilization = 400 / 250 = 160%
HPA recommendation = ceil(4 × 160 / 60) = 11 Pods
```

If HPA sets `maxReplicas: 10`, it caps at **10**. In live clusters, tolerance, stabilization, readiness/missing-metric rules, and per-replica usage changes also participate. Still, the **direction of influence** is clear: shrinking requests raises utilization and pushes HPA toward scaling out.

### 4.4. "What-if" table with identical CPU usage

> **Illustrative assumption:** Four Pods, each using 400m CPU, HPA target 60%. Do not assume per-Pod CPU demand stays constant when replica counts change in production.

| CPU request per Pod | CPU usage per Pod | Utilization | HPA recommendation before min/max bounds |
| ---: | ---: | ---: | ---: |
| `250m` | `400m` | 160% | 11 |
| `400m` | `400m` | 100% | 7 |
| `500m` | `400m` | 80% | 6 |
| `800m` | `400m` | 50% | 4 |
| `1000m` | `400m` | 40% | 3 |

Every row stems from the same assumed CPU consumption. The higher VPA raises requests, the fewer replicas CPU-utilization HPA tends to want—**even when traffic has not dropped**.

### 4.5. How a feedback loop can form

```mermaid
flowchart TD
    A["Load rises / high CPU usage"]
    B["HPA sees high CPU utilization\nscales out"]
    C["Load spreads across more Pods\nper-Pod usage may drop"]
    D["VPA observes history,\nproposes new requests"]
    E["VPA raises or lowers CPU requests"]
    F["HPA usage/request ratio shifts"]
    G["HPA scales in or out on the new ratio"]
    A --> B --> C --> D --> E --> F --> G
    G -. "changes Pod count,\nload distribution, metrics" .-> C
```

VPA adjusts requests to fit historical usage, while HPA chases a utilization **ratio**. With both tuning coupled variables, multiple delays enter:

1. CPU measurement and metrics scrape lag.
2. HPA reconcile interval.
3. VPA recommender history window/statistics.
4. Admission, resize, or Pod eviction/recreation time.
5. Scheduler/CSI/network time to Pod Ready.
6. Load balancer redistribution and cache/connection stabilization.

These delays cause controllers to react to **stale state** before changes settle, triggering **oscillation/churn**. The controllers do not always oscillate—the danger is that unseparated loops create **unpredictable control dynamics**.

### 4.6. An HPA scale-down can be an illusion

Suppose VPA raises CPU request from 250m to 500m while CPU usage holds steady at 200m:

```text
Before: 200/250 = 80% utilization
After:  200/500 = 40% utilization
```

HPA wants to scale down because utilization sits below target. Yet users may still be sending 1,000 requests/second with unchanged latency. Scaling down aggressively can drive **actual per-Pod CPU back up**, forcing HPA to scale out again later.

**Rule of thumb:** CPU utilization works well when requests are changed intentionally, but pairing it with a controller **continuously mutating requests** without conflict-avoidance rules is risky.

## 5. Types of conflicts and indirect effects to distinguish

### 5.1. CPU utilization HPA + automatic CPU VPA: most direct

```text
HPA input:  CPU usage / CPU request
VPA output: CPU request
```

This pair forms a **direct feedback loop**. Avoid having VPA automatically adjust CPU requests at the same time as a CPU-utilization HPA on **the same workload**, unless the platform has explicitly engineered, tested, and monitored the combination.

### 5.2. Memory utilization HPA + automatic memory VPA: similar

If HPA uses:

```yaml
metrics:
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 70
```

then VPA modifying memory requests shifts memory utilization's denominator—another direct conflict.

Unlike CPU, **memory rarely drops quickly when load falls** across many runtimes (caches, heaps, GC). Memory-based HPA can be sluggish or hold replicas high if apps retain allocated memory. Combining it with VPA requires understanding runtime working set/usage, `OOMKilled`, memory limits, and GC.

### 5.3. CPU utilization HPA + memory-only VPA: no shared CPU denominator

If VPA **only** modifies memory requests, CPU requests stay fixed, so VPA **does not directly alter CPU HPA's denominator**. This pairing usually has less conflict.

Still:

- Pods with higher memory requests may fail to schedule onto existing nodes.
- Changing memory limits can alter GC/app behavior and indirectly shift CPU usage.
- VPA may recreate Pods or cause disruptions depending on `updateMode`.
- HPA scaling out adds Pods and raises total memory reservations.
- `ResourceQuota` and node capacity remain hard bounds.

**"No direct conflict" does not mean "no testing needed."**

### 5.4. CPU `AverageValue` HPA + CPU VPA: avoids denominator, yet still coupled

HPA can target absolute CPU usage:

```yaml
metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: AverageValue
        averageValue: "300m"
```

Unlike `Utilization`, `300m` does not divide by CPU request. Thus VPA raising CPU requests **does not directly** flip the HPA reading from 80% to 50%.

However, VPA changing CPU requests/limits can change **available CPU**, CPU throttling, placement, Ready Pod counts, processing speed, and metrics—creating **indirect coupling**, not total immunity.

### 5.5. Queue/custom/external metric HPA + VPA: cleaner signal separation

For queue workers:

```text
HPA input:  backlog / queue length / incoming work rate
VPA output: CPU/memory requests from historical usage
```

Backlog metrics do not divide by CPU requests. This pattern fits well when:

- Metrics adapters/KEDA or custom/external metrics pipelines are authorized and monitored.
- The metric faithfully tracks pending work without staleness.
- Requests/limits avoid long Pending delays or severe throttling.
- HPA behavior, `maxReplicas`, and node capacity are bounded.
- VPA's update mode protects availability (PDBs, rollouts, downtime budget).

**Indirect coupling remains:** VPA enlarges each Pod → scheduler needs more room → fewer Pods may become Ready → queue stays high → HPA demands even more replicas. Monitor `desiredReplicas`, `readyReplicas`, and Pending Pods—not just queue depth.

## 6. VPA `updateMode` determines disruption risk

### 6.1. `Off` — observe to build a baseline

```yaml
spec:
  updatePolicy:
    updateMode: "Off"
```

VPA still computes recommendations without mutating Pod resources. You can:

1. Read recommendations across hours, days, and traffic cycles.
2. Compare them against HPA current/desired replicas.
3. Track CPU usage, throttling, memory working set, OOMs, and latency.
4. Plan requests/limits updates in GitOps.
5. Test in staging prior to rollout.

This is the **safest and easiest-to-reason-about option** alongside an active production CPU-utilization HPA.

### 6.2. `Initial` — seemingly quiet, yet still coupled at Pod creation

VPA `Initial` applies resources when Pods are **newly created**. Running Pods are not evicted by VPA updater just to resize. However, HPA still scales out:

```text
Before scale-out: old Pods request 200m
VPA updates recommendation to 500m
HPA scales out: new Pods may receive 500m request
```

During transitions, Pods in the **same Deployment** can carry mixed requests. HPA computes resource utilization across eligible Pods, making heterogeneous populations harder to predict.

As rollouts or Pod crashes occur, more Pods adopt new requests, shifting HPA behavior further. `Initial` **curbs VPA updater churn**, yet does not eliminate signal conflict if VPA alters CPU requests.

### 6.3. `Recreate` — triggers evictions and temporary capacity loss

When the updater is permitted to evict:

- Pods are terminated and replaced with VPA-sized Pods.
- If new Pods are larger, the scheduler may fail to find nodes with capacity.
- If PDBs block eviction, updates stall or skip.
- If startup/readiness is slow, Ready Pod count dips during resizing.
- HPA may observe missing/changing CPU metrics and react further.

For stateful workloads, eviction involves volume attach/detach, leader election, quorum, and session draining. **Never enable `Recreate` merely to make requests match recommendations faster.**

### 6.4. `Auto` and in-place resize require checking actual version behavior

Some VPA versions define `Auto` identically to Pod recreation; newer releases/distributions may support optional in-place updates via Kubernetes `InPlacePodVerticalScaling` and related conditions.

Before using:

```bash
kubectl api-resources --api-group=autoscaling.k8s.io
kubectl get verticalpodautoscalers -A
```

Commands may return unknown resource type if VPA is not installed. If present, ask the platform team for the **VPA version, CRD-supported update modes, admission/updater health, and in-place resize behavior**.

Never run `kubectl edit` to flip VPAs to `Auto` across workloads assuming zero Pod restarts.

### 6.5. PDBs do not shield against every disruption

A `PodDisruptionBudget` can limit certain **voluntary disruptions** like API evictions under applicable conditions. However:

- PDBs do not stop node failures, OOM kills, or every Pod replacement mechanism.
- Overly tight PDBs can prevent VPA updater from applying recommendations.
- Low HPA `minReplicas` combined with VPA evictions can hurt availability.
- Even when Pods recreate cleanly, startup time and in-flight transactions still require app handling.

Design PDBs, Deployment strategies, `terminationGracePeriodSeconds`, `preStop`/draining, retries, and HPA behavior together.

## 7. How HPA and VPA interact with Scheduler, ResourceQuota, and Cluster Autoscaler

### 7.1. HPA scaling out when VPA raises requests

Suppose:

```text
HPA desired: 10 Pods
CPU request before VPA: 200m/Pod → 2 CPU total
CPU request after VPA:  800m/Pod → 8 CPU total
```

Kubernetes must find capacity for total requests. If the node pool only has room for 3 CPU:

- Some Pods go `Pending` with `FailedScheduling`.
- HPA shows `desiredReplicas=10` while `readyReplicas` lags behind.
- A node autoscaler may add nodes **if installed and node group/quota/topology permit**.
- If `maxNodes`, cloud quotas, zones/taints/affinity, or PV topology block it, scale-out **cannot succeed** by bumping HPA replicas alone.

### 7.2. VPA can worsen bin packing

A workload previously packing 5 Pods/node might fit only 2 Pods/node after a memory request increase. Even at identical traffic, node count and spend rise.

Therefore, when evaluating VPA recommendations, check:

- Node `allocatable` CPU/memory vs. total allocated requests.
- Pod packing, fragmentation, and topology constraints.
- Namespace `ResourceQuota` and `LimitRange` defaults/min/max.
- Overcommit policies, CPU throttling, and OOM risk.
- Pod priority/preemption if enabled.

**Never treat raising requests as "free" just because actual CPU usage did not change.** Requests govern scheduler accounting.

### 7.3. Scale-in and node scale-down have separate lags

HPA reducing replicas does not shrink nodes right away:

1. Pods honor termination grace periods.
2. Other workloads may keep nodes occupied.
3. PDB/eviction rules may block draining.
4. PV topology, local storage, and node affinity may pin Pods.
5. Node autoscalers enforce their own stabilization/cooldowns.

If HPA and VPA adjust too aggressively, they can cause **node churn and disruption** instead of resource savings.

### 7.4. When both CPU requests and limits are updated

Some VPA policies configure:

```yaml
# Illustrative snippet; verify your cluster's VPA CRD schema.
resourcePolicy:
  containerPolicies:
    - containerName: web
      controlledResources:
        - cpu
        - memory
      controlledValues: RequestsOnly
```

`RequestsOnly` indicates intent to adjust only requests, whereas `RequestsAndLimits` can adjust limits too per VPA semantics. When choosing a policy:

- Ensure requests never exceed existing limits, which makes Pods invalid.
- Ensure memory limits do not fall below true demand, causing OOMs.
- Ensure CPU limits do not grow unbounded if the org relies on quota/throttling controls.
- Keep namespace `ResourceQuota`, `LimitRange`, and admission policies aligned.

The snippet above **is not a complete VPA manifest** and should not be applied to real workloads without verifying resource names, container names, and versions.

## 8. Controlled patterns for combining HPA and VPA

### 8.1. Pattern A — Active CPU HPA with recommendation-only VPA

**Best when:** the app already uses CPU-utilization HPA and operations wants to tune CPU/memory requests without continually shifting HPA's denominator.

```text
HPA: CPU Utilization → adjusts Pod count
VPA: Off             → observes/recommends CPU and memory
GitOps review        → updates requests via tested rollout
```

Pros:

- No VPA updater silently altering CPU requests.
- Easy to trace which request change shifted HPA behavior.
- Performance and quotas can be tested before production.

Trade-offs:

- Requests are updated manually/via pipeline.
- Does not adapt to sudden resource-profile shifts as fast as automatic VPA.

**This is the recommended starting pattern in this lesson.**

### 8.2. Pattern B — CPU HPA with memory-only VPA

**Best when:** CPU requests stay fixed for CPU-utilization HPA, while memory demands vary and VPA is deployed safely.

```yaml
# ILLUSTRATIVE resourcePolicy ONLY; pair with full VPA and approved updateMode.
resourcePolicy:
  containerPolicies:
    - containerName: web
      controlledResources:
        - memory
      controlledValues: RequestsOnly
```

Key point: `controlledResources: ["memory"]` keeps VPA **from touching the container's CPU request**, eliminating **direct** denominator interference with CPU HPA.

Still verify:

1. Valid memory request/limit relationships and OOM profile.
2. VPA `updateMode` impact: will Pods be evicted/recreated?
3. Scheduling and node capacity when memory requests rise.
4. Whether CPU usage still reflects true load when memory pressure/GC changes.
5. Both HPA metrics and VPA recommendations across multiple traffic cycles.

### 8.3. Pattern C — Custom/external metric HPA with VPA managing resources

**Best when:** replicas should track queue depth, request rate, or latency-aware business signals while VPA sizes per-Pod resources.

The advantage is that HPA's metric **does not directly divide by CPU/memory requests** when properly designed. Trade-offs:

- Requires metrics adapters/KEDA or equivalent.
- Must monitor metric freshness, cardinality, permissions, and failure behavior.
- Queue depth can rise because a downstream dependency slowed down, not due to Pod CPU exhaustion.
- VPA enlarging requests can leave new replicas Pending.
- More replicas can overwhelm databases, queue partitions, or downstream APIs.

**Do not assume every custom metric is automatically safe.** A poorly chosen metric can still create a harmful feedback loop, just not through the CPU request denominator.

### 8.4. Pattern D — CPU `AverageValue` HPA with bounded CPU VPA

Using CPU `AverageValue` removes the **direct denominator effect**. Still, VPA can alter CPU limits, Pod placement, and CPU usage, so you need:

- Sensible `minAllowed`/`maxAllowed` bounds.
- Throttling and latency monitoring.
- `maxReplicas`/cost bounds and node capacity checks.
- Testing for scale-out/in and Pod replacement scenarios.

This is not the first choice when VPA `Off` or CPU/memory separation works cleanly. Do not swap production HPA metrics merely to "dodge a conflict" without profiling workload behavior.

### 8.5. Decision matrix

| Configuration | Direct request–utilization conflict | Primary risk | Recommendation |
| --- | --- | --- | --- |
| CPU `Utilization` HPA + VPA `Off` | No automatic request mutation | Requests must be reviewed manually | **Easy to operate; recommended starting point** |
| CPU `Utilization` HPA + memory-only VPA | Not directly via CPU request | Indirect memory/scheduler/recreation effects | Usable after testing |
| CPU `Utilization` HPA + CPU `Auto`/`Recreate` VPA | **Yes** | Feedback loop, evictions, Pending Pods | **Avoid by default** |
| Memory `Utilization` HPA + automatic memory VPA | **Yes** | Memory ratio distortion and Pod churn | **Avoid by default** |
| CPU `AverageValue` HPA + CPU VPA | Not directly via CPU request | Throttling, node capacity, disruption | Conditional use only |
| Queue/external HPA + CPU/memory VPA | Not directly via request denominator | Metric quality, scheduling, scaling cost | Fits workload and platform capabilities |
| HPA only | No VPA controller interference | Per-Pod sizing may be suboptimal | Good for CPU-bound stateless apps |
| VPA only | No HPA replica feedback | No horizontal scaling on traffic | Good for workloads not needing scale-out |

## 9. Timing, stabilization, and avoiding single-snapshot decisions

### 9.1. HPA does not scale on every instantaneous CPU spike

HPA applies:

- Metrics collection windows.
- Tolerance bands around targets to avoid constant adjustments.
- Conservative handling when new Pods are unready or metrics are missing.
- `behavior.scaleUp` / `behavior.scaleDown` policies and stabilization windows.
- `minReplicas`/`maxReplicas` caps.

Illustrative example:

```yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    policies:
      - type: Pods
        value: 2
        periodSeconds: 60
  scaleDown:
    stabilizationWindowSeconds: 300
    policies:
      - type: Pods
        value: 1
        periodSeconds: 60
```

This is an **`HPA.spec.behavior` snippet**, not a universally "optimal" setting for every app. It paces scaling, yet **does not fix the root cause** if HPA's CPU request denominator is still being mutated automatically by VPA.

### 9.2. VPA recommendations carry history and lag

A resource recommendation:

- May reflect high or low load from earlier days.
- May be noisy for brand-new workloads, few Pods, or missing metrics.
- May be clipped by `minAllowed`/`maxAllowed` policies.
- May shift after HPA scales replicas up or down because per-Pod traffic changes.
- May be skewed by startup spikes, CPU throttling, OOM events, or memory caches.

Do not treat the first `target.cpu: 700m` seen after a few minutes as absolute truth. Inspect **trends** and operational context.

### 9.3. Replica "oscillation" is not always HPA's fault

Symptom:

```text
09:00 HPA: 4 -> 7 Pods
09:10 VPA: CPU request 300m -> 700m
09:15 HPA: 7 -> 4 Pods
09:30 CPU utilization climbs again
09:32 HPA: 4 -> 7 Pods
```

This sequence is **hypothetical**, not guaranteed behavior. Before concluding:

1. Capture a timeline of `HPA desired/current replicas`.
2. Capture CPU usage and **actual CPU requests of each Pod**, not just the Deployment template.
3. Inspect VPA recommendations, update mode, and Pod creation timestamps.
4. Check HPA metrics/status/conditions, missing metrics, and node capacity.
5. Check traffic rate, queue depth, and latency to gauge real demand.
6. Check rollouts, ConfigMap/Secret changes, readiness, and throttling.

If utilization drops at the exact time requests rise while request rate stays flat, that is strong evidence the **request denominator** drove HPA's decision.

## 10. Lab — CPU HPA with VPA `Off` in an isolated namespace

Lab goals:

- See that CPU-utilization HPA requires CPU requests.
- See that VPA in `Off` mode produces recommendations (when installed) **without mutating requests**.
- Observe the difference between `Pod.spec.resources.requests` and `VPA.status.recommendation`.
- Use manual number tables to reason why you should **not** turn on CPU `Auto`/`Recreate` VPA alongside a CPU HPA without testing.

**This lab does not require heavy load or hitting `maxReplicas`.** An idle HPA holding steady is still a valid outcome; the goal is **measuring and understanding controller relationships**.

### 10.1. Preflight and permissions

Verify:

1. The lab cluster permits creating namespaces, Deployments, Services, and HPAs.
2. `autoscaling/v2` API is enabled.
3. **Metrics Server** or another resource metrics provider supplies CPU usage to HPA; verify via `kubectl top`.
4. VPA CRDs and recommender/updater/admission are installed by the platform if doing the VPA portion. If not, still complete the HPA portion and paper exercises—**never install VPA yourself**.
5. Image `busybox:1.36` can be pulled from an approved registry onto compatible nodes.
6. Capacity/quota supports up to **4 lab Pods**, each requesting 100m CPU and 32Mi memory.
7. Namespace `autoscale-hpa-vpa-lab` has no other owner; never use production namespaces.

Check context and metrics:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl api-resources --api-group=autoscaling
kubectl top nodes
kubectl top pods -A
```

`kubectl top` may be denied by RBAC or a missing Metrics Server. If CPU resource metrics are unavailable, do not blame HPA/VPA logic; handle via platform processes or run the manifest/what-if exercises only.

Check VPA APIs **before creating a VPA**:

```bash
kubectl api-resources --api-group=autoscaling.k8s.io
```

If `verticalpodautoscalers` is absent, skip **only the VPA creation step**; never install CRDs/controllers or grant `cluster-admin` for this lab.

Check the namespace before creating it:

```bash
kubectl get namespace autoscale-hpa-vpa-lab
```

Only if it does not exist and you are authorized:

```bash
kubectl create namespace autoscale-hpa-vpa-lab
```

If the name is already taken, choose another isolated namespace and update **all** namespace references below before applying.

### 10.2. Create the sample Deployment and Service

Create `autoscaling-demo-app.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hpa-vpa-demo
  namespace: autoscale-hpa-vpa-lab
  labels:
    app: hpa-vpa-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: hpa-vpa-demo
  template:
    metadata:
      labels:
        app: hpa-vpa-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /tmp/www
              printf 'autoscaling-hpa-vpa-demo\n' > /tmp/www/index.html
              exec httpd -f -p 8080 -h /tmp/www
          ports:
            - containerPort: 8080
              name: http
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "100m"
              memory: "32Mi"
            limits:
              cpu: "300m"
              memory: "128Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: hpa-vpa-demo
  namespace: autoscale-hpa-vpa-lab
spec:
  type: ClusterIP
  selector:
    app: hpa-vpa-demo
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

Design notes:

- Two initial Pods, each requesting **100m** CPU and **32Mi** memory.
- Each Pod has a **300m** CPU limit to bound lab usage.
- The server returns a static string and handles no customer data.
- No Secrets, PVCs, `hostNetwork`, privileged Pods, or Kubernetes API privileges.
- `ClusterIP` Service only, no public Ingress or LoadBalancer.

**Note:** BusyBox `httpd` uses almost zero CPU when idle. HPA will likely stay at 2 replicas in the lab, which is completely normal. Never run an infinite CPU loop on a shared cluster just to "force" scaling.

Verify:

```bash
kubectl apply --dry-run=server -f autoscaling-demo-app.yaml
kubectl apply -f autoscaling-demo-app.yaml

kubectl rollout status deployment/hpa-vpa-demo \
  -n autoscale-hpa-vpa-lab --timeout=180s

kubectl get deployment,replicaset,pods,service \
  -n autoscale-hpa-vpa-lab -o wide
```

If image pulls, resource quotas, security admission, or scheduling fail, resolve those before attaching HPA/VPA. Never tweak HPA targets to mask Pending Pods.

### 10.3. Create the CPU utilization HPA

Create `autoscaling-demo-hpa.yaml`:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: hpa-vpa-demo
  namespace: autoscale-hpa-vpa-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: hpa-vpa-demo
  minReplicas: 2
  maxReplicas: 4
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

Purpose:

- Target **60% of CPU request**, not CPU limit.
- Minimum 2 replicas, maximum 4 replicas to limit blast radius/cost.
- Keeps `scaleDown.stabilizationWindowSeconds: 300` as a stabilization example; this is **not** a fix for the underlying denominator feedback loop.

Apply:

```bash
kubectl apply --dry-run=server -f autoscaling-demo-hpa.yaml
kubectl apply -f autoscaling-demo-hpa.yaml

kubectl get hpa -n autoscale-hpa-vpa-lab
kubectl describe hpa hpa-vpa-demo -n autoscale-hpa-vpa-lab
kubectl top pods -n autoscale-hpa-vpa-lab
```

HPA may initially show `<unknown>` or `0%/60%` while metrics converge, new Pods settle, or sources update slowly. Do not declare a failure from one read right after apply.

### 10.4. Inspect **actual requests on Pods**

```bash
kubectl get deployment hpa-vpa-demo \
  -n autoscale-hpa-vpa-lab -o yaml

kubectl get pods -n autoscale-hpa-vpa-lab \
  -l app=hpa-vpa-demo -o yaml
```

Check per Pod:

```text
spec.containers[].name
spec.containers[].resources.requests.cpu
spec.containers[].resources.requests.memory
spec.containers[].resources.limits.cpu
spec.containers[].resources.limits.memory
```

**Important:** when VPA runs in any mode other than `Off`, Pods created at different times may hold different requests. Always inspect individual Pod specs rather than only the Deployment template, because admission-time mutation can make live Pod resources differ from the template.

### 10.5. Create VPA **`Off`** only if CRD/controller exist

If preflight confirmed VPA APIs/controllers are healthy, create `autoscaling-demo-vpa-off.yaml`:

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: hpa-vpa-recommendation
  namespace: autoscale-hpa-vpa-lab
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: hpa-vpa-demo
  updatePolicy:
    updateMode: "Off"
```

Apply:

```bash
kubectl apply --dry-run=server -f autoscaling-demo-vpa-off.yaml
kubectl apply -f autoscaling-demo-vpa-off.yaml

kubectl get verticalpodautoscalers -n autoscale-hpa-vpa-lab
kubectl describe verticalpodautoscaler hpa-vpa-recommendation \
  -n autoscale-hpa-vpa-lab

kubectl get verticalpodautoscaler hpa-vpa-recommendation \
  -n autoscale-hpa-vpa-lab -o yaml
```

**Expected:** `updateMode: "Off"` means VPA does not alter Pod requests/limits. Recommendations may **not appear immediately** while histograms build, workloads settle, or the recommender gathers data.

If the VPA CRD exists yet recommendations never populate, inspect controller health/metrics and logs **within platform permissions**—never switch to `Auto` to force recommendations.

### 10.6. Monitor over time

Run periodically as needed:

```bash
kubectl get hpa hpa-vpa-demo -n autoscale-hpa-vpa-lab
kubectl describe hpa hpa-vpa-demo -n autoscale-hpa-vpa-lab

kubectl get deployment hpa-vpa-demo \
  -n autoscale-hpa-vpa-lab -o wide

kubectl top pods -n autoscale-hpa-vpa-lab

kubectl get events -n autoscale-hpa-vpa-lab \
  --sort-by=.metadata.creationTimestamp
```

If VPA exists:

```bash
kubectl get verticalpodautoscaler hpa-vpa-recommendation \
  -n autoscale-hpa-vpa-lab -o yaml
```

Record:

| Observation point | Ready Pods | HPA current/desired | CPU usage | CPU request | VPA target CPU |
| --- | --- | --- | --- | --- | --- |
| Check 1 | Read actual | Read actual | `kubectl top` | Pod spec | VPA status if present |
| Check 2 | Read actual | Read actual | `kubectl top` | Pod spec | VPA status if present |
| Check 3 | Read actual | Read actual | `kubectl top` | Pod spec | VPA status if present |

Do not invent "80%" when the app is idle; actual readings may be tiny while HPA stays at 2 replicas. The real lesson objective is **reading the authoritative data sources**.

### 10.7. Internal HTTP check without public exposure

If the platform permits port-forwarding:

```bash
# Keep this terminal open while testing.
kubectl port-forward -n autoscale-hpa-vpa-lab \
  service/hpa-vpa-demo 18080:8080
```

In another terminal:

```bash
curl -i http://127.0.0.1:18080/
```

Expected body: `autoscaling-hpa-vpa-demo`. A few HTTP requests like this **will not generate enough CPU for HPA scale-out**. The goal is verifying Service/app connectivity; never use port-forward for production load testing.

### 10.8. Hand-calculation exercise instead of enabling VPA `Auto`

Use these assumptions **without altering the live Deployment**:

```text
HPA:
  currentReplicas = 2
  averageUtilization target = 60%
  minReplicas = 2
  maxReplicas = 4

Case A:
  usage / Pod = 80m
  request / Pod = 100m
  utilization = 80%
  desired = ceil(2 × 80 / 60) = 3

Case B (VPA hypothetically raises request to 200m):
  usage / Pod = 80m (held constant for comparison)
  utilization = 40%
  desired raw = ceil(2 × 40 / 60) = 2

Case C (VPA hypothetically lowers request to 50m):
  usage / Pod = 80m
  utilization = 160%
  desired raw = ceil(2 × 160 / 60) = 6
  HPA capped at maxReplicas=4 → 4
```

In a live lab, real decisions also depend on tolerance/stabilization, missing metrics, and shifting CPU usage. Still, the math proves **CPU request is an input capable of changing Utilization HPA outcomes**.

### 10.9. Optional memory-only VPA experiment

This is a **conditional design**, not a mandatory lab step. Use only when the platform:

- Supports `resourcePolicy.containerPolicies[].controlledResources` in its VPA schema.
- Clarifies how `updateMode` applies memory requests/limits and restarts.
- Has capacity, PDB/availability budgets, and clear limit policies.
- Validates in staging before touching real workloads.

Example:

```yaml
# ILLUSTRATIVE: do not apply alongside the lab Off VPA without controlled handoff.
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: hpa-vpa-memory-only
  namespace: autoscale-hpa-vpa-lab
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: hpa-vpa-demo
  updatePolicy:
    updateMode: "Off"
  resourcePolicy:
    containerPolicies:
      - containerName: web
        controlledResources:
          - memory
        controlledValues: RequestsOnly
```

This example **still uses `Off`**, scoping recommendations strictly to memory. Automating memory updates requires changing the mode through **platform governance and schema checks**, and first **removing any other VPA targeting the same workload** to avoid ownership conflicts. Never run two mutating VPAs on one target.

### 10.10. Safe lab resource cleanup

If you created the `Off` VPA:

```bash
kubectl delete -f autoscaling-demo-vpa-off.yaml
```

Then delete the HPA **first**, followed by the Deployment and Service:

```bash
kubectl delete -f autoscaling-demo-hpa.yaml
kubectl delete -f autoscaling-demo-app.yaml
```

Only if you created the namespace exclusively and it holds no other resources:

```bash
kubectl delete namespace autoscale-hpa-vpa-lab
```

Never delete Metrics Server, VPA CRDs/controllers, or cluster-wide node autoscalers. If non-lab HPAs/VPAs exist in the same namespace, **do not delete the namespace**—delete only the exact resources you created.

## 11. Troubleshooting: separating "HPA not scaling" from "VPA changing requests"

### 11.1. Short inspection workflow

```bash
kubectl config current-context
kubectl get hpa -n NAMESPACE -o wide
kubectl describe hpa HPA_NAME -n NAMESPACE

kubectl get deployment DEPLOYMENT_NAME -n NAMESPACE -o yaml
kubectl get pods -n NAMESPACE -o wide
kubectl top pods -n NAMESPACE

kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

If VPA is installed and you have permission:

```bash
kubectl get verticalpodautoscalers -n NAMESPACE
kubectl describe verticalpodautoscaler VPA_NAME -n NAMESPACE
kubectl get verticalpodautoscaler VPA_NAME -n NAMESPACE -o yaml
```

**Not every cluster has the VPA API**. If `kubectl get verticalpodautoscalers` reports an unknown resource, verify whether the platform installed VPA before assuming VPA is broken from a guessed resource name.

### 11.2. Common symptoms

| Symptom | Possibilities | What to inspect |
| --- | --- | --- |
| HPA `<unknown>` CPU metrics | Metrics Server down/missing, unready Pods, missing CPU requests | `kubectl top`, HPA conditions/Events, Pod requests |
| Same CPU usage yet HPA wants fewer replicas after rollout | New Pods carry higher CPU requests | Compare CPU usage/requests before vs. after and VPA admission |
| Replicas oscillate despite steady traffic | VPA CPU edits, HPA stabilization, Pod readiness, per-Pod demand | Timeline of requests + HPA metrics + traffic |
| HPA `desiredReplicas > readyReplicas` | Pending Pods, slow startup, images, quotas, VPA requests too high | `describe pods`, scheduler Events, resource quotas |
| High VPA recommendation yet Pod requests unchanged | `updateMode: Off` or policy/PDB/updater limits | May be **expected behavior**; check `updateMode` |
| Newly created VPA lacks recommendations | Insufficient usage history or recommender lagging | Metric availability, VPA status, controller health |
| VPA evictions reduce Ready Pods | Updater mode, PDB, Deployment strategy, startup time | Events, Pod age, availability metrics |
| Pods Pending after VPA update | Requests exceed node allocatable/quotas or affinity/topology | Pod Events, requests, node capacity, autoscaler |
| High CPU latency yet HPA stays flat | CPU throttling, wrong metric, I/O/DB bottleneck | Throttling/latency/queues, HPA targets |
| Scaling out overloads DB/backends | Horizontal scale exceeds downstream capacity | Rate limiting, concurrency/backpressure, downstream SLOs |
| Both HPA and VPA active yet Deployment template looks unchanged | VPA admission mutates Pods at creation | Compare Deployment template against live Pod resource specs |
| VPA updates appear blocked | PDB, `minReplicas`, updater health, quotas | VPA mode, Events/PDBs, platform docs |
| HPA keeps scaling despite VPA `Off` | Real demand fluctuates or wrong HPA metric | HPA conditions/traffic; do not blame VPA |

### 11.3. HPA conditions to read

HPA status normally includes:

- `AbleToScale`: can the controller read the scale target and compute scaling?
- `ScalingActive`: is there a usable metric to drive scaling?
- `ScalingLimited`: are desired replicas constrained by min/max bounds or scaling policies?

Specific reasons/messages vary by state and version. For example, `ScalingLimited=True` can mean hitting `maxReplicas`, **not necessarily a metrics-server error**.

### 11.4. Read Pod resources, not just the Deployment template

Old and new Pods can differ:

```text
Pod web-abc   CPU request = 200m
Pod web-def   CPU request = 400m
Pod web-ghi   CPU request = 500m
```

When VPA `Initial` or admission mutates requests at Pod creation, the Deployment template stays unchanged. HPA evaluates metrics using **actual Pod requests**. Therefore:

1. Identify which Pods the Deployment currently owns.
2. Read per-container requests/limits on each Pod.
3. Cross-check against VPA recommendations and Pod creation times.
4. Compare against usage and traffic over the same window.

Never treat one Pod's requests as representative of the entire workload during rollouts or reschedules.

### 11.5. VPA is not mutating CPU, yet HPA still oscillates

With VPA `Off`, its updater does not modify CPU requests. If HPA replicas still flap, look at:

- Traffic burstiness and hourly request rates.
- CPU initialization spikes, GC, and container readiness.
- Tolerance and stabilization settings.
- Metric lag or missing datapoints.
- Multi-metric HPAs (scale-out picks the largest valid recommendation while scale-down treats missing metrics conservatively).
- Downstream dependency latency or CPU throttling.

**Never blame all HPA flapping on HPA–VPA conflict** simply because a VPA object exists.

### 11.6. Conflicts can be masked by `maxReplicas`

Suppose HPA wants 11 replicas yet is capped at `maxReplicas: 4`. Seeing replicas steady at 4 looks calm on a chart, while underneath:

- CPU utilization stays high.
- VPA requests may be too low.
- CPU throttling and latency climb.
- HPA has zero remaining scale-out headroom.

Inspect `ScalingLimited`, utilization, backlogs, and SLOs. Never raise `maxReplicas` blindly, which just shifts pressure onto nodes, DBs, and downstreams.

## 12. Runbook when detecting HPA–VPA signal conflicts

### Step 1 — Confirm both target the exact same workload

Record Deployment/StatefulSet, HPA `scaleTargetRef`, VPA `targetRef`, namespace, names, and versions. Do not mix up similarly named workloads.

### Step 2 — Identify what each controller is adjusting

| Question | Where to read |
| --- | --- |
| Does HPA use CPU/memory `Utilization` or `AverageValue`? | `HPA.spec.metrics` |
| Does HPA declare additional metrics? | `HPA.spec.metrics[]` and status |
| What mode is VPA using? | `VPA.spec.updatePolicy.updateMode` |
| Can VPA modify CPU? | `VPA.resourcePolicy.containerPolicies[].controlledResources` |
| Is VPA recommending only or updating Pods? | VPA status, Pod resource history, Events |
| Are two VPAs pointing at the same target? | VPA list in the namespace |
| Does KEDA or another operator/controller manage replicas? | HPA `ownerReferences` and platform inventory |

### Step 3 — Build a unified timeline

At minimum collect:

- HPA desired/current/ready replicas.
- CPU/memory usage **and actual requests** per Pod.
- VPA target/lower/upper recommendations over the same timestamps.
- Pod creation/termination/eviction Events.
- Deployment rollout/image/config changes.
- Traffic rate, queue/backlog, latency/error rate.
- Cluster node capacity, Pending Pods, Quotas/PDBs.

If you look only at HPA replicas and CPU utilization %, you can completely miss that VPA shifted the **denominator**.

### Step 4 — Choose a continuity-first stabilization action

Options depending on situation (with approval):

1. **Keep CPU HPA and switch VPA to `Off`** to halt automatic request changes after reviewing current Pods/policies.
2. If automated VPA updates must continue, **restrict VPA to memory only** while HPA uses CPU Utilization, after checking scheduling and memory limits.
3. Where business logic fits, move HPA to a verified queue/custom/external metric and test before letting VPA tune CPU.
4. Tune HPA `behavior` to damp churn, though never as the sole fix.
5. Temporarily limit rollouts/evictions per runbook, preserving Ready Pods and capacity.

**Never reflexively turn off both HPA and VPA in production** if the workload relies on autoscaling for traffic; verify capacity impact, SLOs, and rollback steps first.

### Step 5 — Verify after changes

Observe across full load cycles:

- Requests/limits stop changing unexpectedly.
- HPA CPU utilization correlates with traffic/latency.
- Ready Pods keep pace with desired replicas.
- Eviction/update churn stops.
- `ResourceQuota`, Cluster Autoscaler, and node capacity stay within budget.
- Error rates and business SLOs do not degrade.

Keep before/after evidence rather than declaring victory from a flat replica graph over a few minutes.

## 13. Design exercises across four scenarios

### 13.1. Stateless API with bursty CPU traffic

**Context:** a CPU-bound REST API with varying request rates; currently using a 60% CPU HPA with dev-configured CPU requests.

**Proposal:** keep CPU HPA, create an `Off` VPA to gather CPU/memory recommendations, and refine CPU requests via monitored canary/rollouts.

**Why:** avoids direct feedback loops; CPU-based HPA provides a good signal when per-request cost is steady and severe CPU throttling is absent.

**What to test:** RPS/latency, scale-up lag, CPU throttling, post-change utilization, rollout/Pod readiness.

### 13.2. Queue job worker

**Context:** background worker with low idle CPU whose queue can surge rapidly.

**Proposal:** evaluate queue-length/external-metric HPA (or platform-approved queue scaler) alongside controlled VPA resource sizing.

**Why:** backlog reflects waiting work better than CPU utilization for I/O-bound or concurrency-limited workers.

**Risks:** scaling too many workers throttles DBs/third-party APIs; stale queue metrics; larger Pods failing to schedule.

### 13.3. JVM app holding high memory

**Context:** CPU tracks traffic while JVM heap/caches stay elevated long after peaks. Currently running memory-Utilization HPA plus automatic memory VPA.

**Hazard:** VPA raising memory requests shrinks HPA memory utilization; HPA scales in; per-Pod memory then climbs again under load/caches, triggering oscillation. Memory usage may not fall with RPS.

**Proposal:** revisit HPA metrics (CPU/throughput/queue), profile heap and working set, set VPA memory policies with explicit limits, and test OOM/GC and capacity.

### 13.4. Multi-replica StatefulSet database

**Context:** PostgreSQL/Redis cluster with per-Pod RWO PVCs, leader/quorum, PDBs, and storage topology.

**Hazard:** VPA `Recreate` evicting Pods simultaneously disrupts quorum or incurs long detach/attach delays; HPA scaling replicas does not automatically add consistent database shards/replicas.

**Proposal:** use operator/database-native scaling and VPA compatibility guidance; schedule maintenance windows, backups/PITR, controlled leader failovers, and check storage/topology. Never apply stateless Deployment HPA formulas to critical StatefulSet databases.

## 14. Misconceptions to avoid

| Misconception | Reality |
| --- | --- |
| "HPA and VPA optimize independent variables so they always run cleanly together." | Requests mutated by VPA can sit in HPA's metric denominator. |
| "80% CPU utilization means Pods use 80% of node CPU." | HPA CPU Utilization is relative to **CPU requests**. |
| "VPA raising CPU request means the app started using more CPU." | Usage may be unchanged; only the denominator changed. |
| "HPA scaling in after VPA raised requests proves traffic fell." | It can be an illusion from lowered utilization percentage. |
| "CPU `AverageValue` HPA is completely immune to VPA." | Avoids the direct denominator, yet still interacts via usage/limits/scheduling. |
| "Memory-only VPA has zero effect on CPU HPA." | No direct denominator overlap, yet memory/GC/scheduling/evictions still couple indirectly. |
| "VPA `Initial` never interacts with HPA." | HPA scale-out creates new Pods that can receive updated VPA requests. |
| "VPA `Off` does nothing." | VPA `Off` still generates actionable recommendations. |
| "VPA `Auto` guarantees in-place resizing." | Behavior depends on version/mode; it may evict/recreate Pods. |
| "Having a VPA resource means Kubernetes ships all VPA components." | VPA uses separately installed CRDs/controllers requiring recommender/updater/admission. |
| "Higher Pod requests make the scheduler or app run faster." | Requests govern reservation/scheduling; latency depends on app, limits, and actual CPU. |
| "HPA `desiredReplicas=10` means 10 Ready Pods exist." | Scheduler/quotas/CSI/images/readiness can leave Pods Pending. |
| "PDB blocks every Pod restart." | PDB only applies to certain voluntary disruptions; never blocks node crashes or OOMs. |
| "Tuning HPA stabilization cures VPA conflicts." | Only damps churn; does not sever the metric/request coupling. |
| "Raising `maxReplicas` fixes high latency." | Could still lack nodes, hit DB bottlenecks, quotas, or downstream limits. |
| "If three Pods handle load, the database can handle triple requests." | Always verify downstream capacity and bottlenecks. |
| "HPA `<unknown>` metrics mean the app uses zero CPU." | Could mean missing metrics-server, missing requests, or unready Pods. |
| "The Deployment template always shows every Pod's real requests." | VPA admission can mutate Pod resources at creation time. |
| "Create two VPAs on one Deployment to split CPU and memory." | Causes ownership/update conflicts; define one unified policy. |
| "If Pods grow larger, the node autoscaler will definitely add nodes." | Still constrained by node group bounds, quotas, topology, and scale-up lag. |

## 15. Checklist before combining HPA and VPA

### 15.1. Metrics and targets

- [ ] Identify **which metric HPA uses**: CPU/memory `Utilization`, `AverageValue`, custom, or external.
- [ ] If using `Utilization`, verify **which resource request sits in the denominator**.
- [ ] Confirm valid CPU/memory requests exist on all relevant containers.
- [ ] Check whether VPA `controlledResources` touches the same resource used by HPA `Utilization`.
- [ ] Verify whether VPA runs in `Off`, `Initial`, `Recreate`, `Auto`, or another version-specific mode.
- [ ] Do not confuse VPA recommendations with actual Pod requests.
- [ ] Monitor raw CPU usage, requests/limits, CPU throttling, memory, OOMs, and latency.
- [ ] Track business metrics (RPS, queues, p95 latency, error rates), not just CPU %.
- [ ] Account for missing metrics, Pod initialization, and HPA tolerance/stabilization.

### 15.2. Capacity and availability

- [ ] Ensure HPA `minReplicas`/`maxReplicas` align with capacity and budget.
- [ ] Check scheduler capacity, node allocatable, `ResourceQuota`, `LimitRange`, and topology.
- [ ] Ensure node headroom or a node autoscaler with clear limits and lead times.
- [ ] If VPA can evict/update, validate PDBs, readiness, and graceful termination.
- [ ] Assess impacts on StatefulSets/PVCs/quorum for stateful workloads.
- [ ] Prevent automatic VPA CPU updates from destabilizing a CPU-Utilization HPA denominator.
- [ ] For memory-only VPA, check memory limits, GC, OOMs, Pod churn, and scheduling.
- [ ] For external-metric HPA, verify adapters, freshness, metric semantics, and fallbacks.
- [ ] Check DB/queue/downstream capacity and bottlenecks at max replica count.

### 15.3. Rollout and remediation workflow

- [ ] Verify kubeconfig context, namespace, and workload owner.
- [ ] Confirm whether VPA CRDs/controllers are installed; never install cluster-wide components in production labs.
- [ ] Run VPA `Off` to gather baselines before enabling automated updates.
- [ ] Run canary/staging tests for any request/limit or HPA metric change.
- [ ] Capture replica/request/usage/traffic timelines before and after changes.
- [ ] Monitor Pending Pods, evictions, rollout churn, and Cluster Autoscaler activity.
- [ ] Bound blast radius with `maxReplicas`, `minAllowed`/`maxAllowed`, and quotas.
- [ ] Never declare autoscaling working from `kubectl apply` alone.
- [ ] Keep an availability-preserving rollback plan updating GitOps/Helm/Operator sources of truth.
- [ ] Ensure on-call responders distinguish **request denominator shifts** from **real demand shifts**.

## 16. Self-check questions

1. Which workload variables do HPA and VPA each adjust?
2. Why does CPU `averageUtilization` depend on CPU request?
3. A Pod uses 400m CPU with a 500m request: what is utilization?
4. If usage stays 400m while request rises to 800m, what does utilization become?
5. With 4 Pods, metric 80%, and target 60%, how many Pods does HPA's basic formula suggest?
6. With 4 Pods, metric 50%, and target 60%, how many Pods does the formula suggest?
7. Why might the answers to questions 5 and 6 differ even when traffic has not changed?
8. How does HPA `AverageValue: 300m` differ from `averageUtilization: 60`?
9. Does VPA `Off` still produce recommendations?
10. Can VPA `Initial` alter CPU requests when HPA scale-out creates new Pods?
11. Why can VPA `Recreate` cause HPA to see missing metrics or fewer Ready Pods?
12. Does VPA `Auto` guarantee in-place updates on every cluster by default?
13. Can you pair memory-Utilization HPA with automatic memory VPA without a denominator loop?
14. How can memory-only VPA combined with CPU HPA still affect scheduling?
15. Does a custom queue-metric HPA divide directly by CPU requests?
16. Why do queue metrics still need testing when paired with VPA?
17. If VPA raises CPU requests from 200m to 800m across 10 Pods, how does total requested CPU change?
18. What causes HPA `desiredReplicas=10` when only 4 Pods are Ready?
19. Why can CPU throttling prevent CPU HPA from seeing real demand?
20. When CPU HPA shows `unknown`, which metric sources and fields should you check?
21. Why might a Deployment template differ from live Pod CPU requests?
22. What can `ScalingLimited=True` indicate?
23. Can a PDB slow down VPA updates? Does it prevent all Pod failures?
24. When VPA is `Off` yet HPA still flaps, should you blame VPA?
25. Why does tuning HPA's stabilization window fail to solve a CPU denominator conflict at its root?
26. When a workload runs both CPU HPA and `Auto` CPU VPA, which three signals at minimum belong on one timeline?
27. Why can memory-based HPA be hard to interpret for JVM apps?
28. Should VPA CPU recommendations be rolled out straight to all production Pods without testing?
29. When CPU request is higher, does Kubernetes automatically guarantee lower latency?
30. Why can raising `maxReplicas` push failures into databases/downstreams?
31. Why is VPA not available out of the box on every Kubernetes cluster?
32. What did the VPA `Off` lab prove, and what did it **not** prove?
33. To decouple signals, what are the three common low-conflict combination patterns?
34. Why might a Pod left Pending after a VPA update trigger Cluster Autoscaler yet still fail to run?
35. Before moving VPA from `Off` to `Recreate`/`Auto`, what must you verify regarding availability, modes, and permissions?

**Answer hints:** (1) HPA adjusts replicas; VPA adjusts per-Pod requests/limits per mode; (2) CPU usage divided by CPU request; (3) 80%; (4) 50%; (5) 6; (6) 4; (7) the denominator changed; (8) absolute CPU usage vs. percentage of request; (9) yes, when the recommender has data; (10) yes, it can; (11) eviction/recreation; (12) no; (13) no, direct conflict remains; (14) higher memory requests can leave Pods Pending or require new nodes; (15) not directly; (16) metric quality, backlogs, and scheduling; (17) from 2 CPU to 8 CPU; (18) resource quotas, node capacity, scheduler, images, readiness; (19) usage gets capped by limit below demand; (20) Metrics Server, readiness, CPU requests, HPA conditions; (21) admission-time VPA mutation; (22) hitting min/max or scaling policies; (23) yes, though PDB does not block crashes/OOMs; (24) no; (25) only smooths reaction; metric and request remain coupled; (26) CPU usage, per-Pod CPU requests, HPA replicas/metrics, and VPA recommendations; (27) heaps/caches do not drop immediately on low load; (28) no, requires review, staging, and SLO checks; (29) no; (30) higher concurrency saturates downstreams; (31) VPA CRDs/controllers are installed separately; (32) proved recommendations appear without mutating Pods; did not prove `Auto` is safe; (33) VPA `Off` + CPU HPA, memory-only VPA + CPU HPA, external/custom HPA + controlled VPA; (34) quotas, topology, `maxNodes`, or driver limits; (35) schema/version, PDBs, rollouts, capacity, quotas, rollback, and traffic/SLOs.

## Summary

**HPA and VPA are not independent by default.** When HPA computes **CPU utilization = CPU usage / CPU request** while VPA alters **CPU request**, HPA's metric shifts **simply because the denominator moved**—even when CPU usage and traffic remained constant in a controlled comparison. This feedback loop, combined with delays in metrics, Pod creation, scheduling, and load redistribution, can drive unpredictable scale-out/scale-in oscillation.

To combine them safely, prioritize **separating signals and control ownership**: run VPA in `Off` mode for recommendations while CPU HPA manages replicas; or restrict VPA to **memory** when HPA scales on CPU; or move HPA to a **custom/external metric** tied to business demand while governing VPA carefully. Even patterns free of direct denominator conflicts still require testing scheduling, quotas, Pod churn, CPU throttling, PDBs, and downstream capacity.

When troubleshooting, inspect together: **HPA metrics/conditions/replicas → actual per-Pod CPU/memory usage and requests → VPA recommendations/`updateMode` → Pod Events/scheduler/node autoscaler → latency/queues/error rates**. Never assume a lower CPU percentage means the application is under less load. Only when horizontal and vertical scaling both serve **business SLOs, stability, and approved budgets** does combining HPA and VPA deliver real operational value.
