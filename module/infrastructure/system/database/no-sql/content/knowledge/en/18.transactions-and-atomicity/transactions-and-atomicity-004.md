# Distinguishing Transport-Optimized Batches from Atomically Guaranteed Batches

## 1. Is a Single Request Containing Multiple Operations a Transaction?

Suppose a retail application needs to write 100 order line items. Instead of sending 100 separate requests to the database, the application groups them into a single **batch** call. This typically reduces network overhead and increases throughput.

However, if the 61st operation fails, what happens to the first 60 operations?

- The first 60 operations may already have succeeded while the remaining 40 have not run.
- Some operations may be executed out of submission order.
- Individual operation successes and failures may be returned inside a batch result payload.
- The database may provide a **transaction** mechanism guaranteeing the entire group changes together or nothing changes.
- A system may call a feature an **atomic batch**, yet its atomicity scope applies only within a single partition without general isolation across multi-partition reads.

These behaviors cannot be inferred merely from a method name containing Batch, Bulk, or Pipeline.

**Core question of this lesson:** When grouping multiple operations into a single call, are we **optimizing data transport** or requesting **an atomic unit of change**?

This lesson belongs to the **Transactions and Atomicity** chapter of the **Database NoSQL** module. Examples examine MongoDB, DynamoDB, Redis, Cassandra/ScyllaDB, and Elasticsearch/OpenSearch, using business scenarios in payments, inventory, orders, and activity logs to demonstrate safe design.

After studying this lesson, you will be able to:

1. Distinguish batches, pipelines, bulk APIs, transactions, and atomicity scopes.
2. Read the actual guarantees of an API instead of guessing from its name.
3. Analyze partial failures, timeouts, and retries after batches.
4. Choose performance batches or transactions based on business invariants.
5. Design idempotency, conditional writes, outboxes, sagas, or reconciliation when transactions lack sufficient scope.
6. Measure latency, throughput, and write amplification without equating speed with correctness.

## 2. Two Completely Different Meanings of “Batch”

### 2.1. Batch for Optimizing Data Transport

A **transport/performance batch** groups multiple operations into a single request or transmission stream:

~~~text
Without batching:
Client -> PUT A -> ACK
Client -> PUT B -> ACK
Client -> PUT C -> ACK

With batching:
Client -> [PUT A, PUT B, PUT C] -> Result
~~~

Primary goals:

- Reduce network round trips (RTTs).
- Reduce per-call request setup, protocol parsing, and authentication overhead.
- Increase operations submitted per unit of time.
- Potentially allow the driver/server to group work more efficiently.

**No default atomic guarantee:** If A and B succeed while C fails, the system may retain A and B.

### 2.2. Batch with Atomic Guarantees

An **atomic batch / transactional group** carries a contract that the group of changes is applied as a single unit:

~~~text
Transaction [PUT A, PUT B, PUT C]
  -> COMMIT: the entire group takes effect within the guaranteed scope.
  -> ABORT: none of the group's operations are committed.
~~~

The primary goal is **preserving business invariants** across multiple operations. For example, a funds transfer requires both debiting and crediting balances according to defined rules, rather than leaving a one-sided debit.

However, **atomicity does not equal full ACID**. A group called atomic may not provide snapshot isolation, serializability, or cross-service transactions. Always inspect both scope and isolation level.

### 2.3. Both Forms of Batching Can Coexist

A transaction may contain multiple operations transmitted efficiently in one call; those are two independent dimensions:

~~~text
Property 1: Are requests grouped to reduce RTT?
Property 2: Is the group of operations guaranteed to be atomic?
~~~

This yields four combinations:

| | No group-wide atomic guarantee | Group-wide atomic guarantee |
|---|---|---|
| Multiple requests | Ordinary independent commands | Transaction spanning multiple requests within a transaction session |
| One request / batch | Bulk write, pipeline, throughput-oriented batch API | Transaction API accepting a list of actions |

**One request is not proof of a transaction. Multiple requests also do not automatically mean there is no transaction**, if the database supports opening a transaction session and committing later.

## 3. What Is Atomicity? Do Not Confuse It with Other Guarantees

### 3.1. Atomicity

In a transaction with true atomic guarantees, the group of changes is treated as **a single commit or abort unit** within the defined scope.

An intended transaction:

~~~text
Deduct wallet A balance: 100,000
Credit wallet B balance: 100,000
~~~

If the transaction aborts, it must never leave wallet A debited while wallet B has not received the funds.

In practice, distinguish **in-flight**, **committed**, **rolled back / aborted**, and **unknown outcome due to timeout**. Even when the server has atomic transactions, the client may miss the commit response.

### 3.2. Isolation

**Isolation** describes how other transactions or operations observe changes while the group executes.

Suppose A and B are being updated:

~~~text
T1: update A
T1: update B

T2: read A, read B
~~~

If the mechanism guarantees only eventual atomicity without **multi-item isolation**, T2 may temporarily observe the new A alongside the old B, depending on the system.

An ACID transaction with an appropriate isolation level prevents specific anomalies, yet **not every NoSQL transaction is serializable across all read paths or across all Regions**.

### 3.3. Consistency

**Consistency** has at least two easily confused meanings:

- **Transaction consistency:** Business invariants hold across operations, e.g., non-negative balances, valid order statuses.
- **Replica/read consistency:** Whether reads return the latest data, whether replicas have converged, strong vs. eventual reads.

A transaction committing on the source table does not mean every **GSI, cache, and search index** updated instantaneously.

### 3.4. Durability

**Durability** describes whether committed data survives failures within the system's promised fault model. Durability cannot be inferred merely from sending a bulk request.

For example, a non-atomic batch may contain individually durable writes: A committed and survived a crash while B failed. That gives durability for A, not atomicity for the group.

### 3.5. Quick Comparison Table

| Property | Question |
|---|---|
| Batching | Are multiple operations grouped to reduce overhead? |
| Atomicity | Does the group commit/abort as one unit? |
| Isolation | Which intermediate states can other transactions observe? |
| Business consistency | Are invariants protected? |
| Read consistency | Can readers observe stale copies? |
| Durability | Are committed mutations retained per the failure contract? |
| Idempotency | Does resending the same request duplicate side effects? |

Sound design answers **each question individually**, rather than just noting “batch = true.”

## 4. How Is Transport Optimized?

### 4.1. Round-Trip Cost

Suppose each request incurs network latency \(L\), while server-side processing per operation takes \(s\). With \(n\) sequential requests, a very simple model is:

\[
T_{\text{sequential}} \approx n(L+s).
\]

If \(n\) operations are grouped in one request with similar per-operation server processing:

\[
T_{\text{batch}} \approx L + ns + T_{\text{serialize}} + T_{\text{response}}.
\]

Illustrative example:

~~~text
n = 100 operations
RTT L = 8 ms
Server processing s = 0.5 ms/operation

100 sequential requests:
  100 x (8 + 0.5) = 850 ms

1 batch, excluding serialization:
  8 + 100 x 0.5 = 58 ms
~~~

This is strictly an **idealized model**, not a benchmark of any specific database. Client concurrency, connection pooling, server parallelism, large payloads, rate limits, replica ACKs, and transaction coordination all alter real results.

### 4.2. Pipelining Differs from Batching

**Pipelining** allows sending multiple commands without waiting for each individual response:

~~~text
Client: CMD A -> CMD B -> CMD C
Server:          ACK A -> ACK B -> ACK C
~~~

The commands can still be **independent commands**, processed sequentially per the system's semantics.

A **batch request** is a single call containing a list of operations. Both reduce round trips, and neither creates a transaction on its own.

### 4.3. Concurrent Submission Is Not a Transaction Either

A client can fire 100 asynchronous `PutItem` calls concurrently to cut wall-clock time. That does not mean all 100 `PutItem` calls succeed or fail together.

Therefore, distinguish:

- Sequential execution.
- Concurrent execution.
- Pipelined execution.
- Bulk/batch API.
- Transactional execution.

These are **ways of organizing execution**, whereas atomicity is a **correctness contract**.

### 4.4. Oversized Batches Can Backfire

An oversized batch can:

- Exceed request size or action-count limits.
- Increase serialization time and temporary memory usage.
- Hit timeouts or throttling.
- Make retries expensive.
- Cause hot partitions or lock contention.
- Make it harder to determine which items succeeded.
- Lengthen transactions and increase conflicts when used inside a transaction.

Thus **batch size has a workload-specific optimum**, not “bigger is always faster.”

## 5. A Partial-Failure Scenario

An application writes three items:

~~~text
1. PUT order O1001
2. PUT audit event E1001
3. PUT notification N1001
~~~

Suppose the notification item is invalid or its storage partition is temporarily overloaded.

With a **transport-optimized batch**:

~~~text
O1001: SUCCESS
E1001: SUCCESS
N1001: FAILED
~~~

The dataset can end up in a partial state. The application must decide whether to retry `N1001`, enqueue it, or handle it via a separate process.

With an **atomic transaction within the supported scope**:

~~~text
COMMIT all three
or
ABORT all three
~~~

Yet even that transaction **does not cover** sending an external email or pushing a webhook to another service simply because those calls sit in the same application function.

**Rule:** Before picking a batch API, ask: “If an operation in the middle of the group fails, what remaining states are acceptable?”

## 6. Identify Business Invariants Before Choosing an API

### 6.1. Invariants Requiring Atomicity

For example, a ticketing system has:

~~~text
Seat S101:
  status = AVAILABLE

Booking B1001:
  status = CONFIRMED
~~~

A rule:

> There must never be a CONFIRMED booking for seat S101 while the seat remains sellable concurrently to another booking.

The application may require conditional writes or a transaction to ensure only one booking claims the seat. Sending two `Put`/`Update` operations in a non-atomic batch can create the booking without marking the seat, or vice versa.

### 6.2. Invariants Not Requiring Instantaneous Copies Everywhere

For example, after creating an order, the application wants to update an analytics table:

~~~text
Order O1001 -> committed at source.
DailySalesSummary -> may lag by a few seconds.
~~~

You do not necessarily need a synchronous transaction between the source and analytics. An event/outbox driving an asynchronous projection may serve far better, provided retries and reconciliation exist.

### 6.3. Differences in Goals

| Scenario | Typical Need |
|---|---|
| Ingest 100,000 independent logs | Throughput, per-item failure handling |
| Create many independent products | Bulk API with idempotent keys and retries |
| Transfer funds between two accounts | Appropriate atomicity/isolation and balance checks |
| Deduct stock and confirm order | Conditional write / transaction per data scope |
| Update search after product creation | Eventual projection often acceptable |
| Increment view counts | Batching/aggregation, balancing tolerances and retries |
| Write source and outbox event | Must commit together when using classic outbox |

No single API fits every row in this table.

## 7. MongoDB: `insertMany` and `bulkWrite` Do Not Create Multi-Document Transactions

### 7.1. `insertMany`

Example in the MongoDB shell:

~~~javascript
db.products.insertMany(
  [
    { _id: "P101", name: "Pen", stock: 50 },
    { _id: "P102", name: "Notebook", stock: 80 },
    { _id: "P103", name: "Ruler", stock: 20 }
  ],
  { ordered: true }
);
~~~

One call contains three insert operations. This reduces overhead compared to calling `insertOne` three times.

**No automatic multi-document atomicity:** If document `P102` violates a unique index, inserts before the error may already have succeeded. When `ordered: true`, the driver/server processes under ordered semantics and halts subsequent operations after the error; it **does not roll back** documents already written earlier.

### 7.2. `ordered` Differs from `atomic`

Two common options:

- **ordered: true:** Operations follow the requested order; upon error, the batch stops under the ordered contract.
- **ordered: false:** Operations may execute out of the submitted order, and one item's error does not necessarily halt other items.

**Neither `ordered` nor `unordered` turns a bulk call into an atomic transaction.**

Example:

~~~text
ordered=true:
  A SUCCESS
  B FAILED
  C NOT ATTEMPTED

ordered=false:
  A SUCCESS
  B FAILED
  C SUCCESS
~~~

This is an illustrative scenario; exact outcomes depend on error types, batching, sharding, and driver behavior.

### 7.3. `bulkWrite` Combining Multiple Operation Types

~~~javascript
db.products.bulkWrite(
  [
    {
      updateOne: {
        filter: { _id: "P101" },
        update: { $set: { stock: 49 } }
      }
    },
    {
      insertOne: {
        document: {
          _id: "P104",
          name: "Eraser",
          stock: 30
        }
      }
    },
    {
      deleteOne: {
        filter: { _id: "P103" }
      }
    }
  ],
  { ordered: false }
);
~~~

`bulkWrite` can optimize multiple write operations in one call. Yet some operations succeeding does not create an **undo mechanism for the remaining operations**.

### 7.4. Single-Document Atomicity

MongoDB provides atomicity for write operations on **a single document** per its semantics. For example:

~~~javascript
db.orders.updateOne(
  { _id: "O1001", version: 5 },
  {
    $set: { status: "CONFIRMED" },
    $inc: { version: 1 }
  }
);
~~~

Checking `version` and updating two fields of the document is one atomic operation at document scope. That differs from wanting `Orders`, `Stock`, and `Audit` documents to update atomically together.

### 7.5. Use Transactions When Multiple Documents Must Commit Together

Conceptual example with the MongoDB Node.js driver:

~~~javascript
const session = client.startSession();

try {
  await session.withTransaction(async () => {
    const seatResult = await db.collection("seats").updateOne(
      { _id: "S101", status: "AVAILABLE" },
      { $set: { status: "RESERVED", bookingId: "B1001" } },
      { session }
    );

    if (seatResult.matchedCount !== 1) {
      throw new Error("Seat already reserved");
    }

    await db.collection("bookings").insertOne(
      {
        _id: "B1001",
        seatId: "S101",
        status: "CONFIRMED"
      },
      { session }
    );
  });
} finally {
  await session.endSession();
}
~~~

This example requires a MongoDB environment supporting transactions and proper session configuration. Once the transaction commits, changes inside the transaction scope are atomic under MongoDB guarantees.

**Note:** The `withTransaction` callback may be retried by the driver in certain situations. Never place external side effects—such as sending email, charging via another API, or emitting non-idempotent messages—inside the callback assuming it executes only once.

### 7.6. Transactions Have a Cost

Multi-document transactions can increase:

- Resource retention duration and conflicts.
- Commit latency.
- Oplog/journal and replication load.
- Retry/abort risk under multi-client contention.
- Complexity when transactions grow long or bundle too many operations.

