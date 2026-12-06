# Evaluating Resource Sharing and Overcommitment Risks

A Kubernetes cluster typically runs multiple workloads across the same group of nodes. Pods share CPU, memory, ephemeral storage, devices, and infrastructure bandwidth. To decide whether additional Pods can be placed, the scheduler relies on the resource requests declared by workloads and the allocatable resources of each node. While containers run, the runtime and kernel continue governing usage according to requests, limits, and actual node state.

Risk emerges when the total resources workloads can consume exceed the node's physical capacity or safe operating capacity. For CPU, allowing total limits to exceed allocatable can take advantage of idle CPU, but when multiple containers spike simultaneously, they contend and may be throttled. For memory, overcommitting is more dangerous because memory cannot be shared by slowing down execution; when actual demand exceeds what the node can supply, containers may be OOMKilled or Pods evicted due to node pressure.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners must evaluate requests, limits, usage, QoS, quotas, autoscaling, and headroom together to decide whether a cluster can accept more workloads while maintaining stability.

## 1. At Which Layers Are Resources Shared?

When multiple Pods run on the same node, they share several types of resources:

- **CPU:** processing time across cores. Containers can contend for CPU when multiple workloads are busy together.
- **Memory:** physical RAM and kernel-managed memory. Containers need enough memory for heaps, caches, buffers, and child processes.
- **Ephemeral storage:** local disk capacity used for writable layers, container logs, and `emptyDir`.
- **Specialized devices:** GPUs or extended resources advertised by device plugins. Some devices are allocated in whole units.
- **Storage I/O:** Pods may access the same device or remote storage system and contend for IOPS, throughput, and latency.
- **Network:** Pods share NIC capacity, network paths, CNI, and network services.

Kubernetes provides a standard request/limit model for CPU, memory, and ephemeral storage. Extended resources like GPUs can be declared and scheduled by counts advertised by the node. However, network bandwidth and storage IOPS do not have a unified request/limit mechanism in the core API like CPU/memory; managing those limits generally depends on the CNI, CSI, storage backend, or provider tooling.

~~~mermaid
flowchart TD
    N["Node allocatable and actual capacity"] --> C["CPU"]
    N --> M["Memory"]
    N --> E["Ephemeral storage"]
    N --> X["GPU / extended resources"]
    N --> I["Storage I/O and network"]
    C --> P1["Pod A"]
    C --> P2["Pod B"]
    M --> P1
    M --> P2
    E --> P1
    E --> P2
    I --> P1
    I --> P2
~~~

A node may still have CPU available while running out of memory, or have CPU and memory while exhausting ephemeral storage. Therefore, capacity evaluation cannot rely on a single metric.

## 2. Distinguishing Request, Limit, and Usage

These three figures answer three different questions:

| Metric | Meaning | Role in Resource Management |
|---|---|---|
| **Request** | The resource amount a workload declares it needs to be scheduled. | Used by the scheduler to calculate Pod acceptance feasibility; CPU requests also influence CPU sharing during contention. |
| **Limit** | The maximum usage configured for a container on resources that support limits. | Enforced by the runtime/kernel while the container runs. |
| **Actual usage** | The amount of resources a container or node is consuming at measurement time. | Used to monitor load, performance, and detect resource pressure. |

Example container declaration:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "2"
    memory: "2Gi"
~~~

The scheduler counts the Pod with 500m CPU and 512Mi memory for this container, plus requests of other containers and Pod overhead per the applicable rules. At runtime, the container can use more than 500m CPU if the node has capacity, but cannot exceed the 2 CPU limit due to throttling. Memory can grow above 512Mi up to the 2Gi limit; if it hits the limit, processes may be OOM-killed by the kernel.

A request is not a slice of physical CPU or RAM isolated exclusively for the container. Nor is a limit a usage forecast. A workload with a low request and high limit may run smoothly while the cluster is idle, then trigger contention when multiple workloads surge together.

### 2.1. Three Ratios to Monitor

Three ratios can be used to assess a node or node group. These ratios are analytical tools, not mandatory Kubernetes defaults.

**Request commitment ratio:**

\[
\text{Request ratio} =
\frac{\sum \text{effective requests}}{\text{allocatable}}
\times 100\%
\]

This ratio shows how much of allocatable capacity workloads have reserved through requests. The scheduler will generally stop placing new Pods if the new request exceeds fitting capacity on the node.

