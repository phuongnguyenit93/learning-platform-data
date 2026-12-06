# Resource Limits, JVM Heap, and Disk Headroom

> **Chapter:** Operations  
> **Scope:** Apache ActiveMQ Classic and Artemis; broker resource limits, JVM heap, native/direct memory, persistent store, paging/temp store, and free disk space needed so the broker can continue accepting, storing, and delivering messages safely.  
> **Goal:** Design a verifiable RAM/disk budget; configure backpressure when queues grow; forecast time-to-full; build alerts and runbooks to act before the broker hits OOM, runs out of space, or stops writing the journal.

## 1. When Queues Grow, Brokers Can Exhaust RAM or Disk via Two Different Paths

A system receiving 4,000 messages/second while consumers process only 3,000 messages/second accumulates backlog. If each message occupies about 2 KiB in the store, the 1,000 messages/second delta adds nearly 2 MiB/second of data. A volume with 30 GiB of headroom can run out of space in roughly 4.4 hours.

During the same window, the broker may begin paging or blocking producers when memory thresholds are reached. Monitoring only JVM heap can miss the journal/page store filling up. Monitoring only filesystem usage can miss direct/native memory climbing toward container limits.

Multiple **independent yet interconnected budgets** must be managed:

1. **JVM heap:** objects, metadata, connections/sessions, queue cursors, and runtime structures.
2. **Broker message memory:** the portion of memory the broker allows addresses/queues to use before paging or flow control.
3. **Native/direct memory:** network buffers, direct byte buffers, thread stacks, metaspace, JIT, and native libraries.
4. **Disk store:** persistent journal, index/bindings, paging, large messages, temp data, and logs.
5. **Disk headroom:** remaining space for backlog, journal compaction/recovery, page files, logs, heap dumps, and operational tasks.

**The broker's memory limit is not a hard limit for the entire JVM; the store limit is not the entire usable disk capacity.** Configuration must leave headroom for components beyond message payload numbers.

## 2. Distinguishing Memory and Storage Layers

| Component | Contents | Limit/Observation |
| --- | --- | --- |
| JVM heap | Java objects, broker metadata, queue structures, client/session state | `-Xmx`, heap used/committed, GC |
| Broker-managed message memory | Messages/bodies/properties kept in the broker's in-memory working set | Artemis `global-max-size`/`max-size-bytes`; Classic `memoryUsage`/`memoryLimit` |
| Native/direct memory | Netty/direct buffers, TLS, JNI, metaspace, thread stacks | RSS, Native Memory Tracking, cgroup memory |
| OS page cache | File pages for journal, paging, KahaDB | Host/cgroup memory accounting, cache pressure |
| Persistent store | Message journal, bindings/index, and transaction records | Artemis journal; Classic KahaDB; broker store usage |
| Paging/temp/large message | Content paged to disk, temporary payloads, or large message data | Artemis paging/large-messages; Classic temp store/cursor files |
| Logs/heap dumps/snapshots | Diagnostics and recovery | Separate filesystem or separate quota; log rotation |

### 2.1. JVM Heap and Broker Message Budget Are Not the Same Number

For example, Artemis has `-Xmx4G`. By default, `global-max-size` is calculated as roughly **50% of `-Xmx`**, about 2 GiB for total message memory across addresses. Setting `global-max-size` explicitly keeps configuration consistent across environments.

`global-max-size=2G` **does not mean** the entire JVM uses at most 2 GiB. The heap also holds objects and metadata beyond message memory; the process also needs direct/native memory and OS resources.

Similarly, Classic `memoryUsage` tracks broker-managed memory usage to throttle producers. It is not a limit replacing `-Xmx`, nor does it include every allocation in the JVM.

### 2.2. Free Heap Does Not Prove Sufficient Direct Memory

A broker can have relatively low heap usage while process RSS/cgroup memory is high due to direct buffers, TLS, native memory, or page cache. When a container hits `memory.max`, the kernel may OOM-kill the process even if the heap dashboard has not reached `-Xmx`.

Conversely, heap may be high due to cache/object allocations while plenty of disk remains. Monitor all of these together:
- JVM heap used/max and GC pauses.
- Process RSS and container/cgroup memory.
- Direct buffer pools, metaspace, and thread count.
- Filesystem usage, inodes, and disk I/O latency.
- Broker message memory, store/paging usage, and queue backlog.

## 3. Backpressure Mechanisms: What Happens When Resource Limits Are Hit?

The broker needs explicit behavior when consumers slow down and producers keep sending.

