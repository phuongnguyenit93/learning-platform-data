# Treating a Pipeline, Batch, or Command List as an Atomic Transaction

In Java systems accessing NoSQL stores, developers frequently group multiple write operations into a pipeline, batch, or command list to reduce round trips and boost throughput. From that emerges a dangerous assumption: **because commands are sent together, or invoked through one API, they all succeed together or fail together**. This assumption does not hold in many cases.

For example, when confirming an order, a service needs to (1) mark the order `PAID`, (2) deduct inventory, (3) write an event to an outbox, and (4) update a cache. If all four commands are sent in a single pipeline and the third fails, the first two may already have been applied. Receiving an exception in Java does not mean the storage system rolled back prior changes.

This lesson belongs to the **Common Pitfalls** chapter of the non-relational data access module. We will separate performance optimizations from consistency guarantees and examine the corresponding mechanisms in Redis, MongoDB, Cassandra, and Neo4j, along with how to build safe write flows from a Java application.

## 1. What Guarantees Can a Group of Commands Provide?

Do not conflate the following properties:

| Concept | Question to Answer | Example |
| --- | --- | --- |
| **Batching** | Are multiple commands grouped to send/execute together? | `bulkWrite` in MongoDB or `BatchStatement` in Cassandra |
| **Pipelining** | Are commands sent sequentially without waiting for each individual response? | `RedisTemplate.executePipelined` |
| **Ordering** | Which command executes or stops before another? | MongoDB bulk `ordered=true` |
| **Atomicity** | Is there a boundary within which all changes apply as one unit, leaving no partial success? | MongoDB multi-document transaction when properly configured |
| **Isolation** | Which intermediate states can concurrent accesses observe? | Redis commands inside `MULTI/EXEC` are not interleaved by other clients |
| **Durability** | Once acknowledged, across what failures does data survive? | Depends on write concern, journal, persistence, replica/commit semantics |
| **Rollback** | If one command errors, are previously succeeded commands undone? | Redis `MULTI/EXEC` does **not** automatically roll back previously succeeded commands |
| **Idempotency** | Does resending the same request alter the outcome multiple times? | Writing with a unique `requestId`, applying only if not yet processed |

An operation can have **ordering** without **atomicity**; be **atomic** per individual record without being atomic across the batch; or have **atomic execution** without **rollback** like an RDBMS transaction.

**Verification principle:** always explicitly state the *guarantee boundary* for your exact datastore, API, topology, and version. Claims like “a batch is a transaction” or “sent in one request so they roll back together” omit essential conditions.

## 2. Seeing an Error Does Not Mean Nothing Changed

Suppose the application needs to decrement inventory from 10 to 9 and mark an order placed:

~~~text
Command A: inventory[item-7] = 9
Command B: orders[order-52] = "PLACED"
~~~

With two independent commands, the possible outcomes are:

| Result of A | Result of B | Business State |
| --- | --- | --- |
| Succeeded | Succeeded | Valid if other checks pass |
| Succeeded | Failed | Inventory deducted yet order was not created |
| Failed | Succeeded | Order appears without inventory reserved |
| Unknown (timeout) | Unknown (timeout) | Cannot be inferred from an exception; requires lookup and reconciliation |

The diagram below shows how an application loses connection while a command group is executing:

~~~mermaid
sequenceDiagram
    participant Java as Java Application
    participant DB as NoSQL store
    Java->>DB: Send commands A, B, C in one batch
    DB->>DB: A succeeds
    DB->>DB: B succeeds
    Note over DB: C has not run or is running
    DB--xJava: Disconnect before response
    Note over Java: Timeout: unsure how far A/B/C applied
    Java->>DB: Resend entire batch
    Note over DB: May duplicate effects if commands are non-idempotent
~~~

If command A is `INCR counter`, resending can increment the counter twice. If command B uses `SET key=value` with the same value, resending is usually simpler in effect, though the outcome still depends on TTL, side effects, and concurrent updates. A durable `requestId`/dedupe key and conditional operations can make retries safe; `try/catch` or driver retry settings cannot manufacture atomicity.

