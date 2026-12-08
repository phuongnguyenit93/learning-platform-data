# Inventory ownership — Protecting ownership and manipulation rights on inventory

## 1. What is inventory ownership?

**Inventory ownership** in this lesson is the business relationship that determines which stock quantity belongs to which inventory owner's allocation authority in the system. That relationship decides which portion of inventory an order is allowed to reserve, issue, return, or transfer from.

A physical warehouse can store goods belonging to multiple inventory owners. A single SKU can appear across multiple distinct stock segments. Therefore, "in stock at the warehouse" does not yet answer the question "is this order permitted to use that quantity of goods?".

For example, within tenant `T1`, warehouse `W1` stores the same SKU `SKU-X` for two merchants:

| Inventory owner | Recorded sellable stock | Reserved for orders | Remaining reservable |
| --- | ---: | ---: | ---: |
| `MERCHANT-A` | 6 | 2 | 4 |
| `MERCHANT-B` | 20 | 0 | 20 |

An order for `MERCHANT-A` needs 5 units. Total goods at the warehouse is 26, but A's remaining reservable portion is only 4. Without an explicit transfer policy, the system must reject the request or select another valid source belonging to A. It must not automatically take 1 unit from B to make the order succeed.

This is a business logic flaw even when the API has authenticated the user, the quantity is positive, and total system-wide inventory is non-negative. The violated invariant is **an order using goods outside the corresponding inventory owner's allocation authority**.

This content focuses on the permission model in software. The timing of legal ownership transfer or commercial terms must be mapped from enterprise policy, not inferred merely from an `owner_id` column.

## 2. Distinguishing relationships that are often conflated

| Relationship | Question | What cannot be inferred automatically |
| --- | --- | --- |
| Tenant | Which business workspace do the data and operations belong to? | Being in the same tenant does not mean all merchants share inventory |
| Inventory owner | Whose allocation authority does this stock segment belong to? | The inventory owner does not necessarily operate the warehouse directly |
| Physical custodian | Who is storing and handling the goods? | Warehouse operational rights do not automatically permit changing the inventory owner |
| Seller on the order line | Which party is responsible for supplying the sold item? | Having the same SKU does not prove stock from another seller can be chosen |
| Buyer | Who places or receives the order? | Having permissions on the order does not mean being allowed to adjust inventory |
| Actor | Which user or service is submitting the operation? | Having a staff role does not mean having permissions over every owner and warehouse |
| Catalog owner | Who creates or manages product information? | Managing a SKU does not automatically prove ownership of each inventory unit |

In the illustrative model, a tenant can contain multiple sellers. The inventory owner of a stock quantity is the corresponding seller. The warehouse is operated as a shared facility, but the inventory ledger is separated by inventory owner.

If an enterprise uses a different model, such as inventory owned by the platform itself or a separate supply entity, the relationship between the selling party and the inventory owner permitted to supply the goods must be explicitly recorded. Do not enforce `seller_id = owner_id` if actual policy differs; instead, a server-verified supply relationship is required.

### 2.1. Multi-seller carts do not have a single owner

An order may contain a line from A and a line from B. Taking `owner_id` from the first line and applying it to the entire order will be wrong.

The server must determine the supplying entity for each order line or separated fulfillment group. Grouping orders for a single checkout payment does not erase the ownership boundaries of individual line items.

### 2.2. Changing warehouses does not implicitly change the inventory owner

Supply can be switched from warehouse `W1` to `W2` when both hold valid stock segments belonging to A and the operation is permitted. Switching to B's goods is a different business change, requiring a corresponding supply relationship or transfer workflow.

Do not use a "find any warehouse in stock by SKU" function if that function does not preserve conditions on inventory owner, tenant, and stock status.

## 3. Identity model and invariants to preserve

### 3.1. A stock bucket requires sufficient business dimensions

A stock segment sharing the same critical attributes can be called a **stock bucket**. For example:

```text
StockKey = (
    tenant_id,
    owner_id,
    warehouse_id,
    sku_id,
    stock_status
)
```

`stock_status` distinguishes sellable stock from quarantined stock. Systems managing lots, expiration dates, serial numbers, or granular locations may need to include these dimensions. Do not merge them if merging loses allocation rules.

Each bucket has a stable internal ID. Reservations and ledger entries must reference the exact bucket along with the protected ownership scope. Do not re-resolve the bucket solely by SKU when cancelling or shipping.

