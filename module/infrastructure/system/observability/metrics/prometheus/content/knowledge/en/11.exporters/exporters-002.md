# Node Exporter for Operating System and Host Resources

## 1. What Problem Does Node Exporter Solve?

In an **OBSERVABILITY_METRICS_PROMETHEUS** system, self-instrumented applications can report request counts, latency, and business errors. Yet when an application slows down or stops responding, operators also need to know **whether the host is out of RAM, CPU-saturated, nearly out of filesystem space, disk I/O-bound, or experiencing network errors**. That is the set of signals provided by **Prometheus Node Exporter**.

**Node Exporter** is a process running on the host or in an environment granted access to observe the host; it collects operating system, kernel, and hardware telemetry via *collectors*, then exposes metrics in Prometheus format, typically on the HTTP `/metrics` endpoint on **port 9100**. Prometheus periodically **scrapes** this endpoint, stores samples in TSDB, uses PromQL to compute trends, and evaluates recording/alerting rules; Grafana can visualize the corresponding charts.

Node Exporter is **not** an agent that pushes metrics via Pushgateway by default, is not a log/trace collector, does not generate CPU profiles, and does not replace application or container metrics. It provides foundational measurements that help identify root causes when application SLOs degrade.

```mermaid
flowchart LR
    K["Linux kernel / procfs / sysfs<br/>CPU, RAM, disk, network"] --> E["Node Exporter<br/>collectors /metrics :9100"]
    E -->|"HTTP scrape response"| P["Prometheus<br/>scrape_interval"]
    P --> T[("TSDB<br/>series + labels + samples")]
    T --> Q["PromQL / recording rules<br/>alerting rules"]
    Q --> G["Grafana"]
    Q --> A["Alertmanager"]
    APP["Application<br/>/metrics"] --> P
```

In practice, **Prometheus actively sends HTTP GET requests to the exporter**. The exporter → Prometheus arrow in the diagram represents the **response** path; the exporter does not push samples to Prometheus in default mode.

### Learning Objectives

After this lesson, you will be able to:

1. Install and scrape Node Exporter on Linux, and properly observe the host when running via Docker.
2. Distinguish OS **Counter** and **Gauge** metrics; apply `rate()` in PromQL in the right places.
3. Calculate non-idle CPU ratio, available RAM, filesystem capacity, network throughput, and disk I/O.
4. Distinguish **exporter down**, **scrape down**, **single collector failure**, and **actual resource saturation**.
5. Design labels, Grafana dashboards, and alerts that avoid misinterpretation and unnecessary cardinality.

## 2. Collector Architecture and Support Scope

Node Exporter consists of multiple specialized collectors. On Linux, most information is read from `/proc`, `/sys`, syscalls, or kernel interfaces without requiring instrumentation code inside applications.

| Collector / group | Typical data source | Common metrics | Question answered |
| --- | --- | --- | --- |
| `cpu` | Cumulative kernel CPU states | `node_cpu_seconds_total` | How much time is the CPU spending in idle/user/system/iowait? |
| `meminfo` | `/proc/meminfo` | `node_memory_MemTotal_bytes`, `node_memory_MemAvailable_bytes` | How much RAM remains available? |
| `filesystem` | Filesystem/mounts info | `node_filesystem_size_bytes`, `node_filesystem_avail_bytes` | Which volume is nearly full or read-only? |
| `diskstats` | Block-device statistics | `node_disk_read_bytes_total`, `node_disk_written_bytes_total` | How many bytes per second are read/written on disk? |
| `netdev` | Interface statistics | `node_network_receive_bytes_total`, `node_network_transmit_bytes_total` | What is the network traffic per interface? |
| `loadavg` | Kernel load averages | `node_load1`, `node_load5`, `node_load15` | Are runnable/uninterruptible queues elevated? |
| `uname`, `time` | Kernel identity, clock | `node_uname_info`, `node_time_seconds` | Which host is it, is the clock skewed? |
| `stat`, `vmstat` | Kernel statistics | `node_boot_time_seconds` and specialized metrics | Host uptime, kernel state |

**Version note:** the default list of collectors, labels, and exact metrics varies across operating systems, kernels, and Node Exporter versions. The names in the table are common Linux examples; do not expect every metric to appear on every machine.

### Default Collectors and Optional Collectors

Many collectors are enabled by default. Others should only be enabled when needed because they can:

- Require additional privileges (e.g., systemd or specific kernel info).
- Generate large numbers of series due to high counts of devices, mountpoints, interfaces, or system units.
- Increase scrape duration.
- Depend on the specific OS/Linux distribution.

For example, the **`systemd`** collector (when version and permissions allow) can expose systemd unit states; the **`textfile`** collector ingests metrics from files produced by external scripts. Do not enable every collector just to "get more metrics" before defining operational questions and cardinality budgets.

Inspect binary options:

```bash
./node_exporter --help
```

Read the flags for the exact version you are running rather than assuming every flag exists in all releases.

## 3. Installing Node Exporter on a Linux Host

This is a minimal hands-on workflow on Linux. For production environments, use an organization-controlled installation process, pick the release matching the CPU architecture, verify checksums/signatures if provided by the publisher, and run under an unprivileged user.

