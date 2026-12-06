# Preventing New Workloads Before Maintaining a Node

## 1. Why Prevent Scheduling Before Maintenance?

A Kubernetes cluster typically has multiple nodes running workloads simultaneously. When you need to patch the operating system, upgrade the kernel, replace hardware, inspect networking, or reboot a node, you must ensure the scheduler does not continue placing new Pods onto that node while preparing for maintenance.

If scheduling is not prevented beforehand, new Pods could be assigned to the node right after an operator begins migrating workloads. This increases the number of Pods to handle, prolongs maintenance, and can cause applications to lose capacity abruptly.

Kubernetes provides the **cordon** operation to mark a node as no longer accepting new Pods through the standard scheduler. The `kubectl cordon` command sets the Node's `spec.unschedulable` field to `true`. Running Pods continue operating; cordoning does not automatically stop, delete, or move them.

If workloads need to be moved off the node, use **drain** after cordoning. Drain asks eligible Pods to leave the node in a controlled manner, typically through the Eviction API to honor PodDisruptionBudgets (PDBs).

A typical maintenance workflow includes:

1. Check capacity and the workloads currently on the node.
2. Cordon the node to prevent the scheduler from placing new Pods on it.
3. Drain workloads in accordance with disruption and data policies.
4. Confirm the node is ready for maintenance operations.
5. Patch, reboot, or replace hardware.
6. Verify the node and workloads after maintenance.
7. Uncordon to allow the scheduler to use the node again.

## 2. What Does Cordon Do and Not Do?

Cordon is an operation that changes a node's ability to accept new Pods:

```bash
kubectl cordon worker-03
```

The output typically shows the node marked as `SchedulingDisabled`. You can verify with:

```bash
kubectl get nodes
kubectl describe node worker-03
```

In the API, the key field is:

```yaml
spec:
  unschedulable: true
```

The default scheduler will not select this node for new Pods. However:

- Pods already running on the node continue running.
- Cordon does not call the Eviction API and does not delete Pods.
- Cordon does not stop kubelet, the container runtime, or processes on the node.
- Cordon does not guarantee the node is empty of workloads.
- Cordon does not automatically create extra capacity on other nodes.
- Cordon does not replace drain if workloads need to be moved.

This is important: after cordoning, existing workloads can continue serving traffic while operators inspect and prepare for draining.

### Pods That Can Still Appear on a Cordoned Node

Cordon affects the scheduler's decisions. Several special cases must be understood:

- **DaemonSet Pods:** the DaemonSet controller often needs to run Pods on nodes to provide logging, networking, storage, or monitoring. DaemonSet Pods have a toleration for unschedulable nodes, so they can still be created on a cordoned node.
- **Pods specifying `spec.nodeName`:** when a manifest directly specifies `nodeName`, the Pod is bound to the node without going through normal scheduling decisions. Do not use `nodeName` to deploy application workloads while a node is under maintenance.
- **Custom schedulers:** a custom scheduler must implement logic that respects the unschedulable state. Do not assume every scheduler behaves identically to the default scheduler.
- **Pods with matching tolerations:** a Pod can be configured to tolerate an unschedulable node in certain scheduling flows. Check tolerations and controllers before concluding a node cannot receive any Pods.

Therefore, `SchedulingDisabled` is an important signal, not the sole proof that no new Pods will appear. Continue observing Pods per node throughout the procedure.

## 3. Distinguishing Cordon, Drain, and Taint

These three concepts are often mentioned together but serve different purposes:

| Mechanism | Effect | When to Use |
|---|---|---|
| `cordon` | Marks a node unschedulable so the standard scheduler does not place new Pods on it | Preparing a node for maintenance |
| `drain` | Evicts/deletes eligible Pods from the node via a graceful process | Moving workloads off a node |
| `taint` | Attaches a condition to a node; Pods need a matching toleration to be scheduled or remain there depending on the effect | Classifying nodes, isolating workloads, or controlling placement |

Cordon uses the `spec.unschedulable` field; taint uses `spec.taints`. They are not the same operation.

