# Placing Constraints in the Database, Application Service, or Both

In NoSQL databases, **data grouping** is often driven by critical read and write paths: an order may hold all its line items in one document while inventory lives in another; session state may sit in a key–value store while payment outcomes reside in an independent service. How data is grouped directly shapes the question: **which invariants can be protected by a single atomic operation, and which require multi-component coordination?**

For example, an e-commerce system has these requirements:

- Every line item's quantity must be positive.
- An order's total must match its finalized amounts.
- A single payment request must never create two logical transactions.
- Allocated inventory must not exceed available stock.
- A cancelled order must never transition back to paid.
- If reserving stock succeeds while the payment system fails, data must reach a defined, recoverable state.

These are different kinds of **invariants**. A schema validator can reject negative quantities; a unique index can protect uniqueness; a conditional update can prevent inventory races; and a cross-service workflow requires idempotency, reliable events, intermediate states, and compensation. No single constraint mechanism solves all of them.

**Goal of this lesson:** classify invariants, define the update boundary of a data group, choose whether to place constraints in the database, the domain/application service, or both, and verify correctness under concurrent load and failures.

> Examples using MongoDB, DynamoDB, Cassandra, HBase, and Redis illustrate guarantee scopes. Versions, configurations, consistency settings, and transaction limits vary across products; code snippets are not complete production applications.

## 1. What Is an Invariant and Why Must Its Scope Be Specified?

A **data invariant** is a predicate that must hold across all states the system accepts as valid. For example:

~~~text
OrderLine.quantity > 0
Inventory.available >= 0
Inventory.reserved >= 0
Promotion.startsAt < Promotion.endsAt
Order.status == CONFIRMED => Order.confirmedAt != null
(tenantId, externalOrderId) identifies at most one logical order
~~~

Yet short statements can still omit conditions. For instance, “non-negative stock” does not state **which warehouse**, **which SKU**, how held units are counted, or **after which operation** the check must hold.

A more explicit statement:

> For each `(warehouseId, sku)` pair, after every acknowledged successful `reserve` command, `available` must be non-negative. Two competing `reserve` commands on the same state must be decided atomically, and retrying the same `operationId` must not deduct `available` a second time.

Expressed this way, we uncover **three distinct constraints**: a non-negative bound, an atomic update under contention, and retry idempotency.

### 1.1. Categories of Invariants

| Type | Example | Typical enforcement point |
| --- | --- | --- |
| Shape and type | A booking must have timestamp `checkIn` and `checkOut` | DTO/domain, document validator |
| Single-value | Quantity is an integer from 1 to 10 | API/domain, and validator if available |
| Cross-field relation | `checkIn` before `checkOut`, `CONFIRMED` requires `confirmedAt` | Domain and DB validation expressions where supported |
| Cross-record uniqueness | Order ID per tenant must not duplicate | Unique index or atomic conditional create |
| Prior-state-dependent update | Do not reserve beyond `available` | Atomic conditional update |
| State transition | Only `PENDING` may confirm | State machine and conditional update on state/version |
| Multi-object | Order and inventory must progress consistently | Transaction or coordination protocol |
| Multi-service | Payment and order must reconcile | Saga, idempotency, outbox, reconciliation |
| Authorization | Only authorized tenant admins may edit | Application/auth; database can help restrict access paths |

Distinguish **checking whether a final state is valid** from **guarding a transition from an old state to a new state**. An order with `CONFIRMED` status and a valid `confirmedAt` timestamp could still result from an illegal transition out of `CANCELLED`. A schema sees only the final state, not necessarily the history or caller permissions.

## 2. Why Application-Only Validation Is Not Enough

Suppose inventory has one unit left and two purchase requests arrive simultaneously:

~~~text
Time          Request A                  Request B
------------------------------------------------------------
T1            Read available = 1
T2                                       Read available = 1
T3            Check >= 1: true
T4                                       Check >= 1: true
T5            Write available = 0
T6                                       Write available = 0
T7            Return booking success     Return booking success
~~~

The final value of `available` is 0—non-negative—yet **two orders were both told they succeeded for a single unit**. This is a **time-of-check to time-of-use (TOCTOU)** bug: reading and checking are not atomic with the write.

To protect allocation decisions, combine the condition and the update at the authoritative store in **a single atomic operation**.

MongoDB example:

~~~javascript
const result = db.inventory.updateOne(
  {
    warehouseId: "WH-A",
    sku: "BOOK-01",
    available: { $gte: 1 }
  },
  { $inc: { available: -1, reserved: 1 } }
);

if (result.matchedCount === 1) {
  // Reserved one unit against the current state.
} else {
  // No matching record or insufficient stock.
}
~~~

MongoDB guarantees atomicity for updating **a single document**. Two concurrent requests cannot both satisfy `available >= 1` on the same document once one operation has decremented `available`.

