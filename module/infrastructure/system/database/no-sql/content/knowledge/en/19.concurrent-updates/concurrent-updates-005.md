# Atomic Increments/Decrements and Their Guarantee Boundaries

A NoSQL system stores sellable inventory:

~~~~json
{
  "sku": "BOOK-42",
  "available": 10
}
~~~~

During peak hours, 100 order requests may try to deduct stock concurrently. If each Java application **reads available, subtracts locally, and writes back**, multiple operations can act on the same stale value, causing a **lost update**: the quantity in the database no longer reflects how many units were sold.

Many NoSQL engines provide **atomic increment/decrement operations** such as increment, decrement, add, atomic update, or counters. These operations avoid client-side read–modify–write for a value within the engine's guaranteed boundary. Yet "atomic" **does not automatically mean** non-negative, no overselling, no duplicate writes on retry, no data loss after failover, no divergence across replicas, or transactions protecting multiple documents and services.

Within the **Concurrent Updates** chapter of **NoSQL Database**, this lesson explains precisely what atomic increments/decrements solve, where **atomicity boundaries** lie, how to combine **conditions, versions, idempotency, and transactions**, and how to verify them with examples from MongoDB, DynamoDB, Redis, Cassandra, HBase, and Java.

> **Scope:** APIs, consistency guarantees, and durability vary by product, version, and configuration. Code snippets are conceptual examples or common APIs; they do not replace checking documentation for your exact database. Workload figures and performance outcomes are hypothetical for reasoning practice.

## 1. Why Does Read–Modify–Write Easily Suffer from Lost Updates?

Suppose a counter starts at 10. Two requests each want to sell one item.

~~~~text
Time              Request A                Request B
----------------------------------------------------------------
T0                Read stock = 10
T1                                         Read stock = 10
T2                Compute 10 - 1 = 9
T3                                         Compute 10 - 1 = 9
T4                Write stock = 9
T5                                         Write stock = 9
----------------------------------------------------------------
DB result = 9, even though two deductions were processed.
Correct value if both deductions succeeded = 8.
~~~~

This is a **lost update**: both writers compute from the same snapshot, and the later writer overwrites the earlier writer's result.

An unsafe Java implementation:

~~~~java
long current = inventoryRepository.getAvailable("BOOK-42");
long updated = current - 1;
inventoryRepository.setAvailable("BOOK-42", updated);
~~~~

Three lines of code **are not one atomic operation** just because they sit in the same method or because the Java variable is a long. If you run multiple application instances, even `synchronized` inside one JVM does not protect the system as a whole.

### 1.1. Atomic Decrement Moves the Calculation Into the Database

Instead of read–compute–write:

~~~~text
Client A -> AtomicDecrement(stock, 1)
Client B -> AtomicDecrement(stock, 1)

Database applies each decrement as an atomic operation
on the protected object per the engine contract.
~~~~

A valid history could be:

~~~~text
Initial: 10
A: -1 -> 9
B: -1 -> 8
Final: 8
~~~~

If both operations actually apply once, no other writer interferes, numeric types do not overflow, and the counter is not reinitialized, the result is 8.

### 1.2. Atomic Increment Differs from Assigning an Absolute Value

Two styles of update:

- **SET stock = 9:** sets the value to 9, saying nothing about which state it was derived from.
- **DECREMENT stock BY 1:** asks the database to take the current state and apply a -1 change within the engine's atomicity scope.

A **SET**-style operation can still be safe if paired with a **conditional write/version check or transaction**. The issue is not that SET syntax is wrong, but that the application writes a value computed from a stale read without a concurrency guard.

## 2. "Atomic" Is a Scoped Guarantee

**Atomicity** is a property of **a set of changes within a defined boundary**: per the engine contract, it cannot be observed or executed as independent partial pieces violating published semantics.

However, that boundary can be:

- **One field of one document**.
- **Multiple fields within the same document/item/row**.
- **One command on one key**.
- **Multiple items within a database-supported transaction**.
- **A transaction consistent within a partition boundary**.
- **A script running on a single Redis node**, with its own caveats regarding runtime errors and persistence.

There is no universal rule that "NoSQL is only atomic per row," nor that "every NoSQL engine supports arbitrary transactions." You must read the contract for **the exact operation, engine, and configuration**.

### 2.1. Six Questions to Ask Before Trusting an Atomic Counter

| Question | Example |
| --- | --- |
| **Atomic over what object?** | Single document BOOK-42 or every item in the store? |
| **Are increment/decrement and condition in the same operation?** | Deduct only if available >= quantity |
| **Is the value protected from other writers?** | Can another writer overwrite it using an absolute SET? |
| **At what durability level does the client get ACK?** | Single replica, quorum, majority, WAL flush? |
| **After losing ACK, will a retry apply again?** | Deduct 1 twice for a single intent? |
| **Do read-after-write paths see the new result?** | Primary vs. lagging replica/GSI/cache? |

Only after answering these can you say **which business requirements the counter satisfies**.

### 2.2. Atomicity Differs from Isolation, Durability, Consistency, and Idempotency

| Property | Concern | Does atomic increment guarantee it alone? |
| --- | --- | --- |
| **Atomicity** | Not split apart within operation scope | Yes, within the published scope |
| **Isolation** | How concurrent operations affect/observe each other | Does not imply isolation for the entire workflow |
| **Durability** | Which crashes/failovers an ACKed value survives | Depends on write mechanism and configuration |
| **Read consistency** | Whether readers see the new value immediately | Depends on replica/read mode |
| **Idempotency** | Whether retrying the same intent causes extra effects | **No**, +1 is usually non-idempotent |
| **Business invariant** | Non-negative, within quota, no double charges | Requires suitable conditions/transactions/ledgers |
| **Cross-item atomicity** | Two keys/documents update together or not at all | Only if a supported transaction spans both |

A **+1** increment can be atomic, yet running it twice still adds **+2**. Atomicity protects **a single execution**, while idempotency protects **re-sending the same intent multiple times**.

## 3. Atomic Increment and Conditional Decrement Are Different Needs

For **page views**, it can be acceptable to increment the counter whenever a view is recorded.

For **inventory**, we usually require the invariant:

\[
\text{available} \ge 0
\]

A plain atomic decrement does not forbid negative numbers on its own:

~~~~text
available = 0
AtomicDecrement(1)
available = -1
~~~~

Atomicity held completely: the decrement applied cleanly, yet **the business invariant was violated**.

### 3.1. Condition and Decrement Must Share the Same Atomic Boundary

Suppose two buyers both try to buy the last item:

~~~~text
available = 1

A: Read available=1
B: Read available=1
A: Decrement(1)
B: Decrement(1)

available = -1
~~~~

Both decrements may **each be atomic**, yet the **prior check** was not protected together with them. The conceptually right way:

~~~~text
ConditionalDecrement(key, qty):
    if available >= qty
        available := available - qty
        return SUCCESS
    else
        leave unchanged
        return INSUFFICIENT_STOCK
~~~~

**Evaluating the condition and writing must be executed by the engine as one atomic unit**. Do not split it into two independent requests, GET then DECR.

### 3.2. Three Distinct Invariants

Distinguish:

1. **No lost increments/decrements:** each operation applies accurately per engine atomicity.
2. **Non-negativity:** accept decrements only when the current value is large enough.
3. **No duplicate deductions for the same intent:** retrying an operationId does not deduct a second time.

A conditional decrement can satisfy (1) and (2) yet **still fail (3)** if the client resends a fresh request after a timeout.

### 3.3. Decrement Quantity Is Not Always 1

When quantity can exceed 1, the condition must evaluate against a validated quantity:

~~~~text
available = 5

Request A: reserve 3
Request B: reserve 3

Only one request may succeed.
The other request must receive conflict/insufficient stock.
~~~~

Before sending the command:

- Validate **quantity > 0**.
- Check business upper bounds on quantity.
- Verify the unit of measure (**pieces, kg, cents, views**, etc.).
- Ensure subtraction cannot overflow the numeric type.
- Attach an operationId if retry protection is needed.

Never allow clients to pass quantity = -3 into a **decrement by quantity** command, or it turns into a stock increase.

## 4. MongoDB: `$inc` on a Single Document

MongoDB provides the **$inc** operator to adjust numeric fields without the client reading and writing back an absolute value.

Example:

~~~~javascript
db.inventory.updateOne(
  { _id: "BOOK-42" },
  { $inc: { available: -1 } }
);
~~~~

If multiple writers update a field in the **same document**, MongoDB maintains atomicity of each update operation on that document per engine guarantees. A writer does not need to know the current count beforehand to request subtracting 1.

### 4.1. Never Silently Let Stock Go Negative

Conditional update:

~~~~javascript
const qty = 3;

const result = db.inventory.updateOne(
  {
    _id: "BOOK-42",
    available: { $gte: qty }
  },
  {
    $inc: {
      available: -qty,
      version: 1
    }
  }
);

if (result.matchedCount === 0) {
  // No document matched the condition.
  // SKU may not exist or stock is insufficient.
}
~~~~

**The `available >= qty` predicate and `$inc` reside in the same `updateOne`**, so writers contending on the same document cannot both pass the check based on a state already altered by the other writer.

This condition is meaningful when:

- available has a valid numeric type.
- quantity is positive and validated.
- Every path modifying available obeys compatible invariants.
- No bug or maintenance job forcibly sets stock negative.
- Update results are interpreted under an appropriate write concern.

Do not assume **matchedCount = 0** strictly means "out of stock": the document might be missing, the field might have the wrong type, or another filter failed.

### 4.2. `$inc` Has Specific Behavior When a Field Is Missing/Null

In MongoDB, **$inc** can create a numeric field when missing per operator rules, whereas a **null** field or incompatible type can error. If available is a required field, enforce schema validation and avoid relying on missing fields defaulting silently.

A new warehouse entry missing available should not automatically "increment to 1" unless business rules explicitly define that.

### 4.3. Updating Multiple Fields in the Same Document

Suppose the same document stores:

~~~~json
{
  "_id": "BOOK-42",
  "available": 5,
  "reserved": 2,
  "sold": 10,
  "version": 18
}
~~~~

One operation:

~~~~javascript
db.inventory.updateOne(
  {
    _id: "BOOK-42",
    available: { $gte: 2 }
  },
  {
    $inc: {
      available: -2,
      reserved: 2,
      version: 1
    }
  }
);
~~~~

Within the scope of **a single document update**, the related fields update together under update atomicity. However, if another service stores the **order** in a different document, this operation does not create that order in the same transaction.

### 4.4. Java Driver: Conditional Inventory Decrement

Example with the MongoDB Java driver:

~~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;

public final class InventoryRepository {
    private final MongoCollection<Document> inventory;

    public InventoryRepository(MongoCollection<Document> inventory) {
        this.inventory = inventory;
    }

    public boolean reserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        UpdateResult result = inventory.updateOne(
                and(eq("_id", sku), gte("available", quantity)),
                combine(
                        inc("available", -quantity),
                        inc("reserved", quantity),
                        inc("version", 1)
                )
        );

        return result.getMatchedCount() == 1;
    }
}
~~~~

This snippet illustrates **a single conditional update**. It does not yet address:

- Retrying after a lost ACK.
- Writing the booking/order in another document.
- Auditing and an operation ledger.
- Write concern selection and failover recovery.
- Reporting outcomes when the update does not match.

**Never automatically invoke reserve again with a new operationId on a network timeout.**

### 4.5. Multi-Document Transactions When Needed

If "deduct stock and create order" must commit together, use a **multi-document transaction** in MongoDB within product limits/constraints.

~~~~text
BEGIN TRANSACTION
  Conditional decrement Inventory BOOK-42
  Insert Order O-901
  Insert OperationResult OP-101
  Insert Outbox OrderCreated
COMMIT
~~~~

Execute all operations under the **same session/transaction** and handle conflicts, retries, and unknown commit results per driver guidance. Never assume calling multiple sequential updateOne methods in Java automatically forms a transaction.

## 5. DynamoDB: Per-Item Atomic Updates and Conditions

DynamoDB provides **UpdateItem** for updating an item alongside conditional expressions.

Example data model:

~~~~text
Table Inventory
  PK: SKU#BOOK-42
  available: N(5)
  reserved: N(2)
  version: N(18)
~~~~

A conditional UpdateItem command:

~~~~text
ConditionExpression:
  attribute_exists(PK) AND available >= :qty

UpdateExpression:
  SET available = available - :qty,
      reserved = reserved + :qty,
      version = version + :one
~~~~

In practice, use **ExpressionAttributeNames/Values** to map attribute names and parameters, especially for reserved keywords or custom attributes.

### 5.1. AWS SDK for Java v2 Example

~~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ReturnValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemResponse;

public final class DynamoInventory {
    private final DynamoDbClient client;

    public DynamoInventory(DynamoDbClient client) {
        this.client = client;
    }

    public UpdateItemResponse reserve(String sku, long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        return client.updateItem(UpdateItemRequest.builder()
                .tableName("Inventory")
                .key(Map.of(
                        "PK", AttributeValue.builder()
                                .s("SKU#" + sku).build()
                ))
                .conditionExpression(
                        "attribute_exists(#pk) AND #available >= :qty"
                )
                .updateExpression(
                        "SET #available = #available - :qty, " +
                        "#reserved = #reserved + :qty, " +
                        "#version = #version + :one"
                )
                .expressionAttributeNames(Map.of(
                        "#pk", "PK",
                        "#available", "available",
                        "#reserved", "reserved",
                        "#version", "version"
                ))
                .expressionAttributeValues(Map.of(
                        ":qty", AttributeValue.builder()
                                .n(Long.toString(quantity)).build(),
                        ":one", AttributeValue.builder().n("1").build()
                ))
                .returnValues(ReturnValue.ALL_NEW)
                .build());
    }
}
~~~~

This example assumes **available, reserved, and version already exist with valid N types**. Some missing-field scenarios need controlled initialization such as `if_not_exists` in the expression, though missing stock should not silently default to 0 if that signals a schema bug.

A **ConditionalCheckFailedException** confirms the condition failed for that attempt, whereas a **network timeout after sending the request** does not prove UpdateItem was not applied. For critical bookings, idempotency is still required.

### 5.2. ADD vs. SET Arithmetic

DynamoDB supports numeric update expressions including **ADD** and **SET arithmetic**. Choose based on field and semantics.

