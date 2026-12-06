# Updating Rows Through an Updatable ResultSet

## 1. From Read-Only ResultSet to Updatable ResultSet

When working with **JDBC**, developers commonly use `DataSource` to obtain a `Connection`, use `PreparedStatement` to execute SQL, and iterate over a `ResultSet` with `next()` to map each row to a Java object. In most application code, `ResultSet` serves only to **read data**: to modify a row, we write a separate `UPDATE` or `DELETE` statement and check the affected row count.

JDBC also provides an **updatable ResultSet**. With this mode, an application can move the cursor to a row, call `updateString()`, `updateInt()`, `updateBigDecimal()`, etc. on columns of the current row, and then call `updateRow()` to send the changes to the database. Related operations such as `insertRow()` and `deleteRow()` also belong to the `ResultSet` interface.

For example, instead of:

```sql
UPDATE support_tickets
SET title = ?
WHERE id = ?;
```

an application can read a row of `support_tickets` via a `ResultSet` with `CONCUR_UPDATABLE`, update the `title` column on the cursor, and call `rs.updateRow()`.

This feature is useful in some database administration tools, single-row edit screens, or JDBC programs that need direct cursor-based manipulation. However, **not every driver, SELECT statement, or ResultSet type supports updating**. For business CRUD requiring precise `WHERE` conditions, concurrency control, or high portability, a parameterized `UPDATE` statement is usually still the clearer choice.

**Lesson objectives:** create and verify `CONCUR_UPDATABLE`, update rows with `updateXxx()` and `updateRow()`, manage pending changes, handle transactions and errors, recognize driver/SQL limitations, and decide when to use `PreparedStatement.executeUpdate()` instead.

## 2. Two Independent Attributes: Cursor Type and Updatability

When creating a statement, JDBC lets you request **cursor type** (*result set type*) and **updatability** (*concurrency*) separately.

| JDBC Constant | Meaning | Notes |
|---|---|---|
| `ResultSet.TYPE_FORWARD_ONLY` | Cursor primarily iterates forward using `next()` | Some drivers still allow updates, while others require a scrollable cursor. |
| `ResultSet.TYPE_SCROLL_INSENSITIVE` | Allows requesting movement to preceding/following rows; typically does not automatically reflect changes from other transactions | Does not guarantee identical snapshot or refresh behavior across every DB. |
| `ResultSet.TYPE_SCROLL_SENSITIVE` | Capable of reflecting some changes from the data source as supported by the driver | Higher resource cost and does not imply updatability. |
| `ResultSet.CONCUR_READ_ONLY` | Read-only through the cursor | Common default mode when updates are not requested. |
| `ResultSet.CONCUR_UPDATABLE` | Allows requesting row edits/inserts/deletes through the cursor | Takes effect only if supported by both the driver and the specific query. |

Example requesting both scrollability and updatability:

```java
String sql = """
        SELECT id, tenant_id, title, status
        FROM support_tickets
        WHERE id = ? AND tenant_id = ?
        """;

try (PreparedStatement statement = connection.prepareStatement(
        sql,
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_UPDATABLE)) {
    statement.setLong(1, ticketId);
    statement.setLong(2, tenantId);

    try (ResultSet rs = statement.executeQuery()) {
        // Confirm actual concurrency before calling updateRow().
        if (rs.getConcurrency() != ResultSet.CONCUR_UPDATABLE) {
            throw new SQLException("ResultSet is not updatable");
        }
        // Iterate and update rows in the following sections.
    }
}
```

This example assumes `connection`, `ticketId`, and `tenantId` are declared and the JDBC types are imported. `PreparedStatement` remains the right choice for passing `WHERE` criteria safely via `?` placeholders.

**Important:** the `TYPE_SCROLL_INSENSITIVE` and `CONCUR_UPDATABLE` parameters are **requests sent to the driver**, not absolute guarantees. Some drivers may **downgrade** capabilities or throw `SQLException` when unsupported. Therefore, check metadata before use and check `rs.getConcurrency()` after execution.

