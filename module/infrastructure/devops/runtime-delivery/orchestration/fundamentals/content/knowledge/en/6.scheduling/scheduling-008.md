# Distinguishing Regular Scheduling from Priority and Preemption

In the `DEVOPS_ORCHESTRATION_FUNDAMENTALS` module, scheduling is the process of choosing a suitable node to run a Pod. In regular mode, the scheduler only evaluates nodes meeting the Pod's resource requirements and constraints, then picks a node with an appropriate score. When the cluster lacks room, the Pod can remain `Pending` until resources are freed or the cluster expands.

Kubernetes also provides priority and preemption mechanisms. Operators assign priority levels to Pods via `PriorityClass`. Higher-priority Pods move ahead in the scheduling queue; if no node fits, the scheduler can choose a node and preempt lower-priority Pods to make room. This mechanism differs from kubelet eviction caused by node resource pressure. Distinguishing these mechanisms properly helps predict which workloads may be disrupted and design suitable priority policies.

## 1. How Does Regular Scheduling Select a Node?

The Kubernetes scheduler watches unassigned Pods. When given a Pod to schedule, the scheduler evaluates nodes in the cluster and looks for a node satisfying mandatory conditions. Conceptually, the process has three parts:

1. **Filter:** removes unsuitable nodes.
2. **Score:** scores remaining nodes according to preference criteria.
3. **Bind:** records the Pod assignment to the selected node via the Kubernetes API.

Modern Kubernetes versions implement these steps using the scheduling framework and multiple plugins. The basic flow can be visualized as follows:

```mermaid
flowchart TD
    A[Unassigned Pod] --> B[Placed in scheduling queue]
    B --> C[Filter: remove unsuitable nodes]
    C --> D{Feasible nodes available?}
    D -->|No| E[Pod remains Pending]
    D -->|Yes| F[Score: score nodes]
    F --> G[Select highest-scoring node]
    G --> H[Bind Pod to node]
    H --> I[Kubelet on node receives Pod]
```

Filter checks hard conditions. For example, a node must have sufficient resources per `requests`; node labels must match `nodeSelector` or required node affinity; the Pod must tolerate relevant taints; and Pod affinity/anti-affinity, topology, host ports, and volume constraints must be satisfiable. A node with plenty of free CPU can still be eliminated if the Pod requires another zone or does not tolerate the node's taint.

Score is used after feasible nodes are found. The scheduler can favor nodes that distribute Pods evenly, satisfy preferred affinity, utilize resources appropriately, or meet criteria from enabled plugins. A higher score indicates a better-suited node under current policy; it is not a guarantee of application performance.

Bind records the scheduling decision. The scheduler does not run containers itself. The kubelet on the assigned node receives the Pod specification and coordinates with the container runtime to pull images and start containers. Therefore, an already-bound Pod can still encounter image, volume, configuration, or readiness errors afterward.

## 2. Requests Determine Pod Placement Capacity

The scheduler relies primarily on resource requests to evaluate whether a Pod fits on a node. `requests` indicate the CPU and memory the workload requires to be scheduled; `limits` cap usage at the execution layer. A node can have low actual CPU utilization while lacking enough unallocated CPU requests to accept a new Pod.

For example, a node has 8 CPU and total CPU requests of current Pods equal 7 CPU. A new Pod requesting 2 CPU will not fit under regular scheduling calculations, even if current CPU usage graphs show only 30%. The scheduler must rely on requests and other constraints rather than guessing that an application will always consume less CPU than requested.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  containers:
    - name: worker
      image: ghcr.io/example/report-worker:1.0.0
      resources:
        requests:
          cpu: "2"
          memory: 2Gi
        limits:
          cpu: "3"
          memory: 4Gi
```

If no node has sufficient requests or meets constraints, the Pod may stay `Pending` with a `FailedScheduling` event. The scheduler does not automatically stop other Pods simply because a new Pod does not fit; that is regular scheduling behavior. Resource reclamation occurs only when an appropriate preemption policy or a separate eviction mechanism is triggered.

## 3. Prioritizing Pods with PriorityClass

`PriorityClass` is a cluster-scoped resource used to define priority levels. Pods reference this class via `spec.priorityClassName`. A larger numerical value means higher priority. Without a declared PriorityClass, a Pod typically receives a default priority of 0; a cluster can define a global default class applied to Pods without an explicit class.

Example creating two classes for regular workloads and critical services:

```yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: batch-low
value: 100
globalDefault: false
description: "Batch tasks that can wait when the cluster lacks resources."
---
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: production-critical
value: 100000
globalDefault: false
description: "Production services requiring scheduling priority."
```

A Pod uses the priority class in PodSpec:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-api
spec:
  priorityClassName: production-critical
  containers:
    - name: api
      image: ghcr.io/example/checkout-api:3.2.0
      resources:
        requests:
          cpu: 500m
          memory: 512Mi
```