For example, updating a view count:
 
~~~~text
ADD viewCount :one
~~~~

For stock, use **conditions and updates** in the same operation to block overselling. **ADD -1** does not prevent negative values without a suitable condition.

### 5.3. Multi-Item TransactWriteItems

If you must write:

~~~~text
Inventory item
Order item
OperationResult item
Outbox item
~~~~

as one transaction, **TransactWriteItems** is an option within service limits. Specify all conditions, keys, and item counts, and remember API constraints forbid multiple actions on the same item in one transaction.

TransactWriteItems' **ClientRequestToken** supports idempotency for a **bounded time window** per the service contract. For retries spanning days or payment workflows, add a **durable operation ledger/business key**.

### 5.4. Replicas and GSIs Are a Separate Concern

A committed UpdateItem on the base table does not mean a **Global Secondary Index** query immediately sees the new quantity. GSIs update asynchronously; if you use a GSI to decide stock looks available and then decrement at the source, the decision must still be enforced by a condition on the main table.

**Never use a stock number on a search index or eventual GSI as the final gate to sell.**

## 6. Redis: INCRBY, DECRBY, and Their Limits

Redis supports commands like:

~~~~redis
SET counter:views:post-42 100
INCR counter:views:post-42
INCRBY counter:views:post-42 10
DECRBY counter:views:post-42 3
GET counter:views:post-42
~~~~

Single-key increment/decrement commands execute atomically under the Redis instance's command execution model. Two clients calling INCR concurrently do not need to GET and SET back.

### 6.1. Atomic Commands Do Not Guarantee Non-Negativity

~~~~redis
SET stock:BOOK-42 0
DECRBY stock:BOOK-42 1
GET stock:BOOK-42
~~~~

The value can become **-1**. There is no "deduct only if sufficient stock" condition in default DECRBY.

### 6.2. Lua Script to Combine Condition and Decrement

A script executed on Redis can check state and decrement in one call:

~~~~lua
-- KEYS[1]: stock key
-- ARGV[1]: positive quantity (validated by caller)
local raw = redis.call('GET', KEYS[1])
if not raw then
    return redis.error_reply('STOCK_NOT_FOUND')
end

local qty = tonumber(ARGV[1])
if not qty or qty <= 0 or qty ~= math.floor(qty) then
    return redis.error_reply('INVALID_QUANTITY')
end

local stock = tonumber(raw)
if not stock then
    return redis.error_reply('INVALID_STOCK_VALUE')
end

if stock < qty then
    return 0
end

local remaining = redis.call('DECRBY', KEYS[1], qty)
return remaining
~~~~

Idea: **condition checking and mutation sit inside one script without interleaving commands on the same Redis execution context**.

Still:
- Do not equate **atomic execution** with durable commit across crashes.
- If a script runs multiple writes and hits a runtime error, Redis provides no relational rollback for writes already executed.
- Scripts should validate inputs and error cases **before mutating** whenever possible.
- Redis Cluster requires keys in a multi-key operation/script to obey hash-slot and cluster constraints.
- A script on a stock key does not create an order in another database.
- Timeouts after EVAL can still leave the client with an UNKNOWN outcome.

For large integers, pay attention to **Redis integer ranges** and Lua's number handling; verify numeric bounds/precision across client, script, and commands rather than assuming every Java long survives all Lua operations losslessly.

### 6.3. WATCH/MULTI/EXEC

A workflow can use **WATCH** to monitor a key, read first, then **MULTI/EXEC** to commit if the key hasn't changed:

~~~~text
WATCH stock:BOOK-42
GET stock:BOOK-42
# client checks stock >= quantity
MULTI
DECRBY stock:BOOK-42 quantity
EXEC
~~~~

If the key changed before EXEC under WATCH semantics, the transaction is aborted and the client must retry from the start. **Never use GET then DECRBY without WATCH/script/guard**.

Note that **MULTI/EXEC does not provide relational rollback when a command inside EXEC fails at runtime**. Neither Lua scripts nor Redis transactions extend atomicity to payment providers or other NoSQL stores.

### 6.4. Persistence and Failover

Redis offers persistence/replication depending on configuration. An atomic command on one instance is not automatically **durable across power loss or replicated to the node that becomes leader**. Read the durability/replication contract before using a Redis counter as a **financial ledger** or sole source of confirmed bookings.

Using Redis for caching, rate limiting, or approximate counters can fit well; using it for strict inventory requires tighter persistence, recovery, and idempotency design.

## 7. Cassandra: Counter Columns vs. LWT on Regular Columns

Cassandra provides a **counter** type with increment/decrement update semantics. Example:

~~~~sql
CREATE TABLE page_views_by_day (
    page_id text,
    day_bucket date,
    views counter,
    PRIMARY KEY ((page_id), day_bucket)
);
~~~~

An increment:

~~~~sql
UPDATE page_views_by_day
SET views = views + 1
WHERE page_id = 'post-42'
  AND day_bucket = '2026-11-14';
~~~~

Counters support distributed counting workloads under Cassandra's model, yet **should not be treated as a suitable primitive for every transactional invariant**.

### 7.1. Counter Updates Are Not Idempotent Under Retries

If a client sends +1, the server applies it, the ACK is lost, and the client resends +1:

~~~~text
Attempt 1: +1 applied, ACK lost
Attempt 2: +1 resent
Result can increase by 2 total.
~~~~

A counter increment **is not an idempotent SET**. Uncontrolled retries cause overcounting. In Cassandra, you must also consider consistency, replication, counter internals, and specific timeouts to determine readability and convergence.

### 7.2. Counter Tables Have Schema and Operation Restrictions

Cassandra enforces specific rules for counter tables; you cannot freely mix counter columns and regular columns in the same table like a standard business table. Nor are counter updates a drop-in substitute for **lightweight transactions (LWT) with `stock >= qty` conditions**.

If a problem requires **strict non-negativity**, you can use regular columns with LWT compare-and-set within an appropriate scope.

Conceptual example on an inventory table with regular columns:

~~~~sql
-- After reading and seeing available=10:
UPDATE inventory
SET available = 9
WHERE sku = 'BOOK-42'
IF available = 10;
~~~~

Two writers both acting on available=10 can only have one pass the LWT condition; the other must re-read and recompute.

**Key distinction:** Cassandra does not provide a general **`available = available - 1`** expression on regular numeric columns to compute and check stock simultaneously. With regular columns, you use **CAS against the old value** with bounded retries; with counter columns, semantics and constraints differ.

### 7.3. CAS Also Needs Business-Level Idempotency

If an LWT updates stock from 10 to 9 and the response is lost, the client must not generate a fresh nameless decrement intent. Reading available=9 does not prove **who decremented it** if other writers exist.

If you need to confirm "OP-101 reserved stock", store an operationId or ledger within a supported atomic boundary. Multi-partition or multi-step cases require a different design; **a single-row LWT does not encompass an entire order workflow**.

## 8. HBase: Row-Level Increment and Other Boundaries

HBase supports row-scoped atomic operations under HBase's contract, including **Increment**. A Java application can add page views to a cell in a row.

Conceptual example with the HBase Java API:

~~~~java
import org.apache.hadoop.hbase.client.Increment;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.util.Bytes;

