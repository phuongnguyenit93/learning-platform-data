# Application-Side Read–Modify–Write and the Risk of Lost Updates

In NoSQL applications, many updates are written in a seemingly natural sequence: **read the current record, modify the value in application memory, and write the result back to the database**. This pattern is called *read–modify–write* (RMW). It appears frequently when incrementing counters, deducting inventory, editing customer profiles, adding items to carts, changing order statuses, or reserving seats.

When a single request runs in isolation, RMW works. However, two requests can both read the same older value, compute their own new values, and write one after another. When that happens, **one update can be lost**, even though every individual database statement executed atomically.

This is especially important in NoSQL because systems have **different atomic boundaries**: a single document in MongoDB, a single item in DynamoDB, a conditional operation on a partition in Cassandra, or Redis commands and transactions. Choosing the right data key is not enough; you must design **write conditions and contention-handling rules**.

This lesson explains *lost updates*, atomic updates, *compare-and-set* (CAS), *optimistic locking*, idempotency, transactions, and multi-service workflows. Examples focus on MongoDB, DynamoDB, Cassandra/CQL, and Redis, connecting them to Java and concurrency testing.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Draw the timeline that causes a lost update in a read–modify–write sequence.
2. Distinguish lost updates from stale reads, write skew, duplicate execution, and ABA.
3. Write conditional atomic updates for counters, inventory, and business state transitions.
4. Use versions/CAS to reject changes computed from stale data.
5. Handle conflicts, timeouts, and retries without creating duplicate effects.
6. Understand the limits of single-item/single-document operations compared to multi-item and multi-service transactions.
7. Design concurrency tests that verify **business invariants**, not merely final field values.

## 2. Running Example: Two Customers Buying the Last Item

Suppose the inventory source holds:

~~~json
{
  "tenantId": "merchant-a",
  "sku": "SKU-7",
  "available": 1,
  "version": 12
}
~~~

Customers A and B both click buy on one unit. RMW application code:

~~~java
Inventory current = repository.findBySku("SKU-7");

if (current.available() >= 1) {
    repository.saveAvailable("SKU-7", current.available() - 1);
    return "RESERVED";
}
return "OUT_OF_STOCK";
~~~

If A finishes before B reads:

~~~text
A reads 1 -> writes 0 -> RESERVED
B reads 0 -> OUT_OF_STOCK
~~~

But when the two requests interleave:

~~~text
Time         Request A                       Request B
---------    ----------------------------    ----------------------------
t1           READ available = 1
t2                                           READ available = 1
t3           Check 1 >= 1: true
t4                                           Check 1 >= 1: true
t5           WRITE available = 0
t6                                           WRITE available = 0
t7           Return RESERVED
t8                                           Return RESERVED

Result: available = 0, yet two customers received reservation confirmations.
~~~

The danger is that **stock is non-negative**, so a naive check inspecting only `available >= 0` misses the bug. The true invariant to check is that **the total confirmed reserved quantity never exceeds available stock**.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Inventory DB
    participant B as Request B
    A->>DB: GET available
    DB-->>A: 1
    B->>DB: GET available
    DB-->>B: 1
    A->>A: Compute 1 - 1 = 0
    B->>B: Compute 1 - 1 = 0
    A->>DB: SET available = 0
    DB-->>A: OK
    B->>DB: SET available = 0
    DB-->>B: OK
    Note over A,B: Two intents confirmed even though only one unit existed
~~~

**Root cause:** the “stock available” check and the “reserve stock” mutation were not checked and executed within the same consistent boundary.

## 3. Lost Update: One Change Disappears

Counter increment example:

~~~text
initial counter = 10

A reads 10
B reads 10
A computes 11
B computes 11
A writes 11
B writes 11

final counter = 11
expected = 12
~~~

A **lost update** occurs when a write effect is overwritten or fails to accumulate because writers acted on the same stale value. If the system resolves writes by timestamp (*last-write-wins*), the database remains consistent about its **final value**, yet fails to preserve **both increment intents**.

### 3.1. An Atomic Write Does Not Make the Whole Sequence Atomic

In MongoDB, a single `updateOne` on one document has appropriate atomic guarantees. Yet the sequence:

~~~text
findOne
  ... compute in service ...
updateOne
~~~

involves **two separate database round trips**. Another request can still interleave after `findOne` and before `updateOne`. The same applies to DynamoDB `GetItem + PutItem`, Cassandra `SELECT + UPDATE`, and Redis `GET + SET`.

### 3.2. Overwriting the Whole Document Is Even Riskier

Initially:

~~~json
{
  "userId": "U42",
  "displayName": "Lan",
  "email": "lan@example.test",
  "version": 4
}
~~~

Two users both read version 4:

- A edits the display name to **Lan Anh**.
- B edits the email to **new@example.test**.

If both load and overwrite the entire document with snapshots containing only their own edit, B can inadvertently write `displayName = "Lan"` back, wiping out A's change.

Sometimes patching only the modified field via `$set` instead of *replacing the whole document* avoids overwriting **genuinely independent fields**. Yet if a new field **depends on other fields that were read**, you still must detect concurrent changes.

## 4. Distinguishing Concurrency Anomalies

| Anomaly | Meaning | Example |
| --- | --- | --- |
| **Lost update** | An update is lost by writing from a stale snapshot | Two increments yield `+1` |
| **Stale read** | Reading non-latest state relative to the authoritative source | Cache still reports stock 5 |
| **Dirty read** | Reading uncommitted changes that may roll back | Depends on engine isolation |
| **Non-repeatable read** | Re-reading an entity in one logical flow sees a different value | Price changes between two reads |
| **Write skew** | Two transactions write different entities, breaking a shared rule | Both doctors leave on-call duty |
| **Duplicate execution** | One intent runs multiple times due to retries | Stock deducted twice after timeout |
| **ABA** | Value transitions A→B→A; comparing final value misses the cycle | READY→CANCELLED→READY |

