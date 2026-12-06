# Checking ResultSet Type, Updatability, and Holdability Support

When querying with **JDBC**, `PreparedStatement.executeQuery()` returns a `ResultSet`, but not every `ResultSet` has the same capabilities. One result set may only allow forward-only iteration, another may allow scrolling back and forth, and some drivers even support modifying rows directly via `ResultSet.updateRow()`. When `Connection.commit()` is called, the cursor may be closed or kept open, depending on **holdability**.

The tricky part is that a Java application should not infer these capabilities solely from the JDK version or database name. In the **Metadata** chapter of the **JDBC** module, `DatabaseMetaData` provides support checks; `Connection` and `ResultSet` reveal the actual runtime configuration. This lesson guides you on choosing a result configuration suited to your query, checking compatibility, and designing fallbacks when the driver does not support a cursor type, updatability, or keeping cursors open across `commit`.

These mechanisms matter when using `DataSource`, `PreparedStatement`, and `ResultSet` for CRUD, batch data processing, pagination, and transactions: wrong cursor settings can cause `SQLException`, misread row counts, hold resources too long, or produce code that works with one driver and fails when switching DBs.

## 1. Three Configuration Dimensions of a ResultSet

JDBC distinguishes **type**, **concurrency**, and **holdability**. They answer three separate questions.

| Dimension | `ResultSet` Constant | Meaning |
| --- | --- | --- |
| **Type** | `TYPE_FORWARD_ONLY` | Iterate from start to end; do not assume backward navigation is possible |
| | `TYPE_SCROLL_INSENSITIVE` | Can navigate across rows; generally insensitive to changes made by other transactions after opening |
| | `TYPE_SCROLL_SENSITIVE` | Can navigate; may reflect certain changes from other transactions, depending on driver and DB |
| **Concurrency** | `CONCUR_READ_ONLY` | Cannot use methods that update rows through the `ResultSet` itself |
| | `CONCUR_UPDATABLE` | Can use methods like `updateXxx()`, `updateRow()`, `insertRow()`, `deleteRow()` if driver and query shape allow |
| **Holdability** | `CLOSE_CURSORS_AT_COMMIT` | The result cursor is closed when the transaction commits |
| | `HOLD_CURSORS_OVER_COMMIT` | The result cursor remains open across commits if supported by DB and driver |

The three dimensions are independent. For instance, a `ResultSet` can simultaneously be `TYPE_SCROLL_INSENSITIVE`, `CONCUR_READ_ONLY`, and `CLOSE_CURSORS_AT_COMMIT`. Being able to jump to the last row **does not** prove the result is updatable; being updatable **does not** prove the cursor will survive `commit()`.

**A note on "sensitivity":** `TYPE_SCROLL_INSENSITIVE` does not replace transaction isolation or provide an absolute snapshot guarantee; `TYPE_SCROLL_SENSITIVE` likewise does not promise every change from another session appears immediately. When specific visibility behavior is required, also check `DatabaseMetaData` and run real tests.

## 2. Checks Available in DatabaseMetaData

Obtain metadata via the same connection acquired for the task:

```java
try (Connection con = dataSource.getConnection()) {
    DatabaseMetaData meta = con.getMetaData();
    // Check support of the current DB/driver.
}
```

Core methods:

| Method | Question Answered |
| --- | --- |
| `supportsResultSetType(int type)` | Does the DB/driver support this `ResultSet` type? |
| `supportsResultSetConcurrency(int type, int concurrency)` | For a specific `type`, does the DB/driver support this concurrency mode? |
| `supportsResultSetHoldability(int holdability)` | Is keeping or closing cursors in this mode supported? |
| `getResultSetHoldability()` | Default holdability for result sets created via a connection in that environment |
| `Connection.getHoldability()` | Holdability currently configured on this connection |

The value passed to `supportsResultSetType` must be one of the three `TYPE_...` constants; similarly, `concurrency` is `CONCUR_...` and `holdability` is `...CURSORS...COMMIT`.

Check `supportsResultSetConcurrency(type, concurrency)` **as a pair**. A driver supporting `TYPE_SCROLL_INSENSITIVE` does not automatically mean it also supports **updatable** results of that type.

Related queries:

- `DatabaseMetaData.ownUpdatesAreVisible(type)`, `othersUpdatesAreVisible(type)`, and `updatesAreDetected(type)` provide extra info on which changes are visible or detected for a cursor type. These describe general capability and still require testing the specific query.
- `supportsOpenCursorsAcrossCommit()` and `supportsOpenStatementsAcrossCommit()` are separate general queries that **do not replace** `supportsResultSetHoldability(...)` when selecting an exact `ResultSet` holdability.
- `ResultSetMetaData.isReadOnly(column)`, `isWritable(column)`, and `isDefinitelyWritable(column)` describe **individual result columns**, not whether the entire `SELECT` supports row updates.

## 3. Program to Inspect the Capability Matrix

The example below uses standard JDBC APIs and prints combinations reported as supported. It only **reads metadata** and modifies no data.

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ResultSetCapabilities {
    private ResultSetCapabilities() {}

    private static String typeName(int value) {
        return switch (value) {
            case ResultSet.TYPE_FORWARD_ONLY -> "FORWARD_ONLY";
            case ResultSet.TYPE_SCROLL_INSENSITIVE -> "SCROLL_INSENSITIVE";
            case ResultSet.TYPE_SCROLL_SENSITIVE -> "SCROLL_SENSITIVE";
            default -> "UNKNOWN(" + value + ")";
        };
    }

    private static String holdName(int value) {
        return switch (value) {
            case ResultSet.HOLD_CURSORS_OVER_COMMIT -> "HOLD_OVER_COMMIT";
            case ResultSet.CLOSE_CURSORS_AT_COMMIT -> "CLOSE_AT_COMMIT";
            default -> "UNKNOWN(" + value + ")";
        };
    }

    public static void printCapabilities(DataSource dataSource)
            throws SQLException {
        try (Connection con = dataSource.getConnection()) {
            DatabaseMetaData meta = con.getMetaData();

            System.out.println("DB: " + meta.getDatabaseProductName()
                    + " " + meta.getDatabaseProductVersion());
            System.out.println("Driver: " + meta.getDriverName()
                    + " " + meta.getDriverVersion());

            int[] types = {
                ResultSet.TYPE_FORWARD_ONLY,
                ResultSet.TYPE_SCROLL_INSENSITIVE,
                ResultSet.TYPE_SCROLL_SENSITIVE
            };
            for (int type : types) {
                boolean typeSupported = meta.supportsResultSetType(type);
                boolean readOnly = typeSupported
                        && meta.supportsResultSetConcurrency(
                                type, ResultSet.CONCUR_READ_ONLY);
                boolean updatable = typeSupported
                        && meta.supportsResultSetConcurrency(
                                type, ResultSet.CONCUR_UPDATABLE);

                System.out.printf(
                        "%s: supported=%s, readOnly=%s, updatable=%s%n",
                        typeName(type), typeSupported, readOnly, updatable);
            }

            int[] modes = {
                ResultSet.CLOSE_CURSORS_AT_COMMIT,
                ResultSet.HOLD_CURSORS_OVER_COMMIT
            };
            for (int holdability : modes) {
                System.out.printf("%s: supported=%s%n",
                        holdName(holdability),
                        meta.supportsResultSetHoldability(holdability));
            }

            System.out.println("Driver default: "
                    + holdName(meta.getResultSetHoldability()));
            System.out.println("Connection current: "
                    + holdName(con.getHoldability()));
        }
    }
}
```

Call `ResultSetCapabilities.printCapabilities(dataSource)` with a configured `DataSource`. The printed values depend on DB version, driver, and connection pool configuration; do not copy a table measured on a development machine as a guarantee for all environments.

Note that `DatabaseMetaData.getResultSetHoldability()` describes the system-reported **default**, whereas `Connection.getHoldability()` reports the connection's **current state**. They can differ if the connection's holdability has been changed.

## 4. Checking Support Before Requesting a ResultSet

Options can be requested via `Connection` overloads:

```java
Statement st = con.createStatement(type, concurrency);
Statement stWithHold = con.createStatement(
        type, concurrency, holdability);

PreparedStatement ps = con.prepareStatement(
        sql, type, concurrency);
PreparedStatement psWithHold = con.prepareStatement(
        sql, type, concurrency, holdability);
