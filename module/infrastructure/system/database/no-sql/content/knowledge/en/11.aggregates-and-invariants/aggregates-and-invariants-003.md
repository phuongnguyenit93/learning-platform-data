# Relating Aggregate Boundaries to Storage Atomicity Scope

An e-commerce system must ensure **never selling more than available stock**, **an order never having an incorrect total**, and **a payment never being recorded twice**. These rules are called **business invariants**: conditions that must remain true as the system changes state.

In Domain-Driven Design (DDD), an **aggregate** is a group of entities and value objects treated as a **consistency boundary**. Any change affecting invariants inside the group is coordinated through an **aggregate root**. In NoSQL, this choice is tightly linked to a technical question: *which parts of the data can the database update atomically?*

For example:

- A MongoDB document can hold the stock state of one SKU and be conditionally updated in **one atomic operation**.
- If an order and inventory live in **two documents**, extra mechanisms are needed when both changes must succeed or fail together.
- If orders, inventory, and payments span **multiple independent systems**, a single database transaction is not enough to guarantee the entire process.
- If everything is crammed into **one huge aggregate/document** just to gain atomicity, the system runs into update contention, size growth, and scaling bottlenecks.

The key is to co-design **business invariant boundaries** and **the actual atomicity scope of the storage engine**, rather than assuming they naturally coincide.

## 1. What Does Aggregate Mean in DDD?

An **aggregate** consists of one or more domain objects managed as a single consistency unit. It has an **aggregate root**, which serves as the entry point the application uses to execute changes affecting the aggregate's invariants.

Example of an order:

~~~text
Order aggregate
└── Order (aggregate root)
    ├── orderId
    ├── tenantId
    ├── status
    ├── OrderLine[]
    │   ├── productId
    │   ├── quantity
    │   └── unitPriceMinor
    ├── currency
    └── totalMinor
~~~

Invariants may include:

1. Every `OrderLine.quantity` must be greater than 0.
2. Every line item in an order must use a currency unit compatible with the total calculation rules.
3. `totalMinor` must equal the sum of `quantity × unitPriceMinor` across lines, accounting for discounts and taxes per the business contract.
4. The line-item list must not be modified once the order has transitioned to a non-editable status.
5. State transitions must follow a valid workflow, such as `DRAFT → CONFIRMED → SHIPPED`.

These invariants can be enforced through methods on the aggregate root:

~~~java
public final class Order {
    private OrderStatus status;
    private final List<OrderLine> lines;
    private long totalMinor;

    public void addLine(OrderLine line) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can change");
        }
        if (line.quantity() <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        lines.add(line);
        totalMinor = calculateTotal(lines);
    }

    // Other methods managing state transitions...
}
~~~

This snippet only illustrates **placing rules on the aggregate root**, not a complete Java class. A production application must handle overflow-safe monetary math, immutable/value objects, taxes/discounts, and persistence mapping.

### Aggregate Boundaries Have Three Meanings

| Meaning | Question to answer |
|---|---|
| **Business boundary** | Which states must be mutually true as soon as an operation finishes? |
| **Access boundary** | Through which root does the application mutate internal entities? |
| **Consistency boundary** | When a write succeeds, which invariants must be protected simultaneously? |

DDD generally encourages **aggregates small enough to protect a clear set of invariants**, while using event or workflow coordination for constraints between aggregates. This is a design guideline, not a law requiring every aggregate to contain exactly one entity or one document.

## 2. What Is Database Atomicity Scope?

**Atomicity** is the *all-or-nothing* property of a unit of operation: if an operation is atomic, changes within that unit are never exposed in a partially completed state under the storage engine's guarantees.

Distinguish atomicity from:

- **Isolation:** the degree to which concurrent operations see or affect one another.
- **Durability:** how well a confirmed write survives failures given write configuration and replication.
- **Business data consistency:** whether invariants like “non-negative stock” still hold.
- **Read consistency:** how fresh data read from replicas or multiple sources can be.
- **Idempotency:** whether submitting the same intent multiple times creates additional effects.

A database with atomic writes **does not automatically know** business rules. For instance, it can atomically update `available` from 3 to -2 if the write lacks a non-negative guard. Atomicity prevents the operation from splitting in half, while **correct conditional logic remains the application's design responsibility**.

### Scope Differs Across NoSQL Systems

| Storage / mechanism | Typically protected unit | Limits to remember |
|---|---|---|
| **MongoDB single-document write** | Atomic write at the single-document level | Does not automatically enforce cross-document rules or retry idempotency |
| **MongoDB multi-document transaction** | Operations within a supported transaction | Carries overhead, operational constraints, and requires error/retry/unknown-commit handling |
| **DynamoDB conditional item write** | Conditional mutation on one item | Single-item conditions do not protect invariants spanning multiple items |
| **DynamoDB TransactWriteItems** | Group of operations on multiple items within service transaction limits | Has item count, payload size, and conflict limits; not a transaction across all AWS services |
| **Cassandra LWT/CAS** | Conditional operation with Paxos semantics within supported scope | Not equivalent to an arbitrary ACID transaction spanning multiple partitions |
| **Redis command/Lua/transaction** | Atomicity within supported execution scope and topology | Cluster hash slots, persistence, and external side effects have distinct limits |
| **Event broker + multiple databases** | Usually message delivery per broker contract | Does not automatically turn multiple databases and services into one shared transaction |

This table outlines mental models only. When implementing, verify the exact **version, standalone/cluster/sharded topology, consistency level, transaction API, and configuration** of the specific product.

## 3. Aggregate Is Not Synonymous with Document

This is the most important distinction in this lesson.

- **Aggregate** is a domain modeling concept, chosen by **invariants and how state changes**.
- **Document/item** is a storage unit, chosen by **access patterns, size, partitioning, and write throughput**.
- **Transaction** is a mechanism to execute changes within a given atomicity scope.

Several mappings are possible:

| Mapping | When it may fit | Risks |
|---|---|---|
| One aggregate → one document | Small aggregate, changes must be atomic together, often read together | Large/hot documents, size limits, contention |
| One aggregate → multiple documents in a transaction | Components stored separately that share a strong invariant | Complex/costly transactions, harder across shards |
| One aggregate → one item plus secondary projections | Compact source data, diverse read needs | Projections must stay synced and may lag temporarily |
| Multiple aggregates → multiple documents/items | Each aggregate has its own lifecycle and invariants | Cross-aggregate workflows need coordination |
| Multiple aggregates → one document | Valid in a few truly tiny, tightly coupled cases | Easy to confuse ownership, increases contention and coupling |

**Embedding data can place co-changing states into one document**, leveraging document-level atomicity. Yet embedding two objects in the same document **does not automatically** prove they belong to the same aggregate; you must still check whether each has an independent lifecycle and invariants.

### Sign of an Overly Broad Aggregate

If an “aggregate” wraps every product in a store just to check total inventory, updating one SKU might contend with every other SKU. That aggregate may be too large, whereas a store-wide rule should be designed with a dedicated quota mechanism, transaction, or appropriate coordination.

### Sign of an Overly Narrow Aggregate

If an order total lives in one document, line items live in other documents, and the app writes them via independent unguarded commands, a mid-way failure can leave `totalMinor` mismatched with the line items. If that invariant must hold immediately after every command, splitting the data makes protecting the invariant significantly harder.

## 4. Start from Invariants, Then Choose Storage Boundaries

You can walk through a step-by-step design exercise.

Example for an e-commerce system:

| Rule | Invariant type | When must it hold? | Boundary candidate |
|---|---|---|---|
| Order total equals sum of lines | Intra-order | Immediately when order update completes | Order aggregate |
| Available stock of a SKU is non-negative | Within a SKU's stock state | Immediately when reservation/deduction succeeds | Stock aggregate |
| No two active bookings for the same slot | Cross-request, contended | Immediately at slot hold | Slot/Reservation aggregate or unique/conditional constraint |
| Order receives confirmation email | Cross-system | After order is confirmed | Event + consumer |
| Total orders in daily report | Derived data | Lag acceptable within SLA | Projection/analytics |
| Never record payment success twice for one transaction | Cross-service / payment source | Guard required before recording | Payment identity, idempotency, reconciliation process |

Good design does not start with “MongoDB supports single-document atomicity, so put everything in one document.” It starts with **what must never go wrong even under two concurrent commands or a mid-process crash**, and then finds sufficient atomicity to enforce it.

## 5. Example 1: An Inventory Aggregate in One Document

Suppose each SKU at a warehouse has one document:

~~~javascript
{
  _id: "tenant-a:warehouse-HCM:sku-101",
  tenantId: "tenant-a",
  warehouseId: "warehouse-HCM",
  sku: "sku-101",
  available: 8,
  reserved: 2,
  version: NumberLong("7"),
  updatedAt: ISODate("2026-11-14T08:00:00Z")
}
~~~

**Internal invariants** might be:

\[
available \ge 0,\quad reserved \ge 0
\]

If `onHand` represents total physical stock, define its exact relationship to `available`, `reserved`, and other states. For example, `onHand = available + reserved` holds only if the model excludes damaged goods, in-transit goods, or other stock buckets.

### Conditional Stock Deduction

A request wants to reserve 3 items. MongoDB command:

~~~javascript
const quantity = 3; // Already validated as a positive integer by the service.

const result = db.inventory.updateOne(
  {
    _id: "tenant-a:warehouse-HCM:sku-101",
    available: { $gte: quantity }
  },
  {
    $inc: {
      available: -quantity,
      reserved: quantity,
      version: NumberLong("1")
    },
    $currentDate: { updatedAt: true }
  }
);
~~~

Here:

1. **The condition** `available >= quantity` is part of the update operation.
2. If the document matches, fields increment/decrement in **the same document-level atomic write**.
3. If stock is insufficient, the document does not match and nothing is deducted.
4. Two concurrent commands contending on the document must obey the actual update predicate at execution time; they cannot both deduct past available stock based on stale application reads.

Checking the result:

~~~javascript
if (result.matchedCount === 0) {
  // No matching item or insufficient stock.
  // Distinguish causes according to business handling policy.
}
~~~

Both **insufficient stock** and **missing SKU** yield `matchedCount = 0`. If the API needs to distinguish them, it can perform a follow-up read for diagnostics, but that read never replaces the atomic condition on the update.

### Why Can Read-Then-Write Fail?

Error-prone approach:

~~~javascript
const stock = db.inventory.findOne({ _id: stockId });

if (stock.available >= quantity) {
  db.inventory.updateOne(
    { _id: stockId },
    { $set: { available: stock.available - quantity } }
  );
}
~~~

Two concurrent requests can both read `available = 8` and both write `available = 5`. The system **accepted two 3-item reservations** while deducting only 3. This is a **lost update** and a business bug, even though each individual `updateOne` was atomic.

The fix is putting the predicate inside the write operation, or using optimistic concurrency with a version and checking the result. Document atomicity does not fix an application's unsafe read-modify-write pattern.

### Yet Retries Can Deduct Twice

Suppose the update succeeded, but the client timed out before receiving the response and retried the request. Because `available` is still sufficient, the command could deduct a second time. **Conditional updates protect stock bounds, not single-execution per intent**.

Request/reservation idempotency is needed:

- A unique `reservationId` for the hold intent.
- Protection against duplicate reservation creation.
- Coupling the stock change with recording the reservation within an appropriate atomic scope.
- If multiple documents are involved, consider a transaction; if reservations can be embedded in a small, bounded document, you can design conditional updates on the same record.
- On retry, return the existing result instead of reserving stock again.

This example shows **a single strong invariant may require multiple mechanisms**: atomic conditional updates + idempotency + reservation lifecycle management.

## 6. Versioning and Optimistic Concurrency at Aggregate Boundaries

An aggregate can be stored in a document containing a `version` field. On read, the app learns the current version, then writes only if the version has not changed.

~~~javascript
const expectedVersion = NumberLong("7");

const result = db.orders.updateOne(
  {
    _id: "order-101",
    version: expectedVersion,
    status: "DRAFT"
  },
  {
    $set: {
      deliveryNote: "Deliver during business hours"
    },
    $inc: {
      version: NumberLong("1")
    }
  }
);
~~~

If `matchedCount = 0`, the aggregate may have been modified or is no longer in `DRAFT`. The application must reload the data, resolve the conflict per business rules, or return an appropriate error to the client.

