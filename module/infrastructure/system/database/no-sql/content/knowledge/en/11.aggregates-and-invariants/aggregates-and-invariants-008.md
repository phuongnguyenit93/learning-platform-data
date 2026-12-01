# Using Conditional Updates or Transactions to Protect Invariants

## 1. Invariants Must Be Protected at Write Time

In NoSQL design, we routinely group data by **business aggregates** and primary access patterns. Deciding whether to pack several fields into one document or split them across multiple items, partitions, or secondary tables affects more than performance; it dictates **the scope that can be updated atomically**.

An **invariant** is a condition that must always hold for any valid system state, even when multiple requests run concurrently or failures occur.

For example:

| Problem | Business invariant |
|---|---|
| Inventory management | `available >= 0`; never accept two orders for the same unit of stock |
| Event booking | `reserved <= capacity` |
| Single-use promo code | A code has at most one valid redemption |
| Wallet balance | Must never drop below the allowed threshold |
| Order | Never transition from `CANCELLED` back to `PAID` outside valid workflows |
| Group membership | One `userId`–`groupId` pair has at most one active membership |
| Funds transfer | Debit and credit must preserve total balance across the required scope |
| Resource limit | A tenant's concurrent tasks must not exceed its quota |

To protect invariants, merely “checking data before writing” is insufficient. You must ensure **the condition still holds at the exact moment the system accepts the mutation**.

This lesson focuses on two groups of mechanisms:

1. **Conditional updates (conditional write / compare-and-set / optimistic concurrency):** write only if current state satisfies a condition evaluated and enforced atomically within supported scope.
2. **Transactions:** group multiple read/write operations with atomicity and isolation guarantees provided by the database engine.

These two mechanisms can be combined. A transaction does not automatically solve every invariant if isolation or predicates are insufficient; a conditional write can guard one item yet cannot span rules covering multiple items.

### Learning Objectives

After this lesson, you will be able to:

- Express invariants as testable, enforceable predicates.
- Analyze why typical read–check–write flows suffer race conditions.
- Apply atomic updates, version/CAS, and conditional inserts suited to each invariant type.
- Determine when multi-record transactions are needed and what isolation level is required.
- Design conflict handling, retries, idempotency, and unknown commit resolution.
- Recognize differences across MongoDB, DynamoDB, Redis, Cassandra, and other stores.
- Choose data grouping boundaries to avoid unnecessary distributed transactions while keeping business logic sound.

## 2. Why Checking Then Writing in the Application Can Fail

Suppose a product has exactly one unit left in stock:

```json
{
  "sku": "BK-01",
  "available": 1
}
```

Two customers both order one unit. Naive code:

```text
stock = GET("inventory:BK-01")

if stock.available >= 1:
    stock.available = stock.available - 1
    PUT("inventory:BK-01", stock)
    return "Order placed successfully"
else:
    return "Out of stock"
```

Contention timeline:

| Time | Request A | Request B |
|---|---|---|
| T1 | Read `available = 1` | |
| T2 | | Read `available = 1` |
| T3 | Check `1 >= 1`, valid | |
| T4 | | Check `1 >= 1`, valid |
| T5 | Write `available = 0` | |
| T6 | | Write `available = 0` |
| Result | A reports success | B also reports success |

The database may still hold `available = 0`, yet **two orders were accepted for a single unit**. Non-negative balance in one document does not prove the invariant “confirmed orders do not exceed stock.”

This is **time-of-check to time-of-use (TOCTOU)**: the checked value is no longer trustworthy at write time.

### 2.1. Does Adding a Read After Writing Solve It?

No. If both write `0` and both read `0`, each request can still assume it succeeded. You need a state transition with an unambiguous outcome: **only one request is allowed to consume the remaining unit**.

### 2.2. Is an In-Process Application Lock Enough?

A `synchronized` block or mutex in one instance only coordinates threads inside that instance. With multiple instances/workers, or when data is mutated by another job, requests still run in parallel.

If you choose locking, you must account for **lock scope**, crash recovery, and preventing stale holders from writing after lease expiration. Atomic write mechanisms provided by the database are generally a more reliable foundation for data-bound invariants.

## 3. Simplest Level: Atomic Update on a Single Data Item

When all protected data lives in **one unit with an appropriate atomic update scope**, combine the predicate and mutation directly in the database.

### 3.1. Pseudocode

```text
result = CONDITIONAL_UPDATE(
    key = "inventory:BK-01",
    condition = current.available >= 1,
    mutation = current.available := current.available - 1
)

if result.applied:
    return "Reserved one unit of stock"
else:
    return "Insufficient stock"
```

