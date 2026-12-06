# Distinguishing Multiple Independent Operations from an Atomic Change

## 1. A 10-Item Batch Has One Failing Item: Has the Data Committed or Not?

Suppose a Java application receives 10 order update events. To reduce the cost of sending 10 requests to the database, the developer groups them into a `bulkWrite` or `BATCH` command. The fifth item fails with a duplicate key error. Some items before and after it may have already been written successfully.

**Do not conclude that "the entire batch rolled back" just because the API has the word batch in it.** A batch is usually a way to **group multiple operations to send or process them efficiently**. An **atomic change** is a commitment of **all-or-nothing within a specified scope**, and this scope depends on the specific execution mechanism.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, we learn how Java applications access NoSQL models: MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph), while examining drivers, indexes, consistency, transactions, scalability, and error handling. This lesson belongs to the **Batch Operations** chapter and focuses on answering: **"Am I sending multiple independent units of work, or am I performing a single business change that must commit together?"**

### Learning Objectives

- Distinguish batching, pipelining, parallelism, atomicity, isolation, durability, and transaction.
- Design a contract for partial success, checkpoints, and per-item retries.
- Compare MongoDB `bulkWrite`, single-document atomic updates, and multi-document transactions.
- Compare Redis pipelining, `MULTI/EXEC`, `WATCH`, and Lua scripts.
- Understand Cassandra `LOGGED`, `UNLOGGED`, `COUNTER BATCH`, LWT, and isolation scope.
- Compare Neo4j `UNWIND` in a single transaction with `CALL { ... } IN TRANSACTIONS`.
- Design outbox/saga/idempotency when a batch spans multiple stores.
- Build a Java batch worker with resource limits, observability, testing, and failure recovery.

## 2. Concepts That Cannot Be Equated

| Concept | Question it answers | Does not guarantee on its own |
|---|---|---|
| **Batching** | Are multiple operations grouped into fewer calls? | Committing/rolling back the whole batch |
| **Pipelining** | Can multiple commands be sent without waiting for each individual reply? | Transactions, isolation |
| **Parallelism** | Are multiple operations executed concurrently? | Strict ordering, exactly-once |
| **Atomicity** | Within the specified scope, do either all effects occur or none? | That others cannot see intermediate states without isolation |
| **Isolation** | Can other operations observe or interleave between steps? | Durability after failover |
| **Durability** | At what guarantee level are acknowledged results retained? | Concurrent correctness across databases |
| **Idempotency** | Does re-executing the same command corrupt the business effect? | That only one network attempt occurred |
| **Ordering** | In what order are events v7/v8 applied? | Absence of duplicates |
| **Transaction** | What is the commit/rollback scope of a single datastore? | ACID across multiple stores |

**The unit of network optimization** and **the unit of business correctness** can be completely different. For example, importing 2,000 products may tolerate 1,997 succeeding records and 3 failing records. Conversely, updating an Order and the outbox event for that same Order must commit together even though it consists of only two operations.

### 2.1. Four Questions Before Calling an Operation a Batch

1. Does command grouping happen **in the client, on the network, on the server, or inside a transaction**?
2. Is the smallest atomic unit a **field, document, Redis key, Cassandra partition, Neo4j transaction, or the entire job**?
3. If the *k*-th item fails, can preceding/subsequent items **continue or have already committed**?
4. If the caller times out after sending the command, is there **proof of commit or rollback**?

If these cannot be answered, you should not use a single boolean `batchSuccess` to represent the status.

## 3. Choosing the Execution Approach from the Business Invariant

~~~mermaid
flowchart TD
    A["Multiple changes need to be written"] --> B{"Can each item succeed/fail independently?"}
    B -- "Yes" --> C["Bulk, pipeline, or bounded parallel"]
    C --> D["Per-item result, checkpoint, replay"]
    B -- "No" --> E{"Within an atomic scope supported by the DB?"}
    E -- "Yes" --> F["Single atomic operation or DB transaction"]
    E -- "No" --> G["Redesign invariant / saga / outbox"]
    F --> H["Commit/rollback and handle unknown outcomes"]
    G --> I["Workflow state, compensation, and reconciliation"]
~~~

### 3.1. Three Classification Examples

**A. Catalog import:** Each product has its own stable ID; an error on one record does not require deleting other products. Choose independent batching, maintain a failure ledger, and retry only the records that need it.

**B. Reserve stock:** We want the invariant `available >= 0` and `reserved` to increase by the exact amount decreased. Place the condition and both field updates **in a single atomic write on the same aggregate**, rather than making two separate requests and hoping nothing interleaves.

**C. Order + projections:** MongoDB is the source owner, Redis caches status, Cassandra stores the timeline, and Neo4j holds the graph. There is no Java batch API that makes all four databases commit together. Use a source transaction + outbox; projections reprocess safely via `eventId`/`sourceVersion`.

### 3.2. Table of Common Atomic Units

| Store / operation | Primary scope | Points to watch out for |
|---|---|---|
| MongoDB `updateOne` on a single document | Single-document atomic update | CAS condition must be inside the same command |
| MongoDB `bulkWrite` across multiple documents | Each write is atomic in its own scope | A batch is not a transaction |
| MongoDB multi-document transaction | Writes within the committed transaction | Requires deployment support; timeout still yields unknown outcome |
| Redis single command | A single command on the Redis execution path | Atomic command does not prevent business replay |
| Redis pipeline | Independent commands batched for transport | Does not roll back the entire pipeline |
| Redis `MULTI/EXEC` | Commands execute sequentially without interleaving from other clients | Runtime errors do not automatically roll back |
| Redis Lua/function | Script executes atomically with respect to interleaving | Script error after a write does not automatically undo prior writes |
| Cassandra single-partition mutation/LWT | Per partition and operation guarantees | Do not infer ACID across partitions |
| Cassandra `LOGGED BATCH` | Batchlog helps mutations eventually complete or not | No SQL-style isolation across partitions |
| Neo4j single transaction | Graph writes within one commit | Retried callback must have idempotent external effects |
| Neo4j `CALL ... IN TRANSACTIONS` | One transaction per chunk | Earlier chunks may have already committed |

## 4. Partial Success Must Be Expressed as Data

Suppose a single job produces this outcome:

~~~text
Op 1, product A: APPLIED
Op 2, product B: APPLIED
Op 3, product C: DUPLICATE_KEY
Op 4, product D: APPLIED
Op 5, product E: UNKNOWN_OUTCOME (ACK lost)
~~~

Do not record `job.status=FAILED` and rerun all operations as if none had committed. You must distinguish:

| Per-operation status | Meaning | Handling direction |
|---|---|---|
| `APPLIED` | Evidence exists that the effect was applied | Checkpoint/ACK |
| `ALREADY_APPLIED` | Confirmed replay of the same business operation | Checkpoint/ACK |
| `CONDITION_NOT_MET` | Guard was not satisfied | Classify missing/stale/conflict |
| `RETRYABLE_FAILURE` | Known transient error | Backoff within deadline |
| `PERMANENT_FAILURE` | Validation/schema/permission error | DLQ/quarantine, requires fix |
| `UNKNOWN_OUTCOME` | May have committed, but caller lost the response | Reconcile by ID/version before retry |
| `NOT_ATTEMPTED` | Operation never started due to ordered stop/cancel | Run later if still valid |

**A timeout does not prove rollback.** Even a transaction with all-or-nothing guarantees can commit successfully and then lose the ACK. What matters is **whether the effect actually occurred**, not merely whether the SDK threw an exception.

### 4.1. Do Not Rely Only on `insertedCount`

A bulk result may report inserted/matched/modified counts, yet an update that matched 1 and modified 0 may be valid because the value was unchanged; an error result may also contain successes; write concern errors and network failures require separate handling. Aggregate counts do not replace a stable `operationId` and version for each item.

### 4.2. A Large Batch Is Not a Large Aggregate

Do not group 50,000 products into a single transaction just because Java received a single CSV file. The CSV file is the **delivery unit**, whereas the product ID may be the **recovery unit**. Design bounded chunks with checkpoints and load control.

## 5. MongoDB `bulkWrite`: Neither Ordered Nor Unordered Is a Transaction

The MongoDB Java Sync Driver supports `MongoCollection.bulkWrite(List<WriteModel<T>>, BulkWriteOptions)` to execute `InsertOneModel`, `UpdateOneModel`, `ReplaceOneModel`, and `DeleteOneModel`.

### 5.1. Ordering and Errors

| Setting | When an operation encounters an error | What must not be inferred |
|---|---|---|
| `ordered(true)`, default | Executes in order, stops on error | Writes prior to the error are not rolled back |
| `ordered(false)` | May continue with other writes; execution order not guaranteed | Not all-or-nothing; do not use when operations depend on each other |

### 5.2. Java Example: Importing Multiple Independent Products

~~~java
import java.util.ArrayList;
import java.util.List;
import com.mongodb.bulk.BulkWriteResult;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

final class MongoCatalogImporter {
    private final MongoCollection<Document> collection;

    MongoCatalogImporter(MongoCollection<Document> collection) {
        this.collection = collection;
    }

    BulkWriteResult insertIndependently(List<Document> items) {
        if (items.isEmpty()) {
            throw new IllegalArgumentException("Empty batch");
        }
        List<WriteModel<Document>> operations = new ArrayList<>();
        for (Document document : items) {
            operations.add(new InsertOneModel<>(document));
        }
        return collection.bulkWrite(
            operations, new BulkWriteOptions().ordered(false));
    }
}
~~~

