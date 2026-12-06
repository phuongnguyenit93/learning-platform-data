# Managing Specialized Resources Such as GPUs or Accelerators

A workload requiring a GPU, FPGA, or specialized accelerator must be scheduled onto a node with the right hardware and sufficient remaining device resources. CPU and memory are standard resources that Kubernetes manages directly; many specialized devices are integrated into the cluster via **extended resources** and vendor **device plugins**.

When configured properly, a Pod can request a quantity of devices through resource declarations. The scheduler selects only nodes with enough advertised resources; kubelet coordinates with the device plugin to allocate devices to containers. This mechanism allows workloads to declare hardware requirements explicitly and lets controllers manage the Pod lifecycle just like other workloads.

## 1. Why Do GPUs and Accelerators Need Separate Mechanisms?

GPUs, FPGAs, video-processing units, SmartNICs, and other accelerators do not behave like standard CPU and memory. They typically require dedicated drivers, runtimes, libraries, and device-allocation methods. A container wanting to use a GPU must be granted access to the appropriate device on the node, and software inside the image must be compatible with the host's driver and runtime.

Key operational questions include:

- Which nodes have the right type and version of the device?
- How many device units remain free for the scheduler to place a Pod?
- Does a Pod receive an entire device or share it with other Pods?
- Are the driver, runtime, and device plugin ready on the node?
- Does the device have special CPU, memory, or NUMA locality requirements?
- When the Pod terminates, is the device reclaimed and safely reallocated?

Kubernetes does not automatically install GPU drivers or turn a physical device into a schedulable resource. The hardware vendor or cluster platform must supply the corresponding integration components.

## 2. Extended Resources

An **extended resource** is a resource advertised by an administrator or vendor integration component so Kubernetes can schedule against it. Resource names typically follow the form `vendor-domain/resource-name`, such as `nvidia.com/gpu` or `example.com/fpga`.

Unlike CPU and memory, extended resources are usually counted in whole integers. A node can advertise four GPUs; the scheduler can place Pods requesting a total of at most four GPUs on that node, subject to already-allocated resources and other scheduling conditions.

| Characteristic | CPU / Memory | Extended Resource Such as GPU |
| --- | --- | --- |
| Representation | CPU can use millicores; memory uses bytes or units such as Mi/Gi | Typically an integer number of devices or plugin-advertised device units |
| Overcommitment | Request and limit can differ; CPU can be throttled, memory can OOM | The scheduler does not overcommit extended resources in the usual way |
| Information source | Kubelet aggregates node resources and configuration | Device plugin registers and reports devices to kubelet |
| Container allocation | Cgroups and runtime resource mechanisms | Device plugin coordinates assigning specific devices to containers |
| Shareability | CPU and memory are normally shared across containers by quota | Depends on the device and sharing mechanism supported by the plugin/vendor |

Kubernetes uses resources advertised by the node in `Capacity` and `Allocatable` to evaluate Pod placement feasibility. `Capacity` represents the total recognized resources; `Allocatable` is the amount available for allocation to workloads after accounting for system reservations and related settings.

For extended resources, specifying a quantity in `limits` automatically sets the corresponding request to the same value if no separate request is declared. If both request and limit are declared, the two values must be equal. You cannot request fractional GPUs using standard extended-resource syntax; sharing or partitioning a GPU requires configuring a specialized vendor mechanism.

## 3. Device Plugins Bridge Devices and Kubelet

Kubernetes defines the Device Plugin API so vendors can integrate specialized hardware without modifying Kubernetes source code. A device plugin typically runs as a DaemonSet on nodes that require the device.

General workflow:

1. The device plugin discovers physical or logical devices on the node, such as GPUs, FPGAs, or accelerators.
2. The plugin registers with kubelet and advertises the extended resource name along with the list of allocatable devices.
3. Kubelet updates the Node's resource information so the control plane and scheduler know how many devices the node has.
4. When the scheduler places a Pod requesting devices onto the node, kubelet calls the plugin to allocate specific devices for the container.
5. The plugin returns the information needed for the container to access the devices, such as device nodes, mounts, environment variables, or runtime configuration per the plugin's mechanism.
6. When the container terminates, kubelet and the plugin handle reclaiming the devices according to the integration protocol.

