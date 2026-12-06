# Spreading Replicas Across Nodes, Zones, or Failure Domains

When an application has multiple Pods, placing all replicas on the same node or in the same zone can cause all of them to go down together if that domain experiences an outage. Kubernetes provides scheduling mechanisms to distribute Pods across topology domains such as nodes, availability zones, or failure domains defined by the infrastructure organization.

The goal is to reduce the risk of a localized outage taking out every replica of a service. For example, an API with six Pods can be distributed across three availability zones, two Pods per zone, and further spread across nodes within each zone. When one node or zone suffers an outage, replicas in other domains still have a chance to serve traffic.

In Kubernetes, two commonly used mechanisms are **topology spread constraints** and **pod anti-affinity**. Both influence scheduling decisions, but provide different levels of control: topology spread aims for balanced counts across domains, whereas anti-affinity forbids or prefers avoiding placing Pods of the same group in a single domain.

## 1. Failure Domains and Topology Labels

A **failure domain** is a group of resources that can be affected together by a shared outage. A failure domain can be as small as a single server or as large as an infrastructure region.

| Topology level | Example | Outages that can affect it |
| --- | --- | --- |
| Node / host | A physical or virtual machine | Power loss, kernel panic, disk failure, or kubelet failure |
| Rack | Machines in the same rack, switch, or power feed | Switch, power, or rack infrastructure failure |
| Zone | Availability zone within a region | Power, network, or infrastructure service outage in an availability zone |
| Region | Geographic area or cloud region | Broad outage, inter-region connectivity, or regional services |

Kubernetes uses labels on Nodes to represent topology. Some common standard labels:

| Node label | Meaning | Used to spread Pods across |
| --- | --- | --- |
| `kubernetes.io/hostname` | Node name | Different machines |
| `topology.kubernetes.io/zone` | Node's zone | Availability zones |
| `topology.kubernetes.io/region` | Node's region | Regions |
| Custom label, e.g., `topology.example.com/rack` | Organization-defined topology domain | Racks, power zones, or internal failure domains |

Label values must reflect actual infrastructure. If a group of nodes lacks zone or rack labels, the scheduler may not treat those nodes as a valid domain for the corresponding constraint. Check labels before configuring:

```bash
kubectl get nodes -L kubernetes.io/hostname,topology.kubernetes.io/zone,topology.kubernetes.io/region
```

A label name does not create fault tolerance on its own. Two nodes with different zone values are truly independent only if the infrastructure provider guarantees they use independent power, networking, and underlying services. You must understand the failure domain structure of the platform you operate.

## 2. Why Spread Replicas?

Suppose a service has six Pods. If all six Pods sit on a single node, an outage on that node takes down every replica of the service. If the six Pods are split evenly across three zones and multiple nodes, a single node or zone outage is far less likely to take out all replicas.

Example distribution of six Pods across three zones:

| Zone | Concentrated distribution | Balanced distribution |
| --- | ---: | ---: |
| `zone-a` | 6 | 2 |
| `zone-b` | 0 | 2 |
| `zone-c` | 0 | 2 |
| Total | 6 | 6 |

Balanced distribution reduces the blast radius of a single-domain failure. However, it does not guarantee the service keeps running by itself: remaining Pods still need enough CPU, memory, network connectivity, volumes, and capacity to handle traffic after an outage. You must plan spare capacity in the remaining domains ahead of time.

## 3. Topology Spread Constraints

`topologySpreadConstraints` lets you declare how Pods in the same group are distributed across topology domains. The scheduler uses the constraint to evaluate candidate nodes when scheduling new Pods.

Key fields:

| Field | Meaning |
| --- | --- |
| `maxSkew` | Maximum allowed difference in matching Pod counts across eligible topology domains |
| `topologyKey` | Node label defining the topology domain, such as hostname or zone |
| `whenUnsatisfiable` | How to handle placing a Pod on a node if it violates the skew limit |
| `labelSelector` | Selects the group of Pods counted when calculating skew |

Two commonly used values for `whenUnsatisfiable`:

- **`DoNotSchedule`:** hard constraint. The scheduler does not place the Pod on a node if doing so pushes skew past `maxSkew`. Pods may stay `Pending` if no suitable nodes remain.
- **`ScheduleAnyway`:** soft constraint. The scheduler can still place the Pod even if desired balance is not met, while preferring nodes that reduce skew.

`maxSkew` is a positive integer. With `maxSkew: 1`, the goal is to keep the count of selector-matching Pods across eligible domains within at most one Pod of each other after placing the new Pod. Actual outcomes also depend on the set of eligible nodes, available topology domains, and other scheduling constraints.

### Example: Spreading an API Across Zones and Nodes

The following manifest configures a Deployment with six Pods, balanced across zones and preferring spread across nodes:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 6
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: checkout-api
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: api
          image: example.com/commerce/checkout-api:1.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
