# How PDB Controls Voluntary Evictions and Which Cases Are Unprotected

A system with three `Ready` Pods can still go down if all three are moved off nodes at the same time. In Kubernetes, **PodDisruptionBudget (PDB)** helps limit how many serving Pods can be disrupted by **voluntary operations using the Eviction API**, such as node maintenance with `kubectl drain`. However, a PDB **does not guarantee continuous application availability** and cannot prevent every way a Pod disappears.

This lesson belongs to the **Availability and Disruptions** chapter of module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. In the context of Kubernetes operations—from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling—we treat PDB as a mechanism that protects **current available capacity** during transitions from desired state to new state. The focus is knowing what a PDB protects, identifying what falls outside its scope, and performing maintenance or troubleshooting safely.

## 1. Distinguishing Voluntary Eviction from Involuntary Disruption

In Kubernetes, the term *eviction* is easily confused because two distinct mechanisms exist:

- **Eviction API**: a client requests Pod removal via the `pods/eviction` subresource. The API server checks applicable PDBs before allowing the voluntary disruption. This is the core domain of PDBs.
- **Kubelet node-pressure eviction**: kubelet autonomously reclaims Pods when a node runs low on resources such as memory, disk, or PIDs. Because this does not go through the Eviction API, **a PDB cannot stop it**.

To know whether a PDB can protect a workload, do not merely ask "Is the Pod being deleted?"; ask **who initiated the disruption and through which API**.

| Scenario | Controlled by PDB? | Reason |
| --- | --- | --- |
| `kubectl drain` using the Eviction API (default) | **Yes**, for Pods matching the selector and governed by the PDB | `drain` requests eviction; the API can reject it if it violates the budget |
| Maintenance tools / cluster autoscaler requesting eviction via the Eviction API | **Yes**, if they actually use that API | PDB is evaluated per eviction request |
| A Pod deleted directly with `kubectl delete pod` | **No** | Pod DELETE requests bypass Eviction API PDB checks |
| `kubectl drain --disable-eviction` | **No** | This flag falls back to Pod DELETE, bypassing PDB enforcement |
| Deployment or StatefulSet rolling out a new version via controller updates | **Does not directly block rollouts** | Workload controllers are not throttled by PDBs via the Eviction API; Pods made unavailable by the rollout still affect PDB counts |
| Node failure, power outage, disconnect, or zone failure | **No** | Involuntary disruption; PDB cannot prevent physical or infrastructure faults |
| Pod evicted by kubelet due to RAM/disk exhaustion | **No** | This is node-pressure eviction, not the Eviction API |
| Container crash or `OOMKilled` | **No** | PDB does not prevent process crashes inside a Pod; lost readiness merely lowers healthy Pod count |
| Scheduler preemption to free resources for higher-priority Pods | **Not guaranteed** | The scheduler considers PDBs on a *best-effort* basis, but may still preempt Pods in violation of a PDB |

A PDB controls **the amount of voluntary disruption permitted at decision time**; it does not clone Pods, create capacity, fix readiness probes, or keep a dying node alive. Creating replacement Pods is the job of controllers like Deployments, ReplicaSets, or StatefulSets, while the scheduler must find eligible nodes for the new Pods.

## 2. Where Does PDB Fit in the Node Maintenance Workflow?

When an operator runs `kubectl drain`, the standard sequence is:

1. Mark the node **unschedulable** (*cordon*) so the scheduler stops placing regular new Pods on it.
2. Identify Pods to relocate; special Pods such as DaemonSet Pods, static/mirror Pods, or Pods with local data are handled per `drain` rules.
3. Send **Eviction API** requests for evictable Pods.
4. The API server checks matching PDBs and budget state. If no disruptions remain, the request can be rejected, commonly with `429 Too Many Requests`; `drain` retries rather than bypassing the safeguard.
5. Once eviction is accepted, the Pod begins terminating; the controller creates/replaces Pods toward desired state and the scheduler allocates resources. Replacement Pods must pass readiness before the budget can recover.

