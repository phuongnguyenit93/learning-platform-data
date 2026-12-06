# Distinguishing Physical Capacity, Allocatable Resources, and System Reservations

A Kubernetes node can possess abundant CPU, memory, and storage capacity, but not all of those resources should be allocated to workloads. The operating system requires memory and CPU to keep background processes running; kubelet, the container runtime, and networking components also require resources to manage Pods. Additionally, a node needs a safety buffer to handle resource pressure before becoming completely exhausted.

Kubernetes represents this distinction through two sets of information on a Node: **Capacity** describes the total resources the node reports, while **Allocatable** describes the portion of resources available for Pods. Reservations for the operating system, Kubernetes processes, and eviction safety thresholds reduce the budget that can be allocated to workloads. Understanding these numbers accurately helps operators explain why a node still has physical resources available yet the scheduler cannot place additional Pods on it.

In the **DevOps Orchestration Fundamentals** module, learners need to understand how a cluster distributes workloads according to desired state and scheduling while managing resources to maintain stability. This lesson focuses on node capacity, the allocatable budget, system-reserved resources, and how those numbers influence scheduling decisions.

## Learning Objectives

After completing this lesson, learners can:

- Distinguish hardware or virtual machine resources from the `Capacity` and `Allocatable` reported by Kubernetes.
- Explain the roles of `kubeReserved`, `systemReserved`, and eviction thresholds.
- Calculate a preliminary resource budget available for Pods from a node's metrics.
- Distinguish allocatable resources, remaining schedulable requests, and actual usage.
- Inspect node resource information and identify misconfigured reservations.

## 1. Three Perspectives on a Node's Resources

When examining a node, separate three questions: what capacity the machine has, how much Kubernetes sets aside for Pods, and what portion must be kept for node operations.

### Hardware or Virtual Machine Capacity

These are the underlying resources provided to the node by the execution environment, such as:

- CPU: the number of cores or logical CPUs visible to the operating system.
- Memory: the amount of RAM allocated to the machine.
- Local ephemeral storage: local storage capacity used for images, writable layers, logs, and temporary data.
- Devices or extended resources: GPUs, FPGAs, or devices advertised by a device plugin.
- Other operational limits: maximum number of Pods, network bandwidth, or storage characteristics.

If the node is a cloud virtual machine, the capacity under consideration is the resources allocated to the VM and visible to the operating system, not necessarily the entire capacity of the underlying physical host. The hypervisor or cloud platform may already be partitioning resources across multiple virtual machines.

### Capacity: Total Resources the Node Reports to Kubernetes

`Node.status.capacity` is the set of resources that the node reports to the control plane. Common entries include `cpu`, `memory`, `ephemeral-storage`, and `pods`. Extended resources such as `nvidia.com/gpu` may appear when a device plugin registers the devices.

Capacity is Kubernetes's view of node capability, provided by kubelet and integrated components. It typically corresponds to the resources visible to the operating system or VM, but you should not assume that Capacity always equals the advertised specifications of the physical server. Nor does Capacity mean all of those resources can be dedicated to Pods.

### Allocatable: The Resource Budget Available for Pods

`Node.status.allocatable` indicates the amount of resources considered available to allocate to Pod workloads on the node. The scheduler uses Allocatable as the baseline to check whether the node can accept additional Pods, combined with the sum of resource requests from Pods already assigned to it.

Allocatable is usually lower than Capacity because the node must reserve resources for the operating system, Kubernetes processes, and safety thresholds. If reservations or eviction thresholds are not configured, some resources may be reported with Allocatable close to Capacity; this does not mean the operating system and kubelet consume no resources.

## 2. Resources That Must Be Reserved for the Node

Kubernetes separates reserved resource groups so operators can plan capacity clearly.

### kubeReserved: Reserved for Kubernetes Processes

`kubeReserved` is the amount of resources intended for background daemons supporting Kubernetes operations on the node. Depending on the architecture and installation method, this group may include:

- kubelet.
- Container runtimes such as containerd or CRI-O.
- Platform daemons or agents considered part of the Kubernetes infrastructure.

If kube-proxy or a networking agent is deployed as a DaemonSet, it is a Pod and its requests are counted against the workload budget. Only count such a component in kubeReserved when it actually runs as a background daemon outside regular Pod scheduling.

