# Drain, Eviction API, and Interaction with PDB

When upgrading an operating system, replacing hardware, updating kubelet, or removing a node from a cluster, operators should not simply power off the machine. Serving Pods may be handling requests, writing data, or maintaining active connections; if too many Pods are lost at once, the application can suffer an outage even while the Deployment still declares the desired replica count. Kubernetes provides the **cordon → drain → maintenance → uncordon** workflow to proactively relocate workloads, where the **Eviction API** and **PodDisruptionBudget (PDB)** work together to bound how many Pods may be disrupted at a time.

This lesson belongs to the **Node Operations** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. The module covers Kubernetes administration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; this topic directly applies **desired state** and **safe operations** principles when changing a node's eligibility to run workloads. By the end of this lesson, you will be able to verify preconditions for draining, interpret Eviction API errors, handle PDBs blocking maintenance, and verify the cluster continues serving after the node returns.

## 1. How Do Cordon, Drain, and Uncordon Differ?

| Action | Impact on node and Pods | When to use |
| --- | --- | --- |
| `kubectl cordon NODE` | Sets `node.spec.unschedulable=true`; the standard scheduler stops placing **new Pods** onto the node. Running Pods **are not deleted** | Prevent new Pods from landing on the node before inspection or maintenance |
| `kubectl drain NODE` | Cordons the node, then identifies and requests removal of movable Pods—by default via the **Eviction API**—and waits for those Pods to terminate | Controlled maintenance, replacement, or removal of a node |
| `kubectl uncordon NODE` | Sets `node.spec.unschedulable=false` so the node can receive new Pods via the scheduler | After maintenance is complete and the node is healthy |

`cordon` **does not** put a node into `NotReady` state; a node can remain `Ready,SchedulingDisabled`, continue running existing Pods, and receive traffic for those Pods. Nor are all Pods blocked after cordon: DaemonSets and certain Pods with special constraints or creation paths may bypass normal scheduler behavior. `uncordon` only re-enables scheduling; it does not automatically move all relocated Pods back to the old node.

### Path of a Drain Request

```mermaid
flowchart TD
    A[Inspect workloads, PDBs, and capacity] --> B[Cordon node]
    B --> C[Drain selects Pods to move]
    C --> D[POST to pods/eviction]
    D --> E{PDB allows disruption?}
    E -->|Yes| F[Eviction accepted]
    E -->|No| G[API rejects, typically HTTP 429]
    F --> H[Pod termination per grace period]
    H --> I[Controller creates or maintains replacement Pod]
    I --> J[Scheduler picks another node; Pod Ready]
    J --> K[Re-check budget and continue drain]
    G --> L[Inspect PDB, readiness, scheduling]
    L --> K
    K --> M{Node free of evictable Pods?}
    M -->|No| C
    M -->|Yes| N[Node maintenance]
    N --> O[Verify node and uncordon]
```

The diagram shows a typical flow for controller-managed workloads. The timing of replacement Pod creation, actual removal of old Pods, and PDB budget updates can overlap depending on controllers and the cluster. `drain` does not add capacity, guarantee replacement Pods get scheduled, or fix application bugs preventing new Pods from becoming `Ready`.

## 2. Eviction API: The PDB Enforcement Point

Kubernetes has two easily confused operation paths:

1. **Eviction API**: a client sends a request to the `pods/eviction` subresource, e.g., `POST /api/v1/namespaces/shop/pods/checkout-abc/eviction` with a `policy/v1` `Eviction` object. The API server checks the disruption budget applicable to the Pod before allowing deletion via the eviction mechanism.
2. **Direct Pod DELETE**: a client issues a Pod delete request directly. This path **does not enforce PDBs the way the Eviction API does**, even though the Pod still goes through termination and a controller may create a replacement Pod.

`kubectl drain` defaults to the Eviction API when supported by the server, preventing bulk deletion of Pods needed to keep services up. A request may be rejected with `429 Too Many Requests` when the budget does not permit it; the tool can retry. `429` in this context does not necessarily indicate an API rate limit or network error; read the exact message text to identify the cause.

Illustrative shape of an Eviction object—**for protocol illustration only, do not execute**:

```yaml
apiVersion: policy/v1
kind: Eviction
metadata:
  name: checkout-abc
  namespace: shop
```

