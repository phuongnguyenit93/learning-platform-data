# Choosing CPU, Memory, Disk, and OS Limits for RabbitMQ

## Lesson Objectives

An asynchronous messaging system using RabbitMQ may look simple: Java or Spring AMQP publishes to an exchange, RabbitMQ routes via bindings/routing keys to a queue, and a consumer receives the message and sends an acknowledgement. In real deployments, however, the broker must simultaneously maintain TCP/TLS connections, Erlang processes, queue leaders, quorum replicas, write-ahead logs (WAL), message persistence, publisher confirms, consumer acknowledgements, retry/DLX, and operational metrics.

**Provisioned CPU, RAM, or GB of disk cannot be determined solely from total messages per day.** Two workloads each processing 10 million messages/day may need vastly different infrastructure if one sends steady 300 B messages with no retention while the other has 10,000 messages/second bursts, 16 KiB payloads, three-replica quorum queues, and consumers that may pause for 30 minutes.

This lesson belongs to the **Deployment** chapter of the RabbitMQ module. After this lesson, you will be able to:

1. Define input requirements: queue/connection counts, publish/ack rates, payload sizes, retention/backlog, replication, and recovery SLOs.
2. Select **CPU and load-distribution models** from benchmarks, avoiding the misconception that more CPUs/nodes always scale throughput linearly.
3. Choose **RAM and memory watermarks** to prevent OOMs and leave enough OS page cache; distinguish memory alarms from container memory limits.
4. Choose **disk capacity, IOPS, and latency**, accounting for quorum/stream replicas, disk headroom, and compaction/recovery overhead.
5. Configure **file descriptors (nofile)**, Erlang port limits, OS/container limits, and recognize network/TCP impacts.
6. Deploy on VM/systemd or Kubernetes/Operator, verify actual runtime settings via CLI/Prometheus, and tune under production-like load.

> **Version and source note:** Default thresholds and baseline guidance are cross-checked against RabbitMQ 4.4 documentation. Numbers in the **sizing scenarios** only illustrate calculation methods, not optimal configs or performance guarantees for every system. Real load must be measured using the exact queue types, persistence, TLS, confirms, acks, replica placement, and storage characteristics of production.

## 1. Start from the Workload, Not the Machine Specs

Before purchasing VMs, allocating Kubernetes resources, or selecting volumes, profile the requirements:

| Parameter | Questions to Answer | Why It Affects Sizing |
| --- | --- | --- |
| **Arrival rate** | Average, p95, peak messages/second; how long do bursts last? | CPU, network, storage, and backlog grow with actual write volume |
| **Payload** | p50/p95/p99 body size, headers, persistence? | Storage bytes, network, TLS CPU, and disk I/O vary |
| **Routing fan-out** | How many queues receive a copy of one event? | 1 event may trigger 1, 3, or 10 queue-message insertions |
| **Queue/stream type** | Classic queue, quorum queue, or stream? | Data/log/replicas and write paths have different RAM, CPU, disk needs |
| **Replica placement** | How many replicas per quorum queue/stream? | A single write may involve multiple nodes and disks |
| **Retention/backlog** | How long can consumers be down; how long must messages be kept? | Disk capacity and catch-up time, not just arrival rate |
| **Consumers** | Successful acks/s, prefetch, concurrency, p95 DB/API latency? | Determines whether queues grow or drain |
| **Connections** | Concurrent publisher/consumer/IoT clients, TLS? | FDs, TCP buffers, RAM, and scheduler/process overhead |
| **Topology** | Number of vhosts, queues, bindings, consumers, dynamic queues? | Metadata memory, process scheduling, file handles, and churn |
| **SLO** | P95 publish confirm, processing lag, RPO/RTO, and failover time? | Forces headroom for when a node/consumer dies |
| **Growth** | 6–12 month traffic growth, outbox or DLQ batch/replays? | Drives reserve capacity rather than sizing only for today's load |

Example profile:

```text
Service: orders-event-ingestion
Peak accepted to queue: 2,000 messages/s
P95 payload: 4 KiB
Destination: one quorum queue with 3 replicas
Backlog during consumer outage: up to 30 minutes
Other queues sharing the broker: yes
Cluster-wide client connections: ~1,500
Goal: keep serving if one node fails and hold enough space for replay
```

**Keep scope consistent:** exchange `publish_rate` does not always equal each queue's `ingress_rate`. If one event matches three bindings, each queue performs its own write; memory/disk must be estimated per queue and per replica, not mechanically from upstream events.

### 1.1. Define Four Separate "Budgets"

- **CPU budget:** sufficient for protocol handling, routing, TLS, queue operations, Raft consensus, timers, and metrics.
- **Memory budget:** sufficient for Erlang VM/processes, connections, queues/WAL without pushing the OS/container into OOM.
- **Storage budget:** sufficient for existing data, backlog/retention, indexes/WAL/compaction, replica recovery, and *free-space reserve*.
- **OS resource budget:** sufficient for open files/sockets, Erlang ports/processes, network bandwidth, and container/cgroup limits.

Do not use a large disk to compensate for insufficient CPU, or add RAM to hide slow-consumer bugs. Good capacity planning identifies the **true bottleneck**.

## 2. Initial Production Baselines and How to Interpret Them

RabbitMQ Production Deployment Guidelines state a **reference minimum per production node**:

- **4 CPU cores**;
- **4 GiB RAM**;
- storage with durability and performance suited to the workload;
- do not colocate RabbitMQ with databases or services generating heavy disk/network I/O.

This is a **starting point for testing**, not a claim that 4 vCPU/4 GiB handles every quorum queue/stream well. Lightweight dev/QA environments can be smaller, but a single-CPU node or heavily contended storage is unsuitable for production.

| Infrastructure | Illustrative Starting Point | Goal | What to Verify Before Production |
| --- | --- | --- | --- |
| Dev/lab | 1–2 vCPU, 1–2 GiB RAM, test disk | Learn CLI, AMQP, test mechanisms | Not representative of throughput/HA |
| Light–moderate production | **At least 4 cores, 4 GiB RAM/node** per guidelines | Sufficient baseline for testing | Watermarks, queue counts, TLS, CPU throttling |
| High-throughput quorum workload | May need 4–8+ cores, 8–16+ GiB/node | Better WAL/replication and backlog handling | Measure Raft WAL, IOPS, p95 confirm, peak backlog |
| Heavy stream throughput/retention | Size by bytes/s, retention, and disk I/O | Stable log writes/reads | SSD/NVMe, network, segment retention, replication |
| Many client connections | Size RAM/FD and TCP buffers | Avoid socket exhaustion | Peak connections/node, FD, memory/process count |