**Limit overcommit ratio:**

\[
\text{Limit ratio} =
\frac{\sum \text{effective limits}}{\text{allocatable}}
\times 100\%
\]

This ratio indicates whether total declared usage ceilings exceed node capacity. For standard Pods, you can sum the limits of concurrently running containers; Pods with init containers or restartable init containers require effective limits following Kubernetes resource calculation rules. If a container omits a limit for the resource in question, that container has no declared per-container cap and the limit ratio cannot be treated as a complete finite sum. A CPU limit ratio above 100% can be an intentional choice. A high memory limit ratio raises risk if multiple workloads approach their limits simultaneously.

**Usage ratio:**

\[
\text{Usage ratio} =
\frac{\text{actual usage}}{\text{allocatable}}
\times 100\%
\]

The usage ratio reflects the state at measurement time. It can shift rapidly with load and does not tell you how much request budget the node has left for the scheduler to place new Pods.

Do not substitute one ratio for another. A node with low usage but a high request ratio can still reject new Pods. Conversely, a low request ratio with high usage can indicate workloads are exceeding their requests or node system processes are consuming substantial resources.

## 3. CPU Overcommitment: High Utilization at the Cost of Contention

CPU is a time-shareable resource. If one container does not use all the CPU it could run on, other workloads can use the remaining capacity. Thus, having total CPU limits exceed CPU allocatable is a common overcommit practice.

Example node with 8 CPU allocatable:

- Sum of Pod CPU requests: 6 CPU.
- Sum of CPU limits: 12 CPU.
- Current total CPU usage: 4 CPU.

The request ratio is 75%, the limit ratio is 150%, and the usage ratio is 50%. The node can still run these workloads because the scheduler checks requests and does not require total CPU limits to be below allocatable.

If all containers spike in load together, they will compete for the 8 CPUs. Containers with CPU limits may be throttled upon hitting their quotas. Containers without limits can consume remaining CPU depending on sharing mechanisms and node load. CPU requests participate in determining relative weights during contention, but do not guarantee a container always receives its exact CPU request like a dedicated physical core.

### 3.1. When Does CPU Overcommitment Cause Problems?

- CPU usage across multiple Pods rises simultaneously during peak hours.
- Containers have CPU limits set too low and get throttled even while the node still has spare CPU.
- Latency-sensitive workloads share nodes with batch jobs that produce sharp CPU spikes.
- Requests are declared lower than actual demand, causing the scheduler to place too many workloads.
- Nodes run many DaemonSets or system processes beyond what was budgeted.

CPU overcommitment can raise latency, reduce throughput, and lengthen processing times. It does not necessarily stop Pods immediately, but it can cause SLO violations.

### 3.2. Reducing CPU Risk

- Measure CPU usage during both normal hours and peak load.
- Set requests reflecting representative demand; do not lower requests merely to pack more Pods.
- Choose CPU limits based on application characteristics and latency goals; consider omitting limits for certain workloads where cluster policy permits.
- Separate batch workloads and latency-sensitive services if they interfere with each other.
- Monitor CPU throttling alongside latency and queue depth.
- Maintain headroom so nodes can absorb bursts and node-loss events.

## 4. Memory Overcommitment: Risk of OOM and Node Pressure

Memory differs from CPU because a container cannot be "run slower" to free allocated memory. When memory usage climbs, the kernel must keep required memory pages or reclaim reclaimable regions. If pressure keeps growing, containers may exceed memory limits or the node may enter `MemoryPressure`.

Suppose a node has 32Gi memory allocatable, total requests are 24Gi, and total limits are 48Gi. The request ratio is 75% and the limit ratio is 150%. This setup can run smoothly when actual usage is low, but if multiple containers grow close to their limits together, total demand can exceed the RAM the node has.

Distinguish two situations:

1. **Container exceeds memory limit:** the kernel can OOM-kill processes in the container's cgroup. Kubernetes usually shows the reason `OOMKilled` and the container may restart per `restartPolicy`.
2. **Node runs low on memory:** kubelet detects `MemoryPressure` and may evict Pods to protect the node. If pressure builds too rapidly, the kernel OOM killer may also intervene before kubelet can react.

A memory request does not cap how much RAM a container can use. It is the scheduler's placement basis and an important benchmark in resource-pressure evaluation. If workloads routinely use several times their requests, the cluster may be effectively overcommitted even when the request ratio looks safe.

