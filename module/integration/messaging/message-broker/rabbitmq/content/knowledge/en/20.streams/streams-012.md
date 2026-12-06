# The Boundary Between RabbitMQ Streams and a Kafka Platform

A system emitting millions of `OrderCreated`, `OrderPaid`, `InventoryReserved`, and `ShipmentDelivered` events per day can store logs, replay data, and serve multiple reader groups using **RabbitMQ Streams** or **Apache Kafka**. Today both technologies share many fundamentals: append-only logs, offsets, replication, batching, retention, replay, independent consumers, and partitioned processing. Choosing between them with a slogan like "RabbitMQ for queues, Kafka for streaming" is **no longer accurate**.

The real architectural question is: **when is a RabbitMQ Stream sufficient**, when do you need **Kafka's streaming ecosystem**, and when should you **combine RabbitMQ queues/streams with Kafka**? The answer hinges far more on **routing, retention, log compaction, tiered storage, continuous stateful processing, CDC/connectors, integration protocols, operations, and transaction boundaries** than on advertised throughput charts.

This lesson belongs to the **Streams** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: building asynchronous messaging via exchanges, queues, bindings, routing, and Java/Spring AMQP, along with publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations. The narrow focus of this lesson is the **boundary between RabbitMQ Streams and a Kafka platform**; comparisons with classic/quorum queues appear only where they clarify the decision.

> **Selection principle:** Start from **data and workflow requirements**: how long replay is needed, whether log compaction or tiered storage is needed, where readers join/window/hold state, whether broker-side routing is needed, whether you want one broker or a new platform, and which failures must be tolerated. Never decide purely from a benchmark or an industry trend.

## 1. Objectives, Versions, and Comparison Scope

After this lesson, you will be able to:

1. Map **RabbitMQ streams/super streams** to **Kafka partitions/topics** without conflating distinct concepts.
2. Explain which core capabilities are **genuinely similar**: append-only logs, offsets, replay, retention, replication, batching, and page cache.
3. Distinguish **RabbitMQ exchange routing** from **Kafka topic + producer partitioning**.
4. Compare **age/byte retention, Kafka log compaction, and tiered storage** against RabbitMQ Streams.
5. Distinguish **native RabbitMQ stream offset tracking and Single Active Consumer (SAC)** from **Kafka regular consumer groups** and **Kafka share groups**.
6. Assess **publisher confirms, replication, `fsync`, at-least-once, and effectively/exactly-once** within exact boundaries.
7. Recognize when **Kafka Streams, Kafka Connect, Flink, CDC connectors, and schema registries** add value beyond what a plain RabbitMQ stream log provides.
8. Design **dual-publish/bridge/migration** flows between the two systems without losing order, dropping events, or doubling side effects.
9. Propose fair benchmarking methodology and pick appropriate SLOs and durability guarantees.
10. Build checklists, labs, and runbooks to justify and validate an operable architectural choice.

**Reference baseline (late 2026):** Official RabbitMQ 4.4 and Apache Kafka 4.4 documentation guide the latest distinctions. Kafka **share groups** are available in modern Kafka releases (introduced in Kafka 4.2), making the claim "Kafka cannot act as a work queue at all" outdated. Never assume an older managed Kafka, legacy Kafka release, or older RabbitMQ version includes every feature discussed here. Always verify **exact versions, licenses/editions, plugins, connector implementations, and support matrices** before deploying.

**Objectivity note:** Comparison articles published by RabbitMQ's maintainers are helpful for understanding RabbitMQ, yet carry a product perspective. Kafka capabilities such as **log compaction, tiered storage, transactions, consumer groups, and share groups** should be cross-checked against independent Apache Kafka documentation. References for both are provided at the end.

## 2. The Old Boundary Blurred: Both Systems Handle Logs and Some Queueing

Historically:

```text
RabbitMQ:
  AMQP exchange / queue / delivery / consumer ACK / retry / DLX

Kafka:
  topic / partition / append log / offset / retention / replay
```

RabbitMQ added **Streams** in 3.9 and **Super Streams** in 3.11: durable, replicated append-only logs with non-destructive consumers, offsets, retention, and partitioning. Kafka added **share groups** (KIP-932, Kafka 4.2+) with **per-record acquire/ack/release/reject/renew**, letting multiple share consumers divide work without capping consumer count at partition count as regular consumer groups do.

Consequently:

| Old Claim | Modern Reality |
| --- | --- |
| "RabbitMQ only has destructive queues" | False: RabbitMQ Streams retain logs and replay |
| "Kafka never has per-message acknowledgement" | False with Kafka share groups |
| "Only Kafka has offsets and partitions" | False: RabbitMQ streams/super streams have them too |
| "A RabbitMQ Stream is a drop-in Kafka topic" | False: protocols, offset/group contracts, and feature sets differ |
| "A Kafka share group is identical to a RabbitMQ quorum queue" | False: share groups run over Kafka logs; delivery state, retries, and routing differ |
| "Pick Kafka because it is always faster than RabbitMQ Streams" | No universal rule; benchmark your real workload and config |
| "Pick RabbitMQ because it is always cheaper than Kafka" | No universal rule; include storage, operators, managed pricing, and ecosystem |

### 2.1. Genuine Commonalities

Both RabbitMQ Streams and Kafka partitions rely on **append-only disk logs**, **batching/chunks**, **replicas**, **offset-based reads**, **retention**, and the **OS page cache**; consumers can re-read retained data without deleting individual records. That makes both **viable** for many event ingestion, log shipping, and replay workloads.

```mermaid
flowchart LR
    P["Event Producer"] --> LOG["Replicated append-only log"]
    LOG --> C1["Reader A<br/>own offset"]
    LOG --> C2["Reader B<br/>own offset"]
    LOG --> C3["Rebuild reader<br/>reads history"]
    POL["Age / size retention"] --> LOG
```

### 2.2. Differences Emerge Outside Basic Log Storage

Applications rarely only "append bytes to a log and read bytes back." Ask:

- Who decides **where each event goes**? Broker exchanges/bindings, or the producer choosing topic/partition?
- Do you need to **keep only the latest value per key**, or only prune by age/bytes?
- Will months/years of data live on **broker disks** or **object storage**?
- Must you compute continuous **joins, windows, aggregations, and state stores** with fault recovery?
- Are production-supported **source/sink connectors** available for your systems?
- Is a message **event history** or an **independent task that must complete**?
- Do you need transactions coupling **read offsets with output records**, or merely idempotent business effects?

These questions define the reliable architectural boundary.

## 3. Topology Mapping: RabbitMQ Stream/Super Stream vs. Kafka Topic/Partition

Both technologies have analogous concepts, yet not a strict 1-to-1 equivalence:

| RabbitMQ | Kafka | Similarity | Difference |
| --- | --- | --- | --- |
| **Stream** | **Topic partition** | One replicated append log with offsets | A RabbitMQ stream is a standalone **named** logical object; a Kafka partition belongs to a topic |
| **Super stream** | **Partitioned topic** | One logical stream split into partitions | Built out of separate physical streams plus routing topology |
| **Stream offset** | **Partition offset** | Position within log/partition | Different namespaces and checkpoint APIs; **never transfer raw offset numbers** across platforms |
| Native stream **consumer name/SAC** | **Regular consumer group** | Coordinated reading, partition-level resume | Not identical in rebalance ownership or checkpoint semantics |
| RabbitMQ `messageId` / publishing ID | Kafka key / producer sequence | Aid correlation/dedup when used properly | `messageId` is an event property; Kafka keys control partitioning/compaction; producer sequences are separate |
| RabbitMQ exchange + binding | Kafka topic/subscription/producer partitioning | Determines which destination gets records | Broker-side routing vs. producer-side topic/partition selection |
| RabbitMQ Management UI / vhost | Kafka cluster/topic ACLs/quotas | Resource access isolation | Vhosts are explicit broker namespaces; Kafka uses topic naming/ACL/quota conventions |

### 3.1. Event Flow Architecture in RabbitMQ

```mermaid
flowchart TB
    P["Orders Publisher"] --> EX["orders.events<br/>topic exchange"]
    EX -->|"order.#"| SUP["orders.super<br/>logical partitioned stream"]
    SUP --> Q0["orders-0<br/>stream, own offsets"]
    SUP --> Q1["orders-1<br/>stream, own offsets"]
    SUP --> Q2["orders-2<br/>stream, own offsets"]
    Q0 --> A["Reporting consumer group"]
    Q1 --> A
    Q2 --> A
```

**Note:** when publishing over the native RabbitMQ Stream protocol, clients can **write directly to the stream leader** without passing through an exchange on that native publish path. Exchanges and bindings still matter when AMQP/MQTT/STOMP apps route the same events into streams. Super streams rely on RabbitMQ routing topology, though the native client hides those details behind its abstraction.

### 3.2. Topic Architecture in Kafka

```mermaid
flowchart TB
    P["Orders Producer<br/>key=orderId"] --> T["orders.events topic"]
    T --> P0["partition 0<br/>own offsets"]
    T --> P1["partition 1<br/>own offsets"]
    T --> P2["partition 2<br/>own offsets"]
    P0 --> A["Reporting consumer group"]
    P1 --> A
    P2 --> A
```

The Kafka producer partitioner selects a partition by key or policy; records inside one partition preserve append order. RabbitMQ super stream publishers likewise accept a **stable partition key**. Neither guarantees **total ordering across partitions**.

### 3.3. Never Carry Numeric Offsets Across Platforms

Suppose event `evt-42` sits at:

```text
RabbitMQ:
  stream orders-1, offset=251

Kafka:
  topic orders.events, partition=3, offset=98172
```

These two offsets are **storage coordinates inside two separate systems**, not domain event IDs. When migrating platforms, track progress via a mapping/ledger keyed by **stable `eventId`** and source checkpoints—never take "RabbitMQ offset 251" and pass it as Kafka offset 251.

## 4. Boundary #1: Broker-Side Routing vs. Producer-Side Topic Choice

RabbitMQ excels at the **exchange/binding** model: a producer publishes one envelope and the broker routes to targets by direct/topic/fanout/headers/filtering rules. Adding a subscriber or tuning bindings often requires zero producer code changes.

```text
RabbitMQ:
  Event OrderPaid("orders.eu.paid")
     → orders.events exchange
     → billing.work quorum queue
     → audit.events stream
     → marketing.events stream
```

With Kafka, the typical flow is:

```text
Kafka:
  Producer chooses topic "orders.events"
     → key=orderId picks partition
     → Billing consumer group subscribes topic
     → Audit consumer group subscribes topic
     → Marketing consumer group subscribes topic
```

Kafka regular consumers can subscribe to **topic names or topic-name regexes**, which is **not** broker-side routing by message headers or RabbitMQ wildcard routing keys. If each group only wants 2% of a topic's records, clients still typically **fetch and filter** larger streams or run Kafka Streams/Flink to emit **derived topics**. RabbitMQ Streams support **broker-side stream filtering** on compatible versions/native interfaces, saving network traffic when readers care about small subsets.

### 4.1. Routing Cost Varies by Workload

| Scenario | RabbitMQ Streams + Exchange | Kafka |
| --- | --- | --- |
| Many event types; subscribers want small subsets | Exchange bindings / broker-side filtering can help | Topic layout, regex, or filter stream processors needed |
| Producers mainly write to one shared event bus | Both handle cleanly | Both handle cleanly |
| Need deterministic partitioning by `orderId` | Super stream partition key | Topic partition key |
| Need to change routing when a new subscriber arrives | Update binding metadata | Subscriber adds group/topic; derived topic if selective routing needed |
| Multi-protocol clients (MQTT/AMQP/STOMP) | RabbitMQ provides native protocol gateways | Kafka needs external clients/bridges/connectors |
| Per-message work priority / TTL / complex DLX | Use RabbitMQ **queues** instead of streams | Kafka **share groups** cover some queueing, not the full RabbitMQ toolkit |

### 4.2. Never Assume RabbitMQ Always Copies Less Data

If an exchange routes one event into **three distinct streams**, the broker stores three copies across three data structures. Keeping **one shared stream** lets multiple consumers read the same log. Likewise in Kafka, one shared topic lets multiple groups read the same partition logs. Compare **actual target count, replicas, read throughput, filtering, and retention**.

### 4.3. Native Stream Protocol and Interoperability Limits

RabbitMQ supports AMQP 0-9-1, AMQP 1.0, MQTT, STOMP, and the native Stream protocol, allowing messages from multiple protocols to route into streams. However, **Kafka clients cannot connect directly to a RabbitMQ stream** using `bootstrap.servers`: RabbitMQ does not speak the Kafka wire protocol out of the box. Migrating a Kafka-client app to RabbitMQ requires switching client libraries/protocols or deploying a bridge.

## 5. Partitioning and Ordering: Both Require Key Design

A producer emits:

```text
OrderCreated(orderId=42, version=1)
OrderPaid(orderId=42, version=2)
OrderShipped(orderId=42, version=3)
```

To place all events for the same order in one ordered log, use a **stable partitioning key `orderId`** in Kafka and equivalently in a RabbitMQ super stream. Never let random selection pick a partition per event for the same order.

### 5.1. Per-Partition Order Is Not Business Commit Order

Even with valid log offsets:

```text
offset 100: version 1
offset 101: version 2
offset 102: version 3
```

A consumer using a thread pool can **commit version 3 before version 2** when executing concurrently. Use version gates and contiguous checkpoints, or single-threaded processing per partition where order matters.

### 5.2. Adding Partitions Is a Migration Decision

Both Kafka and RabbitMQ super streams feel the impact of changing partition counts:

- `key → partition` mappings can shift.
- Newer events for the same key can land in a different partition if routing policy changes.
- **Ordering across a reshard/repartition boundary** needs explicit handling.
- Checkpoints and consumer-group ownership change.
- Rebalances/leader moves cause pauses, replays, and potential duplicate side effects.

**Never add partitions mid-incident to "fix ordering"** without evaluating migration and partition-key contracts.

### 5.3. Consumer Parallelism

A Kafka **regular consumer group** normally assigns at most one active consumer owner per partition at a time, bounding group parallelism to partition count (excluding internal async dispatch). RabbitMQ super stream **SAC per partition** provides single-active continuity per partition, though its group semantics, offset tracking, and rebalancing are not Kafka-protocol compatible.

Kafka **share groups** let **multiple consumers share records within one partition** via record acquisition, trading away strict sequential per-partition processing offered by regular groups. Do not compare Kafka solely via regular groups and claim "you can never run 100 workers on 10 partitions" across all modes.

## 6. Overview Matrix: Choose by Capability, Not Brand

| Criterion | RabbitMQ Streams / Super Streams | Apache Kafka / Ecosystem |
| --- | --- | --- |
| Append-only log, replay, offsets | Yes | Yes |
| Replicated log | Yes | Yes |
| Age/byte retention | Yes | Yes |
| Multi-group fan-out | Yes | Yes |
| Partitioning | Super streams | Topic partitions |
| Native streaming producer dedup | Named producer + monotonic publishing ID | Idempotent producer + producer ID/sequence |
| Offset tracking | Named native consumer/broker store or external | Consumer-group offsets or external |
| Per-key latest-value retention / log compaction | **No Kafka-style log compaction** | `cleanup.policy=compact` |
| Tiered remote log storage | Not core stream retention into remote object store | Tiered storage **when backed by supported storage manager** |
| Kafka Streams DSL / Processor API | No built-in Kafka Streams engine | Kafka Streams library |
| Kafka Connect connector ecosystem | Needs external connectors/bridges; smaller catalog | Broad, depending on connectors |
| Stateful joins / windows / materialized views | Application or external Spark/Flink processor | Kafka Streams / Flink / ksqlDB / ecosystem |
| Exchange wildcard/header routing | Yes via RabbitMQ routing | No native exchange/binding model |
| AMQP/MQTT/STOMP ingress | Built-in | Needs external gateways/bridges |
| Queue-style per-message work / TTL / DLX | Use RabbitMQ classic/quorum queues | Kafka share groups cover part; different feature set |
| Native Kafka protocol clients | No | Yes |
| Kafka group rebalance API ecosystem | Not compatible | Yes |
| Multi-tenant isolation | RabbitMQ vhosts/user permissions + quotas | Topic/ACL/quotas, managed platform controls |
| Ops tooling | Management UI/HTTP API, RabbitMQ CLI/Prometheus | Kafka CLI, JMX/Prometheus exporters, third-party/managed UIs |
| Backups/DR | Designed per broker/edition | MirrorMaker 2, cluster linking, vendor offerings |
| "Faster by default" throughput/latency | **Cannot be claimed universally** | **Cannot be claimed universally** |

