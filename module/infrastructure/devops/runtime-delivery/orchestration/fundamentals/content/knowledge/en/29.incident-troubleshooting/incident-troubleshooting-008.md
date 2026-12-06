# Performance Degradation Due to CPU Limits, Memory Shortage, or Resource Contention

A Kubernetes application can gradually slow down as load rises even when Pods remain `Running` and no containers restart. CPU may be throttled because the container hits its quota; memory may approach its limit and trigger an OOM kill; multiple Pods may contend for shared CPU, disk I/O, networking, or connection pools. Looking solely at Pod status or a single `kubectl top` run makes it easy to miss the true cause.

Requests and limits govern how Kubernetes places Pods, allocates resources, and caps container consumption. However, the scheduler places Pods primarily based on requests, whereas actual usage fluctuates with traffic. A node can run out of request-based capacity even when current CPU usage is low; conversely, multiple containers can burst past their combined requests and compete when the node gets busy.

To troubleshoot performance degradation, correlate application latency and error rates with CPU usage/throttling, memory working set, OOM events, node pressure, queues, and dependencies. Then determine whether the bottleneck sits at the container, node, or shared service layer, and adjust requests/limits, autoscaling, or application behavior based on evidence.

In the **DevOps Orchestration Fundamentals** module, learners study how Kubernetes orchestrates workloads through desired state, scheduling, self-healing, autoscaling, and observability. This lesson focuses on performance degradation caused by CPU limits, memory shortages, or resource contention, building a controlled diagnostic and recovery workflow.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish CPU saturation, CPU throttling, memory pressure, and OOM kills.
- Explain the roles of requests, limits, allocatable capacity, and the scheduler.
- Identify QoS classes and their effect on eviction when nodes run short on resources.
- Detect resource contention across containers, Pods, nodes, and dependencies.
- Use metrics, Events, `kubectl describe`, and `kubectl top` to isolate bottlenecks.
- Read CPU throttling, memory working set, and node pressure metrics.
- Evaluate HPA, quotas, and capacity limits during incident response.
- Choose remediations that do not trigger cascading overloads or mask bottlenecks.

## 1. Recognizing Forms of Performance Degradation

Performance degradation is a symptom, not a root cause. The same symptom—such as rising p95 latency—can stem from multiple layers:

| Symptom | Possible cause | Evidence to inspect |
|---|---|---|
| CPU usage hits limit, latency climbs | CPU quota throttling | CPU throttled periods/time, CPU limit, p95/p99 |
| High CPU usage on node, multiple Pods slow down | Node CPU contention | Node CPU utilization, run queue, Pod distribution |
| Container memory approaches limit then restarts | Container OOM kill | Last state, `OOMKilled`, memory working set/limit |
| Pod is `Evicted` | Kubelet eviction due to node pressure | Node `MemoryPressure`/`DiskPressure`, Events, eviction signals |
| Low CPU yet requests remain slow | Locks, I/O wait, connection pools, or dependencies | Traces, thread pools, database waits, queue depth |
| Pod `Pending` even though node looks idle | Requests no longer fit allocatable or scheduling rules | `FailedScheduling`, node allocated requests, quotas |
| Some Pods slower than others | Noisy neighbor or uneven node placement | Node placement, per-Pod metrics, disk/network contention |
| HPA adds replicas yet latency stays high | Bottleneck in dependency or shared resource | Database, cache, broker, egress, and queue metrics |

Before changing configuration, determine the scope: one container, one Pod, one node, one namespace, or the whole cluster. If unrelated workloads degrade over the same window, prioritize inspecting shared nodes or shared dependencies.

## 2. Understanding Requests, Limits, and Allocatable

Kubernetes uses requests and limits for distinct purposes.

### CPU Request

CPU request is the CPU amount the scheduler uses when deciding which node can accommodate a Pod. It is also a weight in relative CPU sharing when multiple containers contend for CPU. A request is not a ceiling; a container can consume more CPU than its request if the node has idle CPU and no limit restricts it.

CPU is expressed in cores or millicores:

- `1` equals one CPU core.
- `500m` equals half a core.
- `100m` equals one-tenth of a core.

