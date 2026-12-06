# PodDisruptionBudget with minAvailable or maxUnavailable

During Kubernetes node maintenance, `kubectl drain` may need to remove multiple Pods from a node at the same time. If all replicas of an application are brought down before replacement replicas become ready, the service can suffer an outage even though the Deployment declares `replicas: 3`. **PodDisruptionBudget (PDB)** is a Kubernetes resource that limits the number of healthy Pods that can be disrupted by *voluntary* operations using the **Eviction API**, such as draining a node for maintenance.

This lesson belongs to the **Availability and Disruptions** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Deployment/StatefulSet desired state, Pod Ready conditions, scheduling, rolling updates, and safe maintenance operations. The two primary configuration fields are `minAvailable` and `maxUnavailable`: they differ in how availability budgets are expressed, especially when replica counts change or percentages are rounded.

## 1. What will you be able to do after this lesson?

- Explain **which disruption types** a PDB protects against, which cases a PDB **does not** cover, and why a PDB does not create new Pods itself.
- Calculate `desiredHealthy` and `disruptionsAllowed` from desired Pod counts, Ready Pods, and `minAvailable` or `maxUnavailable`.
- Decide when to use absolute numbers versus percentages, and handle single-replica workloads.
- Write a `policy/v1` PDB with an accurate selector, inspect status, and predict how `kubectl drain` will behave.
- Distinguish PDB `maxUnavailable` from `Deployment.spec.strategy.rollingUpdate.maxUnavailable`.
- Diagnose blocked node drains, non-Ready Pods, misconfigured selectors, or unrealistic budgets; remediate with evidence and verify after maintenance.

## 2. Where does a PDB sit in Kubernetes orchestration?

Deployments and StatefulSets maintain replica counts toward desired state; the scheduler selects eligible nodes; kubelet runs containers and marks Pods Ready when relevant conditions pass. A PDB **does not replace** these components. It enforces a constraint when an actor requests to **evict a Pod through the Eviction API**.

```mermaid
flowchart TD
    M["Administrator / maintenance tool"] --> DR["kubectl drain: cordon node"]
    DR --> EV["Send Eviction API request"]
    EV --> PDB{"Does PDB allow eviction?"}
    PDB -->|"Budget available"| DEL["API accepts eviction; Pod starts terminating"]
    PDB -->|"Insufficient budget"| DEN["Eviction rejected; tool waits/retries"]
    DEL --> CTRL["Controller restores desired replica count"]
    CTRL --> SCHED["Scheduler finds eligible node"]
    SCHED --> READY["Replacement Pod starts and becomes Ready"]
    READY --> EV
```

In practice, an evicted Pod terminates according to `terminationGracePeriodSeconds`; the controller can create a replacement Pod while the old Pod is still terminating. Whether the new Pod becomes Ready depends on resources, volumes, taints/tolerations, images, configuration, and the application itself. A PDB only decides whether an additional eviction is permitted at a given moment; **it does not guarantee space to schedule**.

### 2.1. Voluntary vs. Involuntary Disruptions

| Scenario | How does PDB apply? |
| --- | --- |
| `kubectl drain` (uses Eviction API by default) | **Yes**: drain can be rejected or paused if eviction would violate the PDB. |
| Node upgrade/maintenance tools using the Eviction API | **Yes**: the same budget rules apply. |
| Direct requests to the Eviction API | **Yes**: the API checks applicable PDBs. |
| Sudden node power loss, hardware failure, or network disconnect | **Cannot prevent**: this is an involuntary disruption. |
| Container crash, Pod OOMKilled, or readiness failure | **Cannot prevent** the failure; losing Ready Pods reduces the remaining eviction budget. |
| Direct `kubectl delete pod` | **Not protected by the Eviction API PDB check**; direct deletion can exceed the budget. |
| Deployment rolling updates or replica count changes | **Not directly throttled by PDB** via the Eviction API; controllers use their own rollout/scaling rules. |
| Force deletion, actions bypassing eviction, or node loss | Can bypass PDB protection; requires separate operational procedures. |

A PDB reduces the risk of **disruption from controlled maintenance**. It is not an SLA, does not guarantee replica distribution across nodes or zones, and cannot compensate for a single-replica application.

### 2.2. Why does the Ready status matter?

