# Dual Write, Failures Between Two Writes, and the Need for Reconciliation

## 1. Opening Scenario: Order Created, Yet the Event Never Emitted

A Java service receives a command to create an order. So that other systems learn about the new order, the service needs to perform two operations:

1. Write the order to MongoDB.
2. Publish an `OrderCreated` event to a message broker for inventory, email, and analytics to process.

The code looks reasonable:

```java
orderRepository.save(order);
eventPublisher.publish(new OrderCreated(order.getId()));
return CreateOrderResult.success(order.getId());
```

Yet what happens when MongoDB confirms the write succeeded and the process **crashes before publishing**?

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Order Service
    participant D as MongoDB
    participant B as Message Broker
    C->>A: CreateOrder R100
    A->>D: Insert Order O1001
    D-->>A: Success
    Note over A: Process crash
    A--xB: No OrderCreated
    Note over D,B: DB has the order, broker lacks the event
```

The data exists in the database, yet subscribers never receive notification. The search index misses the order, inventory never updates, reports omit the revenue, and users see conflicting statuses on different screens.

Swapping those two lines does not fix the problem:

```java
eventPublisher.publish(new OrderCreated(order.getId()));
orderRepository.save(order);
```

If publish succeeds while the DB insert fails, consumers process **an event for a nonexistent order**.

This is the **dual write** problem: one business operation tries to change two systems or two commit boundaries **not protected by a shared transaction**.

This lesson focuses on two questions:

- How do you eliminate or control the **gap between two writes**?
- Once two systems have diverged, how do you **detect, classify, and reconcile accurately** without introducing new bugs?

## 2. Learning Objectives

After this lesson, you will be able to:

1. Recognize dual writes across NoSQL → broker, NoSQL → search, NoSQL → cache, NoSQL → another database, and database → external service flows.
2. Enumerate **failure windows**, including commits that succeed with a lost ACK.
3. Distinguish **atomicity**, **durability**, **eventual consistency**, **delivery guarantees**, and **business correctness**.
4. Understand why **reordering**, **naive retries**, or **`try/catch`** do not turn two systems into an atomic transaction.
5. Design **transactional outbox**, **CDC**, **inbox/idempotent consumers**, **operation IDs**, **versions**, and **bounded retries**.
6. Choose among outbox, event log as source of truth, sagas, multi-resource transactions, or snapshot resync.
7. Design reconciliation built on **authoritative sources, identity keys, watermarks, and version comparisons**.
8. Handle duplicates, out-of-order delivery, deletes/tombstones, schema evolution, backfills, and failovers.
9. Design APIs that explicitly surface `PENDING`, `COMPLETED`, and `UNKNOWN` instead of declaring success prematurely.
10. Establish metrics, alerts, runbooks, and tests simulating real failure modes.

## 3. Defining Dual Write Precisely

**Dual write** occurs when an application workflow attempts two or more logically linked changes across **independent commit boundaries**.

Examples:

```text
Write 1: MongoDB Order
Write 2: Kafka OrderCreated event
```

or:

```text
Write 1: DynamoDB Inventory
Write 2: Redis inventory cache
```

or:

```text
Write 1: Cassandra Order
Write 2: Elasticsearch Order document
```

or:

```text
Write 1: NoSQL payment record
Write 2: Payment provider capture
```

Both writes may execute inside the same Java method, yet **sharing a method does not mean sharing an atomic transaction**.

### 3.1. Distinguishing the cases

| Situation | Dual-write risk? | Why |
| --- | --- | --- |
| Update two fields inside one atomic document | Usually not at the two-write level | Engine executes inside one atomic boundary |
| Insert two documents in a supported transaction | Coordinated, potentially covered by one transaction | Depends on commit semantics and transaction scope |
| Insert document then publish to Kafka | Yes | Two independent systems |
| Commit NoSQL then write Redis cache | Yes | No shared atomic commit |
| Write MongoDB then write Elasticsearch | Yes | Two separate commit authorities |
| Send email then update `emailSent=true` | Yes | Separate SMTP/provider and DB |
| DynamoDB base item automatically maintained in GSI by service | Not two application write calls | Index consistency follows service contract |
| Write order and outbox inside one NoSQL transaction | Two records, yet no longer two independent DB commits | Publishing to broker remains a separate step |

**The dividing line is the atomic boundary**, not lines of code or table/collection counts.

### 3.2. "Both systems are ACID" is still not enough

MongoDB has its transactions; the broker has its transactional features. Yet if the application commits MongoDB separately and then commits the broker separately, there remain **two independent commit decisions**.

Each side having its own transactions **does not create atomicity across both**.

## 4. Four States of Two Writes

Notation:

- `W1`: write to primary source.
- `W2`: write to target/broker.
- `✓`: committed under the corresponding policy.
- `✗`: not committed.

| W1 | W2 | Observed result | Impact |
| --- | --- | --- | --- |
| ✗ | ✗ | Neither side changed | May simply be an unprocessed request |
| ✓ | ✓ | Both hold data | Looks synchronized, yet ordering and duplicates still matter |
| ✓ | ✗ | Source has it, target lacks it | Lost notification / missing projection |
| ✗ | ✓ | Target has it, source lacks it | Phantom event / orphan projection |

Even the `✓/✓` row can still be wrong:

- Event published **twice**.
- Target applied event v8 **after** v9 and overwrote newer data.
- Event has the right order ID yet **wrong version payload**.
- DB write committed while a retried callback sent a duplicate email.
- Both writes succeeded for **two distinct business intents** because a retry rotated the operation ID.

Therefore, the true criterion is **one logical operation producing one valid set of effects**, not merely both endpoints returning success at some point.

## 5. Failure Timeline When Writing Database First, Publishing Second

Assume order:

```text
W1 = commit Order
W2 = publish OrderCreated
```

Failure windows:

| Failure point | Order DB | Event broker | Case |
| --- | --- | --- | --- |
| Before W1 | Unlikely written | Not published | Safe to retry if intent is stable |
| During W1 | Unknown | Not published | Ambiguous DB write |
| After W1, before W2 | Committed | Missing | Famous dual-write hole |
| During W2 | Committed | Unknown | Publish may have succeeded with lost ACK |
| After W2, before HTTP response | Committed | Published | Client may retry even though both completed |

**Two distinct forms of uncertainty:**

1. **Certain crash gap:** W1 confirmed, W2 never started.
2. **Ambiguous outcome:** W2 may already be persisted by the broker while the publisher missed the ACK.

Plain retries without identity/dedup fix the first case yet trigger **duplicates** in the second.

### 5.1. When W1 times out

The application sends an insert, times out, and publishes anyway:

```text
W1 timeout, outcome unknown
W2 publish
```

If W1 actually failed, the event is a "phantom." If W1 actually succeeded, the event is valid. The client cannot tell from a timeout alone.

Retain the operation ID and verify the source per contract before declaring a final outcome.

### 5.2. When W2 times out

The broker may have persisted the event right before the ACK dropped:

```text
Publisher -> Broker Event E1001
Broker commits E1001
ACK lost
Publisher retries E1001
```

Broker or consumers may see duplicate events. **Retrying a publish must never be assumed to be exactly-once delivery**.

## 6. Reversing Order: Publish First, Write Source Second

Try:

```text
W1 = publish OrderCreated
W2 = insert Order
```

A failure schedule:

```mermaid
sequenceDiagram
    participant A as Order Service
    participant B as Broker
    participant C as Consumer
    participant D as Order DB
    A->>B: Publish OrderCreated E1001
    B-->>A: ACK
    B->>C: Deliver E1001
    C->>D: Read Order O1001
    D-->>C: NOT_FOUND
    A-xD: Insert fails / crash
    Note over C,D: Event exists, Order may not exist
```

Consumers might:

- Email a confirmation for a nonexistent order.
- Reserve inventory for an uncommitted order.
- Create a "phantom" search document.
- Execute payment steps out of order.

Putting W2 first only **flips the direction of divergence**; it does not eliminate the risk.

### 6.1. Is "the consumer will just wait for the DB row to appear" enough?

It can fit an explicitly designed workflow where:

- The event is `OrderCreationRequested` rather than `OrderCreated`.
- Consumers know it is only an intent.
- Timeouts, retries, reconciliation, and terminal outcomes exist.
- No irreversible side effects execute before the source commits.

Yet if an event means "order was created," emitting it before commit **violates the event contract**.

## 7. Why `try/catch` Does Not Solve Atomicity

This code still has holes:

```java
try {
    orderRepository.save(order);
    eventPublisher.publish(event);
} catch (Exception ex) {
    // Attempt rollback via delete.
    orderRepository.deleteById(order.getId());
    throw ex;
}
```

Problems:

- The process can crash before `catch` runs.
- Compensating deletion can also time out or fail.
- Publish may have committed with a lost ACK; deleting the source creates a phantom event.
- A consumer may already process the event and emit side effects before deletion executes.
- Deleting cannot undo emails, payments, or shipments.
- If the write had weak durability ACKs, failover/rollback carries further nuances.

**Compensation is a new business operation, not an atomic rollback.**

### 7.1. `finally` cannot survive a process crash

A `finally` block only executes along clean control paths inside a running process; it cannot run on power loss, `SIGKILL`, host death, or severe runtime crashes.

Never rely on `finally` as the sole mechanism to synchronize a second system.

### 7.2. A distributed lock is not enough either

A lock serializes concurrent requests, yet does not make two remote commits atomic. The holder can crash between W1 and W2; lease expiry does not finish W2.

Locks also bring their own lease, fencing, and timeout complexities.

## 8. Four Levels of Guarantees to Keep Separate

| Level | Question | Example |
| --- | --- | --- |
| **Atomicity** | Do related changes share one commit boundary? | Order + outbox in a MongoDB transaction |
| **Delivery** | Can messages be lost, duplicated, or delayed? | At-least-once broker/CDC |
| **Ordering** | Do E8/E9 arrive in the required order? | Per-order sequence |
| **Business effect** | Does one intent produce the exact intended business effect? | `ReserveStock` deducts only once |

A broker persisting an event does not prove a consumer updated search. A consumer ACK does not necessarily prove the email provider delivered mail. Define **the confirmation boundary at every hop**.

### 8.1. Eventual consistency differs from lost events

A projection lacking an Order for 2 seconds may be **normal lag**. Yet if the event was permanently dropped, waiting longer will never fix it.

That is why **watermarks, lag metrics, replays, and reconciliation** are mandatory rather than waving hands with "it's eventual."

### 8.2. At-least-once does not mean processed once

At-least-once delivery allows redelivery. If a consumer increments revenue on every receipt, duplicates double revenue.

You need **idempotent business processing** at the destination.

## 9. Designate an Authoritative Data Source

Reconciliation cannot decide correctly unless the system knows **which source holds authority**.

Architecture example:

```text
Order DB:
  Source of truth for Order status

