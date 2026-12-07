# cAdvisor for Container Resources and Runtime Visibility Limits

## 1. Objective: Understand What Containers Consume and What cAdvisor Can See

In the **Exporter** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, a containerized application may slow down due to CPU throttling, rising memory usage, I/O bottlenecks, or abnormal network traffic. Prometheus does not read each container's cgroups directly; it collects measurements from a metrics-exposing endpoint. **cAdvisor (Container Advisor)** is a component that monitors resource usage and operational characteristics of containers and can expose metrics in Prometheus format at `/metrics`.

However, a CPU or memory chart from cAdvisor is **not a complete description of application state**. What can be observed depends on the Linux kernel, cgroups, container runtime, namespaces, host access permissions, exporter configuration, cAdvisor version, and Kubernetes deployment setup. In particular, labels and metrics from standalone cAdvisor on Docker may differ from what kubelet exposes via `/metrics/cadvisor`.

**Principle of this lesson:** read cAdvisor across two layers: **(1) container resource measurements** and **(2) the runtime's visibility scope and limits**. Never treat a missing metric as zero, and never conclude "the container is out of CPU" solely from an unnormalized percentage expression.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain cAdvisor's role among container runtimes, cgroups, Prometheus, PromQL, Grafana, and alerting.
2. Distinguish CPU time, CPU cores, CPU quota, CPU throttling, memory usage, working set, network, and filesystem I/O.
3. Build a Linux/Docker Compose lab to scrape cAdvisor with Prometheus, verifying permissions/mounts and which metrics actually appear.
4. Write basic PromQL without double-counting parent/child cgroups or mixing distinct containers.
5. Identify differences across Docker, Docker Desktop, rootless, containerd/CRI-O, cgroup v1/v2, and Kubernetes.
6. Design dashboards, alerts, cardinality controls, and runbooks when a metric is absent or unexpectedly labeled.

## 2. Where Does cAdvisor Sit in the Observability Stack?

```mermaid
flowchart LR
    K["Linux kernel<br/>cgroups, /proc, /sys"] --> C["cAdvisor<br/>collects statistics"]
    R["Container runtime<br/>Docker / containerd / CRI-O"] --> C
    C -->|"HTTP /metrics"| P["Prometheus<br/>scrape + TSDB"]
    P --> Q["PromQL + recording/alerting rules"]
    Q --> G["Grafana / Alertmanager"]
    A["Application<br/>requests, errors, latency"] -->|"application exporter /metrics"| P
    N["Host OS / node exporter"] -->|"host metrics"| P
```

cAdvisor gathers statistics from resource isolation mechanisms, container metadata, and sources the process is permitted to access. Prometheus scrapes cAdvisor periodically and stores samples by **metric name + labels**, creating time series for querying and alerting.

### Do Not Confuse Three Metric Sources

| Source | Best answers which questions? | Cannot answer on its own |
| --- | --- | --- |
| **cAdvisor** | How much CPU time, memory, network bytes, and filesystem I/O is a container consuming? | Why requests fail, whether transactions succeed, or what API p95 latency is |
| **node_exporter** | How much memory, CPU, disk, file descriptors, and network interfaces does the host have? | Exact per-container resource breakdown |
| **Application instrumentation / exporter** | `http_requests_total`, `http_request_duration_seconds`, business errors, queue depth | Kernel container limits and accounting statistics |

Operational conclusions usually require **combining them**: cAdvisor provides evidence of resource contention, node metrics show host condition, and application metrics capture user impact. A container with high CPU is not necessarily causing errors; a service with elevated 5xx responses is not necessarily starved of CPU.

### Standalone Exporter vs. Kubelet Integration

- **Standalone cAdvisor**: runs as a process/container on the host and exposes `http://HOST:8080/metrics` under common default settings. Permissions and mounts determine which containers cAdvisor sees.
- **Kubelet**: on Kubernetes, kubelet exposes many container/pod metrics via `/metrics/cadvisor`. That endpoint path **does not guarantee** container metrics are always gathered by the cAdvisor codebase across every version/runtime: some Kubernetes configurations gather Pod/Container stats from **CRI** while keeping the same endpoint and metric names. You must check your actual cluster provider and capabilities.

Do not deploy an extra cAdvisor instance per Pod if the cluster already has an established collection path without evaluating cost, duplication, and permissions.

## 3. Measurement Foundations: Containers, cgroups, Namespaces, and Data Sources

On Linux, a container is not an independent virtual machine with its own kernel. It uses **Linux namespaces** to isolate visibility of certain resources and **control groups (cgroups)** to measure, limit, and schedule CPU, memory, I/O, and other resources. cAdvisor must be able to read these sources and correlate them with runtime metadata.

### Layers to Distinguish

1. **Process/application**: code generating CPU time, allocations, network I/O, and file writes.
2. **Container**: deployment unit managed by Docker or a runtime; has a name, ID, image, and associated cgroup.
3. **Cgroup hierarchy**: may include container cgroups, parent groups, Pods, QoS classes, or root groups. Parent statistics may **already include** child statistics.
4. **Host/kernel**: provides counters and enforces access; a cAdvisor container is itself constrained by mounts, namespaces, capabilities, and security policies.
5. **Exporter endpoint**: exposes only metrics that cAdvisor/runtime can collect and that are enabled.
6. **Prometheus**: stores only samples actually scraped after metric relabeling; missing metrics do not populate themselves.

**Critical consequence:** when cAdvisor emits metrics for multiple levels in the cgroup tree, an unconditional `sum(container_cpu_usage_seconds_total)` can **double-count parents and children**. Before building total resource dashboards, determine which series represent **leaf workloads** and which represent root/parent/infra containers.

### cgroup v1 vs. cgroup v2

| Aspect | cgroup v1 | cgroup v2 |
| --- | --- | --- |
| Hierarchy model | Controllers can follow separate trees | Unified hierarchy model |
| CPU quota/throttling | Usually tied to CFS controller | Typically uses CPU v2 controller info |
| Memory stats | v1 controller files | Field names/representations in v2 differ |
| I/O accounting | v1 block I/O controller | v2 I/O controller with different semantics |
| Metric availability | Depends on kernel/runtime/build | Also depends on kernel/runtime/build; not identical to v1 by default |

**Never invent a blanket rule like "cgroup v2 always lacks metric X."** The right approach is to identify the **host's** cgroup mode, exporter/runtime versions, inspect `/metrics` exposition, and cross-check actual data sources. Kernel/runtime upgrades can cause metrics to appear, disappear, change labels, or shift semantics.

## 4. Metric Groups Commonly Emitted by cAdvisor

The names below are **examples from cAdvisor's metric catalog**; actual presence depends on version, platform, permissions, and enabled/disabled metric groups. Only adopt production queries after verifying them on the real endpoint.

