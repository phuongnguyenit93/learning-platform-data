# Maintaining Redundancy During Maintenance and Partial Cluster Outages

A service running multiple Pods can still go down if all replicas sit on a single node, if maintenance stops too many Pods simultaneously, or if remaining nodes lack resources to schedule replacements. Availability therefore depends simultaneously on healthy replica count, spread across failure domains, spare capacity, and how operational procedures are executed.

Kubernetes provides several mechanisms to help preserve service levels: Deployment replicas and rolling updates, topology spread, Pod anti-affinity, PodDisruptionBudgets (PDBs), the Eviction API, readiness, and autoscaling. Each mechanism addresses part of the problem. Operators must combine them so planned maintenance or a node/zone outage does not remove too many replicas at once.

## 1. Availability and Redundancy

Availability reflects a service's ability to keep satisfying requests over a period of time. For a multi-Pod application, existing Pod count does not equal serving Pod count. Observe `Ready` replicas, Service endpoints, request errors, and the capacity of remaining replicas.

**Redundancy** is maintaining multiple replicas or components capable of performing the same function. When one replica or failure domain fails, other replicas continue serving while the system recovers.

Example of a three-replica API:

| State | Existing Pods | Ready Pods | Meaning |
| --- | ---: | ---: | --- |
| Normal | 3 | 3 | All three replicas can receive traffic |
| One Pod under maintenance | 3 or 2 depending on timing | 2 | Two replicas remain to serve the service |
| One node fails unexpectedly | 2 or 3 depending on when the controller creates a replacement | 2 | Surviving nodes need enough capacity to keep serving |
| All three Pods on the failed node | 0 serving replicas | 0 | Multiple replicas exist, but no failure-domain redundancy |

Redundancy targets must derive from service goals. If an application needs at least two healthy replicas to carry load, the design must preserve those two replicas during both maintenance and partial infrastructure outages.

### Availability Is More Than Replica Count

A multi-replica design can still become unavailable if:

- Pods are co-located on the same node, rack, or zone.
- Remaining nodes lack CPU, memory, GPU, or network capacity for replacement Pods.
- Misconfigured readiness leaves failing Pods receiving traffic or removes healthy Pods by mistake.
- A shared dependency such as a database, DNS, storage, or load balancer becomes a single point of failure.
- PVCs are bound to a lost zone and cannot attach in surviving domains.
- A stateful application loses quorum or lacks an adequate failover workflow.

Therefore, availability must be evaluated across application, Pod, node, zone, storage, and dependency layers.

## 2. Distinguishing Planned Disruptions from Unexpected Outages

Kubernetes handles these two disruption categories differently.

| Disruption type | Examples | Related mechanisms | Controllable in advance? |
| --- | --- | --- | --- |
| Voluntary disruption | Node drain for upgrades, kernel patches, hardware maintenance; intentional evictions | Eviction API, PDB, maintenance procedures | Can be scheduled and bounded by Pod disruption count |
| Involuntary disruption | Node power loss, kernel panic, hardware failure, zone network outage | Node controller, workload controllers, scheduler, readiness, app recovery | Cannot be fully prevented; requires fault-tolerant design |
| Workload rollout | Updating a Deployment's image or Pod template | Deployment rolling update strategy | Configurable via `maxUnavailable`, `maxSurge`, and rollout monitoring |

PDBs primarily govern voluntary disruptions via the Eviction API. They do not prevent node or zone failures, do not protect against every direct deletion, and do not replace a Deployment's rolling update strategy.

When a node fails unexpectedly, healthy Pods may drop below the PDB's desired threshold. A PDB cannot prevent that outage; however, once the cluster has already lost a healthy Pod, the PDB can block further drains to avoid reducing redundancy any further.

## 3. PodDisruptionBudget Protects Availability During Evictions

A `PodDisruptionBudget` declares the minimum number or percentage of Pods that must remain healthy in a workload group during voluntary disruptions. PDBs are commonly used during node drains or when operational tools invoke the Eviction API.

