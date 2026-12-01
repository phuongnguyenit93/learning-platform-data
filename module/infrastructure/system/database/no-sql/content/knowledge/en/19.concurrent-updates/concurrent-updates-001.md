# Two-Actor Concurrent Read-Modify-Write Model

## 1. Introduction: Two Actors Reading the Same Value

Suppose an e-commerce system stores inventory in a NoSQL database:

```json
{
  "sku": "P100",
  "available": 10,
  "version": 7
}
```

At the same time:

- **Actor A** processes an order for 3 items.
- **Actor B** processes an order for 4 items.

Both read `available = 10`, compute the remaining quantity after reservation, and then send an update command:

```text
Time         Actor A                   Actor B
---------    -----------------------   -----------------------
T1           READ -> 10
T2                                     READ -> 10
T3           Compute 10 - 3 = 7
T4                                     Compute 10 - 4 = 6
T5           WRITE available = 7
T6                                     WRITE available = 6

Final value at source: 6
```

If both orders were actually accepted, the correct quantity must be:

\[
10 - 3 - 4 = 3
\]

The result `available = 6` does not reflect A's effect. This is a **lost update**, a critical concurrency bug in NoSQL.

Both WRITE commands may receive `success`, because the database fulfilled the exact request to **assign a specific value**. The bug lies in the application computing a new value from potentially stale data without requiring the database to verify that assumption upon writing.

This lesson focuses on how to model the **two actors concurrently reading and modifying data** scenario, distinguish valid from invalid execution schedules, choose concurrency control mechanisms for NoSQL, and design conflict, timeout, and retry handling.

## 2. What Is an "Actor"?

In a distributed system, an actor is not necessarily a human. It can be:

- Two HTTP requests running on two Java threads.
- Two instances of the same microservice behind a load balancer.
- A user request and a background job.
- Two consumers processing events on two partitions/workers.
- A migration job running a backfill and an application performing updates.
- Two regions both accepting writes.
- An original request and a retry executed by a client or broker.

The common trait: actors can **read and write independently**, with no natural coordination order guaranteeing that each completes the entire read–modify–write sequence one after another.

### 2.1. Action Model

Notation:

- `R_A(x)`: actor A reads value x.
- `R_B(x)`: actor B reads value x.
- `W_A(y)`: A writes value y.
- `W_B(z)`: B writes value z.
- `ACK_A`, `ACK_B`: the database acknowledges the write according to the operation's contract.

An **execution schedule** (*schedule*) is the interleaved order of actions:

```text
S1: R_A(10) -> W_A(7) -> R_B(7) -> W_B(3)

S2: R_B(10) -> W_B(6) -> R_A(6) -> W_A(3)

S3: R_A(10) -> R_B(10) -> W_A(7) -> W_B(6)
```

S1 and S2 are equivalent to two valid serial executions, both producing 3. S3 produces 6 and has lost one change.

### 2.2. Two-Actor Sequence Diagram

```mermaid
sequenceDiagram
    participant A as Actor A
    participant DB as NoSQL Database
    participant B as Actor B
    A->>DB: Read stock
    DB-->>A: available=10, version=7
    B->>DB: Read stock
    DB-->>B: available=10, version=7
    Note over A: Compute 7
    Note over B: Compute 6
    A->>DB: Set available=7
    DB-->>A: Success
    B->>DB: Set available=6
    DB-->>B: Success
    Note over A,B: Final result=6; A's update is lost
```

**Atomicity of a single WRITE command** does not mean **atomicity of the READ → CALCULATE → WRITE sequence**. This distinction must be kept in mind throughout the lesson.

## 3. Before Choosing a Solution: Identify Invariants

An **invariant** (business invariant) is a condition the system must preserve after every validly committed set of changes.

Examples:

| Domain | Invariant | Consequence if Violated |
| --- | --- | --- |
| Inventory | `available >= 0` | Overselling stock |
| Accounts | Each username has only one owner within a tenant scope | Duplicate identity |
| Orders | Status only transitions according to the allowed state machine | Accidentally cancelling a processed order |
| On-call schedule | Always at least one staff member on call | No one on duty |
| Balance | Total changes must stay consistent with committed transactions | Incorrect balance |
| Configuration | Do not lose valid modifications made by others | Overwritten configuration |

Do not set a vague goal like **"both requests must succeed"**. If there are 5 items and A/B each want to reserve 4, only one request may succeed. Rejecting one request can actually be the **correct behavior**.

### 3.1. Verify Both Write Results and Business Outcomes

With `available = 5`, two reserve(4) commands:

| Response A | Response B | Final Quantity | Assessment |
| --- | --- | --- | --- |
| Success | Rejected out of stock | 1 | Potentially correct |
| Rejected out of stock | Success | 1 | Potentially correct |
| Success | Success | 1 | **Wrong:** two reservations but subtracted only once |
| Success | Success | -3 | **Wrong:** negative inventory |
| Rejected | Rejected | 5 | Needs reason check; possible availability/policy bug |

A test that only checks `available == 1` can **miss the case where both orders were reported as successful**. You must verify responses, operation IDs, reservation records, and source state.

## 4. Lost Updates Happen Even When Modifying Different Fields

Consider a user profile:

```json
{
  "userId": "U01",
  "displayName": "An",
  "phone": "0900000000",
  "version": 4
}
```

A wants to change `displayName`; B wants to change `phone`. Both actors read document version 4:

```text
A reads version4: displayName=An, phone=0900000000
B reads version4: displayName=An, phone=0900000000

A builds new doc: displayName=Anh, phone=0900000000
B builds new doc: displayName=An,  phone=0911111111

A replaces entire document
B replaces entire document
```

Result: phone is updated, but displayName may revert to "An". A did not intend to modify phone, and B did not intend to modify displayName; however, **replacing the entire document** carried over stale fields.

### 4.1. Patch Only the Target Field

In MongoDB, if the fields are truly independent:

```javascript
db.users.updateOne(
  { userId: "U01" },
  { $set: { displayName: "Anh" } }
);
```

And:

```javascript
db.users.updateOne(
  { userId: "U01" },
  { $set: { phone: "0911111111" } }
);
```

Field-level updates help avoid the lost update pattern caused by replacing the whole stale object. However:

- Two actors modifying **the same field** still require an arbitration policy.
- Fields coupled by an invariant still need to be checked together.
- If a full-object edit form must reject changes when someone else just edited it, use **version/CAS** instead of blind merging.

### 4.2. Not Every Concurrency Difference Is a Bug

Two independent counter increments can be applied in any order. Two requests to "rename to A" and "rename to B" require a decision about user intent.

Common policies:

- **Reject on conflict:** the later request is rejected.
- **Last-write-wins:** pick the winning record according to a defined rule.
- **Field-level merge:** combine changes on independent fields.
- **Domain merge:** decide based on business rules.
- **Collaborative algorithm:** use algorithms like OT/CRDT for suitable collaborative editing problems.

There is no single universally correct policy for all data types.

## 5. Atomic Updates Instead of Computing from Stale Reads

### 5.1. Increment/Decrement Directly at the Source

Instead of:

```text
READ counter=10
CALCULATE counter+1=11
SET counter=11
```

use an **atomic increment** if the database supports it:

```text
INCREMENT counter BY 1
```

When two actors increment concurrently, the engine applies the transformation on the current state. If both operations are actually applied **exactly once**, the result increases by 2.

Mathematically:

\[
(x+a)+b=(x+b)+a
\]

Addition is commutative, but **not idempotent**. If an increment-by-1 event is processed twice, the result increases by 2, not 1.

### 5.2. Business Constraints Must Be Inside the Same Atomic Operation

Decrementing inventory with an unconditional atomic decrement does not protect:

\[
available \geq 0
\]

With `available = 2`, if A and B both want to take 2, two atomic decrements can still drive the result to -2.

Equivalent logic is required:

```text
IF currentAvailable >= requestedQuantity
THEN currentAvailable = currentAvailable - requestedQuantity
ELSE reject
```

**Both the condition and the transformation must be executed atomically at the authoritative source**, rather than checking the condition in Java and then sending an unconditional update.

## 6. Compare-and-Set (CAS) and Optimistic Concurrency Control

**CAS** means **write only if the current state still matches the expectation**.

An Order:

```json
{
  "orderId": "O1001",
  "status": "PENDING",
  "version": 7
}
```

A wants CONFIRMED, B wants CANCELLED. Both actors read version 7:

```text
A: UPDATE status=CONFIRMED, version=8
   WHERE orderId=O1001 AND version=7
   -> SUCCESS

B: UPDATE status=CANCELLED, version=8
   WHERE orderId=O1001 AND version=7
   -> CONFLICT / no match
```

After A's update, the current version is 8. B's condition version=7 is no longer true, so B cannot overwrite.

### 6.1. Why Reading the Version in Application Code Is Not Enough

The following code **does not have real CAS**:

```java
long currentVersion = repository.readVersion(orderId);
if (currentVersion == expectedVersion) {
    repository.updateWithoutCondition(orderId, nextStatus);
}
```

Another request can write **between** the two Java calls. True CAS requires the check and update to occur **within a single conditional/atomic engine operation**, or through a transaction with an equivalent isolation guarantee.

### 6.2. Steps of Optimistic Locking

1. Read the document/item and its version.
2. Compute the business change based on the read state.
3. Send the update with `expectedVersion`.
4. If successful, the version is incremented or the token is rotated.
5. If failed, re-read to evaluate the business state and decide whether to retry, merge, or return a conflict.

OCC is useful when conflicts are infrequent and you do not want to hold a lock while a user thinks or fills out a form.

### 6.3. Versions Should Come from an Authoritative Source

A version can be a monotonically increasing integer or an opaque token. Do not use **client-reported timestamps** to determine who updated first, because clock skew and network delay can invert the observed order.

### 6.4. The ABA Problem

```text
Before: status=READY, version=7
A reads READY/version7
B: READY/version7 -> PROCESSING/version8 -> READY/version9
A sees READY again, assuming the record never changed
```

Comparing **status** alone does not detect the sequence of changes. Version 9 lets A know the record changed even though status eventually returned to READY. This is the **ABA** problem.

## 7. MongoDB: Atomic Updates on a Single Document

MongoDB provides atomicity for updates on **a single document** according to engine semantics. Filter conditions can be evaluated together with the update.

### 7.1. Atomic Decrement with $inc

```javascript
db.inventory.updateOne(
  { sku: "P100" },
  { $inc: { available: -3 } }
);
```

If A decrements by 3 and B decrements by 4, the `$inc` operations are applied against the current value; there is no lost update from both computing 7/6 and calling SET.