| Group | Metric | Type | Interpretation and unit |
| --- | --- | --- | --- |
| CPU | `container_cpu_usage_seconds_total` | Counter | Total CPU time consumed by the cgroup/container, **CPU seconds** |
| CPU user/system | `container_cpu_user_seconds_total`, `container_cpu_system_seconds_total` | Counter | CPU time in user/system mode, seconds |
| CPU throttling | `container_cpu_cfs_throttled_seconds_total` | Counter | Total throttled time, seconds, when provided |
| CPU throttling | `container_cpu_cfs_periods_total`, `container_cpu_cfs_throttled_periods_total` | Counter | Total quota periods and throttled periods |
| CPU limit | `container_spec_cpu_quota`, `container_spec_cpu_period` | Gauge | Quota/period info, applicable only when reflected by runtime |
| Memory | `container_memory_usage_bytes` | Gauge | Memory charged to the cgroup, bytes |
| Memory | `container_memory_working_set_bytes` | Gauge | Estimated working set, bytes; not synonymous with heap or RSS |
| Memory | `container_memory_rss`, `container_memory_cache` | Gauge | Memory accounting components, bytes |
| Memory limit | `container_spec_memory_limit_bytes` | Gauge | Visible memory limit, bytes; unlimited sentinel values need special handling |
| Network | `container_network_receive_bytes_total`, `container_network_transmit_bytes_total` | Counter | Total bytes received/transmitted over network |
| Network | `container_network_receive_errors_total` | Counter | Network receive errors per provided stats |
| Filesystem | `container_fs_usage_bytes`, `container_fs_limit_bytes` | Gauge | Filesystem space charged to container and related limit |
| I/O | `container_fs_reads_bytes_total`, `container_fs_writes_bytes_total` | Counter | Bytes read/written per I/O accounting |
| Lifecycle | `container_start_time_seconds`, `container_last_seen` | Gauge | Start timestamp / last observed timestamp |
| Host | `machine_cpu_cores`, `machine_memory_bytes` | Gauge | Host/machine capacity from cAdvisor's perspective |

**Do not treat a metric name as proof the metric always exists.** cAdvisor allows enabling/disabling metric groups; some features require specific builds, kernels, permissions, or runtimes. Standalone cAdvisor and kubelet's `/metrics/cadvisor` source can also differ.

### Reading Counters and Gauges

- **Counters** accumulate over time; usually use `rate(...[5m])` to obtain rate. Counters can reset when a container is recreated.
- **Gauges** represent values at scrape time; usually display directly or use `max_over_time`/`avg_over_time` over a window.
- `rate(container_cpu_usage_seconds_total[5m])` has units of **CPU-seconds/second = cores**. A value of 1.5 means an average usage equivalent to 1.5 CPU cores over the window—**not** "150% memory" or "150% CPU quota."
- `rate(container_network_receive_bytes_total[5m])` has units of **bytes/second**. Multiply by 8 for bits/second.
- `container_memory_working_set_bytes` is **bytes at measurement time**; do not apply `rate()` as if it were a Counter.

## 5. CPU Usage, CPU Quota, and CPU Throttling: Three Distinct Concepts

### 5.1. CPU Usage Is Measured in CPU Time

A container with two parallel threads each consuming roughly one core over 60 wall-clock seconds can accumulate nearly 120 **CPU-seconds**.

\[
\mathrm{CPU\ cores\ used} \approx \mathrm{rate}(\texttt{container\_cpu\_usage\_seconds\_total}[5m])
\]

Example:

```promql
rate(container_cpu_usage_seconds_total{job="cadvisor",image!=""}[5m])
```

Filtering `image!=""` in some Docker deployments helps exclude certain root cgroups or cgroups not mapped to an image; **it is not a universal filter across every runtime**. After inspecting raw labels, refine selectors to match true workload containers.

### 5.2. CPU Limit Is Not CPU Usage

A runtime may enforce quota/period limits. If quota is 50,000 microseconds and period is 100,000 microseconds, the corresponding limit is:

\[
\mathrm{CPU\ quota\ cores} = \frac{50000}{100000} = 0.5\ \mathrm{core}
\]

When the metrics are available:

```promql
# Quota/period values, usually expressed in the same time unit.
container_spec_cpu_quota{job="cadvisor"}
```

```promql
container_spec_cpu_period{job="cadvisor"}
```

If both metrics share matching label sets, dividing yields cores allowed by quota:

```promql
container_spec_cpu_quota{job="cadvisor"}
/
container_spec_cpu_period{job="cadvisor"}
```

**Warning:** an unset quota may be represented by a special value (e.g., negative), the metric may be absent, or label matching may not align. Only compute usage/limit ratios when a **finite, valid limit** is confirmed—never multiply by 100% against an "unlimited" or zero value. In Kubernetes, **CPU requests** and **CPU limits** are separate concepts; cAdvisor is not the authoritative source for all resource requests.

### 5.3. What Does CPU Throttling Signal?

When a cgroup is subject to a CPU quota, the kernel may temporarily prevent its processes from running during some quota periods. Useful metrics when supported:

```promql
# Fraction of quota periods throttled over a 5-minute window.
rate(container_cpu_cfs_throttled_periods_total{job="cadvisor"}[5m])
/
rate(container_cpu_cfs_periods_total{job="cadvisor"}[5m])
```

This ratio is the **fraction of quota periods with at least one throttling event**, not "percentage of CPU time lost" or percentage impact on latency. Verify the denominator is greater than 0 and series match the exact same container.

```promql
# How fast is cumulative throttled time increasing?
rate(container_cpu_cfs_throttled_seconds_total{job="cadvisor"}[5m])
```

Values from throttled seconds have kernel/cgroup-specific semantics; do not equate them with throttled-period fraction. When investigating whether throttling affects users, correlate with `http_request_duration_seconds`, queue latency, throughput, application errors, and actual quotas.

**Common trap:** low overall CPU usage **does not rule out** throttling. A multi-threaded workload can hit its quota limit well before host-wide CPU looks high. Conversely, a few throttled periods alone do not prove users are experiencing errors.

## 6. Memory Usage, Working Set, and RSS: Not Interchangeable

### Concepts to Distinguish

| Metric | Operational meaning | Common misconception |
| --- | --- | --- |
| `container_memory_usage_bytes` | Bytes charged to the cgroup, may include page cache and other components | Equating with application heap |
| `container_memory_working_set_bytes` | Estimated memory actively in use, typically calculated as usage minus inactive file cache | Equating with "unreclaimable memory" or heap size |
| `container_memory_rss` | RSS as accounted by exporter/kernel | Treating as total memory consumed by the container |
| `container_memory_cache` | Cache component | Treating all cache as a memory leak |
| `container_spec_memory_limit_bytes` | Visible memory limit if set | Treating a huge sentinel value as real host RAM or a finite memory limit |

