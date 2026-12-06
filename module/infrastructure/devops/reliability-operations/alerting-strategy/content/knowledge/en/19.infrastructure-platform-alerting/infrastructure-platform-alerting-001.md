# Impact-Based CPU, Memory, and Resource Saturation Alerting

A server running at 90% CPU is not necessarily experiencing an incident; a container using only 60% CPU can still slow down requests if it is throttled or waiting for CPU. Low remaining memory does not automatically mean users are affected, but rising memory pressure accompanied by OOM kills and restarts can disrupt service. Therefore, infrastructure alerting needs to evaluate resource utilization alongside signs of saturation, headroom, and service impact.

The goal of resource alerting is not to alert every time CPU, memory, or disk crosses a fixed number. The goal is to detect when remaining capacity is insufficient to meet current or projected load, and correlate that signal with latency, error rate, throughput, queue age, and SLOs. A good alert tells the on-call team which resource is running out, which workload is affected, how much time remains before the limit becomes an incident, and what to check first.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between utilization, saturation, pressure, and exhaustion.
- Design CPU alerts based on usage, run queue, throttling, and service impact.
- Evaluate memory via MemAvailable, container limits, memory pressure, and OOM events.
- Recognize risks from disk space, inodes, I/O latency, file descriptors, and connection pools.
- Choose aggregation across node, container, and service levels without hiding hot instances.
- Combine infrastructure signals with SLIs/SLOs, and set thresholds, duration windows, and escalation conditions.
- Write triage steps and safe recovery criteria for resource saturation alerts.

## 1. Utilization Does Not Equal Saturation

Before setting thresholds, distinguish four concepts:

| Concept | Meaning | Examples |
|---|---|---|
| Utilization | The proportion of capacity actively in use over a period of time | CPU busy 85%; memory working set using 70% of limit |
| Saturation | Work having to wait because a resource can no longer serve it immediately | Long run queue, CPU throttling, connection waiters, growing I/O queue |
| Pressure | The OS or runtime must delay, reclaim, or reuse resources to keep running | Rising memory PSI, reclaim/major page faults, I/O pressure |
| Exhaustion | A limit has been hit or required resources are completely depleted | OOM kill, out of inodes, out of file descriptors, connection pool has no available slots |

Utilization is a useful signal, but it is not enough on its own to decide on paging. A batch processing workload can run at high CPU for a long period while API latency remains stable. Conversely, average CPU utilization across an entire node can look low while a single hot core or pod slows down an endpoint. Look for evidence of waiting, pressure, or resource errors and correlate them with user experience.

## 2. Building an Evidence Chain from Resource to Impact

An actionable alert should connect three layers:

1. **Resource:** How are CPU, memory, disk, I/O, network, file descriptors, or connection pools changing?
2. **Workload:** Which requests or workers are waiting, throttled, restarting, retrying, or losing throughput?
3. **Service impact:** Are latency, error ratio, request success, queue age, or SLOs degrading?

Example CPU evidence chain:

```text
CPU limit nearly reached
      |
      v
Container throttled / run queue grows
      |
      v
Requests wait for CPU, workers process slowly
      |
      v
p95 latency or queue age increases
      |
      v
SLO at risk of violation
```

Example memory evidence chain:

```text
Memory headroom decreases
      |
      v
Memory pressure / reclaim increases
      |
      v
GC pauses, page faults, or allocation failures
      |
      v
OOM kill / restarts / failed requests
      |
      v
Availability and latency degrade
```

These chains are common hypotheses, not automatic causal guarantees. They must be confirmed using metrics from the exact workload over the same time window.

## 3. CPU Alerting: Looking at Both Usage and Wait Time

CPU is a schedulable resource. A system can use a high amount of CPU and still operate well as long as headroom remains and requests are served on time. More concerning signs are workloads waiting for CPU, being constrained by quota, or degrading SLIs.

### 3.1. Measuring CPU Utilization on a Node

With `node_exporter`, `node_cpu_seconds_total` is a counter accumulating CPU time by mode. You can estimate the non-idle CPU ratio:

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
```

The result is the percentage of CPU time not spent in idle mode, averaged across the CPUs of each instance. This is overall utilization; it does not directly indicate whether requests are waiting or being throttled. Pay attention to how the exporter reports modes and how `iowait` is accounted for according to your organization's dashboard standards.

To detect nodes with sustained high CPU utilization, you can combine a threshold with `for`:

```yaml
- alert: NodeCpuUtilizationHigh
  expr: |
    100 * (
      1 - avg by (instance) (
        rate(node_cpu_seconds_total{mode="idle"}[5m])
      )
    ) > 90
  for: 15m
  labels:
    severity: warning
    team: platform
  annotations:
    summary: "Node CPU utilization remains high"
    description: "CPU non-idle time on {{ $labels.instance }} is above 90% for 15 minutes. Check run queue and workload impact."
