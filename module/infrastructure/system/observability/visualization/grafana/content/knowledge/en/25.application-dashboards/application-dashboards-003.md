# Monitoring Resources by Utilization, Saturation, and Errors

## 1. Lesson objectives

In the **Application Dashboards** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana helps operations teams observe service and infrastructure health using metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. When an application slows down, on-call engineers need to know whether the issue stems from increased demand, CPU exhaustion, memory pressure, storage bottlenecks, network errors, or a failing dependency.

A good resource dashboard needs a consistent inspection methodology. The **USE method** recommends checking every resource across three dimensions:

- **Utilization:** how busy the resource is or how much of it is being used.
- **Saturation:** how much work is waiting, queued, or cannot be served immediately.
- **Errors:** whether there are hardware errors, I/O errors, packet drops, OOMs, or failure events.

USE typically applies to infrastructure resources such as CPU, memory, storage, and network. **RED** (Rate, Errors, Duration) describes service request experience. The two perspectives complement each other: RED shows users are impacted; USE helps locate the resource potentially causing the symptom.

After this lesson, learners will be able to:

1. Distinguish utilization, saturation, and errors, without equating CPU busy with CPU saturation.
2. Inventory resources along an application's data path.
3. Choose suitable metrics for CPU, memory, disk, filesystem, and network.
4. Write PromQL properly using counters, gauges, `rate()`, `increase()`, and aggregations.
5. Use PSI, queue depth, load average, throttling, and drops to identify saturation.
6. Design Grafana dashboards with job/instance/device variables, overviews, and per-resource drilldowns.
7. Configure Units, thresholds, legends, and time ranges so charts are meaningful.
8. Combine USE with RED, logs, and traces to verify impact on applications.
9. Diagnose No data, counter resets, missing collectors, unit mistakes, and metrics that do not represent the resource.

> **Scope:** PromQL examples in this lesson use Prometheus Node Exporter on Linux. Available metric names, labels, and collectors depend on version, kernel, operating system, container runtime, and scrape configuration. For Kubernetes/containers, add cAdvisor, kubelet, or corresponding exporters. Replace sample selectors with actual labels in your environment.

## 2. The USE method and resource-oriented thinking

USE is a methodology for checking resource performance, not a fixed dashboard template. For **each resource in the data path**, ask three questions:

| Dimension | Question | Example |
|---|---|---|
| Utilization | How busy is the resource or how much capacity is used? | CPU busy %, memory available %, disk busy time |
| Saturation | Where is work waiting or being throttled? | CPU run queue, memory PSI, disk queue depth, network drops |
| Errors | Is the resource reporting errors or rejecting work? | NIC errors/drops, OOM kills, disk/controller errors |

A resource can have low utilization yet high saturation if part of the work is blocked on a queue, lock, or quota limit. Conversely, high utilization is not necessarily an incident if latency and queues remain within operational targets.

### 2.1. Resource vs. service

- **Resource:** CPU core, RAM, disk device, filesystem, NIC, connection pool, thread pool, or queue.
- **Service:** application or component providing functionality, e.g., checkout, catalog, payment.
- **Request:** an API call or a business task.

One service can run across multiple nodes; one node can run multiple services. Dashboards must allow transitioning from an affected service to the resources that service depends on.

### 2.2. USE and RED complement each other

| USE — resource | RED — request |
|---|---|
| CPU utilization/saturation | Request rate |
| Memory pressure/OOM | Request errors |
| Disk latency/queue | Request duration |
| Network errors/drops | Dependency failures |

Do not substitute CPU utilization for request latency. A node's CPU can be busy while the service remains responsive thanks to scale-out; a service can be slow despite low CPU due to databases, locks, network, or dependencies.

### 2.3. Investigation flow

~~~mermaid
flowchart TD
    A[RED or SLO shows service anomaly] --> B[Identify service, instance, and time range]
    B --> C[USE: CPU]
    B --> D[USE: Memory]
    B --> E[USE: Disk / filesystem]
    B --> F[USE: Network]
    C --> G{Saturation or errors?}
    D --> G
    E --> G
    F --> G
    G -->|Yes| H[Drilldown logs, kernel events, and traces]
    G -->|No| I[Check dependencies, locks, quotas, and application]
    H --> J[Confirm root cause and impact scope]
    I --> J
~~~

## 3. Data preparation and metric inventory

### 3.1. Node Exporter and Prometheus

