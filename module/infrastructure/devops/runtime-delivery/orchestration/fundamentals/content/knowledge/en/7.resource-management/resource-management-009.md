# Adjusting Resource Allocations Based on Metrics Rather Than Estimates Alone

## 1. Why Measure Before Tuning Resources?

Declaring CPU, memory, and ephemeral storage is an operational decision that directly impacts scheduling, latency, load resilience, and infrastructure cost. If requests are too high, the scheduler may fail to find suitable nodes even when the workload's actual usage is normally low. If requests are too low, the cluster may pack too many Pods onto the same node and trigger contention when load rises. Limits set too tightly can cause CPU throttling, OOM kills, or eviction; limits set too loosely can weaken shared-resource protection.

Initial estimates are necessary before data exists, but configurations should be calibrated using real observations. An API might consume very little CPU when idle yet spike sharply when processing complex requests. A worker might hold steady memory most of the time yet spike during large batch runs. A container might show low average CPU yet frequently experience throttling over short intervals.

Resource tuning is therefore an iterative cycle: define service objectives, measure representative load, analyze usage distributions and throttling/limit signals, propose configuration changes, roll them out with controls, and re-measure. The goal is finding resource levels that satisfy service quality and resilience while using cluster capacity sensibly.

## 2. Start from Service Requirements and Workload Characteristics

Before looking at dashboards, define what the workload must achieve. Without targets, an isolated CPU or memory number cannot tell you whether a configuration is good or bad.

Questions to answer:

1. Does the workload serve interactive requests, process queues, run batches, or execute periodic tasks?
2. What is the expected throughput in requests per second, messages per minute, or records per batch?
3. What is the target latency? Are there SLOs or error thresholds to preserve?
4. Does load vary by hour, day, seasonality, or events? Are there short, sharp traffic spikes?
5. When load increases, does the application scale out replicas, increase concurrency, or process larger individual tasks?
6. Do temporary data, caches, logs, and intermediate files grow with throughput or with runtime duration?
7. Can the workload slow down or queue when resources are constrained, or must it respond immediately?

For example, an API serving interactive requests typically prioritizes p95/p99 latency and error rate. A queue worker may prioritize throughput, message wait time, and queue depth. A batch job must finish within a time window while avoiding starving other services on the node. The exact same CPU usage figure can mean very different things across these workload types.

## 3. Collecting Metrics Properly

### 3.1. Required Observability Layers

Do not rely on a single `kubectl top` command or a point-in-time snapshot. Combine Kubernetes state, runtime/node metrics, and application quality indicators.

| Data Source | Primary Information | Questions It Can Answer |
| --- | --- | --- |
| Kubernetes API | Requests, limits, replicas, Pod phase, container status, restart count, events | How is the workload declared? Are there Pending, OOMKilled, or Evicted states? |
| Metrics Server / `kubectl top` | Near-current CPU and memory usage | How much are the Pod or node using right now? |
| Prometheus or equivalent metrics platform | Time series, percentiles, history, throttling, node pressure, and custom metrics | How does usage vary with load and over time? |
| Logs and Kubernetes Events | Restart reasons, OOMs, evictions, probe failures, scheduling failures | What happened at the moment usage changed? |
| APM / tracing / business metrics | Latency, throughput, errors, queue depth, processing duration | How do resource settings affect service quality? |

Metrics Server is handy for quick checks and supplies basic metrics for some autoscaling mechanisms. It does not replace long-term historical storage. Evaluating trends and peaks requires a system that collects, stores, and queries time series.

### 3.2. Measuring Over a Representative Window

A short measurement can miss peak hours, overnight batches, or maintenance cycles. The observation window should cover at least one meaningful operating cycle of the workload. For seasonal or campaign-driven services, measure during those periods as well or run load tests reproducing those characteristics.

