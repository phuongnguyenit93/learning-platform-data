# Intra-System Transactions and Business Coordination Across Multiple Services

## 1. The Problem: One "Place Order" Action, Multiple Systems Must Change

An e-commerce application has these services:

```text
                         Client
                           |
                           v
                     Order Service
                           |
          +----------------+----------------+
          |                |                |
          v                v                v
   Inventory Service  Payment Service  Notification Service
          |                |                |
          v                v                v
     Inventory DB      Payment DB       Message Provider
```

The user clicks **Place Order**. From a business standpoint, the system must:

1. Create the order.
2. Reserve sufficient product quantity.
3. Process or authorize payment.
4. Confirm the order.
5. Send notifications.
6. Release reserved resources if any step fails.

Each service may use its own NoSQL database and hold authority over its own data. When failures occur, these steps **do not necessarily succeed together or fail together**.

For example:

```text
T0: Order DB creates O100 -> succeeds
T1: Inventory DB reserves 1 unit -> succeeds
T2: Payment provider charges money -> succeeds
T3: Order Service loses connection before writing CONFIRMED
T4: Client times out, clicks "Place Order" again
```

Without disciplined handling, the system can reserve stock twice, charge twice, or leave the order `PENDING` even though the provider already captured payment.

Here **two levels must be distinguished**:

- **Intra-system transaction (local/database transaction):** the database guarantees a group of operations executes atomically within the transaction scope supported by its API.
- **Cross-service business coordination (distributed business workflow):** multiple local steps, events, and external effects must be orchestrated toward the right business state, allowing intermediate states and compensating actions.

This lesson belongs to the **Integration and Architecture** chapter, focusing on how to combine both levels properly in NoSQL: atomic updates, conditional writes, transaction APIs, outbox/inbox, Sagas, TCC, idempotency, and reconciliation.

> **Central principle:** a single database's transaction does not automatically extend across an HTTP request, a message broker, another service's database, or a payment gateway. For cross-system business processes to be accurate, you must design coordination and recovery protocols outside local transaction boundaries.

## 2. Three Questions to Answer Before Choosing an Architecture

### 2.1. What are the business invariants?

Examples:

- Never confirm two guests holding the same seat.
- Inventory must never go negative.
- One `paymentIntentId` must not be charged twice for the same intent.
- Ledger journal entries must balance according to accounting rules.
- Never ship an order unless payment is confirmed per policy.
- Never transfer ownership before preconditions hold.

Write them as clear statements rather than merely saying "we need strong consistency."

### 2.2. Where do invariants live?

For instance, `available >= 0` can be checked on a single Inventory item. Yet "if Order is `CONFIRMED`, Inventory is `RESERVED` and Payment is `AUTHORIZED`" spans **three services**.

A local transaction on Order DB can uphold Order's conditions; it does not automatically update Inventory or Payment.

### 2.3. When a failure occurs mid-way, which outcome is acceptable?

- Stop immediately and return `REJECTED`?
- Keep `PENDING` and continue processing later?
- Cancel the reservation via compensation?
- Wait for the payment gateway to confirm status?
- Refund if funds were already captured?
- Escalate to manual resolution?

This is a **business policy**, not merely a library choice.

## 3. What Is a Transaction?

A **transaction** is a group of operations processed under a defined contract for atomicity, consistency, isolation, and durability.

### 3.1. Atomicity

Changes within the transaction scope commit together or roll back together according to API semantics.

For example:

```text
Within the same transaction:
  Put Order O100
  Decrement Inventory P100
  Put Outbox Event E100

Commit -> all three changes exist
Abort  -> no partial change is exposed
```

Yet this holds only if **the database genuinely supports transactions spanning all three items** and the operations invoke the right API.

### 3.2. Consistency

A transaction transitions state from one valid configuration satisfying checked constraints to another valid configuration.

Important: the **C** in ACID does not mean the database magically understands "never double-sell a seat." Application and database must express invariants via conditions, constraints, or atomic commands.

### 3.3. Isolation

Isolation governs how concurrent transactions observe and affect one another.

Never assume every NoSQL transaction is **serializable**. Depending on the product, you may get snapshot isolation, serializable transactions, optimistic retries, or specific scope limits.

### 3.4. Durability

Once a commit is acknowledged, data survives the failure classes promised by the product and configuration.

Durability depends on replication, write concern, disk persistence, and failover semantics. It **differs** from whether a read replica already shows the data.

## 4. One System Does Not Necessarily Mean One Node or One Partition

The term "local transaction" is easily misunderstood.

**Local here means:** a transaction managed by **one database system / transaction authority** under its supported API. It may touch multiple documents, tables, or shards if the database supports it.

For example:

- An atomic item update in DynamoDB operates on one table within supported scope.
- `TransactWriteItems` can modify multiple items/tables within DynamoDB's transaction scope.
- MongoDB offers multi-document transactions, including across sharded clusters when topology supports them.
- A Cosmos DB for NoSQL transactional batch is scoped to the **same logical partition key**.
- Firestore supports transactions across multiple documents within product limits.

Conversely, **two services using the same database brand** is not enough for an `@Transactional` in Order Service to cover a separate operation in Payment Service.

### 4.1. Transaction boundaries must be stated explicitly

| Scope | Example | How can it be atomic? |
|---|---|---|
| Single field/item | Decrement inventory from 5 to 4 | Conditional atomic update |
| Single document | Change status and version together | Atomic document mutation |
| Single logical partition | Write Order together with child rows | Transaction/batch if engine supports it |
| Multiple items in one database | Order + Inventory + Outbox | Native multi-item transaction if supported and in same scope |
| Multiple database systems | Order DB + Inventory DB | Not automatic; needs distributed transaction or workflow |
| Database and HTTP payment | Update Order + call provider | No default atomicity; needs idempotent workflow |
| Database and message broker | Save Order + publish event | Transactional outbox or specialized integration mechanism |
| Database and email | Commit Order + send mail | Side effects must be handled separately, usually eventual/idempotent |

**The unit of transaction is guaranteed by the storage system, not by grouping code inside a Java method.**

## 5. Single-Item Atomic Operations: The Foundation of NoSQL

Many NoSQL databases favor access patterns where a business aggregate is stored closely enough to update atomically.

Example Inventory item:

```json
{
  "productId": "P100",
  "available": 5,
  "reserved": 2,
  "version": 17
}
```

When reserving 1 unit, do not do:

```text
GET available=5
If available > 0:
    PUT available=4
```

Two clients can both read 5 and write 4, causing a **lost update** and confirming too many reservations.

Use an atomic conditional update:

```text
UPDATE Inventory(P100):
    IF available >= 1
    SET available = available - 1,
        reserved = reserved + 1,
        version = version + 1
```

When executed atomically by the database, another concurrent request cannot simultaneously pass the condition on the same prior state under the engine's semantics.

### 5.1. Natural unit of invariants

If `available >= 0` fits inside one item, a single conditional item update often suffices to protect the invariant, avoiding unnecessary multi-item transactions.

### 5.2. Conditions must live in the database

Checking `if (available > 0)` only in Java before an unconditional `PUT` does not stop races.

### 5.3. Atomic updates do not protect other systems

An atomic Inventory decrement still does not create an Order or charge payment. A broader workflow is needed.

## 6. Aggregates and Placing Invariants at the Right Boundary

In domain-driven design, an **aggregate** is a cluster of data whose invariants must be enforced at a single consistency boundary.

For instance, a Reservation may contain:

```json
{
  "reservationId": "R100",
  "seatId": "SEAT-100",
  "ownerId": "U42",
  "status": "HELD",
  "expiresAt": "2026-11-14T12:00:00Z",
  "version": 3
}
```

A conditional mutation:

```text
IF seat is unclaimed or prior hold has validly expired:
    create/update reservation per authority
ELSE:
    reject
```

Be careful: if each reservation for the same seat lives in a different item without a **seat authority**, two requests can create two reservations and both believe they succeeded.

### 6.1. Co-locating data helps

When state and preconditions live in a single item, document, or partition, operations are usually simpler, faster, and require less coordination.

### 6.2. Do not cram everything into one giant document

Putting all Orders for a tenant in a single document solely for atomicity hits document size limits, creates hot keys, and causes read/write contention.

### 6.3. Design two boundaries

- **Consistency boundary:** where conditions must hold at the moment of commit.
- **Workflow boundary:** the set of services that must eventually reach a valid business outcome.

A process can have multiple local consistency boundaries orchestrated by an external workflow.

## 7. Optimistic Concurrency Control (OCC)

**OCC** uses a version or ETag to detect mutations based on stale data.

```json
{
  "orderId": "O100",
  "status": "PENDING",
  "version": 7
}
```

A client wants to transition to `CONFIRMED`:

```text
UPDATE Order O100
IF version=7 AND status=PENDING
SET status=CONFIRMED, version=8
```

If another worker already moved Order to `CANCELLED`, the mutation is rejected. The worker must reload and evaluate the new state rather than blindly retrying.

### 7.1. OCC differs from LWW

