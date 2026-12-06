# Distinguishing Forward-Only and Scrollable Cursors in JDBC

In JDBC (**Java Database Connectivity**, the Java API for accessing relational databases), a `SELECT` statement typically returns a `java.sql.ResultSet`. This object provides a **cursor** to identify the current row and methods to read the data on that row.

The most important difference between a **forward-only** cursor and a **scrollable** cursor is **the ability to move between rows**. A forward-only cursor iterates through the results in order from beginning to end; a scrollable cursor can also move back to a previous row, jump to a specific position, or go to the last row. Choosing the cursor type affects which features can be used, the level of driver support, and processing cost.

## 1. Where Is the ResultSet Cursor Positioned?

When a `ResultSet` is first obtained, the cursor is positioned **before the first row** (*before first*), not yet pointing to a valid data row. After each successful `next()` call, the cursor moves to the next row, and methods such as `getInt()` and `getString()` read values from the current row.

```text
Initial state
  [before row 1] -> [row 1] -> [row 2] -> [row 3] -> [after last row]
                      ^ next()   ^ next()   ^ next()

Forward-only:
  only iterates forward with next()  -------------------------->

Scrollable:
  can use next(), previous(), first(), last(), absolute(), relative()...
  <----------------------------------------------------------->
```

The most common way to iterate through results:

```java
try (Statement statement = connection.createStatement();
     ResultSet rs = statement.executeQuery(
             "SELECT id, name FROM customers ORDER BY id")) {

    while (rs.next()) {
        long id = rs.getLong("id");
        String name = rs.getString("name");
        System.out.println(id + ": " + name);
    }
}
```

For both cursor types, `next()` returns `true` if it moves to a valid row and `false` when there are no more rows. After `next()` returns `false` at the end of the result set, you must not continue reading column values with `getString()` or `getInt()` until the cursor is repositioned onto a valid row.

> In this lesson, the examples assume a table `customers(id, name)`. The table structure, data, and JDBC driver must be preconfigured according to the database management system used by the application.

## 2. Three ResultSet Types Defined by JDBC

JDBC uses three constants on `java.sql.ResultSet` to request a cursor type:

| Type | Movement capability | Data changes made by other transactions |
|---|---|---|
| `TYPE_FORWARD_ONLY` | Forward direction, typically using `next()` | Not classified under a sensitive/insensitive change mechanism; data visibility depends on the driver and DBMS |
| `TYPE_SCROLL_INSENSITIVE` | Forward, backward, to first/last, to a specified position | In principle, **does not reflect** changes from other transactions after the result set is created |
| `TYPE_SCROLL_SENSITIVE` | Forward, backward, to first/last, to a specified position | Can reflect some external changes, though **not all changes are guaranteed to appear immediately** |

Both `TYPE_SCROLL_INSENSITIVE` and `TYPE_SCROLL_SENSITIVE` belong to the **scrollable** group. The difference between them relates to **sensitivity to data changes**, not the number of navigation operations.

### 2.1. TYPE_FORWARD_ONLY: Forward-Only

This is the default type when creating a `Statement` or `PreparedStatement` with the common overloads that do not specify `resultSetType`:

```java
Statement statement = connection.createStatement();

// Equivalent default request:
// connection.createStatement(
//     ResultSet.TYPE_FORWARD_ONLY,
//     ResultSet.CONCUR_READ_ONLY
// );
```

Operating model:

1. Call `next()` to move to the first row.
2. Read the column values at the current row.
3. Call `next()` again to move to the next row.
4. Stop when `next()` returns `false`.

Do not use `previous()`, `first()`, `last()`, or `absolute()` with `TYPE_FORWARD_ONLY`. These navigation methods are not guaranteed to be supported and usually throw `SQLException`.

This type is suitable for sequential report exports, row-by-row data reading, batch data processing, or one-way iteration flows where the application does not need to go back to rows already read.

