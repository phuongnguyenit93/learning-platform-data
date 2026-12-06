# Planning Maintenance with Headroom Capacity and Workload Impact

In Kubernetes, node maintenance is more than rebooting a machine or upgrading an operating system. When a node stops accepting new Pods and running Pods are relocated, the cluster must **have sufficient resources and scheduling eligibility to run those workloads elsewhere**. Without enough headroom, replacement Pods can stay `Pending`; without enough healthy replicas, users can suffer timeouts or outages. For stateful workloads, relocation also depends on volumes, startup ordering, quorum, and how applications hand off connections.

This lesson belongs to the **Node Operations** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Pods, Deployments, Services, scheduling, storage, RBAC, and autoscaling with the **desired state** principle: controllers can spawn replacement Pods, yet actual serving capability depends on available nodes, placement constraints, and application health. The goal is to prepare, execute, monitor, and verify maintenance in a risk-controlled manner.

After this lesson, learners will be able to:

- Distinguish types of node maintenance and the effects of `cordon`, `drain`, eviction, restarts, and node replacement.
- Inventory workload resources and constraints before maintenance; calculate **N-1** capacity budgets and reserve headroom for rollouts, autoscaling, or concurrent failures.
- Correctly read PodDisruptionBudgets (PDBs), Pod status, ReplicaSets, StatefulSets, DaemonSets, volumes, and scheduler events when drain stalls.
- Execute a maintenance runbook with entry criteria, operation sequence, monitoring metrics, stop triggers, and rollback/recovery steps.
- Distinguish planned maintenance from sudden node-failure handling, and verify application-level availability after changes.

## 1. Which Layers Does Node Maintenance Impact?

A serving node may simultaneously run application Pods, network/logging DaemonSets, local volumes, kubelet, and the container runtime. Losing a node can affect both **processing capacity** and **session continuity**.

```text
Maintenance / upgrade / node replacement plan
                    |
                    v
               Cordon node
         (stop new Pod placement)
                    |
                    v
                Drain node
           (request Pod eviction)
            /          |          \
           v           v           v
      PDB allows   Pod blocked    Pod with volume/
      eviction     by PDB/error   placement constraint
           |                        |
           v                        v
    Controller creates new Pod   Verify storage,
           |                     scheduling, quorum
           v
   Scheduler picks node with room
           |
           v
     Image pull / mount / init
           |
           v
       Readiness passes
           |
           v
  Service has healthy endpoints again
```

Along this path, **desired replicas** does not equal **ready replicas**. Kubernetes may be trying to reach desired state while constrained by resources, affinity, quotas, storage attachment, or startup times. Never use `kubectl get nodes` or `Pod Running` as sole proof that maintenance had zero user impact.

| Activity | Meaning | Primary impact |
| --- | --- | --- |
| `kubectl cordon` | Marks node ineligible for normal scheduling | Existing Pods stay running; new workloads require other nodes |
| `kubectl drain` | Cordons and requests eviction of movable Pods on the node | App Pods are recreated elsewhere by controllers if configs/conditions allow; respects PDBs |
| Restart kubelet | Restarts the node agent | Does not automatically relocate Pods; can briefly disrupt observation/control depending on node state |
| Reboot / OS upgrade | Node temporarily stops executing workloads | Unrelocated Pods can suffer outages; networking and volumes must recover |
| Node replacement | Removes old node and joins new node to pool | Must confirm new node has matching labels, taints, CNI/CSI, config, and allocatable |
| `kubectl uncordon` | Re-enables scheduling on the node | Does not verify app recovery; run only after node is confirmed healthy |

**Eviction is not forced Pod deletion.** `kubectl drain` defaults to the Eviction API when supported by the cluster, so PDBs can block voluntary evictions. An unexpected node crash can lose Pods without a PDB stopping it; a PDB controls **voluntary** disruptions, not all infrastructure failures.

## 2. Pre-Maintenance Inventory: Know What the Node Holds