However, this snippet **does not cover the full checkout**:

- It has not created the order.
- It has not recorded that an `operationId` was processed, so a retry can deduct again.
- It has not handled payment.
- It has not handled the case where the database committed but the API missed the ACK.

This is a key example of **invariant boundaries**: correctness in one document does not imply correctness across all services.

### 2.1. Race Conditions in Uniqueness Checks

A common anti-pattern:

~~~text
if (!orderExists(tenantId, externalOrderId)) {
    createOrder(...);
}
~~~

Two workers can both observe no existing order and both insert. When the business requires uniqueness, you need a constraint enforced by the database under concurrency, such as a **unique index** or **atomic conditional put/insert-if-not-exists**, depending on the engine.

Application pre-checks are still useful for early feedback, but they cannot replace an atomic barrier at the write point.

## 3. Placing Constraints in the Database

The database is the final layer capable of blocking bad state when multiple write paths exist: APIs, background workers, batch imports, consumers, or admin operations. However, **NoSQL has no universal constraint system**; many engines lack full relational SQL `CHECK`, `FOREIGN KEY`, and broad transactions.

### 3.1. Schema/Document Validation

An order document might be required to:

- Contain `orderId`, `tenantId`, `status`, `items`, and `totalMinor`.
- Have `status` in `PENDING`, `CONFIRMED`, `CANCELLED`.
- Have `items` as a non-empty array.
- Have each item include `sku` and a positive `quantity`.
- Have `totalMinor` as a non-negative integer.

MongoDB example:

~~~javascript
db.createCollection("orders", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["orderId", "tenantId", "status", "items", "totalMinor"],
      properties: {
        orderId: { bsonType: "string", minLength: 1 },
        tenantId: { bsonType: "string", minLength: 1 },
        status: { enum: ["PENDING", "CONFIRMED", "CANCELLED"] },
        items: {
          bsonType: "array",
          minItems: 1,
          items: {
            bsonType: "object",
            required: ["sku", "quantity"],
            properties: {
              sku: { bsonType: "string", minLength: 1 },
              quantity: { bsonType: "int", minimum: 1 }
            }
          }
        },
        totalMinor: { bsonType: "long", minimum: 0 },
        confirmedAt: { bsonType: "date" }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});
~~~

MongoDB uses **BSON** types. Int32, Int64, Decimal128, and string are distinct types. Driver serialization must align with the validator; a JSON API receiving the number `1` does not guarantee the driver writes BSON `int` rather than `long`.

Some engines support cross-field expressions within the same document, such as `startsAt` before `endsAt` or `status == CONFIRMED` requiring `confirmedAt`. Even so, **schema validators cannot see other documents**, caller permissions, or payment provider call results.

Valid structure also **does not guarantee the total was calculated accurately** if pricing and policies live in another service.

### 3.2. Unique Indexes or Conditional Creation

Suppose partner-supplied order IDs must be unique **within each tenant**:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, externalOrderId: 1 },
  { unique: true }
);
~~~

This constraint protects the two-field combination. Before applying it, clarify:

- Can `externalOrderId` be missing or null?
- Is the ID case-sensitive?
- Does uniqueness apply only to active orders or all history?
- If the collection is sharded, does the shard key support enforcing uniqueness across the desired scope?
- Does legacy data contain duplicates preventing index creation?

If an insert is rejected as a duplicate, the application should not merely return a raw technical error. For an **idempotency key with the same payload**, return the existing outcome; for **the same key with a different payload**, usually report a conflict.

### 3.3. Conditional Updates and Compare-and-Swap

When an operation is valid only from a specific prior version or status, filter on **the current value in the database**.

~~~javascript
const result = db.orders.updateOne(
  {
    orderId: "O-101",
    status: "PENDING",
    version: 7
  },
  {
    $set: { status: "CONFIRMED", confirmedAt: new Date() },
    $inc: { version: 1 }
  }
);

if (result.matchedCount === 1) {
  // State transition succeeded.
} else {
  // Missing document or status/version already changed.
}
~~~

The **domain layer** defines the `PENDING -> CONFIRMED` rule. The **database** blocks a stale worker from updating after state has changed. This illustrates using **both** layers for their proper responsibilities.

### 3.4. Transactions When Multiple Items Must Change

Sometimes a single business action requires:

~~~text
Transaction:
  1. Create order in RESERVED status.
  2. Decrement available, increment reserved on inventory.
  3. Record applied idempotency entry.
  Commit all or commit nothing.
~~~

If all items fall within a scope where the database supports **multi-document/multi-item transactions**, you can use an appropriate transaction. Still verify:

- Limits on item count, payload size, duration, or data regions.
- Guaranteed consistency and isolation semantics.
- Latency/throughput overhead under contention.
- How the app handles conflicts, aborts, retries, and unknown commits.
- Whether it works under your exact replication, sharding, and version setup.