Node Exporter collects Linux system metrics and exposes them in Prometheus format. Prometheus scrapes the metrics; Grafana uses the Prometheus data source to query them.

| Resource | Typical metric family | Used to view |
|---|---|---|
| CPU | node_cpu_seconds_total, node_load1 | CPU time, load average |
| Memory | node_memory_MemTotal_bytes, node_memory_MemAvailable_bytes | Capacity and allocatable memory |
| VM pressure | node_vmstat_pgmajfault, node_pressure_* | Major faults and PSI if collector enabled |
| Filesystem | node_filesystem_size_bytes, node_filesystem_avail_bytes | Capacity and inodes |
| Disk I/O | node_disk_io_time_seconds_total, node_disk_io_time_weighted_seconds_total | Busy time and queue proxy |
| Network | node_network_receive_bytes_total, node_network_transmit_bytes_total | Throughput |
| Network errors | node_network_*_errs_total, node_network_*_drop_total | Errors and packet drops |

Node Exporter provides many more metrics than this list. Only include metrics on the dashboard that answer clear operational questions; a large number of time series does not make a dashboard useful.

### 3.2. Verify metrics before writing panels

In Grafana Explore, select the Prometheus data source and test:

~~~promql
up{job=~".*node.*"}
~~~

Check the job name, instance, and scrape status. Then search for specific metrics:

~~~promql
node_cpu_seconds_total
~~~

Expand a series and inspect its present labels. Do not assume every environment has `job="node"` or identical `instance`, `device`, and `mountpoint` labels as the examples.

### 3.3. Units and metric types

| Type | Meaning | Common query pattern |
|---|---|---|
| Counter | Monotonically increasing, resets on process/reboot | `rate()` or `increase()` before aggregating |
| Gauge | Increases/decreases with current state | Plot directly, `avg_over_time` or `max_over_time` where suitable |
| Histogram | Observation distribution across buckets, sum, and count | `rate()` on buckets then `histogram_quantile()` |

`node_cpu_seconds_total`, disk I/O time, network bytes, and error/drop counters are counters. `node_memory_MemAvailable_bytes`, `node_load1`, `node_disk_io_now`, and filesystem capacity are gauges.

### 3.4. Use rate before aggregating counters

For counters, calculate rate on each series first, then sum/aggregate:

~~~promql
sum by (instance) (
  rate(node_network_receive_bytes_total[5m])
)
~~~

Do not aggregate raw counters from multiple targets before `rate()`. Prometheus needs to see resets on each individual series to calculate rates accurately. In Grafana, `[$__rate_interval]` can be used so the rate window adapts to the scrape interval and time range.

## 4. Overall dashboard design

A USE dashboard can be organized into three layers:

1. **Overview:** selected node/service, headline CPU/memory/disk/network stats, scrape status, and error count.
2. **Resource rows:** dedicated rows for CPU, memory, disk/filesystem, and network, each showing utilization, saturation, and errors.
3. **Drilldown:** per-core, per-device, per-mountpoint, per-interface, and links to logs/traces.

### 4.1. Suggested layout

~~~text
Application / Infrastructure Resource Health

[Environment] [Job] [Instance] [Time range]

[Scrape up] [CPU busy] [Memory used] [Disk free] [Network errors]

CPU
  [Busy by host] [Load / CPU count] [CPU pressure / throttling]

Memory
  [Available %] [Memory pressure] [Major faults / OOM events]

Disk
  [Filesystem free %] [Device busy %] [Queue depth / latency]

Network
  [RX / TX throughput] [Drops / errors] [Queue / link capacity]

[RED request rate / errors / duration] [Logs] [Traces]
~~~

### 4.2. Choosing visualizations

| Data form | Suitable visualization | Notes |
|---|---|---|
| Utilization over time | Time series | Percent, clear axes |
| Current capacity | Stat or Gauge | Show value and threshold |
| Queue depth, load, pressure | Time series | Choose units and baseline |
| Errors/drops over time | Time series or Stat | Use rate to show occurrence velocity |
| Many devices/interfaces | Table or Time series by dimension | Clear legend and sorting |
| Scrape status | State timeline or Stat | `up` is scrape health, not application health |

Do not use Gauge for every metric. Gauge fits a single capacity value at the current moment; Time series fits trends and incident correlation.

## 5. Variables to switch between hosts and devices

Variables let one dashboard serve many nodes without duplicating panels.

### 5.1. Job variable

Create a Query variable `job` on Prometheus:

~~~promql
label_values(up, job)
~~~

### 5.2. Instance variable

~~~promql
label_values(up{job=~"$job"}, instance)
~~~

Enable Multi-value if comparing multiple hosts; enable Include All to view everything. When using Multi-value/All, PromQL selectors should use regex matchers:

~~~promql
instance=~"$instance"
~~~

### 5.3. Device variable

~~~promql
label_values(node_disk_io_time_seconds_total{instance=~"$instance"}, device)
~~~

### 5.4. Mountpoint variable

~~~promql
label_values(node_filesystem_size_bytes{instance=~"$instance"}, mountpoint)
~~~

If the All value is configured as `.*`, a regex matcher selects all. Avoid using `instance="$instance"` when the variable can hold multiple values or All.

### 5.5. Dashboard links

Create links from the overview to a node detail dashboard, passing normalized variables like environment, job, and instance. Never include credentials, raw request values, or personal data in URLs.

## 6. CPU — utilization, saturation, and errors

CPUs have multiple cores; therefore, normalize utilization by total CPU count or display per core to compare hosts with different hardware specs.

### 6.1. Utilization — CPU busy %

`node_cpu_seconds_total` is a counter accumulating CPU time by mode. You can calculate CPU compute busy by taking the complement of idle-like states (`idle`, `iowait`, and `steal`):

~~~promql
100 * (
  1 - avg by (instance) (
    sum by (instance, cpu) (
      rate(node_cpu_seconds_total{
        job=~"$job",
        instance=~"$instance",
        mode=~"idle|iowait|steal"
      }[$__rate_interval])
    )
  )
)
~~~

The result is the percentage of CPU time spent executing, averaged across logical CPUs on each instance; the formula excludes idle, iowait, and steal from the busy portion. Depending on your goal, you can plot user, system, iowait, steal, and idle separately:

~~~promql
sum by (instance, mode) (
  rate(node_cpu_seconds_total{
    job=~"$job",
    instance=~"$instance"
  }[$__rate_interval])
)
~~~

`iowait` is CPU idle while waiting on I/O per Linux accounting; do not add it into CPU busy as if the CPU were executing work. `steal` can be important on virtual machines because the hypervisor is allocating CPU to other workloads.

### 6.2. Saturation — load average vs. CPU count

~~~promql
node_load1{job=~"$job", instance=~"$instance"}
/
count by (instance) (
  node_cpu_seconds_total{
    job=~"$job",
    instance=~"$instance",
    mode="idle"
  }
)
~~~

The ratio of 1-minute load average to logical CPU count is a heuristic for comparing across hosts. Linux load average includes runnable tasks and tasks in uninterruptible sleep; it is not CPU utilization and does not always reflect only the CPU queue.

If the kernel and Node Exporter have the Pressure Stall Information (PSI) collector, you can inspect the time CPU tasks spend waiting:

~~~promql
100 * rate(node_pressure_cpu_waiting_seconds_total{
  job=~"$job",
  instance=~"$instance"
}[$__rate_interval])
~~~

PSI CPU waiting shows the percentage of time tasks are delayed due to CPU contention as defined by the kernel. Only use this query when the metric exists and the collector is enabled.

### 6.3. Container CPU throttling

With cAdvisor/container metrics, the ratio of throttled periods can indicate a container is hitting its CPU quota:

~~~promql
100 *
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace=~"$namespace",
    pod=~"$pod"
  }[$__rate_interval])
)
/
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{
    namespace=~"$namespace",
    pod=~"$pod"
  }[$__rate_interval])
)
~~~

Metric names and labels depend on cAdvisor/kubelet versions and cgroup mode. Throttling indicates quota is limiting the container; cross-check CPU usage, limits, request latency, and scheduling before increasing quota.

### 6.4. Errors — CPU

CPUs do not have a universal error counter like network drops. In USE, CPU throttling/quota is a **saturation** signal because work is being constrained; do not classify it as a hardware error. For the errors dimension, check:

- CPU hardware/MCE errors via exporters or hardware management systems.
- CPU-related kernel/host errors if the system exports corresponding metrics or logs.
- Node scrape failures are only telemetry health, not CPU errors.

Do not label high CPU utilization or throttling as CPU errors. If no error metric exists, state clearly that telemetry is unavailable rather than showing an assumed 0 errors.

## 7. Memory — utilization, pressure, and OOM

### 7.1. Utilization — use MemAvailable