### CPU Limit

CPU limit sets a maximum consumption cap enforced via cgroup quotas. When a container tries to execute more CPU time than its quota in a period, the kernel throttles the processes until the next period. Throttling increases CPU wait time and can raise latency even if the container never restarts.

CPU is a compressible, time-shared resource. Thus, a container using more than its request while remaining under its limit is normal. When combined container demand exceeds node CPU, containers contend and latency can climb.

### Memory Request

Memory request is used by the scheduler to determine Pod placement eligibility. It also helps determine the Pod's QoS class and eviction order when kubelet must evict Pods due to node pressure. Memory request is not a hard cap on consumption.

### Memory Limit

Memory limit sets a cgroup memory cap for the container. When a container exceeds this limit, the kernel may OOM-kill one or more processes inside the cgroup. Kubernetes typically records container termination reason `OOMKilled`; if the restart policy allows, kubelet restarts the container.

Unlike CPU, memory is not throttled over time in the same way. A container cannot keep consuming memory beyond its limit indefinitely; it risks being OOM killed.

### Node Capacity and Allocatable

- **Capacity:** total resources reported by the node.
- **Allocatable:** resources available for Pods after reserving shares for the OS, kubelet, and system daemons.
- **Allocated requests:** total requests of Pods already placed on the node by the scheduler.
- **Actual usage:** resources containers are actively consuming at the measurement moment.

The scheduler primarily evaluates requests against allocatable, not just instantaneous usage. Therefore, a node can have low CPU usage yet reject additional Pods because summed CPU requests have exhausted allocatable CPU. Conversely, if requests are set far below actual usage, nodes can become overcommitted and experience contention under load spikes.

## 3. CPU Throttling vs. CPU Saturation

These two phenomena are related but distinct.

**CPU throttling** occurs when a container hits its CPU limit quota. The cgroup temporarily stops the container from running CPU instructions for the remainder of the quota period. Throttling can happen even while the node has plenty of idle CPU, because the cap is enforced per container.

**CPU saturation** occurs when total CPU demand on a node or system exceeds available CPU capacity. Many processes wait in the run queue; latency rises and throughput stops scaling proportionately. Containers can experience contention even without hitting their individual limits.

### Signs of CPU Throttling

- CPU usage frequently hugs the CPU limit.
- The ratio of throttled CPU periods rises in lockstep with latency spikes.
- p95/p99 rises without necessarily causing container restarts.
- Raising the CPU limit in a test environment improves latency while the node still has headroom.
- Compute-heavy endpoints degrade more sharply than I/O-bound endpoints.

### Signs of Node CPU Saturation

- Node CPU utilization stays elevated for sustained periods.
- Multiple Pods on the same node show rising latency simultaneously.
- OS run queue or CPU pressure increases.
- Total node CPU usage approaches usable limits.
- Adding more Pods to the node fails to increase throughput; spreading workloads to other nodes helps.

Standard Kubernetes Node conditions include `Ready`, `MemoryPressure`, `DiskPressure`, and `PIDPressure`; there is no standard `CPUPressure` condition. CPU saturation must be observed via node and container metrics rather than looking for a Node condition named `CPUPressure`.

### How Should CPU Requests and Limits Be Chosen?

Requests should reflect steady CPU demand validated under representative load. Limits act as a maximum consumption policy and should not be set arbitrarily tight against requests if the application requires CPU bursts.

For latency-sensitive services, an overly low CPU limit can cause unwanted throttling. Some environments opt to omit CPU limits for suitable workloads while controlling capacity via requests, quotas, node sizing, and autoscaling. That is an operational choice grounded in node protection and workload trust boundaries—not a universal default for every namespace.

Never remove CPU limits cluster-wide without evaluating aggregate capacity. If workloads are uncapped and a node runs short on CPU, noisy neighbors can degrade neighboring services.

## 4. Memory Shortage, OOM Kills, and Node MemoryPressure

Memory issues generally surface in one of two ways:

1. A container exceeds its memory limit and is OOM killed.
2. The node runs low on overall memory; kubelet evicts Pods to protect node stability.