### What Problem Does Optimistic Concurrency Solve?

Suppose two users open the same order:

~~~mermaid
sequenceDiagram
    participant A as User A
    participant B as User B
    participant DB as Order document
    A->>DB: Read order, version 7
    B->>DB: Read order, version 7
    A->>DB: Update WHERE version = 7
    DB-->>A: Success, version 8
    B->>DB: Update WHERE version = 7
    DB-->>B: No match, conflict
~~~

Versioning prevents **silently overwriting someone else's change**. However, you should not blindly auto-retry by applying the old update onto new data if that loses user intent or breaks business rules. Define a merge policy, notify the user, or recompute the command against the new state.

**Aggregate version** is a state-mutation coordination tool. It does not need to match `schemaVersion`, which versions storage format; the two versions solve completely different problems.

## 7. Placing OrderLine Inside Order Aggregate: When Is Embedding Useful?

Suppose orders typically have 1–20 line items and lines change only through operations on the order:

~~~javascript
{
  _id: "order-101",
  tenantId: "tenant-a",
  status: "DRAFT",
  currency: "VND",
  lines: [
    { lineId: "L1", sku: "sku-101", quantity: 2, unitPriceMinor: 100000 },
    { lineId: "L2", sku: "sku-205", quantity: 1, unitPriceMinor: 250000 }
  ],
  totalMinor: 450000,
  version: NumberLong("3")
}
~~~

When lines and the total live in one document, one update can change both atomically. Still, ensure total calculation does not rely on stale state.

Design options:

- Read the aggregate, call the domain method to recalculate the total, and write with a version check to prevent lost updates.
- Use MongoDB update pipelines if the calculation can be expressed validly, keeping the update on the same document.
- Block writers from bypassing the domain via API/service boundaries and validation.
- Enforce limits on line count, document size, and archival policies.

This is a case where **aggregate boundary and document boundary align fairly naturally** because invariants like order total and order status depend directly on the lines.

### Do Not Store Everything Order-Related in One Document

An order may accumulate thousands of tracking events, payment retries, webhook logs, and support comments. These have different lifecycles, write frequencies, and sizes.

Embedding everything into `Order` can cause:

- Huge documents with unbounded arrays.
- Update contention among independent processes.
- Hard history retention and pagination.
- Higher serialization/deserialization costs.
- Coupling non-atomic states into the same write unit.

Keep the **core Order state** in a small aggregate and store events/history as separate documents, combining idempotency, projections, or transactions when needed.

## 8. When Two Invariants Belong to Two Different Aggregates

Placing an order may involve:

- `Order`: line items, prices, status.
- `Stock`: available and reserved quantities.
- `Payment`: payment state and idempotency.
- `Shipment`: delivery progress.

Do not merge them into one giant aggregate just to look “consistent.”

### Classifying Consistency

**Local invariants**:

- Order total matches line items.
- `Stock.available` is non-negative.
- A `Payment` never records the same transaction twice.

**Cross-aggregate coordination rules**:

- `Order` transitions to `CONFIRMED` only if sufficient stock was reserved.
- Captured payment on a failed order must be refunded/reconciled.
- `Shipment` is created only when the order meets eligibility conditions.

Cross-aggregate rules may require a transaction if the data shares a database and needs immediate atomicity, or a **state workflow + events** if the system is distributed or eventual consistency within a window is acceptable.

### Distinguish Atomicity from Process Completion

Suppose `Order` is created as `PENDING_STOCK`, then the system reserves stock and transitions to `CONFIRMED`. Briefly, the `Order` exists before confirmation. **That is not necessarily a bug** if the domain model permits intermediate states and defines timeout, rejection, retry, and compensation handling.

A sound design **explicitly models and controls intermediate states** rather than claiming the whole process happens instantaneously when multiple services are involved.

## 9. Multi-Document Transactions: When Are They Needed?

Suppose we want to transfer funds between two accounts in the same database:

- Account A decreases by 50,000.
- Account B increases by 50,000.
- The combined balance remains unchanged if the transfer succeeds.

This is an example of an **invariant spanning multiple documents**. With two independent updates, the process could crash after debiting A before crediting B. A multi-document transaction can fit when supported by the engine and required by the business.

### MongoDB Transaction Example in mongosh

Assuming an `accounts` collection with documents:

~~~javascript
{ _id: "account-A", balanceMinor: NumberLong("200000") }
{ _id: "account-B", balanceMinor: NumberLong("100000") }
~~~

An illustrative example:

~~~javascript
const amount = NumberLong("50000");
const session = db.getMongo().startSession();

try {
  const accounts = session.getDatabase(db.getName()).accounts;

  session.withTransaction(() => {
    const debit = accounts.updateOne(
      {
        _id: "account-A",
        balanceMinor: { $gte: amount }
      },
      { $inc: { balanceMinor: -amount } }
    );

    if (debit.matchedCount !== 1) {
      throw new Error("Source account has insufficient funds or does not exist");
    }

    const credit = accounts.updateOne(
      { _id: "account-B" },
      { $inc: { balanceMinor: amount } }
    );

    if (credit.matchedCount !== 1) {
      throw new Error("Destination account does not exist");
    }
  });
} finally {
  session.endSession();
}
~~~

**Assumptions and limits:**

- The example assumes a MongoDB deployment configured to support transactions; not every standalone topology behaves identically.
- Its purpose is demonstrating two-document updates in one transaction, **not a complete accounting system design**.
- Monetary amounts must be stored and manipulated with appropriate numeric types. In JavaScript/`mongosh`, BSON operand construction and negation must match the actual API.
- The transaction callback may be re-executed when the driver retries transient transaction errors; **do not send emails, call payment gateways, or trigger external side effects inside the callback** without idempotency guarantees.
- Unknown commit outcomes, conflicts, and timeouts still require retry policies and status verification.
- Real financial systems require a dedicated ledger, idempotency, reconciliation, and auditing; a current balance never replaces journal history.

This example shows transactions provide a **technical atomicity scope** to protect a cross-document change. Yet DDD does not require merging two accounts into a single aggregate merely because a transfer transaction touches both.

### Do Not Use Transactions to Hide Overly Broad Aggregates

