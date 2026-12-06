# Verifying Cluster Capacity Remains Sufficient for Creating Replacement Replicas

## 1. Self-Healing Only Succeeds When the Cluster Can Run New Replicas

Kubernetes maintains workloads using control loops. When a Pod belonging to a Deployment is lost, the ReplicaSet detects that the current Pod count is lower than the desired replica count and creates a replacement Pod. A StatefulSet also maintains Pods by ordinal and stable identity. The kubelet can restart containers inside a Pod when the restart policy permits.

However, the controller creating a Pod object does not mean that Pod can actually run. The new Pod still has to be assigned to a node by the scheduler, the kubelet must prepare the container, network, and volumes, and then the application must start and become Ready. If the cluster no longer has suitable capacity, the replacement Pod sits in `Pending` with a `FailedScheduling` event.

Therefore, evaluating self-healing requires answering two separate questions:

- **Did the controller create and maintain enough desired replicas?** Check the Deployment, ReplicaSet, StatefulSet, and Pod count.
- **Can the cluster place the new replicas onto suitable nodes?** Check remaining allocatable resources, node health, scheduling constraints, storage, quotas, and scaling capability.

A replacement Pod only restores serving capacity once it is scheduled, containers are running, and the Pod becomes Ready. Looking only at the replica count in the manifest or the existence of a Pod object is not enough.

## 2. How Does the Self-Healing Control Loop Work?

For a Deployment, the basic flow proceeds as follows:

1. The operator declares the desired replica count, such as `replicas: 3`.
2. The Deployment controller creates or updates a ReplicaSet to maintain Pods from the Pod template.
3. If a Pod is deleted or no longer exists, the ReplicaSet detects the Pod count is below desired and creates a new Pod.
4. The scheduler finds a node meeting the Pod's constraints.
5. The kubelet on the selected node creates the sandbox, configures networking, mounts volumes, pulls images, and starts containers.
6. Once the readiness probe succeeds, the Pod becomes Ready and can receive traffic via the Service.

Diagram:

```mermaid
flowchart TD
    D[Deployment: desired replicas = 3] --> RS[ReplicaSet monitors Pod count]
    RS -->|Detects one missing replica| NEW[Create replacement Pod]
    NEW --> S[Scheduler filters and selects node]
    S -->|Eligible node found| K[Kubelet prepares Pod]
    S -->|No eligible node found| P[Pod Pending / FailedScheduling]
    K --> C[Container starts]
    C --> R[Readiness succeeds]
    R --> READY[Pod Ready, receives traffic]
    P -->|Capacity added or constraint fixed| S
```

Controllers maintain desired state, while the scheduler decides placement. The two components solve two different halves of self-healing.

Not every Pod is automatically recreated:

- Pods managed by Deployment/ReplicaSet are typically replaced to maintain the replica count.
- Pods managed by StatefulSet are recreated with their corresponding ordinal and identity.
- Job/CronJob creates Pods according to the Job's execution policy and retry limits.
- Standalone Pods created directly without a managing controller are generally not automatically recreated after deletion.

Also distinguish **container restart** from **Pod replacement**. When a container inside the same Pod fails, the kubelet can restart the container per `restartPolicy`; the Pod UID and Pod IP usually stay intact. When a Pod is deleted and the controller creates a new Pod, the object gets a new UID and may get a new Pod IP.

## 3. Cluster Capacity Has Multiple Layers

Do not evaluate replacement ability using total cluster-wide CPU and RAM. The scheduler needs a specific node that simultaneously satisfies every requirement of the Pod.

Capacity can be broken down into layers:

| Layer | Question to Verify | Example Lack-of-Capacity Signals |
|---|---|---|
| Node resources | Does a node have enough unallocated allocatable resources left? | `Insufficient cpu`, `Insufficient memory` |
| Pod count | Does the node have Pod slots left to accept another Pod? | `Too many pods` |
| Special resources | Are suitable GPUs, huge pages, or extended resources available? | `Insufficient nvidia.com/gpu` |
| Node health | Is the node Ready and eligible to receive workloads? | `NotReady`, `DiskPressure`, `MemoryPressure`, taints |
| Scheduling constraints | Does any node satisfy selectors, affinity, taints, and topology? | `didn't match Pod's node affinity/selector`, `untolerated taint` |
| Storage | Can the volume be attached in that node/zone? | Volume node affinity conflict, unbound PVC |
| Namespace policies | Do quotas and admission allow creating the Pod/resources? | `FailedCreate`, quota exceeded |
| Cluster scaling | Is there a matching node group to add capacity? | Autoscaler cannot find a feasible node group |