### Container OOM Kills

Common causes:

- Memory limit is lower than the working set required under real traffic.
- Memory leaks or unbounded caches.
- Higher concurrency causes more requests to hold buffers/objects simultaneously.
- JVM heap is sized near the limit, leaving insufficient room for native memory, thread stacks, direct buffers, and runtime overhead.
- Sidecars or agents inside the same Pod consume significant memory.
- Production payloads or datasets exceed test data sizes.

When a container is OOM killed, inspect `lastState.terminated.reason`, exit code, timestamp, Pod Events, and memory time series. Exit code 137 typically indicates `SIGKILL`, which alone does not prove OOM; another kill or force-termination operation may have occurred.

### Node MemoryPressure and Eviction

Node `MemoryPressure` occurs when available memory on a node drops below kubelet's configured eviction thresholds. Kubelet may evict Pods based on priority and usage relative to requests. Evicted Pods may be recreated by controllers on other nodes if capacity permits.

Signs:

- Node condition `MemoryPressure=True`.
- Events with eviction-related reasons.
- Pod phase/reason displays `Failed` or `Evicted`.
- Multiple Pods on the same node are affected within the same window.
- System daemons, kubelet, or the runtime may also experience pressure.

Container OOM kills and kubelet evictions are distinct mechanisms. OOM kills typically record container termination `OOMKilled`; eviction is kubelet removing a Pod from the node due to resource pressure. Read the exact reasons and Events to distinguish them.

### Working Set, RSS, and Page Cache

Memory usage can be measured in several ways. Working set typically estimates memory actively used by the container; RSS represents resident pages; page cache may be reclaimable depending on circumstances. Do not compare a working set metric against another limit or figure without understanding how the collector computes it.

Track memory over time to observe:

- Baseline after startup.
- Growth per request/concurrency level.
- Peaks during batch jobs or GC cycles.
- Upward drift under steady load.
- Whether usage drops back down once traffic subsides.

If memory does not return toward baseline after load drops, investigate leaks, cache retention, object lifecycles, and unclosed connections/buffers.

## 5. QoS Classes and Eviction

Kubernetes assigns a QoS class to each Pod based on container requests and limits under standard QoS rules:

| QoS class | General criteria | Behavior under node resource shortage |
|---|---|---|
| `Guaranteed` | Every container sets CPU and memory requests and limits, with each request equal to its limit and non-zero | Typically protected longest in eviction ordering |
| `Burstable` | Does not meet `Guaranteed`, but has at least one request or limit | Priority depends on usage relative to requests and Pod priority |
| `BestEffort` | No container specifies any CPU or memory requests or limits | Typically the first group considered for eviction |

QoS is not an absolute guarantee that a `Guaranteed` Pod will never be terminated. Node-level OOMs, system-critical processes, priorities, and runtime conditions can still intervene. Pod priority and QoS are separate concepts; inspect both when analyzing evictions.

When kubelet ranks Pods for eviction under resource pressure, it also evaluates whether a Pod is exceeding its requests, Pod Priority, and relative usage above requests. Do not predict eviction outcomes from QoS labels alone; inspect requests, usage, priority, and Events at the time of eviction.

For multi-container Pods—including sidecars and init containers—check resource specs across the entire Pod. A single sidecar missing requests/limits can prevent a Pod from receiving its intended QoS class.

Commands to inspect QoS and nodes:

~~~bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{.status.qosClass}{"\n"}'
kubectl describe node <node-name>
kubectl get nodes
~~~

## 6. Resource Contention Beyond CPU and Memory

A Pod can run slowly even with low CPU and memory usage if it is waiting on other resources.

### Disk and Storage I/O

Workloads may contend for:

- Disk IOPS or throughput.
- Network-attached storage latency.
- I/O queue depth and filesystem metadata operations.
- Node ephemeral storage.
- Concurrent image pulls and log writes.

Slow storage I/O can stall database queries, file reads/writes, or startup. If multiple workloads share a backend volume/pool, adding replicas can worsen I/O contention.

Track backend volume latency/IOPS/throughput, filesystem usage, inodes, disk await/queue metrics, and CSI errors. `kubectl top` does not report these I/O metrics.

