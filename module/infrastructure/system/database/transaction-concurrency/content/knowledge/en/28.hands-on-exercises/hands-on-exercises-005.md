# Designing Non-Overbooking Reservations Under Concurrent Load

A reservation system must ensure that the total reserved or sold quantity never exceeds the physically available quantity, even when thousands of requests target the same product within milliseconds. An error-prone approach is reading the remaining quantity with a `SELECT`, checking it in the application, and then issuing an `UPDATE`. Multiple transactions can read the same stale value and both conclude that sufficient stock remains.

To prevent overbooking, checking availability and updating quantities must be coordinated atomically in the database. For a single SKU, a concise and effective approach is a **conditional atomic update**: increment the reserved quantity only if the sufficiency condition still holds when the database performs the update. Another option is locking the inventory row with `SELECT ... FOR UPDATE`, re-reading the quantity inside the transaction, and then updating. For multi-SKU requests, you must lock in a consistent order and update all or roll back all.

A complete design must also handle duplicate requests, reservation expiration, payment confirmation, reservation cancellation, deadlocks/retries, and side effects in external systems. This lesson uses MySQL InnoDB as the primary example while noting corresponding points for PostgreSQL. The core principle is protecting invariants through atomic database operations, never relying on counts read from a cache or replica.

## 1. Define Invariants Before Writing SQL

Suppose a SKU has physical quantity `on_hand` and quantity currently held by incomplete reservations `reserved`.

The quantity available for new bookings is calculated as:

\[
available = on\_hand - reserved
\]

The invariants that must always hold:

1. `on_hand >= 0`.
2. `reserved >= 0`.
3. `reserved <= on_hand`.
4. Every active hold reservation must be reflected in `reserved`.
5. A reservation can be released or confirmed only once.
6. One idempotency request must not create multiple independent reservations.

For example, if the warehouse has 10 units and 7 units are reserved, only 3 units remain bookable. Two concurrent requests each wanting 2 units cannot both succeed; if both succeeded, `reserved` would become 11, exceeding `on_hand`.

Avoid maintaining an extra `available` column that can drift from `on_hand - reserved`, unless there is a clear measured reason and every change updates all three columns in the same transaction. Computing `available` from the two base counters reduces the number of states to keep synchronized.

## 2. Inventory and Reservation Schema

Example MySQL InnoDB schema:

```sql
CREATE TABLE inventory (
    sku_id BIGINT NOT NULL,
    on_hand BIGINT NOT NULL,
    reserved BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (sku_id),
    CONSTRAINT chk_inventory_nonnegative
        CHECK (on_hand >= 0 AND reserved >= 0),
    CONSTRAINT chk_inventory_reserved
        CHECK (reserved <= on_hand)
) ENGINE = InnoDB;

CREATE TABLE reservations (
    reservation_id CHAR(36) NOT NULL,
    request_key VARCHAR(150) NOT NULL,
    request_hash CHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    expires_at TIMESTAMP(6) NULL,
    created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (reservation_id),
    UNIQUE KEY uk_reservations_request_key (request_key),
    KEY ix_reservations_expiry (status, expires_at),
    CONSTRAINT chk_reservation_status CHECK (
        status IN ('PROCESSING', 'HELD', 'REJECTED', 'CONFIRMED',
                   'CANCELLED', 'EXPIRED')
    )
) ENGINE = InnoDB;

CREATE TABLE reservation_items (
    reservation_id CHAR(36) NOT NULL,
    sku_id BIGINT NOT NULL,
    quantity BIGINT NOT NULL,
    PRIMARY KEY (reservation_id, sku_id),
    CONSTRAINT chk_reservation_quantity CHECK (quantity > 0),
    CONSTRAINT fk_reservation_items_reservation
        FOREIGN KEY (reservation_id) REFERENCES reservations(reservation_id),
    CONSTRAINT fk_reservation_items_inventory
        FOREIGN KEY (sku_id) REFERENCES inventory(sku_id)
) ENGINE = InnoDB;
```

`CHECK` constraints are enforced in modern MySQL versions (MySQL 8.0.16 and above). On older versions, verify actual support and do not rely on ignored constraints. PostgreSQL supports `CHECK` and `UNIQUE` for the same purpose, though UUID types, timestamps, and syntax may be adjusted.

Meaning of reservation statuses:

| Status | Meaning | Occupies `reserved` quantity? |
|---|---|---:|
| `PROCESSING` | Internal state during the reservation-creation transaction | Exists only within an uncommitted transaction |
| `HELD` | Inventory is held within the expiration window | Yes |
| `REJECTED` | Request had insufficient stock or was invalid | No |
| `CONFIRMED` | Reservation has been confirmed and converted into a sale/order | No; `on_hand` and `reserved` have been decremented accordingly |
| `CANCELLED` | Reservation was cancelled before confirmation | No |
| `EXPIRED` | Reservation expired and was released | No |

