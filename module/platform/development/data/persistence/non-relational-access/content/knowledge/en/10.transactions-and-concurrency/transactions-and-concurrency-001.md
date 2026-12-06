# Atomicity Boundaries at Command, Record, Partition, or Multi-Record Levels

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — Java applications accessing NoSQL document, key-value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j; designing read/write operations and evaluating indexes, consistency, transactions, scaling, and error handling.  
> **Chapter:** Transactions and Concurrency. The focus of this lesson is identifying **the scope within which operations can succeed or fail together**, rather than assuming every NoSQL write is a transaction with identical guarantees.

An ordering API wants to perform three actions: deduct one unit of inventory, create an order, and send a notification. If one of the three fails, what state is allowed to exist? The answer depends on the storage engine's atomicity boundary and how the Java application coordinates the steps. "The database has transactions" is still not enough: you must know whether that transaction covers **one key, one document, one partition, multiple documents in the same database, or multiple services**.

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Express business invariants and the **set of operations that must commit together** before choosing a data mechanism.
2. Distinguish atomicity from isolation, consistency, durability, replica visibility, and safe retryability.
3. Determine the actual atomicity scope of MongoDB, Redis, Cassandra, and Neo4j, including multi-key, multi-partition, and multi-database limits.
4. Use appropriate Java APIs: conditional updates, multi-document transactions, Lua/`WATCH`, lightweight transactions, and graph transactions.
5. Design fallbacks using state machines, outbox, sagas, and idempotency when work spans multiple stores or services.
6. Verify concurrent contention, mid-step crashes, post-commit timeouts, failovers, and topology changes using tests with clear criteria.

## 2. What Is an Atomicity Boundary?

**Atomicity** means that the effects committed as a unit must be applied together, or no effects are committed at all, **within the scope guaranteed by that mechanism**. It does not promise that every observer on a replica sees the result at the same moment; that depends on isolation, consistency, and replication.

Consider three business variants:

| Requirement | Changes that must go together | Possible boundary |
| --- | --- | --- |
| Reserve an in-stock product | Check `available >= qty` then decrement `available` | A conditional update on a single record/key/partition |
| Confirm an order within the same MongoDB deployment | Decrement stock on the SKU document and create the order document | Multi-document transaction if the topology supports it |
| Create MongoDB order, delete Redis cache, emit event, call payment service | Multiple independent stores and services | No implicit transaction spanning everything; requires a stateful workflow, outbox, idempotency, and compensation |

For example, if a store has exactly one shirt left, and two concurrent requests both read `available = 1` and then both send `available = 0` from Java, both may receive success even though only one item existed. You must put **the check and the update inside the same unit protected by the store**, or use a version/compare-and-set condition.

### 2.1. Four Common Levels

```mermaid
flowchart TB
    A["Command: a single server operation"] --> B["Record/key: a single logical object"]
    B --> C["Partition: multiple cells/rows sharing a partition key"]
    C --> D["Multiple records: multiple objects in one transaction"]
    D --> E["Multiple stores/services: distributed workflow"]
```

These are **scopes to distinguish**, not a guarantee ladder that always increases identically across all products. A multi-key Redis command can apply uniformly within one instance, whereas a conditional Cassandra statement only guarantees contention control within the supported partition scope. You cannot infer "multi-record transaction" from "a single statement" without examining the engine's semantics.

### 2.2. Specifying the Scope Alongside the Failure Model

A sufficiently tight specification should answer:

- **Which objects?** One document by `_id`, one Redis key, one Cassandra partition key, nodes/edges of one Neo4j database, or multiple systems?
- **Which invariants?** For example, `available >= 0`, `totalDebit = totalCredit`, or each `orderId` exists at most once.
- **What condition proves commit?** Matched count, `[applied]`, script result, or transaction commit?
- **How are concurrent conflicts handled?** CAS, version, locks, isolation, or retrying from fresh state.
- **Which failures must be tolerated?** Process crash, node failure, replica loss, TCP timeout, network partition, or zone loss?
- **When do external side effects occur?** Do not send notifications or charge money via another system inside a callback that may be retried.

## 3. Atomicity Is Not Isolation, Durability, or Replication Consistency

The four letters of ACID describe four distinct properties:

| Property | Question to answer | Common confusion |
| --- | --- | --- |
| **Atomicity** | Which writes commit or abort together? | A batch of commands is not necessarily rollbackable |
| **Consistency (invariants)** | Does the committed state preserve business constraints? | The store does not automatically know rules like `available >= 0` unless the app encodes them |
| **Isolation** | What do concurrent transactions see, and what anomalies can occur? | Transactions with snapshots do not imply serializability in every scenario |
| **Durability** | Do acknowledged writes survive the defined failures? | Atomic in RAM does not automatically mean durable after failover |

**Replication consistency** is yet another topic: a client reading a replica can see stale data after a primary commit, depending on read concern, consistency level, routing, and topology configuration. An atomic transaction in one database does not inherently create a consistent snapshot across **MongoDB + Redis + Cassandra + Neo4j**.

Three errors that are often conflated:

- **Partial write:** Only part of a group of changes is persisted; requires atomicity.
- **Lost update:** Two writers overwrite each other; requires conditional updates/appropriate isolation.
- **Unknown commit outcome:** The server committed, but the response was lost; requires idempotent requests or reconciliation queries, not just higher isolation.

### 3.1. When Is a Single Atomic Operation Enough?

If the invariant is expressed entirely within **one aggregate** and the engine supports a conditional update for that aggregate, there is no need to open a large transaction:

```text
Initial: stock(sku=A, available=1, version=5)
Request 1: decrement 1 if available >= 1
Request 2: decrement 1 if available >= 1
Correct result: only one request succeeds, available=0
```

Overwriting with `SET available = 0` after reading is not enough. You must use commands like `$inc` + filter in MongoDB, Lua/conditional flows in Redis, LWT `IF` in Cassandra, or genuine concurrency control mechanisms in a graph transaction. This rule is proven through contention testing, not by reasoning from having only one HTTP request at a time in a dev environment.

## 4. Atomicity Boundary Matrix of the Four NoSQL Systems

| System | Single-command/record level | Multiple objects in same scope | Multiple records/partitions | Core limitation |
| --- | --- | --- | --- | --- |
| **MongoDB** | A write operation on **one document** is atomic, even when modifying multiple fields in the document | Updating the same document with filter/version | **Multi-document transaction** across multiple documents/collections in supported deployments, including sharded deployments under conditions | Separate writes to documents do not commit together automatically; transactions have overhead and limits |
| **Redis** | Each command executes atomically on a single Redis server; hash/key operations and Lua have the scope of the command/script used | `MULTI/EXEC` or Lua executes a group of commands without interleaving on the server | On standalone, can span multiple keys; Redis Cluster requires keys for multi-key operations to be **hash slot** compatible | `MULTI/EXEC` and Lua do not provide RDBMS-style transactional rollback if a command/script errors after writing |
| **Cassandra** | Mutations on a single row/partition have guarantees per CQL semantics | Changes within **a single partition** have supported atomicity/isolation scope; `IF` uses LWT (Paxos) for compare-and-set | Multi-partition logged batches support eventual replay/completion guarantees, **not** general multi-partition transactions with isolation/rollback | Do not infer serializable cross-partition transactions from `BATCH` or `QUORUM` |
| **Neo4j** | Changes to nodes/relationships/properties within one transaction | **ACID transaction** can include multiple nodes and relationships in **the same database** | Multiple entities within the same graph database transaction | No implicit atomic commit across Neo4j databases, external services, or other NoSQL stores |

This table serves as a design guide; exact details are governed by **server version, driver, topology, how commands are sent, and options**. The existence of transactions in product documentation does not mean every business rule is automatically protected against concurrent writes.

## 5. MongoDB: Single Document vs. Multi-Document

### 5.1. Single Document: Conditional Update Is the Smallest Useful Boundary

Given an `inventory` collection containing:

```json
{
  "_id": "sku-1",
  "available": 1,
  "reserved": 0,
  "version": 7
}
```

We need to increment `reserved` and decrement `available` together, but only on **one document**:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.bson.conversions.Bson;

MongoCollection<Document> inventory =
    database.getCollection("inventory");

Bson condition = Filters.and(
    Filters.eq("_id", sku),
    Filters.gte("available", quantity),
    Filters.eq("version", expectedVersion)
);

Bson change = Updates.combine(
    Updates.inc("available", -quantity),
    Updates.inc("reserved", quantity),
    Updates.inc("version", 1)
);