Search index:
  Read projection serving full-text search

Analytics store:
  Projection serving reports

Redis:
  Cache serving read latency
```

If Search misses an Order that Order DB has, the source wins and Search must be repaired. If Search retains an Order deleted at the source, Search must delete/hide it under the valid revision.

Yet not every integration is one-way. If a payment provider is the authority for capture settlement, the internal DB may need to **reconcile against provider references** rather than overwriting the provider with local state.

### 9.1. Source of truth can be per attribute

| Data | Typical authority |
| --- | --- |
| Order lifecycle | Order service/database |
| Payment settlement | Payment provider/ledger per contract |
| Inventory reservation | Inventory service |
| Search ranking | Search engine/index model |
| Email delivery | Email provider delivery records |
| Product description | Catalog service |
| Revenue accounting | Ledger / close-of-books reporting process |

No single "main database" automatically holds authority over every external state.

### 9.2. Never reconcile by picking the latest timestamp

Two systems have clock skew, retries, and late events. A larger timestamp never proves a record is right.

Prefer **operation IDs, aggregate versions, source sequences, authoritative statuses**, and domain conflict rules.

## 10. The Transactional Outbox Pattern

A standard solution for:

```text
Commit database change
+
Record event intent
```

is the **transactional outbox**.

Instead of writing the database and publishing within the same request, the application **commits both the business record and the outbox record inside one atomic boundary at the source database**.

```mermaid
flowchart TD
    API["Order API"] --> TX["One DB transaction"]
    TX --> O[("Order O1001")]
    TX --> X[("Outbox E1001")]
    X --> P["Outbox publisher / CDC"]
    P --> B[("Message broker")]
    B --> C["Inventory / Search / Analytics consumers"]
```

If the transaction commits, both Order and outbox intent persist. If it rolls back, neither appears per transaction semantics.

An independent publisher reads the outbox and delivers messages to the broker.

### 10.1. Exactly what does outbox solve?

It eliminates the window:

```text
Order committed
Process crash before event intent was recorded
```

provided **Order and outbox share an atomic commit**.

It does **not** make database commit and broker commit one atomic commit; publishers can still send events twice when ACKs drop. Because the event intent is durably stored, however, the system can **retry safely**, preventing lost events after source commits.

### 10.2. An outbox does not mandate one specific table

An outbox can be stored as:

- A dedicated collection/table inside the same database transaction.
- An embedded event list/field inside the same document/item as the aggregate when single-document updates are atomic.
- The database transaction log/CDC, when source changes and event intent are represented faithfully per contract.
- An event store as the authoritative log, feeding projections.

Each option has trade-offs in retention, throughput, transaction scope, and replay.

## 11. Data Model for an Outbox

An event should have a **stable ID, clear semantics, and replayability**.

Example:

```json
{
  "_id": "EVT-O1001-0001",
  "aggregateType": "ORDER",
  "aggregateId": "O1001",
  "aggregateVersion": 1,
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "operationId": "CREATE-T01-R100",
  "tenantId": "T01",
  "occurredAt": "2026-11-14T10:00:00Z",
  "payload": {
    "orderId": "O1001",
    "status": "PENDING"
  },
  "deliveryState": "PENDING",
  "createdAt": "2026-11-14T10:00:00Z"
}
```

### 11.1. Meaning of fields

| Field | Role |
| --- | --- |
| `eventId` / `_id` | Deduplication and replay reference |
| `aggregateId` | Routing/ordering key per aggregate |
| `aggregateVersion` | Detecting stale events or gaps |
| `eventType` | Semantic contract |
| `schemaVersion` | Consumer decoding and schema migration |
| `operationId` | Linking to the same business intent |
| `tenantId` | Preserving authorization boundaries |
| `occurredAt` | Observation timestamp, not global order |
| `deliveryState` | Publisher bookkeeping; does not replace consumer outcomes |
| `payload` | Minimal data needed by consumers |

Event IDs must be generated or chosen **deterministically before retries can re-run callbacks**. Never generate a fresh Event ID when retrying publication of the same event.

### 11.2. Domain events differ from commands

`OrderCreated` states **a committed fact**. `CreateOrderRequested` merely expresses **a request**.

Never blur the two just to dodge transaction boundaries. Consumers must know what they are authorized to do when receiving an event.

### 11.3. Do not leak all sensitive data

Outboxes can replicate widely. Include only necessary fields, avoiding passwords, tokens, full card numbers, and sensitive attributes outside the contract. Event versioning and access controls must align with tenancy and security models.

## 12. Java + MongoDB: Writing Order and Outbox in One Transaction

Example with the MongoDB Java synchronous driver (illustrating API and structure; requires a deployment configured to support transactions):

```java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import java.time.Instant;
import java.util.Date;

public final class OrderWriter {
    private final MongoClient mongoClient;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> outbox;

    public OrderWriter(
            MongoClient mongoClient,
            MongoCollection<Document> orders,
            MongoCollection<Document> outbox) {

        this.mongoClient = mongoClient;
        this.orders = orders;
        this.outbox = outbox;
    }

    public String createOrder(
            String tenantId,
            String requestId,
            String orderId) {

        // ID must stay stable across retries of the same business intent.
        String operationId = tenantId + "#CREATE#" + requestId;
        String eventId = "ORDER_CREATED#" + orderId + "#1";
        Date now = Date.from(Instant.now());

        try (ClientSession session = mongoClient.startSession()) {
            return session.withTransaction(() -> {
                Document order = new Document("_id", orderId)
                    .append("tenantId", tenantId)
                    .append("operationId", operationId)
                    .append("status", "PENDING")
                    .append("version", 1)
                    .append("createdAt", now);

                Document event = new Document("_id", eventId)
                    .append("tenantId", tenantId)
                    .append("operationId", operationId)
                    .append("aggregateId", orderId)
                    .append("aggregateVersion", 1)
                    .append("eventType", "OrderCreated")
                    .append("deliveryState", "PENDING")
                    .append("createdAt", now);

                orders.insertOne(session, order);
                outbox.insertOne(session, event);

                return orderId;
            });
        }
    }
}
```

**Conditions and limits to understand:**

- The transaction is atomic only within **the MongoDB deployment and supported operations**; it does not cover Kafka.
- `withTransaction` can re-execute the callback per driver retry handling. Callbacks **must never call external payment/email systems**, and IDs/payloads must be deterministic.
- If the first request commits while the response is lost, an HTTP retry may hit duplicate `_id`; implement **outcome lookup by `operationId`/request hash** rather than creating a second order.
- Enforce uniqueness on operation identity at the source, not only order `_id` which a client might vary.
- Write concern, read concern, transaction timeouts, and retry labels must be configured and understood for your release.
- `now` is only metadata; it never gives global ordering. Use `aggregateVersion` and state machines for ordering.
- Never insert incomplete payloads or conflicting content under reused event IDs into the outbox.

This snippet demonstrates the atomic boundary—it is **not a complete production implementation** of idempotency, retries, schema validation, auditing, and error mapping.

## 13. Outbox Publisher: Read, Publish, Mark Sent

A worker loop:

```text
1. Find PENDING events (or expired leases).
2. Claim event with an atomic condition/lease.
3. Publish to broker using stable eventId.
4. Wait for broker ACK per policy.
5. Record SENT status or checkpoint.
6. On failure, retry with backoff and the same eventId.
```

Pseudocode:

```text
while serviceRunning:
    events = fetchDueOutbox(limit=100)

    for event in events:
        if not claimLease(event.id, workerEpoch):
            continue

        try:
            broker.publish(
                key=event.aggregateId,
                eventId=event.id,
                payload=event.payload
            )
            markSentIfLeaseOwner(event.id, workerEpoch)
        catch transientError:
            scheduleRetry(event.id, backoff)
        catch permanentSchemaError:
            quarantine(event.id, reason)
