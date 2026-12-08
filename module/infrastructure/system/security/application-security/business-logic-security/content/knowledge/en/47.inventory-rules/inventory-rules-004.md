# Inventory hold expiration

Reserving inventory lets a system temporarily set aside a stock quantity for a transaction while a customer completes checkout. Inventory hold expiration is the process of ending that temporary hold right and returning unconsumed inventory according to policy.

In business logic security, this is a state transition with resource effects, not merely deleting a key after a few minutes. If mishandled, users can hold inventory indefinitely, confirm an expired claim, or cause the system to return the same stock quantity to availability multiple times.

## 1. Objectives and assumptions of this lesson

Suppose a store has these rules:

- Sell only stock genuinely eligible for sale; no overselling in this model.
- A checkout may hold inventory for five minutes.
- Allocated quantities and warehouses are determined and verified by the server.
- Only an active, valid hold may be converted into an order allocation.
- Cancelling or expiring before confirmation returns the held portion exactly once.
- Confirmed holds must not be processed by the expiration path.
- Extensions, if permitted, have their own maximum hold duration.

This is an illustrative policy. Products with pre-orders, backorders, or allocations from incoming stock need separate models; do not silently bypass this example's inventory invariants to handle those cases.

Three goals must go together:

1. **Integrity:** No two transactions simultaneously claim the same unit of inventory outside policy.
2. **Availability:** Stock held by abandoned checkouts is released within an appropriate timeframe.
3. **Recovery:** Process crashes, duplicate messages, or delayed tasks do not corrupt quantities.

Short TTLs do not guarantee integrity by themselves. Fast workers also do not replace checking state at the confirmation step.

## 2. Defining quantities before adding or subtracting

In this lesson's model, for each `(tenant, warehouse, SKU)` key:

- `on_hand`: physical quantity eligible for sale, not yet shipped from the warehouse; may include stock already allocated to orders.
- `reserved`: quantity currently held temporarily.
- `allocated`: quantity confirmed for orders but not yet shipped.

Then:

```text
available = on_hand - reserved - allocated

on_hand >= 0
reserved >= 0
allocated >= 0
reserved + allocated <= on_hand
```

Field names in other systems may differ. What matters is understanding which resource they represent and not subtracting the same obligation twice.

| Operation | `on_hand` | `reserved` | `allocated` |
| --- | --- | --- | --- |
| Create hold of q units | Unchanged | `+q` | Unchanged |
| Confirm hold | Unchanged | `-q` | `+q` |
| Cancel or expire hold | Unchanged | `-q` | Unchanged |
| Ship allocated portion | `-q` | Unchanged | `-q` |
| Receive return eligible for restock | `+q` | Unchanged | Per relevant workflow |

Expiration does not increase `on_hand`: the goods never left the warehouse. It only reduces the held portion to increase availability.

Similarly, confirming does not increase available goods. That quantity moves from a temporary hold to an official allocation.

### Dangerous arithmetic mistakes

- Expiring a hold and both decrementing `reserved` and incrementing `on_hand`.
- Worker re-running and decrementing `reserved` a second time.
- Using the expiration path to release a hold that already transitioned to `allocated`.
- Refunding and automatically adding goods to `on_hand` even though the goods have not been received back.
- Setting `available` to a cached value while transactions are still running.

These discrepancies can create "phantom" inventory, even when the UI does not display negative numbers.

If physical cycle counts reveal damage or shortages causing committed obligations to exceed sellable stock, a shortage-handling workflow and substantiated adjustments are needed. Do not simply force counters to 0 and pretend old commitments vanished.

## 3. A hold is a time-bounded, scoped right

A hold must link to:

| Data | Meaning |
| --- | --- |
| `hold_id` | Identifier of the specific hold |
| `tenant_id` | Data and permission scope |
| `subject_id` | Principal permitted to operate |
| `order_id` and `order_version` | Order and content used when holding |
| `state` | Current state |
| `created_at`, `expires_at` | Creation and expiration timestamps of the hold right |
| `max_expires_at` if any | Absolute ceiling for extensions |
| `version` or `generation` | Distinguishes mutations and stale tasks |
| `allocations` | SKU, warehouse, and held quantity |
| `idempotency reference` | Links to the command that created or confirmed |
| `policy_version` | Traces TTL rules and related conditions |

In this lesson's simple model, a hold's allocation quantities are not arbitrarily edited. When order content changes, the system must re-evaluate and use an appropriate transactional replacement or adjustment workflow.