### 2.2. TYPE_SCROLL_INSENSITIVE: Scrollable, Insensitive to External Changes

This is an appropriate choice if the application needs to navigate results in multiple directions while wanting a relatively stable view of the results throughout the lifetime of the `ResultSet`.

For example, after reaching the third row, the application can call `previous()` to return to the second row or `absolute(1)` to jump back to the first row. Changes made by other transactions after the `ResultSet` is created are generally not reflected in this result set according to this cursor type's semantics.

However, the "insensitive" definition does not equate to guaranteeing a transaction snapshot across all isolation levels. Specific locking behavior, transactions, and visibility of the application's own updates still depend on the DBMS and how the driver implements it.

### 2.3. TYPE_SCROLL_SENSITIVE: Scrollable, Potentially Sensitive to External Changes

This type supports the same navigation operations as `TYPE_SCROLL_INSENSITIVE`, but is designed to be able to observe changes made by other transactions while the `ResultSet` remains open.

**Do not assume that data is always updated immediately.** Transaction isolation level, caching, type of change (insert/update/delete), server-side cursors, and the driver all affect what is observed. Some drivers do not support this type; some may substitute the requested cursor type. `refreshRow()` should only be used after checking support and DBMS characteristics, rather than treating it as a guaranteed way to refresh the entire result set.

## 3. Creating a ResultSet by Cursor Type

The cursor type is **requested when creating the statement**, not by calling a setter on an already open `ResultSet`.

### 3.1. Using Statement

```java
try (Statement statement = connection.createStatement(
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY);
     ResultSet rs = statement.executeQuery(
        "SELECT id, name FROM customers ORDER BY id")) {

    // rs can support first(), last(), previous(), absolute()...
}
```

### 3.2. Using PreparedStatement

```java
String sql = "SELECT id, name FROM customers WHERE id >= ? ORDER BY id";

try (PreparedStatement statement = connection.prepareStatement(
        sql,
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY)) {

    statement.setLong(1, 100L);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("id") + " - " + rs.getString("name"));
        }
    }
}
```

The first argument is the **cursor type**; the second argument is the **updatability** (*concurrency*) of the result set:

- `CONCUR_READ_ONLY`: read-only access to data through the `ResultSet`.
- `CONCUR_UPDATABLE`: requests a result set that can be updated through the corresponding methods, if supported by the query and driver.

These are **two independent attributes**: scrollable does not automatically imply updatable, and forward-only does not automatically imply read-only in every supported configuration.

## 4. Complete Example: Comparing the Two Iteration Modes

The following example uses the same query with both `PreparedStatement` configurations. The caller owns the `Connection`; the methods only close the `PreparedStatement` and `ResultSet` they create.

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;

public final class CursorComparison {

    private static final String SQL =
            "SELECT id, name FROM customers ORDER BY id";