public class ViewCounter {
    public long incrementView(Table table, String pageId)
            throws java.io.IOException {
        byte[] rowKey = Bytes.toBytes(pageId);

        Increment increment = new Increment(rowKey);
        increment.addColumn(
                Bytes.toBytes("stats"),
                Bytes.toBytes("views"),
                1L
        );

        Result result = table.increment(increment);
        return Bytes.toLong(
                result.getValue(
                        Bytes.toBytes("stats"),
                        Bytes.toBytes("views")
                )
        );
    }
}
~~~~

This code assumes the **stats** column family exists and the cell stores a compatible numeric representation. A row-level atomic increment does not merge two different rows or tables into a shared transaction.

For **checking stock before deducting**, you need compare-and-mutate / check-and-mutate or a transaction mechanism supported by your HBase version, rather than assuming increment prevents negatives.

Additionally, after a network timeout, reading the final counter does not always tell whether a specific client's increment applied: you need **operation identity** when duplicate execution is disallowed.

## 9. Atomic Counters and Multi-Document Limits

Suppose an order contains two SKUs:

~~~~text
Order O-901:
  2 x SKU-A
  1 x SKU-B
~~~~

We need to perform:

~~~~text
Inventory SKU-A: -2
Inventory SKU-B: -1
Create Order O-901
~~~~

If executed as three separate atomic writes:

~~~~text
1. SKU-A decrements successfully.
2. SKU-B fails due to insufficient stock.
3. Order is not created.
~~~~

The result is that **part** of the business action succeeded. Atomicity per **individual item** does not make the whole workflow atomic.

### 9.1. Architectural Options

**A. Multi-item transaction if supported by the system:**

~~~~text
BEGIN
  Conditional reserve SKU-A
  Conditional reserve SKU-B
  Insert Order O-901
  Insert OperationResult OP-101
COMMIT
~~~~

Verify transaction limits, partitioning, cost, isolation, and retries when commit outcomes are unknown.

**B. Redesign the aggregate so invariants live in one unit:**

If cardinality is small and fits access patterns, related counters can live in the same document/row; avoid bloating documents beyond size limits or creating hot keys.

**C. Saga / reservation workflow:**

~~~~text
Reserve SKU-A
Reserve SKU-B
If any step fails:
  Release reservations that succeeded
If all succeed:
  Confirm Order
~~~~

Every step needs **idempotency, pending states, timeouts, and compensation**. Compensation is a new forward action, not automatic cross-service rollback.

### 9.2. Multiple Independent Atomic Counters Cannot Enforce a Sum Invariant

Suppose a company-wide quota:

\[
\text{usedA} + \text{usedB} \le \text{limit}
\]

Each team updates its own counter:

~~~~text
Team A: usedA += 5
Team B: usedB += 5
~~~~

Even though each increment is atomic, the **sum** can exceed limit if totals are checked from stale reads. You need a shared write boundary, a transaction, pre-allocated quotas, or an appropriate **escrow/rights allocation** mechanism.

## 10. Counting vs. Reserving: Why Separate the Two Problems?

Not every counter needs the same guarantees.

| Scenario | Consequence of duplicate/lagging counts | Potentially suitable model |
| --- | --- | --- |
| Article view count | Small short-term variance acceptable | Distributed counters, eventual aggregation |
| Billable ad clicks | Overcounting affects billing | ID-based event dedup, ledger, reconciliation |
| Rate limiter | Short-term overage can be risky | Atomic limit check in an appropriate store |
| Sent email count | Retries can resend emails | Idempotency/provider keys and delivery ledger |
| Inventory | Negative/overselling breaks fulfillment | Conditional decrement, reservations, transactions |
| Wallet balance | Double debit causes financial loss | Transaction ledger and durable invariants |
| API quota | Must separate hard vs. soft quotas | Conditional counter or token bucket |
| Per-minute stats | Several-second display lag acceptable | Sharded/aggregated counters |
| Online user count | Affected by TTL/heartbeats | Approximate presence with expiration |
| Room booking capacity | Must block double-booking slots | Slot-level conditional guard, not just a counter |

Using one design for both **page views** and **wallet debits** is either way too expensive or dangerously incorrect.

### 10.1. Monetary Counters: Numeric Units Must Be Exact

Never use doubles for money requiring exact arithmetic. A wallet can store:

~~~~text
balanceMinor = 100000    // e.g., smallest currency unit per contract
~~~~

A debit command must:
- Validate positive amount and bounds.
- Check balance >= amount.
- Execute guard and decrement atomically.
- Attach paymentOperationId/ledger to block retries.
- Write an audit transaction with final status.
- Preserve correctness across failover/restore.

**A balance counter** can serve as a read-friendly projection, while an **immutable entry ledger** is typically needed in financial domains requiring auditing and reconciliation.

## 11. Retrying After Timeout: Atomicity Does Not Prevent Double Increments

Suppose a metric event count starts at 100. Client sends INCREMENT +1.

~~~~text
T0: Client sends +1
T1: Database applies -> 101
T2: ACK lost
T3: Client times out
T4: Client retries +1 as a new operation
T5: Database applies -> 102
~~~~

Each +1 was atomic. Yet business-wise there was only **one original event**, and the desired result is 101.

### 11.1. Difference Between Atomic and Idempotent

An **idempotent** function satisfies:

\[
f(f(x)) = f(x)
\]

For example, assigning a specific state (absent conflicts and other conditions) can be idempotent:

~~~~text
set active = true
set active = true
~~~~

Whereas:

~~~~text
increment 1
increment 1
~~~~

is not idempotent.

**This does not mean SET is always safe:** assigning from a stale read can cause lost updates or erase newer fields. Idempotency and concurrency correctness are two independent concerns.

### 11.2. Operation Ledger or Dedup Marker

An intent carries its own ID:

~~~~json
{
  "operationId": "OP-101",
  "sku": "BOOK-42",
  "quantity": 2,
  "status": "COMMITTED",
  "reservationId": "RES-901"
}
~~~~

A sound transaction:

~~~~text
IF operationId OP-101 is already COMMITTED:
  Return existing reservationId.

ELSE atomically:
  Check available >= 2.
  available -= 2.
  reserved += 2.
  Create reservation RES-901.
  Write OperationResult OP-101 -> RES-901, COMMITTED.
~~~~

If the ACK is lost, the client **retries with the same OP-101**. The ledger distinguishes the same intent from a new purchase.

### 11.3. Never Place Dedup Records Outside the Transaction Without Recovery

Broken flow:

~~~~text
1. Decrement stock.
2. Save processedOperationId.
~~~~

If the process crashes after 1 before 2, retries find no dedup ID and deduct again. Reversing the order is also broken:

~~~~text
1. Save processedOperationId.
2. Decrement stock.
~~~~

If it crashes after 1, the system may think the operation succeeded when stock was never deducted.

If two parts cannot be written atomically, use a **guarded state machine + reconciliation/saga** or restructure data placement to guarantee correctness.

### 11.4. Do Not Trust Eventual Read Models to Check Retries

A committed event where a **search index/GSI/cache** lags may return "OP-101 not found." That does not prove the decrement didn't happen. Query the **authoritative source with appropriate consistency** and retry under the same operationId.

