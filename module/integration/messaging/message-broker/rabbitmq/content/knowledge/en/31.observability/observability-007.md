# Monitoring Memory, Disk, File Descriptors, and Resource Alarms in RabbitMQ

## Learning Objectives

RabbitMQ is a central component in asynchronous messaging architectures. When a Java/Spring AMQP publisher sends messages faster than consumers can acknowledge them, backlogs grow; quorum queues and streams can write large volumes of data to disk; and each client connection consumes memory, a socket, and a **file descriptor (FD)**. A broker can still accept connections while rapidly running out of RAM, disk space, or allowed open files/sockets. Looking solely at queue message counts often causes operations teams to detect the problem too late.

This lesson belongs to the **Observability** chapter of the RabbitMQ module. It focuses on **measuring, identifying trends, and setting early alerts** for three critical **node-level** resources: RAM, free disk space, and file descriptors—while connecting them to publisher confirms, consumer acknowledgements, retries, dead-lettering, and quorum queues.

After this lesson, you will be able to:

1. Distinguish **current usage**, **broker thresholds**, **resource alarms**, and **operational alerts**.
2. Read RAM, free disk, and FD metrics accurately from the CLI, Management HTTP API, Prometheus, and the operating system.
3. Understand that **memory/disk alarms block publishers** cluster-wide, whereas **FD exhaustion has no equivalent built-in resource alarm**.
4. Design dashboards and Prometheus alert rules with illustrative thresholds, tracking trends and headroom before hitting limits.
5. Investigate and safely remediate memory alarms, disk alarms, near-exhausted FDs, container OOM kills, and slow publisher confirms.
6. Test alerts in staging without corrupting data or triggering cascading failures in production.

> **Version scope:** Mechanisms and illustrative metric names align with current RabbitMQ 4.x documentation, specifically the Prometheus plugin and monitoring guide for RabbitMQ 4.4. Always verify actual metrics on your deployed version's endpoint; alert thresholds below are **design examples**, not universal SLOs or defaults applicable to every cluster.

## 1. Understanding the Three Resource Types Before Setting Alerts

| Resource | Usage Metrics | Comparison Limit/Threshold | When Approaching or Crossing Limit | RabbitMQ Reaction |
| --- | --- | --- | --- | --- |
| **Node memory** | `mem_used`, RSS/allocated memory, memory breakdown | `vm_memory_high_watermark`, `mem_limit` | RAM grows from connections, queues, binaries, backlogs, allocators; OOM risk | **Memory alarm** when usage exceeds watermark; throttles publishers |
| **Node data disk** | `disk_free`, free bytes, read/write rate | `disk_free_limit` | Quorum/stream data, queue backlogs, WAL/segments/indexes grow; risk of running out of space | **Disk alarm** when free space drops below limit; throttles publishers |
| **Node file descriptors** | `fd_used`, `fd_total`, open TCP sockets | OS `nofile` limit and Erlang runtime `ERL_MAX_PORTS` | Cannot open files/sockets; new connections or I/O operations fail | **No separate memory/disk-style resource alarm for FDs**; accept/file-open errors occur |

Three questions to answer for **every node**:

- **Current state:** how much RAM/FD is in use, and how many bytes of disk remain free?
- **Distance to limit:** how much headroom remains before RabbitMQ or the OS can no longer operate normally?
- **Trend:** how quickly is that headroom shrinking, and does operations have enough time to respond?

Current values plus trends matter far more than a number in isolation. For instance, 20 GiB of free disk can be safe at 1 GiB/day growth yet dangerous if a quorum queue is writing tens of GiB per hour.

### 1.1. A Resource Alarm Is Not a Monitoring Threshold

```text
MEMORY (used rising):       normal --> early warning threshold --> watermark --> memory alarm
DISK (free falling):        normal --> early warning threshold --> disk_free_limit --> disk alarm
FILE DESCRIPTORS (used):    normal --> early warning threshold --> FD limit --> socket/file open errors
```

- A **broker resource alarm** is a self-protection mechanism triggered once resources are already in a danger zone. It is not the starting point for monitoring.
- A **monitoring alert** is configured in Prometheus/Alertmanager or your ops tooling—for example, "RAM reached 80% of watermark for 10 minutes."
- **Alert thresholds must sit below dangerous usage** for RAM/FDs; for disk, alert while **free space is still comfortably above** `disk_free_limit`.
- One resource-starved node can trigger **memory/disk alarms affecting publishing connections across the whole cluster**. Therefore, do not monitor only the node your Java/Spring client connects to.

### 1.2. Connections, Queues, and Vhosts Share Node Resources

Virtual hosts isolate exchange/queue names, users, and permissions; they **do not automatically enforce CPU/RAM/FD/disk quotas**. A high-connection workload or huge backlog in another vhost can still trigger an alarm that blocks publishers cluster-wide.

Each node has its own limits. With quorum queues and streams, replica data also consumes storage across multiple nodes; **replica count cannot be inferred from queue count**. Dashboards must track workloads by node, vhost, queue type, and replica placement.

## 2. Observing Across Three Layers to Isolate Root Causes

```mermaid
flowchart TB
    A["Java / Spring AMQP application<br/>confirm latency · retry · ack · reconnect"]
    B["RabbitMQ broker<br/>mem_used · disk_free · fd_used · alarms · queue backlog"]
    C["OS / container / storage<br/>RSS · cgroup OOM · filesystem · IOPS · nofile"]
    A --> B --> C
    C -.->|"Resource limits push back"| B
    B -.->|"Backpressure and errors to client"| A
```

