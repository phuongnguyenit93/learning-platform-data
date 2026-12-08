# Inventory movement audit

A system can authenticate users accurately and still be abused if it lets stock be shipped twice for one order, reserves stock from another warehouse, or directly edits balances without leaving any basis. Inventory movement auditing answers: **How did inventory change, by which business operation, who performed it, and was that change valid?**

In the **Inventory Rules** chapter, this topic connects inventory rules with object-level permissions, state machines, transactions, and idempotency. It is part of business logic security: protecting how goods change and preserving system accountability, rather than merely logging HTTP requests.

After this lesson, you can:

- Identify invariants to maintain between inventory balances and the movement ledger.
- Design movement records sufficient to trace a business operation without trusting client-declared data.
- Place balance updates, movement writes, and duplicate prevention inside the same transaction boundary.
- Verify permissions, states, approvals, and reversal conditions before changing inventory.
- Reconcile and build test cases for inventory logic abuse.

## 1. Distinguishing balances, the movement ledger, and technical logs

**Inventory balances** show the current state of an inventory object. The **movement ledger** records accepted business changes. **Technical logs** assist troubleshooting execution errors, such as an API call made, a query timing out, or a consumer failing to process.

| Component | Key question | Example |
| --- | --- | --- |
| Balance | How much stock currently exists and how much is held? | SKU-A in warehouse W1: 12 on hand, 7 reserved |
| Movement ledger | Which changes produced the current balance? | Reserved 4 more units for order O-C |
| Approval trail | Who authorized a special change? | Manager approved 2-unit shortage adjustment |
| Technical log | How was the request executed? | Request timed out after database committed |

A log line `POST /inventory/adjust returned 200` does not prove the adjustment quantity, before/after balances, supporting basis, or approval authority. Conversely, a rejected request must never appear as a successful inventory movement.

Failed attempts can be recorded in a separate security event stream. That stream must clearly distinguish `DENIED`, `FAILED`, and `COMMITTED`; failed events must never enter inventory summation math.

## 2. Fixing the inventory model before designing auditing

### 2.1. Object keys and units of measure

In this lesson's example, an inventory object is identified by:

```text
InventoryKey = (tenant_id, warehouse_id, sku_id)
```

If business rules manage by lot, expiration date, owner, quality status, or serial number, those dimensions must appear in the key model or corresponding allocation model. Never pool quarantined stock into sellable stock simply because they share a SKU.

Calculations below use integers in base units. If products are measured by weight or volume, use exact decimal numeric types and consistent rounding rules. Never use binary floating-point numbers to decide stock sufficiency.

### 2.2. Three quantities to distinguish

For each `InventoryKey`, let:

```text
H = on_hand       // quantity currently managed in this inventory bucket
R = reserved      // portion held for active commitments
A = available     // portion still allocatable

A = H - R
H >= 0
R >= 0
R <= H
```

This is the illustrative model's policy: reserve only existing stock and disallow negative inventory. Systems permitting backorders must model unfulfilled demand separately; never drop the `R <= H` check while still treating `available` as immediately shippable stock.

Here `on_hand` is the quantity belonging to the bucket under consideration. Goods in transit between two warehouses are modeled separately in the warehouse transfer section.

### 2.3. Not every movement changes physical goods

| Business operation | Delta H | Delta R | Delta A | Typical condition |
| --- | ---: | ---: | ---: | --- |
| Receiving `RECEIPT` | `+q` | 0 | `+q` | Valid receipt basis and not yet recorded |
| Reserve `RESERVE` | 0 | `+q` | `-q` | Valid order, sufficient allocatable stock |
| Release `RELEASE` | 0 | `-q` | `+q` | Valid active reservation, not fully released or shipped |
| Issue reserved `ISSUE_RESERVED` | `-q` | `-q` | 0 | Matching allocation, authorized for shipment |
| Upward adjustment `ADJUST_UP` | `+q` | 0 | `+q` | Proper authority and supporting basis |
| Downward adjustment `ADJUST_DOWN` | `-q` | 0 | `-q` | Does not violate reserved portion; approved if needed |

The table assumes `q > 0`. APIs should accept a positive quantity alongside an operation type, and let the server derive the delta sign. Never let callers pass `q = -5` to turn a shipment into a receipt.

