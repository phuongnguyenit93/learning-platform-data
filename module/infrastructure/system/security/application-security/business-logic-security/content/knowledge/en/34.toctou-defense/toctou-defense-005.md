# Inventory recheck: rechecking stock at the reservation point

## 1. Purpose and scope

In the **TOCTOU Defense** chapter, inventory recheck is re-verifying stock conditions right at a business-effective operation, such as reserving stock for checkout. TOCTOU, short for *time of check to time of use*, occurs when state changes between checking and using the check result.

A product page showing “1 item left” reflects data at a single point in time. When the buyer clicks Place Order, another request may already have reserved that item. Simply repeating a stock read at the top of the API is still insufficient: the gap between the fresh read and the subsequent write can still be exploited.

Within the business logic protection scope of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, this lesson focuses on three tasks:

- Turning the rule “never reserve or oversell beyond stock” into an atomically enforced condition.
- Binding inventory changes to the exact order, authorized subject, state, and transaction.
- Preventing duplicate requests, repeated callbacks, or expiration races from reserving, deducting, or restocking multiple times.

The walkthrough example is a checkout service using a relational database as the authoritative inventory source. Illustrative SQL statements use named parameters for readability; JDBC examples use `?`. When implementing, use the syntax, timestamp types, and conflict-handling rules appropriate for your DBMS.

## 2. Define invariants before writing code

For each `(warehouse_id, sku_id)` pair, define:

| Quantity | Meaning in this lesson |
| --- | --- |
| `on_hand` | Total stock managed by the system for the sales flow, including reserved units |
| `reserved` | Total quantity currently held by reservations in the `ACTIVE` state |
| `available` | Additional quantity available to reserve, computed as `on_hand - reserved` |

This lesson deducts `on_hand` upon sale confirmation. If a business deducts stock only at warehouse dispatch, add a state or metric for committed-but-unshipped stock; do not use this simplified model as-is to represent the entire physical warehouse.

Invariants to protect at committed transaction boundaries:

```text
0 <= reserved <= on_hand
available = on_hand - reserved
reserved = sum of quantity across reservation items belonging to ACTIVE reservations

Reserve q:   reserved := reserved + q, only when q > 0 and available >= q
Confirm q:   on_hand := on_hand - q; reserved := reserved - q
Release q:   reserved := reserved - q
```

The reservation-sum equality applies within the same warehouse and SKU scope, assuming all stock-holding flows go through this model. A reservation past `expires_at` that still carries `ACTIVE` continues to occupy `reserved` until the expiration transaction actually commits. Changing UI calculations based on time without updating the reservation ledger causes the counters to diverge.

Invariants also cover identity and state:

- A reservation may hold stock only once, even if the client resends requests.
- A reservation has only one terminal outcome: `CONFIRMED`, `RELEASED`, or `EXPIRED`.
- Quantities used to confirm or release must come from stored reservation items, never re-read from callback bodies.
- Callers must have authority on the corresponding order and tenant; knowing `order_id` or `reservation_id` does not grant operation permission.

## 3. Why read-then-update still fails?

The following snippet looks like it “rechecks stock” yet still leaves a TOCTOU window open:

```java
long available = repository.readAvailable(warehouseId, skuId);
if (available >= quantity) {
    repository.increaseReserved(warehouseId, skuId, quantity);
    return ACCEPTED;
}
return OUT_OF_STOCK;
```

Suppose `on_hand = 1`, `reserved = 0`, and two requests try to reserve one item:

| Step | Request A | Request B |
| --- | --- | --- |
| 1 | Reads `available = 1` | |
| 2 | | Reads `available = 1` |
| 3 | Reserves 1 item | |
| 4 | | Proceeds to reserve 1 based on stale read |

If both increments are recorded, total reserved becomes 2 when only 1 item exists. If the application overwrites `reserved` computed from the stale snapshot, a lost update can occur: the counter stays at 1 while two reservations were accepted. Both violate business rules.

