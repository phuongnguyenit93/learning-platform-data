# Tracking Resource Requests, Actual Usage, and Limits

When operating workloads on Kubernetes, three frequently confused numbers are **requests**, **usage**, and **limits**. Requests describe the resource demand the scheduler uses to find a suitable node and serve as the basis for certain autoscaling calculations. Usage is the amount of CPU, memory, or other resources a workload actually consumes when measured. Limits set a runtime ceiling for resources that have corresponding enforcement mechanisms. These three numbers answer three different questions; looking at any one in isolation often leads to wrong conclusions about performance or capacity.

A Pod can use more CPU than its request and still run normally if the node has spare CPU and the container has not hit its limit. A container can use more memory than its request as long as it stays below its limit. Conversely, a node might show spare aggregate CPU while a container is still throttled because it hit its CPU limit. A Pod might be Running and suddenly get `OOMKilled` after a memory spike. Therefore, resources should be read at the container, Pod, and node levels while comparing requests, limits, QoS, HPA, and scheduling state.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to track requested resources, actual usage, and limits to explain Pending Pods, CPU throttling, memory pressure, OOM events, autoscaling, and cluster capacity for accepting new workloads.

## 1. Three Quantities to Track Together

| Quantity | Meaning | How Kubernetes uses it | Operational question |
|---|---|---|---|
| **Request** | Resource demand declared for a container or Pod. | Scheduler evaluates Pod placement; CPU request is also the denominator for HPA CPU utilization. | How many resources does the Pod need to be scheduled and run stably? |
| **Usage** | Actual resource consumption measured over a period. | Metrics API and monitoring systems provide observation data; HPA uses resource metrics when configured. | How much is the workload consuming and how is the trend changing? |
| **Limit** | Maximum runtime cap enforced for limitable resources. | CPU may be throttled; memory may trigger OOMKill when exceeded. | Is the container hitting its ceiling and being constrained? |

~~~mermaid
flowchart TD
    A["Pod declares requests and limits"] --> B["Scheduler"]
    B --> C["Compare request with Node Allocatable"]
    C --> D["Pod is placed on node"]
    D --> E["Container runs"]
    E --> F["Metrics record usage"]
    F --> G["Compare usage with request"]
    F --> H["Compare usage with limit"]
    G --> I["Capacity / HPA / VPA"]
    H --> J["Throttling / OOM / investigation"]
~~~

Requests and limits are declared in the Pod spec, typically per container. Usage is collected from nodes and runtimes, then exposed through the Metrics API or monitoring systems. The scheduler does not wait for a workload to run before deciding if resources suffice; it evaluates requests and scheduling constraints at placement time.

### 1.1. Request Is Not Actual Usage

If a container declares a CPU request of 500m but typically uses 150m, the scheduler still counts 500m when evaluating node capacity. The gap between request and usage may serve as headroom for workload bursts, or it may indicate an over-provisioned request.

If requests are lower than actual demand, too many Pods can be packed onto the same node. Under heavy load, containers contend for CPU or memory and service quality can suffer. Requests should be based on representative measurements, not just idle usage.

### 1.2. Usage Can Exceed Request

A CPU request is not a usage ceiling. A container can consume CPU above its request if the node has free CPU and the container has not hit its limit. Requests primarily govern scheduling decisions and relative weighting during CPU contention.

Memory usage can also exceed the memory request. Requests are used by the scheduler to calculate placement feasibility; they do not prevent a process from allocating additional memory. When memory exceeds the limit, the container can be OOMKilled. When a node runs low on memory, kubelet can evict Pods based on policies and priority.

### 1.3. Limit Is a Runtime Ceiling, Not Reserved Capacity

A CPU limit caps the CPU time a container is allowed to consume within a quota period. If a workload tries to use more, it can be throttled even when the node has unused CPU.

A memory limit caps a container's memory usage. Exceeding it can cause the kernel OOM killer to terminate the process. A memory limit is not an auto-scaling or heap-shrinking mechanism; the application must be designed to operate within that bound.

Do not assume setting a 2-CPU limit guarantees 2 CPUs are always reserved for the container. A limit is only a ceiling; requests and node contention determine how much CPU the container actually receives.

## 2. CPU: Request, Usage, and Limit

