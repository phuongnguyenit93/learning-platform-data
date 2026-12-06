# Checking Conditions for a Result Set to Be Updatable

In JDBC, a `ResultSet` is not only for reading rows with `next()` and `getXxx()`. When permitted by the JDBC driver, query, and database, an application can also **update the current row directly through the ResultSet** using `updateString(...)`, `updateInt(...)`, and `updateRow()`, or even insert and delete rows via `insertRow()` and `deleteRow()`.

However, a result set returned from a `SELECT` is **not automatically updatable**. Even if the program requests `ResultSet.CONCUR_UPDATABLE`, the driver may not support that cursor type, the `SELECT` query may not map one-to-one to underlying rows, or the DB account may lack write privileges. To use this feature safely, the application must **check capabilities, request the proper mode, confirm the actual mode granted, and handle update errors**.

This lesson belongs to the **Advanced ResultSets** chapter of the **JDBC** module. It combines `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, metadata, parameterized SQL, transactions, `commit()/rollback()`, and concurrency control when using an *updatable ResultSet*.

## 1. What Is an "Updatable Result Set"?

In JDBC, ResultSet *concurrency* is represented by two constants:

- `ResultSet.CONCUR_READ_ONLY`: the result set only permits **reading**; row-update operations cannot be used through this cursor.
- `ResultSet.CONCUR_UPDATABLE`: the result set can potentially be updated through cursor methods supported by the driver.

The word "concurrency" in the constant name **is not a transaction isolation level**. It indicates whether the ResultSet can modify data through the cursor, not that rows are locked, all lost updates are prevented, or changes are automatically committed.

For example, with an updatable ResultSet:

```java
// rs already points to a valid row and is a CONCUR_UPDATABLE ResultSet.
rs.updateString("display_name", "New Name"); // Sets new value on the current row.
rs.updateRow();                              // Requests writing changes to the DBMS.
```

Compare those two calls with:

```java
// Explicit PreparedStatement update, no updatable ResultSet needed.
PreparedStatement ps = connection.prepareStatement(
        "UPDATE customer_profile SET display_name = ? WHERE id = ?");
ps.setString(1, "New Name");
ps.setLong(2, 42L);
int changed = ps.executeUpdate();
```

Both approaches can result in an `UPDATE` at the database; the first relies on the driver translating cursor updates into write operations, while the second gives the application direct control over the SQL statement and update conditions.

**Distinction:** `ResultSet.updateString(...)` only changes the pending value of one column in the current row. To send the change to the DBMS, you generally must call **`ResultSet.updateRow()`**. If the transaction has auto-commit turned off, `Connection.commit()` is still needed to confirm the change.

## 2. Four Groups of Conditions to Check

No single JDBC call guarantees that **every SELECT statement is updatable**. Check in layers:

| Condition layer | Question | Inspection tool |
|---|---|---|
| 1. **Driver/DBMS capability** | Does the driver support a ResultSet with the desired type and concurrency? | `DatabaseMetaData.supportsResultSetType(...)`, `supportsResultSetConcurrency(...)`. |
| 2. **Statement and ResultSet configuration** | Was `CONCUR_UPDATABLE` requested when creating `Statement/PreparedStatement`? What mode did the driver actually return? | `prepareStatement(sql, type, concurrency)` overload; `ResultSet.getConcurrency()`. |
| 3. **Query shape and row data** | Does each ResultSet row unambiguously identify the source row to update? Is the target column writable? | Simple `SELECT`, row-identifying key, `ResultSetMetaData.isWritable(...)`, and practical testing. |
| 4. **Privileges, transactions, and conflicts** | Does the DB account have `UPDATE` privilege? Is the transaction valid? Was the row modified by another transaction? | DBMS privileges, `SQLException`, `commit()/rollback()`, concurrency tests. |

```mermaid
flowchart TD
    A["Want to edit a row via ResultSet"] --> B{"Driver supports type + CONCUR_UPDATABLE?"}
    B -->|No| F["Use explicit PreparedStatement UPDATE"]
    B -->|Yes| C["Create statement requesting CONCUR_UPDATABLE"]
    C --> D{"ResultSet.getConcurrency() confirms UPDATABLE?"}
    D -->|No| F
    D -->|Yes| E{"SELECT maps source row, write privilege granted?"}
    E -->|No or error| F
    E -->|Yes| G["updateXxx() then updateRow()"]
    G --> H{"Succeeded without conflicts?"}
    H -->|Yes| I["commit if managing transaction"]
    H -->|No| J["rollback, handle error and conflict"]