```mermaid
flowchart TD
    A[Operator requests node drain] --> B[Cordon node]
    B --> C[Drain sends pods/eviction requests]
    C --> D{Does PDB still allow disruptions?}
    D -->|Yes| E[Eviction accepted]
    D -->|No| F[Return error or wait to retry]
    E --> G[Old Pod terminates]
    G --> H[Controller maintains desired replica count]
    H --> I[Scheduler places new Pod on eligible node]
    I --> J[New Pod Ready, budget recovers]
    J --> C
    F --> K[Inspect PDB, readiness, and capacity]
```

**Cordoning does not mean draining is complete.** A node can show `SchedulingDisabled` while Pods keep running because a PDB blocks eviction, a Pod lacks a controller, or another constraint applies. Never assume `kubectl drain` succeeded merely because the node turned unschedulable.

This protection scope is **per Pod matching a selector inside a namespace**, not a Service-level guarantee. A Pod can still report `Ready=True` while application logic is broken, database connectivity is lost, or dependencies fail; a PDB will not automatically detect those failures.

## 3. Configuring a PDB and Calculating the Budget

A PDB normally includes `apiVersion: policy/v1`, `kind: PodDisruptionBudget`, `spec.selector`, and **exactly one** of `minAvailable` or `maxUnavailable`.

Suppose Deployment `checkout` has three replicas labeled `app: checkout` in namespace `shop`:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout
```

If all three Pods are counted healthy, the PDB allows **one** voluntary disruption at that time. Once a Pod stops being Ready and only two healthy Pods remain, the PDB blocks subsequent evictions until healthy Pod count recovers per budget.

An equivalent threshold configuration for a three-replica Deployment is:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
  namespace: shop
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout
```

**Do not specify both** `minAvailable` and `maxUnavailable`. These two examples are **alternative configurations for the same PDB**. `maxUnavailable` works well when all Pods selected by the PDB belong to **the same controller** with a well-defined desired replica count. If a selector spans multiple controllers or unmanaged Pods, avoid `maxUnavailable` in that manner; scope the PDB cleanly to a workload, or consider `minAvailable` where appropriate.

### Formulas and Rounding Behavior

For a stable workload with `N` expected Pods:

- `minAvailable: M`: requires at least `M` healthy Pods; if expressed as a percentage, it is calculated against expected Pods and **rounded up**.
- `maxUnavailable: U`: allows at most `U` unavailable Pods; if expressed as a percentage, the count of Pods allowed unavailable is **rounded up**. Desired healthy Pods approximate `N - U`.
- With no disruptions in progress and up-to-date controller status, the maximum additional evictions can be conceptualized as `max(0, currentHealthy - desiredHealthy)`. **The authoritative value is `status.disruptionsAllowed`**, since the controller also tracks pending requests, Pod states, and observed metrics.

| Expected Replicas | Configuration | Minimum Healthy Pods Required | If All Are Healthy, How Many Pods Can Be Evicted Sequentially Before Waiting for Recovery? |
| ---: | --- | ---: | ---: |
| 3 | `minAvailable: 2` | 2 | 1 |
| 3 | `maxUnavailable: 1` | 2 | 1 |
| 3 | `minAvailable: "80%"` | 3 because `ceil(2.4)=3` | 0 |
| 3 | `maxUnavailable: "30%"` | 2 because `ceil(0.9)=1` allowed missing | 1 |
| 5 | `maxUnavailable: "30%"` | 3 because `ceil(1.5)=2` allowed missing | 2 |
| 1 | `minAvailable: 1` | 1 | 0 |

Percentages are calculated against the **desired scale of the workload**, not the instantaneous number of `Ready` Pods. When HPA or a controller scales replicas, the budget can change with the new replica count. `minAvailable: "100%"` or `maxUnavailable: 0` generally leaves **no room for voluntary eviction** when the workload is at desired capacity.

