# Memory, Store, Temp, Paging, Journal, and Disk Space

> **Chapter:** Monitoring  
> **Scope:** Monitoring and controlling memory, persistent store, temporary store, paging, journal, and filesystem capacity for **Apache ActiveMQ Classic** and **ActiveMQ Artemis**. Focuses on relationships between resource limits, saturation signals, how to measure them, and runbooks when a broker nears RAM or disk exhaustion. Snippets are illustrative lab configurations; verify broker version, JVM, storage, and topology before applying in production.

## 1. Why look at multiple resource layers?

A broker can report nearly empty queues while the JVM still consumes high heap; or heap can remain low while the volume holding KahaDB is nearly full. Another broker may continue accepting messages via **paging** under high memory pressure, while latency spikes from disk reads/writes. These phenomena reflect **distinct resource layers**, not contradictions.

| Layer | Operational question | Symptoms |
|---|---|---|
| **JVM heap** | Are Java objects and message metadata occupying too much heap? | Old-gen climbing, long GC pauses |
| **Native/direct memory and RSS** | Are JVM/networking libraries exceeding container/host limits? | RSS climbing even when heap used is low |
| **Broker memory budget** | Is the broker hitting memory usage/address limits? | Classic `MemoryPercentUsage`; Artemis global/address pressure |
| **Persistent store** | How much space do persistent messages and metadata occupy? | Classic `StorePercentUsage`; large KahaDB journal |
| **Temporary store** | Must non-persistent data spill temporarily under memory/cursor pressure? | Classic `TempPercentUsage` rising |
| **Paging** | Has Artemis moved an address's messages to page files? | Rising page count/bytes, higher disk I/O |
| **Journal** | How are durable records, ACKs, and transactions written/reclaimed? | Journal file count, I/O latency |
| **Filesystem** | How many bytes/inodes remain on the volume and is I/O keeping up? | Low disk free, write latency/errors |

**Never use one percentage to represent everything.** `MemoryPercentUsage` is not host RAM percentage; `StorePercentUsage` is not free disk percentage; Artemis paging is not the journal; Classic `TempPercentUsage` is not the count of JMS `TemporaryQueue`s.

```mermaid
flowchart TB
    P["Producer / Consumer"] --> M["Broker memory budget"]
    M -->|Persistent message| S["Persistent store / journal"]
    M -->|Non-persistent overflow (Classic)| T["Temporary store"]
    M -->|Address memory threshold (Artemis)| G["Paging files"]
    S --> D["Filesystem / volume"]
    T --> D
    G --> D
    S --> J["Index, ACK, transaction metadata"]
    M --> H["JVM heap + native/direct + OS RSS"]
```

Monitoring aims to detect the **cause and depletion rate** early enough to throttle ingress, increase consumer capacity, or expand storage. Never wait until the broker runs out of disk; once a filesystem fills up, the broker may fail to write journals, page files, logs, or recovery metadata.

## 2. Distinguish concepts often lumped together as disk usage

### 2.1 Memory usage is not heap usage

**Heap used** is the Java memory currently occupied by objects. **Broker memory usage** is a logical counter/limit managed by the broker for messages and related structures. The broker may compute it from message sizes or metadata estimates, so this value **does not necessarily equal** JVM heap used.

Beyond heap, there is also:

- **Direct/native memory:** network buffers, NIO/Netty, and native libraries.
- **Thread stacks:** thread count and stack size.
- **Metaspace/code cache:** class metadata and JIT-compiled code.
- **OS page cache:** filesystem cache for journal/page I/O.
- **Container memory accounting:** RSS/cgroup can hit limits before heap reaches `-Xmx`.

Therefore, a broker reporting 65% memory budget while process RSS nears the cgroup limit still risks OOMKill. Conversely, high heap alone does not prove the broker holds too many messages; inspect GC, live set, queues/cursors, and consumer progress.

### 2.2 Persistent store, temporary store, and temporary destinations are three different things

| Concept | Classic | Artemis |
|---|---|---|
| Persistent message storage | KahaDB/JDBC or configured persistence adapter | Journal and persistent store structures |
| Temporary storage under memory/cursor pressure | `tempUsage`, often tied to spilling non-persistent messages | No 1:1 `tempUsage` counter; monitor address memory/paging and queue lifecycle |
| JMS temporary destinations | `TemporaryQueue`/`TemporaryTopic` scoped to connection lifetime | Temporary queues/addresses per Artemis semantics and client |

**`tempUsage` in Classic does not mean the count of TemporaryQueues.** A broker may have zero temporary destinations yet still see temp store grow as non-persistent messages spill under cursor/memory policies. Conversely, having temporary queues does not mean all of their messages reside in `tempUsage`.

### 2.3 Journal, paging, and large-message stores do not replace one another