Each document needs a stable `_id` (for example `tenantId + productId`) and validation. `ordered(false)` works well for **independent** records; if a second operation needs the result of the first, it should not be applied without a guard/checkpoint.

### 5.3. Reading Partial Errors Correctly

~~~java
try {
    var result = importer.insertIndependently(documents);
    log.info("Confirmed inserted={}", result.getInsertedCount());
} catch (com.mongodb.MongoBulkWriteException failure) {
    log.warn("Confirmed inserted={}",
        failure.getWriteResult().getInsertedCount());
    for (var error : failure.getWriteErrors()) {
        int inputIndex = error.getIndex();
        log.warn("Item at index={} failed, code={}",
            inputIndex, error.getCode());
        // Map inputIndex -> stable operationId of the corresponding input.
    }
    // Also handle write concern errors / uncertain outcomes.
}
~~~

`importer`, `documents`, and `log` are objects already present at the caller layer. Do not infer `total - errors` as the count definitely committed across all failure scenarios. With `ordered(false)`, input order is not DB execution order. A duplicate `_id` could be an **already-applied retry** or **a different payload sharing the same identity**; read back/check the checksum before treating it as processed.

## 6. MongoDB: An Atomic Single-Document Update Without Bulk

MongoDB guarantees **single-document write atomicity**. For example, decrementing `available` and incrementing `reserved` in the **same document** with a condition:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

final class StockRepository {
    private final MongoCollection<Document> stock;

    StockRepository(MongoCollection<Document> stock) {
        this.stock = stock;
    }

    boolean reserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Bad quantity");
        }
        var guard = Filters.and(
            Filters.eq("_id", sku),
            Filters.gte("available", quantity));
        var change = Updates.combine(
            Updates.inc("available", -quantity),
            Updates.inc("reserved", quantity));
        return stock.updateOne(guard, change).getModifiedCount() == 1;
    }
}
~~~

The condition and both field updates are evaluated/applied in **one write**. If two writers reserve concurrently, the guard prevents overselling assuming the `available` schema is managed properly. However, **retrying the same request** can still reserve stock a second time if stock remains; to ensure each `orderId` reserves once, you need a **receipt/idempotency key**, which can live inside the same aggregate/transaction.

**Anti-example:** Java `find` `available=5` → compute on the client → unconditional `update`. Two threads can both read 5 and overwrite/drive stock negative. `bulkWrite` cannot fix a read-then-write race.

## 7. MongoDB Multi-Document Transaction: A Different Commit Scope

If a business invariant requires updating **two documents/collections together**, MongoDB supports multi-document transactions when the deployment is appropriate. For example, updating an Order and creating an outbox event in the same source database:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

final class MongoOrderWithOutbox {
    private final MongoClient client;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> outbox;

    MongoOrderWithOutbox(
        MongoClient client,
        MongoCollection<Document> orders,
        MongoCollection<Document> outbox
    ) {
        this.client = client;
        this.orders = orders;
        this.outbox = outbox;
    }

    void markPaid(String orderId, String eventId, long fromVersion) {
        try (var session = client.startSession()) {
            session.withTransaction(() -> {
                var result = orders.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("_id", orderId),
                        Filters.eq("version", fromVersion),
                        Filters.eq("status", "PENDING")),
                    Updates.combine(
                        Updates.set("status", "PAID"),
                        Updates.set("version", fromVersion + 1)
                    ));

                if (result.getModifiedCount() != 1) {
                    throw new IllegalStateException(
                        "Version/status condition not met");
                }

                outbox.insertOne(session, new Document("_id", eventId)
                    .append("orderId", orderId)
                    .append("sourceVersion", fromVersion + 1)
                    .append("eventType", "OrderPaid"));
                return null;
            });
        }
    }
}
~~~

**Within the committed transaction**, the Order and outbox are applied together; when the transaction aborts, neither commits. This is **not** a transaction spanning Redis, Cassandra, or Neo4j. Inserting the event outside the session/transaction breaks the invariant.

### 7.1. Transaction Callback Retry Boundaries

`withTransaction` is a callback API; the driver may retry the callback/commit according to transient error policies. Therefore:

- `eventId` is generated **before the callback**, rather than generating a new UUID on every attempt.
- Do not call a payment provider, send an email, write a Redis counter, or publish to Kafka inside the callback assuming cross-store rollback.
- Filter updates using the authoritative version/status.
- Account for the case where **commit succeeded but the ACK was lost**: a retry with the same `eventId`/condition may hit a business conflict and must reconcile against the source before treating it as an error.
- Transactions carry lock, snapshot, memory, and retry costs; **do not turn every bulk import into one giant transaction**.

### 7.2. Atomicity Differs from Read Isolation and Write Concern

MongoDB transactions use configured read/write concerns and isolation/durability guarantees. `w:majority` on a single write does not automatically make **multiple separate writes** atomic; a transaction does not turn a network timeout into a "guaranteed abort"; the chosen snapshot/read concern affects what readers see. Verify the deployment, read/write concern levels, and failure behavior before promising an ACID contract to callers.

### 7.3. A Single `updateMany` Is Also Not Atomic Across Multiple Documents

MongoDB `updateMany` can match multiple documents in **one call**; each individual document modification is atomic, but **the overall operation is not automatically all-or-nothing**. This is a classic example of confusing **one call** with **one transaction**.

## 8. Redis Pipeline: One Transmission of Multiple Commands, Not a Transaction

Redis pipelining allows the client to send multiple commands **without waiting for each response**. It reduces round trips and socket overhead, but **commands still have separate replies/effects**.

~~~mermaid
sequenceDiagram
    participant J as Java / Jedis
    participant R as Redis
    J->>R: SET cache:A valueA
    J->>R: SET cache:B valueB
    J->>R: SET cache:C valueC
    Note over J,R: Client does not wait for RTT between commands
    R-->>J: Reply A
    R-->>J: Reply B
    R-->>J: Reply C
~~~

### 8.1. Java Jedis Pipeline

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;

final class RedisCacheBatch {
    private final JedisPool pool;

    RedisCacheBatch(JedisPool pool) {
        this.pool = pool;
    }

    void putIndependentCacheEntries() {
        try (Jedis jedis = pool.getResource()) {
            Pipeline pipeline = jedis.pipelined();
            Response<String> a = pipeline.set(
                "cache:order:O-1", "PAID");
            Response<String> b = pipeline.set(
                "cache:order:O-2", "SHIPPED");

            pipeline.sync();
            String resultA = a.get();
            String resultB = b.get();
            // Check both replies according to the cache contract.
        }
    }
}
~~~

This is a basic example for **independent cache keys**. If the connection drops after sending some commands, a subset may have already executed. Do not use a pipeline to transfer balances between two accounts expecting all-or-nothing.

### 8.2. Limiting Batch Size

Redis buffers pending replies; a huge pipeline can increase memory, network buffers, and latency for other clients. Split into bounded chunks, consume all replies, set request timeouts, and limit in-flight requests. Batching 10,000 commands can reduce RTT, but it does not cure hot keys, total CPU, memory, or network egress.

### 8.3. Redis Cluster

Pipelining multiple keys on Redis Cluster involves hash-slot/node routing and client limits; a multi-slot pipeline does not turn them into a shared transaction. For multi-key commands/scripts/transactions requiring the same slot, **ensure the same hash slot** first—do not assume sharing a prefix is enough.

## 9. Redis `MULTI/EXEC`: No Interleaving, Yet No Rollback on Runtime Errors

`MULTI` starts a Redis transaction and queues commands; `EXEC` executes the queued commands sequentially without other clients interleaving between them. You can use `DISCARD` to drop the queue **before `EXEC`**.

~~~redis
MULTI
INCR counters:orders
SET dashboard:lastOrder O-1024
EXEC
~~~

### 9.1. Why Is This Different from a MongoDB ACID Transaction?

Redis does not roll back already-executed commands if **a command hits an error during `EXEC` execution**. For example:

~~~redis
MULTI
SET sample:key "a string"
INCR sample:key
SET sample:other "still written"
EXEC
~~~

`INCR sample:key` returns a data-type error, yet the other `SET` commands **may still be applied**; this transaction has no SQL-style rollback. Errors **while queueing commands** differ from errors **during `EXEC` execution**; Redis has a mechanism to reject `EXEC` for certain queueing errors.

**Correct interpretation:** Redis `MULTI/EXEC` provides sequential execution **without interleaving**, rather than allowing the application to claim "any command runtime error will undo the remaining commands."

### 9.2. `WATCH` for Optimistic Concurrency

`WATCH` monitors keys before the transaction; if a key is modified by another client before `EXEC`, the transaction can be aborted and the caller needs to re-read/proceed according to policy.

~~~redis
WATCH balance:{T-01}:A balance:{T-01}:B
GET balance:{T-01}:A
GET balance:{T-01}:B
MULTI
DECRBY balance:{T-01}:A 100
INCRBY balance:{T-01}:B 100
EXEC
~~~

This is a **protocol sketch** without the Java check for sufficient funds; in real code, before `MULTI` you must validate the input and balance, and if `EXEC` aborts because a watched key changed, retry **with a bound** and re-read. Both keys use the same hash tag `{T-01}` to map to the same slot in Redis Cluster. Do not treat `WATCH` as an exclusive lock or as a distributed transaction mechanism extending to MongoDB.

### 9.3. Error/Timeout After `EXEC`

