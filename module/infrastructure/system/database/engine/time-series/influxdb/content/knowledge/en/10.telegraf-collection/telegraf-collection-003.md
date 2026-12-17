# Collecting CPU, Memory, Disk, Network, and Process Metrics with Telegraf

> **Chapter:** Collection with Telegraf  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Configuring Telegraf system input plugins to collect host and running-process resources; understanding metric meanings, the difference between counters and gauges, choosing sampling intervals, access permissions, and verifying data reached InfluxDB.

## 1. From Host State to Observable Metric Series

An application server can respond slowly even while its process is still alive. CPU may be saturated, available memory dropping, disk partitions near full, storage devices waiting on I/O, network interfaces dropping packets, or TCP connection counts spiking abnormally. Collecting only a single general indicator like CPU makes it hard for operators to isolate the root cause.

Telegraf provides dedicated **input plugins** to collect OS metrics. Each plugin reads its corresponding data source and produces internal metrics containing measurement, tags, fields, and timestamp. For example:

- CPU → measurement `cpu`, tag `cpu` distinguishing `cpu-total` or individual cores, fields `usage_user`, `usage_idle`…
- Memory → measurement `mem`, fields `available`, `used_percent`, `swap_free`…
- Filesystem capacity → measurement `disk`, tags `path`/`device`, fields `free`, `used_percent`, inodes…
- Block device throughput and activity → measurement `diskio`, tag `name`, fields `read_bytes`, `write_bytes`, `io_time`…
- Network → measurement `net`, tag `interface`, fields `bytes_recv`, `bytes_sent`, `drop_in`…
- Connection states → `netstat` measurements such as `tcp_established`, `tcp_time_wait`, `udp_socket`.
- Processes → `processes` summarizes process counts by state; `procstat` tracks resources of selected processes.

Collection flow:

```mermaid
flowchart TD
    A["Operating system / kernel / process"] --> B["Telegraf input plugins"]
    B --> C["CPU / mem / disk / diskio / net / netstat / processes / procstat"]
    C --> D["Telegraf metrics: measurement, tags, fields, timestamp"]
    D --> E["Processors (optional)"]
    E --> F["Output plugin"]
    F --> G["InfluxDB bucket / database"]
    G --> H["Dashboards, queries, and alerts"]
```

CPU, memory, disk, network, and process plugins are mostly **polling inputs**: Telegraf invokes the plugin periodically, reads state at that moment, and emits metrics. They do not generate events for every tiny fluctuation between samples. A 10-second interval suits many basic operational dashboards; incidents shorter than the interval may not be observed.

**Learning outcomes:** know how to pick the right plugin for each question, interpret key fields, configure host and service collection, recognize required OS permissions, and verify end-to-end rather than just seeing Telegraf start cleanly.

## 2. Choosing Plugins by Operational Question

| Need | Plugin | Common Measurement | Question Answered |
|---|---|---|---|
| Total and per-core CPU load | `inputs.cpu` | `cpu` | How do user/system/idle/iowait CPU change? |
| RAM and swap | `inputs.mem` | `mem` | How much memory is available? Is swap growing? |
| Filesystem/inode capacity | `inputs.disk` | `disk` | Which mount point is filling up? |
| Block device I/O throughput and latency | `inputs.diskio` | `diskio` | How much is the disk reading/writing? Is there queueing or I/O wait? |
| Interface bytes, packets, errors, drops | `inputs.net` | `net` | Which interface shows rising traffic or errors? |
| TCP states and UDP socket count | `inputs.netstat` | `netstat` and related measurements | Are there many established/time_wait/close_wait connections? |
| Process counts by state | `inputs.processes` | `processes` | How many processes are running, sleeping, or zombie? |
| CPU/RAM/I/O of a specific service | `inputs.procstat` | `procstat`, `procstat_lookup` | How many resources is InfluxDB/Nginx/application consuming? |

Two commonly confused plugin pairs:

- `disk` measures **filesystem/mount-point storage capacity**; `diskio` measures **block device read/write activity**. A disk can have 80% free space while I/O is saturated.
- `processes` counts **system-wide processes by state**; `procstat` monitors **one process or a filtered group of processes**. Knowing a machine has 300 sleeping processes does not tell you how much RAM Nginx is consuming.

Do not enable every plugin just because it exists. Pick metrics tied to questions, SLAs, and remediation actions; then measure the overhead produced by the agent.

## 3. CPU: Distinguishing Total CPU, Per-Core, and States

### 3.1. Plugin `inputs.cpu`

The CPU input collects system CPU utilization states. Two main options:

- `percpu = true`: emits separate metrics per logical CPU/core, typically with tags `cpu=cpu0`, `cpu=cpu1`…
- `totalcpu = true`: emits system-wide totals, typically with tag `cpu=cpu-total`.

Both can be enabled to see overall health while spotting skewed core loads. If only total dashboards are needed, disabling per-CPU cuts series count and data volume. The plugin also provides `collect_cpu_time` for raw cumulative CPU time and `report_active` for non-idle totals/usage; documentation notes `time_active` includes `iowait`.