## 3. Redis: Pipeline Differs From `MULTI/EXEC` and From Lua Scripts

### 3.1. Pipelining Optimizes Round Trips, Not Transactions

Redis pipelining lets a client send multiple commands without waiting for each reply immediately. This is a transport optimization. There is no guarantee that the pipelined group applies as an all-or-nothing unit; commands from other clients can also interleave between commands as Redis receives and executes them.

Java example with Spring Data Redis (illustrative snippet, dependent on serializers and actual connection config):

~~~java
List<Object> results = redisTemplate.executePipelined(
    (SessionCallback<Object>) ops -> {
        ops.opsForValue().set("order:52:status", "PAID");
        ops.opsForValue().increment("inventory:item-7:reserved");
        return null;
    }
);
~~~

If `SET` succeeds while `INCR` fails (for instance, the key holds an incompatible data type), the pipeline can still leave the new state at `order:52:status`. Depending on the Redis driver and response decoding, errors may appear in per-command results or throw an exception for the whole call. The application must inspect detailed per-command results when available and **reconcile state** when the outcome is unclear; an exception does not prove earlier commands did not run.

Another trap: sending a pipeline over Redis Cluster can span multiple nodes/slots. Calling one Java API for all commands creates no shared atomic commit point.

### 3.2. `MULTI/EXEC` Prevents Interleaving, Not Runtime-Error Rollback

`MULTI` queues subsequent commands; `EXEC` tells Redis to execute those commands sequentially. No other Redis command runs in between the commands during that `EXEC`. However, Redis has no mechanism to automatically undo earlier succeeded commands when a command inside `EXEC` fails at execution time.

~~~redis
SET inventory:item-7 "not-an-integer"
MULTI
SET order:52:status PAID
INCR inventory:item-7
EXEC
~~~

The typical outcome is that `SET` inside the transaction succeeds while `INCR` returns a data-type error. Redis keeps the newly written `PAID` state. This is **non-interleaved execution atomicity**, yet **without rollback on runtime errors**.

Distinguish two error types:

- **Queue-time errors** such as syntax or wrong arity: Redis can reject `EXEC` for transactions with queuing errors (exact behavior depends on version and error type).
- **Execution-time errors** such as `INCR` on a non-numeric string: Redis continues executing remaining commands inside `EXEC` without rolling back earlier succeeded writes.

`DISCARD` aborts **unexecuted** queued commands; it is not a rollback mechanism for an `EXEC` that has already run.

### 3.3. `WATCH` Guards Against Concurrent Races, Not Post-`EXEC` Rollback

`WATCH` monitors keys for changes; if a watched key changes before `EXEC`, the transaction is conditionally aborted. It is useful for optimistic concurrency—for instance, reading a balance, checking sufficiency, and updating with bounded retries on contention.

~~~text
WATCH wallet:A wallet:B
GET wallet:A
GET wallet:B
# Application recomputes values and checks conditions.
MULTI
SET wallet:A <new-value>
SET wallet:B <new-value>
EXEC
~~~

Placeholders in the example must be replaced with validated, properly encoded values. If `EXEC` returns aborted due to `WATCH`, the application should re-read and retry within limits. Yet `WATCH` still **does not turn a runtime command error after `EXEC` begins into a rollback**. In Redis Cluster deployments, multi-key operations in a transaction must satisfy supported hash-slot rules; do not assume cross-slot/cross-node transactions work by default.

### 3.4. Lua Scripts / Redis Functions: Uninterrupted Execution, Still Need Error Design

A Lua script executed by Redis normally runs without interleaving from other client commands, making it suited for conditional checks and multi-key updates within supported scope. However, if a script writes data and then hits a runtime error, earlier writes are not automatically rolled back.

A safer example for **an inventory counter**: check existence, data type, and sufficient stock *before* mutating:

~~~lua
local qty = redis.call('GET', KEYS[1])
if not qty then
    return {err = 'INVENTORY_NOT_FOUND'}
end

local available = tonumber(qty)
local requested = tonumber(ARGV[1])
if not available or not requested or requested <= 0 then
    return {err = 'INVALID_QUANTITY'}
