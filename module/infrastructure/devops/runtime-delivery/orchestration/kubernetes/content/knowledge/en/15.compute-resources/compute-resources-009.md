# Extended Resources, GPUs, and Overview of Specialized Resource Allocation

## Learning Objectives

In module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, learners master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and practice deploying, updating, monitoring, and troubleshooting cluster workloads following **desired state** and **safe operations** principles.

In the **Compute Resources** chapter, CPU and memory alone cannot describe every workload need. A machine learning job may need a **GPU**, an image-processing service an **accelerator**, a networking app an **SR-IOV** device, or specialized workloads an FPGA. For these cases Kubernetes provides **extended resources** and specialized device allocation models.

After this lesson, you will be able to:

1. Distinguish standard `cpu`/`memory` from custom-named **extended resources** such as `nvidia.com/gpu`.
2. Trace the path from physical hardware through the **device plugin**, `Node.status.capacity`/`allocatable`, scheduler, kubelet, and container runtime.
3. Write Pod/Job manifests requesting GPUs in **integer counts**, understanding `requests` vs. `limits` rules and common configuration errors.
4. Distinguish whole GPUs, GPU-sharing approaches, partitioned devices (such as MIG), and real isolation boundaries.
5. Understand **Dynamic Resource Allocation (DRA)** concepts such as `DeviceClass`/`ResourceClaim`/`ResourceSlice` at an architectural level without confusing them with traditional extended resource syntax.
6. Inspect resources advertised on nodes, verify Pod scheduling, and troubleshoot `Pending` states, invisible GPUs, or unusable GPUs inside running containers.

> **Version note:** Device Plugins and extended resources are widely established. DRA and certain device sharing/partitioning capabilities vary across **Kubernetes versions, feature gates, drivers, and vendors**. DRA examples here are architectural and are not claimed to run on every cluster. For GPUs, run Job labs only on **a lab cluster already equipped with compatible nodes, drivers, runtimes, and plugins**.

## 1. Why Are CPU and Memory Insufficient for Specialized Hardware?

Kubernetes natively understands standard resources like CPU (e.g., `500m`), memory (e.g., `1Gi`), and ephemeral storage. The scheduler uses requests to account for resources, and kubelet/runtime enforce appropriate limits when containers start.

GPUs do not behave like CPU time divisible by default into millicores:

- A node may host **0, 1, 2, 4, or more GPUs** differing in model, VRAM, compute capability, and driver versions.
- A process may require a specific GPU architecture, minimum VRAM, accelerator protocol, or interconnect.
- Simply scheduling a Pod onto a GPU node **is not enough** for processes inside the container to see the GPU: device injection, libraries, runtime integration, and device permissions are needed.
- One GPU packs thousands of compute cores, VRAM, and device-specific limits. **One unit of `nvidia.com/gpu: 1` does not mean one CPU core or 1 GiB of GPU memory.**

Other specialized hardware includes GPUs from other vendors, FPGAs, SR-IOV NICs, dedicated AI inference accelerators, video transcoders, and devices requiring custom sharing or allocation mechanics.

### 1.1. Three Questions to Answer

| Question | Relevant mechanism | Example |
| --- | --- | --- |
| **Which node has enough devices?** | Node `capacity`/`allocatable`, scheduler, node selectors/affinity | Node reports `nvidia.com/gpu: 2` allocatable |
| **Which device gets injected into the container?** | Kubelet, device plugin, runtime allocation mechanics; or DRA if used | GPU ID, device nodes, mounts, CDI, plugin env vars |
| **Can the app use the device properly and safely?** | Drivers, CUDA/ROCm/SDK, permissions, telemetry, isolation | `nvidia-smi`, GPU utilization, VRAM, app logs |

Checking only `kubectl get pods` without answering all three questions can mislead you into thinking a Job got a working GPU merely because its Pod is `Running`.

## 2. What Is an Extended Resource?

**Extended resources** are resources advertised to Kubernetes under a **custom resource name**, normally formatted as `domain/resource-name`. For example:

```text
nvidia.com/gpu
example.com/fpga
vendor.example.net/accelerator
```

Names under `example.com` are purely **illustrative** and do not imply real clusters support them. Actual names must match **character-for-character** whatever the cluster administrator or device plugin advertises.

Key properties of extended resources:

1. They are **advertised on Nodes**, typically by a vendor **Device Plugin** or appropriate node-resource mechanism.
2. They use **non-negative integers**: Pods normally ask for `1` or `2` units; you cannot write `500m` to request "half a GPU."
3. They **cannot be overcommitted** under the standard extended resource request/limit model. Total allocated units cannot exceed node `allocatable`.
4. When declaring in a container, you typically specify **only `limits`** for an extended resource, letting Kubernetes set `requests` equal to that same value. If both are specified, **they must be equal**.
5. Do not assume every advertised resource name maps 1:1 to an **unshared whole physical card**; a plugin or vendor can advertise virtual units or device slices under its own resource name and semantics.

### 2.1. How Extended Resources Differ From CPU/Memory

| Property | CPU, memory | Extended resource, e.g. GPU |
| --- | --- | --- |
| Name | `cpu`, `memory` | Custom domain-qualified name, e.g. `nvidia.com/gpu` |
| Units | CPU cores/millicores; memory bytes/Mi/Gi | Integer counts of the advertised resource |
| Request and limit | May differ per policy | Must be equal if both are declared |
| Overcommit | CPU/memory allow summed limits to exceed requests/capacity (with runtime risk) | Not overcommitted under standard extended resource semantics |
| Runtime enforcement | CPU throttling; memory cgroup/OOM | Device/plugin/runtime-dependent, not equivalent to CPU cgroups |
| Availability | Almost every node has CPU/RAM | Only specific nodes, and only while advertisement works |
| Runtime prerequisites | Image, CPU/memory, app dependencies | Also requires drivers, plugin, runtime integration, libraries, topology, and version match |

