# Reusing `PreparedStatement` and Managing Stale Parameter Values in JDBC

In the **Parameterized Queries** chapter, `PreparedStatement` is the core tool of **JDBC (Java Database Connectivity API for relational database access)** when you need to execute the same SQL template with multiple sets of values. Instead of creating a new `PreparedStatement` for every record or search, an application can prepare the SQL statement once, **rebind parameters**, and execute it multiple times on the same object.

Reuse helps by reducing object allocations and potentially leveraging statement preparation or caching mechanisms in the JDBC driver and database. However, it comes with an easily overlooked rule: **bound parameter values typically persist for subsequent executions until replaced or cleared**.

If a loop, `if` branch, or subsequent request fails to bind every parameter, the SQL statement can accidentally reuse **stale values** and return incorrect results. This logic bug is especially critical for authorization parameters, customer IDs, or tenant IDs.

This lesson explains when to reuse a `PreparedStatement`, how to bind and clear parameter values safely, the difference between `clearParameters()` and `clearBatch()`, and lifecycle, transaction, and concurrency boundaries.

## 1. What does `PreparedStatement` hold?

`PreparedStatement` extends `Statement` and is tied to an SQL template containing `?` parameter slots:

```java
String sql = """
        SELECT id, name, status
        FROM orders
        WHERE customer_id = ? AND status = ?
        ORDER BY id
        """;

PreparedStatement ps = connection.prepareStatement(sql);
```

This example has two **parameter markers**, numbered starting from **1**:

- Position `1`: `customer_id`.
- Position `2`: `status`.

Calls like `setLong(1, ...)` and `setString(2, ...)` bind values by position. The JDBC driver is responsible for transmitting bound values as parameters rather than requiring the application to concatenate them into an SQL string.

You can visualize the object as a structure containing:

| Part | Contents | When Reused |
| --- | --- | --- |
| SQL template | `SELECT ... WHERE customer_id = ? AND status = ?` | Remains fixed throughout the `PreparedStatement` lifecycle. |
| Parameter at position 1 | Current `customer_id` value. | Can be overwritten with `setLong(1, ...)`. |
| Parameter at position 2 | Current `status` value. | Can be overwritten with `setString(2, ...)`. |
| Statement settings | Timeout, fetch size, max rows, etc., depending on API/driver. | Have their own state; not automatically reset with parameters. |
| Current `ResultSet` | Results from the most recent execution, if any. | Must be read and closed before re-executing to avoid losing results. |

### Lifecycle diagram

```mermaid
flowchart TD
    A[Connection is open] --> B[prepareStatement SQL template]
    B --> C[Bind all parameters for run 1]
    C --> D[executeQuery or executeUpdate]
    D --> E[Read and close ResultSet if any]
    E --> F{More executions?}
    F -- Yes --> G[Overwrite all parameters for next run]
    G --> D
    F -- No --> H[Close PreparedStatement]
    H --> I[Return or close Connection per lifecycle]
```

**Note:** "Prepared SQL" does not necessarily mean the server immediately compiles and caches an execution plan at `prepareStatement()`. Some drivers prepare client-side, some prepare server-side, and some wait until execution or rely on thresholds and configuration. Actual performance gains must be measured in your specific environment.

## 2. How are stale parameter values retained?

Under standard JDBC usage, after calling `setXXX()`, a parameter value remains active for the next execution unless the application assigns another value or calls `clearParameters()`.

Consider the same SQL statement:

```sql
SELECT id, name
FROM orders
WHERE customer_id = ? AND status = ?;
```

Java operations:

```java
ps.setLong(1, 1001L);
ps.setString(2, "NEW");
readRows(ps.executeQuery());

ps.setLong(1, 1002L);
readRows(ps.executeQuery());
```

`readRows(...)` above is an illustrative helper to read and close a `ResultSet`, not a built-in JDBC API. On the second run, the code only updates position 1; position 2 **is still `"NEW"`**. The effective query will search with `customer_id = 1002 AND status = 'NEW'`.

State tracking table:

| Moment | Parameter 1 (`customer_id`) | Parameter 2 (`status`) | Query Will Search For |
| --- | --- | --- | --- |
| Just created `PreparedStatement` | Unbound | Unbound | Not ready to execute. |
| After first two `setXXX` calls | `1001` | `NEW` | Orders for customer 1001, status NEW. |
| First `executeQuery()` call | `1001` | `NEW` | Parameters remain active. |
| Only `setLong(1, 1002)` called | `1002` | **`NEW` from previous run** | Orders for customer 1002, status NEW. |
| `setString(2, "PAID")` called | `1002` | `PAID` | Orders for customer 1002, status PAID. |

There is no automatic "forgetting" of values after `executeQuery()`, `executeUpdate()`, or `execute()` that an application can rely on to avoid this bug.

### Practical consequences

- **Wrong data returned:** the new query still filters by the old condition.
- **Wrong data modified:** `UPDATE` or `DELETE` may run with stale `WHERE` parameters.
- **Cross-context data leaks:** if a tenant ID or authorization parameter is accidentally retained, the system may query the wrong scope.
- **Hard to catch in single-call tests:** the bug often only surfaces when the same object executes two or more times.

Therefore, always test **sequences of multiple executions**, not just a single successful call.

## 3. Safest rule: bind all parameters before every run

When reusing a `PreparedStatement`, the simplest and easiest-to-review rule is to **bind every placeholder for every execution**, even when a value matches the previous run.

Example fetching multiple order lists sequentially:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;

public final class OrderQueryLoop {
    public record Filter(long customerId, String status) {}

    public static void printOrders(
            Connection connection, List<Filter> filters) throws SQLException {

        String sql = """
                SELECT id, customer_id, status
                FROM orders
                WHERE customer_id = ? AND status = ?
                ORDER BY id
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            for (Filter filter : filters) {
                // Bind ALL parameters for the current run.
                ps.setLong(1, filter.customerId());
                ps.setString(2, filter.status());

                try (ResultSet rs = ps.executeQuery()) {
                    while (rs.next()) {
                        System.out.printf(
                                "order=%d, customer=%d, status=%s%n",
                                rs.getLong("id"),
                                rs.getLong("customer_id"),
                                rs.getString("status"));
                    }
                }
            }
        }
    }
}
```

This example uses **Java 16+** for `record` and Java 15+ for text blocks `"""`. On older Java versions, use a POJO class and regular string concatenation. The `orders` table and its columns are assumed to exist in the test database.

Key points:

1. Create the `PreparedStatement` once on an **open `Connection`**.
2. Before each `executeQuery()`, call both `setLong` and `setString`.
3. Read and close the `ResultSet` within each execution.
4. Close the `PreparedStatement` when the loop ends.
5. The `Connection` is managed by whoever passed it in; this method does not close a connection it **does not own**.

This adds a tiny amount of setter calls while preventing hard-to-diagnose bugs from stale parameter dependencies.

### Can you intentionally keep an invariant parameter?

Yes, if you clearly account for every position and lifecycle:

```java
// Within a single unit of work, tenantId is controlled and invariant.
ps.setLong(1, tenantId);

for (String status : statuses) {
    ps.setString(2, status);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Process results.
        }
    }
}
```

This is valid if parameter 1 is truly a **constant for the entire statement lifecycle**, bound before the loop, and no code can change it. Still, intentionally retaining parameters must be obvious and tightly controlled—especially for values involving permissions, tenants, or sensitive data.

In code with many branches, frequent requirement changes, or multiple maintainers, **rebinding all parameters on every execution** is usually far less risky than the negligible gain of skipping a few `setXXX()` calls.

## 4. Common bug: an `if` branch skips rebinding a parameter

Consider the SQL:

```sql
SELECT id, customer_id, status
FROM orders
WHERE customer_id = ? AND status = ?;
```

The following code has a bug:

```java
// WRONG example: does not guarantee the second parameter is updated.
ps.setLong(1, currentCustomerId);

if (newStatusFilter != null) {
    ps.setString(2, newStatusFilter);
}