The decisive factor is that **checking the condition and deducting stock happen as one atomic operation under the store's contract**.

If two requests compete on a single stock item with `available = 1`, at most one request can succeed when the engine enforces the condition against current state at execution time. The losing request receives condition-failed or conflict status per the API.

**Note:** some stores do not support conditional updates directly, or restrict conditions to certain fields/types. Check product documentation before relying on them.

### 3.2. Atomic Increment/Decrement Differs from Read–Modify–Write

An atomic counter increment avoids **lost updates** on the counter, yet does not enforce `available >= quantity` or handle idempotency on retried requests.

For example:

```text
INCREMENT("views:post-7", 1)
```

If atomic, two requests incrementing from 5 yield 7. Yet if one request times out after the server incremented and the client retries, the counter increments **twice for the same business event**.

Distinguish clearly:

- **Command atomicity:** the mutation applies as an indivisible unit without interleaving that breaks the contract.
- **Business condition:** the operation is valid only when stock suffices or state permits the transition.
- **Idempotency:** redelivering the same request does not repeat unintended business effects.

These three properties relate closely, yet none replaces the others.

## 4. Conditional Writes via Version: Compare-and-Set (CAS)

Many systems support updating only if a current value or version still matches. This is a form of **optimistic concurrency control**.

### 4.1. Versioning a Document

Example:

```json
{
  "_id": "cart:U42",
  "version": 7,
  "items": [
    { "sku": "BK-01", "quantity": 1 }
  ]
}
```

Both clients read version 7:

- A increases the quantity of `BK-01`.
- B adds `PN-02`.

If both overwrite the whole document unconditionally, one client's change is lost. CAS requires:

```text
UPDATE cart:U42
SET value = newValue, version = 8
ONLY IF version = 7
```

Client A succeeds and advances version to 8. When B attempts to write with `version = 7`, the store rejects it because data changed.

### 4.2. Optimistic Retry Algorithm

```text
function updateCart(cartId, command):
    for attempt from 1 to MAX_ATTEMPTS:
        current = GET(cartId)

        if current == NOT_FOUND:
            return NOT_FOUND

        next = applyBusinessCommand(current, command)
        validateLocalInvariant(next)
        next.version = current.version + 1

        applied = CAS(
            key = cartId,
            expectedVersion = current.version,
            replacement = next
        )

        if applied:
            return SUCCESS(next)

        // State changed: must re-read and recompute.
        delayWithBackoffAndJitter(attempt)

    return CONFLICT_RETRY_LATER
```

This is **pseudocode**, not a universal API across NoSQL stores.

Key rules:

1. **Never resend the stale PUT** when CAS fails; re-read current state and reapply the business intent.
2. The `command` must be defined clearly enough to replay accurately. “Add 1 unit” differs from “set quantity to 1.”
3. If the operation triggers external side effects outside the database, never repeat them arbitrarily inside retry loops.
4. Bound the retry count; high contention can cause CAS to fail repeatedly.
5. If versions can reset or wrap around, guard against the **ABA problem**: changing A → B → A can fool naive value comparisons. Monotonic versions or version tokens mitigate this per product contracts.

### 4.3. Conditional Updates on Status Instead of Version

Not every case needs a `version` field. For order status:

```text
status = "PENDING"
```

the rule can be:

```text
UPDATE order
SET status = "PAID"
ONLY IF status = "PENDING"
```

One request transitions `PENDING → PAID` validly; another trying to transition from a changed state is rejected. However, **state transitions** also require idempotency: if a prior request already moved the order to `PAID`, retrying with the same request ID must be distinguished from a conflicting new command.

### 4.4. Conditional Inserts and Uniqueness

Suppose a coupon code can be used only once. Model an item keyed by the business key:

```text
coupon-claim:CODE123 -> { userId: "U42", requestId: "R8" }
```

Create the item only if absent:

```text
PUT_IF_ABSENT("coupon-claim:CODE123", claim)
```

If the API guarantees atomic create-if-absent, only one claimant wins the key. Still, **claiming the coupon and creating the order** may touch separate records. Preventing “claim succeeded but order not created” (or vice versa) requires transactions or compensating workflows.

## 5. Product Example: MongoDB Conditional Document Updates

In MongoDB, single-document writes are atomic at the document level. Example deducting stock when sufficient:

```javascript
// MongoDB: atomic update on a single document.
const quantity = 2;

const updated = db.inventory.findOneAndUpdate(
  {
    _id: "BK-01",
    available: { $gte: quantity }
  },
  {
    $inc: { available: -quantity }
  },
  {
    returnDocument: "after"
  }
);

if (updated === null) {
  // Either insufficient stock or document does not exist.
  // Distinguish causes if required by business logic.
}
```

Here the filter checks `available >= quantity` and `$inc` mutates stock on **the same document** in one operation. Competing requests cannot overwrite based on stale reads.

Points to remember:

- Do not split `find` and `update` into two unprotected application steps.
- An atomic single-document update does not protect creating a separate `orders` document concurrently.
- If a request is retried after a timeout, `$inc` can deduct again without idempotency.
- Maintain proper indexes/identifiers for queries and verify behavior for your MongoDB server and driver versions.
- Standard multi-document updates do not implicitly give you a multi-document business transaction; use transactions when required.

### 5.1. CAS in MongoDB Using Version

```javascript
const result = db.carts.updateOne(
  {
    _id: "cart:U42",
    version: 7
  },
  {
    $set: { items: updatedItems },
    $inc: { version: 1 }
  }
);

if (result.matchedCount === 0) {
  // Stale version: re-read and resolve conflict.
}
```

This illustrates updating an existing document. `matchedCount = 0` occurs either when the document is missing or the version changed; the business layer should distinguish them if responses depend on the reason.

## 6. Product Example: DynamoDB `ConditionExpression`

DynamoDB supports conditional item writes. An `UpdateItem` request can combine a stock predicate and deduction:

```json
{
  "TableName": "Inventory",
  "Key": {
    "sku": { "S": "BK-01" }
  },
  "UpdateExpression": "SET available = available - :qty",
  "ConditionExpression": "attribute_exists(sku) AND available >= :qty",
  "ExpressionAttributeValues": {
    ":qty": { "N": "2" }
  },
  "ReturnValues": "UPDATED_NEW"
}
```

This is an **illustrative request template**. Real code must align key names, SDK calls, IAM permissions, numeric types, and responses with the actual table schema and API. If the condition fails, DynamoDB returns `ConditionalCheckFailedException` without modifying the item.

Significance:

- Predicate and item mutation execute in one operation.
- Clients distinguish **condition failed** from infrastructure errors.
- No read-before-PUT overwrite using stale values.
- Deducting two units still requires idempotency across retries.

### 6.1. Conditional Put for Single-Use Codes

```json
{
  "TableName": "CouponClaims",
  "Item": {
    "couponCode": { "S": "CODE123" },
    "userId": { "S": "U42" },
    "requestId": { "S": "R8" }
  },
  "ConditionExpression": "attribute_not_exists(couponCode)"
}
```

When `couponCode` is the example table's partition key, create-if-absent enforces a single claim item per key. Always verify composite keys and uniqueness scope in your real schema; do not assume this condition automatically forbids duplicates on arbitrary non-key attributes.

### 6.2. Multi-Item Transactions in DynamoDB

When placing an order must **simultaneously**:

1. Deduct stock in `Inventory`.
2. Insert a new order item in `Orders`.
3. Record an unseen request ID in `RequestLedger`.

Consider `TransactWriteItems` with appropriate conditional writes. Every item in the transaction needs an explicit key, and the API imposes limits on scope, action count, payload size, concurrency, and regions.

**A transactional write must express the invariant directly**: if stock is insufficient, order creation must abort. Do not rely on transactions alone to handle repeated requests; enforce business keys/request tokens/idempotency per your service contract.

In multi-region / global replication setups, evaluate transaction guarantees and cross-region visibility separately. Never infer “global instant updates” from “ACID transaction” in one scope.

## 7. Product Example: Redis `WATCH` and Atomic Operations

Redis offers several concurrency mechanisms, though they behave differently from document stores.

### 7.1. `WATCH`/`MULTI`/`EXEC`

When logic depends on a read value:

```text
WATCH stock:BK-01
GET stock:BK-01
# Client checks stock and computes new value.
MULTI
SET stock:BK-01 0
EXEC
```

This illustrates the **concept**, assuming the client read stock = 1 and wants to subtract 1. If another client modifies the key before `EXEC`, the watched transaction aborts; the client must detect this and retry after re-reading.

Keep in mind:

- `MULTI/EXEC` and `WATCH` follow Redis-specific semantics, distinct from SQL-isolated transactions.
- Redis `EXEC` does not provide universal rollback like relational transactions: a runtime error on one command after execution starts does not automatically undo earlier commands.
- In Redis Cluster, multi-key operations must respect hash-slot/API constraints.
- Evaluate replication, persistence, and failover separately if critical state must not be lost.