```mermaid
flowchart TD
    A["Connection.prepareStatement(SQL, TYPE, CONCUR_UPDATABLE)"] --> B["executeQuery()"]
    B --> C{"Is ResultSet.getConcurrency() UPDATABLE?"}
    C -->|No| D["Fallback: SQL UPDATE via PreparedStatement"]
    C -->|Yes| E["rs.next() to the row to edit"]
    E --> F["rs.updateXxx(column, value)"]
    F --> G["rs.updateRow()"]
    G --> H["Transaction commit or rollback"]
```

## 3. Checking Driver Capabilities with DatabaseMetaData

Before relying on an updatable cursor, you can inspect the driver and database combination's capabilities:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public static boolean canUseUpdatableScrollResultSet(DataSource dataSource)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        DatabaseMetaData meta = connection.getMetaData();
        int type = ResultSet.TYPE_SCROLL_INSENSITIVE;

        return meta.supportsResultSetType(type)
                && meta.supportsResultSetConcurrency(
                        type, ResultSet.CONCUR_UPDATABLE);
    }
}
```

- `supportsResultSetType(type)` indicates whether the driver reports support for that cursor type.
- `supportsResultSetConcurrency(type, CONCUR_UPDATABLE)` asks whether the driver reports support for updating with **that specific cursor type**.
- `rs.getType()` and `rs.getConcurrency()` verify the actual state of a `ResultSet` once opened.

For example, `supportsResultSetConcurrency(TYPE_SCROLL_INSENSITIVE, CONCUR_UPDATABLE) == true` **does not prove** every `SELECT` statement is updatable. Conditions such as missing unique keys, table joins, aggregate queries, or SQL permissions can cause a specific query to be rejected or downgraded to read-only.

JDBC also provides related metadata:

```java
boolean ownUpdatesVisible =
        meta.ownUpdatesAreVisible(ResultSet.TYPE_SCROLL_INSENSITIVE);
boolean updatesDetected =
        meta.updatesAreDetected(ResultSet.TYPE_SCROLL_INSENSITIVE);
boolean othersUpdatesVisible =
        meta.othersUpdatesAreVisible(ResultSet.TYPE_SCROLL_INSENSITIVE);
```

These flags describe visibility or detection of updates on that cursor type, **not a locking contract or lost-update protection**. Values may vary across drivers; if the application needs strong consistency, enforce it at the SQL and transaction level rather than relying on the `SCROLL_SENSITIVE` name.

## 4. Which SQL Queries Typically Suit an Updatable ResultSet?

Sample table used in this lesson:

```sql
CREATE TABLE support_tickets (
    id        BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    title     VARCHAR(200) NOT NULL,
    status    VARCHAR(20) NOT NULL
);

INSERT INTO support_tickets(id, tenant_id, title, status)
VALUES
    (101, 7, 'Cannot log in', 'OPEN'),
    (102, 7, 'Need invoice change', 'OPEN'),
    (103, 8, 'Notifications not received', 'OPEN');