- **Journal:** durably records state changes such as enqueues, ACKs, transactions, and broker metadata.
- **Paging (Artemis):** writes an address's messages to page files when memory thresholds/policies trigger; the broker still manages them as pending messages, not deleted ones.
- **Large-message storage (Artemis):** stores oversized payloads via a dedicated mechanism once messages exceed the large-message threshold; does not imply the address is paging.
- **KahaDB journal (Classic):** `db-N.log` segments hold append-only records; an ACK logically invalidates a record without immediately reclaiming its bytes.

One message can touch multiple store structures; **never sum directory sizes as if every message lives in only one file**. Journal disk size also does not equal exact queue backlog.

## 3. ActiveMQ Classic: memory, store, and temp usage

### 3.1 Three key Usage Managers

Classic uses `SystemUsage` to bound broker resources. Illustrative configuration in `activemq.xml`:

```xml
<!-- Snippet inside existing Classic <broker> configuration. -->
<systemUsage>
    <systemUsage>
        <memoryUsage>
            <memoryUsage limit="512 mb"/>
        </memoryUsage>
        <storeUsage>
            <storeUsage limit="80 gb"/>
        </storeUsage>
        <tempUsage>
            <tempUsage limit="20 gb"/>
        </tempUsage>
    </systemUsage>
</systemUsage>
```

These limits are **example values only**, not recommended sizing. Tune them for heap, volume capacity, broker count, message types, ingress rate, and consumer throughput.

| Component | What it monitors | When near the limit |
|---|---|---|
| `memoryUsage` | Logical broker memory used by messages/cursors and related structures | Producer flow control may block sends; broker faces heap pressure |
| `storeUsage` | Persistent store capacity managed by the broker | Persistent producers may block/fail depending on flow control and config |
| `tempUsage` | Temporary store capacity | Non-persistent messages may block/fail when temp usage exhausts |

`limit` is a **broker-enforced threshold**, not an OS-enforced filesystem quota. For example, `storeUsage limit="80 gb"` does not guarantee an 80 GB volume is sufficient: journals/indexes/logs/backups and overhead can fill the volume sooner.

### 3.2 Persistent messages still consume memory

`DeliveryMode.PERSISTENT` requires the broker to store messages per persistence policy, yet the broker still needs metadata, cursors/references, and buffers to dispatch them. Thus:

- Persistent messages can increase **store usage** while simultaneously contributing to memory usage.
- When consumers are slow, pending messages accumulate; store grows with persistent data, and memory/cursors face pressure depending on cursor strategy.
- An ACK does not delete journal segments immediately; KahaDB reclamation depends on segments losing all live references.
- If producers outpace consumers over long periods, simply raising `storeUsage` limit only **delays** saturation without fixing the throughput gap.

### 3.3 Non-persistent messages and `tempUsage`

Non-persistent messages are typically kept in memory/cursors per policy; when the broker needs to spill data to temporary storage, `tempUsage` is the limit to watch. Exact behavior depends on destination cursors, policies, consumers, broker version, and message sizes. Never assume every non-persistent message writes to temp store immediately on send.

Two common risk patterns:

1. **High memory, low temp:** the broker still holds many messages/references in memory or cursors haven't needed to spill yet.
2. **High temp:** non-persistent messages are spilling to disk because consumers cannot keep up or temp store is not freed fast enough.

Non-persistent messages do not carry the same restart guarantees as persistent ones. If the broker stops abnormally, non-persistent data can be lost; **temp store does not turn non-persistent into durable**.

### 3.4 Producer flow control and destination memory limits

Classic can apply per-destination policies:

```xml
<!-- Example policy entry for lab queues; merge into existing destinationPolicy. -->
<policyEntry queue="lab.monitor.>"
             producerFlowControl="true"
             memoryLimit="64 mb"/>
```

`producerFlowControl` lets the broker throttle producers when resource usage exceeds thresholds; `memoryLimit` caps memory for matching destinations per policy. In real environments, verify how policies match queues alongside broker-wide `SystemUsage`. Never insert duplicate-pattern entries into an existing policy map without understanding policy selection.

When flow control engages, producers can **block inside `send()`**, stalling application threads. Without send timeouts or upstream HTTP/API backpressure, upstream thread pools can exhaust. Track:

- `send()` latency and blocked/timed-out send counts.
- Queue pending/in-flight and enqueue/dequeue rates.
- Broker and destination memory/store/temp usage.
- Thread pools and request latency in producer services.

Never disable producer flow control just to “stop blocking” when store/disk lacks capacity; doing so can turn an early warning into disk full or OOM.

### 3.5 KahaDB journal and disk space

In Classic using KahaDB, the data directory typically holds journal segments like `db-*.log` plus indexes/metadata. Persistent messages, ACKs, and transactions append to the journal; a segment becomes eligible for reclamation only when no live data remains referenced in it. Therefore:

- `StorePercentUsage` can drop slower than queue depth after consumers drain.
- Journal file count may stay steady even when the main queue is empty because the active segment, other destinations, or open ACKs/transactions/subscriptions still hold references.
- `du` on the KahaDB directory and `StorePercentUsage` need not match identically.
- Never manually delete `db-N.log` files or indexes to force the broker to shrink disk usage.

Reference KahaDB configuration:

```xml
<!-- Use only if the broker runs KahaDB; do not apply to Artemis. -->
<persistenceAdapter>
    <kahaDB directory="/var/lib/activemq/data/kahadb"
            journalMaxFileLength="32mb"
            checkpointInterval="5000"
            cleanupInterval="30000"/>
</persistenceAdapter>
```

`journalMaxFileLength` controls the target size of new segments; `checkpointInterval` and `cleanupInterval` govern checkpoint/cleanup cadence depending on version. They are **not** total store size caps. When disk grows, look for backlogs, in-flight messages, durable subscriptions, DLQs, and unresolved transactions.

## 4. ActiveMQ Artemis: global memory, address size, and paging

### 4.1 Two levels of memory pressure

Artemis can control memory via:

- **Broker-wide global max size:** bounds total message memory managed by the broker.
- **Address-level max size:** bounds memory per address so one traffic stream cannot starve others.

Example snippet inside `<core>` of `broker.xml`:

```xml
<core>
    <!-- Global message memory limit for the broker: e.g., 512 MiB. -->
    <global-max-size>536870912</global-max-size>

    <address-settings>
        <address-setting match="lab.#">
            <max-size-bytes>67108864</max-size-bytes>
            <page-size-bytes>10485760</page-size-bytes>
            <address-full-policy>PAGE</address-full-policy>
        </address-setting>
    </address-settings>
</core>
```

`global-max-size` and `max-size-bytes` are memory/address management thresholds, **not** filesystem capacity limits. `page-size-bytes` sets page file size per address configuration; choose it to fit message sizes and storage throughput. The 64 MiB address limit and 10 MiB page size above are illustrative only; benchmark real sizing.

### 4.2 Address full policy dictates how the broker reacts

| `address-full-policy` | Behavior | Best suited when | Risks |
|---|---|---|---|
| `PAGE` | Moves messages to paging store once address hits memory threshold | You want to keep accepting messages and have disk capacity | Higher disk I/O; sustained backlog can still fill the volume |
| `BLOCK` | Blocks producers sending to the address until capacity frees up | You prefer backpressure over unbounded backlog growth | Producer threads may block; upstream pools exhaust without timeouts |
| `FAIL` | Rejects sends when the address is full | You want explicit errors so apps can retry/shed load | Producers must handle exceptions and retry with backoff |
| `DROP` | Drops new messages per policy when address is full | Only when data loss is explicitly acceptable | Message loss; never use for business-critical streams |

**`PAGE` is not “infinite storage.”** It shifts pressure from memory to disk; if producers continue outpacing consumers, the paging store keeps growing until disk or another limit is hit. **`BLOCK` does not shrink the backlog**; it halts ingress so consumers can catch up. **`FAIL`** surfaces errors to applications; **`DROP`** loses data and requires explicit business approval.

### 4.3 Paging is not the journal

Artemis typically separates data directories by role depending on instance configuration:

| Directory | Primary contents | What to monitor |
|---|---|---|
| `journal` | Journal records for persistent messages, transactions, and broker state | File count, size, I/O latency, recovery/compaction |
| `bindings` | Address/queue/binding metadata | Destination count and metadata growth |
| `paging` | Page files holding messages for paging addresses | Page count/bytes, oldest page, depaging rate |
| `large-messages` | Large payloads stored via large-message mechanism | File count/size and post-ACK cleanup |

A paged message **is still a pending message requiring processing**, not reclaimed journal space. As consumers progress and the broker depages, page files are freed once no longer needed. If an address builds a large backlog, page count can climb even if individual queue counts look moderate.

### 4.4 Large messages are not paging

Large message payloads can be stored separately in the large-message store per Artemis configuration/thresholds. When investigating disk growth:

- Measure `large-messages` and `paging` directories separately.
- Check consumer ACKs/transactions and messages still holding references.
- Do not assume deleting a queue makes payload files vanish instantly; the broker completes cleanup according to lifecycle rules.
- Cap message sizes and payloads at producers/APIs; never use broker disk as an unbounded attachment store.

### 4.5 Temporary queues in Artemis have no Classic-equivalent `tempUsage`

Artemis does not use Classic's trio of Usage Managers with the same names/semantics. Temporary queue messages are still governed by memory, address policies, paging, and queue/address lifecycles. When an application creates many temporary reply queues:

- Monitor active queue/address, consumer, and subscription counts.
- Monitor address size, page count, and disk usage.
- Close consumers/destinations cleanly per lifecycle and prevent temporary destination leaks.
- Distinguish metadata growth from too many queues versus paged message payloads.

