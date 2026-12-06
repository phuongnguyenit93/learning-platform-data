# Checking Affected Row Counts

## 1. Why must we check row counts after a write operation?

In a Java application, calling `update()` successfully without encountering a SQL exception is **not enough** to confirm that the business request executed properly. A statement can run cleanly while matching zero rows; conversely, it can affect far more rows than expected due to a missing `WHERE` condition.

Consider confirming an order:

```sql
UPDATE orders
SET status = 'CONFIRMED'
WHERE id = :order_id
  AND status = 'NEW';
```

There are at least three outcomes:

- **1 row** updated: one row satisfied all conditions when the DB executed the statement.
- **0 rows** updated: no row satisfied **all** conditions; we do not yet know whether the order does not exist, is already confirmed, was cancelled, or failed another predicate.
- **Multiple rows** updated: if `id` is the table's primary key, this should not occur; inspect the query, schema, or result interpretation.

**Affected row count** (*update count*) is a vital signal for verifying that a write operation touched the exact permitted scope. It is especially critical when:

- Updating or deleting **exactly one** record by ID.
- Performing conditional state transitions, such as `NEW → CONFIRMED`.
- Deducting inventory **only when** sufficient stock remains.
- Detecting concurrent updates via **optimistic locking**.
- Enforcing tenant or owner scope in statements.
- Verifying `DELETE`, `INSERT ... ON CONFLICT`, bulk, and batch operations.
- Deciding whether to **commit or roll back** a multi-table use case.
- Measuring rows processed in data jobs.

This lesson belongs to the **Data Operations** topic of the persistence module: combining Java, SQL, schemas, transactions, isolation, and error handling to evaluate write outcomes accurately rather than merely checking that a method returned.

**Core message:** *Row count tells you what the write statement affected under DBMS/driver semantics; it does not prove a transaction committed, explain why rows failed to match, or replace business constraints.*

## 2. Interpreting row counts by business contract

Before writing SQL, define the **valid row count** for the operation.

| Operation | Expected row count | If different |
|---|---|---|
| Transition one order by `id` and `version` | Exactly 1 | `0`: condition failed or conflict; `>1`: serious design bug |
| Delete one line item belonging to an order | Exactly 1, unless delete API is idempotent | `0`: mismatch; requires clear contract |
| Deduct inventory for one SKU if sufficient | Exactly 1 | `0`: missing SKU or insufficient stock |
| Insert a new order by unique key | Exactly 1 | Unique/constraint error or UPSERT behavior to inspect |
| `INSERT ... ON CONFLICT DO NOTHING` | `0` or `1` | `0` usually means insert skipped on conflict; inspect existing data |
| Expire all overdue sessions | 0 to many | `0` may be normal; track count processed |
| Delete by `WHERE tenant_id = ?` and an ID list | At most the valid ID count; sometimes exact N | Missing or extra rows must be explained, never assumed ok |
| Write multiple tables in one transaction | Check each statement individually | Any mismatch ⇒ roll back the whole group per invariants |

**A statement affecting 0 rows is not necessarily a SQL error.** It is often the database's normal response when predicates do not match. The application must determine whether `0` means "not found," "ineligible," "already completed," "conflict," or "nothing to do."

Likewise, `1` does not automatically mean business success. If an improperly authorized statement touched another tenant's row, "1 row" proves a mutation happened, not that it was **permitted**.

## 3. Where is the row count actually computed?

Row counts are reported by **the storage engine/driver** after executing a statement. That number does not necessarily equal the count of modified Java objects, scanned rows, rows returned by a `SELECT`, or trigger invocations.

Distinguish:

| Concept | Meaning |
|---|---|
| **Matched rows** | Rows satisfying `WHERE` under query semantics at execution time |
| **Reported affected rows** | The number the DBMS/driver returns for DML per its conventions |
| **Actually changed rows** | Can differ from matched rows if `UPDATE` assigns the identical existing value |
| **Rows returned by `RETURNING`** | Result rows explicitly emitted by DML from inserted/updated/deleted rows |
| **Rows in table after commit** | Persisted state after transaction completion, subject to other statements |
| **Indirectly affected records** | May include triggers or FK cascades; never assume they are added to update count |

Example:

```sql
UPDATE orders
SET status = 'NEW'
WHERE id = :order_id AND status = 'NEW';
```

Some engines/drivers count rows **matched/updated** even when final values did not change; others or specific driver modes distinguish actually changed rows. PostgreSQL generally reports the rows updated by the statement even when assigning the same value. Some MySQL configurations distinguish **matched rows** from **changed rows**, particularly with `UPDATE` or specific upsert syntax.

**Never assume "row count = 0 means values did not change" across all DBMSs.** Verify your engine, driver, and SQL statement contract. When you need the **exact resulting values**, use `RETURNING` or re-read within an appropriately isolated transaction.

## 4. JDBC: retrieving counts with `executeUpdate()`

In JDBC, `Statement.executeUpdate(...)` and `PreparedStatement.executeUpdate()` execute DML statements that do not return a result set along that call path. They return an `int` update count, or `0` for statements reporting no affected rows under the JDBC contract.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