Releasing a hold does not increase `on_hand`. Issuing reserved goods must reduce both `on_hand` and `reserved`; reducing only one corrupts allocatable quantities or leaves unbacked reservations.

## 3. Invariants the movement ledger must protect

### 3.1. Balances equal the sum of accepted movements

If the ledger starts from an empty state with an opening entry for initial stock:

```text
current H = SUM(delta_on_hand)
current R = SUM(delta_reserved)
```

When reconciling from a checkpoint at version `v0`:

```text
H(v) = H(v0) + SUM(delta_on_hand of entries with v0 < version <= v)
R(v) = R(v0) + SUM(delta_reserved of entries with v0 < version <= v)
```

Checkpoints must bind to a specific ledger position and be created consistently with balances. A client-sent timestamp is not a reliable reconciliation boundary: transactions can arrive late, clocks can skew across machines, and multiple entries can share the same timestamp.

### 3.2. Each entry must chain onto the prior state

For each inventory object:

```text
after_on_hand  = before_on_hand  + delta_on_hand
after_reserved = before_reserved + delta_reserved

before of next entry = after of previous entry
balance_version of next entry = previous balance_version + 1
```

In the illustrative design, version belongs to **each inventory key**, starts at 0, and increments in the same transaction updating the balance. Each operation creates at most one aggregated entry per key it touches. Thus, a unique constraint can be placed on:

```text
(tenant_id, warehouse_id, sku_id, balance_version)
```

Do not use a system-wide sequence to infer that each warehouse must have a gapless version sequence. Also do not use sequences allocated outside transactions as proof that a gap corresponds to a deleted entry: some sequence mechanisms consume values even when transactions roll back.

`before` and `after` fields aid investigation, yet are also software-written data. They must be generated from locked balances and checked against deltas; merely having those columns does not guarantee data accuracy.

### 3.3. Each business effect is applied only once

Distinguish two types of duplicates:

- **Duplicate request:** client resends the same command after a timeout. Idempotency keys return the already-committed result.
- **Duplicate business effect:** client rotates the idempotency key and requests shipping the same portion of the same document again. The system must still detect this via business effect identifiers and document state.

A new `idempotency_key` grants no right to ship extra goods. For partial-shipment workflows, effect identifiers can be based on the shipment document, document line, validly authorized issue sequence, and effect type. Do not place uniqueness solely on the order ID if orders allow multiple shipments; also never trust an arbitrary client-generated issue sequence ID.

Beyond individual effect uniqueness, total held, shipped, released, or returned quantities must stay within the business object's remaining permitted amount. This is a state and cumulative-quantity check that cannot be replaced solely by a unique constraint.

### 3.4. Invariants must be checked within the same consistency boundary

Two requests both reading `available = 5` and each reserving 4 will oversell if they decide on stale data.

Row locking or conditional updates with affected-row-count checks can be used. Stock sufficiency checks, balance updates, reservation updates, and entry writes must all participate in that same concurrency mechanism. Checking only before opening a transaction is insufficient.

## 4. Designing traceable movement records

Separate the **operation** representing a business action from the **movement entry** representing the effect on one inventory key. A warehouse transfer can be one operation producing multiple related entries.

### 4.1. Operation-level data

| Group | Suggested fields | Meaning |
| --- | --- | --- |
| Identity | `tenant_id`, `operation_id`, `operation_type` | Identifies scope and business action |
| Deduplication | `caller_id`, `idempotency_key`, `request_fingerprint` | Binds one key to exact request content |
| Basis | `source_type`, `source_id`, `source_line_id`, `effect_key` | Links to specific business effect |
| Actors | `initiated_by`, `executed_by` | Distinguishes initiator from executing service |
| Decision | `reason_code`, `approval_id`, `policy_version` when needed | Explains why the change was accepted |
| Tracing | `correlation_id`, `causation_id` | Links processing flow and direct cause |
| Outcome | `completed_at`, `result` | Stores business result for replay |

`policy_version` helps when the system needs to explain which ruleset governed a decision. There is no need to embed full configurations or sensitive data into every record.

Idempotency uniqueness scopes must be explicitly defined, for example:

```text
UNIQUE (tenant_id, caller_id, idempotency_key)
UNIQUE (tenant_id, effect_key)
```

