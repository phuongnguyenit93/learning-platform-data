# Event Identity, Ordering, and Key/Partition Ordering Scope

In a distributed NoSQL application, data is often replicated via **events** and **Change Data Capture (CDC)**. An order transitions from `PENDING` to `CONFIRMED`; payment, inventory, search, and notification services may consume the event to update their respective state. Yet what happens if the network drops an ACK, an event is redelivered, two workers process concurrently, or two records sit in two different partitions?

Consider:

~~~text
Order O-100:
    OrderCreated (seq 40)
    OrderConfirmed (seq 41)
    OrderCanceled (seq 42)

Order O-200:
    OrderCreated (seq 7)
    OrderConfirmed (seq 8)
~~~

The consumer for O-100 needs to know that `Canceled` follows `Confirmed` in the history of the **same order**. However, do `OrderConfirmed(O-200)` and `OrderCanceled(O-100)` require a strict global order? If the two orders reside on different partitions, multiple brokers/consumers can observe them in different interleavings and still satisfy the **per-order ordering** contract.

At the same time, an event may be replayed if a publisher crashes after the broker already appended it, or if a consumer crashes after updating a read model before ACKing its read position. To handle this properly, you must clearly separate **event identity** from **intent identity**, **aggregate version**, **event sequence**, **offset**, **source change token**, and **partition key**.

This lesson belongs to the **Events and CDC** chapter of the **NoSQL Database** module, moving from the foundations of identity, ordering, and guarantee scopes to outbox/CDC design, partitioning, replay, idempotent consumers, Java code, and real-world scenarios.

> **Central principle:** No single offset number, timestamp, or UUID inherently represents causal ordering across all data in an entire system. Every ordering promise must specify **key, stream, partition, sequence authority, commit point, consumer behavior, and error-handling strategy**.

## 1. Business Events and CDC Records Are Not the Same

A **domain event** expresses a business fact:

~~~json
{
  "eventType": "OrderConfirmed",
  "orderId": "O-100",
  "confirmedAt": "2026-11-14T09:00:00Z"
}
~~~

A **CDC change record** expresses a storage mutation:

~~~json
{
  "operation": "UPDATE",
  "source": "orders",
  "documentKey": "tenant-A/O-100",
  "updatedFields": {
    "status": "CONFIRMED",
    "version": 41
  }
}
~~~

Confirming an Order may modify Order, write to Outbox, and update audit records, producing multiple raw changes. Conversely, an update `status=CONFIRMED` could come from a migration/repair and does not prove on its own that a new confirmation command was accepted by the business.

### 1.1. Three Layers of an Event Pipeline

| Layer | Characteristics | Suitable consumers |
|---|---|---|
| Domain event | Carries business meaning within a bounded context | Domain workflows, aggregates |
| Integration event | Stable schema/contract across services | Downstream services |
| Raw CDC record | Physical change per database API | Sync, projections, replication, connectors |

An **integration event** can be generated from a transactional outbox and emitted via CDC; consumers do not necessarily need to understand BSON, native stream metadata, or transaction internals.

### 1.2. Do Not Infer Domain Intent from Every Field Change

`available=8` in Inventory does not say whether that was `StockReserved`, `StockReturned`, or an admin correction. If the business needs to distinguish them, persist an explicit meaningful event in the source/outbox instead of guessing from the diff between two snapshots.

### 1.3. Raw CDC Order and Domain Order Do Not Always Match

A single transaction may contain multiple updates; connectors have batching, retries, and partitions. Define the scope within which the engine/connector guarantees ordering and map it onto the business stream.

## 2. Identifiers Must Not Be Used Interchangeably

| Field | Identifies | Scope questions |
|---|---|---|
| `eventId` | A logical event | Unique within which namespace? |
| `commandId` | A business intent | How many events does one command produce? |
| `aggregateId` | An entity | Is it scoped by tenant/type? |
| `aggregateType` | Aggregate kind | `Order`, `InventoryItem`, `Payment` |
| `tenantId` | Customer data scope | Is it authenticated/authorized? |
| `partitionKey` | Routing decision input | Is it immutable across updates? |
| `partitionId` | Log/stream partition | Can it change during resharding/repartitioning? |
| `offset` | Position inside a partition log | Never compare across partitions |
| `eventSequence` | Event order within a stream | Who issues it; is it contiguous? |
| `aggregateVersion` | State version of an aggregate | One or multiple events per version? |
| `sourceTransactionId` | Group of changes in one source transaction | What scope and retention? |
| `resumeToken` | CDC continuation position | Opaque and source/API-specific |
| `correlationId` | Chain of processing for one business request | Not an event order on its own |
| `causationId` | Event/command that triggered this event | Useful for building causal graphs |
| `schemaVersion` | Event payload encoding version | Not the source revision |
| `occurredAt` | Timestamp per clock policy | Does not prove global order |

### 2.1. Why Is `eventId` Not `aggregateId`?

Order O-100 can emit `Created`, `Confirmed`, and `Canceled`; if every event had ID O-100, a consumer deduplicating by ID would drop valid transitions.

### 2.2. Why Is `eventId` Not `commandId`?

One checkout command may produce `OrderConfirmed`, `InvoiceRequested`, and `OutboxNotificationRequested`. They share the same `commandId`, yet they are **different events**.

### 2.3. Why Is `eventId` Not an Offset?

Offset 42 can exist simultaneously on partition 0 and partition 1. After a rebootstrap/migration, the same logical event can also be republished at a new transport position.

### 2.4. Why Is `schemaVersion` Not `aggregateVersion`?

Changing an event schema from v1 to v2 does not mean the Order state incremented by one version. The two dimensions must be managed separately.

## 3. Designing a Durable Event Envelope

An illustrative envelope:

~~~json
{
  "eventId": "evt-8d91",
  "eventType": "OrderConfirmed",
  "eventSchemaVersion": 2,
  "tenantId": "tenant-A",
  "aggregateType": "Order",
  "aggregateId": "O-100",
  "eventSequence": 41,
  "aggregateVersion": 17,
  "partitionKey": "tenant-A|Order|O-100",
  "commandId": "cmd-confirm-100",
  "correlationId": "checkout-900",
  "causationId": "evt-order-created-100",
  "occurredAt": "2026-11-14T09:00:00Z",
  "payload": {
    "status": "CONFIRMED",
    "totalMinor": 250000,
    "currency": "VND"
  }
}
~~~

This is a **custom-designed contract**, not the default format of Kafka, Redis Streams, or MongoDB. The `partitionKey` field inside JSON is only metadata; when publishing, the broker client must actually supply the corresponding key.

### 3.1. `eventSequence` Can Differ from `aggregateVersion`

A single state mutation can emit multiple integration events. Aggregate version 17 may emit event sequences 41 and 42; do not conflate the two fields unless the design strictly guarantees one event per version.

### 3.2. Identifiers Must Be Created Once

Publisher retries **must not generate a new eventId**. A stable event ID should be persisted in the outbox/source event record so the exact same payload/schema can be re-emitted when ACKs are lost.

### 3.3. Time Is Not Proof of Causality

`occurredAt` may come from a JVM clock, `publishedAt` may lag by minutes, and a consumer may receive late due to backlogs. Use timestamps for observability and business deadlines, never to conclude one event is causally after another solely from milliseconds.

### 3.4. Do Not Use a Payload Hash as Event Identity

Two users can both submit `status=ACTIVE` with identical payloads but distinct commands. Hashing also depends on canonical serialization, nested key ordering, and representation. Deduplicate by stable ID, not payload equality.

## 4. One Command, Multiple Attempts, and Multiple Events

~~~mermaid
flowchart TD
    USER["User clicks Confirm"] --> CMD["Command cmd-77"]
    CMD --> REQ1["HTTP attempt 1"]
    CMD --> REQ2["HTTP retry 2"]
    REQ1 --> TX["Source transaction commit"]
    REQ2 --> RES["Resolve command outcome"]
    TX --> E1["Event evt-101: OrderConfirmed"]
    TX --> E2["Event evt-102: InvoiceRequested"]
    E1 --> SEND1["Broker send attempt A"]
    E1 --> SEND2["Broker retry B"]
~~~

### 4.1. `commandId` Preserves Intent Across Retries