Do not create an Eviction manifest and run `kubectl apply` as if it were a long-lived resource. Eviction is a **request sent to a Pod subresource**, not a Deployment or Job. For node maintenance, use the `kubectl drain` workflow; for inspection, read Pods, PDBs, and node state first. RBAC permissions for this path include `create` on `pods/eviction` in the Pod's namespace:

```bash
kubectl auth can-i create pods/eviction -n shop
kubectl auth can-i get pods -n shop
kubectl auth can-i list poddisruptionbudgets.policy -n shop
```

A `Forbidden` error reflects caller permissions or admission policy; you cannot conclude a PDB is out of budget from an RBAC error alone. Besides PDB limits, the Eviction API remains subject to standard API server Pod deletion rules and grace periods.

## 3. How Does a PDB Decide Whether a Pod Can Be Evicted?

A **PodDisruptionBudget** is a namespaced resource that uses a selector to match a group of Pods to protect against **voluntary disruptions going through the Eviction API**. A PDB normally specifies one of two thresholds:

- `minAvailable`: minimum number of Pods that must remain healthy.
- `maxUnavailable`: maximum number of Pods allowed to be unavailable in the desired group; best suited for Pods belonging to a single controller with a clear desired scale.

Do not declare both thresholds simultaneously. Multiple PDBs with overlapping selectors matching the same Pod make eviction handling fail to resolve to a single budget; avoid this configuration and review selectors before draining.

Example: Deployment `checkout` has three replicas in namespace `shop` with Pod label `app=checkout`. The PDB below requires keeping at least **two healthy Pods**:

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

Assuming the controller has recorded the proper replica count and no eviction is currently in progress:

| State | `currentHealthy` | `desiredHealthy` | `disruptionsAllowed` | Expected outcome |
| --- | ---: | ---: | ---: | --- |
| 3 Pods Ready | 3 | 2 | 1 | Can accept one voluntary eviction |
| After one Pod evicted, 2 Ready remain | 2 | 2 | 0 | Cannot evict another healthy Pod yet |
| Replacement Pod Ready, back to 3 Ready | 3 | 2 | 1 | Budget restored; relocation can continue |
| One Pod `Pending` due to lack of CPU, only 2 Ready | 2 | 2 | 0 | Drain must wait or Pod/capacity issue must be fixed first |
| Two Pods NotReady, 1 Ready remains | 1 | 2 | 0 | Workload is already degraded; PDB does not self-heal |

The authoritative field to read from the system is **`status.disruptionsAllowed`**, because the controller accounts for desired Pods, healthy Pods, and accepted-but-incomplete evictions. Table numbers above illustrate steady states; do not use static calculations to predict exact behavior while the cluster is actively changing.

```bash
kubectl -n shop get pdb
kubectl -n shop describe pdb checkout-pdb
kubectl -n shop get pdb checkout-pdb -o yaml
kubectl -n shop get deployment checkout -o wide
kubectl -n shop get pods -l app=checkout -o wide --show-labels
```

In `kubectl describe pdb`, pay attention to `Allowed disruptions`, `Current healthy`, `Desired healthy`, `Expected pods`, and the selector. **`currentHealthy` is based on Pod Ready status**, which does not prove business transactions succeed. If a readiness probe falsely reports Ready, the PDB can also misjudge availability.

### Important Boundaries

- A PDB protects against **voluntary disruptions controlled through the Eviction API**; it does not prevent power outages, node crashes, kubelet evictions from memory/disk pressure, container `OOMKilled`, or direct Pod DELETEs.
- Controller-driven Deployment/StatefulSet rollouts **are not directly blocked by PDBs**. Controllers use their own update strategies; however, Pods currently unavailable due to a rollout still reduce the remaining budget available for drain.
- A PDB does not create replacement Pods; Deployments/StatefulSets and the scheduler do. Capacity, affinity, taints, topology, PVCs, and health probes can prevent the budget from recovering.
- A PDB does not substitute for spreading Pods across nodes/zones, data replication, quorum, Services, or applications handling `SIGTERM`.
- In `policy/v1`, `selector: {}` matches **all Pods in the namespace**; avoid empty selectors to prevent unintentionally protecting unrelated workloads. A PDB must match **Pod labels**, not merely Deployment metadata labels.

## 4. Preflight Before Draining a Real Node

Suppose you are preparing maintenance on `worker-2`. Gather information in order without changing node state prematurely:

```bash
NODE=worker-2

# Confirm correct cluster/context and node.
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node "$NODE"

# Pods currently assigned to the node across namespaces and controllers.
kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide

# Cluster-wide budgets and critical workload details.
kubectl get pdb -A
kubectl -n shop describe pdb checkout-pdb
kubectl -n shop get deployment checkout -o wide
kubectl -n shop get pods -l app=checkout -o wide

# Check whether other nodes can accept the workloads.
kubectl get nodes -o wide
kubectl -n shop get pods -l app=checkout -o wide --show-labels
```

Before proceeding, answer: which zone is the node in; how many Pods serving the same service sit on that node; how many disruptions remain in PDBs; which Pods require special PVCs or `emptyDir`; do other nodes have enough CPU/memory **requests** to host replacement Pods; could affinity/anti-affinity/topology spread block scheduling? If HPA or a cluster autoscaler is active, check scaling trends and node scale-down plans too.

To inspect a specific Pod's ownership:

```bash
kubectl -n shop get pod <pod-name> \
  -o jsonpath='{.metadata.ownerReferences}{"\n"}'
kubectl -n shop describe pod <pod-name>
```

`<pod-name>` placeholders must be replaced with actual Pod names. `ownerReferences` usually points a Pod to a ReplicaSet/StatefulSet; a ReplicaSet is in turn managed by a Deployment. Standalone Pods without controllers can be permanently lost if deleted, requiring a separate plan.

**Entry criteria:** critical workloads are healthy; rollback plan and maintenance window are clear; sufficient capacity exists for replacement Pods; no active rollout or other incident is exhausting PDB budgets. For stateful apps, confirm data sync, leader/quorum, volume status, and failover procedures beforehand.

## 5. Executing Cordon → Drain → Maintenance → Uncordon

`kubectl drain` automatically cordons the node; run a separate `cordon` beforehand only when you want to stop scheduling early for observation and checks. Example operational sequence:

```bash
# These commands MODIFY the cluster; run only during authorized maintenance.
NODE=worker-2

kubectl cordon "$NODE"
kubectl get node "$NODE"

# --ignore-daemonsets allows drain to skip DaemonSet-managed Pods.
kubectl drain "$NODE" --ignore-daemonsets --timeout=15m

# After drain finishes, verify workload Pods have moved.
kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide
kubectl get pdb -A

# Perform node maintenance following the platform runbook.
# Only after the node is healthy, return it to the scheduling pool.
kubectl uncordon "$NODE"
kubectl get node "$NODE" -o wide
```

`--timeout=15m` only caps how long the **client waits for drain**; timing out does not mean the node returned to schedulable, Pods are safe, or PDBs recovered. If drain does not finish, the node normally remains cordoned; investigate the cause before resuming or uncordoning.

Never assume each node hosts only one workload type. `kubectl drain` can touch multiple namespaces, multiple PDBs, and Pods managed by different controllers. Maintaining one node may wait through **multiple sequential eviction rounds** if protected Pods share a budget.

### `kubectl drain` Flags to Understand Before Using

| Flag | Effect | Operational note |
| --- | --- | --- |
| `--ignore-daemonsets` | Skips DaemonSet-managed Pods | DaemonSets typically keep running Pods on the node; drain does not delete them and they need their own maintenance considerations |
| `--delete-emptydir-data` | Allows deleting Pods using local `emptyDir` data | Contents of `emptyDir` on deleted Pods will be lost; confirm that data can be regenerated |
| `--force` | Allows proceeding with Pods lacking a controller or with unrecognized controllers in certain cases | **Not** a flag to disable PDBs; can permanently remove standalone Pods without recreation |
| `--disable-eviction` | Uses Pod DELETE instead of the Eviction API | **Bypasses PDB checks**; should not be used to force drain through when a budget is protecting service availability |
| `--grace-period=N` | Sets Pod graceful termination period in seconds | `0` can skip normal shutdown; must be weighed carefully for stateful or long-lived session workloads |
| `--timeout=DURATION` | Limits how long the command waits for drain | Timeout does not roll back cordon or Pods already being deleted |
| `--pod-selector=...` | Selects only a label-matched subset of Pods to drain | May leave other workloads on the node; must not be interpreted as the node being completely empty |