Kubernetes determines whether a Pod is "healthy" in PDB calculations based on the **`Ready=True`** condition; a Pod simply being in the `Running` phase is not enough. For example, if 4 replicas exist but only 2 Pods are Ready, `currentHealthy` is typically 2, not 4.

Readiness can drop because containers are still starting, probes fail, dependency connectivity breaks, or Pods are terminating. When no budget remains, a blocked drain can be **correct safety behavior** reflecting degraded application availability, not necessarily a drain bug.

## 3. Two Ways to Declare a Budget

In `PodDisruptionBudget.spec`, declare **one of the two** fields:

- `minAvailable`: minimum number of healthy Pods that must remain.
- `maxUnavailable`: maximum number of Pods allowed to be unavailable relative to the total desired replicas.

**Never declare both** `minAvailable` and `maxUnavailable` in the same PDB.

### 3.1. `minAvailable`: How Many Ready Pods Must Remain?

Suppose an application has 4 Ready Pods, and the PDB specifies:

```yaml
spec:
  minAvailable: 3
```

The system must keep **at least 3 healthy Pods**. When all 4 are Ready, 1 Pod disruption is allowed. Once one Pod is evicted and Ready count drops to 3, the budget drops to 0 until the application regains another Ready Pod.

`minAvailable` can be an integer or a percentage string such as `"75%"`:

```yaml
spec:
  minAvailable: "75%"
```

Percentage values are calculated against the desired Pod count inferred from the matching workload controller and **rounded up**. With 7 replicas, `minAvailable: "75%"` requires `ceil(7 × 0.75) = 6` healthy Pods; if all 7 are Ready, one disruption is allowed.

Absolute integers are useful when the system genuinely requires a fixed capacity floor—for instance, always keeping at least 3 serving replicas. Watch out when HPA or operators scale below that threshold: a PDB does not block scaling down, but it can cause all subsequent evictions to remain blocked indefinitely.

### 3.2. `maxUnavailable`: How Many Pods Can Be Lost at Most?

With 4 replicas and PDB:

```yaml
spec:
  maxUnavailable: 1
```

The budget allows at most **1 unhealthy Pod** relative to desired replicas. When all 4 are Ready, 1 can be evicted. When 3 remain Ready, the eviction budget is 0.

Similarly, the value can be a percentage:

```yaml
spec:
  maxUnavailable: "25%"
```

With 7 replicas, the maximum unavailable Pods is rounded **up**: `ceil(7 × 0.25) = 2`. Thus, the number of Pods that must stay healthy is `7 - 2 = 5`, meaning up to 2 Pods can be lost when all 7 are Ready. Rounding up `maxUnavailable` can permit an actual disruption percentage **higher** than the percentage written in the manifest for small workloads.

To use `maxUnavailable`, selected Pods must belong to a workload controller with a definable desired scale via the `scale` subresource; Deployments and StatefulSets are common examples. For Pods not managed by a compatible controller, an integer `minAvailable` is usually more predictable.

### 3.3. Formulas to Understand Status

Let:

- `N` = `expectedPods`, the total desired Pods of associated controllers that the PDB can identify.
- `H` = `currentHealthy`, the current Ready Pods counted as healthy by the PDB.
- `D` = `desiredHealthy`, the minimum healthy Pods required after budget calculation.

With integer `minAvailable: m`:

```text
D = m
```

With percentage `minAvailable: "p%"`:

```text
D = ceil(N × p / 100)
```

With integer `maxUnavailable: u`:

```text
D = N - u
```

With percentage `maxUnavailable: "p%"`:

```text
D = N - ceil(N × p / 100)
```

Under normal conditions with no evictions in progress, remaining allowed disruptions approximate:

```text
disruptionsAllowed = max(H - D, 0)
```

This is a mental model for calculating budgets. The PDB controller also accounts for Pods currently disrupted or granted eviction, Pod deletion state, and sync status; **the actual `.status.disruptionsAllowed` is what you must read before maintenance**, rather than relying solely on manual calculation if status has not converged.

### 3.4. Numerical Comparison Table

Assuming all replicas start Ready and no eviction is currently in progress:

| Desired Replicas | PDB | `desiredHealthy` | Allowed Disruptions | Interpretation |
| ---: | --- | ---: | ---: | --- |
| 4 | `minAvailable: 3` | 3 | 1 | Always keep at least 3 Pods healthy. |
| 4 | `maxUnavailable: 1` | 3 | 1 | Allow 1 Pod to be unhealthy. |
| 7 | `minAvailable: "75%"` | 6 | 1 | `ceil(5.25) = 6`. |
| 7 | `maxUnavailable: "25%"` | 5 | 2 | `ceil(1.75) = 2` allowed unavailable. |
| 3 | `minAvailable: 2` | 2 | 1 | One Pod can be evicted. |
| 1 | `minAvailable: 1` | 1 | 0 | Cannot evict the sole Pod when 1 healthy must remain. |
| 1 | `maxUnavailable: 1` | 0 | 1 | **Allows evicting the sole Pod**, potentially causing downtime. |
| 1 | `maxUnavailable: "30%"` | 0 | 1 | `ceil(0.3) = 1`; even a small percentage can allow total disruption. |

**Do not treat `minAvailable: "75%"` and `maxUnavailable: "25%"` as always equivalent.** With 7 Pods, they produce different results because both percentage calculations round up.

## 4. PDB Structure and Selecting the Right Pods

A typical PDB looks like this:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: demo
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: web
```

Explanation:

| Field | Purpose |
| --- | --- |
| `apiVersion: policy/v1` | Stable PDB API in modern Kubernetes. |
| `metadata.namespace` | PDB is **namespace-scoped**; it does not protect Pods in other namespaces. |
| `spec.selector` | Selects Pods governed by the PDB, typically matching labels in the Deployment/StatefulSet template. |
| `spec.minAvailable` | Sets the minimum Ready Pod floor; use only one of the two budget fields. |
| `spec.maxUnavailable` | Alternative specifying the count or percentage of Pods allowed unavailable. |
| `spec.unhealthyPodEvictionPolicy` | Option controlling eviction behavior for Pods that are `Running` but not Ready; analyzed later. |

**Selector warning:** in `policy/v1`, an empty selector `selector: {}` can match **all Pods in the namespace**, causing unintended side effects; a `null`/unset selector behaves differently. Use explicit label selectors and verify which Pods are actually selected. Avoid overly broad shared labels like `app: backend` when multiple independent workloads share that label.

Additionally, overlapping PDB selectors targeting the same Pod can prevent evictions from working as intended. Design each replica group with a clear budget and avoid placing one Pod under multiple PDBs. Sharing labels between a Deployment and a PDB only makes sense when that replica set truly represents the availability group to protect.

## 5. Complete Example: Deployment, Service, and PDB

Suppose a web API runs 4 replicas and needs at least 3 Ready replicas during node maintenance. Below is an illustrative manifest for an **already existing** `demo` namespace. The `nginx:stable` image is convenient for labs; in production, pin a tested version/digest and use the application's real readiness endpoint.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
spec:
  replicas: 4
  selector:
    matchLabels:
      app: web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: demo
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: web
```

When all 4 Pods are Ready, `web-pdb` typically allows 1 eviction. During a drain, kubelet terminates an old Pod and the Deployment creates a replacement Pod toward desired state. Once Ready Pods drop to 3, the PDB blocks any further eviction until a new Pod becomes Ready.

**Alternative** configuration if you prefer expressing the budget by allowed unavailable Pods:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: demo
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: web
```

These two PDB manifests share the same name and are **mutually exclusive alternatives**, not two PDBs to apply simultaneously. At 4 replicas, they generally produce the same budget. When scaled up to 6 replicas, `minAvailable: 3` can allow up to 3 unready Pods, whereas `maxUnavailable: 1` still permits only 1. When scaled down to 2, `minAvailable: 3` becomes unachievable in steady state—blocking all subsequent evictions—whereas `maxUnavailable: 1` scales relative to 2 replicas.

**Note:** `Deployment.strategy.rollingUpdate.maxUnavailable: 1` here is a separate setting for the Deployment's rollout process. Happening to share the same value as the PDB **does not make the two mechanisms interchangeable**.

## 6. Observing Budgets on the Cluster

Before draining a node or changing a PDB, gather **read-only** information:

```bash
kubectl get deployment web -n demo -o wide
kubectl get pods -n demo -l app=web -o wide
kubectl get pdb -n demo
kubectl describe pdb web-pdb -n demo
kubectl get pdb web-pdb -n demo -o yaml
kubectl get events -n demo --sort-by=.metadata.creationTimestamp
```

Fields commonly present in a PDB's `status`:

```yaml
status:
  observedGeneration: 1
  expectedPods: 4
  desiredHealthy: 3
  currentHealthy: 4
  disruptionsAllowed: 1
