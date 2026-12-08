# Available quantity

## 1. Available quantity is the amount still permitted for additional allocation

In the Inventory Rules chapter, **available quantity** is the amount the system can still reserve or commit for a new request, within a specific inventory scope and under a defined policy. This figure does not necessarily equal the physical goods sitting in the warehouse.

A warehouse holding ten units may still have only two available units if the rest are held for another checkout, allocated to confirmed orders, or set aside as safety stock. Conversely, the quantity displayed on a product page does not grant a right to claim goods if authoritative inventory has changed.

This is a business logic security problem because callers can alter quantities, send parallel requests, hoard stock in bulk, or replay cancel/ship commands. If the system checks improperly or adds/subtracts multiple times, a syntactically valid request can still cause overselling, create phantom stock, or release goods belonging to another order.

This lesson focuses on availability invariants, reservation state machines, object-level permissions, transactions, idempotency, and logic abuse testing. The models, thresholds, and state names here are illustrative choices, not mandatory definitions for every warehouse software system.

### 1.1. Do not use one word "stock" for multiple quantities

| Quantity | Meaning in the lesson's model |
| --- | --- |
| Total physical stock | Actual goods at the location, possibly including damaged or pending-inspection items |
| Sellable stock at warehouse | Physical goods eligible for sale, including reserved or allocated portions not yet shipped |
| Held quantity | Goods temporarily claimed by a reservation for checkout or an equivalent flow |
| Committed quantity | Goods allocated to confirmed orders not yet recorded as shipped |
| Safety stock | Buffer that policy withholds from normal new requests |
| Current available quantity | Portion still allocatable from existing supply under policy |
| Incoming expected stock | Future supply, not yet on-hand stock immediately sellable |

If a system defines "on hand" as total physical stock including items pending inspection, the formula must also subtract ineligible items. In this lesson, the variable H below already includes only sellable-eligible goods, so defective goods are not subtracted a second time.

## 2. Fixing the formula and assumptions

### 2.1. Single inventory bucket model

For one bucket, define:

```text
H = sellable_on_hand: current stock eligible for sale, not yet shipped from warehouse
R = held_qty: quantity held by active reservations still claiming stock
C = allocated_qty: quantity committed/allocated but not yet shipped
S = safety_qty: buffer not allocatable under normal policy

A_raw = H - R - C - S
```

In this model, R and C are two non-overlapping portions. When confirming a reservation, move the quantity from R to C; do not keep R unchanged and also add C for the same goods.

A new request with quantity q may only be fulfilled when:

```text
q > 0
AND the bucket is enabled for allocation
AND A_raw >= q
```

The system must check the condition and record claiming q atomically. An accurate calculation of A performed on stale data can still lead to overselling.

### 2.2. Numerical example showing step-by-step effects

Suppose initially H = 12, R = 3, C = 2, S = 1:

| Sequential operation | H | R | C | S | A_raw |
| --- | ---: | ---: | ---: | ---: | ---: |
| Initial state | 12 | 3 | 2 | 1 | 6 |
| New checkout holds 4 more | 12 | 7 | 2 | 1 | 2 |
| Confirm that reservation of 4 | 12 | 3 | 6 | 1 | 2 |
| Ship those 4 committed units | 8 | 3 | 2 | 1 | 2 |
| Release old reservation of 3 | 8 | 0 | 2 | 1 | 5 |

Confirming a reservation does not create additional available stock because it only shifts R to C. Shipping committed goods also does not reduce A again: both H and C decrease together. If shipping reduces H while forgetting to reduce C, the system will understate availability relative to actual history.

### 2.3. Negative values must be explained, not hidden

Under normal operation of a no-oversell model, R + C + S does not exceed H. However, cycle counts, damage, or policy changes can cause A_raw to turn negative after obligations already exist.

You may display `max(0, A_raw)` to buyers so negative numbers are not shown, but the raw value must be retained and tracked. Do not alter data by setting H equal to R + C + S just to make the formula return to 0.

Distinguish:

```text
Shortage against buffer/policy: max(0, R + C + S - H)
Shortage against stock obligations: max(0, R + C - H)
```

If only safety stock is short, existing orders may not necessarily lack physical goods. If R + C exceeds H, held/committed obligations exceeding real supply must be resolved. In both cases, no new allocations are permitted under the lesson's normal conditions.

### 2.4. Distinguishing current availability from future available-to-promise