Do not map Classic `TempPercentUsage` onto an imaginary Artemis metric. Use Artemis's own metrics for addresses, queues, paging, and filesystems.

## 5. Which metrics should be collected?

### 5.1 JVM and operating system

| Metric | Why it is needed | Warning signs |
|---|---|---|
| Heap used/committed/max | Track Java objects and GC | Old-gen climbing steadily after each drain cycle |
| GC pause/time/count | Spot broker slowdowns caused by garbage collection | Long pauses, frequent Full GCs |
| Process RSS | Actual total resident memory | Approaching cgroup/host limit even with spare heap |
| Direct/native memory | Network buffers, allocators, native libs | Climbing out of proportion to heap |
| Thread count | Consumers, transports, schedulers, management | Steadily growing or heavily blocked threads |
| CPU usage/load | Detect CPU-bound brokers | High CPU from GC, journaling, or TLS crypto |
| Disk free bytes + percent | Catch volumes nearing exhaustion | Steady decline in free bytes |
| Inode/file count | Catch accumulation of many small page/log files | Inodes exhausted despite free bytes remaining |
| Disk latency/IOPS/queue depth | Journal/page I/O health | Rising latency, growing write queue |
| Filesystem errors | Read-only remounts, permissions, I/O failures | Broker unable to write journals/pages/logs |

Inside containers, read memory limits and usage from the **cgroup/container runtime**, not just host `free -m`. A JVM with `-Xmx` 4 GiB can still be OOMKilled if RSS plus native memory exceeds the container memory limit.

### 5.2 ActiveMQ Classic: JMX BrokerView and DestinationView

When JMX is enabled and properly secured, Classic BrokerView typically provides:

| Broker attribute | Meaning |
|---|---|
| `MemoryPercentUsage` | Percentage of broker memory usage manager consumed |
| `StorePercentUsage` | Percentage of persistent store usage manager consumed |
| `TempPercentUsage` | Percentage of temporary usage manager consumed |
| `CurrentConnectionsCount` | Current active connections |
| `TotalMessageCount` | Total messages per broker view; verify version semantics |

Destination/Queue MBeans provide values such as `QueueSize`, `EnqueueCount`, `DequeueCount`, and `InFlightCount`. Read simultaneously:

- Broker-level memory/store/temp percentages.
- Destination-level pending/in-flight/enqueue/dequeue.
- KahaDB directory size, segment count, and free disk space.
- Producer send latency and consumer processing/ACK rates.

`MemoryPercentUsage` **is not JVM heap percentage**. If the usage manager climbs while heap stays flat, inspect backlogs/cursors; if heap/RSS climbs while the usage manager stays flat, inspect threads, caches, buffers, leaks, or external software.

JMX can carry administrative privileges and sensitive operational data. Expose it only on management networks with proper authentication/authorization/TLS, and never bind JMX ports publicly.

### 5.3 Artemis: address/queue management and paging

Artemis provides management APIs/JMX/console and metrics plugins depending on version. Key metrics to monitor:

| Target | Metrics/attributes to inspect |
|---|---|
| Broker | Global memory limit/usage, active connections, HA/disk state |
| Address | Address size, message count, page count, bytes/page |
| Queue | Message count, delivering count, consumer count, messages added/acknowledged |
| Paging | Page count/bytes, depage progress, and paging addresses |
| Journal | File count/size, I/O latency, recovery/compaction events |
| Large messages | Retained file count/bytes and cleanup rate |

Attribute and exporter metric names vary by version and management interface. When building dashboards, **identify the exact metric source and units** (bytes, count, percent); never use a single homemade `disk_usage` metric for both address memory and filesystem usage.

### 5.4 Metrics must include a time dimension

A snapshot of `StorePercentUsage=75%` is not enough to forecast exhaustion. Compute the growth rate:

```text
growth_rate = (usage_now - usage_before) / elapsed_seconds
time_to_limit = (configured_limit - usage_now) / growth_rate
filesystem_time_to_full = free_bytes / positive_disk_growth_rate
```

Apply these formulas only when growth rate is positive over a representative window; for cyclical traffic, compare matching hours of the day and use percentiles/trends. Forecasts must also subtract a **safety reserve** for journal rotation, broker restarts, compaction, backups, and traffic variance. When growth rate is zero or negative, do not report “infinite” as a guarantee.

## 6. Interpreting symptoms and relationships between metrics