## 12. Unknown Commit Outcomes and Not Inferring from Network Errors

When a client receives no ACK for an increment/decrement, possible realities include:

~~~~text
Case A: Request never reached the database.
Case B: Database rejected the condition.
Case C: Database applied the decrement; ACK was lost.
Case D: Server is still processing when the client timed out.
~~~~

All four look like a network timeout to the client. Thus the client must treat it as **UNKNOWN**, never immediately retrying as a brand-new action.

Handling pattern:

~~~~text
submit(operationId, sku, qty):
  response = sendConditionalReservation(operationId, sku, qty)

  if response == committed:
      return success(existingReservationId)

  if response == knownConflict:
      return insufficientStockOrConflict

  if response == timeout:
      return unknownAndReconcile(operationId)
~~~~

**An HTTP client deadline expiring does not cancel an already-sent operation.** Only terminal evidence from the server mechanism proves it did not commit.

### 12.1. Driver Retryable Writes Have Bounded Scope

Some drivers/databases offer **retryable writes** and mechanisms to recognize the same logical write request. This helps prevent re-applying a write within the driver's **specific contract scope**.

However, that **does not mean** any API request can be retried endlessly with fresh payloads and new operationIds. SDK retries, app retries, gateway retries, and worker retries are distinct layers.

Know:
- Which operation types the driver retries automatically?
- How unknown transaction commits are handled?
- How long retry identities live and across which failovers?
- Whether bookings/payments still need application-level idempotency?

### 12.2. A Read Returning "Operation Not Found" Is Not Enough

Even querying the primary strongly, an old request might still be in-flight and **commit right after the read**. To stop duplicates, you need a **unique/conditional guard** protecting operationId or an appropriate transaction identity.

Never replace "not found in cache" with "not found on primary" and think the problem is solved if two requests with the same operationId can still pass the creation check.

## 13. Counter Sharding: Reducing Hot Keys at the Cost of Reads and Accuracy

A counter updated by all writers can become a **hot key/hot partition**:

~~~~text
viewCount:popular-post
  Writer 1 -> +1
  Writer 2 -> +1
  ...
  Writer 50,000 -> +1
~~~~

Even if each increment is atomic, a single key can face more updates than one storage partition/node can handle. Symptoms:
- p99 spikes when traffic concentrates.
- Throttling/queuing/lock contention.
- Throughput stops scaling linearly as app instances are added.
- One shard runs far hotter than the rest.
- Retry storms when clients time out.

### 13.1. Sharded Counters

Instead of one key:

~~~~text
views:post-42:shard-00
views:post-42:shard-01
views:post-42:shard-02
...
views:post-42:shard-31
~~~~

Each event routes to one shard. Total:

\[
\text{views} = \sum_{i=0}^{31}\text{shard}_i
\]

This spreads write load. However:
- Reading the total must fetch multiple shards or read an aggregated projection.
- Totals may be stale if using eventual reads.
- Losing one shard or botching dedup skews the total.
- Changing shard counts needs a migration/aggregation plan.
- Retried events can land on a different shard unless **deterministically mapped by eventId**, causing double counting.

### 13.2. Should Sharded Counters Enforce Non-Negative Inventory?

Not by default.

Suppose the sum of available across 10 shards is 5. Two requests in two regions both read total 5 and decrement **two different shards**. Each shard decrements atomically, yet the system **has no point enforcing the global invariant**; the total can go negative.

For inventory with hard limits, use:
- An atomic guard point sized appropriately for the load.
- Transactions supporting the invariant.
- Or pre-allocated reservation rights via **escrow/bounded counters** with strict transfer rules.

Never use sharding purely to solve a hot partition while breaking business invariants.

## 14. CRDT Counters and Convergence Scope

In some distributed systems, **CRDT counters** let multiple replicas increment/decrement independently and merge state while converging toward a designed result.

For instance, a **PN-counter** conceptually tracks two components:

~~~~text
P: total increments
N: total decrements
Value = P - N
~~~~

Components are tracked per replica and merged via suitable operations.

Strengths:
- Accepts updates across multiple replicas during network partitions.
- Merges converge without synchronizing every increment.
- Useful for statistics that tolerate eventual consistency.

Limitations:
- Reads across replicas can differ before synchronization.
- Counters can go **negative** without extra mechanisms.
- CRDTs do not inherently know which events are duplicates from retrying the same intent.
- They do not automatically enforce invariants across **two counters** or a payment transaction.
- You must understand the exact CRDT implementation for identity, merging, and retention.

### 14.1. Escrow / Bounded Counters for Hard Quotas

Another approach pre-allocates **decrement rights** across regions:

~~~~text
Global stock = 100

Region A may reserve up to 40
Region B may reserve up to 35
Region C may reserve up to 25
Total rights = 100
~~~~

Each region can decrement **within its granted rights** without synchronizing every request across all regions, provided grant/transfer rules are strictly guarded.

However:
- Transferring rights between regions must avoid double-spending.
- When a region disconnects, its unused rights become temporarily unavailable.
- Restocking or cancelling reservations must update rights validly.
- Recovery, duplicate messages, and failover require thorough verification.

Escrow is a **specialized distributed design**, not a toggle in standard NoSQL counter APIs.

## 15. Atomicity and Read Consistency: Why Readers Can See Stale Values

Suppose an inventory UpdateItem just returned success, yet the listing page reads from a **search index or replica**.

~~~~text
T0  Source available: 5 -> 4 (committed)
T1  Listing read model still shows available: 5
T2  Pipeline updates read model to 4
~~~~

The decrement at the source was atomic. The issue is **the freshness of the separate read path**.

Design choices:
- Listing UI can display **estimated** availability.
- Product detail pages should read fresher stock when needed.
- Checkout must **enforce conditions at the authoritative source**, never trusting a stale index.
- Admin flows needing **read-your-writes** can carry a version token and fall back to the source if projections lag.

**Atomic writes do not make every replica, cache, and projection synchronous automatically.**

### 15.1. Reading the Returned Value from an Increment

Some APIs return the **new value** after an update, e.g., UPDATED_NEW/ALL_NEW or INCRBY's return value, sparing the client an extra GET.

Still, distinguish:
- Is the returned value the **post-operation** value?
- Under which write concern was that state accepted?
- If the response is lost, what does the client know?
- If other writers keep updating afterward, the returned value may no longer reflect current state.

Some systems return old or new values depending on configuration; never guess from the word "update" without checking ReturnValues.

### 15.2. Snapshot Reads and Aggregations

A request summing multiple shards at slightly different instants can observe an **inconsistent snapshot** unless the engine provides a multi-shard snapshot read. Even when every GET is atomic, the sum may not correspond to any single point in time.

If reporting requires financial reconciliation at period close, you may need snapshots/checkpoints or ledgers with explicit cutoffs.

## 16. Integers, Overflow, Data Types, and Units

Atomic increments/decrements are only sound when **data types and value domains** are controlled.

### 16.1. Prevent Integer Overflow

Java `long` has finite bounds. When computing quantities in Java:

~~~~java
long newValue = Math.addExact(current, delta);
~~~~

**Math.addExact** throws ArithmeticException when addition overflows `long`. For database-computed increments, the application must also check:
- Numeric types supported by the storage engine.
- Engine overflow/truncation/error behavior.
- Whether driver return types could be int, long, or decimal.
- Allowed quantity/limit ranges.
- Initialization rules when fields are missing or null.

