# Executing Ordered or Unordered Batches Based on Store Capabilities

## 1. Problem: Same 1,000 Operations, Two Execution Modes Yield Different Outcomes

A Java service syncs 1,000 orders from a source system into MongoDB. The dataset contains one order with a duplicate unique key, while all others are completely valid. If the system uses an **ordered bulk**, the error at row 17 may leave subsequent rows unattempted. If it uses an **unordered bulk**, the store can continue executing the remaining rows, yet completion order cannot be relied upon as a business guarantee.

Another example: the system must deduct inventory **before** marking an order `SHIPPED`. Placing two dependent operations inside an "unordered" batch can produce an invalid state. Conversely, forcing all independent operations to run sequentially on a single thread needlessly degrades throughput.

What matters is not choosing `ordered=true` or `false` out of habit, but **determining whether the store supports that execution mode, which unit must stay ordered, whether errors halt remaining items, and whether already-written items roll back**.

This lesson belongs to the **Batch Operations** chapter of **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. The module's scope is how Java applications work with NoSQL document, key–value, wide-column, and graph models using MongoDB, Redis, Cassandra, and Neo4j, while analyzing indexes, consistency, transactions, scaling, and error handling. Accordingly, this lesson examines **ordered/unordered** semantics in depth, using MongoDB Bulk Write as the example with an explicit flag, then contrasting Redis, Cassandra, Neo4j, and additional stores according to their actual capabilities.

### 1.1. Learning Objectives

After this lesson, you can:

1. Distinguish **submission order**, **execution order**, **observation order**, **atomicity**, **isolation**, and **parallelism**.
2. Choose ordered when operations have dependencies or need *stop-on-error*; choose unordered when operations are independent and accept *partial success*.
3. Use `MongoCollection.bulkWrite` with `BulkWriteOptions.ordered(true/false)` in the Java Sync Driver.
4. Explain why Redis pipelines, Redis transactions, Cassandra `BATCH`, Neo4j `UNWIND`, and DynamoDB `BatchWriteItem` **are not equivalent** to MongoDB's `ordered` flag.
5. Read partial errors, identify applied operations, perform bounded retries, and prevent duplicates.
6. Size batches/chunks by payload volume, execution duration, driver/server limits, and key distribution.
7. Measure throughput, p95/p99, retry amplification, errors, write concern, and single-partition hotspots.

## 2. "Ordered" Phrases That Are Easily Misunderstood

### 2.1. Six Independent Properties

| Property | Question | What must **not** be inferred |
|---|---|---|
| **Submission order** | Did Java build/send request A before B? | A is guaranteed to commit before B |
| **Execution order** | Does the store process A then B sequentially? | The writes form an atomic transaction |
| **Failure policy** | Does failing A stop attempting B? | Writes before A are rolled back |
| **Atomicity** | Is the set of operations all-or-nothing? | Concurrent reads always see a single snapshot |
| **Isolation** | Do other transactions see intermediate states? | Driver handles retries/duplicates safely on its own |
| **Parallelism** | Can operations run across shards/nodes/connections? | Throughput definitely rises or order is preserved |

**Ordered** typically describes *sequence and error-handling behavior within a batch*, not a synonym for an ACID transaction. **Unordered** states that the caller does not rely on the ordering of operations inside the batch; it does not mean the server necessarily executes them in parallel.

### 2.2. Dependency-Based Decision Flowchart

~~~mermaid
flowchart TD
    A["List of operations"]
    B{"Any ordering or\noutcome dependency?"}
    C["Split by aggregate/key,\ndesign transaction boundaries"]
    D{"Can each operation be\nattempted independently?"}
    E["Consider unordered\nif store supports it"]
    F["Ordered or explicit\nmulti-stage orchestration"]
    G["Read per-item outcomes\n+ retry/idempotency"]
    A --> B
    B -->|"Yes"| C --> F --> G
    B -->|"No"| D
    D -->|"Yes"| E --> G
    D -->|"No"| F
~~~

For dependent operations, a single `ordered` flag may still be **insufficient**. If "writing an order and writing a payment ledger" must be atomic, you need a store-appropriate transaction/conditional write; ordering only puts the second step after the first without automatically rolling back the first when the second fails.

### 2.3. Two Example Groups

**Independent:**

~~~text
insert Customer C-100
insert Customer C-101
insert Customer C-102

Different IDs, no requirement that one exists before another.
One duplicate key need not block importing the remaining records.
~~~

**Dependent:**

~~~text
1) Claim inventory for SKU X under condition available >= 1.
2) If step 1 succeeds, transition order O-108 to RESERVED.
3) Only after valid commit, emit OrderReserved event.
~~~

Never throw all three into an unordered batch hoping the business workflow turns out right. Even if ordering preserves sequence, you still need an **atomic transaction or saga/compensation/outbox** when actions span multiple records or stores.

## 3. Store-by-Store Capability Matrix

| Store / API | Explicit ordered vs. unordered option? | Primary execution model | Partial failures / rollback |
|---|---|---|---|
| **MongoDB `bulkWrite`** | **Yes:** `BulkWriteOptions.ordered(boolean)` | Ordered attempts sequentially and stops on write error; unordered drops order constraint and may continue | Multiple writes may apply before an error; **not automatically all-or-nothing** |
| **Redis pipeline** | **No equivalent flag** | Commands are sent sequentially on the same connection without waiting for per-command responses | Not atomic; one command error does not roll back others |
| **Redis `MULTI/EXEC`** | No unordered flag | Commands are queued and executed sequentially inside a transaction block | No interleaving with other commands during `EXEC`; **does not roll back** prior commands if a subsequent command errors at runtime |
| **Cassandra CQL `BATCH`** | **No** ordered/unordered flag | Groups mutations under Cassandra batch semantics; **does not guarantee statement execution order** | Logged batch aids eventual completion of mutations; not multi-partition transaction isolation |
| **Neo4j transaction / `UNWIND`** | No MongoDB-style flag | Multiple Cypher statements can share one transaction; `UNWIND` does not guarantee row order | Single transaction commits atomically; splitting into multiple transactions yields partial success across chunks |
| **DynamoDB `BatchWriteItem`** | No | Multiple Put/Delete requests; may not all process in one call | Returns `UnprocessedItems`; not batch-atomic, no conditional updates |
| **Elasticsearch/OpenSearch `_bulk`** | No MongoDB-style ordered/unordered flag | Multiple actions routed across index/shards; application inspects each outcome | Bulk is not all-or-nothing; per-item errors occur; not a multi-document transaction |

Exact APIs, limits, and implementations depend on version. **Only the MongoDB example here exposes a direct flag named `ordered`.** Never mechanically translate `ordered=false` into "turn on concurrency" for Cassandra/Redis/Neo4j, as each product has distinct mechanisms.

## 4. MongoDB: What Do `ordered=true` and `ordered=false` Mean?

### 4.1. Ordered Bulk: Stop on Write Error

Suppose there is a unique index on `(tenantId, externalId)`:

~~~text
Operations (array sent by Java):
  0: Insert A -> OK
  1: Insert B -> OK
  2: Insert A -> DUPLICATE KEY
  3: Insert C -> not attempted in ordered bulk
  4: Insert D -> not attempted in ordered bulk
~~~

With `ordered(true)` (the common default for `bulkWrite`):

- MongoDB executes operations in batch order; upon hitting a write error, it **stops processing subsequent operations** in that bulk command.
- Already-succeeded changes A and B **are not automatically rolled back**.
- The caller receives an error and must inspect the failing operation index and succeeded results.
- If a network timeout occurs before receiving a complete response, you cannot conclude exactly which records applied solely from a generic exception.

Never define "ordered as a transaction"; transaction atomicity exists only when explicitly using a store-supported transaction in a valid scope.

### 4.2. Unordered Bulk: Attempt to Process Independent Operations

With `ordered(false)`, MongoDB is allowed to **reorder and/or execute operations out of input order** per deployment conditions; an error on one operation does not automatically block others:

~~~text
Operations:
  0: Insert A
  1: Insert B
  2: Insert A (duplicate)
  3: Insert C
  4: Insert D

Possible result:
  0, 1, 3, 4: succeeded
  2: failed duplicate key
~~~

This is **one possible outcome**, not a guaranteed execution order. Never claim every deployment/shard will run in parallel or always return four successes across every failure mode. Network, write concern, or failover errors can still leave outcomes unknown, and an unordered bulk remains bounded by infrastructure.

### 4.3. How Do Ordered / Unordered Differ from a Transaction?

| Case | When the 3rd operation errors | First two operations? | Fourth operation? |
|---|---|---|---|
| Ordered bulk outside transaction | Stops at error | Applied if ACKed cleanly | Usually not attempted |
| Unordered bulk outside transaction | Records failing item | May succeed | May continue and succeed |
| Operations inside a transaction | Transaction must handle error/abort per transaction semantics | Cannot be treated as independently committed if transaction aborts | Depends on execution flow and transaction; must commit successfully to claim all-or-nothing |

Certain bulk calls inside transactions follow different error rules than outside; **never use `ordered(false)` hoping to keep successful writes after an error and still commit a conflicted transaction**. If the application requires all-or-nothing, design explicit transactions and check errors/commits per driver/server rules.

### 4.4. Ordering on the Same Document Matters More Than Ordering in a Batch

Suppose:

~~~text
0: Update Order O-108, status = PAID
1: Update Order O-108, status = SHIPPED
~~~

If both operations sit in an unordered bulk, never rely on list order to determine final state. Even with an ordered bulk, "order is shipped" logic still needs **preconditions and versions**: when multiple processes update the same order, a batch in one process does not lock other processes out.

Better design:

~~~text
Update Order WHERE _id = O-108
                 AND status = PAID
                 AND version = 17
SET status = SHIPPED, version = 18
~~~

