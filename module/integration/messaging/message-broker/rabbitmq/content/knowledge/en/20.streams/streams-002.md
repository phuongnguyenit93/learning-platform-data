# Choosing Streams for History Retention, Replay, and Multiple Reader Groups

> **Chapter:** Streams  
> **Lesson:** Choosing Streams for History Retention, Replay, and Multiple Reader Groups  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` — building asynchronous messaging systems with RabbitMQ, understanding exchanges, queues, bindings, routing, and sending/receiving via Java or Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

## 1. Problem: One Event History Serving Multiple Needs

An e-commerce system emits `order.created`, `order.paid`, and `order.cancelled` events. Three teams need to inspect those events:

- **Fulfillment:** processes new orders in near real time.
- **Analytics:** aggregates daily order metrics and occasionally needs to recalculate last month's reports.
- **Fraud/audit:** records trails and reconstructs an order's timeline during investigations.

With a standard **work queue**, once a consumer processes and ACKs a message, the broker removes it from the queue; multiple workers reading one queue operate as **competing consumers**, where each delivery belongs primarily to one worker. To give all three teams a copy, the system typically binds three queues to an exchange. To let analytics replay already-ACKed history, a separate history store or event-regeneration mechanism is needed.

A **RabbitMQ Stream** is another option: messages are appended to an **on-disk log**; reading **does not delete messages**, so multiple consumers can read independently from different offsets. History remains bounded by **retention** and real storage capacity rather than being infinite.

```mermaid
flowchart LR
    P["Order service\nlogical event IDs"] --> E["RabbitMQ Stream\norders.history"]
    E --> L["Append-only replicated log\n0,1,2,..."]
    L --> F["Fulfillment\ncursor near tail"]
    L --> A["Analytics\ncursor older / replay"]
    L --> U["Audit/Fraud\nindependent cursor"]
    A -->|"rebuild projection"| DB[("Analytics DB")]
    F -->|"business effects"| FD[("Fulfillment DB")]
```

**Architectural question of this lesson:** when is a stream worth choosing over a classic/quorum queue, how do you choose retention and starting read positions, and how do you support **multiple independent reader groups** without confusing "offset tracking" with "business exactly-once"?

### 1.1 Learning Objectives

After this lesson, you will be able to:

1. Explain a RabbitMQ stream as a **persistent, replicated, append-only log** with **non-destructive reads**.
2. Distinguish streams from classic/quorum queues by message lifetime, consumer ACK, replay, DLX, TTL, priority, and workload.
3. Ask the right decision questions: **is history replay needed, for how long, how many groups, throughput, compliance, and replay window?**
4. Understand and use `first`, `last`, `next`, numeric offsets, timestamps, and intervals; explain chunk-boundary pitfalls.
5. Design cursors/offsets **per reader group**, knowing that multiple instances sharing a name do not automatically form a load-balanced consumer group.
6. Choose retention by `max-age` and `max-length-bytes`, perform rough capacity sizing, and understand **segment-based** deletion.
7. Distinguish **server-side offset tracking** in the RabbitMQ Stream protocol from external offset storage and AMQP 0-9-1 `x-stream-offset`.
8. Practice with the native Stream Java Client over TCP `5552`: publish with confirmations, replay from the start, create two independent reader names, store offsets, and resume across restarts.
9. Understand when a **super stream** is needed to partition/scale throughput and the per-partition ordering boundaries.
10. Design idempotent consumers, checkpoint **after business processing**, and replay safely even when offsets lag or retention prunes segments.
11. Monitor stream disk usage, offset lag, slowest reader, producer confirms, retention deletion, and capacity/SLOs.
12. Build runbooks for readers falling behind retention, stream unavailability, `UNKNOWN` publish outcomes, or data rebuilds.

### 1.2 Acceptance Criteria

In the lab, publish three events to `lab.streams.002.orders`, run reader **analytics-v1** from `first` and see three events; run reader **audit-v1** independently from `first` and also see the same three events. Reader analytics stores its offset and resumes after that stored offset on the next run. An unnamed/untracked replay reader can re-read from the start **without removing messages from the stream**. A `next` reader waits only for events **appended after subscribing**.

**Accurate conclusion to articulate:** "Two reader groups read the same history" is the intended result; you cannot conclude "database updates are exactly-once" merely because the broker stored an offset or confirmed a publish.

## 2. A Stream Is an Append-Only Log With Non-Destructive Reads

RabbitMQ Streams were introduced in RabbitMQ 3.9. A stream is a **persistent, replicated** data structure where producers **append** messages, the broker assigns an **offset** representing log position, and consumers attach at a position and read forward toward the tail. Consumers can intentionally jump back to older positions while retention still holds the data.

```mermaid
flowchart LR
    P["Producer"] --> O0
    subgraph HIST ["Stream: lab.streams.002.orders"]
      direction LR
      O0["offset 0\nE0"] --> O1["offset 1\nE1"]
      O1 --> O2["offset 2\nE2"]
      O2 --> O3["offset 3\nE3"]
      O3 --> O4["offset 4\nE4"]
    end
    O0 --> R1["Reader A\nstarts at 0"]
    O3 --> R2["Reader B\nstarts at 3"]
    O4 -.-> R3["Reader C\nwaits for next"]
```

**Diagram note:** offsets `0..4` are a simplified illustration. In the Stream protocol, offsets **increase monotonically but may be non-contiguous** due to metadata/offset-tracking entries or other record types. Do not equate "offset 500" with "the 501st message."

### 2.1 Reading a Message Does Not Delete It

```text
T0: producer appends E0, E1, E2
T1: fulfillment reads E0..E2 and updates DB
T2: analytics starts from first offset, re-reads E0..E2
T3: audit starts later, also reads E0..E2
T4: analytics rebuilds projection, reads E0..E2 again

True: readers are independent, provided data has not been pruned by retention.
False: fulfillment's ACK deletes E0..E2 from the stream.
```

**Scope of "does not delete":** consuming/ACKing does not remove messages directly like a work queue, yet a stream is **not infinite storage**. Retention via `max-age`/`max-length-bytes` can delete **old segments**; stream deletion or administrative actions can also remove all data.

### 2.2 Consumer Offset Differs From Message ID

| Concept | Meaning | Not This |
|---|---|---|
| **Stream offset** | Position of a record inside a stream/partition log. | Business event ID; not guaranteed contiguous. |
| **Consumer name / cursor** | Offset-tracking identity of one logical reader for a stream. | Proof that a database transaction committed. |
| **Stored offset** | Position checkpointed by a reader to resume next time. | Deleted message; cross-DB exactly-once proof. |
| **Event ID** | Stable business identifier of a logical event. | Stream offset, RabbitMQ delivery tag. |
| **Publishing ID** | Sequence number used by a producer with producer name to dedup stream publishes. | Event ID automatically extracted by consumers from the body. |
| **Partition key** | Key routing messages to a partition in a super stream. | Total global ordering across all partitions. |

One event can appear at multiple offsets if a producer retries without proper publisher deduplication. A given offset also has meaning **only within that specific stream/partition**, not as a cluster-wide global sequence.

### 2.3 Why Not Call a Stream a "Long-Retention Quorum Queue"?

Quorum queues use Raft and maintain replicas, yet target **queue semantics**: messages are eventually ACKed and removed from queue state, with built-in retry/dead-lettering and competing workers. Streams are also replicated, yet designed for **append-only history**, multiple independent readers, and replay. Both using replication **does not give them the same consumer semantics**.

## 3. Comparing Classic Queues, Quorum Queues, and Streams

| Criterion | Classic Queue | Quorum Queue | Stream |
|---|---|---|---|
| Core abstraction | Traditional work queue. | Raft-replicated work queue. | Append-only persistent log. |
| After successful consumer ACK | Message is deleted from the queue. | Message is completed and removed from queue state. | Message **remains** until retention/deletion. |
| Replay already-processed history | Not via that queue; needs another store. | Not via that queue; needs another store. | **Yes**, while segments remain retained. |
| Multiple consumers needing all events | Exchange + multiple queues. | Exchange + multiple quorum queues. | Multiple independent readers on one stream. |
| Work distribution | Competing consumers. | Competing consumers, rich failure controls. | Independent readers; SAC/partitioning to divide work. |
| Offset/cursor | Not a historical log model. | Not a historical log model. | Offset per stream/partition. |
| Producer confirms | Yes. | Yes, with replication semantics. | Yes, including native stream confirmations. |
| Default replication | Not the same multi-member quorum model. | Per-queue Raft group. | Stream replicas; availability/safety depends on topology. |
| Per-message TTL | Supported per type/config. | Supported per type/config. | **Different mechanism**; uses log retention. |
| Queue-style DLX and poison handling | Yes. | Yes, quorum delivery limit and DLX. | **No traditional DLX semantics**. |
| Priority | Supported per classic config. | Not a general priority queue. | **No message priority**. |
| Time/size log retention | Not primary design goal. | Not a non-destructive history log. | `max-age` and `max-length-bytes`, per segment. |
| Access via AMQP 0-9-1 | Yes. | Yes. | Yes, with stream caveats. |
| Native Stream protocol / TCP 5552 | No. | No. | Yes when `rabbitmq_stream` plugin is enabled. |
| Best suited for | Simple task queues. | Task queues needing HA/data safety/retries. | History, replay, audit streams, multiple projections, high-throughput fan-out. |

**Do not treat the table as rigid dogma:** you can use a RabbitMQ exchange to fan out to **multiple queues** and store audit trails in a database. A stream is not automatically the right choice if event volume is low, retention exceeds broker capacity, per-message DLX/TTL/priority is required, or the organization already runs a durable event store.

### 3.1 Questions to Ask Before Choosing

1. **Must latecomers replay older events?** If yes, streams have a clear advantage.
2. **How many reader groups need every event?** A single work queue does not broadcast to multiple groups; streams give independent cursors.
3. **Do you need "ACK and vanish" or "read and keep"?** This is the biggest divider.
4. **How long must history stay readable?** 1 hour, 7 days, 90 days, or years? Disk and retention dictate feasibility.
5. **How far can the slowest reader lag?** If slower than retention, history is lost from the broker.
6. **Do you need DLX, poison delivery limits, priority, or per-message TTL?** If mandatory, task queues are more natural.
7. **Does one log partition provide enough throughput?** If not, consider super streams and partition keys.
8. **What ordering is needed?** Streams preserve log order **within one partition**, not parallel processing across workflows.
9. **Must it coordinate with an external business DB?** Offset checkpoints do not create distributed transactions; handlers must be idempotent/transactional.
10. **Who owns retention, metadata, quotas, restores, and auditing?** A stream is not an infinite data warehouse.

## 4. Decision Tree: Stream or Queue?

```mermaid
flowchart TD
    A["A logical event occurs"] --> B{"Do multiple groups need the same history\nor multi-day replay?"}
    B -->|"No"| C{"Need HA/retry/DLX for\ncompeting workers?"}
    C -->|"Yes"| D["Quorum queue"]
    C -->|"No"| E["Classic queue where appropriate"]
    B -->|"Yes"| F{"Can retention hold the\nreplay horizon within disk budget?"}
    F -->|"No"| G["External event store / object storage\nwith queue only for delivery"]
    F -->|"Yes"| H{"Are traditional DLX/priority/per-message TTL\nprimary requirements?"}
    H -->|"Yes"| I["Consider hybrid stream + work queues\nor multi-queue fan-out"]
    H -->|"No"| J{"Is one stream partition enough throughput?"}
    J -->|"Yes"| K["RabbitMQ Stream"]
    J -->|"No"| L["Super Stream / partitioning\nchoose a stable partition key"]
```

### 4.1 Examples Where a Stream Fits

**Rebuilding analytics:** an application updates a dashboard projection and discovers a bug in last month's formula. With history still on the stream, you run `analytics-rebuild-v2` from an older offset/timestamp, populate a fresh projection, and cut over after reconciliation.

**New fraud detector:** a security service deploys after data already exists. It starts reading from `first` or a timestamp 7 days ago without disturbing the fulfillment consumer.

**Production debugging:** replay a time window into an **isolated staging projection** to reproduce a bug, with proper access controls and masking. Never replay directly into payment side effects that could double-charge customers.

### 4.2 Examples Where a Queue Usually Fits Better

**Sending transactional emails once** with a retry budget, dead-lettering, and worker pools. Retaining every email for 90 days in a log solely to send it wastes disk; a quorum queue plus DB audit log is simpler.

**Inventory update jobs** with DLX/poison handling needing a "one worker processes the task" boundary, manual ACK, and removal. A quorum queue fits more naturally if historical replay is unnecessary.

**High-priority job preemption** using priority queues or separated queue tiers. Streams do not support classic-queue-style priority ordering.

### 4.3 Hybrid Architectures Are Intentional Choices

```mermaid
flowchart LR
    P["Producer"] --> S[("History Stream\norders.history")]
    S --> R["Projection updater\nidempotent"]
    S --> W["Task dispatcher"]
    W --> Q[("Quorum work queue\nretry, DLX, manual ACK")]
    R --> DB[("Read model DB")]
    Q --> C["Side-effect worker"]
    C --> API["Partner API"]