**DaemonSets:** `drain` does not delete DaemonSet-managed Pods in the standard way; DaemonSets can maintain Pods even while a node is cordoned. **Mirror/static Pods:** Pods reflecting kubelet-managed static Pods cannot be deleted via drain like regular Pods. Confirm the node is truly safe for maintenance even if the command skipped them.

**PDBs and deletion flags:** `--force` is completely different from `--disable-eviction`. A command using `--force` can still be rejected by a PDB; `--disable-eviction` bypasses the PDB mechanism, risking loss of minimum replicas and undermining safe maintenance goals.

## 6. Diagnosing When Drain Does Not Complete

The symptom "drain stuck" does not yet identify the root cause. Read the exact stderr from `kubectl drain`, and cross-check remaining Pods on the node against PDB state. Classify using the table:

| Symptom | Common cause | Priority remediation step |
| --- | --- | --- |
| `Cannot evict pod as it would violate the pod's disruption budget` or PDB-related HTTP `429` | `disruptionsAllowed=0`, unhealthy Pods, budget consumed by another eviction | Read PDB and Pod Ready status, wait or fix the cause of missing healthy replicas |
| `ALLOWED DISRUPTIONS=0`, all Pods Ready | Single replica with `minAvailable: 1`, overly strict PDB, or insufficient desired scale | Increase replicas if supported by the app and verify new Pods are Ready; otherwise plan controlled downtime |
| New Pod `Pending`, `FailedScheduling` event | Other nodes lack CPU/memory requests, or fail affinity, taint, topology, or PVC | Investigate scheduler/nodes/volumes and restore placement eligibility |
| Pod `CrashLoopBackOff` or `Ready=False` | Image/config, probe, app, or dependency error | Check logs, events, readiness/liveness, and fix new Pods before continuing drain |
| Reports Pod has no controller | Standalone Pod or unrecognized owner | Verify owner and recreation plan; use `--force` only if risk is accepted |
| Reports Pod has local storage | Pod uses `emptyDir` and command has not permitted ephemeral data deletion | Inspect data type before considering `--delete-emptydir-data` |
| DaemonSet blocks drain | DaemonSet-managed Pod | Use `--ignore-daemonsets` after understanding node-agent specifics |
| Pod stuck `Terminating` | `preStop`, `terminationGracePeriodSeconds`, finalizers, kubelet, volume, or node issue | Check `deletionTimestamp`, owner/finalizers, events, and node status; avoid arbitrary force deletion |
| API returns `Forbidden` | Missing RBAC for get/list/delete/evict or rejected by admission policy | Check `kubectl auth can-i`, permissions, and exact error message |

Example scoping commands:

```bash
NODE=worker-2
NS=shop
APP=checkout

kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide
kubectl get pdb -A
kubectl -n "$NS" describe pdb checkout-pdb
kubectl -n "$NS" get pdb checkout-pdb \
  -o jsonpath='{.status.currentHealthy}{" currentHealthy; "}{.status.desiredHealthy}{" desiredHealthy; "}{.status.disruptionsAllowed}{" disruptionsAllowed\n"}'
kubectl -n "$NS" get pods -l app="$APP" -o wide
kubectl -n "$NS" get events --sort-by=.lastTimestamp
kubectl -n "$NS" rollout status deployment/"$APP" --timeout=60s
kubectl describe node "$NODE"
```

If `rollout status` times out, that signals the need to inspect the rollout; it does not by itself prove a PDB stalled the rollout. The Deployment controller generally does not use the Eviction API for RollingUpdates, so inspect `maxSurge`, `maxUnavailable`, scheduling, readiness, and new Pods independently.

### NotReady Pods and `unhealthyPodEvictionPolicy`

A Pod that is `Running` yet `Ready=False` can prevent a drain from completing. PDBs support `spec.unhealthyPodEvictionPolicy` to specifically govern running-but-unhealthy Pods:

| Value | Behavior to understand |
| --- | --- |
| `IfHealthyBudget` (default) | Allows evicting unhealthy Pods only while the application meets its budget (`currentHealthy >= desiredHealthy`) |
| `AlwaysAllow` | Allows evicting unhealthy `Running` Pods even when the budget is already depleted; healthy Pods remain governed by the PDB |

Example setting `AlwaysAllow` after confirming it is desired behavior:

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