### 4.1. Why Is Memory Overcommitment Hard to Predict?

- Application heaps grow with request count or data size.
- Caches can expand over time.
- Garbage collection does not immediately return every memory region to the operating system.
- Native memory, thread stacks, buffers, and non-heap libraries may not show up in heap metrics that application teams normally watch.
- A traffic spike can raise memory across many replicas simultaneously.
- Sidecars, agents, and init containers also consume memory.
- Page cache and system processes leave the node with less real memory than applications perceive.

Therefore, do not choose memory requests based solely on average usage. Measure peaks across load cycles, run load tests, and include headroom.

### 4.2. Reducing Memory Risk

- Set requests close to steady demand while accounting for representative peaks.
- Set limits aligned with node capacity and the application's memory profile.
- Monitor working set, OOMKilled events, restart counts, and node `MemoryPressure`.
- Avoid packing multiple workloads with simultaneous memory bursts onto the same node.
- Bound caches and concurrency inside the application.
- Test losing a node to confirm remaining workloads do not overload surviving nodes.

## 5. Ephemeral Storage and I/O Bottlenecks

Ephemeral storage on a node is consumed by container writable layers, container logs, and disk-backed `emptyDir` volumes. Workloads can declare requests and limits for ephemeral storage. If usage climbs too high, the node may encounter `DiskPressure` or Pods may be evicted under kubelet policy.

A Pod can have low CPU and memory usage yet still fill the disk through unbounded logs, large temporary files, or filesystem caches. Monitor disk space and inodes, not just CPU and memory.

~~~yaml
resources:
  requests:
    ephemeral-storage: "2Gi"
  limits:
    ephemeral-storage: "5Gi"
~~~

Requests help the scheduler account for temporary storage demands during placement. Limits are used by kubelet to govern local ephemeral storage usage under the node's accounting mechanism. Measurement and enforcement capabilities can depend on filesystem and kubelet configuration.

For PersistentVolumes, PVC capacity and provisioning are a separate layer. However, Pods can still compete for IOPS, throughput, and latency on the same storage backend. A 1Ti PVC does not mean a workload is guaranteed a specific IOPS rate. Inspect StorageClass parameters, CSI drivers, provider QoS, and backend metrics.

Networking can also become a bottleneck when multiple Pods transfer large data simultaneously. Core Kubernetes does not provide generic network bandwidth requests/limits like CPU/memory; rely on CNI, policies, service mesh, or infrastructure QoS mechanisms.

## 6. QoS, Priority, and Eviction Under Node Scarcity

Kubernetes classifies Pods as Guaranteed, Burstable, or BestEffort based on CPU and memory requests/limits under QoS rules. This classification helps clarify the degree of resource declaration, but does not guarantee a Pod will never be evicted.

| QoS Class | Basic Condition | Characteristics |
|---|---|---|
| Guaranteed | Every container has CPU and memory requests and limits, with request equal to limit for each resource. | Tighter declaration, more predictable; generally better positioned under node pressure than less-specified workloads. |
| Burstable | Does not satisfy Guaranteed, but has at least one CPU/memory request or limit. | Has a baseline request, can use above request up to limit. |
| BestEffort | No container declares any CPU or memory request or limit. | Registers no CPU/memory budget; usually the group affected first when resources run short. |

Under node pressure, eviction order does not depend solely on the QoS name. Kubelet evaluates whether a Pod is using more than its request, Pod priority, and usage relative to request. QoS class is a useful predictive signal, but does not replace checking these factors.

PodPriority lets you distinguish workload importance. Higher priority can give a Pod preference in certain scheduling and eviction decisions, though it creates no extra CPU or memory. If every Pod is given high priority, differentiation disappears; priorities must also be governed by clear policy.

PodDisruptionBudget (PDB) limits how many Pods can be voluntarily disrupted during certain eviction operations via the Eviction API. A PDB does not protect Pods against node failures or OOM kills, and creates no extra resource capacity. PDBs help preserve availability during maintenance, while capacity planning must ensure the cluster has room to reschedule workloads.

## 7. Namespace Quotas Do Not Replace Node Capacity

ResourceQuota controls the aggregate resources or object counts consumed inside a namespace. LimitRange can set default values and min/max bounds for container requests/limits.

Example quota:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: production
spec:
  hard:
    requests.cpu: "30"
    requests.memory: "60Gi"
    limits.cpu: "60"
    limits.memory: "120Gi"
    pods: "80"