For example, a cluster has 16 total allocatable CPUs left, yet all free CPUs reside on nodes in another zone while the Pod must run in `zone-a`. For that Pod, usable capacity is zero even though the cluster still shows spare CPU overall.

## 4. Requests and Allocatable: How Does the Scheduler Calculate Room?

The scheduler relies on Pod `requests` and node `allocatable`. It does not just look at current CPU or memory usage.

- `capacity` is the total resources advertised by the node.
- `allocatable` is the portion of node resources available for Pods after subtracting reservations for the OS and kubelet.
- `requests` is the amount of resources a Pod asks the scheduler to reserve when placing the Pod.
- `limits` cap runtime consumption; they are not the quantity the scheduler uses to calculate room in place of requests.

For example, a node has 8 CPU capacity, with 7.5 CPU allocatable. Running Pods have already been allocated 6.5 CPU requests in total. A replacement Pod requesting 2 CPU will find no room on that node according to the scheduler, even if actual CPU usage at that moment is only 35%.

For memory, missing or tight requests matter just as much. A node might not be using much RAM at measurement time while having nearly all allocatable memory reserved by existing Pods. A new Pod can still be rejected with `Insufficient memory`.

Pod example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payments-worker
  namespace: production
spec:
  containers:
    - name: worker
      image: example/payments-worker:2.1.0
      resources:
        requests:
          cpu: "1500m"
          memory: "2Gi"
          ephemeral-storage: "1Gi"
        limits:
          cpu: "2"
          memory: "3Gi"
```

The scheduler needs a node with enough remaining CPU, memory, and ephemeral storage for the computed requests. For real Pods, Kubernetes also accounts for init container request rules, restartable init sidecars, and `PodOverhead` if present. Do not simply sum application container requests while ignoring these components.

Inspection commands:

```bash
# View total allocatable and allocated resources on a node
kubectl describe node <node-name>

# View current usage from metrics
kubectl top nodes

# View requests and limits in the Pod template
kubectl get deployment payments-worker -n production -o yaml

# View Pods assigned to a specific node
kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> \
  -o wide
```

In `kubectl describe node`, the `Allocated resources` section shows granted requests/limits versus allocatable. `kubectl top` helps inspect runtime pressure, but does not replace scheduling math. Low usage does not mean the scheduler has room.

### Easily Overlooked Resources

- **Pod count:** nodes have a max Pod limit; running out of slots triggers `Too many pods` even with free CPU/RAM.
- **Ephemeral storage:** logs, writable layers, and `emptyDir` can consume temporary disk space.
- **Extended resources:** GPUs, FPGAs, or devices advertised by device plugins.
- **Huge pages:** Pods requesting specific huge page sizes and amounts.
- **Pod overhead:** RuntimeClass may add resource overhead to Pod needs.
- **Init containers:** init container resource requests affect the Pod's effective request calculation.
- **DaemonSets:** system Pods running on every node also consume resources and Pod slots; include them in capacity planning.

## 5. Failed or Unready Nodes Can Reduce Capacity by More Than One Pod

When a node loses connectivity or transitions to `NotReady`, many Pods on that node can be impacted simultaneously. Self-healing controllers can create replacement Pods, yet the scheduler can only place them on remaining eligible nodes.

Node conditions to watch:

| Node Condition | Operational Meaning |
|---|---|
| `Ready=False` or `Unknown` | Node is not ready or control plane cannot confirm status |
| `MemoryPressure=True` | Node is under memory pressure |
| `DiskPressure=True` | Node is under disk space or inode pressure |
| `PIDPressure=True` | Node is approaching its process ID limit |
| `NetworkUnavailable=True` | Node networking is not ready per reported status |

Kubernetes can automatically add corresponding taints, such as `node.kubernetes.io/not-ready`, `node.kubernetes.io/unreachable`, `node.kubernetes.io/memory-pressure`, or `node.kubernetes.io/disk-pressure`. Pods without matching tolerations can be excluded from or evicted from that node depending on the effect and applied policy.

Inspection commands:

```bash
# View status of all nodes
kubectl get nodes -o wide

# View conditions, taints, and resources of a node
kubectl describe node <node-name>

