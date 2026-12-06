# Verifying Requested vs. Actual Granted Configuration in JDBC

When needing a `ResultSet` that can scroll across rows, update directly, or stay open after `commit()`, JDBC developers usually pass extra parameters to `Connection.createStatement(...)` or `Connection.prepareStatement(...)`. However, **requested configuration does not equal the actual capabilities of the returned `ResultSet`**: the JDBC driver, database management system (DBMS), SQL statement, and transaction state can all affect the outcome.

For instance, an application requests `TYPE_SCROLL_INSENSITIVE` and `CONCUR_UPDATABLE`, yet a `SELECT` query with a `JOIN` causes the driver to grant only a **read-only** result set. If the program trusts the passed arguments blindly without checking `rs.getConcurrency()`, errors may only surface when calling `updateRow()` later in business logic.

This lesson belongs to the **Advanced ResultSets** chapter of the JDBC module. The objective is knowing how to **request → check capability → compare granted configuration → handle differences** using standard APIs: `DataSource`, `Connection`, `DatabaseMetaData`, `Statement`, `PreparedStatement`, `CallableStatement`, and `ResultSet`.

## 1. Three Layers of Information to Distinguish

When creating an advanced result set, there are three separate sources of information:

1. **Application request:** constants passed into `createStatement(...)`, `prepareStatement(...)`, or `prepareCall(...)`.
2. **Advertised capability:** `DatabaseMetaData.supportsResultSetType(...)`, `supportsResultSetConcurrency(...)`, and `supportsResultSetHoldability(...)`.
3. **Actual configuration:** values read from `Statement` and, most importantly, from the **`ResultSet` returned after executing the specific SQL statement**.

Comparison table:

| Attribute | Value requested by application | General check before running | Check on actual object |
|---|---|---|---|
| Type | `TYPE_FORWARD_ONLY`, `TYPE_SCROLL_INSENSITIVE`, or `TYPE_SCROLL_SENSITIVE` | `meta.supportsResultSetType(type)` | `rs.getType()` |
| Concurrency | `CONCUR_READ_ONLY` or `CONCUR_UPDATABLE` | `meta.supportsResultSetConcurrency(type, concurrency)` | `rs.getConcurrency()` |
| Holdability | `HOLD_CURSORS_OVER_COMMIT` or `CLOSE_CURSORS_AT_COMMIT` | `meta.supportsResultSetHoldability(holdability)` | `rs.getHoldability()` |
| Fetch direction | `FETCH_FORWARD`, `FETCH_REVERSE`, `FETCH_UNKNOWN` | No universal guarantee that all directions work for all types | `rs.getFetchDirection()`, test behavior when needed |
| Fetch size | **Hinted** number of rows per data-fetch batch | Execution capability decided by driver | `rs.getFetchSize()` and measure actual fetching |

Some documentation or configs refer to these broadly as *requested settings* and *effective settings*. In JDBC, no single standard object holds every granted attribute; you must inspect the **right API level** for each.

**Key principle:** `DatabaseMetaData` tells you only the **general** capabilities of the driver/DBMS. A combination advertised as supported may still be incompatible with a **specific SQL query**. The final verification is inspecting the real `ResultSet`, while handling exceptions and warnings.

## 2. What Do Type, Concurrency, and Holdability Mean?

### 2.1. Type: Movement Capability and Data Sensitivity

JDBC has three basic `ResultSet` types:

| Constant | Cursor movement | Characteristics |
|---|---|---|
| `ResultSet.TYPE_FORWARD_ONLY` | Primarily calls `next()` for one-way traversal | Does not guarantee `previous()`, `absolute()`, `first()` |
| `ResultSet.TYPE_SCROLL_INSENSITIVE` | Can move forward/backward and to specific positions | Generally does not reflect changes from other transactions after the result set is created |
| `ResultSet.TYPE_SCROLL_SENSITIVE` | Can move forward/backward | Can reflect some underlying data changes; actual extent depends on DBMS/driver/isolation |

Do not assume `TYPE_SCROLL_INSENSITIVE` is an immutable copy of data under all transaction conditions. Similarly, `TYPE_SCROLL_SENSITIVE` does not mean every change from another connection appears instantly in Java; snapshots, locks, caching, and how the driver fetches data still play a role.

