# Filtering Unsuitable Nodes Before Scoring Remaining Candidates

When a Pod has not yet been assigned to a node, the Kubernetes Scheduler must choose a node capable of running that Pod. Selection is not simply a matter of finding the node with the most free CPU or memory. The scheduler must evaluate resource requests, node labels, taints and tolerations, inter-Pod relationships, topology constraints, volumes, and many other conditions.

The selection process has two major steps: **Filter** to eliminate nodes failing mandatory conditions, followed by **Score** on the remaining nodes to prioritize better-suited placements. Distinguishing these two steps helps design workloads intentionally and understand why a Pod can remain `Pending` even when the cluster still has nodes.

## How Does the Scheduler Select a Node?

The scheduler watches unassigned Pods through the API server. When it processes a Pod, the scheduler gathers cluster state and Pod requirements, determines the set of feasible nodes, and then evaluates those nodes.

High-level workflow:

1. **Dequeue Pod:** the scheduler picks a Pod waiting to be scheduled. Priority can affect the order in which Pods are processed.
2. **Filter:** checks each node against mandatory conditions; nodes failing any condition are eliminated.
3. **Score:** computes scores for nodes that passed Filter based on preference criteria.
4. **Select node:** the scheduler selects the node with the highest combined score among feasible nodes.
5. **Bind:** the scheduler records the target node on the Pod via the API server. The kubelet on that node then prepares and runs the Pod.

```mermaid
flowchart TD
    A[Pod waiting to be scheduled] --> B[Read Pod requirements and cluster state]
    B --> C[Filter: check mandatory conditions on each node]
    C --> D{Feasible nodes available?}
    D -->|No| E[Pod remains Pending; record FailedScheduling event]
    D -->|Yes| F[Score: score remaining nodes]
    F --> G[Select node with highest combined score]
    G --> H[Bind Pod to node via API server]
    H --> I[Kubelet on node receives Pod and executes]
    E --> J[Wait for changes or next scheduling attempt]
    J --> C
```

Filter answers the question "does this node satisfy every mandatory condition?". Score answers "among qualifying nodes, which node fits the preferences better?". Score cannot rescue a node that was already eliminated in Filter. A node with plenty of free resources will still not be selected if it fails a Pod's hard constraint.

## Filter Step: Eliminating Unsuitable Nodes

Filter applies resource and constraint checks. A node is considered feasible only when it passes every applicable mandatory check.

### Available Allocatable Resources

The scheduler evaluates the resources requested by the Pod against remaining `allocatable` capacity on the node. Common resource types include CPU, memory, ephemeral storage, and extended resources such as GPUs. A Pod can also carry overhead from its runtime class configuration.

For example, a node has 8 CPU and 16 GiB RAM, while existing Pods already request 7 CPU and 14 GiB RAM in total. A new Pod requesting 2 CPU and 4 GiB RAM will not fit, even if actual CPU usage at that moment is low.

The scheduler relies primarily on declared **requests**, not instantaneous CPU or memory usage, and does not treat `limits` as reserved capacity. Therefore, declaring requests too low can cause the scheduler to pack too many Pods onto a node; declaring them too high can lock up capacity and make Pods difficult to schedule.

```yaml
resources:
  requests:
    cpu: "1500m"
    memory: "2Gi"
  limits:
    cpu: "2"
    memory: "3Gi"
```

In the example, the scheduler uses `1500m` CPU and `2Gi` memory requests to evaluate Pod placement capacity. Limits enforce runtime execution bounds through container resource controls.

### Node Selector and Required Node Affinity

Nodes can carry labels describing region, machine type, CPU architecture, or intended purpose. Pods can require nodes with matching labels.

`nodeSelector` is a simple way to require nodes to have all declared key/value pairs:

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
    workload-tier: general
```

The Pod only fits nodes having both labels above. If no node satisfies this, the Pod will not be scheduled.

`nodeAffinity` offers more flexible expressions. `requiredDuringSchedulingIgnoredDuringExecution` sets mandatory scheduling conditions; `preferredDuringSchedulingIgnoredDuringExecution` describes soft preferences.

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/arch
              operator: In
              values:
                - amd64
            - key: workload-tier
              operator: In
              values:
                - general
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
```

In `nodeSelectorTerms`, conditions within a single term are combined with AND; multiple terms are combined with OR. If both `nodeSelector` and required node affinity are declared, both must be satisfied. A preference weight ranges from 1 to 100 and affects priority only, without creating a hard constraint.

The `IgnoredDuringExecution` name emphasizes that Kubernetes evaluates this condition at scheduling time. If node labels change after the Pod is running, this affinity type alone does not automatically remove the Pod from the node.

### Taints and Tolerations

Taints are placed on nodes to restrict unsuitable Pods. A Pod needs a corresponding toleration to pass the taint check.

Three common effects:

| Effect | Impact |
|---|---|
| `NoSchedule` | Do not schedule new Pods if the Pod does not tolerate the taint. |
| `PreferNoSchedule` | Try to avoid the node when alternatives exist; this is a soft preference signal. |
| `NoExecute` | Prevents untolerated Pods from being scheduled and can cause running Pods to be evicted from the node. A toleration can bound survival duration using `tolerationSeconds`. |

For example, nodes dedicated to batch workloads carry taint `dedicated=batch:NoSchedule`. A batch Pod can declare:

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: batch
      effect: NoSchedule
```

A toleration only permits a Pod to be placed onto a node with the matching taint. It does not force the scheduler to choose that node. If you want a Pod to run only on batch nodes, combine the toleration with a node selector or node affinity to express that intent accurately.

### Inter-Pod Relationships and Topology

A workload may require Pods to be placed close together to reduce latency, or avoid placing all replicas in the same node/zone to increase fault tolerance.

- **Pod affinity** prefers or requires placing a Pod near Pods with matching labels in the same topology domain.
- **Pod anti-affinity** prefers or requires avoiding placement near Pods with matching labels.
- **Topology spread constraints** control how Pods are distributed across domains such as node, zone, or region.

For example, avoiding two replicas of the same application on one node:

```yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: api
        topologyKey: kubernetes.io/hostname
```

This condition can prevent Pods from scheduling if the cluster lacks enough qualifying nodes. Mandatory anti-affinity increases fault isolation but also reduces flexibility when resources are tight.

Topology spread constraints allow setting a skew limit across domains:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: api
```

With `DoNotSchedule`, if placing the Pod would exceed the skew limit, the node can be eliminated in Filter. With `ScheduleAnyway`, the scheduler can still place the Pod while favoring nodes that improve distribution balance. Topology labels must exist consistently across evaluated nodes; missing labels can yield unexpected results.

### Volumes and Storage Constraints

Pods using a PersistentVolumeClaim can be constrained by the PersistentVolume's location, StorageClass, or CSI driver topology. For instance, a volume belonging to one zone may only attach to nodes in that zone. The scheduler must factor in these limits when selecting a node.

With a StorageClass using `volumeBindingMode: WaitForFirstConsumer`, volume binding or provisioning is delayed until a Pod consumes it. This lets storage decisions coordinate with Pod placement rather than provisioning a volume in an unsuitable zone before the scheduler chooses a node.

If a Pod cannot be scheduled due to volumes, check whether the PVC is `Bound`, the StorageClass, topology, and Pod/PVC events. A node with plenty of CPU and memory can still be eliminated if it cannot use the volume the Pod requires.

### Other Conditions

The scheduler can also evaluate nodes marked `unschedulable`, occupied `hostPort`s, Pod count limits per node, device requests, or custom plugins. `nodeName` is a special case: when a Pod specifies `spec.nodeName` directly, the Pod is assigned to that node without going through the scheduler's normal node selection process. This bypasses many scheduling checks and is generally unsuitable as a replacement for standard scheduling.

## Score Step: Evaluating Remaining Feasible Nodes

After Filter, the scheduler only scores nodes that passed mandatory conditions. Score plugins can consider resource utilization, proximity to related Pods, topology, locally cached images, and other configured preferences.

Each plugin can return a score on a normalized scale; the scheduler combines plugin scores according to weights configured in the scheduler profile. Nodes with higher total scores are preferred. Default plugins and weights can vary across Kubernetes versions and cluster configurations.

Some common scoring criteria:

| Scoring criterion | Meaning |
|---|---|
| NodeResourcesFit | Evaluates resource fit using strategies such as `LeastAllocated`, `MostAllocated`, or `RequestedToCapacityRatio`. |
| ImageLocality | Favors nodes that already have part or all of the required image cached, reducing pull time. |
| NodeAffinity | Boosts scores for nodes satisfying soft preferences in node affinity. |
| PodTopologySpread | Prefers nodes that distribute Pods more evenly across topology domains. |
| InterPodAffinity | Evaluates fit against soft Pod affinity/anti-affinity preferences. |
| TaintToleration | Can account for taints with `PreferNoSchedule` effect as a preference factor. |

### Score Comparison Example

Suppose three nodes A, B, and C all pass Filter. The scheduler profile uses criteria favoring resources, image locality, and topology spread. The table below illustrates normalized plugin scores and weighted total scores; these are hypothetical numbers to explain the calculation, not Kubernetes defaults.

| Node | Resources (weight 2) | Image locality (weight 1) | Topology spread (weight 2) | Total score |
|---|---:|---:|---:|---:|
| A | 70 | 100 | 40 | 320 |
| B | 80 | 40 | 90 | 380 |
| C | 60 | 70 | 70 | 330 |

Total score is computed as the sum of each plugin score multiplied by its corresponding weight. Node B has the highest score and is preferred, even though the image is not as fully cached as on node A. This shows the outcome depends on scheduler profile goals and weights; there is no simple rule that the node with the most free resources or a cached image always wins.

If two nodes tie on total score, the scheduler can choose among the highest-scoring nodes according to its selection mechanism. Do not rely on node list ordering to predict long-term placement.

