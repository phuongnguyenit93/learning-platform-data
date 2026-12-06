# Distinguishing Sensitive and Insensitive Result Sets for Data Changes in JDBC

In the **Advanced ResultSets** chapter, a common question when reading data through JDBC is: **If someone else modifies data in the database after we have opened a `ResultSet`, do the results we are reading change accordingly?**

The answer depends on the **`ResultSet` type**, JDBC driver and DBMS support, the active transaction, the isolation level, and how the application moves the cursor. The two important types to distinguish are:

- **`ResultSet.TYPE_SCROLL_INSENSITIVE`**: allows moving the cursor back and forth; generally does not reflect changes made by other transactions after the result is created.
- **`ResultSet.TYPE_SCROLL_SENSITIVE`**: allows moving the cursor back and forth and can reflect some changes made by other transactions while the result remains open.

Both belong to the **standard JDBC** API. However, "sensitive" **does not mean the results are always updated instantaneously or that every change is visible**, and "insensitive" **does not mean the results are protected by the highest transaction isolation level**. This lesson explains how to interpret them accurately, check driver support, and use them with `Connection`, `PreparedStatement`, and `ResultSet`.

## 1. Three `ResultSet` Types by Movement Capability and Sensitivity

JDBC defines three cursor type constants in `java.sql.ResultSet`:

| `ResultSet` type | Cursor movement | Reflecting changes from other transactions while open |
| --- | --- | --- |
| `TYPE_FORWARD_ONLY` | Forward direction via `next()`; no guarantee of moving backward | No general contract: may be sensitive or insensitive depending on implementation |
| `TYPE_SCROLL_INSENSITIVE` | Can call `previous()`, `absolute()`, `relative()`, `first()`, `last()`... | By this type's semantics, insensitive to external changes while the `ResultSet` is open |
| `TYPE_SCROLL_SENSITIVE` | Can move forward/backward similarly to the type above | Can observe external changes; **scope and timing of visibility depend on driver/DBMS** |

When an application only needs to read rows sequentially, `TYPE_FORWARD_ONLY` is usually the simple choice. The two scrollable types are useful when you need to jump to an arbitrary row or re-read earlier rows.

### Sensitivity Is Not Security Sensitivity

In the name `TYPE_SCROLL_SENSITIVE`, "sensitive" means **sensitive to changes in the underlying source data** while the result is open. It does not refer to personal information, confidential data, or access protection policies.

### Short Example

Suppose when application A opens a result set, the `products` table contains:

| id | name | price |
| ---: | --- | ---: |
| 10 | Keyboard | 300000 |
| 20 | Mouse | 150000 |
| 30 | Monitor | 2500000 |

Application A executes:

~~~sql
SELECT id, name, price
FROM products
ORDER BY id;
~~~

While A keeps its `ResultSet` open, application B updates:

~~~sql
UPDATE products SET price = 180000 WHERE id = 20;
COMMIT;
~~~

If A moves back to row `id = 20`:

- With **`TYPE_SCROLL_INSENSITIVE`**, A typically still reads `150000` from the open result set.
- With **`TYPE_SCROLL_SENSITIVE`**, A **may** read `180000` if the driver/DBMS allows B's change to be visible and A's transaction is permitted to see it.
- With **`TYPE_FORWARD_ONLY`**, A cannot by default move back to an earlier row with `previous()` or `absolute()`; another query design is required to re-fetch the data.

Do not infer from the type name that seeing `180000` is guaranteed. Check capability metadata and test under real transaction/isolation conditions.

## 2. Sensitivity to `UPDATE`, `DELETE`, and `INSERT`

Another transaction may modify **values of existing rows**, **delete rows**, or **insert new rows**. These three kinds of changes are not necessarily handled the same way.

| Operation by transaction B | `TYPE_SCROLL_INSENSITIVE` open in A | `TYPE_SCROLL_SENSITIVE` open in A |
| --- | --- | --- |
| `UPDATE` a row A has read | Usually retains values from when the result was created | May see new values when the cursor re-reads or refreshes, if supported |
| `DELETE` a row already in the result | Does not automatically reflect deletions by other transactions | May detect deleted rows or alter traversal behavior, depending on driver |
| `INSERT` a new row matching `WHERE` | Does not automatically add new rows from other transactions into the existing result | Whether new rows appear strongly depends on implementation and cursor type |

