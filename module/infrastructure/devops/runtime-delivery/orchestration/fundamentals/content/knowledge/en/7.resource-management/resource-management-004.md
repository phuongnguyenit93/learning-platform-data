# Recognizing CPU Throttling and Out-of-Memory Process Termination

In the `DEVOPS_ORCHESTRATION_FUNDAMENTALS` module, resource management helps workloads run reliably within node and cluster boundaries. Two common phenomena are CPU throttling, which slows applications down even while the container remains alive, and OOM kill, which causes the operating system to terminate a process when a memory limit is exceeded. Both involve container resources, but their mechanisms and diagnostic indicators differ.

CPU requests and limits affect scheduling and how much CPU a container can consume. Memory requests help the scheduler choose a node and affect how kubelet evaluates Pods when a node runs low on memory; memory limits cap a container's memory usage. When diagnosing issues, distinguish CPU restricted by cgroups, memory exceeding a container limit, and a node running out of memory machine-wide.

## 1. Requests and Limits Serve Different Roles

Kubernetes lets you declare `requests` and `limits` per container:

- **Request** is the amount of resources used for Pod scheduling. The scheduler sums Pod requests to evaluate whether a node has sufficient capacity. On Linux, CPU requests are also used to set relative CPU weights under contention.
- **Limit** is the maximum usage enforced at the execution layer. CPU limits are enforced via cgroup quota/throttling mechanisms; memory limits are enforced via cgroup memory limits and can lead to OOM kills.

For example, an API container needs at least around half a CPU and 512 MiB of memory to operate stably, while being capped at one CPU and 1 GiB of memory:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/inventory-api:1.8.0
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

In this example, `500m` is half a logical CPU; `1` is one logical CPU. The scheduler uses requests to decide whether the Pod can be placed on a node. A container can use more CPU than its request when capacity remains and the limit permits. Conversely, during CPU contention, requests influence the relative weights among containers.

If no CPU limit is declared, the container is not restricted by a container-level CPU quota under that configuration, though it still shares physical CPU with other workloads and remains constrained by node capacity. If no memory limit is declared, the container has no explicit cgroup cap from the PodSpec, though it can still be affected by node limits or other management mechanisms. Omitting limits does not mean resources are infinite.

## 2. What Is CPU Throttling?

CPU throttling happens when a container exhausts the CPU quota allocated to it within a control period. On Linux, kubelet and the container runtime configure cgroups to limit how much CPU time a process group may run during an interval. When the container consumes its entire quota before the next period begins, processes inside the cgroup are paused from running on CPU until the quota is replenished.

For example, a container has a limit of one logical CPU. Within a measurement interval, it can use at most roughly one CPU-second per second of wall-clock time, even if the application has multiple threads ready to run. If the application spawns multiple threads and attempts to use two CPUs concurrently, it can burn through the entire interval's quota very quickly and then be throttled for the remainder of the period.

```mermaid
flowchart TD
    A[Application has threads needing CPU] --> B[Cgroup checks CPU quota]
    B --> C{Quota left in period?}
    C -->|Yes| D[Processes run on CPU]
    C -->|No| E[Processes are throttled]
    D --> F[Continue consuming quota]
    F --> B
    E --> G[Wait for new period to replenish quota]
    G --> B
```

CPU throttling typically increases latency and reduces throughput. The application may still report `Running`, experience no restarts, and have no OOM events. An endpoint may respond slowly, and readiness or liveness probes may time out if timeouts are too short relative to throttling severity, indirectly triggering restarts.

A CPU request is not a CPU ceiling. If a container has a `500m` request and a limit of `2`, it can use more than half a CPU when the node has available resources, up to the limit. If only a request is declared without a limit, the container can use spare CPU; under contention, its CPU share weight is based on its request relative to other containers.

## 3. Recognizing CPU Throttling

Common indicators when a container is throttled:

- CPU usage consistently approaches the CPU limit.
- Throughput drops or p95/p99 latency climbs as concurrent load rises.
- The number of throttled CPU periods or total throttling time increases.
- The container does not necessarily restart and may not show an error state in `kubectl get pods`.
- Increasing the CPU limit in a controlled test reduces throttling and improves latency.

`kubectl top` displays average CPU usage over a measurement window, but does not directly tell you how long a container was throttled. In environments with Prometheus/cAdvisor, you can monitor metrics such as `container_cpu_cfs_throttled_periods_total`, `container_cpu_cfs_periods_total`, and `container_cpu_cfs_throttled_seconds_total`. Metric names and availability depend on cgroup version, kubelet, cAdvisor, and collection setup.