If the connection drops after sending `EXEC`, Redis may have executed the transaction while the client lost the replies. Do not blindly retry an `INCRBY` or money transfer; use a business ID/receipt and reconciliation. If a transaction writes cache from a source, it is usually easier to recover by **rewriting the latest snapshot** rather than counting side effects.

## 10. Redis Lua: A Multi-Command Change Without Interleaving

A Redis script executes **atomically with respect to interleaving with commands from other clients**. A script can check a receipt and increment a counter in one server-side execution.

~~~lua
-- KEYS[1]: processed:{T-01}:evt-42
-- KEYS[2]: views:{T-01}:BOOK-01
-- ARGV[1]: canonical checksum of the event
local old = redis.call('GET', KEYS[1])
if old then
    if old == ARGV[1] then return 0 end
    return redis.error_reply('EVENT_ID_CONFLICT')
end

-- Check state before creating the receipt.
local current = redis.call('GET', KEYS[2])
if current and not string.match(current, '^%-?%d+$') then
    return redis.error_reply('COUNTER_NOT_INTEGER')
end

redis.call('SET', KEYS[1], ARGV[1])
redis.call('INCR', KEYS[2])
return 1
~~~

The script returns `1` on first application, `0` on replay with **the same checksum**, and an error if `eventId` is reused with a different payload. `KEYS[1]` and `KEYS[2]` use the same hash tag in Redis Cluster. The script must **check for overflow and all preconditions that could fail before writing**; this is a skeleton for event deduplication and counting, not a financial product.

### 10.1. Script Atomicity Does Not Mean Rollback on Script Error

If the script runs `SET` and a subsequent command throws a runtime error, Redis **does not undo** the `SET`. Therefore "Lua atomic" here mainly means **no other client interleaves between commands**; do not turn it into a promise of ACID rollback on every error. Validate all conditions before starting mutations, measure script execution time, and avoid heavy loops that block Redis.

### 10.2. Receipt Retention Is a Business Decision

If receipts are deleted with a 10-minute TTL, an event from the broker could be redelivered after 1 day and increment the counter again. Choose retention based on the **replay horizon**, source of truth, and reconciliation capability; do not arbitrarily use a short TTL as an eternal idempotency guarantee.

## 11. Redis Pipeline and Transaction Can Be Combined, But They Are Two Different Dimensions

A client can combine an efficient command-sending transport with a Redis transaction, depending on the SDK. Do not assume a transaction is enabled just because you see the word `pipeline` in a Java API: different libraries have different methods/flags.

| Need | Suitable tool |
|---|---|
| Send 200 independent cache `SET` commands | Pipeline with bounded replies |
| Need a command sequence without other clients interleaving | `MULTI/EXEC` or Lua |
| Need check-and-set by version/key | `WATCH` + `MULTI/EXEC` or Lua |
| Need rollback on runtime errors | Redis transactions **do not** have this guarantee; change the design |
| Need to update multiple Redis Cluster slots atomically | Cannot infer a single shared Lua/MULTI; redesign key scope or workflow |
| Need Redis and MongoDB to commit together | Outbox/saga, no shared pipeline |

## 12. Cassandra `BATCH`: Sounds Like a Transaction, Guarantees Differ from SQL

Apache Cassandra supports `BEGIN BATCH ... APPLY BATCH` to group `INSERT`, `UPDATE`, and `DELETE` statements. `BATCH` has three common modes:

| BATCH type | Purpose | On failure | What must not be inferred |
|---|---|---|---|
| **LOGGED** (default) | Writes a batchlog so recovery ensures mutations eventually apply or not | Recovery may complete mutations that had not reached replicas | No SQL-style isolation across partitions |
| **UNLOGGED** | Avoids batchlog overhead; suitable for grouping updates within one partition when appropriate | If a batch spanning multiple partitions fails, only part may be applied | Not atomic across partitions |
| **COUNTER** | Groups counter column updates | Counter updates have special properties; replay can double-count | Not idempotent and does not replace LWT |

**Cassandra docs emphasize:** a logged batch provides atomicity at the eventual-completion recovery level, yet **operations are only isolated within a single partition**. `BATCH` **is not a full SQL transaction**. With many partitions, clients can observe some updates before others while replication is in progress.

### 12.1. CQL Example

~~~sql
BEGIN LOGGED BATCH
  INSERT INTO order_events
    (tenant_id, order_id, event_id, event_type)
    VALUES ('T-01', 'O-42', 'evt-1', 'CREATED');

  INSERT INTO order_events
    (tenant_id, order_id, event_id, event_type)
    VALUES ('T-01', 'O-42', 'evt-2', 'PAID');
APPLY BATCH;
~~~

The example assumes the `order_events` table has a primary key matching the queries and identifying each event. Two rows can be in the **same partition** if the partition key is `(tenant_id,order_id)`; the actual schema decides, not the CQL text by itself. `BATCH` does not generate globally unique event IDs the SQL way; you need a primary key and an idempotency contract.

### 12.2. Single Partition vs. Multiple Partitions

~~~text
Case A:
  INSERT partition=(T-01,O-42), clustering=evt-1
  INSERT partition=(T-01,O-42), clustering=evt-2
  → Same partition; more favorable atomic/isolation scope.

Case B:
  INSERT partition=(T-01,O-42), clustering=evt-1
  INSERT partition=(T-01,O-43), clustering=evt-3
  → Different partitions; LOGGED BATCH uses a batchlog,
    but does not turn into SQL snapshot isolation.
~~~

If a business invariant requires a transfer between two partitions such that "no reader ever sees an intermediate state," a Cassandra batch is not the default answer. Consider modeling data by **aggregate/partition**, using LWT for a single partition, or using an eventual workflow with compensation.

## 13. Cassandra Java Driver: `BatchStatement` and Prepared Statements

Example using the **DataStax/Apache Cassandra Java Driver 4.x API**:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

final class CassandraTimelineBatch {
    private final CqlSession session;
    private final PreparedStatement insertEvent;

    CassandraTimelineBatch(CqlSession session) {
        this.session = session;
        this.insertEvent = session.prepare("""
            INSERT INTO order_events (
                tenant_id, order_id, event_id, event_type
            ) VALUES (?, ?, ?, ?)
            """);
    }

    void writeTwoEventsForOneOrder() {
        BoundStatement first = insertEvent.bind(
            "T-01", "O-42", "evt-1", "CREATED");
        BoundStatement second = insertEvent.bind(
            "T-01", "O-42", "evt-2", "PAID");

        BatchStatement batch =
            BatchStatement.builder(DefaultBatchType.LOGGED)
                .addStatement(first)
                .addStatement(second)
                .build();

        session.execute(batch);
    }
}
~~~

In practice, prefer **reusable prepared statements**, validation, bounded batch size, and query design aligned with the partition key. Two event rows use stable full primary keys; writing the same values again can have an idempotent effect under last-write-wins semantics, **but timestamps, TTLs, deletions, and concurrent writers** can make replay nontrivial.

### 13.1. Do Not Use `LOGGED BATCH` for Every Bulk Import

Packing 1,000 writes to **1,000 partitions** into a single logged batch can:

- Subject the coordinator to batchlog, serialization, and network fan-out overhead.
- Increase latency, timeouts, or large-batch warnings.
- Provide no SQL-style isolation and not necessarily improve throughput.

If each record is independent, use **bounded asynchronous individual writes** or reasonable batches within the same partition. Cassandra is designed to handle write throughput via partitioning, not by making every write depend on one giant coordinator batch.

### 13.2. `UNLOGGED BATCH` Is Not Automatically Free

`UNLOGGED` avoids the batchlog yet still incurs serialization, coordinator work, and resource limits. Across many partitions, an error/timeout response can leave **partial writes**. When independent records are needed, tracking by event ID allows per-operation retry better than an ambiguous batch.

### 13.3. Consistency Level Differs from an Atomic Batch

`LOCAL_QUORUM`, `QUORUM`, and write consistency levels determine how many replicas must respond given configuration/topology. They **do not turn a multi-partition `BATCH` into an ACID transaction**, nor do they guarantee all readers see all partitions at the same time. Distinguish **write acknowledgment**, **isolation**, and **which mutations are ultimately applied**.

## 14. Cassandra LWT, Counters, and Timestamp Ordering

### 14.1. LWT Is a CAS Tool, Not a Throughput Batch

To prevent writing a duplicate event by identity within an appropriate scope, Cassandra supports **lightweight transactions** via `IF NOT EXISTS` or `IF <condition>`:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;

final class CassandraReceiptWriter {
    private final CqlSession session;

    CassandraReceiptWriter(CqlSession session) {
        this.session = session;
    }

    boolean createOnce(String tenantId, String eventId) {
        var result = session.execute(
            session.prepare("""
                INSERT INTO event_receipts
                    (tenant_id, event_id, processed)
                VALUES (?, ?, true) IF NOT EXISTS
                """).bind(tenantId, eventId));
        return result.wasApplied();
    }
}
~~~

This is a simple example and can be optimized by preparing in the constructor. `wasApplied() == false` is not a network failure; it may mean **already exists**, requiring payload/command ID inspection. A receipt in Cassandra **does not guarantee that effects in Redis/Neo4j occurred** if those stores are updated after another operation. Place the receipt with **the owner of the effect**.

### 14.2. Counter Updates Are Not Idempotent

~~~sql
BEGIN COUNTER BATCH
  UPDATE product_views SET views = views + 1
    WHERE tenant_id='T-01' AND product_id='P-1';
  UPDATE product_views SET views = views + 1
    WHERE tenant_id='T-01' AND product_id='P-2';
APPLY BATCH;
~~~

