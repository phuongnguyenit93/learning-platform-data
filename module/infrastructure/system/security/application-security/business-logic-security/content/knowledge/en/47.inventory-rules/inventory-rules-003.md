# Reserved quantity: protecting held inventory quantities

## Objectives and scope

Reserved quantity is the amount of goods the system has held for a business purpose, preventing that quantity from being freely allocated to other requests. In a purchasing flow, reserving stock typically gives the customer time to pay without another order taking the goods just accepted.

In business logic security, reserving stock is granting a claim over a finite resource. Flawed rules can cause overselling, releasing goods that are still being shipped, holding stock indefinitely, or usurping another store's inventory. A syntactically valid, authenticated request can still produce these outcomes.

This lesson focuses on quantity invariants, state machines, object-level permissions, transactions, idempotency, and logic-abuse testing. The goal is to ensure every hold, transfer, or release has a clear provenance and does not inflate sellable capacity beyond reality.

After this lesson, you can:

- Distinguish physical on-hand stock, temporary holds, order allocations, and available stock.
- Grant hold rights using atomic operations instead of separate check-then-write steps.
- Control quantity changes, cancellations, expirations, and partial shipments.
- Prevent replay of requests, callbacks, and warehouse tasks.
- Handle late payments, multiple SKUs, or multiple warehouses without masking consistency limits.
- Build concurrency tests and reconcile quantities against business sources.

## 1. Fixing the meaning of each quantity

### 1.1. A single model used throughout the lesson

Within a defined inventory key scope, let:

- `O` — on-hand quantity: actual physical quantity in the sellable-eligible group, not yet shipped. This quantity may currently be held or already allocated to orders.
- `R` — reserved quantity: quantity temporarily held, not yet converted into a firm order allocation.
- `A` — allocated quantity: quantity allocated to orders, not yet shipped from the warehouse.
- `V` — available quantity: quantity available for new allocation.

Under this model:

~~~text
V = O - R - A
~~~

Some systems refer to all of `R+A` as reserved quantity. When reading documentation or designing APIs, determine which meaning is used. If a `reserved` field already includes `allocated`, do not subtract `allocated` a second time.

This lesson keeps `R` and `A` as two disjoint sets to clearly show the transition from a temporary hold to a fulfillment commitment.

### 1.2. The inventory key matters as much as the number

A stock quantity has meaning only within its scope:

~~~text
InventoryKey =
    tenant
    canonical SKU
    warehouse
    stock status group
    owner or lot, if distinguished by business rules
~~~

A shirt with the same SKU in another warehouse does not automatically satisfy the same delivery commitment. Quarantined or pending-inspection goods must not be added to sellable-eligible stock. Consignment goods from two owners may also need separate scopes.

The client may submit a preferred pickup or delivery location. The server must still determine the permitted serving warehouse and actual inventory key used to grant rights. Do not trust an arbitrary `warehouseId` in the body.

### 1.3. A cart is not automatically a reservation

A cart may merely represent purchase intent. A system may choose to reserve stock on add-to-cart or only upon starting checkout, but it must perform an actual reservation action at the chosen milestone.

Without a hold right, an "in stock" message is only a point-in-time read, not a guarantee that the goods belong to the customer.

Conversely, if add-to-cart immediately holds stock, expiration limits, quotas, and release rules are needed so a user cannot tie up most of the warehouse simply by creating many carts.

## 2. Quantity invariants and transitions

### 2.1. Invariants under normal operation

For items counted in integer units:

~~~text
O >= 0
R >= 0
A >= 0
R + A <= O
V = O - R - A
~~~

To reserve `q` additional units:

~~~text
q is a valid positive integer
q <= V
~~~

The server must bound `q` within system numeric limits and purchase rules. Do not allow negative numbers or numeric overflow to turn a hold into an availability increase.

If goods are sold by weight or length, use one base unit and an explicit scale. Do not assume all merchandise uses integer piece counts, nor use arbitrary binary floating-point numbers for quantity-conserving arithmetic.

### 2.2. Transitions under the chosen model

| Action | Change to O | Change to R | Change to A |
| --- | ---: | ---: | ---: |
| Hold `q` new units | 0 | `+q` | 0 |
| Release `q` temporarily held units | 0 | `-q` | 0 |
| Move `q` from hold to allocation | 0 | `-q` | `+q` |
| Ship `q` allocated units | `-q` | 0 | `-q` |
| Cancel allocation and confirm goods are re-allocatable | 0 | 0 | `-q` |
| Receive `q` sellable-eligible units | `+q` | 0 | 0 |