Ranges like 4–8+ and 8–16+ GiB are **scenario suggestions for testing**, not RabbitMQ performance guarantees. Always load-test with the real application and reserve capacity for node-down conditions.

## 3. Choosing CPU: Measure Actual Work Before Scaling

### 3.1. What Does RabbitMQ Use CPU For?

| Activity | Where CPU Is Typically Consumed |
| --- | --- |
| Accepting many TLS/AMQP connections | TLS handshakes, authentication, frame encode/decode, heartbeats |
| Exchange routing | Matching routing keys/bindings, fan-out to multiple queues |
| Classic queues | Queue processes, delivery, persistence/indexing |
| Quorum queues | Leader + followers, Raft coordination, log management, replication |
| Streams | Message append, compression (if enabled), retention/index, consumers |
| Consumer delivery/ack | Erlang process scheduling, in-flight messages, ack bookkeeping |
| Metrics/management | Collecting/serializing stats, especially with many queues/connections |
| Connection/channel churn | Continuously creating and cleaning up processes/handles, sockets, and metadata |

The Erlang runtime uses scheduler threads to run Erlang processes across multiple CPUs. However, **a single hot queue or queue leader can become a bottleneck**: upgrading a node from 4 to 16 vCPUs does not mean a single queue's throughput quadruples.

### 3.2. Metrics to Watch to Tell CPU Shortage Apart from Other Bottlenecks

- CPU usage **per node**, per minute and p95; in containers also check **CPU throttling**.
- Erlang scheduler utilization/run queue under heavy load.
- Publisher confirm throughput/latency; consumer delivery/ack throughput.
- Queue leader placement and number of hot queues; connection/channel counts.
- Disk IOPS, fsync latency, disk utilization, and TCP retransmits.
- Application DB/API p95 latency and consumer successful commits/s.

Example:

```text
RabbitMQ node A: CPU 95%, confirm latency rising
RabbitMQ node B: CPU 30%, node C: CPU 25%
One quorum queue leader sits on node A, while other queues have light load

=> Inspect leader placement, partitioning, and queue topology;
   adding 4 vCPUs to B and C may not relieve the bottleneck on A.
```

Conversely, if CPU is only 30% while disk fsync p99 spikes to hundreds of ms, inspect **storage latency** rather than buying more CPU first.

### 3.3. Empirical CPU Sizing

A repeatable method:

1. Provision an initial configuration at the production minimum running RabbitMQ with exact queue types/replicas.
2. Run p95 payloads, TLS, publisher confirms, manual consumer acknowledgements, and a mock/realistic DB delay.
3. Step up arrival rate in bounded increments; record CPU, throttling, confirm latency, ack rate, and disk p99 latency.
4. Identify the **sustainable** throughput before latency or alarms climb sharply.
5. Leave CPU headroom for peaks/replays/failover; run an additional test with one node unavailable.
6. Only add vCPUs/nodes after identifying whether the bottleneck is the Erlang scheduler, a single queue leader, storage, network, or backend DB.

**Avoid excessive CPU overcommit on VMs and overly tight CPU limits on Kubernetes.** Cgroup throttling can inflate tail latency, delaying publisher confirms even when host CPU has spare capacity.

### 3.4. Adding Nodes Does Not Replace Queue Design

When scaling from three nodes to five nodes:

- Connections can spread across more nodes.
- Queue leaders/replicas gain more placement targets; workloads with many queues may gain throughput.
- **A single queue** does not magically split into five independent queues.
- Cluster metadata and replication add overhead; more nodes do not guarantee linear performance gains.

If one hot queue is the limit, consider sharding by tenant/business-key hash or using a stream/super stream while preserving per-key ordering if required by the business.

## 4. Choosing RAM: The Watermark Is Not a Hard Memory Limit

### 4.1. Memory Alarm Mechanism

By default RabbitMQ uses:

```ini
# RabbitMQ 4.x default: roughly 60% of node RAM visible to the runtime
vm_memory_high_watermark.relative = 0.6
```

When RabbitMQ's footprint crosses the threshold, a memory alarm triggers and **publishing connections can be blocked cluster-wide**. Once memory drops below the safe threshold, the broker clears the alarm. This threshold is **not a hard cap**: the Erlang VM can still allocate more RAM; if physical RAM/cgroup limits are exhausted, the OS may terminate the process.

Do not read "the node has 8 GiB" as "RabbitMQ can use all 8 GiB":

```text
VM/node RAM           : 8 GiB
RabbitMQ watermark    : 0.6 × 8 = 4.8 GiB
Reserved for OS/cache : ~3.2 GiB in a simple model

Memory alarm triggers at ~4.8 GiB RabbitMQ footprint;
it does not wait until the VM hits all 8 GiB before protecting itself.
```

Docs recommend `vm_memory_high_watermark.relative = 0.4–0.7` for production VMs and warn to be cautious above `0.7` because RAM is needed for OS/filesystem cache. **Do not raise/lower the threshold merely to silence alarms**; examine backlog pressure, connections, binaries, quorum WAL, and actual available memory.

### 4.2. Containers/Kubernetes: Prefer an Absolute Watermark

Inside containers, RabbitMQ may not always detect the exact cgroup memory limit. Therefore, it is usually better to set an **absolute memory watermark**, or use the RabbitMQ Cluster Operator so it configures an appropriate value:

```ini
# Example pod/VM with 8 GiB RAM dedicated to RabbitMQ.
# This is a sizing example, not an automatically safe value.
vm_memory_high_watermark.absolute = 4Gi
```

Considerations when setting `4Gi`:

- Headroom for the Erlang allocator, kernel/socket buffers, and OS filesystem page cache.
- Cgroup limits and container `OOMKilled`; page cache can also count toward container memory usage.
- Quorum/stream WAL/segments and load spikes during catch-up.
- The runtime can consume **more** than the watermark because it is a flow-control mechanism, not an OS cap.
- If using the Operator, inspect what it generates before overriding; avoid two conflicting config sources.

Example of what **not** to do:

```ini
# Pod memory limit is only 4Gi yet watermark is also 4Gi.
# RabbitMQ may OOM before/after the alarm can take effect.
vm_memory_high_watermark.absolute = 4Gi
```