In real systems, you may separate reservation headers, line items, payment state, and shipment state into distinct tables. What matters is that every change to inventory counters has a corresponding transaction and business state.

## 3. Wrong Approach: SELECT Then Check in Application

Suppose `inventory` currently has `on_hand = 10`, `reserved = 8`, meaning 2 units remain. Two requests simultaneously try to reserve 2 units.

Faulty code often looks like:

```sql
-- Step 1: read quantities
SELECT on_hand, reserved
FROM inventory
WHERE sku_id = 100;

-- Application computes available = on_hand - reserved.
-- If available >= 2 then run:

-- Step 2: update
UPDATE inventory
SET reserved = reserved + 2
WHERE sku_id = 100;
```

A concurrent schedule can unfold:

```text
Session A                         Session B
---------                         ---------
SELECT -> available = 2
                                  SELECT -> available = 2
Check: sufficient stock
                                  Check: sufficient stock
UPDATE reserved = reserved + 2
                                  UPDATE reserved = reserved + 2
COMMIT                            COMMIT
```

The outcome can be `reserved = 12`, exceeding `on_hand = 10`. Each `UPDATE` is atomic on its own, yet **the sufficiency condition was checked outside the write statement**. Checking and mutating are no longer one atomic decision.

Setting a higher isolation level is not a universal fix for this code pattern. With MVCC snapshots, two transactions can read the same value; when updating the same row, the engine may serialize the writes, yet an unconditional `UPDATE` can still increment the counter past the limit. The condition must be placed inside the write operation itself, or the row must be locked before reading and deciding.

## 4. Simple Single-SKU Approach: Conditional Atomic UPDATE

Place the sufficiency condition directly inside the update statement:

```sql
UPDATE inventory
SET reserved = reserved + :quantity,
    updated_at = CURRENT_TIMESTAMP(6)
WHERE sku_id = :sku_id
  AND :quantity > 0
  AND on_hand - reserved >= :quantity;
```

The application checks the affected row count:

- `1`: requested quantity was reserved.
- `0`: SKU does not exist, quantity is invalid, or insufficient stock remains.

Because the condition and the `reserved` increment live in the same statement, the database locks the target row and evaluates the predicate while performing the write. If another transaction just incremented `reserved`, the waiting statement proceeds against the current state and the condition may no longer hold; in that case, zero rows are updated.

### Example: Two Requests Competing for One Unit

Initially `on_hand = 10`, `reserved = 9`. Both sessions run:

```sql
UPDATE inventory
SET reserved = reserved + 1
WHERE sku_id = 100
  AND on_hand - reserved >= 1;
```

One session acquires the lock and updates `reserved` to 10. The other waits. Once the first commits, the second evaluates the condition on the new state: `10 - 10 >= 1` is false, so affected rows equal 0.

As a result, only one request succeeds and the invariant `reserved <= on_hand` continues to hold.

### PostgreSQL: Using RETURNING

PostgreSQL can return the updated row:

```sql
UPDATE inventory
SET reserved = reserved + $1,
    updated_at = CURRENT_TIMESTAMP
WHERE sku_id = $2
  AND $1 > 0
  AND on_hand - reserved >= $1
RETURNING sku_id, on_hand, reserved;
```

If one row is returned, the reservation succeeded; if no row is returned, stock was insufficient or the SKU does not exist. If a request needs to distinguish the two cases, the application can read the state afterward with an appropriate query, without using that read to reverse the update result.

### Why Is Pre-Reading Unnecessary?

If you only need to know whether stock was reserved, the affected-row count or `RETURNING` suffices. Pre-reading just to display bookable quantities is informational; it must not serve as the final basis for the reservation decision.

## 5. Protecting with a CHECK Constraint as the Final Defense

The predicate inside `UPDATE` is the primary business mechanism. A `CHECK` constraint protects the data if another code path updates the counters incorrectly:

```sql
CONSTRAINT chk_inventory_reserved
    CHECK (reserved <= on_hand)
```

If code accidentally runs:

```sql
UPDATE inventory
SET reserved = reserved + 100
WHERE sku_id = 100;
```

the database will reject the change if it causes `reserved > on_hand`.

Constraints do not replace conditional updates:

- A constraint only prevents committing an invalid state; the application still needs to return clear business results.
- A constraint does not allocate stock across multiple SKUs or warehouses.
- A single-row constraint cannot directly verify total reservations across multiple tables.
- A constraint does not solve duplicate requests or transitioning a reservation state twice.

Use atomic conditions, transactions, and constraints together. A constraint is the last line of defense, not the entire reservation algorithm.

## 6. Pessimistic Locking Pattern: SELECT ... FOR UPDATE

