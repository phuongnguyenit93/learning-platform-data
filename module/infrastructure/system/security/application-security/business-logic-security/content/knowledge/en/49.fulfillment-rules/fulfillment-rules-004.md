# Partial fulfillment: protecting partial delivery rules

In the **Fulfillment Rules** chapter, partial fulfillment is executing an order across multiple shipments, multiple parcels, or multiple warehouses. For example, a customer buys five items, but warehouse A only has three available; the system ships three first and holds two for a later batch.

This flexibility creates logic abuse paths: sending two simultaneous requests to over-ship, cancelling already-shipped inventory to get a refund, using duplicate callbacks to double-count delivered quantity, or attaching another order's line item to a shipment. This lesson focuses on business invariants, state machines, object-level authorization, transactions, idempotency, and testing those scenarios.

## 1. Objectives and scope

After this lesson, you will be able to:

- Accurately represent unfulfilled, in-progress, handed-over, and cancelled quantities per order line.
- Enforce conditions so partial fulfillment requests cannot contend for and double-claim the same inventory quota.
- Distinguish permissions of customers, warehouse staff, orchestration services, and carriers.
- Handle shipping, cancellation, returns, and refunds across separate yet linkable ledgers.
- Design idempotency and reconciliation for side effects that cannot be rolled back by database transactions.

The example scope covers sales orders with integer quantities per line, where one tenant may have multiple warehouses and an order may ship in multiple batches. Product exchanges, decimal-measured bulk goods, digital goods, and structured product bundles require additional rules. Do not mechanically apply the counting math here to those models.

The states and policies chosen in this lesson are an illustrative design, not mandatory rules for every sales system.

## 2. Separating concepts often conflated into one

| Concept | Question answered | What must not be inferred |
| --- | --- | --- |
| Order line | Which item, how many, and under what terms did the customer order? | One order line does not mean one shipment |
| Fulfillment allocation | How many units of the order line are committed to one execution batch? | Holding fulfillment quota does not prove goods shipped |
| Inventory reservation | What stock has the warehouse held for execution? | Having stock does not mean the order is still eligible to ship |
| Shipment | Which items are contained in a parcel or delivery run? | One successful shipment does not make the whole order complete |
| Carrier handover | Has the warehouse handed the parcel to the carrier? | Creating a shipping label is not handover |
| Delivery | Has the recipient received the goods per accepted evidence? | Handing over to a carrier is not delivery to the recipient |
| Return | Which goods were returned and processed via return workflow? | Returned goods do not automatically reopen the original order's shipping quota |
| Refund | What monetary value is refunded on which transaction? | Cancelled quantity does not automatically prove money was refunded |

In particular, an order-level `PARTIALLY_FULFILLED` status is just a summary. Decisions on whether to create the next shipment or partially cancel must be based on per-line data and related fulfillment batches.

## 3. Threat model of partial fulfillment

Bad requests do not come solely from external users. A staff account with access to warehouse A, a stale background job, or a retrying integration can also violate rules if the application trusts input data too much.

| Scenario | Design flaw | Consequence |
| --- | --- | --- |
| Send two requests each shipping three when four remain | Read balance then write in separate transactions | Ship six when only four remain |
| Repeat the same order line twice in a payload | Check each array element independently | Total quantity exceeds limit even though each element looks valid |
| Mix in `orderLineId` from another order | Check authorization on order, but load line by ID alone | Pull goods from an unauthorized line |
| Choose a warehouse outside managed scope | Check only generic `WAREHOUSE_STAFF` role | Unauthorized transfer or shipment |
| Send `shippedQty`, price, or status from client | Map DTO directly into entity | Forge delivery evidence or alter order value |
| Cancel concurrently with warehouse handover | No shared decision point between cancel and ship | Both ship goods and open refund rights |
| Same event callback arrives multiple times | Increment quantity on every HTTP request | Record delivery or completion multiple times |
| Out-of-order callbacks | Compare states using simple numeric ordering | Regress state or skip mandatory steps |
| Split order into multiple shipments to re-apply promotions | Re-run order-level formula per shipment | Inflate discounts or double-claim subsidies |
| Timeout creating external shipment, then create a new one | Treat no response as no side effect | Two physical shipments for the same quantity |