### 2.2. Concurrency: Read-Only vs. Updatable Through `ResultSet`

- `ResultSet.CONCUR_READ_ONLY`: read rows; do not use `ResultSet` row-update APIs.
- `ResultSet.CONCUR_UPDATABLE`: the driver may allow `updateXxx(...)`, `updateRow()`, `insertRow()`, and `deleteRow()` on eligible result sets.

**Concurrency here is neither thread-safety** nor transaction isolation level. `CONCUR_UPDATABLE` does not prevent *lost updates* in all situations and does not replace optimistic locking or `Connection.setTransactionIsolation(...)`.

### 2.3. Holdability: Effect of `commit()` on the Cursor

Two constants:

- `ResultSet.HOLD_CURSORS_OVER_COMMIT`: requests keeping the cursor open after commit.
- `ResultSet.CLOSE_CURSORS_AT_COMMIT`: requests closing the cursor on commit.

This is separate from type/concurrency. Drivers may impose limits when combining holdability with server-side cursors, scrollability, or updatability. Even when reported as supported, the application must still test cursor lifecycle after commit under its specific conditions.

Note that **`Connection.getHoldability()` is the connection's current default**, not necessarily the property of every `ResultSet` created with an overload specifying a custom holdability parameter.

## 3. Requesting Configuration When Creating a Statement

### 3.1. `Statement`

`Connection.createStatement(...)` has overloads:

```java
// Uses driver/connection defaults:
Statement basic = connection.createStatement();

// Requests type + concurrency:
Statement scrollReadOnly = connection.createStatement(
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY);

// Requests type + concurrency + holdability:
Statement scrollUpdatable = connection.createStatement(
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_UPDATABLE,
        ResultSet.CLOSE_CURSORS_AT_COMMIT);
```

These lines illustrate API signatures only. In real applications, **close each `Statement`** with `try-with-resources`; do not copy this snippet to keep three statements open simultaneously.

### 3.2. `PreparedStatement`

When SQL has parameters, still prefer `PreparedStatement`:

```java
String sql = "SELECT id, status FROM inventory_items WHERE id >= ?";

try (PreparedStatement ps = connection.prepareStatement(
        sql,
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY,
        ResultSet.CLOSE_CURSORS_AT_COMMIT)) {

    ps.setLong(1, 10L);

    try (ResultSet rs = ps.executeQuery()) {
        // Inspect actual configuration and process data here.
    }
}
```

These configuration overloads do not sacrifice parameterization benefits. The value `10L` is passed with `setLong(...)`, never concatenated directly into the SQL string.

### 3.3. `CallableStatement`

`Connection.prepareCall(...)` also provides overloads accepting type, concurrency, and holdability:

```java
CallableStatement call = connection.prepareCall(
        "{call list_inventory(?)}",
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY,
        ResultSet.CLOSE_CURSORS_AT_COMMIT);
```

However, with stored procedures, a driver may handle *direct result sets* and *cursors returned via OUT parameters* through different mechanisms. Requesting these settings on `CallableStatement` **does not promise that every OUT REF_CURSOR** carries those exact attributes. Inspect each returned `ResultSet` individually.

## 4. Checking Support Before Creating a Statement