PriorityClass only determines queue ordering and preemption eligibility. It does not grant extra CPU or memory, reserve nodes in advance, or make an application run faster. If every node lacks resources or fails hard constraints, a high-priority Pod can still stay `Pending`.

Priority values also do not replace QoS classes. QoS (`Guaranteed`, `Burstable`, `BestEffort`) is derived from container requests and limits; PriorityClass is a scheduling priority policy. A `Guaranteed` Pod does not automatically have high priority, and a high-priority Pod is not automatically `Guaranteed`.

## 4. Priority Affects the Scheduling Queue

The scheduler uses priority to order waiting Pods. Higher-priority Pods are typically processed before lower-priority Pods. This gives critical workloads an earlier chance to be evaluated when resources free up or new nodes join the cluster.

However, queue priority does not guarantee a Pod will be scheduled ahead of all running Pods. If a high-priority Pod has no feasible node, the scheduler may consider preemption. If preemption cannot make any node eligible, the Pod continues waiting.

Do not assign high priority to every workload. If every application is marked critical, priority ordering loses meaning and workloads can compete by knocking each other off nodes. Classify by business impact, processing deadlines, and deferrability; batch, testing, or retryable jobs typically belong below user-facing services.

## 5. Preemption: Reclaiming Lower-Priority Pods to Make Room

Preemption is the mechanism the scheduler uses when a high-priority Pod cannot be scheduled onto any node. The scheduler can look for a node where removing one or more lower-priority Pods makes the waiting Pod feasible. The selected Pods are called victim Pods.

Conceptual flow:

1. The scheduler pops the high-priority Pod from the queue and runs Filter across nodes.
2. If no node is feasible, the scheduler evaluates preemption feasibility on each node.
3. The scheduler inspects lower-priority Pods on candidate nodes and identifies a victim set that frees enough resources while checking impact on other constraints.
4. The scheduler selects a suitable node and nominates it for the waiting Pod; `status.nominatedNodeName` can reflect this nomination.
5. Victims are requested to terminate via Pod deletion and their grace period. Once resources are freed and the node remains feasible, the high-priority Pod can be bound.

```mermaid
flowchart TD
    A[High-priority Pod is Pending] --> B[No feasible node]
    B --> C[Evaluate preemption across nodes]
    C --> D{Feasible node after reclaiming lower-priority Pods?}
    D -->|No| E[Remain Pending]
    D -->|Yes| F[Select node and victim set]
    F --> G[Nominate node, request victim termination]
    G --> H[Wait for grace period and resource release]
    H --> I[Reschedule and bind if node remains suitable]
```

For example, a node has 8 CPU requests. Running Pods occupy 7 CPU requests, including a low-priority batch Pod requesting 2 CPU. A high-priority API Pod needs 2 CPU and cannot fit. If that batch Pod is removed, remaining requests drop to 5 CPU; the API Pod can be placed provided memory, taints, affinity, volumes, and other conditions also match.

Preemption does not always pick a single Pod or always succeed. The scheduler may need to consider multiple victims, Pods can take time to terminate, another Pod may claim the node's room before binding, or constraints may still remain unsatisfiable after reclamation. In those cases, the high-priority Pod can stay Pending.

## 6. `preemptionPolicy`: Which Pods May Preempt Other Pods?

By default, Pods can preempt lower-priority Pods. The `preemptionPolicy` field lets you disable proactive preemption for a Pod by setting `Never`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: important-batch
spec:
  priorityClassName: production-critical
  preemptionPolicy: Never
  containers:
    - name: job
      image: ghcr.io/example/important-batch:1.0.0
      resources:
        requests:
          cpu: "1"
          memory: 1Gi
```

This Pod still gets high priority in the scheduling queue, but will not proactively evict lower-priority Pods to make room. It can still be preempted by an even higher-priority Pod. This policy fits when you want a workload placed near the front of the queue without disrupting running workloads.

Preemption does not occur between Pods of equal priority under standard priority rules. Nor can a higher-priority Pod preempt a Pod of equal or higher priority. If the cluster lacks resources and has no suitable victims, solutions include waiting, lowering requests, changing constraints, or adding nodes.

## 7. PodDisruptionBudget and Victim Protection Limits

PodDisruptionBudget (PDB) describes the voluntary disruption an application can tolerate, usually via `minAvailable` or `maxUnavailable`. Scheduler preemption considers PDBs when selecting victims and tries to minimize budget violations. However, this is best-effort: if no preemption option can accommodate the high-priority Pod without violating a PDB, the scheduler can still perform preemption that violates the PDB.

Therefore, a PDB is not an absolute shield against preemption. Nor does a PDB create additional resources, guarantee replacement Pods are immediately ready, or replace capacity allocation for critical workloads. Combine PDBs with realistic requests, spare replicas, topology spread, and capacity planning.

Example PDB for a three-replica service:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout-api
```

