# Requesting Type and Concurrency When Creating a Statement in JDBC

When querying data with JDBC, many examples use `connection.createStatement()` or `connection.prepareStatement(sql)` and then iterate over the `ResultSet` with `next()`. That approach fits most queries. However, some applications need to **move the cursor back to a previous row, jump to an arbitrary row**, or **update rows directly through the `ResultSet`**. JDBC lets you *request* those capabilities when creating a `Statement` or `PreparedStatement`.

Two key parameters are **result-set type** (cursor movement capability and sensitivity) and **result-set concurrency** (ability to read or update rows through the `ResultSet`). Not every driver or every SQL statement supports every combination. Therefore, the application must check driver capabilities, inspect the properties of the actual `ResultSet`, and handle unsupported cases.

This lesson belongs to the **Advanced ResultSets** chapter of the JDBC module. We will progress from standard JDBC constants to Java examples using `DataSource`, `Statement`, `PreparedStatement`, `ResultSet`, metadata checks, transaction management, and practical limitations when choosing type/concurrency.

## 1. What Do Type and Concurrency Control?

Think of a `ResultSet` as a cursor positioned within a query's result set. There are two distinct questions:

- **Type:** In which directions can it move, and how can the result reflect changes in the underlying data?
- **Concurrency:** Only read rows, or also allow using `ResultSet` update methods to modify data?

These two dimensions are independent in the API: a `ResultSet` can allow scrolling while being read-only, or be updatable even when moving only forward, if the driver and query support it.

```text
                         CONCURRENCY
                     READ_ONLY    UPDATABLE
                    +-----------+-----------+
 TYPE_FORWARD_ONLY  | read      | read/     |
                    | forward   | update    |
                    +-----------+-----------+
 TYPE_SCROLL_       | scroll,   | scroll,   |
 INSENSITIVE        | read-only | updatable |
                    +-----------+-----------+
 TYPE_SCROLL_       | scroll,   | scroll,   |
 SENSITIVE          | sensitive | sensitive,|
                    | to changes| updatable |
                    +-----------+-----------+

Every cell must be supported by the specific driver and SQL statement.
```

**"Concurrency" here does not mean the number of Java threads sharing a `Statement` or `Connection`.** The constants `CONCUR_READ_ONLY` and `CONCUR_UPDATABLE` describe the ability to update data through a `ResultSet`, not thread safety when multiple threads use a JDBC object concurrently. Transaction isolation and locking are also separate concerns.

## 2. `ResultSet` Type Values

JDBC defines three basic type values:

| Constant | Cursor movement | Meaning regarding external data changes |
|---|---|---|
| `ResultSet.TYPE_FORWARD_ONLY` | Moves forward, primarily with `next()` | Does not promise scrollability or a fixed snapshot of the data |
| `ResultSet.TYPE_SCROLL_INSENSITIVE` | Forward/backward, jump to positions when supported | Generally does not reflect changes from other transactions occurring after the result set is created |
| `ResultSet.TYPE_SCROLL_SENSITIVE` | Forward/backward, jump to positions when supported | Can reflect data changes while the result set remains open; actual extent depends on driver/DBMS |

### 2.1. `TYPE_FORWARD_ONLY`

This is usually the default type in introductory JDBC examples. The cursor initially sits **before the first row**, then calling `rs.next()` advances it to the next row:

```java
try (Statement statement = connection.createStatement();
     ResultSet rs = statement.executeQuery(
             "SELECT id, name FROM customers")) {

    while (rs.next()) {
        long id = rs.getLong("id");
        String name = rs.getString("name");
        System.out.println(id + " - " + name);
    }
}
```

A forward-only result set does not promise support for `previous()`, `absolute(...)`, `first()`, or `last()`. Do not call them and rely on driver-specific behavior if your application needs to be portable.

### 2.2. `TYPE_SCROLL_INSENSITIVE`

The application can move back and forth within the result set:

```java
Statement statement = connection.createStatement(
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY);
```

In a truly scrollable `ResultSet`:

- `next()`: move to the next row.
- `previous()`: move to the previous row.
- `first()` and `last()`: move to the first/last row.
- `absolute(n)`: move to the `n`-th row, 1-based; negative numbers count from the end.
- `relative(n)`: move relative to the current position.
- `beforeFirst()` and `afterLast()`: position outside the result rows.
- `getRow()`: return the current row position per API rules.

