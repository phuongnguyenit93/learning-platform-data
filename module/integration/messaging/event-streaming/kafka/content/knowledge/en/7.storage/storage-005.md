# Distinguishing Log Append, Replication, and Flushing Data to Disk

## Three Different Concepts in the Path of a Record

When a producer sends a record to Kafka, the data goes through multiple steps before it is considered safe according to the guarantees required by the application. The broker receives the request, appends the record to the partition leader's log, may replicate the record to follower replicas, and then the operating system writes data pages from memory down to the storage device.

Three operations that are often confused are:

- **Log append (append):** the broker appends the record to the end of the partition's log and assigns an offset to the record.
- **Replication:** follower brokers fetch data from the leader and append copies to their own follower logs.
- **Flush to disk (flush):** data held by the OS in the page cache is requested to be written down to durable storage.

They are related, but not synonymous. A record may have been appended on the leader without yet being replicated by followers. A record may have been appended on multiple replicas without yet being fsynced to physical devices. Conversely, the fact that one broker has flushed its data does not prove that other replicas have received the record.

Understanding these three steps properly helps in choosing `acks`, replication factor, `min.insync.replicas`, flush policies, and appropriate incident handling. This is foundational knowledge for the KAFKA module, where learners implement event streaming with Java/Spring Kafka, handle retries, ordering, transactions, and then monitor and recover clusters.

## 1. The Record's Path from Producer to Broker

### 1.1 Producer creates and sends a record batch

The application creates a record containing topic, key, value, timestamp, and headers. The producer serializes key/value to bytes, selects a partition, groups multiple records into a batch, and may compress the batch before sending a request to the partition leader broker.

The producer can wait for a response according to the `acks` setting. This setting determines the level of acknowledgment the producer must receive before treating the request as successful. It does not change the meaning of an offset, nor does it automatically require every copy to fsync each record to disk.

```mermaid
flowchart TD
    A[Application creates record] --> B[Serialize key and value]
    B --> C[Select partition]
    C --> D[Group batch and compress]
    D --> E[Send request to partition leader]
    E --> F[Broker validates and appends to log]
    F --> G{How is acks configured?}
    G --> H[Return response per acknowledgment level]
```

### 1.2 Leader appends record to log

The leader broker validates the request, checks partition state, and appends the record batch to the partition log. Each record is assigned an offset based on its position in the partition. The log is divided into segments; the active segment receives new records, while old segments are kept according to retention or log compaction.

Kafka designs logs to be append-only. Appending sequentially at the end of a file is typically more efficient than repeatedly updating random positions. The broker also maintains indexes to look up records by offset or timestamp without scanning the entire log.

When saying "the broker has written the record," clarify whether you mean appending to the broker's log, completed replication, or data flushed to disk. Without specifying context, the phrase "written" can cause misunderstandings about durability level.

## 2. Appending to the Log Does Not Mean fsync to Disk

### 2.1 Role of the page cache

Kafka leverages the operating system's page cache. When a broker writes data to a log file, the data is generally placed in a kernel-managed memory buffer. The kernel marks modified memory pages as dirty (dirty pages) and writes them to the storage device on the OS schedule or upon a flush request.

This enables Kafka to use RAM to serve reads and writes efficiently. Recently written data can be read back from the page cache without needing to read from disk. Sequential writes, batching, and the page cache are major factors in Kafka performance.

```mermaid
flowchart TD
    A[Record batch arrives at broker] --> B[Append to log file]
    B --> C[OS page cache]
    C --> D[Broker can read back from page cache]
    C --> E[Kernel schedules writing dirty pages]
    E --> F[Storage device]
    G[Flush / fsync request] --> E
```

A successful append generally means data has been written through the OS I/O path to the file and may reside in the page cache. It does not necessarily mean the storage device has confirmed the data is durable across power loss.

### 2.2 What do flush and fsync do?

Flushing asks to push buffered data down to lower storage layers. In POSIX environments, `fsync()` asks the OS to synchronize file data and necessary metadata down to the storage device. Final behavior still depends on the filesystem, driver, storage controller, and how the device handles write caching.