```

The stream handles history and replay; the quorum queue handles task execution and retries. However, a hybrid adds **another publish hop**; you need transactional outboxes or publisher confirms at the stream-to-queue handoff if durability matters—never assume forwarding is atomic.

## 5. Retaining History: Offsets, Segments, and Retention

### 5.1 Streams Do Not Delete Messages as Readers Advance

A stream is stored on disk as a log split into **segments**, each indexed by offset and timestamp. Reading does not delete older records. When retention triggers, the broker removes **whole old segments** to bound age or disk usage.

```mermaid
flowchart LR
    S1["Segment 1\nold offsets"] --> S2["Segment 2\nmiddle"] --> S3["Segment 3\nrecent"]
    RET["Retention max-age / max-length-bytes"] -.->|"Delete old whole segments"| S1
    R["Slow reader\nstill needs segment 1"] -.-> S1
    CAP["Fast reader at tail"] --> S3
```

**Major pitfall:** a reader holding a checkpoint inside a segment slated for deletion **does not block stream retention**. When it returns, it may only start from the **earliest remaining offset**; deleted history cannot be restored from the cursor. If you must guarantee the slowest reader never misses data, size retention generously or archive externally.

### 5.2 Two Primary Settings

| Setting | Meaning | Example |
|---|---|---|
| `x-max-age` or policy `max-age` | Retain log up to max segment/message age under retention semantics. | `7D`, `24h`. |
| `x-max-length-bytes` or policy `max-length-bytes` | Cap total log size to a byte budget. | `1073741824` (approx. 1 GiB). |
| `x-stream-max-segment-size-bytes` | Target size per segment file, affecting retention granularity. | `100000000` (~100 MB). |

You can combine **age and size**; whichever triggers segment pruning first can shorten the **actual replay horizon**. Policies can override queue arguments depending on configuration and update dynamically; always verify **effective settings** rather than reading only initial DDL.

### 5.3 Do Not Expect Exact Per-Message Expiration

Retention applies to **closed/eligible segments**, so `max-age=7D` is not a per-message timer accurate to the second. The active segment is retained in several cases; on low-traffic streams where segments do not roll over, data can remain longer than configured. Conversely, if the byte limit hits before `max-age`, older data may be dropped before seven days.

**Never rely on retention as legal proof that "all data was erased after exactly 7 days"** without explicit policy verification and awareness of segment granularity.

### 5.4 Estimating Capacity Before Choosing

Let:

- `r` = events/second.
- `s` = average event size in bytes (**including** estimated serialization/headers).
- `T` = target retention duration in seconds.
- `k` = number of replicas.
- `h` = overhead factor for segments/indexes and capacity headroom.

Baseline logical size:

\[
B_{\text{logical}}\approx r\times s\times T
\]

Rough cluster physical reserve:

\[
B_{\text{cluster}}\approx B_{\text{logical}}\times k\times h
\]

Example with 500 events/s, 1 KiB/event, 7 days:

\[
500\times1024\times(7\times86400)=309{,}657{,}600{,}000\ \text{bytes}
\]

That equals roughly **288 GiB logical**; three replicas need **at least ~864 GiB** before indexes, headers, overhead, and headroom, depending on storage layout and other cluster data.

**Capacity checklist:** account for write amplification, disk fsync/page cache, co-located streams, reserved disk headroom, segment size, network egress across readers, replay bursts, and HA failure domains. Never pick retention simply because a disk looks empty today.

### 5.5 The Slowest Reader Is a Service Commitment

```text
Stream holds history from T0 to T7 under max-age=7D.
Analytics keeps up; cursor is at T7.
Audit goes down for 10 days; cursor remains at T-3.
Audit restarts -> history T-3..T0 is gone from the broker.
Conclusion: "old offset still stored" != "old events still readable".
```

If recovery requires replaying 30 days after an incident, 7-day retention is inadequate. Solutions: retain 30+ days with matching disk budget, archive to object storage/data lakes with a backfill tool, or accept history loss per business contract.

## 6. Starting to Read: `first`, `last`, `next`, Numeric Offset, Timestamp, Interval

### 6.1 Attach Points Have Distinct Meanings

| Offset Specification | When to Use | Remember |
|---|---|---|
| `first` | Read from the first **still-retained** record. | Excludes segments already deleted by retention. |
| `last` | Attach at the **last written chunk**, potentially reading several existing messages. | **Not equivalent** to `next`; a chunk holds multiple messages. |
| `next` | Receive only records appended **after subscribing**. | Never use to "replay all existing records." |
| Numeric offset | Backfill from a known position. | May be non-contiguous or expired past retention. |
| Timestamp | Backfill near a broker ingestion timestamp. | May attach at a chunk boundary and deliver slightly earlier messages. |
| Relative interval | Replay a recent window, e.g., one hour. | Uses broker attach semantics, not exact per-message timestamp precision. |

### 6.2 AMQP 0-9-1 `x-stream-offset` Example

When declaring a stream via AMQP with `x-queue-type=stream`, a consumer can pass the argument:

```java
Map<String, Object> args = Map.of(
    "x-stream-offset", "first"
);

channel.basicQos(100); // Per-consumer QoS, global=false
channel.basicConsume(
    "lab.streams.002.orders",
    false, // manual ACK (credit flow; not delete)
    args,
    (consumerTag, delivery) -> {
        try {
            process(delivery.getBody());
            channel.basicAck(
                delivery.getEnvelope().getDeliveryTag(),
                false);
        } catch (Exception failure) {
            // Application policy; don't create a requeue hot loop.
        }
    },
    consumerTag -> { });
```

`process(...)` is application logic you supply; this snippet **illustrates** the callback API, not a standalone Java project. On AMQP streams, `basicAck` is required for **credit/flow control** and **never deletes messages from the log**. `basicQos` must be configured; avoid `global=true`, which streams do not support.

### 6.3 Numeric Offsets Are Not Message Sequence Numbers

An offset is a log position; metadata records such as persisted consumer offsets can occupy positions in stream storage. Consequently, offsets can be **non-contiguous**. A consumer observing offsets 0, 1, 4 does not prove two business messages were lost; inspect storage layout, filtering, and client-protocol record types.

### 6.4 Native Client and Previously Stored Offsets

The native Stream client offers `OffsetSpecification.first()`, `next()`, `last()`, `offset(long)`, and `timestamp(...)`. If you use a **named consumer with server-side offset tracking** that already stored an offset, subsequent subscriptions **may resume from the stored offset** even if the builder specifies `OffsetSpecification.first()`. That is the resume mechanism, not a bug.

**To intentionally replay from the start:** use an **unnamed/untracked** reader with `first()`, a **new** independent tracking name, or an audited checkpoint-reset procedure. Never rename a live billing consumer and accidentally re-trigger side effects.

## 7. Multiple Independent Reader Groups — Not Automatically Kafka Consumer Groups

### 7.1 Three Logical Readers, Three Progress Cursors

```text
Stream: orders.history (offsets 0 ... 10000)

fulfillment-v1:
  last processed: offset 9998
  resumes near tail

analytics-v1:
  last processed: offset 8700
  backfilling

audit-v1:
  last processed: offset 3000
  replaying for investigation

Fulfillment reading does NOT delete offset 3000 for audit.
Analytics checkpointing does NOT alter fulfillment's checkpoint.
```

The **RabbitMQ Stream client** offers server-side offset tracking keyed by **consumer name on a stream**. This identifies a **logical reader**: `analytics-v1` and `audit-v1` keep separate cursors.

**However:** starting two processes with the same `name("analytics-v1")` does not automatically load-balance messages across them like a Kafka consumer group. If you want only one active instance per logical reader, use **Single Active Consumer (SAC)** with the proper configuration. If you need key-based parallelism, use a **super stream** to split into partitions.

### 7.2 Multiple Consumers vs. Multiple Replicas

| Design | Effect |
|---|---|
| Two differently named readers on one stream | Each can read all records and keep independent progress. |
| One logical reader with active + standby using SAC | Only one active in the group; standby takes over on loss. |
| Multiple non-SAC consumers reading the stream | May receive the exact same records; coordinate to avoid duplicate effects. |
| Multi-partition super stream, one active consumer per group per partition | Scales out consumption while keeping order per partition. |
| Single stream + single-threaded consumer | Easy total ordering; throughput bounded by one partition/lane. |

**Do not confuse fan-out with load balancing:** fulfillment and audit **both needing E1** is fan-out across logical groups. Two fulfillment replicas wanting **only one replica to process E1** is load-sharing; sharing a group name without SAC or partition coordination does not provide that load-sharing.

### 7.3 Adding a New Group Later

If `risk-v1` is created on day 10 and needs the past 7 days:

- Actual stream retention must hold at least 7 days.
- The consumer uses a timestamp or `first` offset specification within retention.
- Schema registry / serializers support all schema versions present in that window.
- Business read models remain isolated so fulfillment side effects are untouched.
- Catch-up throughput is sufficient to reach the tail before deadlines.
- Lag/retention-risk monitoring and least-privilege permissions exist for the new group.

**Never assume "just attach a consumer and history appears"** if retention already pruned it or permissions are missing.

## 8. AMQP 0-9-1 Stream Access vs. Native Stream Protocol

A RabbitMQ stream **is a queue resource type** inside the broker and can bind to exchanges like other queues. Yet it also exposes a **dedicated binary protocol** through the `rabbitmq_stream` plugin. Both paths read the same underlying log data while **differing in feature depth**.

```mermaid
flowchart LR
    AMQPP["AMQP Publisher\nTCP 5672"] --> EX["Exchange / binding"]
    EX --> STR[("Stream resource\norders.history")]
    AMQPC["AMQP Consumer\nx-stream-offset"] <-->|"AMQP 0-9-1\nTCP 5672"| STR
    NSP["Native Stream Publisher\nTCP 5552"] --> STR
    NSC["Native Stream Consumers\nnames, offset tracking"] <-->|"Stream protocol\nTCP 5552"| STR
```

| Aspect | AMQP 0-9-1 / Core | Native Stream protocol + Java client |
|---|---|---|
| Typical port | `5672` (TLS optional `5671`). | `5552` (TLS typically `5551` if configured). |
| Broker plugin `rabbitmq_stream` | Not required just to declare/read streams via core AMQP features. | **Required** to enable the stream protocol listener. |
| Publish | `basicPublish`, exchanges/bindings, publisher confirms. | Native producer builder, confirmations, stream routing APIs. |
| Consume | `basicConsume` with `x-stream-offset`; manual ACK/QoS. | Native consumer builder + `OffsetSpecification`. |
| Offset tracking | Application manages checkpoints externally when durable state is needed. | Server-side offset tracking per named consumer **or** external store. |
| Native producer dedup | No stream-specific producer name/publishing ID dedup over core AMQP. | Supported with stable producer name + publishing IDs. |
| Super streams | Not a core AMQP abstraction. | **Yes**, client supports partitioned super streams. |
| Stream Single Active Consumer | Check protocol/version capability docs. | Supported with named group + SAC. |
| Throughput features | AMQP interoperability. | Batching, compression, topology discovery, dedicated credit flow. |

**Which path to pick?** If existing Java/Spring AMQP code only needs **append + read from `first`/`next`** with self-managed offsets, AMQP may suffice. If you need **long-lived readers, replay, named offset tracking, super streams, and producer deduplication**, the native Stream client is the natural fit.

### 8.1 Creating a Stream via AMQP 0-9-1

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "stream",
    "x-max-age", "7D",
    "x-max-length-bytes", 1_073_741_824L
);

channel.queueDeclare(
    "lab.streams.002.orders",
    true,    // durable: streams are always durable
    false,   // not exclusive
    false,   // not auto-delete
    args
);
```

**Do not redeclare a same-named classic/quorum queue** with `x-queue-type=stream`. Queue types and certain arguments have equivalence rules; non-equivalent redeclarations return `406 PRECONDITION_FAILED` and close the channel. Migration requires versioned topology names, dual-write/replay planning, and cutover—not changing an annotation in production.

### 8.2 Creating a Stream With the Native Client

```java
try (Environment environment = Environment.builder()
        .host("localhost")
        .port(5552)
        .username("guest")
        .password("guest")
        .build()) {

    environment.streamCreator()
        .stream("lab.streams.002.orders")
        .maxAge(Duration.ofDays(7))
        .maxLengthBytes(ByteCapacity.GB(1))
        .create();
}
```

`Environment` and `ByteCapacity` belong to `com.rabbitmq:stream-client`, **not** `com.rabbitmq:amqp-client`. This is an illustrative snippet meant inside a Java class/method with proper imports; the full runnable program appears in the lab section below.

### 8.3 Enabling the Plugin for the Native Protocol

```bash
# Run only on an approved/lab node:
rabbitmq-plugins enable rabbitmq_stream

# To expose stream details in Management UI:
rabbitmq-plugins enable rabbitmq_stream_management
```

The Stream plugin defaults to TCP `5552`; stream clients can **discover leader/replica node addresses** and connect directly to the right node. In Docker/Kubernetes, the **advertised** broker hostname must resolve from the client—opening port `5552` alone is not enough. A classic failure is connecting to the entry point only to be redirected to an unreachable internal hostname.

**Never expose 5552 to the public Internet without TLS, authentication, and ACLs.** Inter-node replication ports must remain separated from client ports; consult the Networking guide for your version.

### 8.4 Interoperability Does Not Mean Identical Semantics

The same stream can be accessed via AMQP 0-9-1 or the Stream protocol. However:

- AMQP consumers still require manual ACK and QoS, yet ACK on a stream **serves flow credit** and **never deletes messages**.
- Named offset tracking and publishing dedup are stream-native features.
- Never use `basic.get` as a "history peek" API on streams: use **subscriptions + offsets**.
- AMQP message encoding/metadata uses bridging; test format compatibility if a producer uses native Stream while a consumer uses Spring AMQP.
- Binding a stream to an exchange **does not give replay or group offsets** to regular queues bound to the same exchange.