A useful *preflight* step is querying `DatabaseMetaData` on the **application's actual connection**:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ResultSetCapabilityCheck {
    private ResultSetCapabilityCheck() {}

    public static void printCapabilities(DataSource dataSource)
            throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            int type = ResultSet.TYPE_SCROLL_INSENSITIVE;
            int concurrency = ResultSet.CONCUR_UPDATABLE;
            int holdability = ResultSet.CLOSE_CURSORS_AT_COMMIT;

            System.out.println("Scroll type supported: "
                    + meta.supportsResultSetType(type));

            System.out.println("Type/concurrency supported: "
                    + meta.supportsResultSetConcurrency(
                            type, concurrency));

            System.out.println("Holdability supported: "
                    + meta.supportsResultSetHoldability(holdability));

            System.out.println("Connection default holdability: "
                    + connection.getHoldability());

            System.out.println("DatabaseMetaData default holdability: "
                    + meta.getResultSetHoldability());
        }
    }
}
```

Interpret the values accurately:

- `supportsResultSetType(type)`: general capability for the result set type.
- `supportsResultSetConcurrency(type, concurrency)`: general capability for the **combination**, not concurrency in isolation.
- `supportsResultSetHoldability(holdability)`: support level for the cursor-holding policy.
- `getResultSetHoldability()` on `DatabaseMetaData` and `getHoldability()` on `Connection`: **default** information, not reflecting a statement-level override request.
- Three `true` support results **do not guarantee** every three-attribute combination works for every SQL statement. Because JDBC exposes separate checks, handle cases where a specific combination is rejected at creation or execution time.

If the driver returns `false`, the application should pick another configuration or reject the feature. If the driver returns `true`, proceed to measure the **actual result**, rather than considering verification complete.

## 5. Comparing Three Levels: Request, Statement, and ResultSet

Once `createStatement(...)` or `prepareStatement(...)` succeeds, you can inspect statement properties:

- `statement.getResultSetType()`;
- `statement.getResultSetConcurrency()`;
- `statement.getResultSetHoldability()`.

After running `executeQuery()`, inspect directly on the result set:

- `rs.getType()`;
- `rs.getConcurrency()`;
- `rs.getHoldability()`.

An important point is **not to conflate these two groups of getters**. `Statement` reports the state/configuration the driver assigned to the statement; `ResultSet` describes the actual result object produced for that SQL query.

| Level | Timing | What can be concluded |
|---|---|---|
| Variables `requestedType`, `requestedConcurrency`, `requestedHoldability` | Before creating statement | What the application **wants** |
| `DatabaseMetaData` | Before execution | What the driver/DBMS **reports supporting in general** |
| `Statement.getResultSet...()` | After creating statement | What attributes the statement **currently has** per the driver |
| `ResultSet.getType()/getConcurrency()/getHoldability()` | After `executeQuery()` | What attributes the result set **was actually granted** |
| Empirical test (`previous()`, `updateRow()`, commit) | When verifying special behavior | **Actual** behavior in the SQL/isolation/driver context |

Some drivers may **downgrade** type or concurrency; others throw `SQLFeatureNotSupportedException` or `SQLException`. Never write code assuming "if statement creation succeeds, all properties match."

## 6. Complete Example: Strictly Verifying Actual Configuration

Suppose we need to **read scrollable results**, without updating rows via `ResultSet`, and want the cursor closed on commit. This feature requirement is **mandatory**: if the driver does not grant the exact configuration, the service must throw a meaningful error rather than silently misbehaving.

Sample table (generic SQL; data types may need DBMS adjustments):

```sql
CREATE TABLE inventory_items (
    id       BIGINT PRIMARY KEY,
    sku      VARCHAR(80) NOT NULL,
    status   VARCHAR(30) NOT NULL
);

INSERT INTO inventory_items (id, sku, status)
VALUES (1, 'A-100', 'NEW'),
       (2, 'A-200', 'READY'),
       (3, 'B-300', 'NEW');
```

The Java code below saves **requested values** in variables, reads statement/result set attributes, and checks for exact matches:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLWarning;

public final class VerifiedScrollableQuery {
    private VerifiedScrollableQuery() {}

    public static void printFirstAndLast(DataSource dataSource)
            throws SQLException {

        final int requestedType =
                ResultSet.TYPE_SCROLL_INSENSITIVE;
        final int requestedConcurrency =
                ResultSet.CONCUR_READ_ONLY;
        final int requestedHoldability =
                ResultSet.CLOSE_CURSORS_AT_COMMIT;

        String sql = "SELECT id, sku, status " +
                "FROM inventory_items ORDER BY id";

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            if (!meta.supportsResultSetType(requestedType)
                    || !meta.supportsResultSetConcurrency(
                            requestedType, requestedConcurrency)
                    || !meta.supportsResultSetHoldability(
                            requestedHoldability)) {

                throw new SQLFeatureNotSupportedException(
                        "Driver does not advertise support for requested configuration");
            }

            try (PreparedStatement ps = connection.prepareStatement(
                    sql, requestedType, requestedConcurrency,
                    requestedHoldability)) {

                System.out.println("Statement: "
                        + ps.getResultSetType() + " / "
                        + ps.getResultSetConcurrency() + " / "
                        + ps.getResultSetHoldability());

                printWarnings("statement before query", ps.getWarnings());

                try (ResultSet rs = ps.executeQuery()) {
                    printWarnings("statement after query",
                            ps.getWarnings());
                    printWarnings("result set", rs.getWarnings());

                    int actualType = rs.getType();
                    int actualConcurrency = rs.getConcurrency();
                    int actualHoldability = rs.getHoldability();

                    System.out.println("Requested: "
                            + requestedType + " / "
                            + requestedConcurrency + " / "
                            + requestedHoldability);

                    System.out.println("Actual ResultSet: "
                            + actualType + " / "
                            + actualConcurrency + " / "
                            + actualHoldability);

                    if (actualType != requestedType
                            || actualConcurrency != requestedConcurrency
                            || actualHoldability != requestedHoldability) {

                        throw new SQLFeatureNotSupportedException(
                                "Actual ResultSet does not match requested configuration");
                    }

                    // Call scrolling methods only after verifying type.
                    if (rs.first()) {
                        System.out.println("First: "
                                + rs.getString("sku"));
                    }

                    if (rs.last()) {
                        System.out.println("Last: "
                                + rs.getString("sku"));
                    }
                }
            }
        }
    }

    private static void printWarnings(
            String source, SQLWarning first) {

        for (SQLWarning warning = first;
             warning != null;
             warning = warning.getNextWarning()) {

            System.out.println(source + ": "
                    + warning.getSQLState() + " - "
                    + warning.getMessage());
        }
    }
}
```