**Read the table fairly:** "Kafka has X" does not mean X is enabled by default or operationally free; "RabbitMQ lacks X" often means **absent from core streams** while achievable via external engines/connectors. Check **product editions, connectors, storage plugins, and licenses** for every option.

## 7. Major Boundary: Kafka Log Compaction vs. RabbitMQ Stream Retention

A RabbitMQ stream keeps **appended records** until segments are pruned by **age/byte retention**. Kafka supports delete retention too, plus **log compaction**: with `cleanup.policy=compact`, Kafka retains **the latest value per key** in the log, enabling a **keyed changelog** preserving the latest state for each key.

### 7.1. Two Retention Models

```text
Input events:
  (user-7, email=a@example.test)
  (user-8, email=b@example.test)
  (user-7, email=new@example.test)
  (user-9, email=c@example.test)
  (user-8, tombstone/null)

RabbitMQ stream (age/bytes retention):
  Keeps records until old segments are pruned.
  Does not individually remove (user-7,email=a) when a newer value arrives.

Kafka compacted topic:
  Log cleaner can drop older records for user-7 and user-8 by key,
  keep the latest value for user-7 and user-9,
  and handle tombstones per configured retention policy.
```

Kafka compaction **does not run instantaneously on every append**, is not an in-place `UPDATE`, and old versions remain visible until cleaner passes run. Tombstones also have separate retention (`delete.retention.ms`), so replay and snapshot consistency must account for compaction rules.

### 7.2. When Compaction Genuinely Matters

- **CDC state changelogs:** one record representing the latest state of `customerId`/`productId`/`inventorySku`.
- **Rebuilding caches/projections** from the latest record per key without retaining every intermediate update.
- **Kafka Streams changelog topics** backing stateful store recovery.
- **KTables / materialized views** built from keyed topic updates.

If you need an **immutable full audit trail**—who changed which field and when—**compaction can be the wrong choice** because it removes intermediate values. Use full event history or a separate audit archive.

### 7.3. How Can RabbitMQ Streams Address Keyed State?

RabbitMQ Streams have no built-in Kafka-compatible compaction toggle. Alternatives:

1. **Keep the event log in a stream**, while consumers build a **PostgreSQL/Redis materialized projection** (upserting by key) with snapshots/backups.
2. **Use the stream for a recent event window** and export full history to object storage/data lakes for rebuilds.
3. **Run a compaction/snapshot job** producing a **new stream** of keyed snapshots with versioning and atomic consumer cutover.
4. Adopt a Kafka compacted topic when **compaction is a core primitive** shared by multiple consumers in a Kafka ecosystem.

Never equate running a scheduled snapshot job with broker-native log compaction in semantics or cost—it adds ownership, storage, cutover consistency, and error handling.

### 7.4. Illustrative Configurations

Kafka:

```properties
# Topic-level: illustrative semantics, not a complete broker config.
cleanup.policy=compact
min.cleanable.dirty.ratio=0.5
delete.retention.ms=86400000
```

RabbitMQ:

```text
x-queue-type=stream
x-max-age=7D
x-max-length-bytes=50000000000

# No equivalent x-cleanup-policy=compact option.
```

**Boundary takeaway:** if many consumers need a **broker-managed keyed compacted changelog**, Kafka stands out. If you need **7–30 days of event history and downstreams maintain their own projections**, RabbitMQ Streams can suffice.

## 8. Major Boundary: Tiered Storage and Multi-Year History

RabbitMQ stream retention currently relies on **local broker storage**, pruning closed segments by age or bytes. Apache Kafka supports **tiered storage** (remote log storage): closed segments can offload to **remote object storage** via a storage backend while local disks hold a hot window. This is a strong advantage when data must stay replayable for **months or years** at manageable broker disk cost.

### 8.1. Tiered Architecture

```mermaid
flowchart LR
    P["Kafka producer"] --> B["Kafka partition log<br/>local hot segments"]
    B --> R["Remote tier<br/>object storage"]
    C1["Tail consumer"] --> B
    C2["Historical replay consumer"] --> B
    C2 --> R
```

In **self-managed Apache Kafka**, tiered storage is **disabled by default**, and Apache Kafka 4.4 docs require an operator/vendor-supplied **`RemoteStorageManager` implementation** (core Apache Kafka does not ship an out-of-the-box ready-made object-store backend). Managed Kafka platforms may provide built-in backends with their own pricing and semantics.

### 8.2. Storage Rules to Account For

Kafka (conceptual):

```text
remote.log.storage.system.enable=true  # cluster-wide, once backend is provisioned
remote.storage.enable=true             # per eligible topic
local.retention.ms                     # local hot window
retention.ms                           # total policy retention window
```

Never enable these flags in production blindly from an example: you must provision the remote store connector, metadata manager, credentials, encryption, lifecycle policies, version compatibility, error recovery, and backup/DR.

RabbitMQ Streams:

```text
retained segments → local disk of stream members
oldest segments   → removed by age/bytes retention
```

When history must outlive broker retention, **archive events** to object storage or a data lake outside RabbitMQ with a dedicated replay/rebuild mechanism. That is a valid pattern, though not identical to Kafka consumers fetching historical offsets seamlessly from a remote tier.

### 8.3. Sizing Example

Suppose:

```text
Ingress:   20,000 events/s
Average:   1,000 logical bytes/event
Retention: 90 days
```

Logical byte estimate:

\[
20,000 \times 1,000 \times 90 \times 86,400
= 155,520,000,000,000\ \mathrm{bytes}
\approx 155.5\ \mathrm{TB}
\]

At replication factor 3, local replicated footprint reaches roughly **466.6 TB** before compression, indexes, segment overhead, operating slack, and bursts. This is a **hypothetical calculation**, not a fixed property of RabbitMQ or Kafka. Real payloads may compress heavily, and producer batching/codecs vary; always measure real sizes.

Retaining 90 days at this scale across **three local broker disk copies** can cost much more than a **hot tier + remote object tier**—one reason teams turn to Kafka tiered storage or external archives. Conversely, **5 GB/day kept for 7 days** often runs cleanly on an existing RabbitMQ Streams cluster with far less operational overhead than introducing a second Kafka platform.

### 8.4. Tiered Storage Is Not Permanent Archival Either

- Total retention still **deletes segments** once total age/size expires.
- Remote object stores have lifecycles, permissions, outages, and egress fees.
- Backfills from the remote tier can be slower or costlier than local page-cache reads.
- Schema governance, PII erasure, and compliance are not solved automatically by Kafka.
- Disaster recovery across regions still requires replication/backup/restore plans.

**Boundary:** long history replayed directly via **Kafka offsets** across many teams strongly favors Kafka + tiered storage. Short-term history or an existing external archive pipeline can keep RabbitMQ Streams suitable.

## 9. Consumer Models: Native Stream Readers, Kafka Consumer Groups, and Share Groups

Never lump every consumer model into one phrase "consumer group." Distinguish **three modes**:

### 9.1. RabbitMQ Native Stream Readers

- Attach at `first`, `last`, `next`, a specific offset, or a timestamp/offset spec.
- Consumers **read non-destructively**; each consumer/group manages its own checkpoint.
- Native client supports **broker-side offset tracking** via a stable consumer name, or external app offset stores.
- **Single Active Consumer (SAC)** per stream/partition maintains **one active reader per group** for continuity across instance changes.
- **Super streams** compose multiple partition streams with native client coordination, **not the Kafka group coordinator protocol**.

### 9.2. Kafka Regular Consumer Groups

- Each group tracks offsets per `(topic, partition)`.
- Each partition is normally **assigned to at most one consumer in the group** at a time.
- When members join or leave, rebalances reassign partition ownership per group protocol.
- Offsets can commit automatically or manually; committing early drops work, committing late replays.
- Never treat an offset commit alone as proof an external side effect finished.

### 9.3. Kafka Share Groups (Supported Versions)

Share groups introduce **record-level acquisition**:

1. Consumers `poll()` available records and receive a **time-limited acquisition lock**.
2. Consumers can **ACK** success, **RELEASE** for redelivery, **REJECT** terminally, or **RENEW** locks on slow work.
3. Consumers inside one share group can **exceed the partition count**, free of the one-consumer-per-partition cap of regular groups.
4. The broker tracks **delivery attempts and record states**, while records still stay in the Kafka partition log until retention.
5. A long-pending record can hold open the **in-flight acquisition window**, creating head-of-line pressure depending on version and settings.

Share groups make Kafka far more capable for **work distribution**. Still, they **do not create RabbitMQ exchange/binding routing**, nor do they provide **per-message TTL, broker-managed DLX routing, queue priorities, or delayed delivery** matching the full RabbitMQ quorum-queue toolkit.

### 9.4. Group Semantics Selection Table

| Need | RabbitMQ Stream | Kafka Regular Group | Kafka Share Group |
| --- | --- | --- | --- |
| Track progress by offset | Yes | Yes | Uses record acquisition / progress state |
| Replay history | Yes | Yes | Depends on share-group state and topic retention |
| One active reader/partition for ordering | Native SAC/config | Partition ownership | Not the primary goal |
| Multiple workers splitting one partition's records | Not queue-style by default; use app/partitioning | Not allowed by partition ownership | **Yes** |
| Per-task independent ACK | Does not delete record | Offset commit, not per-item ACK | **Yes** |
| Remove record from log on ACK | No | No | No |
| Broker routing by headers/keys | Yes via RabbitMQ exchanges / native filters | Not via consumer group | Not via share group |
| Re-running business effects on replay | Risk exists | Risk exists | Risk exists |

**Avoid false claims:** never write "Kafka cannot do queues" or "RabbitMQ SAC equals Kafka share groups." They solve **different coordination problems**.

## 10. Retries, Poison Messages, and the Boundary With RabbitMQ Quorum Queues

Both RabbitMQ Streams and Kafka topics are **logs**, not queues where messages vanish on ACK. A failed command needing "retry in 5 minutes" normally requires **durable retry state** in the app or a dedicated work-queue lane.

### 10.1. Use a RabbitMQ Quorum Queue When…

- Each work item must be processed by **one worker** and ACKed after commit.
- Per-message **retry/delay/TTL/priority/poison handling/DLX routing** policies are needed.
- You want to separate `CapturePayment` commands from event history.
- You want queue-style per-message delivery states and retention tied to job completion.

Kafka share groups offer per-record ACK/release/reject while still aging logs by retention, not replicating the entire RabbitMQ queue feature set. With Kafka regular groups, one bad record can stall partition progress unless offloaded to an error topic/side lane before advancing the offset cleanly.

### 10.2. Event Log + Work Queue Architecture

```mermaid
flowchart TD
    API["Orders API"] --> OUT["Transactional outbox"]
    OUT --> EVENTS["Event log<br/>RabbitMQ Stream or Kafka topic"]
    EVENTS --> REPORT["Analytics/Reporting"]
    EVENTS --> AUDIT["Audit"]
    EVENTS --> DISPATCH["Command dispatcher"]
    DISPATCH --> WORK["RabbitMQ quorum work queue"]
    WORK --> W["Workers: manual ACK<br/>retry/DLX + idempotency"]
```

If you already operate a large Kafka platform, bridging from Kafka to RabbitMQ introduces bridge overhead and another failure boundary. Conversely, if you already run RabbitMQ queues/streams without needing Kafka-only features, adding Kafka purely to follow a "streaming trend" adds operational burden with uncertain payoff.

### 10.3. Dead-Letter Logic Must Be Defined at the Application Layer

When a stream consumer hits a malformed event at offset 500:

```text
Read offset 500
    ↓ permanent parse error
Persist durable error case (eventId, source stream/partition/offset)
    ↓
Option A: stop consumer and page owner
Option B: publish error record to quarantine queue/topic with confirm
    ↓ after durable handoff
Advance checkpoint according to approved skip/recovery policy
```

Never call `storeOffset(500)` **before** durable handoff and silently drop the event; nor hot-loop forever at offset 500 stalling the whole partition.

## 11. Data Safety: Replication ACK Differs From `fsync` and Business Commit

An accurate comparison places **RabbitMQ Streams**, **RabbitMQ quorum queues**, and **Kafka topics** side by side:

| Mechanism | What It Guarantees | What You Must NOT Infer |
| --- | --- | --- |
| RabbitMQ Stream publisher confirm | Record confirmed by broker after quorum replication per stream semantics | Does not have the same quorum `fsync` guarantee as quorum queues |
| RabbitMQ quorum queue publisher confirm | Quorum members wrote/flushed per quorum-queue durability semantics | That a consumer completed the business operation |
| Kafka producer `acks=all` | Leader waited for all **in-sync replicas (ISR)** per current config and `min.insync.replicas` | Does not mean `fsync` to physical disk on every ISR by default |
| Kafka idempotent producer | Prevents duplicate appends on retry within one producer/session/sequence contract | Does not deduplicate business operations across multiple producers |
| Kafka transactions / EOS | Atomic commit of Kafka output records and offsets within Kafka txn scope | Not atomic with PostgreSQL, payment gateways, or email without separate coordination |
| Business DB COMMIT | Internal business transaction committed | Does not mean RabbitMQ/Kafka publish or external side effects completed |

### 11.1. Why `acks=all` Is Insufficient With Misconfigured Replication Policy

Kafka commonly uses:

```properties
# Illustrative topic/broker policy; deploy with ISR monitoring
replication.factor=3
min.insync.replicas=2

# Kafka producer:
acks=all
enable.idempotence=true
```

If `min.insync.replicas=1`, a partition whose ISR shrinks to one keeps accepting writes per policy while **fault tolerance has degraded**. Always interpret "producer ACK" in light of **ISR/`minISR`, leader election, and topic settings**—never assume `acks=all` means a fixed majority like RabbitMQ's 2-of-3 quorum. Conversely, dropping below `minISR` rejects produces as configured.

### 11.2. RabbitMQ Streams and Kafka Share Similar Page-Cache / Disk Trade-Offs

In common default configurations, Kafka does not `fsync` every record prior to ACK, relying on replication and the OS page cache; RabbitMQ Streams similarly provide **quorum-replication confirms without quorum-queue-style `fsync`-before-confirm**. If a critical event must survive **simultaneous multi-node power loss**, evaluate the fault model and durability settings carefully rather than claiming "replicas prevent all possible data loss."

RabbitMQ quorum queues offer stronger `fsync` guarantees for work items, yet **you should not move all Kafka event history into quorum queues**: queue lifecycles, replay semantics, and storage/throughput profiles differ completely.

### 11.3. Replication Never Replaces Backups/DR

- Deleting a topic/stream or setting overly short retention still wipes history cluster-wide.
- Application bugs can publish corrupt payloads; replicas faithfully replicate **bad data**.
- Full region/site outages or compromised credentials require DR, backups, and restores.
- Kafka offers MirrorMaker 2 / managed cluster linking; RabbitMQ offers commercial/community strategies by edition, requiring explicit **RPO/RTO and ownership**.
- Never promise "zero data loss" without testing failure domains and backup restores.

## 12. Producer Dedup and Exactly/Effectively-Once: Similarities and Limits

Both systems prevent producer retries from writing **duplicate log records**, under distinct preconditions:

### 12.1. RabbitMQ Native Stream Producer Dedup

```text
stream=orders.events
producerName=orders-relay-1
publishingId=1001 → append
publishingId=1002 → append
replay publishingId=1002 → broker filters duplicate
```

Requires the **native stream protocol** with a named producer and **strictly increasing publishing IDs**. Setting AMQP `messageId` alone does not turn on broker dedup. Sending ID 5000 and then a never-appended ID 4500 under the same producer name **causes the broker to drop 4500** because it compares against the highest publishing ID. Sequence ownership and recovery are strict correctness requirements.