```

To maximize the chance of support, start with a query like:

```sql
SELECT id, tenant_id, title, status
FROM support_tickets
WHERE id = ? AND tenant_id = ?;
```

This query reads from a **single base table**, selects the **primary key `id`** and the columns to edit, and uses no `JOIN` or aggregates. This form is easy to map from a result row back to the source row.

SQL forms that are commonly restricted from updates by drivers/DBs:

| Query | Problem |
|---|---|
| `SELECT COUNT(*) FROM support_tickets` | The result row is an aggregate value, not a single underlying record. |
| `SELECT status, COUNT(*) ... GROUP BY status` | One result row represents multiple source rows. |
| `SELECT DISTINCT status FROM support_tickets` | A single value may come from multiple records. |
| `SELECT ... FROM support_tickets JOIN users ...` | May fail to identify a single target row and table. |
| `SELECT title FROM support_tickets` without ID | The driver may lack enough keys to identify the row to update. |
| Views or expressions such as `UPPER(title)` | Updatability of views/computed columns depends on DB and driver. |

Some DBMSs support additional forms of updatable views or complex queries, but do not assume it. Before designing business logic around cursors, test the exact SQL, access permissions, and deployed driver version.

**Be careful with column names:** with a `JOIN` or duplicate column names, `rs.updateString("title", ...)` can be ambiguous. For queries needing aliases, the driver must support mapping that alias back to the base column; if unsure, use a standard `UPDATE ... WHERE ...`.

## 5. Steps to Update a Row and Change Lifecycle

Once the cursor is positioned on a valid row, the basic workflow is:

```java
if (rs.next()) {
    String oldTitle = rs.getString("title");

    // Modify the current row buffer inside the ResultSet.
    rs.updateString("title", "Login bug confirmed");

    // Send the current row's update to the database.
    rs.updateRow();
}
```

Between `updateString()` and `updateRow()`, the change is generally only a **pending value in the ResultSet**, not a DML change sent yet. After `updateRow()` succeeds, the change is applied within the connection's transaction. If `autoCommit = false`, it is **not durable** until the transaction commits.

| Call | Primary effect | Replaces `commit()`? |
|---|---|---|
| `rs.updateString("title", value)` | Sets a new column value on the current row in the cursor | No |
| `rs.updateInt("quantity", value)` | Sets an integer value to be updated | No |
| `rs.updateNull("note")` | Sets the column value to SQL `NULL` | No |
| `rs.updateRow()` | Sends the updated columns of the current row to the DB | No |
| `rs.cancelRowUpdates()` | Discards changes **not yet sent via `updateRow()`** on the current row | No |
| `rs.refreshRow()` | Requests refreshing the current row from the DB if supported | No |
| `connection.rollback()` | Undoes uncommitted changes of the transaction | No |
| `connection.commit()` | Commits the transaction | Yes, at the DB transaction scope |

### Canceling Pending Changes

```java
// Cursor is on a valid row.
rs.updateString("title", "Draft title");
rs.cancelRowUpdates(); // Does not send the draft title to the database.

rs.updateString("title", "Final title");
rs.updateRow();        // Now sends the update.
```

`cancelRowUpdates()` **is not a transaction rollback**. If `updateRow()` has already run successfully, calling `cancelRowUpdates()` afterward is not guaranteed to undo the executed SQL; use `connection.rollback()` when the transaction has not committed and you want to discard changes.

### Refreshing a Row

```java
rs.refreshRow();
String currentTitle = rs.getString("title");
```

`refreshRow()` may have limits based on cursor type, transaction isolation, and driver. It may discard pending changes not yet committed with `updateRow()`; read the driver contract and invoke it intentionally. More importantly, **re-reading a row does not automatically add a version check on the next write**.

## 6. Complete JDBC Example: Updating a Ticket Title

The following example uses `DataSource`, `PreparedStatement`, and `ResultSet.CONCUR_UPDATABLE` to update **one row**. It explicitly manages the transaction, checks support, and detects cases where the driver does not supply an updatable cursor.

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class TicketRepository {
    private static final String SQL = """
            SELECT id, tenant_id, title, status
            FROM support_tickets
            WHERE id = ? AND tenant_id = ?
            """;

    private final DataSource dataSource;

    public TicketRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public boolean renameTicket(long id, long tenantId, String newTitle)
            throws SQLException {
        if (id <= 0 || tenantId <= 0 || newTitle == null
                || newTitle.isBlank() || newTitle.length() > 200) {
            throw new IllegalArgumentException("Invalid ticket input");
        }

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData md = connection.getMetaData();
            int type = ResultSet.TYPE_SCROLL_INSENSITIVE;
            int concurrency = ResultSet.CONCUR_UPDATABLE;
            if (!md.supportsResultSetConcurrency(type, concurrency)) {
                throw new SQLException("Updatable ResultSet not supported");
            }

            // Example owns the connection, not joining an external transaction.
            boolean originalAutoCommit = connection.getAutoCommit();
            if (!originalAutoCommit) {
                throw new SQLException(
                        "This example expects an auto-commit connection");
            }
            connection.setAutoCommit(false);
            boolean ended = false;

            try {
                boolean found;
                try (PreparedStatement ps = connection.prepareStatement(
                        SQL, type, concurrency)) {
                    ps.setLong(1, id);
                    ps.setLong(2, tenantId);

                    try (ResultSet rs = ps.executeQuery()) {
                        if (rs.getConcurrency() != concurrency) {
                            throw new SQLException(
                                    "Driver supplied a read-only ResultSet");
                        }
                        if (!rs.next()) {
                            found = false;
                        } else {
                            rs.updateString("title", newTitle);
                            rs.updateRow();
                            found = true;
                        }
                    }
                }

                if (found) {
                    connection.commit();
                } else {
                    connection.rollback(); // End empty transaction.
                }
                ended = true;
                return found;
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                    ended = true;
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            } finally {
                // Restore auto-commit only after successful commit/rollback.
                // Enabling auto-commit while a transaction is incomplete can
                // lead to an unintended commit.
                if (ended) {
                    connection.setAutoCommit(originalAutoCommit);
                }
            }
        }
    }
}
```