### 4.1. Write Skew Differs from Lost Update

Suppose an on-call policy states **at least one doctor must remain on duty**:

~~~text
Doctor A: ON_DUTY
Doctor B: ON_DUTY

TA reads both: sees B on duty, lets A go off duty.
TB reads both: sees A on duty, lets B go off duty.

TA updates record A -> OFF_DUTY
TB updates record B -> OFF_DUTY
~~~

The two transactions **write to two different documents**, so per-document CAS can succeed on both. Afterward, nobody is on duty.

This demonstrates that **single-item/document atomicity is insufficient for multi-item invariants**. Even transactions with snapshot isolation do not always prevent write skew without an explicit conflict point or constraint mechanism.

### 4.2. Stale Reads Can Turn into Write Bugs

Reading a search index that lags a few seconds for display is a freshness issue. Yet if an application uses a stale cache value to decide to reserve stock and issues an unconditional write, **a stale read has become bad input causing an erroneous write**.

Write conditions at the authoritative source are the critical control point—never assume every replica holds the latest data.

## 5. Identify Invariants Before Picking Technology

For every operation, ask **what must always remain true**:

| Operation | Invariant | Protection Direction |
| --- | --- | --- |
| Increment views | Every intent counted per chosen policy | Atomic increment and retry semantics |
| Reserve stock | Never reserve beyond available stock | Conditional decrement + idempotency |
| Transition order status | Transition only from valid predecessor states | Conditional update / state machine |
| Edit profile | Never silently lose someone else's edit | Field patch or version/CAS |
| Redeem one-time voucher | Code redeemed within usage limit | Unique/conditional write + transaction if needed |
| Create Order and Reservation | No orphaned reservations or stock deductions | Transaction or recoverable workflow |
| Handle payment callback | One transaction is never recorded twice | Event/request ID and authoritative ledger |

**There is no single universal solution** for every scenario. Concurrent counters differ vastly from constraints spanning multiple services.

## 6. Solution 1: Move the Mutation into One Atomic Operation

Instead of:

~~~text
READ available=10
COMPUTE newAvailable=8
WRITE available=8
~~~

express the intent directly:

~~~text
IF available >= 2:
    available := available - 2
ELSE:
    refuse
~~~

The database can evaluate the condition alongside the mutation in **one atomic operation** per its capabilities.

For simple increments, an atomic `INCREMENT` prevents lost updates from separate RMW cycles. For inventory, include the **non-negativity predicate** in the same operation. Across multiple distinct items, verify whether the engine supports suitable transactions.

### 6.1. Atomicity Does Not Mean Idempotency

A `stock -= 1` request may execute atomically. Yet if the response is dropped and the client resends **the same request**, the database can deduct a second time. Preventing **lost updates across distinct concurrent requests** and ensuring **one intent applies only once** are two separate problems.

## 7. MongoDB: `$inc` and Conditional Filters

MongoDB supports single-document atomicity for suitable mutations. Inventory example:

~~~javascript
{
  tenantId: "merchant-a",
  sku: "SKU-7",
  available: 10,
  version: 7
}
~~~

### 7.1. Unsafe RMW Pattern

~~~javascript
const item = db.inventory.findOne({
  tenantId: "merchant-a",
  sku: "SKU-7"
});

if (item.available >= 2) {
  db.inventory.updateOne(
    { tenantId: "merchant-a", sku: "SKU-7" },
    { $set: { available: item.available - 2 } }
  );
}
~~~

`item.available` was read **before** the mutation, so it may be stale by the time `updateOne` runs.

### 7.2. Conditional Atomic Decrement

~~~javascript
db.inventory.createIndex(
  { tenantId: 1, sku: 1 },
  { unique: true }
);

const qty = 2;
const result = db.inventory.updateOne(
  {
    tenantId: "merchant-a",
    sku: "SKU-7",
    available: { $gte: qty }
  },
  {
    $inc: { available: -qty },
    $currentDate: { updatedAt: true }
  }
);

if (result.modifiedCount === 1) {
  print("RESERVED");
} else {
  print("NOT_RESERVED");
}
~~~

The `available >= qty` condition is evaluated atomically with the document update. Two competing requests cannot both deduct past remaining stock **provided all writers follow this same guard**.

Points to note:

- A unique index ensures one inventory record per tenant/SKU pair, though routing/shard keys must align with sharding config.
- `modifiedCount=0` can mean **SKU not found** or **insufficient stock**; return the appropriate API status.
- A command can throw an exception or time out; distinguish infrastructure errors from business rejections.
- `$inc` does not protect against **retrying the same intent** after the update committed.
- `$currentDate` records timestamps, not a concurrency version mechanism.

### 7.3. Conditional State Transitions

Business rules:

~~~text
CREATED -> PAID -> READY_TO_SHIP -> SHIPPED
                     |
                     +-> CANCELLED (while still eligible)
~~~

Instead of:

~~~javascript
db.orders.updateOne(
  { orderId: "O900" },
  { $set: { status: "SHIPPED" } }
);
~~~

write conditioned on allowed source states:

~~~javascript
const result = db.orders.updateOne(
  {
    tenantId: "merchant-a",
    orderId: "O900",
    status: "READY_TO_SHIP"
  },
  {
    $set: { status: "SHIPPED" },
    $inc: { version: 1 },
    $currentDate: { updatedAt: true }
  }
);
~~~

If another request already cancelled or transitioned the order, the filter no longer matches. The API must distinguish **non-existent order, unauthorized, invalid state, or already processed**.

## 8. Solution 2: Optimistic Locking with Version / CAS

**Optimistic concurrency control** lets you prepare changes from a snapshot, yet **writes only if that snapshot is still valid**.

A document:

~~~json
{
  "tenantId": "merchant-a",
  "orderId": "O900",
  "status": "PAID",
  "shippingAddress": "Address A",
  "version": 7
}
~~~

The client reads version 7 and wants to update the address:

~~~javascript
const result = db.orders.updateOne(
  {
    tenantId: "merchant-a",
    orderId: "O900",
    version: 7,
    status: "PAID"
  },
  {
    $set: { shippingAddress: "Address B" },
    $inc: { version: 1 },
    $currentDate: { updatedAt: true }
  }
);

if (result.modifiedCount !== 1) {
  print("CONFLICT_OR_NOT_ALLOWED");
}
~~~

If another writer already updated the Order to version 8, this request **will not overwrite based on version 7**.

### 8.1. Why Increment Version in the Same Operation?

Never do:

~~~text
1. UPDATE shippingAddress
2. UPDATE version
~~~

because a crash between the two steps leaves new content with an old version. Within one document, `$set` and `$inc` in the same update modify content and version atomically together.

### 8.2. Version Is Not a Timestamp

`updatedAt` has finite resolution, can collide across two mutations, and depends on clocks. `version` is a logical token signaling **whether the entity changed since it was read**. Every writer must increment version by convention; if an import script writes directly without bumping version, OCC breaks.

### 8.3. Patch Specific Fields or Reject the Whole Document?

If A edits display name and B edits UI language, two independent field updates can both be valid. Sharing one document-wide version triggers **conservative conflicts** when B writes after A.

However, when multiple fields form a coupled constraint (such as street/ward/city in an address), never automatically splice half of A's data with half of B's. Treat coupled fields as a **logical unit** or ask the user to resolve the conflict.

### 8.4. `findOneAndUpdate`

If you need the state right after mutation:

~~~javascript
const updated = db.orders.findOneAndUpdate(
  {
    tenantId: "merchant-a",
    orderId: "O900",
    version: 7
  },
  {
    $set: { shippingAddress: "Address B" },
    $inc: { version: 1 }
  },
  { returnDocument: "after" }
);
~~~

A null/missing match must be handled as a conflict or not-found. This single command does not create a transaction with other records or applications.

## 9. DynamoDB: `ConditionExpression` on the Same `UpdateItem`

DynamoDB provides conditional writes on a single item. One `UpdateItem` can check version and stock and update them in **a single request**.

Illustrative item:

~~~json
{
  "tenantId": "merchant-a",
  "sku": "SKU-7",
  "available": 10,
  "version": 7
}
~~~

Python/boto3 example:

~~~python
import boto3
from botocore.exceptions import ClientError

table = boto3.resource("dynamodb").Table("Inventory")

quantity = 2
expected_version = 7

try:
    response = table.update_item(
        Key={"tenantId": "merchant-a", "sku": "SKU-7"},
        UpdateExpression=(
            "SET available = available - :qty, "
            "#ver = #ver + :one"
        ),
        ConditionExpression=(
            "attribute_exists(available) "
            "AND available >= :qty "
            "AND #ver = :expected"
        ),
        ExpressionAttributeNames={"#ver": "version"},
        ExpressionAttributeValues={
            ":qty": quantity,
            ":one": 1,
            ":expected": expected_version,
        },
        ReturnValues="ALL_NEW",
    )
    print("UPDATED", response["Attributes"])
except ClientError as exc:
    code = exc.response["Error"]["Code"]
    if code == "ConditionalCheckFailedException":
        print("CONFLICT_OR_INSUFFICIENT_STOCK")
    else:
        raise
~~~

In this example, the table requires the matching key schema `tenantId + sku` and existing numeric attributes of the right type.

### 9.1. Why Evaluate the Condition Inside the Same Command?

Two requests both read version 7. Request A updates to 8; request B sending `#ver = :expected` equal to 7 **fails conditionally**. There is no gap between checking the condition and updating the item.

### 9.2. When Can You Omit `expectedVersion`?

If the business only requires **deducting stock whenever enough exists**, independent reservations can use:

~~~text
SET available = available - qty
CONDITION available >= qty
~~~

instead of forcing every client to carry `expectedVersion` from a prior read. That avoids unnecessary conflicts. For **editing content based on an old form**, version remains valuable so users know the record changed.

### 9.3. Condition Failure Differs from Infrastructure Errors

- `ConditionalCheckFailedException`: condition unmet—either a conflict or out of stock.
- Throttling / transient errors: apply retries with backoff per guidelines and limits.
- Timeout / unknown outcome: the mutation may have applied; verify or use idempotency—**never blindly deduct again**.

Do not retry all errors identically without bounds.

## 10. Cassandra/CQL: Lightweight Transactions and CAS

Cassandra provides conditional updates commonly known as **lightweight transactions (LWT)**. This implements CAS within engine-supported scopes, at higher coordination cost than normal writes.

Create the inventory table:

~~~sql
CREATE TABLE inventory_by_sku (
    tenant_id text,
    sku text,
    available int,
    version bigint,
    PRIMARY KEY ((tenant_id, sku))
);
~~~

Read:

~~~sql
SELECT available, version
FROM inventory_by_sku
WHERE tenant_id = 'merchant-a'
  AND sku = 'SKU-7';
~~~

Suppose it returns `available=10, version=7`. The application computes the new value 8 and sends:

~~~sql
UPDATE inventory_by_sku
SET available = 8,
    version = 8
WHERE tenant_id = 'merchant-a'
  AND sku = 'SKU-7'
IF version = 7 AND available = 10;
~~~

If another request already wrote a change, CAS returns `[applied] = false` (plus current row info per driver/CQL mechanics). The worker must re-read and decide **whether the intent is still valid**.

### 10.1. Why Not Use Arbitrary Arithmetic Updates?

For **ordinary** numeric columns in CQL, do not assume syntax like:

~~~sql
-- Not supported on ordinary integer columns like SQL:
UPDATE inventory_by_sku
SET available = available - 2
WHERE tenant_id = 'merchant-a' AND sku = 'SKU-7';
~~~