int setCancelled(Connection connection, java.util.UUID orderId)
        throws SQLException {
    String sql = """
        UPDATE orders
        SET status = 'CANCELLED'
        WHERE id = ? AND status = 'NEW'
        """;

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setObject(1, orderId);
        return ps.executeUpdate();
    }
}
```

Usage:

```java
int affected = setCancelled(connection, orderId);
if (affected != 1) {
    throw new IllegalStateException(
        "Cannot transition NEW order to CANCELLED");
}
```

This assumes `connection` is managed by an appropriate transaction. If `autoCommit=true`, a normal DML statement may auto-commit upon execution depending on driver/database behavior. When a use case writes multiple tables, open an explicit transaction and commit only after verifying **every** outcome.

### 4.1. Why use prepared statements?

Prepared statements bind parameters by type rather than concatenating IDs or user input into SQL strings. This clarifies logic and prevents SQL injection and escaping bugs.

```java
ps.setObject(1, orderId);
```

Never write:

```java
String sql = "DELETE FROM orders WHERE id = '" + userInput + "'";
```

For tenant-scoped queries, `tenantId` must come from a verified authentication context—**never blindly trust a client-declared `tenantId`**.

### 4.2. `executeLargeUpdate()`

For statements that might affect very large row counts, JDBC offers `executeLargeUpdate()`, returning a `long`:

```java
long removed;
try (PreparedStatement ps = connection.prepareStatement("""
    DELETE FROM temporary_events
    WHERE expires_at < ?
    """)) {
    ps.setObject(1, cutoff);
    removed = ps.executeLargeUpdate();
}
```

Verify driver API support and timestamp parameter binding. Returning `long` avoids `int` overflow **but does not make a massive delete faster or safer**. For large purges, batching and load monitoring remain essential.

### 4.3. `execute()` and `getUpdateCount()`

Some statements/procedures produce result sets, update counts, or multiple results. JDBC `execute()` indicates whether the first result is a result set; afterward, `getResultSet()`, `getUpdateCount()`, and `getMoreResults()` traverse results per the spec.

```java
boolean hasResultSet = statement.execute(sql);
if (!hasResultSet) {
    int count = statement.getUpdateCount();
    // -1 means no update count at the current result position.
}
```

Do not confuse `-1` from `getUpdateCount()` with "-1 rows updated." When a statement yields multiple results, loop strictly according to JDBC rules instead of inspecting only the first count.

## 5. Complete example: transitioning an order from PAID to SHIPPED

This is a classic **exact-1-row** case. Business requirements:

1. Order belongs to the authenticated tenant.
2. Order is currently `PAID`.
3. Client acted on the exact `version` it read.
4. Only one transaction may transition the state.
5. In the **same DB transaction**, insert an outbox event so downstream systems are notified.
6. Report success only after `COMMIT`; roll back on SQL or outbox failure.

### 5.1. Illustrative PostgreSQL schema

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'SHIPPED', 'CANCELLED')),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE order_outbox (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    tenant_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
```

Primary key `orders.id` guarantees `UPDATE ... WHERE id = ?` cannot match multiple committed rows in this table. `version` enforces optimistic concurrency; `tenant_id` narrows scope.

In a full multi-tenant system, consider row-level security or composite tenant foreign keys across related tables; having a `tenant_id` column in the outbox alone does not guarantee the event and order share a tenant without matching write rules/constraints.

### 5.2. Conditional statement

```sql
UPDATE orders
SET status = 'SHIPPED',
    version = version + 1,
    updated_at = now()
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'PAID'
  AND version = :expected_version;
```

This updates one row only when ID, tenant, status, and version **all** match. If two requests read `version=5` and submit concurrently, only the winner under row coordination receives `affected=1`; the loser must never infer success.

### 5.3. Java/JDBC: checking row count before writing outbox

```java
import javax.sql.DataSource;
import java.sql.*;
import java.util.UUID;

public final class ShipmentService {
    private final DataSource dataSource;

    public ShipmentService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void markShipped(
            UUID trustedTenantId,
            UUID orderId,
            long expectedVersion) throws SQLException {
        if (trustedTenantId == null || orderId == null
                || expectedVersion < 0) {
            throw new IllegalArgumentException("Invalid command");
        }

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);
            try {
                int changed;
                try (PreparedStatement ps = c.prepareStatement("""
                    UPDATE orders
                    SET status = 'SHIPPED',
                        version = version + 1,
                        updated_at = now()
                    WHERE id = ? AND tenant_id = ?
                      AND status = 'PAID' AND version = ?
                    """)) {
                    ps.setObject(1, orderId);
                    ps.setObject(2, trustedTenantId);
                    ps.setLong(3, expectedVersion);
                    changed = ps.executeUpdate();
                }

                if (changed != 1) {
                    throw new IllegalStateException(
                        "Order not eligible or version conflict");
                }

                try (PreparedStatement ps = c.prepareStatement("""
                    INSERT INTO order_outbox
                        (event_id, order_id, tenant_id, event_type)
                    VALUES (?, ?, ?, 'OrderShipped')
                    """)) {
                    ps.setObject(1, UUID.randomUUID());
                    ps.setObject(2, orderId);
                    ps.setObject(3, trustedTenantId);
                    if (ps.executeUpdate() != 1) {
                        throw new IllegalStateException(
                            "Outbox insert count mismatch");
                    }
                }

                c.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

Here, row count is not merely logged; it serves as **a gate deciding whether to commit**. If the update affects 0 rows, the outbox insert never runs and the transaction rolls back. If the outbox insert fails, the `orders` change also rolls back.

**Important limitation:** This example has no idempotency key for the shipment command. If `commit()` encounters a network error or timeout, the commit outcome may be **unknown**: the database may have committed even though Java never got confirmation. The application must not assume the order is still `PAID` just because an exception occurred; check state by business key or a stable command ID before retrying.

### 5.4. Why is `affected = 1` still not the final outcome?

At `executeUpdate()`, the database has modified one row **inside the open transaction**. If the subsequent `INSERT order_outbox` fails or `commit()` rolls back, the committed state remains `PAID`.

```mermaid
sequenceDiagram
    participant A as Java service
    participant D as Database
    participant W as Outbox publisher

    A->>D: BEGIN
    A->>D: UPDATE orders ... WHERE version = 5
    D-->>A: affected = 1
    Note over A,D: Changes not yet committed
    A->>D: INSERT order_outbox
    D-->>A: affected = 1
    A->>D: COMMIT
    D-->>A: COMMIT succeeded
    W->>D: Read committed outbox
    D-->>W: OrderShipped
