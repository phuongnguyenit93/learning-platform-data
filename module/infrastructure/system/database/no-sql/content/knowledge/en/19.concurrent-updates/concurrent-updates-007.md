# Resource Reservations and Allocation Limits

## 1. The Problem: Two Users Competing for the Last Unit of Resource

Suppose a ticketing system has **1 seat** left for a screening. Two customers click "Reserve ticket" simultaneously:

~~~text
Initial state:
  totalCapacity = 1
  confirmed     = 0
  held          = 0
  available     = 1

Request A reads available = 1.
Request B reads available = 1.
A creates a 1-seat reservation.
B also creates a 1-seat reservation.
~~~

If the program merely does:

~~~java
int available = repository.getAvailable(showId);

if (available >= 1) {
    repository.createReservation(showId, userId, 1);
    repository.setAvailable(showId, available - 1);
}
~~~

then both A and B can pass the check. The system ends up creating **2 reservations for 1 seat**. `available` in the database may still read 0 because both requests overwrote the same stale computation, hiding the over-allocation.

This is a **race condition / check-then-act** bug and involves **lost updates**. It happens in NoSQL just as easily as in relational databases if read–check–write lacks proper concurrency control.

Finite resources include:

- Cinema seats, event tickets, hotel rooms, restaurant tables.
- Warehouse inventory, promotional stock limits.
- Limited-quantity voucher codes or reward redemptions.
- Task processing slots, connection limits, or concurrent workers.
- API quotas, storage caps, or allowed device counts.
- Course enrollment seats, medical appointment slots, equipment bookings.
- Ad budgets or spending caps within a billing period.

Not every system needs reservations. However, when an action is promised to a user before payment or execution finishes, **reservations** separate "temporary hold rights" from "confirmed ownership/consumption."

**Lesson goal:** design a NoSQL resource-reservation workflow so concurrent requests never over-allocate past limits, never leak holds on errors, never double-release on timeouts, and remain reconcilable after failures.

### 1.1. What You Should Be Able to Do After This Lesson

1. Define the **invariant** relating total, held, allocated, and remaining quantities.
2. Distinguish **reservation/hold**, **commit/confirm**, **cancel**, **expire**, **consume**, and **release**.
3. Understand why `read -> if -> write` is unsafe under concurrent contention.
4. Apply **atomic conditional updates**, **compare-and-set (CAS)**, or transactions when appropriate.
5. Design **reservation IDs**, **idempotency keys**, hold expiration, and state machines.
6. Explain solutions across MongoDB, DynamoDB, Cassandra, and Redis, along with each engine's consistency/durability limits.
7. Handle expiry workers, duplicate/out-of-order messages, payment timeouts, and windowed quotas.
8. Mitigate hotspots and evaluate trade-offs between strict allocation, throughput, and availability.
9. Write concurrency test scenarios, failure drills, and alerting metrics.

---

## 2. Core Concepts Before Designing the Schema

| Concept | Meaning | Example |
|---|---|---|
| **Capacity** | Total distributable resource pool | 100 tickets |
| **Available** | Unheld/unallocated amount open for new requests | 17 tickets |
| **Held / Reserved** | Temporarily held but not yet confirmed | 8 tickets |
| **Confirmed / Allocated** | Successfully granted or sold amount | 75 tickets |
| **Reservation** | Record representing a hold on some quantity | `reservation-9001` holds 2 tickets |
| **Hold expiry** | Expiration deadline of a reservation | Hold up to 10 minutes |
| **Release** | Return held quantity to the pool upon cancel/expiry | Return 2 tickets |
| **Consume / Confirm** | Convert held quantity into allocated quantity | `held -= 2`, `confirmed += 2` |
| **Overselling / Over-allocation** | Granting more than capacity | Selling 101 tickets out of 100 |
| **Underutilization** | Usable capacity stuck held or uncollected | 5 tickets stuck in dangling holds |
| **Idempotency** | Repeating the same request neither allocates nor releases extra | Retry doesn't hold extra seats |
| **CAS / Conditional update** | Update only if current state satisfies a condition | Deduct if `available >= qty` |
| **Lease** | Temporary usage right over a time window | Worker owns slot until `expiresAt` |
| **Fencing token** | Increasing generation/epoch token blocking stale owners | Generation `42`, `43` |

**Granting a slot** differs from **permanently selling an item**. For tickets, confirm transfers ownership; for worker slots, confirm may start a lease that must be released once the task finishes. Counting looks partly similar, but states and expiry policies differ.

### 2.1. Define Whether the Resource Is Fungible or Individually Identified

Examples:

- Numbered seats: each seat ID is a distinct resource; two users must never hold **the same seat**.
- 50 units of the same SKU: quantity can be allocated fungibly.
- Hotel rooms: room type, room ID, and **date range** all enter the condition.
- 100 requests/day quota: reservations attach to a **time window**.
- Max connections: slots can be reclaimed once a lease expires.

You cannot slap one aggregate counter onto every problem while ignoring **resource identity, time windows, tenants, callers, and service conditions**.

## 3. The Most Important Invariant: Never Exceed Capacity

Suppose a pool has fixed capacity \(C\):

- \(A\): available — neither held nor allocated.
- \(H\): held — active temporary holds per authoritative state.
- \(S\): confirmed — allocated or consumed.

General invariant:

\[
A+H+S=C
\]

and:

\[
A\ge0,\quad H\ge0,\quad S\ge0.
\]

Equivalently:

\[
H+S\le C,\qquad A=C-H-S.
\]

If the system allows capacity adjustments, cancellations, or returns, specify explicitly how those mutations preserve the equation.

### 3.1. Valid State Transitions

Holding \(q\) new units:

\[
(A,H,S)\longrightarrow(A-q,H+q,S)
\]

subject to \(q>0\) and \(A\ge q\).

Confirming a hold:

\[
(A,H,S)\longrightarrow(A,H-q,S+q).
\]

Cancelling/expiring a hold:

\[
(A,H,S)\longrightarrow(A+q,H-q,S).
\]

Refunding a confirmed quantity, **if business rules permit**:

\[
(A,H,S)\longrightarrow(A+q,H,S-q).
\]

Be careful: issuing a refund does not necessarily restock inventory; a scanned ticket may not be resold. **Refund, cancellation, restock, and release are distinct behaviors**.

### 3.2. Reference Data Invariant

If every reservation has `quantity` and `state`, ideally:

\[
H=\sum_{\text{reservation state=HELD}} \text{quantity}
\]

with a matching reconciliation check for confirmed quantities.

In practice there can be **read-model lag or in-flight workflows**. Therefore define an **authoritative source of truth** for quantities plus a reconciliation process—never sum an eventually consistent secondary index and allocate resources without an atomic step.

### 3.3. Correctness Under Concurrency Matters More Than Read Views

An API may display "1 ticket left" from a slightly stale cache. Yet at reservation time, **an authoritative write mechanism** must check capacity and claim the remainder atomically.

Never treat the count displayed on screen as a commitment until the reservation write succeeds.

---

## 4. Race Condition: "Check First Then Write" Is the Root Bug

A common timeline:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B

    A->>DB: Read available
    DB-->>A: 1
    B->>DB: Read available
    DB-->>B: 1
    A->>DB: Write available=0
    DB-->>A: Success
    B->>DB: Write available=0
    DB-->>B: Success
    Note over A,B: Two holds created, only 1 slot available
~~~

The mistake is not that NoSQL "lacks transactions"; the mistake is **placing the check outside the atomic allocation operation**.

### 4.1. Conditional Atomic Decrement

Right mental model:

~~~text
RESERVE(resourceId, q):
  Atomically:
    if available >= q:
      available -= q
      held += q
      success
    else:
      out_of_stock
~~~

Two requests contending on one resource must be **logically ordered or governed by safe contention conditions** so only valid amounts are granted.

If two requests compete for the last unit:

~~~text
Request A: available 1 -> 0, HELD + 1
Request B: available 0, rejected
~~~

This operation must never be split into "read available", "check in Java", "write available" across steps that can interleave.

### 4.2. An Atomic Counter Does Not Automatically Mean an Atomic Reservation

Suppose the system executes:

1. Deduct `available` successfully.
2. Process crashes before creating the reservation document.

Now `available=0`, yet no record exists for the user to confirm or for an expiry worker to release. This is a **lost reservation / leaked capacity**.

Conversely, creating the reservation first and deducting stock later can expose a reservation before capacity was actually secured.

Thus you need:

- A transaction covering **counter + reservation record**, if supported by the DBMS.
- Or placing both the decision and required metadata inside **one atomic unit**.
- Or a carefully engineered allocation workflow with **pending markers, idempotency, timeouts, and reconciliation**, with explicit assumptions about over-allocation risk.

**Atomic decrement on a single field solves only part of the problem.**

## 5. State Machine Model for Reservations

A reservation should not be managed using two booleans like `reserved=true` and `paid=false` when multiple flows can mutate them concurrently. Model explicit states with clear boundaries.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> HELD: Allocation succeeded
    REQUESTED --> REJECTED: Insufficient quota
    HELD --> CONFIRMED: Payment / confirmation
    HELD --> CANCELLED: Customer cancelled
    HELD --> EXPIRED: Hold deadline passed
    CONFIRMED --> REFUNDED: Per business rules
    REJECTED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    REFUNDED --> [*]
~~~

Some systems omit `REQUESTED` from the DB and create `HELD` directly; others need `PAYMENT_PENDING` or `PROCESSING`. The state machine must reflect the real workflow rather than blindly copying every state above.

### 5.1. State Transition Rules

| From State | To State | Quantity Operation |
|---|---|---|
| No reservation yet | `HELD` | `available -= q`, `held += q` |
| `HELD` | `CONFIRMED` | `held -= q`, `confirmed += q` |
| `HELD` | `CANCELLED` | `available += q`, `held -= q` |
| `HELD` | `EXPIRED` | `available += q`, `held -= q` |
| `CONFIRMED` | `REFUNDED` | Per restock policy, do not auto-refund quota |
| `CANCELLED` | `CANCELLED` | No further operation |
| `EXPIRED` | `EXPIRED` | No further operation |
| `CONFIRMED` | `CONFIRMED` | No further operation |

Core rule: **each reservation may be released or confirmed from `HELD` exactly once**.

### 5.2. Confirm vs. Expire Conflict

~~~text
T0: Reservation R is still HELD.
T1: Payment service starts confirming R.
T2: Expiry worker sees R reached its deadline.
T3: Both sides attempt to update state and counters.
~~~

Never allow:

- Confirm to increment `confirmed` **and**
- Expiry to increment `available`

for **the same hold**, as total granted units would exceed capacity.

You need an **atomic conditional** state decision:

~~~text
CONFIRM if state == HELD and expiresAt > now
EXPIRE  if state == HELD and expiresAt <= now
~~~

Only one transition wins. The expiry condition must be evaluated at the authoritative decision point, not solely from a read made seconds earlier.

### 5.3. Durable Identifiers

A reservation typically requires:

~~~json
{
  "reservationId": "res-9001",
  "requestId": "hold-cart-42-1",
  "resourceId": "sku-42",
  "tenantId": "tenant-7",
  "customerId": "customer-42",
  "quantity": 2,
  "state": "HELD",
  "createdAt": "2026-11-14T08:00:00Z",
  "expiresAt": "2026-11-14T08:10:00Z",
  "version": 1,
  "policyVersion": 3
}
~~~

This is an illustrative schema. An order spanning multiple SKUs requires multiple reservation lines or a multi-resource transaction/workflow rather than a single `resourceId` field.

### 5.4. Unique Business Key

If the app receives a retry after a network timeout, `requestId` must identify **the same reservation intent**. The system needs a unique constraint or conditional write so two requests with the same `requestId` never create two reservations.

Never allow a client to send a different `quantity` on retry with the same `requestId` and silently treat it as valid. Compare payloads or request hashes and return a conflict on mismatch.

---

## 6. Choosing the Source of Truth: Counter or Reservation Ledger?

There are two main approaches.

### 6.1. Counter as the Allocation Source

Resource document holds:

~~~json
{
  "_id": "sku-42",
  "capacity": 100,
  "available": 17,
  "held": 8,
  "confirmed": 75,
  "version": 918
}
~~~

The system grants holds only when an **atomic conditional update** succeeds on the resource. The reservation document is the detailed record written in the same transaction or reconciled workflow.

Strengths:

- Clear `available >= quantity` condition.
- Easy to prevent over-allocation.
- Fast single-key lookups.

Trade-offs:

- A very hot SKU creates **contention on the resource document/partition**.
- Counters can drift from the ledger if multi-step workflows are not atomic.

### 6.2. Reservation Ledger as the Source of Truth

The system stores each reservation as a stateful record/event, then derives remaining availability from the ledger or a read model.

Strengths:

- Full state history and audit trail.
- Counters can be rebuilt from scratch.
- Easy lineage tracing.

Risks:

- If concurrent requests sum `HELD` from an index **without a transaction or synchronization guard**, they can all over-allocate together.
- Aggregating the entire ledger on every reservation can become extremely slow.
- Eventually consistent read models cannot serve as strict capacity gates.

**Ledgers excel at auditing and reconciliation; strict allocation gates need an authoritative synchronization mechanism.**

### 6.3. Hybrid Approach

Many production systems combine:

- Atomic counters/units to guard capacity.
- Reservation records to manage lifecycle state.
- Outbox/events for payment flows, analytics, and search.
- Scheduled reconciliation comparing counters against the ledger.

Critically, **counters and reservations must never drift out of valid states without detection and safe compensation**.

## 7. MongoDB: Allocating via Atomic Conditional Updates

MongoDB supports atomic single-document updates combining condition matching and mutation on that document.

Suppose:

~~~javascript
db.inventory.insertOne({
  _id: "sku-42",
  capacity: 100,
  available: 100,
  held: 0,
  confirmed: 0,
  version: 1
});
~~~

### 7.1. Reserving with Only a Resource Document

~~~javascript
const qty = 2;

const result = db.inventory.findOneAndUpdate(
  {
    _id: "sku-42",
    available: { $gte: qty }
  },
  {
    $inc: {
      available: -qty,
      held: qty,
      version: 1
    }
  },
  {
    returnDocument: "after"
  }
);

if (!result) {
  // Resource missing or insufficient quantity remaining.
}
~~~

If `available` is only 1, `available >= 2` fails; the value never drops negative.

If two requests race for the last unit, atomic match-and-update on **the same document** prevents both from succeeding when capacity suffices for only one.

**Prerequisites**: validate `qty > 0` within allowed bounds, never trusting arbitrary client input. Distinguish missing resources from out-of-stock per API contract.

### 7.2. Why This Still Isn't Complete

If that update succeeds and the application crashes **before creating the reservation document**, the counter stays held with no reference record.

Broken:

~~~javascript
const updated = db.inventory.findOneAndUpdate(
  { _id: sku, available: { $gte: qty } },
  { $inc: { available: -qty, held: qty } }
);

// A crash can happen right here!
db.reservations.insertOne({
  _id: reservationId,
  sku,
  qty,
  state: "HELD"
});
~~~

Therefore, when counter and reservation live in **two documents**, you need a transaction or a protocol engineered for failures and reconciliation.

### 7.3. Multi-Document Transactions

Conceptual `mongosh` example with sessions, in a MongoDB topology supporting transactions:

~~~javascript
const session = db.getMongo().startSession();

