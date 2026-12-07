# Analyzing Resource Utilization, Saturation, and Errors with PromQL

## 1. Operational Problem: CPU Is Not Full, So Why Is the App Still Slow?

A `checkout` service running on Kubernetes sees its p95 HTTP latency jump from 120 ms to 900 ms. The overview dashboard shows node CPU usage at only around 60%, memory with 30% free, and network traffic nowhere near its limit. Yet users still experience slow requests and some requests return HTTP 503.

There are at least four different hypotheses:

- Containers are hitting CPU limits and experiencing **throttling** even though the node still has spare capacity.
- A storage device has a deep I/O queue and high read latency, forcing requests to wait on the database.
- Application thread pools or connection pools are full, causing requests to queue despite low CPU.
- Network errors or downstream dependency failures are triggering retries, prolonging request durations and increasing HTTP 5xx rates.

If an operator looks only at a single "CPU %" box and concludes the system is healthy, they easily miss the real bottleneck. Resources must be evaluated from three angles—**utilization, saturation, and errors**—and correlated with application-level symptoms.

That is the focus of **"Analyzing Resource Utilization, Saturation, and Errors with PromQL"**, part of the **Operational Queries** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module. This lesson connects time-series metric collection, scraping, labels, and PromQL to operational decisions: locating bottlenecks, reading overload signals, building dashboards and alerts, controlling cardinality, and verifying incident root causes.

### After this lesson, you will be able to

1. Use the **USE (Utilization, Saturation, Errors)** method to build checklists for CPU, RAM, storage, network, and application resources.
2. Distinguish a **busy resource** from **queued/waiting work**, and both from **errors that occurred**.
3. Use `rate()`, `sum by()`, `avg by()`, `increase()`, `predict_linear()`, vector matching, and histograms in appropriate situations.
4. Read **Node Exporter**, container/cAdvisor, kube-state-metrics, and application exporter metrics without mixing measurement scopes.
5. Calculate CPU busy %, memory available %, filesystem usage, disk IOPS/latency, network drops/errors, and CPU throttling.
6. Explain why 60% CPU does not rule out saturation and why "90% used RAM" does not automatically mean memory exhaustion.
7. Combine USE with **RED (Rate, Errors, Duration)** to investigate user-facing symptoms.
8. Build an evidence-based diagnostic workflow and alerts that avoid false positives and silent no-data failures.
9. Practice with `node_exporter` in a lab or synthetic dataset without putting dangerous load on systems.

## 2. The USE Method: Three Questions for Every Resource

USE is a performance analysis methodology popularized by Brendan Gregg: for **every resource**, ask about **Utilization**, **Saturation**, and **Errors**. It is a checklist for spotting system bottlenecks, not a specific Prometheus metric or built-in feature.

| Perspective | Question to answer | Examples |
| --- | --- | --- |
| **Utilization** | How busy or consumed is the resource relative to capacity? | CPU busy %, available RAM, disk busy time, NIC throughput |
| **Saturation** | Is work waiting to be served, delayed, or rejected due to capacity limits? | CPU run queue, CPU PSI, disk I/O queue, cgroup CPU throttling, connection pool pending |
| **Errors** | How many operations failed or were dropped? | Network RX/TX errors, packet drops, OOM kills, disk I/O errors, allocation failures |

```mermaid
flowchart LR
    R["A resource<br/>CPU / RAM / Disk / Network / Pool"] --> U["Utilization<br/>How busy is it?"]
    R --> S["Saturation<br/>Is work waiting?"]
    R --> E["Errors<br/>Any failures or losses?"]
    U --> D["Analyze alongside workload, time, and SLO context"]
    S --> D
    E --> D
```

### 2.1. High CPU busy is not necessarily a bottleneck

CPU busy at 85% indicates heavy usage, but if request latency is low, run queues are flat, and no throttling occurs, it is not enough to declare an incident. For CPU-bound workloads, 85% busy can be normal or near a scaling threshold depending on SLOs.

### 2.2. Saturation can appear even when average utilization is low

A container limited to 0.5 CPU on a 16-core node can throttle heavily while node-wide CPU busy is only 20%. Likewise, a single disk can saturate even though total storage capacity remains plentiful.

**Rule:** keep resource scope consistent—node, device, container, process, pool, or service. Never use node-wide CPU% to dismiss saturation inside a single container.

### 2.3. Errors can silently inflate latency

Network packet drops cause retransmissions, storage I/O errors trigger retries, and pool timeouts return HTTP 503. Traffic or utilization does not always spike noticeably across every failure mode. Every resource therefore needs at least one **error** signal—or an explicit note that no exporter captures that error class.

### 2.4. USE does not replace RED

RED is typically used to observe a **service**:

- **Rate:** how many requests per second?
- **Errors:** how many requests fail?
- **Duration:** how long does processing take?

USE focuses on **the resources supplying capacity** to that service. The strongest workflow combines them:

1. RED identifies symptoms and when users began experiencing impact.
2. USE narrows down which resource is busy, queued, or erroring.
3. Logs, traces, profiling, and system inspection verify the cause.
4. After remediation, RED confirms real user-facing SLOs recovered.

## 3. Inventorying Resources Before Writing Queries

"CPU utilization" means different things depending on what is measured. Map out the layers on the request path first.

```mermaid
flowchart TD
    C["Client / Ingress"] --> A["Spring Boot app / service"]
    A --> P["Worker threads / CPU quota"]
    A --> DB["Database / disk I/O"]
    A --> CACHE["Redis / cache / connection pool"]
    A --> N["Network path"]
    P --> H["Host / VM / Kubernetes node"]
    DB --> H
    N --> H
    H --> D["CPU / Memory / Block devices / NIC"]
```

| Scope | Typical subjects | Common metric sources |
| --- | --- | --- |
| Host/Linux VM | CPU cores, RAM, filesystems, block devices, NICs | Node Exporter |
| Container/cgroup | CPU usage/quota, throttling, working set, restarts | cAdvisor/kubelet metrics |
| Kubernetes objects | Requests/limits, Pod state, Node conditions | kube-state-metrics |
| Process/JVM | Process CPU, heap, GC, threads | `process_*`, Micrometer, JMX |
| HTTP service | RPS, 5xx errors, latency | Application, ingress, service mesh |
| Database/pool | Connections in use/pending, query errors, waits | Specialized exporters or Micrometer |
| Prometheus itself | Scrape duration, samples, active targets, TSDB head | Self-generated and self-scraped metrics |

**Do not assume every metric exists.** Exporter versions, OS kernels, permissions, enabled collectors, Kubernetes distributions, and metric relabeling can omit metrics. Always inspect actual names/types on `/metrics` and in the Prometheus expression browser.

### 3.1. Labels must stay meaningful end-to-end

- `job`: scrape group, not necessarily the business service name.
- `instance`: usually the target address, not guaranteed unique across clusters or behind load balancers.
- `cluster`, `namespace`, `node`, `pod`, `container`: topology dimensions, if actually present on the metrics.
- `device`: disk or NIC; multiple names can refer to the same backing resource.
- `mountpoint` and `fstype`: distinguish filesystems.
- `service`: logical name attached by the organization to targets/metrics; not emitted by default on Node Exporter.

When bringing `sum by(instance)` into multi-cluster production, consider adding `cluster` to target labels. Only use `on(cluster,...)` if both join sides carry consistent `cluster` labels; Prometheus external labels do not automatically appear as local labels on series when querying inside that same server.

## 4. Non-Negotiable PromQL Rules

### 4.1. Counters use rate(), gauges use current values