If the first request commits but the ACK is lost, a subsequent request with the same `commandId` must not apply the mutation a second time. Reusing the same `commandId` with a different payload should be treated as an idempotency mismatch.

### 4.2. `eventId` Preserves the Event Across Publish Retries

Once event `evt-101` is created, two publish attempts remain `evt-101`. Consumers can receive two copies and eliminate the duplicate without dropping a new event.

### 4.3. Trace IDs Are Not Business IDs

Each network attempt may receive a new requestId/traceId. They serve observability; never substitute them for `commandId` or `eventId`.

### 4.4. Causation Links Steps Together

`PaymentAuthorized` can record `causationId=OrderConfirmed.eventId`. This is an edge in a causal graph; it does not turn all events sharing a `correlationId` into a totally ordered log.

## 5. Every ID Has Its Own Uniqueness Scope

A properly generated UUID/ULID has negligible collision probability, yet **lexicographic order of IDs** is not commit order. A timestamp-prefixed ID does not reflect transaction ordering across two clock-skewed regions.

### 5.1. Event Namespace

Deduplication keys can be `(producerNamespace,eventId)` or `(tenantId,eventId)` per contract. Never assume a short string like `"42"` is system-wide unique.

### 5.2. Aggregate Identity

Entities should be identified by `(tenantId,aggregateType,aggregateId)` if IDs are only unique per tenant. The same `O-100` in different tenants does not belong to the same stream.

### 5.3. Transport Identity

Kafka-like positions require `(topic,partition,offset)`; DynamoDB Streams requires stream/shard/sequence scope; Redis requires stream key + entry ID. Never drop scope fields when storing checkpoints.

### 5.4. Opaque Resume Tokens

Do not parse a CDC resume token to extract date/time, business version, or durable ID when the provider only guarantees it as a bookmark.

### 5.5. Stable IDs May Need Longer Retention Than Transport

After the broker deletes logs due to retention, the application may still need `eventId`/command ledgers for audits and defending against late retries. Define separate retention for identities, payloads, inboxes, and outboxes.

## 6. “Ordering” Exists at Multiple Points

A pipeline typically involves:

1. **Business decision order** at the service receiving commands.
2. **Source commit order** in the authoritative database.
3. **CDC observation order** at the connector.
4. **Publication order** when the publisher sends.
5. **Broker append order** inside a partition log.
6. **Delivery order** to the consumer.
7. **Processing start order** when workers begin.
8. **Effect commit order** at the target projection/DB.
9. **Visibility order** observed by users.

### 6.1. Orders Can Diverge

~~~text
Source commits:
    O-100 seq 41
    O-100 seq 42

Publisher:
    worker A delayed publishing 41
    worker B publishes 42

Broker:
    append 42, then 41
~~~

If the publisher does not protect per-key sequence, true source commit order **is not automatically preserved** in the broker.

### 6.2. In-Order Delivery Can Still Apply Out of Order

~~~text
Consumer receives seq 41, then 42.
Worker 41 waits 100 ms.
Worker 42 commits in 5 ms.
Worker 41 commits later and overwrites 42.
~~~

The application must enforce per-key serial processing or an atomic version/sequence guard at the sink.

### 6.3. User-Observed Order Is Another Concern

An eventual read model may still show state 41 while the source is at version 42. Broker lag=0 does not prove all clients see the new state if caches/separate projections are stale.

## 7. Partial Order, Causality, and Global Total Order

Let \(a \rightarrow b\) denote the **happens-before** relation: `a` is a causal predecessor of `b`. This relation arises from order within a single process, message send–receive pairs, or transitivity.

~~~text
Order O-100 Confirmed --> Order O-100 Shipped

Order O-200 Confirmed

No causal proof exists that O-200 Confirmed occurred
before or after O-100 Shipped.
~~~

### 7.1. Concurrency in Distributed Systems

Two events separated by minutes of wall-clock time can still be causally unrelated if producers are independent, partitioned, and have exchanged no context.

### 7.2. Total Order Is Chosen or Certified

A single sequencer or ordered consensus log can order all entries within a scope. However, enforcing such a total order incurs coordination cost, latency, and throughput bottlenecks.

### 7.3. Logical Clocks Do Not Cover Every Scope

Lamport clocks satisfy \(a\rightarrow b\Rightarrow L(a)<L(b)\); the converse does not hold. Hybrid logical clocks can keep ordering close to wall-clock time, yet still do not turn arbitrary ID/timestamp pairs into causal proof.

### 7.4. Never Sort Timestamps to Rewrite History

Two regions have clock skew; a causally earlier event carries a larger timestamp than a later event. Sorting by `occurredAt` can invert order; sorting by receive time also depends on network lag.

## 8. Partition Key, Partition, and Stream

The **aggregate key** identifies an entity's history stream. The **partition key** determines where records are written/read. A **partition** is the unit of ordering/storage in the broker or database.

~~~text
Topic orders.events:
    P0: offset 10, 11, 12...
    P1: offset 10, 11, 12...
    P2: offset 10, 11, 12...

hash(tenant-A|Order|O-100) -> P1
hash(tenant-A|Order|O-200) -> P2
~~~

The hash function here is illustrative; it does not claim any SDK uses this exact algorithm.

### 8.1. Per-Key Ordering

If all events for O-100 route to one ordered partition, the publisher sends them in order, and the consumer processes/commits them in order, the system can maintain **per-Order ordering**.

### 8.2. Per-Partition Ordering

A single append-only log in a partition generally has ordered offsets, even across multiple keys. However, consumers can parallelize and break apply order without coordination.

### 8.3. Per-Topic Is Not Globally Ordered by Default

A topic with multiple partitions has multiple independent sequences. There is no topic-wide total offset without a dedicated protocol.

### 8.4. Source Partitions Differ from Broker Partitions

Cosmos logical partitions, DynamoDB stream shards, MongoDB shards, Kafka partitions, and Cassandra partition keys are not a single unified concept. Each system's ordering scope must be verified against its API/version/topology.

## 9. Two-Partition Example: Offsets Are Not Comparable

~~~text
P0:
    offset 100 -> O-100 seq 41
    offset 101 -> O-100 seq 42

P1:
    offset 100 -> O-200 seq 7
    offset 101 -> O-200 seq 8
~~~

`P0:101` and `P1:100` cannot be compared by offset. One consumer might observe O-100:41, O-200:7, O-100:42, O-200:8; another sees O-200:7, O-200:8, O-100:41, O-100:42. Both are valid as long as each Order preserves its internal order.

### 9.1. Offsets Are Not aggregateVersion

Offset 102 in P0 might belong to O-999; it does not mean O-100 incremented `eventSequence` from 101 to 102.

### 9.2. A Single Partition for the Whole Topic Has Trade-Offs

Funneling all events into P0 creates a total append order in the log, yet reduces parallelism, creates a hot partition, and still does not guarantee the source published in proper business order.

### 9.3. Do Not Demand Global Order When the Business Does Not Need It

An app with 10 million Orders usually only needs each Order to have a valid history. Total order across unrelated Orders adds coordination overhead without proportional value.

## 10. Choosing a Partition Key from Aggregate Identity

A clear key:

~~~text
partitionKey = encode(tenantId, aggregateType, aggregateId)
~~~

### 10.1. Do Not Partition by Random eventId

`OrderCreated` and `OrderConfirmed` for the same O-100 have different eventIds and can land on two different partitions, breaking per-Order ordering.

### 10.2. Do Not Partition by a Mutable Field

If the key uses `status`, an Order moving from `PENDING` to `CONFIRMED` and `CANCELED` switches partitions right when ordering matters most.

### 10.3. Tenant Scope and Collisions

O-100 in tenant A and tenant B must be distinct logical aggregate streams. Concatenated string encodings need escaping/length-prefixing to avoid delimiter ambiguity.

### 10.4. Hot Keys vs. Hot Tenants

Keying solely by `tenantId` concentrates a whale tenant onto a single partition. Keying by `(tenantId,orderId)` balances load better, yet **changes the guarantee** from tenant-wide ordering to per-order ordering.

### 10.5. Sequence Authority Is Still Mandatory

Routing the same key to the same partition does not automatically give two concurrent source writers correct versions. The source must enforce CAS, transactions, or an authoritative append protocol.

## 11. Two Concurrent Writers and Event Sequences