If every command in a system needs a transaction spanning dozens of collections and multiple shards, that may signal:

- Invariants have not been classified by scope.
- Workflows are trying to complete too many steps synchronously.
- Data is partitioned poorly for core operations.
- There is an opportunity to redesign aggregates using reservations, counters, or state machines.
- The model must weigh tradeoffs between strong consistency and availability/performance.

Transactions are valuable when genuinely needed, but expanding transaction scope increases contention and resource cost. **Business needs dictate consistency strength; consistency strength does not dictate business boundaries**.

## 10. Capacity-Limit Problem: Choosing Aggregates Around Contention Points

Suppose a ticketing service has only **one seat A12 for a showtime**. Invariant:

\[
\text{Valid bookings for }(showtimeId, seatId) \le 1
\]

If two requests book the seat concurrently:

~~~mermaid
sequenceDiagram
    participant C1 as Customer 1
    participant C2 as Customer 2
    participant DB as Storage
    C1->>DB: Check if A12 is available
    C2->>DB: Check if A12 is available
    DB-->>C1: Available
    DB-->>C2: Available
    C1->>DB: Create booking
    C2->>DB: Create booking
~~~

Reading first and inserting afterward is not enough. You can enforce uniqueness on `(showtimeId, seatId)` for active reservations, or design conditional writes on **one item representing the slot**:

~~~text
Key: SHOWTIME#S1 / SEAT#A12
status: AVAILABLE | HELD | SOLD
reservationId: ...
expiresAt: ...
version: ...
~~~

All operations competing for A12 go through the slot item, and a conditional update allows only one operation to transition `AVAILABLE → HELD` when eligible. **Slot/SeatReservation** can be a small aggregate representing the invariant “each seat may be held by only one party at a time.”

Still, you must decide:

- What happens to status when a hold expires?
- What if a user holds a seat and pays late?
- What if the payment callback arrives twice?
- What if the ticket is marked sold, then ticket issuance fails?
- Must multiple seats be held **all-or-nothing together**?

When a booking spans multiple seats and requires holding all of them simultaneously, the invariant shifts to **multiple slots/items**; a multi-item transaction or another atomic reservation mechanism may be needed. A per-seat boundary fits single-seat contention nicely, but does not automatically solve multi-seat bookings.

## 11. Unique Constraints Are Also an Invariant-Protection Tool

Some invariants are not arithmetic, but **uniqueness**:

- A SKU code appears at most once within a tenant.
- An external partner order is never imported into two internal orders.
- A seat cannot have two active reservations.
- An idempotency key never creates two accepted transactions.

If the DB supports unique indexes within the required scope, the index can enforce an invariant that query-before-insert in a service cannot protect under write contention.

MongoDB example on an unsharded collection:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, externalOrderId: 1 },
  { unique: true }
);
~~~

Create this index only if every order in that scope has a valid external ID and the business key is truly unique per tenant. If IDs from multiple partners can collide, include `providerId` or an appropriate namespace.

In a sharded collection, unique indexes are constrained by shard key choice and configuration; do not assume arbitrary global uniqueness.

### When Effective Status Determines Uniqueness

A booking can become `CANCELLED` or `EXPIRED`. You might consider a partial unique index on active held/sold states if the engine and topology support it. However, define clearly:

- Which statuses count as active?
- Should an expired reservation whose status has not yet been updated by a job block new bookings?
- Can `expiresAt` be used directly as a dynamic time-based partial index predicate?

**Current wall-clock time does not turn into a self-updating index condition.** To enforce “hold seat if existing hold has expired,” you need conditional write operations checking timestamp and status on the write path, or explicit slot cleanup/release workflows. TTL record deletion is a data lifecycle mechanism, not a complete solution for atomic seat booking.

## 12. Cross-Aggregate Workflows: Sagas and Intermediate States

When multiple aggregates belong to independent services/databases, a single ACID transaction in one database usually cannot cover the whole flow. A **saga** is a multi-step coordination pattern where each step updates locally and has a compensating action when needed.

Order placement example:

~~~mermaid
flowchart TD
    A["Create Order: PENDING"] --> B["Reserve Stock"]
    B --> C{"Stock reserved?"}
    C -->|No| D["Order: REJECTED"]
    C -->|Yes| E["Authorize Payment"]
    E --> F{"Payment accepted?"}
    F -->|No| G["Release Stock"]
    G --> H["Order: CANCELLED"]
    F -->|Yes| I["Order: CONFIRMED"]
    I --> J["Emit shipping event"]
~~~

Steps may execute in separate local transactions, but you must design **request identifiers, deadlines, retries, idempotency, and error handling**.

### Compensation Is Not a DB Rollback

If stock was reserved and payment fails, `Release Stock` is **a new business operation**. It can fail, be sent repeatedly, or arrive late. It does not erase the past like rolling back an uncommitted transaction.

Therefore:

- Each step needs durable state and an idempotency key.
- Timeout handling must distinguish **not executed**, **executed**, and **unknown outcome**.
- The saga needs recovery when a worker crashes between steps.
- Dead-letter queues, reconciliation, or operational intervention tools may be needed.
- When full compensation is impossible (e.g., an email was already sent), define sensible behavior instead of assuming every side effect can be rolled back.

### Orchestration and Choreography

- **Orchestration:** a coordinator tracks saga state and commands each step.
- **Choreography:** each service reacts to events and emits subsequent events, without necessarily using a central coordinator.

Either way, progress must be observable. For long workflows, orchestration often makes state and timeouts clearer; choreography can reduce coupling in some systems but becomes harder to trace as step counts grow.

## 13. Transactional Outbox: Tying Aggregate Changes to Event Emission

A classic bug:

~~~text
1. Save Order as CONFIRMED.
2. Publish "OrderConfirmed" to the message broker.
~~~

If the process crashes **after step 1 and before step 2**, the database recorded the confirmed order, yet consumers never receive the event.

Reversing the order:

~~~text
1. Publish event.
2. Save Order.
~~~

can let the broker deliver an event even though saving the `Order` failed, causing consumers to act on state that does not actually exist.

**Transactional outbox** closes this gap when an appropriate transaction is available:

~~~text
BEGIN TRANSACTION
  update Order aggregate
  insert OutboxEvent(OrderConfirmed)
COMMIT

Background publisher:
  reads unsent OutboxEvents
  publishes to broker
  records send result / retries
~~~

The transaction ensures **Order and outbox record** are saved or aborted together within supported scope. **Publishing the event to the broker** remains a separate step and can typically produce duplicates.

### Why Must Consumers Be Idempotent?

The publisher can deliver an event and crash before marking it `published`. On restart, it sends the event again. Therefore:

- Each event carries a stable `eventId`.
- Consumers record processed events or protect side effects with a business key.
- Downstream operations must tolerate duplicates.
- Include retry/backoff, monitoring for stale unsent events, and recovery paths.

**An outbox does not automatically provide end-to-end exactly-once delivery.** It primarily prevents losing events due to “DB committed but broker send failed,” combined with at-least-once delivery and receiver-side idempotency.

### What If the NoSQL Store Only Supports Single-Item Atomicity?

Consider:

- Embedding an unpublished event/marker inside the same aggregate item if size and lifecycle permit.
- Using change streams / CDC to observe committed changes.
- Using multi-item transactions if the DB supports them and limits fit.
- Designing a state machine with sweeping/reconciliation to detect incomplete steps.

Every option must prove it leaves **no gap between the business state change and the signal for the next step**. Writing two independent calls sequentially in application code is not sufficient.

## 14. Read Models and Projections Can Be Separated from Aggregates

An aggregate protects invariants during writes, whereas read APIs may need data aggregated from multiple aggregates. DDD/CQRS often separates **write models** and **read models** based on their needs.

For example, an order detail page needs:

- The order and its line items.
- Current product names/images.
- Payment status.
- Latest shipping location.
- Event timeline.

Always demanding an atomic snapshot across all those sources makes the system complex and expensive. One option is an event-updated **OrderDetailsProjection** with an explicit freshness policy.

~~~text
Order aggregate ─── OrderUpdated ─┐
Payment aggregate ─ PaymentUpdated ├──> OrderDetails read model
Shipment aggregate ─ ShipmentMoved ┘
~~~

A projection may lag briefly behind writes. That is often acceptable on a tracking page if timestamps and update states are clear. However, **never use a lagged read model to verify critical invariants** such as “sufficient payment captured to ship goods” when current authoritative state is required.

### A Question About Multi-Document Aggregates

“The `OrderDetails` page shows payment and shipment, so are they all one aggregate?” Not necessarily. **A read model joining multiple sources for display** does not change the consistency boundaries of the source aggregates.

## 15. Distinguishing Commonly Confused Consistency Types

### 15.1. Invariant Consistency ≠ Reading the Latest Replica

A conditional update on the primary can enforce `available >= 0`, while an API reading from a lagging replica may see stale values. That is **read consistency / replication lag**, separate from write atomicity.

If a user places an order and immediately views its status, the system needs an appropriate read-after-write policy; do not mistake a stale replica for a failed conditional update on the primary.

### 15.2. Atomicity ≠ Serializable Isolation

Committing a group of commands together does not guarantee all concurrent transactions are ordered as if executed one by one unless the DB's isolation level/semantics support it and code uses it properly. Understand write conflicts, snapshot isolation, predicate checks, and possible anomalies.

For example, two doctors are on call and at most one may leave call: if two transactions read the same snapshot and update **two different documents**, a **write skew** anomaly can occur under some isolation levels. Invariants spanning multiple documents need mechanisms such as a shared write point/conditional guard, locking, or engine-appropriate isolation—not merely “having transactions.”

### 15.3. Atomicity ≠ Strongest Durability

A write may be atomic while its survival after node failure depends on write concern/replication configuration. For example, MongoDB exposes write concern options; reading and writing with matching settings is part of data-guarantee design.

In critical business flows, specify:

- When is the application allowed to return “success”?
- What was committed, and at what acknowledgment level?
- If the client times out when the command might have committed, which ID is used to check status?
- During failover, how are freshness and durability guarantees preserved?

## 16. Types of Invariants and Choosing Where to Enforce Them

We can group invariants to see how they relate to aggregate boundaries:

| Invariant type | Example | Commonly considered mechanisms |
|---|---|---|
| **Single-value** | Quantity must be positive | Constructor/value object, validation |
| **Intra-aggregate** | Order total equals sum of lines | Domain root + atomic write/version |
| **Single-item/document** | `Stock.available` non-negative | Conditional atomic update |
| **Uniqueness** | One SKU per tenant | Unique index/conditional claim, properly scoped |
| **Cross-document in same DB** | Transfer between two accounts | Multi-document transaction / appropriate guard |
| **Cross-aggregate** | Order becomes `CONFIRMED` only when stock is held | Transaction or saga + explicit states |
| **Cross-service** | Payment and shipping | Saga, idempotency, outbox, and reconciliation |
| **Derived data** | Daily order count dashboard | Projection / eventual consistency with SLA |
| **Time-based invariant** | Reservation expires and is released | State machine, timeouts, conditional updates |

The same rule can be enforced by multiple mechanisms. What matters is **correctness under concurrency and failures**, not naming a design pattern.

## 17. Aggregate Boundaries Affect Throughput and Contention

Suppose every product in a store is saved in **one large document**:

~~~javascript
{
  _id: "inventory:tenant-a",
  items: [
    { sku: "sku-101", available: 100 },
    { sku: "sku-102", available: 250 },
    // Thousands of other SKUs...
  ]
}
~~~

The upside is updating multiple fields in the document atomically. However:

- The document can grow toward size limits.
- Writers updating different SKUs still contend on the same large document.
- Every change must manage the version of the same aggregate.
- Querying/loading a single SKU can become complex and costly.
- A large tenant can turn into a hotspot that adding shards alone will not solve.

If split into **one document per SKU per warehouse**:

~~~javascript
{
  _id: "tenant-a:warehouse-HCM:sku-101",
  available: 100,
  reserved: 0
}
~~~

Independent SKUs can be written in parallel much better. However, reserving **multiple SKUs atomically at once** now requires a transaction or a stateful reservation workflow with compensation, depending on requirements.

That is the core tradeoff:

\[
\text{Broad aggregate} \Rightarrow
\text{easier shared invariants, higher contention}
\]

\[
\text{Narrow aggregate} \Rightarrow
\text{easier distribution, requires multi-aggregate coordination}
\]

No single aggregate size fits every system. Measure **write workload, conflicts, document size, hot keys, and concurrent update requirements**.

## 18. Hot Aggregates and Horizontal Scaling Limits

A very popular SKU can receive thousands of reservation requests per second. If every operation must mutate the same strongly guarded document, a **hot aggregate / hot item** emerges.

Adding nodes or shards increases cluster-wide throughput, yet **does not multiply concurrent write capacity on a single item**. A hashed shard key distributes different items, while any single item still resides at one logical write point.

Mitigation approaches include:

1. **Rate-limiting reservation requests** for hot SKUs; protects the DB and maintains fairness.
2. **Per-SKU queues**, serializing updates in a controlled manner with idempotency and deadlines.
3. **Reservation pools/buckets** if stock can be partitioned while still guaranteeing total inventory and reconciliation.
4. **Preallocation**, distributing tickets/purchase slots into buckets using a proven strategy.
5. **Separating reads from writes** via caching for stale-tolerant views while updates go through the authoritative source.
6. **Reducing write amplification**, unnecessary indexes, and extra work on the reservation path.

Splitting stock into buckets is valid only if **zero overselling** is proven across the sum of buckets, covering allocation/rebalancing and retries. A standard eventually consistent distributed counter does not automatically guarantee strong stock invariants.

## 19. Aggregate Roots in Code: Protecting State-Transition Commands

A Java application might organize the domain layer as:

~~~java
public final class StockAggregate {
    private final String sku;
    private int available;
    private int reserved;

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (available < quantity) {
            throw new IllegalStateException("insufficient stock");
        }

        available -= quantity;
        reserved += quantity;
    }
}
~~~

These are **in-memory business rules**. They are valuable for expressing invariants, but **do not protect against races between two app instances** loading the same aggregate from the database.

If the repository does:

~~~text
load Stock(available = 5)
reserve(4)
save Stock(available = 1)
~~~

two concurrent processes can still accept two reservations while the database decrements stock only once.

The repository must uphold a **concurrency-safe persistence contract**, such as:

- Atomic conditional updates based on stock predicates.
- Version checks (compare-and-swap) when persisting the whole aggregate.
- Appropriate transactions when related records must also update.
- Unique/index constraints to prevent duplicate identities/reservations.
- Idempotency on retries.

DDD structures the rules; the **persistence adapter** must translate those rules into real guarantees in storage.

## 20. Spring Data MongoDB Example: Conditional Update from a Service

One way to perform non-negative stock deduction via `MongoTemplate`:

~~~java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import com.mongodb.client.result.UpdateResult;

public final class StockRepository {
    private final MongoTemplate mongoTemplate;

    public StockRepository(MongoTemplate mongoTemplate) {
        this.mongoTemplate = mongoTemplate;
    }

    public boolean reserve(String stockId, long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        Query query = Query.query(
            Criteria.where("_id").is(stockId)
                .and("available").gte(quantity)
        );

        Update update = new Update()
            .inc("available", -quantity)
            .inc("reserved", quantity)
            .inc("version", 1)
            .currentDate("updatedAt");

        UpdateResult result = mongoTemplate.updateFirst(
            query, update, "inventory"
        );

        return result.getMatchedCount() == 1;
    }
}
~~~

Here the repository provides an operation **combining the predicate and update in the same command**. It is not full aggregate persistence for every application; it is a focused operation with an explicit local constraint.

What a real system still needs:

- Properly scope `tenantId`, SKU, and warehouse; never rely solely on a client-supplied ID.
- Define handling for missing documents, duplicate requests, and DB errors.
- Choose BSON-compatible numeric types and guard against overflow.
- If a reservation is an entity with `reservationId`, protect reservation creation alongside the stock update within an appropriate atomic scope.
- Distinguish conflict/out-of-stock failures from infrastructure errors.
- Choose write concern and retry policies aligned with durability requirements.

## 21. In DynamoDB, How Is an Aggregate Typically Mapped?

DynamoDB uses **items** and primary keys consisting of a partition key and an optional sort key. A small aggregate can live in a single item and be guarded by a **ConditionExpression** on `UpdateItem` or `PutItem`.

Pseudocode example:

~~~text
UpdateItem(
  Key = { PK: "STOCK#tenant-a#sku-101" },
  ConditionExpression = "available >= :quantity",
  UpdateExpression =
    "SET available = available - :quantity,
         reserved = reserved + :quantity"
)
~~~

In practice, ensure update expressions, parameter values, and attribute existence checks match the exact API syntax used. The core idea is **check-and-update within one item**.

If an aggregate must store multiple items under the same partition key, look at **TransactWriteItems** when atomicity across items is required within service limits. You cannot assume “same partition means multiple `PutItem` calls are atomic together” if you invoke separate single-item APIs.

To create deduplicated reservations, you can use an item keyed uniquely by `reservationId` with a conditional put; if a stock item must also update simultaneously, design a two-item transaction or a matching stateful workflow.

**Key reminder:** DynamoDB has no arbitrary unique indexes across non-key attributes. When a business key other than the primary key must be unique, you typically design a guard/claim item with conditional writes or transactions.

## 22. In Cassandra and Redis, Do Not Infer Too Much from Transaction Syntax

### Cassandra

Cassandra supports conditional operations like `IF NOT EXISTS`/`IF` via lightweight transactions (LWT) within supported scope. This is useful when an operation requires compare-and-set, though its cost differs from normal writes and **it is not equivalent to an arbitrary ACID transaction across multiple partitions**.

A Cassandra `BATCH` does not share the same semantics as a general SQL transaction with full isolation and rollback across arbitrary operations. When using batches to coordinate rows, verify the exact atomicity, logging, and performance guarantees of the batch type and cluster topology.

### Redis

Certain Redis operations execute atomically with respect to keys in supported scope, such as Lua scripts on a single instance or conditional commands. However:

- Redis Cluster imposes key/hash-slot restrictions on multi-key operations.
- Command atomicity does not cover events sent to a broker or mutations in another database.
- Durability and failover depend on persistence and replication configuration.
- Using Redis as a **distributed lock** does not by itself prove invariants in another storage system cannot be violated.