Do not confuse extended resources with `hugepages-2Mi` or `ephemeral-storage`. Hugepages are a dedicated built-in resource type with their own syntax and rules; not every "non-CPU" resource is requested like a GPU.

### 2.2. Traditional GPU Configuration in a Container

Common Pod spec snippet:

```yaml
spec:
  containers:
    - name: training
      image: your-approved-gpu-image:version
      resources:
        requests:
          cpu: "1"
          memory: "2Gi"
        limits:
          cpu: "2"
          memory: "4Gi"
          nvidia.com/gpu: "1"
```

The image placeholder here **must be replaced**—it is not a runnable image. For GPU resources, declaring only `limits.nvidia.com/gpu: "1"` is standard: Kubernetes uses the same count for scheduling. CPU and memory still keep `requests` smaller than `limits` because they follow standard rules.

Some clusters/admission rules require explicit requests for extended resources; if you write both:

```yaml
resources:
  requests:
    nvidia.com/gpu: "1"
  limits:
    nvidia.com/gpu: "1"
```

then **both values must match**. This is an illustrative **configuration snippet**, not a complete Pod manifest.

## 3. Device Plugin: Bridge Between Hardware and Kubernetes

Kubernetes does not natively understand every GPU, FPGA, or NIC accelerator model on a node. The **Device Plugin** framework lets vendors/operators advertise devices and wire them into containers.

Typical flow:

```mermaid
flowchart TB
    HW["GPU / FPGA / accelerator on node"]
    DRIVER["Driver, firmware, and runtime integration"]
    PLUGIN["Device Plugin on node\ndiscovers devices, health, Allocate"]
    KUBELET["Kubelet\nDevice Manager"]
    NODE["Node.status.capacity / allocatable\nnvidia.com/gpu: N"]
    SCHED["Scheduler\nchecks requests and eligible nodes"]
    POD["Pod requests limits.nvidia.com/gpu: 1"]
    CRI["CRI / container runtime\nCDI or plugin-specific device injection"]
    APP["Container uses GPU via driver/SDK"]
    HW --> DRIVER --> PLUGIN
    PLUGIN <-->|"registration and device management interface"| KUBELET
    KUBELET --> NODE --> SCHED
    POD --> SCHED
    SCHED -->|"places Pod on node"| KUBELET
    KUBELET -->|"coordinates allocation"| PLUGIN
    PLUGIN --> CRI
    KUBELET --> CRI --> APP
```

This outlines the general pipeline; exact device-attachment mechanics depend on the device plugin and runtime version. Different plugins vary in injection mechanisms, metadata, and error reporting.

### 3.1. How Devices Appear in Node Status

Kubelet learns device types and available counts from the plugin. Example on a GPU node:

```yaml
status:
  capacity:
    cpu: "16"
    memory: 64Gi
    nvidia.com/gpu: "4"
  allocatable:
    cpu: "15500m"
    memory: 60Gi
    nvidia.com/gpu: "4"
```

This is a **partial simulated Node.status**, not an applicable Node manifest. `capacity` is advertised capacity, while `allocatable` is what Kubernetes uses for scheduling—which can be lower due to reservations, unhealthy devices, or administrative controls.

**A Pod can remain unschedulable** when total GPU requests on a node reach allocatable, even if monitoring shows **GPU utilization = 0%**. Allocated GPUs and instantaneous GPU utilization are two separate metrics.

### 3.2. Why Do Plugins Commonly Run as DaemonSets?

Vendors often deploy device plugins as **DaemonSets** so a Pod manages GPU capabilities on each matching node. Plugins usually need access to host kubelet sockets and node-level hardware. Some solutions use an operator to install drivers, runtime toolkits, plugins, and telemetry in a managed workflow.

**Important security distinction:**

- A **device plugin** may require elevated node/host privileges to expose hardware; lock those down tightly.
- **GPU application workloads** do not by default need `privileged: true`, `hostPath` mounts, or cluster-admin permissions just to request `nvidia.com/gpu: 1`.
- Never add host mounts, expand Linux capabilities, or grant broad Kubernetes API permissions to a ServiceAccount as a hack to "fix" missing GPU visibility.

If a plugin crashes or has not registered, the scheduler will not see the expected allocatable GPUs. Conversely, a `Running` Pod does not prove the driver and app libraries are compatible: verify that separately.

### 3.3. Device Health Is Not Application Uptime

A plugin can report an unhealthy device so Kubernetes stops assigning it to new workloads. However, out-of-VRAM errors, CUDA runtime mismatches, ECC errors, or unsupported GPU models may surface only in **application and vendor driver logs/telemetry**.

Monitor separately:

- Detected devices and node `allocatable` counts.
- Plugin/operator health and driver compatibility.
- Pod scheduling, image pulls, container restart counts, and Events.
- GPU utilization, VRAM, temperature, and memory/ECC health via appropriate exporters.
- Execution duration and throughput of batch/inference jobs.

Never treat `kubectl get node` as a substitute for testing an actual GPU command or workload inside the container.

## 4. How Does the Scheduler Assign GPUs?

When the scheduler sees a Pod requesting `nvidia.com/gpu: "1"`, it must find a node that **simultaneously** satisfies:

1. Resource `nvidia.com/gpu` exists and has **sufficient remaining allocatable units**.
2. Total **CPU, memory, and other resource requests** of the Pod fit.
3. Node selectors/affinity, taints/tolerations, Pod affinity/anti-affinity, and topology pass.
4. Admission, quotas, and priority policies allow creation and placement.
5. When using DRA or topology-aware devices, matching claim/driver constraints pass.

### 4.1. Resource Requests Are Not Instantaneous Usage

Suppose a node has `nvidia.com/gpu: 2` allocatable and two `Running` Pods each requesting 1 GPU. A third Pod requesting 1 GPU normally cannot schedule onto that node, **even if both GPUs are sitting idle**.