The second scope fits only when `effect_key` accurately describes one unique effect. Fingerprints are computed by the server from normalized business content: action type, warehouse, SKU, quantity, basis, and outcome-affecting parameters. Never arbitrarily hash raw JSON strings where field order or number formatting decides whether two requests match.

### 4.2. Entry-level data

| Field | Requirement |
| --- | --- |
| `movement_id`, `operation_id` | Entry identifier and link to the operation that created it |
| Full inventory key | Always includes tenant and necessary management dimensions |
| `movement_type` | Change type from a server-controlled catalog |
| `delta_on_hand`, `delta_reserved` | Signed change amounts computed by operation type |
| `before_on_hand`, `after_on_hand` | Stock state before and after |
| `before_reserved`, `after_reserved` | Held stock state before and after |
| `balance_version` | Mutation sequence of that exact inventory object |
| `recorded_at` | Server/database recording timestamp |
| `effective_at` if needed | Business effective date, distinct from recording time |
| `reversal_of` if applicable | Links original entry when offsetting |

If storing `effective_at` to handle late documents, never insert versions retroactively into the middle of committed history. Reporting rules by effective date must stay separate from recording order and must specify how closed periods are handled.

Foreign keys involving `tenant_id` must ensure an entry of tenant A cannot link to an operation or document of tenant B. Object-level permissions still need checking; foreign keys do not replace authorization.

### 4.3. What data must never be taken verbatim from clients?

Clients may submit business intent, such as requesting to reserve 4 items for an order line. The server must determine or verify:

- Tenant, acting user, and permissions on warehouse, SKU, and order.
- Document state and remaining permitted quantity.
- Deltas, before/after balances, and new version.
- Valid approval evidence matching content and target object.
- Effect identifier and relationship to reservation or allocation.

Fields such as `approved: true`, `actor_id: admin`, or `before_on_hand: 100` in a request are not trustworthy evidence.

## 5. Writing balances and movements in the same transaction

### 5.1. Illustrative reservation flow

The snippet below is **pseudocode**, emphasizing decision order and transaction boundaries, not runnable Java APIs.

```text
reserve(authenticatedContext, command):
    principal = authenticate(authenticatedContext)
    validatePositiveQuantityAndBounds(command.quantity)
    scope = resolveAuthorizedTenantAndCaller(principal)
    authorizeObjects(principal, command.order, command.warehouse, command.sku)
    fingerprint = canonicalBusinessFingerprint(scope, command)

    result = transaction:
        claim = claimIdempotency(scope, command.key, fingerprint)

        if claim.alreadyCommitted:
            require claim.fingerprint == fingerprint
            require principal may access this operation and its result
            return claim.savedResult

        orderLine = lockOrderLine(command.orderLine)
        reservation = lockOrCreateReservationFor(orderLine, command.inventoryKey)
        balance = lockInventoryBalance(command.inventoryKey)

        require orderLine allows reservation
        require quantity <= orderLine.remainingReservableQuantity
        require balance.onHand - balance.reserved >= quantity
        require related objects belong to scope.tenant

        effect = claimAuthorizedBusinessEffect(orderLine, command)
        require effect has not already been applied

        before = snapshot(balance)
        balance.reserved += quantity
        balance.version += 1
        reservation.remainingQuantity += quantity

        appendMovement(
            type = RESERVE,
            deltaOnHand = 0,
            deltaReserved = quantity,
            before = before,
            after = balance,
            version = balance.version,
            actor = principal,
            effect = effect
        )

        result = buildBusinessResult(effect, balance.version)
        completeOperationWithSavedResult(result)
        appendOutboxEventIfNeeded(effect, balance.version)

    return result after successful commit
```

Creating a non-existent reservation requires unique keys and proper contention handling. Across multiple order lines or inventory keys, all related flows must use the same lock order to reduce deadlock risk.

State conditions that can change concurrently, such as order cancellation or edits to reservable quantities, must be protected by the same lock/version mechanism. If permissions or approvals can be revoked during processing and business rules require immediate revocation effect, the design must also include a consistent check point for that change.

### 5.2. What must roll back together?

If writing the entry fails, the transaction must roll back the balance, reservation, deduplication markers, and corresponding outbox. If the transaction rolls back, never return a result indicating the reservation succeeded.