Do not design aggregates based on the label “NoSQL has atomic commands” without analyzing **key scope, topology, retries, and the truly authoritative data source**.

## 23. Aggregate Boundaries, Sharding, and Partition Keys

In distributed NoSQL databases, the partition/shard key determines **which data is colocated** and which operations require fan-out or distributed transactions.

For example:

~~~text
PK = TENANT#tenant-a#ORDER#order-101
SK = METADATA

PK = TENANT#tenant-a#ORDER#order-101
SK = LINE#L1

PK = TENANT#tenant-a#ORDER#order-101
SK = LINE#L2
~~~

This colocates items of one order under the same partition key in a key-value/document model, making related reads convenient. However:

- **Colocation** does not automatically make updates across multiple items atomic.
- An overly large aggregate can create a hot partition.
- Querying across multiple aggregates may span many partitions.
- Transactions and uniqueness may have restrictions tied to the shard key.

A practical design choice is **defining aggregate IDs and tenant IDs explicitly**, then picking a partition key optimized for frequent operations on the aggregate. Still, if one tenant generates millions of writes per second, using `tenantId` alone as the partition key easily causes load skew.

### Moving an Aggregate Across Partitions Is Non-Trivial

If a shard key includes mutable attributes, migrating data can be complex. Prefer immutable keys and plan migration/rehashing rules carefully.

Do not use a volatile business key as a long-term partition key or primary key without a clear reason and change plan.

## 24. Handling Errors and Retries at the Right Boundary

An operation on an aggregate can encounter:

| Situation | Possible meaning | Handling direction |
|---|---|---|
| Condition not matched | Insufficient stock or version changed | Return business error, re-read if needed |
| Duplicate key | An identifier/reservation already exists | Distinguish same-intent retry from real conflict |
| Write conflict | Two transactions/states collided | Bounded retry per contract and inspect state |
| Timeout before response | Command may or may not have committed | Look up by operationId/idempotency key |
| Node failover | Read/write behavior and freshness may shift | Driver retry policy, write concern, reconciliation |
| Redelivered event | Consumer receives the same event multiple times | Dedupe/idempotent apply |
| Incomplete saga | Some local steps finished | Resume/compensate from durable state |
| Lagged projection | Read model does not yet reflect recent writes | Monitor lag, display appropriate status |

Correctness must be defined for **every failure case**, not only when the happy path runs sequentially once.

### Operation IDs Must Survive Retries

If a client retries a stock reservation after a timeout, it must reuse **the same reservation/operation ID** for the original intent. If every retry generates a new ID, the server cannot tell a retry apart from a new order.

On the server side, enforce uniqueness of the operation ID and store the resulting outcome/reference. If a request reuses the same ID with a different payload, enforce a conflict-rejection policy.

## 25. Common Counter-Examples and Myths

**“All data read together is one aggregate.”** A composite read page can combine multiple aggregates; read models do not dictate transaction boundaries.

**“One aggregate must always equal one document.”** That is a convenient mapping when it fits. An aggregate is a domain decision; storage may dictate multi-document transactions or a different layout.

**“If transactions support multiple documents, aggregates are unnecessary.”** Transactions provide part of technical atomicity; they do not express domain state rules, ownership, or invariants.

**“Atomic updates mean stock is always non-negative.”** Without the `available >= quantity` condition, an atomic update can still write negative numbers.

**“A version field in Java prevents concurrent updates.”** Versions only help when included in the **write predicate** and when write results are checked.

**“A unique index automatically makes order creation idempotent.”** An index blocks duplicate business keys; retries also require returning the prior outcome, comparing payloads, and managing operation ID lifecycles.

**“With sagas, every step rolls back like a transaction.”** Compensation is a new business action that can fail and requires retries and reconciliation.

**“Saving to the DB in a transaction and then sending an event is atomic across both.”** External broker calls sit outside the DB transaction unless coordinated specially. Transactional outbox is commonly used to bridge this gap.

**“Embedding everything in one document is always fastest.”** Large documents and contending writers can hurt throughput, create hotspots, or hit size caps.

**“Splitting into multiple aggregates forces eventual consistency.”** Not strictly. Multi-item/document transactions can be used when needed and supported, though cost and scope must be weighed.

**“Same partition means same transaction.”** Colocation helps certain operations, yet does not automatically turn separate writes into one atomic operation.

**“Once an event is received, downstream executes it only once.”** Brokers and consumers can retry; idempotency is required so business effects are never doubled.

## 26. Synthesis Scenario: An Order with Three SKUs

Suppose a customer orders 2 of A, 1 of B, and 3 of C. The system has:

- `Order` aggregate managing line items, total, and status.
- `Stock(A)`, `Stock(B)`, and `Stock(C)` as three separate inventory aggregates.
- `Payment` as another aggregate or external service.

Requirement: **never confirm the order unless all three SKUs are reserved in full**.

### Option A — Transaction Spanning Same-Store Data

If all three stock documents and the order lie within a transaction scope supported by the DB:

~~~text
BEGIN TRANSACTION
  Reserve 2 A via conditional update
  Reserve 1 B via conditional update
  Reserve 3 C via conditional update
  Update Order to CONFIRMED
COMMIT
~~~

If any SKU lacks stock, abort the transaction. None of the stock or order updates commit partially.

The benefit is tightly guarding the rule in one transaction; the tradeoff is contending across multiple aggregates, longer commits, conflicts, and higher cost. If an external payment gateway is involved, the DB transaction **does not cover** that gateway.

### Option B — Reservation Workflow

~~~text
Order: PENDING_STOCK
   |
   +--> Reserve A (reservationId = order-101:A)
   +--> Reserve B (reservationId = order-101:B)
   +--> Reserve C (reservationId = order-101:C)
   |
   +--> If all succeed:
   |      Order: STOCK_RESERVED
   |
   +--> If any step fails:
          Release created reservations
          Order: REJECTED
~~~

Pros: each stock aggregate stays independent and steps can coordinate across systems. Tradeoffs: intermediate states exist and compensation logic is required on failure.