This PDB asks to maintain at least two available Pods for disruption operations supported by PDBs. If a victim belonging to this service would be preempted, the scheduler tries to choose an alternative that violates budgets less. When no alternative exists, the PDB can still be violated; hence `minAvailable` should not be treated as a guarantee that no Pod will ever be preempted.

## 8. Distinguishing Preemption from Node-Pressure Eviction

In Kubernetes operations, the word "eviction" can describe several mechanisms. Distinguish at least three scenarios:

| Mechanism | Initiating component | Reason | Goal |
|---|---|---|---|
| Regular scheduling | kube-scheduler | Pod is unassigned to a node | Find a suitable node without removing running Pods |
| Scheduler preemption | kube-scheduler | High-priority Pod has no feasible node | Reclaim lower-priority Pods so the high-priority Pod can be scheduled |
| Node-pressure eviction | kubelet on the node | Node is low on memory, disk space, inodes, or other local resources | Protect the node by terminating Pods to relieve resource pressure |

Node-pressure eviction is not scheduler preemption. The kubelet monitors resource pressure thresholds and can evict Pods when the node crosses thresholds. Victim selection for eviction considers resource consumption relative to requests and priority under kubelet eviction rules. The goal is keeping the node healthy, not making room for a high-priority Pod waiting elsewhere.

Node-pressure eviction is an involuntary disruption and is not blocked by PDBs. The kubelet may grant termination time depending on eviction type and configuration; in severe situations such as critical memory exhaustion, processes can be terminated quickly. Pods managed by a Deployment or StatefulSet can be recreated by their controller, though the new Pod must be scheduled and can still remain Pending if cluster capacity is insufficient.

## 9. Distinguishing Eviction from Node Drain Operations

`kubectl drain` is a node maintenance operation using the Eviction API. It requests moving or terminating eligible Pods before node maintenance. This is a voluntary disruption and generally respects PDBs. `kubectl drain` is neither scheduler preemption nor node-pressure eviction.

All three mechanisms can appear in the same cluster, arising from different causes:

- Scheduler preemption: needs room for a high-priority Pod.
- Node-pressure eviction: node needs to free resources to protect itself.
- Drain/Eviction API: operator intentionally removes Pods from a node for maintenance or infrastructure changes.

When reading Events, identify who initiated the action and the exact reason. Observing that a Pod was deleted or entered `Failed` is not enough by itself to tell whether it was preempted, evicted by node pressure, or drained.

## 10. Priority Does Not Replace Capacity Planning

Priority and preemption allocate resources under contention, but do not create physical capacity. If a high-priority Pod requests 6 CPU while every node only has at most 4 CPU allocatable, preemption on those nodes cannot make the Pod fit. Likewise, preemption cannot fix image errors, unattachable volumes, untolerated taints, or node affinity with no matching nodes.

Options when a high-priority Pod remains Pending include:

- Check whether `requests` reflect real demand and can be safely optimized.
- Verify node selectors, affinity, taints/tolerations, topology, and volume constraints.
- Add nodes or use Cluster Autoscaler if configured on the cluster.
- Set quotas and workload limits per tier so high-priority workloads retain sufficient capacity.
- Scale down or pause lower-priority workloads per agreed operational policies.

Do not use high priority to compensate for chronic capacity shortages. If a service must stay online at all times, reserve spare capacity, monitor headroom, and test node-loss scenarios. Preemption should be a safety net under contention, not the sole capacity strategy.

## 11. Choosing a Sensible Priority Policy

A simple tiered model can include:

| Workload tier | Relative priority | Handling when resources are scarce |
|---|---|---|
| Control plane and essential system components | Very high, using platform-defined system classes | Protect per cluster provider guidance; do not assign system classes to regular apps. |
| User-facing transactional APIs | High | Keep spare capacity; may preempt lower batch workloads if needed. |
| Business workers with deadlines | Medium | Wait or preempt lower-priority workloads if policy allows. |
| Retryable batch, reporting, analytics | Low | Can wait for resources or be preempted; require safe retry/checkpointing. |
| Testing and development tasks | Lowest | Run when spare capacity exists and accept disruption. |