Before scheduling work, verify the **exact cluster/context, node pool, zone, workload groups, and dependencies**. A single node can host Pods from many namespaces; inspecting only one application's namespace misses impacts on DNS, ingress, monitoring, storage, batch jobs, or other teams.

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node worker-1
kubectl get pods -A --field-selector spec.nodeName=worker-1 -o wide
kubectl get pdb -A
kubectl get pvc -A
kubectl get pv
```

`worker-1` is an illustrative node name to replace with your real node. `kubectl describe node` shows `Conditions`, `Allocatable`, `Allocated resources`, taints, and events. `Allocated resources` is based on declared requests/limits; `kubectl top node` reflects point-in-time usage and typically requires Metrics Server. **Idle CPU does not mean the scheduler will place more Pods** if total requests or constraints are already saturated.

Build an inventory table for every critical workload:

| Property | Why record it |
| --- | --- |
| Owner: Deployment, StatefulSet, Job, DaemonSet, or standalone Pod | Determines who recreates the Pod and whether it can relocate automatically |
| Desired/ready/available replicas | Evaluates healthy replica count before intentionally losing one Pod |
| CPU/memory/ephemeral-storage requests and limits | Determines placement room and pressure on remaining nodes |
| Node selector, affinity, taints/tolerations | Constrains target nodes; cluster CPU spare capacity may still block placement |
| `topologySpreadConstraints`, anti-affinity, zones | Impacts availability and replacement eligibility within or across zones |
| PVC/PV, StorageClass, local volumes | Determines whether volumes can detach/attach to another node and topology limits |
| PDB, termination grace, `preStop`, readiness/startup probes | Governs whether drain blocks, how requests drain, and when new Pods become ready |
| Downstream state, quorum, leaders | Multi-replica services may still need specific members or quorum to accept writes |

For StatefulSets, don't just count replicas: understand startup ordering and failover for databases/brokers, data replication, and tolerance for losing one member. For DaemonSets, count per-node overhead across **each target node**; drain normally skips DaemonSet Pods rather than evicting via Eviction API. Static (mirror) Pods and controller-less Pods also require distinct handling.

## 3. Calculating Headroom Capacity: From Raw CPU to Actual Pod Placement

### 3.1. Usable Capacity After Node Reservations

Never budget from raw machine `Capacity`. The scheduler evaluates `Allocatable`; furthermore, system/DaemonSet Pods consume requests on every node. Capacity available for regular workloads can be estimated as:

\[
C_{\mathrm{usable,node}} = C_{\mathrm{allocatable,node}} - R_{\mathrm{systemPods,node}}
\]

Calculate separately for CPU, memory, ephemeral storage, and specific limits like Pod/IP counts or volume attachments. Here `R_systemPods` covers requests of system/DaemonSet Pods **already running on the node**; do not subtract them twice if your usage data already includes them.

Suppose you have **4 identical worker nodes**, each with `Allocatable` of **4 CPU and 16 GiB RAM**. System/DaemonSet Pods on each node already declare `requests` totaling **0.5 CPU and 1 GiB RAM**. Remaining usable headroom for regular workloads on each node is **3.5 CPU and 15 GiB RAM**.

| State | Active nodes | Usable CPU | Usable RAM |
| --- | ---: | ---: | ---: |
| Normal | 4 | 14 CPU | 60 GiB |
| Maintaining one node without adding one | 3 | 10.5 CPU | 45 GiB |
| Adding one node pre-maintenance, then draining one node | 4 | 14 CPU | 60 GiB |

Suppose total CPU requests of all regular workloads equal **12 CPU**, and memory requests equal **36 GiB**. Normally 4 nodes satisfy total demand. Yet losing one node leaves 3 nodes with only **10.5 usable CPU**—short by **1.5 CPU** even though memory has room. You must trim demand appropriately, add a suitably sized node, or adjust maintenance batching **before** draining.

Adding one node upfront expands the pool to 5 nodes; after draining one node, 4 active nodes remain, holding 12 CPU requests with **2 CPU requests spare**. Still, this aggregate calculation is a **necessary condition, not sufficient**. If a single Pod needs 4 CPU on nodes with at most 3.5 usable CPU each, or target nodes sit in a different zone from a PVC, that Pod still stays `Pending`. Similarly, required pod anti-affinity can prevent placing multiple replicas on the same node despite free resources.

### 3.2. N-1, N-2 Targets and Rollout Headroom

- **N-1:** after one node leaves service, critical Pods still have enough space to schedule and reach readiness. This is the common baseline for sequential single-node maintenance.
- **N-2 or single-zone loss:** required when the cluster must survive an independent failure mid-maintenance. In the 5-node example with 3.5 usable CPU each, losing two nodes leaves **10.5 CPU**—insufficient for 12 CPU requests; N-1 passes while N-2 fails.
- **Surge/scale reserve:** reserve room for extra Pods during Deployment rolling updates (`maxSurge`), HPA scale-ups, scheduled Jobs, and system Pods on new nodes.
- **Recovery latency:** new nodes take time to provision machines, initialize CNI/CSI, pull images, mount volumes, and pass readiness. Capacity that "will arrive in a few minutes" may not protect SLOs during a maintenance window.

Each Pod must fit intact on **one eligible node**. Perform bin-packing checks against requests, constraints, taints, and topology rather than comparing cluster-wide totals alone. Set headroom buffers using peak metrics, real profiles, and failure scenarios instead of a fixed arbitrary percentage for all workloads.

### 3.3. Relationship Between Quotas, HPA, and Node Autoscalers

If HPA adds replicas mid-drain, `ResourceQuota` must allow new Pods to be created before the scheduler searches for eligible nodes. Raising quotas does not create nodes; adding nodes does not raise quotas. Cluster Autoscaler or equivalent node provisioners can scale out when Pods fail to schedule, subject to node group limits, cloud quotas, instance types, zones, and provisioning lag.

For scheduled maintenance, it is usually safer to **pre-provision capacity and verify new nodes are `Ready` before draining**, rather than expecting an autoscaler to react only after Pods turn `Pending`. Never treat HPA `maxReplicas` as guaranteed runnable capacity without provisioning matching requests, quotas, and nodes.

```bash
kubectl top nodes
kubectl get nodes -o custom-columns=NAME:.metadata.name,CPU:.status.allocatable.cpu,MEMORY:.status.allocatable.memory,PODS:.status.allocatable.pods
kubectl -n shop get resourcequota
kubectl -n shop get hpa
kubectl -n shop get deployment
```

`kubectl top` spots rising usage, whereas `describe node`/`get resourcequota` reveals admission and scheduler bounds. Never rely on a low-usage snapshot to conclude full Pod capacity exists during node loss.

## 4. PDBs and `drain` Limitations

A **PodDisruptionBudget (PDB)** regulates how many Pods can be **voluntarily** disrupted concurrently via the Eviction API. Configure `minAvailable` or `maxUnavailable` to align with replica counts and real capacity, avoiding settings that block every eviction.

Example: Deployment `orders` has 6 replicas spread across nodes and requires at least 5 healthy replicas during maintenance:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-pdb
  namespace: shop
spec:
  minAvailable: 5
  selector:
    matchLabels:
      app: orders
```