This **non-overcommit** rule per advertised device unit prevents two workloads from unintentionally claiming the same physical unit outside scheduler awareness. Plugins can implement explicit sharing schemes, discussed in Section 6.

### 4.2. Same GPU Resource Name Does Not Reveal the Model

A heterogeneous cluster may have nodes with GPU A and nodes with GPU B. Both advertise `nvidia.com/gpu`, yet differ in performance, VRAM, compute capability, or driver support.

To target the right hardware, operators combine:

- **Node labels** managed by a trusted administrative component.
- `nodeSelector` or `nodeAffinity` on Pods.
- **Taints/tolerations** keeping non-GPU workloads off specialized GPU nodes.
- Node pools, topology, driver versions, runtime classes, and cloud provider workflows.

Illustrative example using an **operator-managed custom label**, not a built-in Kubernetes label:

```yaml
spec:
  nodeSelector:
    accelerator.example.com/class: gpu-large-memory
  containers:
    - name: inference
      image: your-approved-gpu-image:version
      resources:
        limits:
          nvidia.com/gpu: "1"
```

If nodes **lack that label**, the Pod stays `Pending` even with free GPUs. Never slap ad-hoc labels onto production nodes just to make a Pod schedule; standardize node taxonomy and protect who can edit node labels.

### 4.3. Why Do CPU and Memory Still Matter for GPU Jobs?

A GPU job often needs:

- CPU for data loaders, decompression, preprocessing, batching, and networking.
- RAM to hold datasets, page caches, and model weights before copying to VRAM.
- Ephemeral storage or PVCs for datasets and checkpoints.
- One or more GPUs for the compute kernel.

A Pod requesting 1 GPU with tiny CPU/memory requests can bottleneck its data loader or OOM in system RAM; low GPU utilization then stems from a **CPU/RAM/I/O bottleneck**, not a lack of GPUs.

## 5. Rules for Declaring GPUs in `resources`

### 5.1. Common Pattern: Integer Count in `limits`

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "2"
    memory: "2Gi"
    nvidia.com/gpu: "1"
```

Under extended resource mechanics:

- Effective GPU request is 1.
- The scheduler does not "reserve 2 CPUs" just because CPU limit is 2; CPU request is 500m.
- CPU/memory keep their own limits for contention/runtime control without altering GPU rules.
- One GPU unit does not specify VRAM capacity; it reflects whatever the device/plugin defines.

### 5.2. Common Declaration Mistakes

| Invalid configuration | Why it fails | Fix |
| --- | --- | --- |
| `nvidia.com/gpu: "500m"` | GPU extended resources do not use millicores; integer required | Use `"1"` or a platform-supported sharing mechanism |
| `requests.nvidia.com/gpu: "1"` without matching limit | Extended resources are not requested via `requests` alone in standard flow | Set `limits.nvidia.com/gpu: "1"` |
| `requests.nvidia.com/gpu: "2"` with `limits.nvidia.com/gpu: "1"` | If both are set, they must be equal | Make both integers match |
| Setting `gpu: "1"` instead of the advertised resource name | Key does not match cluster resource name | Use the exact advertised name, e.g. `nvidia.com/gpu` |
| Requesting `amd.com/gpu` on nodes exposing `nvidia.com/gpu` | Resource names identify specific plugins/vendors | Inspect `kubectl describe node` and platform docs |
| Using only `nodeSelector` for GPU nodes without GPU resources | Scheduler packs Pods without allocating devices | Add the properly named resource limit |
| Requesting GPU with an image missing libraries/SDKs | Device allocation does not inject CUDA/SDK libraries into images | Use a compatible image/driver/runtime |
| Adding `privileged: true` when GPUs are invisible | Broadening privileges fails to fix root cause and adds risk | Check plugin, runtime injection, drivers, Events |

Never try `cpu: "1"` as a substitute for `nvidia.com/gpu: "1"`. CPU, memory, and GPU extended resources are completely **distinct resource types** in `Pod.spec.containers[].resources`.

### 5.3. Each Container Has Separate Resource Requirements

A multi-container Pod, such as an ML trainer plus a log collector sidecar:

```yaml
containers:
  - name: trainer
    image: your-approved-gpu-image:version
    resources:
      requests:
        cpu: "2"
        memory: "4Gi"
      limits:
        nvidia.com/gpu: "1"
        memory: "8Gi"
  - name: log-forwarder
    image: busybox:1.36
    command: ["/bin/sh", "-c", "sleep 3600"]
    resources:
      requests:
        cpu: "50m"
        memory: "64Mi"