The predicate above is evaluated **atomically within the document update** (per MongoDB's guarantees); if it fails to match, it is a conflict/business precondition failure, not automatically an error to retry forever.

### 4.5. Large Batches May Be Split by the Driver into Multiple Server Commands

MongoDB imposes limits on operation count and message/document size. The driver may automatically **split a large bulk into multiple batches sent to the server** according to server-advertised limits. Therefore never assume "one `bulkWrite` call = one transaction or one network packet."

The application should still proactively split by:

- Operation count.
- Total bytes/payload and document size.
- Time budget and memory pressure.
- Logical partition/tenant or workload class.
- Partial retry/reconciliation capability.

Driver batch splitting does not necessarily drop the `ordered` semantics promised by the driver, yet it clearly shows why all assumptions of "one single all-or-nothing packet" must be avoided.

## 5. Java MongoDB Sync Driver: Building Ordered and Unordered Bulks

### 5.1. Data, Index, and an Illustrative Batch

Suppose the `customers` collection has a unique index `(tenantId, externalId)`. This constraint ensures importing the same customer external ID twice never produces two documents with the same business key.

~~~javascript
db.customers.createIndex(
  { tenantId: 1, externalId: 1 },
  { unique: true, name: "uk_tenant_external_id" }
);
~~~

Java example using `com.mongodb.client.*` and `com.mongodb.client.model.*` from the MongoDB Java Sync Driver:

~~~java
import com.mongodb.MongoBulkWriteException;
import com.mongodb.bulk.BulkWriteError;
import com.mongodb.bulk.BulkWriteResult;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

import java.util.List;

public final class CustomerBulkExample {
    private static Document customer(
            String tenantId, String externalId
    ) {
        return new Document("tenantId", tenantId)
                .append("externalId", externalId)
                .append("name", "Customer " + externalId);
    }

    public static void insertSample(
            MongoCollection<Document> collection,
            boolean ordered
    ) {
        List<WriteModel<Document>> operations = List.of(
                new InsertOneModel<>(customer("t1", "A")),
                new InsertOneModel<>(customer("t1", "B")),
                new InsertOneModel<>(customer("t1", "A")),
                new InsertOneModel<>(customer("t1", "C")),
                new InsertOneModel<>(customer("t1", "D")));

        try {
            BulkWriteResult result = collection.bulkWrite(
                    operations,
                    new BulkWriteOptions().ordered(ordered));

            System.out.println(
                    "Inserted count: " + result.getInsertedCount());
        } catch (MongoBulkWriteException exception) {
            for (BulkWriteError error
                    : exception.getWriteErrors()) {
                System.err.printf(
                        "Operation index=%d code=%d%n",
                        error.getIndex(), error.getCode());
            }

            BulkWriteResult partial =
                    exception.getWriteResult();
            System.out.println(
                    "Acknowledged inserted count: " +
                    partial.getInsertedCount());
            // Some errors/failure paths also involve write concern
            // errors or unknown outcomes; do not look only at count.
        }
    }
}
~~~

**Expected outcome on a clean test collection:**

- With `ordered(true)`, inserts A and B can succeed; the second insert A hits duplicate key; C and D are not attempted after the error per ordered bulk semantics.
- With `ordered(false)`, the driver/server may still attempt C and D despite the second insert A failing; do not rely on completion order.
- If the collection already contained A/B before running, results will differ. This example is only for an **isolated test fixture**, not for repeated runs in production expecting the same inserted count.

**Write concern note:** Acknowledged write results from the API also depend on the client/collection/session `WriteConcern`. If unacknowledged writes are used, per-operation success/error details cannot be retrieved as shown. In production, choose write concern/durability matching business requirements rather than lowering durability just for prettier benchmarks.

### 5.2. Error Index References the Call's Operations List

`BulkWriteError.getIndex()` identifies **the operation index within the batch reported by the driver**. If the application split 10,000 rows into 500-item chunks:

~~~text
Logical input positions: 1000..1499
Local chunk indexes:       0..499

Error local index 17
   -> original position 1017
   (if the mapping policy preserved input order)
~~~

Never treat `error.getIndex()` directly as the "global import row number" if sorting, deduplication, filtering, or chunking happened beforehand. Maintain a mapping from each `WriteModel` to its **stable operation ID** and corresponding source.

### 5.3. Result Handling Is More Than Counting Errors

A useful structured result:

~~~text
BatchId: customers-import-2026-11-29-03
Attempt: 1
Mode: unordered

Succeeded:
  confirmed operation IDs (when determinable)

Failed permanent:
  duplicate unique key / invalid schema

Retryable:
  known transient throttling/availability failures

Unknown:
  timeout or lost acknowledgment where outcome
  cannot be determined from response alone
~~~

**You cannot always deduce every succeeded operation from counts alone.** On whole-network failures or lost ACKs, query final state by business ID, version, or idempotency marker. For operations such as `$inc`, even querying final value does not tell whether a retry already contributed to it; you need a ledger/event ID.

### 5.4. `ordered(false)` Is Unsuitable When the Same Key Is Updated Multiple Times

Semantically wrong:

~~~java
var operations = List.<WriteModel<Document>>of(
        new UpdateOneModel<>(
                new Document("_id", "order-108"),
                new Document("$set",
                        new Document("status", "PAID"))),
        new UpdateOneModel<>(
                new Document("_id", "order-108"),
                new Document("$set",
                        new Document("status", "SHIPPED"))));

collection.bulkWrite(
        operations,
        new BulkWriteOptions().ordered(false));
~~~

Even though the operations are ordered in the Java `List`, unordered bulk **does not promise** the final state is `SHIPPED`. If two updates truly form a state transition flow, pick a conditional transition, a transaction, or organize into phases where order is meaningful and enforced.

### 5.5. A Versioned Conditional Update Pattern

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.UpdateOneModel;
import com.mongodb.client.model.Updates;
import com.mongodb.client.model.WriteModel;

WriteModel<Document> transition = new UpdateOneModel<>(
        Filters.and(
                Filters.eq("_id", "order-108"),
                Filters.eq("tenantId", "t1"),
                Filters.eq("status", "PAID"),
                Filters.eq("version", 17)),
        Updates.combine(
                Updates.set("status", "SHIPPED"),
                Updates.set("version", 18)));
~~~

When multiple workers exist, **a single document update** filtering on version/status is an appropriate concurrency control point. However, if the batch contains another operation depending on this update's outcome, never let the second operation run unconditionally: a non-matching `UpdateOneModel` is not necessarily a *write error*, so an ordered bulk will still proceed to the next operation. Read the matched count or place both conditions in a transaction/workflow.

## 6. Ordered Bulk Does Not Handle Business Dependencies Automatically

### 6.1. "Order" Does Not Mean "Condition Succeeded"

Consider:

~~~text
Operation 0: Update inventory, WHERE stock >= 1
Operation 1: Mark order RESERVED
~~~

Operation 0 **fails to match** because stock is 0. MongoDB may treat this as a successfully executed update with `matchedCount=0`, **not an error**. In an ordered bulk, operation 1 will still execute.

Therefore:

- If business step B may run **only when A actually modified the target item**, check A's outcome or use a transaction with evaluated conditions.
- If A and B reside on two documents needing atomic consistency, use an appropriately scoped transaction and retry/commit policy.
- If A and B belong to two different stores (e.g., MongoDB and Redis), MongoDB's `ordered` flag cannot coordinate cross-store transactions.

### 6.2. Split Batches Along Explicit Dependency Steps

An orchestration approach:

~~~mermaid
flowchart TD
    I["Orders to import"]
    V["Validate and normalize keys"]
    A["Phase 1:\nIndependent metadata insert/update"]
    C{"Verified per-ID\nresults?"}
    R["Bounded repair/retry"]
    B["Phase 2:\nConditional state transitions"]
    O["Outbox event / checkpoint"]
    I --> V --> A --> C
    C -->|"Not yet"| R --> C
    C -->|"Yes"| B --> O
~~~

Phase 1 can use unordered execution when items are independent. Phase 2 executes only on IDs verified valid, using conditional transitions. This diagram illustrates **outcome-gated boundaries**, not an ACID transaction spanning all documents across both phases.

### 6.3. Do Not Confuse "Stop at First Error" with "Fail-Fast Validation"

If a batch has a malformed email field, waiting for MongoDB to send/write and return a write error is far too late for invalid input data. Instead:

1. Validate structure/schema and payload limits in Java before sending.
2. Rely on server-side validation and unique constraints as the final defense.
3. Choose ordered/unordered based on dependency/failure policy **after data is already qualified**.

Prevalidation cannot eliminate races such as duplicate keys from concurrent writers; real write errors must still be handled.

## 7. When to Choose Ordered vs. Unordered in MongoDB

| Criterion | Favors ordered | Favors unordered |
|---|---|---|
| Operations have step dependencies | Yes, though check transactions/preconditions | No |
| Must stop at first write error | Yes | No |
| Independent records; maximize progress despite bad rows | Not the priority | Yes |
| One error must abort the entire batch per business rules | Ordered **is not enough**; need a transaction | No |
| Same document receives multiple consecutive updates | May need order **and** OCC | Do not rely on order |
| Mixed data import needing per-row error reports | Acceptable if fail-fast desired | Usually suitable if reconciliation is in place |
| Sharded deployment with many independent keys | Ordered may limit concurrency | Unordered may allow better parallelism, **must measure** |
| Retry after timeout | Both need idempotency and unknown-outcome handling | Both need idempotency and unknown-outcome handling |

**Practical rule:** Never pick unordered just because you heard it is "faster." Prove operations are independent, prepare for partial failure handling, measure actual throughput, and ensure business invariants do not depend on order.

## 8. Redis Pipeline: Batching Round-Trips, Not an Unordered Flag

### 8.1. What Is Pipelining?

In Redis, **pipelining** lets the client send multiple commands **without waiting for each command's response before sending the next**. Its main goal is reducing round-trips and improving throughput over high-latency networks.

~~~mermaid
sequenceDiagram
    participant J as Java client
    participant R as Redis
    Note over J,R: Without pipeline (sequential illustration)
    J->>R: SET k1 v1
    R-->>J: OK
    J->>R: SET k2 v2
    R-->>J: OK
    Note over J,R: Pipeline (send multiple before waiting)
    J->>R: SET k1 v1
    J->>R: SET k2 v2
    J->>R: SET k3 v3
    R-->>J: OK for k1
    R-->>J: OK for k2
    R-->>J: OK for k3
~~~

Redis processes commands from the **same connection** in arrival order on that connection; however, **commands from other clients can interleave** when not inside a transaction/script providing appropriate atomicity. Pipelining does not mean "execute every command concurrently"; its essence is eliminating network wait gaps and streaming requests continuously.

### 8.2. Java Example Using Lettuce Async Commands

Lettuce supports asynchronous command dispatch via `StatefulRedisConnection`. This snippet sends three `SET`s for independent cache keys before awaiting futures:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;

import java.util.List;
import java.util.concurrent.TimeUnit;

public final class RedisPipelineExample {
    private final RedisClient redisClient;

    public RedisPipelineExample(RedisClient redisClient) {
        this.redisClient = redisClient;
    }

    public void cacheIndependentValues() throws Exception {
        try (StatefulRedisConnection<String, String> connection =
                     redisClient.connect()) {
            // Connection dedicated to this batch: never share with
            // other requests while auto-flush is temporarily disabled.
            connection.setAutoFlushCommands(false);
            try {
                var commands = connection.async();
                List<RedisFuture<String>> futures = List.of(
                        commands.set("cache:t1:a", "A"),
                        commands.set("cache:t1:b", "B"),
                        commands.set("cache:t1:c", "C"));

                connection.flushCommands();

                for (RedisFuture<String> future : futures) {
                    String outcome =
                            future.get(5, TimeUnit.SECONDS);
                    if (!"OK".equals(outcome)) {
                        throw new IllegalStateException(
                                "Unexpected SET result");
                    }
                }
            } finally {
                connection.setAutoFlushCommands(true);
            }
        }
    }
}
~~~

**Limitations:** `RedisClient` is owned by the application and closed on shutdown, not created per batch. The connection here is opened exclusively so toggling `autoFlushCommands` does not affect other threads. Under high load, use an appropriate connection/pool strategy, bound futures, queue bytes, and latency; never open a new connection per command or hold unbounded pending commands.

If a `future.get` times out, never assume `SET` did not run on Redis. The command may have executed while the response was lost/delayed. Retrying `SET key sameValue` may be fine for independent cache entries, whereas retrying `INCR`/`LPUSH` without idempotency can increment/push twice.

### 8.3. One Command Error Does Not Roll Back Others

~~~text
Pipeline:
  SET cache:t1:a "A"        -> OK
  INCR counter:not-number   -> WRONGTYPE/error
  SET cache:t1:c "C"        -> OK
~~~

The `INCR` error does not automatically roll back the `SET`s; the caller must inspect **every command/future result**. Never treat a pipeline as a transaction, and never assume all commands succeeded simply because all bytes were written to the socket.

### 8.4. Redis Cluster and Multiple Keys

In Redis Cluster:

- Commands may need routing to **different nodes/slots** by key; the client must route properly and handle `MOVED`/`ASK` errors per library semantics.
- A transaction or Lua script touching multiple keys generally requires **the same hash slot**; never assume pipelining grants cross-slot multi-key atomicity.
- Use hash tags like `order:{t1:o108}:state` and `order:{t1:o108}:ledger` when a group of keys must share a slot, while balancing load: stuffing too many keys under one tag creates a hot slot.

A pipeline sending 1,000 commands across multiple slots is not equivalent to "one cluster-wide ordered batch." Choose mechanisms that measure and handle per-key errors per client/Redis deployment capabilities.

## 9. Redis `MULTI/EXEC`, `WATCH`, and Lua: Three Meanings Distinct from Pipelining

### 9.1. A Transaction Block

~~~redis
MULTI
SET order:{t1:o108}:status PAID
INCR order:{t1:o108}:version
EXEC
~~~

Redis queues commands inside `MULTI` and executes them on `EXEC`, preventing other clients' commands from interleaving **while that transaction block runs** on the server per Redis semantics. However, Redis transactions do not roll back **already-executed** changes if a command fails at runtime; distinguish queueing errors from `EXEC`-time errors.

Thus `MULTI/EXEC` offers different atomic execution guarantees than pipelining, yet does not equate to a relational ACID transaction with rollback on all errors.

### 9.2. `WATCH` for Optimistic Locking

~~~redis
WATCH order:{t1:o108}:version
GET order:{t1:o108}:version
MULTI
SET order:{t1:o108}:status PAID
INCR order:{t1:o108}:version
EXEC
~~~

This is a **sequence illustration**, omitting the Java logic checking the read version. `WATCH` detects if another client modifies the key before `EXEC`; when the transaction aborts because a watched key changed, the application must re-read and re-verify business preconditions before retrying. If business logic must atomically inspect multiple fields/keys, consider a Lua script/Redis Function scoped to one slot and bounded execution time.

### 9.3. Lua Scripts Can Be Atomic, Yet Do Not Solve Everything

A Redis script executes atomically with respect to other commands within the engine's scope, making it suitable for simple check-and-set. However, long scripts block the server and face Redis Cluster slot constraints. Nor can they commit atomically alongside MongoDB/Cassandra/Neo4j.

Never replace a business transaction with "pipeline then run another Lua script to confirm" if a race window exists between the two steps. Design must identify **the real linearization/claim point** and safe replay behavior.

## 10. Cassandra CQL `BATCH` Does Not Promise Operation Ordering

### 10.1. Three Batch Types Serve Different Purposes

| Type | Primary purpose | Note |
|---|---|---|
| **`LOGGED BATCH`** | Batch log helps mutations apply eventually, even after certain coordinator failures | Incurs overhead; provides no multi-partition transaction isolation |
| **`UNLOGGED BATCH`** | Groups mutations without a multi-partition batch log | Reasonable for multiple mutations in **the same partition**; across partitions it lacks logged-batch recovery guarantees on failure |
| **`COUNTER BATCH`** | Counter operations per Cassandra rules | Do not mix counter and non-counter writes; does not solve counter replay idempotency |

**Never use Cassandra batching as a performance trick** across hundreds of unrelated partitions. Cassandra distributes by partition; packing cross-partition writes into one `BATCH` increases coordinator work, batch logging, and timeouts, whereas separate async writes with controlled concurrency often perform better.

### 10.2. Same-Partition CQL Example

~~~sql
CREATE TABLE device_events (
    tenant_id text,
    device_id text,
    day_bucket text,
    observed_at timestamp,
    event_id text,
    value double,
    PRIMARY KEY (
        (tenant_id, device_id, day_bucket),
        observed_at
    )
) WITH CLUSTERING ORDER BY (observed_at DESC);
~~~

Suppose two inserts target the same partition:

~~~sql
BEGIN UNLOGGED BATCH
  INSERT INTO device_events
    (tenant_id, device_id, day_bucket,
     observed_at, event_id, value)
  VALUES ('t1', 'd7', '2026-11-29',
          '2026-11-29T09:10:00Z', 'e1', 20.1);

  INSERT INTO device_events
    (tenant_id, device_id, day_bucket,
     observed_at, event_id, value)
  VALUES ('t1', 'd7', '2026-11-29',
          '2026-11-29T09:10:01Z', 'e2', 20.2);
APPLY BATCH;
~~~

These lines illustrate syntax, not "insert e1 first, then e2" in a business observation order. In Cassandra, read order comes from the **clustering key `observed_at`**, not the textual order of the two statements in the batch. To distinguish two events at the same timestamp, a real schema should consider adding `event_id` or a stable identifier/`timeuuid` to the clustering key per requirements, rather than silently overwriting a row on matching primary key.

### 10.3. No MongoDB-Style `ordered(false)` Equivalent

~~~text
BEGIN BATCH
   update row A
   update row B
APPLY BATCH
~~~

Never infer that A commits before B, nor that B runs only if A succeeded. Under concurrent writes to the same cell, Cassandra's timestamp/tombstone reconciliation decides the winner—not statement position inside the batch. A logged batch can ensure accepted mutations eventually complete, yet **a reader on partition A can observe changes before a reader on partition B**.

For workflows requiring "do B only if A succeeded," consider **LWT/conditional statements** within an appropriate partition boundary or a multi-step business state machine; never use Cassandra batches to simulate multi-step sequential transactions.

### 10.4. Java Cassandra Driver 4.x

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

import java.time.Instant;

public final class CassandraSinglePartitionBatch {
    private final CqlSession session;
    private final PreparedStatement insert;

    public CassandraSinglePartitionBatch(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
                "INSERT INTO device_events " +
                "(tenant_id, device_id, day_bucket, " +
                "observed_at, event_id, value) " +
                "VALUES (?, ?, ?, ?, ?, ?)");
    }

    public void insertTwoEvents() {
        BatchStatement batch = BatchStatement.builder(
                DefaultBatchType.UNLOGGED)
                .addStatement(insert.bind(
                        "t1", "d7", "2026-11-29",
                        Instant.parse("2026-11-29T09:10:00Z"),
                        "e1", 20.1d))
                .addStatement(insert.bind(
                        "t1", "d7", "2026-11-29",
                        Instant.parse("2026-11-29T09:10:01Z"),
                        "e2", 20.2d))
                .build();

        ResultSet result = session.execute(batch);
        // Do not decode result as an ordered list of
        // per-row statuses like MongoBulkWriteException.
    }
}
~~~