```

The 90% threshold and 15-minute duration are examples only. Tune them based on node type, workload, batch schedules, and required headroom.

### 3.2. Checking Run Queue and Load

High CPU utilization alongside a growing run queue often indicates work is waiting for CPU. On Linux, `node_exporter` may expose `node_load1`, `node_load5`, and `node_load15`. Load average is not a CPU percentage; it reflects the number of runnable and uninterruptible processes according to how Linux calculates load.

You can compare load against the number of logical CPUs:

```promql
node_load1
/
count by (instance) (node_cpu_seconds_total{mode="idle"})
```

A load-to-CPU ratio greater than 1 can suggest CPU contention, but it must be read alongside workload and process types. I/O wait can also drive load up even when CPUs are not busy computing. Do not use load average alone as proof that an application has run out of CPU.

### 3.3. Container CPU Throttling

In container environments, CPU limits can cause workloads to be throttled even when the node still has overall CPU available. With cAdvisor, two common metrics are `container_cpu_cfs_periods_total` and `container_cpu_cfs_throttled_periods_total`.

The ratio of throttled periods can be estimated as:

```promql
100 *
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{container!=""}[5m])
)
/
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{container!=""}[5m])
)
```

This is the percentage of CFS periods that experienced throttling out of total recorded periods, not the percentage of lost CPU or percentage of slowed requests. Metric names and labels may vary by cAdvisor/kubelet version and scrape configuration; verify them before use.

To evaluate impact, compare throttling with CPU usage relative to limits, request latency, throughput, and queues. High throttling without SLI impact may be a capacity warning for the workload owner; throttling accompanied by rising latency or queue age may require raising severity.

### 3.4. CPU Pressure and Other Limits

Linux Pressure Stall Information (PSI) can report the time workloads spend stalled due to insufficient CPU. If the system exports PSI metrics, monitor `some` and `full` by resource type; metric names depend on the exporter and how they are exposed. PSI helps detect pressure that utilization does not fully capture.

With Kubernetes, check CPU requests/limits, replica counts, node allocatable capacity, pod scheduling, and throttling. Pods stuck in `Pending` due to insufficient CPU capacity are a form of infrastructure impact even when currently running pods remain healthy.

## 4. Memory Alerting: Headroom, Pressure, and OOM

Memory spans multiple layers: node RAM, container working set, runtime heap, and cgroup limits. A single memory usage number may not accurately reflect risk.

### 4.1. Available Memory on a Node

With `node_exporter`, `node_memory_MemAvailable_bytes` estimates how much memory can be allocated to applications without excessive swapping. You can compute the available ratio:

```promql
100 *
node_memory_MemAvailable_bytes
/
node_memory_MemTotal_bytes
```

If the available ratio stays low for a sustained period, check reclaim, swap, major page faults, memory PSI, and OOM events. Do not rely solely on `MemFree`: Linux uses free RAM as reclaimable page cache, so low `MemFree` does not automatically mean the system is out of memory.

### 4.2. Container Memory vs. Limit

With cAdvisor, you can monitor working set relative to the container limit:

```promql
100 *
container_memory_working_set_bytes{container!=""}
/
container_spec_memory_limit_bytes{container!=""}
```

In real deployments, filter out containers without valid limits, metrics with a limit of 0, or system labels that do not represent workloads. If no limit is set or the metric is missing, the ratio may be meaningless. Also inspect `container_memory_usage_bytes`, working set, cache, and cgroup memory events to understand how the runtime measures memory.

A warning alert might trigger when working set exceeds 85% of the limit for 10 minutes; paging alerts should be based on OOMs/restarts, memory pressure, or service impact, not just a single percentage threshold crossing.

### 4.3. OOM Kills and Restarts

An OOM kill is strong evidence that a process was terminated by the system due to memory pressure. In Kubernetes, check container restart counts, termination reason `OOMKilled`, pod events, and logs prior to process termination.

If `kube_pod_container_status_restarts_total` is available, you can track increasing restarts:

```promql
increase(kube_pod_container_status_restarts_total[10m]) > 0
```

This metric only shows that the restart count increased; it does not prove every restart was caused by OOM. Cross-check `last_terminated_reason`, pod events, or dedicated OOM metrics if exposed. OOM alerts on critical workloads may need to page even before request success visibly drops, because repeated restarts can erode headroom and cause cascading disruption.

### 4.4. Memory Pressure and Garbage Collection

Managed-runtime applications can experience long GC pauses, allocation failures, or near-limit heaps before an OOM occurs. Cross-check:

- Heap used vs. heap limit/max heap.
- GC pause duration and GC frequency.
- Allocation rate and promotion rate.
- Container RSS/working set vs. cgroup limit.
- Memory PSI, reclaim, and major page faults on the node.
- Workload latency, error rate, restarts, and throughput.

A heap at 70% can still hit OOM if container working set nears the cgroup limit due to native memory, thread stacks, direct buffers, or sidecars. Conversely, high heap usage for a short period may be normal if GC reclaims it effectively and SLIs remain stable.

## 5. Other Resources to Monitor by Impact

CPU and memory are not the only sources of saturation. A service can still degrade when disk, I/O, network, file descriptors, or connection pools hit their limits.

| Resource | Signals to Monitor | Signs of Impact |
|---|---|---|
| Disk capacity | Available bytes, capacity percentage, and growth rate | Log/database write failures, pod eviction, or read-only application errors |
| Inodes | Available inodes and consumption rate | Unable to create files despite available byte capacity |
| Disk I/O | I/O latency, queue depth, utilization, and await | Requests waiting on reads/writes, rising database latency |
| Network | Throughput, drops, errors, retransmits, and saturation | Timeouts, retries, packet loss, or regional latency |
| File descriptors | Open FDs vs. limit, FD exhaustion errors | Unable to open new sockets or files |
| Connection pool | Active, idle, pending waiters, wait time, and timeouts | Requests waiting for connections, overloaded DB/provider |
| Ephemeral storage | Container writable layer and node ephemeral storage | Pod eviction, log/cache write failures |
| Thread/worker pool | Active threads, queue wait, rejected tasks | Requests rejected or queue age increasing |

For example, a filesystem might have 30% byte capacity left while only 1% of inodes remain. An alert tracking only bytes will miss the risk of failing to create files. Likewise, high disk utilization alone does not prove I/O is causing slowness; examine latency and queue depth alongside affected applications.

## 6. Choosing Alert Scope: Node, Container, or Service

A node-level alert helps the platform team detect infrastructure issues; a container-level alert helps the workload team pinpoint constrained pods; a service-level alert shows overall user impact. These scopes complement one another.

| Scope | Question Answered | Usage |
|---|---|---|
| Node | Which machine or VM is running short on resources? | Detect hot hosts, capacity pools lacking headroom |
| Container/pod | Which workload is hitting limits or experiencing throttling/OOM? | Identify the deployment, pod, or container to investigate |
| Service | Are users being affected? | Connect resource pressure with latency, errors, throughput, and SLOs |
| Cluster/platform | Is overall capacity sufficient for load and scheduling? | Detect multiple Pending pods, low allocatable capacity, or multi-node pressure |

Do not aggregate all pods with an average and conclude the system is healthy. A single pod might serve critical traffic and suffer heavy throttling while other pods sit idle. Use `max`, percentiles, or grouping by service/region depending on the question; keep enough labels for investigation while avoiding unnecessary cardinality.

## 7. Combining Resource Pressure with SLIs/SLOs

To determine severity, combine resource signals with service signals:

- High CPU + rising run queue/throttling + rising p95 latency: strong evidence that CPU is impacting requests.
- Low available memory + rising memory PSI/OOM + rising restarts/error rate: clear memory risk or impact.
- Rising disk I/O latency + rising database query latency: potential I/O bottleneck needing investigation.
- Rising connection pool wait + rising upstream latency and timeouts: requests are being blocked by the pool or dependency.
- High CPU but stable throughput, flat queues, and healthy SLIs: likely a capacity warning rather than a page.

Design guidelines:

1. **Proactive warning:** resource headroom decreases over a sustained period while SLIs remain healthy; create a ticket or notify the owner for capacity planning.
2. **Impact-based page:** resource pressure paired with latency/error/queue breaching thresholds, or repeated OOMs/restarts on a critical workload.
3. **Imminent-risk page:** time-to-exhaustion is shorter than response/remediation time, even if SLIs are still passing.
4. **Incident:** users are experiencing widespread errors or SLO burn exceeds policy; coordinate via incident response procedures.

Do not wait for all SLIs to degrade before paging. Repeated OOMs on a critical service or a volume filling up faster than it can be expanded may require urgent response. Conversely, isolated high utilization does not automatically justify waking the on-call engineer.

## 8. PromQL Examples for Resource Signals

Metrics and labels in examples must be verified against the exact exporter version, `kube-state-metrics`, cAdvisor, and scrape configuration in use. Metric names can differ across environments.

### 8.1. Non-Idle CPU on a Node

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
) > 90
```