```

These are **illustrative values**, not live cluster output. In actual YAML, each key appears once; field ordering and additional fields may vary by API/object version.

| Field | Interpretation in Example |
| --- | --- |
| `status.expectedPods` | The controller expects 4 matching replicas in total. |
| `status.desiredHealthy` | The budget requires at least 3 healthy Pods. |
| `status.currentHealthy` | 4 Pods are currently Ready and counted healthy. |
| `status.disruptionsAllowed` | 1 more disruption can currently be permitted. |
| `status.observedGeneration` | Latest PDB spec generation processed by the controller. |
| `status.conditions` | For example, the `DisruptionAllowed` condition with `status`, `reason`, and `message` explaining why budget is or is not available. |
| `status.disruptedPods` | Pods whose evictions were accepted and are within the tracking window, if any. |

If `status.observedGeneration` lags behind `metadata.generation`, status may not yet reflect your latest edit. If `disruptionsAllowed` does not match expectations, inspect the selector, desired replica count, Pod Ready state, ongoing evictions, and controller status. Never manually edit `status`: it is maintained by the controller.

### 6.1. Distinguishing PDB Columns from Pods

`kubectl get pdb -n demo` typically displays `MIN AVAILABLE` or `MAX UNAVAILABLE` and an `ALLOWED DISRUPTIONS` column. That column indicates **remaining evictions permitted by the PDB**, not running replicas. Inspect further:

```bash
kubectl get deploy web -n demo
kubectl get pod -n demo -l app=web -w
kubectl describe pod POD_NAME -n demo
kubectl describe pdb web-pdb -n demo
```

Replace `POD_NAME` with an actual Pod. From `describe pod`, inspect `Ready`, readiness probes, Events, terminating Pods, and scheduling conditions. Even when Pods are Ready, a Deployment's `AVAILABLE` count can be lower than `READY` in some scenarios due to `minReadySeconds`; read each field in context.

## 7. Why Does `kubectl drain` Get Blocked?

During maintenance, a common command is:

```bash
kubectl drain NODE_NAME --ignore-daemonsets --timeout=10m
```

This command modifies cluster state: it marks the node unschedulable and attempts to evict eligible Pods. Run it only after verifying the right node and planning maintenance. Depending on Pods with local data, unmanaged Pods, or other conditions, drain may require separate handling; do not mechanically add `--force` or `--delete-emptydir-data`.

Typical error:

```text
Cannot evict pod as it would violate the pod's disruption budget
```

Meaning: the API Server denied eviction because the associated PDB budget is not satisfied. Drain tools normally retry; if no replacement Pod becomes Ready, drain can time out or remain blocked.

### 7.1. A Safe Drain Cycle with 4 Replicas

Suppose 4 Ready Pods are spread across nodes with `minAvailable: 3`:

| Stage | Ready Pods | Expected `disruptionsAllowed` | What Happens |
| --- | ---: | ---: | --- |
| Initial | 4 | 1 | One eviction can be accepted. |
| After Pod A eviction accepted, before new Pod Ready | 3 | 0 | Eviction of Pod B is blocked. |
| Replacement for Pod A becomes Ready | 4 | 1 | Another Pod can now be evicted. |
| Another Pod fails readiness, leaving 2 Ready | 2 | 0 | No budget; resolve unhealthy state first. |

At a specific instant, the controller may record a Pod as undergoing disruption, dropping `disruptionsAllowed` as soon as eviction is granted—even before Ready count drops. The table illustrates steady-state steps for intuition rather than millisecond-accurate controller transitions.

### 7.2. Why Doesn't the Budget Recover After Waiting?

Investigation order:

1. **Count truly Ready replicas:** `kubectl get pods -n NS -l app=...`, `kubectl get deployment/statefulset`, `describe pod`. If Ready Pods are missing, look for readiness failures/CrashLoopBackOff, image issues, volumes, config, or resource problems.
2. **See why replacement Pods are Pending:** `kubectl describe pod` reveals `FailedScheduling`, insufficient CPU/RAM, taints/tolerations, node affinity, topology/anti-affinity, or volume zone constraints.
3. **Check remaining node capacity:** `kubectl get nodes`, `kubectl describe node NODE_NAME`; cordoned nodes accept no new Pods. If every eligible node is cordoned, replacement Pods have nowhere to run.
4. **Inspect the PDB:** does the selector match the right workload? Is `desiredHealthy` greater than current desired replicas? Are evictions in flight, is the controller out of sync, or do multiple PDBs overlap?
5. **Check HPA/rollout controllers:** is the workload scaling down, rolling out, switching revisions, or constrained by replica/resource limits?

An overly strict PDB can protect running Pods while blocking maintenance progress. That is not automatically a good reason to delete the PDB: restore Ready Pods or add nodes/replicas first if uninterrupted service is the goal.

## 8. PDB and Rolling Updates: Two Different `maxUnavailable` Fields

This is a frequent source of operational confusion.

| Criterion | PDB `spec.maxUnavailable` | Deployment `strategy.rollingUpdate.maxUnavailable` |
| --- | --- | --- |
| Object | `PodDisruptionBudget` (`policy/v1`). | `Deployment` (`apps/v1`). |
| Scope | Pods matched by the PDB selector in the namespace. | Pods belonging to the Deployment during rollout. |
| Applied when | Eviction requests arrive via the Eviction API, such as drains. | Deployment controller replaces old replicas with new ones during a rolling update. |
| Based on | Desired replicas and Ready Pods of the protected workload. | Desired replicas, rollout availability, combined with `maxSurge` and rollout conditions. |
| Blocks rolling updates directly? | Does not directly control rolling update execution. | Yes; it is a threshold of the rollout strategy itself. |
| Controls node drains? | Yes, when drain uses the Eviction API. | Not directly. |

If an ongoing Deployment rollout leaves multiple Pods unready, the PDB may report `disruptionsAllowed: 0` and block a drain **at the same time**. This is an indirect interaction: the rollout lowered `currentHealthy`, not because the PDB governs individual rollout steps.

When deploying a new version, check readiness, Deployment `maxSurge`/`maxUnavailable`, and cluster capacity. When maintaining nodes, check PDBs and Ready Pods. Never treat a successful `kubectl rollout status` as proof that every node can immediately be drained.

## 9. Edge Cases That Easily Cause Outages

### 9.1. Only One Replica

With `replicas: 1`:

- `minAvailable: 1` or `minAvailable: "100%"` allows **0 evictions** when the sole Pod is Ready, blocking node drains unless conditions change.
- `maxUnavailable: 1` allows evicting the sole Pod: simple for maintenance, but the service goes down until the replacement Pod becomes Ready.
- `maxUnavailable: "30%"` can also allow 1 eviction because percentages round up.

No PDB setting can turn a single replica into a continuously available service during Pod termination. If zero downtime is required, design the application for multiple concurrent serving replicas with enough capacity and distributed scheduling.

### 9.2. Scale Changes: HPA or Manual Scaling

`minAvailable: 3` sets a **fixed** floor. With 6 Ready replicas, it can theoretically allow 3 evictions; with 2 desired replicas, the threshold of 3 is unreachable, leaving a budget of 0. The PDB does not block HPA or controllers from scaling down to 2.

`maxUnavailable: 1` scales its allowance relative to current desired replicas. `maxUnavailable: "25%"` adapts to scale but exhibits rounding effects at small counts. When using HPA, model `minReplicas`, `maxReplicas`, and typical operating counts—not just the current Pod count.

### 9.3. Multiple Ready Pods Co-Located on One Node

A PDB may allow an eviction and still leave insufficient availability if a node or zone suffers an involuntary failure. A PDB **does not guarantee replica distribution**. Combine it with `topologySpreadConstraints` or appropriate pod anti-affinity, sufficient replicas, spare capacity, and rollout strategies to reduce correlated failures.

### 9.4. Stateful Workloads and Volumes

For StatefulSets with PersistentVolumes, replacement Pods may wait for volume detach/attach or a node in the right zone, delaying `disruptionsAllowed` recovery. A PDB does not speed up volume attachment, restore data, or guarantee database quorum. For example, a 3-member distributed store needing a quorum of 2 might set `minAvailable: 2` as one layer of protection, but leader election, replication, fencing, and recovery latency must be designed separately.

### 9.5. PDB Does Not Replace Graceful Shutdown

Once an eviction is accepted, the application still needs to handle termination signals, close connections, flush data appropriately, complete in-flight requests, and have a realistic `terminationGracePeriodSeconds`. Transitioning readiness to NotReady to stop new traffic must also align with endpoint and load balancer propagation delays. A PDB controls the **count** of Pods disrupted via eviction, not shutdown quality.

### 9.6. Empty or Overlapping Selectors

A PDB with `selector: {}` in `policy/v1` can unintentionally cover every Pod in the namespace. If two PDBs match the same Pod, eviction requests can be rejected because a single valid budget cannot be determined. Verify `spec.selector` and matching Pods carefully before applying in busy namespaces.

## 10. Handling Unhealthy Pods During Drain: `unhealthyPodEvictionPolicy`

A tricky case occurs when a Pod is stuck `Running` with `Ready=False` while the PDB budget is exhausted. To prevent a broken, unrecoverable Pod from stalling drains indefinitely, PDBs support `spec.unhealthyPodEvictionPolicy` on Kubernetes versions with this feature.

| Value | Behavior for `Running` but Not-Ready Pods |
| --- | --- |
| `IfHealthyBudget` (default) | Only allows evicting unhealthy Pods when the protected application **is not already disrupted**, typically `currentHealthy >= desiredHealthy`. |
| `AlwaysAllow` | Allows evicting unhealthy Pods even when the PDB budget is exhausted. Healthy Pods remain subject to normal PDB rules. |

Example configuration:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: demo
spec:
  minAvailable: 3
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: web
```