Expected incoming supply may be used to promise delivery on a future date under a separate available-to-promise model. That model needs expected receipt timing, supply certainty, promised demand, and risk policy.

Do not add every open purchase order into H and let customers order as if the goods are already on hand. Backorder or pre-order must be an explicit policy with corresponding permissions and workflows; not a client-toggled `ignoreStock=true` flag.

## 3. Inventory scope and units must match

### 3.1. Bucket identifier key

Availability is only meaningful alongside its scope. A key may include:

```text
InventoryKey = (
    tenantId,
    stockOwnerId,
    skuId,
    fulfillmentNodeId,
    lotOrConditionBucket,
    baseUnit
)
```

Depending on the product, some dimensions may be combined or split. What matters is consistency on which dimensions form an independent supply source. Two different colors or sizes must not share stock merely because they share a parent product code.

Stock at warehouse A does not mean an order restricted to pickup at warehouse B has stock. Consignment goods of owner X are not automatically usable by seller Y. Any summation across buckets must rely on explicit fulfillment policies and source usage rights.

### 3.2. Server-side unit conversion

If a customer buys two cases of six units each, base demand is twelve. The conversion ratio must come from an authoritative, properly versioned catalog, not from an arbitrary `unitsPerBox` passed by the client.

For countable items, quantities must be positive integers within business limits. Do not coerce `1.9` to one, do not accept negative numbers as a way to "return goods", and do not cast an oversized number into a narrower type causing overflow.

For weight/volume goods, use specified precision and step increments. Do not rely on binary floating-point inaccuracies to decide whether stock suffices near a boundary. Rounding must follow merchandise policy, not an arbitrary method favoring the request.

Check conversion multiplication and multi-line summation using overflow-detecting arithmetic or sufficiently wide numeric types. Per-request limits alone are insufficient if the sum across lines or a bundle can overflow the value domain.

## 4. Threat model and invariants

### 4.1. Common abuse patterns

| Abuse pattern | Consequence without controls |
| --- | --- |
| Sending negative, 0, oversized, or mismatched-unit quantities | Inflates phantom stock, overflows numbers, or bypasses checks |
| Sending unauthorized `availableQuantity` or `warehouseId` | Client decides the supply source |
| Opening multiple tabs to race for the last item | Multiple orders claim the same unit |
| Repeating a SKU across multiple lines to bypass per-line limits | Total demand exceeds checked limit |
| Replaying cancel/release | The same reservation is released multiple times |
| Repeatedly calling ship or spoofing warehouse events | Deducts stock or changes state without basis |
| Changing SKU, warehouse, or quantity after holding | Old reservation is used for new demand |
| Using multiple keys to hoard stock in bulk | Monopolizes supply, causing denial of service to others |
| Unauthorized safety stock or cycle count adjustments | Unlocks extra availability outside approved policy |
| Relying on stale cache/replica to confirm | Accepts orders based on stock already claimed by others |

### 4.2. Proposed invariants

| ID | Invariant |
| --- | --- |
| Q1 | Every stock-claiming request has positive quantity, valid unit, and right bucket |
| Q2 | Actor permissions are checked on tenant, checkout/order, and relevant stock sources |
| Q3 | A new request is granted only if A_raw suffices at the atomic decision point |
| Q4 | The same quantity is not simultaneously counted in both R and C |
| Q5 | R and C match unresolved quantities in corresponding reservations/allocations |
| Q6 | Each state transition applies its quantity effect exactly once |
| Q7 | Changing demand or shipping plans adjusts holds consistently |
| Q8 | Stock is not released while payment/shipping obligations remain unresolved safely |
| Q9 | Bucket, reservation, history, and local events commit/roll back together in transaction scope |
| Q10 | Physical stock adjustments cannot hide shortages or create unbacked supply |

Principles for server-side validation of critical values, workflow protection, and race-condition defense are covered in the [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html). Q1–Q10 concretize these for this lesson's inventory model.

## 5. State machine and add/subtract rules

### 5.1. Minimal reservation lifecycle

```mermaid
stateDiagram-v2
    [*] --> HELD: Hold when availability suffices
    HELD --> COMMITTED: Confirm order obligation
    HELD --> RELEASED: Safely cancel hold
    HELD --> EXPIRED: Expired and eligible for release
    COMMITTED --> SHIPPED: Ship full committed quantity
    COMMITTED --> CANCELLED: Confirmed unshipped and allowed to cancel
```