**Pay special attention to `INSERT`:** a "sensitive" `ResultSet` must not be understood as a list that automatically appends every newly inserted record and re-sorts immediately. A driver may reflect updates to existing rows while **not** bringing newly inserted rows into an already open cursor.

If the business requirement is "display the latest list," a more reliable approach is usually to **re-execute a `SELECT` inside an appropriate transaction**, or use a dedicated change-notification mechanism, rather than relying entirely on a scroll-sensitive cursor.

### Sequence Diagram

~~~mermaid
sequenceDiagram
    participant A as Connection A
    participant DB as Database
    participant B as Connection B
    A->>DB: SELECT products ORDER BY id
    DB-->>A: ResultSet; price of id=20 is 150000
    A->>A: Read row id=20
    B->>DB: UPDATE id=20, price=180000
    B->>DB: COMMIT
    A->>A: Move back to row id=20
    Note over A,DB: INSENSITIVE usually still sees 150000
    Note over A,DB: SENSITIVE may see 180000 if visibility permits
~~~

The diagram illustrates a **committed** change on connection B. If B has not committed yet, whether A sees it is governed by isolation and DBMS characteristics; sensitivity must not be used as a mechanism to read uncommitted data.

## 3. Initializing a `ResultSet` with the Desired Type

A standard `PreparedStatement` is created as follows:

~~~java
PreparedStatement ps = conn.prepareStatement(
    "SELECT id, name, price FROM products ORDER BY id"
);
~~~

In this common case, the `ResultSet` has type `TYPE_FORWARD_ONLY` and mode `CONCUR_READ_ONLY` by JDBC default.

To request a **scroll-insensitive** result:

~~~java
PreparedStatement ps = conn.prepareStatement(
    "SELECT id, name, price FROM products ORDER BY id",
    ResultSet.TYPE_SCROLL_INSENSITIVE,
    ResultSet.CONCUR_READ_ONLY
);
~~~

To request a **scroll-sensitive** result:

~~~java
PreparedStatement ps = conn.prepareStatement(
    "SELECT id, name, price FROM products ORDER BY id",
    ResultSet.TYPE_SCROLL_SENSITIVE,
    ResultSet.CONCUR_READ_ONLY
);
~~~

Corresponding overloads also exist on `Connection.createStatement(int type, int concurrency)` and `Connection.prepareCall(...)`.

**Requesting is not a guarantee.** If the driver does not support it, it may throw `SQLException` or return a result with lower capabilities, depending on the driver and relevant JDBC rules. Therefore, use `DatabaseMetaData` to inspect capabilities and **read back the actual type via `ResultSet.getType()`**.

## 4. Checking Whether the Driver/DBMS Supports a Cursor Type

`DatabaseMetaData` reports what the driver and DBMS advertise for `ResultSet` types and change observation:

| Method | What it tells you |
| --- | --- |
| `supportsResultSetType(type)` | Is the requested cursor type supported? |
| `supportsResultSetConcurrency(type, concurrency)` | Is combining the cursor type with `CONCUR_READ_ONLY` or `CONCUR_UPDATABLE` supported? |
| `othersUpdatesAreVisible(type)` | Can `UPDATE` changes from other transactions be visible for this result type? |
| `othersDeletesAreVisible(type)` | Can deletes from other transactions be visible? |
| `othersInsertsAreVisible(type)` | Can inserts from other transactions be visible? |
| `ownUpdatesAreVisible(type)` | Can updates made by **the current result set/transaction itself** be visible? |
| `ownDeletesAreVisible(type)`, `ownInsertsAreVisible(type)` | Visibility mechanism for the application's own changes |
| `updatesAreDetected(type)` | Can `ResultSet.rowUpdated()` detect updates? |
| `deletesAreDetected(type)`, `insertsAreDetected(type)` | Capability to detect deletes/inserts via `rowDeleted()`/`rowInserted()` |

**Three distinct groups of questions:** whether the driver can create the cursor type, whether changes can be visible, and whether the driver can **mark/detect** change state for the application. They are not synonymous.

