# Workload Not Scheduled Due to Insufficient Resources or Unmatched Constraints

## 1. Correctly Identifying Scheduling Incidents

When a workload is created in Kubernetes, a Pod may remain in the Pending state before its containers start running. A common cause is that the scheduler cannot find a node matching the Pod's resource requirements or placement constraints.

A Pending Pod does not necessarily indicate a scheduler error. Pending is a broad state that can appear when:

- The Pod has not yet been assigned to a node by the scheduler.
- The Pod has been assigned to a node, but kubelet has not finished pulling the image or creating the container.
- The Pod is waiting for a PersistentVolume to bind or a volume to attach/mount.
- The Pod has a scheduling gate that has not been removed, so the scheduler has not processed it yet.

If admission rejects the Pod creation request, the Pod object is typically not persisted. In that case, check the `FailedCreate` Event on the Deployment/ReplicaSet or the controller creating the Pod, along with the message from the API server; this is not a Pending Pod.

Therefore, the first step is to determine whether the Pod already has a node and read the Events. If the `nodeName` field is empty and an Event has the reason `FailedScheduling`, focus on the scheduler. If `nodeName` is already populated but the container is not running, investigate kubelet, images, volumes, or the runtime.

In the container orchestration module, the scheduler is the component that selects a node for a Pod based on resources and constraints. Deployments, StatefulSets, and Jobs can continue creating Pods, but they do not decide which node a Pod runs on.

## 2. What Steps Does a Pod Go Through Before Running?

When a new Pod is created:

1. The API server validates and persists the Pod object after admission completes.
2. The unassigned Pod is placed into the scheduling queue.
3. The scheduler picks a Pod from the queue to process.
4. The scheduler filters out nodes that do not meet the requirements.
5. The scheduler scores the remaining nodes and selects a suitable node.
6. The scheduler performs reserve/permit/bind steps according to plugin configuration.
7. The Pod is bound to the node; kubelet on that node receives the Pod.
8. Kubelet prepares volumes, images, and networking, then starts the containers.

~~~mermaid
flowchart TD
    A[Pod created] --> B[Scheduling queue]
    B --> C[PreFilter]
    C --> D[Filter nodes]
    D --> E{Suitable node available?}
    E -- No --> F[FailedScheduling event]
    F --> B
    E -- Yes --> G[Score nodes]
    G --> H[Reserve / Permit / Bind]
    H --> I[Pod bound to node]
    I --> J[Kubelet prepares volume, image, network]
    J --> K[Container started]
~~~

The Kubernetes Scheduler Framework has multiple extension points such as QueueSort, PreFilter, Filter, PostFilter, PreScore, Score, Reserve, Permit, PreBind, Bind, and PostBind. Plugins enabled in each scheduler profile execute the corresponding steps. Not every cluster uses the same set of plugins or the same configuration.

### 2.1. How Filter and Score Differ

- **Filter:** eliminates nodes that cannot run the Pod, for example insufficient CPU, missing GPU, unmatched `nodeSelector`, or unsatisfied taint/toleration.
- **Score:** ranks the remaining nodes according to policies such as load balancing, affinity, topology, or resource fit.

If all nodes are eliminated during Filter, the Pod is not bound. If multiple nodes are eligible, Score helps pick the best-fitting node based on the configured plugins and weights. The highest-scoring node is not necessarily the node with the lowest CPU utilization.

### 2.2. The Scheduler Does Not View CPU Usage the Way Operators Do

The scheduler primarily uses resource requests to determine whether a node still has enough resources for a Pod. Low current CPU usage does not mean a node has enough CPU according to the scheduler's accounting. Conversely, a node with high CPU usage but low total requests may still be considered to have room to schedule.

This is a critical point when diagnosing: inspect allocated requests, allocatable capacity, and constraints; do not look only at CPU/RAM usage graphs.

## 3. Reading Pod Status and Events Before Changing Configuration

Start with these commands:

~~~bash
# View Pods and whether a node has been assigned
kubectl get pods -n production -o wide

# View full details, conditions, and Events of the Pod
kubectl describe pod <pod-name> -n production