These processes need CPU and memory to monitor Pods, manage containers, update status, handle networking, and perform administrative tasks. Without an appropriate budget reserved, workloads can consume most of the resources and slow down kubelet or the runtime, thereby affecting the entire node.

### systemReserved: Reserved for the Operating System and System Processes

`systemReserved` is the amount of resources reserved for operating system processes and non-Kubernetes background services. For example:

- Kernel and system processes.
- Login services, SSH, device management, and operating system logging.
- Monitoring, security, or machine-management agents installed by the organization.

This reservation ensures the node retains enough resources to handle administrative connections, logging, monitoring, and system operations when workload load increases.

### Eviction Threshold: Safety Margin Before Node Exhaustion

Even with resources reserved for system processes, the node still needs a safety buffer. An **eviction threshold** is the threshold kubelet uses to detect resource pressure and begin reclaiming Pods according to the eviction policy.

For example, if `memory.available` drops below a configured threshold, kubelet may place the node in the `MemoryPressure` state and evict some Pods to protect the node. For local storage, thresholds such as `nodefs.available` or `imagefs.available` can trigger disk pressure handling.

An eviction threshold is a safety margin for the system to react before the node becomes inoperable. It is not a resource-consuming process or daemon like kubeReserved and systemReserved. However, eviction thresholds are also factored in when determining the Allocatable budget under kubelet configuration.

## 3. Relationship Between Capacity, Reservations, and Allocatable

At a high level, the budget available for Pods is calculated as:

\[
\text{Allocatable} \approx \text{Capacity}
- \text{kubeReserved}
- \text{systemReserved}
- \text{eviction reservation}
\]

The deducted amounts depend on the resource type and node configuration. For example, the `memory.available` threshold affects the memory budget; filesystem capacity thresholds affect the corresponding ephemeral storage portion. Extended resources or certain other resource types may not have the same reservations. Therefore, read the node's `status.allocatable` directly to know the exact figures the cluster actually uses.

### Budget Calculation Example

Suppose a node reports the following capacity:

| Resource | Capacity |
|---|---:|
| CPU | 8 CPU |
| Memory | 32 GiB |
| Ephemeral storage | 100 GiB |

The operator configures the following reservations:

| Reservation | CPU | Memory | Ephemeral storage |
|---|---:|---:|---:|
| kubeReserved | 500m | 1 GiB | 0 |
| systemReserved | 500m | 2 GiB | 0 |
| Eviction reservation | 0 | 1 GiB | 10 GiB |
| Total | 1 CPU | 4 GiB | 10 GiB |

The preliminary budget available for Pods is:

| Resource | Capacity | Total reservation | Illustrative Allocatable |
|---|---:|---:|---:|
| CPU | 8 CPU | 1 CPU | 7 CPU |
| Memory | 32 GiB | 4 GiB | 28 GiB |
| Ephemeral storage | 100 GiB | 10 GiB | 90 GiB |

The numbers above illustrate the calculation method. In a real cluster, kubelet may report different values depending on configuration, system resources, how the platform provisions nodes, and specific eviction thresholds. Always use `status.allocatable` as the authoritative figure when analyzing scheduling.

```mermaid
flowchart TD
    A[Capacity: resources reported by the node] --> B[Subtract kubeReserved]
    B --> C[Subtract systemReserved]
    C --> D[Subtract eviction reservation]
    D --> E[Allocatable: budget for Pods]
    E --> F[Subtract total requests of Pods assigned to the node]
    F --> G[Remaining schedulable requests]
```

## 4. Allocatable Does Not Mean Currently Free Resources

A common misconception is treating Allocatable as the amount of CPU or memory currently unused. In reality, Allocatable is the advertised budget for Pods; the scheduler must also account for the total requests already assigned to the node.

There are three figures to distinguish:

1. **Allocatable:** the maximum budget reserved for Pods according to node configuration.
2. **Committed requests:** the sum of resource requests for Pods already assigned to the node by the scheduler.
3. **Actual usage:** the CPU and memory currently being consumed by processes at the time of measurement.

