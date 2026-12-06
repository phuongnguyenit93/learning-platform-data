# Respecting Committed Resources When Making Workload Placement Decisions

The Kubernetes scheduler decides which node to place a Pod on by checking the resources the Pod requests against the resources still allocatable on each node. The most important input to this decision is **resources.requests**. The scheduler sums the requests already allocated on a node, compares them with **allocatable** resources, and filters out nodes that fail to meet the condition. It then scores the remaining nodes and picks a suitable one.

You must distinguish requests from actual usage and from **resources.limits**. A request is the resource amount the scheduler uses to calculate capacity for additional workloads; it is not a guarantee that an exclusive slice of physical CPU or memory is permanently locked for the Pod. Limits cap container consumption at runtime, whereas the scheduler does not use CPU/memory limits to evaluate Pod fit the way it uses requests.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, understanding how the scheduler respects requests helps learners right-size workloads, explain why Pods stay Pending even when nodes appear idle, and predict the effects of quotas, autoscaling, QoS, and cluster overcommitment.

## 1. What Resources Does the Scheduler Look At?

A node has total hardware resources called **capacity**. However, not all capacity can be handed out to Pods. Kubernetes advertises the amount available for workloads through the node's **status.allocatable**.

Allocatable is usually lower than capacity because the node must reserve resources for the operating system, kubelet, container runtime, and system components. Settings such as kubeReserved, systemReserved, and evictionHard affect how much capacity is reserved for node operations.

~~~mermaid
flowchart TD
    A["Node Capacity"] --> B["Subtract resources reserved for OS and Kubernetes"]
    B --> C["Node Allocatable"]
    C --> D["Subtract total requests of placed Pods"]
    D --> E["Remaining allocatable portion"]
    E --> F["Compare against new Pod request"]
    F --> G["Node qualifies or is filtered out"]
~~~

The scheduler tracks resources requested by Pods counted on the node, rather than looking only at CPU or memory currently in use at query time. This is intentional: workloads can spike suddenly after placement. If the scheduler looked only at instantaneous usage, many Pods could be packed onto a node while idle, then spike together and cause resource exhaustion.

For example, a node has:

- CPU capacity: 8 vCPU.
- CPU allocatable: 7.5 vCPU.
- Total CPU requests of placed Pods: 5.5 vCPU.
- Remaining CPU allocatable according to the scheduler: 2 vCPU.

A new Pod requesting 1.5 vCPU can pass that node's CPU check. A Pod requesting 2.5 vCPU will not fit, even if a CPU measurement at that moment shows existing Pods are only consuming 2 vCPU in total.

### 1.1. Allocatable Differs from Capacity and Usage

| Concept | Meaning | What is it used for? |
|---|---|---|
| Capacity | Total resources reported by the node, such as CPU, memory, ephemeral storage, and device counts. | Shows the overall resource size of the node. |
| Allocatable | Resources available for Pods after accounting for system reservations and node policy. | Serves as the baseline ceiling for the scheduler to check requests. |
| Requested | Total resources declared in Pod requests and accounted to the node by the scheduler. | Represents the resource budget registered by workloads. |
| Actual usage | Resources currently consumed by processes at measurement time. | Useful for monitoring, capacity planning, and performance investigation. |
| Limit | Maximum consumption configured for a container on limit-supported resources. | Controls container behavior while running. |

Allocatable is not a promise that the node always has that exact amount of free CPU or memory. A node can still experience pressure from the kernel, system processes, page cache, daemons, or workloads consuming above their requests. Requests form the basis for scheduling decisions; monitoring usage and node pressure remains essential in operations.

## 2. Requests as the Budget for Scheduling Capacity

### 2.1. Declaring Requests

A container can declare CPU, memory, and ephemeral storage requests:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-api
spec:
  containers:
    - name: api
      image: registry.example.com/report-api:1.2.0
      resources:
        requests:
          cpu: "500m"
          memory: "512Mi"
          ephemeral-storage: "1Gi"
~~~

Common units:

| Resource | Example | How to interpret |
|---|---|---|
| CPU | 1 | One logical CPU in Kubernetes units (typically equivalent to one vCPU or core). |
| CPU | 500m | Half a CPU; m stands for milliCPU, 1000m = 1 CPU. |
| Memory | 512Mi | 512 mebibytes, based on powers of 1024 bytes. |
| Memory | 1Gi | 1 gibibyte, equal to 1024 Mi. |
| Ephemeral storage | 2Gi | Local temporary storage budget on the node for the container writable layer, logs, and kubelet-measured emptyDir. |