If a device has a volatile write cache that loses data on power failure without protection or ignores flush/barrier commands, a software-level `fsync()` returning success might not guarantee data survives every hardware fault. Storage systems must be configured and verified to match durability requirements.

Kafka does not call fsync per record by default before responding to producers. Forcing flushes too frequently can significantly increase latency and reduce throughput. Kafka typically relies on cross-broker replication combined with the page cache and OS flushing to balance performance and data durability.

### 2.3 Kafka flushes on a schedule or threshold

Kafka provides flush-related settings, such as `log.flush.interval.ms` and `log.flush.interval.messages` at the broker level in supported versions. These settings determine the time interval or message count before the log is requested to flush under the corresponding policy. Topic configurations may also include `flush.ms` and `flush.messages` depending on version.

Default values generally let the OS decide when to write data to disk, rather than forcing Kafka to flush after every record. Do not tighten flush settings aggressively just to feel "safer" without measuring impact and defining the failure model to protect against.

Distinguish:

- **Append:** the broker has appended the record to the log through the OS I/O path.
- **Flush:** the broker requests log data to be synchronized to storage per flush policy.
- **Replication acknowledgement:** followers have appended the data and confirmed replication progress per the Kafka protocol.

These three milestones can occur at different times.

## 3. Replication: Followers Copy the Log from the Leader

### 3.1 Leader and follower replicas

Each partition has one leader replica and may have multiple follower replicas on other brokers. Producers send records to the leader. Followers actively fetch data from the leader and append received batches to their own local logs.

```mermaid
flowchart LR
    P[Producer] --> L[Broker 1: Leader]
    L -->|Fetch record batches| F1[Broker 2: Follower]
    L -->|Fetch record batches| F2[Broker 3: Follower]
    L --> C[Consumer reads from leader]
```

A replication factor of 3 means a partition has three replicas distributed across three appropriate brokers. These are three logical copies of the partition. It does not mean every record is written simultaneously to three disks in a single physical synchronous operation.

### 3.2 In-sync replicas (ISR)

ISR is the set of replicas considered in sync with the leader according to Kafka's rules and time thresholds. ISR typically includes the leader and followers keeping up sufficiently with the log. Followers lagging excessively can be removed from the ISR; once caught up, they can be added back.

ISR is the foundation for `acks=all` and the high watermark. Not every replica assigned to a partition is always in the ISR. A follower may exist yet be offline or lagging, and thus not counted as an in-sync copy at write time.

### 3.3 High watermark and committed records

The high watermark (HW) is the boundary offset representing the portion of the log confirmed by the required replicas under Kafka's replication mechanism. Regular consumers only read records below the high watermark; this prevents consumers from observing records that exist only on the leader and have not yet been sufficiently replicated according to rules.

With Kafka transactions, `read_committed` consumers must also respect the last stable offset (LSO), because records belonging to an unfinished transaction are not exposed as committed. HW and LSO are milestones related to record readability; they are not confirmations of physical fsync to disk.

### 3.4 Replication is data copying, not synchronous flushing

Followers receive batches, append them to their local logs, and update replication progress. Replication acknowledgment indicates the replica has received/appended the data per the Kafka protocol. It does not inherently require followers to call fsync for every batch before acknowledging.

Therefore, if a producer receives `acks=all`, we can conclude the record was appended and acknowledged by the replicas currently in the ISR per Kafka rules, provided the `min.insync.replicas` requirement was met. We cannot infer that every copy was physically flushed to disk at the moment the response was returned.

## 4. `acks` Determines What Level of Confirmation the Producer Waits For

### 4.1 `acks=0`

The producer does not wait for the broker to acknowledge the request. The client can continue sending without knowing whether the broker received, appended, or rejected the record. Producer-side latency is low, but the application has no reliable confirmation that the write succeeded. If the request is lost in transit or the broker fails, the producer may not know the record failed.

Use only when the application tolerates potential data loss and has appropriate compensation mechanisms. Do not choose `acks=0` for critical business events solely to boost throughput.