Example:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  collect_cpu_time = false
  report_active = false
```

Common fields:

| Field | Meaning |
|---|---|
| `usage_user` | Percentage of CPU executing user-space code |
| `usage_system` | Percentage of CPU in kernel/system mode |
| `usage_idle` | Percentage of CPU idle |
| `usage_iowait` | CPU time waiting on I/O (where provided by platform) |
| `usage_irq`, `usage_softirq` | Hardware and software interrupt handling |
| `usage_steal` | Time hypervisor steals CPU from VM (where provided by platform) |
| `time_user`, `time_system`, `time_idle` | Cumulative CPU time counters when raw CPU time is enabled |

Field availability depends on the OS. On Linux, the plugin reads `/proc/stat`; percentage fields are computed from the **two most recent samples**. Therefore, do not interpret usage fields as cumulative counters. `time_*` fields are cumulative time when enabled.

### 3.2. Reading CPU Metrics Correctly

Suppose a host has 8 cores:

- `cpu=cpu-total, usage_user=35` means roughly 35% of total CPU capacity was in user mode during the sample interval.
- `cpu=cpu2, usage_user=95` can indicate one heavily loaded core even when the host average remains low.
- Falling `usage_idle` paired with rising `usage_user` often reflects application workload.
- Rising `usage_iowait` can signal CPU waiting for I/O completion, but cross-check with `diskio`, app latency, and other indicators.
- Rising `usage_steal` on a VM can indicate hypervisor contention; do not blame application code immediately.

Do not sum percentages across all cores and compare directly against total CPU `usage_active`. Some dashboards display each core separately; core counts and aggregation methods must be clear.

### 3.3. Illustrative Line Protocol Example

```text
cpu,cpu=cpu-total,host=app-01 usage_user=21.4,usage_system=8.1,usage_idle=68.7,usage_iowait=1.8 1735689600000000000
cpu,cpu=cpu0,host=app-01 usage_user=45.0,usage_system=10.0,usage_idle=43.0,usage_iowait=2.0 1735689600000000000
```

This is illustrative data, not measurements from a real machine. `host` is normally attached automatically by Telegraf from hostname; tag `cpu` separates total from per-core series.

## 4. Memory: Reading `available`, `used`, `cache`, and `swap`

### 4.1. Plugin `inputs.mem`

The memory input collects physical memory state and additional platform-dependent statistics:

```toml
[[inputs.mem]]
  collect_extended = false
```

Common fields:

| Field | Meaning |
|---|---|
| `total` | Total RAM as reported by the OS |
| `used` | Memory currently counted as used |
| `used_percent` | Percentage used per plugin/OS calculation |
| `available` | Estimate of memory allocatable to apps without swapping |
| `available_percent` | Percentage of memory available |
| `free` | Memory currently reported as free |
| `cached`, `buffered` | Cache/buffer memory on platforms that report them |
| `swap_total`, `swap_free` | Total and remaining swap space |

Available fields vary by OS. `collect_extended = true` requests extra stats from `/proc/meminfo` on Linux or performance counters on Windows. Extended fields can include `active_anon`, `inactive_file`, `page_tables`, `commit_total`…; enable only when dashboards/alerts truly require them.

### 4.2. Why Low `free` Does Not Necessarily Mean RAM Exhaustion

Linux uses idle RAM for reclaimable filesystem page cache and buffers. Hence, low `free` alongside high `available` can be completely normal. When evaluating memory pressure, watch `available_percent`, `swap_free`/swap activity trends, memory pressure, and OOM errors instead of alerting solely when `free` drops below a fixed threshold.

`used_percent` must also be understood according to plugin and OS definitions. Do not recompute it with a different formula and compare against built-in dashboards without aligning definitions.

### 4.3. Analysis Example

Suppose a host reports:

- `total` = 32 GiB
- `free` = 1 GiB
- `cached` = 10 GiB
- `available` = 9 GiB
- `swap_free` steadily dropping over 30 minutes

Looking only at `free` can cause false alarms; `available` shows the OS can still allocate memory. However, if `available` keeps falling and swap activity rises, examine process memory and RSS growth rates to locate the process causing pressure.

## 5. Filesystem Capacity: Plugin `inputs.disk`

### 5.1. Measuring by Mount Point

The disk input collects filesystem capacity and inode metrics. Important tags typically include:

- `path`: mount point, e.g., `/`, `/var/lib/influxdb`, `/data`.
- `device`: device or volume.
- `fstype`: filesystem type such as ext4, xfs, ntfs.
- `mode`: read-write or read-only mount.
- `label`: volume label if provided by platform.

Common fields:

| Field | Unit | Meaning |
|---|---|---|
| `total`, `used`, `free` | Bytes | Filesystem capacity |
| `used_percent` | % | Used percentage per plugin formula |
| `inodes_total`, `inodes_used`, `inodes_free` | Inode count | File creation capacity |
| `inodes_used_percent` | % | Percentage of inodes used |

Example config restricting monitored mount points:

```toml
[[inputs.disk]]
  mount_points = ["/", "/var", "/var/lib/influxdb", "/data"]
  ignore_fs = ["tmpfs", "devtmpfs", "devfs", "iso9660", "overlay", "aufs", "squashfs"]
