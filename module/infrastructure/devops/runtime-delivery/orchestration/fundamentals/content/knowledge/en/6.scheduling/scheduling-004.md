# Applying Node Labels and Hardware or Operating System Constraints

## Why Do Workloads Need to Select the Right Node?

A Kubernetes cluster can consist of nodes with varying configurations. Some nodes have standard CPUs, some have large memory, some carry GPUs, some run Linux, and others run Windows. Nodes may also reside in availability zones or machine groups with different storage, networking, and cost characteristics.

Without constraints, the scheduler can choose any node satisfying general scheduling conditions. That works for general-purpose workloads, but is insufficient for applications needing GPUs, large memory, a specific CPU architecture, or an OS compatible with the container image.

Kubernetes lets you attach **labels** to nodes and then use **nodeSelector** or **node affinity** to describe which nodes a Pod can or should run on. The scheduler matches these conditions against node labels during scheduling. This allows operations teams to route workloads by hardware capability, operating system, and infrastructure attributes.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand that node labels are descriptive metadata, while scheduling constraints are conditions the scheduler uses to pick nodes. Proper node selection must be combined with requests, available capacity, taints/tolerations, and actual cluster capabilities.

## What Is a Node Label?

A label is a key-value pair attached to a Kubernetes object. For nodes, labels describe machine or node-group attributes, such as:

- Operating system: **kubernetes.io/os=linux** or **kubernetes.io/os=windows**.
- CPU architecture: **kubernetes.io/arch=amd64** or **kubernetes.io/arch=arm64**.
- Region and zone: **topology.kubernetes.io/region** and **topology.kubernetes.io/zone**.
- Machine type: **node.kubernetes.io/instance-type**.
- Organization-defined node groups: **workload-tier=memory-optimized**, **accelerator=nvidia-gpu**, or **pool=backend**.

Some standard labels are applied automatically by Kubernetes or the cloud controller manager. Organization-defined labels need consistent naming conventions, values, and update procedures. Labels are metadata for locating and selecting nodes; by themselves, they do not install drivers, provision GPUs, or turn a node into a different kind of hardware.

You can inspect node labels using these commands:

~~~bash
kubectl get nodes --show-labels
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch,topology.kubernetes.io/zone
kubectl describe node <node-name>
~~~

The first command displays all labels, which can be very long. The **-L** option selects specific label columns for comparison. The describe command also shows capacity, allocatable, taints, conditions, and node details so operators can verify metadata against actual capabilities.

## Attaching and Managing Node Labels

Users with permission to update nodes can add or change labels using **kubectl label**:

~~~bash
# Label a memory-optimized node group
kubectl label node worker-memory-01 workload-tier=memory-optimized

# Label a GPU node group
kubectl label node worker-gpu-01 accelerator=nvidia-gpu

# Change an existing value
kubectl label node worker-memory-01 workload-tier=general --overwrite

# Remove a label
kubectl label node worker-memory-01 workload-tier-
~~~

Node names in the examples must be replaced with real names. The **--overwrite** option allows replacing an existing value. When deleting a label, a trailing hyphen at the end of the key name tells Kubernetes to remove that label.

Labels should be managed as part of infrastructure configuration. If nodes are recreated by an autoscaler or infrastructure tool, custom labels must be declared in node pool configurations or bootstrap mechanisms so they are applied automatically. If applied only manually, new nodes may lack the labels and workloads with matching constraints will fail to find suitable nodes.

You should establish who is permitted to apply labels carrying security or compliance meaning. If users can freely attach **trusted=true** to any node, sensitive workloads could be scheduled onto unverified nodes. For labels representing trust properties, control both the labeling source and node update permissions.

## nodeSelector: Exact Match Conditions

**nodeSelector** is the simplest way to require a Pod to run only on nodes having a set of labels with exact values. Every key-value pair declared in nodeSelector must match on the node.

For example, a workload that must only run on Linux AMD64 nodes:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: linux-amd64-worker
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: amd64
  containers:
    - name: app
      image: registry.example.com/team/app:v1.0.0
~~~

The node must carry both labels simultaneously. If the cluster has no node satisfying the condition, the Pod remains **Pending** and the scheduler emits an event explaining that no matching node was found.