## Combining Hard Constraints and Soft Preferences

A well-designed scheduling configuration clearly separates mandatory conditions from preferences. Overusing hard constraints shrinks the feasible node set; using soft preferences for mandatory conditions can let workloads run in non-compliant locations.

The example below requires the Pod to run on Linux, belong to the general workload node group, have sufficient resources, while preferring zone `zone-a` and spreading replicas across zones:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-example
  labels:
    app: api-example
spec:
  nodeSelector:
    kubernetes.io/os: linux
    workload-tier: general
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
  tolerations:
    - key: dedicated
      operator: Equal
      value: general
      effect: NoSchedule
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: ScheduleAnyway
      labelSelector:
        matchLabels:
          app: api-example
  containers:
    - name: api
      image: registry.example.com/team/api:v1.0.0
      resources:
        requests:
          cpu: "500m"
          memory: "512Mi"
        limits:
          cpu: "1"
          memory: "1Gi"
```

In this example, `nodeSelector` is a mandatory condition; the toleration allows the Pod to run on nodes with taint `dedicated=general:NoSchedule`; node affinity and topology spread provide soft preferences. The Pod still needs a node with enough CPU/memory requests and passing all other scheduler checks.

## Priority and Preemption When No Node Fits

If Filter finds no feasible node, the scheduler can run the `PostFilter` step. Preemption can consider evicting lower-priority Pods on a node to make room for a higher-priority Pod. This only helps if removing those Pods actually makes the node feasible.

Preemption cannot solve every cause. It cannot create missing labels, remove taints the Pod does not tolerate, alter volume requirements, or make an impossible topology constraint valid. Victim selection also considers PriorityClass and factors like PodDisruptionBudget, though PDB should not be treated as an absolute guarantee against preemption disruption.

Priority affects processing order and can participate in preemption; it does not bypass Filter or guarantee placement on a desired node. If the cluster has no node meeting hard constraints, raising priority will not make a suitable placement appear.

## Why Does a Pod Stay Pending Even When the Cluster Has Resources?

`FailedScheduling` messages typically list one or more reasons why nodes were filtered out. Common cases include:

- `Insufficient cpu` or `Insufficient memory`: total requests already occupy remaining allocatable capacity.
- `node(s) didn't match Pod's node affinity/selector`: node labels fail node selector or required node affinity.
- `node(s) had untolerated taint`: Pod lacks a matching toleration.
- Pod affinity/anti-affinity or topology spread constraints cannot be satisfied.
- Unbound PVC, zone-incompatible volume, or CSI not ready.
- Node marked unschedulable or at Pod count limit.

A node with low CPU usage can still be eliminated because requests have already reserved nearly all allocatable capacity. A node with plenty of free memory is still unsuitable if it has the wrong CPU architecture or cannot attach the volume. Read the specific scheduling failure reason instead of looking only at resource utilization graphs.

## Diagnosing with kubectl

Start by checking the Pod and scheduling events:

```bash
# View Pods and assigned nodes (NODE is blank if unscheduled)
kubectl get pods -n production -o wide

# Read Pod conditions and events
kubectl describe pod api-example -n production

# View recent FailedScheduling events
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

Next, check node labels, taints, and resources:

```bash
# View node labels and status
kubectl get nodes --show-labels

# View taints, allocatable, and node conditions
kubectl describe node <node-name>

# View workload requests/limits in the namespace
kubectl describe pod api-example -n production
```

If the Pod uses a PVC, also check:

```bash
kubectl get pvc -n production
kubectl describe pvc <claim-name> -n production
kubectl get pv
kubectl get storageclass
```

When checking PriorityClass or topology, you can use:

```bash
kubectl get priorityclass
kubectl get pods -A -o wide
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
```

Act based on the confirmed root cause:

1. If resources are insufficient, adjust requests after measuring actual demand, increase node capacity, or scale the node pool.
2. If selector/affinity mismatches exist, verify existing labels then fix the manifest or add labels per node governance policy.
3. If taints mismatch, confirm the workload is genuinely permitted on that node before adding a toleration.
4. If volumes are constrained, check zones, StorageClass, PVC, and CSI driver.
5. If topology is too tight, consider relaxing some conditions from mandatory to soft preference or adding suitable failure domains/nodes.

Do not mechanically add tolerations or loosen constraints just to get a Pod to `Running`. Constraints may be protecting critical workloads, data, or dedicated resource zones.

## Key Takeaways

The Kubernetes Scheduler first filters nodes by mandatory conditions, then scores remaining feasible nodes according to configured preferences. Filter determines whether a node is eligible to run a Pod; Score determines which node is more suitable among those that passed Filter.

When designing workloads, set requests close to actual needs, distinguish node selector/required affinity from soft preferences, and understand the effects of taints/tolerations, topology, and volumes. When a Pod is `Pending`, read `FailedScheduling` events and cross-check labels, taints, allocatable capacity, PVCs, and Pod constraints before changing configuration. This ensures workloads land in the right places and the cluster utilizes resources in a controlled way.