The following changes do not fix the bug on their own:

- Wrapping both statements in a transaction while still using normal reads under an isolation level that allows this race.
- Adding another read from cache or replica right before writing.
- Disabling the order button after the first click.
- Using `synchronized` or an in-memory lock on one instance when the service runs multiple instances.

What must be protected is the combined decision to **check and claim stock**, not merely the number of data reads.

## 4. Put the stock condition inside the update statement itself

With the simple counter model, reserving stock can be expressed via a conditional statement:

```sql
UPDATE inventory
SET reserved = reserved + :quantity
WHERE warehouse_id = :warehouse_id
  AND sku_id = :sku_id
  AND :quantity > 0
  AND on_hand - reserved >= :quantity;
```

The application accepts the reservation only when exactly one row is updated. The table's primary key ensures the warehouse and SKU pair identifies a unique row.

| Outcome | Interpretation |
| --- | --- |
| 1 row updated | Stock claimed within the current transaction; the entire transaction must still commit |
| 0 rows updated | No matching stock row or stock condition unmet; must not produce a successful reservation |
| Lock, deadlock, or serialization error | Transaction hit contention; handle rollback and retry policy, do not treat as out-of-stock |

This pattern relies on the database's write mechanics: modifications to the same row are coordinated, and the predicate is evaluated against the row version the update is permitted to modify. Depending on isolation level and engine, a competing transaction may wait, update 0 rows, or abort due to conflict. Handle all those outcomes explicitly.

The inventory decision point lies in the conditional `UPDATE`. Stock reservation may be announced only after the transaction containing that statement commits successfully. Never return “reserved” immediately after an `available` read or before commit.

Predicates must use warehouse and SKU keys determined by the server under allocation rules. Clients must not arbitrarily choose a warehouse to bypass quotas or sales eligibility.

## 5. Minimal data model for the reservation lifecycle

Counters enable atomic stock claiming; the reservation ledger tracks who holds stock and which quantities each state transition must update.

```sql
CREATE TABLE inventory (
    warehouse_id VARCHAR(64) NOT NULL,
    sku_id VARCHAR(64) NOT NULL,
    on_hand BIGINT NOT NULL,
    reserved BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (warehouse_id, sku_id),
    CHECK (on_hand >= 0),
    CHECK (reserved >= 0 AND reserved <= on_hand)
);

CREATE TABLE stock_reservation (
    reservation_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    actor_id VARCHAR(64) NOT NULL,
    order_id VARCHAR(64) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    status VARCHAR(16) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    UNIQUE (tenant_id, actor_id, idempotency_key),
    UNIQUE (tenant_id, order_id),
    CHECK (status IN ('ACTIVE', 'CONFIRMED', 'RELEASED', 'EXPIRED')),
    CHECK (expires_at > created_at)
);

CREATE TABLE stock_reservation_item (
    reservation_id VARCHAR(64) NOT NULL,
    warehouse_id VARCHAR(64) NOT NULL,
    sku_id VARCHAR(64) NOT NULL,
    quantity BIGINT NOT NULL,
    PRIMARY KEY (reservation_id, warehouse_id, sku_id),
    FOREIGN KEY (reservation_id)
        REFERENCES stock_reservation (reservation_id),
    FOREIGN KEY (warehouse_id, sku_id)
        REFERENCES inventory (warehouse_id, sku_id),
    CHECK (quantity > 0)
);
```

Timestamps must be represented consistently, such as in UTC; specific column types depend on the DBMS. `actor_id` comes from authenticated identity and `tenant_id` from verified context—never directly trust identically named fields sent by the client.

This design chooses **one reservation lifecycle per checkout order**: the `(tenant_id, order_id)` constraint prevents using a different idempotency key to reserve more stock for the same order. Once a reservation has terminated, a retry purchase must go through a valid flow creating a new checkout session. If the product allows sequential reservations on the same order, model `checkout_attempt` or order versions with matching constraints; do not drop constraints hoping idempotency keys cover all cases.