```

### 13.1. Why do duplicates still occur?

```text
Broker commits E1001
Publisher has not marked SENT yet
Process crashes
Another publisher reads E1001 PENDING
Publishes E1001 again
```

An outbox provides an **at-least-once publication path under operational conditions**, without guaranteeing the broker receives an event only once.

### 13.2. Leases and claims

Multiple publishers may scan the outbox concurrently. Use atomic claims, bounded leases, and fencing/epochs if needed so stale workers cannot mis-update statuses.

An expired lease does not prove the old worker stopped. If two workers publish concurrently, consumers must still tolerate duplicates.

### 13.3. When should `SENT` be marked?

Marking before publish:

```text
mark SENT -> crash -> event never sent
```

Marking after ACK:

```text
publish -> broker commit -> ACK lost -> republished
```

Marking after ACK favors **never dropping events**, accepting duplicates for consumers to handle. State the policy explicitly.

### 13.4. `SENT` does not mean consumers succeeded

`SENT` only means the publisher received a broker ACK. It does not mean:

- Inventory was reserved.
- Search indexed it.
- Email was delivered.
- Payment was captured.

Consumer/workflow outcomes need separate tracking when the business requires it.

## 14. Polling Outbox vs. CDC Outbox

Two common designs exist.

### 14.1. Polling a table/collection

Workers query:

```text
deliveryState=PENDING
nextAttemptAt <= now
ORDER BY createdAt, eventId
LIMIT batchSize
```

Pros:

- Easy to understand and implement across many NoSQL stores.
- Direct control over rate limits and retries.
- Easy handling of schema poison events.

Trade-offs:

- Requires queue indexes.
- Polling scans/index load can grow.
- Multiple workers need claim semantics.
- Ordering by `createdAt` is not necessarily commit order.
- Misconfigured TTLs or purges on the outbox can lose pending events.

### 14.2. CDC on the outbox

A connector tails the database change log and publishes committed outbox records.

```text
Business transaction
   -> Order + Outbox commit
   -> Database change log
   -> CDC connector
   -> Broker
   -> Consumers
```

Pros:

- Eliminates repeated polling.
- Tracks source log offsets.
- Many connectors support resume/checkpoints.

Trade-offs:

- Connectors can restart and replay.
- Change-log retention is finite.
- Failovers or partition splits can affect ordering.
- Schema/serialization transforms need versioning.
- Requires bootstrap/backfill and recovery when lag exceeds retention.

**CDC does not eliminate the need for idempotent consumers or reconciliation.**

## 15. MongoDB Change Streams: What They Do and Do Not Give

MongoDB Change Streams let applications subscribe to committed changes within supported scopes, using **resume tokens** to resume streams.

Example architectural flow:

```text
MongoDB transaction inserts Order + Outbox
    |
Change stream on Outbox collection
    |
Publisher stores resume token/checkpoint
    |
Kafka event E1001
```

### 15.1. What is a resume token?

An opaque token supplied by the source to resume under the change stream contract. Never substitute `updatedAt` or client timestamps.

A connector must persist checkpoints in a crash-safe way and expect duplicates after restarts.

### 15.2. Checkpointing too early

If a connector saves its offset **before broker ACK**:

```text
checkpoint -> crash before publish
```

events can be silently skipped on restart.

### 15.3. Checkpointing after publish

If the broker receives the event and the connector crashes **before checkpointing**, the event will be replayed.

Stable `eventId` and consumer deduplication remain mandatory.

### 15.4. Evolving outbox schemas

A deployment upgrading `OrderCreated v1` to `v2` must retain ability to read older events still sitting in logs, outboxes, or replays. Never alter payloads in ways old consumers cannot decode without a migration plan.

## 16. DynamoDB Streams and Outboxes in DynamoDB

DynamoDB Streams deliver a stream of item-level changes within a table/region per published retention and service semantics. Streams can feed projection workers or event pipelines.

### 16.1. When a single-item change is the source event

If an authoritative write is an atomic `PutItem` or `UpdateItem`, the stream record reflects the committed source mutation per service semantics.

The application does not need a second write just to "announce the item changed" if consumers can **derive the exact domain event** from the state delta. However, raw database mutation records do not always convey complete business intent.

### 16.2. Outbox item + business item

When you must persist **business item + explicit outbox item** in one commit, evaluate `TransactWriteItems` within its real transaction limits.

Never write:

```text
PutItem Order
PutItem Outbox
```

and call it atomic simply because both use the same DynamoDB client.

### 16.3. Stream duplicates and ordering

Lambda/worker consumers can process stream records more than once on retries or restarts. Ordering is scoped per shard/stream protocol—not a global order across all partitions or tables.

Pair event IDs/sequences/versions with idempotent projections; never increment revenue on every record without deduplication.

### 16.4. Global tables and multi-region

Different replication modes carry different conflict and consistency contracts. Never assume Streams in Region A give a **global transactional event order** across all regions.

When system-wide idempotency or uniqueness is required, define an authoritative owner/guarantee for the mode rather than relying on two eventual local conditional writes.

## 17. Cassandra, Redis, and Other Transaction Boundaries

### 17.1. Cassandra

Cassandra provides atomic operations within narrow scopes, batches, and Lightweight Transactions for conditional writes, yet **has no SQL-style arbitrary multi-resource transaction** spanning brokers and search engines.

Notes:

- `LOGGED BATCH` is not a substitute for arbitrary multi-partition ACID transactions.
- Batches also carry performance costs; do not blindly group unrelated writes.
- LWT/CAS enforces conditions within supported scopes.
- CDC capability, log retention, and operations vary by release and distribution.
- If storing business state and outbox separately, prove a real **atomic boundary**; otherwise use state machines plus recovery/reconciliation.

### 17.2. Redis

Redis offers atomic commands, Lua scripts, and server/slot-scoped transaction primitives.

However:

```text
Redis SET cache
MongoDB UPDATE order
```

is still a dual write across two systems.

Nor can `MULTI/EXEC` or Redis Lua form a transaction with Kafka or another NoSQL store.

### 17.3. Elasticsearch/OpenSearch

A search index is usually a **derived read model**. A direct dual write:

```text
MongoDB UPDATE product
Elasticsearch INDEX product
```

suffers all the DB+broker failure windows, plus **refresh/visibility lag**.

An HTTP 200 from an indexing API does not mean the document is immediately visible to every search query. Inspect refresh policies and read contracts.

**The authoritative data source should drive indexing via events/change streams**, paired with replays and reconciliation.

## 18. Inbox: Consumers Apply Each Logical Event at Most Once

Outboxes ensure **publish intent is never lost at the source**. Inbox/idempotent consumers ensure **business effects are never applied twice** at the target.

A consumer receiving:

```json
{
  "eventId": "EVT-O1001-0001",
  "aggregateId": "O1001",
  "aggregateVersion": 1,
  "eventType": "OrderCreated"
}
```

may record:

```text
ConsumerName + EventId -> PROCESSED
```

Yet the boundary must be placed properly.

### 18.1. Wrong pattern: marker before effect

```text
Insert inbox E1001 = PROCESSED
Crash
Update search never happens
```

Retries see it already marked processed and skip it; the projection misses data.

### 18.2. Wrong pattern: effect before marker

```text
Increment revenue +500,000
Crash
Insert inbox marker never happens
```

Retries add `+500,000` again; totals corrupt.

### 18.3. Safer patterns

If the target supports transactions:

```text
BEGIN TARGET TRANSACTION

IF eventId already processed:
    no-op
ELSE:
    apply projection/business effect
    insert inbox marker

COMMIT
ACK broker
```

If the target lacks atomic multi-item transactions, you can:

- Embed event ID/version inside the same atomic document/item.
- Use full-state `upsert` guarded by version instead of blind delta increments.
- Build stateful workflows for safe retries.
- Maintain a ledger and reconciliation process.

No single generic inbox pattern fits every NoSQL store identically.

## 19. Full-State Projections and Version Guards

For search or cache-derived state, one option is emitting events carrying an **authoritative state snapshot** plus revision:

```json
{
  "eventId": "EVT-O1001-V8",
  "orderId": "O1001",
  "version": 8,
  "state": {
    "status": "CONFIRMED"
  }
}
```

The consumer applies state only if the incoming version exceeds the stored version.

```text
Current projection: version=9, CANCELLED
Incoming event:     version=8, CONFIRMED

Result: drop event v8, keep v9
```

### 19.1. Atomic condition

The version check and target document update must be atomic within the supported scope so two consumers never both read an old version and write out of order.

### 19.2. Full-state differs from delta

An event:

```json
{
  "orderId": "O1001",
  "sequence": 8,
  "deltaAmount": 500000
}
```

is a **delta**. Never drop `seq8` simply because `seq9` arrived first if `seq8` has not been applied and the total depends on both.

You need:

- Per-aggregate sequencing.
- Gap detection.
- Ordered replay.
- `eventId` deduplication.
- Or a provably sound merge algorithm.

### 19.3. Versions are per aggregate, not cluster-wide

Version 10 of Order A cannot be compared directly to version 20 of Order B if they follow independent sequences. `createdAt` cannot replace a global commit sequence either.

## 20. Ordered Delivery: Keys and Partitions

When publishing to a broker, you usually want events for the same `orderId` routed to the same partition/log if the broker supports key routing.

```text
key=O1001:
  OrderCreated v1
  OrderConfirmed v2
  OrderCancelled v3
