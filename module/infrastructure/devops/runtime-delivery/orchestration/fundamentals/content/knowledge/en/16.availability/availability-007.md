# Limiting Concurrent Disruptions During Workload Migration or Updates

During node maintenance, cluster upgrades, or workload migrations, Kubernetes may need to terminate Pods on an old node to recreate or run them elsewhere. If too many critical Pods stop simultaneously, an application can lose availability even though its Deployment still declares enough replicas. **PodDisruptionBudget (PDB)** caps the number of healthy Pods that can be disrupted during voluntary eviction operations, coordinating maintenance with application availability requirements.

PDBs are especially useful during `kubectl drain`, when node-management tools scale down nodes, or when platforms migrate workloads using workflows that respect the Eviction API. A PDB does not replace multiple replicas, readiness probes, failure-domain spread, or rollout strategies. It only governs part of the ways Pods can be disrupted; node failures and direct deletions can still drop healthy Pods below budget.

## Voluntary vs. Involuntary Disruptions

Kubernetes distinguishes two categories of disruption:

- **Voluntary disruption:** proactively requested by an operator or controller, such as draining a node for maintenance, migrating workloads, or scaling down a node pool through eviction mechanisms.
- **Involuntary disruption:** caused by unplanned failures, such as node power loss, kernel panics, hardware faults, network partitions, or processes being OOM-killed.

PDBs control voluntary evictions. They cannot prevent nodes from failing or guarantee Pods stay running. Nevertheless, Pods lost to unplanned outages still reduce the count of actually healthy Pods and can leave the budget too low to allow subsequent voluntary evictions.

| Scenario | Can a PDB prevent it? | Operational impact |
|---|---|---|
| `kubectl drain` using the Eviction API | Can block eviction if it exceeds the budget. | Drain may wait until replacement Pods are healthy or the budget increases. |
| Node pool scale-down respecting evictions | Can often be delayed by a PDB. | The autoscaler may keep the node if Pods cannot be evicted safely. |
| Sudden node power loss | No. | Pods on the node lose serving capability; controllers recreate replacements if capacity permits. |
| Container OOM kill or liveness restart | Not an eviction governed by PDB. | Pods may lose Ready status or containers restart even when budget remains. |
| Direct Pod deletion via API `DELETE` | Do not expect PDB protection. | Direct deletion can bypass the Eviction API. |
| Deployment rolling update | Not directly controlled by PDB. | Use `maxUnavailable` and `maxSurge` on the Deployment to govern rollouts. |

An operation can interrupt Pods without going through the Eviction API. Always verify which mechanism a tool uses before relying on a PDB as a safeguard.

## How Does a PDB Work?

A PDB is a resource in the `policy/v1` API group that selects a set of Pods via a label selector and specifies the minimum availability to maintain during voluntary evictions. Kubernetes tracks expected Pods, healthy Pods, and disruptions currently permitted.

Key status fields:

| Status field | Meaning |
|---|---|
| `currentHealthy` | Pods currently considered healthy per the Ready condition. |
| `desiredHealthy` | Minimum healthy Pods required given PDB settings and workload scale. |
| `disruptionsAllowed` | Additional Pods that may be evicted right now. |
| `expectedPods` | Number of Pods the PDB expects from the selected workload. |
| `disruptedPods` | Pods whose disruption has been accepted, before status updates finish. |

When an eviction request arrives, the control plane evaluates the matching PDB. If `disruptionsAllowed` is greater than 0, the eviction can proceed and the budget decrements. If the budget is 0, the API returns an error stating the disruption budget would be exceeded; drain tools typically retry as workload status changes.

```mermaid
flowchart TD
    A[Operator or controller requests eviction] --> B[Eviction API identifies Pod and matching PDB]
    B --> C[Reads currentHealthy, desiredHealthy, and disruptionsAllowed]
    C --> D{Budget available?}
    D -->|Yes| E[Accept eviction]
    E --> F[Pod terminates per termination grace period]
    F --> G[Workload controller creates or maintains replacement Pod]
    G --> H[New Pod becomes Ready]
    H --> I[PDB updates status and budget]
    D -->|No| J[Reject or delay eviction]
    J --> K[Wait for healthy Pods to recover or revise plan]
    K --> C
```

