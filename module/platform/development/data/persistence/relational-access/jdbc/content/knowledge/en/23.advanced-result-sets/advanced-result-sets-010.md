# Managing Result Sets Across Commits via Holdability

## 1. Problem: A Transaction Ends While Reading a `ResultSet`

In a Java application using **JDBC**, a `SELECT` query may return thousands of rows for report generation, analytics, or batch processing. Developers typically keep a `ResultSet` open and call `next()` to read row by row. What happens if the program calls `Connection.commit()` **before finishing iterating** through the result set?

You cannot determine the answer from `ResultSet.next()` or `setFetchSize()` alone. The behavior also depends on **holdability** (the ability to hold a result set open across a commit), a JDBC property governing whether a result set remains usable after the transaction that created it commits.

Business example:

1. Run `SELECT` for a list of orders to export.
2. Read the first 100 rows.
3. Call `commit()` to finish the current transaction.
4. Want to continue calling `rs.next()` for the remaining rows.

At step 4, there are two policies:

- **Close the cursor/result set at commit:** continuing to read is invalid because the `ResultSet` has been closed.
- **Hold the cursor/result set over commit:** the application can keep reading, provided the DBMS and driver genuinely support that mode for the given statement.

Crucially, **holdability governs only the lifecycle of the `ResultSet` at commit**, not snapshot data consistency or a guarantee that all data is streaming live from the server.

## 2. Two Standard JDBC Holdability Constants

JDBC defines two `int` constants on `java.sql.ResultSet`:

| Constant | Semantics |
| --- | --- |
| `ResultSet.CLOSE_CURSORS_AT_COMMIT` | Result sets with this mode are closed when the transaction commits |
| `ResultSet.HOLD_CURSORS_OVER_COMMIT` | Result sets with this mode are kept open across commit so they can continue to be used |

Timeline example:

```mermaid
flowchart TD
    A["Start transaction, autoCommit=false"] --> B["Execute SELECT, open ResultSet"]
    B --> C["Read some rows"]
    C --> D["Connection.commit()"]
    D --> E{"ResultSet holdability?"}
    E -- "CLOSE_CURSORS_AT_COMMIT" --> F["ResultSet is closed"]
    F --> G["Cannot continue calling next()"]
    E -- "HOLD_CURSORS_OVER_COMMIT" --> H["ResultSet remains open if supported"]
    H --> I["Can continue next(), then close()"]
```

**Do not confuse three ways of closing:**

- `ResultSet.close()`: the application explicitly releases the result set.
- `Statement.close()`: generally closes the `ResultSet`s held by that statement; holdability does not keep them alive past the statement.
- `Connection.commit()`: may close or keep the `ResultSet` depending on configured holdability and driver capabilities.

If `Connection` is closed, `Statement` is closed, or the driver encounters a fatal error, `HOLD_CURSORS_OVER_COMMIT` **does not** keep the `ResultSet` alive independently. Likewise, holdability **does not promise keeping cursors across `rollback()`**; both constants describe behavior specifically at **commit** boundaries.

## 3. Where Does Holdability Appear in the JDBC API?

JDBC lets you inspect and specify holdability at several levels:

| API level | Method | Role |
| --- | --- | --- |
| `DatabaseMetaData` | `supportsResultSetHoldability(int)` | Whether the driver/DBMS advertises support for the desired mode |
| `DatabaseMetaData` | `getResultSetHoldability()` | Inspects the default holdability reported by metadata |
| `Connection` | `getHoldability()` | Reads the current holdability configured on the connection |
| `Connection` | `setHoldability(int)` | Sets the default for `ResultSet`s subsequently created on the connection |
| `Connection` | `createStatement(type, concurrency, holdability)` | Requests specific holdability when creating a `Statement` |
| `Connection` | `prepareStatement(sql, type, concurrency, holdability)` | Requests specific holdability for a `PreparedStatement` |
| `Connection` | `prepareCall(sql, type, concurrency, holdability)` | Requests specific holdability for a `CallableStatement` |
| `Statement` | `getResultSetHoldability()` | Inspects the holdability of `ResultSet`s created by the statement |
| `ResultSet` | `getHoldability()` | Inspects the holdability of the current result set |