# View taints across nodes
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,TAINTS:.spec.taints
```

If a node fails, usable cluster capacity drops by at least that node's capacity. If multiple nodes in one zone fail together, zone-constrained workloads may have nowhere left to run even if the cluster still has nodes in other zones.

Never remove health taints or add broad tolerations just to force a Pod to schedule. Those taints may be protecting workloads from running on unhealthy nodes.

## 6. Constraints Can Make a Node with Free Resources Unusable

A Pod must satisfy all mandatory conditions for the scheduler to select a node. A node with plenty of CPU/RAM can still be disqualified by labels, taints, topology, or relationships with other Pods.

### nodeSelector and Node Affinity

`nodeSelector` and `requiredDuringSchedulingIgnoredDuringExecution` are hard requirements. If a Pod requires `workload-pool=critical` and no node carries that label, the Pod stays Pending.

```yaml
spec:
  nodeSelector:
    workload-pool: critical
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: kubernetes.io/arch
                operator: In
                values:
                  - amd64
```

`preferredDuringSchedulingIgnoredDuringExecution` is only a scoring preference. If no node matches the soft preference, the scheduler can still choose another node as long as all hard constraints are met.

### Taints and Tolerations

The taint `dedicated=database:NoSchedule` prevents Pods without a matching toleration from being scheduled onto that node. A toleration permits the Pod to be considered for the node, without forcing the scheduler to pick that node.

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: database
      effect: NoSchedule
```

To place Pods onto a dedicated database pool, combine tolerations with node labels and nodeSelector/affinity. Adding a toleration alone does not guarantee sufficient CPU, memory, or compatible volumes.

### Pod Affinity, Anti-Affinity, and Topology Spread

These rules can restrict replica placement:

- Mandatory `podAntiAffinity` can require replicas to separate by hostname or zone.
- `topologySpreadConstraints` with `whenUnsatisfiable: DoNotSchedule` can hold Pods Pending if adding a replica would exceed `maxSkew`.
- Missing topology labels on nodes or unavailable failure domains can prevent the scheduler from finding valid placement.

Example anti-affinity requiring `api` Pods on distinct hostnames:

```yaml
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: api
          topologyKey: kubernetes.io/hostname
```

If there are four replicas across only three eligible hostnames, the fourth replica can stay Pending. That is a direct consequence of the dispersion policy, not a broken scheduler.

## 7. Storage Can Restrict Where Replacement Replicas Run

Replacement Pods may reference existing PVCs. With zonal block storage, a PV has node affinity and can only attach to a specific subset of nodes. If the node/zone holding the volume fails, a new Pod may be unable to run in another zone.

Cases to check:

- PVC is not `Bound` or is waiting on `WaitForFirstConsumer`.
- PV has `nodeAffinity` restricting topology.
- CSI driver cannot attach the volume to the new node.
- Access mode or backend does not support simultaneous attachment as expected by the workload.
- Volume is still attached to the old node and has not safely detached yet.
- StatefulSet must preserve ordinals and corresponding claims, so the new Pod still needs that exact replica's volume.

Inspection commands:

```bash
# View PVCs and binding state
kubectl get pvc -n production

# View PVC details
kubectl describe pvc <claim-name> -n production

# View PVs and node affinity
kubectl get pv
kubectl describe pv <pv-name>

# View StorageClasses and binding modes
kubectl get storageclass
```

`WaitForFirstConsumer` coordinates scheduling with provisioning to pick the right topology when a volume is newly created. It does not move an existing volume from one zone to another. Cross-zone replication, backup/restore, or multi-zone storage plans are needed if the application requires cross-zone resilience.

## 8. Quotas and Admission Can Block Pod Creation Before Scheduling

A namespace ResourceQuota can cap total requests, limits, Pod counts, or PVC counts. A LimitRange can enforce defaults and resource boundaries per container/Pod.

When quotas are exceeded, the API server can reject Pod creation with admission/quota errors. This differs from a Pod being created yet failing to find a node in the scheduler.

Distinction:

| Situation | Typical Symptom | Component to Inspect |
|---|---|---|
| API cannot create Pod | ReplicaSet shows `FailedCreate` event, quota exceeded, or admission denied | ResourceQuota, LimitRange, admission webhooks, RBAC permissions |
| Pod created but lacks a node | Pod `Pending`, `PodScheduled=False`, event `FailedScheduling` | Scheduler, node capacity, and constraints |
| Pod has a node but does not start | `ContainerCreating`, `ImagePullBackOff`, `FailedMount` | Kubelet, runtime, registry, CNI, CSI |
| Container runs but does not serve | Pod `Running` yet `Ready=False` | Startup/readiness probes and application |