UpdateResult result = inventory.updateOne(condition, change);
if (result.getModifiedCount() != 1) {
    // Could be insufficient stock, version mismatch, or SKU does not exist.
    throw new IllegalStateException("Reservation not applied");
}
```

The store checks the condition and applies the group of changes on **the same document** as a single atomic operation. If two clients both use `expectedVersion=7`, only one update can match and change the version to 8. A multi-document transaction is not needed for an invariant contained within this document.

**Limitation:** If an order document also needs to be written in another collection, `updateOne` on inventory does **not** put `insertOne` on orders into the same transaction. A failure after decrementing stock but before creating the order must be handled.

### 5.2. Multi-Document: MongoDB Transactions

Suppose you must create an order and deduct stock as a single commit. With the MongoDB Java Sync Driver, the client must connect to a deployment that supports transactions, and the collections must be in the same deployment:

```java
import com.mongodb.TransactionOptions;
import com.mongodb.ReadConcern;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

TransactionOptions options = TransactionOptions.builder()
    .readConcern(ReadConcern.SNAPSHOT)
    .writeConcern(WriteConcern.MAJORITY)
    .build();

try (ClientSession session = mongoClient.startSession()) {
    session.withTransaction(() -> {
        UpdateResult r = inventory.updateOne(
            session,
            Filters.and(
                Filters.eq("_id", sku),
                Filters.gte("available", quantity)
            ),
            Updates.inc("available", -quantity)
        );
        if (r.getModifiedCount() != 1) {
            throw new IllegalStateException("Insufficient stock");
        }

        orders.insertOne(
            session,
            new Document("_id", orderId)
                .append("sku", sku)
                .append("quantity", quantity)
                .append("status", "CONFIRMED")
        );

        // If events need to be emitted, write to outbox within this transaction.
        return null;
    }, options);
}
```

Here, `inventory` and `orders` are pre-initialized `MongoCollection<Document>` instances; `UpdateResult`, `mongoClient`, `sku`, `quantity`, and `orderId` are valid variables from the surrounding context. A unique index or stable ID on `orderId` helps prevent duplicate orders when a request is resent; the callback may be re-executed by the driver for certain transient transaction errors.

**Do not call a payment gateway, send emails, or update Redis directly inside the transaction callback**: the callback can run again, or the MongoDB transaction can commit/abort independently of other services. If post-commit notification is needed, write an **outbox record** in the same transaction and have a worker emit it with an idempotent consumer.

Key points to remember:

- Multi-document transactions carry overhead and time/metadata/resource limits; overly large batches cause contention and latency.
- `readConcern.SNAPSHOT` provides consistent reads inside a transaction, but does not automatically guarantee all cross-document invariants when the application performs complex checks; you must account for anomalies and corresponding locking/concurrent write mechanisms.
- `writeConcern.MAJORITY` pertains to replica write acknowledgment; it is **distinct from** the atomicity requirement. Durability under multi-node/zone failures depends on topology and journaling policies.
- A commit may have succeeded even if the client receives a timeout. Always design `orderId`/`requestId` to check the outcome rather than re-running non-idempotent effects.

### 5.3. When Should Data Be Combined Into One Document?

If an aggregate frequently changes together, embedding components with reasonable size and lifecycle can simplify atomicity. However, do not embed unboundedly growing arrays just to avoid transactions: MongoDB documents have size limits, index/read pattern impacts, and contention on large documents. Aggregate boundaries must simultaneously fit **reads, writes, size, and data growth**.

## 6. Redis: Atomicity in Command Execution, Scripts, and MULTI/EXEC

### 6.1. A Single Command Modifying Multiple Hash Fields

```redis
HSET stock:{sku-1} available 1 reserved 0 version 7
HSET stock:{sku-1} available 0 reserved 1 version 8
```

Each `HSET` command runs as a single operation on the Redis server; fields within **the same command** cannot be interleaved by another Redis command. However, in the second example, the command does not check `available >= 1` or the version. If Java reads first and then sends a new `HSET`, two callers can still overwrite each other.

### 6.2. Lua: Checking and Updating in One Execution Unit

An illustrative script for reserving stock on **a single Hash key**, keeping integer bounds below what Lua numbers can represent exactly:

```java
import io.lettuce.core.ScriptOutputType;