Two instances both read Order version 40 and attempt transitions:

~~~text
Writer A: confirm, propose event seq=41.
Writer B: cancel, propose event seq=41.
~~~

If each worker increments a counter from a stale snapshot, both can write two events with the same sequence.

### 11.1. Atomic Conditional Write

~~~text
IF order.version=40 AND status=PENDING:
    order.status=CONFIRMED
    order.version=41
    insert outbox(eventId=evt-A, eventSeq=41)
COMMIT in supported transaction boundary
~~~

Writer B must re-read/revalidate or return a business conflict per contract. Do not try to “fix” this by sorting broker timestamps.

### 11.2. One Aggregate Version May Produce Multiple Events

If a single update emits events 41 and 42, allocate distinct **eventSequence** values or an intra-commit ordinal to define order. Never set both to `seq=41` and expect consumers to figure it out.

### 11.3. Sequences May Have Gaps Due to Rollbacks

If sequences are allocated before commit from a separate counter, aborted transactions leave gaps. If consumers require contiguous numbers, sequence allocation must support that; otherwise explicitly document that gaps are allowed.

### 11.4. Do Not Trust Client-Supplied Sequences

An offline mobile client might send `eventSequence=9999`; the authority must validate/translate it per protocol. Sequences are not arbitrary self-declared metadata when deciding state.

## 12. Transactional Outbox Keeps State and Events Together

Two independent calls:

~~~text
1. Update Order in NoSQL.
2. Publish OrderConfirmed to broker.
~~~

leave a failure window if a crash happens between the two steps.

### 12.1. Pattern Correct in Intent

~~~mermaid
sequenceDiagram
    participant API as Application
    participant DB as NoSQL Source
    participant PUB as Outbox Publisher
    participant LOG as Event Broker
    API->>DB: Validate Order, write state + outbox together
    DB-->>API: Source commit ACK
    PUB->>DB: Read persisted outbox entry
    PUB->>LOG: Publish eventId with aggregate key
    LOG-->>PUB: Broker ACK
    PUB->>DB: Persist sent/checkpoint marker
~~~

### 12.2. Atomicity Scope Must Be Real

Some NoSQL databases support multi-record transactions within a specific scope, while others are primarily atomic per item/partition. If Order and outbox sit in two partitions lacking cross-partition transactions, calling two writes an atomic outbox just because they sit in the same Java method is wrong.

### 12.3. Stable eventId in the Outbox

The source commit stores eventId, partition key, sequence, and payload/schema version. Publisher retries read the **same record**, never generating a new ID inside `send()`.

### 12.4. Mark-as-Sent Does Not Prove Exactly-Once

The broker appends successfully, then the ACK is lost; the publisher has not marked it sent, so it resends. Consumers must be idempotent or have an exactly-once protocol within a **proven scope**.

### 12.5. Publisher Concurrency Can Invert Order

Two pollers read seq 41 and 42 of the same Order; poller 42 sends first. You need per-key ordered dispatch/leases, sequence barriers, or consumer guards.

## 13. CDC Records, Source Log Positions, and Resume Tokens

CDC can read commit logs, change streams, write-ahead logs, or change feeds. The connector persists a **source position**:

~~~text
sourceCheckpoint = (resource, stream/shard identity, token/position)
~~~

### 13.1. Checkpoints for Restarts

If the connector crashes, checkpoints enable resuming. Saving a checkpoint before a durable downstream ACK risks skipping events; saving after ACK can produce duplicates on a crash in between.

### 13.2. Resume Tokens Are Not Business eventIds by Default

Tokens resume a stream per API. They may depend on resource, stream generation, and retention. Never parse them to derive globally ordered business event IDs.

### 13.3. Raw CDC Can Emit Multiple Records for One Business Operation

Confirming an Order updates Order, Inventory, and Outbox; the source may emit multiple changes. Consumers must understand domain contracts or transaction grouping to derive meaningful events.

### 13.4. One Source Transaction Does Not Create Atomic Views Across All Downstream Partitions

A DB atomically commits multiple items, yet the CDC translator routes changes across multiple partitions. A consumer on partition A may finish updating before B. If a coordinated multi-entity snapshot is needed, design an additional protocol.

### 13.5. CDC Retention Is Bounded

A connector stopped longer than the change history window may be unable to resume. Set alerts, rebootstrap snapshots, and reconcile instead of silently skipping gaps.

## 14. Kafka: Ordering Is Tied to Partitions

A Kafka-like topic consists of multiple partitions, each with its own offset sequence:

~~~text
orders.events:
  partition 0: offset 0, 1, 2...
  partition 1: offset 0, 1, 2...
  partition 2: offset 0, 1, 2...
~~~

### 14.1. Key Routing

Producers use a stable key `(tenantId,Order,orderId)` so events for the same Order land on the same partition under the active partitioner. If the publisher sends in order and consumers apply with guards, per-key ordering is preserved.

### 14.2. Idempotent Producer Does Not Guarantee End-to-End Exactly-Once

Producers/brokers have protocols preventing retry duplicates within a defined scope. They do not automatically create an atomic transaction across Order NoSQL, Kafka logs, a consumer Redis projection, and an email gateway.

### 14.3. Consumer Group Rebalances

A partition can move from an old worker to a new worker. If the old worker is mid-processing, you need offset commits/ownership fencing and idempotency; never use consumer instance IDs as stream identity.

### 14.4. In-Flight Sends and Retries

Producer sends seq 41 then 42, and 41 hits a retry; ordering guarantees depend on client configuration/idempotence/protocol. Never assume calling `send()` first guarantees the broker always appends it first under every configuration.

### 14.5. Partition Count Changes

A hash partitioner tied to partition count can map the same key to a different partition when partitions increase. Plan barriers/drains/cutovers when strict per-key order must survive topology changes.

## 15. Java Kafka Producer: Sending with Stable Keys and IDs

Java example with the Kafka client API:

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;

public record OutboxEntry(
    String eventId,
    String aggregateKey,
    String jsonEnvelope
) {}

public final class OutboxPublisher {
    private final KafkaProducer<String, String> producer;

    public OutboxPublisher(KafkaProducer<String, String> producer) {
        this.producer = producer;
    }

    public void publish(OutboxEntry entry) {
        var record = new ProducerRecord<String, String>(
            "orders.events",
            entry.aggregateKey(),
            entry.jsonEnvelope()
        );
        record.headers().add(
            "event-id",
            entry.eventId().getBytes(StandardCharsets.UTF_8)
        );

        producer.send(record, (metadata, exception) -> {
            if (exception != null) {
                scheduleDurableRetry(entry.eventId(), exception);
            } else {
                recordAcknowledgement(
                    entry.eventId(),
                    metadata.partition(),
                    metadata.offset()
                );
            }
        });
    }

    private void scheduleDurableRetry(String id, Exception error) {
        // Application-specific durable dispatch state.
    }

    private void recordAcknowledgement(
        String id, int partition, long offset
    ) {
        // Application-specific checkpoint/outbox transition.
    }
}
~~~

### 15.1. Key Point in the Example

`eventId` comes from the outbox, never regenerated on each retry. The Kafka key follows the aggregate, not the `eventId`.

### 15.2. What This Example Does Not Yet Guarantee

It lacks a durable retry worker, broker configuration, transactional producer, sender ordering, deadlines/backpressure, poison event handling, and graceful shutdown. It illustrates the identity/publishing boundary, not a production library.

### 15.3. Commit Offsets Are Not Enough for Target Applications

Producers receive a broker offset upon append; consumers must store progress of **projection effects** separately—never infer from a broker ACK that all consumers have processed it.

## 16. MongoDB Change Streams and Resume Tokens

MongoDB change streams monitor changes on a supported resource/scope and provide a resume token for continuing reads.

### 16.1. Tokens Are Opaque

Do not parse a change event `_id` to extract a global sequence, causality, or domain `eventId`. The API only guarantees token semantics per documented stream behavior.

### 16.2. Change Stream Order vs. Downstream Order

A stream may guarantee change ordering within its scope, yet when a connector publishes to a multi-partition broker or parallel consumers run, end-to-end apply order can differ.

### 16.3. Full Document Lookups

