# Configuring Memory and Disk Alarms by Environment in RabbitMQ

## Lesson Objectives

When building an asynchronous messaging system with RabbitMQ, publishers can produce messages faster than consumers process them. Queues accumulate data, quorum queues/streams write heavily to disk, and connections and channels consume additional RAM. If a node runs out of memory or disk space to write data, the broker risks crashing. **Memory alarms** and **disk alarms** are proactive mechanisms that throttle publishers when a node approaches dangerous resource thresholds.

This lesson belongs to the **Configuration and Policies** chapter of the RabbitMQ module, focusing on configuring and operating both alarms appropriately for **development**, **staging**, **production on VMs/bare metal**, and **production in Docker/Kubernetes**. By the end of this lesson, you should be able to:

1. Explain trigger conditions, scope of impact, and how RabbitMQ clears resource alarms automatically.
2. Distinguish **relative/absolute** memory watermarks from **absolute/relative** disk free limits.
3. Calculate illustrative thresholds from RAM limits, partition capacity, and actual write rates; choose suitable values per environment.
4. Configure via `rabbitmq.conf`, adjust temporarily via `rabbitmqctl`, and verify using `rabbitmq-diagnostics`.
5. Design monitoring, blocked-publisher handling, and incident response procedures when alarms trigger on a cluster.

> **Scope:** This lesson uses current RabbitMQ 4.x configuration. Some defaults differ in older versions; always check the deployed RabbitMQ version. Sizing numbers below are **examples with stated assumptions**, not mandatory settings for every system.

## 1. How Do Alarms Work?

### 1.1. Trigger Conditions

| Mechanism | When Does It Trigger? | Meaning of Threshold | Risks to Prevent |
| --- | --- | --- | --- |
| **Memory alarm** | Memory used by a RabbitMQ node **exceeds** `vm_memory_high_watermark` | RAM level that triggers publisher throttling | OOM killer, memory allocation failure, broker termination |
| **Disk alarm** | **Free space** on the filesystem hosting the RabbitMQ database drops **below** `disk_free_limit` | Minimum free space to preserve | Running out of space for logs/data, disk write errors, unavailability, and potential data loss |

The two alarms work in **opposite comparison directions**:

```text
RAM usage rises:
  [normal] ----> [exceeds memory watermark] ----> MEMORY ALARM

Free disk space drops:
  [normal] ----> [below disk free limit] ----> DISK ALARM
```

When a resource alarm is active, RabbitMQ temporarily **stops reading data from connections that publish**, creating TCP back-pressure. Compatible clients may receive a `connection.blocked` notification; once cleared, they receive `connection.unblocked`. Consumer-only connections can still receive and process messages, allowing backlogs to drain. This does not mean the broker rejects all new connections or stops all consumers.

If the same connection both publishes and consumes, blocking that connection can impact both roles. Therefore, when designing Java/Spring AMQP applications, separate producer and consumer connections whenever possible.

### 1.2. Cluster-Wide Impact

Resource alarms are detected per **node**, yet **publisher blocking affects the entire cluster**. As soon as any single node hits a RAM or disk alarm, remaining nodes can also block publishers—even if the node a publisher is connected to still has plenty of free resources.

```mermaid
flowchart TD
    A["Node A: RAM exceeds threshold"] --> B["Resource alarm in cluster"]
    C["Node B: free disk below threshold"] --> B
    B --> D["Publishers across all nodes experience back-pressure"]
    D --> E["Application must wait, track confirms, and handle timeouts"]
    B --> F["Consumer-only connections continue consuming messages"]
    F --> G["Backlog shrinks; node recovers resources"]
    G --> H["Alarm clears; publishers resume"]
```

**Alarms are not hard limits:** setting a memory watermark to 2 GiB does not mean the RabbitMQ process cannot use more than 2 GiB. Throttling takes effect with some lag; the OS and container runtime can still OOM-kill the node if actual RAM exceeds its allocation. Likewise, a disk alarm does not 100% guarantee avoiding disk exhaustion during high write bursts between check intervals.

**Distinguish from transient flow control:** publishers can experience brief throttling when send rates outpace broker processing without any memory/disk alarm. Always check actual alarm indicators before concluding a slow publisher is caused by resource exhaustion.