CPU is typically expressed in cores or millicores. One CPU corresponds to one core or vCPU as reported by the node; `1000m` equals one CPU, and `500m` equals half a CPU.

Example:

~~~yaml
resources:
  requests:
    cpu: "500m"
  limits:
    cpu: "2"
~~~

The container requests 0.5 CPU for scheduling calculations and is allowed to use up to 2 CPUs under quota. When the node is idle, the container can burst above its request. Under node contention, requests help determine relative CPU share weighting. Upon hitting the limit, the container is throttled until the next quota period.

### 2.1. Reading CPU Usage Against Request

Suppose a container has a 500m CPU request:

| CPU usage | Request | Usage/request | Interpretation |
|---:|---:|---:|---|
| 100m | 500m | 20% | Plenty of headroom relative to request. |
| 250m | 500m | 50% | Using half of the request. |
| 500m | 500m | 100% | Using exactly the requested amount. |
| 800m | 500m | 160% | Using above request; valid if spare CPU exists and below limit. |
| 2 CPU | 500m | 400% | Reached the 2 CPU limit; check throttling and latency. |

The usage/request ratio is helpful for comparing a workload against its declared budget. However, a ratio above 100% is not automatically an error. Check limits, throttling, node contention, and SLOs.

### 2.2. CPU Throttling

When a container hits its CPU limit, the kernel can restrict its CPU execution time via quota enforcement. A container can consume less CPU than total node capacity and still be throttled because it exhausted its own quota within the current period.

Common signs:

- CPU usage hovers near the limit across multiple measurement intervals.
- Ratio of throttled periods or throttled time increases.
- P95/P99 latency rises as traffic grows.
- CPU request is below actual load demand.
- Container runs many worker threads without corresponding throughput gains.

Do not diagnose throttling from a single CPU usage reading. Cross-check throttling metrics, CPU limits, node contention, and latency. If the node is already saturated, raising the limit can worsen contention for other workloads. If the node has spare capacity and the limit is too tight, raising the limit carefully can improve performance.

### 2.3. What Does Having No CPU Limit Mean?

If you declare only a CPU request without a CPU limit, the container has no per-container CPU quota ceiling. It can consume idle CPU on the node, though it remains subject to node contention. This option can suit certain latency-sensitive services, provided total requests are monitored and capped to avoid noisy neighbors.

Having no CPU limit does not mean a container can consume infinite CPU. It remains constrained by node capacity, parent cgroups, higher-level quotas, and other infrastructure policies.

## 3. Memory: Request, Working Set, and Limit

Memory is typically expressed in bytes, Ki, Mi, or Gi. Unlike CPU, allocated memory cannot be time-sliced the same way. A process can hold onto heap, caches, buffers, or page cache for extended periods.

Example:

~~~yaml
resources:
  requests:
    memory: 512Mi
  limits:
    memory: 1Gi
~~~

The scheduler accounts for 512Mi for the container. The container can use more than 512Mi while running, but if memory exceeds 1Gi, the process can be OOMKilled. If the node runs out of memory before the container hits its limit, kubelet can flag `MemoryPressure` and evict Pods.

### 3.1. Which Usage Metric Is Displayed?

Tools may display memory working set, RSS, total usage, or other runtime metrics. Not all measurements represent the same thing.

- **Working set:** estimates memory actively in use and not easily reclaimable; commonly used by Metrics Server and `kubectl top`.
- **RSS:** resident memory held by the process in RAM, often useful when analyzing processes.
- **Heap:** memory region managed by the runtime or application; excludes off-heap memory.
- **Cache/buffers:** memory used by the kernel or application to boost performance, partially reclaimable depending on type.

When comparing usage against a memory limit, confirm which metric the dashboard displays and how the runtime calculates it. Do not compare working set in one dashboard with heap usage in another and conclude there is a memory leak.

### 3.2. OOMKilled and Memory Pressure Differ

**OOMKilled in a container** typically occurs when a container exceeds its memory limit or triggers OOM handling. Container status may report reason `OOMKilled` and exit code `137`. Exit code 137 alone only indicates the process received SIGKILL, which is not enough to prove OOM; verify with the reason, events, and runtime status.