Example query for the ratio of throttled periods in Prometheus:

```promql
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total[5m])
)
/
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_periods_total[5m])
)
```

A persistently high ratio is a signal to investigate, but must be evaluated alongside latency, throughput, CPU usage, and the limit. Occasional throttling is not necessarily a bug; the application may be using its quota efficiently and still meeting SLOs.

## 4. How Should CPU Requests and Limits Be Chosen?

CPU requests should reflect the baseline demand an application needs to achieve target performance under expected load. If the request is too low, the scheduler may pack too many workloads onto a node; during CPU contention, the container has a low weight and may slow down. If the request is too high, the cluster may refuse to place Pods even when actual CPU is idle.

CPU limits should be chosen based on load behavior and throttling tolerance. A limit that is too low can choke the application during brief bursts. Omitting limits can let workloads use idle CPU, but requires controlling total capacity, namespace quotas, and impact on neighboring workloads.

| Configuration | Common Outcome |
|---|---|
| Low request, low limit | Pod schedules easily but may get throttled early; contention weight is also low. |
| Reasonable request, higher limit | Baseline capacity for scheduling plus burst headroom, within cluster boundaries. |
| High request, high limit | Pod may be hard to schedule even when actual usage is not high. |
| Request set, no limit | Scheduler still accounts for request; container can use spare CPU with no per-container CPU quota. |
| No request, limit set | Kubernetes may default request to limit unless another admission policy applies; inspect actual PodSpec after admission. |

Do not raise a limit solely because you observed high CPU usage once. Check throttling, thread count, latency, node CPU, co-located workloads, and application efficiency. If code has an expensive CPU loop or inefficient algorithm, raising the limit only masks the root cause.

## 5. Memory Requests and Memory Limits

Memory requests participate in scheduling decisions. The scheduler must ensure total memory requests fit the node's allocatable memory. Memory requests are also an important signal when kubelet selects Pods during node memory scarcity.

Memory limits cap the memory a container can use via cgroups. Memory can include heap, stacks, native allocations, caches, and other memory regions belonging to the process group. An application can exceed its memory request and continue running as long as it has not exceeded its limit and the node can accommodate it.

If a container hits its memory limit, the kernel may trigger cgroup OOM handling and terminate one or more processes in the container. If the main process is terminated, the container stops and kubelet records a termination status such as `OOMKilled`. For a Pod managed by a Deployment, kubelet may restart the container according to its restart policy; the Pod can still exist and return to `Running` after the container restarts.

Therefore, distinguish:

- **Exceeding request:** does not automatically kill the container. The Pod can keep running, though it may be ranked as more susceptible to eviction under node pressure.
- **Exceeding memory limit:** can trigger a cgroup OOM kill and terminate the container.
- **Node running out of memory:** kubelet may perform node-pressure eviction to protect the node, even if a container has not hit its individual memory limit.

## 6. Container OOMKilled vs. Node-Pressure Eviction

Both phenomena can look similar because they stop workloads, but their causes differ.

| Phenomenon | Scope of Memory Shortage | Primary Component | Common Indicators |
|---|---|---|---|
| Container OOM kill | Container exceeds its cgroup memory limit | Kernel OOM handling inside cgroup | Container `Last State: Terminated`, `Reason: OOMKilled`; container may restart. |
| Node-pressure eviction | Node lacks available memory relative to eviction threshold | Kubelet | Pod has `Failed`/`Evicted` state; message or Events cite node memory pressure. |
| Process exits itself on allocation failure | May be application or library logic | Application/runtime | Exit code and logs vary by application; not necessarily `OOMKilled`. |

A container-level OOM kill typically occurs when an individual container exceeds its own memory limit. Node-pressure eviction occurs when kubelet detects the node has crossed a memory-pressure threshold and needs to reclaim resources. During eviction, kubelet selects Pods based on multiple factors such as whether usage exceeds requests, priority, and usage relative to requests. QoS class correlates with how Pods are protected, but you should not look at the QoS label alone to predict the exact Pod evicted.

Node-pressure eviction is an involuntary disruption and is not blocked by a PodDisruptionBudget. If a Pod is evicted, its controller may create a replacement Pod, which still needs to be scheduled onto a node with sufficient capacity.

## 7. QoS Class and Vulnerability Under Node Memory Scarcity

Kubernetes assigns a QoS class to a Pod based on container requests and limits:

- **Guaranteed:** every container has CPU and memory requests and limits declared, request equals limit for each respective resource, and all values are valid and non-zero.
- **Burstable:** the Pod has at least one request or limit but does not satisfy Guaranteed criteria.
- **BestEffort:** no container declares any CPU or memory request/limit.

Example Guaranteed configuration for a container:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: latency-sensitive
spec:
  containers:
    - name: app
      image: ghcr.io/example/latency-sensitive:1.0.0
      resources:
        requests:
          cpu: "1"
          memory: 1Gi
        limits:
          cpu: "1"
          memory: 1Gi
```

In node-pressure eviction, kubelet prioritizes protecting workloads according to its eviction algorithm; Pods using more than their requests generally carry higher risk. Pod priority and usage relative to requests also factor into ranking. QoS class helps explain part of how Pods are categorized, but `Guaranteed` is not a promise that a Pod will never be terminated, and `BestEffort` does not mean a Pod is always deleted first in every situation.

For container OOM kills, QoS class does not prevent the kernel from enforcing the container's own memory limit. A `Guaranteed` Pod can still be `OOMKilled` if the application exceeds the declared memory limit where request equals limit.

## 8. Example: CPU Throttling and OOM Kill in the Same Workload

An API container has the configuration:

```yaml
resources:
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    cpu: 500m
    memory: 512Mi
```

When load rises, the application needs 1 CPU to serve requests but has a 500m limit. The cgroup throttles processes once the quota is exhausted; latency increases, yet the container may remain `Running`. If the application continues growing its heap and native memory to 600 MiB, exceeding the 512 MiB limit, the kernel may OOM-kill the process inside the container. At that point, container status may show `OOMKilled` and kubelet restarts the container per policy.

If the entire node simultaneously runs low on memory because several different Pods increase usage together, kubelet may perform a node-pressure eviction on a Pod. This is a node-level event, not just a container exceeding its individual limit. After eviction, a Pod managed by a Deployment may be recreated on another node if the scheduler finds capacity.

## 9. Reading Status and Events to Identify Root Cause

Do not conclude the cause solely from an exit code. Exit code 137 typically corresponds to a process receiving `SIGKILL`, which can result from the OOM killer or from a process being forcibly stopped for another reason. Combine `Reason`, `Last State`, Events, logs, and node status.

```bash
# View Pods, restart counts, and nodes
kubectl get pods -A -o wide

# View detailed status, reasons, and Pod Events
kubectl describe pod <pod-name>

# View logs from the current run
kubectl logs <pod-name> -c <container-name>

# View logs from the previous run after a container restart
kubectl logs <pod-name> -c <container-name> --previous

# View current resource usage if Metrics Server is active
kubectl top pod <pod-name> --containers
kubectl top node <node-name>

# Check node status and pressure conditions
kubectl describe node <node-name>

# View recent events in the namespace
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

When inspecting `kubectl describe pod`, pay attention to `State`, `Last State`, `Reason`, `Exit Code`, `Restart Count`, and Events. `Reason: OOMKilled` in Last State is a strong indicator of a container OOM kill. If the Pod shows `Status: Failed` and an `Evicted` message, inspect node conditions such as `MemoryPressure`, the eviction message, and other Pods on the node.

## 10. Observing CPU Throttling and Memory via Metrics

Metrics Server supplies CPU and memory usage for `kubectl top`, which is helpful for observing near-current usage. However, `kubectl top` does not show full history, latency percentiles, or CPU throttled time. For environments requiring deep diagnostics, you need a metrics system and dashboards tracking containers, nodes, and applications.

Common metrics in Prometheus/cAdvisor, depending on version and configuration:

| Metric | Meaning |
|---|---|
| `container_cpu_usage_seconds_total` | Total CPU time used by the container; use `rate()` to compute consumption rate. |
| `container_cpu_cfs_throttled_periods_total` | Number of CFS periods with throttling. |
| `container_cpu_cfs_periods_total` | Total observed CFS periods. |
| `container_cpu_cfs_throttled_seconds_total` | Total time the container was throttled. |
| `container_memory_working_set_bytes` | Estimated memory working set of the container. |
| `container_memory_rss` | Resident set size as collected by cAdvisor. |
| `kube_pod_container_resource_limits` | Container resource limits if kube-state-metrics is configured. |
| `kube_pod_container_resource_requests` | Container resource requests if kube-state-metrics is configured. |

To diagnose CPU throttling, compare the throttled period ratio against CPU usage, limits, and latency. To spot OOM risk, track memory working set against limits, memory growth rate, restart counts, and OOMKilled events. To detect node pressure, observe `MemoryPressure`, available memory, eviction events, and aggregate node usage.