### 3.2. Quantity definitions in the example

For a sellable stock bucket:

- `on_hand`: recorded quantity in the bucket, including the reserved portion.
- `reserved`: portion held or allocated for orders but not yet physically shipped under the model.
- `available = on_hand - reserved`: portion available for further reservation.

Quantity invariants for the example:

```text
on_hand >= 0
0 <= reserved <= on_hand
quantity of a reservation request > 0
```

This is a no-oversell model. If backorders exist, the right to accept orders before stock arrives must be modeled with separate policies and data. Backorder is not a reason to take another owner's goods or allow unexplained negative inventory.

### 3.3. Ownership invariants

```text
For each successful reservation:
    reservation.tenant = orderLine.tenant = stockBucket.tenant
    reservation.owner = authorizedSupplier(orderLine)
    reservation.owner = stockBucket.owner
    reservation.sku = orderLine.sku = stockBucket.sku
    reservation.warehouse is a routed and authorized source
    the actor has permission for the exact action on the exact scope
```

In the illustrative model, `authorizedSupplier(orderLine)` is the owner bound by the server to the order line's seller. If alternative supply contracts exist, this function must verify that relationship rather than accepting a client-asserted result.

Additional invariants:

- Releasing a reservation only restores the exact quantity held by that reservation.
- Shipping only consumes the exact committed bucket and allocation authority.
- A normal operation must not modify the bucket's owner to turn someone else's goods into valid stock.
- Transfers between two owners must have an explicit business operation, sufficient permissions, and two-sided ledger entries.
- Retries must not create additional reservations, shipments, or transfers beyond the original intent.

## 4. Checking permissions on the exact combination of objects

### 4.1. Generic roles are insufficient

A `WAREHOUSE_OPERATOR` permission may indicate the actor works in a warehouse, but does not specify what they may do with which owner's goods. A permission model may need the tuple:

```text
(tenant, owner, warehouse, action)
```

Actions should distinguish at least operations with different impacts: viewing balances, reserving, releasing, shipping, adjusting, and transferring ownership.

For example, an actor is permitted:

```text
(MERCHANT-A, W1, RESERVE)
(MERCHANT-B, W2, RESERVE)
```

Do not split this into `allowedOwners = {A, B}` and `allowedWarehouses = {W1, W2}` and check the two sets independently. That approach accidentally grants the extra combinations A–W2 and B–W1.

You must check that **a single grant matches the entire combination**, or use a policy with equivalent semantics. Read permission on A–W1 also does not automatically grant ship permission on A–W1.

### 4.2. Service actors and end users

Checkout may call the inventory service using a service principal. In that case, distinguish:

1. Whether the end user has permission to confirm that order line.
2. Whether the service is allowed to reserve stock for that owner and warehouse.
3. Whether the order line data is loaded from an authoritative source or arbitrarily passed by the caller.

A service principal with broad permissions that accepts unverified `ownerId`, `skuId`, and quantity from the client can become an unauthorized manipulation path. Service permissions do not replace checking the intent and the business object it represents.

### 4.3. Data trust boundaries

| Data | Source used for decisions | Required checks |
| --- | --- | --- |
| Acting actor and tenant | Server-side authentication context | Valid identity, scope, and current permissions |
| Order owner and order lines | Controlled load of order record | Actor has permission; line belongs to the right order |
| Supplying owner | Offer, supply relationship, and server-side order line | Do not accept ownership conclusions from the client |
| Selected warehouse | Router or validated selection | Warehouse is within allowed scope and has a bucket with the right owner |
| Reserve quantity | Order line and existing allocations | Positive, correct unit, not reserving beyond remaining required supply |
| Reservation to cancel or ship | Current reservation record | Matching tenant, owner, order line, state, and version |
| Transfer authority | Policy-approved transfer order | Matching source, destination, quantity, and version |

The client can choose an offer or suggest a pickup location. The server still needs to translate that choice into validated business data before using it to mutate inventory.

## 5. APIs must express intent rather than allowing arbitrary balance edits

Example of a reservation request:

```http
POST /orders/order-301/lines/line-2/reservations
Idempotency-Key: reserve-line-2-attempt-7
Content-Type: application/json

{
  "expectedLineVersion": 5,
  "preferredWarehouseId": "warehouse-1"
}
```

