# Cordon, Uncordon, and Distinguishing Them from Drain in Kubernetes

In Kubernetes operations, a node may require maintenance for an OS upgrade, kubelet replacement, disk repair, hardware failure handling, or load reduction. The question is not simply "how do we stop using the node?", but also **whether new Pods should be allowed onto the node**, **whether running workloads need to be moved**, and **when the node is permitted to accept workloads again**.

Three commands—`kubectl cordon`, `kubectl drain`, and `kubectl uncordon`—address different parts of this workflow. Using the wrong one can leave critical Pods on a node about to be powered off, or disrupt applications by deleting Pods too abruptly. This lesson belongs to the **Node Operations** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, connecting scheduler mechanics, desired-state controllers, PodDisruptionBudgets (PDBs), Service networking, and safe maintenance principles.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain a Node's `spec.unschedulable` field and the meaning of `SchedulingDisabled` in `kubectl get nodes`.
- Accurately distinguish **blocking new Pod scheduling** (`cordon`), **requesting relocation of existing Pods** (`drain`), and **re-enabling scheduling** (`uncordon`).
- Understand why drain normally uses the Eviction API, can be blocked by PDBs, and does not guarantee replacement Pods will become Ready.
- Choose the right handling for DaemonSets, Pods without controllers, `emptyDir`, stateful workloads, and insufficient cluster capacity.
- Execute a maintenance workflow with preflight checks, in-progress monitoring, and post-return verification.
- Diagnose cases where a node remains `SchedulingDisabled`, drain stalls, Pods stay Pending, or workloads do not get rescheduled back.

## 2. The Big Picture: What Do the Scheduler and Controllers Do?

Kubernetes maintains desired state using controllers—for example, a Deployment wanting 4 replicas or a StatefulSet wanting 3 Pods with stable identities. The **scheduler** selects nodes for Pods that have not yet been assigned a node. **Kubelet** on each node runs the Pods assigned to that node.

When running `cordon`, Kubernetes marks the Node ineligible to receive new Pods via normal scheduling. Pods already running on the node are **not automatically evicted or restarted solely because of cordon**. When draining, the tool attempts to request eviction/deletion of eligible Pods; workload controllers can create replacement Pods to restore the desired replica count. When uncordoning, the scheduler can select the node again if other conditions permit.

```mermaid
flowchart TD
    A["Node accepting new Pods"] -->|"kubectl cordon"| B["spec.unschedulable=true"]
    B --> C["Running Pods remain"]
    C -->|"kubectl drain"| D["Cordon + request eviction of eligible Pods"]
    D --> E{"Eviction allowed?"}
    E -->|"Yes"| F["Pod terminates; controller creates/replaces replica"]
    E -->|"Blocked by PDB or other condition"| G["Drain waits / errors; Pod remains"]
    F --> H["Scheduler finds another suitable node"]
    H --> I["Replacement Pod Ready when conditions are met"]
    G --> J["Resolve blocker then resume drain"]
    I --> K["Node maintenance"]
    K -->|"kubectl uncordon"| L["spec.unschedulable=false"]
    L --> M["Node can accept new Pods if Ready and eligible"]
```

These operations are **control actions through the Kubernetes API**. They do not fix kernels, reboot machines, remove taints, change application configs, or add CPU/RAM.

## 3. Comparison Table: Cordon, Drain, and Uncordon

| Command | Core change | Impact on running Pods | Impact on new Pods | When to use |
| --- | --- | --- | --- | --- |
| `kubectl cordon NODE` | Sets `Node.spec.unschedulable=true`. | Existing Pods keep running; not evicted just because of cordon. | Normal scheduler avoids selecting this node for unassigned Pods. | When wanting to stop new workloads from landing on the node during investigation/maintenance. |
| `kubectl drain NODE` | Cordons the node, then attempts to evict/delete movable Pods. | Selected Pods begin terminating once accepted; some Pod types are skipped or block drain. | Node still receives no new Pods from the normal scheduler. | When workloads must be evacuated before taking a node out of service or rebooting. |
| `kubectl uncordon NODE` | Sets `Node.spec.unschedulable=false`. | Does not move previous Pods back; does not restart existing Pods. | Scheduler can pick the node again if Ready and scheduling constraints are met. | When maintenance is finished and the node should rejoin scheduling for new workloads. |