## 9. Producer Confirms and Native Publisher Deduplication

### 9.1 Confirmation Callbacks Are Required—Never "Fire and Forget"

In the Stream Java Client, `producer.send(message, callback)` is **asynchronous**. If the process exits right after `send` without awaiting confirms, messages may never be persisted durably by the broker.

```java
CountDownLatch confirmed = new CountDownLatch(1);
AtomicBoolean success = new AtomicBoolean(false);

producer.send(
    producer.messageBuilder()
        .addData("event-001".getBytes(StandardCharsets.UTF_8))
        .build(),
    status -> {
        success.set(status.isConfirmed());
        confirmed.countDown();
    });

if (!confirmed.await(15, TimeUnit.SECONDS) || !success.get()) {
    throw new IllegalStateException(
        "Publish not positively confirmed; reconcile before retry");
}
```

**Timeout != proof the message did not append.** The broker may have persisted and confirmed it while a network drop prevented the callback from arriving before the deadline. Under at-least-once workflows, retrying without deduplication can append the same logical event twice.

### 9.2 Two Distinct Identity Types

**Business event ID:** e.g., `evt-order-2026-0001`, immutable for a logical event and stored in payload/metadata; consumers use it to deduplicate business side effects.

**Native stream publishing ID:** sequence number paired with **producer name** so the broker filters duplicate retries on the publish path. Publishing IDs do not automatically appear in message bodies; consumers needing business IDs still read an explicit ID inside the message.

### 9.3 Native Deduplication Is Not Active Without a Producer Name

```java
Producer producer = environment.producerBuilder()
    .stream("lab.streams.002.orders")
    .name("order-service-producer-v1")
    .build();

long publishingId = 42L;

producer.send(
    producer.messageBuilder()
        .publishingId(publishingId)
        .addData(body)
        .build(),
    confirm -> {
        if (!confirm.isConfirmed()) {
            // Log failed/unknown, retry preserving identity.
        }
    });
```

Correct deduplication requires a **stable producer name** and **monotonically increasing** publishing IDs per logical publisher; only one publisher instance/thread may own the sequence for that name at a time. If producer B shares the name and sends ID 100 before producer A sends ID 99, the broker can filter ID 99 as stale → **dropping a business event**. Never let arbitrary concurrent writers share a producer name.

### 9.4 After a Producer Restart

A named producer can query its last publishing ID from the broker:

```java
Producer producer = environment.producerBuilder()
    .stream("lab.streams.002.orders")
    .name("order-service-producer-v1")
    .build();

long nextId = producer.getLastPublishingId() + 1L;
```

Always reconcile against the **events source of truth** (such as an outbox DB). Never mint a "new event with `ID=nextId`" while skipping an older uncertain outbox row. Publishing IDs must reflect the true sequence of the logical source without gaps or misordering from concurrent threads or multi-instance name sharing.

**Never mix** client-assigned publishing IDs and application-assigned IDs on the same producer without understanding sequence state behavior.

### 9.5 Why Isn't Broker Dedup Enough for Business Exactly-Once?

- Dedup is scoped to a single stream's producer name + publishing ID; it cannot detect the **same logical event** sent by two differently named producers.
- Stream replays **deliberately re-read the same event**, even if it was appended only once.
- Consumers can COMMIT a database transaction and crash before storing a checkpoint.
- Opening a new consumer group to rebuild projections can rerun side effects if read models are not isolated.
- Outbox migrations or upstream sources can emit equivalent events under new IDs.

**Therefore:** stable event IDs, inbox/unique constraints, and idempotent business handlers remain mandatory; native dedup protects the **publish path**, not prove system-wide exactly-once execution.

## 10. Offset Checkpoints and Business Correctness

### 10.1 Server-Side Offset Tracking

The native Stream client supports named consumers and manual tracking:

```java
Consumer consumer = environment.consumerBuilder()
    .stream("lab.streams.002.orders")
    .name("analytics-v1")
    .offset(OffsetSpecification.first())
    .manualTrackingStrategy().builder()
    .messageHandler((context, message) -> {
        processEvent(message);
        context.storeOffset();
    })
    .build();
```

`processEvent` is application logic you implement and ensure **actually completes** before checkpointing; this snippet is a skeleton, not a standalone compilable program.

**Important caveat:** production systems normally do not checkpoint after **every single message**; storing too often adds metadata entries and disk writes. You can checkpoint in batches of hundreds/thousands of messages plus flush intervals, trading off replaying recently processed uncheckpointed records on restart. That is why idempotency remains required.

### 10.2 Checkpointing Too Early Can Lose Business Effects

```text
WRONG:
  receive offset=500
  storeOffset(500)
  DB UPDATE fails / process crashes
  restart at offset >500
  -> event 500 is never applied to business state

BETTER:
  receive offset=500
  BEGIN DB transaction
    INSERT inbox(group,eventId) UNIQUE
    UPDATE business state
  COMMIT
  storeOffset(500)
  -> crash between COMMIT and storeOffset only replays, never doubles effect
```

To be precise: server-side offset tracking and your business DB are **not atomic with each other**. The better flow deliberately chooses **at-least-once replay + idempotent side effects**, rather than promising a "perfectly exact offset."

### 10.3 Inbox Schema for Multiple Reader Groups

```sql
CREATE TABLE IF NOT EXISTS stream_consumer_inbox (
    reader_group varchar(100) NOT NULL,
    event_id varchar(128) NOT NULL,
    payload_sha256 char(64) NOT NULL,
    processed_at timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (reader_group, event_id)
);

CREATE TABLE IF NOT EXISTS stream_projection_rows (
    reader_group varchar(100) NOT NULL,
    event_id varchar(128) NOT NULL,
    order_id varchar(128) NOT NULL,
    observed_status varchar(32) NOT NULL,
    PRIMARY KEY (reader_group, event_id)
);
```

Inside **the same DB transaction**, insert the marker and update the projection; roll back both on failure. **Scoping by logical reader group** is crucial: analytics and audit **each need their own effect** for the same event ID—never use a system-wide unique `event_id` that blocks the second group.

### 10.4 What Advantage Does an External Checkpoint in the Same Database Give?

If a consumer stores its **read model + checkpoint** inside **the same DB transaction**, both commit atomically in one database:

```sql
CREATE TABLE IF NOT EXISTS stream_group_offsets (
    reader_group varchar(100) NOT NULL,
    stream_name varchar(200) NOT NULL,
    last_processed_offset bigint NOT NULL,
    PRIMARY KEY (reader_group, stream_name)
);
```

```text
BEGIN SQL
  INSERT inbox(group,eventId) ON CONFLICT DO NOTHING
  IF new: UPSERT projection
  UPDATE stream_group_offsets
    SET last_processed_offset = max(last_processed_offset, currentOffset)
COMMIT SQL
```

Watch out for these caveats:
- If processing **in parallel** and advancing past a failing lower offset, restarting can **skip** that event. Never blindly apply `max` when completion can occur out of order.
- If an event fails, never checkpoint past it unless it was durably handed off to an exception work queue/outbox per contract.
- When using an external DB store, the native client offers `subscriptionListener` to pass `OffsetSpecification.offset(lastCommittedOffset+1)` on every subscribe; do not simultaneously enable server-side tracking without clear precedence rules.
- Offsets belong to a **stream/partition and logical group**; super streams must store offsets **per partition**.
- When source retention deletes older offsets, the DB checkpoint still exists while the underlying messages do not; detect gaps and recover from archives.

### 10.5 Retention Deletion Has No "Auto Catch-Up Miracle"

If a reader checkpointed 1000 while the earliest retained offset is now 5000, restarting cannot read 1001..4999 from the stream. Depending on protocol/client version, attaching may clamp to the earliest available offset or return an error/limit; **never treat a clean restart as proof zero data was lost**.

Instead, **detect gaps** via metrics/metadata, reconcile against source/archive records, and report data loss or partial rebuilds per business SLA. Never mark unreceived events as "processed."

## 11. Replay: Designing for Safe Re-reading

### 11.1 Three Distinct Replay Purposes

1. **Post-crash resume:** same reader group resumes from its stored offset; recently processed records may replay if checkpoints lagged.
2. **Historical backfill:** a new reader attaches from a timestamp or offset to ingest prior events.
3. **Projection rebuild:** create a v2 projection table or isolated shadow environment, scan days/months of history, then cut over.

Each purpose has a different **side-effect boundary**. Never use "replay" to re-trigger payments, emails, or shipments when business rules forbid repeats.

### 11.2 Rebuilding an Analytics Projection v2

```mermaid
flowchart TD
    S[("Stream log\nretained history")] --> OLD["analytics-v1\nproduction projection"]
    S --> NEW["analytics-rebuild-v2\nfrom first/timestamp"]
    NEW --> SHADOW[("projection_v2")]
    SHADOW --> VERIFY["Compare counts, sums,\nwatermark, schema version"]
    VERIFY -->|"Pass"| CUT["Read switch / cutover"]
    VERIFY -->|"Fail"| FIX["Repair mapping, replay isolated"]
    CUT --> MON["Monitor v2, keep rollback plan"]
```

**Procedure:**

1. Identify source event types, schema versions, and the expected time window.
2. Verify actual stream retention covers the full window, not just declared policies.
3. Create a **new reader identity** and dedicated target table (shadow projection); never reset a running production checkpoint.
4. Strip all **external side effects** from the rebuild job; write only to the read model/report.
5. Replay from `first`/timestamp; check for offset gaps and legacy schema events.
6. Catch up to the tail, measuring lag and consistency against the source of truth.
7. Cut over read traffic once reconciled with proof, preserving a rollback path.
8. Clean up temporary reader groups, shadow tables, and checkpoints per retention/audit policy; do not delete the source stream merely to "free space" right away.

### 11.3 Replay Is Not Queue-Style Automatic Error Redelivery

In a work queue, `NACK requeue=true` can route a message to another worker with retry semantics, and DLX captures poison messages. Stream readers **choose their own read position**. When hitting a poison event at offset 500:

- Skipping and checkpointing 501 risks dropping business effects for 500.
- Immediately retrying offset 500 endlessly creates a **hot loop**.
- Recording 500 into a **durable quarantine DB or work queue** inside a transaction before advancing per business policy requires storing payload, offset, schema, error, and owner evidence.
- If skipping is prohibited, **pause the logical group**, alert, fix the schema/consumer, and replay from the checkpoint.

**Do not directly apply** quorum queue `basicReject(requeue=false)` and DLX semantics to streams: streams lack that DLX/poison model.

### 11.4 Replay and GDPR/PII

Retaining stream history means retaining historical payloads. Audit: are secrets or PII in event bodies; who is authorized to start a `first` reader; how long is retention; encryption at rest and in transit; log sanitization; right-to-erasure and data classification. When personal data must be erased immediately for one individual, segment-based append-only retention alone cannot comply without cryptographic erasure, tokenization, or an external sensitive store.

## 12. When One Stream Is Not Enough: Super Streams and Ordering

### 12.1 A Single Stream Partition Has Scaling Limits

A regular stream has **one log order**. Adding differently named readers creates **fan-out**, not parallel partitioning for one read model. When event rates or projection write throughput exceed a single partition/active reader, use a **super stream**.

A super stream is a **logical stream backed by multiple stream partitions**, managed by the native stream client over an exchange/queue/bindings topology. Producers use a partition/routing key to pick a partition; a consumer group processes partitions in parallel.

```mermaid
flowchart LR
    P["Producer\npartition key=orderId"] --> X["Super stream routing"]
    X --> S0[("orders-0\nordered offsets")]
    X --> S1[("orders-1\nordered offsets")]
    X --> S2[("orders-2\nordered offsets")]
    S0 --> C0["Reader group A\npartition 0"]
    S1 --> C1["Reader group A\npartition 1"]
    S2 --> C2["Reader group A\npartition 2"]
```

### 12.2 Ordering Is **Per Partition**, Not Global

With a stable partition key `orderId`, events for one order generally route to the same partition so append order holds within that partition. However:

- There is no **single global offset** across the entire super stream; each partition keeps its own offsets.
- Events for order A and order B in separate partitions can be processed in arbitrary relative order.
- Repartitioning to increase partition count can change key→partition mappings, requiring a migration and ordering plan.
- Parallel callbacks within **one partition** can still complete out of order if the app dispatches tasks concurrently; preserving append order does not preserve completion order.
- If the business requires strict total order across all events, parallel partitions may be unsuitable.

### 12.3 Single Active Consumer Aids Continuity Without Creating Distributed Transactions

SAC on a named consumer keeps one instance active per group/stream or partition, with standbys taking over if the active dies. However:

- The active consumer can DB COMMIT and crash before checkpointing → its successor replays the event.
- The consumer group still needs idempotent read-model writes.
- With external checkpoints, the app must supply the right starting offset when a partition becomes active; `consumerUpdateListener` supports this.
- Standby failover incurs delay and never guarantees zero duplicates.
- Using SAC for a reader group does not cause the broker to skip events that group read if checkpoints were not persisted properly.

### 12.4 When Should You Avoid Super Streams?

If current throughput is only a few hundred messages/s and simple total ordering is helpful, super streams add unnecessary partition, checkpoint, and routing complexity. Start with **one stream**, measure publish/consume throughput, disk I/O, replay lag, and requirements; partition only when scaling and ordering trade-offs are quantified.

## 13. Replication, Safety, Availability, and History Length

Streams are persistent/replicated and rely on majority consensus to protect data within their fault model. Yet **having enough replicas does not guarantee 100% availability** if a leader fails, majority is lost, disks fill up, or networks partition. Nor is a stream a permanent backup.