During collection, record deployments, configuration changes, replica counts, traffic-spike events, and incidents. When comparing before and after, verify whether application versions and test conditions are comparable. If you change the image, requests, and HPA simultaneously, it becomes difficult to isolate which factor produced the outcome.

### 3.3. Ensure Metrics Have Context

Metrics should be tagged with namespace, workload, Pod, container, node, and application version. Separate application containers from sidecars, since summing them can obscure which component consumes the resources. Also distinguish single-Pod metrics from the Deployment aggregate.

When analyzing one replica, check whether it receives comparable load to other replicas. One Pod might show high CPU because it handles more requests, serves a hot shard, or runs background tasks. Taking the highest value and raising requests for every replica can overprovision the cluster.

## 4. Reading Usage Distributions Instead of Averages Alone

Averages clarify general consumption, but conceal bursts and overload periods. Inspect multiple statistics:

- **p50 (median):** typical level; half of samples sit below and half above.
- **p90/p95:** the level not exceeded most of the observed time; useful for spotting recurring high load.
- **p99:** reflects the higher tail, though sensitive to sample size and noise.
- **Maximum:** highest recorded value; useful for finding bursts, though potentially skewed by an outlier event.
- **Rate and trend:** whether usage is steady, creeping upward, or cycling periodically.

No single percentile fits every request field. CPU requests may be chosen near steady consumption or a percentile aligned with scheduling goals and burst tolerance. Memory requests generally need to account for working set under representative load plus reasonable peaks because memory does not time-slice like CPU. Memory limits must factor in sudden spikes and OOM behavior. For ephemeral storage, observe growth rate, log/cache retention duration, and batch sizes.

For example, an API has CPU p50 of 80m, p95 of 220m, and p99 of 350m. Setting the request at 100m can cause the scheduler to underestimate demand under high load. Setting a 1 CPU request per replica solely because a single abnormal test run once hit 900m can reserve far too much cluster capacity. Cross-check percentiles against latency, throughput, throttling, replica count, and spike nature before picking values.

## 5. Tuning CPU Based on Data

### 5.1. CPU Usage and CPU Requests

CPU usage is typically expressed in consumed cores or millicores. A CPU time series can be derived from the rate of change of cumulative CPU time counters. Aggregate per container and per workload to understand which component drives load.

If CPU usage routinely exceeds the request, the request may be too low for real demand and can affect scheduling, contention weights, and how HPA calculates relative utilization. If usage stays far below the request over long periods, the workload may be overprovisioned, though check peak events and headroom requirements before reducing it.

### 5.2. Distinguishing CPU Usage from Throttling

Low CPU usage does not automatically mean an application needs no extra CPU. When a container hits its CPU quota, the kernel throttles its processes. The application can slow down while average usage still looks modest. Inspect additionally:

- Throttled CPU periods and total enforced periods.
- Throttling time ratio per container.
- p95/p99 latency, throughput, and queued requests.
- Node CPU usage and competing workloads.

If throttling rises alongside worsening latency, evaluate the CPU limit. If the node still has plenty of CPU while the container is continuously throttled, the limit may be too tight for legitimate bursts. If the node is persistently saturated, merely raising the limit can starve neighboring workloads; in that case, review node capacity, requests, replicas, or application optimization.

### 5.3. When to Increase or Decrease CPU

| Observation | Investigation / Tuning Direction |
| --- | --- |
| Usage consistently exceeds request, node has capacity | Consider raising request to reflect demand and improve scheduling accuracy |
| Usage stays low long-term, no bursts or SLO impact | Consider stepping request down gradually and re-monitoring after changes |
| High throttling and rising latency, node has capacity | Consider raising CPU limit or optimizing workload to reduce CPU time needed |
| Low throttling yet node CPU is saturated | Check total requests, replica count, background load, and node capacity; raising limit may not resolve node-wide contention |
| High CPU on only a few Pods | Check traffic distribution, shards, background jobs, and load balancing before raising requests across all replicas |