When you need to read multiple attributes or evaluate several decisions before updating, you can lock the inventory row first:

```sql
START TRANSACTION;

SELECT on_hand, reserved
FROM inventory
WHERE sku_id = 100
FOR UPDATE;

-- Application computes available = on_hand - reserved.
-- If stock is sufficient:
UPDATE inventory
SET reserved = reserved + 2
WHERE sku_id = 100;

-- If insufficient: ROLLBACK or record rejection outcome per policy.

COMMIT;
```

`FOR UPDATE` acquires the appropriate exclusive row/index lock and holds it until the transaction ends. Another request needing to update the same SKU must wait; once granted the lock, it reads the current state and re-checks.

### Mandatory Requirements

- `SELECT ... FOR UPDATE` must execute inside an open transaction.
- `UPDATE` must use the same connection/transaction.
- Once decided, the transaction must commit or roll back promptly.
- Never call payment APIs, send emails, or wait for user input while holding inventory locks.
- You must handle lock wait timeouts and deadlocks.

If `autocommit=1` and a locking `SELECT` runs standalone outside an explicit transaction, the lock can be released immediately when that statement's implicit transaction ends. To hold the lock across the check and update, use `START TRANSACTION`/`BEGIN`.

### Comparing the Two Approaches

| Criterion | Conditional atomic UPDATE | SELECT FOR UPDATE then UPDATE |
|---|---|---|
| Steps | Usually one write statement | Locking read, check, write |
| Stock sufficiency check | Predicate inside UPDATE | Application checks after locking the row |
| Best suited for | Single counter and simple condition | Multiple attributes/rules to read before writing |
| Lock hold duration | Usually shorter | Can be longer due to multiple steps |
| Code risk | Must check affected rows | Must preserve transaction and avoid using another connection |
| Deadlocks | Still possible with multiple rows/indexes | Still possible, especially when locking multiple rows in different orders |

For a single SKU, a conditional update is usually the cleanest choice. For multiple SKUs or complex logic, explicit locking gives control over reading and checking before mutating.

## 7. Creating the Reservation Header and Idempotency Key in the Same Transaction

A reservation request may be resent due to client timeouts, HTTP retries, or message broker redeliveries. If every submission increments `reserved`, a single request could hold inventory multiple times.

The client should send a stable idempotency key for a given reservation intent, such as `checkout-8f2...`. The database places a unique constraint on `request_key`:

```sql
UNIQUE KEY uk_reservations_request_key (request_key)
```

Upon receiving a request:

1. Normalize the list of SKUs and quantities.
2. Compute a hash of the normalized business payload.
3. Generate `reservation_id`.
4. Start a transaction.
5. Insert the reservation header with `request_key` and `request_hash`.
6. Lock/check inventory and update counters.
7. Insert reservation items and set the final status inside the transaction.
8. Commit.

If a concurrent request arrives with the same key, the unique index arbitrates. The second transaction may wait for the first to finish; it then encounters a duplicate key if the first committed. The application rolls back the second transaction, reads the existing reservation in a new transaction, and returns the prior result.

If the same key arrives with a different payload hash, return a conflict error. Never reuse one idempotency key for two different carts.

### Duplicate-Handling Pseudocode

```text
try:
    BEGIN
    INSERT reservation(request_key, request_hash, status)
    ... reserve inventory ...
    COMMIT
    return reservation result
catch duplicate_request_key:
    ROLLBACK
    existing = SELECT reservation WHERE request_key = ?
    if existing.request_hash != incoming.request_hash:
        return IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_PAYLOAD
    return existing result
```

Do not read the existing reservation inside a transaction that has entered an error state, or continue using a connection after a duplicate without proper cleanup. The safe pattern is terminating the failed transaction and reading the committed outcome in a fresh transaction.

## 8. Idempotency Policy for Rejected Requests

There are two valid policies, and you must choose explicitly:

**Idempotent only for successful reservations:** if stock is insufficient, the transaction rolls back without saving the request key. The same key can retry after inventory is replenished. This is simpler, though a previously rejected request could succeed on a later call.

**Persist rejection outcomes as well:** the transaction creates the request record, locks and checks all inventory; if stock is insufficient, it updates the reservation to `REJECTED` and commits without changing counters. Resending the same key returns the original rejection outcome, even after restocking. To try again, the client must create a new intent with a new key.

For checkout flows, persisting the final outcome per idempotency key usually helps clients retry safely and receive consistent responses. To do this cleanly across multiple SKUs, lock and check every row before updating any counters.

## 9. Multi-SKU Reservations: Lock All, Check, Then Update

An order can contain multiple SKUs. If you update SKUs one by one and hit an out-of-stock SKU later, earlier SKUs must not remain reserved when business rules require the entire cart to succeed or fail together.

Suppose a request requires:

```text
SKU 100: quantity 2
SKU 200: quantity 1
SKU 300: quantity 4
```