## 2. Configuring the Memory Alarm

### 2.1. Relative Watermark: Fraction of Node-Detected RAM

`rabbitmq.conf`:

```ini
# Example: trigger alarm when RabbitMQ uses roughly 50%
# of total RAM detected by the node as available
vm_memory_high_watermark.relative = 0.5
```

Approximate formula:

```text
memory_watermark_bytes = detected_available_RAM_bytes × relative_fraction
```

For example, a dedicated VM has 8 GiB RAM; RabbitMQ accurately detects 8 GiB, and setting `0.5` yields a **4 GiB** threshold. When memory usage exceeds that threshold, the broker raises a memory alarm.

In current RabbitMQ 4.x documentation, the default is `vm_memory_high_watermark.relative = 0.6` (**60%**). Some older RabbitMQ branches, such as 3.13, defaulted to **0.4**. Never copy formulas from older guides without checking your running version.

On dedicated VMs/bare metal, relative watermarks scale conveniently when RAM increases. Production deployment guides suggest around `0.4`–`0.7` depending on load and monitoring; exceeding `0.7` requires carefully accounting for RAM needed by the OS, filesystem cache, and other processes.

### 2.2. Absolute Watermark: Concrete RAM Threshold

`rabbitmq.conf`:

```ini
# Broker begins throttling publishers at roughly 2 GiB RAM usage
vm_memory_high_watermark.absolute = 2Gi
```

You can specify bytes or size units such as `1024MiB`, `2Gi`, `4GB`; remember to distinguish **GB = 10^9 bytes** from **GiB = 2^30 bytes** when calculating.

Absolute watermarks are preferred in **Docker/Kubernetes** because RabbitMQ does not always accurately detect cgroup memory limits. For example, a host has 64 GiB RAM while a container is limited to 4 GiB. If RabbitMQ mistakenly uses host RAM to compute `relative = 0.6`, the threshold may exceed the container's entire limit; the container will be OOM-killed before the alarm protects publishers.

Example RabbitMQ pod with a 4 GiB memory limit and a 2 GiB watermark:

```yaml
# Excerpt of container spec; illustrates resource limit only
resources:
  requests:
    memory: "4Gi"
  limits:
    memory: "4Gi"
```

```ini
# rabbitmq.conf for that container
vm_memory_high_watermark.absolute = 2Gi
```

The 2 GiB threshold is only the publisher throttling point, while the 4 GiB cap is enforced by Kubernetes/the container runtime. The headroom gives the node room for memory spikes, though it must be tuned using actual workloads and telemetry. The **RabbitMQ Cluster Operator** may configure memory limits/watermarks automatically; if using an Operator, check what settings it generates before setting values manually.

### 2.3. What Memory Watermarks Cannot Do

- They do not cap RAM consumption per queue, per vhost, or per Java consumer.
- They do not replace container memory limits or OS quotas.
- They do not guarantee avoiding OOM during sudden allocation spikes, GC pauses increasing memory usage, or uncounted native memory growth.
- They do not replace publisher rate controls, queue backlog limits, prefetch, acknowledgements, and application monitoring.

In RabbitMQ 4.x, analyze RAM using node metrics and `rabbitmq-diagnostics memory_breakdown`; memory usage differs across queue types (classic, quorum, streams).

## 3. Configuring the Disk Alarm

### 3.1. Absolute Disk Free Limit: Minimum Free Space

`rabbitmq.conf`:

```ini
# Trigger when less than 5 GB remains free on RabbitMQ's data partition
disk_free_limit.absolute = 5GB
```

This is a **free space limit**, not the maximum disk size queues are allowed to occupy. On a 100 GB partition, if 4 GB remain free and the threshold is 5 GB, the disk alarm triggers. If 20 GB remain free, the alarm stays off even though 80 GB are used. The default in RabbitMQ 4.x docs is only **50 MB**—convenient for tiny tests, far too low for most production systems.

RabbitMQ monitors the filesystem containing the **node's database directory**. Therefore, verify the exact mount/PVC storing RabbitMQ data rather than checking free space on the host's root filesystem. With quorum queues and streams, write throughput and retained disk data can be substantial.

As free disk approaches the limit, check frequency may increase, yet checks still occur periodically. A heavy write burst can fill the filesystem before the next check. Always **provision real headroom** instead of relying solely on alarms.