Check quotas:

```bash
# View quotas in namespace
kubectl get resourcequota -n production
kubectl describe resourcequota -n production

# View LimitRange
kubectl get limitrange -n production
kubectl describe limitrange -n production

# View ReplicaSet events if Pod objects are missing
kubectl describe rs <replicaset-name> -n production
```

Distinguish node-level capacity from namespace-level quotas. A cluster can have spare physical capacity while a namespace is out of quota; conversely, quota can remain while no node satisfies scheduling rules.

## 9. Priority, Preemption, and Cluster Autoscaler

### Priority and Preemption

Pods with a higher `PriorityClass` can be considered for preemption by the scheduler: evicting lower-priority Pods on a node to free resources for the higher-priority Pod.

Preemption can help when the blocker is reclaimable resources, but cannot solve every constraint:

- A node lacks required labels.
- The Pod lacks tolerations for taints.
- Volume topology is incompatible with the node.
- Pod anti-affinity or topology spread still cannot be satisfied.
- No suitable victims exist or preemption fails to free enough resources.

Preemption also degrades availability for evicted workloads. Assign priorities according to service criticality and evaluate blast radius rather than putting every workload at maximum priority.

### Cluster Autoscaler

Cluster Autoscaler can add nodes when it detects Pending Pods that a new node in an existing node group would enable to schedule. It relies on simulating scheduling conditions and node group bounds.

Autoscaler may fail to scale up if:

- No node group satisfies selectors, affinity, taints, resources, or storage topology.
- The node group has hit `maxSize`.
- The cloud provider is out of quota or capacity for the required machine type.
- The Pod is blocked by quotas/admission or scheduling gates.
- A new node still would not satisfy anti-affinity/topology constraints.
- Autoscaler configuration does not watch the relevant node group.

When checking the autoscaler, correlate Pod events with autoscaler logs/events. Adding more nodes will not fix bad labels, wrong-zone PVCs, or exhausted namespace quotas.

## 10. Spare Capacity: Designing to Survive Node Loss

For fast self-healing, capacity must be sized for expected failure scenarios, not only normal load.

Approaches include:

- **N+1:** maintain enough capacity so that if one node is lost, essential workloads can still be rescheduled.
- **Zone dispersion:** avoid placing all replicas in a single zone; use topology spread or anti-affinity aligned with availability targets.
- **Headroom:** reserve unallocated CPU, memory, Pod slots, and special resources to absorb replacement Pods or traffic spikes.
- **Dedicated node pools:** ensure workloads needing GPUs, memory-optimized instances, or special runtimes have matching nodes available.
- **Autoscaling limits:** configure node group min/max sizes and cloud quotas to accommodate recovery scenarios.
- **Storage HA:** StatefulSet data needs replication or a backend supporting proper recovery; single-zone volumes can become a bottleneck.
- **Namespace capacity:** size quotas to allow spare replicas, rollout surge, and emergency workloads.

For example, suppose a cluster has three nodes, each with 4 allocatable CPUs. If primary workloads request 10 CPUs total, the system runs normally across three nodes, yet loses the ability to schedule all replicas if one node fails. Spare capacity must be calculated after subtracting one node's capacity, DaemonSets, and platform workloads.

With RollingUpdate, `maxSurge` temporarily raises Pod counts during rollouts. Capacity plans must account for both replacement replicas and surge Pods, or rollouts can stall even when steady-state capacity is sufficient.

## 11. Verification Workflow When a Replacement Pod Is Pending

When a Pod is lost and its replacement fails to become Ready, follow this sequence:

1. **Identify the managing controller.** Check Deployment/ReplicaSet/StatefulSet, desired replicas, and existing Pod count.
2. **Confirm whether a new Pod object was created.** If not, check ReplicaSet events, ResourceQuota, admission webhooks, and controllers.
3. **Check whether the Pod has been scheduled.** Inspect `spec.nodeName`, `PodScheduled` condition, and `FailedScheduling` events.
4. **Read every scheduler reason.** Record resource gaps, taints, affinity, topology, volumes, ports, and Pod counts.
5. **Evaluate each available node.** Compare allocatable against allocated requests; inspect node conditions, taints, Pod slots, and extended resources.
6. **Check workload constraints.** Cross-check nodeSelector, affinity, tolerations, topology spread, hostPort, and schedulerName.
7. **Check PVC/PV if the Pod uses storage.** Inspect binding, node affinity, CSI attach/mount, and zone.
8. **Check quotas and autoscaler.** Verify remaining namespace quota and whether node groups can scale up.
9. **Pick remediation based on root cause.** Add capacity, fix selectors/labels, adjust requests or topology, restore node groups, or resolve storage.
10. **Verify self-healing completion.** The Pod is scheduled, containers run, readiness succeeds, and Ready replicas return to target.

