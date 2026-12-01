# Ordering, Reservations, and Quantity-Related Invariants

In a NoSQL application, saving an order or a reservation record is easy. The much harder problem is **never allocating a finite quantity to more people than permitted**, even when hundreds of customers order simultaneously, servers crash, users pay late, or the same request is retried. This is a classic problem in **Data Grouping and Invariants**: identify which conditions must always hold, set proper data grouping boundaries, and choose operations atomic enough to preserve those conditions.

Imagine a workshop with 12 general-admission tickets where customers can hold tickets for 10 minutes before paying. If only one ticket remains and two requests both read “one available” and both succeed in creating an order, the system has oversold, even though every individual read and write executed cleanly.

This lesson uses a fixed-capacity ticket example to explain supply, holding, confirmation, and release. It then extends to physical inventory, multiple SKUs, multiple warehouses, numbered seats, and cross-region quotas. The MongoDB, Redis, and other NoSQL examples illustrate **how to reason**, without claiming every version or topology shares the same guarantees.

## 1. Identify the Right Entities and Responsibilities

For a reservation command, there are usually at least four entities:

| Entity | Core data | Question it is responsible for |
|---|---|---|
| `CapacityPool` | Capacity, available to hold, held, confirmed | Does the pool have enough quota left? |
| `Reservation` | ID, pool, user, quantity, status, expiration | Who is holding how much, and until when? |
| `Order` | Line items, locked-in prices, customer, order lifecycle | What did the customer order, and what state is the order in? |
| `PaymentAttempt` | Payment attempt ID, authorize/capture/refund state | Is a payment being processed twice? |

Operations may also require `InventoryLedger` (a quantity movement journal) and `OutboxEvent` (committed events awaiting sync to other systems). You do not have to split every entity into a separate database, but you must clearly define **the authoritative data source** for each invariant.

An illustrative pool:

~~~json
{
  "_id": "event-42:standard",
  "capacity": 12,
  "available": 12,
  "held": 0,
  "confirmed": 0,
  "version": 1
}
~~~

A reservation created after holding two slots successfully:

~~~json
{
  "_id": "res-1001",
  "poolId": "event-42:standard",
  "orderId": "ord-7788",
  "customerId": "u42",
  "quantity": 2,
  "status": "HELD",
  "createdAt": "2026-11-14T09:00:00Z",
  "expiresAt": "2026-11-14T09:10:00Z"
}
~~~

In this model, `confirmed` represents sold tickets that **still occupy capacity**, not physical goods already shipped out of a warehouse. When moving to e-commerce inventory, distinguish counters according to real warehouse rules.

## 2. Write Invariants as Formulas Before Writing APIs

Let:

- `C`: granted capacity of the pool.
- `A`: quantity available for new holds.
- `H`: quantity currently held validly.
- `K`: confirmed quantity still occupying quota.

Conservation invariant:

\[
C = A + H + K
\]

and:

\[
C,A,H,K \in \mathbb{Z}_{\ge 0}
\]

A request to hold `q` slots requires `q>0` and `A\ge q`. On success:

\[
(A,H,K)\longrightarrow(A-q,H+q,K)
\]

When confirming an active hold:

\[
(A,H,K)\longrightarrow(A,H-q,K+q)
\]

When cancelling or expiring before confirmation:

\[
(A,H,K)\longrightarrow(A+q,H-q,K)
\]

| State transition | Available | Held | Confirmed | Condition |
|---|---:|---:|---:|---|
| Hold `q` | −q | +q | 0 | `q>0`, `A≥q` |
| Confirm `q` | 0 | −q | +q | Reservation still `HELD`, not expired |
| Cancel/expire hold `q` | +q | −q | 0 | Applies to `HELD` once only |
| Increase capacity `q` | +q | 0 | 0 | Simultaneously `C+=q` |
| Decrease capacity `q` | −q | 0 | 0 | `A≥q`, simultaneously `C-=q` |
| Cancel confirmed ticket for resale | +q | 0 | −q | Permitted by business rules |

Quantities should be **bounded integers**, validated at the API boundary: reject negative or zero quantities, purchase-limit violations, integer overflows, or non-existent pools. Use integers for item quantities; for prices, typically use minor currency units or an appropriate decimal type, never arbitrary binary floats for money.

Conserving counters alone is not enough. Additional cross-entity invariants are needed:

1. A `Reservation` cannot be both `CONFIRMED` and `EXPIRED`.
2. Retrying the same intent never grants quota a second time.
3. An `Order` is reported as `HELD` only when all required line items are held.
4. Never capture payment a second time because the first response was lost.
5. A numbered seat cannot have two valid holders simultaneously.
6. If an operation fails mid-way, no quota stays stuck indefinitely without detection/recovery.