### `selector` Defines the Protection Scope

A PDB only selects Pods **within the PDB's own namespace**. Keep the selector narrow enough to cover only the target workload and match actual Pod labels:

```bash
kubectl -n shop get deployment checkout --show-labels
kubectl -n shop get deployment checkout \
  -o jsonpath='{.spec.selector.matchLabels}{"\n"}'
kubectl -n shop get pods -l app=checkout -o wide --show-labels
kubectl -n shop get pdb checkout-pdb -o yaml
```

**Warning when using `policy/v1`:** `spec.selector: {}` is an empty selector and **matches every Pod in the namespace**. It can unintentionally cause one PDB to govern unrelated applications. This differs from how empty selectors were handled in `policy/v1beta1`. Avoid using `{}` simply because you are unsure of the exact labels. If a selector matches zero Pods, the PDB offers no protection to the workload you assumed was covered.

## 4. Reading PDB Status to Understand Why Eviction Is Blocked

Key information lives in `.status`, updated by the Kubernetes controller:

| Field | Diagnostic Meaning |
| --- | --- |
| `status.expectedPods` | Number of Pods expected by the workload/controller matched by the PDB |
| `status.currentHealthy` | Number of Pods currently counted healthy, primarily based on Pod `Ready` status |
| `status.desiredHealthy` | Minimum healthy Pods required by the budget |
| `status.disruptionsAllowed` | Additional voluntary evictions currently acceptable |
| `status.disruptedPods` | Pods recently accepted for eviction whose updates/deletions are still in progress |
| `metadata.generation` / `status.observedGeneration` | Compares whether the controller has observed the latest PDB spec |

Inspect from overview down to specific Pods:

```bash
NS=shop
APP=checkout
PDB=checkout-pdb

kubectl -n "$NS" get pdb
kubectl -n "$NS" describe pdb "$PDB"
kubectl -n "$NS" get pdb "$PDB" -o yaml
kubectl -n "$NS" get deployment "$APP" -o wide
kubectl -n "$NS" get pods -l app=checkout -o wide
kubectl -n "$NS" get events --sort-by=.lastTimestamp

# Read the key budget numbers directly.
kubectl -n "$NS" get pdb "$PDB" -o jsonpath='{.status.expectedPods}{" expected, "}{.status.currentHealthy}{" currentHealthy, "}{.status.desiredHealthy}{" desiredHealthy, "}{.status.disruptionsAllowed}{" disruptionsAllowed\n"}'
```

Example steady-state output:

```text
NAME           MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS   AGE
checkout-pdb   2               N/A               1                     3d

expectedPods=3, currentHealthy=3, desiredHealthy=2, disruptionsAllowed=1
```

If after an eviction `currentHealthy=2` and `desiredHealthy=2`, `disruptionsAllowed` usually drops to `0` and the next drain attempt must wait. If `currentHealthy=1` because two Pods failed readiness simultaneously, the budget **cannot fix that failure**; it only blocks further voluntary evictions while protected Pods remain.

`status.disruptionsAllowed` can change between when you read it and when a tool sends an eviction request. An eviction request may still fail due to race conditions or updating state. Therefore, reading `ALLOWED DISRUPTIONS: 1` is diagnostic data, **not a guarantee** that a large drain will succeed uninterrupted.

## 5. When `kubectl drain` Gets Stuck: Systematic Diagnosis

Suppose node `worker-2` needs maintenance. Before draining, check which Pods sit on that node and inspect related PDBs:

```bash
NODE=worker-2
kubectl get node "$NODE" -o wide
kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide
kubectl get pdb -A
kubectl -n shop describe pdb checkout-pdb
kubectl -n shop get pods -l app=checkout -o wide
```

Only after preparing for maintenance and evaluating recovery capacity should an operator execute the drain. Typical operational command example:

```bash
# Directly impacts workloads: run only within an approved maintenance window.
# --ignore-daemonsets skips DaemonSet-managed Pods.
kubectl drain worker-2 --ignore-daemonsets
```

If drain reports errors like `Cannot evict pod as it would violate the pod's disruption budget`, that is a clear signal to inspect the PDB. However, **not every drain failure is caused by a PDB**. A node can fail to drain due to unmanaged Pods, Pods using `emptyDir`, DaemonSet Pods, static Pods, or a Pod stuck in `Terminating`.

| Symptom | What to Verify | Priority Remediation |
| --- | --- | --- |
| `ALLOWED DISRUPTIONS=0` while all Pods are Ready | Budget too tight for the replica count, e.g., single replica with `minAvailable: 1` | Scale up replicas and verify new Pods are Ready; adjust budget only when acceptable outage risk is understood |
| `currentHealthy < desiredHealthy` | Pods `NotReady`, `Pending`, `CrashLoopBackOff`, image pull, probe, PVC, or resource shortage | Fix why Pods are unready, verify scheduler/capacity, and restore healthy count |
| PDB `expectedPods` does not match expectations | Selector matches wrong Pods, HPA/scaling changed replicas, or mismatched controller ownership | Compare selector and ownerReferences; fix PDB scope in configuration source |
| PDB shows remaining budget yet drain is rejected | Budget sync lag, eviction in flight, or concurrent drains | Re-read `disruptionsAllowed`, `.status.disruptedPods`, Pods, and events; wait for replacements to turn Ready |
| Unmanaged Pod or Pod with `emptyDir` data | `drain` enforces rules to avoid deleting unrecoverable Pods or data | Identify owner and data criticality; add appropriate flags only after accepting risk |
| DaemonSet Pod remains on node | `drain` does not remove DaemonSet Pods via regular Eviction API | Use `--ignore-daemonsets` if appropriate; DaemonSet controller manages their lifecycle |
| Pod stuck in `Terminating` | `preStop` hook, grace period, finalizers, kubelet, or node/storage issue | Investigate shutdown path; avoid hasty force deletion if stateful data or locks exist |

The `--force` flag on `kubectl drain` handles certain **Pods not managed by a controller**; it **is not** a switch to override PDBs. `--delete-emptydir-data` accepts deleting ephemeral `emptyDir` data; it does not bypass PDBs either. In contrast, `--disable-eviction` switches `drain` to direct DELETE calls and **bypasses PDBs**, so it should never be used as a routine workaround for a budget protecting a workload.

Once drain finishes, the node remains cordoned; return it to scheduling only after maintenance completes and node checks pass:

```bash
# Only after the node is safe to accept workloads again.
kubectl uncordon worker-2
kubectl get nodes -o wide
```

## 6. `NotReady` Pods and `unhealthyPodEvictionPolicy`

A difficult situation arises when a Pod on a node needing maintenance stays `Running` with `Ready=False` for an extended period. For example, a 3-replica Deployment with PDB `minAvailable: 2` has one Pod in `CrashLoopBackOff`; `currentHealthy=2`, `desiredHealthy=2`. Evicting a healthy Pod must be blocked to preserve the two serving Pods. However, relocating the **already unhealthy Pod** off the node might also be restricted depending on the unhealthy-pod eviction policy.

PDB supports `spec.unhealthyPodEvictionPolicy` with two values:

| Value | Behavior for `Running` but Not-`Ready` Pods |
| --- | --- |
| `IfHealthyBudget` (default) | Allows evicting unhealthy Pods only when the protected application **is not** disrupted below budget (`currentHealthy >= desiredHealthy`) |
| `AlwaysAllow` | Allows evicting unhealthy `Running` Pods so nodes can drain even when the budget is degraded; healthy Pods remain governed by normal PDB limits |

Configure only after evaluating suitability for the workload:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
  namespace: shop