### 4.2 `acks=1`

The producer waits for the partition leader to acknowledge after the leader appends the record to its local log. Followers have not necessarily replicated the record yet. If the leader fails right after responding but before followers receive the record, a lagging follower may be elected leader and the newly written record may be lost.

`acks=1` has lower latency than `acks=all` in some workloads, but provides weaker protection against leader failure.

### 4.3 `acks=all` (or `acks=-1`)

The producer waits for all replicas currently in the ISR to confirm receiving/appending the record per the Kafka protocol. The `min.insync.replicas` configuration sets the minimum number of in-sync replicas the broker must have to accept writes with `acks=all`.

Example topic with replication factor 3 and `min.insync.replicas=2`:

- When ISR has 3 replicas, `acks=all` waits for all 3 replicas in the ISR to acknowledge.
- When one follower goes offline and ISR has 2 replicas left, writes can still be accepted; the leader and the remaining follower must acknowledge.
- When ISR drops to 1, the broker rejects `acks=all` writes because `min.insync.replicas=2` is not satisfied.

This creates a clear trade-off: stricter settings may reject writes when the cluster loses too many replicas, but avoid accepting writes when fewer in-sync copies exist than the application requires.

### 4.4 Comparison table

| Setting | Response condition | Relative protection | Trade-off |
|---|---|---|---|
| `acks=0` | Does not wait for broker confirmation | Low | Low producer latency, but write outcome is unknown |
| `acks=1` | Leader appends to local log | Medium | Can lose records if leader fails before replication |
| `acks=all` | Replicas currently in ISR confirm, subject to min ISR | Higher when configured properly | Latency depends on replication and writes may be rejected when ISR is insufficient |

`acks=all` does not mean waiting for all originally configured replicas regardless of state, nor does it mean fsyncing all copies. It pertains to ISR and Kafka's replication rules.

## 5. Combining Replication Factor and `min.insync.replicas`

Replication factor (RF) specifies the number of replicas assigned to a partition. `min.insync.replicas` specifies the minimum number of replicas that must be in the ISR to accept producer requests using `acks=all`.

A common configuration for events requiring high durability is:

```properties
# Producer
acks=all
enable.idempotence=true
```

```properties
# Broker defaults / policy
default.replication.factor=3
unclean.leader.election.enable=false
```

```properties
# Topic configuration
min.insync.replicas=2
```