**Common misconception:** `uncordon` is not "undo drain." Drain caused Pods to be removed from the node; controller-managed Pods may now be running on other nodes and will not automatically migrate back when you uncordon.

## 4. Understanding Node Status Correctly: `Ready` vs. `SchedulingDisabled`

Example output:

```text
NAME       STATUS                     ROLES    AGE    VERSION
worker-a   Ready                      <none>   20d    v1.xx.x
worker-b   Ready,SchedulingDisabled   <none>   20d    v1.xx.x
worker-c   NotReady                   <none>   20d    v1.xx.x
```

Values and names are illustrative only.

- `Ready` is a Node condition reported by kubelet and the control plane reflecting node operational health; it is not simply a scheduling toggle.
- `SchedulingDisabled` is how `kubectl get nodes` displays that a Node has `spec.unschedulable=true`. **It is not a Node condition named "SchedulingDisabled."**
- A node can be both `Ready` and `SchedulingDisabled`: the node is operational and old Pods may still serve traffic, but the scheduler does not place new regular Pods there.
- A `NotReady` node can have `spec.unschedulable=false`; uncordoning it will not fix kubelet, network, or node health errors. The scheduler also evaluates related conditions and taints.

Inspect specifically:

```bash
kubectl get nodes -o wide
kubectl describe node worker-a
kubectl get node worker-a -o jsonpath='{.spec.unschedulable}{"\n"}'
kubectl get node worker-a -o yaml
```

The `spec.unschedulable` value can be `true`, `false`, or omitted if unset; what matters is scheduling behavior.

### 4.1. Cordon Is Not the Same as a Taint

Taints like `node.kubernetes.io/not-ready:NoSchedule` or `dedicated=infra:NoSchedule` are a separate scheduling constraint mechanism paired with Pod tolerations. Cordon uses the `spec.unschedulable` field on the Node. A Pod with a toleration matching a taint **does not automatically bypass** `unschedulable`, affinity, resource, or policy constraints.

DaemonSets and certain special Pod placement paths have practical exceptions: the DaemonSet controller typically sets tolerations needed to manage Pods on nodes, and Pods bound directly via `spec.nodeName` bypass scheduler selection. Therefore, do not treat cordon as absolute isolation or a security control preventing any Pod from appearing on a node.

### 4.2. Cordon Does Not Cut Traffic to Running Pods

Services route to eligible endpoints, usually tied to Ready Pods. A Pod that remains Ready on a newly cordoned node can continue receiving requests normally. Cordon does not mark Pods NotReady, remove Pods from EndpointSlices, or instruct the application to stop serving.

If maintenance involves shutting down or rebooting the node, cordon alone is usually **not enough**; you need a plan to evacuate workloads and assess impact when they stop running.

## 5. `kubectl cordon`: When to Use and How to Verify

### 5.1. Blocking Scheduling Before Making Changes

In the following example, `worker-a` is scheduled for maintenance:

```bash
kubectl cordon worker-a
kubectl get node worker-a
kubectl get node worker-a -o jsonpath='{.spec.unschedulable}{"\n"}'
```