This is a utilization condition; add `for` and cross-check load/PSI/SLI before deciding to page.

### 8.2. Container CPU Throttling

```promql
100 *
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{container!=""}[5m])
)
/
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{container!=""}[5m])
)
> 25
```

The 25% threshold illustrates the ratio of throttled periods. Cross-check CPU limits, request latency, and throughput for the same workload.

### 8.3. Low Available Memory on a Node

```promql
100 *
node_memory_MemAvailable_bytes
/
node_memory_MemTotal_bytes
< 10
```

This condition alerts when available memory drops below 10%. Inspect pressure, swap, OOMs, and node type; do not mechanically substitute `MemFree`.

### 8.4. Container Working Set Near Memory Limit

```promql
100 *
container_memory_working_set_bytes{container!=""}
/
container_spec_memory_limit_bytes{container!=""}
> 85
```

This example assumes the limit metric is valid and non-zero. In production rules, filter out system/unlimited containers and aggregate by namespace, workload, or pod as needed.

### 8.5. Low Available Disk

```promql
100 *
node_filesystem_avail_bytes{fstype!="tmpfs", mountpoint!="/run"}
/
node_filesystem_size_bytes{fstype!="tmpfs", mountpoint!="/run"}
< 10
```

Combine absolute remaining capacity, inodes, and growth rate. Exclude virtual filesystems or irrelevant mounts according to your actual environment.

