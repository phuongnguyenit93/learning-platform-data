# Optimistic Concurrency Control with a Version Column

## 1. The Problem: Two Users Editing the Same Record

A Java application using **JDBC** to access a relational database frequently receives concurrent requests. One administrator may edit inventory while another process is updating the exact same product. If each process reads the data, performs calculations in Java, and writes back without checking whether the data has changed, the newer update can overwrite the previous update's result.

Suppose product stock `301` currently has **12** units:

1. A reads quantity `12` and intends to decrease it by `3`, calculating `9`.
2. B also reads quantity `12` and intends to decrease it by `1`, calculating `11`.
3. A writes `9` to the database.
4. B writes `11` to the database based on the previously read result.

The final result is `11`, even though applying both operations as expected should leave `8`. One update was lost: this is a form of **lost update**.

```mermaid
sequenceDiagram
    participant A as Process A
    participant DB as Database
    participant B as Process B
    A->>DB: SELECT available_qty = 12
    B->>DB: SELECT available_qty = 12
    A->>DB: UPDATE available_qty = 9
    DB-->>A: Success
    B->>DB: UPDATE available_qty = 11
    DB-->>B: Success
    Note over DB: Result is 11, A's change is lost
```

**Optimistic concurrency control** solves this type of conflict by assuming conflicts are relatively rare. The application does not hold an exclusive lock for the entire duration a user views or edits data. Instead, at write time, the application checks whether the record is still at the **version that was read**.

In JDBC, the common approach is to add a `version` column to the table, include the old version in `WHERE`, and increment the version in the `UPDATE` statement itself. The return value of `PreparedStatement.executeUpdate()` indicates whether the statement applied to a matching row.

**After this lesson, you will be able to:**

- Explain why reading and then writing solely by primary key can cause lost updates.
- Design a `version` column and conditional versioned SQL update statements.
- Map `version` via `ResultSet`, pass the read version through the business layer, and use `PreparedStatement` for safe writes.
- Interpret `executeUpdate()` returning `0`, `1`, or more than `1`; distinguish data conflicts from SQL errors.
- Combine optimistic locking with transactions, business conditions, retry handling, and object locking scope.

## 2. How Does the Version Check Mechanism Work?

Add a non-null integer column `version` to each record, initially `0`:

```sql
CREATE TABLE inventory_items (
    id            BIGINT PRIMARY KEY,
    tenant_id     BIGINT NOT NULL,
    sku           VARCHAR(60) NOT NULL,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0),
    version       BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    updated_at    TIMESTAMP
);
```

Example row:

| id | tenant_id | sku | available_qty | version |
|---|---|---|---|---|
| 301 | 9 | `KB-01` | 12 | 4 |

At read time, the application receives **both the data and version = 4**. When writing, instead of updating by ID alone, it uses:

```sql
UPDATE inventory_items
SET available_qty = ?,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = ?
  AND tenant_id = ?
  AND version = ?;
```

The final parameter must be the **version read before the user decided to edit**. For example, `expectedVersion = 4`.

- If no one has updated row `301` since the read, the version is still `4`; the statement affects one row and stores `version = 5`.
- If another process has already modified the row and incremented the version to `5`, the `version = 4` condition is no longer true; the stale command cannot overwrite the newer record via a normal update. Depending on the DBMS, isolation level, and execution schedule, the operation may return `0` or raise a conflict/serialization error to handle.
- If the ID does not exist or the row belongs outside the permitted `tenant_id`, the statement also affects zero rows. From the number `0` alone, these causes cannot be definitively distinguished.

**Two components must go together:** checking `WHERE version = ?` and incrementing `SET version = version + 1`. Checking without incrementing allows other requests to still write with the old version. Incrementing without checking allows later requests to overwrite data based on stale reads.

```mermaid
sequenceDiagram
    participant A as Process A
    participant DB as Database
    participant B as Process B
    A->>DB: Read quantity = 12, version = 4
    B->>DB: Read quantity = 12, version = 4
    A->>DB: UPDATE quantity = 9, version = version + 1 WHERE version = 4
    DB-->>A: affectedRows = 1, version = 5
    B->>DB: UPDATE quantity = 11, version = version + 1 WHERE version = 4
    DB-->>B: affectedRows = 0 (stale read)
    Note over DB: A's data is protected from being overwritten
```

The diagram depicts the typical outcome when updates execute sequentially and commit successfully. If two transactions hold different snapshots at a high isolation level, the database may report a concurrent update error instead of merely returning an update count of `0`. Outcomes must be verified against the specific DB and driver.

