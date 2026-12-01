# Cross-Record Constraints and Choosing Transaction Boundaries

## 1. The Problem: Every Individual Record Is Valid, Yet the Whole System Is Wrong

In a NoSQL system, read/write operations can span multiple documents, items, partitions, collections, or services. Every individual record may look valid on its own, yet **the relationship between them** no longer satisfies business rules.

Suppose a store has one unit in stock for product `BK-01`:

```text
Inventory:
  sku: BK-01
  available: 1

Orders:
  no confirmed orders yet
```

Two customers both click **Place Order**. Both requests read `available = 1` and both attempt to:

1. Create an order with status `CONFIRMED`.
2. Deduct stock by one.
3. Return an order confirmation message.

If these operations are not coordinated properly, any of the following can happen:

- Two orders are confirmed even though only one unit existed.
- Stock is deducted to `0` while two orders exist.
- Stock decreases without an order because order creation failed.
- An order exists without stock decreasing because the inventory update failed.
- The client times out after writing and retries, creating another order or deducting stock a second time.

Even though `Inventory` and each `Order` have valid JSON schemas, the system broke a **cross-record invariant**.

This lesson belongs to the **Transactions and Atomicity** chapter in **Database NoSQL**, focusing on the architectural question:

> **Which pieces of data must change as one consistent unit, and where should we draw the transaction boundary to protect that constraint without incurring excessive overhead?**

### Learning Objectives

After this lesson, you will be able to:

1. Express business invariants as conditions that must hold after every accepted operation.
2. Classify constraints scoped to one record, one aggregate, one partition, multiple records, and multiple services.
3. Recognize race conditions, lost updates, write skew, phantoms, duplicate requests, and unknown commit outcomes.
4. Distinguish **atomicity**, **isolation**, **consistency**, and **durability** within real NoSQL boundaries.
5. Choose among atomic conditional writes, CAS, multi-item transactions, guard records, or compensating workflows.
6. Understand applicability limits across MongoDB, DynamoDB, Cassandra, Redis, and graph databases.
7. Design transaction boundaries around invariants, hot keys, partitioning, and access patterns.
8. Combine idempotency, outboxes, retries, reconciliation, and concurrent-history testing.

## 2. What Is a Business Invariant That Must Always Hold?

An **invariant** is a condition defining a valid system state. Whenever a business operation is accepted, the resulting state must continue satisfying all relevant invariants.

Examples:

| Problem | Invariant |
|---|---|
| Inventory | Total confirmed orders never exceed allocatable stock |
| Ticket booking | Held + sold seats never exceed capacity |
| Wallet | Balance is non-negative, unless the product permits an overdraft limit |
| Money transfer | Debits and credits conserve total value within accounting scope |
| Single-use coupon | Each coupon code is claimed at most once per policy |
| Unique username | No two valid accounts share the same normalized username |
| Membership | A `(workspaceId, userId)` pair has at most one active membership |
| On-call staffing | Every shift must have at least one staff member on call |
| Scheduling | No two exclusive bookings overlap in time on the same resource |
| Member cap | `activeMembers <= maxMembers` under consistent definition |
| Payments | One logical payment request is never charged twice |
| Order workflow | Never confirm an order unless its corresponding reservation is valid |

### 2.1. Express Invariants as Concrete Formulas

For quotas:

\[
0 \leq used \leq limit
\]

For tickets:

\[
confirmedSeats + activeHolds \leq capacity
\]

For transferring funds between accounts A and B, ignoring fees:

\[
balance_A + balance_B = constant
\]

For a coupon code:

\[
\operatorname{count}(\text{claims by couponCode}) \leq 1
\]

For the at-least-one-on-call rule:

\[
\sum_{i \in staff} \mathbf{1}(onCall_i) \geq 1
\]

For exclusive bookings:

\[
\forall b_i,b_j,\ i\neq j:
\quad
resource_i = resource_j
\Rightarrow
interval_i \cap interval_j = \varnothing
\]

Formulas clarify **which data must be observed and modified together**.

### 2.2. Distinguish Invariants from Display-Only Data

Suppose an order saves its total amount and the system also maintains an `orders_by_customer` table to render purchase history. A history table lagging by a few seconds may still satisfy business requirements if the source order is authoritative and the UI accounts for lag.

By contrast, if `inventory.available` and valid reservations diverge so the system oversells stock, that breaks a core invariant.

Not every relationship needs to be **strongly consistent**. The key is distinguishing:

- **Hard constraints:** must never break after commit; require strict enforcement mechanisms.
- **Eventually convergent conditions:** allow bounded temporary divergence with repair mechanisms.
- **Projections / read models:** rebuildable from the source of truth; never relied upon arbitrarily for hard business decisions.
- **Reporting / analytics:** typically tolerate lag relative to transactional systems under separate SLAs.

## 3. Classifying by Data Scope Requiring Protection

### 3.1. Single Record

Example quota document:

```json
{
  "_id": "quota:tenant17",
  "used": 7,
  "limit": 10,
  "revision": 4
}
```

If both `used` and `limit` live in one document and the database supports atomic conditional updates on a document, the invariant `used <= limit` can be protected in **one operation**.

### 3.2. Single Aggregate

An **aggregate** is a cluster of data forming one business consistency unit, potentially containing multiple fields or nested objects.

Example shopping cart:

```json
{
  "_id": "cart:U42",
  "items": [
    { "sku": "BK-01", "quantity": 2 },
    { "sku": "PN-02", "quantity": 1 }
  ],
  "maxLines": 20,
  "revision": 9
}
```

If the whole aggregate fits in one document, a single-document atomic update suffices for certain invariants. If each line item is split into its own record, you must redefine the transaction boundary or accept an appropriate workflow.

**Aggregate does not equal partition**: an aggregate is a business boundary, whereas a partition is a storage-distribution boundary. Some systems hold many aggregates in one partition; conversely, an aggregate might span partitions.

### 3.3. Single Partition

Some NoSQL stores offer special guarantees for operations within **a single partition/row** or items sharing a partition key. Even so, the word “partition” does not automatically define transaction semantics.

Check the exact product specifications:

- Are atomic batches supported within a single partition?
- Do conditional updates evaluate per item or across the set?
- Is isolation equivalent to serializable?
- Are there duration and mutation-count limits?
- Do replication or multi-Region setups alter guarantees?

Never infer from two records sharing a partition key that they automatically commit together atomically as a transaction.

### 3.4. Multiple Records, Collections, Partitions, or Tables

An order may require updating:

```text
InventoryItem(BK-01)
Reservation(R100)
Order(O100)
IdempotencyLedger(REQUEST-42)
```

The invariant spans multiple items. If they must commit or fail together, you need a transaction **that genuinely covers those items**, or you must change the data model or business definition.

### 3.5. Multiple Services or Multiple Storage Systems

An order request may also touch:

```text
Orders DB
Inventory DB
Payment gateway
Message broker
Email provider
```

A local transaction in Orders DB does not cover the payment provider or broker. Without a distributed transaction supported across all participants, you need a **stateful workflow** (saga, reservations, outbox, compensation) and an exact definition of when the order counts as “confirmed.”

### 3.6. Boundary Decision Diagram

```mermaid
flowchart TB
    U["A business operation"] --> I["Invariant to protect"]
    I --> S{"Do all fields fit in 1 item?"}
    S -->|Yes| A["Atomic conditional update / CAS"]
    S -->|No| B{"Fits in 1 supported transaction?"}
    B -->|Yes| C["Transaction + conditions + matching isolation"]
    B -->|No| D{"Can remodel to share a guard?"}
    D -->|Yes| E["Guard record / reservation / conditional counter"]
    D -->|No| F["Multi-step workflow, states, outbox, compensation"]
    A --> G["Test concurrency and retries"]
    C --> G
    E --> G
    F --> G
```

This diagram guides thinking; it does not guarantee every problem can be solved by a single guard or perfect compensation.

## 4. Distinguishing Atomicity, Isolation, Consistency, and Durability

In databases, ACID is commonly summarized as:

| Letter | Content | Practical Question |
|---|---|---|
| **A — Atomicity** | A group of changes applies as an all-or-nothing unit per contract | If step 2 fails, does step 1 roll back? |
| **C — Consistency** | A valid transaction preserves constraints enforced by system/app | Who enforces the invariant—the database or application logic? |
| **I — Isolation** | Concurrent transactions observe/interact per deterministic semantics | Can two transactions reading the same condition and writing different records both commit? |
| **D — Durability** | Acknowledged changes survive per failure model and ACK contract | After power loss or failover, which writes remain? |

**Having atomicity does not mean having serializability.** A transaction can commit two operations atomically yet still suffer write skew if parallel transactions read a shared global condition and write to disjoint records under insufficient isolation.