If a pod is capped at 4Gi, choose a lower watermark **with measured headroom** instead of setting it equal to the hard limit.

### 4.3. What Consumes RAM

| Component | Why It Uses Memory |
| --- | --- |
| Erlang VM and process heaps | Queue processes, consumers, timers, internal state |
| Connections/channels | TCP buffers, protocol state, heartbeats, security/TLS |
| Message binaries and in-flight deliveries | Payloads, unacked messages, consumer prefetch |
| Queue metadata/topology | Queues, exchanges, bindings, policies, tracking state |
| Quorum queue Raft/WAL | Log entries buffered/flushed to disk, replication state |
| Streams | Buffers, index/cache, delivery state, and OS page cache |
| Metrics/management | Stats across large object counts, charts, and endpoint responses |

Do not treat `messages_ready × average_body_bytes` as exact broker RAM. Many durable messages live on disk, yet memory still grows due to metadata, queue/consumer state, and log buffers.

### 4.4. Specific Note on Quorum Queue WAL

Quorum queues write through a Raft log/WAL. Parameters such as:

```ini
# Adjust only after benchmarking and for your exact RabbitMQ version.
# Example lowering WAL threshold, not a default production tuning:
# raft.wal_max_size_bytes = 64000000
```

can affect both memory and disk/flush frequency. RabbitMQ 4.4 docs emphasize **provisioning at least roughly three times the effective WAL size limit for node memory**, and more for high throughput (four times is a reference test point). This does **not** mean each individual queue gets that much RAM or that you pick a WAL size and multiply by queue count.

In production, inspect `memory_breakdown`, WAL metrics, allocator/RSS, and performance before changing defaults. Do not blindly shrink the WAL limit as a fix for every memory alarm.

## 5. Choosing Disk: Capacity and I/O Performance Are Two Separate Problems

### 5.1. Never Use Ephemeral Storage for Critical Data

Quorum queues and streams rely on persistent data. A node losing its volume on restart may have to resync the entire replica; in the worst case it can lose the ability to restore quorum or overload the network/leader.

**Design rules:**

- Use **persistent volumes** with reliable fsync and durability semantics.
- Prefer **SSD/NVMe** with consistent latency, especially for quorum queues/streams.
- Each RabbitMQ node gets its **own data directory**; **never share** the same Mnesia/quorum/stream directory across multiple nodes, even on a POSIX-compliant shared filesystem.
- Avoid placing RabbitMQ data directories on distributed filesystems/NFS with unsuitable fsync/latency semantics unless verified for that specific backend.
- Manage mounts/PVCs alongside stable node identities and follow node/cluster recovery runbooks; do not treat a stateful RabbitMQ broker like an arbitrary ephemeral pod.
- Maintain a separate snapshot/backup strategy; a volume snapshot alone does not replace high availability or restore-tested backups.

### 5.2. Determine Maximum Backlog

Suppose a queue receives steadily:

```text
λ = 2,000 messages/s
Consumer down = 30 minutes = 1,800 seconds
B0 = 0, RabbitMQ still accepts publishes

Backlog = λ × duration
        = 2,000 × 1,800
        = 3,600,000 messages
```

With a p95 payload of **4 KiB** (4,096 bytes), logical payload in one queue:

```text
3,600,000 × 4,096
    = 14,745,600,000 bytes
    ≈ 13.73 GiB logical payload
```

This is only **message body bytes**, excluding headers, indexes, Raft WAL, segment files, compaction/reclamation, DLQ/retry queues, publisher outstanding buffers, or OS/filesystem overhead. For a three-replica quorum queue, each replica maintains its own data/log; **total replicated payload across three nodes** is roughly:

```text
3 × 13.73 GiB = 41.19 GiB (minimum logical replicated payload, approx.)

Assuming 1 replica per node:
    ~13.73 GiB payload / node
    + other queue data, WAL, metadata, compaction
    + free disk reserve / node
```

**Do not give each node exactly 13.73 GiB of disk**: that figure is raw payload only. Adequate capacity must include **existing data**, recovery operations, retention/delayed retry/DLX, and **headroom**.

### 5.3. Use Measured Disk Overhead

A useful planning formula **per node**:

```text
required_usable_disk(node)
   >= base_used(node)
      + Σ [peak_backlog_messages(queue_on_node)
           × measured_effective_bytes_per_message_per_replica]
      + stream_retention_bytes_on_node
      + recovery_compaction_temp_headroom
      + operating_free_space_reserve
```

Suppose testing shows a 4 KiB body consumes **5.5 KiB effective disk/replica** during backlog; this 5.5 KiB figure is a **test assumption**:

```text
3,600,000 × 5,632 bytes
    = 20,275,200,000 bytes ≈ 18.88 GiB / replica

If one node holds 1 replica of this queue:
    18.88 GiB projected data growth
    + already used storage
    + overhead of other queues
    + space for compaction/recovery
    + disk_free_limit and operational buffer
```

For multi-queue topologies, calculate from **actual replica placement**; do not take total cluster disk and divide by three when queue leaders/replicas or streams are unevenly distributed.

### 5.4. Disk Free Watermark: Enough Room for the Broker to Brake

RabbitMQ default:

```ini
disk_free_limit.absolute = 50MB
```

**50MB works for tutorials/dev**, but is generally unsafe for production. When a node's free disk drops below the limit, RabbitMQ triggers a **disk alarm and blocks publishers**; during transition or while buffered writes flush, disk can still run out completely before the alarm halts all writes.

RabbitMQ Production Deployment Guidelines suggest a **minimum disk free watermark at least on par with the memory high watermark**. For example, if a node's memory watermark is 4GiB, a disk free limit of **4GiB or higher** is a minimum baseline to evaluate; systems with large backlogs may need more.

```ini
# Example with sufficiently large volume/queue sizing
disk_free_limit.absolute = 8GB
```

**Distinction:** `disk_free_limit.absolute = 8GB` does **not** cap total queue size at 8GB; the broker wants **at least 8GB free** on the data dir filesystem. If 9GB remains free while disk is filling at 2GB/minute, operations needs an alert well before free space drops below 8GB.

### 5.5. Enough Disk Space Still Fails if the Disk Is Slow

Quorum queues persist data to disk and streams are also very disk-I/O-heavy. Two SSDs both labeled "1 TB" can differ wildly in:

- Random write IOPS.
- Fsync latency p95/p99.
- Sequential throughput.
- Burst credits/IOPS caps and noisy-neighbor effects.
- Latency during volume snapshots/replication or compaction.

Metrics to measure:

- Node disk read/write bytes/s, IOPS.
- Fsync/write latency p95/p99, disk queue depth, utilization/iowait.
- RabbitMQ publisher confirm latency (tied to persistence/replication).
- Quorum leader/follower lag, WAL/segments, compaction.
- Free disk bytes compared to `disk_free_limit` and backlog growth rate.

**Never try to fix insufficient IOPS simply by adding disk GB.** On cloud block storage, capacity and provisioned IOPS/throughput are often independent parameters.

## 6. CPU, RAM, and Disk Must Be Sized Together with Replication and Network

A three-replica quorum queue can write to three disks and exchange data across nodes. Adding disk to node A will not fix node B having a weak network or node C running out of free disk.

```mermaid
flowchart LR
    P["Java / Spring publisher"] -->|"AMQPS + confirms"| A["Node A / quorum leader"]
    A -->|"Raft replication"| B["Node B / follower"]
    A -->|"Raft replication"| C["Node C / follower"]
    A --- DA["Disk A"]
    B --- DB["Disk B"]
    C --- DC["Disk C"]
    A -.->|"publisher confirm when quorum condition is met"| P
```

For networking, the RabbitMQ production guide uses a rough formula for minimum throughput:

```text
minimum_link_bits_per_second ≈ MR × MS × 1.10 × 8

MR: p95 messages/s
MS: p95 message size, bytes
1.10: protocol metadata overhead allowance
```

For example, 2,000 messages/s × 4,096 bytes × 1.1 × 8 ≈ **72.1 Mbit/s** for **one data stream** as a rough estimate. It does not fully include fan-out, inter-node quorum replication, management traffic, client consumes, actual TLS overhead, or bursts/sync. Do not treat 72 Mbit/s as a guaranteed network minimum for an entire three-node cluster.

### 6.1. Failover Increases Load on Surviving Nodes

If a three-node cluster is sized close to 100% CPU/IOPS/connection capacity when all three run, losing one node pushes client load and queue responsibilities onto two nodes. Guaranteeing a quorum queue has two live replicas **does not mean** the two remaining nodes have enough capacity to meet throughput/SLOs.

Test this explicitly:

- Shut down one node via planned maintenance/`drain` per the runbook.
- Observe publisher confirm p95/p99, consumer throughput, disk IOPS, and memory headroom.
- Allow a backlog to accumulate during the interruption, then measure catch-up time.
- Verify replica recovery when the node returns: resynchronization adds fresh disk/network load.
- Do not roll the next node before cluster replicas and resources have stabilized.

## 7. OS Limits: File Descriptors, Sockets, and Erlang Ports

### 7.1. FDs Include Both TCP Sockets and Files

On Linux, the RabbitMQ process consumes file descriptors for:

- TCP sockets for publishers, consumers, cluster peers, and listeners.
- Log/data/queue store files, segments/WAL.
- Pipes and other I/O handles.

If FDs near exhaustion, new clients may fail to connect, file opens slow down, or errors like `EMFILE: too many open files` appear. RabbitMQ **has no FD resource alarm equivalent to memory/disk alarms**, so proactive monitoring is required.

RabbitMQ documentation recommends a production minimum of **around 50K open file handles**, and Linux installation guides commonly use **65,536** as a starting point. Systems with many clients/queues require higher values based on calculation and measurement.

### 7.2. Rough Formula for `nofile`

The production guide suggests:

```text
recommended_open_file_handles
    ≈ 2 × p95_concurrent_connections_per_node
      + number_of_queues_on_node
```

This is an **initial estimate**, not a hard ceiling. Beyond queue count, logs, stream segments, and storage files also consume handles; add operational reserve and test under load.

Example:

```text
p95 connections/node = 10,000
Queue resources/node = 2,000

Ballpark nofile ≈ 2 × 10,000 + 2,000 = 22,000
Choose e.g. 65,536 FDs for deployment headroom,
then measure fd_used / fd_total at peak and after failover.
```

If a cluster has 60,000 client connections evenly split across three nodes, each node sees 20,000 connections **when all three are up**; if one node fails, LBs/clients may push 30,000 or more onto each surviving node. FD sizing must account for **post-failover peak** rather than normal averages.

### 7.3. Per-Process Limit and Runtime Port Limit

There are at least two layers:

| Layer | Config / Source | How to Inspect |
| --- | --- | --- |
| Linux process limit | systemd `LimitNOFILE`, container runtime ulimit | `/proc/<beam-pid>/limits` |
| Erlang runtime port limit | `ERL_MAX_PORTS` | `rabbitmqctl eval 'erlang:system_info(port_limit).'` |
| Kernel-wide handles | `fs.file-max`, process/file usage | `sysctl fs.file-max`, OS metrics |

The RabbitMQ Networking Guide notes `ERL_MAX_PORTS` typically defaults to around **65,536**. If setting `nofile` substantially higher, adjust `ERL_MAX_PORTS` accordingly; raising ulimit alone while leaving the runtime port limit low may prevent reaching the desired connection count.

Measure against the **PID of the running RabbitMQ process**, not an administrator terminal's `ulimit -n` as proof the server picked up the new limit.

### 7.4. Example systemd Drop-In

On a Linux VM using systemd, an example:

```ini
# /etc/systemd/system/rabbitmq-server.service.d/limits.conf
[Service]
LimitNOFILE=65536
```

Once deployed in a controlled manner, apply:

```bash
sudo systemctl daemon-reload

# Restart only during a maintenance window, verifying HA/quorum first.
sudo systemctl restart rabbitmq-server

# Verify service status and effective limits
sudo systemctl status rabbitmq-server
rabbitmq-diagnostics status
rabbitmqctl eval 'erlang:system_info(port_limit).'
```

If limits > 65,536 are needed, `ERL_MAX_PORTS` may need to be set via the service's environment config before restarting. Do not bump limits into the hundreds of thousands without checking RAM, client connection churn, CPU, and real resource usage.

### 7.5. Checking Limits on Linux

```bash
# View FDs, memory, disk, Erlang runtime reported by the server
rabbitmq-diagnostics status

# Obtain Erlang VM PID from diagnostic status or service manager,
# replacing <BEAM_PID> with the actual PID:
cat /proc/<BEAM_PID>/limits

# Check kernel-wide maximum file handles
sysctl fs.file-max

# On systemd host: configured limit of the service
systemctl show rabbitmq-server -p LimitNOFILE
```