Never assume every NoSQL store represents 64-bit integers identically to Java `long`.

### 16.2. Decimals and Money

Never use `double` for **minor-unit monetary amounts** requiring exact precision. Prefer:
- `long` in minor units with overflow handling.
- BigDecimal/Decimal128/decimal with explicit scale and rounding policy.
- An append-only ledger for debits/balances.

Distinguish **1000 VND**, **1000 cents**, and **1000 game credits**: the same integer 1000 carries different meaning.

### 16.3. Negative Increments Are Not Always Valid

An API allowing arbitrary deltas:

~~~~json
{
  "counter": "stock",
  "delta": -1000000000
}
~~~~

can blow past quotas if unvalidated. Expose **distinct business endpoints** (reserve, release, adjust) with rules and permissions instead of exposing raw atomicAdd(delta) to untrusted clients.

## 17. Releasing Reservations: Additions Can Also Duplicate

Deducting stock on reserve and adding back on cancel:

~~~~text
Reserve OP-101:
  available -= 2
  reserved += 2

Cancel OP-101:
  reserved -= 2
  available += 2
~~~~

If cancellation executes twice, available could increase by **+4** even though only 2 were reserved.

Therefore, protect both **reserve** and **release** with a state machine:

~~~~text
PENDING -> RESERVED -> CONFIRMED
                  \-> CANCELLED
~~~~

A valid transition:

~~~~text
IF reservation.status == RESERVED
THEN
  reservation.status = CANCELLED
  available += quantity
  reserved -= quantity
~~~~

Ideally, **the status condition and quantity adjustment sit inside one transaction/atomic boundary** or a reconcilable workflow. A retried Cancel command when status is already CANCELLED must **never increment available again**.

### 17.1. Reservation TTL Does Not Automatically Refund Inventory

If a reservation expires after 15 minutes, a Redis key holding the reservation disappearing on TTL **does not guarantee** inventory at the source was credited back exactly once.

You need an expiration workflow:
- Detect expired reservations.
- Conditionally transition RESERVED -> EXPIRED.
- Update slots/available under a transaction or guarded compensation.
- Record operation result and outbox.
- Retry safely if a scheduler or worker crashes.

TTL is a storage expiration mechanism, not a cross-key resource release transaction.

## 18. Atomic Counters vs. Optimistic Concurrency Control

When updates are pure addition/subtraction, atomic operators are simpler than client-side CAS. When business logic computes **across multiple fields**, version checks help.

Example computing a new value in Java:

~~~~java
record InventorySnapshot(long available, long version) {}

InventorySnapshot current = repository.read("BOOK-42");

if (current.available() < quantity) {
    return Result.insufficientStock();
}

boolean updated = repository.compareAndSet(
        "BOOK-42",
        current.version(),
        current.available() - quantity
);

if (!updated) {
    // Concurrent update detected: re-read and retry with limits.
}
~~~~

**Compare-and-set (CAS)** must be enforced atomically by the engine against the version condition. Checking version in the client and sending an unconditional SET brings back lost updates.

### 18.1. What Does CAS Do Under Contention?

~~~~text
available=10, version=7

Writer A reads v7, wants available=8.
Writer B reads v7, wants available=7.

A writes IF version=7 -> succeeds, version=8.
B writes IF version=7 -> fails.
B re-reads and computes against the new state.
~~~~

CAS prevents overwriting stale state **but does not stop B from retrying the same intent twice** if A's or B's response is lost. You still need an operationId when duplicate application is forbidden.

### 18.2. CAS Can Trigger Excessive Retries on Hot Keys

When 5,000 writers contend for one version, many CAS attempts fail and must re-read, increasing CPU/I/O and latency. Atomic increments can be more efficient for pure additions, while **conditional arithmetic** often fits simple bounds invariants better.

Choose among **atomic operators, conditional writes, version CAS, and transactions** based on the **invariant to protect**, not just concise syntax.

## 19. Hot Counters and Throughput Design

### 19.1. Single-Key Capacity Is Finite

Atomic increment on one key does not mean **infinite RPS**. A hot counter must serialize/coordinate mutations within a partition/leader or per the engine's model, meaning:
- p99 increases as writers contend.
- Throttling hits before average cluster CPU saturates.
- Retries amplify load and break accuracy without idempotency.
- Strong replicas/consistency can raise write latency.
- Data load skews unevenly when all requests hit one key.

### 19.2. Application-Side Batching Has Trade-offs

Batching 100 views into +100 reduces write operations, yet:

~~~~text
100 events -> aggregate delta=+100 -> one update
~~~~

If the process crashes before flushing the batch, counts are lost; if a batch is sent and times out, retrying could add +100 a second time.

Solutions usually require:
- Durable event logs or checkpoints/batchIds.
- Per-batch idempotency.
- Explicit acceptable delay/loss budgets.
- Reconciliation from raw events when needed.
- Avoiding oversized batches that spike tail latency.

Batched counters can fit analytics; never batch sales deductions in a way that compromises per-reservation correctness.

### 19.3. Client Throttling and Retry Storms

If storage starts timing out, 1,000 req/s with 2% timeouts where every client retries immediately adds roughly **20 req/s** above baseline if each timeout retries once. If retries also time out and keep retrying unboundedly, load escalates.

Crucially: with non-idempotent increments, **20 timeouts could represent 20 committed increments**, and retries produce **20 erroneous extra increments** in the worst case.

You need **bounded retries, backoff+jitter, rate limiting, idempotency, and deadlines**. Backoff alone only reduces load; it does not protect counter accuracy.

## 20. Atomicity Guarantees Do Not Cross Database Boundaries

A successful deduction may also require:
- Creating an order.
- Recording ledger entries.
- Emitting an event.
- Updating a search index.
- Sending an email.
- Calling a payment provider.

If these span separate services:

~~~~mermaid
flowchart LR
    API["Checkout API"] --> INV[("Inventory DB")]
    API --> ORD[("Orders DB")]
    API --> PAY["Payment provider"]
    INV --> OUT[("Outbox")]
    OUT --> IDX[("Search / read model")]
~~~~

An atomic decrement in Inventory DB does not automatically commit **order, payment, and search** together.

### 20.1. Transactional Outbox

Inside a database with sufficient transaction scope:

~~~~text
BEGIN
  Conditional reserve stock
  Create Order
  Record OperationResult
  Insert OutboxEvent
COMMIT
~~~~

A relay publishes outbox events post-commit. Consumers must be idempotent because events may be delivered multiple times. If entities live in **two independent databases**, an outbox in one does not automatically create a distributed transaction across the other.

### 20.2. Sagas and Compensation

Across multiple independent sources:

~~~~text
Reserve Inventory
  -> Authorize Payment
  -> Confirm Order
  -> Release Inventory if payment fails
~~~~

Steps require operation IDs, state machines, retries, and compensation. **Release** must be just as idempotent as **Reserve**; if processed twice, stock could be credited twice.

### 20.3. Counter Projections Are Not the Sole Ledger Source

Some systems derive available from detailed records:

~~~~text
initialStock
+ replenishments
- confirmedSales
- activeReservations
+ releasedReservations
~~~~