`CqlSession` is normally created once and shared over the application lifecycle. Prepared statements are reused and batches are bounded. This test uses a single partition; packing thousands of partitions into a single `LOGGED BATCH` just for "one Java call" is discouraged.

### 10.5. Cassandra Failure Semantics Differ from MongoDB Partial Errors

With logged batches, the coordinator can use the batch log to finish writes even when the caller receives a timeout; a client-side failure **does not prove** zero mutations were written. With unlogged cross-partition writes, partial application can be even more pronounced.

Recovery therefore relies on:

- Stable event/row IDs.
- Idempotent write models or business-appropriate deduplication.
- Readback at an adequate consistency level when decisions require it.
- Never blindly replaying counter increments.
- Monitoring batch size, warnings, coordinator load, and timeouts.

**Cassandra takeaway:** The choice is not ordered vs. unordered; it is **same-partition vs. cross-partition batching, logged vs. unlogged vs. counter**, and **which workflows truly need conditional/transactional semantics**.

## 11. Neo4j: `UNWIND` for Bulk Data and Transaction Boundaries

### 11.1. `UNWIND` Does Not Guarantee Row Order

A query loading multiple order nodes:

~~~cypher
UNWIND $rows AS row
MERGE (o:Order {
  tenantId: row.tenantId,
  id: row.id
})
SET o.status = row.status
RETURN count(o) AS processed;
~~~

`UNWIND` expands a parameter list into rows. Under Cypher semantics, **row order produced by `UNWIND` is not guaranteed**; never rely on positions 1/2/3 in a Java list to decide which state lands last when multiple rows share an ID.

Before loading:

- Normalize data and **deduplicate by business key** if only the latest snapshot is needed.
- Use a **source revision** so stale states never overwrite newer states under concurrent writers.
- Define uniqueness constraints; `MERGE` does not replace constraint design under concurrency.
- If dependent steps must run sequentially, separate statements/transactions per business logic rather than turning `UNWIND` order into a protocol.

### 11.2. Java Neo4j Driver: Managed Write Transaction

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

import java.util.List;
import java.util.Map;

public final class Neo4jOrderBatch {
    private final Driver driver;
    private final String database;

    public Neo4jOrderBatch(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public long upsertOrderSummaries(
            List<Map<String, Object>> rows
    ) {
        if (rows.size() > 500) {
            throw new IllegalArgumentException(
                    "Batch must contain <= 500 rows");
        }

        String cypher = """
            UNWIND $rows AS row
            MERGE (o:Order {
              tenantId: row.tenantId,
              id: row.id
            })
            SET o.status = row.status
            RETURN count(o) AS processed
            """;

        SessionConfig config = SessionConfig.builder()
                .withDatabase(database)
                .build();

        try (Session session = driver.session(config)) {
            return session.executeWrite(tx ->
                    tx.run(cypher, Map.of("rows", rows))
                            .single()
                            .get("processed")
                            .asLong());
        }
    }
}
~~~

Assuming `rows` is validated and does not contain two revisions of the same order; this method illustrates batching, **not safety** for out-of-order event streams because `SET` checks no revision. When projecting from MongoDB/Cassandra, add proper arbitration/versioning, test concurrent writes, and prevent cross-tenant leaks.

### 11.3. Transactions Give Atomic Commit, Not Exactly-Once Java Callback Execution

`session.executeWrite(...)` is a **managed transaction**; the driver may retry the callback on certain transient errors. If the callback does:

~~~text
UNWIND ... MERGE nodes ...
Send email for every node right inside the callback
~~~

then on retry, emails can be sent twice; rolling back the Neo4j transaction does not roll back email/HTTP calls. Keep the callback purely transactional over local DB data, moving external side effects to an outbox/idempotent worker.

### 11.4. Splitting One Query into Multiple Transactions

Neo4j/Cypher offers `CALL { ... } IN TRANSACTIONS` subqueries to process large datasets in chunks depending on version. That shifts the boundary:

~~~text
Chunk 1: commit
Chunk 2: commit
Chunk 3: error
Chunk 4: may not run depending on error policy
~~~

Committed chunks **do not automatically roll back** when a later chunk fails. Moreover, `IN TRANSACTIONS` requires an **implicit/auto-commit transaction context** per Neo4j version rules; never wrap it inside `executeWrite`'s managed transaction expecting the driver to cope.

**Neo4j takeaway:** The crucial choice is **one atomic transaction vs. multiple transaction chunks with partial success**, not an ordered/unordered flag. When presentation order is desired in queries, use `ORDER BY` properly; that ordering also does not replace a conditional business state machine.

## 12. DynamoDB: `BatchWriteItem` Has No Ordered Option

### 12.1. API Contract

`BatchWriteItem` can combine **`PutRequest` and `DeleteRequest`** across one or more tables, with common limits of **at most 25 write requests** and **at most 16 MB total request payload**; each DynamoDB item must respect the item size limit (commonly 400 KB max).

**Not supported:**

- Ordered execution across the request list.
- `UpdateItem` inside the batch.
- Per-Put/Delete conditional expressions inside `BatchWriteItem`.
- Atomicity of **the entire batch**.
- Two operations targeting **the same item** inside the same `BatchWriteItem` request.

If some writes are not processed due to capacity or internal limits, the API can return them in `UnprocessedItems` for the application to **retry with backoff**. Other writes may have already succeeded.

### 12.2. Java AWS SDK v2: Handling `UnprocessedItems`

Example importing `PutRequest`s for items with **distinct base primary keys** using AWS SDK for Java 2.x:

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;

import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class DynamoDbBatchWriter {
    private final DynamoDbClient client;

    public DynamoDbBatchWriter(DynamoDbClient client) {
        this.client = client;
    }

    private static AttributeValue s(String v) {
        return AttributeValue.builder().s(v).build();
    }

    public void putTwoOrders() throws InterruptedException {
        WriteRequest first = WriteRequest.builder()
                .putRequest(PutRequest.builder()
                        .item(Map.of(
                                "PK", s("TENANT#t1#ORDER#O-101"),
                                "status", s("NEW")))
                        .build())
                .build();

        WriteRequest second = WriteRequest.builder()
                .putRequest(PutRequest.builder()
                        .item(Map.of(
                                "PK", s("TENANT#t1#ORDER#O-102"),
                                "status", s("NEW")))
                        .build())
                .build();

        Map<String, List<WriteRequest>> pending =
                Map.of("Orders", List.of(first, second));

        for (int attempt = 0;
                attempt < 8 && !pending.isEmpty();
                attempt++) {
            BatchWriteItemResponse response =
                    client.batchWriteItem(
                            BatchWriteItemRequest.builder()
                                    .requestItems(pending)
                                    .build());

            pending = response.unprocessedItems();
            if (!pending.isEmpty()) {
                long capMs = Math.min(
                        2000L, 100L << attempt);
                long delayMs =
                        ThreadLocalRandom.current()
                                .nextLong(capMs + 1L);
                TimeUnit.MILLISECONDS.sleep(delayMs);
            }
        }
        if (!pending.isEmpty()) {
            throw new IllegalStateException(
                    "Some DynamoDB writes remain unprocessed");
        }
    }
}
~~~

**Important:**

- This only demonstrates retrying **items returned as unprocessed** after a successful response; it does not handle unknown outcomes when the entire HTTP request times out.
- 8 attempts, delays, and 2 items are illustrative only; production needs an overall deadline, metrics, cancellation, and request size limits.
- The DynamoDB SDK has its own retry policy for request-level errors; account for both SDK retries and `UnprocessedItems` retries to avoid retry storms.
- The code assumes the `Orders` table has a **partition key named `PK`** and schema-valid values, without assuming a mandatory sort key. If the real table uses `PK+SK`, send both.
- A `PutRequest` with the same key **replaces the existing item**. If an older revision event arrives after a newer one, retrying this `PutItem` will not protect newer state; use a conditional `UpdateItem` or appropriate transaction.

### 12.3. `BatchGetItem` Also Does Not Return Results in Request Order

`BatchGetItem` can request up to 100 items within service response-size limits (commonly 16 MB) and can return `UnprocessedKeys`. Returned items **have no guarantee of preserving input key array order**; nonexistent keys may be omitted.

If the caller requests:

~~~text
Request IDs: [O-108, O-109, O-110]
Returned items: [O-110, O-108]
~~~

then the application must match by primary key rather than assuming `items.get(0)` corresponds to `requestIds.get(0)`. Also retry `UnprocessedKeys` with backoff and respect per-table permissions/consistency.

### 12.4. `TransactWriteItems` for Atomicity, Not Ordered Batching

When a workflow needs **all-or-nothing** across a set of items within DynamoDB limits, consider `TransactWriteItems` with conditional actions. It has its own quotas (commonly up to **100 actions**, **4 MB total data**, no multiple actions on the same item). A transaction gives atomicity over those actions per DynamoDB semantics—**it does not mean business logic can read the result of an earlier action inside the same transaction to decide the next action**.

Comparison:

| Need | API to consider |
|---|---|
| Load many independent items, tolerating partial success | `BatchWriteItem` |
| Versioned write, conditional update | `UpdateItem` with `ConditionExpression` |
| Multiple items must commit atomically within quotas | `TransactWriteItems` |
| Read multiple items by keys | `BatchGetItem` and map by key |

Never use `BatchWriteItem` to enforce email uniqueness or CAS state transitions; it lacks per-row conditional checks.

## 13. Elasticsearch/OpenSearch Bulk: Each Action Has Its Own Outcome

### 13.1. One Request Contains Multiple Actions

Search store Bulk APIs can use NDJSON, with each action's metadata on one line and its payload on the next when required:

~~~http
POST /_bulk
Content-Type: application/x-ndjson

{"index":{"_index":"orders-v1","_id":"t1|O-101"}}
{"tenantId":"t1","orderId":"O-101","status":"PAID","sourceRevision":11}
{"index":{"_index":"orders-v1","_id":"t1|O-102"}}
{"tenantId":"t1","orderId":"O-102","status":"SHIPPED","sourceRevision":19}
~~~

Valid NDJSON payloads require a **trailing newline** and must not wrap objects in a JSON array. Avoid creating huge bulk requests; measure action counts and bytes, especially for documents with large fields/embeddings.

### 13.2. HTTP 200 Can Still Contain Per-Item Errors

**Illustrative** result snippet, not an exact full-metadata response:

~~~json
{
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "t1|O-101",
        "status": 201
      }
    },
    {
      "index": {
        "_id": "t1|O-102",
        "status": 429,
        "error": { "type": "rejected_execution_exception" }
      }
    }
  ]
}
~~~