PDBs have two main specification fields:

- `minAvailable`: minimum number or percentage of Pods that must remain healthy during a disruption.
- `maxUnavailable`: maximum number or percentage of Pods allowed to be unhealthy due to disruption relative to the workload's desired scale.

Usually only one of the two fields is specified. When percentages are used, Kubernetes rounds up when computing Pod counts. Test the math against actual replica counts; a seemingly small percentage can leave a low-replica workload allowing zero disruptions.

### Example: Keeping at Least Two of Three Replicas

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-pdb
  namespace: commerce
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders
```

This PDB selects Pods labeled `app: orders` in namespace `commerce`. When all three Pods are healthy, Kubernetes can allow one voluntary disruption at a time. Once one Pod is evicted and only two healthy Pods remain, `disruptionsAllowed` typically drops to 0; subsequent evictions are blocked until health recovers.

The same goal can be expressed with `maxUnavailable: 1` if the workload has three replicas and its controller exposes the proper desired scale. `minAvailable: 2` directly states the minimum replicas to keep, while `maxUnavailable` helps cap how many replicas may be disrupted.

### Reading PDB Status

PDB status exposes several important fields:

| Field | Meaning |
| --- | --- |
| `currentHealthy` | Number of Pods currently considered healthy by readiness conditions |
| `desiredHealthy` | Minimum healthy Pods required by the PDB |
| `disruptionsAllowed` | Number of Pods that can undergo voluntary disruption at the moment observed |
| `expectedPods` | Pod scale the PDB uses to calculate its budget |
| `disruptedPods` | Pods accepted for disruption and tracked while leaving |

Example inspection commands:

```bash
kubectl get pdb -n commerce
kubectl describe pdb orders-pdb -n commerce
```

If `disruptionsAllowed` is 0, eviction requests may be rejected or wait. Inspect `currentHealthy`, `desiredHealthy`, the selector, and Pod states to see why.

### Selectors Must Match the Exact Workload

PDBs select Pods using label selectors. If a selector fails to match application Pods, the PDB will not protect the workload as intended. If a selector matches too broadly, the PDB may group multiple applications into one budget and unexpectedly block maintenance.

With the `policy/v1` API, an empty selector `{}` selects all Pods in the namespace. Avoid empty selectors unless you explicitly intend to apply a single PDB across every Pod in the namespace.

### Handling Unhealthy Pods

PDBs provide `unhealthyPodEvictionPolicy` to control how unhealthy Pods are treated during eviction. The default `IfHealthyBudget` allows evicting an unhealthy Pod only when the current healthy budget already satisfies the PDB. `AlwaysAllow` permits evicting unhealthy Pods even when the budget is not satisfied, preventing drains from stalling on a Pod that is already unable to serve.

Example:

```yaml
spec:
  minAvailable: 2
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: orders
```

Only add this field to an existing PDB after verifying the policy fits the workload and your Kubernetes version supports it. `AlwaysAllow` does not make a Pod healthier; it allows removing or relocating an already unhealthy Pod during eviction.

## 4. What Are the Limits of a PDB?

A PDB is a budget for voluntary evictions, not an absolute availability guarantee.

- **Does not stop involuntary disruptions:** node failures, power outages, or kernel panics can still stop multiple Pods simultaneously.
- **Does not directly control rolling updates:** Deployments use `strategy.rollingUpdate.maxUnavailable` and `maxSurge` for rollouts; PDBs do not replace those fields.
- **Does not block every Pod deletion:** deleting Pods directly via the API or controller actions does not always go through the Eviction API and may bypass PDBs.
- **Does not guarantee serving capacity:** two Ready Pods can still overload if each only handles half the load.
- **Does not guarantee quorum or replication:** PDBs have no awareness of leader/follower roles or database sync status.
- **Does not create replacement Pods:** Deployments, StatefulSets, Jobs, and the scheduler maintain and place workloads.

Therefore, do not rely on PDBs as the sole mechanism protecting a service. Coordinate replicas, topology, spare capacity, readiness, rollout strategy, and application recovery mechanisms.

## 5. Cordoning and Draining Nodes During Maintenance

Two common operations for node maintenance are `cordon` and `drain`:

- **Cordon:** marks a Node as unschedulable. The scheduler will not place new Pods onto that node, while existing Pods continue running.
- **Drain:** requests eviction of eligible Pods on the node via the Eviction API, respecting PDBs and graceful termination periods. Workload controllers can create replacement Pods on other nodes if capacity exists. Nodes are normally cordoned during a drain.
- **Uncordon:** clears the unschedulable flag after maintenance so the node can accept new Pods again.

Basic workflow example:

```bash
# Prevent the scheduler from placing new Pods on the node
kubectl cordon worker-03