- **Last-write-wins:** picks a winner among competing mutations, silently discarding an update.
- **OCC/CAS:** detects state changed underneath and rejects a stale mutation.

For financial, inventory, and order-state transitions, OCC is usually safer than blind overwrites.

### 7.2. Version differs from timestamp

`updatedAt` is not guaranteed monotonic under clock skew; an authority-incremented `version` is clearer for CAS and event ordering.

### 7.3. Conflicts are not infrastructure errors

A CAS condition-failure can be a normal business outcome: someone else already took the seat. Do not retry endlessly and amplify contention.

## 8. DynamoDB: Multi-Item Transactions Within Service Scope

DynamoDB provides:

- Conditional item writes via `ConditionExpression`;
- `TransactWriteItems` for transactional multi-write operations within documented limits and scope;
- `TransactGetItems` for transactional reads.

A checkout transaction **if Order, Inventory, and Outbox all reside in DynamoDB in the same account/Region and meet API limits** can be designed as:

```text
TransactWriteItems:
  1. UPDATE Inventory(P100)
       SET available = available - 1
       IF available >= 1

  2. PUT Order(O100, status=PENDING)
       IF attribute_not_exists(orderId)

  3. PUT Outbox(E100, type=OrderCreated)
       IF attribute_not_exists(eventId)
```

If any condition fails, the entire transaction does not commit per contract.

### 8.1. Do not place two actions on the same item

Inside `TransactWriteItems`, do not specify multiple actions targeting **the same item** (such as both a `ConditionCheck` and an `Update` on one key); fold the condition into the `Update`.

### 8.2. Transaction API idempotency has limits

Some SDKs/APIs support client request tokens to deduplicate requests within a defined scope/window. That helps, yet **does not replace a long-lived business idempotency record** if users can retry hours later.

### 8.3. A regional transaction is not automatically a global transaction

With Global Tables, multi-region replication and concurrent writes follow mode-specific semantics. A transaction in Region A must not be assumed to be a synchronous global atomic commit across all Regions.

### 8.4. Costs

Multi-item transactions carry capacity, latency, contention, and size limits. Minimize participating items/partitions and separate invariants that truly need atomicity from read models that can update later.

## 9. MongoDB: Multi-Document Transactions Inside One MongoDB System

MongoDB supports multi-document transactions and, in supported topologies, can span collections and shards.

Example within the same MongoDB system:

```text
Transaction T100:
  Insert Order O100
  Update Inventory P100 if available >= 1
  Insert Outbox E100

COMMIT or ABORT as a single transaction
```

### 9.1. Java MongoDB Driver illustration

The example below assumes a connection to a transaction-capable cluster, all collections in the same MongoDB deployment, required unique indexes configured, and read/write concern options aligned with production policy.

```java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

public final class LocalCheckoutTransaction {
    private final MongoClient mongoClient;
    private final MongoCollection<Document> inventory;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> outbox;

    public LocalCheckoutTransaction(
            MongoClient mongoClient,
            MongoCollection<Document> inventory,
            MongoCollection<Document> orders,
            MongoCollection<Document> outbox
    ) {
        this.mongoClient = mongoClient;
        this.inventory = inventory;
        this.orders = orders;
        this.outbox = outbox;
    }

    public void createPendingOrder(
            String orderId,
            String productId,
            String operationId
    ) {
        try (ClientSession session = mongoClient.startSession()) {
            session.withTransaction(() -> {
                var updated = inventory.updateOne(
                        session,
                        and(
                                eq("_id", productId),
                                gte("available", 1)
                        ),
                        combine(
                                inc("available", -1),
                                inc("reserved", 1)
                        )
                );

                if (updated.getModifiedCount() != 1) {
                    throw new IllegalStateException(
                            "OUT_OF_STOCK"
                    );
                }

                orders.insertOne(
                        session,
                        new Document("_id", orderId)
                                .append("operationId", operationId)
                                .append("productId", productId)
                                .append("status", "PENDING")
                                .append("version", 1L)
                );

                outbox.insertOne(
                        session,
                        new Document("_id", "evt:" + orderId)
                                .append("aggregateId", orderId)
                                .append("type", "OrderCreated")
                                .append("published", false)
                );

                return null;
            });
        }
    }
}
```

**Scope and limitations of this example:**

- All three collections must belong to **the same MongoDB transaction context**; here the `session` is passed to every operation.
- An appropriate unique constraint/index is required to handle duplicate `operationId` rather than relying on `find` before `insert`.
- Transactions may be retried by the driver on appropriately labeled errors; **callbacks must never call payment providers or send emails**.
- Aborting a transaction cancels DB changes, yet side effects already sent outside the database **are not rolled back**.
- Errors at commit time can create an **unknown transaction outcome**; clients need idempotency/status lookups.
- Depending on topology and version, configure appropriate transaction options, write concern, and timeouts.
- Never hold transactions open across network calls or human waits; lock, snapshot, and cache-retention costs escalate.

### 9.2. Transactions do not replace aggregate design

Opening a multi-document transaction for every small single-document write degrades throughput and latency. Prefer the simplest atomic primitive that still protects invariants.

## 10. Cassandra: Regular Writes, LWTs, and Batch Limits

Cassandra provides replication/write consistency levels alongside conditional mutation mechanisms such as **Lightweight Transactions (LWT)**.

### 10.1. Regular writes

```sql
UPDATE orders_by_id
SET status = 'PENDING'
WHERE order_id = 'O100';
```

`QUORUM` or `LOCAL_QUORUM` writes describe replica acknowledgment counts/scopes—they do not turn multi-partition updates into an ACID transaction.

### 10.2. LWT

Example claiming a reservation:

```sql
INSERT INTO reservations_by_seat (
    seat_id, reservation_id, owner_id
)
VALUES ('SEAT-100', 'R100', 'U42')
IF NOT EXISTS;
```

LWTs carry conditional/serial consistency semantics within the scope supported by your Cassandra version. Clients must inspect the `[applied]` column.

### 10.3. Logged batches are not cross-partition ACID transactions

```sql
BEGIN BATCH
    INSERT INTO orders_by_id (...) VALUES (...);
    UPDATE inventory_by_id SET ... WHERE ...;
APPLY BATCH;
```

This is **intent-illustrative syntax**, not a complete runnable statement. Cassandra logged batches primarily provide batchlog/atomicity-of-delivery semantics and must not be assumed to provide serializable transactions across multiple partition keys.

When invariants span partitions, design a workflow or rely on transactional features explicitly guaranteed by **your specific release**, rather than inferring ACID from the keyword `BATCH`.

### 10.4. NoSQL must be evaluated per release

Databases add transactional capabilities over time. Base architectural contracts on the exact release, edition, and API in production rather than outdated generalizations.

## 11. Cosmos DB, Firestore, Redis, and Other Systems

### 11.1. Azure Cosmos DB for NoSQL

`TransactionalBatch` has a transaction scope bound to **the same logical partition key**. If Order and Outbox must commit together, place them in the same logical partition when the model fits; never assume this batch spans multiple partition keys or a payment provider.

### 11.2. Firestore

Firestore supports multi-document transactions within product limits/rules. Transaction functions may **re-execute** under concurrent modifications, so never put external side effects like charging payments or sending emails inside them.

Write batches and transactions differ in semantics, especially when conditional reads precede writes; pick according to invariants.

### 11.3. Redis

`MULTI`/`EXEC` and Lua scripts can execute groups of commands atomically on a single Redis server within supported bounds. However:

- Redis transactions lack relational-style rollback for all runtime errors.
- Durability and failover depend on persistence and replication mode.
- Redis Cluster restricts keys/hash slots on multi-key operations.
- No atomicity exists by default with any external database.

### 11.4. Elasticsearch/OpenSearch

Bulk APIs can return **partial success**. Never treat a multi-document bulk request as an all-or-nothing atomic transaction. Inspect per-item responses and use idempotent projections and retries.

### 11.5. Neo4j and graph databases

Some graph databases provide ACID transactions within their graph/database scope. The label "NoSQL" does not automatically mean "no transactions"; inspect each engine's scope and isolation.

## 12. Isolation: Atomic Does Not Automatically Mean Serializable

Suppose two doctors, A and B, are on call; the invariant is **at least one doctor on call**.

```text
Initial:
  Doctor A onCall=true
  Doctor B onCall=true
```

Two transactions both read the initial snapshot:

```text
Transaction T1:
  reads A=true, B=true
  writes A=false

Transaction T2:
  reads A=true, B=true
  writes B=false
```

If isolation allows **write skew**, both commit and you end up with:

```text
A=false, B=false
```

Each transaction was atomic on one record, yet the cross-record invariant broke.

### 12.1. Distinguish the guarantees

- Single-item atomicity;
- Snapshot isolation;
- Serializable transactions;
- Conditional writes;
- Unique constraints;
- Predicate conflict detection;
- Compare-and-set;
- Linearizable reads/updates;
- Quorum replication.

None of these are synonymous.

### 12.2. Protection strategies

Consolidate the invariant into one aggregate such as `OnCallDuty(shiftId, doctorsOnDutyCount)` checked atomically, or use serializable transactions/constraints supported by the database.