If a hold covers multiple SKUs, decide whether the entire hold expires together or partially. This lesson uses one deadline and one state for the entire hold; its allocations transition together. If independent deadlines are needed, model explicit sub-holds.

### Object-level permissions remain mandatory

Knowing a hold ID does not grant permission to confirm, cancel, or extend. APIs must check that the caller has permission on both the hold and the related order.

Clients must not choose an unauthorized warehouse, change `subject_id`, increase held quantities, or submit a new `expires_at` to make a request valid.

The expiration worker is a system principal with permissions scoped to that task. Do not expose a public API letting a sender arbitrarily specify someone else's hold and release their resources.

## 4. State machine and meaning of deadlines

A minimal lifecycle:

```mermaid
stateDiagram-v2
    [*] --> HELD: Hold succeeded
    HELD --> COMMITTED: Confirmed under allowed conditions
    HELD --> CANCELLED: Cancelled before confirmation
    HELD --> EXPIRED: Time limit reached
    HELD --> HELD: Permitted extension
```

In this model, terminal states do not return to `HELD`. A new hold attempt uses a new identifier or generation and still undergoes inventory checks.

Confirmation eligibility can be defined by a half-open interval:

```text
checked_at < expires_at
```

At exact `expires_at`, the hold right is no longer confirmable. `checked_at` must come from an authoritative source under the system's concurrency mechanism.

### Distinguishing expiration of rights from counter release

These two things are not synonymous:

- **Logical expiration:** The authoritative clock reached the deadline, so the hold may no longer be confirmed.
- **Processed expiration:** A transaction transitioned `HELD` to `EXPIRED` and decremented `reserved`.

If a worker lags, a hold may have lost eligibility while still occupying `reserved` in data. This temporarily lowers availability, yet remains safe as long as the confirmation step always checks the deadline.

Never continue confirming simply because `state` is still `HELD` and the worker has not run yet.

Conversely, never calculate `available` by excluding overdue holds from obligations and then decrement the same counter again when the worker runs. Decision calculations and ledger updates must agree.

### Clocks and lock-wait timestamps

Using client-sent time lets callers turn clocks back to prolong holds. Using unsynchronized application clocks can also yield inconsistent results.

When using the database as the decision source, sample time after winning the right to process the hold. In PostgreSQL, `CURRENT_TIMESTAMP` represents transaction start time; it can be stale after long lock waits. Reading `clock_timestamp()` after locking is how this lesson's examples obtain current time.

Store timestamps under an explicit convention, typically using absolute instants and displaying in appropriate time zones. UTC provides consistent representation, though it does not by itself guarantee every clock is accurate or untampered.

Systems must monitor clock skew and use an architecture-appropriate time source. Do not rely on log arrival order across different machines to arbitrate hold rights.

## 5. Creating holds properly so expiration can recover

Expiration is safe only if the system knows precisely which resources were reserved.

An illustrative inventory table in PostgreSQL:

```sql
CREATE TABLE inventory_position (
    tenant_id    TEXT NOT NULL,
    warehouse_id TEXT NOT NULL,
    sku_id       TEXT NOT NULL,

    on_hand      BIGINT NOT NULL CHECK (on_hand >= 0),
    reserved     BIGINT NOT NULL DEFAULT 0 CHECK (reserved >= 0),
    allocated    BIGINT NOT NULL DEFAULT 0 CHECK (allocated >= 0),

    PRIMARY KEY (tenant_id, warehouse_id, sku_id),

    CHECK (reserved <= on_hand),
    CHECK (allocated <= on_hand - reserved)
);
```

To reserve stock:

```sql
UPDATE inventory_position
SET reserved = reserved + :quantity
WHERE tenant_id = :tenant_id
  AND warehouse_id = :warehouse_id
  AND sku_id = :sku_id
  AND :quantity > 0
  AND :quantity <= on_hand - reserved - allocated
RETURNING on_hand, reserved, allocated;
```

Values are bound; `quantity` must be a positive integer within business bounds. Warehouse and SKU must be looked up and verified from order content and server policy.

Within the same transaction:

1. Check permissions and order state.
2. Claim idempotent operation execution and the order's hold claim.
3. Update inventory for lines to reserve.
4. Create hold, allocations, and deadline.
5. Write result and outbox if needed.
6. Commit before returning success.

If one SKU lacks stock, roll back the whole transaction under an all-or-nothing cart hold policy. Do not leave other SKUs held while the client receives a generic error and has no idea which holds exist.

