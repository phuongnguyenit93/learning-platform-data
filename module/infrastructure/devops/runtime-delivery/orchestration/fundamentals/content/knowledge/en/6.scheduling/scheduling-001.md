# Translating Workload Requirements into Node Selection Constraints

## From Application Requirements to Scheduling Decisions

A workload may require a certain amount of CPU and memory, a specific GPU type, data located in a particular storage region, or placement close to services it frequently communicates with. These needs must be translated into attributes and constraints that the Kubernetes scheduler can evaluate when selecting a node for a Pod.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, scheduling bridges workload declarations and container execution on the cluster. Operators describe resources and placement conditions in the Pod specification; the scheduler filters out unsuitable nodes, scores the remaining nodes, and binds the Pod to one node. The kubelet on the selected node then coordinates with the container runtime to run the Pod.

A systematic approach is to translate each operational requirement into a constraint type:

| Workload requirement | Commonly used Kubernetes mechanism |
|---|---|
| Needs sufficient CPU, memory, or ephemeral storage | Container resource requests |
| Needs GPU, FPGA, or plugin-provided hardware resources | Extended resources and device plugins |
| Only run on nodes with specific labels or characteristics | nodeSelector or node affinity |
| Allowed to run on nodes reserved via taints | Toleration combined with an appropriate node selection condition |
| Needs to be close to or avoid another group of Pods | Pod affinity or pod anti-affinity |
| Needs replica distribution across nodes, zones, or failure domains | Topology spread constraints |
| Volume can only attach in one region or set of nodes | Storage topology, PV node affinity, and volume binding |
| Needs priority when the cluster lacks resources | Pod priority and preemption mechanism |

Not every preference should become a mandatory condition. Hard constraints guarantee a requirement is never violated, but can leave Pods in the Pending state if the cluster lacks suitable nodes. Soft preferences help the scheduler prioritize better choices while still allowing execution elsewhere when needed. You must clearly distinguish which requirements are mandatory and which are only preferences.

## 1. How Does the Scheduler Select a Node?

Kubernetes schedules Pods, not individual containers. When a new Pod without an assigned target node is created, kube-scheduler watches that Pod and looks for a node that satisfies the Pod's conditions.

The scheduling process can be described through its main stages:

1. **Filtering:** checks each node and eliminates nodes that do not satisfy mandatory conditions, such as insufficient resources based on requests, mismatched node selectors, untolerated taints, or unmet volume constraints.
2. **Scoring:** scores the remaining nodes according to enabled scheduling plugins and policies. Criteria may consider resource allocation levels, affinity, topology, and other preferences.
3. **Binding:** records the selected node onto the Pod via the Kubernetes API. The kubelet on that node observes the assigned Pod and begins execution.

~~~mermaid
flowchart TD
    P[Unassigned Pod] --> F[Filtering: eliminate unsuitable nodes]
    F --> Q{Feasible nodes available?}
    Q -- No --> W[Pod remains Pending]
    W --> R[Read Events and adjust constraints or resources]
    R --> F
    Q -- Yes --> S[Scoring: score feasible nodes]
    S --> B[Binding: assign Pod to node]
    B --> K[Kubelet on node receives Pod]
    K --> C[Runtime creates and runs containers]
~~~

The scheduler does not simply pick the node with the most idle CPU. It evaluates allocated requests, limits, and placement constraints according to scheduler configuration. If no node passes filtering, the Pod is not assigned to a node and typically stays Pending. Pod Events are the first place to check which condition is blocking scheduling.

## 2. Translating CPU, Memory, and Resource Needs into Requests

### Requests Are the Basis for the Scheduler to Evaluate Admission Capacity

Containers declare resources in the resources field:

- **requests.cpu:** the amount of CPU the container requires to be guaranteed for scheduling. CPU is expressed in cores or millicores; for example, 500m equals half a core.
- **requests.memory:** the requested amount of memory, typically using units such as Mi or Gi.
- **requests.ephemeral-storage:** ephemeral storage needs on the node, for example for the writable layer, logs, and temporary Pod data.
- **limits:** resource usage limits when the container runs, enforced by the runtime and operating system mechanisms.

The scheduler primarily uses requests to calculate Pod admission capacity. It does not rely solely on the CPU or memory currently consumed by processes at that moment. A node that appears lightly loaded can still reject a Pod if total allocated requests nearly exhaust its allocatable resources.

Nodes advertise **capacity** and **allocatable**. Allocatable is the portion of resources available for Pods after reserving space for the system and essential processes. When evaluating a new Pod, the scheduler considers the requests of already assigned Pods and the effective requests of the new Pod against allocatable resources.

For example, a node has 8 CPU capacity but 7 CPU allocatable. If existing Pods are counted as requesting 6.5 CPU in total, a new Pod requesting 1 CPU cannot be scheduled on that node even if observed actual CPU usage is only 30%.

### Requests and Limits Do Not Replace Each Other

| Declaration | Primary role | Impact on scheduling |
|---|---|---|
| requests.cpu | Expected CPU allocated to the container | Counted when evaluating admission capacity |
| limits.cpu | Maximum CPU the container can use via runtime/kernel enforcement | Not CPU reserved by the scheduler in place of requests |
| requests.memory | Expected memory needed by the container | Counted when evaluating admission capacity |
| limits.memory | Memory limit of the container | Does not replace requests in admission capacity calculation |
| requests.ephemeral-storage | Ephemeral storage demand | Can affect node selection decisions |

If only limits are set without requests, Kubernetes may populate requests based on default rules or a namespace LimitRange. Therefore, you should inspect the Pod after admission defaulting to understand the effective values. Do not assume requests always equal a value inferred solely by the YAML author.

For multi-container Pods, the scheduler calculates Pod requests according to the Pod effective resource rules, including how init containers and Pod-level resource fields are handled if used. Thus, it is not always just the sum of concurrently running application container requests. When a workload has heavy init containers, resource requirements during initialization must also be factored in.

### Example Resource Declaration

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  containers:
    - name: worker
      image: example/report-worker:v1
      resources:
        requests:
          cpu: 500m
          memory: 512Mi
          ephemeral-storage: 1Gi
        limits:
          cpu: "1"
          memory: 1Gi
          ephemeral-storage: 2Gi
~~~

In the example, the scheduler uses requests to evaluate whether a node has sufficient allocatable resources. Limits set caps while the container runs. If requests are declared too low relative to actual demand, the workload can be packed onto a node and later suffer resource contention or get OOMKilled. If requests are too high, many nodes may be filtered out even if the application rarely consumes all requested resources.

## 3. Selecting Nodes by Label: nodeSelector and Node Affinity

Nodes can be labeled to describe hardware groups, environments, geographic regions, node types, or operational roles. Pods use these labels to restrict or prioritize where they run.

Some common standard labels:

| Label key | Common meaning |
|---|---|
| kubernetes.io/arch | CPU architecture, e.g., amd64 or arm64 |
| kubernetes.io/os | Node operating system |
| topology.kubernetes.io/region | Geographic region |
| topology.kubernetes.io/zone | Availability zone |
| kubernetes.io/hostname | Node name |
| node.kubernetes.io/instance-type | Machine type or instance type |

Custom labels such as **node-pool=general** or **accelerator=nvidia** can be used by an organization to represent node groups. Labels must be managed consistently; if a workload relies on a label that nodes lack, the scheduler will not find a suitable node.

### nodeSelector: Simple and Mandatory Condition

nodeSelector requires the node to have all declared key/value pairs. This is a concise way to select a node group:

~~~yaml
spec:
  nodeSelector:
    node-pool: general
    kubernetes.io/arch: amd64
~~~