# View the latest Events in the namespace
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# View the Pod YAML, especially spec.nodeName and scheduling spec
kubectl get pod <pod-name> -n production -o yaml
~~~

In the output of `kubectl describe pod`, pay attention to:

- **Node:** if `<none>`, the Pod has not been bound to a node yet.
- **Events:** look for `FailedScheduling`, the reasons, and the number of nodes rejected.
- **Requests/Limits:** check CPU, memory, ephemeral-storage, and extended resources.
- **Node-Selectors/Affinity:** check required placement conditions.
- **Tolerations:** check whether the Pod tolerates the node's taints.
- **Volumes:** check PVC, StorageClass, and volume information.
- **Scheduler Name:** identify which scheduler is responsible.

A typical Event:

~~~text
Warning  FailedScheduling  default-scheduler
0/6 nodes are available:
2 Insufficient cpu,
1 Insufficient memory,
2 node(s) didn't match Pod's node affinity/selector,
1 node(s) had untolerated taint.
~~~

This message indicates multiple simultaneous groups of causes. Do not fix just one condition and assume the issue is resolved; the scheduler must find at least one node that satisfies all required conditions.

## 4. Checking CPU, Memory, and Node Allocatable

### 4.1. Capacity and Allocatable

Each node has:

- **Capacity:** total resources reported by the node.
- **Allocatable:** the portion of resources Kubernetes can allocate to Pods after reserving resources for the operating system, kubelet, and system components.
- **Allocated requests:** total requests of Pods already placed on the node by the scheduler.

Schedulable resources are typically calculated as allocatable minus already-allocated requests, subject to the accounting rules for each resource type.

~~~bash
# View Capacity, Allocatable, and Allocated resources
kubectl describe node <node-name>

# View node status and labels
kubectl get nodes --show-labels

# View current usage if Metrics Server is running
kubectl top nodes
kubectl top pods -n production
~~~

The `Allocated resources` section in `kubectl describe node` is more useful than `kubectl top` when investigating `FailedScheduling`. `kubectl top` shows near-real-time usage; the scheduler compares requests against allocatable.

### 4.2. Requests Determine Pod Placement Eligibility

Suppose a node has 8 vCPU Capacity and 7,500m CPU Allocatable. Existing Pods occupy 6,500m in requests. A new Pod requesting 1,500m CPU cannot be placed on that node, even if actual CPU usage is only 20%.

Example:

| Metric | CPU |
| --- | ---: |
| Node Capacity | 8,000m |
| Node Allocatable | 7,500m |
| Total allocated requests | 6,500m |
| Remaining based on requests | 1,000m |
| New Pod request | 1,500m |
| Result | Insufficient CPU to schedule |

If the Pod requests 800m CPU, the node may have enough CPU by requests, but memory, storage, taints, affinity, volume topology, and other conditions must still be checked.

### 4.3. How the Scheduler Calculates Pod Requests

For a typical Pod with application containers running concurrently, the scheduler considers the sum of requests across those containers. With traditional sequential init containers, the effective request also depends on the highest init container request compared to the sum of application container requests. Pod overhead, if configured, is also included in the resource requirements.

Do not arbitrarily sum requests from just one container. Inspect the full Pod spec, `initContainers`, overhead, and sidecar/init container features of the Kubernetes version in use.

### 4.4. Requests and Limits Serve Different Roles

| Field | Primary role | Impact on scheduling |
| --- | --- | --- |
| CPU request | CPU share used to calculate Pod placement eligibility and relative CPU weight | Yes |
| Memory request | Memory amount used to calculate Pod placement eligibility | Yes |
| CPU limit | Maximum CPU cap; can lead to throttling | Not directly, unless request is defaulted from limit |
| Memory limit | Memory cap; exceeding it can cause OOM kill | Not directly, unless request is defaulted from limit |
| Ephemeral-storage request | Temporary storage capacity counted during Pod placement | Yes |
| Extended resource request | Special resource requirement such as GPU | Yes |