### Java Code to Inspect Capabilities

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ResultSetCapabilities {
    private ResultSetCapabilities() {}

    public static void report(DataSource dataSource)
            throws SQLException {
        try (Connection conn = dataSource.getConnection()) {
            DatabaseMetaData meta = conn.getMetaData();

            System.out.println("DBMS: "
                + meta.getDatabaseProductName());
            System.out.println("Driver: "
                + meta.getDriverName());

            int[] types = {
                ResultSet.TYPE_FORWARD_ONLY,
                ResultSet.TYPE_SCROLL_INSENSITIVE,
                ResultSet.TYPE_SCROLL_SENSITIVE
            };

            for (int type : types) {
                boolean supported = meta.supportsResultSetType(type);

                System.out.println("ResultSet type = " + type
                    + ", supported = " + supported);

                if (!supported) {
                    continue;
                }

                System.out.println("  Read-only concurrency: "
                    + meta.supportsResultSetConcurrency(
                        type, ResultSet.CONCUR_READ_ONLY));

                System.out.println("  Other UPDATE visible: "
                    + meta.othersUpdatesAreVisible(type));

                System.out.println("  Other DELETE visible: "
                    + meta.othersDeletesAreVisible(type));

                System.out.println("  Other INSERT visible: "
                    + meta.othersInsertsAreVisible(type));

                System.out.println("  Own UPDATE visible: "
                    + meta.ownUpdatesAreVisible(type));

                System.out.println("  Updates detected: "
                    + meta.updatesAreDetected(type));
            }
        }
    }
}
~~~

This reads capabilities **on the actual connection used by the application**, rather than guessing from the DBMS name.

`false` values must be interpreted within the scope of the metadata method. For example, `updatesAreDetected(type) == false` does not automatically mean "the result set never sees changes"; it may simply mean the driver does not support **detecting/marking updates via `rowUpdated()`**.

Metadata provides a basis for choosing APIs, yet for features sensitive to data changes, **testing with two connections under the same DBMS/driver/isolation** remains necessary if business logic relies on observing changes.

## 5. Java Example: Creating a Cursor and Checking Actual Type

The following example reads the `products` table using `DataSource`. The SQL uses `PreparedStatement` and a placeholder to ensure parameterization. The program prefers **scroll-sensitive** if the driver advertises support for both that type and `CONCUR_READ_ONLY`; otherwise it selects **scroll-insensitive**, and finally falls back to **forward-only**.

~~~java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ProductCursorReader {
    private final DataSource dataSource;

    public ProductCursorReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void readProducts(BigDecimal minimumPrice)
            throws SQLException {
        String sql = """
            SELECT id, name, price
            FROM products
            WHERE price >= ?
            ORDER BY id
            """;

        try (Connection conn = dataSource.getConnection()) {
            DatabaseMetaData meta = conn.getMetaData();
            int requestedType = chooseType(meta);

            try (PreparedStatement ps = conn.prepareStatement(
                    sql,
                    requestedType,
                    ResultSet.CONCUR_READ_ONLY)) {

                ps.setBigDecimal(1, minimumPrice);

                try (ResultSet rs = ps.executeQuery()) {
                    int actualType = rs.getType();
                    System.out.println("Requested type: "
                        + requestedType);
                    System.out.println("Actual type: "
                        + actualType);

                    if (actualType == ResultSet.TYPE_FORWARD_ONLY) {
                        // Forward-only: move forward with next().
                        while (rs.next()) {
                            printCurrentRow(rs);
                        }
                    } else {
                        // Scrollable: can move forward/backward.
                        if (rs.first()) {
                            printCurrentRow(rs);

                            if (rs.next()) {
                                printCurrentRow(rs);
                                rs.previous();
                                System.out.println(
                                    "Back to the first row:");
                                printCurrentRow(rs);
                            }
                        }

                        // Example: move to the last row, if present.
                        if (rs.last()) {
                            System.out.println("Last row:");
                            printCurrentRow(rs);
                        }
                    }
                }
            }
        }
    }

    private static int chooseType(DatabaseMetaData meta)
            throws SQLException {
        int[] preferred = {
            ResultSet.TYPE_SCROLL_SENSITIVE,
            ResultSet.TYPE_SCROLL_INSENSITIVE,
            ResultSet.TYPE_FORWARD_ONLY
        };

        for (int type : preferred) {
            if (meta.supportsResultSetType(type)
                    && meta.supportsResultSetConcurrency(
                        type, ResultSet.CONCUR_READ_ONLY)) {
                return type;
            }
        }
        throw new SQLException(
            "Driver did not advertise a suitable ResultSet"
        );
    }

    private static void printCurrentRow(ResultSet rs)
            throws SQLException {
        long id = rs.getLong("id");
        String name = rs.getString("name");
        BigDecimal price = rs.getBigDecimal("price");

        System.out.printf(
            "id=%d, name=%s, price=%s%n",
            id, name, price
        );
    }
}
~~~

