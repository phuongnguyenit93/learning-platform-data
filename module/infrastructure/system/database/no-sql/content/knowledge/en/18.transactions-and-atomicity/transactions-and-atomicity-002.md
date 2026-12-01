# Atomicity of a Command, a Key, a Document, or a Partition

When an application writes NoSQL data, the critical question is not just **whether a command succeeds** but **which changes must occur together**. If an operation updates available stock, reserved stock, and a record version, should it ever be possible to observe only part of those three fields changed? If a concurrent request modifies two documents, can those two documents end up in inconsistent states when one step fails? If the client loses connectivity after the database has written, how do you know whether to resend the command?

Those questions relate directly to **atomicity** — one of the core properties in transaction design. However, NoSQL has no single universal atomic boundary across all products. Some systems guarantee operations on **a single key**, some on **a single document/item**, some provide **row/partition units** under specific conditions, and many also support **multi-record transactions** when using the right API, configuration, and supported scope.

This lesson shows how to determine **guarantee boundaries** rather than inferring them from command names or data shapes. Examples use MongoDB, Redis, DynamoDB, Cassandra, and Bigtable, while analyzing concurrent writes, batches, conditional writes, consistency, idempotency, multi-step workflows, and failure testing. Illustrative syntax should be checked against your actual engine and driver version in production.

## 1. Atomic Means “All Happen or None Happen” Within a Scope

Suppose an inventory record is:

~~~javascript
{
  _id: "BOOK-01",
  tenantId: "shop-a",
  available: 10,
  reserved: 0,
  version: 1
}
~~~

When reserving 3 books, the next valid state is:

~~~javascript
{
  _id: "BOOK-01",
  tenantId: "shop-a",
  available: 7,
  reserved: 3,
  version: 2
}
~~~

If the business requires **available**, **reserved**, and **version** to move together, the following state must never be recognized as a valid update result:

~~~javascript
{
  _id: "BOOK-01",
  available: 7,
  reserved: 0,
  version: 1
}
~~~

**Atomicity** of the operation on the inventory record means a valid update can change these fields as **a single logical unit**. If the operation is not applied, no partial change from that operation is acknowledged.

However, three issues must be distinguished:

1. **Scope:** which fields, keys, documents, items, or rows belong to the atomic unit?
2. **Condition:** is the operation permitted on the current state? For example, `available` must be at least 3.
3. **Outcome:** did the server apply the change or not; did the client receive the response or not?

Simply saying **“the database has atomic writes”** does not answer all three questions.

### An Invariant Expression

If the warehouse forbids negative available stock:

\[
\text{available} \ge 0
\]

If the model defines total sellable stock during that period as available plus reserved:

\[
\text{available} + \text{reserved} = \text{sellableStock}
\]

then the reservation operation must uphold the confirmed conditions **directly inside the write operation or an appropriate transaction**. The second formula holds only if the business has defined `sellableStock`, excluding damaged goods, restocks, returns, or additional states. **The business defines the invariant; atomicity is one tool to help protect that invariant.**

## 2. Do Not Confuse Atomicity with Isolation, Consistency, and Durability

In ACID, the four properties play distinct roles:

| Property | Question | Example |
|---|---|---|
| **Atomicity** | Do changes within one transaction/unit either all succeed or all take no effect? | Decrement `available` and increment `reserved` on one document |
| **Consistency** | Does the transaction transition data from one valid state to another valid state per system constraints? | Non-negative stock, unique IDs, valid statuses |
| **Isolation** | How do concurrent operations observe and interact with each other? | Two customers reserving stock concurrently cannot both be approved past stock limits |
| **Durability** | Once the system confirms success, how does data survive failures and restarts under the configured guarantee? | Write is journaled/replicated under an appropriate write concern |

An operation can be **atomic yet still business-invalid**. For instance, replacing stock from 10 to -3 in a single atomic command still violates the non-negative stock invariant without a check.

An operation can be **atomic on one document** yet **fail to ensure two documents change together**. A transaction can be atomic across multiple documents, yet if isolation is insufficient for a complex invariant, you still need corresponding conditions, locks, or constraints.

A command that executed atomically on the handling node **does not by itself prove it has been durably persisted across all replicas**. Durability and replication must be evaluated separately.

## 3. “One Command” Does Not Equal “One Atomic Unit”

API shapes can be misleading:

~~~text
One API call:
  updateOne(...)
  updateMany(...)
  bulkWrite(...)
  ExecuteBatch(...)
  pipeline(...)
~~~

Each is **a single call on the application side**, yet the number of affected records and atomic guarantees can differ.

| Call Type | Surface Appearance | Question to Ask |
|---|---|---|
| Update one document | One command | Are all modified fields of the document updated in a single atomic update? |
| Update multiple documents | One command | Do all documents commit together, or is each document individually atomic? |
| Write a batch | One request | Does the batch only reduce round trips, or does it also provide transactions/isolation? |
| Pipeline multiple commands | One network send | Can other commands interleave, or can the pipeline partially fail? |
| Multi-item transaction | One transaction API | What are the item scope, conditions, limits, and commit outcome? |
| One key holding JSON | One key | Writing the whole value is atomic, but can the read–modify–write logic race? |
| Multiple rows in one partition | One storage group | What does the engine guarantee for each mutation, batch, concurrent read, and conditional write? |

**Client command unit**, **storage unit**, **atomic write unit**, and **transaction unit** are four concepts that may overlap but do not necessarily coincide.

~~~mermaid
flowchart TD
    A["Application sends one call"] --> B{"How many storage units does the call touch?"}
    B -->|"One key/document/item"| C["Check single-unit write guarantees"]
    B -->|"Multiple keys/documents/items"| D["Check for transaction/multi-item guarantees"]
    C --> E["Check write conditions and concurrency"]
    D --> F{"Is there an appropriate all-or-nothing guarantee?"}
    F -->|"Yes"| E
    F -->|"No"| G["Design intermediate states / saga / compensation / reconciliation"]
    E --> H["Check retries, ack, durability"]
    G --> H
~~~

## 4. Atomic Boundaries Must Be Documented in Design

A useful practice is describing each operation with **four columns**:

| Business Operation | Data Units That Must Change Together | Candidate Mechanism | What Remains Outside the Guarantee |
|---|---|---|---|
| Edit a profile's name and language | One profile document/item | Atomic update on document/item | Profile cache in another service |
| Deduct stock and increase reserved for one SKU | One inventory record | Conditional atomic update | Order record in another collection |
| Mark a seat as held | One seat item / claim key | Conditional create / CAS / unique constraint | External payment |
| Create an order and reserve two SKUs | One order + two inventory records | Multi-record transaction or reservation workflow | Payment gateway in another service |
| Update per-customer and per-status tables | Multiple read models | Transaction where supported or event/outbox | Derived data may converge later |
| Send email after payment | Database + email system | Durable event/outbox and idempotent consumer | No DB-transaction rollback of sent email |