Moving `R` to `A` does not increase `V`. This is an easy place to make mistakes: successful payment does not mean goods have left the warehouse, so you must not merely decrement `R` and let another order claim that stock.

Shipping reduces both `O` and `A` correspondingly. Do not decrement `O` a second time when receiving a duplicate callback for the same shipment.

Cancelling an allocation returns sellability only when order fulfillment can no longer pick or ship that portion, and the goods genuinely return to an eligible state. If goods have already been picked and await put-away, the allocation may remain held or use a dedicated status group per the warehouse model.

### 2.3. A quantity progression

Initially there are 10 sellable-eligible units:

| Step | O | R | A | V |
| --- | ---: | ---: | ---: | ---: |
| Initial | 10 | 0 | 0 | 10 |
| Hold 3 units for order O1 | 10 | 3 | 0 | 7 |
| Confirm allocation of all 3 units | 10 | 0 | 3 | 7 |
| Ship 2 units | 8 | 0 | 1 | 7 |
| Cancel remaining 1 unit and confirm re-allocatable | 8 | 0 | 0 | 8 |

If the allocation confirmation step drops `R` from 3 to 0 while forgetting to increment `A`, the system will show `V=10` even though three units are committed to `O1`. The next order can claim those goods.

If the final cancel step restores all three initial units instead of the one unshipped unit, the system creates phantom sellable capacity for goods that already left the warehouse.

### 2.4. Damage, loss, or physical stock discrepancies

The invariant `R+A<=O` describes a state with no shortage against committed stock. In reality, loss or damage can be discovered, reducing sellable-eligible stock below total held and allocated quantities.

Do not hide the incident by resetting `R` to 0 or continuing normal sales. Reflect actual stock, record the shortage, block new allocations on the shortfall, and resolve affected orders via transfer, replenishment, or compensation policies.

You can track:

~~~text
shortage = max(R + A - O, 0)
~~~

This is an exception requiring operational resolution, not a reason to skip capacity checks when granting new claims. A negative `V` in data must not be silently clamped to 0 and treated as though all commitments align; even if the UI shows 0, shortage details must be retained and investigated.

## 3. Data must link held portions to business provenance

### 3.1. Records and responsibilities

| Record | Key contents |
| --- | --- |
| Inventory balance | `O`, `R`, `A`, inventory key, allocation-enabled status, and version |
| Reservation | Principal, order, line items, expiration, status, and hold identifier |
| Reservation line | Specific inventory key, quantities, and remaining held, allocated, finalized portions |
| Allocation | Stock committed to order fulfillment and linked to the reservation |
| Inventory ledger | Sourced movement, type, quantity, and deduplication key |
| Shipment / return record | Outbound or return receipt document and physical status |
| Idempotency mapping | Request scope, fingerprint, and created operation |
| Outbox / inbox | Committed intent and events requiring safe reprocessing |

You do not necessarily need this exact table count. What matters is not merely storing a total `R` and losing the ability to answer which orders own that quantity.

A reservation should store at least:

~~~text
reservation_id
tenant_id
owner_id or authorized principal
order_id, order_line_id
order_content_version
inventory_key
accepted_quantity
remaining_held_quantity
remaining_allocated_quantity
expires_at
status
generation / version
policy_snapshot
~~~

Data is server-created and server-verified. Clients must not choose the owner, generation, or "allocated" status.

### 3.2. Stable identifiers and object-level permissions

An idempotency key identifies a retried request. A business key identifies the reservation claim for an order or line item. The two key types must be kept separate.

If each line item may have only one active reservation group, an appropriate constraint on that line is needed. Changing the idempotency key must not grant additional claims beyond the accepted quantity for the same intent.

Content versioning detects when an order has been modified. Do not let editing an unrelated attribute automatically create a "new intent" to bypass hold limits.

When a claim expires and retries are permitted, the server creates a new hold through a controlled workflow. The new attempt gets a new identifier or generation, rechecking stock and time. Do not resurrect an old record by flipping its status while bypassing checks.

Every operation to read, increase, decrease, release, or convert to allocation must check the tenant, principal, and related order. Knowing a reservation ID is not proof of permission to operate on it.

## 4. Input validation and atomic hold granting

### 4.1. Non-authoritative fields from the client

A payload may express purchase intent:

~~~json
{
  "orderLineId": "L1",
  "sku": "SKU-01",
  "quantity": 3,
  "preferredWarehouseId": "W1"
}
~~~