```

This is **illustrative syntax**; in real code, close `Statement`/`PreparedStatement` objects with `try-with-resources`. With `PreparedStatement`, SQL is passed once during preparation; dynamic values are still bound via `?`.

Selection workflow:

1. Identify what is truly needed: sequential reading only, `absolute()`/`previous()`, updating rows through `ResultSet`, or keeping the cursor open after `commit()`?
2. Query `DatabaseMetaData` for the desired `type`, `(type, concurrency)` pair, and `holdability`.
3. Choose a safe alternative if metadata reports lack of support. For example, if backward scrolling is unnecessary, use `TYPE_FORWARD_ONLY`; if updates are needed and cursors are not updatable, use `UPDATE ... WHERE id = ?` via `PreparedStatement`.
4. Create the statement and execute the query. **Verify actual properties** because the driver may downgrade the request or reject the combination even when metadata reports general support.
5. Test actual behavior on the DB/driver to be used in production, especially for `CONCUR_UPDATABLE` and holdability.

```mermaid
flowchart TD
    A[Need scrolling, updating, or keeping cursor across COMMIT?] --> B[Query DatabaseMetaData]
    B --> C{Requested combination supported?}
    C -->|No| D[Choose forward-only, SQL UPDATE, or re-query]
    C -->|Yes| E[Create Statement / PreparedStatement]
    E --> F[Run query and inspect actual ResultSet]
    F --> G{Matches needed capability?}
    G -->|Yes| H[Execute and close resources]
    G -->|No| D
```

**Do not treat metadata as an absolute guarantee:** `supportsResultSetConcurrency(TYPE_SCROLL_INSENSITIVE, CONCUR_UPDATABLE)` may return `true`, yet a `SELECT` with `JOIN`, `DISTINCT`, `GROUP BY`, or computed columns is still not updatable.

## 5. Verifying Actual Configuration of Statement and ResultSet

After creating a statement, JDBC exposes the actual settings via:

- `Statement.getResultSetType()`, `getResultSetConcurrency()`, `getResultSetHoldability()`.
- `ResultSet.getType()`, `getConcurrency()`, `getHoldability()`.
- `Statement.getWarnings()`, `Connection.getWarnings()`, and `ResultSet.getWarnings()` for warnings emitted by the driver.

Example **attempting to request a scrollable cursor for reading** while allowing fallback to sequential reading:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class CustomerBrowser {
    private CustomerBrowser() {}

    public static void printCustomers(DataSource source) throws SQLException {
        String sql = """
            SELECT id, full_name
            FROM customers
            ORDER BY id
            """;

        try (Connection con = source.getConnection()) {
            DatabaseMetaData meta = con.getMetaData();
            int type = meta.supportsResultSetConcurrency(
                    ResultSet.TYPE_SCROLL_INSENSITIVE,
                    ResultSet.CONCUR_READ_ONLY)
                    ? ResultSet.TYPE_SCROLL_INSENSITIVE
                    : ResultSet.TYPE_FORWARD_ONLY;

            try (PreparedStatement ps = con.prepareStatement(
                    sql, type, ResultSet.CONCUR_READ_ONLY);
                 ResultSet rs = ps.executeQuery()) {

                int actualType = rs.getType();
                int actualConcurrency = rs.getConcurrency();
                int actualHoldability = rs.getHoldability();

                System.out.println("Requested type: " + type);
                System.out.println("Actual type: " + actualType);
                System.out.println("Actual concurrency: "
                        + actualConcurrency);
                System.out.println("Actual holdability: "
                        + actualHoldability);

                if (actualConcurrency != ResultSet.CONCUR_READ_ONLY) {
                    throw new SQLException("ResultSet lacks desired read-only mode");
                }

                if (actualType != ResultSet.TYPE_FORWARD_ONLY) {
                    // Read column only if last() actually found a row.
                    if (rs.last()) {
                        System.out.println("Last id: " + rs.getLong("id"));
                    }
                    rs.beforeFirst();
                }

                while (rs.next()) {
                    System.out.println(rs.getLong("id") + " "
                            + rs.getString("full_name"));
                }
            }
        }
    }
}
```

The example assumes table `customers(id, full_name)`. When the result is empty, `rs.last()` returns `false`, so the code checks that return value before reading columns. `rs.beforeFirst()` moves the cursor back to the start so the `next()` loop still reads all rows.

If only a single forward pass is needed, requesting `TYPE_FORWARD_ONLY` upfront is usually simpler and cheaper. You can use `setFetchSize(n)` as a hint to the driver about how to fetch rows, though streaming capability, buffering, and `autoCommit` interactions depend on the DB/driver.