A materialized counter speeds up reads, yet on discrepancy you must **rebuild from uniquely identified event/ledger entries**. With only a mutable counter and no audit trail, diagnosing why a number drifted after retries or failovers is nearly impossible.

## 21. Measuring Correctness and Performance of Atomic Increments/Decrements

### 21.1. Metrics to Collect

| Category | Metric | Purpose |
| --- | --- | --- |
| **Correctness** | Expected vs actual count | Detect lost/duplicate updates |
| **Invariant** | Negative stock / over-limit count | Verify business guardrails |
| **Idempotency** | Replayed operations, same-key conflicts | Protect retries |
| **Concurrency** | Conditional failures, CAS conflicts | Assess contention |
| **Latency** | p50/p95/p99 write and read | Spot hot counters |
| **Throughput** | Offered/achieved increments/s | Determine capacity |
| **Error** | Timeouts, throttling, retry rate | Avoid equating unknown with failure |
| **Distribution** | Per-key/partition hotspot | Detect skewed load |
| **Consistency** | Replica lag, read-your-writes misses | Evaluate read paths |
| **Durability** | Failover/restart recovery | Verify configured ACK guarantees |
| **Workflow** | Pending reservation age, outbox lag | Spot stuck states |
| **Storage** | IO/CPU/network, write amplification | Measure cost of strong counters |

### 21.2. Counters Need an Independent Expected Result

If 10,000 **distinct** event IDs are accepted as successful, a properly designed counter should reconcile to **10,000 unique effects**, not to the count of HTTP requests sent.

Request counts can exceed event counts due to retries. Therefore, retain verification data:

~~~~text
eventId / operationId
expected delta
accepted/rejected final state
observed effects
~~~~

For quotas and inventory, inspect **the exact set of accepted operations**, not just the final counter: two distinct bugs can cancel out in the final total while bookings or ledgers remain corrupted.

### 21.3. Do Not Benchmark Increments Only on a Lightly Loaded Key

A benchmark should include:
- 1 writer, 10 writers, 100 writers, multiple instances/machines.
- One hot key, 100 keys, millions of keys.
- Contention on one counter vs. counters across distinct partitions.
- Increment-only; conditional decrement; mixed reserve/release.
- Varying payloads/quantities.
- Timeouts and retries.
- Lagging read replicas.
- Failover between commit and ACK.
- Realistic data with indexes, TTLs, and background load.

**Throughput rising as clients are added does not prove correctness** unless the test also verifies each operationId applied at most once and all invariants held.

## 22. Fault Injection Scenarios for Increments/Decrements

| Scenario | How to Test | Expected Behavior |
| --- | --- | --- |
| Lost update | Multiple writers read and SET from same snapshot | Demonstrates lost update in broken pattern |
| Atomic increment | N writers increment same key, no errors, once per op | Final value equals sum of deltas |
| Conditional decrement | available=1, two requests deduct 1 | Only one request commits |
| Same-key retry | Same op sent twice | At most one effect per ledger |
| ACK loss | Database commits, drop response | Client sees UNKNOWN; same-ID retry does not duplicate |
| In-flight commit | Client GET misses write before first finishes | Do not conclude rollback |
| Different-key contention | Two different ops claim same slot | Resource guard blocks duplicate |
| Release replay | Cancel reservation twice | Available restored only once |
| Overflow | Value near numeric type limit | No silent wraparound |
| Missing/null counter | Counter uninitialized or wrong type | Handle per schema, never guess |
| Replica lag | Read-after-write via lagging read model | Never base write decisions on stale reads |
| Hot partition | Thousands of writers on same key | Measure p99, throttling, backlog |
| Failover | Kill leader during/after write in test env | Durability matches configuration |
| Multi-item partial workflow | Deduct SKU-A then fail SKU-B | Explicit transaction or compensation |
| Expired reservation | Scheduler processes same reservation multiple times | No duplicate stock refund |
| Sharded sum | Multiple shards with non-snapshot reads | Acknowledge eventual total limits |

### 22.1. Assert Beyond HTTP Responses

A test must check:
- Counter value at the source with appropriate consistency.
- Set of operationIds and final statuses.
- No two reservations for the same slot.
- No negative stock.
- Payment capture/refund counts if applicable.
- Valid ledger/outbox records.
- Recovery after crash/restore.
- Each same-key retry returns the prior result without applying a new delta.
- UNKNOWN rate and resolution time.

A test asserting only **HTTP 200** never proves counter correctness under concurrent writers.

## 23. Java Concurrency Testing Example

Suppose a repository interface exposes a conditional operation:

~~~~java
public interface StockRepository {
    boolean reserveIfAvailable(String sku, long quantity);
    long getAvailable(String sku);
}
~~~~

A load test firing parallel requests:

~~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class StockConcurrencyExample {
    public static void runTest(StockRepository repo) throws Exception {
        // Fixture: BOOK-42 has available=1 before test.
        try (ExecutorService pool = Executors.newFixedThreadPool(20)) {
            List<Callable<Boolean>> tasks = new ArrayList<>();
            for (int i = 0; i < 20; i++) {
                tasks.add(() -> repo.reserveIfAvailable("BOOK-42", 1));
            }

            List<Future<Boolean>> futures = pool.invokeAll(tasks);
            int successful = 0;
            for (Future<Boolean> result : futures) {
                if (result.get()) {
                    successful++;
                }
            }

            if (successful != 1 || repo.getAvailable("BOOK-42") != 0) {
                throw new AssertionError(
                        "Expected exactly one reservation"
                );
            }
        }
    }
}
~~~~

This example uses modern Java ExecutorService try-with-resources syntax where supported (Java 21). The repository must be backed by a real atomic conditional update, not naive GET/SET.

**Limitations of this example:**
- Introduces no network faults.
- Does not verify operationId/idempotency.
- Does not verify write concern/replication.
- Does not simulate retries after ACK loss.
- Does not measure latency/p99.
- One clean run does not prove races are impossible.

Supplement with integration tests against real databases, start barriers, and fault injection to verify hard edge cases.

## 24. Runbook When Counters Drift or Stock Goes Negative

### Step 1 — Separate Logic Bugs, Retry Bugs, and Read Bugs

- Does the negative value actually exist at the source or only in cache/search?
- Is any hand-rolled GET-SET path competing with atomic operators?
- Is there an unguarded decrement missing a condition?
- Did a worker retry non-idempotent increments on timeout?
- Did a reservation release run twice?
- Did a batch import or manual adjustment write bad values?

### Step 2 — Identify Guarantee Boundaries

- Is the command's atomicity key, item, document, or transaction scoped?
- Are condition and update in **the same command**?
- Do distinct records share a transaction?
- How are write concern/consistency and durability configured?
- Is there replica/GSI/read-model lag?
- Is there an operation ledger to look up committed operation IDs?

### Step 3 — Reconcile from the Event Source

- Gather initial quantity and valid operations.
- Deduplicate by operationId.
- Sum all **accepted** deltas.
- Compare with the current materialized counter.
- Separate discrepancies from duplicates, missing effects, or compensations.
- Never overwrite a counter with an arbitrary number while concurrent writers are active.

### Step 4 — Apply Guarded Fixes and Control Load