If a connector fetches the full document for an update, understand lookup policy/snapshot semantics; the document may have mutated again by lookup time. Never treat it as an exact post-image of the event unless the API guarantees it.

### 16.4. Change Events Are Not Necessarily Domain Events

A `status=CONFIRMED` update from a migration is not automatically a valid confirmation command. Put domain meaning in an outbox or a translator with business context.

### 16.5. Resumability Is Not Eternal

Oplog/history retention or topology/resource changes can render old tokens unusable. Connectors need rebootstrapping, version reconciliation, and idempotent replay.

## 17. DynamoDB Streams: Shard Scope

DynamoDB Streams organizes changes with stream/shard and sequence number/iterator semantics. They support checkpointing and event processing within their respective scopes.

### 17.1. Never Compare Sequence Numbers Across Shards

Sequences in shard A and shard B do not belong to a common total-order scale across all items. Checkpoints require stream identity, shard ID, and position per API.

### 17.2. Ordering for the Same Item

DynamoDB offers specific guarantees for changes to the same item; read the exact scope and stream view mode of your API/SDK. Never extrapolate to global ordering across the whole table or regions.

### 17.3. Shard Lifecycle

Shards close and stream ownership shifts. Consumers must manage parent/child shard dependencies and checkpoint per API, not rely on a single table-wide `lastSequence` variable.

### 17.4. Stream View Types

`KEYS_ONLY`, `NEW_IMAGE`, `OLD_IMAGE`, and `NEW_AND_OLD_IMAGES` expose different payloads. A keys-only stream is insufficient to build full domain events if the source does not record intent.

### 17.5. Retention/Recovery

The stream is a finite-retention change source, not an unbounded immutable archive. Pausing a consumer too long may require a snapshot/reconciliation.

## 18. Cosmos DB Change Feed and Logical Partitions

Cosmos DB for NoSQL offers a change feed with specific modes, ordering, and retention semantics. The **logical partition key** is typically the critical scope for local transactions and change ordering.

### 18.1. Ordering by Logical Partition

If a deployment/mode guarantees update order within one logical partition, do not extend that assumption across all logical partitions or regions. Verify API version/mode.

### 18.2. Mode Governs Delete Semantics

Change feed modes differ in how they represent inserts/updates/deletes and retained versions. If a consumer needs to sync deletions, do not rely on a mode that does not surface delete records as expected.

### 18.3. Lease Processors

Workers own feed ranges via leases/checkpoints; rebalances can reassign workers. Consumer state must be idempotent and never use worker identity as a sequence.

### 18.4. Cross-Region

In multi-writer deployments, conflict resolution/replication semantics can alter observed history. A late-arriving event is not necessarily causally after an earlier-arriving one.

### 18.5. Outbox Within Transaction Scope

If the domain mutation and outbox item live in the same supported logical partition transaction, you can build atomic intent; across partitions, use another architecture rather than two back-to-back writes.

## 19. Redis Streams: Entry IDs Differ from Logical Event IDs

Redis Streams has entry IDs and consumer groups:

~~~text
XADD orders:events * eventId evt-101 orderId O-100 type Confirmed
XREADGROUP GROUP projection worker-A COUNT 10 STREAMS orders:events >
~~~

These commands illustrate syntax and usage only; they omit group creation, ACKs, retries, and error handling.

### 19.1. Stream Entry IDs

The ID represents an entry inside **one stream** per Redis rules. Do not use it as a globally unique domain event ID across multiple streams.

### 19.2. Publication Retries Can Create New Entries

If a publisher re-runs `XADD` for the same logical event after an ACK loss, a different stream entry ID is generated. A stable `eventId` in the fields lets consumers deduplicate.

### 19.3. Consumer Groups and PEL

The Pending Entries List tracks delivered/unACKed entries. Worker crashes can cause redelivery/claiming. Consumers must not treat every delivery as a brand-new business event.

### 19.4. An Ordered Stream Can Still Have Inverted Consumer Effects

Multiple group workers processing in parallel can commit higher offsets before lower ones. Enforce per-key sequence guards or serial processing.

### 19.5. Retention, Trimming, and Memory

Redis Stream trimming/TTL/persistence/replication follow configured policies. Never place streams holding un-replayed financial commands in an arbitrary cache-eviction domain and assume events always remain for replay.

## 20. Cassandra/ScyllaDB CDC and Local Log Ordering

CDC in Cassandra/ScyllaDB has implementations built on commitlogs/segments/streams depending on product and version. A local position on one node is not automatically a global commit order across the cluster.

### 20.1. Node-Local Does Not Equal Cluster-Global

Multiple replicas, coordinators, and partitions can receive mutations via different paths. To give an aggregate a meaningful event sequence, the source application must assign sequences/identities via an authoritative protocol.

### 20.2. Partitioning by Primary Key

A partition key provides access locality, yet does not prove all CDC records across multiple nodes share a global total order for the whole dataset.

### 20.3. TTL, Tombstones, and Deletions

Physical compaction is not automatically a business `EntityDeleted` event. To emit deletion integration events, understand CDC/deletion semantics, retention, and replica repairs.

### 20.4. Multi-Replica Observations

Some pipelines observe mutations across multiple sources/replicas. Do not count raw records as business operations without deduplicating by mutation/domain identity.

## 21. Comparing Ordering Scopes

| Source | Ordering position / unit | Do not assume |
|---|---|---|
| Kafka-like broker | Topic partition + offset | Total order across all partitions |
| Redis Stream | Stream key + entry ID | Total order across streams |
| DynamoDB Streams | Stream/shard sequence and per-item rules | A single table-wide sequence number |
| Cosmos DB change feed | Logical partition/range and feed mode | Unconditional cross-region/global ordering |
| MongoDB change stream | Stream scope + opaque resume token | Token is a shared business eventId |
| Cassandra/Scylla CDC | Node/segment/partition scope per implementation | Local log offset is global history |
| Transactional outbox | Aggregate key + source-assigned sequence | Publisher preserves order without coordination |
| Event store per aggregate | Expected stream revision | Ordering across aggregates |

Exact guarantees depend on API/version/configuration/topology; this table summarizes scopes to check, not a substitute for product documentation.

## 22. Java: SDK-Independent Domain Event Envelope

Java 17+ example with Jackson `JsonNode`:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import java.time.Instant;

public record IntegrationEvent(
    String eventId,
    String tenantId,
    String aggregateType,
    String aggregateId,
    long eventSequence,
    long aggregateVersion,
    String eventType,
    int schemaVersion,
    String commandId,
    String correlationId,
    String causationId,
    Instant occurredAt,
    JsonNode payload
) {
    public IntegrationEvent {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId required");
        }
        if (tenantId == null || tenantId.isBlank()
                || aggregateType == null || aggregateType.isBlank()
                || aggregateId == null || aggregateId.isBlank()) {
            throw new IllegalArgumentException("identity required");
        }
        if (eventSequence < 1 || aggregateVersion < 0
                || schemaVersion < 1) {
            throw new IllegalArgumentException("invalid version");
        }
        if (payload == null || !payload.isObject()) {
            throw new IllegalArgumentException("object payload required");
        }
        payload = payload.deepCopy();
    }

    public String partitionKey() {
        // Example only: production should use collision-safe encoding.
        return tenantId + "|" + aggregateType + "|" + aggregateId;
    }

    @Override public JsonNode payload() {
        return payload.deepCopy();
    }
}
~~~

### 22.1. DTO Validation Does Not Issue Sequences

`eventSequence > 0` is purely input validation. Sequences must be **atomically assigned by the source/event store within the proper stream scope**; a DTO creates no ordering guarantee by itself.

### 22.2. Immutable Payloads

Jackson `JsonNode` has mutable implementations; use `deepCopy()` to prevent post-construction mutation. Production requires schema validation and canonical serialized bytes if hashes/signatures depend on the payload.

### 22.3. Key Encoding

Concatenating with `|` is purely for readability. In production, encode with escaping/length-prefixing because `tenantId`/`aggregateId` may contain delimiters.

### 22.4. Tenant Authorization

Do not blindly trust a `tenantId` field populated by an arbitrary producer/client. Broker ACLs, producer identity, API authorization, and data residency are responsibilities independent of the event model.

## 23. At-Least-Once Delivery and Idempotent Consumers

Typical timeline:

~~~text
1. Consumer receives eventId=evt-42.
2. Consumer writes projection successfully.
3. Consumer crashes before broker offset ACK.
4. Broker redelivers evt-42.
5. Consumer must not apply the effect a second time.
~~~

### 23.1. Deduplicate Events by Stable Identity

Use `(consumerName, producerNamespace, eventId)` or an appropriate scope. Never rely solely on an event payload hash or transport delivery ID.

### 23.2. Deduplication and Effects Must Be Consistent

~~~text
BEGIN supported atomic boundary
    IF inbox contains eventId:
        COMMIT; return DUPLICATE
    validate schema, aggregate, sequence
    update projection
    insert processed-event entry
COMMIT
ACK broker/CDC position after commit
~~~

If the projection and inbox live in two independent stores without a shared transaction, design another synchronization/idempotency protocol; do not call two separate writes atomic.

### 23.3. Deduplication Retention

If a stream can replay 90 days while the inbox retains records for only one day, older events can double-apply on replay. Align TTL/retention or use per-aggregate version guards.

### 23.4. External Side Effects

A consumer that sends an email or charges a payment and crashes before ACKing can cause duplicate side effects. Use external idempotency keys, durable outboxes/intents, or compensating workflows; never place irreversible side effects inside callbacks that auto-retry without guards.

### 23.5. ACKing Before Committing Effects Is Dangerous

If the broker offset commits while the sink update fails, the event can be skipped on the next restart. Choose an explicit commit order and design for at-least-once delivery + idempotency.

## 24. Per-Aggregate Sequence Guards: Duplicates and Gaps

Consumer stores `lastAppliedSequence=41` for O-100:

~~~text
incoming seq=42 -> next event; apply.
incoming seq=41 -> old/duplicate; inspect eventId.
incoming seq=44 -> gap, need 42/43 or snapshot rule.
incoming seq=42 with different eventId after applied 42 -> conflict.
~~~

### 24.1. Know Whether Sequences Are Truly Contiguous

If the stream numbers all events while a consumer **filters certain types**, seeing 41 then 44 may be normal. To detect missing events, sequences must be defined for the subset the consumer receives or carry metadata about filtered events.

### 24.2. Receiving an Older Sequence Is Not Always a Duplicate

An event with seq 40 and an unfamiliar `eventId` could be a previously missed event, a conflict, or corrupt data. A latest-state projection may ignore stale events, whereas a financial ledger cannot silently discard transactions.

### 24.3. Same Sequence, Different Identity

If the contract promises unique sequences per aggregate, two different events sharing the same seq is a violation. Never arbitrarily keep the last-arriving payload and drop the other as if it were a retry.

### 24.4. Sequence Gaps Must Not Wait Forever

Buffers must cap count/bytes/age. After a timeout, transition to replay, snapshot rebootstrap, quarantine, or incident handling per retention/domain policy.

### 24.5. Do Not Skip Critical Transitions

Do not apply `OrderShipped` if `OrderPaid` is missing and the reducer requires the Paid state. Jumping via a latest-state snapshot is only valid when the domain permits it and skipping intermediate events is proven not to lose side effects.

## 25. Java: Consumer Apply Outcome Contract

~~~java
public enum ApplyResult {
    APPLIED,
    DUPLICATE_EVENT,
    STALE_SEQUENCE,
    SEQUENCE_GAP,
    CONFLICTING_SEQUENCE,
    UNSUPPORTED_SCHEMA,
    RETRYABLE_STORAGE_FAILURE
}

public interface OrderedProjectionStore {
    // Effect, last sequence and processed event identity must
    // be committed atomically, or use an equivalent safe protocol.
    ApplyResult apply(IntegrationEvent event);
}

public final class OrderedEventHandler {
    private final OrderedProjectionStore store;

    public OrderedEventHandler(OrderedProjectionStore store) {
        this.store = store;
    }

    public ApplyResult handle(IntegrationEvent event) {
        return store.apply(event);
    }
}
~~~

### 25.1. Why Is the Handler So Simple?

The business handler **does not** read `lastSeq` and update state in two separate calls. `OrderedProjectionStore` enforces the atomic guard on `(consumer,tenant,aggregateType,aggregateId)` per the backend contract.

### 25.2. ACK Policy by Outcome

`APPLIED`/`DUPLICATE_EVENT` can be ACKed after commit. `SEQUENCE_GAP` requires waiting/replaying, `UNSUPPORTED_SCHEMA` requires quarantine or upgrading, and `RETRYABLE_STORAGE_FAILURE` requires bounded retries.

### 25.3. Not Every Stale Sequence Can Be Dropped

Event ledgers/accounting must retain all effects. A latest-state cache may only need the newest version. `STALE_SEQUENCE` must be defined by the application rather than auto-dropped across all domains.

### 25.4. Output Events

If a reducer also emits derived events, they need an outbox or transactional stream processing within supported scope. Committing a projection and then publishing a follow-up event independently leaves a failure window.

## 26. Pseudocode for Atomic Sequence-Guarded Apply

~~~text
function apply(event):
    begin supported transaction

    if inbox.contains(consumerName, event.eventId):
        commit
        return DUPLICATE

    state = read aggregateProjection(event.aggregateKey)
    expected = state.lastSequence + 1

    if event.eventSequence > expected:
        abort
        return GAP

    if event.eventSequence < expected:
        abort
        return STALE_OR_CONFLICT

    next = reduce(state, event)
    write projection(next, lastSequence=event.eventSequence)
    insert inbox(event.eventId)
    commit
    return APPLIED
~~~

### 26.1. Not Every NoSQL Database Supports Two-Item Transactions

The inbox and projection may sit in different partitions. If no atomic transaction covers that scope, co-locate metadata in one document/item, use CAS, or use another safe protocol; never slap on a `@Transactional` annotation and ignore database capabilities.

### 26.2. Deterministic Reducers

The same event + prior state must yield the same next state per business rules. Never call a payment gateway or send emails directly inside a pure reducer without idempotency.

### 26.3. Gaps from Filtered Topics

If a consumer only receives a subset, a strict `expected+1` check reports false gaps. Define a per-consumer stream sequence or use monotonic source state versions with updates that tolerate skipped versions.

### 26.4. Deduplication Differs from Ordering

Two events with different IDs at seq 42 and 43 arrive swapped; an inbox alone does not catch the ordering problem. You need both event identity **and** version/sequence guards.

## 27. Late, Duplicate, and Out-of-Order Events: Clear Policies

A consumer receives events `41, 43, 42` for O-100:

~~~text
Receive 41 -> apply.
Receive 43 -> detect gap for 42; buffer/pause.
Receive 42 -> apply.
Resume 43 -> apply.
~~~

### 27.1. Bounded Per-Key Buffers

Set limits on count/bytes/age; avoid keeping an unbounded per-aggregate map and OOMing if an event is permanently lost.

### 27.2. Replay from Source

If the event store supports fetching by aggregate sequence, the consumer can request 42. If CDC only exposes a partition cursor, you may have to rewind the checkpoint or rebootstrap. Never assume every NoSQL store has a “get event by sequence” API.

### 27.3. Pause the Smallest Possible Scope

If ordering is per Order, pause only that key/partition per framework support; do not halt the entire cluster over one aggregate. Note that a Kafka partition is an ordering unit—skipping a head event to continue requires explicit guards.

### 27.4. Dead-Letter Queues

An unparseable event can stall a partition. Moving it to a DLQ keeps operations moving, yet can violate invariants if consumers proceed with later events. Store raw payload, original position, error category, event identity, and a replay plan.

### 27.5. Quarantine Is Not Deleting the Event

Poison events should be managed as investigable exceptions; never treat ACK+drop as achieving exactly-once.

## 28. Cross-Partition Workflows Use Causation, Not Assumed Global Order

Checkout spans multiple aggregates:

~~~mermaid
flowchart TD
    OC["OrderCreated O-100"] --> RC["ReserveInventory cmd-R1"]
    RC --> IR["InventoryReserved R1"]
    IR --> PC["AuthorizePayment cmd-P1"]
    PC --> PA["PaymentAuthorized P1"]
    PA --> CONF["OrderConfirmed O-100"]
~~~

Inventory, Payment, and Order may belong to three independent event streams/partitions.

### 28.1. Causal Dependencies Differ from Arrival Order

