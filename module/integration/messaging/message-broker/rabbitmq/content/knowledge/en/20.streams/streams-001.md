# How Append-Only Log Streams Differ From Traditional Queues

RabbitMQ is commonly introduced with the **producer → exchange → queue → consumer** model: a message enters a queue, one consumer receives and processes it, and then sends an ACK so the broker can remove that message from the queue. This model is especially well suited for **work items that must be distributed for execution**, such as order processing, dispatching payment commands, retrying tasks, and coordinating workers.

However, there are questions that traditional queues do not answer conveniently: *"Can an event processed this morning be re-read this afternoon to build a new report?"*, *"Can ten independent systems read the entire history without maintaining ten separate queue copies?"*, or *"When a consumer fails for two days, how does it resume from its earlier position in the log?"*. RabbitMQ **Streams** are designed for needs like these.

**A stream is an append-only, durable, and replicated log.** Producers **append** records to the end of the log; each record has an **offset** representing its position in the stream; consumers can read the same records **multiple times**, choose starting points independently, and reading/ACKing **does not delete records**. Data is kept until time- or size-based **retention** removes old segments, or an operator deletes the stream.

This lesson belongs to the **Streams** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, which covers asynchronous messaging with exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, acknowledgements, retries, dead-lettering, quorum queues, flow control, security, and clustering. The direct focus here is the **difference between an append-only log stream and a traditional queue**, not a guide to replacing every queue in your system with a stream.

> **Rule of thumb:** A **traditional queue** answers "who will perform this task?". A **stream** answers "which events have been recorded, and where is each reader group positioned?". A queue typically drains toward **empty** as work finishes; a stream typically retains a **history window** for multiple groups to replay.

## 1. Learning Objectives and Scope

After this lesson, you will be able to:

1. Draw the producer/consumer path for both a **classic or quorum work queue** and a **RabbitMQ stream**.
2. Explain **append-only**, offsets, non-destructive consumption, replay, and retention.
3. Distinguish **delivery tag/consumer ACK** in queues from **offsets/credits and cursors** in streams.
4. Explain why multiple subscribers can read **the same data** without competing for a single work item.
5. Compare **classic queues, quorum queues, and streams** across durability, replay, fan-out, ACK, storage limits, DLX/TTL, and side effects.
6. Declare and read a stream via the **AMQP 0-9-1 Java client**, and use the **native RabbitMQ Stream Java client** over its dedicated protocol.
7. Deliberately choose `first`, `next`, `last`, a specific offset, or a timestamp.
8. Configure retention by **size/time/segment**, and recognize when a lagging consumer loses its replay window.
9. Design offset checkpoints **after business commit**, handle replay/idempotency, and avoid out-of-order processing bugs.
10. Monitor disk, replica health, consumer lag, and publisher confirms, and choose streams or queues for the right goals.

**Version scope:** RabbitMQ Streams appeared in RabbitMQ 3.9; super streams and certain subscriber management mechanisms have version requirements. Current official documentation may add newer protocols, feature flags, and tools. Code samples explicitly indicate when AMQP 0-9-1 is used versus the **native stream protocol**, avoiding the mistake of assuming features like broker-side offset tracking or producer deduplication exist on both connection paths.

## 2. Two Mental Models: Work Queues and Event Logs

### 2.1. Traditional Queues: Every Message Is a Task to Complete

```mermaid
flowchart LR
    P["Producer<br/>CreateOrder command"] --> EX["Exchange"]
    EX --> Q["orders.work queue<br/>M1 M2 M3 M4"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    W1 -->|"ACK M1"| REMOVE["Broker removes M1<br/>after completion"]
    W2 -->|"ACK M2"| REMOVE
```

A queue with two competing consumers W1/W2 typically **distributes** deliveries among workers. Each work message is received by one consumer at a time during normal delivery; if a consumer fails to ACK or its connection dies, the message can be **redelivered**. Once validly ACKed, the message **is no longer a record you can reopen from that queue**.

**Note:** a message in a queue can be redelivered due to retries or failures, so "processed strictly once" is **not** a default guarantee. The defining distinction is that **ACK removes/completes the work item**, unlike storing history that can be re-read by position.

### 2.2. Streams: Write Once, Many Consumers Read Independently

```mermaid
flowchart TB
    P["Order Event Producer"] --> LOG["orders.events.stream<br/>append-only log"]
    LOG --> A["offset 100<br/>OrderCreated"]
    LOG --> B["offset 101<br/>OrderPaid"]
    LOG --> C["offset 102<br/>OrderShipped"]
    A --> BILL["Billing reader<br/>cursor 100"]
    B --> BILL
    A --> AUD["Audit reader<br/>cursor 102"]
    B --> AUD
    C --> AUD
    C --> PROJ["Reporting reader<br/>cursor 100 → replay"]
```

The diagram illustrates **independent reader groups**, not a client's default cursor placement mechanism. Billing may have processed offset 100 and Audit reached 102, while a newly deployed Reporting service wants to replay from the earliest offset still held by retention. **Billing reading/committing does not delete offsets 100–102** and does not mark them "already read" for Audit.

### 2.3. Four Intuitive Differences

| Question | Classic/quorum work queue | Stream |
| --- | --- | --- |
| What happens when one consumer finishes a message? | ACK allows the queue to remove the message | The record remains until retention removes it |
| Can a newly arriving consumer see already-ACKed history? | No, not from that queue alone | Yes, within the retention window and valid offsets |
| How do two workers on the same source behave? | Usually **split work** | Can **read the same data** with separate offsets |
| What if a large backlog lasts for a long time? | Work queues are usually optimized to drain | Streams are optimized to retain logs and read large backlogs |

**The two models are not mutually exclusive:** a service can **emit events into a stream** for history and fan-out while also **sending commands into a quorum queue** for workers needing finite task execution, DLQ/retry, and work-style ACK semantics.

## 3. Append-Only Log: Append Only at the End, Never Mutate Individual Records

A stream receives a sequence of events:

```text
RabbitMQ stream: orders.audit

               append
                 ↓
offset:    250       251        252         253         254
record:    CREATED   PAID       PACKED      SHIPPED     REFUNDED
           └───────────────────────────────────────────────┘
                    history still within retention
```

- Producers **append** new records; the broker assigns an **offset** representing the record's position in the stream.
- An offset is a position within **one stream or stream partition**, not a global ID across all streams in the cluster.
- Old records are never updated "in place" when a consumer finishes processing them. If business state changes, the producer writes a **new event**.
- A stream holds **event history** bounded by retention, not a database table supporting `UPDATE WHERE eventId=...`.
- Records can be redelivered multiple times due to replay or consumer recovery, so side effects must be **idempotent**.

### 3.1. An Offset Is Not an Event ID

| Field | Example | Scope / Meaning |
| --- | --- | --- |
| Stream offset | `252` | Position of a record inside a **stream** |
| `eventId` | `evt-paid-42` | Domain event identifier for deduplication/replay |
| Business operation ID | `paymentRequestId=pay-7` | Single action that must not be duplicated |
| AMQP consumer delivery tag | `17` | Delivery acknowledgement on a **channel** |
| Publisher confirmation sequence | `1042` | Publish sequence number on a **publishing channel** |
| Native stream producer publishing ID | `90015` | Publishing sequence of a **named producer** when using stream-protocol deduplication |
| Consumer group / subscription name | `reporting-v2` | Scope of reading progress/checkpoints |

**Do not interchange them:** `deliveryTag` is not an offset; `eventId` is not an offset; a native producer `publishing ID` is not a record position. An event may sit at offset 252 in stream A and offset 900 in stream B, or appear twice due to publisher retries.

### 3.2. An Event Log Alone Is Not Proper Event Sourcing

A stream provides **storage and replay**, yet event sourcing also requires: domain event schemas, versioning/ordering, snapshots, transaction boundaries, retention/backups matching rebuild timeframes, idempotency, historical migrations, and business invariants. If retention deletes early records, you can no longer rebuild complete state solely from that stream. **Stream does not mean a permanent event store.**

## 4. Destructive Consumption vs. Non-Destructive Consumption

### 4.1. Queues Have a Message Lifecycle Driven by Consumer ACKs

```text
Publish M1 → QUEUE READY
Deliver M1 → UNACKNOWLEDGED
Consumer COMMIT & basicAck(M1)
Broker completes/deletes M1 from queue
```

If the consumer dies while M1 is unacknowledged, the broker can usually redeliver it. In a queue, messages can also be affected by TTL, max-length, dead-lettering, delivery-limit, or delete/purge.

### 4.2. Streams Do Not Delete Records on ACK

```text
Append event E1(offset=100) → stream log
Reader Billing reads 100    → log still keeps 100
Reader Billing acknowledges/commits progress
Reader Audit reads 100      → log still keeps 100
Reader Rebuild reads 100    → log still keeps 100
Retention removes old segment later → 100 may no longer exist
```

**With an AMQP 0-9-1 consumer on a stream**, you still need `basicQos`/`basicAck` to throttle delivery and satisfy the stream consumption contract: acknowledgements act as **credit/flow-control**, not commands to delete log records. **With a native stream client**, reading progress is usually managed via **offset tracking/checkpoints** (broker-side or an application store), without using AMQP delivery tags to delete events.

### 4.3. ACK and Offset Checkpointing Are Two Different Decisions

Suppose a handler reads offset 500 and writes an invoice:

```text
Read offset 500
  ↓
DB transaction apply invoice
  ↓
COMMIT
  ↓
Persist checkpoint 500 (or committed-next = 501 per contract)
```

If the process dies **after DB commit and before checkpointing**, on restart it may re-read 500 → duplicate delivery **handled by idempotency**. If it checkpoints before DB commit and then dies, the reader may **skip** 500 even though the invoice was never created. Therefore, **checkpoint only after business commit**, or write the business effect and checkpoint in **the same database transaction** when the offset store lives in the same database.

## 5. Comparison Table: Classic Queue, Quorum Queue, and RabbitMQ Stream

| Attribute | Classic queue | Quorum queue | Stream |
| --- | --- | --- | --- |
| Common use cases | Work items, RPC, routing | Work items needing replication/HA | Event logs, replay, large fan-out, backlog |
| Storage model | Queue; message leaves after completion | Replicated queue; message leaves after completion | Immutable **append-only log** |
| Does consuming remove the record from the source? | ACK can delete it | ACK can delete it | **No**; retention decides |
| Can a new consumer read already-processed history? | No | No | **Yes**, within the retention window |
| Multiple consumers on the same queue | Competing consumers split deliveries | Competing consumers split deliveries (with SAC if configured) | Each subscription can have its own offset; native streams support reader-group mechanisms |
| Durable storage | Depends on queue/flags/persistence | Always durable, replicated | Always durable, replicated |
| Cross-node replication | Does not auto-replicate like quorum | Raft/quorum | Stream replication / quorum leader & followers |
| History replay | Must keep elsewhere / re-publish | Must keep elsewhere / re-publish | Select offset/time within retained log |
| Per-message TTL | Yes | Yes, per queue semantics | **No** queue-style TTL; uses retention |
| Dead-letter exchange | Yes | Yes | **No** on streams |
| Message priority | Yes with classic priority queues | Not via classic priority mechanism | No |
| Delivery-limit / poison-message | Depends on queue type/policy | Has quorum safeguards | No queue-style poison DLQ |
| What consumer ACK means | Delivery completed; queue may delete | Delivery completed; queue may delete | Credit/progress; does not delete record |
| Adding independent readers | Usually create separate queue/subscription | Usually create separate queue/subscription | Can attach many readers to the same stream |
| Multi-million record backlog | Possible, though designed to drain | Possible with trade-offs | Designed for large retained backlogs |
| Segment-based age/byte retention | Not stream segment retention | Not stream segment retention | **Yes**, `max-age` / `max-length-bytes` |
| Native stream producer deduplication | No | No | Yes **when using stream protocol, named producer, and publishing ID** |
| Fit for tasks needing per-item retry/DLQ | Good | Good | Application must design a side channel / retry state |

**Note:** this table summarizes RabbitMQ's core semantics, not an exhaustive matrix of every version or plugin. Streams can be accessed over AMQP 0-9-1 and other protocols; certain specialized features are **only available with the native RabbitMQ Stream protocol**.

## 6. Fan-Out: Multiple Consumers Reading One Log

For example, event `OrderPaid(evt-42)` is needed by Billing, Audit, Analytics, Fraud Detection, and Marketing.

### 6.1. Fan-Out Using Traditional Queues

```mermaid
flowchart LR
    P["Order Service"] --> EX["orders.events exchange"]
    EX --> Q1["billing.queue"]
    EX --> Q2["audit.queue"]
    EX --> Q3["analytics.queue"]
    EX --> Q4["fraud.queue"]
    Q1 --> B["Billing"]
    Q2 --> A["Audit"]
    Q3 --> D["Analytics"]
    Q4 --> F["Fraud"]
```

