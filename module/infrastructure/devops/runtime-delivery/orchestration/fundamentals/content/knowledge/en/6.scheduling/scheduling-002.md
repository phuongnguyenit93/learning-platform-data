# Distinguishing Hard Constraints from Soft Preferences in Placement

When Kubernetes schedules a Pod, the scheduler must choose a node that meets the workload's requirements and fits the cluster's resource state. Some conditions are hard boundaries: if a node does not satisfy them, the Pod cannot be placed there. Other desires are only preferences: the scheduler tries to choose a better-matching node, but can pick another option if needed.

Distinguishing **hard constraints** from **soft preferences** helps designers control where workloads run while keeping resource utilization flexible. Turning every desire into a hard constraint can leave Pods Pending even when the cluster still has resources. Using only preferences for a safety or compliance requirement lets the scheduler choose a placement that fails to meet that goal.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners study scheduling as part of maintaining desired state on the cluster. Placement choices affect replica spreading, dedicated node usage, volume attachment, self-healing, and autoscaling. This lesson focuses on how Kubernetes applies hard constraints and preferences when choosing Pod placement.

## 1. How Do Hard Constraints and Soft Preferences Differ?

A **hard constraint** defines the set of valid nodes. If a node violates any mandatory condition, the scheduler removes that node from the candidate list. If no valid nodes remain, the Pod cannot be scheduled yet and typically remains Pending with reasons recorded in Events.

A **soft preference** expresses the designer's degree of preference. The scheduler favors nodes satisfying that preference when ranking valid nodes. If no node meets the preference, the scheduler can still choose another node as long as that node passes all hard constraints.

For example, requiring an API to run on Linux is a hard constraint. The operations team preferring to run the API in zone-a for lower database latency is a preference. If zone-a runs out of resources while zone-b still meets all hard requirements, the scheduler can select zone-b.

| Aspect | Hard constraint | Preference |
|---|---|---|
| Goal | Define nodes permitted to run the Pod | Rank better-suited nodes higher |
| When unmet | Node is eliminated from candidates | Node receives a lower score or no bonus score |
| Result when no node matches | Pod may stay Pending | Scheduler can still pick another valid node |
| Example | Must run on Linux; must have GPU; must not share a node with another workload | Prefer zone-a; prefer SSD nodes; prefer spreading replicas |
| Common Kubernetes expressions | required, selector, DoNotSchedule, resource fit | preferred, ScheduleAnyway, scoring |

The scheduler does not treat a preference as permission to violate a hard constraint. A node with a high preference score is still eliminated if it fails mandatory conditions.

## 2. What Steps Does the Scheduler Follow to Select a Node?

At a high level, the scheduler processes an unassigned Pod in two main phases:

1. **Filter:** removes nodes that fail mandatory conditions. Conditions can include resources, node selector, node affinity, taints/tolerations, volume requirements, occupied ports, and other constraints.
2. **Score:** scores the remaining nodes based on preference criteria. The scheduler picks the highest-ranked node according to active plugins and weights.

Simplified diagram:

~~~mermaid
flowchart TD
    A["Unassigned Pod"] --> B["Read requirements and cluster state"]
    B --> C["Filter: remove nodes violating hard constraints"]
    C --> D{"Valid nodes remaining?"}
    D -->|No| E["Pod Pending; record scheduling reason"]
    D -->|Yes| F["Score: evaluate preferences and policies"]
    F --> G["Select best-matching node"]
    G --> H["Bind Pod to node"]
    H --> I["Kubelet on node accepts Pod"]
~~~

This is a high-level model. The actual scheduler has extension points and plugins for various phases such as PreFilter, Filter, PreScore, Score, Reserve, Permit, PreBind, and Bind. A single plugin can participate in multiple phases. However, the key rule to remember is that hard constraints decide whether a node is valid, while scores help choose among valid nodes.

The scheduler only decides which node the Pod is assigned to. The kubelet and container runtime on the node continue preparing volumes, pulling images, and starting containers. A successfully bound Pod does not mean the application is Ready yet.

## 3. Ways to Declare Hard Constraints

### nodeSelector: Selecting Nodes by Label

nodeSelector is a simple way to require that a Pod only run on nodes having all declared key/value pairs. This is a hard constraint.

~~~yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
    nodepool: general