Safe transaction workflow:

1. Merge duplicate SKU lines so each SKU has a single aggregated quantity.
2. Sort SKUs in ascending order.
3. Open a transaction and insert the reservation header with the unique request key.
4. Lock each inventory row in ascending SKU order.
5. Read current `on_hand` and `reserved` for each SKU.
6. If any SKU is missing or insufficient, record `REJECTED` (if persisting rejections) and commit without modifying counters.
7. If all are sufficient, increment `reserved` for each SKU, insert reservation items, and set status to `HELD`.
8. Commit once for the entire cart.

### Why Lock in a Fixed Order?

Two requests may contain the same two SKUs in opposite order:

```text
Request A: locks SKU 100 then SKU 200
Request B: locks SKU 200 then SKU 100
```

If A holds 100 and waits for 200 while B holds 200 and waits for 100, the database can detect a deadlock. If every transaction locks in ascending order:

```text
Request A: 100 -> 200
Request B: 100 -> 200
```

they contend at the first SKU and are far less likely to form an opposite-order wait cycle.

To control order explicitly, perform individual primary-key lookups following the sorted SKU list rather than assuming `ORDER BY` in a complex query always dictates physical lock acquisition order. Verify execution plans and engine behavior.

### Do Not Update Before Confirming All SKUs Are Sufficient

If you update SKU 100 and SKU 200 and then discover SKU 300 is short, you can roll back the whole transaction. However, the lock-all-and-check-first model simplifies the policy of persisting `REJECTED` results: no counters have been modified yet, so you can commit the rejected request record without needing compensation.

### Inventory Rows Should Exist Beforehand

For sellable SKUs, an inventory row should be pre-provisioned per warehouse/SKU. When a SKU has no row, treat it as unavailable or handle uninitialized state explicitly. A `FOR UPDATE` query that finds no row does not lock an existing record; gap locking on non-existent keys depends on the engine, indexes, and isolation level. Never rely on gap locks as a substitute for inventory initialization.

## 10. Multi-SKU MySQL Transaction Pattern

The following pseudocode illustrates a transaction for a normalized, SKU-sorted request. The `SELECT ... FOR UPDATE` statements run sequentially in ascending order on the same connection:

```sql
START TRANSACTION;

INSERT INTO reservations (
    reservation_id, request_key, request_hash, status
)
VALUES (
    :reservation_id, :request_key, :request_hash, 'PROCESSING'
);

-- Loop in ascending sku_id order, each using the same transaction:
SELECT on_hand, reserved
FROM inventory
WHERE sku_id = :sku_id
FOR UPDATE;

-- Application checks on_hand - reserved >= quantity for ALL SKUs.

-- If any SKU is insufficient: do not run counter UPDATEs.
UPDATE reservations
SET status = 'REJECTED',
    updated_at = CURRENT_TIMESTAMP(6)
WHERE reservation_id = :reservation_id;

-- If all SKUs are sufficient, instead increment reserved for each SKU:
UPDATE inventory
SET reserved = reserved + :quantity,
    updated_at = CURRENT_TIMESTAMP(6)
WHERE sku_id = :sku_id
  AND on_hand - reserved >= :quantity;

-- Verify each UPDATE affected exactly one row.
-- Insert reservation_items.
-- Transition header to HELD and set expires_at.

COMMIT;
```

This is a control pattern, not a monolithic runnable script: the `REJECTED` branch and `HELD` branch are mutually exclusive alternatives. If any statement errors, roll back the entire transaction. Even after locking every inventory row and ensuring no code path bypasses the protocol, the predicate inside `UPDATE` remains an extra safety barrier.

In application code, verify:

- Input quantities are positive and within data type bounds.
- No duplicate SKUs remain after aggregation.
- All SKUs are locked in the same order.
- Each `SELECT FOR UPDATE` finds exactly one provisioned inventory row.
- Each successful `UPDATE` affects exactly one row.
- All reservation items and counters are written in the same transaction.
- `COMMIT` occurs only when the entire cart is valid or when recording a rejection per policy.

## 11. Transitioning from HELD to CONFIRMED

When payment or the next business step succeeds, the reservation is confirmed. Under a model where `on_hand` is physical stock in the warehouse and `reserved` is the held portion, confirming a sale decrements both:

```sql
UPDATE inventory
SET on_hand = on_hand - :quantity,
    reserved = reserved - :quantity,
    updated_at = CURRENT_TIMESTAMP(6)
WHERE sku_id = :sku_id
  AND on_hand >= :quantity
  AND reserved >= :quantity;
```

`available = on_hand - reserved` does not change when transitioning held stock to sold stock. For example, before confirmation: `on_hand=10`, `reserved=3`, `available=7`; after confirming 2 units: `on_hand=8`, `reserved=1`, `available=7`.