```

The first constraint enforces distribution across zones with `DoNotSchedule`. If one zone already has more Pods than others, the scheduler avoids placing more Pods there when doing so would exceed `maxSkew`. The second constraint uses hostname with `ScheduleAnyway`, so the scheduler tries to spread Pods across multiple nodes while still allowing co-location if suitable options are scarce.

`labelSelector` must match the labels in the Pod template. If the selector is wrong or does not select the intended group of Pods, the scheduler counts the wrong Pod set for spreading. In the example, both the selector and template use `app: checkout-api`.

### How the Scheduler Applies Constraints

General scheduling flow:

1. The scheduler finds nodes satisfying basic conditions such as resource requests, node affinity, node selector, taints/tolerations, volume limits, and other constraints.
2. The scheduler identifies the topology domains of eligible nodes based on `topologyKey` and Node labels.
3. The scheduler counts Pods matching `labelSelector` in each domain and computes skew assuming the new Pod is placed.
4. With `DoNotSchedule`, nodes violating the constraint are excluded from eligible candidates. With `ScheduleAnyway`, scoring favors nodes that improve balance.
5. The scheduler selects the final node based on the combined scheduling plugins and policies, then binds the Pod to that node.

Topology spread does not override other conditions. A node that helps balance zones will still not be selected if it lacks CPU, fails node affinity, is tainted, or cannot access the required volume.

### Choosing DoNotSchedule or ScheduleAnyway?

| Criterion | `DoNotSchedule` | `ScheduleAnyway` |
| --- | --- | --- |
| Distribution guarantee | Hard per declared constraint | Encourages balance while allowing skew |
| When suitable nodes or domains are lacking | Pods may remain `Pending` | Pods can still be placed in available domains |
| Trade-off | May reduce Pod schedulability during resource shortages | Can produce uneven distribution in adverse scenarios |
| Use when | You need to enforce skew limits to avoid replica concentration | You prioritize keeping Pods running while still encouraging balance |

A common design pattern is using a hard constraint for zones and a soft constraint for hostnames. This prevents packing all replicas into a single zone while keeping the scheduler flexible when some nodes run low on resources.

## 4. Pod Anti-Affinity

Pod anti-affinity lets a Pod avoid other Pods with specific labels within a topology domain. This mechanism fits when you must guarantee replicas do not sit on the same node or want to prefer placing them apart.

There are two ways to declare it:

- **`requiredDuringSchedulingIgnoredDuringExecution`:** hard condition during scheduling. The scheduler does not place the Pod if the topology domain already contains a Pod matching the selector. If nodes are insufficient, some Pods will not be scheduled.
- **`preferredDuringSchedulingIgnoredDuringExecution`:** soft condition. The scheduler prefers nodes avoiding selector-matching Pods, but can pick a violating node if needed.

The `IgnoredDuringExecution` name emphasizes that the condition is evaluated at scheduling time. If topology or labels change after a Pod is running, anti-affinity does not automatically move existing Pods.

### Example: Only One Application Pod per Node

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payment-api
  template:
    metadata:
      labels:
        app: payment-api
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: payment-api
              topologyKey: kubernetes.io/hostname
      containers:
        - name: api
          image: example.com/commerce/payment-api:1.0
          ports:
            - containerPort: 8080
```

With this configuration, the scheduler will not place two Pods labeled `app: payment-api` on the same hostname. If the cluster has only two eligible nodes while the Deployment requests three replicas, the third Pod may stay `Pending`. This enforces the one-Pod-per-node rule at the cost of reduced flexibility when nodes are scarce.

To give the scheduler more flexibility, use `preferredDuringSchedulingIgnoredDuringExecution` with a weight. Anti-affinity then acts as a preference rather than a mandatory requirement.

### Zone-Level Anti-Affinity

You can replace `topologyKey` with `topology.kubernetes.io/zone` to avoid placing selector-matching Pods in the same zone. However, if the replica count exceeds the number of zones, hard zone-level anti-affinity will leave the remaining Pods unschedulable. When distributing many replicas across multiple zones, topology spread is usually more flexible because it allows multiple Pods per zone while bounding skew across zones.

## 5. Comparing Topology Spread, Anti-Affinity, and Node Affinity

These three mechanisms are often used together, yet answer different questions:

| Mechanism | Question | Behavior |
| --- | --- | --- |
| Topology spread constraints | How should Pods of the same group be divided evenly across domains? | Controls Pod count skew between domains |
| Pod anti-affinity | Can this Pod be placed in the same domain as Pods with specific labels? | Forbids or prefers avoiding domains already containing matching Pods |
| Node affinity / nodeSelector | Which kind of node is the Pod allowed or preferred to run on? | Selects nodes by the Node's own labels, e.g., SSD, GPU, OS, or hardware group |