Example of tainting a node:

```bash
kubectl taint nodes worker-03 maintenance=true:NoSchedule
```

A `NoSchedule` taint prevents Pods without a matching toleration from being scheduled onto the node. Currently running Pods are generally not evicted simply because this taint is added.

Other effects behave differently:

- `NoSchedule`: do not schedule new Pods unless the Pod tolerates the taint.
- `PreferNoSchedule`: the scheduler tries to avoid the node, without a strict guarantee.
- `NoExecute`: Pods without a toleration may be evicted from the node; Pods with a toleration specifying `tolerationSeconds` may remain for the specified duration.

For maintaining a node, `cordon` is the direct and clearly visible way to stop normal scheduling. Do not add `NoExecute` arbitrarily, as it can trigger unplanned evictions.

## 4. Pre-Cordon Checks

Before isolating a node, determine which workloads are running on it and whether the cluster has enough capacity to absorb them on the remaining nodes.

### 4.1. Inspect the Node and Resource State

```bash
kubectl get nodes -o wide
kubectl describe node worker-03
kubectl top nodes
```

Check:

- Whether the node is `Ready`.
- Allocatable CPU/memory and scheduled requests.
- Taints, labels, topology zone, and node pool.
- Disk pressure, memory pressure, PID pressure, and other conditions.
- Whether the node is currently upgrading or managed by other automation.

`kubectl top` shows current usage; the scheduler primarily evaluates requests, allocatable resources, affinity, taints, topology, and other constraints. Another node with low CPU usage may still lack capacity by requests or be ineligible for the Pods.