## 3. Check-Then-Write Race Conditions

Suppose `available=1`:

~~~text
Request A                         Request B
---------                         ---------
READ available -> 1
                                  READ available -> 1
IF available >= 1: TRUE
                                  IF available >= 1: TRUE
WRITE available = 0
                                  WRITE available = 0
CREATE reservation A
                                  CREATE reservation B
~~~

Two reservations were created for a single slot. This is a **non-atomic read–check–write** bug. An in-memory lock inside one process does not stop other API instances from reading and writing the same pool; caching can make read values even staler.

Allocation decisions require an operation like:

~~~text
ATOMIC:
  IF available >= quantity
     available -= quantity
     held += quantity
     return SUCCESS
  ELSE
     return INSUFFICIENT_CAPACITY
~~~

Implementation options include conditional updates, compare-and-swap, transactions, or a serialized command handler. Even a time-bounded distributed lock does not protect the invariant by itself if an old lock holder's lease expires and it still writes; version/fencing checks are needed at the data source.

## 4. Aggregate Roots and Atomicity Boundaries

An **aggregate root** is the entry point operations must pass through to protect a set of invariants. For a 12-ticket quota, the pool can act as the root owning capacity. However, reservations have independent lifecycles and grow over time; do not embed millions of reservations inside one document just to get atomic updates.

Two classic designs:

**Design A: sum active reservations on each hold.**

~~~text
used = SUM(quantity WHERE status IN ('HELD','CONFIRMED'))
IF used + requested <= capacity:
    INSERT reservation
~~~

Without an appropriate transaction or isolation level, concurrent requests can all observe the old sum and insert reservations. A fast aggregation query does not act as a business lock.

**Design B: authoritative counters in the pool.**

~~~text
CapacityPool
  capacity = 12
  available = 7
  held = 3
  confirmed = 2

Reservation res-1: HELD, quantity=2
Reservation res-2: HELD, quantity=1
...
~~~

Conditional updates keep counters non-negative. Yet if deducting the pool succeeds and the process crashes before inserting the `Reservation`, quota is held with no record left to expire. Thus, **internal pool invariants** and **pool–reservation consistency** are two separate layers.

Three ways to connect them:

- Multi-document transactions when the engine and topology support the required scope.
- A small aggregate document holding exactly the data that must change together (avoiding unbounded lists).
- Sagas/state machines with ledgers, idempotency, and reconciliation when transactions are unavailable.

## 5. Reservation State Machine

The system needs an explicit state machine rather than a bare `reserved=true` flag:

~~~mermaid
flowchart TD
    A["REQUESTED"] --> B{"Pool has sufficient quantity?"}
    B -->|No| R["REJECTED"]
    B -->|Yes| H["HELD"]
    H --> C["CONFIRMED"]
    H --> E["EXPIRED"]
    H --> X["CANCELLED"]
    C --> F["FULFILLED / USED"]
    C --> Y["CANCELLED_AFTER_CONFIRM if permitted"]
~~~

Every branch out of `HELD` must be guarded by a state predicate. Only one of `CONFIRMED`, `EXPIRED`, or `CANCELLED` may win. Once confirmed, a timeout worker must not return quota; once expired, it must not confirm as if still valid.

`Order` has a different state machine:

~~~text
CREATED -> PENDING_HOLD -> HELD -> PAYMENT_PENDING
        -> PAYMENT_AUTHORIZED -> CONFIRMED -> FULFILLMENT

Error branches:
PENDING_HOLD -> HOLD_FAILED
PAYMENT_PENDING -> PAYMENT_FAILED
CONFIRMED -> PAYMENT_RECONCILIATION (if external capture is unclear)
~~~

`Reservation` governs **quota-holding rights**; `Order` governs **the purchase contract**; `PaymentAttempt` governs **financial side effects**. Collapsing everything into a single `PAID` status makes it hard to tell whether stock was fully held, whether payment can retry, or whether a refund is owed.

## 6. Conditional Updates on a Single MongoDB Document

In MongoDB, updating a single document combines the filter predicate and mutations in one atomic operation.

~~~javascript
db.capacityPools.insertOne({
  _id: "event-42:standard",
  capacity: 12,
  available: 12,
  held: 0,
  confirmed: 0,
  version: 1
});
~~~

Hold 2 slots if and only if enough remain:

~~~javascript
const quantity = 2;

const result = db.capacityPools.updateOne(
  {
    _id: "event-42:standard",
    available: { $gte: quantity }
  },
  {
    $inc: {
      available: -quantity,
      held: quantity,
      version: 1
    },
    $currentDate: { updatedAt: true }
  }
);

if (result.matchedCount !== 1) {
  print("INSUFFICIENT_CAPACITY or pool does not exist");
}
~~~