`request_fingerprint` represents the canonical meaningful content of the request, such as order ID, cart version, and aggregated SKU-quantity list. Never hash raw JSON when field order or line order is insignificant. Same key with different content must be rejected, never silently applying the new content.

`CHECK` constraints guard local row bounds. They do not automatically ensure `reserved` equals the sum of reservation items, check object permissions, or replace application transactions.

## 6. Reservation workflow inside a single transaction

Before opening the transaction, the service authenticates the caller, bounds request size, and normalizes quantities. Those checks do not yet grant stock reservation; mutable permissions and states must still be verified at the effective operation.

The flow below is pseudocode illustrating transaction boundaries and effect order:

```text
validate_and_normalize(request)
derive_actor_and_tenant_from_authenticated_context()

BEGIN TRANSACTION

  lock_and_load_order(tenant_id, order_id)
  verify_object_permission(actor_id, order)

  existing = find_reservation_by_scoped_idempotency_key()
  if existing exists:
      verify_same_request_fingerprint(existing, request)
      COMMIT
      return persisted_result(existing)

  verify_order_is_open_and_cart_version_matches()
  verify_order_has_no_existing_reservation()
  choose_warehouse_and_build_authoritative_item_list()

  INSERT stock_reservation(status = ACTIVE, expires_at = server_policy)

  for item in items_sorted_by(warehouse_id, sku_id):
      affected = conditional_inventory_reserve(item)
      if affected != 1:
          ROLLBACK
          return reservation_not_created
      INSERT stock_reservation_item(item)

  update_order_to_reserved_with_expected_state_and_version()
  verify_order_update_affected_exactly_one_row()
  append_outbox_event_if_downstream_notification_is_required()

COMMIT
return persisted_reservation_result
```

Locking the order in the example keeps ownership, state, and order version stable during the transaction. This is a condition of the model: every path modifying the same order must follow corresponding locking or versioned updates. If permissions reside in an ACL record that can be revoked independently, protect that permission source as well per system policy; locking only the order row does not lock all authorization sources.

Checking for an existing reservation precedes the “order must be open” check so a retry can receive the prior result even though the first attempt moved the order to reserved. Every path returning old results must still check current object access permission.

Pre-lookup does not eliminate duplicate-creation races. If two requests do not see each other's reservation, unique constraints remain the final backstop. Upon unique violation, roll back the current transaction and read the committed result in a new transaction, verifying tenant, actor, order, and fingerprint before returning. If the conflict comes from the order ID already having a reservation under another key, handle per the “order already reserved” rule—do not treat it as a new reservation.

All inventory rows, reservation, items, and order state in the example must reside in the same local transaction. Never insert the reservation in transaction 1 and increment `reserved` in transaction 2. A process crash between two commits leaves state from which safe inference is impossible.

If any item lacks stock, roll back the entire transaction, including items updated earlier. An outbox record, if used, is also written inside this transaction; event dispatch happens after commit, and consumers must handle duplicates.

## 7. Java example: conditional single-row stock reservation