If the server processed the batch but the client timed out and retried the entire batch, counters can be incremented again. **`COUNTER BATCH` does not turn increments into exactly-once**; you need an event ledger/aggregation strategy or to accept approximate counts by contract.

### 14.3. Statement Listing Order Is Not Always Business Ordering

Cassandra resolves conflicts via timestamp/write-time semantics. Within a batch, updates can share a timestamp; if multiple statements modify **the same cell** with different values, do not infer that the last statement in the text will "win" like an imperative sequential program. Avoid stuffing multiple conflicting writes for the same key/cell into a batch; use timestamps/versions/conditional operations per contract.

### 14.4. `BATCH` + LWT Has Partition Constraints

Conditional batch operations have their own rules/limits, typically tied to **the same partition**, not "one `IF` freely guarding all partitions." If your need is a cross-partition transfer, do not assume putting everything inside `BEGIN BATCH ... IF` will be supported by the server with the desired semantics.

## 15. Neo4j: `UNWIND` Multiple Rows in One Transaction

Neo4j is a graph database. A single transaction can modify **multiple nodes and relationships** under the database's ACID semantics. `UNWIND` turns a list into rows for Cypher to process in the **same query**, but atomicity comes from **the transaction containing the query**, not the `UNWIND` syntax.

### 15.1. Java Managed Transaction for a Small Group

~~~java
import java.util.List;
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class Neo4jProductImporter {
    private final Driver driver;

    Neo4jProductImporter(Driver driver) {
        this.driver = driver;
    }

    void upsertSmallAtomicGroup(List<Map<String, Object>> rows) {
        try (var session = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            session.executeWriteWithoutResult(tx ->
                tx.run("""
                    UNWIND $rows AS row
                    MERGE (p:Product {
                        tenantId: row.tenantId,
                        sku: row.sku
                    })
                    SET p.title = row.title
                    """, Map.of("rows", rows)).consume()
            );
        }
    }
}
~~~

If a constraint/validation error causes the transaction to roll back, there is no **half-transaction** commit like in bulk independent calls. However, a managed transaction callback can be retried on transient errors; the statement must be idempotent by business key. A unique constraint on `Product(tenantId,sku)` is required to prevent duplicate nodes under concurrent writers.

### 15.2. Creating Endpoints and Relationships in the Same Transaction

~~~cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
MERGE (p:Product {
  tenantId: $tenantId,
  sku: $sku
})
MERGE (c)-[r:INTERESTED_IN]->(p)
SET r.updatedAt = datetime()
~~~

If the same query runs inside one Neo4j transaction, these updates commit/roll back together. However, `MERGE` **does not by itself solve replay increments**: `SET r.views = coalesce(r.views,0)+1` can still increment again. Metadata like `updatedAt` can also change on retry, so revision/identity design is required when idempotency is mandatory.

## 16. Neo4j `CALL { ... } IN TRANSACTIONS`: Chunking to Commit Per Chunk

With millions of rows, keeping one huge transaction can increase memory, locking, and recovery time. Neo4j supports **`CALL { ... } IN TRANSACTIONS`** to split work into sub-transactions with intermediate commits.

~~~cypher
UNWIND $rows AS row
CALL (row) {
  MERGE (p:Product {
    tenantId: row.tenantId,
    sku: row.sku
  })
  SET p.title = row.title
} IN TRANSACTIONS OF 200 ROWS
~~~

**Very important boundary:** if chunk 1 already committed and chunk 2 fails, chunk 1 **may remain intact**. This is batch processing with multiple transactions; it is not all-or-nothing for all of `$rows`.

### 16.1. Only Use in an Implicit/Auto-Commit Transaction

According to the Neo4j Cypher Manual, `CALL { ... } IN TRANSACTIONS` **must not be placed inside an explicit/managed transaction** such as `session.executeWrite(tx -> ...)`. When calling from the Java Driver, run the query in an **implicit transaction** via `session.run(query, params)` and consume the result properly:

~~~java
try (var session = driver.session(
    SessionConfig.forDatabase("neo4j")
)) {
    session.run("""
        UNWIND $rows AS row
        CALL (row) {
          MERGE (p:Product {
            tenantId: row.tenantId,
            sku: row.sku
          })
          SET p.title = row.title
        } IN TRANSACTIONS OF 200 ROWS
        """, Map.of("rows", rows)).consume();
}
~~~

Because `CALL (row)` uses the variable-import syntax of current Cypher versions, check **Neo4j server/driver compatibility** with your specific deployment. Do not copy this query into `executeWriteWithoutResult` and expect it to run; that is an explicit transaction.

### 16.2. Errors and Commits Do Not Automatically Synchronize Across the Entire Job

If the server processes 10 chunks and chunk 8 fails:

~~~text
Chunks 1–7: may already be COMMITTED
Chunk 8: failed / retryable / unknown outcome
Chunks 9–10: not run yet or outcome depends on error policy/concurrency
~~~

Do not use the final exception to erase/lose checkpoints of earlier chunks. With `IN CONCURRENT TRANSACTIONS` in versions that support it, commit order can even be non-deterministic; use per-row stable keys, guards, and status reporting for recovery.

### 16.3. Difference from `UNWIND` in a Single Transaction

| Query | Transaction boundaries | When a chunk/row fails |
|---|---|---|
| `UNWIND $rows ...` inside `executeWrite` | One managed transaction for the entire query | Rolls back that transaction |
| `UNWIND ... CALL {...} IN TRANSACTIONS` | Multiple inner transactions/chunks | Already-committed chunks do not roll back together |
| Multiple `session.executeWrite` in a loop | One transaction per call | Earlier calls may have already committed |

**Choose by semantics:** independent batch imports should use recoverable chunks; a graph invariant requiring atomicity across multiple nodes should keep everything in **one bounded transaction**, or redesign the scope accordingly.

## 17. Neo4j Managed Retries and Effects Excluded from Callbacks

`executeWrite` may **re-run the callback** when the driver receives an eligible transient error. Do not perform side effects outside Neo4j inside the callback:

~~~java
// ANTI-EXAMPLE:
session.executeWrite(tx -> {
    tx.run(cypher, params).consume();
    paymentGateway.charge(orderId); // Could double-charge on callback retry.
    return null;
});
~~~

In production, payment must be handled by the owner service with a provider idempotency key/receipt; Neo4j receives an event after the owner commits to update the graph projection. Even if Neo4j is the authoritative source of a graph invariant, stable business identities and constraints are still needed to avoid incorrect results across retries/concurrent writers.

## 18. DynamoDB: An Additional Example of the Word "Batch"

Although the module focuses on MongoDB/Redis/Cassandra/Neo4j, Amazon DynamoDB also clearly illustrates the difference between **batch I/O** and **transactions**:

| API | Goal | Atomicity |
|---|---|---|
| `BatchGetItem` | Group multiple reads | May return `UnprocessedKeys`; not a cross-item snapshot |
| `BatchWriteItem` | Group puts/deletes | **Not atomic across the batch**; may return `UnprocessedItems` |
| `TransactWriteItems` | One transaction with multiple valid actions | All-or-nothing within DynamoDB transaction scope |
| Conditional `UpdateItem` | One conditional item write | Atomic on the item per the expression |

According to current DynamoDB documentation, `TransactWriteItems` has a limit of **100 actions, 4 MiB total, and same account/Region**; the same item cannot be targeted by two actions in the same transaction. It still does not include Redis or Neo4j.

### 18.1. `BatchWriteItem` Returns Unprocessed Items

~~~java
import java.util.Map;
import java.util.List;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;

final class DynamoBatchWriter {
    private final DynamoDbClient client;

    DynamoBatchWriter(DynamoDbClient client) {
        this.client = client;
    }

    Map<String, List<WriteRequest>> submit(
        String tableName,
        List<WriteRequest> requests
    ) {
        var response = client.batchWriteItem(
            BatchWriteItemRequest.builder()
                .requestItems(Map.of(tableName, requests))
                .build());
        return response.unprocessedItems();
    }
}
~~~

The example assumes `requests` is valid and **within API limits** (`BatchWriteItem` supports at most **25 write requests** per call, and each item has its own size limits). The caller must handle `UnprocessedItems` using **bounded exponential backoff**, rather than retrying the whole succeeded batch or mistakenly ACKing throttled items. Some high-level clients automatically retry certain batch reads, while the Enhanced Client for batch writes may return unprocessed items for the caller to handle.

## 19. There Is No "Transaction Batch" Across MongoDB, Redis, Cassandra, and Neo4j

Suppose the Order Service has this workflow:

~~~text
1. MongoDB: status=PAID
2. Redis: cache order status
3. Cassandra: append OrderPaid timeline
4. Neo4j: MERGE Customer-[:PURCHASED]->Product
~~~

Even if Java dispatches four futures using `CompletableFuture.allOf(...)` or four `Mono`s in `Mono.when(...)`, the databases **do not share a common transaction coordinator**.

~~~mermaid
flowchart TD
    C["Java command OrderPaid"] --> M[("MongoDB authoritative Order")]
    M --> O[("MongoDB outbox, same transaction")]
    O --> E["Outbox relay / broker"]
    E --> R["Redis projector: idempotent set/version"]
    E --> CA["Cassandra projector: stable eventId row"]
    E --> N["Neo4j projector: bound MERGE/version"]
    E --> S["Search projector: stable _id/version"]
    R --> P["Reconciliation / lag metrics"]
    CA --> P
    N --> P
    S --> P
~~~

