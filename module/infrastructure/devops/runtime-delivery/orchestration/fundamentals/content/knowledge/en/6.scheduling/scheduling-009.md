# Diagnosing Workloads Waiting Because No Node Meets Conditions

## 1. Understanding Pending State and Scheduling Failures

A Pod in the `Pending` state does not automatically mean the scheduler failed. `Pending` is a Pod phase covering the period from when the API accepts the Pod until the Pod is prepared to run. During this window, the Pod may be waiting for the scheduler to select a node, or already assigned to a node while the kubelet sets up the sandbox, network, volumes, or images.

This lesson focuses on cases where the scheduler cannot find a node satisfying the Pod's conditions. In Kubernetes, the scheduler usually surfaces this state with condition `PodScheduled=False`, reason `Unschedulable`, and an event with reason `FailedScheduling`.

Distinguish three situations:

- **Not yet scheduled:** `spec.nodeName` is still empty and `PodScheduled` has not succeeded; the scheduler has not found a suitable node or has not processed the Pod yet.
- **Scheduled but not yet started:** `spec.nodeName` already has a value, while the kubelet is preparing the environment, pulling images, mounting volumes, or creating containers.
- **Pod creation request rejected:** the API server returned an error due to quota, admission policy, schema, or permissions. This case does not create a Pending Pod for the scheduler to process.

Example:

```text
Warning  FailedScheduling  default-scheduler
0/4 nodes are available:
1 Insufficient cpu,
1 node(s) had untolerated taint,
2 node(s) didn't match Pod's node affinity/selector.
```

This message indicates the scheduler evaluated four nodes and found none passing all filter checks. To determine which condition is blocking the Pod, read the full events, Pod configuration, and state of each node.

## 2. How Does the Scheduler Find a Suitable Node?

The scheduler does not pick a node solely by lowest current CPU usage. The default flow has two main parts:

1. **Filter:** removes nodes failing mandatory Pod conditions.
2. **Score:** scores remaining nodes according to preference policies, then picks the node with the best score.

If all nodes are eliminated in Filter, Score cannot make an ineligible node eligible. Filter conditions can come from requests, node labels, taints, volumes, host ports, inter-Pod relationships, or topology.

Scheduler plugins typically cover check groups such as:

| Check group | Example conditions |
|---|---|
| Node eligibility | Node is `Ready`, not cordoned or marked unschedulable |
| Resources | CPU, memory, ephemeral storage, Pod count, GPU, and extended resources |
| Node selection | `nodeSelector`, required node affinity |
| Taints and tolerations | Node has a taint the Pod does not tolerate |
| Pod relationships | Pod affinity and anti-affinity |
| Topology | Topology spread constraints by zone, rack, or hostname |
| Volumes | PVC/PV binding, PV node affinity, topology, and provisioning ability |
| Ports and devices | `hostPort`, devices, or special resources no longer available |

Exact plugin names and processing order can vary by Kubernetes version, scheduler profile, and cluster configuration. When events do not explain enough, administrators should inspect scheduler logs and enabled plugin configs.

## 3. Checking Resources: Does Any Node Have Room for the Pod?

### The Scheduler Uses Requests to Calculate Allocatable Fit

The scheduler relies on the requested resources (`requests`) of Pods already assigned to a node and the node's `allocatable` capacity. It does not make placement decisions by looking solely at CPU or memory currently consumed at runtime.

For example, a node has `allocatable` of 8 CPU and 16 GiB memory. Already-assigned Pods on that node request 7 CPU and 12 GiB in total. A new Pod requesting 2 CPU and 2 GiB cannot be placed on that node because remaining allocatable CPU per requests is only 1 CPU, even if `kubectl top node` shows actual CPU usage is low.

For CPU:

- `1` equals one CPU core.
- `500m` equals half a core.
- `250m` equals a quarter core.

For memory, use explicit units such as `Mi` or `Gi`. For instance, `512Mi` is 512 mebibytes; `1Gi` is 1 gibibyte.

Example Pod requesting resources:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  containers:
    - name: worker
      image: example/report-worker:1.3.0
      resources:
        requests:
          cpu: "2"
          memory: "4Gi"
          ephemeral-storage: "2Gi"
        limits:
          cpu: "3"
          memory: "6Gi"