Therefore, if an invariant fits naturally in **one document**, a single-document operation is often simpler than a multi-document transaction. Still, never cram everything into one giant document just to dodge transactions.

## 8. DynamoDB `BatchWriteItem`: Optimizes Multiple Puts/Deletes, Can Partially Succeed

### 8.1. Primary Function

**`BatchWriteItem`** lets you send multiple Put or Delete requests in a single call. This API is built for efficient bulk operations, such as loading or deleting many independent items.

Commonly known limits:

- Up to **25 Put/Delete requests** per `BatchWriteItem` call.
- Maximum total request size per API limits, commonly stated as **16 MB**.
- Each item must obey DynamoDB's item size limit, typically **400 KB**.
- **Does not support `UpdateItem` or `ConditionExpression`** inside Put/Delete items of `BatchWriteItem`.

Verify these thresholds against current service/SDK documentation, as API limits can evolve over time.

### 8.2. Not a Group-Wide Transaction

Suppose you send:

~~~text
BatchWriteItem:
  Put P101
  Put P102
  Put P103
  Delete P090
~~~

If part of the batch is throttled or unprocessed, other parts may already have succeeded. DynamoDB returns **`UnprocessedItems`** for requests not processed inside a request-level successful response.

Never interpret **HTTP success** on `BatchWriteItem` as “every item was written.”

### 8.3. AWS SDK for JavaScript v3 Example

~~~javascript
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import {
  DynamoDBDocumentClient,
  BatchWriteCommand
} from "@aws-sdk/lib-dynamodb";

const docClient = DynamoDBDocumentClient.from(
  new DynamoDBClient({ region: "ap-southeast-1" })
);

let pending = {
  Products: [
    {
      PutRequest: {
        Item: { PK: "PRODUCT#P101", SK: "META", stock: 50 }
      }
    },
    {
      PutRequest: {
        Item: { PK: "PRODUCT#P102", SK: "META", stock: 80 }
      }
    }
  ]
};

const response = await docClient.send(new BatchWriteCommand({
  RequestItems: pending
}));

pending = response.UnprocessedItems ?? {};
// If pending still contains requests, the application must retry with backoff/jitter.
~~~

This snippet demonstrates reading `UnprocessedItems`, not a full production retry wrapper. `BatchWriteItem` can also fail at the whole-request level in other cases; applications must distinguish **request-level errors** from **item-level unprocessed items**.

### 8.4. Retrying `UnprocessedItems`

A conceptual loop:

~~~text
pending = originalBatch
attempt = 0

while pending not empty:
    response = BatchWriteItem(pending)
    pending = response.UnprocessedItems

    if pending empty:
        break

    attempt += 1
    if attempt > maxRetries:
        storeFailureForReconciliation(pending)
        break

    sleep(exponentialBackoffWithJitter(attempt))
~~~

Never retry in a tight loop without delay: it amplifies throttling and adds load. Also enforce total time budgets, metrics, dead-letter queues, or job tables so unprocessed items never disappear silently.

### 8.5. `BatchWriteItem` Can Overwrite Existing Items

A `PutRequest` in `BatchWriteItem` does not support a “create only if absent” condition. If an item with the same PK/SK already exists, the Put overwrites it per `PutItem` semantics.

If you need **create-if-absent**, **compare-and-set**, or **version checks**, use a conditional write API rather than `BatchWriteItem` alone.

### 8.6. Do Not Infer Atomicity from JSON Structure

`RequestItems` is a single JSON object containing multiple requests, but that is a **data-exchange format**, not a promise to roll back if one item fails.

## 9. DynamoDB `TransactWriteItems`: Multi-Item Transactions Within Supported Scope

### 9.1. Different Goal from `BatchWriteItem`

**`TransactWriteItems`** is built for groups of operations requiring atomicity within DynamoDB's supported transaction scope. It can combine:

- `Put`.
- `Update`.
- `Delete`.
- `ConditionCheck`.

Within a transaction, conditions are evaluated per contract and the write group commits or aborts as one unit.

Common limits to remember are **up to 100 actions targeting up to 100 distinct items** and a total transaction item size limit per the API, commonly stated as **4 MB**. You cannot target the same item with two actions in one `TransactWriteItems` call. Verify documentation for your current service version.

### 9.2. Seat-Booking and Booking-Creation Example

~~~javascript
import {
  DynamoDBDocumentClient,
  TransactWriteCommand
} from "@aws-sdk/lib-dynamodb";

await docClient.send(new TransactWriteCommand({
  TransactItems: [
    {
      Update: {
        TableName: "Tickets",
        Key: {
          PK: "SEAT#S101",
          SK: "META"
        },
        UpdateExpression: "SET #status = :reserved, bookingId = :bid",
        ConditionExpression: "#status = :available",
        ExpressionAttributeNames: {
          "#status": "status"
        },
        ExpressionAttributeValues: {
          ":reserved": "RESERVED",
          ":available": "AVAILABLE",
          ":bid": "B1001"
        }
      }
    },
    {
      Put: {
        TableName: "Tickets",
        Item: {
          PK: "BOOKING#B1001",
          SK: "META",
          seatId: "S101",
          status: "CONFIRMED"
        },
        ConditionExpression: "attribute_not_exists(PK)"
      }
    }
  ],
  ClientRequestToken: "booking-B1001-attempt-1"
}));
~~~

Assuming the seat item starts with status `AVAILABLE` and the booking does not exist yet, if either the seat hold or booking creation fails its condition, the transaction will not commit half of the two changes.

`ClientRequestToken` supports idempotency within the scope, time window, and conditions defined by DynamoDB; it is **not an eternal idempotency key** across all systems. The application should still maintain a unique `bookingId` and clear business state.

### 9.3. Direct Comparison

| Property | `BatchWriteItem` | `TransactWriteItems` |
|---|---|---|
| Goal | Throughput, grouping Put/Delete | Atomic guarantees across multiple actions |
| Put/Delete | Yes | Yes |
| Update/ConditionCheck | No | Yes |
| Per-item conditions | Not via `BatchWriteItem` | Yes |
| Partial success results | Possible `UnprocessedItems` | Transaction commits/aborts within scope |
| Common limits | 25 requests, ~16 MB max request | 100 actions/100 items, ~4 MB total |
| Cost | Suits independent data | Coordination/transaction capacity and conflicts |
| Retry path | Retry unprocessed subset and distinguish request errors | Retry by transaction state and idempotency |

### 9.4. Atomicity Does Not Extend Across All Services/Regions

`TransactWriteItems` is scoped to the DynamoDB transaction supported within that account/Region. It does not simultaneously commit sending an email, charging an external gateway, or writing a Redis cache on another host.

For Global Tables and multi-Region replication, inspect consistency modes and replica convergence separately. Never assume a transaction in Region A appears as an instant atomic snapshot across all Regions right after commit.

### 9.5. Transactions Do Not Automatically Make Retries Trivial

A client can time out after the server commits but before receiving the response. The application must resolve **unknown outcomes** and avoid double-booking using proper IDs and idempotency.

## 10. Redis Pipelining: Reduces RTT, Not a Transaction

### 10.1. Pipelining Independent Commands

For example, updating three counters:

~~~redis
INCR views:article:101
INCR views:article:102
INCR views:article:103
~~~

The client can send commands via a pipeline without waiting for each response. This reduces network latency across multiple round trips.

