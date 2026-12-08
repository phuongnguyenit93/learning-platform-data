# Oversell prevention — Preventing commitments to sell beyond inventory

## 1. Overselling is a violation of fulfillment commitments

A store has one item left. Two customers both see "in stock", both pay, and both receive order confirmations. One of them will not receive what was promised. This is **oversell**: the system accepts more delivery claims than the inventory or supply capacity that policy permits committing.

Overselling does not occur only during high traffic. Users can deliberately send concurrent requests, replay confirmation commands, tamper with quantities, or exploit hold expiration flows to create overlapping commitments. Such requests can still be syntactically valid and from authenticated accounts.

In the **Inventory Rules** chapter of the business logic security module, preventing overselling requires combining inventory invariants, object-level permissions, state machines, transactions, idempotency, and abuse-path testing. Checking stock only in the UI or adding a lock in application memory is insufficient to protect the full flow.

After this lesson, you can:

- Distinguish on-hand stock, reserved stock, allocated stock, and remaining committable stock.
- Write atomic reservation operations instead of "read then check".
- Preserve stock quantities across confirmation, expiration, cancellation, and shipping.
- Handle retries, late payments, and multi-SKU or multi-service flows.
- Design tests proving commitments never exceed supply.

The models and SQL in this lesson are design examples. Systems with pre-orders, intentional overselling, or scheduled supply must define separate capacity sources rather than implicitly allowing negative stock.

## 2. Precisely defining sellable quantities

### 2.1. Choosing an owned inventory scope

In the example, each inventory balance belongs to the key:

```text
(tenant_id, warehouse_id, sku_id)
```

`sku_id` is the exact variant shipped, not just a parent product code. If stock is separated by lot, quality, owner, or dedicated stock pool, the key must include those dimensions or use an explicit allocation model.

Do not use warehouse A's stock to back an order that can only ship from warehouse B. Likewise, do not pool stock across tenants or sellers that do not share stock usage rights.

Define quantities within the same scope:

| Symbol | Illustrative field | Meaning |
| --- | --- | --- |
| `S` | `sellable_qty` | Physical goods eligible for sale currently in warehouse, including held and allocated portions not yet shipped |
| `R` | `reserved_qty` | Goods temporarily held for unfinalized transactions |
| `A` | `allocated_qty` | Goods committed to confirmed orders not yet shipped from warehouse |
| `V` | Computed value | Goods still available for new commitments: `S - R - A` |

`S` excludes damaged goods, quarantined goods, unreceived goods, or items merely planned for purchase from suppliers. Allocated goods remain inside `S` until shipped; therefore, do not subtract them from `S` a second time upon order confirmation.

### 2.2. Core invariants

For a no-oversell model:

```text
S >= 0
R >= 0
A >= 0
R + A <= S
V = S - R - A >= 0
```

Every additional reservation of `q` units must satisfy:

```text
q > 0
q <= V
```

Beyond balances, linkage invariants apply:

```text
R = sum of quantities of reservations still holding stock
A = sum of unshipped and uncancelled allocations
Each business effect has a deduplication identifier
Each reservation is consumed or released only via valid states
```

Do not rely solely on `V >= 0`. A system can keep balances non-negative yet create two orders pointing to the same reservation, or lose a reservation record from the detail ledger.

If a reservation is past its deadline but not yet released in a transaction, it remains in `R` and may not yet be resold. Do not exclude it in the query computing `V` while simultaneously leaving the old confirmation step able to use it.

### 2.3. Quantity transitions must preserve meaning

| Operation | Balance change | Key condition |
| --- | --- | --- |
| New hold `q` | `R += q` | `q <= S - R - A` |
| Confirm reservation | `R -= q`, `A += q` | Exact active reservation, unexpired and unconsumed |
| Release reservation | `R -= q` | Reservation not previously consumed or released |
| Cancel allocated, unshipped portion | `A -= q` | Allocation still sufficient and not yet shipped |
| Ship allocated goods | `S -= q`, `A -= q` | Exact shipped allocation, no duplicate shipping |
| Receive additional eligible stock | `S += q` | Valid receiving operation, no duplicate receipt |
| Receive eligible returned goods | `S += q` | Received and inspected per policy, not merely refunded |