### 12.2. Kafka Idempotent Producer

Kafka producers attach a producer ID/epoch and per-partition sequence; brokers filter retries under idempotent producer contracts. Client configs and transactional ID/epoch fencing handle retries and restarts; **Kafka message keys** do not cause brokers to deduplicate records. Two separate producers emitting the same business event under distinct identities still produce two Kafka records.

### 12.3. Exactly-Once Read-Process-Write in Kafka

Kafka transactions commit **output records + input offsets** atomically inside Kafka, allowing a Kafka Streams topology configured with `processing.guarantee=exactly_once_v2` to reflect stream-to-stream and state-store updates once under Kafka Streams contracts. That does not mean your processing method **executes strictly once**, nor can Kafka roll back an external `chargeCustomer()` call.

```mermaid
flowchart LR
    I["Kafka source topic"] --> PROC["Kafka Streams<br/>transform/join/state"]
    PROC --> T["Kafka transaction<br/>output + offsets"]
    T --> O["Kafka sink topic"]
    PROC -. "External API side effect" .-> EXT["Gateway/Email/DB"]
```

The dashed arrow **lies outside the Kafka transaction**. External side effects still need idempotency keys, outbox/inbox tables, or reconciliation.

### 12.4. Effectively-Once Read-Process-Write in RabbitMQ Streams

RabbitMQ documents an **effectively-once** pattern: derive the output publishing ID from the input offset using a named native producer/broker dedup paired with offset tracking so replays do not append duplicate output records. This technique depends on **strict ordering, identity, and state contracts**—it is not a general distributed transaction engine for every stream reader.

```text
source stream offset=700
  → deterministic transform
  → output stream publishingId derived from source offset
  → replay offset=700
  → duplicate output publishing ID may be filtered
```

If one source record produces **multiple output records**, or involves multi-partition/multi-source joins, mapping one `sourceOffset` → one publishing ID **is no longer enough**. You must build custom sequence/state coordination for each output rather than treating this pattern as equivalent to every Kafka Streams topology.

### 12.5. "Exactly-Once" Does Not Solve Payment Side Effects

Consider:

```text
Read OrderPaid
  → call external payment capture / send email
  → commit Kafka/RabbitMQ offset
```

If the process dies **after the external call and before checkpointing** → the record replays. Neither Kafka transactions nor RabbitMQ producer dedup **refund payments or unsend emails**. You need business operation IDs, provider idempotency contracts, `UNKNOWN` reconciliation, and durable outboxes/inboxes.

**Boundary:** Kafka is usually more convenient for **transactional stream-to-stream/stateful pipelines** inside Kafka; RabbitMQ Streams work well for straightforward transforms, outbox/dedup flows, or app-managed controls. Never decide from slogans like "only Kafka has exactly-once" or "RabbitMQ gives exactly-once for all side effects."

## 13. Ecosystem Boundary: Kafka Streams, Connect, Flink, SQL Streaming

A **log broker** is not automatically a **stream processing engine**. Large systems often need stateful time-based computations:

```text
Orders stream + Payments stream
   → join by orderId within a 15-minute window
   → windowed conversion rate
   → update state store
   → emit RevenueByRegion
   → export to data warehouse/lake
```

### 13.1. Kafka's Surrounding Data-Processing Ecosystem

| Component | Role | When Needed |
| --- | --- | --- |
| **Kafka Streams** (Java library) | Stateful stream processing, topology DSL, joins/windows, KStream/KTable, local state stores + changelogs | Java apps doing continuous stateful processing needing Kafka-pipeline EOS |
| **Kafka Connect** | Source/sink connectors, distributed tasks, offset/connector management | CDC, databases, warehouses, search, object storage, SaaS integrations |
| **Apache Flink / SQL streaming** | Event-time windows, joins, watermarks, stateful compute, checkpoints | Complex event processing, event-time/out-of-order handling, multi-stream joins |
| **ksqlDB** (vendor/community ecosystem) | SQL-like stream processing around Kafka | Kafka-centric SQL workflows; check product/license/version |
| **Schema Registry** (vendor/community) | Schema versioning, compatibility checks, governance | Multiple teams/consumers evolving Avro/Protobuf/JSON Schema |
| **Tiered/managed Kafka** | Long-term history / operational abstractions | Long retention, multi-team data platforms |

**Note:** Kafka Streams is a Java library within Apache Kafka, and **Kafka Connect** is also part of the Apache Kafka project. **Flink and ksqlDB are not "built into every Kafka broker"**—they are separate engines/platforms requiring deployment and management or a managed offering.

### 13.2. Can RabbitMQ Work With Compute Engines?

Yes. RabbitMQ Streams provide an event log that **Java/Spring apps, Flink/Spark via suitable connectors**, or custom workers can consume. Yet a RabbitMQ stream **does not provide** a built-in equivalent to Kafka Streams DSL, changelog-backed state stores, SQL joins, task rebalancing, or a large connector catalog. Building it yourself means writing:

- **Windowing**, late-arrival handling, and watermarks.
- State-store checkpoints, snapshots, and restores.
- Backpressure, replays, and out-of-order event buffering.
- Deployment, logging, metrics, and schema compatibility checks for custom code.
- Idempotent downstream effects and transaction boundaries.

### 13.3. Windowed Join Example

Requirement: match `OrderPlaced(orderId=42)` and `PaymentCaptured(orderId=42)` within a **15-minute window** without miscounting late payments.

```mermaid
flowchart LR
    O["Orders events"] --> J["Stateful join - 15-minute window"]
    P["Payment events"] --> J
    J --> M["OrderConversion metric"]
    J --> L["Late/unmatched event lane"]
    STATE["Checkpointed state store - event-time policy"] --> J
```

Kafka + Kafka Streams/Flink supplies ready-made primitives for event time, state stores, and fault recovery. With RabbitMQ Streams this is **still possible** using apps/services/engines, yet **custom engineering cost** must be weighed. If a pipeline merely performs stateless **filter/map** transforms on JSON, adding a Kafka platform is unnecessary.

### 13.4. When the Connect Ecosystem Makes a Decisive Difference

An enterprise needs:

- **Debezium CDC** across hundreds of database tables.
- Ingestion into warehouses, lakehouses, search indexes, and BI tools.
- Domain schema management with compatibility enforcement.
- Connecting many app teams via managed connectors.

The Kafka Connect ecosystem can drastically cut integration effort compared to maintaining hundreds of custom adapters. Still, **not every connector offers identical exactly-once guarantees**; source offsets, sink idempotency, error topics/DLQs, and connector versions still require testing.

If you only have 3–5 services on RabbitMQ, no need for Kafka Connect, and short retention windows, RabbitMQ Streams mean **fewer moving parts** while meeting your goals.

## 14. Event Schemas, Versioning, and Contract Governance

Kafka does not mandate Avro/Protobuf, nor does OSS Kafka broker embed a Schema Registry. RabbitMQ Streams likewise do not enforce a single domain serialization format. **Schema contracts are an independent architectural concern.**

### 14.1. A Platform-Neutral Event Envelope

```json
{
  "eventId": "evt-order-42-v2",
  "eventType": "OrderPaid",
  "schemaVersion": 3,
  "tenantId": "tenant-blue",
  "aggregateId": "order-42",
  "aggregateVersion": 2,
  "occurredAt": "2026-11-28T04:30:00Z",
  "producer": "orders-service",
  "traceId": "trace-8f7e",
  "data": {
    "paymentRequestId": "pay-42",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
```

Domain IDs and fields should keep the **exact same meaning** whether at RabbitMQ offset 100 or Kafka partition-3 offset 5000. `eventId` must **never** be replaced by a Kafka partition offset, RabbitMQ delivery tag, or native producer publishing ID.

### 14.2. Governance Areas Required

1. **Stable event identity** across publish retries, migrations, and bridges.
2. **Schema evolution:** backward/forward compatibility and unknown-version handling.
3. **Partition keys:** keep `aggregateId/orderId` consistent across platforms.
4. **PII retention:** erasure/masking across replicated logs, remote tiers, and compacted records.
5. **Business timestamps** vs. broker append timestamps, time zones, and allowed lateness.
6. **Schema registry ownership** if adopted—never let pipeline availability hinge on a non-HA registry.
7. **Cross-platform header mapping:** Kafka headers, RabbitMQ AMQP properties, and message annotations do not map 1:1.
8. **Poison event strategy:** quarantine, replay, schema migration, and audit trails.

### 14.3. Payload Format vs. Wire Protocol

Two frequently confused layers:

```text
Domain payload:
  Avro / Protobuf / JSON / custom binary

Wire protocol:
  RabbitMQ AMQP 0-9-1 / AMQP 1.0 / RabbitMQ Stream
  Kafka protocol
```

A JSON or Avro payload can travel across both RabbitMQ and Kafka. That **does not** let a Kafka client speak directly to a RabbitMQ Stream listener, nor does it auto-translate AMQP headers into Kafka headers. Bridges must define explicit mappings.

## 15. Multi-Tenancy, Security, and Data Policies

Production platform comparisons also hinge on tenancy, authentication/authorization, and isolation.

### 15.1. RabbitMQ

- **Virtual hosts (vhosts)** isolate routing/queues/streams with per-user permissions.
- Supports TLS, pluggable authn/authz, and policies/quotas/limits per configuration and plugins.
- RabbitMQ Stream listeners use a distinct protocol/port from AMQP 0-9-1, requiring firewall, TLS, and advertised-host/metadata rules.
- Exchange/binding/queue permissions should separate application developers from platform operators.

### 15.2. Apache Kafka

- Topic-based ACLs/roles, with client authentication via TLS/SASL/OAUTHBEARER per setup.
- Principal/tenant isolation typically relies on **topic naming, ACLs, quotas**, or managed multi-tenancy layers.
- Kafka Connect, Schema Registry, and Flink/Kafka Streams each introduce **their own credentials, permissions, and secrets**—securing port 9092 alone is never enough.
- Tiered remote storage requires encryption, IAM/access controls, and retention/PII deletion policies outside the broker.

### 15.3. Security Configs Do Not Auto-Translate During Migration

| Requirement | RabbitMQ | Kafka |
| --- | --- | --- |
| Namespace | Vhost / queue / exchange / stream name | Topic prefixes, ACL resources, cluster/namespace conventions |
| Authorization | `configure`/`write`/`read` permissions on resources | Topic/group/transactional-ID ACLs and cluster permissions |
| TLS | AMQP/Stream listeners | Kafka listener/client TLS |
| Authentication | Users, TLS/SASL/OAuth plugins per config | SASL mechanisms, client certs, OAuth |
| Audit | Broker logs, Management/Prometheus, app events | Broker/client audits per deployment/vendor |
| Quotas | Per-user/vhost/workload limits and app budgets | Client/user quotas, partition/task caps, managed controls |
| Schema privacy | Payload retention + header hygiene | Payload retention/compaction/remote tier + schema ACLs |

**Never place `tenantId` in a message header and treat it as authorization.** Consumers and bridges must authenticate senders and verify tenant/entity ownership at explicit trust boundaries.

### 15.4. PII and the "Right to Erasure"

Append-only logs with long retention can retain PII inadvertently. Kafka compaction **does not guarantee immediate erasure of sensitive records**; RabbitMQ age/byte retention likewise cannot guarantee instant erasure across all copies and backups. You may need pseudonymization, payload encryption, external sensitive-data references, key revocation/cryptographic erasure workflows, and compliance audits—making data governance a primary architecture criterion, not an afterthought.

## 16. Operations: One RabbitMQ Cluster or Adding a Kafka Platform?

If your team already operates RabbitMQ for commands and queues:

```text
RabbitMQ cluster
  - quorum queues for work
  - classic queues where appropriate
  - streams/super streams for history and fan-out
  - existing auth/vhost/monitoring/alerts
```

Adding Kafka introduces a second full platform:

```text
Kafka platform
  - brokers / KRaft controllers
  - topics, partitions, replication/ISR
  - Kafka consumer/rebalance/lag tooling
  - Connect workers/connectors
  - Schema Registry / compute engines as needed
  - remote storage backend as needed
  - separate upgrade, DR, security, metrics, on-call ownership
```

**However:** managed Kafka can reduce self-hosting burden, or the organization may already run a Kafka data platform with SREs and connector teams. In that case, **adding RabbitMQ purely for simple event streams** can also add needless cost.

### 16.1. Operational Cost Questions

1. How many **clusters**, environments, tenants, and regions?
2. Who owns on-call, security patching, schema upgrades, and DR drills?
3. Are required source/sink connectors **vendor-supported and operable**?
4. Daily data volume, retention, replicas, remote tier/egress, replays, and fan-out read amplification?
5. Number of topics/partitions or streams/super-stream members, controller metadata/membership cost?
6. Does your team hold deeper skills in RabbitMQ BEAM/AMQP or Kafka/KRaft/JVM/Connect?
7. Do existing backup/restore and observability tools already satisfy SLOs?
8. Have you factored in **developer time, testing, migration, incident response, and legal/compliance**?

### 16.2. Avoid Context-Free "RabbitMQ Is Lighter Than Kafka" Claims

RabbitMQ's core Management UI/HTTP API and Prometheus integration are convenient; Kafka has broker CLIs, JMX, and rich UI/exporter/managed dashboards. Decide based on your **organization's actual operational tooling**, not gut reactions about BEAM vs. JVM.

### 16.3. Upgrade and Version Compatibility Are Real Risks

- RabbitMQ Streams native client/plugin versions evolve features, offset tracking, and filtering.
- Modern Kafka features such as **share groups**, KRaft-only setups, tiered storage, and consumer protocols depend on exact versions and support matrices.
- Test client compatibility matrices, rolling upgrades, schema evolution, and rollbacks in staging.
- You cannot move a Kafka transactional consumer onto RabbitMQ merely by swapping a bootstrap URL.

## 17. Fair Benchmarking: Never Compare Batched Kafka Against Unbatched Stream Sends

Claims like "Kafka is 10x faster than RabbitMQ" or "RabbitMQ Streams are 10x faster than Kafka" are **meaningless** without defining the exact workload.

### 17.1. Variables That Must Be Held Equal and Documented

| Group | Settings to Record Explicitly |
| --- | --- |
| Payload | Bytes/message, JSON/Protobuf/binary, compressed or uncompressed |
| Producer | Threads, batch size, linger/delay, in-flight budget, confirms/acks |
| Routing | RabbitMQ direct native stream vs. AMQP exchange fan-out; Kafka topic/partition |
| Replication | Replication factor, quorum/ISR, `minISR`, AZ placement |
| Durability | Rabbit stream vs. quorum queue; Kafka `acks`, flush/`fsync` policy |
| Retention | Age/bytes, segment count, active backlog/history |
| Consumers | Group counts, tail reading vs. replay, processing cost |
| Hardware | vCPU/RAM, NVMe/HDD disks, network RTT/bandwidth |
| Security | TLS enabled or disabled |
| Storage | Compression, warm/cold page cache, remote tier on/off |
| Failures | Leader loss, single replica loss, majority outage, backlog catch-up |
| Metrics | p50/p95/p99 publish confirm latency, throughput, disk/CPU, read lag, errors |

### 17.2. Read/Write Sizing Formulas

\[
B_{\mathrm{ingress}} \approx r \times s
\]

- \(r\): records/s; \(s\): average encoded bytes/record.
- Total local replicated storage roughly \(B_{\mathrm{ingress}}\times T \times RF\) before compression and storage overhead.
- Network read egress roughly \(B_{\mathrm{ingress}}\times N_{\mathrm{fullReaders}}\) when readers consume everything.

If 40 reader groups all consume every event, read costs grow substantially on **both RabbitMQ Streams and Kafka**. RabbitMQ broker-side filtering or Kafka derived topics can alter the math, though selectivity, CPU, and storage overhead must still be measured.

### 17.3. p99 Matters Most During Leader Failover

A synthetic steady-state benchmark might hit 500k messages/s, yet when a follower lags or a leader moves:

- Publisher confirmation latency spikes.
- Consumers pause and re-attach/rebalance.
- Pending buffers and outboxes grow.
- Replay/burst traffic can trigger retry storms.
- Recovery duration and duplicate business effects matter more than peak steady-state throughput.