**Interpreting the results:**

- `true`: one row was visited, `updateRow()` executed successfully, and `commit()` completed. This is a simple title update example; it **does not** check a status condition at write time.
- `false`: no row matched `id` and `tenant_id`. This may mean the ticket does not exist or does not belong to the authorized tenant.
- `SQLException`: the driver refused an updatable cursor, or a constraint, connection, update, or transaction error occurred.

In this code, `try-with-resources` closes `ResultSet` and then `PreparedStatement` before commit/rollback, avoiding keeping cursors after the transaction ends. `Connection` closes on method exit, usually returning to the pool. If rollback fails, do not restore auto-commit on a connection whose state is no longer guaranteed; handling broken connections belongs to the connection/pool management layer.

**Do not treat this as a method for preventing concurrent overwrites.** If users A and B both read the old title before editing, A and B calling `updateRow()` may behave differently depending on DB locking, when the cursor was opened, and the driver. To enforce a status/version condition at write time, Section 9 presents a clearer conditional `UPDATE`.

## 7. Checking Row Status After Updating

JDBC provides methods indicating the status of the current row:

```java
boolean updated = rs.rowUpdated();
boolean inserted = rs.rowInserted();
boolean deleted = rs.rowDeleted();
```

However, do not treat them as a universal confirmation mechanism. The driver may not detect or fully provide update statuses for a particular cursor type; these methods can throw `SQLException` when unsupported. Metadata methods such as `updatesAreDetected(type)`, `insertsAreDetected(type)`, and `deletesAreDetected(type)` can help check beforehand.

`updateRow()` returns `void`, **not the number of affected rows** like `PreparedStatement.executeUpdate()`. Thus, you cannot write:

```java
// Invalid: updateRow() does not return an int.
// int count = rs.updateRow();
```

If business logic requires ensuring *exactly one row*, matching version/tenant/status, or returning detailed counts, SQL `UPDATE ... WHERE ...` with an update count offers an easier-to-verify contract.

### Note on Newly Edited Rows and Cursor Position

Immediately after `updateRow()`, the ability to re-read columns from the cursor and see updates from other transactions depends on cursor type, driver, and isolation. You can use `refreshRow()` if supported, or run a fresh `SELECT` query in the same transaction to verify. Do not assume `ResultSet.TYPE_SCROLL_INSENSITIVE` automatically synchronizes every change after each statement.

## 8. Related Operations: Inserting and Deleting Rows from a Cursor

Although the main topic is **updating existing rows**, it is important to distinguish two related `ResultSet` operations.

### 8.1. Inserting a Row via `moveToInsertRow()` and `insertRow()`

With an updatable cursor, JDBC supports moving to the new-row insertion area:

```java
// Example where cursor is opened on support_tickets
// and supports insertion; ID is supplied by the application.
rs.moveToInsertRow();
rs.updateLong("id", 200L);
rs.updateLong("tenant_id", 7L);
rs.updateString("title", "Need configuration help");
rs.updateString("status", "OPEN");
rs.insertRow();
rs.moveToCurrentRow();
```

This operation **is not the same** as updating an existing row: `moveToInsertRow()` positions the cursor on a special insert buffer; `insertRow()` performs the insertion, and `moveToCurrentRow()` returns the cursor to its previous position. The driver must support insertions and all required columns must be supplied; duplicate keys or constraint violations will raise an error.

When the DB auto-generates keys, retrieving generated keys after `insertRow()` does not necessarily behave identically to `PreparedStatement.RETURN_GENERATED_KEYS`. For business logic that reliably needs the new ID, using `INSERT` with `PreparedStatement` and `getGeneratedKeys()` or DBMS-supported SQL syntax is usually preferable.

### 8.2. Deleting the Current Row

```java
if (rs.next()) {
    rs.deleteRow();
}
```

`deleteRow()` deletes the row the cursor is positioned on if supported. Cursor position after deletion and how deleted rows are detected can vary across drivers; avoid reading columns of a deleted row without repositioning.

For business deletions, `DELETE FROM ... WHERE id = ? AND tenant_id = ? AND status = ?` with `executeUpdate()` is usually better because all conditions are explicit and the deleted row count can be verified.

### Comparing ResultSet Commands

| Action | API | Main condition |
|---|---|---|
| Update a read row | `updateXxx()` then `updateRow()` | Cursor on a current row, updatable cursor |
| Cancel pending updates | `cancelRowUpdates()` | `updateRow()` not yet called for the changes to cancel |
| Refresh row | `refreshRow()` | Driver supports refresh capability |
| Insert row | `moveToInsertRow()`, `updateXxx()`, `insertRow()` | Query structure and driver allow inserts |
| Delete row | `deleteRow()` | Cursor on a valid row and delete supported |
| Undo executed changes | `Connection.rollback()` | Same transaction, uncommitted changes |

## 9. Updatable ResultSet Does Not Replace Optimistic Locking

A classic pitfall: users may only transition a ticket from `OPEN` to `RESOLVED`. Java code might read `status` from the cursor, check it with `if`, and then call `rs.updateString("status", "RESOLVED")` and `rs.updateRow()`.

```java
// Risk of inconsistency if status changes between reading
// and updateRow(), depending on DB/driver/isolation:
if ("OPEN".equals(rs.getString("status"))) {
    rs.updateString("status", "RESOLVED");
    rs.updateRow();
}
```

This is a **check-then-act** pattern. There is no explicit `WHERE status = 'OPEN'` at write time; the driver may generate a key-based update, lock rows, or use another mechanism. Therefore, do not rely on this snippet to reliably enforce state transitions across every environment.

When stronger guarantees are needed, use conditional SQL updates:

```sql
UPDATE support_tickets
SET status = 'RESOLVED'
WHERE id = ?
  AND tenant_id = ?
  AND status = 'OPEN';
```

Then check `PreparedStatement.executeUpdate()` for `0`/`1`; if `0`, you cannot automatically know whether the ticket does not exist, belongs to another tenant, or already changed status.

### Adding a Version Column to Detect Stale Writes

If the application needs **optimistic locking** to prevent two users from editing the same record based on an old snapshot, the table can include a `version BIGINT NOT NULL` column updated consistently by every write path. Then:

```sql
-- Assume support_tickets has a version BIGINT NOT NULL column.
UPDATE support_tickets
SET title = ?,
    version = version + 1
WHERE id = ?
  AND tenant_id = ?
  AND version = ?;
```

Using `expectedVersion` from the copy the user read, one successful update increments `version` and causes stale requests to stop matching. This is far more explicit than relying on `rs.refreshRow()` or assuming `CONCUR_UPDATABLE` detects every conflict.

JDBC example:

```java
String sql = """
        UPDATE support_tickets
        SET title = ?, version = version + 1
        WHERE id = ? AND tenant_id = ? AND version = ?
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, newTitle);
    ps.setLong(2, id);
    ps.setLong(3, tenantId);
    ps.setLong(4, expectedVersion);

    int count = ps.executeUpdate();
    if (count == 0) {
        // Record no longer satisfies conditions or is outside access scope.
    } else if (count == 1) {
        // Updated one row in the current transaction.
    } else {
        throw new SQLException("Unexpected update count: " + count);
    }
}
```

This snippet assumes `connection` and the parameters are declared, and the table has a `version` column. If running inside a multi-step transaction, commit at the proper transaction boundary before treating the operation as complete.

## 10. Performance, Resource Lifecycle, and Portability

When selecting an updatable `ResultSet`, look beyond whether the API runs and evaluate how the driver executes it:

- **Cursor overhead:** scrollable/updatable cursors may require buffers, locks, fetching extra primary-key columns, or additional queries. `TYPE_SCROLL_INSENSITIVE` does not guarantee constant memory.
- **Connection lifecycle:** a `ResultSet` is tied to its `Statement` and `Connection`; keeping a cursor open while waiting for user input can exhaust the connection pool or prolong transactions/locks.
- **DB communication:** `updateRow()` may require a separate round-trip, and the driver may generate internal SQL statements; do not assume it is faster than `PreparedStatement.executeUpdate()`.
- **Locking:** updatable is not equivalent to automatic `SELECT ... FOR UPDATE`, nor does it guarantee consistent locking across drivers. When pessimistic locking is needed, specify the mechanism and DB isolation level explicitly.
- **ResultSet resources:** close `ResultSet`, `PreparedStatement`, and `Connection` promptly; finish reading data before closing the connection.
- **Permissions:** a `SELECT` may be permitted while `UPDATE` is denied; a cursor cannot bypass DB privileges.
- **Security:** parameterize `WHERE` values with `PreparedStatement` and validate tenant/ownership from the authenticated context. Do not trust user-supplied IDs as proof of update authorization.
- **Compatibility testing:** DB versions, drivers, and connection pool settings can change updatability. Metadata is an initial check, while executing sample SQL verifies actual required behavior.

### Which Approach Should You Choose?

| Need | Usually suitable approach | Reason |
|---|---|---|
| Simple row-by-row editing tool, tested driver | Updatable `ResultSet` | Operates directly on the cursor's current row |
| Business CRUD with status/tenant/version checks | `UPDATE ... WHERE ...` with `PreparedStatement` | Expresses write-time conditions, checks update count |
| Updating non-negative quantities or balances | `UPDATE ... SET ... WHERE condition` | Lets DB check and update in the same SQL statement |
| Updating many rows at once | Set-based `UPDATE` or JDBC batching | Avoids holding a cursor and updating row-by-row unnecessarily |
| Portability across multiple RDBMSs/drivers | Explicit SQL DML | Less dependent on updatable cursor support |
| Multi-step transaction control | Same `Connection` and transaction owner | `updateRow()` does not replace `commit()/rollback()` |

**Do not use `ResultSet.updateRow()` as a "shortcut" to avoid SQL or transactions.** In modern applications, it is a useful JDBC tool in specific scenarios, whereas explicit SQL updates are usually easier to audit, log, and optimize.

## 11. Common Errors and Diagnostics