### 3.2. Relative Disk Free Limit: Ratio of RAM, Not Disk

RabbitMQ also supports expressing the disk threshold relative to **total available/detected RAM**, for example:

```ini
# Disk alarm when free disk drops below roughly 1x detected total RAM
disk_free_limit.relative = 1.0
```

If RabbitMQ detects 8 GiB RAM, `1.0` equals **roughly 8 GiB minimum free disk space**. It does **not** mean "use up to 100% of the disk," nor does it mean 1% or 100% of total disk capacity.

In practice, `disk_free_limit.absolute` is usually easier to reason about, review, and alert on. If both `disk_free_limit.absolute` and `disk_free_limit.relative` are set, **absolute takes precedence**; it is cleaner to specify only one style to avoid confusion.

### 3.3. Choosing Production Disk Thresholds

RabbitMQ deployment guidelines recommend setting the production disk free limit **at least roughly equal to the memory high watermark**, plus additional headroom based on message characteristics and write rates. For example, with a 4 GiB memory watermark, `disk_free_limit.absolute = 5GB` (larger than 4 GiB in bytes) is an illustrative starting point. On high-load stream/quorum systems, real disk growth rates and incident response times may require far more.

When sizing, estimate at minimum:

```text
Storage needed for broker
  ≈ retained message data
   + replicas/segments/indexes/logs per queue type
   + management/compaction overhead
   + buffer for spikes, recovery, and operations

Target free space in normal operation
  > disk_free_limit + headroom to absorb spikes
```

**Never** treat `disk_free_limit` as a quota per consumer, queue, or vhost. To bound application backlogs, combine queue length/byte limits, TTL, dead-lettering, rate limiting, and storage planning.

## 4. Choosing Configurations by Environment

The values below illustrate **how to calculate**, assuming RabbitMQ is the main service on the VM or container. Confirm detected node RAM, actual database disk capacity, peak publish rates, connections, quorum/stream queues, retention durations, and recovery plans.

| Environment | Assumed Node Resources | Sample Memory Watermark | Sample Disk Free Limit | Guidance |
| --- | --- | --- | --- | --- |
| **Local development** | Test machine/VM 2 GiB RAM, dedicated data dir | `relative = 0.5` → ~**1 GiB** | `absolute = 1GB` | Easy testing; ensure enough free space for broker startup |
| **Staging** | VM 8 GiB RAM, 100 GB data disk | `relative = 0.5` → **4 GiB** | `absolute = 5GB` | Keep close to production proportions; test back-pressure |
| **Production VM/bare metal** | Node 16 GiB RAM, 200 GB data disk | `relative = 0.5` → **8 GiB** | `absolute = 10GB` | Disk buffer larger than memory watermark; monitor closely |
| **Production container/Kubernetes** | Pod memory limit 4 GiB, 30 GiB data PVC | `absolute = 2Gi` | `absolute = 3GB` | Avoid cgroup misdetection; verify PVC and Operator |

**Important:** values in this table are not benchmarked performance targets. Local development can use smaller numbers for functional testing; staging should mirror real production configurations and load characteristics to catch publisher blocking early.

### 4.1. Sample `rabbitmq.conf` for Local Development

```ini
# Detected RAM on VM: 2 GiB
vm_memory_high_watermark.relative = 0.5

# Keep at least 1 GB free on the data partition
disk_free_limit.absolute = 1GB
```

### 4.2. Sample `rabbitmq.conf` for Staging on a VM

```ini
# Detected RAM on VM: 8 GiB → ~4 GiB threshold
vm_memory_high_watermark.relative = 0.5

# More than 4 GiB minimum free space
disk_free_limit.absolute = 5GB
```

### 4.3. Sample `rabbitmq.conf` for Production on VM/Bare Metal

```ini
# Detected RAM on VM: 16 GiB → ~8 GiB threshold
vm_memory_high_watermark.relative = 0.5

# Reserve over 8 GiB, then tune from observed data volume
disk_free_limit.absolute = 10GB
```

### 4.4. Sample `rabbitmq.conf` for Production in Containers

```ini
# Container configured with a 4 GiB memory limit
vm_memory_high_watermark.absolute = 2Gi

# PVC for RabbitMQ database directory is 30 GiB
disk_free_limit.absolute = 3GB
```