Conversely, if commit succeeds but the response is lost, retries must return the saved result. Never automatically create a release operation merely because the HTTP layer timed out: timeouts do not tell whether the database committed.

Database unique constraints arbitrate two concurrent requests sharing a key. `claimIdempotency` must properly handle transactions and the chosen database's conflict mechanism. Never catch a unique violation and keep using a transaction already marked aborted by the database.

If the same key has a different fingerprint, return a conflict error per API contract; never treat it as a valid retry. If a different key is used for the same effect, `effect_key` checks and business state must still block double application. Whether to return the old result or a conflict in that case must be standardized in the business contract.

Never hold database locks while calling a slow external service. If approval from another service is needed, store a pending state and apply the movement only after receiving a valid decision bound to the exact content requiring approval.

### 5.3. Role of data constraints

At the database level, constraints matching the model should exist:

```text
CHECK on_hand >= 0
CHECK reserved >= 0
CHECK reserved <= on_hand
UNIQUE inventory_key + balance_version in movement
UNIQUE idempotency_scope + idempotency_key
UNIQUE tenant_id + effect_key
FOREIGN KEY movement -> operation within same tenant
```

These lines describe constraint concepts, not complete DDL. Multi-row rules, such as active reservations summing to `reserved`, still require transactions and proper concurrency controls; a `CHECK` on the balance row cannot inspect the whole history or all reservations.

## 6. Reading a concrete movement sequence

Suppose SKU-A at warehouse W1 has a reconciled balance at version 20:

```text
H = 12
R = 3, consisting of O-A holding 2 and O-B holding 1
A = 9
```

Subsequent operations happen sequentially:

| Version | Business operation | Delta H | Delta R | H after | R after | A after |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 21 | Hold 4 for O-C | 0 | `+4` | 12 | 7 | 5 |
| 22 | Issue all 4 held for O-C | `-4` | `-4` | 8 | 3 | 5 |
| 23 | Cancel 1 held for O-B | 0 | `-1` | 8 | 2 | 6 |
| 24 | Approved shortage adjustment of 2 after cycle count | `-2` | 0 | 6 | 2 | 4 |

Points readable from the ledger:

- Version 22 must point to the allocation created for O-C; never arbitrarily decrement another order's reservation.
- O-C is fully issued, so shipping retries must replay or be rejected rather than creating another stock-reducing version.
- Version 23 releases only O-B's remaining hold; re-calling with another key must not release more.
- Version 24 is valid by quantity because 2 units remain after adjustment to back O-A. It still requires proper permissions, basis, and policy approval.

If a downward adjustment of 7 were proposed before version 24, the projected result would be `H = 1`, `R = 2`, violating the invariant. The system must reject it or pass through a defined shortage-resolution and reallocation workflow. Never silently delete reservations to push an adjustment past checks.

## 7. Warehouse transfers: audits must follow the transport model

### 7.1. Instantaneous transfers within the same data system

If the business genuinely treats transfers as instantaneous, moving `q` from A to B creates linked entries:

```text
Warehouse A: delta_on_hand = -q
Warehouse B: delta_on_hand = +q
Sum of operation's delta_on_hand = 0
```

Both entries, both balances, and the transfer document status must commit together. Each warehouse has its own version; do not require the two warehouses' versions to match. Lock objects in a stable order to reduce deadlocks.

The source warehouse must also satisfy allocation conditions. Do not take stock held for other orders to complete a transfer unless accompanied by a valid allocation-transfer workflow.

### 7.2. Transfers with transit time

If goods leave A today and arrive at B tomorrow, an `in_transit` bucket or equivalent object is required:

```text
At dispatch: A decreases by q, in_transit increases by q
At receipt:  in_transit decreases by q, B increases by q

H_A + H_B + in_transit is conserved
unless separate shrinkage or adjustment operations occur
```

Do not enforce `sum of delta(H_A + H_B) = 0` on each individual dispatch or receipt step: the two steps interact differently with goods in transit.

The document may move through states like:

```text
DRAFT -> APPROVED -> DISPATCHED -> RECEIVED
                         |
                         +-> EXCEPTION_RESOLUTION
```

Partial receiving must track dispatched, received, and remaining in-transit quantities. Retrying a receipt event must not add stock a second time. Cancelling an already-dispatched document must pass through return or exception-handling workflows; merely flipping status to `CANCELLED` does not bring goods back to the source warehouse.