The server must verify the line belongs to the right order, canonicalize the SKU, validate the quantity, and select an eligible serving warehouse.

Do not rely on client-sent fields like `availableQuantity`, `reservedQuantity`, `ownerId`, `isPaid`, or `expiresAt` to prove hold rights. Desired quantity must also be checked against order content, purchase limits, and units of measure.

If a product is sold in cases of 12 units, convert on the server according to product configuration. Do not let the ordering endpoint interpret quantities as cases while the inventory reservation endpoint interprets them as pieces.

For product bundles, required components must be derived from the accepted bundle configuration. Holding one bundle unit on a virtual SKU is insufficient if the warehouse physically ships multiple component SKUs.

### 4.2. Check-then-write flaws

Initially `O=1`, `R=0`, `A=0`. Two customers concurrently execute:

~~~text
A reads V=1, concludes sufficient
B reads V=1, concludes sufficient
A reserves 1
B reserves 1
~~~

Without shared protection, `R` can become 2 while `O` is only 1.

Another subtler bug: both processes read `R=0` and both write `R=1`. Total `R` looks valid, yet two reservations exist, each claiming one unit. This is a lost update, letting the aggregate total conceal real commitments.

Therefore, verify both aggregate invariants and relationships with source reservations.

### 4.3. Conditional update

An illustrative SQL pattern:

~~~sql
UPDATE inventory_balance
SET reserved_qty = reserved_qty + :q,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND sku_id = :sku_id
  AND warehouse_id = :warehouse_id
  AND stock_bucket = :stock_bucket
  AND stock_status = 'OPEN'
  AND :q > 0
  AND :q <= on_hand_qty - reserved_qty - allocated_qty;
~~~

This pattern assumes the inventory key is complete for the model and quantities have appropriate types and bounds. If owner or lot dimensions exist, the key condition must include them.

Consider the hold successful only when exactly one row is updated. Updating totals and creating the reservation must share the same transaction. If creating the reservation fails due to a business-key conflict, the `R` increment rolls back too.

Row locking followed by checking and updating can be used instead of the statement above. The mandatory requirement is leaving no gap for another request to claim stock used in the decision.

### 4.4. Totals must not be separated from their sources

The following flow easily leaves stock locked:

~~~text
Transaction 1: increment R, commit
Transaction 2: create reservation, fails
~~~

The reverse flow is also broken: the reservation exists while incrementing `R` failed, leaving goods allocatable to someone else.

Within one local transaction, write:

~~~text
balance change
reservation and lines
sourced ledger entry
idempotency mapping
outbox, if post-commit work exists
~~~

Do not call a payment gateway or wait for warehouse responses while holding long locks. Record the intent first and handle external steps with stable identifiers.

## 5. Quantity changes and multi-line reservations

### 5.1. Distinguishing target quantity from incremental delta

Suppose a reservation currently holds 5 units. The customer wants to change it to 8:

~~~text
current_held = 5
target_held = 8
delta = target_held - current_held = 3
~~~

Check and increase `R` by only 3 more units, not 8 more. Conversely, do not accept a client-declared delta while ignoring the accepted target quantity on the order.

Reading current quantity, checking version, computing delta, and updating must be protected together. Two requests both reading 5 and changing to 8 and 7 respectively must not both act on the stale version.

A safe rule:

~~~text
lock reservation and order line
verify expected_version
confirm change is permitted
compute delta on the server

if delta > 0:
    check and hold additional capacity
if delta < 0:
    release only the portion still held and eligible for reduction
if delta = 0:
    create no new movement

write target quantity, new version, and ledger
~~~

New hold requests require positive quantities. Setting target quantity to 0 may be a valid cancel operation if the API defines it so; it still must pass permissions, state checks, and deduplication, not act as an arbitrary subtraction shortcut.

### 5.2. Do not reduce portions already moved to another workflow

A line initially holding three units that has shipped two no longer has three units available to release. The server must compute from the remaining portion, not from the original ordered quantity.

When partial allocation, picking, and shipping exist, disjoint portions can be tracked:

~~~text
held_remaining
allocated_remaining
shipped_quantity
released_quantity
~~~

For a fixed source portion without further adjustments:

~~~text
accepted_quantity =
    held_remaining
  + allocated_remaining
  + shipped_quantity
  + released_quantity
~~~

Increasing quantity later requires a traceable adjustment or new source portion. Do not edit original numbers to erase shipped history.