```

If no node has sufficient available resources based on requests, the scheduler may emit `Insufficient cpu`, `Insufficient memory`, or `Insufficient ephemeral-storage`.

### Easily Overlooked Resources

- **Pod count:** nodes have a maximum Pod limit. A node may still have CPU and memory yet cannot accept more Pods.
- **Ephemeral storage:** container writable layers, logs, and `emptyDir` consume local temporary storage.
- **Extended resources:** GPUs or devices advertised by a device plugin, such as `nvidia.com/gpu`.
- **Huge pages:** workloads requesting huge pages must land on nodes with that exact resource amount.
- **Pod overhead:** a RuntimeClass can declare overhead added to the Pod's resource demand.
- **Init containers:** the scheduler calculates Pod demand using resource rules across init containers and regular containers; do not merely sum application container requests and assume a node fits.

`limits` mainly cap usage while containers run. If a container specifies only a limit without an explicit request, Kubernetes may default the request to the limit per admission rules; therefore, inspect the Pod actually stored by the API to verify final requests.

### How to Verify

```bash
# View allocatable resources and allocated requests on a node
kubectl describe node <node-name>

# View current usage for comparison, not as a substitute for requests
kubectl top nodes

# View Pod requests/limits
kubectl get pod <pod-name> -n production -o yaml

# View Pods assigned to a specific node
kubectl get pods -A --field-selector spec.nodeName=<node-name> -o wide
```

In the `Allocated resources` section of `kubectl describe node`, compare allocated requests against allocatable. Current metrics usage helps locate runtime pressure, yet a low-usage node can still lack room by requests.

## 4. Checking nodeSelector and Node Affinity

A Pod may be permitted to run only on a specific group of nodes. If node labels do not match, the scheduler eliminates that node even if resources remain available.

### nodeSelector

`nodeSelector` requires a node to have all declared key/value labels. Every label pair must match.

Example:

```yaml
spec:
  nodeSelector:
    workload-tier: batch
    kubernetes.io/arch: amd64
```

The Pod above can only be placed on nodes carrying both `workload-tier=batch` and `kubernetes.io/arch=amd64`.

### Node affinity

Node affinity allows richer conditions:

- `requiredDuringSchedulingIgnoredDuringExecution`: mandatory condition during scheduling. If no node satisfies it, the Pod is not scheduled.
- `preferredDuringSchedulingIgnoredDuringExecution`: preference for the scheduler to add points. If no node matches the preference, the Pod can still be placed on another node passing all mandatory conditions.

Example:

```yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: node-pool
                operator: In
                values:
                  - compute
                  - memory
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values:
                  - zone-a
```

Here, the Pod must run on a node in the `compute` or `memory` pool. Among qualifying nodes, the scheduler favors `zone-a`; if that zone has no available nodes, other zones can still be picked.

### How to Diagnose Labels

```bash
# View labels across all nodes
kubectl get nodes --show-labels

# Filter nodes by expected label
kubectl get nodes -l workload-tier=batch

# View detailed labels and conditions of a node
kubectl describe node <node-name>

# View actual nodeSelector and affinity on the Pod
kubectl get pod <pod-name> -n production -o yaml
```

Compare keys, values, operators, spelling, and labels on nodes. A label renamed or deleted during maintenance can cause many Pods to become Pending simultaneously.

## 5. Checking Taints and Tolerations

Taints let a node repel Pods lacking a matching toleration. A toleration lets a Pod be considered on a tainted node; it does not guarantee the Pod will be placed on that node.

Three common effects:

| Effect | Meaning |
|---|---|
| `NoSchedule` | Do not schedule new Pods if the Pod does not tolerate the taint. |
| `PreferNoSchedule` | Try to avoid the node when alternatives exist; this is a soft preference. |
| `NoExecute` | Pods without a toleration are not scheduled onto the node; running Pods without a toleration may also be evicted. |

Example node reserved for GPU workloads:

```bash
# Add taint so only matching Pods are considered on the node
kubectl taint nodes gpu-node-01 dedicated=gpu:NoSchedule

# View taints across nodes
kubectl get nodes -o custom-columns=NAME:.metadata.name,TAINTS:.spec.taints
```

A Pod wanting to run on this node needs a matching toleration:

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: gpu
      effect: NoSchedule
```

A toleration does not force the Pod onto the GPU node. To prefer or require GPU nodes, also combine node labels with `nodeSelector` or node affinity.

Nodes can also receive automatic taints when experiencing conditions such as `NotReady`, `Unreachable`, `MemoryPressure`, `DiskPressure`, or `PIDPressure`. If a group of nodes is filtered out together, inspect conditions and taints to determine whether it is an operational policy or an infrastructure issue.

```bash
# View conditions, taints, and resources of a node
kubectl describe node <node-name>

# View all nodes and Ready status
kubectl get nodes
```

Do not add broad tolerations for every taint just to let Pods schedule. Doing so can place workloads on unhealthy nodes or break designed isolation boundaries.