| Type | Example | Appropriate operation |
| --- | --- | --- |
| Cumulative counter | `node_cpu_seconds_total` | `rate(...[5m])`, `increase(...[1h])` |
| Error event counter | `node_network_receive_errs_total` | `rate`/`increase` |
| Point-in-time gauge | `node_memory_MemAvailable_bytes` | Instant value, `avg_over_time`, `min_over_time` |
| Queue depth gauge | `node_disk_io_now` | Instant query or `avg_over_time(...[5m])` |
| System load gauge | `node_load1` | Instant query; normalize by cores when interpreting |
| Classic histogram buckets | `http_request_duration_seconds_bucket` | `rate` per bucket, `sum by(le)`, `histogram_quantile` |

Do not call `rate()` on `node_memory_MemAvailable_bytes` or `node_load1` as a utilization calculation. And do not treat raw `node_network_receive_bytes_total` as bytes/s without taking a rate.

### 4.2. Rate first, aggregate second

A container or host can restart, resetting counters to 0. For counters across devices/instances:

```promql
sum by (instance) (
  rate(node_network_receive_bytes_total[5m])
)
```

This is a sound pattern: handle resets per series first, then aggregate. Never sum raw counters from multiple sources before taking a rate, as one source's reset can be masked.

### 4.3. Units are part of the measurement

| Quantity | Base unit | Common conversion |
| --- | --- | --- |
| CPU seconds/s | "CPU cores in use" when summing CPU execution time | `rate(cpu_seconds_total[5m])` |
| Bytes/s | Host-side bandwidth | Multiply by `8` for bits/s |
| Seconds/I/O | Average disk operation latency | Multiply by `1000` → ms/I/O |
| 0–1 ratio | Utilization/ratio | Multiply by `100` → % |
| Free bytes | Memory/filesystem capacity | Divide by `1024^3` → GiB |
| Events/s | Error rate | Multiply by `60` → errors/minute |
| Count in range | Cumulative events | `increase(counter[1h])`, accounting for interpolation |

Common mistake: multiplying by 100 twice when Grafana already uses Percent (0–1), or setting a bytes/s display unit on a calculation producing bits/s.

### 4.4. Missing series does not equal zero

If a target is dropped by `relabel_configs`, a collector lacks support for a metric, or scraping stops, series vanish from instant queries. Never apply `or vector(0)` blindly to "cover up" no-data: it makes dashboards and alerts look healthy when monitoring is actually broken.

Start with:

```promql
up{job="node"}
```

Check Targets and `/api/v1/targets`, then interpret USE metrics. `up=1` proves only that scraping succeeded; it **does not** prove every collector or critical metric is producing data.

### 4.5. Pick a range matching your scrape interval

With `scrape_interval=15s`, a `[5m]` window typically holds enough samples for a relatively stable rate. `[30s]` can be noisy, sparse, or drop series if scrapes are missed. `[30m]` is smoother but hides brief saturation and reacts slowly.

In Grafana, datasource-provided rate interval variables can be used, though you should inspect the effective window. Grafana's `step`/refresh **does not change** scrape frequency.

## 5. Host CPU: Utilization

Node Exporter on Linux typically emits `node_cpu_seconds_total{cpu="0",mode="idle"}` along with modes like `user`, `system`, `iowait`, and `steal`.

This metric is a **cumulative CPU-time counter in seconds**. For example, a core spending 0.2 seconds idle per wall-clock second has an idle rate near 0.2. Across multiple cores, aggregate properly.

### 5.1. Average host CPU busy fraction

```promql
1 -
avg by (instance) (
  rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
```

To display as a percentage:

```promql
100 * (
  1 -
  avg by (instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

Suppose a host has 4 cores with idle rates of 0.1, 0.2, 0.4, and 0.5:

```text
Average idle fraction = (0.1 + 0.2 + 0.4 + 0.5) / 4 = 0.30
Busy fraction = 1 - 0.30 = 0.70
CPU busy = 70%
```

This estimates **non-idle time** on the host, not a container's CPU quota usage. It also lumps all non-idle modes together; to distinguish active CPU execution from I/O waits, inspect individual modes.

### 5.2. Inspecting the share of each CPU mode

```promql
100 *
avg by (instance, mode) (
  rate(node_cpu_seconds_total{job="node"}[5m])
)
```

If `iowait` climbs, tasks may be waiting on I/O; do not conclude "CPU is working at 100%" from `1-idle` alone. `iowait` reflects idle CPU time while tasks wait on I/O per kernel accounting, not total disk latency.

### 5.3. Logical CPU count per host

```promql
count by (instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

Each logical CPU normally has one `mode="idle"` series. The result is the number of logical CPUs observed by Node Exporter, **not by default a container's CPU quota**.

### 5.4. CPU execution cores, not %

Another question: "How many CPU cores on average is the host using for user + system work?"

```promql
sum by (instance) (
  rate(node_cpu_seconds_total{
    job="node",
    mode=~"user|system"
  }[5m])
)
```

The result is core-seconds/second (approximately cores) across those two modes. It excludes other CPU time modes and can differ from `1-idle`. Never compare `2.8 cores` directly against an `80%` threshold without normalizing by host capacity.

## 6. Host CPU: Saturation

**CPU saturation** describes runnable work wanting CPU time and not getting served promptly. High busy % can correlate with saturation, yet they are not the same concept.

### 6.1. Load average per logical CPU

Linux Node Exporter usually provides `node_load1`, `node_load5`, and `node_load15`.

```promql
node_load1{job="node"}
/ on(instance)
count by (instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

`on(instance)` is required here: `node_load1` still carries `job`, whereas `count by(instance)` dropped `job`. Omitting `on(instance)` causes default vector matching to find no pairs and return empty. In multi-cluster environments or setups where instance names collide, standardize identifiers and use a broader key (like `cluster,instance`) on both sides rather than merging distinct hosts.

The result is **1-minute load average / logical CPU count**, a screening signal:

| Load1/cores | Initial interpretation |
| ---: | --- |
| 0.25 | Low average load relative to cores |
| ~1.0 | Load roughly matches logical CPU count |
| 2.0 | Load is double the core count; investigate queueing |

**Limitation:** Linux load average counts both runnable tasks and uninterruptible sleep tasks (often I/O-related). Thus `load1/cores > 1` **does not prove** the CPU queue is the bottleneck; it could be disk I/O, cgroup limits, or other activity. It is also a time average, not a direct measurement of scheduler latency.

### 6.2. Linux Pressure Stall Information (PSI) for CPU

On kernels and Node Exporter configs with PSI enabled, you may see:

```promql
100 *
rate(node_pressure_cpu_waiting_seconds_total{job="node"}[5m])
```

This is the percentage of time in the window that workloads experienced **"some" CPU pressure** per PSI, not CPU busy % and not slow-request percentage.

For example, `15%` suggests noticeable CPU contention during the window. Check CPU busy, quota throttling, run queue, and app latency together before concluding.

If the metric is absent, the kernel may lack PSI, the collector may be disabled, or the exporter may lack access. **Do not interpret an empty vector as PSI=0%.**

### 6.3. Combining two signals

An illustrative investigative expression:

```promql
(
  100 * (
    1 - avg by (instance) (
      rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
    )
  ) > 85
)
and on(instance)
(
  node_load1{job="node"}
  / on(instance)
  count by(instance) (
    node_cpu_seconds_total{job="node",mode="idle"}
  ) > 1
)
```

This selects hosts with both high busy % **and** `load/cores > 1`. Still, this is an investigation filter, not the sole definition of CPU saturation. A host with high I/O-bound load requires checking disk and PSI to avoid misdiagnosis.

## 7. Container CPU: Quotas and Throttling Differ from Host CPU%

A Pod runs with a 500m (0.5 core) CPU limit on a 16-core node. It can be throttled whenever it tries to exceed its quota, even with 10 idle cores on the host.

cAdvisor/kubelet metrics can include:

- `container_cpu_usage_seconds_total`: container CPU execution time.
- `container_cpu_cfs_periods_total`: elapsed CFS periods observed.
- `container_cpu_cfs_throttled_periods_total`: periods experiencing throttling.
- `container_cpu_cfs_throttled_seconds_total`: throttled duration per cgroup/collector semantics.

Whether each metric appears depends on cgroup version, container runtime, Kubernetes/kubelet, and enabled collectors.

### 7.1. CPU cores used by a container

```promql
sum by(namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    container!="",
    container!="POD",
    pod!=""
  }[5m])
)
```

A result of `0.42` means the container used roughly `0.42 CPU cores` on average over the window—not "42% of node CPU" and not yet enough to tell what percentage of its quota that represents.

### 7.2. Ratio of CFS periods throttled

```promql
100 *
sum by(namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    container!="",
    pod!=""
  }[5m])
)
/
sum by(namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{
    container!="",
    pod!=""
  }[5m])
)
```

For instance, 40% means roughly 40% of **scheduling periods** experienced throttling—**not** 40% of CPU time lost and not 40% of requests slowed. It signals quota-level contention.

If the denominator is 0 or the metric is absent, do not manufacture a fake percentage that hides no-data errors.

### 7.3. CPU usage / declared CPU limit

When kube-state-metrics provides limit metrics with matching labels and units:

```promql
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    container!="",
    container!="POD",
    pod!=""
  }[5m])
)
/
on(namespace, pod, container)
max by(namespace, pod, container) (
  kube_pod_container_resource_limits{
    resource="cpu",
    unit="core"
  } > 0
)
```

This yields utilization relative to the container's **declared CPU limit**. `> 0` filters out zero limits in the illustrative source. Both cAdvisor and kube-state-metrics must share matching `namespace,pod,container` labels; in multi-cluster setups, include consistent `cluster` labels on both sides and in the join key.

**Warning:** a container without a CPU limit set may have no matching series; never interpret an empty result as 0% CPU. Also, CPU requests are **not** CPU limits; never swap the two.

### 7.4. Separating container utilization from saturation

| Signal | Question it helps answer |
| --- | --- |
| Usage / CPU limit | What fraction of its capped CPU capacity is the container using? |
| Throttled periods ratio | How many CFS periods hit the CPU cap? |
| CPU PSI or run queue (if available) | Is work waiting for CPU? |
| RPS, p95 latency, errors | Are users feeling the impact? |

A container at 70% usage/limit with a high throttled-period ratio still warrants investigating short bursts hitting the quota. Five-minute averages can hide spikes within individual CFS periods.

## 8. Host Memory: Evaluate Available Memory, Not Just "Used"

On Linux, memory held in the page cache can be reclaimed when applications need it. Looking solely at `MemTotal - MemFree` can make RAM look full even when plenty of reclaimable memory remains.

Node Exporter typically provides:

- `node_memory_MemTotal_bytes`.
- `node_memory_MemAvailable_bytes`.
- `node_memory_MemFree_bytes`, `node_memory_Cached_bytes`, and other components.

### 8.1. Memory usage percentage based on MemAvailable

```promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{job="node"}
  /
  node_memory_MemTotal_bytes{job="node"}
)
```

With 32 GiB total and 8 GiB available:

```text
Estimated used/unavailable = (32 - 8) / 32 × 100 = 75%
Available fraction = 8 / 32 × 100 = 25%
```

This is the fraction **no longer readily available** per kernel estimates, not the bytes held by a single process or container.

### 8.2. How many GiB of memory remain available?

```promql
node_memory_MemAvailable_bytes{job="node"}
/ 1024 / 1024 / 1024
```

The result is in GiB. When assessing risk, pair **percentage** with **absolute bytes**: 10% RAM on a 512 GiB host is completely different from 10% on a 2 GiB VM.

### 8.3. Tracking dips in available memory over time

```promql
min_over_time(
  node_memory_MemAvailable_bytes{job="node"}[30m]
)
/ 1024 / 1024 / 1024
```

`min_over_time` reveals the lowest available level in the window, useful for spotting brief memory pressure dips missed by instant graphs. This is a **gauge** function, not a counter rate.

## 9. Memory Saturation and Errors: PSI, Page Faults, OOM

High RAM utilization **is not enough** to prove memory exhaustion. Look for evidence of stalls, paging, reclamation, or OOMs.

### 9.1. Memory pressure from PSI

If Node Exporter supports Linux PSI:

```promql
100 *
rate(node_pressure_memory_waiting_seconds_total{
  job="node"
}[5m])
```

This approximates the percentage of time tasks stalled due to memory pressure ("some") per PSI. If it rises alongside p95 latency and page faults, the memory-shortage hypothesis is strengthened.

To see periods when **all** relevant non-idle tasks stalled on memory, some kernels/exporters expose `node_pressure_memory_stalled_seconds_total` ("full"). Do not query it without verifying it actually exists.

### 9.2. Major page fault rate

```promql
rate(node_vmstat_pgmajfault{job="node"}[5m])
```

`node_vmstat_pgmajfault` is typically a counter collected from Linux VM statistics; `rate` yields major faults/second. Not every major fault implies swapping, nor does every fault mean a failed request. Interpret alongside page cache, workload, and disk I/O.

### 9.3. Container memory working set

```promql
sum by(namespace, pod, container) (
  container_memory_working_set_bytes{
    container!="",
    container!="POD",
    pod!=""
  }
)
```

This is cAdvisor's working-set estimate for the container—neither an exact copy of RSS nor strictly "bytes before OOM." It may include different reclaimable components depending on kernel and cgroup version.

To compare against the container's declared memory limit:

```promql
sum by(namespace, pod, container) (
  container_memory_working_set_bytes{
    container!="",
    container!="POD",
    pod!=""
  }
)
/
on(namespace, pod, container)
max by(namespace, pod, container) (
  kube_pod_container_resource_limits{
    resource="memory",
    unit="byte"
  } > 0
)
```

Check units, labels, metric availability, and real limits. When a container sets no memory limit, the expression returns no series; never treat that as 0% or "zero risk."

### 9.4. OOMKilled is an error outcome, not a utilization ratio

kube-state-metrics may expose:

```promql
kube_pod_container_status_last_terminated_reason{
  reason="OOMKilled"
} == 1
```

This series shows the **reason for the last termination** per exporter semantics; it is not a counter of OOMs in the last 5 minutes. Pods/containers that have never terminated may have no series. For **restart counts**, use the dedicated restart counter and cross-check termination reasons, events, and logs:

```promql
increase(
  kube_pod_container_status_restarts_total[1h]
)
```

Do not blame every restart on OOM: restarts can stem from crashes, liveness failures, rollouts, or other causes.

## 10. Filesystem: Space Consumed and Exhaustion Risk

Filesystem capacity is utilization of **storage space**, distinct from disk I/O busy time.

Node Exporter typically provides:

- `node_filesystem_size_bytes`: total filesystem capacity.
- `node_filesystem_avail_bytes`: bytes available to non-root users.
- `node_filesystem_free_bytes`: free bytes, potentially including root-reserved space.
- `node_filesystem_files`, `node_filesystem_files_free`: inode counts when supported.
- `node_filesystem_readonly`: read-only state.
- `node_filesystem_device_error`: error while collecting filesystem stats (not physical read/write error total).

### 10.1. Unavailable space percentage

```promql
100 * (
  1 -
  node_filesystem_avail_bytes{
    job="node",
    fstype!~"tmpfs|overlay|squashfs"
  }
  /
  node_filesystem_size_bytes{
    job="node",
    fstype!~"tmpfs|overlay|squashfs"
  }
)
```

Results break down by labels like `instance,device,mountpoint,fstype`. This ratio describes the portion **unavailable to non-root users**, which can include reserved blocks rather than equaling exact file bytes stored.

The `fstype` filter above is **illustrative only**. In Kubernetes/VMs, other virtual or temporary filesystems/mountpoints may need exclusion per your actual topology. Never copy the regex without inspecting existing `node_filesystem_*` series.

### 10.2. Available GiB and absolute capacity checks

```promql
node_filesystem_avail_bytes{
  job="node",
  mountpoint="/"
} / 1024^3
```

In PromQL, `^` performs exponentiation, so `1024^3` converts to GiB. If a host has multiple mountpoints or root is not where data lives, select the filesystem matching your application/data path.

### 10.3. Inode exhaustion

A filesystem can still have plenty of free bytes yet run out of inodes due to millions of tiny files.

```promql
100 * (
  1 -
  node_filesystem_files_free{job="node"}
  /
  node_filesystem_files{job="node"}
)
```

This metric may not apply to every filesystem type; verify a positive denominator and valid inode accounting before turning it into an alert.

### 10.4. Read-only filesystems and exporter stat errors

```promql
node_filesystem_readonly{job="node"} == 1
```

```promql
node_filesystem_device_error{job="node"} == 1
```

`node_filesystem_device_error` usually indicates the exporter had trouble reading filesystem stats, **not** a kernel counter of physical I/O errors. A filesystem remounting read-only can signal severe I/O errors, though you should confirm via kernel logs, hardware telemetry, and mount context.

## 11. Forecasting Space Exhaustion: predict_linear Has Limits

A linear forecast of available bytes 24 hours ahead:

```promql
predict_linear(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint="/data"
  }[6h],
  24 * 3600
)
```

If the forecast drops below 0, the current linear trend implies a risk of filling up within 24 hours:

```promql
predict_linear(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint="/data"
  }[6h],
  24 * 3600
) < 0
```

`predict_linear` runs linear regression on a **gauge** and needs enough samples in the range. It **cannot** accurately predict batch bursts, cleanups, compaction, log rotation, filesystem expansion, or workload shifts.

### 11.1. Never rely on forecasts alone

When building capacity alerts, combine:

- Current available space in both GiB and percentage.
- Whether the consumption rate is steady over time.
- Forecast horizon and autoscaling/retention controls.
- Critical mountpoints and safe cleanup procedures.
- Scrape availability and read-only status.

A filesystem at 2% available that has stayed steady for years needs a different policy from one at 40% available losing 10 GiB/hour.

## 12. Disk I/O: Capacity Differs from Utilization and Saturation

**Full disk** and **disk I/O bottleneck** are two separate problems:

- Filesystem utilization: how many bytes/inodes remain?
- Block-device utilization: how much time is the device spending doing I/O?
- Saturation: is there queuing or rising I/O completion time?
- Errors: are operations failing, timing out, retrying, or hitting device faults?

From Linux diskstats, Node Exporter typically exposes:

| Metric | Type | Question |
| --- | --- | --- |
| `node_disk_read_bytes_total` | Counter | How many bytes read? |
| `node_disk_written_bytes_total` | Counter | How many bytes written? |
| `node_disk_reads_completed_total` | Counter | How many read operations completed? |
| `node_disk_writes_completed_total` | Counter | How many write operations completed? |
| `node_disk_read_time_seconds_total` | Counter | Total time recorded for read operations |
| `node_disk_write_time_seconds_total` | Counter | Total time recorded for write operations |
| `node_disk_io_time_seconds_total` | Counter | Time the device was recorded as having I/O |
| `node_disk_io_time_weighted_seconds_total` | Counter | Weighted time by I/Os in progress |
| `node_disk_io_now` | Gauge | Number of I/Os currently in progress at scrape time |

Device names like `sda`, `nvme0n1`, `dm-0`, and partitions can refer to stacked storage layers. Never carelessly run `sum by(instance)` across all devices, or you will double-count I/O across device-mapper volumes, partitions, and backing disks.

### 12.1. Disk throughput in bytes/s

```promql
rate(node_disk_read_bytes_total{
  job="node",
  device="nvme0n1"
}[5m])
```

```promql
rate(node_disk_written_bytes_total{
  job="node",
  device="nvme0n1"
}[5m])
```

Units are bytes/second; divide by `1024^2` to display MiB/s. High throughput **alone does not mean the device is saturated** if headroom remains and latency stays low.

### 12.2. Disk IOPS

```promql
rate(node_disk_reads_completed_total{
  job="node",
  device="nvme0n1"
}[5m])
+
rate(node_disk_writes_completed_total{
  job="node",
  device="nvme0n1"
}[5m])
```

The two series match when they share `instance,job,device` labels. This measures **operations/second**, not HTTP requests/second or byte throughput.

### 12.3. Disk busy fraction

```promql
100 *
rate(node_disk_io_time_seconds_total{
  job="node",
  device="nvme0n1"
}[5m])
```

Values near 100% show the device continuously had active I/O recorded. However, on NVMe/multi-queue devices, RAID arrays, virtual disks, high-concurrency disks, and modern kernel accounting, %busy **does not directly measure maximum capacity usage** or mean "the disk can handle 0% more requests."

### 12.4. Average queue depth

```promql
rate(node_disk_io_time_weighted_seconds_total{
  job="node",
  device="nvme0n1"
}[5m])
```

Per weighted I/O time semantics, this approximates the **average number of active I/Os** during the window. It reflects in-flight I/Os without separating queued waiting work from actively served operations.

When busy fraction is high **and** in-flight I/O and latency rise together, the storage bottleneck hypothesis is far stronger than from any single metric alone.

## 13. Disk Latency: Average Time per I/O

Estimating read operation duration:

```promql
1000 *
rate(node_disk_read_time_seconds_total{
  job="node",
  device="nvme0n1"
}[5m])
/
rate(node_disk_reads_completed_total{
  job="node",
  device="nvme0n1"
}[5m])
```

The result is **milliseconds/read operation** (per Linux diskstats definition). Division is meaningful when read IOPS is positive; with zero reads in the window, you hit divide-by-zero or undefined results.

Similarly for writes:

```promql
1000 *
rate(node_disk_write_time_seconds_total{
  job="node",
  device="nvme0n1"
}[5m])
/
rate(node_disk_writes_completed_total{
  job="node",
  device="nvme0n1"
}[5m])
```

### 13.1. Reading latency in workload context

Suppose read latency jumps from 2 ms to 50 ms, `node_disk_io_time_weighted_seconds_total` climbs rapidly, and API p95 latency rises. This supports an I/O bottleneck hypothesis, yet check:

- Is it the same disk/mountpoint holding the workload's data?
- Is I/O being throttled by cloud volume IOPS/throughput quotas?
- Are requests actually waiting on database/storage or on network/pools?
- Is a backup, compaction, snapshot, or batch import running?
- Does OS-level disk latency from the exporter match the application's scope?

### 13.2. Disk hardware errors require other exporters when needed

Node Exporter diskstats usually gives utilization, throughput, and I/O timings; it **does not guarantee** a total hardware-error counter for every device. When checking disk/media errors, use kernel logs, SMART/NVMe telemetry, cloud volume status, or a specialized exporter for your hardware.

Do not mistake `node_filesystem_device_error` for physical I/O error counts; that signals collector errors reading **filesystem stats**.

## 14. Network: Utilization, Drops, Errors, and Retransmissions

Network is a common bottleneck source, yet "network utilization" also requires a denominator of **effective link bandwidth**. Knowing bytes/s alone cannot tell you what percentage of the link a NIC is consuming.

Node Exporter typically provides:

- `node_network_receive_bytes_total` and `node_network_transmit_bytes_total`.
- `node_network_receive_packets_total` and `node_network_transmit_packets_total`.
- `node_network_receive_errs_total` and `node_network_transmit_errs_total`.
- `node_network_receive_drop_total` and `node_network_transmit_drop_total`.
- TCP metrics such as `node_netstat_Tcp_RetransSegs` depending on collector/OS.

### 14.1. RX/TX bytes/s and bits/s

```promql
rate(node_network_receive_bytes_total{
  job="node",
  device="eth0"
}[5m])
```

Units are bytes/s. For bits/s:

```promql
8 *
rate(node_network_receive_bytes_total{
  job="node",
  device="eth0"
}[5m])
```

On a 1 Gbit/s link, **only once you know and verify the actual interface speed** can you estimate utilization:

```text
NIC utilization fraction ≈ measured bits/s / effective link bits/s
```

If RX throughput is 125 MB/s on a 1 Gbit/s link, most physical bandwidth may be consumed; actual capacity also depends on protocol overhead, bonding, duplex, virtual NICs, rate limits, and shared paths.

### 14.2. Network errors/second

```promql
sum by(instance, device) (
  rate(node_network_receive_errs_total{
    job="node",
    device!="lo"
  }[5m])
)
```

### 14.3. Packet drop rate

```promql
sum by(instance, device) (
  rate(node_network_receive_drop_total{
    job="node",
    device!="lo"
  }[5m])
)
```

Units are packets/second. Occasional packet drops can reflect data-path or collector semantics; check each NIC's baseline and whether spikes align with app errors. Never treat every drop as the cause of HTTP 5xxs.

### 14.4. RX error ratio relative to packet rate

```promql
rate(node_network_receive_errs_total{
  job="node",
  device="eth0"
}[5m])
/
rate(node_network_receive_packets_total{
  job="node",
  device="eth0"
}[5m])
```

This ratio is valid when packet rate is positive. With zero packets, division returns `NaN`/`Inf`; do not "prettify" it with `clamp_min(...,1)` without understanding the distortion at very low traffic.

### 14.5. TCP retransmissions

```promql
rate(node_netstat_Tcp_RetransSegs{
  job="node"
}[5m])
```

The result is retransmitted TCP segments/s from kernel stats; **it does not automatically map to failed HTTP request rate**. Retransmissions can rise during packet loss, congestion, high latency, or unstable links.

Also inspect NIC drops/errors, round-trip time at app/ingress, and logs/traces. With Kubernetes overlays and virtual NICs, verify which device actually carries your workload's traffic.

## 15. Application Resource Saturation: Pools, Queues, JVM

Node CPU/RAM/disk can look fine while a **logical resource** inside the service is exhausted:

- Request worker thread pool has almost no idle threads left.
- Database connection pool has exhausted all connections.
- Worker queue is building a backlog.
- Kafka consumer lag is growing; batches process slower than publish rate.
- Long GC pauses stall request processing.
- Semaphores or rate limiters are rejecting incoming requests.

### 15.1. Applying USE to a connection pool

Suppose an application instruments:

```text
app_db_pool_connections_active{pool="orders"} 20
app_db_pool_connections_max{pool="orders"} 20
app_db_pool_pending_requests{pool="orders"} 14
app_db_pool_acquire_timeouts_total{pool="orders"} 5
```

These are **hypothetical metrics** for explaining semantics; not required names across all JDBC/HikariCP exporters.

Utilization:

```promql
100 *
app_db_pool_connections_active
/
app_db_pool_connections_max
```

Saturation:

```promql
app_db_pool_pending_requests
```

Errors:

```promql
rate(app_db_pool_acquire_timeouts_total[5m])
```

If active=max, pending climbs, and timeout rate > 0, that is strong evidence of a pool bottleneck even at 30% host CPU.

### 15.2. In Spring Boot/Micrometer

HikariCP, Tomcat, JVM, and thread pool metrics may appear under meters such as `hikaricp.connections.active`, `hikaricp.connections.pending`, `jvm.threads.live`, and `jvm.gc.pause` depending on dependencies, framework, and auto-configuration.

Prometheus-exported names are normalized (dots converted to underscores plus units/suffixes); **always inspect `/actuator/prometheus`** before querying. Do not treat `jvm_threads_live_threads` alone as thread saturation without knowing thread limits and queue latency.

### 15.3. Defining "errors" appropriately per resource

For a connection pool, errors may be acquisition timeouts. For a queue, errors may be rejected tasks. For a cache, errors may be backend unreachable—**a cache miss is not automatically an error**, as it is a valid lookup outcome signaling lower cache efficiency.

USE is a questioning framework; metrics must fit each resource's semantics.

## 16. Pairing USE with RED to Pinpoint Root Causes

Suppose Spring Boot exposes classic histograms and HTTP counters with `service` and `status` labels.

### 16.1. Request rate (RED — Rate)

```promql
sum by(service) (
  rate(http_requests_total[5m])
)
```

### 16.2. HTTP 5xx ratio (RED — Errors)

```promql
sum by(service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by(service) (
  rate(http_requests_total[5m])
)
```

If the metric uses `code` instead of `status`, match the real exposition. Avoid zero denominators or zero-traffic distortion; never equate no-data with a 0% error rate.

### 16.3. P95 duration (RED — Duration)

```promql
histogram_quantile(
  0.95,
  sum by(service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

For **classic histograms**, keep `le` when aggregating buckets. Native histograms use different syntax and sample types; use the form matching your actual data source.

### 16.4. Aligning views by timestamp

Illustrative scenario:

| Timestamp | Checkout RED | Observed USE | Hypothesis |
| --- | --- | --- | --- |
| 10:00 | 150 RPS, p95 120ms, 5xx 0.1% | CPU 45%, PSI low, disk latency 2ms | System healthy |
| 10:05 | 200 RPS, p95 400ms, 5xx 0.2% | Host CPU 60%, container throttling 35% | CPU quota may be capping |
| 10:10 | 200 RPS, p95 900ms, 5xx 2% | DB pool pending 20, disk read latency 40ms | Pool/DB I/O bottleneck |
| 10:15 | 180 RPS, p95 750ms, 5xx 6% | Network retransmissions rising, dependency timeouts | Possible network/dependency failure |

This is a **simulated table for analytical practice**, not data from a real incident. Verify that metrics measure the exact nodes/containers/instances serving requests, and confirm with logs/traces before concluding.

## 17. Detailed Case Study: 60% CPU Yet Rising Latency

A service runs 4 replicas on a 16-core node, each container limited to 500m CPU.

Simulated data over the same 5-minute window:

| Metric | Value |
| --- | ---: |
| Node CPU busy | 60% |
| Node load1 / 16 cores | 0.4 |
| Pod CPU usage | 0.43 cores/container |
| Container CPU limit | 0.5 cores/container |
| CFS throttled periods ratio | 38% |
| Node available memory | 28% |
| Node memory PSI some | 0.1% |
| Disk busy | 20% |
| HTTP p95 | 850ms, up from 120ms |
| HTTP 5xx rate | 0.2%, not yet spiking |

### 17.1. Reading the data through USE

- **Node CPU utilization** is only 60%; no evidence the node is out of CPU.
- **Container CPU utilization/limit** is `0.43 / 0.5 = 86%`.
- **Quota-level CPU saturation**: 38% of CFS periods throttled, showing the container frequently hits its CPU cap during short bursts.
- **RAM and storage** show no clear pressure from these figures.
- **RED latency** surged while errors remain low: the system is slowing down before failing.

**Primary hypothesis:** container CPU quota/throttling is contributing to latency, not overall host CPU exhaustion.

### 17.2. Verify, don't just "raise the limit and declare victory"

Reasonable steps:

1. Verify whether throttling rate and p95 jumped simultaneously on those exact Pods.
2. Compare against a similar unthrottled Pod or a baseline load window.
3. Check for GC pauses, thread pool queues, or synchronous downstream waits in the app.
4. Inspect CPU requests, limits, scheduling, and contention among colocated Pods.
5. In a controlled environment, adjust quota/replicas through change management and compare p95, RPS, error rate, and cost.
6. If p95 does not improve, revisit hypotheses and investigate dependencies.

Causal diagnosis requires controlled verification, not merely correlating two charts.

## 18. Another Case: Plentiful RAM Yet Database Timeouts

Simulated data:

| Measurement point | Signal |
| --- | --- |
| Node memory | 40% available, PSI very low |
| Application JVM heap | ~45% of max |
| DB connection pool | Active 30/30, pending 100 |
| DB pool acquire timeouts | Up from 0 to 12/second |
| Database-side disk | Read latency up from 3ms to 60ms |
| HTTP service | P95 up to 1.2s; 5xx up 4% |

In this case:

- **Host memory utilization** shows no RAM shortage.
- **100% connection pool utilization and 100 pending saturation** point to a logical-resource bottleneck.
- **Timeouts** represent active errors.
- **Rising disk read latency** is a downstream signal to investigate; slow queries may be holding connections longer.
- Blindly enlarging the pool could overload the database further; verify why queries hold connections, check lock waits, disk storage, or transaction scope.

Using USE here means following the **dependency chain**, not just one host.

## 19. Lab Exercise: Building a USE Dashboard for a Linux Node

This lab uses Node Exporter and Prometheus. Run only on a test host or an environment where you have appropriate access. Generating CPU/disk load is not required to complete the exercise; the goal is learning to read and correlate metrics.

### 19.1. Preparing Node Exporter

On a Linux machine with a Node Exporter binary matching your architecture and version:

```bash
./node_exporter --web.listen-address="127.0.0.1:9100"
```

Verify the endpoint:

```bash
curl -fsS http://127.0.0.1:9100/metrics
```

Never expose port `9100` publicly to the Internet. If Prometheus runs on another host, use a reachable internal address/port protected with network policies, firewalls, and TLS as needed.

Node Exporter includes many collectors; CPU, memory, filesystem, diskstats, and netdev are common on Linux. PSI may not appear on your kernel/exporter build.

### 19.2. Configuring Prometheus scraping

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: node
    static_configs:
      - targets:
          - "127.0.0.1:9100"
```

Validate:

```bash
promtool check config ./prometheus.yml
```

After starting/reloading and waiting a few scrapes, run:

```promql
up{job="node"}
```

Expect `1` if scraping succeeded.

### 19.3. Core query set

**CPU busy %**

```promql
100 * (
  1 - avg by(instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

**CPU load/cores**

```promql
node_load1{job="node"}
/ on(instance)
count by(instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

**Memory usage % via MemAvailable**

```promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{job="node"}
  / node_memory_MemTotal_bytes{job="node"}
)
```

**Filesystem available GiB by mountpoint**

```promql
node_filesystem_avail_bytes{
  job="node",
  fstype!~"tmpfs|overlay|squashfs"
} / 1024^3
```

**Disk read throughput MiB/s**

```promql
rate(node_disk_read_bytes_total{job="node"}[5m]) / 1024^2
```

**Preliminary disk busy-time %**

```promql
100 * rate(node_disk_io_time_seconds_total{job="node"}[5m])
```

**RX network throughput bytes/s**

```promql
rate(node_network_receive_bytes_total{
  job="node",
  device!="lo"
}[5m])
```

**Network RX errors/s**

```promql
rate(node_network_receive_errs_total{
  job="node",
  device!="lo"
}[5m])
```

### 19.4. Saturation query set (when metrics exist)

**CPU PSI some %**

```promql
100 * rate(node_pressure_cpu_waiting_seconds_total{job="node"}[5m])
```

**Memory PSI some %**

```promql
100 * rate(node_pressure_memory_waiting_seconds_total{job="node"}[5m])
```

**Average in-flight disk I/O**

```promql
rate(node_disk_io_time_weighted_seconds_total{job="node"}[5m])
```

If a PSI query returns an empty vector, check PSI availability on the kernel and Node Exporter. Never log "pressure=0".

### 19.5. Analysis steps

1. Open Targets and ensure `up=1`.
2. Record CPU core count, CPU busy, node load, and available memory.
3. Pick a disk relevant to the app; record IOPS, throughput, busy %, weighted I/O time, and read/write latency.
4. Pick a NIC carrying real traffic; record RX/TX throughput, drops, and errors.
5. Mark metrics **without data** as "not observed", never as "zero errors".
6. For a specific workload or time window, check `max_over_time`/`min_over_time` or range queries to find spikes.
7. Compare against RED metrics for related services; note hypotheses and missing evidence.
8. Write a brief summary: which resource is busy, where queueing appears, which errors were observed, and the next verification step.

### 19.6. Sample worksheet

| Resource | Utilization | Saturation | Errors | Assessment |
| --- | --- | --- | --- | --- |
| CPU node-a | 72% busy | Load/cores 0.9; PSI 3% | No direct error signal available | Monitor rising load |
| Memory node-a | Available 22% | PSI 0.2% | No recent OOMs observed | Insufficient evidence of memory pressure |
| Disk nvme0n1 | Busy 94% | In-flight I/O 7, read 35ms | No hardware error metric | Suspected I/O bottleneck; check DB workload |
| NIC eth0 | RX 200 Mbit/s | Link capacity unknown | RX drops 25/s | Investigate queue/network path |

This is an **example recording format**, not measurements from a real host. Distinguishing "no error metric exists" from "errors = 0" is an essential skill.

## 20. USE Alerting: Combine Signals, Avoid Meaningless Hard Thresholds

No single CPU/RAM/disk threshold fits every machine because workloads, SLOs, headroom, infrastructure, and noise levels vary.

Good alerts typically have:

- A meaningful **resource** condition (utilization/saturation/errors).
- An appropriate `for` duration to avoid paging on brief spikes.
- Enough labels to identify the node/device/service.
- Severity tied to user impact or urgency.
- Separate alerts when **data sources disappear** rather than defaulting to 0.
- A runbook explaining verification steps and exceptions.

### 20.1. Example recording rule for host CPU busy %

```yaml
groups:
  - name: host-use-recordings
    interval: 30s
    rules:
      - record: instance:node_cpu_busy:ratio5m
        expr: |
          1 - avg by(instance) (
            rate(node_cpu_seconds_total{
              job="node",
              mode="idle"
            }[5m])
          )
```

Result is 0–1 (not multiplied by 100), making thresholds like `> 0.9` clean.

### 20.2. Example alert combining CPU busy and load/cores

```yaml
groups:
  - name: host-use-alerts
    rules:
      - alert: HostCpuBusyWithHighLoad
        expr: |
          (
            1 - avg by(instance) (
              rate(node_cpu_seconds_total{
                job="node",
                mode="idle"
              }[5m])
            ) > 0.90
          )
          and on(instance)
          (
            node_load1{job="node"}
            / on(instance)
            count by(instance) (
              node_cpu_seconds_total{
                job="node",
                mode="idle"
              }
            ) > 1
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Host {{ $labels.instance }} has high CPU busy and load"
          description: "Check PSI, CPU throttling, and workload p95 latency."
```

This is a lab/starter example. Tune thresholds for your baseline, topology, and SLOs. Because `node_load1` can rise from uninterruptible I/O, this alert does not prove CPU is the root cause.

### 20.3. Example alert for filesystem running low on space

```yaml
groups:
  - name: filesystem-use-alerts
    rules:
      - alert: HostFilesystemSpaceLow
        expr: |
          (
            node_filesystem_avail_bytes{
              job="node",
              fstype!~"tmpfs|overlay|squashfs"
            }
            /
            node_filesystem_size_bytes{
              job="node",
              fstype!~"tmpfs|overlay|squashfs"
            }
          ) < 0.10
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Filesystem {{ $labels.mountpoint }} nearly full on {{ $labels.instance }}"
          description: "Check absolute GiB, growth rate, inodes, and cleanup procedures."
```

If a filesystem reports `size=0` or a mountpoint is out of monitoring scope, filter it out explicitly. Do not apply a single blanket rule across tmpfs, overlay, and persistent data volumes without grouping policies.

### 20.4. Alerts for dropped packets/I/O errors

A network can have a non-zero baseline of drops; instead of an arbitrary global threshold, measure per-device baselines and correlate with traffic impact. For disk hardware errors, use proper error telemetry—never use `node_filesystem_device_error` as an I/O error counter.

## 21. USE Dashboards: Organize by Resource and Drill-Down

A strong SRE dashboard shows more than one huge "CPU %" gauge. Use two tiers:

**Service/cluster overview:** RED, target status, top 10 nodes by CPU busy, disk latency, memory pressure, and network error rate. Used only to decide where to drill down.

**Single node/container detail:** USE across CPU, RAM, disk, NIC, and application logical resources.

| Panel | Query/signal | Axis and labels |
| --- | --- | --- |
| CPU busy % | `100*(1-avg by(instance)(rate(node_cpu_seconds_total{mode="idle"}[5m])))` | % per host |
| CPU load/cores | `node_load1 / on(instance) count by(instance)(node_cpu_seconds_total{mode="idle"})` | relative ratio; join key must fit |
| CPU PSI | `100*rate(node_pressure_cpu_waiting_seconds_total[5m])` | % pressure time |
| Memory available | `node_memory_MemAvailable_bytes / 1024^3` | GiB |
| Memory PSI | `100*rate(node_pressure_memory_waiting_seconds_total[5m])` | % pressure time |
| Filesystem space | `1-avail/size` | % per mountpoint |
| Disk I/O rate | `rate(node_disk_reads_completed_total[5m])` | IOPS per device |
| Disk read latency | `rate(read_time)/rate(reads_completed)` | seconds/read (× 1000 → ms) |
| Disk weighted I/O | `rate(node_disk_io_time_weighted_seconds_total[5m])` | average in-flight I/O |
| NIC RX/TX | `rate(node_network_*_bytes_total[5m])` | bytes/s per device |
| NIC drops/errors | `rate(node_network_*_drop_total[5m])` | events/s per device |
| HTTP p95 and 5xx | Histogram + counter from service | seconds, % |
| Container throttling | CFS throttled periods / total periods | % periods |

Some cells show **abbreviated** expressions like `avail/size`, `read_time`, or wildcards like `node_network_*_...` to describe panels; they are not copy-pasteable PromQL. Use the full queries from earlier sections.

### 21.1. Time correlation

Use identical time ranges to compare:

- When did p95 start climbing?
- Did CPU PSI, throttling, or disk latency climb before or after?
- Did HTTP error rates rise at the same time or minutes later?
- Were there rollouts, autoscaling events, backups, compactions, or network changes?
- Did target counts or scrape durations change?

Panels using mismatched range windows can create illusory correlations. In Grafana, inspect overrides for time range, step, rate window, and units.

### 21.2. Top-N can hide the offending source

`topk(5, CPU_busy)` tells you which hosts are busiest, not whether they serve the failing service. To use `topk` for triage, you still need Pod → Node and route → service metadata mappings. Never copy every Kubernetes label onto every metric just for extra filter dropdowns; high cardinality slows monitoring down.

## 22. Missing Data Scenarios and Monitoring Health

A dangerous operational assumption is "no error metrics means no errors."

Three distinct scenarios:

1. **Exporter/scrape failure:** active target shows `up=0`; host/app metrics stop updating.
2. **Target vanished from discovery:** no active `up` series exists for that target; `up==0` will not alert.
3. **Collector lacks metric support:** `up=1`, yet e.g. `node_pressure_cpu_waiting_seconds_total` does not exist.

Checks:

```promql
up{job="node"} == 0
```

```promql
absent(up{job="node"})
```

```promql
count by(instance) (
  node_pressure_cpu_waiting_seconds_total{
    job="node"
  }
)
```

`absent(up{job="node"})` detects only when **zero** series exist for the job; it misses a single vanished node while other nodes remain scraped. Full inventory checks require an expected node list from Kubernetes/CMDB or an independent metric with exact matching.

`count by(instance)(metric)` only displays instances **that have the metric**; it does not create a `0` row for instances missing it. Coverage dashboards must compare against inventory.

## 23. Common PromQL Interpretation Mistakes

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| Treating `node_cpu_seconds_total` as CPU% | It is a cumulative CPU-time counter | Use `rate` and normalize by cores |
| Node CPU 60% so Pod cannot be CPU-bottlenecked | Pods have separate CPU quotas | Check container usage/limit and throttling |
| `node_load1 / cores > 1` means CPU definitely overloaded | Load also includes uninterruptible waits | Check CPU PSI, `iowait`, and disk |
| `MemTotal - MemFree` is high so RAM is exhausted | Page cache is reclaimable | Use `MemAvailable`, pressure, and OOM signals |
| Disk space 50% free so I/O cannot be bottlenecked | Capacity and I/O performance are separate | Inspect busy, queue, await, and IOPS |
| `rate(node_disk_io_time...)≈1` means 100% NVMe capacity used | Busy time is not a true saturation measure for multi-queue | Pair with latency/queue and device limits |
| `node_filesystem_device_error` equals disk I/O errors | It signals collector errors reading filesystem stats | Use proper kernel/hardware telemetry |
| 300 MB/s RX equals 30% NIC | Link speed/effective bandwidth unverified | Compute % only with verified link capacity |
| Network error count rise = service HTTP 5xx | No one-to-one mapping | Correlate by time/path and inspect logs |
| `container_cpu_cfs_throttled_periods` = % CPU time lost | It counts throttled periods | Compute the ratio and interpret as % of periods |
| Dividing node CPU usage by container CPU limit | Mismatched scopes | Use matching container metrics and limits |
| Running `rate` on memory gauges | Gauges are not counters | Use instant or range gauge functions |
| Summing raw counters then taking `rate` | Masks per-series counter resets | Compute `rate` per series before `sum` |
| Summing all devices for disk performance | Double-counts device mapper/partitions/backing disks | Select the specific backing device |
| Missing metric treated as 0 | Exporter/collector may be broken | Alert on coverage and observe no-data |
| High CPU → scale immediately | Could be DB pool/IO throttle or normal burst | Cross-check USE + RED and form hypotheses |
| Same fixed threshold across all services | Workloads/headroom/SLOs differ | Use baselines and tier-specific policies |
| Adding `user_id`/`request_id` for drill-down | High cardinality and data exposure risk | Use logs/traces and bounded labels |

### 23.1. Distinguishing "plenty of data" from "accurate data"

A full-looking dashboard can still lie if labels were mis-relabeled, instances were scraped through a Service VIP, datasources mixed clusters, metric units changed on upgrade, or queries silently dropped down/missing targets.

Before automating actions on USE alerts, verify:

- Metric source and measurement scope.
- Units and counter/gauge/histogram types.
- Label consistency and unique identity.
- Scrape health, instance counts, and freshness.
- Time windows and baselines.
- Thresholds validated by observation, never blindly copied.

## 24. Incident Analysis Workflow from Symptom to Root Cause

Follow this ordered runbook:

### Step 1 — Describe user impact

Identify whether p95/p99 climbed, 5xx climbed, throughput fell, or timeouts rose, on which service/region/route, and when it started.

### Step 2 — Check if collected data is reliable

Check `up`, Targets, scrape duration, sample counts, and missing targets. Never draw conclusions from stale metrics.

### Step 3 — Fill out a USE table for relevant resources

For CPU, RAM, disk, NIC, container quota, and pools: record utilization, saturation, and errors alongside metric name and window. Mark missing metrics "unknown", never 0.

### Step 4 — Verify topology

Which node hosts the Pod? Which volume backs the database? Which NIC carries traffic? Which connection pool serves the slow route? High node CPU on an unrelated host can be a red herring.

### Step 5 — Find a bottleneck backed by evidence

For example: throttling rising simultaneously with p95 on the same Pods, or disk latency/queue rising alongside DB query duration.

### Step 6 — Separate root cause from downstream effect

Rising CPU may be an **effect** of a retry storm; HTTP errors may be an effect of DB pool timeouts; disk busy may rise after app requests climb. Check timeline order and causal paths.

### Step 7 — Run controlled changes

Adjust limits, scale replicas, tune concurrency, fix queries/I/O, or reduce retries/traffic **only when approved**. Measure before/after using identical queries and workloads.

### Step 8 — Confirm SLO recovery

Clearing USE saturation is encouraging, but the incident closes only when user-facing RED/SLIs recover without introducing a new bottleneck.

## 25. Practice Exercises

**Question 1.** Host CPU busy is 30%, yet container throttled periods ratio is 45%. What could be happening?

*Answer:* The container is hitting its CPU quota during short bursts even though the host is not full. Compare Pod usage/limit, PSI, and latency.

**Question 2.** A Linux node has `MemTotal=64GiB`, `MemFree=2GiB`, and `MemAvailable=18GiB`. Is RAM definitely exhausted?

*Answer:* No. `MemAvailable` estimates memory readily available for allocation; cache is reclaimable. Check pressure, major faults, and OOMs.

**Question 3.** Filesystem has 40% space free, yet disk read latency is 80ms and weighted I/O time is climbing. Conclusion?

*Answer:* Storage capacity remains, while block I/O shows signs of saturation. Byte capacity and I/O throughput/latency are separate issues.

**Question 4.** PromQL `node_load1/count(cpu)` returns 2.0. Does this prove a CPU bottleneck?

*Answer:* Not yet. Load average includes runnable and uninterruptible tasks; check CPU PSI, `iowait`, disk latency, container throttling, and workload context.

**Question 5.** `rate(node_network_receive_errs_total[5m])` returns 0.2. What is the unit?

*Answer:* An average of 0.2 RX error events/second in the window—not 0.2% and not 0.2 HTTP 5xx/second.

**Question 6.** A container has `usage=0.3 cores` and CPU limit 0.5 cores. What is CPU usage/limit?

*Answer:* `0.3/0.5=0.6`, or 60% of quota on average over the window.

**Question 7.** If `kube_pod_container_resource_limits` has no series for a Pod, can you assume it uses 0% of its limit?

*Answer:* No. The Pod may have no limit set or the exporter/collector may lack the data; inspect the Kubernetes spec.

**Question 8.** Why can `rate(node_disk_read_time_seconds_total)/rate(node_disk_reads_completed_total)` be undefined?

*Answer:* Zero read operations occurred in the window, making the denominator 0; never interpret this as 0 ms latency.

**Question 9.** `up=1` yet node PSI metrics are missing. Can you conclude there is zero pressure?

*Answer:* No. The kernel or collector may not support PSI. `up=1` only confirms scraping succeeded.

**Question 10.** During an incident, p95 and DB pool pending both rise while node CPU stays steady. What should you investigate?

*Answer:* Pool saturation, connection hold time, DB query latency/lock waits, and downstream resources; do not reflexively scale CPU.

**Question 11.** Why shouldn't you take `avg` of CPU utilization across a 2-core host and a 64-core host and call it cluster-wide utilization?

*Answer:* An unweighted average gives the 2-core and 64-core hosts equal weight. For cluster CPU utilization, weight by logical cores or divide total busy-core rate by total core count in scope.

**Question 12.** Does an alert `up==0` catch a node disappearing from service discovery?

*Answer:* Not necessarily. A vanished node has no active `up` series; compare expected node inventory against active targets.

## 26. Key Takeaways

- The **USE** method asks for every resource: **Utilization — Saturation — Errors**. It prevents stopping at CPU% or RAM% alone.
- High utilization is not automatically a bottleneck; **saturation** reveals work waiting or throttled; **errors** can spike even at low utilization.
- For host CPU, use `rate(node_cpu_seconds_total{mode="idle"}[5m])` and `avg by(instance)` for busy %; for containers, inspect quota/limit and throttling separately.
- CPU load/cores is only a proxy requiring verification; PSI provides a more direct pressure signal when supported.
- For memory, `MemAvailable` beats `MemFree` for measuring availability; pair with PSI, major faults, and OOMs instead of staring at "used" RAM.
- Filesystem capacity, inodes, and **block-device I/O latency/saturation** are three distinct aspects. Plenty of free space does not prevent I/O saturation.
- Network throughput must be paired with link capacity to interpret utilization; drops/errors/retransmissions expose failures.
- For logical resources like connection pools, inspect active/max, pending, and timeouts to catch saturation host metrics miss.
- Always apply `rate()` **before** aggregating counters across devices/instances to handle resets, and always verify output units.
- Combine **service RED** with **resource USE** across aligned time and topology to form hypotheses, then confirm with logs/traces and controlled changes.
- Missing metrics mean **no data**, not "healthy resource"; monitor coverage and scrape health.
- Thresholds, recording rules, and alerts must tie to service objectives with hold durations, runbooks, and explicit no-data handling.

### Official references and methodology

- [Brendan Gregg — USE Method](https://www.brendangregg.com/usemethod.html): definitions, checklists, and utilization/saturation/errors examples.
- [Prometheus — Monitoring Linux host metrics with Node Exporter](https://prometheus.io/docs/guides/node-exporter/): setup, scraping, and host metric queries.
- [Prometheus Node Exporter — Repository](https://github.com/prometheus/node_exporter): collectors, platform support, metric names, and data sources.
- [Node Exporter — Node Mixin recording rules](https://github.com/prometheus/node_exporter/tree/master/docs/node-mixin): reference formulas for CPU, memory, and disk I/O.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `avg_over_time`, `predict_linear`, and histograms.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, `avg by`, vector matching, comparisons, and set operators.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job`, `instance`, `up`, and scrape metrics.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, annotations, expressions, and evaluation timing.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): evaluating and storing computed series.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): p95 analysis and classic histogram aggregation by `le`.