A single `released = true` flag for the whole line cannot describe multiple partial operations. The ledger must likewise permit multiple valid effects per source portion while capping the total within the allowed amount.

### 5.3. Multiple SKUs in the same data store

If an order is accepted only when all components are available, hold all or hold none:

~~~text
begin transaction
    lock balances in a stable InventoryKey order
    verify each required hold quantity
    increment R for the lines
    create all reservation lines and ledger entries
commit
~~~

If one SKU is short, roll back the increments on the other SKUs. Do not mark the whole order "reserved" when only half succeeded.

Consistent lock ordering reduces deadlocks. If a transaction must retry, keep the intent identifier and re-verify current data, without creating extra claims from an already-committed attempt.

### 5.4. Multiple warehouses or services

An order-service transaction does not automatically provide atomicity across independent data stores.

A coordinated reservation group may be needed:

~~~text
PENDING_GROUP → CONFIRMED_GROUP
PENDING_GROUP → RELEASING → RELEASED_GROUP
~~~

Confirm the group only when all mandatory parts succeed. If it fails midway, release held parts using deduplicated operations; parts with unknown outcomes must be reconciled.

If the business permits partial delivery, statuses and user experience must clearly reflect the accepted portion. Do not label the entire order "in stock" to mask a partial-acceptance strategy.

Warehouse transfers must also distinguish changing the serving source from physical movement. Do not add `O` at the destination warehouse merely because a transfer order was issued; goods must pass through outbound, in-transit, and receiving states per actual operations.

## 6. Lifecycle, expiration, and late responses

### 6.1. Basic state machine

```mermaid
stateDiagram-v2
    [*] --> HELD: Hold succeeded
    HELD --> ALLOCATED: Eligible to confirm order
    HELD --> RELEASED: Cancel before commitment
    HELD --> EXPIRED: Expired per policy
    ALLOCATED --> SHIPPED: Ship goods
    ALLOCATED --> CANCEL_PENDING: Request allocation cancellation
    CANCEL_PENDING --> RELEASED: Confirm goods re-allocatable
```

The diagram depicts a stock portion handled as a whole. For partial processing, remaining quantities or separate source portions are needed; an overall status cannot replace them.

In `HELD`, the goods contribute to `R`. In `ALLOCATED` and `CANCEL_PENDING`, they continue occupying the appropriate commitment portion, here `A`. Do not restore sellability merely because a cancellation request was submitted.

After `SHIPPED`, a refund does not automatically increase `O`. Only restock upon a physical receiving event where goods meet sellable condition. Returned goods needing inspection must enter a separate group not yet allocatable to new orders.

### 6.2. Hold duration and time source

Deadlines are generated by the server from policy and a trusted time source. Clients must not submit an arbitrary expiration or extend it by re-calling a read API.

Re-processing the same request returns the existing claim without resetting `expires_at = now + TTL`. If extensions are permitted, a dedicated authorized operation is needed with limits on total duration and count, plus proper state preconditions.

A slow expiration scheduler can leave stock held longer than intended. In a model storing aggregate `R`, do not simply skip expired reservations during display and allow new allocations without properly posting the hold reduction. Releasing can run on schedule or on access, but transitioning state and updating `R` must remain atomic.

### 6.3. Two contracts for uncertain payment outcomes

**Keep commitment while payment is being verified:** goods remain in `R` or move to a dedicated holding state. Release only when certain under the workflow. This contract needs handling for stuck transactions so holds do not linger indefinitely without supervision.

**Hard deadline on hold rights:** goods can expire and be re-allocated if every allocation, picking, and shipping path enforces checking active claim validity. A late payment success does not resurrect the old claim; the system must re-reserve if policy allows and stock remains, or process a refund/compensation.

Neither option is mandatory for all systems. The danger is releasing under a hard-deadline contract while a callback allocates under a stock-guaranteed contract, committing the same unit twice.

### 6.4. Uncertain warehouse signals differ from an order cancel flag

If a pick or ship command has been sent with an unknown outcome, do not treat setting `order.cancelled = true` as proof the goods remain sellable.

Keep the commitment or move it into a pending-resolution state until the warehouse confirms appropriately. If the goods actually shipped, record reality and handle the exception; do not ignore the shipping document just to keep database numbers tidy.

## 7. Processing flow from API to warehouse

### 7.1. Reserving stock in one transaction

The pseudocode below assumes relevant balances reside within one local transaction boundary. Multi-service flows require dedicated coordination mechanisms as discussed earlier.