```

Replace paths with actual mount points on your machine. By default, the plugin collects all mount points; `mount_points` scopes coverage, while `ignore_fs` excludes irrelevant filesystems. On hosts with many container/overlay mounts, proper filtering avoids metric bloat and duplicate alerts.

### 5.2. Note on `used_percent`

Telegraf computes `used_percent` as:

```text
used / (used + free) * 100
```

This differs from `used / total` displayed by some system commands, because reserved space unavailable to regular users affects the denominator. Consequently, dashboards may differ by a few percent from `df` depending on filesystem and permissions. Compare matching fields and understand definitions before concluding a metric is wrong.

### 5.3. Monitor Inodes Alongside Capacity

A filesystem can have plenty of free bytes while running out of inodes due to millions of tiny files. An alert based only on `used_percent` misses this condition. Monitor `inodes_used_percent` as well on partitions storing caches, queues, logs, and spool directories.

For InfluxDB data directories, monitor the actual mount holding data and WAL, not just the root mount. If the path is a symlink or bind mount, verify the `path` reported by the plugin so dashboards do not watch the wrong volume.

### 5.4. Collecting Inside Containers

When running Telegraf inside a container to monitor **host** filesystems, mount the host filesystems into the container appropriately and configure proc/host prefix paths. Otherwise, the plugin may see only the container mount namespace. Avoid using privileged mode or read-write host mounts solely for collection unless necessary; minimize permissions and mount read-only when appropriate.

## 6. Storage Device Activity: Plugin `inputs.diskio`

### 6.1. Distinguishing Capacity and I/O

`inputs.diskio` measures block device activity, not filesystem space used. It typically emits measurement `diskio` with tag `name` for the device name; a serial tag may also appear depending on config/platform.

Basic configuration:

```toml
[[inputs.diskio]]
  # By default collects devices discovered by OS/plugin.
  # Can restrict once device names are confirmed:
  # devices = ["sda", "nvme0n1"]
  skip_serial_number = true
```

Device names differ across Linux, VMs, cloud volumes, macOS, and Windows. Do not hardcode `sda` if hosts actually use `nvme0n1` or different volume names. When needed, run `lsblk` or OS tools to cross-check.

### 6.2. Counter and Gauge Fields

| Field | Type | Unit/Meaning |
|---|---|---|
| `reads`, `writes` | Counter | Completed read/write requests |
| `read_bytes`, `write_bytes` | Counter | Bytes read/written |
| `read_time`, `write_time` | Counter | Milliseconds spent waiting on I/O |
| `io_time` | Counter | Milliseconds device had queued I/O requests |
| `weighted_io_time` | Counter | Weighted I/O wait time by request count |
| `iops_in_progress` | Gauge | I/O requests issued to driver not yet completed |
| `io_util` | Gauge | Device busy percentage, if provided by platform |
| `io_await` | Gauge | Average time per I/O, ms |
| `io_svctm` | Gauge | I/O service time, ms, per plugin/platform |

Counters increment monotonically over time; to calculate throughput or IOPS, take the **difference between two samples divided by elapsed time**. Never average cumulative `read_bytes` values directly and call it read speed.

Example: sample 1 `read_bytes=1,000,000,000`, sample 2 after 10 seconds `read_bytes=1,020,000,000`; average read rate is about 2,000,000 bytes/s over that interval. If a counter resets after reboot or device change, handle negative derivatives rather than treating them as negative throughput.

### 6.3. Reading I/O Bottleneck Signals

- Sustained high `iops_in_progress`: requests are queueing for completion.
- Rising `io_await`: average time per I/O is increasing.
- `io_util` near 100% for extended periods: device is continuously busy; inspect workload and device characteristics.
- High `read_bytes`/`write_bytes` with stable latency can be normal high throughput.
- Rapidly rising `weighted_io_time` can reflect many requests waiting concurrently.

There is no universal I/O threshold across HDD, SSD, NVMe, SAN, or cloud volumes. Evaluate against device baselines and application SLAs.

## 7. Network: `inputs.net` and `inputs.netstat` Plugins

### 7.1. `inputs.net` — Traffic by Interface

The network input collects byte, packet, and error counts per interface. By default it reads active interfaces and skips loopback; `interfaces` can specify exact names or patterns.

```toml
[[inputs.net]]
  # Replace with the host's actual interfaces.
  interfaces = ["eth0", "ens*"]