The diagram depicts a quantity handled in full for clarity. If partial fulfillment is allowed, held, committed, shipped, and released quantities must be tracked per line or via sub-allocations. A single status label cannot express all partial-fulfillment combinations.

### 5.2. Quantity effects of each operation

| Operation with quantity q | H change | R change | C change | A_raw change |
| --- | ---: | ---: | ---: | ---: |
| Receive goods approved for sale | `+q` | 0 | 0 | `+q` |
| New reservation | 0 | `+q` | 0 | `-q` |
| Confirm held quantity | 0 | `-q` | `+q` | 0 |
| Valid release or hold expiration | 0 | `-q` | 0 | `+q` |
| Ship committed goods | `-q` | 0 | `-q` | 0 |
| Cancel unshipped, releasable allocation | 0 | 0 | `-q` | `+q` |
| Move sellable stock to inspection/damaged | `-q` | 0 | 0 | `-q` |
| Increase safety stock by q | 0 | 0 | 0 | `-q` |

Each row assumes q belongs to the exact processed quantity and does not exceed the source's remaining amount. Do not decrease R by a client-sent quantity if the reservation holds less.

Shipping committed goods must not decrease an independent "available" column again if A is derived from H, R, C, S. If A is stored as a projection, it must be updated under the same definition and be reconcilable.

### 5.3. Expiration is a conditional command

`expiresAt` passing does not automatically change counters. An expiration job or synchronous cleanup path must verify source state, time, and related obligations, then decrement R in the same transaction as the state transition.

The job and a confirmation request can race. The winner is decided by the state machine; the loser must not apply quantity effects a second time. If payment or warehouse handling is in an uncertain state, a dedicated state/protocol must hold the obligation rather than assuming HELD is safe to release.

## 6. API contracts and object-level permissions

A reservation API can accept an intent:

```http
POST /checkouts/co_42/inventory-reservations
Authorization: Bearer <access-token>
Idempotency-Key: 95e543d8-71a1-4f33-82a0-0c6bcfe929f0
Content-Type: application/json

{
  "expectedCheckoutRevision": 20
}
```

SKUs, quantities, and delivery options are already managed in checkout. The backend reloads that snapshot, normalizes demand, and selects supply sources per policy. The client does not send an `availableQuantity` number as the basis for allocation.

If an API allows submitting line items directly, it must still check that SKUs belong to the right catalog/tenant, quantities are valid, warehouse usage is permitted, and items are compatible with the order. A customer-selected `fulfillmentNodeId` is only a preference, not proof that the node serves the order or holds stock.

Staff permitted to view stock do not necessarily have permission to adjust H, change S, transfer owners, or cancel allocations. Adjustment commands require permissions, reason codes, source references, and approval when policy demands.

Do not bind generic requests directly into bucket entities. Fields such as `heldQty`, `allocatedQty`, `state`, `ignoreStock`, `forceRelease`, or `approvedAdjustment` are decided by the server through specialized commands.

When releasing, committing, or shipping, query the reservation/allocation by tenant and verify its relationship to the checkout/order. An unguessable `reservationId` does not replace object-level permissions.

## 7. Checking and reserving must be atomic

### 7.1. Check-then-act pattern with race condition

```java
// Vulnerable example; do not use as an implementation pattern.
Inventory stock = repository.findBySku(skuId);
if (stock.availableQuantity() >= requestedQuantity) {
    repository.increaseHeld(skuId, requestedQuantity);
}
```

If one item remains, two transactions can both read A = 1 and both reserve one item. Each request having its own transaction is not enough to protect the shared condition.

In-memory locks on one instance do not protect requests hitting another instance or warehouse sync jobs. Updates from admin systems, imports, and warehouse syncs must also follow the data protection protocol.

### 7.2. Conditional update on an authoritative bucket

A simplified schema for a bucket:

```sql
CREATE TABLE inventory_balance (
    tenant_id UUID NOT NULL,
    bucket_id UUID NOT NULL,
    sku_id UUID NOT NULL,
    node_id UUID NOT NULL,
    sellable_on_hand BIGINT NOT NULL,
    held_qty BIGINT NOT NULL DEFAULT 0,
    allocated_qty BIGINT NOT NULL DEFAULT 0,
    safety_qty BIGINT NOT NULL DEFAULT 0,
    allocation_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    revision BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, bucket_id),
    CHECK (sellable_on_hand BETWEEN 0 AND 1000000000000),
    CHECK (held_qty BETWEEN 0 AND 1000000000000),
    CHECK (allocated_qty BETWEEN 0 AND 1000000000000),
    CHECK (safety_qty BETWEEN 0 AND 1000000000000)
);
```