Transitioning reservation status and decrementing counters must happen in the same transaction. Never decrement `reserved` twice if two confirmation requests for the same reservation arrive concurrently.

## 12. Cancellation or Expiration: Release Only Once

When a reservation is cancelled or expires, only `reserved` is decremented; `on_hand` does not change because the stock is still in the warehouse:

```sql
UPDATE inventory
SET reserved = reserved - :quantity,
    updated_at = CURRENT_TIMESTAMP(6)
WHERE sku_id = :sku_id
  AND reserved >= :quantity;
```

To prevent releasing twice, the transaction must lock the reservation header and execute the release only if the current status is `HELD`:

```sql
START TRANSACTION;

SELECT status
FROM reservations
WHERE reservation_id = :reservation_id
FOR UPDATE;

-- Only if status = 'HELD':
-- 1. Read reservation_items in ascending sku_id order.
-- 2. Decrement reserved on each inventory row.
-- 3. Set status to CANCELLED or EXPIRED.

COMMIT;
```

Two workers processing the same reservation serialize on the reservation row. The first worker transitions `HELD` to `EXPIRED`; the second reads the updated status and does not decrement counters again.

### Race Between Confirm and Expire

Confirmation and expiration can arrive simultaneously. Both must lock the same reservation header first, and then lock inventory rows in consistent SKU order.

- If confirm acquires the lock first and the reservation has not expired, it transitions to `CONFIRMED`; the expiry worker later sees the status is no longer `HELD` and skips releasing.
- If expiry acquires the lock first and the deadline has passed, it releases and transitions to `EXPIRED`; confirm later sees an invalid status and cannot sell released stock.
- If confirm arrives after `expires_at` before the expiry worker has run, confirm must still check the deadline using database time and reject; it must not rely solely on status still being `HELD`.

Enforce a consistent lock order across all flows: reservation header first, then inventory rows in ascending `sku_id` order. If one code path locks inventory first and the reservation second, deadlocks can occur.

## 13. Expiring Reservations with a Worker

A periodic worker queries for expired reservations:

```sql
SELECT reservation_id
FROM reservations
WHERE status = 'HELD'
  AND expires_at <= CURRENT_TIMESTAMP(6)
ORDER BY expires_at, reservation_id
LIMIT 100;
```

Finding candidates does not by itself guarantee a single worker processes each reservation. With multiple workers, use a claim transaction/`FOR UPDATE SKIP LOCKED` if the database supports it, or have each worker lock each reservation header and re-verify status/expiry after acquiring the lock.

Never fetch the expired list and decrement counters outside a transaction. The worker must:

1. Open a transaction.
2. Lock the reservation header.
3. Re-check `status='HELD'` and `expires_at <= CURRENT_TIMESTAMP`.
4. Lock inventory rows in SKU order.
5. Decrement `reserved` for those rows.
6. Set status to `EXPIRED`.
7. Commit.

If the worker crashes before commit, both the counter decrement and status change roll back. Another worker can retry. If it crashes after commit, the status is already `EXPIRED`, so the next worker will not release it again.

Use database time for expiration checks to avoid clock skew across application instances. Document the timezone and precision of the `expires_at` column clearly.

## 14. Do Not Hold Inventory Locks While Calling Payment APIs

A common mistake is opening a transaction, locking inventory, calling an HTTP payment gateway, and only then committing. A payment provider can take several seconds or time out; during that time, all requests for the same SKU must wait on locks.

A better design:

1. A short transaction creates a `HELD` reservation, increments `reserved`, and writes a `PaymentRequested` outbox event.
2. Commit, releasing inventory locks.
3. A worker calls the payment provider outside any transaction using a stable idempotency key.
4. When payment succeeds, a new transaction confirms the reservation if still valid.
5. When payment fails, a new transaction releases the reservation.
6. If payment succeeds after the reservation has already expired, perform compensation such as a refund or manual resolution according to business rules.

This flow is a saga composed of local transactions. The outbox guarantees the intent to call payment is persisted atomically with the reservation; the provider idempotency key prevents double-charging when workers retry. The database and payment API do not share a single ACID transaction.

## 15. Retrying Deadlocks and Transient Errors

When many requests book multiple SKUs, deadlocks can still happen due to indexes, foreign keys, triggers, or another code path acquiring locks in a different order. The application must:

- Catch the specific deadlock/serialization/lock timeout errors.
- Roll back the failed transaction.
- Start a fresh transaction.
- Re-read reservation and inventory state.
- Recompute decisions from fresh data.
- Retry the entire unit of work with a bounded attempt count and jittered backoff.

Do not retry only the final `UPDATE` using previously read quantities. Do not retry every exception; validation errors, missing SKUs, reused idempotency keys with mismatched payloads, and permission errors will not disappear on retry.