Cassandra is not a SQL engine supporting arbitrary arithmetic expressions on regular columns. **Counter columns** have separate semantics; incrementing a counter does not enforce `available >= 2` or idempotency on retried requests.

### 10.2. LWT Cost

Conditional mutations require version/consensus coordination under the system's mechanics, resulting in higher latency and contention sensitivity than ordinary writes. On **very hot SKUs**, many requests fail and retry, raising load and hurting p99.

Always measure:

- CAS success/failure ratio.
- LWT p95/p99 latency.
- Retry frequency per SKU.
- Contention and hot partitions.
- Effectiveness of sharding stock across warehouses/shards if business rules permit.

### 10.3. Do Not Treat CQL `BATCH` as a General Transaction

`BEGIN BATCH ... APPLY BATCH` has its own guarantees and limits. A batch across multiple partitions **does not substitute for isolated transactions protecting arbitrary multi-entity invariants**. Stay strictly within the CAS/transaction scope of your engine and version.

## 11. Redis: `WATCH/MULTI/EXEC`

In Redis, each individual `GET` or `SET` runs without interleaving while that command executes; yet:

~~~text
GET stock:SKU-7
... process in application ...
SET stock:SKU-7 8
~~~

still leaves a conflict window. Redis provides `WATCH` to detect changes before executing a transaction:

~~~text
WATCH stock:SKU-7
GET stock:SKU-7
MULTI
SET stock:SKU-7 8
EXEC
~~~

If the key changes after `WATCH` and before `EXEC`, the transaction aborts under `WATCH/EXEC` semantics.

### 11.1. Python Example with `redis-py`

~~~python
import redis
from redis.exceptions import WatchError

r = redis.Redis(host="localhost", port=6379, decode_responses=True)


def reserve(key: str, quantity: int, max_attempts: int = 5) -> bool:
    if quantity <= 0:
        raise ValueError("quantity must be positive")

    for _ in range(max_attempts):
        with r.pipeline() as pipe:
            try:
                pipe.watch(key)
                raw = pipe.get(key)
                if raw is None:
                    pipe.unwatch()
                    return False

                current = int(raw)
                if current < quantity:
                    pipe.unwatch()
                    return False

                pipe.multi()
                pipe.set(key, current - quantity, keepttl=True)
                pipe.execute()
                return True
            except WatchError:
                # Another writer interleaved; retry with a fresh snapshot.
                continue

    raise RuntimeError("Too much contention; retry later")
~~~

In this code, `WATCH` detects key changes; retries are bounded to avoid endless contention. `keepttl=True` preserves existing TTLs if the key expires; omit it if inappropriate for your lifecycle policy.

**`WATCH`/CAS does not prevent retrying the same intent if `EXEC` succeeded and the response was lost.** You still need business-level request IDs and deduplication state.

### 11.2. Lua: Check and Decrement in One Script

Another option:

~~~lua
-- KEYS[1] is the stock key.
-- ARGV[1] is the quantity to reserve.
local qty = tonumber(ARGV[1])
if not qty or qty <= 0 then
    return redis.error_reply("INVALID_QUANTITY")
end

local raw = redis.call("GET", KEYS[1])
if not raw then
    return 0
end

local current = tonumber(raw)
if not current or current < qty then
    return 0
end

redis.call("DECRBY", KEYS[1], qty)
return 1
~~~

Other commands do not interleave between script steps under Redis semantics. However, **Lua scripts do not automatically roll back prior mutations if a later step raises an error**; validate inputs and conditions before mutating, especially in multi-key scripts. Redis Cluster also enforces hash-slot rules on multi-key scripts/transactions.

### 11.3. Redis Cannot Commit Together with MongoDB

If Redis is only a cache while authoritative inventory lives in MongoDB, a successful Redis script **does not guarantee** MongoDB updated or the Order was created. Establish a clear source of truth and synchronization/reconciliation workflow.

## 12. When to Use Atomic Operations vs. Versions

| Need | Conditional Atomic Operation | CAS with Version |
| --- | --- | --- |
| `counter += 1` | Usually fits well | Often unnecessary if snapshot-independent |
| `stock -= qty` when sufficient | Very suitable if engine supports it | Works too, may see more conflicts |
| Edit profile open on screen | Independent field patch may suffice | Ideal for detecting stale edits |
| State-machine transition | Condition on source state | Version adds snapshot protection |
| Update multiple coupled fields | Single-document update or transaction | CAS on aggregate/document version |
| Update multiple items | Insufficient if only single-item atomic | Needs transaction or redesigned invariants |

Versions detect whether an entity changed **since it was read**, while atomic operations express updates directly against the latest state. Not every operation needs both, though critical workflows often combine conditions, versions, and idempotency.

## 13. Retries and Unknown Outcomes

An important distributed failure:

~~~text
Client sends: reserve(quantity=2)
Database commits successfully.
Network drops the response.
Client receives timeout.
~~~

From the client's perspective, this is an **unknown outcome**. Blindly resending the decrement risks deducting twice for one intent.

~~~mermaid
flowchart TD
    A["Send conditional update"] --> B{"Outcome?"}
    B -->|Confirmed success| C["Return success"]
    B -->|Condition failed| D["Read source, handle conflict"]
    B -->|Throttling / transient error| E["Bounded retry + backoff/jitter"]
    B -->|Timeout / commit unknown| F["Look up status by requestId"]
    F --> G{"Intent applied?"}
    G -->|Yes| C
    G -->|No| E
    G -->|Still undetermined| H["PENDING + reconciliation"]
~~~

### 13.1. Conflicts Can Be Normal Business Outcomes

If two customers buy the last unit, one conditional write failing is **expected**, not an outage. By contrast, throttling or transient connection drops warrant retries. Classify errors **before** choosing backoff and HTTP responses.

### 13.2. CAS Retries Must Make a Fresh Decision

When CAS from version 7 fails:

1. Re-read the source at an appropriate consistency level.
2. Inspect what version 8 changed.
3. Check whether the original intent is still valid.
4. If valid, construct a new command with the new condition/version.
5. Otherwise, return a conflict or prompt the user.