Note: in Kubernetes, PID namespaces and `/proc` access differ from VMs. Run commands inside the appropriate container or authorized admin context; do not assume changing host configs affects the running containerized process.

### 7.6. Other Relevant Operating System Limits

| Limit / Factor | When to Pay Attention | Practice |
| --- | --- | --- |
| TCP listen backlog | Many clients reconnecting simultaneously | Check kernel `net.core.somaxconn` and actual listener backlog |
| TCP buffers | Tens of thousands of connections or large payloads | Track memory per connection; size buffers with testing |
| Ephemeral ports / TIME_WAIT | Apps creating a connection per message or high proxy churn | Prefer connection reuse; do not hastily tweak kernel timeouts |
| Process/thread scheduling | Excessive channels/processes/queues, CPU throttling | Measure Erlang scheduler/run queue and resource footprint |
| Filesystem inodes/quotas | Free bytes remain yet file creation fails | Check `df -i`, mount quotas, read-only/errors |
| Page cache and swap | RAM near cgroup limit/host pressure | Leave RAM for OS/cache; monitor swap/OOM events |
| DNS and file/network firewalls | Cluster/CLI cannot find peers, failover stalls | Stable node names, bidirectional DNS, and proper distribution ports |
| Clock synchronization | Skewed metrics, tracing, and audit timestamps | Use NTP/time sync and measure time drift |

**Do not copy a random `sysctl` block from the Internet** into production. Kernel parameters for TCP queues, limits, and memory must be evaluated against the Linux/kernel version, container runtime, and network topology, then load-tested.

## 8. Production Configuration Example on a Linux VM

Assume each node has:

- Dedicated VM: **4 vCPU, 8 GiB RAM**;
- Durable NVMe/SSD volume, **200 GiB** for RabbitMQ data;
- Three-node cluster, critical queues using three-replica quorum queues;
- Stable private network, TLS for publishers/consumers, and restricted access.

This is an **illustrative exercise**, not a default optimal configuration.

### 8.1. `rabbitmq.conf`: Protecting Resources

```ini
# Example on an 8 GiB VM. Leave headroom for OS/page cache.
vm_memory_high_watermark.absolute = 4Gi

# Chosen from projected backlog and reaction time.
disk_free_limit.absolute = 8GB

# All other settings such as TLS listeners, users/vhosts,
# queue policies, and cluster settings must be managed separately.
```

`vm_memory_high_watermark.absolute` is the threshold where RabbitMQ begins blocking publishers; it is not an OS cap. `disk_free_limit.absolute` is the **minimum free bytes**, not a queue quota.

### 8.2. FDs/Processes and Data Directory

- Set `LimitNOFILE=65536` on the service.
- Ensure `ERL_MAX_PORTS` is sufficient if exceeding the default.
- Mount the persistent volume at the **actual RabbitMQ data directory**. Do not measure the root filesystem by mistake.
- Each node gets its own data directory and exact node name; never clone a live data directory to another node.
- Monitor logs, disk, and memory on every node; avoid colocating an IOPS-heavy DB with RabbitMQ.

### 8.3. Read Back After Startup

```bash
rabbitmq-diagnostics status
rabbitmq-diagnostics memory_breakdown
rabbitmq-diagnostics alarms
rabbitmq-diagnostics listeners

rabbitmqctl eval 'erlang:system_info(port_limit).'

# Inspect the actual data directory reported by status;
# default path on many Linux installations:
df -h /var/lib/rabbitmq
df -i /var/lib/rabbitmq
```

If `status` reports a different memory limit or disk free limit than expected, investigate **which config is effective** before admitting the node to a production cluster. Reading lines in `rabbitmq.conf` is not proof the runtime applied them.

## 9. Kubernetes Example: Resource Requests/Limits and PVCs

Kubernetes introduces cgroups, CPU throttling, PVCs, StorageClasses, network policies, pod eviction, and node scheduling. RabbitMQ recommends the **RabbitMQ Cluster Operator** to manage clusters/pods because the Operator understands stateful broker requirements and can automatically compute memory thresholds from resources.

### 9.1. Meaning of Requests and Limits

| Kubernetes Setting | Meaning | Risk If Misconfigured |
| --- | --- | --- |
| `resources.requests.cpu` | CPU scheduler uses to place the pod | Too low causes over-colocation and CPU contention |
| `resources.limits.cpu` | CPU can be throttled when quota is hit | Too low spikes confirm latency and tail latency |
| `resources.requests.memory` | Memory scheduler reserves for the pod | Too low packs nodes too densely, creating pressure |
| `resources.limits.memory` | Cgroup hard memory limit | Exceeding limit causes `OOMKilled`, even if watermark is lower |
| PVC size | Requested volume capacity | Does not guarantee IOPS/throughput or latency |
| StorageClass | Storage backend, fsync/latency, reclaim policy | Choosing a slow class drags out quorum confirms |

Example **Kubernetes fragment** describing resource desires **for one RabbitMQ container**, not a complete `RabbitmqCluster` manifest:

```yaml
# Fragment inside pod spec/container spec, DO NOT deploy directly.
containers:
  - name: rabbitmq
    resources:
      requests:
        cpu: "4"
        memory: "8Gi"
      limits:
        cpu: "4"
        memory: "8Gi"
```

When using the Operator, configure resources through the **API fields of your Operator version** rather than pasting this fragment into the wrong place in a custom resource. The Operator may auto-generate `vm_memory_high_watermark.absolute` from the memory limit; **do not override based on assumptions** without checking the effective config.

### 9.2. PVCs and Scheduling

- Each pod/node needs its **own PVC** with fast enough storage and appropriate durability; never share a data dir.
- Prefer spreading replicas across multiple worker nodes/availability zones when infrastructure allows and cross-zone latency meets cluster requirements.
- Do not arbitrarily use ephemeral storage for Mnesia/quorum/stream data.
- Check `volumeBindingMode`, storage topology/zone, and pod rescheduling compatibility with the PVC.
- Use a `PodDisruptionBudget` and quorum-aware rolling updates; do not evict two of three nodes simultaneously when a quorum queue has three replicas.
- Maintain stable node identities via StatefulSet/headless Service; avoid changing hostnames and breaking continuity with existing data.