The snippet uses Java 17+ and assumes the table has columns `id`, `name`, and `price`. Example invocation:

~~~java
var reader = new ProductCursorReader(dataSource);
reader.readProducts(new java.math.BigDecimal("100000"));
~~~

**Key points to note:**

1. `PreparedStatement` receives the cursor type **when the statement is created**. You cannot switch an existing `ResultSet` from insensitive to sensitive by calling `getType()`.
2. `getType()` indicates the **actual** result type after execution, useful for detecting driver feature downgrades.
3. `rs.first()` and `rs.last()` are scrollable operations; avoid calling them when `actualType == TYPE_FORWARD_ONLY`.
4. An empty result makes `rs.first()`/`rs.last()` return `false`; do not attempt to read columns when the cursor is not on a valid row.
5. `ORDER BY id` keeps query order clear. Without `ORDER BY`, row positions may be unstable across query executions.
6. `try-with-resources` closes `ResultSet`, `PreparedStatement`, and closes/returns `Connection`; do not keep cursors open longer than necessary.

The program above demonstrates **selecting a type and navigating**, not proving that data actually changes when another connection updates it. That requires a dedicated test scenario in the next section.

## 6. Testing Sensitivity with Two Connections

To test whether a driver surfaces external changes, create an experiment that controls **data, isolation, and commit timing**.

Suppose table `products` has a record:

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    price DECIMAL(12, 2) NOT NULL
);

INSERT INTO products(id, name, price)
VALUES (20, 'Mouse', 150000.00);
~~~

*Run this on a test database; do not alter production prices just to observe cursor behavior.*

### Test Procedure

| Step | Connection A (reading) | Connection B (updating) |
| ---: | --- | --- |
| 1 | Set the isolation level appropriate for the test; create a sensitive or insensitive `PreparedStatement` | — |
| 2 | Execute `SELECT ... ORDER BY id` and read `id = 20` with `price = 150000` | — |
| 3 | Keep A's `ResultSet` open | `UPDATE price = 180000 WHERE id = 20` |
| 4 | — | `COMMIT` |
| 5 | Move away from the row and return to row `id = 20` via the scrollable cursor | — |
| 6 | Re-read `price`, recording actual type, isolation, and visibility | — |
| 7 | Close the cursor; re-execute `SELECT` in a new transaction to compare | — |

When testing with `TYPE_SCROLL_SENSITIVE`, observations after step 5 may be:

- **Sees `180000`:** the driver actually reflects B's change in the result set under these test conditions.
- **Still sees `150000`:** you cannot yet conclude the sensitive type is broken; the driver/DBMS may not support that kind of visibility, the cursor may have cached the value, or A's transaction is using a snapshot that does not see the new commit.
- **Reports unsupported or a different actual type:** record the driver behavior and adjust your query strategy.

With `TYPE_SCROLL_INSENSITIVE`, the value in the open result set generally stays `150000` even after B commits. However, **opening a new query** afterward may return `180000` if the transaction and isolation level allow it. "Insensitive" describes only the **open cursor**, not that future `SELECT` statements will forever see old values.

### Example Queries A and B (Using a SQL Client)

Connection A:

~~~sql
SELECT id, price FROM products ORDER BY id;
-- In Java, the query must be created with a PreparedStatement requesting
-- TYPE_SCROLL_INSENSITIVE or TYPE_SCROLL_SENSITIVE.
-- Keep the ResultSet open and read the price of id=20.
~~~