### Networking and Conntrack

Network contention can surface as packet drops, retransmissions, bandwidth caps, conntrack exhaustion, or egress bottlenecks. A Pod may show low CPU while stalling on network I/O.

Monitor node NIC throughput, packet errors/drops, retransmissions, CNI metrics, connection counts, and NAT/SNAT capacity. Determine whether a single node, one zone, or all Pods are affected.

### Connection Pools, Thread Pools, and Queues

Applications can become self-throttled by internal concurrency limits:

- Database connection pool exhaustion.
- Saturated thread pools or event-loop queues.
- Worker concurrency falling behind arrival rate.
- Lock contention causing requests to serialize.
- Message consumers processing slower than enqueue rates.

In these cases, raising CPU limits or adding replicas may not help. Monitor active/idle connections, pool wait times, queue depth, oldest message age, lock waits, and dependency trace spans.

### Noisy Neighbors

A noisy neighbor is a workload sharing infrastructure that degrades other workloads. Examples include a CPU-intensive batch job co-located with a latency-sensitive API, or a tenant generating heavy disk I/O that slows down a database Pod.

Mitigations include:

- Realistic requests so the scheduler allocates capacity accurately.
- Limits aligned with isolation policies.
- Dedicated node pools for workloads with distinct resource profiles.
- Taints/tolerations, affinity, and topology spread when separation is needed.
- `ResourceQuota` and `LimitRange` to govern namespaces.
- Scheduling batch timing, concurrency, and priorities carefully.
- Per-node and per-tenant observability to locate contention sources.

## 7. Example Requests and Limits Configuration

Example Deployment for an API with moderate CPU bursts and bounded memory:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 1Gi
~~~

In this example:

- The scheduler counts each Pod as requiring at least 500m CPU and 512Mi memory via requests.
- The container can use more than 500m CPU if the node has spare capacity, up to a cap of 2 CPUs.
- The container can exceed its 512Mi memory request, but risks being OOM killed upon reaching 1Gi.
- If three Pods land on a small node, requests from other workloads and node allocatable must also be accounted for.

These values are illustrative only. Measure baseline and peak traffic before setting production requests/limits. Remember to size sidecars and init containers appropriately for their roles.

### ResourceQuota and LimitRange

`ResourceQuota` caps total requests/limits in a namespace. `LimitRange` sets default requests/limits or min/max bounds per container. A Pod rejected by admission due to quota/limit-range violations is not experiencing CPU throttling or OOM; inspect API errors and Events.

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: shop-compute
  namespace: shop
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "50"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: shop
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
~~~

Defaults in a `LimitRange` prevent containers from running without resource specs, though defaults may not suit every workload. Classify applications and check remaining quota before rollouts or scale-outs.

## 8. Observing CPU, Memory, and Nodes with kubectl

Start with workload state and near-real-time usage:

~~~bash
kubectl get pods -n shop -o wide
kubectl top pods -n shop --containers
kubectl top nodes
kubectl describe pod <pod-name> -n shop
kubectl describe node <node-name>
kubectl get events -n shop --sort-by=.lastTimestamp
~~~

`kubectl top` relies on Metrics Server and generally reports near-real-time usage rather than full history or exact peaks. Use Prometheus-compatible monitoring or an equivalent telemetry platform to analyze trends and correlations over time.

Inspect Pod requests/limits:

~~~bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .spec.containers[*]}{.name}{" requests="}{.resources.requests}{" limits="}{.resources.limits}{"\n"}{end}'
~~~

Inspect quotas and LimitRanges:

~~~bash
kubectl describe resourcequota -n shop
kubectl describe limitrange -n shop
~~~

Inspect container state and OOMs:

~~~bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{" reason="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{" finished="}{.lastState.terminated.finishedAt}{"\n"}{end}'
~~~

Inspect node conditions:

~~~bash
kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" reason="}{.reason}{"\n"}{end}'
~~~

## 9. Metrics and PromQL to Pinpoint Bottlenecks