## 6. Checking Pod Affinity, Anti-Affinity, and Topology Spread

A Pod may require placement near or away from other Pods:

- **Pod affinity:** requires or prefers placing the Pod in the same topology as matching Pods, e.g., the same zone as a cache.
- **Pod anti-affinity:** requires or prefers avoiding placement in the same topology as matching Pods, e.g., avoiding two replicas on the same hostname.
- **Topology spread constraints:** distribute Pods across zones, hostnames, or topology domains within an allowed skew limit.

These constraints help with latency and availability, yet can leave Pods Pending when the cluster lacks enough nodes or eligible topology domains.

Example mandatory anti-affinity keeping each `api` replica on a different hostname:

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

If the Deployment requests five replicas while the cluster only has three eligible hostnames, the extra replicas cannot be scheduled. This may be the intended behavior of the concentration rule rather than a scheduler bug.

Example topology spread:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: checkout
```

With `DoNotSchedule`, the scheduler does not place the Pod if adding it would push distribution past allowed skew across eligible topology domains. If the goal is encouraging spread while still allowing execution under imbalance, consider `ScheduleAnyway` after assessing impact.

When troubleshooting errors in this group, check:

1. Does the selector match the labels of the intended Pods?
2. Do nodes carry the required topology labels like `kubernetes.io/hostname` or `topology.kubernetes.io/zone`?
3. Are enough hostnames/zones available?
4. Do `required` vs `preferred`, or `DoNotSchedule` vs `ScheduleAnyway`, match how strict the requirement really is?
5. Are existing Pods clustered in one domain in a way that prevents new Pods from satisfying the condition?

## 7. Checking Volumes and Storage Topology

Volumes can restrict which nodes a Pod is allowed to run on. A PersistentVolume can carry node affinity or be provisioned in a specific zone. If the Pod is only allowed to run in a different zone, the scheduler cannot satisfy both constraints simultaneously.

Common situations:

- PVC is unbound and the storage class cannot provision a volume.
- PV is bound, yet the PV's node affinity does not match nodes the Pod is allowed on.
- Storage backend or CSI driver cannot provision a volume in the required zone.
- The Pod requests a volume with topology or access modes incompatible with intended usage.
- Volume binding is waiting for the scheduler to choose a node so it can provision in the right topology.

With a StorageClass using `volumeBindingMode: WaitForFirstConsumer`, a PVC can stay Pending until a consuming Pod exists and the scheduler selects a suitable node. This is an intentional delay so the volume is created in a compatible topology, not necessarily a failure.

Inspection commands:

```bash
# View PVCs and binding status
kubectl get pvc -n production

# View details on why a PVC is unbound
kubectl describe pvc <claim-name> -n production

# View PVs and node affinity
kubectl get pv
kubectl describe pv <pv-name>

# View StorageClasses and binding modes
kubectl get storageclass
kubectl describe storageclass <class-name>

# View Pod events for volume binding errors
kubectl describe pod <pod-name> -n production
```

If events report `volume node affinity conflict` or `unbound immediate PersistentVolumeClaims`, inspect the PVC, PV, StorageClass, CSI controller, and node topology together. Do not delete PVCs/PVs to retry without verifying retention policies and consequences for existing data.

## 8. Checking Ports, Devices, and Less Common Conditions

Beyond CPU and memory, several other conditions can eliminate nodes:

- **hostPort:** if a Pod requests a port on the node's IP that is already used by another Pod, that node may be excluded.
- **GPUs or devices:** the node must advertise the matching extended resource and have a working device plugin.
- **RuntimeClass:** the runtime handler must exist, and declared overhead can raise resource demand.
- **Node unschedulable:** the node has been cordoned or `spec.unschedulable` is set to true.
- **Scheduler name:** a Pod declaring `spec.schedulerName` may be waiting for a custom scheduler; if that scheduler is not running or not watching the Pod, the default scheduler will not take over.
- **Scheduling gates:** a Pod with unresolved `spec.schedulingGates` is not yet eligible for the scheduler to schedule.
- **NodeName:** if `spec.nodeName` is set directly, the Pod bypasses the scheduler; the kubelet on the named node will attempt to run the Pod. This is not a case of the scheduler failing to find a node.

Inspection commands:

```bash
# View fields controlling Pod scheduling
kubectl get pod <pod-name> -n production -o jsonpath='{.spec.nodeName}{"\n"}{.spec.schedulerName}{"\n"}{.spec.schedulingGates[*].name}{"\n"}'

# Check if nodes are cordoned
kubectl get nodes