When successful, the node is marked unschedulable for regular scheduling. Existing Pods remain:

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-a
```

Returned Pods may include Deployments, StatefulSets, DaemonSets, static Pods, terminating Pods, or other workload types. **Never conclude a node is empty solely from cordon output.**

### 5.2. Using Cordon to Investigate or Stabilize a Node

For example, if a node shows signs of disk or network trouble, cordon can prevent the scheduler from pushing additional regular Pods onto the node during inspection, reducing state churn. However, if the node hosts sensitive Pods, those Pods remain at risk until relocated or recovered through an appropriate strategy.

Cordon is idempotent with respect to desired state: if a node already has `unschedulable=true`, the goal remains keeping new scheduled Pods off it. In team environments, record the reason and maintenance window in change management so cordoned nodes are not left forgotten.

## 6. `kubectl drain`: Why Does It Differ from Cordon?

`kubectl drain` is used before tasks that take a node out of service, usually maintenance or node replacement. The command first **cordons the node**, then attempts to remove existing Pods based on their type and eligibility. The default path for evictable Pods is the **Eviction API**, allowing the system to evaluate applicable PDBs.

Common command after safety checks:

```bash
kubectl drain worker-a --ignore-daemonsets --timeout=10m
```

Explanation:

1. The node is set to `SchedulingDisabled`, preventing the scheduler from placing new regular workloads onto the draining node.
2. Drain lists Pods on the node and identifies controller-managed Pods as well as special cases.
3. For eligible Pods, drain sends eviction requests. If a PDB disallows it, the API may reject the request; drain waits/retries until the budget allows or timeout expires.
4. After eviction, the Pod begins terminating via lifecycle hooks; the Deployment/StatefulSet controller can create/replace Pods to maintain the desired replica count.
5. The scheduler finds other eligible nodes. If resources, node affinity, topology, or volume constraints are lacking, replacement Pods may stay Pending, and drain may stall.

### 6.1. Eviction API and PodDisruptionBudget

A PDB limits voluntary disruptions through the Eviction API. Suppose a Deployment has 4 Ready replicas and a PDB with `minAvailable: 3`. The budget typically allows **1 Pod to be evicted** at a time. Once one Pod is evicted and no replacement Pod is Ready yet, healthy Pods drop to 3 and the budget usually drops to 0; the next eviction must wait.

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-pdb
  namespace: shop
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: orders
```

The PDB above is an example, assuming namespace `shop` and a workload labeled `app: orders`. The selector must accurately match the protected Pods; a PDB does not create replicas, fix failing readiness probes, or guarantee another node can host replacements.

Monitor with:

```bash
kubectl get pdb -n shop
kubectl describe pdb orders-pdb -n shop
kubectl get pdb orders-pdb -n shop -o yaml
kubectl get pods -n shop -l app=orders -o wide
```

`status.currentHealthy`, `status.desiredHealthy`, and `status.disruptionsAllowed` explain how many evictions drain can perform. Do not rely purely on paper math: the controller also accounts for in-flight evictions and sync state. When the PDB budget is 0, investigate the application, nodes, and scheduling before relaxing the budget.

### 6.2. Which Pods Require Special Handling?

| Case | Behavior/challenge during drain | Handling approach |
| --- | --- | --- |
| Deployment/ReplicaSet/StatefulSet Pod | Usually has a controller to replace replicas; eviction may be governed by PDB. | Confirm replacement replicas can run and become Ready, and volumes/quorum are appropriate. |
| DaemonSet Pod | Drain does not remove these like regular workload Pods; if present, `--ignore-daemonsets` is required to skip and continue. | Accept that DaemonSet Pods stay on the node until the node actually shuts down/is handled separately. |
| Static Pod or mirror Pod | Cannot be managed/deleted like API-controller-created Pods; drain skips mirror Pods. | Inspect static Pod manifests and node role, especially control plane nodes. |
| Pod without a recognized controller | Drain normally refuses because deletion has no controller to recreate it. | Consider `--force` only when recovery of the Pod/data is understood and planned. |
| Pod using `emptyDir` | `emptyDir` data is tied to the Pod lifecycle and may be lost when the Pod is deleted. | Inspect the data; use `--delete-emptydir-data` only if data loss is acceptable. |
| Pod with PVC/PV | Volumes must detach/attach or obey zone/node affinity; StatefulSets may need time. | Verify storage topology, access permissions, flush progress, and recoverability. |
| Unready Pod | Can leave PDB with zero budget; unhealthy Pod eviction policy affects behavior. | Check readiness/logs and `unhealthyPodEvictionPolicy` before deciding. |

