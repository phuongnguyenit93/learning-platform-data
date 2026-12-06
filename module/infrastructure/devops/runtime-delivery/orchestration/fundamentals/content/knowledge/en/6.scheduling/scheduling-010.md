# Distinguishing New Scheduling Decisions from Rebalancing Running Workloads

In Kubernetes, the scheduler picks a node for an unassigned Pod. Once a Pod is assigned and running on a node, the default scheduler does not continuously recalculate the Pod's placement to move it to another node whenever the cluster changes. Therefore, **a new scheduling decision** and **rebalancing running workloads** are two distinct operations.

This distinction explains many operational behaviors. When a new node joins, `Pending` Pods can be placed onto it, while already-running Pods usually remain on their old nodes. When a node becomes heavily loaded, the scheduler does not automatically relocate existing Pods to share load. Changing the location of running workloads requires replacement Pod creation, controlled eviction, or a dedicated rebalancing mechanism.

## 1. Scheduling and Rebalancing Solve Two Different Problems

Imagine a cluster with two nodes. Node A is running many Pods, and node B was just added with plenty of free resources. When a Deployment scales up replicas, the new Pods need scheduling. The scheduler can pick node B if it meets requirements and scores well. Existing Pods on node A do not automatically migrate to node B simply because node B appeared.

| Aspect | Scheduling decision | Workload rebalancing |
| --- | --- | --- |
| Primary target | Unassigned Pods | Already scheduled or running Pods |
| Question | Which node can this new Pod run on? | Should running workloads be moved or recreated for better distribution? |
| Timing | When Pods need scheduling | When policies or operations call for changing existing workload placement |
| Typical mechanisms | kube-scheduler filters and scores nodes, then binds Pod | Eviction, drain, controller creating replacement Pods, Descheduler, or external orchestration |
| Impact | Assigns a Pod to a node | Old Pods may be terminated; replacement Pods are scheduled anew |
| Risks to consider | No suitable node, unmet resources or constraints | Service disruption, disruption budgets, volume detach/attach, and reschedulability |

A Pod already bound to a node is not moved to another node by the default scheduler. To change its location, the old Pod normally must be evicted or deleted, after which the workload controller creates a new Pod. The new Pod gets a different UID and goes through a fresh scheduling decision.

## 2. How the Scheduler Decides for Unassigned Pods

### 2.1. Pods Enter the Scheduling Queue

When the API server accepts a new Pod without `spec.nodeName`, the scheduler watches it and places it into the scheduling queue. The scheduler tracks changes to Pods, nodes, resources, and dependent objects to decide when to retry scheduling.

If a Pod already specifies `spec.nodeName`, it is assigned directly to that node and bypasses kube-scheduler's normal selection process. This is an explicit target assignment rather than asking the scheduler to find a fitting node; operators bear responsibility for whether the choice is valid.

A Pod can remain `Pending` because no node fits yet, it is waiting for resources, waiting for volumes, or waiting on other conditions. `Pending` does not mean the scheduler is rebalancing running Pods.

### 2.2. Filter: Eliminating Unsuitable Nodes

During the filter phase, the scheduler checks which nodes qualify to run the Pod. Common checks include:

- Does the node have enough allocatable CPU and memory for the Pod's resource requests?
- Does the node satisfy `nodeSelector` or required node affinity?
- Are the node's taints tolerated by the Pod?
- Are Pod affinity/anti-affinity and topology spread constraints met?
- Do requested host ports conflict on the node?
- Can PersistentVolumes attach on a compatible node or zone?
- Is the node marked unschedulable for new Pods?

Nodes failing filter are excluded from the candidate set. If no qualifying nodes remain, the Pod is not bound and may remain `Pending`. The scheduler typically records reasons in Pod events, helping operators pinpoint unmet conditions.

### 2.3. Score: Ranking Qualifying Nodes