```

This preserves order within a partition, yet still requires:

- Consistent key routing across producers.
- Retry/producer sequence handling per protocol.
- Avoiding arbitrary repartitioning across versions.
- Consumers not processing events concurrently in ways that reorder them.
- Gap detection/replays after consumer crashes.

**A broker with ordered partition logs does not automatically give strict global ordering across partitions.**

### 20.1. Outbox polling can break ordering

If two publishers claim:

```text
Publisher A picks up v2 yet stalls.
Publisher B picks up v3 and sends first.
```

Consumers observe v3 before v2.

You need per-aggregate publish/consume rules, version guards, or appropriate serialization. Simply adding `ORDER BY createdAt` to a polling query does not guarantee **commit order** under identical timestamps, clock skew, or parallel workers.

## 21. Fan-Out Across Multiple Projections

One source event can feed:

```text
Order DB
    |
    +--> Search
    +--> Cache invalidation
    +--> Analytics
    +--> Notifications
```

Each projection has its own:

- Latency.
- Checkpoint.
- Schema.
- Retry/DLQ path.
- Recovery path.
- Consistency level.

Example for an order at v10:

| Target | Revision present | Observation |
| --- | ---: | --- |
| Order source | 10 | Authority |
| Search | 9 | Lagging by one revision |
| Cache | 10 | Invalidated/updated |
| Analytics | 8 | Backlog or batch delay |
| Notification | v10 event received | Email not guaranteed delivered yet |

Never use a single `allSynced=true` flag merely because the publisher handed off to the broker. Measuring completeness requires **per-consumer** offsets/statuses and meaningful side-effect tracking.

## 22. Outbox and Sagas: Related Yet Distinct Problems

**Outbox** solves persisting **message-publish intent** atomically with a source mutation.

**Sagas** coordinate multiple business steps, each with its own local transaction, typically involving retries and compensating actions.

Example:

```text
Create Order
    -> Reserve Inventory
    -> Authorize Payment
    -> Confirm Order
```

If inventory reservation succeeds while payment fails, the reservation must be cancelled. That is stateful **compensation**, not a rollback spanning all services.

### 22.1. Sagas still need outbox/inbox

Each service can:

1. Commit local state + outbox event.
2. Deliver message at-least-once.
3. Consumer deduplicates and applies local effect.
4. Commit local state + next outbox event.

This prevents losing workflow progress on a crash between DB write and publish.

### 22.2. Compensation can time out

`ReleaseInventory` is also an operation with an ID and potentially unknown outcome:

```text
Release RES100 -> DB commits
ACK lost
Saga retries release
```

If release is not idempotent, stock gets refunded twice. Compensating steps also need identity, atomicity, and reconciliation.

### 22.3. Never declare `COMPLETED` prematurely

`OrderCreated` does not mean `PaymentCaptured`. APIs must accurately distinguish states, such as `PENDING_PAYMENT`/`CONFIRMED`/`CANCELLED`.

## 23. Does Two-Phase Commit (2PC) Eliminate Dual Writes?

A protocol like **two-phase commit** can coordinate commits across participants when **every participant implements the protocol properly** and a transaction manager maintains recovery state.

However:

- Many NoSQL stores and brokers **do not participate** in a shared XA/2PC boundary.
- It can block or degrade availability on coordinator failures in certain topologies.
- It adds latency, locking/coordination, and operational overhead.
- It does not automatically cover email, payment HTTP APIs, or search refreshes.
- Without genuine engine/protocol support, adding `@Transactional` in Java will not conjure distributed atomicity.

### 23.1. Solution selection table

| Need | Common approach | Limitations |
| --- | --- | --- |
| Two changes inside one document/item | Atomic update / conditional write | Scoped to that item |
| Two records in one transaction-capable DB | Transaction | Engine scope, version, capacity limits |
| DB and broker | Transactional outbox + CDC/publisher | Delivery can duplicate |
| DB and search | Source CDC/outbox + versioned projector | Eventual index; needs rebuilds |
| DB and cache | Cache-aside / event invalidation | Has stale windows |
| Multiple services with side effects | Saga + idempotent steps/outbox | Compensation is not rollback |
| Two transactional resources supporting coordinated commit | 2PC/XA if truly suitable | Complexity and availability |
| Event-first architecture | Durable log as source + projections | Requires log replay and evolution |
| Large analytics reporting | CDC/batch export + watermarks/reconciliation | Latency and snapshot semantics |

No single pattern optimizes all data. Choose based on invariants, freshness, RPO/RTO, and operational cost.

## 24. "Exactly Once" Must State Its Exact Scope

A system may advertise:

- Exactly-once processing inside a stream engine.
- Idempotent producers inside a broker.
- Transactional processing between input and output topics.
- Atomic multi-document transactions inside NoSQL.

Each guarantee carries a **strictly defined boundary**.

For example:

```text
Kafka transaction commits output topic
MongoDB UpdateOrder in external system
```

do not automatically share one transaction. Crashing between them can produce duplicate or missing effects depending on implementation.

A verifiable phrasing is:

> "Events are delivered at-least-once; consumers combine `eventId` with an atomic inbox/effect so one logical event never produces duplicate business effects within the committed data and retention window."

### 24.1. Exactly-once delivery vs. exactly-once effect

- **Delivery** concerns broker transport.
- **Processing** concerns pipeline offset/state accounting.
- **Business effect** concerns how many times an Order, Payment, or Inventory actually changed.

Never promote a transport-level promise into a business-level guarantee without proof.

## 25. What Is Reconciliation?

**Reconciliation** is a periodic or event-driven process to **detect and repair divergence** between an authoritative source and related targets.

For example:

```text
Order DB:    O1001 version=8 status=CONFIRMED
Search:      O1001 version=7 status=PENDING
```

Reconciliation concludes Search must advance to version 8.

Yet if:

```text
Order DB:    O1001 deleted version=9
Search:      O1001 version=8 status=CONFIRMED
```

a delete/tombstone must remove the document from Search—never restore v8 from stale cache back into the source.

### 25.1. Reconciliation is not just replaying everything

Replaying events is **one repair mechanism**. Reconciliation includes:

- Defining comparison scope.
- Knowing the authority.
- Measuring drift.
- Separating normal lag from lost data.
- Choosing the repair action.
- Recording audit trails.
- Verifying post-repair state.

Without knowing which side holds truth, blind replays amplify corruption.

### 25.2. Reconciliation is a permanent architectural pillar

Even with outboxes, CDC, and retries, drift still happens from:

- Consumer bugs.
- Botched schema migrations.
- Message retention expiring before processing.
- Manual source edits bypassing events.
- One-sided backup restores.
- Unpropagated TTL/deletes.
- Faulty access filters or routing rules.
- Lost checkpoints.
- Poison events stranded in DLQs.
- Clients writing outside the integration path.

**"Having an outbox" never removes the need to measure and reconcile.**

## 26. Divergence Types to Distinguish

| Type | Example | Interpretation |
| --- | --- | --- |
| **Missing target** | Source has O1001, Search lacks it | Missing projection |
| **Orphan target** | Search has O1002, Source lacks it | Pre-commit event, missed delete, or stale source read |
| **Stale target** | Source v8, target v6 | Lag or missed updates |
| **Future target** | Target v10, source v8 | Stale source read, rollback/restore, bug, or mismatched version scope |
| **Value mismatch** | Same version, different status | Mapper/schema bug, corruption, or wrong authority |
| **Duplicate side effect** | Revenue counted twice | Missing consumer deduplication |
| **Ordering gap** | Has v9, missing delta v8 | Event ordering/replay issue |
| **Delete mismatch** | Source tombstone, target still active | Failed delete propagation |
| **Schema mismatch** | Consumer drops new field | Broken schema evolution |
| **Authorization mismatch** | Tenant A sees Tenant B's data | Both inconsistency and security incident |
| **Lag within SLO** | Search lags 1s under a 5s SLO | Potentially normal |
| **Unresolved unknown** | Lost broker ACK, send status unclear | Needs ID-based lookup/retry |

A missing target record **is not automatically a permanent error**. Check watermarks, TTLs, tombstones, and read consistency before concluding.

## 27. Choosing Reconciliation Keys and Versions

Reconciling by key:

```text
tenantId + aggregateType + aggregateId
```

is far more reliable than comparing display names or timestamps.

Example:

```json
{
  "tenantId": "T01",
  "orderId": "O1001",
  "sourceVersion": 8,
  "projectionVersion": 7
}
```

Requirements:

- Stable logical primary key.
- Tenant/ownership scope.
- Source revision/sequence.
- Canonicalized content hash when needed.
- Watermark/snapshot cutoff.
- Delete/tombstone state.
- Schema mapping version.

### 27.1. Hashes only help with consistent canonicalization

Two records can be logically identical yet differ in JSON bytes:

```json
{"amount":100,"currency":"VND"}
```

and:

```json
{"currency":"VND","amount":100}
```

Hashing raw JSON bytes fails on property ordering. Canonicalize types, timezones, null/missing semantics, monetary units, Unicode normalization, and projected fields per schema.

### 27.2. Projections intentionally omit fields

Search might exclude `internalAuditNotes`, so hashing the entire source document against the search document will always differ. Compare **only fields in the projection contract**.

### 27.3. Revisions must share the same origin

Do not compare:

```text
MongoDB Order version=8
Search indexing attempt count=10
```

as equivalent versions. Projections must store **`sourceVersion`**, not merely local reindex counters.

## 28. Reconciliation Must Not Stop at Count Comparisons

A naive check:

```text
MongoDB orders count = 1,000,000
Search docs count = 1,000,000
```

can still be wrong:

```text
Source has A, Search misses A.
Search has B, Source already deleted B.
```

Two opposite errors cancel out in total counts.

### 28.1. Layered checks

1. Total counts per region/tenant/time bucket.
2. Counts by status/version.
3. Per-bucket hashes/checksums using sound canonicalization.
4. Key-level diffs for mismatched buckets.
5. Field-level diffs per projection contract.
6. Delete/tombstone and orphan checks.
7. Post-repair verification.

### 28.2. Per-bucket hashing

One technique:

```text
Bucket = hash(orderId) modulo 256
```

Each side computes a count and valid digest over `(orderId, sourceVersion, normalizedProjectedFields)` in that bucket. When digests differ, drill down into keys in that bucket.

Note that digests over **unordered sets** require canonical ordering or sound commutative summaries; naive XOR/sum hashes can collide and offer no absolute proof.

### 28.3. Merkle trees and anti-entropy

Some systems use Merkle trees or hierarchical digests to locate divergent ranges without transferring every record. Align carefully on:

- Key ranges.
- Snapshots/versions.
- Hash rules.
- Deletes/tombstones.
- Tree rebuild/caching.
- Failure and collision assumptions.

These structures **locate divergence efficiently**; they do not decide which copy is authoritative.

## 29. Watermarks and Consistency Cuts

Live systems continuously accept writes. If reconciliation reads the source at 10:00 and the target at 10:03, mismatches may reflect **two different points in time**.

Establish a comparison cut:

```text
Source snapshot at revision R
Target applied through revision R
```

or an equivalent contract.

### 29.1. Do not fabricate a watermark from the latest event

Seeing event version 100 does not prove a consumer processed **every event 1..99** across partitions, gaps, retries, or out-of-order deliveries.

A trustworthy watermark specifies:

- Scope: partition/shard/aggregate/region.
- Contiguously processed offsets.
- Gap handling policy.
- Source commit position reached.
- Multi-partition transaction rules if any.

### 29.2. Avoiding false positives

If the target lags 5 seconds within its SLO, immediately auditing writes younger than 5 seconds floods alerts.

A policy:

```text
Only compare records older than safe watermark/cutoff
AND with no pending in-flight projection
```

reduces noise, provided the cutoff is grounded in measured lag, completeness, and business SLOs rather than an arbitrary guess.

### 29.3. Snapshot export + CDC catch-up

Rebuilding a large projection:

1. Pick a consistent snapshot or source watermark.
2. Export source data under supported consistency.
3. Load into the new projection.
4. Replay CDC from the aligned checkpoint per protocol.
5. Deduplicate and apply revision guards.
6. Wait until the projection reaches the target watermark.
7. Verify and cut over read traffic.

Skipping CDC replay between snapshot and cutover loses all writes occurring during the backfill.

## 30. One-Way Reconciliation Pseudocode

Suppose Order DB is authoritative and Search is a projection storing `sourceVersion` per document.

```text
for each sourceOrder in sourceSnapshotOrStableScan:
    target = search.getByBusinessId(sourceOrder.id)

    if sourceOrder.isDeleted:
        repairDeleteIfTargetOlder(
            id=sourceOrder.id,
            deletedAtVersion=sourceOrder.version
        )
        continue

    if target is missing:
        enqueueUpsert(sourceOrder, sourceOrder.version)
        continue

    if target.sourceVersion < sourceOrder.version:
        enqueueUpsert(sourceOrder, sourceOrder.version)
        continue

    if target.sourceVersion == sourceOrder.version:
        if normalizedProjection(target) !=
           normalizeForSearch(sourceOrder):
            flagMappingMismatch()
        continue

    if target.sourceVersion > sourceOrder.version:
        investigateSnapshotLagOrVersionScope()