try {
  const txnDb = session.getDatabase(db.getName());
  const inventory = txnDb.getCollection("inventory");
  const reservations = txnDb.getCollection("reservations");

  session.startTransaction();

  const reservationId = "res-9001";
  const qty = 2;
  const now = new Date();
  const expiresAt = new Date(now.getTime() + 10 * 60 * 1000);

  // Fixed _id helps detect already-applied retries.
  reservations.insertOne({
    _id: reservationId,
    requestId: "hold-cart-42-1",
    resourceId: "sku-42",
    quantity: qty,
    state: "HELD",
    createdAt: now,
    expiresAt
  });

  const changed = inventory.updateOne(
    {
      _id: "sku-42",
      available: { $gte: qty }
    },
    {
      $inc: {
        available: -qty,
        held: qty
      }
    }
  );

  if (changed.modifiedCount !== 1) {
    throw new Error("CAPACITY_EXHAUSTED");
  }

  session.commitTransaction();
} catch (error) {
  session.abortTransaction();
  throw error;
} finally {
  session.endSession();
}
~~~

This is a **workflow illustration**. Production code must:

- Retry errors labeled retryable or unknown-commit-result per driver guidance.
- Handle `DuplicateKey` and distinguish same-request retries from ID collisions.
- Never send emails or charge cards inside a retryable transaction callback.
- Verify transaction support, timeouts, write concern, read concern, and topology.
- Enforce `requestId` uniqueness within an appropriate tenant scope.
- Never assume `abortTransaction()` undoes an unknown commit outcome; handle states per actual transaction APIs.

This example demonstrates **counter and reservation committing together or not at all**, not a copy-paste production service.

### 7.4. Unique Index for Idempotency

~~~javascript
db.reservations.createIndex(
  { tenantId: 1, requestId: 1 },
  { unique: true, name: "uniq_hold_request_per_tenant" }
);
~~~

Include `tenantId` in the document and verify authorization on the backend. If a client retries with the same idempotency key, return the existing reservation **if the payload matches**.

### 7.5. Confirm/Cancel Also Need Conditional Transactions

To confirm:

1. Find the `HELD`, unexpired reservation.
2. Allow only one transaction to transition `HELD -> CONFIRMED`.
3. In the same transaction move `held -= q, confirmed += q`.
4. Write an outbox event if used.

To cancel:

1. Transition to `CANCELLED` only when `state == HELD`.
2. In the same transaction move `held -= q, available += q`.
3. Retrying cancel after `CANCELLED` never restores stock a second time.

When confirm and expire contend, transaction write conflicts or conditional updates must enforce a **single decision**. Drivers may require transaction retries on conflict; retries must reuse the reservation ID and re-check state.

---

## 8. DynamoDB: Conditional Writes and Transactions

DynamoDB supports per-item conditional updates; when multiple items must update atomically, use **TransactWriteItems** within service limits.

### 8.1. Deduct `available` Only If Sufficient

`Inventory` table item:

~~~json
{
  "resourceId": "sku-42",
  "capacity": 100,
  "available": 17,
  "held": 8,
  "confirmed": 75
}
~~~

DynamoDBDocumentClient JavaScript v3:

~~~javascript
import { UpdateCommand } from "@aws-sdk/lib-dynamodb";

await documentClient.send(new UpdateCommand({
  TableName: "Inventory",
  Key: { resourceId: "sku-42" },
  UpdateExpression:
    "SET available = available - :qty, held = held + :qty",
  ConditionExpression:
    "attribute_exists(resourceId) AND available >= :qty",
  ExpressionAttributeValues: {
    ":qty": 2
  }
}));
~~~

If capacity is insufficient, the request throws **ConditionalCheckFailed** instead of creating a negative counter. Validate `qty > 0` server-side first.

However, this updates only one counter item. If a separate reservation record is required, add transactional coordination or a reconciled workflow.

### 8.2. Two-Item Reservation Transaction

Illustrative schema:

~~~text
Inventory table:
  PK = resourceId

Reservations table:
  PK = reservationId
  attributes: requestId, resourceId, quantity, state, expiresAt
~~~

~~~javascript
import { TransactWriteCommand } from "@aws-sdk/lib-dynamodb";

await documentClient.send(new TransactWriteCommand({
  TransactItems: [
    {
      Update: {
        TableName: "Inventory",
        Key: { resourceId: "sku-42" },
        UpdateExpression:
          "SET available = available - :q, held = held + :q",
        ConditionExpression:
          "attribute_exists(resourceId) AND available >= :q",
        ExpressionAttributeValues: { ":q": 2 }
      }
    },
    {
      Put: {
        TableName: "Reservations",
        Item: {
          reservationId: "res-9001",
          requestId: "hold-cart-42-1",
          tenantId: "tenant-7",
          resourceId: "sku-42",
          quantity: 2,
          state: "HELD",
          expiresAt: 1790000000
        },
        ConditionExpression:
          "attribute_not_exists(reservationId)"
      }
    }
  ],
  ClientRequestToken: "stable-client-token-9001"
}));
~~~

Key points:

- `expiresAt` here is an **illustrative epoch seconds number**, not a literal timestamp to copy into production.
- `ClientRequestToken` provides **DynamoDB transaction protocol** idempotency within the service's scope/window; it does not replace long-lived business idempotency.
- `reservationId` must stay stable across retries.
- If `requestId` is a unique business key but not the primary key, DynamoDB **does not enforce arbitrary unique constraints on GSIs**. Key the primary key as `tenantId#requestId` or include a dedicated guard item in the transaction.
- You cannot put two transaction actions targeting the same item in ways prohibited by the service; design schemas around `TransactWriteItems` limits.

### 8.3. Conditional Confirm/Cancel

Confirming a hold requires a transaction:

~~~text
Condition reservation.state == HELD
AND reservation.expiresAt > now

Update reservation.state = CONFIRMED
Update inventory.held -= q
Update inventory.confirmed += q
~~~

Cancel/expire:

~~~text
Condition reservation.state == HELD

Update reservation.state = CANCELLED or EXPIRED
Update inventory.held -= q
Update inventory.available += q
~~~

If both flows race, only one conditional transition commits; the other must re-read state and handle idempotently.

In DynamoDB, time checks on reservations use `now` supplied by the backend/worker; control clock skew, timezones, and the authoritative decision clock. Never trust client clocks.

### 8.4. TTL Does Not Automatically Release Quota

DynamoDB TTL deletes expired items **asynchronously**. Enabling TTL on `HELD` reservations **does not restore** quantity to `Inventory.available` when an item disappears.

Worse, if TTL deletes a reservation before the expiry worker transitions its state, the system loses the evidence needed to release capacity.

For strict quotas:

- Use `expiresAt` as a state-transition condition.
- Run an expiry worker querying overdue holds.
- Transition `HELD -> EXPIRED` and restore counters **atomically and conditionally**.
- Retain tombstones/terminal states long enough for idempotency and auditing.
- Let TTL delete terminal records only after workflows complete and retention policies permit.

**TTL is a data lifecycle mechanism, not a capacity-refunding transaction.**

---

## 9. Cassandra: Lightweight Transactions and Multi-Partition Limits

Cassandra optimizes operations around partition keys. For strict reservations, reading a counter and writing back via regular CQL allows two clients to act on stale state.

### 9.1. Inventory Table

~~~sql
CREATE TABLE inventory_by_resource (
  resource_id text PRIMARY KEY,
  available int,
  held int,
  confirmed int,
  version bigint
);
~~~

Suppose the resource currently holds:

~~~text
resource_id = sku-42
available   = 5
held        = 2
confirmed   = 93
version     = 7
~~~

### 9.2. Compare-and-Set Using LWT

The application reads value and version, computes the target state, and issues a conditional update:

~~~sql
UPDATE inventory_by_resource
SET available = 3,
    held = 4,
    version = 8
WHERE resource_id = 'sku-42'
IF version = 7;
~~~

If another request changed version, the condition fails and the application must re-read before retrying.

**This is CAS via Lightweight Transactions (LWT)**. LWT uses consensus within Cassandra's supported scope and incurs higher latency and cost than standard writes.

Ensure:

- Read `available >= q` before computing new values.
- Bind every CAS update strictly to the version read.
- On CAS failure, never blindly re-send the old computed values.
- Bound retries/backoff under high contention.
- Initialize resources/counters authoritatively.
- Match exact conditions/semantics to your Cassandra version and driver.

### 9.3. Single-Row CAS Is Not Enough for Two Rows

If inventory and reservations reside in different partitions:

~~~text
Inventory partition: resource_id = sku-42
Reservation partition: reservation_id = res-9001
~~~

CAS on inventory prevents counter over-deduction, yet does not guarantee **reservation record and counter commit together** when issued as two separate statements.

A standard Cassandra `BATCH` **is not a serializable SQL transaction** across partitions. Never assume wrapping two CQL statements in a batch provides a strict reservation state machine.

Strategies to consider:

- Colocate allocation state in one partition/unit with appropriate conditional semantics if the model permits without creating an extreme hot partition.
- Build a coordinator service with a reservation ledger, CAS, and explicit reconciliation.
- Use a transactional store for the **strict allocation decision**, while Cassandra stores read models or event history.
- Use pre-allocated quotas per shard/owner to lower contention alongside a capacity-adjustment protocol.

### 9.4. LWT Can Create Hotspots

Every request vying for the last ticket contends on the same row/version. Under high contention, LWT increases latency and retry failures.

Measure p95/p99, throughput, CAS rejections/conflicts, and failover—never rely solely on a tiny functional test of conditional updates.

---

## 10. Redis: Atomic Operations via Lua, but Durability Must Be Evaluated Separately

Redis processes commands on a primary sequentially per server execution model. A small Lua script can inspect and update multiple keys **atomically within script execution on that node**, avoiding races from separate `GET` and `DECR` calls.

### 10.1. Why GET + DECR Is Insufficient

Broken:

~~~text
Client A: GET available -> 1
Client B: GET available -> 1
Client A: DECR available -> 0
Client B: DECR available -> -1
~~~

Even though `DECR` is atomic, **the permission check** happened outside in two `GET` commands, allowing over-allocation.

### 10.2. Check-and-Allocate Script

Illustrative example using:

~~~text
KEYS[1] = {sku-42}:inventory
KEYS[2] = {sku-42}:reservation:res-9001
KEYS[3] = {sku-42}:expiry-index

ARGV[1] = quantity
ARGV[2] = expiresAtEpochMs
ARGV[3] = reservationId
~~~

~~~lua
local qty = tonumber(ARGV[1])
local expiresAt = tonumber(ARGV[2])
local reservationId = ARGV[3]

if not qty or qty <= 0 or qty % 1 ~= 0 then
  return {err = "INVALID_QUANTITY"}
end

if redis.call("EXISTS", KEYS[2]) == 1 then
  return "ALREADY_EXISTS"
end

local available = tonumber(
  redis.call("HGET", KEYS[1], "available")
)

if not available then
  return {err = "UNKNOWN_RESOURCE"}
end

if available < qty then
  return "OUT_OF_CAPACITY"
end

redis.call("HINCRBY", KEYS[1], "available", -qty)
redis.call("HINCRBY", KEYS[1], "held", qty)

redis.call(
  "HSET", KEYS[2],
  "state", "HELD",
  "quantity", qty,
  "expiresAt", expiresAt
)

redis.call(
  "ZADD", KEYS[3], expiresAt, reservationId
)

return "HELD"
~~~

Keys in Redis Cluster must share a **hash slot** if the script runs multi-key operations on one node. Hash tags like `{sku-42}` place them in the same slot per Redis Cluster rules.

**This Lua snippet is illustrative**, omitting full overflow checks, tenant authorization, auditing, confirm/cancel, persistence, terminal-record TTLs, and recovery flows.

### 10.3. Expiry Does Not Automatically Restore Held Quantities

In this example, expiry timestamps sit in a sorted set so workers can find due reservations.

Merely setting:

~~~text
EXPIRE reservationKey 600
~~~

and expecting Redis to increment `available` on key expiration is **wrong**: key expiration does not run a counter-restoring transaction.

The worker must:

1. Find reservations past their deadline.
2. Verify `state == HELD`.
3. In one script/atomic unit, transition state to `EXPIRED`.
4. `held -= q`, `available += q`.
5. Remove the ID from the expiry index.
6. Retain the terminal record long enough to block duplicate retries.

### 10.4. Atomic Lua Does Not Mean Node-Failure Durability

A Redis script is atomic on the executing server, yet writes still depend on **AOF/RDB, fsync mode, replication, and failover**. A write ACKed by the primary before reaching replicas or disk can still be lost on crash depending on configuration.

**Contention atomicity on a primary and durability across failovers are two separate problems.** For high-value resources, never treat an unpersisted Redis cache as the sole source of truth without meeting durability and recovery requirements.

### 10.5. Large Scripts Also Carry Cost

Lua runs on the server, so avoid scanning millions of reservations or executing slow loops in one script. Stick to O(1)/bounded operations, batch workers, and watch out for hot keys.

---

## 11. Time-Bounded Holds: Leases and Expiration

A reservation typically grants a 5- or 10-minute window to complete payment.

~~~text
createdAt = 10:00:00 UTC
expiresAt = 10:10:00 UTC
```

When the user does not complete payment, the system must **release the resource**. However, reaching the deadline and restoring counters are usually **two distinct moments**.

### 11.1. Business Expiration

A confirm request at 10:10:05 must be rejected if policy ends the hold at 10:10:00, even if the cleanup worker hasn't run yet.

Check:

~~~text
state == HELD
AND expiresAt > authoritativeNow
```

**Never use the user's device clock as the decision timestamp.** Backend/DB clocks can drift too; standardize expiration math, UTC, and a reliable time authority matching your architecture.

### 11.2. Physical Expiration and Capacity Restoration

A worker can poll every few seconds or run via a delay queue/scheduler:

~~~text
scan due reservations:
  state == HELD
  expiresAt <= now

for each:
  attempt atomic transition HELD -> EXPIRED
  if won:
    decrement held
    increment available
~~~

If the worker lags, expired resources **remain occupied in the counter** briefly. That causes temporary underutilization, which is **safer** than restoring `available` before guaranteeing the reservation can no longer confirm.

### 11.3. Never Let Confirm and Expire Both Win

Timeline:

~~~text
T1: Payment callback processes R.
T2: Expiry worker processes R.
T3: Both read state=HELD.
~~~

Correct:

~~~text
Payment:
  condition state=HELD and now<expiresAt
  transition to CONFIRMED
  held--, confirmed++

Expiry:
  condition state=HELD and now>=expiresAt
  transition to EXPIRED
  held--, available++
```

Conditions and updates must sit in one atomic unit or suitable transaction. Whichever wins, the other gets a conditional failure and **never adjusts counters a second time**.

### 11.4. Lease Renewal / Extension

Some resources allow extending a hold (e.g., user started checkout payment):

- Renew only when `state == HELD`.
- Cap maximum renewal count and total hold duration.
- Update `expiresAt` safely against competing expiry workers.
- Workers must verify the current deadline rather than acting on a stale scan result.
- Users cannot extend deadlines arbitrarily without authorization.

For long-running worker jobs, lease renewals also need **fencing tokens** so an expired worker cannot write results after a new worker took over.

### 11.5. Fencing Tokens When Exclusive Ownership Matters

Suppose worker A holds lease generation 41, pauses for a long time, and the lease expires. Worker B gets lease generation 42. When A resumes, the target system must reject operations carrying token 41 once it has seen token 42.

~~~text
Worker A: token=41  -> stale, reject
Worker B: token=42  -> current, accept
~~~

TTL/lease expiry **alone** does not prevent an old worker from executing side effects once it wakes up. Fencing must be enforced by the target resource or an authoritative coordinator.

---

## 12. Time-Windowed Limits: Quotas and Rate Limiting

"Limiting allocated quantity" can mean:

- **Total capacity:** only 100 tickets for an event.
- **Period quota:** max 100 requests/day per account.
- **Concurrency limit:** max 20 tasks running simultaneously.
- **Rate limit:** max 50 requests/second.
- **Budget:** max spend/units consumed per month.

These problems are **not identical**.

### 12.1. Fixed-Window Quota

For a 100 requests/day quota:

~~~text
Key = (tenantId, quotaType, UTC_DAY)
used = units granted in window
```

