# Transactional Outbox Within Supported System Boundaries

When building a NoSQL system with microservices or event-driven architecture, a common requirement is: **after updating business data successfully, the system must emit an event so other components learn about the change**. For example, Order Service transitions an order to `CONFIRMED`, then emits `OrderConfirmed` so Inventory, Payment, Notification, and Analytics can continue processing.

An intuitive implementation pattern:

~~~text
1. UPDATE orders SET status = CONFIRMED
2. PUBLISH OrderConfirmed TO message broker
~~~

has a severe flaw: **the database write and the broker publish belong to two separate systems**, so a process crash, network drop, or timeout between the two steps can leave the data changed while the event is never sent. Reversing the order can send the event while the database write fails.

The **transactional outbox** closes that gap by writing **the business change and the event-publishing intent** inside the same **atomic commit boundary**, after which an independent component reads committed outbox records and publishes them to the broker. However, the word *transactional* is accurate only when **the product, topology, API, and configuration genuinely support an atomic commit covering both pieces of data**.

In NoSQL, atomicity may exist only at **one document**, **one item**, **one logical partition**, or broader if the engine provides **multi-document/multi-item transactions**. A batch, a stream, a `SET`, a "write concern majority," or a sequence of independent write commands **is not automatically a transaction**. This lesson clarifies **the supported scope**, practical implementation options, what an outbox guarantees, and what the application must still guard on its own.

> **Core takeaway:** An outbox eliminates the "gap between data and event intent" only if both parts are **committed atomically within a scope the engine genuinely supports**. It does **not** make broker delivery and consumer side effects globally exactly-once.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the **dual-write problem** and the three dangerous crash windows before, between, and after database writes and broker publishes.
2. Distinguish **outbox record**, **business aggregate**, **relay/publisher**, **broker**, **consumer**, and **idempotency/dedup ledger**.
3. Identify the **atomicity boundary** in a NoSQL engine: document, partition, multi-item/document transaction, table/region, or other vendor limits.
4. Design outbox records containing event ID, aggregate ID, aggregate version, event type, payload/schema version, creation timestamp, and publish status.
5. Describe both **polling publisher** and **CDC/change stream publisher** approaches, including pros, cons, and failure modes.
6. Prove why a relay can deliver events **at least once**, even when the outbox transaction itself is exact.
7. Design **idempotent consumers/inboxes** and atomic business effect + deduplication where supported.
8. Explain **per-aggregate ordering**, retries, backoff, dead-letter/recovery, retention, replays, and version guards.
9. Analyze MongoDB, DynamoDB, and Cosmos DB approaches along with limitations on systems lacking suitable transactions.
10. Build fault-injection tests and metrics tracking **event loss, duplicate delivery, lag, and business invariants**.

## 2. Running Scenario: Confirming an Order

Suppose a commerce application has an Order:

~~~json
{
  "tenantId": "tenant-a",
  "orderId": "O900",
  "status": "CREATED",
  "version": 17,
  "totalVnd": 1200000
}
~~~

When `confirmOrder("O900")` succeeds, it must:

1. Transition `orders[O900].status` from `CREATED` to `CONFIRMED`.
2. Increment `orders[O900].version` from 17 to 18 via conditional mutation.
3. Emit `OrderConfirmed` so Inventory Service reserves stock per the business workflow.

An expected event:

~~~json
{
  "eventId": "evt-O900-18-confirmed",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "tenant-a/O900",
  "aggregateVersion": 18,
  "occurredAt": "2026-11-14T08:00:00Z",
  "payload": {
    "orderId": "O900",
    "tenantId": "tenant-a",
    "status": "CONFIRMED",
    "totalVnd": 1200000
  }
}
~~~

These identifiers and values are illustrative only. In a real system, event IDs and operation IDs require explicit uniqueness/idempotency rules; business state and event schemas must follow the domain.

### 2.1. Wrong path: update first, publish second

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant DB as NoSQL DB
    participant Broker as Broker
    API->>DB: Update O900 to CONFIRMED
    DB-->>API: Commit success
    Note over API: Process crashes here
    API--xBroker: OrderConfirmed never published
~~~

Result: `orders[O900] = CONFIRMED`, yet other services **never learn about the event**. If downstream services rely solely on events to proceed, the workflow stalls.

### 2.2. Wrong path: publish first, update second

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant Broker as Broker
    participant DB as NoSQL DB
    API->>Broker: Publish OrderConfirmed
    Broker-->>API: ACK
    API->>DB: Update Order
    DB-->>API: Conflict / failure
    Note over Broker,DB: Consumer can see a fact that never committed
~~~

Result: Inventory or Notification may perform work based on `OrderConfirmed` even though Order remains `CREATED`.

### 2.3. Why `try/catch` alone is insufficient

~~~java
try {
    repository.confirm(orderId);
    broker.publish(event);
} catch (Exception error) {
    retryLater(error);
}
~~~

The process can be killed **right after `repository.confirm` commits** and before any retry intent is persisted durably. Not every failure goes through `catch`: process crashes, power loss, OS kills, and network partitions all open gaps.

### 2.4. Why "putting broker publish inside the DB transaction" is not automatically valid

~~~text
BEGIN DATABASE TRANSACTION
  UPDATE Order
  PUBLISH TO BROKER     <-- external side effect
COMMIT DATABASE TRANSACTION
~~~

A normal database transaction **does not govern broker commits**. If publish succeeds and the DB transaction later rolls back, the broker does not automatically unpublish the event. Achieving a transaction across both systems requires an explicit coordinated-commit protocol/provider, usually bringing heavy costs and limits. Transactional outbox **avoids depending** on such a distributed transaction by **committing the publish intent inside the database itself**.

## 3. Core Idea: Commit Business State and Outbox Record Together

~~~mermaid
flowchart LR
    C["Client"] --> API["Order Service"]
    API --> TX["Atomic DB commit"]
    TX --> O["Order aggregate"]
    TX --> E["Outbox event record"]
    E --> Relay["Outbox relay / CDC connector"]
    Relay --> Broker["Message broker"]
    Broker --> Consumer["Consumer / Inbox"]
    Consumer --> Target["Downstream state"]
~~~

Inside a supported transaction:

~~~text
BEGIN atomic commit
  Conditional update Order O900: CREATED -> CONFIRMED, v17 -> v18
  Insert Outbox event E18: OrderConfirmed, aggregateVersion=18
COMMIT
~~~

There are two outcomes:

- **Commit succeeds:** Order changes and the outbox event exist together.
- **Transaction does not commit:** Neither change takes effect under the transactional contract.

There is no durable state where "Order changed **by that transaction** yet the outbox event does not exist" as long as the transaction fits the chosen scope, isolation, and durability.

**Note:** A transaction can still return a timeout / unknown commit outcome to the client even after committing. An outbox does not make every response deterministic; the application must still handle **idempotency and reconciliation**.

### 3.1. What is an outbox record?

An outbox is durable data inside the database, usually stored in the same system as the business aggregate.

~~~json
{
  "_id": "evt-O900-18-confirmed",
  "eventType": "OrderConfirmed",
  "eventSchemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "tenant-a/O900",
  "aggregateVersion": 18,
  "payload": {
    "orderId": "O900",
    "status": "CONFIRMED"
  },
  "status": "PENDING",
  "createdAt": "2026-11-14T08:00:00Z",
  "publishedAt": null,
  "attemptCount": 0
}
~~~

`PENDING` does not mean the Order transaction is pending: it usually means **the intent to emit the event has committed, while the relay has not yet confirmed a successful publish**.

### 3.2. Who is allowed to create the event?

The event must come from a **business transition accepted by the transaction**. If the conditional Order update fails because the order is already `CONFIRMED` or `CANCELLED`, you must not still insert `OrderConfirmed` from the incoming intent.

### 3.3. When does one operation emit multiple events?

A transaction might emit `OrderConfirmed` and `OrderReadyForFulfillment`, or record one event describing the single transition. What matters is that **every event intent accompanying a state commit** sits inside the transaction boundary; never split part of it into an external network call while still claiming atomicity.

### 3.4. What does an outbox protect?

It protects **the binding between a committed state change and the intended event record**.

It does not by itself guarantee:

- Immediate publication by the relay.
- That broker ACK equals consumer completion.
- That the broker receives each event only once.
- That consumers execute side effects only once.
- Total ordering of events across shards.
- Atomic commits across external services.
- Ability to "recall" an emitted event if other systems change.

## 4. Four Boundaries to Distinguish

~~~text
Boundary 1:
  Business record + Outbox record
  => one database atomic commit (if supported)

Boundary 2:
  Outbox record -> Broker
  => asynchronous publish/ACK, at-least-once common

Boundary 3:
  Broker -> Consumer processing
  => delivery/ack/retry governed by broker contract

Boundary 4:
  Consumer -> Downstream database/external API
  => independent transaction/idempotency requirements
~~~

### 4.1. Atomicity is not durability

A database API may guarantee an atomic transaction, yet survival across failovers depends on **write acknowledgments, replication, persistence, and topology**. When designing zero-loss events, verify **what commit ACK actually means** in your specific configuration.

### 4.2. Atomicity is not isolation

A transaction can be atomic while its isolation level still has limits. Guard transitions with conditions/versions and verify the isolation contract—do not assume two statements in a transaction automatically prevent all business races.

### 4.3. Atomicity is not event delivery

An outbox record merely proves **the intent to publish was persisted durably**. The relay must scan/CDC, retry, and operate reliably so the event eventually publishes under appropriate liveness conditions.

### 4.4. "Transactional" holds only within supported scope

If Order sits in **one partition** and the outbox item sits in **another partition**, while the engine only provides atomic batches within one partition, **putting both commands into a batch does not create a cross-partition transaction**. Use a transaction API spanning both, embed outbox inside the atomic aggregate, or choose another architecture.

## 5. What Does "Within Supported System Boundaries" Mean?

The core prerequisite of this pattern is a **shared atomic write unit** for business state and outbox intent.

| Engine capability | What can you do? | Watch out for |
| --- | --- | --- |
| Atomic mutation of **one document/item** | Embed outbox intent in the same document if model and limits permit | Document size, concurrency, array growth, extraction |
| Atomic batch in **one logical partition** | Place aggregate and outbox under the same partition key | Do not span partitions unless supported by contract |
| Multi-document/item transaction | Update aggregate and insert separate outbox in one transaction | Scope, size/operation limits, read/write concerns, sharding |
| Commit log/change stream of **business writes** | Derive events from committed changes, possibly avoiding explicit outbox records | Event semantics, retention, resume, duplicate delivery |
| Write batches lacking suitable transaction isolation/atomicity | **Insufficient** to guarantee two writes commit together | Crash windows, partial apply, recovery |
| Single-key SET or CAS on one entity | Can protect one aggregate, not an outbox on a different key | Needs shared atomic unit or multi-item transaction |
| Vendor-specific cross-DB/broker transaction | Specialized solutions may exist | Verify official scope, coordinator, costs, failure model |