**ACID Consistency** is also not the same concept as “read consistency levels” or consistency between replicas. Similar words, different layers.

### 4.1. When Is a Single Atomic Operation Enough?

Suppose a quota sits inside one item:

```text
UPDATE quota:tenant17
SET used = used + 1
ONLY IF used < limit
```

If the database enforces condition and mutation atomically on the item, this item's invariant holds under contention. You do not need a multi-item transaction just to increment one number.

Yet if the operation must also create a new `Job` corresponding to the claimed quota, there is a risk:

```text
Quota increment succeeds
Job insert fails
```

Now quota is consumed without any job. You need a transaction spanning quota and job, or a lease/reservation model supporting reclamation and reconciliation.

### 4.2. A Transaction May Protect Part of the Flow, Not the Rest

Suppose a transaction contains:

```text
Update Inventory
Insert Order
Commit
```

If after commit the application calls a payment gateway and payment fails, the DB transaction already committed. **There is no automatic rollback over a network API outside the database.**

The problem must be staged explicitly:

```text
Order PENDING
 -> Inventory RESERVED
 -> Payment AUTHORIZED
 -> Order CONFIRMED
```

These steps belong to a workflow, not one giant DB transaction.

## 5. Race Conditions: Read-Check-Write Is Not Enough

Example of two requests ordering one remaining unit:

```text
Inventory: available = 1
Request A: read(available=1)
Request B: read(available=1)
Request A: if available>=1 -> insert Order A
Request B: if available>=1 -> insert Order B
Request A: write available=0
Request B: write available=0
```

The outcome can be two confirmed orders and inventory at 0.

This bug occurs even though the document never holds a negative number. **The cross-record invariant broke**, not just a single final field value.

### 5.1. Lost Update

Two clients read `revision=5` and both edit the document:

```text
A reads cart v5
B reads cart v5
A writes cart v6 with new item
B writes cart v6 from stale snapshot, wiping out A's item
```

Using optimistic concurrency control:

```text
UPDATE cart
ONLY IF revision = 5
SET content = newContent, revision = 6
```

One client succeeds; the other gets a conflict. Yet CAS protects **only this cart record**. It does not guard constraints linking inventory or orders.

### 5.2. Write Skew

Two transactions read overlapping records to verify a global condition, then write to **disjoint records**. Both may commit under certain isolation models and violate the invariant.

See the on-call doctors example in Section 9.

### 5.3. Phantom / Predicate Anomaly

A transaction checks:

```text
SELECT count(bookings overlapping interval) = 0
```

while another transaction inserts a new booking for the same time window. If the database lacks predicate/range protection or serializability, both can observe “free” and both book.

This is not merely about whether transactions exist: **the read predicate over a result set** must also be protected against matching inserts.

### 5.4. Duplicate Requests and Unknown Commits

A client sends a request; the server commits, yet the response is lost. The client retries and risks creating a second order even though the first succeeded completely.

The solution requires an **idempotency key**, transactions/conditional creates, and outcome lookup. Atomicity of a stock-deduction command **does not stop retries of the same business intent**.

## 6. Model Cross-Record Invariants from Business Rules

Before picking a transaction mechanism, write an **invariant and ownership table**.

Example:

| Invariant | Involved Data | Source of Truth | Commit Condition |
|---|---|---|---|
| Never oversell stock | Inventory + reservations/orders | Inventory / reservation ledger | Never grant reservation without sufficient available stock |
| Single-use coupon | Coupon claim + order | Unique claim key | Claim by code succeeds exactly once |
| One membership per user | Membership + user index | Membership key | Never create duplicate natural keys |
| Shift always staffed | Shift + staff assignments | Shift aggregate | Never move last on-call person to off-call |
| Non-overlapping bookings | Resource + booking intervals | Booking allocation | Never accept two overlapping intervals |
| Value-conserving transfer | Account A + Account B + ledger | Financial ledger / Accounts | Debits and credits balance |
| Resource quota | Tenant quota + jobs | Quota / leases | Never issue more tokens than quota |

For each invariant, answer:

1. **Who owns the authoritative data?**
2. Can the condition fit inside **one record**?
3. Which writers can mutate related data?
4. How strong must consistency be when returning success?
5. If the invariant is temporarily unsettled, is returning `PENDING` acceptable?
6. What time bounds apply for reconciliation or compensation?
7. During faults/timeouts, could retries duplicate effects?

### 6.1. Transaction Boundaries Are Consistency Boundaries, Not Screen Boundaries

A “Create Order” API request might invoke several domain services, yet that does not mean one transaction should span every service.

Conversely, a UI screen might show only one quota field, yet incrementing quota must consider all running jobs. Transaction boundaries are dictated by **invariants that must hold simultaneously**, not screen layouts or microservice boundaries.

## 7. Strategy 1: Co-Locate Data into One Atomic Write Unit

Sometimes the cleanest way to cut complexity is reshaping the data model.

### 7.1. Cart State in One Document

```json
{
  "_id": "cart:U42",
  "items": [
    { "sku": "BK-01", "quantity": 2 },
    { "sku": "PN-02", "quantity": 1 }
  ],
  "maxDistinctItems": 20,
  "revision": 9
}
```

If the invariant is at most 20 distinct line items, this document can be updated via single-document atomic update/CAS. That is far simpler than spreading 20 items across partitions and counting/checking across them.

### 7.2. Strengths

- Fewer network round trips.
- Avoids multi-record transactions when invariants fit inside one document/item.
- Simpler read/write logic.
- Supports conditional updates filtering on state/version.
- Easy to check invariants before and after each mutation.

### 7.3. Never Merge Blindly

A single document can become:

- **A hot item:** many requests updating the same record cause contention.
- **Too large:** exceeds item/document size limits or inflates network/write amplification.
- **An unbounded aggregate:** member or task arrays growing without limit.
- **Hard to authorize:** elements belonging to different owners.
- **Hard to partition:** all tenants or projects bottlenecked on one key.
- **Hard to query independently:** fields needing separate indexing strategies.

For example, “stuff a tenant's million orders into one document for atomicity” is completely impractical in most NoSQL stores.

### 7.4. Aggregate Selection Rule

Group data that **must change together frequently** and has a **bounded growth profile**. Never cram everything *merely related* into one place just to avoid all transactions.

A customer may have millions of orders. Customer and orders are related, yet they should never live inside one giant aggregate.

## 8. Strategy 2: A Guard Record for Global Conditions

An invariant may span many child records yet **be represented by a single coordinating record**.

### 8.1. Quota as a Guard

```json
{
  "_id": "quota:tenant17",
  "limit": 10,
  "used": 7,
  "revision": 27
}
```

A new job is granted only when:

```text
IF used < limit:
    used = used + 1
```

Creating the job must also bind to that quota reservation. If incrementing the guard and inserting the job must succeed together, wrap them in a small transaction:

```text
TX:
  UPDATE quota:tenant17 IF used < limit, SET used = used+1
  INSERT job:JOB-900 IF NOT EXISTS
  INSERT requestLedger:R-42 IF NOT EXISTS
COMMIT
```

Without multi-record transactions, use a **lease/token reservation** in the guard paired with a well-defined job-creation/release and reconciliation mechanism.

### 8.2. Avoiding Write Skew with a Shared Guard

Suppose a shift requires at least one doctor. Instead of letting two transactions update doctor records independently, both must update or lock a shared `shift:2026-11-14` record tracking active staff count.

```json
{
  "_id": "shift:night-42",
  "activeOnCall": 2,
  "revision": 15
}
```

When someone goes off call:

```text
TX:
  UPDATE shift:night-42
    IF activeOnCall > 1
    SET activeOnCall = activeOnCall - 1

  UPDATE staffAssignment:
    IF onCall = true
    SET onCall = false
COMMIT
```

Both transactions contend on updating **the same shift record**; neither request can drive `activeOnCall` to 0 if the condition executes atomically within the transaction.

However, the guard stays accurate only if **every write path**—adding/removing staff, swapping shifts, data-fix jobs, imports—updates it via the exact same protocol.

### 8.3. Guards Can Become Hotspots

A system-wide guard throttles throughput and spikes retries. Choose **the narrowest scope for the invariant**:

- One guard per product for inventory.
- One guard per tenant for tenant quotas.
- One guard per shift.
- One guard per room/resource for bookings.

Never create a global guard unless the invariant is genuinely global.

### 8.4. Do Not Confuse a Guard with an Eventually Consistent Counter

If `activeOnCall` updates via asynchronous events and can lag, using it to approve taking the last staff member off call can fail. **A guard enforcing an invariant must have strong guarantees**, not read-model lag.

## 9. Write Skew: The On-Call Doctors Problem

Suppose two records:

```text
Doctor A: onCall = true
Doctor B: onCall = true
```

Invariant:

\[
count(onCall = true) \geq 1
\]

Both doctors try to go off call:

| Step | Transaction T1 | Transaction T2 |
|---|---|---|
| T1 | Reads A and B both on call | |
| T2 | | Reads A and B both on call |
| T3 | Sees 2 on call: takes A off call | |
| T4 | | Sees 2 on call: takes B off call |
| T5 | Writes `A.onCall=false` | |
| T6 | | Writes `B.onCall=false` |
| T7 | Commit | Commit |
| Final | A=false, B=false | Invariant broken |

If isolation lets both transactions view an older snapshot and commit **disjoint write sets**, each transaction remains atomic while the global invariant fails.

### 9.1. Why Don't Transactions Fix This Automatically?

Because the two transactions do not write to the same record. Some databases do not detect conflicts solely from two transactions reading overlapping records.

That is why you cannot simply write:

```text
BEGIN TRANSACTION
  count = COUNT(onCall doctors)
  if count > 1:
      update own onCall = false
COMMIT
```

and declare it “safe.”

### 9.2. Resolution Approaches

1. **True serializable isolation** when supported appropriately by the product; handle aborts/retries.
2. **A shift guard record** with a conditional decrement and assignment update in the same transaction.
3. **Locking or coordinating** shift staff via a primitive guaranteed by the database/infrastructure.
4. **Single-owner model**: one aggregate representing the entire shift's assignments if size and access patterns fit.

Each option trades off contention, scale, latency, and recoverability. Never replace two records with an eventually consistent counter and claim concurrency is solved.

## 10. Phantoms and Uniqueness: Checking “Does Not Exist” Is a Constraint

### 10.1. Unique Username

Two requests register username `alice` concurrently:

```text
A: QUERY users WHERE normalizedUsername='alice' -> none
B: QUERY users WHERE normalizedUsername='alice' -> none
A: INSERT user U1 username='alice'
B: INSERT user U2 username='alice'
```

Without a unique constraint or create-if-absent on a shared key, both users can be created even if each request checked inside its own transaction.

### 10.2. Using a Natural Key as the Enforcement Point

One pattern:

```text
username-claim:alice -> { userId: U1 }
```

Create user and claim in a transaction:

```text
TX:
  PUT username-claim:alice IF NOT EXISTS
  PUT user:U1 IF NOT EXISTS
COMMIT
```

If both requests target `username-claim:alice`, at most one succeeds under guaranteed conditional creation. If you claim first and create the user in a separate step, crashes can leave orphaned claims; use a transaction or recovery workflow.

### 10.3. Normalize Before Building Keys

If business rules treat `Alice`, `ALICE`, and `alice` as identical, normalize deterministically:

```text
normalizedUsername = normalizeUsername(input)
key = "username-claim:" + normalizedUsername
```

Normalization rules must specify Unicode normalization, case folding, whitespace, and character policies. Never let two services normalize differently and produce two distinct keys.

### 10.4. Unique Indexes and Scope

Some databases support unique indexes on a collection. Check:

- Is uniqueness collection-wide or scoped per partition?
- Should uniqueness hold per `tenantId + username` or globally?
- How are null/missing values and collations handled?
- Does the index have restrictions in sharded deployments?
- Do creating the user and auxiliary records still need a transaction?

**Uniqueness on one field does not automatically make the whole registration workflow atomic.**

## 11. Time-Interval Booking: Predicate Constraints Are Harder Than Equality

Suppose a meeting room cannot have overlapping bookings:

```text
Room R1:
  Booking A: 09:00–10:00
  Booking B: 10:00–11:00
```

Two concurrent requests:

```text
T1: wants 11:00–12:00
T2: wants 11:30–12:30
```

Both query for overlaps, find none, and insert bookings into **two separate records**.

### 11.1. Overlap Formula

Using half-open intervals `[start, end)` with `start < end`, two intervals overlap iff:

\[
start_A < end_B
\quad \land \quad
start_B < end_A
\]

Half-open intervals allow one booking ending at 10:00 and the next starting at 10:00 **not** to be treated as overlapping.

Boundary definitions are business decisions requiring consistent time zones and precision.

### 11.2. Query-Then-Insert Is Not Enough

```text
BEGIN
  overlaps = SELECT bookings WHERE
      resourceId = R1 AND start < newEnd AND end > newStart

  if overlaps empty:
      INSERT booking(...)
COMMIT
```

If the system lacks predicate protection or fails to serialize concurrent transactions for the same resource, double-booking can occur.

### 11.3. Design Options

- Use **serializable transactions** or specialized exclusion constraints where supported.
- Use a **resource guard** that every booking/cancellation transaction must write/lock.
- Discretize time into **slot IDs** claimed conditionally; check granularity and slot count to avoid misaligned bookings.
- Keep a bounded resource's schedule in a small aggregate updated atomically.
- Use a booking coordinator service serializing by `resourceId`, with leases/fencing and recovery.

Never rely on a TTL-based distributed lock while ignoring stale workers writing after lease expiry. Require fencing tokens or contract-enforced stale-writer rejection.

## 12. Money Transfer Between Two Accounts: A Two-Record Boundary

Suppose:

```text
Account A: balanceMinor = 100000
Account B: balanceMinor =  50000
Transfer T42: move 30000 from A to B
```

Invariants:

\[
balance_A + balance_B = 150000
\]

and per policy:

\[
balance_A \geq 0
\]

If the system debits A to 70,000 and crashes before crediting B, the total drops to 120,000. Crediting B first and debiting A later temporarily creates money—or breaks permanently if step two fails.

### 12.1. When Both Fit in One Transaction

A transaction can include:

```text
TX:
  CHECK transferLedger:T42 does not exist
  UPDATE Account A
    IF balanceMinor >= 30000
    SET balanceMinor = balanceMinor - 30000

  UPDATE Account B
    SET balanceMinor = balanceMinor + 30000

  INSERT transferLedger:T42
    {from:A,to:B,amountMinor:30000,status:COMPLETED}
COMMIT
```

Here:

- A condition prevents overdrawing.
- Debit, credit, and ledger share one atomic commit unit.
- Stable `transferId` prevents retries from repeating the transfer.
- Concurrent transfers touching the same accounts must still be tested.
- Currencies, rounding, and minor units must be explicit.

This is a modeling illustration, **not a complete audit-compliant financial ledger specification**. Real financial systems require double-entry ledgers, accounting invariants, idempotency, reconciliation, and regulatory compliance.

### 12.2. When Accounts Live in Two Stores Without Shared Transactions

You cannot call two APIs back-to-back and claim all-or-nothing. You need a higher-level protocol, such as an authoritative ledger/escrow with explicit transfer states:

```text
REQUESTED -> RESERVED -> SETTLED
                 |
                 v
              CANCELLED
```

Steps can be compensated and reconciled, yet **compensation is not instantaneous rollback**. Define when users see “transfer succeeded” and how stuck transfers resolve.

## 13. Checkout Transaction Boundary: End-to-End Example

Suppose an ordering system manages three records:

```text
InventoryItem:
  sku=BK-01
  available=1

Order:
  orderId=O-1007
  status=RESERVED

RequestLedger:
  requestId=R-42
  resultOrderId=O-1007
```

Invariants:

1. Never grant a reservation if stock is insufficient.
2. If reservation success is reported, a corresponding order must exist.
3. Each `requestId` produces at most one reservation outcome.
4. Resending the same `requestId` returns the existing outcome without deducting stock again.

### 13.1. Logical Transaction

```text
TX reserveOneUnit(requestId=R-42, orderId=O-1007):
  CREATE RequestLedger:R-42 IF ABSENT

  UPDATE Inventory:BK-01
    ONLY IF available >= 1
    SET available = available - 1

  CREATE Order:O-1007 IF ABSENT
    SET status=RESERVED, requestId=R-42, sku=BK-01

COMMIT
```

If the transaction fails to commit due to out-of-stock, none of the three changes take effect. If it commits, order and ledger match the deducted inventory.

### 13.2. Why Store Both Order and Request Ledger?

`orderId` might be a client- or server-generated UUID. If every retry generates a fresh order ID, two orders can be created for one intent.

`requestId` must be assigned before the first attempt and remain **stable across retries**. The ledger records business outcomes so clients losing a response can look up results by request ID.

Multiple distinct requests accidentally reusing the same `orderId` must also be blocked via create-if-absent / unique keys. Never rely on low UUID collision probability to skip overwrite guards.

### 13.3. Why Should Order Not Jump to `PAID` Inside This Transaction?

When payment is processed by an external gateway outside the database, a DB transaction cannot guarantee the gateway authorized/captured funds. Separate the stages:

```text
PENDING
 -> RESERVED
 -> PAYMENT_AUTHORIZED
 -> CONFIRMED
```

Each state has valid preconditions, idempotency, and recovery mechanisms. Confirm the order only after preconditions across participating systems are met.

## 14. MongoDB: Atomic Documents and Multi-Document Transactions

MongoDB provides atomicity for operations on **a single document**, as well as multi-document transactions in supported deployments and versions.

### 14.1. When Only Stock Deduction Is Needed

```javascript
const quantity = 1;

const updated = await db.collection("inventory").findOneAndUpdate(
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
  // Insufficient stock or item does not exist.
}
```

Co-locating the stock condition and mutation in **the same document** stops two requests from using a stale read to over-deduct. Still, no order or ledger exists yet. Returning “order created” here would break the contract.

### 14.2. Multi-Collection Transaction

Illustrative Node.js example spanning `inventory`, `orders`, and `request_ledger`:

```javascript
async function reserveOrder({
  client,
  db,
  requestId,
  orderId,
  sku,
  quantity
}) {
  const session = client.startSession();

  try {
    await session.withTransaction(async () => {
      const ledgerResult = await db
        .collection("request_ledger")
        .insertOne(
          {
            _id: requestId,
            orderId,
            type: "RESERVE_ORDER"
          },
          { session }
        );

      if (!ledgerResult.acknowledged) {
        throw new Error("LEDGER_NOT_ACKNOWLEDGED");
      }

      const inventoryResult = await db
        .collection("inventory")
        .updateOne(
          {
            _id: sku,
            available: { $gte: quantity }
          },
          {
            $inc: { available: -quantity }
          },
          { session }
        );

      if (inventoryResult.modifiedCount !== 1) {
        throw new Error("OUT_OF_STOCK");
      }

      await db.collection("orders").insertOne(
        {
          _id: orderId,
          requestId,
          sku,
          quantity,
          status: "RESERVED"
        },
        { session }
      );
    });

    return { status: "RESERVED", orderId };
  } finally {
    await session.endSession();
  }
}
```

This **illustrates a transaction boundary**, not a complete production endpoint.

Production requirements:

- Enforce unique keys/indexes for ledger and order IDs.
- On duplicate request IDs, **read back the recorded outcome**, never assume every duplicate succeeded unconditionally; verify payload and request identity.
- Confirm transaction commit/success per driver contract before reporting success.
- Classify transaction retries and unknown commit outcomes.
- Never call payment, email, or message brokers inside retryable transaction callbacks.
- Configure timeouts, write concern, read concern, and session options per consistency/durability requirements.
- Never hold transactions open waiting on external APIs.
- Protect any additional invariants not covered by the individual updates.
- Never assume strongest isolation simply because a transaction spans multiple collections.

### 14.3. MongoDB Transactions May Need Guards Against Write Skew

If two transactions read the on-call doctor count and update two different doctor documents, multi-document atomicity **does not prove** the “at least one on call” invariant holds.

A design can force both to write/check the same `Shift` document to create contention and check the count:

```javascript
const guard = await db.collection("shifts").updateOne(
  {
    _id: "night-42",
    activeOnCall: { $gt: 1 }
  },
  {
    $inc: { activeOnCall: -1 }
  },
  { session }
);

if (guard.modifiedCount !== 1) {
  throw new Error("LAST_ON_CALL_DOCTOR");
}

await db.collection("assignments").updateOne(
  { _id: assignmentId, onCall: true },
  { $set: { onCall: false } },
  { session }
);
```

In production code, ensure the assignment actually updates exactly once—or abort the transaction when `modifiedCount !== 1`—to keep the counter accurate if the assignment already changed state. All writers must obey the same rule.

## 15. DynamoDB: Multi-Item Transactions and Conditional Writes

DynamoDB offers item-level conditional writes and the `TransactWriteItems` API for transactional operation groups, subject to action-count, size, scope, and condition limits in service docs.

### 15.1. Single-Item Atomic Conditional Update

Illustrative `UpdateItem` payload:

```json
{
  "TableName": "Inventory",
  "Key": {
    "sku": { "S": "BK-01" }
  },
  "UpdateExpression": "SET available = available - :q",
  "ConditionExpression": "attribute_exists(sku) AND available >= :q",
  "ExpressionAttributeValues": {
    ":q": { "N": "1" }
  }
}
```

If the condition fails, DynamoDB rejects the write per conditional-write semantics. This prevents overselling on one item, though it does not atomically create an order.

### 15.2. Transaction for Inventory, Order, and Request Ledger

Illustrative `TransactWriteItems` request with three actions:

```json
{
  "TransactItems": [
    {
      "Update": {
        "TableName": "Inventory",
        "Key": { "sku": { "S": "BK-01" } },
        "UpdateExpression": "SET available = available - :q",
        "ConditionExpression": "attribute_exists(sku) AND available >= :q",
        "ExpressionAttributeValues": {
          ":q": { "N": "1" }
        }
      }
    },
    {
      "Put": {
        "TableName": "Orders",
        "Item": {
          "orderId": { "S": "O-1007" },
          "requestId": { "S": "R-42" },
          "sku": { "S": "BK-01" },
          "status": { "S": "RESERVED" }
        },
        "ConditionExpression": "attribute_not_exists(orderId)"
      }
    },
    {
      "Put": {
        "TableName": "RequestLedger",
        "Item": {
          "requestId": { "S": "R-42" },
          "orderId": { "S": "O-1007" }
        },
        "ConditionExpression": "attribute_not_exists(requestId)"
      }
    }
  ]
}
```

This **illustrates a conceptually valid request shape** given matching key schemas, conditions, and service limits. Real applications handle SDK request types, exceptions, cancellation reasons, capacity, and retries.

Important notes:

- Actions must stay within DynamoDB's supported transaction limits.
- You cannot target **the same item with two separate transaction actions** such as an independent `ConditionCheck` and `Update` on that same item; attach the condition to the action itself.
- Never add a separate `ConditionCheck` just to verify stock alongside an `Update` on the same item when `Update` already accepts `ConditionExpression`.
- `TransactWriteItems` accepts an API idempotency token, yet its token window **does not permanently replace a business idempotency ledger**.
- GSIs are eventually consistent; a GSI query never proves a just-committed inventory/order transaction is visible there yet.
- With Global Tables / multi-Region setups, transactions and replication have per-Region semantics. Never assume a transaction committed in Region A enforces a strong global invariant while other writers write concurrently in Region B.

### 15.3. Multi-Item Transactions Do Not Mean Whole-Table Transactions

If an operation must update millions of items, you cannot put them all into a single `TransactWriteItems` call. Restructure the work:

- Small aggregates/guards use transactions.
- Projections or read models update asynchronously.
- Multi-step workflows track state and reconciliation.
- Batch jobs must never pretend to be dataset-wide all-or-nothing.

## 16. Cassandra: LWT and Atomicity Boundaries Distinct from RDBMS Transactions

Apache Cassandra supports conditional mutations via **lightweight transactions (LWT)** backed by consensus within supported product scopes.

### 16.1. Conditional Create on a Natural Key

```sql
INSERT INTO coupon_claim_by_code (
    coupon_code,
    user_id,
    request_id
)
VALUES ('CODE123', 'U42', 'R-42')
IF NOT EXISTS;
```

The LWT result reports `[applied] = true/false` per the API. With a well-chosen claim key, create-if-absent protects uniqueness within that record/key scope.

Yet if claiming a coupon and creating an order live in **different partitions or tables**, never treat one LWT insert as a two-step transaction.

### 16.2. CAS via Revision

```sql
UPDATE inventory_by_sku
SET available = 8,
    revision = 12
WHERE sku = 'BK-01'
IF revision = 11;
```

Suppose the client read `available=10` and `revision=11` and wants to deduct 2. If `revision` changed, the update fails and the client re-reads and re-evaluates the business intent.

This is a CAS pattern, **not an arbitrary conditional subtraction across arbitrary queries**. Verify how counters, conditional updates, and LWT interact in your CQL version.

### 16.3. CQL `BATCH` Does Not Mean Multi-Partition ACID Transaction

Cassandra `BATCH` has specific grouping and atomicity semantics per spec, yet does not carry the same meaning as a multi-partition SQL transaction with arbitrary isolation, rollback, and read sets.

Never run logged batches across hundreds of partitions just to “keep all data consistent” without understanding:

- Partition keys and latency.
- Logged vs. unlogged batch behavior.
- Read and write isolation semantics.
- LWT and conditional-batch restrictions.
- Failure, repair, and replication semantics.

If an invariant requires two records in different partitions, design within Cassandra's actual capabilities: reshape the model around a single enforcement point, pick an authoritative service, or use a stateful workflow with reconciliation.