"Insensitive" refers to observing changes in the underlying data source while the result set is open, **not a guarantee of full transaction snapshot isolation**. Seeing changes made by the result set itself also depends on the driver and update mode.

### 2.3. `TYPE_SCROLL_SENSITIVE`

If supported, the cursor is both scrollable and capable of recognizing changes in the underlying data after the result set is created. However, you cannot assume that every `UPDATE`, `DELETE`, or `INSERT` from another connection will immediately appear in the `ResultSet`; change visibility is affected by:

- The DBMS, JDBC driver, and cursor implementation.
- The transaction isolation level and when the other transaction commits.
- How the driver fetches/caches rows.
- The specific query and row-identification capability.

Many drivers do not support `TYPE_SCROLL_SENSITIVE` or support it only under certain conditions. Do not choose this type merely because you want "data to auto-update in real time"; if business logic requires the latest data, design an appropriate re-query strategy and transaction boundaries.

## 3. Two `ResultSet` Concurrency Values

| Constant | What can you do? | Limitations |
|---|---|---|
| `ResultSet.CONCUR_READ_ONLY` | Iterate and read columns with `getXxx(...)` | Cannot use `ResultSet` row-update methods |
| `ResultSet.CONCUR_UPDATABLE` | Can call `updateXxx(...)`, `updateRow()`, and related operations depending on driver/query capability | Does not guarantee a specific query is updatable or prevent concurrent conflicts |

A `ResultSet` requested with `CONCUR_UPDATABLE` typically must come from a query **simple enough for the driver to identify the source row**, for example:

```sql
SELECT id, status
FROM inventory_items
WHERE id = ?
```

Queries with JOIN, GROUP BY, aggregates such as `COUNT(*)`, `DISTINCT`, UNION, or queries without a clear identifying key are often not updatable depending on the driver. Even a single-table query may not be updatable if the driver lacks the feature or other conditions are not met.

Do not equate `CONCUR_UPDATABLE` with `TRANSACTION_SERIALIZABLE`. Concurrency only enables **updating through the `ResultSet` API**; isolation controls read/write anomalies between transactions.

## 4. Requesting Type and Concurrency When Creating a `Statement`

`Connection` provides overloads:

```java
// Default is typically forward-only, read-only:
Statement basic = connection.createStatement();

// Request a scrollable, read-only result set:
Statement scrollable = connection.createStatement(
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY);

// Request a scrollable and updatable result set:
Statement updatable = connection.createStatement(
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_UPDATABLE);
```

These objects must be closed, so in complete code use `try-with-resources` instead of creating three statements and leaving them open as in the snippet above.

Note: calling `createStatement(type, concurrency)` is a **request at statement creation time**. It does not mean every query executed through that statement is guaranteed to produce a result set of the exact requested type. The driver may not support the combination or may be unable to produce an updatable result set for a particular SQL statement.

### 4.1. Complete Example: Creating a Scrollable Result Set

Sample schema:

```sql
CREATE TABLE customers (
    id   BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

INSERT INTO customers (id, name) VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi');
```

Java example:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.Statement;

public final class ScrollableCustomers {
    private ScrollableCustomers() {}

    public static void printFirstAndLast(DataSource dataSource)
            throws SQLException {

        String sql = "SELECT id, name FROM customers ORDER BY id";

        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement(
                     ResultSet.TYPE_SCROLL_INSENSITIVE,
                     ResultSet.CONCUR_READ_ONLY);
             ResultSet rs = statement.executeQuery(sql)) {

            if (rs.getType() == ResultSet.TYPE_FORWARD_ONLY) {
                throw new SQLFeatureNotSupportedException(
                        "Driver did not provide a scrollable ResultSet");
            }

            if (rs.first()) {
                System.out.println("First: " + rs.getString("name"));
            }
            if (rs.last()) {
                System.out.println("Last: " + rs.getString("name"));
            }

            if (rs.absolute(2)) {
                System.out.println("Row 2: " + rs.getString("name"));
            }
        }
    }
}
```

With the three sample rows, the output is `An`, `Chi`, and `Binh` respectively. The code uses `ORDER BY id` so the results have a stable order; without `ORDER BY`, "first row" and "second row" have no guaranteed business order.

`rs.first()` and `rs.last()` return `false` if there is no row to move to. `rs.absolute(2)` returns `false` when there is no second row. After the cursor moves off a valid row, do not call `rs.getXxx(...)` as if it were still positioned on a row.

### 4.2. Do Not Scroll Just to Process Sequentially

If you only need to output the list in order:

```java
try (Statement statement = connection.createStatement();
     ResultSet rs = statement.executeQuery(
             "SELECT id, name FROM customers ORDER BY id")) {

    while (rs.next()) {
        System.out.println(rs.getLong("id")
                + ": " + rs.getString("name"));
    }
}
```

`TYPE_FORWARD_ONLY` and `CONCUR_READ_ONLY` are usually simpler. Depending on the driver and configuration, supporting scrolling may require buffering data or using more resource-intensive cursors. Do not request a feature just because you "might need it."

## 5. `PreparedStatement` and `CallableStatement` Also Have Overloads

When SQL has parameters, you should still use `PreparedStatement`; you can request type and concurrency right when preparing:

```java
String sql = "SELECT id, name FROM customers WHERE id >= ? ORDER BY id";