### Step 1 — Prepare the Binary

Download the official release matching your OS/architecture from [prometheus/node_exporter releases](https://github.com/prometheus/node_exporter/releases), extract it, and check the version. The commands below assume the binary is in the current directory:

```bash
./node_exporter --version
./node_exporter --help
```

Do not treat a filename or `latest` tag alone as sufficient guarantee of binary integrity. This lesson does not pin a single version number since each environment has its own upgrade policy.

### Step 2 — Test on Loopback

```bash
./node_exporter --web.listen-address="127.0.0.1:9100"
```

Open another terminal:

```bash
curl -fsS http://127.0.0.1:9100/metrics | head -n 25
```

Seeing `# HELP`, `# TYPE`, and `node_*` samples indicates the endpoint is serving metrics. This check only proves the exporter **is responding**; you still need to verify Prometheus scrapes it successfully and collectors provide accurate data.

Binding `127.0.0.1` only accepts connections from the same host/network namespace. If Prometheus runs on another host, configure the listen address and firewall/transport **in a controlled manner**. Never expose port 9100 publicly to the Internet: host metrics can reveal sensitive infrastructure details.

### Step 3 — Run as a Service

An **illustrative** systemd unit for a binary installed at `/usr/local/bin/node_exporter`:

```ini
[Unit]
Description=Prometheus Node Exporter
After=network-online.target
Wants=network-online.target

[Service]
User=node_exporter
Group=node_exporter
Type=simple
ExecStart=/usr/local/bin/node_exporter --web.listen-address=127.0.0.1:9100
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=multi-user.target
```

Before applying, **create a non-login `node_exporter` user/group**, set appropriate file permissions, and save the unit in the standard systemd location (e.g., `/etc/systemd/system/node_exporter.service`). Then:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now node_exporter
sudo systemctl status node_exporter
sudo journalctl -u node_exporter -n 50 --no-pager
```

Do not use this unit unchanged if Prometheus scrapes from another host: `127.0.0.1` will block remote connections. In production, consider binding to a **management network** and applying firewall/ACL rules, HTTPS, and authentication where appropriate.

### Windows Case

**Node Exporter is primarily built for Unix/Linux operating systems.** To collect Windows host metrics, typically use **windows_exporter** with its own collectors/metric names rather than running Linux Node Exporter inside Docker Desktop and treating it as Windows host metrics. The `node_*` queries in this lesson focus on Linux.

## 4. Configuring Scrape in Prometheus

When Node Exporter and Prometheus are on the **same Linux host**:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: node
    metrics_path: /metrics
    static_configs:
      - targets:
          - "127.0.0.1:9100"
        labels:
          environment: lab
          role: worker
```

This is a `prometheus.yml` configuration **when the Prometheus server also runs directly on the host**. If Prometheus runs inside a container on its own network, `127.0.0.1` is the **container's** loopback, not the host's Node Exporter. Replace the target with an address actually reachable from where Prometheus runs.

If Node Exporter runs on multiple machines:

```yaml
scrape_configs:
  - job_name: node
    scrape_interval: 15s
    static_configs:
      - targets:
          - "node-01.internal:9100"
          - "node-02.internal:9100"
          - "node-03.internal:9100"
        labels:
          environment: production
```

On a successful scrape, Prometheus adds target labels `job="node"` and `instance` from the final endpoint (unless overridden). These are critical labels to **distinguish hosts**. Never assign the same `instance` to all targets, because colliding series identities can cause ingestion errors and mix CPU/RAM data across hosts.

**When the fleet changes frequently**, use file service discovery, DNS SD, Kubernetes SD, or another suitable discovery mechanism instead of maintaining static lists manually. Target relabeling can add `cluster`, `role`, and `environment` labels; control dynamic labels to limit series churn.

### Validate Configuration and Reload

```bash
promtool check config /etc/prometheus/prometheus.yml

# If Prometheus runs as a Linux process and the exact PID has been identified:
kill -HUP "$PROMETHEUS_PID"
```

Or use HTTP `POST /-/reload` **only when** Prometheus was started with `--web.enable-lifecycle` and the admin endpoint is protected. Editing the config file does not automatically update targets in the running process.

Verify in Prometheus:

```promql
up{job="node"}
scrape_duration_seconds{job="node"}
scrape_samples_scraped{job="node"}
```

`up=1` indicates **Prometheus scraped successfully**, but does not prove every collector succeeded. `up=0` means the target scrape failed; if a target was removed from discovery, **`up` may not exist at all**.

## 5. Node Exporter in Docker: Observing the Right Host

A typical Linux container sees the container's **filesystem, network, and namespaces** depending on configuration. If you simply run the default Node Exporter image in Docker and scrape it, several metrics may reflect the **container environment** rather than the Linux host you want to monitor.

On **Docker Engine running directly on Linux**, a common approach is sharing host namespaces and root filesystem as in this example:

```yaml
services:
  node-exporter:
    image: prom/node-exporter:v1.9.1
    network_mode: host
    pid: host
    command:
      - "--path.rootfs=/host"
      - "--web.listen-address=127.0.0.1:9100"
    volumes:
      - "/:/host:ro,rslave"
    restart: unless-stopped
```

Key settings:

| Setting | Purpose |
| --- | --- |
| `network_mode: host` | Runs in the host network namespace; port 9100 is on the host network |
| `pid: host` | Grants access to the host PID namespace when process visibility is needed |
| `/:/host:ro,rslave` | Mounts the host root filesystem **read-only**, with appropriate mount propagation |
| `--path.rootfs=/host` | Tells Node Exporter the host root filesystem path when reading system paths |
| `--web.listen-address=127.0.0.1:9100` | Avoids exposing metrics on all interfaces in a single-host lab |

**This is a Linux-host-specific example**, not a portable configuration across Docker Desktop on Windows/macOS. Docker Desktop generally runs Linux containers inside a virtual machine; in that case the exporter may measure **Docker's Linux VM**, not the actual CPU/RAM/disk of the Windows/macOS host OS. On Kubernetes, evaluate DaemonSet host filesystem/namespace mounts, security contexts, and network policies from a vetted chart/operator.

### Access Privilege Warning

Mounting `/:/host:ro`, even read-only, exposes many sensitive host paths and metadata to the container process. Assess risk, restrict container privileges, and protect the endpoint. Do not grant `privileged: true` or mount the Docker socket just to get Node Exporter running; if a specific collector requires extra capabilities, add them only after validating the requirement.

If you want Prometheus to scrape from a container on the same Linux host, you can:

- Run Prometheus in the **host network namespace** and query `127.0.0.1:9100`; or
- Keep Prometheus on a bridge network, provide a route to the host on an allowed internal port, and adjust Node Exporter's listen address accordingly.

Do not put target `localhost:9100` inside a bridge-networked Prometheus container expecting it to reach a host-networked Node Exporter.

## 6. Understanding Labels and Metric Types Before Writing PromQL

Node Exporter has two groups of labels:

1. **Target labels** attached by Prometheus: `job`, `instance`, `environment`, `cluster`, etc.
2. **Metric-specific labels** emitted by collectors: `cpu`, `mode`, `device`, `mountpoint`, `fstype`, `operstate`, etc., depending on the metric.

Illustrative samples:

```text
node_cpu_seconds_total{cpu="0",mode="idle"} 45032.12
node_cpu_seconds_total{cpu="1",mode="system"} 2920.42
node_memory_MemAvailable_bytes 6543210496
node_filesystem_avail_bytes{device="/dev/sda1",fstype="ext4",mountpoint="/"} 52428800000
node_network_receive_bytes_total{device="eth0"} 872346120
```

Examples represent **cumulative or instantaneous values depending on type**:

| Group | Prometheus type | Typical query |
| --- | --- | --- |
| `node_cpu_seconds_total` | **Counter** | `rate(...[5m])` to find CPU time fraction per second by mode |
| `node_disk_read_bytes_total` | **Counter** | `rate(...[5m])` to calculate bytes/s |
| `node_network_receive_bytes_total` | **Counter** | `rate(...[5m])` to calculate bytes/s |
| `node_memory_MemAvailable_bytes` | **Gauge** | Use directly or divide by total RAM |
| `node_filesystem_avail_bytes` | **Gauge** | Compare against total filesystem size |
| `node_load1` | **Gauge** | 1-minute load average value |
| `node_boot_time_seconds` | **Gauge** | Unix timestamp of host boot |

**Rule:** Counters increase cumulatively and can reset on reboot; use `rate()`/`increase()` to measure rate of change. Gauges can rise and fall naturally, so read them directly or use `*_over_time()` when needed. Never run `rate()` on current RAM size and call the result "RAM in use."

## 7. CPU: Non-Idle Time Fraction and Interpretation Limits

Core metric:

```promql
node_cpu_seconds_total{job="node"}
```

Each **logical CPU** has multiple `mode` values such as `idle`, `user`, `system`, `iowait`, `irq`, `softirq`, `steal`, etc., depending on OS/kernel. For one CPU, `rate(node_cpu_seconds_total{mode="idle"}[5m])` approximates the fraction of time that CPU spent idle over the 5-minute window.

### Non-Idle Time Percentage per Host

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

Explanation:

1. `rate(...[5m])` converts cumulative idle seconds into **idle seconds per second** for each core.
2. `avg by(instance)` averages the idle fraction across all logical CPUs of a host.
3. `1 - idle` gives the **non-idle** fraction; multiplying by 100 yields percentage.

For example, a machine with four logical CPUs has idle rates of `0.2, 0.4, 0.6, 0.8`. Average idle is `0.5`, so non-idle is **50%**. Do not sum the four values and treat the result as a 0–100% scale; summing yields values scaled by core count.

**Interpret carefully:** on Linux, `iowait` is accounted by the kernel separately from `idle`; calculating `1 - idle` includes iowait and **is not strictly equal to time the CPU spent executing useful work**. When diagnosing bottlenecks, examine `mode="iowait"`, `steal`, and other modes individually rather than looking at a single CPU% number.

### Viewing CPU by Mode

```promql
100 * avg by (instance, mode) (
  rate(node_cpu_seconds_total{job="node"}[5m])
)
```

A stacked chart by mode shows how much CPU time is in user/system/idle/iowait/steal. The sum across modes may vary depending on kernel accounting, architecture, and present `mode` labels; do not assume all machines share the exact same set of modes.

### Logical CPU Count and Load

```promql
# Number of logical CPUs currently exposed by the exporter
count by (instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)

# Current 1-minute load average
node_load1{job="node"}
```

Linux load average **is not a CPU percentage**: it includes runnable tasks and certain uninterruptible tasks waiting on events (such as I/O). You can compare load against logical CPU count to recognize pressure, but do not conclude "load 4 means 400% CPU" on every machine.

### When Should CPU Alerts Fire?

A threshold like "non-idle above 90% for 15 minutes" is a clear starting point, though insufficient for diagnosis. Check **sustained duration**, iowait/steal, application load, saturation, and CPU quotas when running containers. Node Exporter observes the host and **does not fully measure per-container CPU usage**; cgroup/cAdvisor/kubelet metrics or an appropriate exporter are needed to separate container workloads.

## 8. RAM: Distinguishing Free, Available, and Cache

On Linux, `node_memory_MemFree_bytes` is only completely unused RAM; the kernel uses RAM for page cache and buffers, reclaiming them when applications need memory. Therefore, **`MemAvailable` is more useful than `MemFree` for estimating how much RAM remains allocatable to applications without swapping**.

```promql
node_memory_MemTotal_bytes{job="node"}
node_memory_MemAvailable_bytes{job="node"}
node_memory_MemFree_bytes{job="node"}
```

### Non-Available RAM Percentage

```promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{job="node"}
  /
  node_memory_MemTotal_bytes{job="node"}
)
```

This returns results per `instance` when both metrics share the same label set. It represents the **percentage of RAM not available according to the kernel's estimate**, not strictly equivalent to a single process's resident memory or total "used" RAM as reported by every OS tool.

### Swap: Do Not Overlook It When the System Is Low on RAM

```promql
node_memory_SwapTotal_bytes{job="node"}
-
node_memory_SwapFree_bytes{job="node"}
```

This query returns swap bytes currently in use; if swap is unconfigured, total can be 0. Do not divide `SwapFree/SwapTotal` without guarding against a zero denominator. To see **swap activity**, pair this with corresponding VMstat metrics if provided by the collector/OS rather than inspecting swap usage alone.

### Distinguishing Host RAM from Container RAM

A Linux machine may have 64 GiB of RAM where a container with a 2 GiB limit gets OOM-killed while **host** `MemAvailable` remains very high. Node Exporter sees the host overview and **does not replace container memory limit/working set metrics**. In Kubernetes, also use kubelet/cAdvisor or the corresponding metrics stack.

## 9. Filesystem: Available Space, Read-Only State, and Mountpoints

Node Exporter exposes common gauges:

- `node_filesystem_size_bytes`: total filesystem capacity.
- `node_filesystem_avail_bytes`: capacity **available to non-root users**.
- `node_filesystem_free_bytes`: free space in the filesystem, which may include reserved blocks.
- `node_filesystem_readonly`: read-only status, equal to 1 when read-only.

### Filesystem Space Below 10%

```promql
100 *
node_filesystem_avail_bytes{
  job="node",
  fstype!~"tmpfs|overlay|squashfs",
  mountpoint!~"/(proc|sys|dev)($|/.*)"
}
/
node_filesystem_size_bytes{
  job="node",
  fstype!~"tmpfs|overlay|squashfs",
  mountpoint!~"/(proc|sys|dev)($|/.*)"
}
```

This expression returns **percentage available**, not percentage used. Filtering temporary/virtual filesystems reduces dashboard noise, but **filters must match actual mountpoint design**; if an application stores data on a filtered mount, dashboards can miss capacity risks.

To check the below-10% threshold:

```promql
(
  node_filesystem_avail_bytes{job="node",fstype!~"tmpfs|overlay|squashfs"}
  /
  node_filesystem_size_bytes{job="node",fstype!~"tmpfs|overlay|squashfs"}
) < 0.10
```

Keep labels `device`, `mountpoint`, and `fstype` when alerting on **the exact filesystem**. To avoid division by zero and spurious alerts on unwanted mount systems, add size conditions and appropriate filters in production rules.

### Read-Only Filesystem

```promql
node_filesystem_readonly{job="node",fstype!~"tmpfs|overlay|squashfs"} == 1
```

A filesystem **switching to read-only** can cause application write errors even while free space remains. Thus free-space alerts and read-only alerts should be separate signals. Changing a mountpoint alters the label set, creating a new series in TSDB.

### Capacity Is Not Disk I/O

`node_filesystem_*` describes filesystems/mountpoints; `node_disk_*` describes **block devices** and I/O counters. A mount may sit on LVM, RAID, a network filesystem, or virtual devices; `device` names across the two metric groups do not necessarily map one-to-one. Never take capacity from mount A and divide by read-bytes counter of device B to claim mount throughput or latency.

## 10. Disk I/O: Bytes/s, Operations, and Busy Time

With the Linux diskstats collector, common metrics include:

```promql
node_disk_read_bytes_total{job="node"}
node_disk_written_bytes_total{job="node"}
node_disk_reads_completed_total{job="node"}
node_disk_writes_completed_total{job="node"}
node_disk_io_time_seconds_total{job="node"}
```

### How Many Bytes Read/Written per Second?

```promql
# Bytes/s read per instance, device
rate(node_disk_read_bytes_total{job="node"}[5m])

# Bytes/s written per instance, device
rate(node_disk_written_bytes_total{job="node"}[5m])

# Read operations/s (read IOPS)
rate(node_disk_reads_completed_total{job="node"}[5m])
```

Do not use raw `node_disk_read_bytes_total` values as a rate: it is a **cumulative Counter**. `rate()` handles resets observed by Prometheus; never manually subtract two samples while ignoring restarts.

### Busy Time and Latency

```promql
# Seconds of disk I/O time per second observed
rate(node_disk_io_time_seconds_total{job="node"}[5m])

# Average read time per operation (seconds/read),
# valid to interpret only when read operations occur in the window.
rate(node_disk_read_time_seconds_total{job="node"}[5m])
/
rate(node_disk_reads_completed_total{job="node"}[5m])
```

The `io_time` and `read_time` counters reflect how the kernel/device driver accounts for I/O. On modern SSD/NVMe drives with parallel I/O, do not directly conclude from `rate(node_disk_io_time_seconds_total)` that "the device is at exactly X% utilization." To diagnose bottlenecks, combine throughput, IOPS, I/O time, queue depth, application latency, and storage backend metrics.

**Watch device labels:** `sda`, `nvme0n1`, `dm-0`, `loop0`, or other virtual devices each have distinct characteristics; one I/O operation may be counted at multiple layers (physical disk and device mapper). Never sum all devices and claim that is the bytes actually written to physical drives.

## 11. Network: Throughput, Errors, and Dynamic Interfaces

Node Exporter typically emits Counters with the `device` label:

```promql
node_network_receive_bytes_total{job="node"}
node_network_transmit_bytes_total{job="node"}
node_network_receive_errs_total{job="node"}
node_network_transmit_errs_total{job="node"}
node_network_receive_drop_total{job="node"}
node_network_transmit_drop_total{job="node"}
```

### Bytes/s and Bits/s

```promql
# Receive bandwidth per interface, in bytes/s
rate(node_network_receive_bytes_total{job="node",device!="lo"}[5m])

# Transmit bits/s per interface (1 byte = 8 bits)
8 * rate(node_network_transmit_bytes_total{job="node",device!="lo"}[5m])

# Receive error packets/s
rate(node_network_receive_errs_total{job="node",device!="lo"}[5m])
```

`device!="lo"` only excludes loopback; it **does not automatically filter veth interfaces, Docker bridges, tunnels, VLANs, or other virtual devices**. Depending on your goal, match a stable group of interfaces via regex or track each type separately to avoid double-counting traffic across network layers.

### Distinguishing Bandwidth from Traffic and Saturation

`rate(node_network_receive_bytes_total)` shows **observed traffic**, not directly whether a link is at 100% capacity. To estimate saturation, you need link speed, duplex, errors/drops, queueing, and appropriate NIC metrics; never assume every interface is 1 Gbps.

New or renamed interfaces after a host/container reboot can change the `device` label set, creating new series and causing dashboards filtered on old names to show empty results.

## 12. Load, Uptime, Kernel, and Clock Skew

### Load Average

```promql
node_load1{job="node"}
node_load5{job="node"}
node_load15{job="node"}
```

Load average reflects **average runnable plus uninterruptible-wait tasks over 1/5/15 minutes**, not a Counter or a percentage. To gauge pressure qualitatively, compare against logical CPU count and inspect CPU modes/I/O. On machines with cgroup quotas, comparing naively against physical CPU count can be misleading.

### Uptime and Boot Time

```promql
# Host uptime in seconds
time() - node_boot_time_seconds{job="node"}

# Kernel/architecture metadata as labels
node_uname_info{job="node"}
```

`node_boot_time_seconds` is the Unix timestamp when the host booted. With containerized Node Exporter, verify it reads the **actual host**. Use `time() - node_boot_time_seconds` to find estimated uptime at query time; do not run `rate()` on a timestamp.

### Clock Skew

```promql
time() - node_time_seconds{job="node"}
```

This expression serves as a signal of **difference between Prometheus evaluation time and the exporter host clock**, though it is also affected by scrape latency, sample freshness, and polling interval. Do not treat it as an exact time-synchronization measurement; use dedicated NTP monitoring sources when precision matters.

## 13. Separating Three Health Layers: Target, Exporter, and Collector

When a Node Exporter dashboard goes blank, avoid assuming "CPU is 0."

| Signal | Primary meaning | What to check on failure |
| --- | --- | --- |
| `up{job="node"}` | Whether Prometheus can scrape the target | DNS, network, port 9100, TLS, timeout, HTTP format |
| `node_exporter_build_info` | Exporter returns build/version metadata | Is the expected binary/exporter running? |
| `node_scrape_collector_success{collector="filesystem"}` | Whether the specific collector succeeded on the most recent run | Read permissions, kernel API, mountpoints, collector errors |
| `node_scrape_collector_duration_seconds` | How long the collector took to gather data | Slow/timed-out collector, hung disk/mount/network filesystem |
| `scrape_samples_scraped` | Number of samples Prometheus received from the target | Cardinality spike, new exporter metrics, missing data |

**`up=1` does not prove every collector succeeded.** The exporter may return a valid HTTP response while a single collector fails and omits its metrics. If a collector is disabled, **no success series for that collector may exist**; do not interpret `absent` as `success=0` without knowing the expected collector list.

### Diagnostic Queries

```promql
up{job="node"} == 0

node_scrape_collector_success{job="node"} == 0

topk(5,
  node_scrape_collector_duration_seconds{job="node"}
)
```

In this example, `topk(5, ...)` returns the 5 collector series with the highest duration in the selected set. Do not confuse collector duration with Prometheus's total `scrape_duration_seconds`; HTTP handling, scheduling, and networking also contribute.

### If a Target Disappears from Discovery

A target with `up=0` and **no `up` series** are two different states. When a target is removed by discovery/relabeling, no new `up` samples are produced for it. Cross-check against expected target counts rather than relying solely on `up == 0` alerts.

## 14. Alerting Rules: Examples for Linux Nodes

The thresholds below are **learning examples** and must be tuned for your hardware, workload, headroom, and team response times. Rules are loaded via Prometheus `rule_files`; sending notifications requires configuring Alertmanager.

```yaml
groups:
  - name: node-host-health
    interval: 30s
    rules:
      - alert: NodeExporterScrapeFailed
        expr: up{job="node"} == 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Cannot scrape Node Exporter {{ $labels.instance }}"

      - alert: NodeCollectorFailed
        expr: node_scrape_collector_success{job="node"} == 0
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Collector {{ $labels.collector }} failed on {{ $labels.instance }}"

      - alert: NodeCpuNonIdleHigh
        expr: |
          100 * (
            1 - avg by (instance) (
              rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
            )
          ) > 90
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "High non-idle CPU on {{ $labels.instance }}"

      - alert: NodeMemoryAvailableLow
        expr: |
          (
            node_memory_MemAvailable_bytes{job="node"}
            /
            node_memory_MemTotal_bytes{job="node"}
          ) < 0.10
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Available RAM below 10% on {{ $labels.instance }}"

      - alert: NodeFilesystemAvailableLow
        expr: |
          (
            node_filesystem_avail_bytes{job="node",fstype!~"tmpfs|overlay|squashfs"}
            /
            node_filesystem_size_bytes{job="node",fstype!~"tmpfs|overlay|squashfs"}
          ) < 0.10
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Filesystem {{ $labels.mountpoint }} nearly full on {{ $labels.instance }}"
```

### Limitations of the Sample Rules

- If multiple Prometheus servers scrape the same Node Exporter or use different `job` names, select labels carefully to **avoid mixing sources** during aggregation.
- Filesystem alerts should filter mountpoints appropriately, avoid `size=0` filesystems, and also check `node_filesystem_readonly`.
- High non-idle CPU is not necessarily a CPU bottleneck; inspect iowait/steal/load.
- If `up` is missing because a target disappeared, `up == 0` will not catch it; add target count checks against expected inventory.
- `for` waits for the condition to persist continuously; it does not replace verifying the data source.
- On low-RAM hosts, a 10% threshold may be too tight or too loose; combine with OOM events, reclaim/swap activity, and actual workload behavior.

### Recording Rules for High-Traffic Dashboards

```yaml
groups:
  - name: node-derived-metrics
    rules:
      - record: instance:node_cpu_non_idle:ratio5m
        expr: |
          1 - avg by (instance) (
            rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
          )

      - record: instance:node_memory_available:ratio
        expr: |
          node_memory_MemAvailable_bytes{job="node"}
          /
          node_memory_MemTotal_bytes{job="node"}
```

Recording rules precompute frequently used aggregations, creating **new series** without removing the original series. If multiple clusters share `instance` names, preserve `cluster` or an appropriate distinguishing key in `by(...)` to avoid merging distinct machines.

## 15. Grafana Integration and Dashboard Organization

For a Prometheus instance at `http://prometheus:9090` on the same Compose network, Grafana can configure its **Prometheus data source** to point to that URL. If Grafana runs on the host while Prometheus is published on loopback, use the appropriate host URL. The exact URL depends on **where Grafana runs**, not where the operator's browser is opened.

A Linux host dashboard should include panels such as:

| Panel | PromQL source | Interpretation |
| --- | --- | --- |
| Host scrape status | `up{job="node"}` | 1 = scrape succeeded, 0 = scrape failed |
| CPU non-idle (%) | `100*(1-avg by(instance)(rate(node_cpu_seconds_total{mode="idle",job="node"}[5m])))` | Non-idle fraction per host |
| CPU modes | `100*avg by(instance,mode)(rate(node_cpu_seconds_total{job="node"}[5m]))` | Breaks out idle/user/system/iowait/steal |
| RAM available (%) | `100*node_memory_MemAvailable_bytes{job="node"}/node_memory_MemTotal_bytes{job="node"}` | Kernel-estimated available RAM |
| Filesystem available (%) | `100*node_filesystem_avail_bytes{job="node"}/node_filesystem_size_bytes{job="node"}` | Filter virtual and zero-size filesystems |
| Disk read/write (B/s) | `rate(node_disk_*_bytes_total{job="node"}[5m])` | Separate read and write; do not sum device mappers with physical disks |
| Network RX/TX (B/s) | `rate(node_network_*_bytes_total{job="node"}[5m])` | Group meaningful interfaces |
| Collector health | `node_scrape_collector_success{job="node"}` | Separate collector failures from scrape failures |

**Never use `rate(node_memory_MemAvailable_bytes[5m])` as "RAM usage %":** it is a Gauge. **Never plot cumulative `node_network_receive_bytes_total` as current throughput:** use `rate()`. For high-series charts, provide `instance`/`cluster` template variables to select hosts and limit how many series load on a panel.

Community Node Exporter dashboards offer a quick start, but always verify that **PromQL matches your exporter version, `job` name, and actual OS**. Importing a dashboard does not mean SLIs or alerts are tailored to your organization.

## 16. Cardinality, Scrape Performance, and Noise Reduction

Node Exporter normally produces predictable series counts, yet per-device and per-mountpoint labels can multiply quickly:

```text
Hypothetical host:
  8 logical CPUs × 10 CPU modes   = 80 series for node_cpu_seconds_total
  6 interfaces × several metrics  = many network series
  12 block devices × several metrics = many diskstats series
  15 filesystem mounts × 4 metrics = 60 filesystem series across just 4 metrics
```

Across a 1,000-host fleet, multiplying by `instance` scales to hundreds or thousands of series per host. Enabling the systemd collector on a host with hundreds of units can create many state combinations; using the textfile collector with arbitrary script-generated names/labels can also sharply increase cardinality.

### Practical Strategies

1. **Enable only collectors answering operational questions.** Review the collector list and flags for your running version.
2. **Exclude virtual mountpoints and devices appropriate to the host**, without accidentally excluding volumes holding application data.
3. **Keep `instance`/`cluster` labels stable and unique**, avoiding rollout/pod UIDs or fast-changing metadata.
4. Use `metric_relabel_configs` to drop unused series **before writing to TSDB**, noting that the exporter still generates and Prometheus still transfers the HTTP payload.
5. Monitor `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, `scrape_duration_seconds`, and `prometheus_tsdb_head_series` before and after changes.

Example **keeping only essential metrics for learning**, not recommended as a default production setup:

```yaml
scrape_configs:
  - job_name: node-lab
    static_configs:
      - targets: ["node-01.internal:9100"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "(node_cpu_seconds_total|node_memory_.*|node_filesystem_.*|node_network_.*)"
        action: keep
```

This filter reduces locally stored samples, **not the HTTP bytes sent by Node Exporter**. It also drops `node_exporter_build_info`, `node_scrape_collector_success`, and diskstats from TSDB; therefore **do not use this sample verbatim for full production monitoring**.

## 17. Flow-Based Troubleshooting for Node Exporter

```mermaid
flowchart TD
    A["node_* dashboard empty"] --> B{"Target present in Prometheus?"}
    B -->|No| C["Check discovery / relabeling / target inventory"]
    B -->|Yes| D{"up == 1?"}
    D -->|No| E["Check DNS, firewall, TCP :9100,<br/>/metrics, timeout, TLS, logs"]
    D -->|Yes| F{"Expected metrics present?"}
    F -->|No| G["Check collector, OS/kernel,<br/>metric relabeling, and metric names"]
    F -->|Yes| H["Check job/instance selectors,<br/>rate window, and Grafana data source"]
```

| Symptom | Common causes | How to verify |
| --- | --- | --- |
| `curl :9100/metrics` fails | Exporter not running/bound to loopback, firewall, different port | `systemctl status`, logs, test from the right host/network |
| `up{job="node"}=0` | Prometheus cannot scrape or invalid response | Targets page, `lastError`, DNS, timeout, TLS |
| `up=1` but RAM metrics missing | Collector inactive/OS unsupported or dropped by filter | `node_scrape_collector_success`, source `/metrics`, metric relabeling |
| CPU always near 100% yet system behaves normally | Misinterpreted `1-idle` and iowait | Inspect CPU by mode; cross-check OS tools |
| RAM "used" looks very high right after boot | Using `MemFree` instead of `MemAvailable`, page cache present | Compare MemAvailable, cache, and swap |
| Dashboard shows full disk on overlay/tmpfs | Virtual mountpoints not filtered | Inspect `fstype`, `mountpoint`, compare real mounts |
| Network throughput doubled | Summing physical and bridge/veth interfaces | Select interfaces by role |
| Node Exporter in Docker Desktop shows Linux VM | Observing VM namespaces instead of Windows/macOS | Use an exporter matching the host OS |
| Collector timeout, slow scrapes | Hung network filesystem, many mountpoints, heavy collector | `node_scrape_collector_duration_seconds`, logs, `scrape_duration_seconds` |
| `rate()` query empty after restart | Fewer than two samples in window, or labels changed | Check instant selector and `[5m]` range |
| `up` returns empty | Target gone or wrong selector | Service Discovery, target status, expected inventory |

### Systematic Endpoint Checks

```bash
# Run from a host allowed to reach Node Exporter.
curl -fsS http://node-01.internal:9100/metrics | grep '^node_cpu_seconds_total' | head
curl -fsS http://node-01.internal:9100/metrics | grep '^node_memory_MemAvailable_bytes'
```

If the source endpoint returns complete data yet Prometheus does not show it, inspect `scrape_configs`, `metric_relabel_configs`, the targets API output, query labels, and TSDB state. If the source endpoint itself lacks the metrics, focus on **exporter, collector, OS**, and permissions.

## 18. Practice Exercises and Answers

### Exercise A — Average CPU Across Two Cores

A machine has two cores with `rate(idle[5m])` values of `0.2` and `0.6`. Calculate the non-idle percentage.

**Answer:** average idle is `(0.2+0.6)/2=0.4`, so non-idle is `(1-0.4)*100=60%`. This is the **non-idle** fraction; it does not guarantee 60% useful compute work if iowait is significant.

### Exercise B — Current RAM

A host has `MemTotal=16 GiB` and `MemAvailable=4 GiB`. What is the non-available percentage?

**Answer:** `100*(1-4/16)=75%`. Never use `rate(MemAvailable[5m])` as RAM usage %.

### Exercise C — Filesystem with Two Mountpoints

A host has `/` and `/var/lib/data`. `/` has 20% left, `/var/lib/data` has 5% left. Why can looking only at total host capacity miss an incident?

**Answer:** The two filesystems/mountpoints may reside on different volumes. Queries must preserve `mountpoint` and `device`; the 5% data volume can cause write failures even while `/` has plenty of space.

### Exercise D — Container Is Not the Host

Node Exporter in Docker Desktop reports a Linux kernel and VM filesystems while you are running Windows.

**Answer:** This results from Linux containers running inside a VM. To measure a Windows host, use `windows_exporter` or an appropriate instrumentation system rather than treating Linux VM metrics as complete Windows metrics.

### Exercise E — Collector Fails While `up=1`

Prometheus scrapes the exporter successfully, yet `node_scrape_collector_success{collector="filesystem"}=0`.

**Answer:** HTTP scrape success **does not mean collector success**. Inspect Node Exporter logs, read permissions/mount paths, and collector duration; filesystem dashboards may miss data or stop updating samples as expected.

### Exercise F — Choosing Signals for an API SLO

API p95 latency spikes; non-idle CPU is only 35%, available RAM is 50%, yet disk I/O time rises and node load is high. Is it conclusively a CPU bottleneck?

**Answer:** Not enough evidence. Node load can rise due to tasks waiting on I/O. Correlate application latency metrics, diskstats, iowait, storage backend metrics, logs/traces, and check storage queues before determining root cause.

## 19. Production Rollout Checklist for Node Exporter

1. Verified the **exact host/OS** being observed, without mistaking a Docker Desktop Linux VM for a Windows/macOS host?
2. `/metrics` endpoint runs with appropriate privileges and access restrictions on port 9100?
3. `job`, `instance`, `environment`, `cluster` uniquely identify each metrics source?
4. Configured service discovery and checked expected Node Exporter target counts?
5. `up` and collector health metrics are monitored separately, never treating missing data as 0?
6. Using `rate()` for CPU/disk/network Counters, while reading RAM/filesystem Gauges with proper semantics?
7. Separated CPU idle/iowait/steal and understood how load average differs from CPU%?
8. Using `MemAvailable` rather than `MemFree` alone, while checking swap/OOM when needed?
9. Properly filtered virtual mounts while monitoring application data filesystems individually?
10. Inspected block devices and network interfaces to avoid double-counting across virtualization layers?
11. When containerized, verified host mounts/namespaces and least-privilege principles?
12. Evaluated optional collectors, cardinality, scrape duration, and series churn?
13. Created Grafana panels and alert thresholds calibrated to real hosts and workloads?
14. Tested simulated failures: exporter down, collector failure, nearly full filesystem, node reboot, scrape delay?
15. Separated **host**, **container**, **application**, **network**, and **external storage** causes when investigating SLOs?

**Summary:** Node Exporter provides a critical **host-level** observability layer in a Prometheus stack. Combining accurate **Counter/Gauge** semantics, scrape cadence, `instance` labels, needed collectors, and PromQL separates "CPU overloaded," "RAM exhausted," "filesystem full," and "disk/network bottleneck" from "Prometheus failed to collect data." Node Exporter is **one layer of observability**, most effective when correlated with application metrics, logs, traces, and infrastructure context.

### Official References

- [Prometheus Node Exporter – Repository, collectors, and usage](https://github.com/prometheus/node_exporter)
- [Prometheus Node Exporter – Releases](https://github.com/prometheus/node_exporter/releases)
- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus – Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Configuration: scrape and relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Storage and cardinality](https://prometheus.io/docs/prometheus/latest/storage/)