Place this code in `VerifiedScrollableQuery.java`, supply a valid `DataSource`, and call:

```java
VerifiedScrollableQuery.printFirstAndLast(dataSource);
```

With the three sample rows, if the driver supports it properly, the data output is `First: A-100` and `Last: B-300`.

**Points to remember in this example:**

1. `supportsResultSet...` is only a general check, not final proof.
2. The query uses `ORDER BY id` so first and last row concepts are stable.
3. Comparisons use standard JDBC constants, not hardcoded numbers; the constants are API codes, not priority ordering numbers.
4. Warnings are logged for diagnostics, yet validity decisions rely on the **actual** `ResultSet` attributes.
5. When configuration is insufficient, the program stops before calling `first()` or `last()`, and `try-with-resources` closes the result set, statement, and connection.
6. There is no `setAutoCommit(false)` because the example only reads results within one resource scope and **does not test holding cursors across commit**. When testing holdability at runtime, set up proper transactions.

Some drivers do not return `rs.getHoldability()` or do not support this exact overload; in that case, throwing `SQLFeatureNotSupportedException` or `SQLException` is an outcome to handle rather than silently skipping verification when holdability is a strict requirement.

## 7. When Granted Configuration Differs from Requested Configuration

There are three valid strategies depending on business needs:

### 7.1. Fail Fast: Mandatory Feature

If the UI requires `previous()` or the program must update through `ResultSet`, it cannot pretend to work when the driver grants only `TYPE_FORWARD_ONLY` or `CONCUR_READ_ONLY`.

Verification pattern:

```java
if (rs.getType() == ResultSet.TYPE_FORWARD_ONLY) {
    throw new SQLFeatureNotSupportedException(
            "ResultSet does not support backward scrolling");
}

if (rs.getConcurrency() != ResultSet.CONCUR_UPDATABLE) {
    throw new SQLFeatureNotSupportedException(
            "ResultSet does not support row updates");
}
```

These are independent illustrative checks, not checks that must be combined on every query. Verify only the properties the business workflow actually needs. There is no need to demand `TYPE_SCROLL_SENSITIVE` when `TYPE_SCROLL_INSENSITIVE` suffices.

### 7.2. Fallback: Use Simpler Capabilities

If the application only needs to read data and can store a small list in memory, fall back to `TYPE_FORWARD_ONLY` and `CONCUR_READ_ONLY` when scrolling is unavailable:

```java
import java.util.ArrayList;
import java.util.List;

List<String> skus = new ArrayList<>();

try (PreparedStatement ps = connection.prepareStatement(
        "SELECT sku FROM inventory_items ORDER BY id");
     ResultSet rs = ps.executeQuery()) {

    while (rs.next()) {
        skus.add(rs.getString("sku"));
    }
}

// ResultSet is already closed; elements can now be accessed by index:
if (!skus.isEmpty()) {
    String lastSku = skus.get(skus.size() - 1);
    System.out.println(lastSku);
}
```