**Node MemoryPressure** occurs when the node lacks available memory. Kubelet may evict Pods to protect the node. Evicted Pods may be recreated by controllers on other nodes if capacity permits. This behavior differs from a single container being OOMKilled inside a Pod.

A container can be OOMKilled while the node still has free memory. Conversely, a node can experience `MemoryPressure` even when no individual container has reached its memory limit.

### 3.3. Memory Requests Affect Eviction

When a node runs short on memory, kubelet considers factors such as whether a Pod exceeds its request, its PriorityClass, and usage relative to request. QoS class is an important part of eviction ordering, though you should never assume a Guaranteed Pod can never be evicted. Node failures, system-level OOM, or other conditions can still affect it.

Ways to protect memory:

- Measure peak working set under representative load.
- Set requests close enough to actual need so the scheduler does not overpack nodes.
- Set limits aligned with node constraints and application resilience.
- Bound concurrency and batch sizes.
- Monitor `OOMKilled`, restart counts, GC pauses, and node `MemoryPressure`.
- Distinguish reclaimable caches from memory leaks or unbounded heap growth.

## 4. Ephemeral Storage and Other Resources

CPU and memory are not the only resources to observe. Containers also use ephemeral filesystems, logs, volumes, devices, and extended resources.

### 4.1. Ephemeral Storage

Ephemeral storage on a node can include the container writable layer, container logs, and `emptyDir` data on the node filesystem. Workloads writing excessive temporary files or logs can fill up the disk and disrupt other Pods.

Requests and limits can be declared:

~~~yaml
resources:
  requests:
    ephemeral-storage: "2Gi"
  limits:
    ephemeral-storage: "5Gi"
~~~

Requests allow the scheduler to account for ephemeral storage against node-advertised capacity; limits allow kubelet to track and act on usage exceeding thresholds according to configuration. Inspect actual filesystems, since how a node stores images, logs, and `emptyDir` depends on kubelet and runtime configuration.

Signs to watch:

- Node `DiskPressure`.
- Rapidly growing container writable layer.
- Abnormally high log volume.
- `emptyDir` consuming large amounts of space.
- Pods evicted due to ephemeral-storage limits or node disk exhaustion.
- Image filesystem or container runtime storage nearing full.

Do not assume PVCs are counted as ephemeral storage. PVCs use separate storage backends and are governed by distinct quotas and storage policies.

### 4.2. Extended Resources and Devices

GPUs, FPGAs, or specialized hardware can be advertised as extended resources. Pods request these resources in requests/limits using the resource name registered by the device plugin.

~~~yaml
resources:
  limits:
    nvidia.com/gpu: 1
~~~

For extended resources, the scheduler requires a node with sufficient matching resources and a healthy device plugin. These resources are typically not overcommitted like CPU. Monitoring usage requires metrics from the device plugin or vendor monitoring stack; `kubectl top` does not display GPU usage by default.

## 5. From Node Capacity to Node Allocatable

Every node advertises Capacity and Allocatable:

- **Capacity:** total resources reported by the node.
- **Allocatable:** resources Kubernetes makes available for Pods after reserving portions for the system and related thresholds per node configuration.

The scheduler typically compares Pod requests against remaining allocatable resources rather than subtracting current usage from Capacity.

~~~mermaid
flowchart TD
    A["Node Capacity"] --> B["Subtract system-reserved / kube-reserved"]
    B --> C["Account for eviction reservation and node config"]
    C --> D["Node Allocatable for Pods"]
    D --> E["Scheduler sums scheduled requests"]
    E --> F{"Enough request capacity for new Pod?"}
    F -->|"Yes"| G["Pod may qualify on resources"]
    F -->|"No"| H["Pod may remain Pending"]
~~~

Reservation names and configurations depend on the environment. Node Allocatable is the figure to use when evaluating scheduling capacity. Actual usage is a separate lens and should be viewed alongside requests.

### 5.1. Allocated Resources Are Not Usage

`kubectl describe node` displays an Allocated resources section showing total Pod requests and limits on the node, often with percentages relative to allocatable. This reflects declared totals used in scheduler accounting, not actual CPU/memory consumption.

To view actual per-node usage, run `kubectl top nodes`. To see which Pods run on which nodes along with their requests/limits, run `kubectl get pods -o wide` and inspect Pod specs or `describe pod`.

