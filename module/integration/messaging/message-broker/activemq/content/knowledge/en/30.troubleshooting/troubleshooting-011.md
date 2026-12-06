# Slow Broker Recovery, Unreclaimed Journal Space, or Sustained Paging Growth

> **Chapter:** Troubleshooting  
> **Scope:** Storage and recovery troubleshooting for Apache ActiveMQ Artemis and ActiveMQ Classic. This guide addresses three symptoms that frequently appear together: slow broker startup/recovery, journal disk usage failing to shrink after consumers process messages, and continuously growing paging/store directories. The goal is identifying what data the broker still references, why producers outpace consumers, and how to recover safely without losing messages.

## 1. Identify the Exact Symptom Before Changing Configuration

The three symptoms below can share root causes like backlog or slow I/O, yet they are not synonymous:

| Symptom | Observed signs | First question |
|---|---|---|
| **Slow recovery** | Broker takes minutes or hours to open transports and accept connections after restart | Is the time spent in journal replay, index rebuild, loading destinations, filesystem, or JVM? |
| **Unreclaimed journal** | Journal files keep occupying space even though enqueue/dequeue look balanced | Are live messages/references/transactions still held, or are files not yet eligible for reclamation? |
| **Sustained paging/store growth** | Paging directory, KahaDB store, or temp store grows continuously | Does producer rate exceed consumer rate, are consumers blocked, or is disk I/O too slow? |

Do not assume a disk leak merely because the journal directory holds many files. A journal is an append-only log holding both live and obsolete records; the broker may retain files for reuse. Conversely, low queue depth does not prove storage is empty: durable topic subscriptions, scheduled deliveries, in-flight messages, DLQs, prepared transactions, or large messages can still retain data.

Before intervening, capture:

- Broker product/version, current node/role, restart timestamp, and startup phase timings from logs.
- Filesystem, mount points, free space, inodes, I/O latency/IOPS, read/write throughput, and per-directory sizes.
- Producer/consumer rates, queue/address depth, in-flight/delivering, scheduled, DLQs, durable subscriptions, and open transactions.
- Recent changes: producer/consumer deploys, TTL, retries, selectors, persistence adapters, disks, JVM, broker config, or HA failovers.

## 2. Distinguish Storage Areas

### 2.1. ActiveMQ Artemis

On a default instance, data directories live under `$ARTEMIS_INSTANCE/data`; paths can be customized per instance configuration:

| Directory | Role | Why does data remain? |
|---|---|---|
| `data/journal` | Journal storing binding/message/ack/transaction records | Unacknowledged persistent messages, open transactions, or files still holding live records |
| `data/paging` | Address page files created above paging threshold | Producers outpacing consumers; messages not yet consumed/acked/expired |
| `data/large-messages` | Large payloads stored outside the journal | Large messages or references still exist |
| `data/bindings` | Binding, queue/address metadata | Destinations/subscriptions still exist |

The journal and paging serve two distinct purposes. The journal records durable state of messages and broker operations. Paging spills an address's messages into page files when the address reaches its configured threshold. Deleting page files will not compact the journal; compacting the journal will not drop paged backlog.

### 2.2. ActiveMQ Classic with KahaDB

Classic commonly uses the KahaDB persistence adapter. Inside the KahaDB directory:

- `db-*.log` are journal log segments; a single segment can hold both live and obsolete records.
- `db.data` is the index locating records in the journal; it is not a full duplicate of every message.
- `db.redo` and auxiliary files support writes/recovery depending on version/configuration.
- If `archiveDataLogs` is enabled, segments eligible for cleanup move to the archive directory; growing archive size reflects configured behavior, not necessarily a cleanup failure.

Classic does not use Artemis-style `data/paging`. Space pressure in Classic shows up via KahaDB `StorePercentUsage`, `TempPercentUsage`, queue/topic cursors, memory usage, and producer flow control. Never apply an Artemis paging runbook to delete KahaDB files.