| Layer | Data to Collect | Purpose |
| --- | --- | --- |
| **OS/VM/Kubernetes** | Cgroup memory limit, RSS, page cache, OOM kills, filesystem free bytes, I/O latency, file handle limits, TCP states | Distinguish real node/container limits from storage/network bottlenecks |
| **RabbitMQ node/cluster** | Watermarks, memory breakdown, disk free/limit, FD used/total, memory/disk alarms, cluster-wide alarms | Identify which resource is nearing its threshold and which node triggered the alarm |
| **Queue/connection** | Ready/unacked messages, queue bytes/type, publish/deliver/ack rates, active connections/channels/consumers, blocked connections | Locate the workload creating pressure and its effect on message flow |
| **Application** | Publisher confirm duration/nack/timeout, blocked/unblocked callbacks, consumer processing time, ack/reject/retry/DLQ, business backlog age | Measure user impact and separate broker faults from slow downstream consumers |

**Never rely on `curl /metrics` or Management UI as your sole observability source**: when a node loses networking or gets OOM-killed, its endpoint disappears too. Monitoring must track both **scrape availability** and OS/container metrics across all nodes.

## 3. Tracking Memory: Usage, Watermark, and Causes

### 3.1. How Does the Memory Watermark Work?

RabbitMQ 4.x defaults to:

```ini
# Memory alarm threshold equal to 60% of RAM detected by the node
vm_memory_high_watermark.relative = 0.6
```

When RabbitMQ's memory footprint **exceeds** the threshold, the broker raises a memory alarm and blocks/throttles publishing connections. Once RAM drops below the threshold and the alarm clears, publishers can resume. A memory alarm can propagate across nodes in a cluster because RabbitMQ halts writers that increase cluster-wide risk.

**The watermark triggers backpressure—it is not a hard process memory cap.** RabbitMQ can temporarily overshoot the watermark; the OS or container runtime can still OOM-kill the broker if it breaches real memory limits.

Ways to express the threshold:

```ini
# Option A: dedicated VM where node RAM detection is accurate
vm_memory_high_watermark.relative = 0.5

# Option B: pod/container with a fixed memory limit
# Pick ONLY ONE mode in actual configuration:
# vm_memory_high_watermark.absolute = 2Gi
```

**On Kubernetes/Docker, prefer an absolute watermark** because RabbitMQ does not always detect cgroup limits accurately. For example, on a pod granted 4 GiB RAM, setting a 2 GiB absolute watermark is one illustrative choice; benchmark in practice to leave room for OS/page cache, memory allocators, and spikes.

### 3.2. Memory Metrics to Inspect Together

| Metric | Source | How to Read |
| --- | --- | --- |
| `mem_used` | Management API `/api/nodes` | Memory used by the RabbitMQ node per broker accounting |
| `mem_limit` | Management API `/api/nodes` | Byte threshold triggering a memory alarm |
| `mem_alarm` | Management API `/api/nodes` | Alarm status on the node |
| `rabbitmq_process_resident_memory_bytes` | Prometheus `/metrics` | Node resident memory reported by RabbitMQ |
| `rabbitmq_resident_memory_limit_bytes` | Prometheus `/metrics` | Memory high watermark in bytes |
| `rabbitmq_alarms_memory_used_watermark` | Prometheus `/metrics` | Memory alarm state |
| `memory_breakdown` | `rabbitmq-diagnostics` | Memory broken down by component/allocator to pinpoint cause |
| RSS/cgroup, swap, OOM | OS/Kubernetes | Risk of termination by kernel or container runtime |

Early-warning formula:

```text
memory_watermark_ratio =
    rabbitmq_process_resident_memory_bytes
    / rabbitmq_resident_memory_limit_bytes

Example warning at 0.80:
    RabbitMQ is at roughly 80% of its memory watermark,
    NOT 80% of host RAM and NOT yet a triggered memory alarm.
```

Never confuse `mem_limit` with total machine RAM. With relative watermark `0.6` on a 16 GiB VM, the watermark is ~9.6 GiB; alerting at 80% of watermark fires before 9.6 GiB, not at 80% of total host RAM.

### 3.3. Analyzing Abnormal Memory Growth

Common causes:

- Many concurrent **connections/channels**, especially when clients do not reuse connections.
- Overly large **consumer prefetch** inflating unacknowledged deliveries and keeping payloads in memory while consumers lag.
- Growing queue backlogs when publish rate exceeds consume rate; classic/quorum/stream queues use memory differently.
- High-cardinality plugins/metrics collection, huge numbers of queues/consumers, or large topology/metadata.
- Erlang memory allocators/binary heaps and garbage collection causing RSS to shift unevenly relative to message count.
- Misdetected container memory limits or co-located processes consuming RAM, creating OS-level pressure.

Read-only diagnostic commands:

```bash
# Summary of node resources, version, and thresholds
rabbitmq-diagnostics -n rabbit@rmq-a status

# RAM breakdown by component/allocator
rabbitmq-diagnostics -n rabbit@rmq-a memory_breakdown

# View effective config (be careful sharing output containing internal details)
rabbitmq-diagnostics -n rabbit@rmq-a environment

# Connection/channel/queue counts to correlate workload
rabbitmqctl -n rabbit@rmq-a list_connections name state channels
rabbitmqctl -n rabbit@rmq-a -p orders-prod list_queues \
  name type messages_ready messages_unacknowledged consumers
```

**Trend analysis:** if `mem_used` climbs while `messages_ready` stays flat, inspect connection/channel counts, unacked deliveries, `memory_breakdown`, binary usage, and recent app/metrics changes. Never jump to "queues are overflowing" just because RAM rose.

## 4. Tracking Disk: Data Partition, Free Bytes, and Backlog Growth Rate

### 4.1. Disk Alarm Measures **Remaining Free** Space

RabbitMQ 4.x defaults to roughly **50 MB** free disk—typically **far too low** for production. A disk alarm triggers when free space on the filesystem holding the **RabbitMQ node data directory** falls below `disk_free_limit`:

```ini
# Illustrative production example assuming a large enough PVC/disk:
disk_free_limit.absolute = 10GB
```

Do not confuse `disk_free_limit.absolute = 10GB` with "queues may use at most 10 GB." It is the **minimum free reserve** RabbitMQ tries to preserve. RabbitMQ can continue writing between when the alarm starts and when flow control fully engages; filesystem checks are also periodic, so a disk can still fill up before the broker reacts completely.