Specific metric names depend on kubelet/cAdvisor, runtime, exporters, and versions. The examples below use common Prometheus metric names from cAdvisor scrapes; verify actual endpoints before deploying in production alerts.

### Container CPU Usage

~~~promql
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    namespace="shop",
    container!="",
    container!="POD"
  }[5m])
)
~~~

The result roughly corresponds to CPU cores consumed. Compare it against CPU requests and limits to see whether the container is approaching its quota.

### Throttled CPU Periods Ratio

~~~promql
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="shop",
    container!="",
    container!="POD"
  }[5m])
)
/
clamp_min(
  sum by (namespace, pod, container) (
    rate(container_cpu_cfs_periods_total{
      namespace="shop",
      container!="",
      container!="POD"
    }[5m])
  ),
  1
)
~~~

This measures the ratio of CPU periods experiencing throttling, not the fraction of CPU time lost. Read it alongside CPU usage, CPU limit, latency, and node saturation. A brief high throttled ratio is not necessarily an incident if SLOs remain intact.

### Memory Working Set vs. Limit

~~~promql
container_memory_working_set_bytes{
  namespace="shop",
  container!="",
  container!="POD"
}
/
container_spec_memory_limit_bytes{
  namespace="shop",
  container!="",
  container!="POD"
}
~~~

This query must handle series without a memory limit or with limit 0 before use in dashboards/alerts. Working set is one measure of usage; correlate it with OOM events, RSS, caches, and node memory pressure.

### Node Memory Usage Fraction

~~~promql
1 -
(
  node_memory_MemAvailable_bytes
  /
  node_memory_MemTotal_bytes
)
~~~

This estimates unavailable memory from kernel counters rather than directly mirroring the Node `MemoryPressure` condition. Cross-check with kubelet eviction signals, node conditions, and container working sets.

### Node CPU Utilization

~~~promql
1 -
avg by (instance) (
  rate(node_cpu_seconds_total{mode="idle"}[5m])
)
~~~

This query assumes node exporter scrapes CPU modes and requires verifying the `instance` label for your environment. Use it to observe node CPU trends alongside run queues, per-core utilization, and CPU throttling.

Avoid aggregating percentiles or rates in ways that strip crucial labels. Dashboards should allow filtering by cluster, node, namespace, Pod, and container; attach workload owners and runbooks to alerts.

## 10. Can HPA and Autoscaling Resolve the Incident?

HPA adjusts replica counts based on metrics. For CPU utilization, HPA computes utilization relative to CPU requests. If a container lacks proper CPU requests, CPU utilization may be undefined and HPA cannot compute metrics as expected.

HPA helps when a stateless workload scales horizontally and the bottleneck lies inside the workload itself. However, HPA alone does not fix:

- Databases that have exhausted connections or CPU.
- Saturated shared caches/backends.
- CPU limits set too low per Pod.
- Nodes out of capacity while the node autoscaler has not provisioned new nodes.
- Workloads unable to parallelize due to locks or local state.
- Queue consumers bottlenecked by a single partition or downstream rate limit.

When HPA increases replicas, total requests to dependencies can rise too. If the database is the bottleneck, scaling out the API can overload the database further. Monitor both the application and its dependencies.

### HPA CPU Utilization Example

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

The 65% target is illustrative. Load-test to find an appropriate scaling threshold and observe the delay from metric crossing target to new Pods becoming Ready. If a workload hits its CPU limit and degrades latency before HPA can scale out, you may need extra headroom, alternative metrics, or faster startup.

## 11. Layered Diagnostic Workflow

When performance degrades, step through layers to locate the bottleneck:

1. **Quantify impact:** which endpoints/queues slowed down, and when did p95/p99 and error rates shift?
2. **Compare scope:** single Pod, single node, one namespace, or cluster-wide?
3. **Check container CPU:** usage vs. request/limit, throttled periods, and CPU time.
4. **Check node CPU:** utilization, run queues, per-core imbalance, and co-located workloads.
5. **Check memory:** working set/limit, `OOMKilled`, restarts, and node `MemoryPressure`.
6. **Check scheduling:** Pending Pods, allocatable, allocated requests, quotas, and placement constraints.
7. **Check other resources:** disk I/O, network drops, ephemeral storage, connection pools, and queues.
8. **Correlate traces/logs:** find slow spans, lock waits, query latency, and dependency timeouts.
9. **Apply targeted changes:** adjust limits/requests, optimize code, scale, or isolate workloads based on evidence.
10. **Verify:** SLIs return to normal without triggering OOMs/throttling or degrading other dependencies.