try (ResultSet rs = ps.executeQuery()) {
    // Filter may still use status from the previous run.
}
```

If `newStatusFilter == null`, the `if` body does not run. On a previously used `PreparedStatement`, position 2 may still hold `"PAID"` or some value from the previous run.

### Why doesn't `setNull()` mean "skip this condition"?

Someone might try to patch the bug with:

```java
if (newStatusFilter == null) {
    ps.setNull(2, java.sql.Types.VARCHAR);
} else {
    ps.setString(2, newStatusFilter);
}
```

This **binds SQL `NULL` at position 2** and avoids reusing the old value, yet `status = NULL` does not mean "do not filter by status". In standard SQL, comparing with `NULL` using `=` yields *UNKNOWN*, so `WHERE` normally selects no rows.

If business logic requires **omitting the status filter when absent**, design the SQL condition accordingly.

### Solution A: use two explicit SQL templates

```java
String sqlWithStatus = """
        SELECT id, status FROM orders
        WHERE customer_id = ? AND status = ?
        """;

String sqlWithoutStatus = """
        SELECT id, status FROM orders
        WHERE customer_id = ?
        """;

if (statusFilter == null) {
    try (PreparedStatement ps = connection.prepareStatement(sqlWithoutStatus)) {
        ps.setLong(1, customerId);
        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                // Read orders without status filter.
            }
        }
    }
} else {
    try (PreparedStatement ps = connection.prepareStatement(sqlWithStatus)) {
        ps.setLong(1, customerId);
        ps.setString(2, statusFilter);

        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                // Read orders with status filter.
            }
        }
    }
}
```

Here `customerId` and `statusFilter` are application-provided values. Each path uses fixed SQL, binds all parameters, and processes results within valid resource scope.

### Solution B: write SQL supporting an optional filter

Some DBMSs support the form:

```sql
SELECT id, status
FROM orders
WHERE customer_id = ?
  AND (? IS NULL OR status = ?);
```

When using this form, **there are three placeholders** even though there are only two business values:

```java
ps.setLong(1, customerId);

if (statusFilter == null) {
    ps.setNull(2, java.sql.Types.VARCHAR);
    ps.setNull(3, java.sql.Types.VARCHAR);
} else {
    ps.setString(2, statusFilter);
    ps.setString(3, statusFilter);
}
```

The syntax/type of the placeholder inside `? IS NULL` may require an explicit cast on some drivers/databases, especially when the database cannot infer the parameter type. This pattern can also affect query optimization and index usage; choose based on your database and actual measurements.

**Key point:** however many `?` marks appear in the SQL, you must manage that exact number of positions. Having the same business value appear twice does not make JDBC share a placeholder.

## 5. What is `clearParameters()` for?

JDBC provides:

```java
preparedStatement.clearParameters();
```

This method **clears the current parameter values** of the `PreparedStatement`. An important purpose is releasing resources held by the driver for parameter values—such as large payloads—early before the statement is reused or closed.

After calling `clearParameters()`, the application must **rebind all required parameters** before the next execution.

Example:

```java
String sql = "SELECT id FROM orders WHERE customer_id = ? AND status = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 1001L);
    ps.setString(2, "NEW");

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong(1));
        }
    }

    // Drop the existing parameter set.
    ps.clearParameters();

    // Rebind the complete new parameter set.
    ps.setLong(1, 1002L);
    ps.setString(2, "PAID");

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong(1));
        }
    }
}
```

In this style, `clearParameters()` marks a clear boundary between two sets of values. Still, if you already proactively **bind every parameter on every run**, calling `clearParameters()` before each execution is generally **not required**.

### What `clearParameters()` does NOT do

| Misconception | Reality |
| --- | --- |
| `clearParameters()` removes `?` marks from the SQL. | No. The SQL template remains intact. |
| It sets all parameters to SQL `NULL`. | No. Values are cleared; to bind `NULL`, call a setter such as `setNull()`. |
| It closes the `PreparedStatement`. | No. The statement stays open and can be bound and executed again. |
| It automatically frees all `ResultSet`s. | Do not rely on it for `ResultSet` management; close `ResultSet`s properly. |
| It clears batches queued via `addBatch()`. | No. That is the responsibility of `clearBatch()`. |
| It swaps SQL or re-prepares the statement. | No. It only affects the current parameter values. |
| It re-executes the SQL automatically. | No. You must call `executeQuery()`, `executeUpdate()`, or `execute()` separately. |

If after `clearParameters()` the application binds only some parameters and executes, the driver typically throws an error for missing required values. That can help surface *missing bind* bugs, though it **does not replace the discipline of binding all parameters**.

### Large values or streaming cases

For BLOB/CLOB or stream parameters, the driver may hold buffers, streams, or resources during binding/execution. `clearParameters()` may help release parameter resources early under the JDBC contract, though the extent and timing depend on the driver. Never assume `clearParameters()` closes an `InputStream` owned by your application; check driver documentation and **close application-owned streams according to their own lifecycle**.

## 6. Binding `NULL` properly and distinguishing "unbound"

In JDBC, **"no value bound yet"** and **"bound SQL `NULL`"** are two distinct states.

| State | Example | Meaning |
| --- | --- | --- |
| Unbound | Created statement, haven't called setter for position 2. | No valid value exists for that parameter on this execution. |
| Normal value bound | `ps.setString(2, "NEW")` | Position 2 holds `"NEW"`. |
| SQL `NULL` bound | `ps.setNull(2, Types.VARCHAR)` | Position 2 holds `NULL` with the required SQL type. |
| Parameters cleared | `ps.clearParameters()` | Current values are no longer bound; must rebind before executing. |

Example updating a nullable `note` column:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;

public final class OrderNoteUpdater {
    public static int updateNote(
            Connection connection, long orderId, String note)
            throws SQLException {

        String sql = "UPDATE orders SET note = ? WHERE id = ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            if (note == null) {
                ps.setNull(1, Types.VARCHAR);
            } else {
                ps.setString(1, note);
            }

            ps.setLong(2, orderId);
            return ps.executeUpdate();
        }
    }
}
```