```mermaid
sequenceDiagram
    participant P as Device plugin
    participant K as Kubelet
    participant N as Node API
    participant S as Scheduler
    participant C as Container runtime
    P->>K: Register device plugin
    P->>K: Report device list and health
    K->>N: Update Capacity / Allocatable
    S->>N: Read node resources
    S->>N: Bind Pod requesting GPU to node
    K->>P: Allocate device for container
    P-->>K: Device access details
    K->>C: Create container with device config
    C-->>K: Container running
```

A device plugin does not necessarily install drivers or application libraries. A GPU deployment typically requires multiple components working together: host drivers, container runtime integration, the device plugin, an image with compatible user-space libraries, and vendor device-management tools.

If the plugin stops or fails to register, the node may stop advertising device resources to the scheduler. If the driver or runtime malfunctions, the Pod may still be scheduled, yet the container cannot use the GPU.

## 4. Declaring GPUs in a Pod

Once the device plugin is registered and the node advertises GPU resources, a Pod can request a GPU count under `resources.limits`.

Example Job running an image-processing task using one GPU:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: image-inference
spec:
  backoffLimit: 2
  template:
    metadata:
      labels:
        app: image-inference
    spec:
      restartPolicy: Never
      containers:
        - name: inference
          image: example.com/ml/image-inference:1.0
          args: ["--model", "/models/model.bin"]
          resources:
            limits:
              nvidia.com/gpu: 1
```

`nvidia.com/gpu` is the resource name commonly advertised by the NVIDIA device plugin; this name is not a built-in default GPU resource across every cluster. When using another vendor, specify the exact resource name registered by its plugin. The image in this example must include libraries compatible with the node's driver and runtime.

When the scheduler processes the Pod, it selects only nodes with at least one unit of `nvidia.com/gpu` available in allocatable and meeting all other constraints. Kubelet on the node then coordinates with the device plugin to assign a specific GPU to the container.

### Selecting the Right GPU Node

Extended resources already restrict the Pod to nodes carrying the device. However, a cluster may have multiple GPU models or differently configured nodes. In such cases, use node labels, node affinity, and taints/tolerations to target the right machine pool.

For example, nodes labeled by an administrator with `accelerator.example.com/model: gpu-x` and tainted to dedicate them to GPU workloads:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-worker
spec:
  restartPolicy: Never
  nodeSelector:
    accelerator.example.com/model: gpu-x
  tolerations:
    - key: accelerator
      operator: Equal
      value: "true"
      effect: NoSchedule
  containers:
    - name: worker
      image: example.com/ml/trainer:1.0
      resources:
        limits:
          nvidia.com/gpu: 1
```

`nodeSelector` requires the Pod to run only on nodes bearing the selected label. The toleration permits the Pod to be placed on nodes carrying the matching taint; tolerations do not select nodes by themselves. The Pod must still request the GPU and satisfy other scheduling conditions. The labels and taints in this example are administrator conventions, not automatically created by the Pod manifest.

If a cluster has multiple accelerator models, use labels describing model, architecture, memory capacity, or compatibility with clear naming conventions. Do not rely solely on node names or assume all GPUs in a cluster are equivalent.

## 5. GPU Resources and Device Sharing Approaches

In common deployments, requesting `nvidia.com/gpu: 1` assigns one GPU to the container. Whether multiple Pods can share a single GPU depends on plugin configuration and hardware capabilities; Kubernetes does not automatically partition GPU memory or guarantee isolation between processes simply because two Pods are placed on the same node.

Common allocation approaches:

| Allocation Mode | How It Works | Strengths and Limitations |
| --- | --- | --- |
| Exclusive device | One workload receives one or more physical GPUs | More predictable performance and isolation; utilization may be low for small workloads |
| MIG (Multi-Instance GPU) | Hardware splits a compatible GPU into instances with dedicated resources | Can allocate isolated instances; depends on GPU model, driver, and plugin configuration |
| Time-slicing | Plugin lets multiple workloads alternate using the same GPU | Increases device utilization; does not equate to hardware isolation or guaranteed dedicated GPU memory |
| Vendor sharing/MPS mechanism | Runtime or plugin coordinates multiple processes using a GPU | Behavior, limits, and isolation depend on the specific implementation |

### MIG

MIG is a hardware feature on certain compatible GPU families that partitions a GPU into instances with compute and memory resources sliced according to supported profiles. The device plugin can advertise each instance as a separate extended resource type, such as resource names prefixed with `nvidia.com/mig-...` depending on configuration.

The scheduler sees those advertised instances as allocatable resource units. Operators must configure MIG on the node, install compatible drivers/plugins, and verify actual resource names before writing manifests. Not every GPU model supports MIG.

### Time-Slicing

Time-slicing allows multiple workloads to time-share GPU execution. Some device plugins can advertise multiple logical units for one physical GPU so the scheduler places multiple Pods. However, these logical units do not necessarily have dedicated GPU memory or fault isolation like a MIG instance. One workload consuming all memory or overloading the GPU can affect neighboring workloads.

Do not treat the number of logical resources advertised by time-slicing as independent physical GPUs. Check how the plugin calculates counts, concurrency limits, monitoring policies, and actual isolation levels.

## 6. Topology, NUMA, and Performance

On some nodes, GPUs, NICs, and CPUs are connected across different sockets or NUMA nodes. If a container uses CPUs on one NUMA node while its GPU or NIC sits on another NUMA node, data may have to traverse interconnects, increasing latency or reducing bandwidth.

Kubernetes includes node-level resource alignment mechanisms:

- **CPU Manager:** can assign exclusive CPU cores to containers under configured policies, often useful for workloads needing consistent performance.
- **Topology Manager:** gathers topology hints from CPU Manager, Device Manager, and related components to attempt aligning resources along NUMA locality.
- **Device plugin topology hints:** plugins can report which NUMA node a device attaches to so kubelet factors that into alignment decisions.
- **Node affinity and topology spread:** select node groups or distribute workloads across appropriate domains, such as nodes with specific GPU types or network zones.

Topology Manager operates at the kubelet level on each node; it does not replace the scheduler and does not migrate workloads across nodes automatically. Alignment effectiveness depends on the Topology Manager policy, CPU Manager settings, plugins, and hardware. For performance-sensitive workloads, verify actual NUMA topology and benchmark rather than assuming requesting a GPU automatically ensures optimal CPU/GPU locality.

## 7. Combining GPUs with CPU, Memory, and Storage

A Pod using a GPU still consumes system CPU and memory. If you request only a GPU without declaring CPU/memory requests, the scheduler may place the Pod on a node with a free GPU that lacks enough CPU or memory for the task.

Example explicitly declaring both system resources and a GPU:

```yaml
resources:
  requests:
    cpu: "4"
    memory: 16Gi
  limits:
    cpu: "8"
    memory: 24Gi
    nvidia.com/gpu: 1
```

This is an illustrative container `resources` block. When declaring an extended resource, setting only the GPU limit causes Kubernetes to use the same value as the request; if both are declared, GPU request and limit must match. CPU and memory can have different requests and limits per the workload's resource policy.

ML workloads often require model artifacts and datasets as well. PVCs, object storage, or local caches can affect startup time and performance. If a volume is bound to a specific zone, the scheduler must satisfy both storage constraints and GPU requirements simultaneously; a node with a free GPU is not necessarily a valid candidate for the Pod.

## 8. Operations and Security for Specialized Devices

Accelerators typically require access to device nodes and host drivers. Therefore, software supply chains and access permissions must be tightly controlled.