Needs atomic conditional increment:

~~~text
if used + q <= limit:
  used += q
  allow
else:
  reject
```

Day boundaries and timezones must be defined cleanly. A client in another timezone must not pick its own window to bypass quotas.

### 12.2. Sliding Window, Token Bucket, and Leaky Bucket

Common rate-limiting algorithms:

- **Fixed window:** simple, can permit bursts across window boundaries.
- **Sliding window:** tracks a rolling interval, smoother but requires different state/cost.
- **Token bucket:** tokens refill at a rate; allows bounded bursts.
- **Leaky bucket:** smooths processing/output rate.

These are **rate** problems, not necessarily inventory reservations. A token spent in a rate limiter is usually not refunded after a request enters the system, whereas concurrency slots must be released after a task completes.

### 12.3. Concurrent Slots via Leases

If only 20 jobs may run concurrently:

~~~text
maxSlots = 20
activeLeases <= 20
```

When a worker starts a task, it reserves a slot atomically; when done, it releases it. If the worker crashes, the lease expires and recovery reclaims the slot.

If a job runs long, renew its lease; target systems may need fencing tokens to block old workers once a slot is reassigned.

### 12.4. Per-Tenant Quotas

Never use a single global counter if the contract is "100 requests/day per tenant." Keys must include **tenantId + quota type + period**, and the backend must derive the authorized tenant from authentication/authorization rather than trusting a request field.

### 12.5. Remaining Queries Can Be Eventual; Enforcement Decisions Must Be Strict

Dashboards can read eventual models to display usage. Yet when strict quotas matter, admission decisions must evaluate **atomic authoritative state**, not a stale cached counter.

---

## 13. Multi-Resource: Reserving an Entire Cart

A cart contains:

~~~text
SKU-A: 2 units
SKU-B: 1 unit
SKU-C: 3 units
```

If A succeeds and B fails, the system must decide:

- **All-or-nothing:** reserve everything or nothing.
- **Partial allocation:** allow reserving whichever items are available.
- **Saga/compensation:** reserve sequentially and release prior holds if any step fails.

### 13.1. Transactions When Atomicity Scope Covers All Items

If the DBMS supports multi-item transactions across the relevant resource/hold items, bind the whole cart in one transaction, provided item counts, sizes, and service scope limits are respected.

Strength: single atomic outcome.

Trade-off: transactions increase contention, latency, and conflict rates when carts mix multiple hot SKUs.

### 13.2. Sagas and Compensation Beyond Transaction Scope

Illustrative flow:

~~~mermaid
flowchart TD
    A["Reserve SKU-A"] --> B{"A succeeded?"}
    B -->|"No"| Z["Reject cart"]
    B -->|"Yes"| C["Reserve SKU-B"]
    C --> D{"B succeeded?"}
    D -->|"No"| E["Release SKU-A"]
    E --> Z
    D -->|"Yes"| F["Reserve SKU-C"]
    F --> G{"C succeeded?"}
    G -->|"No"| H["Release A and B"]
    H --> Z
    G -->|"Yes"| I["All HELD, awaiting confirm"]
~~~

**Compensation is not instantaneous atomic rollback.** Between reserving A and releasing it, some capacity is temporarily locked. If a worker dies, retries and reconciliation are needed. All reserve/release actions must be idempotent.

### 13.3. Avoiding Deadlocks and Lock Contention

When locking/transacting across multiple resources, sort resource IDs deterministically to reduce cyclic waits. In distributed workflows, never rely on in-memory locks inside one Java instance since other instances do not share them.

### 13.4. Separating Inventory Commitments from Payment

Reserving stock before calling the payment provider lowers the risk of charging money without stock. Still, payment callbacks can arrive past expiry, so rules are required:

- If hold is still valid: confirm.
- If hold expired: never auto-increment sold; handle payment via refund/retry policy.
- If callback repeats: never confirm twice.
- If already confirmed and client timed out: return confirmed status on retry.

**Never let a payment callback force-allocate extra inventory just because "the customer already paid."**

---

## 14. Idempotency: Retries Must Not Double-Hold or Double-Release

Client sends a hold request:

~~~http
POST /reservations
Idempotency-Key: hold-cart-42-1

{
  "resourceId": "sku-42",
  "quantity": 2
}
~~~

Server reserves 2 units, but the response drops. The client retries.

If every retry creates a new reservation, the customer ends up holding 4, 6, or 8 units.

### 14.1. Three Required Identifier Groups

1. **Business request ID:** identifies one client intent.
2. **Reservation ID:** identifies the hold record.
3. **Resource ID:** identifies the held resource.

One request must deterministically map to the same reservation/result.

### 14.2. Retries Must Not Deduct Counters Again

Broken:

~~~text
Request #1:
  available -= 2
  create res-1
  response lost

Request #2:
  available -= 2
  create res-2
~~~

Logically sound:

~~~text
If requestId already processed:
  if payload matches:
    return previous reservation/result
  else:
    return conflict
Else:
  atomically create reservation and decrease capacity
~~~

If the old reservation already `EXPIRED`, retrying the same request ID **must not silently spin up a fresh hold** unless the API defines a new request with a new ID.

### 14.3. Idempotent Cancel

~~~text
First cancel:
  HELD -> CANCELLED
  available += 2

Retry cancel:
  state already CANCELLED
  no counter change
~~~

Likewise, an expiry worker receiving the same ID multiple times must never restore quantity twice.

### 14.4. Conditional Failure Is Not Always a New Business Error

A conditional insert failing because the ID already exists may mean the prior attempt succeeded. Re-read and verify the payload.

However, it could also be an **ID collision** with another request, so never blindly treat every duplicate key as success without checking.

---

## 15. Managing Expiration: Correctness First, Cleanup Second

A system handling 1 million holds/day cannot rely solely on TTL record deletion to restore capacity.

### 15.1. Using an Expiry Index/Queue

Maintain an index or queue ordered by `expiresAt`:

~~~text
Reservation R1 -> 10:05
Reservation R2 -> 10:08
Reservation R3 -> 10:11
~~~

Workers pull due reservations and then **revalidate** state and deadline at update time.

### 15.2. Never Treat a Stale Read as Proof to Release

Broken:

~~~text
T0: Worker reads R1 expiresAt=10:05.
T1: Client extends R1 to 10:15.
T2: Worker still releases R1 based on T0 snapshot.
~~~

Correct: use a conditional transition bound to **current version/deadline**, ensuring workers never release a legitimately renewed reservation.

### 15.3. Worker Crashing Mid-Flight

If an expiry worker picks up a job and crashes:

- The job may be redelivered.
- Transitions must be idempotent.
- Checkpoints mark completion only after state/counters update properly.
- If the DBMS times out after commit, the worker re-reads state rather than crediting twice.

### 15.4. Scanning All Reservations Is Too Expensive

A system with tens of millions of records should not periodically full-scan everything just to find a few newly expired holds. Index by state/deadline, time-bucket, or use a scheduler/queue, always re-checking live state before releasing.

### 15.5. Retain Terminal States Long Enough

If `CANCELLED` or `EXPIRED` records are purged by TTL too soon, late retries look like brand-new requests. Therefore, **idempotency record retention** is a separate policy, typically longer than the maximum possible retry window.

---

## 16. Concurrent Updates, Versions, and Optimistic Locking

Beyond conditional decrements, some schemas use **version** to catch concurrent modifications.

Resource:

~~~json
{
  "resourceId": "sku-42",
  "available": 5,
  "held": 2,
  "version": 17
}
~~~

Requests A and B both read version 17. A wants to hold 2:

~~~text
UPDATE only if version==17
  available = 3
  held = 4
  version = 18
~~~

B also tries against version 17 and fails. B must re-read version 18 and recompute.

### 16.1. When Does CAS Work Well?

- Target record holds small state with a known key.
- Moderate contention.
- Conflicts retry within bounded limits.
- Read-heavy workloads or modest concurrency per key.

### 16.2. Problems Under Extreme Contention

A flash-sale SKU draws thousands of simultaneous requests, nearly all contending on one version:

- High CAS failure rate.
- Retries inflate CPU/network load.
- p99 latency spikes.
- Users see failures even while capacity still exists.
- Hot partition bottlenecks throughput.

Here you must optimize how allocation rights are distributed rather than endlessly raising retry counts.

### 16.3. Pessimistic Locking

Some systems use locks or transactions to serialize access. Yet distributed locks:

- Can expire while the holder is still running.
- Need fencing tokens for side effects.
- Easily become bottlenecks.
- In-JVM locks only protect a single process.

**If an atomic conditional update in the DB protects the invariant, do not mechanically layer a distributed lock on top.**

---

## 17. Hot Resources and Quota Partitioning

A normal SKU gets a few requests/sec; a flash-sale SKU can draw tens of thousands of requests/sec. One counter document becomes a **hot key/hot partition**.

### 17.1. Why Naive Counter Sharding Is Dangerous

Suppose capacity = 100 split across 10 shards, each holding quota 10. If each shard grants only within its own quota, the total cannot exceed 100.

But if 10 shards all read "global available = 100" and each allocates freely without partitioned budgets, the system will over-allocate.

**Sharding is only safe when each shard owns a pre-assigned allocation budget or a synchronized global decision point exists.**

### 17.2. Escrow / Preallocated Quota

One approach:

~~~text
Total capacity = 100

Shard A allocated budget = 30
Shard B allocated budget = 30
Shard C allocated budget = 40

Invariant:
  granted(A) <= 30
  granted(B) <= 30
  granted(C) <= 40
  sum(budgets) = 100
~~~

Each shard allocates only from its assigned budget. When shard A runs out while B still has room, **rebalance quotas** using a safe transfer protocol—never arbitrarily bump budgets in two places.

### 17.3. Pros and Cons

Pros:

- Reduces contention on a single central counter.
- Scales throughput across multiple shards.
- Allows pre-allocating capacity per region/tenant.

Cons:

- One shard can appear sold out while capacity sits idle on another.
- Rebalancing quotas between shards requires sum-preserving protocols.
- A failed shard can strand unused budget.
- Monitoring and reconciliation become complex.
- Requires routing rules mapping users to shards.

### 17.4. Strict Caps vs. Overbooking

Some businesses intentionally **overbook** up to a threshold based on cancellation forecasts. That is a business policy, not a concurrency race bug.

When overbooking is permitted, change the invariant to the approved cap, e.g.:

\[
\mathrm{confirmed}+\mathrm{held}\le \mathrm{allowedLimit}
\]

with `allowedLimit` explicitly governed. Never use overbooking settings to mask concurrency bugs.

---

## 18. Concurrency Quotas Differ from Time-Window Quotas

### 18.1. "100 Requests Per Day" Quota

Logical key:

~~~text
(tenantId, operationType, UTC_DAY)
~~~

Conditional increment:

~~~text
if used + requestCost <= limit:
  used += requestCost
  allow
else:
  reject
~~~

Define timezones, business days, reset schedules, and whether failed requests refund quota.

### 18.2. "20 Concurrent Running Jobs" Limit

Invariant:

\[
activeLeases\le 20.
\]

Reserve a lease when a job starts; release when it finishes. If a worker dies, the lease expires and can be reissued. Guard against **stale workers writing results** after losing their lease using fencing tokens when side effects matter.

### 18.3. Rate Limits

Token buckets / sliding windows govern **throughput rate**, not necessarily inventory. Tokens consumed per request are usually not refunded per contract. Never equate "releasing a concurrency slot" with "refunding a rate-limit token" universally.

### 18.4. Per-Tenant Quotas

When the limit is 100 requests/day/tenant, keys must include tenant ID and the backend must derive the authorized tenant from auth context—never trust a client-supplied `tenantId` field blindly.

---

## 19. Read Model Consistency and Displayed Quantities

An e-commerce UI might show `available = 3` from a Redis cache or search index while the authoritative store is already sold out.

That is a display concern:

~~~text
Read model says: 3 left
Authoritative conditional reserve: OUT_OF_CAPACITY
~~~

Never let the frontend trust cached counts to confirm a reservation.

### 19.1. Two Categories of Data

- **Authoritative allocation state:** decides whether capacity can be granted.
- **Read model/display state:** powers search and approximate counts.

Read models may be eventual if UX allows; the reserve API must return decisions from the authoritative source.

### 19.2. Updating Cache Post-Commit

After a reserve transaction commits, emit an event to refresh caches. If the event lags, displayed counts stay briefly stale. Never rebuild counters from caches if caches are not authoritative.

### 19.3. Underutilization Is Safer Than Overselling

If the expiry worker lags, `held` ties up capacity past the deadline. That causes **temporary capacity leakage**, hurting conversion/UX.

Yet restoring `available` before confirming the hold can no longer transition lets a late payment callback confirm and cause over-allocation. When forced to choose, strict systems **protect the invariant** while keeping leakage low via reliable workers and monitoring.

---

## 20. Correctness Across Payment and External Systems

Holding stock does not mean payment succeeded. Components may interact as follows:

~~~mermaid
sequenceDiagram
    participant User as User
    participant Order as Order service
    participant DB as Reservation store
    participant Pay as Payment provider
    participant Worker as Outbox/expiry worker

    User->>Order: Reserve 2 units
    Order->>DB: Atomic hold + reservation
    DB-->>Order: HELD
    Order-->>User: Hold id + deadline
    User->>Order: Start payment
    Order->>Pay: Charge with idempotency key
    Pay-->>Order: Payment result/callback
    Order->>DB: Confirm if HELD and within policy
    DB-->>Order: CONFIRMED or EXPIRED
    Worker->>DB: Expire stale HELD records
~~~

Steps across the payment provider and DB **do not sit inside one standard transaction**. Handle late, duplicate, and out-of-order callbacks.

### 20.1. Callback Arriving After Expiry

Example:

~~~text
10:00 Hold created, expires 10:10
10:09 Payment initiated
10:11 Payment succeeded callback arrives
10:10 Expiry worker already released hold
~~~

Never auto-confirm an `EXPIRED` hold without re-allocating. Options include:

- Refunding/voiding the payment.
- Attempting a fresh allocation if policy permits and stock remains.
- Routing to a reconciliation/investigation state.
- Applying an explicit grace window for in-flight payments initiated before the deadline, if pre-designed.

### 20.2. Duplicate Callbacks

Payment providers can deliver the same callback multiple times. If the first transitioned `HELD -> CONFIRMED`, subsequent callbacks must observe `CONFIRMED` and **never increment confirmed again**.

### 20.3. Outbox

To notify downstream services when a reservation confirms, write an outbox event in the same transaction as the state transition when supported by the DBMS. A worker publishes events, and consumers process idempotently.

Never send external events from inside a retryable transaction callback. If the event publishes and the transaction rolls back, downstream consumers act on phantom state.

---

## 21. Failure Matrix: What Can Go Wrong?

| Failure Point | Consequence of Weak Design | Protection |
|---|---|---|
| Two requests both see available=1 | Grant 2/1 | Atomic conditional reserve |
| Counter deducted, reservation not created | Leaked slot with no owner | Transaction or reconciled protocol |
| Reservation created, counter not deducted | Unbacked hold | Conditional transaction/allocation |
| Reserve response lost | Retry creates two holds | Idempotency key and unique guard |
| Confirm and expire run concurrently | Both sell and release slot | Conditional atomic state transition |
| Cancel retried | Restores capacity multiple times | Release only from `HELD` |
| Expiry worker crashes | Stranded slots | Retries + expiry index + reconciliation |
| Expiry data purged early by TTL | Lost release evidence | TTL only terminal records appropriately |
| Late payment callback | Charged after hold expired | Refund/reconciliation or explicit grace policy |
| Replica/index lag | Shows available when sold out | Decide at authoritative source |
| Node lost after weak ACK | Confirmed hold vanishes | Proper durability/replication |
| Concurrent capacity edit | May allocate past new cap | Conditional capacity updates |
| Old job runs past lease expiry | Two workers act simultaneously | Fencing tokens |
| Misallocated shard quotas | Sum of grants exceeds capacity | Escrow/budget invariant |

### 21.1. Protect Durability Too

A reservation written atomically on one node that vanishes on failover due to weak ACK/persistence causes severe bugs:

~~~text
Client receives HELD
Client proceeds to pay
Primary loses write and fails over
Reservation no longer exists on new primary
~~~

**Atomicity stops races within the operation; durability preserves writes across crashes.** Both matter whenever a hold represents a real promise.

### 21.2. Never Assume Timeout Means Failure

A write may commit while the response drops. On retry, read by stable ID or rely on transaction idempotency semantics—never spin up a brand-new reservation.

---

## 22. Reconciliation: Restoring Invariants After Unexpected Faults

Even with transactions, systems need reconciliation to catch bugs, botched migrations, manual edits, or legacy data issues.

### 22.1. Reconciling Totals

Suppose a resource shows:

~~~text
capacity = 100
available = 17
held = 8
confirmed = 75
~~~

Check:

\[
17+8+75=100.
\]

Then verify `held` against the `HELD` ledger and `confirmed` against authoritative allocations using a consistent snapshot.

Reconciling while the system mutates continuously can report **phantom** drift if two collections are read at different instants. Use snapshots, versions, watermarks, or bounded quiescence windows.

### 22.2. Never Repair Counters Using an Eventual Sum

If a lagging secondary index scan reports `held=7` when authoritative state holds 8, overwriting the counter to 7 wrongly frees 1 slot.

Reconciliation must:

1. Identify the authoritative source.
2. Establish a consistent point-in-time view.
3. Compute and explain discrepancies.
4. Pause/guard writes or apply controlled repairs.
5. Audit who/what applied the fix.
6. Monitor whether drift recurs.

### 22.3. Retain Terminal Events Long Enough

`CANCELLED`, `EXPIRED`, and `CONFIRMED` reservations prove prior handling when late retries or callbacks arrive. Purging them early makes the system forget history and over-allocate. Retention must outlast maximum retry windows, payment callbacks, chargebacks, and audit requirements.

---

## 23. Observability: Which Metrics Show the System Is Safe?

| Category | Metric / Question | Purpose |
|---|---|---|
| Invariant | `available + held + confirmed == capacity` | Catch sum drift |
| Safety | Occurrences of `available < 0` or over-grants | Critical bugs |
| Demand | Reserve requests/s, accepted/s, rejected/s | Real load and demand |
| Contention | CAS/conditional failure rate | Hot keys and contention |
| Latency | Reserve/confirm/cancel p95, p99 | User SLOs |
| Expiry | Expiry backlog and release lag | Capacity leakage |
| State | Hold age distribution, overdue HELD count | Spot slow workers |
| Idempotency | Duplicate requests / replayed callbacks | Retries and network health |
| Payment | Paid-but-expired, refund/reconcile rates | Cross-service gaps |
| Data correctness | Counter–ledger mismatches | Sync/atomicity failures |
| Durability | Write timeouts, replication lag, rollbacks | Lost holds on failover |
| Hot partition | Writes/s per resource, throttling | Sharding/escrow decisions |
| Fairness | Wait times, per-tenant rejection rates | Prevent resource monopolization |
| Cost | Transaction units, storage, index/queue overhead | Cost forecasting |

### 23.1. Tiered Alerts

- **Critical:** `available < 0`, total granted > capacity, one seat with two `CONFIRMED` reservations.
- **High:** ledger/counter mismatch, both confirm and expire succeeding on one hold.
- **Medium:** expiry lag above threshold, rising conditional retry rates, hot-resource throttling.
- **Info:** cancelled holds, incomplete checkout rates, idempotent replay counts.

Never monitor only HTTP 200 counts. Track metrics reflecting **business invariants**.

## 24. Security and Tenant Isolation

In multi-tenant NoSQL:

- Resources must bind cleanly to a tenant or namespace.
- Allow callers to touch only reservations within their tenant/permissions.
- Never allow clients to forge `quantity`, `resourceId`, or `expiresAt` outside policy.
- Scope `requestId` uniqueness appropriately; never mix across tenants.
- Confirm/cancel APIs must verify ownership or service authorization.
- Avoid unnecessary PII/payment secrets in logs.
- Audit administrative capacity changes.
- Rate-limit reserve endpoints to block hold-hoarding attacks against competitors.

A quantity-valid conditional update lacking authorization still lets customer A cancel customer B's hold illegitimately.

### 24.1. Hold-Hoarding Abuse

An attacker can repeatedly reserve all inventory and wait for expiry, blocking real buyers even without overselling.

Mitigations include:

- Capping active holds per account, device, or tenant.
- Rate limits and bot defenses per product policy.
- Short hold deadlines suited to UX.
- No unlimited renewals.
- Priority/fair queuing under high demand.
- Distinguishing holds with active payment attempts from idle holds.

**Safety does not equal fairness or availability.** A system can avoid overselling while still being drained by abuse.

---

## 25. Concurrency Testing: Never Test Only One Request at a Time

A test suite must validate invariants under contention and faults.

### 25.1. Last-Ticket Test

~~~text
capacity=1
100 concurrent requests, each holding qty=1
```