## 3. Designing the Version Column and Data Contract

The version column should have the following properties:

| Rule | Reason |
|---|---|
| `BIGINT NOT NULL` | Avoids comparisons with `NULL` and provides a large enough range for many updates. |
| Initialize consistently to `0` or `1` | Each record needs a clear starting point; increment rules must be consistent. |
| Increment whenever protected data changes | Requests that read an older version need to be detected as stale. |
| Increment inside the DB's `UPDATE` statement itself | Do not use a precomputed version value written without a protective predicate. |
| Preserve the read version value on the request side | Replacing it with a newly fetched version right before writing bypasses real conflict detection. |
| Verify the update returns exactly one row | Confirms the statement actually matched a record at execution time. |

`version` is a record change counter, **not an authorization token**. Requests must still verify that the user has permission to access the record and include `tenant_id` or owner-scope constraints in `WHERE`.

Do not rely solely on `updated_at` as a version without evaluating timestamp precision, DB/driver rounding, and the possibility of two updates sharing the same timestamp. Some DBMSs offer auto-generated change tokens, but this example uses `BIGINT` to illustrate a standard mechanism portable via JDBC across many DBMSs.

A `BIGINT` value has a limit: if a row reaches the maximum, `version + 1` can cause an overflow error or DBMS-dependent behavior. An operational policy is needed when approaching the limit; the Java example below rejects `Long.MAX_VALUE`.

## 4. Reading Data and Version via `ResultSet`

The application must pass both current data and `version` to where the user or service makes the update decision. Example Java model using a `record` (Java 17+):

```java
public record InventoryItem(
        long id,
        long tenantId,
        String sku,
        int availableQuantity,
        long version) {

    public InventoryItem {
        if (id <= 0 || tenantId <= 0 || availableQuantity < 0 || version < 0) {
            throw new IllegalArgumentException("Invalid inventory item");
        }
    }
}
```