| Combined observation | Possible cause | Next check |
|---|---|---|
| High heap + high memory usage + rising queue pending | Slow consumers, large messages, high prefetch/in-flight | Consumer rate, handler latency, GC, queue cursors |
| Low heap + high RSS | Direct/native memory, thread stacks, page cache, or cgroup accounting | Native memory tracking, thread count, container limit |
| Classic high StorePercentUsage + large KahaDB | Persistent backlog, DLQ/durable subscriptions, live transactions/references | Queue/topic pending, in-flight, DLQ, KahaDB growth |
| Classic high TempPercentUsage | Non-persistent messages spilling to temporary store | Cursor policy, consumer lag, temp volume |
| Artemis address paging rising + high disk I/O | Producers faster than consumers, address reached max-size-bytes | Page count/bytes, depage rate, consumer count |
| Large Artemis journal yet low paging | Persistent records/ACKs/transactions or un-GC'd segments | Journal cleanup/compaction, transactions, other addresses |
| Low disk free yet low broker usage | Logs, archives, backups, snapshots, or another volume consuming disk | Check exact mount, per-directory usage, inodes |
| Rising producer send latency alongside usage near limit | Flow control/`BLOCK` or disk I/O bottleneck | Send timeouts, broker logs, consumer progress |
| QueueSize drops yet journal does not shrink | Segments still hold other records or aren't eligible for GC | Other destinations, durable subscriptions, transactions |
| OOMKill despite low store usage | Insufficient JVM/native/container memory | Heap/RSS/cgroup/GC/direct memory |

**A chart without context can lead to harmful tuning.** For example, lowering Classic `memoryUsage` triggers flow control earlier without solving a full store; raising Artemis `global-max-size` delays paging while reducing OS RAM headroom and increasing OOM risk.

### 6.1 Backlog growth matters more than a single queue depth

Track rates:

```text
ingress_rate = messages_enqueued / second
egress_rate  = messages_acknowledged / second
backlog_growth = ingress_rate - egress_rate
```

When `backlog_growth` remains positive continuously, queues/stores/pages will grow. Raising disk limits only buys time before exhaustion. Fix the root cause: consumer capacity, downstream DB latency, poison message/redelivery loops, message sizes, producer bursts, or missing rate limits.

### 6.2 Pair bytes with message counts

10,000 messages of 1 KiB are completely different from 10,000 messages of 1 MiB. Dashboards should include:

- Message count and bytes/estimated address size.
- Payload size percentiles and large-message count/bytes.
- Pending/in-flight counts and oldest message age.
- Enqueue/dequeue/ACK rates and redelivery/DLQ rates.
- Memory/store/temp/page/journal/filesystem usage.

When payloads bloat due to schema changes or attachments, message counts can stay flat while disk consumption spikes. Enforce body size limits and consider storing large files in object storage, passing only an authorized reference in the message.

## 7. Alerting and operational thresholds

### 7.1 Multi-tiered alert design

| Level | Example condition | Response |
|---|---|---|
| **Info** | Usage climbs during peak hours while backlog remains stable | Record baseline and trend |
| **Warning** | A usage manager/address exceeds warning threshold persistently; positive disk growth | Check consumer lag, forecast time-to-limit |
| **Critical** | Usage near limit, low free filesystem bytes, or time-to-full shorter than incident response time | Throttle ingress, safely scale consumers/capacity |
| **Emergency** | Disk read-only/full, broker write failures, OOMKill, or HA/store error | Trigger incident runbook, preserve store, avoid restart loops |

No single 70/85/95% threshold fits all brokers. Choose thresholds using **safety reserve**, peak growth rate, disk provisioning lead time, and time needed for consumers to drain. Percentages are a useful signal, always paired with **absolute free bytes** and **time-to-exhaustion**.

### 7.2 Hysteresis and sustained duration

Never fire a critical alert from a single scrape crossing a threshold. For example: warn after exceeding the warning threshold for 5 minutes continuously; escalate to critical after exceeding a higher threshold for 2 minutes or when time-to-full drops below response time. Use a lower clear threshold than trigger threshold to avoid alert flapping.

Logic example:

```text
WARNING:
  store_percent > warning_threshold for 5m
  OR disk_free_bytes < warning_free_bytes for 5m

CRITICAL:
  store_percent > critical_threshold for 2m
  OR filesystem_time_to_full < response_time
  OR filesystem_free_bytes < emergency_reserve
```

Thresholds and windows must be calibrated to workload, volume size, and SLA. Broker memory alerts must accompany heap/RSS/GC metrics to distinguish broker usage pressure from JVM/container pressure.

### 7.3 Dashboards by broker, address, and filesystem

**Broker overview:** heap/RSS/GC, memory/store/temp or global memory, connections, send latency, free disk, journal/paging trends.

**Destination/address:** queue count, message count/bytes, in-flight/delivering, consumer count, oldest message age, page count, enqueue/dequeue/ACK.

**Storage:** mount paths, journal/bindings/paging/large-message directories, free bytes/inodes, I/O latency, errors, and growth rate.

Never collapse all brokers in a cluster into a single average. One node or address can near exhaustion while the cluster average looks low.

## 8. Runbook when memory or disk nears capacity