| Behavior | Broker Action at Threshold | Producer Impact | Suitable When |
| --- | --- | --- | --- |
| **PAGE** | Writes excess messages to the paging store | Producers can keep sending until disk/page limits hit | Durable backlog absorption within budgeted disk is acceptable |
| **BLOCK** | Stops accepting more until resources are freed | `send`/flow control blocks or client experiences backpressure | Silent message drops are unacceptable; producers can wait/retry boundedly |
| **FAIL** | Rejects new messages | Producer receives errors and must handle retry/quarantine | Explicit failure is desired when exceeding budget |
| **DROP** | Discards new messages per policy | May produce no error for producer | Only when the contract allows data loss, e.g., best-effort telemetry |

**PAGE is not "infinite disk."** It shifts pressure from memory to disk. If consumers stay slow, page files keep growing, requiring `page-limit`/disk guards.

**BLOCK is not a broker bug.** Blocked producers can mean backpressure is working properly. Applications must have timeouts, deadlines, and metrics to distinguish broker flow control from threads hung for other reasons.

**DROP risks losing business data.** Do not use it for payments/orders/audits just to keep dashboards green.

## 4. Artemis: Broker-Wide and Per-Address Memory Limits

Artemis has two scopes to configure:

- `global-max-size`: total message memory budget across the broker.
- `max-size-bytes`/`max-size-messages`: per-address threshold. When an address hits the threshold, `address-full-policy` decides PAGE/BLOCK/FAIL/DROP.

If only per-address `max-size-bytes` is set, the sum across many addresses can still exceed the overall budget. If only the global limit is set, one address with a large backlog can consume most of the shared budget. Production usually needs both.

### 4.1. broker.xml Example for Artemis

The snippet below is a fragment inside `<core>` of `broker.xml`, not a complete configuration file:

```xml
<core>
    <!-- Total message-memory budget for the entire broker.
         This value is independent of -Xmx and native/direct memory. -->
    <global-max-size>2G</global-max-size>

    <!-- Stop accepting more before the filesystem actually fills up.
         This is the percentage of disk space used. -->
    <max-disk-usage>85</max-disk-usage>

    <address-settings>
        <address-setting match="orders.#">
            <!-- Memory threshold for orders.* addresses -->
            <max-size-bytes>512M</max-size-bytes>
            <page-size-bytes>10M</page-size-bytes>

            <!-- Exceeding memory threshold: page to disk. -->
            <address-full-policy>PAGE</address-full-policy>

            <!-- Prevent this single address from paging indefinitely. -->
            <page-limit-bytes>20G</page-limit-bytes>
            <page-full-policy>FAIL</page-full-policy>

            <!-- When disk hits threshold, apply backpressure to producers. -->
            <disk-full-policy>BLOCK</disk-full-policy>
        </address-setting>
    </address-settings>
</core>
```

Meaning and limits:

- `global-max-size` counts total message bytes as managed by the broker; Artemis documentation describes the default as roughly 50% of JVM `-Xmx` when not set explicitly.
- `max-size-bytes` applies **per address**, not the sum across all addresses.
- `address-full-policy=PAGE` allows messages to keep being written to the paging store when address memory reaches the threshold.
- `page-limit-bytes` caps the amount of paged data for the address. Page limits are available from Artemis 2.28.0.
- `page-full-policy=FAIL` causes producers to receive an error when the page limit is exceeded instead of silently dropping messages.
- `max-disk-usage=85` is the percentage of disk used threshold; the broker runs disk monitoring and applies the disk-full policy.
- `disk-full-policy=BLOCK` triggers backpressure when the disk is full/disk policy threshold is hit. Supported options include BLOCK, FAIL, and DROP.

`page-limit-bytes` is not a filesystem-wide quota. Multiple addresses, the journal, large messages, logs, and non-broker data may still share the volume. You must budget the sum of all components.

### 4.2. max-disk-usage and min-disk-free

Artemis supports two ways to set disk thresholds:

- `max-disk-usage`: maximum percentage of disk used before policy triggers.
- `min-disk-free`: minimum free space to retain.

If both are configured, `min-disk-free` takes precedence. For example, on a 500 GiB volume, setting `min-disk-free=100GiB` means the broker starts applying disk policy when free space drops below 100 GiB, roughly equivalent to 400 GiB used.

If using `min-disk-free`, place it inside `<core>` per the broker version's configuration reference:

```xml
<core>
    <min-disk-free>100G</min-disk-free>
</core>
```

This is **an alternative** to the percentage threshold in the previous example. Pick one policy that is easy to reason about given actual volume size; do not copy both without understanding configuration precedence.

### 4.3. Choosing Policy by Message Type