Example starting with `S = 10`, `R = 2`, `A = 3`, so `V = 5`:

1. Hold 4 more: `S = 10`, `R = 6`, `A = 3`, `V = 1`.
2. Confirm that hold of 4: `S = 10`, `R = 2`, `A = 7`, `V = 1`.
3. Ship those exact 4 allocated units: `S = 6`, `R = 2`, `A = 3`, `V = 1`.

The confirmation step does not reduce available stock a second time. The ship step reduces both physical stock at the warehouse and the corresponding allocation. Conflating these two milestones easily causes double deduction or phantom availability increases.

## 3. Why ordinary checks still cause overselling

### 3.1. The gap between read and write

The following pseudocode is not safe enough:

```text
available = read available stock
if available >= requested:
    create order
    update reserved += requested
```

With one last item:

```text
A reads V = 1
B reads V = 1
A checks 1 >= 1: true
B checks 1 >= 1: true
A creates reservation 1
B creates reservation 1
```

Both reads were momentarily true, yet the two operations were not arbitrated as one resource-contending decision. Reading stock immediately before writing still does not eliminate that window.

### 3.2. Non-negative stock can still mask invalid commitments

Another variant reads `stock = 1`, and both requests write back `stock = 0`. The stored result is non-negative, yet two orders were both confirmed. This is a lost update: the final balance fails to reflect all occurred effects.

Thus, both the stock-claiming decision and writing the order, reservation, balance, and history must be protected under the same consistency mechanism. Safety cannot be proven merely by checking that a column is not less than 0.

### 3.3. Controls that are easily misunderstood

| Control | Limitation |
| --- | --- |
| Hide buy button when out of stock | Customers can call APIs directly or use an already-open page |
| `synchronized` or lock in one JVM | Cannot arbitrate across multiple instances or other write paths |
| Read from cache or read replica | Can lag behind already-committed commitments |
| Wrap all operations in `@Transactional` | Still requires proper update patterns, locks, constraints, and isolation levels |
| Distributed lock with TTL | Old lock holder can proceed after lease expires if write target does not reject it |
| Message deduplication alone | Does not stop two business commands with different IDs from claiming the last unit |
| Automatic retry on all errors | Can multiply effects if unknown whether the prior transaction committed |

The principle is that every commitment-creating path must go through the authority allocating the shared stock pool or through a non-overlapping quota-splitting mechanism.

## 4. Input validation and permission checks before claiming stock

The server must verify the customer has permissions on the order and reservation in the right tenant, the SKU is sold on the corresponding channel, and the warehouse plan is permitted to serve the order. Do not trust client-supplied `available`, `reserved`, `warehouseOverride`, `stockVersion`, or state values.

Quantities must be checked at the business command level:

- Greater than 0, valid type, and matching the SKU's counting unit.
- Within per-SKU, per-order, or per-customer limits per policy.
- Free of overflow when summing duplicate lines or expanding bundles.
- Aggregated by resource key after resolving SKUs and item components.
- Never using negative numbers to "hold" stock in the direction of increasing stock.

For example, a cart with three lines of the same SKU of quantity 2 is not three independent checks against a limit of 5. The server must aggregate to 6 before applying the limit. A bundle containing two component units must claim those exact two units, even when the component also appears as a standalone retail line in the cart.

Permissions to adjust stock, receive goods, or release someone else's reservation belong to separate flows. Do not let a purchase API auto-create a new stock row when a key is missing, or self-mark restocking to bypass stock checks.

## 5. Reserving stock via atomic updates

### 5.1. Balance constraints at the storage layer

Illustrative PostgreSQL schema for an inventory pool by warehouse and SKU:

```sql
CREATE TABLE inventory_balance (
    tenant_id       text    NOT NULL,
    warehouse_id    text    NOT NULL,
    sku_id          text    NOT NULL,
    sellable_qty    bigint  NOT NULL CHECK (sellable_qty >= 0),
    reserved_qty    bigint  NOT NULL CHECK (reserved_qty >= 0),
    allocated_qty   bigint  NOT NULL CHECK (allocated_qty >= 0),
    sales_enabled   boolean NOT NULL DEFAULT true,
    version         bigint  NOT NULL DEFAULT 0 CHECK (version >= 0),
    PRIMARY KEY (tenant_id, warehouse_id, sku_id),
    CHECK (
        reserved_qty <= sellable_qty
        AND allocated_qty <= sellable_qty - reserved_qty
    )
);
```