A PDB never creates replacement Pods on its own. Deployments, ReplicaSets, StatefulSets, or other workload controllers maintain desired replicas. The PDB only decides whether a voluntary eviction is allowed right now.

## Choosing `minAvailable` or `maxUnavailable`

PDBs offer two ways to express disruption limits:

- `minAvailable`: minimum number of Pods that must stay healthy during a disruption.
- `maxUnavailable`: maximum number of Pods allowed to be unavailable within the selected workload group.

Specify only one of these two fields in a single PDB. Values may be integers or percentage strings. When using percentages, Kubernetes rounds up to determine Pod counts.

Example workload with 5 replicas:

| Setting | Minimum healthy Pods or maximum unavailable Pods | Meaning |
|---|---:|---|
| `minAvailable: 4` | At least 4 healthy Pods | Allows at most 1 disrupted Pod when all 5 start healthy. |
| `maxUnavailable: 1` | At most 1 unavailable Pod | Equivalent above when workload has 5 replicas and no other unhealthy Pods. |
| `minAvailable: "80%"` | At least 4 healthy Pods | 80% of 5 is 4. |
| `maxUnavailable: "20%"` | At most 1 unavailable Pod | 20% of 5 is 1. |

With 3 replicas, `minAvailable: "80%"` rounds up to 3 healthy Pods, permitting zero voluntary evictions even when all three Pods are healthy. By contrast, `maxUnavailable: "30%"` rounds up to 1 unavailable Pod.

### Example Using minAvailable

An application has 4 replicas and needs at least 3 Ready Pods during node maintenance:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: catalog-api-pdb
  namespace: production
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: catalog-api
```

The selector matches Pods labeled `app: catalog-api` in namespace `production`. When all four Pods are Ready, one voluntary eviction can be accepted. When only three Pods remain Ready, the budget drops to 0 and subsequent eviction requests must wait.

### Example Using maxUnavailable

For a 6-replica Deployment, at most 1 Pod in the group can be allowed to be unavailable:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: payments-pdb
  namespace: production
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: payments
```

`maxUnavailable` scales with the selected workload's size. This is handy when replica counts change because allowable unavailability tracks the workload's scale. This field requires a workload controller with a scale subresource so the PDB can determine desired replicas; pair it with scalable workloads like Deployments or StatefulSets and ensure the selector targets that exact Pod group.

## Choosing Selectors Accurately

A PDB applies only to Pods matched by its selector. An overly broad selector groups unrelated applications into one budget; an overly narrow or mismatched selector leaves intended Pods unprotected.

For example, if a Deployment's Pod template has:

```yaml
template:
  metadata:
    labels:
      app: catalog-api
      tier: backend
```

The PDB can use:

```yaml
selector:
  matchLabels:
    app: catalog-api
```

Key/value pairs inside `matchLabels` are ANDed together. PDBs also support `matchExpressions` for set-based matching. Pick stable labels describing the workload and verify the exact Pods matched before deploying the PDB.

Key rules:

- The PDB and Pods must reside in the same namespace.
- Selectors cannot match Pods in other namespaces.
- Selectors must match labels on the Pods themselves, not merely labels on the Deployment object.
- If a workload includes distinct components such as API, workers, and migration jobs, define separate selectors for each Pod group needing its own budget.
- For standalone Pods not managed by a controller, understand how `expectedPods` behaves and how replacements will be created before applying a PDB.

Inspect labels and matched Pods:

```bash
kubectl get pods -n production --show-labels

kubectl get pods -n production \
  -l app=catalog-api \
  -o wide
```

Avoid creating a PDB whose selector matches all Pods in a namespace just to "protect the whole namespace." Combining unrelated workloads into one budget makes status hard to interpret and can block maintenance unexpectedly.

## Understanding Budgets Through Pod Count Examples

Suppose a Deployment has 4 replicas and its PDB sets `minAvailable: 3`:

| Point in time | Ready Pods | Unready/disrupted Pods | Expected `disruptionsAllowed` |
|---|---:|---:|---:|
| Initial, all healthy | 4 | 0 | 1 |
| One Pod evicted | 3 | 1 | 0 |
| Replacement Pod starting | 3 | 1 | 0 |
| Replacement Pod becomes Ready | 4 | 0 | 1 |