The server loads the order and order line, checks permissions, determines the owner and SKU, computes the remaining quantity to reserve, and validates the selected warehouse. If the API supports partial reservations, the client-proposed quantity must also be checked against the remaining required supply and order state.

Do not allow clients to directly update a balance table with a request like:

```json
{
  "ownerId": "merchant-b",
  "skuId": "sku-x",
  "reserved": 0,
  "available": 999
}
```

These are values or objects that the server must manage through controlled business logic. A DTO containing a field does not mean the actor is allowed to modify that field.

Similarly, a release API should accept the reservation identifier and cancellation intent. The quantity, owner, and bucket to restore must be taken from the reservation, not from a new self-declared request.

## 6. Java example: checking ownership scope before reserving

The example uses Java 17 to demonstrate checks on server-loaded data. The records are not DTOs received directly from HTTP. The bucket here represents sellable stock; actual stock status must still be verified at the data access layer.

```java
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class InventoryOwnership {
    public enum Action {
        RESERVE,
        RELEASE,
        SHIP
    }

    public record Grant(UUID ownerId, UUID warehouseId, Action action) {
        public Grant {
            Objects.requireNonNull(ownerId);
            Objects.requireNonNull(warehouseId);
            Objects.requireNonNull(action);
        }
    }

    public record Principal(UUID tenantId, Set<Grant> grants) {
        public Principal {
            Objects.requireNonNull(tenantId);
            grants = Set.copyOf(grants);
        }
    }

    public record StockKey(
        UUID tenantId,
        UUID ownerId,
        UUID warehouseId,
        UUID skuId
    ) {
        public StockKey {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(ownerId);
            Objects.requireNonNull(warehouseId);
            Objects.requireNonNull(skuId);
        }
    }

    public record OrderLine(
        UUID tenantId,
        UUID lineId,
        UUID ownerId,
        UUID skuId,
        long quantityToReserve,
        boolean reservable
    ) {
        public OrderLine {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(lineId);
            Objects.requireNonNull(ownerId);
            Objects.requireNonNull(skuId);
        }
    }

    public record Decision(boolean allowed, String reason) {}

    public static Decision authorizeReserve(
        Principal principal, OrderLine line, StockKey key
    ) {
        Objects.requireNonNull(principal);
        Objects.requireNonNull(line);
        Objects.requireNonNull(key);

        if (!principal.tenantId().equals(key.tenantId())
                || !line.tenantId().equals(key.tenantId())) {
            return deny("TENANT_MISMATCH");
        }
        if (!line.ownerId().equals(key.ownerId())) {
            return deny("OWNER_MISMATCH");
        }
        if (!line.skuId().equals(key.skuId())) {
            return deny("SKU_MISMATCH");
        }
        if (!line.reservable() || line.quantityToReserve() <= 0) {
            return deny("LINE_NOT_RESERVABLE");
        }

        Grant required = new Grant(
            key.ownerId(), key.warehouseId(), Action.RESERVE);
        if (!principal.grants().contains(required)) {
            return deny("SCOPE_NOT_GRANTED");
        }
        return new Decision(true, "OWNERSHIP_SCOPE_MATCHED");
    }

    private static Decision deny(String reason) {
        return new Decision(false, reason);
    }
}
```

A reserve grant for A–W1 does not satisfy A–W2. A ship grant also does not automatically satisfy the `RESERVE` action. An order line for A cannot pass merely because the principal also holds permission to operate on B's goods.

This function does not yet check current balances, existing reservations, end-user permissions on the order, or whether a grant was just revoked. The application layer must load data from authoritative sources and execute checks and reservation writes within an appropriate transaction protocol.

`quantityToReserve` must be computed from the current state of the order line and already committed allocations. Simply copying the full order quantity into this field on every call allows two intents with different keys to over-reserve for the same line.

## 7. Atomic reservation on the right bucket

### 7.1. Minimal balance schema

The PostgreSQL 17 example below shows only the balance table. An actual implementation needs relationships to owners, warehouses, SKUs, and corresponding business objects.