| Destination | Policy Example | Rationale |
| --- | --- | --- |
| `orders.#` | PAGE + page limit + FAIL when page full | Can absorb bounded backlog, then returns explicit errors |
| `telemetry.#` best-effort | Can DROP if business contract accepts | Prevents telemetry from exhausting the broker, while tracking drop count |
| `commands.#` needing fast feedback | BLOCK or FAIL per SLA | Early backpressure without growing unbounded backlog |
| `audit.#` | PAGE + disk limit and strict alerts | Never drop; requires retention, archiving, and near-full procedures |

There is no single optimal policy for every address. Choose based on **acceptable data loss**, latency budget, and producer ability to handle backpressure.

### 4.4. Paging Still Needs Limits and Monitoring

An address can hold page files while consumers are slow. Once consumers catch up, the broker reads data back from the paging store; performance depends on disk reads, page size, number of queues/subscriptions, and how consumers request messages.

Monitor:
- Address message count and size.
- Paging state/page files and page store size.
- Consumer count, delivering count, and dequeue rate.
- Free disk, IOPS, and read/write latency.
- Count of blocked producers or exceptions received.

Do not conclude "the broker has plenty of free RAM so it's safe" when the paging volume is nearly full.

## 5. ActiveMQ Classic: SystemUsage and Producer Flow Control

Classic uses `SystemUsage` to manage three main resource groups:

| Setting | Meaning |
| --- | --- |
| `memoryUsage` | Broker memory budget for messages, including broker-wide limits |
| `storeUsage` | Persistent message store capacity, e.g., KahaDB |
| `tempUsage` | Temporary store capacity, including temp data/cursors per configuration |

When usage reaches its limit, **Producer Flow Control** can slow/block producers or throw `JMSException`/`ResourceAllocationException` depending on configuration. Default blocking behavior is often mistaken for a "hung" producer when it is actually waiting for resources to be freed.

### 5.1. activemq.xml Example

The fragments below belong to ActiveMQ Classic 5.x configuration:

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="classic-ops"
        persistent="true">

    <persistenceAdapter>
        <kahaDB directory="${activemq.data}/kahadb"/>
    </persistenceAdapter>

    <systemUsage>
        <systemUsage>
            <memoryUsage>
                <!-- 50% of JVM max heap dedicated as broker memory budget. -->
                <memoryUsage percentOfJvmHeap="50"/>
            </memoryUsage>
            <storeUsage>
                <!-- Persistent store limit; lower than actual volume capacity. -->
                <storeUsage limit="70 gb"/>
            </storeUsage>
            <tempUsage>
                <!-- Budget for temporary store. -->
                <tempUsage limit="10 gb"/>
            </tempUsage>
        </systemUsage>
    </systemUsage>

    <destinationPolicy>
        <policyMap>
            <policyEntries>
                <policyEntry queue=">"
                             producerFlowControl="true"
                             memoryLimit="128 mb"
                             storeUsageHighWaterMark="85"/>
            </policyEntries>
        </policyMap>
    </destinationPolicy>