Requests should reflect reasonable application resource demand. If declared too low, the scheduler may pack too many workloads onto a node relative to real demand under load. If declared too high, the cluster may reject Pod placement despite spare physical capacity, underutilizing nodes and leaving workloads Pending.

### 2.2. Multi-Container Pods

A Pod can contain a primary container and sidecars. For normal concurrently running containers, the Pod's request is calculated as the sum of each container's requests per resource type.

Example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-with-sidecar
spec:
  containers:
    - name: api
      image: example/api:1.0
      resources:
        requests:
          cpu: "500m"
          memory: "512Mi"
    - name: proxy
      image: example/proxy:2.0
      resources:
        requests:
          cpu: "200m"
          memory: "128Mi"
~~~

This Pod must be accounted with 700m CPU and 640Mi memory requests, before additional factors such as Pod overhead. Therefore, even a small sidecar increases the resource budget of every replica. When a workload has many replicas, the added request multiplies across Pods.

For standard init containers that do not run concurrently with application containers, Kubernetes computes effective requests with a specific rule: comparing the sum of application container requests against the maximum single init container request per resource type, plus Pod overhead if present. Restartable init containers (native sidecars) follow different rules since they can continue running alongside application containers. When workloads use these features, check the documentation for your Kubernetes version instead of summing every container with a naive formula.

### 2.3. Resources Beyond CPU and Memory

The scheduler can evaluate multiple resource types depending on node and cluster configuration:

- CPU and memory.
- Ephemeral storage.
- Maximum Pod count on the node.
- Extended resources such as GPUs or specialized devices advertised by device plugins.
- Other constraints such as node selectors, affinity, taints/tolerations, and topology spread.

For instance, a Pod requesting 1 GPU cannot be placed on a node that does not advertise an available GPU, even if CPU and memory are abundant. Likewise, a Pod can be excluded from a node due to zone constraints, node labels, or taints despite sufficient compute capacity.

## 3. Requests and Limits Serve Different Roles

Requests and limits are commonly declared side by side, yet serve two different stages.

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
~~~

- **Request** helps the scheduler decide whether a Pod can be placed on a node. It also participates in certain runtime mechanisms and autoscaling calculations.
- **Limit** caps container usage while running. Limits do not raise or lower the request budget the scheduler uses for node fit checks.

### 3.1. CPU Requests and CPU Limits

CPU is a compressible and throttled resource:

- CPU requests affect how the scheduler calculates Pod placement and the relative CPU share a container receives under CPU contention.
- CPU limits set a ceiling on CPU usage; a container can be throttled when exceeding this cap within the kernel's enforcement period.
- A CPU limit that is too low can increase latency even while the node still has unused CPU.

For example, a container requesting 500m with a limit of 1 CPU is scheduled based on the 500m request. At runtime, the container can use more than 500m if capacity is available and up to the 1 CPU limit.

### 3.2. Memory Requests and Memory Limits

Memory is enforced differently from CPU:

- Memory requests are used by the scheduler to evaluate Pod placement capacity.
- Memory limits are enforced via kernel/cgroup memory limits.
- When a container exceeds its memory limit, processes inside the container may be OOMKilled.
- If a node runs short on memory, the kubelet may evict Pods based on policy and factors such as priority, usage relative to requests, and QoS.

Memory is not throttled like CPU. Therefore, do not treat a memory limit as a threshold that can be crossed harmlessly for a moment.

### 3.3. What Happens If Only Limits Are Set?

If a container specifies a limit without a corresponding request, Kubernetes may automatically default the request to match the limit for that resource if no other default applies. LimitRange admission can also populate default requests/limits for Pods.

If no request, limit, or default applies, the effective request can be 0 for that resource. This causes the scheduler to undercount budget relative to real needs, so understand cluster defaulting and inspect the Pod spec after admission.

Do not rely on Kubernetes copying limits into requests as a general resource management strategy across workloads. Declare requests explicitly so scheduling and autoscaling have a consistent basis.

## 4. The Scheduler Decides on a Node in Two Phases

Scheduling typically runs a selection cycle for an unassigned Pod.

~~~mermaid
flowchart TD
    A["Pod in Pending state, unassigned to any node"] --> B["Filter: remove unsuitable nodes"]
    B --> C{"Suitable nodes available?"}
    C -->|"No"| D["Pod stays Pending and emits event"]
    C -->|"Yes"| E["Score: score remaining nodes"]
    E --> F["Select highest-scoring suitable node"]
    F --> G["Bind Pod to node"]
    G --> H["Kubelet starts containers"]