On Linux, `MemAvailable` estimates the memory allocatable for workloads without swapping. Do not compute used memory simply as `MemTotal - MemFree`, because page cache/buffers can be reclaimed.

~~~promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{
    job=~"$job",
    instance=~"$instance"
  }
  /
  node_memory_MemTotal_bytes{
    job=~"$job",
    instance=~"$instance"
  }
)
~~~

You can also display available GiB:

~~~promql
node_memory_MemAvailable_bytes{
  job=~"$job",
  instance=~"$instance"
} / 1024^3
~~~

### 7.2. Saturation — memory PSI and major page faults

If PSI memory metrics exist:

~~~promql
100 * rate(node_pressure_memory_waiting_seconds_total{
  job=~"$job",
  instance=~"$instance"
}[$__rate_interval])
~~~

This metric shows the time tasks are delayed by memory pressure. You can also view major page faults:

~~~promql
rate(node_vmstat_pgmajfault{
  job=~"$job",
  instance=~"$instance"
}[$__rate_interval])
~~~

Major faults may require reading data from storage; they are a supporting signal, and not every major fault proves memory saturation.

### 7.3. Errors — OOM and allocation failures

Memory errors are typically detected via OOM kill events, container OOMs, kernel logs, or runtime metrics. If the exporter provides an OOM counter, you can calculate:

~~~promql
increase(node_vmstat_oom_kill{
  job=~"$job",
  instance=~"$instance"
}[15m])
~~~

Only use the metric when it actually exists on the kernel/exporter. In Kubernetes, supplement with container OOM events and pod termination reasons from appropriate sources. Do not infer OOM solely from high memory utilization.

### 7.4. Swap and cgroup limits

Monitor swap-in/swap-out when hosts use swap; monitor memory working set and limits at the container level. Even when a host has plenty of RAM left, a container can still hit its cgroup memory limit and get OOM-killed.

Therefore, application dashboards running on Kubernetes need to display host memory and container memory together, with cardinality-controlled `namespace`/`pod`/`container` labels.

## 8. Disk and filesystem — capacity differs from I/O saturation

Disk involves at least two separate questions:

1. **Filesystem capacity:** how much space/inodes remain for writing data?
2. **Block device performance:** how long is the device busy, and what are its queue depth and latency?

A full filesystem does not mean the device is 100% busy; a busy disk does not mean the filesystem is running out of space.

### 8.1. Filesystem utilization — used capacity

~~~promql
100 * (
  1 -
  node_filesystem_avail_bytes{
    job=~"$job",
    instance=~"$instance",
    fstype!~"tmpfs|overlay|squashfs"
  }
  /
  node_filesystem_size_bytes{
    job=~"$job",
    instance=~"$instance",
    fstype!~"tmpfs|overlay|squashfs"
  }
)
~~~

Exclude virtual filesystems or those not needing monitoring according to your environment. Use `avail_bytes` for space available to non-privileged users; `free_bytes` has different semantics.

### 8.2. Inode utilization

~~~promql
100 * (
  1 -
  node_filesystem_files_free{
    job=~"$job",
    instance=~"$instance",
    fstype!~"tmpfs|overlay|squashfs"
  }
  /
  node_filesystem_files{
    job=~"$job",
    instance=~"$instance",
    fstype!~"tmpfs|overlay|squashfs"
  }
)
~~~

A filesystem can run out of inodes before running out of bytes. Monitor both capacity and inodes if workloads create many small files.

### 8.3. Disk utilization — busy time

~~~promql
100 * rate(node_disk_io_time_seconds_total{
  job=~"$job",
  instance=~"$instance",
  device=~"$device"
}[$__rate_interval])
~~~

This is the percentage of time the device had active I/O according to diskstats. On multi-queue devices or virtualized storage, busy percentage does not fully reflect throughput/capacity; read it together with queue depth and latency.

### 8.4. Saturation — queue depth

~~~promql
rate(node_disk_io_time_weighted_seconds_total{
  job=~"$job",
  instance=~"$instance",
  device=~"$device"
}[$__rate_interval])
~~~

The rate of weighted I/O time is commonly used as an estimate of average outstanding I/O operations. This is a queue-depth proxy based on Linux diskstats; interpret carefully with device mapper, RAID, NVMe, and virtual devices.

PSI I/O adds a host-level perspective on time tasks are delayed by I/O congestion:

~~~promql
100 * rate(node_pressure_io_waiting_seconds_total{
  job=~"$job",
  instance=~"$instance"
}[$__rate_interval])
~~~