    // One-way iteration: broad compatibility and simplicity.
    public static void forwardOnly(Connection connection) throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(
                SQL,
                ResultSet.TYPE_FORWARD_ONLY,
                ResultSet.CONCUR_READ_ONLY);
             ResultSet rs = statement.executeQuery()) {

            while (rs.next()) {
                System.out.printf("ID=%d, name=%s%n",
                        rs.getLong("id"), rs.getString("name"));
            }

            // Do not call rs.previous() or rs.first() here.
        }
    }

    // Bidirectional iteration: check support before using.
    public static void scrollable(Connection connection) throws SQLException {
        DatabaseMetaData metadata = connection.getMetaData();

        if (!metadata.supportsResultSetType(
                ResultSet.TYPE_SCROLL_INSENSITIVE)) {
            throw new SQLFeatureNotSupportedException(
                    "Driver/DBMS does not support TYPE_SCROLL_INSENSITIVE");
        }

        try (PreparedStatement statement = connection.prepareStatement(
                SQL,
                ResultSet.TYPE_SCROLL_INSENSITIVE,
                ResultSet.CONCUR_READ_ONLY);
             ResultSet rs = statement.executeQuery()) {

            // Verify actual type because the driver may adjust the request.
            if (rs.getType() != ResultSet.TYPE_SCROLL_INSENSITIVE) {
                throw new SQLException("Actual ResultSet does not match requested type");
            }

            // Go to the last row and get the row number.
            if (rs.last()) {
                System.out.println("Number of rows in ResultSet: " + rs.getRow());
            } else {
                System.out.println("No records found");
            }

            // Return before the first row to iterate from the start again.
            rs.beforeFirst();

            while (rs.next()) {
                System.out.printf("ID=%d, name=%s%n",
                        rs.getLong("id"), rs.getString("name"));
            }

            // Jump to the third row if it exists.
            if (rs.absolute(3)) {
                System.out.println("Row 3: " + rs.getString("name"));

                // Move back to the second row.
                if (rs.previous()) {
                    System.out.println("Row 2: " + rs.getString("name"));
                }
            }
        }
    }

    private CursorComparison() {
    }
}
```

Two observations can be made:

- In `forwardOnly()`, the task only requires reading sequentially; no operation needs to return to an earlier row.
- In `scrollable()`, the application can jump to the end of the results, return to the beginning, iterate again, and jump to the third row. Calling `last()` returns `false` if there are no rows; therefore `getRow()` is only called inside the success branch.

`getRow()` returns the **current row position** (1-based), not a row count optimized for every situation. The trick of calling `last()` then `getRow()` can force the driver to traverse or load the entire result set. If you only need to count records in large datasets, you should generally run a `SELECT COUNT(*)` query with the same filter rather than opening a scrollable cursor.

## 5. Navigation Methods to Remember

| Method | Forward-only cursor | Scrollable cursor | Meaning |
|---|---|---|---|
| `next()` | Yes | Yes | Move to the next row; `false` if at the end |
| `previous()` | Not guaranteed | Yes | Move to the previous row |
| `first()` | Not guaranteed | Yes | Move to the first row |
| `last()` | Not guaranteed | Yes | Move to the last row |
| `beforeFirst()` | Not guaranteed | Yes | Position before the first row |
| `afterLast()` | Not guaranteed | Yes | Position after the last row |
| `absolute(n)` | Not guaranteed | Yes | Move to row at position `n` |
| `relative(n)` | Not guaranteed | Yes | Shift `n` rows from the current position |
| `getRow()` | Usable on a valid row | Usable on a valid row | Get the current row number |

You must understand the movement arguments accurately:

```java
// The calls below require a scrollable ResultSet:
rs.first();        // Row 1, if present.
rs.absolute(3);    // Row 3, if present.
rs.absolute(-1);   // Last row, if present.
rs.relative(-2);   // Move back 2 rows from the current position.
rs.beforeFirst();  // Before row 1.
rs.next();         // Move to row 1, if present.
rs.afterLast();    // After the last row.
rs.previous();     // Back to the last row, if present.
```

The return values of `first()`, `last()`, `absolute()`, `relative()`, `next()`, and `previous()` should be checked before reading columns. If the result set is empty, there is no current row to read. `absolute(0)` positions the cursor before the first row. Negative arguments to `absolute()` count from the end of the result set; `absolute(-1)` is the last row.

**A common mistake:** after `while (rs.next())`, the cursor is already after the last row; calling `rs.getString("name")` at that point is wrong. With a scrollable cursor, you can call `beforeFirst()` and iterate again; with a forward-only cursor, the safe approach is to process data inside the loop or re-execute the query when needed.

## 6. Checking Support and Actual Cursor Type

Not every JDBC driver supports all three types. Before relying on scrolling operations, inspect metadata:

```java
DatabaseMetaData meta = connection.getMetaData();

boolean canScrollInsensitive =
        meta.supportsResultSetType(ResultSet.TYPE_SCROLL_INSENSITIVE);