## 17. Redis: Atomic Command Execution Differs from DB Transaction Rollback

Redis supports atomic operations within its execution model, `MULTI/EXEC`, `WATCH`, and Lua/Function scripting. Never equate this with MongoDB multi-collection ACID transactions.

### 17.1. Enforcing Quota with Lua

An atomic script within Redis server/cluster key rules can do:

```lua
-- KEYS[1] = quota key
-- ARGV[1] = tokens requested
local used = tonumber(redis.call("HGET", KEYS[1], "used"))
local limit = tonumber(redis.call("HGET", KEYS[1], "limit"))
local quantity = tonumber(ARGV[1])

if not used or not limit or not quantity or quantity <= 0 then
  return {err = "INVALID_STATE"}
end

if used + quantity > limit then
  return 0
end

redis.call("HINCRBY", KEYS[1], "used", quantity)
return 1
```

The script binds checking and incrementing `used` into one atomic execution under Redis semantics. Yet it **does not simultaneously write an order record in another database**.

If Redis quota is the source of truth and failover/persistence loses recent writes under the configured mode, quota checks can become inaccurate. Choose durability, replication, and reconciliation to fit requirements.

### 17.2. `WATCH/MULTI/EXEC`

`WATCH` enables optimistic concurrency over watched keys; if a watched key changes before `EXEC` per Redis semantics, the transaction aborts and the client retries.

However:

- `EXEC` does not roll back per-command runtime errors in the sense of relational ACID DBs.
- Redis Cluster restricts multi-key operations via hash-slot/key rules.
- Retries need idempotency so quota is not deducted twice.
- `WATCH` covers only watched keys and never creates cross-service transactions.

You cannot simply wrap a few `SET` calls in `MULTI` and assume they uphold a conditional invariant if the check logic was unprotected.

## 18. Graph Databases: Constraints on Nodes, Relationships, and Graph Structure

In graph NoSQL systems, invariants can describe edges or structural properties:

- A user cannot hold two mutually exclusive roles in one project.
- Every task must have a valid owner.
- Hierarchies must remain acyclic.
- A resource may have at most one active assignment.

Graph databases vary in transaction, constraint, and isolation capabilities. A Neo4j transaction can modify multiple nodes and relationships within its supported scope.

### 18.1. Unique Constraints Do Not Protect All Structural Rules

A uniqueness constraint on `User.email` stops two User nodes from sharing an email in a compatible schema. Yet an invariant like “no cycles in the management tree” spans **multiple nodes and relationships**; a unique index will not enforce it automatically.

### 18.2. Checking a Path Then Creating an Edge Can Race

Suppose two transactions concurrently verify `A` is not an ancestor of `B` and then add new edges. Unless the mutations contend on an appropriate lock or guard, two individually valid edits can form a cycle even though each transaction saw an acyclic graph when checking.

Depending on your graph engine, you may need:

- Locks/guards on a structural aggregate.
- Database-supported serialization or constraint mechanisms.
- Query + write transaction patterns engineered for race safety.
- Simplifying the model so invariants route through a shared enforcement point.

Never assume putting `MATCH ... CREATE` inside a transaction automatically locks an entire traversal predicate across the graph.

## 19. Choosing Isolation by Invariant Type

Read/write levels fall into conceptual tiers, though exact names and guarantees depend on the database:

| Guarantee / Concept | General Meaning | Remaining Risks |
|---|---|---|
| Read committed | Avoids reading certain uncommitted values, per DB | Non-repeatable reads, predicate changes, write skew depending on model |
| Repeatable read | Single-record reads stay more stable | Phantoms/write skew depend on implementation |
| Snapshot isolation | Transaction sees a consistent snapshot within scope | Write skew when writing disjoint records |
| Serializable | Outcome equivalent to some valid serial order within scope | Transaction aborts, retries, cost limits |
| Linearizable operation | Single operation takes instant effect in real-time order | Does not combine multiple operations into a transaction |
| Eventual consistency | Replicas/projections converge over time | Unsuitable if stale reads approve hard invariants |

Not every NoSQL engine exposes these levels under identical names, and transactions may still be scoped to a single partition or region.

### 19.1. Isolation Must Match Preconditions

The invariant “on-call count never below 1” depends on **a set of records**. Choosing snapshot isolation without forcing transactions to write a shared guard invites write skew.

The invariant “unique username” can be enforced via **unique keys / conditional inserts** without building a giant predicate-scan serializable transaction.

The invariant “non-negative account” can be enforced via a **conditional decrement** on one account.

The right boundary is **at least strong enough** for the precondition—not necessarily maximum isolation everywhere.

### 19.2. Stronger Reads Alone Do Not Solve TOCTOU

Two clients can each read the **latest state at their own instant**, both see 1 ticket left, and both create orders. Unless check and write form a coordinated unit, choosing strongly consistent reads alone will not eliminate the race.

Keep this distinction clear:

- **Read consistency** determines which state a request observes.
- **Conditional writes / transaction isolation** determine whether two competing operations can both commit.

## 20. Transaction Boundaries Along Partitions and Sharding

In NoSQL, data is commonly partitioned by a partition key or shard key. That boundary shapes both performance and transaction capabilities.

### 20.1. Single-Partition Transactions Are Often Cheaper, Yet Not Magically Strong

Placing related items together reduces network coordination and latency. Some databases offer distinct transaction scopes for single-partition versus multi-partition operations.

Never infer:

> “Same partition means all writes to records inside it are automatically atomic.”

Use the right API and understand its contract. Independent requests hitting the same partition can still partially succeed.

### 20.2. Cross-Shard Transactions Increase Coordination

When a transaction touches multiple shards, the system may need commit/consensus/locking protocols with higher overhead and trickier failure modes.

Costs that tend to climb:

- Extra round trips.
- Tail latency dominated by the slowest shard.
- Longer lock or snapshot retention.
- Higher conflict probability under heavy load.
- Timeouts and retries.
- Capacity pressure and hot partitions.
- Aborts from service limits.
- Operational complexity across regions.

That does not mean avoiding all cross-shard transactions; when the business requires atomicity, the cost may be justified. Still, design **the smallest scope that upholds the invariant**.

### 20.3. Choose Partition Keys Around Invariants and Access Patterns

Example room bookings:

```text
PK = ROOM#R1
SK = BOOKING#...
```

Bookings for the same room are queried much more efficiently than if scattered randomly by `bookingId`. Where per-room transactions or guards exist, this layout works well.

Still, an extremely popular room can become a hot partition; balance transaction contention against load distribution.

### 20.4. Multi-Region and Global Tables

A local transaction in Region A does not automatically preserve a **global invariant** if Region B allows independent writers to mutate the same logical entity and replication reconciles conflicts differently.

If global quotas, inventory, or uniqueness are mandatory, choose among:

- Single authoritative writer per invariant/key.
- Product-supported global serialization/consensus.
- Partitioning ownership by Region.
- Escrow allocation: granting bounded per-Region quotas under a coordination protocol.
- Or relaxing the contract to eventual consistency with clear compensation.

Never equate “multi-Region replication” with “globally serializable distributed transactions.”

## 21. Transactions Do Not Cover Brokers, Email, and Payment Gateways

A checkout flow may touch:

```text
Orders DB -> Inventory DB -> Payment service -> Kafka -> Email
```

Even when two tables in one database commit atomically, email, Kafka, and payments do not automatically roll back with the DB.

### 21.1. Dual Writes

```text
1. Commit Order succeeds.
2. Publish OrderCreated fails.
```

Consumers never learn about the new order.

Reverse the order:

```text
1. Publish OrderCreated succeeds.
2. Commit Order fails.
```

Consumers receive an event for an order that does not exist.

Retrying just one step can also emit duplicate events.

### 21.2. Transactional Outbox

If the order source and outbox table share **the same transaction boundary**:

```text
TX:
  INSERT Order O100
  INSERT Outbox Event E100
COMMIT
```

A worker reads the outbox and publishes post-commit. When ACKs drop, events may be resent, so **consumers must be idempotent**.

```mermaid
flowchart LR
    API["Request"] --> TX["DB transaction"]
    TX --> ORDER["Order record"]
    TX --> OUT["Outbox record"]
    OUT --> PUB["Relay / CDC"]
    PUB --> BUS["Message broker"]
    BUS --> CON["Idempotent consumer"]
```

Benefit: eliminates the “order committed yet event completely unrecorded” gap provided source and outbox truly commit together.

Limitations:

- Publishing remains at-least-once.
- Events can experience lag.
- Outboxes require cleanup, retries, and monitoring.
- If the outbox sits in **a different database**, atomicity is not automatic.
- External consumer side effects still require idempotency.

### 21.3. Sagas and Compensation