However, to guard against negative values, a condition must be added.

### 7.2. Conditional Decrement in MongoDB

```javascript
const quantity = 3;

const result = db.inventory.updateOne(
  {
    sku: "P100",
    available: { $gte: quantity }
  },
  {
    $inc: {
      available: -quantity,
      version: 1
    }
  }
);

if (result.matchedCount === 0) {
  // SKU does not exist or insufficient stock remaining.
}
```

MongoDB evaluates the filter and update on the same document. If A has already reduced stock, B must be evaluated against the condition when B's operation runs.

**Do not infer from `matchedCount === 0` that stock is definitely exhausted**: the SKU may not exist or another condition may not be satisfied.

### 7.3. Java MongoDB Driver: CAS by Version and Status

Example using the MongoDB synchronous Java driver, with version stored as a long integer:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public Document confirmOrder(
        MongoCollection<Document> orders,
        String tenantId,
        String orderId,
        long expectedVersion) {

    return orders.findOneAndUpdate(
        and(
            eq("tenantId", tenantId),
            eq("orderId", orderId),
            eq("version", expectedVersion),
            eq("status", "PENDING")
        ),
        combine(
            set("status", "CONFIRMED"),
            inc("version", 1L)
        ),
        new FindOneAndUpdateOptions()
            .returnDocument(ReturnDocument.AFTER)
    );
}
```

If it returns `null`, no document matched the **entire filter**. The application must distinguish between not found, wrong tenant, invalid transition, and version conflict per the API contract. `tenantId` must come from the authenticated context, never trusted from the client request body.

This example only illustrates a state transition on **a single document**; it does not by itself prove that payment is complete or that a multi-document transaction has committed.

### 7.4. Operations Involving Multiple Documents

If reserving inventory and creating an Order occur in two different documents, the atomicity of each individual update does not automatically ensure both changes happen together. You need a transaction or a reservation/workflow model with appropriate guarantees. You must verify isolation and write-skew possibilities rather than just seeing the feature name "transaction".

## 8. DynamoDB: ConditionExpression

DynamoDB supports conditional writes on an item. A request can specify:

```text
SET status = CONFIRMED, version = version + 1
IF version = 7 AND status = PENDING
```

If A succeeds in bumping version to 8, B's request expecting 7 will not be applied.

### 8.1. Java AWS SDK v2

```java
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException;

public boolean confirmOrder(
        DynamoDbClient client,
        String orderKey,
        long expectedVersion) {

    UpdateItemRequest request = UpdateItemRequest.builder()
        .tableName("Orders")
        .key(Map.of(
            "PK", AttributeValue.builder().s(orderKey).build()
        ))
        .updateExpression(
            "SET #status = :confirmed, #version = #version + :one"
        )
        .conditionExpression(
            "#version = :expected AND #status = :pending"
        )
        .expressionAttributeNames(Map.of(
            "#status", "status",
            "#version", "version"
        ))
        .expressionAttributeValues(Map.of(
            ":confirmed", AttributeValue.builder().s("CONFIRMED").build(),
            ":pending", AttributeValue.builder().s("PENDING").build(),
            ":expected", AttributeValue.builder()
                .n(Long.toString(expectedVersion)).build(),
            ":one", AttributeValue.builder().n("1").build()
        ))
        .build();

    try {
        client.updateItem(request);
        return true;
    } catch (ConditionalCheckFailedException conflict) {
        return false;
    }
}
```

This example assumes the table only has partition key **PK**. If the table also has a sort key, the full primary key must be provided. Throttling, timeout, and network errors **must not be confused with** ConditionalCheckFailedException.

### 8.2. Conditional Stock Reservation

```text
Item: PK=STOCK#P100
available=5

Update expression:
  SET available = available - :quantity

Condition expression:
  available >= :quantity
```

The condition is checked at the item's write source. Two requests both reserving 4 out of stock 5 cannot both be confirmed as having succeeded against the same state.

### 8.3. GSIs Do Not Replace Atomic Checks

DynamoDB Global Secondary Indexes update **eventually consistently**. Two actors querying a GSI to check whether a username does not yet exist can both see an empty result.

For uniqueness, you need a key reservation with `PutItem + attribute_not_exists` or an appropriate transaction. Do not use **a GSI not finding a record** as proof that you have the right to allocate a unique key.

### 8.4. Multi-Item Transactions

DynamoDB supports transactions within API limits, which can fail due to condition/conflict. You must design retry/idempotency and separately review multi-region/global table semantics; a conditional write in one region does not automatically become a global serializable lock.

## 9. Cassandra: Normal Writes Are Blind Writes, CAS Requires LWT

In Cassandra, a normal UPDATE does not automatically protect an application's read–compute–write sequence:

```text
A SELECT available=10
B SELECT available=10
A UPDATE available=7
B UPDATE available=6
```

The final value under write resolution may not reflect both intents.

### 9.1. Lightweight Transactions (LWT)

CQL example:

```sql
UPDATE stock_by_sku
SET available = 7,
    version = 8