### 5.1. Do not confuse same database with same transaction

Two collections or tables in the same database **do not make two writes atomic**. A genuine, properly configured transaction API is required.

### 5.2. Do not confuse same partition with same entity

One logical partition can hold multiple documents or items, and an engine may support atomic batches inside that partition. Yet "two records belong to the same tenant" does not mean they **actually share the same partition key** in the schema. Verify the exact partition-key value the engine uses.

### 5.3. Do not confuse replicated with transactional

Replication factor 3 means multiple replicas—**not that writes across keys commit together atomically**. Quorum/consistency levels and transaction atomicity are separate guarantees.

### 5.4. Do not confuse Kafka transactions with DB transactions

A broker may support transactions across broker messages and offsets, yet that does not encompass the application's **NoSQL database write**. Transactional outbox still needs to bind publish intent to the source business write.

## 6. Three Outbox Layouts in NoSQL

### 6.1. Separate outbox collection/table in a multi-record transaction

~~~text
orders:
  key = tenant-a/O900
  status = CONFIRMED
  version = 18

outbox:
  key = evt-O900-18-confirmed
  aggregateId = tenant-a/O900
  aggregateVersion = 18
  status = PENDING
~~~

Pros: relays query/filter the outbox easily, retention/partitioning stay independent, payloads do not bloat the aggregate.

Cons: **requires transactions spanning both records**, and multi-record transactions can increase latency, contention, and storage/log overhead.

### 6.2. Outbox entries embedded inside the aggregate/document

~~~json
{
  "_id": "tenant-a/O900",
  "status": "CONFIRMED",
  "version": 18,
  "pendingEvents": [
    {
      "eventId": "evt-O900-18-confirmed",
      "type": "OrderConfirmed",
      "aggregateVersion": 18
    }
  ]
}
~~~

If a single atomic update modifies `status`/`version` and appends the event to **the same document**, you get single-document atomicity **even when the engine lacks multi-document transactions**.

However, watch out for:

- Document/item size limits.
- Unbounded array growth if the relay fails to prune.
- Concurrency when the relay deletes/marks events inside a document while the API is updating it.
- Indexing and scanning `pendingEvents`.
- Never deleting an event before receiving a true broker ACK.
- Pruning published events concurrently with live business writes.

**Do not use an unbounded embedded array on a hot Order** without bounded retention and safe atomic updates.

### 6.3. CDC from committed business changes

Some engines expose a **change stream/CDC** over committed writes so a relay can derive events:

~~~text
Business transaction
  -> database commit log / change stream
      -> CDC connector
          -> broker event
~~~

Pros: avoids explicit outbox writes for events fully derivable from business-state mutations.

Cons:

- Not every technical record mutation maps to a **meaningful domain event**.
- Change stream payloads may carry only deltas or snapshots depending on API/config.
- Consumers must handle versions, ordering, and schema evolution.
- Retention, resume tokens/checkpoints, and CDC lag must be managed.
- When one business transaction edits multiple records, understand the engine's stream representation and ordering—never assume a single unified domain event.

This is a related option, yet **does not always replace an explicit transactional outbox** when events carry intent or metadata not derivable from a single record mutation.

## 7. Choose Boundaries by Business Aggregate

An **aggregate** is a business unit whose related invariants and transitions are protected at one appropriate authority.

Example Order aggregate:

~~~text
Order O900:
  status: CREATED -> CONFIRMED
  version: 17 -> 18
  outbox: OrderConfirmed(v18)
~~~

Design choices:

- Business key: `(tenantId, orderId)`.
- An aggregate version assigned atomically at commit.
- Event ID tied to the winning transition.
- Outbox in the same atomic scope.
- Broker partition key based on the aggregate key to preserve desired ordering.

### 7.1. Do not cram the entire system into one aggregate

Order, Inventory, Payment, and Shipping may live in **separate services/datastores**. You cannot stretch an "outbox transaction" across all databases simply by placing calls inside one `@Transactional` Java method if the transaction manager governs only one source.

### 7.2. Outbox commonly pairs with asynchronous workflows

~~~text
Order: CONFIRMED + OrderConfirmed outbox
   |
   v
Inventory consumes -> reserve stock + StockReserved outbox
   |
   v
Payment consumes -> capture + PaymentCaptured outbox
   |
   v
Order consumes -> READY_FOR_SHIPMENT + event
~~~

Each service guards its local invariants, emits events via its outbox, and workflows are coordinated via a **saga/process manager** with idempotency and compensation as needed.

Using an outbox at every local step does not make the whole chain one atomic commit.

## 8. MongoDB: Multi-Document Transaction Between Order and Outbox

MongoDB is an example of a document NoSQL database **capable of multi-document transactions** in supported deployments and releases. You can store Orders in `orders`, events in `outbox`, and commit both in **one session transaction**.

### 8.1. Collection design

`orders`:

~~~json
{
  "_id": "tenant-a/O900",
  "tenantId": "tenant-a",
  "orderId": "O900",
  "status": "CREATED",
  "version": 17
}
~~~

`outbox`:

~~~json
{
  "_id": "evt-O900-18-confirmed",
  "tenantId": "tenant-a",
  "aggregateId": "tenant-a/O900",
  "aggregateVersion": 18,
  "eventType": "OrderConfirmed",
  "payload": {
    "orderId": "O900",
    "status": "CONFIRMED"
  },
  "status": "PENDING",
  "attemptCount": 0
}
~~~

### 8.2. Illustrative MongoDB-style transaction

~~~javascript
// Illustrates transaction orchestration; exact release/driver
// must use MongoDB's proper API and retry/commit handling.
const session = client.startSession();

try {
  await session.withTransaction(async () => {
    const result = await db.collection("orders").updateOne(
      {
        _id: "tenant-a/O900",
        status: "CREATED",
        version: 17
      },
      {
        $set: { status: "CONFIRMED" },
        $inc: { version: 1 }
      },
      { session }
    );

    if (result.modifiedCount !== 1) {
      throw new Error("ORDER_STATE_CONFLICT");
    }

    await db.collection("outbox").insertOne(
      {
        _id: "evt-O900-18-confirmed",
        aggregateId: "tenant-a/O900",
        aggregateVersion: 18,
        eventType: "OrderConfirmed",
        eventSchemaVersion: 1,
        payload: { orderId: "O900", status: "CONFIRMED" },
        status: "PENDING",
        attemptCount: 0,
        createdAt: new Date()
      },
      { session }
    );
  }, {
    // Transaction/readConcern/writeConcern options
    // must be chosen from official docs and actual deployment.
  });
} finally {
  await session.endSession();
}
~~~

This snippet illustrates a **transaction concept**; in a real app, `db` must point to the same database/cluster/session with valid transaction settings, using error handling matching your driver version's contract.

### 8.3. Why is the conditional update inside the transaction?

If Order is already `CANCELLED` or `CONFIRMED`, the update with predicate `status=CREATED,version=17` matches zero documents. Throwing inside the callback ensures the transaction **does not commit the outbox event**. Thus `OrderConfirmed` only accompanies an accepted transition.

### 8.4. Why must the event ID be stable?

A transaction callback can be retried by the driver on retryable errors depending on the API. If each attempt generates a brand-new event ID without request-level idempotency, client retries after unknown outcomes make it hard to tell which event committed.

Approach:

- Assign `logicalOperationId` before starting the transaction.
- Derive event identity deterministically from the transition or keep a durable mapping between operation and outcome.
- Enforce unique constraints/indexes on event IDs and business keys.
- Handle duplicate requests by looking up prior outcomes rather than creating new mutations.

### 8.5. Unknown transaction commit results

A transaction can commit while the client times out waiting for the ACK. Never assume `withTransaction()` throwing **proves the transaction did not commit**. Drivers have specific commit-retry logic and error labels/protocols; the application needs a path to look up state or `operationId`.

### 8.6. When collections are sharded

MongoDB supports transactions in suitable sharded deployments, yet consult version-specific docs for:

- Session/transaction requirements and transaction lifetime limits.
- Read concern, write concern, and snapshot behavior.
- Distributed transaction overhead across multiple shards.
- Shard keys, unique indexes, and targeting.
- Transaction retries and abort conflicts.
- Cost of long-running transactions during migrations or high contention.

**Never assume a 2-record transaction on one shard has the same cost and liveness as one spanning multiple shards.**

### 8.7. Single-document atomic alternative

To avoid multi-document transactions, one atomic mutation can update Order and `pendingEvents` on **the Order document itself**.

Illustrative example:

~~~javascript
db.orders.updateOne(
  {
    _id: "tenant-a/O900",
    status: "CREATED",
    version: 17
  },
  {
    $set: { status: "CONFIRMED" },
    $inc: { version: 1 },
    $push: {
      pendingEvents: {
        eventId: "evt-O900-18-confirmed",
        type: "OrderConfirmed",
        aggregateVersion: 18
      }
    }
  }
);
~~~

Use this only if domain, retention, and size limits permit. When the relay prunes elements from the array, coordinate against concurrent updates so new events are never accidentally dropped.

### 8.8. MongoDB Change Streams

A relay can watch `outbox` via a **change stream** to detect committed events; it must store **resume tokens/checkpoints** and handle disconnects, retention, and retries. Change streams **do not** make broker publishing part of the database transaction.

If the relay calls `watch()` and receives the same event again after a restart/resume, consumers still need idempotency.

## 9. DynamoDB: `TransactWriteItems` with Order and Outbox

DynamoDB provides **`TransactWriteItems`** to execute actions with transaction semantics within **the scope, limits, and deployment supported by service documentation**. It can atomically write:

1. Conditional Order update.
2. Put new outbox item.
3. (Depending on design) Put idempotency record.

in a single transaction request.

### 9.1. Item modeling

~~~text
Orders table:
  PK = TENANT#tenant-a
  SK = ORDER#O900
  status = CREATED
  version = 17

Outbox table:
  PK = OUTBOX#tenant-a#bucket-2026-11-14
  SK = EVENT#evt-O900-18-confirmed
  aggregateId = tenant-a/O900
  aggregateVersion = 18
  state = PENDING
~~~

Choose partition keys for actual workload patterns. A single `OUTBOX#ALL` creates a **hot partition**; sharding into buckets requires matching checkpoint/ordering logic.

### 9.2. Transaction pseudocode