String script = """
    local key = KEYS[1]
    local qtyText = ARGV[1]
    local availableText = redis.call('HGET', key, 'available')
    local reservedText = redis.call('HGET', key, 'reserved')
    if not qtyText:match('^[1-9][0-9]*$')
       or availableText == false or reservedText == false then
        return -2
    end
    if (availableText ~= '0' and
        not availableText:match('^[1-9][0-9]*$'))
       or (reservedText ~= '0' and
        not reservedText:match('^[1-9][0-9]*$')) then
        return -2
    end
    local qty = tonumber(qtyText)
    local available = tonumber(availableText)
    local reserved = tonumber(reservedText)
    local maxSafe = 9007199254740991
    if qty == nil or available == nil or reserved == nil
       or qty > maxSafe or available > maxSafe
       or reserved > maxSafe - qty then
        return -2
    end
    if available < qty then
        return 0
    end
    redis.call('HINCRBY', key, 'available', '-' .. qtyText)
    redis.call('HINCRBY', key, 'reserved', qtyText)
    return 1
    """;

Long applied = connection.sync().eval(
    script,
    ScriptOutputType.INTEGER,
    new String[] {"stock:{sku-1}"},
    String.valueOf(quantity)
);
if (applied == 0L) {
    throw new IllegalStateException("Not enough stock");
}
if (applied != 1L) {
    throw new IllegalArgumentException("Invalid stock state");
}
```

**Technical note:** The script requires `available` and `reserved` to be initialized and stored as canonical non-negative integer strings, and restricts the numeric domain to `2^53 - 1` for exact comparisons using Lua numbers; it passes the delta literally to `HINCRBY`. Large quantities or monetary invariants require a different numeric model and domain validation. The script must check **all conditions that could fail before the first write command**. Lua scripts execute atomically with respect to **interleaving**, but if an inner command fails after a few writes, Redis does not automatically roll back the writes that already ran.

### 6.3. MULTI/EXEC and WATCH

```redis
MULTI
HSET stock:{sku-1} available 0
HSET stock:{sku-1} reserved 1
EXEC
```

In standalone mode, queued commands execute sequentially when `EXEC` runs without other commands interleaving on the server. That is **not** equivalent to a transaction with full rollback if a command fails during execution. If you need "write only if the value has not changed," use `WATCH` with optimistic concurrency or a script as shown above. With `WATCH`, reading, computing, and calling `EXEC` must properly manage connection/transaction state in the client.

Redis Cluster does not have arbitrary cross-slot transactions; multi-key commands or scripts only work when keys satisfy the **same hash slot** condition. Hash tags such as `order:{42}:meta` and `order:{42}:items` place related keys in the same slot when needed, though concentrating many hot keys into one slot can unbalance load.

### 6.4. Atomicity in RAM Differs From Durability and Failover

A command or script can complete on the primary, yet a failure occurs before a replica receives the write, before AOF fsync, or before the response reaches the client. `WAIT` can wait for replicas to acknowledge receiving the write under specified criteria; it does **not** turn Redis into a consensus commit system or guarantee fsync/zero write loss across every failover. You must inspect AOF/RDB, replication, topology, and the failure contract if using Redis as a data source where loss is unacceptable.

## 7. Cassandra: Partitions, Batches, and Lightweight Transactions

### 7.1. Partitions Selected by the Primary Key

Consider an inventory table:

```sql
CREATE TABLE inventory_by_sku (
    sku text PRIMARY KEY,
    available bigint,
    version bigint
);
```

One `sku` identifies one partition of this table. CQL allows writing individual columns within a row; multiple mutations in the same partition have Cassandra-supported atomicity scope. However, reading `available` and computing the remainder in Java before writing can still suffer a **lost update** unless proper concurrency conditions are enforced.

### 7.2. LWT IF: Compare-and-Set Within a Partition

With Cassandra Java Driver 4, use a lightweight transaction when you need a condition on `version`. The pattern below assumes the application just read `oldAvailable` and `oldVersion`, checked `oldAvailable >= quantity`, and uses `Math.subtractExact` to guard against overflow:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

long newAvailable = Math.subtractExact(oldAvailable, quantity);
long newVersion = Math.addExact(oldVersion, 1);

PreparedStatement ps = session.prepare(
    "UPDATE inventory_by_sku " +
    "SET available = ?, version = ? " +
    "WHERE sku = ? IF version = ?"
);

BoundStatement stmt = ps.bind(
    newAvailable, newVersion, sku, oldVersion
).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
 .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row row = session.execute(stmt).one();
boolean applied = row != null && row.getBoolean("[applied]");

if (!applied) {
    // Re-read state; do not overwrite using the stale newAvailable.
    // Bounded retry if business rules permit.
}
```