```

**Conclusion:** Affected row count verifies the statement **inside the transaction**, whereas `commit` confirms the **entire group of operations** under the storage engine's durability guarantees.

## 6. Interpreting zero affected rows properly

`affected == 0` does not state a reason. For this statement:

```sql
UPDATE orders
SET status = 'SHIPPED', version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'PAID'
  AND version = :version;
```

Multiple causes exist:

- No order has the provided ID.
- Order exists, but belongs to a different tenant.
- Order is already `SHIPPED`, `CANCELLED`, or another non-`PAID` status.
- Order is still `PAID`, but `version` was incremented by another writer.
- Order was deleted/hidden or fails update policy.
- Under DBMSs/drivers with different counting modes, assigning an unchanged value can report differently; in this pattern `version` always increments, so an actual match always changes data.

**Never conclude "ID not found" from count = 0 alone.** When classifying errors for users, define clear behavior:

| Case | Suitable handling |
|---|---|
| Missing row or unauthorized | Return a generic message that does not leak resource existence |
| Version mismatch | HTTP `409 Conflict` or prompt reload per contract |
| State disallows action | Business-rule error; reveal status only if caller is authorized |
| Request already completed earlier | Return idempotent outcome **only** after verifying matching command/payload |
| Prior commit outcome unknown | Look up by command ID and reconcile; avoid double effects |

If you re-read to explain `0`, remember state may continue changing after the read. **Diagnosing via a post-UPDATE SELECT does not restore atomicity to a write**. Invariants must still be enforced by predicates and constraints on the write itself.

### 6.1. Never leak another tenant's data

An antipattern:

```java
int changed = updateWithinTenant(orderId, tenantId);
if (changed == 0 && existsGlobally(orderId)) {
    return "Order exists, but belongs to someone else";
}
```

This reveals order existence outside the caller's scope. In API design, distinguishing "does not exist" from "unauthorized" must obey security policy. Often a unified "not found or not permitted" response is safest, paired with controlled internal audit logging.

## 7. Optimistic locking: row count is the conflict-detection signal

Suppose requests A and B both read `orders.version = 8`.

1. A sends an update with `WHERE version = 8`.
2. B sends an update with `WHERE version = 8`.
3. A updates to `version = 9` and commits.
4. B fails to match `version = 8` and receives `affected = 0` (or fails the transaction depending on isolation/configuration).

This applies **compare-and-swap** in the database:

```sql
UPDATE orders
SET delivery_address = :new_address,
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND version = :expected_version;
```

The application may declare success only when the row count matches expectation and the transaction commits. If `0` results from a version conflict, never "quick-fix" by dropping the version condition and overwriting newer data.

### 7.1. Row count must accompany version updates

If another write path executes:

```sql
UPDATE orders
SET delivery_address = :new_address
WHERE id = :order_id;
```

it **neither checks nor increments `version`**, undermining optimistic locking. Every writer—JPA `@Version`, batch SQL, or operational scripts—must adhere to the same versioning protocol.

### 7.2. Multi-row transactions need additional protection

A statement affecting one row does not prove a **multi-row** invariant holds. Two transactions checking a combined limit while each updates a different row can violate the total under weak isolation.

When invariants span multiple rows, combine constraints, locks, serializable isolation, or redesign contention points. Checking each statement's row count remains essential, **but does not replace isolation/concurrency control**.

## 8. Deducting inventory: combining predicates and row counts

A common bug:

```java
int available = stockDao.readAvailable(sku);
if (available >= quantity) {
    stockDao.setAvailable(sku, available - quantity);
}
```

Two requests can read the same old quantity and both write, causing overselling or lost updates. Put the "sufficient stock" condition into the write statement:

```sql
UPDATE stock
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
```

Verify:

```java
int updated = statement.executeUpdate();
if (updated != 1) {
    throw new InsufficientStockOrMissingSkuException();
}
```

For this to hold, validate `quantity` as positive, enforce `CHECK (available >= 0)` in the schema, and match the right key/scope. Under PostgreSQL `READ COMMITTED`, concurrent `UPDATE`s on the same row coordinate via row locks and re-evaluate predicates at execution time.

If the transaction also creates a reservation or order, inventory deduction and reservation insertion must sit in **the same transaction**. When row count = 0, roll back all prior writes for that use case—never just log and proceed to insert the reservation.

## 9. `INSERT`, UPSERT, and behavior on conflicts

### 9.1. Standard insert

```sql
INSERT INTO orders(id, tenant_id, status)
VALUES (:id, :tenant_id, 'NEW');
```

With primary key `id`, a valid single-row insert reports count = 1; on duplicate ID, the database raises a constraint error. Do not expect "duplicate insert returns count = 0" for plain `INSERT`.

### 9.2. PostgreSQL `ON CONFLICT DO NOTHING`

```sql
INSERT INTO request_records(request_id, payload_hash)
VALUES (:request_id, :payload_hash)
ON CONFLICT (request_id) DO NOTHING;
```

In PostgreSQL, when an insert is skipped due to the target conflict, row count is typically 0. **Zero does not prove the duplicate request shares the same business intent.** Re-read the row by request ID and compare payload hashes, while handling concurrency and uncertain commit outcomes.

Example inside a transaction:

```text
affected = 1  -> new request inserted; continue business logic
affected = 0  -> request_id may already exist; read/return old result if payload matches
SQL exception -> roll back, classify failure
```

When designing an idempotent insert, row count distinguishes **new branch** from **skipped branch**, yet does not replace a stored-result table or transaction locking for retries.

### 9.3. `ON CONFLICT DO UPDATE`

```sql
INSERT INTO counters(counter_key, value)
VALUES (:key, 1)
ON CONFLICT (counter_key)
DO UPDATE SET value = counters.value + 1;
```

PostgreSQL reports rows inserted or updated, yet the count alone does not tell you whether it took the **insert** or **update** branch. If business logic must distinguish them or inspect values, consider `RETURNING` and an explicit design.

Upsert syntax in other DBMSs follows different counting rules; never copy PostgreSQL assumptions directly to MySQL's `ON DUPLICATE KEY UPDATE` or `REPLACE` without checking engine and driver documentation.

## 10. `DELETE` and affected row counts

Deleting a specific line item belonging to an order:

```sql
DELETE FROM order_lines
WHERE id = :line_id
  AND order_id = :order_id;