A distributed workflow:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> INVENTORY_RESERVED
    INVENTORY_RESERVED --> PAYMENT_AUTHORIZED
    PAYMENT_AUTHORIZED --> CONFIRMED
    INVENTORY_RESERVED --> CANCELLING: payment failed
    PAYMENT_AUTHORIZED --> CANCELLING: confirmation failed
    CANCELLING --> CANCELLED: release/refund complete
    CANCELLING --> RECOVERY_REQUIRED: retry exhausted
```

Each step involves:

- A local transaction / conditional write.
- An idempotency key.
- A deadline / timeout.
- A retry policy.
- Guarded state transitions.
- Compensation or manual reconciliation.

**Compensation is not atomic rollback.** Emails may already have gone out, resources may have been provisioned, or funds held before compensation runs. Define user expectations and observable states explicitly.

## 22. Retries, Idempotency, and Unknown Commit Outcomes

### 22.1. Three Outcome Categories

| Outcome | Meaning | What the Application Should Do |
|---|---|---|
| **COMMITTED** | System confirmed commit per contract | Return outcome, record operation ID |
| **ABORTED / CONDITION_FAILED** | Condition unmet or transaction definitively aborted | Classify business error, re-read, bounded retry if appropriate |
| **UNKNOWN** | Client lost connection / timed out; commit status unclear | Reconcile via operation ID / ledger; never blind-retry |

Example post-commit timeout:

```mermaid
sequenceDiagram
    participant C as Client
    participant D as Database
    C->>D: Reserve order (requestId=R42)
    D->>D: Commit inventory + order + ledger
    D--xC: ACK lost
    C->>D: Lookup result by requestId=R42
    D-->>C: Order O100 is RESERVED
    C->>C: Return existing result
```

Use a read path with strong enough consistency to verify commit. Reading from an eventual replica or index may miss the ledger entry temporarily and mislead the client.

### 22.2. Bind Idempotency Keys to Payloads

If `requestId = R42` originally carried:

```json
{
  "sku": "BK-01",
  "quantity": 1
}
```

and a retry sends:

```json
{
  "sku": "BK-02",
  "quantity": 10
}
```

never silently return the old success. Store a request hash/identity in the ledger to distinguish **retrying the same intent** from **reusing a request ID for a different intent**.

### 22.3. Transaction Retries Must Not Repeat External Side Effects

Driver transaction helpers may re-invoke callbacks on transient errors. Never place inside callbacks:

```text
sendEmail()
chargeCreditCard()
publishEvent()
```

unless each action carries its own idempotency protocol and is designed safely; the standard pattern is an outbox/workflow after commit.

### 22.4. Backoff and Limits

When many requests contend on one inventory or guard record, tight immediate retries worsen contention. Use:

- Exponential backoff with jitter.
- Sensible total retry time budgets.
- Maximum attempt limits.
- Separation of business rejections like `OUT_OF_STOCK` from infrastructure errors.
- No retries that re-trigger non-idempotent effects.
- Monitoring of conflict rates and tail latency.

### 22.5. Never Guard Retries with an In-Memory Flag

An in-process mutex or flag fails across multiple app instances or workers. Store idempotency keys and ledgers in durable storage with atomic/transactional check-and-write enforcement.

## 23. When Invariants Can Use Reservations / Escrow

Multi-Region or high-throughput workloads suffer if every request hits one global counter.

### 23.1. Reservation Tokens

Instead of every order reading global stock and updating shared counters, the system can issue a finite set of **reservation rights**:

```text
Inventory SKU-1:
  total = 10

Reservation tokens:
  TOKEN-1 ... TOKEN-10