`type` and `concurrency` are **separate** parameters:

- `ResultSet.TYPE_FORWARD_ONLY`: typically iterates forward with `next()`.
- `ResultSet.TYPE_SCROLL_INSENSITIVE`: supports cursor movement and its own data-change sensitivity, if supported by the driver.
- `ResultSet.CONCUR_READ_ONLY`: read-only.
- `ResultSet.CONCUR_UPDATABLE`: updatable through the ResultSet under conditions allowed by the DBMS/driver.

**Holdability is neither scrollability nor concurrency.** A `ResultSet` can be forward-only and read-only yet held across commit. Do not assume that individual support for each feature guarantees every combination `type + concurrency + holdability` is supported.

### 3.1. Checking Before Requesting

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

// Assumes connection is already open.
DatabaseMetaData metadata = connection.getMetaData();

int driverDefault = metadata.getResultSetHoldability();
int connectionDefault = connection.getHoldability();

boolean canHold = metadata.supportsResultSetHoldability(
        ResultSet.HOLD_CURSORS_OVER_COMMIT);
boolean canClose = metadata.supportsResultSetHoldability(
        ResultSet.CLOSE_CURSORS_AT_COMMIT);

System.out.printf(
        "metadataDefault=%d, connectionDefault=%d, hold=%s, close=%s%n",
        driverDefault, connectionDefault, canHold, canClose);
```

In many systems, drivers report at least one supported mode, yet you should not guess whether the default is `HOLD_CURSORS_OVER_COMMIT` or `CLOSE_CURSORS_AT_COMMIT`. Inspect the **actual connection**.

`supportsResultSetHoldability(...) == true` is a sensible pre-check before configuring; however, calling `prepareStatement(...)` with a given type/concurrency combination can still fail, be adjusted by the driver, or have specific restrictions. Check actual holdability on `Statement`/`ResultSet` and run integration tests.

## 4. Configuring on `Connection` vs. Per Statement?

### 4.1. Setting the Default at the Connection Level

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;

// Only modify settings on a connection owned by the application.
int previousHoldability = connection.getHoldability();
try {
    connection.setHoldability(ResultSet.HOLD_CURSORS_OVER_COMMIT);

    // Statements created afterward can use this default holdability.
    // Perform necessary JDBC operations...
} finally {
    connection.setHoldability(previousHoldability);
}
```

Changing holdability on the connection **is not a reliable way to retroactively alter** the mode of already open `ResultSet`s. Set it before creating the statement/cursor.

When using `DataSource` and a connection pool, be extra careful: `setHoldability` mutates the **state of the borrowed connection**. Returning a connection to the pool without restoring it can leave subsequent callers with unexpected holdability. Some pools reset connection attributes automatically, yet an application must not rely on that without knowing the pool's contract.

If `setHoldability(...)` or the restoration in `finally` throws `SQLException`, handle it so it does not mask the original business exception and avoid continuing to use a connection in an unknown state.

### 4.2. Specifying When Preparing the Statement

To minimize mutating connection state, specifying directly on the statement is usually preferable:

```java
import java.sql.PreparedStatement;
import java.sql.ResultSet;

try (PreparedStatement ps = connection.prepareStatement(
        "SELECT order_id, order_status FROM sales_orders ORDER BY order_id",
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY,
        ResultSet.HOLD_CURSORS_OVER_COMMIT)) {

    System.out.println(ps.getResultSetHoldability());
    // Call executeQuery() and read ResultSet within the statement scope.
}
```

This approach fits better when only **one query** must survive commit while other queries keep using the connection's default. Even so, verify that the driver truly supports the four-argument overload and the requested cursor type.

## 5. Sample Data for Verification Examples