WHERE sku = 'P100'
IF version = 7;
```

The LWT result contains the **[applied]** column indicating whether the condition succeeded.

- The winning actor can advance the version.
- The losing actor must re-read and recompute, or return a conflict.
- LWT has consensus/coordination overhead different from normal writes.
- You must check partition scope, serial consistency, and Cassandra version semantics.
- A single-partition LWT is not automatically a global transaction across partitions/services.

### 9.2. Counters Do Not Protect Every Invariant

Cassandra has a counter mechanism for some workloads, but "decrementing a counter" does not simultaneously guarantee: sufficient stock, creating a reservation, preventing duplicate requests, writing the Order, and rolling back when payment fails. The entire flow must be designed around invariants, not just replacing a `long` field with a counter.

## 10. Redis: Single-Command Atomicity Does Not Save a GET–SET Sequence

Redis supports commands like:

```redis
DECRBY stock:P100 3
```

However, code like:

```text
GET stock:P100
Compute new available in Java
SET stock:P100 newValue
```

still suffers from lost updates if A/B both GET before SET.

### 10.1. MULTI/EXEC Does Not Protect an External GET

If both clients read 10 first and then queue a SET command inside MULTI/EXEC, the two commands can still overwrite each other. MULTI/EXEC does not automatically know that the SET value was calculated from a stale GET.

### 10.2. WATCH + MULTI/EXEC

```text
WATCH stock:P100
current = GET stock:P100

if current >= qty:
    MULTI
    SET stock:P100 (current - qty)
    EXEC
else:
    UNWATCH
    reject
```

If the WATCHed key changes before EXEC, Redis may refuse to execute the transaction. The client must recompute against the new state or return a conflict.

You must use the **same connection** with a proper lifecycle, handle timeouts/disconnects, and keep Redis Cluster multi-key restrictions in mind.

### 10.3. Server-Side Conditional Check and Update via Lua Script

```lua
local qty = tonumber(ARGV[1])
if qty == nil or qty <= 0 then
    return redis.error_reply("invalid quantity")
end

local current = tonumber(redis.call("GET", KEYS[1]) or "0")
if current < qty then
    return 0
end

redis.call("DECRBY", KEYS[1], qty)
return 1
```

With `KEYS[1] = stock:P100`, the script checks and updates as a single atomic operation on the Redis server.

However:

- Scripts should be short to avoid blocking the Redis event loop for long.
- Multi-key scripts have hash-slot constraints in Redis Cluster.
- Atomicity does not mean data survives power loss; durability depends on persistence/replication.
- If the same request is retried after a timeout, the script can still execute a second time without idempotency.
- If Redis is only a cache, it does not inherently protect authoritative inventory in another database.

## 11. Write Skew: Two Actors Writing Two Different Records

A subtler bug than lost update:

```text
Invariant: always at least one doctor on call.

Doctor A: onCall=true
Doctor B: onCall=true
```

Both request time off concurrently:

```text
Transaction A                        Transaction B
-----------------------------        -----------------------------
Read A,B: see 2 doctors on call      Read A,B: see 2 doctors on call
Decide A can go off call             Decide B can go off call
Write A.onCall=false
                                     Write B.onCall=false
Commit                               Commit

Final state: 0 doctors on call
```

Each transaction writes to **a different document**, so mechanisms that only detect write–write conflicts on the same document may not block it. This is **write skew** on a multi-record invariant.

### 11.1. Snapshot Isolation Is Not Inherently Serializable

A transaction using snapshot isolation prevents many kinds of inconsistent states, but it does not automatically eliminate all write skew. You must check the database's **actual isolation/serializability level**, rather than assuming having transactions guarantees safety.

### 11.2. How to Protect Cross-Record Invariants

Options include:

- Moving the on-call count into a shared aggregate and updating it conditionally.
- Using transactions with an appropriate isolation level and conflict detection mechanism.
- Creating a coordination record that both transactions must update, creating a detectable conflict.
- Serializing commands for the same schedule through a reliable single owner/queue.

A shared aggregate can become a hot key; balance correctness against throughput, but never trade away invariants for speed.

## 12. Check-Then-Act: Two Actors Both See Non-Existence

Username example:

```text
A QUERY username=an -> not found
B QUERY username=an -> not found
A INSERT user(username=an)
B INSERT user(username=an)
```

Even a strongly consistent read does not guarantee exclusive write rights because the state can change **after the read and before the insert**.

### 12.1. Use Atomic Uniqueness at the Source

- **MongoDB:** unique index with the right tenant scope and collation.
- **DynamoDB:** conditional PutItem on a reservation item or transaction.
- **Cassandra:** `INSERT ... IF NOT EXISTS` with LWT.
- **Redis:** `SET ... NX` when Redis is the appropriate arbiter, with required TTL/durability policies.

Do not merely check if a name exists via a GSI or eventual read model and treat that as a distributed lock.

### 12.2. Uniqueness Must Have Clear Semantics

Is a username globally unique or per-tenant? Are emails case-sensitive? Are missing/null values constrained? These rules must align across input normalization, storage keys, unique constraints, and every writer.

## 13. Atomicity, Isolation, Consistency, and Durability Are Not the Same

| Property | Question |
| --- | --- |
| **Atomicity** | Does a set of changes commit all-or-nothing within its guarantee boundary? |
| **Isolation** | How can two concurrent transactions observe/interleave with each other? |
| **Business consistency** | Does the post-commit state preserve business invariants? |
| **Durability** | Which failure modes does a committed write survive? |

A write can be **durable yet business-invalid** if it overwrites state from a stale snapshot. Replication write concern does not create CAS. Single-document atomicity does not automatically create multi-document transactions.

### 13.1. Linearizability and Serializability

**Linearizability:** operations can be viewed as occurring at a single logical point between invocation and completion, while respecting the real-time order of non-overlapping operations.

**Serializability:** the outcome of concurrent transactions is equivalent to some valid serial order. It does not inherently imply full real-time ordering like strict serializability.

A database having an atomic update on a single key does not mean all multi-key transactions are serializable.

### 13.2. Stale Reads Can Still Be Caught on the Write Path

A reads version 10 from a lagging replica while the primary already has version 11:

- A **blind SET**: risks overwriting.
- A **CAS expectedVersion=10** at the source: condition fails.

Thus, a stale read does not necessarily cause a lost update if the update is properly guarded. However, permissions, UX, and deadlines may require stronger read consistency depending on the use case.

## 14. Pessimistic Locks and Fencing Tokens

**Pessimistic locking** acquires exclusive access before modifying:

```text
A acquire lock for P100
A read -> validate -> update -> commit
A release lock
B acquire lock -> proceed
```

Locks reduce concurrent computation from stale snapshots, at a cost: waiting, deadlock/starvation, timeouts, reduced throughput, and crash recovery handling. `synchronized` inside one JVM does not protect other JVMs.

### 14.1. A TTL Lock Can Expire While the Actor Is Still Running

```text
A acquires lock token 41, then experiences a long pause
Lock expires
B acquires lock token 42 and updates
A wakes up and still tries to write
```

If the source performs no further checks, A can write stale data. A monotonically increasing **fencing token** lets the source reject an actor holding an old token, **provided the protected source itself enforces this condition**.

Merely logging the token or comparing it inside a client does nothing against races. Locks do not replace conditional writes or transactions at the source.

## 15. Conflict Is an Intentional Business Outcome

When CAS fails, there are several options:

1. **Return 409/412** and let the client reload.
2. **Re-read, recompute, retry** if the transformation is safe and business rules still hold.
3. **Merge independent fields** according to defined rules.
4. **Enqueue the command** to a single owner per aggregate.
5. **Require human arbitration** when concurrently editing critical data.

Do not blindly retry a value computed from a stale snapshot:

```text
Wrong:
  Read available=10
  Calculate next=7
  CAS failed
  Retry SET available=7 without checking current state