Never blindly bump version 7 to 8 and overwrite in all cases. For UI content edits, blind retries can wipe out another user's intent.

### 13.3. Bounded Retries

Many clients hammering CAS on a hot key trigger a *retry storm*. Bound:

- Attempt count.
- Total wait budget.
- Exponential backoff with jitter.
- Database capacity headroom.
- Response codes and user-facing retry guidance.

Never write unbounded `while(true)` retry loops.

## 14. Idempotency: One Intent Produces One Effect

**Business-level idempotency** ensures resending a request never multiplies its effect.

Client sends:

~~~json
{
  "requestId": "reserve-2026-00042",
  "tenantId": "merchant-a",
  "sku": "SKU-7",
  "quantity": 2
}
~~~

`requestId` must remain stable across retries of **the same intent**, and must never be reused for a different payload.

An idempotency record:

~~~json
{
  "tenantId": "merchant-a",
  "requestId": "reserve-2026-00042",
  "payloadHash": "hash-of-canonical-request",
  "state": "SUCCEEDED",
  "reservationId": "R900",
  "result": {
    "reservedQuantity": 2
  }
}
~~~

When the request arrives again:

- If ID and payload match, return the confirmed outcome or in-progress status.
- If ID matches but payload differs, reject reuse.
- If the record is `PENDING`, do not deduct again; check progress.
- If the request exceeds the policy's retry/replay window, handle per defined rules.

### 14.1. CAS and Idempotency Solve Two Different Bugs

| Mechanism | Prevents | Does Not Prevent on Its Own |
| --- | --- | --- |
| Atomic decrement | Two writers overwriting from the same old value | One retried request causing two decrements |
| CAS / version | Writing based on a stale snapshot | Re-running the same intent after success |
| Idempotency record | Same request applied multiple times | Two independent requests competing for stock |
| Transaction | Group of mutations within one boundary | External side effects or wrong business rules |
| State machine | Invalid transitions | Message consumer sending notifications twice |

### 14.2. Bug When Writing Dedup After Mutation

~~~text
1. Deduct inventory.
2. Write requestId to dedup table.
~~~

If the process crashes between the two steps, retries miss `requestId` and deduct again. Reversing the order fails too: the dedup record exists while stock was never deducted.

You need a transaction spanning both mutation and dedup **if supported in the same system**, or a durable-state workflow with recovery/reconciliation. Never claim “exactly-once” simply by writing a dedup record after updating.

### 14.3. Dedup Retention Windows

If a broker can replay events after 14 days while idempotency records expire after 1 day, old events can return and execute as brand new. Dedup/tombstone retention must cover **the designed retry, replay, and restore windows**.

## 15. Single Item vs. Multiple Items

A reservation often spans:

~~~text
Inventory SKU-7
Reservation R900
Order O900
Outbox event OrderReserved
~~~

Deducting stock without creating a reservation leaves orphaned holds. Creating a reservation while stock deduction fails shows non-existent holds.

### 15.1. Transactions Within the Same Database

If the engine supports suitable transactions:

~~~text
BEGIN TRANSACTION
  check stock with authoritative condition
  deduct stock
  create reservation with unique requestId
  write outbox event (if in same transaction)
COMMIT
~~~

Even with transactions, understand **isolation and invariant protection**. Reading multiple documents and updating disjoint documents can still suffer write skew without proper conflicts or constraints.

### 15.2. MongoDB Multi-Document Transactions

MongoDB supports multi-document transactions within compatible scopes and topologies. You can coordinate updating inventory, creating a reservation, and writing an outbox record in one transaction.

However:

- Transactions carry overhead and limits.
- Write conflicts can require retries.
- Commit outcomes can appear unknown to clients after timeouts.
- Transaction callbacks re-executed by drivers **must never call payment gateways, send emails, or trigger external side effects**.
- Transactions do not automatically uphold every multi-document invariant without proper isolation and write conditions.

### 15.3. DynamoDB `TransactWriteItems`

In DynamoDB, a transaction can coordinate:

~~~text
Item Inventory SKU-7:
  Conditional update if available >= qty.

Item Reservation R900:
  Put if reservation/requestId key does not exist.
~~~

When using `TransactWriteItems`, respect API item/size limits and never target the same item with two actions in one transaction per service rules. `ClientRequestToken` provides idempotency **within the service's defined scope/window**, not replacing durable business `requestId`s for long-lived replays.

### 15.4. Cassandra and Partition Boundaries

An LWT on one partition does not turn updates across multiple partitions into a general transaction. Standard CQL `BATCH`es **do not substitute for multi-entity isolation**. When an invariant demands coordinating multiple records, choose a key model or database with appropriate transaction guarantees rather than hoping a batch protects every constraint.

## 16. Multiple Services: Sagas and Compensation

Inventory holds, payments, and shipping often live in separate services:

~~~text
Orders service
Inventory service
Payments service
Shipping service
~~~

A single database transaction cannot commit atomically with every **external API**.

~~~mermaid
flowchart TD
    A["Create order intent"] --> B["Reserve stock by requestId"]
    B --> C{"Stock reserved?"}
    C -->|No| X["Reject / out of stock"]
    C -->|Yes| D["Charge payment with idempotency key"]
    D --> E{"Payment source confirmed?"}
    E -->|Yes| F["Confirm Order"]
    E -->|No| G["Release reservation idempotently"]
    F --> H["Emit committed event via outbox"]
~~~

Additional requirements:

- Reservations have expirations and clear release ownership.
- Timed-out payments may have succeeded; query the transaction/provider state before charging again.
- Compensating `release stock` calls must also be idempotent.
- Duplicate or out-of-order messages/webhooks must never roll state machines backward.
- Outboxes and retries ensure state-change events are emitted if workers crash.

**Compensation is not cross-system atomic rollback.** It is a brand-new operation that can fail and also requires handling and reconciliation.