**Do not equate any flag with "bypass all protections":**

- `--ignore-daemonsets`: skips DaemonSet Pods so drain can proceed; it **does not move DaemonSet Pods**.
- `--force`: allows proceeding with Pods not managed by controllers recognized by drain; not a default option for bypassing PDBs.
- `--delete-emptydir-data`: accepts deleting Pods with `emptyDir` data, meaning accepting the risk of losing that local data.
- `--disable-eviction`: uses Pod deletion instead of the Eviction API and thus **bypasses PDB checks**; can cause service outages and should not be used as a shortcut around blocked drains.
- `--timeout=10m`: limits how long the command waits; if it expires, drain may only be partially complete.

Flags may vary across `kubectl` versions; check `kubectl drain --help` on your operator workstation if needed. Do not add `--force`, `--delete-emptydir-data`, or `--disable-eviction` merely because the default command reported an error.

### 6.3. Drain Is Not an "All-or-Nothing One-Shot" Operation

A node with 5 Pods might successfully evict 2 Pods and then get blocked by a PDB or an unmanaged Pod on the third. At that point:

- The node is **already cordoned** and may still hold remaining Pods.
- The two evicted Pods do not automatically return to the node when drain fails.
- Some replacement replicas may already be running on other nodes, or remain Pending.
- A command timeout does not roll back workloads or uncordon the node.

Therefore, whenever drain does not finish, **re-read current state** before re-running the command or returning the node to service.

## 7. `kubectl uncordon`: Re-enabling Scheduling Without Undoing Relocation

Once infrastructure has been checked and the node is eligible to receive workloads, run:

```bash
kubectl uncordon worker-a
kubectl get node worker-a -o wide
kubectl get node worker-a -o jsonpath='{.spec.unschedulable}{"\n"}'
```

Uncordon sets `spec.unschedulable=false`. The scheduler can consider the node again **if it is Ready, has sufficient resources, and satisfies other constraints**. This operation:

- Does not move previously drained Pods back to the old node.
- Does not fix `NotReady`, taints, kubelet/CNI errors, disk pressure, memory pressure, or volume failures.
- Does not guarantee Pending Pods will immediately be placed on the node; the scheduler still evaluates affinity, topology, resource requests, taints/tolerations, and other constraints.
- Does not alter the desired replica count of Deployments/StatefulSets.

If a node was cordoned to isolate an unresolved issue, uncordoning prematurely can cause new Pods to land on a broken node. Review the original reason and observability signals before re-enabling scheduling.

## 8. Safe Node Maintenance Runbook

Suppose a cluster has workers `worker-a`, `worker-b`, `worker-c`. Deployment `orders` in namespace `shop` has 4 replicas, with a PDB requiring `minAvailable: 3`. The goal is to maintain `worker-a` with minimal disruption.

### Step 1: Identify the Node and Blast Radius

```bash
kubectl get nodes -o wide
kubectl describe node worker-a
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-a
kubectl get pdb -A
kubectl get deployment,statefulset -n shop
kubectl get pods -n shop -o wide
```

Record whether the node is `Ready` or `NotReady`, how many Pods are running and their controller types, and which PDBs protect which workloads. Confirm the exact node name to avoid cordoning/draining the wrong machine. Be especially careful with control-plane nodes running critical static Pods; do not blindly apply the same worker node procedure.

### Step 2: Verify Replacement Capacity

Check whether remaining nodes have sufficient CPU, memory, disk, networking, registry reachability, quota, and placement eligibility. Resource requests, node affinity, taints/tolerations, topology spread, PVC/PV zones, and anti-affinity can prevent replacement Pods from running even if total cluster resources remain.