The scheduler primarily uses requests to decide whether a new Pod can be placed. It does not simply look at `kubectl top` and conclude the node still has room. This keeps scheduling more stable against short-term usage fluctuations.

For example, a node has an Allocatable of 7 CPU and 28 GiB memory. Existing Pods have total requests of 5.5 CPU and 22 GiB. The remaining request budget is approximately 1.5 CPU and 6 GiB. A new Pod requesting 2 CPU and 4 GiB may fail to schedule on this node due to insufficient CPU by requests, even if `kubectl top node` shows actual CPU usage is only 2 CPU.

Conversely, if Pods declare requests that are too low compared to real demand, many workloads may be packed onto the same node. When they spike in load simultaneously, the node may experience MemoryPressure, CPU contention, or eviction. Therefore, requests should reflect reasonable demand rather than simply being small numbers to make Pods easy to schedule.

## 5. Requests, Limits, and System Reservations

Node-level reservations and container-level requests/limits solve two different problems.

- `kubeReserved` and `systemReserved` hold budget for the node's background processes.
- Eviction thresholds provide a safety margin for kubelet to handle resource pressure.
- `resources.requests` describes the resources a Pod needs for the scheduler to calculate placement.
- `resources.limits` sets the usage ceiling for a container enforced by the kernel/runtime.

Example resource declaration for a container:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

The scheduler calculates a Pod's requests according to Kubernetes rules, including requests from application containers, init containers, and Pod overhead if present. For a Pod with multiple concurrently running application containers, the requests of those containers are summed per resource type. Standard init containers are calculated under separate initialization-phase rules; you should not mechanically add up every container in the Pod.

CPU limits are typically enforced via throttling when a container exceeds its allowed CPU within the corresponding period. Memory limits can lead to an OOM kill if a container exceeds the limit. These limits do not increase Allocatable, nor do they create additional physical resources for the node.

The sum of Pod limits can exceed Allocatable (overcommit) in certain configurations. However, the scheduler still schedules based on requests. Overcommitting increases flexible resource utilization, but also increases the risk of contention or eviction when multiple workloads reach high usage simultaneously.

## 6. Configuring Reservations in Kubelet

Operators configure reservations on individual nodes or through the platform's node configuration management mechanism. An illustrative snippet of kubelet configuration:

```yaml
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
kubeReserved:
  cpu: "500m"
  memory: "1Gi"
systemReserved:
  cpu: "500m"
  memory: "2Gi"
evictionHard:
  memory.available: "1Gi"
  nodefs.available: "10Gi"
```

In this example, kubelet reserves 500 millicores and 1 GiB of memory for Kubernetes processes; an additional 500 millicores and 2 GiB for the operating system; and sets memory and filesystem pressure thresholds. Appropriate values must be measured based on node type, expected Pod count, platform agents, and workload characteristics.

Merely declaring reservations lets kubelet compute the Allocatable budget. To enforce resource limits on process groups using cgroups, you must configure the `enforceNodeAllocatable` mechanism and the corresponding cgroups according to your Kubernetes version, operating system, and runtime. In particular, enabling enforcement for `kube-reserved` or `system-reserved` requires specifying the correct target cgroups; if misconfigured, system processes may be unintentionally throttled or restricted.

Eviction thresholds must also be chosen carefully. Thresholds set too low cause kubelet to react only when the node is nearly out of resources; thresholds set too high can evict workloads prematurely and reduce usable capacity. When tuning, consider image storage, logs, writable layers, memory growth rate, and the time workloads need to terminate gracefully.

## 7. Are DaemonSets Considered Reserved Resources?

Do not confuse system processes with every Pod running on a node. Agents deployed as DaemonSets—such as log collectors, monitoring agents, or Pod-based CNI components—are still Kubernetes workloads. They consume resources and need requests/limits declared just like other Pods. The scheduler and orchestration mechanisms account for their requests.

In contrast, `kubeReserved` and `systemReserved` generally apply to background processes running outside regular Pod scheduling. Some Kubernetes components may run as static Pods or DaemonSets depending on the installation method; when planning capacity, determine which components are actually managed as Pods and which are node background daemons to avoid undercounting or double-counting.