end
if available < requested then
    return {err = 'OUT_OF_STOCK'}
end

return redis.call('DECRBY', KEYS[1], requested)
~~~

This script illustrates avoiding certain business errors prior to writing; if combining further mutations, pre-validate any condition that could make a later command fail. It does not replace idempotency if the client times out and retries after the script already ran. On Redis Cluster, involved `KEYS` must obey script key-access/hash-slot rules.

### 3.5. Which Tool to Choose?

| Need | Suitable Mechanism | Caveat |
| --- | --- | --- |
| Boost throughput for independent commands | Redis pipeline | Check per-command results, design retries |
| Non-interleaved command group in Redis | `MULTI/EXEC` | No rollback on runtime errors |
| Read values and update only if unchanged | `WATCH` + `MULTI/EXEC` | Retry on conflict, verify keys/slots |
| Conditional checks and strictly ordered writes in Redis | Lua script or Redis Function | Validate before writing, bound script duration, handle timeouts/idempotency |
| Transaction across Redis and MongoDB | Workflow with outbox/saga | Redis transactions do not cover MongoDB |

**Beyond atomicity lies durability.** When a Redis command is acknowledged and when it is durably persisted depend on RDB/AOF, fsync policies, replication, and failover. A successful `EXEC` does not mean every change is guaranteed to survive all crashes.

## 4. MongoDB: `bulkWrite` Is Not a Multi-Document Transaction by Default

### 4.1. `ordered=true` Only Controls Ordering and Stopping on Error

MongoDB provides `insertMany`, `updateMany`, and `bulkWrite` to reduce overhead when sending many writes. Each single-document write is atomic within that document; **an entire bulk list does not become a transaction merely because `ordered=true`**.

In `bulkWrite` with default ordered execution, when one write fails, subsequent unexecuted writes generally do not proceed; **writes that already succeeded before the error remain persisted**. With `ordered=false`, MongoDB may execute writes in another order and continue executing remaining writes despite partial failures. Across multiple shards, servers/drivers can scatter writes, so never assume a global business ordering either.

~~~javascript
db.orders.bulkWrite(
  [
    { updateOne: {
        filter: { _id: "O-1" },
        update: { $set: { status: "PAID" } }
    }},
    { insertOne: {
        document: { _id: "O-2", status: "NEW" }
    }},
    { insertOne: {
        document: { _id: "O-2", status: "NEW" }
    }}
  ],
  { ordered: true }
);
~~~

In this example, the first two operations can succeed, then the third fails on duplicate `_id`. Neither `O-1` nor `O-2` rolls back. With `ordered=false`, remaining operations may still be attempted; reconcile the error list and counts carefully.

Note further: `updateMany` can modify multiple documents, yet MongoDB guarantees atomicity **only per individual document** unless wrapped in a proper transaction. Another process reading concurrently can observe some documents updated and others not yet updated.

### 4.2. Aggregation Pipeline Updates Remain Single-Document Atomic Only

Example:

~~~javascript
db.orders.updateMany(
  { status: "NEW" },
  [{ $set: { status: "EXPIRED", migratedAt: "$$NOW" } }]
);
~~~

This is an **update using an aggregation pipeline** (an update-expression syntax), not an atomic transaction across all matching documents. Each document updates atomically, yet other documents can be observed in mixed states while the job runs.

Likewise, a Java stream calling `repository.save()` repeatedly—even ending in `collect(toList())` or running in one method—does not create a transaction.

### 4.3. When Multi-Document All-or-Nothing Is Needed: Use a Real Transaction

If two changes in **the same MongoDB deployment** must commit together, use MongoDB-supported sessions and transactions. Example using the MongoDB Java Sync Driver:

~~~java
try (ClientSession session = mongoClient.startSession()) {
    session.withTransaction(() -> {
        orders.updateOne(
            session,
            Filters.eq("_id", "O-52"),
            Updates.set("status", "PAID")
        );
        outbox.insertOne(
            session,
            new Document("_id", "evt-O-52-paid")
                .append("orderId", "O-52")
                .append("type", "OrderPaid")
        );
        return null;
    });
}
~~~