Do not automatically set requests equal to maximum CPU usage. Short bursts can be absorbed by CPU sharing when nodes have headroom; requests should reflect scheduling needs and workload performance targets.

## 6. Tuning Memory Based on Working Set and OOM Signals

Memory is usually harder to tune than CPU because applications cannot always shrink consumption quickly when constrained. Distinguish total memory usage, working set, caches, and the usage counted against the cgroup memory limit.

`container_memory_working_set_bytes` is commonly used as a working-set indicator in the Prometheus/cAdvisor ecosystem. It is useful for observing memory considered active, though it does not always match the exact memory counted against the cgroup limit. Therefore, when investigating OOMs, cross-reference metrics with container status, kernel/cgroup metrics, logs, and events.

### 6.1. Reading Memory Over Time

Monitor:

- Working set p50/p95/p99 and maximum per container.
- Memory growth rate over time, especially for long-running workloads.
- Memory after batch processing or after completing large requests.
- `restartCount`, `lastState.terminated.reason`, and `OOMKilled` events.
- Node memory, `MemoryPressure` status, and evicted Pods.

If memory climbs steadily and never drops after work finishes, there may be growing caches, unreleased buffers, or a memory leak. If memory rises with concurrent requests and drops back afterward, that may be normal load behavior. If only one Pod climbs high, inspect request distribution or input data reaching that Pod.

### 6.2. Choosing Memory Requests and Limits

Memory requests should reflect the memory the scheduler needs to reserve when placing Pods on nodes, typically based on working set under representative load plus suitable headroom. Memory limits must accommodate legitimate peaks, including heap, native memory, thread stacks, direct buffers, caches, and runtime overhead. Do not use average usage as the limit if the workload has clear bursts.

Setting the limit too close to p99 when real load can exceed the measured range puts the container at risk of OOM. Setting limits too high allows multiple Pods to grow memory simultaneously and exhaust node RAM. Weigh both application behavior and node reserve capacity.

### 6.3. Distinguishing OOM Kill from Eviction

`OOMKilled` in container status typically indicates the container was terminated by the OOM mechanism, usually tied to the container's memory limit. `Evicted` is a Pod status indicating kubelet removed the Pod from the node, such as when the node encounters `MemoryPressure` or breaches a resource threshold. The two cases have different causes and remedies:

| Indicator | Meaning | What to Check |
| --- | --- | --- |
| Container `OOMKilled` | Process inside container was OOM-killed | Memory limit, cgroup usage, working set, heap/native memory, and peak load |
| Pod `Evicted` due to `MemoryPressure` | Kubelet freed resources to protect the node | Node allocatable, total memory requests, usage vs. requests, QoS, and competing Pods |

Raising a container's limit can avoid local OOMs while simultaneously increasing node-pressure risk if capacity is insufficient. Before raising it, determine whether the root cause is undersized requests/limits, a memory leak, oversized batches, or insufficient node capacity.

## 7. Measuring and Controlling Ephemeral Storage

Ephemeral storage grows with logs, writable layers, temporary files, and disk-backed `emptyDir` volumes. Observe both current usage and growth rate rather than a single total figure.

For each workload, identify:

1. Where does the application write temporary files, and does it delete them after processing?
2. Are logs written to stdout/stderr or files? Are rotation and retention configured?
3. Is `emptyDir` used for caches, scratch space, or intermediate data? What is the expected maximum size?
4. Do sidecars retain files longer than the processing lifecycle?
5. Are there upload, export, or batch operations generating large files in short bursts?

If ephemeral-storage usage trends upward, locate the growing files or volumes rather than just raising limits. Raising limits may delay eviction without fixing root causes like unrotated logs or leaked temporary files. When a node runs low on space, kubelet may set `DiskPressure` and evict Pods per thresholds and policy.

Requests and limits should reflect a Pod's temporary storage needs under representative operation. For batch workloads, size by input data dimensions and concurrent tasks. For long-running services, factor in log and cache retention over time.