Container RAM/PVC sizes are declared separately in Docker/Kubernetes configs. Always compare them against broker watermarks; `rabbitmq.conf` does not allocate RAM or resize PVCs. When running under the RabbitMQ Cluster Operator, verify which thresholds the Operator sets to avoid conflicting config sources.

## 5. Applying Changes, Verifying Effective Values, and Rollback

### 5.1. Persistent Configuration

Store each environment's config in your deployment management system (manifests, ConfigMaps/Secrets, VM config files, or operator specs). For instance, set:

```ini
vm_memory_high_watermark.absolute = 2Gi
disk_free_limit.absolute = 3GB
```

After updating, apply using the reload/restart procedure suited to RabbitMQ and your deployment tooling. If changes require restarting cluster nodes, perform rolling restarts one node at a time while watching queue/replica states and clients to avoid unnecessary disruption.

### 5.2. Temporary Changes While a Node Is Running

Commands below run on a host with RabbitMQ admin access; `-n` targets a specific node:

```bash
# Temporarily set memory watermark = 50% of detected RAM
rabbitmqctl -n rabbit@node-a set_vm_memory_high_watermark 0.5

# Or set absolute memory threshold using CLI units
rabbitmqctl -n rabbit@node-a set_vm_memory_high_watermark absolute 2G

# Temporarily require at least 3 GiB free disk (CLI uses 3G)
rabbitmqctl -n rabbit@node-a set_disk_free_limit 3G

# Alternative: disk free limit equal to 1x detected RAM
rabbitmqctl -n rabbit@node-a set_disk_free_limit mem_relative 1.0
```

These are **independent illustrative commands**, not a sequence to run back-to-back. Pick *one* mode per limit type. Values set via `rabbitmqctl` persist **until node stop/restart**, so sync persistent configuration if they should survive restarts. Apply consistently across nodes per environment settings; one alarmed node still blocks publishers cluster-wide.

### 5.3. Inspecting Current Status

```bash
# Show resource alarms across the cluster
rabbitmq-diagnostics alarms

# Exit non-zero if a resource alarm exists on any node
rabbitmq-diagnostics check_alarms

# Check alarms only on the targeted node
rabbitmq-diagnostics -n rabbit@node-a check_local_alarms

# View node info: RAM, limits, and free disk
rabbitmq-diagnostics -n rabbit@node-a status

# Confirm effective broker configuration
rabbitmq-diagnostics -n rabbit@node-a environment

# Break down memory consumers
rabbitmq-diagnostics -n rabbit@node-a memory_breakdown

# Check connections throttled by alarms
rabbitmqctl -n rabbit@node-a list_connections name state

# View nodes in the cluster
rabbitmq-diagnostics -n rabbit@node-a cluster_status
```

**Distinguish `check_alarms` from `check_local_alarms`:** the first checks alarms on any node in the cluster; the second checks only the targeted node. When a publisher on node B is blocked, check cluster-wide alarms rather than just B.

In the Management UI (if enabled), check the Nodes tab and alarm statuses; verify memory limits, used RAM, free disk space, and connections in `blocking`/`blocked` state. Cross-check against host/container metrics and RabbitMQ logs.

### 5.4. Safe Self-Testing in an Isolated Environment

On a **standalone local node with no real workload**, you can intentionally trigger a memory alarm to observe application behavior:

```bash
# LAB ONLY: threshold 0 triggers a memory alarm to block publishing
rabbitmqctl set_vm_memory_high_watermark 0

# Observe status while attempting to publish messages
rabbitmq-diagnostics alarms

# Restore 50% RAM threshold after testing
rabbitmqctl set_vm_memory_high_watermark 0.5

# Verify alarm clears if no other cause remains
rabbitmq-diagnostics alarms
```

Run only on a node **not part of a shared cluster**; setting threshold 0 blocks publishing. Never intentionally fill a filesystem to test disk alarms in environments with real data. For disk alarms, use isolated tests with a clean storage recovery plan.

## 6. Monitoring and Handling Alarms in Java/Spring AMQP Applications

### 6.1. Implications for Publisher Confirms