```bash
kubectl describe node worker-b
kubectl describe node worker-c
kubectl get pods -n shop -l app=orders -o wide
kubectl describe pdb orders-pdb -n shop
```

If the cluster has the Metrics API, `kubectl top nodes` and `kubectl top pods -n shop` help view current resource consumption. Still, **the scheduler decides from resource requests and constraints**, not solely from point-in-time CPU/RAM usage.

### Step 3: Cordon the Node

```bash
kubectl cordon worker-a
kubectl get nodes
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-a
```

The node transitions to `Ready,SchedulingDisabled` if still Ready. Observe existing Pods to confirm cordon did not move them. Before continuing, verify sensitive workloads have sufficient healthy replicas and compatible storage.

### Step 4: Drain and Continuously Observe

Once maintenance conditions are met:

```bash
kubectl drain worker-a --ignore-daemonsets --timeout=10m
```

In another terminal window, monitor:

```bash
kubectl get pods -n shop -l app=orders -w
kubectl get pdb orders-pdb -n shop -w
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

A plausible sequence with PDB `minAvailable: 3`:

| Milestone | Ready `orders` Pods | Remaining PDB allowance | What happens |
| --- | ---: | ---: | --- |
| Before drain | 4 | 1 | Can accept one eviction. |
| One Pod eviction accepted | About 3 | 0 | Waiting for replacement replica. |
| New Pod scheduled on another node and Ready | 4 | 1 | Can proceed to evict next eligible Pod if needed. |
| Scheduling failure, new Pod Pending | 3 or fewer | 0 | Drain blocked until condition recovers. |

This is an illustrative model. `status.disruptionsAllowed` may drop as soon as an eviction is accepted, before the `READY` column updates. Never rely on a fixed wall-clock timer to guess when the next eviction is allowed.

### Step 5: Confirm Appropriate Node Evacuation

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-a
kubectl get pods -n shop -o wide
kubectl get pdb orders-pdb -n shop -o yaml
kubectl get endpointslice -n shop -l kubernetes.io/service-name=orders
```

After a successful drain, some DaemonSet or static Pods may still appear; understand their type and role. Verify application workloads are sufficiently Ready, EndpointSlices have ready backends, and real requests via Service/Ingress/Gateway succeed. Drain reporting completion **does not guarantee SLA** if the application errors out or backends cannot serve traffic.

### Step 6: Perform Node Maintenance via Infrastructure Procedures

Only at this point perform out-of-cluster actions such as rebooting, OS patching, disk replacement, runtime/kubelet upgrades, or network repairs according to organizational procedures. Specialized nodes (control plane, dedicated storage) require dedicated runbooks matching the system's fault tolerance.

### Step 7: Return the Node and Verify

Once the node boots cleanly, is `Ready`, required runtime/CNI/storage/agents are active, and no investigated infrastructure errors remain:

```bash
kubectl get node worker-a -o wide
kubectl describe node worker-a
kubectl uncordon worker-a
kubectl get node worker-a -o jsonpath='{.spec.unschedulable}{"\n"}'
kubectl get pods -n shop -o wide
kubectl get pdb orders-pdb -n shop
```

After uncordoning, observe for an appropriate period: new Pods can land normally on the node, existing Pods stay healthy, request error rate and latency remain stable, and PDBs are no longer stuck from the maintenance event. Do not expect previously moved Pods to immediately shift back to `worker-a`.

## 9. Diagnosing Unexpected Behavior

### 9.1. Cordon Succeeded Yet New Pods Still Appear

**Symptom:** Node shows `SchedulingDisabled`, yet new Pods are created on the node.