```

Common fields:

| Field | Meaning |
|---|---|
| `bytes_sent`, `bytes_recv` | Total bytes sent/received |
| `packets_sent`, `packets_recv` | Total packets sent/received |
| `err_in`, `err_out` | Receive/transmit errors |
| `drop_in`, `drop_out` | Dropped packets |
| `speed` | Interface link speed in Mbit/s; may be -1 if unsupported |

Tag `interface` identifies the metric source. On Linux, the plugin can also collect system-wide protocol statistics from `/proc/net/snmp` with tag `interface=all`. Collection mechanisms vary across Linux, BSD, and macOS; do not assume every extra field exists on all OSes.

`bytes_recv` and `bytes_sent` are **cumulative counters**. To display Mbps, compute delta bytes/sec, multiply by 8, and convert units accordingly. For example, an increase of 12,500,000 bytes over 10 seconds averages about 10 Mbit/s. Never treat total bytes as instantaneous speed.

### 7.2. `inputs.netstat` — Connection States

`inputs.netstat` does not measure bytes transferred over interfaces. It counts TCP connections by state and UDP sockets. Common states:

- `tcp_established`: established TCP connections.
- `tcp_syn_sent`/`tcp_syn_recv`: connections in handshake.
- `tcp_time_wait`: closed connections remaining in TIME_WAIT.
- `tcp_close_wait`: remote side closed; local application still needs to close socket.
- `tcp_listen`: listening sockets.
- `udp_socket`: number of UDP sockets.

No required options:

```toml
[[inputs.netstat]]
```

States with zero connections may **omit their corresponding metric** rather than emitting `0`. When building dashboards/alerts, distinguish "no metric" from zero; do not immediately assume the agent failed or the host has no sockets. Cross-check Telegraf status and other metrics.

### 7.3. When Do You Need `inputs.nstat`?

On Linux, `inputs.nstat` collects kernel protocol counters from `/proc/net/netstat`, `/proc/net/snmp`, and `/proc/net/snmp6`. Use it when deeper TCP/IP visibility is needed, such as retransmissions, errors, or ICMP. It complements `net` (interface traffic) and `netstat` (connection states) rather than replacing them. Because many fields are kernel counters, reading them also requires delta/rate calculations.

## 8. Processes: System-Wide State Counts or Per-Process Tracking?

### 8.1. `inputs.processes` — Aggregate Counts by Process State

This plugin counts total processes grouped by state such as running, sleeping, blocked, stopped, and zombie. On Linux it reads procfs `/proc`; on FreeBSD/macOS it can invoke `ps`. **The `processes` plugin does not support Windows** per current documentation.

Minimal config on Linux/macOS/FreeBSD:

```toml
[[inputs.processes]]
  # Plugin reads /proc on Linux; requires ps on BSD/macOS.
```

Possible fields include:

| Field | Meaning |
|---|---|
| `total` | Total processes |
| `running` | Running or runnable processes |
| `sleeping` | Sleeping/waiting processes |
| `blocked` | Uninterruptible wait, often I/O-related |
| `stopped` | Stopped processes |
| `zombie` | Terminated processes not yet reaped by parent |
| `dead` | Dead state if reported by OS |
| `total_threads` | Total threads, supported on Linux |

Some states/fields depend on OS and kernel. For instance, Linux can report `paging` and `parked`; FreeBSD reports `wait`. Do not compare Linux and macOS machines assuming every state shares identical semantics and presence.

**Zombie warning:** a few short-lived zombies can be normal; watch trends and parent processes. Steadily growing zombie counts warrant investigation more than an isolated sample.

### 8.2. `inputs.procstat` — Tracking CPU/RAM of Specific Processes

To see how much CPU/RAM InfluxDB, Nginx, or a Java app itself uses, use `procstat`. The plugin matches processes by:

- PID file (`pid_file`).
- Executable name (`exe`).
- Command-line pattern (`pattern`).
- Owning user (`user`).
- Systemd unit (`systemd_unit`).
- Cgroup or Windows service depending on version support.

Linux example tracking the `influxd` process:

```toml
[[inputs.procstat]]
  exe = "influxd"
  properties = ["cpu", "memory"]
  # Do not add PID as a tag unless tracking each process instance individually.
```

The plugin can emit `procstat_lookup` with `pid_count`/`running` showing lookup results, and `procstat` for matched processes. Common fields include:

- CPU: `cpu_usage`, `cpu_time_user`, `cpu_time_system`.
- Memory: `memory_rss`, `memory_vms`, `memory_usage`, `memory_swap`.
- Process: `num_threads`, `num_fds`, `status`, `pid`, `ppid`.
- I/O: `read_bytes`, `write_bytes`, `read_count`, `write_count`; some fields are Linux-only and may require elevated privileges.

`properties` restricts collected metric groups, e.g., `["cpu", "memory"]`. Documentation warns `mmap` can add significant overhead; enable only with specific justification. `sockets` reports per-process socket stats on Linux and should be evaluated for data volume.

### 8.3. PIDs and Cardinality

If every process restart assigns a new PID, tagging with PID creates a new series each time. For short-lived processes or many workers, cardinality can grow rapidly. Prefer stable tags such as `exe`, `process_name`, `systemd_unit`, or `service`; only enable `tag_with = ["pid"]` when per-instance analysis is truly needed and cost is accounted for.

PID can remain a field for lookup without changing the tag set. Never use full command lines as tags if they contain paths, tokens, queries, or dynamic arguments; doing so both inflates cardinality and risks leaking secrets.

### 8.4. Windows Differences

`procstat` supports Windows, though granularity depends on collection method. Documentation suggests `win_perf_counters` or `win_wmi` when deeper process telemetry is required. `processes` does not support Windows; do not enable it in Windows configs. Instead, pick OS-appropriate inputs such as process/service counters or Windows service metrics.

## 9. Combined Configuration for a Linux Host

The example below consolidates core plugins into one TOML file. This is a **Telegraf v1 config on Linux** targeting InfluxDB 2.x; replace host, mount points, interfaces, process, and bucket/token settings for your environment.

```toml
[agent]
  interval = "10s"
  round_interval = true
  hostname = "app-01"

