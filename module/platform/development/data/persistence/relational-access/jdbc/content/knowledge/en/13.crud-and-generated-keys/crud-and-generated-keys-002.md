# Checking Affected Row Counts to Verify Business Conditions

## 1. Why Does the Affected Row Count Matter in CRUD?

In a Java application accessing a relational database with **JDBC**, an update operation does not just need to execute an SQL statement without throwing errors. The application also needs to know **whether the intended record was actually affected**. For example:

- A user approves an order: only an order currently in `PENDING` status may be approved.
- A customer cancels an order: only the order owner and an unshipped order may be cancelled.
- A warehouse dispatches stock: available quantity must be sufficient before deducting.
- A system edits data: a record already modified by someone else must not be silently overwritten.
- A delete feature: was exactly one record actually deleted?

For data-modifying statements, JDBC provides `PreparedStatement.executeUpdate()` to execute SQL and return the **affected row count** (update count). Combining business conditions in the `WHERE` clause and checking this result enables the application to make more accurate decisions.

For example:

```sql
UPDATE orders
SET status = 'APPROVED'
WHERE id = ?
  AND status = 'PENDING';
```

If the statement affects **one row**, the system has grounds to conclude that the status transition was applied to an order meeting the SQL condition. If it affects **zero rows**, either the order does not exist or its status is no longer `PENDING`. You cannot infer the exact cause from `0` alone.

> The affected row count is evidence of **the SQL statement's execution result on the current connection**; it does not by itself guarantee that the transaction has committed, that messages were sent, or that all external systems have completed.

After this lesson, you will be able to use `DataSource`, `PreparedStatement`, and `executeUpdate()` to verify business conditions during CRUD operations; detect failures caused by state or contention; and coordinate update counts with transactions, optimistic locking, and batching.

## 2. What Does `executeUpdate()` Return?

JDBC API:

```java
int affectedRows = preparedStatement.executeUpdate();
```

`executeUpdate()` is used for data-modifying SQL statements such as `INSERT`, `UPDATE`, `DELETE`, and certain other SQL statements that do not return a `ResultSet`. For ordinary DML operations, the result is the number of rows reported as affected by the statement. `executeQuery()` is used for queries returning a `ResultSet`, such as `SELECT`.

| Return Value | Common Interpretation for Single-Row DML | Action to Consider |
|---|---|---|
| `0` | No rows matched the condition; some DBs/drivers may report rows actually changed rather than rows matched. | Review the condition, state, or decide that the operation was not applied. |
| `1` | One row was reported as affected. | Can be considered successful at the statement level when `WHERE` fully expresses the business conditions. |
| `> 1` | Multiple rows were affected. | If only one record should be modified, this is an error to detect; roll back if inside a transaction. |

Two common points of confusion:

1. **Matched rows versus actually modified rows** can differ depending on the DBMS, how SQL is written, and driver configuration. For example, `UPDATE orders SET status = 'PAID' WHERE id = 10` when that row is already `PAID` may return different update counts across environments. Do not rely on repeated updates with the same value to detect a business change unless you know your system's convention.
2. `executeUpdate()` can also return `0` for non-DML statements such as certain DDL statements. Only interpret `0` as "record not found" when executing the corresponding DML.

For operations that genuinely mutate version or quantity values—such as `version = version + 1` or `stock = stock - ?` with a positive decrement—a qualifying row will have its data value changed. This avoids most of the ambiguity of an `UPDATE` that leaves values unchanged.

If a statement can affect more than `Integer.MAX_VALUE` rows, JDBC also provides `executeLargeUpdate()` returning `long`; check whether your driver supports it. For single-record operations, `executeUpdate()` is the usual choice.

## 3. Illustrative Data Model

Suppose an ordering system has these tables:

```sql
CREATE TABLE orders (
    id         BIGINT PRIMARY KEY,
    tenant_id  BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity   INTEGER NOT NULL,
    status     VARCHAR(20) NOT NULL,
    version    BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMP
);

CREATE TABLE inventory (
    product_id    BIGINT PRIMARY KEY,
    available_qty INTEGER NOT NULL
);
```

Sample initial data:

| `id` | `tenant_id` | `product_id` | `quantity` | `status` | `version` |
|---|---|---|---|---|---|
| 101 | 7 | 5001 | 2 | `PENDING` | 3 |
| 102 | 7 | 5001 | 1 | `APPROVED` | 1 |
| 103 | 8 | 5002 | 4 | `PENDING` | 0 |

The system may specify: **each approval updates only a single order belonging to the caller's tenant, currently in `PENDING` status, and unmodified since the user read the data**.

Here, `tenant_id` comes from the application's trusted authentication context, never trusting an arbitrary tenant value supplied by the caller. The `version` column is used for optimistic locking, explained in a later section.

## 4. Verifying Exactly One Row During a State Transition

Instead of querying the status, checking it in Java, and updating with only `id` in the condition, place the required conditions directly into the SQL:

```sql
UPDATE orders
SET status = 'APPROVED',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = ?
  AND tenant_id = ?
  AND status = 'PENDING'
  AND version = ?;
```

This is a conditional DML statement: identifying qualifying rows and updating occur in the same SQL operation, avoiding the gap between reading state and writing based on stale state.

The JDBC repository can define explicit business outcomes:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

enum ApprovalResult {
    APPLIED,
    NOT_APPLIED
}

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public ApprovalResult approveIfPending(
            long orderId, long tenantId, long expectedVersion)
            throws SQLException {

        String sql = """
                UPDATE orders
                SET status = 'APPROVED',
                    version = version + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                  AND tenant_id = ?
                  AND status = 'PENDING'
                  AND version = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, orderId);
            statement.setLong(2, tenantId);
            statement.setLong(3, expectedVersion);

            int affectedRows = statement.executeUpdate();
            if (affectedRows == 1) {
                return ApprovalResult.APPLIED;
            }
            if (affectedRows == 0) {
                return ApprovalResult.NOT_APPLIED;
            }
            throw new SQLException(
                    "Expected at most one order, updated " + affectedRows);
        }
    }
}
```

This code uses standard JDBC APIs. `PreparedStatement` binds `?` parameters with `setLong()`, avoiding concatenating user data into SQL. `try-with-resources` closes `PreparedStatement` and `Connection` even when an exception is thrown; with a connection pool, `close()` typically returns the connection to the pool.

Since `id` is the primary key, at most `1` updated row is expected. Checking `affectedRows > 1` still clearly expresses the operation's invariant and helps during future SQL maintenance.

**Distinction to note:** The method above returns `APPLIED` after the statement executes successfully. If the connection is in `autoCommit = false` mode, the transaction still needs to be committed by the transaction management layer. When using a `DataSource` configured with external transaction management, the repository must follow that connection/transaction contract; this example illustrates a standalone statement only.

### Do Not Use a Bare `id` Condition When Business Rules Require Extra Checks

Compare:

```sql
-- Insufficient: could approve cancelled, already approved, or wrong-tenant orders.
UPDATE orders
SET status = 'APPROVED'
WHERE id = ?;

-- Includes business conditions, tenant scope, and version check.
UPDATE orders
SET status = 'APPROVED',
    version = version + 1
WHERE id = ?
  AND tenant_id = ?
  AND status = 'PENDING'
  AND version = ?;
```

A result of `1` from the first statement only indicates that the row with that ID was affected; it **does not prove** that the state transition was valid. The strength of the check comes from **the right SQL conditions** combined with **the affected row count**.

## 5. Interpreting `0` Carefully

When `approveIfPending(101, 7, 3)` runs against the sample data with no concurrent changes, the expected result is `APPLIED`. Afterward, calling it again with the same version `3` finds no row matching `status = 'PENDING'` and `version = 3`.

A `0` result can occur when:

- The order ID does not exist.
- The ID exists, but does not belong to the authorized tenant.
- The order was already approved, cancelled, or moved to another status.
- `version` no longer matches because another process updated the order.
- Other data or policy changes caused the `WHERE` condition not to match.

Therefore, **do not return a "not found" message for every `0` case** if the application needs to distinguish causes. Choose a response suited to your goal: a neutral `NOT_APPLIED` status, a state conflict error, or a follow-up check with proper access control.

For example, the application can return a business error "Cannot approve order in its current state" to the caller. If you want to classify "does not exist" versus "version changed," you can subsequently query the row's state within the **same transaction** using the tenant condition and an appropriate isolation level. However, data can change concurrently; a query after `UPDATE` returns `0` does not always establish the exact state at the moment the `UPDATE` ran.

**Do not disclose the existence of records belonging to another tenant** when performing checks or crafting error messages. The `tenant_id` condition and authorization policy must be applied consistently.

## 6. Controlling Contention with Optimistic Locking

Consider two users both reading order `101` at `version = 3`:

```mermaid
sequenceDiagram
    participant A as User A
    participant DB as Database
    participant B as User B
    A->>DB: Read order 101, version = 3
    B->>DB: Read order 101, version = 3
    A->>DB: UPDATE ... WHERE version = 3
    DB-->>A: affectedRows = 1, version becomes 4
    B->>DB: UPDATE ... WHERE version = 3
    DB-->>B: affectedRows = 0
```

With optimistic locking, the application:

1. Reads the current version when loading the object.
2. Passes the read version into the `WHERE` clause of the `UPDATE` statement.
3. Increments the version with `version = version + 1` on update.
4. Considers the update successful only when the affected row count is `1`.

If user B submits stale data, `0` indicates the operation **was not applied**. The application can ask the user to reload the latest state and re-make the business decision. You should not automatically retry indefinitely with the new version; the data user B intends to write may no longer be valid.

Optimistic locking can also be applied when updating multiple columns:

```sql
UPDATE orders
SET quantity = ?,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = ?
  AND tenant_id = ?
  AND status = 'PENDING'
  AND version = ?;
```

The `status` condition protects the rule "only modify pending orders"; the `version` condition protects against overwriting a concurrent update. Both are needed if the application has both requirements.

## 7. Using Updated Row Counts to Protect Inventory Quantities

An error-prone approach is:

```text
SELECT available_qty FROM inventory WHERE product_id = 5001;
if (available_qty >= requestedQty) {
    UPDATE inventory SET available_qty = available_qty - requestedQty
    WHERE product_id = 5001;
}
```

If two transactions both read sufficient stock before either updates, the outcome may not accurately reflect inventory allocated to both. Better yet, place the stock condition into the `UPDATE` statement itself:

```sql
UPDATE inventory
SET available_qty = available_qty - ?
WHERE product_id = ?
  AND available_qty >= ?;
```

Use the positive requested quantity for both the subtraction parameter and the comparison parameter:

```java
public boolean reserveInventory(long productId, int requestedQty)
        throws SQLException {
    if (requestedQty <= 0) {
        throw new IllegalArgumentException("requestedQty must be positive");
    }

    String sql = """
            UPDATE inventory
            SET available_qty = available_qty - ?
            WHERE product_id = ?
              AND available_qty >= ?
            """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setInt(1, requestedQty);
        statement.setLong(2, productId);
        statement.setInt(3, requestedQty);

        int count = statement.executeUpdate();
        if (count > 1) {
            throw new SQLException("Updated more than one inventory row");
        }
        return count == 1;
    }
}
```

This method illustrates a member method of a repository holding a `dataSource` field like the `OrderRepository` example. With `product_id` as the primary key, at most one row can satisfy the condition at a time.

When `count == 1`, the database applied the subtraction to one qualifying row. When `count == 0`, the product may not exist or available stock is insufficient. Packing the condition and subtraction into a single `UPDATE` lets the database control concurrent updates via the DBMS's locking and transaction mechanisms.

You cannot infer "out of stock" from `0` alone. Returning a specific reason requires reading additional data with an appropriate consistency policy.

## 8. Coordinating Multiple Update Counts in the Same Transaction

A business operation sometimes requires **two effects to succeed together**: transitioning an order from `PENDING` to `APPROVED` and reserving stock in inventory. If the order is approved while inventory is insufficient, the two tables become inconsistent. Each statement can return `1` individually, so **all** of them must be checked, committing only when every condition is met.

The following example illustrates a standalone transactional service using one shared `Connection` for both statements:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class OrderApprovalService {
    private final DataSource dataSource;

    public OrderApprovalService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public boolean approveAndReserve(
            long orderId,
            long tenantId,
            long productId,
            int requestedQty,
            long expectedVersion) throws SQLException {

        if (requestedQty <= 0) {
            throw new IllegalArgumentException("requestedQty must be positive");
        }

        String updateOrder = """
                UPDATE orders
                SET status = 'APPROVED',
                    version = version + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                  AND tenant_id = ?
                  AND product_id = ?
                  AND quantity = ?
                  AND status = 'PENDING'
                  AND version = ?
                """;

        String updateInventory = """
                UPDATE inventory
                SET available_qty = available_qty - ?
                WHERE product_id = ?
                  AND available_qty >= ?
                """;

        // Example assumes a new Connection not participating in an outer transaction.
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int orderCount;
                try (PreparedStatement statement =
                             connection.prepareStatement(updateOrder)) {
                    statement.setLong(1, orderId);
                    statement.setLong(2, tenantId);
                    statement.setLong(3, productId);
                    statement.setInt(4, requestedQty);
                    statement.setLong(5, expectedVersion);
                    orderCount = statement.executeUpdate();
                }

                if (orderCount == 0) {
                    connection.rollback();
                    return false;
                }
                if (orderCount != 1) {
                    throw new SQLException("Unexpected order update count: "
                            + orderCount);
                }

                int inventoryCount;
                try (PreparedStatement statement =
                             connection.prepareStatement(updateInventory)) {
                    statement.setInt(1, requestedQty);
                    statement.setLong(2, productId);
                    statement.setInt(3, requestedQty);
                    inventoryCount = statement.executeUpdate();
                }

                if (inventoryCount == 0) {
                    connection.rollback();
                    return false;
                }
                if (inventoryCount != 1) {
                    throw new SQLException(
                            "Unexpected inventory update count: "
                            + inventoryCount);
                }

                connection.commit();
                return true;
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

The code intentionally separates checking the two outcomes:

- `orderCount == 0`: the order did not meet the conditions and there is no reason to proceed with reserving stock; roll back and return `false`.
- `orderCount == 1`, `inventoryCount == 0`: the order was updated **inside the transaction**, but rollback undoes that update because inventory did not meet the condition.
- Both equal `1`: call `commit()` to confirm both changes as a single unit.
- A statement throws `SQLException` or produces an abnormal row count: roll back in the exception branch. If rollback also fails, the code preserves the rollback exception as a suppressed exception.

Do not open two independent connections and expect one `rollback()` call to undo both. If the project uses a transaction manager or a container-managed `DataSource`, coordinate with that mechanism instead of manually changing `autoCommit`. When manually managing pooled connections, configuration or the pool must ensure connection state is reset before reuse.

**Durability note:** `executeUpdate() == 1` only confirms the update at the statement level. The transaction can still roll back or `commit()` can fail, so do not emit an "approved" notification to external systems based solely on the count before commit. Actions outside the database require separate coordination strategies (such as writing an outbox record in the same transaction when required).

## 9. Checking Results for `INSERT` and `DELETE`

### 9.1. Single-Row `INSERT`

```sql
INSERT INTO inventory (product_id, available_qty)
VALUES (?, ?);
```

When inserting a single row with a single `VALUES` clause, applications typically expect `executeUpdate() == 1`. If a primary key or `UNIQUE` constraint is violated, many database systems throw `SQLException` instead of returning `0`. Therefore, treat exceptions and update counts as **two distinct information channels**; do not interpret every insert error as "0 rows."

If the table has a database-generated primary key, the affected row count is not the generated key value. To read the generated key, JDBC provides a dedicated mechanism:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

// Example table notes(auto-generated id, text_value) already created in the DB.
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "INSERT INTO notes(text_value) VALUES (?)",
             Statement.RETURN_GENERATED_KEYS)) {
    statement.setString(1, "Created from JDBC");
    int inserted = statement.executeUpdate();
    if (inserted != 1) {
        throw new SQLException("Expected one inserted note, got " + inserted);
    }

    try (ResultSet keys = statement.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new SQLException("Database did not return a generated key");
        }
        long generatedId = keys.getLong(1);
        // Use generatedId after verifying the transaction succeeded.
    }
}
```

Support for returning generated keys and how auto-increment columns are defined depend on the database and driver. `inserted == 1` confirms the number of inserted rows; `getGeneratedKeys()` provides the key value the application needs to reference the new row.

### 9.2. Single-Row `DELETE` and Safe Repeatability

```sql
DELETE FROM orders
WHERE id = ?
  AND tenant_id = ?
  AND status = 'CANCELLED';
```

When the goal is "delete a cancelled order," `1` means one qualifying row was reported deleted. `0` may mean it does not exist, belongs to the wrong tenant, or its status does not allow deletion. If ID is the primary key, at most one row is expected.

Distinguish the **business meaning** of repeated deletes:

- If the API requires "delete an existing record," `0` indicates the operation was not applied.
- If the API wants to "ensure the record no longer exists," a repeated `DELETE` returning `0` can still be treated as an acceptable outcome once access permissions and deletion scope are verified.
- If the table has foreign keys, deletion may be rejected with a `SQLException`. Affected row counts do not replace referential constraint checks.

With **soft delete**, the condition is typically `WHERE deleted_at IS NULL`; on a successful delete, `deleted_at = CURRENT_TIMESTAMP` can be set and `version` incremented. A repeated delete may return `0` because the record is no longer active.

## 10. Guarding Against Multi-Row `UPDATE`s

When only **one** customer should be modified, a statement missing conditions can update many rows:

```sql
-- Dangerous if the requirement is to modify only one customer:
UPDATE customers SET email_verified = TRUE;

-- Constrain target and business conditions:
UPDATE customers
SET email_verified = TRUE
WHERE id = ?
  AND tenant_id = ?
  AND email_verified = FALSE;
```

If business rules expect exactly one row, check `affectedRows == 1`. Checking `affectedRows > 0` is insufficient, because `2` or `200` would also be treated as success even though unintended rows were modified.

**Important:** When running with `autoCommit = true`, by the time Java code detects `affectedRows > 1`, the SQL statement may already be committed. Throwing an exception afterward **does not automatically undo the data**. When overly broad updates are a risk and checking row counts is a safety requirement, run the operation inside a transaction and roll back if the count is wrong, while keeping `WHERE` clauses and key constraints tight from the start.

When business rules genuinely require updating a set of rows (e.g., closing all expired login sessions), a result `> 1` can be completely valid. In that case, clearly define minimum counts, upper bounds, selection criteria, and how `0` rows should be handled.

## 11. Counting Rows in JDBC Batches

When executing multiple statements in a batch, the result is no longer a single `int`:

```java
int[] counts = statement.executeBatch();
```

`executeBatch()` returns an array of update counts in the order statements were added via `addBatch()`. Per JDBC, in addition to non-negative integers, these constants may appear:

| Value | Meaning |
|---|---|
| `0` or positive integer | Number of rows the driver reports as affected for the corresponding statement. |
| `Statement.SUCCESS_NO_INFO` (`-2`) | The statement executed successfully, but the driver could not provide an affected row count. |
| `Statement.EXECUTE_FAILED` (`-3`) | The statement failed in the batch while the driver continued processing after an error. |

Consequently, checking a batch with `count == 1` for every element may mistakenly flag a statement that **succeeded without row count info** as a failure. If business rules strictly require knowing that *exactly* one row was affected, `SUCCESS_NO_INFO` is **not sufficient proof** to confirm that invariant. You may need to execute statements individually, select a driver/mechanism with reliable counts, or design an alternative verification method.

```java
import java.sql.Statement;

for (int i = 0; i < counts.length; i++) {
    int count = counts[i];
    if (count == Statement.SUCCESS_NO_INFO) {
        // Execution succeeded, exact single row not confirmed.
    } else if (count == Statement.EXECUTE_FAILED) {
        // Driver reported failure for the corresponding statement.
    } else if (count == 1) {
        // Exactly one row reported affected.
    } else {
        // count == 0 or count > 1: review business rules.
    }
}
```

When a statement in a batch fails, JDBC may throw `BatchUpdateException`; `getUpdateCounts()` provides the counts recorded by the driver, though the driver may either stop at the failing command or continue processing remaining ones. Do not infer that all commands succeeded just because part of the array contains positive counts. For batches requiring all-or-nothing execution, use a transaction and roll back if an error occurs or results do not satisfy conditions.

For very large batches, JDBC provides `executeLargeBatch()` returning `long[]` on supporting drivers; negative constant interpretation rules remain similar.

## 12. Reasoning Mistakes to Avoid

| Misconception | Why It Is Wrong | Right Approach |
|---|---|---|
| "SQL didn't throw an exception, so the business operation succeeded." | `UPDATE` can run validly while matching zero rows in `WHERE`. | Check the update count against the expected row count. |
| "`affectedRows > 0` is enough when updating by ID." | Multiple rows may have been modified due to a flawed `WHERE`. | Require `== 1` if business rules allow only one row. |
| "`0` means the ID does not exist." | Could also be status, tenant, version conditions, or driver change-counting conventions. | Return a neutral status or run a controlled follow-up check. |
| "`1` means all business steps have committed." | The transaction could still roll back, commit could fail, or other steps haven't run. | Confirm success only after the transaction finishes committing. |
| "`UPDATE` with the same value always returns `1`." | Matched rows and value-changed rows are not always reported the same way. | Design explicit state changes and verify DB/driver behavior. |
| "`executeUpdate()` tells you the newly generated key." | Update count and generated key are two separate results. | Use `getGeneratedKeys()` where supported by the driver. |
| "Every batch element is a non-negative row count." | JDBC defines `SUCCESS_NO_INFO` and `EXECUTE_FAILED`. | Branch handling based on standard constants. |
| "Throwing an exception upon seeing multiple updated rows automatically rolls back." | Under auto-commit, data may already be committed. | Use a transaction before executing operations that require count checks. |
| "`count = 1` proves triggers/cascades affected only one row." | A statement's count does not necessarily reflect all side effects. | Understand triggers, cascades, and driver contracts, and check related invariants. |

Some database systems also have triggers or cascades performing side-effect operations. The update count reflects the rows reported by the driver for the **executed statement**, not a full tally of all indirect changes. If business rules require exact impact accounting across multiple tables, design dedicated queries, transactions, and auditing.

## 13. Self-Verification Lab

Perform these steps on a test database with a configured JDBC driver and `DataSource`:

1. Insert order `101` with status `PENDING`, `version = 3`. Call `approveIfPending(101, 7, 3)` and verify `affectedRows == 1`. Read it back to see status `APPROVED` and `version = 4`.
2. Call approval on order `101` again with `expectedVersion = 3`. Because the condition no longer holds, verify the method returns `NOT_APPLIED` instead of silently treating it as success.
3. Call approval on a nonexistent order or one belonging to a different tenant; verify both return `NOT_APPLIED` while avoiding leaking information about another tenant's order.
4. Create inventory for product `5001` with `available_qty = 2`. Call `reserveInventory(5001, 2)`: update succeeds; call again with quantity `1`: no row qualifies.
5. Within a transaction, try approving an order requesting more stock than available using `approveAndReserve`. Verify the result is `false` and the order status remains `PENDING` due to rollback.
6. Have two processes read the same order version and sequentially attempt updates with `WHERE version = ?`. Verify only the update with the still-valid version is applied; observe that the outcome depends on actual transaction ordering.
7. Run a simple batch and print each count to see whether the driver returns concrete row counts or `SUCCESS_NO_INFO`. Do not assume a convention without testing your deployment driver.

### Self-Assessment Questions

- Why is an `UPDATE` returning `0` insufficient to conclude that the record does not exist?
- Which conditions must appear in `WHERE` when only `PENDING` to `APPROVED` transitions are allowed?
- Why do `version = version + 1` and `WHERE version = ?` help detect concurrent updates?
- If the order update returns `1` while reserving inventory returns `0`, what should you do with the transaction?
- Can you confirm "exactly one row" when a batch item returns `Statement.SUCCESS_NO_INFO`?

### Takeaway

In JDBC, **checking the affected row count is part of verifying business conditions**, especially with conditional `UPDATE` and `DELETE` statements. Put status, ownership, and version into `WHERE`; check `executeUpdate()` against expected row counts; handle `0`, `1`, and more than `1` distinctly; and only announce completion once the transaction has committed per the application's contract. Affected row counts are valuable when interpreted together with SQL, data state, and transaction mechanics—not as standalone proof for the entire business process.