```

In addition to a source scan, you need a **reverse scan** to catch target documents whose source records were deleted or moved ownership.

### 30.1. Repairs must be safe under concurrency

While a worker repairs the target using source v8, a live consumer may just have applied v9.

If the v8 repair overwrites unconditionally, the target **regresses**.

Always repair with **target-side version checks**, or route repairs through the same ordering-guarded pipeline.

### 30.2. Never repair via blind delete/insert

A target `DELETE` racing against a fresh `UPSERT` can delete a valid document. Use versioned tombstones or engine-supported conditional semantics.

## 31. Reverse Reconciliation and Orphan Documents

Scanning only the source finds:

```text
Source exists -> Target missing/stale
```

yet misses:

```text
Source deleted -> Target still exists
```

if the source performed physical deletion with no tombstone remaining.

### 31.1. Two-way comparison

```text
Forward:
  Source -> Target
  Find missing/stale targets

Reverse:
  Target -> Source
  Find orphan targets
```

During reverse scans, **never treat `NOT_FOUND` from a stale replica as proof to delete immediately**. Verify authority consistency, delete retention, and snapshot timing.

### 31.2. Tombstones and delete ledgers

A design might store:

```json
{
  "aggregateId": "O1001",
  "version": 9,
  "deleted": true,
  "deletedAt": "2026-11-14T10:30:00Z"
}
```

and emit:

```text
OrderDeleted O1001 version=9
```

The consumer records version 9 and deletes/hides the projection. If `OrderUpdated v8` arrives late afterward, it must not restore the document.

If tombstones expire earlier than replay/restore windows, old data can **resurrect**.

### 31.3. Soft delete vs. hard delete

- **Soft delete** preserves markers to guard deletion semantics.
- **Hard delete** removes bytes per retention/privacy rules.

These goals can conflict when preventing resurrection clashes with erasing personal data. You may need tombstones holding only policy-approved non-sensitive hashed IDs/references, minimal metadata, and deletion verification.

Never retain PII indefinitely under the excuse of "reconciliation."

## 32. Idempotency Across Boundaries

One business operation:

```text
operationId = CREATE-T01-R100
```

travels across:

```text
Order source
Outbox event
Broker envelope
Inventory consumer
Payment step
Search projection
```

Yet not every layer uses **the same key with the same meaning**.

| ID | Scope | Purpose |
| --- | --- | --- |
| `operationId` | One business intent | Prevents user retries from creating two orders |
| `orderId` | One aggregate | Routes events, queries state |
| `eventId` | One domain event | Deduplicates event delivery |
| `paymentProviderKey` | Provider operation | Prevents double capture at provider |
| `reservationId` | One reservation | Prevents double release/reserve |
| `sourceVersion` | One aggregate version | Blocks stale updates |
| `traceId` | One trace | Diagnostics—**never** a dedup key |

**Trace IDs usually change per attempt and must not replace operation IDs.** A retried HTTP request can carry a new trace ID while representing the same intent.

### 32.1. Same key, different payload

If the first `R100` request specifies `quantity=2` and a retry sends `R100` with `quantity=5`, the system must detect the conflict instead of silently returning the prior result as if both matched.

Persist a request hash / canonicalized business fingerprint scoped by tenant and operation type.

## 33. Retries and Backoff: Do Not Amplify Outages

A request can be retried at:

```text
HTTP client: 2 attempts
Gateway: 2 attempts
Service: 3 attempts
Database driver: 2 attempts
Broker publisher: 4 attempts
```

Poorly coordinated layers multiply attempts per intent.

### 33.1. Principles

- Assign one clear owner for each retry class.
- Preserve operation IDs / event IDs across every attempt.
- Enforce end-to-end deadlines and retry budgets.
- Use exponential backoff + jitter where appropriate.
- Never retry validation or business rejections.
- Distinguish conflicts, throttling, network timeouts, and unknown commits.
- Use circuit breakers / admission control to prevent retry storms.
- Track `attempts / logical operation`.

### 33.2. Never delete an outbox event just because it retried too many times

On repeated publish failures, move the event to quarantine/DLQ. Never **discard an unsent event** if business guarantees demand eventual delivery.

A poison event needs:

- Error reason.
- Payload/schema reference.
- Manual or automated repair procedure.
- Replay after fixing consumer/serializer.
- Audits and checkpoints.
- Source reconciliation.

### 33.3. Timeout after commit

An HTTP client may time out after source + outbox commit. Retrying with a new ID creates two orders. **An outbox does not replace idempotency on the `CreateOrder` API.**

## 34. Not All Dual Writes Carry Equal Risk

Compare three paths:

```text
A. Save Order -> Invalidate cache
B. Save Order -> Update search
C. Save Order -> Capture payment
```

Severity differs sharply:

- Cache staleness for a few seconds may be acceptable under contract.
- Search lag can be surfaced and repaired via replay.
- Double payment capture has direct financial impact, requiring idempotency, ledgers, and provider reconciliation.

### 34.1. Pick guarantees per data flow

| Flow | Authority | Can be stale? | Safeguard |
| --- | --- | --- | --- |
| Catalog → Cache | Catalog DB | Depends on field | TTL/invalidation/versioning |
| Order → Search | Order DB | Usually within SLO | Outbox/CDC, replay |
| Order → Analytics | Order DB or ledger | Per watermark | CDC/rollup/reconcile |
| Inventory → Reservation | Inventory authority | Never during hold | Atomic conditional ops/owner |
| Payment → Order state | Provider/ledger per step | `PENDING` okay, no double charge | Saga + provider idempotency |
| User ACL → Search filter | Authorization source | Stale grants are dangerous | Authoritative authz / fail-closed |
| Order → Email | Order status | Email can lag | Outbox + send dedup |
| User delete → Derived stores | Privacy deletion authority | Within policy deadline | Tombstones, replay, audits |

Do not apply a blanket "async publish for everything" when business rules require **synchronous decisions at the source**.

## 35. Cache-Aside and Dual-Write Races

An application runs:

```text
1. Update Order DB
2. Delete cache key
```

If DB update commits while cache deletion fails, the cache serves stale state.

A subtler, nastier race:

```text
Reader misses cache
Reader fetches old DB state v7
Writer commits v8
Writer deletes cache
Reader fills cache with v7
```

Despite invalidation by the writer, a slow reader **writes stale data back into the cache**.

### 35.1. Mitigations

- Versioned cache entries.
- Conditional cache writes gated on source version.
- Short TTLs with explicit freshness contracts.
- Invalidation via CDC/outbox with replay.
- Bypassing cache for read-your-writes flows.
- Coalescing cache misses and guarding refresh races.
- Immutable/versioned keys where applicable.

### 35.2. Caches are never invariant authorities

A cached `stock=5` can be stale. Never let it approve 5 reservations if the source is down to `stock=1`.

Decisions involving stock, money, or permissions must rely on authoritative conditional operations as business rules dictate.

## 36. Dual Writes with Elasticsearch/OpenSearch

A catalog API:

```text
MongoDB Product
Elasticsearch Product document
```

If the API writes both directly:

```text
Mongo update success
Search index timeout
```

it is unclear whether search received the write. Retrying indexing can be safer with **stable document IDs and full-state updates**, yet stale-version reordering still threatens.

### 36.1. Out-of-order arrivals

```text
Source product version 7 -> Search update delayed
Source product version 8 -> Search update applied
Delayed version 7 arrives
```

Without a guard, search regresses to v7.

Carry `sourceVersion` and use conditional updates / external versioning supported by your Elasticsearch/OpenSearch release. **Verify syntax and semantics for your exact version**; never treat client `updatedAt` as an authoritative version.

### 36.2. Search ACK vs. visibility

A successful index request does not guarantee immediate search visibility due to refresh policies. Distinguish:

- Write accepted/persisted.
- Searchable visibility.
- Projection applied version.
- Query routing / replica freshness.

### 36.3. Rebuilding without losing live updates

When rebuilding an entire index, use snapshot + CDC catch-up/watermarks, then swap aliases or switch routing per contract. Never delete a live index and rebuild from scratch without rollback, security, and consistency plans.

## 37. Reconciling Aggregates/Analytics: Double-Counting Bugs

An `OrderPaid` event for 500,000 VND is delivered twice by the broker.

Consumer:

```text
revenue[2026-11-14] += 500000
```

runs twice, inflating revenue by 1,000,000 VND.

### 37.1. Deduplicate by event ID

One pattern:

```text
eventId E1001 unique
IF E1001 not processed:
    increment revenue
    mark E1001 processed