`session` is an initialized `CqlSession`. Enforcing a version condition is meaningful only when **every update path for the same aggregate follows the version/LWT rule**; another writer using an unconditional update can break the invariant. `LOCAL_QUORUM` and `LOCAL_SERIAL` must be evaluated against the actual replication factor and datacenters. LWT carries consensus overhead, so latency and contention must be benchmarked.

**Beware of non-existent records:** If `version` is null or data was deleted, you must define a separate initialization branch (such as `INSERT ... IF NOT EXISTS`) and handle conflicts. Do not assume `UPDATE ... IF version = ?` will always create the record properly when it is absent.

### 7.3. Single-Partition BATCH vs. Multi-Partition BATCH

```sql
BEGIN BATCH
  UPDATE inventory_by_sku
  SET available = 10
  WHERE sku = 'sku-1';

  UPDATE inventory_by_sku
  SET available = 8
  WHERE sku = 'sku-2';
APPLY BATCH;
```

The two `sku` values are two partitions. Using a logged batch does not give readers **an atomically visible snapshot of both**; mid-completion, one mutation may be visible while the other is not. The batchlog guarantee aims to help mutations of a logged batch be replayed/eventually completed if a failure occurs under deployment conditions, and does **not** provide SQL ACID multi-partition transactional rollback and isolation.

Comparison:

| Option | Benefit | Must not be inferred |
| --- | --- | --- |
| **Single-partition mutations** | Atomic write scope for Cassandra-supported changes within a partition | Automatic transaction spanning other partitions |
| **Single-partition unlogged batch** | Groups related mutations on one partition, typically without batchlog overhead | RDBMS-like isolation contract for arbitrary complex queries |
| **Multi-partition logged batch** | Provides batchlog replay mechanism when incomplete writes are detected | Synchronous commit/rollback visibility across multiple partitions simultaneously |
| **LWT on a partition** | Conditional compare and consensus write for supported operations | Arbitrary serializable transactions across multiple partitions or datacenters |

Batches are **not a throughput tool for every kind of write**: very large batches or multi-partition batches can load coordinators/batchlogs and do not fix poor partition design. Wide-column queries should be designed around access patterns, partition sizes, and expected consistency levels.

### 7.4. Quorum Is Not Transaction Isolation

Choosing `LOCAL_QUORUM` for reads/writes is a choice about replica participation and topology-aware consistency; it does not merge two UPDATEs into one transaction. Avoid interpreting `R + W > RF` as a guarantee against write skew, lost updates, or multi-partition transactions. For business logic requiring check-and-set, you need LWT or a different design rather than just raising the consistency level.

## 8. Neo4j: Transactions Containing Multiple Nodes and Relationships in One Database

In a graph database, a business operation may involve creating nodes, creating relationships, and modifying properties. Neo4j allows performing **multiple changes within a single transaction on the same database**.

For example, creating an order and a relationship from the customer to the order:

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

try (Session session = neo4jDriver.session(
        SessionConfig.forDatabase("commerce"))) {

    String createdOrderId = session.executeWrite(tx -> {
        var result = tx.run(
            "MATCH (u:User {id: $userId}) " +
            "CREATE (o:Order {id: $orderId, state: 'CREATED'}) " +
            "CREATE (u)-[:PLACED]->(o) " +
            "RETURN o.id AS orderId",
            Map.of("userId", userId, "orderId", orderId)
        );
        return result.single().get("orderId").asString();
    });
}
```

When a transaction commits successfully, its changes commit together within that database. If the user does not exist, `MATCH` yields no records; `result.single()` throws an error, and the transaction cannot be considered complete. Uniqueness constraints are required for `User.id` and `Order.id` to protect data, along with a policy for duplicate `orderId` requests.

### 8.1. Graph Contention Still Requires Design

Atomic transactions **do not automatically resolve** every race condition between two transactions. For example:

- Two concurrent requests checking "this relationship does not exist yet" and then both running `CREATE` can create two edges without proper constraints or concurrent update handling.
- Two transactions concurrently reading remaining seat counts and creating seat-booking relationships can exceed the limit without locking/serialization or representing the invariant via a protected structure.
- `MERGE` helps find or create a pattern, but requires proper unique constraints and concurrency testing; do not treat every complex `MERGE` as a graph-wide uniqueness guarantee.

The Java driver's `executeWrite` may retry the callback on certain transient errors; perform only Neo4j operations inside the callback. Do not send emails, charge cards via an external API, or emit events directly when the callback can re-run.

### 8.2. Database Scope, Cluster, and Bookmarks

- A Neo4j transaction operates within **a single database**; modifying two different databases or Neo4j + MongoDB does not automatically form a unified commit.
- Driver routing and bookmarks help manage read-your-writes/causal ordering in a cluster per supported semantics; they do not replace distributed transactions.
- Explicitly select the database via `SessionConfig.forDatabase` so you do not accidentally transact against a different default database.

## 9. When Multiple Stores Must Change: Workflows, Outbox, and Sagas

On an order placement request, you might need:

```mermaid
sequenceDiagram
    participant A as Java Order API
    participant M as MongoDB
    participant R as Redis
    participant P as Payment service
    A->>M: Transaction: create PENDING order + outbox
    M-->>A: Commit
    A->>P: Request payment with paymentRequestId
    P-->>A: Success / failure / unknown
    A->>M: Conditional order state transition
    A-->>R: Invalidate cache (retryable)