Memory accounting fields are **not simple additive/subtractive buckets** unless you understand exact kernel/cgroup accounting. A Java process growing its heap may raise working set, yet working set can also fluctuate due to page cache or kernel accounting. For heap size, GC pauses, and allocation rate, use language/runtime-level metrics.

### PromQL Examples

```promql
# Observe raw working set for containers present in the active deployment.
container_memory_working_set_bytes{job="cadvisor",image!=""}
```

```promql
# Convert working set to MiB for dashboard display.
container_memory_working_set_bytes{job="cadvisor",image!=""}
/ 1024 / 1024
```

```promql
# Peak working set over 30 minutes (does not replace OOM detection).
max_over_time(
  container_memory_working_set_bytes{job="cadvisor",image!=""}[30m]
)
```

To compute limit utilization:

\[
\mathrm{Memory\ usage\ fraction}
=
\frac{\mathrm{Working\ set\ bytes}}{\mathrm{Memory\ limit\ bytes}}
\]

Only compute this when a finite, valid memory limit exists and metrics match the **exact same container**. Unbounded cgroups may report a very large sentinel value, some platforms omit limit metrics, and Kubernetes ResourceQuota/requests are not container cgroup memory limits. Never divide working set by a huge sentinel number and claim the container is near 0% of its limit.

### Is cAdvisor Enough to Diagnose OOMKilled?

No. Working set and usage show trends and proximity to limits, but an **OOM kill** event must be verified via Kubernetes Pod status, container termination reasons, runtime events, kernel logs, or dedicated monitoring sources. Memory failure/OOM event metrics may exist depending on runtime and config, yet no single cAdvisor metric should be treated as the universal source of truth for all OOM events.

A container can be killed quickly between two scrapes: a 15-second chart may **miss the spike** right before OOM. Combine events and application logs to explain it.

## 7. Network and Filesystem I/O: Metrics Dependent on Namespaces and Runtime

### Network

```promql
# Bytes/second received over the network.
rate(container_network_receive_bytes_total{job="cadvisor"}[5m])
```

```promql
# Bits/second transmitted.
8 * rate(container_network_transmit_bytes_total{job="cadvisor"}[5m])
```

These Counters may carry interface, container ID/name, or other dimensions. Before running `sum by(...)`, inspect **raw labels**: are there host interfaces, loopback, root cgroups, or shared network namespaces? On Kubernetes, networking is typically shared at the Pod level; a network metric may attach to the **Pod sandbox/infra container** rather than individual application containers inside the Pod. Never divide Pod bytes equally across containers and label it real per-container usage.

### Filesystem and Block I/O

```promql
# Bytes read from devices per second, when provided by the exporter.
rate(container_fs_reads_bytes_total{job="cadvisor"}[5m])
```

```promql
# Bytes written per second.
rate(container_fs_writes_bytes_total{job="cadvisor"}[5m])
```

```promql
# Filesystem capacity used by the container, when supported by the source.
container_fs_usage_bytes{job="cadvisor"}
```

Container I/O does not necessarily equal **total physical bytes written to real disks**. Page cache, overlay filesystems, bind mounts, volume drivers, device mapping, and runtime behavior can hide metrics or attribute them to different devices. Block I/O stats also do not automatically cover network filesystems, object storage, or logs handled outside the container's filesystem layer.

### What Is a Valid "Visibility Limit"?

If `container_fs_reads_bytes_total` is absent, check the OS, I/O controller support, host read permissions, enabled cAdvisor metric groups, and runtime metadata. **Do not turn a missing metric into 0 bytes/s**: one means "unable to measure," while the other means "measured and zero activity occurred."

## 8. Lab: Running cAdvisor and Prometheus with Docker Compose on Linux

This lab works best on a **Linux host running Docker Engine** where administrators allow experimentation. Mount examples in cAdvisor deployment guides typically access sensitive host paths and in some setups require elevated privileges. **Do not run this sample verbatim on production machines, untrusted shared hosts, or strictly hardened clusters.** On Docker Desktop, rootless Docker, Windows containers, or other runtimes, paths/devices may not exist or may only point inside Docker Desktop's Linux VM.

To avoid version guesswork, the lab illustrates **explicitly tagged** images `ghcr.io/google/cadvisor:v0.55.1` and `prom/prometheus:v3.5.0`. These are reference tags from official sources for lab use, **not claims about the latest or LTS release**. Before real deployments, check release notes, registry availability, vulnerability fixes, and pin image digests.

### 8.1. Prepare the Directory Structure

In a Linux shell:

```bash
mkdir -p cadvisor-prometheus-lab/config
cd cadvisor-prometheus-lab
```

Lab directory layout:

```text
cadvisor-prometheus-lab/
├── compose.yaml
└── config/
    └── prometheus.yml
```

### 8.2. Configure Prometheus

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: cadvisor
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets: ["cadvisor:8080"]
        labels:
          env: lab
          source: cadvisor
```

`prometheus:9090` and `cadvisor:8080` are **Docker Compose service names** on the project network, not public DNS names. Prometheus inside a container cannot use `127.0.0.1:8080` to reach cAdvisor in another container.

### 8.3. Docker Compose

Create `compose.yaml`:

```yaml
services:
  cadvisor:
    image: ghcr.io/google/cadvisor:v0.55.1
    restart: unless-stopped
    privileged: true
    devices:
      - /dev/kmsg:/dev/kmsg
    volumes:
      - /:/rootfs:ro
      - /var/run:/var/run:ro
      - /sys:/sys:ro
      - /var/lib/docker:/var/lib/docker:ro
      - /dev/disk:/dev/disk:ro
    ports:
      - "127.0.0.1:8080:8080"

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - cadvisor

volumes:
  prometheus-data:
```

**Mandatory security note:** This Compose file uses `privileged: true` and host mounts such as `/:/rootfs`, `/var/run`, and `/var/lib/docker`. This is a **very broad privilege model**, strictly for authorized lab hosts. In particular, mounting `/var/run` may expose the **Docker socket**: mounting it `:ro` **does not stop a process from connecting to the socket** and does not make Docker control read-only. Access to the Docker API can be equivalent to full host control. Production deployments require security review, restricted host access, network policies, authentication, and least-privilege alternatives suited to your platform.

**Practical limits of this Compose setup:**

- `/dev/kmsg` and `/dev/disk` may not exist, or security policies may block mounting them. If unavailable, **do not blindly force privileged configurations**; verify exact requirements for your image/cgroup/runtime and follow appropriate deployment docs.
- On Docker Desktop, mounts may point inside the **Docker Linux VM**, not the Windows/macOS host; do not infer cAdvisor sees all host OS processes/containers.
- `depends_on` only orders container creation; it **does not guarantee** cAdvisor is ready before the first scrape.
- Named volume `prometheus-data` holds Prometheus's TSDB; cAdvisor never writes directly to the TSDB volume.
- Ports bind to host loopback to avoid exposing endpoints externally in the lab. This does not replace firewalls, Docker permissions, or service policies.

### 8.4. Run and Verify

In the lab directory:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=100 cadvisor
docker compose logs --tail=100 prometheus
```