In both `if` branches, position **1 is always bound**. Position **2 is always bound** from `orderId`. Here `note == null` means **updating the `note` column to SQL `NULL`**, a business meaning quite different from "leave the note column unchanged".

`setObject(index, null, sqlType)` is also an option when you need an explicit SQL type. `Types.VARCHAR` is only suitable if the column and driver expect that type; `Types.TIMESTAMP`, `Types.BIGINT`, `Types.DECIMAL`, and others must match the actual data.

**Do not automatically use `setString(index, null)` for every type** assuming all drivers treat it identically. Especially for `NULL` parameters, specifying the SQL type avoids data-type ambiguity.

## 7. Reusing in an `INSERT`/`UPDATE` loop

A clear benefit of `PreparedStatement` is reusing one DML template across many rows:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;

public final class PriceUpdates {
    public record PriceChange(long productId, BigDecimal newPrice) {}

    public static int updatePrices(
            Connection connection, List<PriceChange> changes)
            throws SQLException {

        String sql = "UPDATE products SET price = ? WHERE id = ?";
        int totalRows = 0;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            for (PriceChange change : changes) {
                // Every iteration binds BOTH parameters.
                ps.setBigDecimal(1, change.newPrice());
                ps.setLong(2, change.productId());

                totalRows += ps.executeUpdate();
            }
        }

        return totalRows;
    }
}
```

This example uses Java 16+ `record`. The code assumes `products.id` is a unique key, test data is valid, price is `DECIMAL`-compatible, and `newPrice()` is non-null.

If all updates must succeed or fail together, place them inside a shared **transaction**. Reusing a `PreparedStatement` **does not automatically wrap multiple `executeUpdate()` calls into one transaction** when the connection has `autoCommit=true`.

### Should you reuse in every situation?

Not necessarily. For a one-off statement, creating the statement inside `try-with-resources` is usually enough. When reusing many times, benefits can include fewer object allocations, optimized driver code paths, and database statement caching/preparation. Still, actual speedup depends on the driver, iteration count, SQL, server, and configuration.

If the SQL structure changes completely between iterations (e.g., column count or table name changes), the existing `PreparedStatement` cannot swap its SQL template via setters. You must prepare a new statement for the new SQL.

## 8. How must the previous run's `ResultSet` be handled?

When running multiple queries with the **same `PreparedStatement`**, the application should **read and close the previous `ResultSet` before calling `executeQuery()` again**.

Under standard `Statement` rules, a statement maintains at most one open `ResultSet` at a time; a new execution call may **implicitly close the current `ResultSet`**. Keeping an old `ResultSet` and continuing to iterate it after re-executing the statement is unsafe design.

Example to **avoid**:

```java
ResultSet first = ps.executeQuery();