When competing for the last slot, checking `available >= quantity` inside the update prevents both operations from deducting based on stale reads. Still, this example **has not created the Reservation**. If updating the pool and inserting the `Reservation` are two separate statements, a mid-way crash can lose the hold or create orphaned quota:

~~~javascript
// NOT a complete workflow when both statements sit outside a transaction.
db.capacityPools.updateOne(
  { _id: poolId, available: { $gte: quantity } },
  { $inc: { available: -quantity, held: quantity } }
);

// If the server crashes here, quota decreased without a Reservation record.
db.reservations.insertOne({
  _id: reservationId,
  poolId,
  quantity,
  status: "HELD"
});
~~~

You need cross-document atomicity or an explicit recovery workflow. Single-document atomicity does not automatically make a multi-document workflow atomic.

## 7. Transaction to Hold Pool and Create Reservation

Node.js example with the official MongoDB driver. Requires a transaction-capable topology, proper tenant access control, and pre-created collections. The goal is seeing steps commit or abort together.

~~~javascript
async function reserveSeats(client, db, command) {
  const { reservationId, orderId, poolId, quantity, now } = command;

  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new Error("INVALID_QUANTITY");
  }

  const expiresAt = new Date(now.getTime() + 10 * 60 * 1000);
  const session = client.startSession();

  try {
    return await session.withTransaction(async () => {
      // Same reservationId represents one unique business intent.
      const existing = await db.collection("reservations").findOne(
        { _id: reservationId },
        { session }
      );

      if (existing) {
        const sameRequest =
          existing.orderId === orderId &&
          existing.poolId === poolId &&
          existing.quantity === quantity;

        if (!sameRequest) {
          throw new Error("IDEMPOTENCY_KEY_REUSED");
        }

        return existing; // Do not deduct quota again.
      }

      const changed = await db.collection("capacityPools").updateOne(
        {
          _id: poolId,
          available: { $gte: quantity }
        },
        {
          $inc: {
            available: -quantity,
            held: quantity,
            version: 1
          }
        },
        { session }
      );

      if (changed.matchedCount !== 1) {
        throw new Error("INSUFFICIENT_CAPACITY");
      }

      const reservation = {
        _id: reservationId,
        orderId,
        poolId,
        quantity,
        status: "HELD",
        createdAt: now,
        expiresAt
      };

      await db.collection("reservations").insertOne(
        reservation,
        { session }
      );

      return reservation;
    }, {
      readConcern: { level: "snapshot" },
      writeConcern: { w: "majority" }
    });
  } finally {
    await session.endSession();
  }
}
~~~

Key points:

1. `reservationId` is generated **deterministically** for one intent, never regenerated on retry.
2. Checking and decrementing the pool happen in a single conditional update.
3. Inserting the `Reservation` and updating the pool share the same transaction.
4. `Reservation._id` enforces uniqueness; on race/duplicate-key errors, handle according to transaction state and return the existing result.
5. A commit may succeed while the client misses the response. Retrying with the same ID must return the prior outcome without granting extra quota.
6. The transaction callback can rerun on write conflicts/retries; **never call payment providers or send emails inside the callback**.

This snippet omits many production concerns: user auth, per-user ticket caps, scoped idempotency keys, bounded retries/backoff, unified deadlines, API error mapping, and monitoring. It also does not finalize `Order`; if `Order` must transition simultaneously, include that update in the transaction boundary or design a corresponding workflow.

## 8. Confirm: Transitioning HELD to CONFIRMED Exactly Once

When payment is authorized and the `Reservation` is still valid:

~~~text
Reservation: HELD -> CONFIRMED
Pool:
  held      -= quantity
  confirmed += quantity
Order:
  transition status per policy
Outbox:
  record confirmed event
~~~

Protocol:

~~~text
BEGIN TRANSACTION
  require reservation.status == HELD
  require reservation.expiresAt > authoritativeNow
  require valid payment authorization per workflow

  conditional UPDATE reservation:
       HELD -> CONFIRMED

  UPDATE pool:
       held -= quantity
       confirmed += quantity

  UPDATE order to expected state
  INSERT outbox event with stable event ID
COMMIT
~~~

MongoDB conditional predicate on `Reservation`:

~~~javascript
db.reservations.updateOne(
  {
    _id: reservationId,
    status: "HELD",
    expiresAt: { $gt: now }
  },
  {
    $set: {
      status: "CONFIRMED",
      confirmedAt: now
    }
  }
);
~~~

This single command **is not the full solution** because pool and `Order` must also update; ensure all effects commit together or compensate properly. A retry observing `Reservation` already `CONFIRMED` must return the current state without incrementing `confirmed` again.