## 3. Diagnose Artemis: Recovery and Journal Compaction

### 3.1. Determine whether recovery finished or stalled in a specific phase

Read logs from process startup and trace milestones in order:

1. Load config, security realm, acceptors/connectors, and storage directories.
2. Open journal, read/replay records, and restore transaction/message references.
3. Load bindings, addresses, queues, and durable subscriptions.
4. Restore paging/large-message state.
5. Start acceptors and report broker ready.

Log messages vary by version; use timestamps and elapsed intervals between milestones rather than relying on one fixed log string. If most time elapses before acceptors start, investigate journal recovery, filesystem latency, and file/record counts. If ports are open yet apps cannot consume, inspect queue/address states, consumer registrations, security, and paging pressure.

Collect in parallel:

```bash
# Linux: filesystem capacity and inodes
df -h
df -i

# Size per data directory; run against the exact instance path
du -sh "$ARTEMIS_INSTANCE/data/journal"
du -sh "$ARTEMIS_INSTANCE/data/paging"
du -sh "$ARTEMIS_INSTANCE/data/large-messages"
du -sh "$ARTEMIS_INSTANCE/data/bindings"

# Block device latency/queue depth (if sysstat is available)
iostat -xz 1
```

Take multiple samples over a sufficient period; a single `du` does not show growth rate. Check both the journal filesystem and paging/large-messages filesystems, as they may reside on separate mounts. `df -i` catches inode exhaustion even when free bytes remain.

If the broker process is alive yet sluggish, collect JVM thread dumps and GC info before restarting:

```bash
jcmd <broker-pid> Thread.print
jcmd <broker-pid> GC.heap_info
```

Look for threads blocked on file I/O, lock contention, long transactions/sessions, GC pauses, or stalled management calls. Never conclude disks are slow solely from low CPU; inspect `await`, `util`, device queue depth, and filesystem latency.

### 3.2. Why hasn't the journal reclaimed space?

Journal files become eligible for reuse/cleanup only when none of their records are still referenced by broker state. Common reasons:

- Persistent messages remain ready, scheduled, or delivering/in-flight; consumers have not ACKed/committed.
- Messages moved to the DLQ without being processed/purged per approved retention. DLQ entries are still persisted messages.
- Topic durable subscriptions hold backlog even when the subscriber is currently offline.
- Open or prepared transactions have neither committed nor rolled back; the broker must retain records for recovery.
- Large messages still hold references from messages/queues; files in `large-messages` are not freed merely because the main queue shrunk.
- Ack/transaction records have not rendered an entire journal file obsolete; a file may retain a few live records even if most records are obsolete.

Inspect each layer:

1. QueueControl: `MessageCount`, `DeliveringCount`, `ScheduledCount`, `ConsumerCount`, `MessagesAdded`, `MessagesAcknowledged`, `MessagesExpired`.
2. AddressControl: address size, page count, page bytes, and message counts as supported by version.
3. Transactions: active/prepared transactions, duration open, and owner/client.
4. DLQ/expiry queues: oldest message age, original address/queue metadata, and growth rate.
5. Durable subscriptions: subscription queue depth, online/offline status, and selectors.

Never use `MessageCount` alone to assume all storage is free. For instance, if ready count is 0 while `DeliveringCount` stays high or a transaction remains uncommitted, data must still remain for recovery.

### 3.3. Compaction is not an instant journal delete command

Artemis manages journal files via append, obsolete-record marking, and compaction when conditions are met. Relevant parameters under `<core>` in `broker.xml` include:

```xml
<core>
    <!-- Journal properties should be benchmarked per workload -->
    <journal-file-size>10M</journal-file-size>
    <journal-min-files>2</journal-min-files>
    <journal-compact-min-files>10</journal-compact-min-files>
    <journal-compact-percentage>30</journal-compact-percentage>
</core>
```

These illustrate the properties; never alter production values without measuring journal write rate, file count, compaction I/O, and recovery duration. Operational meanings:

- `journal-file-size`: journal file size; changing it alters file counts and scan/recovery duration.
- `journal-min-files`: minimum number of files the broker keeps for reuse; therefore, the journal will not shrink to 0 bytes after draining.
- `journal-compact-min-files`: file-count threshold involved in triggering compaction checks.
- `journal-compact-percentage`: live/obsolete ratio threshold governing compaction decisions.

Compaction consumes disk I/O and competes with live traffic. When records stay live due to backlog, durable subscriptions, or open transactions, compacting more aggressively does not fix the cause. Do not lower thresholds just to force disk usage down; doing so can run compaction constantly, raise latency, and worsen recovery/throughput.

### 3.4. Measure paging per address, not just directory totals

An Artemis address may be configured as:

```xml
<address-settings>
    <address-setting match="orders.#">
        <max-size-bytes>104857600</max-size-bytes>
        <page-size-bytes>10485760</page-size-bytes>
        <address-full-policy>PAGE</address-full-policy>
    </address-setting>
</address-settings>
```

This illustrates a 100 MiB address threshold and 10 MiB page size; tune per actual memory budget, disk budget, message size, and throughput. For `address-full-policy`:

| Policy | Behavior when threshold reached | Risk to monitor |
|---|---|---|
| `PAGE` | Pages messages to disk and keeps accepting within disk limits | Paging grows until consumers catch up or filesystem fills |
| `BLOCK` | Broker applies backpressure to producers | Send latency/timeouts propagate upstream |
| `FAIL` | Rejects sends when address is full | Producers must handle explicit errors |
| `DROP` | Discards messages per policy | Business data loss; use only if semantics allow |

When paging grows steadily, take per-address snapshots and compare:

- Producer `MessagesAdded` delta vs. consumer `MessagesAcknowledged` delta in the same window.
- `MessageCount`, `DeliveringCount`, `ScheduledCount`, consumer count, and oldest message age.
- Page count/bytes per address and paging filesystem capacity.
- Consumer processing latency, downstream timeouts, retries/redeliveries, and selector mismatches.

If `MessagesAdded` exceeds ACKs long-term, paging growth reflects a throughput imbalance. If producer rate is low yet paging does not shrink, check non-matching selectors, queues with zero consumers, scheduled messages, open transactions, stuck consumers, or slow disk reads.

**Slow paging shrinkage is not necessarily a cleanup bug.** The broker must read pages, dispatch messages, await ACKs/commits, and update the journal. A page can be freed only once messages/references in that page complete per broker semantics.

## 4. Diagnose ActiveMQ Classic: KahaDB Cleanup and Usage Limits

### 4.1. Why does KahaDB retain `db-*.log`?

KahaDB writes message/transaction records to journal logs, while `db.data` indexes live records. Cleanup can delete or archive a log segment only when the broker determines no live record in that segment is still needed by any queue, durable subscription, or transaction recovery.

Common causes:

- Persistent messages remain in queues, DLQs, or durable topic subscriptions.
- Consumers received messages without ACKing/committing; messages remain in-flight.
- Open transactions or state required for recovery remain.
- Expired messages have not been processed per expiry policy; DLQs holding retry-exhausted messages remain persistent data.
- `archiveDataLogs=true` moves cleaned segments into an archive directory, so total parent directory usage may not drop.
- `db.data` index rebuild or journal replay takes long after an unclean shutdown, slow disk, or excessive segments.

Never delete `db-*.log` manually and never delete `db.data` to "force a rebuild" without verified backups and a version-specific runbook. A segment with an old timestamp can still contain live records. Rebuilding indexes can take long and fixes nothing if the journal still holds backlog.

### 4.2. Check KahaDB configuration

Fragment inside `activemq.xml`:

```xml
<persistenceAdapter>
    <kahaDB
        directory="$ACTIVEMQ_DATA/kahadb"
        journalMaxFileLength="32mb"
        cleanupInterval="30000"
        archiveDataLogs="false"/>
</persistenceAdapter>
```