You cannot put an external call to a **payment provider** inside a MongoDB or DynamoDB transaction and assume ACID guarantees across all systems.

### 3.5. Do Not Equate Batches with Transactions

A batch operation may send multiple commands to reduce round trips or provide narrow guarantees. In Cassandra, **`BATCH` is not a general SQL transaction guaranteeing isolation across arbitrary partitions**. HBase provides row-level atomicity for appropriate operations, not SQL-style multi-row transactions by default. Read the engine's exact contract before relying on batches for invariants.

## 4. Placing Validation in the Application/Domain Service

The application layer understands concepts that database validators struggle to express:

- Who is authorized to cancel an order?
- Which price is the locked-in price for billing?
- Is a requested state transition valid in the workflow?
- Is the customer eligible for this promotion code?
- When an external service fails, what should the API return?

Application validation helps **catch errors early, return clear messages, and centralize business rules**. Correctness under concurrency still requires enforcement at the write point.

### 4.1. Java Example: Invariants of an Aggregate

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

enum OrderStatus { PENDING, CONFIRMED, CANCELLED }

record OrderLine(String sku, int quantity, long unitPriceMinor) {
    OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity <= 0 || unitPriceMinor < 0) {
            throw new IllegalArgumentException("invalid quantity or price");
        }
    }

    long subtotalMinor() {
        return Math.multiplyExact(quantity, unitPriceMinor);
    }
}

final class Order {
    private OrderStatus status = OrderStatus.PENDING;
    private Instant confirmedAt;
    private final List<OrderLine> lines;
    private final long totalMinor;

    Order(List<OrderLine> lines, long totalMinor) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("order is empty");
        }
        this.lines = List.copyOf(lines);
        long computed = 0;
        for (OrderLine line : this.lines) {
            computed = Math.addExact(computed, line.subtotalMinor());
        }
        if (computed != totalMinor) {
            throw new IllegalArgumentException("total mismatch");
        }
        this.totalMinor = totalMinor;
    }

    void confirm(Instant now) {
        Objects.requireNonNull(now, "now");
        if (status != OrderStatus.PENDING) {
            throw new IllegalStateException("invalid transition");
        }
        status = OrderStatus.CONFIRMED;
        confirmedAt = now;
    }
}
~~~

This is a simplified order example, omitting taxes, shipping, discounts, and currency handling. In production, define currency units, rounding, captured price snapshots, and order-modification rules. **Never recalculate historical order amounts from current catalog prices.**

The `Order` class protects object state within a single process. Yet if two services load the same `PENDING` order and both call `confirm`, a **version/status conditional update** is still required so both concurrent operations cannot be confirmed.

### 4.2. Authorization Is a Different Responsibility from Schema

An application might check:

~~~text
principal = authenticate(request)
assert principal.canManage(tenantId)
order = orderRepository.load(orderId, tenantId)
order.confirm(serverTime)
orderRepository.saveWhenVersionMatches(order)
~~~

In multi-tenant designs, include `tenantId` in read/write filters where appropriate, yet **a partition key containing `tenantId` does not perform authorization by itself**. Tokens, roles, ownership, and access policies still require an authoritative enforcement point.

### 4.3. PATCH Updates Must Validate Merged State

Current document:

~~~json
{
  "startsAt": "2026-11-14T09:00:00Z",
  "endsAt": "2026-11-14T10:00:00Z"
}
~~~

PATCH:

~~~json
{ "startsAt": "2026-11-14T11:00:00Z" }
~~~

Validating the PATCH payload in isolation will not detect that `endsAt` is now earlier than `startsAt`. You must:

1. Apply the PATCH to the current model.
2. Validate the resulting state against cross-field rules.
3. Write conditionally on version if state may change concurrently.
4. Use a DB validator where supported to block invalid states from other write paths.

When fields depend on one another, update them **in the same atomic operation** rather than setting status first and waiting for a second command to set the timestamp.

## 5. Placing Constraints in Both: One Contract, Two Responsibilities

Avoid the extremes of “all rules live in the database” or “all rules live in the service.” Instead, divide responsibilities:

| Constraint | What does application/domain do? | What does database do? |
| --- | --- | --- |
| Valid quantity | Return clear input error | Reject invalid final data if validator exists |
| `startsAt` before `endsAt` | Validate interval semantics | Reject bad document if engine supports it |
| Unique order per tenant | Manage idempotency, conflict errors | Unique index / conditional create |
| Sufficient inventory | Make reservation business decision | Atomic conditional update |
| `PENDING -> CONFIRMED` transition | State machine, auth, error messages | Filter on current status/version |
| Payment succeeded | Coordinate workflow, reconcile | Guard each service's local state |
| Search/read model sync | Manage pipeline, duplicates, lag | Conditional/versioned writes on projection if needed |