The whole-bulk HTTP status is not enough to mark the batch complete; inspect `errors` and **every element of `items[]`**. A 429 item can retry with backoff; a mapping-error item needs fixing/quarantine; a 409 source-version conflict must be classified as stale/duplicate/concurrent rather than replayed endlessly.

### 13.3. Never Use Action Ordering to Sync Multiple Revisions of One Document

~~~text
Bulk A: Order O-108, sourceRevision 41
Bulk B: Order O-108, sourceRevision 42

Bulk B arrives before Bulk A on the network.
Without a version guard, rev 41 can overwrite rev 42.
~~~

Action placement inside one HTTP body creates no global business ordering **across requests, shards, and concurrent workers**. When a search index is a projection, use source revisions/external versions or an appropriate OCC guard. If multiple versions of the same document appear in one batch, coalesce to the latest snapshot before sending when event semantics allow.

### 13.4. Refresh and Index Visibility Differ from Write Success

A bulk operation may be acknowledged by the engine before `_search` sees the new data due to near-real-time (NRT) visibility. `refresh=wait_for` can help use cases needing visibility per engine semantics, yet adds latency and does not solve consumer lag/cross-store transactions. Never invoke refresh per item in a bulk without a clear requirement/benchmark.

### 13.5. Comparison Summary

| Search Bulk | MongoDB unordered bulk |
|---|---|
| Distributes actions across indexes/shards, returns item results | Allows reordering/continuing under `ordered=false` |
| Not atomic across the bulk | Not atomic across the bulk outside a transaction |
| HTTP 200 may contain per-item errors | May throw bulk exception with error indices |
| Index visibility also depends on refresh | Reads follow MongoDB read concern and consistency contract |
| Version/source checkpoint needed on replay | Idempotency/versioning also needed on retry |

Choose the adapter and response parsing tailored to your product/version. **Never** build a "generic unordered bulk" abstraction assuming all stores share the same semantics, error codes, or rollback abilities.

## 14. Batch Result Model: Succeeded, Failed, Unknown

### 14.1. Never Use One `success` Flag for the Whole Batch

A 1,000-operation batch might result in:

~~~text
850 operations ACK_SUCCESS
 30 operations FAILED_PERMANENT (validation/unique)
 70 operations RETRYABLE (throttle)
 50 operations UNKNOWN (timeout/lost ACK)
~~~

This is an example breakdown; numbers must never be guessed from a generic exception if the driver gives no details. Application outcomes should be tracked by **stable operation ID**:

| Status | Meaning | Next rule |
|---|---|---|
| `CONFIRMED_APPLIED` | Server confirmed mutation per durability/consistency contract | Mark done; do not resend |
| `CONFIRMED_NOOP` | Condition unmatched/safe duplicate per contract | Classify business outcome or replay |
| `PERMANENT_FAILURE` | Schema/permission/invalid op unfixable by identical retry | Quarantine, fix input/schema, notify |
| `TRANSIENT_FAILURE` | Confirmed retryable error; outcome depends on API | Bounded retry after checking idempotency |
| `UNKNOWN_OUTCOME` | Request may have applied yet ACK was lost | Reconcile/read by business key before non-idempotent retry |
| `NOT_ATTEMPTED` | Ordered bulk stopped before this operation | May try after resolving earlier error if dependencies permit |

In particular, `NOT_ATTEMPTED` and `UNKNOWN_OUTCOME` are completely different. Order A never sent can be tried for the first time; order B may have already written and must avoid duplicate effects.

### 14.2. Per-Operation Errors vs. Whole-Request Errors

~~~mermaid
flowchart TD
    S["Send batch"]
    Q{"Complete server\nresponse?"}
    R["Parse per-item\nsuccess/error/unprocessed"]
    X["Unknown request outcome\nreconcile by operation ID"]
    T{"Any operations\nneed retry?"}
    B["Bounded retry + backoff"]
    P["Quarantine permanent failures"]
    DONE["Checkpoint verified\noperations"]
    S --> Q
    Q -->|"Yes"| R --> T
    Q -->|"No"| X --> T
    T -->|"Yes"| B --> R
    T -->|"No"| P --> DONE
~~~

This diagram is a general protocol and **does not** force every store to expose per-item results the same way. With Cassandra logged batches or network timeouts, outcomes may only be confirmed after data readback/tracing or checkpoints; with MongoDB `BulkWriteException`, error indices exist; with DynamoDB, `UnprocessedItems`; with search Bulk, `items[]`.

### 14.3. Error Maps Must Stay Linked to Source Data

A useful import model:

~~~java
public record BatchOperationRef(
        String batchId,
        String operationId,
        int originalRow,
        String tenantId,
        String entityId
) {}

public enum OperationDisposition {
    CONFIRMED_APPLIED,
    CONFIRMED_NOOP,
    PERMANENT_FAILURE,
    TRANSIENT_FAILURE,
    UNKNOWN_OUTCOME,
    NOT_ATTEMPTED
}

public record OperationOutcome(
        BatchOperationRef ref,
        OperationDisposition disposition,
        String reasonCode
) {}
~~~

In Java, if `public` types are top-level, place them in separate `.java` files or nest them inside a class; this snippet is a **contract model**. `reasonCode` should be a normalized code, **never** a raw exception containing PII/secrets. Never use `originalRow` alone as an idempotency key if imports can rerun with reordered rows.

### 14.4. How Many Operations Actually Applied?

With an unordered MongoDB bulk hitting a duplicate key:

- Error indices show failed operations that were recorded.
- Inserted/modified/upserted counts give aggregates.
- Valid operations may have changed zero documents (update filter did not match) without throwing.
- Write concern errors or timeouts lack exact per-item mappings.

Therefore never claim **"the batch had 100 operations and 2 errors, so 98 operations definitely wrote data."** Distinguish matched/modified/upserted, idempotent no-ops, and unknown outcomes.

## 15. Idempotency and Retries: Exactly-Once Is a Design Responsibility

### 15.1. Five Operation Types with Different Replay Behaviors

| Operation | Retrying same payload | Risk |
|---|---|---|
| `SET key = stableValue` | Often idempotent if no newer writer intervenes | Stale write can regress state |
| `INSERT unique business ID` | Retry may hit duplicate; may treat as replay **after verification** | Duplicate ID with different content |
| `UPSERT full snapshot revision N` | Safe when guarded by source revision | Unconditional upsert can overwrite revision N+1 |
| `INCR counter` or `$inc` | Not idempotent | Replay can increment twice |
| `APPEND/LPUSH event` | Not idempotent without dedup | Duplicate entries pushed into list/stream |

"Idempotent" means more than running twice without throwing an exception. Evaluate **state correctness under concurrent writers and late retries**. Even an unconditional `SET status=PAID` repeated with the exact same value can overwrite `SHIPPED` back to `PAID`.

### 15.2. Distinguish Event ID from Aggregate Revision

~~~json
{
  "eventId": "evt-a13",
  "tenantId": "t1",
  "aggregateId": "O-108",
  "sourceRevision": 51,
  "operation": "UPSERT",
  "status": "SHIPPED"
}
~~~

- **`eventId`** identifies the same event delivered multiple times.
- **`aggregateId`** keys the document/partition.
- **`sourceRevision`** arbitrates older vs. newer versions of the **same aggregate**.
- **Operation type** distinguishes upsert/delete/delta, as each has different retry semantics.

For full-state snapshots, consumers can skip older revisions once a newer one is applied. For deltas like `IncrementViewCount`, skipping intermediate revisions causes data loss; process the full event sequence and deduplicate event IDs.

### 15.3. An Unknown-Outcome Scenario

~~~mermaid
sequenceDiagram
    participant J as Java importer
    participant DB as NoSQL store
    J->>DB: Apply batch rows 1..100
    DB-->>DB: Commit some rows
    Note over DB,J: Response lost on network
    J->>J: Outcome uncertain
    J->>DB: Reconcile by stable IDs + versions
    DB-->>J: Current state
    J->>DB: Retry only safe/missing operations
~~~

Never enable unbounded retries on timeouts, especially if the batch contains increments, set mutations, or external side effects. If a **request ID/ledger** is stored inside the same atomic scope as the mutation, you can determine whether a prior attempt already applied.

### 15.4. When Is a Duplicate Key a Success?

Suppose event `evt-a13` is imported into a collection with a unique index on `eventId`:

- If the key already exists and the payload fingerprint **matches** the current event → duplicate may be a replay; mark idempotent success.
- If the key already exists yet the payload **differs** → integrity conflict; quarantine and investigate the producer.
- If the key collides across different owners/users → conflict/uniqueness violation; **never** automatically treat as success.

Never catch every MongoDB error code 11000 and mark `SUCCESS`. Which unique constraint was violated and whether the existing record shares the same business meaning decide the outcome.

### 15.5. Retry Budget and Exponential Backoff with Jitter

A reference policy:

~~~text
maxAttempts = 5
deadline = end-to-end request/job budget
backoff = min(cap, base * 2^attempt)
jitter = random(0, backoff)

Retry only:
    known retryable outcomes
    + idempotent/guarded operations