If no request is specified, the scheduler may treat the request as 0 for that resource, unless admission/defaulting sets another value. If a limit is declared without a request, Kubernetes may default the request to match the limit. A `LimitRange` can also provide default requests and limits in the namespace.

## 5. Checking Resource Shortages by Type

### 5.1. CPU

Symptoms:

- Event contains `Insufficient cpu`.
- Pod CPU requests exceed the remaining allocatable CPU on all eligible nodes.
- The node pool lacks enough nodes with suitable CPU configurations.

Remediation approach:

1. Compare requests against actual usage and latency targets.
2. Check whether requests were set too high by a default `LimitRange`.
3. Check whether the node pool can be scaled up or nodes of an appropriate size can be added.
4. Check whether batch/non-critical workloads can be moved to another node pool.
5. Do not lower requests just to let the Pod schedule if doing so compromises performance guarantees.

### 5.2. Memory

Memory is harder to overcommit safely than CPU. A Pod with overly large requests may fail to schedule even when average memory usage is low. Lowering requests without justification can put the node under memory pressure and trigger eviction or OOM.

Check:

- Requests and limits of each container.
- Working set and peak usage during peak hours.
- `OOMKilled` events and restart history.
- Node memory pressure.
- DaemonSets and system workloads consuming allocatable memory.

### 5.3. Ephemeral Storage

Container writable layers, logs, and `emptyDir` can consume a node's ephemeral storage. If a Pod declares an `ephemeral-storage` request, the scheduler must account for this resource. Disk pressure can also cause a node to be tainted and stop accepting new Pods.

Check `ephemeral-storage` requests/limits, log sizes, `emptyDir`, the image filesystem, and the node `DiskPressure` condition. Adding CPU/RAM will not resolve an ephemeral storage shortage.

### 5.4. Extended Resources and GPUs

GPUs, FPGAs, or resources advertised by a device plugin are typically represented as extended resources, such as `nvidia.com/gpu`. The scheduler can only place a Pod on a node that advertises enough of that resource and satisfies all other constraints.

~~~yaml
resources:
  limits:
    nvidia.com/gpu: 1
~~~

For extended resources, the request is typically implied from the limit when only the limit is specified. These resources cannot be overcommitted the way standard CPU can. Check the device plugin, node labels, allocatable counts, and available devices.

### 5.5. Maximum Number of Pods per Node

A node has a limit on how many Pods it can run, depending on kubelet configuration and network infrastructure. If this limit is reached, the scheduler may report `Too many pods` even when CPU and memory are still available.

Check allocatable pods, current Pod count, cloud CNI IP/ENI limits, and the node pool's `maxPods` configuration.

## 6. NodeSelector and Node Affinity

### 6.1. NodeSelector

`nodeSelector` requires a node to have all specified labels. If no node has all of them, the Pod cannot be scheduled.

~~~yaml
spec:
  nodeSelector:
    workload-tier: high-memory
    kubernetes.io/os: linux
~~~

Check labels:

~~~bash
kubectl get nodes --show-labels
kubectl get nodes -l workload-tier=high-memory
~~~

Labels may be missing, misspelled, or exist only on a node pool that has scaled to 0. Verify actual labels instead of guessing from node names.

### 6.2. Node Affinity

Node affinity expresses placement conditions more flexibly:

- `requiredDuringSchedulingIgnoredDuringExecution`: mandatory condition during scheduling; if node labels change after the Pod is already running, this rule alone does not automatically evict the Pod.
- `preferredDuringSchedulingIgnoredDuringExecution`: preferred but not mandatory.

Example:

~~~yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: workload-tier
              operator: In
              values:
                - high-memory
                - compute
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
~~~

Multiple `nodeSelectorTerms` are combined with OR; expressions within the same term are combined with AND. When using required affinity with multiple conditions, check whether any node satisfies the entire combination.

### 6.3. Safely Fixing Affinity Errors

When a Pod fails to schedule:

1. Inspect `nodeSelector` and required node affinity.
2. List the actual nodes and their labels.
3. Check whether the target node pool currently has active nodes.
4. Confirm whether the constraint is genuinely required by the workload.
5. If not strictly required, relax it or convert certain conditions to `preferred`.
6. If required, add the appropriate node pool/labels according to standards.