~~~mermaid
flowchart TD
    A[Latency / throughput degradation] --> B[Scope: Pod, node, namespace or cluster]
    B --> C{CPU issue?}
    C -->|Throttling| D[Check container CPU limit and throttled periods]
    C -->|Node saturation| E[Check node CPU and noisy neighbors]
    C -->|No| F{Memory issue?}
    F -->|Container OOM| G[Check working set, limit and OOM reason]
    F -->|Node pressure| H[Check MemoryPressure and eviction events]
    F -->|No| I[Check I/O, network, pools and dependencies]
    D --> J[Apply targeted mitigation]
    E --> J
    G --> J
    H --> J
    I --> J
    J --> K[Verify SLI, resource headroom and dependency health]
~~~

### Symptom Matrix

| Symptom | Initial suspect | Next checks |
|---|---|---|
| CPU usage near limit and rising throttling | Low CPU limit | Container CPU usage/limit, p95/p99, test higher limit |
| Multiple Pods on one node slow down | Node saturation/noisy neighbor | Node CPU, Pod placement, run queues, and per-Pod usage |
| Container restarts with `OOMKilled` | Insufficient memory limit or leak | Peak working set, memory limit, heap/native memory |
| Pods `Evicted` | Node pressure | Node conditions, eviction Events, and usage vs. requests |
| Pods `Pending` with `Insufficient cpu` | Requests exceed remaining allocatable | Node allocated requests, quotas, and node autoscaler |
| Low CPU yet high latency | I/O or dependency wait | Traces, DB connection pools, disk/network latency |
| HPA adds Pods yet latency climbs further | Shared dependency saturation | DB/cache/broker capacity and request fan-out |
| Namespace cannot create more Pods | `ResourceQuota`/`LimitRange` | Quota usage, admission messages, and Events |

## 12. Remediation Measures

### When CPU Is Throttling

- Confirm throttling coincides with latency degradation.
- Optimize CPU-intensive code paths, serialization, compression, or algorithms.
- Tune CPU requests so the scheduler places workloads onto nodes with adequate capacity.
- Raise CPU limits if nodes have headroom and isolation policies permit.
- Consider removing CPU limits on latency-sensitive workloads only when capacity controls, quotas, and guardrails are in place.
- Scale replicas if the application scales horizontally well and dependencies have headroom.
- Use dedicated node pools if workloads have high, steady CPU needs.

### When OOMKilled or Under Memory Pressure

- Inspect peak working set and non-heap/cache memory components.
- Raise memory limits if the application genuinely needs more and nodes have capacity.
- Raise memory requests so the scheduler accounts accurately and avoids overcommitting.
- Bound caches, buffers, concurrency, and batch sizes.
- Hunt down memory leaks or unreleased objects.
- Separate heavy sidecars/agents if warranted.
- For node `MemoryPressure`, add node capacity or rebalance workloads intentionally rather than blindly raising all limits.

### When Experiencing Resource Contention

- Identify the Pod or dependency generating background load.
- Use node affinity, taints/tolerations, or separate node pools for workloads needing isolation.
- Adjust batch schedules and concurrency.
- Bound queues, connection pools, and retries to avoid load amplification.
- Check whether storage/network backends share underlying capacity.
- Use `ResourceQuota`/`LimitRange` to prevent one namespace from over-consuming.

### When Cluster Capacity Is Insufficient

- Check the node autoscaler, cloud quotas, node group max size, and subnet IPs.
- Expand node pools or switch instance types if needed.
- Verify Pod requests match real demand.
- Check affinity, taints, topology spread, and PVC zone constraints.
- Maintain headroom for rollouts, node maintenance, and traffic bursts.