| Question | Data source to check |
|---|---|
| How much CPU/memory does the node allocate for Pods? | Node Allocatable |
| How many requests are already placed on the node? | `kubectl describe node` → Allocated resources |
| How much CPU/memory is the node actually using? | `kubectl top nodes` or monitoring time series |
| How much is a Pod consuming? | `kubectl top pods` |
| Which container in the Pod consumes the most? | `kubectl top pods --containers` |
| Is the container throttled or OOMing? | Runtime metrics, container status, and events |

## 6. Observing at Container, Pod, and Node Levels

Each level answers a different question:

- **Container:** identifies which container uses CPU/memory, experiences throttling, or hits OOM.
- **Pod:** shows total usage and scheduled workload status.
- **Node:** evaluates contention, allocatable capacity, pressure, and overall headroom.
- **Namespace:** shows total requests/limits, quotas, and workload counts.
- **Cluster:** evaluates headroom, workload distribution, and node/zone fault tolerance.

A Pod may contain multiple containers, such as an application container and a sidecar proxy. Pod-level usage is aggregated; looking only at the Pod may hide whether the sidecar is consuming CPU or memory. Use per-container views when investigating.

### 6.1. Basic kubectl Commands

~~~bash
# Usage by node
kubectl top nodes

# Usage by Pod in a namespace
kubectl top pods -n production

# Usage per container in Pods
kubectl top pods -n production --containers

# Usage across all namespaces
kubectl top pods -A

# View requests/limits and container status
kubectl describe pod <pod-name> -n production

# View node capacity, allocatable, and allocated resources
kubectl describe node <node-name>

# View Pods, node placement, and status
kubectl get pods -n production -o wide

# Inspect restarted or OOMKilled Pods
kubectl get pods -n production
kubectl get pod <pod-name> -n production -o yaml

# View scheduling, pressure, and eviction events
kubectl get events -A --sort-by=.lastTimestamp
~~~

Metrics Server must be installed and healthy for `kubectl top` to query the Resource Metrics API. If the command reports that the Metrics API is unavailable or metrics are not ready, check Metrics Server and connectivity to kubelet.

### 6.2. kubectl top Is Not a Historical Storage System

`kubectl top` provides current measurements or averages over the short collection window exposed by the Metrics API. It does not replace time-series monitoring. A single snapshot can miss earlier spikes, sustained CPU throttling, or gradual memory growth over hours.

For trend analysis, store metrics over time—such as with Prometheus and dashboards. Maintain sufficient retention to compare peak hours, before/after rollouts, and batch windows.

## 7. Metrics Pipeline and Data Sources

Resource metrics in Kubernetes are typically collected from kubelet and exposed via the Metrics API. Metrics Server is the common component implementing this API for short-term CPU/memory usage.

A monitoring system like Prometheus can scrape metrics from kubelet, cAdvisor, applications, exporters, and kube-state-metrics to store time series. Each source answers a different question:

| Source | Data type | Used for |
|---|---|---|
| Metrics Server | Near-real-time CPU/memory usage | `kubectl top` and HPA resource metrics |
| kubelet/cAdvisor | Container and node metrics depending on config | CPU, memory, filesystem, network, and runtime behavior |
| kube-state-metrics | Kubernetes object states | Declared requests/limits, replicas, Pod conditions, quotas |
| Prometheus | Scraped and stored time series | Trends, alerts, percentiles, and correlation |
| Application exporter | Application metrics | RPS, concurrency, queues, latency, and business signals |
| Cloud/node monitoring | Infrastructure and devices | Host CPU, disk I/O, network, GPU, and storage backends |

Metrics Server does not automatically supply all application metrics. HPA using custom or external metrics requires corresponding APIs and adapters. Prometheus also does not automatically turn every metric into an HPA input without an adapter or integration.

### 7.1. Usage Metrics and Declared Metrics Must Match Properly

A dashboard may pull CPU usage from the container runtime while pulling requests/limits from kube-state-metrics. Join accurately on `namespace`, `pod`, `container`, and `resource` labels. When a Pod is recreated, its Pod name changes; dashboards must handle labels and timestamps carefully so old Pod usage is not divided by new Pod requests.

When computing usage/request ratios, avoid:

- Dividing by zero or missing requests.
- Summing sidecars unintentionally outside the analysis target.
- Mixing different namespaces or workloads.
- Comparing metrics with mismatched units.
- Using long averages that mask short spikes.
- Joining data with misaligned timestamps.

### 7.2. Illustrative PromQL Examples

Metric and label names depend on exporter versions, cgroups, and monitoring setup. The example below assumes Prometheus collects container CPU usage and kube-state-metrics resource requests:

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{container!="",container!="POD"}[5m])
)
/
sum by (namespace, pod) (
  kube_pod_container_resource_requests{resource="cpu",unit="core"}
)
~~~

This expression estimates CPU usage in cores divided by total CPU requests per Pod. Filter for the relevant containers, namespaces, and workloads; handle Pods without requests to avoid undefined results.

To track memory working set relative to limit, you can use `container_memory_working_set_bytes` and `kube_pod_container_resource_limits` with resource `memory`. Verify metric units before dividing and aggregate at the same container or Pod level.

CPU throttling can be tracked via corresponding cgroup/exporter metrics. Metric names differ between cgroup v1, cgroup v2, and exporter versions; do not copy queries from another environment without confirming the metric exists.

## 8. QoS Classes and How Kubernetes Handles Node Resource Shortage

Kubernetes assigns each Pod to one of three QoS classes based on its containers' CPU/memory requests and limits:

| QoS class | General condition | Characteristics |
|---|---|---|
| Guaranteed | Every container has CPU and memory requests/limits, and request equals limit for each respective resource. | Clear declared guarantees; generally prioritized higher in certain eviction scenarios. |
| Burstable | Neither Guaranteed nor BestEffort; at least one request or limit is set. | Fits workloads with a baseline and occasional burst needs. |
| BestEffort | No container declares any CPU or memory request or limit. | No CPU/memory requests or limits; first to be impacted under node resource scarcity. |

QoS class does not replace PriorityClass. QoS derives from Pod resource settings; PriorityClass governs scheduling priority and preemption. Both influence behavior under cluster pressure, but address different goals.

### 8.1. Guaranteed Does Not Mean Un-evictable

A Guaranteed Pod has explicit requests/limits and receives stronger protection than other Pods during certain node pressure scenarios. However, it can still be affected by node failures, system-level OOM, capacity limits, system-threshold evictions, or administrative actions.

Putting every workload into Guaranteed by setting request equal to limit eliminates CPU overcommit and inflates total requests counted by the scheduler. That can reduce Pod density and leave more Pods Pending. Choose QoS based on workload characteristics and operational goals.

### 8.2. Burstable Requires Baseline-Accurate Requests

Burstable usually fits services with a steady baseline consumption that occasionally bursts. Requests should be high enough so the scheduler does not overcrowd nodes; limits should be wide enough to accommodate legitimate peaks.

If requests are too low, Pods may be placed on overcrowded nodes and suffer contention. If limits are too low, CPU throttling or OOM may occur before the node actually runs out of resources.

## 9. How Does HPA Use Requests and Usage?

With a CPU resource metric and a Utilization target, HPA compares average Pod CPU usage against the CPU request. For example, a 500m request with 350m average usage equals 70% utilization. If the target is 60%, HPA may propose scaling up replicas.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 2
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
~~~

HPA requires a functioning Resource Metrics API and proper CPU requests to calculate utilization. If a container lacks a CPU request, HPA may be unable to compute utilization for that Pod. With multiple metrics, HPA computes recommendations for each metric and typically selects the largest replica recommendation among valid metrics.

HPA adjusts Pod replica counts; it does not directly increase CPU requests or node capacity. If new Pods stay Pending due to a lack of nodes, node autoscaling or additional capacity is needed. If the bottleneck is the database, adding API replicas may overload the database further.

## 10. VPA and Adjusting Requests/Limits

Vertical Pod Autoscaler (VPA) analyzes historical usage and can recommend CPU/memory requests/limits or update resources depending on its configured mode. VPA is useful when individual Pod sizing is off, though you must understand that updates may restart or replace Pods depending on the mode and version.

Common modes include:

- `Off`: generates recommendations only, without automatically updating Pods.
- `Initial`: applies recommendations when Pods are created.
- `Recreate`: updates by replacing Pods when needed.
- `InPlaceOrRecreate`: uses in-place updates if supported by the cluster, otherwise replaces Pods; verify version and feature support.