# View Pods using hostPort or extended resources
kubectl get pod <pod-name> -n production -o yaml
```

If a Pod uses a custom scheduler, verify that scheduler is running, has the right profile/plugins, and is watching the right `schedulerName`. If a Pod is held by scheduling gates, identify which controller or process is responsible for removing the gate; do not remove gates arbitrarily before the prerequisite steps they guard are complete.

## 9. Can Preemption and Autoscaling Resolve It?

### Preemption

A Pod with a higher PriorityClass can trigger the scheduler to consider preemption: picking a node and evicting lower-priority Pods to free resources for the higher-priority Pod. Preemption helps when the main blocker is freeable resource capacity.

Preemption cannot resolve every case:

- Nodes lack mandatory labels or fail node affinity.
- Nodes carry taints the Pod does not tolerate.
- Topology or Pod anti-affinity remains unsatisfiable after eviction.
- Volumes are incompatible with the node or zone.
- Specialized devices are absent on every qualifying node.
- No suitable victims exist or the Pod is not allowed to preempt.

Thus, seeing `preemption is not helpful` does not mean the scheduler is broken. It means evicting other Pods will not produce a valid node given the remaining constraints.

### Cluster Autoscaler

Cluster Autoscaler can request additional nodes when Pods are Pending due to insufficient resources and an appropriate node group can satisfy the requirements. It cannot solve impossible constraints on its own, such as:

- The Pod requires a label no node group provides.
- Taints on new nodes are not tolerated by the Pod.
- The Pod needs a volume in a zone where the node group cannot scale.
- The node group has already reached its maximum size.
- The cloud provider is out of quota or capacity for the required machine type.
- Pod affinity/anti-affinity or topology spread still cannot be met on new nodes.

When Pods remain Pending for a long time, inspect both Pod events and autoscaler logs/events. If the autoscaler does not scale up, find out why: no matching node group, max size reached, cloud API rejection, or the Pod still could not schedule even on a new node.

Do not blindly add nodes or shrink requests before understanding the filter conditions. Such changes can raise cost without fixing the root cause.

## 10. Ordered Diagnostic Workflow

Use this ordered workflow for a Pod waiting because the scheduler cannot find a node:

1. **Confirm the Pod is truly unscheduled.** Check `spec.nodeName`, the `PodScheduled` condition, phase, and events. If `nodeName` already has a value, shift to inspecting kubelet, images, volumes, and sandbox.
2. **Read FailedScheduling messages.** Record all reason groups such as Insufficient CPU, untolerated taint, node affinity mismatch, volume conflict, or Too many pods.
3. **Check resources per node.** Compare allocatable with allocated requests, covering CPU, memory, ephemeral storage, pod count, and extended resources.
4. **Check labels and taints.** Match `nodeSelector`, required node affinity, and tolerations against actual labels/taints on nodes.
5. **Check topology and Pod relationships.** Inspect Pod affinity/anti-affinity, topology spread, available domain counts, and topology labels.
6. **Check storage.** Inspect PVCs, PVs, StorageClasses, node affinity, and CSI events.
7. **Check scheduler and scaling mechanisms.** Verify `schedulerName`, scheduling gates, scheduler logs, PriorityClass, preemption, and autoscaler.
8. **Choose the smallest fix aligned with workload needs.** Adjust requests, add node capacity, fix labels, tolerations, or storage topology only when consistent with placement goals and operational policies.
9. **Re-verify.** Watch the Pod get assigned to a node, environment setup complete, containers start, and the Pod become Ready. Successful scheduling does not yet mean the workload is serving.

Summary commands:

```bash
# 1. View the Pod and whether a node has been assigned
kubectl get pod <pod-name> -n production -o wide

# 2. View why the scheduler rejected nodes
kubectl describe pod <pod-name> -n production

# 3. View nodes, labels, and status
kubectl get nodes --show-labels

# 4. View requests/allocatable on a node
kubectl describe node <node-name>

# 5. View PVCs, PVs, and StorageClasses
kubectl get pvc -n production
kubectl get pv
kubectl get storageclass

# 6. View latest events in the namespace
kubectl get events -n production --sort-by=.lastTimestamp
```

To observe the scheduler cluster-wide, administrators can inspect kube-scheduler logs and scheduling metrics collected by monitoring systems. In managed clusters, the control plane may not expose direct scheduler log access; in that case, rely on events, provider-exposed metrics, and autoscaler status.

## 11. Practice Scenario: Pod Requests a GPU Yet Finds No Node

A team deploys a video processing Pod with this configuration:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: video-encoder
spec:
  nodeSelector:
    accelerator: nvidia
  containers:
    - name: encoder
      image: example/video-encoder:2.0.0
      resources:
        requests:
          cpu: "4"
          memory: "8Gi"
          nvidia.com/gpu: "1"
        limits:
          cpu: "4"
          memory: "8Gi"
          nvidia.com/gpu: "1"
```