```

- `1`: directly deleted one matching row.
- `0`: no row matched both conditions.
- `>1`: violates expectations if `id` is truly unique and the query targets only this table.

In an idempotent delete API, you may decide **0 rows still means target-state success**: "the resource no longer exists within your authorized scope." That is an **API and security contract**, not an inherent meaning of row count. If deletion triggers side effects like restocking inventory, guard against repeating side effects on retries.

### 10.1. Deleting a parent with `ON DELETE CASCADE`

Suppose an order has five line items:

```sql
DELETE FROM orders WHERE id = :order_id;
```

The database directly deletes **1 `orders` row** and indirectly deletes **5 `order_lines` rows** via FK `ON DELETE CASCADE`. **Never assume the update count is 6.** PostgreSQL reports only rows directly deleted by `DELETE`, not cascaded or trigger-affected rows.

If you need to audit how many child rows were removed, count/record them explicitly within a properly isolated transaction. Deleting from the parent table also does not clear caches, files, search indexes, or backups in external systems.

### 10.2. Soft delete is not hard delete

```sql
UPDATE orders
SET deleted_at = now()
WHERE id = :order_id AND deleted_at IS NULL;
```

This is an `UPDATE`: count = 1 shows one row was marked, **not that it vanished from the database**. Child records and copies still require query filters, access checks, and retention policies.

## 11. Bulk updates: multiple rows are normal, yet limits are mandatory

In cleanup or batch state-transition jobs:

```sql
UPDATE sessions
SET state = 'EXPIRED'
WHERE state = 'ACTIVE'
  AND expires_at < :cutoff;
```

Row count might be 0, 12, or 20,000 depending on data. Asserting `affected == 1` here is wrong.

Define explicitly:

- Allowed dataset scope by `tenant_id`, deadline, status, or batch ID.
- **Maximum rows** per transaction when load must be capped.
- If processing an exact list of **N IDs**, when is an already-processed ID acceptable?
- Success, failure, skipped, and retryable rates.
- Behavior if affected counts unexpectedly exceed safety thresholds.

For example, in an admin bulk-delete of 100 orders, receiving count = 70 means you cannot report "deleted 100." Yet 70 alone does not prove an error either until you account for whether the other 30 were already deleted, in another tenant, under legal hold, or in a disallowed status.

**Never run `SELECT COUNT(*)` beforehand and trust data remains unchanged for the subsequent `UPDATE/DELETE`.** Concurrent writers can alter matching sets unless transaction boundaries, isolation, or locks protect the condition.

### 11.1. Bound batch sizes instead of unbounded deletes

In PostgreSQL, select a bounded ordered set of IDs, lock them, and update by batch:

```sql
WITH candidates AS (
    SELECT id
    FROM sessions
    WHERE state = 'ACTIVE' AND expires_at < now()
    ORDER BY expires_at, id
    LIMIT 100
    FOR UPDATE SKIP LOCKED
)
UPDATE sessions AS s
SET state = 'EXPIRED'
FROM candidates AS c
WHERE s.id = c.id
RETURNING s.id;
```

This returns IDs of updated rows so processed work can be recorded. The pattern repeats safely across runs, though starvation, retries, and backlog require monitoring; `SKIP LOCKED` does not guarantee strict global order.

## 12. `RETURNING`: verifying the record and post-update values

Sometimes a single integer is not enough. PostgreSQL supports `RETURNING` to emit rows inserted, updated, or deleted by DML:

```sql
UPDATE orders
SET status = 'SHIPPED',
    version = version + 1,
    updated_at = now()
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'PAID'
  AND version = :expected_version