### 9.3. CPU Throttling, OOMKilled, and Disk Pressure

When applications observe rising publisher confirm p99 latency:

1. Check `container_cpu_cfs_throttled_seconds_total` or the equivalent Kubernetes/runtime metric.
2. Check CPU usage vs. limits/requests, scheduler run queue, and node oversubscription.
3. Check `container_memory_working_set_bytes`, memory limit, and `OOMKilled` reasons.
4. Check PVC free space/latency/IOPS, kubelet disk pressure, and RabbitMQ alarms.
5. Separate network/DB dependencies from broker bottlenecks.

**`OOMKilled` can happen before the memory alarm rescues the system** if the watermark sits too close to the hard limit or memory spikes suddenly. Configure readiness/liveness probes carefully; avoid setups where memory/disk alarms trigger continuous restarts of a resource-starved stateful node.

## 10. Monitoring Resource Usage and Risks Before Alarms Trigger

### 10.1. Node-Level RabbitMQ Metrics

| Metric | Source | Purpose |
| --- | --- | --- |
| `mem_used`, `mem_limit`, `mem_alarm` | Management API `/api/nodes` | RAM vs. watermark and alarm state |
| `disk_free`, `disk_free_limit`, `disk_free_alarm` | Management API | Free disk vs. low-watermark |
| `fd_used`, `fd_total` | Management API | FD ratio and headroom |
| `rabbitmq_process_resident_memory_bytes` | Prometheus `/metrics` | Per-node resident memory |
| `rabbitmq_resident_memory_limit_bytes` | Prometheus | Memory watermark in bytes |
| `rabbitmq_disk_space_available_bytes` | Prometheus | Actual free disk space |
| `rabbitmq_disk_space_available_limit_bytes` | Prometheus | Disk free watermark |
| `rabbitmq_process_open_fds` | Prometheus | Open FDs in use |
| `rabbitmq_process_max_fds` | Prometheus | Node FD limit |
| `rabbitmq_alarms_memory_used_watermark` | Prometheus | Memory alarm (0/1) |
| `rabbitmq_alarms_free_disk_space_watermark` | Prometheus | Disk alarm (0/1) |

Metric names follow the RabbitMQ Prometheus exporter 4.x. Verify `/metrics` on your actual version before writing alert rules; dashboards break if scrape endpoints/detailed families differ while old metric names are referenced.

### 10.2. Alerts Should Fire Before the Danger Point

Example operational formulas:

```text
memory_headroom_bytes = memory_watermark_bytes - memory_used_bytes

disk_headroom_bytes   = disk_free_bytes - disk_free_limit_bytes

fd_headroom_count     = fd_total - fd_used
fd_usage_ratio        = fd_used / fd_total
```

If 20 GiB of disk remains free, the disk limit is 8 GiB, and disk is filling at 2 GiB/minute:

```text
headroom = 20 - 8 = 12 GiB
time_to_disk_alarm ≈ 12 / 2 = 6 minutes
```

Even with **20 GiB free**, at the current write rate an incident is minutes away! Alerts must factor in **rate of change**, not just raw free GB.

### 10.3. Essential Dashboard Panels

```text
Dashboard / node
 ├─ CPU usage + throttling + Erlang scheduler pressure
 ├─ RabbitMQ RSS / memory watermark / cgroup memory / OOM
 ├─ Disk free / disk limit / fill rate / fsync latency / IOPS
 ├─ Open FDs / FD limit / socket count / connection churn
 ├─ Queue ready + unacked + bytes, publish & ack rates
 ├─ Publisher confirm p95/p99, blocked state, nack/timeout
 ├─ Quorum/stream replica status, WAL/leader and recovery
 ├─ Network throughput, retransmits and inter-node RTT
 └─ Scrape availability, cluster partitions and pod/service status
```

Every metric needs a **per-node view**, because node A hitting its disk limit can block publishes cluster-wide even if cluster average disk usage looks fine. Base alerts on per-node `max`/`min` as appropriate rather than cluster averages that hide hotspots.

## 11. Identifying Bottlenecks from Real Symptoms

| Symptom | Primary Suspect | Measure Before Adding Resources |
| --- | --- | --- |
| CPU near 100%, disk latency still low | CPU-bound routing/queue/TLS/metadata | Per-node CPU, scheduler, leaders, channel/connection churn |
| Low CPU yet very high confirm p99 | Disk fsync/IOPS, replication network, quorum leader | Disk latency, queue member health, RTT |
| RSS near watermark, publishers blocked | Memory pressure, connections/queues, WAL | `memory_breakdown`, cgroup, page cache, backlog |
| Low disk free, disk alarm | Backlog/retention, queue replicas, logs | Data directory mount, queue/stream bytes, reclaim/compaction |
| FDs near limit, new connections failing | High connection count or churn/file handles | `fd_used/fd_total`, OS `nofile`, Erlang port limit |
| Low CPU/IO/disk yet ack/s flat | DB/API bottleneck, consumer concurrency/prefetch | DB p95 latency, successful acks, retry rate |
| After 1-node failover, remaining two choke | Sized without failover headroom | Rebalanced connections/queue leaders, quorum health |
| High network throughput, rising retries | Payload/replication/reconnects, packet loss | Bytes/s per node, RTT, retransmits, QoS/MTU |
| Queue count rising with request IDs | Per-request/tenant queue creation churn | Queue creation rate, metadata usage, owner/lifecycle |

**Rule:** do not add RAM for high CPU, do not add CPU for slow disks, and do not add disk capacity alone when IOPS is the bottleneck. Form a hypothesis, measure the right layer, and test changes under control.

## 12. Complete Sizing Scenario: Three-Node Order System

### 12.1. Assumed Inputs

```text
Cluster: 3 nodes, 3-replica quorum queue
Arrival peak: 2,000 messages/s to orders.created.q
Payload p95: 4 KiB (4,096 bytes)
Consumer outage tolerance: 30 minutes
Cluster-wide connections: 1,500 normal, 2,400 post-failover/burst
Topology: several other queues omitted from this calculation
SLO: stable publisher confirms during 1-node maintenance
```

### 12.2. Backlog and Disk Calculation

```text
Outage seconds = 1,800
Backlog messages = 2,000 × 1,800 = 3,600,000

Payload/replica = 3,600,000 × 4,096
                = 14,745,600,000 bytes ≈ 13.73 GiB

With 3 replicas:
    total logical payload across replicas ≈ 41.19 GiB
    each node stores 1 replica ≈ 13.73 GiB payload
```