A payment event may reach the orchestrator before an inventory event due to separate transport paths. The orchestrator relies on workflow state/commands/correlation to check prerequisites, not just timestamp sorting.

### 28.2. Saga State

The coordinator persists `WAITING_FOR_INVENTORY`, `WAITING_FOR_PAYMENT`, `CONFIRMED`, and `COMPENSATING` alongside stable command IDs. It handles duplicates and late events according to the state machine.

### 28.3. Per-Service Idempotency

Inventory reserves by `reservationId`; Payment charges by idempotency key; Order confirms by state/version. Kafka ordering does not replace source-level guards.

### 28.4. You Cannot Fix Overselling by Reordering Events

If two regions already ACKed reserving 8 units each out of 10 in stock, sorting events afterward will not undo promises made to users. Invariants must be protected at commit time or handled via escrow/compensation.

## 29. Is Global Order Necessary?

Some domains require a sequencer/consensus log for a specific scope, at the cost of extra coordination and limited parallelism.

### 29.1. Minimal Ordering Is Usually Better

If you only need per-order ordering, partition by Order; do not force all Orders in the system through a single Kafka partition.

### 29.2. Global Sequences Need a Reliable Authority

A counter allocated prior to commit can leave gaps from aborted transactions; a smaller number does not prove an effect became visible before a higher-numbered event.

### 29.3. External Consistency Is Stronger Than Arbitrary Total Order

Guarantees aligned with real-time completed operations require different protocols and clock/failure assumptions than simply assigning an incrementing number upon receiving requests.

### 29.4. “No Global Order” Does Not Mean Chaos

Per-aggregate sequences, causal IDs, idempotency, saga states, and per-partition checkpoints suffice for many architectures without a global lock.

## 30. Increasing Partitions and Moving Keys

A system scales Kafka partitions from 8 to 16:

~~~text
Before:
    O-100 -> partition 3, seq 1..100

After:
    O-100 -> partition 11, seq 101..
~~~

A consumer on P11 could process 101 before P3 finishes 100, even though each partition remains internally ordered.

### 30.1. Stable Hash Mapping Is Not Automatic

With partitioners tied to partition count, changing partition counts alters key routing. Review how keys are routed in your exact client/broker version.

### 30.2. Barriers and Draining

One approach is stopping/closing old routing for the key, writing a barrier/checkpoint, draining the old partition, switching epochs, and opening the new publication path. The system needs a protocol blocking old publishers from writing after cutover.

### 30.3. Virtual Shards

A virtual-partition→physical-partition mapping table can support controlled migrations. Ownership epochs, fencing, replay, and lag still require design.

### 30.4. Changing the Key Changes the Contract

Switching from a per-tenant key to a per-order key revokes tenant-wide ordering promises. Never treat this as merely a performance tweak in a PR.

### 30.5. Historical Replays

Replaying old and new partitions requires merging by aggregate sequence and migration checkpoints. Never use `max(offset)` because offsets belong to two different scopes.

## 31. Snapshot + CDC: Overlap and Gaps

A new consumer builds a read model from a snapshot and then reads changes:

~~~text
Snapshot contains Order O-100 state version 42.

CDC around bootstrap:
    O-100 version 41
    O-100 version 42
    O-100 version 43
~~~

### 31.1. Accurate Source Checkpoint/High-Water Mark Needed

The snapshot must link to a change-stream position per DB/bootstrap protocol. `System.currentTimeMillis()` in the application cannot create a consistent cross-shard snapshot.

### 31.2. Overlap Is Acceptable If Idempotent

If the snapshot already has v42, updates ≤42 can be skipped under latest-state projection semantics before applying v43, provided the source/version supports it. Never apply v41 over v42.

### 31.3. Never Lose Deletes

If the snapshot captured a Product deleted right after scanning and the CDC delete is skipped, search resurrects it. Tombstone/deletion semantics must be part of the bootstrap plan.

### 31.4. Retention Can Make Bootstrap Impossible

If a snapshot runs for three days while CDC retains less history, the connector cannot catch up from its start checkpoint. Increase capacity/retention, split snapshots, or restart with a different protocol.

### 31.5. Snapshots Do Not Replace Business-Effect Replays

A latest-state search projection can bootstrap from a snapshot. Financial ledgers/email workflows need all required events/side effects; never skip history with a state snapshot.

## 32. Retention, Compaction, and Tombstones

**Broker retention** deletes log entries by time/size; it does not mean the Order was deleted from the NoSQL source.

### 32.1. Log Compaction

A compacted topic can keep the latest value per key and drop intermediate updates, fitting state changelogs. It is unsuitable if consumers need every business transaction/event like a ledger.

### 32.2. Tombstones

A tombstone in a compacted stream signals key deletion per the log protocol. It differs from source TTL, an application `OrderDeleted` event, and physical DB purges. Contracts need explicit mappings.

### 32.3. Replay Horizon

You cannot promise replaying “from the beginning of time” once the source/broker has trimmed logs. New consumers must seed from an authoritative snapshot and catch up when history is insufficient.

### 32.4. Dedupe Store Retention

If you replay 30 days while inbox dedupe records expire after one hour, replays can double-apply. Align these windows or use state/version-aware replay.

### 32.5. Deletes and Privacy

Events with PII can linger in logs, DLQs, and backups. Deleting an entity at the source does not automatically delete every event copy; you need retention/erasure strategies and replay authorization.

## 33. Transport Checkpoints vs. Business Progress

A consumer often tracks both:

~~~text
Transport position:
    topic=orders.events, partition=3, offset=12345

Domain progress:
    (tenant-A, Order, O-100) lastEventSeq=42
~~~

### 33.1. Transport Checkpoints

Record where to resume reading a partition/stream. They do not prove Order O-100 applied through seq 42 if the pipeline filters events, runs in parallel, or commits offsets early.

### 33.2. Domain Progress

Tracks projection progress per aggregate. It should commit alongside effects/dedup inside an atomic boundary so `lastSeq=42` never appears before effect 42 commits.

### 33.3. Commit Effects First, Then ACK

An at-least-once pattern: apply effects atomically with inbox/progress, then ACK the offset. A crash in between causes duplicates, which the inbox safely suppresses.

### 33.4. Exactly-Once Always Has a Scope

A system can achieve transactional consume–transform–produce within the same broker, yet external NoSQL databases and HTTP payment gateways do not automatically join that transaction. Whenever saying “exactly once,” name the source, sink, and commit boundary.

### 33.5. Checkpointing Past Poison Events

Skipping to advance an offset can skip a vital state transition. Quarantine/audit and obtain an explicit domain decision before discarding an event.

## 34. Unknown Publication/Commit Outcomes

Publisher sends `evt-42`; the broker appends it, then the response is lost:

~~~text
Publisher does not know if append succeeded.
Retry same outbox entry with same eventId.
Consumer sees one or more deliveries of logical evt-42.
Inbox and version guards prevent double effect.
~~~

### 34.1. Never Generate a New ID on Retry

A new ID makes consumers treat it as a separate event. Each attempt having a new requestId is normal; `eventId` must remain invariant.

### 34.2. Retries Can Reorder Events

If 42 is retrying while the publisher lets 43 proceed, the log may receive 43 first. Per-key dispatch, producer settings, and consumer guards must enforce the contract.

### 34.3. Retry Budgets

Transient errors can use backoff/jitter; invalid schemas/permissions usually should not retry forever. Unknown outcomes need explicit resolution/checkpoint strategies.

### 34.4. Source Commits Differ from Event Publication

The app must not return `OrderConfirmed` just because broker publishing succeeded if the source state transaction has not committed. Conversely, a committed source with an unpublished event requires outbox recovery.

## 35. Security, Provenance, and Multi-Tenancy

### 35.1. Source Authenticity

Consumers should verify publisher/topic ACLs, producer identities, and schema permissions. A client submitting `eventSequence=999999` must not gain authority to overwrite state simply because the number looks large.

### 35.2. Tenant Scope

Aggregate keys, inbox deduplication, and authorization need valid tenant identities. Events sharing `orderId=100` from two different tenants must never overwrite each other in the same projection.

### 35.3. Data Residency

CDC/brokers/backups can replicate payloads across regions. If tenants have geographic constraints, audit source, sink, replication, DLQs, and observability.