### 8.6. File Descriptors Near Limit

```promql
100 *
process_open_fds
/
process_max_fds
> 85
```

This is the process file descriptor ratio. Confirm the metrics are exposed with matching labels and units; check for `too many open files` errors, socket counts, and upward trends.

## 9. Setting Thresholds by Headroom and Response Time

Thresholds should reflect the time the operations team needs to act before limits cause impact. For a resource with headroom `H` and consumption rate `r`, a simple estimate is:

\[
\text{Time-to-exhaustion} \approx \frac{H}{r}
\]

For example, if a volume has 12 GB remaining and grows by 2 GB per hour, estimated time-to-full is roughly 6 hours at the current rate. If getting approval and expanding the volume takes 4 hours, the safety margin is only 2 hours. The alert needs attention during the current shift even if the application has not yet reported write errors.

When choosing thresholds, consider:

- Minimum headroom required to absorb bursts or failovers.
- Growth/decline rate over a representative window, avoiding forecasts based on a brief spike.
- Time required to receive the alert, verify, approve, and execute remediation.
- Workload SLOs and tolerance for degradation.
- Scaling capabilities, quotas, dependency capacity, and physical limits.
- Batch schedules, deployments, backups, and time-of-day patterns.

Do not apply a single 90% threshold across CPU, memory, and disk as if they meant the same thing. CPU can run steadily at high levels; memory needs headroom for bursts and cache; disk exhaustion depends on growth rate and expansion lead time.

## 10. Example Rule Combining Resource and Impact

A CPU saturation alert rule might require both throttling and elevated latency:

```yaml
groups:
  - name: workload-resource-alerts
    rules:
      - alert: CheckoutCpuPressureAffectingLatency
        expr: |
          (
            100 *
            sum by (namespace, pod) (
              rate(container_cpu_cfs_throttled_periods_total{namespace="production", pod=~"checkout-.*", container!=""}[5m])
            )
            /
            sum by (namespace, pod) (
              rate(container_cpu_cfs_periods_total{namespace="production", pod=~"checkout-.*", container!=""}[5m])
            )
          ) > 25
          and on (namespace, pod)
          checkout_request_latency_p95_seconds > 0.8
        for: 10m
        labels:
          service: checkout
          team: payments
          severity: page
        annotations:
          summary: "CPU throttling is affecting checkout latency"
          description: "Checkout pods show sustained CPU throttling while p95 latency exceeds 800 ms. Check CPU limits, run queue and recent workload changes."
```