Benchmarks must cover **steady state, catch-up, failure, and recovery**, tying directly to the SLOs/SLIs you need to prove.

## 18. When RabbitMQ Streams Are Sufficient and Sensible

An existing healthy RabbitMQ cluster with requirements such as:

- Retaining events **7–30 days** for auditing, monitoring, or straightforward rebuilds.
- 5–30 independent reader groups where consumers manage persistence/checkpoints.
- Topic-exchange routing and broker-side selective fan-out.
- Direct pairing with quorum queues for commands, retries, and DLX.
- Most services already written in Java/Spring AMQP with RabbitMQ integration.
- Stateless transforms or simple filter/map/upsert into PostgreSQL without complex windowed joins.
- Throughput and disk retention **benchmarked within SLOs**.
- No need for the Kafka Connect ecosystem or remote object-storage log tiers.

In that case, RabbitMQ Streams satisfy the goal **without introducing a second distributed platform**. That advantage holds only if the team already operates RabbitMQ reliably; never use "single broker" as an excuse to skip stream replication, storage sizing, or replay SLOs.

### Illustrative Architecture

```mermaid
flowchart TB
    P["Orders Spring service"] --> EX["RabbitMQ topic exchange"]
    EX --> S["orders.history.stream - 14D retention"]
    EX --> Q["orders.fulfillment quorum queue"]
    S --> R["Analytics reader"]
    S --> A["Audit reader"]
    Q --> W["Fulfillment workers - ACK/retry/DLX"]
    R --> DB["PostgreSQL projection"]
```

## 19. When a Kafka Platform Delivers Clear Value

A Data Platform team needs:

- Keyed **log compaction** for state changelogs and rebuilding from latest values.
- **Tiered storage** to object stores for large-scale multi-month or multi-year replay with a supported backend.
- **Kafka Streams** DSL/Processor API, local state stores, windowed joins, and stream-to-stream EOS.
- **Kafka Connect** supported connectors for CDC, data warehouses, data lakes, search, and SaaS.
- Multiple data engineering teams sharing existing topics and schema governance.
- Existing Flink/SQL streaming infrastructure standardized on Kafka connectors.
- Standardized Kafka protocol ecosystem, vendor managed services, and operational expertise.
- Sizing/benchmarks proving Kafka meets real SLOs and TCO better for the workload.

Here Kafka serves as the **event data backbone**, while RabbitMQ can continue handling **operational messaging and work queues** where they add value. Never force `CapturePayment` work commands into Kafka simply because event history lives in Kafka.

### "Need Kafka" vs. "Want Kafka" Boundary

| Stated Reason | Strong / Weak | Verification |
| --- | --- | --- |
| "We need vendor-supported CDC connectors across 40 databases" | **Strong** | Verify connector compatibility/support matrix and owning team |
| "We need 12 months of history fetched by Kafka offsets from a remote tier" | **Strong if contract matches** | Verify remote backend, cost model, and retention tests |
| "We need stateful windows/joins and EOS across Kafka topic outputs" | **Strong** | Kafka Streams / Flink POC |
| "Kafka is famous so it must be faster" | **Weak** | Apples-to-apples benchmark |
| "RabbitMQ cannot replay" | **False** | RabbitMQ Streams support replay |
| "Kafka automatically gives DLQs for every record" | **False / conditional** | Kafka share groups, connector errors, and DLQ frameworks differ |
| "We already run a Kafka data platform with SREs and Connect" | **Potentially strong** | Evaluate marginal operational cost |
| "We want to avoid deploying a second broker" | **Potentially strong for RabbitMQ** | Validate stream SLOs, retention, and current ops |

## 20. Hybrid Architecture: RabbitMQ Operational Messaging + Kafka Data Backbone

You do not have to pick **one** broker for everything. A common architecture:

```mermaid
flowchart TD
    API["Orders / Payments API"] --> DB["Business DB + transactional outbox"]
    DB --> RAB["RabbitMQ quorum queues<br/>commands/retry/DLX"]
    DB --> BR["Event publisher / bridge"]
    BR --> K["Kafka topics<br/>retained, partitioned"]
    K --> CDC["Connect / Flink / Kafka Streams"]
    K --> AUD["Audit / reporting consumers"]
    RAB --> WORK["Operational workers"]
    WORK --> DB
    CDC --> DWH["Data warehouse/lake"]
```

**Success conditions:** business events have a stable `eventId`; the business DB/outbox delivers to targets with evidence-backed retries; consumers enforce idempotency/offset tracking; and each broker has its own **SLOs, owners, monitoring, and DR**.

### 20.1. Publishing One Event to Two Targets Is Not an Atomic Transaction

```text
DB COMMIT outbox(eventId=evt-42)
  ↓
Publish RabbitMQ event/command   → ACK
  ↓
Publish Kafka topic              → timeout
```

If the process crashes after the RabbitMQ ACK and before the Kafka ACK, **it does not roll back both**. RabbitMQ may have persisted it while Kafka did not, or Kafka persisted it and the ACK was lost. Maintain **per-target delivery state**:

```sql
CREATE TABLE outbox_delivery (
    event_id UUID NOT NULL,
    destination VARCHAR(80) NOT NULL,
    status VARCHAR(40) NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY(event_id, destination)
);
```

For instance, `destination='rabbitmq-orders'` and `destination='kafka-analytics'` are tracked independently. **Never** use a single boolean `published=true` if business contracts require both destinations without a shared transaction.

### 20.2. Two Distinct Bridge Patterns

**Pattern A – RabbitMQ stream → Kafka topic**

```mermaid
flowchart LR
    S["RabbitMQ stream<br/>offset 100..."] --> B["Bridge reader<br/>batch + checkpoint"]
    B --> K["Kafka topic<br/>key=orderId"]
    K --> D["Kafka group consumers"]
    B --> STATE["Durable checkpoint map<br/>source offset → Kafka ack"]
```

The bridge reads RabbitMQ, publishes to Kafka, **awaits the Kafka broker ACK**, and only then checkpoints RabbitMQ source progress. If the bridge crashes **after Kafka ACK and before checkpointing**, the record replays → Kafka can receive a duplicate; rely on stable event IDs and consumer dedup or compatible Kafka transaction/adapter contracts.

**Pattern B – Kafka topic → RabbitMQ stream/queue**

```mermaid
flowchart LR
    K["Kafka topic<br/>partition offsets"] --> B["Bridge consumer"]
    B --> R["RabbitMQ stream or quorum queue"]
    B --> STATE["Committed Kafka offset"]
    R --> C["RabbitMQ consumers"]
```

The bridge publishes to RabbitMQ **with confirm and `mandatory`/return handling**, committing Kafka offsets only after broker acceptance. Crashing after RabbitMQ ACK and before Kafka offset commit retries and produces a duplicate, so RabbitMQ consumers must deduplicate.

### 20.3. Bridges Must Never Mutate Event Identity

```json
{
  "eventId": "evt-42",
  "source": "orders-service",
  "aggregateId": "order-42",
  "aggregateVersion": 5,
  "occurredAt": "2026-11-28T05:00:00Z"
}
```

Preserve the same `eventId`, `aggregateId`, `schemaVersion`, and business fields. The **Kafka key** can be `aggregateId` and the **RabbitMQ routing key** `order.paid`; both are routing metadata, **never replacements for `eventId`**. Record `sourceStream`, `sourceOffset`, `targetTopic`, `targetPartition`, and `targetOffset` in a bridge/audit ledger when traceability is needed.

### 20.4. Protecting Partition Order

If a single RabbitMQ stream carries total log order and a Kafka topic has multiple partitions, **global** stream order disappears on fan-out. You can preserve **per-key ordering** only if the bridge partitions on a stable key with ordered publishing. If total order across all events is required, you must trade throughput (one partition/log) or add a dedicated sequencer/ordering contract.

### 20.5. When Consumers Move Across a Bridge

RabbitMQ consumer checkpoints **do not share namespaces or semantics** with Kafka committed offsets. Any migration or bridge needs an explicit **offset map** and cutover logic. Never take `rabbitOffset=700` and commit it as Kafka offset 700; Kafka partition offsets are assigned solely by Kafka brokers.

## 21. Plan for Migrating RabbitMQ Streams to Kafka

A safe migration addresses **historical data**, **dual-write start points**, **ordering**, **checkpoints**, **duplicate side effects**, and **rollback**.

### 21.1. Phases

1. **Lock the contract:** `eventId`, `schemaVersion`, partition key, ordering, retention, consumer groups, and business invariants.
2. **Audit the source:** how much history remains in the RabbitMQ stream (`earliest/latest offset`), are there retention gaps, and which archives are needed?
3. **Provision Kafka topics:** partitions, replication factor, `minISR`, retention, compaction/tiered config, ACLs/quotas/TLS.
4. **Backfill:** bridge reads RabbitMQ from an explicit offset/checkpoint, writes to Kafka with `key=aggregateId`, and awaits ACKs.
5. **Reconcile:** verify logical `eventId` counts, duplicates, payload checksums, per-aggregate versions, and missing ranges.
6. **Dual-publish or CDC/outbox fan-out:** source of truth emits new events to prevent gaps between backfill and cutover.
7. **Shadow consumers:** run Kafka consumers against **isolated test** databases/projections without touching real payments or emails.
8. **Canary cutover:** move a small slice of traffic to treat Kafka as primary; watch lag, errors, and side effects.
9. **Migrate reader groups:** initialize each consumer group's **Kafka offset checkpoint** via mapping, never reusing raw Rabbit offsets.
10. **Rollback plan:** keep the Rabbit stream alive within retention, rely on idempotency when switching consumers, and assign a cutover owner.

### 21.2. Backfill Plus Live Events: Gap and Ordering Risks

```text
12:00:00 Backfill bridge starts from Rabbit offset 100.
12:00:05 Live publisher emits events 1000..1020.
12:00:06 Kafka live ingress receives event 1020.
12:00:10 Backfill reads offset 900 and continues.
```

Kafka can receive **live event 1020 before backfilled event 900**. If downstreams assume global append order, migration corrupts state. Enforce one of: a **pause/live cutover barrier**, **per-key ordering checks**, **event-time/watermark buffers**, or **version-aware projections**. "Backfill + dual publish" alone does not preserve relative order.

### 21.3. Classifying Migration Outcomes

| State | Meaning | Action |
| --- | --- | --- |
| Source event has target ACK | Kafka accepted | Mark bridge attempt confirmed |
| Source event not yet published | Retry needed | Keep source checkpoint / durable outbox |
| Kafka publish timed out | Acceptance unknown | `PUBLISH_UNKNOWN`; retry with stable `eventId`/dedup |
| Target has duplicate `eventId` | Retry or replay occurred | Dedup by consumer group / business key |
| Source retention gap | Insufficient history for backfill | Restore from archive/snapshot and reconcile |
| Kafka partition order differs from source | May be valid or severe | Check per-key ordering contract |
| Kafka target schema conflict | Do not apply/commit blindly | Quarantine and reprocess |
| Duplicate Kafka consumer side effect | Business incident | Pause/reconcile and fix idempotency |

### 21.4. Do Not Swap RabbitMQ Clients for Kafka Clients Through a Naive Wrapper

RabbitMQ `DeliveryTag`, `x-stream-offset`, native `OffsetSpecification`, and `publisher confirm` differ fundamentally from Kafka `ConsumerRecord.offset()`, `poll()`, `commitSync()`, `RecordMetadata`, and transactional producers. A shared abstraction helps only if it **does not hide failure semantics**. During migrations, prefer explicit per-broker adapters and test state transitions on each path.

## 22. Plan for Migrating Kafka to RabbitMQ Streams

Suppose a team running Kafka wants to move to RabbitMQ Streams because:

- Services already rely on RabbitMQ queues/exchanges and only need short-term event logs.
- They want broker-side routing and multi-protocol ingress.
- Compaction, tiered storage, and specialized connectors are unneeded.
- Archiving lives elsewhere and they want fewer operational platforms.

### 22.1. Capabilities to Audit Before Switching

1. Does the topic use `cleanup.policy=compact`? If yes, **you cannot replicate keyed latest-state retention with stream `max-age` alone**.
2. Does it use `remote.storage.enable=true` / long-history replay? If yes, verify RabbitMQ local disk and archiving capacity.
3. Which Kafka Streams, Flink, or Connect pipelines depend on the topic, and how will they connect to RabbitMQ?
4. Does the topic have 300 partitions? Verify whether RabbitMQ super-stream partition counts and placement fit.
5. How will consumer-group progress and compaction tombstones map into the new model?
6. Are Kafka EOS stream-to-stream transactions used? Which mechanism replaces those business semantics?
7. Are Kafka share groups doing per-record ACKs? Would a RabbitMQ **stream** or a **quorum queue** fit those work items better?

### 22.2. Choosing the Right Target When Migrating

```text
Kafka source topic:
  analytics/order events   → RabbitMQ stream / super stream
  compacted customer state → DB projection + stream changelog (not automatic equivalence)
  share-group job items    → RabbitMQ quorum queue if TTL/DLX/retries are needed
```

Never migrate every Kafka topic blindly into **RabbitMQ Streams**, because share-group task workloads require work-queue semantics.

### 22.3. Archive Continuity

If Kafka tiered storage held 18 months of history while the new RabbitMQ stream keeps 14 days, deploy an **archive replay service** to supply older history downstream, or get formal sign-off on changing the data-retention contract. Never shrink retention and discover 30 days later that projections can no longer rebuild.

## 23. Designing a Bridge That Prevents Duplicates and Checkpoints at the Right Time

A minimal cross-broker bridge needs an **explicit state model**:

```mermaid
stateDiagram-v2
    [*] --> SOURCE_READ
    SOURCE_READ --> TARGET_IN_FLIGHT: publish stable eventId
    TARGET_IN_FLIGHT --> TARGET_CONFIRMED: target ACK + expected route
    TARGET_IN_FLIGHT --> TARGET_UNKNOWN: timeout/disconnect
    TARGET_UNKNOWN --> TARGET_IN_FLIGHT: retry same eventId
    TARGET_CONFIRMED --> SOURCE_CHECKPOINTED: source offset persisted
    SOURCE_CHECKPOINTED --> [*]
```

### 23.1. Crash Windows

| Moment | What Happens | Protection |
| --- | --- | --- |
| Crash before target publish | Target does not have it or state unknown | Resume from source checkpoint |
| Target ACK succeeds, crash before source checkpoint | Publish may be resent | Stable `eventId` + dedup |
| Target ACK lost | `TARGET_UNKNOWN` | Retry same event; idempotent target consumer |
| Source checkpoint committed before target ACK | **Risk of losing the event** | Never commit source progress before durable target confirmation |
| Multiple source partitions processed in parallel | Checkpoints could jump over gaps | Track highest contiguous committed per partition |
| Target ACKed but RabbitMQ binding wrong | Event never reached intended stream/queue | `mandatory` returns + topology contracts |
| Kafka producer transaction commit pending | Output/offset atomicity within Kafka contract | Never assume that transaction covers RabbitMQ |
| Native Rabbit producer publishing IDs out of order | Broker may filter never-appended records | Single ordered sequence owner |

### 23.2. Example PostgreSQL Bridge Ledger

```sql
CREATE TABLE bridge_delivery_state (
    bridge_name       VARCHAR(120) NOT NULL,
    source_name       VARCHAR(200) NOT NULL,
    source_partition  VARCHAR(120) NOT NULL,
    source_offset     BIGINT NOT NULL,
    event_id          VARCHAR(160) NOT NULL,
    destination       VARCHAR(120) NOT NULL,
    status            VARCHAR(40) NOT NULL,
    attempt           INTEGER NOT NULL DEFAULT 0,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY(
        bridge_name, source_name, source_partition, source_offset, destination
    )
);
CREATE INDEX ix_bridge_event_id
  ON bridge_delivery_state(event_id, destination);
```

This is an **illustrative schema**, omitting leases/generations, payload fingerprints, dedup uniqueness, backoff, workload indexes, and retention cleanup. `source_partition` can be a stream name in RabbitMQ and `partition N` in Kafka. Never use **numeric offsets alone** as globally unique event IDs.