```

Each request claims one token via conditional create/update. If each token represents exactly one resource unit and cannot be double-claimed, total issued tokens never exceed total stock.

Still handle:

- Token claimed, then order insert fails.
- Token expiration/release racing with confirmation.
- Client reclaiming after timeout.
- Token reallocation across regions.
- Order cancellation releasing exactly one token.
- Writers bypassing the reservation protocol.

### 23.2. Cross-Region Escrow

With 100 tickets, pre-allocate bounded quotas:

```text
Region A: 40 tickets
Region B: 35 tickets
Region C: 25 tickets
Total allocated = 100
```

Within its allocated quota, each Region processes requests using a local guard. Rebalancing quota across Regions uses a coordination protocol preserving the global sum.

Pros: cuts cross-Region transactions. Cons: **uneven allocation**, stranded stock in low-demand Regions, and complex rebalancing logic.

This is a conditional optimization, not a universal recipe for turning eventual consistency into strict correctness if rebalancing lacks protection.

## 24. Transaction Boundaries vs. Projections / Denormalization

NoSQL systems frequently replicate data to serve queries:

```text
orders_by_id
orders_by_customer
paid_orders_by_day
orders_search_index
```

Transitioning an order `PENDING -> PAID` may require updating several read views.

### 24.1. What Genuinely Needs to Commit Together?

If `orders_by_id` is the source of truth and the remaining tables are **rebuildable projections**, you do not need to force all of them into one transaction.

A design:

1. Commit the source order change alongside an outbox event.
2. Consumers update `orders_by_customer` and `paid_orders_by_day`.
3. The search index syncs asynchronously.
4. Readers understand consistency lag and fall back to the source order when needed.
5. Reconciliation jobs detect projections missing events or lagging.

### 24.2. When a Projection Is Part of an Invariant

If a replica is used to decide **spendable balance**, **access permissions**, or **remaining seats**, it is no longer merely a display projection. It must carry matching guarantees or must never be used to make hard decisions.

A common error is putting source data and indexes in two eventually consistent systems and querying the index to enforce hard constraints.

### 24.3. Never Build Massive Transactions Just to Keep Read Models in Sync

Distinguish:

- Authoritative records and guards: protect with transactions / conditional writes.
- Search / analytics / caches: accept eventual convergence per SLA with outbox/reconciliation.
- Billing / financial ledgers: may require stronger domain-specific transactions or workflows.

Consistency boundaries should reflect **the business cost of divergence**, not merely API convenience.

## 25. What Transactions Do Not Solve Automatically

### 25.1. Operations Outside Transaction Scope

DB transactions do not roll back emails, network calls, object storage writes, or payment gateways.

### 25.2. Reads from Lagging Indexes or Replicas

A committed transaction does not mean every GSI, search index, read replica, or Region immediately sees the result. Read-after-write requirements need appropriate read paths.

### 25.3. Bad Schemas and Business Semantics

A transaction can atomically commit two records holding amounts in **mismatched currencies**, yet remain business-invalid. Validate units, `schemaVersion`, authorization, state transitions, and invariants.

### 25.4. Access Control

An unauthorized user can still submit a request that triggers a transaction. ACID does not replace authentication or authorization.

### 25.5. Double Submissions

A transaction can validly commit twice if each retry uses a different `orderId`/`requestId`. Enforce business idempotency.

### 25.6. Out-of-Band Writers

If an import job or admin script bypasses guard rules, invariants break even when the main API is sound. Enforce consistent rules across all write paths or enforce them inside the database.

### 25.7. Durability Beyond Backups

A transaction committed under a given write concern does not guarantee zero data loss under every conceivable disaster. Durability, replication, failover, and backups are distinct requirements.

## 26. Transaction Cost by Boundary

### 26.1. Comparison Table

| Approach | Strong Scope | Advantages | Trade-Offs |
|---|---|---|---|
| Single-item atomic update | One supported record | Low latency, minimal coordination | Does not cover secondary items |
| Version-based CAS | One item / aggregate | Prevents lost updates, lock-free | Conflicts/retries; does not guard cross-record predicates |
| Conditional create on natural key | One uniqueness key | Blocks duplicate claims | Needs transaction/workflow with other entities |
| Guard + multi-item transaction | One invariant with guard and children | Enforces shared counts/conditions | Hot guard, transaction overhead |
| Serializable transaction | Read/write/predicate set within supported scope | Prevents broad anomalies | Aborts/retries, limits, latency |
| Single-writer coordinator | Keys owned by one service | Serializes commands per key | Depends on availability, fencing, recovery |
| Saga / reservation | Multiple services or long steps | Avoids long-held transactions | Intermediate states, compensation, reconciliation |
| Eventual projection | Read replicas | Scales reads, optimizes queries | Staleness; requires sync and idempotency |

No single option is always best. A small, clean transaction is often far cheaper than hand-rolling a complex saga; conversely, a transaction spanning millions of records or multiple services is rarely viable.

### 26.2. Factors Driving Latency

- Number of items, partitions, or shards in the transaction.
- Geographic distance between participants.
- Round trips and coordination steps.
- Hot-key conflicts.
- Snapshot and locking overhead.
- Write-set size and secondary index updates.
- Write acknowledgment / consistency levels.
- Retry and abort rates.
- Transaction log generation and compaction.
- Application processing time between statements.

**Small, short transactions** are far easier to operate; never hold a transaction open across unrelated network API calls.

### 26.3. When Hitting Transaction Limits

Never chop a large transaction into 10 batches and still claim “everything commits together.” Each independently committed batch exposes intermediate states.

If an invariant demands whole-set all-or-nothing, you must:

- Narrow the invariant to a guard/aggregate.
- Pick a database or mechanism with sufficient scope.
- Or change the contract to a workflow with explicit intermediate states and recovery.

This is a business and architectural decision, not just code tuning.

## 27. Decision Table for Common Constraints

| Invariant | Typical Enforcement Path | Boundary to Watch |
|---|---|---|
| `stock.available >= 0` | Atomic conditional decrement | Single inventory item |
| Reservation exists matching deducted stock | Inventory + reservation transaction or reservation ledger | Multiple items |
| One order per request | Unique request ledger / idempotency key | Key + order in same transaction |
| Unique username per tenant | Unique key / conditional insert on normalized username | Tenant scope + normalization |
| Money transfer within one store | Debit + credit + ledger transaction | Two accounts + ledger |
| Two doctors cannot both leave last shift | Shared shift guard or serializable | Predicate/count across assignments |
| Non-overlapping bookings | Serializable/predicate lock or resource guard/slot claims | One resource and time interval |
| Tenant quota never exceeds limit | Guard quota + job/lease transaction | Tenant-level guard |
| Order and search index eventually consistent | Outbox + idempotent projection | Source DB separate from index |
| Payment gateway + order DB | Saga/workflow, gateway idempotency | No shared DB transaction |
| Deleting workspace with millions of children | `Deleting` state + block writers + idempotent cleanup | Do not force one huge transaction |
| Regional share of global quota | Per-Region escrow allocation | System-wide quota invariant |

## 28. Testing Correctness Under Contention

Sequential tests cannot prove concurrency safety. Intentionally force **interleaving schedules**.

### 28.1. Oversell Test

Initial state:

```text
stock(BK-01) = 1
no confirmed orders
```

Run 100 concurrent requests with 100 distinct request IDs, each ordering 1 unit.

Post-conditions:

```text
Valid reservations <= 1
available >= 0
available + corresponding reserved quantity = initial stock
No RESERVED order exists without corresponding reservation/inventory deduction
```

Under retries, the ledger must ensure each request ID executes at most once per chosen semantics.

### 28.2. Write-Skew Test

Seed two doctors with `onCall=true`:

1. T1 and T2 both read state.
2. Synchronize both right before writes using a test barrier.
3. Have T1 write `A=false` and T2 write `B=false`.
4. Attempt concurrent commits.
5. Verify the final invariant.

If the implementation lacks a sufficient guard or serializability, the test will catch both committing.

### 28.3. Uniqueness Test

Fire 1,000 concurrent requests claiming the same coupon `CODE123`. Expected outcomes:

- At most one valid claim.
- If tied to an order, claim and order match per contract.
- Remaining requests receive duplicate/condition errors.
- No orphaned claims after crashes or retries.

### 28.4. Unknown-Commit Test

Simulate:

```text
Database commit succeeds.
Network drops ACK.
Client retries same requestId.
```

Ensure stock is never deducted twice and two orders are never created. Also verify retries with the same `requestId` but a different payload fail as conflicts or input errors.

### 28.5. Mid-Saga Failure Test

Halt the worker at each step:

```text
[1] Create PENDING order
[2] Reserve inventory
[3] Send payment authorization
[4] Record payment result
[5] Confirm order
[6] Publish event
```

After each halt, resume the workflow and assert:

- Never double-charged.
- Inventory never held forever if payment failed.
- Order never confirmed before preconditions succeed.
- No missing or un-deduplicated events beyond consumer idempotency.
- `RECOVERY_REQUIRED` operations remain reconcilable.

### 28.6. Recovery and Multi-Region Tests

If the cluster uses replicas or multiple Regions:

- Fail over immediately after write acknowledgment.
- Read from a lagging replica right after commit.
- Retry after connection resets.
- Switch leaders mid-transaction.
- Run concurrent writes from two Regions if topology permits.
- Restore a backup with older state and replay deletion/operation ledgers past the recovery point.

Ground tests in the product's **real failure model**, not just simplified toy cases.

## 29. Observing and Operating Transactions

Suggested metrics:

| Metric | Meaning |
|---|---|
| `transaction_commit_rate` | Share of transactions confirmed committed |
| `transaction_abort_rate` | Abort rate and breakdown by cause |
| `conditional_write_failures` | Unmet business conditions or CAS conflicts |
| `write_skew_prevention_conflicts` | Guard/serialization conflicts if measurable |
| `transaction_p95/p99_latency` | Transaction tail latency |
| `transaction_retry_count` | Retries due to conflicts/transient errors |
| `unknown_commit_outcomes` | Requests with unresolved commit outcomes |
| `idempotency_duplicate_hits` | Duplicate requests caught by the ledger |
| `orphan_reservations` | Reservations missing orders or timed out |
| `outbox_pending_age` | Oldest unpublished outbox event |
| `saga_recovery_required` | Workflows needing reconciliation/manual intervention |
| `hot_guard_contention` | Hotspots on quota/inventory/shift guards |
| `replica_index_lag` | Lag on read replicas/indexes |
| `invariant_violations_found` | Violations caught by reconciliation |

Never lump **valid business condition failures** with **database errors**. When stock runs out, high conditional-failure counts are expected—not an infrastructure outage.

### 29.1. Reconciliation Jobs

Even when transactions are sound, production systems can carry historical anomalies from old code, imports, or past incidents.

Example check:

```text
for each order in boundedBatch:
    if order.status == "RESERVED":
        assert reservation exists for orderId
        assert inventory movement ledger has matching requestId