nodeSelector works well for exact-match requirements such as OS, architecture, or a fixed node group. It cannot express conditions like "one of several values", "key exists", or "prefer if available". When greater expressiveness is needed, use node affinity.

## Node Affinity: Mandatory Conditions and Preferences

Node affinity extends node selection with expressions. Two commonly used condition types are:

- **requiredDuringSchedulingIgnoredDuringExecution:** mandatory condition when the scheduler selects a node. Nodes failing it are removed from the candidate list.
- **preferredDuringSchedulingIgnoredDuringExecution:** preference condition. The scheduler adds score for matching nodes, though it can still choose another node if no preferred option is available or preferred nodes fail other mandatory conditions.

The **IgnoredDuringExecution** portion means Kubernetes does not automatically evict a Pod from a node simply because labels change after the Pod was scheduled. The condition is checked at scheduling time; moving workloads after label changes requires a separate orchestration process.

The following example requires the workload to run on Linux, AMD64 architecture, and memory-optimized nodes. Among qualifying nodes, the scheduler prefers **zone-a**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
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
                  - key: kubernetes.io/arch
                    operator: In
                    values:
                      - amd64
                  - key: workload-tier
                    operator: In
                    values:
                      - memory-optimized
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 80
              preference:
                matchExpressions:
                  - key: topology.kubernetes.io/zone
                    operator: In
                    values:
                      - zone-a
      containers:
        - name: report-worker
          image: registry.example.com/analytics/report-worker:v2.0.0
          resources:
            requests:
              cpu: 500m
              memory: 2Gi
~~~

In the example, expressions within a single **nodeSelectorTerm** are combined using AND: the node must satisfy Linux, AMD64, and memory-optimized. If there are multiple nodeSelectorTerms, the terms are combined using OR: satisfying just one term satisfies the required section. The **weight** of a preference ranges from 1 to 100; a higher weight contributes more score toward node ranking, but does not guarantee the scheduler always selects that zone.

If a Pod declares both **nodeSelector** and **nodeAffinity.required...**, both sets of conditions must be satisfied. Thus, nodeSelector can be used for simple requirements and node affinity for additional conditions, while avoiding conflicting conditions that make the Pod unschedulable.

## Operators in matchExpressions

**matchExpressions** lets you describe conditions by key and value set. Common operators include:

| Operator | Meaning | Example |
| --- | --- | --- |
| **In** | Label must exist and its value must be in the specified list | kubernetes.io/os In [linux, windows] |
| **NotIn** | Label must not have a value in the specified list | workload-tier NotIn [batch] |
| **Exists** | Node must have a label with the specified key, regardless of value | accelerator Exists |
| **DoesNotExist** | Node must not have a label with the specified key | maintenance DoesNotExist |
| **Gt** | Label value must be greater than the given numeric value | cpu-generation Gt 3 |
| **Lt** | Label value must be less than the given numeric value | cpu-generation Lt 6 |

With **Gt** and **Lt**, both the label value and comparison value must be represented as valid integers. Do not use numeric operators to compare version strings like v2.10 against v2.9; use labels with numeric conventions or other appropriate expressions instead.

Some examples:

~~~yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: accelerator
              operator: Exists
            - key: workload-tier
              operator: NotIn
              values:
                - batch
~~~

The condition above requires the node to have label **accelerator** and for **workload-tier** not to carry the value **batch**. With NotIn, nodes lacking the label key at all can also satisfy the expression; if the key must exist, add an Exists expression for that key.

matchExpressions within a single term are combined with AND. To express alternative groups of conditions, create multiple terms inside nodeSelectorTerms.

## Constraints by Operating System and CPU Architecture

Container images are usually built for one or more specific operating systems and CPU architectures. If an image only supports Linux AMD64, running it on a Windows or ARM64 node can fail container creation or be incompatible with the runtime.

Useful standard labels:

- **kubernetes.io/os:** node operating system, typically **linux** or **windows**.
- **kubernetes.io/arch:** CPU architecture, such as **amd64**, **arm64**, **ppc64le**, or **s390x**.

For example, a workload supporting only Linux ARM64:

~~~yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: arm64
~~~

If an application publishes multi-architecture images via a manifest list, the container runtime can automatically pull the image matching the node's architecture. However, node constraints remain useful when applications have native libraries, performance needs, or dependencies only available on a specific platform.