### 23.3. Checkpoint Commit Order

```text
read source offset=N
  → validate schema/eventId/tenant/key
  → publish target + await broker ACK / confirm
  → persist bridge delivery TARGET_CONFIRMED
  → advance source checkpoint to highest contiguous confirmed offset
```

With multiple in-flight messages on a producer, target ACK for `N+2` can arrive before `N+1`; **never checkpoint `N+2`** until `N+1` is confirmed per policy. Occasionally you must route `N+1` into a durable retry case to avoid blocking an entire partition; that must be an audited application decision, never a silent drop.

## 24. Java: Same Domain Event, Two Different Publish APIs

A Java developer can share one DTO/envelope across **two distinct client interfaces**:

```java
// Java 17+ DTO; eventId originates from a transactional outbox.
public record DomainEvent(
        String eventId,
        String aggregateId,
        int aggregateVersion,
        byte[] payload) {}
```

Never synthesize `eventId` from a `RabbitMQ offset` or `Kafka partition offset`. Below are **two standalone snippets** mainly illustrating broker confirmations. Credentials, pre-provisioned topics/streams, TLS, and error recovery are managed outside the lab.

### 24.1. RabbitMQ Native Stream Publisher

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class RabbitStreamPublishDemo {
    public static void main(String[] args) throws Exception {
        byte[] data = """
            {"eventId":"evt-42","aggregateId":"order-42","type":"OrderPaid"}
            """.getBytes(StandardCharsets.UTF_8);

        try (Environment environment = Environment.builder()
                     .host("localhost")
                     .build();
             Producer producer = environment.producerBuilder()
                     .stream("orders.events.native")
                     .build()) {

            CompletableFuture<Boolean> result = new CompletableFuture<>();
            producer.send(
                    producer.messageBuilder().addData(data).build(),
                    context -> result.complete(context.isConfirmed()));

            Boolean confirmed = result.get(10, TimeUnit.SECONDS);
            if (!confirmed) {
                throw new IllegalStateException(
                        "Rabbit stream append not confirmed");
            }
            System.out.println("Rabbit stream broker confirmed");
        }
    }
}
```

**Explanation:**

- Uses `com.rabbitmq.stream` over the **RabbitMQ Stream protocol**, typically port 5552; not AMQP 0-9-1 `basicPublish`.
- `orders.events.native` must be pre-provisioned and the native stream plugin/listener reachable.
- `CompletableFuture` bridges the callback for **one lab message**. A timeout is `PUBLISH_UNKNOWN`, not proof the append failed.
- For native producer dedup, configure a **named producer and strictly increasing publishing IDs** backed by a durable sequence; this example **does not enable dedup**.
- In production, avoid synchronous per-message `future.get` when high throughput is needed; use bounded async confirms and a durable outbox.

### 24.2. Kafka Java Idempotent Producer

```java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.serialization.ByteArraySerializer;
import org.apache.kafka.common.serialization.StringSerializer;
import java.nio.charset.StandardCharsets;
import java.util.Properties;
import java.util.concurrent.TimeUnit;

public final class KafkaPublishDemo {
    public static void main(String[] args) throws Exception {
        Properties p = new Properties();
        p.put("bootstrap.servers", "localhost:9092");
        p.put("key.serializer", StringSerializer.class.getName());
        p.put("value.serializer", ByteArraySerializer.class.getName());
        p.put("acks", "all");
        p.put("enable.idempotence", "true");
        p.put("delivery.timeout.ms", "120000");

        byte[] data = """
            {"eventId":"evt-42","aggregateId":"order-42","type":"OrderPaid"}
            """.getBytes(StandardCharsets.UTF_8);

        try (KafkaProducer<String, byte[]> producer =
                     new KafkaProducer<>(p)) {
            ProducerRecord<String, byte[]> record =
                    new ProducerRecord<>(
                            "orders.events",
                            "order-42", // stable partition key
                            data);

            RecordMetadata metadata =
                    producer.send(record).get(10, TimeUnit.SECONDS);
            System.out.printf(
                    "Kafka confirmed topic=%s partition=%d offset=%d%n",
                    metadata.topic(),
                    metadata.partition(),
                    metadata.offset());
        }
    }
}
```

**Explanation:**

- `bootstrap.servers` points to Kafka brokers, not RabbitMQ. Topic `orders.events` must exist or be auto-created per policy.
- `acks=all` must be paired with an audited **topic replication/`minISR` policy** and does not guarantee disk `fsync`.
- `enable.idempotence=true` protects retries within one Kafka producer identity/sequence, **without deduplicating two messages from two separate producer sessions sharing `eventId`**.
- `RecordMetadata.offset()` is a Kafka **partition log position**, not a RabbitMQ stream offset or domain event ID.
- `.get(10s)` shows confirmation synchronously for the lab; timeouts leave uncertain outcomes. Production needs bounded callbacks, outboxes/retries, and metrics.

### 24.3. Comparison Matrix for the Two Examples

| Question | Rabbit Native Code | Kafka Code |
| --- | --- | --- |
| Broker endpoint | Stream listener | Kafka bootstrap |
| Success signal | `context.isConfirmed()` | `RecordMetadata` from producer future |
| Partitioning | Stream / super-stream routing | Producer key/partition |
| Producer dedup | Named producer + `publishingId` if enabled | Kafka idempotent producer |
| Event identity | Payload/application property `eventId` | Payload/header `eventId` |
| Timeout | Outcome unknown | Outcome unknown |
| Consumer completed? | **Not yet** | **Not yet** |

## 25. Java: Reading and Checkpointing Differ, Yet Transaction Principles Match

### 25.1. RabbitMQ Native Stream Reader

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public final class RabbitStreamReadDemo {
    public static void main(String[] args) throws Exception {
        CountDownLatch lifecycle = new CountDownLatch(1);

        try (Environment env = Environment.builder().build();
             Consumer consumer = env.consumerBuilder()
                     .stream("orders.events.native")
                     .name("audit-reader-v1")
                     .offset(OffsetSpecification.first())
                     .manualTrackingStrategy().builder()
                     .messageHandler((context, message) -> {
                         String json = new String(
                                 message.getBodyAsBinary(),
                                 StandardCharsets.UTF_8);
                         System.out.printf(
                                 "Rabbit offset=%d body=%s%n",
                                 context.offset(), json);

                         // Demo only; production must COMMIT business
                         // and handle gaps before storeOffset().
                         context.storeOffset();
                     })
                     .build()) {

            lifecycle.await(); // demo runs until stopped
        }
    }
}
```

`first()` re-reads all records **within retention**, rather than magically resuming checkpoints. `name("audit-reader-v1")` defines the tracking identity; in production, resume cleanly by **starting from saved offsets** per client/strategy semantics rather than hard-coding `first()` unconditionally.

### 25.2. Kafka Regular Consumer (Manual Commit)

```java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.ByteArrayDeserializer;
import org.apache.kafka.common.serialization.StringDeserializer;
import java.time.Duration;
import java.util.List;
import java.util.Properties;

public final class KafkaReadDemo {
    public static void main(String[] args) {
        Properties p = new Properties();
        p.put("bootstrap.servers", "localhost:9092");
        p.put("group.id", "audit-reader-v1");
        p.put("key.deserializer", StringDeserializer.class.getName());
        p.put("value.deserializer", ByteArrayDeserializer.class.getName());
        p.put("enable.auto.commit", "false");
        p.put("auto.offset.reset", "earliest");

        try (KafkaConsumer<String, byte[]> consumer =
                     new KafkaConsumer<>(p)) {
            consumer.subscribe(List.of("orders.events"));
            while (!Thread.currentThread().isInterrupted()) {
                ConsumerRecords<String, byte[]> batch =
                        consumer.poll(Duration.ofSeconds(1));

                for (ConsumerRecord<String, byte[]> record : batch) {
                    // Demo only logs: production must commit DB effects.
                    System.out.printf(
                            "Kafka %s-%d offset=%d key=%s%n",
                            record.topic(),
                            record.partition(),
                            record.offset(),
                            record.key());
                }
                if (!batch.isEmpty()) {
                    consumer.commitSync();
                }
            }
        }
    }
}
```

`auto.offset.reset=earliest` applies only when **no valid committed offset exists** for the group; it does not force an existing group back to the beginning. Calling `commitSync()` after `println` only demonstrates the **offset API**, not durable business completion. Production must commit offsets **only after durable business outcomes**, without falsely claiming "one Kafka consumer `poll` equals one Kafka transaction."

### 25.3. Shared Rule: Commit Business Work Before Progress

```text
Read event from RabbitMQ offset N or Kafka (partition P, offset N)
  → validate schema/identity/authorization
  → DB transaction:
       INSERT processed_events(consumerGroup, eventId) unique
       APPLY business operation/projection
       COMMIT
  → advance source progress ONLY for contiguous completed events
```

If the process dies after DB commit and before stream checkpoint / Kafka offset commit, the event may **replay**. Unique event markers and business operation IDs block duplicate side effects. Checkpointing before DB commit risks **dropping effects** even while the log retains the record.

### 25.4. Demo Snippets Do Not Equal Production Exactly-Once

The snippets above **omit**:

- Schema compatibility, auth, and tenant checks.
- PostgreSQL transactions and unique constraints.
- External payment/email idempotency.
- Concurrent consumers and partition-assignment lifecycles.
- Retention-gap detection and out-of-order/gap barriers.
- Retry budgets, backoff, and quarantine lanes.
- Graceful shutdown, recovery, bounded queues, and SLO monitoring.

They illustrate **API boundaries**, not a complete transactionally guaranteed production application.

## 26. Spring Java: `RabbitStreamTemplate` and `KafkaTemplate` on Two Transports

In a Spring Boot application, the same `OrderPaid` domain event can be published over:

- **Spring AMQP `spring-rabbit-stream`** using `RabbitStreamTemplate` and `StreamListenerContainer` (RabbitMQ native stream protocol).
- **Spring for Apache Kafka** using `KafkaTemplate` and `@KafkaListener` (Kafka client protocol).

### 26.1. Dependencies and Transports Cannot Be Swapped via URL

```text
RabbitMQ:
  spring-rabbit-stream / com.rabbitmq:stream-client
  host=RabbitMQ stream listener, port typically 5552
  RabbitStreamTemplate / StreamListenerContainer

Kafka:
  spring-kafka / org.apache.kafka:kafka-clients
  bootstrap.servers=Kafka broker:9092 (lab example)
  KafkaTemplate / @KafkaListener container
```

**Never** point `RabbitStreamTemplate` at a Kafka broker or `KafkaTemplate` at a RabbitMQ Stream: wire protocols and metadata discovery differ completely.

### 26.2. Spring Kafka Producer Illustration

```java
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import java.util.concurrent.CompletableFuture;

public class OrderKafkaPublisher {
    private final KafkaTemplate<String, byte[]> template;

    public OrderKafkaPublisher(KafkaTemplate<String, byte[]> template) {
        this.template = template;
    }

    public CompletableFuture<SendResult<String, byte[]>> send(
            String aggregateId, byte[] payload) {
        return template.send("orders.events", aggregateId, payload);
    }
}
```

The Spring Kafka producer factory needs configured **serializers, `acks`, idempotence, retries, TLS/ACLs**, and a transaction ID when using Kafka transactions. `CompletableFuture` completion means only **Kafka broker acceptance**, not consumer completion of `OrderPaid`.

### 26.3. Spring Rabbit Stream Producer Illustration

```java
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import java.util.concurrent.CompletableFuture;

public class OrderRabbitStreamPublisher {
    private final RabbitStreamTemplate template;

    public OrderRabbitStreamPublisher(RabbitStreamTemplate template) {
        this.template = template;
    }

    public CompletableFuture<Boolean> send(Object event) {
        return template.convertAndSend(event);
    }
}
```

`RabbitStreamTemplate` needs an `Environment` bean, stream topology, and converters matching your Spring AMQP version. `true` means the broker confirmed the append **under stream semantics**, not an atomic transaction across PostgreSQL or payment gateways; timeouts remain unknown outcomes.

### 26.4. Application Consumers Must Keep Clear Boundaries

```text
Rabbit native stream:
  StreamListenerContainer
    → listener
    → business DB transaction
    → storeOffset / resume policy

Kafka regular group:
  @KafkaListener container
    → listener
    → business DB transaction
    → acknowledge / commit offset
```

Spring container acknowledgements, native stream tracking, and Kafka group offsets carry **different contracts**; hiding them behind a generic `commit()` interface obscures replay and duplicate semantics. **Supporting both brokers** demands explicit adapters and integration tests per transport.

### 26.5. Broker-Agnostic Spring Application Structure

Separate:

```text
Domain service:
  process(OrderPaid) → business DB transaction

Rabbit adapter:
  read Rabbit record → parse schema → Domain service

Kafka adapter:
  read Kafka record → parse schema → Domain service

Idempotency repository:
  UNIQUE(consumerGroup, eventId) + business operation invariant
```

This lets you migrate transports without rewriting business domain code. However, **offsets, transactions, and retries** must still be handled explicitly by each adapter rather than assuming identical QoS across transports.

## 27. Observability: Kafka Consumer Lag and RabbitMQ Stream Retention Gaps

One invariant holds everywhere: every reader has a **latest append position** and **committed progress**, though collection differs:

| Dimension | RabbitMQ Streams | Kafka |
| --- | --- | --- |
| Append progress | Latest stream/partition offset | Topic-partition end offset |
| Reader progress | Native tracked offset or external DB | Consumer group committed offset |
| Consumer lag | Approx. end minus committed (per stream/partition) | End offset minus group committed offset |
| Group ownership | Native consumer names / SAC / super-stream abstractions | Group coordinator / assignment / share-group state |
| Retention loss | Earliest retained stream offset passes checkpoint | Log start offset passes committed offset |
| Publish outcome | Stream confirm ACK/NACK/UNKNOWN | Producer ACK/exception/UNKNOWN |
| Disk/replication | Stream segment storage, member health | Partition logs, ISR, tiered store state |
| Connector lag | Application bridge lag | Kafka Connect source/sink task lag |
| Stream compute | App processing status | Kafka Streams / Flink state/counters/changelogs |

### 27.1. Never Count Only Retained Messages

A RabbitMQ Stream holding 20 million records could have Billing right at the tail while Audit lags two days behind. The same holds for a Kafka topic with 30-day retention. Retained records **do not equal unprocessed work backlog**, nor do they reveal whether any consumer finished.

### 27.2. Gaps to Monitor

```text
Rabbit stream:
  earliest retained = 1000
  latest = 4000
  Analytics committed = 3900
  Billing committed = 1200

Kafka topic partition:
  log start = 2000
  end = 5000
  Analytics group committed = 4950
  Billing group committed = 2500
```

Compute metrics per namespace. On RabbitMQ, Analytics has tiny lag while Billing has razor-thin **retention headroom**, risking its checkpoint falling behind `earliest retained`. On Kafka, monitor `log start offset` just as closely, especially when topic or remote retention changes.

### 27.3. Essential Metrics and SLOs

```text
event_publish_confirm_latency_seconds{broker,stream_or_topic}
event_publish_unknown_total{broker,reason}
consumer_lag_records{broker,consumer_group,partition}
consumer_lag_age_seconds{broker,consumer_group}
earliest_retained_offset{broker,stream_or_topic,partition}
consumer_checkpoint_age_seconds{consumer_group}
retained_storage_bytes{broker,stream_or_topic}
bridge_pending_records{source,target}
bridge_oldest_pending_seconds{source,target}
schema_conflict_total{event_type}
business_effect_duplicate_skipped_total{effect_type}
business_effect_conflict_total{effect_type}
```

These are **suggested application metrics**, not all built-in RabbitMQ or Kafka metric names. Avoid high-cardinality labels like `eventId`, `orderId`, or `customerEmail`. Store IDs inside structured logs or audit stores with retention and RBAC.

### 27.4. Pre-Cutover Dashboard Review

Before switching brokers, capture baselines for:

- Current p95/p99 publish confirm latency.
- Producer throughput, in-flight count/bytes, and retry/timeout rates.
- Consumer groups, p95/p99 lag, and max observed outages.
- Retention duration/bytes, storage/replica placement, and network cost.
- Duplicate/replay incidents and business side-effect counts.
- Kafka Connect/Schema Registry/Flink availability where used.
- Production incident response and rollback/RPO/RTO metrics.

After cutover, compare **identical SLIs**—never compare a Kafka `messages/s` chart against a RabbitMQ `consumer ACK/s` chart to declare a winner.

## 28. Runbook: Reader Loses Ability to Replay After Retention Change

**Symptom:** RabbitMQ reader wants to resume stream offset=700 while earliest retained=950; or Kafka group committed=8,000 while topic log start=9,000.

### Step 1 — Verify the Gap

- Correct broker, vhost, topic/stream, partition, and consumer group?
- Does the checkpoint mean **last processed** or **next to read**?
- Did retention age/bytes or Kafka compaction/tiered policies change?
- Are source `eventId`/payloads present in a valid archive or remote tier?
- Did an operator force-reset a committed offset or rename the consumer?

### Step 2 — Never Auto-Skip

If a reader missed records, **do not reset the offset to latest and report complete**. For payments or ledgers, missing events cause severe corruption; pause the projection, mark it `DEGRADED`, and log an incident with an owner.

### Step 3 — Pick the Recovery Source

| System | Viable Sources |
| --- | --- |
| RabbitMQ stream, history intact | Replay from earliest or valid offset |
| RabbitMQ pruned by retention | Archived events, source DB/outbox, snapshots, and repair |
| Kafka with local log intact | Seek/reset offset for the right group/partition |
| Kafka with remote tier | Fetch historical offsets from remote tier if policy/backend still holds data |
| Kafka past total retention | Separate archive/backup/source of truth; broker cannot restore pruned records |

### Step 4 — Idempotent Repair

Backfill into a **dedicated projection scope** or enforce unique `(group, eventId)` and business version checks. When replaying `PaymentCaptured`, **never re-call gateway capture**. Once the gap closes, reconcile event counts/checksums, business aggregates, and committed offsets before clearing alerts.

### Step 5 — Prevent Recurrence

Set `retention SLO = max downtime + catch-up + margin`, size byte caps from peak rates, alert on earliest-retained vs. committed offsets, gate policy edits, and assign archive ownership.

## 29. Runbook: RabbitMQ ↔ Kafka Bridge Loses Confirms or Spikes Duplicates

**Symptom:** Kafka sink ACK timeouts, delayed RabbitMQ confirms, bridge replaying identical events, downstream invoice/revenue counters climbing unexpectedly.

### Step 1 — Separate Publish Attempts From Business Events

Trace:

```text
eventId=evt-42
source=RabbitMQ orders.events.stream offset=1002
destination=Kafka orders.events partition=3
bridgeAttempt=att-77
destinationOutcome=PUBLISH_UNKNOWN
```

If `RecordMetadata` or a RabbitMQ ACK exists for that attempt while the source checkpoint remains uncommitted, duplicates come from the crash window **after destination ACK and before checkpoint**.

### Step 2 — Classify the Duplicate Type

| Symptom | Explanation |
| --- | --- |
| Same `eventId` at two Kafka offsets | Producer replay after `UNKNOWN` or dual publishers |
| Two different `eventId`s for the same business operation | Upstream minted a new idempotency key |
| Same source offset re-sent by the bridge | Checkpoint uncommitted or misconfigured |
| Kafka producer retried same record without duplicate offsets | Idempotent producer worked as intended |
| Rabbit native producer publishing IDs not strictly increasing | Broker may filter valid records—risk of **missing** rather than duplicates |
| Target RabbitMQ ACKed yet wrong stream/queue | Routing, topology, or missing `mandatory` return contract |

### Step 3 — Protect the System

1. Throttle or pause bridge intake if pending in-flight/`UNKNOWN` exceeds budget.
2. Never delete source events/offset state or mutate `eventId`s to "hide duplicates."
3. Pause **external-effect workers** if double-charging is possible.
4. Inventory source and target `eventId`s, acknowledgements, checkpoints, and business DB unique markers.
5. Retry with the exact `eventId`, backoff/jitter, and verified target contract.
6. Upon recovery, run a reconciliation report confirming zero lost ranges.

### Step 4 — Root Cause and Rollback

Inspect source retention, target replication/ISR/quorum, network/TLS, schema conflicts, processor crashes, checkpoint races, broker throttling, and bridge connector versions. If a new bridge has not proven correctness, roll back along the **designed barrier/cutover plan**—never leave two pipelines concurrently firing external side effects without idempotency.

## 30. Case Study: From "RabbitMQ Streams Are Enough" to "Kafka Adds Clear Value"

A retail company runs RabbitMQ for Order, Billing, and Fulfillment. Analytics wants clickstream and cross-team data pipelines. There are three phases (all numbers are **hypothetical teaching examples**, not real benchmarks):

### 30.1. Phase A — Short-Term Event History Need

```text
Existing RabbitMQ: 3 nodes
Order events:      500 events/s average
Payload average:   1 KiB
History:           7 days
Readers:           Billing (projection), Audit, Reporting v1, Fraud
Transforms:        filter/map/upsert into PostgreSQL
Commands:          payment/fulfillment retries via quorum queues
```

Estimated logical history:

\[
500 \times 1024 \times 7 \times 86,400
\approx 309.7\,\mathrm{GB}
\]

Before replication/disk overhead; 3 replicas need substantially more capacity. Still, this can fit RabbitMQ Streams comfortably **if disks, networks, and benchmarks meet SLOs**. Four readers wanting replay do not justify adding Kafka yet. The team chooses:

```mermaid
flowchart LR
    ORD["Orders + outbox"] --> EX["RabbitMQ exchange"]
    EX --> S["orders.history.stream - 7D"]
    EX --> Q["orders.payments.work quorum queue"]
    S --> A["Audit"]
    S --> R["Reporting"]
    Q --> P["Payment worker"]
```

**Rationale:** keep one broker, reuse routing, consumer/backpressure/ops skills, add native stream readers and retention alerts. No need for Kafka Connect, compaction, tiered storage, or stateful SQL streaming.

### 30.2. Phase B — Data Platform Changes the Problem

A year later, new requirements arrive:

- CDC from **40 databases**, using many source/sink connectors across data teams.
- **12-month** clickstream retention and warehouse/lake replay.
- Keyed customer/account **changelogs** using compacted data.
- Joining orders, payments, and returns with **event-time windows** and state recovery.
- Multiple Data Science and BI teams needing self-serve access and schema governance.

While RabbitMQ Streams could still **store logs**, building compaction, archiving, CDC, windowed state, and schema governance from scratch would inflate dev and ops cost. The team adopts a Kafka platform:

```mermaid
flowchart TB
    DB["40 source databases"] --> CDC["Kafka Connect CDC"]
    CDC --> K["Kafka topics"]
    APP["Order events"] --> BR["Outbox publisher / bridge"]
    BR --> K
    K --> STREAMS["Kafka Streams/Flink<br/>joins/windows"]
    K --> COMPACT["Compacted keyed changelog"]
    K --> TIER["Tiered history storage"]
    STREAMS --> DWH["Warehouse/lake"]
    APP --> RAB["RabbitMQ quorum queues<br/>operational commands"]
```

**Sound choice:** Kafka powers the data backbone, CDC, stateful compute, and long history, while RabbitMQ queues retain payment and fulfillment commands. Not because "RabbitMQ got too slow" or "Kafka beats everything," but because **Kafka fits the new requirement set**.

### 30.3. Phase C — Migration Causes Duplicate Revenue

The team enables dual-publishing without a stable event ID:

```text
09:00:00  OrderPaid(order-42) → RabbitMQ stream eventId=evt-R-1.
09:00:00  Same business event → Kafka eventId=evt-K-9 (new UUID).
09:00:01  RabbitMQ billing consumer records revenue +125000.
09:00:02  New Kafka revenue projection records revenue +125000.
09:00:03  Dashboard sums both projections without scoping by source.
09:00:04  Reported revenue is doubled.
```

Even when `evt-R-1` and `evt-K-9` carry identical payloads, deduplicating on `eventId` **fails to recognize the same logical event**. Moreover, **both projections can be valid independently** inside separate namespaces, whereas a dashboard adding both as two separate transactions is wrong. You need a defined **source of truth and cutover boundary**, not just broker tweaks.

### 30.4. Required Fixes

1. Mint `eventId=evt-order-42-paid` once inside the **transactional outbox**.
2. Send that exact identity to both RabbitMQ and Kafka; keep `aggregateId=order-42` as the Kafka partition key.
3. Track publish attempts and ACKs separately per destination, retrying with the same ID.
4. Build the shadow Kafka projection in an **isolated database/table scope** rather than feeding production financial dashboards immediately.
5. Reconcile event IDs, amounts, and aggregate versions across both paths; report discrepancies.
6. Cut over at an audited barrier (event timestamp or source offset), selecting **one source of truth** for production reporting.
7. Enforce unique business transaction keys in Billing/Revenue—not just `eventId`—to absorb legacy batches with mismatched IDs.
8. Until Kafka hits full SLO, connector, and DR readiness, keep the RabbitMQ stream path ready for rollback without re-running payments.

### 30.5. Sample Architectural Decision Record (ADR)

| Criterion | RabbitMQ-Only Option | Kafka-Only Option | Hybrid Option |
| --- | --- | --- | --- |
| Operational work queues | Strong with quorum queues | Share groups handle some cases; lacks full RabbitMQ toolkit | RabbitMQ |
| 7-day event replay | Strong with Streams if SLO met | Strong | Both / during migration |
| Long remote retention | Needs separate archive | Strong with supported tiered backend | Kafka |
| Compacted keyed changelog | Must build custom projection/snapshot | Built-in topic compaction | Kafka |
| CDC/Connect ecosystem | Needs external adapters/connectors | Strong with Kafka Connect | Kafka |
| Stateful windows/joins | Custom app/external processor | Kafka Streams / Flink | Kafka |
| Added ops complexity | Low if RabbitMQ already exists | Low if Kafka already exists | **Higher**; bridge needs an owner |
| Time to value in Phase A | Fast | Extra platform setup needed | Unnecessary upfront |
| Time to value in Phase B | Heavy custom engineering | Reasonable | Often best when keeping work queues |

**Case conclusion:** architectural decisions can **evolve over time** without contradiction. RabbitMQ Streams were right in Phase A; Kafka added clear value in Phase B; hybrid wins only when **ownership and data boundaries stay sharp**, never via uncontrolled dual-writes.

## 31. Comparative Lab Exercises: RabbitMQ Streams vs. Kafka

**Environment requirements:** RabbitMQ Streams and Kafka running as **two isolated lab brokers**, with test vhosts/topics and matching Java clients. Kafka share groups require a compatible version (4.2+); tiered storage requires a storage backend—if unavailable in the lab, **design on paper or mock it**, never enabling remote storage recklessly. Never touch production, send real payments/emails, fill disks, or break quorum on shared clusters. Record **`eventId`, source/target offsets, partitions, consumer groups, publish ACK/UNKNOWN, and business effect counts** after every exercise.

### Exercise 1 — Same Event Replayed on Both Brokers

1. Create RabbitMQ stream `orders.lab.stream` with test retention and a two-partition Kafka topic `orders.lab`.
2. Publish 10 events with `eventId=evt-1..evt-10` and `orderId` as key.
3. Have RabbitMQ consumer A read from the beginning, and Kafka consumer B read with `auto.offset.reset=earliest` in a new group.
4. Restart readers starting from the earliest retained position.
5. Verify both can replay event history.

**PASS:** replay works on both; business dedup is not guaranteed just because brokers support replay.

### Exercise 2 — Comparing Stream Offsets and Kafka Partition Offsets

1. Record the Rabbit stream offset and Kafka `(topic, partition, offset)` for every `eventId`.
2. Sort externally by `eventId`/`aggregateVersion`.
3. Observe that both systems assign independent offsets and Kafka namespaces per partition.
4. Build an `eventId → positions` mapping table.

**PASS:** never pass Rabbit offsets to commit Kafka group offsets.

### Exercise 3 — RabbitMQ Exchange Routing

1. Create a RabbitMQ topic exchange `orders.events`.
2. Bind `order.*` to stream A and `order.paid` to queue B.
3. Publish `order.created`, `order.paid`, and `payment.failed`.
4. Verify only matching targets receive each event.
5. Add a binding for a new subscriber without modifying the producer.

**PASS:** broker-side routing is a distinct strength of RabbitMQ.

### Exercise 4 — Kafka Producer Key-Based Partitioning

1. Create a 3-partition topic.
2. Publish `OrderCreated/OrderPaid/OrderShipped` with the same key `order-42`.
3. Verify all events with the same key land in one partition under constant partitioning config.
4. Test other keys and observe distribution.
5. Document exact client versions and key serialization so tests never overgeneralize across partitioners.

**PASS:** Kafka routes partitions by producer key rather than RabbitMQ exchanges.

### Exercise 5 — RabbitMQ Age/Byte Retention

1. Configure a lab stream with a small `max-length-bytes`.
2. Publish records large enough to trigger segment rotation.
3. Record earliest retained offset and latest appended offset.
4. Have a slow consumer attempt to read from a pruned offset.
5. Verify the app detects a **retention gap** rather than skipping silently.

**PASS:** RabbitMQ retention operates per segment and never waits for slow readers.

### Exercise 6 — Kafka Delete Retention

1. Create a lab topic with `cleanup.policy=delete` and short retention suitable for the lab.
2. Publish records and observe `log start offset` advancing after segment cleanup.
3. Have an older consumer group try resuming prior to log start.
4. Check error/reset policies and capture evidence of lost records.

**PASS:** Kafka likewise does not preserve history infinitely just because offsets exist.

### Exercise 7 — Kafka Compaction vs. RabbitMQ Byte Retention

1. Create a compacted test Kafka topic with key `user-42`.
2. Publish multiple versions for that key plus `user-43`.
3. Observe segment-based async compaction; do not expect instant removal.
4. Publish the same data to a Rabbit stream and observe it does not retain only the latest value per key.
5. Design a PostgreSQL projection to achieve keyed latest state with Rabbit.

**PASS:** compaction is a distinct primitive, not Rabbit `max-age`.

### Exercise 8 — Kafka Tiered Storage: Safe Configuration Review

1. Review Apache Kafka 4.4 tiered storage docs.
2. Check whether the lab has a supported `RemoteStorageManager` implementation.
3. If not, model the config and sizing on paper; **do not** turn on topic remote storage.
4. If an authorized staging cluster has it, test fetching a historical segment from the remote tier.
5. Compare with Rabbit local retention + external archive solution.

**PASS:** never claims tiered storage works out of the box without a backend.

### Exercise 9 — Multiple Independent Consumer Groups

1. RabbitMQ stream: create `billing-reader` and `audit-reader` with separate names and checkpoints.
2. Kafka: create `billing-group` and `audit-group` on the same topic with independent offsets.
3. Advance Billing to the tail while pausing Audit mid-history.
4. Verify Billing neither skips Audit forward nor forces early retention deletion.
5. Monitor lag and retention headroom for each group.

**PASS:** reader progress remains independent in both systems.

### Exercise 10 — Kafka Regular Group vs. Share Group

1. Create a 2-partition Kafka topic.
2. With a regular group, run 4 consumers and observe partition assignments and idle members.
3. On a Kafka version supporting share groups, run a **`KafkaShareConsumer`** lab with record-level acquisitions.
4. Verify more than 2 share consumers receive work and ACK/release per API.
5. Inspect lock timeouts and redeliveries on consumer crash.

**PASS:** share groups lift the regular-group parallelism cap, yet do not equal RabbitMQ DLX/TTL.

### Exercise 11 — Replay After DB Commit Before Checkpoint

1. Have a Rabbit stream or Kafka consumer read `evt-11`.
2. In a DB transaction, insert a unique processed marker and update a projection.
3. Inject a crash before committing the offset.
4. Restart and re-read `evt-11`.
5. Verify the business effect count stays 1.

**PASS:** broker replay causes zero duplicate business effects when idempotency is in place.