These lines illustrate properties belonging to different configuration scopes; do not place all of them in the same producer file. `acks` and `enable.idempotence` are producer settings; `default.replication.factor` and `unclean.leader.election.enable` are broker settings; `min.insync.replicas` can be set at the topic level or via broker defaults. When explicitly creating a topic, the replication factor is chosen via the create-topic command or Admin API, for example:

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 --create --topic orders --partitions 12 --replication-factor 3
```

With RF=3 and min ISR=2, the system can typically continue accepting writes when one replica fails, as long as the remaining two replicas remain in the ISR. If the ISR count drops below 2, `acks=all` writes are rejected until enough replicas return to sync. This prioritizes consistency and durability over always accepting writes.

`unclean.leader.election.enable=false` prevents out-of-ISR replicas from being elected leader when no eligible ISR replica remains. This reduces the risk of losing committed data, though it can leave a partition offline if no ISR replicas are available. Enabling unclean election can increase availability in some situations, at the risk of losing newer records absent from the elected replica.

## 6. Why Does `acks=all` Not Equal fsync?

Consider a record written to a partition with three replicas:

1. Leader appends the record to the log; data may reside in the leader broker's page cache.
2. Followers fetch the batch and append it to their local logs; data may also reside in followers' page caches.
3. Replicas in the ISR confirm replication progress.
4. Once conditions are met, the leader can return a success response to the producer using `acks=all`.
5. The kernel on each broker flushes dirty pages to the storage device on schedule or upon separate flush requests.

At step 4, the record has satisfied replication acknowledgment conditions. Step 5 may occur afterward. If all three hosts lose power suddenly before page cache data is durably persisted, replication in RAM/page cache alone cannot protect the record. Thus, replication and flushing complement each other in the durability model, but are not interchangeable concepts.

Kafka relies on multiple protection layers: replicas across independent brokers, ISR, high watermark, page cache, OS flushing, and suitable storage hardware. Durability design must consider failure domains: single process failure, single broker failure, rack failure, zone power outage, or whole-cluster loss.

## 7. What Happens in Failure Scenarios?

| Scenario | Append | Replication | Flush to disk | Possible consequence |
|---|---|---|---|---|
| Producer loses connection before finishing send | May not have happened | No | No | Producer does not know whether broker received the request; requires retry and idempotence |
| Leader process stops, follower already received record | Record appended on leader | Follower may hold a copy | May not have flushed | New leader in ISR can continue with replicated records |
| Leader fails before follower receives record under `acks=1` | Present on old leader | Not yet present | May not have flushed | Record may be lost if an older replica is elected leader |
| One follower offline but ISR still meets min ISR | Yes | Remaining ISR continues replication | Per each broker's schedule | `acks=all` writes can continue if min ISR is met |
| Power loss on one broker after sufficient replication | Present on multiple brokers | Present across ISR | Depends on each broker's flush state | Replicas on other brokers can preserve data; recovery depends on hardware and ISR |
| Simultaneous power loss across all brokers before flush | May be appended in page cache | May be copied in page cache | Not yet durable | Risk of data loss if all volatile caches are lost together |
| No ISR replica available and unclean election enabled | May have been appended | No eligible ISR | Not sole determinant | Out-of-ISR replica may be elected and lose newer records |

No single column answers all durability questions. You need to determine where the record was appended, which replicas acknowledged it, which offset was committed, and which storage tier data was flushed to.

## 8. How Do Retries, Idempotence, and Transactions Relate?

### 8.1 Producer retries can resend a request

If a producer sends a record and times out before receiving a response, the producer cannot know for certain whether the broker appended the record. Upon retry, the record may be sent again. If the application does not control for this, duplicate records can appear.

An idempotent producer uses a producer ID and sequence numbers so the broker recognizes batch retries and avoids duplicate appends within the scope supported by Kafka. Setting `enable.idempotence=true` improves retry safety and preserves ordering under compatible configuration conditions.

Idempotence does not replace replication or flushing. It solves duplicate writes caused by producer retries; it does not immediately fsync data, nor does it automatically guarantee that side effects in external databases occur only once.

### 8.2 Transactions and read_committed

Kafka transactions allow a producer to write multiple records across multiple partitions and commit or abort the group as an atomic Kafka unit of work. Consumers using `isolation.level=read_committed` only read records from committed transactions and respect the last stable offset.

Transaction markers and metadata are also stored through Kafka's log mechanism. Durability of records within a transaction still depends on replication, ISR, and relevant producer/broker settings. Transactions do not mean every record was physically flushed on every replica before consumers see it.

### 8.3 External side effects require dedicated mechanisms

If a consumer reads records and updates a database, Kafka cannot automatically create a single atomic transaction spanning both Kafka offset commits and database commits across every system. Design idempotency, inbox/outbox patterns, coordinated transactions, or compensation logic to prevent loss or duplicate processing when one step succeeds and the other fails.

## 9. Configuration and Inspection in Java/Spring Kafka

### 9.1 Producer properties

Example Spring Boot producer configuration:

```yaml
spring:
  kafka:
    producer:
      acks: all
      properties:
        enable.idempotence: true
        compression.type: zstd
        linger.ms: 5
```

Property names and binding behavior may differ by Spring Boot/Spring Kafka version. Inspect the actual configuration received by the client at startup. `acks=all` sets replication acknowledgment level; idempotence handles duplicate retries; compression and batching affect throughput/CPU, not durability guarantees.

### 9.2 Observing topic ISR

You can use Kafka administration commands to view leader, replicas, and ISR for a topic:

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 --describe --topic orders
```