~~~text
reserveInventory(actor, orderId, command, idempotencyKey):
    validateAllowedFieldsAndQuantityShape(command)
    fingerprint = canonicalRequestFingerprint(orderId, command)

    begin transaction
        order = lockOrderAndRelevantLines(orderId)
        authorizeOrderAccess(actor, order)

        previous = findIdempotency(
            tenant = order.tenantId,
            actor = actor.id,
            action = "RESERVE_INVENTORY",
            key = idempotencyKey
        )

        if previous exists:
            requireSameFingerprint(previous, fingerprint)
            authorizeReadOfOperation(actor, previous)
            commit
            return currentResult(previous)

        claim = findClaimForServerControlledIntent(order, command)
        if claim exists:
            requireSameBusinessIntentContent(claim, command)
            saveIdempotencyMapping(idempotencyKey, fingerprint, claim)
            commit
            return currentResult(claim)

        requireOrderCanReserve(order)
        requireExpectedOrderVersion(command, order)

        requirements = deriveInventoryRequirementsOnServer(order, command)
        resources = lockBalancesAndHoldLimitResources(requirements, actor)

        t = authoritativeNow()
        requireAllowedReservationPolicy(order, actor, t)
        requireAllQuantitiesPositiveAndBounded(requirements)
        requireInventoryScopesAuthorized(order, requirements)
        requireActiveHoldLimitsSatisfied(actor, resources, requirements)
        requireAllBalancesHaveCapacity(resources, requirements)

        reservation = insertReservation(
            owner = actor,
            order = order,
            requirements = requirements,
            acceptedAt = t,
            expiresAt = calculateBoundedExpiry(t, order.policy),
            generation = nextServerControlledGeneration(order),
            status = HELD
        )

        incrementReservedBalances(requirements)
        insertReservationLines(reservation, requirements)
        appendInventoryLedger("RESERVE", reservation, requirements)
        saveIdempotencyMapping(idempotencyKey, fingerprint, reservation)
        insertOutbox("INVENTORY_RESERVED", reservation.id)
        appendAudit("RESERVATION_ACCEPTED", actor, reservation)

    commit

    return reservation
~~~

Data constraints must still exist even when application code reads and checks:

- Inventory keys are unique across full business dimensions.
- Claims or hold slots cannot produce two rule-violating results.
- Idempotency mappings cannot point the same key to two different operations.
- Balances and quantity portions stay non-negative across valid transitions.
- When version checks are used, writes confirm the version has not changed.
- Any error after incrementing `R` and before commit rolls back that increment.

The fingerprint is based on normalized request content, not on stock counts fluctuating every second. If the same request is resent after stock changes, it must still recognize the original intent.

If the customer wants to edit quantities or change delivery options after a claim exists, go through an appropriate adjustment operation. Do not turn every new request into an additional independent reservation.

### 7.2. Moving to allocation

~~~text
begin transaction
    lock order, reservation, and balances under a unified discipline
    verify principal or event authorized to confirm the order
    reconcile order content, payment/approval status, and generation

    if this business operation already has a result:
        return old result, do not write more

    require claim is in an allowed state
    check expiration and late-payment contract
    determine q from the remaining accepted held portion

    decrement R by q and increment A by q on the exact source inventory key
    transition source portion to allocated
    write ledger, operation result, and outbox for warehouse step
commit
~~~

Approval or payment must be system-side evidence bound to the exact order and version being finalized. A `paid=true` or `approved=true` flag in the body carries no evidentiary value.

With partial processing, each transfer has its own identifier and total transferred quantities do not exceed remaining held stock. Do not use a "one movement type per reservation" constraint that accidentally blocks valid partial transfers; likewise, do not drop total limits simply because each movement has a different ID.

### 7.3. Warehouse tasks must carry the right authority source

A pick or ship command should link to a specific allocation, quantity, order, and appropriate version or generation. The warehouse must not execute solely on an order ID while ignoring the current allocation.

If an order is cancelled and re-reserved with a new generation, a command from the old generation must not pull goods from the new claim. This is especially important when messages may arrive late or be replayed.

A generation token is only useful if the receiving side actually checks it against authoritative state or a guaranteed ordering mechanism. Adding a `generation` field to JSON without rejecting stale commands creates no protection.

If the warehouse cannot strongly block or cancel old commands, the ordering side must continue treating that stock as committed until safe confirmation arrives. Issuing a cancel command does not mean a previous pick command can no longer execute.

### 7.4. Outbox and reprocessing

Writing an outbox entry in the transaction prevents committed intents from being dropped if a process crashes before sending a message.