**The authoritative commit point** of the Order is MongoDB. The remaining stores are **read models** that can catch up after a delay; a failure in Neo4j does not automatically roll back MongoDB `OrderPaid`. If the latest state is needed immediately, the API should query the source owner rather than assuming all projections are updated.

### 19.1. What Does the Transactional Outbox Protect?

When the Order transition and the outbox event are written **in the same MongoDB transaction**, we avoid committing the Order without recording the event **at the source commit step**. However, relay publishing and consumer application can still happen **at least once**, with different ordering/latency across stores. Therefore each projector must have a **stable ID, version guard, and replay behavior**.

### 19.2. Saga Differs from "Rolling Back the Whole Batch"

If a business process spans multiple **owner services** with separate authoritative decisions (e.g., place order → reserve stock → charge payment), use orchestration/choreography/sagas or a workflow with durable state and **compensating actions**.

A compensation such as "refund" is **a new audited business action**, not a perfect undo of an externally confirmed transaction. Do not write catch blocks that issue arbitrary `DELETE` commands to simulate rollback across four stores.

### 19.3. A `CompletableFuture` Chain Is Not a Transaction

~~~java
var redisFuture = updateRedisAsync();
var cassandraFuture = updateCassandraAsync();
var neo4jFuture = updateNeo4jAsync();

CompletableFuture.allOf(
    redisFuture, cassandraFuture, neo4jFuture
).join();
~~~

`updateRedisAsync` and the other two methods are illustrative pseudo APIs; here **all three operations may already have started before `allOf`**. If one future fails, the others may have **already committed**. `allOf` is only a completion wait/combinator, with no multi-database commit/rollback.

## 20. Idempotency: Reducing Call Count Does Not Solve Replay

A batch can be re-sent because of:

- Client/gateway timeout and retry.
- Broker redelivery after consumer crash before ACK.
- Worker restart after writing some items but before checkpointing.
- Driver retry/transient failure.
- Reactive `retry`/`repeat` operators creating a new subscription.
- Admin re-running an import with the same file.

Therefore, give every operation a **durable identity** independent of execution count:

~~~json
{
  "batchId": "catalog-import-2026-11-29",
  "operationId": "import-product-T-01-BOOK-01-v8",
  "tenantId": "T-01",
  "aggregateId": "BOOK-01",
  "sourceVersion": 8,
  "operationType": "UPSERT_PRODUCT",
  "payloadChecksum": "sha256:canonical-data"
}
~~~

`payloadChecksum` here is an illustrative placeholder for an actual hash computed from a canonicalized payload; do not treat that string as a verified checksum. Distinguish **same `operationId` and same payload** from **same ID with different payload**.

### 20.1. Replay Table by Operation Type

| Operation | When is replay safe? | Risk |
|---|---|---|
| Set state by key + expected `sourceVersion` | Guard and payload consistency exist | Event v7 overwrites v8 backward without a guard |
| MongoDB insert with stable `_id` | Duplicate is reconciled for exact content | Duplicate with different payload must report conflict |
| Redis `INCR` | Atomic dedup/receipt or recompute from source | Double increment |
| Cassandra `INSERT` with full key | Idempotent per schema/timestamp/TTL contract | Timestamp conflicts; counters are not idempotent |
| Cassandra LWT `IF NOT EXISTS` | Check `wasApplied` and stored payload | Not-applied is not necessarily an error |
| Neo4j `MERGE` immutable key | Unique constraints, proper scope | `ON MATCH SET count+1` still repeats side effects |
| Search index with external version | Stable document ID and version | Delete resurrection / payload change at same version |
| External payment API | Provider idempotency key/receipt | Double charge |

### 20.2. Receipt Must Be Written in the Same Atomic Scope as the Effect

If a worker writes receipt `processed:event42` before performing the side effect and crashes, it can **mark as processed without the effect occurring**. If it writes the receipt after the effect in a separate request, a crash can duplicate the effect.

**Principle:** wherever possible, receipt and effect must share one atomic operation/transaction (MongoDB same transaction, fully pre-validated Redis Lua, Neo4j same transaction, Cassandra LWT in valid scope). When impossible, use **idempotent effects from the authoritative source and reconciliation**.

## 21. Checkpointing: Knowing Exactly Where to Resume From

A batch job should have two levels of progress:

1. **Batch-level:** `jobId`, phase, input snapshot/watermark, total, `startedAt`, `lastHeartbeat`, desired `schemaVersion`.
2. **Operation-level:** `operationId`, business key, `sourceVersion`, attempt, outcome, error category, `confirmedAt`.

Example:

~~~json
{
  "jobId": "rebuild-2026-11-29-01",
  "phase": "APPLYING",
  "nextInputOffset": 2400,
  "completed": 2392,
  "pendingRetry": 5,
  "quarantined": 3,
  "unknownOutcomes": 0
}
~~~

A global cursor is only safe if operations before the cursor have been **ACKed/reconciled** and input ordering has not changed. With unordered bulk/parallel writes, **the highest offset seen** does not equate to "every item before the offset is complete."

### 21.1. Range and Frontier Checkpointing

When processing operations `100–199` in parallel, if item 150 fails while item 199 succeeds, do not save `next=200` and forget 150. Use:

- **Contiguous committed frontier**: highest offset for which all preceding items are confirmed.
- **Sparse outcome ledger**: specific items beyond the frontier that succeeded/failed.
- **Pending retry queue**: IDs that need to run again.

Depending on the job, a durable broker with per-message ACK or a database progress table can serve this role; clarify owner/lifetime.

### 21.2. Source Snapshot Must Be Stable or Watermarked

If an import is generated from a changing query, retrying offset 1200 can read **a different record** if sort/pagination is unstable. Use stable key order, a source snapshot/change log, resume tokens, watermarks, or a versioned input manifest. **Do not rely on unstable offset pagination** and call it at-least-once recovery.

## 22. A Java Worker Design with Bounded Chunks

Split data into bounded chunks to limit memory and failure blast radius, but **do not equate a chunk with a transaction**:

~~~java
import java.util.List;

record Operation(
    String operationId,
    String businessKey,
    long sourceVersion
) {}

interface BatchSink {
    void submitIndependentChunk(List<Operation> chunk);
}

final class BoundedBatchJob {
    private final BatchSink sink;

    BoundedBatchJob(BatchSink sink) {
        this.sink = sink;
    }

    void run(List<Operation> operations, int chunkSize) {
        if (chunkSize < 1 || chunkSize > 1000) {
            throw new IllegalArgumentException("Invalid chunk size");
        }

        for (int start = 0; start < operations.size();
             start += chunkSize) {
            int end = Math.min(operations.size(), start + chunkSize);
            List<Operation> chunk =
                List.copyOf(operations.subList(start, end));
            sink.submitIndependentChunk(chunk);
            // Adapter must record per-item outcomes/checkpoints.
        }
    }
}
~~~

This is a **sequential processing skeleton**, without implementing `BatchSink`/durable checkpoints, and is not a transaction. If `submitIndependentChunk` fails after partial success, **do not blindly rerun the whole chunk**: the adapter must return/record per-operation outcomes so the caller can recover. For large datasets, use a streaming paged iterator/reader rather than passing everything in a `List`.

### 22.1. Choosing Batch Size by Cost, Not Intuition

An approximate model:

\[
T_{\text{total}} \approx
N_{\text{batches}}\times T_{\text{fixed-overhead}}
+N_{\text{items}}\times T_{\text{per-item}}
+T_{\text{contention/retries}}
\]

Reducing the number of batches can reduce round trips, yet large batches increase bytes, queueing, memory, lock duration, timeouts, and reconciliation scope. Measure throughput and **p95/p99 latency**, error rate, and server load—not just "how fast a single batch finishes."

### 22.2. Limits Vary by Store

Do not copy the same `chunkSize=1000` to every driver. MongoDB has command/batch/size limits and the driver may auto-split; Redis pipelines have reply buffers; Cassandra logged batches incur coordinator/batchlog penalties; Neo4j transactions involve locks/memory; DynamoDB `BatchWriteItem` allows at most 25 requests per call.

## 23. Reactive/Async Batching Does Not Create New Atomicity

With Spring WebFlux and Reactor, multiple operations can be processed via `Flux.flatMap`. However, `flatMap` creates multiple subscriptions and can execute concurrently; it is **not a transaction coordinator**.

### 23.1. A Pipeline Returning Per-Operation Outcomes

~~~java
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

enum WriteState {
    APPLIED, ALREADY_APPLIED, CONFLICT,
    RETRYABLE_FAILURE, PERMANENT_FAILURE, UNKNOWN_OUTCOME
}

record ItemOutcome(
    String operationId,
    WriteState state,
    String reasonCode
) {}

interface ReactiveBatchSink {
    Mono<ItemOutcome> apply(Operation operation);
    ItemOutcome classify(Operation operation, Throwable failure);
}

final class ReactiveBatchWorker {
    private final ReactiveBatchSink sink;

    ReactiveBatchWorker(ReactiveBatchSink sink) {
        this.sink = sink;
    }

    Mono<List<ItemOutcome>> applyIndependently(
        List<Operation> operations
    ) {
        return Flux.fromIterable(operations)
            .flatMap(operation ->
                Mono.defer(() -> sink.apply(operation))
                    .onErrorResume(error -> Mono.just(
                        sink.classify(operation, error))),
                8)
            .collectList();
    }
}
~~~