If an error occurs at commit time and the client does not know whether commit succeeded, look up by `request_key` before retrying. Never generate a new idempotency key for the same request.

## 16. Do Not Use Cache or Read Replicas for Final Decisions

Caches and read replicas are helpful for displaying remaining stock, but they can be stale:

- The cache was not yet invalidated after a recently committed reservation.
- The replica has replication lag.
- Two API instances read the same stale count.

You may display `available` from cache as advisory information, but actual holds must be decided on the authoritative primary/leader database using conditional updates or locking transactions. If the primary is unavailable, do not fall back to making reservation decisions on a read replica.

If the system partitions data by warehouse or shard, all requests competing for the same inventory must be coordinated on the same consistent write source. Multi-shard transactions require a distributed transaction or saga/partitioned reservation design; you cannot assume a local transaction on one shard protects global quantities.

## 17. Handling SKUs and Warehouses

A primary key of `sku_id` fits only if the system has a single warehouse. With multiple warehouses, inventory must be keyed by the pair:

```sql
PRIMARY KEY (warehouse_id, sku_id)
```

The conditional update becomes:

```sql
UPDATE inventory
SET reserved = reserved + :quantity
WHERE warehouse_id = :warehouse_id
  AND sku_id = :sku_id
  AND on_hand - reserved >= :quantity;
```

If the system automatically allocates a request across multiple warehouses, define the allocation strategy before reserving. You can try warehouses in priority order within a transaction, provided you manage locks across all chosen rows and roll back if total quantity is insufficient.

Do not let two workers allocate from a cached snapshot and write to independent warehouses without coordination. Total reserved quantities across all warehouses must still obey business limits.

## 18. Optimizing Contention When a SKU Is Very Hot

Conditional updates and row locks ensure correctness, but requests targeting the same SKU must serialize on a single inventory row. This is an intentional hotspot: to avoid overselling, the database must arbitrate reservation rights.

When throughput is insufficient, measure first:

- Concurrent requests per SKU.
- Row lock wait times and deadlock counts.
- Transaction duration and SQL statement count per transaction.
- Rate of failures due to insufficient stock vs. timeouts.
- Index and connection pool load.

Minimize work inside the critical section: use primary-key lookups, update a single row, avoid unnecessary queries, make no HTTP calls, and commit quickly.

Some very large systems split inventory into pre-allocated buckets/quotas per worker or partition. This is safe only if the sum of quotas assigned to all buckets never exceeds physical stock and no write path can exceed its local bucket quota. Rebalancing quotas between buckets requires separate transactions/coordination. Splitting one counter into multiple counters without pre-allocating quotas simply removes the shared lock point and reintroduces overbooking.

## 19. Data Verification and Drift Detection

After each test run, verify constraints and reconcile counters against active holds:

```sql
SELECT
    i.sku_id,
    i.on_hand,
    i.reserved,
    i.on_hand - i.reserved AS available,
    COALESCE(SUM(
        CASE WHEN r.status = 'HELD' THEN ri.quantity ELSE 0 END
    ), 0) AS held_from_reservations
FROM inventory AS i
LEFT JOIN reservation_items AS ri
  ON ri.sku_id = i.sku_id
LEFT JOIN reservations AS r
  ON r.reservation_id = ri.reservation_id
GROUP BY i.sku_id, i.on_hand, i.reserved
HAVING i.reserved <> held_from_reservations
    OR i.reserved > i.on_hand
    OR i.reserved < 0
    OR i.on_hand < 0;
```

This reconciliation query assumes `reserved` equals the exact sum of line items belonging to reservations in `HELD` status. If the system has additional hold states, adjust the predicate. If reservation items are archived/purged by retention policies, another ledger/audit source is needed for reconciliation.

Check for duplicate request keys:

```sql
SELECT request_key, COUNT(*) AS row_count
FROM reservations
GROUP BY request_key
HAVING COUNT(*) > 1;
```

The unique constraint should already prevent this; the query serves as an extra check after migrations or legacy data imports.

Do not check only `reserved <= on_hand`. A counter might stay below `on_hand` yet still drift from active `HELD` reservations, resulting in permanently stuck stock or hidden sellable stock.

## 20. Concurrent Load Testing to Prove Zero Overbooking

A simple, high-value test:

1. Create a SKU with `on_hand = 100`, `reserved = 0`.
2. Launch 500 independent requests, each trying to reserve 1 unit.
3. Use a barrier so workers start nearly simultaneously.
4. Give each request a distinct idempotency key; retries of the same request must keep the same key.
5. Wait for all requests to finish, including any deadlock retries.
6. Count successful reservations and inspect inventory.

Expected results:

- Exactly 100 requests succeed if all requests are valid and there are no cancellations/expirations during the test.
- The remaining 400 requests are rejected due to insufficient stock.
- `reserved = 100`.
- `on_hand = 100`.
- `available = 0`.
- Zero occurrences of `reserved > on_hand`.
- Total quantity of `HELD` reservations equals 100.
- No request key created multiple reservations.

If a test sends the same idempotency key across multiple workers, those workers must receive the same reservation result rather than being counted as multiple independent requests.

### Multi-SKU Test

Create two SKUs with 10 units each. Generate many requests needing both SKUs, reversing item line order in some requests. The application must normalize and lock in the same SKU order. Verify:

- No reservation holds only part of a cart if business rules require all-or-nothing.
- Total `reserved` per SKU never exceeds `on_hand`.
- No unhandled prolonged deadlocks; if a deadlock victim occurs, the full transaction retries.
- Each request key has a single final outcome.

## 21. Collecting Lock and Transaction Evidence During Tests

With MySQL InnoDB, while load is running you can inspect:

```sql
SELECT
    trx_id,
    trx_mysql_thread_id AS connection_id,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS transaction_age_seconds,
    trx_state,
    trx_rows_locked,
    trx_rows_modified,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

```sql
SELECT
    ENGINE_TRANSACTION_ID,
    THREAD_ID,
    OBJECT_NAME,
    INDEX_NAME,
    LOCK_MODE,
    LOCK_STATUS,
    LOCK_DATA
FROM performance_schema.data_locks
WHERE OBJECT_SCHEMA = DATABASE()
  AND OBJECT_NAME = 'inventory';
```

```sql
SELECT *
FROM performance_schema.data_lock_waits;
```

These views show transactions and locks existing at the moment of observation. Seeing no wait rows does not prove there was no contention; waits may have completed before sampling. Record timestamps and collect samples throughout the load window.

With PostgreSQL, use `pg_stat_activity`, `pg_blocking_pids()`, and `pg_locks` to find waiting backends and blockers. Use `EXPLAIN` to inspect the access path of update/select statements; run actual execution plans only in test environments because they execute the statement.

## 22. Two-Session Schedule to Reproduce Overbooking in the Wrong Pattern

To see why read-check-write fails, create a small fixture in a test database:

```sql
CREATE TABLE inventory_bad_demo (
    sku_id BIGINT PRIMARY KEY,
    on_hand INT NOT NULL,
    reserved INT NOT NULL DEFAULT 0
) ENGINE = InnoDB;

INSERT INTO inventory_bad_demo VALUES (100, 10, 8);
```

Session A:

```sql
START TRANSACTION;
SELECT on_hand, reserved
FROM inventory_bad_demo
WHERE sku_id = 100;
-- Application sees available = 2; pause here.
```

Session B:

```sql
START TRANSACTION;
SELECT on_hand, reserved
FROM inventory_bad_demo
WHERE sku_id = 100;
-- Also sees available = 2; pause here.
```

After both have read:

```sql
-- Session A
UPDATE inventory_bad_demo
SET reserved = reserved + 2
WHERE sku_id = 100;
COMMIT;
```

```sql
-- Session B
UPDATE inventory_bad_demo
SET reserved = reserved + 2
WHERE sku_id = 100;
COMMIT;
```

The two updates may execute serially on the same row lock, yet neither has a predicate checking sufficient stock. The final value can be `reserved=12`. This is a logic error in the write condition, not because the database failed to lock the row.

Reset the fixture and repeat with a conditional update:

```sql
UPDATE inventory_bad_demo
SET reserved = reserved + 2
WHERE sku_id = 100
  AND on_hand - reserved >= 2;