[global_tags]
  site = "hn-plant"
  environment = "production"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  collect_cpu_time = false
  report_active = false

[[inputs.mem]]
  collect_extended = false

[[inputs.disk]]
  mount_points = ["/", "/var", "/data"]
  ignore_fs = ["tmpfs", "devtmpfs", "devfs", "iso9660", "overlay", "aufs", "squashfs"]

[[inputs.diskio]]
  skip_serial_number = true

[[inputs.net]]
  interfaces = ["eth0"]

[[inputs.netstat]]

[[inputs.processes]]

[[inputs.procstat]]
  exe = "influxd"
  properties = ["cpu", "memory"]

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "factory"
  bucket = "host_metrics"
```

**Before running:**

- Confirm interface `eth0` exists; if the actual name is `ens160` or `enp1s0`, update the config.
- Confirm mount point `/data` exists; remove unneeded mounts.
- If the host does not run `influxd`, change `exe` to the actual target executable or remove `procstat`.
- `inputs.processes` is for Linux/FreeBSD/macOS; exclude it from shared Windows configurations.
- The output token needs write access to bucket `host_metrics`. Never commit tokens to Git; ensure the Telegraf service receives `INFLUX_TOKEN` securely.
- Do not run Telegraf as root just to "make every plugin work." Start with the default service user, identify which plugin/field lacks access, and grant least-privilege access to that exact resource.

### 9.1. Windows Variant

On Windows, `cpu`, `mem`, `disk`, and `net` collect corresponding OS metrics per platform capabilities. `procstat` with `win_service` or dedicated Windows process/service plugins can be used. Do not enable `inputs.processes`, as it is non-Windows only. For detailed process counters, evaluate `inputs.win_perf_counters`/`inputs.win_wmi` for your Telegraf version.

Illustrative Windows config skeleton (verify disk/interface names and output endpoint):

```toml
[agent]
  interval = "10s"
  hostname = "win-app-01"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]
  collect_extended = true

[[inputs.disk]]

[[inputs.net]]

# Example monitoring a Windows service if supported by the plugin and version.
[[inputs.procstat]]
  win_service = "MyApplicationService"
  properties = ["cpu", "memory"]
```

Do not assume memory fields match Linux identically. Windows extended fields rely on performance counters; consult the plugin documentation and inspect actual output.

## 10. From Telegraf Metrics to Data in InfluxDB

Example CPU output:

```text
cpu,cpu=cpu-total,host=app-01,site=hn-plant usage_user=21.4,usage_system=8.1,usage_idle=68.7 1735689600000000000
```

Filesystem example:

```text
disk,host=app-01,path=/var,device=/dev/sda2,fstype=ext4 used=73400320000i,free=21474836480i,used_percent=77.4 1735689600000000000
```

Network example:

```text
net,host=app-01,interface=eth0 bytes_recv=3284081640i,bytes_sent=451838509i,drop_in=4i,err_in=0i 1735689600000000000
```

Process example:

```text
procstat,host=app-01,exe=influxd,process_name=influxd cpu_usage=12.5,memory_rss=148643840i,num_threads=18i 1735689600000000000
```

These are formatting examples to recognize measurements/tags/fields, not mandatory schemas across every plugin version. Emitted fields and tags depend on OS, config, Telegraf version, and live processes.

### 10.1. Verifying with Test Mode

Run a single collection pass and print metrics to stdout:

```bash
telegraf --config /etc/telegraf/telegraf.conf --test
```

`--test` runs inputs, processors, and aggregators once and exits; **it does not run output plugins**, so it verifies source reading and emitted schemas without proving InfluxDB received metrics.

To run the full pipeline once, including outputs, use `--once` per Telegraf documentation and inspect results/logs. Only then start the continuous service.

When running `--once` as user `telegraf`, verify that process receives `INFLUX_TOKEN` or the relevant secret. Variables exported in an admin user's shell do not automatically pass across `sudo -u telegraf`; for long-running services, configure secrets via OS environment files or secret stores with restricted read permissions.

### 10.2. Running the Service and Checking Logs

With DEB/RPM Telegraf packages on Linux, installation creates a `telegraf` systemd unit using `/etc/telegraf/telegraf.conf` and `/etc/telegraf/telegraf.d`:

```bash
sudo systemctl enable --now telegraf
sudo systemctl status telegraf --no-pager
sudo journalctl -u telegraf -b --no-pager -n 100
```

After config edits, reload if the unit supports SIGHUP; if plugins do not reload cleanly in your release, perform a controlled restart. On Windows, Telegraf provides `telegraf.exe service` to install, start, stop, and inspect the service; logs are written to Windows Event Viewer per install configuration.

### 10.3. Querying to Verify Data

With **InfluxDB 2.x**, a simple Flux query to check recent total CPU:

```flux
from(bucket: "host_metrics")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle" and
    r.cpu == "cpu-total"
  )
  |> last()