~~~

Quotas prevent one namespace from consuming the bulk of an allocated budget. However, remaining quota does not mean Pods will schedule: individual nodes must still have enough allocatable capacity and satisfy affinity, taints, topology, and storage constraints. Conversely, nodes may have free resources while the namespace has hit its quota, causing the API server to reject Pod creation.

LimitRange can fill in default requests/limits when a manifest omits them. Defaults set too low cause the scheduler to undercount; defaults set too high make Pods hard to place and inflate request commitment. Inspect the effective spec after admission to know the exact values applied to the Pod.

## 8. Evaluating Capacity and Overcommitment Risk

Capacity must be evaluated at both the node level and the cluster level. Total cluster allocatable is only a theoretical sum; Pods are further constrained by topology, affinity, volumes, node types, and fault tolerance.

### 8.1. Single-Node Calculation Example

Suppose a node has:

| Metric | CPU | Memory |
|---|---:|---:|
| Allocatable | 8 CPU | 32Gi |
| Current requests | 6 CPU | 24Gi |
| Current usage | 4 CPU | 18Gi |
| Current limits | 12 CPU | 48Gi |

The node currently has a 75% request ratio, usage ratios of 50% CPU and 56.25% memory, and a 150% limit ratio for both resources.

A new Pod declares:

~~~yaml
resources:
  requests:
    cpu: "1500m"
    memory: "6Gi"
  limits:
    cpu: "2"
    memory: "8Gi"
~~~

After adding the Pod, total requests become 7.5 CPU and 30Gi memory, or 93.75% of allocatable for both resources. The Pod fits the request budget provided all other scheduling conditions are met.

However, total limits rise to 14 CPU and 56Gi memory. The CPU limit ratio is 175%; the memory limit ratio is also 175%. If CPU load surges concurrently, containers may be throttled. If memory usage rises near limits concurrently, total demand can exceed node capacity and cause OOM or eviction.

This example shows the scheduler can accept a Pod by requests while operations still need to assess risk from limits and usage. "Schedulable" does not mean "safe under all loads."

### 8.2. Accounting for Node Failure

A cluster may have sufficient resources when every node is healthy yet fall short when one node is lost. If critical workloads must keep serving after a node fails, recalculate capacity across the remaining nodes.

For example, a cluster has three identical nodes, each with 8 CPU and 32Gi memory allocatable. Total allocatable is 24 CPU and 96Gi. When one node is lost, remaining capacity drops to 16 CPU and 64Gi. If total workload requests are 20 CPU and 72Gi, the cluster cannot reschedule all workloads after the failure even though total requests were previously below total allocatable.

Define a reserve level aligned with availability targets: N+1 nodes, loss of an availability zone, or an acceptable level of service degradation. Pod topology spread and anti-affinity distribute replicas, but do not create new resources.

### 8.3. Accounting for HPA and Rollout Surge

Capacity must accommodate more than just the current replica count. Account for:

- HPA `maxReplicas`, not just `minReplicas`.
- Deployment `maxSurge` when rollouts create new Pods before removing old ones.
- Sidecars, init containers, and Pod overhead.
- DaemonSets running on every node.
- System workloads and reserved resources.
- Pods that may need rescheduling during node drain or node loss.
- PVC topology and volume attachment limits.

If HPA can scale from 4 to 12 replicas, workload requests can triple. If a rollout allows an additional 25% surge, the cluster also needs temporary space for extra Pods during the version transition.

## 9. Pre-Deployment Resource-Sharing Assessment Workflow

A practical workflow can follow these steps:

1. **Measure representative usage:** collect CPU, memory, ephemeral storage, I/O, and network across multiple load cycles, including peak hours.
2. **Determine requests:** choose request values representing operational demand, factoring in peaks and variance.
3. **Set deliberate limits:** assess CPU limits, memory limits, and ephemeral-storage limits separately; do not copy the same ratio across every resource type.
4. **Sum across replicas:** multiply requests/limits by current and `maxReplicas`; add sidecars, init containers, and overhead.
5. **Check node distribution:** verify allocatable, committed requests, taints, affinity, topology, GPUs, and volume constraints.
6. **Model degradation scenarios:** simulate losing a node, draining a node, rollout surge, or an unavailable zone.
7. **Set headroom:** preserve capacity for bursts, system daemons, new workloads, and replacement Pods.
8. **Monitor and adjust:** compare requests against usage, throttling, OOMs, evictions, Pending Pods, and SLOs to update configurations.