If the two warehouses live in separate services/databases, do not assume a local transaction spans both. State models, durable messaging, duplicate prevention, and stage-appropriate compensation steps are needed. Audits must expose pending states so operators can distinguish transit lag from shrinkage.

## 8. Permissions, approvals, and error correction

### 8.1. Checking actions on exact objects

A broad `inventory:write` permission is rarely enough. Decisions must examine at least whether the actor may perform **this action**, on **this warehouse**, in **this tenant**, on **this document**, and in **this state**.

| Illustrative role | Potentially permitted | Conditions or limits |
| --- | --- | --- |
| Warehouse staff | Receive/issue per document | Only assigned warehouses, exact remaining quantity |
| Order service | Reserve/release stock | Matching tenant, order, and reservation |
| Adjustment requester | Create proposal | Requires reason and cycle-count evidence |
| Approver | Approve adjustment within quota | Exact scope and separation-of-duties conditions |
| Auditor | View, reconcile, export reports | Data within granted scope; cannot edit movements |

For adjustments exceeding thresholds, policy may require an approver distinct from the proposer. Approvals must bind to specific content: warehouse, SKU, quantity, direction of change, and reason. Editing quantities after approval must invalidate the old approval or require re-approval per rules.

### 8.2. Never edit history to hide a mistake

Committed movements should remain immutable to normal application flows. If entered mistakenly, create a corrective or offsetting operation linked to the original record, reason, and responsible principal.

Flipping the delta sign is valid only when current business conditions hold. For example, after receiving 10 and shipping 8, you cannot automatically subtract 10 to void the receipt if doing so drives stock negative or impacts allocated goods.

For one-time full offsets, the reversal relationship can be uniquely constrained. For partial offsets, verify that total offset quantities do not exceed the original entry's eligible portion under the same concurrency mechanism. A populated `reversal_of` field does not by itself prove the offset quantity is valid.

Explanatory records must let investigators trace which change corrected which change. Never edit `actor`, `reason`, or `quantity` on an old entry to make history match a desired outcome.

## 9. Protecting integrity and audit availability

### 9.1. Append-only must be an enforced policy

Database permissions should prevent ordinary application accounts from updating or deleting recorded movements. Stored procedures, triggers, table-level privileges, and controlled maintenance procedures can be used depending on architecture. To ensure all balance changes follow standard write paths, restrict direct updates to balance tables as well.

Blocking edits to the movement table alone does not stop another write path from altering balances without creating entries. Reconciliation and write-access controls must reinforce each other.

Application-level append-only controls do not fully protect against compromised database admin or infrastructure accounts. When investigations require higher assurance, replicate audit copies to separate-privilege storage with retention and tamper-resistance policies.

Hash chains help detect some tampering if external trusted anchors or checkpoints exist. If a data modifier can recompute the whole chain and swap checkpoints, an internal hash chain does not prove integrity. Nor does it prove all physical goods movements were entered into the system.

### 9.2. Auditing must not depend on log or message broker success

A gap-prone design:

```text
1. Commit balance to database.
2. Send message containing movement.
3. Consumer writes audit ledger.
```

If the process dies between steps 1 and 2, the balance changed with no durable trail to recover sending. If the consumer writes duplicates, audit reports can double-count.

In this lesson's design, movements are durable data written in the same transaction as balances. If events must be published, write a **transactional outbox** in the same transaction, then let a relay deliver externally.

An outbox does not automatically yield once-only delivery. Consumers need deduplication keys by event ID and must update projections and processed markers in one local transaction. Never use `correlation_id` as a deduplication key because one flow can emit multiple valid events.

Reports reading projections or replicas can lag behind the primary source. Before concluding a movement is missing, verify data boundaries and read lag.

### 9.3. Retain enough detail without widening data leaks

Do not write tokens, credentials, secrets, or entire request bodies into movements. Use reference identifiers and necessary business fields. Standardize `reason_code`, cap note lengths, and treat notes as untrusted data when rendering.

Audit lookup APIs must check tenant, warehouse, and permission scopes. Guessing an `operation_id` or `movement_id` must not grant read access to another entity's history. Export endpoints must enforce the same conditions.