From the Linux host:

```bash
# Verify cAdvisor serves Prometheus text exposition.
curl -fsS http://127.0.0.1:8080/metrics

# Verify Prometheus is ready.
curl -fsS http://127.0.0.1:9090/-/ready

# Active targets status as JSON.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
```

Open `http://127.0.0.1:9090` on the host and check the `cadvisor` job on **Targets**. `up{job="cadvisor"}` should be **1** if scraping succeeds. If `up=0`, inspect `lastError` and logs before tweaking metric queries.

```promql
up{job="cadvisor"}
```

```promql
count(container_cpu_usage_seconds_total{job="cadvisor"})
```

```promql
container_memory_working_set_bytes{job="cadvisor"}
```

Real output may include the root cgroup and multiple groups/containers; never assume every series is a **single application container**. Inspect actual label sets before grouping sums.

## 9. Inspect Metrics and Labels at the Source Before Building Dashboards

On the host:

```bash
# View a few CPU metric lines if present.
curl -fsS http://127.0.0.1:8080/metrics \
  | grep '^container_cpu_usage_seconds_total' \
  | head -n 5

# Look up HELP/TYPE lines to confirm metric and unit.
curl -fsS http://127.0.0.1:8080/metrics \
  | grep -E '^# (HELP|TYPE) container_memory_working_set_bytes'
```

With many series, output can be lengthy; avoid dumping full expositions into public logs because labels can contain image/container/host metadata. Never assume labels `container`, `name`, `id`, `pod`, and `namespace` are identical across all endpoints.

### Illustrative Sample

```text
# HELP container_cpu_usage_seconds_total Cumulative cpu time consumed in seconds.
# TYPE container_cpu_usage_seconds_total counter
container_cpu_usage_seconds_total{id="/docker/abc...",image="nginx:example",name="web-demo"} 42.5
```

**This line is simplified for illustration**, not a guarantee cAdvisor always emits that exact label set. With Kubernetes/kubelet, you may see `namespace`, `pod`, `container` instead of Docker's `name`, plus multiple cgroup levels.

### Method for Choosing Workload Filters

1. Locate a specific container in `/metrics` or cAdvisor's detail UI and identify the labels that distinguish it.
2. Verify those same labels across CPU/memory/network/I/O, because **not every metric family shares the exact same label set**.
3. Exclude root/parent/infra cgroups when measuring application containers, while keeping them for separate analysis if needed.
4. Test queries across at least two real containers to confirm aggregations do not merge sources.
5. During container restarts or rollouts, check label churn; avoid relying on ephemeral IDs if dashboards need service-level continuity.

Do not blindly filter by `container!=""` on standalone Docker cAdvisor without verifying the `container` label actually exists. Conversely, on Kubernetes, Docker's `name` label may not be a stable dimension for Pod analysis.

## 10. PromQL CPU: Reading Cores Correctly and Finding Top Consumers

### 10.1. Measuring Cores Used

```promql
# Average CPU cores over 5 minutes for each filtered series.
rate(
  container_cpu_usage_seconds_total{job="cadvisor",image!=""}[5m]
)
```

In a Docker environment where the `name` label is verified as valid:

```promql
# Use only when name is reliably emitted by your cAdvisor.
sum by (instance, name) (
  rate(
    container_cpu_usage_seconds_total{
      job="cadvisor",
      image!="",
      name!=""
    }[5m]
  )
)
```

**Interpretation:** a result of 0.25 means the container used an average of 0.25 cores over 5 minutes; 2.0 means two cores. A multi-core machine allows total usage above one core. Do not label a dashboard axis "% CPU" if the query actually returns **cores**.

### 10.2. Top Containers

```promql
topk(
  5,
  rate(
    container_cpu_usage_seconds_total{
      job="cadvisor",
      image!=""
    }[5m]
  )
)
```

`topk` preserves each series's labels; if the input includes parent cgroups, root cgroups, duplicate streams, or extraneous labels, the top list can mislead. Build a canonical recording rule that already filters out unwanted groups.

### 10.3. CPU Throttling Does Not Replace Latency

```promql
rate(container_cpu_cfs_throttled_periods_total{job="cadvisor"}[5m])
/
rate(container_cpu_cfs_periods_total{job="cadvisor"}[5m])
```

A result of 0.2 with a valid denominator means roughly 20% of observed quota periods experienced at least one throttle event. It **does not mean** "CPU usage is 20%" or "latency increased by 20%." Cross-reference with application metrics and resource limits to evaluate impact.

### 10.4. Rate Windows and Short-Lived Containers

`rate(...[5m])` requires at least two samples in the window. A newly started container may lack enough samples; a very short-lived container may exit before Prometheus ever scrapes it. For short-lived jobs, add batch/job metrics, events, or other telemetry; **never conclude a container never ran solely because no cAdvisor series appeared**.

## 11. Selective PromQL for Memory, Network, and Disk I/O

### Memory

```promql
# Current working set, provided image is a valid label on the endpoint.
container_memory_working_set_bytes{job="cadvisor",image!=""}
```

```promql
# Peak working set over 15 minutes per series.
max_over_time(
  container_memory_working_set_bytes{job="cadvisor",image!=""}[15m]
)
```

Do not subtract `working_set - rss` and claim the difference is "completely reclaimable cache"; these metrics are not defined that simply on all kernels.

### Network Throughput

```promql
# Bytes/second received, preserving observed labels.
rate(container_network_receive_bytes_total{job="cadvisor"}[5m])
```

```promql
# Bytes/second transmitted.
rate(container_network_transmit_bytes_total{job="cadvisor"}[5m])
```

If the metric includes `interface`, be careful when summing interfaces: loopback, overlay/tunnel, and shared network namespaces can cause unexpected double-counting. Do not sum network usage across application containers in the same Pod when the data belongs to a shared network namespace.

### Filesystem I/O

```promql
# Bytes read per second.
rate(container_fs_reads_bytes_total{job="cadvisor"}[5m])
```

```promql
# Bytes written per second.
rate(container_fs_writes_bytes_total{job="cadvisor"}[5m])
```

Both metrics can be **absent** if unsupported by the kernel/controller/runtime or disabled in config. If output includes a `device` label, one container can emit multiple series across devices. Never sum every device and claim it represents physical disk writes; correlate with host I/O when analyzing bottlenecks.

### Emitting Containers Is Not Running Replicas

```promql
count(
  container_memory_working_set_bytes{job="cadvisor",image!=""}
)
```