Unpredictable shipment IDs and webhook authentication are necessary per design, but they do not replace checking order–line–allocation–warehouse relationships and state-transition conditions.

## 4. Establishing quantity invariants per order line

### 4.1. Non-overlapping buckets

For an order line, define:

- `O` — accepted ordered quantity for the line.
- `C` — quantity cancelled prior to handover, per valid cancellation decision.
- `F` — quantity currently committed to fulfillment batches but not yet recorded as handed over.
- `H` — cumulative quantity validly recorded as handed over to the carrier.
- `U` — quantity neither committed to fulfillment nor cancelled.

`F` covers stock being reserved, picked, packed, awaiting dispatch command, as well as portions with uncertain handover outcomes. A single unit of quantity must not reside in two active allocations simultaneously. Once moved to `H`, that exact quantity is no longer counted in `F`.

Core invariants:

```text
O >= 0
C >= 0, F >= 0, H >= 0, U >= 0
O = C + F + H + U
U = O - C - F - H
```

These buckets belong to the system's business tracking ledger. For an uncertain handover, physical handover may have occurred without the system having sufficiently reliable evidence yet; that portion remains in `F` until reconciled, rather than becoming free quantity to re-ship.

Example:

| Quantity | Value | Meaning |
| --- | --- | --- |
| `O` | 10 | Customer ordered ten items |
| `C` | 2 | Two items validly cancelled |
| `F` | 3 | Three items currently in fulfillment |
| `H` | 4 | Four items recorded as handed over |
| `U` | 1 | Only one item remains eligible for a new allocation |

Do not use `O - H` to decide how much more can be shipped. That formula ignores cancelled quantity and quantity already committed to other batches.

### 4.2. Every operation moves quantity between defined buckets

| Operation | Precondition | Quantity change |
| --- | --- | --- |
| Commit fulfillment `q` | `q > 0` and `q <= U` | `U -= q`, `F += q` |
| Cancel uncommitted quantity | `q > 0` and `q <= U` | `U -= q`, `C += q` |
| Release allocation for replanning | Fulfillment stop safely confirmed | `F -= q`, `U += q` |
| Cancel committed quantity | Stopped and physical control safely revoked | `F -= q`, `C += q` |
| Confirm handover | Matching allocation, `q` not previously handed over | `F -= q`, `H += q` |
| Deliver to recipient | Valid evidence, not exceeding handed-over quantity | Update delivery ledger; do not increment `H` again |
| Receive returned goods | Valid return target and permitted quantity | Update return ledger; do not automatically decrement `H` |

If handed-over goods are returned, `H` still reflects handover history. Restocking is a change in the inventory ledger. If sending a replacement, there must be a separate replacement workflow with its own quota, basis, and linkage; do not erase shipping history to turn returned goods into fresh shipping quota.

The delivery ledger can track `D`, with `0 <= D <= H`. In an example considering returns only after recipient delivery, accepted return quantity `R` satisfies `0 <= R <= D`. Refused deliveries or returns before successful delivery need separate business branches; do not force those cases into the same definition of `R`.

### 4.3. Non-quantity invariants

- Order, order line, allocation, and shipment must belong to the same tenant with valid data relationships.
- Executed SKU, variant, and unit of measure must match the order line; item substitution must go through separate rules.
- The sum of allocations still holding quota must match `F`; total valid handovers must match `H`.
- Held inventory at each warehouse must remain consistent with allocation holding requirements per chosen inventory model; do not deduct inventory twice across steps.
- Partial fulfillment does not automatically alter finalized prices, order-level promotions, payment principals, or approved shipping addresses.
- State transitions occur only via commands with proper principals, preconditions, and evidence.

For integer quantities, use numeric types with sufficient range and check for overflow when summing payloads. Do not let negative numbers, decimals, or out-of-bounds values slip past normalization and turn into ways to inflate balances.

## 5. Designing states for each fulfillment batch

An illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> RESERVED: Hold order quota and inventory
    RESERVED --> PICKING: Warehouse claims work
    PICKING --> PACKED: Packing confirmed
    PACKED --> DISPATCH_PENDING: Handover intent recorded
    DISPATCH_PENDING --> HANDED_OVER: Handover confirmed
    DISPATCH_PENDING --> DISPATCH_UNCERTAIN: External outcome unknown
    DISPATCH_UNCERTAIN --> HANDED_OVER: Reconciliation confirms handover
    DISPATCH_UNCERTAIN --> PACKED: Confirmed not handed over and goods still controlled
    HANDED_OVER --> IN_TRANSIT
    IN_TRANSIT --> DELIVERED
    RESERVED --> CANCELLED: Hold safely revoked
    PACKED --> CANCELLED: Stop and recovery confirmed
    CANCELLED --> [*]
    DELIVERED --> [*]
```

`DRAFT` here is merely a plan not yet holding quota. From `RESERVED` through states awaiting handover confirmation, the quantity still occupies `F`. When transitioning to `HANDED_OVER`, that quantity moves once from `F` to `H`.

The diagram simplifies some error, failed-delivery, and cancellation-request states. For goods currently in `PICKING`, a cancellation request may need to wait for warehouse stop confirmation before becoming `CANCELLED`. Quota must not be released just because the customer clicked cancel.

`DISPATCH_UNCERTAIN` is critical: timeouts or network errors can occur after a partner has already received the command. An unknown response is not evidence to revert to `RESERVED`, release quantity, or schedule another shipment.

### 5.1. Order-level status is an aggregated result

Statuses such as these can be displayed:

- Not yet started: no handed-over quantity and no active allocations.
- In progress: active allocations exist, no handed-over quantity yet.
- Partially fulfilled: handed-over quantity exists, while unprocessed or in-progress quantity remains.
- Fully processed: all ordered units are cancelled or recorded as handed over; both `F` and `U` are zero.

"Fully processed" does not mean all goods were received by the customer or financial obligations are settled. A fully cancelled order should also not display as successfully delivered. Keep fulfillment, delivery, payment, and refund statuses separate rather than cramming them into a single `completed` flag.

## 6. Object-level authorization and authoritative data sources

Sample authorization matrix:

| Principal | Permissions that may be granted | What must still be checked |
| --- | --- | --- |
| Order-owning customer | View order shipments, request cancellation of eligible portion | Current ownership, state, and cancellable quantity scope |
| Warehouse staff | Claim work, pick, pack in assigned warehouse | Tenant, warehouse, assignment, command type, and limits |
| Orchestration service | Create allocations per policy | Trusted command source, remaining quantity, stock, and payment terms |
| Carrier integration | Report events for mapped shipments | Integration identity, shipment ID, event semantics, and current state |
| Support staff | Request exceptions per policy | Specific permission, reason, exception scope, and approval if needed |

Role is only part of the decision. `WAREHOUSE_STAFF` does not automatically grant permission to operate across every warehouse; `CUSTOMER` does not automatically grant access to every order.

The server must load and cross-verify these relationships:

```text
verified actor's tenant
    -> order within that tenant
        -> order line actually belonging to order
            -> allocation belonging to line and permitted warehouse
                -> shipment containing that exact allocation
```

`tenantId`, `warehouseId`, `orderLineId`, and `shipmentId` in requests can all be tampered with. Do not load a line by ID alone and trust it belongs to the order in the URL. These relationships should be backed by foreign keys or equivalent data-model constraints.

The client can request quantities, but must not supply conclusions like `fulfilled=true`, `handedOverQty`, refundable amounts, or remaining balances. Those values derive from authoritative data and valid business commands.

## 7. Minimal data model

```text
order_lines
  tenant_id, order_id, id
  sku_id, variant_id, unit
  ordered_qty
  cancelled_qty
  fulfillment_committed_qty
  handed_over_qty
  terms_version
  version

fulfillment_allocations
  tenant_id, id, order_id, order_line_id
  warehouse_id
  quantity
  handed_over_qty
  released_qty
  state
  terms_version
  version

shipments
  tenant_id, id, warehouse_id
  dispatch_operation_id
  state
  carrier_reference
  version

shipment_lines
  tenant_id, shipment_id, allocation_id
  quantity

inventory_reservations
  tenant_id, warehouse_id, sku_id, allocation_id
  quantity, state

fulfillment_events
  event_id, tenant_id, allocation_id
  event_type, quantity, actor_id, occurred_at, recorded_at

command_idempotency
  tenant_id, actor_id, command_type, idempotency_key
  request_fingerprint, result_reference