However, the outbox may be delivered more than once. Receivers must deduplicate by business operation and check remaining permitted quantities. If a worker stops after the warehouse received a command but before saving the response, the retry must carry the same identifier rather than creating a new independent ship command.

Do not claim "exactly once" just because a message has an ID. Distinguish one message delivered multiple times from two different messages both requesting an effect on the same stock portion.

## 8. Idempotency and preserving source portions

### 8.1. Two layers of duplicate prevention

| Layer | Role |
| --- | --- |
| Request idempotency | Identify the same request from a client or calling channel |
| Business uniqueness and quantity limits | Prevent different requests from taking or returning the same stock outside rules |

Common conventions:

| Subsequent call | Result |
| --- | --- |
| Same key, same content | Same operation and current status |
| Same key, different content | Conflict rejection |
| New key, same intent already holding claim | Return linked result or reject; do not reserve more |
| Same operation but different unauthorized user | Not allowed to read or execute |
| Old claim expired | Not resurrected merely by replaying the request |
| Old claim shipped | Not shipped or released again |

After idempotency storage retention expires, business constraints and source-portion history must still guard the remaining relevant lifecycle. Do not rely on request cache TTL as the sole lifetime of duplicate-shipment protection.

### 8.2. Releasing from remaining portion, not client-sent quantity

A cancellation request may need only the reservation identifier and reason. The server determines the releasable portion from current state.

If the API supports partial cancellation, the requested quantity must fall within the cancellable, unfinalized portion. Remaining quantities must be locked or conditionally updated.

~~~text
q_release <= releasable_remaining
q_ship <= allocated_remaining
q_allocate <= held_remaining
~~~

A new operation ID does not make these inequalities optional. This is the guardrail when callers deliberately rotate keys to trigger new side effects.

The ledger can use deduplication keys such as source command ID, source line, and movement type. With multiple valid operations, each has its own source; totals are still checked against unused portions.

### 8.3. Check permissions before returning saved results

If an idempotency key is guessed or leaked from logs, another person must not use it to view order details or release stock. Permission checks on the operation still need to run before returning data.

Similarly, warehouse staff may be authorized to confirm shipments within their assigned warehouse but must not alter `R` in another warehouse or reassign reservation owners. Adjustment functions need separate permissions and traceable adjustment sources.

## 9. Abuse chains to block

### 9.1. Negative quantities or inconsistent units of measure

**Action chain:** send negative quantities so addition decreases `R`, or order one case while reserving one piece.

**Flaw:** trusting quantities that passed syntactic validation or using two different conversion paths.

**Control:** validate numeric domains, units, and numeric limits, and derive stock demand from server-side product configuration.

### 9.2. Indefinite holds via retries

**Action chain:** repeatedly call the reserve, read, or minor-update endpoint to push `expires_at` forward.

**Flaw:** treating each request as granting a fresh timeout without checking total hold duration.

**Control:** retries return existing results; renewals are separate, bounded operations and cannot be bypassed via fake content edits.

### 9.3. Repeated releases to create phantom stock

**Action chain:** call cancel twice with two different keys, or replay a cancel callback after partial delivery.

**Flaw:** subtracting `R` or `A` using the order's original quantity instead of the remaining eligible portion, lacking state guards.

**Control:** release atomically from the source portion, deduplicate operations, and verify total finalized amounts do not exceed accepted quantities.

### 9.4. Tampering with warehouse, tenant, or owner

**Action chain:** change `warehouseId` or `reservationId` to claim another store's goods, or release someone else's claim.

**Flaw:** checking only authentication or object existence.

**Control:** verify object relationships and serving scope, derive authoritative inventory keys, and apply identical checks across customer APIs, admin APIs, and internal jobs.

### 9.5. Creating many carts to exhaust inventory

**Action chain:** open many large reservations with no intent to complete checkout.

**Flaw:** granting holds unbound to orders and without caps on active held quantities.

**Control:** enforce appropriate limits per principal or business scope, finite expirations, and tracking of abandoned holds. Per-account limits protect only per account and do not by themselves guarantee one claim per real person.

### 9.6. Letting stale callbacks continue fulfillment after expiration

**Action chain:** old claim expires, goods are given to another customer, late success callback causes the old order to ship.

**Flaw:** using payment status as the sole condition for shipping.

**Control:** all allocation and fulfillment paths check active stock claims; late payments follow compensation or re-reservation policies rather than restoring old claims.

### 9.7. Using secondary endpoints to bypass limits