```

A sidecar **does not automatically gain access to the GPU** merely by sharing a Pod with `trainer`. If it also declares a GPU resource, the scheduler counts that request under container/Pod rules; sharing a single GPU across containers depends on configured plugin/runtime support rather than assuming two containers automatically share one allocation.

Meanwhile, CPU/memory requests across both concurrent containers add up for the Pod. Sizing must evaluate GPU, CPU/memory, storage, and topology together.

## 6. GPU Sharing, Partitioning, and Why `0.5 GPU` Is Not Universal Syntax

Not every workload needs an entire GPU. Vendor/platform solutions can **share** or **partition** devices to improve utilization, yet these models differ sharply:

| Model | Concept | What the scheduler sees | Boundaries to understand |
| --- | --- | --- | --- |
| Whole GPU | One unit maps to one physical GPU per plugin rules | e.g., `nvidia.com/gpu: 1` | Usage and isolation depend on driver/runtime |
| Plugin-managed **time-slicing/sharing** | Multiple workloads take turns sharing a GPU | May advertise multiple logical units or a custom resource name | **Does not automatically isolate VRAM or guarantee independent performance** |
| **MIG/partitioning** on supported hardware | Splits a GPU into hardware instances with profiles | Plugin may advertise profile-specific names like `nvidia.com/mig-...` | Availability depends on card model, partition config, and driver |
| DRA attribute-based devices | Selects/allocates via `ResourceClaim`, `DeviceClass`, and device attributes | Scheduler and driver resolve claims/attributes per supported API | Isolation still comes from hardware/driver, not DRA alone |

Example MIG names are illustrative; **read actual names from Node allocatable** on your cluster. Partitioning profiles and naming vary across vendors and versions.

### 6.1. What Happens With `nvidia.com/gpu: 0.5`?

Extended resources require integers. Writing `0.5` or `500m` for a GPU **does not grant half a card**. To support fractional GPUs, administrators must deploy a **sharing/partitioning mechanism** supported by the plugin/driver and expose discrete allocatable units clearly.

### 6.2. "Sharing a GPU" Does Not Mean "Secure Isolation"

With time-slicing:

- Concurrent workloads compete for compute and VRAM.
- One memory-hungry app can crash another app on the same GPU.
- Utilization, fairness, and performance guarantees depend on vendor tools/drivers.
- Seeing "free logical units" in the scheduler does not guarantee a latency SLO.

With MIG or hardware-supported partitioning, resource boundaries can be stronger per hardware design, yet you must still inspect **profile-specific boundaries and your threat model**. Never advertise "100% dedicated GPU" when workloads are actually time-sliced.

### 6.3. When to Pick Which Model

- **Large training jobs needing consistent speed:** consider whole GPUs or adequately sized hardware partitions.
- **Small inference services with flexible latency:** time-slicing or MIG can boost utilization once benchmarked.
- **Multi-tenant environments with strict isolation needs:** evaluate GPU/VRAM isolation, sandboxing, host/driver security, and data risks before sharing.
- **Workloads needing NVLink/high-speed GPU pairs:** account for intra-node topology, not just GPU counts.

No single `limits.nvidia.com/gpu` field encodes model, VRAM, MIG profile, interconnect bandwidth, and reliability together.

## 7. NUMA, Topology, Node Labels, and Resource Locality

Specialized hardware also depends on **physical placement** inside the node:

- CPU sockets/NUMA domains determine memory locality.
- GPU PCIe/NVLink wiring and CPU/RAM affinity can shape throughput.
- NICs/FPGAs and PCI devices follow physical bus topologies.
- Distributed training may need multiple Pods/GPUs co-located on specific nodes or zones.

Kubernetes provides mechanisms such as **Topology Manager**, **CPU Manager**, device plugin topology hints, and operators to align resources when configured.

**However:** `nodeSelector` plus `nvidia.com/gpu: 2` does not guarantee two allocated GPUs share the desired interconnect. For topology-sensitive workloads, verify node pool specs, driver/plugin settings, NUMA alignment, and runtime benchmarks.

Example Pod targeting an operator-labeled node pool:

```yaml
spec:
  nodeSelector:
    accelerator.example.com/zone: high-bandwidth
  containers:
    - name: model
      image: your-approved-gpu-image:version
      resources:
        limits:
          nvidia.com/gpu: "2"
```

This snippet **does not** express internal GPU-to-GPU affinity; the label only narrows node selection without guaranteeing device-level interconnect topology.

### 7.1. Taints/Tolerations Do Not Allocate Devices

GPU node pools are commonly tainted, e.g.:

```text
accelerator.example.com/dedicated=gpu:NoSchedule
```

Pods targeting tainted nodes need a matching toleration, yet **tolerations only let the Pod bypass the scheduling barrier**—they neither force the scheduler onto GPU nodes nor allocate a GPU. You must still declare `nvidia.com/gpu` and have allocatable units available.

Combine **node affinity/selectors** with **tolerations** when appropriate, and protect node labeling/tainting permissions so untrusted actors cannot bypass pool isolation.

## 8. Dynamic Resource Allocation (DRA): Architectural Overview

**Dynamic Resource Allocation (DRA)** provides a model to request devices **by attributes and allocation capabilities** rather than solely counting integer extended resources.

Real-world requirements include:

- Requesting a GPU of a particular class, minimum VRAM, or specific capabilities.
- Requesting multiple devices with joint topology/interconnect constraints.
- Managing device allocations via claims with clear lifecycles and governance.
- Letting drivers advertise rich device capabilities to the scheduler beyond "resource name → integer count."

**DRA does not immediately replace every Device Plugin.** Both mechanisms can coexist; using DRA depends on API/feature support, a DRA driver, and cluster policy.

### 8.1. Core Objects and Concepts

| Component | Conceptual role | Do not confuse with |
| --- | --- | --- |
| **DeviceClass** | Describes a class/selection criteria of devices workloads can request | Not a Pod or physical GPU |
| **ResourceSlice** | Publishes device inventory and availability under DRA | Not `Node.status.allocatable` for standard extended resources |
| **ResourceClaim** | Represents a device request/allocation for a workload | Not a PVC despite sharing the word "claim" |
| **ResourceClaimTemplate** | Template creating dynamic claims for workloads as needed | Not StatefulSet `volumeClaimTemplates` |
| **DRA driver** | Component advertising devices and coordinating device setup | Not the Kubernetes scheduler auto-installing GPU drivers |
| **Pod `resourceClaims` / container `resources.claims`** | How Pods reference claims needed by containers on supported versions | Not integer-based `resources.limits.nvidia.com/gpu` |

Conceptual flow:

```mermaid
flowchart LR
    Driver["DRA driver\nadvertises devices and attributes"]
    Slice["ResourceSlice\ndevice capabilities"]
    Class["DeviceClass\ndevice selection criteria"]
    Claim["ResourceClaim\ndemand and allocation"]
    Pod["Pod references claim\ncontainers needing devices"]
    Sch["Scheduler\nmatches devices + node"]
    Run["Kubelet / DRA driver / runtime\nprepares devices"]
    Driver --> Slice --> Sch
    Class --> Claim --> Sch
    Pod --> Claim
    Sch --> Run
    Driver --> Run