Each item becomes an `ItemOutcome`, even on error. `flatMap(...,8)` bounds concurrency **within one subscription**; results may arrive **out of input order**. Callers must match results by `operationId`, not output list index. `collectList` fits small examples, **not millions of records**; in real jobs, persist each outcome to a durable sink and release memory.

### 23.2. One Subscription Does Not Equal One DB Call

If a caller subscribes twice to `applyIndependently(operations)`, cold sources can **rerun all operations**. So can `retryWhen` and broker redeliveries. Generate operation IDs at the command/event boundary; do not generate a fresh identity inside `Mono.defer` and expect duplicate prevention.

### 23.3. `onErrorContinue` Can Hide Failing Items

Do not use `onErrorContinue` to swallow arbitrary exceptions when business auditing requires completeness. If it silently drops an item, the batch may report success while missing records. **Convert errors into identified outcomes** and handle DLQ/retries per policy. Do not attach a blind `retryWhen` on an outer `Flux`, as it can **resubscribe to many already-succeeded operations**.

### 23.4. Per-Subscription Concurrency Differs from Global Capacity

If 100 HTTP requests each use `flatMap(...,8)`, the instance can generate hundreds of concurrent DB requests. Enforce admission control/pool/driver throttling, per-tenant quotas, per-store max in-flight limits, and an overall deadline; do not treat the number 8 as a global limit.

## 24. Ordering: A Batch Containing Multiple Versions of the Same Aggregate

Suppose:

~~~text
Op A: Order O-42 version=7 status=PENDING
Op B: Order O-42 version=8 status=PAID
Op C: Order O-43 version=2 status=CANCELLED
~~~

If A/B run in an unordered bulk or on two parallel workers, version 7 can complete **after** version 8. **Correct order in a Java `List` does not guarantee server execution order.**

### 24.1. Ways to Handle This

- **Per-aggregate serialization:** route events for the same `(tenantId,orderId)` through the same partition/actor or process them sequentially, while different aggregates run in parallel.
- **Server-side version guard:** apply `incomingVersion` only if newer than `currentVersion`.
- **Stable receipt/checksum:** replays with the same version/payload are recognized; same version with different payload is treated as a conflict.
- **Reconciliation:** when a projection misses an event, load the canonical snapshot/version from the source and repair with an idempotent command.

Do not use only the indexer JVM's timestamp as a version, since clock skew and network delay can reorder arriving events.

### 24.2. MongoDB Conditional Projection Update

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

final class VersionedOrderProjection {
    private final MongoCollection<Document> target;

    VersionedOrderProjection(MongoCollection<Document> target) {
        this.target = target;
    }

    boolean applyNewer(
        String orderId, long incomingVersion, String status
    ) {
        var guard = Filters.and(
            Filters.eq("_id", orderId),
            Filters.lt("sourceVersion", incomingVersion));

        var change = Updates.combine(
            Updates.set("status", status),
            Updates.set("sourceVersion", incomingVersion));

        return target.updateOne(guard, change)
            .getModifiedCount() == 1;
    }
}
~~~

This code assumes the projection item **already exists and `sourceVersion` is a Number**, and does not handle missing fields/initial creation. With upsert, you must separately design **unique keys, initial version, concurrent creation, and duplicate conflicts**. If `modifiedCount=0`, it could be stale/equal/missing; do not return `NOT_FOUND` or `ALREADY_APPLIED` without reading to verify.

### 24.3. Ordering in Cassandra and Neo4j

Cassandra last-write-wins/timestamp semantics mean statements modifying the same cell do not necessarily give "the last statement in the batch text wins." Neo4j `IN CONCURRENT TRANSACTIONS` cannot be used for chunks with ordering dependencies. Regardless of store, maintain **one source definition of version**, rather than letting each consumer infer it from completion time.

## 25. Errors and Unknown Outcomes: Per-Operation Retry Rules

| Signal | Classification | How to retry? |
|---|---|---|
| Network timeout before confirmed send | Client/infrastructure error | May retry if operation is idempotent; determine status if send may have happened |
| Timeout after write was sent | `UNKNOWN_OUTCOME` | Reconcile by ID/version/receipt first |
| MongoDB duplicate key | `CONDITION_NOT_MET` or conflict | Read payload; do not retry identically forever |
| MongoDB transient transaction error | Retry transaction per driver policy | Callback must have no external side effects |
| Redis `WRONGTYPE` in `EXEC` | Command runtime error | Inspect all replies; do not assume rollback |
| Redis pipeline connection failure | Some commands may have executed | Reconcile per key/operation |
| Cassandra write timeout | Some replicas/mutations may have received it | Do not blindly retry counters; understand consistency level |
| Cassandra LWT `wasApplied=false` | Condition not met | Classify already exists/stale/conflict |
| Neo4j constraint violation | Conflict/invalid model | Fix data/identity; do not retry as transient |
| Neo4j transient error | May retry managed callback | Do not execute side effects outside the transaction |
| DynamoDB `UnprocessedItems` | Unprocessed per response | Retry only that subset with backoff/jitter |
| Authorization/validation | `PERMANENT_FAILURE` | Quarantine/alert; avoid retry storm |

### 25.1. Three Boundaries to Log Separately

1. **Was the request sent?** A Java driver may not have initiated I/O if a publisher was never subscribed to; an async future may begin immediately upon invocation.
2. **Did the server commit?** Was there a response/receipt/verified read, or only a connection reset?
3. **Did the business effect occur exactly once?** Are there `eventId`/`commandId` and atomic receipt/version checks?

Do not use "the SDK method threw an exception" as proof of "nothing happened in the database."

### 25.2. Retry Budget Must Account for Driver Retries

If the application retries each item 3 times, the driver also has internal retries, and the entire batch is redelivered by the broker, the number of network attempts can be much higher. Establish **one overall deadline**, max attempts, exponential backoff with jitter, admission control, and an appropriate circuit breaker. Avoid retrying the outer batch when only a few items failed.

### 25.3. One Failed Operation Does Not Automatically Fail the Whole Job

For independent product imports, the job can finish in **COMPLETED_WITH_ERRORS**, emitting a report of 997 successes and 3 quarantined records. For a money transfer requiring an in-transaction invariant, a single item condition failure may force **aborting the whole transaction**. The decision depends on **business requirements**, not on what the exception class is named.

## 26. Performance: Optimal Batch Size Is a Range, Not the Maximum

Batching generally reduces network round trips, yet multiple thresholds apply:

- **RTT:** small requests with high network latency can benefit from pipelining/bulk.
- **CPU/serialization:** building a command with 100,000 items consumes heap/GC.
- **DB concurrency:** large batches concentrate load on one coordinator/partition/shard.
- **Locks/transaction time:** giant transactions increase contention and rollback cost.
- **Response size:** holding many results/replies increases client/server memory.
- **Retries:** a large timed-out batch increases the number of operations to reconcile.
- **SLO:** higher throughput does not mean p99 for other requests remains good.

### 26.1. Controlled Benchmarking

Test multiple batch sizes (e.g., 25, 100, 250, 500) on a **representative dataset** rather than assuming the optimum upfront. For each configuration measure:

| Metric | Question |
|---|---|
| `items/sec` | End-to-end throughput including failures/retries |
| `p50/p95/p99` | How batch and other requests are affected |
| `server CPU/IO/lock waits` | Whether overload is induced |
| `network bytes/RTT` | Whether round-trip overhead is reduced |
| `GC/heap` | Whether too many inputs/results are retained |
| `retry rate` | Whether large size triggers timeouts/retry storms |
| `partial failure rate` | Whether per-item mapping/constraint failures recover cleanly |
| `projection lag` | Whether batch ingestion slows down read models |

**Do not attach raw `orderId`/`eventId`/PII as metric labels.** Track `store`, `operation`, `batchSizeBucket`, `outcome`, and `tenantTier` with bounded cardinality.

### 26.2. Large Batch Warnings Must Be Handled Per Store

A Cassandra batchlog warning differs from a Redis reply buffer, MongoDB document/command size, or Neo4j transaction memory. Do not create a single `maxBatchSize` config and reuse it across all adapters; each store needs its own **limits on item count, bytes, duration, and concurrency**.

## 27. Observability and Runbook When Record Counts Do Not Match

Recommended metrics:

| Metric | Meaning |
|---|---|
| `batch_jobs_started_total` | Number of jobs started |
| `batch_operations_attempted_total` | Number of logical operations attempted |
| `batch_operations_applied_total` | Confirmed effects |
| `batch_operations_already_applied_total` | Reconciled replays |
| `batch_operations_retried_total` | Retry attempts |
| `batch_operations_unknown_outcome_total` | Undetermined commit outcomes |
| `batch_operations_quarantined_total` | Permanent failures |
| `batch_inflight_items` | Current load per store |
| `batch_oldest_pending_age_seconds` | Retry/backlog lag |
| `batch_checkpoint_frontier_offset` | Contiguous confirmed progress |
| `batch_reconciliation_mismatches_total` | Missing/stale/extra effects |

These names are **recommended application metrics**, not claims that drivers expose all of them out of the box.

### 27.1. Runbook: "10,000 Inputs, 9,997 Results"