## 6. Type: How Does Navigation Differ?

| `ResultSet` Method | `TYPE_FORWARD_ONLY` | `TYPE_SCROLL_...` |
| --- | --- | --- |
| `next()` | Yes | Yes |
| `previous()` | Should not be used; may throw `SQLException` | Can be used |
| `first()`, `last()` | Not guaranteed supported | Can be used |
| `absolute(n)`, `relative(n)` | Not guaranteed supported | Can be used |
| `beforeFirst()`, `afterLast()` | Not guaranteed supported | Can be used |

Example:

```java
if (rs.getType() == ResultSet.TYPE_SCROLL_INSENSITIVE
        || rs.getType() == ResultSet.TYPE_SCROLL_SENSITIVE) {
    if (rs.absolute(10)) {
        System.out.println("Row 10: " + rs.getLong("id"));
    }
    rs.beforeFirst();
}
```

`absolute(10)` refers to the 10th row **in the query result**, not the row with `id = 10`. With large datasets where you only want page 10, prefer DB-level paginated queries (stable `ORDER BY`, `LIMIT/OFFSET`, or keyset pagination) rather than loading millions of rows into a `ResultSet` and scrolling.

The difference between `SCROLL_INSENSITIVE` and `SCROLL_SENSITIVE` concerns how the cursor observes data changes, which is not equivalent to transaction `READ_COMMITTED`/`REPEATABLE_READ` levels. Methods `ownUpdatesAreVisible(type)`, `othersUpdatesAreVisible(type)`, `othersDeletesAreVisible(type)`, and `updatesAreDetected(type)` help inspect deeper, though real behavior must still be verified with the exact isolation level and DB.

## 7. Concurrency: What Does an Updatable ResultSet Mean?

When `ResultSet.getConcurrency() == ResultSet.CONCUR_UPDATABLE`, code can use `ResultSet` methods to modify the current row:

```java
rs.updateString("display_name", "New Name");
rs.updateRow();
```

`updateString()` stages the column value in the current row; `updateRow()` is what requests writing the change back to the DB. Similarly, `moveToInsertRow()`/`insertRow()` and `deleteRow()` may be supported, but never assume all operations are available for every result.

Updatability depends on **multiple conditions simultaneously**:

- Metadata confirms the `(type, CONCUR_UPDATABLE)` pair is supported.
- The query has a form that the driver/DB can map row-by-row back to the source table, typically a simple single-table `SELECT` including identifying keys.
- Target columns are writable, the DB user has `UPDATE` privileges, and data constraints and triggers permit it.
- An appropriate transaction is open, the connection is not read-only, and the cursor has not been closed.
- The driver actually creates a `ResultSet` with `getConcurrency() == CONCUR_UPDATABLE` and permits the operation for that SQL statement.

**Metadata reporting support is a necessary condition, not a sufficient one for a specific `SELECT`.** Never infer from `ResultSetMetaData.isWritable(columnIndex)` that `updateRow()` will certainly succeed.

### Checked ResultSet Update Pattern

Example for PostgreSQL / a DB supporting updatable result sets with table:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    display_name VARCHAR(120)
);
```

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Objects;
import javax.sql.DataSource;

public final class CustomerUpdater {
    private CustomerUpdater() {}

    public static boolean renameViaResultSet(
            DataSource source, long id, String newName)
            throws SQLException {

        Objects.requireNonNull(newName, "newName");
        try (Connection con = source.getConnection()) {
            DatabaseMetaData meta = con.getMetaData();
            int type = ResultSet.TYPE_SCROLL_INSENSITIVE;
            if (!meta.supportsResultSetType(type)
                    || !meta.supportsResultSetConcurrency(
                    type, ResultSet.CONCUR_UPDATABLE)) {
                throw new SQLFeatureNotSupportedException(
                        "Driver does not support the required updatable ResultSet type");
            }

            String sql = "SELECT id, display_name "
                    + "FROM customers WHERE id = ?";
            try (PreparedStatement ps = con.prepareStatement(
                    sql, type, ResultSet.CONCUR_UPDATABLE)) {
                ps.setLong(1, id);
                try (ResultSet rs = ps.executeQuery()) {
                    if (rs.getConcurrency() != ResultSet.CONCUR_UPDATABLE) {
                        throw new SQLFeatureNotSupportedException(
                                "Actual query did not produce an updatable ResultSet");
                    }
                    if (!rs.next()) {
                        return false; // id not found.
                    }
                    rs.updateString("display_name", newName);
                    rs.updateRow();
                    return true;
                }
            }
        }
    }
}
```