```

Check + increment + marker must be atomic or replaced by an equivalent idempotent mechanism. Querying a marker and updating separately still leaves race/crash gaps.

### 37.2. Recompute from the ledger

For critical figures, reconcile:

```text
Source authoritative paid orders / ledger entries
    vs
Analytics aggregate by day/currency/tenant
```

Account for:

- Refunds and chargebacks.
- Duplicate event deliveries.
- Late-arriving events.
- Currency and FX rate policies.
- Day boundaries and timezones.
- Reversal/adjustment entries.
- Snapshot/closing watermarks.

### 37.3. Audits differ from real-time dashboards

Dashboards may be eventual or approximate. Closed accounting reports demand snapshots, ledgers, and exact reconciliation.

Never treat an analytics or search counter as proof that payment settled.

## 38. Reconciling Across Multiple Regions

Example:

```text
Order source Region A version=10
Projection Region B version=9
```

The discrepancy may simply be normal **cross-region replication lag** per contract rather than lost events.

Before repairing:

1. Check replication release/mode.
2. Inspect per-region watermarks.
3. Confirm the authoritative writer/owner.
4. Rule out ongoing migrations, rebalances, or failovers.
5. Check whether the read path hit a stale replica.
6. Repair only once you confirm the target truly lacks data relative to a safe source cut.

### 38.1. Active-active and conflicts

If both Region A and Region B accept writes for the same key, comparing `updatedAt` clocks is unsafe. Define explicit conflict, merge, or ownership policies.

### 38.2. Failovers heighten ambiguity

A write is ACKed locally in Region A before replicating to B; A fails and B promotes. When the client retries in B, A's idempotency record may not exist in B.

Align durability, replication, and ownership with RPO and global uniqueness requirements—never rely solely on a local TTL marker in Region A.

### 38.3. Fencing

When ownership moves from A to B:

```text
A ownerEpoch=41
B ownerEpoch=42
```

The data store must reject writes from owner 41 once epoch 42 takes over under an authoritative protocol. Otherwise an old worker can overwrite data after repair completed.

## 39. Heavy Reconciliation Jobs Can Overload Production

Scanning 100 million documents while reading search simultaneously can trigger:

- Massive read IOPS spikes.
- Cache hit-ratio drops.
- Heavy cross-region egress.
- Throttling of live transaction traffic.
- GC and memory pressure.
- Overloaded search coordination nodes.
- Timeouts causing self-inflicted job retries and load multiplication.

### 39.1. Design bounded reconciliation

- Partition by shard, tenant, or key range.
- Checkpoint per range.
- Bound concurrency and rates.
- Use proper API cursors/pagination.
- Project only needed fields.
- Compare per-bucket digests first, then drill down.
- Avoid cluster-wide full scans during peak hours.
- Support pause and resume.
- Measure bytes, items/sec, errors, and lag.

### 39.2. Checkpoints must advance safely

If a job checkpoints "processed through key K" before repairs persist durably, a crash skips unrepaired keys.

Conversely, checkpointing after repair may reprocess a key on restart—so repairs must be **idempotent**.

### 39.3. Avoid unstable offset pagination

Under continuous inserts and deletes, `offset=100000` skips or duplicates rows. Use key-range, keyset cursors, or snapshots as supported by the engine, and handle shard migrations.

## 40. A Practical Integration Architecture

Design for an ordering application:

```mermaid
flowchart TD
    C["Client, idempotencyKey R100"] --> API["Order API"]
    API --> TX["MongoDB transaction"]
    TX --> O[("Orders")]
    TX --> X[("Outbox")]
    X --> CDC["Change stream / publisher"]
    CDC --> B[("Broker")]
    B --> I["Inventory consumer"]
    B --> S["Search consumer"]
    B --> A["Analytics consumer"]
    I --> IDB[("Inventory authoritative DB")]
    S --> IDX[("Search index")]
    A --> AGG[("Revenue read model")]
    O --> REC["Reconciliation worker"]
    X --> REC
    IDB --> REC
    IDX --> REC
    AGG --> REC
```

### 40.1. Order creation flow

1. Client generates `R100` and preserves it across retries.
2. Order API validates tenant and payload.
3. DB transaction commits Order `O1001` + event intent `E1001`.
4. API returns created/pending matching business state; never promise inventory/payment completion before confirmation.
5. Publisher delivers `E1001` at-least-once.
6. Consumers apply effects using inboxes and conditional writes.
7. Each consumer emits its outcome/next event once its local transaction commits.
8. Order workflow transitions states per events and guards.
9. Reconciliation worker audits pending, missing, and lagging items.
10. Search and analytics publish freshness and watermarks.

### 40.2. Potential failures

| Failure | Safe behavior |
| --- | --- |
| API crashes before source commit | Client retries with same `R100` |
| API crashes after commit | Order + outbox persist; publisher continues |
| Publisher loses ACK | Republishes `E1001`; consumers deduplicate |
| Consumer crashes after effect, before ACK | Redelivery guarded by inbox/version |
| Event v9 arrives before v8 | Handled by ordering/gap/full-state policy |
| Search index lost | Rebuilt from snapshot + CDC |
| Payment provider times out | Looked up using same provider operation key |
| Outbox backlog grows | Alert, backpressure, capacity/replay |
| Projection data corrupted | Reconciled source → target with version guards |
| Source failover | Verify durability and idempotency owner |

## 41. Observability and Related SLOs

Metrics should separate requests, source commits, broker delivery, and target application.

| Illustrative metric | Meaning |
| --- | --- |
| `business_operations_total` | Count of logical intents |
| `source_commit_success_total` | Confirmed source operations |
| `source_unknown_outcome_total` | Source writes with ambiguous outcomes |
| `outbox_pending_count` | Unpublished event intents |
| `outbox_oldest_pending_age_seconds` | Age of oldest pending event |
| `outbox_publish_attempts_total` | Broker send attempts |
| `outbox_publish_errors_total` | Errors by category |
| `broker_delivery_lag_seconds` | Lag by consumer group |
| `consumer_duplicate_events_total` | Duplicate events detected |
| `consumer_apply_failures_total` | Application failures |
| `consumer_sequence_gap_total` | Revision/offset gaps |
| `projection_source_lag_seconds` | Source → read-model freshness |
| `reconciliation_scanned_total` | Records compared |
| `reconciliation_mismatches_total` | Mismatches by type |
| `reconciliation_repairs_total` | Verified repairs |
| `reconciliation_unresolved_total` | Mismatches needing investigation |
| `dead_letter_pending_count` | Poison events |
| `last_successful_checkpoint_age` | Progress health |
| `duplicate_business_effect_total` | Detected duplicate logical side effects |
| `delete_propagation_lag` | Deletions not yet applied to projections |

Metric names are design examples, not mandatory MongoDB/DynamoDB/Kafka API names.

### 41.1. Separate SLOs

- **Source write SLO:** API commits source within p99 100 ms.
- **Projection freshness SLO:** 99.9% of changes appear in search within 5 seconds.
- **Outbox delivery SLO:** 99.99% of events accepted by broker within deadline.
- **Reconciliation SLO:** mismatches older than 15 minutes verified/repaired or escalated.
- **Business completion SLO:** Orders reach final confirmation within business deadline.

Numbers are examples only, not universal standards.

### 41.2. Do not measure only processed events

If a connector dies and stops ingesting new events, a lag histogram covering only **completed events** can still look healthy.

Also measure:

- Age of oldest pending event.
- Age of last checkpoint.
- Backlog size.
- Latest source position vs. consumer position.
- Event completeness per scope.

### 41.3. Bound cardinality and PII

Never put raw `orderId`, `userId`, or `eventId` into metric labels. Keep them in access-controlled, retention-bounded traces/logs; metrics should use operation type, consumer, result class, region, and shard/tenant tier where cardinality stays safe.

## 42. Alerts and Runbooks When Target Diverges from Source

A useful alert:

```text
ALERT OutboxStalled