~~~

### 4.1. Filter: Checking Whether Nodes Qualify

The scheduler eliminates nodes failing mandatory conditions. Common checks include:

- Sufficient allocatable CPU, memory, and requested resources.
- Available Pod slots on the node.
- Node satisfies nodeSelector or node affinity.
- Node taints are tolerated by the Pod.
- Pod affinity/anti-affinity and topology spread permit the placement.
- Volumes can be attached or satisfy storage topology constraints.
- Enabled scheduling plugins and policies do not exclude the node.

A node with enough CPU but insufficient memory is still eliminated. A node with enough CPU and memory but lacking a GPU requested by the Pod is also eliminated.

### 4.2. Score: Picking the Best Node Among Valid Candidates

If multiple nodes pass Filter, the scheduler uses scoring plugins to rank them. Depending on configuration and version, criteria can balance resource utilization, favor spreading or bin-packing workloads, match topology, and apply other policies.

Scoring never turns a resource-deficient node into a valid node. It only picks within the set that already passed Filter. Thus, if all nodes are filtered out due to insufficient request capacity, the scheduler cannot "pick the least-bad node" by ignoring requests.

### 4.3. Binding and Post-Scheduling States

Once a node is chosen, the scheduler binds the Pod to the node by updating the object via the Kubernetes API. The kubelet on that node accepts the Pod and sets up the sandbox, networking, volumes, and containers as configured.

Being assigned to a node does not mean containers are running or the Pod is Ready. A Pod can still transition into ContainerCreating, ImagePullBackOff, CrashLoopBackOff, or fail readiness probes. Scheduling solves where to run; kubelet and the application must still complete startup steps.

## 5. Example: Calculating Requests and Identifying a Suitable Node

Suppose a cluster has two nodes:

| Resource | node-a | node-b |
|---|---:|---:|
| CPU allocatable | 4 CPU | 8 CPU |
| Allocated CPU requests | 3 CPU | 5 CPU |
| Remaining CPU per scheduler | 1 CPU | 3 CPU |
| Memory allocatable | 16Gi | 32Gi |
| Allocated memory requests | 12Gi | 20Gi |
| Remaining memory per scheduler | 4Gi | 12Gi |

A new Pod requests:

~~~yaml
resources:
  requests:
    cpu: "1500m"
    memory: "6Gi"
  limits:
    cpu: "2"
    memory: "8Gi"
~~~

- node-a has 1 CPU and 4Gi memory left, so it is eliminated: short on both CPU and memory.
- node-b has 3 CPU and 12Gi memory left, so it passes the basic resource check.
- The scheduler still checks affinity, taints/tolerations, topology, storage, and other conditions before binding.

Suppose actual CPU usage on node-a is only 1 CPU and memory usage is 7Gi. Those low usage numbers do not change the request fit outcome in the example. The scheduler still sees node-a with only 1 CPU and 4Gi remaining in its request budget.

### 5.1. When a Sidecar Prevents a Pod from Fitting on Nodes

Suppose the main application requests 700m CPU and 1Gi memory. Adding a sidecar requesting 500m CPU and 512Mi memory increases the effective request of the two concurrently running containers to 1.2 CPU and 1.5Gi memory, excluding overhead.

With 10 replicas, the sidecar adds 5 CPU and 5Gi memory in total workload requests compared to running the main application alone. A seemingly small per-Pod change can cause rollouts or autoscaling to run out of room on the cluster.

## 6. Why Does a Pod Stay Pending Even When Nodes Appear to Have Free Resources?

A Pod in Pending does not necessarily mean a scheduler bug. A common cause is that no single node satisfies all of the Pod's requests and constraints simultaneously.

Common scenarios:

| Symptom | Possible cause | What to check |
|---|---|---|
| Insufficient cpu | Total CPU requests on nodes are near allocatable or the new Pod's request is too large. | Compare requests, allocatable, and placed Pods on each node. |
| Insufficient memory | Memory request budget is exhausted. | Check memory requests, node allocatable, and sidecar/init containers. |
| Insufficient ephemeral-storage | Ephemeral storage request exceeds remaining allocatable. | Check ephemeral-storage requests, node disk, and eviction config. |
| Too many pods | Node hit its Pod limit or CNI has its own limit. | Check Pod counts, maxPods, and node network config. |
| Untolerated taint | Pod lacks a matching toleration for the node. | Check node taints and Pod tolerations. |
| Node affinity/selector mismatch | No node has labels matching the condition. | Check nodeSelector, affinity, and actual labels. |
| Volume node affinity conflict | PV or storage topology is incompatible with candidate nodes. | Check PV, StorageClass, zones, and CSI events. |
| Quota exceeded | Admission rejected Pod creation due to ResourceQuota. | Check quotas and workload/namespace events. |