### Exercise 12 — RabbitMQ Named Producer Dedup

1. On a native stream lab, create named producer `"bridge-lab-1"`.
2. Publish IDs 1, 2, 3 in order; retry ID 3.
3. Observe the broker filtering the repeated publishing ID.
4. In a separate lab stream, publish ID 10 followed by never-appended ID 4.
5. Document the risk of dropping event 4 due to the high-watermark filter.

**PASS:** requires strictly monotonic publishing IDs and a single durable sequence owner.

### Exercise 13 — Kafka Idempotent Producer Does Not Prevent Duplicate Business Events

1. Publish `evt-13` via a Kafka producer with `enable.idempotence=true`, simulating a retry of the same record.
2. Observe producer/broker sequence protection in the lab.
3. Create **two separate Kafka producers** emitting the same logical `evt-13`.
4. Verify Kafka can store both records from the two producers.
5. Have consumers use a `(group, eventId)` marker to prevent duplicate business effects.

**PASS:** idempotent producers guard a single session/identity contract, not global event dedup.

### Exercise 14 — Lost Destination Confirm in Rabbit → Kafka Bridge

1. Source Rabbit stream holds `evt-14` at offset 140.
2. Bridge publishes to Kafka and mocks a lost ACK before source checkpointing.
3. Restart the bridge and re-read source offset 140.
4. Republish with the same `eventId=evt-14`; Kafka may receive a duplicate record.
5. Idempotent Kafka sink consumer executes only one business operation.

**PASS:** never checkpoint source before target confirmation; retries keep stable `eventId`.

### Exercise 15 — Lost Rabbit Publisher Confirm in Kafka → Rabbit Bridge

1. Kafka topic holds `evt-15`.
2. Bridge reads Kafka and publishes via Rabbit AMQP with `mandatory=true` and confirms.
3. Mock a lost Rabbit ACK after the message was routed/accepted.
4. Hold off committing the Kafka offset until outcome is resolved or a durable recovery record exists.
5. Republish with the same event ID; Rabbit consumer uses inbox dedup.

**PASS:** never declare a Rabbit message failed solely on a publisher timeout.

### Exercise 16 — Kafka Streams Exactly-Once vs. External Side Effects

1. Build a simple Kafka Streams topology from `orders.lab` → `orders.summary.lab`.
2. Configure `processing.guarantee=exactly_once_v2` on a supported Kafka staging cluster.
3. Restart mid-processing / across transaction boundaries and verify output/offset consistency.
4. Add an external email mock after the transform; inject a timeout after provider acceptance.
5. Prove the Kafka transaction **does not roll back the external email mock**.

**PASS:** Kafka read-process-write EOS has clear transaction boundaries.

### Exercise 17 — Rabbit Effectively-Once Transform

1. Create source stream, output stream, and a named output producer.
2. Map source offset to output publishing ID under a **one-input → one-output** rule.
3. Inject a crash after output append and before source checkpoint.
4. Replay the source offset and verify duplicate output is filtered by the broker.
5. Try one-to-many outputs and explain why custom ID mapping/coordination is needed.

**PASS:** understands conditional effectively-once without equating it to Kafka transactions.

### Exercise 18 — Rabbit → Kafka Migration Out-of-Order Exposure

1. Source stream holds offsets 100–200 and receives live appends.
2. Backfill 100–150 into Kafka while a live producer writes event 201 to Kafka.
3. Observe Kafka can receive event 201 before 151.
4. Add a **cutover barrier** or aggregate version gate.
5. Reconcile `orderId`, `aggregateVersion`, and `eventId`.

**PASS:** dual-write/backfill does not preserve global order on its own.

### Exercise 19 — Kafka → Rabbit Migration Keeps Schema, Loses Compaction

1. A compacted Kafka topic holds keyed user state updates.
2. Bridge records into a Rabbit stream with `max-age`.
3. Publish multiple versions for the same user.
4. Observe the Rabbit stream keeps all versions inside retention rather than **only latest by key**.
5. Add a DB state projection/snapshot and matching retention policy.

**PASS:** never confuses Rabbit age retention with Kafka log compaction.

### Exercise 20 — Kafka Share Group Does Not Create a DLX

1. On a supported Kafka share-group lab, publish a poison record.
2. Have the share consumer classify the error and call `REJECT` per API/policy.
3. Verify the record terminates in the share group without **automatically landing in a RabbitMQ-style DLQ**.
4. Persist a durable error record or publish to a quarantine topic with broker ACK.
5. Compare with RabbitMQ quorum queue reject/DLX behavior in a separate lab.

**PASS:** understands record-level ACK does not equal the full RabbitMQ work-queue toolkit.

### Exercise 21 — Unbiased Throughput Benchmark

1. Match payload size, data volume, replication factor, consumers, and TLS across both systems.
2. Run Rabbit **native Stream protocol**—never pit unbatched AMQP single-message publishes against a batched Kafka producer.
3. Use matching Kafka producer batching/acks and Rabbit publisher confirms; record exact configs.
4. Measure p50/p95/p99 publish ACK latency, records/s, disk/network, and reader lag.
5. Run catch-up/backlog tests with slow readers.
6. Frame conclusions strictly within the tested **hardware/workload**, without universal claims.

**PASS:** benchmark includes full configs and reproducible data.

### Exercise 22 — Retention and Storage Cost Modeling

1. Assume `10k records/s`, 500 bytes average, 30-day retention.
2. Compute logical bytes and estimate local replicated bytes for RF=3.
3. Model Kafka hot/remote tier costs with a supported backend, including object-store requests/egress.
4. Model Rabbit Streams local storage + archive pipeline cost.
5. Add 3x peak bursts, concurrent readers, and justified compression assumptions.
6. Analyze failure behavior on disk alarms and readers falling behind retention.

**PASS:** estimates total cost rather than raw single-copy disk pricing.

### Exercise 23 — Cross-Platform Schema Evolution

1. Define `OrderPaid` schema v1 with `amountMinor`/`currency`.
2. Add v2 field `captureRequestId`, defining defaults/compatibility.
3. Publish a mixed v1 and v2 batch across a bridge.
4. Verify Java/Spring consumers read safely or quarantine unsupported versions.
5. Preserve the same `eventId` instead of minting new IDs on schema translation.

**PASS:** schema evolution neither creates phantom business operations nor drops events.

### Exercise 24 — Writing an Evidence-Backed ADR

1. Draft a spec needing 10-day history, 5 readers, filter/map, and an existing RabbitMQ cluster.
2. Draft a spec needing 24-month replay, compaction, CDC, joins, and 40 source systems.
3. Build a decision matrix for Rabbit-only, Kafka-only, and Hybrid.
4. Score SLOs, TCO, connector availability, schema governance, DR, and migration risk.
5. Recommend choices **per phase**, avoiding one-size-fits-all dogma.
6. Back the ADR with POCs and required failure injections.

**PASS:** selects based on requirements and operations, never brand labels.

### Lab Acceptance Matrix

| Item | Evidence |
| --- | --- |
| Log/replay | Both systems replay retained history |
| Mapping | Kafka and Rabbit offsets stay in separate namespaces |
| Routing | Rabbit broker-side bindings vs. Kafka producer partition keys |
| Compaction | Kafka keyed cleanup; Rabbit retention does not replace it |
| Long history | Tiered backend preconditions and archive plans verified |
| Consumers | Regular groups, SAC, and share groups match semantics |
| Producer dedup | Named publishing IDs / Kafka producer sequences respect limits |
| EOS | Kafka transactions / Rabbit effectively-once bounded accurately |
| Bridge | Source checkpoints only after target ACKs; duplicates deduped |
| Migration | Preserves per-key ordering and old retained history |
| Monitoring | Lag, earliest retained, storage, p99 confirms |
| ADR | Covers SLOs, TCO, ops owners, risks, and benchmarks |

## 32. Review Questions and Architecture Interview Exercises

1. Why is "RabbitMQ only has queues, Kafka only has logs" no longer accurate?
2. How does a RabbitMQ stream differ from a quorum work queue once a consumer ACKs?
3. Which limitation of regular consumer groups were Kafka share groups introduced to solve?
4. Do Kafka 4.2+ share groups support per-record acknowledgement?
5. Does a Kafka share-group ACK immediately erase records from disk?
6. Does a RabbitMQ stream map precisely to a Kafka topic or a partition? What are the limits of this mapping?
7. How are RabbitMQ super streams and Kafka partitioned topics similar and different?
8. Can you convert `RabbitMQ offset=700` directly to `Kafka offset=700` and land on the same event?
9. How do RabbitMQ exchanges/bindings differ from Kafka producer partitioning?
10. Does AMQP `mandatory=true` catch a missing RabbitMQ stream binding if another queue matches?
11. Does routing one event into three RabbitMQ streams multiply storage roughly threefold?
12. Under what conditions do both RabbitMQ Streams and Kafka allow replay?
13. What does Kafka log compaction do for a keyed changelog?
14. Does Kafka compaction immediately keep strictly one record per key on every write?
15. Why can compaction be wrong for immutable audit event histories?
16. Is RabbitMQ Stream `max-age=7D` equivalent to Kafka `cleanup.policy=compact`?
17. When should you use a Rabbit stream + PostgreSQL projection instead of a Kafka compacted topic?
18. How does Kafka tiered storage help with multi-month or multi-year history?
19. Does OSS Apache Kafka 4.4 ship a remote object-store implementation working out of the box?
20. Is Kafka tiered storage permanent archival?
21. Once Kafka total retention deletes a record, is it guaranteed to remain in the remote tier?
22. When a RabbitMQ stream keeping only local segments needs 18 months of retention, what must you add?
23. Do RabbitMQ native Stream clients speak the Kafka wire protocol?
24. How does enabling the RabbitMQ Stream plugin differ from declaring a `stream` queue via AMQP 0-9-1?
25. How does the Kafka Streams Java library differ from a Kafka broker?
26. Is Kafka Connect part of the Apache Kafka ecosystem? Which checks apply to individual connectors?
27. Are Flink and ksqlDB automatically bundled inside every Kafka broker?
28. Within what boundary does Kafka Streams `exactly_once_v2` hold?
29. Can a Kafka transaction roll back an email already sent via an external provider?
30. How does RabbitMQ effectively-once stream processing relate source offsets to output publishing IDs?
31. Why does one-input-to-many-outputs require more complex coordination and idempotency?
32. Which fields drive native RabbitMQ producer dedup? Is it turned on automatically by `messageId`?
33. If a named Rabbit publisher sends ID 10 and then a never-appended ID 4, what is the risk?
34. Does a Kafka idempotent producer deduplicate two business events emitted by two independent producers?
35. Does Kafka producer `acks=all` mean `fsync` on every physical disk?
36. How does Kafka `min.insync.replicas` affect write confirmations?
37. How do RabbitMQ quorum-queue publisher confirms differ from RabbitMQ stream confirms regarding disk flushing?
38. Why don't replicated logs in either system replace backups and DR?
39. In a regular Kafka consumer group, is active parallel membership capped by partition count?
40. Do Kafka share groups completely replace RabbitMQ work-queue TTL, delays, DLX, and priority?
41. Does RabbitMQ stream Single Active Consumer guarantee external side effects execute once?
42. Why use `orderId` as a partition key when per-order ordering is required?
43. Is there global total order across Kafka partitions or RabbitMQ super stream partitions?
44. During a Rabbit → Kafka backfill while live publishing runs, how can out-of-order arrivals happen?
45. Why must a bridge checkpoint the source only after target ACK/confirm?
46. If a bridge crashes after target ACK and before source checkpointing, what happens?
47. Why must schema registries and event envelopes be designed independently of brokers?
48. Does low Kafka consumer lag prove business operations completed?
49. How are retention gaps detected on each broker, and how should you recover?
50. Name three requirements where Kafka adds clear value over an existing RabbitMQ Streams setup.
51. Name three requirements where RabbitMQ Streams are enough without adding Kafka.
52. Does migrating a `cleanup.policy=compact` topic directly to a Rabbit stream with `max-age` preserve semantics?
53. Why is routing via Kafka topic-name regexes different from a RabbitMQ headers exchange?
54. Is managed Kafka always cheaper than self-managed RabbitMQ? What costs must be included?
55. Why is benchmarking a batched Kafka producer against AMQP per-message synchronous confirms unfair?
56. When multiple consumers read the same history, what network read amplification occurs?
57. Does a Kafka share-group per-record ACK delete the record from the topic?
58. Can a complex Kafka Streams windowed join be implemented over a Rabbit stream, and who owns the compute engine?
59. Can old Kafka consumer-group offsets be copied as raw integers into RabbitMQ's consumer offset store?
60. In a broker ADR, why can it be right to pick RabbitMQ-only in year one and hybrid in year two?

### Concise Answer Guide

| Question | Short Answer |
| --- | --- |
| 1 | RabbitMQ has streams/super streams; Kafka has share groups |
| 2 | Streams are non-destructive; quorum work queues complete/remove on ACK |
| 3 | Scaling workers past partition count, per-record acquisition |
| 4 | Yes in supported versions |
| 5 | No; topic retention governs disk lifetime |
| 6 | Streams resemble partitions yet are standalone named objects |
| 7 | Both are partitioned logs; topology, identity, and protocols differ |
| 8 | No; offsets belong to separate brokers |
| 9 | Broker-side selective routing vs. producer topic/partition choice |
| 10 | No; `mandatory` only catches completely unroutable messages |
| 11 | Can store multiple logical copies; count each target |
| 12 | While records stay in retention and readers pick valid offsets |
| 13 | Retains latest value per key via log cleaner |
| 14 | No; compaction is async and segment-based |
| 15 | Can prune intermediate historical updates |
| 16 | No; age retention differs from keyed compaction |
| 17 | When simple latest state suffices without broker-level compaction |
| 18 | Splits hot local disk from remote historical segments |
| 19 | No; requires an appropriate `RemoteStorageManager` backend |
| 20 | No; total retention/remote policies still expire data |
| 21 | No; once total retention expires, it is not kept indefinitely remotely |
| 22 | External archive / object store / snapshot / replay service |
| 23 | No; two distinct binary protocols |
| 24 | Native plugin unlocks dedup/tracking/super-stream interfaces |
| 25 | Java stream-processing library, not a broker |
| 26 | Yes; inspect each source/sink connector and support status |
| 27 | No; separate compute engines/services |
| 28 | Kafka source offsets, outputs, and state within Kafka transactions |
| 29 | No; external side effects sit outside Kafka transactions |
| 30 | Maps source offset/ID to output publishing ID + broker dedup |
| 31 | One offset cannot identify multiple outputs; needs sequence/state |
| 32 | Stream + `producerName` + `publishingId`; not auto-enabled by `messageId` |
| 33 | ID 4 can be dropped even though it was never appended |
| 34 | No; producer identity/sequence != business identity |
| 35 | Not guaranteed `fsync` to all physical disks by default |
| 36 | ISR dropping below `minISR` causes `acks=all` to fail |
| 37 | Quorum queues have stronger `fsync`-before-confirm than stream confirms |
| 38 | Neither guards against accidental deletion, region loss, bad data, or retention |
| 39 | Yes under regular group partition assignment |
| 40 | No; toolkits and disk lifecycles differ |
| 41 | No; crash-window replays still require idempotency |
| 42 | Stable aggregate keys keep the same order in one partition |
| 43 | No; ordering is per partition only |
| 44 | Live events hit target before older backfilled events |
| 45 | Prevents advancing source progress before durable target acceptance |
| 46 | Replay can write a duplicate at target |
| 47 | Serialization/versioning/schema governance are domain contracts |
| 48 | No; offset advancement differs from external business completion |
| 49 | Earliest retained / log start passes checkpoint; recover from archive |
| 50 | Compaction, tiered storage, Connect, stateful Kafka Streams are examples |
| 51 | Short replay, moderate readers, existing Rabbit routing/work queues |
| 52 | No; must add projection/snapshot/compaction replacement |
| 53 | Regex matches topic names; Rabbit bindings can route on metadata |
| 54 | No; tally ops, storage, connectors, egress, migrations, and DR |
| 55 | Batching, ACK semantics, and hardware are non-equivalent |
| 56 | Ingress bytes × full-reader groups, minus filtering/optimizations |
| 57 | No; Kafka topics still retain until retention |
| 58 | Possible with external engine/app, no automatic Kafka Streams DSL |
| 59 | No; namespaces, protocols, and checkpoint contracts differ |
| 60 | Requirements and platform capabilities evolve across phases |