Do not remove mandatory hardware, data residency, or security-tier constraints just to get a Pod running on an arbitrary node.

## 7. Taints and Tolerations

Taints are applied to nodes to repel unsuitable Pods. A Pod needs a matching toleration to be scheduled onto a tainted node.

Effects:

- **NoSchedule:** do not schedule new Pods that do not tolerate the taint.
- **PreferNoSchedule:** try to avoid that node, but may schedule there if necessary.
- **NoExecute:** prevents new Pods and evicts running Pods that do not tolerate the taint. A toleration can set `tolerationSeconds` so the Pod stays only for a specified duration.

Example of dedicating a node to batch workloads:

~~~bash
kubectl taint nodes worker-batch-01 dedicated=batch:NoSchedule
~~~

The Pod needs a toleration:

~~~yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: batch
    effect: NoSchedule
~~~

A toleration only allows a Pod to accept a taint; it does not select that node by itself. If you want the Pod to run only on batch nodes, combine the toleration with `nodeSelector` or node affinity.

### 7.1. Common Node-Condition Taints

Kubernetes may add taints based on node conditions or administrative node states:

- `node.kubernetes.io/not-ready`
- `node.kubernetes.io/unreachable`
- `node.kubernetes.io/memory-pressure`
- `node.kubernetes.io/disk-pressure`
- `node.kubernetes.io/pid-pressure`
- `node.kubernetes.io/unschedulable`

DaemonSets may have default tolerations for certain taints so they continue running on nodes. Do not copy system tolerations onto application workloads without a clear reason.

### 7.2. Diagnosing Taints

~~~bash
kubectl describe node <node-name>
kubectl get nodes -o json
kubectl get pods -n production -o yaml
~~~

In the node description, check `Taints` and `Conditions`. In the Pod spec, check `tolerations`. Compare the exact `key`, `value`, `operator`, and `effect`.

Do not delete `NotReady`, `Unreachable`, or `DiskPressure` taints to force a workload to schedule. Resolve the underlying node condition first; controllers may automatically re-apply those taints.

## 8. Pod Affinity, Anti-Affinity, and Topology Spread

### 8.1. Pod Affinity

Pod affinity allows a Pod to prefer or require placement near other Pods based on labels and topology domains. For example, a worker may need to run in the same zone as a cache to reduce latency.

### 8.2. Pod Anti-Affinity

Pod anti-affinity instructs a Pod to avoid being placed in the same topology domain as Pods with certain labels. This is useful for spreading replicas, but overly strict `required` rules can prevent new replicas from scheduling when there are not enough nodes or zones.

Example of required anti-affinity by hostname:

~~~yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: orders-api
        topologyKey: kubernetes.io/hostname
~~~

With this configuration, two Pods of the same app cannot be placed on the same node. If a Deployment requests 5 replicas but only 3 eligible nodes exist, some Pods will remain Pending.

### 8.3. Topology Spread Constraints

Topology spread constraints distribute Pods across zones, hostnames, or other topology domains:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: orders-api
~~~

`maxSkew` limits the difference in Pod counts across the considered topology domains. With `DoNotSchedule`, a Pod will not be placed if adding it would violate the constraint. With `ScheduleAnyway`, the scheduler prefers minimizing skew while still allowing scheduling when ideal distribution cannot be achieved.

When using `DoNotSchedule`, verify that:

- Nodes have the required topology labels.
- Enough zones/domains are available.
- Existing Pods are distributed under the same selector.
- Node pools have capacity in the domains required by the constraint.
- The constraint is compatible with anti-affinity and node affinity.

Topology spread improves fault tolerance across failure domains, but overly strict rules can block workload scaling.

## 9. Priority and Preemption

Pods with a higher `PriorityClass` can be prioritized by the scheduler. If no node has enough free room, the scheduler may consider preemption: evicting lower-priority Pods to free resources for a higher-priority Pod.