- If invariants are actively breaking, throttle or pause sensitive flows per incident procedure.
- Block unguarded write paths.
- Preserve operationId across retries and add ledger/transaction guards.
- Fix workers executing duplicate releases.
- Rebuild counters or emit audited correction events.
- Use version/conditional writes when applying corrections so concurrent updates are not overwritten.

### Step 5 — Verify Stability

- Counter matches ledger after reconciliation.
- Zero negative/over-limit occurrences under concurrent load.
- Zero duplicate effects on retries and lost ACKs.
- p99, conditional conflict rate, and throttling within bounds.
- Replicas/read models updated per freshness contract.
- Regression tests added for the exact failure mode.

## 25. Common Pitfalls

1. **"Java variables are atomic so NoSQL updates are atomic."** `AtomicInteger` inside one JVM does not protect multiple instances.
2. **"Using `$inc`/INCR prevents overselling."** No; you need conditions or proper quota allocation.
3. **"Reading stock > 0 then calling DECRBY is enough."** Two requests can both pass the read step.
4. **"Atomic increments are also idempotent."** Retrying +1 can become +2.
5. **"Timeout means the decrement didn't run."** The ACK may have been lost after commit.
6. **"A strongly consistent GET didn't see it, so the old request definitely cannot commit."** It may still be in-flight.
7. **"MongoDB `$inc` on one document updates all other documents atomically."** No, not outside an appropriate transaction.
8. **"DynamoDB GSIs reflect UpdateItem immediately on success."** GSIs typically update asynchronously.
9. **"Redis EVAL rolls back if the script errors partway."** There is no relational rollback for writes already executed.
10. **"Redis INCR is a durable financial ledger by default."** Durability/replication depend on configuration.
11. **"Cassandra counters natively support `stock >= qty` CAS."** Counters differ from LWT on regular columns.
12. **"Cassandra counter updates can retry indefinitely without double counting."** They are not idempotent.
13. **"Every HBase row increment acts as a multi-row transaction."** Row boundaries apply.
14. **"Using multiple shards automatically preserves a hard global quota."** You need rights allocation or transactions.
15. **"CRDTs converge so they cannot go negative."** PN-counters have no built-in lower bound.
16. **"Knowing the final counter matches proves there were no bugs."** Duplicates and missing effects can cancel out.
17. **"Reservation TTLs automatically refund inventory."** A guarded release workflow is required.
18. **"Guard reserve only; release doesn't need idempotency."** Duplicate releases inflate stock erroneously.
19. **"Large integers never overflow in the database."** Verify engine types, bounds, and overflow behavior.
20. **"One HTTP 200 proves durability across failover."** Depends on write concern/replication.
21. **"Cache showing the new number proves the source committed."** Cache is not the authoritative source.
22. **"Adding `synchronized` to the service solves multi-node concurrency."** It does not protect other processes.
23. **"Adding app instances eliminates counter hotspots."** It can worsen contention on the same partition.
24. **"Atomic increment/decrement means all related business steps are atomic."** External payment/order/search sit outside that primitive.
25. **"Retrying with an idempotency key without durable result storage is enough."** Crashes can lose state and allow duplicates.

## 26. Case Study: Ordering, Inventory, and Reporting

An e-commerce platform uses Java 21 and NoSQL:

- SKU BOOK-42 has **available = 5**.
- Two concurrent requests each want to buy **3 units**.
- The API uses MongoDB for Inventory, DynamoDB for Order read models, and Redis to cache stock counts.
- The API has a 3-second timeout; clients may auto-retry on slow networks.
- Every booking/order has a stable **operationId**.
- Search indexes and read models can lag by a few seconds.
- A worker handles order cancellations and inventory returns.
- Product views are recorded separately via a very high-traffic counter.

### Part A — Demonstrating Lost Update

Write a timeline where two writers both read available=5 and write available=2 using SET. State the erroneous result and why **each individual SET command can be atomic** while the overall workflow still causes a lost update.

### Part B — Conditional Decrement

Write a MongoDB update command that **decrements only if available >= quantity**, while incrementing reserved and version. With two qty=3 requests, determine how many requests may succeed and what the final available count is when no other errors occur.

**Hint:** Only one request commits; available goes from 5 down to **2**. The other request must not deduct because stock=2 < 3.

### Part C — Timeouts and Idempotency

Suppose OP-101 already deducted 3, but the ACK was lost. The client retries with the same OP-101. Design:
- OperationResult ledger.
- Unique constraint/conditional guard on OP-101.
- How to store the ledger atomically with the reservation.
- How to return the same reservationId.
- Behavior if the same key arrives with a different payload.

Explain why a repeated **`$inc -3`** is still an atomic operation yet wrong for business logic.

### Part D — Reading from Redis/GSI

MongoDB committed available=2, yet the Redis cache still holds 5 and the DynamoDB read model still says "in stock." May the checkout API rely on 5 to allocate stock? Where must the condition live, and how can you display stale UI data without corrupting decisions?

### Part E — Cancellation and Inventory Restoration

A RESERVED order with quantity=3 is cancelled, and the worker receives CancelOrder twice. Design a state transition and atomic/transactional guard so available increases by **3 exactly once**, not 6.

### Part F — Hot Views Counter

An article receives 50,000 views/sec. Compare:
1. A single atomic counter.
2. 64 sharded counters.
3. Event log + batch aggregation.

Evaluate throughput, read freshness, loss/duplication risks on retry, and read cost. Why can this sharded model fit **page views** yet fail for **strict inventory**?

### Part G — Fault Injection

Design tests for:
- 100 writers conditionally decrementing 10 items.
- Lost ACK after commit.
- Leader election/failover.
- Retrying the same opId multiple times.
- Duplicate order cancellations.
- Incrementing near the `long` limit.
- Stale cache/GSI reads.
- One hot key taking 10,000 writes/s.

Each test must state **invariants, final state assertions, metrics, and pass/fail criteria**.

### Part H — Credit Ledger

A wallet has balanceMinor=100000 and two concurrent requests debit 70000. Can you use a plain atomic decrement? Propose **conditional debit, operation ledger, transaction record, write concern, and reconciliation**. If the first debit committed but the ACK was lost, what must happen before trying a new debit?

### Solution Guidelines

Do not merely swap GET-SET for increment/decrement. Use atomic primitives strictly within their **scope**: inventory requires **condition `available >= qty`**; retries require **operationId and ledger**; multiple items require **supported transactions or state machines/compensation**. Data in Redis/GSI/search aids UI rendering, never final allocation decisions. For high-volume views, counter sharding/batching reduces hotspots when staleness is acceptable or events are deduplicated separately. Every design must prove **no lost updates, no negatives, no duplicate processing of the same intent, and safe recovery after disconnects**.

**Conclusion:** Atomic increments and decrements are powerful tools for protecting numeric mutations at **a specific data boundary**, eliminating read–modify–write lost updates. However, operation atomicity **does not automatically guarantee** non-negativity, retry idempotency, failover durability, replica freshness, or atomicity across multiple documents and services. Correct concurrent updates in NoSQL require combining **atomic operators, conditional guards, operation ledgers, scoped transactions or sagas, hotspot monitoring, and network fault testing** — always clarifying which guarantee applies **to which operation, on which data, and at what moment**.