```

If no results appear, check sequentially:

1. Did Telegraf emit measurement `cpu` in `--test`?
2. Is the output plugin pointing to the right URL/org/bucket with write permission?
3. Did the service actually receive the token environment variable?
4. Do hostname/tags differ from the query filter?
5. Do bucket retention and query time range cover the timestamps?
6. Are there type conflicts or write errors in Telegraf/InfluxDB logs?

With InfluxDB 1.x, use InfluxQL and matching database/retention policy; with InfluxDB 3, use SQL/InfluxQL per product. Flux applies only to systems supporting Flux such as InfluxDB 2.x TSM; do not run Flux on InfluxDB 3 Core.

## 11. Choosing Sampling Intervals and Avoiding Over-Collection

Collection intervals affect granularity, agent CPU, point counts, and storage cost. Not every plugin needs 1-second resolution:

| Metric Type | Starting Reference Interval | Reason |
|---|---:|---|
| Host CPU and memory | 10s | Tracks load and pressure trends |
| Disk/inode capacity | 30–60s | Typically changes slower than CPU |
| Disk I/O and network counters | 10s | Sufficient resolution for rate calculation |
| TCP connection states | 10–30s | Detects abnormal spikes without excessive polling |
| Process CPU/RAM | 10–30s | Balances detail against process lookup overhead |
| Short-lived processes | Per requirement; may need event/process exporter | Polling can miss processes shorter than the interval |

These are **starting points**, not strict rules. On hosts with many cores, mounts, or thousands of processes, 1-second polling can consume noticeable agent CPU and inflate ingest volume. Start moderately, observe internal plugin metrics, and tune.

### 11.1. Never Confuse Counters with Gauges

| Metric | Common Type | How to Read |
|---|---|---|
| `usage_idle`, `used_percent`, `available_percent` | Gauge / point-in-time or interval value | Can be plotted directly over time |
| `bytes_recv`, `bytes_sent` | Cumulative counter | Calculate delta/rate |
| `read_bytes`, `write_bytes` | Cumulative counter | Calculate throughput |
| `reads`, `writes` | Cumulative counter | Calculate IOPS via delta/time |
| `iops_in_progress` | Gauge | Instantaneous value |
| `tcp_established` | Count snapshot | Connection count at poll time |
| `pid_count` | Count snapshot | Matching PIDs at sample time |

Plotting a counter directly produces a monotonically rising curve; that does not mean throughput is constantly increasing. Speed requires taking time-normalized differences and handling counter resets.

### 11.2. Controlling Series Count

One host with many CPU cores, interfaces, mount points, disks, and processes can generate many series. Especially with `procstat`, PID or full command-line tags can multiply rapidly as processes restart or spawn per request.

Keep tags stable (`host`, `site`, `interface`, `path`, `exe`, `systemd_unit`). Enable per-CPU or PID-level tagging only when operational questions require it. Do not attach dynamic URLs, request IDs, or ephemeral PIDs as tags "just in case we filter later."

## 12. Permissions and OS Differences

### 12.1. Principle of Least Privilege

Telegraf normally runs under a dedicated `telegraf` user. Many plugins read system telemetry without root, while certain fields require higher privileges:

- `inputs.disk` on Linux reads `/proc/self/mounts` and stats filesystems; if mounts are missing, test reading as user `telegraf` and grant appropriate ACLs.
- `inputs.diskio` in containers may need device access or host info mounts; avoid full privileged mode unless necessary.
- `inputs.procstat` may need root privileges for disk I/O, file descriptor counts, or certain process details.
- `inputs.processes` on Linux reads procfs; `hidepid` policies or container PID namespaces can restrict visibility.
- Remote users via LDAP/NIS on POSIX require the `id` utility in PATH and execute access to resolve usernames; otherwise, plugins may emit only numeric UIDs.

Start with default permissions, run `--test` as the actual service user, identify missing fields, and grant access strictly to those sources. Avoid `chmod -R 777` or running the entire agent as root just for one field.

### 12.2. Differences by OS

| Plugin | Linux | macOS/FreeBSD | Windows |
|---|---|---|---|
| `cpu` | Yes | Yes | Yes |
| `mem` | Yes; many fields from `/proc/meminfo` | Yes, fields vary | Yes; extended stats via performance counters |
| `disk` | Yes | Yes | Yes |
| `diskio` | Yes | Yes | Yes, details depend on platform |
| `net` | Yes; includes protocol stats from procfs | Yes; uses native system mechanisms | Yes |
| `netstat` | Yes | Yes | Per Telegraf plugin/platform support |
| `processes` | Yes; reads `/proc` | Yes; uses `ps` | **Not supported** |
| `procstat` | Yes | Yes | Yes, though Windows-specific plugins may offer fuller detail |

This table reflects general plugin directory guidance; verify exact fields and features on your installed Telegraf/OS. Never copy a Linux config to Windows and assume a plugin is broken because `/proc` does not exist.

## 13. Troubleshooting by Symptom

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No `cpu` measurement | Plugin disabled, config not loaded, or permission/OS error | `telegraf --config ... --test`, check startup logs |
| CPU shows only total, no per-core | `percpu = false` | Enable `percpu` if actually needed |
| CPU usage differs from `top` | Different sample windows, fields, or total/per-core basis | Compare same timestamp window and same metric definition |
| Low RAM `free` while host runs fine | Linux uses page cache; `available` remains high | Track `available` and swap, not just `free` |
| Disk mount missing | `mount_points` filter mismatch, `ignore_fs`, mount/statfs permission | Test user `telegraf` reading `/proc/self/mounts` |
| Disk percent differs from `df` | Different denominator/reserved-block handling | Compare `used/(used+free)` against `df` calculation |
| No `diskio` for NVMe | Device name, `/dev` permissions, container namespace, or driver | Check actual device names and plugin config |
| Network missing interface | Interface down, wrong name, loopback skipped by default | Check `ip link`/`ifconfig` and `interfaces` |
| Network bytes rising without Mbps rate | Viewing cumulative counter | Compute delta/time and handle counter resets |
| Missing `tcp_time_wait` | Plugin emits states with active connections only; absence ≠ zero | Compare OS socket state and poll timing |
| `processes` fails on Windows | Plugin does not support Windows | Use `procstat` or Windows performance counters |
| `procstat_lookup` shows `pid_count=0` | `exe`/`pattern`/`unit` filter mismatch | Verify running process, PATH/`pgrep`, and unit name |
| `procstat` missing `disk_read_bytes` | Insufficient privileges or OS does not expose field | Check service user and plugin support |
| Series grow after each app restart | PID or command line used as a tag | Trim `tag_with`, use stable tags |
| `--test` shows metrics but InfluxDB is empty | `--test` does not run outputs | Use `--once` or live service, check output logs |
| Telegraf service runs but token is missing | Env var exists only in interactive shell | Inject secret cleanly into service environment and verify permissions |
| Some fields vanish after upgrade | Plugin/OS/version changes or `properties` config | Check release notes and plugin docs |

## 14. Lab Exercise: Monitoring an Application Host

### 14.1. Objective

Collect on a Linux host:

- Total CPU, available RAM, and swap.
- Capacity/inodes of root and data mounts.
- Block device and network interface throughput.
- TCP connection counts and process counts by state.
- CPU/RSS of the InfluxDB or target application process.

Use the configuration from section 9 with an InfluxDB 2.x output. Set a 10-second interval for CPU/memory/network; disk usage can use a 30-second per-plugin interval if appropriate.

### 14.2. Execution

**Step 1 — Verify hostname and interfaces:**

```bash
hostname
ip -br link
lsblk
df -hT
free -h
```

These commands identify interface, device, mount point names, and host baseline. On macOS/Windows, use equivalent OS tools.

**Step 2 — Configure Telegraf:** enable input plugins in `telegraf.conf`; replace `eth0`, `/data`, and `influxd` with real values. Ensure output points to bucket `host_metrics`.

**Step 3 — Test plugins once:**

```bash
sudo -u telegraf telegraf \
  --config /etc/telegraf/telegraf.conf \
  --test