**Design question:** if power fails or two requests arrive mid-flow, which partial states are allowed to exist? If none are allowed, move those changes into an appropriate guarantee unit or remodel the data.

## 5. MongoDB: Atomic Writes on a Single Document

MongoDB guarantees atomicity for **a single write operation on a single document**, even when the command modifies multiple fields or nested parts of that document. Therefore, an inventory document containing both `available` and `reserved` is a natural fit.

~~~javascript
db.inventory.insertOne({
  _id: "BOOK-01",
  tenantId: "shop-a",
  available: 10,
  reserved: 0,
  version: 1
});
~~~

Reserve 3 books only when enough `available` stock exists:

~~~javascript
const requested = 3;

if (!Number.isSafeInteger(requested) || requested <= 0) {
  throw new Error("Quantity must be a positive integer");
}

const result = db.inventory.updateOne(
  {
    _id: "BOOK-01",
    tenantId: "shop-a",
    available: { $gte: requested }
  },
  {
    $inc: {
      available: -requested,
      reserved: requested,
      version: 1
    }
  }
);

if (result.matchedCount !== 1) {
  print("Insufficient stock, wrong tenant, or item does not exist");
}
~~~

In this write, **all three `$inc` changes belong to the same single-document update**. Fields do not pass through half-updated states with respect to the command's own logic.

More importantly, the condition **available >= requested** is inside the write filter. Thus when two requests compete, the database evaluates the condition against the state associated with the update itself rather than relying on a stale GET.

If **matchedCount = 0**, it does not necessarily mean “out of stock”: the document might not exist or the tenant might not match. The API must classify and respond according to authorization and business rules.

### Why Are Two Separate `$inc` Commands Not Equivalent?

Counterexample:

~~~javascript
// Two independent write operations:
db.inventory.updateOne(
  { _id: "BOOK-01" },
  { $inc: { available: -3 } }
);

db.inventory.updateOne(
  { _id: "BOOK-01" },
  { $inc: { reserved: 3 } }
);
~~~

If the application crashes or the second command fails after the first succeeds, data can end up with `available` decremented while `reserved` was never incremented. **Two `updateOne` calls do not automatically form a shared transaction** merely because they target the same document back-to-back.

To protect both fields as one change, place both inside **the same `updateOne`** with the appropriate filter condition.

## 6. Document Atomicity Does Not Mean Every Client Calculation Is Safe

Suppose `available = 5` initially, and two customers both order 4:

~~~text
Request A                        Request B
---------                        ---------
GET available = 5               GET available = 5
Compute 5 - 4 = 1               Compute 5 - 4 = 1
SET available = 1               SET available = 1
~~~

Each **SET** on its own may be an atomic write, yet both write **1**. If both APIs return “reserved 4 books successfully,” the system has oversold despite `available` staying non-negative. This is a **lost update and invariant violation caused by an unprotected read–compute–write**.

Replace with:

~~~javascript
db.inventory.updateOne(
  { _id: "BOOK-01", available: { $gte: 4 } },
  { $inc: { available: -4 } }
);
~~~

When `available` starts at 5, only one request can deduct 4; the other no longer matches the condition.

Two lessons:

- **Single-document atomic writes** are a good foundation, but they do not solve how the client obtained the value it writes.
- **Atomic read–modify–write or conditional updates** are required when decisions depend on mutable state.

Do not rely solely on an in-process mutex inside one API instance: other service instances can still write to the same data. The protection scope must cover **all writers**.

## 7. MongoDB: `updateMany` Does Not Turn Multiple Documents into a Transaction

Suppose you need to apply a promotion to hundreds of products:

~~~javascript
db.products.updateMany(
  { tenantId: "shop-a", categoryId: "stationery" },
  { $set: { campaignId: "campaign-2026" } }
);
~~~

In MongoDB, each document modified by **updateMany** is atomic at the document level, but **the entire set of documents does not become a single atomic unit** simply by using one `updateMany` command.

For example:

~~~text
Product A: update succeeds
Product B: update succeeds
Product C: error or operation interrupted
Product D: not yet updated
~~~

If other requests read while the operation is running, they can observe a partially updated dataset depending on the multi-document command's progress. Retries must identify which operations are idempotent and inspect the state of remaining documents.

Similarly, **insertMany** or **bulkWrite** can succeed on a subset of operations before encountering an error, depending on ordered/unordered settings and specific semantics. **A batch is not automatically all-or-nothing.**

If the business truly requires multiple documents to commit together, evaluate **multi-document transactions** or remodel the aggregate; never use `updateMany` to simulate a transaction.

## 8. MongoDB: Multi-Document Transactions When One Record Is Not Enough

Suppose the business requires **creating an order and reserving stock for a product** to be acknowledged together in the database. The two records reside in different collections:

~~~text
orders:
  order-1001

inventory:
  BOOK-01
~~~

A transaction can group both changes in a MongoDB deployment that supports transactions:

~~~javascript
// Node.js MongoDB driver example, with client connected to a supported deployment.
const session = client.startSession();
const db = client.db("shop");

try {
  await session.withTransaction(async () => {
    const inventory = db.collection("inventory");
    const orders = db.collection("orders");

    const stockResult = await inventory.updateOne(
      {
        _id: "BOOK-01",
        tenantId: "shop-a",
        available: { $gte: 3 }
      },
      {
        $inc: { available: -3, reserved: 3 }
      },
      { session }
    );

    if (stockResult.modifiedCount !== 1) {
      throw new Error("INSUFFICIENT_STOCK");
    }

    await orders.insertOne(
      {
        _id: "order-1001",
        tenantId: "shop-a",
        checkoutRequestId: "checkout-req-1001",
        status: "RESERVED",
        items: [{ sku: "BOOK-01", quantity: 3 }],
        currency: "VND"
      },
      { session }
    );
  });
} finally {
  await session.endSession();
}
~~~

In this example, the transaction's purpose is **never acknowledging a new order if the stock reservation in the same transaction cannot commit**, and vice versa. The deployment and driver must be properly configured for **read concern, write concern, retries, unknown commit outcomes, and transaction support prerequisites**.

This snippet illustrates structure, not a complete checkout flow: you still need tenant authorization, pricing calculation, checking all SKUs, a unique index on `checkoutRequestId`, retry handling, and reservation cancellation rules.

**Never place HTTP payment calls inside a DB transaction expecting a database rollback to refund money automatically.** A MongoDB transaction does not cover an external payment provider.

## 9. Redis: A Single Command on a Key Is One Execution Unit