In this example, node draining can proceed once the new Pod becomes Ready and restores the budget. If the replacement Pod cannot schedule due to resource shortages, mismatched selectors/affinity, or PVC attach failures, the drain can stall for a long time because the budget never replenishes.

This highlights the tight coupling between PDBs, scheduling, and capacity. To keep maintenance moving smoothly, clusters need spare node capacity for replacement Pods, while topology and storage constraints must permit Pods to run in new locations.

## How Are Healthy Pods Determined?

PDBs use Pod Ready status to count healthy Pods. Readiness probes therefore directly impact disruption budgets. A Pod whose containers are running yet failing readiness checks is not counted as healthy.

Readiness probes should reflect real serving capability:

- For HTTP APIs, the readiness endpoint should confirm the instance can serve requests.
- For workers, readiness can reflect ability to accept more jobs.
- For databases, distinguish a running process from a synchronized member ready to serve queries.
- Avoid tying readiness to every optional downstream system, or one non-essential dependency outage could mark every Pod unready at once.

A PDB does not inspect response quality, replication lag, or database quorum. If readiness passes too early, the PDB may permit additional evictions before the application truly carries capacity. If readiness is overly strict, the PDB may block maintenance longer than needed.

## Handling Unhealthy Pods During Drains

Sometimes Pods are already unready, leaving the PDB with zero remaining budget. Operators must distinguish protecting healthy Pods from allowing removal of already broken Pods.

The `unhealthyPodEvictionPolicy` field lets you configure how unhealthy Pods are treated during eviction:

| Value | General behavior |
|---|---|
| `IfHealthyBudget` | Default behavior: evicting an unhealthy Pod still checks the budget; if the workload does not currently meet desired healthy counts, eviction may be blocked. |
| `AlwaysAllow` | Permits evicting unhealthy Pods even when the budget is unmet, preventing node drains from getting stuck on already broken Pods. |

Example:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: catalog-api-pdb
  namespace: production
spec:
  minAvailable: 3
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: catalog-api
```

`AlwaysAllow` does not allow evicting healthy Pods beyond the budget; it only adjusts handling of unhealthy Pods. Verify that your Kubernetes version and API server support this field before using it. For stateful workloads, consider whether a NotReady Pod might still be performing writes or holding critical state.

## PDBs and Deployment Rolling Updates Are Separate Mechanisms

Deployments define a RollingUpdate strategy with `maxUnavailable` and `maxSurge`. These two fields control how the Deployment replaces Pods when its Pod template changes. PDBs control voluntary evictions via the Eviction API. They do not substitute for one another.

| Mechanism | Scope | Example operations |
|---|---|---|
| PDB `minAvailable` / `maxUnavailable` | Voluntary evictions sent through the Eviction API. | `kubectl drain`, certain node autoscalers, and eviction-aware maintenance tools. |
| Deployment `maxUnavailable` / `maxSurge` | Rollouts executed by the Deployment controller. | Image updates, Pod template edits, or Deployment spec updates. |
| StatefulSet `updateStrategy` | Pod updates by StatefulSet ordinal and revision. | RollingUpdate with partitions or OnDelete. |
| Readiness probe | Per-Pod serving status. | Removes a Pod from Ready backends when unable to accept traffic. |

Deployment example:

```yaml
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
```

The Deployment can allow up to one unavailable Pod during a rollout and create up to one surge Pod above desired replicas per its strategy. A PDB does not pause a Deployment rollout when `disruptionsAllowed` is 0. To regulate rollouts, configure appropriate `maxUnavailable`, `maxSurge`, readiness, and update policies.

Using a PDB alongside a Deployment remains valuable because node drains can happen during normal runtime. Avoid running both operations concurrently on the same workload: a rollout lowers healthy Pods at the same time a drain draws on the budget. Coordinate release windows and maintenance schedules.

## PDBs and Node Drains

`kubectl drain` prepares a node for maintenance by marking it unschedulable and requesting migration or termination of eligible Pods. Drain normally uses the Eviction API so PDBs are respected. If the budget forbids eviction, the command waits or fails depending on timeouts and cluster state.

Basic drain workflow:

1. Check workloads, Pods, PDBs, and spare resources.
2. Cordon the node to stop new Pods from scheduling onto it.
3. Drain the node via the Eviction API and wait for eligible Pods to leave.
4. Confirm replacement Pods schedule and turn Ready on other nodes.
5. Maintain the node.
6. Uncordon the node after maintenance if it stays in service.

Example commands for an approved maintenance window:

```bash
# Inspect Pods and PDBs before maintenance
kubectl get pods -A -o wide
kubectl get pdb -A