This counts **selected series**, not actual containers or desired replicas. If one container emits multiple series by device/ID or the dataset contains parent cgroups, the count is skewed. For inventory, use Docker/Kubernetes/CMDB or dedicated orchestration sources.

## 12. Visibility Limits in Docker and Container Runtimes

### Linux Docker Engine

cAdvisor can gather host container stats when granted proper mounts, permissions, and runtime metadata. However:

- The Docker daemon may use cgroup v1/v2 and varied storage/network drivers.
- Image/container name info may be missing or change across versions/runtimes.
- Certain metrics require access to `/sys`, `/proc`, `/var/lib/docker`, devices, and cgroup controllers.
- Host root cgroups and container cgroups may both be emitted; parent/child numbers must not be added directly.
- Special filesystem mounts or host security hardening can cause disk/network metrics to disappear.

### Rootless Docker / User Namespace Remapping

Rootless mode or user-namespace remapping alters UID/GID mapping and system access rights. Reading the Docker socket, cgroups, or host devices from cAdvisor may fail or yield partial visibility. Do not work around this by blindly enabling `privileged` or mounting the entire host; consult runtime support docs, host policy, and appropriate telemetry alternatives.

### Docker Desktop on Windows/macOS

Docker Desktop generally runs Linux containers inside a **Linux VM**. When cAdvisor runs inside that VM/container, it observes containers in that environment, not native host CPU, processes, or memory like cAdvisor running directly on a Linux server. Paths like `/dev/kmsg`, `/dev/disk`, and `/var/lib/docker` may also be unavailable compared to Linux examples.

**Never label `machine_*` metrics as "Windows host CPU" if the actual source is Docker Desktop's VM.** This is especially important when bringing data into cross-platform Grafana dashboards.

### containerd, CRI-O, and Non-Docker Runtimes

Kubernetes may use containerd or CRI-O; standalone cAdvisor should not be configured assuming Docker metadata/sockets exist. Mapping from cgroups to container name, image, Pod, and namespace depends on the runtime. If the environment lacks expected metadata, use supported kubelet/CRI scrape paths or another exporter/inventory rather than fragile regexes over container IDs.

## 13. Kubernetes: Do Not Equate `/metrics/cadvisor` with Docker cAdvisor

In Kubernetes, Prometheus typically scrapes container/pod metrics via **kubelet**. A familiar endpoint is:

```text
https://<node-address>:10250/metrics/cadvisor
```

This is an **illustrative path**, not an instruction to open port 10250 to the Internet. Kubelet's secure port requires proper TLS, authentication, authorization, and RBAC; never scrape unprotected paths or embed real tokens in lab material. If your organization uses Prometheus Operator, inspect existing ServiceMonitor/PodMonitor/kubelet scrape configs to avoid scraping duplicate metrics.

### Provider Can Be cAdvisor or CRI

In clusters/versions supporting **Pod/Container stats via CRI**, kubelet can serve them on the same `/metrics/cadvisor` endpoint while pulling actual pod/container telemetry from the CRI runtime. Node/machine metrics may continue coming from cAdvisor. When supported by the environment/kubelet, inspect `kubelet_metrics_provider` with its `provider` label to see which provider is active. Do not assume older or newer kubelets always expose that exact metric.

**Important consequence:** sharing an endpoint path does not guarantee:

- Identical metric families when switching runtimes.
- Identical `namespace`, `pod`, `container` labels across all provider versions.
- Identical network/I/O semantics across every CRI implementation.
- Seamless historical continuity across upgrades without schema verification.

When upgrading Kubernetes/runtimes, compare exposition on **one node before and after** provider changes, test dashboards and recording/alerting rules, and monitor cardinality.

### Kubernetes Labels and Filtering Infra Containers

A common query pattern on clusters emitting `namespace`, `pod`, `container`:

```promql
sum by (namespace, pod, container) (
  rate(
    container_cpu_usage_seconds_total{
      job="kubelet",
      container!="",
      container!="POD",
      image!=""
    }[5m]
  )
)
```

**This is a conditional template**, valid only when the actual job is named `kubelet` and metrics contain those labels. Some providers/CRI versions omit certain labels, causing this selector to return an empty vector even when the endpoint is healthy. Inspect raw `container_cpu_usage_seconds_total` before relying on it.

`container="POD"` and `container=""` are often excluded on dashboards meant to show only application containers, but do not apply filters mechanically across all sources. Multi-container Pods may expose Pod-level and container-level cgroups; summing both causes overlap.

### cAdvisor Does Not Replace kube-state-metrics

cAdvisor reports **usage/limits observed by the kernel/runtime**. To analyze **requests, limits, desired replicas, Pod phase, restart/termination reasons, and owners**, Kubernetes operators typically need **kube-state-metrics** or orchestration APIs.

Example ratio of CPU usage to CPU limit when you have **both sources** and consistent matching labels:

```promql
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    job="kubelet", container!="", container!="POD"
  }[5m])
)
/
on (namespace, pod, container)
kube_pod_container_resource_limits{
  resource="cpu", unit="core"
}
```

This is a **design example requiring verification**, not a universal copy/paste formula. It works only when left/right labels match, KSM is configured, CPU limits are finite, and no duplicate series exist; with HA replicas or multiple scrape jobs, deduplication may be needed prior to vector matching.

CPU **requests** represent scheduler placement reservations, not hard quotas; CPU **limits**, when configured, enforce the quota cap. Never confuse `usage / request` with `usage / limit` or percentage of total node CPU.

## 14. Host, Pod, and Container Scope: Labeling to Avoid Wrong Sums

A dashboard might ask for "total CPU of the checkout service" across many containers. To compute it accurately, choose the right **measurement level**:

| Goal | Data source to use | Mistake to avoid |
| --- | --- | --- |
| CPU of one container | Verified leaf container/cgroup series | Taking host root cgroup and labeling it as a container |
| Total CPU of one Pod | Relevant application containers or known Pod-level series | Adding Pod parent + every child |
| CPU of one service | Sum of workload containers belonging to the service per stable inventory/labels | Adding duplicate HA scrapes or shadow jobs |
| Whole-node CPU | `node_exporter` or node/machine metrics with clear semantics | Summing cAdvisor containers and claiming it equals 100% of the node |
| Pod network | Provider-supported namespace/Pod-level data | Summing shared network namespace stats per container |
| Host filesystem | `node_exporter`/filesystem/OS | Using `container_fs_usage_bytes` as host free disk |

**Double-counting example:** if a container uses 0.5 cores and the Pod parent cgroup already includes that 0.5 cores, summing both displays 1 core even though actual usage is 0.5 cores. That is not a `rate` bug; it is an aggregation error mixing **parent and child series**.

### Recommendation for Recording Rules

Instead of repeating complex filters across every Grafana panel, define the "workload container" set once and write a recording rule with a clear label contract:

```yaml
groups:
  - name: container-usage-recording
    interval: 30s
    rules:
      - record: workload_container:cpu_usage_cores:rate5m
        expr: |
          sum by (instance, name) (
            rate(
              container_cpu_usage_seconds_total{
                job="cadvisor",
                image!="",
                name!=""
              }[5m]
            )
          )
```

**Example limitation:** this rule fits only a **Docker cAdvisor lab** with a reliable `name` label, not a standard Kubernetes template. In production, define canonical labels such as `cluster`/`node`/`namespace`/`pod`/`container` and avoid ingesting duplicates from multiple exporters. Recording rules create new series, adding TSDB/cardinality cost and requiring review of names, labels, and units.

## 15. Grafana: Designing Resource Dashboards with Context

A cAdvisor dashboard is most useful when it supports **drill-down**, displays explicit units, and distinguishes no-data states.

| Panel | Primary query/source | Unit | Operational question |
| --- | --- | --- | --- |
| Container CPU cores | `rate(container_cpu_usage_seconds_total[5m])` | cores | Is there CPU bursting or sustained load? |
| CPU throttling periods | `rate(throttled_periods)/rate(periods)` | fraction/% | Is the container constrained by quota? |
| Working set | `container_memory_working_set_bytes` | bytes/MiB/GiB | Is memory growing continuously? |
| Memory usage and limit | Usage/working set + trusted limit source | bytes, % when limit is finite | Is it approaching the limit? |
| Receive/transmit | `rate(container_network_*_bytes_total[5m])` | bytes/s or bits/s | On which interface is traffic rising? |
| FS read/write rate | `rate(container_fs_*_bytes_total[5m])` | bytes/s | Did I/O spike alongside latency? |
| Scrape health | `up{job="cadvisor"}` | 0/1 | Is cAdvisor being scraped? |
| Scope/provider | runtime, node, kubelet provider metadata | text | Does the data reflect Linux host, VM, Pod, or container? |

### Dashboard Variables

Create template variables only from labels **actually present** in the metrics: standalone Docker can use `instance`, `name`, `image`; Kubernetes can use `cluster`, `node`, `namespace`, `pod`, `container` when guaranteed by scrape/relabel configs.

Include a "Telemetry health" panel showing `up` and series counts of key families. If network metrics do not exist, display "No data / unsupported" rather than turning them into 0. A "zero-data pipeline" also warrants a separate alert if required by platform policy.

### Before–During–After Rollouts

When a rollout creates a new container ID, dashboards keyed by `id` split into multiple series; service-level dashboards should aggregate across **currently active workload containers**. Do not overlook the overlap period when old and new Pods coexist; total container usage can legitimately increase during rolling deployments, or inflate artificially from duplicate scraping.

## 16. Alerting: Resource Alerts Require Limits and Data Reliability

### 16.1. cAdvisor Scrape Alert

```yaml
groups:
  - name: cadvisor-health
    rules:
      - alert: CAdvisorScrapeDown
        expr: up{job="cadvisor"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus cannot scrape cAdvisor"
          description: "Check targets, Docker network, logs, and runtime permissions."
```

This rule catches targets **still in discovery whose scrapes fail**. If a target disappears from discovery, `up==0` returns nothing; cross-check with expected inventory or expected target counts.

### 16.2. High CPU Usage Alert by Cores

```yaml
groups:
  - name: cadvisor-resource-lab
    rules:
      - alert: ContainerHighCPUUsageLab
        expr: |
          rate(container_cpu_usage_seconds_total{
            job="cadvisor",image!="",name!=""
          }[5m]) > 0.8
        for: 10m
        labels:
          severity: info
        annotations:
          summary: "A container is using over 0.8 CPU cores on average"
```

**The 0.8 core threshold is a lab assumption, not a production threshold.** On a multi-core host, 0.8 cores may be normal; on a container limited to 0.5 cores, >0.8 may reflect misconfigured limits or unnormalized measurements. Base alerts on SLAs, quotas, requests/limits, workload profile, and user-facing signals.

### 16.3. Risk of Unbounded Memory

Memory limit percentage alerts must not run blindly on containers **without a memory limit**, as huge sentinel values produce skewed results. Without a finite limit, monitor working set trends, node memory pressure, OOM events, and workload-specific baselines. When using limits from KSM/APIs, normalize labels and verify the denominator before evaluating alerts.

### 16.4. Pair Throttling Alerts with Application Impact

In critical systems, combining sustained CPU throttling with latency/error-rate SLOs or queue buildup is far more actionable than a raw threshold. A few throttled periods do not mean every request slowed down; for latency-insensitive batch workloads, hitting quota may be intentional design.

### 16.5. Separate "No Data" Alerts from "Zero Value"

Three cases:

1. `up{job="cadvisor"} == 0`: target active, scrape failed.
2. `up{job="cadvisor"}` empty: target missing from discovery, dropped by relabeling, or not yet populated.
3. `container_memory_working_set_bytes` empty while `up=1`: exporter cannot see containers, metric disabled, or selector mismatch.

Each needs a **different investigation path**. Never use unconditional `or vector(0)` on memory or network dashboards, as it erases the distinction between "unmeasurable" and "measured zero."

## 17. Cardinality and Container Lifecycle

One host can run dozens to hundreds of containers, each emitting many series across CPU, memory, network, devices, and filesystems. Dynamic labels such as container ID, image digest, Pod UID, or deployment revision rotate on every rollout.

Estimate:

```text
80 containers x 200 series/container = roughly 16,000 series
400 containers x 200 series/container = roughly 80,000 series
```

These are **hypothetical estimates**, not guarantees from cAdvisor. Actual counts depend on enabled metric groups, interfaces/devices, parent/child cgroups, exporter labels, and workload churn rate.

### Churn and Retention

Containers deleted after a few minutes leave historical series behind until retention expires. If `id` rotates constantly, churn/newly created series can be high even when active container count is flat. Increasing TSDB retention keeps more historical series; it does not fix an unbounded label design.

### Avoid Uncontrolled Dynamic Labels

- Never put request/trace/user IDs or raw error text into metric labels.
- Evaluate whether to keep `container_label_*` from Docker metadata; environment/campaign/build labels can multiply series unnecessarily.
- Do not copy every orchestrator label into Prometheus simply because it is available.
- Consider dropping unused metric families, **first** auditing dashboards/rules/alerts that depend on them.
- When changing cAdvisor's metric selection flags, test exposition and schema before and after; never assume every metric family toggles identically across builds.

### PromQL to Inspect Series Counts

```promql
# Current CPU usage series from the cAdvisor job.
count(container_cpu_usage_seconds_total{job="cadvisor"})
```

```promql
# Total active head series across all of Prometheus.
prometheus_tsdb_head_series
```