outbox_events
  event_id, aggregate_id, event_type, payload, published_at

integration_inbox
  tenant_id, provider_id, external_event_id
  received_at, processing_result
```

This model illustrates relationships and control points, not a complete schema. If an allocation can be partially handed over or released, enforce `handed_over_qty + released_qty <= quantity`; if unsupported, split into distinctly identified slices before execution.

Choose a clear source of truth for quantities. You can use an event ledger as truth with counters as derived data, or update counters alongside events in a transaction. Do not let endpoints pick whichever source is convenient and produce conflicting conclusions.

Useful data constraints include:

- Non-negative quantities; sum of cancelled, committed, and handed-over quantities cannot exceed ordered quantity.
- Same-tenant relationship across order, line, allocation, and shipment.
- Unique keys for a single handover operation and for idempotency scopes.
- Prevent binding the same allocation slice to multiple active shipments contrary to the chosen model.
- Valid status types and mandatory evidence fields for terminal states.

Aggregate sum constraints across multiple records typically require transactions, locks, or equivalent coordination; a `CHECK` constraint on an individual allocation does not protect the order line's total.

## 8. Creating allocations inside a transaction

### 8.1. Why check-then-write can fail

Suppose an order line has `U = 4` remaining:

```text
T1 reads U = 4, wants to commit 3
T2 reads U = 4, wants to commit 3
T1 sees 3 <= 4, creates allocation A
T2 sees 3 <= 4, creates allocation B
New committed total = 6, exceeding remaining quantity
```

Adding UI checks or an extra read does not resolve the contention point. The authorization decision and quota reservation must be serialized.

### 8.2. Normalize the entire command before holding quantities

A payload like this can bypass per-element checks:

```json
{
  "lines": [
    {"orderLineId": "line-A", "quantity": 4},
    {"orderLineId": "line-A", "quantity": 4}
  ]
}
```

If line A only has five left, each individual element looks valid while the sum of eight is invalid. Pick an explicit contract: reject duplicate lines, or merge by line and unit of measure with overflow-checked addition before checking quota. The idempotency fingerprint must also be based on that normalized command.

### 8.3. Illustrative processing flow in Java

This is pseudocode describing business decisions, not a complete Java implementation. The example assumes order quota and inventory holds are managed in the same transactional database.

```java
AllocationReceipt allocate(Principal principal, AllocateCommand command) {
    Actor actor = authenticatedActor(principal);
    NormalizedCommand cmd = normalizeAndValidate(command);

    return transaction.run(() -> {
        Replay replay = idempotency.claimOrReplay(
            actor.tenantId(), actor.id(), "ALLOCATE_FULFILLMENT",
            cmd.idempotencyKey(), fingerprint(cmd)
        );
        if (replay.isCompleted()) {
            return replay.minimalReceipt();
        }

        Order order = orders.lock(actor.tenantId(), cmd.orderId());
        requireCanAllocate(actor, order);
        requireOrderAllowsFulfillment(order);
        requirePaymentPolicySatisfied(order);

        // All related flows use the same lock acquisition order.
        List<OrderLine> lines = orderLines.lockSorted(
            actor.tenantId(), order.id(), cmd.lineIds()
        );
        requireExactLineMembership(lines, cmd);
        requireWarehouseScope(actor, cmd.warehouseId());
        requireUnchangedTerms(lines, cmd.expectedTermsVersions());

        inventory.lockRequestedStockSorted(cmd.warehouseId(), lines);

        for (RequestedLine requested : cmd.lines()) {
            OrderLine line = findMatchingLine(lines, requested.lineId());
            long q = requested.quantity();
            requirePositiveAndWithinLimit(q, line.uncommittedQuantity());
            inventory.requireReservable(cmd.warehouseId(), line.sku(), q);
        }

        for (RequestedLine requested : cmd.lines()) {
            OrderLine line = findMatchingLine(lines, requested.lineId());
            Allocation allocation = allocations.createReserved(line, requested);
            line.commitForFulfillment(requested.quantity());
            inventory.reserve(allocation);
            audit.append(allocationCreated(actor, allocation));
            outbox.append(allocationReadyForWarehouse(allocation));
        }

        AllocationReceipt receipt = receiptOfCreatedAllocations();
        idempotency.complete(receipt);
        return receipt;
    });
}
```

Key properties of this flow:

1. All requested lines must actually belong to the authorized order; missing or extra lines are errors, never silently ignored.
2. If one line lacks quota or warehouse lacks stock, the example rolls back the entire command. If the product allows partial acceptance of a request, the contract must explicitly report accepted quantities per line and preserve invariants for the accepted portion.
3. Order-quota hold, allocation creation, stock reservation, audit, and outbox commit or roll back together.
4. Once lock acquisition succeeds, check current data. Do not use balances or permissions read before the transaction to perform writes.
5. Only dispatch commands to the warehouse after state has committed; never let the warehouse execute an allocation that ends up rolling back.

If using an external inventory system, do not assume both sides share a transaction. You can pre-claim order quota in a reservation-pending state, emit the request via outbox, and then confirm or compensate. While the reservation outcome is unknown, the quantity must continue occupying quota to prevent duplicate allocations. Release occurs only when it is certain the workflow can safely cancel.

### 8.4. Conditional update as an alternative

Idea for claiming quota on a single line:

```sql
UPDATE order_lines
SET fulfillment_committed_qty = fulfillment_committed_qty + :quantity,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND id = :order_line_id
  AND version = :expected_version
  AND :quantity > 0
  AND ordered_qty - cancelled_qty
      - fulfillment_committed_qty - handed_over_qty >= :quantity;