Sample SQL creating a table using common relational syntax; depending on your DBMS, `DECIMAL`, `VARCHAR`, or insert syntax may need adjustments:

```sql
CREATE TABLE sales_orders (
    order_id BIGINT PRIMARY KEY,
    order_status VARCHAR(16) NOT NULL,
    amount DECIMAL(18, 2) NOT NULL
);

INSERT INTO sales_orders (order_id, order_status, amount)
VALUES (101, 'PAID', 125.00);

INSERT INTO sales_orders (order_id, order_status, amount)
VALUES (102, 'PAID', 75.50);

INSERT INTO sales_orders (order_id, order_status, amount)
VALUES (103, 'PENDING', 19.99);

INSERT INTO sales_orders (order_id, order_status, amount)
VALUES (104, 'PAID', 250.00);
```

We want to read rows sequentially by `order_id` and **commit after reading the first two rows**. When `HOLD_CURSORS_OVER_COMMIT` is supported, the expectation is to continue reading rows `103` and `104` from the same `ResultSet`.

Note: this example uses a **read-only** transaction to highlight cursor lifecycle. In real applications, there should be a concrete business reason before deliberately committing mid-read.

## 6. Complete JDBC Example: Committing and Continuing to Iterate `ResultSet`

The Java 17+ example below uses a configured `DataSource` with a DBMS and driver **verified to support `HOLD_CURSORS_OVER_COMMIT`**. It does not assume every driver behaves identically.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import javax.sql.DataSource;

public final class HoldabilityExample {
    private final DataSource dataSource;