If using Option B, do not display `CONFIRMED` to the customer before confirmation conditions are met. Define reservation expiration, compensation failures, and saga recovery after worker restarts.

### Option C — One Very Broad Store/Inventory Aggregate

Embedding all inventory in one huge document to deduct all SKUs together simplifies atomicity, but creates hotspots and scaling limits. This option only makes sense when scale and access needs truly fit, and should not be treated as the default.

## 27. Self-Check Exercises

### Exercise 1 — Order Total

`Order` has a `lines[]` array and `totalMinor`. Two concurrent requests arrive: one adds a line item, the other applies a discount.

**Question:** if both read version 7 and overwrite the full document without checking version, what can happen? What protection fits?

**Reasoning:** one request can overwrite the other's change, leaving the total and discount mismatched. The domain root enforces invariants during calculation, while storage needs optimistic version checks, conditional updates, or suitable atomic operations.

### Exercise 2 — One Seat, Two Customers

Two customers book seat A12 for the same showtime concurrently. Each request queries “is the seat free?” and then inserts a booking.

**Question:** is wrapping just the booking insert in a transaction enough without a unique/conditional guard?

**Reasoning:** not necessarily. You must prevent two active bookings for the same slot using a key/constraint or a state item conditionally updated within an appropriate atomicity scope. Reading “available” beforehand does not prevent races.

### Exercise 3 — Funds Transfer

Transfer 50,000 from A to B, where A and B are in two documents. After debiting A, the application crashes.

**Question:** what failure occurs without a transaction or compensation/reconciliation flow? How do you solve it?

**Reasoning:** a partially completed transfer occurs. If both live in a DB with suitable transactions, use a transaction; across independent systems, use a ledger/transfer workflow with durable state, idempotency, and reconciliation rather than assuming two independent writes behave atomically.

### Exercise 4 — Confirmation Email

`Order` is `CONFIRMED`, yet no confirmation email is sent because the worker crashed between writing the DB and sending the message.

**Question:** what gap does an outbox close? Why must the consumer still be idempotent?

**Reasoning:** writing `Order` and the event record in the same transaction leaves a durable record to publish after commit. Because the publisher may send duplicates on retry, the consumer must guard against double execution.

### Exercise 5 — Scaling Inventory

A tenant has 100,000 SKUs. Every SKU is embedded in one `inventory:tenant-a` document for atomic updates.

**Question:** does this design fit 1,000 requests/second updating independent SKUs?

**Reasoning:** it risks hitting document size limits and heavy contention. Split aggregates by SKU/warehouse and use transactions or reservation workflows for multi-SKU orders.

### Exercise 6 — Idempotency

A client sends `reserve(2, id=req-55)`. The server reserves stock successfully, but the client times out and resends the same ID.

**Question:** does checking `available >= 2` alone prevent reserving twice?

**Reasoning:** no. You need a mechanism recording that `req-55` was already applied along with its outcome or resolved state; retries must produce no additional effect. Non-negative guards and idempotency are two distinct layers.

## 28. Process for Choosing Aggregate Boundaries by Invariants and Storage

When designing a NoSQL entity, follow this sequence:

1. **Write invariants in plain sentences.** “No two active bookings for the same seat,” “`available` is non-negative,” “`total` equals the sum of line items.”
2. **Identify the states each invariant involves.** One field, multiple fields in one entity, multiple entities, multiple aggregates, or multiple systems?
3. **Define when they must hold.** Immediately after each write, or within an acceptable window?
4. **Choose the aggregate root and business commands.** Which commands may create/transition state? Who owns the invariant?
5. **Map against DB atomicity scope.** Single document/item, conditional write, unique constraint, multi-document transaction, or eventual workflow?
6. **Choose storage layout.** Embed when small with shared lifecycle; reference/split items when distribution or independent access is needed.
7. **Design concurrency control.** Atomic predicates, versions, transaction conflicts, uniqueness, and idempotency.
8. **Design cross-aggregate coordination.** Transactions if needed and feasible; sagas/outbox/events when workflows span multiple steps or systems.
9. **Design failure handling.** Timeouts, unknown commits, retries, duplicates, compensation, and data repair.
10. **Measure real limits.** Throughput, hot aggregates, contention, latency, transaction cost, document size, and recovery capability.

A design decision record might look like:

~~~yaml
aggregate: Stock
root: StockItem
identity: [tenantId, warehouseId, sku]
invariants:
  - "available >= 0"
  - "reserved >= 0"
commands:
  - reserve(quantity, reservationId)
  - release(reservationId)
storage:
  unit: "one document per tenant + warehouse + SKU"
  atomicity: "conditional single-document write"
concurrency:
  guard: "available >= quantity"
  versionField: version
idempotency:
  key: reservationId
  policy: "duplicate request returns existing reservation result"
crossAggregate:
  orderIntegration: "reservation workflow"
  completion: "Order confirmed only after all stock holds succeed"
observability:
  - insufficientStockRate
  - duplicateReservationCount
  - pendingReservationAge
~~~

This is an **illustrative design contract**, not a configuration that MongoDB or a framework enforces automatically. In particular, `idempotency` becomes a real guarantee only when backed by appropriate data structures and atomic operations.

## 29. Connecting DDD Thinking and NoSQL

You can summarize the relationship with a diagram:

~~~mermaid
flowchart TD
    A["Business invariant to protect"] --> B["Aggregate boundary"]
    B --> C["Commands through aggregate root"]
    C --> D{"What scope does the invariant span?"}
    D -->|"One document/item"| E["Atomic/conditional update + version"]
    D -->|"Multiple documents in same DB"| F["Engine transaction/guard"]
    D -->|"Multiple aggregates or services"| G["Workflow/saga + outbox + idempotency"]
    E --> H["Handle concurrent requests and retries"]
    F --> H
    G --> H
    H --> I["Verify invariant under failures and concurrent load"]
~~~

**Aggregates answer “what must be consistent together for the business?”; storage atomicity answers “over what scope can the database execute atomic changes?”.** When the two boundaries align, an update can be both simple and safe. When they do not, the architecture must select transactions, reshape the storage model, or design a stateful workflow with compensation. Sound choices rest on invariants, concurrency, and failure behavior—the foundation for using NoSQL flexibly while keeping data trustworthy.