The final condition expresses `R + A <= S` without adding two large numbers before comparing. Counting units and value bounds must still align between application and database.

`NOT NULL`, unique keys, and `CHECK` help protect balances, yet do not automatically ensure the sum of reservation records equals `reserved_qty`. The limits of row-level constraints are described in [PostgreSQL 18 documentation on constraints](https://www.postgresql.org/docs/18/ddl-constraints.html); cross-table invariants require corresponding write and reconciliation protocols.

### 5.2. Claiming remaining quantity in one statement

Instead of "read then check", use a conditional update:

```sql
UPDATE inventory_balance
SET reserved_qty = reserved_qty + :quantity,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND warehouse_id = :warehouse_id
  AND sku_id = :sku_id
  AND sales_enabled = true
  AND :quantity > 0
  AND sellable_qty - reserved_qty - allocated_qty >= :quantity
RETURNING reserved_qty, allocated_qty, sellable_qty, version;
```

Only when exactly one row updates successfully may the corresponding reservation be written. Zero returned rows can mean insufficient stock, missing scope, sales disabled, or another unmet condition; the application should classify errors within viewable scope and never proceed to create a stock-guaranteed order.

In PostgreSQL under `READ COMMITTED`, contending updates on the same row are serialized and conditions re-evaluated on the updated row version where applicable. This mechanism is described in the [transaction isolation documentation](https://www.postgresql.org/docs/18/transaction-iso.html). The pattern scopes the quantity decision to one specific balance; do not generalize it as a guarantee for arbitrary multi-row or multi-database rules.

With `S = 1`, `R = 0`, `A = 0`, two requests both reserving 1:

1. One transaction wins the update and increments `R` to 1.
2. The other request waits on contention if the first transaction has not finished.
3. If the first transaction commits, remaining stock is 0 and the other request updates nothing.
4. If the first transaction rolls back, the stock was unclaimed and the other request can succeed.

The point deciding success is not when reading stock or receiving the request, but when claiming the quantity completes inside the transaction under protocol.

### 5.3. Balances and reservations must be written together

A reference local transaction flow:

```text
BEGIN
  Verify identity, tenant, order permissions, and cart version.
  Normalize line items and build server-side allocation plan.
  Claim idempotency key or retrieve completed result.
  Check existing reservation constraints for the same business unit.
  Claim quantity for each resource via conditional update.
  If any mandatory resource is short: roll back everything.
  Write reservation, held lines, and expiration.
  Write order linkage, inventory movement ledger, and idempotency result.
  Write outbox event if synchronization to other services is needed.
COMMIT
```

If incrementing `R` succeeds and writing the reservation fails, roll back the increment too. If writing only the reservation while the balance update fails, do not report reservation success. Never place the two operations in two independent transactions and hope a reconciliation job fixes it later.

Reservation expiration should be established using authoritative server time after required lock waits. Keep transactions short; do not wait for customer input or call payment while holding stock locks.

### 5.4. Choosing the right concurrency mechanism

| Mechanism | How it is used | What must be controlled |
| --- | --- | --- |
| Conditional update | Claim quantity if balance suffices in one statement | Check affected row count and write details in same transaction |
| Pessimistic row locking | Lock balance, compute, then write | All related flows must obey the same locking protocol |
| Optimistic locking via version | Write only if version still matches | Conflicts must re-read/recompute or fail; never overwrite with stale snapshot |
| Serializable | Detects non-serializable histories | Handle rollbacks and retry whole transaction per actual errors |

With optimistic locking, the quantity condition should still appear in the write or be proven from the exact snapshot and version. A client-sent `version` does not replace access permissions and cannot force the database to accept a stale version.

When using retries, distinguish guaranteed-rollback failures from unknown outcomes due to connection loss. For unknown outcomes, look up recorded operations via idempotency before creating new effects.

## 6. Multiple SKUs, bundles, and multiple warehouses

### 6.1. Aggregating demand before claiming stock

For carts containing only integer-unit SKUs, Java can aggregate duplicate lines before checking limits. The example below uses Java 17+ and illustrates only normalization, not an atomic reserver:

```java
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.SortedMap;
import java.util.TreeMap;

public final class InventoryDemand {
    private InventoryDemand() {}

    public record Line(String skuId, long quantity) {}

    public static SortedMap<String, Long> aggregate(
            List<Line> lines, long perSkuLimit) {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty() || perSkuLimit <= 0) {
            throw new IllegalArgumentException("invalid demand policy");
        }

        SortedMap<String, Long> quantities = new TreeMap<>();
        for (Line line : lines) {
            Objects.requireNonNull(line, "line");
            String sku = Objects.requireNonNull(line.skuId(), "skuId");
            if (sku.isBlank() || line.quantity() <= 0) {
                throw new IllegalArgumentException("invalid line");
            }
            long total = Math.addExact(
                    quantities.getOrDefault(sku, 0L), line.quantity());
            if (total > perSkuLimit) {
                throw new IllegalArgumentException("per-SKU limit exceeded");
            }
            quantities.put(sku, total);
        }
        return Collections.unmodifiableSortedMap(quantities);
    }
}
```

In a real system, resolve canonical SKU codes via the server-side catalog before aggregating, avoiding two codes representing the same resource. Line-count limits are also needed at the API boundary. `perSkuLimit` is an example policy; if each SKU has its own limit, fetch the corresponding limit from a trusted source.

After expanding bundles into components, continue aggregating demand for the same component across all lines and check overflow on both multiplication and addition. Reserving a bundle of two components cannot check stock solely on the bundle code if physical stock resides in the components.

### 6.2. All-or-nothing orders must reserve everything

An order needs SKU A and B. If reserving A succeeds while B is out of stock, an "all-or-nothing" policy requires rolling back A as well. Never leave A held as an orphan after returning an error to the customer.

If partial delivery is allowed, model which parts are accepted, what quantities are held, and what price and commitment the customer agreed to. Do not treat a partially failed transaction as automatically equivalent to a partially shipped order.

### 6.3. Lock ordering must be consistent

For multiple resources, all reserve, confirm, cancel, and ship flows should follow a consistent lock order, such as sorted canonical scope keys. Another service locking in reverse order can still create deadlocks even if checkout sorts its own locks.

The [PostgreSQL 18 documentation on explicit locking](https://www.postgresql.org/docs/18/explicit-locking.html) explains row locks and recommends acquiring multiple locks in a consistent order to reduce deadlocks. When deadlocks or serialization errors still occur, retry with bounds in a new transaction while keeping the operation identifier.

### 6.4. Combined stock across warehouses is not yet an executable plan

Warehouse A having 1 and warehouse B having 1 does not necessarily fulfill an order needing 2 if contracts forbid split shipments. The system must build a valid warehouse plan and claim exact quantities at each warehouse.

If splitting is allowed, allocate parts summing to total demand and reserve each part truly. Changing warehouses or plans later must release and claim quantities under a controlled protocol; do not simply update a `warehouse_id` field on the order while keeping the old guarantee.

## 7. Hold lifecycle and once-only release

### 7.1. State decides who still holds rights over quantities

A reservation needs at minimum an identifier, tenant, customer or delegated principal, order, cart version, inventory keys, quantities, expiration, status, and version.

Reference diagram for a quantity portion handled as a whole:

```mermaid
stateDiagram-v2
    [*] --> HELD
    HELD --> COMMITTED: Confirm order and move R to A
    HELD --> RELEASED: Cancel hold and reduce R
    HELD --> EXPIRED: Process expiration and reduce R
    COMMITTED --> CANCELLED: Cancel before ship and reduce A
    COMMITTED --> SHIPPED: Ship goods, reduce S and A
```

The diagram does not include partial shipments or partial returns. Those flows require separate consumed, shipped, cancelled, and returned quantities; do not transition the entire reservation to a terminal state when only part was processed.

In the illustrative model, order confirmation moves `R` to `A` before sending the external payment command. Already-allocated portions no longer belong to the hold-expiration job. If a product chooses to commit stock after payment, a different protocol is needed to protect the hold and payment state until a result arrives.

### 7.2. State transition and balance update must be atomic

Example of releasing a reservation:

```text
BEGIN
  Verify operation permission or internal job identity.
  Lock related records in shared lock order.
  Read quantity, inventory keys, state, and version from storage.
  If already RELEASED/EXPIRED: return old result, do not reduce R again.
  If already COMMITTED: do not proceed through hold-release flow.
  If expiring: sample authoritative time after lock waits.
  Transition HELD to RELEASED or EXPIRED conditioned on state/version.
  Decrement R by exact original quantity on related balances.
  Write movement ledger and required events.
COMMIT
```

The released quantity must come from the locked reservation, not from a `quantity` sent by the customer in a cancel command. If an update fails to match expected rows or conditions, roll back and investigate the cause; never let state and balances diverge.

An expiration job and a confirmation request contending on a reservation must yield only one winning state transition. If confirmation wins, the job must not decrement its `R`. If expiration wins, the request must not create `A` from already-released stock.

In particular, `reserved_qty >= q` on the aggregate balance does not prove a specific reservation still has consumption rights. `R` may belong to someone else. Verify the exact reservation's state and update related balances in the same transaction.

### 7.3. Expiration must not depend solely on job speed

An overdue reservation must not be newly confirmed merely because the job has not updated its status yet. The confirmation step must check both state and time per policy.

Conversely, an overdue reservation not yet atomically released still occupies quantity in `R`. It can be reclaimed on demand or by job, but that quantity must not be treated as free before completing the state transition and balance update.

TTL is set when the reservation succeeds. Retries return the old reservation; do not reset creation or expiration timestamps on every call. If extensions are permitted, recheck permissions, conditions, and total hold duration limits.

### 7.4. Cart changes must not unintentionally retain both old and new commitments

When a cart increases from 2 to 3 units, 1 more can be claimed via a conditional update in a transaction synchronized with the reservation change. Decreasing from 3 to 2 releases exactly 1. Changing SKUs or warehouses requires a controlled replacement plan.

Do not let each cart version create a new reservation while forgetting the old one. If the entire reservation group must be replaced, model replacement links and explicit success/rollback rules. Across different databases, compensation protocols are required, ensuring an order is never confirmed without sufficient valid commitments.

## 8. Idempotency, payments, and late effects

### 8.1. Technical deduplication and business deduplication

A reserve request should carry an idempotency key in a scope such as `(tenant, principal, operationType, key)`. The server stores the normalized command fingerprint, processing status, and result:

- Same key, same content: return old result or in-progress status, do not increment `R` again.
- Same key, different SKU, quantity, or order version: return conflict.
- Two concurrent requests with the same key: the data store arbitrates execution rights via durable constraints.

Different keys do not mean two holds are both allowed. Business constraints are needed so an order line cannot hold multiple active reservations violating policy, such as locking by order, line version, and resource with an explicit reservation-generation model.

Once the idempotency key retention window expires, state and business identifiers must still prevent duplicate confirmation, shipping, or restocking. Never rely solely on a request-result cache.

### 8.2. Confirmation does not claim stock a second time

A valid `HELD` to `COMMITTED` transition uses the already-held quantity:

```text
R_new = R_old - q
A_new = A_old + q
S_new = S_old
```

Do not hold `q` an additional time before confirming. Also do not reduce `S` here if the model defines `S` as decreasing only upon shipping.

Duplicate confirmation webhooks or messages must reference the same order, reservation, and already-processed operation. A new event with a different ID describing the same business effect must not create a second allocation.

### 8.3. Uncertain payment outcomes need dedicated states

In a pre-payment allocation model, `HELD` TTL expiration does not release `A`. Orders have payment deadlines and separate cancellation workflows. If a payment call times out, you cannot assume the customer was not charged; verify or wait for an authoritative outcome before deciding to revoke the commitment.

If the system validly cancelled and allocated the goods to another order, a late payment-success webhook must not restore the old allocation via an unconditional `A` increment. It may attempt to re-allocate via a protected current-capacity claim, or process a cancellation/refund per contract. All paths must still preserve inventory invariants.

If choosing a model that holds stock until payment succeeds, the expiration task and payment result must coordinate through the same state decision. Never both release the hold for resale and later let an old callback consume it. Policy for in-flight payments must be designed upfront rather than relying only on a key TTL.

### 8.4. Shipping and restocking also require duplicate prevention

Shipping effects must bind to the shipment document, allocation line, and remaining shippable quantity. Duplicate shipment messages must not decrement `S` and `A` again. Cancelling already-shipped items must not go through decreasing `A` for unshipped stock.

A refund does not mean physical goods returned to the sellable pool. Increase `S` only after receiving and sellable-eligibility inspection complete. Cap restocked quantities to valid received quantities and deduplicate by return receipt line; never derive sellable quantities from refund amounts.

## 9. Multiple services, multiple channels, and distributed stock pools

### 9.1. Choosing the authority to commit stock

Web, mobile apps, POS, marketplaces, and internal jobs must use the same pool-allocation service or separate non-overlapping allocation quotas. If each channel merely syncs stock every few seconds and independently accepts orders against that full number, total commitments can exceed stock before synchronization.

Caches and read models can serve display. An "in stock" notice is point-in-time information, not a reservation. Confirmation APIs must obtain proof of successful hold or allocation from the authority.

### 9.2. Local transactions do not span all services

If `order-service` and `inventory-service` have separate databases, a transaction in `order-service` cannot roll back committed changes in `inventory-service`. One possible protocol:

1. Order creates a reserve command with a stable operation ID.
2. Inventory checks, claims quantity, and durably stores the reservation.
3. Order saves the result reference before announcing stock assurance.
4. If the next step cannot complete, use an idempotent release command or an appropriate expiration workflow.

Losing the response at step 2 does not prove reservation failed. Query with the same identifier or resend the same operation rather than creating a new reservation.

Writing balances, reservations, and an outbox in the `inventory-service` transaction enables publishing events from committed data. [AWS Prescriptive Guidance on transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) describes solving the gap between database writes and notifications; consumers must still handle message redelivery. An outbox does not create an atomic transaction across two databases.

### 9.3. Splitting selling quotas must conserve the total

If selling independently across regions or during network partitions is needed, committable stock can be split into separate quotas. For example, with 100 uncommitted units, region A gets permission to sell 60 and region B gets permission to sell 40. Each region commits only within its own remainder, never both treating 100 as its own.

Transferring quota from A to B must ensure the old quota cannot continue being spent after the new quota is granted. Account for committed quantities, remaining allocatable quota, and in-flight transfers; never revoke a region's quota and re-grant it merely because that region temporarily lost connectivity.

This is an architectural trade-off involving availability and sell-through. Oversell prevention cannot be strictly guaranteed on a shared pool via independent decisions based only on eventually synchronized balances without bounding each side's commitment rights.

### 9.4. Leases and fencing when using a temporary primary writer

If using leases to elect an allocation owner, prevent stale processes from continuing to write after losing their lease. A generation-increasing fencing token is useful only when the write target actually verifies and rejects stale generations.

A distributed lock with only a TTL, unverified at the inventory update site, is insufficient to protect data. With a database as the source of truth, conditional updates and constraints there are still required; never replace them with faith that "only one worker is running".

## 10. Preventing hold abuse and handling stock adjustments

### 10.1. Without overselling, stock can still be exhausted

A system can satisfy `R + A <= S` while letting one person create thousands of unpaid holds, preventing other customers from buying. This is a risk related to [OWASP OAT-021 — Denial of Inventory](https://owasp.github.io/www-project-automated-threats-to-web-applications/assets/oats/EN/OAT-021_Denial_of_Inventory): tying up finite goods or capacity without completing transactions.

Appropriate limits must also be designed:

- Max hold quantity per SKU, order, customer, and risk scope.
- Active reservation count and maximum allowed total hold duration.
- Hold only at business-meaningful steps, rather than on every view or add-to-cart.
- No indefinite extensions via retries, heartbeats, or cart version churn.
- Rate limiting on create/cancel, paired with tracking repeated hold-and-abandon behavior.
- Releasing invalid holds via the proper state protocol.

If per-customer limits must also hold under concurrency, check the limit counter inside the transaction or an appropriate arbitration mechanism; reading "customer currently has 0 holds" and writing independently still leaves the same gap.

Account limits do not automatically guarantee per-person limits across multiple accounts. Anti-abuse controls should match the sales flow and permitted data, without replacing the inventory enforcement layer.

### 10.2. Downward adjustments must not ignore committed stock

If `S = 10`, `R = 2`, `A = 7`, a normal operation decreasing `S` to 8 violates the invariant. Adjustment flows require permissions, reasons, business references, and handling for impacts on existing commitments.

If cycle counts find physical stock was lost or damaged, the system cannot make the shortage vanish via a constraint. Record the counted quantity and shortfall, block new commitments in the affected scope, resolve at-risk allocations, and adjust ledgers per workflow. When the normal model can no longer represent reality, an explicit shortage state or exception ledger is needed.

Do not invent phantom stock, delete reservations, or edit `allocated_qty` to make the balance table look valid. Those actions can conceal the very orders that are short on goods. Oversell prevention guarantees apply to new commitments based on accurately recorded supply; they do not eliminate physical discrepancies outside the system.

Receiving, return receipts, transfers, and cycle counts are all resource-mutating paths needing duplicate prevention. Transfers do not create stock in both places; the receiving side only gains sellability per receiving status or an explicitly defined in-transit model.

### 10.3. Backorders must be a separate policy

If backorders or pre-orders are allowed, represent future capacity, quotas, delivery dates, and corresponding commitments explicitly. Do not disable stock checks for a SKU while still displaying it as on-hand stock.

A client-sent `allowOversell=true` flag is not an approval. Intentional exceptions must be configured and checked on the server, with clear permissions and scope; such orders must be distinguished from orders backed by current stock.

## 11. Testing to prove quantity conservation

### 11.1. Minimal concurrency case

Set `S = 1`, `R = 0`, `A = 0` for a test SKU, with no other receipts/shipments or releases. Two customers use two independent commands to both reserve 1. Coordinate the requests to contend near the write point using a test synchronization mechanism.

Expectations:

```text
At most one reserve command succeeds.
S = 1, R = 1, A = 0 if one hold succeeded and has not progressed further.
Only one valid reservation holds that unit.
No order is told stock is guaranteed if its hold failed.
```

Do not check only that the database has no negative numbers. Reconcile confirmed order counts, reservations, and ledger effects too.

This can be scaled to 10 items and 100 requests holding one item each. With no new supply or releases, total successful holds must not exceed 10. If operational errors or incomplete requests occur, successes may be fewer than 10; selling out is a separate metric from not overselling.

### 11.2. Abuse and fault test matrix

The cases below are for test environments with simulated warehouse, order, and payment components:

| Scenario | Outcome to verify |
| --- | --- |
| Read stock first then send concurrent checkouts | Final decision is still arbitrated by actual claimed quantity |
| Negative, 0, oversized, or addition-overflow quantity | Rejected; does not inflate stock or create holds |
| Multiple lines repeating SKU past limit | Aggregated before checking |
| Bundle and standalone item sharing component | Same unit of component is not consumed twice |
| Use another customer's or tenant's reservation | Rejected before changing state or balances |
| Alter warehouse to unauthorized scope | Cannot use stock outside permitted plan |
| Retry same key after lost response | Same result and reservation, `R` does not increase |
| Different key for same business unit | Does not create rule-violating duplicate active holds |
| Error after incrementing `R`, before writing reservation | Full rollback, no orphaned holds |
| Cart needs A and B, B is out of stock | Does not leave A held if policy requires all-or-nothing |
| Two threads acquire multiple locks in opposite order | Deadlock detected/handled; retry does not multiply effects |
| Confirm and expire run concurrently | Only one valid state transition; not both allocated and released |
| Expiration job lags | Expired hold not confirmed; stock resold only after atomic release |
| Stale callback after stock allocated to another order | Does not unconditionally restore allocation |
| Duplicate ship, cancel, or return receipt | Does not subtract or add quantity multiple times |
| Cache reports in stock but source depleted | No commitments created beyond authoritative supply |
| Downward adjustment and new hold run concurrently | Respects same invariant and shortage-handling policy |
| Old primary process continues after losing lease | Write target rejects stale-generation writer |
| Two sales channels draw from same last unit | Total commitments across all channels never exceed pool or granted quotas |

Transaction and concurrency tests must use the actual database mechanism deployed; mock repositories cannot prove locking and isolation levels work. Use barriers, latches, or controlled breakpoints to reproduce contention rather than merely spawning more threads and hoping a bug appears.

### 11.3. Properties and state sequences

For every step in a valid hold, confirm, cancel, and ship sequence:

```text
S >= 0, R >= 0, A >= 0
R + A <= S
R equals active held reservation quantity in detail ledger
A equals unshipped, uncancelled allocated quantity
Replaying the same operation does not mutate balances a second time
Ended reservations do not regain consumption rights
```

Generate event sequences with varied arrival orders, duplicate operations, mid-step failures, and differing quantities. For quantity transitions, verify both before/after states and effects:

- Holding decreases `V` by exact `q`.
- Confirming shifts `R` to `A`, leaving `V` unchanged.
- Valid releasing increases `V` by exact `q` once.
- Shipping exact allocated stock reduces both `S` and `A`, creating no extra `V`.
- A refund alone does not increase `S`.

## 12. Movement ledger, reconciliation, and recovery

### 12.1. Retaining evidence for every change

An effect record should include operation ID, tenant, warehouse, SKU, reservation or allocation, order, effect type, quantity, timestamp, acting principal, and version reference. Depending on design, deltas of `S`, `R`, `A` can be stored to explain quantity shifts.

Sources such as receipts, shipments, return receipts, and cycle counts need their own deduplication identifiers. A message `event_id` is not always the business-effect identifier; two distinct events can describe the same shipment document.

History exists for reconstruction and investigation and should not be silently edited to match summary tables. Access and adjustments must be restricted by role, tenant, and warehouse. Never let customer-facing APIs write inventory deltas directly.

### 12.2. Reconciling across matching scopes and data snapshots

Useful checks:

```text
reserved_qty = sum of HELD quantities still holding stock
allocated_qty = sum of committed quantities awaiting shipment after valid adjustments
sellable_qty = opening stock
               + eligible receipts
               + eligible received returns
               - actual shipments
               + signed valid adjustments
```

Formulas must use complete history matching the deployed model. Do not compute `R` solely from holds with `expires_at > now` if overdue records have not yet been atomically released.

Snapshot or read data at a consistent boundary. Reading summary tables and then reading details after another transaction transitioned state can produce false discrepancies. Across multiple services, record completeness and lag of each source before concluding missing data is a violation.

Monitor ledger drift, committed quantities lacking valid holds or allocations, duplicate effects, overdue holds, lock wait times, deadlocks, out-of-stock failure rates, and anomalous hoarding holds. A system with zero alerts because it stopped ingesting data is not proof of no overselling.

### 12.3. Recovery must not invent phantom supply

If summary and detail tables diverge, identify committed effect sources and current state before fixing. It may be necessary to pause new commitments in the affected scope, investigate transactions, and run authorized, reasoned, idempotent adjustment commands.

Never arbitrarily set `reserved_qty = 0`, release all pending orders, or increase `sellable_qty` to make checks pass green. Those shortcuts can re-allocate already-committed stock to other customers. After remediation, reconcile again and retain before/after history with action references.

## 13. Oversell prevention implementation checklist

- [ ] Identify exact inventory pool key: SKU, warehouse, tenant, and counting unit.
- [ ] Clearly define `S`, `R`, `A`, available quantity, and deduction milestones for each.
- [ ] All commitment paths use proven atomic updates or allocation protocols.
- [ ] Balances, reservations, orders, and related history stay consistent in transactions or distributed protocols.
- [ ] Object-level permissions and quantity inputs are validated server-side.
- [ ] Demand is aggregated after SKU and bundle resolution; overflow detection is in place.
- [ ] Multiple resources have consistent lock ordering and clear all-or-nothing/partial policies.
- [ ] Confirm, expire, cancel, ship, and return-receipt have duplicate-safe state transitions.
- [ ] Retries and unknown outcomes are handled via durable identifiers.
- [ ] Caches, replicas, and eventual sync do not independently grant claims over the same full stock.
- [ ] Late payments do not resurrect expired holds or revoked allocations.
- [ ] Hoarding limits, shortage adjustment flows, and separate pre-order policies exist.
- [ ] Concurrency tests, mid-transaction faults, and balance-to-ledger reconciliations exist.

Preventing overselling means guaranteeing every new commitment claims a valid portion of supply and that portion is not simultaneously committed elsewhere. Invariants must hold across the entire inventory lifecycle, including retries, expirations, cancellations, and late-arriving events.