This is an illustrative example, not a drop-in rule. Verify that the latency metric has matching `namespace`/`pod` labels, is expressed in seconds, uses a pod regex matching the deployment, and that CFS metrics are present. If the latency metric only has `service`/`region` labels, design an appropriate join or recording rule instead of using `and on` with incompatible labels.

A separate proactive alert can track sustained high throttling without latency impact yet and route a warning to the owner to review CPU requests/limits. When latency or error rate rises, the impact rule can page.

## 11. Triage When CPU or Memory Saturation Occurs

### CPU

1. Confirm the affected node/pod/service and start time.
2. Inspect CPU utilization per core and per container; avoid relying only on cluster-wide averages.
3. Check run queue/load, throttling, PSI, and Pending pods.
4. Correlate request rate, p95/p99 latency, queue age, error rate, and throughput.
5. Break down by release, replica, node, and workload; determine whether one hot pod or the whole service is affected.
6. Check CPU requests/limits, concurrency, batch jobs, and recent changes.
7. Only modify limits/replicas or migrate workloads following approved procedures; assess impact on nodes and dependencies.

### Memory

1. Confirm node available memory and container working set relative to limits.
2. Check memory PSI, reclaim, swap, major faults, GC pauses, and OOM events.
3. Inspect pod restarts, `OOMKilled`, heap/native memory, and growth trends over time.
4. Cross-check latency, error rate, throughput, and affected requests.
5. Isolate the container, release, or workload; determine whether growth is legitimate caching or a leak.
6. Do not raise limits if the node lacks headroom; do not perform broad restarts before understanding impact.
7. Confirm pressure subsides, no new OOMs/restarts occur, and SLIs stabilize after changes.

If node pressure affects multiple services, coordinate between the platform team and workload owners. If only one container is hitting its limit while the node still has capacity, focus on resource requests/limits and application behavior.

## 12. Triage for Other Resources

- **Disk/inode:** identify the mount, remaining bytes, and inodes; locate the growth source by directory or workload; verify retention before cleaning up.
- **I/O:** correlate read/write latency, queue depth, IOPS/throughput, and database latency; identify shared volumes or nodes.
- **Network:** check drops, errors, retransmits, throughput, and latency by region; inspect both ends of the connection before concluding the network is the root cause.
- **File descriptors:** inspect open FDs, process limits, socket states, and file/socket open errors; trace leaks per process.
- **Connection pool:** inspect active/idle connections, pending waiters, wait duration, timeouts, and downstream capacity; do not increase pool limits if the database or provider cannot handle more load.
- **Ephemeral storage:** inspect the container writable layer, logs, image cache, and node eviction; avoid deleting data whose retention is unverified.

For every resource type, document scope, headroom, rate of change, affected workloads, and SLI evidence. Runbooks should clearly separate read-only inspection steps from state-changing actions.

## 13. Impact-Based Severity and Routing Design

| Condition | Suggested Severity | Action |
|---|---|---|
| Short-term high utilization, stable SLIs, headroom intact | No page or dashboard only | Monitor trends |
| Sustained headroom decline, hours/days until exhaustion | Warning/ticket | Assign to owner with due date |
| Sustained throttling/pressure, SLIs degrading, or short time-to-impact | Page per policy | On-call verifies and mitigates |
| Repeated OOMs, pod crashes, filesystem filling before remediation time | Page | Urgent mitigation and owner coordination |
| Multiple services affected or SLO burn exceeds threshold | Incident | Coordinate incident per severity |

Specific severities must follow your organization's matrix. Do not leave a warning alert without an owner; and do not page solely because a utilization metric crosses a threshold without evaluating risk.

## 14. Recovery Criteria

A resource alert should only resolve once measured conditions return to normal territory for a confirmation window. An incident should only be closed after service signals and backlogged work have been verified.

| Resource Type | Evidence of Recovery |
|---|---|
| CPU | Throttling/run queue/PSI drop; latency and throughput stabilize; no Pending pods due to CPU |
| Memory | Available/working set has headroom; pressure and OOM events stop; restarts stop increasing |
| Disk/inode | Sufficient space and inodes; growth rate under control; applications write data successfully |
| I/O | Queue and latency return to baseline; databases or workloads process normally |
| Network | Drops/retransmits subside; connections and request latency stabilize |
| File descriptors | Open FDs have headroom; no more exhaustion errors or abnormal growth trends |
| Connection pool | Waiters and wait times drop; timeouts return to normal; downstream is not overloaded |