PSI I/O is a host-wide aggregated signal and does not pinpoint which specific device causes the wait; correlate it with per-device queue depth and latency.

### 8.5. Average disk latency

~~~promql
(
  rate(node_disk_read_time_seconds_total{
    job=~"$job", instance=~"$instance", device=~"$device"
  }[$__rate_interval])
  +
  rate(node_disk_write_time_seconds_total{
    job=~"$job", instance=~"$instance", device=~"$device"
  }[$__rate_interval])
)
/
clamp_min(
  rate(node_disk_reads_completed_total{
    job=~"$job", instance=~"$instance", device=~"$device"
  }[$__rate_interval])
  +
  rate(node_disk_writes_completed_total{
    job=~"$job", instance=~"$instance", device=~"$device"
  }[$__rate_interval]),
  1e-9
)
~~~

The result is average I/O time per operation in seconds/operation. This combines reads and writes into an average, which can mask tail latency; plot reads and writes separately if needed.

### 8.6. Errors — device and filesystem errors

Node Exporter does not provide a uniform set of disk hardware error metrics across all devices. Supplement with:

- Kernel logs for I/O errors, filesystem errors, and controller resets.
- SMART/NVMe exporters for health/error counters if hardware supports them.
- Cloud provider metrics for volume status, burst balance, and throttling.
- Logs from storage controllers, RAID, or hypervisors.

Do not use filesystem free space as a proxy for disk errors. The two signals answer two different questions.

## 9. Network — throughput, saturation, and errors

### 9.1. Utilization — receive/transmit throughput

~~~promql
8 * sum by (instance, device) (
  rate(node_network_receive_bytes_total{
    job=~"$job",
    instance=~"$instance",
    device=~"$device"
  }[$__rate_interval])
)
~~~

This is receive throughput in bits/second. Transmit:

~~~promql
8 * sum by (instance, device) (
  rate(node_network_transmit_bytes_total{
    job=~"$job",
    instance=~"$instance",
    device=~"$device"
  }[$__rate_interval])
)
~~~

To calculate link utilization percentage, you need the actual link speed and must account for RX/TX directions appropriately. Do not assume a NIC always has a fixed speed; virtual NICs, bonding, and cloud interfaces can have varying limits.

### 9.2. Saturation — queue and drops

Network saturation can manifest via transmit queues, drops, retransmissions, or rising latency. Packet drops example:

~~~promql
sum by (instance, device) (
  rate(node_network_receive_drop_total{
    job=~"$job",
    instance=~"$instance",
    device=~"$device"
  }[$__rate_interval])
  +
  rate(node_network_transmit_drop_total{
    job=~"$job",
    instance=~"$instance",
    device=~"$device"
  }[$__rate_interval])
)
~~~

Drops are a signal that can result from queue overflow, drivers, congestion, or device policies. Not every drop means the link is saturated; correlate throughput, queues, retransmissions, and switch/cloud network metrics.

### 9.3. Errors — receive/transmit errors

~~~promql
sum by (instance, device) (
  rate(node_network_receive_errs_total{
    job=~"$job",
    instance=~"$instance",
    device=~"$device"
  }[$__rate_interval])
  +
  rate(node_network_transmit_errs_total{
    job=~"$job",
    instance=~"$instance",
    device=~"$device"
  }[$__rate_interval])
)
~~~

Errors may come from the NIC, driver, cable, transceiver, MTU mismatch, or upstream devices. If a virtual interface does not emit metrics or counters do not increment, check the metric source and switch/provider telemetry.

## 10. Summarizing USE by resource

The following table helps review the dashboard before publishing:

| Resource | Utilization | Saturation | Errors |
|---|---|---|---|
| CPU | Busy %, user/system/idle | Load per CPU, CPU PSI, throttling | Hardware/scheduling events; throttling must be classified separately |
| Memory | MemAvailable/total, container working set/limit | Memory PSI, major faults, reclaim/swap pressure | OOM kills, allocation failures |
| Disk/filesystem | Device busy %, filesystem/inode used | Queue depth, I/O latency, I/O pressure | I/O errors, filesystem/controller/SMART events |
| Network | RX/TX rate and link capacity | Queue length, drops, retransmissions | RX/TX errors, carrier/driver errors |
| Thread/connection pool | Active/used slots over capacity | Waiting threads, pending connections | Rejections, timeouts, failed acquisitions |