### 12.3. Do not raise consistency level and hope races vanish

`QUORUM` replica ACKs do not create atomic read-modify-write. You need the right primitive protecting the precondition.

## 13. Durability, Read Visibility, and Transaction Outcomes

A write can sit in several distinct states:

| State | Meaning |
|---|---|
| Accepted | Server received request |
| Locally written | One node wrote it |
| Replicated | Multiple replicas received it |
| Committed | Transaction/authority decided outcome |
| Applied | State machine / local storage applied it |
| Visible | Read path can observe it |
| Durable | Survives promised failure classes |
| Published | Event reached message broker |
| Processed | Consumer handled side effect |

**Committed Order** does not mean **Payment charged**. **Outbox event persisted** does not mean **consumer received it**. **Payment provider success** does not mean **Order DB transitioned to `CONFIRMED`**.

API designs must accurately reflect the milestone reached when returning `200`, `201`, `202`, or a `PENDING` status.

## 14. Why `@Transactional` Does Not Cover Three Microservices

Consider:

```java
@Transactional
public void checkout() {
    orderRepository.save(order);
    inventoryClient.reserve(productId);
    paymentClient.charge(paymentIntentId);
}
```

A transaction manager annotation manages database operations enlisted with it. It **does not enlist** an HTTP call to Inventory Service or Payment Service into the same local transaction.

Scenario:

```text
T0: Order local transaction starts
T1: inventoryClient.reserve() -> Inventory commits
T2: paymentClient.charge() -> Provider charges successfully
T3: Order local transaction rolls back due to DB error
```

Order rolled back, yet Inventory and Payment already executed irreversible or external side effects.

### 14.1. Another issue: holding local locks too long

Keeping a DB transaction open while waiting seconds for an HTTP provider:

- Holds snapshots, locks, and transaction resources too long.
- Network timeouts heighten contention risk.
- Retried callbacks may hit the provider again.
- Recovery time and throughput suffer.

### 14.2. Appropriate boundaries

Local transactions should hold **state changes and event intents within the same database**. Cross-service workflows run via events/commands and state machines after commit.

### 14.3. One service with two data sources

Even inside a single JVM, having two transaction managers for two databases means `@Transactional` on one manager **does not automatically give an atomic commit** across both. Verify explicit transaction resource participation.

## 15. Dual Write: The Most Dangerous Integration Bug

A **dual write** happens when code attempts to write to a database and a message broker (or two databases) as two independent steps.

### 15.1. Database first, publish second

```text
1. Commit Order O100
2. Publish OrderCreated(O100)
```

If the process crashes between steps:

```text
Order exists
Event is never published
```

Inventory Service never learns it needs to reserve stock.

### 15.2. Publish first, database second

```text
1. Publish OrderCreated(O100)
2. Commit Order O100
```

If commit fails:

```text
Consumer already received event
Order O100 does not exist
```

### 15.3. Wrapping both calls in try/catch does not fix it

```java
try {
    db.save(order);
    broker.publish(event);
} catch (Exception e) {
    // rollback?
}
```

A `catch` block cannot undo an already committed transaction or recall a message already delivered to consumers.

### 15.4. Architectural requirements to solve

- How to atomically record state and **intent to emit an event**?
- How to publish after failures?
- How do consumers handle duplicate events?
- How to preserve per-aggregate ordering?
- How to reconcile source and projections?

This is why the transactional outbox is widely adopted.

## 16. Transactional Outbox: Writing State and Intent in One Transaction

A **transactional outbox** places an event record right inside the source database, sharing the same local transaction as the aggregate mutation.

```text
Order Service
      |
      v
Local DB Transaction
   +-- Update Order O100
   +-- Insert Outbox E100
      |
      v
    COMMIT
      |
      v
Outbox Relay/CDC ---> Message Broker ---> Consumers
```

If the transaction aborts, neither the Order change nor the outbox event exists. If it commits, the event intent is durably stored in the same scope.

### 16.1. Illustrative outbox schema

```json
{
  "eventId": "E100",
  "aggregateType": "Order",
  "aggregateId": "O100",
  "aggregateVersion": 3,
  "type": "OrderCreated",
  "payload": {
    "orderId": "O100",
    "userId": "U42"
  },
  "createdAt": "2026-11-14T10:00:00Z",
  "publishStatus": "PENDING"
}
```

### 16.2. Three mandatory conditions

1. Aggregate write and outbox insert **genuinely share the same local transaction scope**.
2. The relay has a read/retry mechanism so unpublished events are never stranded.
3. Consumers handle duplicates/idempotency because relays can re-publish.

### 16.3. What if the NoSQL store lacks two-item transactions?

Consider:

- Embedding pending events inside the same atomic aggregate document/item.
- Using a native transaction API if supported.
- Using CDC from committed primary changes as the event source.
- Modeling Order and Outbox in the same logical partition with an atomic batch.
- Using an alternative durable local state machine.

Never write Order to partition A and Outbox to partition B via two unconditional `PUT`s and call it a transactional outbox.

### 16.4. What does outbox solve?

Outbox closes the **atomicity gap between source DB state and source event intent**. It does **not** automatically make consumers update Inventory/Payment instantaneously or guarantee zero duplicate deliveries.

## 17. Outbox Relay: Published Successfully, Not Yet Marked DONE

A relay reads the outbox and sends events:

```text
T0: Relay reads E100 PENDING
T1: Broker receives and ACKs E100
T2: Relay crashes before marking E100 PUBLISHED
T3: Relay restarts, reads E100 PENDING
T4: Publishes E100 again
```

Consumers may receive `E100` **twice**.

If the relay reverses the order:

```text
T1: Mark E100 PUBLISHED
T2: Publish E100
```

crashing between the two steps can **permanently drop** the event from publication.

### 17.1. Accept at-least-once and deduplicate

A standard pattern favors guaranteed re-publishing while consumers enforce idempotency so repeated deliveries produce no duplicate business effects.

### 17.2. Polling relay or CDC

Two main options:

- **Polling:** periodically or via lease read pending events, publish, update status.
- **CDC/log tailing:** read the database commit log or change stream to emit events.

Both require checkpoints, retries, backpressure, retention, and lag observability.

### 17.3. Never treat `PUBLISHED` as the sole truth about consumers

Broker ACK does not prove all consumers processed the event successfully. Track consumer offsets, inboxes, or processing statuses separately.

## 18. Java + MongoDB: Outbox in the Same Transaction

Assuming `orders` and `outbox` collections live in the same transaction-capable MongoDB deployment, pass the `session` to every operation.

```java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

public final class OrderWriter {
    private final MongoClient client;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> outbox;

    public OrderWriter(
            MongoClient client,
            MongoCollection<Document> orders,
            MongoCollection<Document> outbox
    ) {
        this.client = client;
        this.orders = orders;
        this.outbox = outbox;
    }

    public void create(String orderId, String operationId) {
        try (ClientSession session = client.startSession()) {
            session.withTransaction(() -> {
                orders.insertOne(
                        session,
                        new Document("_id", orderId)
                                .append("operationId", operationId)
                                .append("status", "PENDING")
                                .append("version", 1L)
                );

                outbox.insertOne(
                        session,
                        new Document("_id", "evt:" + orderId + ":v1")
                                .append("aggregateId", orderId)
                                .append("aggregateVersion", 1L)
                                .append("type", "OrderCreated")
                                .append("publishStatus", "PENDING")
                );

                return null;
            });
        }

        // Do not send payment or broker messages
        // inside a callback that may be retried.
    }
}
```

You need a matching unique index on `operationId` and duplicate-key/retry handling that reads the recorded outcome. The snippet omits full transaction options, server version, write concern, schema, and production error handling.

### 18.1. Why not publish inside the callback?

The driver can retry the transaction body on transient errors. If the callback calls a payment provider, a retry can **charge twice** even though the DB transaction commits once.

### 18.2. Why use a deterministic `eventId`?

When the relay publishes `E100` multiple times, consumers still recognize it as **the same event** rather than receiving a brand-new UUID on each publish attempt.

### 18.3. What if commit outcome is unknown?

Do not immediately create a new Order with a new ID; look up `operationId`/`orderId` first and follow the transaction API's retry semantics.

## 19. Transactional Inbox: Consumers Handle Repeated Events Safely

An **inbox/deduplication record** lets consumers recognize an event already processed.

```text
Message Broker
      |
      v
Inventory Consumer
      |
      v
Local Transaction
  +-- Insert Inbox(eventId=E100) if absent
  +-- Reserve Inventory
  +-- Insert Outbox(InventoryReserved)
      |
      v
COMMIT
      |
      v
ACK message
```

If the consumer crashes after local commit yet before broker ACK, the message is redelivered. On retry, `Inbox(E100)` already exists, so stock is not reserved again.

### 19.1. Deduplication markers and business writes must be atomic

Writing the Inbox first and updating Inventory second risks marking an event processed without reserving stock if a crash happens in between.

Updating Inventory first and writing the Inbox second risks reserving stock twice on crash.

### 19.2. When NoSQL is atomic only per item