```

Metadata checks reflect **driver-advertised capabilities**, and do not replace executing/testing with the exact SQL statement and real access privileges.

## 3. `TYPE_*` and `CONCUR_*`: Two Independent Properties

When creating a `PreparedStatement`, you can request:

```java
PreparedStatement ps = connection.prepareStatement(
        sql,
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_UPDATABLE
);
```

These two parameters configure two separate dimensions:

| Group | JDBC constant | Core meaning |
|---|---|---|
| Cursor movement type | `TYPE_FORWARD_ONLY` | Moves forward, usually via `next()`. |
| Cursor movement type | `TYPE_SCROLL_INSENSITIVE` | Can move forward/backward via supported operations; ResultSet does not necessarily reflect external changes made after opening. |
| Cursor movement type | `TYPE_SCROLL_SENSITIVE` | Potentially sensitive to some external changes, depending on driver/DBMS. |
| Editability | `CONCUR_READ_ONLY` | Read-only through the ResultSet. |
| Editability | `CONCUR_UPDATABLE` | Can edit data via `updateXxx/updateRow` when other conditions are met. |

**Scrollability does not imply updatability.** A ResultSet can be scrollable yet read-only; conversely, some systems support a forward-only ResultSet that can still update the current row. A driver might support `TYPE_SCROLL_INSENSITIVE` and `CONCUR_UPDATABLE` individually while not supporting **that specific combination**.

The typical defaults when calling `connection.prepareStatement(sql)` with no extra arguments are `TYPE_FORWARD_ONLY` and `CONCUR_READ_ONLY`. To edit through a cursor, explicitly request `CONCUR_UPDATABLE` instead of assuming the default statement allows it.

**Do not infer from constant names that ResultSet will detect or resolve all write conflicts.** Isolation level, locking, and conflict-detection policy depend on the DBMS, driver, transaction, and the query itself.

## 4. Checking the Driver with `DatabaseMetaData`

Before creating an updatable ResultSet, ask the driver whether it supports the needed feature pair. The example below uses a configured `DataSource`:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class UpdatableCapabilityProbe {
    private UpdatableCapabilityProbe() {
    }

    public static void printSupport(DataSource dataSource)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData db = connection.getMetaData();

            int[] cursorTypes = {
                ResultSet.TYPE_FORWARD_ONLY,
                ResultSet.TYPE_SCROLL_INSENSITIVE,
                ResultSet.TYPE_SCROLL_SENSITIVE
            };

            for (int type : cursorTypes) {
                boolean supportsType = db.supportsResultSetType(type);
                boolean supportsUpdate = supportsType
                        && db.supportsResultSetConcurrency(
                                type, ResultSet.CONCUR_UPDATABLE);

                System.out.printf(
                        "Type %d: supported=%s, updatable=%s%n",
                        type, supportsType, supportsUpdate);
            }
        }
    }
}
```

This is a **general capability probe**. For instance, the driver might report support for `TYPE_SCROLL_INSENSITIVE + CONCUR_UPDATABLE`, yet `SELECT SUM(total)` still cannot be updated because one result row does not map to a single physical row.

Some drivers may not support a method or may advertise capabilities without reflecting every SQL restriction. For portable systems, treat metadata as an **initial screening condition**, then check the returned mode and test an actual update in a test environment.

### `getResultSetConcurrency()` on Statement vs. `getConcurrency()` on ResultSet

After creating the statement, you can call:

```java
int requestedType = ResultSet.TYPE_SCROLL_INSENSITIVE;
int requestedConcurrency = ResultSet.CONCUR_UPDATABLE;

try (PreparedStatement ps = connection.prepareStatement(
        sql, requestedType, requestedConcurrency)) {

    System.out.println(ps.getResultSetType());
    System.out.println(ps.getResultSetConcurrency());

    // After binding parameters and executeQuery(), inspect the actual ResultSet.
}
```

`Statement.getResultSetConcurrency()` indicates the concurrency of ResultSets created by that statement, whereas `ResultSet.getConcurrency()` reflects the mode of the ResultSet itself. When deciding whether `updateRow()` may be called, **verify the received ResultSet** and still handle `SQLException` if the actual UPDATE is rejected.

Some drivers may **downgrade** an unsupported request to a less capable mode and emit an `SQLWarning`, or reject it with `SQLException`. Do not assume that the absence of an exception in `prepareStatement(...)` suffices to conclude the result set is updatable.

## 5. SQL Conditions That Usually Help Make a ResultSet Updatable