Never apply the same blanket change to every workload. Raising a limit can help one container while starving other workloads on the node for memory/CPU. Scaling replicas can lower per-Pod CPU while overloading a shared database or network link.

## 13. Post-Remediation Verification

After making changes, verify both application and infrastructure signals:

- p50/p95/p99 latency and error rates return within SLO.
- Throughput rises or remains steady under offered load.
- CPU throttling drops; CPU usage does not induce node saturation.
- Memory working set retains headroom; no new OOMs occur.
- Nodes show no `MemoryPressure` or abnormal evictions.
- New Pods schedule cleanly; no persistent `FailedScheduling`.
- HPA does not thrash and dependencies are not overloaded.
- Queue depth/age drops and connection pools retain headroom.
- Co-located workloads on the same nodes/cluster remain unaffected.

Observe long enough to cover relevant peak traffic or batch windows. A single `kubectl top` snapshot right after a change is insufficient to declare the incident resolved.

## 14. Common Mistakes During Remediation

**Raising CPU limits without checking node capacity.** One container may throttle less, while the node and neighboring workloads suffer worse contention.

**Raising memory limits without raising requests.** The scheduler still packs too many Pods based on low requests, causing node overcommit and `MemoryPressure`.

**Treating CPU request as a hard ceiling.** Containers can exceed their requests whenever spare CPU exists; limits enforce the quota ceiling.

**Treating memory request as maximum memory.** Containers can grow beyond their request until hitting their limit or node pressure.

**Using `kubectl top` as historical data.** It shows near-current snapshots; time-series metrics are needed to spot peaks and correlate with latency.

**Assuming exit 137 is always OOM.** Verify `OOMKilled`, Events, and node logs.

**Scaling HPA replicas to fix every bottleneck.** HPA does not scale databases, storage, or external APIs; scaling out can overload dependencies.

**Removing CPU limits across every workload.** Evaluate trust boundaries, noisy neighbors, and capacity before altering policy.

**Looking only at Pod `Running`.** Pods can be `Running` yet CPU-throttled, near their memory limit, or stalled on dependencies.

## 15. Incident Troubleshooting Checklist

1. Record incident start time and affected SLIs.
2. Determine scope across Pod/node/namespace/cluster.
3. Compare container CPU usage to requests/limits and inspect throttling.
4. Inspect node CPU saturation and co-located workloads.
5. Compare memory working set to limits and look for `OOMKilled`.
6. Check node `MemoryPressure`, eviction Events, and allocatable capacity.
7. Review allocated requests, quotas, `LimitRange`, and Pending Pods.
8. Inspect disk I/O, networking, connection pools, queues, and dependencies.
9. Choose one targeted remediation and evaluate side effects before rollout.
10. Monitor SLIs, headroom, and shared workloads post-fix.

## 16. Operational Principles

- **Measure before tuning:** correlate latency/errors with CPU, memory, node, and dependency metrics.
- **Know requests vs. limits:** requests drive scheduling and QoS; limits cap consumption.
- **Distinguish throttling from saturation:** containers can hit quotas even on idle nodes, or contend on busy nodes.
- **Track memory over time:** working set, peaks, OOMs, and node pressure expose distinct failure modes.
- **Size requests near real demand:** avoid dangerous overcommit as well as wasted stranded capacity.
- **Choose limits intentionally:** protect neighbors without introducing unnecessary throttling or OOMs.
- **Use QoS and quotas deliberately:** manage eviction risk and bound namespace consumption.
- **Observe dependencies:** databases, caches, storage, networks, and queues are often the true bottleneck.
- **Scale the actual bottleneck:** add Pods/nodes only when the app and its dependencies can utilize the added capacity.
- **Verify system-wide:** SLOs, headroom, and co-located workloads must stay healthy after changes.

Performance degradation caused by CPU limits, memory shortages, or resource contention must be analyzed across container, node, and dependency layers. CPU requests determine how the scheduler accounts for capacity, CPU limits can trigger throttling, and memory limits can lead to OOM kills. By combining resource metrics with latency, Events, QoS, and node conditions, operators can isolate the real bottleneck, choose appropriate requests/limits, and restore service without shifting pressure onto neighboring workloads.