RabbitMQ also supports a relative disk free limit; **relative here is a multiple of node RAM**, not a percentage of disk capacity. For straightforward operational verification, this lesson uses absolute disk free limits.

### 4.2. Check the Right Filesystem Holding Data

On Linux/VMs, do not run only `df -h /`: RabbitMQ data often lives on a separate disk, PVC, volume, or mount. Retrieve the actual database directory from `rabbitmq-diagnostics status` and inspect that filesystem:

```bash
# Assuming actual data dir is /var/lib/rabbitmq/mnesia.
# Replace with the path shown by rabbitmq-diagnostics status.
df -h /var/lib/rabbitmq/mnesia
df -i /var/lib/rabbitmq/mnesia

# Check mount and OS filesystem space
findmnt -T /var/lib/rabbitmq/mnesia

# NEVER delete RabbitMQ data files to "free disk space."
```

`df -h` measures free bytes while `df -i` measures free inodes: a filesystem can have plenty of free bytes yet run out of inodes. RabbitMQ's disk alarm tracks free bytes only; inode exhaustion causes separate I/O failures, so do not assume the disk alarm catches every storage failure.

In Kubernetes, monitor the **PVC mounted to the RabbitMQ data directory**, filesystem quotas, pod ephemeral storage, and log volumes if separate from the data dir. CSI/node-exporter metrics show volume-level free bytes and latency, whereas RabbitMQ metrics give the broker's perspective.

### 4.3. Disk Metrics to Place on One Dashboard

| Metric | Source | Meaning |
| --- | --- | --- |
| `disk_free` | Management API `/api/nodes` | Free space on the node's data filesystem |
| `disk_free_limit` | Management API | Threshold triggering the disk alarm |
| `disk_free_alarm` | Management API | Whether the node is under a disk alarm |
| `rabbitmq_disk_space_available_bytes` | Prometheus | Current available bytes |
| `rabbitmq_disk_space_available_limit_bytes` | Prometheus | Minimum free space required by broker |
| `rabbitmq_alarms_free_disk_space_watermark` | Prometheus | Disk alarm state |
| Disk write/read rate, fsync latency | OS + RabbitMQ | Space consumption rate and I/O congestion |
| `messages_ready`, unacked, queue bytes | Queue metrics | Explains why stored data is growing |
| Retention and Raft WAL/segments | Quorum queues / Streams | Auxiliary storage can grow independently of ready message count |

Two easy-to-interpret calculations:

```text
disk_headroom_bytes =
    rabbitmq_disk_space_available_bytes
    - rabbitmq_disk_space_available_limit_bytes

disk_headroom_time ≈ disk_headroom_bytes / net_disk_fill_rate_bytes_per_second
    (valid only when net write rate > 0 and reasonably steady)
```

A well-designed alert warns when "space above the disk alarm drops below planned reserve" rather than waiting for `disk_free_alarm = true`. To estimate time-to-exhaustion, measure **actual disk growth rate**, not just queue message counts.

### 4.4. Quorum Queues/Streams and Disk

For quorum queues and streams, message payloads, Raft/WAL/indexes/segments, and replica placement all impact disk usage. Each replica lives on **a separate node with its own disk**. Consequently:

- One queue generates disk load across multiple nodes.
- Dropping queue message counts **do not guarantee** immediate recovery of free filesystem bytes; cleanup, segment retention, and compaction lag behind.
- A full disk on one replica degrades quorum/leader health rather than merely pausing that single node.
- Never manually delete files inside WALs, segments, Mnesia, or quorum data directories while the broker is running.

## 5. Tracking File Descriptors: How Many Sockets and Files a Node Can Open

### 5.1. What Is a File Descriptor?

On Linux/Unix, an FD is a handle a process uses to reference **TCP sockets, files, pipes, and other I/O resources**. In RabbitMQ, each client connection generally requires at least one socket/FD, alongside data files, logs, inter-node links, and internal handles.

When `fd_used` approaches `fd_total`, the node may:

- Fail to accept new client connections.
- Fail to open data/log files or internal sockets.
- Log errors like `too many open files`, `EMFILE`, connection refused/closed, or I/O disruptions.

**There is no built-in resource alarm for FDs equivalent to memory/disk alarms.** Therefore, configure **proactive alerts** on `fd_used / fd_total`, paired with logs and connection churn.

### 5.2. Which Limits Actually Apply?

| Limit | Role | How to Check |
| --- | --- | --- |
| **Per-process soft/hard `nofile`** | Max FDs the RabbitMQ process can open | `/proc/<beam-pid>/limits`; `rabbitmq-diagnostics status` |
| **OS system-wide limits** | Kernel limit on total file handles | `sysctl fs.file-max` / kernel metrics |
| **`ERL_MAX_PORTS`** | Erlang runtime internal port/handle limit; must align with `nofile` | `rabbitmqctl eval 'erlang:system_info(port_limit).'` |
| **`fd_total` and `fd_used`** | Limit reported by RabbitMQ and current usage | Management API and Prometheus metrics |

RabbitMQ documentation recommends **at least tens of thousands of FDs** for production—commonly starting around **65,536** for RabbitMQ nodes and scaling up with load. This is **not an enforced default**, nor does editing `rabbitmq.conf` automatically grant the process 65,536 FDs.

A rough planning estimate:

```text
minimum_fd_capacity
    ≈ 1.5 × peak_concurrent_client_connections_per_node
      + additional_files_for_queues_logs_and_replicas
      + operational_headroom
```

Actual FD needs also depend on connection churn, queue counts, stream segments, and storage engines. For socket-heavy workloads, check TCP buffer RAM, Erlang processes, and network capacity at the same time.

### 5.3. Inspecting and Configuring on Linux/systemd

**Inspect current limits** (read-only):