RETURNING id, status, version, updated_at;
```

Outcomes:

- **1 row:** direct post-update row values, including the new version.
- **0 rows:** no row satisfied all conditions.
- **Multiple rows:** if schema/query expected 1, treat as a critical logic error.

In PostgreSQL JDBC, DML with `RETURNING` produces a result set, so use `executeQuery()` or equivalent instead of `executeUpdate()`:

```java
try (PreparedStatement ps = connection.prepareStatement("""
    UPDATE orders
    SET status = 'SHIPPED', version = version + 1
    WHERE id = ? AND tenant_id = ?
      AND status = 'PAID' AND version = ?
    RETURNING id, status, version
    """)) {

    ps.setObject(1, orderId);
    ps.setObject(2, trustedTenantId);
    ps.setLong(3, expectedVersion);

    try (ResultSet rs = ps.executeQuery()) {
        if (!rs.next()) {
            throw new IllegalStateException("No eligible order");
        }

        long newVersion = rs.getLong("version");

        if (rs.next()) {
            throw new IllegalStateException(
                "Unexpected multiple updated rows");
        }

        // newVersion comes from the UPDATE inside the open transaction.
        // It is not durable until commit succeeds.
    }
}
```

`RETURNING` is especially useful when the database computes timestamps, versions, or generated columns. Yet returned values still belong to **the open transaction**: later errors can still roll everything back.

Other DBMSs use different syntax (such as `OUTPUT`) or have different returning capabilities; `RETURNING` is not universally portable SQL.

## 13. JDBC batching: you cannot always assert `count == 1`

With `PreparedStatement.addBatch()` and `executeBatch()`:

```java
try (PreparedStatement ps = connection.prepareStatement("""
    UPDATE orders
    SET status = 'CANCELLED', version = version + 1
    WHERE id = ? AND status = 'NEW'
    """)) {

    for (java.util.UUID id : orderIds) {
        ps.setObject(1, id);
        ps.addBatch();
    }

    int[] counts = ps.executeBatch();

    for (int count : counts) {
        if (count == java.sql.Statement.SUCCESS_NO_INFO) {
            // Driver reports command succeeded but row count is unknown.
        } else if (count == java.sql.Statement.EXECUTE_FAILED) {
            // This element failed when the driver continues past batch errors.
        } else if (count == 0) {
            // No row matched per statement/driver semantics.
        } else if (count == 1) {
            // One row reported updated.
        } else {
            // Count outside contract for an ID-based UPDATE.
        }
    }
}
```

Per JDBC:

- **Non-negative** values give the update count for the corresponding batch element.
- `Statement.SUCCESS_NO_INFO` (typically `-2`) means the command succeeded without a known row count.
- `Statement.EXECUTE_FAILED` (typically `-3`) can appear when a driver continues batch execution after an element failure.
- `BatchUpdateException` may hold partial update counts for analysis; stop-vs-continue behavior varies by driver.
- `executeLargeBatch()` returns `long[]` when large counts are possible and driver-supported.

**Never treat `SUCCESS_NO_INFO` as "0 rows."** If business logic strictly requires verifying that each ID affected exactly one row, consider DML with `RETURNING`, smaller verified chunks, or an alternative write mechanism.

### 13.1. Transactions for batches

If the use case requires **all-or-nothing**, run with `autoCommit=false`, verify all outcomes before `commit()`, and roll back if any element violates the contract.

If the goal is **independent per-record processing** allowing partial success, size transactions per row or small group and persist status and errors per record. Never accidentally leave auto-commit on, commit half a batch, and report "entire batch failed."

When catching `BatchUpdateException`, never assume elements without counts did not execute. Understand driver behavior, transaction state, and apply retries/idempotency. If `commit` times out, the entire batch's commit status may be unknown.

## 14. Spring JDBC and Spring Data JPA

### 14.1. Spring `JdbcTemplate.update()`

Spring JDBC example:

```java
int affected = jdbcTemplate.update("""
    UPDATE orders
    SET status = ?, version = version + 1
    WHERE id = ? AND tenant_id = ?
      AND status = ? AND version = ?
    """,
    "SHIPPED", orderId, trustedTenantId, "PAID", expectedVersion);

if (affected != 1) {
    throw new IllegalStateException("Conflict or not eligible");
}
```

`JdbcTemplate.update()` returns the driver-reported `int` count. It cannot tell whether `1` is valid for your domain. Group multiple dependent writes in an appropriate Spring transaction.

### 14.2. Bulk JPQL and `executeUpdate()`

With JPA:

```java
int affected = entityManager.createQuery("""
    UPDATE OrderEntity o
    SET o.status = :newStatus,
        o.version = o.version + 1
    WHERE o.id = :id
      AND o.tenantId = :tenantId
      AND o.status = :oldStatus
      AND o.version = :expectedVersion
    """)
    .setParameter("newStatus", OrderStatus.SHIPPED)
    .setParameter("oldStatus", OrderStatus.PAID)
    .setParameter("id", orderId)
    .setParameter("tenantId", trustedTenantId)
    .setParameter("expectedVersion", expectedVersion)
    .executeUpdate();
```

JPA's `executeUpdate()` returns the number of entities updated under provider/JPA bulk semantics; do not equate it automatically with physical SQL row counts if inheritance mappings emit multiple statements.

**Key warnings about bulk updates:**

- Bulk JPQL hits the database directly and **does not update managed entities** already in the persistence context.
- It generally **bypasses per-entity dirty checking and lifecycle callbacks**.
- Bulk updates **do not automatically apply optimistic version checks/increments** like managed-entity updates. Code must declare version predicates and increments explicitly.
- After a bulk update, `clear()`, `refresh()`, or a fresh context may be required before further reads—never `clear()` carelessly while unflushed changes remain.
- A bulk update's row count does not prove the transaction committed.

### 14.3. Spring Data repository `@Modifying`

A repository may declare:

```java
@Modifying
@Query("""
    update OrderEntity o
    set o.status = :nextStatus,
        o.version = o.version + 1
    where o.id = :id
      and o.tenantId = :tenantId
      and o.status = :currentStatus
      and o.version = :expectedVersion
    """)