For example, node affinity can require an API to run only on Linux nodes. Topology spread can divide the API across three zones within that Linux node set. Pod anti-affinity can prevent two API replicas from sharing a single hostname. Each condition narrows or ranks the node set for its specific purpose.

Do not stack multiple hard constraints without checking node count, zone count, and available capacity. Combining overly narrow node affinity, mandatory anti-affinity, and hard topology spread can leave the scheduler unable to find any node even when the cluster still has overall CPU.

## 6. Choosing a Topology Domain Matching Fault-Tolerance Goals

Pick `topologyKey` based on the type of outage you want to mitigate:

| Goal | Suggested topologyKey | Notes |
| --- | --- | --- |
| Prevent one machine failure from losing all replicas | `kubernetes.io/hostname` | Requires enough eligible nodes and proper resource capacity |
| Survive an availability zone outage | `topology.kubernetes.io/zone` | Cluster must span multiple zones; zones must be independent infrastructure failure domains |
| Survive a region outage | `topology.kubernetes.io/region` | Suitable when application and data support cross-region latency, connectivity, and operations |
| Survive a rack or power group failure | Custom topology label | Infrastructure must apply labels accurately and consistently across all relevant nodes |

Larger domains offer higher potential fault isolation, at higher cost and complexity. Spreading across regions can increase inter-replica latency, data transfer cost, and quorum complexity. For databases, evaluate leader placement, replication lag, quorum, and write policies before spreading members across regions.

## 7. Combining with Volumes and Stateful Workloads

Pod spreading cannot be separated from storage topology. A PersistentVolume may only attach within a single zone or have specific node constraints. If a StatefulSet needs to attach a PVC already residing in `zone-a`, that Pod cannot freely move to `zone-b` just because topology spread wants balance.

With dynamically provisioned storage, `volumeBindingMode: WaitForFirstConsumer` delays choosing or creating the volume until the scheduler knows where the Pod will run. This lets the provisioner create the volume in a topology compatible with the Pod. This mechanism does not move existing volumes and does not replace data replication design.

Illustrative StorageClass example:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-wait
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
```

The provisioner name above is a placeholder; use the cluster's actual CSI driver. When deploying StatefulSets across multiple zones, confirm that the storage backend supports provisioning volumes in those zones and that the application can recover if one zone loses connectivity.

## 8. Spreading Replicas Does Not Guarantee Availability on Its Own

Topology spread and anti-affinity decide where new Pods are placed. They do not automatically ensure the service retains enough capacity when a failure domain goes down. A fault-tolerant design combines multiple factors:

- **Sufficient replicas:** replica count must match the number of domains to protect. A single Pod cannot exist in multiple zones at once.
- **Spare capacity:** remaining nodes must have enough CPU, memory, and network capacity to absorb load after losing a node or zone.
- **Readiness and Services:** unready Pods should not receive new traffic; Services need endpoints from healthy domains.
- **PodDisruptionBudget (PDB):** limits how many Pods can be disrupted by voluntary disruptions such as node drains. A PDB does not prevent sudden node or zone failures and does not replace topology spread.
- **Application and data:** replicas must coordinate properly, handle retries, and protect data consistency. For databases, understand quorum and replication.
- **Autoscaling and cluster capacity:** HPA can increase Pods, but if nodes have no room, new Pods remain Pending. Cluster Autoscaler or node provisioning must be able to add capacity in the right domains.

For example, three Pods split evenly across three zones can still lose service availability if the application requires a three-member quorum and one zone goes offline. Spreading lowers concentration risk, but does not define quorum rules or application failover policy.

## 9. Behavior When a Domain Fails

Suppose a Deployment has six Pods split two per zone. When `zone-a` loses connectivity, Pods in `zone-b` and `zone-c` can continue serving. The control plane detects unready nodes via heartbeats and cluster policies; the controller can create replacement Pods if desired state requires it.

However, replacement Pods must satisfy constraints. If using `DoNotSchedule` and remaining domains already have Pod counts where placing another would exceed `maxSkew`, new Pods may wait. If using `ScheduleAnyway`, the scheduler can place Pods in domains with remaining resources even if balance is no longer exact.

This is a trade-off between **preserving spread rules** and **placing Pods to restore capacity**. Choose based on service requirements:

- If you never want too many replicas concentrated in one zone, use `DoNotSchedule` and accept potentially fewer replicas during an outage.
- If you prioritize restoring Pod count and accept temporary imbalance, use `ScheduleAnyway`.
- If you must prevent two replicas on the same node, use hostname anti-affinity; ensure the cluster has enough nodes to satisfy target replicas.

Already-running Pods do not move to another node automatically simply because topology changes. The scheduler applies constraints when scheduling new Pods. Rebalancing existing Pods may require a controlled rollout or a separate descheduler tool; relocation must account for disruption and Pod-attached data.

## 10. Diagnosing When Pods Are Not Spread as Expected

When Pods stay `Pending` or replicas cluster in one domain, inspect everything from Node labels to scheduling constraints and selectors.

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Pod `Pending` with `FailedScheduling` | Unsatisfiable hard constraint, insufficient nodes, missing topology labels, or insufficient resources | `kubectl describe pod <pod>`; read events and check node labels |
| Pods concentrated in one zone | Missing constraint, mismatched selector, incomplete zone labels, or only one zone has eligible nodes | `kubectl get nodes -L topology.kubernetes.io/zone`; `kubectl get pods -o wide` |
| Anti-affinity blocks some replicas from scheduling | Eligible nodes or zones fewer than Pods needing placement | Check `requiredDuringSchedulingIgnoredDuringExecution`, node affinity, and available nodes |
| Stateful Pod cannot run in another zone | PVC/PV has fixed topology or volume not yet detached from old node | `kubectl get pvc,pv`; `kubectl describe pod`; inspect StorageClass and CSI events |
| Still unbalanced after adding nodes | Old Pods do not move automatically; new nodes lack labels or fail conditions | Check node labels and decide whether a rollout or descheduler is needed |

Commonly used commands:

```bash
# Check node topology labels
kubectl get nodes -L kubernetes.io/hostname,topology.kubernetes.io/zone,topology.kubernetes.io/region