Attributes:

- `directory`: where KahaDB journal/index live. Verify the actual path from the process and filesystem; never assume it sits on the same mount as broker logs.
- `journalMaxFileLength`: max segment size. Larger segments reduce file counts yet can increase data scanned during recovery; smaller segments raise file counts and metadata operations.
- `cleanupInterval`: cleanup check interval in the units of your Classic version. Changing the interval cannot free segments still holding live records.
- `archiveDataLogs`: when true, archives segments instead of deleting them. Inspect `archiveDirectory` and archive retention policies if enabled.

Do not change `journalMaxFileLength` on a running broker expecting old segments to resize immediately. This setting primarily affects newly created segments; benchmark with representative message sizes, write rates, and recovery times.

### 4.3. Distinguish Store, Temp, and Memory usage

Classic exposes usage via BrokerView/JMX. Inspect together:

| Metric | Meaning | When approaching limit |
|---|---|---|
| `StorePercentUsage` | Persistent store usage (typically KahaDB) | Persistent producers may hit flow control/blocking or fail sends per config |
| `TempPercentUsage` | Temporary store for temp data/cursors | Can block producers/dispatch even while persistent KahaDB has room |
| `MemoryPercentUsage` | Broker memory usage | Cursors may spill to store/temp; producer flow control or dispatch latency rises |
| Queue `QueueSize` | Messages remaining in queue per MBean semantics | Backlog grows when enqueue exceeds dequeue |
| Queue `InFlightCount` | Dispatched messages not yet ACKed | Slow consumers, long transactions, or dropped clients |

Broker-wide limits example:

```xml
<systemUsage>
    <systemUsage>
        <memoryUsage>
            <memoryUsage percentOfJvmHeap="60"/>
        </memoryUsage>
        <storeUsage>
            <storeUsage limit="100 gb"/>
        </storeUsage>
        <tempUsage>
            <tempUsage limit="30 gb"/>
        </tempUsage>
    </systemUsage>
</systemUsage>
```

Limits above are illustrative only. Never set store/temp limits higher than actual filesystem capacity; reserve headroom for logs, indexes, archives, journal growth, OS, and recovery. `memoryUsage` must also leave heap for connections, dispatch, management, and broker internals.

To inspect per-destination cursors, check policy entries and cursor policies. Example:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue=">"
                         producerFlowControl="true"
                         memoryLimit="20mb"
                         cursorMemoryHighWaterMark="70"/>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

`cursorMemoryHighWaterMark` sets the memory percentage threshold before cursors spill more data to storage per destination mechanics. `memoryLimit` on a policy entry sets that destination's memory budget; it does not override broker-wide `systemUsage`. Tune only after identifying which queue builds backlog and which cursor spills.

### 4.4. Read flow control signs

When Store/Temp/Memory usage nears limits, Classic can slow producers via producer flow control. This is intentional backpressure preventing the broker from writing beyond capacity. Signs:

- Producer send latency spikes or sends block.
- Broker logs report usage limit/producer flow control.
- `StorePercentUsage` or `TempPercentUsage` near 100%.
- Enqueue rate drops sharply despite continued upstream demand.
- Consumer dequeue rate does not rise enough to free the store.

If flow control is disabled or misconfigured, the broker can run out of filesystem space. Never disable `producerFlowControl` to "stop blocking"; first verify consumer throughput, disk capacity, and why cursors/stores are not freeing.

## 5. Triage Runbook: Backlog, Journal Retention, or Disk I/O

### 5.1. Capture snapshots across a time window

Take at least two snapshots several minutes apart, in the same timezone and on the same broker node:

| Area | Snapshot fields | How to interpret |
|---|---|---|
| Storage | Byte/file counts for journal, paging, large-message, KahaDB, temp, and archive | Compute growth/shrink rate, verify exact mount |
| Queue | Ready/message count, delivering/in-flight, scheduled, enqueue/dequeue/ACK deltas | Separate unreceived backlog from in-progress work |
| Consumer | Consumer count, processing p95/p99, errors, rollbacks, reconnects | Spot slow consumers, selector mismatches, or downstream errors |
| Transaction | Active/prepared transactions, age, owner/client | Long transactions pin records and message references |
| Disk | IOPS, await, utilization, free bytes, inodes, filesystem errors | Separate throughput imbalance from storage bottlenecks |
| JVM | Heap, GC pauses, thread dumps, CPU | Separate broker GC/locks from I/O waits |

Do not use cumulative `enqueueCount - dequeueCount` since broker start as current backlog if MBean counters reset on restart. Use deltas within one uptime window reconciled against current queue depth.

### 5.2. Root cause and verification matrix

| Symptom | High-probability cause | Next check |
|---|---|---|
| Paging grows, `MessagesAdded` > ACK continuously | Producers outpace consumers | Measure per-address rates, scale/recover consumers, check downstream |
| Paging high, queue holds messages, consumer count = 0 | Consumers disconnected or unauthorized | Client logs, auth/ACL, connectors, deployments |
| Ready count low yet delivering/in-flight high | Consumers receive yet process/ACK slowly | Listener latency, transaction age, blocked downstream |
| Queue count near 0, journal files remain stable | Minimum file pool or scattered live records | Read journal policies, durable subs, transactions, large-message refs |
| Queue count low, journal grows hourly | DLQ, scheduled, durable subscriptions, or another producer | Enumerate all addresses/queues/subscriptions, not just primary queue |
| High disk await, broker threads in I/O wait | Storage latency/IOPS bottleneck | Volume metrics, noisy neighbors, filesystem, storage controller |
| Slow recovery after unclean shutdown | Journal replay/index recovery | Startup log timings, journal segment count, disk read throughput |
| Classic `StorePercentUsage` high, producers block | KahaDB store not reclaimed or low limit | Queue/DLQ/durable refs, open transactions, disk free |
| Classic `TempPercentUsage` high | Cursor/temp spill or temp message buildup | Temp directory, cursor policy, non-persistent traffic |
| Classic archive grows, active KahaDB logs flat | `archiveDataLogs` retaining segments | Archive retention and backup policy |

### 5.3. Find destinations pinning data

Inventory all destinations, not just high-traffic ones:

- Primary queues, retry queues, DLQs, and expiry queues.
- Durable topic subscription queues, including offline subscribers.
- Scheduled/delayed deliveries.
- Internal queues for bridges, cluster redistribution, or application retries.
- Prepared/in-doubt transactions.
- Large messages and associated paging files.

A low-traffic destination holding one old message inside a journal segment can prevent that entire segment from being reclaimed. That is why "the main queue drained" does not mean the entire journal can clean up.

## 6. Safe Recovery Procedure

### 6.1. Before restarting or modifying storage

1. Identify active/backup nodes and HA mechanism (replication vs. shared store). Only one node may own a shared journal at any time.
2. Record broker version, active config, JVM options, storage mounts, and per-directory sizes.
3. Capture logs, thread dumps, GC logs, JMX snapshots, and queue/subscription/transaction inventories.
4. Where feasible, throttle producer ingress via rate limits or controlled pauses; communicate retry budgets and timeouts upstream.
5. Verify disk has enough headroom for recovery/compaction. If the filesystem is nearly full, prioritize expanding the volume or clearing retention-expired logs/archives.
6. Back up per your exact broker/version guide after a clean stop or via consistent snapshots. Never hot-copy individual journal files and assume you have a valid backup.

### 6.2. While the broker is recovering