There is an important distinction: ResourceQuota is typically enforced when creating or updating objects in a namespace via admission, before the scheduler ever receives the Pod to schedule. If a quota is exceeded, the Pod creation request may be rejected outright rather than producing a Pending Pod for the scheduler. LimitRange can apply defaults or min/max bounds for requests and limits. Check both object creation errors and scheduling events.

Diagnostic commands:

~~~bash
kubectl describe pod <pod-name> -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl describe node <node-name>
kubectl get nodes -o wide
kubectl get pods -A -o wide
~~~

In the Pod's Events section, look for scheduler messages such as **FailedScheduling** and the reason text. Messages typically state how many nodes were eliminated due to CPU, memory, taints, or other constraints.

## 7. How Requests Affect QoS and Survival Under Node Resource Pressure

Kubernetes assigns Pods to QoS classes based on the CPU and memory requests and limits of containers in the Pod.

| QoS class | Basic condition | Operational implication |
|---|---|---|
| Guaranteed | Every container has CPU and memory requests and limits, and request equals limit for each resource. | Clearly declared bounds; generally favored over BestEffort/Burstable in certain eviction situations. |
| Burstable | Does not meet Guaranteed, yet at least one container has a CPU or memory request or limit. | Has baseline requests, though configuration may allow usage above requests up to limits. |
| BestEffort | No container declares any CPU or memory request or limit. | No declared CPU/memory budget; vulnerable when nodes come under resource pressure. |

QoS class is not the sole absolute order deciding which Pod gets evicted. Under node resource pressure, the kubelet also considers Pod priority, usage relative to requests, and related factors. A Burstable Pod consuming far above its request may be considered before another Pod in the same class staying closer to its request.

Requests help the scheduler avoid overbooking workloads relative to declared budgets, yet do not stop applications from consuming past their requests. For instance, a Pod requesting 500Mi with a 2Gi limit can consume nearly 2Gi if the node allows. If multiple Pods surge in memory simultaneously, the node can enter MemoryPressure and the kubelet must evict some Pods.

For CPU, containers can use above their requests when CPU is idle, while under contention requests determine relative CPU shares. For memory, exceeding requests is not throttled; memory limits and eviction policies decide what happens when memory runs low.

## 8. Quotas, Defaults, and Namespace Policies

The scheduler is not the only component governing whether a workload is admitted to the cluster.

### 8.1. LimitRange

LimitRange can apply default values and enforce min/max bounds for requests and limits in a namespace. For instance, if users omit requests, admission can inject default values per namespace policy.

This prevents workloads from omitting resource declarations or requesting excessive amounts. However, overly high default requests can make Pods hard to schedule; overly low defaults prevent cluster budgets from reflecting real needs.

### 8.2. ResourceQuota

ResourceQuota caps total resources requested or used in a namespace, such as total CPU/memory requests and limits or Pod count. A Pod may fit on a node yet fail creation because its namespace hit quota.

Example:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-compute
  namespace: production
spec:
  hard:
    requests.cpu: "20"
    requests.memory: "40Gi"
    limits.cpu: "40"
    limits.memory: "80Gi"
    pods: "50"
~~~

Quota is a namespace-scoped limit; allocatable and requests govern scheduling per node. These two checks are independent: spare quota does not guarantee a fitting node exists, and spare node resources do not guarantee the namespace still has quota.

You can inspect them:

~~~bash
kubectl describe resourcequota -n production
kubectl describe limitrange -n production
~~~

## 9. How Requests Relate to HPA and Cluster Autoscaler

Requests also affect autoscaling.

HorizontalPodAutoscaler (HPA) can use CPU utilization to adjust replica counts. With percentage-based CPU utilization metrics, the request is the denominator used to calculate utilization. If a container lacks an appropriate CPU request, HPA may be unable to compute utilization for that metric or make intended scaling decisions.

When HPA scales up replicas, total workload CPU/memory requests increase proportionally. If no node has enough allocatable capacity, new Pods remain Pending. Cluster Autoscaler (if installed and configured) can add nodes when Pods are unschedulable and adding a node is evaluated to give the Pod a place to run. Autoscaler cannot fix every Pending case: new nodes do not help if the Pod has impossible affinity, namespace quota is exhausted, requests exceed maximum node size, or storage/policy prevents placement.