Redis is well known for key operations with command-level atomic semantics. For example:

~~~redis
SET inventory:BOOK-01 10
DECRBY inventory:BOOK-01 3
GET inventory:BOOK-01
~~~

The **DECRBY** command alters a key's numeric value in one operation. When multiple clients send `DECRBY` concurrently, each command executes under command-level atomicity; one `DECRBY` will never decrement only half its value.

However, **DECRBY does not enforce non-negativity**:

~~~text
available = 5

Client A: DECRBY 4  -> 1
Client B: DECRBY 4  -> -3
~~~

Both commands can succeed technically, yet the business rule **do not oversell stock** is violated.

To check **sufficient stock and then decrement** without other requests interleaving in between, you need a **Lua script / Redis Function** or an appropriate compare-and-set / transaction mechanism.

### Check-Then-Decrement Script

~~~lua
-- KEYS[1] is the inventory key.
-- ARGV[1] is the positive integer quantity to reserve.
local quantity = tonumber(ARGV[1])
local available = tonumber(redis.call('GET', KEYS[1]))

if not quantity or quantity <= 0 or quantity % 1 ~= 0 then
  return {err = "INVALID_QUANTITY"}
end

if not available then
  return {err = "MISSING_OR_INVALID_STOCK"}
end

if available < quantity then
  return 0
end

redis.call('DECRBY', KEYS[1], quantity)
return 1
~~~

During Redis script execution, commands from other clients do not interleave between the stock check and the decrement. Thus two customers cannot both read **available = 5** inside two scripts and both reserve 4, unlike separate GET/SET calls.

You still must account for integer limits, invalid data, TTLs, duplicate requests, retries, and durability. The script protects only the Redis data it operates on—not an order in MongoDB or an external payment transaction.

## 10. Redis: Atomicity Inside a Script Does Not Equal Rollback

A subtle misconception is thinking a Redis Lua script works like a multi-step ACID transaction with rollback.

Conceptual counterexample:

~~~lua
redis.call('INCR', 'demo:counter')
redis.call('HSET', 'demo:counter', 'field', 'value')
~~~

If **demo:counter** currently holds an integer String, **INCR** can succeed, while **HSET** on the same key raises a **WRONGTYPE** error. Redis does not undo the already-executed `INCR` just because a later command in the script hits a runtime error.

A script guarantees **no other commands interleave while it runs**, not **full rollback of prior writes when an internal command errors**.

Therefore, scripts performing multiple writes should:

1. Pre-validate conditions and data types wherever checkable.
2. Bound scope and execution time to avoid blocking the server for long.
3. Define post-error state if an intermediate failure occurs between commands.
4. Design retries/idempotency so effects are never doubled.
5. Never rely on a Lua script if the application requires cross-system rollback.

**Atomic execution** and **rollback semantics** are distinct properties that must be evaluated separately.

## 11. Redis MULTI/EXEC, WATCH, and Pipelining Are Not the Same

Redis offers several mechanisms often lumped together as “transactions”:

| Mechanism | Purpose | What Must Be Understood |
|---|---|---|
| **Single command** | Execute one key/value operation | Invariant must fit command capabilities |
| **Pipeline** | Send multiple commands over the network more efficiently | Does not turn the command batch into an atomic transaction |
| **MULTI/EXEC** | Queue multiple commands and execute them sequentially per Redis rules | No SQL-style rollback if a command fails at runtime |
| **WATCH + MULTI/EXEC** | Optimistic concurrency on watched keys | Transaction can abort if a watched key changes; application must retry |
| **Lua script / Redis Function** | Multi-command logic uninterrupted during execution | Must avoid mid-write runtime errors and understand cluster constraints |

A **WATCH** scenario:

~~~text
WATCH inventory:BOOK-01
GET inventory:BOOK-01             -> 5
Compute: if >= 4, decrement to 1
MULTI
SET inventory:BOOK-01 1
EXEC
~~~

If another client modifies the key after `WATCH`, **EXEC can report that the transaction did not execute**, prompting the application to re-read and retry per policy. This is optimistic concurrency; the snippet above outlines logical flow, not production client code handling every error, connection issue, and retry.

In Redis Cluster, multi-key operations are subject to **hash slot** and command constraints. Never assume a script or `MULTI` can atomically update arbitrary keys spread across multiple shards. Sharing the prefix **inventory:** does not prove keys map to the same hash slot.

## 12. A Key Containing JSON Does Not Make Read–Modify–Write Atomic

Suppose a customer profile is stored in a Redis JSON String:

~~~redis
SET profile:customer-07 "{\"name\":\"An\",\"points\":0}"
~~~

Two workers run:

~~~text
Worker A:
  GET -> points 0
  compute points 10

Worker B:
  GET -> points 0
  compute points 20

Worker A:
  SET entire JSON points 10

Worker B:
  SET entire JSON points 20
~~~

Each **SET** atomically writes a value, yet the overall logic can **lose Worker A's update**. If you truly want to add points, use an appropriate atomic counter, or design `WATCH`/scripts with event idempotency.

If using a **Redis Hash**:

~~~redis
HSET profile:customer-07 name "An" points 0
HINCRBY profile:customer-07 points 10
~~~

`HINCRBY` avoids separate GET/SET steps for integer additions. Still, if a 10-point reward event is processed twice, the counter increases by 20 points; **an atomic increment is not exactly-once business processing**.

## 13. DynamoDB: Atomic per Item, Not Across All Items Sharing a Partition Key

In DynamoDB, the fundamental data unit is the **item**, identified by the table's primary key. **PutItem**, **UpdateItem**, **DeleteItem**, and their conditional write expressions operate with item-level atomic semantics.

Example item:

~~~text
PK               PRODUCT#BOOK-01
availableStock   10
reservedStock     0
version           1
~~~

A single **UpdateItem** can decrement `available`, increment `reserved`, and increment `version` within the same item while enforcing non-negativity:

~~~text
Key:
  PK = "PRODUCT#BOOK-01"

UpdateExpression:
  SET availableStock = availableStock - :qty,
      reservedStock = reservedStock + :qty,
      version = version + :one

ConditionExpression:
  attribute_exists(PK) AND availableStock >= :qty

ExpressionAttributeValues:
  :qty = 3
  :one = 1
~~~

This is an illustrative expression template; real SDK calls must supply proper `AttributeValue` types, validate positive integer quantities, ensure numeric attributes already exist or use appropriate initialization expressions, and handle **ConditionalCheckFailedException** per contract.

All updates within **one `UpdateItem`** apply at the item unit under DynamoDB guarantees. If the condition fails, that update is not applied.

### One Partition Key Can Hold Multiple Items

Suppose a table has both **PK** and **SK**:

~~~text
PK = CUSTOMER#07, SK = ORDER#1001
PK = CUSTOMER#07, SK = ORDER#1002
PK = CUSTOMER#07, SK = SUMMARY
~~~

Sharing a logical partition key across three items **does not mean an `UpdateItem` on `ORDER#1001` atomically updates `ORDER#1002` and `SUMMARY`**. To coordinate multiple items, use the appropriate transaction API or design `SUMMARY` as derived data with acceptable lag.

In other words, **a partition key supports routing and Query**, not automatic transactions across every item sharing that partition key.

## 14. DynamoDB: Conditional Writes and Multi-Item Transactions

Invariants commonly protected on a single item:

- Create an item only if it does not yet exist using **ConditionExpression**.
- Deduct stock only if **availableStock >= qty**.
- Transition **PENDING → PAID** only when the current status is `PENDING`.
- Write only if **version** still matches the value the client read.

When invariants span multiple items, DynamoDB offers **TransactWriteItems** within supported product scopes and limits. For example, an operation might include:

~~~text
Transaction:
  1. Update inventory BOOK-01 if quantity is sufficient
  2. Put order-1001 if key does not exist
  3. Put reservation record if reservationId does not exist
~~~

Transactions ensure participating operations commit together or none are applied per API guarantees. However:

- You must respect current limits on item count, size, and transaction constraints.
- You generally cannot target **the same item** multiple times in one transaction with conflicting actions.
- Transaction conflicts and throttling can occur, requiring controlled retries.
- You must design idempotency for when the client is uncertain of the outcome after a timeout.
- Transactions do not cover external payment providers or Redis caches.
- Reads via a **GSI** are eventually consistent; never use a lagging GSI to replace write conditions on source items.

Do not guess transaction quotas from numbers in an old article: check the limits for your current service version before deploying.

## 15. Cassandra: Partition, Row, Batch, and LWT Are Different Scopes

Cassandra typically organizes data by **partition key** and **clustering columns**:

~~~sql
CREATE TABLE reservations_by_show (
    show_id text,
    seat_id text,
    reservation_id text,
    status text,
    reserved_at timestamp,
    PRIMARY KEY ((show_id), seat_id)
);
~~~

In this table:

- **show_id** identifies the partition.
- **seat_id** is the clustering key, distinguishing rows within the partition.
- One show has many seats, with each seat corresponding to a row under the chosen primary key.

A standard CQL update on one row:

~~~sql
UPDATE reservations_by_show
SET status = 'HELD',
    reservation_id = 'reservation-101'
WHERE show_id = 'show-07'
  AND seat_id = 'A12';
~~~

Do not assume writing to a row by key means **the entire seat-selection operation is protected**. The statement above does not check whether the seat is `AVAILABLE` or already `HELD`; two requests can overwrite each other's reservation according to Cassandra's timestamp-based conflict resolution rules.

### LWT for Compare-and-Set

With appropriately initialized state, you can use a **lightweight transaction (LWT)**:

~~~sql
UPDATE reservations_by_show
SET status = 'HELD',
    reservation_id = 'reservation-101'
WHERE show_id = 'show-07'
  AND seat_id = 'A12'
IF status = 'AVAILABLE';
~~~

If another request already changed `status`, the **IF** condition can return **[applied] = false**; the application must inspect the response rather than assuming the statement won the seat. LWTs have different coordination mechanics and costs from normal CQL writes; evaluate partition/key contention and deployment version.

### BATCH Does Not Equal a SQL Transaction

Cassandra supports **BATCH**, but do not treat every batch as a transaction with full **atomicity + isolation + rollback + serializability** like a SQL transaction.

Specifically:

- **BATCH** is useful for related mutations and has commit/recovery semantics depending on **logged/unlogged** mode and partition scope.
- Logged batches provide mechanisms ensuring mutations are eventually applied per Cassandra guarantees, but **do not provide general isolation across all rows/partitions**.
- A multi-partition batch is not a default way to boost throughput or build a broad ACID transaction.
- With multiple writers, consider **timestamp/conflict resolution** semantics, conditional writes, LWT, and observation ordering.
- Check the documentation for your Cassandra version to confirm mutation, partition, and batch atomicity scopes; do not assume sharing a partition automatically protects every business invariant.

A **partition** is an access and data-distribution boundary that influences certain engine guarantees, yet **never equate a partition with a “giant document” carrying MongoDB-style transactional behavior**.

## 16. Bigtable and HBase: Row Is the Key Atomic Update Unit

In Bigtable or HBase, data is organized by **row key** and columns/cells. A central design feature of these systems is **atomic mutations scoped to a single row** via their respective APIs.

Example row:

~~~text
Row key:
  inventory#BOOK-01

Columns:
  stock:available = 10
  stock:reserved  = 0
  meta:version    = 1
~~~

If a single row mutation updates **stock:available** and **stock:reserved**, the changes within that **row mutation** can be treated as an atomic unit under the system's guarantees.

If `available` is in row **inventory#BOOK-01** and the reservation is in row **reservation#R101**, those are **two separate rows**. Never infer from “Bigtable/HBase supports atomic row operations” that two rows will automatically roll back together if one step fails.

Some APIs support **conditional row mutations / check-and-mutate** or **read-modify-write** at row scope; exact syntax and conditions vary by product. Choosing row keys and cell groupings must consider:

- Which fields must change together?
- Will the row grow unboundedly?
- Will write rates to one row create a hotspot?
- Is another row needed as an index for a query path?
- Which workflow will synchronize multi-row changes?

## 17. Comparing Common Atomic Boundaries

| System / Operation | Notable Guarantee Unit | What Must Not Be Assumed |
|---|---|---|
| **MongoDB updateOne** | Single document modified in one operation | Two `updateOne` calls or an entire `updateMany` form one transaction |
| **MongoDB transaction** | Multiple documents within supported transaction scope | Transaction covers external HTTP/payment/queue calls |
| **Redis single command** | Atomic command execution on Redis data per engine mechanics | Separate GET/SET has CAS; retries won't duplicate |
| **Redis script / MULTI/EXEC** | Uninterrupted by other clients' commands during execution per supported mechanism | SQL-style rollback when an internal command fails |
| **DynamoDB UpdateItem** | Single item with its condition/update | All items sharing a partition key are atomic together |
| **DynamoDB TransactWriteItems** | Multiple items within transaction API limits | Strong consistency on GSIs or cross-external-system transactions |
| **Cassandra regular mutation** | Mutation guarantees per row/partition and engine semantics | CQL `BATCH` is a serializable SQL transaction |
| **Cassandra LWT** | Compare-and-set condition within supported scope | Arbitrary transactions across all partitions/services |
| **Bigtable/HBase row mutation** | Single row across cells updated in one operation | Multiple rows automatically update all-or-nothing |
| **Application-maintained read model** | Depends on application-built transactions or workflows | Two tables/sets stay in sync automatically just by sharing a source |