There is no single mandatory SQL rule set across every DBMS/driver. However, the query type most commonly supported is a **simple SELECT from a single base table**, selecting writable columns and enough information to identify the source row.

Suppose the test table is:

```sql
CREATE TABLE customer_profile (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    loyalty_points INTEGER NOT NULL,
    version INTEGER NOT NULL DEFAULT 0
);

INSERT INTO customer_profile
    (id, display_name, loyalty_points, version)
VALUES
    (42, 'Customer 42', 10, 0);
```

Depending on the DBMS, DDL syntax, Unicode formats, and constraints may need adjustments. This table should use a transaction-capable engine.

A query likely to be supported for updates by the driver:

```sql
SELECT id, display_name, loyalty_points, version
FROM customer_profile
WHERE id = ?;
```

Reasons:

- Reads from only **one real table**, without synthesizing rows via aggregation or joining multiple sources.
- Includes the **primary key `id`** so the row to edit can be identified.
- Every selected column is a direct table column, not an expression like `loyalty_points + 1`.
- Does not use `DISTINCT`, `GROUP BY`, grouping operations, `UNION`, or aggregate row generation.

Many drivers require all primary-key columns to be selected; without an identifying key, the driver may not be able to construct the corresponding `WHERE` clause when `updateRow()` is called.

### Queries Likely to Be Rejected

| SELECT shape | Why it is usually not updatable through a ResultSet? |
|---|---|
| `SELECT COUNT(*) ...` or `SUM(...)` | One aggregate row represents multiple source rows, with no single row to write back to. |
| `SELECT DISTINCT ...` | Deduplication can lose the identity of individual source rows. |
| `SELECT ... GROUP BY ...` / `HAVING ...` | Result rows represent groups, not physical rows. |
| `SELECT ... JOIN ...` | Result rows may include columns from multiple tables; the driver cannot always determine the target object to update. |
| `UNION` / `UNION ALL` | Results combine separate queries, making source-row identification for writes difficult. |
| `SELECT loyalty_points + 10 AS score ...` | `score` is a computed expression, not a directly updatable column. |
| `SELECT ... FROM view` | Updatability depends on the view, triggers, and DBMS. |
| Query missing primary key or row identifier | The driver may not know which physical row corresponds to the row being read. |

Factors such as `ORDER BY`, `LIMIT/OFFSET`, aliases, subqueries, computed/generated columns, and stored-routine cursors **can also** affect updatability depending on the driver. Do not make absolute claims that every query with `ORDER BY` is non-updatable or every view is read-only: some DBMSs support special cases.

**Safe rule:** when you need a portable updatable ResultSet, start from a simple `SELECT` with a primary key on a single table, and verify by testing. When a query needs `JOIN` or complex calculations, an explicit **PreparedStatement `UPDATE ... WHERE ...`** is usually easier to understand and control.

## 6. Inspecting Per-Column Writability with ResultSetMetaData

Even with `ResultSet.CONCUR_UPDATABLE`, do not assume **every column** is editable. JDBC provides metadata methods:

```java
ResultSetMetaData md = rs.getMetaData();

for (int column = 1; column <= md.getColumnCount(); column++) {
    System.out.printf(
            "%d: %s, readOnly=%s, writable=%s, definitelyWritable=%s%n",
            column,
            md.getColumnLabel(column),
            md.isReadOnly(column),
            md.isWritable(column),
            md.isDefinitelyWritable(column)
    );
}
```

| Method | General meaning |
|---|---|
| `isReadOnly(column)` | The driver evaluates the column as read-only. |
| `isWritable(column)` | The driver evaluates that the column **may** be writable. |
| `isDefinitelyWritable(column)` | The driver confirms the column is definitely writable based on the metadata it has. |

These values **do not replace** `ResultSet.getConcurrency()` and are not a license to bypass DB user privileges. For example:

- An expression or auto-generated column may be read-only even when the ResultSet is updatable.
- Drivers may return conservative or incomplete metadata; `isDefinitelyWritable(...) == false` does not automatically prove every update must fail.
- `id` is a primary key in the schema, yet `isWritable(...)` is not business advice to mutate primary keys; changing keys may be blocked by foreign keys or application rules.
- Lacking `UPDATE` privileges, trigger rejections, `NOT NULL/CHECK` constraints, and transaction conflicts can still cause `updateRow()` to fail.

Use metadata for **warnings and UI design**, while final rules must rely on actual privileges and testing update operations on your application's DB/driver.

## 7. Complete Example: Checking Before Updating a ResultSet