This is only a schema excerpt for the example. Bucket owner, condition/lot, and unit must be managed with appropriate metadata and constraints. The one-trillion base-unit cap is an illustrative bound so `BIGINT` addition/subtraction here does not overflow; products must pick bounds suited to their actual units.

Reserve q items using:

```sql
UPDATE inventory_balance
SET held_qty = held_qty + :quantity,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND bucket_id = :bucket_id
  AND allocation_enabled = TRUE
  AND :quantity > 0
  AND :quantity <= 1000000000000
  AND sellable_on_hand - held_qty - allocated_qty - safety_qty >= :quantity
RETURNING held_qty, revision;
```

Only treat the reservation as successful if exactly one row is returned. Zero rows may mean missing bucket, allocation disabled, or insufficient quantity; the service maps errors according to disclosable information.

In PostgreSQL `READ COMMITTED`, an `UPDATE` contending on the same row can wait for the prior transaction and re-evaluate the `WHERE` condition against the updated row version. This is the basis for conditional updates on a bucket; see [PostgreSQL 18 — Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

Incrementing R, writing the reservation, linking checkout, writing history, and writing the outbox must share the same transaction. If writing the reservation fails, roll back the R increment. Do not return success before commit completes.

### 7.3. Explicit locking and protection scope

`SELECT ... FOR UPDATE` can be used on buckets needed for fulfillment before checking and updating. Row locks only protect those rows and corresponding conflict types; they do not automatically protect all buckets of the same SKU or a row that does not yet exist. See [PostgreSQL 18 — Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

For non-existent buckets, do not auto-initialize H from an ordering request. Creating stock sources is a warehouse receiving/initialization operation with separate permissions. If valid concurrent initialization flows exist, use unique keys and proper conflict handling; `ON CONFLICT` is described in [PostgreSQL 18 — INSERT](https://www.postgresql.org/docs/18/sql-insert.html).

## 8. Reservations, quantity history, and idempotency

### 8.1. Every claimed quantity must have an owner

A reservation should link:

```text
reservationId + tenantId
checkoutId/orderId + applicationSequence
checkoutRevision + fulfillmentPlanVersion
state + revision + expiresAt
lines:
  bucketId + skuId + baseUnit
  held/committed/shipped/released quantities per chosen model
sourceCommandReference
```

A simple model can use quantity-immutable sub-allocations and whole-unit state transitions. Partial-fulfillment models must track remaining quantities clearly. Do not combine a "cancelled" status with counters that still hold stock without a business justification.

Quantity history needs business references, such as receipt line, reservation transition, shipment line, or approved adjustment. Business-event uniqueness constraints help prevent a ship/receipt line from being reapplied via two messages with different delivery IDs.

### 8.2. Distinguishing retries from new demand

An idempotency key can be scoped by `(tenant, actor, operation, key)`. The fingerprint contains the checkout, revision, and normalized intent parameters, excluding the current wall clock.

| Situation | Handling |
| --- | --- |
| Same key, same fingerprint, already succeeded | Check permissions then return saved result, do not increase R |
| Same key, different content | Reject key conflict |
| Previous request still in flight | Wait with a bound or return a retry response per contract |
| Different key for the same business hold attempt | Checkout/application constraints prevent unauthorized additional holds |
| Truly new intent | Still check A and hold limits |
| Key storage expired | Reservations and business history still protect executed effects |

Persist the success result in the same transaction as the reservation. Replays do not automatically extend `expiresAt` and do not make an expired reservation valid again.

Idempotency also does not stop one user from creating many valid checkouts to exhaust stock. Additional policies are needed for max quantity per hold, total active held quantity per customer, expiration, and renewal conditions. Those quotas must be enforced in a shared scope when hard guarantees are required.

## 9. Java pseudocode for a multi-line reservation command

The example below assumes relevant buckets reside in a single database. This is design-oriented pseudocode, not a standalone compilable Java class. Helpers for planner, locking, transactions, and idempotency must be implemented per their contracts.

```java
ReservationResult reserveInventory(Actor actor,
                                    AuthorizedTenant tenant,
                                    UUID checkoutId,
                                    ReserveCommand command,
                                    String idempotencyKey) {
    requireAuthenticated(actor);
    requireTenantMembership(actor, tenant);
    validateRequestShape(command, idempotencyKey);

    Fingerprint fingerprint = fingerprintOf(
        tenant.id(), checkoutId, command);

    // Return result to caller only after successful commit.
    return tx.required(() -> {
        CommandSlot slot = commands.claimOrLoadForUpdate(
            tenant.id(), actor.id(), "RESERVE_INVENTORY",
            idempotencyKey, fingerprint);

        Checkout checkout = checkouts.lockByTenantAndId(
            tenant.id(), checkoutId).orElseThrow(NotFound::new);
        authorization.requireManageCheckout(actor, checkout);

        if (slot.hasCompletedResult()) {
            return slot.savedReservationResult();
        }

        checkout.requireRevision(command.expectedCheckoutRevision());
        checkout.requireCanReserveInventory();
        checkout.requireNoConflictingLiveReservation();

        RoutingPolicy policy = routingPolicies.lockEffectiveFor(checkout);
        Demand demand = quantities.normalizeExpandAndAggregate(
            checkout, policy); // convert units, bundles, duplicate SKU lines
        AllocationPlan plan = planner.proposeAuthorizedPlan(
            tenant, checkout, demand, policy);

        // Lock in a stable order shared across all write paths.
        List<InventoryBalance> balances = inventory.lockAllInKeyOrder(
            tenant.id(), plan.distinctBucketKeys());

        plan.requireCompleteAndStillValid(checkout, policy, balances);
        HoldLimits limits = holdLimits.lockIfRequired(actor, checkout, demand);
        Instant decisionTime = databaseClock.currentInstant();
        policy.requireReservationAllowedAt(decisionTime);
        limits.requireCanHold(demand);

        for (BucketDemand line : plan.aggregatedBucketDemands()) {
            inventory.reserveConditionallyOrThrow(
                tenant.id(), line.bucketId(), line.baseQuantity());
        }

        InventoryReservation reservation = reservations.insertHeld(
            checkout, plan, policy, decisionTime);
        limits.recordHeld(reservation);
        checkouts.attachReservationConditionally(
            checkout, command.expectedCheckoutRevision(), reservation);

        quantityHistory.appendHeld(reservation, actor.id(), decisionTime);
        outbox.appendInventoryReserved(reservation);
        ReservationResult result = ReservationResult.from(reservation);
        commands.complete(slot, result);
        return result;
    });
}
```

Mandatory points when translating pseudocode into an implementation:

- A proposed plan is not yet a guarantee of stock. After acquiring locks, re-verify the exact buckets, usage rights, policy, and fulfillable quantities.
- Each bucket appears once in aggregated demand. If the plan changes and needs extra locks outside the acquired set, roll back and replan under protocol rather than taking additional locks in arbitrary order.
- Every flow acquiring both bucket locks and hold limits must use the same order. The order illustrated here does not protect anything if release/confirm takes locks in reverse order.
- Each reserve update requires exactly one row to succeed. If the third line is short after the first two updated, roll back the entire transaction when policy requires all-or-nothing order fulfillment.
- `attachReservationConditionally` verifies the revision and links the reservation to the right demand/plan version. `expected...` values do not replace the server snapshot.
- All data-writing helpers share the same transaction. Do not call WMS, payment gateways, or brokers while holding locks and expect local rollback to undo external side effects.

If a deadlock or serialization failure occurs, retry the entire transaction with a proper bound while preserving idempotency for the same intent. Do not retry only the final `UPDATE` inside an already-failed transaction.

## 10. Confirmation, expiration, and asynchronous side effects

### 10.1. Reservations protect only the demand they held

At order confirmation, verify that the reservation belongs to the right tenant, customer/checkout, SKU, quantity, unit, supply source, and permitted plan version. A reservation holding SKU-A must not be used to confirm SKU-B just because both products have the same price.

If the customer increases quantity from two to three, reserve one more in a transaction or replace the reservation per the chosen workflow. Do not edit the order line quantity while keeping the old reservation untouched. If decreasing quantity, the excess is released once with history recorded.

Changing address or delivery method can invalidate the warehouse plan. Confirm the old warehouse can still serve it or execute a hold transfer to the new warehouse. Do not release the old warehouse first and claim the new warehouse is held when the second step might fail.

### 10.2. Adding states for uncertain payment outcomes

The minimal lifecycle must be extended if external system operations exist:

| Extended state | Which group holds the quantity? | Meaning |
| --- | --- | --- |
| `PAYMENT_PENDING` | R | Payment attempt started; final order obligation not yet determined |
| `REVIEW` | R or C per saved original stage | Awaiting reconciliation; do not assume obligation ended |
| `SHIPPING_PENDING` | C | Ship request sent to warehouse; outcome not yet certain |

Before calling payment, conditionally transition `HELD` to `PAYMENT_PENDING` in a transaction before emitting external side effects. Normal expiration jobs must only process eligible `HELD` records, not scan every state with an old `expiresAt` and decrement R.

If payment times out, do not infer failure. Funds may have been captured while the response was lost. Keep the obligation in an appropriate state, query/reconcile with a stable payment attempt ID, and use idempotency with the provider.

Once a reliable result arrives, move R to C or release per policy. Record order, reservation, and quantities in the same local transaction; external side effects continue to require dedicated coordination protocols.

### 10.3. Order cancellation does not prove goods have not shipped

For `COMMITTED` or `SHIPPING_PENDING`, return C to available only after confirming cancellation took effect and the goods no longer carry a shipping obligation. A customer cancel request or WMS timeout is not sufficient basis to increase A.

If WMS may have already shipped the goods, reconcile first. Do not both release the allocation and allow a late ship event to complete for the same quantity without conflict handling.

When shipping q committed units, verify q does not exceed unshipped quantity, decrement H and C by exact q, and record a single shipment line. Duplicate shipment messages must not subtract H/C again.

### 10.4. Expiration is not decided arbitrarily by application clocks

Use a trusted time source for expiration decisions, sampled after relevant lock waits. Clearly define whether equality with `expiresAt` is already expired; for example, `decisionTime >= expiresAt` can no longer be confirmed as a normal `HELD`.

If confirm and expiry contend for one reservation, only one valid state transition may commit. Do not decrement R first and only then check whether confirm already transitioned it to C.

## 11. Multiple SKUs, bundles, and multiple warehouses

### 11.1. Aggregate demand before checking

Two lines of the same SKU, three units each, constitute demand for six units. If A equals four, checking each line independently on the same snapshot may let both pass.

Before allocating, expand bundles, convert to base units, and aggregate by truly shared resources. If lot, expiration, or stock condition constraints apply, do not merge away those constraints.

### 11.2. Bundles depend on components

Suppose a KIT requires two A and one B. Considering only one KIT type, the quantity assembleable from unclaimed supply is:

```text
available(KIT) = min(floor(available(A) / 2), available(B))
```

This formula is a planning hint, not a substitute for atomically reserving both A and B. If the same order also buys loose A, A demand from KIT and loose A must be summed before checking. Two bundles sharing a component must likewise not be treated as having independent sources.

Bundle structure version must be fixed. Changing component ratios after holding must not cause an existing reservation to represent a new structure.

### 11.3. Network-wide total availability does not guarantee a valid fulfillment plan

Warehouse A having two and warehouse B having three does not mean an order needing four can be fulfilled if policy requires shipping everything from one warehouse. Conversely, if split fulfillment is allowed, exact portions must be reserved at each warehouse and split behavior properly surfaced.

A sum like `sum(max(0, A_raw of each node))` is only useful when those nodes are actually eligible to serve the demand, do not double-count sources, and policy permits pooling. Do not use that sum to ignore expiration dates, owners, sales channels, or shipping constraints.

### 11.4. Warehouse transfers do not double-create supply

Goods in transit from A to B must not simultaneously count as sellable H in both locations. Upon dispatch, decrement A's sellable stock per workflow; B's H only increases after an appropriate receiving and acceptance operation.

If promising delivery based on in-transit stock is allowed, that is a future supply tracked separately, not a reason to add early to current availability at both warehouses.

## 12. Cycle counts, damaged goods, and returns

### 12.1. Physical stock reality must be recorded even when shortages arise

Suppose H = 8, R = 3, C = 4, S = 1 so A_raw equals 0. After a cycle count, only six sellable units remain. Keeping existing obligations makes A_raw equal -2, and R + C exceeds H by one unit.

This is a shortage event to handle, not a reason to invent fake H or delete reservations without basis. You can temporarily block new allocations on the bucket and open workflows to reallocate, replenish, contact order handlers, or cancel per policy.

The illustrative schema does not enforce a `CHECK` that H always exceeds R + C + S, because that could block recording physical count truths after commitments exist. New-allocation conditions still block additional sales. Systems must separate new-allocation constraints from workflows resolving existing shortages.

Adjusting H or S requires an authorized actor, supporting documents, reason codes, and proper revisions/locks. If changing S reduces availability, do not automatically delete old obligations to make the formula look valid.

### 12.2. Refunds do not automatically increase sellable stock

A customer receiving a refund does not mean goods have returned to the warehouse. When goods are received back, they may need to go into a pending-inspection bucket. Only increase H of the sellable bucket after the inspection workflow approves it.

Damaged, unsealed, or ineligible goods must not be placed directly into `sellable_on_hand` by a `refundSucceeded` event. Keep refund history, receiving records, and inspection results separate.

If a return-receipt event is delivered multiple times, business constraints on the return receipt line prevent incrementing H again. Correcting an inspection result requires an audited adjustment, not deleting the original transaction and re-entering arbitrarily.

### 12.3. Reconciling quantity sources

For a defined scope and period, H must reconcile from opening balance, sellable receipts, shipments, transfers, and adjustments. R/C must reconcile from open obligations of corresponding reservations/allocations.

Do not mix two different contracts between WMS and the application. If WMS already deducts goods from its "sellable" metric at picking time, while the application still subtracts C under a pre-ship model, taking that number directly as H will deduct twice. Adapters must clearly understand the meaning of each field and when quantities transition.

## 13. Caches, events, and multiple services

### 13.1. Displayed numbers are point-in-time information

Product pages or search indexes may display availability from projections/caches. They can become stale immediately after another hold. At the reserve command, always check the authoritative inventory source.

A snapshot/version in a response aids tracing but does not freeze stock for the customer. To commit, a reservation with an identifier and expiration is required, not merely a response `available=5`.

Do not cache by SKU alone if results also depend on tenant, node, owner, stock condition, unit, channel, or delivery region. Also avoid exposing internal bucket details to actors without viewing permission.

### 13.2. Deltas and snapshots apply differently

A `shipped 2` event is a delta; an `onHand = 10 at version 34` message is a snapshot. Do not apply a snapshot via addition, and do not assign a delta as an absolute balance.

Consumers must detect duplicate delivery using `eventId` and warehouse business keys, and detect stale events or gaps using authoritative revisions/sequences. When unexplained gaps occur, reload or reconcile instead of guessing balances.

If using an outbox, write events alongside bucket/reservation changes in the transaction. Delivery can repeat; consumers need idempotency for their effects. `EventId` only prevents replaying the exact same message, not replacing shipment/receipt line constraints when two distinct messages represent the same business event.

### 13.3. Without a shared transaction, a dedicated hold protocol is needed

If stock across warehouses lives in separate services or shards, checkout's local transaction does not make those other updates atomic. A coordinator, per-source reservations, confirm/compensate steps, and reconciliation may be required.

Do not return "all order items held" success before having evidence for all mandatory parts. If one part fails, release already-held parts via idempotent commands; while compensation is incomplete, do not assume that supply is definitely free.

Two deployment regions writing independently to the same logical inventory can both sell the last unit. To enforce a hard limit, a single consistent authority or pre-allocated non-overlapping selling quotas with a transfer protocol is required. Eventual event synchronization cannot prevent overselling at decision time.

## 14. Testing logic abuse scenarios

This is a suggested test matrix for implementations. It does not imply that pseudocode and SQL in this lesson have been executed or tested.

| Scenario | Operation | Expected observable result |
| --- | --- | --- |
| Reserve exact available quantity | q equals positive A_raw | Hold succeeds, A_raw becomes 0 |
| Exceed quantity by one unit | q equals A_raw + 1 | Not reserved, no partial changes |
| Two requests race for last item | Two transactions both hold one when A = 1 | Only one hold commits |
| Multiple instances | Send through different instances | Equally preserves authoritative stock source |
| Negative or 0 quantity | Send -1, 0 | Rejected before quantity effects |
| Invalid numeric domain | Oversized number, conversion overflow, or decimal for countable item | Not rounded/cast into an accepted quantity |
| Wrong unit | Modify case/unit ratio from client | Converted using authoritative catalog |
| Repeated SKU across lines | Total demand exceeds A though individual lines do not | Checked after aggregation, no over-allocation |
| Bundle sharing component | Buy KIT and loose components | Component held for true combined demand |
| Different tenant/owner | Use out-of-scope bucket or reservation | Rejected, no unauthorized claim or release |
| Wrong variant/warehouse | Pick different ID after holding | Old reservation not used for new demand |
| Missing bucket | Send SKU/node without balance | Does not auto-create H from sales request |
| Multi-SKU hold | Last line short after first lines updated | Roll back all if policy requires full-order hold |
| Retry after lost response | Commit reserve then resend same key | Same reservationId, R does not increase |
| Same key, different payload | Change checkout/revision | Key conflict |
| Different key for same hold | Send multiple keys for same application | No duplicate policy-violating obligations created |
| Duplicate release | Cancel same reservation twice | R decreases by allowed amount exactly once |
| Duplicate confirm | Re-confirm same reservation | R → C once, availability not deducted twice |
| Duplicate ship | Redeliver shipment event or different eventId for same shipment line | H/C decreased only once |
| Expiry racing confirm | Two transactions process HELD concurrently | Only one valid state transition wins |
| Payment timeout | Payment outcome uncertain | Does not arbitrarily release and re-allocate stock |
| Cancel while warehouse ship status unknown | WMS timeout, customer requests cancel | Does not return C to available while obligation uncertain |
| Change quantity after hold | Increase/decrease order line | Adjusts reservation consistently and checks increment |
| Change delivery plan | Switch warehouse/address/method | Confirms only when hold source remains valid |
| Stale cache | Cache reports stock after source depleted | Reserve command still rejects properly |
| Out-of-order snapshot/event | Older stock message arrives after newer one | Does not overwrite newer balance with stale data |
| Cycle count shortage | H drops below obligations/buffer | Records shortage, blocks new holds, does not invent H |
| Refund without receipt | Refund succeeds without goods returning | Does not increase sellable H |
| Receive defective return | Returned goods ineligible | Not placed into sellable bucket |
| Duplicate warehouse receipt/transfer | Redeliver receipt/transfer event | Source not added twice |
| Stock hoarding attack | Create many checkouts or renew continuously | Enforces defined hold limits and renewal rules |

Concurrency tests need independent connections/transactions and barriers/latches to pin contention points. A sequential loop calling APIs does not test races between two reads and writes.

Beyond status codes, verify H/R/C/S balances, A_raw, reservations, shipment/receipt lines, checkout revision, history, and outbox. With partial fulfillment, check remaining quantities on each allocation, not only overall order status.

Properties testable across diverse operation sequences:

```text
After each committed new allocation:
    granted exact positive q from a source with sufficient availability at decision time
    did not exceed permitted scope and unit

For an unchanged demand line, in a partial-fulfillment model:
    requested quantity = remaining held
                       + committed unshipped
                       + shipped
                       + released/cancelled

R = sum of open held claims in the bucket
C = sum of unshipped committed claims in the bucket

Replaying a completed state transition:
    does not mutate quantities a second time
```

The non-negative A_raw property applies only under the assumption that supply and policy were not adjusted below obligations/buffer. For shortage tests, the right result may be negative A_raw with a handling workflow, rather than refusing to record inventory reality.

## 15. Audit, operations, and key takeaways

Audits should link actor/service identity, tenant, bucket, SKU, unit, checkout/order, reservation, warehouse operation, and revision. Record deltas along with needed balances/versions to explain where a quantity went, on what basis, and under which source document.

Monitor negative A_raw, R/C discrepancies against history, long-held reservations, payments/warehouse records needing reconciliation, abnormal release volumes, duplicate warehouse events, and projection lag. Restrict direct balance-edit permissions; when incident fixes are needed, use reasoned, audited operations rather than silent updates.

Available quantity is the product of **eligible supply**, **stock-claiming obligations**, and **allocation policy** within a defined scope. It is neither a client-controllable parameter nor a promise merely because it was once displayed on screen.

Protecting this rule requires computing quantities accurately, allocating atomically, managing reservations via a state machine, and making every add/subtract effect idempotent. When physical data, payments, or external warehouses introduce uncertainty, preserving accurate history and obligations is the prerequisite for recovering without creating phantom stock or overselling.