### 4.2. List Pods on the Node

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03
```

For each Pod, determine:

- Whether it belongs to a Deployment, ReplicaSet, StatefulSet, DaemonSet, Job, or another controller.
- Whether it is a standalone Pod created directly by a user.
- Whether it uses `emptyDir`, a local PV, or node-local data.
- Whether it has node affinity, nodeSelector, or topology spread constraints preventing it from running on another node.
- Whether it uses `hostPath`, `hostNetwork`, `hostPID`, or a node device.
- Whether it is a quorum member of a database, etcd, or stateful system.

Pods without a managing controller may not be recreated after being drained. Do not delete standalone Pods without first determining how to recover them.

### 4.3. Check PDBs and Replicas

```bash
kubectl get pdb -A
kubectl describe pdb <pdb-name> -n <namespace>
kubectl get deployments,statefulsets -A
```

Compare:

- The PDB's `minAvailable` or `maxUnavailable`.
- Current `disruptionsAllowed`.
- Desired replicas versus Ready replicas.
- Whether readiness probes accurately reflect serving capability.
- Whether anti-affinity and topology spread distribute replicas across nodes/zones.
- Whether the remaining Pods have enough capacity to absorb traffic and load after draining.

If `disruptionsAllowed` is 0, drain may have to wait or fail when eviction is blocked by the PDB. Do not immediately bypass the PDB just to finish a maintenance window.

### 4.4. Check Data and Storage

Different storage types have different impacts:

| Data/Volume Type | What to Verify Before Drain |
|---|---|
| `emptyDir` | Data will be lost when the Pod is deleted; proceed only if data is ephemeral or already handled |
| PVC using network storage | CSI attach/detach, access mode, attach time, and ability to mount on another node |
| Local PersistentVolume | PV is typically bound to a specific node/topology; replacement Pods may fail to schedule on other nodes |
| `hostPath` | Data resides on the node filesystem; drain does not automatically move the data |
| Ephemeral volume | Check lifecycle and where data is stored before deleting the Pod |

Do not treat drain as a backup operation. Durable data must be stored on storage with an appropriate lifecycle and recovery capability.

## 5. How PodDisruptionBudget Protects Availability

A PodDisruptionBudget (PDB) limits the number of Pods that can be disrupted by voluntary disruptions through the Eviction API. `kubectl drain` uses the eviction mechanism by default when supported by the API, so a PDB can cause drain to wait until sufficient disruption budget is available.

Example of a PDB requiring at least two Pods to always be available:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: production
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

If a Deployment has three healthy Pods and the PDB selector matches all three, theoretically only one Pod can undergo voluntary disruption at a time. Once the replacement Pod is Ready, the budget can be replenished to continue draining the next Pod.

You can use `maxUnavailable` instead of `minAvailable`:

```yaml
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: orders-api
```

Do not configure both `minAvailable` and `maxUnavailable` in the same PDB.

A PDB does not guarantee zero application disruption in all scenarios:

- PDBs primarily control voluntary evictions via the Eviction API.
- Node crashes, power outages, or network failures are not prevented by a PDB.
- Deleting Pods directly instead of evicting may not honor the PDB.
- `kubectl drain --disable-eviction` uses delete instead of eviction and bypasses PDBs; consider this only in approved emergency situations.
- A PDB does not create extra replicas, ensure replicas are in different failure domains, or fix misconfigured readiness probes.
- A PDB does not replace database quorum or failover protocols.

For stateful workloads, check PDBs, quorum, replication lag, leader placement, and storage recoverability together.

## 6. Draining Workloads Off the Node

Common drain command:

```bash
kubectl drain worker-03 --ignore-daemonsets
```

Drain automatically cordons the node if it is not already cordoned. Then, kubectl requests eligible Pods to leave the node. Once eviction is accepted, controllers such as Deployments or StatefulSets create replacement Pods per desired state, and the scheduler finds suitable nodes.

### Common Flags

| Flag | Effect | Notes |
|---|---|---|
| `--ignore-daemonsets` | Allows drain to proceed even though the node has DaemonSet-managed Pods; DaemonSet Pods stay on the node | Does not delete DaemonSet Pods |
| `--delete-emptydir-data` | Allows deleting Pods that use `emptyDir` | Data inside `emptyDir` will be lost |
| `--force` | Allows handling Pods not managed by a controller | Can lose standalone Pods; not a PDB bypass button |
| `--grace-period` | Adjusts graceful termination time for drained Pods | Choose based on the application and lifecycle hooks |
| `--timeout` | Limits total wait time for drain | On timeout, inspect remaining blocked Pods/PDBs |

Example of a drain intentionally accepting loss of temporary data in `emptyDir`:

```bash
kubectl drain worker-03 --ignore-daemonsets --delete-emptydir-data --timeout=15m
```

Do not add `--force` or `--disable-eviction` out of habit. First identify which Pod is blocking drain and why.

### DaemonSet-Managed Pods

DaemonSet Pods stay on the node during a drain, and kubectl requires `--ignore-daemonsets` to continue. These are typically node-level agents such as CNI, CSI, log collectors, or monitoring agents.

If the node is about to reboot, DaemonSet Pods will stop along with the node. When the node returns, the DaemonSet controller can recreate/restore the appropriate Pods. Confirm essential agents are functioning again before reopening the node to regular workloads.

### Pods Using emptyDir

Drain does not delete Pods using `emptyDir` unless the operator permits it with `--delete-emptydir-data`. This flag means temporary data in the volume will be lost when the Pod is deleted. Verify whether the application uses `emptyDir` to store data requiring recovery.

### Pods Without a Controller

Pods created directly—not belonging to a Deployment, StatefulSet, Job, or other controller—may not be recreated after a drain. `--force` allows processing some of these Pods, but does not create a replacement controller. Use it only after confirming the Pod can be recreated or is no longer needed.

### Static Pods and Mirror Pods

Static Pods are managed by kubelet from manifests on the node. The API server may display a representative mirror Pod, but drain cannot control static Pod lifecycles like regular Pods. Static Pods may continue running until the node/kubelet stops or the manifest is altered. For control plane nodes, follow dedicated control plane and etcd maintenance procedures.

## 7. Capacity and Scheduling Constraints After Drain

Cordon and drain only alter placement; they do not guarantee replacement Pods can run on other nodes.

Reasons replacement Pods become Pending:

- Remaining nodes lack sufficient CPU/memory requests or Pod slots.
- Node affinity/nodeSelector specifically requires the cordoned node.
- Taints on other nodes are not tolerated by the Pod.
- Pod anti-affinity cannot find a qualifying node.
- Topology spread requires a distribution the cluster cannot currently satisfy.
- PVCs or local PVs are bound to a specific zone/node.
- The Pod uses a `hostPort` or a device resource that is already occupied.
- Admission policies reject the new Pod.
- Namespace quota is exhausted.

Before draining, simulate absorption capacity based on requests and placement constraints. You can inspect scheduler events after a Pod is created:

```bash
kubectl get pods -n production -o wide
kubectl describe pod <replacement-pod> -n production
```

Messages like `Insufficient cpu`, `Insufficient memory`, `node(s) had untolerated taint`, or `didn't match Pod's node affinity` indicate the cause to address.

If the cluster lacks capacity, you may need to scale the node pool first, reduce load, adjust replicas, or schedule maintenance for an appropriate window. Do not drain multiple nodes simultaneously if doing so exhausts capacity or violates application PDBs.

## 8. Controlled Single-Node Maintenance Procedure

### Step 1: Define Scope and Stop Conditions

- Select the correct node and confirm its node pool/zone.
- Identify the maintenance type, expected duration, and rollback options.
- Check whether the node is a control-plane/etcd member or runs critical stateful workloads.
- Notify workload-owning teams per operational procedures.
- Define stop criteria: PDB disallows eviction, workload loses quorum, insufficient capacity, or unsafe storage state.

### Step 2: Inspect the Cluster Before Cordoning

```bash
kubectl get nodes -o wide
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03
kubectl get pdb -A
kubectl top nodes
```

Ensure critical workloads have enough healthy replicas, remaining nodes have capacity, and storage can attach elsewhere. Resolve any standalone Pods or local state beforehand.

### Step 3: Cordon the Node

```bash
kubectl cordon worker-03
kubectl get nodes
```

Confirm the node displays `SchedulingDisabled`. Observe newly created Pods and verify the scheduler does not place normal workloads on that node. If new Pods still appear, check DaemonSets, `nodeName`, tolerations, or custom schedulers.

### Step 4: Drain the Node

```bash
kubectl drain worker-03 --ignore-daemonsets --timeout=15m
```

Add `--delete-emptydir-data` only if temporary data loss is acceptable. Add `--force` only after checking unmanaged Pods. Default to eviction so PDBs protect voluntary disruptions.

If drain is blocked:

1. Inspect the exact Pod and PDB involved.
2. Check `disruptionsAllowed`, healthy replicas, and readiness.
3. Check capacity, affinity, storage, and controllers.
4. Wait for replacement Pods to become Ready or restore replicas if needed.
5. Adjust the plan/capacity and retry according to the runbook.

Do not delete PDBs or use `--disable-eviction` just to make the drain command finish faster.

### Step 5: Verify the Node Before Maintenance

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03
kubectl describe node worker-03
```