Each queue holds a **logical copy of the event** with its own backlog, retention, and lifecycle. This is a completely valid architecture, especially when groups need independent **retries, DLQs, max-length**, and work semantics. However, with dozens or hundreds of subscribers and large retained history, the cost of maintaining many queues and replicas can grow.

### 6.2. Fan-Out Using One Stream

```mermaid
flowchart TB
    P["Order Service"] --> LOG["orders.events.stream<br/>persist + replicate once"]
    LOG --> B["Billing reader<br/>offset 150"]
    LOG --> A["Audit reader<br/>offset 300"]
    LOG --> D["Analytics reader<br/>offset 220"]
    LOG --> F["Fraud reader<br/>offset 290"]
    LOG --> R["New reader v2<br/>replay from offset 100"]
```

Readers share the **same log**; a slow Billing reader does not force Audit to wait, as long as Billing's backlog stays within retention. The same event can be **read and processed independently** by each group. Therefore, uniqueness markers must be scoped by `(consumerGroup, eventId)` or `(projectionName, stream, offset)` appropriately—never use a global `processed(eventId)` that causes Analytics to block Billing.

### 6.3. One Stream Does Not Mean All Read Patterns Are Free

Every consumer still consumes network bandwidth, disk reads, CPU, memory/page cache, and offset tracking. If a thousand readers replay months of history simultaneously, disk and network can saturate. Streams reduce the need to duplicate storage for each fan-out queue; they **do not make reads free**.

### 6.4. When Using Multiple Queues Is Still Better

If groups process **independent commands** and each command needs **delayed retries, DLQ/quarantine, priority, or work-stealing**, creating quorum or classic queues per group can be **simpler and semantically cleaner**. Streams lack queue-style DLX/TTL/priority; achieving similar behavior requires application logic or offloading work into a secondary queue.

## 7. Offset: A Consumer's Reading Address in the Log

Suppose a stream currently retains offsets 1,000–1,099. Consumer `audit-v1` is processing offset 1,099, `billing-v1` is at 1,050, and a newly started consumer `report-v2` wants to replay from 1,000.

```text
offsets currently retained:
  1000 ─ 1001 ─ 1002 ─ ... ─ 1050 ─ ... ─ 1099
   ▲                           ▲             ▲
   |                           |             |
report-v2                   billing-v1     audit-v1

Each consumer maintains its own read position/checkpoint.
```

An offset is a **position within a specific stream**. You cannot deduce `eventId`, `orderId`, consumer delivery tag, or processing status from it. In a super stream with multiple partitions, each partition has its own log and offsets; **there is no single absolute offset representing all partitions**.

### 7.1. Choosing Where to Start Reading (AMQP 0-9-1)

RabbitMQ uses the consumer argument `x-stream-offset`. Main values:

| Value | Meaning | Watch Out For |
| --- | --- | --- |
| `"first"` | Read from the first record **still retained** in the stream | Cannot recover records already deleted by retention |
| `"next"` | Read from records appended **after the consumer attaches** | Does **not** read historical backlog |
| Argument omitted | Defaults to `"next"` behavior | Easy to mistakenly expect a new subscriber to see existing data |
| `"last"` | Start from the **last written chunk**, which may contain multiple records | **Not equivalent** to "strictly the single last record" |
| Numeric offset, e.g., `5000` | Attach at a specific offset | If outside the retained range, RabbitMQ clamps to the available start/end |
| `Date` timestamp | Locate position by **broker arrival time** | AMQP 0-9-1 uses second precision; chunk boundaries may deliver earlier records |
| Relative interval, e.g., `"1h"` | Attach from a recent relative time window | Depends on clock/broker arrival and retention window |

**Most common mistake:** `last` means the **last chunk**, not the last single record; `next` means **only new records**, not "read the next record after my old checkpoint" unless the application manages its resume position itself.

### 7.2. Choosing an Offset Does Not Create Completion State for a Consumer

Consider two runs:

```text
Run 1:
  subscriber.offset(first) → processes 0..900, stores no checkpoint

Run 2:
  subscriber.offset(first) → processes 0..900 again...
```

To resume from where processing left off, you must **store a checkpoint** in durable storage, or enable **broker-provided offset tracking** via the native Stream client with a stable consumer name. Simply passing `first` and restarting the process **does not automatically remember** the prior run's position.

### 7.3. Offsets Are Assigned on Append, Not on Read

If B has appended up to offset 900 while A is reading offset 500, **reading or ACKing does not turn offset 500 into 901**. In traditional queues, delivery tags increment per channel/delivery and do not represent a fixed position in a log. This is why streams are suited for **replay** and **rebuilding projections**.

## 8. Retention: A Stream Does Not Keep History Forever

Unbounded append-only logs would fill up disks. RabbitMQ Streams support retention by:

- **Time** `max-age`: for example `7D` (7 days), `24h`, `30m`.
- **Size** `max-length-bytes`: for example `5_000_000_000` bytes.
- Both can be combined using queue arguments at declaration time or policies. **Policies take precedence over declaration arguments** for the retention properties they govern.

In AMQP 0-9-1, the relevant queue arguments include:

```text
x-queue-type = stream
x-max-age = 7D
x-max-length-bytes = 5000000000
x-stream-max-segment-size-bytes = 100000000
```

### 8.1. Deletion Happens per Segment, Not Necessarily per Individual Record

A stream stores its log in **segments/chunks** for efficient I/O. Retention removes **old segments** by age or size, rather than walking individual events after `basicAck` to delete them:

```text
Segment A          Segment B          Segment C
offset 0..999      1000..1999         2000..2499
[oldest]           [middle]           [newest]

Retention size/age reached → may delete A per segment policy.
Offsets 0..999 are no longer replayable.
```

Because cleanup is segment-based, actual retained bytes and record age may **not match configured thresholds down to the exact byte or second**. RabbitMQ keeps at least one segment while it contains data under stream semantics. Never assume that at exactly 7×24 hours every older record vanishes **immediately to the second**.

### 8.2. Retention Does Not Wait for Slow Consumers

A dangerous scenario:

```text
09:00   Billing consumer checkpoints offset=1000.
09:10   Billing stops due to an error.
Day 7   Stream retention cleans up segments containing offsets 1001..7000.
Day 8   Billing restarts and tries to read 1001.
        But earliest available offset is now 7001.
```

**You cannot ask RabbitMQ to return a record already deleted by retention.** A slow reader does not automatically "lock" retention to keep data for itself. The application must detect the **retention gap** and choose a business resolution: replay from another event archive, snapshot/batch repair, or fail explicitly for manual reconciliation. Never silently jump to the earliest offset and pretend everything was processed.

### 8.3. Replay Windows Must Align With SLOs

Suppose a reporting consumer must tolerate **72 hours** of downtime plus **24 hours** to catch up while producers continuously append heavy volume:

- Age-based retention should exceed **downtime + catch-up + safety margin**.
- **Byte-based** retention must cover `throughput × message size × window`, accounting for **replication/disk overhead** and peak burst rates.
- If you set both `max-age=7D` and `max-length-bytes=1GiB`, heavy traffic can **hit the size limit long before 7 days**.
- When a stream carries data needed for years, do not treat broker retention as a backup archive: use object storage, a data lake, historical databases, or dedicated backup/DR.

### 8.4. Rough Capacity Estimation Example

If \(r\) is messages/second, \(s\) is average encoded bytes/message, and \(T\) is seconds of history retained:

\[
\mathrm{logicalBytes} \approx r \times s \times T
\]

Illustrative example with \(r=200\), \(s=1\,000\) bytes, \(T=86\,400\) (1 day):

\[
200 \times 1\,000 \times 86\,400 = 17.28\,\mathrm{GB}
\]

This figure is a **logical payload estimate**, excluding metadata/chunks/indexes/storage format, replicas, WAL, free space, segment overhead, or bursts. A 3-replica stream can require roughly several times the logical capacity, depending on compression/batching, filesystem, and replication architecture. Always benchmark and configure real disk-watermark alarms.

### 8.5. Do Not Use Message TTL as a Stand-In for Retention

RabbitMQ Streams do not support **per-message TTL, DLX, or priority queues** like classic/quorum queues. `x-max-age` is **stream retention** for pruning old data—it is **not** a delay queue and does not route expired messages to a DLQ for per-job retries.

## 9. Replication and Safety: Streams Differ From Both Classic and Quorum Queues

A RabbitMQ Stream is a **replicated data structure**: it has a leader (primary writer) and followers. A multi-replica stream can operate as long as a **quorum/majority** of members remain functional under the supported fault model.

```mermaid
flowchart TB
    P["Event Producer"] --> L["Stream leader<br/>node A, append log"]
    L --> R1["Stream replica<br/>node B"]
    L --> R2["Stream replica<br/>node C"]
    R1 --> L
    R2 --> L
    L -->|"Confirm after quorum replicate"| P
    L --> C["Readers"]
    R1 --> C
```

This diagram is conceptual: native clients can read from replicas; traffic placement and leader discovery depend on broker, client, and network. **Replica count is not consumer count.**

### 9.1. Majority Arithmetic

| Stream members | Majority needed | Member failures tolerated while remaining members stay connected |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

With **3 replicas across 3 nodes**, losing one member still leaves a 2/3 majority if the remaining two can communicate. When only one member remains, normal commits/publishes cannot safely continue. **Declaring a stream on a single-node broker provides zero node-loss HA** even though the stream remains a persistent log.

### 9.2. A Critical Difference Regarding `fsync`

According to current RabbitMQ Streams documentation:

- **Stream publisher confirm**: emitted by the broker once data is **replicated to a quorum of replicas**; streams persist to disk yet **do not force an `fsync` to physical media on every member per confirm**, relying instead on the OS page cache and background disk writes.
- **Quorum queue publisher confirm**: requires a quorum of members to have **written and flushed (`fsync`) to disk** before confirming, per quorum queue guarantees.

Therefore, **never equate a stream publisher confirm with a quorum queue publisher confirm regarding disk flush guarantees**. Streams prioritize log throughput and fan-out with a distinct storage and durability trade-off; quorum queues usually fit **critical work items requiring stronger `fsync` guarantees**. Behavior under simultaneous multi-node power/storage crashes or failures outside the fault model can differ.

### 9.3. Having a Leader Does Not Mean All Replicas Are Caught Up

Stream publisher confirms **do not necessarily** wait for every replica. A follower can lag while the broker still confirms once a majority agrees. When a leader fails, a follower is elected by consensus rules; **unconfirmed** records may be lost, and consumers must handle disconnects, re-attaches, and replays.

### 9.4. Adding a Cluster Node Does Not Automatically Add a Stream Replica

Replica counts and placement are managed explicitly. Admin operations like `rabbitmq-streams add_replica/delete_replica/stream_status` and `x-initial-cluster-size` have version conditions; never add a cluster node and assume all existing streams are immediately protected by a new replica. Changing membership risks losing quorum if done carelessly—follow runbooks and test in a lab first.

## 10. RabbitMQ Streams Have Two Access Paths

A stream can be used by **AMQP 0-9-1** clients as a queue declared with type `stream`, or via the dedicated **RabbitMQ Stream protocol** using specialized client libraries.

| Feature | AMQP 0-9-1 (RabbitMQ core) | Native Stream protocol (plugin) |
| --- | --- | --- |
| Typical ports | TCP 5672, TLS 5671 | TCP 5552, TLS 5551 when configured |
| Java client | `com.rabbitmq:amqp-client` | `com.rabbitmq:stream-client` |
| Creating a stream | `queueDeclare` with `x-queue-type=stream` | `Environment.streamCreator()` |
| Reading from a position | `x-stream-offset` consumer argument | `OffsetSpecification` |
| Consumer flow control | QoS prefetch and **ACK credit**, does not delete record | Native consumer API/credit and offset tracking |
| Storing consumer offset on broker | **No** native tracking feature; use an external store | **Yes**, via named consumer and tracking strategy |
| Publish dedup by producer name + publishing ID | No built-in support via AMQP 0-9-1 | **Yes**, requires named producer and publishing IDs |
| Super streams / partitioned streams | Raw topology only, no full native client abstraction | Native super stream support |
| Single active consumer groups for streams | Not a full native feature | Supported on compatible versions |
| Specialized performance | Uses traditional AMQP framing | Optimized for throughput, batching, and log reads |
| Legacy code compatibility | Easy to try from Spring AMQP / RabbitMQ client | Adds library, protocol, and listener operations |

**Important:** a stream **does not require enabling the stream plugin to be declared** over AMQP 0-9-1 on a broker supporting the stream queue type. However, to connect over the **native Stream protocol** and use broker offset tracking, producer deduplication, and super streams as full client features, you must enable/configure `rabbitmq_stream` and its listeners.

### 10.1. A Stream Can Still Bind to an Exchange

In AMQP 0-9-1, a stream is still declared and bound like a queue:

```text
Order Publisher → orders.events exchange
                └── routing "order.*" → orders.events.stream
```

Exchanges and bindings decide **what enters the stream**. Choosing an offset decides **where a consumer starts reading**, which is a separate concern. If the routing key is wrong, the stream never receives the record; replay cannot recreate a message **that was never routed into it**.