USE is not just for hardware. The same mindset applies to application connection pools, thread pools, worker queues, and rate limits. Use runtime/application metrics for these software resources.

## 11. Building the Grafana dashboard layer by layer

### 11.1. Row 1 — Overview

Create Stat panels for node scrape `up`, CPU busy %, memory used %, lowest filesystem free %, and network errors/drop rate.

`up == 1` only indicates Prometheus scraped the target successfully. It does not prove the application is serving requests well or that all collector metrics are complete.

### 11.2. Row 2 — CPU

Recommend Time series for CPU busy % by instance, CPU modes, load per CPU, and CPU PSI or container throttling if available. Keep percent axes within reasonable bounds; do not mix CPU percent and load average on the same axis.

### 11.3. Row 3 — Memory

Recommend memory used % and available GiB, memory PSI, major page faults per second, and OOM events over 15m/1h.

Add a note that cache/buffers can be reclaimed; use `MemAvailable` to evaluate allocation headroom on Linux.

### 11.4. Row 4 — Disk

Recommend filesystem used % by mountpoint, inode used %, device busy %, queue depth and average I/O latency, and I/O errors from exporters/logs when available.

Separate filesystem capacity and block-device performance into distinct panels.

### 11.5. Row 5 — Network

Recommend RX/TX bits per second, RX/TX errors per second, RX/TX drops per second, and queue length or retransmissions from suitable exporters.

Legends should include instance/device. If there are many interfaces, use a Table sorted by drop/error rate.

### 11.6. Row 6 — Application symptoms

Include RED panels on the same dashboard or link to the service dashboard: request rate, request error ratio, and p95/p99 request duration.

When resource saturation increases while RED is normal, monitor trends and capacity. When both USE and RED are abnormal, prioritize drilling down into the relevant resource and traces.

## 12. Thresholds and alerting

There is no single USE threshold right for every workload. Thresholds depend on capacity, latency SLO, baseline, workload pattern, autoscaling, and redundancy margins.

### 12.1. Setting meaningful thresholds

| Metric | How to set thresholds |
|---|---|
| CPU busy | Based on baseline, sustained duration, and impact on latency/queues |
| Load per CPU | Based on workload type and CPU PSI/run queue |
| Memory available | Based on headroom, memory PSI, swap, and OOM risk |
| Filesystem free | Based on data growth rate and time needed to expand |
| Disk latency/queue | Based on device, I/O workload, and latency SLO |
| Network drops/errors | Investigate when counter rates increase abnormally above baseline |

Do not alert simply because CPU exceeds 80% for one minute if the workload is designed to be CPU-bound and latency remains good. Conversely, 40% CPU with high container throttling/PSI may warrant investigation.

### 12.2. Alerting on symptoms vs. causes

Grafana recommends alerting on user-facing services based on symptoms such as RED/SLO; USE panels help locate the cause. Resource saturation alerts can be created for proactive capacity management, but should distinguish:

- **User impact alert:** error ratio or latency exceeding SLO.
- **Resource risk alert:** memory pressure, low disk headroom, rising drops or queues.
- **Telemetry health alert:** target down, scrape failures, or missing metrics.

Do not merge all three into a single "service down" status. Clearly state what the recipient should do when an alert fires.

### 12.3. No data is not zero

If a metric has no series, Grafana may return No data. Do not turn No data into 0 for every panel; doing so can mask a dead exporter or disabled collector. Use separate alerts for scrape health/metric absence.

## 13. Correlating resource metrics with logs and traces

When a resource shows an anomaly:

1. Identify the instance/device and time range.
2. Check which services are running on that resource.
3. Open Loki Explore by service/instance/time to look for kernel/application errors.
4. Open representative Tempo traces from exemplars or search traces by service and time.
5. Cross-check RED metrics to confirm whether users are affected.

~~~mermaid
flowchart LR
    A[USE dashboard: CPU / memory / disk / network] --> B[Select instance and time]
    B --> C[Loki: kernel and application logs]
    B --> D[Tempo: traces of slow/failing requests]
    B --> E[Prometheus: RED metrics]
    C --> F[Align timelines]
    D --> F
    E --> F
    F --> G[Identify affected resource and service]
~~~

Example: disk queue and I/O latency increase, followed by API p95 increasing. Logs reveal database slow queries; traces show the database span takes most of the duration. All three signals support a storage bottleneck hypothesis, though verification across multiple traces and relevant devices is still required.