```

You must check that affected row count equals one. Zero rows updated can mean data changed or quota ran out; do not treat it as success and proceed to send warehouse commands.

The SQL above is just one part of a transaction. It does not check actor authorization, order state, payment, warehouse, inventory, shipment relationships, or idempotency on its own. With multiple lines, ensure all updated parts roll back if one line fails conditions, unless the business contract explicitly allows partial outcomes.

All cancellation, quantity-edit, and handover flows must participate in the same locking or conditional-update protocol. One safe flow cannot rescue another flow that overwrites quantities directly.

## 9. Handover and cancellation must contend for the same execution right

### 9.1. Confirming handover once

A handover confirmation command must identify the exact shipment, allocation, and quantity not yet handed over. Inside the transaction:

1. Authenticate the principal or integration authorized to confirm this step.
2. Lock data in consistent order and verify current state.
3. Verify the confirmed quantity does not exceed the allocation's remaining hand-overable portion.
4. Move quantity from `F` to `H`, update state, and record the handover operation identifier.
5. Update inventory hold or stock deduction per inventory model, ensuring the same stock is not consumed twice.
6. Write audit and outbox; commit.

Creating a label, printing a slip, or scanning a parcel is evidence of those respective steps, not automatically proof the partner received the goods. If confirmation by multiple parties is needed, the state machine must represent those steps.

### 9.2. Cancelling uncommitted vs. warehouse-committed goods are different commands

If `U = 2` remains, the system may allow cancelling up to two uncommitted units per policy. However, cancelling three units residing in `F` requires stopping the specific allocations, not merely adding three to `C`.

For allocations already picked or packed, the cancellation flow must ensure an authoritative person or system confirms stopping and recovering the goods. Waiting for confirmation must not return that quantity to `U` for another task to ship.

Race example:

```text
Command A: confirm handover allocation X, q = 3
Command B: cancel allocation X, q = 3

If A wins:
  q moves F -> H; B cannot cancel it as unshipped goods.
If B wins and has safely stopped goods:
  q moves F -> C; A cannot hand over a cancelled allocation.
```

This is a system decision point, yet operational warehouse protocols are also required. If the warehouse can physically hand over goods outside the system before reading a cancellation decision, database locks cannot pull back physical goods. Scanning workflows, handover confirmations, and dispatch authority must make quantity decisions effective in practice.

### 9.3. Cancelling all remaining quantity

"Cancel remaining" must be calculated from current state under synchronization. Do not use quantities the client saw minutes earlier. If part of the line is awaiting handover reconciliation, the response should distinguish what was cancelled, what is pending, and what has moved to the return flow.

An order can end with `O = C + H` and `F = U = 0`. That is a valid outcome of shipping partially and cancelling the rest; do not overwrite `O` to equal `H` and erase cancelled quantity history.

## 10. Command-based APIs and idempotency

An allocation-creation API might accept:

```http
POST /orders/{orderId}/fulfillment-allocations
Idempotency-Key: allocate-example
Content-Type: application/json