    public HoldabilityExample(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void readAcrossCommit() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData metadata = connection.getMetaData();
            int hold = ResultSet.HOLD_CURSORS_OVER_COMMIT;

            if (!metadata.supportsResultSetHoldability(hold)) {
                throw new SQLFeatureNotSupportedException(
                        "Driver/DBMS does not support holding ResultSet over commit");
            }

            boolean originalAutoCommit = connection.getAutoCommit();
            if (!originalAutoCommit) {
                throw new SQLException(
                        "Example expects a Connection without an active transaction");
            }

            boolean manualTransaction = false;
            boolean commitInvoked = false;
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                connection.setAutoCommit(false);
                manualTransaction = true;

                String sql = """
                        SELECT order_id, order_status, amount
                        FROM sales_orders
                        ORDER BY order_id
                        """;

                try (PreparedStatement statement =
                             connection.prepareStatement(
                                     sql,
                                     ResultSet.TYPE_FORWARD_ONLY,
                                     ResultSet.CONCUR_READ_ONLY,
                                     hold)) {

                    if (statement.getResultSetHoldability() != hold) {
                        throw new SQLFeatureNotSupportedException(
                                "Statement does not have desired holdability");
                    }

                    try (ResultSet rs = statement.executeQuery()) {
                        if (rs.getHoldability() != hold) {
                            throw new SQLFeatureNotSupportedException(
                                    "ResultSet does not have desired holdability");
                        }

                        // Read at most two rows while transaction is open.
                        for (int i = 0; i < 2 && rs.next(); i++) {
                            printOrder(rs);
                        }

                        // This is the holdability verification point.
                        commitInvoked = true;
                        connection.commit();
                        transactionEnded = true;

                        // Still the same ResultSet, no re-running executeQuery().
                        while (rs.next()) {
                            printOrder(rs);
                        }
                    }
                }
            } catch (SQLException | RuntimeException failure) {
                primaryFailure = failure;

                // Only roll back automatically if we have not entered the commit phase.
                if (manualTransaction
                        && !transactionEnded
                        && !commitInvoked) {
                    try {
                        connection.rollback();
                        transactionEnded = true;
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;
            } finally {
                // If commit() threw an error, the outcome may be uncertain.
                // Do not set autoCommit=true when the transaction has not ended.
                if (manualTransaction && transactionEnded) {
                    try {
                        connection.setAutoCommit(originalAutoCommit);
                    } catch (SQLException resetFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }
    }

    private static void printOrder(ResultSet rs) throws SQLException {
        long id = rs.getLong("order_id");
        String status = rs.getString("order_status");
        BigDecimal amount = rs.getBigDecimal("amount");

        System.out.printf(
                "id=%d, status=%s, amount=%s%n",
                id, status, amount.toPlainString());
    }
}
```

Usage:

```java
HoldabilityExample example = new HoldabilityExample(dataSource);
example.readAcrossCommit();
```

With the sample data and a driver properly honoring the cursor-holding contract, the output looks like:

```text
id=101, status=PAID, amount=125.00
id=102, status=PAID, amount=75.50
-- connection.commit() happens here --
id=103, status=PENDING, amount=19.99
id=104, status=PAID, amount=250.00
```

The comment line about `commit` only marks where it happens in the program, not an actual line printed by `printOrder`.

**Design points to note:**

1. `DataSource.getConnection()` is called once; `PreparedStatement` and `ResultSet` live within the same connection lifecycle.
2. `setAutoCommit(false)` starts manual transactions so `commit` mid-iteration is an intentional boundary rather than auto-committing per statement.
3. Uses `TYPE_FORWARD_ONLY + CONCUR_READ_ONLY + HOLD_CURSORS_OVER_COMMIT` for a pure read query. Both `Statement` and `ResultSet` have their holdability verified.
4. The code reads two rows before `commit`, then continues reading the **same `ResultSet`**. This step is what distinguishes a holdable cursor from re-running the SELECT.
5. `try-with-resources` still **must close** `ResultSet` and `PreparedStatement`, even when the ResultSet is held across commit.
6. If an error occurs **before the commit phase**, such as `executeQuery()` throwing, the pattern rolls back the open transaction.
7. If `commit()` is called and throws a connection error, **do not assume it did not commit**. The pattern treats state as indeterminate and does not restore `autoCommit` in that case.

If `rs.next()` throws **after commit has succeeded**, the old transaction's changes are already complete; `rollback` cannot "undo" the prior commit. Close remaining resources, log the contextual error, and decide via a separate mechanism whether to retry the workflow. This read-only example has no data mutations needing idempotency.

## 7. What Happens If `CLOSE_CURSORS_AT_COMMIT` Is Requested?

Change the fourth argument when creating the statement:

```java
try (PreparedStatement statement = connection.prepareStatement(
        "SELECT order_id FROM sales_orders ORDER BY order_id",
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY,
        ResultSet.CLOSE_CURSORS_AT_COMMIT);
     ResultSet rs = statement.executeQuery()) {

    if (rs.next()) {
        System.out.println(rs.getLong(1));
    }

    connection.commit();

    // Must not continue calling rs.next() on a ResultSet closed at commit.
    // To continue reading, use a new query and a way to identify the next position.
}
```

This snippet assumes `connection` is in `autoCommit=false` mode and the CLOSE mode is supported by the driver. The `ResultSet` must close at the commit boundary per this holdability semantics. Do not treat `ResultSet.isClosed()` as a way to "preserve the cursor": it only reports closed status, not recovering unread data or position.

For applications that do not need to read across commits, `CLOSE_CURSORS_AT_COMMIT` can make resource lifetimes clearer and reduce the risk of forgetting to close cursors after a completed transaction. However, do not rely on this policy as a replacement for `try-with-resources`.

## 8. Holdability Is Distinct from `fetchSize`, Streaming, and Scrollability

Three commonly confused attributes:

| Attribute | Question answered | Example API |
| --- | --- | --- |
| **Holdability** | Does the cursor survive after `commit`? | `HOLD_CURSORS_OVER_COMMIT`, `CLOSE_CURSORS_AT_COMMIT` |
| **Fetch size** | How many rows is the driver hinted to fetch per round-trip? | `Statement.setFetchSize(int)` |
| **ResultSet type** | Can the cursor only move forward or scroll forward/backward? | `TYPE_FORWARD_ONLY`, `TYPE_SCROLL_INSENSITIVE`, `TYPE_SCROLL_SENSITIVE` |

Example:

```java
try (PreparedStatement statement = connection.prepareStatement(
        "SELECT order_id FROM sales_orders ORDER BY order_id",
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY,
        ResultSet.HOLD_CURSORS_OVER_COMMIT)) {

    statement.setFetchSize(100);
    // 100 is a hint for number of ROWS per fetch, not "hold 100 rows across commit".
    try (ResultSet rs = statement.executeQuery()) {
        // ...
    }
}
```

A driver may support holdability by **materializing** the remaining results before or at commit rather than keeping a live server-side cursor intact. That impacts memory, temporary storage, and latency. Conversely, a driver streaming via server-side cursors may have specific restrictions at commit. **Do not use `setFetchSize(100)` as a streaming guarantee** and do not infer low memory cost solely from `HOLD_CURSORS_OVER_COMMIT`.

A `TYPE_SCROLL_INSENSITIVE` cursor may use client-side buffering to scroll, yet that does not automatically mean it survives commit; conversely, `TYPE_FORWARD_ONLY` can still be holdable if supported by the driver. Test each actual combination.

## 9. Holdability Does Not Preserve Transaction Isolation

This is a common pitfall when building long-running reports. **Once `commit()` succeeds, the old transaction has ended.** Even if the `ResultSet` remains readable, subsequent rows are not necessarily protected by the locks, snapshot, or isolation of the prior transaction.

Two-transaction example:

```text
Transaction A: SELECT orders and open a holdable ResultSet.
Transaction A: read order_id 101, 102.
Transaction A: COMMIT. ResultSet remains open.

Transaction B: UPDATE status of order 103 then COMMIT.

Transaction A: continue next() to order 103.
```

Which `order_status` A sees for order 103 depends on how the **driver/DBMS implements held result sets** and when data was fetched/materialized. You must not promise A definitely sees the value before or after transaction B.

Likewise, data inside a held cursor **does not automatically reflect new rows inserted after commit**. If business logic needs to view the latest data, execute a fresh query under an appropriate isolation level.

If you need a **consistent snapshot across multiple pages** or want to guarantee an immutable set of rows, holdability alone is not enough. Other options include:

- Holding a read-only transaction with an appropriate isolation/snapshot level **for an acceptable duration** (at the cost of holding resources).
- Freezing a data watermark or stable ID list in a report-export table, then processing across multiple transactions.
- Keyset pagination on ordered keys while accepting a well-defined consistency model.

Holdability is also not a **row-locking** mechanism to prevent other transactions from updating data. Committing releases the prior transaction's locks; do not use a held ResultSet as if it were a `SELECT ... FOR UPDATE` protecting rows past commit.

## 10. Driver and DBMS Limitations

JDBC supplies a standard API, while the driver/DBMS decides how cursors are implemented:

| DBMS / driver | What to verify |
| --- | --- |
| **PostgreSQL / pgJDBC** | Server cursors, transaction mode, `fetchSize`, cursor holding support; do not infer support solely from PostgreSQL's `DECLARE CURSOR WITH HOLD` SQL syntax |
| **MySQL / Connector/J** | Driver may buffer `ResultSet` or use special streaming modes; check holdability support per fetch mode |
| **Oracle JDBC** | Result set types, server cursors, statement resources, and commit behavior; test on the exact driver and version |
| **SQL Server JDBC** | Server/client cursors, result buffering, concurrency, and holdability; inspect metadata instead of assuming |
| **SQLite JDBC** | ResultSet mechanics, transactions, and holdability support of the specific driver; do not assume a server cursor survives commit |

**Important:** A DBMS having a SQL feature akin to "cursor WITH HOLD" does not prove its JDBC driver supports `ResultSet.HOLD_CURSORS_OVER_COMMIT` for every query. Conversely, a driver might maintain iteration across commit by buffering data on the client.

The proper workflow is **inspect `DatabaseMetaData` → request holdability when creating the statement → read back actual holdability → test across commit**. In production, do not call `rs.next()` after commit to discover driver capability by trial and error and then ignore an `SQLException` mid-stream.

## 11. Resource Management When Cursors Survive Commit

A holdable `ResultSet` does not mean it can be kept forever at zero cost:

1. **Must still close `ResultSet`:** use `try-with-resources`, especially when exiting iteration early due to business conditions.
2. **Keep `Statement` open:** if the statement owning the cursor is closed, the cursor may close with it; do not return a `ResultSet` from a repository and immediately close the `Statement`.
3. **Keep `Connection` open:** holdability does not allow passing a `ResultSet` around after returning the connection to the pool.
4. **Watch server resources:** cursors may hold handles, buffers, temporary files, or DBMS session resources even after the prior transaction commits.
5. **Do not share a `ResultSet` across threads:** concurrent interaction on a single cursor/connection is generally not thread-safe.
6. **Do not mix updates via `ResultSet` carelessly:** holdability with `CONCUR_UPDATABLE` may be restricted, and post-commit update behavior must be verified separately.

With a JDBC connection pool, holding a connection open while reading a long report can reduce available connections for other requests. In practice, holding a cursor across commit **does not** release the connection; it only alters the lifecycle of the `ResultSet`.

### Note When Processing Multiple Results

A `CallableStatement` can return multiple `ResultSet`s or update counts. Calls to `getMoreResults()` may close previous results per API mode, unless using the overload specifying a result-keeping policy supported by the driver. That is a **different** lifecycle issue from holdability across commit.

Similarly, `Statement.closeOnCompletion()` can automatically close a statement when all dependent ResultSets close; do not rely on holding a cursor across commit to keep a statement from closing under that mechanism.

## 12. When Holdability Is Unsupported: Keyset Pagination

If the driver does not support `HOLD_CURSORS_OVER_COMMIT`, do not try to force a closed `ResultSet` to keep calling `next()`. Instead, split processing into **multiple small queries**. A common strategy is *keyset pagination*:

```sql
-- PostgreSQL/MySQL dialect example: LIMIT ?.
-- order_id is a unique ordered key.
SELECT order_id, order_status, amount
FROM sales_orders
WHERE order_id > ?
ORDER BY order_id
LIMIT ?;
```

On each call, the first parameter is `lastSeenOrderId` and the second is the page size. Read the whole page, close `ResultSet` and statement, and open a new query. **Do not hold a JDBC cursor alive across commits.**

Repository example (Java 17+):

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderPageReader {
    public record Order(long id, String status, BigDecimal amount) {}

    private final DataSource dataSource;

    public OrderPageReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<Order> readNext(long lastSeenId, int pageSize)
            throws SQLException {
        if (pageSize <= 0 || pageSize > 1000) {
            throw new IllegalArgumentException("pageSize must be between 1 and 1000");
        }

        String sql = """
                SELECT order_id, order_status, amount
                FROM sales_orders
                WHERE order_id > ?
                ORDER BY order_id
                LIMIT ?
                """;

        List<Order> page = new ArrayList<>();
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, lastSeenId);
            ps.setInt(2, pageSize);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    page.add(new Order(
                            rs.getLong("order_id"),
                            rs.getString("order_status"),
                            rs.getBigDecimal("amount")));
                }
            }
        }
        return page;
    }
}
```

Loop invocation: fetch the first page with `lastSeenId=0`, finish processing, set `lastSeenId` to the last row's ID to fetch the next page, and stop when a page is empty. Each page can use its own connection; check dialect/driver compatibility for `LIMIT ?` if targeting another DBMS.

**Important trade-off:** multi-transaction pagination can observe data changes occurring between pages. An increasing `order_id` key and `> lastSeenId` filter reduce duplicate reads when new records are appended, yet do not create an absolute snapshot. If a report needs a fixed dataset, bound it to a stable *high-water mark* or persist the list of IDs to process at the start.

## 13. Testing Holdability Across Two Commit Boundaries

Integration tests must use a **real driver/DBMS**, not merely a mocked `ResultSet`, because some drivers buffer results or fail to support the requested result set combination.

| Test case | Action | Expectation |
| --- | --- | --- |
| HOLD supported | `supportsResultSetHoldability(HOLD...)` | `true` before requesting; still must test actual behavior |
| HOLD across commit | Read two rows, `commit()`, call `next()` | Continues reading the same ResultSet if driver honors it |
| CLOSE at commit | Create `CLOSE_CURSORS_AT_COMMIT`, read two rows, commit | ResultSet is no longer valid for iteration |
| HOLD unsupported | Driver reports unsupported or rejects statement creation | Application fails clearly or falls back to pagination |
| Statement closed early | Close `PreparedStatement` before reading further | Must not continue using the dependent ResultSet |
| Connection closed early | Close/return `Connection` to pool | Must not continue using the ResultSet |
| Rollback | Open ResultSet, `rollback()`, check state | Do not rely on HOLD to assume the cursor stays alive |
| Reading while data changes | Another transaction updates after commit | Verify driver data semantics; do not assume snapshot consistency |
| Scrollable / updatable ResultSet | Add `TYPE_SCROLL_INSENSITIVE` or `CONCUR_UPDATABLE` | Test each combination's support |
| Many rows | Read to end after commit | Verify correct order, resources, and memory cost |
| Error mid-read | Driver throws I/O/SQL error mid-stream | Resources are closed; partial results not falsely reported as success |

A concrete verification test: set up the four-row table from Section 5, create a holdable cursor, read two rows, `commit()`, read the remaining two rows, and compare the ID list `[101, 102, 103, 104]`. Run the same test with `CLOSE_CURSORS_AT_COMMIT` to verify the opposite behavior. Do not look only at `Statement.getResultSetHoldability()` and skip testing post-commit behavior.

In concurrency tests, use two connections: A opens a cursor and commits, B edits data, and A continues reading. What A observes reflects the driver/DBMS behavior at the tested isolation level and configuration, not a universal property of all held cursors.

## 14. Implementation Checklist

Before introducing holdability into a JDBC application:

1. **Determine whether reading across commit is genuinely needed.** If the entire ResultSet is processed before commit, HOLD mode usually brings no benefit.
2. **Check support:** `DatabaseMetaData.supportsResultSetHoldability(...)` and defaults via `getResultSetHoldability/getHoldability`.
3. **Choose the right cursor type:** `TYPE_FORWARD_ONLY`, `CONCUR_READ_ONLY` when reading sequentially; request scroll/updatable only when genuinely needed.
4. **Set holdability before execution:** use the `prepareStatement(..., holdability)` overload or `Connection.setHoldability(...)` defaults with proper restoration.
5. **Check actual values:** `Statement.getResultSetHoldability()` and `ResultSet.getHoldability()`; test reading after `commit`.
6. **Do not misunderstand consistency:** holdability does not preserve transaction snapshots, locks, isolation, or fresh-data semantics.
7. **Close resources in order:** `ResultSet`, `Statement`, and `Connection`; do not return a cursor beyond connection scope.
8. **Consider performance:** `fetchSize` is only a hint, and the driver may buffer/materialize data to hold a cursor across commit.
9. **Have a fallback:** keyset pagination or splitting into independent read units if the driver does not support HOLD.
10. **Measure on the real driver:** test commit, rollback, large row counts, connection pool behavior, and error scenarios.

**Key takeaway:** `HOLD_CURSORS_OVER_COMMIT` and `CLOSE_CURSORS_AT_COMMIT` determine the lifecycle of a `ResultSet` at `Connection.commit()` time. They do not replace transaction management, data consistency, or closing resources. Request holdability at the proper JDBC API level, verify support on your DBMS/driver, and proactively switch to pagination if cursors cannot be held safely across commits.