~~~text
TransactWriteItems(
  Update Orders item:
    Key=(TENANT#tenant-a, ORDER#O900)
    Condition: status=CREATED AND version=17
    Effect: status=CONFIRMED, version=18

  Put Outbox item:
    Key=(OUTBOX#tenant-a#bucket, EVENT#evt-O900-18-confirmed)
    Condition: attribute_not_exists(PK)
    Fields: eventType=OrderConfirmed, aggregateVersion=18, ...
)
~~~

When the transaction succeeds per contract, the business update and outbox item commit together. If any action fails its condition, no event is persisted.

**Documentation items to verify** for your `TransactWriteItems` usage:

- Action count and total payload size limits.
- Same-account/Region table requirements and deployment constraints.
- API restriction against targeting the same item with multiple actions.
- Transaction conflicts, throttling, and cancellations.
- Client request token idempotency windows and retry behavior.
- Never treat this transaction as a **cross-region transaction** for Global Tables.

### 9.3. Idempotency on API retries

DynamoDB provides specific idempotency tokens for transaction APIs, yet **time windows, matching-payload rules, and post-timeout behavior** must be read from current docs. Do not rely solely on a short-lived token if business retries can arrive days later.

Long-lived designs can store `operationId`/result inside the same transaction (as a separate item within limits) and look it up on client retries.

### 9.4. DynamoDB Streams as a relay source

Once the outbox item commits, a **DynamoDB Streams** consumer can receive the item change record and publish to a broker:

~~~text
TransactWriteItems commit:
  Order updated
  Outbox item created
            |
       DynamoDB Streams
            |
       Stream relay
            |
         Broker
~~~

Notes:

- Streams are a **change-record transport**, not broker publishing inside the transaction.
- Stream consumers can retry and duplicate; deduplicate by event ID.
- Ordering guarantees hold within defined shard scopes—**never assume global ordering across the whole table/partitions or across all items in a transaction**.
- Streams have bounded retention/replay; long relay outages require a durable fallback source for backfill.
- When filtering or transforming events, verify the stream view type and which attributes are present.

### 9.5. TTL cannot confirm publication

Never use DynamoDB TTL to declare "the event was sent" or rely on TTL timing for immediate deletion. TTL cleanup runs asynchronously with timing distinct from transaction ACKs.

Cleanup workers must follow explicit publish-state, retention, and replay policies—not `expiresAt` alone.

### 9.6. Global Tables and multi-region writes

If multiple regions can update an Order, inspect the conflict-resolution and transaction-scope contract for Global Tables. A `TransactWriteItems` call in one Region **does not guarantee atomic simultaneous visibility of state and outbox in every Region**.

For strong invariants, you may need a **single authoritative region per aggregate** or a specialized ownership/cross-region protocol. An outbox does not resolve conflicts between two divergent `OrderConfirmed` events.

## 10. Azure Cosmos DB for NoSQL: `TransactionalBatch` per Logical Partition

Another option is **`TransactionalBatch`** when operations share **one logical partition** in the same container per product contract.

### 10.1. Co-locating aggregate and outbox under one partition key

Example:

~~~text
Container: OrdersAndEvents
Partition key path: /tenantOrderKey

Item Order:
  id = order-O900
  tenantOrderKey = tenant-a/O900
  type = ORDER

Item Outbox:
  id = evt-O900-18-confirmed
  tenantOrderKey = tenant-a/O900
  type = OUTBOX
~~~

Two items sharing `tenantOrderKey` can participate in a transactional batch within that scope.

### 10.2. `TransactionalBatch` pseudocode

~~~text
TransactionalBatch(partitionKey="tenant-a/O900")
  Patch Order id=order-O900
    with conditional version/state guard
  Create Outbox id=evt-O900-18-confirmed
Execute
~~~

Exact predicate, ETag, and patch support depend on the API and SDK version. If operations cross logical partition boundaries, **they no longer form a single transaction**.

### 10.3. Change feed and outbox

Cosmos DB's change feed can observe committed outbox items and push them to a broker. You must still persist checkpoints, handle duplicates, respect documented ordering scopes, support replays, and manage outbox item lifecycles.

### 10.4. Benefits and trade-offs of single-partition co-location

Pros: clean atomicity without cross-partition distributed transactions.

Trade-offs:

- Aggregate and outbox must share the **exact same logical partition key**.
- Traffic on a hot tenant or order can create a hot partition.
- Outbox retention and read patterns tie into container/partition design.
- Transactional batches carry API, RU/cost, and size limits to check against your service release.

Never put outbox items in a separate `OUTBOX` partition while still calling it a single-partition atomic batch.

## 11. Systems Requiring Extra Caution on Transactional Scope

### 11.1. Cassandra/ScyllaDB and CQL `BATCH`

Wide-column engines offer `BATCH`, `LOGGED BATCH`, `UNLOGGED BATCH`, and conditional statements/LWTs per release. However:

- **Batches do not equal arbitrary multi-partition ACID transactions** with full isolation.
- Logged batches have specific recovery and atomic-application guarantees that must be read accurately; do not assume they give an atomic conditional Order update + independent Outbox row across arbitrary failures.
- LWTs carry transaction/consensus semantics within bounded scopes, not across arbitrary partitions.
- Cross-partition workflows require careful source-of-truth design and compensation/replay.

Therefore never write:

~~~sql
BEGIN BATCH
  UPDATE orders ...;
  INSERT INTO outbox ...;
APPLY BATCH;
~~~

and assume **the guarantees of a serializable multi-document transaction**. Using that pattern requires proving **atomicity and commit preconditions** for your invariants from official docs for that engine, version, and topology.

### 11.2. Redis `MULTI`/`EXEC` and Lua scripts

Redis executes non-interleaved groups of commands via `MULTI`/`EXEC` or scripts within supported scopes; yet:

- Never assume Redis `MULTI`/`EXEC` provides relational-style ACID rollback when a command errors at runtime.
- Durability and failover state depend on persistence and replication contracts.
- Redis Cluster restricts multi-key operations across hash slots.
- TTLs, eviction, and memory pressure can make Redis unsuitable for long-term durable outboxes unless explicitly engineered.
- Broker publishing still sits outside Redis command execution.

If you store publish intent in Redis, **thoroughly analyze durability, eviction, replication, recovery, and atomic key scope**—never call a `SET`/`PUBLISH` pair a transactional outbox.

### 11.3. Document databases without multi-document transactions

When an engine only supports atomic single-document updates:

- You can **embed outbox intent inside the aggregate** in one atomic update if size and retention allow.
- You can emit events from the business document's **change feed** if domain events are unambiguously derivable.
- Or redesign/adopt storage with suitable atomicity.
- Never write aggregate and outbox as two separate documents and label it "transactional."

### 11.4. Same database vendor, two separate clusters

Two separate NoSQL clusters do not share a local transaction merely by sharing a vendor name. You need a **common authoritative commit boundary** or a distributed workflow with reconciliation.

## 12. Read the Protocol Contract Before Finalizing Architecture

Fill out a design review table from **official documentation for the exact release and configuration**:

| Question | Why it matters |
| --- | --- |
| Which **shared atomic scope** holds business record and outbox? | Core prerequisite of outbox |
| Which transaction API commits both writes together? | Avoid confusing batch with transaction |
| Does the transaction work across collections/tables/partitions/shards? | Identifies topology boundaries |
| Are conditional mutations evaluated at commit? | Prevents events from failed transitions |
| Does a crash right after commit ACK lose writes? | Durability and failover |
| How are transaction timeouts / unknown outcomes surfaced? | Idempotency and reconciliation |
| Does the SDK auto-retry callbacks or commits? | Prevents regenerating event IDs and duplicates |
| With what guarantee do CDC/streams emit committed changes? | Publisher design |
| What are stream retention, checkpoint, and resume semantics? | Recovery after long relay downtime |
| Does cleanup/TTL execute immediately? | Prevents premature event deletion |
| What are size, operation-count, and transaction-lifetime limits? | Capacity planning |
| Is ordering global or per-key/per-partition? | Per-aggregate ordering |
| How do multi-region concurrent writers resolve conflicts? | Avoids breaking authority |

### 12.1. Never infer guarantees from API names

"Batch," "transaction," "stream," "atomic," and "exactly-once" have **widely varying scopes** across products. Never declare an architecture safe from a name alone without an official contract for that exact scope.

### 12.2. Versions and drivers are part of the contract

Whenever you change:

- Database or SDK versions.
- Replication mode or read/write concern.
- Single-partition to sharded multi-partition layouts.
- Single-region to multi-region active-active.
- Aggregate or outbox sizes.
- CDC retention or broker producer modes.

re-read the contract. A single-partition atomic design can **lose its validity** once partitioning changes.

## 13. Relay: How Does an Outbox Record Travel from Database to Broker?

After the Order + Outbox transaction:

~~~text
Database:
  Order O900 = CONFIRMED, v18
  Outbox E18 = PENDING

Broker:
  does not yet have OrderConfirmed
~~~

An **outbox relay** (publisher, dispatcher, or connector) finds committed records not yet confirmed published and sends them.

### 13.1. Two common relay models

**Polling publisher:**

~~~text
Loop:
  1. Query due PENDING events.
  2. Claim event (if multiple workers).
  3. Publish with eventId and aggregateKey.
  4. Wait for broker ACK.
  5. Mark PUBLISHED or advance checkpoint.
  6. On error: retry/backoff/reconcile.
~~~

**CDC/change stream publisher:**

~~~text
Database commit
   -> commit log / change stream
      -> connector sees outbox insertion
         -> publishes event
            -> persists checkpoint/resume position
~~~

Neither model **eliminates duplicates on its own**: crashing between broker ACK and marking/checkpointing still causes redelivery.

### 13.2. Polling vs. CDC

| Criterion | Polling outbox | CDC/change stream |
| --- | --- | --- |
| Detecting new records | Query index/table | Subscribe to commit stream |
| Latency | Tied to polling interval | Near commit time when stream is healthy |
| Database load | Queries, claims, updates | Log/stream reads and checkpoints |
| Ordering | Must structure claims/queries explicitly | Follows guaranteed stream/shard scope |
| Recovery | Scan `PENDING`/expired leases | Resume token/sequence + backfill on gaps |
| Scale-out | Shard/bucket claims | Parallel consumers per stream partition |
| Retention | Outbox records retained explicitly | Finite stream retention; can pair with outbox |
| Common failures | Claim races, retry storms, hot pending indexes | Expired resume tokens, lag, backpressure |
| Debuggability | Record statuses easy to query | Requires logging checkpoints and event IDs |

**Neither model is universally better.** Choose based on data source, latency, event rate, CDC support, replay needs, cost, and operational maturity.

## 14. Polling Publisher and State Design

An outbox record may transition through:

~~~mermaid
flowchart TD
    P["PENDING"] --> C["CLAIMED / IN_FLIGHT"]
    C -->|Broker ACK| S["PUBLISHED"]
    C -->|Transient error| R["RETRY_WAIT"]
    R --> P
    C -->|Lease expires / crash| P
    C -->|Poison event| D["QUARANTINED / DLQ"]
    D -->|Reviewed and repaired| P
~~~

`CLAIMED` is a **relay state**; it does not mean the broker received the event.

### 14.1. Schema for polling

~~~json
{
  "eventId": "evt-O900-18-confirmed",
  "aggregateId": "tenant-a/O900",
  "aggregateVersion": 18,
  "eventType": "OrderConfirmed",
  "payload": {"orderId": "O900", "status": "CONFIRMED"},
  "status": "PENDING",
  "createdAt": "2026-11-14T08:00:00Z",
  "nextAttemptAt": "2026-11-14T08:00:00Z",
  "attemptCount": 0,
  "claimOwner": null,
  "claimGeneration": 0,
  "claimUntil": null,
  "lastErrorCode": null,
  "publishedAt": null
}
~~~

### 14.2. Indexing/partitioning for the relay

Polling must quickly find **due events**, typically by `status` + `nextAttemptAt` + bucket/shard. Do not put every event under one static partition key under high traffic.

Illustrative query model:

~~~text
WHERE status IN (PENDING, RETRY_WAIT)
  AND nextAttemptAt <= now
ORDER BY nextAttemptAt
LIMIT batchSize
~~~

Verify the engine supports the corresponding query and index semantics. Cassandra and DynamoDB have different access patterns and index rules than MongoDB; never apply SQL pseudocode literally across engines.

### 14.3. Claiming via conditional update

When multiple workers poll concurrently, never do:

~~~text
Worker A: read PENDING
Worker B: read PENDING
Worker A: publish
Worker B: publish
~~~

without a claim rule. A transaction/CAS transitions:

~~~text
PENDING -> CLAIMED(worker-A, claimGeneration=42, claimUntil=T)
~~~

only if the event is still `PENDING` or its lease expired. Worker B loses the claim and skips it.

### 14.4. Claims do not create exactly-once

Worker A claims an event and pauses longer than its lease. Worker B takes over and publishes. A resumes and **may also publish**. The broker does not magically know both publishes represent one business event unless publishers attach event identity/ordering protocols.

Thus `CLAIMED` reduces contention and balances load, yet **consumer idempotency remains mandatory**.

### 14.5. Fencing outbox updates

When A resumes and attempts to update status or attempt count, guard with `claimOwner + claimGeneration` or an equivalent condition so it cannot overwrite state managed by the new worker.

Still, a broker ACK received by A proves the event was published; depending on design, marking `PUBLISHED` may be valid if events are immutable and commit preconditions hold. The key is **defining transitions with exact semantics** rather than assuming claim leases uniquely govern delivery outcomes.

### 14.6. Event payloads must be immutable

One `eventId` must always represent **the exact same logical event payload**. Retrying `E18` with a different payload than the original `E18` lets consumer deduplication by `eventId` silently drop critical updates.

Store:

~~~text
eventId
eventSchemaVersion
payloadHash
immutablePayload
~~~

When the same ID appears with a different payload hash, treat it as a **data integrity conflict**, never accept it silently.

## 15. Java Relay Pseudocode: Claim, Publish, ACK

This code sketches the flow; `OutboxStore`, `BrokerProducer`, and `Claim` are hypothetical interfaces. CAS/claim/mark conditions must use operations **supported atomically by your NoSQL engine**.

~~~java
void dispatchOnce(OutboxStore store, BrokerProducer producer) {
    List<OutboxEvent> due = store.findDueEvents(100);

    for (OutboxEvent candidate : due) {
        Claim claim = store.tryClaim(
            candidate.eventId(),
            "relay-node-7",
            Duration.ofSeconds(30)
        );

        if (claim == null) {
            continue; // Another worker claimed or event already done.
        }

        OutboxEvent event = claim.event();

        try {
            // The broker message keeps the SAME logical event ID
            // across every delivery attempt.
            BrokerAck ack = producer.publishAndAwaitAck(
                event.aggregateId(),  // partition/routing key
                event.eventId(),      // message/event ID
                event.eventType(),
                event.schemaVersion(),
                event.payload()
            );

            if (!ack.meetsConfiguredDurabilityContract()) {
                throw new RetryablePublishException("ACK not sufficient");
            }

            store.markPublishedIfClaimMatches(
                event.eventId(),
                claim.owner(),
                claim.generation(),
                ack.ackMetadata()
            );
        } catch (RetryablePublishException ex) {
            store.rescheduleIfClaimMatches(
                event.eventId(),
                claim.owner(),
                claim.generation(),
                computeBackoffWithJitter(event.attemptCount())
            );
        } catch (UnknownPublishOutcomeException ex) {
            // May have been accepted by the broker.
            // Retrying may duplicate delivery; consumer MUST deduplicate.
            store.rescheduleIfClaimMatches(
                event.eventId(),
                claim.owner(),
                claim.generation(),
                computeBackoffWithJitter(event.attemptCount())
            );
        }
    }
}
~~~

### 15.1. What this pseudocode omits

- Real drivers/clients and schema mappings.
- Broker producer transaction/ACK configuration types.
- Schedulers, rate limiters, and resource cleanup.
- Handling every error class and failures of `markPublishedIfClaimMatches`.
- Proving strict ordering across two events for the same aggregate.
- DLQs, alerting, and pause/replay controls.

**This is not production-ready copy-paste code**, but a starting point to make business contracts explicit.

### 15.2. Why `publishAndAwaitAck` does not guarantee consumer processing

A broker ACK means the broker accepted the message under the producer configuration contract. Consumers may not have read it yet, may fail, or may not have committed downstream effects. Never return `OrderFulfilled` to a client based solely on the producer ACK of `OrderConfirmed`.

### 15.3. Should you delete outbox records right after ACK?

You can, provided:

- The broker ACK contract is strong enough for requirements.
- No replay or audit is needed past that window.
- Reconciliation exists when mark/delete fails.
- Deletion does not break needed indexes or checkpoints.

Keeping `PUBLISHED` status and pruning on an explicit retention schedule is usually easier to debug than immediate deletion.

## 16. Four Relay Crash Windows

| Crash point | Outbox DB | Broker | Result on restart |
| --- | --- | --- | --- |
| A. Before relay reads | `PENDING` | Not published | Relay reads later, publishes |
| B. After claim, before send | `CLAIMED` | Not published | Lease expires, another worker retries |
| C. Broker received, ACK lost | `PENDING`/`CLAIMED` | **May already have event** | Retry may publish duplicate |
| D. Broker ACK succeeded, before marking `PUBLISHED` | `PENDING`/`CLAIMED` | Event exists | Retry republishes event |

**This directly proves why at-least-once is standard.** Avoiding duplicates under special constraints requires stronger end-to-end transactional protocols within vendor-supported bounds; never assume transactional outbox gives zero duplicates by default.

### 16.1. Conditions for zero event loss

Outbox records must be:

1. Committed durably alongside the business mutation.
2. Never deleted before delivery is sufficiently confirmed.
3. Available for retry/recovery across crashes.
4. Processed by a relay that restarts and retries when dependencies recover.

Hence "outbox guarantees every event eventually publishes" relies on **liveness assumptions**: durable source, broker eventually available, functioning relay, policy never drops events, and valid recovery.

### 16.2. Duplicates do not mean the outbox is broken

Two broker messages sharing the same `eventId` are typically a **valid outcome of at-least-once delivery** retries. Proper design ensures consumers never apply the business effect twice.

### 16.3. A lost ACK never implies failure

~~~text
Relay -> Broker: E18
Broker: persisted E18
Broker -> Relay: ACK (lost)
Relay: timeout
~~~

If the relay marks `FAILED_PERMANENT` on timeout, the workflow can stall permanently. Usually retry with the exact same event ID and accept duplicates.

## 17. CDC / Change Stream Publisher: Checkpoints Are Part of Correctness

Suppose a relay reads a stream:

~~~text
offset 100: Outbox E17 committed
offset 101: Outbox E18 committed
offset 102: Outbox E19 committed
~~~

The relay persists **the processed position** to resume after restart. Yet checkpoints and broker ACKs **do not share one transaction** without an explicit combined protocol.

### 17.1. Checkpointing before publish loses events

~~~text
Read E18 at offset 101.
Save checkpoint=101.
Process crashes before broker publish E18.
Restart resumes after 101.
E18 may be skipped.
~~~

**Never advance durable checkpoints past events that have not yet met the publish guarantee.**

### 17.2. Checkpointing after publish creates a duplicate window

~~~text
Publish E18 -> broker ACK.
Process crashes before checkpoint=101.
Restart re-reads E18.
Publishes duplicate E18.
~~~

This is at-least-once behavior; consumer deduplication is mandatory whenever side effects must not repeat.

### 17.3. Resume token / sequence semantics

Products use mechanisms such as:

- Resume tokens.
- Stream shard iterators / sequence numbers.
- Partition offsets.
- CDC log sequences / watermarks.

**Never compare offsets from two independent partitions** to infer system-wide causal order. Never convert these tokens into timestamps or business versions.

### 17.4. When checkpoints fall past retention

If a connector stays down longer than stream retention, resuming becomes invalid.

Plan for:

- Scanning un-published `PENDING` outbox records.
- Snapshots/backfills with reconciliation.
- Storing commit logs/change feeds in longer-retention storage.
- Gap detection and escalating alerts.

Never silently jump to `latest` and claim all historical domain events were sent.

### 17.5. CDC from outbox vs. CDC directly from Order

**CDC from outbox:** Event payload, `schemaVersion`, and `eventId` capture **the exact domain intent created by the transaction**.

**CDC directly from Order:** Connectors must infer `eventType` from before/after states or deltas; they may be unable to tell `OrderConfirmedByUser` from `OrderConfirmedByBatch` from a status column alone. When domain semantics matter, an explicit outbox gives tighter control over event contracts.

## 18. Idempotent Consumers: Blocking Twice-Applied Events

Suppose Inventory Service receives the same `OrderConfirmed` twice:

~~~text
Broker delivers event E18 attempt #1.
Broker delivers event E18 attempt #2.
~~~

The consumer must never deduct stock twice.

### 18.1. Mistake: check then update in two separate steps

~~~text
IF not processed(E18):
    decrement inventory
    record processed(E18)
~~~

If the process crashes **after decrementing and before recording processed**, retrying `E18` decrements again.

If two workers receive the duplicate concurrently, both see `not processed` and both apply it.

### 18.2. Correct within a shared transaction/atomic boundary

An inbox design:

~~~text
BEGIN atomic transaction
  IF inbox[E18] already exists:
      RETURN previous result

  IF enough stock / business condition:
      reserve inventory for order O900
      INSERT inbox[E18] = PROCESSED, result=reservationId
  ELSE:
      record valid business outcome for E18
COMMIT
~~~

The condition must be checked **atomically** alongside the business effect inside a capable engine. If `inbox` and `inventory` sit in different partitions outside transaction support, the pattern is unsafe.

### 18.3. Inbox schema

~~~json
{
  "consumerId": "inventory-reserver-v1",
  "eventId": "evt-O900-18-confirmed",
  "payloadHash": "sha256-of-canonical-payload",
  "result": "RESERVED",
  "reservationId": "RES-O900",
  "processedAt": "2026-11-14T08:00:03Z"
}
~~~

The unique identity should usually be `(consumer identity, eventId)` because **multiple distinct consumers process the same event independently**. One event may flow to Inventory, Notifications, and Analytics; never use a single global "processed" flag that blocks other consumers.

### 18.4. Business keys are sometimes stronger than event IDs

If two **distinct event IDs** carry the same reservation intent for Order `O900`, deduplicating by `eventId` alone does not prevent double reservation.

A business invariant like:

~~~text
At most one successful reservation per (tenantId, orderId, sku)
~~~

requires a unique/conditional reservation key or equivalent guard. Event-ID deduplication helps replays; **it does not replace business uniqueness**.

### 18.5. External APIs lack inbox transactions

If a consumer calls a payment provider or email gateway outside the database, that external call cannot sit inside the local DB transaction normally. You need:

- Provider idempotency keys where supported.
- Persisted workflow state and operation IDs.
- Outcome lookups and reconciliation.
- Appropriate compensation where atomicity does not exist.
- Never claim "exactly-once payment" without a provider contract.

### 18.6. Kafka/broker offset commits are a separate scope

A consumer commits its broker offset after applying the business effect. If DB commits and the process crashes before offset ACK, the event replays. If the offset commits before DB commit, the event can be skipped. **Inbox + atomic business write** protects source effects against duplicates, while offsets track broker read position.

## 19. End-to-End Flow with Publisher and Consumer

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant ODB as Order DB
    participant Relay as Outbox relay
    participant Broker as Broker
    participant Inv as Inventory consumer
    participant IDB as Inventory DB
    API->>ODB: Commit Order v18 and Outbox E18 atomically
    ODB-->>API: Commit ACK
    Relay->>ODB: Read E18 from outbox / stream
    ODB-->>Relay: E18
    Relay->>Broker: Publish E18, key=tenant-a/O900
    Broker-->>Relay: ACK
    Relay->>ODB: Mark E18 published
    Broker->>Inv: Deliver E18
    Inv->>IDB: Conditional reserve + inbox E18 atomically
    IDB-->>Inv: RESERVED (or prior result)
    Inv-->>Broker: Consumer ACK
~~~

### 19.1. Outbox and inbox are two separate boundaries

**Order DB:** protects the Order transition + event intent.

**Inventory DB:** protects the reservation effect + processed event marker.

**Broker:** transports, retries, and may deliver duplicates.

All three work together for **end-to-end reliability**, yet there is no global system transaction simply because both ends use local transactions.

### 19.2. Do not treat downstream receipts as updated source state

Order Service seeing `Outbox E18=PUBLISHED` does not prove Inventory reserved stock. When the workflow must know, Inventory emits `StockReserved`/`StockReservationFailed` via its own outbox; Order Service consumes it and updates Order state under its own transaction/conditional policy.

### 19.3. Correlation IDs are essential

Distinguish:

~~~text
requestId            = HTTP request attempt / trace
logicalOperationId   = idempotency key of business action
eventId              = specific domain event
aggregateId          = entity with its own lifecycle
correlationId        = workflow/order spanning multiple events
causationId          = event/operation that triggered the current event
consumerId           = component dedup namespace
~~~

Never overload one arbitrary UUID for every role when distinct semantics are required.

## 20. Ordering: Not Every Event Can Be Emitted in Parallel

Suppose Order `O900` commits two transitions in order:

~~~text
Version 18: OrderConfirmed
Version 19: OrderCancelled
~~~

If the relay sends `E19` before `E18` and the consumer blindly processes in arrival order:

~~~text
Consumer sees CANCELLED
Consumer then sees CONFIRMED
Final state incorrectly becomes CONFIRMED.
~~~

Outbox ensures **publish intent is not lost**, yet does not automatically ensure consumers apply every event in order.

### 20.1. Ordering scope should be explicit

Typically needed:

~~~text
For same aggregateId:
  E18 before E19 before E20
~~~

Not necessarily required:

~~~text
All events for all orders globally have one total order.
~~~

Global total ordering is expensive and often unnecessary. `Order O900=18` and `Order O901=6` cannot even be compared to infer causal order across two Orders.

### 20.2. Aggregate version and event sequence

A record:

~~~json
{
  "eventId": "evt-O900-19-cancelled",
  "aggregateId": "tenant-a/O900",
  "aggregateVersion": 19,
  "eventType": "OrderCancelled"
}
~~~

Consumers can persist `lastAppliedAggregateVersion` and use a **version guard** when events carry full-state transitions or compatible semantics.

### 20.3. Out-of-order full-state snapshots

~~~text
Consumer receives E19:
  full-state Order.status=CANCELLED, version=19.
Consumer receives E18:
  full-state Order.status=CONFIRMED, version=18.
~~~

If the read model only needs the latest state:

~~~text
if incoming.version > current.lastAppliedVersion:
    replace projection using incoming full state
else:
    ignore duplicate/older snapshot
~~~

Preconditions: `aggregateVersion` is **strictly monotonically increasing within one authority**, the event carries a complete snapshot sufficient for the projection, and no business side effect must run for the skipped event.

### 20.4. Out-of-order delta events cannot be dropped casually

~~~text
E18: add 5 points
E19: subtract 2 points
~~~

If a consumer receives `E19` first, applies it, and drops `E18` as stale, the result is wrong.

For **delta events**, you must:

- Wait for contiguous versions, e.g. `current=17` accepts only `18` then `19`.
- Buffer early events per aggregate.
- Request replay on detected gaps.
- Or use operations/CRDT semantics designed to commute under reordering.

**Never apply a single version-guard rule blindly to every event kind.**

### 20.5. Broker partition key by aggregate

One strategy:

~~~text
partitionKey = tenantId + "/" + orderId
~~~

Events for the same Order generally route to the same broker partition per broker policy, supporting **per-partition ordering**.

Yet this is still insufficient if:

- Multiple relay workers publish **`E19` before `E18`** to the broker.
- Producer retries reorder messages if configuration allows.
- Broker repartitioning or failovers alter partition guarantees.
- Consumers process messages from the same partition across multiple threads and commit out of order.

Ordering must be protected **from outbox selection through publisher, broker, and consumer**, not by partition key alone.

### 20.6. Keep one in-flight publish per aggregate when strict order is needed

Approach:

~~~text
For aggregate O900:
  eligible E18 first.
  Do not send E19 until E18 satisfies publish rule.
  Publish E19 next.
~~~

This does not restrict the system to one worker overall; you can process **many aggregates in parallel** while serializing per aggregate key. Scaling concurrency must watch out for **hot aggregates** and throughput.

### 20.7. Never rely solely on `createdAt` for ordering

`createdAt` can collide or suffer clock skew. When strict order is required, use aggregate version, commit sequence, or engine-guaranteed log position paired with an event ID tie-breaker for deterministic scans.

### 20.8. One transaction emitting multiple events for the same aggregate

If one transaction creates two domain events at the same aggregate version, add:

~~~text
(aggregateVersion, eventOrdinal)
~~~

such as `(18,1)` and `(18,2)`. Never assign both the same version and expect version comparison alone to order them.

## 21. Event Contracts and Schema Evolution

An outbox record surviving long enough may be published by a **newer application version than the one that created it**. Consumers also deploy independently. Therefore manage event schemas like APIs.

### 21.1. Suggested fields

~~~json
{
  "eventId": "evt-O900-18-confirmed",
  "eventType": "OrderConfirmed",
  "schemaVersion": 2,
  "aggregateType": "Order",
  "aggregateId": "tenant-a/O900",
  "aggregateVersion": 18,
  "tenantId": "tenant-a",
  "occurredAt": "2026-11-14T08:00:00Z",
  "correlationId": "checkout-512",
  "causationId": "cmd-confirm-O900",
  "payload": {
    "orderId": "O900",
    "currency": "VND",
    "totalMinorUnits": 1200000,
    "status": "CONFIRMED"
  }
}
~~~

### 21.2. Why include `schemaVersion`?

Suppose v1 used:

~~~json
{"total": 1200000}
~~~

and v2 changed to:

~~~json
{"currency": "VND", "totalMinorUnits": 1200000}
~~~

A v1 event can still be replayed after consumers run only v2 code. Never rely on "simultaneous deploy" as a guarantee, because outboxes and brokers hold older events.

### 21.3. Compatibility strategies

- Add optional fields that older consumers can ignore safely.
- Never remove or repurpose fields without a migration contract.
- Use schema registries/validation where appropriate.
- Support multiple versions in consumers during transition windows.
- Use deterministic upcasters/transformers from old payloads to new models.
- Bound support/replay windows to retention policies.

### 21.4. Events are committed facts, not arbitrary commands

`OrderConfirmed` is **an event describing a domain fact**. `ConfirmOrder` is **a command requesting a state transition** that might fail.

If an outbox holds `ConfirmOrder` before the transition wins, other consumers can mistake an intent for a fact. Keep names, payloads, and transaction semantics crystal clear.

### 21.5. Never emit all internal fields

Outbox events often act as cross-service APIs. Never dump passwords, tokens, unnecessary personal addresses, or sensitive attributes onto the broker just because they "were handy in the document." Enforce data minimization, encryption/access controls, retention, and erasure policies.

### 21.6. Privacy and historical replays

An event payload can live across outboxes, brokers, DLQs, and analytics stores. When privacy deletion or anonymization is requested, policy must span every copy—deleting the source Order alone is not enough. Consider opaque IDs and authorized consumer lookups instead of embedding full PII everywhere.

## 22. Backpressure, Retries, and Poison Events

An outbox relay can encounter:

- Broker temporarily lacking a leader.
- Network timeouts.
- Producer throttling.
- Broker message size limit exceeded.
- Invalid event schemas.
- Auth/ACL failures.
- Partition mismatches or serialization bugs.

### 22.1. Retry classification

| Error | Example | Handling |
| --- | --- | --- |
| Transient | Timeout, broker unavailable | Retry with backoff/jitter |
| Throttling | Quota/bandwidth exceeded | Rate limit, adapt batch size |
| Unknown outcome | Lost ACK | Retry with same `eventId`; tolerate duplicates |
| Poison payload | Serialization/schema error | Quarantine/DLQ + alert |
| Authorization/config | Producer missing ACL | Fix configuration; do not hammer retries |
| Data integrity | Same `eventId`, different `payloadHash` | Block + investigate |
| Ordering gap | `E19` before `E18` | Buffer/replay or pause aggregate |

### 22.2. Exponential backoff with jitter

Example algorithm:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt)
nextAttempt = now + randomizedDelayWithin(delay)
~~~

If thousands of events fail together at 10:00, jitter prevents all of them from retrying simultaneously at 1s, 2s, and 4s and knocking over a recovering broker.

### 22.3. Why never retry infinitely at tight intervals?

An unserializable outbox event could retry a million times without ever succeeding, spamming logs and starving workers. Use quarantine/DLQ, alerts, and repair/replay workflows.

### 22.4. Yet DLQ does not mean "done"

If `OrderConfirmed` lands in a DLQ, downstream still has not reserved inventory. Never mark an Order workflow complete simply because the relay stopped retrying that event.

Use an explicit state:

~~~text
QUARANTINED
  reason = SCHEMA_INVALID
  owner = responsible team
  replay policy = after repair
~~~

### 22.5. Poison events and strict ordering

If `E18` cannot publish while `E19` for the same Order is ready, a system protecting per-aggregate order must **hold `E19`** or define an explicit skip/backfill policy. Publishing `E19` anyway forces consumers to handle gaps and out-of-order arrivals.

This is a **liveness vs. ordering** trade-off; no single choice fits every domain.

### 22.6. Consumer backpressure

Fast broker ACKs do not prove downstream is keeping up. Growing consumer lag may require:

- Scaling consumer workers/partitions.
- Throttling producers when downstream capacity is fixed.
- Batching where event semantics allow.
- Isolating hot aggregates/partitions.
- Monitoring DLQs and end-to-end completion.

If broker backlogs exceed retention, replayability is lost even though the outbox relay marked events `PUBLISHED`.

## 23. Retention and Safe Outbox Pruning

Outbox records accumulate continuously. At 2,000 events/s and 2 KiB per event:

\[
\text{Raw write volume per day}
=2000\times 2048\times 86400
\approx 353{,}9\ \text{GB/day}
\]

This is approximate **raw payload size**, excluding indexes, replicas, compression, metadata, and storage class overhead. Production requires real capacity planning.

### 23.1. Never hold `PENDING` indefinitely without alerts

If the relay stalls for a day, the outbox builds a huge backlog. Ensure:

- Alerts on **oldest `PENDING` age**.
- Bounded relay autoscaling.
- Allocated read/write capacity.
- Backfill procedures.
- Dead-letter triage.
- Ways to check which events were published yet never marked.

### 23.2. Prune only after publication and audit policy

A cleanup worker might run:

~~~text
DELETE FROM outbox
WHERE state = PUBLISHED
  AND publishedAt < retentionCutoff
~~~

Always respect replay/audit requirements, broker/stream retention, and business obligations. If domain events must replay months later, the live outbox DB may not be the sole store—archive to suitable durable storage.

### 23.3. TTL does not replace cleanup logic

Time-based TTL expiry must never decide whether an event was published. A `PENDING` event hitting TTL before the broker receives it causes **silent event loss**.

If TTL applies only to `PUBLISHED` records with asynchronous engine deletion, understand its timing and index effects; reconciliation remains necessary.

### 23.4. Large event payloads

A 50 MB event can exceed outbox item/transaction or broker message limits. Consider the **claim-check pattern**:

~~~text
Outbox event:
  eventId
  payloadRef = durable object store URI
  payloadHash
  schemaVersion
~~~

Note that if the payload sits in an **object store separate from the database**, writing the object and outbox record **is no longer atomic**. Persist the immutable content-addressed object first, handle orphan cleanup, and design recovery/reconciliation—never call both systems one DB transaction.

### 23.5. Immutable events and GDPR/deletion

Do not confuse event immutability with keeping personal data forever. Events can carry opaque keys/IDs, tokenized references, or policy-aligned retention while preserving minimal required audit trails.

## 24. Backfill and Reconciliation When Events Were Already Lost

Transactional outbox **prevents new gaps** when implemented properly. Yet a system that previously ran dual writes may already have `CONFIRMED` Orders with no events.

### 24.1. Distinguish "unpublished event" from "nonexistent event"

~~~text
Case A:
  Order CONFIRMED, Outbox E18=PENDING.
  -> Relay/retry can publish it.

Case B:
  Order CONFIRMED, no Outbox E18 at all.
  -> Waiting for relay PENDING scans will never work.
  -> Requires repairing/backfilling business state or event history.
~~~

### 24.2. Backfill from the authoritative source

A plan:

1. Identify affected time windows and scopes.
2. Read versioned authoritative Orders.
3. Cross-check outbox, broker, and event audit records.
4. Generate **repair events or reconstructed events** under explicit policy—never pretend they hold identical semantics to historical events that were never recorded.
5. Attach `reconciliationRunId`, provenance, and reason.
6. Publish/replay through the same idempotent pipeline.
7. Verify downstream state before and after.

### 24.3. Caution when backfilling data that evolved further

If `O900` is now `SHIPPED`, never blindly fabricate an `OrderConfirmed` with status `CONFIRMED` and apply it as the latest event. You may need event histories, snapshots stamped with current `sourceVersion`, or domain-specific compensation.

### 24.4. Dual-run migration to transactional outbox

When migrating from `UPDATE then PUBLISH` to an outbox:

- Define a cutover point and feature flag.
- Prevent two independent publishers from emitting two **different event IDs** for the same transition that downstream counts twice.
- Share the same event identity/`operationId` across the transition window where possible.
- Reconcile backlogs of old and new paths.
- Monitor duplicate rates and event gaps.
- Disable the old path only after verifying invariants.

### 24.5. Rebuilding consumers from event streams

If a downstream projection needs rebuilding, check retention and accessibility of event history. Pruned outboxes and time-limited brokers may lack full history. Design **snapshot + event replay** or authoritative backfill sources matching consistency needs.

## 25. Observability: Know Where an Event Is Stuck

Logging only "publish failed" without event ID, aggregate version, source commit state, and broker response makes it nearly impossible to tell whether a workflow dropped or duplicated.

| Metric | What to track |
| --- | --- |
| `outbox_events_created_total` | Event intents committed |
| `outbox_pending_count` | Unpublished backlog |
| `outbox_oldest_pending_age_seconds` | Age of oldest pending event |
| `outbox_claim_conflicts_total` | Relay workers contending on claims |
| `outbox_claim_expired_total` | Worker crashes/pauses/lease expirations |
| `outbox_publish_attempts_total` | Publish attempts |
| `outbox_publish_success_total` | ACKs meeting config contract |
| `outbox_unknown_publish_outcomes_total` | Timeouts / ambiguous ACKs |
| `outbox_retry_scheduled_total` | Retries scheduled |
| `outbox_quarantined_total` | Events needing manual intervention |
| `outbox_stream_checkpoint_lag` | How far CDC consumer lags |
| `consumer_duplicate_events_total` | Redelivered events |
| `consumer_inbox_conflicts_total` | Consumer workers contending on same event |
| `aggregate_sequence_gaps_total` | Missing versions in sequences |
| `reconciliation_backlog_total` | Pending reconciliation work |
| `business_invariant_violations_total` | Double charges, oversells, double holds |

### 25.1. Separate three latency stages

~~~text
Commit-to-publish:
  outbox transaction commit -> broker ACK

Publish-to-consume:
  broker ACK -> consumer business commit

End-to-end workflow:
  original command accepted -> downstream state settled
~~~

Fast broker publishing does not prove Inventory reserved stock. Measure downstream workflow completion.

### 25.2. Correlation and causation

A trace can record:

~~~json
{
  "eventId": "evt-O900-18-confirmed",
  "aggregateId": "tenant-a/O900",
  "aggregateVersion": 18,
  "logicalOperationId": "confirm-O900-req-15",
  "correlationId": "checkout-512",
  "causationId": "cmd-confirm-O900",
  "relayAttempt": 3,
  "brokerPublishOutcome": "UNKNOWN",
  "consumerId": "inventory-reserver",
  "consumerOutcome": "ALREADY_PROCESSED"
}
~~~

Avoid high-cardinality raw `eventId`/`aggregateId` labels on metrics when values number in the millions; keep details in access-controlled traces and logs.

### 25.3. Alert on invariants

If the relay returns HTTP 200 on `/health` while the pending backlog grows hourly, the workflow is still broken. Alert on:

- Events `PENDING` longer than SLO.
- Zero broker ACKs while backlog is positive.
- Stream checkpoint lag nearing retention limits.
- Quarantined events lacking an owner.
- Event gaps and duplicate business effects.
- End-to-end workflows missing deadlines.

## 26. Capacity Planning and Hot Partitions

Suppose 4,000 events/s, average payload 1.5 KiB:

\[
\text{Raw bytes/s}=4000\times1536=6{,}144{,}000
\]

Per day:

\[
6{,}144{,}000\times86400\approx530{,}8\text{ GB}
\]

This is approximate raw payload, excluding indexes, replication, compression, transaction logs, and broker copies. A single hot outbox partition can throttle even when the database has huge total storage capacity.

### 26.1. Sharding polling workloads

~~~text
bucket = stableHash(aggregateId) % 64

partition = (tenantId, bucket, day)
~~~

Relays can distribute buckets across workers, yet **per-aggregate ordering** must still hold when the domain requires it. Large tenants can spread across more buckets while protecting fairness for smaller tenants.

### 26.2. Never full-scan the table every second

With millions of published records, full scans burn read units, spike p95, and inflate costs. Design indexes and access patterns specifically for due `PENDING` records; query semantics vary across NoSQL engines.

### 26.3. Oversized events

Large payloads can exceed transaction, item, or broker limits. Claim-check patterns with object-store references help, yet creating an object in another store **is not part of the database transaction**. Ensure durable immutable objects, hashes, orphan cleanup, and recovery so events never point to missing payloads.

### 26.4. Prevent hot tenants from starving others

Use per-tenant rate limits, bucket routing, and dedicated worker pools. If prioritizing events by weight, verify how it affects strict per-aggregate ordering.

## 27. Fault-Injection Lab for Order v17 → v18

Run labs only in isolated test environments; never kill or partition production.

~~~yaml
experiment: transactional-outbox-row395
aggregate:
  id: tenant-a/O900
  status: CREATED
  version: 17
command:
  logicalOperationId: confirm-O900-req-15
  expectedVersion: 17
  newStatus: CONFIRMED
outbox:
  eventId: evt-O900-18-confirmed
  eventType: OrderConfirmed
  aggregateVersion: 18
assertions:
  - "committed Order CONFIRMED implies committed outbox E18"
  - "aborted transition creates no success outbox event"
  - "duplicate delivery applies at most one inventory reservation"
  - "pending event survives relay restart"
~~~

### 27.1. Case A — API crash before commit

1. Open transaction.
2. Update Order and insert Outbox `E18`.
3. Crash before commit.
4. Restart and read under suitable consistency.
5. Per transaction contract, Order must never appear `CONFIRMED` **from this transaction** without `E18`.

### 27.2. Case B — API crash after commit, before ACK

1. Transaction commits successfully.
2. Response drops before reaching client.
3. Retry with the same `logicalOperationId`.
4. Look up outcome from source; **never increment Order version again** or emit a second event under a new ID.

### 27.3. Case C — Relay crash before publish

1. Outbox `E18=PENDING`.
2. Relay A claims `E18`, then crashes before broker send.
3. Claim expires or recovery returns `E18` to eligible.
4. Another worker publishes `E18`.

### 27.4. Case D — Lost broker ACK

1. Relay publishes `E18`.
2. Broker receives and commits message.
3. Drop ACK returning to relay.
4. Relay times out and resends **the exact same `E18` `eventId`**.
5. Broker may receive two attempts, yet Inventory reserves only once.

### 27.5. Case E — Relay crash after ACK, before marking `PUBLISHED`

1. Broker ACKs `E18`.
2. Relay crashes before updating outbox status.
3. `E18` is picked up again after restart.
4. Relay publishes a duplicate.
5. Consumer inbox / idempotent business key protects the effect.

### 27.6. Case F — Consumer crash after DB commit, before broker ACK

1. Inventory receives `E18`.
2. Transaction commits reservation + inbox `E18`.
3. Consumer crashes before ACK.
4. Broker redelivers `E18`.
5. Consumer checks inbox and returns prior result without reserving again.

### 27.7. Case G — Two relay workers race for an event

1. Two workers read the same `PENDING` event.
2. Conditional claim lets only one worker win per generation.
3. Pause worker A past lease expiry; B takes over.
4. A resumes; duplicate publish **can still happen**.
5. Outbox claim-generation guard and consumer idempotency handle both cleanly.

### 27.8. Case H — Out-of-order `E19` before `E18`

1. Commit `E18=Confirmed` and `E19=Cancelled` for the same Order.
2. Deliberately publish/consume `E19` before `E18`.
3. For full-state projections, version guards block regression.
4. For delta operations, buffer/replay instead of dropping `E18`.

### 27.9. Case I — Expired CDC resume token

1. Persist checkpoint prior to `E18`.
2. Stop connector longer than stream retention in the lab.
3. Restart and verify gap detection fires.
4. Backfill/reconcile from durable source rather than silently skipping to latest.

### 27.10. Case J — Outbox in a different atomic partition

1. Place business item and outbox item in two different logical partitions.
2. Test an engine supporting transactional batches only within one partition.
3. Never claim the pair of writes is atomic if the API does not support it.
4. Fix via a properly scoped transaction or co-locating in the same atomic unit.

## 28. Post-Injection Assertions

**Atomic source:**

~~~text
Order CONFIRMED at version 18
  => a committed E18 outbox intent exists.

Aborted Order transition
  => no success event E18 from that transition.
~~~

**At-most-once business effect per logical event:**

~~~text
Repeated E18 delivery
  => at most one successful reservation for O900.
~~~

**Ordering:**

~~~text
Projection must not regress from version 19 to version 18.
Delta events must not be silently skipped.
~~~

**Conditional liveness:**

~~~text
If source, relay and broker eventually recover,
and event is retained, pending events eventually progress.
~~~

The last guarantee holds **conditional on recovery and availability assumptions**—not "events arrive even if the broker stays offline forever."

### 28.1. Do not inspect only final state

Two reservations might have been created and one later deleted. A final state showing "only one reservation" does not prove double-reservation never happened. Collect ACK histories, side-effect IDs, and transition logs.

### 28.2. Clock skew

Timestamps from two services can skew. Use aggregate versions, DB transaction/commit positions, broker partition offsets, `logicalOperationId`, and causal traces to establish order—never rely solely on wall-clock sorting.

## 29. Failure Diagnostic Matrix

| Symptom | Likely cause | Questions to ask |
| --- | --- | --- |
| Order is `CONFIRMED` with no outbox event | Writes lacked shared atomic scope or migration bug | Transaction API, partition key, commit history |
| Outbox `PENDING` keeps growing | Relay stopped, broker failing, slow queries/indexes | Oldest pending age, relay worker health |
| Broker sees same `eventId` repeatedly | Lost ACKs, relay crashes, lease expirations | Publisher retries and consumer dedup |
| Inventory reserves twice | Consumer lacks inbox or unique business key | Transaction boundary at consumer |
| `E19` processed before `E18` | Parallel relays, broker partition/order issues | Aggregate sequencing, delta vs. snapshot |
| Events vanish after connector restart | Checkpoint before publish, stream gap | Resume token, retention, backfill |
| Outbox table grows huge | Missing retention/cleanup | `PUBLISHED` age and audit policy |
| Single tenant lags | Hot partition, backlog, unfair scheduling | Partition key, per-tenant QPS |
| Client times out yet outbox exists | Unknown transaction outcome | Idempotency, operation lookup |
| Event keeps failing serialization | Schema mismatch / poison payload | Event `schemaVersion`, `payloadHash` |
| Consumer ACKs fast yet workflow stalls | Downstream effect did not run | End-to-end correlation/status |
| Transaction conflicts spike | Contention on same Order/outbox | Access patterns, CAS retries |
| Analytics state flips backward | Out-of-order snapshots/deltas | `aggregateVersion`, consumer ordering |
| Duplicate `eventId` with differing payloads | Buggy ID generator or mutable payload | Integrity conflict, immutable events |
| `PUBLISHED` yet missing from broker history | Wrong ACK/retention assumptions or manual intervention | Producer config, broker retention/replay |

### 29.1. Investigation sequence

1. Which transition and version did source Order commit?
2. Did the event record exist in the same atomic commit?
3. Did `eventId` and `payloadHash` remain identical across retries?
4. How many publish attempts did the relay make?
5. What broker ACK level and retention/compaction settings apply?
6. Did CDC checkpoints advance past unpublished events?
7. How many times did consumers receive the event, and under which consumer ID?
8. Do inbox markers and business mutations share one transaction?
9. Is per-aggregate/partition ordering preserved?
10. Were there topology, replay, schema, retention, or region-owner changes?

## 30. Common Design Mistakes

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| `UPDATE` DB then publish and call it "outbox" | Crash between steps drops event | Commit state + intent in one atomic unit |
| Broker publish inside DB transaction callback | Broker does not roll back with DB | Persist only outbox inside transaction |
| Two collections in same DB assumed "automatically atomic" | Same DB differs from same transaction | Use properly scoped transaction API |
| Logged batch assumed "equivalent to ACID" | Batch semantics have narrow guarantees | Read engine/version docs, pick right primitive |
| `TransactionalBatch` across partitions | Exceeds supported scope | Co-locate or choose another API |
| Assuming CDC equals exactly-once broker delivery | Checkpoints/ACKs have crash windows | Event IDs and idempotent consumers |
| Relay marks `PUBLISHED` before ACK | Crash can drop publish | Mark/checkpoint after contract ACK |
| Relay deletes right after send without waiting for ACK | Can lose events | Persist until delivery confirmation |
| Consumer checks inbox then mutates separately | Crashes/races double-apply | Atomic inbox + business effect |
| Deduplicating by `eventId` without unique business key | Two events with different IDs duplicate effects | Unique reservation/order key |
| Generating new `eventId` on every retry | Consumers cannot recognize duplicates | Stable logical event identity |
| Storing only one boolean `published` | Lacks retry/unknown/audit metadata | State, attempt count, ACK metadata |
| Assuming claim lease guarantees single publish | Stale workers can still publish | At-least-once, claim guards, consumer dedup |
| Funneling all events into one hot partition | Throughput/throttling bottleneck | Proper bucketing/partitioning |
| Ordering by `createdAt` | Clock skew, ties | Aggregate version/sequence |
| Skipping `E18` after seeing `E19` delta | Lost effect | Buffer/replay sequence |
| Assuming DLQ means business flow succeeded | Event never processed | Quarantine + recovery owner |
| TTL purging `PENDING` after 7 days | Event loss during broker outages | Prune only under post-publish policy |
| Treating broker offset as global business version | Offsets are per-partition | Independent aggregate versions |
| Unversioned outbox schemas | Replays break newer consumers | Event `schemaVersion` and compatibility |
| Mutating payload after commit | Same ID carries shifting meanings | Immutable payloads/hashes |
| Monitoring only worker health | Misses stuck workflows | Oldest `PENDING`, lag, invariant metrics |
| Expecting outbox to solve distributed saga transactions | Only gives local atomicity | Workflow state, compensation, reconciliation |
| Treating successful event publish as downstream success | Consumer has not acted yet | Downstream acknowledgments/events |
| Testing only the happy path | Misses duplicate/loss windows | Fault injection at commit/ACK/checkpoint |

## 31. Practical Exercises

### Exercise 1 — Finding dual-write gaps

Code:

~~~text
updateOrderStatus("O900", "CONFIRMED")
publish("OrderConfirmed", "O900")
~~~

1. List every crash window.
2. Does swapping the two lines fix the problem?
3. Why is a `try/catch` insufficient?
4. When must an outbox record be written?

### Exercise 2 — Atomicity scope

Engine A provides atomic **single-document** writes, with no multi-document transactions.

1. Can you write an Order document and an outbox document independently and still call it a transactional outbox?
2. How do you design pending events **embedded inside Order**?
3. What must you handle if `pendingEvents` grows indefinitely?
4. How should the relay remove published events without accidentally deleting newly added ones?

### Exercise 3 — MongoDB transactions

Order lives in `§orders§`, event in `§outbox§`.

1. Which writes must share the same session transaction?
2. If the conditional update matches 0 documents, should the event still be created?
3. If the commit ACK is lost, how does the application handle it?
4. If collections are sharded across two shards, what must you check in the docs?

### Exercise 4 — DynamoDB `TransactWriteItems`

A transaction contains:

~~~text
Update Order item: condition version=17
Put Outbox item: condition eventId not exists
~~~

1. What is the benefit of the transaction?
2. If one condition fails, how must the outcome be interpreted?
3. If migrating to global multi-region writes, is cross-region atomicity preserved automatically?
4. If clients can retry a day later, why is durable application idempotency required?

### Exercise 5 — Cosmos DB logical partitions

Order item has `§tenantOrderKey=tenant-a/O900§`, Outbox item has `§tenantOrderKey=tenant-a/O901§`.

1. Are the two items in the same logical partition?
2. Can you use a single `TransactionalBatch` as in the lesson?
3. How must the partition key or transaction design change?
4. What is the trade-off between co-locating and hot partitions?

### Exercise 6 — Cassandra batch semantics

A team uses:

~~~sql
BEGIN BATCH
  UPDATE orders ...;
  INSERT INTO outbox ...;
APPLY BATCH;
~~~

1. Why can you not immediately call this a multi-partition ACID transaction?
2. Which exact guarantees of logged vs. unlogged batches must you verify?
3. If one update uses a conditional LWT, what is the condition's scope?
4. Without a shared atomic boundary, what alternative architectural approaches exist?

### Exercise 7 — Redis as an outbox

A team runs Redis `§SET order§` followed by `§PUBLISH event§`.

1. Is this a transactional outbox? Why or why not?
2. If the process crashes between the two commands, what happens?
3. If using `MULTI`/`EXEC` or a script, what must still be verified about durability and failover?
4. What does broker publishing outside Redis still require?

### Exercise 8 — Relay crash after ACK

~~~text
T1: Relay publishes E18.
T2: Broker ACK succeeds.
T3: Relay crashes.
T4: Relay restarts with E18 still PENDING.
~~~

1. How many broker deliveries can occur?
2. Is this a bug in the outbox architecture?
3. What does the consumer need to avoid reserving twice?
4. What happens if the event payload mutated between the two attempts?

### Exercise 9 — Expired claim lease

Relay A claims `E18` and pauses. Relay B claims after lease expiry and publishes successfully. A resumes and publishes.

1. What did the CAS claim prevent?
2. Why did a duplicate still happen?
3. How does `claimGeneration` protect metadata updates?
4. What different problem does destination-side idempotency solve?

### Exercise 10 — Non-atomic inbox

Consumer executes:

~~~text
1. decrement inventory
2. insert inbox E18 as processed
~~~

1. What bug arises on a crash between the two steps?
2. Does reversing the order fix it?
3. How do you place business mutation and inbox inside one atomic boundary?
4. If the store lacks multi-record transactions, what must be remodeled?

### Exercise 11 — Business IDs vs. event IDs

`OrderConfirmed E18` and `OrderPaid E19` both trigger reservation for the same Order due to a routing bug.

1. Does deduplicating by `eventId` prevent double reservation?
2. Which fields should a unique business key contain?
3. When two side effects carry distinct meanings, how must the state machine handle them?

### Exercise 12 — Out-of-order events

~~~text
E18: OrderConfirmed (version 18)
E19: OrderCancelled (version 19)
~~~

1. Consumer receives `E19` before `E18`; what should a full-state projection do?
2. If `E18`/`E19` are counter deltas, is a version guard enough?
3. How do you preserve per-aggregate ordering from relay through broker?
4. Is a global total order across all Orders necessary?

### Exercise 13 — CDC checkpoints

A connector reads `E18` and persists its checkpoint before publishing, then crashes.

1. How can the event be lost?
2. If publishing happens before checkpointing, what different issue arises?
3. Can source outbox records be used to backfill?
4. If the stream position fell past retention, what must be done?

### Exercise 14 — Event schema evolution

Event v1 carries numeric `§total§`. Event v2 carries `§currency§` and `§totalMinorUnits§`.

1. How does a consumer support both v1 and v2?
2. What is needed to backfill older events?
3. Why must event IDs remain stable during relay upgrades?
4. Should raw Orders containing all PII fields be published directly?

### Exercise 15 — Poison events

An event has an undeserializable payload. The relay retries 10,000 times per second.

1. What are the load and liveness impacts?
2. When should quarantine/DLQ be used?
3. If strict ordering is required, may `E19` skip ahead of the failing `E18`?
4. Who owns fixing and replaying it?

### Exercise 16 — Retention and backfills

Outbox retains `§PUBLISHED§` for 7 days; the broker retains events for 2 days; a consumer was offline for 15 days.

1. Can the consumer replay from the broker?
2. Can it replay from the outbox?
3. What is the authoritative source for rebuilding?
4. How must retention, archival, and snapshot strategies change?

### Exercise 17 — Capacity planning

A system produces 3,000 events/s, 2 KiB payload, replication factor 3.

1. Calculate raw payload per second and per day.
2. Why is actual total storage larger than raw × RF?
3. What issues can an `§OUTBOX#ALL§` partition cause?
4. What access pattern should polling scans and indexes target?

### Exercise 18 — End-to-end checkout saga

Workflow:

~~~text
OrderConfirmed
  -> InventoryReserved
  -> PaymentCaptured
  -> ShipmentRequested
~~~

1. Where does each service need its own transactional outbox?
2. Where do consumers need inboxes or unique business keys?
3. If `InventoryFailed` occurs, what compensation applies?
4. If the Payment API times out, what outcome must the saga record?
5. Can you claim a single atomic transaction spans the whole workflow?

### Exercise 19 — Product release design review

Pick a NoSQL engine you use and complete:

~~~text
Engine / SDK versions:
Deployment topology:
Atomic transaction API:
Supported data scope:
Read / write concern or consistency:
Unknown commit outcome behavior:
CDC / stream / resume semantics:
Retention and TTL policy:
Cross-region constraints:
Broker ACK semantics:
Recovery after relay failure:
Official documentation sections:
~~~

Never cite benchmarks or old blog posts as proof for critical correctness guarantees.

### Exercise 20 — Fault-injection test plan

Design a test with two API instances, three relay workers, one broker, and two Inventory consumers.

- 1,000 logical `OrderConfirm` operations.
- 200 API attempts timing out after database commit.
- 100 broker ACKs dropped.
- 20 relay crashes after ACK, before marking.
- 30 consumer crashes after DB commit, before ACK.
- Events for the same Order with two consecutive transitions.

Define assertions covering:

1. Every committed Order transition has an outbox intent.
2. Count of distinct domain event IDs matching business transitions.
3. At-most-once inventory reservation effect per Order.
4. No backward state flips in projections.
5. Zero lost events from checkpoints or retention.
6. Backlog recovery once the system stabilizes.
7. Alerts for stale `PENDING` items and unknown outcomes.

## 32. Hints for Selected Exercises

### 32.1. Exercise 8 — Relay crash after ACK

The relay may publish **twice or more** across retries for the same event. This is expected under at-least-once when broker ACK and outbox status lack a shared atomic commit. Keep the **same `eventId`**, deduplicate at consumers, and guard with business keys at destinations where needed.

### 32.2. Exercise 10 — Reordering does not create atomicity

Writing the inbox first and decrementing inventory second lets a crash mark an event processed even though the effect **never happened**. Decrementing before writing the inbox causes double decrements on crash replays. Both must share a transaction/atomic boundary or a recovery workflow anchored to a source of truth.

### 32.3. Exercise 12 — Full-state vs. deltas

A full-state v19 can jump a projection straight to the latest state and safely ignore snapshot v18 afterward. Yet a delta v18 is needed for additions/subtractions, requiring strict sequencing and gap handling.

### 32.4. Exercise 17 — Raw volume calculation

\[
3000\times2048=6{,}144{,}000\text{ bytes/s}
\]

\[
6{,}144{,}000\times86400\approx530{,}8\text{ GB/day raw}
\]

At RF=3, raw payload alone is roughly tripled even before accounting for metadata, indexes, WAL/logs, retries, and storage overhead. Never treat raw byte counts as real provisioned capacity without sizing configuration.

## 33. Transactional Outbox Implementation Checklist

### Data source and commit

1. Do the business aggregate and outbox intent genuinely share **the same atomic commit boundary**?
2. Does the transaction API cover all involved collections/tables/partitions/shards?
3. Do conditional mutations prevent business conflicts?
4. Are outbox events created **only after the transition is actually accepted**?
5. Are event IDs stable across API retries and transaction callback retries?
6. Do unknown commit outcomes have an idempotency/source-state lookup path?
7. Do write ACKs/durability meet SLOs across failovers?
8. Do payloads/schemas fit within transaction limits?

### Relay and broker

9. Does the relay use polling or CDC with clear checkpoints/claims?
10. Do `PENDING` queries have suitable indexes and partition designs?
11. Are broker ACK semantics defined and configured properly?
12. Does marking `PUBLISHED`/checkpointing happen **after** the appropriate publish ACK?
13. Does the relay retry with the exact same event ID and immutable payload?
14. Are bounded retries, backoff, jitter, DLQ/quarantine, and remediation owners in place?
15. Do multi-relay claims use CAS/lease generations and recovery?
16. Is per-aggregate strict ordering preserved where the business requires it?
17. Do CDC retention, resume, and backfill survive prolonged outages?

### Consumers and business logic

18. Are inbox/processed-event markers scoped by consumer ID?
19. Do inbox markers and business effects commit atomically where needed?
20. Do unique business keys stop two different event IDs from duplicating side effects?
21. Do external providers have idempotency, outcome lookups, and reconciliation?
22. Do consumers distinguish full-state vs. delta events?
23. Are policies defined for gaps, duplicates, and replays?
24. Are downstream outcomes fed back via dedicated events/workflows when needed?

### Operations and evolution

25. Are event schemas versioned with compatibility policies?
26. Do retention and TTLs avoid deleting unpublished `PENDING` events?
27. Do metrics cover oldest pending, CDC lag, duplicate deliveries, DLQs, and consumer backlogs?
28. Are faults injected at DB commit, broker ACK, and consumer commit?
29. Is there a reconciliation path for committed Orders whose historical events were never created?
30. Are tenant isolation, PII, encryption, and broker/outbox access controls enforced?
31. Whenever topology, Region, or versions change, is the atomicity contract re-reviewed?

## Summary

**Transactional outbox** is an integration pattern that prevents "committing state yet failing to emit the event" by **persisting the state change and event intent inside one atomic commit**. In NoSQL, the prerequisite is understanding **your engine's exact atomicity boundary**: one document, one logical partition, multi-document/item transactions, or direct CDC from commit logs with their respective trade-offs.

Key takeaways:

- **DB → broker dual writes are not atomic.** Swapping the order of the two writes does not eliminate crash windows.
- **Transactions hold only within supported scopes.** Never assume two records in one database or one batch always commit atomically.
- **MongoDB multi-document transactions, DynamoDB `TransactWriteItems`, and Cosmos DB `TransactionalBatch`** have distinct scopes and settings; read docs for your exact version and topology.
- **Embedded outboxes** leverage single-document atomic updates, yet require managing document size, concurrency, and pruning.
- **CDC/change streams** emit events from committed changes, yet still need checkpoints, retention, resume, idempotency, and domain-event modeling.
- **Relays normally carry at-least-once semantics.** Publishing successfully and crashing before marking/checkpointing triggers duplicate attempts.
- **Consumer inboxes/idempotency** must guard downstream side effects, ideally via atomic dedup + mutation where the engine supports it.
- **Ordering is scoped**: aggregate versions, broker partitions, and relay sequencing must align, especially for delta events.
- **Retries must never mutate event identity**, and post-commit timeouts can produce unknown outcomes.
- **DLQs, retention, and backfills** are integral to reliability; never let TTLs delete `PENDING` records.
- **A local outbox does not create a distributed transaction across a multi-service saga.** Each service still needs its own authority, workflow state, and reconciliation.
- **Verify using fault-injection histories and business invariants**, not merely counts of emitted events or node health checks.

When designing an outbox for a specific NoSQL store, the decisive question is not "does this database have an outbox?" but rather: **"Where can the business mutation and event intent be stored to commit atomically together, how can the relay republish safely, and can consumers absorb duplicates without duplicating business outcomes?"**