- Use drivers and device plugins from trusted sources, pinned to versions compatible with the cluster's kernel, runtime, and Kubernetes version.
- Install plugins only on nodes with matching hardware, typically via node selectors, affinity, or appropriate DaemonSet configuration.
- Restrict workloads to GPU node pools using labels and taints when the cluster separates resource pools.
- Do not grant `privileged`, mount all of `/dev`, or expose the host filesystem to applications without a clear technical justification.
- Apply ServiceAccounts and RBAC following least privilege. Regular application Pods do not need Node or device plugin administrative privileges.
- Monitor temperature, utilization, device memory, hardware errors, and driver health using appropriate vendor tooling.
- Control images and CUDA/ROCm or matching runtime libraries to avoid conflicts with host drivers.

A device plugin may need elevated privileges to access devices and kubelet sockets. It is an infrastructure component that should be deployed, updated, and governed as a trusted part of the node; do not replicate those privileges across every GPU-using Pod.

## 9. Resource Quotas and Cross-Namespace Device Allocation

When multiple teams share a GPU cluster, administrators need to cap how many devices each namespace may request. Kubernetes ResourceQuota can apply quotas to extended resources via the corresponding request field.

Example capping a namespace to requesting at most four GPUs:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: gpu-quota
  namespace: ml-team
spec:
  hard:
    requests.nvidia.com/gpu: "4"
```

The resource name must match the exact name advertised by the device plugin. A quota caps aggregate requests in the namespace; it does not create additional GPUs, guarantee devices are always free, or fairly share them among Pods automatically. The scheduler must still find a node with available devices meeting all constraints.

For clusters with multiple GPU models or MIG profiles, configure separate quotas per resource name and monitor actual usage. You can pair quotas with PriorityClass to define priority ordering during contention, though preemption can disrupt lower-priority workloads and must be designed carefully.

## 10. Dynamic Resource Allocation

Device plugins suit many device types that can be advertised as countable node resources. For devices requiring more complex selection—such as specific attributes, dynamic configuration, or device groups—Kubernetes provides **Dynamic Resource Allocation (DRA)** in supported versions.

DRA introduces a model for declaring device requests and allocations via resource claims and drivers. Depending on Kubernetes version, enabled feature gates, active APIs, and driver capabilities, operators can use objects such as `DeviceClass`, `ResourceClaim`, or `ResourceClaimTemplate` to describe device requirements.

DRA is not a universal drop-in replacement for device plugins across all clusters. Before adopting it, verify control plane/kubelet versions, API availability, drivers, and vendor documentation. For basic GPU workloads, extended resources via device plugins remain the common and straightforward approach.

## 11. Diagnosing When a Pod Does Not Receive a GPU

When a Pod fails to schedule or a container cannot see the device, separate the failure into three layers: the device is not advertised, the scheduler cannot place the Pod, or the container is created yet the runtime/driver fails to grant proper access.

| Symptom | Possible Cause | How to Inspect |
| --- | --- | --- |
| Node does not show `nvidia.com/gpu` | Driver or device plugin not installed; plugin failed to register with kubelet | `kubectl describe node <node>`; inspect device plugin Pods and logs |
| Pod `Pending` with `Insufficient nvidia.com/gpu` | No allocatable GPUs left, Pod requests more GPUs than a node offers, or quota exhausted | Check `Allocatable`, Pod requests, ResourceQuota, and Pods holding devices |
| Pod `Pending` even though a node has free GPUs | Node selector, affinity, taint/toleration, CPU/memory, or volume constraints unmet | `kubectl describe pod <pod>` and read all `FailedScheduling` events |
| Pod runs but cannot see the GPU | Runtime, device plugin allocation, device node, or in-image library mismatch | Inspect container logs, runtime config, and tools like `nvidia-smi` if present in the image |
| Application reports CUDA/ROCm or driver mismatch errors | Library version in the image is incompatible with the host driver | Cross-check driver, runtime, and framework versions against the vendor compatibility matrix |
| GPU reports unhealthy or plugin restarts | Hardware, driver, plugin, or kubelet error | Inspect plugin logs, node logs, events, and hardware management tools |
| Low performance when multiple Pods share a GPU | Time-slicing, memory or compute contention, suboptimal locality | Inspect sharing configuration, GPU utilization, NUMA, and benchmark each workload |

Starting commands:

```bash
# View resources advertised by the node
kubectl describe node <node-name>