The following JDBC helper performs only the stock-claiming step for one SKU. It requires a transaction managed by an orchestration layer above; calling the helper alone does not create the full reservation lifecycle.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class InventoryRepository {
    private InventoryRepository() {}

    public static boolean tryReserve(
            Connection transaction,
            String warehouseId,
            String skuId,
            long quantity) throws SQLException {

        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (transaction.getAutoCommit()) {
            throw new IllegalStateException("an explicit transaction is required");
        }

        String sql = """
            UPDATE inventory
            SET reserved = reserved + ?
            WHERE warehouse_id = ?
              AND sku_id = ?
              AND ? > 0
              AND on_hand - reserved >= ?
            """;

        try (PreparedStatement statement = transaction.prepareStatement(sql)) {
            statement.setLong(1, quantity);
            statement.setString(2, warehouseId);
            statement.setString(3, skuId);
            statement.setLong(4, quantity);
            statement.setLong(5, quantity);

            int affected = statement.executeUpdate();
            if (affected > 1) {
                throw new IllegalStateException("inventory key is not unique");
            }
            return affected == 1;
        }
    }
}
```

The example uses Java 17+ text blocks. The calling layer must validate SKU eligibility, quantity limits per policy, order permission, and allocation warehouse. When the helper returns `false`, the caller rolls back the entire reservation attempt. On SQL exceptions, also roll back before returning errors or retrying per policy.

Never catch all exceptions and return `true`, never ignore the return value of `executeUpdate()`, and never commit partial SKUs if the checkout contract requires reserving all items.

## 8. Multi-SKU carts and concurrency mechanism choices

### 8.1. Normalize before claiming stock

A client can send the same SKU across multiple lines, e.g., two lines each with `quantity = 3`. If the per-order limit is 5 and checks run per line, a total request of 6 could bypass policy.

Normalization steps must be clear:

1. Validate data types and reject non-integer, zero, or negative quantities.
2. Merge lines with the same SKU and allocation scope using overflow-checked addition.
3. Enforce limits on merged totals, including per-SKU, per-order, per-buyer, or per-campaign caps if any.
4. Server selects warehouses per policy, builds the final allocation list, then sorts by a consistent key.
5. Claim stock for the entire list in one transaction and accept only if every line succeeds.

Do not use floating-point numbers to count discrete items. If merchandise units allow fractions, use exact numeric types and define unit, quantity step, and consistent rounding rules.

### 8.2. Reduce deadlocks via consistent lock ordering

Two checkouts may contain the same two SKUs in opposite order. If transaction A updates X then Y while B updates Y then X, each may hold a lock the other needs.

Sorting by `(warehouse_id, sku_id)` before updating reduces this risk. Confirmation, cancellation, and expiration flows should also use the same order for inventory. Since the system also locks orders and reservations, establish ordering conventions for those record types as well; sorting SKUs alone does not eliminate all deadlocks.

When the engine aborts a transaction due to deadlock or serialization failure, retry with a bounded limit on **the entire transaction**, using a fresh transaction and appropriate backoff. Never rerun just the last SQL statement inside a failed transaction. Each retry must re-read authoritative state and pass through idempotency checks.

### 8.3. When to use pessimistic locking or versioning?

| Mechanism | How it is applied | Conditions for correctness |
| --- | --- | --- |
| Conditional `UPDATE` | Check stock sufficiency right inside the `reserved` increment | Check affected row count, handle conflicts, commit alongside reservation ledger |
| Lock rows before reading | Lock inventory via mechanisms like `SELECT ... FOR UPDATE`, read, decide, then write | Hold locks until commit, use same transaction, protect exact relevant rows |
| Optimistic locking | Read `version`, update conditionally on unchanged version, increment version on success | On zero-row update, re-read and re-evaluate; never reuse decisions from stale snapshot |
| Serializable | Let the engine detect or prevent invalid execution schedules | Must still express all rules, handle aborted transactions, keep external effects outside retries |

A versioned update example must still constrain stock quantity:

```sql
UPDATE inventory
SET reserved = reserved + :quantity,
    version = version + 1
WHERE warehouse_id = :warehouse_id
  AND sku_id = :sku_id
  AND version = :expected_version
  AND :quantity > 0
  AND on_hand - reserved >= :quantity;
```

This statement assumes the schema is extended with a `version` column and every inventory-updating flow increments the version by the same convention. It is an alternative design, not a column already present in the minimal schema above.

If a rule spans multiple rows—such as “a customer's total promotional items per day must not exceed 2”—locking a single inventory row is insufficient to protect that rule. You need a quota record updated atomically, appropriate locks, or an isolation level protecting the exact dataset involved.

## 9. Confirm, cancel, and expire must contend on the same state

Simple reservation lifecycle:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Reserve full stock and commit
    ACTIVE --> CONFIRMED: Eligible to confirm before deadline
    ACTIVE --> RELEASED: Valid cancellation
    ACTIVE --> EXPIRED: Expiration processing
    CONFIRMED --> [*]
    RELEASED --> [*]
    EXPIRED --> [*]
```