try (PreparedStatement ps = connection.prepareStatement(
        sql,
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY)) {

    ps.setLong(1, 2L);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.getType() == ResultSet.TYPE_FORWARD_ONLY) {
            throw new SQLFeatureNotSupportedException(
                    "Cursor movement not supported");
        }

        if (rs.first()) {
            System.out.println(rs.getString("name"));
        }
    }
}
```

This snippet lives inside a method with an open `Connection connection` and the necessary `java.sql.*` imports. The `?` placeholder is still bound via `setLong` to avoid concatenating input data into SQL.

Similarly, JDBC provides the overload:

```java
CallableStatement call = connection.prepareCall(
        "{call find_customers(?)}",
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY);
```

With stored procedures, actual capabilities also depend on how the routine returns result sets (direct results vs. OUT cursors) and the driver. Do not assume that requesting type/concurrency on `CallableStatement` necessarily enforces those attributes on **every cursor returned through an OUT parameter**.

## 6. Checking Driver Capabilities with `DatabaseMetaData`

Before requesting an advanced result set type, you can query the driver/database via `DatabaseMetaData`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ResultSetSupport {
    private ResultSetSupport() {}

    public static void printCapabilities(DataSource dataSource)
            throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            int[] types = {
                ResultSet.TYPE_FORWARD_ONLY,
                ResultSet.TYPE_SCROLL_INSENSITIVE,
                ResultSet.TYPE_SCROLL_SENSITIVE
            };

            int[] concurrencies = {
                ResultSet.CONCUR_READ_ONLY,
                ResultSet.CONCUR_UPDATABLE
            };

            for (int type : types) {
                System.out.println("Type " + type + " supported = "
                        + meta.supportsResultSetType(type));

                for (int concurrency : concurrencies) {
                    boolean supported = meta.supportsResultSetConcurrency(
                            type, concurrency);

                    System.out.println("  concurrency "
                            + concurrency + " supported = " + supported);
                }
            }
        }
    }
}
```

The two most important checks:

- `supportsResultSetType(type)`: does the DBMS/driver support that result set type in general?
- `supportsResultSetConcurrency(type, concurrency)`: is the combination of type and concurrency supported in general?

**Metadata confirms a general capability, not a guarantee that every SELECT statement is updatable.** Depending on the SQL structure, DBMS, and driver rules, a specific query can still be rejected or have its concurrency downgraded to `CONCUR_READ_ONLY`.

If `supportsResultSetType(...)` returns `false`, you should not proceed expecting that cursor type to work as desired. If it returns `true`, you still need to check the created result set.

## 7. Checking Actual Type/Concurrency After `executeQuery()`

You can inspect properties at two levels:

```java
int requestedType = ResultSet.TYPE_SCROLL_INSENSITIVE;
int requestedConcurrency = ResultSet.CONCUR_UPDATABLE;

try (Statement statement = connection.createStatement(
        requestedType, requestedConcurrency);
     ResultSet rs = statement.executeQuery(
             "SELECT id, status FROM inventory_items")) {

    System.out.println("Statement type: "
            + statement.getResultSetType());
    System.out.println("Statement concurrency: "
            + statement.getResultSetConcurrency());

    System.out.println("Actual ResultSet type: " + rs.getType());
    System.out.println("Actual ResultSet concurrency: "
            + rs.getConcurrency());
}
```