Confirm no normal workloads needing migration remain. DaemonSet Pods and mirror Pods may still appear; distinguish them from application Pods. Verify controllers have created replacement replicas and applications remain healthy.

### Step 6: Perform Maintenance

Perform OS patching, kernel updates, reboots, or hardware replacement according to platform procedures. Keep the node cordoned throughout maintenance. With managed Kubernetes, use the provider's node pool/maintenance workflow if required.

### Step 7: Verify After Maintenance

```bash
kubectl get node worker-03
kubectl describe node worker-03
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03
```

Verify the Node is `Ready`, kubelet/container runtime are active, CNI/CSI/DaemonSet agents are healthy, conditions report no DiskPressure/MemoryPressure/PIDPressure, and the node has the expected version/configuration.

### Step 8: Uncordon When the Node Is Ready

```bash
kubectl uncordon worker-03
kubectl get nodes
```

Uncordon puts the node back into a state usable by the scheduler. It does not automatically move Pods from other nodes back to the newly maintained node. New Pods will be scheduled onto it when needed and when constraints match.

After uncordoning, observe new workloads, node resources, events, and runtime errors. If issues are detected, cordon again and continue investigating.

## 9. When Should You Not Drain Immediately?

Certain situations require pausing and further evaluation:

- **PDB disallows disruption:** `disruptionsAllowed` is 0 or the PDB has no healthy Pods.
- **Application has only one replica:** draining can cause service downtime while the Pod is recreated.
- **Database requires quorum:** losing one more voter could break commit capability.
- **Local PV:** replacement Pods may be unable to run on another node because the volume is bound to the node.
- **Node is NotReady/unreachable:** deleting Pod objects cannot be taken as proof that the old process has stopped.
- **Unmanaged Pods:** no controller will recreate them after eviction.
- **Essential DaemonSet or static Pods:** requires separate procedures for node agents/control plane.
- **Cluster lacks capacity:** replacement workloads will stay Pending or cause pressure on remaining nodes.