boolean canScrollSensitive =
        meta.supportsResultSetType(ResultSet.TYPE_SCROLL_SENSITIVE);

boolean canScrollReadOnly =
        meta.supportsResultSetConcurrency(
                ResultSet.TYPE_SCROLL_INSENSITIVE,
                ResultSet.CONCUR_READ_ONLY);

System.out.println("Scrollable insensitive: " + canScrollInsensitive);
System.out.println("Scrollable sensitive: " + canScrollSensitive);
System.out.println("Scrollable read-only: " + canScrollReadOnly);
```

`supportsResultSetType()` answers whether the cursor type is supported; `supportsResultSetConcurrency()` checks the combination of **cursor type + updatability**. When building programs that need feature checks, these two checks complement each other.

Even when requesting a specific type, verify the actual result:

```java
try (Statement statement = connection.createStatement(
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY);
     ResultSet rs = statement.executeQuery(
        "SELECT id, name FROM customers")) {

    int actualType = rs.getType();
    int actualConcurrency = rs.getConcurrency();

    System.out.println("Type: " + actualType);
    System.out.println("Concurrency: " + actualConcurrency);
}
```

Some drivers may **downgrade** the requested type or concurrency and issue an `SQLWarning`; other drivers may throw `SQLException` when unsupported. Therefore, do not assume that merely passing constants when creating a statement guarantees all features are available.

If the driver does not support scrollable cursors, the application can **redesign to iterate forward-only**, store only the rows it actually needs to revisit in a bounded list, or run a new query with appropriate conditions. Choose the approach based on data size and business requirements.

## 7. Comparing Memory, Speed, and Correctness

Scrollability may require the driver or DBMS to retain additional result state (for example, caching rows to move backward). Meanwhile, the forward-only type usually fits sequential processing streams. These are **design tendencies**, not guarantees that `TYPE_FORWARD_ONLY` always streams data or that `TYPE_SCROLL_INSENSITIVE` always loads all data into RAM.

| Criterion | Forward-only | Scrollable |
|---|---|---|
| Typical use case | Scanning data, exporting files, single-pass processing | Revisiting rows, bidirectional browsing, jumping to positions |
| Driver support | Usually broad | Depends on driver/DBMS and scrollable type |
| Backward movement | No | Yes |
| State overhead | Potentially lower | Potentially higher due to maintaining movement capability |
| Concurrent change visibility | Depends on driver and transaction | Also depends on insensitive/sensitive and isolation |
| Suitability for very large datasets | Often the first choice when only sequential scanning is needed | Measure memory/latency before adopting |

Important factors besides cursor type:

- **`setFetchSize(int)` is a hint** to the driver on how to fetch rows in batches; it does not turn a forward-only `ResultSet` into a scrollable cursor, nor does it guarantee streaming.
- **`setFetchDirection()` is a hint** about fetch direction; `FETCH_REVERSE` does not enable calling `previous()` if the ResultSet type does not support scrolling.
- **Transaction isolation** largely determines whether results can see updates from other transactions.
- **Row count and the SQL query** significantly impact cost; navigating to the last row of a large result set can take time.
- **Pagination in SQL** (such as `LIMIT/OFFSET`, `FETCH FIRST`, or keyset pagination depending on the DBMS) is generally more suitable than keeping a long-lived scrollable ResultSet for multi-page UI pagination.

Close `ResultSet` and `Statement` early using `try-with-resources`. A long-open cursor can hold resources in the driver or database. Do not share the same `ResultSet` whose cursor position is changing across multiple independent threads.

## 8. Easily Confused Concepts

### 8.1. Scrollable Is Different from Updatable

`TYPE_SCROLL_INSENSITIVE` / `TYPE_SCROLL_SENSITIVE` describe **cursor movement** and visibility of external changes. `CONCUR_READ_ONLY` / `CONCUR_UPDATABLE` describe **updatability through the ResultSet**. For example, `TYPE_SCROLL_INSENSITIVE + CONCUR_READ_ONLY` allows bidirectional navigation but does not grant permission to modify rows through the `ResultSet`.

### 8.2. Sensitive Does Not Mean Always Up-to-Date Data

If a transaction is running at an isolation level with a stable snapshot, `TYPE_SCROLL_SENSITIVE` cannot automatically bypass that isolation mechanism. Visibility of inserts, updates, and deletes can also vary by driver. If the application strictly requires the latest state for a specific business workflow, design the transaction and query accordingly, then test on the real DBMS.

### 8.3. Scrollable Cursors Do Not Replace ORDER BY

`absolute(3)` means **the third row of the current result set**, not the record whose primary key is 3. If you want predictable, repeatable ordering, the query needs an `ORDER BY` with sufficiently deterministic sorting criteria (for example, including a unique key column).

### 8.4. Moving the Cursor Does Not Create a New Query

`previous()` or `absolute()` is not equivalent to re-running `SELECT` to fetch a fresh version of the data. Each `ResultSet` is tied to a query execution and has its own lifecycle. Completing or closing the statement, closing the connection, or commit settings can affect the result set's lifecycle depending on the driver and holdability.

## 9. Choosing a Cursor Type by Scenario

**Scenario A — Exporting millions of records to CSV:** only needs a single pass. Prefer `TYPE_FORWARD_ONLY` and test the driver's actual fetch/streaming behavior, processing row-by-row and writing sequentially. If pagination or large batch splitting is needed, consider an appropriate query strategy instead of holding a huge result set.

**Scenario B — A screen inspecting a small dataset:** the user needs to revisit a previous record or jump to the last row. `TYPE_SCROLL_INSENSITIVE` with `CONCUR_READ_ONLY` can be appropriate if the driver supports it and the result set size is controlled.

**Scenario C — A screen monitoring updates from other users:** `TYPE_SCROLL_SENSITIVE` can be considered if supported, but you must verify which types of changes actually appear under the active isolation level. In many systems, periodic re-querying or a change-notification mechanism is more reliable.

**Scenario D — A web application paginating products:** use paginated queries with stable ordering to fetch the exact page the user needs. Keeping a scrollable `ResultSet` open across multiple HTTP requests typically causes connection lifecycle and resource issues.

## 10. Self-Check

**Question 1.** What ResultSet type does `connection.createStatement()` request by default?

**Answer:** `TYPE_FORWARD_ONLY` and `CONCUR_READ_ONLY`.

**Question 2.** If you want to call `previous()`, which type should you request?

**Answer:** `TYPE_SCROLL_INSENSITIVE` or `TYPE_SCROLL_SENSITIVE`, if supported by the driver and DBMS.

**Question 3.** In `TYPE_SCROLL_INSENSITIVE`, what does calling `absolute(-1)` mean?

**Answer:** Moves to the last row and returns `true` if there is a row; if the result set is empty, it returns `false`.

**Question 4.** Does `TYPE_SCROLL_SENSITIVE` guarantee immediate visibility of every modification made by other transactions?

**Answer:** No. Whether and when changes are reflected depends on the driver, DBMS, and isolation level.

**Question 5.** Is `ResultSet.TYPE_SCROLL_INSENSITIVE` synonymous with `CONCUR_UPDATABLE`?

**Answer:** No. Cursor type and updatability are two separate parameters.

**Question 6.** Why is `rs.last(); rs.getRow();` not an optimal way to count rows for every query?

**Answer:** It can force the driver to traverse or load many rows; when you only need the record count, `SELECT COUNT(*)` with the corresponding filter is usually more appropriate.

When choosing a cursor, start by asking whether the application genuinely needs to **move backward or jump to arbitrary rows**. If it only reads in a single pass, `TYPE_FORWARD_ONLY` is the simple choice. If navigation is required, request a scrollable type, check support, verify the actual type, and evaluate the cost on the database your system uses.