If multiple nodes pass filter, the scheduler evaluates and ranks them using scoring plugins. Scores reflect configured policies and criteria such as resource allocation levels, topology, affinity, or other preferences. The scheduler picks the best-suited node by combined score.

Scoring does not mean the scheduler computes a global optimum across the entire cluster. Decisions are made per waiting Pod based on cluster state and plugins at that moment. Nor does it mean the scheduler will shift other Pods around to make cluster-wide distribution more balanced.

### 2.4. Bind: Recording the Selected Node

After selecting a node, the scheduler binds the Pod by updating its node assignment via the Kubernetes API. The kubelet on the selected node then watches the Pod and coordinates with the container runtime to create containers.

High-level cycle:

```mermaid
flowchart TD
    A[New Pod without node] --> B[Scheduling queue]
    B --> C[Filter: remove unsuitable nodes]
    C --> D{Candidate nodes left?}
    D -->|No| E[Pod remains Pending and emits events]
    D -->|Yes| F[Score: rank nodes]
    F --> G[Select node]
    G --> H[Bind Pod to node]
    H --> I[Kubelet and runtime create containers]
    I --> J[Pod monitored on selected node]
```

This is the scheduling decision flow for a single Pod. It has no step that scans and migrates all running Pods to redistribute the cluster.

## 3. Which Changes Affect New Scheduling Decisions?

The scheduler evaluates current state and requirements when scheduling a Pod. Several changes alter outcomes for subsequent decisions:

| Change | Effect on unscheduled Pods | Effect on running Pods |
| --- | --- | --- |
| Adding a new node | New node can become a candidate | Existing Pods generally stay on old nodes |
| Node gains or loses allocatable resources | Set of nodes passing filter may change | Does not automatically move Pods solely because resources changed |
| Changing node labels | Can change node selector/affinity outcomes | Existing Pods do not switch nodes automatically when labels change |
| Adding or removing taints | Can exclude or qualify nodes depending on tolerations | Depends on effect; `NoExecute` can evict non-tolerating Pods |
| Changing resource requests in Pod template | New Pods created from the new template use new requests | Existing Pods are not recalculated by scheduler; Pod template changes can trigger a rollout |
| Changing topology/affinity policy | Decisions for new Pods may differ | Existing Pods move only via eviction or replacement mechanisms |
| Node cordoned | Scheduler stops selecting that node for new Pods | Running Pods stay until terminated or moved by another action |

The key takeaway is that the scheduler is not a continuous controller forcing running state to match a new distribution. A change can alter the next scheduling decision without shifting already-bound Pods.

## 4. How Do Resource Requests and Limits Affect This?

During scheduling, the scheduler primarily uses resource requests to evaluate node capacity. A request is the resource amount the Pod asks to be accounted in allocation. Limits cap container resource usage at runtime, enforced by the runtime and kernel.

For example, a node has 8 CPU and 16 GiB memory allocatable. Already-scheduled Pods have total requests of 6 CPU and 12 GiB. A new Pod requesting 3 CPU and 2 GiB cannot fit on that node because remaining CPU request capacity is insufficient, even if observed CPU usage at that moment is only 30%.

Conversely, a running Pod may consume far less CPU than its request. The scheduler does not move that Pod elsewhere simply to free reserved request budget. Changing distribution requires a separate orchestration action.

Distinguish three quantities:

- **Capacity:** total resource volume the node possesses.
- **Allocatable:** resources the node can provide to Pods after reserving what the system and management processes need.
- **Allocated requests:** sum of requests of Pods already scheduled on the node, used by the scheduler when evaluating new Pods.

Actual usage is useful for monitoring and autoscaling, yet does not replace requests in the scheduler's resource checks. Requests set too low can overload nodes in practice; requests set too high can prevent Pods from finding nodes even when physical resources are underutilized.

## 5. Constraints Affecting Pod Placement

### 5.1. Node Selector and Node Affinity

`nodeSelector` requires Pods to schedule only on nodes carrying specific labels. Node affinity offers richer expressions with mandatory or preferred rules.