```

### 15.1. Retries Must Be Bounded

When a hot key receives hundreds of requests, OCC can create a loop:

```text
read -> conflict -> read -> conflict -> ...
```

You need a maximum retry count, a deadline, backoff/jitter where appropriate, separation between business conflicts and network/throttle errors, and conflict-rate monitoring. Increasing retries indefinitely cannot fix an overly contended model.

## 16. Idempotency: The Same Intent Sent Again

A request to reserve 3 items committed, but the client timed out before receiving the ACK. The client retries.

```text
Request R100 -> reserve 3 -> commit
ACK lost
Request R100 resent
```

Without recognizing the request was already processed, the system could deduct **6** from inventory for a single order.

### 16.1. Idempotency Key

```http
POST /reservations
Idempotency-Key: RES-T01-R100
Content-Type: application/json

{"sku":"P100","quantity":3}
```

An idempotency key must be bound to the **tenant, operation type, and request payload** as appropriate. Upon receiving a retry, the server looks up the prior result or processing state instead of executing the side effect a second time.

### 16.2. Cannot Write the PROCESSED Flag Separately and Carelessly

Two broken orderings:

```text
Write idempotency=PROCESSED
Crash before decrementing stock
```

Or:

```text
Decrement stock
Crash before saving idempotency=PROCESSED
```

The first case can skip the business action; the second can execute it repeatedly. You need a transaction/conditional aggregate or a stateful workflow with reconciliation to bind **operation identity** to **business state change**.

**Idempotency does not replace CAS:** it prevents a single request from repeating; CAS handles two distinct requests contending for the same state.

## 17. Timeout Does Not Prove Failure

```text
T1: client sends conditional update
T2: database commits
T3: response is lost on the network
T4: client sees timeout
```

A timeout only tells the client that **the outcome could not be confirmed**. The write may have committed.

How to handle it:

- Use a lookupable request ID.
- Use an idempotent transaction/conditional operation where appropriate.
- Read authoritative state to reconcile.
- Distinguish **known conflict** errors from **commit outcome unknown** situations.
- Return a pending/verifying status if it cannot be concluded immediately.

Do not retry a non-idempotent money/stock deduction just because the client saw a timeout.

## 18. Multi-Record Transactions and Cross-Service Sagas

An order involves:

1. Decrementing inventory.
2. Creating an Order.
3. Creating a Reservation.
4. Emitting an OrderReserved event.

An atomic update on Stock does not cover all of these. If the records reside in a single database supporting suitable transactions:

```text
BEGIN transaction
  check stock >= requested
  decrement stock
  create order/reservation
  append outbox event
COMMIT
```

You must verify isolation, size/time limits, transaction aborts, shard scope, write concern, and post-timeout recovery.

### 18.1. Co-locating Invariants in One Aggregate

If business rules only involve fields of one entity, you can store:

```json
{
  "sku": "P100",
  "available": 10,
  "reserved": 0,
  "version": 7
}
```

One conditional update can simultaneously decrement available and increment reserved. This reduces complexity compared to multi-document transactions, though a very hot SKU can become a contention point.

### 18.2. A Saga Is Not Global ACID

If Checkout, Inventory, Payment, and Shipping are independent services:

```text
Reserve inventory (idempotent)
    -> Authorize payment
    -> Create shipment request