You can store `lastProcessedEventIds` or aggregate version inside the mutated item when capacity and retention allow, or use a native multi-item transaction. Never store a marker outside the transaction and claim exactly-once processing.

### 19.3. Inboxes deduplicate only within their design bounds

If an `eventId` is reused for another event, or dedup TTL expires before the retry window closes, duplicates can still be reprocessed. Choose retention and identity per business requirements.

### 19.4. External side effects still need their own idempotency

An Inbox in Order DB does not stop a payment provider from charging twice if the process crashes between the provider response and local Inbox commit. Provider-side payment idempotency is still mandatory.

## 20. Why "Exactly Once" Is Often a Dangerous Slogan

A system can deliver exactly-once within **a bounded scope**, such as a framework's transaction log + state store or a single database transaction.

Yet **end-to-end exactly-once** across:

```text
Client -> API -> DB -> Broker -> Consumer -> Payment Provider
```

does not magically appear just because the broker offers an exactly-once mode.

### 20.1. Where duplicates arise

- HTTP client retries;
- Load balancer retries;
- Producer re-publishes;
- Broker redeliveries;
- Consumer crashes after commit;
- Worker leases expiring and re-running;
- Provider webhook redeliveries;
- Timeouts with unknown external outcomes.

### 20.2. Achieving "effectively once" in business terms

- Stable idempotency keys per operation.
- Atomic state transitions at the authority.
- Unique constraints / conditional creates.
- Inbox/outbox with durable retries.
- Version guards on projections.
- Provider-side idempotency.
- Reconciliation and auditing.

Contracts should state **which business effects must never repeat**, rather than tossing around an unbounded "exactly-once" label.

## 21. Saga: A Business Transaction Composed of Multiple Local Transactions

A **Saga** is a sequence of local transactions coordinated by commands/events; when failures happen, the system uses **compensating actions** and a state machine to bring the workflow to an acceptable business state.

Checkout example:

```text
Order Service         Inventory Service        Payment Service
     |                       |                        |
     |-- Create PENDING ---->|                        |
     |                       |                        |
     |---- Reserve --------->|                        |
     |<--- Reserved ---------|                        |
     |                                                |
     |---------------- Authorize Payment ------------>|
     |<--------------- Authorized --------------------|
     |                                                |
     |-- Confirm Order                                |
     |-- Publish OrderConfirmed                       |
```

Every arrow can be slow, time out, duplicate, or arrive out of order. Never treat this diagram like an in-memory call stack with automatic rollback.

### 21.1. A Saga is not a global ACID transaction

A saga may pass through:

```text
PENDING -> RESERVED -> PAYMENT_AUTHORIZED -> CONFIRMED
```

Meanwhile, other services may observe valid intermediate states.

### 21.2. Rules for intermediate states

A `PENDING_PAYMENT` order must not be shipped as `CONFIRMED`. An inventory hold needs an expiration or release condition. An `UNKNOWN` payment must not be treated automatically as `FAILED`.

### 21.3. Per-step guarantees

Each local step requires:

- Idempotency;
- Atomic local mutations;
- Durable messages/responses;
- Timeout/retry policies;
- Expected state/version checks;
- Audit trails;
- Compensation/recovery paths.

## 22. Saga Choreography: Services React to Events

In **choreography**, no central service directs the entire flow; each service reacts to events.

```text
OrderCreated
     |
     v
Inventory Service
     |
     +-- InventoryReserved
                  |
                  v
             Payment Service
                  |
                  +-- PaymentAuthorized
                              |
                              v
                         Order Service
                              |
                              +-- OrderConfirmed
```

If out of stock:

```text
InventoryRejected -> Order Service -> OrderCancelled
```

### 22.1. Pros

- Services remain relatively decoupled;
- Easy to attach new read models/subscribers;
- Event-driven fit for simple workflows;
- Avoids long synchronous call chains.

### 22.2. Cons

- Hard to see the whole distributed workflow at a glance.
- Easy to introduce event loops.
- Business flow logic scatters across services.
- State changes require cross-team coordination.
- Debugging timelines, retries, and compensation is complex.
- Risk of orphaned events with no accountable consumer.

### 22.3. When does it fit?

Short workflows with clear ownership, stable events, few branches, and minimal compensation can suit choreography.

Do not choose choreography merely because you want "everything to be microservice events" regardless of domain complexity.

## 23. Saga Orchestration: A Coordinator Tracks Progress

In **orchestration**, a saga orchestrator persists workflow state and dispatches commands to services.

```text
                   Saga Orchestrator
                         |
         +---------------+----------------+
         |               |                |
         v               v                v
  Reserve Inventory  Authorize Payment  Confirm Order
         |               |                |
      Reply           Reply            Reply
         \               |                /
          +--------------+---------------+
```

Example state:

```json
{
  "sagaId": "checkout:O100",
  "orderId": "O100",
  "state": "PAYMENT_AUTHORIZATION_PENDING",
  "stepVersion": 4,
  "inventoryReservationId": "R100",
  "paymentIntentId": "PI100",
  "retryCount": 1,
  "deadlineAt": "2026-11-14T10:10:00Z"
}
```

### 23.1. Pros

- One place documents and tracks the workflow.
- Easy visibility into state, deadlines, and compensation.
- Fits complex branching well.
- State machines are cleanly testable.
- Easy to monitor retries and audit progress.

### 23.2. Trade-offs

- The orchestrator is critical infrastructure requiring HA and durable state.
- Risk of becoming a god service if all domain logic leaks into it.
- Commands and replies must be idempotent.
- Two orchestrator instances must not drive the same saga out of order.

### 23.3. An orchestrator is not a distributed transaction manager

A coordinator dispatching commands via a state machine does not make Order, Inventory, and Payment commit atomically together. It **drives progress and recovery** across multiple local commits.

## 24. Designing Checkout Saga States

An illustrative state machine:

```text
NEW
  |
  v
INVENTORY_PENDING
  |                \
  | RESERVED        \ REJECTED
  v                  v
PAYMENT_PENDING     CANCELLING
  |      \              |
  |       \ UNKNOWN      v
  |        v           CANCELLED
  |    PAYMENT_UNKNOWN
  |        |
  |    reconcile provider
  |        |
  | AUTHORIZED
  v
CONFIRMING
  |
  v
CONFIRMED
```

Some transitions require compensation:

```text
PAYMENT_DECLINED
      |
      v
RELEASE_INVENTORY_PENDING
      |
      v
CANCELLED
```

### 24.1. States must carry business meaning

- `PENDING`: in progress, final outcome not yet promised.
- `RESERVED`: resources held under an identified, expiring hold.
- `AUTHORIZED`: provider accepted authorization per contract.
- `CAPTURED`: funds actually captured per contract.
- `CONFIRMED`: business conditions met to confirm.
- `CANCELLED`: discontinued and compensating actions managed.
- `PAYMENT_UNKNOWN`: uncertain whether provider processed payment.
- `MANUAL_REVIEW`: requires human intervention because automation cannot verify.

### 24.2. Never rely on a single boolean

`success=true/false` cannot represent a saga stuck in compensation, `PAYMENT_UNKNOWN`, or an expiring inventory hold.

### 24.3. Version state transitions

Every transition should verify `(sagaId, expectedState, expectedVersion)` at the authority so duplicate or stale handlers never push the saga backward.

## 25. Step-by-Step Idempotent Checkout Saga

A design can follow these steps:

### Step 1 — Create Order intent

Order Service writes Order `PENDING` and outbox `OrderCreated` in one local transaction, with a unique `checkoutOperationId`.

### Step 2 — Reserve inventory

Inventory Service receives `ReserveInventory` with `reservationId=R100`:

```text
IF reservationId already processed:
    RETURN recorded result
ELSE IF available >= quantity:
    decrement available
    create hold R100 with expiresAt
    emit InventoryReserved
ELSE:
    emit InventoryRejected
```

The Inventory mutation, hold record, and outbox/inbox must be atomic within supported scope.

### Step 3 — Payment authorize

Payment Service calls the provider with a **stable idempotency key** such as `payment:O100:authorize:v1`.

If the provider times out, keep `PAYMENT_UNKNOWN` and query the provider/webhook before retrying or compensating.

### Step 4 — Confirm Order

Once a valid hold and payment authorization are confirmed, Order moves to `CONFIRMED` via CAS and writes outbox `OrderConfirmed`.

### Step 5 — Capture payment per policy

Some systems capture after confirmation or shipment; others capture immediately. Define clearly when funds are held and when void vs. refund applies.

### Step 6 — Cancel when necessary

When out of stock or payment is declined, the orchestrator dispatches `ReleaseInventory(R100)`, `VoidAuthorization(PI100)` if needed, and transitions Order to cancelled once compensations are verified.

### 25.1. Holds must have deadlines

If a saga crashes after `InventoryReserved`, the reservation must not lock stock forever. Hold expiry/sweepers or recovery workers must track deadlines and verify state before releasing.

### 25.2. Releases must be idempotent

Sending `ReleaseInventory(R100)` twice must not add `available` twice. The authority should track reservation state:

```text
R100:
  HELD -> RELEASED
  RELEASED -> RELEASED (duplicate/no-op)
```

### 25.3. Late successes must be handled

A payment authorization success may arrive after the saga began cancelling. Never transition an already `CANCELLED` Order to `CONFIRMED` just because a late success event arrived; enforce state guards and void/refund as needed.

## 26. Compensation Is Not Physical Rollback

In a local transaction, rollback prevents uncommitted mutations from ever being exposed.

In a Saga, **compensation** is a brand-new business operation reversing or mitigating the effect of an already committed step.

Examples:

- `ReserveInventory` → `ReleaseInventory`.
- `AuthorizePayment` → `VoidAuthorization` if the provider supports it and funds are uncaptured.
- `CapturePayment` → `RefundPayment`; this is a new business event, not deleting historical charge entries.
- `BookShipment` → `CancelShipment` before handoff; after handoff, a return workflow may be required.
- `SendEmail` → cannot "unsend"; a follow-up correction email may be sent.

### 26.1. Compensation can fail

A compensating step can time out, hit a provider outage, or find state changed. Sagas need `COMPENSATION_PENDING`, retries, alerts, and manual resolution.

### 26.2. Never assume compensation is a mathematical inverse

If a reservation was held and later released by TTL, a late `Release` must not increment inventory a second time.

### 26.3. Compensation needs version/identity

Do not blindly execute `available += 1` upon seeing `OrderCancelled`. Release **that specific `reservationId`** only if still `HELD`.

### 26.4. Put irreversible steps last whenever possible

Public emails, physical shipping, non-voidable captures, and legal title transfers should generally follow reversible steps, or carry explicit business reversal procedures.

## 27. TCC: Try–Confirm–Cancel

**Try–Confirm–Cancel (TCC)** structures coordination into three business operations:

1. **Try:** tentatively reserve/hold resources.
2. **Confirm:** finalize right to consume.
3. **Cancel:** release the tentative hold if not finalized.

Example:

```text
Try Inventory R100    -> Hold 1 item
Try Payment PI100     -> Authorize amount
Confirm Inventory     -> Convert hold to allocated
Confirm Payment       -> Capture if policy requires
```

If the workflow cannot proceed:

```text
Cancel Inventory R100
Cancel Payment PI100 (void authorization)
```

### 27.1. Why is TCC better than blind steps?

Because Try steps create **cancellable reservations**, reducing the chance of committing irreversible effects before all conditions are known.

### 27.2. TCC does not automatically protect a global transaction

Services still execute separate local state transitions. Try/Confirm/Cancel must be idempotent, timeout-tolerant, and guarded by expirations, fencing, and recovery.

### 27.3. Confirm after hold expiration

If hold `R100` expires at 10:05 and Confirm arrives at 10:06, Inventory must check current state and deadline—never confirm from a stale cached event.

### 27.4. TCC and Sagas

TCC is a way to structure steps with reservation semantics; it can be used **inside a Saga** or similar orchestrated workflow.

## 28. 2PC: Why Not Use It by Default Across All Microservices?

**Two-Phase Commit (2PC)** is an atomic commit protocol with two phases:

1. **Prepare:** coordinator asks participants to prepare to commit, hold required state, and vote.
2. **Commit/Abort:** coordinator makes the final decision and notifies participants.

Diagram:

```text
             Coordinator
             /          \
            v            v
         DB A           DB B
        PREPARE        PREPARE
           |              |
          YES            YES
            \            /
             v          v
              COMMIT decision
             /          \
            v            v
         COMMIT          COMMIT
```

### 28.1. Differences from Sagas

- 2PC aims for **atomic commit** across protocol-capable participants.
- Sagas accept **multiple local commits** and rely on compensation/recovery to reach an acceptable business state.

### 28.2. Practical obstacles

- Participants must support the protocol / transaction enlistment.
- HTTP payment providers rarely participate in XA/2PC.
- Locks/resources may be held throughout prepare.
- Some 2PC implementations block when the coordinator fails.
- Network partitions hurt availability and latency.
- Multi-region coordination can be expensive.

### 28.3. 2PC is not consensus

2PC solves atomic commit under a coordinator/participant model; consensus decides a value/log under a different fault model. Some systems pair replicated transaction coordinators with consensus to improve resilience.

### 28.4. When can 2PC fit?

When one system controls all participants, formal distributed transactions are supported, business invariants demand strong atomicity, and coordination costs are acceptable. **Neither blindly replace every workflow with 2PC nor dismiss it dogmatically.**

## 29. Choosing Among Local Transactions, Sagas, TCC, and 2PC

| Case | Usually appropriate approach | Notes |
|---|---|---|
| Single Inventory item decremented if in stock | Atomic conditional update | Test concurrency and stale versions |
| Order + Outbox in one transaction-capable DB | Local transaction | Relay/consumers still at-least-once |
| Multiple rows in one Cosmos DB logical partition | Transactional batch | Does not span other partitions |
| Multiple MongoDB documents in one deployment | Native transaction | Never call external APIs inside retryable callbacks |
| Single Cassandra claim with `IF NOT EXISTS` | LWT/conditional operation | Never use logged batch as CAS |
| Order–Inventory–Payment across three services | Saga/orchestrated workflow | Intermediate states and compensation |
| Resources can be held prior to commit | TCC/reservation | Expirations and idempotent cancel |
| Databases supporting a formal atomic commit protocol | Distributed transaction/2PC may be considered | Latency, blocking, coordination |
| Updating search from source DB | Outbox/CDC + projector | Version guards and reconciliation |
| Sending email after Order commits | Async notification via outbox | Emails cannot be rolled back |
| Unknown payment outcome | Status query/reconciliation + idempotency | Never assume unknown equals failed |

No single pattern fits an entire domain; typically **local ACID inside a service, Saga or TCC between services, and outbox/inbox at integration boundaries** work together.

## 30. Idempotency from HTTP to Databases and Providers

A business-idempotent request ensures repeated submissions with **the same intent** produce no additional business effects.

### 30.1. HTTP request idempotency key

```http
POST /checkout
Idempotency-Key: checkout-user42-cart9-v1
Content-Type: application/json

{
  "cartId": "C9",
  "shippingAddressId": "A7"
}
```

Backend records the identity:

```json
{
  "operationId": "checkout-user42-cart9-v1",
  "requestHash": "sha256:...",
  "status": "PROCESSING",
  "orderId": "O100",
  "resultCode": null
}
```

### 30.2. Must use unique/conditional creation

Two concurrent requests with the same key:

```text
Request A: if not exists -> create operation
Request B: if not exists -> condition fails/read existing
```

If both simply `find` then `insert` without a unique guard, a race occurs.

### 30.3. Same key, different payload

If a client reuses an idempotency key for two different carts, the backend must neither silently return the old result nor create two orders. Compare payload fingerprints and return an appropriate error.

### 30.4. Response replay

Once the operation completes, retries with the same key should return the **recorded outcome** or a pointer to the created resource, per API contract.

### 30.5. Windows and retention

Provider idempotency keys, API tokens, and Inbox markers may have different TTLs. Align retention with retry windows, webhook delays, and dispute policies so a key never expires early and allows duplicate side effects.

### 30.6. Event deduplication differs from business idempotency

`eventId` identifies a message; `operationId` identifies a business intent; `paymentIntentId` identifies a provider transaction. One business operation can emit multiple events, so never collapse all identities into one unscoped UUID.

## 31. Retry Policy: When Should You Retry?

Every distributed system hits transient failures, yet unconditional retries amplify outages.

### 31.1. Retries should include

- Exponential backoff;
- Jitter;
- Retry budgets;
- Deadlines;
- Idempotency;
- Transient vs. permanent error classification;
- Circuit breakers or admission control when needed;
- Logging/tracing with operation IDs.

### 31.2. Do not retry business errors as network errors

Examples:

| Result | Handling |
|---|---|
| Inventory condition failed (out of stock) | Return `OUT_OF_STOCK`; do not retry endlessly |
| Order version mismatch | Reload and re-evaluate state; conflict |
| Network timeout to provider | Query/reconcile by payment intent |
| Broker temporarily unavailable | Retain outbox, retry with backoff |
| Invalid payload schema | Dead-letter/quarantine, fix producer/consumer |
| Rate limited | Honor `Retry-After`/backoff if appropriate |
| Duplicate operation ID | Return recorded result; do not re-execute |
| Unauthorized | Never retry with the same invalid credentials |

### 31.3. Retry storms

```text
Database slows down
  -> requests time out
  -> clients retry x3
  -> queues grow
  -> database slows down further
```

Idempotency preserves correctness, yet **does not cap load by itself**. You need backpressure, bounded queues, and rate limits.

## 32. Unknown Outcomes: A Timeout Does Not Prove Failure

A payment flow:

```text
T0: Payment Service calls provider Authorize(PI100)
T1: Provider authorizes successfully
T2: HTTP response is lost
T3: Payment Service hits timeout
```

At T3, the state is **UNKNOWN**, definitely not guaranteed `DECLINED`.

### 32.1. Why retrying with a new request is dangerous