Aggregate lines sharing the same warehouse and SKU key per policy; use a consistent lock order when updating multiple inventory positions. All related write paths must follow compatible locking conventions.

### Idempotency is not extension

Resending the same hold-creation request must return the existing hold, without holding additional stock and without resetting `expires_at`.

A different idempotency key must also not create an extra rule-violating active hold for the same order. A business hold claim record or order-scoped constraint is needed, separate from the request identifier.

After an old hold expires, a new operation may retry holding per policy, but must recheck inventory. A retry of an old operation must not be turned into a fresh hold right.

## 6. Executing expiration via safely repeatable transactions

The expiration task has two parts:

1. Find holds likely past their deadline.
2. Claim the state transition and release exact allocations inside a transaction.

The discovery query is not final proof. A hold may have just been confirmed, cancelled, or extended before the worker processes it.

### Finding candidates from durable data

An index can be used:

```sql
CREATE INDEX inventory_hold_expiry_idx
ON inventory_hold (expires_at, hold_id)
WHERE state = 'HELD';
```

Example worker processing one hold per transaction:

```sql
BEGIN;

-- Read scan_cutoff from the database clock.
SELECT clock_timestamp() AS scan_cutoff;

-- Bind the read value for candidate discovery.
SELECT tenant_id, hold_id, expires_at, version
FROM inventory_hold
WHERE state = 'HELD'
  AND expires_at <= :scan_cutoff
ORDER BY expires_at, hold_id
LIMIT 1
FOR UPDATE SKIP LOCKED;

-- If a row is returned, continue checking and processing in this transaction.
```

`SKIP LOCKED` lets multiple workers avoid waiting on the same record currently being processed. It does not by itself guarantee exactly-once overall effects. State, counters, and movement ledger still must be updated together.

Finding no rows also does not prove every overdue hold has been processed; some may currently be locked. Monitor backlog and lag separately.

In tenant-partitioned or sharded systems, filters and indexes must match the worker's assigned scope. A worker must not gain access to all tenants merely from a self-declared input parameter.

### Procedure under lock

After winning the right to process and locking required inventory positions under the shared convention:

1. Re-read current state, version, deadline, and allocations.
2. Obtain `checked_at` from the authoritative time source.
3. Proceed only if `state` is still `HELD` and `expires_at <= checked_at`.
4. Transition hold to `EXPIRED` conditioned on state and version.
5. For each allocation, decrement `reserved` by the exact stored quantity.
6. Write movement ledger and outbox if needed.
7. Commit; only then acknowledge task completion to the queue.

An illustrative state-transition `UPDATE`:

```sql
UPDATE inventory_hold
SET state = 'EXPIRED',
    expired_at = :checked_at,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND hold_id = :hold_id
  AND state = 'HELD'
  AND version = :locked_version
  AND expires_at <= :checked_at
RETURNING hold_id;
```

Only when this operation wins the transition should the release effects execute in the same transaction.

For one allocation:

```sql
UPDATE inventory_position
SET reserved = reserved - :quantity
WHERE tenant_id = :tenant_id
  AND warehouse_id = :warehouse_id
  AND sku_id = :sku_id
  AND :quantity > 0
  AND reserved >= :quantity
RETURNING reserved;
```

`quantity` comes from the allocation in the database, not from the expiration request message payload. Tenant and warehouse must also match hold data.

If the inventory row is missing or `reserved` is insufficient, roll back the state transition and resolve the discrepancy. Do not skip the failing line and commit the hold as `EXPIRED` while part of the stock remains held.

### Recording release effect provenance

There can be one inventory movement record per allocation, referencing the hold and effect type `HOLD_RELEASE`, with an appropriate uniqueness constraint.

The release reason may be expiration or cancellation, yet two different reasons must never become two rights to decrement `reserved` for the same allocation. The state mechanism remains the primary guard; the effect ledger aids verification and adds duplicate protection.

Retain allocations for reconciliation rather than deleting them upon expiration. A hold ending must not erase the history of where stock was held.

### When a worker stops midway

- Stops before commit: changes in the transaction roll back.
- Stops after commit but before acknowledging the message: task may be redelivered, yet terminal state prevents duplicate effects.
- Stops after commit before publishing events: outbox enables later delivery.
- Receives duplicate message: checks current state, does not decrement counters again.

Do not assume queues always deliver exactly once. Design so redelivery cannot corrupt inventory.

## 7. Contention between confirmation and expiration

A UI check does not decide who wins. Both flows must jointly protect hold state and related resources.

Pseudocode for confirmation:

```text
begin transaction
    claim idempotent operation right
    check permissions to access result and resources
    lock required data in unified order
    read current hold, order, and allocations

    if this operation is already completed:
        return original result without re-running effects

    if state is not HELD:
        finish with appropriate status

    checked_at = read authoritative clock after required locks

    if checked_at >= expires_at:
        transition HELD -> EXPIRED
        release reserved for allocations
        save business result HOLD_EXPIRED
        commit
        return result that confirmation right no longer exists

    verify order version and remaining mandatory conditions
    move reserved -> allocated
    transition HELD -> COMMITTED
    record order allocation right, idempotent result, and outbox
commit
return success
```

This describes processing boundaries, not a complete implementation function. Locking, unique constraints, and error handling must actually be implemented at the storage layer.

If the branch detecting expiration releases stock and then throws an exception causing the framework to roll back, the cleanup will not be persisted. You can choose either to only reject and let the worker clean up later, or commit the expiration and return a business error; be explicit about that choice.

### Shifting quantities upon confirmation

For each allocation, in the same transaction:

```sql
UPDATE inventory_position
SET reserved = reserved - :quantity,
    allocated = allocated + :quantity
WHERE tenant_id = :tenant_id
  AND warehouse_id = :warehouse_id
  AND sku_id = :sku_id
  AND :quantity > 0
  AND reserved >= :quantity
RETURNING reserved, allocated;
```

Quantities must match the locked hold. If one line fails to update, do not record a partial `COMMITTED`.

Two valid outcomes:

- **Expiration wins:** Worker transitions `HELD` to `EXPIRED` and releases. Late confirmation cannot use the old hold.
- **On-time confirmation wins:** Confirmation flow checks time conditions under protection, then commits transition to `allocated`. Late worker must not release it.

Under this lesson's policy, the deadline is evaluated at the protected checkpoint after required locks. An HTTP response reaching the customer past the deadline does not prove the decision was wrong. If a product requires a different milestone, design explicitly and test against that milestone.

Do not use the timestamp of when a request first arrived as priority if that request had not yet won execution rights and had already expired by check time.

## 8. Extensions and stale expiration tasks

Extensions are often needed for valid checkouts, yet also allow indefinite hoarding if unbounded.

For example, extensions may be allowed while `HELD` and unexpired, with total duration not exceeding ten minutes from creation. Numbers are illustrative; choose based on actual checkout flows.

One calculation:

```text
candidate =
    min(database_now + extension_from_policy, max_expires_at)

extend only if:
    state = HELD
    database_now < expires_at
    candidate > expires_at
    other conditions and limits are met
```

Duration is decided by server policy, not arbitrarily accepted from the client.

Extensions need to:

- Check permissions on the hold and order.
- Win update rights on the same record against the expiration flow.
- Check the deadline using a sufficiently fresh timestamp.
- Increment `version` and save the new deadline.
- Keep allocations unchanged unless a separate adjustment workflow applies.
- Handle duplicate requests without repeatedly adding time.

An extension request failing because the hold already expired must not flip `EXPIRED` back to `HELD`. A new hold may be started, but stock must be rechecked.

### Old messages are not unconditional commands

Suppose a task was scheduled when the hold was version 3 with deadline 10:05. Later, a valid extension updated it to version 4 with deadline 10:07. The old message delivered at 10:05 has no right to release stock immediately.

The handler must re-read the current record. With version-identified tasks, stale tasks can be ignored while ensuring the new deadline has a scheduled task. A database scan is still needed as a recovery path when messages are lost.

Even if payloads carry `expires_at` or `quantity`, they are only hints to assist lookup or expectation checks. Never use them in place of current state and allocations.

### Mitigating hold abuse

You can limit active holds per principal, extension counts, total hold time, and rate of creating new operations. Do not treat retries returning old results as extension requests.

Reserve stock only at steps with genuine demand, rather than on every page view. Check order eligibility before claiming scarce resources.

Shared IPs do not prove multiple accounts belong to the same person. Anti-hoarding controls must balance legitimate users and behavioral evidence rather than blocking whole networks from one signal.

## 9. Late payments and already-allocated orders

A common sequence:

```text
reserve stock
customer starts payment
hold expires and stock is held by another customer
first customer's payment success notice arrives
```

Do not resurrect the old hold just because payment succeeded. The stock may already be allocated or shipped to another order.

Handling must be chosen in checkout design, for example:

1. Hold the right until an appropriate payment milestone under a controlled policy.
2. Attempt to re-reserve stock via a new operation with full checks.
3. Move the transaction to a resolution-needed state and compensate or refund appropriately per payment status.

If attempting to re-reserve, ensure the order does not already have another successful allocation. A callback delivered multiple times must not create multiple new holds and confirm all of them.

Payment notifications must be source-verified, bound to the right transaction, and processed idempotently. A `paid=true` flag from the browser grants no right to bypass deadlines.

### Do not hold transactions open while waiting for payment

Calling external services while holding inventory locks long can block other checkouts and complicate time checks.

Use durable state and a recoverable coordination workflow. Database transactions cannot automatically roll back funds already processed in an external system.

### Post-`COMMITTED` is a different workflow

Once a hold transitions to an order allocation, payment timeouts or order cancellations must go through the appropriate de-allocation workflow.

- If unshipped, `allocated` may be released under valid cancellation conditions; `on_hand` still does not increase.
- If shipped, do not add back sellable stock merely because a refund occurred. Returns handling and restock conditions are required.
- If a cancellation or return already executed, duplicate notices create no additional effects.

Do not reuse the `HELD` expiration worker for every timeout in the order lifecycle. Each stage has its own states, permissions, and invariants.

## 10. Timers, queues, caches, and multiple instances

### In-memory timers are not authoritative data

A timer can vanish when a process stops, fire late under load, or re-run after recovery. Therefore, deadlines must be stored durably.

You can combine:

- Delayed messages to process near the deadline.
- Periodic scans for overdue `HELD` holds.
- Expiration checks and handling in the confirmation flow when needed.

All three paths must use the same state transition mechanism and replay-safe effects. No path may directly decrement held stock simply because a "timeout signal was received".

### Cache TTL is not an inventory state transition

A Redis key expiring its TTL only indicates the key is no longer there. It does not ensure `reserved` decremented exactly once or the hold was recorded as `EXPIRED`.

If hold data existed only in a deleted key, the system can lose the allocations needed to release and reconcile. If another data store serves as the decision source, atomicity, durability, recovery, and history retention must be designed accordingly.

Available-stock caches can serve display. Reserve or confirm decisions must still go through the inventory-protecting source.

### Multiple instances must share the coordination mechanism

Locks in one process do not stop another instance from handling the same hold. Flows must rely on state and concurrency mechanisms effective across all writers.

A distributed protocol must also account for an old worker continuing after losing its processing right. If using worker leases, mechanisms such as fencing or version checks at the write target are needed to reject stale writers.

A worker lease and an inventory hold lease are two distinct rights. A worker lease expiring does not release goods; a hold expiring also does not let an old worker bypass write checks.

### When the inventory source is unavailable

Under a no-oversell policy, do not allow confirmations based on a stale cache. You can request retries or enter a pending state per policy.

Reading a lagging replica may suit approximate lookups, but cannot protect against granting the same unit of stock to multiple orders.

## 11. Testing expiration and logic-abuse scenarios

Tests must inspect state, quantities, and effect history, not merely a "timed out" message.

| Scenario | Expected outcome |
| --- | --- |
| Confirm before deadline under protection | Moves `reserved` to `allocated` exactly once |
| Confirm at exact `expires_at` | No longer eligible for confirmation |
| Worker has not run yet, deadline passed | API still refuses to use expired hold |
| Worker runs twice for same hold | Releases only once |
| Two workers concurrently process same hold | No double decrement of `reserved` |
| Confirmation and expiration race | Only one final state has effects, per chosen checkpoint |
| Cancellation and expiration race | Held portion returned only once |
| Extension wins before deadline | New deadline applies; old task does not release early |
| Extension arrives after expiration | Does not resurrect old claim |
| Retry hold creation with same key | Does not hold more or extend deadline |
| New key for order with active hold | Does not create parallel rule-violating hold |
| Client alters clock or `expires_at` | Does not change server decision |
| Another user calls extend or cancel using hold ID | Rejected per object-level permissions |
| Multi-SKU hold, one update step fails | Does not commit partial state or partial release |
| Transaction waits on lock past deadline | Does not use stale transaction-start time to allow |
| Process crashes before expiration commit | Data rolls back; later task can reprocess |
| Process crashes after commit before ack | Rerun does not mutate counters again |
| Stock held by another customer, old payment arrives late | Does not confirm using old hold |
| Hold already `COMMITTED` receives expiration message | Does not decrement `reserved` or `allocated` from that message |
| New hold replaces old hold, old message replayed | Does not touch the new hold by mistake |
| Negative, oversized, or overflowing quantity | Rejected; does not create phantom availability |
| Allocation or counter mismatch | Does not ignore error and mark processing successful |