## 8. Turning Metrics into Configuration Proposals

After collecting and analyzing data, translate findings into specific adjustments per container. Avoid scaling all workloads uniformly by a fixed percentage.

Example of a three-replica API observed over a representative load cycle:

| Metric per Container | Observed | Current Config |
| --- | ---: | ---: |
| CPU p50 / p95 / p99 | 90m / 240m / 360m | Request 100m, limit 500m |
| CPU throttling | Clearly elevated during peak hours | Limit 500m |
| Memory working set p95 / peak | 380Mi / 470Mi | Request 256Mi, limit 512Mi |
| Ephemeral storage p95 / peak | 420Mi / 700Mi | Request 256Mi, limit 1Gi |
| Service quality | p99 latency spikes during peak hours | SLO needs stability |

From this data, you might propose raising the CPU request to reflect recurring demand; evaluating a higher CPU limit if throttling correlates with latency and nodes have capacity; raising the memory request to match working set; and keeping the memory limit with sufficient headroom above observed peaks while testing further before raising or lowering it. The ephemeral-storage request is notably lower than p95 usage; adjust the request and check rotation/cleanup before merely raising the limit.

This is an illustration of reasoning, not a universal preset. Final decisions depend on sample size, future traffic growth, metric reliability, node capacity, and SLO targets.

An adjusted manifest snippet could look like:

```yaml
resources:
  requests:
    cpu: 250m
    memory: 400Mi
    ephemeral-storage: 512Mi
  limits:
    cpu: "750m"
    memory: 640Mi
    ephemeral-storage: 1Gi
```

These numbers are hypothetical results illustrating how to write updated settings after measurement and testing. In practice, CPU limits can sit above requests to absorb bursts when nodes have capacity; some organizations omit CPU limits for latency-sensitive workloads while managing capacity and fairness cluster-wide. Memory limits generally need careful design to prevent both OOMs and node pressure.

## 9. Automating Recommendations and Adjustments with VPA

Vertical Pod Autoscaler (VPA) is an installable Kubernetes project/extension that analyzes usage over time and recommends CPU/memory requests for Pods. Depending on `resourcePolicy` configuration, VPA can also control limits; clarify whether VPA manages requests only or both requests and limits. VPA commonly includes recommender, updater, and admission controller components; exact deployment depends on version and setup.

The recommender uses historical data to output recommendation ranges or targets. Commonly inspected fields include:

- `target`: central recommended value.
- `lowerBound`: lower bound considered appropriate by the recommender model.
- `upperBound`: upper bound considered appropriate by the recommender model.
- `uncappedTarget`: target prior to applying configured min/max caps.

These recommendations primarily describe target request levels; they do not automatically imply limits will equal `target`. `resourcePolicy.containerPolicies` can restrict which resources VPA controls and choose `controlledValues` such as `RequestsOnly` or `RequestsAndLimits` depending on VPA version. Recommendations are inputs for operators to evaluate; they do not inherently understand all SLOs, business impacts, seasonal events, or infrastructure limits unless factored into design.

### 9.1. Common Update Modes

VPA provides an `updateMode` field determining how recommendations are applied. Supported modes and behavior depend on the VPA version:

| Mode | General Behavior |
| --- | --- |
| `Off` | Provides recommendations only; does not automatically update Pod requests |
| `Initial` | Applies recommendations when Pods are newly created; does not proactively update running Pods |
| `Recreate` | Can delete Pods so they are recreated with new requests when updates are needed |
| `InPlaceOrRecreate` | Prefers updating resources in place if supported by the cluster and resource type; otherwise may recreate Pods |

In-place CPU/memory updates depend on Kubernetes version, feature gates, container runtime, and workload state. Do not assume every cluster supports `InPlaceOrRecreate`. When VPA must recreate Pods, the Deployment or governing controller creates replacements; verify sufficient replicas, readiness probes, PodDisruptionBudgets, and capacity so the process does not disrupt service.