This assumes `mongoClient`, `orders`, and `outbox` are configured and reside in a deployment supporting transactions. A transaction ensures enclosed operations share a single commit/abort outcome within supported scope; configure read/write concerns and commit error handling per your server/driver version guidelines.

Key caveats:

- Transaction callbacks can be retried on errors deemed transient by the driver. Never run non-idempotent external side effects (sending emails, calling payment gateways, publishing directly to brokers) inside a retryable callback.
- If **commit returns an unknown result**, never assume the transaction definitely aborted; use commit-retry mechanics, transaction outcomes, and idempotency keys to determine state.
- Multi-document transactions add cost and operational limits; for single-aggregate updates, modeling data to update a single document is often simpler.
- A MongoDB transaction **never** automatically covers Redis, Cassandra, Neo4j, or external HTTP APIs.

### 4.4. Another Easy-to-Confuse Case: `$merge` and `$out` in Aggregations

Aggregation pipelines outputting via `$merge` or `$out` have specific semantics for writing results, replacing collections, and handling errors. Never infer that **all target records update as a multi-document transaction** merely from running one aggregation command. Verify the exact stage semantics, write modes, and MongoDB version you run.

## 5. Cassandra: `BATCH` Serves Specific Write Models, Not SQL Transactions

Cassandra uses `BEGIN BATCH ... APPLY BATCH` to group mutations. You must distinguish **logged batches**, **unlogged batches**, and **conditional batches**; each carries distinct guarantee boundaries.

### 5.1. Logged Batches Aid Eventual Completion, Not Batch-Wide Isolation

A logged batch uses a batchlog to increase assurance that enclosed mutations eventually execute even if the coordinator crashes, per Cassandra's supported mechanics. It **does not provide snapshot isolation** for readers across multiple partitions; a reader can still observe changes in partition A before changes in partition B become visible.

~~~sql
BEGIN BATCH
  INSERT INTO orders_by_customer (
      customer_id, order_id, status
  ) VALUES ('C-7', 52, 'PAID');

  UPDATE inventory_by_product
  SET reserved = 9
  WHERE product_id = 'P-7';
APPLY BATCH;
~~~

This CQL merely illustrates grouping syntax; a real `inventory_by_product` schema would need a valid update model. Do not interpret two mutations across different partitions/tables as a SQL-style fund transfer or stock reservation transaction: there is no business rollback and no guaranteed simultaneous visibility point. On timeout, the outcome may be unknown; unconditionally retrying non-idempotent updates corrupts data.

Logged batches spanning many partitions also incur batchlog overhead, coordinator pressure, and large-batch warnings. Do not use multi-partition batches just to “speed up bulk inserts”.

### 5.2. Unlogged Batches Have No Cross-Partition Atomicity

`BEGIN UNLOGGED BATCH` avoids batchlog overhead yet provides none of a logged batch's cross-partition atomic completion guarantees. It fits cases where mutations are independent or the app already handles idempotency/reconciliation. Single-partition batches can be optimized by Cassandra, yet that guarantee does not extend across partitions.

An important performance rule: **Cassandra batches are not a mechanism for stuffing tens of thousands of writes across arbitrary partitions**. For high-throughput ingestion, use bounded-concurrency async prepared statements, partitioned and sized appropriately instead of giant batches.

### 5.3. Conditional Batches / LWT Are Conditional and Narrowly Scoped

Cassandra offers Lightweight Transactions (LWT) for conditional operations such as `IF NOT EXISTS` or `IF column = value`, backed by a consensus protocol at the cost of extra round trips. Conditional batches have specific partition-scope rules and constraints; you cannot turn LWT into an arbitrary cross-partition order transaction.

Conceptual single-record conditional example:

~~~sql
UPDATE order_state
SET status = 'PAID', revision = 3
WHERE order_id = 52
IF revision = 2;
~~~

Java applications must inspect the **applied** flag on the CAS result and handle unmet conditions. Receiving a normal driver response does not prove the conditional mutation applied.

### 5.4. Cassandra-Specific Risks