## 14. Lab: building a USE dashboard for a Linux node

### 14.1. Lab prerequisites

Requires a Linux node with Node Exporter, Prometheus successfully scraping Node Exporter, Grafana with a Prometheus data source, dashboard creation permissions, and Explore. PSI, cAdvisor, or additional disk/network exporters if doing extension steps.

If no real Linux node is available, use a demo environment with corresponding metrics. Do not assume all metric families are present.

### 14.2. Step 1 — Verify scrape

In Explore run:

~~~promql
up{job=~".*node.*"}
~~~

Select an instance, confirm `up=1`, then check metric families:

~~~promql
node_cpu_seconds_total
node_memory_MemAvailable_bytes
node_filesystem_avail_bytes
node_disk_io_time_seconds_total
node_network_receive_bytes_total
~~~

If a metric does not exist, check Node Exporter version, collectors, operating system, and labels.

### 14.3. Step 2 — Create variables

Create `job`, `instance`, `device`, and `mountpoint` variables per section 5. Enable Multi-value/All if needed. Use regex matchers for variables that may hold multiple values.

### 14.4. Step 3 — Create CPU panels

Create Time series for CPU busy %:

~~~promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{
      job=~"$job",
      instance=~"$instance",
      mode="idle"
    }[$__rate_interval])
  )
)
~~~

Create load per CPU panel:

~~~promql
node_load1{job=~"$job", instance=~"$instance"}
/
count by (instance) (
  node_cpu_seconds_total{job=~"$job", instance=~"$instance", mode="idle"}
)
~~~

Set unit Percent for CPU busy and do not set Percent for load per CPU.

### 14.5. Step 4 — Create memory panels

~~~promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{job=~"$job", instance=~"$instance"}
  /
  node_memory_MemTotal_bytes{job=~"$job", instance=~"$instance"}
)
~~~

Set unit Percent. Add available GiB and major page faults/s for pressure context.

### 14.6. Step 5 — Create disk panels

Create filesystem used % by mountpoint, device busy %, and queue-depth proxy per section 8. Set unit Percent for capacity/busy, operations queue for queue depth, and seconds/op for latency.

### 14.7. Step 6 — Create network panels

Create RX/TX bits/s, drops/s, and errors/s by interface. Set unit bits/sec for throughput; packets/sec or errors/sec for rate-converted counters.

### 14.8. Step 7 — Add RED and investigation links

Add or link to a service dashboard with request rate, error ratio, and p95/p99. Create data links to Loki/Tempo with normalized service, instance, and time range.

### 14.9. Step 8 — Verify

Change instance, device, mountpoint, and time range. Compare two hosts with different CPU counts; confirm CPU busy is normalized. Check No data, scrape health, and legends.

**Expected result:** the dashboard has an overview and four resource rows; each resource is viewed across utilization, saturation, and errors, or clearly notes which telemetry is missing.

## 15. Common pitfalls and how to diagnose them

| Symptom | Possible cause | How to check |
|---|---|---|
| CPU busy always 0 or 100 | Wrong counter selector, rate window too short, or mismatched labels | Check raw series and scrape interval |
| CPU busy exceeds 100% | Wrong aggregation across cores/instances or query sums multiple hosts | Aggregate proper labels and normalize by logical CPUs |
| High load but low CPU busy | Tasks waiting on I/O, uninterruptible sleep, or other workloads | Check iowait, disk queue, PSI |
| Memory used always near 100% | Using MemFree instead of MemAvailable or counting cache as used | Use MemAvailable and check reclaimable cache |
| Host memory fine but pod OOM | Container hit cgroup limit | Inspect container working set, limit, and OOM events |
| Low disk busy but high latency | Virtual/multi-queue device or backend storage bottleneck | Check queue, I/O latency, provider metrics, and traces |
| Filesystem has free bytes but file writes fail | Out of inodes, quota, or permissions | Check inode usage, quota, and filesystem logs |
| Low network throughput but drops rising | Queue/driver/upstream issue or wrong metric scope | Check interface counters, queues, and switch/provider |
| Error panel always 0 | Metric family not exported or No data converted to 0 | Check series existence and scrape health |
| Many duplicate series | Aggregation missing label or exporter scraping duplicate targets | Inspect label sets and Prometheus targets |
| Panel slow when All selected | Query scans too many instances/devices | Narrow variables, use recording rules and time range |
| `rate()` returns No data | Range window has too few samples | Use `$__rate_interval` and check scrape interval |
| Counter drops after restart | Normal counter reset | Use `rate()`/`increase()` before aggregation |
| PSI metric does not exist | Kernel/exporter/collector unsupported or not enabled | Check kernel PSI and Node Exporter collectors |
| Disk error metrics missing | Node Exporter does not provide generic hardware errors | Add SMART, kernel logs, or cloud storage exporters |