### 8.1 Step 1 — identify which resource layer is actually saturated

Record:

1. Broker product/version, node, JVM options, container memory limit.
2. Heap used/max, GC pauses, process RSS, direct/native memory if available.
3. Classic memory/store/temp usage or Artemis global/address/page metrics.
4. Queue/address pending, in-flight/delivering, consumer count, oldest message age.
5. Exact filesystem mounts for journal, paging, temp, and large-message paths; free bytes/inodes and I/O latency.
6. Broker logs, producer send latency, consumer ACK rate, DLQ, and transaction states.

Do not conclude “disk full” solely from 100% store usage; nor conclude “heap leak” solely from rising process RSS.

### 8.2 Step 2 — throttle ingress in a controlled manner

- Apply rate limiting/backpressure at producers or upstream APIs.
- Smooth bursts and prioritize traffic by business criticality if supported by design.
- On Classic, keep producer flow control enabled if store/temp is exhausting; handle blocked producers via timeouts and upstream backpressure.
- On Artemis `BLOCK`, ensure producers have timeouts so thread pools don't exhaust; on `PAGE`, watch disk growth; on `FAIL`, retry with backoff; never enable `DROP` without explicit business approval for message loss.

Never raise all memory/store/temp limits simultaneously just to “keep the broker running.” Doing so can escalate the problem into an OOM or a full filesystem that is far harder to recover.

### 8.3 Step 3 — restore consumption capacity

Inspect consumers:

- Is a downstream DB/API slow or timing out?
- Is a poison message causing a rollback/redelivery loop?
- Did consumers disconnect or lack concurrency?
- Is prefetch too large, leaving many in-flight messages unprocessed?
- Is a queue/topic/durable subscription missing an owner?
- Are DLQs or expiry destinations accumulating?

Scale consumers only when downstream systems have headroom and processing is idempotent. Adding consumers to an overloaded DB makes matters worse. For key-ordered streams, never increase concurrency in ways that break ordering contracts.

### 8.4 Step 4 — handle storage safely

When a filesystem nears exhaustion:

1. Verify which volume and directory consumes disk; distinguish journals, paging, large messages, archives, logs, and backups.
2. Provision extra volume space or expand the filesystem per infrastructure procedures if needed.
3. Drain backlogs via approved consumer/retention/DLQ workflows.
4. Allow the broker to complete lifecycle cleanup/depaging/large-message cleanup.
5. Re-measure free disk and store/page metrics over several cycles.

**Never manually delete** KahaDB `db-N.log` files, Artemis journals, paging files, bindings, or large-message files while the broker uses them. Never delete indexes for a “quick rebuild.” If migrating stores, follow a clean broker shutdown, consistent backup, and verified restore procedure.

### 8.5 Step 5 — verify recovery

- Usage stops climbing uncontrollably.
- Producer send latency and consumer ACK rate return to target ranges.
- Queue/address backlog shrinks or stabilizes within SLA.
- No unexpected spikes in DLQ/expired/duplicates.
- Filesystem free bytes/inodes maintain a safety reserve.
- Broker logs show no write errors, OOMs, or journal recovery warnings.
- In HA setups, backups/replicas and peer nodes remain healthy; never sacrifice failover capability to fix disk on one node.

## 9. Classic Lab: generating persistent/non-persistent backlogs and observing usage

This lab uses **ActiveMQ Classic 5.x, Java 17, Gradle 8.x, and `javax.jms`**. Run against a dedicated lab broker with queue `lab.monitor.resources` pre-created or auto-creatable. Never use production, and never build large backlogs on shared volumes.

### 9.1 Resource limits configuration for the lab broker

In Classic's `activemq.xml`, merge these snippets into your existing configuration:

```xml
<systemUsage>
    <systemUsage>
        <memoryUsage>
            <memoryUsage limit="64 mb"/>
        </memoryUsage>
        <storeUsage>
            <storeUsage limit="2 gb"/>
        </storeUsage>
        <tempUsage>
            <tempUsage limit="1 gb"/>
        </tempUsage>
    </systemUsage>
</systemUsage>

<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue="lab.monitor.>"
                         producerFlowControl="true"
                         memoryLimit="16 mb"/>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

This is an **illustrative policy map**. If the broker already has a `destinationPolicy`, merge the entry into the appropriate map rather than adding duplicate elements. Small limits let the lab surface pressure early while still maintaining enough RAM/disk headroom. Observing `tempUsage` requires non-persistent workloads and actual cursor/storage spill; a few tiny messages may not raise temp store usage.

### 9.2 Gradle project

`settings.gradle`:

```groovy
rootProject.name = 'classic-resource-probe'
```

`build.gradle`:

```groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.apache.activemq:activemq-client:5.18.3'
    runtimeOnly 'org.slf4j:slf4j-simple:1.7.36'
}