When all 6 replicas are healthy, the voluntary disruption budget normally permits **1 Pod** to be evicted at a time. After eviction, the Deployment creates a replacement Pod; once the new Pod becomes ready and the PDB updates its healthy count, drain can proceed if another Pod of that workload sits on the node. If only 5 Pods were healthy beforehand, `disruptionsAllowed` may be 0 and drain blocks. A PDB **does not create** node capacity and does not prevent active app sessions from dropping.

```bash
kubectl -n shop get pdb orders-pdb -o yaml
kubectl -n shop describe pdb orders-pdb
kubectl -n shop get deploy orders
kubectl -n shop get pods -l app=orders -o wide
```

In PDB `status`, check `currentHealthy`, `desiredHealthy`, `expectedPods`, `disruptionsAllowed`, `observedGeneration`, and events. Trust `disruptionsAllowed` only once the controller reconciles against the current config generation. A PDB overlapping another PDB's selector or using an overly broad selector can cause eviction errors or impact unintended Pods; always verify matched Pods.

| Scenario | Consequence |
| --- | --- |
| 1-replica Deployment, PDB `minAvailable: 1` | Zero budget to evict the sole healthy replica; drain blocks until capacity increases or planned downtime is accepted |
| 6 replicas, PDB `minAvailable: 5`, all 6 healthy | Typically allows evicting at most 1 replica at a time, per live PDB state |
| 6 replicas, only 5 healthy | `disruptionsAllowed` typically drops to 0; fix the unhealthy replica before draining |
| Replacement Pod fails readiness due to resource shortage | PDB can keep blocking subsequent evictions even though the Deployment spawned a Pod |
| Sudden node crash | PDB does not stop Pod loss; requires HA topology and controller recovery |