```

If payment fails, the system can run **ReleaseReservation**. However, a saga must manage pending states, timeouts, retries, late events, and compensations; it does not guarantee all services share the exact same state millisecond by millisecond.

Each local step still needs appropriate atomicity/CAS so two actors do not reserve the same unit of stock.

## 19. State Machines: Two Actors Requesting Different Transitions

Allowed Order transitions:

```text
PENDING -> CONFIRMED
PENDING -> CANCELLED
CONFIRMED -> FULFILLED
```

A is the payment worker, B is the cancel API. Both read PENDING/version4:

```mermaid
sequenceDiagram
    participant A as Payment Worker
    participant DB as Order DB
    participant B as Cancel API
    A->>DB: Read PENDING/v4
    B->>DB: Read PENDING/v4
    A->>DB: CAS PENDING/v4 to CONFIRMED/v5
    DB-->>A: Success
    B->>DB: CAS PENDING/v4 to CANCELLED/v5
    DB-->>B: Conflict
    B->>DB: Read again
    DB-->>B: CONFIRMED/v5
    Note over B: Check post-payment cancellation rules
```

B must not blindly retry CANCELLED after learning the order is already CONFIRMED if the domain forbids that transition. **Conflicts must go through re-evaluating the new business state.**

### 19.1. Enforce Both Version and Status Conditions

A command should check:

```text
WHERE orderId = O1001
  AND version = 4
  AND status = PENDING
```

Version detects other updates; the status condition protects the requested transition. Business conditions in external services still require appropriate evidence and workflow.

### 19.2. Out-of-Order Events and Projections

If a consumer receives OrderCancelled version6 before OrderConfirmed version5, it must not overwrite state with version5 just because that message arrived later. Revisions/tombstones with conditional writes can be used.

However, if events are **deltas where every step must be applied**, you cannot automatically drop every lower-version event; you need gap detection, replay, or source snapshot reconstruction semantics.

## 20. Two Writers Across Multiple Regions

When A/B write in two regions without instant coordination, they can both accept changes during a network partition.

### 20.1. Last-Write-Wins (LWW)

Some systems pick a winning version using timestamps or metadata. This policy can suit low-importance UI preferences, but easily **loses valid intent**. Do not use LWW as the default strategy for money, inventory, access permissions, or booking states.

### 20.2. Vector Clocks and Conflict Siblings

Some models use version vectors to detect causally concurrent changes. When sibling versions arise, the application or engine must define how to merge them, rather than pretending all events have a linear order solely from client timestamps.

### 20.3. CRDTs and Invariants

CRDTs can converge for counters, sets, or suitably designed data structures. However, **eventual convergence does not automatically guarantee available >= 0 or unique usernames**. Quota reservations or a stronger arbiter may be needed.

## 21. HTTP APIs: ETag and If-Match

A GET may return:

```http
HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json

{"orderId":"O1001","status":"PENDING"}
```

The client sends PATCH:

```http
PATCH /orders/O1001
If-Match: "order-v7"
Content-Type: application/json