~~~

The Pod is only compatible with nodes having both kubernetes.io/os=linux and nodepool=general labels. If either label is missing or its value does not match, the node is eliminated.

nodeSelector is easy to read and fits simple requirements. When you need to express multiple choices, negation, or logical combinations, node affinity is more flexible.

### required node affinity: Label Conditions with Logic

nodeAffinity allows describing more complex conditions than nodeSelector. The requiredDuringSchedulingIgnoredDuringExecution field creates a mandatory condition when the scheduler chooses a node.

~~~yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: kubernetes.io/os
                operator: In
                values:
                  - linux
              - key: nodepool
                operator: In
                values:
                  - general
                  - compute
~~~

In node affinity:

- matchExpressions within the same nodeSelectorTerm are combined with AND.
- Multiple nodeSelectorTerms are combined with OR.
- In requires the label value to be in the list.
- NotIn excludes nodes whose value is in the list.
- Exists requires the label to exist.
- DoesNotExist requires the label not to exist.
- Gt and Lt compare an integer label value against a declared threshold.

The example above requires nodes running Linux and belonging to the general or compute nodepool. If you want a node in general or compute rather than requiring both at once, you can use a single In expression with two values as shown above.

The field name requiredDuringSchedulingIgnoredDuringExecution has two parts of meaning:

- DuringScheduling: the condition is evaluated when the scheduler picks a node.
- IgnoredDuringExecution: if node labels change after the Pod is already running, Kubernetes does not automatically evict the Pod solely because the node affinity condition is no longer true.

If a workload must continue satisfying policies after starting, the operations team needs label change management and appropriate lifecycle controls. A hard constraint at scheduling time does not automatically act as continuous eviction.

### Pod affinity and pod anti-affinity

node affinity checks node labels. Pod affinity and pod anti-affinity evaluate a Pod's placement relative to other Pods based on labels and topology.

- **Pod affinity:** requires or prefers placing a Pod close to Pods with matching labels. For example, placing a worker near a cache to reduce network latency.
- **Pod anti-affinity:** requires or prefers placing a Pod away from Pods with matching labels. For example, spreading replicas of an API to reduce the blast radius when a node fails.

Pod affinity can be declared as requiredDuringSchedulingIgnoredDuringExecution or preferredDuringSchedulingIgnoredDuringExecution. Pod anti-affinity has the same two forms.

For example, a hard requirement not to place two replicas labeled app=payments on the same node:

~~~yaml
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: payments
          topologyKey: kubernetes.io/hostname
~~~

topologyKey defines the topology domain used to compare placement. With kubernetes.io/hostname, Pods are separated by node. With topology.kubernetes.io/zone, the condition is evaluated by zone.

A hard anti-affinity rule can sharply shrink the set of valid nodes. For example, if three replicas must sit on three distinct nodes but the cluster only has two eligible nodes, at least one Pod will stay Pending. This can happen even when total cluster CPU and memory are still sufficient.

Pod affinity/anti-affinity also supports specifying namespaces applied to matched Pods. When designing selectors and namespaces, check the exact scope of objects participating in the condition; an overly broad selector can prevent the scheduler from finding any placement.

### Topology spread constraints

Topology spread constraints control how Pods are distributed across topology domains such as nodes, zones, or racks. The whenUnsatisfiable field decides how to handle cases where maintaining the desired spread is impossible:

- DoNotSchedule: the spread condition is enforced as a hard constraint; Pods can stay Pending if maxSkew cannot be maintained.
- ScheduleAnyway: the scheduler can still place the Pod, while preferring nodes that improve distribution balance.

Example:

~~~yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: payments
~~~

maxSkew limits the difference in matching Pod counts across topology domains as calculated by Kubernetes. topologyKey specifies the label used to partition domains. labelSelector selects the group of Pods counted in the distribution calculation.

If the goal is to encourage spreading while still using available nodes when the cluster is imbalanced, ScheduleAnyway is usually more flexible. If distribution is an availability or compliance requirement, DoNotSchedule may be appropriate, accepting that Pods can stay Pending when topology domains are insufficient.

## 4. Ways to Declare Preferences

### preferred node affinity

preferredDuringSchedulingIgnoredDuringExecution expresses node preferences. Each preference has a weight from 1 to 100 and a node selector term.