```

Only one session can update successfully; the other receives 0 affected rows after the new state is evaluated.

## 23. Deadlocks and Lock Waits Are Not Overbooking

A request hitting a deadlock or lock timeout does not mean stock was reserved successfully. A result is considered successful only after the transaction commits and the reservation is in a valid state.

- **Deadlock:** the database aborts one transaction to break a wait cycle. Roll back the entire reservation attempt and retry a new transaction if retry budget remains.
- **Lock wait timeout:** the transaction may simply have waited too long. Roll back per policy, inspect blockers, and retry a bounded number of times.
- **Insufficient stock:** the conditional update affects 0 rows or validation detects a shortage. This is a business outcome and should not be retried continuously like an infrastructure failure.
- **Connection lost at commit:** the outcome may be ambiguous to the client. Look up by idempotency key before resending.

Never increment `reserved` in memory/cache upfront and treat that as success. Database commit is the point confirming inventory state.

## 24. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| SELECT available then unconditional UPDATE | Multiple requests use the same stale quantity and overbook | Conditional UPDATE or SELECT FOR UPDATE inside transaction |
| Relying solely on cache to decide stock availability | Stale cache lets multiple requests succeed concurrently | Primary database is the final decision source |
| Missing unique idempotency key | HTTP/message retries create multiple reservations | Unique request key and payload hash |
| Updating multiple SKUs while committing per SKU | Partial cart remains held when another item fails | Single all-or-nothing transaction or explicitly designed allocation workflow |
| Locking SKUs in input order | Two requests with reversed order can deadlock | Aggregate and sort SKUs before locking |
| Calling payment API inside transaction holding inventory locks | Inventory locks held during slow network calls | Commit reservation first; use outbox and saga |
| Expiry worker decrements reserved without checking status | Can release twice or release an already confirmed reservation | Lock header and conditionally transition status in the same transaction |
| Confirm ignores expires_at | Expired reservation still gets confirmed after stock was released | Check expiration using database time while holding header lock |
| Retrying only the final UPDATE with stale data | Decision based on state that is no longer valid | Retry the entire transaction and re-read |
| Treating CHECK constraint as the entire solution | Does not protect idempotency or cross-table sums | Combine constraints, transactions, and state machine |
| Not reconciling reservations with counters | Counters can drift even while staying non-negative | Reconciliation queries and ledger/audit |

## 25. Design and Implementation Process

1. Define the invariant `0 <= reserved <= on_hand` and specify exactly when inventory is held, confirmed, or released.
2. Choose the counter model; prefer `on_hand` and `reserved`, deriving `available` from their difference.
3. Create primary keys on every inventory row and constraints enforcing valid values.
4. For a single SKU, use conditional atomic updates and check affected-row counts/`RETURNING`.
5. For multiple SKUs, normalize inputs, merge duplicate SKUs, lock in a consistent order, check all, and then update all in one transaction.
6. Enforce unique idempotency keys and payload hash checks to handle duplicate requests.
7. Choose the policy for rejected outcomes: persist final outcomes so retries with the same key return the same response, or allow re-attempts.
8. Design a state machine for `HELD`, `CONFIRMED`, `CANCELLED`, `EXPIRED` and allow only valid transitions.
9. Handle confirm/expire/cancel using the same lock order: reservation header first, then inventory rows by SKU.
10. Never hold row locks while calling payment or external services; use outbox/idempotency and compensation.
11. Retry deadlocks/serialization failures with a fresh transaction, re-read data, and bounded attempts.
12. Use the primary database for decisions, never caches or read replicas as authoritative sources.
13. Load test concurrently with a barrier against a real database; verify counters, reservation lines, and idempotency.
14. Collect lock telemetry, measure hot-key contention, and reconcile counters periodically.

## 26. Self-Check Questions

**Why can `SELECT available` followed by `UPDATE reserved = reserved + quantity` overbook?**

Two transactions can both read the same available quantity before either updates. If the `UPDATE` statement does not re-check the sufficiency condition in the database, both writes can still succeed sequentially and total `reserved` exceeds `on_hand`.

**How does a conditional UPDATE protect the condition?**

The predicate `on_hand - reserved >= quantity` resides in the same statement as incrementing `reserved`. The database locks the row for writing and evaluates the condition on the current state; after the earlier transaction updates, the later request may affect 0 rows.

**When should you use SELECT FOR UPDATE?**

When you need to read multiple attributes or verify multiple rules before writing. You must retain the same transaction/connection from locking until commit or rollback.

**Why must multiple SKUs be locked in a fixed order?**

Requests containing the same set of SKUs in different orders can create wait cycles. Locking in ascending order ensures transactions contend in the same order and reduces deadlocks.

**How do you prevent a retried request from creating a second reservation?**

Use a stable idempotency key and a unique constraint. If the key already exists, read and return the existing result; if the payload differs, reject key reuse.

**Does cancelling a reservation decrease on_hand?**

No. Cancellation only decreases `reserved` because the items were never sold. Confirming a sale decreases both `on_hand` and `reserved` so `available` remains unchanged when moving from held to sold.

**How do you prevent an expiry worker from releasing twice?**

Lock the reservation header, verify status is still `HELD`, decrement `reserved`, and set status to `EXPIRED` in the same transaction. A subsequent worker seeing the updated status will not execute the release again.

**Should you keep a transaction open while calling a payment API?**

No. Create the reservation and outbox event in a short transaction, commit, and then call payment outside the transaction using an idempotency key. Use a saga/compensation if payment outcomes and reservation expiration mismatch.

**If the client loses connection right during COMMIT, can it generate a new request key to retry?**

No. Commit may have succeeded even though the client did not receive the response. Look up the reservation using the same idempotency key first; never create a new key for the same intent.

Safe reservation under concurrent load relies on **the database being the final arbiter of quantities**, placing the sufficiency condition inside the write operation or protecting it with row locks inside a transaction, and updating all reservation states alongside counters. Adding idempotency, deterministic lock ordering, expiration handling, and invariant testing enables the system to reject excess requests consistently without overselling.