### 7.2. Atomically Executed Scripts

A “read – check – deduct” sequence can execute in a Redis Lua script:

```lua
-- Redis Lua: check stock and decrement a key atomically.
local key = KEYS[1]
local qty = tonumber(ARGV[1])
local available = tonumber(redis.call("GET", key))

if not available then
  return {err = "STOCK_NOT_FOUND"}
end

if not qty or qty <= 0 then
  return {err = "INVALID_QUANTITY"}
end

if available < qty then
  return 0
end

redis.call("DECRBY", key, qty)
return 1
```

Given a single Redis server's script execution semantics, the script fuses checking and decrementing without interleaving commands on that server. However:

- Design logic so no command can error after partial mutations have already run.
- Retries after timeouts can still deduct twice without request-ID protection.
- Under clustering, keys/scripts must obey partitioning rules.
- Crash/failover durability cannot be inferred solely from atomic script execution.

## 8. Product Example: Cassandra Conditional Updates and LWT

Apache Cassandra supports conditional operations via **lightweight transactions (LWT)** backed by consensus within supported scope. Example using versioning:

```sql
-- Cassandra CQL, version modeling example.
UPDATE inventory_by_sku
SET available = 8,
    version = 12
WHERE sku = 'BK-01'
IF version = 11;
```

Suppose the application read `available = 10`, `version = 11`, subtracted 2, and computed 8. `IF version = 11` prevents overwriting if another operation changed `version`.

Key points:

- `available = 8` must be computed from the freshly read state and written only while `version` still matches.
- When the condition fails, the LWT response returns `[applied] = false` per API; the client must handle the conflict.
- LWT incurs different coordination costs than regular updates; measure latency and throughput.
- Cassandra's partition key layout heavily affects operation scope and performance.
- A conditional LWT does not automatically create an RDBMS-like multi-partition ACID transaction.
- CQL `BATCH` is not a universal fix for multi-partition invariants; verify logged/unlogged batch semantics and atomicity guarantees in documentation for your exact case.

Never port MongoDB/DynamoDB condition patterns verbatim to Cassandra: APIs, predicate capabilities, consistency levels, and limits differ significantly.

## 9. When Are Multi-Record Transactions Needed?

When an invariant spans **multiple separately stored entities**, a conditional write guarding a single record may not suffice.

Order example:

```text
Inventory("BK-01").available = 1
Orders does not have O-1007
```

A user orders one item. Workflow:

1. Deduct inventory.
2. Create order.
3. Record ledger/idempotency.

If each step commits independently:

- Inventory deduction succeeds, order insert fails → stock decreased with no order.
- Order inserted first, inventory deduction fails → order accepted without stock.
- Client times out and retries → may create two orders or deduct twice.

If the business requires **all three to succeed or fail together**, you need a **multi-item transaction** of sufficient scope, or an alternative business design with explicit intermediate states and compensation.

### 9.1. Define Business Boundaries Before Database Boundaries

For stock holds, specify:

> A hold request carries a unique request ID. When reported as succeeded, stock has been decremented by the exact requested quantity and a matching reservation/order record exists. When unsuccessful, no business change is recognized.

Only then examine:

- Do the items sit in the same document/aggregate?
- Does the database support transactions across the involved items/collections/tables/partitions?
- Are there scale, timeout, or cross-region constraints?
- Does isolation protect the checked conditions?
- How do drivers/services report commit outcomes and retries?

### 9.2. MongoDB Multi-Document Transaction Example

MongoDB supports multi-document transactions with compatible deployments and drivers. Conceptual pseudocode:

```javascript
await session.withTransaction(async () => {
  const inventoryResult = await inventory.updateOne(
    {
      _id: "BK-01",
      available: { $gte: 1 }
    },
    {
      $inc: { available: -1 }
    },
    { session }
  );

  if (inventoryResult.modifiedCount !== 1) {
    throw new Error("OUT_OF_STOCK");
  }

  await orders.insertOne(
    {
      _id: "O-1007",        // Stable ID across retries
      sku: "BK-01",
      quantity: 1,
      status: "RESERVED"
    },
    { session }
  );
});
```

This is illustrative, not a complete production endpoint. Production requires:

- Stable order ID / idempotency key and unique indexes.
- Transaction retries and handling unknown commit outcomes.
- Remembering `withTransaction`'s callback may re-run when the driver retries transient errors.
- Never executing external side effects inside the callback.
- Checking deployment, configuration, and version prerequisites for transactions.
- Separate concurrency controls for invariants like “a user may have at most 3 active held orders.”

### 9.3. Recognize That Transactions Can Create Conflicts

Transactions touching many items increase contention, round trips, resource lock durations, and conflict rates. Avoid long transactions caused by network API calls, large file processing, or analytical scans.

If two components do not require mutual atomicity, splitting them into independent units is often better. If a strict invariant must hold across them, splitting purely for latency must be paired with another protocol preserving correctness.

## 10. Write Skew Can Still Happen Inside Transactions

A common misconception:

> “Putting both checks and writes inside a transaction protects every invariant.”

That depends on **isolation** and the operation shape. Suppose doctors `A` and `B` are on call. Rule: **at least one doctor must stay on call**.

Initial state:

```text
A.onCall = true
B.onCall = true
```

Two transactions:

| Time | T1: A requests off-call | T2: B requests off-call |
|---|---|---|
| T1 | Reads A+B, sees 2 on call | |
| T2 | | Reads A+B, sees 2 on call |
| T3 | Updates A.onCall = false | |
| T4 | | Updates B.onCall = false |
| T5 | Commit | Commit |
| Result | Zero doctors on call | Invariant broken |

Because the two transactions write **two distinct items**, a write-write conflict does not necessarily trigger. Some snapshot isolation implementations permit this outcome unless shared read conditions are guarded.

Solutions:

- True **serializable isolation**, if offered and suitable, paired with retry logic on transaction aborts.
- Locking or conditionally updating **a shared representative record** (such as `onCallCount` or `shiftVersion`) so both transactions contend on the same item.
- Designing the model so the rule is enforced by a single atomic update.
- Serializing all mutations for the same shift through a guaranteed mechanism (with crash recovery).
- Using constraints/transactions matching the database's exact specification.

**Atomicity differs from serializability.** A committed transaction does not automatically guarantee that conditions checked at the start still held at commit time.

## 11. Designing Data Groups to Protect Invariants in the Smallest Scope

A useful rule is **grouping fields that must change together**, within the size, query, and concurrency limits of the store.

### 11.1. One Document Holding Counters and Version

Example:

```json
{
  "_id": "quota:tenant17",
  "limit": 10,
  "used": 7,
  "version": 21
}
```

If the invariant `0 <= used <= limit` involves only this document, an atomic conditional update on the document suffices:

```text
IF used < limit:
    used := used + 1
```

If `limit` and `used` are split into two separate places, you must handle an admin lowering `limit` concurrently with a worker incrementing `used`.

### 11.2. Embedding Is Not Always Better

Suppose you put every order and all inventory into one document for atomicity. As data grows, the document can:

- Hit size limits.
- Become a hotspot under concurrent updates.
- Transfer/rewrite excessive data per operation.
- Struggle to serve single-order queries cleanly.

An “everything in one document” approach can protect one invariant while destroying performance or scalability.

### 11.3. Splitting Groups by Consistency Ownership

Aggregates might be structured as:

```text
Aggregate: InventoryItem(sku)
  - available
  - reserved
  - version
  Invariant: available >= 0, reserved >= 0

Aggregate: Order(orderId)
  - status
  - items
  - requestId
  Invariant: valid state transitions
```

If ordering requires updating both aggregates, that is a **cross-aggregate invariant**. Two options exist:

1. Use a transaction of suitable scope.
2. Define a multi-step reservation/confirmation flow with `PENDING/RESERVED/CONFIRMED/EXPIRED` states, deadlines, compensation, and idempotency.

Option 2 is a **business** choice, not a technical trick that magically keeps strong-transaction semantics. Define clearly when the user is told the order succeeded.

## 12. State Machines Make Write Conditions Meaningful

Invariants often take the form of **valid state transitions**:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RESERVED: sufficient stock
    PENDING --> CANCELLED: cancel
    RESERVED --> CONFIRMED: payment succeeded
    RESERVED --> EXPIRED: expired
    RESERVED --> CANCELLED: cancel
    CONFIRMED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

Here there is **no** direct `CANCELLED → CONFIRMED` transition. Within an item, a conditional update expresses:

```text
SET status = "CONFIRMED"
ONLY IF status = "RESERVED" AND requestId = expectedRequestId
```

Replacing status via an unconditional `PUT` lets a late old request overwrite newer state and “resurrect” a cancelled order.