~~~yaml
spec:
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values:
                  - zone-a
        - weight: 30
          preference:
            matchExpressions:
              - key: nodepool
                operator: In
                values:
                  - compute
~~~

The scheduler adds points for matching preferences and combines them with scores from other plugins. A larger weight indicates greater importance within the node affinity plugin, but it is not a probability and does not guarantee that node is always chosen. Nodes still must pass all hard constraints and may be ranked by other criteria such as resources, topology, or scheduler policy.

If zone-a has no valid nodes, the Pod can still be placed in another zone. That is the core difference between preference and required affinity.

### preferred pod affinity and anti-affinity

You can use preferred pod anti-affinity to encourage replica spreading rather than forcing every replica onto a separate node.

~~~yaml
spec:
  affinity:
    podAntiAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 90
          podAffinityTerm:
            labelSelector:
              matchLabels:
                app: payments
            topologyKey: kubernetes.io/hostname
~~~

If enough nodes exist, the scheduler typically prefers placing payments Pods on different nodes. If the cluster only has one eligible node left, the scheduler can still place another replica there rather than leaving the Pod Pending solely for the sake of spreading.

### ScheduleAnyway in topology spread

When using topologySpreadConstraints with whenUnsatisfiable: ScheduleAnyway, the scheduler tries to choose nodes that reduce distribution skew without rejecting the Pod if maxSkew cannot be met. This is a way to express a topology spreading preference.

## 5. Taints and Tolerations: Controlling Which Nodes Accept Pods

Taints and tolerations are often used alongside node affinity, but have distinct semantics:

- **Taint** is placed on a node to mark that the node should not accept Pods lacking a matching toleration.
- **Toleration** is placed on a Pod to allow the Pod to accept a matching taint.

Key point: a toleration only allows a Pod to be considered on a tainted node; a toleration does not attract the Pod to that node on its own. To make a Pod prefer or require running on dedicated nodes, combine tolerations with node affinity or nodeSelector.

Three common effects:

| Effect | Behavior |
|---|---|
| NoSchedule | Do not schedule new Pods onto the node if the Pod lacks a matching toleration |
| PreferNoSchedule | Try to avoid the node for Pods not tolerating the taint, though scheduling can still proceed if needed |
| NoExecute | Do not schedule new Pods and may evict running Pods if they do not tolerate the taint |

For example, a dedicated node has taint workload=batch:NoSchedule. A batch Pod needs to declare:

~~~yaml
spec:
  tolerations:
    - key: workload
      operator: Equal
      value: batch
      effect: NoSchedule
~~~

This Pod can be considered on nodes with the matching taint. However, if the Pod has no nodeSelector or node affinity, the scheduler has no reason to pick only batch nodes; it can still run on an untainted node.

With NoExecute, a toleration can include tolerationSeconds to specify how long a Pod may remain after the taint appears. After that duration, the Pod may be evicted if the taint remains and no other matching toleration applies.

## 6. Combined Example: Requiring OS, Preferring Zone, and Allowing Dedicated Nodes

Suppose an API needs to:

- Run only on Linux nodes.
- Prefer zone-a to reduce latency.
- Try to spread replicas across zones.
- Be allowed to run on dedicated nodes carrying taint workload=api.
- Request minimum resources so the scheduler can evaluate fit.

A Pod template can declare:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments
  template:
    metadata:
      labels:
        app: payments
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: kubernetes.io/os
                    operator: In
                    values:
                      - linux
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 80
              preference:
                matchExpressions:
                  - key: topology.kubernetes.io/zone
                    operator: In
                    values:
                      - zone-a
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 90
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: payments
                topologyKey: kubernetes.io/hostname
      tolerations:
        - key: workload
          operator: Equal
          value: api
          effect: NoSchedule
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: payments
      containers:
        - name: payments
          image: example/payments:2.0
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
~~~

In the example:

- Non-Linux nodes are filtered out by required node affinity.
- Nodes in zone-a receive preference bonus points, though other zones can still be selected.
- Pod anti-affinity prefers spreading replicas by hostname.
- The toleration allows the Pod to run on nodes carrying taint workload=api:NoSchedule.
- Topology spread with ScheduleAnyway encourages balanced Pod distribution across zones.
- CPU and memory requests participate in node resource fit checks.