Preemption does not create new resources; it shifts resources from one workload to another. Therefore:

- Only use `PriorityClass` for workloads with genuinely different criticality levels.
- Check which lower-priority Pods are impacted and their ability to recover.
- Consider `PodDisruptionBudget` (PDB); the scheduler tries to choose victims that minimize PDB violations, though a PDB is not an absolute guarantee that preemption will never disrupt a workload.
- Do not assign high priority to every Pod, as that defeats the purpose of prioritization.

If a Pod is Pending due to unmatched affinity, taints, or volume topology, preemption may not help. Freeing CPU does not make a node eligible if the node fails to satisfy mandatory constraints.

## 10. Storage and Volume Topology

A Pod may fail to schedule because its PVC is unbound or its volume can only be used in a specific topology domain.

Check:

~~~bash
kubectl get pvc -n production
kubectl describe pvc <pvc-name> -n production
kubectl get storageclass
kubectl describe storageclass <storage-class-name>
kubectl get pv
~~~

Common causes:

- The PVC does not yet have a matching PersistentVolume.
- The StorageClass uses `volumeBindingMode: Immediate` and the volume was provisioned in a zone incompatible with the Pod.
- The PersistentVolume has a node affinity that does not match available nodes.
- The CSI driver or storage backend has not provisioned the volume.
- The node has reached its volume attachment limit.
- The Pod requests an access mode or size not supported by the storage class.

### 10.1. WaitForFirstConsumer

For zone-scoped storage, a StorageClass using `WaitForFirstConsumer` delays volume binding/provisioning until the scheduler selects a suitable node. This ensures the volume is created in a topology compatible with the Pod.

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-ssd
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
parameters:
  type: fast-ssd
~~~

The provisioner and parameters are examples; replace them according to your actual CSI driver. Do not modify a production StorageClass arbitrarily, as changes can affect how new volumes are provisioned and do not necessarily alter existing volumes.

### 10.2. StatefulSets and Zone-Bound Volumes

StatefulSet Pods may be attached to dedicated PVCs. If an existing volume resides in `zone-a`, the Pod generally must run on a node that can access that volume. If the node pool only has capacity in `zone-b`, the Pod may fail to schedule even when CPU and memory are sufficient.

When investigating, check PV node affinity, volume zone, node pool topology, and CSI attachment capability. Do not delete PVCs or PVs to retry without a data protection plan.

## 11. ResourceQuota and LimitRange

### 11.1. ResourceQuota

`ResourceQuota` limits total resources or object counts permitted in a namespace. If a namespace has exhausted its quota, the API server may reject Pod creation at admission. In this case, the Pod may not exist at all; the ReplicaSet or controller records a `FailedCreate` Event.

~~~bash
kubectl get resourcequota -n production
kubectl describe resourcequota -n production
kubectl get events -n production --sort-by=.metadata.creationTimestamp
~~~

Read the `Used` and `Hard` columns to see which quota is exhausted: `requests.cpu`, `requests.memory`, `limits.cpu`, `limits.memory`, `pods`, or extended resource quotas.

### 11.2. LimitRange

`LimitRange` can set default requests/limits or minimum/maximum request/limit bounds for containers/Pods. A large default request can prevent a Pod from scheduling even if the manifest does not explicitly declare requests.

~~~bash
kubectl get limitrange -n production
kubectl describe limitrange -n production
~~~

Compare the post-admission Pod spec against the `LimitRange`. Do not inspect only the manifest file in the repository, because defaulting may add values to the persisted object.

### 11.3. Distinguishing Quota Admission from the Scheduler

| Symptom | Layer where it occurs | What to check |
| --- | --- | --- |
| `FailedCreate` and quota exceeded | Admission/API server | `ResourceQuota`, `LimitRange`, controller Events |
| Pod exists, node is `<none>`, `FailedScheduling` | Scheduler | Requests, nodes, taints, affinity, volumes |
| Pod has a node but `ContainerCreating` persists | Kubelet/volume/runtime | Events, image, CSI, CNI, and node |
| Pod has a node but `ImagePullBackOff` | Kubelet/container image | Registry, image name, pull secret |