```bash
rabbitmq-diagnostics -n rabbit@rmq-a status

# Read limits of the actual running beam.smp process.
# Get the PID from rabbitmq-diagnostics status or process tools.
cat /proc/<beam-pid>/limits

# Check effective runtime port limit
rabbitmqctl -n rabbit@rmq-a eval 'erlang:system_info(port_limit).'

# Shell ulimit -n reflects ONLY THE CURRENT SHELL,
# not necessarily the RabbitMQ service limit under systemd:
ulimit -n
```

To raise `nofile` for a systemd service, a drop-in override looks like:

```ini
# /etc/systemd/system/rabbitmq-server.service.d/limits.conf
[Service]
LimitNOFILE=65536
```

Apply via an appropriate deployment procedure—such as `systemctl daemon-reload` followed by a **controlled service restart**—and verify the **live limits of the new PID**. Do not write a drop-in file blindly from this lesson; this is a config template only. If raising FDs above 65,536, inspect and raise `ERL_MAX_PORTS` and OS kernel limits accordingly. Avoid raising limits sky-high without checking memory allocation and Erlang runtime footprint.

In Docker/Kubernetes, limits come from container runtime `ulimits`, runtime config, or Operator pod specs; changing host `ulimit` in a terminal does not change a running pod's process limits.

### 5.4. FD Usage Ratio and Leak Signals

```text
fd_usage_ratio = fd_used / fd_total

Example:
    fd_used  = 40,000
    fd_total = 65,536
    ratio ≈ 61%

If fd_used climbs steadily while concurrent connections remain flat,
inspect connection/channel churn, logs, and other open file handles.
```

Reference thresholds:

- **Warning:** `fd_usage_ratio > 0.75` sustained for 10 minutes.
- **Critical:** `fd_usage_ratio > 0.90` for 2 minutes, or rapid climb.
- Beyond ratios, watch **absolute remaining free FDs** so a node with a small limit does not exhaust connection capacity during a sudden spike before percentage thresholds look severe.

These are **operator-chosen** thresholds; tune them to peak connections per node, reconnect rates, and incident response capacity.

## 6. Quick Inspection via RabbitMQ CLI and Management UI

### 6.1. Read-Only CLI Commands Per Node and Cluster

```bash
# Node status: memory, disk, file descriptors, run queue...
rabbitmq-diagnostics -n rabbit@rmq-a status

# RAM breakdown to diagnose root cause
rabbitmq-diagnostics -n rabbit@rmq-a memory_breakdown

# View cluster-wide resource alarms from a reachable node
rabbitmq-diagnostics -n rabbit@rmq-a alarms

# Health check: fails when the cluster has any resource alarm
rabbitmq-diagnostics -n rabbit@rmq-a check_alarms

# Health check scoped to node A only
rabbitmq-diagnostics -n rabbit@rmq-a check_local_alarms

# Inspect connection states (including blocked/blocking if any)
rabbitmqctl -n rabbit@rmq-a list_connections name state channels

# Inspect backlog per vhost
rabbitmqctl -n rabbit@rmq-a -p orders-prod list_queues \
  name type messages_ready messages_unacknowledged consumers

# Inspect cluster members and network partitions
rabbitmq-diagnostics -n rabbit@rmq-a cluster_status
```

Distinctions:

- `alarms` and `check_alarms` cover cluster scope; `check_local_alarms` checks only the target node.
- `rabbitmq-diagnostics status` gives **point-in-time** state, not a substitute for time-series monitoring.
- When a node is unreachable, CLI calls to it will fail. Never treat "unreadable" as "no alarm."
- Use resource-alarm checks carefully for readiness/monitoring. **Never configure a liveness probe to auto-restart a node on memory/disk alarms**, as restarts worsen outages and do not clear backlogs.

### 6.2. Management UI and HTTP API

The `rabbitmq_management` plugin provides a UI and REST API. Two common endpoints:

```http
GET /api/nodes
GET /api/nodes/{node}
```

Example node metrics JSON:

```json
{
  "name": "rabbit@rmq-a",
  "mem_used": 3221225472,
  "mem_limit": 4294967296,
  "mem_alarm": false,
  "disk_free": 30000000000,
  "disk_free_limit": 10000000000,
  "disk_free_alarm": false,
  "fd_used": 12000,
  "fd_total": 65536
}
```

This is an **abbreviated example**, not a full live API payload. RAM/disk values are in bytes; FD values are handle counts. Key dashboard ratios:

- `mem_used / mem_limit`: usage relative to watermark.
- `disk_free - disk_free_limit`: headroom above disk alarm.
- `fd_used / fd_total`: FD utilization ratio.
- `mem_alarm` / `disk_free_alarm`: active alarm flags requiring immediate investigation.

When polling the HTTP API for monitoring, restrict access via a dedicated read-only account and TLS; never pass passwords in URLs, commit credentials in scripts, or expose the Management API to the Internet. Management UI is great for ad-hoc debugging but stores only recent history—**never rely on it as production's primary long-term metrics store**.

## 7. Long-Term Metric Collection with Prometheus and Grafana

### 7.1. Enabling the Exporter and Scraping Every Node

RabbitMQ includes the `rabbitmq_prometheus` plugin, exposing metrics by default on **TCP 15692** at `/metrics`.

```bash
# On every node to be monitored
rabbitmq-plugins enable rabbitmq_prometheus

# Verify listener
rabbitmq-diagnostics listeners

# From a host permitted to access metrics (private network)
curl --fail --silent http://rmq-a.internal:15692/metrics | head -n 20
```

Example Prometheus config scraping all three nodes:

```yaml
scrape_configs:
  - job_name: "rabbitmq"
    scrape_interval: 30s
    metrics_path: /metrics
    static_configs:
      - targets:
          - "rmq-a.internal:15692"
          - "rmq-b.internal:15692"
          - "rmq-c.internal:15692"
```

Keep the metrics endpoint inside a protected monitoring network, using TLS/proxies and authentication where required. **Never** scrape solely through a shared load balancer, which can hit one node repeatedly and miss alarms on others. Scrape every node individually to catch alarms on any member.