The Pod can only be scheduled on nodes that have both **node-pool=general** and **kubernetes.io/arch=amd64**, while also satisfying other conditions such as resources and taints. nodeSelector is a hard constraint; if no node matches, the Pod will stay Pending.

### node affinity: Expressing More Flexible Conditions

Node affinity supports expressions and two requirement levels:

- **requiredDuringSchedulingIgnoredDuringExecution:** mandatory condition during scheduling. Nodes that do not satisfy it are filtered out. If node labels change after the Pod is already running, this condition alone does not automatically evict the Pod from the node.
- **preferredDuringSchedulingIgnoredDuringExecution:** preference condition. The scheduler adds score to matching nodes, but can still pick another node if no better option exists.

For example, a workload must run in the general node pool but prefers the amd64 architecture:

~~~yaml
spec:
  nodeSelector:
    node-pool: general
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: kubernetes.io/arch
                operator: In
                values:
                  - amd64
~~~

Commonly used operators in matchExpressions:

| Operator | Meaning |
|---|---|
| In | Label value is in the specified list |
| NotIn | Value is not in the list |
| Exists | Label exists |
| DoesNotExist | Label does not exist |
| Gt | Numeric value is greater than the comparison value |
| Lt | Numeric value is less than the comparison value |

Within a single nodeSelectorTerm, expressions are combined with AND. Multiple nodeSelectorTerms within the same required node affinity are combined with OR. nodeSelector can be combined with node affinity; in that case, conditions from both must be satisfied.

The **weight** field of preferred affinity ranges from 1 to 100 and affects the corresponding priority score. It is not a probability percentage and does not guarantee that the node will always be selected.

The **IgnoredDuringExecution** suffix in the field name serves as a reminder that Kubernetes checks the condition at scheduling time. It is not a mechanism that continuously evicts Pods if labels change later. If workload placement needs to change, operators must use an appropriate rollout or orchestration process.

## 4. Taints and Tolerations: Reserving Nodes for Suitable Workload Groups

Node affinity selects nodes based on labels. **Taints** cause a node to repel or restrict Pods that lack a corresponding toleration. This mechanism is commonly used to reserve nodes for special workloads, such as GPUs, sensitive tasks, or nodes with dedicated roles.

Three main effects:

| Effect | Behavior |
|---|---|
| NoSchedule | Do not schedule new Pods if the Pod lacks a matching toleration |
| PreferNoSchedule | Try to avoid the node for Pods without a toleration, but this is a soft preference |
| NoExecute | Pods without a matching toleration can be evicted from the node; Pods with tolerationSeconds can remain for that duration |

For example, an administrator taints a GPU node:

~~~bash
kubectl taint nodes node-gpu-01 workload=gpu:NoSchedule
kubectl label nodes node-gpu-01 accelerator=nvidia
~~~

A Pod needing a GPU can declare:

~~~yaml
spec:
  nodeSelector:
    accelerator: nvidia
  tolerations:
    - key: workload
      operator: Equal
      value: gpu
      effect: NoSchedule
~~~

The two mechanisms have different roles. A toleration only allows the Pod to be considered on the tainted node; it does not select that node on its own, nor does it guarantee the node has enough GPUs. nodeSelector or node affinity helps select the right node group. Resource requests and other conditions must still be satisfied.

Do not mechanically add tolerations for every taint. Doing so can cause workloads to run on nodes reserved for the system or other application groups. Tolerations should reflect justified workload needs.

## 5. Placing Pods Close Together or Avoiding Co-location

Some applications need Pods close together to reduce latency, or need replicas spread out to prevent a single node or failure domain from taking down the entire service. Kubernetes has two groups of mechanisms related to relative placement between Pods.

### Pod affinity

Pod affinity lets a Pod prefer or require placement within the same topology domain as Pods matching a selector. For example, a worker needs to run close to cache Pods to reduce cross-node traffic. The topology domain is determined by a topologyKey such as hostname or zone.

### Pod anti-affinity