```

This diagram omits full API lifecycles; it maps the distinction between **claim-based allocation** and **count-based extended resources**.

### 8.2. How Does DRA Differ From `nvidia.com/gpu: 1`?

With **traditional extended resources**, containers declare integer counts and the scheduler checks node allocatable; the plugin/runtime handles injection.

With **DRA**, workloads express a **structured device request with classes/attributes**, resolved jointly by the scheduler and driver via a `ResourceClaim`. Allocation semantics and lifecycle tracking carry richer metadata than a bare GPU integer.

Do not assume DRA is universally better or always available:

- Many clusters support extended resources yet **have no DRA driver installed**.
- API fields, feature gates, behavior, and supported versions vary across Kubernetes releases.
- DRA does not eliminate needs for drivers/SDKs, device security, quotas, or isolation.
- A DRA-enabled cluster still requires managing CPU/memory, taints, topology, and data.

### 8.3. Do Not Copy Unverified DRA Manifests Across Versions

Before deploying DRA in a real environment:

1. Verify **API server and kubelet versions**, DRA support level, and required feature gates.
2. Check whether API resources such as `deviceclasses`, `resourceclaims`, `resourceclaimtemplates`, and `resourceslices` exist.
3. Verify the DRA driver is installed, along with permissions/tokens/node integration and device advertisement.
4. Consult guides matching your exact **cluster version + vendor driver**; never copy `ResourceClaim` schemas from a different Kubernetes version.
5. Test isolation, scheduling, controller recovery, node drains, Job cleanup, and security in a lab.

In this lesson, runnable practice focuses on **widely supported extended resources/device plugins**; DRA is covered conceptually so you can adopt it where supported rather than offering a brittle "universal" manifest that breaks on incompatible clusters.

## 9. Admission, ResourceQuota, and Fairness for GPUs

GPUs are scarce and expensive. Letting every team spin up unbounded GPU Pods quickly exhausts capacity, stalls backlogs, and spikes node pool bills.

### 9.1. ResourceQuota for Extended Resources

In namespace `gpu-lab`, a sample policy can cap total GPU requests:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: gpu-budget
  namespace: gpu-lab
spec:
  hard:
    requests.nvidia.com/gpu: "2"
    requests.cpu: "4"
    requests.memory: "16Gi"
    pods: "8"
```

This quota specifies that the namespace **cannot request more than 2 units of `nvidia.com/gpu` total** across admission-counted resources. It **does not carve out 2 dedicated physical GPUs** or guarantee 2 GPUs are currently free in the cluster.

For DRA, quotas and fairness may use different mechanisms/rules depending on API/driver and version. **Do not apply extended-resource `requests.nvidia.com/gpu` syntax blindly to DRA claims.**

### 9.2. Priority, Preemption, and Realistic Expectations

Kubernetes offers `PriorityClass`, preemption, scheduling queues, and quotas. Keep in mind:

- High-priority Pods **cannot conjure GPUs** if no node has the required hardware.
- Preemption cannot bypass node affinity/topology or upgrade drivers.
- Checkpointing an interrupted training Job before preemption must be handled at the application layer.
- Device-level GPU sharing/fairness is not governed solely by Pod priority.

Training workloads should use checkpointing, retries, appropriate `backoffLimit`, and awareness of platform maintenance/preemption windows.

### 9.3. GPU Cluster Autoscaling

Node autoscalers can provision new GPU nodes when node groups are configured and cloud/infrastructure capacity/quotas permit. However:

- Node scale-up can be slow due to VM/host provisioning, driver initialization, and device plugin registration.
- Cloud GPU quotas, hardware stockouts, or account limits can block scale-out.
- An autoscaler cannot run a Pod requesting 4 GPUs on a node type with at most 2 GPUs when the Pod requires **4 GPUs on a single node**.
- Scaling GPU node pools must weigh cost, workload SLAs, topology, zones, and scale-down windows.

Do not confuse "cluster autoscaler is enabled" with "every Pending GPU Pod will resolve itself."

## 10. Lab A: Inspect GPU Resources on Nodes Without Creating Workloads

This first lab is **read-only** and works on clusters with or without GPUs (assuming node read permissions).

### 10.1. Verify Context and Node Resources

```bash
kubectl config current-context
kubectl get nodes -o wide

# List Capacity and Allocatable per node
kubectl describe nodes
```

In `kubectl describe nodes` output, look for:

```text
Capacity:
  cpu:                    16
  memory:                 ...
  nvidia.com/gpu:         4
Allocatable:
  cpu:                    15500m
  memory:                 ...
  nvidia.com/gpu:         4
```

This is a **reading example**, not guaranteed output. If `nvidia.com/gpu` is absent, possible reasons include:

- The cluster actually has no GPUs.
- The device plugin is uninstalled, unregistered, or crashing.
- Nodes have another vendor's GPUs advertising a different resource name.
- Drivers/firmware/runtime are not ready or devices failed health checks.
- You are inspecting a non-GPU node pool.

Do not conclude "no GPU hardware exists" from a single command missing one resource name.

### 10.2. Read Exact Allocatable Values via Node JSONPath

Once you know a real node name:

```bash
kubectl get node NODE_NAME \
  -o jsonpath='{.status.capacity.nvidia\.com/gpu}{"\n"}'

kubectl get node NODE_NAME \
  -o jsonpath='{.status.allocatable.nvidia\.com/gpu}{"\n"}'
```

The `\.` in JSONPath escapes dots in keys like `nvidia.com/gpu`. Empty output means the node does not advertise that exact resource name; inspect `kubectl describe node NODE_NAME` for actual resource keys.