During broker back-pressure, publish calls may stall, time out, or encounter connection errors. A message lacking a **publisher confirm** is not necessarily lost; it may still be awaiting broker processing or the confirm may have been interrupted. Design clear message state tracking in publishers:

1. Persist the message/ID before sending when high reliability is required.
2. Use publisher confirms with bounded timeouts; mark **accepted by broker** only upon receiving the expected confirm.
3. Capture and monitor `connection.blocked` / `connection.unblocked`; pause or throttle sending while blocked instead of hammering retries.
4. Handle ambiguous outcomes via backoff retries and idempotent/deduplicating consumers.
5. Separate producer connections from consumer-only connections where architecture allows.

The Java Client provides `BlockedListener` to detect connection blocking events:

```java
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;
import java.io.IOException;

// connection already created from ConnectionFactory.
connection.addBlockedListener(new BlockedListener() {
    @Override
    public void handleBlocked(String reason) throws IOException {
        // Log/emit metric and signal publisher throttling to pause sending.
        System.err.println("RabbitMQ publisher blocked: " + reason);
    }

    @Override
    public void handleUnblocked() throws IOException {
        // Clear throttling flag and resume controlled sending.
        System.out.println("RabbitMQ publisher unblocked");
    }
});
```

This snippet illustrates the event hook; production should propagate this state into publisher rate control and monitoring rather than treating console prints as message protection. With Spring AMQP, you can listen for connection blocked/unblocked events and configure publisher confirms via `CachingConnectionFactory` or the equivalent mechanism for your Spring version.

### 6.2. Indicators to Monitor

| Group | Metrics / Observations | When to Alert Early? |
| --- | --- | --- |
| Node memory | Actual RAM used, memory watermark, memory breakdown | When RAM stays near watermark consistently, before a memory alarm fires |
| Node disk | Data filesystem free bytes, disk free limit, growth rate | When free bytes drop quickly or margin above disk limit shrinks too far |
| Broker/cluster | Active resource alarms, connections in `blocked`/`blocking` state | Immediately when any alarm fires; identify the triggering node |
| Queues | Ready/unacked messages, publish/deliver/ack rates, queue bytes | Backlog grows for minutes and consumers fall behind |
| Infrastructure | OOM kills, memory cgroup, PVC/filesystem quotas, I/O latency | Before container restarts, volumes fill, or write latency spikes |
| Application | Confirm latency, publish timeouts, retry rate, consumer lag | When confirms slow and timeouts rise, even before an alarm triggers |

You can alert **earlier than broker thresholds**—for instance, at 80% of the memory watermark or when free disk falls below 1.5x the disk free limit. These are illustrative thresholds to tune with real metrics, not RabbitMQ defaults.

## 7. Scenario-Based Troubleshooting

### Scenario A — Memory Alarm After Publisher Traffic Spike

**Symptoms:** `rabbitmq-diagnostics alarms` shows a memory alarm; publisher confirms slow down, connections block; consumers still try to process messages.

**Resolution:**

1. Identify the alarmed node, its RAM usage, and current memory watermark; compare against OS/container limits.
2. Use `memory_breakdown` and queue/connection metrics to locate the cause: backlog, connection/channel count, oversized consumer prefetch, plugins, or memory allocator.
3. Throttle incoming publishers and assist consumers in draining safely; verify ACK rates and rapidly growing queues.
4. If sustained load exceeds design capacity, scale nodes, capacity, topology, and application limits. Never blindly raise the watermark to mask OOM risk.
5. Afterward, confirm the alarm cleared and confirm latencies returned to normal.

### Scenario B — Disk Alarm on a PVC Hosting Quorum Queues

**Symptoms:** RabbitMQ data filesystem has 2 GB free while `disk_free_limit.absolute = 3GB`; queues exist, yet publishers across the whole cluster are blocked.

**Resolution:**

1. Inspect the filesystem/PVC containing RabbitMQ's database and true free bytes; distinguish from root filesystem free space.
2. Identify which queues/streams and replicas consume space, along with publish rate, retention, dead-letters, and consumer speed.
3. Consider **expanding the volume** or draining backlogs via intended consumption/retention flows; deleting messages or shortening retention must comply with application data policy.
4. Never manually delete files inside the data/quorum Raft log directories while RabbitMQ runs; that can corrupt queue and cluster state.
5. Once free space stays stably above the limit, verify the alarm clears; monitor recovery since disk space reclamation may not be instantaneous.