If the resource has recovered but SLIs remain degraded, continue investigating the service. If SLIs have stabilized but resource headroom remains too tight, keep a capacity ticket open with an owner and deadline rather than closing out all follow-up work.

## 15. Common Mistakes

- **Paging solely on CPU utilization:** workloads can run at high CPU without impact. Cross-check run queue, throttling, PSI, and SLIs.
- **Using cluster-wide average CPU:** a hot pod or core gets hidden. Inspect per instance/workload and use `max` or appropriate percentiles.
- **Confusing load average with CPU percentage:** load also reflects processes waiting on I/O. Read it alongside CPU count and I/O metrics.
- **Ignoring throttling:** a node can have free CPU while a container is still constrained by quota. Track CFS throttled periods and latency.
- **Using MemFree to alert on low RAM:** page cache is reclaimable. Prefer `MemAvailable` and memory pressure.
- **Looking only at heap:** native memory, sidecars, or page cache can push a cgroup to its limit. Check working set and cgroup metrics.
- **Treating every restart as an OOM:** restarts have many causes. Check termination reasons and pod events.
- **Treating disk bytes as total capacity:** inodes can run out first. Monitor inodes too.
- **Increasing resource limits without checking node/dependency capacity:** this can shift saturation to another layer. Check system-wide headroom.
- **Closing alerts as soon as utilization drops:** SLIs, queues, or backlogged tasks may not have recovered yet. Use impact-based recovery criteria.

## 16. Pre-Launch Checklist for Resource Alerts

- [ ] Distinguished utilization, saturation, pressure, and exhaustion.
- [ ] Verified metric names, units, labels, and exporter sources.
- [ ] CPU alerts check both utilization and run queue/throttling/PSI where appropriate.
- [ ] Memory alerts examine `MemAvailable`, cgroup limits, pressure, and OOM events.
- [ ] Related resources such as disk, inodes, I/O, network, FDs, and pools are considered.
- [ ] Node/container/service/cluster scope matches the required action.
- [ ] Overall averages do not mask hot instances.
- [ ] Correlated with latency, error rate, throughput, queue age, or SLOs.
- [ ] Thresholds and `for` windows are grounded in baselines, headroom, and response time.
- [ ] Warnings have an owner and due date; pages reflect clear impact or imminent risk.
- [ ] Runbook separates read-only inspection steps from mutating actions.
- [ ] Resolve and incident closure criteria verify both resources and service health.
- [ ] Tested short spikes, sustained saturation, OOMs, missing data, and recovery.

### Applied Exercise

A checkout service running on Kubernetes exhibits the following symptoms:

- Average node CPU utilization is 62%.
- Several checkout pods experience 35% CPU throttling over 10 minutes.
- Checkout p95 latency increases from 350 ms to 1.1 seconds.
- Error ratio remains below the alert threshold.
- Pod memory working set is at 70% of limit, with no OOM restarts.

Answer the following:

1. Why does 62% average node CPU not rule out workload CPU saturation?
2. Which metrics should be checked next to confirm the link to latency?
3. What alert severity should be used and which team should receive it?
4. Why should CPU limits not be raised immediately without checking node capacity and scheduling?
5. What criteria confirm the service has recovered?

**Suggested Answer:** Node average CPU can hide pods throttled by cgroup quotas. Inspect throttled periods, CPU usage vs. limits/requests, run queue/PSI, pod placement, request rate, per-pod/endpoint latency, and recent changes. Because p95 latency has risen significantly alongside sustained throttling, this warrants a page or response tier per the organization's matrix routed to the Payments and Platform teams. Before raising limits, check allocatable capacity, requests/limits, pod counts, node pressure, and scheduling capacity to avoid overloading nodes. Recovery requires throttling and latency to return to target ranges, stable throughput, no new errors or queue backlog, and adequate headroom for normal traffic.

## Conclusion

CPU, memory, and resource alerting must reflect saturation and impact rather than a single utilization percentage. Combine headroom, wait time, pressure, throttling, OOMs, and resource limits with latency, error rate, throughput, queue age, and SLOs. Choose node, container, or service scope based on the action needed; keep hot instances visible; base thresholds on response time; and verify recovery at both infrastructure and service layers. That way, alerts enable the on-call team to act on the right workload before resource scarcity turns into a user-facing incident.