- **Retries and timestamps:** processing order, mutation timestamps, and last-write-wins affect final state. Resending after timeout requires understanding per-operation semantics, especially for counters.
- **TTL and tombstones:** expirations and deletes can interact with replayed commands. A succeeded batch alone cannot enforce business invariants like “non-negative inventory”.
- **Quorum/consistency levels:** read/write ack levels govern visibility; they do not substitute for cross-partition transactions.
- **Atomicity scope:** single-partition updates vs. logged/conditional batches have different guarantees; never label them all simply “atomic” without stating scope and conditions.

For workflows spanning multiple aggregates or partitions that need business coordination, use an authoritative source with conditional writes and events/outbox, backed by safe retries and reconciliation for Cassandra projections.

## 6. Neo4j: A Real Transaction Can Be Atomic, While Multiple Transactions Stay Independent

Do not swing to the opposite extreme and assume “no Neo4j batch is atomic”. Neo4j supports ACID transactions for graph mutations within a single database. You must check **whether statements run inside one transaction or split across multiple transactions**.

Illustrative Java Driver example:

~~~java
try (Session session = driver.session()) {
    session.executeWrite(tx -> {
        tx.run("""
            MATCH (o:Order {id: $orderId})
            SET o.status = 'PAID'
            WITH o
            MERGE (e:OrderEvent {eventId: $eventId})
            SET e.type = 'OrderPaid'
            MERGE (o)-[:HAS_EVENT]->(e)
            """,
            Values.parameters(
                "orderId", "O-52",
                "eventId", "evt-O-52-paid"
            )
        ).consume();
        return null;
    });
}
~~~

Within one Neo4j transaction, if the transaction aborts, all graph mutations in that transaction roll back. `executeWrite` may retry the transaction function on transient errors; use unique `eventId` values with matching constraints to reduce duplicate impact, and avoid non-idempotent external side effects inside the callback.

Conversely, if an import job runs:

~~~cypher
UNWIND $rows AS row
CALL (row) {
  CREATE (:ImportedRecord {id: row.id, payload: row.payload})
} IN TRANSACTIONS OF 100 ROWS;
~~~

...then **each batch of 100 rows commits as its own transaction**. If a later transaction fails, earlier ones remain committed; never assume the entire `$rows` list rolls back. Use unique constraints, `MERGE`/conditional update patterns, checkpoints, and retry workflows for imports. Subquery transaction syntax depends on the Neo4j version; verify support in your target environment.

If Java calls `session.run(...)` repeatedly in auto-commit mode, each query has its own transaction boundary. Wrapping them in a Java loop or reusing one `Session` does not combine them into a single transaction.

## 7. No Automatic Transactions Across Datastores

Suppose a Java app stores orders in MongoDB, history in Cassandra, cache in Redis, and relationships in Neo4j. A Java method calling four repositories does not gain a shared ACID transaction across all four stores. Spring's `@Transactional` only manages resources bound to the configured transaction manager within its scope; it cannot magically turn Redis commands or HTTP calls into part of a MongoDB transaction rollback.

~~~mermaid
flowchart TD
    A[Java: place order] --> B[MongoDB: write order and outbox in transaction]
    B --> C[Event relay: publish OrderPlaced]
    C --> D[Cassandra: store history]
    C --> E[Neo4j: update graph]
    C --> F[Redis: refresh cache]
    D --> G[Checkpoints + reconciliation]
    E --> G
    F --> G
~~~

A common architecture:

1. **Authoritative source:** choose where business truth is decided—e.g., a MongoDB transaction writing both order state and an outbox event together.
2. **Durable event emission:** a relay forwards outbox records to a broker; because crashes can trigger redelivery, each event carries a stable `eventId`.
3. **Idempotent consumers:** each target applies an event only if unseen or newer by revision, persisting offsets/checkpoints after durable updates. Design “apply event + mark processed” atomically within the target store, or ensure replay detects duplicates safely.
4. **Acceptable intermediate states:** projections can lag the source. APIs must know when to read from the source vs. accept eventual consistency.
5. **Reconciliation and compensation:** when steps stall, use retries, dead-letter/reconciliation queues, or conditional compensating flows. Compensation is a new forward transaction, not erasing prior history.