The Pod stays Pending and events report:

```text
0/5 nodes are available:
2 node(s) didn't match Pod's node selector,
2 Insufficient nvidia.com/gpu,
1 node(s) had untolerated taint.
```

Analysis:

- Two nodes lack the `accelerator=nvidia` label, so they are eliminated even if they have free CPU and memory.
- Two nodes may have the matching label yet have no available GPU left per the extended resource request.
- The remaining node carries a taint the Pod does not tolerate; check whether that taint is intentional or indicates a node problem.

Do not simply add a toleration to run the Pod on the last node. First verify whether that node actually has a GPU, whether the device plugin advertises `nvidia.com/gpu`, whether the taint reflects a condition to avoid, and whether the node has enough CPU/memory.

Possible remediation steps:

1. Verify GPU labels and the device plugin on GPU nodes.
2. Check allocatable GPUs and GPUs already assigned to other Pods.
3. Identify the taint on the fifth node; if it is reserved for another workload or reflects a faulty node, preserve the policy.
4. If GPU capacity is short, scale up the appropriate GPU node pool and check cloud provider limits/quotas.
5. Watch events to confirm the Pod schedules, then check container startup and readiness.

This scenario shows that a single Pod can be excluded by multiple independent conditions. Fixing one condition is not enough if other conditions remain unmet.

## 12. Safe Troubleshooting Principles

- Fix based on evidence from events, Pod spec, and node state; do not guess from the Pending phase alone.
- Distinguish mandatory conditions (`required`, `NoSchedule`, `DoNotSchedule`) from soft preferences (`preferred`, `PreferNoSchedule`, `ScheduleAnyway`).
- Preserve taints, affinity, and topology when they protect workload partitioning, data, or availability requirements.
- Do not delete PVCs/PVs, reduce replicas, or evict serving Pods just to free room without assessing impact.
- When scaling nodes, verify actual capabilities of the node group, zone, quotas, GPUs, and storage.
- After fixing, verify placement, container startup, and readiness; an assigned Pod can still fail in later phases.

## 13. Self-Check

1. A Pod is in Pending phase, yet `spec.nodeName` already has a value. Should you investigate the scheduler or the kubelet and node setup steps first?
2. Why might `kubectl top node` show low CPU while the scheduler still reports `Insufficient cpu`?
3. How does `nodeSelector` differ from `preferredDuringSchedulingIgnoredDuringExecution`?
4. Does a toleration guarantee a Pod is placed onto a tainted node? What extra conditions are needed if you want to select that node?
5. Is a Pending PVC always an error? How does `WaitForFirstConsumer` affect binding order?
6. Why might preemption fail to help a Pod blocked by node affinity or taints?
7. Under what circumstances might Cluster Autoscaler fail to scale up despite Pending Pods?
8. If events report both `Insufficient nvidia.com/gpu` and `untolerated taint`, why might adding a toleration alone fail to solve the issue?

**Suggested answers:**

1. When `spec.nodeName` already has a value, the Pod has been assigned to a node. Inspect kubelet, container runtime, Pod sandbox, CNI, volumes, image pull, and container configuration.
2. The scheduler compares requests against remaining allocatable after counting requests of already-assigned Pods. `kubectl top` shows current utilization; low usage does not reduce allocated requests.
3. `nodeSelector` is a mandatory label-pair condition. `preferredDuringSchedulingIgnoredDuringExecution` only adds preference score; the scheduler can still choose another node if that node passes all mandatory conditions.
4. A toleration only permits the Pod to be considered on a tainted node. To select that node, add node labels and matching `nodeSelector` or node affinity while also satisfying resource and topology constraints.
5. A Pending PVC can be an intentional waiting state. With `WaitForFirstConsumer`, volume binding/provisioning waits so the scheduler can choose a node and topology compatible with the Pod.
6. Preemption can free resources by evicting lower-priority Pods. It cannot create required labels, remove taints, alter node affinity, or make incompatible volumes/zones valid.
7. Autoscaler may not scale if no node group matches the constraints, the node group reached max size, the cloud provider ran out of quota/capacity, or the Pod still could not schedule on a new node.
8. A toleration only resolves the taint condition. If the node has no available GPU left, the Pod still will not schedule; inspect extended resources and device plugins or add suitable GPU nodes.