Connection B:

~~~sql
UPDATE products SET price = 180000.00 WHERE id = 20;
COMMIT;
~~~

Then the Java application on A moves back to row `id = 20` on the open cursor to observe. A generic SQL client tool might **not be able to create the exact same JDBC cursor type**; therefore conclusive sensitivity tests must be performed using the real JDBC driver.

**Important:** if `Connection A` uses a transaction at `REPEATABLE_READ` or `SERIALIZABLE` with an appropriate snapshot mechanism, not seeing B's commit may stem from isolation, even if the driver reports sensitive support. You must record and control isolation to make valid comparisons.

## 7. Does `refreshRow()` Guarantee the Latest Data?

JDBC provides `ResultSet.refreshRow()` to ask the driver to **refresh the current row's data from the DBMS** when the driver caches or prefetches rows. It can be useful when checking whether a row was updated by someone else.

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;

static void tryRefreshCurrentRow(ResultSet rs)
        throws SQLException {
    if (rs.getType() == ResultSet.TYPE_FORWARD_ONLY) {
        System.out.println(
            "Cannot assume refreshRow works on forward-only"
        );
        return;
    }

    try {
        rs.refreshRow();
        System.out.println(
            "Price currently seen by cursor: "
            + rs.getBigDecimal("price")
        );
    } catch (SQLFeatureNotSupportedException unsupported) {
        System.out.println(
            "Driver does not support refreshRow in this configuration"
        );
    }
}
~~~

**Limitations to keep in mind:**

- `refreshRow()` is not required to be supported in every driver configuration and `ResultSet` type. Other `SQLException`s may occur if the cursor is not on a valid row or the DBMS disallows the operation.
- Do not call it when the cursor is *before first*, *after last*, or on the insert row. Position onto an existing row before refreshing.
- The method may refresh **the current row or a driver-cached group of rows**; do not treat it as reloading the entire query with a brand-new row list.
- When transaction isolation does not allow seeing new commits, refreshing is not guaranteed to bypass isolation rules.
- If the record was deleted by another transaction, refresh behavior depends on the driver; handle errors and the case where the row no longer exists.

**Want to reliably re-query fresh state under a defined consistency policy?** Close the old cursor, start a new transaction if needed, and re-execute `SELECT` through `PreparedStatement`. When reading continuously changing data, there is still a time window between reading and using the data; there is no perpetual "always latest" guarantee.

## 8. Sensitivity Is Different from Transaction Isolation

These are two **different** control dimensions:

- **ResultSet sensitivity**: whether an open cursor reflects external changes when moving/re-reading.
- **Transaction isolation**: how a transaction is allowed to see uncommitted changes, fresh snapshots, or read/write anomalies according to the DBMS and isolation level.

JDBC uses:

~~~java
conn.setTransactionIsolation(
    Connection.TRANSACTION_READ_COMMITTED
);
~~~

and:

~~~java
conn.prepareStatement(
    sql,
    ResultSet.TYPE_SCROLL_SENSITIVE,
    ResultSet.CONCUR_READ_ONLY
);
~~~

These two calls address two different questions. Do not substitute one for the other.

### Common Scenario Combinations

| Cursor | Isolation / context | What to expect |
| --- | --- | --- |
| Scroll-insensitive | `READ_COMMITTED` | Open cursor generally keeps fetched data; a new `SELECT` can read new commits |
| Scroll-sensitive | `READ_COMMITTED` | May reflect external updates if driver/DBMS supports it |
| Scroll-sensitive | Snapshot transaction or `REPEATABLE_READ` depending on implementation | May still retain old values due to snapshot/isolation |
| Forward-only | Any isolation | No guaranteed ability to scroll back to old rows; sensitivity is not the focus of this type |
| Any cursor | Another transaction not yet committed | Visibility is determined by isolation; do not use sensitive to bypass isolation |

The rows above are a **reasoning model**, not a guarantee matrix for every DBMS. For example, implementations of `REPEATABLE_READ` and `SERIALIZABLE` differ across DBMSs. Data re-read with a new statement may also still see an older snapshot if the same snapshot transaction is retained.