System classes such as `system-cluster-critical` and `system-node-critical` are meant for essential Kubernetes or node components. Do not assign them to business applications to "guarantee" scheduling; doing so can push system workloads or other components off nodes.

Document PriorityClass owners, purposes, values, and change processes. Avoid creating many classes with close values without clear policy distinctions. A priority class is useful only when the organization understands which workloads may be preempted to make room for which others.

## 12. Observing and Diagnosing Scheduling and Preemption

When a Pod is `Pending`, read Events first to distinguish no matching nodes, insufficient resources, or waiting on preemption. The following commands are commonly useful:

```bash
# View Pods and assigned nodes
kubectl get pods -A -o wide

# View Pod scheduling reasons
kubectl describe pod <pod-name>

# View priority classes
kubectl get priorityclass
kubectl describe priorityclass production-critical

# View PDBs and application availability
kubectl get pdb -A

# View node capacity and status
kubectl describe node <node-name>
kubectl top nodes
kubectl top pods -A

# View latest events in the cluster
kubectl get events -A --sort-by=.lastTimestamp
```

You can also inspect a Pod's priority and nominated node:

```bash
kubectl get pod <pod-name> -o jsonpath='{.spec.priorityClassName}{"\t"}{.spec.priority}{"\t"}{.status.nominatedNodeName}{"\n"}'
```

`nominatedNodeName` indicates the scheduler nominated a node for the Pod during preemption; it does not mean the Pod is bound or guaranteed to run on that node. The scheduler may re-evaluate if node state changes or another Pod claims resources first.

| Clue | What to investigate |
|---|---|
| `FailedScheduling: Insufficient cpu` or `Insufficient memory` | Remaining capacity is short on requests; check whether preemption is feasible. |
| Event mentions preemption or victims | Identify which Pods were preempted, their priorities, and service impact. |
| Pod has `nominatedNodeName` yet remains Pending | Scheduler is waiting for victims to terminate or re-evaluating the node. |
| Pod Pending despite nodes having free CPU | Check memory, taints, affinity, topology, volumes, and other hard constraints. |
| Pod `Evicted` and node reports `MemoryPressure`/`DiskPressure` | Check node-pressure eviction, usage, requests, logs, and node disk capacity. |
| Pod terminated during `kubectl drain` | Check Eviction API operations, PDBs, and node Events. |

## 13. Practical Scenario: High-Priority API and Low-Priority Batch

A cluster has a node with 2 CPU requests unallocated. An API service needs 2 CPU, yet its new Pod is unscheduled because a low-priority batch Pod occupies the remaining capacity. The scheduler evaluates preemption and determines that terminating the batch Pod makes the API fit on the node, provided other constraints also pass.

The scheduler selects the victim, nominates the node, and requests the batch Pod to terminate. The batch Pod undergoes graceful termination according to its grace period. Once resources are freed, the scheduler can bind the API Pod to the node. The batch workload's controller can create a replacement Pod if desired replicas remain unchanged; that replacement Pod waits for scheduling according to its priority.

To keep the batch job from losing progress, the application should checkpoint or write results idempotently before exiting. To keep the API from consuming the entire cluster, the organization must cap high-priority Pods and reserve capacity for system workloads. Both sides need clear policy: the API gets priority due to user impact; the batch job can be disrupted because it can rerun.

## 14. Key Takeaways

- Regular scheduling consists of filter, score, and bind; the scheduler picks a suitable node without evicting running Pods.
- Requests are a core basis for the scheduler to evaluate Pod placement capacity; low actual usage does not mean a node still has request capacity.
- PriorityClass defines queue ordering and preemption eligibility; it does not create extra CPU, memory, or nodes.
- Scheduler preemption can remove lower-priority Pods to place a higher-priority Pod; equal or higher-priority Pods are not preempted by this mechanism.
- `preemptionPolicy: Never` keeps queue priority while preventing a Pod from proactively preempting other workloads.
- PDBs are considered by the scheduler when selecting victims, but are not an absolute shield against preemption.
- Node-pressure eviction is initiated by the kubelet to protect a node; it differs from scheduler preemption and is not blocked by PDBs.
- Draining a node via the Eviction API is a voluntary disruption that interacts with PDBs and differs from both mechanisms above.
- Priority must be paired with capacity planning, quotas, monitoring, and retry/checkpoint design for workloads subject to preemption.

By distinguishing regular scheduling, priority, preemption, and node-pressure eviction, operators can explain why a Pod is waiting, why a running Pod was reclaimed, and how to protect critical workloads while using cluster capacity efficiently.