## 33. Design Mistakes to Catch Before Choosing a Platform

| Misconception | Consequence | Fix |
| --- | --- | --- |
| "RabbitMQ cannot replay" | Adds Kafka without genuine need | Evaluate RabbitMQ Streams / super streams |
| "Kafka cannot do queueing" | Overlooks share groups in modern releases | Review Kafka 4.2+ feature matrix |
| "Share groups are identical to RabbitMQ quorum queues" | Unmet expectations around TTL/DLX/delays | Test per-record acquisition, retries, routing, and retention |
| "RabbitMQ stream = Kafka topic" | Wrong partitioning/offset assumptions | Map stream ~ partition, super stream ~ topic with caveats |
| "Raw offsets transfer across brokers" | Wrong replay / lost events | Map via `eventId` and per-target offsets |
| "Kafka key makes events unique" | Duplicate domain events slip through | Producer idempotence + consumer business dedup |
| "Rabbit `messageId` enables producer dedup" | Duplicate appends | Named native producer + `publishingId`, or app dedup |
| "Rabbit named publishers can emit random IDs" | Broker filters valid records | Strictly monotonic sequences |
| "Kafka `exactly_once_v2` guarantees one gateway charge" | Double charges | External idempotency + reconciliation |
| "Rabbit effectively-once handles any multi-source pipeline" | Missing or duplicated outputs | Respect 1-to-1 mapping and state coordination limits |
| "Kafka `acks=all` always means majority `fsync`" | Misjudged data safety | Audit `ISR`/`minISR` and disk-flush fault models |
| "Rabbit Stream confirm matches quorum `fsync` confirm" | Overstated durability | Pick queue type by requirement |
| "Replication is backup" | Data loss on accidental deletion or site loss | Test DR/backup/restore |
| "Compaction = complete event history" | Lost intermediate state transitions | Maintain an independent audit log |
| "Rabbit age retention = Kafka compaction" | Lacks latest-per-key guarantee | DB projection or Kafka compacted topic |
| "Kafka tiered storage works just by flipping a flag" | Startup/config errors | Validate `RemoteStorageManager` backend and metadata |
| "Tiered storage = forever archive" | Retention prunes old records | Manage total retention + external archive |
| "Schema Registry is built into Kafka brokers" | Missing component and ownership | Provision and manage registry explicitly |
| "Flink/ksqlDB always ship inside Kafka" | Under-scoped compute infra | Size and operate compute engines separately |
| "RabbitMQ speaks Kafka wire protocol" | Clients fail to connect | Use matching clients/adapters or bridges |
| "Cross-broker bridges are exactly-once because both ACK" | Loss/duplicates in crash windows | Outbox, per-target state, idempotency |
| "Dual-publish commits atomically" | Event exists on one target and not the other | Separate per-destination ack/status tracking |
| "Live + backfill naturally preserve order" | Newer events overtake older ones | Barriers / per-key versions / ordering guards |
| "One global `processed(eventId)` fits all groups" | One service blocks another | Scope by `(group, eventId)` |
| "Checkpoint source before target ACK" | Crash drops logical events | Commit source progress only after target confirms |
| "Low consumer lag = business success" | Silent external side-effect failures | Track business operation completion metrics |
| "Throughput records/s benchmarks measure fault tolerance" | Poor outage/recovery p99 | Test failovers, catch-up, and DR |
| "One stream serving many readers has zero read cost" | Disk/network saturation | Account for batching, filtering, and read capacity |
| "More Kafka partitions are always better" | Metadata bloat, rebalances, tiny batches | Measure throughput and partition strategy |
| "Enabling SAC guarantees single execution" | Failover replays cause duplicates | Unique effect keys and safe checkpoints |
| "`mandatory=true` validates every Rabbit route" | Missing binding silently passes when another matches | Add topology contract tests |
| "Every work command belongs in a Kafka topic log" | Inflated retry/TTL/DLX complexity | Use RabbitMQ quorum queues or share groups with clear contracts |
| "Must pick one broker for everything" | Forces awkward tech fits | Use hybrid when value outweighs ops/bridge cost |

### Decision Review Rule

Before any architect proposes **adding Kafka** or **migrating completely off Kafka**, require **naming the exact capability the current platform cannot reasonably meet**, **benchmark/POC evidence**, **durability and operational deltas**, and a **migration/rollback plan**. Without those four pieces, decisions easily follow hype rather than need.

## 34. Production Checklist: Selecting and Combining RabbitMQ Streams With Kafka

| Question | Acceptance Criterion |
| --- | --- |
| Are business goals and data contracts documented? | Explicit use case, replay, and side-effect definitions |
| Is the RabbitMQ version verified for stream/superstream/SAC? | Verified version/support matrix |
| Is the Kafka version verified if share groups are needed? | Kafka 4.2+ and client compatibility |
| Is each workload classified as event history vs. work item? | Written queue-vs-log design rationale |
| Is there an explicit time-based stream retention SLA? | Covers downtime + catch-up + margin |
| Is the stream byte budget sized for peak rate and replicas? | Sizing calculations and alerts |
| Is keyed compaction genuinely required? | Proven compaction use case |
| If Rabbit handles keyed state, who owns projections/snapshots? | Documented design and recovery |
| Is multi-month/year remote storage required? | Total/local retention and cost model |
| Is the Kafka remote storage backend supported and operable? | Verified vendor `RemoteStorageManager` implementation |
| Are object-store/egress/request/lifecycle costs included? | Full TCO beyond broker disks |
| Are Kafka Streams/Flink stateful joins/windows required? | POC and stateful recovery tests |
| Are required Kafka Connect connectors supported? | Support matrix and data-quality tests |
| Is schema registry / compatibility policy defined if needed? | Owner, HA, and schema tests |
| Are `eventId`, `aggregateVersion`, and partition keys stable? | Documented domain contract |
| Are Rabbit offsets and Kafka topic-partition offsets kept separate? | Namespace and mapping ledger |
| Is partition count chosen for both scale and ordering? | POC and resharding plan |
| Is key routing tested across partitions? | Tests per `aggregateId` |
| Are Rabbit exchanges and Kafka topic subscriptions distinguished? | Topology docs |
| Are `mandatory` returns + binding contracts tested on Rabbit? | Never treat partial routes as success |
| Is Rabbit native Stream protocol configured if dedup/filtering is used? | Plugin/port/TLS/advertised hosts verified |
| Do Rabbit producer publishing IDs increase monotonically with one owner? | Monotonic sequence/recovery tests |
| Are Kafka producer idempotence/`acks`/`minISR` configured? | Topic/broker policies and failover tests |
| Is the `fsync`/durability fault model documented accurately? | Explicit Rabbit stream/quorum vs. Kafka comparison |
| Do backups/DR exist beyond replication and retention? | Restore drills, RPO/RTO |
| Are Kafka regular vs. share consumer groups chosen intentionally? | Acceptance tests |
| Are Rabbit SAC/checkpoint behaviors thoroughly understood? | Restart/replay tests |
| Do offset checkpoints happen after business commit? | Crash-window integration tests |
| Is there a contiguous offset barrier for parallel processing? | Never skips gaps |
| Is consumer dedup keyed by `group+eventId`/business operation? | DB unique constraints |
| Is Kafka EOS claimed strictly within Kafka transaction scope? | Documented limits on external effects |
| Are Rabbit effectively-once 1-to-1 input/output limits verified? | Replay and dedup tests |
| Does a durable error lane exist for poison events? | Retries, quarantine, and owners |
| Are flow-control and in-flight budgets set on both brokers? | Capacity and rate controls |
| Are consumer lag and retention headroom monitored? | Per-group/partition alerts |
| Are publisher confirmed/`UNKNOWN`/returns monitored? | SLOs and runbooks |
| Are remote tier / compaction monitored if Kafka is used? | Lag, upload failures, cleaner alarms |
| Are Rabbit stream member health and replica placement monitored? | Broker dashboards |
| Do benchmarks reflect real batching, TLS, RF, and failures? | Reproducible reports |
| Does the ADR pinpoint gaps in the current platform? | Trade-offs documented |
| Are managed vendor pricing and internal SRE skills factored in? | TCO and ownership |
| Does dual-publishing track per-target outbox state? | Separate Rabbit/Kafka retry statuses |
| Do bridges checkpoint sources only after target confirms? | Crash-injection tests |
| Do bridges preserve stable `eventId` and schema keys on retry? | Payload integrity checks |
| Are target event IDs reconciled against source ranges? | Counts, checksums, gap metrics |
| Is there a backfill/live ordering barrier plan? | Per-key ordering tests |
| Are shadow consumers/projections verified prior to cutover? | Isolated datasets and metrics |
| Is there a rollback/cutover owner preventing double external effects? | Reversible deployment plan |
| Is PII/tenant security reviewed across brokers and remote stores? | ACL, TLS, IAM, retention review |
| Is "what success means" documented? | `BROKER_CONFIRMED` separated from `BUSINESS_COMPLETED` |

### Short Pull-Request / ADR Review

Ask ten questions:

1. **Which capability does Kafka provide that RabbitMQ Streams cannot reasonably meet**, or vice versa?
2. **Do retention/compaction/tiered policies** match the required data lifecycle, with capacity and cost calculated?
3. **Where does the source of truth live** when both brokers carry an event?
4. **Do `eventId` and partition keys** stay stable across retries, bridges, and resharding?
5. **If a target ACK is lost**, how do the outbox and consumer dedup handle it?
6. **If a checkpoint is wrong**, do archives, snapshots, and reconciliation exist?
7. **Within what scope is exactly-once claimed**, and are external effects idempotent?
8. **Do share groups / SAC / regular groups** match ordering and work semantics?
9. **Do Kafka Connect / Streams / Schema Registry** have real owners, versions, and failure monitoring?
10. **Can rollback execute** without duplicating payment, email, or ledger effects?

Only when every answer is backed by POCs, metrics, and failure tests can a decision stand up to production incidents.

## 35. Conclusion: The Boundary Is Platform Capability and Operational Ownership

**RabbitMQ Streams and Kafka share far more at their core than many assume.** Both provide replicated append-only logs, partitions/offsets, replay, retention, batching, page cache, and independent multi-group consumption. RabbitMQ Streams are no longer "queues pretending to be logs," and Kafka no longer completely lacks work-queue semantics now that modern releases include share groups.

The decisive boundary lies in **capabilities beyond append and read**:

- **RabbitMQ Streams shine inside an existing RabbitMQ footprint:** broker-side exchanges/bindings/filtering, multi-protocol AMQP/MQTT/STOMP ingress, short-to-medium replay/fan-out, and natural pairing with quorum work queues offering ACKs, retries, DLX, and operational routing.
- **Kafka platforms shine as a data backbone:** keyed log compaction, supported tiered remote storage, Kafka Streams DSL and state stores, the Kafka Connect ecosystem, long-history replay, stateful joins/windows, and multi-team data engineering platforms.
- **Kafka share groups** enable record-level work distribution, yet do not fully replace RabbitMQ queues with message TTL, priority, delays, DLX, and rich broker routing. Likewise, **RabbitMQ stream SAC** is not a drop-in equivalent for all Kafka consumer-group/share-group protocols.
- **Kafka transactions and RabbitMQ effectively-once** are valuable for read-process-write pipelines under their respective preconditions, yet **never guarantee exactly-once execution with payment gateways, email/SMS providers, separate PostgreSQL transactions, or external side effects**.
- **Durability must be evaluated by fault model:** RabbitMQ Stream confirms and Kafka `acks=all` are not identical to quorum-queue `fsync`-before-confirm; replication is never a backup or DR plan.

Choose **RabbitMQ Streams** when real replay, fan-out, retention, and throughput needs are met by your existing broker at lower cost and acceptable operational risk. Choose **Kafka** when log compaction, remote tiers, connector catalogs, stateful stream processing, or organizational standards deliver measurable value. Choose **hybrid** when you genuinely need both an event data backbone and operational work queues—while paying the full engineering cost of **bridges, dual-publishing, schema/identity mapping, checkpointing, reconciliation, and rollback**.

**No technology eliminates distributed failure windows by itself.** Production-grade architectures still require stable `eventId`s, business idempotency, retention and offset contracts, publisher confirms, source checkpoints after durable target acceptance, consumer lag/retention alerts, safe replay/rebuilds, DR runbooks, and POCs measured on your actual workload.

### Official References and Verification Sources

**RabbitMQ:**

- [RabbitMQ – RabbitMQ vs Apache Kafka](https://www.rabbitmq.com/docs/compare/kafka): up-to-date comparison of streams/queues, Kafka share groups, compaction, tiered storage, protocols, and durability; published from RabbitMQ's perspective, so cross-check with Kafka docs.
- [RabbitMQ – Streams and Super Streams](https://www.rabbitmq.com/docs/streams): append-only logs, offsets, retention, replication, super streams, SAC, and queue differences.
- [RabbitMQ – Stream Core vs Stream Plugin](https://www.rabbitmq.com/docs/stream-core-plugin-comparison): native vs. AMQP 0-9-1 capabilities, broker offset tracking, and producer dedup.
- [RabbitMQ – Stream Plugin](https://www.rabbitmq.com/docs/stream): binary protocol, listeners, networking.
- [RabbitMQ – Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): leader discovery, endpoint/connection metadata.
- [RabbitMQ – Stream Filtering](https://www.rabbitmq.com/docs/stream-filtering): chunk Bloom filtering, AMQP filter expressions, support scope.
- [RabbitMQ – Effectively-Once Stream Processing](https://www.rabbitmq.com/docs/stream-effectively-once-processing): output publishing IDs tied to source offsets and read-process-write pattern limits.
- [RabbitMQ – Publisher Confirms and Consumer Acks](https://www.rabbitmq.com/docs/confirms): broker confirms vs. business completion.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): work-queue replication, durability, and ACK semantics.
- [RabbitMQ – Monitoring](https://www.rabbitmq.com/docs/monitoring): monitoring, metrics, diagnostics.
- [RabbitMQ – Java Stream Client](https://github.com/rabbitmq/rabbitmq-stream-java-client): native API source, Javadocs, and examples.
- [Spring AMQP – RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): Spring `RabbitStreamTemplate`, `StreamListenerContainer`.

**Apache Kafka:**

- [Apache Kafka 4.4 – Topic Configurations](https://kafka.apache.org/44/configuration/topic-configs/): `cleanup.policy`, compaction, retention, local/remote storage.
- [Apache Kafka 4.4 – Tiered Storage](https://kafka.apache.org/44/operations/tiered-storage/): `RemoteStorageManager` requirements, hot/cold retention.
- [Apache Kafka 4.4 – Kafka Streams Core Concepts](https://kafka.apache.org/44/streams/core-concepts/): record processing, windows/stateful computations, exactly-once semantics.
- [Apache Kafka 4.4 – Kafka Streams Configuration](https://kafka.apache.org/44/streams/developer-guide/config-streams/): `processing.guarantee=exactly_once_v2` and operational settings.
- [Apache Kafka 4.4 – KafkaShareConsumer Java API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaShareConsumer.html): share-group record acquisition, ACK/release/reject/renew.
- [Apache Kafka 4.4 – ShareConsumer API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/ShareConsumer.html): share consumption interface.
- [Apache Kafka 4.4 – Broker Configurations](https://kafka.apache.org/44/configuration/broker-configs/): share group and replication-related broker limits.
- [Apache Kafka 4.4 – Kafka Connect](https://kafka.apache.org/44/kafka-connect/overview/): connector framework; individual connectors require separate support verification.
- [Apache Kafka – Documentation](https://kafka.apache.org/documentation/): Kafka protocol, client groups, transactions, security, and operations.

**Source verification principle:** always check the **actual running broker/client/connector versions** and verify via POC; official docs may change after writing. Illustrative recommendations and benchmarks in this lesson never replace real capacity planning and fault/recovery testing.