This table is a **map of questions to ask**, not a substitute for your deployment version's transaction documentation. For critical promises like “never double-book tickets” or “never lose money,” verify the exact API, isolation level, write concern, topology, and retry path.

## 18. Atomicity Does Not Automatically Prevent Retries from Duplicating Effects

Suppose a request adds 100 points:

~~~text
Client sends:
  increment points by 100

Database:
  executes successfully and commits

Network:
  drops response before client receives it

Client:
  assumes failure, resends request
~~~

Each increment command may be **atomic**. Yet if the command runs twice, points increase by **200**. Atomicity does not prove an intent is applied only once.

To handle this, you need an **idempotency key / event ID**:

~~~text
rewardEventId = "reward-evt-77"

First attempt:
  record reward-evt-77 as unprocessed
  add 100 points
  mark as processed

Retry attempt:
  detect reward-evt-77 is already processed
  return previous result, do not add again
~~~

If marking the event and adding points live in **two separate documents**, merely using a unique key on the event and then adding points outside a transaction still leaves a failure window:

~~~text
Write event "processed" succeeds
        |
        v
Application crashes before adding points
        |
        v
Retry sees event already processed and skips
        |
        v
Points were never added
~~~

You must coordinate a **transaction**, or an **inbox state with conditional retries**, or a model combining the effect and event marker inside a sufficiently strong boundary. **Idempotency is state design, not merely an HTTP header.**

## 19. Upserts and Unique Keys: Atomicity Does Not Replace Business Identity

A document can be created via **upsert**:

~~~javascript
db.customerPreferences.updateOne(
  {
    tenantId: "shop-a",
    customerId: "customer-07"
  },
  {
    $set: {
      language: "vi",
      theme: "dark"
    },
    $setOnInsert: {
      schemaVersion: 1
    }
  },
  { upsert: true }
);
~~~

If two requests upsert concurrently before the record exists, you need a **unique index on the logical key** so two semantically identical documents are not created:

~~~javascript
db.customerPreferences.createIndex(
  { tenantId: 1, customerId: 1 },
  { unique: true }
);
~~~

The atomicity of a single `updateOne` **does not guarantee** that two concurrent upserts on a filter without a unique constraint will merge into one document. Under a race, one request can hit a duplicate-key error; the application must re-read or retry according to its intent.

For a state transition such as **PENDING → PAID**, **do not enable upsert**:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-1001",
    tenantId: "shop-a",
    status: "PENDING"
  },
  {
    $set: { status: "PAID" }
  }
);
~~~

If the order does not exist or was already cancelled, **never silently insert a new order** just because the filter did not match. Atomic boundaries and permission to create records are two separate decisions.

## 20. Write Skew: Even an Atomic Transaction Must Protect Dataset-Wide Invariants

Consider the rule: **at least one staff member must always be on duty**.

~~~text
Staff A: ON_DUTY
Staff B: ON_DUTY
~~~

Two concurrent operations:

~~~text
Transaction T1                      Transaction T2
--------------                      --------------
Read A and B both on duty           Read A and B both on duty
Take A off duty                     Take B off duty
Write A = OFF_DUTY                  Write B = OFF_DUTY
Commit                              Commit
~~~

If both transactions are accepted under an isolation level that does not rule out this race, the outcome is **zero staff on duty**, even though each transaction was atomic over its own writes.

This situation is called **write skew**. Protecting invariants spanning multiple records requires an **appropriate isolation level or shared coordination point**, such as:

- Restructuring shift status under a single record with conditional updates if design permits.
- Using transactions with appropriate locking or serializable isolation.
- Maintaining a conditional counter/quota attached to a shift-management record.
- Avoiding decisions computed from stale snapshots without conflict detection.

**Atomicity answers “do all writes of a transaction succeed together?”; isolation and write conditions answer “can two concurrent transactions break an invariant?”**

## 21. A Giant Partition Is Not the Default Answer for Every Invariant

Upon hearing “we need atomicity within a scope,” a hasty design often **stuffs everything into one huge key/document/partition**:

~~~text
customer-07:
  profile
  preferences
  all-orders
  all-payments
  all-events
  all-notifications
~~~

This approach can cause:

- Unbounded growth of the value, document, or partition.
- A hot key or hot partition hit by many concurrent writers.
- Large read times and payloads even when an API needs only a few fields.
- Write contention and difficulty enforcing different lifecycle access rules.
- Hardship separating data that have different retention policies.

A **sound atomic boundary** is the **smallest scope sufficient to protect invariants that truly belong together**, rather than co-locating all related data in one place.

For example, an order may embed finalized line items because they belong to the same aggregate, whereas customer profiles, stock shared across orders, and payment transactions belong to separate aggregates. Cross-aggregate invariants should be protected via transactions or workflows rather than an unbounded document.

## 22. When Data Spans Multiple Units: Transaction or Saga?

Consider a checkout workflow:

~~~mermaid
flowchart TD
    A["Checkout request with requestId"] --> B["Create PENDING order"]
    B --> C["Conditionally reserve stock"]
    C --> D["Call payment provider"]
    D --> E["Transition order to PAID"]
    D --> F["Failure or refund needed"]
    F --> G["Release reservation"]
~~~

These steps do not naturally belong to a single transaction:

- Order in MongoDB.
- Inventory in DynamoDB or a warehouse service.
- Payment at an external payment gateway.
- Events in a message broker.
- Dashboard in a read model.

A **database transaction** covers only the changes supported by that transactional system. It cannot automatically roll back funds captured over HTTP.

A **durable-state saga/workflow** can employ:

1. **Idempotency keys** for checkout and payment intents.
2. **Unique reservation IDs** with states `HELD/COMMITTED/RELEASED`.
3. **Conditional writes** to prevent over-reserving stock.
4. **Outbox** so events are not lost after commit.
5. **Inbox/dedup** so consumers do not apply the same event repeatedly.
6. **Compensating actions** when payment fails or refunds are required.
7. **Reconciliation** when payment status is uncertain due to timeouts.

A saga does not provide a global ACID transaction; it manages **business-acceptable intermediate states** and drives the system toward a valid final outcome.

## 23. Example: Reserving and Releasing Stock Must Guard Against Duplicates

Suppose **order-1001** reserved 3 books. A reservation-release job runs twice due to a retry. If each run blindly executes:

~~~text
available += 3
reserved -= 3
~~~

it can restore stock **twice**, even though each individual update is atomic.

To prevent this:

~~~text
reservation-101:
  sku = BOOK-01
  quantity = 3
  state = HELD