~~~mermaid
flowchart TD
    A["Output count less than input"] --> B{"Did input have duplicate IDs / filtered rows?"}
    B -- "Yes" --> C["Verify expected unique identities"]
    B -- "No" --> D{"Were bulk responses / per-item errors read?"}
    D -- "No" --> E["Inspect audit log, checkpoint, DLQ"]
    D -- "Yes" --> F{"Are there UNKNOWN_OUTCOME or unprocessed items?"}
    F -- "Yes" --> G["Reconcile by stable key/version"]
    F -- "No" --> H{"Are there stale versions / tombstones / TTL?"}
    H -- "Yes" --> I["Compare source ownership and ordering contract"]
    H -- "No" --> J["Check query/read consistency, mapping, partition"]
    C --> K["Fix data/transform if needed"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

Reading counts **is not enough**: 9,997 records could be correct if the input had three duplicates, or it could be missing three valid rows or contain three different orphan rows. Compare **canonical IDs + `sourceVersion` + checksum** and transaction/broker outcomes when needed.

### 27.2. Do Not Automatically Delete Everything and Rerun

A full reset can delete newly user-created data, break TTL/retention, or resurrect deleted records. If the target store is a projection, rebuild from **source snapshot + change log + watermark** with controlled cutover; if it is the source owner, use domain-based repair rather than treating a job restart as a rollback.

## 28. Testing: Proving Atomic Boundaries and Partial Success Behavior

Unit tests only prove the code chose an API; to know how the driver/server actually handles commit/rollback, integration tests with the **matching store version and topology** are required. No tests were run while writing this lesson.

### 28.1. MongoDB Unordered Bulk Can Partially Succeed

~~~java
import java.util.List;
import java.util.UUID;
import com.mongodb.MongoBulkWriteException;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import org.bson.Document;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class MongoBulkPartialSuccessIT {
    private MongoCollection<Document> collection; // Test fixture.

    @Test
    void unorderedBulkDoesNotRollBackOtherInserts() {
        String id = "test-bulk-" + UUID.randomUUID();
        var first = new Document("_id", id + "-A");
        var duplicate = new Document("_id", id + "-A");
        var third = new Document("_id", id + "-C");

        try {
            assertThrows(MongoBulkWriteException.class, () ->
                collection.bulkWrite(List.of(
                    new InsertOneModel<>(first),
                    new InsertOneModel<>(duplicate),
                    new InsertOneModel<>(third)
                ), new BulkWriteOptions().ordered(false))
            );
            assertNotNull(collection.find(
                new Document("_id", id + "-A")).first());
            assertNotNull(collection.find(
                new Document("_id", id + "-C")).first());
        } finally {
            collection.deleteOne(new Document("_id", id + "-A"));
            collection.deleteOne(new Document("_id", id + "-C"));
        }
    }
}
~~~

**Test skeleton:** inject `MongoCollection` with proper read/write concerns, unique index on `_id`, and an isolated test database. With unordered bulk on a healthy deployment, inserts A and C can succeed even though B is a duplicate; this test illustrates **no whole-batch rollback**. If the network drops or the cluster fails, that assertion cannot be used to guarantee every write completed; test unknown-outcome scenarios separately.

### 28.2. Minimum Integration Matrix

| Store / case | How to trigger failure | Expected |
|---|---|---|
| MongoDB ordered bulk | Duplicate at op #3 | Writes before #3 may remain; ops after do not run per ordered contract |
| MongoDB unordered bulk | Duplicate at op #3 | Other writes may proceed; must read per-item errors |
| MongoDB conditional `updateOne` | Two writers reserve same stock | No oversell thanks to server guard |
| MongoDB transaction | Outbox insert fails | Both Order update and outbox abort in transaction |
| MongoDB transaction ACK lost | Induce timeout after commit | Outcome not assumed rolled back; reconcile |
| Redis pipeline | `WRONGTYPE` between `SET`/`INCR` | Other commands may still apply |
| Redis `MULTI/EXEC` | Runtime `WRONGTYPE` | Other commands in `EXEC` may still execute |
| Redis `WATCH` | Another client modifies key before `EXEC` | Transaction aborts, caller re-reads |
| Redis Lua | Two workers with same `eventId` | One new effect; replay with same checksum recognized |
| Redis Lua error after mutation | Intentional error in test sandbox | Prior mutation does not roll back automatically |
| Cassandra `LOGGED` batch | Coordinator failure mid-mutations | Observe eventual-completion recovery; do not infer cross-partition isolation |
| Cassandra `UNLOGGED` multi-partition | Failure injection | Partial writes may appear |
| Cassandra `COUNTER` batch | Retry after timeout | Counter may over-increment; dedup required |
| Cassandra LWT | Two `IF NOT EXISTS` on same key | One `wasApplied=true`, the other false |
| Neo4j `UNWIND` in 1 tx | Unique constraint failure | Entire transaction rolls back |
| Neo4j `CALL IN TRANSACTIONS` | Error in later chunk | Prior chunks may already be committed |
| Neo4j managed tx retry | Transient exception | Does not multiply external side effects |
| DynamoDB `BatchWriteItem` | Throttle some items | `UnprocessedItems` present, must retry separately |
| Cross-store | MongoDB commits, Neo4j down | Order still commits; projection backlog grows |
| Outbox redelivery | Crash after projector commit before ACK | Replay does not duplicate business effect |
| Unordered job checkpoint | Item 150 fails, 199 succeeds | Frontier does not jump past 150 and lose it |
| Mixed source versions | v8 completes before v7 | Projection does not regress state |

### 28.3. Designing Safe Failure-Injection Tests

Do not use production databases for delete/timeout/network-partition tests. Each test needs an isolated namespace/test database, unique identifiers, and clear teardown; verify **actual state** after failure rather than just asserting exception class. For post-commit timeouts, a test proxy/lossy network in a sandbox can be used; **this test exercises reconciliation**, not guessing server mutation counts from a connection reset.

### 28.4. Large Batch Tests Must Have Bounds

Test p95/p99, throughput, heap, and retries across multiple batch sizes; if tests use 10 rows while production sends 50,000 rows across many partitions, coordinator pressure, spool memory, hot partitions, and consumer lag remain unmeasured. A passing ACID test on single-node Neo4j does not prove parallel execution or cluster failover behavior.

## 29. Applied Exercises: Choosing Batch vs. Atomic Change

**Context:** Java Commerce Platform has MongoDB holding Orders and outbox, Redis for cache/tracking, Cassandra for timeline, and Neo4j for graph. The implementation team wants to "optimize with batches" to import 100,000 orders, update payment statuses, and build read models.

### Exercise A — Independent Catalog Import

There are 1,000 products, each with a unique `tenantId + sku`. Record 42 fails schema validation and record 81 has a duplicate `sku` with a different payload.

**Task:** choose ordered/unordered MongoDB bulk; design stable `_id`, per-operation results, DLQ, retry, and checkpoint. Should the remaining 998 records be rolled back?

### Exercise B — Reserve Stock

MongoDB document:

~~~json
{
  "_id": "BOOK-01",
  "available": 5,
  "reserved": 0
}
~~~

Two concurrent Java requests each reserve 4. **Task:** write a conditional `updateOne` updating both fields atomically; explain why `get` then `inc` in two calls is insufficient and why retrying the same order after a lost ACK needs a receipt.

### Exercise C — Redis Pipeline vs. `MULTI/EXEC`

A pipeline sends `SET cache:A`, `INCR counter`, `SET cache:B`. The `counter` key currently holds an unparseable String. **Task:** state possible outcomes with pipeline, with `MULTI/EXEC`, and with a pre-validated Lua script. Does any mechanism automatically roll back all runtime errors?

### Exercise D — Cassandra Multi-Partition Batch

A job writes 20 events for 20 Orders in different partitions and wants to use `BEGIN LOGGED BATCH` to be "faster than 20 requests." **Task:** analyze coordinator/batchlog overhead, atomic eventual completion, isolation, write consistency, and the option of bounded async individual writes.

### Exercise E — Cassandra Counter

A worker incremented `views` twice due to timeout/retry. **Task:** explain why `COUNTER BATCH` does not solve idempotency, and choose an event receipt/source aggregate to rebuild the count.

### Exercise F — Neo4j Import

One graph import uses `UNWIND $rows AS row MERGE ...` inside `executeWrite` for 2,000 records. Another uses `CALL (row) { MERGE ... } IN TRANSACTIONS OF 200 ROWS`. **Task:** distinguish commit boundaries, failure at row 1,501, how to resume, and why the second form is not placed inside a managed transaction.

### Exercise G — Order and Outbox

Order Service currently does:

~~~text
MongoDB.update Order -> return OK
MongoDB.insert Outbox -> publish event
~~~

If the JVM crashes between the two steps, what happens? Rewrite using a MongoDB transaction so the Order update and outbox commit together; explain why Redis/Cassandra/Neo4j still need idempotent consumers.

### Exercise H — A Java API Calling Four Stores Concurrently

A developer writes `CompletableFuture.allOf(redis, cassandra, neo4j, search)`. If Neo4j fails while Redis and Cassandra succeed, can the API roll back? **Task:** design source ownership, compensation if domain requires, projection progress, error mapping, and reconciliation.

### Exercise I — Checkpointing After Unordered Execution

Input offsets 100–199 are processed in parallel; offset 150 fails, offsets 151–199 succeed. **Task:** define contiguous frontier and sparse outcome ledger; if `lastProcessedOffset=199` is saved, what is lost on restart?

### Exercise J — Partial Failure Testing

Design an integration test proving MongoDB unordered bulk is not all-or-nothing, a test showing Redis `EXEC` runtime error does not roll back all commands, and a test showing Neo4j `CALL ... IN TRANSACTIONS` keeps prior chunks. Can tests run in production?

### Exercise K — Security and Load Limits

A batch API receives 100,000 records from a user and each record has a `tenantId`. **Task:** design per-tenant authorization, size/byte limits, admission control, pre-I/O validation, PII-free logging, and elimination of command injection via parameterized queries. If one item belongs to an unauthorized tenant, should the other items be written?

### Exercise L — Reading Data Immediately After a Batch

The MongoDB source has committed 10 Orders, while Redis and Neo4j projections only have 8 so far. **Task:** what consistency should `GET /orders/{id}` and search/graph reads advertise? Why does increasing batch size not make all projections commit simultaneously?

## 30. Solutions and Decisions by Requirement

| Exercise | Core answer |
|---|---|
| A | Unordered bulk for independent operations; report and classify 2 failures, do not fake a rollback |
| B | Single-document conditional update; event/order receipt prevents duplicate retry effects |
| C | Pipeline is not atomic; `MULTI` does not roll back runtime errors; Lua pre-validates before writes yet also does not auto-undo errors |
| D | `LOGGED BATCH` uses batchlog, is not a cross-partition throughput hack, and does not provide SQL isolation |
| E | Counter increments are not idempotent; deduplicate events or use a source aggregate |
| F | `UNWIND` in 1 tx is all-or-nothing per tx; `CALL IN TRANSACTIONS` commits chunks and needs checkpoints |
| G | MongoDB Order + outbox in the same transaction; projectors follow at-least-once/idempotency |
| H | `allOf` only awaits futures; need saga/outbox/projection contract, no 4-store rollback |
| I | Frontier must not pass missing item; store sparse outcomes for later items |
| J | Test in sandbox with data isolation, verify DB state after errors; do not disrupt production |
| K | Validate/authorize every row before sending; partial vs reject-all policy is set by business contract, never execute unauthorized records |
| L | Exact detail reads owner; read models are eventual with a lag/version contract |

### 30.1. Quick Tool Selection Table

| Goal | Use | Do not substitute with |
|---|---|---|
| Low RTT for 100 independent Redis `SET`s | Redis pipeline | `MULTI` just because of the word batch |
| Redis check-and-update across keys in same slot | Lua or `WATCH/MULTI` in proper scope | Plain pipeline |
| MongoDB insert many independent products | `bulkWrite` with per-item outcomes | Giant transaction when no cross-doc invariant exists |
| MongoDB Order and outbox commit together | Multi-document transaction | Two separate requests |
| Cassandra mutations in same partition | Partition-appropriate batch/statements, check semantics | Multi-partition batch to boost throughput |
| Cassandra conditional create | LWT `IF NOT EXISTS` | Unlogged batch as CAS |
| Small Neo4j graph invariant | Single `executeWrite` transaction | Chunked `CALL IN TRANSACTIONS` |
| Large resumable Neo4j backfill | Chunk transactions + checkpoints | One unbounded transaction |
| Multiple stores in one business flow | Source owner + outbox/saga/reconciliation | `CompletableFuture.allOf` as a transaction |

### 30.2. Three Code Review Questions

1. **Scope:** What atomicity scope is required and does the datastore guarantee that exact scope?
2. **Failure:** When the *k*-th item fails or an ACK is lost, do we know which items were applied?
3. **Replay:** If the whole batch or a single operation runs again, does the business state remain valid?

If these cannot be answered, shrinking the batch size will not fix correctness; fix the write/identity/checkpoint contract first.

## 31. Production Checklist for Batch Operations

1. **Business scope:** Are every invariant and the smallest required atomic unit explicitly identified?
2. **Ownership:** Is the authoritative source store known for each entity?
3. **Batch purpose:** Are operations grouped for throughput/RTT, or do they require all-or-nothing commit?
4. **API semantics:** Have `bulkWrite`, pipelines, `BATCH`, and transactions been verified against docs for the deployed version?
5. **Atomic boundary:** Do you know where the transaction starts/ends and what lies outside it?
6. **Isolation:** Do you know whether readers can observe intermediate states across partitions/documents/chunks?
7. **Ordering:** Could dependent operations be reordered by unordered/parallel execution?
8. **Stable identity:** Does each operation have an `operationId`/`eventId` and business key stable across retries?
9. **Source version:** Is there a guard preventing stale events from overwriting newer state?
10. **Payload conflict:** Is same-ID-different-payload distinguished from already-applied?
11. **Partial success:** Does the API/worker return/persist per-item outcomes instead of a single boolean?
12. **Unknown outcome:** Are post-write timeouts routed to reconciliation rather than assumed rolled back?
13. **MongoDB bulk:** Are ordered/unordered chosen properly and partial error indexes/confirmations handled?
14. **MongoDB document:** Do single-document invariants use server-side conditions and atomic updates where appropriate?
15. **MongoDB transaction:** Are Order/outbox in the same session transaction, with no external side effects in the callback?
16. **Redis pipeline:** Are replies consumed and per-command errors inspected?
17. **Redis `MULTI`:** Is it understood that runtime errors do not roll back already-applied commands?
18. **Redis Lua:** Are preconditions validated before writes, keys placed in the same slot on Redis Cluster, and script CPU bounded?
19. **Redis receipts:** Do TTL/retention match the replay window so traces are not deleted too early?
20. **Cassandra `BATCH`:** Are logged/unlogged/counter modes, partition scope, and coordinator overhead understood?
21. **Cassandra LWT:** Is `IF` used when CAS is needed, and `wasApplied=false` handled properly?
22. **Cassandra counter:** Are blind retries of increments avoided after unknown outcomes?
23. **Neo4j transaction:** Are the different boundaries of `UNWIND` in managed tx vs. chunked `CALL IN TRANSACTIONS` understood?
24. **Neo4j identity:** Are unique constraints, stable node/relationship keys, and `sourceVersion` guards in place?
25. **Neo4j managed retry:** Does the callback avoid charging money/sending email/writing to Redis?
26. **DynamoDB:** Are `BatchWriteItem` unprocessed items retried selectively and not confused with `TransactWriteItems`?
27. **Cross-store:** Is source + outbox/CDC/broker/projectors or saga explicitly designed?
28. **ACK policy:** Are events ACKed only after effects are safely confirmed/already-applied per contract?
29. **Checkpoint:** Are a contiguous frontier and sparse outcome ledger used for parallel/unordered execution?
30. **Restart:** Can the job resume without skipping unconfirmed items or duplicating side effects?
31. **Input snapshot:** Is pagination/cursor/watermark stable enough during backfill?
32. **Size limits:** Are max items, bytes, duration, and in-flight limits configured per store?
33. **Backpressure:** Does the client/reactive pipeline avoid flooding the DB with unbounded operations?
34. **Timeout/retries:** Have overall deadline, bounded backoff/jitter, and driver retry budgets been accounted for?
35. **Errors:** Are transient, validation, auth, conflict, partial success, and unknown outcomes kept distinct?
36. **Security:** Is tenant authorization checked before sending batches, using parameterized queries and PII redaction?
37. **Observability:** Are logical ops, attempts, confirmed effects, quarantine, retries, lag, and p99 measured?
38. **Integration tests:** Are partial success, transaction rollback, timeout after commit, retries, and mid-checkpoint crashes actually tested?
39. **Reconciliation:** Is there a path to verify canonical key/version/checksum after failure?
40. **Rollback/repair:** Is there a safe recovery plan that avoids deleting new data or replaying stale events?

## 32. Key Takeaways

**"Multiple operations in a batch" and "an atomic change" are two distinct concepts.** Batching/pipelining typically optimizes transport or execution cost; an atomic operation/transaction defines an **all-or-nothing scope**. A single Java call can hold many independent operations; conversely, an invariant can be protected by **one single atomic command on an aggregate**.

With **MongoDB**, `bulkWrite` can partially succeed; single-document updates can be atomic, while multi-document transactions provide the appropriate commit/rollback scope. With **Redis**, pipelining is not a transaction; `MULTI/EXEC` prevents interleaving but does not roll back runtime errors; Lua is atomic per execution yet also does not undo errors after a mutation. With **Cassandra**, `LOGGED BATCH` provides batchlog recovery rather than cross-partition SQL isolation, while `UNLOGGED` and `COUNTER` have their own limits. With **Neo4j**, `UNWIND` in one transaction shares a rollback scope, whereas `CALL { ... } IN TRANSACTIONS` commits per chunk.

When data spans **MongoDB, Redis, Cassandra, and Neo4j**, there is no single batch command that commits them all together. Identify the **source owner**, write an **outbox** in the source transaction, process downstream via **at-least-once + idempotent effects**, and maintain **operation IDs, source versions, checkpoints, and reconciliation**.

A reliable batch worker must answer three questions: **where does the true atomic boundary lie, which items committed when an error occurred, and what happens if an operation executes again?** That is the foundation for increasing throughput without sacrificing correctness.

### Official References for Version Verification

- [MongoDB Java Sync Driver — Bulk Write Operations](https://www.mongodb.com/docs/drivers/java/sync/current/crud/bulk/)
- [MongoDB Manual — Atomicity and Transactions](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/)
- [MongoDB Manual — Transactions](https://www.mongodb.com/docs/manual/core/transactions/)
- [Redis — Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis — Transactions, MULTI/EXEC/WATCH](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis — Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Apache Cassandra — CQL Data Manipulation and BATCH](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [DataStax Java Driver 4.x — Batch Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/batch/)
- [Apache Cassandra Java Driver — Asynchronous Programming](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/)
- [Neo4j Java Driver — Run your own transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Cypher Manual — CALL subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/)
- [AWS DynamoDB — Batch operations and unprocessed items](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Programming.Errors.html)
- [AWS DynamoDB — Transaction APIs](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html)