## 12. Node Cordon, Drain, and Node State

A cordoned node will not accept new Pods via the scheduler. This state is commonly used before node maintenance or upgrades.

~~~bash
# Check node status
kubectl get nodes

# Mark node as unschedulable for new Pods
kubectl cordon <node-name>

# After maintenance, allow scheduler to place new Pods again
kubectl uncordon <node-name>
~~~

If a node was cordoned unexpectedly, new Pods may fail to schedule even though node resources appear sufficient. Check `spec.unschedulable` and events. Do not uncordon a failing node just to reduce the number of Pending Pods.

Drain is a maintenance operation that evicts Pods. It can be blocked by PDBs, local storage, or special workloads. Drain is not a general fix for resource shortages and must follow node operations procedures.

## 13. Cluster Autoscaler and Scale-Up Limits

Cluster Autoscaler or an equivalent node autoscaling mechanism can add nodes when Pods are unschedulable and a new node in a node group would allow those Pods to schedule.

An autoscaler cannot resolve every Pending Pod:

- No node group offers a machine type with enough CPU/memory/GPU.
- The Pod requires labels or taints that new nodes in the node group do not provide.
- Pod anti-affinity/topology spread cannot be satisfied with the existing topology.
- A PVC is locked to another zone.
- The node pool has reached its max size or cloud quota.
- The Pod cannot schedule because of an invalid selector or invalid resource requirements.

When the autoscaler fails to scale, check autoscaler logs/events, max size, cloud quota, node group labels/taints, zones, and instance types. Increasing the max node count will not help if new nodes still fail to satisfy the constraints.

### 13.1. HPA and Cluster Autoscaler Have Different Roles

- **HPA** adjusts the replica count of a workload based on metrics.
- **Cluster Autoscaler** adjusts the number of nodes so there is room to run Pods.

HPA can create additional Pods, but if no suitable nodes exist, the new Pods stay Pending. Cluster Autoscaler can add nodes if a compatible node group exists and quota remains. Both rely on accurate resource requests to make effective scaling decisions.

## 14. SchedulerName and Special Cases

A Pod has a `schedulerName` field specifying which scheduler handles it. If a Pod specifies a custom scheduler that is not running or not watching the Pod, the Pod may remain Pending while `default-scheduler` ignores it.

~~~bash
kubectl get pod <pod-name> -n production -o jsonpath='{.spec.schedulerName}'
kubectl get events -n production --sort-by=.metadata.creationTimestamp
~~~

Check the custom scheduler's deployment, logs, and leader election. Do not automatically switch `schedulerName` to `default-scheduler` if the custom scheduler enforces specific placement policies or resource controls.

Setting `spec.nodeName` assigns a Pod directly to a node and bypasses normal scheduler node selection. This is not a fix for `FailedScheduling`: it can place the Pod on a node with insufficient resources or mismatched constraints, putting pressure on kubelet and the node.

## 15. Step-by-Step Diagnostic Workflow

Follow this order to narrow down the cause:

1. **Confirm the Pod is unbound:** check the `NODE` column and `spec.nodeName`.
2. **Read `FailedScheduling` Events:** record all reasons and the node rejection counts per group.
3. **Check resource requests:** CPU, memory, ephemeral-storage, GPU, and extended resources.
4. **Check node allocatable capacity:** compare allocated requests against allocatable capacity on eligible nodes.
5. **Check node status:** Ready, cordoned, taints, `MemoryPressure`, `DiskPressure`, and `PIDPressure`.
6. **Check placement rules:** `nodeSelector`, required node affinity, pod affinity/anti-affinity, and topology spread.
7. **Check storage:** PVC, PV, StorageClass, binding mode, zone, and CSI attach limits.
8. **Check quota/defaulting:** `ResourceQuota`, `LimitRange`, and `FailedCreate` Events.
9. **Check scheduler:** `schedulerName`, scheduler health, plugins, and logs if needed.
10. **Check autoscaler:** matching node groups, max size, cloud quota, and scale-up errors.
11. **Choose the smallest change:** adjust requests, add capacity, or update constraints after confirming the root cause.
12. **Monitor after remediation:** verify the Pod is bound, containers are Ready, replicas are sufficient, and service SLIs recover.