# Evict regular workloads, ignoring DaemonSet-managed Pods
kubectl drain worker-03 --ignore-daemonsets

# After maintenance and verifying node health
kubectl uncordon worker-03
```

`drain` may pause or wait if a PDB blocks eviction. Treat that as a signal to review health and budgets, not as a reason to delete the PDB automatically. DaemonSet-managed Pods are not normally removed by drain; `--ignore-daemonsets` lets drain proceed while the DaemonSet continues maintaining its Pod on the node.

If a Pod uses `emptyDir`, drain may refuse to continue unless the operator explicitly permits deleting ephemeral data via `--delete-emptydir-data`. Use that flag only after confirming data in `emptyDir` is safe to lose. Pods using local PersistentVolumes may not run on another node because PVs are tied to that node; inspect storage topology before maintenance.

### Why Can a Drain Be Blocked?

- The PDB has no `disruptionsAllowed` remaining.
- Unmanaged Pods exist that drain refuses to delete by default.
- Pods use `emptyDir` without confirmation to delete temporary data.
- Pods have volumes or local storage that cannot attach to another node.
- Pod termination takes too long because the application has not completed graceful shutdown.
- Other nodes lack resources or fail affinity, taint, or topology rules for replacement Pods.

When a drain is blocked, inspect the specific Pods, PDBs, volumes, and remaining node capacity. Never add `--force`, `--disable-eviction`, or delete a PDB just to finish the command without understanding the impact on workloads and data.

## 6. Combining PDBs with Deployment Rolling Updates

When updating an image or Pod template, a Deployment replaces Pods according to its rolling update strategy. Two key fields:

- `maxUnavailable`: maximum count or percentage of replicas allowed to be unavailable during a rollout.
- `maxSurge`: maximum count or percentage of Pods allowed above desired replicas during a rollout.

Example of a four-replica Deployment allowing at most one unavailable Pod and surging up to one extra Pod:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: commerce
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: api
          image: example.com/commerce/orders:2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
```

Readiness decides when a new Pod is eligible to receive traffic. The Deployment waits for new Pods to become Ready during rollout progression before replacing additional old replicas, within configured strategy bounds.

PDBs protect voluntary evictions like drains; a Deployment's `maxUnavailable` controls rollouts driven by the Deployment controller. If node maintenance and a rollout overlap, account for the combined number of Pods that could become unavailable from both activities. Avoid running multiple replica-reducing workflows concurrently without coordination.

## 7. Distributing Pods Across Failure Domains

A PDB only limits how many Pods can be disrupted; it does not ensure Pods sit on independent nodes or zones. To tolerate node or zone failures, spread replicas across failure domains.

Common domains:

| Domain | Common topology label | Outage mitigated |
| --- | --- | --- |
| Node | `kubernetes.io/hostname` | A single physical host or VM failure |
| Zone | `topology.kubernetes.io/zone` | Power or network outage in an availability zone |
| Region | `topology.kubernetes.io/region` | Broad regional outage |
| Rack or power domain | Custom infrastructure label | Switch, power, or rack failure |