**Check:** Is it a DaemonSet Pod, static Pod, a Pod directly bound via `spec.nodeName`, or a Pod bound before cordon that only started later? Compare `metadata.creationTimestamp`, `spec.nodeName`, `ownerReferences`, and Events. Cordon prevents normal scheduler placement decisions; it does not block every Pod creation/startup mechanism.

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-a
kubectl describe pod POD_NAME -n NAMESPACE
```

### 9.2. Drain Reports PodDisruptionBudget Violation

**Symptom:**

```text
Cannot evict pod as it would violate the pod's disruption budget
```

**Cause:** one more eviction would violate the PDB budget, usually because too few Pods are Ready or another eviction is already in flight.

**Investigate:**

```bash
kubectl get pdb -A
kubectl describe pdb orders-pdb -n shop
kubectl get pods -n shop -l app=orders -o wide
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Check desired replicas, `Ready` Pods, `Pending` Pods, startup/probe health, scheduler Events, and PDB configuration. If the root cause is a lack of eligible nodes, add capacity/fix scheduling or defer maintenance. Changing `minAvailable` or removing the PDB is appropriate only after evaluating availability impact; never reflexively use `--disable-eviction` to bypass the block.

### 9.3. Drain Refuses Because a Pod Has No Controller

**Symptom:** the tool warns that a Pod does not belong to a ReplicationController, ReplicaSet, StatefulSet, DaemonSet, Job, or recognized controller.

**Cause:** deleting a standalone Pod can permanently lose the workload with no controller to recreate it. **`--force` does not turn that Pod into a self-healing replicated Pod.**

**Investigate:** check `ownerReferences`, creation manifest, Service, and attached data. Move the workload under an appropriate controller or prepare a replacement/recovery plan before deciding to delete it.

### 9.4. Drain Requires Handling a Pod Using `emptyDir`

**Symptom:** drain refuses to delete a Pod containing `emptyDir` local storage unless permitted.

**Cause:** `emptyDir` data lives only for the Pod's lifecycle; deleting the Pod typically loses that data. Distinguish regenerable caches from temporary data not yet flushed to durable storage.

**Investigate:** read Pod volumes/mounts and check whether the application flushes data or has recovery mechanisms. Consider `--delete-emptydir-data` only when losing local data is genuinely acceptable.

### 9.5. Replacement Pod Is Pending After Drain

**Symptom:** Deployment still has `replicas: 4`, but 1–2 Pods are Pending and PDB shows `disruptionsAllowed: 0`.

**Possible causes:** insufficient resource requests, taint/toleration mismatch, nodeSelector/affinity, topology spread, PVC zone mismatch, quota, or scheduler/controller not yet converged.

```bash
kubectl get pods -n shop -o wide
kubectl describe pod PENDING_POD_NAME -n shop
kubectl get nodes -o wide
kubectl describe node worker-b
kubectl get pvc -n shop
```

Read `FailedScheduling` in Events and fix the root cause. Uncordoning a repaired node can give the scheduler another candidate, but if the node under maintenance is not yet safe, prioritize adding/adjusting proper capacity rather than reopening a broken node.

### 9.6. No Pods Return After Uncordon

That can be **expected behavior**. Kubernetes does not automatically rebalance all running Pods just because a node becomes available again. If the application currently meets its desired state, controllers have no reason to spin up new Pods just to spread evenly across nodes.

To achieve distribution goals upfront, configure `topologySpreadConstraints` or affinity/anti-affinity as required. Rebalancing running Pods (if desired) is a separate process requiring cost and PDB evaluation; do not manually delete Pods in bulk just to make node distribution look balanced.

### 9.7. Node Is NotReady Despite Being Uncordoned

`uncordon` only modifies `spec.unschedulable`. If the Node is `NotReady` due to stopped kubelet heartbeats, network failure, lost runtime/CNI, resource pressure, or infrastructure failure, resolve that underlying cause. Node conditions/taints may still keep the scheduler away. Always separate node health errors from Pod scheduling constraints during inspection.

## 10. Practical Scenarios for Choosing the Right Command