Where supported by your cluster version, PDB `unhealthyPodEvictionPolicy` adjusts eviction handling for unhealthy Pods. For example, `AlwaysAllow` allows draining unhealthy Pods per policy so one broken Pod does not wedge maintenance; evaluate impact and cluster policy before using it. Never add it blindly before diagnosing why a Pod is unready.

**Do not use** protection-bypassing flags like `--disable-eviction`, `--force`, or `--grace-period=0` merely because drain waits. These flags carry distinct technical semantics and risk downtime or deleting Pods without controller recreation; use overrides only with evidence and formal exception processes.

## 5. Impact on Each Workload Type

### 5.1. Deployment, ReplicaSet, and Service

For Deployments, controllers maintain desired replica counts and spawn new Pods when old ones are evicted. Availability requires sufficient ready replicas **before** drain begins, schedulable replacement Pods, and clean connection draining in the app.

A request lifecycle typically unfolds as: eviction starts Pod termination; EndpointSlice updates endpoint state; proxies/service meshes/load balancers stop routing new requests or drain connections per config; the Pod handles `SIGTERM` and completes in-flight requests within the grace period. Propagation delays across endpoint sync and proxy caches mean traffic never stops instantaneously.

**Readiness** should reflect ability to accept new requests, while **liveness** detects processes genuinely needing restart. If liveness trips under high CPU, mass restarts mid-drain further shrink capacity. Size `terminationGracePeriodSeconds` and shutdown logic to cover the longest acceptable request duration. Background workers should ack/commit jobs cleanly to avoid lost or duplicated work.

### 5.2. StatefulSet, PVCs, and Data

StatefulSets maintain stable Pod identities and typically bind a PersistentVolumeClaim per replica. Evicting a StatefulSet Pod **does not mean data vanishes**, yet replacement Pods may wait for volume detach/attach or fail scheduling if PVs are pinned to specific nodes/zones. Verify:

- Whether the StorageClass and CSI driver support moving/mounting volumes to candidate nodes; PV `nodeAffinity` and volume zones.
- Access modes like `ReadWriteOnce` and detaching from the old node before attaching on another; volume wait times can extend replica downtime.
- Local data on `hostPath`, `local` PVs, or attached physical disks. **Node-bound Local PVs do not migrate data automatically** when Pods shift nodes; plan separate migration/replication.
- Quorum, replication lag, leader election, consistency, and minimum write-capable members. A 3-node cluster often survives losing one member if quorum is 2, though never assume every database shares identical rules.
- Jobs/consumers holding ephemeral state or files not yet flushed to durable storage; verify retries, checkpoints, and idempotency.

```bash
kubectl -n shop get statefulset
kubectl -n shop get pvc -o wide
kubectl get pv -o wide
kubectl get storageclass
kubectl -n shop get pods -o wide
```

`emptyDir` is bound to Pod lifecycle and loses data when Pods are deleted during drain. `kubectl drain` normally stops on Pods with `emptyDir` data; depending on version, `--delete-emptydir-data` allows proceeding, yet **use it only after verifying data is disposable**. This flag does not solve Local PV migration or StatefulSet data replication.

### 5.3. DaemonSets, Static Pods, and Unmanaged Workloads

DaemonSet Pods run per node, commonly for CNI, logging, monitoring, or storage plugins. `kubectl drain` requires explicit DaemonSet handling, typically `--ignore-daemonsets` to skip them when evicting regular workloads. DaemonSet Pods can remain until the node actually shuts down; never assume they migrated like Deployments.

Standalone Pods lacking a recognized controller will not recreate on another node. The drain `--force` flag allows deleting controller-less Pods; evaluate impact first. Static Pods are managed by kubelet from local manifests, and their API mirror Pods cannot be managed like Deployment Pods. Control-plane nodes need dedicated plans for etcd quorum/API availability rather than mechanically applying worker-node procedures.

## 6. Scheduling: Sufficient Aggregate Resources Can Still Leave Pods `Pending`

Scheduling constraints govern target node selection:

| Constraint | Example failure during drain | How to inspect |
| --- | --- | --- |
| `nodeSelector` / required node affinity | Pod requires a special label only on the old node | Pod spec, labels on remaining nodes |
| Taints and tolerations | Free node exists yet Pod lacks matching toleration | `kubectl describe node`, Pod tolerations |
| Required Pod anti-affinity | Max one matching replica allowed per node | Pod `affinity`, existing replica placement |
| `topologySpreadConstraints` | Skew across zones/nodes exceeds `maxSkew` under `DoNotSchedule` | Topology keys, zone labels, Pod placements |
| Storage topology | PVC attaches only within a specific zone or node | PV `nodeAffinity`, CSI, VolumeAttachment/events |
| Per-node contiguous headroom | 2 CPU free across cluster, yet no single node has 2 contiguous CPU | Pod requests, node allocatable/allocated |
| Node Pod/IP limits | CPU/RAM available yet node hit max pods or network IP exhaustion | Node `allocatable.pods`, CNI/IPAM events |

```bash
kubectl -n shop describe pod <pending-pod-name>
kubectl get nodes --show-labels
kubectl describe node <candidate-node>
kubectl -n shop get events --sort-by=.lastTimestamp
```

In `Pod Events`, read the exact `FailedScheduling` message (such as `Insufficient cpu`, `node(s) didn't match Pod's node affinity/selector`, `untolerated taint`, or `volume node affinity conflict`). Never remove affinity rules or taints hastily upon seeing `Pending`: they may protect security boundaries, data integrity, or zonal availability.

## 7. Risk-Based Maintenance Scheduling

A maintenance window needs at least: **an accountable owner and incident contacts**, node scope, start/end timestamps, SLO/abort criteria, dashboard/log links, rollback procedures, concurrent change awareness, and workload recovery buffer time.

| Phase | Target state | Gate to next step |
| --- | --- | --- |
| Preparation | Inventory nodes/Pods/PDBs/storage; compute N-1; reserve nodes/quotas | All critical workloads have valid placement room and healthy PDBs/quorum |
| Baseline | Record desired/available, latency, error rate, backlogs, CPU/RAM, downstream health | No active incidents, no conflicting rollouts, SLOs green |
| Pre-scale capacity | Scale or add nodes per plan; confirm new nodes Ready and CNI/CSI healthy | Sufficient headroom and spread; new replicas ready |
| Cordon | Stop normal scheduling onto target node | Right node targeted; current workloads healthy |
| Sequential drain | Evict Pods via API; monitor PDBs, scheduler, and readiness | Each Pod wave replaced without breaching impact thresholds |
| Perform change | Patch, reboot, upgrade, or replace node via infrastructure tooling | Kubelet, runtime, networking, storage pass technical checks |
| Recover & verify | Node Ready, uncordon if applicable, verify apps end-to-end | SLOs met, Pods ready, no lingering volume/network errors |

Size **maintenance batches** by the tightest disruption budget among affected workloads, especially around quorum and anti-affinity. If a service tolerates losing only one replica, never drain two nodes hosting its replicas at once. Control-plane nodes or storage-quorum nodes may require dedicated schedules and ordering supported by those systems.

## 8. Checkpoint-Based Worker Node Maintenance Runbook

This runbook describes the flow for **one authorized worker node**. Commands use illustrative names like `worker-1`, `shop`, and `orders`; replace them with real cluster values. Operators need appropriate RBAC to read resources and run cordon/drain. Never execute node-mutating commands in live environments without verifying scope and maintenance windows.