</broker>
```

Values 50%, 70 GiB, 10 GiB, and 128 MiB are only **starting lab examples**; replace them with budgets derived from heap, disk, and workload.

- `memoryUsage percentOfJvmHeap="50"` sets the broker memory budget as a percentage of max heap.
- `storeUsage limit="70 gb"` sets the persistent store usage limit. It does not mean the broker is allowed to take 70 GiB if the volume has less space.
- `tempUsage limit="10 gb"` separates the temporary store budget.
- `producerFlowControl="true"` enables flow control for queues matching the policy.
- `memoryLimit="128 mb"` sets the memory limit per destination queue matching the policy.
- `storeUsageHighWaterMark="85"` triggers producer flow control at a percentage threshold of `storeUsage` limit for this policy.

With `producerFlowControl=false`, the broker can keep writing messages to the store to avoid exhausting memory quickly, but the **store limit still exists** and producers may eventually still be throttled when the store fills. Disabling flow control does not increase disk capacity.

### 5.2. Why Watch memoryUsage, storeUsage, and tempUsage Simultaneously?

Example:
- `memoryUsage` 90%: consumers are slow; message working set/cursors fill memory.
- `storeUsage` 95%: persistent backlog or KahaDB data grows near the limit.
- `tempUsage` 20%: temporary store has plenty of room, but that gives the persistent store no extra capacity.

Raising only `memoryUsage` can still leave the persistent store full. Raising only `storeUsage` can cause the JVM to OOM before hitting the store limit. Budgets must be aligned with each other and with the filesystem.

### 5.3. Per-Destination Scope

Policy `queue=">"` applies to all queues matching the pattern. If there are special queues such as audit or telemetry, create separate policies and check match precedence per broker configuration. Do not let a telemetry queue have an oversized `memoryLimit` that starves business queues.

Classic uses `storeUsageHighWaterMark` and `producerFlowControl` for throttling. Monitor both per-destination memory usage and broker-wide store/temp usage; a single queue can exert pressure across the entire broker.

## 6. Choosing JVM Heap Within Container or VM Limits

### 6.1. Budget From Total Available RAM, Never Give All to -Xmx

Example of a container with an 8 GiB memory limit:

| Component | Example Budget |
| --- | ---: |
| JVM heap `-Xmx` | 4 GiB |
| Direct/native buffers, TLS, metaspace, JIT, thread stacks | 1.5 GiB |
| OS/page cache and agents/metrics (depending on cgroup accounting) | 1 GiB |
| Headroom for spikes, GC, and native allocations | 1.5 GiB |
| **Total** | **8 GiB** |

This is an illustrative allocation, not a mandatory ratio. Measure actual RSS, direct buffers, cgroup usage, and heap under load before finalizing.

**Do not set `-Xmx` to 100% of container memory.** The JVM needs native memory outside the heap; the broker also needs network buffers, thread stacks, and file cache for the journal/page store. A cgroup OOM-kill can occur before the JVM ever throws `OutOfMemoryError: Java heap space`.

### 6.2. JVM Flags Example for Java 17

A service wrapper might pass these flags:

```text
-Xms4g
-Xmx4g
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/lib/broker-diagnostics/heap
-Xlog:gc*:file=/var/log/broker/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
```

- `-Xms4g -Xmx4g`: fixed heap matching the example's 4 GiB budget, avoiding heap resizing right up to the container limit.
- `HeapDumpOnOutOfMemoryError`: generates a heap dump on JVM OOM.
- `HeapDumpPath`: points to a diagnostics filesystem with its own quota, never onto a nearly full journal volume.
- `-Xlog:gc*`: enables GC logging using Java 17 unified logging syntax with bounded file rotation.

Do not force `MaxDirectMemorySize` to an arbitrary number. Only set it after measuring direct buffer demand and understanding client/broker versions. Setting it too low can cause direct buffer errors even while heap is free.

### 6.3. Heap Dumps Also Consume Disk

A heap dump can be nearly as large as the used heap and requires extra free space while writing. If dumps land on the volume holding the journal:
- Disk usage spikes right when the broker is already under pressure.
- Journal/page writes may fail.
- The heap dump gets truncated if the volume fills up.

Use a separate diagnostics volume, cap the number of dumps, and have an upload/archive and retention cleanup procedure. Never delete journal/page files to make room for a heap dump.

### 6.4. JVM Metrics You Must Observe

- Heap used, committed, max, and old-generation occupancy.
- GC pauses p95/p99, total GC time, and allocation rate.
- Direct buffer pool usage, metaspace, and thread count.
- Process RSS, container `memory.current`/`memory.max` (cgroup v2).
- OOM-kill count and restart count.
- Connection/session/consumer count and queue count.

If Native Memory Tracking is enabled, `jcmd <pid> VM.native_memory summary` can be used; NMT must be enabled at JVM startup via `-XX:NativeMemoryTracking=summary` and carries overhead. Do not assume full NMT can be turned on after the process has started.

## 7. Calculating Disk Headroom and Time-to-Full

### 7.1. Estimating from Net Backlog Growth

Let:
- $\lambda_i$: incoming message rate, messages/s.
- $\lambda_o$: processed/ACKed message rate, messages/s.
- $S$: average stored size per message, bytes/message.
- $G$: net store growth rate, bytes/s.

For a single message type with stable average size:

\[
G \approx \max(0, \lambda_i-\lambda_o)\times S
\]

If there are multiple message types/sizes, sum ingress bytes minus egress bytes rather than using message counts alone.

Time to threshold:

\[
T_{\text{full}} =
\frac{\text{usable disk headroom}}{\text{net disk growth rate}}
\]

Do not use raw payload bytes as $S$ without measuring journal, index, properties, page files, large-message data, and store implementation overhead.

### 7.2. Forecasting Example

Suppose:
- Ingress is 4,000 messages/s.
- Consumers complete 3,000 messages/s.
- Measured average stored size is 2 KiB/message.
- Actual headroom reserved for backlog is 30 GiB.

Net backlog:

\[
(4,000-3,000)\times 2,048
=2,048,000\ \text{bytes/s}
\]

Equivalent to about 1.95 MiB/s or 6.87 GiB/hour.

\[
T_{\text{full}}\approx \frac{30}{6.87}=4.37\ \text{hours}
\]

Operations has roughly 4.4 hours under the example's load and message size. If producers ramp up or consumers slow further, the window shrinks. That is why **growth rate over time** must be measured, not just a point-in-time usage snapshot.

### 7.3. Measuring Actual Storage Cost on the Broker

In an isolated lab queue:

1. Record filesystem usage before the run.
2. Send a known number of persistent messages with production-like payloads/properties.
3. Wait for producer commits and broker flushes per configuration.
4. Record disk usage across broker directories.
5. Subtract measurable log/temp noise; divide delta bytes by remaining stored messages.
6. Repeat across multiple payload sizes and body types.
7. While consumers drain, observe whether usage drops immediately or waits for cleanup/compaction.

Separate measurements for:
- Many small payloads (per-message metadata/index overhead is significant).
- Large payloads/large messages.
- Messages with many properties/headers.
- Paging backlog.
- DLQ, expiry, and scheduled messages.

**Do not use `payloadBytes × count` to forecast store size** without measuring actual disk growth. Per-message overhead and how journals/pages store data can cause large discrepancies.

### 7.4. Reserving Space for Recovery and Operational Actions

Headroom should not hit zero when reaching the broker threshold. Leave room for:
- Journal compaction/rewrite and recovery.
- Page files/large messages while consumers drain.
- KahaDB index/log cleanup.
- Broker logs, GC logs, and diagnostic artifacts.
- Snapshots/backups if the tool creates them on the same volume (better kept on a separate volume).
- Filesystem metadata/inodes and OS operations.

For example, a 500 GiB volume might set the broker admission threshold at 85%, but the remaining 15% **is not automatically all safe reserve**. If logs/backups/heap dumps share the volume, true reserve must subtract those demands.

## 8. Separating Filesystems and Quotas by Data Role

An operational layout might look like:

```text
/var/lib/broker-data/       journal, KahaDB, bindings, paging, large messages
/var/log/broker/            broker log, GC log, audit log
/var/lib/broker-diagnostics/heap/  heap dumps, crash artifacts
/var/backups/broker/        backups/snapshots on an independent volume or system
```

Purpose:
- Abnormal log growth cannot fill the journal volume.
- Heap dumps cannot steal paging space.
- Snapshots/backups do not contend directly with message I/O where separable.
- Different quotas and alerts can be set for data, logs, and diagnostics.

If volumes cannot be separated, use quotas and log rotation, and include all components in the disk budget. **Do not store the sole backup on the same filesystem as the broker store** and treat it as recovery capability if the volume fails.

## 9. Backpressure and Disk Limits: Selecting by Broker

| Criterion | ActiveMQ Classic | ActiveMQ Artemis |
| --- | --- | --- |
| Memory budget | `SystemUsage.memoryUsage`, `memoryLimit` per destination | `global-max-size`, `max-size-bytes` per address |
| Persistent store | `SystemUsage.storeUsage` | Journal, paging/large-message stores, and disk policy |
| Temporary data | `SystemUsage.tempUsage` | Paging/temp/large-message paths by data type |
| Producer backpressure | Producer Flow Control, `producerFlowControl` | `address-full-policy=BLOCK`, `disk-full-policy=BLOCK` |
| Page/persist overflow | Cursor/store usage and broker policy | `address-full-policy=PAGE`, `page-limit-bytes` |
| Explicit reject | Producer may receive `JMSException`/`ResourceAllocationException` when flow control policy applies | `FAIL`/`page-full-policy=FAIL` |
| Drop | Configurable by policy/application | `DROP`; message loss must be acceptable |

### 9.1. Classic: Do Not Disable Flow Control Just to Keep Producers Fast

If producers block when the store hits its threshold, it signals that ingress exceeds drain capacity or disk budget. Disabling `producerFlowControl` may allow backlog to keep writing to the store, yet the store remains finite. The result is reaching disk full faster and losing safe operational capability.

### 9.2. Artemis: PAGE, BLOCK, and Disk-Full Policy Protect Different Boundaries

- `address-full-policy` decides what happens when an address hits its memory/message limit.
- `page-full-policy` decides what happens when an address's paging quota is reached.
- `disk-full-policy` decides what happens when the disk usage guard is triggered.

Setting PAGE without a page limit and disk headroom lets one queue overwhelm the volume. Setting BLOCK without producer deadlines/circuit breakers can tie up all application thread pools. Setting FAIL requires producers to retry with backoff, cap attempts, and distinguish transient errors from config/quota errors.

### 9.3. Producer Timeouts and Transaction Outcomes

When `send` blocks or `commit` times out:
- Do not blindly retry without knowing if the previous transaction committed.
- Attach a stable `eventId` to business messages.
- If commit fails due to connection reset, the outcome may be unknown.
- Use consumer-side inbox/idempotency to prevent duplicate side effects.
- Track producer blocked duration, timeout count, transaction rollbacks, and redeliveries.

Resource limits are part of the delivery contract. Producers must know how to respond to broker backpressure rather than treating every exception as infinitely retryable.

## 10. Monitoring Resources: Dashboards Must Cover Both Broker and Host

### 10.1. Artemis Metrics

Track:
- Global/address memory usage, `global-max-size`, address message count.
- Queue message count, delivering count, consumer count.
- Paging state, page store size, page-limit usage.
- Disk usage, free bytes, `max-disk-usage`/`min-disk-free` thresholds.
- Journal write/read latency, large-message directory usage.
- Blocked/failed producers, send/commit latency, connection errors.

### 10.2. Classic Metrics

Track:
- Broker `memoryUsage`, `storeUsage`, `tempUsage`, and percent usage.
- Queue `QueueSize`, enqueue/dequeue, dispatch/in-flight, consumer count.
- KahaDB data/index/log size and free space.
- Producer flow-control blocked time/exceptions.
- Network connectors/destinations if the broker forwards messages over the network.
- JMX Broker/Queue MBeans and usage-limit log events.

### 10.3. JVM, OS, and Containers

Linux commands for host/container cross-checks:

```bash
# Filesystem capacity and inodes
df -h
df -i