{"status":"CONFIRMED"}
```

If the source is already at version8, the server can return **412 Precondition Failed** per HTTP conditional requests. **409 Conflict** is commonly used for other business conflicts per the contract.

Crucially: the controller must translate the If-Match condition into a **real conditional write at the database**. Comparing ETag in RAM and then running an unconditional UPDATE still has a race condition.

A conflict response might look like:

```json
{
  "code": "VERSION_CONFLICT",
  "message": "Order changed since it was read",
  "expectedVersion": 7,
  "currentVersion": 8
}
```

Do not automatically return sensitive data in the response; enforce authorization and return only information appropriate for the caller. For long forms, keep a local draft so users can compare and merge on conflict.

## 22. Intentionally Testing Race Conditions in Java

A test spawning two threads without synchronizing their start point can accidentally run sequentially and fail to reproduce the bug. Use a **CountDownLatch** so both read the snapshot before writing:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class LostUpdateDemo {
    static final class NaiveCounter {
        volatile int value = 0;

        void increment(CountDownLatch bothRead)
                throws InterruptedException {
            int snapshot = value;
            bothRead.countDown();
            bothRead.await();
            value = snapshot + 1;
        }
    }

    public static void main(String[] args) throws Exception {
        NaiveCounter counter = new NaiveCounter();
        CountDownLatch bothRead = new CountDownLatch(2);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<?> a = pool.submit(() -> {
                counter.increment(bothRead);
                return null;
            });
            Future<?> b = pool.submit(() -> {
                counter.increment(bothRead);
                return null;
            });

            a.get();
            b.get();

            System.out.println("Expected: 2");
            System.out.println("Actual: " + counter.value);
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Both threads read 0. Each writes `snapshot + 1`, so the counter ends up **1** instead of 2. This demonstrates the issue **in Java memory**, not yet a real database test.

### 22.1. Why volatile Is Not Enough

`volatile` provides certain Java Memory Model visibility/ordering guarantees, but `value = value + 1` still consists of read, compute, write. `AtomicInteger.incrementAndGet()` protects increments within **a single JVM**, and does not turn multiple Java instances modifying NoSQL into a transaction.

### 22.2. Integration Testing Against a Real Database

A barrier-based scenario:

```text
1. Insert record counter=0, version=1.
2. Start A and B.
3. Both read counter=0, version=1.
4. Barrier opens, allowing both to send conditional updates.
5. Record each actor's outcome.
6. Read the authoritative state after both finish.
7. Verify that two CAS operations did not both succeed on version1.
8. Losing actor re-reads/recomputes if business logic allows retry.
```

With stock=5 and two requests reserving 4, verify **that two reservations do not both succeed**, not just the final stock count.

### 22.3. Failure Scenarios Worth Adding

- Timeout right after commit.
- Duplicate retry with the same request ID.
- Two workers concurrently editing a hot key.
- Consumer receiving events out of order.
- A worker crashing before checkpoint or outbox ACK.
- Replica lag/failover.
- Migration backfill overwriting user updates.
- Write skew across two different documents.

A single-counter test does not replace tests for state machines, multi-document invariants, and idempotency.

## 23. Comparing Concurrency Resolution Mechanisms

| Mechanism | Strengths | Limitations |
| --- | --- | --- |
| Atomic field update | Few round trips, prevents lost updates on simple operations | Does not enforce bounds or prevent duplicate retries on its own |
| Version-based CAS | Clear stale-write detection | Conflicts/retries, hot key contention |
| Conditional insert / unique index | Protects uniqueness at the source | Must choose proper key scope and distribution |
| Pessimistic lock | Restricts other actors in critical section | Timeouts, deadlocks, fencing, throughput |
| Transaction | Groups multiple changes within supported scope | Isolation, limits, and aborts |
| Single-writer queue | Serializes commands per aggregate | Backlog, failover, idempotency |
| Domain merge | Can preserve independent changes | Unsafe for arbitrary fields/invariants |
| Last-write-wins | Simple for low-importance data | Loses the losing actor's intent |
| CRDT | Converges under suitable merge operations | Does not enforce business bounds on its own |
| Saga | Coordinates workflows across multiple services | Not globally atomic, requires local CAS |

There is no universally optimal solution. Prioritize **invariant correctness** first, then optimize throughput, latency, and operational cost.

## 24. Hot Keys, Contention, and Throughput Limits

If thousands of actors concurrently update:

```text
inventory:SKU-P100
```

CAS can fail repeatedly, locks build queues, and transactions generate aborts.

Options to evaluate:

- Batch/aggregate permissible operations.
- Split stock by warehouse or region if business operations truly allow allocation.
- Allocate reservation quotas per worker/region with safe allocation rules.
- A command queue with an owner processing sequentially per SKU.
- CRDTs for metrics without strict bounds.
- Concurrency limits and backpressure on requests.

Sharding a counter into 100 parts distributes load, but **does not automatically prevent total reservations from exceeding actual stock**. Invariants must be enforced at the allocation boundary.

### 24.1. Metrics to Monitor

```text
conditional_write_conflict_rate
CAS_retry_count
transaction_abort_count
hot_key_write_rate
lock_wait_duration
queue_depth_per_aggregate
write_latency_p95_p99
idempotency_duplicate_count
invariant_violation_count
```

A high conflict rate does not necessarily prove data corruption; the system may be rejecting correctly, though user experience or retry costs may exceed acceptable thresholds.

## 25. Workflow for Solving the Two-Actor Problem

### Step 1 — Identify Actors and Data

List records/keys, read/written fields, actors, instances, regions, cache/index paths, and the authoritative system.

### Step 2 — Write Down Invariants

For example, non-negative stock, unique usernames, valid order transitions. Never pick a mechanism solely because a database advertises "strong consistency".

### Step 3 — Sketch Interleaving Schedules

```text
A read -> A write -> B read -> B write
A read -> B read -> A write -> B write
B read -> A read -> B write -> A write
```

Also test timeouts, retries, duplicates, and out-of-order events.

### Step 4 — Determine the Atomic Boundary

Are write guarantees scoped to a field, a document/item, a partition, a multi-record transaction, or multiple services? Which read/write consistency and isolation levels are configured?

### Step 5 — Choose a Protection Strategy

- Numeric transformations: atomic operator + condition.
- Form edits: CAS/ETag.
- Unique allocation: conditional insert/constraint.
- Multi-record invariants: sufficiently strong transaction isolation or a coordinating aggregate.
- Multi-service: local atomicity, saga, idempotency, and reconciliation.

### Step 6 — Define Conflict/Retry Behavior

What is returned to the losing actor, can it recompute safely, how are outcomes looked up after a post-commit timeout, and when do retries stop?

### Step 7 — Test Real Concurrent Schedules

Use a barrier so two actors read the same version and write together. Verify responses, final state, and side effects. Test failure modes too.

### Step 8 — Monitor Production

Track conflicts, retries, transaction aborts, hot keys, p99 latency, and invariant violations; maintain runbooks for unknown outcomes and reconciliation.

## 26. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| Since each SET is atomic, READ–CALCULATE–SET is atomic | The sequence of commands is not atomic |
| Both WRITEs succeeding proves no lost update | Blind writes can overwrite each other |
| `synchronized` in one JVM protects all instances | Does not protect other JVMs/processes |
| `$inc` always guarantees non-negative stock | A condition is required with the decrement |
| On CAS conflict, just retry the old calculated value | Must re-read/recompute or return conflict |
| Majority write concern equals CAS | Replication ACK differs from version conditions |
| Having transactions guarantees no write skew | Must check the isolation level |
| Not seeing a name in a GSI means it doesn't exist | Eventual secondary indexes do not replace unique constraints |
| Redis MULTI protects a preceding GET | Need WATCH or an atomic server-side operation |
| Normal Cassandra UPDATEs accumulate safely | Blind writes can lose effects |
| `volatile` makes `++` atomic | Read–modify–write is still multi-step |
| Timeout means not committed | The ACK may be lost after commit |
| A distributed lock suffices to block stale writers | Fencing/enforcement is needed |
| CRDTs automatically keep stock non-negative | Convergence does not preserve invariants |
| Checking only the final state is enough | Must inspect responses and side effects |

## 27. Practice Exercises

### Exercise 1 — Lost Update

Counter starts at 100. A reads 100 and wants to add 10; B reads 100 and wants to subtract 20. A writes 110, B writes 80.

**Question:** If both changes were committed, what is the correct value?

**Hint:** **90**. The result 80 shows A's effect was lost.

### Exercise 2 — Atomic Increment

A and B both call increment(1) on a counter initially at 0.

**Question:** After both operations succeed once, what is the result? What if A's request is retried?

**Hint:** **2**; if the retry executes again without idempotency, it can become **3**.

### Exercise 3 — Conditional Stock

Stock has 5 items. A and B each want to reserve 4.

**Question:** Why is atomic decrement alone insufficient? What condition is needed?

**Hint:** `available >= requestedQuantity` must be checked with the decrement; only one reservation of 4 may succeed.

### Exercise 4 — CAS Version

Order is PENDING/version8. A wants CONFIRMED, B wants CANCELLED, both with expectedVersion=8.

**Question:** Can both conditional writes succeed on version8?

**Hint:** No, if the condition is enforced atomically. The losing actor must re-read and evaluate the transition.

### Exercise 5 — Two Independent Fields

A changes displayName, B changes phone, but both replace the entire document they read.

**Question:** Why is an update lost? When is field-level patching appropriate?

**Hint:** Full replacement carries stale fields; patching preserves both if the fields are truly independent.

### Exercise 6 — Write Skew

Two doctors are on call; each sees two doctors on call and sets their own record to off.

**Question:** Why does single-record atomicity fail to protect the invariant?

**Hint:** The invariant spans two records; an appropriate transaction/isolation/coordination point is required.

### Exercise 7 — Redis WATCH

A WATCHes K and GETs K=10, then B modifies K before A runs EXEC.

**Question:** What should A do if EXEC does not apply?

**Hint:** Re-read/recompute or return a conflict; do not SET from stale data.

### Exercise 8 — DynamoDB

Two UpdateItem requests both have condition version=3; one bumps it to 4.

**Question:** What may the other request receive? Should you check a GSI to confirm CAS?

**Hint:** It may receive ConditionalCheckFailedException; an eventual GSI is not a CAS source.

### Exercise 9 — Cassandra LWT

Two actors run UPDATE ... IF version=10.

**Question:** Which part of the response should be checked?

**Hint:** **[applied]**. If false, re-read state and decide.

### Exercise 10 — Post-Commit Timeout

The server reserved 2 items, but the client never got the ACK and retries.

**Question:** How do you avoid deducting stock twice?

**Hint:** An idempotency key tied to the operation and source state, with an atomic/transactional protocol or suitable reconciliation.

### Exercise 11 — ABA

A reads READY/v7. B transitions READY/v7 → PROCESSING/v8 → READY/v9. A only compares status READY.

**Question:** Does A know the record changed?

**Hint:** No; version/epoch helps detect it.

### Exercise 12 — Expired Lock

A holds token 31 and pauses; TTL expires, B gets token 32 and writes; A wakes up.

**Question:** Where must protection be enforced?

**Hint:** The protected source must reject stale fencing tokens, or use an equivalent mechanism.

### Exercise 13 — Unique Username

A and B both query username "an", find nothing, and insert.

**Question:** Is a strong read before insert enough?

**Hint:** No. A unique constraint/conditional insert at the source is required.

### Exercise 14 — HTTP If-Match

Client GETs order-v5; server later advances to version6; client PATCHes with If-Match order-v5.

**Question:** What should the server return?

**Hint:** Do not overwrite. For HTTP preconditions, **412 Precondition Failed** is appropriate; some business conflicts use 409 per contract.

### Exercise 15 — Cross-Service Saga

Checkout spans Inventory, Payment, and Shipping. Payment times out while the user requests cancellation.

**Question:** Why is an atomic stock update not enough?

**Hint:** You need a stateful workflow/saga, idempotency, local CAS, late-event handling, and compensation/reconciliation.

## 28. Conclusion

The **two-actor concurrent read-modify-write model** is an intuitive way to analyze race conditions in NoSQL. Two flows that work in isolation can still produce wrong outcomes when READ–CALCULATE–WRITE steps interleave. Lost updates, check-then-act, and write skew are examples requiring separate evaluation.

For a single document/item, **conditional atomic updates** and **version/state-based compare-and-set** are usually the direct mechanisms. When invariants span multiple records, evaluate transaction isolation, aggregate design, or coordination points. When multiple services or regions are involved, you must also handle idempotency, timeouts, conflict resolution, and convergence.

What matters is not making every request **always succeed**, but **only confirming business-valid changes, never silently erasing another actor's intent, and always handling conflicts or unknown outcomes**. Write down your invariants, sketch A/B schedules, verify your database's actual guarantees, and test concurrency intentionally before concluding an update flow is safe.