### 12.1. Compare Intent, Not Just Value

If `confirmReservation(R8)` arrives again:

- If reservation is `RESERVED` and tied to `R8`, transition to `CONFIRMED`.
- If already `CONFIRMED` by **`R8` itself**, return the recorded success outcome.
- If already `CANCELLED` or `EXPIRED`, reject per business rules.
- If already `CONFIRMED` by a different request, report a conflict rather than treating every `CONFIRMED` state as this request's success.

That is why business keys / request IDs must accompany state and transaction logic.

## 13. Handling Condition Errors, Conflicts, and Retries Properly

### 13.1. Three Distinct Outcomes to Separate

| Outcome | Meaning | Handling direction |
|---|---|---|
| **Applied / committed** | Change confirmed per contract | Return success; store idempotency outcome |
| **Condition failed / conflict** | Current state failed condition or changed | Re-read and return conflict, out-of-stock, expired, or retry computation |
| **Unknown / timeout / transient failure** | Client does not know if transaction committed | Never retry blindly; reconcile by request ID or use idempotent retry |

A failed business condition is not an infrastructure error. Out-of-stock should be returned as a clear business outcome, not retried infinitely until something succeeds.

### 13.2. Safe Retries

A sound retry policy includes:

1. Retrying only errors documented by the store as retryable.
2. Using **exponential backoff** and jitter to avoid slamming hot items simultaneously.
3. Bounding attempt counts and total retry duration.
4. Re-reading state and re-evaluating invariants after CAS conflicts.
5. Using a stable request ID to resolve timeouts after commits.
6. Never reusing stale payloads after business conditions changed.
7. Returning an explicit status when outcomes cannot be confirmed within request bounds.

### 13.3. Unknown Commit Outcomes

Scenario:

```mermaid
sequenceDiagram
    participant C as Client
    participant D as Database
    C->>D: Transaction(requestId=R8)
    D->>D: Commit succeeded
    D--xC: Response lost
    C->>D: Read by requestId R8
    D-->>C: Outcome already exists
    C->>C: Return stored outcome
```

If reading by request ID guarantees observing the committed outcome, the client avoids repeating side effects. If reads hit lagging replicas, choose an appropriate consistency/read path and reconciliation mechanism. Never assume every database read immediately observes fresh writes across all regions.

### 13.4. Atomicity Does Not Equal Exactly-Once

Business-level “exactly-once” typically requires idempotency keys, deduplication, transactions, or ledgers plus recovery rules. A database may execute a command atomically while the network causes the client to resend it. Design from the viewpoint of **a single business request**, not a single API call.

## 14. Mutating Data Across Multiple Systems: Transactions Do Not Span Arbitrarily

An order flow may require:

- Deducting inventory in a NoSQL database.
- Creating the order.
- Charging via a payment gateway.
- Publishing `OrderPlaced` to a broker.
- Sending an email.

Even when a database supports multi-item transactions, it does not automatically cover gateways, brokers, or email.

### 14.1. Dual Writes Can Diverge

```text
Database commit succeeded -> event publish failed
or
Event publish succeeded -> database commit failed
```

You need a mechanism to reconcile discrepancies; naive retries can emit the event twice.

### 14.2. Transactional Outbox (When Supported)

When data mutations and an outbox record are written **in the same transaction**:

```mermaid
flowchart LR
    A["Business request"] --> B["DB Transaction"]
    B --> C["Update inventory/order"]
    B --> D["Write outbox event"]
    D --> E["Worker emits event post-commit"]
    E --> F["Consumer processes idempotently"]
```

A worker reads the outbox and publishes events. Because events may be redelivered after lost ACKs, consumers still need deduplication and business event IDs. When the datastore does not support updating source state and an outbox atomically together, choose alternatives such as event sourcing, CDC with suitable guarantees, or sagas with reconciliation.

### 14.3. Sagas and Compensation

A multi-step workflow can define states:

```text
PENDING_ORDER
 -> INVENTORY_RESERVED
 -> PAYMENT_AUTHORIZED
 -> ORDER_CONFIRMED
```

If payment fails, the system releases the reservation. Yet **compensation is not an atomic rollback**: temporary state is visible for a window, and compensating actions can fail or retry. Define deadlines, TTLs, idempotency, and crash recovery.

## 15. Choosing Between Conditional Updates and Transactions