```promql
# Samples scraped per cAdvisor target.
scrape_samples_scraped{job="cadvisor"}
```

```promql
# Scrape duration of cAdvisor.
scrape_duration_seconds{job="cadvisor"}
```

`prometheus_tsdb_head_series` reflects the **entire server**, not just cAdvisor. When cardinality climbs, compare before and after rollouts, check container/metric family counts, and identify high-cardinality labels. With HA Prometheus or duplicate cAdvisor jobs, also rule out double-scraping the same target.

## 18. Security: cAdvisor's Host Access Is an Architectural Decision

cAdvisor may require access to the host filesystem, cgroups, and runtime metadata. This makes cAdvisor **different from an application exporter serving only request counters**: overly broad privileges can leak host details or open a host access path.

### Risk Matrix

| Component | Benefit | Risk to control |
| --- | --- | --- |
| Mount `/sys`/`/rootfs` | Reads kernel/cgroup stats and host metadata | Exposes host information, touches namespace/LSM boundaries |
| Mount `/var/lib/docker` | Accesses Docker metadata and filesystem | May expose sensitive data depending on permissions/mounts |
| Mount `/var/run` | May be needed for runtime socket | `docker.sock` allows sending API commands; `:ro` does not block socket connections |
| `privileged: true` | Allows host testing with fewer capability limits | Very broad privilege, unacceptable by default in hardened environments |
| HTTP port 8080 | Easy for Prometheus to scrape | May leak names/images/IDs/metadata; never expose publicly |
| Container metadata labels | Grouping by service/team | Labels can contain sensitive info and inflate cardinality |

**Priority safeguards:**

1. Place cAdvisor on an internal network accessible only to Prometheus or collectors; protect endpoints with TLS/auth/reverse proxy where needed.
2. Check if existing kubelet/CRI metrics, platform-managed agents, or **less-privileged** mechanisms work before granting `privileged`.
3. Audit exact mounts, capabilities, runtime sockets, and SELinux/AppArmor/Pod Security policies in your environment.
4. Never expose cAdvisor or the Docker socket to the Internet, and do not mount the Docker socket into arbitrary Pods by default.
5. Pin approved image digests, apply regular security updates, and monitor image/runtime advisories.
6. Keep secrets and PII out of metric labels; secure the Prometheus API and Grafana accordingly.
7. Store exporter/scrape configs in version control, validate with `promtool`, and review relabeling effects on series.

**The lab's `privileged` setting demonstrates host-access requirements, not a verbatim production recommendation.**

## 19. Runbook: cAdvisor Missing Metrics or Charts Not Matching

| Symptom | Possible causes | Verification steps |
| --- | --- | --- |
| cAdvisor container fails to start | Wrong image/arch, missing `/dev/kmsg`, blocked mounts/permissions | `docker compose logs cadvisor`, verify Linux host and mounts/devices |
| HTTP `/metrics` unreachable from host | Port 8080 unpublished, container not ready, firewall/network | `docker compose ps`, `curl 127.0.0.1:8080/metrics` |
| `up{job="cadvisor"}=0` | Scrape URL, DNS/port, timeout, or cAdvisor error | Targets page, `lastError`, Prometheus logs |
| `up=1` but missing `container_cpu_usage_seconds_total` | Metric disabled, exporter sees no containers/cgroups, bad selector, metric relabel drop | Inspect raw `/metrics`, check flags/runtime, raw PromQL |
| CPU/memory present but no disk I/O | I/O controller, kernel, mount, permission, build/metric groups | Check cgroups, source support, and metric family flags |
| Working set differs from app stats | Page cache, RSS, heap semantics, sample timing | Compare heap/GC, host pressure, runtime events, and memory accounting |
| "150%" CPU misread as error | Query multiplies core usage by 100 without normalizing quota | Check core units, quota/period/limit, host core count |
| CPU throttling missing | Runtime sets no quota, metric family unsupported/disabled | Check actual CPU limits and raw metrics |
| Network bytes zero or missing | Shared network namespace, Pod sandbox, disabled metrics | Inspect `container_network_*`, Pod/network provider, and interfaces |
| PromQL in K8s fails on empty `name` | Labels differ from standalone Docker | Inspect raw `namespace/pod/container` labels and provider |
| Dashboard double-counts | Scraping two jobs, HA streams, summing root/parent + child | Check targets/jobs, cgroup hierarchy, and final labels |
| TSDB/cardinality spikes on deploy | New container IDs, exporter emits many labels, duplicate scraping | Inspect series count and churn, ID labels, jobs |
| Data vanishes after runtime upgrade | cgroup v1→v2, containerd/CRI-O, kubelet CRI provider, RBAC | Diff exposition before/after, kernel/runtime/provider |
| OOMKill without visible memory spike | Scrape interval missed burst, missing events | Check Kubernetes events/termination reason, kernel logs |
| Docker Desktop only shows VM | cAdvisor runs inside the Linux VM | Verify the exporter's actual host scope |

### Ordered Runbook

**Step 1 — Determine scope:** bare-metal/VM Linux host, Docker Desktop VM, Kubernetes node, or rootless runtime? Verify cgroup mode, container runtime, and exporter version.

**Step 2 — Check process:** is the cAdvisor container running and `/metrics` directly reachable? If not, check logs, permissions, mounts, devices, and security policies.

**Step 3 — Check Prometheus:** correct job, `up`, target URL, scrape errors, network namespace, scrape timeout. Confirm the same endpoint is not scraped twice.

**Step 4 — Check exposition:** inspect **raw** metric names and label sets on `/metrics`, distinguishing truly missing metrics from bad query selectors.

**Step 5 — Check container identity:** match Docker/Kubernetes inventory against `id/name/image` or `namespace/pod/container` labels; identify root/parent/infra series.

**Step 6 — Verify semantics:** CPU time vs. cores/quota; memory usage vs. working set/RSS; network by namespace; I/O by device/volume. Cross-check application metrics and OS/CRI events when needed.

**Step 7 — Check recent changes:** did kernel, cgroup, runtime, cAdvisor, kubelet/CRI provider, or relabeling updates alter metrics/labels?

**Step 8 — Remediate:** adjust config/permissions per policy, test on one node, verify dashboards/alerts, and roll out carefully. Never paper over "no metric" by forcing `or vector(0)`.

## 20. Exercises with Guided Answers

### Exercise 1 — Reading CPU Cores Correctly

A container has `rate(container_cpu_usage_seconds_total[5m]) = 1.4`. Does that mean it is at "140% over its CPU quota"?

**Answer:** cannot tell yet. The value is **1.4 CPU cores on average**. If the quota is 2 cores, that is 70% of quota; if no quota is set, "% of quota" does not apply. Verify leaf container identity, limit, and actual quota metrics before concluding.

### Exercise 2 — Memory Working Set