### Topology Spread Constraints

`topologySpreadConstraints` guides the scheduler to balance Pod counts across domains. The example below requires three replicas to balance across zones and prefer balancing across hostnames:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: orders
    - maxSkew: 1
      topologyKey: kubernetes.io/hostname
      whenUnsatisfiable: ScheduleAnyway
      labelSelector:
        matchLabels:
          app: orders
```

The first constraint caps the Pod count difference between eligible zones at one; if unmet, the scheduler does not place the new Pod. The second prefers node-level spread while allowing scheduler flexibility when options are constrained. Selectors must match labels in the Pod template.

In multi-zone clusters, a zone may temporarily have no eligible nodes. The `minDomains` field in topology spread can specify a minimum expected domain count; if fewer eligible domains exist, the scheduler uses a global minimum of 0 when calculating skew. That can tighten a `DoNotSchedule` constraint during a zone outage and leave replacement Pods Pending. Set `minDomains` only after weighing expected behavior during a domain outage; it acts as part of recovery policy, not just routine balancing.

### Pod Anti-Affinity

Pod anti-affinity prevents Pods in the same group from running on the same hostname or zone. `requiredDuringSchedulingIgnoredDuringExecution` is a hard constraint; `preferredDuringSchedulingIgnoredDuringExecution` is a soft preference.

Hard anti-affinity by hostname ensures each node runs at most one matching Pod, yet if fewer available nodes than replicas exist, remaining Pods stay Pending. Topology spread is generally more flexible for balancing many replicas across domains.

### PDBs and Topology Solve Different Problems

| Mechanism | What it protects | What it does not guarantee |
| --- | --- | --- |
| PDB | Limits voluntary Pod evictions | Does not spread Pods across nodes/zones or prevent node failures |
| Topology spread | Spreads new Pods across topology domains | Does not limit how many Pods are drained at once |
| Pod anti-affinity | Avoids co-locating matching Pods in the same domain | Does not automatically guarantee capacity or healthy replicas |
| Deployment strategy | Bounds unavailable/surge Pods during rollouts | Does not replace a PDB during node drains |

## 8. Spare Resource Capacity: Will Replacement Pods Have Room to Run?

After a node is drained or fails, Pods must schedule onto other nodes. If the cluster lacks available CPU, memory, GPUs, IPs, or compatible volumes, Pods stay `Pending` even though the controller created replacements.

Spare capacity should be calculated using **resource requests** because the scheduler uses requests to decide whether a Pod fits on a node. Looking only at current CPU utilization or total physical hardware can mislead, as requests reserve capacity for other workloads.

### The N+1 Model

For a group requiring N nodes to carry workloads, an N+1 design reserves capacity equivalent to one node so workloads can still schedule when one node is under maintenance or fails. In large clusters, reserve capacity can be calculated by percentage or per node pool/zone.

Example:

- Three nodes, each with 8 vCPU and 32 GiB RAM.
- Workloads currently request 12 vCPU and 48 GiB RAM total.
- To survive losing one node, the remaining two nodes must have enough allocatable capacity for the workloads plus system daemons after the node is lost. This example illustrates aggregate capacity; you still must subtract system reservations and check per-node fit for individual Pods.

Never look solely at cluster totals. Each Pod must fit on an individual node while satisfying node affinity, taints/tolerations, topology, GPU, and volume constraints. Total free CPU might look sufficient even when no single node can satisfy one large Pod's requests.

### Autoscaling Does Not Replace Capacity Planning

HPA can increase replica counts when metrics rise, yet new Pods need nodes with room to run. Cluster Autoscaler or node provisioning can add nodes, but provisioning takes time and depends on quotas, IP limits, node pools, cloud capacity, and topology.

During a zone outage, an autoscaler only helps if node pools exist in surviving zones and quota remains. Do not base immediate recovery capacity entirely on an autoscaler creating nodes after a failure happens.

### System Resources Must Also Be Reserved

New or surviving nodes must retain room for DaemonSets, CNI, logging agents, monitoring agents, and system components. When calculating N+1, subtract kube/system reservations and background workloads from allocatable capacity. Not all physical CPU and memory can go to application Pods.

## 9. When a Node or Zone Goes Down

### Losing a Node

When a node stops sending heartbeats, the control plane updates Node status per cluster timeouts and policies. Pods on that node may become unready, and Services stop selecting non-Ready endpoints. Deployments/StatefulSets can create replacement Pods, though new Pods rely on the scheduler finding suitable nodes and volumes.

If surviving Pods stay healthy and have enough capacity, the service can continue serving while new replicas spin up. PDBs do not prevent node failures, yet once healthy Pods drop, PDBs can block draining additional nodes.

### Losing a Zone

If three replicas are evenly spread across three zones, losing one zone removes one replica. The remaining two replicas must have enough capacity to handle traffic. Replacement Pods can schedule into surviving zones if topology policies, resources, and volumes allow.

If using `DoNotSchedule` with strict topology spread, the scheduler may keep new Pods Pending when the configured skew cannot be maintained. This is a trade-off between enforcing placement rules and placing Pods in surviving domains. Select policies to match recovery goals and test behavior when a zone drops out of the available node pool.

### Do Not Confuse Pod Recovery with Application Failover

Kubernetes can recreate Pods and re-mount volumes, but does not independently decide which database replica becomes leader or whether quorum holds. Stateful applications require replication, election, fencing, and data recovery procedures. With zone-bound volumes, a Pod cannot run in another zone unless the storage backend supports migration or replication.

## 10. Quorum and Stateful Applications

Some distributed systems require quorum to accept writes or elect a leader. For example, a three-member cluster may need a majority of two active members to keep making decisions. If two members reside in the same zone, losing that zone breaks quorum even if the Kubernetes cluster has nodes elsewhere.

Design must coordinate:

- Distributing database members across independent failure domains.
- Provisioning separate PVCs per member and verifying volume topology.
- Ensuring the storage backend can recover or holds adequate data replicas.
- Using PDBs to limit voluntary evictions during maintenance.
- Evaluating quorum and replication lag at the database layer.
- Never force-detaching volumes or running two writers simultaneously while an old node may still be alive.
- Rehearsing node/zone losses and data recovery per runbook.

PDBs help prevent draining multiple database members at once, yet understand nothing about sync state or leader roles. Choose PDB thresholds alongside application quorum and failover policies.

## 11. Readiness and Graceful Termination During Maintenance

When a Pod is evicted, kubelet and the control plane coordinate an orderly exit from traffic paths. Readiness probes mark the Pod unready; EndpointSlices update endpoints; and the application handles `SIGTERM`, closes listeners, and finishes in-flight requests within `terminationGracePeriodSeconds`.

A clean shutdown flow typically follows:

1. The application enters draining state and fails readiness checks.
2. EndpointSlices and the dataplane have time to update and stop picking the Pod for new connections.
3. The application stops accepting new requests while finishing in-flight requests.
4. Upon receiving `SIGTERM`, the application flushes data, closes connections, and exits within the grace period.
5. If the deadline expires, kubelet forcibly terminates the process.

PDBs allow or reject evictions; they do not guarantee an application handles shutdown cleanly. Verify `preStop` hooks, readiness, long-running request durations, and `terminationGracePeriodSeconds` before performing bulk drains.

## 12. Planning Safe Maintenance

Node maintenance should proceed sequentially, verifying health after each step before moving to the next node.

### Before Maintenance

- Verify desired replicas, Ready Pod counts, and Service endpoints.
- Check PDBs, selectors, `currentHealthy`, `desiredHealthy`, and `disruptionsAllowed`.
- Confirm critical workloads are spread across different nodes and zones.
- Check allocatable capacity on remaining nodes, including DaemonSets and background workloads.
- Check HPA, Cluster Autoscaler, quotas, and spare node pools.
- Check PVCs/PVs, volume topology, local storage, and attachment status.
- Confirm no active incidents or concurrent rollouts are reducing healthy replicas.
- Announce the maintenance window and prepare abort or rollback steps.

### During Maintenance

1. Cordon a node to prevent new Pods from scheduling onto it.
2. Drain the node via the Eviction API, monitoring PDBs and eviction progress.
3. Wait for replacement Pods to schedule, mount volumes, and become Ready.
4. Verify Service endpoints and error/latency metrics return to normal.
5. Perform the node upgrade or repair.
6. Verify Node Ready, CNI, CSI, DaemonSets, and system Pods after the node restarts.
7. Uncordon the node and confirm cluster stability before maintaining the next node.

### After Maintenance

- Verify Ready replicas and PDB `disruptionsAllowed` have recovered.
- Verify Pods are distributed back across intended topology domains.
- Confirm volumes attach/mount cleanly and stateful applications are synced.
- Review availability, error rates, latency, and events across the maintenance window.
- Record drain duration, recovery duration, any issues encountered, and runbook updates needed.

Never drain multiple nodes at once merely because each individual node appears minor. Calculate combined effects on healthy Pods, quorum, and capacity before permitting parallel maintenance.

## 13. Diagnosing Blocked PDBs or Maintenance

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `kubectl drain` reports eviction blocked by PDB | `disruptionsAllowed` is 0 or selector/healthy counts differ from expectations | `kubectl describe pdb`; check Ready Pods and selector |
| PDB does not protect the workload | Selector does not match Pods or PDB is in the wrong namespace | Compare Pod labels, PDB selector, and namespace |
| Drain completes but replacement Pod is Pending | Insufficient CPU/memory, node affinity, taint, topology, or GPU mismatch | `kubectl describe pod`; inspect node allocatable and events |
| Replacement Pod cannot mount PVC | Volume still attached to old node, topology conflict, or CSI error | Inspect PVC/PV, VolumeAttachment, and CSI events |
| Zone is lost and new Pods fail to place | Hard topology spread, anti-affinity, or zone-bound storage | Check constraints, zone labels, PV node affinity, and node pools |
| PDB shows `disruptionsAllowed` > 0 yet drain stalls | Another Pod is blocked by local storage, unmanaged Pod, DaemonSet, or slow termination | Read drain output and run `kubectl describe pod` |
| PDB always shows `disruptionsAllowed: 0` despite healthy workload | `minAvailable` too high, `maxUnavailable` too low, wrong selector, or unexpected replica scale | Inspect PDB spec/status and workload scale |
| Service loses traffic while Pods stay Running | Pods are not Ready or readiness probes fail | Check Pod conditions, probe events, and EndpointSlice |

Observation commands:

```bash
# View nodes and Pods by node
kubectl get nodes
kubectl get pods -A -o wide