| Scenario | Mechanism to consider | Why |
|---|---|---|
| Decrement a counter/stock on one item conditionally | Conditional atomic update | Condition and mutation share one item's scope |
| Edit a pre-read document avoiding concurrent overwrites | Version/CAS | Optimistic conflict detection |
| Create a unique claim ID | Conditional put or unique constraint | Enforces uniqueness at write time |
| Create order and deduct inventory in two items all-or-nothing | Multi-item transaction | Keeps both mutations atomic |
| Two transactions write separate records based on shared aggregate check | Serializable or serialization/guard record | Snapshot transactions can suffer write skew |
| Update data and send email | Data transaction + outbox/workflow | Email sits outside DB transactions |
| Import millions of items resumable after failure | Checkpointed/idempotent batches | Huge transactions hit limits; design recovery |
| High contention on a hot record | Reduce contention, shard state if invariant permits | Continuous CAS retries may stall |
| Cross-region synchronization | Check product consistency and conflict policies | Single-region transactions do not imply global instant state |

These are guiding options. Never assume one product supports all mechanisms across the same scope, isolation, or cost.

### 15.1. Decision Flow

```mermaid
flowchart TD
    A["State invariant"] --> B{"Does invariant fit in one item?"}
    B -->|Yes| C{"Suitable atomic conditional update available?"}
    C -->|Yes| D["Use conditional update/CAS"]
    C -->|No| E["Reshape model or use engine transaction"]
    B -->|No| F{"Transaction covers scope and isolation?"}
    F -->|Yes| G["Use transaction with predicates and idempotency"]
    F -->|No| H["Design stateful workflow, compensation, and reconciliation"]
    D --> I["Test concurrency and commit errors"]
    E --> I
    G --> I
    H --> I
```

## 16. Performance and Operational Risks

### 16.1. CAS Does Not Eliminate Hot Items

When thousands of clients update the same key simultaneously, CAS triggers repeated re-reads, condition failures, and retries. p99 latency spikes even while the invariant holds.

Options to consider:

- Per-key sequential update queues if business semantics allow.
- Batching operations or reducing mutation frequency.
- Sharding state **only when** the invariant remains enforceable afterward.
- Using a representative counter/ledger updated conditionally within a transaction.
- Rate limiting and client-side backoff.

Never blindly shard a balance requiring immediate accuracy: splitting across shards can break single-update enforcement of `sum(shards) <= limit`.

### 16.2. Multi-Item Transactions Have Overhead

Costs appear in:

- Read/write coordination and commit confirmation time.
- Locks, contention, or conflicts.
- Limits on item count, payload size, timeouts, and geographic scope.
- CPU, I/O, network, or capacity-unit consumption.
- Retrying entire transactions.
- Operation restrictions inside transactions or long-running transactions.

Do not “wrap everything in a big transaction” just to feel safe. Choose **the smallest scope that still protects the defined invariant**.

### 16.3. Indexes and Replicas Have Consistency Requirements Too

If an order has multiple representations:

```text
orders_by_id
orders_by_customer
orders_by_status
```

updating `status` may require updating multiple access paths. Duplicating queries into secondary tables speeds reads, yet adds **write amplification** and risk of out-of-sync copies.

If all copies must update atomically, check transaction support. If eventual consistency is acceptable, design event consumption, idempotency, projection rebuilds, and acceptable lag. Never quietly treat a secondary table as an independent source of truth.

## 17. Measuring and Verifying Invariants

### 17.1. Concurrency Tests Expose Hidden Bugs

Sequential tests alone:

```text
reserve(1)
reserve(1)
```

do not prove safety. Test **many concurrent requests** when stock = 1—both with the same request ID and distinct request IDs—to confirm the system admits the exact valid count.

Valuable verification scenarios:

| Scenario | What to observe |
|---|---|
| 100 requests competing for 1 unit of stock | At most one valid reservation |
| Two clients editing the same cart version | One CAS wins; the other handles conflict/retry properly |
| Two transactions altering a shared aggregate invariant | No write skew producing invalid state |
| Timeout after commit | Retrying by request ID creates no duplicate side effects |
| Crash mid-way across multi-item updates | No partial invariant-breaking commit if all-or-nothing required |
| Event publish failure after DB commit | Event is redelivered or reconciled |
| Replica lag / cross-region reads | App respects chosen read consistency guarantees |
| Hot item under peak traffic | Conflicts, retries, and latency remain within targets |

### 17.2. Monitor Both Correctness and Performance

Metrics to track:

- Ratio of conditional writes **applied / condition failed**.
- Conflict retries and requests exhausting retry budgets.
- Transaction commits/aborts, deadlocks, throttling, and timeouts.
- p95/p99 latency by operation, key, or tenant.
- Requests sharing a business key and duplicate rate.
- Invariant-violating records caught by reconciliation jobs.
- Lag between source datastore and external projections/events.
- Capacity consumption and hotspots.

Do not look solely at transaction success rate. If operations are “correct” yet 95% of requests have to retry, the design may fail performance SLAs.

## 18. Scenario Exercises

### Exercise 1 — Choosing an Atomic Update

Store contains:

```json
{
  "sku": "P-7",
  "available": 3
}
```

Two requests order 2 units each concurrently.

**Question:** why can read–check–PUT cause overselling? Write pseudocode for an invariant-safe conditional update.

**Hint:**

```text
CONDITIONAL_UPDATE(
  key = "P-7",
  condition = available >= 2,
  mutation = available := available - 2
)
```

Expected outcome: one request succeeds, the other fails the condition. Still distinguish retries carrying the same request ID.

### Exercise 2 — Lost Update on a Cart

Clients A and B both read cart version 10. A increases `BK-01` quantity; B adds `PN-02`. Both intend to save the whole document.

**Task:** describe versioned CAS and the losing client's handling flow.

**Hint:** one client updates conditionally on `version=10` and increments to `11`. The other receives a conflict, reads cart version 11, and **reapplies its business intent** before attempting `version=11`; never overwrite with the stale cart.

### Exercise 3 — Wrong Even Inside a Transaction

Staff accounts A and B are both on call. Either may go off call if at least one remains on call. Two concurrent transactions read the count of on-call staff and update their own record.

**Question:** what condition allows both to commit? How do you protect the invariant?

**Hint:** snapshot isolation can miss write skew when two transactions modify two distinct records. Use serializability/serialization or a guard record/constraint forcing both transactions to contend in the right scope.

### Exercise 4 — Claiming a Coupon and Creating an Order

A coupon can be used once. The system stores `CouponClaims` and `Orders` as two items.

**Task:** design how to guarantee that if an order is created, the coupon claim is also recorded, and repeated requests do not create a second order.

**Hint:** use a multi-item transaction of sufficient scope with business-key create-if-absent, a stable order ID, an idempotency record, and unknown-commit resolution. If the engine lacks matching transactions, use a stateful/compensation workflow—never pretend two separate writes are atomic.

### Exercise 5 — Testing Retries

Request `R8` deducts 1 unit of stock and commits, then the server drops the connection before sending the response.

**Question:** if the client retries the same `$inc: -1`, what happens? What design prevents deducting twice?

**Hint:** atomic decrement protects single execution, not business deduplication across retries. Record a ledger/idempotency key in the same transaction or use an engine-appropriate atomic check-and-apply mechanism.

## 19. Official Documentation and Verification Questions

Specific APIs evolve across versions, SDKs, topologies, and service tiers. When enforcing invariants, read the exact product docs on **atomicity, conditions, transactions, isolation, retries, idempotency, replication, and failure handling**.

- [MongoDB Manual](https://www.mongodb.com/docs/manual/) — single-document atomicity, `findOneAndUpdate`, multi-document transactions, retryable writes.
- [Amazon DynamoDB Developer Guide](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html) — conditional writes, `UpdateItem`, `TransactWriteItems`, capacity and consistency.
- [Redis Documentation](https://redis.io/docs/latest/) — `WATCH`/`MULTI`/`EXEC`, scripting, atomic commands, persistence and cluster.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — CQL conditional updates, lightweight transactions, consistency and batch semantics.
- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/) — transactions, constraints, and concurrency when invariants span multiple nodes/relationships.

When reading docs, always ask: does that guarantee apply to **one item, one document, one partition, multiple items, multiple regions, or multiple services**? Which limits or config modes change the answer?

## 20. Conclusion

**Invariants are protected by write mechanisms, not by prior check queries.** When conditions and mutations share an atomic boundary, conditional updates or CAS prevent lost updates, overselling, and stale overwrites. When invariants span multiple records, use transactions with sufficient scope and isolation, or a well-defined stateful workflow with idempotency, compensation, and reconciliation.

Even transactions are not enough if the application ignores write skew, mishandles unknown commits, or places external side effects inside retryable callbacks. What decides correctness is whether **after concurrent operations, network faults, and retries, business state still satisfies every promised condition**.

Therefore, follow the sequence **state the invariant → identify the responsible data group → choose conditional writes or transactions → define retries/idempotency → test contention and failures**. That is how you turn a NoSQL data design into a system that stays correct in real-world operation.