RabbitMQ docs suggest ~**15–30 second** scrape intervals for the Prometheus exporter; adjust to your cluster size and monitoring capacity. A memory/disk/FD dashboard needs at least several hours of time series plus days/weeks of history to spot gradual leaks.

### 7.2. Official Metric Names for Alerting

On the default `/metrics` endpoint (RabbitMQ 4.x Prometheus plugin):

| Prometheus Metric | Type / Meaning | Used For |
| --- | --- | --- |
| `rabbitmq_process_resident_memory_bytes` | Gauge, bytes of RAM used | Memory usage |
| `rabbitmq_resident_memory_limit_bytes` | Gauge, memory watermark (bytes) | Memory alarm limit |
| `rabbitmq_disk_space_available_bytes` | Gauge, free disk bytes | Disk capacity |
| `rabbitmq_disk_space_available_limit_bytes` | Gauge, minimum required free disk | Disk alarm limit |
| `rabbitmq_process_open_fds` | Gauge, open FDs | FD capacity |
| `rabbitmq_process_max_fds` | Gauge, allowed FD limit | FD limit |
| `rabbitmq_process_open_tcp_sockets` | Gauge, open TCP sockets | Separating socket FDs from file FDs |
| `rabbitmq_alarms_memory_used_watermark` | Gauge, alarm state | Memory alarm active |
| `rabbitmq_alarms_free_disk_space_watermark` | Gauge, alarm state | Disk alarm active |

Note that older dashboards or third-party exporters may use different metric names. Inspect `/metrics` on your exact cluster and exporter version—**never guess metric names from JSON fields**. `rabbitmq_alarms_*` series report alarm state (typically 0/1); if a series is missing due to another plugin/configuration, never assume an absent metric means the alarm cleared.

### 7.3. PromQL Queries for Dashboards

Memory watermark utilization in percent:

```promql
100 *
rabbitmq_process_resident_memory_bytes
/
clamp_min(rabbitmq_resident_memory_limit_bytes, 1)
```

Free disk headroom above disk alarm in GiB:

```promql
(
  rabbitmq_disk_space_available_bytes
  - rabbitmq_disk_space_available_limit_bytes
) / (1024 * 1024 * 1024)
```

FD utilization percentage:

```promql
100 *
rabbitmq_process_open_fds
/
clamp_min(rabbitmq_process_max_fds, 1)
```

Detecting active memory/disk alarms:

```promql
rabbitmq_alarms_memory_used_watermark > 0
or
rabbitmq_alarms_free_disk_space_watermark > 0
```

When visualizing a cluster, never average across nodes and conclude everything is fine. One node at `99%` FDs alongside two nodes at `10%` looks harmless in a cluster average. Plot **per node** or use `max by (cluster)` when Prometheus service discovery supplies a reliable `cluster` label.

### 7.4. Example Prometheus Alert Rules

Thresholds below are **templates to customize**. Disk headroom must reflect real write rates and operator response times—never deploy defaults to production without analysis.

```yaml
groups:
  - name: rabbitmq-resource-alerts
    rules:
      - alert: RabbitMQMemoryApproachingWatermark
        expr: |
          rabbitmq_process_resident_memory_bytes
          / clamp_min(rabbitmq_resident_memory_limit_bytes, 1) > 0.80
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "RabbitMQ memory is above 80% of its watermark"

      - alert: RabbitMQMemoryAlarm
        expr: rabbitmq_alarms_memory_used_watermark > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "RabbitMQ memory alarm: publishers may be blocked"

      - alert: RabbitMQDiskHeadroomLow
        # Example requiring at least 10 GiB HEADROOM above disk_free_limit.
        # Tune to net write rate and remediation time.
        expr: |
          (rabbitmq_disk_space_available_bytes
          - rabbitmq_disk_space_available_limit_bytes)
          < 10 * 1024 * 1024 * 1024
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "RabbitMQ disk headroom below planned reserve"

      - alert: RabbitMQDiskAlarm
        expr: rabbitmq_alarms_free_disk_space_watermark > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "RabbitMQ disk alarm: publishers may be blocked"

      - alert: RabbitMQFileDescriptorsHigh
        expr: |
          rabbitmq_process_open_fds
          / clamp_min(rabbitmq_process_max_fds, 1) > 0.80
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "RabbitMQ used over 80% of open FD limit"

      - alert: RabbitMQMetricsUnavailable
        expr: up{job="rabbitmq"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus cannot scrape a RabbitMQ node"
```

**Read alert conditions carefully:**

- `80% memory watermark` warns **before** a memory alarm fires; it does not mean "80% of total machine RAM."
- `disk headroom < 10 GiB` does not mean free disk is under 10 GiB; it means **free disk is less than 10 GiB above `disk_free_limit`**. If disk limit is 10 GB and free disk is 15 GB, headroom is only 5 GB.
- `FD used > 80%` is an **operational alert**, not a broker resource alarm sent to publishers.
- `up == 0` proves only that the exporter endpoint failed to scrape; cross-check RabbitMQ CLI, infrastructure checks, and network before deciding whether the broker is down or monitoring broke.
- When configuring HA Prometheus/Alertmanager, exclude intentional maintenance silences rather than using silences to hide persistent resource exhaustion.

### 7.5. `/metrics/detailed` and Monitoring Cost

RabbitMQ also exposes:

```text
/metrics/per-object
/metrics/detailed?family=node_coarse_metrics&family=node_metrics
/metrics/memory-breakdown
```

`/metrics/detailed` filters by requested families and prefixes metric names with **`rabbitmq_detailed_`**, for example:

```text
rabbitmq_detailed_process_open_fds
rabbitmq_detailed_process_max_fds
rabbitmq_detailed_process_resident_memory_bytes
rabbitmq_detailed_resident_memory_limit_bytes
rabbitmq_detailed_disk_space_available_bytes
rabbitmq_detailed_disk_space_available_limit_bytes
```