```sql
CREATE TABLE inventory_balance (
    bucket_id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    owner_id uuid NOT NULL,
    warehouse_id uuid NOT NULL,
    sku_id uuid NOT NULL,
    stock_status text NOT NULL,
    on_hand bigint NOT NULL,
    reserved bigint NOT NULL DEFAULT 0,
    version bigint NOT NULL DEFAULT 0,

    UNIQUE (tenant_id, owner_id, warehouse_id, sku_id, stock_status),
    CHECK (stock_status IN ('SELLABLE', 'QUARANTINED')),
    CHECK (on_hand >= 0),
    CHECK (reserved >= 0 AND reserved <= on_hand)
);
```

Constraints validate values and keys of a single bucket. They do not yet prove that the actor has permission or that a reservation matches the order line's inventory owner. Inter-table relationships can be supported with appropriately scoped foreign keys; aggregate conditions across multiple rows require dedicated transaction mechanisms. PostgreSQL does not use `CHECK` as a general guarantee across data in other rows, per the [PostgreSQL 17 Constraints documentation](https://www.postgresql.org/docs/17/ddl-constraints.html).

### 7.2. Conditional update

After checking permissions and deriving parameters from business data, stock can be reserved using:

```sql
UPDATE inventory_balance
SET reserved = reserved + :quantity,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND owner_id = :owner_id
  AND warehouse_id = :warehouse_id
  AND sku_id = :sku_id
  AND stock_status = 'SELLABLE'
  AND :quantity > 0
  AND on_hand - reserved >= :quantity
RETURNING bucket_id, owner_id, reserved, version;
```

Parameters prefixed with `:` illustrate binding, not syntax directly usable in every driver. The caller must verify that the quantity is an integer in the proper unit and within the allowed value range.

With the stated unique key, the statement affects at most one bucket. A returned row indicates the update succeeded in the current transaction. No returned row may be due to a missing matching bucket or insufficient stock within that scope; do not drop the owner condition and retry.