**Do not inspect unrelated sensitive info:** On shared clusters, query only node/Pod metadata you are authorized to read; you never need someone else's Secrets or logs to verify GPU counts.

### 10.3. Count Pods With GPU Allocations on a Node

```bash
kubectl get pods --all-namespaces -o wide
kubectl describe node NODE_NAME
```

`Allocated resources` in `describe node` shows accounted requests/limits on the node. Compare against `Allocatable` to see whether GPUs **remain available for a new Pod**.

Remember `Allocated resources` is not GPU utilization or VRAM usage. A workload can hold a 1-GPU request while sitting completely idle.

### 10.4. Inspect Plugin Infrastructure Within Authorized Scope

On clusters with a platform-managed GPU device plugin, it often runs as a DaemonSet or node service. If permitted to view:

```bash
kubectl get daemonsets -A
kubectl get pods -A -o wide
```

Do not guess vendor DaemonSet names. Only after identifying the platform-managed plugin, use `kubectl describe`/`logs` with proper permissions while avoiding exposing tokens/credentials. **Never restart or delete plugin DaemonSets in production to "refresh GPUs."**

## 11. Lab B: Conditional GPU Verification Job

**Run this section only when Lab A confirmed eligible GPU resources, an admin authorized using one GPU unit, nodes have healthy drivers/runtime/plugins, and quota/capacity permits.**

If nodes lack `nvidia.com/gpu` or GPU quota belongs to another team, **skip Lab B**; study the YAML and verification commands without creating a Pod stuck `Pending` pointlessly.

### 11.1. Prepare a Dedicated Lab Namespace

```bash
kubectl config current-context
kubectl auth can-i create jobs.batch -n default

# Create only if unused by others.
kubectl create namespace gpu-lab
```

If `gpu-lab` already belongs to another team, pick a unique name and update YAML/commands consistently. On clusters enforcing mandatory quotas, obtain an approved `ResourceQuota` and GPU permission; never remove quotas or taints to experiment.

### 11.2. Write the Job Manifest

Create `gpu-smoke.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: gpu-smoke
  namespace: gpu-lab
  labels:
    lesson: gpu-resource
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 600
  template:
    metadata:
      labels:
        lesson: gpu-resource
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: gpu-check
          image: nvidia/cuda:12.4.1-base-ubuntu22.04
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Checking GPU visibility inside container..."
              nvidia-smi
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
              nvidia.com/gpu: "1"
```

**Caveats of this example:**

- The CUDA image/tag is a **reference example**: verify the tag exists in your registry, is still supported, is approved by your organization, and matches the **node driver** before running. If unavailable or incompatible, substitute your platform's approved GPU image. Do not rely on the example tag to assume specific year/cluster compatibility.
- `nvidia-smi` works only with NVIDIA GPUs and tooling; for other vendors use the corresponding diagnostic SDK/tool and **exact resource name**.
- `backoffLimit: 0` prevents endless retry loops if the lab fails.
- `ttlSecondsAfterFinished` cleans up the Job **after completion** if the TTL controller is enabled; it does not cap how long the Job waits to start. Omit TTL if you need logs preserved longer.
- Do not add `privileged`, hostPath mounts, or Kubernetes API privileges just to check a GPU.
- The GPU is requested via `limits.nvidia.com/gpu: "1"`; CPU/memory keep their own requests and limits.

On clusters with GPU node taints, add **admin-approved tolerations**; to target a specific GPU model, add node affinity/selectors using platform-managed labels. Never copy labels/tolerations blindly from another environment.

### 11.3. Validate Before Creating

```bash
kubectl apply --dry-run=server -f gpu-smoke.yaml
```

**Server dry-run does not prove a GPU node has free capacity or healthy drivers.** It checks only what the API server/admission can validate at submission time.

If valid and authorized to run GPU Jobs:

```bash
kubectl apply -f gpu-smoke.yaml
kubectl get job,pods -n gpu-lab -o wide
kubectl describe job gpu-smoke -n gpu-lab
```

Wait with a bounded timeout:

```bash
kubectl wait --for=condition=Complete job/gpu-smoke \
  -n gpu-lab --timeout=180s
```

If waiting fails, **do not repeatedly delete and recreate the Job** without inspecting why. Check:

```bash
kubectl get pods -n gpu-lab -l lesson=gpu-resource -o wide
kubectl describe job gpu-smoke -n gpu-lab
kubectl get events -n gpu-lab \
  --sort-by=.metadata.creationTimestamp
```

Once the Job completes and before TTL cleanup removes it, read logs:

```bash
kubectl logs -n gpu-lab job/gpu-smoke
```

`nvidia-smi` showing a GPU inside the container is a useful smoke test, **yet it does not prove** ML models run optimally, VRAM fits large batches, or multi-tenant isolation is safe.

### 11.4. Clean Up the Lab and Avoid GPU Charges

```bash
kubectl delete job gpu-smoke -n gpu-lab

# Delete the namespace only if you created it yourself and it holds no data to keep.
kubectl delete namespace gpu-lab
```

Deleting a namespace deletes everything inside it; never delete another team's namespace. Confirm Jobs/Pods have terminated before leaving the lab so expensive GPU nodes are not left occupied.

## 12. Troubleshooting: From Pending to In-Container Driver Errors

### 12.1. Pod Pending: No Eligible Device Found

Commands to inspect:

```bash
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get nodes -o wide
kubectl describe node NODE_NAME
```

Common cases:

| Symptom/Event | Likelihood | Remediation |
| --- | --- | --- |
| `Insufficient nvidia.com/gpu` | Not enough allocatable GPUs for requests | Inspect other Pod requests, GPU node pool, quota/hardware capacity |
| `Insufficient cpu` or `Insufficient memory` | Node has GPUs yet lacks companion resources | Fix CPU/RAM sizing, scheduling, capacity; do not remove GPU request |
| No node matches `nodeSelector` | Wrong model/architecture label or missing node pool | Check Node labels using platform taxonomy only |
| Taint lacks toleration | GPU node pool is restricted | Request approved toleration; never strip production taints |
| `FailedScheduling` due to affinity/topology | Node/zone/Pod co-location constraints too narrow | Review affinity, topology, and workload flexibility |
| Resource quota exceeded | Admission rejected Pod creation; Job shows Pod-creation Events | Check ResourceQuota used/hard and quota permissions |
| Pod has GPU request yet node `allocatable` shows no GPU | Broken plugin/driver or wrong resource name | Inspect node Device Plugin, driver health, vendor resource name |
| GPU Pod created on CPU-only cluster | No GPU hardware present | Never test GPU Jobs on CPU-only nodes; use an accelerator lab cluster |

**Separate two layers:** If the Job controller cannot even create a Pod due to quota/admission, you will not see a `Pending` Pod yet. Once a Pod exists and reports `FailedScheduling`, focus on the scheduler and nodes. Read Events so you fix the right layer.

### 12.2. Pod Scheduled Yet Container Fails to Initialize

You may see prolonged `ContainerCreating`, `FailedCreatePodSandBox`, or container runtime errors. Causes include:

- Kubelet fails to execute device allocation from the plugin.
- NVIDIA/AMD driver and container runtime/CRI integration mismatch.
- CDI/device nodes or environment mounts fail to prepare.
- Image pull, registry/network, filesystem, or security admission errors.
- Device Plugin marked the device unhealthy or the node state changed.

Never "fix" this by flipping on `privileged: true` or adding arbitrary `hostPath` mounts. Inspect `describe pod` and plugin/runtime/kubelet logs **within approved permissions and runbooks**, protecting data belonging to other workloads.

### 12.3. Container Running Yet Cannot See GPU

A `Running` Pod where `nvidia-smi` errors is not necessarily a scheduler bug:

1. Confirm the Pod/Job **requested** the right extended resource name and integer count.
2. Confirm the device plugin advertises the GPU and Node allocatable matches.
3. Inspect container logs (driver library/SDK, CUDA runtime compatibility, image contents).
4. Inspect runtime integration and CDI/driver mounts per vendor documentation.
5. Check device permissions/security policies and compatible image variants.
6. Match GPU model and application runtime requirements.

Never treat `limits.nvidia.com/gpu: 1` as a guarantee the app can run every CUDA kernel. Proper allocation is a **necessary condition**, not a sufficient condition for compatibility and performance.

### 12.4. GPU Present Yet Job Runs Slowly

Causes outside the scheduler:

- Undersized CPU data loader; low CPU requests/limits or throttling.
- Insufficient host RAM or VRAM, causing container OOM or framework out-of-memory errors.
- Remote dataset storage with slow network or disk throughput/latency.
- Multiple GPUs lacking proper interconnect/NUMA locality.
- Time-slicing contention or lack of performance isolation.
- Tiny model or batch size underutilizing the accelerator.

Measure GPU utilization, VRAM, memory bandwidth, data pipeline, CPU throttling, and application throughput together. **Node `Allocatable: nvidia.com/gpu: 4` cannot explain why a model uses only 20% GPU.**

### 12.5. Does Restarting a Device Plugin Kill Pods?

Do not generalize an absolute rule from a plugin restart. A device plugin coordinates with kubelet/node and re-registers devices; impact on running Pods or new allocations depends on runtime, driver, and failure mode. Actions to take:

- Monitor Pod status, Node capacity/allocatable, and plugin health.
- Check whether resource names/counts changed or devices became unhealthy.
- Verify running apps still retain GPU access.
- Perform plugin maintenance/rollouts per platform runbook instead of bulk-deleting GPU Pods.

## 13. Extended Resources Do Not Guarantee Security Isolation

GPU workloads often process sensitive datasets, large checkpoints, or proprietary models. Treat these as distinct security boundaries:

### 13.1. Kubernetes Permissions and Node Permissions

- Kubernetes RBAC controls who can create Jobs/Pods, read logs, `exec`, and modify nodes/plugins.
- Namespaces and ResourceQuotas manage tenants, **without forming a complete kernel or GPU hardware boundary**.
- Device plugins/drivers often need node-level privileges; audit their DaemonSets, images, host mounts, and admission controls.
- App Pods never need `cluster-admin` to request a GPU; disable ServiceAccount token automounting when not calling the Kubernetes API.
- Node labels governing placement must be protected from untrusted edits.

### 13.2. Shared Accelerators and Multi-Tenant Data

With GPU sharing, evaluate **VRAM isolation, memory clearing, context switching, driver vulnerabilities, side-channel risks, and runtime bounds** per vendor guidance. Separate CPU/filesystem namespaces do not eliminate shared-accelerator risks.

For mutually untrusted tenants or strict data requirements, consider **dedicated node pools, whole dedicated GPUs, or separate clusters** based on your threat model and hardware/driver traits; never slap on "MIG" or "DRA" and assume VM-grade security isolation.

### 13.3. Cost Control and Temporary Data

- GPU nodes are costly; set run deadlines or Job completion/TTL policies per runbook so workloads do not run forever.
- `ttlSecondsAfterFinished` cleans up a Job **after completion**, without stopping an active runaway Job. To cap runtime, configure `activeDeadlineSeconds` on the Job.
- Models/datasets/checkpoints may live on PVCs/object storage. Deleting a Pod does not guarantee data cleanup or proper recovery.
- Avoid printing secrets/tokens to logs when running runtime diagnostics or GPU profilers.

## 14. Mechanism Selection Guide