Stop:
    permanent validation errors
    integrity conflicts
    expired deadline
    interrupted/cancelled work
~~~

Numbers are illustrative. Since SDKs often have their own retry policies, total attempts across application and driver can multiply unexpectedly. Monitor total attempts/operation and enforce a single end-to-end deadline.

## 16. Grouping by Aggregate: Local Order, Global Parallelism

### 16.1. No Need to Serialize the Entire World

Suppose incoming mutations are:

~~~text
Order O-108: rev 41 -> 42 -> 43  (dependent)
Order O-109: rev 11 -> 12       (dependent)
Order O-110: rev 3              (independent)
~~~

You can process **each order sequentially** while running multiple orders across different workers. That is **per-key ordering + cross-key concurrency**, usually far more effective than a global queue.

~~~mermaid
flowchart TD
    IN["Incoming mutations"]
    P["Validate + group by entity key"]
    A["Worker slot A\nO-108 rev41→42→43"]
    B["Worker slot B\nO-109 rev11→12"]
    C["Worker slot C\nO-110 rev3"]
    STORE["Data store\nversion checks"]
    IN --> P
    P --> A --> STORE
    P --> B --> STORE
    P --> C --> STORE
~~~

Requirements:

- **Aggregate identity** must include tenant/domain so orders from two tenants are never merged.
- Within **each group**, sort by source revision when appropriate for event semantics.
- Never assume grouping inside one batch prevents races across **multiple processes or batches**; the store still needs version/condition guards.
- Never accumulate unbounded events in memory when one aggregate becomes super hot.

### 16.2. Java 17: Planner for a Bounded Input Batch

This illustration delegates to a sink responsible for applying mutations by version. It deliberately **calls no specific DB API** because MongoDB, Cassandra, and Redis have different transaction/ordering semantics.

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class PerAggregateBatchPlanner {
    public record EntityKey(String tenantId, String entityId) {}

    public record Mutation(
            String tenantId,
            String entityId,
            long revision,
            String status
    ) {}

    @FunctionalInterface
    public interface VersionedSink {
        void apply(Mutation mutation) throws Exception;
    }

    public static void execute(
            List<Mutation> input,
            VersionedSink sink
    ) throws Exception {
        // Illustrates bounded and validated input only.
        if (input.size() > 2_000) {
            throw new IllegalArgumentException(
                    "Too many mutations for one planner batch");
        }

        Map<EntityKey, List<Mutation>> groups =
                new HashMap<>();
        for (Mutation mutation : input) {
            EntityKey key = new EntityKey(
                    mutation.tenantId(), mutation.entityId());
            groups.computeIfAbsent(
                    key, k -> new ArrayList<>())
                    .add(mutation);
        }

        ExecutorService pool =
                Executors.newFixedThreadPool(8);
        try {
            List<Callable<Void>> jobs =
                    new ArrayList<>();
            for (List<Mutation> items : groups.values()) {
                items.sort(Comparator.comparingLong(
                        Mutation::revision));
                jobs.add(() -> {
                    for (Mutation mutation : items) {
                        sink.apply(mutation);
                    }
                    return null;
                });
            }

            List<Future<Void>> results = pool.invokeAll(jobs);
            for (Future<Void> result : results) {
                result.get(); // Propagate failures.
            }
        } finally {
            pool.shutdown();
        }
    }
}
~~~

**Scope and limitations:**

1. `VersionedSink` must enforce **source revision guards / idempotency** in the store. The planner only orders **within one call**, offering no protection if another process writes to the same aggregate.
2. `invokeAll` spawns jobs for potentially many groups; the code caps at 2,000 mutations for illustration. Production uses bounded queues, backpressure, and application-scoped worker lifecycles rather than creating a new thread pool per HTTP request.
3. `result.get()` can throw `ExecutionException`, yet other jobs may have **already written successfully**; never report the entire batch rolled back.
4. Sorting by revision fits **snapshot/state events**; for delta events, gaps, or ordered state transitions, validate full sequences and preconditions.
5. If duplicate revisions carry different payloads, integrity checks are needed; sorting does not resolve data conflicts.
6. If interrupted/canceled, the app needs a shutdown/cancel strategy and reconciliation of already-executed work; this example only shows the planner concept.

### 16.3. Should Multiple Updates to the Same Key Coalesce into One Operation?

With full snapshots:

~~~text
O-108 rev41 = PENDING
O-108 rev42 = PAID
O-108 rev43 = SHIPPED
~~~

If only the **current search projection** is needed, you can coalesce to rev 43 before writing (provided snapshot 43 carries all needed fields). Yet if each event carries a **side effect to record in a ledger**, dropping rev 41/rev 42 is wrong. **Coalescing is a decision governed by event semantics**, not a universal batch optimization.

## 17. Batch/Chunk Sizing and Backpressure

### 17.1. Batches That Are Too Small or Too Large Both Cause Trouble

| Size | Advantages | Risks |
|---|---|---|
| Very small (1–5) | Easy retries, low memory, low per-op latency | Many round trips, high overhead |
| Moderate (tens–hundreds) | Balances throughput and partial error scope | Must tune for item size, driver, and SLO |
| Very large (thousands/tens of thousands) | Reduces overhead in some workloads | Memory, server batch limits, hot shards, long latency, retry amplification |

There is no single `batchSize=500` right for MongoDB, Cassandra, Redis, DynamoDB, and Elasticsearch. DynamoDB `BatchWriteItem` caps at 25 requests, while the MongoDB driver splits on its own, Neo4j queries have distinct memory/lock impact, and Cassandra warns against large cross-partition batches.

### 17.2. Byte Size Matters More Than Row Count Alone

~~~text
Batch A: 100 documents × 0.5 KB ≈ 50 KB
Batch B: 100 documents × 250 KB ≈ 25 MB
~~~

Both have 100 operations yet differ by hundreds of times in bytes, network, serialization, memory, and timeouts. Bulk requests should cap **both bytes and operation count**; if an individual item exceeds a store's limit, shrinking chunk size will not make it valid.

### 17.3. Adaptive Chunk Sizing Must Have Bounds

One strategy:

~~~text
start target = 100 operations / bounded bytes
if stable successes and low latency:
    increase cautiously up to configured max
if 429/throttling, p99 spike, memory pressure:
    decrease and back off
never exceed:
    documented API limits
    max request bytes
    per-key concurrency budget
    end-to-end deadline
~~~

Increase chunk size only after distinguishing **capacity throttling** from **schema errors**. A mapping error cannot be fixed by shrinking batch size and retrying forever.

### 17.4. Backpressure Belongs at Both Producer and Consumer

~~~mermaid
flowchart LR
    P["Producer\noutbox/file/Kafka"]
    Q["Bounded queue\nmax N items + max bytes"]
    W["Workers\nfixed concurrency"]
    D["Database\ncapacity/throttling"]
    C["Checkpoint/ack\nper operation"]
    P --> Q --> W --> D --> C
    D -.->|"429/timeout feedback"| W
    W -.->|"slow down"| Q
~~~

If a producer generates 50,000 events/s while the store handles 20,000/s, **never** use an unbounded queue to "wait for the store to catch up." Bound backlog/memory, pace throughput, persist messages durably, or apply deliberate shedding/degradation policies.

### 17.5. Fairness Across Tenants and Key Groups

One huge tenant can starve other workers; a hot key can cause lock/partition contention. Apply:

- Per-tenant/operation-class concurrency budgets.
- Per-key in-flight limits for ordered sources.
- Fair worker queueing (weighted fair scheduling).
- Per-shard/partition batching when access patterns fit.
- Queue age and starvation metrics per bucket, without using sensitive tenant IDs as unbounded-cardinality tags.

Never force all writes for a tenant into one partition for ordering when volume is unbounded; instead identify **the smallest aggregate actually needing ordering**.

## 18. Transaction Boundaries When a Batch Spans Multiple Stores

### 18.1. A MongoDB Command Does Not Coordinate Redis or Neo4j

Suppose an order import does:

~~~text
1. MongoDB: write Order O-108
2. Redis: invalidate cached order
3. Neo4j: MERGE Order -> Customer node and relationship
4. Search index: update searchable document
~~~

No MongoDB `ordered=true` flag makes all four steps a distributed transaction. One scenario:

~~~text
MongoDB: COMMITTED
Redis: cache invalidated
Neo4j: unavailable
Search: not updated
~~~

Under a projection/eventual-consistency model, this can be a valid **transient** state if a workflow records, replays, and monitors lag; never report "everything succeeded" simply because MongoDB bulk returned an acknowledgment.

### 18.2. Outbox and Independent Consumers

~~~mermaid
flowchart LR
    API["Java Domain API"]
    DB[("MongoDB\nOrder + Outbox")]
    BUS["Durable event log\nOrderRevision"]
    RD["Redis cache consumer"]
    GR["Neo4j graph consumer"]
    SR["Search index consumer"]
    API -->|"Atomic source write + outbox"| DB
    DB --> BUS
    BUS --> RD
    BUS --> GR
    BUS --> SR
~~~

Each consumer:

1. Receives events carrying stable `eventId`, `aggregateId`, and `sourceRevision`.
2. Applies changes per the store's capabilities (batch, conditional update, transaction).
3. Verifies outcomes or records error/quarantine.
4. Checkpoints the event only after completing per policy.
5. Tolerates replays from crashes between write and checkpoint.

Coordination may group multiple events into a batch to cut round trips, yet must never **erase per-event confirmation boundaries**.

### 18.3. A Transactional Outbox Does Not Automatically Provide Global Ordering

Order O-108 rev 41 and O-109 rev 7 may live in two separate log partitions; no global ordering between them is needed. Conversely, for O-108 rev 41 then 42, if the workflow needs ordered replay:

- The source must issue ordered revisions/concurrency control.
- Partition/queue routing must preserve per-aggregate ordering where needed.
- Consumers must keep version guards because retries/parallel workers can still reorder completions.
- Delta events must resolve gaps; full-state snapshots may coalesce when contract allows.

Never force one single store to "globally serialize" all entities and create a bottleneck business does not need.

### 18.4. Can Saga/Compensation Replace Atomicity?

For multi-service business flows lacking a shared atomic transaction, a saga can do:

~~~text
Reserve inventory (idempotent command)
  -> Create payment intent
  -> Mark order RESERVED

If payment fails:
  -> Release inventory (compensation)
~~~

Compensation is not time travel: users may have seen intermediate states, messages can replay, and the release itself can fail. Each step needs IDs, state, retries, timeouts, and reconciliation. An ordered batch is merely a transport for multiple writes, not a replacement for a business saga.

## 19. Write Concern, Consistency, and Transactions: Independent Decisions

### 19.1. When Can an Operation Be Considered Written?

Each store has its own API/consistency contract:

| Store | What to verify upon receiving a response |
|---|---|
| MongoDB | `WriteConcern`: acknowledgment and durability/replication level; read concern when reading back to verify |
| Redis | Command reply and persistence/replication policy; does not imply durability across all replicas |
| Cassandra | Chosen write/read consistency levels; coordinator timeouts can occur after some replicas received the write |
| Neo4j | Transaction commit and bookmarks when causal read-your-writes dependency is needed |
| DynamoDB | Write response, conditional success, eventual GSI propagation; strong reads have scoped support |
| Search store | Bulk item result, refresh visibility, and engine replication/durability policy |

`CONFIRMED_APPLIED` must be defined according to **the exact guarantees requested**. A Redis `SET` `OK` reply does not automatically equate to a MongoDB majority-acknowledged write or a Neo4j managed transaction commit.

### 19.2. Readback Also Needs Sufficiently Strong Consistency

When a batch times out, teams may read back to see which rows exist. However:

- MongoDB reading from secondaries with mismatched read preference/concern can see stale data.
- Cassandra low read CL may miss replicas that already received the write, or return reconciled views.
- DynamoDB reading a GSI immediately may miss an item already written to the base table.
- Search queries may lag before refresh, while realtime `get` has different semantics.

Therefore **reconciliation reads must use an appropriate source and consistency mode**, never treating an empty eventually-consistent projection query as proof the write rolled back.

### 19.3. Atomicity Scope Must Be Explicitly Documented

~~~text
Atomic item:
    one document or one item conditionally updated.

Atomic transaction:
    a group of operations inside one store-supported transaction.