Expectation in a strict system:

~~~text
successfulDistinctReservations <= 1
available >= 0
held + confirmed <= 1
```

If every request carries a distinct ID, at most one succeeds. Out-of-stock rejections must be distinguished from timeouts/unknown outcomes.

### 25.2. 100-Ticket Multi-Request Test

~~~text
capacity=100
1,000 concurrent requests, each qty=1
```

Expectations:

- At no instant does authoritative allocation exceed 100.
- Successful holds never exceed 100.
- After cancelling/expiring specific holds, `available` matches the formula.
- Retrying the same ID claims no extra slots.

### 25.3. Confirm vs. Expire Race Test

For a reservation near its deadline:

~~~text
Thread A: confirm
Thread B: expire
```

Expect exactly one terminal transition to succeed. Counters shift once in the matching direction.

### 25.4. Mid-Step Crash Testing

When counter and reservation live in two places, simulate crashes:

1. Before updating counter.
2. After deducting counter, before writing reservation record.
3. After writing record, before returning response.
4. After transaction commit, before publishing event.
5. After release, before ACKing the expiry worker.

With a scoped transaction, half-completed states must never commit. With a saga, recovery/reconciliation must restore consistency.

### 25.5. Realistic Data and Hot-Workload Testing

In a test environment:

- Mix many cold SKUs with one extreme hot SKU.
- Run repeated reserve/cancel/confirm cycles with retries and network latency.
- Inspect p95/p99, conflicts, throttling, and expiry backlog.
- Exercise primary failover/replica lag where permitted.
- Reconcile every successful reservation.

Never intentionally break production to test races or durability.

### 25.6. Logical Invariant Assertions

~~~java
record ResourceSnapshot(
    long capacity,
    long available,
    long held,
    long confirmed
) {}

static void assertInvariant(ResourceSnapshot s) {
    if (s.available() < 0 || s.held() < 0
            || s.confirmed() < 0) {
        throw new AssertionError("Negative counter");
    }

    if (s.available() + s.held() + s.confirmed()
            != s.capacity()) {
        throw new AssertionError("Capacity invariant broken");
    }
}
~~~

**Read the authoritative snapshot consistently** so assertions never fire falsely from reading individual counters at different instants. Code illustrates the invariant concept only.

---

## 26. Practice Exercise: 100 Event Tickets

Context:

~~~text
Event ID: event-42
Tickets: 100
Hold TTL: 10 minutes
Max per request: 4 tickets
3,000 reserve requests in 5 seconds
Payment callbacks may arrive late or repeat
Reservations tracked by customerId
Application runs across multiple Java instances
```