Suppose `DataSource` is configured to point to a test DB containing the `customer_profile` table. The Java example below requests `TYPE_SCROLL_INSENSITIVE + CONCUR_UPDATABLE`, checks driver capabilities, checks the actual ResultSet, and edits a row. If the driver does not comply, the method **intentionally fails** rather than silently continuing in read-only mode.

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import javax.sql.DataSource;

public final class UpdatableCustomerRepository {
    private UpdatableCustomerRepository() {
    }

    public static boolean rename(
            DataSource dataSource,
            long customerId,
            String newName
    ) throws SQLException {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid new name");
        }

        String selectSql = "SELECT id, display_name, loyalty_points, version "
                + "FROM customer_profile WHERE id = ?";

        int cursorType = ResultSet.TYPE_SCROLL_INSENSITIVE;
        int concurrency = ResultSet.CONCUR_UPDATABLE;

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData db = connection.getMetaData();
            if (!db.supportsResultSetConcurrency(cursorType, concurrency)) {
                throw new SQLFeatureNotSupportedException(
                        "Driver does not support updatable ResultSet with chosen cursor");
            }

            connection.setAutoCommit(false);

            try {
                try (PreparedStatement ps = connection.prepareStatement(
                        selectSql, cursorType, concurrency)) {

                    ps.setLong(1, customerId);

                    try (ResultSet rs = ps.executeQuery()) {
                        // Important: verify the received ResultSet mode.
                        if (rs.getConcurrency() != ResultSet.CONCUR_UPDATABLE) {
                            throw new SQLFeatureNotSupportedException(
                                    "This query did not return an updatable ResultSet");
                        }

                        if (!rs.next()) {
                            // No row: no data to modify.
                            connection.rollback();
                            return false;
                        }

                        // Modify column in the current row of the ResultSet.
                        rs.updateString("display_name", newName);

                        // Write change from cursor to DBMS.
                        rs.updateRow();
                    }
                }

                // With autoCommit=false, still need to commit the transaction.
                connection.commit();
                return true;

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

`String.isBlank()` requires Java 11 or later; if using Java 8, replace that check with `newName.trim().isEmpty()` after checking `null`.

### Reading the Example's Output Properly

If row `id = 42` exists and the driver supports an updatable ResultSet for the query above, `rename(dataSource, 42L, "Mai")` will:

1. Obtain a `Connection` from `DataSource`.
2. Check whether the driver supports the required cursor/concurrency pair.
3. Disable auto-commit to explicitly end the transaction.
4. Create a `PreparedStatement` with parameterized SQL and request `CONCUR_UPDATABLE`.
5. Use `getConcurrency()` to avoid calling updater methods on a read-only ResultSet.
6. Move to the row to update with `next()`.
7. Call `updateString(...)` followed by **`updateRow()`**.
8. Close the `ResultSet` and statement, then `connection.commit()`.
9. On error, attempt `rollback()` and attach any rollback exception as suppressed.

If **no row exists**, the method returns `false` and never calls `updateRow()`. If the driver does not support it, the method throws `SQLFeatureNotSupportedException`; the application may choose another write path, rather than pretending the update succeeded.

**Example note:** the `version` column is only meaningful when the entire system follows a rule for using it. The `updateRow()` pattern above **does not automatically increment `version`**, so it provides no version-based optimistic locking. If the system uses `version` to prevent overwrites, either enforce version increments in the DB (e.g., a trigger) or prefer the `UPDATE ... WHERE version = ?` statement shown later; do not unconsciously mix two policies.

### Some Drivers Downgrade the ResultSet

Even when `supportsResultSetConcurrency(...)` returns `true`, a driver can still deliver a specific query as `CONCUR_READ_ONLY` if the projection fails requirements or if implementation support is limited. Therefore, check:

```java
if (rs.getConcurrency() != ResultSet.CONCUR_UPDATABLE) {
    throw new SQLException("ResultSet was returned in read-only mode");
}
```

Checking `ps.getResultSetConcurrency()` **before executeQuery()** alone may not fully reflect whether the query matches database rules; also check the actual `ResultSet` object.

## 8. `updateXxx()` vs. `updateRow()` and `commit()`

Three steps have distinct meanings:

| Call | Role |
|---|---|
| `rs.updateString("display_name", value)` | Changes the pending column value in the **current** row of the ResultSet. |
| `rs.updateRow()` | Requests synchronizing the pending changes of the current row with the DBMS; may throw an error. |
| `connection.commit()` | Commits all uncommitted changes belonging to the connection's current transaction. |

Do not assume `rs.updateString(...)` has saved data to the DB before `updateRow()`. If the application moves off the row or closes the ResultSet without updating, pending values are not treated as committed operations.

### Discarding Unwritten Changes: `cancelRowUpdates()`

If updater methods were called on the current row but you decide not to update:

```java
// rs is on a valid, updatable row.
rs.updateString("display_name", "Draft Name");

// Discard change before calling updateRow().
rs.cancelRowUpdates();
```

`cancelRowUpdates()` discards pending changes on the current row; it **does not** undo data already sent by `updateRow()` or committed. To undo uncommitted DB operations, use `connection.rollback()` inside the appropriate transaction.

### Re-Reading a Row After Updating: `refreshRow()`

With a supporting cursor/driver, `rs.refreshRow()` requests refreshing the current row's values from the database. It is neither a commit command nor a guarantee to bypass isolation; depending on the driver and transaction state, re-read values may still be affected by snapshot/cursor rules.

```java
// After rs.updateRow() succeeds, if supported by driver:
rs.refreshRow();
String current = rs.getString("display_name");
```

`refreshRow()` is not a system-wide synchronization solution and may be unsupported. To verify committed data, open a new read transaction at an appropriate isolation level and re-query.

## 9. Update Privileges and Constraints Remain in Force

An updatable ResultSet does not bypass DBMS protections. Several situations:

- The DB user has `SELECT` privilege but lacks `UPDATE` privilege on the target table or column.
- `display_name` is `NOT NULL`, and the application tries `updateNull("display_name")`.
- A trigger rejects a new value or modifies certain columns itself.
- The row was deleted by another transaction before the update is applied.
- The table is locked, or there is a deadlock, lock timeout, or serialization failure.

In all cases, `rs.getConcurrency() == CONCUR_UPDATABLE` **does not promise that every `updateRow()` will succeed**. The driver/DBMS may throw `SQLException` at `updateRow()` or `commit()`. The application must manage transactions and record `SQLState` and DBMS error codes (`getErrorCode()`) for diagnostics.

### Primary Keys and Writable Columns

In a `SELECT`, including the primary key helps the driver identify rows, yet that does not mean mutating the primary key is allowed. For most business cases, keep `id` immutable and update only permitted columns.

For instance, a table with auto-generated or computed columns may return values in `SELECT` while the driver prohibits updating those columns. Inspect `ResultSetMetaData` and design DAOs to modify only columns permitted by business rules.

If data can be written concurrently by multiple applications, define conflict conditions and isolation levels; do not let lost-update protection rest solely on a ResultSet being labeled `CONCUR_UPDATABLE`.

## 10. Inserting or Deleting Rows via ResultSet: Additional Conditions

Some updatable ResultSets also allow inserting/deleting rows without writing separate `INSERT/DELETE` statements. These operations likewise depend on driver capabilities, query shape, DBMS constraints, and privileges.

### Inserting a Row with `moveToInsertRow()` and `insertRow()`

```java
// Assumes rs is an open CONCUR_UPDATABLE ResultSet
// from SELECT id, display_name, loyalty_points, version
// FROM customer_profile (on a driver supporting insertRow).

rs.moveToInsertRow();

rs.updateLong("id", 1001L);
rs.updateString("display_name", "New Customer");
rs.updateInt("loyalty_points", 0);
rs.updateInt("version", 0);

rs.insertRow();
rs.moveToCurrentRow();
```

`moveToInsertRow()` moves the cursor to a buffer row dedicated to insertion, `insertRow()` requests adding the record, and `moveToCurrentRow()` returns to the previous cursor position. For tables with required columns lacking defaults, the application must supply valid values; duplicate primary keys will be rejected by the DBMS.

Not every driver supporting updatable ResultSets supports every kind of insert, especially with complex SQL or special cursors. Verify by testing and handle `SQLException`.

### Deleting the Current Row with `deleteRow()`

```java
// rs points to a valid row of an updatable ResultSet.
rs.deleteRow(); // Requests deleting the current row.
```

After deletion, cursor position and behavior when re-reading deleted rows can depend on ResultSet type and driver. Do not continue treating the row as definitely valid; move the cursor via supported APIs and consult the driver contract.

APIs such as `rowUpdated()`, `rowInserted()`, and `rowDeleted()` can provide status signals if supported by the driver; do not treat them as an auditing mechanism replacing verification queries, transactions, and DB checks.

**Privilege note:** `UPDATE` capability does not guarantee the application holds `INSERT` or `DELETE` privileges. These privileges are typically granted separately by the DBMS.

## 11. `SELECT ... FOR UPDATE` Does Not Mean an Updatable ResultSet

These two uses of the word "update" can cause confusion:

1. **`SELECT ... FOR UPDATE`** is SQL syntax in some DBMSs requesting row locks or update coordination inside a transaction. Exact behavior depends on the DBMS.
2. **`ResultSet.CONCUR_UPDATABLE`** is a JDBC API request for the ability to modify row values through `ResultSet.updateXxx(...)` and `updateRow()`.

Example:

```sql
SELECT id, display_name
FROM customer_profile
WHERE id = ?
FOR UPDATE;
```

This query can lock the row so the application can execute an **explicit `UPDATE` statement afterward**, yet it **does not automatically turn the default `CONCUR_READ_ONLY` ResultSet into `CONCUR_UPDATABLE`**.

Conversely, an updatable ResultSet does not promise that all rows are locked with exact `FOR UPDATE` semantics. Locking, visibility of concurrent updates, and conflict handling belong to the DBMS, isolation level, and driver implementation.

When multi-step read–check–write is needed, choose an appropriate transaction/locking strategy; when updating based on a single business condition, a direct `UPDATE ... WHERE ...` statement is often simpler than both cursor-based options.

## 12. Concurrent Updates and Optimistic Locking

Suppose two employees open a profile with `version = 5`:

- Person A changes the name from the old value to `"Mai"`.
- Person B also read version 5 and changes it to `"Lan"`.

If both writes lack conflict checks, the later write may overwrite the earlier one. `CONCUR_UPDATABLE` does not define a uniform optimistic-lock policy across all drivers.

When explicit control is desired, use parameterized SQL with a version column:

```sql
UPDATE customer_profile
SET display_name = ?, version = version + 1
WHERE id = ? AND version = ?;
```

Sample JDBC snippet:

```java
public static boolean renameIfUnchanged(
        DataSource dataSource,
        long customerId,
        long expectedVersion,
        String newName
) throws SQLException {

    String sql = "UPDATE customer_profile "
            + "SET display_name = ?, version = version + 1 "
            + "WHERE id = ? AND version = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {

        ps.setString(1, newName);
        ps.setLong(2, customerId);
        ps.setLong(3, expectedVersion);

        int affected = ps.executeUpdate();

        // 0: row does not exist or version has changed.
        return affected == 1;
    }
}
```

This example uses **the connection's current auto-commit configuration** and a single `UPDATE` statement. In application layers where auto-commit is off or multi-step business flows are used, the transaction must be completed properly before considering the result confirmed.

Advantages of this approach:

- The `WHERE version = ?` condition explicitly expresses the anti-overwrite rule.
- `executeUpdate()` immediately tells you whether a row matched the version condition.
- Behavior does not depend on whether the JDBC driver supports updatable ResultSets.
- SQL can be tailored for authorization checks, extra conditions, or update controls.

If multiple write paths coexist (cursor APIs, DAO `UPDATE`s, background jobs), **all of them** must obey the version rule or have supporting triggers/constraints. A single write path failing to increment `version` can undermine optimistic locking.

## 13. Limitations Related to Transactions and Cursor Lifecycle

### Transactions Belong to `Connection`, Not to ResultSet

A `ResultSet` created by `PreparedStatement` uses that statement's `Connection`. `rs.updateRow()` participates in the connection's current transaction according to how the DBMS/driver executes it.

If `autoCommit = false`:

- Multiple rows can be updated via `updateRow()` within the same transaction.
- Only `connection.commit()` requests committing all pending uncommitted operations.
- If an operation fails, `connection.rollback()` can request discarding uncommitted changes on transaction-capable DBMSs/engines.

If auto-commit is enabled, changes may be committed as each operation completes per JDBC/driver rules, losing the ability to roll back a group of operations as one unit. Do not assume merely keeping a ResultSet open creates an atomic multi-step transaction.

### Cursors May Become Invalid After Commit or Rollback

JDBC defines *result set holdability*, such as `CLOSE_CURSORS_AT_COMMIT` and `HOLD_CURSORS_OVER_COMMIT`. This mode and its support depend on the driver/DBMS. Some cursors close when a transaction ends; others remain open per configuration.

Therefore:

- Do not design a multi-row update loop that **commits after every row** while assuming the cursor can definitely continue moving.
- Prefer closing the ResultSet once processing finishes, then committing/rolling back; or verify holdability if you truly need a cursor to survive commits.
- When processing large row counts, evaluate lock hold times, memory, and performance; do not keep a ResultSet and transaction open during lengthy non-DB operations.

### Commit Outcomes Can Be Indeterminate

If `commit()` throws `SQLException` due to a lost connection, the application sometimes cannot tell whether the DBMS committed before the response was lost. Do not retry an operation with side effects under the assumption that "an exception means nothing was written." For critical business workflows, use unique request IDs, idempotency, and outcome reconciliation before retrying.

## 14. Common Mistakes and Fixes

| Misconception | Consequence | Right approach |
|---|---|---|
| `PreparedStatement` creates an updatable ResultSet by default | Throws `SQLException` when calling `updateRow()`. | Request `CONCUR_UPDATABLE` when creating the statement. |
| Driver supporting `TYPE_SCROLL_INSENSITIVE` is enough | Cursor type may be supported while the concurrency pairing is not. | Check `supportsResultSetConcurrency(type, CONCUR_UPDATABLE)`. |
| Relying on metadata alone without checking the actual ResultSet | Driver may downgrade a specific query to read-only. | Check `rs.getConcurrency()` and handle errors on update. |
| Every `SELECT` is updatable | Aggregates, JOINs, or projections lack a unique source row. | Use a single-table query with identifying key; or use explicit `UPDATE`. |
| `updateString(...)` already saved the data | Changes are only pending on the cursor's current row. | Call `updateRow()`; then commit if managing transactions. |
| `cancelRowUpdates()` is a rollback | Does not undo changes already sent by `updateRow()`. | Use rollback on `Connection` when uncommitted. |
| `CONCUR_UPDATABLE` protects against all lost updates | Concurrency policy depends on driver/DBMS. | Use appropriate isolation and optimistic/pessimistic locking per requirements. |
| Using `SELECT ... FOR UPDATE` automatically yields an updatable ResultSet | SQL row locking differs from cursor write APIs. | Check both mechanisms independently. |
| Expression/aggregate columns can be edited like real columns | Cannot identify source row or writable column. | Inspect column metadata; use SQL UPDATE on the concrete source. |
| Having `SELECT` implies also having `UPDATE` | DBMS privileges separate reads and writes. | Verify privileges, constraints, and execution errors. |
| `updateRow()` succeeding means the transaction is committed | With auto-commit off, changes remain uncommitted. | Call `connection.commit()` after all steps succeed. |
| Committing inside the loop while still using the cursor | Cursor may close or lose state. | Understand holdability; prefer clear transaction boundaries. |
| Mixing cursor updates with DAOs using a `version` column | May bypass conflict-detection logic. | Standardize update policies or use SQL with `WHERE version`. |

## 15. Hands-On Verification on a Real Database

Use the `customer_profile` table in a **test environment**. Updatable ResultSet capabilities can differ across PostgreSQL, MySQL, SQL Server, Oracle, and their drivers; recording observed behavior is more valuable than guessing.

### Experiment A — Verifying Support and Actual Mode

1. Run `UpdatableCapabilityProbe.printSupport(...)` and record results for all three cursor types.
2. If the driver reports support for a `type + CONCUR_UPDATABLE` pair, create a `PreparedStatement` with that pair.
3. Run `SELECT id, display_name, loyalty_points, version FROM customer_profile WHERE id = ?`.
4. Print `ps.getResultSetConcurrency()` and `rs.getConcurrency()`; do not assume they always match what was requested.
5. If the ResultSet is truly updatable, edit `display_name` with `updateString(...)` and `updateRow()`, commit, and then open a new read transaction to verify.

### Experiment B — Changing Projections

Try three queries in turn:

```sql
-- 1. Single table, with primary key:
SELECT id, display_name, loyalty_points, version FROM customer_profile;

-- 2. Missing identifying key:
SELECT display_name, loyalty_points FROM customer_profile;

-- 3. With an expression:
SELECT id, loyalty_points + 10 AS projected_points
FROM customer_profile;
```

For each query, record `getConcurrency()`, `getColumnCount()`, `isWritable(...)` results, and the response when attempting to edit an appropriate column on test data. Do not force every driver to produce the same output: the goal is discovering the **actual conditions of the driver in use**.

### Experiment C — SELECT with JOIN and Aggregates

If a related orders table exists, test a two-table `JOIN`. Then run `SELECT COUNT(*) AS total FROM customer_profile`. Record whether the ResultSet is downgraded to read-only or rejected on creation. With aggregate queries, there is no single physical row to update directly, so use SQL DML on the source table when business logic requires writing.

### Experiment D — UPDATE Privileges

Configure a test DB account with only `SELECT` privilege on the table. Verify that reading the `ResultSet` can succeed while `updateRow()` is rejected; if the driver checks privileges early, the error may appear as early as opening the cursor. Record the `SQLState` and returned error code.

### Experiment E — Discarding Changes Before Writing

Open an updatable cursor, call `updateString("display_name", "Temp Name")`, then `cancelRowUpdates()`. Close the ResultSet and verify no `UPDATE` was committed for that temporary value. Compare with calling `updateRow()` then `rollback()` on a connection with auto-commit disabled.

### Experiment F — Two Competing Transactions

Open two connections on the test DB, both reading the same profile. Have one connection update and commit, then attempt to update via the other connection's ResultSet. Observe whether the driver/DBMS reports a conflict, waits on a lock, or overwrites. Repeat with `UPDATE ... WHERE version = ?` and compare `executeUpdate()` results to see how the application **detects** concurrent write contention.

Only generate deliberate data mutations and conflicts in a test environment; avoid running long lock experiments on shared databases.

## 16. Self-Check Questions

**1. Why is `CONCUR_UPDATABLE` not enough to conclude every SELECT can be edited?**

Because the driver may not support the cursor-type/concurrency pair, the `SELECT` may not map clearly to source rows, or the DBMS may reject it due to privileges, constraints, or transaction conflicts.

**2. Does `supportsResultSetConcurrency(...)` returning `true` guarantee `updateRow()` will always succeed?**

No. That reports general driver capability. You must confirm the actual ResultSet and still handle `SQLException` at write time.

**3. How do `TYPE_SCROLL_INSENSITIVE` and `CONCUR_UPDATABLE` differ?**

`TYPE_SCROLL_INSENSITIVE` describes cursor movement and sensitivity to changes; `CONCUR_UPDATABLE` describes the ability to modify rows via the ResultSet. They are independent attributes.

**4. Why do many drivers require the primary key to appear in the projection?**

The driver needs to know which source record corresponds to a ResultSet row to construct accurate update operations. Exact key usage and identification mechanisms depend on the DBMS/driver.

**5. Is calling `rs.updateString("display_name", "Mai")` enough to persist data?**

No. You generally must call `rs.updateRow()`, and if the connection is in a transaction with auto-commit disabled, `connection.commit()` is also required.

**6. Can `cancelRowUpdates()` replace `rollback()`?**

No. It only discards pending values on the ResultSet row; rollback ends an uncommitted transaction on the `Connection`.

**7. Does `SELECT ... FOR UPDATE` make the default ResultSet updatable?**

No. SQL locking and JDBC cursor updatability are two different mechanisms.

**8. When should `PreparedStatement UPDATE` be preferred over an updatable ResultSet?**

When complex SQL is needed, when explicit version/business conditions must be checked, when consistent behavior across drivers is required, or when the driver does not support updatable cursors.

## 17. Pre-Deployment Checklist

- Have **ResultSet type** and **concurrency** been properly determined, without confusing scrollability with updatability?
- Were `DatabaseMetaData.supportsResultSetConcurrency(type, CONCUR_UPDATABLE)` and **`rs.getConcurrency()` after execution** checked?
- Is the `SELECT` query simple, mapping each row to a single source row, selecting identifying keys per driver requirements, and avoiding unsupported aggregates/JOINs?
- Are the columns to be edited writable; have metadata, DB privileges, and data constraints been checked?
- Does the code call `updateRow()` after `updateXxx()`, without mistaking `cancelRowUpdates()` or `refreshRow()` for commit/rollback?
- Are transactions managed using the **same `Connection`** with explicit `commit()/rollback()` when auto-commit is off?
- Have read-only privileges, missing-key projections, aggregate queries, transaction errors, and write contention been tested on the **exact deployed DBMS/driver version**?
- If the business logic requires preventing lost updates, is there an explicit version check or isolation/locking strategy rather than relying solely on `CONCUR_UPDATABLE`?
- When the driver does not support it or the SQL is not updatable, is there a fallback to `PreparedStatement UPDATE ... WHERE ...` with parameterized SQL?

**Key takeaway:** `ResultSet.CONCUR_UPDATABLE` is **cursor-based updatability**, not a guarantee that every query can be edited or that every transaction is concurrency-safe. Check **driver → statement mode → actual ResultSet → SELECT structure → privileges and transactions**. When conditions are met, use `updateXxx()` followed by `updateRow()` and close the transaction properly. When conditions are not met or clear concurrency control is needed, choose a parameterized `UPDATE` statement via `PreparedStatement`.