Retention, backup, and recovery policies must preserve links among ledgers, checkpoints, and balances. If older history was archived elsewhere, reconciliation queries must start from verified checkpoints rather than summing partial remaining history against full balances.

## 10. Reconciliation: from detecting drift to investigating root cause

### 10.1. Querying balances against the full ledger

The PostgreSQL-syntax SQL below assumes:

- `inventory_movement` contains complete history from state 0, including opening entries if initial stock existed.
- Each inventory key has exactly one entry per version, versions start at 1, and none are skipped upon commit.
- `inventory_balance.version` starts at 0 and increments alongside its corresponding entry.
- Relevant identifier and balance columns are `NOT NULL`; a new balance row at version 0 is allowed to have no entries yet.

```sql
WITH ledger AS (
    SELECT tenant_id,
           warehouse_id,
           sku_id,
           SUM(delta_on_hand) AS total_on_hand,
           SUM(delta_reserved) AS total_reserved,
           MAX(balance_version) AS last_version,
           COUNT(*) AS entry_count
    FROM inventory_movement
    GROUP BY tenant_id, warehouse_id, sku_id
)
SELECT COALESCE(b.tenant_id, l.tenant_id) AS tenant_id,
       COALESCE(b.warehouse_id, l.warehouse_id) AS warehouse_id,
       COALESCE(b.sku_id, l.sku_id) AS sku_id,
       b.on_hand AS stored_on_hand,
       COALESCE(l.total_on_hand, 0) AS ledger_on_hand,
       b.reserved AS stored_reserved,
       COALESCE(l.total_reserved, 0) AS ledger_reserved,
       b.version AS stored_version,
       COALESCE(l.last_version, 0) AS ledger_version
FROM inventory_balance b
FULL OUTER JOIN ledger l
  ON b.tenant_id = l.tenant_id
 AND b.warehouse_id = l.warehouse_id
 AND b.sku_id = l.sku_id
WHERE b.tenant_id IS NULL
   OR b.on_hand <> COALESCE(l.total_on_hand, 0)
   OR b.reserved <> COALESCE(l.total_reserved, 0)
   OR b.version <> COALESCE(l.last_version, 0)
   OR COALESCE(l.entry_count, 0) <> COALESCE(l.last_version, 0);
```

`FULL OUTER JOIN` also surfaces a key that has movements while missing a balance row. The entry-count check is valid only under the stated gapless-version and uniqueness assumptions. If lots or stock statuses are part of the key, include them in `GROUP BY` and join conditions.

Read balances and ledger at the same consistent snapshot. If reconciling across multiple queries or shards, use appropriate snapshot or checkpoint mechanisms; combining reads from different timestamps creates false drift.

This query detects a class of internal inconsistencies. It does not confirm physical stock exists, cannot check all permissions, and cannot detect someone altering both balance and ledger identically.

### 10.2. Additional reconciliation layers

| Check layer | Example discrepancy |
| --- | --- |
| State chain | `before` does not equal `after` of prior entry |
| Balance and reservations | `reserved = 8` while active reservations sum to 6 |
| Document and effect | Shipment without valid shipment document or exceeding approved quantity |
| Warehouse transfer | Received more than dispatched, or `in_transit` turned negative |
| Approval | Large adjustment missing approval or using approval for a different quantity |
| Physical cycle count | System matches ledger yet warehouse physically lacks stock |

Physical count reconciliation requires cutoff boundaries and handling for in-flight operations. For instance, stock picked from shelves before recording completes can create timing variance; investigate workflows rather than automatically assuming fraud.

When drift occurs, preserve evidence and scope the impact. Depending on severity, freeze related operations for the affected warehouse/SKU, open an approved remediation workflow, and re-reconcile. Never insert an adjustment just to turn reports green before establishing root cause.

### 10.3. Valuable alert signals

Monitor by tenant, warehouse, and operation type:

- Drift between balances and ledger, or between `reserved` and reservations.
- Entries lacking valid basis, anomalous versions, or blocked update/delete attempts.
- Repeated adjustments just below approval thresholds; frequency above a principal's baseline.
- An actor continually rotating keys for the same effect, or frequent fingerprint conflicts.
- Warehouse transfers stuck past expected transit time, growing outbox backlogs, or lagging projections beyond operational thresholds.