```

When discrepancies appear, never blindly overwrite financial or inventory records. Classify root causes, verify the authoritative source, and write audit logs.

### 29.2. Log Sufficient Context Without Leaking Secrets

Log:

- Transaction / operation ID.
- Invariant name.
- Aggregate/tenant identifier per policy.
- Checked version / revision.
- Conflict / abort reason.
- Elapsed time and retry count.

Avoid logging tokens, card numbers, PII, or full unnecessary payloads. Use correlation IDs to link saga/outbox steps without stuffing secrets into metric labels.

## 30. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Every individual record valid means business is valid | Invariants can span multiple records | State cross-record conditions before designing |
| Read then write unconditionally | TOCTOU / overselling | Atomic conditional update / CAS |
| “Wrapped in a transaction, so no write skew” | Isolation may still permit write skew | Shared guard or true serializability |
| Strongly consistent read followed by separate write | Two clients can still read the same valid state | Atomic check-and-write |
| Count query then insert booking | Predicate set can change | Serializable / guard / slot claim |
| Querying eventual GSI to check quota | Stale data | Authoritative guard |
| Stuffing all tenant data into one document | Hot items, size limits, poor scaling | Bounded aggregates, separate projections |
| Skipping unique keys because UUID collisions are rare | Retries can still spawn extra orders | Business idempotency keys |
| Transaction callback calls payment | Callbacks can retry | Saga/outbox + external idempotency |
| Splitting a large transaction into batches and calling it all-or-nothing | Partial commits | Stateful workflows / recovery |
| Using Redis `MULTI` for external DBs | No cross-service transaction | Explicit workflow |
| Treating Cassandra `BATCH` like a general SQL transaction | Different scope/isolation | Read docs and remodel |
| Distributed locks without fencing | Stale workers can write past lease | Fencing tokens / version guards |
| Ignoring unknown commits | Blind retries double-mutate | Ledger + consistent lookup |
| Infinite retries when stock is empty | Condition failure is a business outcome | Return `OUT_OF_STOCK` |
| Using an eventually consistent guard counter | Races and drift | Strong protocol on guard updates |
| Failing to update all writers | Imports/jobs bypass invariants | Unified write paths |
| Coupling search projections into core transactions unnecessarily | Extra latency/coordination | Eventual outbox if contract permits |
| Equating multi-Region replication with global serializability | Conflicts/lag break invariants | Authoritative Region or escrow allocation |
| Skipping saga timeouts/compensation | Workflows stall or leak holds | TTLs, retries, recovery, reconciliation |
| Measuring throughput without conflicts | p99/aborts climb mysteriously | Track contention, retries, p99 |
| Restoring backups and reopening traffic immediately | Resurrects cancelled operations | Reconcile ledgers past recovery point |

## 31. Scenario Exercises

### Exercise 1 — Reserving the Last Seat

The system holds:

```json
{
  "eventId": "EV-01",
  "capacity": 100,
  "confirmedSeats": 99
}
```

Two requests simultaneously reserve one seat.

**Tasks:**

1. Write the seat invariant.
2. Why can `GET` followed by `PUT` fail?
3. Write an appropriate conditional update if all numbers sit in one item.
4. If a separate `Ticket` record must also be created, how must the transaction boundary change?

**Hint:** confirmed + valid holds must never exceed capacity. An atomic conditional increment on the event/guard blocks overbooking, yet ticket and guard must be linked via a transaction or reliable reservation protocol.

### Exercise 2 — Money Transfer

Account A has 100,000 and B has 50,000; transfer 30,000.

**Tasks:** write post-conditions; propose a transaction covering debit, credit, and transfer ID; classify outcomes when the ACK is lost after commit.

**Hint:** preserve sum 150,000, non-negative A, unique transfer ID. For unknown commits, query the ledger on an appropriate read path instead of transferring again.

### Exercise 3 — On-Call Shift Write Skew

Two doctors A/B share a shift. Both requests see 2 on call and update their own record to off-call.

**Question:** why can a snapshot transaction fail? If using a guard, which record must both contend on, and when must it abort?

**Hint:** the two transactions write two different records. A `Shift` record with `activeOnCall` conditionally decremented inside the same transaction as the assignment update creates a contention point; abort if the assignment fails to update validly.

### Exercise 4 — Globally Unique Coupon

Coupon `WELCOME` can be used only once system-wide, yet the claims table is partitioned by `userId`.

**Tasks:** explain why querying claims by user does not enforce global uniqueness. Pick a natural key to claim once, and explain how to link claim and order.

**Hint:** create `couponClaim:WELCOME` via conditional create / unique key, and link to the order via a transaction or orphan-handling workflow rather than scanning per user.

### Exercise 5 — Overlapping Bookings

Two concurrent requests book room R1:

```text
T1: [09:00, 10:30)
T2: [10:00, 11:00)
```

**Tasks:** check the overlap condition and propose a phantom-prevention mechanism. If discretizing into 15-minute slots, which rules must stay consistent?

**Hint:** the two intervals overlap. Use serializability/predicate protection or resource guards/slot claims; normalize time zones, slot boundaries, and verify every slot belonging to the booking.

### Exercise 6 — Events and Database

An Order commits, yet publishing `OrderCreated` to the broker fails.

**Tasks:** explain why retrying publish can produce duplicates; sketch a transactional outbox and describe consumer idempotency.

**Hint:** Order + Outbox share the same transaction; the relay may resend; consumers deduplicate by event ID and apply conditional operations.

### Exercise 7 — DynamoDB Transaction

A `TransactWriteItems` call contains:

```text
ConditionCheck Inventory:BK-01
Update Inventory:BK-01
Put Orders:O100
```

**Question:** what is wrong with having two actions targeting the same `Inventory` item in one transaction, and how do you fix it?

**Hint:** attach `ConditionExpression` directly to the inventory `Update` rather than issuing two separate actions on the same item. Check API limits and scope in documentation.

### Exercise 8 — Cassandra and Multi-Partition Constraints

A coupon claim is partitioned by `couponCode`, while orders are partitioned by `orderId`.

**Tasks:** explain why an LWT on the claim does not guarantee the order is created; propose a business boundary if no cross-partition transaction exists.

**Hint:** move responsibility into one aggregate/authoritative service or a reservation workflow with operation IDs, expiration, compensation, and reconciliation.

### Exercise 9 — Retrying an Unknown Commit

A client sends request `R42`, the database commits, and the network times out. The retry keeps `requestId` yet generates a new `orderId`.

**Question:** what bugs can occur? How should the ledger and idempotency key be designed?

**Hint:** preserve the logical request's identity, storing outcome and payload hash; retries return the old outcome rather than creating anew, and differing payloads under the same key return a conflict.

### Exercise 10 — Choosing Boundaries for a Multi-Tenant System

A job-management system has:

- 500 tenants.
- Each tenant has its own quota.
- One large tenant submits 100,000 jobs/minute.
- Each job needs a reservation and a log.
- The job-list dashboard can lag by a few seconds.

**Tasks:** propose an authoritative quota/lease mechanism, a strategy to avoid hot keys, and identify which projections can remain eventual.

**Hint:** per-tenant quotas or smaller pre-allocated buckets under a guarded global limit; transaction/conditional guard for reservations; outbox-driven eventual dashboard/analytics. Do not arbitrarily shard counters if the strict total invariant still applies.

## 32. Transaction Boundary Selection Checklist

### Invariants and Source of Truth

- [ ] Is every invariant written as an explicit condition?
- [ ] Do we know which records must hold simultaneously at commit time?
- [ ] Are hard invariants separated from eventual projections?
- [ ] Are aggregates, owners, natural keys, and all writers identified?
- [ ] Is it clearly defined when the API may return success?

### Transactions and Isolation

- [ ] Can the invariant fit inside a single atomic conditional write?
- [ ] If spanning multiple records, does the transaction support all required collections/tables/partitions/Regions?
- [ ] Are write conditions evaluated atomically rather than checked only in app code?
- [ ] Have write skew, phantoms, and lost updates been evaluated under actual isolation?
- [ ] If using a guard record, do all writers contend on reading/writing it?
- [ ] Are transaction limits, timeouts, throughput, and failure modes understood?

### Idempotency and Errors

- [ ] Are request IDs stable across retries?
- [ ] Is the ledger written inside an appropriate transaction boundary?
- [ ] Are condition failures, transient errors, and unknown commits clearly separated?
- [ ] Are outcomes looked up via an appropriate read path instead of blind retries?
- [ ] Are retry counts and backoffs bounded?
- [ ] Are external side effects kept out of retryable transaction callbacks?

### Operations and Architecture

- [ ] Are conflicts/hot keys, p99 latency, abort rates, and capacity monitored?
- [ ] Are outboxes/sagas used for brokers, payments, and emails?
- [ ] Do compensation and reconciliation exist for steps outside transactions?
- [ ] Have cross-Region/replica/index consistency behaviors been verified?
- [ ] Are targeted concurrency and mid-commit crash tests in place?
- [ ] Is there a migration plan if partition keys or aggregate boundaries change?
- [ ] Is enough audit trail stored to investigate and repair broken invariants?

## 33. Official References

In production designs, always verify documentation for your **exact version, SDK, edition, and deployment topology**. The same word “transaction” carries very different limits and guarantees across systems:

- [MongoDB Transactions](https://www.mongodb.com/docs/manual/core/transactions/) — multi-document transactions, limits, and semantics.
- [MongoDB Atomicity](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/) — single-document atomic updates and write predicates.
- [MongoDB Node.js Driver Transactions](https://www.mongodb.com/docs/drivers/node/current/fundamentals/transactions/) — sessions, transaction helpers, and retries.
- [Amazon DynamoDB Transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html) — `TransactWriteItems`, `TransactGetItems`, idempotency, and limits.
- [DynamoDB Conditional Operations](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html) — `ConditionExpression`, create-if-absent, and conditional updates.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — LWT, CQL conditional mutations, consistency, batches, and partitioning.
- [Redis Transactions](https://redis.io/docs/latest/develop/interact/transactions/) — `MULTI`, `EXEC`, `WATCH`, and error handling.
- [Redis Scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/) — Lua atomicity and version-specific cluster constraints.
- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/) — transactions, constraints, and graph write semantics.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/) — foundations of distributed data, isolation, replication, and transaction patterns.

These links serve as starting points to verify contracts—not guarantees that every example applies identically to every deployment.

## 34. Conclusion

**Cross-record constraints are where a NoSQL data design can fail even when every individual statement and record is valid.** Whenever an operation depends on multiple values, identify which condition must hold at commit time and which mechanism enforces it under concurrent writers.

Following the order **invariants → source of truth → aggregate/partition boundaries → atomic/transaction primitives → isolation → idempotency/retries → out-of-DB workflows → contention testing** reliably leads to a design that is strong enough without overengineering.

- If the invariant fits in one record: prefer atomic conditional updates / CAS where appropriate.
- If the invariant spans a few records covered by a transaction: use a small transaction with explicit conditions.
- If transactions alone do not protect predicates or write skew: use serializable isolation, shared guards, or explicit serialization.
- If the invariant crosses services: design stateful workflows, reservations, outboxes, compensation, and reconciliation—never pretend a global rollback exists.
- If contention grows costly: revisit boundaries and ownership rather than trading correctness for an unguarded eventual counter.

The final question is: **“Under two or more competing requests, post-timeout retries, late writers, and failovers, is this business condition still enforced at the exact committed boundary?”** Only when you can answer that with your database's contract, data model, and test evidence have you chosen the right transaction boundary.