spec:
  minAvailable: 2
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: checkout
```

`AlwaysAllow` helps when a failing Pod blocks node maintenance, yet it **does not exempt healthy Pods from the budget** and does not cure the application. If a `NotReady` Pod is actually performing critical work or its readiness probe is misconfigured, re-evaluate the "unhealthy" assumption before enabling it. Likewise, do not enable this policy just to force drains through without investigating why the application lost readiness.

## 7. Cases a PDB Cannot Protect Against

### 7.1 Deployment Rollouts Are Not Directly Constrained by PDBs

Deployments use `RollingUpdate` settings (`maxSurge`, `maxUnavailable`, and `minReadySeconds`); those parameters govern scaling new and old ReplicaSets during version rollouts. A PDB **does not directly stop the Deployment controller** from scaling down the old ReplicaSet. Pods made unavailable by a rollout still reduce the healthy Pod count when the PDB evaluates **other evictions** like drains.

For example, a three-replica Deployment with `maxUnavailable: 1` and PDB `minAvailable: 3`: the Deployment can still roll out under its own strategy even though the PDB permits zero evictions. If a new replica is not yet Ready, the PDB's `disruptionsAllowed` stays even tighter, and a concurrent drain can block. Schedule maintenance to avoid overlapping rollouts, and inspect both **Deployment rollout status** and PDBs.

```bash
kubectl -n shop get deployment checkout -o yaml
kubectl -n shop rollout status deployment/checkout --timeout=60s
kubectl -n shop get replicasets -o wide
kubectl -n shop get pdb checkout-pdb
```

Do not modify a PDB to fix a Deployment rollout stalled by image, readiness, or resource issues. When new Pods fail to become Ready, resolve the image/configuration, probes, scheduling, PVCs, or dependent Services.

### 7.2 Direct Pod Deletion and Actions Bypassing the Eviction API

`kubectl delete pod <pod>`, controllers holding DELETE permissions, and drains invoked with `--disable-eviction` bypass PDB budget checks. The API server processes Pod DELETE requests using normal deletion logic; a PDB **is not** an admission policy forbidding DELETE calls.

Direct deletion or force-deletion commands are not safe ways to "test whether a PDB works." If a Pod uses persistent volumes or executes stateful transactions, force deletion risks creating two instances writing to data simultaneously while the old node has not actually stopped its process.

### 7.3 Node Failures, Kubelet Eviction, and Availability Zone Loss

A PDB cannot save Pods during node power loss, kernel panics, storage failure, control-plane network partitions, or zone outages. Nor does it stop kubelet from evicting Pods under node pressure or stop containers from getting `OOMKilled`.

If all three Pods of a Deployment reside on the same node or in the same zone, PDB `minAvailable: 2` **cannot save two Pods** when that failure domain goes down. True availability requires enough replicas, **topology spread** across zones/nodes, spare capacity, and healthy Service routing.

### 7.4 PDB Does Not Replace Readiness, Capacity, or Fault-Tolerant Apps

`Pod Ready=True` does not prove business logic succeeds; an app might return HTTP 500 or wrong responses. Conversely, an overly aggressive liveness probe can restart containers and cause outages even when the PDB never allowed an eviction. When replacement Pods stay `Pending` due to missing CPU, anti-affinity, taints/tolerations, or PVCs, a PDB cannot provision nodes or attach volumes to make them Ready.

For quorum-based workloads such as databases or consensus clusters, PDB thresholds must also reflect **quorum and replication semantics**. Having enough Ready Pods does not prove data is synced or a leader is elected. A PDB is a complementary safeguard around cluster logic; it does not replace application-level failover and consistency guarantees.

## 8. Practice Analyzing Three Incident Cases

### Case A — Single Replica Blocks Drain

**State:** Deployment `billing` has `replicas: 1`, PDB `minAvailable: 1`, and its sole Pod is Ready on `worker-2`. `kubectl get pdb` shows `ALLOWED DISRUPTIONS=0`.

**Explanation:** Evicting the sole Pod would drop healthy Pods from 1 to 0, below the PDB floor. `kubectl drain` using the Eviction API waits or rejects the eviction, even though the Pod is healthy.

**Remediation:** If the application supports concurrent instances, scale replicas to at least two, ensure the new Pod is Ready on another node, and verify the budget allows one eviction. If the architecture allows only one instance, plan a maintenance window or role handoff per runbook; never pretend zero downtime by deleting the PDB.

### Case B — Three Replicas, Only Two Healthy

**State:** Deployment `checkout` has three Pods: two Ready and one `Pending` due to `Insufficient cpu`. PDB `minAvailable: 2` shows `currentHealthy=2`, `desiredHealthy=2`, `disruptionsAllowed=0`. Maintenance on a node hosting a Ready Pod is blocked.

**Explanation:** The PDB is doing its job. Evicting another Ready Pod would leave only one serving instance. Adding PDBs or tweaking `maxSurge` arbitrarily will not create missing cluster capacity.

**Remediation:** Inspect `kubectl describe pod <pending-pod>`, requests/allocatable, affinity, taints, and node scaling options. Once the third Pod becomes Ready, the budget rises to 1 and nodes can be drained sequentially.

### Case C — Maintenance Succeeds, Yet an Outage Still Happens

**State:** Three Pods with PDB `minAvailable: 2` sit across three nodes. A drain using the Eviction API safely relocates one Pod. Immediately afterward, another node loses power, leaving only one Ready Pod.

**Explanation:** A PDB only regulates voluntary evictions at check time; it **cannot prevent** involuntary failures on other nodes. An availability budget is an operational guardrail, not a guarantee that the rest of the cluster will not fail.

**Remediation:** Maintain spare capacity, spread replicas across nodes/zones, monitor readiness and node alerts, and during maintenance, verify Pod replacements and full system health **before** moving on to another node.

## 9. Designing PDBs Alongside Other Availability Controls

A PDB should reflect business requirements rather than copying one template value across every Deployment.

| Mechanism | What It Protects | Relationship to PDB |
| --- | --- | --- |
| Replicas + controller | Maintains desired Pod count after Pod loss | Without replacement Pods, budgets cannot recover |
| Readiness probe | Signals whether a Pod can accept traffic | Drives `currentHealthy`; bad probes distort health counts |
| `topologySpreadConstraints` / pod anti-affinity | Spreads Pods across nodes/zones per constraints | Reduces risk of losing multiple Pods in one failure domain |
| Deployment `maxUnavailable` / `maxSurge` | Throttles new-version rollouts | Can lower available Pods even though PDB does not directly block rollouts |
| HPA and Cluster Autoscaler | Adjusts replica count and node capacity | HPA changes PDB scale; autoscaler must respect drain/eviction when removing nodes |
| Pod termination + `preStop` + `terminationGracePeriodSeconds` | Helps Pods stop receiving traffic and finish in-flight work | Accepted evictions still require clean shutdown |
| Service + EndpointSlice | Routes traffic to eligible endpoints | PDB does not ensure Services have healthy endpoints or succeeding requests |

For example, a web service requiring at least two active instances: deploy three replicas, set PDB `minAvailable: 2`, spread Pods across at least two nodes with topology spread, configure readiness probes reflecting real serving ability, reserve resources for replacement Pods, and drain sequentially. If traffic or quorum demands at least three instances, raise total replicas or accept maintenance windows rather than keeping three replicas with a PDB requiring all three Always Available.

Workload and PDB configurations must be evaluated **together**. Simply changing `minAvailable` to `0` to unblock a drain might complete maintenance while violating availability goals. When risky exceptions are needed, document impact scope and recovery steps before making changes.

## 10. Safe Operational Workflow: Before, During, and After Maintenance

### Before Maintenance

1. Identify user-facing workloads, Ready Pod counts, PDBs, Pod owners, topology, and the target node.
2. Check business requirements: how many lost instances can the service tolerate, and are there leaders/quorums, persistent volumes, or local sessions?
3. Verify other nodes have scheduling capacity and resources for replacements; review affinity, topology spread, PVCs, requests, and HPA.
4. Confirm no concurrent rollouts, migrations, or incidents are degrading availability; wait for budgets to recover if needed.
5. Verify RBAC permissions and rollback plans; `kubectl auth can-i create pods/eviction -n shop` verifies namespace eviction permissions.

### During Maintenance

Execute the drain per runbook and monitor progress. If `429` or PDB violation messages appear, **inspect** Pod status and why Pods are unready instead of forcing success with `--disable-eviction`. For stateful workloads, move nodes only after confirming data sync/failover safety.

```bash
kubectl -n shop get pdb -w
# In another terminal, watch Pods and nodes after drain begins.
kubectl -n shop get pods -l app=checkout -o wide -w
kubectl get nodes -o wide
```

`-w` watches changes continuously and stops with Ctrl+C. `ALLOWED DISRUPTIONS` may temporarily drop to 0 while new Pods are not yet Ready; do not launch parallel drains across multiple nodes based on desired replicas while ignoring live status.

### After Maintenance

Verify new Pods are Ready/Available, ReplicaSets or StatefulSets match desired state, Services have ready EndpointSlices, real business requests succeed, and error/latency metrics stay normal. Re-read PDBs to confirm budget recovery; `uncordon` the maintained node only when it is healthy and ready to rejoin the pool per procedure. Record drain duration, evicted Pod counts, PDB rejections, and follow-up improvements.

## 11. Misconceptions to Avoid

- **"With a PDB, Pods can never die."** False: PDBs only throttle voluntary evictions via the Eviction API; node failures, OOMs, kubelet pressure, and direct DELETEs can still terminate Pods.
- **"If drain is stuck, add `--force` to bypass the PDB."** False: `--force` handles unmanaged Pods; `--disable-eviction` bypasses PDBs and risks losing availability.
- **"PDB guarantees zero-downtime rollouts."** False: rollouts follow their own strategy; configure `maxUnavailable`, `maxSurge`, probes, and capacity.
- **"`ALLOWED DISRUPTIONS=1` means any Pod on the node can be deleted."** False: this count applies to Pods protected by that PDB, fluctuates over time, and does not resolve other drain blockers.
- **"Always setting `minAvailable: 100%` is safest."** This can make maintenance impossible; choose settings based on replica counts, SLOs, quorum, and replacement capacity.
- **"PDB replaces multi-zone redundancy or backups."** False: PDBs do not provide spare nodes, zones, storage, or data durability; design failure domains, recovery, and replication separately.

### Self-Check Questions

1. Why can `kubectl drain` be blocked by a PDB while `kubectl delete pod` still deletes the exact same Pod?
2. A Deployment has three replicas, `minAvailable: 2`, and one Pod has `Ready=False`. What is `disruptionsAllowed` typically, and what should you investigate?
3. What is the difference between `kubectl drain --force` and `kubectl drain --disable-eviction`?
4. Why does PDB `minAvailable: 3` not prevent a three-replica Deployment from executing a RollingUpdate?
5. What scenario does `unhealthyPodEvictionPolicy: AlwaysAllow` solve, and what does it not solve?
6. Why can a well-configured PDB still fail to protect an application if all Pods sit on a single node or zone?

### Official References

- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary/involuntary disruptions, PDBs, and the Eviction API mechanism.
- [Kubernetes — Specifying a Disruption Budget for your Application](https://kubernetes.io/docs/tasks/run-application/configure-pdb/): designing `minAvailable`, `maxUnavailable`, selectors, and operational notes.
- [Kubernetes — API-initiated Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/api-eviction/): conditions permitting eviction and behavior when rejected by PDBs.
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): cordon, drain, special Pods, and operational flags.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): RollingUpdate and Ready/Available conditions.