When updating data based on a value just read, sensitivity **does not automatically prevent lost updates**. You may need row locks, version conditions in `UPDATE`, or an appropriate transaction isolation level.

## 9. Sensitivity Is Not `CONCUR_UPDATABLE`

When creating a statement, the second parameter is typically the **concurrency mode**:

- `ResultSet.CONCUR_READ_ONLY`: do not use row-updating APIs through the `ResultSet`.
- `ResultSet.CONCUR_UPDATABLE`: allows using APIs such as `updateString(...)` and `updateRow()` when permitted by the query/driver.

This is a **different axis from forward-only/scroll-insensitive/scroll-sensitive**.

| Capability | Determined by |
| --- | --- |
| Can call `previous()`, `absolute()`? | Whether the ResultSet type is scrollable |
| Can reflect changes from other transactions? | Sensitivity, driver/DBMS, isolation, and visibility capabilities |
| Can update records from the cursor itself? | `CONCUR_UPDATABLE` along with driver/query support conditions |
| Can detect changed rows via `rowUpdated()`? | Driver detection capability for that result set type |
| Can keep the cursor open after commit? | ResultSet holdability / transaction behavior |

For example, a cursor can be **scroll-insensitive and updatable**: it allows the application to edit records **through the cursor itself** even though it does not automatically reflect updates from **others**. Details on seeing updates made by the application itself must be checked via `ownUpdatesAreVisible(type)`.

### Illustrating Cursor Update (When Supported)

~~~java
try (PreparedStatement ps = conn.prepareStatement(
        "SELECT id, name FROM products WHERE id = ?",
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_UPDATABLE)) {

    ps.setLong(1, 20L);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            rs.updateString("name", "Wireless Mouse");
            rs.updateRow();
        }
    }
}
~~~

This snippet only illustrates the API; **executability depends on the DBMS/driver and the SELECT shape**, such as having enough key information to identify the row to update. Check `supportsResultSetConcurrency(type, ResultSet.CONCUR_UPDATABLE)`, inspect actual type/concurrency, and manage connection commit/rollback.

For typical update logic, a `PreparedStatement` running parameterized `UPDATE ... WHERE id = ?`, checking the updated row count, and using explicit transactions is usually easier to control and more portable across DBMSs.

## 10. Do `rowUpdated()`, `rowDeleted()`, `rowInserted()` Replace Re-Querying?

These three methods relate to the **detection capability** of updated/deleted/inserted rows in a `ResultSet` per driver implementation.

~~~java
if (rs.rowUpdated()) {
    System.out.println("Driver detected that the row was updated");
}
if (rs.rowDeleted()) {
    System.out.println("Driver detected that the row was deleted");
}
if (rs.rowInserted()) {
    System.out.println("Driver detected that the row was inserted");
}
~~~

However:

- Only use them when supported by the driver/DBMS, which can be checked via `updatesAreDetected(type)`, `deletesAreDetected(type)`, and `insertsAreDetected(type)`.
- These methods report detection per **cursor and driver**, and do not represent a complete audit system.
- `false` does not prove "data has never changed" if the driver does not support detection.
- Do not use these flags as a guarantee against concurrent modifications or as the basis for critical financial decisions.

If you need to track change history, use a version column, audit table, event log, or change data capture appropriate for your DBMS and business domain.

## 11. Holdability, Cursor Lifecycle, and Resources

JDBC also has **holdability**, which determines whether a cursor is kept across `COMMIT` or closed after commit:

- `ResultSet.HOLD_CURSORS_OVER_COMMIT`
- `ResultSet.CLOSE_CURSORS_AT_COMMIT`

Support can be checked with `DatabaseMetaData.supportsResultSetHoldability(...)` and state via `ResultSet.getHoldability()`.

**Holdability is not sensitivity.** A cursor kept open after commit is not guaranteed to read fresh data; a sensitive cursor is also not automatically kept open across commit.

When holding a cursor for a long time, consider:

- Scrollable ResultSets may cause the driver to **cache or materialize** many rows to support backward movement. With large datasets, this can consume heap, DBMS memory, or hold server resources.
- `Statement.setFetchSize(...)` is primarily a batch-fetch size hint and **does not** make a cursor sensitive or insensitive.
- The connection and ResultSet must remain alive long enough for access; once the statement or connection is closed, the associated result set usually becomes unusable.
- Cursors and transactions kept open too long may hold snapshots or locks, increase load, hinder version cleanup, or cause timeouts.
- Do not share the same `ResultSet` across threads without proper synchronization design. Concurrent behavior of cursors/connections must not be assumed thread-safe.

For large lists, **pagination with stable conditions** (such as keyset pagination on a sort key) and fresh queries are usually easier to manage than keeping a scroll-sensitive ResultSet open for a long duration.

## 12. Choosing a `ResultSet` Type by Business Need

| Need | Suitable direction | Reason |
| --- | --- | --- |
| Read and process thousands of records in one pass | `TYPE_FORWARD_ONLY` with appropriate streaming/fetch size | No need to move backward |
| Display a result set navigable forward/backward, keeping a stable dataset | `TYPE_SCROLL_INSENSITIVE` if driver supports | Predictable with respect to changes from other connections |
| Try observing external changes while the cursor remains open | `TYPE_SCROLL_SENSITIVE` if driver advertises support and tested | Can reflect updates without re-executing the query |
| Always fetch fresh data per a point-in-time read contract | Re-execute `SELECT` in an appropriate transaction/isolation | Does not depend on cursor sensitivity timing |
| Update rows through the ResultSet itself | Check `CONCUR_UPDATABLE` and query requirements | Concurrency axis, independent of sensitivity |
| Protect against concurrent overwrites | `UPDATE ... WHERE id = ? AND version = ?`, check update count | Cursor sensitivity does not solve lost updates |

There is no need to choose `TYPE_SCROLL_SENSITIVE` by default for every application. It may not be supported, increases overhead, and external change visibility is hard to predict if business logic does not tightly control transactions.

### Intentional Re-Read Pattern Instead of Relying on an Open Cursor

~~~java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

record ProductPrice(long id, BigDecimal price) {}

static Optional<ProductPrice> readCurrentPrice(
        DataSource dataSource, long id
) throws SQLException {
    String sql = "SELECT id, price FROM products WHERE id = ?";

    try (Connection conn = dataSource.getConnection();
         PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setLong(1, id);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return Optional.empty();
            }

            return Optional.of(new ProductPrice(
                rs.getLong("id"),
                rs.getBigDecimal("price")
            ));
        }
    }
}
~~~

This snippet executes a new query; the result reflects the state that the **new transaction is allowed to see**. If the connection pool supplies a connection with an already open transaction or preconfigured snapshot isolation, explicit transaction boundaries must still be established; simply obtaining a new connection is not an absolute guarantee that every new change will be visible.

## 13. Common Misinterpretations

| Misconception | Problem | Correction |
| --- | --- | --- |
| `TYPE_SCROLL_SENSITIVE` always sees every update immediately | Depends on driver, visibility, isolation, cache | Check capabilities and test in practice |
| `TYPE_SCROLL_INSENSITIVE` stops the DBMS from modifying data | Describes only the open cursor | Distinguish cursor from transaction and source records |
| Scroll-insensitive equals serializable snapshot transaction | Two different mechanisms | Choose isolation based on business rules |
| Scroll-sensitive means you can call `updateRow()` | Requires `CONCUR_UPDATABLE` separately | Check concurrency and query shape |
| `TYPE_FORWARD_ONLY` definitely sees no external changes | JDBC does not promise a single universal sensitivity for forward-only | Do not rely on that assumption |
| `supportsResultSetType(...) == true` guarantees all insert/update/delete events are seen | Drivers differ per change type | Check `others...AreVisible(...)` and test empirically |
| `updatesAreDetected() == false` means all updates are invisible | Detection differs from visibility | Check the separate metadata methods |
| `refreshRow()` always returns the latest record | May not be supported; still subject to isolation | Handle exceptions and re-query if needed |
| With `ORDER BY`, row positions never change when others modify data | A sensitive cursor can change viewed data, varying by DBMS | Rely on primary keys and re-query when needed |
| Keeping a large ResultSet open throughout a session is efficient | Can consume lots of memory and hold DB resources | Paginate and close resources early |
| `setFetchSize()` changes sensitivity | Only a hint for how many rows to fetch | Choose the proper ResultSet type |
| Reading a fresh price means you can write without worrying about concurrent edits | A race condition can still occur after reading | Use optimistic locking/transactions/locking as appropriate |