### Step 1 — Preflight and Baseline Confirmation

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node worker-1
kubectl get pods -A --field-selector spec.nodeName=worker-1 -o wide
kubectl get pdb -A
kubectl -n shop get deployment,statefulset,hpa -o wide
kubectl -n shop get pods -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl top nodes
```

Confirm the node is not the sole host of critical components, PDBs have budget, enough Pods stay ready through expected evictions, scheduling headroom exists per requests/topology, and no node-bound local PVCs depend on it. Capture latency/error dashboards, queue depths, and downstream health before changes for comparison. If the node is `NotReady` or kubelet is unreachable, standard runbooks may not fit because Eviction API and Pod termination behave differently; switch to the node-failure workflow.

### Step 2 — Add Capacity If Needed and Cordon

If N-1 capacity is lacking, add nodes via the cluster management platform or reduce load per plan; wait until new nodes are `Ready`, required DaemonSets run, and Pods can schedule in matching zones. Then cordon:

```bash
kubectl cordon worker-1
kubectl get node worker-1
kubectl get pods -A --field-selector spec.nodeName=worker-1 -o wide
```

`cordon` does not evict existing Pods and can be reversed with `uncordon` before maintenance begins. The node normally displays `Ready,SchedulingDisabled`. Double-check the node name because hitting the wrong host impacts multiple namespaces simultaneously.

### Step 3 — Controlled Drain

Once authorized to proceed and ephemeral data policies are confirmed, start draining:

```bash
kubectl drain worker-1 --ignore-daemonsets --timeout=15m
```

This command intentionally **omits** `--delete-emptydir-data`, `--force`, `--disable-eviction`, and grace-period overrides. If blocked by `emptyDir` Pods, standalone Pods, PDBs, or unschedulable replacements, stop to investigate root causes and data/availability plans before re-running with approved exceptions. `--timeout=15m` bounds command wait time; it **does not guarantee** relocation finishes within 15 minutes.

During drain, monitor from an observation terminal:

```bash
kubectl get pods -A --field-selector spec.nodeName=worker-1 -o wide
kubectl -n shop get pods -o wide
kubectl -n shop get pdb -o wide
kubectl -n shop get deployment orders
kubectl -n shop get events --sort-by=.lastTimestamp
```

A stalled drain signals something needs investigation: PDB `disruptionsAllowed=0`, new Pods `Pending`, Pods unready on image pulls/volumes/startup, slow `SIGTERM` shutdown, or controller-less Pods. **Never treat adding force flags as a default fix.** Match every blocker against your pre-maintenance inventory.

### Step 4 — Execute Machine Maintenance and Verify Node Recovery

Once movable Pods have been handled per plan, perform OS, kubelet, runtime, or cloud node-pool operations. Patch/reboot mechanisms depend on the infrastructure provider, so no single OS command fits every cluster. If the node is **completely replaced**, verify the new node joined with proper config, labels, taints, networking, and storage; never `uncordon` an old node that was retired.

If the original node returns to service:

```bash
kubectl get node worker-1 -o wide
kubectl describe node worker-1
kubectl get pods -A --field-selector spec.nodeName=worker-1 -o wide
```

Verify `Ready=True`, no abnormal pressure, healthy CNI/CSI/DaemonSets, expected allocatable, compatible kubelet/runtime, and no recurring error events. Once the node meets criteria to accept new workloads:

```bash
kubectl uncordon worker-1
kubectl get node worker-1
```

`uncordon` does not recreate evicted Pods on the node or force Pods back onto it. The scheduler places Pods according to new demand and active rules. If rolling back before drain, `uncordon` alone usually suffices; once Pods were evicted, rolling back node state does not revert app state—monitor controllers and data.

### Step 5 — End-to-End Availability Verification

Verify ready/available Pods, HPA and node health, Service endpoints, user metrics, and data integrity:

```bash
kubectl -n shop rollout status deployment/orders --timeout=5m
kubectl -n shop get deploy,pods,hpa -o wide
kubectl -n shop get endpointslice
kubectl get nodes -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
```

`rollout status` reflects Deployment controller state, not live client test requests. Verify live application requests, p95/p99 latency, error rates, throughput, queue lag, DB connections, and—for StatefulSets—replication/quorum/leaders. Avoid declaring victory too early; compare against baseline over a long enough window for traffic and autoscaling to stabilize.

## 9. Practice Scenarios and Remediation

### 9.1. N-1 Short on CPU Even Though `kubectl top node` Looks Idle

An example cluster has 4 nodes with 14 usable CPU total, and workloads request 12 CPU. Losing one node drops usable CPU to 10.5, so the scheduler cannot fit everything. `kubectl top` may show only 5 CPU in live usage, yet the scheduler will not use point-in-time usage to discount committed Pod requests. Fix: add suitably typed/zoned nodes beforehand, or right-size requests via measurement and risk review, then re-verify Pod constraints. Never rely on `top` to approve an immediate drain.

### 9.2. Drain Halts at `Cannot evict pod as it would violate the pod's disruption budget`

Deployment `orders` has 6 replicas with PDB `minAvailable: 5`, yet one Pod was already unready—leaving 5 healthy and zero disruption budget. Inspect:

```bash
kubectl -n shop describe pdb orders-pdb
kubectl -n shop get pods -l app=orders -o wide
kubectl -n shop describe pod <unready-pod-name>
```