IF oldestPendingEventAge > allowedDeliverySLO
AND pendingEventCount > 0
FOR 5 minutes
```

Another alert:

```text
ALERT ProjectionMismatchPersistent

IF mismatchesOlderThanSafeWatermark > threshold
FOR 10 minutes
```

These are pseudocode, not copy-paste PromQL.

### 42.1. Runbook: mismatch detected

1. Identify the authority and affected projection.
2. Scope authorized tenants, time windows, and aggregate IDs.
3. Inspect source commit evidence and versions.
4. Inspect outbox records and event IDs.
5. Inspect publisher ACKs, offsets, and checkpoints.
6. Inspect broker retention, delivery lag, and DLQs.
7. Inspect inbox/dedup records and target applied versions.
8. Inspect deletes, tombstones, and schema mappings.
9. Distinguish normal SLO lag from genuine missing data.
10. Repair/replay with version guards—never blind-write.
11. Verify target against a safe watermark.
12. Record audit trail, root cause, and preventive actions.

### 42.2. When is priority critical?

- Revoked permissions still granted by a stale projection.
- Payment/ledger errors or double captures.
- Inventory double-reserved.
- Privacy-erased data still present in targets past policy deadlines.
- System returns `COMPLETE` before a mandatory step ran.
- Mismatches climb unboundedly as CDC retention nears expiry.

Never dismiss every mismatch as "search is just slightly slow"; severity depends on **invariants**.

## 43. Testing Failures Between Two Writes

Safety cannot be verified with happy-path integration tests alone.

### 43.1. Fault-injection matrix

| Injection point | Expected behavior |
| --- | --- |
| Before source commit | No false committed event |
| During source commit, ACK lost | Retry with same operation ID; never create two Orders |
| After source commit, before outbox commit | No split state if sharing proper transaction |
| After outbox commit, before HTTP response | API retry returns prior outcome |
| Publisher before broker send | Outbox remains pending and retries |
| Broker commits, publisher loses ACK | Event replays; consumer is idempotent |
| Publisher crashes before marking `SENT` | No lost event; retry handles it |
| Two publishers claim same event | No double business effect |
| Event v9 arrives before v8 | Projection never regresses or drops required deltas |
| Consumer commits effect, broker ACK lost | Redelivery never applies effect twice |
| Consumer marks inbox before effect then crashes | Test catches broken design |
| Poison schema event | Goes to DLQ/quarantine; never silently vanishes |
| CDC checkpoint before publish | Test exposes event-loss bug |
| Source snapshot + change stream replay | No gap between snapshot and live stream |
| Source delete, target lagging | Proper tombstone; no resurrection |
| Target restarts from old backup | Reconciles and replays |
| Source failover / cross-region lag | Preserves idempotency and owner semantics |
| Reconciliation races with live events | Repair never overwrites newer versions |
| Concurrent duplicate HTTP requests | Single logical operation |
| Payment provider timeout | Never captures twice |

### 43.2. Testing precautions

Run approved destructive tests only in isolated environments with rollback/recovery; never intentionally sever a production database or broker network to prove a point.

### 43.3. Test stale-read false positives too

Source writes `O1001` while target/search has not indexed it yet. Reconciliation runs early and tries to fix it.

Expected outcome: the job respects watermarks/lag, repairs idempotently or waits for a safe cutoff, never overwrites newer versions, and never triggers mass false alarms.

## 44. Common Anti-Patterns

| Anti-pattern | Why it fails | Better approach |
| --- | --- | --- |
| Treating DB write then publish in one method as atomic | Two commit boundaries | Outbox + transaction at source |
| Publishing before DB write is safe | Can emit phantom events | Clear event intent/commit semantics |
| `try/catch` compensating delete as rollback | Crashes, lost ACKs, consumer already ran | Saga and idempotent compensation |
| Relying on `finally` to finish W2 | Process can be killed | Durable outbox/recovery |
| Retrying with a fresh ID | Duplicate business effects | Stable operation ID |
| Marking `SENT` before broker ACK | Events can be lost | Mark after ACK, dedup downstream |
| Assuming marking `SENT` after ACK is exactly once | Crash can republish | Stable `eventId` + consumer dedup |
| Consumer writes `PROCESSED` before effect | Crash skips effect | Atomic effect + inbox |
| Consumer applies effect before marker | Crash doubles effect | Atomic effect + inbox |
| Broker ACK means Search indexed it | Two separate stages | Consumer apply/watermarks |
| Using event `createdAt` as global order | Clock skew, concurrent commits | Aggregate versions / log offsets |
| Local top event v9 means v1..v8 all arrived | Gaps and out-of-order exist | Contiguous checkpoints |
| Search `NOT_FOUND` proves DB has no record | Eventual projection | Read the authority |
| Source count = target count means synced | Missing and orphans cancel out | Key/revision/digest comparison |
| Repairing source v8 over target v9 | Race leaves stale state | Conditional versioned repair |
| Skipping reverse scans | Misses orphan docs | Two-way scans / reliable tombstones |
| Rebuilding index from snapshot alone | Drops writes during build | Snapshot + CDC catch-up |
| Deleting tombstones immediately on source delete | Old events resurrect data | Retention and delete ledgers |
| Assuming 2PC needs only a Java annotation | Participants may not support it | Pick a real supported protocol |
| Assuming broker exactly-once means payment exactly-once | Different guarantee scopes | Provider idempotency/reconciliation |
| Outbox removes need for reconciliation | Bugs, restores, TTLs, manual writes still happen | Periodic reconciliation |
| Triggering immediate repairs on any lag | Lag may sit inside SLO | Watermarks / safe cutoffs |
| Unbounded reconciliation scans in production | Causes overload/timeouts | Rate limits / checkpoints |
| Assuming cache invalidation alone suffices | Cache refill races | Versioned cache/invalidation |
| Using a Redis flag to protect another DB's transaction | Not atomic across two systems | Source atomicity/workflows |
| Dumping all sensitive fields into events | Broadens exposure | Minimize payloads / access control |

## 45. Integration Design Process to Avoid Dual Writes

### Step 1 — Identify business effects

List every change required when an operation is accepted:

```text
Create Order
Reserve Inventory
Capture Payment
Search projection
Analytics
Email
```

Separate steps **mandatory to confirm completion** from projections and eventual side effects.

### Step 2 — Draw commit boundaries

For each operation, identify where transactions end. Two calls inside one method do not automatically share a transaction.

### Step 3 — Assign authority and operation IDs

Designate the source of truth for each state. Attach stable operation IDs, aggregate IDs, and event IDs for retries and deduplication.

### Step 4 — Leverage single-source atomicity

Where supported by the database, commit business state + outbox in one transaction; for single-document/item stores, consider embedded event intents.

### Step 5 — Choose message emission mechanism

Polling outbox, CDC stream, or durable log. Design checkpoints, resume, retention, backoff, schemas, and publisher ownership.

### Step 6 — Build idempotent consumers

Event IDs, inboxes, version guards, atomic applies, failover handling, and retries when ACKs drop.

### Step 7 — Choose processing order

Per-aggregate sequencing, partition keys, and rules for gaps and out-of-order events.

### Step 8 — Design multi-step workflows

For payments, inventory, and third-party APIs, build saga state, idempotent provider references, terminal outcomes, and compensation.

### Step 9 — Define freshness contracts

Every projection has an SLO, lag metric, and watermark; UIs never promise instant reads on eventual views.

### Step 10 — Design reconciliation from the start

Sources, keys, versions, snapshots/cutoffs, diff algorithms, forward/reverse scans, versioned repairs, checkpoints, and audits.

### Step 11 — Protect privacy and tenancy

Minimal event payloads, consumer authorization, tombstones, deletion propagation, and log retention.

### Step 12 — Bound recovery load

Batch sizes, bounded concurrency, rate limits, pause/resume, DLQs, retry budgets, and alerts.

### Step 13 — Fault injection

Commit-success/ACK-lost, crash windows, duplicate deliveries, out-of-order events, restores, and reconciliation races.

### Step 14 — Measure outcomes by business truth

An event sent 5 times yet producing 1 logical order effect is healthy; a pretty API p99 alongside unbounded stuck pending payments is not.

## 46. Production Readiness Checklist

- **Are there any commit boundaries straddling two systems?**
- **If the process dies between two calls, does data diverge?**
- **If W1 or W2 times out after committing, how do retries behave?**
- **Are operation IDs stable across client retries and failovers?**
- **Are business state and event intent persisted atomically?**
- **Under what scenarios could the outbox publisher drop or duplicate events?**
- **When a broker ACK is lost, does the event ID stay identical?**
- **Are inbox and business effects atomic or equivalently idempotent?**
- **Do consumers handle v9 arriving before v8?**
- **Do targets store `sourceVersion`/metadata sufficient for repair?**
- **Are deletes, tombstones, and TTLs synchronized?**
- **Do schema errors and poison events route to a replayable DLQ?**
- **Is the source of truth defined for every state?**
- **Are Search or Cache ever used to approve authoritative writes?**
- **Does reconciliation compare against a consistent snapshot/watermark rather than drifting live reads?**
- **Are both forward and reverse reconciliation included where needed?**
- **Do repairs handle races with live events via version guards?**
- **Does outbox/CDC retention cover worst-case outages?**
- **Can projections rebuild from snapshots + CDC catch-up?**
- **Do cross-region failovers preserve uniqueness and ownership?**
- **Do metrics track pending age, backlog, consumer lag, and mismatches?**
- **Do retries and repairs enforce bounded load and audit logs?**
- **Are privacy, tenant isolation, and deletion policies enforced?**
- **Do business SLOs distinguish source commit from end-to-end completion?**

## 47. Practice Exercises

### Exercise 1 — Two writes: DB then Kafka

Code runs `saveOrder(); publishOrderCreated();`. The process crashes right after `saveOrder()`.

**Question:** What state are the two systems in? Should you fix it by reversing the order?

**Hint:** Source has the Order; broker misses the event. Reversing introduces phantom-event risk.

### Exercise 2 — Publish timeout

Broker persisted `E1001`, response dropped, publisher retries `E1001`.

**Question:** How many times can consumers receive it? What safeguards are needed?

**Hint:** Duplicates are possible; stable `eventId` + idempotent consumer/inbox.

### Exercise 3 — Marking `SENT` at the wrong time

Worker marks `SENT` before sending, then crashes.

**Question:** What is the risk?

**Hint:** Event is permanently forgotten unless reconciled.

### Exercise 4 — Outbox atomicity

Order and Outbox are two MongoDB collections; the app executes two `insertOne` calls with no transaction.

**Question:** Is this a transactional outbox?

**Hint:** Not yet; an actual engine-level atomic boundary is needed.

### Exercise 5 — Transaction callback retries

A callback creates an Order and sends an email; the MongoDB driver may retry the callback.

**Question:** What can happen?

**Hint:** Emails can send multiple times; use an outbox and avoid external side effects inside callbacks.

### Exercise 6 — Stable event IDs

A publisher generates a fresh event UUID on each retry for the same `OrderCreated`.

**Question:** What problem do consumers face?

**Hint:** They cannot deduplicate the same logical event by `eventId`.

### Exercise 7 — Inbox marker before effect

Consumer writes `E1001 PROCESSED`, crashes before adding revenue.

**Question:** What is the bug?

**Hint:** Event is marked complete while the business effect is missing.

### Exercise 8 — Inbox effect before marker

Consumer adds revenue, then crashes before saving the inbox record.

**Question:** What is the bug?

**Hint:** Redelivery can double-count.

### Exercise 9 — Full-state versions

Projection is at v9; consumer receives snapshot v8.

**Question:** Should v8 be applied?

**Hint:** No, when guarded by authoritative aggregate versions.

### Exercise 10 — Delta gaps

Consumer receives delta `seq9` before `seq8`.

**Question:** Can `seq8` be ignored later like an old snapshot?

**Hint:** No if deltas accumulate; gap detection, replay, and ordering are needed.

### Exercise 11 — Equal counts

Source and Search both have 100 documents, yet Source has A missing from Search and Search has deleted B.

**Question:** Do counts catch the bug?

**Hint:** No; key/revision comparisons and reverse reconciliation are needed.

### Exercise 12 — Reconciliation false positives

Source is v10, Search is v9; Search lags 2 seconds under a 5-second SLO.

**Question:** Should an incident fire immediately?

**Hint:** Not necessarily; evaluate watermarks, lag policies, and safe cutoffs.

### Exercise 13 — Repair race

Reconciler reads source v8. Live consumer already applied Search v9. Reconciler writes v8 unconditionally.

**Question:** What is the bug?

**Hint:** Projection regresses; conditional/versioned repairs are required.

### Exercise 14 — Delete missing a tombstone

Source hard-deleted an Order; target still has v5; event v4 replays after a restore.

**Question:** What is the risk?

**Hint:** Data can resurrect; delete ledgers/tombstones and replay-safe semantics are needed.

### Exercise 15 — Snapshot + CDC

A team exports a snapshot at 10:00, finishes building the index at 10:20, and switches traffic without replaying CDC.

**Question:** What is lost?

**Hint:** Writes between 10:00 and 10:20 can be missing.

### Exercise 16 — Source vs. target hashes

Source has `privateNote`, which Search does not store.

**Question:** Is hashing the full source document against Search valid?

**Hint:** No; canonicalize strictly to the projection contract.

### Exercise 17 — CDC checkpoints

A connector checkpoints its offset before publishing to the broker, then crashes.

**Question:** Can events be lost?

**Hint:** Yes; checkpoint after ACK and handle duplicates.

### Exercise 18 — Outbox backlog

The event publisher stalls for 30 minutes; the lag histogram of already-published events still looks clean.

**Question:** Which metrics catch this?

**Hint:** Oldest pending event age, checkpoint age, backlog size.

### Exercise 19 — GSIs and dual writes

An application writes a DynamoDB base item and the service updates its GSI eventually.

**Question:** Is the app performing two independent writes?

**Hint:** No. That is managed index propagation under its own consistency contract.

### Exercise 20 — DynamoDB Streams duplicates

A Lambda processes the same Stream record twice.

**Question:** Where must this be handled?

**Hint:** Consumer idempotency, inbox, and version guards; never assume at-most-once.

### Exercise 21 — Cassandra batches

A team uses a `LOGGED BATCH` to write Cassandra and Kafka and calls it a distributed transaction.

**Question:** Is that accurate?

**Hint:** No. Cassandra batches do not span Kafka.

### Exercise 22 — Cache invalidation

A writer updates DB v8 and deletes cache; a slow reader writes v7 back after the delete.

**Question:** How do you mitigate this?

**Hint:** Versioned caches, conditional fill/invalidation, TTLs, and freshness policies.

### Exercise 23 — Payment timeout

Provider captures successfully yet the ACK is lost; the service generates a new provider request ID.

**Question:** What can happen?

**Hint:** Double charge. Retry or look up using the same provider idempotency reference.

### Exercise 24 — Saga compensation

Inventory reservation succeeds, payment fails; the service sends a release whose response drops.

**Question:** Can you blindly send a release with a brand-new intent?

**Hint:** Use a stable `reservationId`/`operationId` and lookup/conditional release.

### Exercise 25 — Active-active

Two regions both accept `CreateUsername("an")` on eventually consistent stores.

**Question:** Does a local outbox in each region enforce global uniqueness?

**Hint:** No; you need a global owner/constraint or a conflict policy with matching guarantees.

### Exercise 26 — Heavy reconciliation jobs

A reconciliation job scans 100 million records at peak hours and throttles the DB.

**Question:** How do you fix this operationally?

**Hint:** Bucketing, snapshots, bounded concurrency, checkpoints, rate limits, staged diffs.

### Exercise 27 — Producer vs. consumer metrics

One event is published 3 times and deduplicated twice by the consumer.

**Question:** Are there three Orders?

**Hint:** Never infer from publish attempts; measure logical business operations.

### Exercise 28 — GDPR / delete propagation

A user is deleted at the source while Search and Analytics still hold old records.

**Question:** What process is required?

**Hint:** Delete/tombstone events, per-target tracking, reconciliation, audits, and retention/privacy policies.

### Exercise 29 — Identifying the source of truth

Payment provider reports `CAPTURED`, Order DB still shows `PAYMENT_PENDING`.

**Question:** Should you update the provider to `PENDING` so both match?

**Hint:** No. Identify payment authority and reconcile internal state against provider evidence.

### Exercise 30 — Complete system design

Design `POST /orders` using MongoDB, Kafka, Elasticsearch, and an Inventory service.

**Task:** Specify operation IDs, outbox schema, atomic boundaries, publish retries, consumer inbox, versioning, caching, partial failures, reconciliation, and SLOs.

**Hint:** Source Order + outbox transaction; at-least-once publish; consumer idempotency; per-aggregate versions; CDC/polling; inventory saga; snapshot+CDC rebuild; reconcile targets against authority and watermarks.

## 48. Summary

**Dual write is not a syntax bug or a missing `try/catch`; it is an architectural hazard whenever one business intent must update two systems with independent commit decisions.** Processes can crash between W1 and W2; ACKs for W1 or W2 can disappear after commit; retries can duplicate effects; events can arrive out of order; or one projection can silently fall behind.

Effective solutions begin by **identifying authoritative sources, attaching stable operation/event IDs, and committing business state alongside outbox intent within a supported atomic boundary**, then publishing/replaying at-least-once and applying at consumers via **inboxes, conditional writes, version guards, and ordering policies**. Across multi-service business steps, use sagas/compensation and idempotency—never treat a broker transaction as proof that payments or search succeeded.

Even strong outbox/CDC architectures require **continuous reconciliation**: compare by keys and source revisions, use properly scoped watermarks/snapshots, detect missing/orphan/stale/delete mismatches, repair with version guards so newer state is never overwritten, and verify after repair. A reliable system does not merely try to prevent divergence; it **knows how to detect when two stores have drifted, determine which holds authority, and restore them to a verifiable, accurate state**.