This fallback is suitable **when the dataset is small and materialization is acceptable**. For millions of records, do not load everything into an `ArrayList` just to simulate `last()`; consider database-side sorting/pagination queries instead.

If the feature needs to update data while the `ResultSet` is read-only, a reliable fallback is usually a `PreparedStatement` with `UPDATE ... WHERE ...`, checking the affected row count and protecting concurrency via version/business conditions when needed.

### 7.3. Reject the Feature or Reconfigure the Environment

If holding cursors across commit, scroll-sensitivity, or cursor updates are part of a **business contract**, report clearly that the driver/DBMS lacks support instead of silently degrading quality. You may switch drivers or redesign data access architecture, provided it is verified in the deployment environment.

Do not silently alter isolation levels, auto-commit, or driver flags to "force" support for a feature without understanding the impact on active transactions.

## 8. Second Example: Requesting `CONCUR_UPDATABLE` for an Ineligible Query

`DatabaseMetaData` may return `true` for:

```java
boolean supported =
        meta.supportsResultSetConcurrency(
                ResultSet.TYPE_FORWARD_ONLY,
                ResultSet.CONCUR_UPDATABLE);
```

However, try an aggregate query:

```sql
SELECT status, COUNT(*) AS item_count
FROM inventory_items
GROUP BY status
```

This result set **does not uniquely map each row to a single row of the base table**. The driver may be unable to produce an updatable result set for that query, even though it can for `SELECT id, status FROM inventory_items`.

Create the statement:

```java
try (Statement statement = connection.createStatement(
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_UPDATABLE);
     ResultSet rs = statement.executeQuery(
             "SELECT status, COUNT(*) AS item_count " +
             "FROM inventory_items GROUP BY status")) {

    int actualConcurrency = rs.getConcurrency();

    if (actualConcurrency != ResultSet.CONCUR_UPDATABLE) {
        System.out.println(
                "Aggregate query only provides a read-only ResultSet");
    }
}
```

With some drivers, `executeQuery()` itself throws `SQLException` instead of returning a downgraded result set. Both behaviors must be handled. Never call `rs.updateRow()` on an aggregate result as if editing a base-table row.

Other query forms that commonly restrict cursor updates include `JOIN`, `DISTINCT`, `UNION`, `GROUP BY`, aggregate functions, some views, and queries lacking a row-identifying key. **The exact list depends on the DBMS/driver**, not just JDBC.

### Alternative Using Parameterized `UPDATE`

```java
String sql = "UPDATE inventory_items " +
        "SET status = ? WHERE id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "READY");
    ps.setLong(2, 2L);

    int updated = ps.executeUpdate();
    if (updated != 1) {
        throw new SQLException(
                "Did not update exactly one inventory_items row");
    }
}
```

If the operation is part of a multi-step transaction, share the `Connection` with explicit `setAutoCommit(false)`, `commit()`, and `rollback()`. Updating via parameterized SQL **does not depend** on whether a result set supports `CONCUR_UPDATABLE`.

## 9. Statement Getters Do Not Replace ResultSet Getters

This is a subtle source of bugs in code:

```java
Statement statement = connection.createStatement(
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_UPDATABLE);

int typeAtStatement = statement.getResultSetType();
int concurrencyAtStatement = statement.getResultSetConcurrency();
```

Even if both getters return what was requested, you **still have not tested a specific `SELECT`**. Only after calling `executeQuery(sql)` do you have the `ResultSet` object and its getters:

```java
try (ResultSet rs = statement.executeQuery(sql)) {
    int effectiveType = rs.getType();
    int effectiveConcurrency = rs.getConcurrency();

    System.out.println(effectiveType);
    System.out.println(effectiveConcurrency);
}
```

Both snippets are illustrative within an already declared `connection` and `sql`; remember to close `statement` in an appropriate scope. Some drivers record downgrades on the statement, while others reflect them more accurately on the specific result set. **Do not skip checking `rs.getConcurrency()` if you intend to call `updateRow()`.**

Similarly, `getHoldability()` on `Connection` is the default and may differ from `statement.getResultSetHoldability()` or `rs.getHoldability()` when using the three-argument overload.

## 10. Fetch Size and Fetch Direction: Read-Back Values Are Still Hints