| Situation | What to Expect | Application Notes |
|---|---|---|
| Healthy leader/replicas | Normal append/read per protocol. | Confirm + group offset tracking. |
| One replica offline while majority remains | Operations continue; offline member catches up later. | Monitor replication and member health. |
| Leader change | Brief disruption / recovery window. | Retry idempotent publishes; reconnect/resume consumers. |
| Stream loses majority | Data on disk may still become unservable. | Restore network/members; never force-promote a minority. |
| Publish confirm lost | Outcome is **UNKNOWN**. | Stable event ID / native dedup / outbox. |
| Reader checkpoint lost/lagging | Replays recent events. | Idempotent business processing. |
| Retention deletes old segments | Old offsets are no longer replayable. | Archive and data-loss gap detection. |
| Stream deleted or data dir lost | Replication never replaces backup/DR. | Backup/restore, rebuild from source of truth. |
| Disk pressure | Retention may not free space immediately due to segments. | Alerts and capacity headroom. |

**Do not conflate with quorum queues:** both share leader/replica/majority concepts, yet streams offer **non-destructive reads** and **retention**, whereas quorum queues focus on work-queue ACK semantics, dead-lettering, and retries.

### 13.1 Broker Durability Does Not Cover Your Business Database

A publisher-confirmed message sitting in a stream does not prove your analytics DB committed. Reading and updating a DB with an early checkpoint still drops effects; checkpointing late triggers replays. That is why consumer inbox/outbox, idempotency, and business reconciliation **remain essential** even on replicated streams.

### 13.2 Retention and DR Can Conflict

Broker replay works only within the **retained data window**. Backing up a stream should not replace backing up the source-of-truth domain DB, and log/consumer-offset restores must align with recovery point objectives. For multi-year financial or audit retention, pairing a stream with object-storage archives or an event store beats keeping years of retention directly on the operational broker.

## 14. Design Assumptions to Lock Down Before Implementing the Lab

Several decisions must be fixed before coding:

| Decision | Lab Choice | What Production Must Verify |
|---|---|---|
| Stream name | `lab.streams.002.orders` | Naming conventions, vhosts, ACLs, ownership, lifecycle. |
| Retention | 7 days and 1 GiB | Peak rate, size, replica disks, replay SLA, compliance. |
| Group names | `analytics-v1`, `audit-v1` | Stability/versioning, one active per group, checkpoint scope. |
| Producer | Unnamed in lab so re-publishes show duplicates clearly. | Stable name / publishing ID if enabling broker dedup. |
| Native port | `5552` | Advertised host/port, TLS, discovery, and load balancers. |
| Replay | `first`/numeric/`next` | Archived history, migrations, side-effect isolation. |
| Consumer processing | Console print + stored offset for demo. | DB transaction, idempotent inbox, partition-aware checkpoints. |
| Failure strategy | Lab does not fault-inject production. | Unknown outcomes, retries, SLAs, on-call runbooks. |

The lab's purpose is **not** to prove production exactly-once, but to observe concrete evidence of **one log serving multiple independent readers and replay**. Later sections layer in caveats around business data, retention, and consistency.

## 15. Lab Environment: RabbitMQ Stream Protocol on a Test Machine

### 15.1 Scope and Safety Conditions

The lab uses **a single local RabbitMQ node** purely to demonstrate offsets, history, and replay. **Never** use it to evaluate HA or majority availability: a single node cannot survive node failure. Prefix vhosts/streams with `lab.streams.002` and use synthetic event payloads.

Requirements: Java 17+, Maven 3.9+ (or Maven Wrapper), Docker Engine or a dev RabbitMQ node with plugin permissions, free localhost port `5552`, plus `5672`/`15672` for AMQP/Management if needed.

**In cluster/Kubernetes setups**, configure advertised host/port reachable from clients; a single-node demo does not model multi-replica failovers.

### 15.2 Spinning Up a Test Broker With Docker

**Bash on Linux/macOS:**

```bash
# Lab only: dedicated container name and volume to retain history.
docker run -d --name lab-streams-002 \
  -p 127.0.0.1:5552:5552 \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS='-rabbitmq_stream advertised_host localhost' \
  -v lab_streams_002_data:/var/lib/rabbitmq \
  rabbitmq:4-management

docker exec lab-streams-002 \
  rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management

docker exec lab-streams-002 rabbitmq-diagnostics listeners
```

**Windows PowerShell:** use backticks (line-continuation characters) at the end of each line:

```powershell
docker run -d --name lab-streams-002 `
  -p "127.0.0.1:5552:5552" `
  -p "127.0.0.1:5672:5672" `
  -p "127.0.0.1:15672:15672" `
  -e "RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS=-rabbitmq_stream advertised_host localhost" `
  -v "lab_streams_002_data:/var/lib/rabbitmq" `
  rabbitmq:4-management

docker exec lab-streams-002 rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management
docker exec lab-streams-002 rabbitmq-diagnostics listeners
```

**Version note:** `rabbitmq:4-management` is an illustrative tag from RabbitMQ tutorials; production must **pin exact patches/versions/digests**. If container names or ports collide, never delete someone else's service—pick another name and ports within your permitted lab environment.

**Lab credentials:** a localhost dev broker can use `guest/guest`. Never use default credentials in production or expose `5552/15672` to the public Internet. Management UI runs at `http://127.0.0.1:15672`.

**Verification:** `rabbitmq-diagnostics listeners` shows the Stream protocol listener on `5552`. Native clients can reach the entry port yet fail topology discovery if the broker advertises an internal Docker hostname; setting `advertised_host localhost` resolves host-side client connections in the lab.

### 15.3 If a Dev RabbitMQ Instance Is Already Installed Locally

```bash
# Run only on a DEV broker you are authorized to modify:
rabbitmq-plugins enable rabbitmq_stream
rabbitmq-plugins enable rabbitmq_stream_management
rabbitmq-diagnostics listeners
rabbitmqctl list_queues -p / name type arguments
```

Avoid enabling plugins or modifying listeners on production without a security and rollout review. If you lack change permissions, use a dedicated test broker.

### 15.4 Maven Project Layout

```text
rabbitmq-stream-history-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── StreamHistoryLab.java
```

`pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-stream-history-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>stream-client</artifactId>
            <version>1.13.1</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Use `stream-client`—do not confuse it with `amqp-client`: this lab connects via the native protocol on TCP 5552, using named readers and server-side offsets.

**Dependency caveat:** `1.13.1` was the version shown in the stable Stream Java Client docs at writing time; check artifact/release policies in your environment. Production requires dependency security scanning and pinned supported versions rather than treating this sample as pre-approved.

### 15.5 Modes Included in the Java Lab

| Command | Goal |
|---|---|
| `setup` | Create stream with 7-day, 1 GiB max retention. |
| `publish <prefix> <count>` | Publish a batch of events with confirms without exiting immediately after `send`. |
| `read <group> <count>` | **Named reader**: starts from `first` initially, then resumes from that group's stored offset. |
| `replay <count>` | Unnamed reader from `first`, replaying without touching group offsets. |
| `offset <offset> <count>` | Unnamed reader from a numeric offset without assuming contiguous offsets. |
| `tail <count>` | Unnamed reader from `next`, waiting only for new appends after subscribing. |
| `help` | Print usage without touching the broker. |

**There is no delete/reset mode.** Stop the container while preserving the volume to inspect history; never wipe volumes or purge streams unless you are certain data is no longer needed for reconciliation.

## 16. Java 17 Native Stream Client — Complete Program

**Assembly instructions:** concatenate the three Java blocks in `16.1`, `16.2`, and `16.3` verbatim **in order** into **one file** `src/main/java/demo/StreamHistoryLab.java`. Only the first block has `package`/imports and opens the class; the last block closes the class. Earlier illustrative Java snippets do not go into this file.

### 16.1 Imports, Configuration, Stream Creation, and Producer

```java
package demo;

import com.rabbitmq.stream.ByteCapacity;
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.ConsumerBuilder;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.NoOffsetException;
import com.rabbitmq.stream.OffsetSpecification;
import com.rabbitmq.stream.Producer;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class StreamHistoryLab {

    private static final String STREAM =
            "lab.streams.002.orders";

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank()
                ? fallback : value;
    }

    private static Environment environment() {
        return Environment.builder()
                .host(env("STREAM_HOST", "localhost"))
                .port(Integer.parseInt(
                        env("STREAM_PORT", "5552")))
                .username(env("STREAM_USER", "guest"))
                .password(env("STREAM_PASSWORD", "guest"))
                .virtualHost(env("STREAM_VHOST", "/"))
                .build();
    }

    private static void safeName(String label, String name) {
        if (name == null
                || !name.matches("[A-Za-z0-9._-]{1,70}")) {
            throw new IllegalArgumentException(
                    label + " must be 1..70 safe ASCII chars");
        }
    }

    private static int count(String value) {
        int number = Integer.parseInt(value);

        if (number < 1 || number > 10_000) {
            throw new IllegalArgumentException(
                    "count must be 1..10000");
        }
        return number;
    }

    private static void setup(Environment environment) {
        environment.streamCreator()
                .stream(STREAM)
                .maxAge(Duration.ofDays(7))
                .maxLengthBytes(ByteCapacity.GB(1))
                .maxSegmentSizeBytes(ByteCapacity.MB(100))
                .create();

        System.out.println(
                "Stream created or already exists: " + STREAM);
        System.out.println(
                "Retention requested: 7 days, about 1 GB. "
                + "Verify broker effective settings.");
    }

    private static void publish(
            Environment environment,
            String prefix, int messageCount)
            throws Exception {

        safeName("event prefix", prefix);

        CountDownLatch replies =
                new CountDownLatch(messageCount);

        AtomicInteger negative =
                new AtomicInteger();

        Producer producer = environment.producerBuilder()
                .stream(STREAM)
                // Unnamed in this lab:
                // no producer-name deduplication.
                .build();

        try {

            for (int i = 1; i <= messageCount; i++) {
                String eventId = prefix + "-" + i;

                // Synthetic JSON: prefix was validated.
                String payload = """
                    {"eventId":"%s",
                     "eventType":"order.created",
                     "schemaVersion":1,
                     "orderId":"order-%s-%d"}
                    """.formatted(
                            eventId, prefix, i).trim();

                producer.send(
                    producer.messageBuilder()
                            .addData(payload.getBytes(
                                    StandardCharsets.UTF_8))
                            .build(),
                    status -> {
                        if (!status.isConfirmed()) {
                            negative.incrementAndGet();
                        }
                        replies.countDown();
                    });
            }

            // Stream send() is ASYNCHRONOUS.
            boolean gotAllReplies =
                    replies.await(30, TimeUnit.SECONDS);

            if (!gotAllReplies) {
                throw new IllegalStateException(
                    "UNKNOWN publish outcome for "
                    + replies.getCount()
                    + " messages; do not assume absent.");
            }

            if (negative.get() > 0) {
                throw new IllegalStateException(
                    "Non-confirmed messages: "
                    + negative.get()
                    + ". Retry using stable event IDs.");
            }

            System.out.printf(
                    "PUBLISH CONFIRMED stream=%s count=%d "
                    + "prefix=%s%n",
                    STREAM, messageCount, prefix);
        } finally {
            producer.close();
        }
    }
```

**Lab producer:** creates an unnamed producer per invocation. Re-running `publish demo 3` appends three more records carrying the **same business event IDs**; this is intentional for studying duplicates and replay. For broker-side native deduplication, use a stable producer name + strictly increasing publishing IDs as covered in Section 9.

**Never treat callback timeouts as proof the broker did not store the message.** On retry, preserve the **exact logical event ID and payload** and enforce consumer idempotency; production requires an outbox/source of truth to know exactly which events to retry.

### 16.2 Consumers by Group, Replay, and Numeric Offset

```java
    private static void consume(
            Environment environment,
            OffsetSpecification start,
            String group,
            int wanted,
            boolean tracking) throws Exception {

        CountDownLatch seenLatch =
                new CountDownLatch(wanted);

        AtomicInteger seen =
                new AtomicInteger(0);

        AtomicLong first = new AtomicLong(-1);
        AtomicLong last = new AtomicLong(-1);

        ConsumerBuilder builder =
                environment.consumerBuilder()
                        .stream(STREAM)
                        .offset(start);

        if (tracking) {
            // Server-side cursor keyed by (stream, group).
            safeName("reader group", group);

            builder.name(group)
                    .manualTrackingStrategy()
                    .checkInterval(Duration.ofSeconds(1))
                    .builder();
        }

        Consumer consumer = builder
                .messageHandler((context, message) -> {

                    // This is a serial, synthetic demo handler.
                    // A real app must commit business effects
                    // before asking to store an offset.
                    int ordinal = seen.incrementAndGet();

                    if (ordinal > wanted) {
                        return; // Don't advance checkpoint beyond limit.
                    }

                    long offset = context.offset();

                    first.compareAndSet(-1, offset);
                    last.set(offset);

                    String body = new String(
                            message.getBodyAsBinary(),
                            StandardCharsets.UTF_8);

                    System.out.printf(
                            "READER group=%s offset=%d body=%s%n",
                            tracking ? group : "<no-tracking>",
                            offset, body);

                    if (tracking) {
                        // LAB: logging is the only effect.
                        // In business code: store after DB COMMIT.
                        context.storeOffset();
                    }

                    seenLatch.countDown();
                })
                .build();

        try {
            boolean reached =
                    seenLatch.await(20, TimeUnit.SECONDS);

            System.out.printf(
                    "FINISH group=%s received=%d/%d "
                    + "firstOffset=%d lastOffset=%d%n",
                    tracking ? group : "<no-tracking>",
                    Math.min(seen.get(), wanted),
                    wanted, first.get(), last.get());

            if (!reached) {
                System.out.println(
                        "No sufficient events in 20 s. "
                        + "For tail, publish AFTER listener started.");
            }

            if (tracking && last.get() >= 0) {
                // Request a final checkpoint then try to
                // observe that broker stored the offset.
                consumer.store(last.get());

                boolean observed = false;
                long until = System.nanoTime()
                        + TimeUnit.SECONDS.toNanos(6);

                while (System.nanoTime() < until) {
                    try {
                        long stored = consumer.storedOffset();

                        if (stored >= last.get()) {
                            observed = true;
                            System.out.printf(
                                    "CHECKPOINT group=%s "
                                    + "storedOffset=%d%n",
                                    group, stored);
                            break;
                        }

                    } catch (NoOffsetException notYetStored) {
                        // Normal if tracking was never stored.
                    }

                    Thread.sleep(100);
                }

                if (!observed) {
                    System.err.println(
                            "CHECKPOINT not yet confirmed. "
                            + "Restart may replay; process "
                            + "idempotently.");
                }
            }

        } finally {
            consumer.close();
        }
    }