### Scenario C — No Local Alarm, Yet Publishers Remain Blocked

The node receiving the connection is not necessarily the node raising the alarm. Run `rabbitmq-diagnostics alarms` cluster-wide, locate the alarmed node, and resolve the root cause there. If the cluster reports no alarms, inspect **transient flow control**, networking, publisher confirms, connections, and consumers.

### Scenario D — Container OOM-Killed Without RabbitMQ Raising an Alarm

Check pod memory limits, what RAM RabbitMQ detected, and active relative/absolute settings. If relative watermark used host RAM or memory grew faster than back-pressure could react, switch to a sound absolute watermark while keeping adequate headroom below the cgroup limit and bounding peak workload.

## 8. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Memory watermark is a hard process cap." | It is a **publisher throttling threshold**; the process can use more RAM. |
| "Disk free limit is the max disk allowed." | It is **bytes that must remain free** on RabbitMQ's data filesystem. |
| "`disk_free_limit.relative = 0.5` means 50% of disk size." | Relative disk limit is a multiple of **RAM**, not total disk capacity. |
| "Only the alarmed node blocks publishers." | Resource alarms have **cluster-wide** publisher blocking impact. |
| "Raising the watermark is always the quickest fix." | Doing so brings the node closer to OOM/disk exhaustion; fix root cause and capacity. |
| "Changing via `rabbitmqctl` persists across restarts." | Dynamic changes last only until node stop/restart; update persistent config too. |
| "Relative config in containers always reads the right memory limit." | Cgroup detection varies by runtime/OS; prefer absolute or Operator config. |
| "Alarm cleared means data is safe." | Still verify publisher confirms, message idempotency, backlogs, and filesystem/replica health. |

## 9. Practice Exercises

**Exercise 1 — Choosing Values.** A RabbitMQ node on a VM has 16 GiB RAM running steady load; you want a memory watermark at 50% RAM and a disk alarm before the data filesystem drops below ~10 GB free. Write:

```ini
vm_memory_high_watermark.relative = 0.5
disk_free_limit.absolute = 10GB
```

Explanation: memory threshold is **8 GiB**. Disk alarm watches **10 GB free**; the two values measure different resources.

**Exercise 2 — Container.** Host has 64 GiB RAM; RabbitMQ pod has a **4 GiB** memory limit. Why can `relative = 0.6` be unsafe? Propose an illustrative configuration:

```ini
vm_memory_high_watermark.absolute = 2Gi
disk_free_limit.absolute = 3GB
```

Explanation: the broker may misdetect how much RAM the container is allowed; an absolute memory watermark sets a fixed throttling point beneath the pod's memory limit. The 3 GB disk threshold must be verified against the actual filesystem/PVC and write load.

**Exercise 3 — Diagnosis.** A client publishing via node B reports `connection.blocked`; `check_local_alarms` on B passes, while `check_alarms` fails. What is the most likely hypothesis? **Another node in the cluster has an active resource alarm**; check cluster-wide to pinpoint the node and root cause.

**Exercise 4 — Recoverability.** A producer timed out during a disk alarm. Can you conclude every recently sent message failed? **No.** Messages may have been accepted by the broker before the publisher observed the confirm. Use confirm tracking, backoff retries, and idempotency.

## References

- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): trigger conditions, blocked connections, and cluster-wide impact.
- [RabbitMQ — Memory Threshold and Limit](https://www.rabbitmq.com/docs/memory): relative/absolute watermarks, containers, and runtime config.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): disk free limits, data filesystems, and full-disk risks.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): RAM watermark and disk headroom recommendations.
- [RabbitMQ — CLI: rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): runtime threshold adjustment commands.
- [RabbitMQ — CLI: rabbitmq-diagnostics](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): `alarms`, `check_alarms`, `check_local_alarms`, `memory_breakdown`.

**Key takeaway:** base watermarks on **real resources allocated to each node**, leave headroom for spikes and disk load, and treat alarms as a last line of defense to slow publishers. Catch issues through monitoring before alarms fire, and maintain proper publisher confirms and consumer acknowledgements so RabbitMQ recovers safely.