Consolidated commands:

```bash
# View workload status and replica counts
kubectl get deployment,replicaset -n production
kubectl get statefulset -n production

# View Pods and assigned nodes
kubectl get pods -n production -o wide

# Read detailed events for the replacement Pod
kubectl describe pod <replacement-pod> -n production

# View latest events
kubectl get events -n production --sort-by=.lastTimestamp

# Check nodes and capacity
kubectl get nodes -o wide
kubectl describe node <node-name>

# Check quotas and storage
kubectl get resourcequota,limitrange -n production
kubectl get pvc -n production
kubectl get pv
```

If the Pod already has `spec.nodeName`, the scheduler has finished selecting a node. Shift investigation to the kubelet, runtime, image pull, CNI, CSI, volume mounts, and probes. Do not keep investigating capacity as if the Pod were still unscheduled.

## 12. Practice Scenario: One Node Lost and Replacement Pod Cannot Run

A Deployment `orders-api` has three replicas across three nodes. Each Pod requests 2 CPU and 2 GiB memory. One node loses connectivity; the ReplicaSet creates a replacement Pod, yet the new Pod stays Pending.

Event:

```text
Warning  FailedScheduling  default-scheduler
0/3 nodes are available:
1 node(s) had untolerated taint,
1 Insufficient cpu,
1 node(s) didn't match Pod's node affinity/selector.
preemption: 0/3 nodes are available:
No preemption victims found for incoming pod.
```

Analysis:

- The disconnected node has an `unreachable` taint; the Pod lacks a matching toleration or cannot use that node.
- A second node has nearly all CPU requests allocated and lacks 2 spare CPUs for the replacement Pod.
- The third node lacks the label required by the Pod's nodeSelector.
- Preemption could find no victim Pods to make one of the remaining nodes eligible.

You cannot assume that because two nodes remain in the cluster, the Pod can automatically run. Each node has its own constraints, and the Pod must find at least one node satisfying all constraints simultaneously.

Remediation steps:

1. Confirm the unreachable node is a real outage and check node recovery status.
2. Run `kubectl describe node` to inspect allocatable/allocated CPU on the remaining node.
3. Check the Pod selector and labels on the third node; verify whether the label was missing due to node pool configuration.
4. If the matching node pool lacks capacity, scale out the right node group type in the right zone.
5. Monitor the autoscaler to confirm the Pod is recognized as schedulable on a new node.
6. Once the Pod is assigned a node, verify container startup, readiness, and Ready replica count.

If the label enforces mandatory isolation, do not strip the selector just to land the Pod on an arbitrary node. Restore the proper node pool or provision a new node carrying the required labels and traits.

## 13. Metrics to Monitor to Know Whether the Cluster Can Self-Heal

Capacity readiness should be monitored continuously, not only during incidents.

| Metric Group | Example Observations | Meaning |
|---|---|---|
| Desired vs Ready | `spec.replicas`, `status.readyReplicas`, `availableReplicas` | Does the workload have enough serving replicas? |
| Pod scheduling | Pending Pod count, Pending duration, `FailedScheduling` events | Can replacement Pods find nodes? |
| Node health | Node Ready, pressure conditions, taints | Actual usable capacity |
| Allocatable headroom | Allocated requests / allocatable for CPU, memory, ephemeral storage | Remaining room from the scheduler's viewpoint |
| Pod slots | Current Pod count vs node Pod limit | Ability to create more Pods |
| Autoscaler | Unschedulable Pods, scale-up attempts, max node count, cloud errors | Can extra capacity be provisioned? |
| Storage | Pending PVCs, volume attach/mount errors, topology | Can stateful workloads run on new nodes? |
| Recovery time | Duration from Pod loss to replacement Pod Ready | Measures actual self-healing speed |

Set alerts for:

- Pods staying Pending longer than service tolerances allow.
- `availableReplicas` below target for an extended period.
- Dropping Node Ready counts or rising pressure conditions.
- Low capacity headroom per zone or node pool.
- Autoscaler failing to scale or node groups hitting max size.
- PVC/CSI attach errors blocking replacement Pods from mounting data.

Do not monitor only cluster-wide totals. Dashboards should break down metrics by zone, node pool, and resource type to catch regional capacity imbalances.

## 14. Misconceptions to Avoid

- **Controller creating a Pod means the Pod can run.** The scheduler still needs an eligible node.
- **Spare total CPU/RAM means a suitable node exists.** Capacity must sit on a single node meeting all constraints.
- **Low CPU usage proves scheduling capacity exists.** The scheduler evaluates requests against allocatable.
- **PodDisruptionBudget reserves resources.** PDB limits certain voluntary evictions via the Eviction API; it does not prevent sudden node loss or create extra capacity.
- **Preemption fixes every constraint.** It does not add labels, remove taints, or move volumes across zones.
- **Autoscaler can add any node.** New nodes must belong to a node group matching the Pod's requirements and have remaining cloud quota/capacity.
- **A Pending Pod always means insufficient CPU/RAM.** It can be caused by taints, affinity, topology, PVCs, hostPorts, Pod count, or quotas.
- **A Scheduled Pod means Ready.** After node assignment, failures can still happen in image pulls, CNI, CSI, startup, or readiness.
- **Standalone Pods are automatically recreated by controllers.** Workload-level self-healing requires an appropriate controller such as Deployment, StatefulSet, or Job.

## 15. Self-Check

1. Why can a ReplicaSet create a replacement Pod while the workload still lacks a Ready replica?
2. How does the scheduler use `requests` and `allocatable` to determine whether a node has room?
3. Why can `kubectl top node` show low CPU usage while a Pod still encounters `Insufficient cpu`?
4. A node has free CPU and RAM, yet carries a `NoSchedule` taint the Pod does not tolerate. Does that node count as usable capacity?
5. Why is total cluster capacity insufficient to conclude a Pod can be scheduled?
6. How can `WaitForFirstConsumer` and PV node affinity affect Pod replacement?
7. How does a ResourceQuota differ from insufficient node capacity?
8. Which shortages can preemption resolve, and which constraints can it not resolve?
9. Under what circumstances can Cluster Autoscaler fail to scale up?
10. Does a PDB protect workloads when a node dies abruptly or reserve room for replacement Pods?
11. When a Pod already has `spec.nodeName` but is not Ready, which components should diagnosis focus on?
12. Why must `maxSurge` be included when planning headroom for rollouts and self-healing?

**Suggested Answers:**

1. ReplicaSet only maintains the desired Pod object count. The new Pod can still stay Pending, fail to mount volumes, fail to pull images, or fail readiness.
2. The scheduler compares the Pod's effective requests against remaining allocatable resources on each node after subtracting requests already allocated to other Pods and relevant components.
3. Usage reflects current consumption; the scheduler relies on reserved requests. A node can have low actual usage while requests have nearly exhausted allocatable.
4. No—if the Pod lacks a matching toleration, the node is filtered out during Filter regardless of free resources.
5. Resources must coexist on a single node satisfying labels, taints, topology, storage, ports, and mandatory rules; aggregate totals across multiple nodes cannot be combined to place one Pod.
6. A Pod using a PVC can only be scheduled in a topology compatible with the PV. WaitForFirstConsumer helps choose topology when provisioning new volumes; it does not migrate existing volumes.
7. ResourceQuota caps namespace-level resources/objects and can block the API from creating Pods; insufficient node capacity means the scheduler cannot find a node after the Pod was created.
8. Preemption can free CPU/memory or reclaimable resources from lower-priority Pods. It cannot create labels, strip taints, fix affinity, solve storage topology, or supply missing hardware devices.
9. No matching node group, node group at max size, exhausted cloud quota/capacity, Pod unschedulable even on a new node, or blocked prior to the scheduler.
10. No. PDB mainly limits voluntary evictions via the Eviction API; it does not stop sudden node deaths or reserve CPU/RAM.
11. Inspect the kubelet, container runtime, image pull, CNI, CSI, volume mounts, startup/readiness probes, and application logs.
12. `maxSurge` permits temporarily creating extra Pods during rollouts. Without headroom for surge Pods, rollouts can stay Pending or stall even when steady-state capacity fits the desired replica count.