| Need | Approach to consider | Additional checks required |
| --- | --- | --- |
| A Job needs one GPU by fixed resource name | Extended resource via Device Plugin | Node allocatable, driver/runtime, compatible image |
| Workload needs a specific GPU model | Extended resource + node labels/affinity | Label taxonomy and true hardware capabilities |
| Multiple small inference services on one GPU | Vendor sharing/time-slicing, or matching profile | VRAM contention, fairness, SLOs, and isolation |
| Hardware-partitionable devices such as MIG | Plugin-advertised profile/resource name | Hardware support, partition config, capacity |
| Selecting devices by attributes/claims on supported versions | DRA with matching driver | APIs, feature support, DeviceClass/ResourceClaim schemas |
| Workload needs GPU + local dataset + fast networking | GPU allocation paired with storage/network topology | PVC/CSI, zones, NUMA, bandwidth, and capacity |
| Multiple teams sharing a GPU cluster | ResourceQuota, RBAC, node pools, admission, monitoring | Cost, fairness, threat model, scheduler latency |
| Multi-hour GPU jobs vulnerable to interruption | Jobs/queues, checkpoints, retries, node autoscaling | Data durability, idempotency, preemption, and quotas |

**No single knob handles placement, device injection, application behavior, performance, and security together.** Each layer requires separate verification.

## 15. Pre-Production GPU Workload Checklist

- [ ] Confirm API server/kubelet and drivers support your chosen mechanism: extended resources/Device Plugin or DRA.
- [ ] Verify the resource name **character-for-character** against `Node.status.allocatable`; never assume every vendor uses `nvidia.com/gpu`.
- [ ] Request extended resources in **integers**; if declaring both requests and limits for them, make them equal.
- [ ] Size CPU/memory requests/limits and data storage, not only GPU count.
- [ ] Verify image/SDK/driver/runtime compatibility and security scanning.
- [ ] Verify GPU model, VRAM, NUMA/interconnect, and node selectors/affinity.
- [ ] If nodes are tainted, grant only approved tolerations; never edit production taints/labels casually.
- [ ] If using GPU sharing/MIG, validate allocation semantics, VRAM caps, isolation, and performance under load.
- [ ] Configure namespace GPU ResourceQuotas, autoscaling bounds, and cloud/hardware quotas.
- [ ] Validate with server dry-run, Pod scheduling, in-container GPU visibility, and a real framework compute test.
- [ ] Monitor GPU utilization, VRAM, errors, Pending Pods, CPU/memory, and app throughput.
- [ ] Never grant `privileged`/`hostPath`/cluster-admin to app Pods unnecessarily.
- [ ] Maintain runbooks for device plugin/driver failures or node drains; never bulk force-delete GPU Pods.
- [ ] Configure checkpoints/backups for long training runs, timeouts, and Job cleanup to control costs.
- [ ] Align GitOps/Helm/Operator source of truth and permissions for modifying plugins/nodes.

## 16. Self-Check Questions

1. Why does `nvidia.com/gpu: "1"` not mean an app gets one CPU core or 1 GiB of VRAM?
2. How do extended resources differ from CPU/memory regarding units and overcommit?
3. When is a `Device Plugin` needed, and at which step does kubelet participate?
4. How do `Node.status.capacity` and `Node.status.allocatable` differ?
5. If a Pod requests one GPU while current node GPU utilization is 0%, is the scheduler guaranteed to place it there?
6. Can you specify `nvidia.com/gpu: "500m"` to request half a GPU?
7. When declaring both GPU requests and limits, how must they relate?
8. Why is targeting a GPU node with `nodeSelector` without declaring `nvidia.com/gpu` the wrong way to allocate GPUs?
9. Do two containers in the same Pod automatically see the same GPU just by sharing a node?
10. When do GPU time-slicing or MIG require dedicated security and VRAM evaluation?
11. Which DRA objects describe device class, availability, and claims?
12. Does ResourceQuota `requests.nvidia.com/gpu: "2"` create two dedicated physical GPUs in the namespace?
13. Distinguish a Pod `Pending` with `Insufficient nvidia.com/gpu` from a `Running` Pod where `nvidia-smi` fails to use the GPU.
14. With a GPU node autoscaler enabled, why can a Pod requesting 4 GPUs stay `Pending` indefinitely?
15. Why must training jobs handle checkpointing and cleanup independently of the GPU resource request?

**Hints:** (1) resource name denotes one device unit per plugin; (2) integer GPU counts, no standard resource overcommit; (3) plugin advertises/allocates devices, kubelet coordinates with runtime; (4) total reported vs. available scheduling budget; (5) no, requests differ from usage; (6) no; (7) equal; (8) selector chooses node without creating device allocation; (9) not automatically, depends on container requests and plugin; (10) whenever sharing/partitioning introduces contention/isolation trade-offs; (11) `DeviceClass`/`ResourceSlice`/`ResourceClaim` and driver; (12) no; (13) scheduler/placement vs. runtime/driver/image; (14) node pool may lack that GPU model, capacity, or quota; (15) Pods/Jobs can be deleted or nodes fail, and GPU allocation does not protect data.

## Summary

**Extended resources** allow Kubernetes to recognize and schedule specialized hardware such as GPUs using **custom resource names and integer counts**. Device Plugins let kubelet advertise capacity/allocatable and coordinate injecting devices into containers; the scheduler evaluates GPU requests alongside CPU/memory, node constraints, and quotas to pick a node. Yet **a scheduled Pod does not guarantee runtime/driver/SDK compatibility**, and available allocatable GPUs do not guarantee performance.

GPU sharing, MIG, and partitioning improve efficiency while introducing trade-offs across **performance, VRAM, and multi-tenant isolation**. **DRA** extends the model to claim- and attribute-based allocation where platforms support it, without removing the need to validate drivers, security, topology, and app health.

For GPU workloads, verify along the chain **resource name → Node allocatable → scheduler Events → device allocation → in-container GPU visibility → real benchmarks/telemetry**. Apply least privilege, quotas, checkpoints, rollbacks, and controlled cleanup to operate accelerators safely in line with Kubernetes desired state.