Do not let HPA CPU utilization and VPA modify CPU requests simultaneously without coordination. Because CPU request is the denominator in HPA utilization, increasing the request lowers the utilization percentage even if usage is unchanged; decreasing the request raises the percentage. Select compatible metrics and VPA modes.

VPA recommendations do not replace load testing or capacity planning. If high usage stems from a memory leak or abnormal request bursts, recommendations may keep raising requests without addressing the underlying issue.

## 11. Reading Usage/Request/Limit Patterns

Common ratios and states:

| Pattern | Possible interpretation | What to check |
|---|---|---|
| Usage well below request over long periods | Request may be over-provisioned or workload holds large headroom. | Peak traffic, startup, batch windows, node failure, and HPA behavior. |
| CPU usage above request but below limit | Workload is bursting; normal if no throttling and SLOs are healthy. | Node contention, throttling, latency, and request sizing. |
| CPU usage hitting limit, throttling rising | CPU limit may be too low or workload is saturated. | Limit, node CPU, throughput, and latency. |
| Memory usage close to limit | Risk of OOM on spikes or traffic increase. | Working set, heap, cache, GC, concurrency, and memory leaks. |
| Memory usage above request but below limit | Request may be lower than actual need. | Node memory headroom and eviction risk. |
| High node usage but low allocated requests | Workloads bursting above requests or node system processes consuming heavily. | `kubectl top`, system reserved, DaemonSets, and host metrics. |
| High allocated requests but low usage | Scheduler sees the node as nearly full even though workloads sit mostly idle. | Request sizing and peak workload timing. |
| Pod Pending despite low node usage | May lack allocatable space for requests or hit taint/affinity/topology constraints. | Events, Node Allocatable, and scheduler constraints. |
| Pod OOMKilled while node has free memory | Container exceeded its own memory limit. | Container limit, peak memory, and `lastState`. |

Do not tune requests or limits based on a single metric snapshot. Review trends, peaks, and post-change behavior.

## 12. Capacity Planning at Node and Cluster Levels

Capacity planning must combine requests, usage, limits, allocatable resources, and headroom. Summing only current usage risks underestimating needs during traffic bursts or node failures. Summing only requests risks overly pessimistic projections when requests are inflated.

A workflow:

1. Sum Node Allocatable CPU/memory across the node pool.
2. Identify requests of DaemonSets and platform Pods running on nodes; include them in total Pod requests.
3. Compare total requests of all Pods against Allocatable; do not double-subtract kube/system-reserved already excluded from Allocatable.
4. Inspect usage by hour, day, and peak periods.
5. Account for headroom needed by HPA `maxReplicas`, rollout `maxSurge`, and background workloads.
6. Simulate node or zone loss.
7. Verify Pods can reschedule under topology, taint, affinity, and storage constraints.
8. Set alerts when requests or usage approach thresholds.

Suppose a cluster has three nodes, each with 8 allocatable CPUs, totaling 24 CPUs. If placed requests total 18 CPUs, remaining capacity by scheduler accounting is 6 CPUs. However, this does not mean actual spare CPU usage is 6 CPUs; workloads could be consuming 10 CPUs or 22 CPUs depending on bursts. Examine both usage metrics and requests.

### 12.1. Headroom and Failure Domains

If a cluster must survive losing a node, remaining capacity after node loss must allow critical workloads to reschedule. Calculations must factor in DaemonSets, Pod anti-affinity, topology spread, PVC zone affinity, GPUs, and namespace quotas.

A cluster with plenty of spare aggregate CPU might still fail to schedule a Pod if that spare CPU sits on nodes incompatible with affinity rules or if the Pod needs a GPU available only on another node.

### 12.2. Limits Cannot Replace Headroom

Total limits can exceed allocatable capacity because CPU overcommit or memory overcommit is accepted in certain models. However, if multiple containers hit their limits concurrently, the node can still become overloaded. Headroom must be grounded in usage profiles and peak scenarios, not total limits alone.

With memory, overcommit carries higher risk than CPU because memory shortages can lead to OOM or evictions. Exercise caution when total memory requests and limits exceed node capabilities.