For complex multi-step business flows, structure them as **sagas** with explicit step states and compensating actions. A saga does not promise atomic multi-store rollback; it manages forward progress and business recovery under partial failures.

## 8. Writing Java Code That Handles Partial Success

### 8.1. Separate Idempotent Commands From Cumulative Ones

| Operation | Safe to Re-Send Verbatim? | Notes |
| --- | --- | --- |
| `SET key value` | Usually near-idempotent for the same value if no conflicting conditions/TTLs | Newer writes may be overwritten; TTLs and side effects change |
| `INCR counter` | No | Retries increment again |
| MongoDB `$inc` | No | Can double-increment after timeout |
| `UPDATE status = 'PAID'` with revision | Can be designed safely | Requires version/CAS guard to avoid reverting states |
| `INSERT` with unique key | Easy to detect duplicates | Duplicate-key handler must separate same-request retries from conflicts |
| Event write with unique `eventId` | Can be made idempotent | Constraint/dedupe must be durable inside same storage boundary |
| External payment charge | Cannot assume | Needs gateway-supported idempotency key and outcome lookup |

One approach generates an **operationId** at the API edge and propagates it through queues, outboxes, and datastores. If the same `operationId` arrives twice, the system recognizes a retry rather than a new business transaction. Never store dedupe state only in JVM memory: pod restarts wipe it. Deduplication must be durable with proper atomic boundaries.

### 8.2. Update Balances Conditionally Instead of Separate Read-Then-Write

In MongoDB, to deduct inventory non-negatively on **a single document**, use an atomic single-document conditional update:

~~~java
UpdateResult result = inventory.updateOne(
    Filters.and(
        Filters.eq("_id", productId),
        Filters.gte("available", quantity)
    ),
    Updates.inc("available", -quantity)
);

if (result.getModifiedCount() != 1) {
    throw new InsufficientInventoryException(productId);
}
~~~

This is the strength of a **single-document conditional update**: checking the condition and decrementing occur atomically on that document. Still, if the client times out after the server applied `$inc`, retrying the exact same update risks deducting twice. To support retries across unknown outcomes, add request markers/versions and deduplication (for instance, in a transaction alongside a log document or `operationId`-keyed reservations).

Never replace that code with:

~~~java
// UNSAFE under concurrent requests or timeouts:
long oldValue = inventoryRepository.getAvailable(productId);
if (oldValue >= quantity) {
    inventoryRepository.setAvailable(productId, oldValue - quantity);
}
~~~

Two concurrent requests both reading `oldValue = 1` will both assume stock is available; one or both subsequent writes break the invariant. Wrapping both calls in a “batch” does not prevent lost updates either.

### 8.3. Handle Timeouts With Three States

The Java persistence layer should distinguish:

- **APPLIED:** evidence proves the operation committed to the desired level of guarantee.
- **NOT_APPLIED:** evidence proves it did not apply, such as an unmet CAS condition or pre-commit transaction abort.
- **UNKNOWN:** client disconnected, commit returned an uncertain outcome, or source state has not yet been reconciled.

On `UNKNOWN`, never immediately re-fire an increment or payment. Query by `operationId`, leverage appropriate driver retry mechanics, and retry only once safety is confirmed. A client-layer exception reports **client observation**, not complete truth about server state.

## 9. Choosing Mechanisms by Business Requirement

| Requirement | Preferred Approach | What Must Not Be Inferred |
| --- | --- | --- |
| Send many independent Redis commands for throughput | Pipeline + check every per-command result | That pipelines roll back |
| Modify multiple Redis keys conditionally | Lua/Function or `WATCH` + `MULTI/EXEC` within supported scope | That runtime errors after a write roll back |
| Commit multiple MongoDB documents together | Transaction with right topology, session, and concerns | That `bulkWrite(ordered=true)` equals a transaction |
| Conditional single-document MongoDB update | Atomic update filtered by version/status | That retrying `$inc` after timeout is always safe |
| Write per Cassandra access pattern | Prepared/async writes, batch only with clear reason | That logged batches provide multi-partition snapshot isolation |
| Single-record CAS in Cassandra | LWT / conditional statement | That multi-partition batches are SQL transactions |
| Update a set of Neo4j nodes/relationships | One explicit/managed transaction | That sharing a session or running multi-tx batches is one commit |
| Sync MongoDB → Redis/Cassandra/Neo4j | Outbox/CDC, idempotency, retries, reconciliation | That `@Transactional` rolls back every datastore |