~~~mermaid
flowchart TD
    A["Request / consumer / batch"] --> B["Application\nAuth, domain validation, idempotency"]
    B --> C["Database command\nUnique / conditional update / transaction if needed"]
    C --> D[("NoSQL store\nProtect state within atomic scope")]
    D -->|Write succeeded| E["Return outcome and continue workflow"]
    D -->|Conflict / validation failure| F["Classify error, reload, return business conflict or safe retry"]
~~~

Both layers do not need to duplicate **every single rule identically**. Define a consistent business contract where the application interprets/orchestrates rules and the database acts as the concurrency barrier within its supported scope.

## 6. Grouping Data by Invariant Boundaries

A central question in NoSQL design is: **can fields that must stay immediately consistent reside in the same atomic update unit?**

### 6.1. Group When Mutating Together

Shopping cart example:

~~~json
{
  "cartId": "C-42",
  "customerId": "U-7",
  "version": 4,
  "status": "OPEN",
  "items": [
    { "sku": "BOOK-01", "quantity": 2 },
    { "sku": "PEN-02", "quantity": 1 }
  ]
}
~~~

If one document holds all cart lines, incrementing quantity or changing status can be protected within document scope. However, avoid unbounded grouping:

- The document can exceed the engine's size limit.
- Concurrent writers contend on one record.
- Queries needing one line still load a huge object.
- Parts with different lifecycles complicate migrations and TTL.

An **aggregate** should represent the boundary where rules must be decided together while fitting size limits and access patterns.

### 6.2. Split When Responsibilities and Change Cadences Differ

A checkout flow might use:

~~~text
Order aggregate:
  orderId, lines, total, status, version

Inventory aggregate:
  warehouseId, sku, available, reserved, version

Payment aggregate:
  paymentId, providerRef, attempts, status
~~~

Orders follow pricing and status rules, inventory follows contended allocation rules, and payments follow transaction and provider callback rules. Merging all three into one document rarely reflects true access and ownership boundaries.

However, splitting aggregates forces the system to **design a coordination protocol**; you cannot rely on a schema validator to keep the whole workflow atomic.

## 7. Idempotency: Uniqueness of Operation Is Not Uniqueness of ID

A client sends an order creation request:

~~~text
POST /orders
Idempotency-Key: req-abc-123
Payload: ...
~~~

The server commits the order, then the network drops before the client receives the response. The client retries. If every retry generates a fresh `orderId` and runs a new insert, the database can end up with two orders having **two unique IDs**. There is no duplicate ID, yet the invariant **one logical request creates one order** is violated.

An idempotency design requires:

- A **stable operation key**, scoped such as `(tenantId, idempotencyKey)`.
- An atomic way to record that the operation has started or completed.
- Payload fingerprint comparison to distinguish valid retries from key reuse with different content.
- Stored outcome to return on retry.
- Appropriate states such as `IN_PROGRESS`, `SUCCEEDED`, or `FAILED` aligned with processing duration.
- Handling **committed but response lost** by looking up by operation key.

If idempotency state and the order live in two separate documents, use an appropriate transaction or design **the same record** as the decision point. Recording a dedup key first and inserting the order in a separate step leaves a crash gap in between.

A dedup key's TTL only defines a **memory window**; it does not guarantee an action will never be reprocessed after the key expires or is evicted. For payments, rely on durable guards or matching provider idempotency protocols.

## 8. State-Transition Invariants: Domain Rules and Write Conditions

Suppose an order is:

~~~json
{
  "orderId": "O-101",
  "status": "PENDING",
  "version": 7,
  "confirmedAt": null
}
~~~

Two workers both receive `ConfirmOrder`:

~~~text
Worker A: Reads PENDING, version 7.
Worker B: Reads PENDING, version 7.
Worker A: Domain permits confirm.
Worker B: Domain permits confirm.
~~~

With unconditional writes, both might believe they succeeded and emit two `OrderConfirmed` events. You must **write once against current status/version**:

~~~javascript
const r = db.orders.updateOne(
  { orderId: "O-101", status: "PENDING", version: 7 },
  {
    $set: { status: "CONFIRMED", confirmedAt: new Date() },
    $inc: { version: 1 }
  }
);

if (r.matchedCount === 0) {
  // Concurrent update occurred, status is no longer valid,
  // or order does not exist: reload and classify.
}
~~~

When `matchedCount = 1`, the worker has proof it performed the transition. Yet **publishing the event** afterward must also be reliable. If the database commits and the process crashes before sending the message, downstream services may miss `OrderConfirmed`.

A **transactional outbox** design writes the order state and an outbox record within the same database-supported transaction. A publisher reads the outbox and sends events, and consumers process idempotently because redelivery can occur. On engines lacking the needed transaction scope, use an alternative reliable event-recording approach and verify partial-failure risks.