# View actual Pod placement
kubectl get pods -l app=checkout-api -o wide

# View constraints and events of an unscheduled Pod
kubectl describe pod <pod-name>

# View workloads, storage, and disruption budgets
kubectl get deployments,statefulsets,daemonsets -A
kubectl get pvc,pv
kubectl get poddisruptionbudgets -A
```

When reading `FailedScheduling`, pay attention to messages about topology spread, pod anti-affinity, taints, node affinity, resource requests, and volumes. A Pod can fail placement even if total cluster resources remain, because no single node satisfies all conditions simultaneously.

## 11. Common Misconceptions

- **Topology spread moves running Pods automatically to rebalance:** false. Constraints apply when scheduling Pods; existing Pods do not relocate on their own.
- **`DoNotSchedule` guarantees the service always keeps full replicas:** false. It can hold Pods in `Pending` if the declared distribution cannot be met.
- **`ScheduleAnyway` guarantees equal Pod counts in every domain:** false. It is a scoring preference, not a mandatory condition.
- **Pod anti-affinity and topology spread are identical:** false. Anti-affinity avoids or forbids co-location with selector-matching Pods; topology spread bounds count skew across domains.
- **Node affinity is for spreading replicas:** node affinity picks which node types are allowed or preferred; it does not directly balance Pod counts across domains.
- **PDB replaces topology spread:** false. PDB bounds voluntary disruptions; topology spread and anti-affinity control placement at scheduling time.
- **Different zone labels mean all infrastructure is completely independent:** false. Verify the provider's actual failure domains and shared dependencies.
- **Having multiple replicas automatically survives a zone outage:** false if replicas sit in the same zone, spare capacity is missing, or the application cannot tolerate member loss.

## Self-Check

**Scenario 1:** A Deployment has six replicas in a three-zone cluster. You want Pod counts across zones to differ by at most one. Choose the appropriate `topologyKey`, `maxSkew`, and `whenUnsatisfiable`.

**Scenario 2:** An application has three replicas, but the cluster has only two eligible nodes. Hard hostname pod anti-affinity is declared. What can happen and why?

**Scenario 3:** A StatefulSet has Pod `db-1` with a PVC attachable only in `zone-a`. Topology spread calls for the Pod in `zone-b`. Why might the Pod fail to schedule?

**Scenario 4:** After adding a new node in `zone-c`, existing Pods remain concentrated in `zone-a` and `zone-b`. Why does the scheduler not move them to the new node automatically?

Suggested answers:

1. Use `topologyKey: topology.kubernetes.io/zone`, `maxSkew: 1`, and `whenUnsatisfiable: DoNotSchedule` if a hard rule is required; use `ScheduleAnyway` if placing the Pod takes precedence even when distribution skews.
2. Two Pods can be placed on the two nodes, while the third Pod remains `Pending` because no node satisfies non-co-location with existing Pods.
3. The scheduler must satisfy both topology constraints and volume node/zone constraints. If the volume only attaches in `zone-a`, nodes in `zone-b` cannot satisfy the storage requirement.
4. The scheduler only selects nodes for unassigned Pods. Running Pods do not move automatically when topology changes; a controlled rebalancing process is needed if redistribution is desired.

When spreading replicas, start from the failure domain you want to protect, verify topology labels accurately reflect infrastructure, and then choose topology spread or anti-affinity with appropriate strictness. Scheduling outcomes are only part of availability; spare capacity, storage, discovery, and application resilience must also align with the same goal.