In this lifecycle, there is no edge from `EXPIRED` to `CONFIRMED`, or from `CONFIRMED` to `RELEASED`. Returning goods after a completed purchase is a separate business workflow requiring its own invariants and idempotency.

### 9.1. Confirming a sale

After checking caller permission and business conditions, the confirmation flow must win the state transition via a conditional update:

```sql
UPDATE stock_reservation
SET status = 'CONFIRMED'
WHERE reservation_id = :reservation_id
  AND tenant_id = :tenant_id
  AND status = 'ACTIVE'
  AND expires_at > :db_now;
```

`:db_now` in examples is the authoritative timestamp used to decide state transitions, taken from the database's time mechanism. Never use client clocks or timestamps from the start of a long-running job. Verify whether the engine's time function returns transaction start time or current statement time to implement expiration policy accurately.

Only the flow that updates one row may proceed to move that reservation's stock from reserved to sold:

```sql
UPDATE inventory
SET on_hand = on_hand - :quantity,
    reserved = reserved - :quantity
WHERE warehouse_id = :warehouse_id
  AND sku_id = :sku_id
  AND :quantity > 0
  AND reserved >= :quantity
  AND on_hand >= :quantity;
```

`quantity`, warehouse, and SKU must come from the reservation's stored immutable items. All state transitions, inventory updates, and order updates reside in the same transaction. If any inventory update affects other than one row, roll back everything, log an invariant incident, and investigate; never confirm an order partially.

There is no need to check `available >= quantity` again here: the order's stock is already inside `reserved`. For instance, `on_hand = 1`, `reserved = 1`, `available = 0` still allows the reservation holding 1 item to confirm the sale. What needs checking is ownership of the reservation, state, and invariants of that reservation.

A duplicate confirmation request seeing `CONFIRMED` can receive the stored result after verifying the exact operation and permissions. It must not rerun the stock deduction. If the state is `RELEASED` or `EXPIRED`, never return a response as if confirmation just succeeded.

### 9.2. Releasing stock on cancellation or expiration

The expiration flow uses a symmetric condition:

```sql
UPDATE stock_reservation
SET status = 'EXPIRED'
WHERE reservation_id = :reservation_id
  AND tenant_id = :tenant_id
  AND status = 'ACTIVE'
  AND expires_at <= :db_now;
```

A valid cancellation flow transitions `ACTIVE` to `RELEASED` via a similar conditional statement after checking permissions and cancellation policy. Only the party winning the transition releases each item's held quantity:

```sql
UPDATE inventory
SET reserved = reserved - :quantity
WHERE warehouse_id = :warehouse_id
  AND sku_id = :sku_id
  AND :quantity > 0
  AND reserved >= :quantity;
```

Releasing does not increment `on_hand`, because creating the reservation never deducted it. Incrementing `on_hand` here would fabricate nonexistent stock in the model.

The state transition and all releases must also share one transaction. If the job crashes before commit, both roll back. If the job crashes after commit, retries see the reservation already terminated and do not release again.

### 9.3. Confirm vs. expire race

Suppose a confirmation callback and an expiration job target the same reservation simultaneously:

| State-acquisition outcome | Valid behavior |
| --- | --- |
| Confirm meets conditions and wins | Sale confirms once; expiration job does not release |
| Expire wins | Stock released once; callback must not take stock from expired reservation |
| One transaction rolls back | The other transaction can proceed per committed state and time conditions at execution |

Never follow the sequence “read `ACTIVE`, call external service, then unconditionally write new state”. Both parties could have read `ACTIVE`; the conditional state transition arbitrates who has the right to alter stock.