This is an example of **checking support**, not the optimal approach for all CRUD. Some drivers require specific `SELECT` forms (e.g., all key columns present, no complex aliases), do not support scrollable + updatable together, or reject the statement even when metadata advertises general support. On a specific DBMS, you must test updates, privileges, and transactions together.

In ordinary applications, the **more portable and clearer** way to update data is parameterized SQL:

```java
String sql = "UPDATE customers SET display_name = ? WHERE id = ?";
try (Connection con = source.getConnection();
     PreparedStatement ps = con.prepareStatement(sql)) {
    ps.setString(1, newName);
    ps.setLong(2, id);
    boolean updated = ps.executeUpdate() == 1;
}
```

This approach uses `CONCUR_READ_ONLY` for queries while performing writes via `PreparedStatement`. It provides explicit control over `WHERE` conditions, version checks against lost updates, and affected row counts. If atomic read-modify-write is required, use the same transaction, locking, or optimistic locking rather than expecting `CONCUR_UPDATABLE` alone to solve concurrency.

## 8. Holdability: How Does COMMIT Affect Cursors?

Keeping a cursor open after `commit()` is an independent part of result configuration.

```text
Open SELECT and obtain ResultSet
  |
  +-- CLOSE_CURSORS_AT_COMMIT --> COMMIT --> cursor closes
  |
  +-- HOLD_CURSORS_OVER_COMMIT --> COMMIT --> cursor stays open
                                           (if supported by driver/DB)
```

With `CLOSE_CURSORS_AT_COMMIT`, do not keep calling `rs.next()` after the cursor has been closed by a commit; `SQLException` may result. With `HOLD_CURSORS_OVER_COMMIT`, the application is permitted to continue iterating after commit, though the results are not guaranteed to reflect all newly committed changes from other transactions.

**Holdability does NOT mean:**

- The `ResultSet` survives `Connection.close()` or an application restart.
- The cursor stays open after `rollback()`; these two constants describe **commit**, whereas rollback may close or affect the cursor depending on driver and DB.
- A `CONCUR_UPDATABLE` query will continue updating rows safely after the transaction finishes.
- The driver avoids buffering data, holding server resources, or impacting memory.

The DBMS may implement holdability by materializing/buffering results on the server or client. A cursor held across commits can still consume memory, hold connections, or incur I/O overhead. For batch processing, avoid holding cursors across multiple transactions when you can read by page/key and close early.

## 9. Requesting Explicit Holdability and Verifying on ResultSet

Suppose an application must continue reading a result set after an intentional `commit()`. First check advertised capability:

```java
DatabaseMetaData meta = con.getMetaData();
boolean canHold = meta.supportsResultSetHoldability(
        ResultSet.HOLD_CURSORS_OVER_COMMIT);
```

If `canHold == true`, the application can request:

```java
String sql = "SELECT id, full_name FROM customers ORDER BY id";
try (PreparedStatement ps = con.prepareStatement(
        sql,
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY,
        ResultSet.HOLD_CURSORS_OVER_COMMIT);
     ResultSet rs = ps.executeQuery()) {

    if (rs.getHoldability() != ResultSet.HOLD_CURSORS_OVER_COMMIT) {
        throw new SQLFeatureNotSupportedException(
                "Actual cursor is not held over commit");
    }

    // Read a few rows, commit on the same con if required by the transaction,
    // then continue rs.next() only if the cursor actually remains valid.
}
```

The snippet above is an **illustrative fragment**, requiring an open `Connection con`, an appropriately selected transaction mode, and imports for `PreparedStatement`, `ResultSet`, `SQLFeatureNotSupportedException`. When writing a complete method, call `commit()` on the same connection and handle rollback/exceptions appropriately. Do not open a transaction just to test holdability and forget to finish it.

Before sending the four-argument request, also verify `supportsResultSetConcurrency(TYPE_FORWARD_ONLY, CONCUR_READ_ONLY)` if the application wants cross-driver verified behavior. If the driver reports lack of support for the desired holdability, the safe alternative is to **read all needed results and close the cursor before commit**, or **save a key/checkpoint and open a new query after commit**.