Do not use `AlwaysAllow` to mask a misconfigured readiness probe. If a Pod holds recoverable data or is still doing work while `Ready=False`, permitting early deletion can lose data. This is an operational choice that must align with the application's shutdown contract.

## 7. Why Are Replacement Pods Not Ready Despite Valid Eviction?

A successful eviction only **starts terminating the old Pod**. Application recovery depends on other controllers and infrastructure:

| Component | What to observe | Maintenance consequence |
| --- | --- | --- |
| ReplicaSet/Deployment or StatefulSet | Desired replicas, whether new Pod was created, any ongoing rollout | The workload controller—not drain—maintains replicas |
| Scheduler | `FailedScheduling`, requests/allocatable, taints/tolerations, affinity, topology spread | Pending replacement Pods keep PDB budget at zero for longer |
| Readiness probe | Is Pod `Ready=True`, is app ready to serve | Unready Pods do not restore `currentHealthy` |
| Service/EndpointSlice | Are Ready endpoints updated, is traffic routed properly | Healthy Pods alone do not guarantee client requests succeed |
| Storage/CSI | PVC bound, volume detach/attach, zone affinity | Stateful Pods may wait long to mount or fail across zones |
| PDB | `currentHealthy`, `desiredHealthy`, `disruptionsAllowed` | Drain can proceed to the next Pod only after enough healthy Pods exist |
| Node and network | Node Ready, CNI healthy, Pod-to-Pod/Service connectivity works | Pods may be running yet isolated from app traffic |

When `drain` is waiting, prioritize restoring new Pods and readiness instead of lowering `minAvailable` or using DELETE. If Cluster Autoscaler is scaling down nodes concurrently with manual maintenance, coordinate so multiple voluntary disruptions do not consume the same budget. For quorum-based apps, maintaining Ready Pods per the PDB is only half the story: also verify leader, replication, and data safety.

## 8. Practice Scenarios

### Scenario A: A Single Replica Blocks Maintenance

Deployment `billing` has `replicas: 1`. A PDB selects that Pod with `minAvailable: 1`. When draining the node hosting the Pod, the PDB reports `disruptionsAllowed=0` even though the Pod is Ready. This is expected: removing the sole Pod would drop healthy Pods to 0.

**Remediation:** If the app supports multiple instances, scale to at least two replicas, confirm the additional Pod is Ready on another node, and re-read the PDB before draining. If the app can only run a single instance, schedule a downtime window or follow a specialized handoff procedure; a PDB cannot manufacture zero downtime out of one Pod.

### Scenario B: Budget Exists but Replacement Is Pending

Deployment `checkout` has three replicas and PDB `minAvailable: 2`. Initially `disruptionsAllowed=1`, and one Pod is evicted by drain. The ReplicaSet creates a replacement Pod, but the scheduler reports `Insufficient cpu` on the remaining nodes; two Ready Pods keep serving and `disruptionsAllowed=0`.

**Remediation:** Pause expanding the maintenance scope. Inspect requests/allocatable and ability to add nodes; adjust affinity/tolerations or capacity based on evidence. Resume only after the replacement Pod is Ready, budget recovers, and live requests through the Service are stable.

### Scenario C: Drain Cordoned the Node but Failed on a Standalone Pod

Node `worker-2` has one Deployment-managed Pod and one Pod created directly from a bare Pod manifest with no owner controller. Drain reports it cannot delete unmanaged Pods. The node is `SchedulingDisabled` while the standalone Pod keeps running.

**Remediation:** Determine whether the standalone Pod holds non-recreatable state/data. Move it under a controller if appropriate or plan a dedicated shutdown; consider `--force` only when a recovery method exists and Pod loss is accepted. Never confuse `--force` with bypassing PDBs for other Pods.

### Scenario D: Unplanned Multi-Pod Loss Despite a PDB

Three Pods have PDB `minAvailable: 2`. A valid drain removes one Pod, but before the new Pod becomes Ready, the node hosting another Pod loses power. Only one Ready Pod remains. A PDB cannot prevent unplanned node failures or guarantee two Pods are always serving.

**Remediation:** Ensure node/zone redundancy, spread Pods using topology spread or anti-affinity, monitor capacity and Service health, and avoid maintaining multiple nodes before budgets recover. A PDB is a guardrail for voluntary evictions, not an infrastructure fault-tolerance system.