Then add:

- Quorum WAL/index/segment/compaction based on **measured bytes/message**.
- Other queues/streams with replicas on that node.
- Retained backlog during consumer recovery, DLQ/retries, spikes/replays.
- Existing RabbitMQ base filesystem/data usage.
- `disk_free_limit` and pre-alarm headroom.
- Volume resize/migration time, snapshots/logs, and single-disk failure tolerance.

For instance, picking **200 GiB durable SSD/PVC per node** is a **candidate to benchmark** for this scenario, not proven sufficient solely from 3.6 million messages in one queue. Systems with many queues/streams may require multiples of that.

### 12.3. Proposed CPU/RAM/FD **for Testing**

| Component | Proposed Production-Like Lab/Staging Value | Why Further Measurement Is Needed |
| --- | --- | --- |
| CPU | Start at 4 vCPU/node, raise if benchmark requires | Quorum leader placement, TLS, queue routing, replication |
| RAM | 8 GiB/node | Quorum WAL, Erlang runtime, TCP buffers, OS page cache |
| Memory watermark | 4 GiB absolute/node | Measure RSS/cgroup to avoid OOM |
| Disk | 200 GiB durable SSD/NVMe/node | Backlog + replica + free headroom + other streams/queues |
| Disk free limit | 8GB/node | Faster disk fill rates may require a larger reserve |
| FD | 65,536/node starting point | Test connections after failover, queue/file counts |
| Network | Private link with high throughput/low latency | Raft replication, client delivery, failover catch-up |
| Queue replicas | 3 per chosen HA requirement | Must be spread across nodes; 2/3 majority for safe writes |

This table is **not an approved bill of materials**. Only after running the workload with real messages/s, bytes/s, ack delays, publisher confirms, consumer failures, disk latency, and real RAM/FD metrics can production sizing be finalized.

### 12.4. Estimating Backlog Drain Capacity

After a 30-minute outage, `3,600,000` messages sit queued. When the system recovers, producers continue sending `2,000/s`:

```text
If consumers process 4,000 successful acks/s:
    net drain = 4,000 - 2,000 = 2,000/s
    clear time = 3,600,000 / 2,000 = 1,800 s = 30 minutes

If backlog must clear within 15 minutes (900 s):
    μ_required = λ_new + backlog / target_seconds
               = 2,000 + 3,600,000 / 900
               = 6,000 successful acks/s
```

Achieving that may require scaling consumers, DB, network/queue topology, **and** the broker; larger disks only **hold the backlog**, they do not drain it faster.

## 13. Load Testing and Validating Configuration Before Go-Live

### 13.1. Use Production-Equivalent Workloads

A raw RabbitMQ PerfTest only reflects what the tool is configured to simulate. When the real product uses quorum queues, persistence, publisher confirms, manual acks, and Java/Spring processing:

- Benchmarks must enable the exact queue types and replication.
- Payloads must follow real size distributions; test p95/p99, not just 100-byte messages.
- Publisher confirms and outstanding in-flight counts must match.
- Consumers must use manual acks and realistic processing work; DB/API latency must be measured separately.
- TLS, DNS, network paths, and LBs should mirror production.
- Data volumes should already contain queue backlog/compaction; do not test only on empty queues.
- Test steady load, peak bursts, consumer outages, node loss, and catch-up.

### 13.2. Step-by-Step Measurement Procedure

1. **Baseline:** CPU/RAM/disk/FD/IOPS with zero traffic; log configs and versions.
2. **Steady state:** drive average load; record p50/p95/p99 publish confirm and ack throughput.
3. **Peak:** step up arrival rate without crossing disk limits; record sustainable throughput and where latency bends.
4. **Backlog:** pause consumers in staging (keep broker running), measure disk growth and RAM; compare against formulas.
5. **Recovery:** resume consumers, measure `μ_success`, backlog clear time, and replica compaction.
6. **Failover:** cleanly stop/drain one node, measure CPU/disk/FD on the surviving two nodes.
7. **Reconnect storm:** simulate realistic client reconnects without creating tens of thousands of uncontrolled connections.
8. **Acceptance:** compare against SLOs and minimum headroom, save results; scale only if a clear bottleneck exists.

### 13.3. Sample Acceptance Criteria

| Criterion | Example Condition to Prove via Testing |
| --- | --- |
| Publishing | Zero message loss beyond accepted semantics; confirm/nack/timeout outcomes clear |
| Consumer processing | Target acks/s achieved; idempotency and retry/DLX working |
| CPU | No sustained throttling or dangerous saturation at peak |
| RAM | Memory remains below watermark with headroom; zero `OOMKilled` |
| Disk | Free space > disk limit with buffer matching incident response time |
| I/O | Fsync latency does not breach publisher confirm SLO |
| FD | Spare FDs/ports remain even after failover/reconnect |
| Replication | Quorum keeps majority; replica recovery causes no cascading resource alarms |
| Observability | Every node scraped; alerts route to proper owners/runbooks |
| Recovery | `T_clear` and end-to-end event lag meet targets |

## 14. Post-Deployment Resource Incident Runbooks

### 14.1. High CPU and Slow Publisher Confirms

1. Check per-node CPU, cgroup throttling/VM steal time, and RabbitMQ scheduler run queue.
2. Check queue leader placement, TLS connection churn, and fan-out.
3. Compare disk fsync latency/network RTT against application DB latency.
4. If CPU is genuinely the limit, add cores or spread workload/queue leaders; if one queue is hot, consider sharding.
5. Keep publisher confirms enabled—never disable them to boost benchmark numbers at the expense of durability guarantees.

### 14.2. Memory Alarm or OOMKilled

1. Inspect `rabbitmq-diagnostics alarms`, memory breakdown, and current watermark.
2. Check node/pod memory limits and cgroup/OOM events, connection counts, and queue memory/WAL.
3. Throttle publishers safely; increase consumer processing if downstream has headroom.
4. Add RAM or tune the watermark **after measuring**; never set the watermark equal to the hard memory limit.
5. Recover pending publisher confirms/outbox once alarms clear, avoiding a sudden replay flood.

### 14.3. Disk Alarm or High I/O Latency