### 10.2. Interoperability Has Format Limits

Streams store records in an AMQP 1.0–compatible message format; AMQP 0-9-1 clients have messages converted by the broker when needed. Certain features such as native sub-entry batch compression or specialized metadata **do not map identically** across clients and protocols. Write schema and interop tests rather than assuming every header, annotation, and compression option behaves identically.

## 11. Declaring a RabbitMQ Stream via Java AMQP 0-9-1

Minimal example for a RabbitMQ broker supporting the stream queue type. Environment: development/test broker, dedicated vhost, `com.rabbitmq.client` (AMQP 0-9-1).

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public final class DeclareOrderEventStream {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/streams-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.TOPIC, true);

            channel.queueDeclare(
                    "orders.events.stream",
                    true,  // durable
                    false, // non-exclusive
                    false, // non-autoDelete
                    Map.of(
                            "x-queue-type", "stream",
                            "x-max-age", "7D",
                            "x-max-length-bytes", 5_000_000_000L));

            channel.queueBind(
                    "orders.events.stream", "orders.events", "order.#");

            System.out.println("Stream declared and bound");
        }
    }
}
```

**Notes before running:**

- `/streams-lab` must already exist and the user must have appropriate permissions; this code does not create the vhost.
- An **already-existing** queue of type `classic`/`quorum` will not convert to a stream on redeclare; changing type/arguments can fail with `PRECONDITION_FAILED (406)` and close the channel.
- Retention should be reviewed against traffic, disk, and business replay SLAs; `7D`/`5GB` are **lab numbers only**.
- On a single-node broker, a stream has no node-failure HA; use a multi-node cluster to test replication.
- If administrators use policies to override `max-age`/`max-length-bytes`, verify the effective settings applied.
- Production environments should separate topology owners (`configure`) from publishers (`write`) instead of letting every microservice redeclare topology unchecked.

### 11.1. You Cannot Convert a Queue With One Line of Config

A work queue `orders.work` holding 10,000 unacked/ready messages **cannot become a stream retaining already-ACKed history** simply by changing `x-queue-type`. That is a **change in data model and consumer contract**. You need a new stream, stable event schemas, a cutover/replay strategy, and offset-correctness tests.

## 12. Reading a Stream via Java AMQP 0-9-1: `x-stream-offset` and Manual ACK

A standard AMQP 0-9-1 client can subscribe to a stream using `basicConsume`, provided it configures **per-consumer prefetch** and manual acknowledgements. Unlike traditional queues, `basicAck` grants flow credit to keep delivering **without deleting records from the stream log**.

### 12.1. Example: Running a Consumer From the Start of Retention

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class ReadStreamWithAmqp091 {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/streams-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Per-consumer QoS prefetch is mandatory, NOT global QoS.
            channel.basicQos(50);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long deliveryTag =
                        delivery.getEnvelope().getDeliveryTag();
                String body = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);

                // Lab only logs to console. Production must:
                // validate event, commit business effect + checkpoint
                // in a durable store, then ACK to grant credit.
                System.out.println("Read event: " + body);
                channel.basicAck(deliveryTag, false);
            };

            String consumerTag = channel.basicConsume(
                    "orders.events.stream",
                    false, // manual ACK, NOT autoAck
                    Map.of("x-stream-offset", "first"),
                    onDelivery,
                    cancelled -> System.err.println(
                            "Consumer cancelled: " + cancelled));

            System.out.println("Consumer tag: " + consumerTag);
            Thread.sleep(10_000); // keep demo alive for 10 seconds only
        }
    }
}
```

These classes belong to `com.rabbitmq.client` (AMQP 0-9-1), **not** native `com.rabbitmq.stream`. You can substitute `"next"`, `"last"`, a numeric offset, or a timestamp for `"first"` per documentation.

**Production warnings:**

- `Thread.sleep()` is only for demo purposes; use Spring/application framework lifecycles and graceful shutdown in real apps.
- If business processing can throw exceptions, never ACK inside a `finally` block. Maintain durable retry state / DLQ outside the stream, because streams **do not support queue-style DLX**.
- `basicQos(50, true)` with **global QoS** cannot be used to consume a stream; the broker can return a channel error.
- `basicAck(deliveryTag,false)` is **not** `commit offset=deliveryTag`. `deliveryTag` is an AMQP channel-scoped tag, not a log offset.
- Do not share a single channel concurrently to ACK from uncoordinated threads; old delivery tags become **invalid** after channel recovery.
- Because the log is not deleted, starting a second consumer with `"first"` still sees events the first consumer already ACKed (unless pruned by retention).

### 12.2. Reading From a Numeric Offset or Timestamp

```java
// Specifically from offset 5000 (if still within retention).
Map<String, Object> fromOffset = Map.of(
        "x-stream-offset", 5000L);

// Roughly one hour ago by broker arrival time.
Map<String, Object> fromTime = Map.of(
        "x-stream-offset",
        new java.util.Date(System.currentTimeMillis() - 3_600_000L));
```

Note on timestamps: AMQP 0-9-1 supports timestamps with second precision, and RabbitMQ streams read in **chunks**, so a reader may receive some records arriving **earlier** than the requested timestamp. If strict business boundaries are required, the consumer must filter by `event.occurredAt`/domain timestamp **and account for the difference between event time and broker arrival time**.

### 12.3. Spring AMQP Can Use an AMQP-Style Stream Consumer

In a Spring AMQP application, a `@RabbitListener`/listener container using **AMQP 0-9-1** can read a `stream`-type queue with proper prefetch and consumer arguments. However, a standard AMQP listener configuration **does not automatically provide native broker-side offset tracking** merely because the queue is a stream; to resume across restarts, you need an **external checkpoint store** or the native Stream integration/client.

Because configuration properties/APIs for consumer arguments vary across Spring AMQP versions, the examples focus on the **well-defined AMQP Java API overloads** above. When using Spring, do not confuse **Spring AUTO ack** (container ACKs when the listener returns normally) with **AMQP `autoAck=true`**, and never mistake container ACKs for durable native stream checkpoints.

## 13. Native RabbitMQ Stream Java Client: Producer and Consumer

The native stream client uses the **RabbitMQ Stream protocol** typically on port **5552**, requiring the broker to enable the `rabbitmq_stream` plugin and expose proper networking/advertised hosts. It does not use `com.rabbitmq.client.Channel` or `channel.confirmSelect()`; instead it uses `com.rabbitmq.stream.Environment`, `Producer`, `Consumer`, `OffsetSpecification`, and client callbacks.

### 13.1. Development Setup

1. RabbitMQ broker with stream queue type support and the `rabbitmq_stream` plugin enabled.
2. Stream TCP/TLS listener reachable from the app, and **advertised host/port** returned by the broker also reachable.
3. User with configure/write/read permissions on the target vhost; never use guest credentials in production.
4. Choose Maven dependency `com.rabbitmq:stream-client` at a **version compatible** with your RabbitMQ/Spring stack. The example docs reference 0.16.0; do not assume that is the latest or a mandatory version.
5. In a lab, you can use a local development broker; testing replication requires a multi-node cluster.

### 13.2. Native Producer With Confirmation Callback

```java
import com.rabbitmq.stream.ByteCapacity;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class NativeStreamPublishExample {
    public static void main(String[] args) throws Exception {
        String stream = "orders.events.native";

        try (Environment env = Environment.builder().build()) {
            env.streamCreator()
                    .stream(stream)
                    .maxLengthBytes(ByteCapacity.GB(1))
                    .create();

            try (Producer producer = env.producerBuilder()
                    .stream(stream)
                    .build()) {

                CountDownLatch confirmed = new CountDownLatch(1);
                byte[] payload = """
                    {"eventId":"evt-42","type":"OrderCreated"}
                    """.getBytes(StandardCharsets.UTF_8);

                producer.send(
                        producer.messageBuilder()
                                .addData(payload)
                                .build(),
                        context -> {
                            if (context.isConfirmed()) {
                                System.out.println(
                                        "Broker confirmed append");
                            } else {
                                System.err.println(
                                        "Publish not confirmed");
                            }
                            confirmed.countDown();
                        });

                if (!confirmed.await(10, TimeUnit.SECONDS)) {
                    // UNKNOWN: append may have succeeded but reply was lost.
                    throw new IllegalStateException(
                            "Stream publish outcome unknown");
                }
            }
        }
    }
}
```

This is a **single-message** example using local `Environment` defaults for learning; production requires `host`, `port`, `username/password`, TLS, topology discovery, bounded in-flight limits, timeouts/backoff, and event identities from a **transactional outbox**. An unconfirmed callback must be persisted/investigated rather than merely printed to the console.

### 13.3. Native Consumer Reading From the Start of the Log

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class NativeStreamReadExample {
    public static void main(String[] args) throws Exception {
        CountDownLatch seenThree = new CountDownLatch(3);

        try (Environment env = Environment.builder().build();
             Consumer consumer = env.consumerBuilder()
                     .stream("orders.events.native")
                     .offset(OffsetSpecification.first())
                     .messageHandler((context, message) -> {
                         System.out.printf(
                                 "offset=%d body=%s%n",
                                 context.offset(),
                                 new String(message.getBodyAsBinary(),
                                         StandardCharsets.UTF_8));
                         seenThree.countDown();
                     })
                     .build()) {
            seenThree.await(15, TimeUnit.SECONDS);
        }
    }
}
```

If the stream currently holds only **one** record, `seenThree` will not reach 0 and the program will exit after the await timeout; that is normal demo behavior. A production subscriber should not exit after 15 seconds, but instead manage lifecycle, offset storage, and owned exception handling. The builder APIs reflect the structure in the official Java Stream client guide.

### 13.4. Re-reading From the Start Does Not Delete Data

Run `NativeStreamReadExample` twice while the stream has not been pruned by retention: both runs can print **the exact same offsets and payloads**. This is the **replay feature**, not abnormal duplicate broker delivery. If the handler performs side effects, replay still requires idempotency.

## 14. Offset Tracking: Remembering How Far You Have Processed

Choosing `OffsetSpecification.first()` sets the **attach point**; it does not create state saying "consumer X has completed offset 1000". The native RabbitMQ Stream Java client supports **named consumers** and broker-provided offset tracking; AMQP 0-9-1 core generally requires storing progress externally.

### 14.1. Manual Tracking With the Native Client

API example:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.util.concurrent.atomic.AtomicLong;

try (Environment env = Environment.builder().build()) {
    AtomicLong processed = new AtomicLong();

    try (Consumer consumer = env.consumerBuilder()
            .stream("orders.events.native")
            .name("reporting-service-v1")
            .offset(OffsetSpecification.first())
            .manualTrackingStrategy().builder()
            .messageHandler((ctx, message) -> {
                // 1. Validate event
                // 2. Commit result to durable store
                applyProjectionIdempotently(message);

                // Demo stores offset only every 100 processed messages.
                if (processed.incrementAndGet() % 100 == 0) {
                    ctx.storeOffset();
                }
            })
            .build()) {
        // Keep process alive under application lifecycle.
        runUntilShutdown();
    }
}
```

`applyProjectionIdempotently` and `runUntilShutdown` are **hypothetical application methods** that you must implement yourself; the snippet focuses on illustrating the tracking API, not a copy-paste complete program. Assigning `.name(...)` lets the broker know the **offset tracking scope**. **Names must remain stable across restarts**, never randomized on every pod startup.

In production, do not simply call `ctx.storeOffset()` every **100 callback invocations**; you also need to:

- Checkpoint only after the **business transaction for those records has committed**.
- When processing **in parallel**, checkpoint only the **highest contiguous completed offset**, never skipping over gaps.
- Consider storing offsets on graceful shutdown while still tolerating duplicates/replays after a crash.
- Tune checkpoint frequency to balance **offset-tracking writes** against **events replayed on restart**.
- When changing consumer name or version, explicitly decide whether to **resume the old position** or **rebuild from scratch**.

### 14.2. Restarting From a Stored Offset

Native tracking can resume from a stored position based on consumer name, tracking strategy, and client version. The official Java guide demonstrates fetching the saved offset and building an appropriate `OffsetSpecification` rather than always passing `first()`.

**Off-by-one caution:** when an API says "last processed offset 1000", the application must know whether restart will **re-read 1000** or **start at 1001** under that client's semantics. Never mix "last committed" and "next to consume" conventions; test with a sequence 0..9 to catch missed or duplicated records.

### 14.3. Storing Checkpoints Outside the Broker

If your business projection and checkpoint share PostgreSQL:

```sql
CREATE TABLE projection_offsets (
    projection_name VARCHAR(100) NOT NULL,
    stream_name     VARCHAR(160) NOT NULL,
    last_offset     BIGINT NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (projection_name, stream_name)
);

CREATE TABLE processed_events (
    projection_name VARCHAR(100) NOT NULL,
    event_id        VARCHAR(160) NOT NULL,
    processed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (projection_name, event_id)
);
```