**There is no default pipeline-wide atomicity.** Another client can send commands that interleave between pipelined commands in the server's execution schedule, and one command's error does not roll back the others.

### 10.2. Partial Errors

Suppose:

~~~text
INCR keyA -> 11
INCR keyB -> WRONGTYPE
INCR keyC -> 7
~~~

Valid commands still succeed even when one command raises a data-type error. The application must inspect every individual response.

Never treat a single client-side flush of a Redis pipeline as proof that three `INCR` commands became a transaction.

## 11. Redis `MULTI/EXEC` and Lua: Closer to Atomic Execution, Still Bounded

### 11.1. `MULTI/EXEC`

Example:

~~~redis
MULTI
INCR counter:A
INCR counter:B
EXEC
~~~

In Redis on a compatible instance, `MULTI/EXEC` executes the queued commands sequentially as a block without other clients' commands interleaving during execution.

However, **Redis transactions do not provide general rollback if a command inside `EXEC` encounters a runtime error**.

For example:

~~~text
MULTI
SET keyA "done"
INCR keyB     # keyB currently holds a non-incrementable string
SET keyC "done"
EXEC
~~~

If `INCR keyB` raises a runtime type error during execution, the other commands may still be applied. Never confuse `MULTI/EXEC` with a SQL transaction that rolls back all runtime errors.

Errors when queuing commands before `EXEC` and errors during `EXEC` behave differently; handle each command's returned result individually.

### 11.2. `WATCH` and Optimistic Locking

Redis `WATCH` detects whether keys changed before `EXEC`, supporting optimistic transactions:

~~~text
WATCH balance:A
GET balance:A
... check balance on client ...
MULTI
DECRBY balance:A 100
INCRBY balance:B 100
EXEC
~~~

If a watched key changes under Redis's check rules, `EXEC` can abort, prompting the application to re-read and retry. Checking all conditions and runtime error paths must still be designed carefully; simply adding `WATCH` does not turn it into a complete monetary transaction across every topology.

### 11.3. Lua or Redis Functions

A server-side script running multiple Redis commands executes without interleaving from other scripts/commands within an instance, keeping checks and updates adjacent:

~~~lua
local available = tonumber(redis.call("GET", KEYS[1]) or "0")
local amount = tonumber(ARGV[1])

if available < amount then
  return {err = "INSUFFICIENT_STOCK"}
end

redis.call("DECRBY", KEYS[1], amount)
redis.call("SET", KEYS[2], ARGV[2])
return "OK"
~~~

**Note:** A script can still error after creating side effects; Redis does not automatically roll back prior changes before an error. Validate all conditions and types before risky writes, or redesign the operation.

Long scripts also block the Redis event loop; they are unsuitable for unbounded bulk processing.

### 11.4. Redis Cluster and Hash Slots

In Redis Cluster, multi-key transactions/scripts must obey key-partitioning constraints of the supported mechanism. Two keys in different hash slots may not execute together as one atomic unit as they would on a single node.

Example keys with hash tags:

~~~text
stock:{order1001}:sku42
booking:{order1001}:meta
~~~

They can be co-located deliberately via hash tags, yet co-locating too much data creates a hot slot. Never use hash tags to collapse all multi-tenant transactions into one giant partition.

## 12. Cassandra CQL `BATCH`: A Misleading Name

### 12.1. `BATCH` Is Not a Universal Bulk Loader for All Writes

Cassandra supports the syntax:

~~~sql
BEGIN BATCH
  INSERT INTO activity_by_user (
      user_id, activity_day, event_id, event_type
  ) VALUES ('L001', '2026-11-14', 1001, 'START');

  INSERT INTO activity_by_user (
      user_id, activity_day, event_id, event_type
  ) VALUES ('L001', '2026-11-14', 1002, 'FINISH');
APPLY BATCH;
~~~

This example assumes a table and columns with compatible types.

Never assume grouping **thousands of INSERTs across many partitions** into one `BATCH` is faster than sending driver-coordinated asynchronous writes. A multi-partition `BATCH` adds coordinator overhead, batchlog writes, and potential hotspots.

### 12.2. `LOGGED BATCH`

In Cassandra, a **logged batch** uses a batchlog mechanism to help ensure mutations in the batch are applied even if the coordinator fails; exact guarantees and atomicity scopes must be checked in the documentation for your version.

Idea:

~~~text
BEGIN LOGGED BATCH
  mutation partition A
  mutation partition B
APPLY BATCH
~~~

The batchlog helps ensure **the batch's mutations are eventually applied**, not a SQL transaction with snapshot isolation across multiple partitions.

If one replica/partition applies before another, a reader may observe **intermediate state** while the batch propagates, depending on consistency level and read timing.

### 12.3. `UNLOGGED BATCH`

~~~sql
BEGIN UNLOGGED BATCH
  UPDATE counters_demo SET value = 10 WHERE id = 'A';
  UPDATE counters_demo SET value = 20 WHERE id = 'B';
APPLY BATCH;
~~~

This example illustrates structure only, assuming `value` is a regular column type supporting normal `SET`, **not Cassandra's special counter column type**.

`UNLOGGED BATCH` skips the batchlog step of a logged batch. For mutations spanning multiple partitions, it must not be treated as having group-wide atomicity like a logged batch.

When all operations target the same partition, Cassandra applies partition-level optimizations and guarantees; you must still inspect the exact API's conditions, consistency, and isolation rather than calling any `BATCH` general ACID.

### 12.4. Why Is a Logged `BATCH` Still Not a SQL Money-Transfer Transaction?

Issues:

- No general multi-partition isolation equivalent to serializable transactions.
- Readers may observe intermediate state before mutations converge.
- `BATCH` does not simultaneously enforce non-negative balance invariants across two accounts.
- No general business rollback once mutations are dispatched across partitions.
- Coordination and batchlog overhead, especially for large batches.

**Logged-batch atomicity at the mutation-application layer must not be interpreted as an ACID transaction with instantaneous isolation across all partitions.**

### 12.5. Single-Partition vs. Multi-Partition Batches

| Case | Design Thinking |
|---|---|
| Multiple related mutations in one partition | Can leverage Cassandra `BATCH`/partition guarantees where appropriate |
| Multiple mutations in different partitions that must all apply | Evaluate logged batch and visibility/consistency limits |
| Load millions of independent items across partitions | Use prepared statements / driver-managed async writes with concurrency control; avoid giant `BATCH` |
| Conditional write needed within one partition | Evaluate lightweight transactions / `IF` and supported scope |
| Serializable ACID needed across multiple partitions | Never assume CQL `BATCH` solves it; revisit data model or use a suitable transactional store |

### 12.6. `COUNTER BATCH` Differs from Other Batches

Cassandra enforces specific rules and syntax for counter updates. You cannot freely mix arbitrary mutation types in one batch expecting standard transactional atomicity.

Check column types, CQL version, statement combinations, and execution limits before using.

### 12.7. ScyllaDB

ScyllaDB is compatible with many Cassandra CQL and batch concepts while having its own version/architecture optimizations and limits. Never assume identical `BATCH` syntax means identical costs, timeouts, or throttling behavior across all deployments.

## 13. Elasticsearch / OpenSearch Bulk API: Many Items, Many Results

### 13.1. Bulk Request

A Bulk API can index, update, or delete many documents in one request, typically formatted as **newline-delimited JSON (NDJSON)**:

~~~text
POST /_bulk
{"index":{"_index":"products","_id":"P101"}}
{"name":"Pen","stock":50}
{"index":{"_index":"products","_id":"P102"}}
{"name":"Notebook","stock":80}
{"delete":{"_index":"products","_id":"P090"}}
~~~

In real requests, NDJSON requires strict per-line formatting and a trailing newline per API specs. The example shows the action and payload lines for structural clarity.

### 13.2. HTTP Success Can Still Contain Item Failures

A response may look like:

~~~json
{
  "errors": true,
  "items": [
    {"index": {"_id": "P101", "status": 201}},
    {"index": {"_id": "P102", "status": 429}},
    {"delete": {"_id": "P090", "status": 200}}
  ]
}
~~~

This is an **illustrative response**, not a full real-world payload. The Bulk API returning HTTP 200 does not prove every document succeeded; inspect the `errors` flag and each item's status.

### 13.3. No Bulk-Wide Atomicity

Item `P101` may already be indexed even when `P102` fails with 429. Retries must target only failed items with backoff; never blind-retry the whole bulk if scripted updates like incrementing counters could execute twice.

### 13.4. Refresh Is Not a Transaction Commit

A document may succeed on the write path yet not appear immediately in search queries due to refresh intervals. Controlling refresh behavior governs change visibility per engine semantics; it **does not turn bulk into an atomic transaction**.

### 13.5. Search Indexes Are Not the Authoritative Source for Transactional Invariants

If you must guarantee “sell at most 1 seat,” never rely solely on two bulk index actions in a search engine to decide. Search is a read model suited for discovery; invariants must be enforced at the authoritative source.

## 14. Comparison Matrix of NoSQL APIs

| Product / API | Primary Goal | Group-Wide Atomicity? | Partial Failure | Watch Out For |
|---|---|---|---|---|
| MongoDB `insertMany`/`bulkWrite` | Group multiple writes | Not by default | Yes | `ordered` is not rollback |
| MongoDB multi-document transaction | Multiple writes commit together | Yes within transaction scope | Aborts/commits per semantics | Sessions, retries, contention |
| DynamoDB `BatchWriteItem` | Bulk load/delete | No | `UnprocessedItems` | No conditions/updates |
| DynamoDB `TransactWriteItems` | Multi-item invariants | Yes within supported scope | Transaction fails/aborts | Action/item/Region limits |
| Redis pipeline | Reduce RTT | No | Per command | Does not prevent interleaving |
| Redis `MULTI/EXEC` | Command group on instance | Uninterleaved during `EXEC`; no rollback of runtime errors | Runtime errors can leave other side effects | Not equivalent to SQL ACID |
| Redis Lua / Functions | Controlled server-side logic | Atomic execution per engine scope; no auto-rollback on script error | Partial side effects possible on script error | Cluster constraints, execution time |
| Cassandra `LOGGED BATCH` | Group mutations with batchlog | Cassandra-style atomicity, not SQL multi-partition isolation | Temporarily partially visible; eventual apply | Batchlog/coordination |
| Cassandra `UNLOGGED BATCH` | Group operations, useful in some single-partition cases | Not across multi-partition groups by default | Possible | Not an optimal bulk loader for every workload |
| Elasticsearch/OpenSearch Bulk | Index/delete/update many docs | No | Item-level status | Refresh and search visibility are separate |

The word “atomic” in this table must always be read alongside **scope, failure conditions, and isolation level**. The aim is not to rank products as “strong” or “weak,” but to match the right tool to a concrete invariant.

## 15. What Bottlenecks Can Multi-Partition Batches Hit?

### 15.1. One Request, Many Nodes

Suppose 100 items have different partition keys:

~~~text
Batch request 100 items
     |
     v
Coordinator / Gateway
     |----> Node A (30 items)
     |----> Node B (20 items)
     |----> Node C (50 items)
~~~

From client to server, it looks like one request. Internally, the system still coordinates multiple shards, partitions, and nodes.

### 15.2. Throughput Depends on More Than Request Count

A batch can still be slow because of:

- A hot partition holding most of the items.
- Insufficient WCU/RCU or index capacity.
- Disk I/O or compaction backlogs.
- Lock or transaction conflicts.
- Replica lag.
- Request size or operation-count quotas.
- The coordinator waiting on the slowest shard.

Reducing client request count does not eliminate these underlying costs.

### 15.3. Large Batches and Backpressure

Continuously sending 25- or 100-item batches can still saturate capacity. Bound concurrency, handle throttling/backoff, and prevent queues from growing unboundedly.

A healthy ingestion pipeline tracks:

- Successful items/sec.
- Failed/unprocessed item counts.
- Retry ratio and retry age.
- p50/p95/p99 latency.
- Request sizes.
- Hot partitions/keys.
- CPU, disk I/O, and capacity utilization.

## 16. Retries: Harder When Outcomes Are Uncertain

### 16.1. Failure Before Server Processing

The client fails to connect and the server never received the request: retrying is generally simpler, provided you are confident no side effects occurred.

### 16.2. Failure After Partial Processing

Non-atomic batch:

~~~text
PUT A -> SUCCESS
PUT B -> SUCCESS
PUT C -> TIMEOUT or FAILED
~~~

Retrying the entire group can:

- Overwrite A/B if using unconditional Puts.
- Create duplicates if IDs are regenerated per attempt.
- Increment counters a second time.
- Send duplicate notifications/emails.

You must know which items succeeded, or make every operation **safe to repeat** via idempotency keys.

### 16.3. Transaction Commits, Response Lost

~~~text
Client sends COMMIT
Server COMMIT succeeds
Response lost on network
Client sees timeout
~~~

Here the client cannot assume “the transaction rolled back.” You need a way to distinguish **committed, aborted, and unknown**, using idempotency tokens, business state lookups, or API-defined retry contracts.

### 16.4. PUT, DELETE, and INCREMENT Behave Differently

~~~text
PUT key=K value=V       -> often repeatable to yield the same value,
                           but must account for versions and concurrent writes.

DELETE key=K            -> repeating often leaves the absent state,
                           but dangerous if K was reused.

INCREMENT counter       -> resending can increment twice.

APPEND event without ID -> resending can create duplicates.
~~~

Hence **idempotency depends on operation semantics**, not the word Batch.

## 17. Idempotency: Designing Safe Retries Without Doubling Effects

### 17.1. Stable Business Identifiers

Instead of generating a new `orderId` on each retry:

~~~text
First request:
  clientRequestId = REQ-778
  orderId = O1001

Retry request:
  clientRequestId = REQ-778
  orderId = O1001
~~~

The server can use a unique key or conditional insert to recognize an already-processed intent.

### 17.2. Idempotency Result Table

Conceptual schema example:

~~~text
IdempotencyRecord:
  tenantId
  requestId
  payloadHash
  status = PROCESSING | COMMITTED | FAILED
  resultReference
  createdAt
~~~

When a duplicate request arrives:

1. If `requestId` does not exist, create the record atomically under a condition.
2. If it exists with the same `payloadHash` and `COMMITTED`, return the prior result.
3. If the same `requestId` arrives with a different payload, return a conflict.
4. If stuck in `PROCESSING` too long, follow an unknown-state recovery procedure.

**Simply storing `requestId` inside JSON does not create idempotency**; it must be checked and enforced at the authoritative write point.