The example chooses the policy of checking expiration at the state-claiming step. A confirmation that validly claimed authority before deadline may commit after deadline due to processing time. If the business requires a different milestone, document and design it explicitly; never implicitly assume HTTP response time is when hold or confirmation authority is granted.

## 10. Idempotency and payment boundaries

### 10.1. Retrying requests must not create extra effects

A common scenario is DB commit succeeding while the HTTP connection drops before the client receives the response. The client resends the same request; the service must find the stored reservation and return the corresponding result.

Rules to uphold:

- Idempotency keys are scoped by tenant and subject; never share a global keyspace that leaks another user's results.
- Same key and same canonical content return the same reservation with its originally granted expiration; never extend TTL merely due to replay.
- Same key with different fingerprint is rejected as a request conflict.
- Different key for the same order remains subject to the checkout lifecycle uniqueness rule.
- Failures or disconnects near commit must be looked up by the same operation identity; never assume the transaction never happened.

In the minimal schema, reservation and inventory both roll back on reservation failure, so there is no persistent record of out-of-stock failures. If the API contract requires replaying initial error responses too, add an idempotency-outcome storage model with explicit states. Never mark a reservation successful just to store an error response.

Idempotency stops repeated effects of the same operation, yet one user can create many key-distinct valid checkouts. Hoarding inventory via bulk orders must be controlled using active-reservation caps, per-buyer quantity limits, expirations, and anti-abuse policies. Contended caps must also be protected atomically.

### 10.2. Payment and database do not share one transaction

Never hold DB locks while waiting for user OTP entry or a network payment call. A local transaction cannot automatically roll back side effects already executed at the payment service.

One implementation direction is:

1. Create the reservation in a short transaction, returning actual post-commit expiration.
2. Execute the payment step with a stable operation ID so the payment side can deduplicate.
3. Upon valid payment proof or authorization, try transitioning the still-valid reservation to `CONFIRMED` in a short transaction.
4. If the reservation already expired or was canceled, apply appropriate compensation—such as voiding authorization or refunding captured funds—with dedicated idempotency and failure tracking.

The order of charging, confirming stock, and confirming the order depends on the payment gateway contract and product policy. Regardless of order chosen, payment success does not automatically prove authority to use an expired reservation. Never “just deduct stock anyway” to accommodate a late callback.

If orders and inventory live in separate databases, the transaction boundary above no longer spans both. You then need an inter-service reservation protocol, intermediate states, durable events, and compensation. Each side must still enforce invariants atomically on its own data; calling two APIs sequentially does not create a single transaction.

## 11. Other paths must preserve the same invariants

### 11.1. Caches, replicas, and product screens

Caches or read replicas can serve display needs and reject clearly ineligible requests early. They must not grant stock reservations based on potentially stale counts. Final decisions must go through the authoritative source and atomic claiming mechanism.

When disconnecting after commit, an immediate read from a lagging replica may miss the newly created reservation. Idempotency recovery flows need a read source with appropriate consistency guarantees; “not found on replica” is insufficient to conclude no effect occurred.

If displayed stock differs from checkout results, responses should inform the user that the quantity could not be reserved and prompt them to update their selection. Never silently swap SKUs, switch warehouses outside policy, or raise prices without an authorized flow.

### 11.2. Stock adjustments, restocks, and order cancellations

Inventory recheck loses meaning if an admin API can overwrite `on_hand` while ignoring reserved units. A delta-based adjustment needs appropriate conditions, for example:

```sql
UPDATE inventory
SET on_hand = on_hand + :delta
WHERE warehouse_id = :warehouse_id
  AND sku_id = :sku_id
  AND on_hand + :delta >= reserved;
```

This illustrates only the post-adjustment `on_hand` bound; the adjustment flow must also verify permissions, numeric bounds, approvals, and document idempotency. If a physical stocktake finds actual stock below reserved quantities, a workflow for handling shortages and affected reservations is needed. Never disable constraints or silently wipe reserved counts to force updates through.