```

**Invocation modes:**

- `read analytics-v1 3`: named reader `analytics-v1` with server-side checkpointing.
- `read audit-v1 3`: differently named reader with a **separate** checkpoint.
- `replay 3`: `OffsetSpecification.first()`, **untracked**, always attempts to read retained history.
- `offset 10 3`: reads from log offset 10 (not necessarily three messages starting at 10, 11, 12).
- `tail 2`: `OffsetSpecification.next()`, waits for **two newly appended events**.

**Production caveat:** in this lab, processing is just `System.out.printf`, so storing the offset right after printing demonstrates the API rather than proving business commits. In production, **commit the DB/side effect or durable handoff before `context.storeOffset()`**. Offset persistence can lag or batch; restarts still need idempotency. Avoid storing offsets on every single message at production throughput unless justified: frequent offset writes add metadata records and disk overhead.

**Named-group caveat:** once a group has a stored checkpoint, the client resumes from its stored offset **rather than reading from `first`**, even if the builder calls `.offset(OffsetSpecification.first())`. To replay ignoring existing checkpoints, use unnamed `replay` mode or a fresh group name in the lab.

### 16.3 Main and Command Parsing

```java
    private static void usage() {
        System.out.println("""
            StreamHistoryLab commands:
              setup
              publish <prefix> <count>
              read <group> <count>
              replay <count>
              offset <offset> <count>
              tail <count>
              help

            Connection env:
              STREAM_HOST=localhost
              STREAM_PORT=5552
              STREAM_USER=guest
              STREAM_PASSWORD=guest
              STREAM_VHOST=/

            Notes:
              read uses a NAMED consumer cursor;
              replay/offset/tail use NO tracking.
            """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length == 0 || "help".equals(args[0])) {
            usage();
            return;
        }

        String command = args[0];

        boolean correctCount = switch (command) {
            case "setup" -> args.length == 1;
            case "publish", "read", "offset" ->
                    args.length == 3;
            case "replay", "tail" -> args.length == 2;
            default -> false;
        };

        if (!correctCount) {
            usage();
            return;
        }

        try (Environment environment = environment()) {
            switch (command) {
                case "setup" -> setup(environment);

                case "publish" ->
                    publish(
                        environment,
                        args[1], count(args[2]));

                case "read" ->
                    consume(
                        environment,
                        OffsetSpecification.first(),
                        args[1], count(args[2]),
                        true);

                case "replay" ->
                    consume(
                        environment,
                        OffsetSpecification.first(),
                        null, count(args[1]),
                        false);

                case "tail" ->
                    consume(
                        environment,
                        OffsetSpecification.next(),
                        null, count(args[1]),
                        false);

                case "offset" -> {
                    long offset = Long.parseLong(args[1]);

                    if (offset < 0) {
                        throw new IllegalArgumentException(
                                "offset must be nonnegative");
                    }

                    consume(
                        environment,
                        OffsetSpecification.offset(offset),
                        null, count(args[2]),
                        false);
                }

                default -> usage();
            }
        }
    }
}
```

### 16.4 Lab Limitations to Note

- **No business DB in the lab:** printing to console is not a domain transaction. Proving effectively-once requires adding an inbox/ledger/side-effect DB and injecting faults at transaction boundaries.
- **No super stream / SAC setup:** super streams are covered structurally without production partition creation code in this program.
- **No producer deduplication:** deliberately uses an unnamed producer so resending the same ID appends again. Section 9 explains producer names + publishing IDs.
- **No TTL/time-travel simulation:** 7-day / 1 GiB retention will not trigger on a handful of tiny messages; never infer from an untouched lab stream that retention is disabled.
- **Per-message checkpointing fits small labs only:** production incurs metadata cost and needs batching/flush strategies.
- **No benchmarks run here:** throughput depends on broker disks, network, compression, batching, sizes, clients, replicas, and topology.
- **Single node is not HA:** never use this Docker lab to claim streams survive network partitions or majority loss.
- **No default credentials in production:** configure TLS, RBAC, vhost isolation, and secret management.
- **No compiled/executed proof included at authoring time:** learners should set up their own Maven project, run it, and verify against a test RabbitMQ instance following the steps.

## 17. Walking Through Scenarios: History, Replay, Multiple Reader Groups

### 17.1 Preparing and Verifying the Stream

Bash from `rabbitmq-stream-history-lab`:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args=setup

docker exec lab-streams-002 \
  rabbitmqctl list_queues -p / name type arguments
```

Expect `lab.streams.002.orders` with type `stream` and retention matching `setup` or another **effective policy** if an admin applied one. Never redeclare a same-named queue with a different type; resolve `406 PRECONDITION_FAILED` via topology/vhost/naming rather than deleting production queues.

### 17.2 Scenario A — Appending Three Confirmed Events

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="publish demoA 3"
```

Expected output:

```text
PUBLISH CONFIRMED stream=lab.streams.002.orders count=3 prefix=demoA
```

Three records carry `eventId=demoA-1`, `demoA-2`, `demoA-3`. Offsets usually start near 0 on a fresh stream with no tracking entries yet, **though you must never hard-code** them as always 0/1/2 across multiple runs.

If callbacks time out or return negative confirms, `PUBLISH CONFIRMED` will not print; classify outcomes per message rather than assuming nothing reached the log.

### 17.3 Scenario B — Analytics Group Reads From Early History

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="read analytics-v1 3"
```

Example output:

```text
READER group=analytics-v1 offset=0 body={"eventId":"demoA-1",...}
READER group=analytics-v1 offset=1 body={"eventId":"demoA-2",...}
READER group=analytics-v1 offset=2 body={"eventId":"demoA-3",...}
FINISH group=analytics-v1 received=3/3 firstOffset=0 lastOffset=2
CHECKPOINT group=analytics-v1 storedOffset=2
```

Offsets and lines are illustrative, not strict 100% literal output. Without an app DB, logging receipt only proves the client received bytes and checkpointed—not business side effects.

### 17.4 Scenario C — Audit Group Reads *the Exact Same Three Events*

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="read audit-v1 3"
```

**PASS:** `audit-v1` reads **demoA-1..demoA-3**, even after `analytics-v1` stored its offset and exited. This proves **non-destructive reads** and independent logical readers.

**Pitfall:** if you previously ran the lab against the same volume and group name, `analytics-v1` may already hold a stored offset; `read analytics-v1 3` will resume from there instead of `first`. To practice cleanly, use fresh group names `analytics-lab2`/`audit-lab2` or untracked `replay`. Never delete production group offsets or streams to "start over."

### 17.5 Scenario D — Analytics Resumes With Only New Events

Publish two more events:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="publish demoB 2"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="read analytics-v1 2"
```

Because `analytics-v1` already stored its checkpoint, this run **typically** receives `demoB-1`/`demoB-2` rather than `demoA`. Run `read audit-v1 2` independently for audit; the two groups' offsets remain decoupled.

**If a few older messages reappear:** stored offsets can lag or checkpoints may not have flushed before exit. That reinforces at-least-once replay: never rely on "zero duplicates" for correctness—use inboxes and idempotency.

### 17.6 Scenario E — Replaying History Without Altering Group Checkpoints

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="replay 5"
```

`replay` creates an unnamed consumer starting from the **first retained offset**, independent of `analytics-v1`/`audit-v1`. It can read all five events `demoA-1..demoB-2`. Running `read analytics-v1` afterward confirms the unnamed replay did not "advance" analytics' checkpoint to the tail.

**PASS:** investigator replays do not disturb production tail-reading groups.

### 17.7 Scenario F — Reading From a Numeric Offset

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="offset 2 2"
```

Expects reading from position 2 or the next available offset per broker/client; **never conclude** that is always the third event. Server-side tracking entries, gaps, retained segment boundaries, and multiple runs cause ordinal message numbers to diverge from numeric offsets.

### 17.8 Scenario G — `next` Waits Only for **New** Messages

Open **Terminal A**:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="tail 2"
```

Once subscribed with `OffsetSpecification.next()`, Terminal A **waits for new publishes**. Open **Terminal B** and send new events:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="publish demoC 2"
```

Terminal A receives `demoC-1`/`demoC-2` if appended **after the subscription became active**. If the publisher sent too early before Terminal A attached, those records **are not `next` records**, because `next` skips preexisting history; retry with a new prefix if needed.

### 17.9 Scenario H — Verifying Retention Boundaries Cannot Be Bypassed

The stream was declared with `max-age=7D` and `max-length-bytes=1GiB`. With a handful of small events, **no** segment pruning occurs: learners will observe history remains replayable after readers finish.

To test real retention pruning, use a **separate permitted test stream** configured with small segment size, age, and byte limits, and generate enough data to roll segments over; monitor **earliest retained offset** and disk segments. Never run `purge` or `delete` on real source streams to simulate retention. Never alter system clocks or production policies just to demonstrate TTL.

**Key explanation for your report:** once retention deletes the segment holding offset 0, no reader can recover that record from the stream alone, even if `storedOffset`/cursor still holds 0.

### 17.10 PowerShell Commands on Windows

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=publish demoA 3"

mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=read analytics-v1 3"

mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=read audit-v1 3"

mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=replay 3"

mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=offset 1 2"

mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=tail 2"
```

In PowerShell, wrap `-Dexec.args=...` values containing spaces in quotes, and do not use Bash-style `\` line continuations. Run `tail` in one terminal, and only after it becomes active, run `publish` from a second terminal.

### 17.11 Acceptance Matrix

| Scenario | Action | Expected Reader Behavior | Deleted After Consume? |
|---|---|---|---|
| Publish A1..A3 | Producer confirms succeed. | No reader needed yet. | No. |
| Analytics reads 3 | `read analytics-v1 3`. | Receives A1..A3, stores analytics cursor. | **No.** |
| Audit reads 3 | `read audit-v1 3`. | **Also** receives A1..A3, stores audit cursor. | **No.** |
| Publish B1..B2 | Append new events. | Either group resumes independently. | No. |
| Analytics resumes | `read analytics-v1 2`. | Typically B1, B2 once A3 checkpoint saved. | No. |
| Unnamed replay | `replay 5`. | A1..B2 remain while retained. | No. |
| Numeric offset | `offset X N`. | Reads from log position, not ordinal count. | No. |
| Tail next | `tail 2` then publish C1, C2. | Receives only records appended after subscribing. | No. |
| Retention prunes old segments | Old data hits byte/age cap. | Replays from earliest retained; window may be lost. | **Deleted by retention**, not by ACK. |

**Lab conclusion:** multiple readers + named offsets/replay are core stream capabilities. All three groups read the same retained records; no group can "ACK away history" from another. Enforcing retention and checkpoint correctness remains an architectural responsibility.

## 18. Spring AMQP: Distinguishing AMQP Listeners From Stream Listeners

A Spring application has two integration paths:

- **Spring AMQP `RabbitTemplate` / `@RabbitListener` over AMQP 0-9-1:** accesses a `stream`-type queue resource using `x-stream-offset` and stream-compatible QoS/ACK semantics, managing durable checkpoints externally if needed.
- **Spring Stream integration `spring-rabbit-stream`:** uses native `RabbitStreamTemplate` and `StreamListenerContainer`/`StreamRabbitListenerContainerFactory` for native offset tracking, producer dedup, and advanced stream capabilities.

**Do not blindly copy `SimpleRabbitListenerContainerFactory` settings onto native Stream listeners:** certain `@RabbitListener` attributes like `concurrency` may not behave identically on stream containers; consult your Spring AMQP version docs.

### 18.1 Declaring a Stream via `QueueBuilder` or `StreamAdmin`

With Spring AMQP (using a distinct name to avoid colliding with the Java lab):

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StreamQueueConfiguration {

    @Bean
    Queue orderHistoryStreamQueue() {
        return QueueBuilder
                .durable("lab.streams.002.spring.orders")
                .stream()
                .withArgument("x-max-age", "7D")
                .withArgument(
                    "x-max-length-bytes", 1073741824L)
                .build();
    }
}
```

`QueueBuilder.stream()` sets `x-queue-type=stream`. However, **RabbitAdmin** typically triggers declarations when an AMQP connection opens; an app **using only the native Stream plugin** might not trigger `RabbitAdmin` automatically as expected. Use `StreamAdmin`/IaC/dedicated provisioning for native streams.

Example with `StreamAdmin`:

```java
import com.rabbitmq.stream.Environment;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.rabbit.stream.support.StreamAdmin;
import org.springframework.context.annotation.Bean;

@Bean
StreamAdmin nativeStreamAdmin(Environment env) {
    return new StreamAdmin(env, creator -> {
        creator.stream("lab.streams.002.spring.orders")
            .maxAge(java.time.Duration.ofDays(7))
            .create();
    });
}
```

This snippet belongs inside a Spring `@Configuration` class, not a standalone file. Verify method signatures in your **chosen Spring AMQP version**, and avoid provisioning the same stream name from both `RabbitAdmin` and `StreamAdmin` with conflicting arguments.

### 18.2 Native Listener With Server-Side Offset Tracking

Configuration skeleton:

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;

@Configuration
public class StreamReaderConfiguration {

    @Bean("analyticsNativeFactory")
    RabbitListenerContainerFactory<StreamListenerContainer>
            analyticsNativeFactory(Environment env) {

        StreamRabbitListenerContainerFactory factory =
                new StreamRabbitListenerContainerFactory(env);

        factory.setNativeListener(true);
        factory.setConsumerCustomizer((listenerId, builder) -> {
            builder.name("analytics-spring-v1")
                    .offset(OffsetSpecification.first())
                    .manualTrackingStrategy();
        });

        return factory;
    }
}
```

Listener:

```java
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.MessageHandler.Context;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AnalyticsStreamListener {

    private final AnalyticsProjectionService projection;

    public AnalyticsStreamListener(
            AnalyticsProjectionService projection) {
        this.projection = projection;
    }

    @RabbitListener(
        id = "analytics-native-reader",
        queues = "lab.streams.002.spring.orders",
        containerFactory = "analyticsNativeFactory")
    public void onEvent(Message message, Context context) {

        // Spring @Transactional service:
        // atomic inbox marker + projection write;
        // returns after DB COMMIT via proxy.
        projection.applyOnce(message.getBodyAsBinary());

        // Stream offset tracking is separate from DB COMMIT.
        context.storeOffset();
    }
}
```

`AnalyticsProjectionService` is an application service you create and wire to a proper transaction manager; this skeleton is not a complete Spring project. If the service throws an exception, **do not** store the offset past the failing event. Add error handlers, retries, and reconciliation while avoiding hot loops on poison events.

**Important:** once `analytics-spring-v1` has a stored offset, `.offset(first())` will not replay from the start because named offset tracking takes precedence. Never change production consumer names carelessly and trigger unintended side effects.

### 18.3 Sending With `RabbitStreamTemplate`

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

@Bean
RabbitStreamTemplate historyTemplate(Environment env) {
    RabbitStreamTemplate template = new RabbitStreamTemplate(
        env, "lab.streams.002.spring.orders");

    template.setProducerCustomizer(
        (name, builder) ->
            builder.name("order-history-spring-producer"));

    return template;
}
```

Applications can call `RabbitStreamTemplate.convertAndSend(payload)` and inspect the `CompletableFuture<Boolean>`; **never** treat an async send call returning without exception as broker confirmation. When enabling a stable producer name, manage publishing IDs and sequence ownership per native dedup rules (Section 9), especially across multiple instances.

### 18.4 One Reader Group Does Not Mean "Only One Writer to the Projection"

If two `@RabbitListener` instances share the name `analytics-spring-v1` without SAC or partition coordination, both can process the same events redundantly. Use:

- One active reader per group (or properly configured SAC).
- Unique `(reader_group, event_id)` constraints in the DB.
- Proper checkpoint ordering, never advancing past uncommitted business errors.
- A super stream if parallel partitions keyed by a stable ID are needed.
- Dedicated connections, queue naming, metrics, and ownership.

## 19. Monitoring, Capacity, and Stream Operations

### 19.1 Do Not Measure Only Queue Ready/Unacked

Work queues watch `Ready` and `Unacked` to track backlog. A stream is a **persistent history log**, so operational questions differ:

- Total bytes and segments currently retained in the log.
- Earliest and latest retained offsets/timestamps.
- Which offset reader `analytics-v1` has processed up to.
- Time lag from **event time to processing completion** for each reader.
- Append rate and read/s per group, plus disk/network egress.
- How soon old data will be pruned by retention; is the slowest reader risking a gap?
- Are concurrent readers/replays saturating disk I/O, page cache, or replica networks?
- Are publisher confirms seeing abnormal latency, NACKs, or `UNKNOWN` outcomes?

**A very long log is not automatically a "broken backlog":** retaining history is the goal; bottlenecks show up in **reader lag relative to tail and retention horizon**, not un-ACKed retention size.

### 19.2 Suggested Metrics and SLOs

| Suggested Metric | Meaning | What to Alert On |
|---|---|---|
| `stream_append_rate_per_sec` | Producer append throughput. | Spikes exceeding capacity. |
| `stream_publish_confirm_latency_seconds` | Time to broker confirm. | p95/p99 spikes, unknown publishes. |
| `stream_publish_confirm_unknown_total` | Client timeouts/disconnects with uncertain outcome. | Reconciliation backlogs, retry storms. |
| `stream_disk_bytes` | Segment footprint across replicas. | Approaching disk free thresholds. |
| `stream_segments_count` | Segment rollover and retention pace. | Overly large segments delaying pruning. |
| `stream_retained_earliest_offset` | Earliest readable log position. | Reader checkpoint falling before earliest offset. |
| `stream_retained_latest_offset` | Latest tail watermark. | Compare against group progress. |
| `stream_group_last_processed_offset` | Checkpoint per reader group/partition. | Rising lag; stuck readers. |
| `stream_group_event_time_lag_seconds` | Delay from event timestamp to DB commit. | Breaching business freshness SLO. |
| `stream_group_retention_headroom_seconds` | Estimated margin before falling behind oldest retained data. | Risk of losing replay window. |
| `stream_group_duplicate_events_total` | Replay duplicates suppressed by inbox. | Abnormal crash loops or checkpoint lag. |
| `stream_group_poison_event_total` | Schema/processing failures. | Blocked partition or hot loops. |
| `stream_consumer_reconnections_total` | Leader switches / network drops. | Elevated churn. |
| `stream_replica_member_online` | HA / safety. | Loss of quorum or redundancy. |
| `stream_replay_bytes_per_sec` | Replay burst I/O. | Impact on live consumers. |
| `stream_snapshot_restore_gap_total` | Gaps after archival/restores. | Missing history. |

These are **naming suggestions for dashboards and derived application metrics**, not claims that RabbitMQ or Prometheus exporters expose all of them under these exact names. Verify actual Stream plugin/Management metrics for your version and instrument consumer metrics in your app.

### 19.3 Avoid Excessive Label Cardinality

Never attach `eventId`, `orderId`, or raw payload hashes as Prometheus labels; millions of distinct label values overload metrics backends and create privacy leaks. Keep dimensions bounded: `stream`, `reader_group` (controlled set), `partition`, `environment`, `outcome`, and use access-controlled logs/traces to look up specific event IDs.

### 19.4 CLI / Management UI Inspection

```bash
# Test broker:
rabbitmq-diagnostics listeners

# Inspect stream resource type and arguments:
rabbitmqctl list_queues -p / \
  name type arguments state

# Cluster overview, running nodes:
rabbitmq-diagnostics cluster_status

# Enabled plugins:
rabbitmq-plugins list -e
```

Management UI → **Queues and Streams**, open `lab.streams.002.orders`. Inspect `type=stream`, retention/effective policy, leader/replicas, resource usage, and stream metrics as displayed by your plugin/edition/version.

Management HTTP API metadata query (URL-encode vhost `/` as `%2F`):

```bash
curl --user guest \
  "http://127.0.0.1:15672/api/queues/%2F/lab.streams.002.orders"
```

Illustrative output:

```json
{
  "name": "lab.streams.002.orders",
  "vhost": "/",
  "type": "stream",
  "arguments": {
    "x-queue-type": "stream"
  }
}
```

**Do not** conclude `messages_ready=0` means the stream holds no history if the Management API does not report stream logs like queue depth; check offset/retention metadata and run a **test `first` reader** in a permitted environment to verify.

### 19.5 Disk and Page Cache

Streams persist on disk and lean on the **filesystem page cache** for fast reads. Inside containers, memory accounting/page cache limits and disk I/O affect latency. Increasing retention raises disk requirements; multiple groups replaying the same log raise network egress and read I/O, especially for cold data evicted from cache.

A solid capacity plan accounts for:

- Peak publish events/s and average/p99 payload sizes.
- Replica count and failure-domain placement.
- Number of readers + replay concurrency + max catch-up rate.
- Segment size and max-age / max-length retention.
- Disk free alarm thresholds, rollover/compaction behavior.
- Read throughput during leader/replica failovers.
- Compression choices (CPU vs. disk/network).
- Quotas/tenant isolation so one group's replay cannot starve producers or other groups.

### 19.6 Two Types of Lag to Distinguish

**Offset lag** = tail position − group stored offset—useful for tracking progress, yet misleading when offsets are **non-contiguous**.

**Time lag** = now − timestamp of the most recently processed event (or ingest timestamp), tying more directly to freshness SLAs. If a reader filters a subset of events, do not measure lag by subtracting total offsets blindly.

When retention prunes data, **lag shrinking due to lost history** must never be reported as catching up. Track a separate `retention gap` or missing-window metric.

## 20. Runbook: Lagging Readers, Failed Replays, Unavailable Streams

### 20.1 Reader Slower Than Retention

```mermaid
flowchart TD
    A["Reader lag rising"] --> B{"Stored cursor still within retained window?"}
    B -->|"Yes"| C["Measure catch-up capacity\nCPU/DB/network/disk"]
    C --> D["Scale reader if topology allows\nor reduce replay contention"]
    B -->|"No"| E["RETENTION GAP: cannot fully replay\nfrom RabbitMQ alone"]
    E --> F["Fetch archive/source-of-truth\nor approved partial rebuild"]
    F --> G["Reconcile business effects\nand record data completeness"]
    D --> H["Monitor time lag and retention margin"]
    G --> H
```

1. Record stream/partition, reader group, stored offset, earliest retained offset, latest tail, schema versions, and timestamps.
2. Compute the missing window; **never** jump the cursor to the tail and mark it "caught up."
3. Verify whether an archive/object store or source event store holds the missing data.
4. If an archive exists, backfill **idempotently** into a separate projection before resuming the stream, reconciling order and dedup.
5. If unavailable, escalate the data gap to business owners and update completeness flags/reports.
6. Resize retention and capacity going forward; raising `max-age` after the fact cannot recover already-deleted segments.

### 20.2 Replay Hurting Live Traffic

If a rebuild reader spikes read I/O and slows publisher confirms:

- Cap concurrent replay readers and batch sizes.
- Leverage replica reads / client topology awareness where supported.
- Monitor disk I/O, page cache, network bandwidth, and leader/replica health.
- Consider separating workloads or stream clusters for heavy analytical backfills.
- Protect live SLOs by throttling replays with clear progress/checkpoints.
- Never delete history to "reduce load quickly" without archives and approval.

### 20.3 Publisher `UNKNOWN` After Network Reset

When a producer misses a confirm, keep the logical event ID, original body, and stable publishing ID if native dedup is properly configured. Never republish the same logical event under a new ID. Inspect the outbox, `getLastPublishingId()`, logs, and consumer inbox; retry with backoff and caps. Never treat `producer.send()` returning as proof of commit.

### 20.4 Group Checkpoint Exists Without Business Effect

Usually caused by storing offsets before DB COMMIT, misconfigured transaction proxies, non-durable async side effects, or swallowed SQL exceptions followed by checkpointing. Pause the group, identify affected offsets/events, backfill from retained history or archives, fix the consumer to **commit effects before storing offsets**, and add an inbox. If retention already deleted the history, treat it as a data-integrity incident rather than a client retry issue.

### 20.5 Poison Event Blocking a Group

- Never use work-queue-style DLX/`basicReject` as a default assumption for streams.
- Quarantine the event body, metadata, and error in a **durable record** (DB or work queue) per policy, then decide to skip or halt.
- If zero loss is mandatory, stop advancing checkpoints at the bad event and page owners.
- If the projection is derived and rebuildable, skipping with an audited gap record and original offset may be approved.
- Never block all producers on the stream simply because one reader hit a bad message.

### 20.6 When Stream Leader / Quorum Is Unavailable

Inspect node connectivity, stream members, current leader, disk alarms, resource pressure, advertised addresses, and client reconnection/discovery. Restore members and networking **before** making destructive changes. Losing majority makes the stream unavailable even while data stays on disk. Timed-out publisher confirms stay `UNKNOWN`; reconnecting consumers must resume cleanly and deduplicate.

### 20.7 Retention Shrinks After a Policy Change

If an admin lowers `max-age` from 30 days to 7 days or shrinks `max-length-bytes`, slow readers can lose their replay window. Before applying:

1. Inventory all consumer groups/readers and their stored offsets.
2. Estimate the new earliest retained timestamp after the policy takes effect.
3. Verify legal/audit retention rules and downstream SLAs.
4. Prepare an archive/backfill plan, notify owners, and schedule rollout.
5. Watch initial segment deletions and group lag.
6. If shrinking retention drops history, never promise that reverting the policy will bring deleted data back.

### 20.8 Security and Access to Historical Data

Stream replay lets a new reader inspect **large amounts of historical data**, making `read` permission on a stream more sensitive than on a short-lived work queue. Enforce least-privilege vhosts/permissions, TLS, credential rotation, client identity traceability, data minimization, bounded retention, encryption at rest where required, and replay auditing. Never give a debugging account blanket permission to replay years of PII unnecessarily.