A container has `container_memory_usage_bytes = 1.2 GiB` and `container_memory_working_set_bytes = 800 MiB`. Can you conclude the application's heap is exactly 800 MiB?

**Answer:** no. Working set is a cgroup accounting estimate, not heap; nor does the difference simply equal "guaranteed reclaimable cache." Use runtime/heap metrics alongside page cache, RSS, and memory limit context.

### Exercise 3 — Network Metrics in Kubernetes

Two application containers in one Pod lack separate network receive series; only the Pod sandbox/infra container has them. Is the system broken?

**Answer:** not necessarily. Pods normally share a network namespace; the provider may attach network stats at the Pod/sandbox level. Inspect labels and sources rather than dividing Pod bytes evenly across containers and claiming it as real per-container telemetry.

### Exercise 4 — Parent and Child cgroups

Raw metrics include an `id="/"` series and many child series. A dashboard runs:

```promql
sum(rate(container_cpu_usage_seconds_total{job="cadvisor"}[5m]))
```

Why can the result exceed total workload CPU?

**Answer:** parent/root cgroups may **already include** child CPU time. Summing every series causes double counting. Filter to leaf/application cgroups or use host CPU sources depending on analysis goal.

### Exercise 5 — Missing Disk I/O Metrics

`up{job="cadvisor"} = 1`, CPU and memory appear, but `container_fs_reads_bytes_total` is missing. Should you fill `0` in the panel or grant unrestricted host privileges?

**Answer:** neither. First verify whether the metric is disabled, whether the cgroup/kernel/runtime supports I/O accounting, and which mounts/permissions are approved. A missing metric means **unobservable**, not 0 bytes/s. Only grant additional permissions after security review.

### Exercise 6 — Docker Desktop

cAdvisor runs inside Docker Desktop on a macOS laptop and reports `machine_memory_bytes` smaller than the laptop's physical RAM. Could this be a bug?

**Answer:** not necessarily. cAdvisor sees Docker Desktop's **Linux VM**, not the full macOS host. Document the source scope clearly and use a host-native exporter if you want native OS measurements.

### Exercise 7 — Comparing CPU Usage to Request and Limit in Kubernetes

A Pod has CPU request 0.25 cores, CPU limit 1 core; cAdvisor measures 0.5 cores usage. Compute:

- Usage/request: `0.5/0.25 = 2` (200% of request).
- Usage/limit: `0.5/1 = 0.5` (50% of limit).

**Explanation:** the two ratios serve different purposes. Request is not a hard quota. Limit is the basis for measuring usage against enforced cap; verify cgroups/provider and labels before charting.

### Exercise 8 — cAdvisor and SLOs

The cAdvisor dashboard shows high CPU usage and CPU throttling, yet request p95 latency remains healthy. Should you declare an SLO breach?

**Answer:** no. SLOs must be measured using **application signals**, such as request latency and error budget. cAdvisor supplies resource evidence and potential root cause, not a replacement for request latency and error-rate metrics.

### Exercise 9 — Docker Socket Risk

In the cAdvisor Compose file, an operator mounts `/var/run:/var/run:ro` and concludes the Docker socket cannot be written to because the volume is read-only. True or false?

**Answer:** false. A `:ro` bind mount does not turn a UNIX socket into a read-only API interface. If a container can connect to the Docker socket, it can invoke API actions allowed by socket permissions. Protect or avoid granting unnecessary runtime socket access.

### Exercise 10 — Upgrading Kubelet/CRI Provider

After an upgrade, some metrics on `/metrics/cadvisor` remain, but `namespace/pod/container` labels disappear. Dashboards show No data. Should you immediately add `or vector(0)`?

**Answer:** no. Inspect the provider (cAdvisor/CRI), runtime versions, feature gates, and real exposition; diff labels before and after. Update configs/metric contracts or select supported sources, and test alerts and queries. Fake zeros mask telemetry outages.

## 21. Production Deployment Checklist and Further Reading

### Checklist

- [ ] Identified exact **scope**: Linux host, Docker Desktop VM, Kubernetes node, or Pod.
- [ ] Verified runtime, cgroup v1/v2, and cAdvisor/kubelet/CRI provider versions.
- [ ] `/metrics` or `/metrics/cadvisor` is scraped with proper auth/TLS/network policy.
- [ ] Host mount and runtime socket permissions passed security review; `:ro` is not treated as restricting the Docker API.
- [ ] `up` and raw metric families inspected directly; missing metrics are not treated as 0.
- [ ] CPU PromQL uses **cores** properly; quota ratios are computed only with finite valid limits.
- [ ] Memory working set is not mislabeled as heap, and OOMs are verified via events/runtime.
- [ ] Network metrics are interpreted by network namespace/Pod, and I/O by actual device/filesystem.
- [ ] Root/parent cgroups, infra containers, and duplicate scrape streams are appropriately excluded.
- [ ] Docker/Kubernetes labels are verified; `name`, `id`, `namespace`/`pod`/`container` are not assumed universal.
- [ ] Recording/alerting rules and Grafana dashboards tested before/after exporter, runtime, or kubelet upgrades.
- [ ] Prometheus scrape/TSDB resources, label cardinality, and churn stay within budget.
- [ ] Missing cAdvisor targets, scrape DOWN states, and missing critical metric families are monitored separately.
- [ ] Runbook covers **runtime → exporter → scrape → metric labels → PromQL**.

### References for Checking Your Running Version

- **Google cAdvisor — project and Docker examples:** https://github.com/google/cadvisor
- **cAdvisor — Prometheus metrics reference:** https://github.com/google/cadvisor/blob/master/docs/storage/prometheus.md
- **cAdvisor — runtime options, enabled/disabled metric groups:** https://github.com/google/cadvisor/blob/master/docs/runtime_options.md
- **Kubernetes — CRI Pod & Container Metrics:** https://kubernetes.io/docs/reference/instrumentation/cri-pod-container-metrics/
- **Kubernetes — System Component Metrics:** https://kubernetes.io/docs/concepts/cluster-administration/system-metrics/

These links provide version-specific references for lab and production work. What cAdvisor actually emits depends on your system; always inspect `/metrics`, target labels, cgroup mode, and provider before basing alert thresholds on a metric.

**Conclusion:** cAdvisor gives Prometheus visibility into **container resource consumption signals**, from CPU time, working set, and networking to I/O and throttling. Those metrics are only accurate when you know **which container, which cgroup level, which host scope, and which runtime source** they represent. In Docker, control host privileges; in Kubernetes, understand kubelet and potential CRI provider shifts; in PromQL, prevent double-counting and keep units clear. Combining cAdvisor with node metrics, application metrics, TSDB, recording/alerting rules, and Grafana along these boundaries yields dependable container observability instead of dashboards that look complete yet lead to wrong conclusions.