### 9.2. Example VPA in Recommendation-Only Mode

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: orders-api
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  updatePolicy:
    updateMode: "Off"
```

`Off` mode is well-suited for initially evaluating recommendations without altering Pods. VPA and its CRDs must be installed before applying this resource. After observing recommendations across a representative cycle, the team can update manifests or consider another update mode.

### 9.3. Coordinating VPA and HPA

Horizontal Pod Autoscaler (HPA) adjusts replica counts based on metrics like CPU utilization, memory, or custom metrics. HPA CPU utilization is typically computed relative to CPU requests. If requests change, the same CPU consumption produces a different utilization percentage and changes scaling behavior.

VPA changes Pod requests/limits; HPA changes Pod counts. If both modify CPU requests while HPA also scales on CPU utilization, they can interfere with each other. A common setup uses HPA to manage replica counts on CPU or business metrics while VPA stays recommendation-only (`Off`) or manages a distinct resource dimension. Consult compatibility guidelines for your deployed VPA/HPA versions.

If HPA uses CPU utilization while a container lacks a CPU request, Kubernetes cannot compute that container's utilization ratio. For multi-container Pods, consider `ContainerResource` metrics to target a specific container if supported by the cluster version.

## 10. From Pod to Node: Checking Cluster Capacity

Adjusting a Pod's requests affects scheduling decisions and total allocatable capacity across nodes. Lowering requests lets the scheduler pack more Pods onto nodes; raising requests can leave new Pods Pending if no node has enough allocatable resources left.

Nodes report `capacity` and `allocatable`. The scheduler places Pods using allocatable minus requests already counted for assigned Pods, along with other constraints. Account for background workloads, DaemonSets, system Pods, and headroom for failures or rollouts.

If many Pods spike in memory or CPU at the same time, nodes can run short even if aggregate requests look fine. Inspect actual usage, requests, limits, QoS, Pod counts, load distribution, and node pressure. Raising requests to match real demand can reduce Pod density; that is a helpful signal to add nodes or adjust scaling strategies.

Cluster Autoscaler can add or remove nodes based on Pod schedulability and configured policies when integrated with the infrastructure platform. It does not replace setting reasonable requests: requests set too low hide true demand, while requests set too high can cause the cluster to provision more nodes than necessary.

## 11. Controlled Tuning Workflow

A practical workflow can be executed in these steps:

1. **Select workload and objectives:** define SLOs, throughput, load profile, and container boundaries to tune.
2. **Collect baseline:** record CPU, memory, ephemeral storage, throttling, restarts, evictions, latency, and throughput over a representative cycle.
3. **Analyze distributions:** compare p50/p95/p99/maximum; separate typical replicas from skewed replicas; correlate usage with service quality.
4. **Identify root cause:** insufficient requests, overly tight limits, memory leaks, uncleaned temp files, node saturation, or unoptimized code.
5. **Propose small changes:** modify only fields backed by evidence; document the hypothesis and expected outcome.
6. **Run a controlled rollout:** apply to staging, a small subset, or a canary if architecture permits.
7. **Monitor post-change:** compare identical metrics under equivalent load; check SLOs, Pending Pods, throttling, OOMs, and DiskPressure.
8. **Expand or rollback:** expand only when targets are met; revert if service quality degrades or capacity risk appears.
9. **Record the decision:** document rationale, before/after data, next review date, and owner.

```mermaid
flowchart TD
    A[Set SLO targets and load characteristics] --> B[Collect metrics over representative window]
    B --> C[Analyze percentiles and limit signals]
    C --> D{Evidence of misconfiguration?}
    D -- No --> E[Keep config and continue monitoring]
    D -- Yes --> F[Propose small change and hypothesis]
    F --> G[Test deployment / canary]
    G --> H[Re-measure usage and service quality]
    H --> I{Meets SLO and safe capacity?}
    I -- Yes --> J[Roll out broadly and document]
    I -- No --> K[Rollback or readjust]
    K --> B
    J --> B
    E --> B