A common case is reading results on a `Connection` with `autoCommit=true`. Transaction end points are governed by JDBC/driver/DB execution flow; do not infer from "already received a ResultSet" that the cursor can iterate indefinitely. Especially with streaming or server-side cursors, `autoCommit` and fetch size heavily influence behavior. Test against the exact transaction model deployed.

## 10. Connection Defaults, Explicit Overrides, and Pool Lifecycle

JDBC provides `Connection.getHoldability()` and `setHoldability(int)`. `setHoldability` sets the **default mode** for subsequent results created when the statement does not explicitly specify holdability; it does not change the properties of an already-open `ResultSet`.

```java
try (Connection con = dataSource.getConnection()) {
    int previous = con.getHoldability();
    if (con.getMetaData().supportsResultSetHoldability(
            ResultSet.CLOSE_CURSORS_AT_COMMIT)) {
        con.setHoldability(ResultSet.CLOSE_CURSORS_AT_COMMIT);
    }

    try {
        // Create and use Statement/PreparedStatement on this connection.
    } finally {
        con.setHoldability(previous);
    }
}
```

The snippet shows the intent of restoring settings; in production, beware that an exception from `setHoldability(previous)` in `finally` can mask the original SQL error. When a primary error occurs, preserve it and attach the restoration error via `addSuppressed()`, just like handling `autoCommit`/transactions. Moreover, **prefer the `prepareStatement(..., holdability)` overload** if only one query needs a specific setting, rather than mutating the default for all statements on that connection.

With a pooled `DataSource`, returning a logical connection to the pool may reset default state or preserve it depending on the pool/driver. Do not assume a connection borrowed in a later request retains `holdability` set by an earlier request; never mutate state and return the connection to the pool without a restoration policy.

## 11. Handling SQLWarning When the Driver Downgrades a Request

When a requested type/concurrency is unsupported, the driver may:

- Throw `SQLException` or `SQLFeatureNotSupportedException`.
- Choose a different ResultSet type/concurrency and emit a `SQLWarning`.
- Exhibit custom behavior depending on driver, DB, statement form, or connection settings.

Therefore, inspect warnings when preparing/executing queries with advanced cursor requirements:

```java
import java.sql.PreparedStatement;
import java.sql.SQLWarning;
import java.sql.SQLException;

public static void printWarnings(PreparedStatement ps)
        throws SQLException {
    for (SQLWarning warning = ps.getWarnings();
         warning != null;
         warning = warning.getNextWarning()) {
        System.out.println("SQLWarning state=" + warning.getSQLState()
                + ", message=" + warning.getMessage());
    }
}
```

Call `printWarnings(ps)` while the statement is open and right after the operation of interest; many warnings are cleared/overwritten when the statement executes a new operation. `SQLWarning` is supplemental info; the **final confirmation** remains checking `rs.getType()`, `rs.getConcurrency()`, `rs.getHoldability()`, and running behavioral tests.

If the driver actually returns a `TYPE_FORWARD_ONLY` result, do not call `beforeFirst()`/`absolute()` even if `TYPE_SCROLL_INSENSITIVE` was requested when creating the statement. Similarly, if actual concurrency is read-only, do not attempt `updateRow()`.

## 12. Incorporating Metadata into Fallback Design

| Business Need | Preferred Configuration | If Unsupported |
| --- | --- | --- |
| Scan 100,000 records once | `FORWARD_ONLY + READ_ONLY` | Check driver fetch/streaming, paginate when needed |
| Let user move forward/backward in a small result | `SCROLL_INSENSITIVE + READ_ONLY` | Buffer read data in the app or use paginated queries |
| Observe changes from other transactions through the same cursor | `SCROLL_SENSITIVE` if truly needed and verified | Re-run query when fresh data is needed |
| Edit current row via ResultSet API | `CONCUR_UPDATABLE` with qualifying query | `UPDATE ... WHERE id = ?` via `PreparedStatement` |
| Continue iterating after `commit()` | `HOLD_CURSORS_OVER_COMMIT` | Read everything before commit, save checkpoint, then re-query |
| Ensure data stays unchanged during an audit flow | Choose isolation/locking per business rules | Do not rely on `SCROLL_INSENSITIVE` alone |

Crucial rule: **choosing a fallback must preserve business semantics**. For example, replacing `SCROLL_SENSITIVE` with `SCROLL_INSENSITIVE` while still promising the UI sees live updates breaks the contract. Switch the read flow to re-querying and inform the caller if observing live changes is mandatory.