Beyond type/concurrency/holdability, JDBC allows setting **fetch hints**:

```java
try (Statement statement = connection.createStatement(
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY)) {

    statement.setFetchDirection(ResultSet.FETCH_FORWARD);
    statement.setFetchSize(200);

    System.out.println("Statement fetch direction: "
            + statement.getFetchDirection());
    System.out.println("Statement fetch size: "
            + statement.getFetchSize());

    try (ResultSet rs = statement.executeQuery(
            "SELECT id, sku FROM inventory_items ORDER BY id")) {

        System.out.println("ResultSet fetch direction: "
                + rs.getFetchDirection());
        System.out.println("ResultSet fetch size: "
                + rs.getFetchSize());

        while (rs.next()) {
            // Iterate sequentially.
        }
    }
}
```

Points to distinguish:

- `setFetchSize(200)` is a **hint** to the driver for the desired number of rows per fetch batch; it does not limit the total result to 200 rows.
- `getFetchSize() == 200` only reports the currently configured hint value; **it does not prove the driver issues fetches of 200 rows each**.
- `FETCH_FORWARD`, `FETCH_REVERSE`, and `FETCH_UNKNOWN` are fetch-direction hints. Drivers may reject or ignore certain directions depending on result set type.
- `Statement.setMaxRows(n)` is a different control: it caps the maximum number of rows a `ResultSet` from the statement may contain per the JDBC contract, not the fetch size.
- Speed and memory usage can be affected by auto-commit, server-side cursors, fetch protocols, and driver-specific options. Measure in the real environment.

Therefore, separate **"getters return the configured value"** from **"performance behavior has been verified."** When streaming large datasets, do not check `getFetchSize()` alone and assume it is optimal; benchmark memory, round-trips, and total query time.

## 11. Verifying Holdability with a Real Transaction

Suppose a feature wants to iterate a `ResultSet` **after committing** a transaction on the same connection. If you only call:

```java
int configured = rs.getHoldability();
```

and see `HOLD_CURSORS_OVER_COMMIT`, the application only knows the **reported attribute of the result set**. To confirm the cursor still works in the target scenario, test with an actual commit.