Release:
  allow only HELD -> RELEASED
  apply stock restoration effect exactly once
~~~

If the reservation state and inventory counters live in one small document, you can design a single conditional atomic update. If they live in two separate documents/items, use a transaction or a workflow tracking progress/idempotency across both.

Never treat **final state = RELEASED** alone as proof that stock restoration happened if the two changes were not protected together. Crashes between **marking `RELEASED`** and **incrementing stock back** must be covered by the design.

## 24. Distinguish Server-Confirmed Outcomes from Client-Known Outcomes

A common timeline:

~~~text
Client                   Database
   |                         |
   |------ UPDATE ---------->|
   |                         | check condition
   |                         | apply atomic write
   |                         | commit/ack per config
   |<----- RESPONSE ---X     |
   |     (network error)     |
   |                         |
   | client does not know    |
   | whether write succeeded |
~~~

Two situations must be distinguished:

**Definitive rejection:** the server returns condition failed, duplicate key, or validation error. The application knows no update took effect under that operation's guarantees.

**Uncertain outcome:** connection times out or drops after the request was sent. The client cannot assume “the server did not write.” It must query by logical ID / idempotency key or retry using a supported mechanism without duplicating effects.

Depending on **write concern**, durability, consistent reads, and failover settings, server confirmation guarantees vary. **A logically atomic operation does not automatically prevent write loss during failover under every replication configuration.**

## 25. Distinguish Atomicity, Durability, and Replication

Suppose a Redis command or a MongoDB write succeeds on the handling node. Further questions remain:

- Was the data written to memory, journal, log, or disk under what acknowledgment level?
- How many replicas acknowledged it?
- If the primary node fails immediately after responding, could the write be lost or rolled back during failover?
- Do subsequent requests read from the primary or a potentially lagging replica?
- Under eventual consistency, under what conditions is read-your-writes guaranteed?

Atomicity and durability **are not synonymous**. A command may complete atomically on one node while surviving a power outage depends on persistence configuration. Reading from a lagging replica may return an older version without meaning the atomic update was “half-applied.”

When a workflow involves money, access permissions, or stock reservations, specify both the **atomicity scope** and the required **write acknowledgment / read consistency levels**. Otherwise, a team may test only on a single local node and misunderstand production cluster behavior.

## 26. TTLs and Data Deletion Do Not Create Business Transactions

Suppose a reservation has **expiresAt** and a TTL index/job deletes it after expiration. Physical expiration can be asynchronous:

~~~text
Reservation:
  state = HELD
  expiresAt = 10:00

10:00:
  logical deadline reached

10:00:05:
  TTL job actually cleans up the record
~~~

Never conclude **“once the key's TTL expires, related inventory changes roll back automatically.”** Deleting a reservation key does not automatically add `availableStock` back in another database or record.

If expiration time affects sales invariants:

1. Confirmation paths must check both status and **expiresAt** against a reliable clock.
2. Release paths need **conditional transitions** so stock is never restored twice.
3. Physical cleanup is strictly storage lifecycle management; it never replaces business logic.
4. If holds can be extended, stale cleanup jobs must avoid deleting a newly extended reservation.

A TTL deletion may be atomic on the deleted key, yet an **expiration workflow** spans states and side effects and must be designed explicitly.

## 27. Read Commands Also Have an Observation Scope

Atomicity is usually discussed in the context of writes, but **reads** also have an observation scope.

If a MongoDB document has multiple fields updated in one operation, a read of that document under the engine's guarantees should not fabricate a “half-old, half-new” state from that single update.

However, if an API performs:

~~~text
Read order document
Read inventory document
Read payment document
~~~

those three reads **do not automatically form a snapshot transaction**. Between each read, other writers can modify data. The API's combined result may mix different points in time.

If a UI only shows summary info, slight skew may be acceptable. If an API must verify an invariant spanning multiple records at a single point in time, you need a snapshot/transaction or an appropriate computation/condition mechanism.

**Consistent single-record reads do not mean consecutive reads share a snapshot.**

## 28. Do Not Confuse Source Transaction Correctness with Read Model Freshness

Suppose the source transaction transitions an order to **PAID**. The system also has read views:

~~~text
orders (source)
  status = PAID

recent_orders_by_customer
  status = PENDING  (event not yet received)

sales_dashboard
  paidOrderCount not yet incremented
~~~

If read models update asynchronously, temporary divergence can align with an **eventual consistency** contract. It does not mean the source order transaction committed halfway.

For read models to converge accurately, you need:

- Source event IDs and versions/sequences.
- Error retries, checkpoints, and replay capability.
- Deduplication when consumers receive the same event again.
- Guards preventing stale events from overwriting newer versions.
- Backfill or rebuild mechanisms when events are missed or dropped.
- Count/invariant reconciliation against the primary source.

Never use a lagging dashboard or secondary read model as the sole authority for deciding **whether payment has completed** when the business requires immediate verification at the source.

## 29. Invariants Fitting One Unit vs. Invariants Requiring Coordination

| Business Invariant | Candidate Control Point | Warning |
|---|---|---|
| Non-negative `available` for one SKU | One inventory item/document + conditional write | Retried deductions still require idempotency |
| Finalized total and line items of an order | One order document, if data is bounded | Formula must be verified upon creation |
| One preferences record per user | Unique logical key + controlled upsert | Upsert race without unique constraint |
| At most one active claim per seat | Claim key / unique constraint / LWT | TTL or status transitions must be handled |
| Reward event credited only once | `eventId` and effect in an appropriate shared boundary | Inbox “received” does not equal “applied” |
| Two SKUs reserved together for one order | Multi-item inventory transaction or reservation workflow | Reserving one SKU while lacking the other |
| Order and payment provider stay aligned | Saga, idempotency, and reconciliation | No DB rollback over HTTP |
| Dashboard reflects total orders | Read model with replay and reconciliation | Freshness needs its own SLO |
| Never fewer than one staff member on duty | Isolation/coordination across the relevant set | Single-record atomicity on two separate records is insufficient |
| No cross-tenant data exposure | Auth + read/write predicates + tenant-scoped schema/keys | Atomic writes do not prove authorization |

The goal of design is to **state invariants first**, then find **the smallest unit capable of protecting them**. If an invariant crosses available single-unit boundaries, choose a transaction or adopt an intermediate workflow with recovery rules.

## 30. Testing Atomicity Under Concurrent Writes

Never test only that “the command ran without throwing an error.” Verify final state and how many business operations actually took effect.

### Scenario 1 — Two Requests Deducting Stock

~~~text
Given:
  available = 5

When:
  two clients both order 4

Then:
  at most one client reserves successfully
  available = 1 if one succeeded
  two valid reservations are never created