Creating a new payment intent and charging again can double-charge the customer.

### 32.2. Proper procedure

1. Persist `paymentIntentId`/idempotency key durably before calling.
2. Reuse the same key on retries per provider contract.
3. On timeout, query provider status or wait for signed webhooks.
4. Persist the verified result via local transaction.
5. If still unverifiable, hold as `MANUAL_REVIEW`/`UNKNOWN`.
6. Never guess and confirm or refund blindly.

### 32.3. Unknown database commits

Similarly, a database commit can succeed while the ACK is lost. Use operation IDs and state lookups before starting a brand-new transaction.

## 33. Ordering: You Do Not Need One Global Total Order

In event-driven architectures, **per-aggregate ordering** usually matters more than global ordering across all entities.

```text
Order O100:
  v1 OrderCreated
  v2 InventoryReserved
  v3 PaymentAuthorized
  v4 OrderConfirmed

Order O101:
  v1 OrderCreated
  v2 InventoryRejected
```

You do not need to order `O100:v4` against `O101:v2` globally.

### 33.1. Out-of-order delivery

Consumer receives `O100:v4` before `v3`:

- Buffer while waiting for `v3`;
- Query authoritative latest state;
- Discard older events if the projection only needs the latest snapshot;
- Request replay of the missing sequence.

The choice depends on event semantics.

### 33.2. Version guards

A projection stores `(aggregateId, lastAppliedVersion)`. When an older event arrives, never overwrite newer state:

```text
current v4
incoming v3
-> ignore as stale
```

If events are **deltas** applied sequentially, receiving `v4` before `v3` requires waiting on the gap rather than blindly applying `v4`.

### 33.3. Partitioning brokers by aggregate

Route events sharing `aggregateId` to the same partition/ordering lane if supported by the broker. Scaling, repartitioning, retries, and multiple producers still demand explicit ordering contracts.

### 33.4. Projection tombstones

Once `OrderDeleted:v6` is applied, a late `OrderUpdated:v5` must not recreate the document. Retain markers/versions per retention policy.

## 34. Domain Events Differ from Integration Commands

**Command:** asks a service to perform an action, e.g. `ReserveInventory(R100)`.

**Event:** announces a fact already committed at the authority, e.g. `InventoryReserved(R100)`.

Never publish `InventoryReserved` **before Inventory actually commits**.

### 34.1. Commands can be rejected

`ReserveInventory` may return `InventoryRejected`; a command is not a guarantee of success.

### 34.2. Events should represent confirmed source state

An event might look like:

```json
{
  "eventId": "inventory-R100-v3",
  "type": "InventoryReserved",
  "aggregateId": "P100",
  "aggregateVersion": 3,
  "reservationId": "R100",
  "orderId": "O100"
}
```

### 34.3. Schema contracts

Maintain versioned schemas, backward compatibility, and clear distinctions between `null`, missing fields, and defaults. Old consumers must not turn new events into corrupted mutations.

### 34.4. Do not dump the entire database schema into events

Integration events should carry only what consumers need, with clear versioning and ownership to avoid brittle coupling across microservices.

## 35. CDC and Event Sourcing Play Different Roles

### 35.1. Change Data Capture

**CDC** reads committed changes from a source via change streams/logs to propagate downstream. It reduces dual writes, yet requires:

- Checkpoints;
- Replays;
- Ordering;
- Snapshots/backfills;
- Deduplication;
- Change-log retention;
- Recovery after extended connector downtime.

### 35.2. Transactional outbox with CDC

You can persist outbox records in the DB and use CDC to publish them. Then **source mutations and intents share one local transaction**, while CDC ships intents to the broker.

### 35.3. Event sourcing

In event sourcing, the **event log is the authoritative state source**, and current aggregate state/projections are reconstructed from events.

Event sourcing is not synonymous with transactional outbox. A typical outbox system still treats state documents/tables as its primary source and uses outbox purely for integration intent.

### 35.4. Event sourcing also has concurrency

Appending events requires an expected stream version or authority to prevent two commands from writing against the same aggregate version. Replays require deterministic transitions; external side effects must not re-fire blindly when rebuilding projections.

## 36. Data Ownership: Never Let Services Write Across Databases Arbitrarily

A microservice architecture should designate an owner per aggregate:

```text
Order Service      owns Order DB
Inventory Service  owns Inventory DB
Payment Service    owns Payment DB
```

Order Service must not directly mutate `inventory.available` in Inventory Service's database as a "shortcut," because doing so:

- Bypasses invariants guarded by Inventory Service.
- Breaks on schema changes due to tight coupling.
- Loses audit trails and version guards.
- Obscures access permissions.
- Leaves Inventory unaware of events/compensations.
- Can break the owning service's local transactions.

### 36.1. API/command boundary

Order sends a command with `reservationId`; Inventory executes atomic preconditions on its own DB and returns an event/result.

### 36.2. Read models are not write sources

Order may keep a product/price projection for display, yet never uses that eventual copy to confirm final inventory.

### 36.3. A shared database is not inherently wrong, provided ownership is clear

If multiple services share one database and transaction manager, govern schemas, locking, and contracts carefully. Do not call them independent microservices merely because they expose separate HTTP endpoints.

## 37. Eventual Consistency Needs a UX Contract, Not Just Config

After checkout creates a `PENDING` Order, Inventory and Payment may take a few seconds to complete.

The UI should receive:

```json
{
  "orderId": "O100",
  "status": "PROCESSING",
  "nextAction": "POLL_OR_SUBSCRIBE",
  "retryAfterSeconds": 2
}
```

Return the final confirmation only after Order reaches business commit `CONFIRMED`.

### 37.1. Where to read from

- Order details from authoritative Order Service.
- Search / order history from projections that may lag.
- Payment status from Payment Service / provider.
- Inventory counts from Inventory authority at checkout.

Never use a Search index to decide whether an order has been shipped or confirmed.

### 37.2. Read-your-writes

Clients often expect to see a newly created `PENDING` Order immediately even before global search indexes it. ID-based GETs should route to the authority or use matching session tokens/freshness guarantees.

### 37.3. Freshness watermarks

A projection can display:

```text
Data updated through event offset 81042
Expected delay: a few seconds
```

Measure these numbers in reality; never promise "real time" without pipeline SLOs.

### 37.4. Prolonged failures

Past a deadline, transition `PROCESSING` to `MANUAL_REVIEW` or a recoverable error state instead of leaving the UI spinning forever.

## 38. Timeouts and Deadlines Must Be Part of Persistent State

A saga waiting on `InventoryReserved` can hang if a message is lost or a consumer is down.

You cannot rely on `Thread.sleep` or an HTTP request thread timeout.

### 38.1. Durable deadlines

```json
{
  "sagaId": "checkout:O100",
  "state": "INVENTORY_PENDING",
  "deadlineAt": "2026-11-14T10:05:00Z"
}
```

A scheduled recovery worker scans overdue sagas and checks their state.

### 38.2. Verify before cancelling

If an `InventoryReserved` reply is delayed, timing out does not prove no reservation exists. Recovery must query Inventory by `reservationId` or issue an idempotent cancel with clear semantics.

### 38.3. Never delete records simply due to request timeout

An Order whose response timed out after payment succeeded needs reconciliation. Blindly deleting the Order destroys the audit trail needed for refunds.

### 38.4. Cleanup must also be idempotent

Multiple workers may detect the same expired hold simultaneously. An atomic conditional transition `HELD -> EXPIRED` at the authority prevents double-crediting stock.

## 39. Observability: One Business Transaction Spans Multiple Technical IDs

Identifiers to propagate across services:

```text
checkoutOperationId = C100
orderId             = O100
sagaId              = S100
reservationId       = R100
paymentIntentId     = PI100
eventId             = E100, E101, ...
traceId             = T100
```

Each serves a distinct purpose rather than pretending one transaction ID covers everything.

### 39.1. Metrics to monitor

| Area | Suggested metric | Question answered |
|---|---|---|
| Saga progression | Saga count by state and state age | Where are workflows stuck? |
| End-to-end latency | p50/p95/p99 from intent to `CONFIRMED` | How long do users wait? |
| Outbox | Pending count, oldest age, publish failures | Are events stranded unsent? |
| Inbox | Duplicates skipped, processing retries | Are consumers seeing heavy redelivery? |
| Inventory | Active holds, expired holds, double-release prevention | Is stock leaking? |
| Payment | `UNKNOWN` count, reconciliation lag, duplicate attempts | Is there double-charge risk? |
| Compensation | Pending/failed compensations | Are resources left unreleased? |
| Broker | Lag, DLQ age, retry rate | Is the pipeline backed up? |
| DB | Conditional failures, transaction aborts, lock/conflicts | Is the authority contended? |
| Business | Oversells, orphan payments, confirmed-without-reservation | Are invariants broken? |
| Read model | Projection lag, version gaps | Are UI/search stale? |
| Recovery | Age of unresolved operations | Do cases need manual intervention? |

### 39.2. Action-oriented alerts

Alerts help most when they point to **what to do**:

- `PAYMENT_UNKNOWN` sagas exceeding deadline;
- Oldest outbox event violating SLO;
- Expired inventory holds not yet released;
- Payment captured while Order is not `CONFIRMED`;
- `CONFIRMED` orders lacking a valid reservation;
- DLQ holding unparseable event schemas;
- Prolonged compensation failures.

### 39.3. Safe logging

Never log full card PANs, tokens, PII, or secrets. Log IDs, versions, state transitions, and sanitized error codes for investigation.

## 40. A Failure Matrix That Must Be Rehearsed

| Failure point | Possible state | Recovery path |
|---|---|---|
| Crash before local transaction commit | No mutation/outbox | Client retries with same operation ID |
| Crash after commit, before HTTP response | Operation may have committed | Query by idempotency key |
| Crash after DB commit, before broker publish | Outbox still `PENDING` | Relay retries |
| Crash after broker ACK, before marking published | Event may arrive twice | Consumer Inbox/dedup |
| Consumer crash after local commit, before broker ACK | Redelivery | Atomic local Inbox + aggregate mutation |
| Payment timeout after provider charge | `PAYMENT_UNKNOWN` | Provider query/webhook/reconciliation |
| Inventory reserve succeeds, reply lost | Reservation may exist | Query/cancel via `reservationId` |
| Compensation release sent twice | Risk of double-crediting stock | Conditional `HELD -> RELEASED` |
| Cancel arrives before late success | Conflicting state risk | Version/state guards and void/refund |
| Outbox event v12 arrives after v13 | Projection rollback risk | Source version guards / gap handling |
| Orchestrator crash | Saga incomplete | Durable state + recovery worker |
| Service down for hours | Backlog, expired holds | Retry budgets, deadlines, sweepers |
| Region partition | Authority unreachable | Never confirm against invariants; `PENDING`/fail closed |
| Old snapshot restore | Stale state/version competes with newer events | Reconcile source versions, replay events |

A system that has not tested these scenarios cannot claim workflow reliability simply because the happy path passes.

## 41. Automated Testing with Failure Injection

### 41.1. Concurrent inventory reservation

Set `available=1`, have 100 clients reserve concurrently. At most one reservation may succeed at the authority, with zero `available < 0`.

### 41.2. Duplicate checkout HTTP requests

Send 20 requests sharing one `Idempotency-Key`. Only one Order/business intent may exist; others return the same outcome or consistent `PROCESSING`.

### 41.3. Outbox crash point

Let the Order local transaction commit, kill the relay before publish. Restart and verify the event publishes.

### 41.4. Publish–mark crash point

Kill the relay after broker ACK but before marking `PUBLISHED`. Consumers must handle redelivery without reserving twice.

### 41.5. Consumer crash point

Let Inbox and Inventory commit, then kill the consumer before ACK. Broker redelivers; inventory must not change a second time.

### 41.6. Payment unknown

Simulate provider succeeding while the HTTP response drops. Recovery must query the same `paymentIntentId` without creating a second charge.

### 41.7. Late events

Order is already `CANCELLED`, then a late `PaymentAuthorized` arrives. Order must stay unconfirmed; compensation/reconciliation runs per policy.

### 41.8. Hold expiry

Expire a hold simultaneously with an arriving Confirm. The database must enforce an atomic condition so one valid transition wins—never both release and confirm.

### 41.9. Out-of-order events

Deliver v13 to the projection before v12; ensure it neither rolls back to v12 nor breaks gap handling.

### 41.10. Multi-region failover

Lose the region holding authority; verify the system neither oversells quota nor confirms two owners. For workflows permitting degraded mode, return clear status.

### 41.11. Data restore/replay

Rebuild search from an old snapshot while live CDC runs; source version guards must preserve valid winners.

### 41.12. Never run reckless chaos in production

Network partitions, killing quorums, and snapshot restores are destructive tests that can affect live data. Execute them in isolated environments or under approved game-day plans.

## 42. Common Misconceptions

**"NoSQL has no transactions."** False. Many NoSQL engines support atomic item/document mutations or scoped transactions.

**"Having transactions means any documents across the cluster are atomic."** Not by default. Inspect the exact transaction API and scope.

**"MongoDB `@Transactional` rolls back the payment gateway."** False; external providers do not enlist in local DB transactions.

**"Cassandra `QUORUM` equals a serializable transaction."** No. Quorum replica ACKs differ from CAS/LWT.

**"Cassandra logged batches are cross-partition ACID."** Do not assume that.

**"A DynamoDB transaction in Region A commits Global Tables synchronously everywhere."** Not by default; depends on replication mode.

**"Outbox makes messages exactly-once."** No. Relays can publish duplicates.

**"Broker exactly-once removes the need for provider idempotency."** False. External HTTP side effects sit outside broker transactions.

**"Marking an event processed before processing it is good enough."** False. Crashes can permanently strand the event.

**"Consumer ACKing before commit is fine."** Dangerous—crashes can lose business mutations.

**"A Saga is a distributed ACID transaction."** False. Sagas comprise multiple local commits and compensations.

**"Compensation is a byte-for-byte rollback."** False. Refunds do not erase charge history; emails cannot be unsent.

**"Timeout means payment failed."** False. Outcomes may be unknown.

**"Retry indefinitely because operations are idempotent."** False. Even without duplicate writes, retry storms cause overload.

**"A `PENDING` order can be ignored without recovery."** False. Deadlines, sweepers, and reconciliation are essential.

**"Order version can be compared to Inventory version."** Not when each has an independent scope.

**"Later-received events are always newer."** No. Delivery can arrive out of order.

**"Two-phase commit is the same as a Saga."** False. They differ in commit models and failure handling.

**"Adding microservices means services edit each other's DBs."** No; that destroys ownership and invariants.

**"Replication is backup."** False. Accidental deletes and corruption propagate across replicas.

**"All happy-path tests green means the workflow is safe."** Not yet. Crash, duplicate, lost-ACK, and contention tests are required.

## 43. Case Study: Booking Application with Limited Availability

A marketplace allows a host one room per time window.

### 43.1. Invariant

No two `CONFIRMED` bookings may overlap in time for the same `roomId`.

### 43.2. What if each Booking is stored as its own document?

Two bookings with distinct `bookingId`s can be created concurrently. Atomic inserts per Booking **do not prevent** overlaps.

### 43.3. Slot authority

Options include:

- Serializable database transactions with suitable predicates/constraints;
- An availability aggregate per room/time bucket with conditional reservations;
- Slot allocations and reservation tokens;
- A booking authority serializing claims per resource.

### 43.4. Other services

Once a slot is held:

```text
Booking Service -> Reservation HELD
Payment Service -> Authorization
Booking Service -> CONFIRMED
Notification Service -> Email
```

Subsequent steps use Saga/TCC and outbox; there is no need to force emails inside a database transaction.

### 43.5. Cancelling a booking

- Release that exact reservation ID if still `HELD`.
- Void/cancel payment authorization if uncaptured.
- If captured, start a refund workflow.
- Ensure a cancelled booking cannot unconditionally flip back to `CONFIRMED` on late payment success.

## 44. Case Study: Money Transfers and Ledgers

A financial system must not merely mutate two `balance` fields and hope Saga compensation always suffices.

### 44.1. Invariant

Journal entries must be valid and totals must balance under accounting rules inside the **ledger authority**.

### 44.2. Safer design choices

- Persist append-only journal entries with unique operation IDs.
- Post transactions within the authority's supported scope.
- Read balances from the ledger or materialized aggregates with reconciliation.
- Never use LWW to overwrite independent balance snapshots.
- Distinguish pending transfers, committed ledger postings, and external settlements.

### 44.3. External bank transfers

Bank APIs sit outside local DB transactions. You need idempotent payment instructions, `PENDING`/`UNKNOWN` states, callbacks/webhooks, and reconciliation against settlement reports.

### 44.4. Compensation must be a new journal entry

To reverse a posted transaction, create reversal/refund entries while preserving audit trails—never erase history to pretend a transaction never happened.

## 45. Safe Implementation Roadmap

### Step 1 — Map ownership and invariants

List aggregates, DB owners, commands/events, constraints, and external effects.

### Step 2 — Choose local atomic primitives

Prefer single-item conditional updates before multi-item transactions; when multiple records are needed, pick a transaction API with matching scope.

### Step 3 — Define workflow boundaries

Identify participating services, cancellable steps, deadlines, irreversible actions, and business outcomes.

### Step 4 — Choose choreography or orchestration

Decide based on complexity, branching, and end-to-end visibility needs.

### Step 5 — Add outbox/inbox and source versions

Never dual-write DB and broker without recovery mechanisms.

### Step 6 — Enforce idempotency at every boundary

HTTP, consumers, providers, compensations, and scheduled workers.

### Step 7 — Design timeout and `UNKNOWN` handling

Persist durable intermediate state with deadlines and reconciliation paths.

### Step 8 — Add metrics and runbooks

Monitor stuck sagas, pending outboxes, unknown payments, orphan holds, DLQs, and business anomalies.

### Step 9 — Failure injection

Target every gap between commit, publish, ACK, provider reply, and compensation.