**Action chain:** main checkout checks stock, but order-edit APIs, bulk imports, or staff tools write `R`/`A` directly.

**Flaw:** invariants exist only in one controller.

**Control:** enforce rules at shared business and storage boundaries, requiring every write path to have provenance and pass through the same arbiter.

If the system allows pre-orders or backorders, dedicated models and quotas are needed. A client-sent `allowNegativeStock` field must not silently disable available-stock rules.

## 10. Testing logic-abuse scenarios

### 10.1. Test matrix

| Scenario | Expected observable result |
| --- | --- |
| Two customers race for the last unit | At most one new claim takes effect; sources and total `R` match |
| Two requests read the same old `R` then update | No lost updates; two claims are not hidden under a smaller total |
| New hold with `q` equal to 0, negative, or out of numeric range | No claim created and sellability not inflated |
| Case/piece units or differing measurement units | Server converts demand accurately per accepted configuration |
| Product bundle missing one component | Full bundle not confirmed when mandatory components are unheld |
| Balance does not yet exist | Does not infer `O` from client; rejects or handles via authoritative data rules |
| Client modifies `availableQuantity` or `reservedQuantity` | Does not alter authoritative decision |
| Line item belonging to another order | Rejected; inventory and reservations unchanged |
| Out-of-scope warehouse or tenant | Cannot reserve, release, or ship |
| Same key, same request | Same operation, `R` does not increment twice |
| Same key, changed quantity or order | Conflict; claim not transferred to different content |
| New key, same intent already holding claim | Does not create additional held portion |
| Continuous retries or reads | Does not push `expires_at` outside renewal workflow |
| Change from 5 to 8 units | Reserves only 3 more; total matches target quantity |
| Two concurrent edits based on same version | Both do not write from stale state; conflicting side must re-handle |
| Reduce quantity after partial shipment | Only remaining eligible portion is released |
| Multiple SKUs, one SKU short | Rolls back all holds in transaction if policy requires all-or-nothing |
| Multi-service hold fails midway | Group not confirmed as complete; resolved parts remain traceable |
| Convert hold to allocation | `R` decreases, `A` increases correspondingly, `V` does not increase |
| Duplicate allocation callback | Does not convert the same portion twice |
| Expiration worker and order confirmation run concurrently | Only one valid outcome; does not both re-allocate and confirm old portion |
| Late payment after hard expiration | Does not resurrect claim; follows defined workflow |
| Uncertain payment under stock-guaranteed contract | Committed portion not released merely on timeout |
| Cancel allocation while warehouse outcome unknown | Does not re-allocate goods merely because cancel command was sent |
| Late warehouse command from old generation | Does not use new claim to execute old command |
| Partial shipment then cancel remainder | Releases only unshipped quantity cleared by warehouse as re-allocatable |
| Re-delivered shipment document | `O` and `A` not deducted again |
| Return or refund requested without goods returning | `O` does not increase merely because request was created |
| Returned goods awaiting inspection | Not added to re-allocatable group yet |
| Cache still reports sufficient stock | New hold still checks capacity at authoritative source |
| Idempotency cache storage expired | Business keys and source portions still prevent duplicate hold or shipment |
| Discovered damage causing shortage against commitments | Records shortage, blocks new holds per policy; does not delete old obligations |
| Admin tool edits totals outside workflow | Blocked or detected; valid adjustments have provenance and audit |

### 10.2. Building meaningful concurrency tests

Set `O=1`, `R=0`, `A=0`. Two processes use two different orders and two different idempotency keys, both requesting to hold one unit.

Coordinate them so they genuinely contend at the claim-granting operation, then read committed results:

~~~text
Number of active new claims = 1
R = 1
A = 0
O = 1
V = 0
No successful reservation missing from R
No R increment lacking a source reservation
~~~

Next, test the same reservation with two processes: one expiring, the other allocating. The outcome must correspond to one valid branch, not merely an HTTP status code while quantities were mutated by both branches.

Do not simply add random sleeps and hope a race appears. Use synchronization points or control contention and assert post-processing invariants.

### 10.3. Testing by state sequence

A valuable sequence:

~~~text
hold → increase quantity → start payment → lose response
→ retry → receive result → allocate → partial ship
→ request cancel → receive duplicate callback → confirm remainder
~~~

After each step, inspect balances, source portions, statuses, and outbox. Checking only at the end of the sequence can miss an interval where the system prematurely re-allocated goods to a third order.

Time-dependent test suites should use a controllable time source in the test environment. Do not expose clock-spoofing as a public header in production environments.