## 17. Never Use Caches to Make Critical Write Decisions

One SKU can appear in several places:

~~~text
Inventory source: available = 10
Redis cache:      available = 11 (stale)
Search index:     available = 12 (unrefreshed)
Product page:     "In stock"
~~~

Caches and search indexes can serve approximate display views per policy, yet **stock reservation** commands must go through the authoritative source or a clearly designed reservation authority.

### 17.1. Read-Your-Writes

After a successful conditional update, the UI might still see old stock in a cache. You can:

- Return the new state directly from the authoritative mutation.
- Read the modified item from the authoritative source.
- Wait for the read model to reach the required version.
- Display a syncing state.

**Never retry a reservation merely because a cache has not updated yet.**

### 17.2. How Do Eventually Consistent Reads Affect Writes?

A replica returns version 7 while the source is already at version 8. CAS with `expectedVersion = 7` is rejected. That adds conflicts, yet still protects writes provided conditions are enforced at the authoritative source.

To reduce stale reads, pick stronger read consistency where supported and cost-effective. What matters most is **the condition at write time**, not assuming every read is always fresh.

## 18. ABA: Data Returns to the Same Value While Version Changed

Suppose:

~~~text
status = READY
  -> CANCELLED
  -> READY
~~~

An old client checking only `status == READY` cannot tell the status went through two transitions. If the operation depends on **the exact state version the user saw**, include version in the condition:

~~~text
IF status = READY AND version = 7:
    SET status = SHIPPED, version = 8
~~~

After A→B→A, version increased and the stale command is rejected.

### 18.1. Deleting and Recreating with the Same ID

If an entity is deleted and recreated under the same key with `version` reset to 1, a very old request with `expectedVersion=1` can accidentally match the new entity. Decide:

- Are IDs ever allowed to be reused?
- Is there a `generation/epoch` representing entity lifecycle?
- How long are tombstones / business deletion markers kept?
- Is version preserved across recreates?

Exact version CAS is insufficient if **entity identity** is unstable.

## 19. Read Models: Safe Sources Can Still Be Overwritten in Projections

The `Orders` source succeeded with CAS:

~~~text
v7 -> READY_TO_SHIP
v8 -> SHIPPED
~~~

Yet the projection worker receives event v8 first, then v7. Simply running `SET projection.status = event.status` pulls the projection back to `READY`.

A projector can store:

~~~json
{
  "tenantId": "merchant-a",
  "orderId": "O900",
  "status": "SHIPPED",
  "lastAppliedSourceVersion": 8
}
~~~

If event v7 arrives afterward, the worker ignores it because v8 was already applied.

### 19.1. Sparse Projections and Deleted Rows

If a read model stores only `READY` orders, event v8 may **delete the row**. `lastAppliedSourceVersion` vanishes with the row, allowing a late v7 event to resurrect the `READY` row. You need a **durable watermark/deletion ledger independent of sparse rows**, or reliable sequential processing and replay.

### 19.2. Progress Must Also Update Safely

If a worker:

~~~text
1. Writes summary / read model
2. Writes progress version
~~~

and crashes in between, retrying the event can re-apply the delta. Reversing the order leaves a crash window too. Use transactions where supported, idempotent contribution-based mutations, or checkpointed workflows with reconciliation.

### 19.3. Backfills Must Never Overwrite Newer Events

A snapshot backfill reads `O900 v7` while a live worker already applied `v8`. If the backfill writes `v7` unchecked, the projection regresses. Building new read views requires replay cutoffs, version gating, and source reconciliation.

## 20. Java: Reproducing a Lost Update Under Control

In Java, we can demonstrate the bug with two threads both reading a value before being allowed to write. This example **uses an in-memory object solely to illustrate interleaving**, not a specific NoSQL database's transaction engine:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