In PostgreSQL 17 at the `Read Committed` level, when concurrent updates contend on the same row, the `WHERE` condition is re-evaluated against the newly committed row version. This mechanism supports conditional reservation on a single bucket, as described in the [Transaction Isolation documentation](https://www.postgresql.org/docs/17/transaction-iso.html).

This does not automatically protect multi-row conditions, such as total allocations for an order line or actor permission revocation. Such data still needs to be coordinated separately within the same protocol.

### 7.3. Writing reservation and balance in the same transaction

```text
reserveForLine(actor, orderId, lineId, expectedVersion, key):
    begin transaction

    load order and line within authorized tenant
    authorize the initiating user on this order and action
    claim idempotency key and compare the intent fingerprint
    if identical intent already committed:
        return stored result after access checks

    lock line and relevant allocation records
    verify current line state and expected version
    derive supplying owner and remaining quantity from server data
    choose an allowed warehouse without changing owner implicitly
    authorize the executing principal on the exact ownership scope

    atomically increase reserved in the matching SELLABLE bucket
    reject if no matching stock was reserved
    create reservation referencing this bucket, owner and line
    persist result and required outbox event
    commit
    return persisted result
```

If creating the reservation fails after the balance update, the transaction must roll back the `reserved` increase. Do not return success before commit.

A reservation must contain or reference sufficient tenant, owner, bucket, order line, quantity, status, expiration if applicable, and version data. If the owner is stored redundantly in the reservation, consistency with the bucket and order line must be protected, such as with composite foreign keys targeting corresponding unique keys alongside transaction checks. Do not leave the owner column as decorative data that can drift out of sync.

## 8. Preserving the right owner throughout the reservation lifecycle

Checking the right owner at creation is not enough if subsequent steps look up stock by SKU alone or accept a bucket from a new request.

### 8.1. Illustrative state machine

The model below assumes each reservation is processed atomically as a whole. For partial shipments or cancellations, sub-allocations or per-part counters with corresponding invariants are required.

```mermaid
stateDiagram-v2
    [*] --> HELD: Reservation succeeded
    HELD --> ALLOCATED: Order accepted for fulfillment
    HELD --> RELEASED: Cancelled before allocation
    HELD --> EXPIRED: Expired and released atomically
    ALLOCATED --> CONSUMED: Shipment confirmed
    ALLOCATED --> RELEASED: Cancelled via allowed workflow
```

Meaning of balance changes:

| Operation | Source conditions | `on_hand` change | `reserved` change |
| --- | --- | ---: | ---: |
| Create hold | Valid order line, bucket with matching owner and sufficient stock | 0 | `+q` |
| Accept allocation | `HELD`, not expired, matching order and permissions | 0 | 0 |
| Release | `HELD` or `ALLOCATED` per cancellation workflow | 0 | `-q` |
| Expire | `HELD`, past deadline, not transitioned elsewhere | 0 | `-q` |
| Ship | `ALLOCATED`, matching reservation and fulfillment | `-q` | `-q` |

In this model, payment or allocation does not yet reduce physical stock; shipping reduces `on_hand`. Enterprises recording deduction at a different milestone must shift the model consistently rather than mixing two milestones across endpoints.

### 8.2. Expiration does not automatically fix balances

An expired hold not yet processed by the expiration transaction may still occupy `reserved` in the balance ledger. The allocation step must reject expired holds, while the reserved quantity is only returned when both state and balance are updated atomically together.

Do not compute `available` by ignoring expired holds in one place while another place still uses the unreduced `reserved` column. That creates two inconsistent availability figures.

Reconciliation invariant in the model:

```text
bucket reserved
  = sum of quantities of HELD or ALLOCATED reservations
    still occupying the balance in that exact bucket's ledger.
```

### 8.3. Cancellations and duplicate callbacks must not restore goods to the wrong place

A cancellation request must load the reservation, verify object-level permissions, current state, and relationship to the order. The bucket and quantity to release are taken from the stored reservation.

If the client sends B's reservation ID or changes `owner_id` to A, the server must not use those parameters to add stock to A. Cancelling a reservation also does not mean increasing `on_hand`, because reserving never decreased `on_hand`.

A re-delivered shipment callback must only observe the already-consumed result; it must not deduct stock a second time. A re-run expiration job must not release a `CONSUMED` reservation. When an order acceptance callback races with an expiration job, only one valid state transition may commit.

For a reservation recreated after an old hold expired, a new identifier or generation must be distinguished. An old callback must not allocate or consume the new hold simply because they share the same order line and SKU.

### 8.4. Returned goods do not go into an arbitrary bucket

A refund does not automatically prove goods have returned to the warehouse. When physical receipt occurs, the reconciliation source must be the original fulfillment and reservation, along with an inspection workflow.

In the illustrative model, returned goods are recorded into the quarantined bucket of the exact owner that supplied the goods, unless an approved transfer operation exists. Only after inspection are they moved to sellable stock of the same owner.

Do not choose the owner of the staff member processing the return as the receiving inventory owner. Do not transition a `CONSUMED` reservation back to `HELD` to represent returned goods; this is a new receipt or restock operation that must reference the original transaction and prevent duplicate writes.

## 9. Transfers between two inventory owners must be a dedicated business operation

### 9.1. Do not modify owner directly on a bucket holding stock

Suppose A's bucket has `on_hand = 6`, `reserved = 2`. Changing `owner_id` from A to B would drag along stock held for A's order, or make reservations and the bucket contradict each other.

Instead, preserve bucket identity and represent transfers via a deduction entry at the source and an addition entry at the destination. For the same SKU and warehouse, transferring allocation authority does not necessarily involve physical movement, but it still requires an authorized business commitment with an audit trail.

Example of transferring 3 unreserved units from A to B:

| Bucket | Before transfer | After transfer |
| --- | ---: | ---: |
| A, `on_hand` | 6 | 3 |
| A, `reserved` | 2 | 2 |
| B, `on_hand` | 20 | 23 |
| B, `reserved` | 0 | 0 |

Total `on_hand` remains 26. The portion held for A's order does not automatically move to B. Transferring 5 at this point must be rejected because A only has 4 unreserved units.

If already-allocated stock is to be transferred, a separate workflow is needed to resolve existing order commitments first. Do not bypass reservations with a generic admin flag.

### 9.2. Transfer orders must bind approved content

A transfer order may include:

```text
transfer_id
source: tenant, owner, warehouse, sku, stock_status
destination: tenant, owner, warehouse, sku, stock_status
quantity and unit
reason, requester, policy-compliant approval evidence
content version and order status
```

If the workflow requires two-party approval or an approver distinct from the requester, that must be an explicit state machine condition. Do not treat holding an admin role as evidence substituting for all approvals.

Approvals must be bound to the reviewed source, destination, quantity, and version. If after approval someone changes the destination from B to C or increases the quantity, the order must return to the appropriate step. Do not reuse an `approved=true` flag for new content.

### 9.3. Atomic transfer execution

Pseudocode for transferring owner within the same tenant, warehouse, SKU, and stock status:

```text
executeOwnershipTransfer(actor, transferId, expectedVersion, key):
    begin transaction

    claim idempotency intent
    load and lock transfer request
    verify version, state and required approvals
    authorize transfer-out for source and transfer-in for destination
    reject unsupported scope changes

    load source and destination buckets
    lock both buckets in the system's consistent lock order
    verify same tenant, warehouse, sku and stock status
    verify different owners and quantity > 0
    verify source.on_hand - source.reserved >= quantity

    decrease source.on_hand by quantity
    increase destination.on_hand by quantity with range checks
    write paired ledger entries linked to the same transfer
    transition transfer to EXECUTED
    persist result and publication event
    commit
```

A non-existent destination record must be created under the bucket's unique key and appropriate conflict handling. Do not assume an empty query locks out another transaction from creating the same bucket.

Locking multiple objects must follow a consistent order across threads, while handling deadlocks or conflicts with bounded retries. PostgreSQL describes row locking and recommends consistent lock ordering in the [Explicit Locking documentation](https://www.postgresql.org/docs/17/explicit-locking.html).

Physical warehouse transfer is a different case. Do not immediately increase sellable stock at the destination warehouse just because a shipment request was created; an in-transit status and receiving step may be needed. Owner transfer and location transfer can occur together, but each change must have a clear recording milestone.

### 9.4. Inventory adjustments are not a bypass to change owners

If an actor lacks transfer permission but can use an adjustment API to decrease A and then increase B without linkage, they can still achieve the same outcome. Therefore, adjustment permissions need proper scope, reasons, limits, and audit trails.

Offsetting operations belonging to the same transfer must have a controlled relationship. Do not split them into two arbitrary adjustments merely to evade approval steps or owner checks.

## 10. Idempotency, current permissions, and multi-service systems

### 10.1. Keys bound to the exact intent and object

The fingerprint of a reservation intent may include tenant, order, order line, expected version, and selectable parameters. The fingerprint of a transfer must bind to the order and approved version.

A key with an already-committed matching intent returns the stored result after access checks. Reusing a key with different content must be rejected. Concurrent requests with the same key must be coordinated via a record with atomic constraints.

Two different keys must not reserve beyond the remaining required quantity of the same line. Therefore, allocation invariants and line locking or versioning are also needed; idempotency alone only prevents repeating the same intent.

Similarly, a new event ID must not allow an already-shipped reservation to be consumed a second time. The state machine must still guard side effects even when the sender changes the request identifier.

### 10.2. Permissions revoked between check and write

If a grant is checked and another transaction revokes the grant before the write, a stale read may fail to satisfy immediate revocation requirements. The system must define the point in time at which permissions are considered effective for an action.

When policy requires checking at the commit point, operational flows and revocation flows must use revisions, guards, or coordination mechanisms with corresponding guarantees. Long-lived JWTs or permission caches do not automatically reflect current revocations.

This gap cannot be closed merely by adding an `owner_id` condition to SQL. The owner condition protects object relationships, whereas actor permission validity is a separate condition.

### 10.3. Do not trust all content just because a request comes from an internal service

The inventory service must authenticate the calling service, restrict actions and scopes, and verify the provenance of order or transfer data. A header such as `X-Owner-Id` does not become authoritative data simply by traversing an internal network.

An event for shipping or restocking must reference the original fulfillment, owner, bucket, and required version. If an event lacks an owner in a multi-owner model, the consumer must not arbitrarily pick a bucket with the same SKU to proceed.

### 10.4. When orders and inventory reside in two databases

The reservation pseudocode above assumes a single transaction boundary can protect critical data. If the order service and inventory service are separate, "read order line then call reserve" cannot be treated as a shared database transaction.

A contract such as an inventory-service-owned reservation is required, bound to the exact tenant, owner, order line, and intent. The order service only confirms upon receiving a valid reservation; when subsequent steps fail, a release or compensation workflow applies. Unknown states due to timeouts must be queried using a stable identifier.

Events must be published after commit or via a proper outbox, and consumers must handle duplicates. Do not hold a transaction locking balances while waiting on long network responses or user actions.

### 10.5. Caches and listings must also preserve ownership boundaries

Balance caches need sufficient tenant, owner, warehouse, SKU, and stock status dimensions per the model. Caching solely by SKU can cause A's order to see and use B's balance.

Quantities displayed from cache are hints, not guaranteed reservation rights. The write step must still verify the current bucket and balance. When the cache is unavailable, do not fall back to querying the sum across all owners to "process first anyway".

View, export, and search APIs must also filter by permissions. Protecting write operations while letting A view all of B's balances is still a business data authorization violation.

## 11. Scenarios to test

Tests should use data with the same SKU across multiple owners and multiple warehouses. If all fixtures have only one owner, missing ownership checks easily go undetected.

| Scenario | Setup or action | Expected result |
| --- | --- | --- |
| Change owner in request | A's line, but client selects B's bucket | No reservation created and B's balance unchanged |
| Total warehouse stock sufficient, A short | A has 4 available, B has 20 available, A's order needs 5 | Does not borrow from B |
| Wrong tenant | Use bucket ID or order line from another tenant | Blocked before write or out-of-scope data disclosure |
| Same SKU, wrong warehouse | Actor only has A–W1 permission but requests A–W2 | Rejected per scope |
| Cross-combined permissions | Has A–W1 and B–W2, attempts A–W2 | Does not synthesize permission from product of two sets |
| Wrong action | Actor has read permission but calls ship | Rejected even with right owner and warehouse |
| Multi-seller cart | Two lines belonging to A and B respectively | Each allocation references its line's exact owner |
| Line modified after read | Supply source or quantity changed before commit | Version rechecked and stale intent rejected against state |
| Invalid quantity | Send 0, negative, wrong unit, or over limit | Balance not updated |
| Two independent holds | Two keys both try to reserve remaining quantity of one line | Total allocations do not exceed authorized demand |
| Two competing orders | Multiple requests reserve same nearly depleted bucket | No negative balance or over-reservation beyond available |
| Mid-flow rollback | Failure after incrementing `reserved` but before creating reservation | No orphaned reserved balance in the transaction |
| Cancel someone else's | A sends B's reservation ID | No release, owner transfer, or unauthorized disclosure |
| Duplicate cancel | Re-send same cancellation intent | `reserved` decreases only once |
| Duplicate ship callback | Re-send shipment notice for consumed reservation | `on_hand` or `reserved` not decreased again |
| Expiration racing allocation | Expiration job and `HELD -> ALLOCATED` run concurrently | Only one valid transition wins |
| Old hold's callback | Create new hold after old hold expires | Old callback cannot modify the new hold |
| Refund without receipt | Refund issued without warehouse receipt | Sellable stock not automatically increased |
| Receive returned goods | A's goods received by B or warehouse staff | Recorded under original owner and inspection status |
| Transfer beyond unreserved | A has 6, 2 held, requests transfer of 5 | Rejected; both sides unchanged |
| Order modified after approval | Change destination owner or increase quantity | Old version's approval not used |
| Duplicate transfer | Retry after commit when response is lost | One transfer and one pair of ledger entries |
| Recently revoked permission | Coordinate revocation before commit point | Result matches permission validity policy |
| Cache mixing owners | Two owners query same SKU and warehouse consecutively | Balances or decisions not mixed across owners |
| Internal job missing scope | Event has SKU but lacks required owner | Does not pick an arbitrary bucket to write |

### 11.1. Concurrency tests must observe committed data

Synchronization points can be used in the test environment so multiple transactions reach the reserve or transfer operation simultaneously. Sending two requests sequentially does not prove contention controls work.

After running, reconcile:

```text
For each bucket:
  on_hand >= 0
  0 <= reserved <= on_hand
  reserved = sum of active allocations occupying that bucket's balance

For each order line:
  total business-valid held/allocated quantity
    does not exceed remaining authorized supply per order state

For each reservation:
  tenant, owner, SKU, and bucket match the order line's supply source

For same-warehouse, same-SKU owner transfer:
  sum of on_hand changes across both sides = 0
  reserved for orders is not transferred to another owner outside workflow
```

When partial shipments exist, shipped quantity and remaining required supply must be included in the order line invariant. Do not mix historical cancelled or consumed reservations into "currently reserved".

Tests must use constraints and isolation levels matching the deployment environment. Mocks returning fixed balances typically fail to reproduce lock contention, rollbacks, and conditional updates.

### 11.2. Policy property tests

Holding other inputs constant:

- Changing the bucket's owner to one not matching the order line must not retain an allow result.
- Adding a grant for B–W2 must not automatically open A–W2 access.
- A grant for the view action does not satisfy ship or transfer actions.
- Unauthorized requests must not modify any bucket.
- Releasing or consuming a reservation must not alter another bucket's balance.
- Retrying the same committed intent does not increase the number of ledger effects.

These properties complement integration tests. They do not replace testing the owner resolution path, user order permissions, and actual transaction protocols.

## 12. Reconciliation, discrepancy handling, and operational audit trail

### 12.1. Reconcile by owner, not only by total SKU

Warehouse-wide totals can look right while A is short and B has excess due to a cross-posting bug. Therefore, reconciliation must group by the same bucket dimensions, not just compare SKU totals.

Data should support tracing from order to reservation, from reservation to bucket, and from balance change to ledger entry. Two-sided transfers need a shared business identifier to detect single-sided failures.

If physical cycle counts reveal a shortage making actual stock lower than reserved quantities, that is a shortage and order commitment situation to handle. Do not delete reservations or change owners to force numbers past constraints. A controlled workflow is needed to record discrepancies, identify affected orders, and adjust.

If managing serials, lots, or pallets, scanning and shipment confirmation steps must verify the exact inventory owner and source attributes. A correct owner check in the database does not prove staff picked the right physical goods if warehouse workflows do not preserve that link.

### 12.2. Log enough to explain, restrict viewable data

An inventory change record may need:

- Request or event ID, executing actor, and initiating principal if delegated.
- Tenant, owner, warehouse, SKU, bucket, and stock status.
- Related order, order line, reservation, fulfillment, or transfer.
- Action, quantity, before/after versions, and transaction outcome.
- Adjustment reason, approval reference, and internal denial reason codes.

Do not log auth tokens or buyer data unnecessary for inventory reconciliation. Viewing permissions for logs, exports, and history must preserve appropriate tenant and inventory owner boundaries.

You can monitor rates of `OWNER_MISMATCH`, `SCOPE_NOT_GRANTED`, orphaned reservations, single-sided entries, and callbacks ignored due to duplication. Distinguish stockouts under the right owner from permission errors or data source failures to address root causes accurately.

When required permissions or supply source data cannot be read, do not guess the owner from the SKU and continue. Return a temporary error or hold the flow in a pending state per product contract; never silently use another owner's goods.

## 13. Implementation patterns that easily break ownership boundaries

| Implementation pattern | Consequence | Design direction |
| --- | --- | --- |
| Query stock by SKU and pick the first record | May take another owner's goods | Look up full namespace and valid supply source |
| Check only tenant | Merchants in the same tenant misuse each other's stock | Also check owner, warehouse, and action |
| Split owner set and warehouse set and combine arbitrarily | Creates ungranted permissions | Evaluate exact scope tuple |
| Trust `ownerId` or `available` from client | Client chooses permissions and balance outcome | Derive owner and compute balance on server |
| Change owner on a bucket with active reservations | Order commitments shift or lose linkage | Transfer via separate operation and two-sided entries |
| Cancel by adding client-sent quantity | Restores wrong bucket or invents stock | Take quantity and bucket from validated reservation |
| Refund immediately adds sellable stock | Increases stock without receipt or inspection | Separate payment, receiving, and inspection |
| Internal API skips checks because caller is a service | Service becomes a broad-privilege misuse path | Authenticate service, scope, and business objects |
| Cache by SKU across all owners | Mixes balances and allocation decisions | Cache by full dimensions and write conditionally |
| Reconcile only total warehouse stock | Misses cross-owner imbalances | Reconcile by bucket and transfer ledger |

## 14. Applying this when reviewing inventory flows

First, identify which entity has allocation rights for each order line and which dimensions form a bucket. Then pinpoint the authoritative data sources for tenant, owner, warehouse, SKU, and quantity in each API.

Trace the full lifecycle from reservation through shipping, cancellation, expiration, and returns. At each step, verify object-level permissions, source state, affected bucket, and duplicate-write prevention. For owner transfers, verify approval content, two-sided permissions, and quantity-conserving ledger entries.

A well-protected inventory ownership flow keeps each entity's stock strictly separate when users swap IDs, services replay events, multiple orders contend, or operational tools adjust data. That is how object-level permissions, business invariants, state machines, transactions, and idempotency work together to protect inventory from logic abuse.