## 13. Performance and Impact of Cursor Types

No single ResultSet type is always best. Trade-offs depend on data volume, network speed, concurrency level, and driver.

| Choice | Potential Benefit | Cost / Risk |
| --- | --- | --- |
| `TYPE_FORWARD_ONLY` | Suited for sequential processing, easy to stream | Cannot portably scroll backward |
| `TYPE_SCROLL_INSENSITIVE` | Easy to re-read rows, `absolute()`, `last()` | May buffer lots of data or require a server cursor |
| `TYPE_SCROLL_SENSITIVE` | May reflect some out-of-transaction changes | Varying support levels, hard to predict consistently |
| `CONCUR_UPDATABLE` | Edits rows via ResultSet API | Restrictions on queries, privileges, locks, concurrency, and portability |
| `HOLD_CURSORS_OVER_COMMIT` | Continue reading across commits | Holds resources, may materialize/buffer |
| Large fetch size | May reduce round trips | May increase memory consumption |

For large batch imports/exports, generally start with `TYPE_FORWARD_ONLY + CONCUR_READ_ONLY`, using separate SQL `UPDATE`/batching when writes are needed. Do not switch to scrollable just to count rows with `last(); getRow()`: that can force the driver to load the entire result set. If a total count is needed, design an appropriate `SELECT COUNT(*)` or dedicated metadata/statistics, keeping counting cost and consistency in mind.

In long transactions, holdable cursors can hold connections too long and exhaust the pool, affecting unrelated requests. Close `ResultSet`, statements, and connections early with `try-with-resources`, tune timeouts/fetch sizes to the driver, and observe real performance.

## 14. Common Misconceptions

| Misconception | Correction |
| --- | --- |
| "In newer JDBC versions, all ResultSets are scrollable" | Query `supportsResultSetType`, check `getType()` and the actual driver |
| "If the driver supports scrollable, it also allows updates" | Query the exact pair `supportsResultSetConcurrency(type, concurrency)` |
| "Having requested `CONCUR_UPDATABLE`, every `SELECT` is updatable" | Query structure, keys, privileges, and actual cursor support still govern |
| "`TYPE_SCROLL_SENSITIVE` means high transaction isolation" | Type and isolation are two different concepts |
| "`HOLD_CURSORS_OVER_COMMIT` keeps ResultSet alive after `rollback()` or `close()`" | Holdability applies to `commit()`; once connection closes, resources are invalid |
| "Supported holdability means using it costs no resources" | The driver may buffer/materialize or hold server cursors |
| "`DatabaseMetaData.getResultSetHoldability()` is the state of every open cursor" | Check `Connection.getHoldability()` and `ResultSet.getHoldability()` separately |
| "`ResultSetMetaData.isWritable` suffices to allow row updates" | Must check concurrency, query shape, and actual `updateRow()` |
| "If the driver downgrades, the code runs just as originally requested" | Inspect actual configuration and `SQLWarning` |
| "You can scroll a ResultSet to paginate millions of rows" | Use SQL pagination to bound memory usage |
| "Replacing holdability with `setAutoCommit(true)` solves it" | Transactions and cursors have separate lifecycles; consider implicit commits |

## 15. Testing Against a Real DB and Driver

`DatabaseMetaData` tells you what capability is **advertised**. Only integration tests prove a `type/concurrency/holdability` combination works with the exact queries, privileges, isolation levels, and driver version your application uses.

### Test Matrix to Include

| Test Case | What to Verify |
| --- | --- |
| Iterate `TYPE_FORWARD_ONLY` | `next()` reads each row accurately without requiring scroll APIs |
| Request `TYPE_SCROLL_INSENSITIVE` | If supported by metadata, check `rs.getType()`, `absolute()`, `previous()`, `beforeFirst()` |
| Request `TYPE_SCROLL_SENSITIVE` | Test actual visible changes per query/isolation; do not infer from name |
| Request `CONCUR_UPDATABLE` | `rs.getConcurrency()` and `updateRow()` succeed on a qualifying table |
| `SELECT` with `JOIN` or aggregation | Do not assume updatable even if metadata reports support for this type |
| `SELECT` privilege present, `UPDATE` absent | Reading succeeds while update fails cleanly |
| `CLOSE_CURSORS_AT_COMMIT` | After `commit()`, cursor cannot continue per contract |
| `HOLD_CURSORS_OVER_COMMIT` | If supported, reading continues after `commit()` on open connection |
| `rollback()` while cursor is open | Determine actual behavior; do not infer from the two holdability constants |
| Driver downgrades type/concurrency | Code detects actual configuration and picks fallback |
| Connection acquired from pool in new request | Default holdability and state are set per policy |
| Large result set | Observe fetch size, memory, locks, and connection hold time |