# Directory sizes on filesystem; -x avoids crossing other mounts
du -x -h -d 1 /var/lib/broker-data

# Heap summary and native memory (NMT must be enabled at JVM startup)
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary

# Cgroup v2 memory
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
```

`du` reflects only files visible in the filesystem and does not replace broker usage metrics. Unlinked files still held open by a process can make `df` report higher usage than the sum of `du`. Check for deleted-open files when numbers do not reconcile.

## 11. Alert Thresholds and Reading Trends

The thresholds below are **operational examples** to start with and should be tuned to SLA, backlog growth speed, and response time:

| Severity | Sample Signal | Action |
| --- | --- | --- |
| Warning | Disk used >70%, heap old-gen trending up, address/page backlog steadily rising | Identify producer/consumer rates, forecast time-to-full |
| Critical | Disk used >80%, free space below operational reserve, sustained GC pauses/old-gen pressure | Reduce ingress in a controlled manner, scale consumers if downstream is healthy, prepare volume expansion |
| Admission guard | Artemis `max-disk-usage=85` or `min-disk-free` reached; Classic `storeUsage` high-watermark | Broker flow-controls/rejects per policy; alerts must fire before this threshold |
| Emergency | Disk near 100%, container memory near limit/OOM, journal/page write errors | Stop or throttle producers per runbook; protect store and investigate |

Do not wait until 95–100% to alert. Response time must be shorter than forecasted time-to-full. If time-to-full is 45 minutes, a critical alert that takes 30 minutes to fire is too late.

### 11.1. Alert on Rate of Change, Not Percentage Alone

A volume at 70% growing by 0.1%/day is completely different from a volume at 70% growing by 5%/hour. Track:
- Disk usage slope over 5/15/60 minutes.
- Queue backlog growth and consumer drain rate.
- Forecasted time-to-threshold.
- Producer blocked count/duration.
- Page store growth and DLQ/expiry growth.

For example, `time_to_full < 2h` may be critical even when the filesystem is only 60% full. Two hours is only an example; set thresholds based on on-call paging time, volume expansion time, and backlog drain time.

## 12. Runbooks When Memory/Disk Hits Thresholds

### 12.1. When Producers Are Blocked

1. Identify which broker and address/queue has hit a memory/store/page threshold.
2. Compare ingress rate and ACK/dequeue rate.
3. Check consumer count, consumer processing errors, redelivery, and downstream DB/APIs.
4. If consumers are healthy but under-provisioned, increase workers carefully while monitoring ordering/idempotency.
5. If consumers are erroring, fix the root cause before increasing concurrency.
6. Throttle ingress or enable upstream admission control when backlog grows rapidly.
7. Do not reflexively disable flow control; that may only shift an outage from memory to disk.

### 12.2. When Disk Is Nearly Full

1. Identify the filesystem containing journal/KahaDB/paging/large messages and actual free bytes.
2. Inspect which directory is growing quickly; distinguish message store, page store, large messages, logs, heap dumps, and backups.
3. Recalculate time-to-full from the most recent growth rate.
4. Throttle producers or pause non-essential senders in priority order.
5. Expand volume capacity or migrate data following a supported broker/platform procedure.
6. Drain consumers if downstream is healthy; monitor dequeues and page cleanup.
7. Inspect DLQ/expiry; handle messages per retention/replay policy—do not delete blindly.
8. Only resume ingress once free-space reserve and broker health stabilize.

**Do not directly delete journal, KahaDB data/index, Artemis paging, or large-message files while the broker is running.** Deleting files can lose messages or render the store unrecoverable. Data cleanup must go through broker management/APIs or a supported offline procedure after backup and verification.

### 12.3. When JVM/Container Approaches OOM

1. Distinguish heap OOM from container OOM-kill.
2. Check heap/GC, direct buffers, metaspace, thread count, and process RSS.
3. Check whether queue/message memory is growing with heap or only native/direct memory is growing.
4. Capture thread dumps/heap dumps per procedure; ensure the diagnostics volume has space.
5. Reduce connection/thread churn or payload concurrency if that is the cause.
6. Do not increase `-Xmx` beyond the container memory limit.
7. After remediation, verify the broker journal and pending messages before restoring full load.

## 13. Testing Resource Limits Before Production

Use a lab broker and dedicated queues. Never intentionally fill a production volume to test disk policies.

| Test | How to Trigger Condition | Expected Result |
| --- | --- | --- |
| R1 | Artemis address exceeds `max-size-bytes`, PAGE | Messages page to disk; address memory stays bounded |
| R2 | Artemis exceeds `page-limit-bytes` with `page-full-policy=FAIL` | Producer receives explicit error; no silent drop |
| R3 | Artemis hits disk guard with `disk-full-policy=BLOCK` | Producer experiences backpressure per supported protocol |
| R4 | Classic queue exceeds `memoryLimit` | Producer flow control activates |
| R5 | Classic persistent store hits high-watermark | Producer is throttled/blocked per `storeUsage` |
| R6 | Consumer drains after producer was blocked | Producer resumes once usage drops below threshold |
| R7 | Producer commit timeout/connection reset | Unknown outcome classified; `eventId` deduplicated |
| R8 | Increase payload size/large messages | Actual disk growth measured, not payload estimate alone |
| R9 | DLQ/expiry accumulates | Disk usage accounted for; retention/cleanup controlled |
| R10 | Container memory pressure | OOM/GC/native metrics alert before process is killed |
| R11 | Log/heap dump growth | Does not fill broker data volume |
| R12 | Restart after paging/store pressure | Broker recovers and queue state is verified |

### 13.1. Acceptance Criteria

- Broker stays within container memory limits under target workload.
- Heap, direct/native memory, and GC maintain headroom at peak load.
- Resource guards activate **before** the filesystem is exhausted.
- Producers have known behavior under BLOCK/FAIL: timeouts, retry/backoff, or admission control.
- Persistent messages are not DROPped outside contract.
- When consumers drain, the broker releases memory/page/store usage properly.
- Time-to-full is calculated from actual disk growth and exceeds operational response time.
- Queues, DLQs, paging, large messages, and logs all have clear retention/quotas.
- Evidence exists that the broker recovers after hitting limits in lab without deleting store files.

## 14. Common Design Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Setting `-Xmx` close to container limit | OOM-kill from native/direct/page cache | Leave non-heap budget |
| Setting only global memory limit | One address can monopolize the budget | Set per-address/per-destination limits |
| Artemis PAGE without page limit/disk guard | Paging can consume the entire volume | Set `page-limit-bytes`, disk policy, and alerts |
| Classic `storeUsage` equal to total volume size | Logs/heap dumps/OS need space while store consumes everything | Set store limit below disk capacity and keep reserve |
| Disabling producer flow control | Shifts pressure onto disk/store | Keep backpressure and throttle ingress |
| Choosing DROP to avoid blocking | Message loss that producers may not notice | Use BLOCK/FAIL for business events |
| Watching only heap dashboards | Misses direct/native or disk pressure | Monitor RSS/cgroup/disk and broker metrics |
| Not measuring page/KahaDB growth | Inaccurate time-to-full estimates | Measure disk delta on representative workloads |
| Putting heap dumps on the journal volume | OOM event fills the volume faster | Separate diagnostics volume |
| Deleting store files to free disk | Journal/index/page corruption or data loss | Clean up via broker-supported operations/runbooks |

## 15. Pre-Release Configuration Review Checklist

- [ ] RAM budget defined including heap, direct/native, metaspace, thread stacks, OS/cache, and reserve.
- [ ] `-Xmx` is sufficiently smaller than container/VM memory limit to leave native headroom.
- [ ] Artemis `global-max-size` or Classic `memoryUsage` is sized to workload, not 100% of heap.
- [ ] Per-address/per-destination limits exist for critical queues.
- [ ] PAGE/BLOCK/FAIL/DROP chosen per data contract.
- [ ] If PAGE, page quota and page-limit policy are set.
- [ ] Artemis has explicit `max-disk-usage` or `min-disk-free` and `disk-full-policy`.
- [ ] Classic has `storeUsage`/`tempUsage` below actual volume size and `producerFlowControl` explicitly decided.
- [ ] Actual stored bytes/message measured for key payload sizes.
- [ ] Time-to-full forecasted from ingress, egress, and disk growth.
- [ ] Reserve exists for journal compaction/recovery, paging, large messages, and diagnostics.
- [ ] Logs, heap dumps, and backups have quotas/rotation or dedicated volumes.
- [ ] Dashboards track heap, GC, RSS/cgroup, direct memory, free disk, store/page usage, and queue backlog.
- [ ] Alerts trigger on both percentages and growth rate/time-to-full.
- [ ] Producers handle BLOCK/FAIL/timeouts and unknown commit outcomes via `eventId`/idempotency.
- [ ] Tested hitting limits then draining in lab to prove broker recovery.
- [ ] No procedure exists to manually delete journal/KahaDB/page files while the broker is running.

## 16. Self-Check Questions

1. Why doesn't `-Xmx4G` mean the broker process uses at most 4 GiB of RAM?
2. How does Artemis `global-max-size` differ from per-address `max-size-bytes`?
3. Does `address-full-policy=PAGE` prevent the disk from filling up?
4. What two scopes do `page-limit-bytes` and `disk-full-policy` protect?
5. Why does `min-disk-free` take precedence when configured alongside `max-disk-usage`?
6. What budgets do Classic `memoryUsage`, `storeUsage`, and `tempUsage` represent?
7. Does `producerFlowControl=false` remove store limits?
8. When a producer is BLOCKed, why shouldn't you immediately conclude the broker is hung?
9. Why do heap dumps need a separate filesystem/quota?
10. Why use measured disk growth instead of just multiplying payload size by message count?
11. If ingress is 4,000 msg/s, egress is 3,000 msg/s, and stored size is 2 KiB/msg, roughly what is the disk growth rate?
12. On a commit timeout, why must you preserve the unknown outcome and deduplicate by `eventId`?
13. Why is DROP dangerous for order/payment/audit flows?
14. Which metrics distinguish heap pressure, native memory pressure, and disk pressure?

**Hints:** (1) direct/native/metaspace/thread/page cache also consume memory; (2) broker-wide vs. per-address; (3) no, PAGE moves backlog to disk; (4) per-address paging quota vs. broker-wide disk; (5) free bytes is an explicit threshold and takes precedence; (6) broker memory, persistent store, temporary store; (7) no; (8) it is intentional backpressure; (9) prevents heap dumps from filling the journal; (10) journal/index/properties/page overhead adds up; (11) about 1.95 MiB/s; (12) the broker may have committed while the response was lost; (13) messages can be lost silently; (14) heap/GC, RSS/direct/cgroup, filesystem/store/page metrics.

## 17. References

- [Apache ActiveMQ Artemis — Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging.html): `global-max-size`, per-address `max-size-bytes`, PAGE/BLOCK/FAIL/DROP, page limits, and disk monitoring.
- [Apache ActiveMQ Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): `address-full-policy`, `disk-full-policy`, redelivery, and page limits.
- [Apache ActiveMQ Artemis — Configuration Reference](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html): `global-max-size`, `max-disk-usage`, `min-disk-free`, `disk-scan-period`.
- [Apache ActiveMQ Classic — Producer Flow Control](https://activemq.apache.org/components/classic/documentation/producer-flow-control): `SystemUsage`, producer block/exceptions, and memory/store/temp limits.
- [Apache ActiveMQ Classic — Per Destination Policies](https://activemq.apache.org/components/classic/documentation/per-destination-policies): `producerFlowControl`, `memoryLimit`, `storeUsageHighWaterMark`.
- [Apache ActiveMQ Classic — KahaDB](https://activemq.apache.org/components/classic/documentation/kahadb): persistent store and KahaDB configuration.
- [OpenJDK Java 17 — java launcher options](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `-Xms`, `-Xmx`, GC logging, and JVM options.
- [OpenJDK Java 17 — jcmd](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): heap/native diagnostics and Native Memory Tracking.

> **Remember:** Broker resource management requires three simultaneous guard layers: **JVM/container memory budget**, **broker message-memory/backpressure**, and **disk headroom**. Artemis PAGE and Classic store/cursors only help absorb backlog within a defined budget; they do not create infinite capacity. Measure store growth rates, forecast time-to-full, set admission thresholds before volumes fill, keep producer flow control active, and test drain/recovery capabilities.