A flow can run:

```sql
BEGIN;
-- Validate eventId/schema/version.
-- Unique marker to guard against replaying the same event.
-- Update reporting projection per domain invariants.
-- Advance last_offset only after all preceding offsets have committed.
COMMIT;
```

When **checkpoint and projection update inside the same DB transaction**, a crash after commit and before updating a broker/native offset store can still replay, yet **causes no duplicate business effect**. When storing checkpoints broker-side separately from DB transactions, you must treat a crash between the two operations as a **possible replay window**.

### 14.4. Common Checkpointing Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checkpoint before DB commit | Crash drops the business event | Checkpoint after commit or in the same DB transaction |
| Parallel offset 103 finishes while 101/102 are pending; checkpoint 103 | Restart skips 101/102 | Use a **contiguous** high-water mark and gap buffer |
| Consumer name changes on every deployment | Broker cannot find prior stored offset | Stable name and migration policy |
| Restart always uses `first()` | Replays entire retained log | Resume from stored offset when continuing work |
| Restart always uses `next()` | Drops all backlog accumulated during outage | Resume from stored offset, never guess |
| Checkpointing too rarely | Restarts must replay excessive history | Adaptive periodic checkpoints + idempotent processing |
| Retention deletes the offset needed for resume | Catch-up impossible from stream | Monitor gaps and maintain archive/recovery plan |

## 15. Publishing Deduplication in the Native Stream Protocol

RabbitMQ Streams can perform **broker-side duplicate publish filtering** when using the **native Stream protocol**, a **named producer**, and **monotonically increasing publishing IDs**. This feature is **not enabled by default** in official client libraries and **does not work solely by setting AMQP `messageId`**.

### 15.1. The Broker Tracks `(stream, producerName, publishingId)`

```text
Named producer: orders-outbox-relay-1
Stream:         orders.events.native

publish ID 100 -> written
publish ID 101 -> written
publish ID 102 -> written
replay 101     -> broker sees <= highest ID 102, filters it
publish ID 103 -> written
```

The broker tracks the **highest publishing ID** per named producer. If an incoming ID is less than or equal to this watermark, the broker can **filter it while still sending a confirmation**. Keeping **strictly increasing ID order** is therefore a correctness requirement, not just an optimization.

### 15.2. A Severe Mistake

```text
Named producer P:
  publish id=1  → confirmed
  publish id=2  → confirmed
  publish id=10 → confirmed
  publish id=4  → broker filters because 4 <= 10
```

**Message 4 may never have been written before**, yet gets filtered if the producer jumped to ID 10 and then sent 4. Never use random publishing IDs or let multiple uncoordinated instances share the same producer name concurrently. A named producer must have a **single owner for its ID sequence**, or each pipeline/partition must use its own producer name and sequence.

### 15.3. Broker Deduplication Does Not Replace Business Idempotency

Even when the broker drops duplicates for the same producer name and publishing ID:

- Two differently named producers can emit the **same business event**.
- Another producer may mint a new `eventId` for the same payment request.
- A consumer can **replay an older offset** and trigger the side effect a second time.
- Broker dedup does not enforce domain invariants such as "each invoice is issued only once."

Therefore, **consumer inbox / unique business operation keys** remain necessary for critical side effects. Native producer deduplication reduces duplicate *appends*, not guarantee exactly-once business execution.

### 15.4. When Should You Avoid Enabling Broker Producer Dedup?

If your current pipeline has multiple publisher instances that **cannot guarantee strictly increasing unique IDs** for the same producer name, enabling it incorrectly can **drop valid logical events via false filtering**. First design outbox ordering/ownership, stable names, high-water mark recovery, and unit tests. Until those are in place, publishing normally with stable `eventId`s and downstream idempotency can be **safer**.

## 16. Spring AMQP: Native Stream Integration Differs From Regular Queue Listeners

Spring AMQP provides the `spring-rabbit-stream` module for the RabbitMQ native Stream plugin, including `RabbitStreamTemplate`, `StreamListenerContainer`, and `StreamRabbitListenerContainerFactory`. These are **different APIs** from `RabbitTemplate`/`SimpleRabbitListenerContainer` (AMQP 0-9-1), even though `@RabbitListener` can appear in both setups.

### 16.1. Two Ways to Use Spring in an Application

| Goal | Recommendation |
| --- | --- |
| Existing AMQP 0-9-1 listener wanting to try a stream-type queue | `RabbitTemplate`, `@RabbitListener`/AMQP container with offset consumer arguments; manage checkpoints yourself |
| Need native offset tracking, batching, producer dedup, super streams | `spring-rabbit-stream` + `RabbitStreamTemplate` + `StreamListenerContainer` |
| Only need worker tasks with retry/DLQ | Classic/quorum queue with traditional listener container |
| Need to publish events for multiple groups to build projections | Stream + named consumers, retention, and business dedup |

### 16.2. Minimal Spring Configuration

```java
import com.rabbitmq.stream.Environment;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class StreamIntegrationConfig {
    @Bean(destroyMethod = "close")
    Environment streamEnvironment() {
        return Environment.builder()
                .host("localhost")  // replace with lab broker address
                .build();
    }

    @Bean
    RabbitStreamTemplate streamTemplate(Environment env) {
        return new RabbitStreamTemplate(env, "orders.events.native");
    }

    @Bean
    RabbitListenerContainerFactory<StreamListenerContainer>
    streamListenerContainerFactory(Environment env) {
        return new StreamRabbitListenerContainerFactory(env);
    }
}
```

**Verify versions before copying:** package names and dependencies must match your `spring-rabbit-stream` version. Official Spring AMQP documentation uses `StreamRabbitListenerContainerFactory` and `RabbitStreamTemplate`. This example assumes the broker stream plugin listener is reachable; credentials, TLS, advertised hosts, and stream provisioning require production configuration.

### 16.3. Native `@RabbitListener` and Tracking

```java
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.MessageHandler.Context;
import com.rabbitmq.stream.OffsetSpecification;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Bean;

@Bean
RabbitListenerContainerFactory<StreamListenerContainer>
nativeOffsetFactory(Environment env) {
    StreamRabbitListenerContainerFactory factory =
            new StreamRabbitListenerContainerFactory(env);
    factory.setNativeListener(true);
    factory.setConsumerCustomizer((id, builder) -> {
        builder.name("audit-reader-v1")
                .offset(OffsetSpecification.first())
                .manualTrackingStrategy();
    });
    return factory;
}

@RabbitListener(
    id = "audit-reader",
    queues = "orders.events.native",
    containerFactory = "nativeOffsetFactory")
void onStreamEvent(Message message, Context context) {
    // Domain effect must commit before offset checkpoint.
    applyAuditProjectionIdempotently(message);
    context.storeOffset();
}
```

This snippet **sketches configuration/handler methods inside a Spring `@Configuration` class and listener bean**, not a complete standalone Java file. `applyAuditProjectionIdempotently` is a business method you implement. Calling `storeOffset()` on every event is illustrative; production setups typically batch checkpoints and handle gaps/parallelism properly.

Per Spring AMQP documentation on native stream listeners, do not assume every `@RabbitListener` attribute from traditional queues (such as `concurrency`) behaves identically on `StreamListenerContainer`: **certain properties have limits or are configured via the native consumer**.

### 16.4. Spring Stream Publish Confirmation

`RabbitStreamTemplate.send(...)` returns a `CompletableFuture<Boolean>` in Spring Stream integration; applications must **inspect confirmation results, timeouts, and exceptions** rather than calling `send()` and assuming the event is committed.

```java
// Conceptual example: event payload should come from a durable outbox.
var future = streamTemplate.convertAndSend(orderEvent);
boolean confirmed = future.get(10, java.util.concurrent.TimeUnit.SECONDS);
if (!confirmed) {
    // Do not mark outbox row as BROKER_CONFIRMED.
    scheduleRecovery();
}
```

A `future.get` timeout can be an **UNKNOWN** outcome, not proof that the message was not appended. Stream producers still need idempotency keys/sequences and downstream consumer deduplication when retrying.

## 17. Ordering: Append Order Does Not Automatically Equal Business Completion Order

Inside **one stream partition**, records receive offsets in append order:

```text
offset 10 → OrderCreated(order-42)
offset 11 → OrderPaid(order-42)
offset 12 → OrderShipped(order-42)
```

The consumer reads offsets 10, 11, 12; however, if the handler submits each record to a thread pool, **completion may happen in order 12, 10, 11**. A stream preserves log order, yet does not force business transactions to commit in order when your application processes concurrently.

### 17.1. Aggregate-Level Version Gate

```sql
UPDATE order_projection
SET status = :new_status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version = :incoming_version - 1;
```

If incoming version 12 arrives while state is at 10, 0 rows update; never **commit the offset past unfinished version 11** and drop the event. You need a durable hold/gap buffer and reconciliation logic. Distinguish **offset** (broker append order) from **domain aggregate version** (valid state sequence for an entity).

### 17.2. A Single Stream Still Has Throughput Limits

One stream has one append log and one leader; adding readers gives fan-out without making **write** throughput infinite. When partitioning is needed:

```text
orders.super-stream
  ├── orders-0: orderId hash bucket 0 → offsets 0,1,2,...
  ├── orders-1: orderId hash bucket 1 → offsets 0,1,2,...
  └── orders-2: orderId hash bucket 2 → offsets 0,1,2,...
```

RabbitMQ **super streams** provide a logical partitioned stream across multiple stream partitions, with key-based routing and consumer support in the native client. In a partitioned design:

- Use a **stable partition key** like `orderId` to keep events for one order in the **same partition**.
- Ordering is preserved within **one partition log**, with no total order across the super stream.
- Increasing partition count or migrating can alter key routing; prepare a **versioning/repartition strategy** and ordering checks.
- Each partition has its **own offset domain**; checkpoints must be scoped by `(consumerGroup, partitionStream, offset)`.
- Super streams add complexity; adopt them only when a real bottleneck requires partitioning.

### 17.3. Single Active Consumer (SAC)

Native RabbitMQ Streams support **Single Active Consumer** (version-dependent) so one consumer per subscription group is active on a stream/partition while others stay on standby. SAC improves continuity and ordered delivery, yet:

- It does not guarantee exactly-once side effects if the active consumer crashes after DB commit and before checkpointing.
- It does not preserve business order if your handler fans out asynchronously without barriers.
- It does not turn a stream partition into a work queue with DLX/TTL.
- It still requires stable consumer names/groups and proper checkpoint semantics so failover resumes at the right offset.

## 18. Choose Streams or Queues by Purpose, Not by "Which Is Newer"

### 18.1. When a Stream Fits

1. **Audit / event history:** multiple readers access the same sequence of facts within a retention window.
2. **Rebuilding projections:** new deployments recompute reports from older event offsets.
3. **Large fan-out:** dozens or many subscribers want the same records while moving at different speeds.
4. **High-throughput ingestion:** high-volume logs/telemetry/events appended sequentially in segments.
5. **Valid long backlogs:** slow downstreams pause temporarily and catch up from checkpoints.
6. **Replay to fix parser bugs:** patch consumer code and re-read data still inside retention.
7. **Key-based partitioning:** when a super stream is needed to scale throughput per partition while accepting no global order across partitions.

### 18.2. When Classic / Quorum Queues Are Better

1. **A command must be completed by one worker:** worker pool claims each task and ACKs on completion.
2. **Per-message retries:** delayed retries, nack/requeue, and policy-based dead-letter routing.
3. **Poison messages:** need a DLQ or terminal quarantine when attempts exceed limits.
4. **Task priority:** when workload/version matches classic priority queues.
5. **Short-lived RPC/callbacks:** temporary or exclusive queues fit naturally.
6. **Payment capture:** typically needs a durable work queue plus operation idempotency, rather than letting every reader replay captures.
7. **Keep messages until processed rather than aging out history:** queue work semantics protect backlog throughout the task lifecycle.

### 18.3. Simple Decision Matrix

| Decision Question | If Answer Is "Yes" | Favors |
| --- | --- | --- |
| Do you need to re-read already-processed records? | Yes | **Stream** |
| Do multiple readers need the same history without a queue per reader? | Yes | **Stream** |
| Can you accept retention pruning history by contracted age/bytes? | Yes | **Stream** |
| Is each message a task that one worker must complete? | Yes | **Queue** |
| Do you need per-message TTL, DLX retry, priority, or broker poison handling? | Yes | **Classic/quorum queue** depending on feature |
| Should new consumers read un-ACKed backlog by default without setting offsets? | Yes | **Queue** |
| Must data be kept for years regardless of broker retention? | Yes | **Event archive/database** in addition, not just a stream |
| Do you require quorum `fsync` durability under queue semantics? | Yes | **Quorum queue** |

### 18.4. Hybrid Architectures Are Often Most Effective