## 11. Example racing for the last unit with late payment

Select the contract:

~~~text
Sellable-eligible stock: 1 unit
Hold has a hard deadline
All allocation and ship paths check active claim
Payment success after claim expiration:
    do not resurrect old claim
    attempt new hold or compensate per policy
No pick or ship command issued for claims still only HELD
~~~

| Step | Event | O | R | A | V |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | A and B both see one unit remaining | 1 | 0 | 0 | 1 |
| 2 | A's transaction reserves successfully | 1 | 1 | 0 | 0 |
| 3 | B tries to reserve and is rejected | 1 | 1 | 0 | 0 |
| 4 | A's claim validly expires, transitions to `EXPIRED` | 1 | 0 | 0 | 1 |
| 5 | B sends a new valid request and gets the hold | 1 | 1 | 0 | 0 |
| 6 | A's payment result arrives late | 1 | 1 | 0 | 0 |
| 7 | B qualifies to finalize, moves hold to allocation | 1 | 0 | 1 | 0 |
| 8 | Warehouse confirms shipment for B | 0 | 0 | 0 | 0 |
| 9 | B's ship callback or A's cancel is replayed | 0 | 0 | 0 | 0 |

At step 6, A's funds must still be handled properly. However, A's claim expired and the stock belongs to B, so that callback must not increment `A` or generate a ship command for A. If policy permits attempting a new hold, the new request will see zero capacity at this point.

If guaranteeing stock while payment is unverified were chosen, step 4 could not occur under the same conditions; B would not have reserved at step 5. The two contracts lead to different outcomes, yet both require a consistent model.

## 12. Reconciliation and operations

### 12.1. Reconciling balances with source portions

On a consistent snapshot, check per `InventoryKey`:

~~~text
R = sum of held_remaining of claim portions still holding stock
A = sum of allocated_remaining of portions still committed and unshipped
~~~

States awaiting payment or cancellation must be counted per the chosen contract, not merely by filtering solely on the `HELD` or `ALLOCATED` labels.

`O` must reconcile against accepted receiving, shipping, status-group transfer, and physical adjustment documents. Do not infer physical inventory merely from order payment statuses.

Non-negative totals do not prove the system is correct. Two claims may hold the same unit while `R` reflects only one claim due to a lost update. Reconcile both sources and totals.

### 12.2. What must audit data answer?

Each significant operation should trace:

~~~text
operation_id and business source key
tenant, acting principal, role
order, order_line, reservation, allocation
InventoryKey
generation / version
before and after quantities or specific movement
reason, timestamp, outcome
related warehouse document or external event
~~~

From this, it must be possible to explain who held the goods, why they were released, which order consumed them, and which event took the goods out of the warehouse.

### 12.3. Signals to investigate

- Negative `R` or `A`, or mismatch with the sum of source portions.
- Negative `V` caused by actual discrepancies or shortages.
- Multiple active claims for the same intent outside policy.
- Claims lingering past deadline without clear business reason.
- Frequent late callbacks leaving orders pending resolution.
- One principal holding large quantities while repeatedly failing to complete.
- Stale or duplicate warehouse commands still creating new documents.
- Outbound or restock entries lacking authorized provenance.
- Order edits or admin tools causing abnormal `R`/`A` swings.

Reconciling and fixing discrepancies must coordinate with active transactions via locks or version checks. Do not overwrite live balances from stale reports, do not reset all `R` to 0 to "reopen stock", and do not discard source history to make numbers look aligned.

## 13. Self-assessment questions

1. In the system, is reserved quantity a temporary hold or does it already include allocated stock?
2. Does the inventory key include tenant, SKU, warehouse, and necessary status dimensions?
3. What atomic mechanism protects available stock when two requests compete for the last unit?
4. Does every portion of `R`/`A` have a clear source reservation or allocation and authorized principal?
5. Does transitioning to a confirmed order accidentally increase available stock?
6. Do quantity edits, partial shipments, and partial cancellations preserve each source portion?
7. Do retries and rotating idempotency keys create extra claims or duplicate releases?
8. Which contract governs expiration during uncertain payment, and how are late callbacks handled?
9. Does the warehouse actually reject stale commands, or is it only receiving an unenforced `generation` field?
10. Are already-shipped goods or uninspected returns added back to sellability too early?
11. Do order entry, order edit, and admin adjustment paths enforce the same invariants?
12. Can `O`, `R`, and `A` be reconciled against documents and source portions at a consistent point in time?