Batch request:
    multiple operations transported/executed in one API call,
    with possible partial success.

Cross-store workflow:
    multi-step eventual flow using outbox/saga/reconciliation.
~~~

Attaching a shared `batchId` label does not promote a batch request into a transaction. If auditing demands all changes appear as one single decision, choose a commit/visibility mechanism covering all observers.

### 19.4. The Unmatched State Problem

A conditional update:

~~~text
WHERE id=O-108 AND version=42
SET version=43, status=SHIPPED
~~~

If the current version is already 43, the command **fails to match**. This is typically a business outcome:

- Could be a retry of the same transition → verify payload/request ID.
- Could be another writer having moved to a different valid state → conflict.
- Could be input carrying a stale version → reload/reconcile.

Never blindly retry by reading the new version and bumping it by one if the original business condition is no longer true. Ordered/unordered cannot replace version transition logic.

## 20. Error Classification and Heterogeneous Handling Policies

### 20.1. Which Errors Should Be Retried?

| Error type | Example | Action |
|---|---|---|
| Invalid input | Missing schema/type/required field | Quarantine, fix producer; do not retry identically |
| Unique/key conflict | Mongo duplicate key, DynamoDB condition failed | Distinguish true duplicate vs. replay; do not blindly retry |
| Data-version conflict | Search 409, CAS stale version | Re-read canonical/latest, arbitrate by revision |
| Throttling/overload | Redis memory/resource pressure, Dynamo `UnprocessedItems`, search 429 | Backoff/jitter, reduce concurrency/batch size |
| Network timeout | Lost ACK after server may have written | `UNKNOWN`, reconcile before non-idempotent replay |
| Authentication/authorization | Wrong IAM/ACL/role | Fail/quarantine, fix permissions; do not retry endlessly |
| Query/transaction too large | Exceeds bytes/ops/chunk limits | Split smaller if semantics allow |
| Infrastructure failover | Leader/coordinator/primary switch | Retry per SDK policy and idempotency preconditions |
| Cancellation | Client/job stopped | Stop, propagate interrupt, checkpoint verified items |

### 20.2. Never Treat an Exception Class as a Complete Business State

A bulk exception can carry:

~~~text
write error at row 17
write concern error
partial success count
network stack trace
~~~

Catching `RuntimeException` and returning `FAILED_ALL` risks losing committed records or causing duplicate replays. Conversely, inspecting only row 17's error and assuming all other rows succeeded is wrong when unknown outcomes exist.

Every adapter must translate **its own store's** response into a carefully defined outcome model with `UNKNOWN` whenever proof is absent.

### 20.3. Bulk Retries Differ from Simple HTTP Retries

For DynamoDB:

~~~text
HTTP request succeeds:
  UnprocessedItems = [A, B]
  -> retry ONLY A, B.
~~~

For search Bulk:

~~~text
HTTP 200; body.items:
  A: 201 -> done
  B: 429 -> retry
  C: 400 mapping -> quarantine
~~~

For MongoDB ordered bulk:

~~~text
Write error at op 2:
  op 0..1 may have been acknowledged;
  op 3..N not attempted in ordered command.
  -> resolve op 2, decide if/when to resume tail.
~~~

For Cassandra batch timeout:

~~~text
No per-statement row-success list guaranteed.
  -> reconcile by keys/revisions and consistency policy,
     never rely on a Mongo-like count.
~~~

Never apply one generic loop "retry the whole list until no exception" across all drivers.

### 20.4. Error Paths Must Be Resumable After Restart

For multi-million-record imports, state cannot live solely in Java memory. A checkpoint record might store:

~~~json
{
  "jobId": "import-2026-11-29-03",
  "partition": 8,
  "inputCursor": "offset-201500",
  "lastDurableCheckpoint": "offset-201000",
  "schemaVersion": 3,
  "deadLetterCount": 12
}
~~~

**Note:** `lastDurableCheckpoint` may only advance to a position where every prior required operation is completed/quarantined per policy. When operations in a batch finish out of order, track **acked IDs or a contiguous ack frontier** rather than committing the cursor from the highest finished offset.

For example, offsets 100, 101, 102, 103: 100/101/103 succeeded while 102 is retrying. The safe contiguous-prefix checkpoint remains 101 (or equivalently "next position 102"), **not 103**. Committing 103 risks losing operation 102 on crash.

## 21. Benchmarking: Is Unordered Actually Faster Than Ordered?

### 21.1. Define the Measurement Question First

Suppose the engineering team evaluates:

~~~text
MongoDB BulkWriteOptions.ordered(true)
    vs
MongoDB BulkWriteOptions.ordered(false)

Dataset:
    5 million documents, varying sizes
    4 tenants, one tenant accounts for 60% of traffic
    2% duplicate keys in import

Workload:
    insert-only, update-only, mixed insert/update
    500/2,000/5,000 ops per chunk (test only if within limits)
    8/32/64 concurrent tasks

Metrics:
    ops/s confirmed
    p95/p99 batch latency
    retries, errors, throttling, CPU, RAM, I/O
    durability/read-after-write correctness
~~~

This is a **proposed test scenario**, not performance results or a recommendation to use 5,000-op chunks everywhere. Start with safe load in staging and adjust to server request/byte limits, network, and resources.

### 21.2. Variables That Must Remain Equal

When comparing:

1. Same document count, sizes, key distribution, unique indexes, and validation.
2. Same write concern/read concern, driver version, topology, and connection pool.
3. Same retry budget and definition of successful operations.
4. Same error/duplicate ratio (or test zero-error case separately).
5. Same query/transaction mechanisms if used in real workflows.
6. Same client host/zone/network type, measuring end-to-end time in Java.
7. Same partial-outcome handling and data reconciliation, never "ignoring errors" for one candidate.

If you switch from ordered to unordered while also weakening write concern, adding connections, and skipping error checks, the benchmark **does not prove** unordered caused the improvement.

### 21.3. Hypothetical Illustrative Results Table

| Mode | Confirmed ops/s | p95 batch | Duplicate errors | Unknown outcomes |
|---|---:|---:|---:|---:|
| Ordered, batch 250 | 8,000 | 180 ms | 2% operations | 0.1% attempts |
| Unordered, batch 250 | 11,500 | 155 ms | 2% operations | 0.1% attempts |
| Unordered, batch 2,000 | 10,900 | 710 ms | 2% operations | 0.5% attempts |

**All numbers in this table are hypothetical for interpretation practice**, and do not mean MongoDB is always 43.75% faster with unordered. At batch 2,000, throughput can drop due to memory/latency/retries despite fewer round trips. Evaluate by **work confirmed validly completed per second**, not merely requests sent.

### 21.4. Beware of Coordinated Omission

A benchmark harness with 20 threads where each thread only sends a new request after the previous one completes will automatically slow down request generation when the DB stalls, making p99 look cleaner than real production load. Measure with proper arrival rates/queue waits, separating:

~~~text
request accepted at API
time waiting in queue
time waiting for connection
time in database
time mapping error/result
time until offset/checkpoint committed
~~~

If most time sits in queueing/serialization, flipping `ordered` may not solve the bottleneck.

### 21.5. Estimating Retry Amplification

Suppose 1,000 operations are attempted, 10% require retrying, and 20 attempts yield unknown outcomes:

~~~text
Total operation attempts >= 1,000 + 100

Useful throughput =
  number of operation IDs confirmed succeeded / time

Attempt throughput =
  number of attempts (including retries) / time
~~~

These are two distinct metrics; high attempts/s can mask a system spinning in "retry loops" without forward progress. A worker without attempt caps can cause cascading overload even when individual requests are brief.

## 22. Testing Execution Modes and Partial Outcomes

### 22.1. Store-by-Store Test Matrix

| Store / case | How to construct | What to verify |
|---|---|---|
| Mongo ordered duplicate | Insert A, B, duplicate A, C | Stops at write error; C unattempted; A/B not rolled back |
| Mongo unordered duplicate | Same input in clean test fixture | C attempted where appropriate; duplicate reported by index |
| Mongo partial update no match | Wrong version filter | Not a write error; matched count differs from business requirement |
| Mongo unknown outcome | Drop ACK after some ops wrote | Reconcile by IDs/versions; no unsafe replay |
| Mongo sharded independent keys | Inputs spread across shards | Compare throughput/partial errors; no cross-shard order claims |
| Redis pipeline one command error | `SET`, wrong-type `INCR`, `SET` | Error in one future does not roll back other futures |
| Redis `MULTI` runtime error | One command hits `WRONGTYPE` at `EXEC` | Prior commands applied; no traditional rollback |
| Redis `WATCH` conflict | Two clients modify same watched key | One client's transaction does not apply; retry guarded |
| Redis Cluster cross-slot | Multi-key op spanning slots | Classify error/routing; never treat pipeline as multi-key tx |
| Cassandra same-partition unlogged | Two rows with different clustering keys | Writes exact rows; statement order not used as history order |
| Cassandra logged multi-partition | Coordinator failure/timeout | Reconcile eventual completion; no multi-partition isolation promise |
| Cassandra counter replay | Retry same increment after lost ACK | Detects double-count risk; never blindly retry |
| Neo4j `UNWIND` duplicate key | Two rows sharing order ID | Never rely on row position to determine final state |
| Neo4j managed tx retry | Inject retryable error | Callback produces no external side effects outside Neo4j |
| Neo4j chunked transactions | Fail 3rd chunk | First two chunks may already commit; clean restart/replay |
| Dynamo BatchWrite throttled | Some items Unprocessed | Retry only `UnprocessedItems` with backoff/jitter |
| Dynamo BatchGet ordering | Request IDs A,B,C, receive C,A | Match by primary keys, not response position |
| Dynamo unconditional Put stale | Upsert rev 41 after rev 42 | Never use `BatchWrite` for version-guarded workflows |
| Search Bulk mixed response | One success, one 429, one 400 | Handle item statuses despite HTTP 200 |
| Search Bulk version conflict | Newer rev arrives before older rev | Does not regress source revision |
| All stores timeout | Disconnect after server commit | `UNKNOWN` handled properly, not reported failed-all |

### 22.2. Verify Invariants Instead of Only Status Codes

Meaningful test assertions:

~~~text
Invariant #1:
  no two order docs share a tenant+business ID.

Invariant #2:
  projection sourceRevision never regresses.

Invariant #3:
  an eventId never increments a counter twice.

Invariant #4:
  unauthorized tenant cannot read/write another tenant's batch.

Invariant #5:
  an operation is checkpointed only after its
  outcome is confirmed or permanently handled.
~~~

Verify outcomes against **final observable state** after workload finishes, rather than merely asserting the Java method did not throw.

### 22.3. Post-Crash Tests Must Persist State Across Restarts

~~~text
Given:
  Batch rows 1..100 with fixed operation IDs

When:
  Server accepts writes; Java worker is killed
  before checkpointing offset
  Worker restarts and replays the same batch

Then:
  Unapplied rows are not lost
  Side effects are not duplicated
  Checkpoint advances only across contiguous confirmed prefix
  Bad records are quarantined, no infinite retries
~~~

Calling the same method twice inside one Java process does not prove crash recovery after lost ACKs or process kills.

## 23. Unit Test for Revision-Based Replay Classification

### 23.1. Pure Decision Function Shared by Ordered and Unordered Consumers

~~~java
public final class MutationRevisionPolicy {
    public enum Decision {
        APPLY_NEWER,
        DUPLICATE_IDENTICAL,
        SKIP_STALE,
        INTEGRITY_CONFLICT
    }

    public static Decision evaluate(
            long appliedRevision,
            String appliedFingerprint,
            long incomingRevision,
            String incomingFingerprint
    ) {
        if (appliedRevision < 0 || incomingRevision <= 0) {
            throw new IllegalArgumentException(
                    "Invalid source revision");
        }
        if (incomingRevision > appliedRevision) {
            return Decision.APPLY_NEWER;
        }
        if (incomingRevision < appliedRevision) {
            return Decision.SKIP_STALE;
        }
        return java.util.Objects.equals(
                appliedFingerprint, incomingFingerprint)
                ? Decision.DUPLICATE_IDENTICAL
                : Decision.INTEGRITY_CONFLICT;
    }
}
~~~