The value of `now` must follow a trusted clock policy. A node with clock skew must not confirm an expired hold just because its local clock lags. Applications must define authoritative time sources and acceptable clock drift.

## 9. Expiration and TTL Are Not the Same

Setting a 10-minute TTL on a `Reservation` document usually only asks the database to **expire or purge the record**. It does not increment `available` or decrement `held` in the pool. If TTL deletes the record before reconciliation, the system may even lose the metadata needed to release quota.

An expiration worker must transition state conditionally:

~~~text
IF reservation.status == HELD
AND reservation.expiresAt <= authoritativeNow:
    change status to EXPIRED
    pool.held -= quantity
    pool.available += quantity
    record ledger / outbox when required
ELSE:
    do nothing
~~~

This must be implemented with transactions/compare-and-swap and proper recovery mechanisms.

### The Confirm–Expire Race

~~~text
Confirm worker                      Expiry worker
--------------                      -------------
Read HELD                           Read HELD
Try HELD -> CONFIRMED               Try HELD -> EXPIRED

Only one state transition commits successfully.
The losing branch re-reads state and does not touch counters again.
~~~

If confirm wins, expiry must not release slots. If expiry wins, confirm is rejected and the payment authorization must be voided/refunded per contract. Under transactions, one branch may hit a write conflict and handle retries.

After reaching `EXPIRED`, retain the record long enough for auditing/idempotency before purging per retention rules. **TTL record cleanup is distinct from business quota release.**

## 10. Idempotency: A Retry Is Not a New Intent

A client can time out after the server commits:

~~~text
Client                         Server
  POST /reservations --------> COMMIT succeeds
  response lost <---X
  retry same key ------------> return existing reservation
~~~

If the retry generates a new `reservationId`, the pool can be deducted twice. Separate:

- Request ID for a single HTTP attempt.
- Business idempotency key for a **hold intent**.
- `PaymentAttempt` ID for an authorize/capture attempt.
- Event ID for an outbox message that may be published repeatedly.

Example:

~~~http
POST /v1/reservations
Idempotency-Key: hold-u42-cart771-v1
Content-Type: application/json

{
  "poolId": "event-42:standard",
  "quantity": 2,
  "orderId": "ord-7788"
}
~~~

Rules:

| Scenario | Outcome |
|---|---|
| Same key, same payload | Return existing result/status |
| Same key, different payload | Reject clearly as conflict |
| Commit succeeded but response lost | Retry with same key; do not reserve again |
| Reservation already `EXPIRED` | Return expired state; a new hold needs a new intent |
| Consumer sees `ReservationConfirmed` multiple times | Deduplicate by event ID; do not repeat side effects |

Idempotency keys must bind to user/tenant and canonicalized payload, and remain retained long enough for retry and reconciliation windows. Never infer from an “exactly once” feature name that all external side effects execute only once.

## 11. Multi-SKU Orders and Cross-Pool Invariants

Order:

~~~text
Order ord-7788:
  SKU-A, Warehouse HN, qty=2
  SKU-B, Warehouse HN, qty=1
  SKU-C, Warehouse HCM, qty=3
~~~

Each pool may always preserve `available >= 0`, yet the `Order` holds only two of three lines. Add the invariant:

> An `Order` may transition to `HELD` or `CONFIRMED` only when all required line items are held/confirmed per business policy.

If the engine supports a suitable transaction across those pools:

~~~text
BEGIN TRANSACTION
  conditional reserve SKU-A qty=2
  conditional reserve SKU-B qty=1
  conditional reserve SKU-C qty=3
  create reservation records
  set Order.status = HELD
  insert outbox event
COMMIT
~~~

One insufficient line aborts everything. However, transactions have limits and costs regarding item/partition count, duration, contention, and topology; verify your exact engine.

### Saga When Multi-Pool Transactions Are Unavailable

~~~mermaid
flowchart TD
    A["Order PENDING_HOLD"] --> B["Hold SKU-A"]
    B --> C{"Succeeded?"}
    C -->|No| R["HOLD_FAILED"]
    C -->|Yes| D["Hold SKU-B"]
    D --> E{"Succeeded?"}
    E -->|No| X["Release SKU-A"]
    E -->|Yes| F["Hold SKU-C"]
    F --> G{"Succeeded?"}
    G -->|No| Y["Release SKU-A and SKU-B"]
    G -->|Yes| H["Order HELD"]
    X --> R
    Y --> R
~~~

Each individual hold must be safe within its pool. Sagas carry `PENDING_HOLD`/`PARTIAL_HOLD` states and retryable compensation. Never mark `Order` as `HELD` when only partially held, and never call a saga an atomic transaction: briefly, part of the quota is held even though the order may still fail.