```

This is a **multi-state process**, not an ACID transaction across three components. Steps may be temporarily out of sync and must be designed to resume when a step fails.

### 9.1. Transactional Outbox

When updating the source of truth and wanting to emit events reliably:

1. Write the business entity and an `outbox` record **within the same transaction of a supporting store** (e.g., the same MongoDB transaction).
2. Only after the commit succeeds does a worker read the outbox and send the event.
3. If sending succeeds but the worker crashes before marking it "sent," the event may be redelivered. Consumers must be **idempotent** based on `eventId`.
4. Outbox state, retries, and dead-letter handling must be observable, with procedures for processing and reconciliation.

Do not call it **exactly-once delivery** solely because of the outbox: at the network boundary between publishing and acknowledgment, duplicate sends remain possible. Outbox supports **at-least-once delivery + idempotent processing** by design.

### 9.2. Sagas and Compensation

If operations across multiple services cannot be committed atomically, use stateful steps and compensation according to business rules:

| Step | Effect | If a later step fails |
| --- | --- | --- |
| `ReserveInventory` | Reserve stock, record reservation ID | `ReleaseInventory` with idempotency |
| `AuthorizePayment` | Hold payment authorization | `VoidAuthorization` or appropriate refund workflow |
| `ConfirmOrder` | Transition `PENDING → CONFIRMED` | Reconcile, recover state; do not "blindly delete" history |
| `UpdateCache` | Update/evict cache | Retry/invalidate from source of truth |

Compensation **does not turn back time**: a sent email cannot be "recalled," refunds incur latency and fees, and events have already been read by other systems. The state machine must represent `PENDING`, `CONFIRMED`, `FAILED`, `COMPENSATING`, and indeterminate outcomes. Set deadlines/timeouts and verify that compensation itself can fail.

### 9.3. Choose a Clear Source of Truth

There is no natural guarantee that a MongoDB order, Redis cache, and Neo4j relationship change atomically together. Typically, you choose **one source of truth per invariant**, while replicas like cache/search/graph projections update via events and allow lag per SLO. When two invariants truly depend on each other, consider consolidating the parts that must commit together into a single transaction boundary rather than spanning multiple stores and assuming "they will eventually match."

## 10. Timeouts and Retries: Unknown Outcome Differs From Failure

```mermaid
sequenceDiagram
    participant J as Java client
    participant D as NoSQL database
    J->>D: UPDATE requestId=R42
    D->>D: Check condition and commit
    D--xJ: Response lost
    Note over J: Timeout does not prove abort
    J->>D: Lookup by requestId or business state
    D-->>J: Applied / not applied / still unknown