public class LostUpdateDemo {
    public static void main(String[] args) throws InterruptedException {
        AtomicInteger storedValue = new AtomicInteger(10);
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch permitWrites = new CountDownLatch(1);

        Runnable unsafeRmw = () -> {
            int snapshot = storedValue.get();
            bothRead.countDown();
            try {
                permitWrites.await();
                // set(snapshot + 1) writes a value computed from an old read.
                storedValue.set(snapshot + 1);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        };

        Thread a = new Thread(unsafeRmw, "A");
        Thread b = new Thread(unsafeRmw, "B");
        a.start();
        b.start();

        bothRead.await();
        permitWrites.countDown();
        a.join();
        b.join();

        System.out.println(storedValue.get()); // 11, not 12
    }
}
~~~

Even though `AtomicInteger.set()` is thread-safe, **the computation from the old snapshot is not atomically coupled with `set`**. If the goal were only incrementing an in-JVM counter, `incrementAndGet()` or `compareAndSet()` protects it. However, **Java's `AtomicInteger` never protects database state accessed across processes**; you must enforce write conditions at the database or authoritative service.

### 20.1. CAS in Java as a Mental Model

~~~java
int oldValue;
int newValue;
do {
    oldValue = storedValue.get();
    newValue = oldValue + 1;
} while (!storedValue.compareAndSet(oldValue, newValue));
~~~

The loop re-reads on conflict. With databases, you cannot replace `compareAndSet` with two `GET + SET` calls and expect the same behavior; use **true engine-supported CAS / conditional writes**.

## 21. Integration Test: 50 Clients Competing for One Unit

Sequential tests rarely expose races. A stronger test seeds `stock = 1` and launches 50 concurrent requests for 1 unit each.

Expected:

~~~text
Successful independent reservations = 1
Rejected requests = 49
Final available = 0
Never two Orders confirmed for the same single unit
~~~

### 21.1. Python / PyMongo Example in a Test Environment

~~~python
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from pymongo import MongoClient

client = MongoClient("mongodb://127.0.0.1:27017")
inventory = client["nosql_rmw_lab"]["inventory"]

sku = "SKU-INTEGRATION-TEST-1"
inventory.replace_one(
    {"_id": sku},
    {"_id": sku, "available": 1},
    upsert=True
)

workers = 50
gate = Barrier(workers)


def reserve_once(worker_id):
    gate.wait()
    result = inventory.update_one(
        {"_id": sku, "available": {"$gte": 1}},
        {"$inc": {"available": -1}}
    )
    return result.modified_count == 1


with ThreadPoolExecutor(max_workers=workers) as executor:
    results = list(executor.map(reserve_once, range(workers)))

remaining = inventory.find_one({"_id": sku})["available"]
print("successful reservations:", sum(results))
print("remaining stock:", remaining)

assert sum(results) == 1
assert remaining == 0
~~~

This example touches only one document in a **dedicated test database**. It does not create Orders/Payments or test post-timeout idempotency. Passing once also does not exhaust every possible interleaving.

### 21.2. Additional Tests to Include

| Scenario | Invariant to Assert |
| --- | --- |
| 100 independent requests incrementing counter | If 100 intents are accepted, total increases by 100 |
| 50 requests buying `stock=1` | Exactly one reservation accepted |
| Two admins editing form v7 | Neither edit is silently lost |
| Response lost after commit | Retrying same `requestId` does not deduct again |
| Concurrent writes and delete/recreate | Never matches wrong generation |
| Event v8 then v7 | Projection never moves backward |
| Worker crashes between summary and checkpoint | Retry does not double-count delta |
| Inventory commits, Order insert fails | Recovery/compensation workflow runs |
| Sustained CAS failures on hot key | Bounded retries, no system stall |

Tests must count **how many intents actually succeeded**, not merely assert final stock is non-negative. When sources or read paths differ in freshness, use reads consistent with the system's guarantees.

### 21.3. Chaos and Fault Injection

The hardest bugs happen when:

~~~text
Database already committed
Client or worker crashes before persisting dedup/checkpoint
~~~

Simulate network drops, timeouts, process restarts, event retries, and leader/replica failovers within your test environment. Never inject destructive faults into production without a safe plan.

## 22. Monitoring Contention in Production

| Metric | Meaning |
| --- | --- |
| `conditional_write_attempts_total` | Total write attempts |
| `cas_conflicts_total` | Unmet conditions / version mismatches |
| `cas_retries_total` | Extra load from retries |
| `retry_exhausted_total` | Failed to complete within retry budget |
| `unknown_outcome_total` | Timeouts requiring verification/reconciliation |
| `idempotency_duplicates_total` | Already-processed `requestId`s re-submitted |
| `payload_mismatch_total` | Same `requestId` with differing payload |
| `invariant_violations_total` | Oversells, double reservations, illegal transitions |
| `write_p95_p99` | Tail latency of conditional writes / LWT |
| `hot_key_write_qps` | Single entity causing contention |
| `projection_version_lag` | Projection lag behind source |
| `compensation_pending_total` | Multi-step workflows awaiting completion |

### 22.1. Conflicts Do Not Automatically Equal an Outage

When 1 unit remains and 100 requests arrive, 99 rejected conditional writes are **correct business behavior**. Conversely, if nearly every profile edit conflicts because a background worker constantly bumps `updatedAt`, re-evaluate aggregate boundaries or version granularity.

### 22.2. Correctness Matters More Than Local Latency Optimization

CAS/LWT can be slower than unconditional writes while upholding invariants. Benchmarks must evaluate together:

~~~text
correctness and accepted-intent counts
successful throughput
p50/p95/p99
conflict/retry rates
CPU/network/storage cost
recovery behavior
~~~

A fast design that sells two orders when one unit remains **is not an optimal design**.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Read then `save(value+1)` | Loses one of two concurrent increments | Atomic increment / CAS |
| Check stock in app then write unconditionally | Oversells even if stock stays `>= 0` | Conditional decrement |
| Replace entire document to edit one field | Wipes out someone else's recent field edit | Field patch / OCC |
| Use `updatedAt` as sole version | Colliding timestamps or clock skew | Logical version / CAS |
| Retry indefinitely on condition failure | Masks conflicts or out-of-stock | Handle per business logic; bound retries |
| Immediately deduct again on timeout | Same intent can apply twice | Idempotency and outcome verification |
| Write dedup record outside transaction after update | Crash in between allows double-apply | Atomic transaction or recovery workflow |
| On v7 CAS failure, bump to v8 and write old data | Overwrites newer changes | Re-read and merge intentionally |
| Use LWT on every field | Unnecessary contention and p99 spikes | Use CAS only where invariants demand it |
| Assume CQL `BATCH` protects all invariants | Lacks desired cross-entity isolation | Respect actual engine scope |
| Redis Lua succeeds so MongoDB must be updated too | Two stores have no shared transaction | Authoritative source and saga |
| Transaction callback calls payment gateway | Retries can double-charge | Isolate external side effects + idempotency |
| Decide stock from cache | Cache may be stale | Conditional write at authoritative source |
| Projector applies stale events | Read view regresses to old state | Version gating / progress tracking |
| Delete sparse row and lose version | Stale event resurrects row | Deletion ledger / tombstone |
| Compare current value only, ignoring ABA | Misses intervening lifecycle cycle | Version / generation |
| Assert only `stock >= 0` | Still permits double reservations | Assert accepted-intent counts |
| Test only sequentially | Misses real interleavings | Concurrent integration tests |

## 24. Practice Exercises

### Exercise 1 — Two Lost Increments

`views=5`. Two requests both read 5, compute 6, and write 6.

1. Draw a timeline showing the lost update.
2. What are the actual final value and expected value?
3. What guarantee does using `$inc` change?
4. If the response is lost after commit, what can retrying the same request still cause?

### Exercise 2 — Preventing Overselling

Initial `stock = 3`; two independent requests both want to buy 2:

- Why can read-then-unconditional-write confirm both?
- Write the conditional update command for MongoDB or DynamoDB.
- Once request A succeeds, what condition fails for request B?
- Why must tests count accepted reservations instead of checking only final stock?

### Exercise 3 — Form Version 10

A and B both open profile version 10. A changes display name; B changes email.

- Design document-level CAS.
- If the two fields are independent, explain pros and cons of field-level patching.
- If both edit a multi-attribute shipping address, should fields auto-merge individually?

### Exercise 4 — Cassandra LWT

A row has `available=7, version=4`, and a request wants to deduct 3.

1. Write the CQL conditional update conditioned on the read values/version.
2. Handle `[applied] = false`.
3. Why can't you run arbitrary arithmetic updates on ordinary int columns?
4. How does a hot CAS key affect latency and retries?

### Exercise 5 — Redis `WATCH`

Two clients use `WATCH/MULTI/EXEC` on the same key:

- When does `EXEC` abort?
- What must the client do after `WatchError`?
- If `EXEC` succeeds yet the response is lost, why is `requestId` still needed?
- How does a Lua script remove the interleaving window, and does it roll back on a script error after a mutation?

### Exercise 6 — Multiple Items

A reservation must update `Inventory` and create a `Reservation`.

1. Why can two separate updates diverge?
2. When should you use a multi-item transaction?
3. If two systems share no transaction, which saga and compensating steps are needed?
4. Which steps require IDs and idempotency?

### Exercise 7 — ABA and Recreate

Status transitions `READY -> CANCELLED -> READY`. A stale client compares only `status`.

1. Why does it miss the intervening history?
2. How does `version` help?
3. If the entity is deleted and recreated under the same ID with reset version, what generation or rules are needed?

### Exercise 8 — Out-of-Order Events

Order source:

~~~text
v5 = PAID
v6 = READY_TO_SHIP
v7 = SHIPPED
~~~

The projector receives `v7` then `v6`. Design a mechanism preventing `v6` from recreating the `READY` row after `v7` deleted it. Explain why the version ledger must outlive sparse rows.

### Exercise 9 — Concurrency Testing

Design a test with 100 clients buying `stock=1` and a test with 100 requests incrementing a counter. Specify:

- Barriers or contention triggers.
- Assertions on successful intent counts.
- A retry test after a simulated timeout.
- A CAS conflict test.
- Metrics to collect to observe contention.

### Exercise 10 — Choosing the Right Mechanism

| Case | Mechanism to Analyze |
| --- | --- |
| Page view counter | Atomic increment and duplicate policy |
| Single-use voucher | Conditional write / uniqueness |
| Two admins editing price | Version / OCC |
| Transition Order PAID → SHIPPED | State machine + conditional update |
| Reserve stock + create reservation | Transaction or saga |
| CDC updating read model | Version + idempotent projector |
| Submitting payment request | Idempotency key + reconciliation |

For each case, state **source of truth, atomic boundary, conflict handling, and retry semantics**.

## 25. Safe Write Design Workflow

~~~mermaid
flowchart TD
    A["Update operation arises"] --> B["Identify invariants and source of truth"]
    B --> C{"Within one item/document?"}
    C -->|Yes| D{"Atomic operation + condition sufficient?"}
    D -->|Yes| E["Conditional atomic update"]
    D -->|No| F["Version/CAS and conflict handling"]
    C -->|No| G{"Transaction covers all items?"}
    G -->|Yes| H["Transaction + conditional writes"]
    G -->|No| I["Saga/workflow + checkpoints + compensation"]
    E --> J["Idempotency and unknown outcomes"]
    F --> J
    H --> J
    I --> J
    J --> K["Concurrent + timeout + replay tests"]
    K --> L["Monitor invariants, conflicts, retries, p95/p99"]
~~~

Before implementing a read–modify–write flow, answer:

1. **Which invariant must always hold?** Non-negativity, uniqueness, no lost edits, or valid state transitions?
2. **Who owns the authoritative facts?** Are caches/read models authoritative enough to decide?
3. **Which read fields does the computation depend on?** What happens if they change before the write?
4. **Does the database offer a suitable conditional atomic update?** At single-item, single-partition, or multi-item scope?
5. **Can this be expressed as an atomic operation instead of application-side RMW?**
6. **Should version conflicts fail back to the user or recompute?**
7. **After a timeout, can we verify whether the request applied?**
8. **If a message is redelivered, can the same intent execute twice?**
9. **Across multiple systems, how are mid-step crashes recovered?**
10. **Which invariants do integration tests assert, and which production metrics alert on violations?**

## Conclusion

**Application-side read–modify–write opens a race-condition window.** Two requests can read the same older value and write computed results without detecting each other's updates. Individual reads or writes being atomic **does not make the whole RMW sequence atomic**.

Key principles:

- **Combine condition and mutation whenever possible:** MongoDB `$inc` with filter, DynamoDB `ConditionExpression` + `UpdateExpression`, Redis atomic commands or Lua.
- **Use CAS/versions when edits depend on a viewed snapshot:** MongoDB version filters, DynamoDB conditional writes, Cassandra LWT, Redis `WATCH`.
- **Distinguish conflicts from infrastructure failures and unknown outcomes:** never retry infinitely or re-apply mutations after timeouts without verification.
- **Idempotency differs from CAS:** CAS blocks stale writes, while `requestId`/dedup stops the same intent from executing twice.
- **Single-item differs from multi-item and multi-service:** transactions have clear scopes; external payment/shipping requires workflows, compensation, and reconciliation.
- **Never rely on caches or timestamps as version authorities:** authoritative sources, business predicates, and logical versions uphold invariants.
- **Concurrency tests must count accepted intents**, rather than checking only final values or running sequential requests.

Safe NoSQL design does not mean forcing every operation into a massive transaction. It means **choosing the right atomic boundary, enforcing conditions at write time, handling conflicts transparently, preventing duplicate retries, and designing recovery paths whenever steps cannot commit together**.