### 23.2. JUnit 5 Covering Three Cases

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

public class MutationRevisionPolicyTest {
    @Test
    void newerSnapshotMayApply() {
        assertEquals(
                MutationRevisionPolicy.Decision.APPLY_NEWER,
                MutationRevisionPolicy.evaluate(
                        41, "old", 42, "new"));
    }

    @Test
    void oldSnapshotMustNotOverwriteNewer() {
        assertEquals(
                MutationRevisionPolicy.Decision.SKIP_STALE,
                MutationRevisionPolicy.evaluate(
                        42, "new", 41, "old"));
    }

    @Test
    void duplicateRequiresSamePayloadFingerprint() {
        assertEquals(
                MutationRevisionPolicy.Decision.DUPLICATE_IDENTICAL,
                MutationRevisionPolicy.evaluate(
                        42, "same", 42, "same"));
        assertEquals(
                MutationRevisionPolicy.Decision.INTEGRITY_CONFLICT,
                MutationRevisionPolicy.evaluate(
                        42, "same", 42, "different"));
    }
}
~~~

**Limitation:** This is only a unit test of the *decision rule*. It does not provide atomicity when two Java workers concurrently read `appliedRevision=41` and both attempt to write. The adapter must embed the guard into an operation/server transaction supported by the store, or enforce a single writer with a suitable recovery contract. For delta events, a snapshot revision policy alone is insufficient.

### 23.3. Integration Tests Must Exercise Actual Reordering

Do not merely mock `bulkWrite(ordered(false))` and assert the option flag. Integration tests should:

1. Use data with real unique constraints/conditional writes.
2. Run ordered and unordered independently on clean fixtures.
3. Inject errors at the beginning/middle/end.
4. Run multiple batches and concurrent workers on the same aggregate.
5. Verify responses/errors and final state by business ID.
6. Simulate network failures after partial server application if the test harness supports it.
7. Verify cache/search projections on event replay after crash.

**Never treat test speeds on a dev laptop as proof of production throughput.** Topology, write concern, CL, shard distribution, disk, and network heavily influence real behavior.

## 24. Incident Runbook: Import Fails Mid-Way

### 24.1. Symptoms

~~~text
Job: import-customers-2026-11-29-03
Input: 10,000 rows
Batch mode: unordered MongoDB bulk
App log:
    "failed at row 341"
    "network timeout at chunk 4"
    "retry scheduled"

Operator asks:
    How many customers were imported?
    Were any customers duplicated?
    Can we rerun the job?
~~~

Looking only at `failed at row 341` cannot answer these three questions. A chunk may have applied several operations before losing its ACK. Rerunning the whole job with non-idempotent inserts can trigger duplicate errors or duplicate records depending on unique constraints.

### 24.2. Investigation Steps

1. **Halt load growth:** pause producers or reduce concurrency if a retry storm is active.
2. **Capture identifiers:** job ID, chunk ID, operation IDs, index mapping, write concern, and failure timestamp.
3. **Classify server results:** if `MongoBulkWriteException` occurred, inspect write errors, error indexes, partial counts, and write concern errors; separate from total timeouts.
4. **Check checkpoints:** highest **contiguous** verified offset, not max processed offset.
5. **Read source/destination by stable business IDs**, using consistency strong enough for reconciliation.
6. **Classify:** applied, identical duplicate, conflict, unapplied, unknown, permanent schema failures.
7. **Reprocess selectively:** retry safe operations while preserving original request/event IDs and versions.
8. **Quarantine bad records:** report row/source key without logging raw PII.
9. **Final reconciliation:** compare unique record counts, revisions, totals, and remaining errors against the input contract.
10. **Resume normal operation:** reopen producers at controlled concurrency and monitor errors/lag.

### 24.3. Dangerous Actions

Avoid:

~~~text
DELETE the entire collection and re-import because one chunk failed.
Retry the entire batch containing non-idempotent INCR/counters.
Swap ordered=true to unordered=false and assume errors vanish.
Add sleep 10 seconds and declare the whole batch succeeded.
Ignore 409/duplicate key without inspecting existing payloads.
Advance checkpoint past a higher offset when an earlier event is unapplied.
Scale workers 10x while the DB is throttling.
~~~

A sound runbook **preserves succeeded state** and prevents other writers from blindly overwriting it.

### 24.4. Post-Incident: Root Cause Analysis with Metrics

| Question | Evidence source |
|---|---|
| Did the first error happen at client or server? | Driver/server logs, correlation ID, error code |
| Was it CPU/IO/pool-bound or a hot key? | Latency metrics, queue age, server resource metrics |
| Was there data skew by tenant/key? | Key distribution across permitted buckets |
| Was there retry amplification? | Attempts per operation ID, retry reason |
| Was write concern/consistency weaker than required? | Client config and readback consistency |
| Which operations were non-idempotent? | Operation types, event IDs, state transitions |
| Were events lost due to bad checkpoint commits? | Offset frontier, DLQ, source outbox |
| Was ordered/unordered choice appropriate? | Dependency graph, benchmarks, and actual errors |

Never rely on `p95` or isolated error logs alone to declare root cause; combine the evidence above.

## 25. Six Scenarios for Choosing Execution Mode

### 25.1. Case A — Importing 500,000 Independent Customers

**Requirement:** each customer has a unique `(tenantId,externalId)`. Some rows may duplicate due to the source file. Imports may complete valid rows and emit a report of failing rows.

**Approach:** MongoDB unordered bulk in bounded chunks, unique index, stable IDs, error index → original row mapping; retry only unknown/retryable operations with reconciliation.

**Why:** customer #1 need not exist before customer #2; one duplicate key must not block all valid rows.

**Must not forget:** unordered does not replace input validation or create a transaction; verify write concern and all permanent errors.

### 25.2. Case B — Transitioning Orders Through States

**Requirement:** `NEW → PAID → SHIPPED` with payment and inventory confirmation.

**Approach:** state transitions guarded by status/version at the authoritative store; execute the next step only after the previous precondition is confirmed. If multiple documents must be atomic, use a store-supported transaction or saga/outbox.

**Why:** MongoDB ordered bulk only orders sent operations, without guaranteeing the first update matched or forming a cross-service transaction. Unordered fails to guarantee write order altogether.

### 25.3. Case C — Writing 20,000 Telemetry Points per Second

**Requirement:** store time-series by device/time with independent points, deduplication, and time-ordered reads.

**Approach:** in Cassandra, partition/bucket by device/time; use bounded-concurrency writes, optionally unlogged batches for the **same partition** when appropriate, never huge cross-partition logged batches just to "speed up."

**Why:** read order comes from the clustering key, not statement submission order; at-least-once ingestion needs stable event IDs/duplicate policies.

### 25.4. Case D — Refreshing Redis Cache for 1,000 IDs

**Requirement:** independent cache keys, tolerating keys updating at slightly different moments.

**Approach:** Redis pipeline/bounded async commands with per-future results and appropriate TTLs/invalidations.

**Why:** cuts round-trips without needing transactions or an `ordered` flag. If one key fails, the others should not roll back.

**Note:** if the 1,000 keys truly share an atomic invariant, pipelining **cannot** satisfy it; Redis transactions/scripts work only within single-server/slot limits and supported semantics.

### 25.5. Case E — Loading 10,000 Neo4j Relationships

**Requirement:** create independent edges between existing nodes, respecting uniqueness/tenant policies.

**Approach:** appropriately sized `UNWIND` batches, `MERGE`, and constraints; use managed transactions per chunk when per-chunk atomicity is needed, or chunked transactions when partial commits are acceptable.

**Why:** Neo4j has no MongoDB `ordered` flag; `UNWIND` does not promise row order. If edge creation depends on a node not yet created, separate the node-creation phase and edge-creation phase, checking the earlier phase's results.

### 25.6. Case F — Syncing a Search Index from MongoDB Outbox

**Requirement:** each search document reflects the latest revision; events may arrive duplicated or out of order.

**Approach:** Search Bulk for multiple documents, inspect item results, enforce source revision guards, and checkpoint per event. Coalesce full snapshots per document if business semantics permit.

**Why:** Bulk creates no global ordering across concurrent requests; an older bulk finishing after a newer one will regress state without arbitration. Bulk HTTP 200 does not prove every action succeeded.

## 26. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Replacement |
|---|---|---|
| Equating ordered with transaction | Partial writes assumed rolled back | Separate order semantics from transaction scope |
| Using unordered for two dependent updates on the same document | Undetermined final state | Conditional update/version or separate phases |
| Using ordered without checking matched count | Next step runs even when earlier step matched nothing | Verify business preconditions, not only write errors |
| Using batching to bypass unique constraints | Duplicates under concurrency | Business key + unique/conditional guard |
| Retrying the entire batch on one bad schema row | Hot loop, wasted resources | Per-item errors, quarantine, selective retry |
| Retrying `$inc`/`INCR` after timeout without dedup | Double-incremented counter | Event ID ledger/conditional workflow |
| Using Cassandra logged batch across hundreds of partitions | Coordinator/batchlog overload | Bounded independent writes or partition redesign |
| Treating CQL `BATCH` as statement execution order | Broken last-wins behavior | Clustering keys and source revisions |
| Treating Redis pipeline as atomic | Partial state across commands | `MULTI/EXEC`/script or suitable workflow |
| Assuming Redis `MULTI/EXEC` rolls back on command runtime error | Unexpected persistent state | Validate types/invariants and handle errors |
| Assuming `UNWIND` preserves input order | Unpredictable row side effects | Version guards/transactions and proper query ordering |
| Running `CALL ... IN TRANSACTIONS` inside a managed transaction | Invalid API transaction context | Use implicit/chunking mode per Neo4j version |
| Using Dynamo `BatchWriteItem` for conditional updates | No per-item conditions | `UpdateItem` or `TransactWriteItems` |
| Mapping Dynamo `BatchGetItem` by response position | Mismatched data assigned to IDs | Match by primary keys |
| Treating Bulk HTTP 200 as all items succeeded | Silent partial data loss | Inspect `items[]`/`UnprocessedItems` |
| Dropping operation IDs after chunking | Cannot identify which source row failed | Stable operation IDs and local→global mapping |
| Treating timeout as failed-all | Duplicate replays/data loss | `UNKNOWN` + reconciliation |
| Checkpointing max finished offset | Skips unprocessed holes | Contiguous ACK frontier |
| "Increase batch size indefinitely for speed" | Memory, tail latency, retry spikes | Bound by bytes, ops, SLO, benchmarks |
| Putting raw PII in error logs/metrics | Data exposure | Structured error codes, redaction, audit |

## 27. Practice Exercises and Guiding Answers

### Exercise 1 — Error at the Third Operation

A MongoDB batch has five inserts: A, B, duplicate A, C, D. A unique index forbids duplicate A. With `ordered(true)`, are the two operations after the duplicate executed? Are inserts prior to the error rolled back?

**Answer:** Ordered bulk stops on a write error, so C and D are not attempted in that command; A and B acknowledged before the error **do not roll back automatically**. This is not a transaction.

### Exercise 2 — Does Switching to Unordered Make It "More Correct"?

Given the same input, the application wants to import as many valid rows as possible and report the duplicate. Can `ordered(false)` be used?

**Answer:** Yes, if inserts are independent, the unique constraint is enforced, and partial results are handled. Errors must be read by operation index without relying on completion order, and retries must be idempotent.

### Exercise 3 — Ordered, Yet the First Operation Does Not Match

Operations:

~~~text
0: Update Order WHERE status=PAID AND version=4
   SET status=SHIPPED, version=5
1: Insert ShippingNotification record
~~~

The order is currently at `version=6`, so the update matches nothing. Does `ordered` automatically halt before inserting the notification?

**Answer:** Not necessarily; an update with `matchedCount=0` can be a valid command rather than a write error. Check preconditions/results or use a conditional transaction/workflow rather than relying on the `ordered` flag.

### Exercise 4 — Two Updates on the Same Key

A Java list has `SET status=PAID` followed by `SET status=SHIPPED` in an unordered MongoDB bulk. Is the final result guaranteed to be `SHIPPED`?

**Answer:** No. Unordered gives no operation ordering guarantee; even with ordered, you still must guard against other writers interleaving. Use a CAS/versioned state transition or coordinate across proper phases.