Resources for the control plane must also be accounted for according to the deployment architecture. If the control plane runs on dedicated nodes, those nodes have their own workloads and background processes. If the control plane and workloads share nodes, enough capacity must be reserved for control-plane processes so applications do not degrade cluster management.

## 8. Inspecting Capacity, Allocatable, and Resource Pressure

The `kubectl describe node` command displays Capacity, Allocatable, node conditions, and the resources already requested by Pods:

```bash
kubectl describe node worker-1
```

You can query the two fields directly with JSONPath:

```bash
kubectl get node worker-1 -o jsonpath='{.status.capacity}'
kubectl get node worker-1 -o jsonpath='{.status.allocatable}'
```

To view current usage, if Metrics Server is installed in the cluster:

```bash
kubectl top node worker-1
kubectl top pods -A
```

`kubectl top` shows usage at the time of measurement; it does not replace committed request information. When reading `kubectl describe node`, the `Allocated resources` section helps compare total Pod requests and limits against Allocatable.

An inspection workflow can be performed as follows:

1. Check Capacity to determine how much CPU, memory, and ephemeral storage the node reports.
2. Check Allocatable to see the budget the scheduler can allocate to Pods.
3. Check Allocated resources to see how much of the budget current requests consume.
4. Check `kubectl top node` and `kubectl top pods` to spot abnormal actual usage.
5. Check `MemoryPressure`, `DiskPressure`, and Events to determine whether the node is under pressure or experiencing evictions.
6. Cross-check kubelet reservations against node type and actual workloads before modifying configuration.

## 9. Diagnostic Scenarios

| Symptom | Interpretation | Initial Action |
|---|---|---|
| High Capacity but low Allocatable | Reservations or eviction thresholds take up a significant share | Inspect kubelet config and actual node needs |
| Pod Pending with `Insufficient cpu` | Committed CPU requests plus the new request exceed remaining Allocatable | Check Pod requests, Allocated resources, and workload distribution |
| Pod Pending with `Insufficient memory` | Memory budget by requests is insufficient | Check requests, reservations, and node scaling options |
| `kubectl top` is low yet scheduler will not place Pod | Actual usage is low, but requests have consumed the budget | Compare committed requests; right-size requests based on measurements |
| Node shows `MemoryPressure` | Actual available memory dropped below the pressure threshold | Identify Pods increasing memory usage, systemReserved, and eviction thresholds |
| Node shows `DiskPressure` | Filesystem/imagefs capacity or inodes are under pressure | Check images, logs, writable layers, ephemeral storage, and cleanup policies |
| kubelet or runtime responds slowly under high node load | Resources reserved for background processes may be insufficient or improperly enforced | Inspect background daemon usage, reservations, and cgroup enforcement |

For example, a node has 32 GiB Capacity but only 28 GiB Allocatable. If Pod requests already total 27 GiB, the scheduler has only about 1 GiB of memory budget left when evaluating a new Pod. If a new Pod requests 2 GiB, it may stay Pending even though actual memory usage on the node is only 18 GiB. If existing workloads subsequently spike close to exhausting memory, kubelet may trigger eviction to protect the node.

## 10. Capacity Planning Principles

- **Measure nodes in their real environment:** distinguish bare metal, virtual machines, and cloud instances; use the Capacity reported by the node as the calculation input.
- **Reserve enough for the OS and Kubernetes:** estimate based on Pod count, runtime type, agents, and background activity level.
- **Set eviction thresholds with reaction headroom:** leave enough time for kubelet to detect pressure, stop workloads, and reclaim resources.
- **Size requests based on metrics:** avoid requests that are too low (causing excessive overcommit) or too high (wasting scheduling capacity).
- **Track both requests and usage:** requests show committed budget; usage shows real load and guides configuration tuning.
- **Account for DaemonSets and Pod overhead:** background agents running as Pods still consume allocatable capacity; do not count them a second time in systemReserved.
- **Roll out reservation changes carefully:** update configuration consistently by node group, and monitor Allocatable and node health after applying changes.

Capacity tells you what resources the node has; Allocatable tells you what portion is open to Pods; kubeReserved, systemReserved, and eviction thresholds explain the budget held back so the node continues operating safely. When you also distinguish committed requests from actual usage, you can accurately interpret scheduler decisions and plan cluster resources more reliably.