`Statement.getResultSetType()` and `getResultSetConcurrency()` indicate the properties associated with the statement according to the driver; `ResultSet.getType()` and `getConcurrency()` describe the actual returned result object itself. **When you rely on the behavior of a specific result set, check the actual `ResultSet`**.

If you need scrolling and the result is only `TYPE_FORWARD_ONLY`, you must have a fallback plan: read forward and store data into a Java list, change the business flow, paginate with a new query, or report that the feature is unsupported. If you need updates and the result is `CONCUR_READ_ONLY`, use a `PreparedStatement` with `UPDATE ... WHERE ...` or report unsupported, rather than calling `updateRow()` and ignoring errors.

### 7.1. SQLWarning and Feature Downgrade

When a driver cannot fulfill the requested type/concurrency, its behavior may be to **return a weaker capability accompanied by a warning** or **throw `SQLException`/`SQLFeatureNotSupportedException`**, depending on the API, driver, and situation.

```java
import java.sql.SQLWarning;

for (SQLWarning warning = statement.getWarnings();
     warning != null;
     warning = warning.getNextWarning()) {

    System.err.println("JDBC warning: SQLState="
            + warning.getSQLState()
            + ", message=" + warning.getMessage());
}
```

This code runs within a scope that has an open `Statement statement`. For diagnostics, you can also check `Connection.getWarnings()` or warnings on `ResultSet` if the driver provides them. However, **do not rely solely on warnings** to determine actual capabilities: some drivers do not emit clear warnings; verify with `rs.getType()` and `rs.getConcurrency()`.

## 8. Updating Rows via `CONCUR_UPDATABLE`

For an updatable result set, the workflow is:

1. Query columns/rows that the driver can map back to the source table.
2. Ensure `rs.getConcurrency() == CONCUR_UPDATABLE`.
3. Move the cursor to the desired row.
4. Use `rs.updateXxx(column, value)` to set updated values in the current row's update buffer.
5. Call `rs.updateRow()` to request applying the changes to that row.
6. Manage `commit()`/`rollback()` if this is part of a business transaction.

`updateString(...)` **does not automatically mean a SQL UPDATE has been applied**. You must call `updateRow()` to write the pending updates for the current row.

### 8.1. Complete Example: Changing a Record's Status

Suppose there is a table:

```sql
CREATE TABLE inventory_items (
    id     BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL
);

INSERT INTO inventory_items (id, status)
VALUES (7, 'NEW'), (8, 'NEW');
```

This Java example uses `PreparedStatement` to pass the ID while requesting an updatable result set. Because some drivers only support updatable cursors for certain single-table SELECT forms, the code checks the actual capability and throws a clear error when unsupported.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;

public final class UpdatableResultSetDemo {
    private UpdatableResultSetDemo() {}