### Step 10 — Controlled rollout

Use canaries/feature flags, replay-safe migrations, monitoring, reconciliation, and rollback paths. Never migrate workflows via unguarded dual writes lacking idempotency.

## 46. Practical Exercises

### Exercise 1 — Atomic boundary

Inventory decrement and Order insert share one MongoDB deployment with a session transaction.

**Question:** Can they execute in the same local transaction?

**Hint:** Yes in supported topologies, provided every operation shares the transaction/session and meets limits.

### Exercise 2 — HTTP outside local transaction

Order Service uses `@Transactional` and calls Payment Service over HTTP inside it.

**Question:** Does rolling back Order DB roll back the charge?

**Hint:** No. Payment is an external effect.

### Exercise 3 — Check-then-write race

Two requests both read `available=1` and then write `available=0`.

**Question:** Why can it sell twice?

**Hint:** The condition was not evaluated atomically.

### Exercise 4 — DynamoDB transactions

Order + Inventory + Outbox are three items in the same account/Region eligible for `TransactWriteItems`.

**Question:** Which operation should carry `available>=1`?

**Hint:** The Inventory `Update`, avoiding two actions on the same item.

### Exercise 5 — Cosmos DB

Order and Outbox sit on two distinct logical partition keys.

**Question:** Can a single-partition transactional batch protect both?

**Hint:** No; adjust placement or choose another strategy.

### Exercise 6 — Cassandra

A team uses a logged `BATCH` across Order and Inventory partitions and claims serializability.

**Question:** Where is the misconception?

**Hint:** Batchlog/batch semantics do not create cross-partition ACID serializable transactions.

### Exercise 7 — OCC

Order `version=7`; two workers attempt state transitions.

**Question:** How does CAS on version help?

**Hint:** Only one valid transition matches the expected version; the stale worker must reload.

### Exercise 8 — Isolation write skew

Two transactions both read two on-call doctors and each toggles one field/document off.

**Question:** Why is single-document atomicity insufficient?

**Hint:** The invariant spans two records; isolation may permit write skew.

### Exercise 9 — Dual write: DB before broker

Order commits, then the process crashes before publishing.

**Question:** Which pattern fixes this?

**Hint:** Transactional outbox/CDC with a reliable relay.

### Exercise 10 — Dual write: broker before DB

The event reaches consumers, yet the Order transaction fails.

**Question:** What is the consequence?

**Hint:** Consumers observe an event for uncommitted state; commit source + event intent atomically.

### Exercise 11 — Outbox duplicates

Broker ACKs the event; relay crashes before marking published.

**Question:** How must the consumer handle redelivery?

**Hint:** Inbox / idempotent handler.

### Exercise 12 — Out-of-order Inbox

Consumer writes Inbox marker, then crashes before reserving Inventory.

**Question:** What goes wrong?

**Hint:** The event is marked processed even though the business mutation never ran; both must share an atomic transaction.

### Exercise 13 — Saga or transaction?

Order DB, Inventory DB, and Payment provider are three distinct authorities.

**Question:** Is one local transaction enough?

**Hint:** No. You need a distributed workflow like Saga/TCC or a distributed mechanism genuinely supported by all participants.

### Exercise 14 — Choreography

An event handler loops and triggers an infinite event cycle.

**Question:** What controls does the team need?

**Hint:** State guards, event contracts, correlation IDs, and flow ownership; consider orchestration.

### Exercise 15 — Orchestration

The orchestrator crashes right after Inventory reserves stock.

**Question:** What allows progress to resume?

**Hint:** Durable saga state, idempotent commands/replies, and a recovery worker.

### Exercise 16 — Compensation

`ReleaseInventory(R100)` is delivered twice.

**Question:** How do you prevent double-crediting stock?

**Hint:** Conditional transition `HELD -> RELEASED` and deduplication by `reservationId`.

### Exercise 17 — Payment `UNKNOWN`

Provider charges successfully, HTTP times out.

**Question:** Can you immediately submit a new charge with a new ID?

**Hint:** No. Query/reconcile using the same payment intent and provider idempotency key.

### Exercise 18 — Late success

Order is `CANCELLED`, then a `PaymentAuthorized` event arrives late.

**Question:** Should Order flip back to `CONFIRMED`?

**Hint:** No. Enforce state guards and run void/refund workflows per actual outcome.

### Exercise 19 — Out-of-order events

Projection holds Order v12; event v11 arrives afterward.

**Question:** How should it be handled?

**Hint:** Version guards; for delta events, also handle gaps.

### Exercise 20 — Idempotency TTL

An HTTP retry arrives after 48 hours while idempotency records expire in 5 minutes.

**Question:** What is the risk?

**Hint:** Creating a second business operation; retention must cover retry/dispute windows.

### Exercise 21 — TCC hold expiry

An Inventory hold expires, then Confirm arrives later.

**Question:** What must Inventory do?

**Hint:** Atomically check hold state and deadline; never confirm from a stale event.

### Exercise 22 — 2PC

A payment provider only offers HTTP charge, with no XA prepare/commit.

**Question:** Can 2PC atomically commit the database and provider by calling two HTTP endpoints?

**Hint:** No; provider idempotency and another workflow are required.

### Exercise 23 — Email compensation

A confirmation email was sent, then the Order is cancelled.

**Question:** Can the email be rolled back?

**Hint:** No; send a follow-up cancellation/correction email and keep an audit log.

### Exercise 24 — Business correctness

The dashboard shows outbox lag = 0, yet 10 `PaymentCaptured` events lack `OrderConfirmed`.

**Question:** Can the system be declared healthy?

**Hint:** No; reconciliation and business invariant metrics are needed.

### Exercise 25 — Complete design

A room-booking platform must reserve slots, charge payment, create bookings, send emails, and update search.

**Task:** Sketch transaction boundaries, Saga state machine, outbox/inbox, idempotency keys, compensation, timeout handling, and projection freshness.

**Hint:** Slot authority uses atomic reservations; Booking Service keeps state/outbox; Payment uses idempotent provider intents; Saga drives Confirm/Cancel/Refund; search and email are downstream eventual consumers.

## 47. Production Implementation Checklist

- [ ] Business invariants written as verifiable conditions.
- [ ] Transaction boundaries and DB owners specified per aggregate.
- [ ] Never confuse NoSQL with "no transactions."
- [ ] Never assume multi-item atomicity from a single-item/partition API.
- [ ] Appropriate conditional updates, CAS, transactions, and isolation selected.
- [ ] Durability, write concern, and read visibility defined.
- [ ] No payment/email calls inside retryable transaction callbacks.
- [ ] Never assume `@Transactional` covers HTTP or brokers.
- [ ] No unrecovered dual writes across DB and broker.
- [ ] Outbox written atomically with source state.
- [ ] Relays have retries, checkpoints, backpressure, and lag monitoring.
- [ ] Consumers pair Inbox/dedup atomically with local mutations.
- [ ] `eventId`, `aggregateVersion`, `operationId`, and `paymentIntentId` defined.
- [ ] Idempotency across HTTP, broker, and external provider retries.
- [ ] State machine explicitly models `PENDING`/`UNKNOWN`/`COMPENSATING`.
- [ ] Every compensation has identity, state guards, and retries.
- [ ] Reservations/holds have deadlines and recovery.
- [ ] Policies cover late replies and out-of-order messages.
- [ ] Version guards protect search and read-model projections.
- [ ] Sagas clearly distinguished from ACID/2PC transactions.
- [ ] Audit/ledger preserved; financial history never erased.
- [ ] Graceful degradation when an authority is unavailable.
- [ ] Cross-service observability via correlation IDs.
- [ ] Reconciliation jobs catch orphan payments and holds.
- [ ] Crashes tested before/after commit, publish, ACK, and provider replies.
- [ ] Duplicates, concurrency, timeouts, and failovers tested.
- [ ] Never claim "exactly once" without stating the exact scope.
- [ ] User-facing status never reports `CONFIRMED` before business commit.

## 48. Summary

In NoSQL, **intra-system transactions** can be very capable yet always have a **scope**: one item, document, logical partition, multiple records in a database transaction, or a dataset protected by one authority. Choosing conditional updates, OCC, transactions, and isolation suited to that scope protects local invariants without needless coordination.

When business flows span multiple **services or external providers**, local ACID does not extend over HTTP, brokers, and other databases. Rather than treating the whole workflow as a rollbackable function, model it cleanly:

1. **Each local step** commits data and event intent durably.
2. **Outbox/CDC** ships intent to the broker without losing source commits.
3. **Inbox/idempotency** ensures retries and redeliveries never duplicate business effects.
4. **Sagas/TCC** coordinate steps, intermediate states, deadlines, and compensations.
5. **Reconciliation** resolves timeouts with unknown outcomes, external side effects, and stuck workflows.
6. **Business invariants** are enforced at the proper authority rather than hoping eventual consistency fixes promises already shown to customers.

**A database transaction guarantees what happens together inside its boundary. A distributed business process must specify what is confirmed, what can wait temporarily, what must be compensated, and how every failure between boundaries is detected and repaired.**