# Check PDBs and disruption budgets
kubectl get pdb -A
kubectl describe pdb <pdb-name> -n <namespace>

# Check Deployments and rollout progress
kubectl get deployments,replicasets -n <namespace>
kubectl rollout status deployment/<deployment-name> -n <namespace>

# Inspect Pending/NotReady Pods
kubectl describe pod <pod-name> -n <namespace>

# Inspect Service endpoints
kubectl get endpointslices -n <namespace>

# Inspect storage
kubectl get pvc,pv -A
kubectl get volumeattachments.storage.k8s.io

# Inspect node resources
kubectl describe node <node-name>
kubectl top nodes
kubectl top pods -A
```

`kubectl top` requires metrics-server or an equivalent metrics source. `VolumeAttachment` objects appear only when the CSI driver uses the attach mechanism. When reading a PDB, verify both Ready Pods and workload scale; looking only at `disruptionsAllowed` without understanding the selector can lead to bad maintenance decisions.

## 14. Common Misconceptions

- **Having three replicas means surviving a node loss:** false if all three Pods sit on the same node or remaining nodes lack resources.
- **PDBs prevent any Pod from being lost:** false. PDBs primarily control voluntary evictions via the Eviction API and do not prevent node or zone failures.
- **PDBs control Deployment rolling updates:** false. Deployments use `maxUnavailable` and `maxSurge` for rollouts.
- **Drain only marks a node unschedulable:** false. Cordon stops new Pods; drain also requests eviction of regular running Pods.
- **A PDB with `disruptionsAllowed: 1` always allows draining a node:** false. The budget applies to Pods selected by that PDB; a node can host multiple workloads and other constraints may still block drain.
- **The autoscaler will always create replacement nodes immediately:** false. Node provisioning has latency and depends on quotas, capacity, IPs, node pools, and topology.
- **Readiness probes ensure in-flight requests finish during drain:** false. Readiness mainly governs endpoints for new connections; applications still need graceful shutdown and connection draining.
- **An existing PVC means a Pod can run in any zone:** false. Volumes may be bound to a specific zone or node.
- **PDBs guarantee database quorum:** false. PDBs have no knowledge of replication lag, leaders, or application quorum.
- **You can just delete the PDB when a drain is blocked:** doing so removes disruption limits and can stop too many replicas at once; restore health or follow an evaluated alternative plan instead.

## Self-Check

**Scenario 1:** A Deployment has three replicas and a PDB with `minAvailable: 2`. When all three Pods are Ready, how many voluntary disruptions are allowed? After one Pod is evicted, how does the budget status change?

**Scenario 2:** A node hosts two Pods belonging to the same application, and the PDB allows one disruption. Why can draining that node still be blocked?

**Scenario 3:** A cluster has three zones, one replica per zone. One zone goes completely down. Does the PDB stop the remaining two Pods from being affected? Which mechanisms keep the service running?

**Scenario 4:** A Deployment uses `maxUnavailable: 1` and a PDB uses `minAvailable: 3` for four replicas. What operations do these two settings govern, and should they be treated as one combined budget?

**Scenario 5:** `kubectl drain` is blocked by a PDB showing `disruptionsAllowed: 0`. List the checks to perform before modifying the PDB.

**Scenario 6:** After losing a node, a replacement Pod remains Pending even though the cluster has plenty of aggregate CPU. What causes could prevent the scheduler from placing the Pod?

Suggested answers:

1. When all three Pods are healthy and `minAvailable: 2`, the budget typically allows one voluntary disruption. Once one Pod is evicted and only two healthy Pods remain, `disruptionsAllowed` drops to 0 until healthy Pod count increases again.
2. Draining the node requests eviction for both Pods. The PDB allows only one Pod in the group to be disrupted; eviction of the second Pod is blocked until the budget recovers.
3. PDBs do not prevent zone failures because those are involuntary disruptions. Topology spread/anti-affinity, replicas in other zones, reserve capacity, readiness, and application replication/failover keep the service running.
4. A Deployment's `maxUnavailable` governs rollouts executed by the Deployment controller; a PDB governs voluntary evictions. They are two separate mechanisms and do not merge into a single shared budget.
5. Check the PDB selector, `currentHealthy`, `desiredHealthy`, Ready Pods, replica count, active incidents, ongoing rollouts, topology, and recovery capability. Only then decide whether to wait, restore replicas, or adjust the maintenance plan.
6. Placement can be blocked by per-node CPU/memory requests, node affinity, taints/tolerations, topology spread, anti-affinity, GPU/extended resources, PV topology, or Pod IP exhaustion.

Maintaining redundancy requires three things simultaneously: bounding planned disruptions via PDBs and drain procedures, distributing replicas across failure domains, and keeping sufficient capacity so workloads continue running when part of the cluster disappears. PDBs protect budgets during maintenance; topology and capacity absorb infrastructure faults; and readiness, graceful shutdown, and application recovery keep serving flows stable.