For Windows workloads, beyond the **kubernetes.io/os=windows** label, you must ensure the Windows container version matches the node OS and runtime. Selecting the OS label alone is not enough to guarantee the image can run; verify the compatibility matrix across the image, Windows Server, and cluster infrastructure.

## Constraints by Hardware and Accelerators

### CPU- or Memory-Optimized Node Groups

Organizations can label nodes by node pool characteristics:

~~~bash
kubectl label node worker-mem-01 workload-tier=memory-optimized
kubectl label node worker-cpu-01 workload-tier=compute-optimized
~~~

Then workloads pick the appropriate group:

~~~yaml
spec:
  nodeSelector:
    workload-tier: memory-optimized
  containers:
    - name: analytics
      image: registry.example.com/data/analytics:v1.4.0
      resources:
        requests:
          cpu: "1"
          memory: 8Gi
        limits:
          cpu: "2"
          memory: 12Gi
~~~

The label selects the node type; **resources.requests** must still declare the CPU and memory the workload requires. The scheduler checks requests against remaining allocatable resources on the node. A node labeled memory-optimized that is out of available memory still cannot accept the Pod.

Do not use labels like memory-optimized as a substitute for declaring requests. Labels describe the machine group; requests describe how much capacity the Pod needs.

### GPUs and Device Resources

Running GPU workloads requires GPU hardware, drivers, and an appropriate device plugin or device allocation mechanism. The device plugin registers the extended resource with the kubelet so the device resource appears in node capacity/allocatable. Workloads must request the device resource, usually through **limits**.

The following example selects nodes carrying a GPU label and requests one NVIDIA GPU:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-inference
spec:
  nodeSelector:
    accelerator: nvidia-gpu
  containers:
    - name: inference
      image: registry.example.com/ml/inference:v3.2.0
      resources:
        limits:
          nvidia.com/gpu: 1
~~~

The **accelerator=nvidia-gpu** label helps choose the right node group. The **nvidia.com/gpu: 1** field asks the scheduler to allocate one unit of the GPU resource advertised by the device plugin. Having only the label without requesting the GPU resource will not reserve a device; conversely, declaring an extended resource when no node advertises it prevents the Pod from being scheduled.

Extended resource names depend on the device plugin or device allocation system. Inspect node capacity and allocatable before deploying:

~~~bash
kubectl describe node <gpu-node>
kubectl get nodes -o custom-columns=NAME:.metadata.name,ALLOCATABLE:.status.allocatable
~~~

### Distinguishing Labels, Resource Requests, and Taints

These three mechanisms answer three different questions:

- **Labels and nodeSelector/affinity:** what kind of node can or should the workload run on?
- **Resource requests/limits:** how much CPU, memory, or devices does the workload need?
- **Taints and tolerations:** does the node repel regular workloads or permit only authorized workloads?

For example, a GPU node might carry label **accelerator=nvidia-gpu** so GPU workloads can select it, while also carrying taint **dedicated=gpu:NoSchedule** so regular workloads are not placed there. The GPU Pod needs both node affinity or nodeSelector and a matching toleration. A toleration only allows the Pod to be considered on the tainted node; it does not force the Pod onto that node.

~~~yaml
spec:
  nodeSelector:
    accelerator: nvidia-gpu
  tolerations:
    - key: dedicated
      operator: Equal
      value: gpu
      effect: NoSchedule
  containers:
    - name: inference
      image: registry.example.com/ml/inference:v3.2.0
      resources:
        limits:
          nvidia.com/gpu: 1
~~~

A **NoSchedule** taint prevents Pods without a matching toleration from being scheduled onto the node. **PreferNoSchedule** expresses a preference to avoid the node, while **NoExecute** can evict running Pods from the node if they lack a matching toleration or exceeding toleration duration. Design taints and tolerations deliberately to prevent workloads from piling onto dedicated nodes unexpectedly.

## Protecting Labels Used for Trust Constraints

Some labels only describe performance, while others signify security or compliance requirements—for instance, nodes with access controls, security hardware, or belonging to a sensitive data processing domain. If users or kubelets on nodes can attach these labels themselves, sensitive workloads could be scheduled in the wrong place.