Not every business operation requires all-or-nothing. Refreshing Redis cache after a MongoDB write can be eventual consistency as long as invalidation and refresh exist. Conversely, transferring money or reserving scarce stock needs **a strong atomic decision point** to protect invariants, with recoverable secondary steps.

## 10. Designing Tests That Expose False Assumptions

“Happy path” tests merely prove commands succeed when nothing breaks. You must test partial failures and concurrent writes.

### Redis Experiments

1. Create a key `inventory:item-7` holding a non-numeric string.
2. Send a pipeline with `SET order:52 PAID` followed by `INCR inventory:item-7`.
3. Observe `SET` succeeding even though `INCR` errors; inspect per-command results.
4. Repeat with `MULTI/EXEC`: verify non-interleaving, yet runtime failure does not undo `SET`.
5. Build a Lua script/transaction that validates before mutating, plus idempotency for timeouts.

### MongoDB Experiments

1. Build a bulk write with a valid update, a valid insert, and a duplicate-key insert.
2. Run with `ordered=true` and confirm earlier succeeded writes remain persisted.
3. Repeat with `ordered=false` and inspect error lists/operation summaries.
4. Use a MongoDB transaction for two writes that must commit together; force a mid-transaction error and confirm zero partial commits.
5. Inject network faults around commit and verify `UNKNOWN`-outcome reconciliation by `operationId`.

### Cassandra and Neo4j Experiments

1. In Cassandra, run a logged batch touching multiple partitions while observing concurrent reads and timeouts; do not equate eventual batch completion with snapshot isolation. Use safe observation and fault-injection techniques in isolated environments.
2. In Neo4j, compare a single managed transaction against an `IN TRANSACTIONS OF 100 ROWS` import; force an error in a later batch and inspect earlier committed batches.
3. Replay an `operationId` and verify duplicate events/records and rollback/compensation behavior.

### What Tests Must Assert

- When command `k` fails, whether commands before and after it can still be applied.
- Whether `UNKNOWN` outcomes after timeouts are detected and handled without lost or duplicate updates.
- Whether business invariants hold under concurrent writes and retries.
- Whether recovery or reconciliation works after worker restarts, duplicate broker deliveries, or temporary datastore outages.
- Whether observability emits metrics such as `partial_failure_count`, `unknown_outcome_count`, `retry_count`, `duplicate_event_count`, and `reconciliation_lag`.

## 11. Code Review Checklist

Before approving a pipeline/bulk/batch call in Java code, answer:

1. Does each command execute independently or inside a transaction guaranteeing atomicity? If atomic, is the **exact scope** document, partition, database, keyspace, or multi-resource?
2. If the third command fails, do the first and second remain persisted or roll back? Is that documented in the tool's guarantees?
3. Is isolation needed while other clients read/write concurrently? Can intermediate states be seen?
4. Which commands are non-idempotent? If a request times out after server execution yet before the reply arrives, how does the app handle it?
5. Are **per-command outcomes** checked (bulk errors, `EXEC` results, LWT `[applied]`, modified document counts)?
6. When touching multiple datastores, where do the authoritative source, outbox, replay, and reconciliation live?
7. Do fault-injection and concurrency tests prove the invariants rather than testing only the happy path?

**Practical takeaway:** pipelining primarily optimizes transport; batching groups writes with mechanism-specific guarantees; transactions define an atomic commit/fail boundary upheld by the storage engine. When reviewing or designing Java NoSQL access, describe each boundary by its observable failure behavior—so throughput gains never turn into lost data, duplicate writes, or broken business states.