## 16. Self-check exercises

### Exercise A — Utilization or saturation?

CPU busy is 95%, load per CPU is 0.7, and CPU PSI is near 0. Can we conclude the CPU is saturated?

**Answer:** Not yet. The CPU is heavily utilized, yet waiting time per PSI is minimal; check latency, throughput, and workload baseline before concluding saturation.

### Exercise B — Load average

A host has 8 logical CPUs and load1 is 16. What is load/CPU? Can we call this 200% CPU utilization?

**Answer:** 2.0, but that is load average per logical CPU, not 200% CPU utilization. Load includes runnable and uninterruptible tasks.

### Exercise C — Memory

Why is `MemAvailable` better than `MemFree` for calculating memory headroom on Linux?

**Answer:** `MemAvailable` estimates allocatable RAM after accounting for reclaimable cache/buffers; `MemFree` is only completely unused memory.

### Exercise D — Disk

Filesystem has 40% space free, yet API latency increases and disk queue depth increases. Is there a contradiction?

**Answer:** No. Capacity and I/O performance are two separate aspects; the filesystem has space left while the block device may be saturated.

### Exercise E — Counter reset

Why use `rate` before `sum` for network byte counters?

**Answer:** `rate` handles counter resets on each individual series. Summing counters beforehand allows one instance's reset to corrupt the calculation.

### Exercise F — Network drops

Packet drops increase while throughput is nowhere near link capacity. Can we conclude the network is not saturated?

**Answer:** Not yet. Small queues, drivers, shaping, upstream congestion, or virtual interfaces can cause drops before observed throughput reaches link capacity.

### Exercise G — USE and RED

CPU saturation rises while request latency remains stable. What should be done?

**Suggested answer:** monitor headroom and trends, check autoscaling/capacity; it does not necessarily warrant a user-impact incident if SLOs remain healthy. Keep resource risk alerts separate.

### Exercise H — No data

The network errors panel shows No data. Can we change No data to 0 to make the dashboard look cleaner?

**Answer:** No, unless you have verified the metric exists. No data may indicate a missing collector, scrape failure, or an interface not exporting the metric; display telemetry health separately.

### Completion checklist

- [ ] Explain utilization, saturation, and errors per USE.
- [ ] Distinguish USE resource health from RED user experience.
- [ ] Verify Node Exporter and labels before writing queries.
- [ ] Compute CPU busy and load per CPU with the right units.
- [ ] Use `MemAvailable`, memory PSI, and OOM signals when available.
- [ ] Distinguish filesystem capacity from disk I/O utilization/queue.
- [ ] Monitor network throughput, drops, and errors.
- [ ] Use `rate` before aggregation for counters.
- [ ] Create variables and panels by host/device/mountpoint.
- [ ] Set thresholds based on baselines and SLO impact.
- [ ] Correlate USE with RED, logs, and traces.
- [ ] Distinguish No data from zero.

## 17. Official references

- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/).
- [Grafana — Node Exporter quickstart and dashboard](https://grafana.com/grafana/dashboards/13978-node-exporter-quickstart-and-dashboard/).
- [Grafana — Prometheus Node Exporter](https://grafana.com/oss/prometheus/exporters/node-exporter/).
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
- [Prometheus — Node Exporter](https://github.com/prometheus/node_exporter).
- [Prometheus — Node Exporter USE mixin](https://github.com/prometheus/node_exporter/tree/master/docs/node-mixin).
- [Brendan Gregg — The USE Method](https://www.brendangregg.com/Articles/USEmethod.html).
- [Brendan Gregg — USE Method slides](https://www.brendangregg.com/Slides/LISA2012_methodologies.pdf).

**Remember:** USE requires inspecting **Utilization, Saturation, and Errors for each resource**. Utilization indicates usage; saturation indicates work waiting or throttled; errors indicate the resource is failing. Choose metrics with the right units, use `rate()` before aggregating counters, distinguish filesystem capacity from disk I/O, and never treat No data as zero. Place USE alongside RED to see which resource may explain user impact; use logs and traces to verify before concluding root cause.