1. Identify the **exact data dir filesystem** and disk headroom.
2. Inspect queue/stream backlog, WAL segments, retention, and compaction; measure IOPS/fsync.
3. Expand SSD/PVC or add provisioned IOPS as needed; separate lack of space from lack of performance.
4. Never manually delete RabbitMQ data/WAL/segment files to free space.
5. Once storage recovers, monitor delayed messages, DLQ, publisher confirms, and quorum health.

### 14.4. FD Exhaustion / Connection Failures

1. Check `fd_used`/`fd_total`, process `nofile`, and `ERL_MAX_PORTS`.
2. Compare open connections against connection churn, client sources, and queue files.
3. Fix applications creating connections/channels per message; use proper pooling/caching.
4. If raising `nofile`/runtime port limit is needed, perform a quorum-checked rolling restart.
5. Verify the effective limit on the new PID and FD ratio after peak/failover.

## 15. Deployment Checklist and Self-Check Questions

### 15.1. Pre-Production Checklist

- [ ] Workload profile documented: messages/s, p95 payload, fan-out, queue types, replicas, retention/outage.
- [ ] CPU chosen via benchmarking, not daily message totals alone.
- [ ] Production nodes start from the 4-core/4-GiB guideline and scale with workload.
- [ ] RAM sized for RabbitMQ **and** OS/page cache with suitable memory watermark; containers prefer absolute.
- [ ] Quorum/stream WAL and data directories live on durable SSD/NVMe with no shared dirs between nodes.
- [ ] Disk sizing includes backlog, replica placement, overhead/compaction, and free-disk reserve.
- [ ] Production `disk_free_limit` chosen well above the 50MB tutorial default.
- [ ] OS `nofile`, Erlang `ERL_MAX_PORTS`, sockets/FDs sized for peak and failover; verified on live PID.
- [ ] Kubernetes resources, operator-generated configs, PVCs, and pod scheduling do not conflict.
- [ ] CPU throttling, RAM/cgroup OOMs, IOPS, fsync, FDs, and RabbitMQ alarms monitored per node.
- [ ] Publisher confirms, manual consumer acknowledgements, retry/DLX, and idempotency load-tested.
- [ ] Single-node loss, consumer outage, backlog catch-up, and replica recovery tested without tripping alarms.
- [ ] Operational access, secrets/TLS, runbooks, backup/restore plan, and alert ownership in place.

### 15.2. Review Questions

**Q1.** RabbitMQ production requires at least 4 cores and 4 GiB RAM/node. Can we conclude that suffices for 20,000 quorum messages/s?

> **No.** That is a baseline reference minimum in the production guide; queue type, payload, replicas, confirms, and disk latency determine real capacity.

**Q2.** A container has a 4Gi memory limit; is setting `vm_memory_high_watermark.absolute=4Gi` safe?

> **Not recommended.** The watermark is not a hard cap; you need OS/cgroup/allocator headroom and must measure before choosing a lower value.

**Q3.** Three-node cluster, three-replica quorum queue, and 10 GiB payload backlog. Is 10 GiB total disk enough for the whole cluster?

> **No.** Each replica stores its own data; total replicated payload is ~30 GiB before overhead. Provision capacity per node including free-disk reserve.

**Q4.** Disk is 500 GiB, yet fsync p99 is high and publisher confirms are slow. Should we prioritize upgrading to 1 TB?

> Not necessarily. Measure **IOPS/latency**; you may need a faster storage class/provisioned IOPS/NVMe rather than more GB.

**Q5.** `fd_used=50,000`, `fd_total=65,536`; memory/disk alarms are both false. Can FDs be ignored?

> **No.** FDs are over 75% utilized; set proactive alerts and check connection/file-handle counts plus peak reconnect/failover demand.

**Q6.** `LimitNOFILE=200000` was set, yet RabbitMQ accepts fewer connections than expected. What should be checked?

> Whether the process restarted with the new limit, whether `ERL_MAX_PORTS` is high enough, RAM per connection, and kernel/container limits. Never rely on shell `ulimit`.

**Q7.** Queue leader on node A is at 95% CPU while B/C have ample CPU. Will adding vCPUs only to B/C speed up queue A?

> **No.** Identify the queue leader bottleneck, redistribute load, shard, or scale the right node's capacity.

**Q8.** Because a quorum queue has two of three replicas remaining, is it guaranteed to sustain the same throughput when one node is lost?

> **No.** Quorum lets consensus continue, but CPU/disk/network and client connections shift onto the surviving nodes.

**Q9.** With `disk_free_limit.absolute=8GB`, does the RabbitMQ disk alarm trigger when 8GB of disk is used or when free disk drops below 8GB?

> When **free space** on the data filesystem drops below the limit; it is not a total queue-data quota.

**Q10.** During a broker memory/disk alarm, a Java publisher has not received a confirm yet the application generated the event. Can we assume the event is safely in the queue?

> No. Without a confirm, the outcome is uncertain. Keep the pending state in an outbox, retry idempotently, and monitor backlog outside RabbitMQ.

## References

- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): CPU/RAM minimums, memory/disk thresholds, FDs, storage and network, clustering.
- [RabbitMQ — Memory Threshold and Limit](https://www.rabbitmq.com/docs/memory): relative/absolute watermarks, container cgroups, and memory alarms.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): `disk_free_limit`, disk alarms, and filesystem characteristics.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): publisher back-pressure and cluster-wide impact.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): file handle limits, `ERL_MAX_PORTS`, TCP sockets, bandwidth, and ports.
- [RabbitMQ — Persistence Configuration](https://www.rabbitmq.com/docs/persistence-conf): classic/quorum/stream storage and WAL.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft replication, resource needs, disk/compaction, and majority.
- [RabbitMQ — RabbitMQ on Kubernetes](https://www.rabbitmq.com/docs/kubernetes): Operator, resources, PVCs, and node operations.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): metrics and per-node scraping.
- [RabbitMQ — Performance Testing](https://perftest.rabbitmq.com/): measuring throughput and latency with RabbitMQ PerfTest.
- [RabbitMQ — Linux Installation](https://www.rabbitmq.com/docs/install-debian): systemd `LimitNOFILE`, container ulimits, and verification.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): durable handling of publishes and consumer deliveries.

**Takeaway:** choosing CPU/RAM/disk/OS limits is a **workload and recovery-goal problem**, not a contest to pick the biggest node. Start from queue counts, message size, peak arrival, replica placement, consumer outage window, and SLOs; test on production-like configs, preserve memory/disk/FD headroom, monitor per node, and scale the true bottleneck.