## 13. ResourceQuota and LimitRange in Resource Observability

ResourceQuota caps total requests/limits, storage, and object counts within a namespace. LimitRange sets default requests/limits and min/max bounds for containers, Pods, or PVCs.

Neither mechanism shows actual usage. To evaluate a namespace, combine:

- `ResourceQuota` status `hard`/`used` to understand admission budgets.
- `LimitRange` to understand defaults and bounds applied to new workloads.
- Metrics to observe actual usage.
- Node Allocatable and scheduler events to assess Pod placement capacity.
- HPA/VPA to see how controllers scale workloads.

Example checks:

~~~bash
kubectl get resourcequota -n production
kubectl describe resourcequota -n production
kubectl get limitrange -n production
kubectl describe limitrange -n production
~~~

Remaining quota in a namespace does not guarantee remaining node capacity. Conversely, a namespace can exhaust its quota while the cluster still has plenty of physical resources. Separating admission budget from scheduling capacity clarifies where to intervene.

## 14. Diagnosing Common Scenarios

### 14.1. Pod Pending Despite Low Node CPU Usage

Possible causes:

- Total requests already occupy most of Node Allocatable.
- Pod requires nodes with specific labels, zones, or GPUs.
- Node has taints the Pod does not tolerate.
- Pod anti-affinity or topology spread finds no valid domain.
- PVC is zone-bound or storage has not provisioned yet.
- ResourceQuota or LimitRange blocks object creation or updates.

Checks:

~~~bash
kubectl describe pod <pod-name> -n production
kubectl describe node <node-name>
kubectl get nodes -o wide
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Read the `FailedScheduling` event to see whether requests are exhausted or a policy blocks placement. `kubectl top node` only shows usage; it does not replace Node Allocatable or allocated requests.

### 14.2. Low CPU Usage but High Latency

The workload may be waiting on a database, storage, network, or connection pool. Low CPU does not prove useful processing capacity remains.

Checks:

- Request concurrency and queues.
- Database pool wait time, query latency, and lock waits.
- Network retransmits, DNS, and upstream latency.
- Thread pool, event loop, or worker saturation.
- CPU throttling if the container has a tight quota.
- Pod readiness and endpoint distribution.

Adding replicas only helps if requests can be distributed and downstream dependencies have spare capacity.

### 14.3. High CPU Usage and Rising Throttling

Compare CPU limits with usage, node CPU contention, and request latency. If the container hits its limit while the node still has spare capacity, test raising the limit after evaluating impact on neighboring workloads. If the node is saturated, add capacity or reduce load/concurrency.

### 14.4. Container OOMKilled

Checks:

~~~bash
kubectl describe pod <pod-name> -n production
kubectl get pod <pod-name> -n production -o json
kubectl logs <pod-name> -n production -c <container-name> --previous
~~~

Inspect `lastState`, `reason`, `exitCode`, `restartCount`, and events. Correlate memory working set prior to restart, memory limit, heap/GC behavior, and input sizes. If the Pod has already been replaced, previous logs may be gone; rely on log aggregation and historical monitoring.

### 14.5. Node MemoryPressure or DiskPressure

Inspect node conditions, eviction events, container usage, and filesystems. If multiple Pods are impacted together, find workloads consuming abnormal memory/ephemeral storage or low-capacity nodes. Do not simply raise Pod limits; that can worsen node pressure.

## 15. Example: Reading Resource Metrics for an API

Suppose a Deployment has three replicas. Each container requests 500m CPU and 512Mi memory, with limits of 1 CPU and 1Gi memory. Metrics show:

| Replica | CPU usage | CPU/request | CPU throttling | Memory working set | Memory/limit |
|---|---:|---:|---:|---:|---:|
| api-1 | 300m | 60% | 0.5% | 620Mi | 61% |
| api-2 | 700m | 140% | 12% | 850Mi | 83% |
| api-3 | 450m | 90% | 1% | 700Mi | 68% |

Interpretation:

- `api-1` has CPU and memory headroom.
- `api-2` exceeds its CPU request and exhibits high throttling; check whether traffic is skewed toward this replica or if the 1 CPU limit is too tight.
- `api-3` uses CPU near its request without significant throttling.
- Memory across all Pods exceeds the 512Mi request while staying under the 1Gi limit; requests may need adjustment if this is steady under normal load.