Headroom is not a fixed percentage across every cluster. Latency-sensitive services, batch workloads, and memory-heavy applications require different reserves. Use load test results, historical metrics, and availability requirements to determine it.

## 10. Observability Tools and Inspection Commands

### 10.1. Checking Resources and Request/Limit Levels on a Node

~~~bash
kubectl describe node <node-name>
~~~

The **Allocated resources** section displays total declared requests and limits on the node along with percentages relative to allocatable. This is a useful view for spotting request commitment and limit overcommitment.

### 10.2. Checking Current Usage

~~~bash
kubectl top nodes
kubectl top pods -A
kubectl top pods -n production --containers
~~~

These commands rely on the Metrics API. They show usage at collection time and do not replace historical metrics. To evaluate peaks and trends, use a monitoring system with time-series storage.

### 10.3. Checking Configuration and Events

~~~bash
kubectl get pods -n production -o wide
kubectl describe pod <pod-name> -n production
kubectl describe resourcequota -n production
kubectl describe limitrange -n production
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Look for indicators such as:

- **FailedScheduling:** requests do not fit nodes or constraints are unmet.
- **OOMKilled:** container terminated due to memory limit or OOM mechanism.
- **Evicted:** kubelet removed the Pod due to node pressure or an eviction condition.
- **MemoryPressure / DiskPressure:** the node is short on the corresponding resource.
- **CPU throttling:** container CPU is being capped; requires cgroup metrics or monitoring to observe.
- **ResourceQuota exceeded:** namespace has no remaining quota budget for requests/limits or new objects.

Not every cause appears in a single command. Combine Pod events, node conditions, container `lastState`, metrics, and application logs to reconstruct the sequence of events.

## 11. Common Misconceptions

- **"A request ratio under 100% means the node is safe."** It only indicates total requests have not exceeded allocatable. Usage can rise above requests and cause CPU contention or memory pressure.
- **"A limit ratio over 100% is always an error."** For CPU, total limits above allocatable can be an intentional overcommit policy. For memory, evaluate the likelihood of containers spiking together and the impact of OOMs.
- **"CPU and memory overcommit carry the same risk."** CPU can be time-shared and throttled; memory scarcity can lead to OOM kills or eviction.
- **"A Pod with a request has dedicated physical resources reserved."** Requests are a scheduling budget and resource-sharing basis, not isolated physical CPU cores or RAM.
- **"`kubectl top` tells you whether the scheduler can accept more Pods."** `kubectl top` shows current usage; the scheduler evaluates committed requests and allocatable alongside constraints.
- **"QoS Guaranteed means a Pod is never evicted."** Node pressure, Pod priority, and other conditions can still affect it; Guaranteed does not replace capacity planning.
- **"Remaining ResourceQuota means the cluster has capacity."** Quota is a namespace cap, while scheduling must still find a suitable node.
- **"Total cluster capacity is always usable by any Pod."** Affinity, topology, storage, extended resources, and node failures can fragment or reduce usable capacity.
- **"Adding more nodes always solves overcommitment."** Workloads may still be constrained by quotas, node types, storage backends, networking, or scheduling rules.

## 12. Self-Check Questions

1. What three states do request ratio, limit ratio, and usage ratio measure?
2. Why is CPU limit overcommit generally more acceptable than memory limit overcommit?
3. A node has 8 CPU allocatable, 6 CPU total requests, and 12 CPU total limits. What can happen when all containers spike in load together?
4. Why might memory usage exceeding requests not cause an OOM immediately, yet still push a node into `MemoryPressure`?
5. How do QoS class and Pod priority affect eviction decisions differently?
6. How must ResourceQuota and node allocatable be checked independently?
7. Why must HPA `maxReplicas` and rollout `maxSurge` be factored into capacity planning?
8. If a node is lost, how should total requests be recalculated across the remaining nodes?
9. Which resource types lack a unified request/limit model in core Kubernetes similar to CPU and memory?

Managing resource sharing is a balance between deployment density and load resilience. Requests help the scheduler plan against budgets; limits govern usage ceilings; usage shows what is happening; and QoS, priority, and eviction govern how the cluster reacts under scarcity. By evaluating individual nodes, the whole cluster, and capacity-loss scenarios, teams can choose controlled overcommit levels and keep enough headroom for workloads to continue running stably.