Pod anti-affinity lets a Pod avoid sharing the same topology domain with existing Pods matching a selector. For example, replicas of a service can be required to sit on different nodes:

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

This is a hard condition by hostname. If the cluster only has one suitable node, the next replica cannot be scheduled. Use preferred anti-affinity if you only want to encourage spreading and accept co-location on the same node when necessary.

Pod affinity and anti-affinity can use namespaceSelector or namespaces to scope which Pods are evaluated. Choose selectors and namespace scopes accurately; an overly broad selector can create unintended placement constraints.

## 6. Spreading Replicas Across Topology

Pod anti-affinity can spread replicas, but with many workloads or multiple failure domains, **topologySpreadConstraints** often expresses distribution goals more clearly.

Key fields:

- **maxSkew:** maximum allowed difference between the number of Pods matching the selector across evaluated topology domains.
- **topologyKey:** node label defining the domain, such as hostname or zone.
- **whenUnsatisfiable:** how to handle situations where adding the Pod would violate maxSkew. DoNotSchedule is hard; ScheduleAnyway is a soft preference.
- **labelSelector:** identifies the set of Pods counted to calculate distribution.
- **minDomains:** in applicable configurations, specifies the minimum number of topology domains required to evaluate skew; understand the behavior clearly when the cluster lacks domains.

Example requiring three web replicas to be evenly distributed across zones:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: web
      containers:
        - name: web
          image: nginx:1.27
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
~~~

With eligible nodes across two zones, a maxSkew target of 1 drives a distribution such as 2 replicas in the first zone and 1 replica in the second zone, rather than packing all three into one zone. When using DoNotSchedule, if eligible topology domains or nodes are insufficient, Pods can stay Pending. Check node labels, taints, affinity, and resource conditions together.

Topology spread only counts Pods matching labelSelector in eligible domains according to scheduler rules. The **topology.kubernetes.io/zone** label must be set accurately on nodes. If the cluster has only one zone or nodes in other zones are filtered out by other constraints, the distribution target may not be met.

When spreading is only a preference, **ScheduleAnyway** lets the scheduler continue selecting nodes and add score to reduce skew. This avoids an overly strict topology constraint halting scheduling, though it does not guarantee absolute even distribution.

## 7. Combining Scheduling with Storage

A Pod using a PersistentVolume can have its placement restricted by where the volume exists. For example, a block volume can only attach to nodes in one availability zone. If the scheduler picks a node in a different zone, the Pod cannot mount the volume even if CPU and memory are sufficient.

Kubernetes can represent PersistentVolume placement restrictions via node affinity. The scheduler must evaluate Pod constraints together with volume constraints to find a compatible node.

With a StorageClass using **Immediate** volume binding mode, a volume may be provisioned or bound before knowing which node the Pod will run on. This can create topology conflicts when the volume exists in only one zone.

A StorageClass using **WaitForFirstConsumer** delays volume binding or provisioning until a Pod uses it. The scheduler can then coordinate topology selection for both the Pod and the volume, helping ensure the volume is created in a location compatible with a node that can run the Pod.

Illustrative StorageClass configuration example:

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-wffc
provisioner: example.csi.storage.k8s.io
volumeBindingMode: WaitForFirstConsumer
~~~

The provisioner name in the example is a placeholder and must be replaced with the environment's CSI driver. Do not copy this configuration directly into a cluster without verifying the driver and topology supported by the storage backend.

When a Pod using a PVC is Pending, inspect scheduler events, PVC/PV status, StorageClass, CSI provisioner, and volume node affinity. Simply increasing CPU or removing node affinity will not resolve a storage zone conflict.

## 8. Specialized Hardware Resources and Dedicated Nodes

GPUs, FPGAs, and certain other devices are represented by Kubernetes as **extended resources** advertised by a device plugin or corresponding integration mechanism. Nodes advertise allocatable amounts; Pods request the exact resource name.

Example container declaration needing one GPU:

~~~yaml
resources:
  limits:
    nvidia.com/gpu: 1
~~~

The resource name depends on the plugin and environment. A node is only considered suitable if it advertises the corresponding resource and has enough allocatable quantity left. Tolerations may be needed if GPU nodes are tainted; node affinity or a selector can be used to target a specific GPU group.

Besides GPUs, workloads may require a specific CPU architecture, network devices, hugepages, or other extended resources. Verify:

- Does the node advertise the exact resource key and allocatable quantity?
- Is the device plugin or driver healthy on the node?
- Does the image support the node's CPU architecture and operating system?
- Does the workload declare the required requests, limits, and tolerations?
- Does the device allocation policy restrict device sharing or access?

Declaring a resource only helps the scheduler find a node with that advertised resource. It does not prove that drivers, libraries inside the image, or the application are ready to use the device.

## 9. Priority and Preemption When the Cluster Lacks Resources

When no node has sufficient resources for a Pod, the scheduler can consider **preemption** if the Pod has higher priority and policy allows it. Preemption can terminate one or more lower-priority Pods to free resources for the higher-priority Pod.

Priority is represented by a PriorityClass and the priorityClassName field in the Pod. Example:

~~~yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: critical-batch
value: 100000
globalDefault: false
description: "Priority for critical batch workloads"
~~~

Pod reference:

~~~yaml
spec:
  priorityClassName: critical-batch
~~~

A higher priority value can give the Pod scheduling preference and allow it to preempt lower-priority Pods if preemption makes the Pod feasible. Preemption does not guarantee resolving every Pending case: it cannot fix mismatched node affinity, untolerated taints, conflicting volume topology, or unfreeable resource shortages. **preemptionPolicy: Never** can be used when a Pod should receive scheduling queue priority without preempting other Pods.

PriorityClasses must be governed carefully. If many workloads assign themselves very high priority, priority policy loses meaning and can disrupt other workloads.

## 10. Example: Translating Workload Requirements into Configuration

Suppose a web service has these requirements:

- Run three replicas for continuous serving.
- Run only on the general node pool.
- Prefer amd64 nodes.
- Spread replicas across zones to reduce single-zone failure risk.
- Each Pod requires at least 200m CPU and 256Mi memory.

First, operators must ensure the node pool is labeled **node-pool=general**, nodes have appropriate zone labels, and those nodes have sufficient allocatable resources. A Deployment manifest can express these requirements as follows:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      nodeSelector:
        node-pool: general
      affinity:
        nodeAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 80
              preference:
                matchExpressions:
                  - key: kubernetes.io/arch
                    operator: In
                    values:
                      - amd64
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: web
      containers:
        - name: web
          image: nginx:1.27
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: 500m
              memory: 512Mi
~~~

In this configuration:

1. **replicas** sets a target of three Pods.
2. **nodeSelector** filters out nodes outside the general pool.
3. **preferred node affinity** boosts score for amd64 nodes without making architecture a mandatory condition.
4. **topologySpreadConstraints** requires spreading replicas across zones with a maxSkew of 1.
5. **resources.requests** provides resource demand so the scheduler can calculate admission capacity.
6. **limits** caps resource consumption when the container runs.

If the application only has an amd64 image and cannot run on another architecture, the architecture condition must be changed to required node affinity or nodeSelector. If the cluster has only one zone, a hard topology constraint may prevent meeting the distribution target; adjust requirements or add infrastructure before deploying.

## 11. Diagnosing Unscheduled Pods

When a Pod is Pending, read Events first to see why the scheduler filtered out nodes:

~~~bash
# View Pods and assigned nodes
kubectl get pods -o wide

# View Pod details, conditions, and Events
kubectl describe pod <pod-name> -n <namespace>

# View node labels and taints
kubectl get nodes --show-labels
kubectl describe node <node-name>

# View topology, pool, and architecture labels in columns
kubectl get nodes -L node-pool,topology.kubernetes.io/zone,kubernetes.io/arch