Test idea in a **test environment**:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        try (Statement statement = connection.createStatement(
                ResultSet.TYPE_SCROLL_INSENSITIVE,
                ResultSet.CONCUR_READ_ONLY,
                ResultSet.HOLD_CURSORS_OVER_COMMIT);
             ResultSet rs = statement.executeQuery(
                     "SELECT id FROM inventory_items ORDER BY id")) {

            if (rs.getHoldability()
                    != ResultSet.HOLD_CURSORS_OVER_COMMIT) {
                throw new SQLFeatureNotSupportedException(
                        "Driver did not grant desired holdability");
            }

            rs.next();         // Test reading before commit.
            connection.commit();

            // Check after commit; if driver closes cursor,
            // next() may throw SQLException.
            System.out.println("Closed after commit: "
                    + rs.isClosed());
            if (!rs.isClosed()) {
                System.out.println("Has next: " + rs.next());
            }
        }
    } catch (SQLException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This snippet assumes `java.sql.*` is imported and `DataSource dataSource` is present. This is a **behavioral experiment**, not a business pattern for keeping cursors open across many commits in every system. Each DBMS/driver may have its own rules for cursors, snapshots, and transactions; test with large data, cursor hold times, and resource leak checks.

**Do not infer** that `TYPE_SCROLL_INSENSITIVE` or `CONCUR_READ_ONLY` automatically makes a cursor survive commit. Holdability is a separate property; calling the statement-creation overload successfully also does not guarantee the cursor remains open after commit.

## 12. Inspecting SQLWarning and SQLException on Downgrade

If the driver cannot grant the exact type/concurrency, the application may encounter:

- `SQLFeatureNotSupportedException`, a subclass of `SQLException`, when the driver does not support the invoked feature.
- Another `SQLException` when the SQL query or configuration makes the result invalid.
- A result set with reduced capabilities and, depending on the driver, an **`SQLWarning`** explaining the downgrade.

You can log diagnostics:

```java
import java.sql.SQLException;
import java.sql.SQLWarning;

public static void logWarnings(
        String where, SQLWarning first) {

    for (SQLWarning warning = first;
         warning != null;
         warning = warning.getNextWarning()) {

        System.err.println(where
                + " SQLState=" + warning.getSQLState()
                + ", vendorCode=" + warning.getErrorCode()
                + ", message=" + warning.getMessage());
    }
}

public static void logSqlFailure(SQLException error) {
    for (SQLException current = error;
         current != null;
         current = current.getNextException()) {

        System.err.println("SQLState=" + current.getSQLState()
                + ", vendorCode=" + current.getErrorCode()
                + ", message=" + current.getMessage());
    }
}
```

These utility methods do not replace transaction handling. For an updating workflow, when `SQLException` occurs while `autoCommit=false`, end the transaction safely via `rollback()` (if appropriate) before releasing the connection.

**An empty warning list does not prove the full feature was granted.** Read the actual attributes and test the required behavior empirically. Conversely, when a driver throws an exception, do not assume the driver automatically provided an alternative; catch the error and choose an explicit fallback path.

## 13. Why Do Results Differ Across Environments?

Several reasons can cause identical request code to receive different actual properties:

| Cause | Symptom | How to check |
|---|---|---|
| Different JDBC driver version | Scrolling supported in one environment but not another | Log `DatabaseMetaData.getDriverName()` and `getDriverVersion()` |
| Different DBMS/server version | Holdability or updatable cursors have specific limits | `getDatabaseProductName()` and `getDatabaseProductVersion()` |
| Different SQL structure | Single-table query updatable, aggregate query read-only | Log query shape (avoid logging sensitive data), check `rs.getConcurrency()` |
| Connection pool alters state | Auto-commit, isolation, or holdability differs from default | `connection.getAutoCommit()`, `getTransactionIsolation()`, `getHoldability()` |
| Different isolation level | Scroll-sensitive observes differently when another connection commits | Test with two transactions, record isolation |
| Driver uses buffering or server cursors | Fetch size hint does not produce expected streaming behavior | Monitor memory, round-trips, query timing |
| Missing update privileges | Reading succeeds while `updateRow()` fails | Check database privileges and `SQLException` |
| SQL lacks enough key info | Driver cannot map the row to update | Use single-table SELECT with key or explicit SQL UPDATE |

Inspect environment via JDBC:

```java
DatabaseMetaData meta = connection.getMetaData();

System.out.println("DB: "
        + meta.getDatabaseProductName()
        + " " + meta.getDatabaseProductVersion());

System.out.println("Driver: "
        + meta.getDriverName()
        + " " + meta.getDriverVersion());

System.out.println("autoCommit: "
        + connection.getAutoCommit());

System.out.println("isolation: "
        + connection.getTransactionIsolation());

System.out.println("holdability default: "
        + connection.getHoldability());
```

These stdout statements are only appropriate for examples. In production, use a level-controlled logging system and avoid logging credentials or personal data.

## 14. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| Passing `TYPE_SCROLL_INSENSITIVE` guarantees `previous()` works | Must check `rs.getType()` and whether the driver supports the operation |
| `supportsResultSetConcurrency(...)` returning `true` means every query is updatable | It describes only general capability; queries with `JOIN`/`GROUP BY` may be read-only |
| `Statement` getters alone are enough verification | The created `ResultSet` object is the final thing to inspect |
| `Connection.getHoldability()` always equals `ResultSet.getHoldability()` | Connection holds the default; statement/result set may request a different value |
| `getFetchSize() == 200` proves the driver fetches 200 rows at a time | It is a hint value; actual fetch behavior must be measured |
| `CONCUR_UPDATABLE` protects transactions from lost updates | Proper locking/isolation/version checks are still needed |
| `TYPE_SCROLL_SENSITIVE` guarantees real-time data | Snapshots, drivers, and transactions may restrict visible changes |
| Empty `SQLWarning` means no downgrade occurred | Drivers are not required to emit clear warnings in every case |
| Turning off auto-commit suffices to keep a result set after commit | Holding cursors depends on holdability and driver behavior |
| A result set can be used after closing the statement/connection | Resources depend on JDBC scope; lifecycle must be managed |
| An open `ResultSet` can be made scrollable by calling a setter | Type/concurrency are fixed at creation; create a new statement and result set if needed |
| "Concurrency" means using a result set across multiple threads | It denotes updatability through the ResultSet, not thread safety |

## 15. Integration Practice Exercises

Use the `inventory_items` table from Section 6, connecting with the same `DataSource` the application will use in production.

### Exercise 1: Build a Capability Matrix

Print the results of `supportsResultSetType(...)` for all three types and `supportsResultSetConcurrency(type, concurrency)` for both concurrencies. Do not assume `TYPE_SCROLL_SENSITIVE` is supported simply because `TYPE_SCROLL_INSENSITIVE` is supported.

### Exercise 2: Compare Requested vs. Actual Settings

Create a statement with `TYPE_SCROLL_INSENSITIVE`, `CONCUR_READ_ONLY`, `CLOSE_CURSORS_AT_COMMIT`. Record:

- The constants passed in.
- The three getter values on `Statement`.
- The three getter values on `ResultSet` after execution.
- Any `SQLWarning`, if present.

Verify that the program reacts properly when the driver does not comply.

### Exercise 3: Non-Updatable Query

Use `SELECT status, COUNT(*) ... GROUP BY status` and request `CONCUR_UPDATABLE`. Observe whether the driver throws an exception or returns a read-only result set; do not call `updateRow()` on an aggregate query.

### Exercise 4: Query Fallback

If a scrollable result set is unavailable, switch to a default `PreparedStatement`, read sequentially, and store a small list. For large tables, replace it with a paginated query or a query retrieving only the required records.

### Exercise 5: Holdability Across Commit

In a test environment, request `HOLD_CURSORS_OVER_COMMIT`, set `autoCommit=false`, read one row, commit, then check `rs.isClosed()` and attempt to iterate further if still open. Do not infer from getters that every query/driver behaves identically.

### Exercise 6: Fetch-Size Hint

Call `setFetchSize(50)`, read back `Statement.getFetchSize()` and `ResultSet.getFetchSize()`. Increase to `200` and benchmark with 50,000 rows. Results must measure memory and elapsed time, not merely compare the two getters.

### Exercise 7: Resource Checks

Create multiple statements/result sets in a loop, intentionally trigger an `SQLException` on one iteration, and confirm `try-with-resources` closes result sets/statements/connections. Verify the pool is not exhausted after errors.

## 16. Project Usage Checklist

Before introducing an advanced result set into an application:

1. Have you accurately distinguished **requested configuration** from **driver-advertised capabilities**?
2. Did you check `supportsResultSetType`, `supportsResultSetConcurrency`, and `supportsResultSetHoldability` on a real connection?
3. After executing the query, do you read `rs.getType()`, `rs.getConcurrency()`, and `rs.getHoldability()` before using advanced features?
4. Is there clear handling when the driver throws errors, downgrades, or fails to deliver the needed behavior?
5. Have you distinguished fetch hints from actual fetch behavior, type/concurrency from isolation, and holdability from transaction lifecycle?
6. For updatable results, does the SQL meet driver requirements and is there a data-conflict protection strategy?
7. Are `ResultSet`, `Statement`, and `Connection` kept within proper scopes and closed with `try-with-resources`?
8. Have you tested against your system's **exact DBMS, JDBC driver, connection pool, and SQL queries**?

## Key Takeaways

- **The application requests via parameters**, **the driver advertises support via `DatabaseMetaData`**, and **the actual `ResultSet` must be verified via its own getters**.
- `TYPE_SCROLL_INSENSITIVE`, `TYPE_SCROLL_SENSITIVE`, and `CONCUR_UPDATABLE` **are not guaranteed** for every query or every driver.
- `Connection.getHoldability()` is the default; `rs.getHoldability()` reflects the property of a specific cursor. If a cursor must survive commit, test post-commit behavior empirically.
- The value returned by `getFetchSize()` is a **hint**, not proof that the driver fetches that exact number of rows.
- When actual configuration falls short, **fail fast or fall back transparently**; do not proceed to call `previous()`, `absolute()`, or `updateRow()` on an under-capable result set.
- In production JDBC, **correctness, consistency, and closing resources** matter far more than trying to exploit an uncertain cursor feature.

Verifying granted configuration bridges JDBC APIs on paper with real driver/DBMS behavior. By proactively comparing **requested → supported → actual → observed**, applications can pick the right cursor, catch downgrades early, and avoid bugs that surface only when data or deployment environments change.