```mermaid
flowchart TB
    API["Order Service"] --> TX["DB business transaction + outbox"]
    TX --> PUB["Event publisher"]
    PUB --> EX["orders.events exchange"]
    EX --> STREAM["orders.history.stream<br/>retained log"]
    STREAM --> ANALYTICS["Analytics reader"]
    STREAM --> AUDIT["Audit reader"]
    STREAM --> REBUILD["Reporting rebuild reader"]
    EX --> QUEUE["orders.fulfillment.work<br/>quorum queue"]
    QUEUE --> WORKERS["Fulfillment workers<br/>ACK + retry/DLQ"]
```

**However:** an exchange routing to both a stream and a queue still **does not** turn broker fan-out into a distributed atomic business transaction. You still need publisher confirms, topology contract checks, stable event IDs, outbox, and idempotent consumers. If one destination fails to meet requirements, handle unknown outcomes per policy.

## 19. No DLQ in Streams: How Are Retries and Poison Events Handled?

A traditional queue typically works like this:

```text
Consume → handler fails → retry delay queue / DLX / DLQ → manual review
```

Streams **do not support queue-style dead-letter exchanges**. If an event at offset 150 fails parsing, you cannot simply call `basicReject(false)` and expect the broker to move it to a DLQ. Strategies:

1. **Transient infrastructure error:** hold without advancing the checkpoint, retry with bounded backoff/timeouts, avoiding a consumer hot loop on the same offset.
2. **Permanent schema/validation error:** persist a **durable error case** or publish error details to a **quarantine queue** (with publisher confirm), then decide per policy whether to skip/checkpoint the source offset.
3. **Independent retry worker:** transform the event into a **retryable command** with a stable operation ID in a database/outbox and enqueue it into a quorum queue with DLX/retries.
4. **Version gap:** persist the record in a durable inbox/hold store, ACK/commit source progress after durable handoff, and reprocess when missing versions arrive.
5. **Operator replay:** once the parser is fixed, attach a consumer at the old offset if still within retention, keeping side effects idempotent.

### 19.1. Avoiding an Infinite Loop on a Poison Offset

```text
Reader at offset 150
  → JSON parse fails
  → immediate restart from 150
  → fails again, loop forever
```

Classify permanent vs. transient failures, enforce a **retry budget/deadline**, persist durable error cases, and alert. Never call `storeOffset(150)` before **durably persisting responsibility for handling it** or recording an audited skip decision.

### 19.2. Retry Lanes Must Never Lose Event Identity

When forwarding to an `orders.retry.work` queue, retain:

```text
sourceStream = orders.history.stream
sourceOffset = 150
eventId = evt-42
consumerGroup = billing-v1
businessOperationId = invoice-order-42-final
```

This provides identity for reconciliation and preventing duplicate side effects. **Never use `sourceOffset=150` alone as a unique key across streams or groups.**

## 20. Publisher Confirms, Retries, and Duplicate Publishing into Streams

A durable stream still requires **publisher confirms** if the application needs assurance that a record was accepted under stream guarantees. With the native client, use **confirmation callbacks/futures**; with AMQP 0-9-1, enable `channel.confirmSelect()` and handle `basic.ack`/`basic.nack`.

### 20.1. Three Status Levels That Must Be Distinguished

```text
DB_COMMITTED:
  Order committed; event/publish intent recorded in outbox.

BROKER_CONFIRMED:
  Stream append confirmed by broker per stream semantics.

BUSINESS_PROCESSED:
  A consumer/projection/effect committed its business outcome.
```

**`BROKER_CONFIRMED` does not mean all subscribers have read it**, nor does it mean a business operation succeeded. Because streams retain logs and multiple consumers read independently, each consumer group maintains its own completion status.

### 20.2. `PUBLISH_UNKNOWN` After Timeout

```mermaid
sequenceDiagram
    participant P as Outbox publisher
    participant S as RabbitMQ stream
    participant C as Reader
    P->>S: Append eventId=evt-42
    S->>S: Replicate to quorum
    S-->>P: Confirm sent, network drops response
    P->>P: Timeout → PUBLISH_UNKNOWN
    P->>S: Retry same eventId=evt-42
    S-->>C: One or two records depending on dedup
    C->>C: Business idempotency prevents duplicate effect
```

Without **native producer deduplication**, two attempts can create **two distinct offsets** carrying the same logical `eventId`. With dedup properly configured via a stable named producer and increasing publishing IDs, the broker can filter retries. Even then, **a consumer replaying from an older offset can reprocess the event**, so business idempotency remains mandatory.

### 20.3. AMQP 0-9-1 Routing Also Has `mandatory` Returns

When publishing via an exchange bound to a stream:

- **`mandatory=false`**: a message matching no queue may be dropped while the publisher still receives an ACK because the broker handled the publish.
- **`mandatory=true`**: the broker sends `basic.return` for completely unroutable messages; the business publisher **must not mark it delivered** solely from a confirm ACK.
- If an event should route to both a stream and a quorum work queue, yet **only one queue matches**, `mandatory` **does not detect the missing queue**; you must verify the topology contract.

Never skip verifying exchanges and bindings simply because the target stream is called a "log."

### 20.4. The Outbox Is the Source of Recovery When a Publisher Disconnects

The producer creates `eventId` + payload **once** inside the business transaction and saves it to an outbox. A relay publishes, awaits confirms, and marks `BROKER_CONFIRMED`. If the relay crashes after broker acceptance but before updating the DB, a restarted relay can safely retry the **same `eventId`**; readers deduplicate by `(consumerGroup, eventId)` and business operation keys to prevent double side effects.

**Avoid a misconception:** native producer dedup with publishing IDs can publish **effectively once into the log** within the producer/stream/sequence contract, yet it does not turn a PostgreSQL business transaction and an external payment API into a distributed exactly-once transaction.

## 21. Monitoring Streams Requires Watching Read Positions, Retention, and Resources

With work queues, operators watch `messages_ready`, `messages_unacknowledged`, consumer counts, and ACK rates to gauge backlog. With streams, **messages remain after processing**, so looking solely at retained record counts or "queue depth" **does not tell you whether a consumer is lagging**.

### 21.1. Three Positions to Monitor

```text
earliest retained offset (E) = 4000
latest appended offset (L)  = 6000
consumer last committed (C) = 5500

retained range: [4000..6000]
consumer lag (approx records) = L - C = 500
retention headroom = C - E = 1500 records
```

This is an **illustration assuming contiguous offsets and matching counts**. In practice, chunks, internal tracking metadata, and offset gaps mean subtraction does not yield an exact count of unprocessed domain events. To measure lag reliably, combine:

- **Offset-based lag** per consumer group/stream partition (where collection APIs exist).
- **Time-based lag**: age of the oldest unprocessed event, comparing event time and arrival time.
- **Backlog bytes**, append throughput vs. processing throughput.
- **Earliest retained offset** and remaining time before a checkpoint falls behind retention.
- **Consumer checkpoint age**, restart/replay counts, and repeated errors.

### 21.2. Suggested Metrics

| Metric / Signal | Meaning | Action on Anomaly |
| --- | --- | --- |
| Stream append rate | Incoming event rate | Capacity check, producer confirm SLO |
| Stream read throughput per group | Consumer reads/completions | Spot slow readers |
| Reader committed offset | Durable progress | Inspect checkpoint persistence |
| Consumer lag / age | Distance from tail | Alert before a retention gap occurs |
| Earliest retained offset | Start of retained history | Compare against checkpoints |
| Retained bytes & age | History footprint | Forecast disk and cost |
| Disk I/O latency | Reads/writes/replication | Check page cache and disk bottlenecks |
| Online nodes / replicas | Quorum health / leader | HA and failover readiness |
| Producer confirm latency & timeouts | Accepted/unknown rate | Outbox retry / backpressure |
| Error-case backlog | Unresolved poison/invalid records | Triage without stalling other readers |
| Replayed records / effects | Is replay causing duplicate effects? | Fix idempotency bugs |
| Stream protocol connection failures | Metadata / advertised host / TLS errors | Networking, service discovery |

Not all of these names are **built-in broker metric names**; instrument application metrics for business checkpoints, lag, and side effects. Never put unbounded-cardinality fields like `eventId`, `userId`, or `orderId` into Prometheus labels.

### 21.3. Read-Only Stream Inspection via CLI

```bash
# Check cluster/node health.
rabbitmq-diagnostics cluster_status

# Inspect stream type and consumer counts per vhost.
rabbitmqctl list_queues -p /streams-lab \
  name type consumers messages_ready messages_unacknowledged

# Stream leader/replica status (depending on version support).
rabbitmq-streams stream_status -p /streams-lab orders.events.stream

# Check exchanges/bindings if publishing via AMQP.
rabbitmqctl list_bindings -p /streams-lab \
  source_name destination_name routing_key

# Broker disk/memory alarms.
rabbitmq-diagnostics alarms
```

These commands are **read-only**. CLI flags and field names can vary by version; run `rabbitmq-streams help` to confirm. Never run `delete_replica`, `restart_stream`, delete/purge, or policy changes in production when you are only investigating consumer lag.

### 21.4. The Management UI Does Not Always Count Exact Logical Messages

RabbitMQ documentation notes that internal **offset tracking** records stored in a stream can make certain message-count metrics/UI displays slightly higher than user record counts. **Do not treat a dashboard count as proof of "exact remaining business events."** For auditing, reconcile source event IDs, application checkpoints, and data-quality counters.

### 21.5. Kernel Page Cache Is Central to Performance

Stream logs reside on disk and rely heavily on the OS page cache for reads. A flat container memory graph does not prove storage performance is healthy; watch **page cache pressure, read IOPS, disk throughput, replication traffic, and filesystem free space**. More replicas and longer retention multiply disk/network footprint, even though streams use less broker-managed heap RAM than many queue workloads.

## 22. Runbook: Consumer Restarts Without Receiving Expected History

A reader `reporting-v2` restarts and receives only new events, missing published backlog. There are at least three causes:

1. The client **defaulted to attaching at `next`** instead of resuming a checkpoint or `first`.
2. The checkpoint/cursor was stored **too far ahead**, e.g., the handler committed the offset before DB commit.
3. The records to read were **already deleted by retention**.

### Step 1 — Identify Transport and Attach Mode

- AMQP 0-9-1 `basicConsume` with `x-stream-offset`?
- Native Stream protocol `OffsetSpecification`?
- Spring AMQP native `StreamRabbitListenerContainerFactory` or classic `@RabbitListener`?
- Is the consumer name stable and reading the **right stream/vhost**?
- Is the offset stored on the broker or in an external DB? Does it mean "last processed" or "next to consume"?

### Step 2 — Compare Positions

```text
stream=orders.events.stream
consumerGroup=reporting-v2
lastCommittedOffset=2000
earliestRetainedOffset=1500
latestAppendedOffset=3900

Resuming from 2001 is feasible because 2001 is within the retained range.
```

If `earliestRetainedOffset=2500` while the consumer needs to resume at 2001, a **retention gap** has occurred. Do not silently attach at 2500 and declare zero data loss. Procedure: pause/mark degraded, reconcile against event archives/snapshots, repair with owner approval, and only then update the checkpoint with an audit trail.

### Step 3 — Check Routing and Publishers

- Does the stream have the right exchange binding?
- Did publisher `mandatory`/confirms and outbox logs confirm acceptance?
- Did another queue receive the event while the stream missed the routing key?
- Is payload/version format compatible? Did AMQP 0-9-1 → AMQP 1.0 conversion strip unsupported headers?
- Was native producer dedup configured with **out-of-order publishing IDs**, causing valid events not to append?

### Step 4 — Check Replication and Storage Health

- Do leader/followers still hold quorum?
- Are disk alarms or replication lag affecting reads/writes?
- Did retention age, byte limit, or segment size change after a deployment?
- Did an operator update a retention policy shortening history from 30 days to 1 day?

### Step 5 — Recover

1. If the **checkpoint was wrong but history remains**, pick the right offset, replay in an **isolated consumer scope**, and verify idempotent business effects.
2. If **history exceeded retention**, use an archive, outbox, or alternate event store to repair data or rebuild from a snapshot.
3. If publishing missed due to topology, fix bindings and **re-publish from the source of truth** per migration procedure.
4. If native producer IDs were reused or non-monotonic, halt that pipeline, audit filtered IDs, and fix sequence ownership before resuming.
5. Verify checkpoints happen after commit and set alerts before consumer lag exceeds the retention window.

**Never delete a stream or redeclare it with a different type to "rescue an offset."** That destroys more data and cannot bring back records pruned by retention.

## 23. Runbook: Log Backlog Growing Too Fast, Disk Filling Up

Because a stream is append-only, storage grows until retention drops old segments. **More consumer ACKs do not immediately free disk space** the way queues do. When disk usage rises:

1. **Check the exact effective retention policies** (`max-age`, `max-length-bytes`) and segment size.
2. Check append rate, payload size, replication factor, partition count, and other streams sharing the disk.
3. Measure actual age/bytes, page cache, free disk, and disk alarms.
4. Determine whether retention is unconfigured, overly generous, or segments have not rolled over as expected.
5. Assess the minimum history required by consumer downtime/replay SLOs and backup archives.
6. Before tightening retention, require **approval and impact assessment**, because deleting old segments can make lagging consumers **permanently unable to catch up**.
7. For very large payloads, consider external object storage and publish references/checksums while managing object lifecycle.
8. Throttle producer admission rates as the broker approaches resource alarms; do not open unbounded publisher connections.
9. Re-check every consumer's earliest required offset against the earliest retained offset after any change.
10. Monitor disk usage and logical record counts, **never trying to force `basicAck` to "clean the disk."**

### 23.1. Recovery After a Retention Change

Once retention deletes older records, **raising `max-age` back to 30D will not restore deleted segments**. You need another source (backups/archived events) or a snapshot rebuild. For streams carrying financial/compliance events, plan archival before adjusting retention.

### 23.2. Check Leader/Replicas When Disk Is Full

Replication requires disk and network capacity. If one replica fills its disk and goes offline, the stream loses redundancy; if majority is lost, availability suffers. Never manually delete segment files inside RabbitMQ's data directory to free space: that can corrupt log and replica consistency. Use supported tools, policies, and approved runbooks.

## 24. Migrating From a Work Queue to a Stream: Not an In-Place `x-queue-type` Change

Suppose a system currently runs `orders.work` (a quorum queue) and wants replayable reporting history. Changing the queue type in place cannot bring back records **already ACKed and deleted** over past months. You must define the **historical data scope**, new topology, message schema, and cutover plan:

### 24.1. Step-by-Step Migration Plan

1. **Goal:** do you need 7 days, 30 days, or all history? This is a business requirement, not copying `7D` from sample code.
2. **Data source:** do events already ACKed from the queue still exist in PostgreSQL, an outbox, or an archive?
3. **Schema:** define `eventId`, `eventType`, `schemaVersion`, `aggregateId`, `aggregateVersion`, `occurredAt`, `tenantId`, and payload contract.
4. **Provision:** create the new `orders.history.stream` with retention age/bytes, replication group, and bindings/producer routes.
5. **Publish path:** use a transactional outbox and **dual-route or controlled fan-out switch** to avoid gaps at cutover.
6. **Backfill:** if prior history is needed, import from the source of truth preserving **event IDs, ordering, and provenance**; never claim the old `queue` still holds ACKed records.
7. **New consumers:** build reporting/audit readers with stable names and offset checkpoints, and test idempotency.
8. **Canary:** verify a batch of event IDs have broker confirms and are read/committed by the target consumers.
9. **Evaluate commands separately:** keep `orders.fulfillment.work` if jobs still require work-style ACK/retry/DLQ semantics.
10. **Cutover and rollback:** decouple rolling back publishing routes from rewinding business effects. Document how to revert to queues/workers without duplicating actions.

### 24.2. Example Post-Migration Topology

```mermaid
flowchart TB
    API["Order API"] --> TX["DB transaction + outbox"]
    TX --> RELAY["Publisher relay"]
    RELAY --> EX["orders.events exchange"]
    EX --> HIST["orders.history.stream<br/>30D retained log"]
    EX --> WORK["fulfillment.work<br/>quorum queue"]
    HIST --> READER1["Analytics v2 reader"]
    HIST --> READER2["Audit reader"]
    HIST --> READER3["Fraud model replay"]
    WORK --> WORKERS["Fulfillment workers<br/>ACK/retry/DLQ"]
```

**Do not replace a queue with a stream just to avoid managing a DLQ:** when a `PaymentCapture` handler hits a poison event needing a retry budget, retained history does not solve **retrying a single command**; keep the queue or build a durable retry layer.

### 24.3. Protecting Data During Dual-Routing

If an exchange routes to both a stream and a queue, publisher confirms and mandatory returns confirm broker acceptance, yet **are not** a business transaction across two queues. If one target fails after the other accepted, retrying the publish can duplicate on the succeeding target. Therefore:

- Stable `eventId` from an outbox.
- Each consumer group keeps a unique `(group, eventId)` marker.
- Business operations must not re-execute on stream replay.
- Monitor/test bindings for **each target**; `mandatory=true` only catches completely unroutable messages.
- Migrations should include a **reconciliation report** comparing event IDs between source archives and readers.

## 25. Hands-On Lab Suite Comparing Streams and Queues

**Use an isolated lab environment only:** dedicated vhost `/streams-lab`, test RabbitMQ instance, synthetic data, and consumers that never trigger real payments or emails. Never delete real queues/disk files, and never test quorum loss on production. Replication tests require a **test cluster of at least three nodes**; replay and offset labs can run on a single-node dev broker with HA limitations noted.

### Exercise 1 — Queue ACK Deletes the Work Item

1. Create a classic or quorum work queue **in the lab**.
2. Publish `work-1`, `work-2`, `work-3`.
3. Have a consumer manually ACK each message after simulated work.
4. Stop the consumer and start a new consumer on the same queue.
5. Verify the ACKed messages **are no longer there to re-read** from the queue.

**PASS:** distinguishes destructive ACK work semantics.

### Exercise 2 — Stream ACK Does Not Delete the Record

1. Create `orders.events.stream` with `x-queue-type=stream`.
2. Publish three synthetic events.
3. Have AMQP consumer A read from `"first"` with `basicQos(10)` and ACK.
4. Close consumer A; start consumer B also using `"first"`.
5. Verify B still reads all three events while within retention.

**PASS:** non-destructive consumption proven by two reads.

### Exercise 3 — Omitting Offset Defaults to Receiving Only New Data

1. Publish five events before consumer C attaches.
2. Subscribe to the stream via `basicConsume` without passing `x-stream-offset`.
3. Wait briefly and verify the five older events **do not appear** on the default subscription.
4. Publish a new event and confirm C receives it.
5. Start consumer D with `"first"` and confirm D reads the older events.

**PASS:** understands default behavior matches `"next"` and does not auto-resume backlog.

### Exercise 4 — `"last"` Is Not Strictly the Single Final Record

1. Publish a batch of many events to form stream chunks.
2. Attach a new consumer with `"last"`.
3. Record the offsets/events received.
4. Compare with `"next"` and `"first"`.
5. Explain why `"last"` can start at the **last chunk** rather than strictly one message.

**PASS:** does not confuse last chunk with latest single event.

### Exercise 5 — Attaching at a Numeric Offset

1. Publish a sequence of 10 events and read/log offsets 0..9 on a fresh stream.
2. Attach a native consumer at `OffsetSpecification.offset(5)` **when supported by the client API** or AMQP `x-stream-offset=5`.
3. Verify events from the specified offset onward are read if retained.
4. Try an offset outside the retained range and observe clamp behavior.
5. Set checkpoints to last processed, avoiding off-by-one bugs on restart.

**PASS:** offset is a stream position, not a `deliveryTag`.

### Exercise 6 — Timestamp Attach vs. Event Time

1. Publish two batches separated in time in the lab.
2. Choose a `Date` timestamp between the two batches over AMQP.
3. Observe that the consumer may receive records earlier than the requested time due to chunk boundaries.
4. Compare `event.occurredAt` inside the payload with **broker arrival time**.
5. Build an application filter to avoid missing or double-counting events during time-based replay.

**PASS:** understands chunk timestamps vs. business time.

### Exercise 7 — Two Consumer Groups Reading the Same Record

1. Create `billing-test` and `audit-test` readers on one stream.
2. Have Billing read from `"first"` and Audit from a later offset.
3. Have both read event `evt-7` with separate checkpoints.
4. Verify Billing's ACK/offset commit **does not move** Audit's checkpoint.
5. Persist business markers scoped by `(group, eventId)`.

**PASS:** the same event is processed independently across two groups.

### Exercise 8 — Checkpointing Before DB Commit Loses Work

1. Consumer reads offset 8 and saves checkpoint 8 **before** writing to the DB.
2. Inject a crash after checkpointing and before business commit.
3. Restart from the checkpoint and confirm the event can be skipped.
4. Fix the flow: commit business work before checkpointing, or store both in the same DB transaction.
5. Use a unique marker to tolerate replay on a crash after commit.

**PASS:** identifies both opposite failure windows.

### Exercise 9 — Two Threads Completing Out of Order

1. Consumer receives offsets 9, 10, 11.
2. A worker finishes 11 before 9/10 finish.
3. Try checkpointing 11 immediately and observe the risk of losing 9/10 after a crash.
4. Implement a **contiguous completed** high-water mark.
5. Advance the checkpoint only once 9/10 also commit successfully.

**PASS:** never checkpoints past an unfinished gap.

### Exercise 10 — Native Broker Offset Tracking

1. Enable the `rabbitmq_stream` plugin in the lab.
2. Run a native consumer with `.name("reporting-lab")`.
3. Use manual tracking and `ctx.storeOffset()` after commit.
4. Restart with the **same name**, resuming from the saved position per client conventions.
5. Rename the consumer and observe that it represents a separate tracking scope.

**PASS:** distinguishes start offset, stored offset, and consumer identity.

### Exercise 11 — Correct Native Producer Dedup

1. Create a named producer `"orders-lab-producer"` on a lab stream.
2. Publish IDs 1, 2, 3 in order and log broker confirmations.
3. Simulate a lost confirm for ID 3 and republish ID 3.
4. Observe that the broker can filter the duplicate while still confirming ID 3.
5. Record the count of retained records/IDs and the stable producer name.

**PASS:** dedup relies on producer name + publishing ID, not `messageId` alone.

### Exercise 12 — Out-of-Order Native Producer Dedup

1. On a separate test stream, publish IDs 1, 2, 10 with the same named producer.
2. Attempt to publish ID 4 after ID 10.
3. Observe that the broker **can filter 4** even though 4 was never published before.
4. Never test this with real business events.
5. Redesign sequence ownership to remain strictly increasing.

**PASS:** understands high-watermark dedup can **drop valid events** if misused.

### Exercise 13 — Byte Retention Triggered Before Age Limit

1. Configure a lab stream with a long age and a very low `max-length-bytes`.
2. Publish enough synthetic records to exhaust the byte budget.
3. Record the earliest retained offset before and after rotation.
4. Have a slow consumer attempt to replay a deleted offset.
5. Transition to archive recovery or raise a retention-gap alert.

**PASS:** retention does not wait for consumers and can be size-bound before age expires.

### Exercise 14 — ACK Does Not Free Disk Like a Work Queue

1. Publish records to a stream with sufficiently long retention.
2. Have consumer A read and ACK everything.
3. Observe that retained offsets and disk data remain per retention.
4. Compare with the work queue lab after ACKs.
5. Document that stream segment cleanup does not follow individual ACKs.

**PASS:** explains the storage lifecycle difference.

### Exercise 15 — Streams Have No Queue-Style DLX

1. Publish a poison event `evt-bad-json` to a test stream.
2. Have the consumer fail parsing and retry immediately 3 times in a mock setup.
3. Break the hot loop and persist a durable error case.
4. Publish a retryable command to a provisioned **quorum retry work queue** (with confirms).
5. Checkpoint the stream only after the handoff commits.
6. Verify you do not assume the source stream dead-letters automatically.

**PASS:** designs a dedicated error lane without claiming streams support DLX.

### Exercise 16 — Super Stream Partitions and Ordering

1. Create a super stream **in the lab** when the native protocol is available.
2. Partition events by stable `orderId`.
3. Publish interleaved events for `order-1` and `order-2`.
4. Verify each order maintains **per-partition append order**.
5. Read offsets per partition and explain why there is no global total order.
6. Verify checkpoint keys include partition names.

**PASS:** scale-out is not mistaken for a single global offset.

### Exercise 17 — One Follower Outage Still Keeps Majority

1. Create a 3-replica test cluster stream and inspect `rabbitmq-streams stream_status`.
2. Stop or partition **one follower** in a controlled lab.
3. Measure producer confirms and readers while the leader + remaining follower retain quorum.
4. Restore the follower and watch it catch up.
5. Never run this test on a shared or production cluster.

**PASS:** understands HA requires majority, not 100% replica availability.

### Exercise 18 — Crash After DB Commit Before Checkpoint

1. Consumer receives `evt-18` at a logged offset.
2. Write business projection + unique marker inside a DB transaction.
3. Inject a crash after COMMIT and before `storeOffset()`.
4. Restart from the saved checkpoint and re-read `evt-18`.
5. Verify the unique marker prevents a duplicate business effect.
6. Advance the checkpoint after confirming completion.

**PASS:** duplicate replay does not duplicate business outcomes.

### Exercise 19 — Routing Mismatch Into a Stream

1. Create an exchange/binding `order.*` → stream in the lab.
2. Publish `payment.received` through the exchange with `mandatory=true`.
3. Observe the return when **no target matches**.
4. Bind another matching queue while the stream does not match; verify `mandatory` **does not** catch the missing stream route.
5. Add topology contract tests and reconcile event IDs.

**PASS:** an append-only log cannot fix exchange routing bugs.

### Exercise 20 — Capacity: Fan-Out Readers and Page Cache