### 17.3. Idempotency and Deduplication Are Not Transactions

Idempotency prevents an effect from repeating on retry; transactions protect a group of effects from committing halfway. A system often needs **both**.

For instance, a seat-booking transaction can be atomic between `Seat` and `Booking`, while idempotency protects a client resending the same booking request after a timeout.

### 17.4. Version / CAS

With conditional updates:

~~~text
UPDATE item
WHERE item.version = 7
SET value=..., version=8
~~~

If a retry arrives when the item is already at `version=8`, the condition fails; the application needs to tell whether “I wrote this successfully earlier” or “another client updated it.”

A bare version check **is not always enough** to distinguish those cases; you may need an `operationId` or transaction log.

## 18. Single-Item vs. Multi-Item Atomicity

### 18.1. Smallest Atomic Unit of a System

Many NoSQL systems provide strong guarantees for a single document/item/row per their semantics, for example:

- MongoDB: a write operation on a single document is atomic.
- DynamoDB: a conditional write on one item is evaluated atomically with the write.
- Redis: a single command on the handling instance executes atomically in the event-loop model.
- Cassandra: provides mutation/row/partition guarantees depending on operation and consistency.

Those guarantees do not automatically extend across multiple documents, keys, partitions, or systems.

### 18.2. Group Invariants into One Item When Sensible

For example, an `Order` with small line items embedded in one document and updated as a unit. If line count is bounded, keeping them in one document simplifies atomicity.

However, if an order can contain 100,000 line items, embedding them all can breach size limits and create a hot document. Never ruin a data model merely to dodge a transaction.

### 18.3. Two-Item Case

~~~text
Inventory[SKU-42].available -= 1
Order[O1001].status = CONFIRMED
~~~

If both items fit a supported transaction, use the transaction or suitable conditional writes. If no shared transaction exists, change the workflow:

- Reserve inventory with a `reservationId`.
- Write the order status as `PENDING`.
- Confirm once the reservation is valid.
- Provide a mechanism to release the hold on failure.

Never send two `UpdateItem` calls in a non-atomic batch and claim the system prevents overselling.

## 19. Multi-Item Transactions Still Do Not Cover External Side Effects

### 19.1. Order Creation and Email Sending Example

~~~text
Database transaction:
  INSERT Order
  UPDATE Inventory
COMMIT

External:
  Send email confirmation
~~~

If the email is sent before commit and the transaction aborts, the user receives a false confirmation. If the email is sent after commit and the service crashes, the order exists without the email ever being sent.

You cannot solve this by putting `sendEmail()` inside the transaction callback and treating it as part of ACID.

### 19.2. Transactional Outbox

A design:

~~~text
BEGIN TRANSACTION
  INSERT Order(O1001, CONFIRMED)
  UPDATE Inventory(SKU-42)
  INSERT OutboxEvent(ORDER_CONFIRMED, O1001, EVT-101)
COMMIT
~~~

After commit, a worker reads the outbox and sends emails, updates search, and publishes events.

An outbox closes the gap of “database committed with no durable record to emit events”; yet consumers can still receive duplicate events, requiring **idempotent processing**.

### 19.3. Sagas When No Shared Transaction Exists

A multi-service ticketing flow:

~~~text
1. Reserve seat
2. Authorize payment
3. Confirm booking
~~~

If payment fails, the application needs a **compensating action**:

~~~text
Release seat reservation
~~~

This is the **saga** pattern, not a globally atomic transaction. Intermediate states are observable, and compensating actions themselves can fail and need retries. “Compensation” is not time-travel rollback: an already-sent email or delivered item cannot be completely undone.

### 19.4. Do Not Confuse Sagas with Batches

Sagas involve state machines, timeouts, compensation, and cross-service recovery. An HTTP batch sending three independent commands **does not become a saga** without those mechanisms.

## 20. Distinguishing Visibility, Atomic Commit, and Eventual Replication

### 20.1. Atomic Commit at Source While Reading Stale Copies

Suppose a source transaction updates:

~~~text
Order.status = PAID
Payment.status = CAPTURED
~~~

The transaction commits cleanly. An asynchronously updated search table or dashboard may still display `Order.status=PENDING` for a few seconds.

There is no contradiction with transaction atomicity **within the source**: the read model is outside that transaction.

### 20.2. GSIs and Projections

DynamoDB GSIs are eventually consistent; strong reads cannot be enabled on a GSI. A transaction writing the base table does not force GSIs to appear as an instantaneous atomic snapshot.

With MongoDB change streams or search projections, consumers should apply events by version and support rebuilds.

### 20.3. Read-Your-Writes

If the UI requires a user who just clicked “Book Ticket” to immediately see the new booking, read from the source with appropriate consistency after commit rather than immediately querying an eventual projection alone.

**Never try to fix eventual replication lag by enlarging batch sizes at the source.**

## 21. Ordered, Unordered, Atomic, Isolated: A Scenario Matrix

### 21.1. Ordered Bulk

~~~text
A succeeds
B fails
C does not run
~~~

Preserves submission order at the API level, but does not roll back A.

### 21.2. Unordered Bulk

~~~text
A succeeds
B fails
C succeeds
~~~

Allows independent items to be processed more efficiently in some workloads, though outcomes cannot be inferred from list position.

### 21.3. Atomic Transaction with Appropriate Isolation

~~~text
COMMIT: A, B, C become committed state together.
ABORT: none of the group's changes commit.
~~~

Read paths can be shielded from intermediate states depending on isolation level. Never assume the strongest isolation unless explicitly documented by the API.

### 21.4. Cassandra Logged Batch

~~~text
Batch mutations are protected by the batchlog
toward eventual full application per Cassandra guarantees.

Readers across multiple partitions may observe mutations
at different times during propagation.
~~~

This illustrates why you cannot take the word **atomic** and assume every SQL ACID property applies.

### 21.5. Redis `MULTI/EXEC`

~~~text
Commands in EXEC are not interleaved by other clients,
but a runtime error in one command does not auto-roll back other commands.
~~~

You cannot treat every `MULTI/EXEC` group as “all succeed or nothing changes” under every error case.

## 22. Batch Size and Backpressure Design

### 22.1. Throughput Curve

A common real-world pattern:

~~~text
Small batch size:
  Many requests, high RTT overhead.

Moderate batch size:
  Fewer requests, overhead well amortized.

Very large batch size:
  Payload, parsing, memory, throttling, and retry costs climb.
~~~

Thus throughput improves up to a point before plateauing or degrading.

### 22.2. Adaptive Batching

A batcher can flush when either condition is met:

~~~text
maxItemsPerBatch = 25
maxWaitTime = 20ms
~~~

If 25 items arrive before 20 ms, flush immediately; if 20 ms elapses with only 7 items, flush those 7 so latency does not grow unboundedly.

These two numbers are strictly **application policy examples**, not universal defaults for any API. Respect service limits and measure end-to-end p95/p99.

### 22.3. Bounded Retry Queues

When the DB returns throttling or `UnprocessedItems`, never retry concurrently without limits:

~~~text
Producer
   |
   v
Bounded queue
   |
   v
Batcher with concurrency limit
   |
   v
Database
   |
   +--> Success metrics
   +--> Retry queue with backoff
   +--> Dead-letter / failure ledger past threshold
~~~

The system must block or throttle producers under sustained errors so a transient DB issue does not turn into out-of-memory crashes or runaway backlogs.