| Issue | Common cause | Resolution |
|---|---|---|
| `SQLException` when calling `updateRow()` | Read-only ResultSet or query does not meet updatable conditions | Check `supportsResultSetConcurrency(...)` and `rs.getConcurrency()` |
| Reading/writing when cursor is not on a row | Forgot `rs.next()` or moved off valid rows | Call `next()`/position the cursor before updating |
| Column changed with `updateString()` but DB unchanged | Forgot to call `updateRow()` | Execute `updateRow()` and commit if needed |
| `cancelRowUpdates()` does not undo changes | `updateRow()` already called or already committed | Use `rollback()` on an open transaction; after commit, use compensating actions |
| `refreshRow()` does not show new updates | Driver/type/isolation limits or uncommitted changes on another connection | Check cursor type, transaction, and real DB behavior |
| `SELECT JOIN` cannot be updated | Cannot unambiguously map result row to target record | Select a single table with primary key or use explicit `UPDATE` |
| Constraint error on update | New value violates `NOT NULL`, `UNIQUE`, foreign key, or column length | Catch `SQLException`, roll back per transaction, and fix data |
| Two users overwrite each other | Cursor is updatable but checks neither version nor status at write time | Use optimistic locking or proper locking/isolation |
| Re-enabling `autoCommit` after failed rollback | Connection may still have an unfinished transaction | Do not auto-commit; discard/evict broken connection per pool/driver |
| Treating `rowUpdated()` as update count | Status API may be unsupported; `updateRow()` returns no row count | Use `executeUpdate()` if exact `0`/`1` count is needed |

For JDBC errors, inspect `SQLException.getSQLState()`, `getErrorCode()`, exception type, and the `getNextException()` chain. Do not log bind values, customer payloads, or full DB messages if they might expose sensitive data.

## 12. Self-Verification Exercises

On a test database with your project's JDBC driver:

1. **Capability survey:** call `supportsResultSetType(TYPE_SCROLL_INSENSITIVE)` and `supportsResultSetConcurrency(TYPE_SCROLL_INSENSITIVE, CONCUR_UPDATABLE)`. Record the results; try another cursor type if the driver does not support the chosen one.
2. **Successful update:** create the `support_tickets` sample data, call `renameTicket(101, 7, "Root cause identified")`. After commit, query again with `SELECT` and verify the new title.
3. **Not found:** call `renameTicket` with a non-existent ID or different tenant; confirm it returns `false` and modifies no rows.
4. **Without `updateRow()`:** open an updatable cursor on a row, call `updateString()` without calling `updateRow()`; discard the pending change with `cancelRowUpdates()` and verify the DB is unchanged.
5. **Transaction rollback:** open a connection with `autoCommit = false`, call `updateRow()`, then `rollback()`; verify the DB retains the old value.
6. **Non-updatable query:** use `SELECT COUNT(*)` or a `GROUP BY` query and request `CONCUR_UPDATABLE`; observe whether the driver rejects, downgrades, or throws an error. Do not assume a single outcome across all DBs.
7. **Concurrency:** have two connections read the same ticket, try writing changes via cursor, and observe locks/errors/final value. Then apply `UPDATE ... WHERE version = ?` and test stale-version detection.
8. **Permission check:** use a DB account with only `SELECT` privilege or a different tenant state; confirm that an updatable cursor cannot bypass update privileges.

### Self-Assessment Questions

- What is the difference between `ResultSet.TYPE_SCROLL_INSENSITIVE` and `ResultSet.CONCUR_UPDATABLE`?
- Why is `supportsResultSetConcurrency(...)` returning `true` still insufficient to guarantee every `SELECT` is updatable?
- Does `rs.updateString()` modify the database immediately? When must `rs.updateRow()` be called?
- Why is `cancelRowUpdates()` different from `Connection.rollback()`?
- Does `updateRow()` return the affected row count like `executeUpdate()`?
- If a user needs to change status from `OPEN` to `RESOLVED` without overwriting concurrent updates, which checking mechanism should be preferred?
- Why should an updatable cursor not be kept open throughout the time a user edits a form?

### Key Takeaways

In JDBC, an **updatable ResultSet** is a cursor with `CONCUR_UPDATABLE` supported by the driver, allowing `updateXxx()` on the selected row followed by `updateRow()` to send changes. Check `DatabaseMetaData.supportsResultSetConcurrency(...)`, confirm `rs.getConcurrency()`, choose a simple query with a primary key, and manage `Connection`/transactions properly. `cancelRowUpdates()` only discards pending changes, whereas `rollback()` undoes uncommitted changes. If business logic requires exact update conditions, lost-update prevention, and clear affected row counts, **`PreparedStatement` with `UPDATE ... WHERE ...` and `executeUpdate()`** is usually the more reliable option.