**Never write a query for `rabbitmq_process_open_fds` while scraping `/metrics/detailed` and expect the same metric name.** Match the endpoint and prefix consistently.

`/metrics/per-object` can generate huge payloads across tens of thousands of queues/connections; avoid it for node memory/disk/FD dashboards. `/metrics/memory-breakdown` is heavier because it inspects Erlang processes; scrape it infrequently or only during deep memory investigations.

## 8. Connecting Broker Alarms to Java/Spring AMQP

### 8.1. What Happens When a Memory/Disk Alarm Fires?

When any RabbitMQ node crosses its memory watermark or drops below its free disk limit, RabbitMQ **temporarily blocks publishing** on connections sending messages. In a cluster, this affects publishers connected to other nodes as well.

RabbitMQ AMQP 0-9-1 provides `connection.blocked` and `connection.unblocked` extensions observable in the RabbitMQ Java Client. Key behaviors:

- Publisher confirms experience higher latency, timeouts, or unknown outcomes.
- Clients can block on TCP/writes or lose connections under network load; never treat "no confirm yet" as "the broker definitely did not receive the message."
- Consumer-only connections continue receiving and ACKing messages, helping drain backlogs.
- If **one shared connection is used for both publisher and consumer**, blocking the connection can stall consumer processing too. Consider separate connection factories/connections by role.

Java Client example monitoring blocked state:

```java
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;
import java.io.IOException;

public final class RabbitMqBlockedMonitoring {
    public static void register(Connection connection) {
        connection.addBlockedListener(new BlockedListener() {
            @Override
            public void handleBlocked(String reason) throws IOException {
                // Record metric/alert and throttle or pause publishing.
                System.err.println("RabbitMQ publisher blocked: " + reason);
            }

            @Override
            public void handleUnblocked() throws IOException {
                // Clear blocked flag and resume under controlled rate limits.
                System.out.println("RabbitMQ publisher unblocked");
            }
        });
    }
}
```

This is an **illustrative listener snippet**, not a standalone compilable program. Production must tie callbacks into publisher throttling, confirm tracking, backoff retries, and application metrics. Java/Spring AMQP still requires proper publisher confirms and consumer acknowledgements.

### 8.2. Application Metrics to Confirm User Impact

| Broker Symptom | Java/Spring Metrics to Correlate | Expected Action |
| --- | --- | --- |
| Memory alarm | Blocked connections, confirm latency, publish queue/pending, retry count | Throttle producer, scale consumers if safe, locate memory consumer |
| Disk alarm | Confirm latency/timeouts, publish rate, backlog age | Prioritize expanding/freeing disk safely; avoid retry storms |
| FD near limit | Connection open failures, reconnect rate, TCP errors, channels | Stop churn, reuse connections, check `nofile`/Erlang limits |
| Growing queue backlog | Consumer processing latency, ack throughput, DLQ volume | Optimize consumers, prefetch, and downstream data stores |
| Metrics endpoint unreachable | Client heartbeat/reconnects, OS/K8s pod status | Distinguish broker outage from scrape/network failure |

With **publisher confirms**, confirmed messages and still-pending messages must be tracked separately. If a connection drops before confirm, outcome is indeterminate; resending can create duplicates. With manual consumer ACKs, committing a business transaction and losing the ACK triggers redelivery. **Idempotency** keyed by event/message ID protects business state.

## 9. Runbook 1 — Memory Alarm or Uncontrolled RAM Growth

**Symptoms:** `mem_alarm = true`, `rabbitmq_alarms_memory_used_watermark > 0`, RAM near watermark, publishers blocked, confirm latency rising.

**Safe procedure:**

1. Identify the **first node** that triggered the alarm and cluster-wide status via `rabbitmq-diagnostics alarms`; compare `mem_used`/`mem_limit` across nodes.
2. Correlate `memory_breakdown`, RSS/cgroup, OOM events, `messages_ready`/`unacknowledged`, connection/channel counts, queue types, and plugin impact.
3. If backlog stems from fast producers, apply **producer backpressure/rate limiting**, smooth bursts, and prevent retry loops. If slow consumers stem from DB/HTTP downstream, fix the bottleneck instead of blindly raising prefetch.
4. If RAM climbs from connection churn/leaks, check Java/Spring connection factories, connection/channel creation rates, heartbeats, and close lifecycles.
5. If workload exceeds provisioned capacity, add CPU/RAM or scale consumers/brokers appropriately; in containers, verify memory limits and absolute watermarks.
6. Consider adjusting the memory watermark only after verifying real node RAM and sufficient OS/cache headroom; **never raise the watermark just to silence an alarm**.
7. Verify the alarm clears, confirm latency normalizes, and all pending messages are reconciled.

**Do NOT:** kill the RabbitMQ process because of an alarm, restart nodes repeatedly, delete queues to drop RAM, or set the watermark right against the cgroup limit without OOM headroom.

## 10. Runbook 2 — Disk Alarm or Rapidly Shrinking Disk Headroom

**Symptoms:** `disk_free_alarm = true`, free bytes near/below `disk_free_limit`, cluster-wide publisher blocking, heavy writes on quorum queue nodes.

**Safe procedure:**

1. Identify the exact **mount holding the RabbitMQ data directory** and its free bytes via `status`, `df`, and PVC/CSI metrics; do not check the root filesystem by mistake.
2. Compute `disk_headroom_bytes`, observe net write rate (writes minus reclamation), and estimate time to exhaustion.
3. Analyze queue/stream backlogs, TTL/retention, dead-lettering, replica counts, and WAL/segments; inspect consumer lag, disk latency, and I/O errors.
4. Prioritize **expanding the volume** via tested storage procedures, or draining data through healthy consumption/owner-approved retention/deletions.
5. Temporarily throttle publishers to slow backlog growth; for streams/quorum queues, account for replica disk across all member nodes.
6. Never manually delete files in `/var/lib/rabbitmq/mnesia`, quorum Raft logs, or stream segments—doing so corrupts data and cluster state.
7. Once free disk rises above the limit, confirm the alarm clears and verify confirms, application backlogs, and queue/replica health, as space reclamation may lag.