`AlwaysAllow` is useful when a broken Pod cannot serve and must be cleared off a node to continue maintenance. However, **do not use it to mask readiness bugs or capacity shortages**; if all Pods are unhealthy, the service is already down. Observe the system and choose policy according to operational requirements. On older clusters, verify that the API Server supports this field before deploying.

## 11. Controlled Node Maintenance Procedure

### Before Draining

1. Identify the node, critical workloads, and affected namespaces; record current Ready replica counts, PDBs, and Service endpoints.
2. Read `disruptionsAllowed` for each PDB protecting Pods on the node. If 0, identify the cause and recovery plan before draining.
3. Confirm remaining nodes have sufficient CPU/memory, volume placement, affinity/tolerations, and quotas for replacement Pods.
4. Avoid concurrently maintaining multiple nodes hosting replicas of the same service if budget or capacity cannot support it.
5. Prepare a recovery/rollback plan; monitor error rates, latency, and time for Pods to return Ready.

Inspection commands:

```bash
kubectl get nodes -o wide
kubectl get pods -A -o wide --field-selector spec.nodeName=NODE_NAME
kubectl get pdb -A
kubectl describe node NODE_NAME
kubectl get deployments,statefulsets -n demo
kubectl get pods -n demo -o wide
```

### During Draining