For example, an API has 3 replicas, each requesting 500m CPU and 512Mi memory. Total requests are 1.5 CPU and 1.5Gi memory. If HPA scales to 8 replicas, total requests rise to 4 CPU and 4Gi memory, excluding sidecars, init containers, and overhead. Capacity planning must account for peak expected replicas, not just initial replicas.

### 9.1. Choosing Requests Based on Metrics

A practical approach:

1. Measure workload CPU and memory across representative load cycles.
2. Identify baseline, peak-hour consumption, and burst variability.
3. Set CPU requests high enough for proper scheduler placement and a sensible HPA denominator.
4. Set memory requests reflecting steady-state demand, accounting for heap, native memory, and caches.
5. Set limits according to policy and application behavior; avoid overly tight CPU limits that increase throttling.
6. Monitor Pending Pods, throttling, OOMKilled, node pressure, and cost to tune values.
7. Account for sidecars, init containers, daemon workloads, and HPA-driven replica growth.

There is no universal optimal request/limit ratio for every application. CPU-bound APIs, memory-heavy databases, batch workers, and proxy sidecars have distinct profiles. Requests should reflect operational telemetry and service goals.

## 10. Pre-Placement Verification Workflow

Before deploying a workload or increasing replicas, use this workflow:

1. **Read Pod requests:** sum across containers, init containers, and overhead if present.
2. **Check node allocatable:** inspect CPU, memory, ephemeral storage, and extended resources.
3. **Calculate allocated requests:** check existing Pods on nodes and their requests.
4. **Check non-resource conditions:** affinity, taints/tolerations, topology, volumes, and maxPods.
5. **Check namespace policies:** LimitRange, ResourceQuota, and admission policies.
6. **Estimate scaled load:** multiply per-Pod requests by max replicas, including sidecars.
7. **Monitor after placement:** verify scheduling events, container status, usage, throttling, OOMs, and node pressure.

Commands to view Pod and node requests:

~~~bash
kubectl get pods -n production -o wide
kubectl describe node <node-name>
kubectl top nodes
kubectl top pods -n production
~~~

Note: kubectl top shows current utilization from the Metrics API, not the request budget used by the scheduler. Use it to compare usage against requests, not by itself to conclude a node has room for new Pods.

## 11. Common Misconceptions

- **"Low node CPU usage means any Pod can be placed."** The scheduler evaluates requests, allocatable capacity, and constraints; low usage does not expand remaining request budget.
- **"Requests are exclusively reserved physical resources."** Requests are a scheduling budget and basis for runtime controls; they do not guarantee physical CPU/memory is permanently locked off.
- **"Limits decide whether a Pod fits on a node."** The scheduler mainly uses requests for fit checks; limits cap usage when containers run.
- **"Having a request prevents an application from exceeding it."** Containers can consume above requests when capacity allows and up to limits; CPU in particular can use idle cycles.
- **"A Pending Pod always means the cluster is out of CPU."** Pods can be rejected due to memory, ephemeral storage, GPUs, maxPods, affinity, taints, topology, or volumes.
- **"Spare quota means Pods will schedule."** Namespace quotas and per-node allocatable resources are two separate checks.
- **"Adding nodes always fixes Pending."** New nodes will not fix exhausted quotas, invalid constraints, storage topology mismatches, or requests exceeding maximum node size.
- **"HPA only needs CPU usage."** For percentage-based utilization, CPU requests affect the calculation; missing or mis-sized requests impair autoscaling.

## 12. Self-Check Questions

1. Why does the scheduler use allocatable capacity and total requests instead of looking only at current CPU/memory usage?
2. How is CPU request calculated for a Pod with two containers requesting 500m and 200m CPU respectively?
3. How do CPU requests and CPU limits affect scheduling versus runtime differently?
4. Why can a memory limit cause OOMKilled, whereas a CPU limit typically causes throttling?
5. If a Pod passes resource request fit yet fails node affinity, will the scheduler place it on that node?
6. How do ResourceQuota and node allocatable control two different scopes?
7. When HPA scales up replicas, how do total workload requests change and why can Pending Pods appear?
8. Why is kubectl top insufficient to conclude a node has capacity for a new Pod?

The scheduler respects declared workload resource budgets to avoid placing Pods beyond allocatable capacity under the cluster's model. Requests form the basis of that decision; limits govern container behavior at runtime; allocatable describes what the node can provide to Pods. Combining this knowledge with affinity, quotas, topology, storage, and projected replica counts enables teams to predict schedulability, reduce Pending states, and operate clusters more reliably.