# View latest events in the namespace
kubectl get events -n <namespace> --sort-by=.lastTimestamp

# Check quotas, limits, and storage
kubectl get resourcequota,limitrange -n <namespace>
kubectl get pvc -n <namespace>
kubectl get storageclass
~~~

Some common messages:

| Clue in Events | What to check |
|---|---|
| Insufficient cpu | Pod CPU requests and total requests on nodes |
| Insufficient memory | Memory requests, allocatable, and workloads consuming resources |
| Insufficient ephemeral-storage | Ephemeral storage demand and node capacity |
| node(s) didn't match Pod's node affinity/selector | Node labels, nodeSelector, and required node affinity |
| node(s) had untolerated taint | Taints on nodes and tolerations on the Pod |
| topology spread constraint | Number of eligible domains, topology labels, selector, and maxSkew |
| node(s) had volume node affinity conflict | PV zone or node affinity incompatible with the Pod |
| pod has unbound immediate PersistentVolumeClaims | PVC, StorageClass, and provisioner |

Do not delete all constraints when encountering Pending. Determine which requirements are mandatory for the application and which are only preferences. If a workload needs a GPU or data only present in one zone, removing constraints can let the Pod run where it cannot operate properly.

## 12. Trade-offs to Consider When Designing Constraints

| Choice | Benefit | Risk if configured too strictly |
|---|---|---|
| Requests close to demand | Scheduler allocates resources appropriately | Requests too high reduce Pod placement ability; too low cause contention |
| Required node affinity | Guarantees workload only runs on qualifying nodes | Missing labels or insufficient nodes leave Pods Pending |
| Preferred node affinity | Steers workload toward desired nodes while staying flexible | Does not guarantee the Pod always runs on preferred nodes |
| Toleration | Allows workload to use nodes with matching taints | Overly broad tolerations can place workloads on unintended nodes |
| Hard pod anti-affinity | Separates replicas by topology key | Cluster lacking nodes/domains may fail to schedule replicas |
| Hard topology spread | Controls replica count skew across domains | Missing zones or eligible nodes can leave Pods Pending |
| Volume topology | Keeps Pod and data where the volume can attach | Storage and node constraints may conflict |
| High priority | Increases scheduling likelihood under contention | Preemption can disrupt lower-priority workloads |

Good design starts from application requirements, picks the least complex mechanism that satisfies them, and verifies on a real cluster. Avoid stacking multiple hard conditions without a clear reason.

## 13. Check Your Understanding

1. Does the scheduler use requests or current CPU usage to evaluate Pod admission capacity? **The scheduler uses effective requests along with allocatable resources and other constraints; instantaneous usage does not replace requests.**
2. How do nodeSelector and required node affinity differ? **nodeSelector expresses simple mandatory label pairs; required node affinity supports more flexible expressions.**
3. Does a toleration force a Pod to run on a node carrying the matching taint? **No. A toleration only allows the Pod to be considered on that node; a selector or affinity is needed to select the node group.**
4. When should topology spread be used? **When you need to control Pod distribution across nodes, zones, or failure domains with an explicit skew limit.**
5. Why can a PVC leave a Pod Pending even when nodes still have CPU and memory? **The volume may be restricted by topology or not yet bound/provisioned; the scheduler must find a node compatible with both the Pod and the volume.**
6. Can preemption solve every Pending reason? **No. It can only free resources in certain situations; it cannot fix incompatible selectors, affinity, taints, or volume topology.**

Translating workload requirements into scheduling constraints is the process of clarifying minimum resources, node types, relative placement, storage topology, and priority levels. Requests help the scheduler calculate admission capacity; labels and affinity identify suitable nodes; taints/tolerations control which workloads are permitted on nodes; pod affinity and topology spread tune distribution. When a Pod is Pending, trace Events and verify each condition to pinpoint the exact cause before changing configuration.