application {
    mainClass = 'lab.ResourceProbe'
}
```

Dependencies illustrate the API baseline and do not claim to be the newest or production-approved versions. This Classic client uses `javax.jms`; do not swap directly to the Artemis Jakarta client without updating dependencies, imports, and protocol testing.

### 9.3 Java code to send and drain messages

Create `src/main/java/lab/ResourceProbe.java`:

```java
package lab;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ResourceProbe {
    private static final String QUEUE = "lab.monitor.resources";

    private ResourceProbe() { }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            usage();
            return;
        }
        String mode = args[0];
        int count = Integer.parseInt(args[1]);
        if (count < 1 || count > 2000) {
            throw new IllegalArgumentException("count must be 1..2000");
        }
        if (!"persistent".equals(mode)
                && !"nonpersistent".equals(mode)
                && !"drain".equals(mode)) {
            usage();
            return;
        }

        String url = env("BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        Connection connection = user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, password);

        try {
            connection.start();
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(QUEUE);
                if ("drain".equals(mode)) {
                    drain(session, queue, count);
                } else {
                    send(session, queue, count,
                            "persistent".equals(mode)
                            ? DeliveryMode.PERSISTENT
                            : DeliveryMode.NON_PERSISTENT);
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void send(
            Session session, Queue queue, int count, int deliveryMode)
            throws JMSException {
        MessageProducer producer = session.createProducer(queue);
        try {
            producer.setDeliveryMode(deliveryMode);
            String body = "x".repeat(8 * 1024);
            for (int i = 1; i <= count; i++) {
                TextMessage message = session.createTextMessage(body);
                message.setIntProperty("labSequence", i);
                producer.send(message);
                if (i % 100 == 0) {
                    session.commit();
                    System.out.println("COMMITTED batch through " + i);
                }
            }
            // Commit the final partial batch if count is not divisible by 100.
            session.commit();
            System.out.println("SEND COMPLETE count=" + count
                    + " mode=" + deliveryMode);
        } finally {
            producer.close();
        }
    }

    private static void drain(Session session, Queue queue, int maxCount)
            throws JMSException {
        MessageConsumer consumer = session.createConsumer(queue);
        int received = 0;
        try {
            while (received < maxCount) {
                Message message = consumer.receive(1500);
                if (message == null) {
                    break;
                }
                session.commit();
                received++;
                if (received % 100 == 0) {
                    System.out.println("ACKED " + received);
                }
            }
            System.out.println("DRAIN COMPLETE count=" + received);
        } finally {
            consumer.close();
        }
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static void usage() {
        System.out.println("Usage: persistent|nonpersistent|drain <count>");
    }
}
```

The cap of 2,000 messages × 8 KiB payload prevents creating arbitrary lab backlogs. In `drain` mode, the argument sets the maximum messages to receive. Code commits sends in batches and receives per message; this is a resource observation sample, not a throughput benchmark.

### 9.4 Test sequence

```bash
# Persistent backlog; keep consumers off during send.
gradle run --args="persistent 500"

# Inspect Classic JMX: MemoryPercentUsage, StorePercentUsage,
# TempPercentUsage; QueueSize, InFlightCount.

# Drain partially, then observe how metrics change.
gradle run --args="drain 200"

# Once the lab queue is empty, send a non-persistent backlog on the test queue.
gradle run --args="nonpersistent 500"
```

**Do not expect `TempPercentUsage` to necessarily climb** just from sending 500 non-persistent messages. Results depend on memory limits, cursor policies, consumer speed, and implementation. Observing spill requires small enough memory/cursor thresholds, producers outpacing consumers, and monitored disk; never intentionally fill a volume.

During testing, record:

| Timestamp | QueueSize | InFlight | Memory% | Store% | Temp% | KahaDB bytes | Disk free |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | … | … | … | … | … | … | … |
| After persistent send | … | … | … | … | … | … | … |
| After partial drain | … | … | … | … | … | … | … |
| After full drain | … | … | … | … | … | … | … |
| After non-persistent send | … | … | … | … | … | … | … |

## 10. Artemis Lab: observing per-address paging

### 10.1 Address policy configuration

In the lab Artemis `broker.xml`, configure a dedicated address:

```xml
<address-settings>
    <address-setting match="lab.monitor.#">
        <max-size-bytes>16777216</max-size-bytes>
        <page-size-bytes>1048576</page-size-bytes>
        <address-full-policy>PAGE</address-full-policy>
    </address-setting>
</address-settings>
```

This sets a 16 MiB address threshold and 1 MiB page size. Merge into existing `<address-settings>`, verify the real address mapped from the JMS destination, and ensure the paging directory has disk capacity. You may set `global-max-size` matching broker capacity, but **never raise it arbitrarily** just to delay paging and starve the JVM of headroom.

### 10.2 Observing PAGE, BLOCK, and FAIL

On a dedicated lab queue, test in sequence:

1. `PAGE`: no consumer or slow consumer; watch page count/bytes and disk growth.
2. `BLOCK`: set a small threshold, run a producer with a timeout; watch send latency/blocking and verify the producer pauses at the limit.
3. `FAIL`: observe producer exceptions when the address fills and verify application retry/backoff.
4. `DROP`: test only on an experimental queue with disposable messages; verify messages drop per policy and never use this setting for workloads requiring durability.

After each case, start consumers and drain the queue; watch depaging progress, address size, paging file count, and free disk. **Never test `DROP` on a business queue** just to inspect a dashboard.

### 10.3 Results to record

| Policy | Producer send latency | Address/page bytes | Queue count | Disk free | Business outcome |
|---|---:|---:|---:|---:|---|
| PAGE | … | … | … | … | Messages retained, paging increases |
| BLOCK | … | … | … | … | Producer experiences backpressure |
| FAIL | … | … | … | … | Producer receives explicit error |
| DROP | … | … | … | … | Messages may be lost by design |

The lab succeeds only if you can distinguish **memory thresholds** from **disk capacity** and explain how each chosen policy affects producers.

## 11. Operational checklist and common diagnostic pitfalls

### 11.1 Daily monitoring checklist

- [ ] Heap, RSS, direct/native memory, GC pauses, and cgroup limits.
- [ ] Classic memory/store/temp percentages or Artemis global/address/page metrics.
- [ ] Queue/address message counts, bytes, in-flight/delivering, consumer counts, and oldest age.
- [ ] Enqueue/dequeue/ACK rates, redeliveries, expired counts, and DLQs.
- [ ] Journal, paging, large-message, and temp directories on their exact mounts.
- [ ] Free disk bytes, percent, inodes, latency, and filesystem errors.
- [ ] Producer send latency/blocks/exceptions and consumer processing latency.
- [ ] Time-to-limit and growth trends, not just static snapshots.
- [ ] Backup/HA nodes still have sufficient storage and recovery capacity.

### 11.2 Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| “MemoryPercentUsage 80% means JVM heap is 80% full.” | That is the broker usage manager; inspect heap/RSS/GC separately. |
| “StorePercentUsage 100% means the volume is full.” | That is usage against store limit; the filesystem may have space left or be full from other files. |
| “TempUsage is the number of TemporaryQueues.” | Classic tempUsage is temporary storage usage, not destination count. |
| “Non-persistent messages never touch disk.” | Classic can spill to temp store depending on cursor/memory policies. |
| “Persistent messages use zero memory.” | The broker still needs metadata/cursors/buffers to manage and dispatch them. |
| “Artemis PAGE solves disk pressure.” | PAGE moves pressure to disk; unchecked backlogs can still fill the volume. |
| “Artemis journal and paging are the same logical directory.” | They have different roles and lifecycles. |
| “An empty queue means the journal should shrink immediately.” | Segments may still hold other records, references, transactions, or await cleanup. |
| “Raising limits always fixes a slow broker.” | Raising limits only postpones saturation if ingress still exceeds egress. |
| “DROP is a safe backpressure mechanism.” | DROP causes message loss; use only with explicit business approval. |

### 11.3 Self-assessment questions

1. Why can the broker memory usage manager be lower or higher than the JVM heap used percentage?
2. When a persistent backlog grows, which Classic metrics can increase simultaneously?
3. Distinguish `storeUsage` and `tempUsage`. Why can non-persistent messages still consume disk?
4. Why does `StorePercentUsage` drop slowly after queues drain?
5. In Artemis, how does `global-max-size` differ from an address's `max-size-bytes`?
6. If an address policy is `PAGE`, why can free disk still shrink continuously?
7. When should you pick `BLOCK` over `PAGE`? What can happen in producer thread pools?
8. Why are `browse` or temporary queue counts insufficient to measure paging bytes?
9. A JVM is OOMKilled even though heap used is only 55%. Which metrics should you inspect?
10. How do you forecast time-to-full from growth rate and a safety reserve?
11. Why must you never manually delete journal or page files while a broker is running?
12. One queue holds 100,000 1 KiB messages and another holds 100 1 MiB messages: which metric compares storage pressure more accurately?

**Conclusion:** **Memory**, **store**, **temp**, **paging**, **journal**, and **filesystem** are related resource layers that cannot be used interchangeably. Classic requires reading `memoryUsage`, `storeUsage`, `tempUsage`, producer flow control, and the KahaDB journal together; Artemis requires separating global/address memory, `address-full-policy`, paging, journal, and large-message stores. A useful dashboard combines **bytes + message counts + ingress/egress rates + in-flight + free disk/I/O**, with time trends and time-to-exhaustion. When nearing limits, throttle ingress cleanly, restore consumer capacity, and expand storage per runbook; **never manually delete journal or page files** to free space.