```

## 12. Hands-On Examples with `kubectl` and Prometheus

### 12.1. Checking Current Config and Usage

```bash
# View requests/limits in Deployment
kubectl get deployment orders-api -o yaml

# View CPU/memory usage per container (requires Metrics Server)
kubectl top pods -l app=orders-api --containers

# View node resources
kubectl top nodes

# View Pod status and events
kubectl describe pod <pod-name>

# View container restarts and termination reasons
kubectl get pod <pod-name> -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restart="}{.restartCount}{" last="}{.lastState.terminated.reason}{"\n"}{end}'
```

### 12.2. Illustrative PromQL Queries

The queries below assume Prometheus collects metrics using common kubelet/cAdvisor metric names and labels. Exact names and labels may vary by version, scrape config, or monitoring platform; verify live data before using.

CPU usage per container, in cores:

```promql
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{container!="", image!=""}[5m])
)
```

Memory working set per container:

```promql
container_memory_working_set_bytes{container!="", image!=""}
```

Ratio of throttled CPU periods (if the corresponding cAdvisor metrics are collected):

```promql
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{container!="", image!=""}[5m])
)
/
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{container!="", image!=""}[5m])
)
```

These queries show trends, but do not automatically output right-sized requests/limits. Correlate them with latency, throughput, container status, replica counts, and node capacity. For ephemeral storage, collect corresponding filesystem/container/volume metrics and verify how kubelet measures usage on nodes.

## 13. Pitfalls When Optimizing Based on Metrics

- **Looking only at averages:** misses bursts and peak load; examine percentiles, maximums, and load cycles.
- **Using maximum as the request for all Pods:** can heavily overprovision due to one outlier event; evaluate sample representativeness.
- **Looking at CPU usage while ignoring throttling:** may conclude a workload has enough CPU even as latency spikes from quota caps.
- **Treating working set as total cgroup memory:** may underestimate memory counted against limits; cross-check OOM/cgroup metrics.
- **Raising limits without finding root causes:** memory leaks or unrotated logs will keep growing and cause future incidents.
- **Lowering requests just because current usage is low:** may overlook seasonality, batch jobs, or headroom needed for rollouts and failovers.
- **Changing multiple variables at once:** makes it hard to identify which change caused improvements or regressions; adjust one group at a time with a clear hypothesis.
- **Ignoring sidecars and init containers:** total Pod demand can be undercounted if measuring only the main application container.
- **Trusting automated recommendations blindly:** VPA and analysis tools do not replace SLOs, load tests, capacity reviews, and domain knowledge.
- **Failing to re-measure after deployment:** changes can alter HPA scaling, hinder Pod scheduling, or trigger node pressure.

## 14. Self-Check Questions

1. Why is low average CPU insufficient to conclude that CPU requests or limits are too high?
2. What insight do p95 and p99 add compared to averages?
3. When CPU throttling rises alongside latency, what additional factors should be checked before raising the limit?
4. Does `container_memory_working_set_bytes` always equal the memory counted toward the cgroup limit? Why or why not?
5. Distinguish container `OOMKilled` from a Pod `Evicted` due to `MemoryPressure`.
6. Why is it important to track ephemeral-storage growth rate alongside current usage?
7. How does VPA `Off` differ from `Recreate` in how recommendations are applied?
8. Why can VPA and HPA interfere with each other if both adjust CPU requests and scale on CPU utilization?
9. What steps are needed before applying request/limit changes across all replicas?

Evidence-based resource tuning is a process of measurement, interpretation, and verification. Metrics show how workloads consume resources; application metrics show whether that consumption meets service targets; Kubernetes state shows how the cluster schedules and sustains workloads. Combining these three perspectives and rolling out changes incrementally enables teams to improve performance and cluster density while keeping risk under control.