Repository using `DataSource` and `PreparedStatement` to read data:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class InventoryRepository {
    private final DataSource dataSource;

    public InventoryRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<InventoryItem> findById(long itemId, long tenantId)
            throws SQLException {
        String sql = """
                SELECT id, tenant_id, sku, available_qty, version
                FROM inventory_items
                WHERE id = ? AND tenant_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, itemId);
            ps.setLong(2, tenantId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                return Optional.of(new InventoryItem(
                        rs.getLong("id"),
                        rs.getLong("tenant_id"),
                        rs.getString("sku"),
                        rs.getInt("available_qty"),
                        rs.getLong("version")
                ));
            }
        }
    }
}
```

With the sample table, `version` is `BIGINT NOT NULL`, so `getLong("version")` can be read directly into a `long`. If a real schema allows `NULL`, `getLong()` returns `0` for null; in that case, call `wasNull()` immediately after reading to distinguish it. A better design for a version column is `NOT NULL`.

The application can return the read record to the UI as a DTO containing `version`, or use it as the comparison value in an update request. When the user clicks "Save", send the **version displayed when editing began**, rather than reading the latest version and attaching it to the old update. Blindly fetching and using the newest version defeats conflict detection.

## 5. Updating with `PreparedStatement` and Checking Row Counts

Continuing in `InventoryRepository`, add the following method:

```java
public enum UpdateOutcome {
    UPDATED,
    NOT_APPLIED
}

public UpdateOutcome setQuantityIfVersionMatches(
        long itemId,
        long tenantId,
        long expectedVersion,
        int newQuantity) throws SQLException {

    if (itemId <= 0 || tenantId <= 0 || newQuantity < 0) {
        throw new IllegalArgumentException("Invalid update arguments");
    }
    if (expectedVersion < 0 || expectedVersion == Long.MAX_VALUE) {
        throw new IllegalArgumentException("Invalid version");
    }

    String sql = """
            UPDATE inventory_items
            SET available_qty = ?,
                version = version + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
              AND tenant_id = ?
              AND version = ?
            """;

    // Example of a standalone statement, assuming connection is provided in auto-commit mode.
    try (Connection connection = dataSource.getConnection()) {
        if (!connection.getAutoCommit()) {
            throw new SQLException("This method expects auto-commit mode");
        }

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setInt(1, newQuantity);
            ps.setLong(2, itemId);
            ps.setLong(3, tenantId);
            ps.setLong(4, expectedVersion);

            int affectedRows = ps.executeUpdate();
            if (affectedRows == 1) {
                return UpdateOutcome.UPDATED;
            }
            if (affectedRows == 0) {
                return UpdateOutcome.NOT_APPLIED;
            }
            throw new SQLException(
                    "Expected at most one row, changed " + affectedRows);
        }
    }
}
```

**How to interpret the result:**

- `UPDATED`: one row matching the version condition was updated. In the standalone `autoCommit = true` example, JDBC commits when the update statement completes per auto-commit rules.
- `NOT_APPLIED`: no rows were reported affected. Either the ID/tenant is wrong or the version changed. To return a detailed message to the user, perform an authorized follow-up lookup while remembering that state can continue changing concurrently.
- `SQLException`: SQL execution, constraint, or connection error. Do not automatically translate every `SQLException` into "data was modified by someone else".
- If `affectedRows > 1` when `id` is a primary key, something is abnormal in the query contract or schema; do not treat this as success.

The update statement always modifies `version` when matching a row, avoiding a common ambiguity of an `UPDATE` that only reassigns the existing column value. Still, how drivers report affected rows can vary by SQL type and database; verify in a real environment.

**Example scope:** this is a standalone write on an auto-commit connection. When an update belongs to a multi-step transaction, use the same `Connection` managed by the transaction owner and verify the final `commit()` before reporting overall business success.

### Tracking the New Version

If the old version was `4` and `UPDATE` returned `1`, the new version under this SQL contract is `5`. When returning data to the caller, `expectedVersion + 1` can be used once the operation is known to have committed. If the DB has triggers or other mechanisms affecting `version`, or you need certainty about the stored post-commit value, re-query the record by ID/tenant.

Do not mutate the held Java object to the new version **before** receiving a successful result from the DB. If the update fails, the client-side edit is still based on the old snapshot and must be resolved as a conflict.

## 6. Why Is `SELECT` Before `UPDATE` Not Enough?

An error-prone approach:

```java
// Concurrency-flawed pattern, for illustration only.
InventoryItem latest = repository.findById(id, tenantId).orElseThrow();
if (latest.version() == expectedVersion) {
    // Immediately after checking, another transaction can update the record.
    // UPDATE inventory_items SET available_qty = ? WHERE id = ?;
}
```

Checking `version` in Java before updating creates a gap between reading and writing (**time-of-check to time-of-use**). Two transactions can both pass the `if` check and then overwrite each other if the SQL only filters by ID.

The solution is to have the database evaluate the condition **inside the update statement itself**:

```sql
UPDATE inventory_items
SET available_qty = ?,
    version = version + 1
WHERE id = ?
  AND tenant_id = ?
  AND version = ?;
```

The database evaluates the condition and applies the update as a transaction-controlled write operation. However, this does not mean all concurrency risks vanish: steps outside this statement may still require transactions, database constraints, or additional locking.

### Typical Two-Request Timeline

| Time | Process A | Process B | DB |
|---|---|---|---|
| T1 | Reads `qty = 12, version = 4` |  | `qty = 12, v4` |
| T2 |  | Reads `qty = 12, version = 4` | `qty = 12, v4` |
| T3 | Writes `qty = 9 WHERE version = 4` |  | `qty = 9, v5`; count `1` |
| T4 |  | Writes `qty = 11 WHERE version = 4` | Version mismatch; count `0` in typical case |
| T5 |  | Re-reads `qty = 9, version = 5` | `qty = 9, v5` |
| T6 |  | After re-evaluating business logic, may write `qty = 8 WHERE version = 5` | `qty = 8, v6` if successful |

Request B must decide anew based on the fresh data. For decrementing stock by one unit, recomputing may work; for editing a multi-field form, blindly overwriting with all old contents could erase A's edits.

## 7. Combining Version Checks with Business Conditions

**Matching a version does not replace checking business rules.** For instance, to confirm an order only when it is still `PENDING`, belongs to the caller's tenant, and has valid quantities:

```sql
UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE id = ?
  AND tenant_id = ?
  AND status = 'PENDING'
  AND version = ?;
```

A result of `0` may be due to a stale version **or** the order having already transitioned state. The application layer can return a general response such as "Request is no longer valid, please reload" when it lacks enough information to distinguish them.

For inventory, another option is expressing the constraint directly in SQL:

```sql
UPDATE inventory_items
SET available_qty = available_qty - ?,
    version = version + 1
WHERE id = ?
  AND tenant_id = ?
  AND version = ?
  AND available_qty >= ?;
```

Pass the same positive `requestedQty` for the first and last parameters. This command protects both **sufficient stock** and **the read version**. If only an independent stock addition/subtraction is needed, forcing the caller to supply a version may be unnecessary; `UPDATE ... SET available_qty = available_qty - ? WHERE available_qty >= ?` is already an important conditional update. Versioning is more useful when the write decision depends on a snapshot of multiple attributes or when all concurrent modifications must be detected.

### Deletions and Soft Deletes

Optimistic locking also applies to `DELETE`:

```sql
DELETE FROM inventory_items
WHERE id = ?
  AND tenant_id = ?
  AND version = ?;
```

If the application uses soft deletes via a `deleted_at` column, a suitable statement might be:

```sql
-- Example assumes the table has a deleted_at TIMESTAMP NULL column.
UPDATE inventory_items
SET deleted_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = ?
  AND tenant_id = ?
  AND version = ?
  AND deleted_at IS NULL;
```

The soft-delete statement applies only to rows not yet marked deleted, while also preventing a request holding a stale version from re-applying it. Queries reading active rows must also filter `deleted_at IS NULL`.

## 8. Optimistic Locking and Transaction Isolation

The `version` column is a **data- and application-layer conflict-detection mechanism**, whereas the isolation level defines which concurrent read/write phenomena the DB permits within a transaction. The two mechanisms complement each other.

| Mechanism | Primary protection | Limitations |
|---|---|---|
| `WHERE version = ?` | Detects whether the record changed since the caller's snapshot; protects same-row updates if every write path follows the convention. | Does not automatically protect multi-row invariants or aggregate queries. |
| `READ_COMMITTED` | Typically prevents reading uncommitted data. | Concurrent update scenarios can still occur; requires appropriate predicates and locks. |
| `REPEATABLE_READ` | Provides repeatable reads per DB semantics. | Concurrent update/phantom behavior differs across DBs; does not implicitly replace versioning. |
| `SERIALIZABLE` | Aims for effects equivalent to serial execution. | Can trigger serialization errors requiring full transaction retries; higher cost depending on workload. |
| Pessimistic locks, e.g. `SELECT ... FOR UPDATE` | Locks relevant rows or ranges from read to write per DB rules. | Can increase lock waits and deadlocks; syntax and lock scope vary by DB. |

Isolation levels in JDBC are configured via `Connection.setTransactionIsolation(...)`, for example:

```java
connection.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
```

Configure the isolation level according to business characteristics and DB/driver capabilities. `READ_COMMITTED` combined with versioning can solve **single-row** lost updates when every write increments and checks the version, but does not automatically guarantee invariants over totals, row counts, or multi-table relationships.

**Write skew** illustrates the limitation: two transactions both read "there must be at least one doctor on call" and then each takes a different doctor off call. Each row has its own version so both updates can succeed, leaving 0 doctors on call. Shared invariants must be protected appropriately: DB constraints if expressible, updating a shared coordinator row, locking related rows/groups, or using higher isolation depending on the DB.

## 9. A Transaction Spanning Multiple Records

Suppose transferring quantity between two warehouses. We must ensure both decrementing the source and incrementing the target succeed. Each statement uses its own version, but **both must reside in the same transaction**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

// Outline of a service method body, sharing a single Connection.
// expectedSourceVersion and expectedTargetVersion were read earlier.
try (Connection connection = dataSource.getConnection()) {
    if (!connection.getAutoCommit()) {
        throw new SQLException("Example expects an unmanaged connection");
    }
    connection.setAutoCommit(false);
    boolean transactionEnded = false;
    try {
        String decrease = """
                UPDATE inventory_items
                SET available_qty = available_qty - ?, version = version + 1
                WHERE id = ? AND tenant_id = ?
                  AND version = ? AND available_qty >= ?
                """;
        int sourceCount;
        try (PreparedStatement ps = connection.prepareStatement(decrease)) {
            ps.setInt(1, quantity);
            ps.setLong(2, sourceId);
            ps.setLong(3, tenantId);
            ps.setLong(4, expectedSourceVersion);
            ps.setInt(5, quantity);
            sourceCount = ps.executeUpdate();
        }

        if (sourceCount != 1) {
            throw new SQLException("Source changed or stock is insufficient");
        }

        String increase = """
                UPDATE inventory_items
                SET available_qty = available_qty + ?, version = version + 1
                WHERE id = ? AND tenant_id = ? AND version = ?
                """;
        int targetCount;
        try (PreparedStatement ps = connection.prepareStatement(increase)) {
            ps.setInt(1, quantity);
            ps.setLong(2, targetId);
            ps.setLong(3, tenantId);
            ps.setLong(4, expectedTargetVersion);
            targetCount = ps.executeUpdate();
        }

        if (targetCount != 1) {
            throw new SQLException("Target changed or is missing");
        }

        connection.commit();
        transactionEnded = true;
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
            transactionEnded = true;
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    } finally {
        // Do not enable auto-commit if rollback failed: that could
        // commit an unfinished transaction.
        if (transactionEnded) {
            connection.setAutoCommit(true);
        }
    }
}
```

This is a structural example inside a service method, assuming `dataSource` and parameters `sourceId`, `targetId`, `tenantId`, `quantity`, `expectedSourceVersion`, `expectedTargetVersion` are declared and validated. Production use should require `quantity > 0`, `sourceId != targetId`, and check for stock overflow risks.

**If the source write succeeds but the target reports a conflict, roll back the entire transaction** to restore source inventory. Without a transaction, once source stock is decremented you cannot rely solely on the target returning `0` to "auto-heal" state. With framework-managed transactions, the service layer should use the framework's connection/transaction; do not call `setAutoCommit(false)` on a connection belonging to another transaction.

In this example, once `connection.commit()` succeeds, both changes are confirmed together. If commit fails or the connection drops, you cannot deduce from two `executeUpdate() == 1` results that the outcome was persisted durably. When communicating with external services, consider an outbox or appropriate reconciliation mechanism.

## 10. Choosing How to Handle Detected Conflicts

When an update returns `0` due to a version mismatch, different policies fit different business cases:

| Business operation | Usually sensible handling |
| --- | --- |
| Editing a multi-field form | Notify that the data changed, let the user load the new version and compare fields to keep. |
| Adjusting stock by subtracting a quantity | Can re-read, recompute, and retry while stock remains sufficient; limit attempt count. |
| Confirming payments, bookings, transfers | Must guard the request with an idempotency key/business identifier and verify current status; do not retry blindly. |
| Workflow state transitions | Retry only if the new state still permits the transition and user conditions remain valid. |
| Syncing data from external sources | Choose a reconciliation or precedence strategy by explicit rules; do not overwrite the newer version by default. |

Typical handling flow:

1. Write `UPDATE ... WHERE version = expectedVersion` with other business predicates.
2. If affected rows equals `1` and the transaction commits, return success.
3. If `0`, return a meaningful result like `CONFLICT_OR_NOT_FOUND`; optionally read the new state **after checking authorization**.
4. If retrying, reload the data, re-evaluate business rules, and prepare a new update statement with the new version. Cap retries, enforce a timeout, and apply backoff where appropriate.
5. If the DB throws `SQLException` due to deadlock, serialization, or timeout, classify separately using SQLState/error codes and driver rules. In some cases the **entire transaction** must re-run on a new connection/transaction.

Do not treat incrementing `version` or retrying as a substitute for **idempotency**. A request submitted twice can still cause duplicate effects in other systems without a request identifier or business constraint preventing duplicate execution.

### Responding via API

At the HTTP layer, an API can return the version to the client and accept it as a precondition on updates, for example via `ETag` / `If-Match` if appropriate for the design. Status codes such as `409 Conflict` or `412 Precondition Failed` are chosen per the API contract. JDBC only provides SQL results; mapping to API error codes belongs to the application layer.

The version value sent by the caller is information **for conflict checking**, not proof that they are authorized to edit the record. Always derive permissions and tenant from a trusted authentication context.

## 11. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `UPDATE ... WHERE id = ?` without filtering version | Stale requests can overwrite newer ones. | Add `WHERE version = ?`. |
| Checking version with `SELECT` then updating only by ID | Race window between read and write. | Check version in the **same UPDATE statement**. |
| Filtering by version but forgetting to increment it | Multiple requests keep using the old version and succeed. | `SET version = version + 1` on every protected update. |
| Replacing `expectedVersion` with the latest value right before writing | Bypasses stale-snapshot detection. | Keep the version read alongside the data the user edited. |
| Checking only `affectedRows > 0` | May accept unintended multi-row updates. | For primary-key operations, require `== 1`. |
| Reporting "version conflict" for every `0` result | Fails to distinguish wrong tenant, missing ID, or other business predicates. | Return a neutral result or perform an authorized lookup. |
| Not all write paths increment version | Another write path can bypass protection. | Standardize the write convention across repositories, jobs, and ops tools. |
| Using `updated_at` as version without checking precision | Two updates can share the same timestamp and go undetected. | Prefer a monotonically incrementing version column. |
| Enabling per-row version and assuming all multi-row conditions are safe | Write skew or aggregate invariant violations can still occur. | Use appropriate locks/constraints or aggregate-level versioning. |
| Inspecting only the count before `commit()` | The transaction may roll back or fail to commit. | Confirm results after the transaction boundary. |
| Automatically retrying infinitely on conflict | Wastes load, masks business conflicts, may repeat external side effects. | Conditional, bounded retries with idempotency guarantees. |

### A Note on Bulk Updates

`UPDATE inventory_items SET ... WHERE tenant_id = ?` can affect multiple rows. If optimistic locking is needed per **individual** row, each row must be checked against its corresponding expected version, or the operation must use a reliable aggregate-level check. Simply incrementing the version across the whole set without expected-version predicates cannot accurately detect edits made since the user read the data.

When using `PreparedStatement.addBatch()` and `executeBatch()`, a driver may return `Statement.SUCCESS_NO_INFO` instead of a specific count. For operations requiring confirmation of exactly `1` row per update, do not treat `SUCCESS_NO_INFO` as sufficient evidence that an optimistic update succeeded. Use an appropriate verification mechanism or execution strategy.

## 12. Version Scope: A Single Row or an Aggregate?

For a simple business object stored in a single row, that row's `version` column is usually sufficient to stop two requests from mutating based on the same snapshot.

However, an **aggregate** such as an order may consist of an `orders` row and multiple `order_items` rows. If request A edits order details in `orders` while request B edits an item without incrementing the order's version, the two operations can break a shared invariant even though each table has its own version column.

For example, a business rule requires the order total to equal the sum of item prices. When an item changes, if the total on `orders` was computed from an older snapshot and written back, a conflict can occur that child-row versions do not catch. Approaches to handle this:

- Place the version on the **aggregate root** (`orders.version`), incrementing it whenever any component affecting the shared invariant changes.
- Put interdependent changes into the same transaction and check the parent row's update count.
- Use data constraints or appropriate locks if the invariant must hold across multiple concurrent records.

Clearly define the scope of a "unit protected from overwriting": a data row, a set of rows, or a business aggregate. A version column only protects the **scope in which every write path adheres to the check-and-increment contract**.

## 13. Hands-On Exercise with Two JDBC Connections

Perform on a test database with a JDBC driver and `DataSource`:

1. Create the `inventory_items` table; insert row `id = 301`, `tenant_id = 9`, `available_qty = 12`, and `version = 4`.
2. Read the same row through two access sessions A and B using `findById(301, 9)`. Confirm both receive `version = 4`.
3. Have A update the quantity to `9` with `expectedVersion = 4`; confirm `executeUpdate() == 1` and the DB holds `version = 5`.
4. Have B update the quantity to `11` with the stale version `4`; in this sequential ordering, confirm the update is not applied (typically `0`). Verify the quantity remains `9`.
5. Re-read version `5`, re-evaluate the business logic, and have B update to `8` when valid; confirm `version = 6`.
6. Attempt an update with the same ID but a different `tenant_id`; verify zero rows are affected and do not leak access details from the outcome.
7. Run two genuinely concurrent transactions at the active isolation level; record whether the DB returns `0`, waits on a lock, or throws a serialization/deadlock error. After an error, roll back and handle according to driver conventions.
8. Test a two-row update flow inside one transaction. Deliberately alter the target row's version before writing; confirm rollback also reverts the source row update.

### Self-Assessment Questions

- Why is `SELECT version` followed by an `if` check in Java insufficient to prevent lost updates?
- Why must the `UPDATE` statement contain both `WHERE version = ?` and `SET version = version + 1`?
- When affected rows equals `0`, what other causes exist besides a version conflict?
- If a transaction updates three rows, two succeed, and the third hits a conflict, when should the entire transaction be rolled back?
- When is it necessary to combine optimistic locking with pessimistic locking or higher isolation?
- Why might per-child-row versions be insufficient to protect an entire aggregate's invariant?

### Key Takeaway

**Optimistic locking with a `version` column** detects write requests built on a record that has already changed. Through JDBC, the application reads the version via `ResultSet`, passes the read version into `PreparedStatement`, updates with `WHERE version = ?`, and increments `version = version + 1` in the same SQL statement. `executeUpdate()` indicates whether the command applied to exactly one row; the transaction determines when changes are committed. This mechanism protects same-row operations well when all write paths comply, while multi-row invariants, business state, and external side effects still require appropriate transaction, constraint, and conflict-handling design.