After change approval and verifying the target node:

```bash
kubectl drain NODE_NAME --ignore-daemonsets --timeout=10m
```

In another terminal:

```bash
kubectl get pods -n demo -l app=web -w
kubectl get pdb web-pdb -n demo -w
kubectl get events -n demo --sort-by=.metadata.creationTimestamp
```

If you hit a PDB error, read `kubectl describe pdb` and Pod status; do not automatically switch to `kubectl delete pod --force` or alter PDB settings without impact analysis. If Pods stay Pending, resolve capacity/scheduling/volume issues or defer maintenance.

### After Maintenance

Only once the node can accept workloads again and infrastructure checks pass:

```bash
kubectl uncordon NODE_NAME
kubectl get node NODE_NAME
kubectl get pods -n demo -l app=web -o wide
kubectl get pdb web-pdb -n demo -o yaml
```

Verify Ready Pods meet targets, PDB budget recovers, the application serves requests through Service/Ingress/Gateway, and no abnormal restarts or error spikes appear. `uncordon` allows new Pods to schedule on the node, but it does not prove the node or application has recovered; verify with metrics and live requests.

## 12. Exercises: Budget Calculation and Diagnosis

### Exercise A: Calculate Budget Before Maintenance

Application `order-api` has 5 desired replicas, but only 4 Pods are Ready because one Pod is Pending.

1. With `minAvailable: 4`, calculate `desiredHealthy` and remaining allowed evictions assuming no eviction is in progress.
2. With `maxUnavailable: 1`, how does the result differ?
3. If the Pending Pod becomes Ready, how do allowed evictions change?
4. Why can you not replace `maxUnavailable: 1` with `maxUnavailable: "20%"` and assume all scales behave identically?