## 14. Scenario Self-Check

**Scenario 1.** A opens `TYPE_SCROLL_INSENSITIVE` and reads a product price of 150000. B updates the price to 180000 and commits. A moves the cursor back to the old row. What should be expected?

**Answer:** The open result set typically still returns the previously observed price, because insensitive does not reflect changes from other connections. A new `SELECT`, within an appropriate transaction, can read 180000.

**Scenario 2.** A opens `TYPE_SCROLL_SENSITIVE`, but after B commits, A still reads 150000. Can we conclude the driver implements JDBC incorrectly?

**Answer:** Not yet. You need to check `rs.getType()`, `othersUpdatesAreVisible(type)`, transaction isolation, re-read timing, `refreshRow()` support, and driver documentation. Sensitive does not guarantee every change appears immediately.

**Scenario 3.** The driver supports `TYPE_SCROLL_INSENSITIVE` but not `TYPE_SCROLL_SENSITIVE`. The application needs `previous()` and `absolute(5)`. Can this be satisfied?

**Answer:** You can request `TYPE_SCROLL_INSENSITIVE` with a supported concurrency. Scrollability and sensitivity are two distinct aspects.

**Scenario 4.** The application wants to call `updateString()` then `updateRow()`. Is creating `TYPE_SCROLL_SENSITIVE` alone sufficient?

**Answer:** No. You must also request and receive support for `CONCUR_UPDATABLE`. The SQL and driver must also allow row updates through the cursor.

**Scenario 5.** `meta.updatesAreDetected(TYPE_SCROLL_SENSITIVE)` returns false. Can we conclude that when others update a row, a sensitive cursor definitely will not see it?

**Answer:** No. That method concerns detecting and flagging updates, whereas `othersUpdatesAreVisible(...)` concerns visibility of updated data.

**Scenario 6.** The application needs to display a user list in pages of 50 rows over a session lasting several minutes. Should a scroll-sensitive ResultSet be kept open for the entire session?

**Answer:** Usually no. You should paginate using queries with stable ordering, release statements/connections early, and define data refresh behavior according to UI requirements.

**Scenario 7.** A uses snapshot-based `REPEATABLE_READ` and a scroll-sensitive cursor; B commits a change. A does not see the change after moving the cursor. Why?

**Answer:** A's isolation/snapshot may restrict which data versions are visible; the cursor type does not override isolation.

**Scenario 8.** `rs.getType()` returns `TYPE_FORWARD_ONLY` even though the application requested scroll-sensitive. Is it safe to call `rs.last()` and `rs.previous()`?

**Answer:** No. You must rely on the actual type, handling the downgrade or lack of support by using `next()` or choosing another strategy.

**Scenario 9.** Does `HOLD_CURSORS_OVER_COMMIT` mean the cursor automatically refreshes prices when others commit?

**Answer:** No. Holdability determines whether the cursor is kept across commits of the current connection; it does not replace sensitivity.

## Key Takeaways

- **`TYPE_SCROLL_INSENSITIVE`** allows forward/backward navigation and is insensitive to changes made by other transactions while the `ResultSet` is open.
- **`TYPE_SCROLL_SENSITIVE`** allows similar navigation and may see external changes, but you must check **driver/DBMS, visibility, and isolation**.
- **`TYPE_FORWARD_ONLY`** serves one-way reading; it guarantees neither scrollability nor a fixed sensitivity semantics.
- **Check `DatabaseMetaData` before use and `ResultSet.getType()` after execution.** Distinguish `supportsResultSetType`, `others...AreVisible`, and `...AreDetected`.
- **Sensitivity, concurrency, holdability, and isolation are four separate dimensions.** Do not treat a sensitive cursor as a transaction protection tool or as enabling row updates.
- **If business logic deliberately needs fresh state, re-execute SELECT in an appropriate transaction**, combined with version keys or concurrency control when writing.