1. Create a test stream with fixed retention and event count.
2. Measure reads with 1 consumer vs. 5 independent consumers.
3. Observe disk throughput, kernel page cache pressure, network, and CPU.
4. Cap fetch/read concurrency and compare latency.
5. Compute `retained bytes × replication factor`; never claim a stream provides "free fan-out."

**PASS:** recognizes storage/network/disk trade-offs as reader count grows.

### Exercise 21 — Migration and Historical Replay

1. Create a lab work queue and a new history stream.
2. Publish events to both via proper topology.
3. Have the work consumer ACK; replay the stream from `first`.
4. Simulate a new reporting consumer rebuilding a projection from the log.
5. Verify work-queue side effects **are not re-executed** during replay.
6. Do not attempt to convert queue types in place or recover ACKed messages solely from the queue.

**PASS:** demonstrates a hybrid architecture combining work semantics and history replay.

### Acceptance Matrix

| Item | Expected Result |
| --- | --- |
| Append-only | Old records are not mutated or deleted on consumer reads |
| Queue ACK | Work item leaves the queue after ACK |
| Stream ACK | Grants credit, does not delete log |
| `first`/`next`/`last` | Attach points match semantics |
| Retention | Segment cleanup and offset gaps are detected |
| Checkpoints | Advance only after commit, never past gaps |
| Multiple groups | Same log read independently |
| Native client | Offset tracking with stable consumer names |
| Native producer dedup | Strictly increasing IDs; no dropped valid events |
| Ordering | Per-partition order; never assume global |
| Reliability | Publisher confirms, outbox, consumer idempotency |
| Error handling | Durable error lane instead of stream DLX |
| Ops | Detect lag/disk pressure before data loss |
| Migration | Work queues and streams keep clear responsibilities |

## 26. Case Study: Switching to Streams for Replay, Yet Reports Miss Events

An e-commerce company previously sent `OrderPaid` events to a `billing.work` quorum queue. After processing, consumers ACKed and events vanished from the queue. The Analytics team wanted a new report capable of recalculating when formulas changed, so they created `orders.history.stream` with **7-day** retention and `x-max-length-bytes=2GB`.

The team assumed adding `@RabbitListener(queues="orders.history.stream")` meant restarting the consumer would automatically pick up unreported events. They configured neither `x-stream-offset` nor native offset tracking, and the system experienced a 10x traffic surge.

### 26.1. Illustrative Timeline

```text
Day 1, 09:00   orders.history.stream created, retention age=7D, bytes=2GB.
Day 1, 09:10   Stream contains offsets 0..50_000.
Day 1, 09:20   Analytics reader starts without specifying an offset
                → defaults to "next", receiving only events appended afterward.
Day 2, 11:00   Analytics report is missing events 0..50_000.
Day 2, 11:30   Team changes reader to "first" and replays from start of retained log.
Day 2, 12:00   Handler runs "revenue += amount" on each read,
                with no unique processed-event marker.
                → Revenue for already-processed events is double-counted.
Day 3, 08:00   Traffic burst hits 2GB before 7 days elapse.
                Retention deletes the oldest segments.
Day 3, 09:00   Slow reader restarts wanting offset 55_000,
                but earliest retained offset is now past 55_000.
                → Cannot recover the gap solely from the stream.
```

The timeline and figures are a **design-failure simulation**, not real RabbitMQ measurements. This incident reveals **three independent root causes**:

1. **Wrong attach point:** omitting the offset defaulted to `next`, missing pre-existing backlog for a new subscriber.
2. **Non-idempotent replay:** the handler accumulated directly → the same events were applied twice.
3. **Insufficient retention:** `max-length-bytes` pruned segments earlier than the `max-age` window, leaving the consumer unable to catch up from deleted offsets.

### 26.2. Architectural Solution

```mermaid
flowchart TD
    API["Order API"] --> O["Transactional outbox<br/>eventId + orderVersion"]
    O --> P["Publisher confirms"]
    P --> S["orders.history.stream<br/>capacity + retention SLA"]
    S --> A["Analytics reader<br/>stable name + checkpoint"]
    S --> B["Audit reader<br/>independent checkpoint"]
    A --> DB["DB transaction<br/>processed_events + projection + offset"]
    S --> ARCH["Archive/export pipeline<br/>long-term storage"]
    ARCH --> REPAIR["Gap recovery / rebuild"]
    DB --> MON["Lag and retention headroom alerts"]
```

**Required changes:**

- `eventId` from an outbox, stable across publisher retries; consumer markers keyed by `(projectionName, eventId)`.
- Intentional consumer initialization: `first` initially, then resume checkpoint; never default to `next` when catch-up is required.
- When computing revenue, use **unique event deduplication + transaction** with the aggregate projection so replays never double-count.
- Size retention in **age and bytes** from peak traffic plus outage/catch-up windows and safety margin.
- Alert if `checkpoint < earliestRetainedOffset` or lag approaches the retention threshold.
- If retention deleted records, repair from archives, source event stores, or snapshots—never silently skip the gap.
- Separate `orders.history.stream` for history/rebuilds from `billing.work` quorum queue for commands/retry/DLQ; **never let a stream replay re-trigger payment captures**.
- Define separate SLAs for `APPEND_CONFIRMED`, `PROJECTION_COMMITTED`, and `REPORT_UP_TO_DATE`.

### 26.3. Post-Fix Regression Tests

| Test | Expectation |
| --- | --- |
| Stream holds history before reader attaches | `first` retrieves retained history |
| Consumer omits offset | Receives only new records; test documents why |
| Reader crashes after DB commit before checkpoint | Replay does not double revenue |
| Consumer B reaches tail while A lags | A and B checkpoints stay independent |
| Size retention hits before 7D | Gap alert fires; no auto-skip |
| Timestamp attach used | Does not confuse `event.occurredAt` with broker arrival / chunk boundaries |
| Publisher confirm times out then retries | Stable `eventId`, consumer deduplicates |
| Native dedup ID 10 followed by ID 4 | Confirms ID 4 risks filtering; fix strictly increasing sequence |
| Replay full history to rebuild v2 | Scoped to v2 projection; triggers no payment side effects |

### 26.4. Architectural Lesson

**Streams make replay possible, yet do not automatically guarantee data remains available to replay or that side effects are idempotent.** A reliable stream architecture requires **retention SLAs, offset/checkpoint policies, idempotent projections, and archive recovery when gaps occur**.

## 27. Common Misconceptions When Moving From Queues to Streams

| Misconception | Why It Is Wrong | Fix |
| --- | --- | --- |
| "Consumer ACK deletes the stream message" | Streams are non-destructive | ACK grants credit; retention prunes segments |
| "Streams need no ACK over AMQP 0-9-1" | AMQP stream consumers require QoS and manual ACK | Per-consumer `basicQos` and `basicAck` |
| "Omitting offset = resume from last time" | AMQP core defaults to `next` | Explicit start offset / checkpoint |
| "`last` is strictly the one final record" | Starts at the **last chunk** | Check offsets and filter |
| "An offset is the same as a delivery tag" | Different namespaces and semantics | Never store `deliveryTag` as a checkpoint |
| "Once one consumer ACKs, others won't see the event" | Each reader keeps an independent position | Per-group offsets and idempotency |
| "A stream can retain all history forever" | Retention, disk, and operational limits | Capacity planning + archive/DR |
| "7D retention guarantees 7 full days of history" | Byte cap can prune history sooner | Size both age/bytes and burst rates |
| "Retention prunes each message the second it expires" | Segment-based cleanup | Account for segment granularity |
| "A slow consumer freezes retention" | Retention never waits for readers | Alert on lag / earliest offset |
| "Raising retention brings back deleted data" | Deleted segments cannot be recreated | Restore from archive/source/snapshot |
| "Stream replication = quorum queue `fsync` guarantee" | Stream confirms do not require the same `fsync` semantics | Choose durability per fault model |
| "3 replicas on one broker = 3 failure domains" | Losing that node loses all replicas | Place across independent nodes/failure domains |
| "Enabling `rabbitmq_stream` is required to declare a stream over AMQP" | Core AMQP stream queue type works without the plugin | Enable plugin for native protocol features |
| "AMQP `messageId` enables stream producer dedup" | Native dedup needs named producer + publishing ID | Configure native dedup properly or app dedup |
| "Publishing IDs can be random or out of order" | Broker tracks highest ID and drops lower IDs | Strictly increasing sequence + single owner |
| "Producer dedup removes the need for consumer idempotency" | Consumers still replay old records | Inbox / unique business keys |
| "Streams automatically dead-letter poison events" | No queue-style DLX | Separate durable error/retry lane |
| "A quorum queue can convert to a stream in place" | Different lifecycle; ACKed records are gone | Migration / new stream / backfill |
| "A super stream has one global offset" | Each partition has its own offsets | Checkpoint per partition |
| "Append order guarantees transaction completion order" | Async handlers can finish out of order | Version guards / contiguous checkpoints |
| "One global `processed(eventId)` works for all readers" | Each consumer's effects are independent | Scope dedup by consumer group |
| "Streams give free fan-out with zero read cost" | Multiple readers still consume disk and network | Benchmark and throttle catch-up load |
| "Producer confirm = business effect completed" | Only means broker accepted per stream semantics | Track downstream projection/operation metrics |
| "Management counts match exact business events" | Internal offset tracking can inflate counters | Maintain application record/checkpoint counters |
| "Work queues should be replaced by streams for high throughput" | Commands/retry/DLQ semantics differ | Choose queues vs. streams by business intent |

### A Quick Review Formula

Before replacing a queue with a stream, answer **all five questions**:

1. **Why is replay needed**, and for how long?
2. **If retention deletes records** while a reader lags, which source recovers them?
3. **If a reader reprocesses an offset**, are side effects idempotent?
4. **If an event fails**, who owns the retry/error case and where does the DLQ live?
5. **If partitioning is needed**, what are the key, ordering, and checkpoint rules?

Only adopt a stream when all five answers are clear—for concrete business value, not advertised throughput numbers.

## 28. Review Questions and Design Exercises

1. Under what storage model does a RabbitMQ stream store data? Why is it called an append-only log?
2. What is the fundamental difference between consumer ACK on a work queue and reading a stream?
3. Does a stream delete a record once consumer A finishes processing it? When are old records removed?
4. Which offset should a new consumer pick to read events published since morning if history is still in retention?
5. If an AMQP consumer omits `x-stream-offset`, does it read from the start of the stream by default?
6. How does `"last"` differ from `"next"` and `"first"`? Why is `last` not strictly the single final record?
7. Is offset 500 in stream A equivalent to offset 500 in stream B?
8. Why is an AMQP `deliveryTag` not a stream offset?
9. Can one stream let Billing and Audit both read the same event? Do their checkpoints affect each other?
10. With queue-based fan-out, why can queue counts and replicated storage grow with subscriber count?
11. How do streams apply `max-age` and `max-length-bytes` retention?
12. If you set `max-age=7D` and `max-length-bytes=1GB`, is every record guaranteed to survive 7 full days?
13. Why does segment-based retention not prune individual messages precisely by age?
14. A consumer wants to resume offset 300, but the earliest retained offset is 500. Can you ask the broker to replay offset 300 from that stream?
15. When a retention gap occurs, why shouldn't you automatically jump to the earliest offset and report success?
16. Should an offset checkpoint be written before or after the business DB commit?
17. If a consumer crashes after DB commit yet before checkpointing, what happens on restart?
18. A parallel consumer finishes offset 103 before 101/102—can it safely checkpoint 103?
19. How does the native Stream client support broker-side offset storage? Why is a stable consumer name required?
20. Does an AMQP 0-9-1 stream consumer need `basicQos` and manual ACK? What does ACK mean there?
21. How can you tell whether an app uses **AMQP core** or the **native Stream protocol**?
22. Which port does the RabbitMQ Stream plugin typically listen on? Why do advertised host/port affect clients?
23. How do Spring `RabbitStreamTemplate`/`StreamListenerContainer` differ from `RabbitTemplate`/queue listeners?
24. Can you declare a stream with `queueDeclare` and `x-queue-type=stream` when the native stream protocol plugin is disabled?
25. Can you convert an existing classic queue into a stream simply by redeclaring arguments?
26. Why don't streams support queue-style DLX/TTL/priority?
27. If a schema-invalid record stalls a reader at offset 150, how do you handle it without infinite loops or losing work?
28. Which values drive native producer dedup? Is it enabled by default?
29. Why must publishing IDs strictly increase for a named producer?
30. If the broker has seen ID 10 and the client sends a never-before-sent ID 4, why can ID 4 be filtered?
31. Does native producer dedup replace consumer idempotency when a reader replays an old record?
32. Do RabbitMQ streams use replication/quorum? How many members are needed for a 3-replica group?
33. How do streams and quorum queues differ regarding `fsync` at publisher confirm time?
34. If one stream follower lags while the leader and another follower form quorum, can confirmed publishing continue?
35. Does adding a RabbitMQ node to a cluster automatically add a replica for all existing streams?
36. When a consumer replays from an older offset, is it guaranteed that side effects won't run twice?
37. Can an `OrderShipped` event sit in the right log position while the application commits the wrong version? Why?
38. Does a super stream have a single global order/offset across all partitions?
39. Which partition key should you choose to keep all events for an `orderId` in one partition?
40. Does Single Active Consumer eliminate the need for idempotency on crash/restart?
41. Why shouldn't a stream replace a payment-capture work queue needing retries and DLQ by default?
42. What benefits come from combining a stream with a quorum work queue?
43. Can `mandatory=true` detect a missing stream binding if another queue still matches?
44. Does a publisher confirm ACK mean all stream consumers have finished processing?
45. When an outbox relay times out after the stream appended, can replaying the same `eventId` create two offsets?
46. Which metrics reflect consumer lag better than retained message counts?
47. Why are kernel page cache and disk throughput critical to stream performance?
48. If the Management UI shows a higher message count than the logical event count, what should you inspect?
49. When migrating from a queue with ACKed history to a new stream, can you recover all old records from that queue?
50. Name three pieces of evidence needed to prove a reader has processed every event in a required window.