```

Three outcomes must be separated:

- **Definite failure before commit:** For instance, client-side validation failed and no command was sent.
- **Definite commit:** The driver received success per the chosen write concern/consistency; the failure model must still be understood.
- **Indeterminate:** Timeout, connection drop during commit, or leader term change; the client does not know whether the effect occurred.

Practical measures:

1. Use a unique, stable `requestId`/`orderId` and an appropriate unique constraint/CAS.
2. For critical changes, store the processed request state in the same transaction as the source of truth if possible.
3. Re-read before retrying non-idempotent operations; do not re-invoke `INCRBY`, `$inc`, or charge payment simply because of a timeout.
4. Drivers that automatically retry transactions/callbacks may run callback code multiple times; keep callbacks free of external side effects.
5. Use bounded retries, backoff + jitter, and a deadline budget; distinguish transient errors from invariant/permission/version violations.
6. Log `queryName`, `operationId`, `attempt`, `outcome`, `latency`, consistency/write concern, and error code; avoid logging credentials and sensitive data.

## 11. Choosing Boundaries With a Decision Matrix

| Business case and invariant | Smallest level worth trying | Technology/mechanism | What to verify |
| --- | --- | --- | --- |
| Only deduct stock for one SKU | Single record/key/partition | MongoDB conditional `updateOne`; Redis Lua; Cassandra LWT | Two requests competing for 1 unit result in at most 1 success |
| Update multiple fields of a profile | Single document/Hash/node | MongoDB `$set`/`$inc`; Redis Hash script; Neo4j transaction | No other fields are lost; version detects conflicts |
| Create order + deduct stock in the same MongoDB deployment | Multi-document | MongoDB multi-document transaction | Failure on insert rolls back the stock deduction |
| Create node + multiple edges in the same graph database | Multiple nodes/relationships | Neo4j transaction | No partial graph remains after abort |
| Write one Cassandra partition with multiple cells | Single partition | Partition-scoped mutation/batch | Atomicity and isolation per CQL contract, without relying on cross-partition guarantees |
| Update two Cassandra partitions under one condition | Cross-partition | Redesign aggregate; stateful multi-step flow or another system with suitable transaction support | Do not use logged batches as isolated transactions |
| Update Redis + MongoDB + payment | Multiple stores/services | Outbox, saga, idempotency, reconciliation | Survives mid-step crashes and duplicate events |

**Optimize from the domain:** If an invariant spans multiple records without a suitable transaction, consider changing the aggregate or business flow; do not simply raise consistency levels or use a large batch to create an illusion of safety.

## 12. Designing Tests That Prove Atomicity and Concurrency

| Test | How to run | Acceptance criteria |
| --- | --- | --- |
| **Contending for last unit** | 100 concurrent requests reserving a SKU with stock 1 | At most one reservation succeeds; `available` is non-negative |
| **Multi-field update** | Change city and clear avatar, then inject a mid-operation failure | Properly scoped single command/transaction; other fields are not lost |
| **MongoDB transaction abort** | Intentionally fail `orders.insertOne` after deducting stock inside a transaction | No committed stock-deduction effect exists |
| **Redis script** | Have two callers run the script on the same key; supply invalid data | No command interleaving; detect cases where script errors after a write to avoid assuming rollback |
| **Redis Cluster** | Use two keys in different hash slots in a multi-key script/transaction | Detect unsupported commands; design keys for the right slot when needed |
| **Cassandra LWT** | Two clients with the same version and same SKU | Only one CAS reports `[applied]=true` |
| **Cassandra logged batch** | Disconnect while writing two partitions; observe mid-flight/recovery | Do not claim atomic multi-partition snapshot; verify actual recovery behavior |
| **Neo4j transaction abort** | Create nodes and edges then trigger an error before commit | Transaction aborts, no partial nodes/edges remain |
| **Post-commit timeout** | Proxy intentionally drops the response | Retry/lookup by request ID does not create two orders or two charges |
| **Duplicate outbox emission** | Worker emits event then crashes before marking it sent | Consumer receives duplicates but business effect applies only once |
| **Failover** | Loss of primary/coordinator during a write | Outcomes, RPO/RTO, and indeterminate states are accurately classified |
| **Concurrent load** | Benchmark under varying concurrency/partition skew levels | p95/p99, retry rate, contention, and throughput meet SLO and invariants hold |

Do not merely count requests returning HTTP 200: you must verify **the final persisted state**, record counts, total inventory, compensation trails, outbox events, and lost-response scenarios.

### 12.1. A Repeatable Contention Test Scenario

```text
Initialize: available=1, reserved=0, version=1
Start together: 100 futures calling reserve(sku, quantity=1)
Await completion, record each response and requestId
Read results from the source of truth, not from cache
Assert:
  successfulReservations <= 1
  available >= 0
  available + reserved == 1
  every successful request has a durable trail per contract