### 22.4. Transaction Size Needs Bounds Too

Large transactions hold resources longer, contend on more items, and raise retry costs. Just because an API allows up to X actions does not mean every transaction should use all X.

Choosing **the smallest atomicity scope sufficient to uphold invariants** is usually far easier to operate than a transaction bundling unrelated work.

## 23. Designing Transparent Batch Responses

### 23.1. Do Not Return Only a Single Boolean `success`

For non-atomic batches, responses should tell callers each item's status:

~~~json
{
  "batchId": "BATCH-1001",
  "status": "PARTIAL",
  "items": [
    {
      "operationId": "OP-1",
      "status": "SUCCEEDED"
    },
    {
      "operationId": "OP-2",
      "status": "FAILED",
      "errorCode": "VALIDATION_ERROR"
    },
    {
      "operationId": "OP-3",
      "status": "RETRYABLE",
      "errorCode": "THROTTLED"
    }
  ]
}
~~~

This is an application API model, not the native JSON format of DynamoDB or MongoDB.

### 23.2. Distinguish Permanent and Transient Errors

**Permanent:** Invalid schema, business condition violation, permission error, invalid ID. Infinite retries will never fix these.

**Transient:** Throttling, dropped connection, temporary resource shortage. Safe to retry with backoff, though uncertain outcomes after timeouts require idempotency.

Some errors switch categories by context; for example, a conditional check failure might be a conflict requiring user action or evidence that the request already succeeded earlier.

### 23.3. Failure Ledger

For large write pipelines, persist:

~~~text
batchId
operationId
targetKey
payloadHash
attemptCount
lastError
nextRetryAt
finalStatus
~~~

A ledger helps investigate missed items and prevents “batch reported success while silently missing 3 items” from lingering unnoticed for days.

## 24. Testing Failure Scenarios Before Production

### 24.1. Single-Item Failure Mid-Batch

Force one item to violate a unique index or schema:

~~~text
A valid
B fails
C valid
~~~

Observe:

- Did A commit?
- Did C execute?
- Did the response identify B's error?
- On retry, were A/C duplicated?

Test both `ordered` and `unordered` modes if supported by the API.

### 24.2. Throttling Test

In a load-constrained test environment, trigger throttling on part of a batch. Verify:

- Does the API fail the whole request or return `UnprocessedItems`?
- Does the worker retry only the right subset?
- Are exponential backoff and jitter applied?
- Does it stop after `maxRetries` and record to the failure ledger?

### 24.3. Post-Commit Timeout Test

Simulate a dropped commit response. Client retries:

- Is a second booking created?
- Is a counter incremented twice?
- Is an email sent twice?
- Can the final business state be retrieved by `requestId`?

### 24.4. Transaction Conflict Test

Two clients simultaneously book the same seat:

~~~text
Client A: Reserve S101 for B1001
Client B: Reserve S101 for B1002
~~~

Expected result is **at most one booking confirmed** per invariant. Sequential tests cannot uncover this race.

### 24.5. Worker or Node Crash Test

Simulate a worker crashing halfway through a non-atomic batch. Restart from checkpoint/failure ledger and verify no items are lost and no side effects are duplicated.

For Cassandra logged batches, test within the product's documented scope and observe consistency/visibility; never infer SQL rollback capability just because a single test happened not to observe intermediate state.

## 25. Architecture Example: High-Volume Logging Alongside Atomic Orders

Suppose an application has two streams:

**Stream A: Telemetry**

~~~text
500,000 independent events/minute
No invariants spanning across events
Accepts retries and dedup by eventId
~~~

Use batch/pipeline APIs to boost throughput, backed by a batcher, idempotent event IDs, and a DLQ. Cross-event transactions rarely justify their cost here.

**Stream B: Checkout**

~~~text
1. Reserve stock.
2. Create CONFIRMED order.
3. Write outbox event ORDER_CONFIRMED.
~~~

This group of changes carries invariants. It may need a single-datastore transaction, or reservations/sagas across multiple systems.

Post-commit:

~~~text
Outbox worker
  -> Send email (idempotent)
  -> Update search index
  -> Update analytics
~~~

These projections can run via independent performance batches without **stretching the checkout transaction across the entire system**.

**Architectural takeaway:** Within one application, transport batches and atomic transactions commonly coexist while serving different layers of responsibility.

## 26. Decision Checklist

### 26.1. Checklist

| Question | If the Answer Is “Yes” |
|---|---|
| Is each item independent and individually retryable? | Consider batch/pipeline |
| Are there invariants spanning multiple items? | Consider transactions / conditional writes |
| Are partial commit states strictly forbidden? | Do not rely on non-atomic bulk as the sole guard |
| Do items span multiple partitions/nodes? | Check transaction scope and coordination cost |
| Are external emails, payments, or webhooks involved? | Need outbox/saga/idempotency; do not assume shared transaction |
| Can projections tolerate read lag? | Consider eventual read models |
| Can requests retry after timeouts? | Need `operationId`, unknown-outcome handling, and dedup |
| Can a batch return throttled items? | Retry unprocessed subset with backoff |
| Does the system cap batches at 25/100 actions or byte limits? | Split batches per API limits without assuming cross-batch atomicity |
| Are write costs or contention high? | Shrink transaction scope and measure under load |

### 26.2. Concise Selection Rules

1. **Batching only speeds up transport when operations can exist independently.**
2. **Transactions protect groups of changes that must never exist partially.**
3. **Read an API's exact atomicity/isolation contract before calling it a transaction.**
4. **Never stretch transactions across unsupported systems; use workflows and state recovery.**
5. **Even with transactions, you still must handle timeouts, retries, and external events.**

## 27. Common Misconceptions

| Misconception | Reality |
|---|---|
| One HTTP request with 100 operations is atomic | Transport batches do not promise rollback |
| `ordered=true` means all-or-nothing | `ordered` governs execution order / stop-on-error only |
| Bulk HTTP 200 means every item succeeded | Bulk responses can carry per-item errors |
| `BatchWriteItem` equals `TransactWriteItems` | Two APIs with distinct goals and guarantees |
| `UnprocessedItems` means the whole batch rolled back | Other items may already have been written |
| Filters/conditions exist in every batch API | DynamoDB `BatchWriteItem` does not support item conditions |
| Redis pipeline equals `MULTI/EXEC` | Pipelining only optimizes network round trips |
| Redis `MULTI` rolls back runtime errors like SQL | Other commands can still produce side effects |
| Lua scripts auto-roll back on error | A script error does not undo prior mutations |
| Cassandra `BATCH` is an optimal bulk loader | Multi-partition batches add coordination/batchlog overhead |
| Cassandra logged batch provides serializable isolation | Not a general cross-partition SQL transaction |
| Transaction success means email was sent too | External side effects are outside the DB transaction |
| Timeout means the transaction definitely failed | It may have committed while the response was lost |
| Retrying a whole batch is always safe | Counters/appends can duplicate; Puts can overwrite |
| Source transactions update GSIs/search instantly | Eventual projections can still lag |
| Largest batch always gives highest throughput | Payloads, throttling, and retry costs can degrade throughput |
| Testing only the happy path is enough | Races and partial failures reveal true guarantees |

## 28. Practice Exercises

### Exercise 1. Classify APIs

Given these operations:

1. MongoDB `bulkWrite` with `ordered=false`.
2. DynamoDB `BatchWriteItem`.
3. DynamoDB `TransactWriteItems`.
4. Redis pipeline.
5. Redis `MULTI/EXEC`.
6. Cassandra `LOGGED BATCH`.
7. Elasticsearch Bulk API.

For each operation, answer:

- Is the primary goal throughput or atomicity?
- Can partial outcomes be observed?
- Does the entire group roll back if one command fails at runtime?
- What consistency/isolation scope must be verified?
- What retry strategy is appropriate?

**Hint:** Redis `MULTI/EXEC` and Cassandra logged batches should never be labeled simply “ACID” without qualifiers.

### Exercise 2. Interpreting `BatchWriteItem` Results

An application submits 25 `PutRequest`s. The response returns 4 items in `UnprocessedItems`.

1. Can you assume all 25 items were written?
2. Can you assume the remaining 21 items rolled back?
3. Which items should the application retry?
4. Why are exponential backoff and jitter necessary?
5. If a `PutRequest` targets an existing item key, what is the risk?

**Hint:** `UnprocessedItems` are the unprocessed subset, and `BatchWriteItem` has no group-wide atomicity.

### Exercise 3. MongoDB `ordered` Is Not a Transaction

Batch:

~~~javascript
db.products.insertMany(
  [
    { _id: "P1" },
    { _id: "P2" },
    { _id: "P3" }
  ],
  { ordered: true }
);
~~~

Suppose `P2` already exists and violates a unique index.

1. Could `P1` already be written?
2. Is `P3` attempted under `ordered` semantics?
3. Is `P1` rolled back?
4. If the business requires all three to exist together or none at all, which mechanism should you choose?

### Exercise 4. DynamoDB Seat Booking

An application has two items:

~~~text
SEAT#S101 status=AVAILABLE
BOOKING#B1001 does not exist yet
~~~

When a customer books the seat, `SEAT` must transition to `RESERVED` and `BOOKING` must be created as `CONFIRMED`.

Tasks:

1. Explain why two Put/Update actions in `BatchWriteItem` are unsuitable.
2. Propose `TransactWriteItems` with a seat-hold condition.
3. Handle two clients booking `S101` concurrently.
4. Design `requestId` and how to respond after an uncertain timeout.
5. If payment is handled by a third party, which part does the DynamoDB transaction protect?

### Exercise 5. Redis Pipeline, `MULTI`, and Runtime Errors

Suppose:

~~~text
keyA = "0"
keyB = "hello"
keyC = "0"
~~~

Client sends:

~~~redis
MULTI
INCR keyA
INCR keyB
INCR keyC
EXEC
~~~

Identify the problem with `INCR keyB`, explain why `keyA` and `keyC` may still increment, and redesign to avoid invalid business state.

### Exercise 6. Cassandra Single-Partition vs. Multi-Partition

An application stores user activity keyed by `(userId, day)`. It needs to write two events for one user on one day, while another flow ingests 10,000 events across 10,000 users.

1. In which case can a single-partition `BATCH` be considered?
2. Why should you not dump 10,000 multi-partition events into a huge `LOGGED BATCH`?
3. For multi-account bank transfers, why does CQL `BATCH` not automatically form a serializable transaction?
4. How can async writes/prepared statements optimize throughput?

### Exercise 7. Search Bulk with Partial Errors

Bulk response:

~~~json
{
  "errors": true,
  "items": [
    {"index": {"_id": "P1", "status": 201}},
    {"index": {"_id": "P2", "status": 429}},
    {"index": {"_id": "P3", "status": 201}}
  ]
}
~~~

Tasks:

1. Identify the item needing retry.
2. Contrast retrying an idempotent index-by-ID operation versus retrying a view-count increment script.
3. Explain why HTTP 200 or request completion does not prove all items succeeded.
4. Describe the role of `refresh` in search visibility.

### Exercise 8. Calculating Round-Trip Savings

A client executes 200 operations. Assume RTT is 6 ms and per-operation processing is 0.3 ms, ignoring other overheads.

1. Estimate total time for 200 sequential requests.
2. Estimate total time for one idealized batch.
3. Why does this theoretical result not prove the batch is atomic?
4. If one request allows at most 25 items, how many batches are needed?
5. Why might those 8 batches still be sent with bounded concurrency instead of sequentially, and how does backpressure apply?

**Hint:**

\[
T_{\text{sequential}}=200(6+0.3)=1260\text{ ms}.
\]

\[
T_{\text{ideal batch}}=6+200(0.3)=66\text{ ms}.
\]

This is an illustrative model excluding server coordination and serialization.

### Exercise 9. Idempotency in Bulk Writes

An application sends a batch containing:

~~~text
PUT order O1001
INCREMENT salesCounter
APPEND audit event with a new random ID on each retry
~~~

The request times out after the server may have processed part of it.

1. Which operations risk duplicated effects?
2. Why is retrying the entire batch dangerous?
3. Design stable `operationId`/`eventId` values and write conditions.
4. When is a source transaction + outbox required?

### Exercise 10. Designing Benchmarks and Fault Injection

Design a test plan for two pipelines:

**Pipeline A:** Ingest 100,000 independent telemetry events via batches.

**Pipeline B:** Create 1,000 bookings, each requiring atomic seat reservation and booking record creation.

Measure:

- Successful throughput.
- p50/p95/p99 latency.
- Failed/unprocessed item counts.
- Backoff time and retry counts.
- Transaction conflicts/aborts.
- Capacity consumption and hot keys.
- Correctness after timeouts, worker crashes, and retries.

Explain why acceptance criteria for the two pipelines must differ: A prioritizes ingesting all events with dedup; B prioritizes the invariant of never double-booking a seat.

## 29. Summary

**Transport-optimized batches** and **atomically guaranteed batches** solve two different problems:

- Batch/pipeline/bulk APIs send multiple operations with fewer round trips and can raise throughput. They **do not automatically promise all-or-nothing**.
- Atomic transactions protect a group of changes from partial commits **within the scope and conditions published by the API**. They carry coordination costs, limits, and specific isolation levels.

Key takeaways:

1. **One request does not equal one transaction.** Nor does `ordered` equal rollback.
2. **Distinguish request-level results from per-item results.** `BatchWriteItem` has `UnprocessedItems`; Search Bulk has per-item statuses; MongoDB bulk has specific error and stop rules.
3. **Never grant full ACID to every API labeled atomic.** Redis `MULTI/EXEC` does not roll back runtime errors like SQL; Cassandra `BATCH` is not a serializable multi-partition transaction.
4. **Choose based on business invariants.** Independent log ingestion differs fundamentally from seat reservations, inventory deductions, or money transfers.
5. **Retries must be idempotent.** Timeouts do not prove failure; increments, appends, and external side effects can duplicate.
6. **Transactions do not cover external services.** Outboxes, sagas, and compensation must be designed whenever flows cross datastore boundaries.
7. **Efficiency must be measured, not guessed.** Oversized batches can worsen throttling, memory usage, hot partitions, and retry costs.
8. **Clarify replica visibility and consistency.** GSIs, search indexes, and caches can lag even after a source transaction commits.

Before writing a batch, answer this deciding question: **“Do I want to reduce network round trips, or do I need to guarantee these changes can never commit separately?”** If the latter, use only a mechanism whose **atomicity, isolation, and failure scope** genuinely match the invariant you must protect.