# Mark node unschedulable for new Pods
kubectl cordon worker-03

# Drain while letting the Eviction API honor PDBs
kubectl drain worker-03 --ignore-daemonsets

# After maintenance finishes, allow new Pods on the node again
kubectl uncordon worker-03
```

These commands are operational examples, not commands to run blindly on a cluster. `--ignore-daemonsets` skips DaemonSet-managed Pods because they are bound per node; drain does not delete DaemonSets. If the node hosts Pods using `emptyDir`, drain may require `--delete-emptydir-data`; that flag authorizes deleting ephemeral node-local data and must be evaluated before use.

Do not use `--disable-eviction` routinely to bypass PDBs. That flag skips the Eviction API and can disrupt more Pods than budgeted. Direct Pod deletions or forced node deletions similarly bypass PDB protections.

## Why Does a Drain Get Stuck?

A node drain can stall for several reasons:

- `disruptionsAllowed` is 0 because Ready Pods have reached `desiredHealthy`.
- Replacement Pods cannot schedule due to lack of CPU, memory, or eligible nodes.
- Pods use PVCs that cannot attach to a new node or hit topology limits.
- Readiness probes fail, preventing new Pods from counting as healthy.
- Pods have finalizers or long termination periods.
- Unmanaged Pods or DaemonSet-managed Pods require separate handling rules.
- Another rollout or concurrent outage is reducing healthy Pods simultaneously.

Never immediately lower `minAvailable` just to force a drain through. First determine whether the workload has enough healthy replicas and can be replaced on other nodes. If the cluster lacks capacity, add nodes or relocate lower-priority workloads before continuing.

## PDBs with Autoscalers and Node Pool Maintenance

Cluster Autoscaler or node-pool managers may scale down underutilized nodes. When selecting a node for removal, those tools normally check whether Pods can be moved and respect PDBs via the Eviction API. If a PDB blocks eviction, the node may remain up.

An overly tight PDB can prevent node pools from scaling down even when workloads have plenty of replicas. An overly loose PDB can allow many Pods to leave at once and degrade serving capacity. Design budgets around:

- Minimum replicas needed for normal and peak traffic.
- Number of Pods that can be lost while keeping latency and error rates inside SLOs.
- Ability to spread replicas across nodes and zones.
- Time needed for replacement Pods to schedule, mount volumes, and reach Ready.
- Expected pace of maintenance or node-pool scale-down.
- Reserve resources remaining after removing a node.

PDBs do not create capacity. If a workload runs 3 replicas all on the same node, setting `minAvailable: 2` will not keep the application running if that node fails. Use topology spread or anti-affinity to distribute Pods across nodes/zones while keeping enough spare capacity.

## Designing PDBs for Low-Replica Workloads

With few replicas, each Pod makes up a large share of the budget:

| Replicas | PDB | Outcome |
|---:|---|---|
| 1 | `minAvailable: 1` | No voluntary eviction allowed while healthy; node maintenance may be blocked. |
| 1 | `maxUnavailable: 1` | Allows the single Pod to be disrupted; the service can go down completely during replacement. |
| 2 | `minAvailable: 1` | Allows one Pod to leave if the other Pod is healthy. |
| 2 | `minAvailable: 2` | No voluntary eviction allowed while both Pods are healthy. |
| 3 | `minAvailable: 2` | Allows one Pod to leave at a time when all three Pods are healthy. |

A PDB cannot manufacture availability for a single-replica application. If zero-disruption maintenance is required, scale up replicas, verify data-sharing support, and spread them across failure domains. For databases, understand quorum and replication before choosing disruption bounds; keeping one Pod Ready does not mean the database can still accept writes.

## Coordinating PDBs with Topology and Resources

PDBs govern healthy Pod count, while topology spread and pod anti-affinity govern where Pods run. These two configuration groups must work together:

- `topologySpreadConstraints` distributes replicas across zones or nodes.
- `podAntiAffinity` can keep replicas off the same node.
- `nodeAffinity` and taints/tolerations restrict eligible nodes.
- Resource requests help the scheduler find sufficient capacity for replacements.
- Storage topology and CSI drivers decide whether volumes can attach in new locations.

If remaining nodes lack resources or volumes cannot cross zones, replacement Pods stay unready and PDB budgets never recover. Before maintenance, verify whether workloads can run when a node or zone is lost.

## Inspecting PDBs with kubectl

Check PDBs in a namespace:

```bash
kubectl get pdb -n production
kubectl describe pdb catalog-api-pdb -n production
```

`kubectl describe pdb` shows the selector, min/max settings, healthy count, expected count, and disruptions allowed. When `ALLOWED DISRUPTIONS` is 0, inspect `currentHealthy`, `desiredHealthy`, and unready Pods.

Inspect Pods and events:

```bash
kubectl get pods -n production \
  -l app=catalog-api \
  -o wide