**Do NOT:** slash the disk limit down to a few MB to let publishers write while the filesystem is nearly full—that pushes the system toward hard outages and data loss.

## 11. Runbook 3 — File Descriptors Near Exhaustion

**Symptoms:** high `fd_used/fd_total`, connection handshake failures, `EMFILE` / `too many open files` log errors, Java/Spring clients reconnect-looping or unable to open channels.

**Safe procedure:**

1. Check `rabbitmq-diagnostics status` and `fd_used`/`fd_total` on each node; inspect `rabbitmq_process_open_tcp_sockets` to distinguish TCP FDs from other file FDs.
2. Compare `/proc/<beam-pid>/limits` against systemd/container limits; inspect `ERL_MAX_PORTS` if `nofile` was already raised. Never rely on an admin shell's `ulimit -n`.
3. Hunt down connection churn: is an app opening a TCP connection per message? Is a bug leaking unclosed connections/channels? Are proxy/LB health checks constantly opening sockets?
4. Count queues/streams, storage file handles, logs, and recent workload changes; correlate FD growth with recent deployments.
5. Eliminate unnecessary connections, reuse client connection pools/caching, cap connections sensibly, or scale nodes / raise FD limits under a controlled runbook.
6. If raising `LimitNOFILE`/`ERL_MAX_PORTS`, verify kernel limits, perform a rolling restart preserving quorum, and verify the live FD limit on the new PID.
7. Monitor FD ratio and absolute headroom afterward; confirm mass connection errors have stopped.

**Do NOT:** restart the entire cluster simultaneously to "free FDs," or raise process limits endlessly without fixing connection leaks.

## 12. Designing Alerts by Environment and Severity

This is an **illustrative table** for building runbooks. Calibrate it against real RabbitMQ cluster telemetry and incident capacity; do not treat it as a mandatory policy for every environment.

| Environment | Early Memory | Early Disk | Early FD | When Broker Alarm Fires |
| --- | --- | --- | --- | --- |
| **Development** | > 80% watermark for 10 min | Free disk approaching limit; account for small disks | > 80% limit for 10 min | Log for testing and diagnostic practice |
| **Staging** | > 75–80% watermark for 5–10 min | Sufficient reserve for load/failover tests | > 75–80% FD limit | Alert owner; practice runbook |
| **Production VM** | Warning > 80%, critical near watermark or active alarm | Headroom based on write rate/expansion time, never % alone | Warning > 75–80%, critical > 90% | **Critical**, evaluate blocked publishers, app impact, and SLA |
| **Production Kubernetes** | Combine absolute watermark, cgroup memory limit, and OOM metrics | Track PVC free bytes, storage latency, disk alarm | Track process `nofile`, container runtime, and TCP socket usage | Critical to app and infra owners; check pod health and quorum |

**Early warnings should not rely solely on percentages:** 20 GiB free disk can be less than one hour's writes; 1,000 free FDs will not survive 5,000 clients reconnecting simultaneously. Factor in **resource consumption rate, time-to-threshold, and observed peak loads**.

### 12.1. Who Gets Notified When?

- **Proactive warning:** per-node dashboard; on-call reviews trends and opens a capacity ticket.
- **Critical resource alarm:** page RabbitMQ platform team + publisher/consumer owners; assess impact and run the runbook.
- **FD exhaustion or near-zero disk:** treat urgently even without a memory/disk alarm, because the node may imminently stop accepting connections or writes.
- **Exporter unreachable:** trigger infrastructure check; do not assume the broker is dead and blindly restart pods.
- **Post-incident:** record alarm start time, node, workload, backlog rate, remediation decisions, confirm/ACK reconciliation, and preventive follow-ups.

## 13. Practicing Alert Verification in Staging

Run tests only on an **isolated staging node/cluster** with synthetic apps—never live customer data. The goal is verifying dashboards, alarms, and client behavior, not filling RAM/disk/FDs in production.

### 13.1. Testing a Recoverable Memory Alarm

RabbitMQ lets you temporarily set the watermark via CLI. On a **standalone single-node lab**:

```bash
# LAB ONLY: set watermark to 0 to force a memory alarm
rabbitmqctl set_vm_memory_high_watermark 0

# Inspect broker alarm and exporter metric
rabbitmq-diagnostics alarms
rabbitmq-diagnostics check_local_alarms

# Expected: publishers are blocked; consumer-only clients can keep processing.
# End of lab: restore the threshold saved before the experiment.
rabbitmqctl set_vm_memory_high_watermark 0.6

# Verify alarm cleared if no other cause remains
rabbitmq-diagnostics alarms
```

To avoid breaking prior settings, **record the active watermark before testing**. `0.6` is only the RabbitMQ 4.x default; if your lab used an absolute 2 GiB watermark, restore that exact setting. CLI changes persist only until node restart; durable settings live in `rabbitmq.conf` or automation.

**Never set watermark 0 on a node inside a production cluster**, because a single node's alarm can block publishers cluster-wide. Never test disk alarms by filling a real data PVC.

### 13.2. Testing FD Alerts Without Exhausting FDs

Instead of opening tens of thousands of sockets to hit the hard limit, in staging you can:

1. Generate a moderate connection workload and observe `rabbitmq_process_open_fds` rise.
2. Verify dashboards compute the ratio accurately against `rabbitmq_process_max_fds`.
3. In a Prometheus rule test or isolated test environment, temporarily lower the alert threshold below baseline to verify alert → Alertmanager → notification → runbook.
4. Restore the real threshold; never lower `LimitNOFILE` dangerously on nodes holding real data.

### 13.3. Test Exit Checklist