## 9. Multi-Service Invariants: Sagas and Recovery

Checkout may involve:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant I as Inventory Service
    participant P as Payment Service
    C->>O: Checkout(operationId)
    O->>O: Idempotently create PENDING order
    O->>I: Reserve(sku, qty, operationId)
    I->>I: Conditional write, record operationId
    I-->>O: Reserved / Rejected
    O->>P: Authorize/charge with idempotency
    P-->>O: Success / Failed / Unknown
    O->>O: Transition state, or compensate/reconcile
    O-->>C: Result / Processing
~~~

A sequential-looking diagram does not create a global ACID transaction. You must handle cases such as:

- Reserve succeeds, response is lost, and the request is retried.
- Payment succeeds, then Order Service crashes before updating status.
- Client disconnects while the workflow is still running.
- Cancel arrives while Reserve or Payment is in flight.
- Release stock is delivered multiple times.
- Payment callback arrives late after a timeout.

### 9.1. A Saga Is Not a Global Transaction

A **saga** is a sequence of local steps with explicit state and optional **compensation** when a later step fails:

~~~text
Create PENDING order
    ↓
Reserve inventory
    ↓
Authorize payment
    ↓
Confirm order

If payment fails:
  Release inventory reservation (idempotent)
  Mark order FAILED / CANCELLED
~~~

Requirements:

1. `operationId`/idempotency for every command.
2. Durable workflow state recoverable after crashes.
3. Outbox/inbox or sufficiently reliable message delivery.
4. Bounded retries, backoff, and poison-message handling.
5. Idempotent compensation guarded by version/state conditions.
6. Reconciliation with the authoritative source when payment outcomes are unknown.

**Compensation is not always a true rollback.** A sent email, captured payment, or shipped parcel may require a business refund/return rather than simply undoing a prior write.

### 9.2. TTL/Locks Alone Do Not Guarantee Correctness

A 10-minute stock hold may use `expiresAt` and a cleanup job. However, TTL expiration does not prove the old worker stopped acting:

~~~text
T0 Worker A acquires a 10-minute lease.
T1 Worker A stalls for a long time while keeping stale context.
T2 Lease expires; Worker B takes over.
T3 Worker A resumes and writes a stale result.
~~~

To block stale commands, check **reservationId, state/version, deadlines**, or use a **fencing token** at the target resource as required. Simply deleting a Redis key after a timeout does not preserve inventory invariants under contention and pauses.

## 10. Comparing Across Popular NoSQL Systems

### 10.1. MongoDB

- Atomic single-document updates support filter predicates combined with increment/decrement and `$set` operators.
- Unique indexes enforce uniqueness within the index contract.
- Document validation enforces shape and some intra-document field relationships.
- Multi-document transactions can be used where supported by the deployment, with specific overhead and limits.

~~~javascript
db.inventory.updateOne(
  { _id: "WH-A#BOOK-01", available: { $gte: 2 } },
  { $inc: { available: -2, reserved: 2 } }
);
~~~

**Note:** retrying the same command after an unknown commit can deduct again. Exactly-once business effect requires pairing with an appropriate atomic idempotency/operation record.

### 10.2. DynamoDB

DynamoDB supports **ConditionExpression** so `Put`/`Update` succeeds only when item-level conditions pass. Illustrative expression snippet:

~~~text
UpdateExpression:
  SET available = available - :qty,
      reserved  = reserved + :qty

ConditionExpression:
  attribute_exists(PK) AND available >= :qty
~~~

This is not a complete SDK request: you still need `Key`, `ExpressionAttributeValues`, attribute types, and handling `ConditionalCheckFailedException`. Across multiple items, **TransactWriteItems** has its own scope and limits. Global secondary indexes and read replicas have distinct freshness and access semantics; never use a potentially stale read as the final allocation gate.

### 10.3. Cassandra

Cassandra CQL provides conditional writes such as:

~~~sql
INSERT INTO processed_operations (operation_id, outcome)
VALUES (550e8400-e29b-41d4-a716-446655440000, 'RESERVED')
IF NOT EXISTS;
~~~

This uses **lightweight transactions (LWT)** where appropriate, with higher coordination cost than standard writes. Deduplicating an operation record **does not make deducting inventory in another partition atomic with that same statement**. Evaluate scope and design the data model accordingly.

Cassandra `BATCH` has its own semantics; do not treat it as a general SQL transaction providing cross-partition isolation.

### 10.4. HBase

HBase offers row-level check-and-mutate operations like **CheckAndMutate**. An aggregate modeled within a single row can leverage row-level atomicity. **Two distinct rows do not automatically share a transaction** just because the application issues two check commands sequentially.

### 10.5. Redis