- `requiredDuringSchedulingIgnoredDuringExecution`: condition that must hold at scheduling time. If node labels change afterward and no longer match, running Pods do not move automatically simply because the field carries `IgnoredDuringExecution`.
- `preferredDuringSchedulingIgnoredDuringExecution`: favors matching nodes, yet can pick another node if needed.

Example Pod preferring nodes labeled `disk=ssd`:

```yaml
spec:
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: disk
                operator: In
                values: ["ssd"]
  containers:
    - name: api
      image: example/api:1.0
      resources:
        requests:
          cpu: "500m"
          memory: "512Mi"
```

This is a condensed snippet of Pod spec fields. Because affinity is a preference, the scheduler can still choose a node without `disk=ssd` if other criteria and candidate nodes lead to that outcome.

### 5.2. Pod Affinity and Anti-Affinity

Pod affinity lets a Pod prefer or require placement close to other Pods by topology domain. Pod anti-affinity can restrict placing Pods with certain labels on the same node or in the same topology zone.

These constraints control workload placement based on relationships between applications. They can keep a new Pod from finding a fitting node if mandatory rules are too strict or the cluster lacks nodes.

### 5.3. Topology Spread Constraints

Topology spread constraints help distribute Pods across topology domains such as zones or hostnames. For example, an application can require replicas to be spread evenly across zones to lower single-zone outage risk.

Spread constraints apply when Pods are scheduled. To redistribute running Pods after topology or node labels change, a separate mechanism is needed to recreate/evict Pods. The constraint itself does not relocate already-running Pods.

### 5.4. Taints and Tolerations

Taints are placed on nodes to control which Pods are allowed or preferred to run there. Pods need matching tolerations to accept a taint. A toleration does not force the scheduler to select that node; it merely removes the barrier posed by that taint.

Three common effects:

- `NoSchedule`: do not schedule new non-tolerating Pods onto the node.
- `PreferNoSchedule`: try to avoid the node for non-tolerating Pods, though this is a soft preference.
- `NoExecute`: non-tolerating Pods may be evicted from the node; Pods with a toleration specifying `tolerationSeconds` may remain for that period.

Thus, adding a taint does not always affect only new Pods. With `NoExecute`, taints can act on running Pods and trigger eviction. That is taint-driven eviction, not the scheduler proactively rebalancing the cluster.

## 6. Rebalancing Running Workloads Requires Separate Mechanisms

### 6.1. The Default Kubernetes Scheduler Does Not Auto-Rebalance Running Pods

When a new node is added, new Pods can land on the new node. Old Pods keep running on their current nodes. When node A has higher utilization than node B, the scheduler does not automatically evict a Pod from node A to place it on node B.

This behavior avoids thrashing workloads continuously over fluctuating resource metrics. Moving Pods can disrupt requests, force service reconnections, trigger volume detach/attach, and lose ephemeral state. Hence rebalancing requires explicit policies and safety checks.

### 6.2. Descheduler

Descheduler is an add-on component that analyzes running Pod state and recommends or performs evictions according to policies. Once a Pod is evicted, the workload's controller can create a replacement Pod; the new Pod re-enters the scheduler queue and gets placed based on current cluster state.

Depending on version and configuration, policies can handle cases like Pods violating current affinity/topology rules, off-policy Pod distribution, or uneven node utilization. Descheduler is not a mandatory component in every cluster and should not be treated as an automatic mechanism that moves every Pod onto the least-loaded node.

Before enabling eviction policies, verify:

- Are Pods managed by a workload controller or standalone Pods?
- Do Pods hold local data or depend on node-attached volumes?
- Does the cluster have other nodes satisfying requests and affinity?
- Does the PodDisruptionBudget permit disruption at that time?
- Will creating replacement Pods add load or disrupt the application?
- Does the policy bound eviction frequency and avoid continuous thrashing?

### 6.3. Cordon and Drain