If the real requirement is that each replica must be in a different zone, change topology spread to DoNotSchedule and verify that the cluster has enough eligible zones/nodes. If the API must strictly never run on non-dedicated nodes, add appropriate placement constraints and ensure nodes are consistently labeled and tainted. A toleration alone does not enforce running on dedicated nodes.

## 7. Implicit Conditions Can Also Filter Out Nodes

A Pod can stay Pending even if its manifest declares no node affinity or taints. The scheduler also checks many other conditions:

**CPU and memory requests.** The scheduler uses requests to evaluate whether a node has sufficient allocatable resources for the Pod. CPU/memory limits do not replace requests in standard fit calculations. A node with low actual usage whose allocatable capacity is already claimed by other Pods' requests can still be filtered out.

**Extended resources.** Workloads requesting GPUs or other extended resources can only run on nodes advertising those resources with sufficient available quantity.

**Volumes and storage topology.** PersistentVolumes can have node affinity, zone, or topology constraints. A Pod needing to attach a volume may only run on a matching set of nodes. A StorageClass with volumeBindingMode WaitForFirstConsumer allows volume binding/provisioning to wait until Pod placement is evaluated.

**hostPort.** If a Pod requests a hostPort already used on a node, that node may no longer be eligible.

**Pod density and allocatable.** Nodes have Pod count limits and allocatable resource caps. Having spare CPU does not mean a node has room for another Pod.

**Node conditions and system-managed taints.** NotReady, memory pressure, disk pressure, or PID pressure nodes can carry taints causing the scheduler to avoid or exclude them depending on effect and tolerations.

Therefore, do not look only at node affinity when investigating Pending. Read the FailedScheduling reason and inspect resource, volume, and node state.

## 8. Consequences of Choosing Overly Strict Hard Constraints

Hard constraints clarify requirements, but every added condition narrows the valid node set. When multiple conditions are combined, the valid node set is the intersection of all constraint sets.

For example:

- node must belong to zone-a;
- node must have label nodepool=gpu;
- Pod must avoid nodes already running another Pod of the same app;
- node must have 4 CPU and 16 GiB memory available;
- volume must be attachable in the matching topology.

If no node satisfies all conditions simultaneously, the Pod staying Pending is the intended result of the configuration. The scheduler cannot ignore hard constraints just because the application needs to run.

Some consequences to consider:

- **Reduced resource utilization:** idle nodes outside the valid set cannot accept the Pod.
- **Reduced self-healing:** after a node failure, a replacement Pod may fail to find another node meeting all conditions.
- **Blocked rollouts:** hard anti-affinity or hard maxSkew can prevent new replicas from scheduling while old replicas still occupy positions.
- **Autoscaler cannot solve every constraint:** an autoscaler can only scale node groups matching its requirements and configuration. If no node group satisfies the needed labels, taints, resources, or topology, adding generic nodes will not necessarily make the Pod schedulable.

Before using a hard constraint, ask whether the requirement is truly mandatory in all scenarios or merely an optimization goal. If it is a goal, soft preferences usually give the cluster more options.

## 9. Choosing Constraint Types by Goal

| Goal | Appropriate declaration | Notes |
|---|---|---|
| Run only on Linux | nodeSelector or required node affinity | Mandatory condition |
| Run only on GPU nodes | required node affinity or GPU extended resource request | Also check available GPU resources |
| Prefer zone close to dependencies | preferred node affinity | Scheduler can choose another zone if needed |
| Require replicas on distinct nodes | required pod anti-affinity with hostname topology | Can leave replicas Pending when nodes are scarce |
| Prefer spreading replicas across nodes | preferred pod anti-affinity | Can still co-locate when cluster options are limited |
| Enforce replica skew limit across zones | topology spread with DoNotSchedule | Requires sufficient topology domains and valid nodes |
| Prefer balancing replicas across zones | topology spread with ScheduleAnyway | Can schedule even if distribution is not yet optimal |
| Allow workload on dedicated nodes | toleration matching taint | Toleration does not attract the Pod to that node |
| Run only on dedicated nodes | toleration combined with required node affinity/selector | Manage labels and taints consistently |

## 10. Diagnosing Pending Pods Caused by Scheduling

When a Pod is Pending, start with the reason recorded by the scheduler:

~~~bash
kubectl get pods -o wide
kubectl describe pod <pod-name>
kubectl get events --sort-by=.metadata.creationTimestamp
~~~

In Events, FailedScheduling messages usually indicate one or more causes such as nodes not matching node affinity, untolerated taints, insufficient CPU/memory, unavailable hostPort, or incompatible volumes.

Next, inspect node labels and taints:

~~~bash
kubectl get nodes --show-labels
kubectl get nodes -L kubernetes.io/os,topology.kubernetes.io/zone,nodepool
kubectl describe node <node-name>
~~~

Compare exact keys, operators, and values in selectors/affinity against node labels. Also verify whether nodes carry matching taints and whether the Pod has tolerations with exact key, value, operator, and effect.

Check resources:

~~~bash
kubectl describe node <node-name>
kubectl get pods -A -o wide
~~~

Read Allocatable, allocated requests, and Pod count limits. Do not substitute current CPU consumption for the scheduler's request-based calculation.

Check PVCs and volume topology:

~~~bash
kubectl get pvc
kubectl describe pvc <claim-name>
kubectl get pv
~~~

If Pod affinity or topology spread is present, verify that selectors match the intended Pods, topologyKey exists on relevant nodes, and enough domains exist. If using hard anti-affinity, confirm dedicated nodes remain for new replicas.

Once the root cause is confirmed, fix the proper configuration layer:

- If node labels are wrong, fix the labeling process or selector according to actual requirements.
- If hard constraints are too tight, consider turning desires into preferences when business rules allow.
- If resources are insufficient, adjust requests, rebalance workloads, or scale the appropriate node pool.
- If taint/toleration mismatches exist, confirm whether the Pod is actually allowed on that node before updating policy.
- If volumes are topology-constrained, choose a compatible StorageClass and placement.

Do not strip affinity, tolerations, or taints en masse just to get a Pod running. Those fields may be protecting resource boundaries, availability, or isolation requirements.

## 11. Common Misconceptions

**"preferred means the scheduler must pick that node if it has free space."** Preferred only contributes to ranking scores. The node must still pass hard constraints and can lose on total score to another node.

**"requiredDuringSchedulingIgnoredDuringExecution will evict Pods if node labels change."** This condition is evaluated at scheduling time. IgnoredDuringExecution means subsequent label changes do not automatically trigger Pod eviction.

**"A toleration attracts Pods to a tainted node."** A toleration only lets a Pod tolerate a matching taint. Node affinity or nodeSelector is required if you want to mandate or prefer that node.

**"Pod anti-affinity always improves availability."** Hard anti-affinity can block new replicas from scheduling when eligible nodes are insufficient. Isolation goals must be balanced against recovery and scaling needs.

**"Available actual CPU means the scheduler can place the Pod."** The scheduler evaluates requests, allocatable, Pod limits, volumes, and many other conditions. Low instantaneous CPU usage does not guarantee the node still has scheduling capacity.

**"The autoscaler will create nodes to satisfy every requirement."** The autoscaler depends on existing node groups and configurations. It cannot invent a new node type if infrastructure has not defined a suitable node group.

## 12. Self-Check

1. A Pod must run on Linux but merely prefers zone-a. Which field should be used for each requirement? What happens if zone-a runs out of resources?
2. A Pod has a toleration for taint workload=batch:NoSchedule but no node affinity. Is the Pod guaranteed to be placed on batch nodes? Explain.
3. A cluster has two eligible nodes, while a Deployment has three replicas and required pod anti-affinity by hostname. What can happen to the third replica?
4. How does topologySpreadConstraints using DoNotSchedule differ from ScheduleAnyway when the cluster is imbalanced across zones?
5. Why can a Pod remain Pending even when nodes show low CPU utilization?
6. A node's labels change after a Pod is already running. Does requiredDuringSchedulingIgnoredDuringExecution automatically evict the Pod?
7. When Events report FailedScheduling due to volume topology, which objects and attributes should you inspect?

By distinguishing hard constraints from soft preferences, learners can design clear placement rules, preserve OS, resource, and isolation requirements, and give the scheduler enough flexibility to utilize the cluster. This forms the foundation for resolving Pending Pods, planning capacity growth, and keeping workloads stable when nodes or topology change.