- Never delete files in `journal`, `paging`, `large-messages`, `bindings`, `kahadb`, or temp store.
- Never start two brokers pointing at the same shared-store directory.
- Never point a new broker instance at an old data directory just to "test starting up."
- Never repeatedly kill the process during active recovery; every unclean stop forces another replay on the next start.
- Monitor log progress, disk reads, I/O wait, and free space periodically. If progress stalls, gather additional evidence before stopping the process.

If the broker cannot start due to a full filesystem, free space in lowest-risk order: expand the filesystem, move/delete retention-expired app logs, or rotate approved archives. Never delete the message store to free space.

### 6.3. Once the broker is ready

1. Verify broker role/HA stability, active acceptors/connectors, and successful client reconnects.
2. Confirm queues/addresses, durable subscriptions, DLQs, expiry, and transaction states remain intact.
3. Re-enable ingress gradually while keeping consumer concurrency within downstream capacity.
4. Monitor producer add rate, consumer ACK rate, backlog age, paging/store usage, and disk latency.
5. Replay DLQs only after fixing root causes, preserving logical event IDs, rate limiting, and verifying idempotency.
6. Observe at least one full representative traffic cycle to ensure paging/store usage does not resume climbing.

## 7. Restore Throughput and Prevent Paging Growth from Returning

### 7.1. Compute producer/consumer delta

Over a time window $T$:

\[
\text{net backlog rate} =
\frac{\Delta \text{messages added} -
\Delta \text{messages acknowledged}}{T}
\]

If persistently positive, backlog keeps growing. If zero while paging fails to shrink, inspect message age, scheduled/in-flight counts, page cleanup semantics, and secondary destinations. If negative, backlog is draining; disk usage may drop gradually because the broker maintains its file pool and compacts conditionally.

Example: producers add 900 msg/s while consumers ACK 650 msg/s for 20 minutes. Backlog grows by roughly 250 msg/s × 1,200 s = 300,000 messages. Raising `max-size-bytes` merely lets backlog consume more memory/disk; it never fixes a throughput imbalance.

### 7.2. Match remediation to the bottleneck

| Bottleneck | Action |
|---|---|
| Slow downstream DB/API | Fix dependency, connection pools, and timeouts; avoid raising consumer concurrency before downstream can handle it |
| Low consumer concurrency | Scale consumers gradually after checking CPU, DB pools, ordering, and partition/queue semantics |
| High consumer rollbacks/retries | Fix payload/dependency bugs, apply backoff and DLQ; avoid retry storms |
| Non-matching selectors | Inspect property names/types/casing and subscription selectors; handle unsupported versions |
| Low disk throughput | Move storage to volumes with adequate IOPS/latency, check filesystems and noisy neighbors |
| Unusually large messages | Shrink payloads, use claim-check/object storage references, review large-message thresholds |
| Producer bursts | Apply rate limits, sane batching, smoothing, and admission control |
| Unused durable subscriptions | Confirm owners, drain/retention, and unsubscribe cleanly via process; never delete bindings manually |

### 7.3. Never raise limits as a default fix

- Raising Artemis `max-size-bytes` can delay paging or push more backlog onto disk before failing later.
- Switching `address-full-policy` from `BLOCK` to `PAGE` removes producer backpressure while letting paging grow unchecked.
- Raising Classic `storeUsage`/`tempUsage` beyond volume capacity only postpones filesystem exhaustion.
- Disabling producer flow control turns a backpressure incident into disk exhaustion.
- Increasing journal file size or lowering compaction thresholds does not eliminate live records.

Adjust limits only from a capacity model covering peak ingress, peak outage duration, average/p99 message size, consumer drain rate, replication/backup overhead, disk reserve, and recovery time.

## 8. Dashboards, Alerts, and Stability Criteria

### 8.1. Track storage usage by area and growth rate

Dashboards should separate panels for:

- Artemis: journal bytes/file count, per-address paging bytes/pages, large-message bytes, binding counts, disk free/inodes.
- Classic: KahaDB active log bytes/counts, archive bytes, `StorePercentUsage`, `TempPercentUsage`, `MemoryPercentUsage`.
- Queue/address: ready count, delivering/in-flight, scheduled, enqueue/add, dequeue/ACK, oldest message age, and consumer count.
- Runtime: startup/recovery duration, JVM heap/GC pauses, disk read/write latency, IOPS, and filesystem errors.