kubectl describe pod <pod-name> -n production

kubectl get events -n production \
  --sort-by=.metadata.creationTimestamp
```

Inspect nodes and capacity:

```bash
kubectl get nodes
kubectl describe node worker-03
kubectl top nodes
kubectl top pods -n production
```

`kubectl top` requires Metrics Server or a compatible metrics pipeline. Live resource usage does not replace resource requests when the scheduler evaluates replacements; check both requests/allocatable and actual utilization.

## Node Maintenance Planning Runbook

A safe maintenance workflow prepares before cordoning or draining:

1. List affected Pods on the node and identify their workload controllers.
2. Check relevant PDBs, selectors, and `disruptionsAllowed`.
3. Confirm current healthy replicas and the SLO-required minimum.
4. Verify remaining nodes have sufficient CPU, memory, Pod slots, and extended resources.
5. Verify topology, affinity, taints/tolerations, and PVC/CSI constraints allow Pod relocation.
6. Avoid concurrent rollouts, scale-downs, or other maintenance on the same workloads.
7. Cordon the node, drain via the Eviction API, and watch replacement Pods turn Ready.
8. If drain blocks, find root cause before editing the PDB or forcing removal.
9. Perform node maintenance, then uncordon or replace the node per plan.
10. Verify Service endpoints, error rates, latency, replica health, and PDB status afterward.

When maintaining multiple nodes, proceed in small batches and wait for budgets to recover before continuing. Never drain multiple nodes simultaneously if they may host replicas of the same workload without verified topology redundancy.

## Common Mistakes

- Assuming PDBs prevent node failures, OOM kills, or every Pod deletion method.
- Using PDBs instead of Deployment `maxUnavailable` for rolling updates.
- Setting `minAvailable` equal to total replicas and then being unable to drain nodes.
- Setting `maxUnavailable` too high, disrupting too many replicas simultaneously.
- Selectors failing to match Pod labels or accidentally matching multiple workloads.
- Running one replica while expecting a PDB to deliver zero-disruption maintenance.
- Lacking spare capacity to schedule replacement Pods.
- Ignoring topology and placing all replicas on the same node or zone.
- Relaxing PDBs or passing `--disable-eviction` without evaluating impact.
- Assuming Pod `Running` means counted as healthy; PDBs rely on Ready status.
- Failing to revisit PDBs after HPA changes replica counts.

## Remember

PodDisruptionBudgets limit voluntary evictions via the Eviction API by enforcing minimum healthy Pods or capping unavailable Pods. `minAvailable` and `maxUnavailable` express two sides of the same target; percentages round up. PDBs do not stop unplanned failures, do not replace Deployment rolling update strategies, and do not create replacement Pods.

Safe node draining and maintenance require accurate selectors, meaningful readiness checks, enough replicas, distributed topology, and spare capacity so replacement Pods reach Ready. Monitor `currentHealthy`, `desiredHealthy`, and `disruptionsAllowed`; if a drain stalls, diagnose scheduling, storage, or readiness before loosening budgets. Execute maintenance in batches and confirm SLOs after each workload move.