### 15.1. Event-to-Cause Mapping Table

| Common Event/reason | Cause to investigate | First action |
| --- | --- | --- |
| `Insufficient cpu` | CPU requests exceed remaining capacity | Check allocated requests and Pod request |
| `Insufficient memory` | Memory requests exceed remaining capacity | Check requests, allocatable, and node pool |
| `Insufficient ephemeral-storage` | Insufficient temporary storage by requests | Check node storage and ephemeral request |
| `Too many pods` | Node reached max Pod limit | Check allocatable pods and CNI/IP capacity |
| `node(s) didn't match Pod's node affinity/selector` | Labels or required affinity mismatch | Compare Pod rules against node labels |
| `node(s) had untolerated taint` | Pod lacks matching toleration | Check node taints and workload placement policy |
| `node(s) were unschedulable` | Node cordoned or unschedulable | Check `spec.unschedulable` and node maintenance |
| `didn't match pod anti-affinity rules` | No eligible topology domain | Review required anti-affinity and node/domain count |
| `didn't satisfy topology spread constraints` | Cannot satisfy `maxSkew` with existing domains | Check topology labels, skew, and policy |
| `had volume node affinity conflict` | PV only available in another topology | Check PV node affinity and zone |
| `unbound immediate PersistentVolumeClaims` | PVC unbound or no PV available | Check PVC, StorageClass, and provisioner |
| `node(s) exceed max volume count` | Node reached volume attach limit | Check CSI driver and volumes attached on node |
| `Insufficient nvidia.com/gpu` | Insufficient allocatable GPUs | Check device plugin and GPU nodes |

Exact messages may vary by Kubernetes version, scheduler plugins, and provider. Always use actual Events as evidence rather than relying solely on the reference table.

## 16. Practical Example: Deployment Pending Due to Overly Strict Constraints

Suppose a Deployment has 4 replicas, requires nodes labeled `workload-tier=compute`, and uses required anti-affinity so each replica runs on a separate hostname. The cluster currently has only 2 nodes with that label.

Abbreviated manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      nodeSelector:
        workload-tier: compute
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: report-worker
              topologyKey: kubernetes.io/hostname
      containers:
        - name: worker
          image: registry.example.com/report-worker:2.1.0
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

The first two replicas can be placed on the two compute nodes. The remaining two replicas cannot be scheduled because required anti-affinity forbids reusing a hostname and there are no third or fourth compute nodes.

Remediation options:

- Add suitable compute nodes if separating replicas onto distinct nodes is mandatory.
- If the workload tolerates running multiple replicas on one node, switch anti-affinity to `preferred`.
- Use topology spread by zone or hostname for softer distribution if the goal is balance rather than an absolute prohibition.
- Verify the node pool has an autoscaler and a sufficiently high scale limit.

Do not remove anti-affinity before understanding its original purpose, as it may have been set to protect availability during node loss.

## 17. Common Fixes and Their Risks

| Measure | When appropriate | Risks to consider |
| --- | --- | --- |
| Adjust CPU/memory requests | Requests do not reflect actual usage and headroom | Resource starvation under load spikes, throttling, or OOM |
| Add nodes or increase node size | Capacity is genuinely insufficient | Cost, cloud quota, and provisioning time |
| Relax node affinity | Constraint is no longer needed | Workload may run on the wrong hardware/region |
| Convert required to preferred anti-affinity | Less-than-ideal placement is acceptable during node shortages | Replicas may co-locate on the same node, increasing blast radius |
| Add toleration | Workload is permitted on dedicated nodes | Pods may land on nodes reserved for other workloads |
| Adjust topology spread | Insufficient domains or overly strict skew policy | Reduces failure-domain dispersion |
| Fix StorageClass/PV topology | Volume binding does not match | Impacts volume provisioning and data |
| Increase ResourceQuota | Namespace limit is lower than approved demand | Increases cluster-wide resource contention |
| Increase node group max | Autoscaler is capped by scale limit | Ineffective if new nodes still fail constraints |
| Use priority/preemption | Critical workload needs precedence | Lower-priority workloads get disrupted |