For security-sensitive labels, control who can update nodes and consider using the **NodeRestriction** admission plugin with the Node authorizer. Kubernetes supports labels under the **node-restriction.kubernetes.io** domain so administrators can mark attributes that kubelets cannot modify themselves when the corresponding protection mechanism is enabled. Example:

~~~yaml
metadata:
  labels:
    corp.example.node-restriction.kubernetes.io/secure-workload: "true"
~~~

Pods can require this label via node affinity or nodeSelector. However, merely using a special-looking label name provides no automatic protection. You must enable and verify the Node authorizer, NodeRestriction, RBAC permissions, and trusted administrative labeling processes.

## Monitoring and Diagnosing Unscheduled Pods

When node constraints mismatch, Pods usually remain **Pending**. The **FailedScheduling** event typically states reasons such as no nodes matching the selector, failing node affinity, insufficient CPU/memory, or taints the Pod does not tolerate.

Inspection workflow:

1. Check the Pod and whether a node has been selected.
2. Read events to learn which condition caused the scheduler to filter out nodes.
3. Verify actual labels on nodes against values required by the manifest.
4. Check requests, allocatable, and allocated resources.
5. Check taints on nodes and tolerations in the Pod.
6. Check other constraints such as volume topology, topology spread, or cluster policies.

Useful commands:

~~~bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get nodes --show-labels
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch,workload-tier,accelerator
kubectl describe node <node-name>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

For example, the manifest requests **workload-tier=memory-optimized** while the node is actually labeled **workload-tier=memory**. Those two values do not match, even if the node has ample RAM. Fix the label or manifest according to agreed conventions, then let the scheduler retry scheduling. Do not add labels arbitrarily just to make a Pod run if the node does not actually possess the characteristics the label represents.

An already-scheduled Pod will not automatically move simply because node labels change, because **IgnoredDuringExecution** conditions are not re-applied to running Pods. If you need to move workloads off nodes that no longer meet requirements, use proactive workflows such as updating the workload, draining the node, or replacing Pods after assessing impact.

## Practice: Selecting Nodes for Three Workload Types

Suppose a cluster has three node groups:

| Node group | Label | Key capability | Suitable workloads |
| --- | --- | --- | --- |
| General-purpose nodes | **workload-tier=general** | Balanced CPU and memory | Web APIs, background services |
| High-memory nodes | **workload-tier=memory-optimized** | Large RAM | Reporting, in-memory data processing |
| GPU nodes | **accelerator=nvidia-gpu** | GPUs advertised by device plugin | Inference, model training |

The operations team labels nodes according to node pool configuration, verifies **capacity** and **allocatable**, and then declares constraints per workload. Web APIs may not need a nodeSelector. Reporting tasks can require memory-optimized and appropriate memory requests. Inference requires the GPU label, extended resource, and toleration if GPU nodes carry a dedicated taint.

After deployment, the team checks whether Pods were assigned to the right node group, monitors actual resource usage, and watches scheduling events. If a workload fails to find a node, identify which constraint is too tight, which resource is short, or which label was misapplied. Relaxing conditions must be grounded in actual application compatibility.

## Principles for Designing Node Constraints

- Use standard labels for operating system, architecture, zone, and machine type whenever possible.
- Use custom labels with stable conventions for node pools or specialized capabilities.
- Choose nodeSelector for exact-match conditions; use node affinity when multiple values, complex logic, or preferences are needed.
- Use required conditions for mandatory compatibility requirements and preferred for optimal but substitutable choices.
- Combine labels with requests/limits so the scheduler verifies both node type and required resource quantities.
- For GPUs or special devices, request the extended resource advertised by the device plugin; labels only select the node group.
- Use taints/tolerations when dedicated nodes must be protected from unrelated workloads; remember tolerations do not select nodes on their own.
- Control labeling permissions, especially for labels indicating trust or compliance levels.
- Monitor FailedScheduling events and verify actual labels before editing manifests.

Node labels provide a way to describe machine capabilities and attributes in the cluster. nodeSelector and node affinity turn those attributes into scheduling conditions; requests ensure workloads ask for adequate resources; taints and tolerations help protect dedicated nodes. When these mechanisms work together properly, workloads land on nodes compatible with the OS, architecture, and hardware the application needs.