# View Pods and scheduling events
kubectl get pods -A -o wide
kubectl describe pod <pod-name>
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Find device plugin Pods by the cluster's deployment labels
kubectl get pods -A -o wide
kubectl logs -n <plugin-namespace> <device-plugin-pod>

# Check namespace quota
kubectl describe resourcequota -n <namespace>
```

The namespace, Pod names, and labels of a device plugin depend on the installation method. `kubectl describe node` shows what resources are advertised to the scheduler; inspecting inside the container verifies whether the runtime and application libraries actually see the device.

## 12. Common Misconceptions

- **Kubernetes automatically discovers every GPU:** incorrect. Drivers and a device plugin or compatible device integration are required to advertise the resource.
- **Having a GPU on a node means any Pod can use it:** incorrect if the plugin has not registered, the resource name mismatches, the node is tainted, or the driver/runtime is broken.
- **`nvidia.com/gpu` is a built-in Kubernetes resource:** incorrect. It is a name advertised by a vendor plugin.
- **You can request `0.5` GPU using standard extended resources:** incorrect. Extended resources use integer quantities; sharing or partitioning requires mechanisms like MIG or time-slicing supported by the plugin.
- **Time-slicing is equivalent to MIG:** incorrect. Time-slicing alternates device usage and does not create isolated hardware/memory partitions like MIG.
- **The scheduler automatically picks the best GPU by free memory or temperature:** not by default. The scheduler schedules based on advertised resources and constraints; advanced selection requires specialized integrations or driver support.
- **Once a Pod gets a GPU, system CPU and memory no longer matter:** incorrect. Workloads still need appropriate CPU, memory, storage, and network requests/limits.
- **Increasing a quota creates more GPUs:** incorrect. Quotas only cap namespace request rights; real capacity depends on hardware and node allocatable resources.

## Self-Check

**Scenario 1:** A node has four physical GPUs, yet `kubectl describe node` does not show `nvidia.com/gpu`. Which components will you inspect before modifying the Pod manifest?

**Scenario 2:** A Job requests `nvidia.com/gpu: 1` but stays `Pending` with `Insufficient nvidia.com/gpu`. What causes could explain this state?

**Scenario 3:** The ML team wants to share one GPU across multiple Pods. Explain the difference between MIG and time-slicing, and why you cannot simply declare `0.5` GPU.

**Scenario 4:** A Pod is running on a GPU node, yet the application reports no CUDA device found. Why can this be a runtime or image issue rather than a scheduler issue?

Suggested answers:

1. Check host drivers on the node, device plugin Pod status, plugin logs, and whether the plugin registered with kubelet. Only after the plugin successfully advertises the resource will the node display the extended resource.
2. GPUs may already be allocated to other Pods, allocatable is lower than requested, the Pod is blocked by quota, nodes fail affinity/taint checks, or CPU/memory/volume resources are insufficient.
3. MIG partitions compatible hardware into instances with isolated resource slices; time-slicing lets multiple workloads take turns on the GPU without equivalent hardware/memory isolation. Standard extended resources count whole integers; sharing requires dedicated plugin/driver configuration.
4. The scheduler only identifies a node with advertised capacity and binds the Pod. Whether the container can actually access the GPU depends on device plugin allocation, the runtime, device nodes, host drivers, and compatible libraries inside the image.

When managing GPUs or accelerators, verify the entire chain from hardware, drivers, and device plugins to resource names, scheduling, and in-container runtime. A manifest only describes demand; device usability depends on the node accurately advertising resources and completing device allocation.