Especially when a node is unreachable, the control plane cannot confirm the old process has stopped. If the workload writes data, storage/database fencing mechanisms and unreachable-node procedures are required. Do not force-delete a stateful Pod and start a new writer without confirming the old write authority has been revoked.

## 10. Multiple Nodes Needing Maintenance: Proceed Sequentially

When multiple nodes need maintenance, do not cordon/drain them all at once if applications lack sufficient replicas or the cluster lacks remaining capacity.

A common strategy:

1. Maintain one node per failure domain within verified limits.
2. Wait for replacement workloads to become Ready and replication/quorum to stabilize.
3. Check PDBs, capacity, and latency after each node.
4. Proceed to the next node only once the cluster returns to a safe state.
5. Halt the maintenance rollout if errors rise, Pods stay Pending, or quorum/replication degrades.

PDBs can protect the available Pod count, but they do not automatically guarantee zone distribution. Topology spread and anti-affinity help place replicas, yet actual placement must be verified before starting.

With Cluster Autoscaler or managed node pools, know whether automation might replace nodes, scale down, or provision new nodes during maintenance. Avoid having two control systems change placement simultaneously without coordination.

## 11. Distinguishing Cordon From Node Shutdown Operations

Cordon only updates scheduling status in the Kubernetes API. It does not:

- Power off or reboot the node.
- Stop kubelet/container runtime.
- Sever active network connections.
- Migrate existing Pods.
- Verify that data has been backed up.
- Fence an isolated node away from storage.

Drain is a controlled workload eviction operation; shutdown/reboot is an OS- or infrastructure-level action. Complete and verify drain before shutting down if workloads can be migrated normally.

If a node has already shut down abruptly, cordoning can still help prevent the scheduler from placing new Pods on it when it returns, but it does not resolve old processes or volume ownership while the node was isolated.

## 12. Practice Scenario: Maintaining a Worker Running an API and Queue Worker

Node `worker-03` runs two API Pods from a three-replica Deployment and one consumer Pod from a two-replica Deployment. Both workloads have PDBs; the API requires at least two healthy Pods, and the consumer requires at least one healthy Pod.

Before maintenance:

- Confirm the API has three Ready Pods and the consumer has two Ready Pods.
- Check PDB `disruptionsAllowed` and confirm each Pod on the node can be evicted.
- Confirm other nodes have enough requests capacity.
- Verify the consumer can handle message redelivery and has idempotent side effects.
- Verify there are no local PVs or data that must be retained on the node.

Execution:

1. Run `kubectl cordon worker-03`.
2. Confirm the node shows `SchedulingDisabled`.
3. Run `kubectl drain worker-03 --ignore-daemonsets --timeout=15m`.
4. Monitor replacement Pods on other nodes and confirm they become Ready.
5. If the consumer is blocked by a PDB, wait for another replica to become Ready or adjust concurrency per the runbook; do not bypass the PDB arbitrarily.
6. Confirm only required DaemonSet/mirror Pods remain on the node.
7. Maintain and reboot the node.
8. Wait for Node Ready and DaemonSet agents to resume functioning.
9. Run `kubectl uncordon worker-03`.
10. Monitor API error rate, queue lag, and Pod placement after the node returns.