Tests should use the same JDK version, JDBC driver, DB server, connection mode, and pool settings as production. When upgrading drivers, re-run these test cases because a generally supported feature may change implementation.

### Holdability Behavior Test

On a connection that genuinely supports `HOLD_CURSORS_OVER_COMMIT`:

1. Disable `autoCommit`, prepare a `PreparedStatement` with the desired holdability, open a `ResultSet`, and read a few rows.
2. Verify `rs.getHoldability()` returns `HOLD_CURSORS_OVER_COMMIT`.
3. Call `commit()` on **that exact connection**, then try `rs.next()` on the still-open result.
4. Repeat with `CLOSE_CURSORS_AT_COMMIT` to compare; record driver exceptions/behavior.
5. Close result, statement, and connection; also test rollback/close error paths and pool connection reuse.

Do not test by calling `commit()` on a different connection: the transaction, holdability, and cursor under test are all bound to the connection that created the ResultSet.

## 16. Practice Exercises

**Exercise 1 — Capability matrix.** Write a program using `DatabaseMetaData` to print support for the three ResultSet types, two concurrency modes, two holdability modes, and the connection default. Run against two JDBC drivers and explain the differences.

**Exercise 2 — Feature degradation.** A data viewer wants `TYPE_SCROLL_INSENSITIVE`, but the driver provides only `TYPE_FORWARD_ONLY`. Design a "next page / previous page" feature using SQL pagination without relying on `absolute()`.

**Exercise 3 — Updatable result set.** Create a table with a primary key, write `SELECT id, display_name ...` with `CONCUR_UPDATABLE`, and try `updateString()` + `updateRow()`. If the driver does not support it, replace with a parameterized `UPDATE ... WHERE id = ?`. Explain why `isWritable()` is insufficient to conclude updatability.

**Exercise 4 — COMMIT while still iterating.** A report exporter must commit another transaction while iterating a result set. Choose between `HOLD_CURSORS_OVER_COMMIT` versus re-querying by key/checkpoint. Compare portability, locks, memory, and risks of reading modified data.

**Exercise 5 — Metadata mismatch with reality.** `supportsResultSetConcurrency(TYPE_SCROLL_INSENSITIVE, CONCUR_UPDATABLE)` returns `true`, yet a `SELECT` with a `JOIN` produces a read-only result set. Explain why this is not a contradiction, how to detect it, and how to fix the update flow.

## 17. Checklist Before Shipping ResultSet Features

- [ ] Identified exact requirement: forward-only, backward scrolling, cursor-based updates, or holding cursor past commit?
- [ ] Checked `supportsResultSetType(type)` and `supportsResultSetConcurrency(type, concurrency)` for the exact combination?
- [ ] Checked `supportsResultSetHoldability(holdability)` and default/current values via metadata and connection?
- [ ] Verified `ResultSet.getType()`, `getConcurrency()`, and `getHoldability()` after execution?
- [ ] Inspected `SQLWarning` if the driver adjusted the request, without assuming metadata guarantees every query?
- [ ] If updatable is needed, verified SQL shape, keys, privileges, transaction, and tested `updateRow()` on a real DB?
- [ ] Provided a clear fallback, such as `PreparedStatement UPDATE`, SQL pagination, or opening a new query after commit?
- [ ] Avoided confusing scroll sensitivity with transaction isolation, or holdability with keeping cursors past rollback/close?
- [ ] Managed ResultSet/Statement/Connection lifecycles and restored state when using a connection pool?
- [ ] Tested behavior and performance with production-like driver, DB, isolation level, and sufficiently large datasets?

In **JDBC**, `DatabaseMetaData` is the starting point to **discover** ResultSet capabilities; `ResultSet` and behavioral tests are where you **confirm** those capabilities for a specific query. By clearly separating type, concurrency, and holdability, checking before requesting, verifying after creation, and proactively designing fallbacks, applications avoid unsupported cursor errors, invalid updates, and failures when committing mid-read.