Restocking, returns, cancellations, and data migrations must all agree on counter meanings. Specifically, canceling an `ACTIVE` reservation only releases `reserved`, whereas returning a `CONFIRMED` order is a distinct workflow; sharing a single “add stock back” operation easily fabricates duplicate inventory.

### 11.3. Object-level permissions and input validation

| Data or operation | Mandatory checks |
| --- | --- |
| `order_id`, `reservation_id` | Belongs to exact tenant, caller has object permission and state allows it |
| `warehouse_id`, `sku_id` | Within eligible sales scope; allocation plan determined by server |
| `quantity` | Proper numeric type, positive, no overflow, within limits after line merging |
| `expires_at` | Issued by server policy; client cannot extend it |
| Payment callback | Authenticate source, match transaction, order, amount, and currency from authoritative data |
| Release or confirm stock | Use stored quantities; never accept arbitrary new quantities from caller |

In the illustrative schema, warehouse IDs are assumed globally unique. If the system guarantees uniqueness of warehouse or SKU codes only within a tenant, add tenant to primary keys, foreign keys, and all corresponding query predicates.

Checking `quantity > 0` is a business security rule, not just input validation. If negative numbers are allowed, `reserved = reserved + quantity` could release another user's stock while keeping the counter non-negative. Sum constraints alone do not catch all semantically invalid requests.

Similarly, claiming stock does not prove valid pricing or completed approvals. Prices, discounts, order versions, and approval steps must come from trusted sources and be verified against their respective workflow states before finalizing.

## 12. Testing races and abuse scenarios

Testing aims to prove committed data states preserve invariants. Counting only HTTP success responses misses cases where an error was returned after reserving stock, or success was returned twice for two distinct effects.

### 12.1. Scenario matrix

| Scenario | Setup and actions | Expected outcome to verify |
| --- | --- | --- |
| Last-item race | Stock 1, two independent orders each reserve 1 | Only one reservation created successfully; `reserved = 1` |
| Many requests on small stock | Stock 5, twenty independent orders each reserve 1 | At most 5 reservations; if all reach completion with no infra failure, exactly 5 reservations |
| Concurrent replay | Same actor, order, key, and fingerprint | One reservation, one counter increment; valid responses reference that reservation |
| Payload changed on replay | Same key but changed quantity | Rejected; existing reservation and counter unchanged |
| Different key on same order | Two distinct keys reserving the same order | No extra reservation lifecycle created for that order |
| Wrong subject | Using someone else's order or reservation ID | No sensitive result read and no inventory change |
| Duplicate lines and bad quantities | Repeated SKU, negative, huge numbers, overflowing sum | Merged and checked properly or rejected; never reduces another order's holds |
| Multi-SKU cart missing one item | A sufficient, B short; A updated before B fails | Entire transaction rolls back; no reservation or hold remains from attempt |
| Duplicate confirmation | Resend same valid callback | `on_hand` and `reserved` deducted only once |
| Duplicate expiration | Two workers process same reservation | Stock released only once; counter never negative |
| Confirm races expire | Two transactions contend at deadline boundary | Only one terminal state commits; stock effects match that state |
| Error before commit | Inject failure after updating inventory but before commit | Once rolled back, no partial change remains |
| Lost response after commit | Drop HTTP connection post-commit, retry with same key | Returns stored result; does not reserve a second time |
| Concurrent stock adjustment | Reduce stock concurrently with a reservation | Never commits a state with `reserved > on_hand` |
| Deadlock or serialization failure | Induce controlled conflict then retry | Losing transaction rolls back; retry produces no duplicate effect |

### 12.2. Structuring meaningful concurrency tests

For the “last-item race” test, prepare an inventory row `on_hand = 1`, `reserved = 0` and two valid independent orders. Each worker must use its own connection and transaction against the same database the real system uses.