    public static void changeStatus(
            DataSource source, long itemId, String newStatus)
            throws SQLException {

        if (newStatus == null || newStatus.isBlank()) {
            throw new IllegalArgumentException("Invalid status");
        }

        String sql =
                "SELECT id, status FROM inventory_items WHERE id = ?";

        try (Connection connection = source.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement ps = connection.prepareStatement(
                        sql,
                        ResultSet.TYPE_FORWARD_ONLY,
                        ResultSet.CONCUR_UPDATABLE)) {

                    ps.setLong(1, itemId);

                    try (ResultSet rs = ps.executeQuery()) {
                        if (rs.getConcurrency()
                                != ResultSet.CONCUR_UPDATABLE) {
                            throw new SQLFeatureNotSupportedException(
                                    "Query did not provide an updatable ResultSet");
                        }

                        if (!rs.next()) {
                            throw new SQLException(
                                    "Record not found id=" + itemId);
                        }

                        rs.updateString("status", newStatus);
                        rs.updateRow();
                    }
                }

                connection.commit();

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

Invocation:

```java
UpdatableResultSetDemo.changeStatus(dataSource, 7L, "ACTIVE");
```

If the driver supports this query form and the update succeeds, the `status` of row ID 7 is `ACTIVE` after commit. If updatable result sets are not supported, the error must be handled according to application policy.

**For typical CRUD, a parameterized SQL `UPDATE` remains the simpler and more controllable choice.** In particular, if you need an update condition based on a record version or prior status, `PreparedStatement.executeUpdate()` lets you express those constraints transparently.

### 8.2. Other Updatable Operations

Depending on the driver and query, other methods include:

| Method | Purpose | Notes |
|---|---|---|
| `updateXxx(...)` | Assign a column value on the current row to prepare an update | Does not mean the database has been updated yet |
| `updateRow()` | Apply pending changes on the current row | May throw `SQLException` if invalid/unsupported |
| `cancelRowUpdates()` | Cancel pending changes on the current row before `updateRow()` | Does not roll back updates already applied |
| `moveToInsertRow()`, `insertRow()` | Prepare and insert a row via the result set | Applies only where the result set and driver allow it |
| `deleteRow()` | Delete the current row via the result set | May be restricted by the driver and locks/constraints |
| `refreshRow()` | Request refreshing the current row's values | Not guaranteed identical across all DBMS/isolation levels |
| `rowUpdated()`, `rowDeleted()`, `rowInserted()` | Query row change status when supported | Do not assume these detection flags are supported by the driver |

**`cancelRowUpdates()` is not `Connection.rollback()`**. It only discards values not yet applied via `updateRow()` on the current row. If you need to undo SQL statements already executed but not yet committed, use rollback at the transaction scope.

## 9. Updatable Query Limitations and Concurrency Safety

Reasons a driver may refuse `CONCUR_UPDATABLE` for a query even when `DatabaseMetaData` reports support for the combination:

- A multi-table JOIN query prevents the driver from identifying a single source row to update.
- `GROUP BY`, `DISTINCT`, aggregates, or other set operations.
- Missing row key/identifier information, or not selecting enough columns required by the driver.
- Non-updatable views.
- The driver lacks `ResultSet`-based update capability, or only supports a simple SQL form.
- Database permissions do not allow the corresponding `UPDATE`/`DELETE`.

If the application needs reliable updates across multiple DBMSs, consider explicit SQL updates:

```java
String sql =
        "UPDATE inventory_items SET status = ? WHERE id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, newStatus);
    ps.setLong(2, itemId);

    int rows = ps.executeUpdate();
    if (rows != 1) {
        throw new SQLException("Did not update exactly one record");
    }
}
```

When you need to prevent **lost updates**, you can use a `version` column with `WHERE id = ? AND version = ?` while incrementing the version in a single `UPDATE` statement. `CONCUR_UPDATABLE` concurrency by itself **does not replace** optimistic locking, transaction isolation levels, or conflict resolution strategies.

Some DBMSs/drivers may take locks on rows while creating or updating a cursor; lock types and lock durations are not guaranteed to be consistent from the two type/concurrency constants alone. To control transactions and lock contention, you must understand how the driver executes and how your DBMS isolation is configured.

## 10. Type, Concurrency, and Holdability Are Three Separate Attributes

In addition to this lesson's two parameters, JDBC has **holdability**, which determines whether a cursor is kept or closed across a commit:

| Attribute | Example constant | What does it decide? |
|---|---|---|
| Type | `TYPE_SCROLL_INSENSITIVE` | Whether the cursor can move and how much it sees data changes |
| Concurrency | `CONCUR_READ_ONLY` | Read-only or updatable through the result set |
| Holdability | `HOLD_CURSORS_OVER_COMMIT` or `CLOSE_CURSORS_AT_COMMIT` | Whether the cursor is held or closed on commit per driver/DBMS capability |

JDBC supports a three-argument overload:

```java
Statement statement = connection.createStatement(
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY,
        ResultSet.CLOSE_CURSORS_AT_COMMIT);
```

You can check:

```java
DatabaseMetaData meta = connection.getMetaData();

boolean holdSupported = meta.supportsResultSetHoldability(
        ResultSet.CLOSE_CURSORS_AT_COMMIT);

int connectionHoldability = connection.getHoldability();
```

Holdability does not determine whether a result set is updatable or scrollable. On some DBMSs/drivers, server-side cursors may be bound to a transaction, so holdability parameters must be tested in practice; they are not a substitute for proper connection and transaction management.

For most data-reading code, you should **close `ResultSet` and `Statement` before committing or closing the connection** if you do not need to keep the cursor across transaction boundaries. Do not leave a result set open for a long time just because the driver claims to support holdability.

## 11. Performance and Resource Impact

Choosing type/concurrency can affect resources and how the driver transfers data, but **there is no universal rule** that every scrollable result set is slow or every forward-only result set streams on the server.

| Need | Usually suitable choice | What to verify |
|---|---|---|
| Sequential reading of many rows | `TYPE_FORWARD_ONLY` + `CONCUR_READ_ONLY` | Fetch mechanism, memory, transaction, `setFetchSize(...)` |
| Displaying a few small pages and moving back/forth | `TYPE_SCROLL_INSENSITIVE` + `CONCUR_READ_ONLY` if supported | Whether the driver loads data into memory, whether data changes while open |
| Detecting changes from other transactions in an open result set | `TYPE_SCROLL_SENSITIVE` if genuinely supported | Visibility metadata, isolation, and concurrency testing |
| Updating rows via cursor | `CONCUR_UPDATABLE` if the query is updatable | SQL shape, identifying key, locking, transaction, update permissions |
| Paginating large datasets | `PreparedStatement` with DBMS-appropriate pagination | Stable ordering, indexes, and offset/keyset cost |

Note on `Statement.setFetchSize(int)`: this is generally a **hint** for how many rows the driver should fetch at a time, not a hard limit on the number of rows in the `ResultSet`, and it does not turn a forward-only result set into a streaming cursor across every driver. Some drivers only apply batch fetching when auto-commit, transactions, and driver-specific options meet their requirements.

If the goal is to display page 10 of a multi-million-row table, do not automatically load an entire scrollable result set into memory and call `absolute(...)`. Database-side pagination with `ORDER BY` and offset/keyset techniques is usually more appropriate.

## 12. Driver Warnings and Explicit Fallback

Applications should distinguish three outcomes when requesting advanced capabilities:

1. **The driver fulfills the exact request:** the actual result set has the matching type/concurrency.
2. **The driver returns a result set with lower capability:** possibly accompanied by an `SQLWarning`; the application must choose an explicit fallback.
3. **The driver reports unsupported:** `SQLException` or `SQLFeatureNotSupportedException`; the code handles it per business requirements.

Decision pattern:

```java
int requestedType = ResultSet.TYPE_SCROLL_INSENSITIVE;
int requestedConcurrency = ResultSet.CONCUR_READ_ONLY;

DatabaseMetaData meta = connection.getMetaData();

if (!meta.supportsResultSetType(requestedType)
        || !meta.supportsResultSetConcurrency(
                requestedType, requestedConcurrency)) {

    // Application strategy: fall back to read-forward or fail.
    throw new SQLFeatureNotSupportedException(
            "Driver does not support the requested result set");
}
```

When falling back to forward-only reading, **create a new statement with the chosen capability**, because an already open `ResultSet` object cannot "change type in place" by altering parameters after `executeQuery()`.

Do not treat `TYPE_SCROLL_INSENSITIVE` as a reliable business cache when data consistency is required. Caching with TTL, refresh strategies, and isolation must be designed separately according to requirements.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `rs.previous()` on `TYPE_FORWARD_ONLY` | `SQLException` or non-working feature | Request scrollable and check `rs.getType()` |
| Using `rs.absolute(n)` without `ORDER BY` | "Nth row" is unstable by business semantics | Use explicit SQL ordering |
| Trusting `supportsResultSetConcurrency(...)` alone without checking the result set | A specific query may still be read-only | Check `rs.getConcurrency()` after execution |
| Assuming `CONCUR_UPDATABLE` prevents lost updates | Concurrent update conflicts may go unresolved | Use isolation/locking, optimistic version, and proper UPDATE conditions |
| Thinking `updateString(...)` already wrote a SQL UPDATE | Changes are not yet applied through the cursor | Call `updateRow()` and then commit if needed |
| Using `cancelRowUpdates()` to undo an executed UPDATE | Uncommitted data remains modified | Use `Connection.rollback()` at the transaction scope |
| Requesting scroll-sensitive for real-time synchronization | Driver/DBMS may not reflect all changes | Re-query or design an appropriate synchronization mechanism |
| Creating a scrollable cursor for millions of rows | Memory and resource usage can spike sharply | Prefer forward-only or pagination |
| Confusing concurrency with thread safety | Improper sharing of JDBC objects across multiple threads | Manage connection/statement within proper usage scopes |
| Assuming `createStatement(...)` succeeding without error guarantees an updatable result set | Driver may downgrade or query may be unsuitable | Inspect `rs.getType()` and `rs.getConcurrency()` |
| Leaving `ResultSet` open after closing connection | Cannot continue reading, resource leaks | Use `try-with-resources` and map data in scope |
| Calling `setAutoCommit(true)` to clean up a transaction before rolling back | May commit an active transaction | End the transaction explicitly before changing settings |

## 14. Practice Exercises and Integration Testing

You can use the `customers` and `inventory_items` tables from earlier sections and run against your application's actual DBMS/driver.

**Exercise 1 — Verify defaults.** Create a `Statement` with `createStatement()`, run a SELECT, and print `rs.getType()` and `rs.getConcurrency()`. Do not assume every driver has the same defaults without testing the version in use.

**Exercise 2 — Move the cursor.** Request `TYPE_SCROLL_INSENSITIVE`, `CONCUR_READ_ONLY`; run `SELECT ... ORDER BY id`, test `first()`, `last()`, `absolute(2)`, `previous()`, and `beforeFirst()`. Test with both 0-row and 1-row sets.

**Exercise 3 — Unsupported driver behavior.** Inspect `supportsResultSetType(TYPE_SCROLL_SENSITIVE)` and `supportsResultSetConcurrency(TYPE_SCROLL_SENSITIVE, CONCUR_UPDATABLE)`. If unsupported, verify that the application reports a clear error or switches to another processing path.

**Exercise 4 — Updating via `ResultSet`.** Use `CONCUR_UPDATABLE` on a single-table query. After `updateString(...)` and `updateRow()`, commit and then open a new connection to verify the state. Repeat with rollback to ensure uncommitted updates are discarded.

**Exercise 5 — Non-updatable query.** Use a JOIN or aggregate query, request `CONCUR_UPDATABLE`, and observe whether you get `SQLException`, warnings, or a `CONCUR_READ_ONLY` result. Document which behavior the driver exhibits without writing tests that assume all DBMSs react identically.

**Exercise 6 — Two concurrent transactions.** Hold a `TYPE_SCROLL_SENSITIVE` (if supported) on connection A, update a row from connection B, and commit. Observe whether A sees the new value at the chosen isolation level. Compare with `TYPE_SCROLL_INSENSITIVE`. This is a **platform-dependent** test, not a universal required outcome.

**Exercise 7 — Resource cost.** Measure result-set creation time, memory, and scan duration for 100, 10,000, and 100,000 rows across forward-only, scrollable, and SQL pagination. Check whether `setFetchSize(...)` changes behavior on the driver in use.

**Exercise 8 — Resource management.** Confirm that `ResultSet`, `Statement`, and `Connection` are closed both when code succeeds and when it throws an exception. If using a connection pool, verify no connection is held open long due to forgetting to close a cursor.

In your test report, record the **DBMS**, **driver/version**, **SQL**, **requested type/concurrency**, **actual type/concurrency**, **SQLWarning**, **isolation**, **holdability**, and observed results. An example that works on H2 or a test database does not guarantee identical behavior on the production driver.

## Key Takeaways

- **Type** determines cursor movement capability and sensitivity to changes in the `ResultSet`: `TYPE_FORWARD_ONLY`, `TYPE_SCROLL_INSENSITIVE`, `TYPE_SCROLL_SENSITIVE`.
- **Concurrency** determines updatability through the `ResultSet`: `CONCUR_READ_ONLY` or `CONCUR_UPDATABLE`.
- Request type/concurrency right when calling **`Connection.createStatement(type, concurrency)`** or the corresponding overloads of `prepareStatement`/`prepareCall`.
- **Check `DatabaseMetaData` beforehand, and check `rs.getType()` and `rs.getConcurrency()` afterward**: the driver and specific query may not satisfy the requested combination.
- Updating via cursor requires `updateXxx(...)` followed by `updateRow()`; transactions still require properly scoped `commit()`/`rollback()`.
- **Holdability**, **transaction isolation**, **locking**, and **thread safety** are separate concepts from type/concurrency.
- The **forward-only, read-only** default is usually appropriate for sequential reading. Only choose advanced features when the business requirement demands them and driver support is verified.

Understanding these two parameters helps JDBC applications use advanced `ResultSet` features properly, avoid false assumptions about driver capabilities, and keep data access and updates clean with respect to resources and transactions.