- [ ] `/metrics` of every RabbitMQ node is scraped; `up` maps per node.
- [ ] Dashboards show memory used/watermark, disk free/limit, and fd used/total in consistent units.
- [ ] Memory/disk alarms appear in CLI and Prometheus promptly and clear after recovery.
- [ ] Applications detect blocked publishers and measure confirm latency without infinite retry loops.
- [ ] Consumer manual ACKs and idempotency protect business state during redeliveries.
- [ ] Alert rules route to the right owners with runbooks and never auto-restart RabbitMQ on resource alarms.
- [ ] FD alert firing is tested without trying to break the host.
- [ ] All test overrides are rolled back and cluster state is clean afterward.

## 14. Common Mistakes and Self-Check Questions

### 14.1. Common Mistakes

| Misconception | Correct Understanding |
| --- | --- |
| "Memory watermark is a hard RAM cap." | Watermark is where **publisher throttling begins**; the process can still overshoot and get OOM-killed. |
| "Disk free limit is a total queue storage quota." | It is the **minimum free bytes** required on the data directory filesystem. |
| "A memory alarm on one node only affects publishers on that node." | Resource alarms can **block publishing cluster-wide**. |
| "High FD usage triggers a RabbitMQ `fd_alarm` like `disk_alarm`." | **No equivalent built-in alarm exists**; monitor FDs proactively. |
| "With 3 nodes, averaging RAM/FD across them is good enough." | One bottlenecked node still disrupts the cluster; track per-node and max. |
| "FDs = client connection count." | FDs cover sockets **plus many files and internal handles**. |
| "`ulimit -n` in my terminal shows `rabbitmq-server`'s limit." | Services/containers have separate limits; check `beam.smp` PID and `status`. |
| "Management UI suffices for a month of historical metrics." | Use Prometheus/external TSDB for long-term retention. |
| "Just raise the memory watermark or lower disk limit to fix it." | Hides symptoms and invites OOM/disk-full outages; fix root cause and capacity. |
| "`up == 0` guarantees RabbitMQ is dead." | Could be exporter, firewall, DNS, or scrape issue; verify across layers. |
| "Queue Ready dropping means disk frees up immediately." | WAL/segments/retention, compaction, and replicas delay disk reclamation. |

### 14.2. Self-Check Questions

**Q1.** A node reports `mem_used = 3.2 GiB` and `mem_limit = 4 GiB`. What percentage of its memory watermark is used?

> **80%**, not 80% of total machine RAM. This works well as an early warning, before a memory alarm fires.

**Q2.** Free disk is 15 GB and `disk_free_limit = 10GB`. Has the disk alarm fired yet? How might you configure an early warning?

> Because free disk is not below the limit, **no**. Headroom before the alarm is only ~5 GB; configure an early warning based on headroom, net write rate, and remediation time.

**Q3.** `fd_used = 60,000` and `fd_total = 65,536`, with no memory or disk alarms. Is the node safe?

> **Do not assume it is safe.** FDs are near exhaustion (over 90%); new client connections or file opens can fail even though both resource alarms are false.

**Q4.** Why scrape the exporter on **every RabbitMQ node** instead of a single load-balanced VIP?

> An LB may route scrapes to only one node. Resource usage and FD limits are **per node**; you need visibility into every node's alarms and scrape health.

**Q5.** `rabbitmq-diagnostics check_local_alarms` passes on node B, yet publishers connected to B are still blocked. What should you check?

> Run `rabbitmq-diagnostics alarms` or `check_alarms` across the cluster to see if **another node has an active memory/disk alarm**. Also distinguish transient flow control from resource alarms.

**Q6.** A Java publisher has not received a confirm when a disk alarm occurs. Can it assume the message was never persisted before retrying?

> **No.** The broker may have persisted/committed the message while the confirm was lost or delayed; retries must reuse a stable message ID with idempotent consumers.

**Q7.** You raised systemd `LimitNOFILE` to 200,000, yet RabbitMQ still reports a ~65,536 limit. What should you check?

> Confirm the process actually restarted with the new `nofile` limit, and check `ERL_MAX_PORTS`/Erlang port limits and kernel/container runtime caps rather than only checking the saved drop-in file.

**Q8.** Free disk bytes look healthy, yet the process fails to open files. Besides FDs, what storage resources should you check?

> Check inodes (`df -i`), I/O errors, read-only mounts/quotas, storage latency, and filesystem limits; the disk free alarm checks free bytes only.

## References

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): combining RabbitMQ, OS, and application metrics; HTTP API, CLI health checks, and collection frequency.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `rabbitmq_prometheus`, `/metrics`, `/metrics/detailed`, metric families, and monitoring overhead.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): trigger conditions, publisher blocking, and cluster-wide scope.
- [RabbitMQ — Memory Threshold and Limit](https://www.rabbitmq.com/docs/memory): relative/absolute watermarks, cgroups, runtime updates, and limits.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): disk free thresholds, data filesystems, and full-disk risks.
- [RabbitMQ — Networking / Open File Handle Limit](https://www.rabbitmq.com/docs/networking): `nofile`, `ERL_MAX_PORTS`, socket/FD limits, and exhaustion behavior.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): monitoring, memory/disk sizing, production FD limits, and resource controls.
- [RabbitMQ — Runtime Memory Usage](https://www.rabbitmq.com/docs/memory-use): understanding memory breakdown, Erlang allocators, and RAM consumers.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinguishing publisher confirms and consumer acknowledgements.
- [RabbitMQ Prometheus — Metrics Reference](https://github.com/rabbitmq/rabbitmq-server/blob/main/deps/rabbitmq_prometheus/metrics.md): Prometheus exporter metric names by family.

**Key takeaway:** Monitoring RabbitMQ resources means more than watching active alarms. Track **memory used vs. watermark, free disk vs. minimum limit, and FDs used vs. process limit**, alongside **rates of change** and impact on publishers/consumers. Memory/disk alarms are last-resort safety brakes, while FDs demand proactive alerting; dashboards, alert rules, and runbooks must connect directly to Java/Spring AMQP apps to protect data when the broker comes under pressure.