Repeat with failover/timeout and retries using the same requestId
```

With MongoDB or Cassandra, do not run LWT/transaction tests on an unsupported topology or one different from production and then extrapolate the conclusions. With Redis, single-instance atomicity tests do not prove failover durability. With Neo4j, you must test concurrent transactions interacting with real uniqueness constraints.

## 13. Mistakes to Recognize

- Using `READ stock → if → WRITE stock` in Java and treating the two steps as atomic.
- Treating `QUORUM`, `majority`, or `WAIT` as multi-record transaction guarantees.
- Treating Redis `MULTI/EXEC` as rolling back when a command hits a runtime error.
- Writing multi-step Redis Lua without validating before writing, assuming the script auto-reverts.
- Viewing a multi-partition Cassandra logged batch as an isolated transaction with a full snapshot.
- Assuming a MongoDB transaction automatically covers Redis, a message broker, or a payment service.
- Calling external side effects inside MongoDB `withTransaction` or Neo4j `executeWrite` that may be retried.
- Believing a Neo4j transaction automatically prevents all duplicate edges or write skew without proper constraints/locks/concurrency handling.
- Running multiple sequential commands in Java and calling it "a transaction" without a server session/transaction.
- Retrying timeouts by creating a new order or charging again with a new ID.
- Designing compensation without tracking failed compensations, duplicate commands, or re-sent events.
- Testing only the happy path without injecting failures at commit boundaries, failovers, and lost responses.

## 14. Design Exercise

**Scenario:** A Java application needs to reserve stock and create an order. Initial data:

```text
inventory:
  sku = "S-42", available = 2, reserved = 0, version = 9
orders:
  (none yet)
cache:
  Redis holds stock summary
payments:
  Payment Service resides outside the NoSQL systems
```

**Part A — Choose Boundaries.** Explain why:

1. Modifying `available` and `reserved` on the same MongoDB document can use a single conditional update.
2. Creating an order document and updating the inventory document requires a transaction if they must commit together in MongoDB.
3. A Redis Hash can use Lua for single-key stock checks; updating Redis cache alongside MongoDB is not automatically atomic.
4. Cassandra can use LWT for a single stock partition, whereas writing two partitions via a logged batch does not replace an isolated transaction.
5. Neo4j can create multiple nodes/relationships within a single database transaction, but does not cover the Payment Service.

**Part B — Java Code.** Write pseudo-code or code using appropriate drivers for at least two options. Mandatory steps:

- Validate `quantity > 0` and non-empty `requestId`.
- Ensure `available` stays non-negative under concurrent contention.
- Place version/unique constraint/idempotency appropriate to the source of truth.
- Clearly define how events are emitted once the transaction commits.
- Handle version conflicts, timeouts, and indeterminate post-commit outcomes.

**Part C — Fault Injection.** Build a matrix for failures: crash right after reserve, order insert failure, payment failure, Redis cache unavailable, duplicate event delivery, and post-commit timeout. For each failure, indicate valid states, retry or compensation steps, and measurements proving invariants.

**Part D — Discussion.** If a new requirement states "never display an order as CONFIRMED while payment is still PENDING," how should state transition rules and API responses change? Does that require a distributed transaction between MongoDB and the Payment Service, or can a state machine be used to avoid making false promises?

## 15. Pre-Deployment Checklist

- [ ] Business invariants and the set of data that must commit together are clearly described.
- [ ] Actual atomicity boundaries are identified: command, document/key, partition, multiple records in the same database, or multi-service workflow.
- [ ] Atomicity, isolation, replica consistency, and durability are distinguished; the failure model of guarantees is stated.
- [ ] Appropriate native operations are chosen: MongoDB conditional update/transaction; Redis script/`WATCH`; Cassandra LWT; Neo4j transaction.
- [ ] Mechanisms exist to prevent lost updates, enforce unique constraints, and handle concurrent-writer conflicts.
- [ ] Rollback is not inferred from Redis `MULTI/EXEC`, nor multi-partition transactions from Cassandra logged batches.
- [ ] Transaction callbacks do not trigger external side effects that could duplicate on retry.
- [ ] Multi-store operations have a source of truth, outbox/saga, idempotency, and compensation states.
- [ ] Post-commit timeouts are treated as indeterminate outcomes; stable request IDs are used for reconciliation.
- [ ] Same-key contention, cross-partition cases, mid-step crashes, failovers, duplicate events, and recovery have been tested.
- [ ] Throughput, p95/p99, contention, and transaction/LWT overhead have been measured under expected load.

**Completion Criteria:** For every write request, you must be able to state **(1)** which changes must commit together, **(2)** how far the store guarantees atomicity, **(3)** which mechanism prevents invalid concurrent writes, **(4)** what happens when a step/commit is indeterminate, and **(5)** which test proves the invariant holds. When these five points are clear, choosing MongoDB, Redis, Cassandra, or Neo4j will rest on data contracts and the true limits of each engine.