### 35.4. Payload Minimization

Do not broadcast raw customer documents with PII to every service when consumers only need `orderId`/`status`. Event history may persist for a long time and replay repeatedly.

### 35.5. Replay Is a Privileged Action

Knowing a resume token or `eventId` is not an authorization token. Replay endpoints/tools must be access-controlled and audited.

## 36. Scope-Accurate Observability

| Metric | Question |
|---|---|
| Source commit→CDC lag | How far behind is the connector? |
| CDC→broker lag | Does the publisher have a backlog? |
| Broker partition lag | Which partitions are lagging? |
| Oldest outbox age | Which events remain unpublished? |
| Consumer apply latency | Are sink effects slow? |
| Duplicate eventId count | What is the retry/redelivery rate? |
| Per-aggregate gap count | Are there missing/out-of-order events? |
| Conflicting sequence count | Are there source sequence violations? |
| DLQ and poison backlog | Are events failing to process? |
| Rebalance/restart count | Is ownership stable? |
| Hot partition skew | Which keys/tenants cause imbalance? |
| Snapshot catch-up watermark | Has bootstrap reached full coverage? |
| Retention remaining | Is resumability at risk? |
| Reconciliation mismatch | Does the projection diverge from the source? |
| End-to-end business latency | When do users see the final outcome? |

### 36.1. Offset Lag Differs from Time Lag

1,000 tiny events may finish in a second; 10 heavy events may take minutes. Measure event age/commit-to-apply latency, throughput rates, and backlogs together.

### 36.2. Do Not Sum or Max Offsets as a Global Clock

Each partition's offsets are independent coordinates. You can sum pending event counts properly, yet never treat `max(offset)` as a cross-partition watermark.

### 36.3. Trace Multiple Identities

Logs/traces can capture commandId, eventId, aggregate key, source position, broker position, and correlation/causation IDs. Avoid turning individual `eventId`s or payload PII into metric labels due to cardinality and security.

### 36.4. Zero Lag Does Not Prove Accurate Data

A consumer can apply updates out of order inside a thread pool even while every offset is committed. You still need source–projection reconciliation and version-regression alerts.

## 37. Testing Ordering Contracts

| Scenario | Expected behavior |
|---|---|
| Emit seq 1..N for same aggregate | Applied in order |
| Two aggregates on two partitions | No global interleaving required |
| Redelivery of same eventId | No duplicate effect |
| ACK loss after effect commit | Replay deduplicated |
| Broker publish ACK loss | Publisher reuses eventId |
| Concurrent publishers seq 42/43 | Detected/reordered/paused, no overwrite |
| Gap 41→43 | Bounded buffer/replay or quarantine |
| Same seq, two eventIds | Data integrity incident |
| Consumer group rebalance | No lost effects, idempotent replay |
| Partition count change | Cutover/fencing preserves per-key contract |
| Snapshot and CDC overlap | Newer updates not dropped |
| CDC retention expired | Detected and resnapshotted |
| Unknown schema | Failed/quarantined per policy |
| Delete followed by old update replay | No resurrection |
| Early cross-partition saga event | Workflow still waits for prerequisites |

### 37.1. Do Not Test Only Single-Threaded

Sending 1, 2, 3 on localhost in a happy path does not prove ordering under multiple publishers, rebalances, retries, and parallel reducers.

### 37.2. Inject Faults at the Right Moment

To test duplicates, let the sink **commit successfully** and then drop the offset ACK. Throwing an exception before writing misses the most dangerous case.

### 37.3. Verify Per-Aggregate

Assert O-100:41→42 and O-200:7→8; do not assert cross-order between O-100 and O-200 unless the contract promises it.

### 37.4. Fencing Stale Workers

A rebalance may leave an old worker still executing after a new worker claims ownership. Lease epochs, conditional checkpoints, and version guards prevent concurrent overwrites.

### 37.5. Isolated Test Environments

Partitioning, killing brokers, trimming streams, and replaying data must run against test datasets/clusters without impacting production without authorization.

## 38. Case Study: Order State Sequence

~~~text
O-100:
    seq 41 OrderCreated
    seq 42 OrderPaid
    seq 43 OrderShipped
~~~

### 38.1. Key by Order

All events for O-100 use the same aggregate key; other Orders can process on other partitions. The source protects transitions via CAS/transactions.

### 38.2. Duplicate OrderPaid

The consumer receives `evt-paid` twice due to ACK loss. The inbox catches it, preventing revenue from doubling and avoiding two confirmation emails.

### 38.3. OrderShipped Arrives Before OrderPaid

The consumer sees seq 43 while `lastSeq=41`: pause/replay 42 rather than setting `SHIPPED` while a business prerequisite is missing.

### 38.4. Another Order Interleaves

O-200 `OrderPaid` arriving before O-100 `OrderShipped` is normal when the two aggregates have no causal dependency. No global total order is needed.

## 39. Case Study: Inventory, Payment, and Saga

~~~text
OrderSubmitted(O-200)
    -> ReserveStock(SKU-9, cmd-R)
    -> InventoryReserved(reservation-R)
    -> AuthorizePayment(cmd-P)
    -> PaymentAuthorized(payment-P)
    -> OrderConfirmed(O-200)
~~~

### 39.1. Each Aggregate Has Its Own Sequence

Inventory, Payment, and Order do not share one `eventSequence` if they live in separate streams. Use causation/correlation and saga state to link them.

### 39.2. An Event Arrives Before Its Dependency

`PaymentAuthorized` may reach the orchestrator before `InventoryReserved` due to transport scheduling. The coordinator does not sort timestamps and skip prerequisites; it checks workflow state.

### 39.3. Idempotency per Effect

The payment gateway needs an idempotency key, Inventory needs a stable reservation command, and Order confirmation needs CAS. Kafka ordering does not replace source guards.

### 39.4. Global Invariants

If two regions already ACKed an over-reservation, reordering events cannot fix stock. Enforce authoritative reservations, escrow, or compensation per business protocol.

## 40. Case Study: Building a Search Projection from Snapshot + CDC

~~~text
Snapshot:
    O-100 version 42

CDC:
    O-100 version 41 (overlap)
    O-100 version 42 (overlap)
    O-100 version 43 (new update)
~~~

### 40.1. Choosing the Consistency Checkpoint

The snapshot source and change feed need linked checkpoints. Never rely on a client OS clock timestamp as an absolute cut to guarantee zero gaps.

### 40.2. Version-Aware Apply

A latest-state projection can ignore 41/42 once the snapshot already holds 42, then apply 43 per contract. An event ledger requiring historical records cannot drop events just because a snapshot state is newer.

### 40.3. Delete Races

If O-100 is deleted after the snapshot and the CDC tombstone is lost, search can resurrect the stale Order. Enforce retention/CDC delete semantics and version guards.

### 40.4. Extended Backfills

If a backfill runs longer than feed retention, the connector lacks history to catch up; fail loudly, adjust capacity/retention, or rebootstrap instead of declaring the projection complete.

## 41. Event Identity and Ordering Review Checklist

1. **Classify the source:** Domain event, integration event, or raw CDC?
2. **Assign a stable eventId** at the source/outbox; never regenerate on retry.
3. **Assign a separate commandId** for business intent and idempotency.
4. **Define aggregate identity** including tenant/type/id.
5. **Define sequences** and the authority assigning them atomically.
6. **State the ordering scope explicitly:** Per aggregate/key/partition/stream/global.
7. **Never infer global order** from timestamps, UUIDs, or partition offsets.
8. **Pick a stable partition key** by aggregate if per-aggregate ordering is needed.
9. **Handle hot keys/tenants** without arbitrarily breaking the scope.
10. **Publishers preserve per-key order** or consumers enforce sequence guards.
11. **Control in-flight sends/retries** per broker configuration.
12. **Deduplicate at consumers** with stable eventId inside the same atomic effect.
13. **Handle gaps and conflicting sequences** clearly per domain.
14. **Provide bounded buffering and replay/resync** for late events.
15. **Separate transport checkpoints from domain progress**.
16. **ACK after durable effects** per at-least-once/idempotency policy.
17. **Verify CDC resume retention and token scope**.
18. **Establish snapshot+CDC watermarks** before bootstrapping.
19. **Design tombstones/deletes** to prevent resurrection.
20. **Use sagas/causation for cross-partition workflows**, not an imaginary global log.
21. **Prepare repartitioning/cutover/fencing** before changing partition counts or keys.
22. **Define event schema versioning** and unsupported-event handling.
23. **Monitor lags/gaps/duplicates within their true scopes**.
24. **Protect tenants, PII, access, and replay authorization**.
25. **Fault-test ACK loss, concurrent senders, rebalances, and retention**.