Memory working set does not always equal the exact amount of memory the kernel counts against the cgroup limit. Caches, reclaimable memory, and metric collection methods affect the figure. Thus, metrics reveal trends; cgroup state, Events, and logs are still essential when investigating a specific OOM incident.

## 11. CPU Throttling Diagnostic Workflow

When an application is slow while the container keeps running, inspect in sequence:

1. Identify when latency or throughput began degrading and which workload/Pod is involved.
2. Read the effective CPU request and limit after admission with `kubectl get pod -o yaml`.
3. Compare CPU usage against the limit over the same timeframe; inspect throttled periods and throttled seconds if metrics are available.
4. Check CPU pressure and contention on the node, including other workloads with large requests or bursts.
5. Examine thread count, concurrency, garbage collection, and application profiling to determine actual CPU needed.
6. Test adjusting requests/limits in a controlled environment, then re-measure latency, throughput, and node usage.

If throttling is high even though average CPU usage does not reach the limit, inspect metrics over shorter windows and per container. A multi-threaded application can exhaust its quota early in each period and get throttled, while a longer-interval average chart obscures those usage spikes.

## 12. OOMKilled and Node Memory Pressure Diagnostic Workflow

When a container restarts abnormally or a Pod is Evicted, separate a local cgroup failure from node-wide memory pressure:

1. Check `Last State` and `Reason`. `OOMKilled` usually points to a container OOM kill; `Evicted` indicates kubelet evicted the Pod.
2. Inspect `kubectl logs --previous` for clues of heap growth, caches, buffers, or traffic spikes before the container stopped.
3. Compare memory usage against requests and limits; examine trends over time rather than reading a single sample after restart.
4. If the Pod was Evicted, check the node's `MemoryPressure` condition, available memory, Events, and other Pods on the node.
5. Determine whether memory grew due to heap, native allocations, a memory leak, unbounded caches, increased load, or a sidecar.
6. Choose the remediation: fix leaks, bound caches/concurrency, tune requests/limits, increase node capacity, or redistribute workloads.
7. After changes, verify restart rates, OOM events, memory headroom, and performance under representative load.

Raising memory limits without considering node capacity can turn a local OOM into node pressure. If all replicas share memory limits much higher than real capacity, a simultaneous traffic surge can cause kubelet to evict multiple Pods or destabilize the node.

## 13. Designing Requests and Limits Around Application Behavior

To choose suitable settings, use actual load measurements:

- CPU requests should reflect the baseline CPU needed for target performance and be validated with multiple Pods co-located on a node.
- CPU limits should allow necessary bursts while protecting neighboring workloads; monitor throttling rather than looking only at average usage.
- Memory requests should be based on steady memory demand and enable sound workload distribution by the scheduler.
- Memory limits need headroom for peaks, native memory, caches, and load variance; avoid setting them right against normal working set.
- Bound caches and concurrency at the application layer so memory does not grow unbounded with request count.
- Evaluate sidecars and init containers too, since they also consume resources and affect Pod resource accounting.

Requests set too low can cause the scheduler to pack too many Pods onto a node and increase eviction risk under memory scarcity. Requests set too high can reduce cluster utilization. Limits set too low cause throttling or OOMs; limits set too high can allow one workload to consume most of a node's resources during load spikes. Good configurations balance performance, resilience, and cluster utilization.

## 14. Key Takeaways

- CPU requests influence scheduling and relative contention weights; CPU limits create quotas that can trigger throttling.
- CPU throttling slows processes down but does not by itself mean a container was OOM-killed or restarted.
- Memory requests support scheduling and serve as an important signal when kubelet ranks Pods during node-pressure eviction.
- Memory limits are enforced at the cgroup level; exceeding the limit can trigger an OOM kill with the container reported as `OOMKilled`.
- Node-pressure eviction by kubelet occurs when a node runs low on available resources; it differs from cgroup OOM kills and is not blocked by a PDB.
- QoS class is determined from requests/limits; it classifies Pods but does not guarantee a `Guaranteed` Pod will never suffer OOM or eviction.
- Exit code 137 only signals the process received SIGKILL; verify `Reason`, Events, logs, and node status.
- `kubectl top` shows near-current usage but does not replace throttling metrics, memory history, and application logs.
- Raising limits must go hand in hand with capacity planning, peak measurement, and checking impact on neighboring workloads on the node.

When you can distinguish CPU throttling, container OOM kills, and node-pressure eviction, you can pinpoint the exact layer causing an incident, choose appropriate requests/limits, and maintain workload performance without destabilizing nodes.