~~~redis
SET lock:order:O-101 owner-token NX PX 30000
~~~

Commands like this can help acquire a lease, yet cannot serve as the sole guard protecting money or inventory: leases can expire, stale owners can keep running, and durability/failover/eviction depend on deployment. Critical commands need conditions/versions or **fencing** at the authoritative resource.

**There is no universal recommendation that “NoSQL X is better than Y”**; only mechanisms matched to a specific invariant and workload.

## 11. Validation, Atomicity, Consistency, Isolation, and Durability

These concepts are often confused:

| Concept | Question to answer |
| --- | --- |
| Validation | Is the resulting state valid according to schema/domain rules? |
| Atomicity | Does a group of changes within supported scope succeed or fail together? |
| Consistency/visibility | After a write, which read paths see which version, and under what conditions? |
| Isolation | How can two concurrent operations observe and contend with each other? |
| Durability | Once acknowledged as succeeded, which failures does the data survive? |

A document with positive quantity can still be misallocated by two racing requests. An atomic conditional write can still be **replayed** after a timeout. A write acknowledged at one consistency level is not necessarily immediately visible on every replica. A valid state machine does not rescue an external payment call that fired twice.

Therefore, saying “the database enforces the constraint” is meaningful only when specifying **atomicity scope, read path, consistency, durability, and failure behavior**.

### 11.1. Caches and Search Indexes Are Not Inventory Decision Points

Example:

~~~text
Cache/search: available = 1 (stale)
Primary:      available = 0 (latest)
~~~

Caches can **display** approximate availability within an accepted freshness SLO. At checkout, the application must issue a **conditional reserve** against the authoritative Inventory Store. Reading a cache and accepting an order fails to protect the invariant.

## 12. Choosing Boundaries Across Documents, Aggregates, and Services

When invariants span multiple records, consider these approaches:

1. **Co-locate fields that truly must change atomically** in one document/row if size and contention permit.
2. **Use conditional updates or unique indexes** to turn a race into a single decision point.
3. **Use multi-item transactions** when the engine supports the needed scope at acceptable performance.
4. **Assign decision authority to one aggregate-owning service**, with others sending commands and accepting potentially lagged read models.
5. **Use sagas, outbox, idempotency, and reconciliation** when steps span stores that cannot share a transaction.

### 12.1. Lag-Tolerant State Differs from Strict Immediate Invariants

A revenue dashboard lagging by 60 seconds may meet requirements. By contrast, “never oversell inventory” typically cannot be violated temporarily in hopes data converges a minute later.

An eventual consistency design must explicitly state **what may temporarily differ** and **what must always be decided atomically**.

### 12.2. Booking Example: A Unique Index Does Not Prevent Overlapping Intervals

Suppose two bookings exist:

~~~text
A: room R-08, [01/12 14:00, 03/12 10:00)
B: room R-08, [02/12 14:00, 04/12 10:00)
~~~

A unique index on **(roomId, checkIn)** does not block these two overlapping intervals because their `checkIn` timestamps differ. Individual booking schemas are also unaware of other bookings.

To forbid overlaps, you may need:

- A per-room/time-slot availability aggregate updated atomically.
- Discretized slots with unique keys and a sufficiently scoped transaction.
- A serialized coordinator/command processor backed by a conditional final write point.
- An appropriate transaction/locking mechanism, tested for contention and retries.

The right choice depends on time granularity, room count, request distribution, and database limits—never a unique index on `bookingId`.

## 13. Keeping Contracts Aligned Across Layers During New Releases

If rules are expressed in multiple layers, they can drift during deployments:

~~~text
New API:    quantity >= 1
Old worker: quantity >= 0
DB schema:  quantity >= 0
~~~

The old worker can still write `quantity = 0`. To prevent **constraint drift**:

- Assign one owner and maintain a versioned business contract spec.
- Maintain shared test vectors for valid/invalid cases across domain and DB.
- Push core data invariants down into the database where supported, especially with multiple writers.
- Deploy compatible readers/writers before tightening schemas.
- Audit import scripts, backfills, legacy workers, and validator-bypass privileges.
- Track constraint violations by service and application version.

Avoid copy-pasting every detail into every layer. Better to let **the application return context-rich errors**, while **the database enforces constraints requiring atomicity and blocks bad data from all write paths**.

### 13.1. Adding Constraints to Legacy Data

Suppose `contactEmail` was previously optional, and now all new orders require it. Do not enable a mandatory validator immediately if legacy data and old writers are not ready.

Use an **Expand → Migrate → Enforce** rollout:

1. Audit legacy data: how many records are missing fields, mistyped, or duplicated?
2. Deploy readers compatible with both old and new shapes.
3. Have new writers emit the new structure.
4. Run checkpointed batch backfills with error monitoring and reconciliation.
5. Once all writers comply, enable stricter validators/unique constraints.
6. Remove legacy compatibility branches once safe.