### 41.1. Event Contract Template

~~~yaml
eventFamily: orders.events
source: "Order authoritative state and durable outbox"

identity:
  eventId: "stable across all publish attempts"
  commandId: "stable across command retries"
  aggregate: "(tenantId, aggregateType, aggregateId)"

ordering:
  requiredScope: "per Order"
  sourceSequence: "atomic with state mutation"
  partitionKey: "stable aggregate identity encoding"
  globallyOrdered: false
  onGap: "bounded pause/replay/resnapshot"

delivery:
  assumedMode: "at least once"
  dedupe: "atomic inbox and effect or equivalent"
  retry: "same eventId/payload"
  replayHorizon: "<documented retention>"

transport:
  stream: "<topic/change-feed>"
  checkpointScope: "<partition/shard plus position>"
  repartitionPlan: "<barrier, drain and fencing>"

consumer:
  supportedSchemaVersions: "<versions>"
  poisonEventPolicy: "<quarantine/replay>"
  sideEffects: "<idempotent external calls>"

tests:
  duplicateAfterAckLoss: required
  sameKeySequence: required
  snapshotCdcOverlap: required
  partitionMigration: required
~~~

This is a design template, not ready-to-run product configuration. Fill in placeholders from actual API/version/topology specs and tests.

## 42. Hands-on Exercises

### Exercise 1 — Distinguish IDs

An event has `eventId=evt-9`, `commandId=cmd-2`, `aggregateId=O-100`, `eventSequence=42`, `partition=3`, and `offset=881`. Describe the role and scope of each field.

### Exercise 2 — Two Events with Identical Payloads

Two independent users submit `status=ACTIVE`; payloads match, yet eventIds differ. Should this be treated as a duplicate? Which field prevents retries?

### Exercise 3 — Publication ACK Loss

Broker appends `evt-42`, response is lost. Design publisher retries with a stable outbox ID and consumer inbox.

### Exercise 4 — Offset Scope

Kafka P0 offset=50 and P1 offset=200. Does that prove the P1 event is newer than P0? Write out the complete transport positions.

### Exercise 5 — Per-Aggregate Interleavings

O-100 has seq 41, 42; O-200 has 7, 8. Give two valid interleavings and two interleavings that invert an Order's internal order.

### Exercise 6 — Wrong Partition Key

Producer uses random UUID eventId to pick a partition. Analyze the consequences and fix it to a tenant-scoped aggregate partition key.

### Exercise 7 — Key Mutates with Status

A system partitions by Order status. When an Order transitions PENDING→PAID→CANCELED, what happens to the ordering guarantee?

### Exercise 8 — Hot Tenant

One tenant generates 70% of all events. Compare a per-tenant key vs. a per-order key and analyze the throughput/ordering trade-off.

### Exercise 9 — Concurrent Writers

Two writers both read version=41 and try to emit seq=42 with different payloads. Design a source transaction/CAS ensuring only one transition succeeds.

### Exercise 10 — Outbox Ordering

Two publishers emit event seq 43 before seq 42 for the same Order. Propose per-key dispatch/sequence barriers and consumer gap detection.

### Exercise 11 — MongoDB Resume Token

A connector parses a change stream token into a “global event sequence.” Explain why this is wrong and the true purpose of resume tokens.

### Exercise 12 — DynamoDB Streams

A consumer uses a single `lastSequence` for a whole table with multiple stream shards. Design per-shard checkpoints and idempotent projections.

### Exercise 13 — Cosmos Change Feed

Two logical partitions have events with the same timestamp. Is there a global order? Design per-partition processing and cross-partition workflows.

### Exercise 14 — Redis Streams

The same logical event is `XADD`ed twice with different stream entry IDs. Which field is used to deduplicate, and how should the consumer group ACK?

### Exercise 15 — Cassandra CDC

Three nodes have different commitlog positions. Why can they not be compared into a global commit order? What source identity/sequence is needed?

### Exercise 16 — Consumer Crash

A consumer writes a projection then crashes before ACKing its offset. Write pseudocode for inbox/effect inside an atomic boundary so redelivery does not double-apply.

### Exercise 17 — Gap

A consumer with `lastSeq=41` receives `eventSeq=44`. Design a bounded buffer, source replay, timeout, and snapshot fallback.

### Exercise 18 — Filtered Consumers

A consumer only subscribes to `OrderPaid`, while aggregate `eventSequence` also increments on `OrderCreated` and `OrderShipped`. Does seeing seq 41→44 prove a message was lost?

### Exercise 19 — Conflicting Sequences

Two events with different IDs share aggregate seq 42. Contrast this with a retry carrying the same `eventId` and propose data-integrity handling.

### Exercise 20 — Concurrent Reducers

A partition consumer receives events 41 then 42, yet thread 42 commits before 41. Design per-key serial execution or CAS guards.

### Exercise 21 — Repartitioning

Increasing partitions from 8 to 16 moves O-100 to a new partition. Propose barriers, draining, fencing, and sequence replay.

### Exercise 22 — Snapshot/CDC Overlap

Snapshot holds O-100 v42, while CDC emits v41, v42, v43. Design safe versioned application and high-water marks.

### Exercise 23 — Tombstones

An Order is deleted at the source and later an old update event replays. How do you guarantee it is not resurrected in the search projection?

### Exercise 24 — Cross-Partition Saga

`PaymentAuthorized` arrives before `InventoryReserved` at the coordinator. Why is sorting by `publishedAt` insufficient? Design state waiting on prerequisites.

### Exercise 25 — Exactly-Once

A team claims an idempotent Kafka producer guarantees consumer emails are sent exactly once. Analyze the scope and add external-effect idempotency.

### Exercise 26 — Expired Retention

A CDC consumer stops too long and cannot resume. Write a detect–resnapshot–catch-up–reconcile runbook.

### Exercise 27 — Unknown Schema

Consumer V1 does not understand event type `OrderSuspended`. Should it skip it to apply later events? Explain the domain risk and DLQ/upgrade strategy.

### Exercise 28 — Metrics

Design metrics for per-partition lag, duplicate event IDs, per-key gaps, outbox pending age, DLQ, and projection mismatches while avoiding unbounded cardinality.

### Exercise 29 — Multi-Tenant Security

A broker topic carries events for multiple tenants. Design event key namespacing, ACLs, payload minimization, authorization, and replay protection.

### Exercise 30 — Fault Injection

Design a test: two writers contend on one Order, outbox commits, publisher loses ACK, consumer crashes after effect and before offset ACK. Expected final projection applies once.

### Exercise 31 — Key Migration

Migrate keys from `tenantId` to `(tenantId,orderId)`. Analyze changes to ordering scope, hot partitions, consumer progress, and cutover safety.

### Exercise 32 — Architecture Critique

A document states: “Timestamps are eventIds; larger offsets mean newer events across all partitions; the same key automatically fixes out-of-order publishing; CDC tokens are permanent business IDs; ACKing offsets before sink commit is safe.” Identify each mistake and design the right alternative.

---

**Conclusion:** For NoSQL events and CDC, **identity** and **ordering** must be designed as two distinct yet coordinated contracts. `eventId` is a logical event's identity across retries/replays; `commandId` is the caller's intent; `(tenantId,aggregateType,aggregateId)` is the entity's scope; `eventSequence`/`aggregateVersion` describe business history, whereas offsets, stream sequences, and resume tokens track progress within a **specific source/transport partition**. Maintaining per-aggregate ordering requires **atomically assigned source sequences, stable partition keys, per-key ordered publishing, consumer idempotency/sequence guards, and proper replay/checkpointing**. Two keys or two partitions do not automatically share a global order; timestamps or comparing offsets across partitions cannot establish causality. Every guarantee must explicitly specify **scope, commit points, application preconditions, and behavior on duplicates, gaps, or reordered events**.