`kubectl cordon` marks a node unschedulable to prevent new Pods from being scheduled onto it. This command does not move or stop Pods already running on the node.

`kubectl drain` executes the workflow to vacate workloads from a node, typically via eviction for eligible Pods. If Pods belong to a Deployment or StatefulSet, the controller can create replacement Pods and the scheduler selects other nodes. Draining can be blocked by PodDisruptionBudgets, unmanaged Pods, or storage conditions; certain Pods such as DaemonSets need dedicated handling flags.

Example node maintenance workflow:

```bash
kubectl cordon worker-01
kubectl drain worker-01 --ignore-daemonsets
# Perform node maintenance per operational procedure
kubectl uncordon worker-01
```

These commands can disrupt workloads or trigger new Pods on other nodes. Run them only under a maintenance plan after checking PodDisruptionBudgets, remaining node capacity, volumes, and application readiness. `uncordon` lets the scheduler use the node again for new Pods; it does not pull moved Pods back onto that node automatically.

### 6.4. PodDisruptionBudget Protects Availability

PodDisruptionBudget (PDB) sets voluntary disruption limits for a group of Pods, usually via `minAvailable` or `maxUnavailable`. PDBs are honored by disruption-respecting eviction operations, such as drain or certain rebalancing tools.

A PDB does not prevent every cause of Pod loss. It does not protect against sudden node failures, process crashes, or forced deletions. Nor does a PDB guarantee an application is healthy; it only caps how many Pods can be voluntarily disrupted under current conditions.

## 7. Autoscaling Is Not Rebalancing

### 7.1. Horizontal Pod Autoscaler

HPA adjusts workload replica counts based on metrics and configured targets. When scaling up, new Pods are created and the scheduler picks nodes for them. Existing Pods generally stay where they are. When scaling down, the controller removes Pods; this is not moving individual Pods to different nodes.

Thus, HPA changes workload count to meet load. It is not an algorithm for migrating running Pods to balance CPU or memory across nodes.

### 7.2. Cluster Autoscaler

Cluster Autoscaler can add nodes when Pods are unschedulable due to insufficient resources and an eligible node group can expand. It can also remove nodes when a node can be safely reclaimed under policy and constraints.

When scaling up, `Pending` Pods can be placed on new nodes by the scheduler. When scaling down, Cluster Autoscaler may need to drain/evict Pods from a node being removed so controllers create replacements elsewhere. That differs from continuously redistributing every Pod solely for uniform utilization.

### 7.3. Preemption Is Not Load Balancing

If a high-priority Pod cannot schedule due to resource shortages, the scheduler can evaluate preemption: removing lower-priority Pods from a node to make room for the high-priority Pod. This mechanism helps critical Pods get scheduled under resource contention.

Preemption is not meant for load balancing across nodes. It serves a waiting Pod and can disrupt victim workloads. Design priority classes and PDBs matching application criticality.

## 8. Example: A New Node Appears and Workloads Stay Put

Suppose a cluster initially has two nodes:

| Node | CPU allocatable | Allocated CPU requests | Running Pods |
| --- | ---: | ---: | --- |
| `worker-a` | 8 CPU | 7 CPU | `api-1`, `api-2`, `worker-1` |
| `worker-b` | 8 CPU | 3 CPU | `api-3` |

Next, `worker-c` is added with 8 CPU allocatable and zero allocated requests. Existing Pods stay running on their old nodes. When the Deployment scales up by two replicas, the scheduler can select `worker-c` for the new Pods if it passes filters and scores well.

If the operational goal is to redistribute `api-1`, `api-2`, and `worker-1` too, adding a node or scaling replicas is not enough. You must confirm whether rebalancing is actually needed, choose an appropriate eviction tool or workflow, check PDBs and volumes, and let controllers and the scheduler recreate and place replacement Pods.

## 9. Diagnosing Pending Pods and Workload Distribution

When new Pods fail to schedule, focus on identifying the condition preventing the scheduler from binding them:

```bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get nodes --show-labels
kubectl describe node <node-name>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Read Pod Events for messages like `Insufficient cpu`, `Insufficient memory`, mismatched node selector, untolerated taints, or unready volumes. Compare requests and node allocatable instead of looking solely at instantaneous CPU/memory usage.

When running workloads have an undesirable distribution, inspect differently:

1. Clarify the real requirement: zone spreading, avoiding co-location, reducing node load, or maintenance?
2. Inspect which nodes Pods sit on, requests, affinity, topology spread, and taints/tolerations.
3. Verify whether Pods are controller-managed and safe to recreate.
4. Check PDBs, readiness, available replicas, volumes, and replacement node capacity.
5. Pick a deliberate action: update template for rollout, cordon/drain for maintenance, apply a descheduler policy, or adjust autoscaling.
6. Monitor old Pods being evicted, new Pods created, and which nodes the scheduler binds them to; verify the service keeps responding.

Do not use `kubectl delete pod` as a general-purpose rebalancing trick. If a Pod is managed by a controller, the controller creates a replacement Pod while the scheduler still decides using current conditions; without a change forcing a different choice, the new Pod may land right back on the same node.

## 10. Commonly Confused Concepts

| Concept | Function | Moves running Pods automatically? |
| --- | --- | --- |
| kube-scheduler | Picks nodes for unassigned Pods | No |
| HPA | Scales replica counts by metrics | No; new Pods are scheduled, scaled-down Pods are removed |
| Cluster Autoscaler | Adds/removes nodes based on schedulability and scale-down rules | May evict when shrinking a node, not continuous rebalancing |
| Descheduler | Evicts Pods per policy so replacements can be rescheduled | Yes, via eviction and replacement Pod creation |
| `cordon` | Prevents new Pods from scheduling onto a node | No |
| `drain` | Evicts eligible workloads from a node for maintenance | Can result in replacement Pods on other nodes |
| PDB | Caps voluntary disruptions for a group of Pods | No; only governs certain eviction actions |
| Preemption | Frees room for waiting high-priority Pods | Can evict other Pods, not meant for load balancing |

## 11. Decision Checklist

Before changing workload placement, ask yourself:

- [ ] Does a Pod need a new scheduling decision, or do running Pods need to be moved?
- [ ] If a new Pod is `Pending`, which event and filter condition are blocking binding?
- [ ] Do resource requests reflect real demand, and is node allocatable sufficient?
- [ ] Do node selectors, affinity, taints/tolerations, and topology spread fit the goal?
- [ ] If eviction is needed, will a workload controller create replacement Pods?
- [ ] Do PDBs and ready replica counts allow disruption?
- [ ] Can volumes detach/attach and mount on replacement nodes?
- [ ] Could the action trigger a rollout, lose ephemeral data, or drop connections?
- [ ] Afterward, did the scheduler place new Pods properly and is the application Ready?

## 12. Self-Check Exercises

1. A cluster just added a new node with plenty of free resources. Why do running Pods not move to the new node automatically?
2. A new Pod is `Pending` with event `Insufficient cpu`. What did the scheduler check, and what information should you inspect on nodes?
3. How does `kubectl cordon` differ from `kubectl drain`? Which command can evict running Pods?
4. HPA scales replicas from three to six. What happens to new Pods and old Pods?
5. A node has a `NoSchedule` taint. Is a Pod with a matching toleration guaranteed to be scheduled onto that node? Why?
6. When should Descheduler be considered? What safety checks are needed before enabling an eviction policy?
7. Why should preemption not be viewed as a cluster load-balancing mechanism?

Learners master this topic when they can identify which Pods need a scheduling decision, explain how the scheduler filters and ranks nodes, and recognize when a separate eviction or rebalancing mechanism is required to move running workloads. This distinction avoids false expectations about scheduler behavior and supports scaling, maintenance, self-healing, and safe cluster operations.