## 12. Payments Sit Outside the Database Transaction

A database transaction cannot atomically commit alongside an external payment API.

An authorize/capture workflow might:

1. Create a `HELD` `Reservation`.
2. Send authorize with a stable `paymentAttemptId`.
3. Once authorized, if the `Reservation` is still valid, confirm conditionally.
4. Capture/finalize payment per provider rules.
5. If capture outcome is unknown, move `Order` to `PAYMENT_RECONCILIATION` instead of guessing.
6. Trigger fulfillment/notifications from committed state and events with stable IDs.

If funds were captured after the hold expired, the system needs void/refund/reconciliation. If confirmed and capture then fails, apply rules for temporary holds, cancellation, or manual intervention; **never automatically release quota without knowing payment status**.

Never call payment APIs inside a retryable transaction callback—that can fire multiple external charges while the database commits once.

## 13. Outbox and Ledger

A ledger records quantity movements:

~~~json
{
  "_id": "ledger-hold-res1001",
  "poolId": "event-42:standard",
  "reservationId": "res-1001",
  "type": "HOLD",
  "availableDelta": -2,
  "heldDelta": 2,
  "confirmedDelta": 0,
  "occurredAt": "2026-11-14T09:00:00Z"
}
~~~

An outbox records events awaiting emission:

~~~json
{
  "_id": "evt-res1001-held",
  "type": "ReservationHeld",
  "aggregateId": "res-1001",
  "aggregateVersion": 1,
  "status": "PENDING",
  "payload": {
    "poolId": "event-42:standard",
    "quantity": 2
  }
}
~~~

Record the outbox entry alongside the business change when guaranteeing “once committed, the event can always be published.” Because the publisher worker can crash after sending an event before marking it `SENT`, downstream consumers must be idempotent.

A ledger can serve as the source of truth in an event-sourced architecture or as an audit log reconciled against the pool. Designate clear authority so an eventually consistent dashboard is never used to decide the last slot.

## 14. Guarantee Groups Across NoSQL Systems

It is wrong to say “no NoSQL database has transactions.” It is equally wrong to assume all transactions share the same scope.

| Illustrative technology | Mechanisms to inspect | Limits |
|---|---|---|
| MongoDB | Atomic document updates, conditional predicates, multi-document transactions | Topology, write conflicts, retries, cross-shard cost |
| DynamoDB | Conditional writes, CAS/versions, transactional writes | Transaction limits, hot partitions, consistency |
| Redis | Atomic commands, Lua/Functions | Cluster hash slots, durability, replication/failover |
| Cassandra/ScyllaDB | Conditional updates/LWT | Partitions, serial consistency, contention |
| Other KV/document stores | CAS, versioning, or transactions | Is atomicity key/document/partition-scoped or multi-entity? |

### DynamoDB-Style Conditional Update

Pseudocode:

~~~text
UpdateItem(
  Key = { poolId: "event-42:standard" },
  ConditionExpression = "available >= :q",
  UpdateExpression = "SET available = available - :q,
                          held = held + :q"
)
~~~

This illustrates the concept, not a complete SDK request. Guarding counters on one item does not protect inserting a `Reservation` in another item; use a transaction or recovery mechanism.

### Redis-Style Atomic Script

~~~lua
local q = tonumber(ARGV[1])
if not q or q <= 0 or q % 1 ~= 0 then
  return redis.error_reply("INVALID_QUANTITY")
end

local available = tonumber(redis.call("HGET", KEYS[1], "available"))
if not available then
  return redis.error_reply("POOL_NOT_FOUND")
end

if available < q then
  return 0
end

redis.call("HINCRBY", KEYS[1], "available", -q)
redis.call("HINCRBY", KEYS[1], "held", q)
return 1
~~~

The script checks and shifts counters in a single server execution, **without creating a durable `Reservation`**. Under Redis Cluster, multi-key operations have hash-slot constraints; persistence/replication and failover must also be evaluated if Redis acts as an authoritative store.

### Conditional CQL

~~~sql
UPDATE capacity_by_pool
SET available = 9
WHERE pool_id = 'event-42:standard'
IF available = 10;
~~~

This illustrates compare-and-set against an expected value. It does not update `held` simultaneously unless specified and does not imply multi-table/multi-partition transactions. Check LWT scope and guarantees for your Cassandra/ScyllaDB version.

## 15. Eventual Consistency and Cross-Region Overselling

If one ticket remains and two regions read stale replicas showing `available=1`, both regions can promise the ticket to two customers. When data merges later, a counter that looks “valid” cannot undo promises already returned.

~~~text
Region VN: available = 1 -> reserve 1
Region EU: available = 1 -> reserve 1
Later replication: two Reservations succeeded for 1 slot.
~~~

Mitigations:

- Route holds to a single **authoritative owner**.
- Use coordinated/conditional writes at a consistency scope protecting the invariant.
- Pre-allocate **selling rights (escrow quota)** per region.
- Permit overbooking only if intentionally accepted by the business with explicit resolution policies.

CRDT counters merge increments/decrements cleanly under their own rules, yet do not enforce `available >= 0` globally if replicas deduct independently.

### Escrow Quota

Example with 100 tickets:

~~~text
VN: granted 60 hold rights
EU: granted 30 hold rights
Global unallocated: 10

Total VN + EU + unallocated = 100.
~~~

Each region sells only within its allocated share. Moving 10 rights from EU to VN requires a transfer ID/version and a protocol preventing duplicate grants on retry. Downside: VN may sell out temporarily while EU still has quota. Escrow reduces coordination **per sale** in exchange for coordination **per reallocation**.

## 16. Hot Pools During Peak Sales

A popular pool can receive tens of thousands of requests per second. A single atomic document prevents overselling, yet heavy writer contention drives up conflicts, queues, and p99 latency.

| Mitigation | Goal | Price paid |
|---|---|---|
| Admission control / waiting room | Limit concurrent contention on the pool | Wait time, fairness complexity |
| Per-user/cart limits | Stop one user from holding endlessly | Per-user quotas also need invariants |
| Backoff + jitter | Prevent retry storms | Higher retry latency |
| Escrow allocation | Distribute selling rights | Harder cross-region quota balancing |
| Cache displayed counts | Reduce read load | UI may display slightly stale counts |
| Reasonable hold timeouts | Avoid wasted idle holds | May leave tight payment windows |
| Split pools by warehouse/tier | Partition contention if truly independent | Wrong if it breaks business rules |

Never replicate `available=100` onto 10 shards and let each shard allocate 100 rights. Scaling safely means partitioning **allocation authority**, not merely replicating readable counts.

## 17. Physical Inventory Differs from Ticket Capacity

A finite ticket pool using `C=A+H+K` is straightforward. Physical goods require distinct concepts:

- `OnHand`: physical units in the warehouse.
- `Reserved`: units temporarily held.
- `Allocated`: units committed to an `Order` awaiting shipment.
- `Damaged/OtherHolds`: unsellable units.
- `InTransit`: units moving between warehouses.
- `Backorder`: demand without current stock, if permitted by policy.

Illustrative formula:

\[
\text{SellableAvailable}
= \text{OnHand}
- \text{Reserved}
- \text{Allocated}
- \text{OtherHolds}
\]

At shipment, both `OnHand` and `Allocated` decrease together. If `OnHand` was already decremented at hold time and decremented again at shipment, inventory would be deducted twice.

With multiple warehouses, 10 units of `SKU-A` in Hanoi and 0 in Ho Chi Minh City does not mean an order needing immediate dispatch from Ho Chi Minh City is in stock. Pools should align with `(SKU, warehouse)` or `(SKU, lot)` boundaries when required by the business.

Inter-warehouse transfers must avoid counting the same parcel as sellable in two warehouses simultaneously; track in-transit state and ledger entries.

## 18. Per-User Quotas, Coupons, and Numbered Seats

Quantity invariants also appear at other boundaries:

| Domain | Invariant | Protected unit |
|---|---|---|
| General-admission tickets | Held/confirmed tickets ≤ capacity | Event + ticket tier |
| Numbered seats | One seat never has two valid holders | Event + seat ID |
| Max 4 tickets per user | User's total purchased rights ≤ 4 | Event + user |
| Coupon max 100 uses | Valid redemptions ≤ 100 | Coupon campaign |
| Per-night hotel room | No double booking per room/night | Room + stay date |
| Rate limit | Requests in window ≤ quota | User + window |
| Compute resources | Total allocations ≤ capacity | Resource pool |

For seat A12, checking only a total pool counter could still assign A12 to two people while leaving A13 empty. You need per-seat conditional state:

~~~text
Seat A12:
  AVAILABLE -> HELD(reservationId)
  HELD(reservationId) -> CONFIRMED
  HELD(reservationId) -> AVAILABLE on expiration
~~~

If a customer needs two **adjacent seats**, reserving both seat records is a group invariant; a transaction or compensation mechanism must handle one seat succeeding while the other fails.

An `Order` combining a coupon and an inventory pool also holds a cross-quota invariant. Coordination is required rather than checking each counter in isolation.

## 19. Reconciliation and Drift Handling

`C=A+H+K` can balance inside the pool while `Reservation` and `Order` still disagree—for example, an overdue `HELD` reservation not yet released by a worker, or two orders pointing to the same seat.

A reconciliation job:

1. Declare the source of truth: pool/ledger/reservation per contract.
2. Read data at an appropriate consistency level.
3. Sum held/confirmed quantities by valid statuses.
4. Compare against counters and ledger transitions.
5. Log mismatches with pool/reservation/order/version details, not just aggregate totals.
6. Repair via idempotent/versioned commands; never blindly increment/decrement while active writers run.
7. Re-verify and alert on recurring discrepancies.

Distinguish **valid projection lag** from **persistent divergence**. An eventually consistent view catching up does not prove the authoritative source is wrong.

| Incident | Detection | Recovery |
|---|---|---|
| Quota decremented without Reservation | Pool–Reservation mismatch | Inspect transaction/ledger, then release or recreate |
| Reservation EXPIRED, counter unreleased | State/counter mismatch | Retry conditional release |
| Payment authorized, Order unconfirmed | Stuck PaymentAttempt | Reconcile with provider; confirm or void/refund |
| Duplicate outbox event emitted | Consumer sees old ID | Deduplicate by event ID |
| Cache shows stock while pool is empty | Hold fails despite UI count | Refresh/invalidate; pool is authoritative |
| Cross-region quotas disagree | Escrow ledger mismatch | Pause new allocations, reconcile transfers |

## 20. Observing and Measuring Invariants

Track metrics by state and failure type:

- `hold_success`, `hold_insufficient_capacity`, `hold_error`.
- Transaction conflicts/CAS retries, timeouts, p50/p95/p99 hold latency.
- Time from `HELD` to `CONFIRMED` or `EXPIRED`.
- Count of overdue `HELD` reservations and age of the oldest stuck hold.
- Count of `PENDING_HOLD` or `PAYMENT_RECONCILIATION` orders stuck past thresholds.
- Unreconciled payment authorizations/captures/refunds.
- Outbox lag, duplicate events, consumer errors.
- Pool–ledger–Reservation–Order discrepancies.
- Hot pools, throughput, and batch/queue depth.

Keep metric cardinality bounded; never turn every reservation ID into a time-series label. Use correlation IDs and audit logs to trace specific incidents.

## 21. Contention Experiment: 100 Requests Competing for 10 Slots

Create a pool with capacity 10. Send 100 concurrent requests to hold 1 slot each, each with a distinct idempotency key. Then read **committed state** to verify:

\[
0 \le H+K \le 10,\qquad A+H+K = 10
\]

Under timeouts or admission control, fewer than 10 holds may succeed; never require all 10 to succeed in every run. However, **never allow more than 10**.

| Round | Load | Verification |
|---|---|---|
| T1 | 100 requests, distinct keys, `q=1` | Never exceed capacity |
| T2 | 20 retries with same key | Deduct quota only once |
| T3 | 10 concurrent requests, `q=3` | Counters never negative |
| T4 | Confirm and expire racing on same hold | Only one state transition wins |
| T5 | Crash after commit before response | Retry returns prior result |
| T6 | Crash between non-transactional steps | Recovery/compensation succeeds |
| T7 | Duplicate expiry worker runs | Never refund quota twice |
| T8 | 3-SKU order with 1 SKU out of stock | Never report Order ready |
| T9 | Two regions partitioned | Never double-allocate quota |
| T10 | Cancel ticket after confirmation | Follows resale policy |

Pseudocode:

~~~text
createPool(capacity=10)

responses = concurrently(
    for i in 1..100:
        POST /reservations {
            poolId: "test-pool",
            quantity: 1,
            idempotencyKey: "hold-" + i
        }
)

pool = readAuthoritativePool()
reservations = readAuthoritativeReservations()

assert pool.available >= 0
assert pool.held >= 0
assert pool.confirmed >= 0
assert pool.available + pool.held + pool.confirmed == 10
assert sum(activeUniqueReservationQuantities) <= 10
assert eachBusinessIntentAppliedAtMostOnce
assert noReservationBothConfirmedAndExpired
~~~

**Do not count only HTTP 200s.** A timed-out response may correspond to a committed transaction. Look up by business key before classifying the outcome. When benchmarking, record offered load, achieved throughput, error rates, p99 latency, and conflict rates; a system that rejects everything never oversells, yet is useless as an ordering platform.

## 22. Design and Implementation Exercises

**Context:** A platform sells 50 standard tickets and 10 VIP tickets, with 5-minute holds and a maximum of 4 tickets per tier per user. There are three API instances, an external payment provider, and two geographic regions.

### Part A — Aggregate Design

1. Write formulas and counters for the `STANDARD` and `VIP` pools.
2. Identify where the “max 4 tickets per user” invariant lives; can a user–event quota experience contention across two concurrent orders?
3. Sketch the `Reservation` and `Order` state machines; list terminal states for a hold.
4. If VIP consists of numbered seats A1–A10, what extra invariants apply beyond the 10-seat total?
5. If an `Order` mixes 2 standard tickets and 1 VIP ticket, choose transaction vs. saga and explain the tradeoffs.