Do not treat every retry as an attack: flaky networks produce legitimate retries too. Alerts should carry evidence, commit status, and business context for operators to evaluate.

## 11. Testing logic-abuse scenarios

The scenarios below are for testing in authorized environments. Each case must verify the response, business state, balances, and movement ledger after execution.

| Scenario | Required outcome |
| --- | --- |
| Reserve with 0, negative, or out-of-range quantity | Rejected before changes; no successful movement |
| Two concurrent requests both reserving 4 when 5 remain | Only valid quantity reserved; total `reserved` does not exceed `on_hand` |
| Same key, same payload, sent concurrently or retried after timeout | Only one effect and one entry group committed; replays old result |
| Same key, changed quantity or warehouse | Reports conflict; new payload not applied |
| Rotate key to re-ship same portion of a document | Does not ship more; effect and remaining-quantity checks still hold |
| Change tenant or warehouse in request | Cannot read or modify out-of-scope objects; no replay result leakage |
| Release already-fully-shipped reservation | Does not make `reserved` negative or invent sellable stock |
| Receive goods before transfer document is in allowed state | Rejects transition and does not increment destination balance |
| Edit adjustment quantity after approval | Old approval cannot apply modified content |
| Proposer self-approves when policy forbids | Rejected; does not trust client-sent `approved` field |
| Error inserting movement after running balance update | Whole transaction rolls back; no standalone balance mutation |
| Commit succeeds then connection drops before response | Retry returns saved result, does not create a second movement |
| Offset same entry twice or partial-offset past original amount | Blocks excess; preserves original history |
| Concurrently cancel order and reserve or ship for that order | Follows valid state machine order; no state-violating commitments |
| Outbox event delivered multiple times | Projection applies effect once via consumer deduplication |
| Application account tries updating/deleting committed movements | Blocked by permissions; operational trail logged for investigation |

Contention cases must drive requests to hit the same decision point rather than running sequentially and calling it concurrency testing. When injecting faults, include failures before commit and lost responses after commit: the two have different idempotency expectations.

Beyond attack cases, test valid business paths such as partial shipping, partial receiving, and partial reversals. Overly broad deduplication can block legitimate work, forcing operators into out-of-system workarounds.

## 12. Applied exercises

### Exercise 1: Explaining a discrepancy

At a verified checkpoint, SKU-X had `H = 20`, `R = 4`. Later the ledger recorded:

```text
RECEIPT:        delta H = +5, delta R =  0
RESERVE:        delta H =  0, delta R = +3
ISSUE_RESERVED: delta H = -2, delta R = -2
ADJUST_DOWN:    delta H = -1, delta R =  0
```

The balance table currently shows `H = 24`, `R = 5`.

Calculate the expected state, identify the discrepancy, and list data to gather before fixing.

**Solution hint:** Per the ledger, `H = 20 + 5 - 2 - 1 = 22`, `R = 4 + 3 - 2 = 5`, so `A = 17`. The balance table has 2 extra units in `on_hand` compared to the ledger. From this alone, you cannot conclude the cause is a shipment operation: it could be a buggy update, direct balance edit, bad checkpoint, or missing/corrupted audit data.

Reconcile versions, before/after chains, documents, reservations, and related write paths at the same data boundary. If the system genuinely writes balances and entries together in one transaction, such drift signals a need to investigate both write logic and possible out-of-band writes.

### Exercise 2: Identifying an unsafe audit design

A service performs three steps: updates the balance, logs JSON to stdout, then sends a message for a reporting system to store the movement. The client directly supplies `actor_id`, `approved`, and `idempotency_key`.

Propose fixes for transaction boundaries, trusted data sources, and duplicate prevention.

**Solution hint:** Write movements alongside balances and business state into the database in one transaction; write an outbox if publishing events is needed. Obtain the actor from authenticated identity, verify approvals server-side, and bind approvals to adjustment content. Use idempotency with fingerprints for retries, while also enforcing effect uniqueness and remaining permitted quantities on documents. Stdout remains for diagnostics, whereas external reporting reads forwarded data with duplicate and lag controls.

An inventory movement audit design succeeds when it lets you trace backward from balances to valid business operations, and forward from business operations to all their inventory effects. When data disagrees, the system must preserve evidence to investigate and remediate through substantiated business actions.