{
  "warehouseId": "warehouse-A",
  "lines": [
    {"orderLineId": "line-1", "quantity": 2, "expectedTermsVersion": 3}
  ]
}
```

Subsequent steps use dedicated commands such as claiming work, packing, requesting cancellation, or confirming handover. Avoid a generic endpoint allowing clients to arbitrarily PATCH any status and counter.

An illustrative idempotency scope:

```text
(tenant_id, actor_id, command_type, idempotency_key)
```

The command fingerprint must include order, warehouse, normalized lines, quantities, and other meaningful conditions. Do not use `orderId` alone, because an order can legitimately have multiple distinct shipments.

| Case | Required outcome |
| --- | --- |
| Same key, same principal, same committed content | Return the original command receipt |
| Same key but changed quantity or warehouse | Reject due to different command payload |
| Two concurrent requests with same key | Unique constraint or equivalent reservation blocks parallel execution |
| New key trying to re-ship already handed-over portion | Quantity invariants and state still block |
| Failure before commit | No allocation, stock hold, or partial success left behind |
| Committed but response lost | Retry does not create a new allocation |

Idempotency does not automatically grant the actor permission to view all historical result details. Receipts should be minimal; APIs fetching fresh data continue checking current authorization. Key retention also cannot be the sole defense against duplicate shipping: durable states and quotas must continue protecting after keys expire.

### 10.1. Outbound commands need stable operation identifiers

When calling a partner to create a shipment, use a stable `dispatch_operation_id` for that exact intended handover. Retrying the same operation should keep the same identifier supported by the partner, rather than generating a new ID on every retry.

Outbox ensures dispatch intent is not lost after commit, but does not guarantee external side effects occur only once. If the partner supports deduplication keys, use them; if not, query, reconciliation, or operational intervention is required. Do not automatically create a new shipment before determining whether the old one exists.

## 11. Duplicate, out-of-order, and uncertain callbacks

A callback ingestion flow should separate three questions:

1. Did the message come from a trusted integration?
2. Does the message map to the exact tenant, shipment, and shipping operation?
3. Is this event valid given the current state and quantities?

Verifying a signature or call channel only answers the first question. An authentic callback can still repeat, arrive late, or carry a shipment code mis-mapped in the system.

Use an inbox with an identifier like `(tenant_id, provider_id, external_event_id)` to detect already-processed events. Marking the inbox and applying business updates must be consistent; do not mark success first and lose the quantity update if the process crashes.

Deduplicating by event ID is insufficient if the partner emits two different event IDs for the same transition. The state machine and handover operation identifier must block a second increment to `H`. Terminal states must not revert to in-progress just because a stale event arrives later.

If a `DELIVERED` event arrives before handover evidence required by the model, you can store it pending or trigger reconciliation. Do not automatically increment quantities across intermediate states to "catch up" the sequence. Inferring missing steps is only permissible when the integration contract and business evidence explicitly define it.

A reconciliation job should detect:

- Allocations holding quota without corresponding warehouse work or events.
- Shipments created externally while local state still awaits confirmation.
- Sum of allocation quantities mismatching order-line counters.
- Physical goods handed over with missing recorded transactions.
- Pending cancellation requests while the carrier has already received the goods.

Reconciliation must create substantiated, traceable adjustments. Do not blindly decrement `H`, reset counters, or release quantities just to make tables match.

## 12. Pricing, payment, and refunds across multiple shipments

### 12.1. Do not recalculate finalized prices per shipment

Suppose an order line has three items at 100,000 VND each, with a line discount of 30,000 VND. The discounted goods value is 270,000 VND, equivalent to 90,000 VND per unit in this evenly divisible example. Order-level shipping fee is 30,000 VND, charged once on the first shipment by policy.

| Batch | Quantity | Allocated goods value | Allocated shipping fee | Total |
| --- | --- | --- | --- | --- |
| Batch one | 2 | 180,000 | 30,000 | 210,000 |
| Batch two | 1 | 90,000 | 0 | 90,000 |
| Total | 3 | 270,000 | 30,000 | 300,000 |

Do not re-apply the 30,000 VND discount or charge the full shipping fee again on every shipment. Value allocation must be persisted and reconciled so the sum equals the order's finalized value per policy.

If division leaves a remainder, use the smallest currency unit and a deterministic remainder-allocation rule; do not use binary floats to sum money. Subsequent shipments must use the persisted allocation results, avoiding each service rounding independently.

### 12.2. Payment conditions are also a shared invariant

Policy may be full prepayment, per-shipment capture, or cash on delivery. Each model has different conditions; do not assume every order must be fully captured before creating allocations.

If the system releases shipments against captured funds, two concurrent shipments must not use the same available funds as coverage. Track value already committed to pending shipments alongside fulfilled value, or use an equivalent consistently guarded authorization decision.

Capturing funds at a provider, granting shipping rights locally, and physically delivering goods are separate steps. A capture timeout must not automatically be treated as uncaptured to trigger a new capture operation.

### 12.3. Cancellations, returns, and refunds have separate quota ledgers

Cancellable quantity does not equal refundable money. Refund decisions must account for allocated goods value, captured amount, fee policies, completed refunds, and in-progress refunds.

A guarding principle for the eligible monetary scope:

```text
refund_completed + refund_in_progress + refund_requested_now
    <= refundable_captured_amount