ps.setLong(1, anotherId);
ResultSet second = ps.executeQuery();

// first may have been closed by the second executeQuery call.
while (first.next()) {
    // Lifecycle error or invalid read.
}
```

Correct approach:

```java
ps.setLong(1, firstId);
try (ResultSet first = ps.executeQuery()) {
    while (first.next()) {
        // Read all data from run 1.
    }
}

ps.setLong(1, secondId);
try (ResultSet second = ps.executeQuery()) {
    while (second.next()) {
        // Read all data from run 2.
    }
}
```

If business logic genuinely needs two open result sets simultaneously, consider two separate `PreparedStatement`s (and verify driver/connection support), or materialize the first run's rows into a DTO/list before running the next.

### Each `PreparedStatement` can have its own settings

Calls like `setFetchSize()`, `setQueryTimeout()`, and `setMaxRows()` affect the **statement**, not the bound values of `?`. `clearParameters()` does not reset these statement settings. When reusing a statement, know which settings persist so a subsequent run does not accidentally inherit limits from an earlier run.

## 9. `addBatch()` and how it differs from `clearBatch()`

Reusing `PreparedStatement` is also essential for **batched** write operations. Instead of calling `executeUpdate()` per row, bind parameters, call `addBatch()` repeatedly, then execute with `executeBatch()`.

Example:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;

public final class BatchInsertExample {
    public record Item(long id, String name, int quantity) {}

    public static void insertItems(
            Connection connection, List<Item> items) throws SQLException {

        String sql = """
                INSERT INTO inventory (id, name, quantity)
                VALUES (?, ?, ?)
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            for (Item item : items) {
                // Bind the full parameter set for EACH batch entry.
                ps.setLong(1, item.id());
                ps.setString(2, item.name());
                ps.setInt(3, item.quantity());

                ps.addBatch();
            }

            int[] counts = ps.executeBatch();
            System.out.println("Batch commands reporting counts: "
                    + counts.length);
        }
    }
}
```

This example uses Java 16+ for `record` and Java 15+ for text blocks. `inventory` must be a table with matching columns.

In this model:

- `setXXX()` updates the **current parameter set**.
- `addBatch()` queues **one execution with the configured parameter set** into the batch list.
- `executeBatch()` instructs the driver to process the queued entries, returning an `int[]` array of update counts or special status codes.
- `clearBatch()` clears **queued batch commands you no longer want to execute**.
- `clearParameters()` clears the **current parameter values**, and is **not** a way to cancel queued batches.

### Comparing `clearParameters()` and `clearBatch()`

| Method | What It Affects | What Not to Assume |
| --- | --- | --- |
| `clearParameters()` | Clears currently bound parameter values on `PreparedStatement`. | Does not cancel entries added via `addBatch()`. |
| `clearBatch()` | Clears the statement's accumulated batch list. | Does not guarantee clearing currently bound parameter values. |
| `executeBatch()` | Executes the batch and returns result counts. | Does not make statements atomic as a transaction unless transactions are configured. |
| `close()` | Ends statement use and releases associated resources. | Does not substitute for `commit()` or `rollback()`. |

Within each `addBatch()` loop iteration, **you must still bind all values for the current row**. Skipping a setter can cause the queued batch entry to carry over values from the previous iteration.

### Canceling a pending batch

```java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE inventory SET quantity = ? WHERE id = ?")) {

    ps.setInt(1, 5);
    ps.setLong(2, 1001L);
    ps.addBatch();

    // Business decision changed: do not execute the queued batch.
    ps.clearBatch();

    // To run another command, bind all parameters then addBatch again.
    ps.setInt(1, 7);
    ps.setLong(2, 1002L);
    ps.addBatch();

    ps.executeBatch();
}
```

Do not use `clearParameters()` in place of `clearBatch()` when you intend to discard queued batch commands.

### Batches, transactions, and errors

When a batch entry fails, JDBC may throw `BatchUpdateException`; depending on the driver, other entries may or may not have been attempted. `getUpdateCounts()` may contain special values such as `Statement.SUCCESS_NO_INFO` and `Statement.EXECUTE_FAILED`. Do not assume all entries succeeded if `executeBatch()` throws.