### Part B — Conditional Writes

1. Write a conditional update decrementing `available` and incrementing `held` when quota suffices.
2. Design a transaction creating the `Reservation` and updating the pool in one commit.
3. Add a stable idempotency key and define the error when reused with a different payload.
4. Describe confirming exactly once with an unexpired check.
5. Describe an expiry worker releasing once and resolving the confirm–expire race.

### Part C — Payment Workflow

1. Payment is authorized after the `Reservation` expired: what must the system do?
2. Capture succeeded but the response dropped: why is retrying with a new payment ID unsafe?
3. Two of three lines were held when an API instance crashed: how does a worker recover?
4. A consumer receives `OrderConfirmed` twice: how do you prevent creating two shipments?
5. Goods were shipped and the `Order` is later refunded: when does inventory change?

### Part D — Scalability

1. Split 60 selling rights between VN and EU via escrow. Design transferring 10 rights from EU to VN safely under retries.
2. Run 100 requests competing for 10 slots; prove invariants from committed data.
3. Measure p95/p99 latency, conflict rate, expired-hold rate, and stuck orders.
4. Simulate node/worker crashes mid-flow; explain limits of a single-node POC environment.
5. Write a runbook for when pool counters disagree with summed reservations.

## 23. Common Mistakes

| Mistake | Why it is dangerous | Better approach |
|---|---|---|
| `GET` then `SET` from read value | Races and lost updates | Atomic conditional update |
| `DECR` then check negative afterward | Can allocate past quota | Check and decrement in one operation |
| Decrement pool then insert Reservation outside txn | Orphaned quota on crash | Transaction or recoverable state machine |
| Relying on TTL deletion to release slots | Leaves related counters stale | Conditional expiry transition |
| Independent confirm and expire | Sells and refunds the same slot | CAS from `HELD`; only one wins |
| Retrying with a new ID | Double-deducts quota and double-charges | Stable idempotency key |
| Trusting cached stock counts | Stale reads cause overselling | Authoritative pool decides |
| Reporting Order succeeded with 2/3 lines held | Unfulfillable order | Transaction or `PARTIAL_HOLD` saga |
| Merging regional counters freely | Double-allocates global rights | Single owner / coordination / escrow |
| Decrementing `OnHand` twice | Corrupts warehouse counts | Separate `Reserved`/`Allocated`/`OnHand` |
| Calling payment inside txn callback | Side effects can repeat on txn retry | Provider idempotency + orchestrator |
| Skipping audits because counters balance | Reservations/Orders can still mismatch | Ledger and reconciliation |
| Unbounded retries on conflict | Retry storms and rising p99 | Backoff, caps, admission control |

## 24. Self-Check Questions

1. Why are individually correct `GET` and `SET` calls insufficient to prevent overselling?
2. Does single-document atomicity protect inserting a `Reservation` in another document?
3. How should `HELD -> CONFIRMED` and `HELD -> EXPIRED` compete?
4. How does TTL differ from quota release?
5. Why must the same business key never be reused for two different payloads?
6. When a client times out after commit, what must the API do before generating a new ID?
7. Can a three-pool order holding two pools report `HELD`?
8. How does a saga differ from a transaction's immediate all-or-nothing semantics?
9. Why do CRDT counters not automatically protect global capacity limits?
10. How should a hot pool scale without double-allocating selling rights?
11. Why must `OnHand` not be used interchangeably with `available`?
12. Which invariants differ between selling seat A12 and selling an unnumbered ticket?
13. Can a payment provider call participate in a MongoDB transaction?
14. How do a ledger and an outbox differ in purpose and retry handling?
15. Do balanced pool counters prove all `Reservation` and `Order` records are valid?

## 25. Concluding Principles

The starting point of ordering design is **which invariants must always hold**, not “which database has the fastest API.” Identify the authoritative pool/quota, embed quantity guards inside atomic writes, and model `Reservation` with an explicit state machine and stable idempotency keys.

When an invariant spans multiple documents, pools, or services, choose an appropriate transaction or a saga with intermediate states, compensation, and reconciliation. When scaling across regions, distinguish replicating counts from partitioning selling rights; when coordinating payments, prevent duplicate side effects and handle uncertain states explicitly. In production, measure both correctness and p95/p99 latency, contention, stuck holds, and ledger discrepancies.

A trustworthy reservation system must answer three questions: **who holds authority to allocate quantity, which operation protects the invariant, and when one step succeeds while the next fails, how does recovery proceed without ever granting or refunding the same slot twice?**