Resolve why the Pod is unready, resource shortages, or probe configs before continuing. If downtime must be accepted, explicitly decide impact limits and recovery plans rather than reflexively deleting the PDB. The PDB may be blocking drain **exactly as designed** to protect the declared availability budget.

### 9.3. StatefulSet Pod `Pending` with `volume node affinity conflict`

A database Pod previously used a Local PV on `worker-1`, and post-drain the scheduler finds no other node hosting that volume. HPA and adding regular nodes **do not migrate Local PV data**. Halt changes and inspect `PersistentVolume.spec.nodeAffinity`, PVCs, storage config, and database replication/restore options. For zone-bound network volumes, add nodes in the matching zone or redesign placement/replication per product capabilities. Never hand-edit PV `nodeAffinity` to trick the scheduler while data remains on the old node.

### 9.4. Added a Node Yet Pods Stay Pending Due to Anti-Affinity

An app requires each replica on a separate `kubernetes.io/hostname`, while only three nodes match labels/taints and four replicas are needed. The new node lacks matching labels/tolerations/topology, so Pods cannot schedule. Standardize node pools/labels, verify required rules and spread goals, and avoid casually stripping hard anti-affinity that protects fault tolerance.

### 9.5. Drain Finished Yet p99 Latency Spikes

Operators see replacement Pods all `Running`, yet caches are cold, long requests were severed mid-shutdown, or database pools are overwhelmed by fresh connections. Inspect readiness timing, app/ingress logs, termination grace, cache warm-up, downstream metrics, and **Ready** Pods rather than just `Running` phase. If SLOs cross abort thresholds, pause moving to the next node, restore capacity, and fix app behavior before proceeding.

## 10. Decision Checklist and Exit Criteria

| Pre-drain question | Condition that should be met |
| --- | --- |
| Right cluster, node, zone, and maintenance window? | Owner confirmed scope and monitoring/rollback channels |
| Do Pods on the node have controllers to recreate them? | Plans exist for standalone Pods, static Pods, and DaemonSets |
| Does N-1 capacity cover requests and constraints? | Verified across CPU, RAM, pods/IPs, volumes, and matching nodes/zones |
| Do PDBs have budget? | `disruptionsAllowed` and healthy replicas cover the planned batch |
| Can StatefulSets/DBs/queues tolerate losing a member? | Quorum, replication, volume mobility, and failover verified |
| Are any `emptyDir`, local PV, or `hostPath` Pods critical? | Required data backed up/migrated with clear recovery path |
| Do other rollouts/HPAs/Jobs compete for capacity? | Coordinated schedules, quotas, and surge headroom |
| Are metrics stable? | SLOs green with no higher-priority active incidents |

During maintenance, **stop advancing to the next node** if any of the following occur: latency/errors breach thresholds; ready replicas fall below requirement; a PDB stays at 0 with unknown cause; replacement Pods remain `Pending` unduly; volumes fail to attach; quorum/replication turns unhealthy; new nodes behave unstably; or foundational workloads like DNS, CNI/CSI, or ingress degrade. Capture events and metrics immediately, then remediate/roll back within the agreed scope.

### Self-Practice Exercises

1. Five worker nodes each provide 3 usable CPU, and workloads request 12 CPU total. Does sequential single-node drain meet N-1 for total CPU? Does that conclusion change if one Pod requires 3.5 CPU?
2. A 4-replica Deployment has PDB `minAvailable: 3`, and one Pod was unready before maintenance. Why could draining a node holding a healthy Pod get blocked?
3. A 3-member StatefulSet has one member on a node slated for replacement. What must you verify regarding quorum, leader, replication, and PVCs before draining?
4. Why does adding a new node with spare CPU/RAM still fail to resolve `FailedScheduling` caused by taints, anti-affinity, or PV zone affinity?
5. When `kubectl drain` pauses on a Pod with `emptyDir`, how do you distinguish disposable temp data from durable data before using any exception flags?
6. After `uncordon`, workloads do not return to the old node. Is this necessarily a bug? Which signals confirm service recovery?

**Expected outcome of safe maintenance:** adequate capacity and placement headroom for replacement Pods, respected PDBs and data semantics, full observation of both desired state and actually ready replicas at every step, and end-to-end verification proving services still meet SLOs. Maintenance finishes when **workloads serve stably**, not merely when the node returns to `Ready`.