To reproduce contention, use synchronization points or lock control across processing sessions. Test both winning orders; sending sequential requests does not prove that.

Include a test with one unit of stock and multiple independent checkouts that neither cancel nor expire within the test window. No more than one unit may be held or allocated successfully.

After each test, verify:

```text
reserved >= 0
allocated >= 0
reserved + allocated <= on_hand

terminal hold state has only its corresponding effect
expired hold never transitions to COMMITTED
each allocation is released at most once
duplicate requests create no extra holds or allocations
```

Time-related tests need controlled evaluation instants, especially at the deadline boundary. Integration tests with real transactions and locks remain essential for concurrency cases.

## 12. Reconciliation and operations

### Comparing counters against the business ledger

In this lesson's model:

```text
reserved_expected =
    sum of allocation quantities belonging to holds in HELD state
```

Holds past their deadline not yet transitioned still belong in this calculation. You can separately measure overdue quantities awaiting cleanup; do not exclude them from the `reserved` ledger while still expecting the worker to subtract them later.

`allocated` must reconcile with active allocations after shipments, cancellations, and adjustments. Do not merely sum all holds ever `COMMITTED`, because portions may have validly shipped or been cancelled.

`on_hand` must match the ledger of sellable receipts, shipments, returns, and adjustments.

Read data in a consistent snapshot or at a fixed processing boundary. Comparing quantities at two different instants while transactions run can produce false discrepancies.

### Useful metrics

| Group | Examples |
| --- | --- |
| Availability | Holds rejected due to out-of-stock, total held quantity |
| Expiration | Overdue `HELD` count, affected stock quantity, processing lag |
| State | Blocked post-deadline confirmations, conflicting state transitions |
| Contention | Lock wait times, deadlocks, serialization errors and retries |
| Recovery | Failed tasks, outbox backlog, expiration scan lag |
| Integrity | Counter drift against allocations and movement ledger |
| Experience | Checkout completion rate, late payment arrivals |

A rise in expired holds may reflect slow checkout, payment errors, or hoarding abuse. Inspect context rather than assuming every affected user is malicious.

Do not use hold IDs, order IDs, or subject IDs as high-cardinality metric labels. Store details in access-controlled lookup sources.

### Handling backlogs without arbitrary quantity edits

When workers lag:

1. Inspect processes, queues, candidate queries, and long-held locks.
2. Verify confirmation APIs still enforce deadlines accurately.
3. Restore or scale processing capacity within database limits.
4. Retry tasks via the same state-transition mechanism.
5. Reconcile quantities after recovery.

Do not set `reserved` to 0 to "reopen sales". Some stock may still be validly held or in the middle of confirmation.

Do not blindly extend all holds to reduce payment errors without assessing resource impact. Changing TTL is a policy change requiring authorization, history, and handling for existing holds.

If data must be repaired due to real discrepancies, operations must rely on authoritative ledgers, concurrency controls, and recorded adjustments. A stale snapshot is insufficient to edit counters while the system is still transacting.

## 13. End-to-end scenario with one last item

One product remains in the warehouse:

```text
on_hand = 1
reserved = 0
allocated = 0
```

1. Customer A holds one item until 10:05. `reserved` becomes 1, `available` becomes 0.
2. At 10:05, A's confirmation right ends. The worker has not run yet, so `reserved` remains 1.
3. Customer B tries to hold stock and is temporarily rejected. The system has no right to re-allocate the same item before the hold ledger is resolved.
4. The worker locks A's hold, transitions `HELD` to `EXPIRED`, and decrements `reserved` to 0 in one transaction.
5. B holds successfully; `reserved` returns to 1.
6. A's payment notice arrives late. It cannot confirm the `EXPIRED` hold or claim B's stock.
7. B confirms on time: `reserved` drops to 0, `allocated` becomes 1; `on_hand` remains 1.
8. When shipping to B, both `on_hand` and `allocated` drop to 0.
9. A's stale expiration task arriving again mutates no quantities.

During worker lag, the system may temporarily miss a sale opportunity. This is an availability issue improvable through operations and scheduling design; the solution is never to re-allocate stock before securing the release.

Safe inventory hold expiration requires an authoritative deadline, a protected state transition, and a once-only resource-return effect. When these three parts tie into object permissions, transactions, and idempotency, request reordering or task retries cannot conjure extra inventory.