| Scenario | Appropriate action | Why |
| --- | --- | --- |
| Temporarily prevent the scheduler from placing new Pods on a node suspected of disk errors, not yet ready to evacuate | `cordon`, then gather evidence | Keeps existing Pods running for investigation while limiting new workload additions. |
| Preparing to reboot a worker node for OS patches | Verify capacity/PDB → `cordon`/`drain` → maintain → `uncordon` | Moves evictable workloads off before the node shuts down. |
| Node is drained and repaired, ready for new Pods | `uncordon` after confirming node is Ready | Re-enables scheduling; no need to pull old Pods back. |
| Node runs a DaemonSet agent and drain asks for `--ignore-daemonsets` | Verify the Pod type then use the appropriate flag | DaemonSets manage node-level Pods; drain does not replace them on other nodes like Deployments. |
| Drain reports PDB violation | Check Ready status, PDB, Pending/scheduling, restore capacity | PDB is protecting the availability threshold; understand risks before bypassing. |
| A node runs a StatefulSet with a zone-bound volume | Check PVC/PV, zone, quorum, shutdown before draining | Replacement Pod may not be able to start on another node immediately. |
| Cluster runs only a single replica of an essential service | Increase redundancy or plan downtime | Cordon does not move it, and drain will stop the service. |

## 11. Operational Boundaries to Remember

### 11.1. Do Not Use Drain Merely as a "Rebalancer"

Drain disrupts current workload placement and can cause churn, cache loss, dropped connections, and volume attach/detach cycles. If your goal is optimizing resource utilization or replica spread, review scheduling constraints and appropriate orchestration mechanisms. Draining for maintenance should have a concrete infrastructure reason.

### 11.2. Replica Count and PDB Are Insufficient Without Capacity

A Deployment with 4 replicas and PDB `minAvailable: 3` only limits voluntary evictions. If all 4 replicas sit on one node, an unexpected failure of that node can still take down the entire service. Also design topology spread, multi-node/zone distribution, spare capacity, readiness checks, and network paths to protect availability.

### 11.3. Rolling Updates, Scaling, and Drain Are Separate Flows

The Deployment controller performs rolling updates per the Deployment's `maxSurge`/`maxUnavailable`; PDBs do not directly gate each rolling update step the way they do the Eviction API. Scaling/HPA also changes replica counts independently. Those operations can reduce Ready Pod counts, temporarily exhausting the PDB budget and **indirectly blocking drain**. Avoid scheduling major rollouts concurrently with multi-node maintenance without availability controls.

### 11.4. Graceful Termination Remains the Application's Responsibility

An accepted eviction does not mean in-flight requests automatically finish. Applications must handle `SIGTERM`, use an appropriate `terminationGracePeriodSeconds`, configure readiness, and drain connections. Services/EndpointSlices and proxies may need time to stop routing requests to terminating Pods. Stateful workloads require considering flushes, transactions, replication, and quorum.

### 11.5. Access Permissions and Auditing

Cordon/uncordon modify `nodes` resources; drain also affects Pods via eviction/deletion and may require read access across multiple namespaces. RBAC can partially block operations even if an operator can view nodes. If encountering `Forbidden`, verify permissions assigned to the operational account and follow least-privilege processes; do not escalate to `cluster-admin` as a quick fix.

Record the operator, node, start/end timestamps, maintenance reason, and before/after PDB/replica states. This serves as essential evidence when investigating incidents or resuming plans.

## 12. Practice Exercises

### Exercise 1: Predict State After Each Command

A cluster has 3 worker nodes. Node `worker-a` is `Ready`, hosting 2 Pods from Deployment `api` and 1 DaemonSet Pod. Deployment `api` has 4 total replicas and a PDB with `minAvailable: 3`; all 4 Pods are Ready.