Never sum metrics from both primary and backup if both expose management data. Tag node/role, identify the active owner, and compute rates solely on the broker serving live traffic.

Prometheus metric names depend on exporters/plugins and broker versions. Standardize dashboard mappings, e.g.:

| Logical metric | Source | Purpose |
|---|---|---|
| `broker_storage_bytes` (`area=journal`) | Filesystem/exporter | Journal growth |
| `broker_storage_bytes` (`area=paging`) | Filesystem + address management | Paging growth |
| `broker_address_messages_added_total` | Address/queue management | Producer rate |
| `broker_queue_messages_acknowledged_total` | Queue management | Consumer completion rate |
| `broker_queue_delivering` | Queue management | In-flight backlog |
| `broker_address_pages` | Artemis AddressControl | Active page count |
| `broker_store_percent_usage` | Classic BrokerView/JMX | Persistent store pressure |
| `broker_temp_percent_usage` | Classic BrokerView/JMX | Temporary store pressure |

These names are an **illustrative internal metric schema**, not guaranteed default names from Artemis/Classic exporters. Map exact JMX/management attributes for your deployed broker version.

### 8.2. Alert on growth rate and sustained duration

Trigger alerts on trends rather than single-point snapshots:

| Alert | Suggested condition | Severity |
|---|---|---|
| Low disk reserve | Filesystem free < 20% for 10 min; critical < 10% | Warning/Critical |
| Inode exhaustion | Inodes free < 15% | Warning |
| Sustained paging growth | Paging bytes rise for 10–15 min while ACK rate trails add rate | Warning |
| Backlog age exceeds SLA | Oldest message age breaches event type deadline | Business-critical |
| Classic store/temp pressure | Store or Temp usage > 85% warning, > 95% critical | Warning/Critical |
| Abnormal recovery | Startup-to-ready exceeds baseline repeatedly | Warning |
| Consumer unable to drain | Consumer count = 0 or ACK rate = 0 while backlog > 0 | Critical |
| Long-lived transactions | Active/prepared transaction age exceeds operational threshold | Warning/Critical |

The 20/10/85/95% thresholds are starting points for tuning, not universal values for every volume. Include sustained duration and minimum traffic thresholds to avoid paging on short bursts. On sustained paging alerts, attach address, producer/ACK rates, oldest age, and free disk so responders know what action to take.

### 8.3. Runbook by disk-pressure severity

**Warning (healthy disk reserve remains):**

1. Identify which address/queue or KahaDB destination drives growth.
2. Inspect producer/ACK rates, consumer health, and downstream latency.
3. Smooth bursts, restore consumers, or fix selector mismatches.
4. Watch the paging/store slope after adjustments.

**Critical (low disk reserve or I/O errors beginning):**

1. Trigger incident response and notify producer/consumer owners.
2. Apply controlled ingress throttling/pausing; prioritize keeping the broker able to write journal records and ACKs.
3. Expand the volume or add approved capacity.
4. Clean only non-message-store logs/archives past retention.
5. If restart is unavoidable, verify HA ownership and backup/recovery plans before acting.

Never purge DLQs or business queues just to reclaim disk without data-owner approval. Purging destroys evidence and replayable data, and uncoordinated purges do not guarantee immediate journal reclamation.

## 9. Real-World Scenario: Paging Grows After Deploying a New Consumer

An Artemis system receives 700 msg/s on average. After deploying a new consumer release, dashboards report:

| Metric | Before deploy | After deploy |
|---|---:|---:|
| Producer add rate | 700 msg/s | 700 msg/s |
| Consumer ACK rate | 680 msg/s | 420 msg/s |
| Consumer p99 | 180 ms | 950 ms |
| `orders.#` paging | 2 GiB steady | Growing 4 GiB/hour |
| Disk free | 42% | 31% and falling |