Expected outcome: the node is maintained while application replicas continue serving on other nodes. If capacity is insufficient or PDBs disallow eviction, adjust the plan before proceeding.

## 13. Operational Checklist

Before cordoning:

- Confirmed the right node and maintenance purpose.
- Checked Node Ready, resource pressure, and node pool.
- Listed Pods, owners/controllers, DaemonSets, and static Pods.
- Checked PDBs, Ready replicas, quorum, and topology.
- Checked requests/capacity on remaining nodes.
- Assessed `emptyDir`, local PVs, `hostPath`, and volume attachments.
- Identified unmanaged workloads or Pods bound directly via `nodeName`.
- Notified owners and defined stop conditions.

Before shutdown:

- Node is cordoned.
- Drain completed as planned.
- Replacement Pods created and healthy.
- No workloads needing migration remain.
- Storage and data have been handled.
- PDBs and quorum remain in a safe state.

After maintenance:

- Node is `Ready`, kubelet and runtime are active.
- CNI/CSI/DaemonSet agents are healthy.
- No pressure conditions or system errors.
- Uncordoned at the right time.
- Workloads, service traffic, and queue processing operate normally.
- Metrics/events report no new errors.

## 14. Self-Check

1. Which Node field does `kubectl cordon` modify?
2. Why are running Pods not stopped when a node is cordoned?
3. How does cordon differ from drain?
4. Why can DaemonSet Pods still appear on a cordoned node?
5. How does a Pod declaring `spec.nodeName` interact with cordon?
6. How does a `NoSchedule` taint differ from `NoExecute`?
7. Why does drain default to the Eviction API and how does this relate to PDBs?
8. What does `disruptionsAllowed = 0` indicate?
9. When is `--delete-emptydir-data` needed and what data will be lost?
10. How does `--force` differ from `--disable-eviction`?
11. Why can a local PV or node affinity leave a replacement Pod Pending?
12. Why should multiple nodes not be drained simultaneously?
13. Does uncordon automatically move Pods from other nodes back to the newly maintained node?
14. When a node is unreachable, why can force-deleting a stateful Pod be dangerous?
15. What conditions must be verified before rebooting a node?

**Answer Key:**

1. `kubectl cordon` sets `spec.unschedulable: true`.
2. Cordon only stops the scheduler from placing new Pods via standard scheduling; it does not evict or stop existing Pods.
3. Cordon marks a node to stop receiving new Pods; drain cordons and evicts eligible workloads off the node.
4. DaemonSets need to deploy agents per node, and their Pods have a toleration for unschedulable nodes.
5. `nodeName` binds the Pod directly to the node, bypassing the standard scheduler's node selection.
6. `NoSchedule` blocks new Pods without a toleration; `NoExecute` can also evict existing Pods without a toleration.
7. The Eviction API checks PDBs before allowing voluntary disruption; this allows drain to wait when the disruption budget does not permit it.
8. No additional disruptions are currently permitted by the PDB at that moment; you must wait for healthy replicas or adjust the plan/capacity.
9. When a Pod uses `emptyDir` and drain needs permission to delete that Pod. Data inside `emptyDir` will be lost.
10. `--force` allows processing Pods without a managing controller; `--disable-eviction` bypasses the Eviction API/PDB by using delete.
11. Local PVs or affinity may allow the Pod to run only on a specific node/zone; other nodes do not satisfy this, so the scheduler leaves the Pod Pending.
12. Because too many replicas could be lost at once, exceeding PDBs or leaving the cluster short on capacity.
13. No. Uncordon only permits new scheduling; existing Pods on other nodes stay there until another scheduling decision occurs.
14. The old process might still be running and holding write authority despite the node losing contact; deleting the object and creating a new writer can cause split-brain or data corruption.
15. Cordon/drain completed, replacement workloads healthy, PDBs/quorum safe, storage handled, and no workloads needing migration remain on the node.