int updateStatusIfVersionMatches(
    @Param("id") UUID id,
    @Param("tenantId") UUID tenantId,
    @Param("currentStatus") OrderStatus currentStatus,
    @Param("nextStatus") OrderStatus nextStatus,
    @Param("expectedVersion") long expectedVersion
);
```

This is a Spring Data JPA fragment assuming entity, imports, mappings, and transaction manager exist. The calling service must inspect the returned `int` and manage transaction boundaries. Returning `void` discards a crucial signal.

With JPA `@Version` on managed entities, the provider detects optimistic-lock conflicts and throws an exception rather than making the app check an `int`. Handle whichever approach you use cleanly, and avoid mixing bulk updates with managed entities in the same context without managing stale state.

## 15. Checking counts in multi-step transactions

Consider transferring funds between two wallets in the same database. A transaction may need to:

1. Create a transfer record under a unique request key.
2. Debit the source wallet **if balance suffices**.
3. Credit the destination wallet **if it exists and is eligible**.
4. Record ledger/balancing entries.
5. Commit.

```sql
BEGIN;

UPDATE wallets
SET balance_minor = balance_minor - :amount
WHERE id = :source_id
  AND balance_minor >= :amount;
-- Expect 1. If 0: ROLLBACK.

UPDATE wallets
SET balance_minor = balance_minor + :amount
WHERE id = :destination_id;
-- Expect 1. If 0: ROLLBACK.

-- Insert ledger/transfer with unique keys and invariants.
-- COMMIT only after all steps are verified.

COMMIT;
```

This is an illustrative sketch, not production payment logic: positive amounts, currency matching, idempotency, ownership, consistent lock ordering, and ledger constraints are all required. If debit succeeds (count 1) while destination is missing (count 0), **never commit the debit**.

A dangerous bug:

```java
debitSource();                  // Count = 1
creditDestination();            // Count = 0
connection.commit();            // Commits anyway!
```

Without checking the second step's count, the transaction commits data violating invariants even though it was technically ACID-atomic over the statements executed. **Atomicity does not guarantee business correctness.**

### 15.1. Avoid two kinds of "false success"

- **Statement-level false success:** No `SQLException`, yet row count = 0.
- **Transaction-level false success:** Every individual statement reports expected counts, yet a later step fails or commit confirmation is lost.

Therefore, success criteria must combine **per-operation verification** and **transaction completion**.

## 16. Put conditions in SQL, not only pre-checks in Java

Read-then-update:

```java
Order order = repository.load(orderId);
if (order.getStatus().equals("PAID")) {
    repository.markShipped(orderId);
}
```

If another transaction changes the status between read and write, the second statement overwrites newer state. Put the predicate into the write:

```sql
UPDATE orders
SET status = 'SHIPPED'
WHERE id = :id
  AND status = 'PAID';