Do not immediately scale up replicas just because `api-2` is high. First verify load balancing, request distribution, and CPU throttling. If all three replicas rise together alongside latency, HPA or scaling out may be appropriate. If only one replica is high, investigate connection reuse, sticky sessions, or traffic distribution.

## 16. Resource Monitoring and Optimization Checklist

- [ ] Collect requests/limits per container, Pod, and namespace.
- [ ] Track CPU/memory usage over time and per container.
- [ ] Monitor CPU throttling, `OOMKilled`, restart counts, and evictions.
- [ ] Monitor ephemeral storage, `DiskPressure`, and filesystem usage.
- [ ] Compare requests against usage during normal and peak hours.
- [ ] Compare usage against limits to spot ceiling-bound workloads.
- [ ] Read Node Allocatable and allocated requests separately from node usage.
- [ ] Diagnose Pending Pods using scheduler events and topology constraints.
- [ ] Verify Metrics Server, Prometheus, and adapters provide fresh data.
- [ ] Check that HPA CPU targets rely on sensible requests.
- [ ] Coordinate VPA and HPA to prevent request changes from skewing utilization.
- [ ] Budget headroom for HPA `maxReplicas`, rollout `maxSurge`, and node failures.
- [ ] Inspect ResourceQuota/LimitRange and distinguish quota from capacity.
- [ ] Set alerts before memory, storage, or quotas hit their caps.
- [ ] Validate request/limit adjustments with load testing.

## 17. Common Misconceptions

- **Request is mandatory actual usage:** request is declared demand for scheduling and accounting, not real-time consumption.
- **Request is a hard limit:** containers can use CPU/memory above requests subject to runtime mechanics and other limits.
- **Limit is reserved capacity:** limit is a runtime ceiling, not a guarantee that the container always receives that much CPU.
- **Low CPU usage means no bottleneck:** the application may be blocked waiting on I/O, databases, or connections.
- **CPU usage equal to request is an error:** usage matching request simply means the requested amount is utilized, not necessarily throttled at limit.
- **Exceeding memory request kills the container:** containers are OOMKilled by limits or node/system OOM; request is not a memory cap.
- **`kubectl top` shows history:** `kubectl top` provides near-real-time snapshots; time-series monitoring is required for trends.
- **Allocated resources equals usage:** allocated resources in `describe node` reflect declared requests/limits, not active CPU/memory consumption.
- **Low node CPU usage guarantees Pods will schedule:** the scheduler evaluates requests, allocatable capacity, and placement constraints.
- **Guaranteed Pods cannot be evicted:** QoS influences eviction order but does not shield against all node failures.
- **Sum of limits below capacity is enough:** you must account for requests, peak usage, overcommit, node failures, and system workloads.
- **HPA creates more nodes:** HPA adjusts replicas; node autoscaling is a separate mechanism.

## 18. Self-Check Questions

1. What three different operational questions do requests, usage, and limits answer?
2. Why can a container consume CPU above its request without failing?
3. Through what mechanism does a CPU limit cause throttling?
4. Why can low CPU usage accompany high latency?
5. How does memory working set differ from heap and RSS?
6. Distinguish container `OOMKilled` from node `MemoryPressure` and eviction.
7. How do Node Capacity and Node Allocatable differ?
8. Why are Allocated resources in `kubectl describe node` not actual usage?
9. How do Metrics Server and Prometheus serve two different observability needs?
10. How does HPA CPU utilization use requests to compute its ratio?
11. When should you monitor ephemeral storage and `DiskPressure`?
12. Why can a Pod remain Pending even when namespace quota is available?
13. Under what conditions are Guaranteed, Burstable, and BestEffort QoS classes assigned?
14. How do you size requests/limits from peak usage while preserving headroom for node failures?

Effective resource tracking requires reading requests, usage, and limits together. Requests inform the scheduler and HPA of declared demand; usage shows actual workload consumption; limits define runtime ceilings and throttling or OOM risks. Combining container, Pod, node, QoS, quota, and capacity measurements over time allows operations teams to distinguish resource shortages from misconfigured requests/limits, forecast scaling headroom, and keep clusters stable under changing load.