Investigation reveals the new consumer added a synchronous API call inside the message-processing transaction; that API has high p99 latency and timeout retries. Messages still dispatch, yet transactions commit slowly, `DeliveringCount` rises, and ACK rate drops. The journal grows due to live message/reference and transaction records; paging grows because producers keep adding messages.

Remediation sequence:

1. Rate-limit producers at a level agreed with the business owner to stop disk from reaching critical.
2. Roll back the consumer to the prior release or remove the synchronous call from the critical path after confirming semantics.
3. Move secondary side effects to idempotent event/async workflows; keep DB/JMS transactions short with bounded timeouts.
4. Scale consumers carefully while watching p99 and ACK rate; never exceed connection pool/downstream capacity.
5. Once ACK rate exceeds add rate, watch paging bytes fall and backlog age return within SLA.
6. The journal still keeps its minimum file pool after draining; confirm usage stabilizes without manual file deletion.

For the same failure on Classic, monitor `StorePercentUsage`/`TempPercentUsage`, `QueueSize`, `InFlightCount`, producer flow control, and KahaDB log growth. Do not look for Artemis's `data/paging` directory in Classic.

## 10. Actions That Make Incidents Worse

| Action | Why it is dangerous | Alternative |
|---|---|---|
| Deleting journal/KahaDB files while broker stopped | Can destroy live records or corrupt indexes/recovery | Take consistent backup, trace references, follow version-specific recovery |
| Deleting the entire paging directory | Loses paged messages | Drain/ACK/expire per policy and verify address state |
| Deleting `large-messages` because queue count is low | References may still exist in other queues/transactions | Trace message references and handle through broker |
| Repeatedly restarting during slow recovery | Causes more unclean shutdowns and repeats journal replay | Watch progress/I/O, take thread dumps, then decide once |
| Running active and backup on the same shared store | Corruption/lock contention and split-brain | Verify ownership/fencing per HA design |
| Setting store/temp limits above disk size | Only delays filesystem exhaustion | Capacity planning and restoring consumer throughput |
| Disabling flow control | Producers can fill disk without bound | Rate limits, backpressure, and admission control |
| Purging DLQ to free the journal | Loses audit/replay data; does not guarantee instant segment cleanup | Triage, replay/retention with owner |
| Enabling `archiveDataLogs` without retention | Active KahaDB shrinks while archive grows unchecked | Monitor archive separately and enforce backup/retention lifecycle |

## 11. Incident Closure Checklist

- [ ] Exact broker product/version and storage adapter identified.
- [ ] Journal, paging, large-messages, bindings, KahaDB, temp, and archives clearly distinguished.
- [ ] At least two snapshots captured to calculate growth/drain slopes.
- [ ] Destinations/subscriptions/transactions pinning message references identified.
- [ ] Producer add rate, consumer ACK rate, in-flight, and oldest message age compared.
- [ ] Disk bytes, inodes, IOPS, latency, filesystem errors, and JVM GC/thread states checked.
- [ ] HA active owner verified; no two brokers share a live journal.
- [ ] Consumers/downstream recovered or ingress throttled so backlog drains.
- [ ] Paging/store slope verified flat or falling with safe disk reserve.
- [ ] Queues, DLQs, durable subscriptions, transactions, and large-message state verified intact.
- [ ] Configuration changes, backups, audits, and retention/replay plans documented.

**Conclusion:** Slow recovery, unreclaimed journal space, and paging growth are three signals that must be analyzed alongside queue references, transaction state, consumer ACK rates, and disk I/O. Artemis journal/paging and Classic KahaDB/cursors use different storage mechanisms, so apply the right metrics and runbook for each broker. Preserving the message store, restoring drain capacity, controlling ingress, and verifying storage slopes afterward returns the broker to stability without losing data.