```

If the service user cannot read a data source, stdout or logs will report the failing plugin/field. Do not switch immediately to root; identify the exact missing permission.

**Step 4 — Run one write pass in lab:**

```bash
sudo -u telegraf telegraf \
  --config /etc/telegraf/telegraf.conf \
  --once
```

`--once` runs the pipeline once including outputs. Check logs/responses; then query InfluxDB to confirm the bucket received data.

**Step 5 — Run the continuous service:**

```bash
sudo systemctl enable --now telegraf
sudo systemctl status telegraf --no-pager
sudo journalctl -u telegraf -b --no-pager -n 100
```

### 14.3. Evaluating Results

| Question | Metrics to Inspect | Investigation Direction |
|---|---|---|
| Is CPU saturated? | `usage_user`, `usage_system`, `usage_iowait`, per-CPU | Separate app CPU, kernel time, and I/O wait |
| Low on RAM? | `available_percent`, `swap_free`, `procstat` RSS | Determine host pressure vs. per-process RAM growth |
| Disk filling up? | `used_percent`, `inodes_used_percent` by `path` | Find which mount and file type are growing |
| Disk I/O bottlenecked? | `io_await`, `io_util`, `iops_in_progress`, throughput | Cross-check workload and device class |
| Network errors? | `drop_in`, `err_in`, bytes/packets per interface | Inspect NIC, driver, network path |
| Abnormal TCP connections? | `tcp_established`, `tcp_time_wait`, `tcp_close_wait` | Look for connection leaks, churn, backlog |
| One process hogging resources? | `procstat.cpu_usage`, `memory_rss`, `num_threads` | Compare across processes and over time |

Never draw conclusions from a single metric. For instance, high CPU `iowait` should be cross-checked with disk latency; network drops with interface and host/virtual switch stats; growing process RSS trends to distinguish legitimate caching from memory leaks.

## 15. Exercises and Solutions

### Exercise 1 — Low Total CPU but One Core Pegged

An 8-core host reports `cpu-total usage_user=30%`, while `cpu=cpu3 usage_user=98%` continuously for 10 minutes.

**Question:** Are the metrics contradictory?

**Solution:** No. Total CPU is averaged across the whole machine; one core can saturate while other cores sit idle. Enable `percpu = true` to identify single-threaded or core-pinned bottlenecks, then cross-check with `procstat` and scheduler/application behavior.

### Exercise 2 — RAM `free` at 3%, `available` at 35%

**Question:** Should an immediate alert fire?

**Solution:** Not based on `free` alone. Linux uses free RAM for reclaimable caches; inspect `available_percent`, swap activity, memory pressure, and process RSS trends. Alert on sustained low `available` rather than isolated low `free`.

### Exercise 3 — Disk Has 60% Free Space but App Writes Are Slow

**Question:** Which plugin should be enabled?

**Solution:** `inputs.diskio` to measure read/write throughput, `io_await`, `io_util`, and `iops_in_progress`. `inputs.disk` only reports filesystem space remaining, not device latency.

### Exercise 4 — High Network Bytes but Dashboard Shows No Mbps

**Question:** Why?

**Solution:** `bytes_recv`/`bytes_sent` are cumulative counters. Take the delta between two samples divided by elapsed time, converting bytes/s to bits/s. Handle reboots/counter resets, and do not sum across interfaces if an `interface` tag is present.

### Exercise 5 — Process Monitor Creates Too Many Series

**Scenario:** An application spawns hundreds of short-lived workers; `procstat` is configured with `tag_with = ["pid", "cmdline"]`.

**Solution:** Dynamic PIDs and command lines continuously create new tag sets. Filter by executable or systemd unit, drop PID from tags unless per-instance forensics are needed, keep only essential fields, and track series counts. For forensics on short-lived processes, consider a dedicated log/event collector instead of time-series metrics.

### Self-Check Questions

1. **How do `inputs.disk` and `inputs.diskio` differ?** One measures filesystem capacity; the other measures block device I/O activity.
2. **Does `inputs.processes` track RSS per process?** No; it counts processes by state. Use `procstat` for per-process resources.
3. **Does `inputs.net` return bytes/sec?** No, `bytes_recv`/`bytes_sent` are counters; you must compute rates.
4. **Does disk `used_percent` always match `df`?** Not necessarily; the plugin uses `used/(used+free)`.
5. **Does low `free` always mean out of RAM?** No, inspect `available` and swap.
6. **Does `percpu=false` omit total CPU metrics?** No, as long as `totalcpu=true`.
7. **Why avoid tagging by PID by default?** PIDs change, creating high cardinality on restarts or short-lived workers.
8. **Does `telegraf --test` write to InfluxDB?** No; use `--once` or run the service to verify outputs.
9. **Can `inputs.processes` run on Windows?** No; use appropriate Windows plugins or `procstat`.
10. **Can high disk I/O latency occur while disk space is plentiful?** Yes; storage capacity and I/O performance are separate dimensions.

## 16. Official Telegraf Documentation

- [Collect data with input plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/).
- [CPU Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/cpu/).
- [Memory Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/mem/).
- [Disk Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/disk/).
- [DiskIO Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/diskio/).
- [Network Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/net/).
- [Network Connection Statistics Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/netstat/).
- [Processes Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/processes/).
- [Procstat Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/procstat/).
- [Run Telegraf as a service](https://docs.influxdata.com/telegraf/v1/administer/run-as-service/).
- [Test and configure Telegraf input plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/).

**Key takeaway:** `cpu` tells how the host uses compute capacity; `mem` shows available memory and RAM pressure; `disk` measures filesystem space; `diskio` measures device throughput/latency; `net` measures interface traffic; `netstat` observes connection states; `processes` counts system-wide process states; `procstat` tracks selected process resources. Choosing the right plugins, distinguishing counters from gauges, and respecting OS permissions ensures metric series accurately represent host health for queries, dashboards, and alerts in InfluxDB.