### Exercise 5 — Redis Pipeline and Atomicity

A pipeline contains `SET a=1`, `INCR b` (where `b` holds a non-numeric string), and `SET c=3`. Does the `INCR` error roll back both `SET`s?

**Answer:** No. Pipelines lack atomic transactions/rollback; read each command's future/reply. For multi-key invariants, consider transactions/scripts within Redis Cluster limits.

### Exercise 6 — Does Redis `MULTI/EXEC` Roll Back All Errors?

A command inside `EXEC` fails with `WRONGTYPE`, while an earlier command ran. Does Redis undo the earlier command?

**Answer:** No traditional transactional rollback exists for per-command runtime errors. Redis prevents interleaving by external commands during `EXEC`, which is different from rollback-on-error.

### Exercise 7 — Does Cassandra `BATCH` Preserve Input Order?

Two inserts into the same partition with different `observedAt` values are sent in one CQL `UNLOGGED BATCH`. Do readers observe them in batch statement order or clustering key order?

**Answer:** By partition/clustering key model and query ordering. Never infer per-statement execution order from position inside a CQL `BATCH`.

### Exercise 8 — Cross-Partition Logged Batch

A team packs 400 writes across 400 partitions into a Cassandra `LOGGED BATCH` solely to raise throughput. Is this appropriate?

**Answer:** Generally no. Batch log/coordinator overhead can slow execution and cause timeouts; independent writes with bounded concurrency usually fit better. Logged batches ensure eventual mutation application, not bulk throughput tricks or multi-partition isolation.

### Exercise 9 — Is Neo4j `UNWIND` Ordered?

A list of rows contains order O-108 revisions 10 and 11. The query runs `UNWIND` and `SET o.status=row.status`. Is revision 11 guaranteed to win?

**Answer:** No; `UNWIND` row order is unguaranteed. Coalesce snapshots prior to batching or enforce source revision guards/conditional workflows alongside uniqueness constraints.

### Exercise 10 — DynamoDB `UnprocessedItems`

`BatchWriteItem` sends 25 operations; the response shows 18 processed and 7 in `UnprocessedItems`. Should all 25 be retried?

**Answer:** Retry only the requests in `UnprocessedItems` with backoff/jitter. If the whole request timed out with no response, the outcome is unknown and requires checking operation idempotency/versioning before replaying.

### Exercise 11 — Does `BatchGetItem` Return Positionally?

Input keys are A, B, C, while the response returns C, A. Is assigning response item 0 to request A right?

**Answer:** Wrong. DynamoDB does not guarantee response ordering; map by full primary key and check whether B does not exist or remained unprocessed (`UnprocessedKeys`).

### Exercise 12 — Elasticsearch Bulk Returns HTTP 200

A bulk response has `errors=true`, one 429 action, and one 400 mapping error. May the whole batch be checkpointed?

**Answer:** No. Retry the 429 action with backoff and version guard; quarantine/fix the mapping error; mark only qualifying events complete per policy without dropping unapplied records.

### Exercise 13 — Checkpoint with a Hole

Events at offsets 100, 101, 102, 103 are processed unordered. Offset 102 is retrying while the others succeeded. Can 103 be committed?

**Answer:** No if the checkpoint is a contiguous prefix. You may advance to 101, keeping 102 pending. You may persist a detailed ack bitmap/ledger and advance the frontier only once the hole resolves.

### Exercise 14 — Newer Source Revision vs. Older Backfill

A consumer already wrote Order rev 51 to search. A backfill job later sends rev 49 for the same document. Does turning on ordered mode in the importer help?

**Answer:** Not enough; these can be two separate requests/processes. Enforce version arbitration by `sourceRevision`/external version/OCC on the search store or a proper reconciliation protocol.

### Exercise 15 — Double-Incremented Counter

A Redis `INCR purchases:t1:o108` ran, yet Java lost the response and retried. The counter incremented twice. How to prevent this?

**Answer:** Never retry non-idempotent `INCR` without dedup/ledger. Store the event ID alongside the counter update in an atomic same-slot Redis script/transaction, or recompute the counter from authoritative events if the design permits.

### Exercise 16 — Small Pool, Huge Batch

Each worker sends a 10,000-document batch holding a connection for 5 seconds; 50 workers run concurrently and API p99 spikes. Should the pool be raised from 20 to 1,000?

**Answer:** Not by default. Measure bytes, server capacity, hot keys, queue wait, and mutation latency; shrink batch/concurrency and diagnose the bottleneck first. Expanding the pool does not guarantee throughput and can overload the server.

### Exercise 17 — Requiring All-or-Nothing for 12 Records

An app wants to create 12 records or none. The store has an unordered batch write API yet no transactions. Can all-or-nothing be promised?

**Answer:** No. You need a store-supported transaction within valid limits/scope, or to redesign the business workflow as a stateful saga/compensation with reconciliation; never cite the word batch to claim atomicity.

### Exercise 18 — Delta Events and Coalescing

Three events hit the same counter: `+1`, `+1`, `-1`. Can you keep only the final `-1` event when batching by key?

**Answer:** No, because these are **delta operations**—dropping earlier events corrupts the total. Coalescing works cleanly only for **full snapshots** with `sourceRevision`; deltas must fold all events (properly deduplicated) or move to canonical snapshot state.

### Exercise 19 — Choosing Ordering Scope

A stream has 10,000 customers, each with increasing revision events. Should you enforce ordering across the entire stream or per customer?

**Answer:** If customers are independent, preserve **per-customer ordering** and allow cross-customer concurrency. Still enforce source revision guards to prevent races across workers/batches.

### Exercise 20 — Unknown Outcome After Network Timeout

A client throws a timeout right after sending a batch of 200 inserts. Can all 200 be treated as failed and immediately resent with fresh IDs?

**Answer:** No. The server may have applied part or all of them. Fresh IDs will create duplicates; keep stable operation/business IDs, read back at sufficient consistency, and retry only missing/eligible items.

## 28. Production Checklist Before Choosing Ordered/Unordered

1. **Problem:** Have operations been listed and dependency/ordering/fail-fast needs explicitly asked?
2. **Store:** Does the API expose a true `ordered` flag or merely pipelines/transactions/batches with different semantics?
3. **Ordering unit:** Is ordering needed job-wide, per tenant, per aggregate, or per document?
4. **Independent keys:** Are different operations truly independent, sharing no unique index/lock contention?
5. **Atomicity:** Is all-or-nothing required? If so, which transaction scope supports it?
6. **Condition:** Is an unmatched update considered a business failure? Are matched/modified counts inspected?
7. **Retry semantics:** Are put/upsert/increment/append/delete idempotent by design?
8. **Stable IDs:** Does each operation/event have an ID, source revision, and fingerprint?
9. **Version guard:** Could backfill, retries, or concurrent writers regress data?
10. **Partial outcomes:** Does the adapter classify success/permanent/retryable/unknown/not-attempted?
11. **Error mapping:** Is `error index ↔ original input operation` preserved across chunking/sorting/filtering?
12. **Batch limits:** Are operation count, bytes, item size, deadlines, and topology limits controlled?
13. **Connection lifecycle:** Are driver/pool shared, and sessions/cursors/transactions short-lived per SDK rules?
14. **Backpressure:** Are queues/concurrency/batch sizes bounded to prevent retry storms on server throttling?
15. **Checkpoints:** Do checkpoints commit only the contiguous acknowledged frontier or complete ledger without skipping holes?
16. **Transactions:** Are ordered batches distinguished from transactions, and Cassandra logged batches from isolation?
17. **Redis:** Do pipelines read per-command replies, and `MULTI/EXEC`/scripts respect slot boundaries?
18. **MongoDB:** Is `ordered=true/false` deliberately justified, with duplicate errors and stop policies tested?
19. **Cassandra:** Are cross-partition logged batches avoided for throughput, and counter replays addressed?
20. **Neo4j:** Is `UNWIND` order never relied upon, with uniqueness/transaction/version semantics set?
21. **DynamoDB:** Are `BatchWrite` `UnprocessedItems` retried selectively without expecting per-row Updates/Conditions?
22. **Search:** Does Bulk read per-item errors, source revisions, and proper refresh semantics?
23. **Consistency:** Do readbacks use appropriate sources and consistency modes rather than treating GSI/search lag as rollback?
24. **Security:** Are tenant/ACL checks applied per mutation and secrets/PII scrubbed from error logs?
25. **Observability:** Are useful ops/s, batch latency, retries, error types, queue lag, and unknown outcomes tracked?
26. **Fault testing:** Have mid-batch errors, lost ACKs, crashes/replays, hot keys, failovers, and timeouts been tested?
27. **Recovery:** Are runbooks, DLQ/quarantine, stable checkpoints, reconciliation, and safe restarts ready?
28. **Benchmarks:** Have throughput and p95/p99 been proven on realistic data and real write concerns, not merely fewer round trips?

## 29. Official References for Implementation Verification

Limits and API details change across driver, service, and topology versions. During implementation, consult the docs for the **exact running version**:

- [MongoDB Java Sync Driver — Bulk Operations](https://www.mongodb.com/docs/drivers/java/sync/current/crud/bulk/) — `bulkWrite`, `WriteModel`, `ordered`, and error reporting.
- [MongoDB Manual — Bulk Write Operations](https://www.mongodb.com/docs/manual/core/bulk-write-operations/) — execution order, error handling, and server behavior.
- [Redis Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/) — sending multiple commands without waiting per round-trip.
- [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — `MULTI/EXEC`, `WATCH`, and error handling.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — CQL `BATCH`, logged/unlogged/counter, consistency, and thresholds.
- [Neo4j Cypher UNWIND](https://neo4j.com/docs/cypher-manual/current/clauses/unwind/) — unguaranteed row ordering.
- [Neo4j Java Driver Transactions](https://neo4j.com/docs/java-manual/current/transactions/) — managed/explicit/implicit transaction scopes and retries.
- [AWS DynamoDB BatchWriteItem API](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchWriteItem.html) — Put/Delete limits, `UnprocessedItems`, and atomicity.
- [AWS DynamoDB BatchGetItem API](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchGetItem.html) — keys, limits, and result ordering.
- [AWS DynamoDB TransactWriteItems API](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_TransactWriteItems.html) — transaction boundaries and conditions.
- [Elasticsearch Bulk API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-bulk.html) — action responses, errors, refresh, and indexing.
- [OpenSearch Bulk API](https://docs.opensearch.org/latest/api-reference/document-apis/bulk/) — corresponding OpenSearch specification.

Links are reference material; code correctness and quotas must be verified against actual dependencies and runtime environments. Never treat MongoDB 8.x, Elasticsearch 8.x, or current driver docs as automatically holding for older versions.

## 30. Conclusion: Guarantees Must Be Stated Before Optimizing Bulk Throughput

**MongoDB Bulk Write** provides explicit ordered/unordered choices: ordered stops on write errors and follows operation order, while unordered can continue past an error with no guaranteed execution order; **neither is a whole-batch transaction**. With **Redis**, pipelining cuts network round-trips yet is not atomic, and `MULTI/EXEC` carries its own transaction semantics. With **Cassandra**, `BATCH` serves mutation grouping and eventual durability of logged batches, not statement order enforcement or cross-partition write acceleration. With **Neo4j**, `UNWIND` promises no row ordering and transaction boundaries govern atomicity. With **DynamoDB** and **search Bulk**, partial outcomes must be processed via `UnprocessedItems` or per-item results rather than guessed from request-level status.

A sound decision sequence:

~~~text
1. Classify operations: independent or dependent?
2. Write down the atomicity/ordering/consistency the business needs.
3. Choose an API that genuinely provides that guarantee in your store.
4. If independent, test unordered/bounded parallelism where supported.
5. If dependent, preserve per-aggregate order or use transactions/CAS.
6. Design stable IDs, idempotency, and source-version guards.
7. Embrace partial failures and UNKNOWN with retries/reconciliation.
8. Checkpoint only what is validly confirmed.
9. Measure useful throughput, p95/p99, cost, and failure recovery.
~~~

**The ultimate goal is not packing as many writes as possible into one request**, but enabling the Java system to **write accurately, never lose updates, never duplicate effects, and recover cleanly on errors**, while harnessing concurrency wherever operations are genuinely independent.