```

`refundable_captured_amount` must be computed from valid transactions and business terms, never taken from the client or current catalog price. Concurrent refund requests must contend over the same monetary limit. If a refund definitively fails, held quota is released per workflow; timeouts with unknown outcomes still require reconciliation.

Refund destination must not change arbitrarily just because the order shipped partially. Permission to request a refund, permission to approve, and refund destination are distinct decisions requiring control.

## 13. Relevant changes can invalidate old plans

Between reservation and handover, a user or another job might change the address, cancel a line, alter delivery options, lock the account, or place an order hold.

Choose a specific policy for each change type:

- Lock out edits once fulfillment is committed, or require stopping and replanning.
- Increment `terms_version` when critical conditions change and force allocations to check the version before irreversible steps.
- Store the approved address version for the shipment; do not let an old job ship to a superseded address without an explicit decision.
- Check order-hold status and execution permissions at the time sensitive steps are issued, not only at allocation creation.

A background task whose payload was valid yesterday may no longer be executable today. On execution, load authoritative data and verify current versions and state. If conditions no longer match, stop or route to exception handling instead of overwriting with stale state.

## 14. Audit and monitoring for investigation

A business event may record:

```json
{
  "eventType": "FULFILLMENT_HANDOVER_RECORDED",
  "eventId": "event-example",
  "tenantId": "tenant-T",
  "orderId": "order-example",
  "orderLineId": "line-1",
  "allocationId": "allocation-1",
  "shipmentId": "shipment-1",
  "warehouseId": "warehouse-A",
  "quantity": 2,
  "actorId": "warehouse-service",
  "dispatchOperationId": "dispatch-1",
  "sourceEvidenceReference": "evidence-example",
  "correlationId": "correlation-example"
}
```

Include event declared time, system recorded time, data versions, and exception basis if any. Distinguish partner event time from receipt time to investigate late callbacks.

Do not log integration tokens, cookies, or unnecessary personal data into audit logs. Evidence should be protected and only referenced in events if its content is sensitive.

Signals to monitor include rejections due to over-quantity, cross-tenant requests, reused keys with differing payloads, unusually split shipments, prolonged uncertain handover states, and discrepancies between warehouse and order ledgers. Alerts help detect anomalies; blocking or approving exceptions still requires explicit policy.

## 15. Logic-attack scenario testing

Tests must verify durable state in order lines, allocations, inventory, and events. Checking only HTTP 200 or 409 does not prove invariants hold.

| Group | Scenario | Outcome to prove |
| --- | --- | --- |
| Standard flow | Order five, ship two then ship three | Total `H` equals five; no remaining `F`, `U`; no duplicate records |
| Cancel remaining | Order five, hand over two, cancel three uncommitted | `H = 2`, `C = 3`; not falsely marked as five delivered |
| Over-quantity | Three remain, request four | No allocation or partial stock hold created |
| Duplicate lines | Same line appears twice, sum exceeds remaining | Command rejected post-normalization or per anti-duplication rule |
| Abnormal values | Negative, zero, decimal, or overflow-inducing quantities | Blocked before claiming quota |
| Invalid relation | Line belongs to another order even though actor owns URL order | Quota not committed, out-of-scope data not leaked |
| Wrong warehouse | Staff from warehouse A requests action in warehouse B | No out-of-scope effect |
| Tamper protected fields | Send price, `handedOverQty`, or state to allocation API | Cannot alter authoritative data |
| Double commit | Four remain, two transactions each request three | At most one request commits fully |
| Two lines sharing stock | Two orders contend for finite stock of same SKU | Stock never reserved or shipped beyond chosen model |
| Multi-line | One line valid, one line lacks stock | Outcome matches contract; no orphaned allocations left behind |
| Ship and cancel | Two transactions act on same allocation | Quantity leaves `F` once per valid winning branch |
| Cancel during picking | Customer requests cancel while warehouse is picking | Not released before safely stopping and recovering goods |
| Partner timeout | Shipment created but response lost | No new shipment created or quantity released before reconciliation |
| Resend same key | Client loses post-commit response and retries | Same receipt; no new allocation, stock hold, or outbox |
| Swap payload same key | Keep key but change quantity or warehouse | Rejected due to fingerprint mismatch |
| New key | Resend handover with new key | State machine and operation ID block incrementing `H` again |
| Duplicate callback | Same event ID arrives multiple times | Only one business effect |
| Different-ID callback | Two event IDs report the same handover | Quantity not incremented twice |
| Out of order | `DELIVERED` arrives before mandatory step | Held pending or reconciled per contract, not skipping steps |
| Transaction failure | Failure after incrementing `F` but before reserving stock | Full rollback per single-transaction model |
| Return | Handed over five, return two | `H` does not auto-decrement; does not grant shipping right for two more |
| Concurrent refunds | Two requests share one monetary limit | Never exceeds refundable value, including in-progress amounts |
| Multi-batch split | Order split into multiple shipments | Total price, promotions, and fees allocated per policy |
| Stale task | Address, version, or hold status changed | Sensitive step cannot execute with unauthorized stale data |

For concurrency tests, use controlled synchronization points so both transactions collide at the contention spot. Do not just fire two requests and hope the OS schedules the exact race.

Property checks can run across valid and invalid command sequences: after each committed step, `C + F + H <= O`, all quantities non-negative, each handover counted once, and allocation ledger matches counters. With external systems, also test unknown-outcome states and reconciliation; do not mock every timeout as guaranteed failure.

## 16. Practice exercise

A service currently has this logic:

```java
void fulfill(String orderId, String lineId, int quantity) {
    requireWarehouseRole();
    OrderLine line = lines.find(lineId);
    if (quantity <= line.orderedQty() - line.shippedQty()) {
        carrier.createShipment(orderId, line.sku(), quantity);
        line.setShippedQty(line.shippedQty() + quantity);
        lines.save(line);
    }
}
```

Analyze:

1. Which object and warehouse is authorization checked on? Is `lineId` guaranteed to belong to `orderId`?
2. Which quantity buckets does the remaining-quantity formula miss? How can negative values or duplicate lines affect it?
3. How many shipments can two requests reading stale data simultaneously create?
4. If `createShipment` succeeds but `save` fails, what state is left behind? What will a retry do?
5. Is creating a shipment sufficient basis to increment handed-over quantity?
6. Which decision point must cancellation, refunds, and callbacks coordinate with?

A remediation plan must specify quantity invariants, identified allocations, relational authorization, transaction boundaries, external operation identifiers, idempotency, outbox or equivalent dispatch mechanisms, and reconciliation states. Then use the "four remain, two requests ask for three" scenario to demonstrate the system does not commit a total of six.

## 17. Key takeaways

- Fulfillment quantity decisions must account for cancelled, currently committed, and handed-over amounts per order line.
- Inventory holds and order-quota holds are two distinct controls; both must remain consistent under concurrent requests.
- Creating a label, carrier handover, delivery to recipient, return, and refund are events with distinct meanings.
- Cancellation releases quantity only once the execution workflow has safely stopped; uncertain external outcomes must be retained for reconciliation.
- Idempotency protects retries, while state machines and durable quotas also protect against requests using new keys or callbacks with different IDs.
- Prices, promotions, fees, and refunds need separate allocation ledgers and limits so splitting shipments does not create unauthorized entitlements.