1. After `kubectl cordon worker-a`, how many Pods on the node are immediately evicted? Can the Service still send requests to the 2 Pods on `worker-a`?
2. When running `kubectl drain worker-a --ignore-daemonsets`, can both `api` Pods be evicted simultaneously before any replacement Pod becomes Ready? Why?
3. Once drain completes, is the DaemonSet Pod necessarily deleted?
4. After maintenance and `uncordon worker-a`, do the 2 `api` Pods automatically return to the node?

**Guided answers:** (1) Zero Pods are evicted solely due to cordon; while Ready, existing Pods can still receive traffic. (2) With `minAvailable: 3`, normally only one eviction is allowed when all 4 are Ready; the next must wait until a replacement Pod becomes Ready. (3) The DaemonSet Pod can remain, because `--ignore-daemonsets` skips it. (4) There is no mechanism to automatically move old Pods back; the node is simply re-opened for scheduling.

### Exercise 2: Drain Blocked by Lack of Eligible Nodes

A StatefulSet requires 3 replicas, each using a zone-constrained PVC. Node `worker-a` in zone `z1` is about to undergo maintenance; the only remaining nodes are in zone `z2`. After one eviction, the replacement Pod stays Pending, Events report no node matching volume node affinity, and the PDB requires `minAvailable: 2`.

Determine:

- Is the root cause in the PDB or in scheduling/storage requirements?
- Why could lowering the PDB from 2 to 1 drop the service below its required threshold?
- Before continuing the drain, should you add a node in the matching zone, migrate data/volumes per storage capabilities, or revise the maintenance plan?

**Guided answers:** The PDB is preventing further disruption while the replacement replica is unhealthy; the slow recovery root cause is volume placement and capacity. You must resolve scheduling/volume attachment, verify quorum, and restore recoverability rather than lowering the threshold. Uncordoning a node whose maintenance is incomplete is not a safe solution.

### Exercise 3: Reading an Incident from Status

You observe:

```text
NAME       STATUS                     ROLES    AGE
worker-a   Ready,SchedulingDisabled   <none>   18d
worker-b   Ready                      <none>   18d
```

On `worker-a`, a DaemonSet Pod and a Pod without a controller remain. Meanwhile, a ReplicaSet has a Pod Pending due to insufficient CPU.

**Question:** Can you conclude drain succeeded? What must you inspect before uncordoning?

**Guided answers:** You cannot conclude success from `SchedulingDisabled` alone. Check drain history, remaining Pods and their owners, Eviction API results, PDBs, Pending Pod Events, node capacity, and maintenance status. `SchedulingDisabled` could result from a standalone cordon or an incomplete drain. Uncordon only when infrastructure and operational plans permit.

## 13. Field Operations Checklist

- [ ] Confirm exact node name, maintenance reason, time window, and accountable owner.
- [ ] Distinguish Node `Ready/NotReady` from `spec.unschedulable` and `SchedulingDisabled`.
- [ ] Inventory Pods on the node, owning controllers, and critical data/dependencies.
- [ ] Verify PDBs, Ready replicas, remaining node capacity, taints/affinity/topology, and volumes.
- [ ] Use `cordon` to stop new scheduling before operations needing node stability.
- [ ] Use `drain` when workloads truly must be evacuated; understand Eviction API, DaemonSets, unmanaged Pods, and `emptyDir` impacts.
- [ ] If drain fails or times out, inspect evicted vs. remaining Pods; do not assume rollback.
- [ ] Begin infrastructure maintenance only when evacuation level and availability meet requirements.
- [ ] `uncordon` only after the node is repaired, Ready, and no longer isolated for an unresolved issue.
- [ ] Verify Pod Ready status, EndpointSlices/Services, PDBs, real requests, latency, and error rates after maintenance.

**Remember:** `cordon` **closes the door to new Pods**, `drain` **evacuates existing Pods using safety rules**, and `uncordon` **re-opens eligibility for new Pods**. Understanding these three operations properly enables maintaining nodes while respecting desired state, PDBs, scheduling, and real workload recovery limits.