~~~

Inspect **API responses**, **source state**, and **reservation count**, repeating many times under representative concurrency.

### Scenario 2 — Multi-Field Command Fails Condition

~~~text
Given:
  available = 10, reserved = 0, version = 1

When:
  atomic reserve-3 operation fails condition

Then:
  not even a subset of fields changed in that operation
  state is never treated as a successful reservation
~~~

### Scenario 3 — Two Documents, Mid-Way Failure

~~~text
Given:
  no order exists, 10 units in stock

When:
  reserving stock succeeds, but creating order fails

Then:
  transaction rolls back per guarantees,
  or workflow records state and compensates/reconciles
~~~

### Scenario 4 — Lost Response

~~~text
Given:
  checkoutRequestId = "checkout-req-101"

When:
  server commits, client times out, client retries with same key

Then:
  only one order/reservation effect exists for that intent
  client receives valid status without duplicating business effect
~~~

### Scenario 5 — Cross-Tenant Write

~~~text
Given:
  order belongs to shop-b

When:
  a user from shop-a sends an update request for that orderId

Then:
  no write touches the unauthorized order,
  and no new record is upserted to mask the error
~~~

**Verifying final state matters far more than seeing HTTP 200**, because two calls both returning success can still cause overselling or duplicate writes.

## 31. Fault Injection and Crash Recovery

Beyond concurrency, deliberately inject failures between steps:

| Fault Point | What to Verify |
|---|---|
| Before sending command | No side effects and safely retryable |
| After command commits but before response | Client retry does not duplicate effect |
| Between two independent commands | Rollback/compensation exists or intermediate state is tracked |
| Before transaction commit | Uncommitted writes are never acknowledged |
| During commit / uncertain response | Mechanism exists to resolve transaction outcome |
| After DB commit but before event publish | Outbox/change feed prevents lost state changes |
| Consumer receives event but has not applied effect | Retries exist and processing state is accurate |
| After effect applied but before event ack | Consumer deduplicates and does not reapply |
| During replica failover | Durability and read consistency satisfy contract |
| During TTL/cleanup execution | Never restores stock twice, never deletes renewed state |

A **fault injection test** must specify initial conditions, fault point, retry behavior, and allowed final states. When running against real infrastructure, execute only in controlled environments with test data or approved chaos scenarios; never randomly break production services.

## 32. Observability Metrics Matched to Each Atomic Scope

| Metric Group | What to Track | Anomaly Signal |
|---|---|---|
| Conditional writes | success/failure counts by condition type | Spike in conflicts, abnormal inputs |
| Idempotency | duplicate requests/events and effect-application counts | Single key producing multiple outcomes |
| Transactions | commits/aborts, retries, conflicts, duration | Overly large or stalled transactions |
| Redis script/MULTI | latency, errors, blocked time, `WATCH` aborts | Long scripts, `WRONGTYPE` between commands |
| DynamoDB | conditional check failures, throttling, transaction cancellations | Hot item/capacity or write races |
| Cassandra | LWT contention/latency, unavailables/timeouts, batch warnings | Heavy coordination or hot partitions |
| Read models | event lag, mismatch counts, replay backlog | Derived views failing to converge |
| Business invariants | negative stock, duplicate seat claims, ledger imbalances | Business bugs despite API success |
| Durability | replication lag, failover/ack errors, restore tests | Failing expected durability levels |

Not every engine exposes metrics under the same names. Several must be measured at the application layer or via reconciliation jobs. Link technical metrics directly to **the business conditions being protected**, rather than watching only CPU and total request counts.

## 33. Common Misconceptions

| Misconception | Why It Is Wrong | Sound Reasoning |
|---|---|---|
| “One API request is one transaction” | An API may invoke multiple commands and services | Identify each commit unit |
| “One `updateMany` command is atomic across all documents” | Each document may update atomically on its own | Use a transaction when set-wide all-or-nothing is needed |
| “Atomic writes mean you can never oversell” | Writing `SET` from a stale snapshot still suffers lost updates | Conditional read–modify–write |
| “Redis `DECRBY` prevents negative values” | Decrement does not enforce business invariants | Script/CAS/conditional logic |
| “Redis Lua rolls back if a later command errors” | Writes before a runtime error may persist | Pre-validate, design scripts and retries |
| “Redis pipelining is `MULTI/EXEC`” | Pipelining optimizes command transport, not transactions | Pick mechanism by requirement |
| “One DynamoDB partition is one transaction” | One partition key holds many items | Use conditional item writes / `TransactWriteItems` |
| “Cassandra `BATCH` equals a SQL transaction” | Batches lack full SQL isolation/rollback | Understand logged/unlogged/LWT and scopes |
| “Sharing a partition protects all invariants” | Data placement and atomicity are distinct concepts | Verify mutation/transaction guarantees |
| “Atomic single row makes two rows atomic” | Row guarantees do not extend across rows | Transactions/workflows for multiple rows |
| “Atomic increment means the event ran once” | Retries can increment a second time | Idempotency and deduplication |
| “Timeout means the DB didn't write” | Response may be lost after commit | Verify by logical key |
| “Transactions remove the need for unique constraints” | Races and logical keys still need protection | Constraints + appropriate transactions/isolation |
| “Snapshot reads guarantee all invariants hold” | Write skew can still happen | Choose proper isolation/coordination |
| “Writing source means all caches are updated” | Read models can lag | Track freshness, retries, and reconciliation |
| “TTL deleting a reservation restores stock” | Key cleanup is not business compensation | Dedicated reservation workflow |
| “Embed everything in one document for consistency” | Size limits, hotspots, and diverging lifecycles | Smallest aggregate strong enough |

## 34. Decision Flow for a NoSQL Write Operation

~~~mermaid
flowchart TD
    A["Define business operation"] --> B["List fields/keys/documents/items/rows that must change together"]
    B --> C["Write invariants and before/after states"]
    C --> D{"Fits one engine-supported atomic unit?"}
    D -->|"Yes"| E["Conditional atomic update / CAS / unique key"]
    D -->|"No"| F{"Multi-unit transaction covers required scope?"}
    F -->|"Yes"| G["Transaction + conflict/retry handling"]
    F -->|"No or multi-service"| H["Saga/reservation/outbox/inbox/compensation"]
    E --> I["Add request/event idempotency"]
    G --> I
    H --> I
    I --> J["Lock in write concern/consistency/durability"]
    J --> K["Test concurrency + crash + network ambiguity"]
    K --> L["Reconcile invariants and monitor production"]
~~~

Apply step by step:

1. **Name the action accurately:** create-only, update-only, reserve, confirm, release, or replace.
2. **Identify identity:** `_id`, key, PK/SK, row key, partition/clustering key, tenant scope.
3. **Write invariants:** non-negative stock, valid state transitions, no double-booked seats.
4. **Determine atomic scope:** single field, single document, single item, single row, or multiple entities.
5. **Read actual engine guarantees:** single command, transaction, LWT/CAS, unique constraints, and cluster limits.
6. **Put conditions inside the write:** avoid unprotected GET-then-SET.
7. **Design the retry path:** stable IDs, idempotency keys, handling uncertain outcomes.
8. **Separate external side effects:** outbox, inbox, saga, and compensating workflows.
9. **Choose read/write consistency and durability:** never extrapolate from atomicity to replication.
10. **Verify:** run concurrently, inject controlled faults, inspect final state, and reconcile.

## 35. Practice Exercises

### Exercise 1 — Name the Atomic Boundary

For **MongoDB `updateOne`**, **MongoDB `updateMany`**, **Redis `DECRBY`**, **DynamoDB `UpdateItem`**, **Bigtable row mutation**, and **Cassandra `BATCH`**, state what boundary is protected by each mechanism and what must never be assumed atomic by default. Explain why **a single client statement** is not a sufficient definition of atomicity.

### Exercise 2 — Non-Negative Stock Reservation in MongoDB

Inventory has **available = 5**, and two customers simultaneously want to reserve **4**. Write an **`updateOne`** using **`$gte`**, **`$inc`**, and `tenantId` so only a valid request deducts stock. State the final outcome and how to distinguish insufficient stock from a missing item.

### Exercise 3 — Two `updateOne` Calls on the Same Document

A developer uses one command to decrement `available` by 3 and a second command to increment `reserved` by 3. Identify the partial state if a crash occurs between the two commands and rewrite them as **one `updateOne`** modifying multiple fields together.

### Exercise 4 — Partially Failed `updateMany`

A job assigns `campaignId` to 50,000 product documents using **`updateMany`**. The job is interrupted mid-way. Why can't you assume all products were updated or automatically rolled back? Design status querying, idempotent retries, and checkpointing.

### Exercise 5 — Redis Counter

Redis key `stock = 5`, and two clients concurrently run **`DECRBY 4`**. Explain the possible outcomes and write a Lua script that deducts only if enough stock remains. Why does the script resolve the race yet fail to prevent duplicate effects from event retries?

### Exercise 6 — Redis Lua Mid-Script Failure

A script runs **`INCR`** successfully and then executes **`HSET`** on the same String key, triggering `WRONGTYPE`. Explain why you cannot treat it as having SQL-style rollback. Propose pre-checks and safe error handling.

### Exercise 7 — Redis WATCH

Two workers want to update loyalty points in a JSON String profile. Describe a `WATCH–GET–MULTI–EXEC` flow with result checking, retry logic when the watched key changes, and why pipelined GET/SET cannot prevent lost updates.

### Exercise 8 — DynamoDB Single Item vs. Multiple Items

An inventory item holds **availableStock** and **reservedStock**. Sketch an `UpdateExpression`/`ConditionExpression` to atomically reserve 3 units on the item. Then explain why placing **ORDER#1001**, **ORDER#1002**, and **SUMMARY** under the same PK does not create a transaction across all three.

### Exercise 9 — DynamoDB TransactWriteItems

Checkout must create an order and reserve one SKU. Propose the required transaction actions, write conditions, and logical keys. Explain how to handle transaction conflicts, timeouts, and retries by idempotency key, noting that the payment provider remains outside the transaction.

### Exercise 10 — Cassandra Conditional Writes

A reservation table keyed by **show_id + seat_id** has `status = AVAILABLE`. Two guests try to reserve seat `A12` simultaneously. Compare an **unconditional `UPDATE`** with **`UPDATE ... IF status = 'AVAILABLE'`** and reading **`[applied]`**. Explain LWT overhead and why CQL `BATCH` does not replace all isolation guarantees.

### Exercise 11 — Bigtable/HBase Row Boundary

An inventory row holds `available`/`reserved`, while reservation history lives in a separate row. Identify which changes fit inside a single row mutation and which parts require a dedicated transaction/workflow to uphold shared invariants.

### Exercise 12 — Retry After Timeout

A `+100` points API committed, but the response was lost. The client retries. Design the `eventId`, processing record, points credit, and crash handling before/after applying the effect without double-counting or dropping points.

### Exercise 13 — Write Skew

Two employees are allowed to go off duty if they observe “someone else is still on duty.” Two separate transactions update two different records. Describe the invalid state that can result and design an appropriate coordination point or isolation level so one employee always remains on duty.

### Exercise 14 — Cross-Service Transaction

Orders live in MongoDB, inventory in DynamoDB, payments over HTTP, and dashboards in Redis. List which steps can be protected by local transactions, which require saga/outbox/inbox, what intermediate states exist, and how to reconcile when payment times out.

### Exercise 15 — Invariants and Read Models

The source order transitioned to `PAID`, yet the dashboard shows `PENDING` for 8 seconds. If the contract permits up to 30 seconds of dashboard lag, is this necessarily an atomicity bug? Identify lag, retry, version, and reconciliation metrics to prove read views eventually converge.

### Exercise 16 — Choosing Aggregate Boundaries

A team wants to embed the entire order, payment, and event history into the customer document to make “everything atomic.” Analyze size limits, hot documents, authorization, and lifecycles, and propose cleaner boundaries for customer, order, inventory, and payment.

### Exercise 17 — Test Plan

Write a test plan for stock reservation covering **concurrent requests**, **network timeout after commit**, **rollback on transaction failure**, **duplicate event delivery to consumers**, **replica failover**, and **delayed TTL cleanup**. For each test, specify initial state, action, allowed final state, and observed evidence.

### Exercise 18 — Writing a Technical Contract

Choose a `CreateReservation` API and document it concisely: **identity key**, **single-unit atomicity boundary**, **conditional predicate**, **write concern/durability**, **idempotency key**, **conflict outcome**, **timeout behavior**, **external side effects**, and **reconciliation metrics**. Avoid vague claims like “the database handles it automatically.”

---

**Conclusion:** Atomicity in NoSQL must always be tied to **a verifiable scope**: a command, a key, a document/item, a row/partition under engine semantics, or a supported multi-unit transaction. **One command is not automatically atomic across every record it touches; one partition is not automatically a transaction; an atomic write does not by itself prevent retries, lost updates, write skew, or failures outside the database.** Sound design means writing invariants first, selecting the smallest data unit that protects them, embedding conditions inside writes, extending with transactions or workflows when needed, and verifying under concurrency, network faults, and failover. Only when atomic boundaries are stated explicitly does an engineering team know **what is guaranteed immediately**, **what requires coordination**, and **what must be reconciled later**.