## 21. Diagnostic Table: Wrong Model or Missing Configuration

| Symptom | Likely Cause | Resolution |
|---|---|---|
| Audit reader misses older events even though stream retains them | Reader started at `next` or named consumer has a checkpoint near tail. | Use `first`/timestamp/unnamed replay or a new group; inspect cursor. |
| Newly created audit reader sees events only from today | Retention already deleted earlier segments. | Check earliest retained offset; backfill from archive/source. |
| Analytics finishes reading, yet fulfillment also sees the same event | **Expected** for independent readers. | Do not treat as a duplicate across distinct logical groups. |
| Two analytics instances both process the event and double-count | Missing SAC/partition coordination and missing business dedup. | One active per group/partition + unique inbox. |
| Consumer stores offset, then DB write fails | Checkpointed before business COMMIT. | Reverse order: DB COMMIT before storing offset; reconcile gap. |
| Consumer DB COMMIT succeeds, then crashes before storing offset | At-least-once replay. | Inbox / unique business effect; checkpoint on retry. |
| `read analytics-v1 3` does not start from `first` | Named consumer already has a stored offset, overriding builder `first`. | Use a new group or unnamed replay; never reset prod casually. |
| Stream jumps from offset 4 to 7 with no 5 or 6 | Offsets can be non-contiguous due to metadata/tracking entries or filtering. | Do not infer data loss solely from gaps; check source/reader records. |
| `last` returns several old messages | `last` attaches at the **last chunk**, not `next`. | Use `next` if you only want new appends. |
| `next` sits idle despite stream history | `next` waits only for records appended after subscribing. | Use `first`/offset to replay. |
| Timestamp attach delivers messages earlier than requested time | Indexing/transport aligns to chunk boundaries. | Filter on application timestamps if exact windows are required. |
| 7-day retention still holds a 9-day-old segment | Deletion is per segment; active last segment stays until rollover. | Check segment size, rollover, and effective policies. |
| 3-day-old data vanished under `max-age=7D` | `max-length-bytes` / size policy triggered first. | Check both age and size; expand capacity or archiving. |
| Raised retention after incident, yet old data is still missing | Deleted segments cannot be restored by editing policy. | Backfill from archive/backup/source of truth. |
| Disk full even though consumers read everything | Reading does not delete stream logs; retention has not pruned enough. | Tune retention/segments/capacity; never send more ACKs to "free disk." |
| Management shows `messages_ready=0` while replay reads data | Stream metrics do not map 1:1 to work-queue depth. | Inspect stream logs/offsets/retention rather than assuming empty. |
| `406 PRECONDITION_FAILED` creating stream | Same-named queue exists with different type or arguments. | Use a new name/vhost/migration; never delete prod queues. |
| AMQP consumer receives nothing from stream | Missing `basicQos`, missing manual ACK, wrong `x-stream-offset`, or bindings. | Per-consumer QoS, manual ACK/credit, check routes/permissions. |
| `basicGet` behaves strangely compared to normal queues | Streams use subscriptions/offsets, not polling get as a history browser. | Use `basicConsume` with `x-stream-offset` or native Stream client. |
| Server-side offset tracking does not work | Using AMQP 0-9-1 core instead of native plugin, or unnamed consumer. | Native `rabbitmq_stream`, `.name(group)` + tracking strategy, or external DB. |
| Two same-named readers interfere with each other's checkpoints | Sharing one logical consumer identity rather than independent groups. | Give distinct names per group/stream; audit changes. |
| Single stream fails to scale read model across workers | Independent fan-out is not partition load-sharing. | SAC / partitioned super stream or ordered parallel downstream handling. |
| Super stream processes events out of global order | Ordering is per partition only, not global. | Pick a stable partition key and enforce domain sequence versions. |
| Producer `send` returns yet message is absent | `send` is async; process exited before broker confirm. | Await callbacks/confirms; add producer outbox if needed. |
| Producer timeout + retry creates duplicates | Confirm lost, unnamed producer, or minted new IDs. | Stable event ID, named publishing IDs / consumer dedup. |
| Broker dedup "drops" a new valid event | Two publisher instances share a producer name with conflicting sequence IDs. | Single owner per name/thread, monotonic sequence, audit producer identity. |
| Native client connects to 5552 then disconnects | Stream plugin off, unreachable advertised address, or TLS mismatch. | Check listeners/plugin/advertised host/TLS/network. |
| AMQP 5672 works while Java Stream Client fails | Stream plugin/listener 5552 differs from AMQP listener. | Enable plugin, expose 5552, verify topology discovery. |
| Stream plugin enabled yet new reader cannot read | Wrong vhost/permissions, auth error, or wrong consumer/stream name. | Least-privilege ACLs, check auth logs and vhost. |
| Publish confirmed yet business DB lacks data | Broker confirm does not mean consumer transaction committed. | Fix inbox/checkpoint order, error handling, lag metrics. |
| Replay doubles DB projection values | Replay re-ran non-idempotent aggregate updates. | Unique group-event markers or rebuild into v2 projection. |
| Poison event triggers hot loop | Immediate retry on same offset with no backoff or quarantine. | Pause reader, durable error record, retry budget/isolated repair. |
| Stream lost leader while one replica still has files | Majority/replica membership or disk/network failure. | Restore quorum; never force-promote a minority. |
| Added cluster node, stream did not gain a replica automatically | Membership/placement does not auto-expand onto new nodes. | Use supported replica-management commands; verify actual members. |
| `read group` times out in lab | Insufficient new events after stored checkpoint, or retention gap. | Publish more events, use replay/fresh group, check earliest/latest offsets. |
| Audit reader needs 2 years while retention is 30 days | Architecture/budget cannot satisfy replay SLA on broker alone. | Archive/object store + backfill; never promise streams as legal archive. |
| Stream with few groups still runs slowly | Disk read I/O / page cache / network, single partition, or downstream DB bottleneck. | Profile live vs. replay throughput, partitions/cache/quotas, tune. |
| Need DLX/priority for failed jobs | Streams lack traditional queue semantics for these. | Use a quorum/classic work queue or hybrid design. |

### 21.1 Diagnostic Decision Flow Before Fixing

```mermaid
flowchart TD
    A["Reader sees no events"] --> B{"Which offset mode is used?"}
    B -->|"next"| C["Does not read history\nonly new appends"]
    B -->|"named stored offset"| D["Compare group cursor\nand earliest retained"]
    B -->|"first/offset/timestamp"| E["Check retention\npermissions/stream name"]
    D --> F{"Cursor before earliest retained?"}
    F -->|"Yes"| G["DATA GAP / archive backfill"]
    F -->|"No"| H["Consumer state/handler/DB/flow"]
    E --> H
    C --> I["Choose first/replay if needed"]
    H --> J["If business effect missing,\ncheck checkpoint-before-COMMIT"]
```

**Diagnose in order:** stream existence → plugin/protocol → offset specification/name → retention window → consumer handler/DB → broker resources; never stop at "RabbitMQ isn't delivering messages."

## 22. Production Checklist for Selecting and Deploying Streams

### 22.1 Decision Checklist

- [ ] Genuine need for **non-destructive history/replay**, not merely a job queue.
- [ ] Multiple logical reader groups must receive the same logical events.
- [ ] Maximum **replay horizon** defined for the slowest reader and incident response.
- [ ] Retention age/size/disk/replicas satisfy the horizon with headroom.
- [ ] Compared against classic/quorum queues, multi-queue fan-out, and external event stores.
- [ ] No reliance on DLX, per-message TTL, or priority semantics that streams lack.
- [ ] Verified whether one partition meets throughput or a super stream is required.
- [ ] Ordering requirements documented per domain key and partition, without assuming global total order when scaling out.
- [ ] Privacy/GDPR/PII/audit implications of replay history evaluated.
- [ ] Archive/DR strategy exists for when retention prunes data or a broker suffers permanent loss.

### 22.2 Publisher and Protocol Checklist

- [ ] Native Stream client selected when offset tracking, producer dedup, or super streams are needed.
- [ ] Stream plugin enabled and TLS/advertised hostname/port verified from the **client network**.
- [ ] Producers await positive confirms; never treat async `send` return as persisted.
- [ ] Timed-out/pending confirms logged as **UNKNOWN**, never assumed absent.
- [ ] Stable business `eventId` and original payload preserved across retries.
- [ ] If native dedup enabled: stable producer name, single owner, strictly increasing publishing IDs, no mixing auto and custom sequences.
- [ ] Producer outbox or source of truth can replay events after a process crash.
- [ ] Broker plugin/client versions, authentication, vhost permissions, and TLS pinned and tested.

### 22.3 Consumer / Reader Groups Checklist

- [ ] Every logical group has its own consumer identity/offset store, avoiding accidental name reuse.
- [ ] Clear understanding of when `first`, `next`, `last`, numeric, and timestamp apply, especially named-checkpoint precedence.
- [ ] Business processing **COMMITs before checkpointing**, never storing offsets before durable side effects.
- [ ] Inbox/unique constraints, idempotent handlers, and collision checks in place.
- [ ] Offsets scoped per stream/partition and group, not globally across a super stream.
- [ ] If processing concurrently, checkpoints never jump over lower unfinished offsets.
- [ ] Poison-event policy defined: pause/retry budget/quarantine record, no hot loops.
- [ ] Restore/checkpoint handoff steps verified during reader failovers and rolling upgrades.
- [ ] Separate consumer group used for replays/rebuilds so unintended external side effects never fire.
- [ ] Never rely on AMQP stream ACKs to assume messages were deleted.
- [ ] Crash tests after DB COMMIT before `storeOffset` and restart duplicate tests verified.

### 22.4 Retention, Operations, and Security Checklist

- [ ] Effective `max-age`/`max-length-bytes` policies and segment sizes verified on the broker.
- [ ] Earliest retained vs. slowest group checkpoint monitored, with **retention gap** alerts.
- [ ] Per-replica disk usage, page cache, segment count, and replay I/O monitored.
- [ ] Alerts configured for producer confirm `UNKNOWN`, consumer lag, schema errors, and checkpoint stalls.
- [ ] Reader permissions, PII minimization, TLS/at-rest encryption, and replay auditing designed.
- [ ] Separate SLOs defined for live processing and offline replays.
- [ ] Concurrent replay jobs and read rates capped to protect live traffic.
- [ ] Schema evolution plan covers historical events retained in the log.
- [ ] Backup/archive and business reconciliation plans ready when retention has pruned data.
- [ ] Changes to retention, group names, or partition counts have migration, rollback, and owner approval.
- [ ] Cluster has proper replica/member placement and recovery drills across failure domains.

### 22.5 Quick Selection Flow After Hands-On Practice

```text
Primary need = process a job once, ACK, and delete?
    -> Classic or Quorum queue.

Primary need = multiple groups reading, history retention, and replay?
    -> RabbitMQ Stream if retention/disk/SLOs fit.

Need both?
    -> Stream history + work queue for side effects,
       with outbox/confirm/idempotency at the handoff.

Need history longer than broker budget or special compliance?
    -> Event archive/data lake/source-of-truth
       + stream as recent-history transport.

Need high throughput / partition parallelism?
    -> Super Stream with stable key and per-partition checkpoints.
```

## 23. Practice Exercises and Case Studies

### Exercise A — Pick the Right Abstraction

Consider four requirements:

1. Send marketing emails per customer, retry failures, and DLQ broken messages; no need to replay already-sent emails.
2. Three teams—Analytics, Fraud, and Audit—need every `order.created` event from the last 30 days, including newly deployed services.
3. A worker pool renders PDFs, ACKs to remove jobs, and needs priority for urgent jobs.
4. Update a live dashboard while occasionally needing to rebuild the projection from events 7 days ago.

**Task:** select classic queue, quorum queue, stream, super stream, or hybrid for each; state the **must-have property** and what makes the other options worse.

**PASS:** does not pick a stream just for the word "asynchronous"; identifies historical replay and non-destructive consumption as decisive criteria.

### Exercise B — Two Independent Readers on One Stream

In a dedicated lab:

1. Run `setup` and `publish lessonB 3`.
2. Run `read analytics-B 3` and record offsets.
3. Run `read audit-B 3` and record offsets.
4. Run `replay 3`; verify records remain retained.
5. Explain why `audit-B` still sees events after `analytics-B` checkpointed.

**PASS:** both groups read the same stream's events, checkpoints stay independent, and ACKs/checkpoints do not delete messages.

### Exercise C — How `first`, `last`, and `next` Differ

1. Publish 5 events with no reader running.
2. Run `replay 5`.
3. Run `tail 2` **without** publishing more yet; record the result.
4. Publish 2 events from another terminal once `tail` is active.
5. Review `last` docs and explain why `last` can return part of an older **last chunk**.
6. Explain why `next` does not mean "peek the latest existing event."

**PASS:** distinguishes `first` (replay earliest retained), `next` (new appends after subscribe), and `last` (last stored chunk).

### Exercise D — Non-Contiguous Numeric Offsets

Publish a batch, have named readers store offsets, then inspect the offsets appearing in the log. Watch for gaps and explain why you cannot compute `message count = lastOffset - firstOffset + 1` when tracking/metadata entries exist.

**PASS:** recognizes offsets are log positions rather than strictly sequential message ordinals.

### Exercise E — Estimating Retention Capacity

Assume peak rate 2,000 events/s, average payload+headers 2 KiB, 14-day retention, three replicas, and overhead/headroom factor 1.35:

1. Compute logical bytes and rough cluster bytes using the Section 5 formula.
2. Compare against per-node disk capacity and disk alarm headroom.
3. Propose `max-age`, `max-length-bytes`, and segment-size policies.
4. Check whether the size policy could prune history earlier than 14 days.
5. Factor in the read cost of a fourth replay reader scanning 14 days in 6 hours.

**PASS:** formula includes replication/headroom and accounts for read/I/O throughput, not just one copy's raw size.

### Exercise F — Reader Group Slower Than Retention

Analytics checkpointed offset 1000 and stayed down for 10 days; retention is only 7 days. On restart, the stream's earliest retained offset is 9000.

- Can analytics be considered to have processed 1001..8999?
- Why does a stored offset existing not mean the messages still exist?
- Which recovery paths are valid (archive/backfill/source of truth)?
- Which metrics/alerts should be added post-incident?

**PASS:** explicitly declares a **retention gap**, never silently skips, and never calls it a "successful replay" when a window is missing.

### Exercise G — Crash Between Business COMMIT and Storing Offset

A reader takes offset 500, writes order analytics to the DB and COMMITs, then dies before `context.storeOffset()`. On restart, event 500 is redelivered.

Write the SQL inbox schema with `PRIMARY KEY(reader_group, event_id)` and transaction pseudocode. Identify the safe checkpoint placement, handling valid duplicate payloads and collisions (same ID, different content).

**PASS:** exactly one business effect commits; duplicate replay checkpoints cleanly without updating twice.

### Exercise H — Producer Dedup by Name and Publishing ID

Producer A uses `name="order-prod"` and sends IDs 0..99. Producer B accidentally uses the **same name** and sends ID 120; A then sends ID 100.

1. How might A's event ID 100 get filtered by the broker?
2. Why must two live publishers never share a producer name?
3. Explain strictly increasing sequence ownership, `getLastPublishingId()`, and outbox DB coordination.
4. Why does native dedup still not replace consumer idempotency?

**PASS:** enforces single owner per name/stream, monotonic publishing IDs, and separate stable business IDs.

### Exercise I — Super Stream Keyed by `orderId`

With 3 partitions, each order must preserve `created → paid → shipped` order while distinct orders process in parallel.

- Which partition key should you choose?
- When order A goes to partition 1 and order B to partition 2, is global ordering needed?
- What should the per-group/per-partition checkpoint database schema look like?
- If adding a fourth partition, can an order key shift partitions?
- If one partition hits a poison event, how should policies and lag monitoring behave?

**PASS:** stable key, per-partition ordering/offsets, never promises global total order.

### Exercise J — Rebuilding Projection v2 Without Double Charging

Payment events remain in the stream for 30 days. Analytics wants to fix a reporting formula and build `revenue_projection_v2`.

1. Create a new reader group or reset the production checkpoint?
2. Should it write to table v1 or a dedicated v2 table?
3. Should it re-call the payment gateway during replay?
4. How do you verify it caught up to the tail and covered all schema versions?
5. List acceptance criteria before cutover.

**PASS:** isolated side-effect-free rebuild, idempotent projection, verification, and cutover/rollback plan.

### Exercise K — AMQP or Native Stream Protocol?

One Spring Boot app already uses `RabbitTemplate` and wants to stream one event per minute for an audit log. Another app wants millions of messages/s, server-side consumer offsets, and super streams.

Choose the API/protocol, ports, plugin requirements, offset management, and monitoring implications for each app.

**PASS:** AMQP 5672 fits basic stream access; native Stream protocol 5552 fits advanced features and offset tracking.

### Exercise L — Checkpointing and Parallel Processing

A reader receives offsets 5, 6, 7. Work item 7 finishes before 5 and 6; the code immediately checkpoints 7. The process crashes before 5 and 6 COMMIT.

- What happens on resume?
- With batched/parallel workers, how do you persist the "highest contiguous processed offset"?
- Can this be replaced by an idempotent inbox + external checkpoint in the same DB transaction?
- Which per-partition metadata must be tracked?

**PASS:** never skips holes; never uses `MAX(lastOffset)` while lower offsets remain unfinished.

### Exercise M — Security and Retention

A stream carries shipping addresses in event bodies. Audit requires 90 days; users have the right to request deletion under policy.

1. How should read/replay permissions be scoped across Fraud, Audit, and Developers?
2. Should raw addresses stay inside the stream for 90 days?
3. Distinguish segment-based retention deletion from deleting one record by person ID.
4. Propose tokenization/PII minimization and archive deletion policies.
5. When is a separate system-of-record store needed instead of a stream?

**PASS:** never treats `max-age` as selective per-customer erasure.

### Exercise N — Monitoring the Slowest Group

Design a dashboard tracking:

- Earliest retained offset/time, latest tail offset/time.
- Last processed offset/time per `reader_group + partition`.
- Producer confirm latency and `UNKNOWN` outcomes.
- Group lag, retention safety margin, and data-gap incidents.
- Append/read bytes/s, disk/page cache/segment count, replication health.
- Replay jobs and impact on live SLOs.
- Business transaction commit/error/duplicate metrics.

**PASS:** dashboard catches a group whose cursor precedes earliest retained and never marks "caught up" merely because queue `Ready` is low.

### Acceptance Form

```text
Date/time / executor:
RabbitMQ version / Stream Java Client version:
Vhost / stream / protocol port:
Stream type, replica leader/members:
Retention configured / effective:
Segment size:
Producer event IDs / publishing name/ID:
Publisher confirm ACK/NACK/UNKNOWN:
Group analytics name / first / stored offset:
Group audit name / first / stored offset:
Unnamed replay result:
Tail(next) before/after publish:
Numeric offset attach:
Earliest retained offset / latest tail:
Reader lag / retention gap:
Business DB COMMIT + idempotency evidence (if any):
Concurrent consumers / SAC:
Super stream partition key (if any):
Security and PII scope:
Artifacts (screenshots / logs / SQL):
PASS / FAIL / uncertainty / owner:
```

## 24. Self-Check Knowledge Questions

1. What is the single biggest difference between a RabbitMQ stream and a classic queue?
2. What does a work-queue consumer ACK normally trigger?
3. Does reading a record from a stream delete that record?
4. Does a stream retain history forever?
5. Does stream retention delete data per message or per segment?
6. Can `max-age` and `max-length-bytes` be combined?
7. Why doesn't 7-day age retention guarantee 7 full days of history if the size limit is small?
8. Why might retention not delete an individual message the instant it reaches its max age?
9. Does an old consumer checkpoint prevent the broker from deleting segments?
10. What does it signal when the earliest retained offset moves past a group's cursor?
11. Does `first` start at the first message ever published or the earliest one still retained?
12. Is `last` equivalent to `next`?
13. Does `next` read messages appended before subscribing?
14. Are numeric offsets always equal to ordinal message numbers?
15. Why can numeric offsets be non-contiguous?
16. Can timestamp attach deliver records earlier than the requested timestamp?
17. Can stream groups `analytics-v1` and `audit-v1` read the same event?
18. Does the audit reader checkpointing advance the analytics reader?
19. Do two instances sharing a consumer name automatically split load like a Kafka consumer group?
20. When you need one active reader per group, which feature helps?
21. What problem do super streams solve?
22. Within what scope is ordering guaranteed in a super stream?
23. Why is a stable partition key like `orderId` needed?
24. Can increasing partition counts alter key-to-partition mappings?
25. Is there a single global offset across all super-stream partitions?
26. Which port does AMQP 0-9-1 stream access normally use?
27. Which port does the native Stream protocol normally use?
28. Which plugin must be enabled for the native Stream protocol?
29. Do AMQP 0-9-1 stream consumers need `basicQos` and manual ACK?
30. Does AMQP `basicAck` on a stream delete messages from the log?
31. Does AMQP stream access have built-in named server-side offset tracking like the native plugin?
32. How do Spring AMQP `RabbitTemplate` and `RabbitStreamTemplate` differ?
33. Does `RabbitAdmin` always declare streams automatically when an app uses only native components?
34. Does native `Producer.send` block synchronously waiting for a confirm?
35. Does a publisher confirm callback timeout prove the message was not appended?
36. Which two components drive native stream broker dedup?
37. Is a stable business `eventId` the same as a native publishing ID?
38. Why should only one owner/instance use a given producer name?
39. How must publishing IDs increase?
40. What is `getLastPublishingId()` used for?
41. When a named consumer already has a stored offset, does `OffsetSpecification.first()` always take precedence?
42. Why is checkpointing before DB COMMIT dangerous?
43. If DB COMMIT succeeds yet the offset isn't stored, what risk occurs?
44. How should an inbox unique key be scoped when multiple groups process the same event?
45. Can an external DB checkpoint be atomic with a business write?
46. When processing offsets in parallel, should you checkpoint the highest completed offset?
47. May a replay rebuilding a dashboard re-call a payment API?
48. Do streams support DLX/priority like quorum/classic queues?
49. When you need queue retries/DLX as well as history, which pattern fits?
50. Does a replicated stream replace backups/archiving?
51. Why can connections fail even with TCP 5552 open due to advertised host?
52. Why can adding readers raise read I/O and network load even at constant producer rates?
53. Does `Ready=0` prove a stream holds no history?
54. Why can raw offset subtraction mislead on streams with metadata or filtering?
55. What are the three most important criteria for choosing a stream?

**Suggested answers:** (1) Append-only, non-destructive reads, replay. (2) Removes ACKed delivery from the queue. (3) No. (4) No, bounded by retention. (5) Segments. (6) Yes. (7) Byte limits can prune earlier. (8) Segment rollover/granularity. (9) No. (10) Retention gap / data-loss risk for the group. (11) Earliest retained. (12) No, last chunk vs. new only. (13) No. (14) No. (15) Metadata/offset-tracking entries. (16) Yes, chunk boundaries. (17) Yes. (18) No. (19) Not by default. (20) Single Active Consumer. (21) Scale-out via partitions. (22) Per partition. (23) Keeps one entity's events in the same partition. (24) Yes. (25) No, per partition. (26) 5672. (27) 5552. (28) `rabbitmq_stream`. (29) Yes. (30) No, credit/flow. (31) Not native tracking; use external store. (32) AMQP vs. native Stream client/template. (33) No; `StreamAdmin` may be needed. (34) No, async. (35) No, `UNKNOWN`. (36) Producer name + publishing ID. (37) No. (38) Avoid sequence conflicts/false dedup. (39) Strictly monotonically increasing. (40) Resume publishing sequence after restart. (41) No; stored offset can take precedence. (42) Risk skipping uncommitted business work. (43) Replay duplicates. (44) Reader group/handler + event ID. (45) Yes, within the same DB if designed properly. (46) No if lower offsets haven't committed. (47) No; isolate side effects. (48) Not like regular queues. (49) Hybrid history stream + work queue. (50) No. (51) Broker advertises an unreachable node address. (52) Each reader can re-read the same bytes, raising egress/disk load. (53) No. (54) Non-contiguous offsets and filtering. (55) Replay/history need; independent reader count; retention/disk/SLO and semantics trade-off.

## 25. Official References and Further Reading

- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams) — append-only, non-destructive reads, retention segments, AMQP `x-stream-offset`, feature matrix, and super streams.
- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream) — enabling plugin, listener `5552`, TLS, advertised host/port, and topology discovery.
- [RabbitMQ — Stream Core vs Stream Plugin](https://www.rabbitmq.com/docs/stream-core-plugin-comparison) — AMQP interoperability vs. native protocol, offset tracking/publishing dedup/super streams.
- [RabbitMQ — Stream Filtering](https://www.rabbitmq.com/docs/stream-filtering) — filter values, chunk-based filtering, and client-side post-filtering.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits) — retention limits and broker configuration bounds.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues) — queue semantics/ordering choices and work queue vs. stream differences.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — broker confirms, consumer acknowledgements, and unknown outcomes.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — network failures, client recovery, and at-least-once patterns.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking) — AMQP/Stream client/replication ports, firewalls, and TLS.
- [RabbitMQ — Management/Monitoring](https://www.rabbitmq.com/docs/monitoring) — resource monitoring, metrics, and alerts.
- [RabbitMQ — Java Stream Client Documentation](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/) — `Environment`, producer confirms, `ConsumerBuilder`, offsets, manual tracking, native deduplication, super streams.
- [RabbitMQ Tutorial — Java Stream Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java-stream) — Maven/client setup, async producer, non-destructive consumer.
- [RabbitMQ Tutorial — Java Stream Offset Tracking](https://www.rabbitmq.com/tutorials/tutorial-two-java-stream) — `first`/`next`/`offset`, named consumers, and resuming.
- [Spring AMQP — Using RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html) — `RabbitStreamTemplate`, `StreamAdmin`, `StreamListenerContainer`, `QueueBuilder.stream()`.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — transaction management, listener behavior, integration patterns.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — database unique constraints when an event arrives again.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html) — protecting producer business transactions → message publication.

> **Remember:** Choose a **RabbitMQ Stream** when your core requirements are **retaining history for a controlled window, replaying by offset/timestamp, and letting multiple logical reader groups read one log without deleting each other's data**. Choose a **quorum/classic queue** when the core need is task delivery, manual ACK removal, retries/DLX, and work-queue semantics. Streams **do not keep data forever**: retention deletes segments regardless of slow readers; each group must store checkpoints carefully, and database effects must remain idempotent against replay and crashes. When a stream needs to scale out, use super streams with **per-partition ordering**; when you need both history and task execution, use a hybrid with outboxes, confirms, and idempotency at every boundary.