In the output, `Replicas` shows the replicas assigned to the partition; `Isr` shows the set of in-sync replicas at query time; `Leader` is the broker currently acting as leader. If a partition has RF=3 yet ISR has only 2, inspect offline brokers, replica lag, network, and disk before assuming full redundancy remains.

### 9.3 Monitoring flush and replication

Monitor these metric groups:

| Group | Metrics to observe | Purpose |
|---|---|---|
| Producer | Produce latency, retries, timeouts, error rate | Detect slow or unacknowledged requests |
| Replication | ISR size, ISR shrink/expand, under-replicated partitions, replica lag | Detect followers falling behind the leader |
| Partition | High watermark, log end offset, offline partitions | Assess log progress and service availability |
| Disk | Disk utilization, write latency, IOPS, flush latency | Detect storage bottlenecks or risks |
| Broker | CPU, page cache, network throughput, request queues | Identify bottlenecks along read/write paths |
| Consumer | Consumer lag and fetch latency | Determine impact on reading applications |

Exact metric names may vary by Kafka version and monitoring stack. Pull metrics from the JMX/metrics endpoint of the running Kafka version and build alerts based on baselines, SLOs, and failure models.

## 10. Designing Durability Around a Failure Model

Before choosing configurations, answer which failure modes the system must survive:

- **Application or producer failure:** requires controlled retries, idempotent producer, and timeout handling that does not assume failed requests never appended.
- **Single broker failure:** requires sufficient replication factor, ISR meeting min ISR, and replicas placed on separate brokers.
- **Rack or zone failure:** replicas must be distributed with rack/zone awareness to avoid losing all copies in one shared outage.
- **Power or device failure:** requires storage with write-cache protection, proper flush semantics, and resilient infrastructure.
- **Multi-broker or full-cluster loss:** requires backups, cluster replication, or recovery procedures from appropriate data sources; intra-cluster replication does not replace disaster recovery.

For an important business topic, a commonly considered starting configuration is RF=3, `acks=all`, `min.insync.replicas=2`, idempotent producer, and clean leader election. This is a common starting point, not a universal formula for every workload. Validate latency, throughput, storage cost, failure domains, and RPO/RTO requirements.

If the application requires confirmed data to survive sudden simultaneous power loss across all replicas, evaluate flush policies, filesystems, hardware, and power infrastructure as well. Merely raising replication factor while placing all replicas in the same failure domain does not solve correlated outages.

## 11. Common Misconceptions

**"A successful append means data is on the physical disk."** An append may only place data into the page cache. Flush/fsync is a separate step.

**"`acks=all` means all replicas have fsynced."** `acks=all` waits for replicas currently in the ISR to confirm replication per Kafka semantics; it does not force fsync per record on every disk.

**"Replication factor 3 always means three in-sync copies."** RF=3 means three assigned replicas. The actual number of replicas in the ISR can be lower when followers lag or go offline.

**"Once the leader appends, followers definitely have the record."** Followers must fetch and append. With `acks=1`, a producer can receive a response before followers receive the record.

**"Flushing every record is always safer and better."** Overly frequent flushing can degrade throughput and increase latency; durability must be designed around the failure model and measured empirically.

**"Idempotent producer replaces replication."** Idempotence prevents retry duplicates within Kafka; replication protects against broker/replica failures.

**"A consumer being able to read a record proves every replica has flushed."** Consumer visibility depends on high watermark and isolation level, not proof of physical fsync across all replicas.

## Conclusion

Log append, replication, and flush are three separate milestones in Kafka's data lifecycle. The leader appends records to its log and assigns offsets; followers fetch and append copies; the operating system flushes data from the page cache to storage on schedule or on sync requests. `acks` specifies which confirmation level the producer waits for, while `min.insync.replicas` sets the minimum ISR threshold for `acks=all` writes.

When designing storage for KAFKA, define the failure model, choose appropriate replication factor and ISR settings, configure idempotent producers when needed, monitor replica lag and disk flushing, and recognize the limits of the page cache and hardware. Never equate replication acknowledgment with fsync: only by accurately separating these mechanisms can you truthfully describe the durability guarantees your system provides.