All changes should follow the environment's configuration management process. For clusters managed via GitOps, update the desired state in Git so controllers do not revert live edits.

## 18. Common Diagnostic Mistakes

| Misconception | Why it is wrong | Correct check |
| --- | --- | --- |
| A Pending Pod is always a scheduler failure | Pending can be caused by image, volume, or kubelet after binding | Check `NODE` and Events |
| Low CPU usage means the node has room | The scheduler evaluates requests and allocatable | Check `Allocated resources` in node description |
| A toleration makes a Pod select a tainted node | A toleration only bypasses the taint barrier | Combine with `nodeSelector`/affinity to select nodes |
| Increasing replicas automatically fixes capacity | New Pods will also remain Pending | Check node pool and autoscaler |
| Adding any node solves scheduling | New nodes may lack required labels, zones, or GPUs | Check the node group template |
| Lowering requests is always the fastest fix | Can cause OOM, throttling, or eviction | Compare against peak usage and performance targets |
| Removing a failing node's taint lets Pods run | Does not fix `NotReady`/`Pressure` root causes | Restore the node condition |
| Disabling anti-affinity is always safe | Can pack replicas onto the same node | Confirm availability requirements before editing |
| A Pending PVC means insufficient CPU | Storage binding follows its own rules | Check PVC/PV/StorageClass/CSI |
| Missing Pod means the scheduler couldn't place it | Admission may have rejected Pod creation | Check `FailedCreate` and quota |

## 19. Post-Remediation Checklist

- [ ] The Pod has a `nodeName` and is bound to an appropriate node.
- [ ] The node is Ready and has no unresolved abnormal taints.
- [ ] Resource requests match capacity and the workload profile.
- [ ] Affinity, anti-affinity, topology spread, and tolerations match intended design.
- [ ] PVCs are bound, volumes attach/mount cleanly, and topology is compatible.
- [ ] `ResourceQuota` is sufficient and `LimitRange` does not inject unexpected defaults.
- [ ] The node autoscaler scaled successfully if additional capacity was required.
- [ ] Containers start and readiness probes succeed.
- [ ] Deployment/StatefulSet has the expected number of Available replicas.
- [ ] Service has appropriate EndpointSlices.
- [ ] Error ratio, latency, and service SLIs have returned to target.
- [ ] Configuration has been updated in Git if the cluster uses GitOps.

## 20. Self-Check Questions

1. Why does a Pending Pod not always mean the scheduler failed to find a node?
2. How does the scheduler use requests and allocatable capacity to determine whether a node has room?
3. How does a CPU request differ from a CPU limit in scheduling?
4. Why can a node with low CPU usage still report `Insufficient cpu`?
5. How does `nodeSelector` differ from preferred node affinity?
6. Does a toleration automatically select a tainted node?
7. How can required pod anti-affinity leave a Deployment short of replicas?
8. How does `topologySpreadConstraints` with `DoNotSchedule` behave when zones are insufficient?
9. How does `WaitForFirstConsumer` help handle volume topology?
10. Can `ResourceQuota` prevent Pods from being created, or does it only leave them Pending?
11. Which two parts of the capacity problem do HPA and Cluster Autoscaler address?
12. When can preemption help, and why does it not resolve an affinity conflict?

## 21. Conclusion

Unscheduled workloads usually stem from one of two categories: nodes lacking sufficient resources by requests/allocatable, or no node satisfying all placement constraints. Storage topology, quotas, taints, node conditions, extended resources, and autoscalers can also be involved in the same incident.

Start by confirming whether the Pod has been bound, read the `FailedScheduling` Events, and then systematically check resources, nodes, affinity/tolerations, topology, storage, and quotas. Change only the condition confirmed as the cause; after the Pod is bound, continue verifying kubelet, readiness, replicas, and SLIs to ensure the service has recovered.