**Answer:** For both (1) and (2), `N=5`, `H=4`, `D=4`, so `disruptionsAllowed=0`. Once all 5 are Ready, 1 eviction is allowed. `"20%"` at 5 replicas rounds up to 1; however, when scaled down to 1 replica, `ceil(1×20%)=1` still permits losing the sole Pod, whereas operational requirements may differ. When scaled up to 11, `ceil(11×20%)=3`, so it is no longer equivalent to the absolute integer 1.

### Exercise B: Why Is Drain Blocked?

A 3-replica StatefulSet has PDB `minAvailable: 2`. Before drain, 3 Pods are Ready, so one Pod is evicted. The replacement Pod stays Pending because its volume can only attach in a zone lacking available nodes. Draining the next node fails with:

```text
Cannot evict pod as it would violate the pod's disruption budget
```

**Question:** Should you lower `minAvailable` to 1 to continue draining? What evidence should you inspect? Can the PDB fix the volume issue itself?

**Guided Answer:** You cannot decide from the error message alone. Check `currentHealthy`, `desiredHealthy`, `disruptionsAllowed`, Pending Pod Events, PVC/PV topology, zones, node capacity, and application quorum. With only 2 Ready, another eviction could drop the application below availability thresholds or lose quorum. Prioritize adding an eligible node or restoring the replacement Pod before continuing maintenance. A PDB cannot fix volume or scheduling issues.

### Exercise C: Choosing Policy When HPA Changes Replicas

A Deployment is scaled by HPA from 3 to 12 replicas at peak hours and back down to 3. Operations requires "during drains, at most one replica disrupted at a time."

**Options:** `minAvailable: 2`, `maxUnavailable: 1`, or `maxUnavailable: "25%"`?

**Answer:** `maxUnavailable: 1` best expresses the **at most one replica** constraint across scales. `minAvailable: 2` at 12 replicas would allow many Pods to be evicted; `maxUnavailable: "25%"` at 12 replicas would allow 3. Also verify remaining capacity and behavior when HPA scales down to its minimum.

### Exercise D: Difference Between Rollout and Drain

A Deployment has `replicas: 4`, `strategy.rollingUpdate.maxUnavailable: 1`, and PDB `minAvailable: 4`.

**Question:** During an image update, will the PDB block all Pod updates by the Deployment? During a node drain via the Eviction API, will evicting a Ready Pod be allowed?

**Answer:** A PDB does not directly control rolling updates; the Deployment follows its own rollout rules. Conversely, PDB `minAvailable: 4` when only 4 are Ready allows 0 evictions. A rollout can proceed while a node drain waits. In practice, monitor Ready Pods and `maxSurge` before combining rollouts with node maintenance.

## 13. Field Checklist

- [ ] Confirm whether the operation is an **Eviction API** request (drain/maintenance) or another disruption type.
- [ ] Verify PDB `policy/v1`, namespace, selector, and matched Pods; avoid empty or overlapping selectors.
- [ ] Declare only one of `minAvailable` or `maxUnavailable`; recalculate for both HPA min and max replicas.
- [ ] Understand percentage **round-up** rules, especially for 1–3 replica workloads.
- [ ] Read `expectedPods`, `desiredHealthy`, `currentHealthy`, `disruptionsAllowed`, conditions, and `observedGeneration`.
- [ ] If budget is 0, find the cause: NotReady Pods, Pending Pods, rollout, scale-down, or in-progress evictions.
- [ ] Confirm nodes, capacity, zones, volumes, and affinity for replacement Pods before draining.
- [ ] Distinguish PDB `maxUnavailable` from `Deployment.rollingUpdate.maxUnavailable`.
- [ ] Evaluate `unhealthyPodEvictionPolicy` if Running-but-NotReady Pods stall drains.
- [ ] Perform maintenance incrementally with monitoring; check readiness, Service endpoints, live requests, error rates, and PDB status afterward.

**Remember:** `minAvailable` sets the *minimum healthy floor to keep*; `maxUnavailable` sets the *maximum unavailability permitted*. Both only govern **voluntary eviction** requests through the PDB. They work effectively when paired with enough replicas, distributed scheduling, accurate readiness probes, and sufficient capacity to replace Pods after disruption.