```text
prepare committed fixture
launch worker A and worker B on two separate transactions
bring both to a barrier right before the stock-claiming step
release barrier so both proceed together
wait for both transactions to finish or retry per policy

re-read committed data from authoritative source
assert ACTIVE reservation count = 1
assert on_hand = 1
assert reserved = 1
assert sum of ACTIVE reservation items = 1
assert no failed order is recorded as holding stock
```

Each order in this test uses a distinct idempotency key to genuinely test stock contention. Replay tests using the same key are separate tests verifying one-operation-one-effect constraints.

Never use `sleep` as the sole mechanism hoping two requests collide. Barriers or latches force execution schedules; timeouts catch hangs. Ensure enough concurrent connections, since a single-connection pool can accidentally serialize the test.

For expiration races, control time via test fixtures or test clock mechanisms. Test multiple state-acquisition orders and wait for processing to reach a terminal state. Do not force every run to have the same winner; what must always hold is never both selling and releasing the same stock.

### 12.3. Arithmetic verification after each outcome

For a SKU with initial stock `H`, total confirmed quantity `C`, total still-reserved quantity `R`, and no restocks or adjustments during the test:

```text
on_hand = H - C
reserved = R
available = H - C - R
available >= 0
```

For a single reservation holding `q`, the net effect on inventory must be:

| Final state | Change in `on_hand` | Change in `reserved` relative to pre-creation |
| --- | --- | --- |
| `ACTIVE` | 0 | `+q` |
| `CONFIRMED` | `-q` | 0 |
| `RELEASED` | 0 | 0 |
| `EXPIRED` | 0 | 0 |
| Creation failed and rolled back | 0 | 0 |

This table catches “double release”, “cancellation increases stock”, or “confirmed order still holds reserved stock”, even when HTTP status codes look right.

## 13. Operational monitoring and reconciliation

Business logs should correlate tenant, order, reservation, correlation ID, old and new states, SKU, warehouse, quantity, update outcome, and retry count. Never log payment tokens or authentication credentials.

Useful metrics include:

- Reservation failure rate due to insufficient stock, separated from transaction errors and infra errors.
- Deadlock counts, serialization failures, retry counts, and lock wait durations.
- Replay counts, fingerprint conflicts, and reservation-cap rejections.
- Overdue `ACTIVE` reservations alongside expiration processing lag.
- Callbacks arriving after reservation termination or inventory updates violating expectations.

Periodic reconciliation compares the `reserved` counter against the sum of items belonging to `ACTIVE` reservations, including overdue unreleased records. Comparisons must use a consistent snapshot; reading counters and ledgers at different instants can trigger false drift alerts while other transactions commit.

Detected discrepancies must lead to root-cause investigation and controlled remediation. A job resetting `reserved = 0` is not a safe fix: it can wipe valid orders' holds and open the path to overselling that stock.

## 14. Implementation checklist

- [ ] Clearly defined `on_hand`, `reserved`, stock deduction point, and warehouse/SKU scope.
- [ ] Stock sufficiency enforced inside the claiming operation, rather than relying on a detached read.
- [ ] All reservation paths check updated row counts and report success only after commit.
- [ ] Object permissions, order state, and cart version protected at effective boundaries.
- [ ] All SKUs, reservation ledger, and order state commit or roll back together within designed scope.
- [ ] Replays, different keys on the same order, and post-commit lost responses have deterministic handling.
- [ ] Confirm, cancel, and expire contend via conditional state transitions using stored quantities.
- [ ] TTL, quotas, and stock adjustments all pass through server-side policy.
- [ ] Concurrency and mid-flight failure tests exist, verifying both counters and reservation ledger.
- [ ] Consistent-snapshot reconciliation and discrepancy-handling procedures are in place.

Inventory recheck protects the business only when the decisive check is bound to an atomic stock-claiming operation. Reservations, state machines, and idempotency continue protecting the right to use that stock until confirmation or release, even amid concurrent requests, replays, and network failures.