For a batch requiring business atomicity:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (PreparedStatement ps = connection.prepareStatement(
            "UPDATE inventory SET quantity = ? WHERE id = ?")) {

        for (Item item : items) {
            ps.setInt(1, item.quantity());
            ps.setLong(2, item.id());
            ps.addBatch();
        }

        ps.executeBatch();
        connection.commit();

    } catch (SQLException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
```

This snippet is illustrative: `dataSource` is a configured `javax.sql.DataSource`, and `items` is a list whose elements expose `id()` and `quantity()`. In production, verify the database supports transactions for the operation, inspect update counts per application contract, and account for uncertain commit states on connection loss. If an entry matches no row, `executeBatch()` may still succeed and return an update count of `0`; business validation remains necessary.

## 10. `PreparedStatement` must not be arbitrarily shared across threads

A `PreparedStatement` is an object with **mutable parameter state** tied to a single `Connection`. If two threads use the same statement without proper synchronization, one thread can overwrite parameters while the other is binding or executing.

For example, Thread A:

```text
A: setLong(1, 1001)
A: setString(2, "NEW")
```

While Thread B interleaves:

```text
B: setLong(1, 2002)
B: setString(2, "PAID")
A: executeQuery()  <-- Parameter set may have been overwritten by B
```

Do not rely on a driver "possibly tolerating it" to share a `PreparedStatement` across requests. In a web application with concurrent requests:

1. Use an appropriately pooled `DataSource` across the application.
2. Each unit of work **borrows a `Connection`** for its needed scope.
3. Create the `PreparedStatement` within that connection's scope.
4. Bind all parameters, execute, and close `ResultSet`.
5. Close the statement and return the connection to the pool when done.

**You can safely share a `String` SQL constant** across threads; it is an immutable pattern. Do not infer from that that you can also share the `PreparedStatement` object.

A `PreparedStatement` created from `Connection A` cannot be taken to `Connection B` for execution. Once a connection is closed or returned to the pool, keeping its statement for a later request is a lifecycle bug. If your pool or driver has a **statement cache**, let that mechanism manage it instead of holding JDBC objects beyond the borrowed connection's scope.

## 11. Performance: what does reuse save and where are its limits?

Reusing a `PreparedStatement` can reduce Java object allocations and some SQL parsing/preparation work, especially when running the same SQL many times. However, **there is no guarantee every driver prepares server-side once and reuses the same plan forever**.

Depending on the DBMS and driver:

- `prepareStatement()` may only create a client-side object or actually communicate with the server.
- A driver may switch to server-side prepared statements only after a number of executions or per configuration.
- The database may replan or optimize differently depending on parameter values.
- The driver or connection pool may have a statement cache, though it is not always enabled.
- Index quality, SQL design, returned row count, network, and transactions often dominate execution time over preparation.

### Comparison model

```text
Creating a new statement every run:
    prepare -> bind -> execute -> read results -> close
    prepare -> bind -> execute -> read results -> close
    prepare -> bind -> execute -> read results -> close

Reusing within the same scope:
    prepare
       -> bind set 1 -> execute -> read/close results
       -> bind set 2 -> execute -> read/close results
       -> bind set 3 -> execute -> read/close results
    close
```

This model shows reduced object creation. It **does not imply subsequent `execute` calls incur only pure SQL execution time**; the driver and database may still need to transmit/decode parameters, optimize, or perform other work.

### When are benefits worth measuring?

- Loops running an `INSERT`/`UPDATE` template many times.
- A unit of work repeating the same `SELECT` for many IDs.
- An application holding a borrowed pooled connection and reusing a statement within that unit of work.
- SQL with significant preparation cost where the driver offers useful caching/preparation.

Measure **throughput**, **p95/p99 latency**, prepare/execute counts, DB execution time, and resource usage; avoid judging solely by `prepareStatement()` call counts in source code.

## 12. When should you close or recreate a `PreparedStatement`?

A `PreparedStatement` should be closed when the unit of work ends, the SQL template changes, it is no longer needed, or the connection is about to close or return to the pool.

| Scenario | Recommended Decision | Reason |
| --- | --- | --- |
| Same SQL, many IDs in a loop | Reuse one statement within the loop scope. | Reduces prepare overhead and allows rebinding. |
| Each request has completely different SQL | Create statement for the request's SQL template. | Cannot swap SQL template using `setXXX()`. |
| Borrowed pooled connection for a request | Close statement before returning connection. | Preserves ownership and avoids holding handles past scope. |
| Need two `ResultSet`s open concurrently | Use separate statements or materialize results. | One statement normally manages one active result set. |
| Multiple concurrent threads/requests | Each execution scope uses its own statement. | Prevents parameter state contention. |
| Binding large LOBs/streams | Consider `clearParameters()` and closing associated resources promptly. | Can reduce buffer/stream retention time. |
| Need to cancel queued batch | Call `clearBatch()`. | `clearParameters()` does not discard batches. |

Keeping statements open indefinitely also has costs: the driver/server may hold handles, metadata, caches, or resources for them. Therefore, do not optimize by "preparing once for the entire application lifetime" when statements are tied to short-lived or changing connections.

## 13. Common errors and fixes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Second run returns results for previous status | Changed `customer_id` without rebinding `status`. | Bind all parameters on every run. |
| Data updated using an old ID | Forgot setter for a `WHERE` parameter. | Bind completely, verify row counts and transactions. |
| Calling `clearParameters()` then `executeQuery()` fails with missing parameter | Did not rebind all positions after clearing. | Rebind matching SQL order and placeholder count. |
| Bound `NULL` but query returns no rows | Used `column = NULL` in `WHERE`. | Use `IS NULL` or omit the filter in a separate SQL template. |
| `clearParameters()` called yet old batch still runs | Confused with `clearBatch()`. | Use the API matching the state you want to clear. |
| Cannot read previous run's `ResultSet` | Statement executed again and closed the old result set. | Read and close `ResultSet` before re-executing. |
| Two requests mix up parameters | Shared one stateful `PreparedStatement` across threads. | Scope statements per connection/request; never share directly. |
| `PreparedStatement` fails after connection returned to pool | Statement outlived its scope or connection no longer belongs to request. | Recreate statement from the active connection. |
| Wrong results when two `?` marks share one value | Bound only one position. | Bind every placeholder using 1-based indices. |
| Multiple prepares observed despite using one statement | Driver/server has its own prepare/cache policy. | Consult driver docs and measure before optimizing. |

### Can `ParameterMetaData` be used to count positions?

JDBC offers `PreparedStatement.getParameterMetaData()` and `ParameterMetaData.getParameterCount()`, though metadata support, type inference, and query cost vary across drivers. It is a diagnostic helper, **not a substitute for designing SQL and binding against a known contract**.

### Security

`PreparedStatement` separates **data values** from SQL structure when binding via `?`, reducing SQL injection risk. However, it does not replace **authorization checks**: if a tenant ID or permission parameter persists from an earlier request or comes from an untrusted source, unauthorized data access can still occur.

Always verify permissions against the active authenticated context, define clear statement ownership boundaries, avoid logging sensitive parameter values, and validate affected row counts for `UPDATE`/`DELETE`.

## 14. Complete example: multi-filter search and managing stale parameters

This example uses standard JDBC APIs, `DataSource`, and a repository method running the same SQL repeatedly. The `orders` table has at least `id`, `customer_id`, `status`, and `total_amount`. Java 11+ is used below (no `record` needed).

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderSearchService {
    private final DataSource dataSource;

    public OrderSearchService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void printOrdersForCustomers(
            long[] customerIds, String requiredStatus) throws SQLException {

        String sql = "SELECT id, customer_id, status, total_amount "
                   + "FROM orders WHERE customer_id = ? AND status = ? "
                   + "ORDER BY id";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            for (long customerId : customerIds) {
                // Do not depend on parameters from the previous iteration.
                ps.setLong(1, customerId);
                ps.setString(2, requiredStatus);

                try (ResultSet rs = ps.executeQuery()) {
                    while (rs.next()) {
                        System.out.printf(
                                "customer=%d order=%d status=%s amount=%s%n",
                                rs.getLong("customer_id"),
                                rs.getLong("id"),
                                rs.getString("status"),
                                rs.getBigDecimal("total_amount"));
                    }
                }
            }
        }
    }
}
```

**Preconditions for the example:** `dataSource` is configured with the proper JDBC driver, credentials, and URL; `requiredStatus` is a valid status, non-null when SQL uses `status = ?`; the caller is authorized to access the requested `customerIds`.

Key characteristics:

1. `PreparedStatement` is created **once** within a single connection's scope.
2. Each loop iteration rebinds **both `customer_id` and `status`**.
3. `ResultSet` is read and closed before the next iteration.
4. `PreparedStatement` and `Connection` are both closed via `try-with-resources`.
5. If `DataSource` is pooled, closing the connection typically returns it to the pool once work completes.

Do not reuse `OrderSearchService` by storing a `PreparedStatement` in a global field; the service only holds the `DataSource`, while each method creates statements within a bounded resource scope.

## 15. Practice exercises

1. **Observe persistent parameters:** use a `PreparedStatement` with `WHERE customer_id = ? AND status = ?`. On run 1, bind both positions; on run 2, change only position 1. Compare results and explain which parameter persisted.
2. **Fix the bug:** modify the snippet so every `executeQuery()` call has both `setLong(1, ...)` and `setString(2, ...)`, even when status does not change.
3. **`clearParameters()`:** call this method between two runs, try executing without rebinding everything, observe the `SQLException`, then bind all parameters and run again.
4. **`NULL` and optional filters:** compare `status = ?` with a `NULL` parameter against an SQL version omitting the `status` condition. Explain why the results differ.
5. **Batching:** create three `INSERT` parameter sets and call `addBatch()`. Call `clearBatch()` before `executeBatch()` to discard the earlier entries, and contrast with `clearParameters()`.
6. **Lifecycle:** hold onto the `ResultSet` from the first `executeQuery()`, re-execute the statement, and observe the failure when reading the old results; fix using per-iteration `try-with-resources`.
7. **Connection pool:** explain why a `DataSource` should be shared across requests while a `PreparedStatement` should not be stored and shared across threads.
8. **Measure performance:** run 1,000 operations of the same SQL template on a test database, comparing preparing fresh each time vs. reusing within a connection scope; measure elapsed time and explain why results depend on driver/database.

## 16. Self-check

**Question:** After `executeQuery()`, do bound values automatically reset to "unbound"?

**Answer:** Do not assume so. Under standard usage, values remain active for subsequent executions until replaced or cleared; therefore bind explicitly.

**Question:** If SQL has two `?` marks, does one `setString(1, value)` call set both?

**Answer:** No. Each marker has its own index starting at 1; position 2 requires its own setter call.

**Question:** Is `clearParameters()` equivalent to calling `setNull()` for every position?

**Answer:** No. `clearParameters()` removes bound values; `setNull(index, sqlType)` binds a specific SQL `NULL` value to a position.

**Question:** Does `clearParameters()` remove entries queued via `addBatch()`?

**Answer:** No. To discard a batch, call `clearBatch()`.

**Question:** Can you reuse a `PreparedStatement` on another connection or after the connection has been returned to the pool?

**Answer:** No. A statement is tied to the connection that created it and must be managed within that connection's valid lifecycle.

**Question:** Why can a `PreparedStatement` with properly bound parameters still cause a security bug?

**Answer:** If the application uses a wrong tenant/permission ID due to retaining a stale parameter, or fails to validate permissions against the current context, unauthorized data access can still happen even though the SQL uses placeholders safe from injection.

## Takeaway

- `PreparedStatement` is suited when the **same SQL template** executes repeatedly on the **same active connection**.
- **Bound parameters generally persist** across executions; skipping a setter can cause the next run to use stale values.
- The most maintainable practice is to **bind all parameters before every `executeQuery()`, `executeUpdate()`, or `execute()`**.
- `clearParameters()` clears current parameter values; to bind SQL `NULL`, use `setNull()` appropriately; to discard queued batches, use **`clearBatch()`**.
- Read and close the previous `ResultSet` before the next execution; close statements and connections according to ownership scope.
- Never share stateful `PreparedStatement` instances across threads or requests; share `DataSource` and SQL templates where appropriate.
- Actual performance gains depend on the driver, database, caching, and workload; keeping statements open long-term is not automatically better than clear lifecycle management.