### Concise Answer Guide

| Question | Summary |
| --- | --- |
| 1 | Persistent append-only log; records are not mutated when read |
| 2 | Work ACK completes/removes delivery; stream ACK/progress does not delete the log |
| 3 | No; segment age/byte retention or operator delete |
| 4 | `first` or a contracted specific offset |
| 5 | No, defaults to `next` |
| 6 | `first` = oldest retained, `next` = new appends, `last` = last chunk |
| 7 | No; offsets are scoped per stream/partition |
| 8 | `deliveryTag` is per channel/delivery; offset is per log |
| 9 | Yes; checkpoints are independent per group |
| 10 | Each queue stores and replicates its own backlog |
| 11 | Prunes old segments by time/size |
| 12 | No; the byte budget can expire first |
| 13 | Segments are the unit of storage and cleanup |
| 14 | No; must recover from another archive source |
| 15 | Silently drops unprocessed business data |
| 16 | After commit, or atomic with the projection |
| 17 | Replay can redeliver; idempotency is required |
| 18 | No; requires contiguous completion |
| 19 | Named consumer + broker offset tracking; stable name required |
| 20 | Yes; ACK regulates credit, does not delete records |
| 21 | AMQP 0-9-1 on 5672 vs. native Stream protocol on 5552 |
| 22 | 5552; topology metadata must return reachable addresses |
| 23 | Native library/container and tracking differ from queue APIs |
| 24 | Yes on brokers supporting the stream type; plugin is needed for native protocol |
| 25 | No; requires migration / new stream |
| 26 | Because it is a non-destructive append log; retention differs from TTL/DLX |
| 27 | Durable error case / retry lane; checkpoint after handoff |
| 28 | Named producer + publishing ID; not enabled automatically |
| 29 | Broker remembers highest ID and filters lower IDs |
| 30 | 4 <= highest 10, so broker filters it even though 4 never existed |
| 31 | No; consumer replay still repeats business effects without a marker |
| 32 | Yes; a 3-member group needs 2/3 |
| 33 | Streams do not require `fsync` per confirm like quorum queues |
| 34 | Yes, as long as majority is healthy |
| 35 | No; replica membership is managed separately |
| 36 | No; requires idempotency / business unique constraints |
| 37 | Yes; append order != async business commit order |
| 38 | No; offsets/ordering are per partition |
| 39 | Stable `orderId` / partition key |
| 40 | No; crashing after commit before checkpoint still triggers replay |
| 41 | Work queues support ACK/retry/DLX natively; streams lack those semantics |
| 42 | History replay/fan-out alongside work-item completion |
| 43 | No; `mandatory` only detects completely unroutable messages |
| 44 | No; broker acceptance differs from consumer completion |
| 45 | Yes, if native producer dedup is disabled or misconfigured |
| 46 | Last checkpoint, latest offset, age/time lag, earliest retained |
| 47 | Streams are disk I/O heavy; read performance depends on page cache |
| 48 | Tracking metadata, versions, and application event counts |
| 49 | No; the queue already deleted records on ACK |
| 50 | Checkpoint/retained-range/gap audit and idempotent business DB outcomes |

## 29. Production Deployment Checklist for RabbitMQ Streams

| Check Question | Acceptance Criterion |
| --- | --- |
| Is there a clear reason for **replay/fan-out/log backlog**? | Use case differs from a pure work queue |
| Was the exact queue type chosen? | Stream vs. classic/quorum aligned with business contract |
| Is `x-queue-type=stream` specified at declaration? | Yes, never redeclaring a classic queue with mismatched type |
| Are work commands separated from history events where needed? | Separate topology owners |
| Are `eventId`, schema version, and aggregate version present? | Stable event identity and tests |
| Is it understood that offsets belong per stream/partition? | Yes, never treating `deliveryTag` as an offset |
| Do consumers have the right initial attach point? | Explicit `first`, `next`, `last`, timestamp, or offset |
| Do AMQP consumers use per-consumer QoS and manual ACK? | Yes, never global QoS |
| Are the native stream plugin and host/port configured? | Yes, reachable advertised host, TLS where required |
| Is AMQP core vs. native stream client clearly chosen? | Yes, not mixing exclusive features |
| Is the Spring AMQP stream module version compatible? | Matching listener container/template packages |
| Do consumer names remain stable across deployments? | Yes, no accidental checkpoint scope shifts |
| Are checkpoints persisted after business commit? | Verified by failure-window tests |
| Does parallel processing enforce a contiguous checkpoint barrier? | Never skips in-flight offsets |
| Do business effects enforce unique event/operation keys? | Replays never multiply side effects |
| Does each consumer group keep separate offsets and processed markers? | Billing/Audit never block each other |
| Is `max-age` retention aligned with business requirements? | Covers downtime + catch-up + margin |
| Is byte retention sized from peak append rate? | Disk/storage sizing and stress tests |
| Is segment-based retention deletion understood? | Never treats 7D as exact per-event TTL |
| Are alerts set before checkpoints fall behind retention? | Earliest-retained / lag-age checks |
| Is there an archive/backup for history exceeding retention? | External source of truth beyond the broker |
| Is there a recovery plan when offsets are already deleted? | Runbook exists, never auto-skips |
| Are leader/replica/membership monitored? | `stream_status` and majority-loss alerts |
| Are members placed across independent failure domains? | HA placement reviewed |
| Is the difference between stream confirm and quorum `fsync` understood? | Explicit durability requirements |
| Are publisher confirm timeouts (`UNKNOWN`) handled? | Outbox, stable IDs, and safe retries |
| Does native producer dedup use strictly increasing IDs? | Single sequence owner; gap/out-of-order tests |
| Are in-flight writes/readers and backpressure bounded? | Bounded buffers/workers |
| Is AMQP header/annotation interoperability tested? | Schema contract tests |
| Is there a durable error/retry lane replacing stream DLX? | Durable queue/store + triage owner |
| Are poison records prevented from causing hot loops? | Max attempts/backoff/terminal policy |
| Are version/ordering guards used for async processing? | Aggregate version and gap buffer |
| Is a super stream planned if single-stream throughput is insufficient? | Stable partition key and per-partition checkpoints |
| Is unnecessary super stream complexity avoided? | Benchmarked before partitioning |
| Are SAC/failover semantics defined if used? | Stable group name and restart tests |
| Are `BROKER_CONFIRMED` and `BUSINESS_PROCESSED` separated? | Independent metrics and statuses |
| Are exchange bindings and `mandatory` returns verified? | Topology contracts and deployment checks |
| Are page cache, disk IO, and replication network monitored? | Dashboards and capacity SLOs |
| Is it known that Management record counts can skew due to tracking metadata? | Separate source/event counters |
| Are least privilege, vhost isolation, and TLS enforced? | RBAC/security/config review |
| Is PII inside streams compliant with retention/erasure policies? | Retention/deletion/audit policy |
| Are rolling deploys and consumer-name migrations tested? | Resume/rebuild decision and rollback |
| Is there a lossless migration plan from old queues? | Dual-route/backfill from DB/outbox/archive |
| Are unit/integration/chaos tests covering crashes + replays? | Evidence of zero lost or doubled business effects |
| Are retention-gap and disk-pressure runbooks ready? | Owners, escalation, and recovery steps |

### Pull-Request Review Questions for a New Stream Reader

When a reviewer sees a reader using `OffsetSpecification.first()` or `x-stream-offset="next"`, ask:

1. **Is this an initial replay, resumed processing, or new-events-only?** Does the attach point match intent?
2. **Where is the checkpoint stored**, and under which consumer name and partition?
3. **If the DB commit succeeds but the checkpoint is lost**, is the handler idempotent?
4. **If a record fails**, what holds it? Is there a durable error case or does it just log and skip?
5. **If lag exceeds retention**, does the app detect and raise an error or silently skip history?
6. **If event versions arrive out of order**, does the projection enforce conditional updates?
7. **If native named producer dedup is enabled**, do publishing IDs have a strictly monotonic owner?
8. **If the stream loses quorum or disk fills up**, does the publisher have backpressure/an outbox?
9. **If the reader replays during a deploy**, could it re-invoke payment or email APIs?
10. **Are there end-to-end verification metrics** from event source to committed business state?

If these cannot be answered yet, a stream-based pipeline should not be labeled as having reliable replay and recovery.

## 30. Summary

**A RabbitMQ stream is an append-only event log, not a traditional work queue.** Producers append records; the broker assigns offsets per stream/partition; multiple consumers can read the same records from independent positions; reading/ACKing **never deletes history**, while **segment-based age/byte retention** governs what remains replayable.

**Classic/quorum queues** fit when distributing tasks across workers, ACKing to complete messages, TTL/retries, DLX/poison handling, and tracking one business operation per work lifecycle. **Streams** fit replay, auditing, rebuilding projections, large fan-out, high throughput, and historical backlogs. They **complement** rather than replace each other: many systems use streams to distribute **facts** and quorum queues to coordinate **commands**.

In Java/Spring code, distinguish **AMQP 0-9-1 stream queue access** (`x-queue-type=stream`, `x-stream-offset`, `basicQos/basicAck` credits) from the **native RabbitMQ Stream protocol** (`Environment`, `Producer`, `Consumer`, `OffsetSpecification`, offset tracking, producer dedup). Native broker-side deduplication requires a **named producer + monotonically increasing publishing IDs** and is not triggered automatically by `messageId`.

**Three constraints govern correctness:** (1) retention can delete records before slow readers catch up; (2) replay can duplicate side effects without idempotency and properly ordered checkpoints; (3) stream publisher confirms, replication, and disk persistence have a different fault model than quorum queue `fsync` confirms. Solid designs therefore combine **retention SLOs, committed offsets, durable error lanes, producer outboxes, consumer inboxes, business version guards, metrics, and archive/recovery plans**.

The right metric is not "how many messages are in the stream," but **whether every reader has processed every required offset without losing records to retention gaps or duplicating business side effects on replay**.

### Official References

- [RabbitMQ – Streams and Superstreams](https://www.rabbitmq.com/docs/streams): append-only log, non-destructive consuming, offset arguments, retention, replication, and super streams.
- [RabbitMQ – Stream Core vs Stream Plugin](https://www.rabbitmq.com/docs/stream-core-plugin-comparison): differences between AMQP 0-9-1 and native protocol for offset tracking, publishing dedup, and batching.
- [RabbitMQ – Stream Plugin](https://www.rabbitmq.com/docs/stream): stream listener/port, native protocol, TLS, advertised host/port.
- [RabbitMQ – Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): leader/replica connections and metadata.
- [RabbitMQ – Stream Filtering](https://www.rabbitmq.com/docs/stream-filtering): server-side filtering and consumption limits.
- [RabbitMQ – Effectively-Once Stream Processing](https://www.rabbitmq.com/docs/stream-effectively-once-processing): combining offsets and publishing IDs, contract limits.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): destructive queue lifecycle, delivery order, and ACK.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publish/consume reliability.
- [RabbitMQ – Reliable Publishing (Java tutorial)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): confirms and failure windows.
- [RabbitMQ – Java Stream Tutorial: Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java-stream): native `Environment`, Producer, Consumer.
- [RabbitMQ – Java Stream Tutorial: Offset Tracking](https://www.rabbitmq.com/tutorials/tutorial-two-java-stream): stored offsets and manual tracking.
- [RabbitMQ – Streams Java Client](https://github.com/rabbitmq/rabbitmq-stream-java-client): client implementation/API.
- [Spring AMQP – Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): `RabbitStreamTemplate`, `StreamListenerContainer`, native listeners.
- [RabbitMQ – Networking](https://www.rabbitmq.com/docs/networking): cluster/node ports and stream protocol network requirements.
- [RabbitMQ – Monitoring](https://www.rabbitmq.com/docs/monitoring): metrics, resources, alerts.
- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms and pressure.
- [RabbitMQ – Data Safety / Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): comparing replication and durability with work queues.