MongoDB offers `warn`/`moderate` modes useful for observation phases per product semantics, yet **they do not clean up legacy data**. Unique index creation will fail if existing data already has duplicates.

If you lack a reliable source to determine an old order's currency, **do not invent a default value** just to pass a validator. Structurally valid but semantically false data is more dangerous than a record flagged for reconciliation.

## 14. Technical Errors vs. Business Errors Require Different Responses

| Error | Situation | Application action |
| --- | --- | --- |
| Invalid input | Negative quantity, missing field | Return validation error, do not retry |
| Duplicate key | External order already exists | Return idempotent result if same request, or conflict |
| Conditional check failed | Out of stock, order no longer `PENDING` | Reload and decide per business rules |
| Version conflict | Another writer modified first | Bounded retry when safe, or return conflict |
| Unknown commit | DB committed but ACK lost | Look up by `operationId` before retrying |
| Database unavailable | Cannot resolve authoritative state | Return processing/unavailable, never fake success |
| Duplicate event | Consumer receives event again | Skip or apply idempotently by ID/version |
| Compensation failed | Reservation not yet released | Keep recoverable state, retry, and alert |

Specifically, **retries without idempotency** can create two orders, two stock deductions, or two charges. Unbounded retries also amplify load during outages.

## 15. Testing Invariants Under Contention and Failures

Domain unit tests are necessary, but do not fully prove distributed system correctness.

### 15.1. Test Matrix

| Check | Scenario | What must hold |
| --- | --- | --- |
| Domain | `Quantity = 0` or wrong total | Rejected before writing |
| Database integration | Write wrong-typed/missing-required document | DB validator rejects |
| Duplicate insert | 100 requests with same `externalOrderId` | At most one logical order accepted |
| Inventory contention | 100 requests competing for 10 units | Never allocate more than 10 |
| Optimistic version | Two writers from version 7 | Only valid conditional update succeeds |
| Unknown commit | ACK lost after commit | Retry creates no duplicate side effects |
| Event replay | Deliver event twice or out of order | No double-counting; projection converges accurately |
| Saga failure | Payment succeeds, Order write fails | Reconcilable state and follow-up handling |
| Tenant isolation | Tenant A edits Tenant B resource | Rejected |
| Schema rollout | V1 and V2 writers running concurrently | No out-of-contract state accepted |

### 15.2. A Concrete Inventory Test

Initial state:

~~~text
available = 10
reserved  = 0
~~~

Send 100 concurrent 1-unit `reserve` commands, each with a **unique operationId**; resend 20% of them with **the same operationId**. Results must prove:

~~~text
Unique successful reservations <= 10
available >= 0
reserved >= 0
available + reserved = 10  (before any release/fulfill)
One operationId never deducts inventory twice
No rejected request receives a false success response
~~~

Check not only that **final `available` is non-negative**, but also the **exact count of accepted commands** and allocated units. Once `fulfill`/`release` occurs, update the invariant sum to reflect operational states.

### 15.3. Fault Injection

In a controlled test environment:

- Kill a service after database commit but before emitting the event.
- Drop the network after server write, before client receives the response.
- Deliver duplicate events and payment callbacks repeatedly.
- Let a lease-holding worker continue running past expiration.
- Trigger conflicts when two workers transition state concurrently.
- Simulate consumer restarts, outbox backlogs, and unknown payment outcomes.

Every test needs **expected invariants and a reconciliation check**. You should not have to break production to validate a design hypothesis.

## 16. Observing Constraints in Operations

Metrics to track:

- Rejections from schema/unique/conditional constraints, broken down by cause and writer version.
- Number of `operationId` retries detected and served with cached results.
- Unknown commits, timeouts, transaction conflicts, and retry counts.
- Outbox backlog, consumer lag, duplicate messages, and idempotency rejections.
- Expired sagas, incomplete compensations, and unreconciled payments.
- Invariant violations detected by reconciliation jobs.
- p95/p99 latency of transactions, LWT, or conditional writes, since correctness carries cost.

Example checks a reconciliation job can run:

~~~text
CONFIRMED orders lacking a valid final reservation.
SUCCEEDED payments whose order stays PENDING past threshold.
Two logical orders sharing an idempotency key.
Inventory with negative available or reserved counts.
Consumer projections applying the same event ID multiple times.
~~~

Reconciliation detects and repairs broken or incomplete states; **it never replaces invariant protection at write time**. Sensitive payment details or personal records should not be dumped verbatim into logs when investigating constraint failures.

## 17. Practical Decision Framework

When given a new business rule, follow this order:

1. **Write the invariant and scope clearly:** one field, one document, multiple items, or multiple services?
2. **Identify the authoritative owner:** who holds final decision authority?
3. **List all write paths:** APIs, workers, batches, imports, admin tools, event consumers.
4. **Evaluate real atomic mechanisms:** schema validation, unique indexes, conditional updates, transactions, consensus/coordination.
5. **Place the final gate at the right write point:** never trust pre-checks under concurrency.
6. **Add domain/API validation:** express rules, authorization, and error messages.
7. **Design retries/idempotency/unknown commits:** especially when side effects exist.
8. **Build concurrency, fault-injection, and reconciliation tests.**
9. **Plan schema/contract rollouts and monitoring metrics.**

### 17.1. Common Mistakes

1. Validating only in controllers while forgetting workers and imports.
2. Assuming a schema validator prevents duplicates across documents.
3. Reading then writing unconditionally without blocking races.
4. Treating a command batch as a full multi-partition transaction.
5. Using a Redis lease as an eternal lock when stale workers can still write.
6. Making transactional decisions from potentially stale caches or search indexes.
7. Retrying with a new ID, causing duplicate processing despite unique IDs.
8. Drawing a payment provider inside a DB transaction diagram and assuming system-wide ACID.
9. Cramming everything into one document for atomicity, creating hot documents or hitting size limits.
10. Enabling strict new validators before migrating legacy data and older writers.
11. Checking only non-negative final state without reconciling acknowledged operation counts.
12. Blocking bad data without a recovery path when workflows stall mid-flight.

## 18. Exercise: Ticket Booking for a 100-Seat Event

An app sells at most **100 tickets** for a show. Each customer books **1 to 4 tickets**, with an `idempotencyKey` on the request. Booking states:

~~~text
PENDING -> RESERVED -> PAID
                    -> EXPIRED / CANCELLED
~~~

Requirements:

- `quantity` is an integer from 1 to 4.
- Reserved and sold tickets must never exceed capacity of 100.
- The same `(tenantId, idempotencyKey)` never creates two logical bookings.
- An `EXPIRED` booking must not transition to `PAID` if forbidden by policy.
- Reservations expire after 10 minutes, though payment callbacks can arrive late.
- If the payment provider confirms funds were captured, the system must never lose track of its duty to fulfill or refund.

### Part A — Classify Invariants

Classify each requirement: field/schema, cross-field, uniqueness, prior-state-dependent update, multi-item, or cross-service workflow. Identify the authoritative owner for each rule.

### Part B — Choose Aggregates

Proposed model:

~~~text
EventCapacity:
  eventId, totalSeats=100, available, reserved, sold, version

Booking:
  bookingId, eventId, customerId, quantity,
  status, reservationId, expiresAt, version,
  paymentReference, idempotencyKey
~~~

Which rules belong inside one aggregate? Which involve both `Booking` and `EventCapacity`? If stored in two documents, what transaction or coordination is needed?

### Part C — Contention

Initially `available = 1`. Two customers send `reserve` for 1 ticket simultaneously. Design a **conditional update** so only one request is confirmed. Why is checking `available > 0` in the application insufficient?

### Part D — Retries and Late Payment

`Reserve` succeeded, then Order Service timed out. The client retries. How do you avoid deducting `available` a second time? If the reservation is `EXPIRED` when payment reports `SUCCESS`, what reconciliation state and refund/fulfillment handling are needed so the system neither issues an invalid ticket nor loses track of captured money?

### Part E — Verification

Generate **1,000 concurrent requests** competing for 100 tickets, with 20% replayed using the same `operationId`. Verify:

~~~text
At most 100 tickets validly reserved/sold.
No negative quantities.
One operationId yields only one logical outcome.
No illegal EXPIRED -> PAID transitions.
Every payment success has a valid booking
or an explicit reconciliation/refund workflow.
~~~

Further test crashes after reserve, lost ACKs, duplicate callbacks, and outbox/consumer recovery. Correctness must be proven **both in stored state and in the history of operations reported as succeeded**.

### Solution Guidance

Quantity 1–4 is validated in the application/domain and in DB schema if available. **The 100-ticket capacity** needs an atomic conditional allocation point on `EventCapacity`, paired with idempotency so retries do not deduct tickets multiple times. **Unique booking per `idempotencyKey`** requires properly scoped uniqueness/conditional creation. **State transitions** require a state machine and conditional writes. **Payments** require durable workflows, idempotency, compensation, and reconciliation; reservation TTL is not the final guarantee.

**Conclusion:** With NoSQL, place constraints according to **invariant boundaries**. Input rules, authorization, and semantics belong in **domain/application**; rules that must hold under concurrency require a **guard at the database or atomic write point**; workflows across multiple aggregates and services require **coordination protocols, idempotency, and recoverability**. Good design is not picking one layer for all rules, but specifying **who owns each decision, which state must always hold, and how the system proves it under failures**.