### Requirement 1: Define Invariants

Set variables:

\[
C=100,\quad A+H+S=C.
\]

Define new-hold, confirm, and release rules preventing overselling.

### Requirement 2: Design Schema

Propose at least two document/item types:

~~~json
{
  "resourceId": "event-42",
  "capacity": 100,
  "available": 100,
  "held": 0,
  "confirmed": 0
}
~~~

~~~json
{
  "reservationId": "res-9001",
  "requestId": "client-intent-001",
  "resourceId": "event-42",
  "customerId": "customer-42",
  "quantity": 2,
  "state": "HELD",
  "expiresAt": "2026-11-14T08:10:00Z"
}
~~~

Identify the unique constraint or conditional insert needed to block duplicate retries.

### Requirement 3: Choose Technology

Compare:

1. MongoDB atomic updates + transactions.
2. DynamoDB conditional updates + `TransactWriteItems`.
3. Cassandra LWT with its multi-partition limitations.
4. Redis Lua paired with durability/replication policies.

For each option, answer:

- **Where does the capacity decision live?**
- **Are reservation record and counter atomic together?**
- **How are two requests racing for the last ticket resolved?**
- **How are post-commit timeouts handled?**
- **What risks arise if the primary fails right after ACK?**

### Requirement 4: Design the API

Design:

~~~http
POST /reservations
POST /reservations/{id}/confirm
POST /reservations/{id}/cancel
GET  /reservations/{id}
~~~

For each endpoint, specify:

- Authorization.
- Idempotency key.
- Preconditions.
- Conditional state transitions.
- Responses for out-of-capacity, expired, conflict, or unknown outcomes.
- How post-commit side effects/notifications are dispatched.

### Requirement 5: Expiry Worker

Design:

- How due holds are fetched.
- How claims/retries work.
- The `HELD -> EXPIRED` condition.
- How counters update exactly once.
- Handling concurrent payment confirmations.
- Reconciliation if a worker crashes.

### Requirement 6: Performance

Given 3,000 requests in 5 seconds contending on one resource; average arrival rate:

\[
\lambda = 3000 / 5 = 600\ \text{requests/sec}.
\]

Explain:

- Why contention can be severe despite high overall database throughput?
- With only 100 tickets, when does early rejection make sense for 3,000 requests?
- Is escrow/sharding needed?
- Which metrics guide the decision?
- Can optimizing read models replace atomic grants?

### Solution Hints

One strict-capacity approach:

1. Authoritative resource holds `available`, `held`, `confirmed`.
2. API validates `1 <= qty <= 4`, tenant, and request ID.
3. Transaction/atomic protocol reserves only when `available >= qty`.
4. Same atomic unit creates `HELD` record and updates counters.
5. Payment confirms only while state is `HELD` and before deadline.
6. Cancel/expire releases via conditional state transitions.
7. TTL cleans terminal records **after** business workflows finish.
8. Retries with the same request ID never create new holds.
9. Reconciliation catches counter/ledger drift.
10. Test 3,000 concurrent requests with simulated timeouts and failovers.

## 27. Practice Exercise: 20 Concurrent Jobs Quota

A background job platform limits each tenant to 20 concurrent jobs.

Requirements:

- Allow reserving a slot when `activeLeases < 20`.
- Each slot has `leaseId`, `ownerId`, `expiresAt`, `generation`.
- Worker heartbeats extend leases.
- Crashed workers have their slots reclaimed.
- A stale worker waking up after losing its lease must not overwrite results from a new session.
- Retrying a job must never acquire two simultaneous leases.

Explain why:

- Plain `INCR active` can exceed the limit without conditions.
- TTL deleting a lease does not decrement the counter.
- Releases must be idempotent.
- Fencing tokens must be validated by the result-writing target.
- Per-tenant limits must hold across multiple concurrent Java worker instances.

## 28. Common Pitfalls

| Mistake | Consequence | Right Approach |
|---|---|---|
| Reading `available` and checking in Java | Two requests both reserve the last unit | Atomic conditional grant |
| Atomic decrement without creating hold in proper scope | Lost reservations or leaked capacity | Transaction / protocol with recovery |
| Deciding based on a cached counter | Oversells when cache is stale | Decide against authoritative state |
| Allowing `available` to go negative | Exceeds limits | Preconditions and assertions |
| Retrying with a new reservation ID | Multiple holds created | Stable request/reservation IDs |
| Cancel/expire adding back without checking state | Double release | Release once from `HELD` only |
| Confirming without checking deadline | Sells expired holds | Conditional transition using authoritative time |
| Expecting Redis TTL to restore counters | Stuck counters or lost evidence | Expiry worker releases atomically |
| Treating DynamoDB TTL as a transaction | Item vanishes without restoring stock | State machine + transactions |
| Treating Cassandra QUORUM as multi-partition txn | Counters and ledger drift | Understand CL/LWT and limits |
| Unbounded LWT retries | Hot keys stall under congestion | Retry budgets, backoff, contention metrics |
| Treating Redis Lua as multi-node durability | Holds vanish on failover | Persistence/replication/failure modeling |
| Payment callback force-selling because money cleared | Oversells past expiry | Reconcile/refund or re-allocate by policy |
| Repairing counters from read-model snapshots | Wrong values due to eventual lag | Reconcile from consistent source |
| Splitting counters without splitting budgets | Shards over-allocate past total | Escrow/preallocated quotas |
| Assuming lease expiry stops old workers automatically | Stale workers cause side effects | Fencing tokens |
| No cap on holds per user | Bots lock up all inventory | Fairness/rate limits/abuse defenses |
| Using in-JVM locks across multiple instances | Other instances ignore local locks | Atomic DB or distributed protocol |
| Running only sequential tests | Misses all race conditions | Concurrency/failure injection tests |
| Tracking only HTTP 200s | Misses invariant drift | Invariant/reconciliation/expiry metrics |

---

## 29. Summary

**Resource reservations and allocation limits** are problems of **correctness under concurrency**, not merely decrementing a counter.

Core principles:

1. **Define invariants first:** `available + held + confirmed = capacity`, non-negative values, and never exceeding limits.
2. **Allocate atomically and conditionally:** never execute `read -> if -> write` as separate interleavable steps.
3. **Keep counters and reservations consistent:** use transactions where supported, or protocols with idempotency, recovery, and reconciliation where cross-item atomicity is absent.
4. **Explicit state machines:** `HELD`, `CONFIRMED`, `CANCELLED`, `EXPIRED`, and valid transitions.
5. **Confirm, cancel, and expire race safely:** each hold confirms or releases exactly once.
6. **TTL does not restore capacity:** separate background cleanup from conditional release transitions.
7. **Retry with stable IDs:** network timeouts never prove a write failed to commit.
8. **Know DBMS boundaries:** MongoDB document atomicity/transactions, DynamoDB conditions/transactions, Cassandra LWT, Redis Lua, and durability.
9. **Plan for hot resources:** CAS contention, preallocated quotas/escrow, and fairness without breaking invariants.
10. **Monitor and drill failures:** safety metrics, expiry lag, payment mismatches, reconciliation, and fault tests.

**A reliable NoSQL resource allocator knows not only "how much is left," but guarantees "who holds how much, for how long, under what condition it may confirm, and how no unit is ever granted or refunded twice."**