```

Then check row count. If two different updates could both see `PAID` and need tie-breaking, add `version` or appropriate conditions.

For invariants spanning multiple rows, simple single-table predicates are insufficient; analyze isolation, locks, constraints, and data layout.

### 16.1. Counts do not replace input validation

For:

```sql
UPDATE stock
SET available = available - :quantity
WHERE sku = :sku AND available >= :quantity;
```

If `quantity = -5`, the predicate evaluates true on any non-negative stock and the statement **adds** stock instead of deducting. Row count = 1 still does not mean "reserved 5 items." Validate `quantity > 0` in Java and schema, with separate adjustment flows for restocking.

## 17. Returned row counts, triggers, and side effects

When SQL runs, the database may do extra work:

- `ON DELETE CASCADE` FKs delete child rows.
- Triggers write audit tables or derived columns.
- Generated columns recompute from expressions.
- Stored procedures run multiple DML statements.
- Views or engine-specific rules intercept statements.

**Update count usually describes only the direct statement result per DBMS semantics**, not the sum of all side effects. Never read an `int` and report "deleted N total records across the system."

When auditing or reconciling multi-table effects:

- Design explicit transaction boundaries.
- Use audit/outbox tables with their own constraints and row counts.
- Use `RETURNING` when you need the exact directly affected IDs.
- Compute or verify derived counts under defined rules.
- For caches, search, and brokers, use retryable events; never assume update counts cover them.

## 18. Errors, timeouts, and retries: stay cautious even after reading counts

### 18.1. Failure before commit

If `UPDATE` reports `affected = 1`, yet a subsequent `INSERT` violates `UNIQUE`, the transaction must roll back. Never return success or trigger irreversible side effects based on the first statement's count.

### 18.2. Lost commit acknowledgment

If Java calls `connection.commit()` and loses connectivity before receiving confirmation, two outcomes are possible: committed or not committed. Earlier statement row counts **do not resolve this ambiguity**.

For non-repeatable operations like payments, stock holds, or transfers:

- Use a **stable request/command ID**.
- Persist key and business outcome in the same transaction where appropriate.
- On retry, inspect existing outcomes and verify matching payloads.
- Reconcile state against the authoritative store.
- Avoid emitting external side effects before commit without a compensation strategy.

### 18.3. Deadlocks and serialization failures

If the DBMS aborts a transaction due to deadlock or serialization failure, you may retry **the entire transaction** under bounded retries and backoff, re-reading fresh data each attempt. Never merely re-run an isolated `UPDATE` while skipping validation and invariants.

### 18.4. Ensuring proper processing order

Two events `OrderShipped` and `OrderCancelled` can arrive out of order at downstream consumers. Source DB counts do not stop a read model from overwriting newer state with an older event. Events should carry versions or ordering keys so consumers apply updates idempotently per design.

## 19. Observability: counting operations vs. counting failures

Row counts make useful metrics:

| Suggested metric | Meaning | Anomaly |
|---|---|---|
| `order_status_update_rows` | Rows actually reported updated | An ID-based command reporting >1 |
| `optimistic_conflicts_total` | Requests with row count 0 caused by confirmed conflicts | Spikes during peak traffic |
| `stock_reservation_rejected_total` | Stock deductions failing conditions | Inventory/demand anomalies |
| `purge_rows_per_batch` | Rows processed per batch | Drops to 0 while backlog grows |
| `bulk_update_over_expected_total` | Counts exceeding safety thresholds | Risk of under-constrained query |
| `db_commit_outcome_unknown_total` | Unknown commit outcomes | Network/driver issues needing reconciliation |
| `outbox_backlog` | Unpublished events | Read models may fall behind |

Never put order IDs, emails, or personal data into high-cardinality metric labels. Stick to operation, status/result, tenant tier, or bounded resource groups, keeping trace IDs in access-controlled technical logs.

Distinguish metrics for: **statements executed**, **rows affected**, **transactions committed**, **business requests completed**, and **downstream side effects confirmed**. They are not the same number.

## 20. Testing row counts and correctness

A test suite should verify happy paths, zero matches, concurrent writers, and rollbacks:

| Scenario | Setup | Expected result |
|---|---|---|
| Valid order update | Valid `id`, status `PAID`, matching version | Count 1, version incremented after commit |
| Stale version | Pass older version | Count 0 or appropriate conflict |
| Wrong state | Order `CANCELLED` | Count 0, no `Shipped` event emitted |
| Wrong tenant | ID belongs to another tenant | Count 0, no resource leakage |
| Nonexistent order | Unused ID | Count 0, clear API behavior |
| Two concurrent writers | Same `version` | At most one succeeds per protocol |
| Outbox insert fails | `UPDATE` count 1 then outbox error | Transaction rolls back both order and outbox |
| Deduct more than stock | Stock 1, request 2 | Count 0, no reservation created |
| Delete via FK cascade | One parent with many children | Direct count does not automatically include children |
| Duplicate UPSERT request ID | Send same key twice | No duplicate business effect |
| Batch with unmatched row | One element has wrong ID | Batch contract determines rollback vs partial success |
| Commit timeout | Sever connection at commit boundary | Do not blindly retry with new command; reconcile |

### 20.1. Integration test sample for optimistic versioning

```java
@Test
void staleVersionMustNotShipOrder() {
    UUID orderId = fixtures.createPaidOrderAtVersion(3);

    // First call succeeds and transaction commits.
    shipmentService.markShipped(tenantId, orderId, 3);

    // Second call with stale version must fail.
    assertThrows(IllegalStateException.class,
        () -> shipmentService.markShipped(tenantId, orderId, 3));

    // Verify in a fresh connection/transaction.
    assertEquals("SHIPPED", orderQueries.status(orderId));
    assertEquals(4L, orderQueries.version(orderId));
    assertEquals(1L, outboxQueries.countShipEvents(orderId));
}
```

This is a conceptual JUnit test assuming fixtures, services, and query helpers exist. Tests must inspect committed state **via a new connection or persistence context**, not merely in-memory ORM-managed Java objects.

### 20.2. Testing rollback when a step returns count = 0

```java
@Test
void failedStockUpdateRollsBackReservation() {
    UUID requestId = UUID.randomUUID();
    fixtures.setAvailable("BOOK-01", 0);

    assertThrows(InsufficientStockException.class,
        () -> reservationService.reserve(requestId, "BOOK-01", 1));

    assertFalse(reservationQueries.exists(requestId));
    assertEquals(0, stockQueries.available("BOOK-01"));
}
```

If the service inserts the reservation before deducting stock, the test must prove the transaction **rolls back the reservation** when stock deduction returns 0. Checking only `executeUpdate() == 0` without inspecting post-failure DB state does not prove atomicity.

### 20.3. Test conditions to avoid false positives

- Make transaction boundaries explicit in every test. Annotating the test method itself with `@Transactional` so the framework auto-rolls back can hide commit bugs in the service.
- Concurrency tests require multiple independent connections/transactions, not sequential calls.
- Never rely on JDBC mocks to prove locking/isolation behavior of real PostgreSQL.
- Test batches against the target driver and DBMS because `SUCCESS_NO_INFO`, retries, and error handling differ.
- When verifying cascaded deletes, query related tables directly afterward instead of inferring totals from parent `DELETE` counts.

## 21. Misconceptions to avoid

**"No exception means the update succeeded."** False. Valid statements can match 0 rows when predicates fail.

**"Row count 0 always means record not found."** False. It can mean wrong version, tenant, status, or conflict skip.

**"Row count 1 always means business success."** False. It proves neither authorization, multi-row invariants, outbox insertion, nor commit.

**"Row count > 0 proves data is durable."** False. The transaction may still be uncommitted or roll back.

**"`UPDATE` setting the same value always returns count 0."** False. Counting depends on DBMS/driver, and PostgreSQL commonly counts matched/updated rows even when values stay unchanged.

**"Cascade-deleting a parent with 5 children makes `DELETE` return 6."** False. Do not assume FK/trigger side effects are summed into the direct count.

**"Checking `executeBatch()[i] == 1` is enough."** False. `SUCCESS_NO_INFO` or `BatchUpdateException` with partial results can occur; follow driver and transaction contracts.

**"Checking `SELECT COUNT(*)` guarantees the next `UPDATE` affects that many rows."** False. Concurrent writes can intervene; use proper predicates, locks, or isolation.

**"JPA bulk updates automatically sync entities in context."** False. Bulk DML can leave managed entities stale and skips automatic version checks/increments.

**"Checking row counts removes the need for logs/audits and idempotency."** False. Row counts do not explain failures, resolve unknown commit outcomes, or prevent duplicate events.

## 22. Practice scenarios

### Exercise A — Versioned state transition

An order has `status=PAID, version=7`. Two workers concurrently send `markShipped(version=7)`.

1. Write the conditional `UPDATE` filtering by ID, tenant, status, and version.
2. What counts can each worker receive under PostgreSQL `READ COMMITTED`?
3. If a worker gets count 0, why must it not overwrite with `UPDATE WHERE id=?`?
4. How do you verify the outcome after one worker hits a timeout on `commit()`?

### Exercise B — Tenant-scoped list deletion

An admin requests deleting 12 records in tenant A. `DELETE` returns count 9.

List at least four valid reasons; distinguish what can be concluded from the row count alone versus what requires an authorized query/reconciliation. Design the response so tenant B's resources are never disclosed.

### Exercise C — Bulk job

A job transitions `ACTIVE → EXPIRED` where `expires_at < now()`. One run returns count = 0.

When is this normal? When does it signal a broken job? Propose backlog metrics, diagnostic queries, and how to avoid races with session renewal.

### Exercise D — JDBC batch

An `executeBatch()` returns `[1, SUCCESS_NO_INFO, 0]`.

1. Can you confirm all three IDs were updated?
2. If all-or-nothing is required, how do you handle this?
3. If partial success is allowed, what details are needed to respond accurately to the client?
4. Why is testing against the real driver essential?

### Exercise E — UPSERT and idempotency

An app inserts `request_id` into a uniquely constrained table via `ON CONFLICT DO NOTHING`. A retry reports count 0.

Design verification steps distinguishing "same request, same payload, safe to replay old result" from "same key, different payload, must reject," and state how to handle unknown commit outcomes.

### Exercise F — SQL RETURNING

Write a PostgreSQL query updating `orders.status` and incrementing `version` under old conditions, returning `id, status, version`. Explain why JDBC `executeQuery()` with `RETURNING` can be more informative than `executeUpdate()`, yet still does not prove commit.

### Exercise G — Parent and child deletion

An order has six line items. Deleting the parent with `ON DELETE CASCADE` returns count 1. Explain why that is not a bug, and how to verify all child lines were deleted after commit.

### Reasoning guide

For each scenario, answer sequentially:

1. **Business contract:** Must the operation touch exactly 1 row, 0 to N rows, or exact N rows?
2. **Predicates:** Are ID, tenant, version, status, and data conditions inside `WHERE`?
3. **Result:** Which statement does row count reflect directly, and what convention does the DBMS/driver use?
4. **Transaction:** Which steps must roll back if count diverges from expectation?
5. **Concurrency:** Do predicates remain valid under two concurrent writers?
6. **Commit/retry:** If outcome is unknown, do you have idempotency and reconciliation?
7. **Observability:** How should counts, conflicts, and backlogs be recorded?

## 23. Implementation checklist for write operations

1. Defined expected row counts from **business rules**, not a habit of "always check == 1"?
2. Do queries filter properly by **key, tenant, authorization, status, version**, and domain predicates?
3. Are columns requiring uniqueness/FK/check constraints protected in the database?
4. After `executeUpdate()` or equivalent, do you check counts **before** proceeding to dependent steps?
5. On `0`, does the API safely distinguish missing, conflict, invalid state, and idempotent replay?
6. On unexpectedly large counts, do safety thresholds halt or roll back the operation?
7. With JPA bulk DML, are stale persistence contexts and versions explicitly managed?
8. With batches, are `SUCCESS_NO_INFO`, `EXECUTE_FAILED`, `BatchUpdateException`, and partial execution handled?
9. With UPSERT, are DBMS row-count rules, payload comparisons, and idempotency keys understood?
10. With cascade `DELETE`, are direct counts separated from child rows and external side effects?
11. Do all-or-nothing steps share **the same transaction** and confirm only after `commit()`?
12. On commit timeouts, does reconciliation avoid duplicate side effects?
13. Have **0, 1, >1, rollback, concurrent writers, retries, and ambiguous commits** been tested?
14. Do monitoring metrics separate statements executed, rows affected, transactions committed, and business completions?

**Principle to remember:** Treat affected row counts as **an essential verification gate at the write boundary**, not a throwaway logging number. Combine row counts with keys, constraints, conditional updates, transactions, and concurrency control before declaring success or retrying. That discipline prevents Java applications from reporting "false success," preserves invariants, and keeps persistence errors verifiable.