## 9. Post-Drain and Post-Maintenance Acceptance Workflow

After drain succeeds and maintenance finishes, never rely solely on exit code `0`. Verify the **node**, **workload**, and **traffic path**:

```bash
NODE=worker-2
NS=shop
APP=checkout

# While the node is still cordoned, verify workload Pods have moved off.
kubectl get node "$NODE" -o wide
kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide
kubectl -n "$NS" get deployment "$APP" -o wide
kubectl -n "$NS" get pods -l app="$APP" -o wide
kubectl -n "$NS" get pdb

# If the app uses a Service, check EndpointSlices and real requests.
kubectl -n "$NS" get services
kubectl -n "$NS" get endpointslices

# After node maintenance and confirming the node is fit for service:
kubectl uncordon "$NODE"
kubectl get nodes -o wide
```

In monitored environments, also check error rate, latency, restart counts, pending Pods, PDB disruptions, and application logs. A `Ready` Pod does not guarantee business requests succeed; a Service with EndpointSlices does not guarantee the app is handling every request accurately.

Acceptance checklist:

1. Workloads are running the required Ready/Available replicas with no abnormal rollouts.
2. PDBs align with current replica counts; `disruptionsAllowed` has recovered to expected levels before moving to another node.
3. EndpointSlices/Ingress and key functional client tests pass; no error or latency spikes appear.
4. Stateful Pods have attached volumes cleanly, data/quorum/leaders are safe, and shutdown/startup left no half-finished transactions.
5. The maintained node has condition `Ready` and healthy CNI/kubelet/storage prior to `uncordon`; afterward, no unintended `SchedulingDisabled` remains.
6. Document affected pods/nodes, PDB wait times, rejected evictions, root causes, and fixes to improve future maintenance.

## 10. Common Mistakes

- **Confusing cordon with drain:** `cordon` blocks new scheduling but does not move running Pods; drain is required to evacuate movable workloads.
- **Using `--disable-eviction` to unstick drain:** this flag bypasses PDBs. Investigate healthy Pod counts and replacement scheduling first.
- **Treating `--force` as a PDB override:** `--force` only applies to Pods lacking a recognized controller/owner; PDBs can still block eviction.
- **Forgetting `emptyDir` and StatefulSets:** local data can be lost, and PVCs can detach/attach slowly or be zone-constrained, leaving new Pods Pending.
- **Ignoring PDBs in other namespaces:** a single node hosts Pods from multiple workloads; drain success or failure depends on all affected Pods.
- **Reading `ALLOWED DISRUPTIONS=1` and draining multiple nodes in parallel:** budgets update in real time; one approved eviction can block the next.
- **Assuming new Running Pods mean safety:** check Ready status, Services, application health, network dependencies, and data.
- **Uncordoning immediately after drain timeout:** check which Pods were or were not evicted, whether the node is safe, and the remaining maintenance plan.

### Self-Check Questions

1. What changes on a node when running `cordon`, and how are running Pods affected?
2. Why can `kubectl drain` be rejected with HTTP `429` even when you have permission to delete Pods?
3. If a PDB has `minAvailable: 2`, three Pods are Ready, and one Pod was just evicted, why must draining the next Pod wait?
4. How do `--force` and `--disable-eviction` differ? Why shouldn't they be used to fix every drain error?
5. How does a replacement Pod stuck Pending due to insufficient node CPU disrupt maintenance?
6. What makes standalone Pods, DaemonSet Pods, and static Pods special during a drain workflow?
7. Why can't a PDB prevent downtime if another node unexpectedly loses power mid-drain?
8. Which signals should be verified before uncordoning and proceeding to maintain another node?

### Official Reference Documentation

- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): cordon, drain, uncordon, and behavior for special Pod types.
- [kubectl drain — CLI Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_drain/): flags `--ignore-daemonsets`, `--force`, `--disable-eviction`, `--delete-emptydir-data`, and timeout.
- [Kubernetes — API-initiated Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/api-eviction/): how the Eviction API interacts with PDBs and eviction rejections.
- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): PDB limits and distinguishing voluntary vs. involuntary disruptions.
- [Kubernetes — Specify a Disruption Budget for your Application](https://kubernetes.io/docs/tasks/run-application/configure-pdb/): choosing selectors, `minAvailable`, `maxUnavailable`, and unhealthy Pod eviction policy.
