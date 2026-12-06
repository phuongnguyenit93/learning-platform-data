# Moving to the First, Last, Previous, and Specific Record Positions in JDBC

## 1. Why Move the ResultSet Cursor?

In JDBC, `PreparedStatement.executeQuery()` returns a `ResultSet`. In typical querying, the `ResultSet` cursor starts **before the first row**; each call to `next()` advances to the next row. This sequential reading pattern suits stream-like multi-row processing, yet sometimes an application needs to:

- Quickly read the **first** or **last** row in a result set.
- Step back to the **previous** row after viewing a row.
- Jump to the 3rd row, 20th row, or a row counted from the end.
- Return to the beginning to re-iterate over the result set without re-sending SQL.
- Determine the current cursor position within a scrollable result set.

For example, an employee management application has fetched a department's employee list and wants to inspect the first person, the last person, and then jump to the employee at position 2. With the default forward-only `ResultSet`, you cannot assume these operations are supported.

This lesson belongs to the **Advanced ResultSets** chapter of the **JDBC** module, using drivers, `DataSource`, `PreparedStatement`, `ResultSet`, parameterized SQL, connection management, transactions, and error handling via the standard Java API. The focus is **cursor scrollability** (*scrollable result set*), especially `first()`, `last()`, `previous()`, `absolute()`, and `relative()`.

After this lesson, you will be able to choose an appropriate `ResultSet` type, move the cursor properly, distinguish "no rows" from "cursor outside the valid row range," verify driver support, and evaluate the cost of random reads in large datasets.

## 2. Cursor Model: A Current Row Does Not Always Exist

Suppose a query returns three rows ordered by `ORDER BY id`:

| Position (JDBC) | `id` | `full_name` |
|---:|---:|---|
| 1 | 101 | An |
| 2 | 105 | Bình |
| 3 | 109 | Chi |

The cursor has conceptual states:

```text
beforeFirst    row 1        row 2        row 3        afterLast
    |           |            |            |             |
    v           v            v            v             v
  [  ]   ->   [101]   ->    [105]   ->    [109]   ->    [  ]
               An           Bình          Chi

Only at row 1, 2, or 3 is there a "current row" from which columns can be read.
```

When a standard `ResultSet` is first opened, the cursor is at the **before-first** position. When `next()` returns `true`, it stands on a valid row; when `next()` continues past the last row, it returns `false` and the cursor is at **after-last**.

With a scrollable `ResultSet`, the application can also move backward or jump positions. However, **moving the cursor is not the same as reading data**: only after a positioning operation succeeds may you call `getLong(...)`, `getString(...)`, or other getters.

### 2.1. Special Positions

| Position | Is there a current row to read? | Meaning |
|---|---|---|
| Before-first | No | Positioned right before the first row |
| Row `n`, where `1 <= n <= N` | Yes | Positioned on a row of the result set |
| After-last | No | Positioned right after the last row |
| Empty result set | No | Neither a first row nor a last row exists |

For an empty result set, methods like `first()` and `last()` return `false`; inspection methods like `isBeforeFirst()` or `isAfterLast()` may also return `false` because there are no rows. Therefore, do not rely on `!rs.isBeforeFirst()` alone to conclude that the cursor is on a valid row.

## 3. Three ResultSet Types Affecting Navigation Capability

JDBC defines constants in `java.sql.ResultSet`:

| Type | Movement capability | Key characteristics |
|---|---|---|
| `TYPE_FORWARD_ONLY` | Primarily moves forward using `next()` | Common/default type; do not assume support for `first()`, `previous()`, or `absolute()` |
| `TYPE_SCROLL_INSENSITIVE` | Moves forward, backward, and jumps to specific rows | By JDBC contract, insensitive to changes made by others to underlying data after the result set is created |
| `TYPE_SCROLL_SENSITIVE` | Scrollable and sensitive to underlying data changes as supported by the driver | Actual change visibility depends on driver, DB, isolation level, and change type |

**Do not equate scrollability with updatability.** A `ResultSet` can be **scrollable yet read-only**. The constants `CONCUR_READ_ONLY` and `CONCUR_UPDATABLE` describe **update mode**, not movement direction. For the read-only examples in this lesson, use `CONCUR_READ_ONLY`.

Additionally, `TYPE_SCROLL_INSENSITIVE` does not mean a query executed again at a later time will always receive the same data. It only describes the behavior of the **open ResultSet object** within driver support. Consistency when multiple transactions concurrently modify data also depends on isolation level and how the DBMS executes queries.

### 3.1. Creating a PreparedStatement Requesting a Scrollable ResultSet

Standard overload:

```java
PreparedStatement ps = connection.prepareStatement(
        sql,
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY
);
```

The two integer parameters after `sql` are the **ResultSet type** and **concurrency mode**; they are not `fetchSize`, not maximum row count, and not SQL parameters.

The application still binds `?` placeholders with `setLong`, `setString`, or appropriate setters and then calls `executeQuery()`. A complete example is in Section 6.

If you only call `connection.prepareStatement(sql)` without specifying a ResultSet type, you should not assume the result will be scrollable. To use `last()` or `absolute()` reliably, you must request an appropriate type and check actual support.

## 4. Cursor Movement Methods

### 4.1. Quick Reference Table

Assume there are exactly `N` rows, numbered from 1 to `N`:

| Method | Action | Return value / key points |
|---|---|---|
| `next()` | Move to the next row | `true` if positioned on a valid row; `false` if past the end |
| `previous()` | Move to the previous row | `true` if positioned on a valid row; `false` if before the start |
| `first()` | Move to the first row | `true` if rows exist; `false` if the set is empty |
| `last()` | Move to the last row | `true` if rows exist; `false` if the set is empty |
| `beforeFirst()` | Position cursor before the first row | Does not return a boolean; no current row afterward |
| `afterLast()` | Position cursor after the last row | Does not return a boolean; no current row afterward |
| `absolute(int row)` | Jump to an absolute position | Positive counts from start; negative counts from end; `0` is before-first |
| `relative(int rows)` | Jump relative to the current row | Positive moves forward; negative moves backward; call from a valid position to avoid state errors |
| `getRow()` | Query the current row number | 1-based; `0` if there is no current row |
| `isFirst()` / `isLast()` | Check if on the first/last row | Returns boolean; `false` on an empty set |
| `isBeforeFirst()` / `isAfterLast()` | Check if positioned before start / after end | Must not be used alone to assert a non-empty result |

Positioning methods require a ResultSet that supports the corresponding scrollable type. If called on `TYPE_FORWARD_ONLY`, the driver may throw `SQLException`, typically `SQLFeatureNotSupportedException` when reporting an unsupported feature. Some position-inspection methods also have limitations on forward-only cursors; do not rely on them working identically across all drivers.

### 4.2. Moving to the Start with first()

```java
if (rs.first()) {
    long id = rs.getLong("id");
    String name = rs.getString("full_name");
    System.out.println("First: " + id + " - " + name);
} else {
    System.out.println("No rows found");
}
```

`rs.first()` navigates to row 1 if it exists, regardless of which row the cursor was previously on. If there are no rows, `false` is a valid branch and columns must not be read immediately afterward.

### 4.3. Moving to the End with last()

```java
if (rs.last()) {
    System.out.println("Last: " + rs.getString("full_name"));
    System.out.println("Position: " + rs.getRow());
}
```

With the three sample rows, `last()` positions at row 3 and `getRow()` returns `3`. However, **do not treat `last()` as always an O(1) operation**. Depending on the driver, it may need to read or buffer the entire result set in memory or on the server to determine the last row.

### 4.4. Moving Backward with previous()

```java
if (rs.last()) {
    // From row 3 move to row 2.
    if (rs.previous()) {
        System.out.println(rs.getString("full_name")); // Bình
    }
}
```

If there is only one row, `last()` succeeds, but `previous()` returns `false` and moves before the first row. If the cursor is `afterLast` in a non-empty set, `previous()` can move back to the last row.

Safety rule: read the row after `previous()` **only when** it returns `true`.

### 4.5. Jumping to a Position with absolute(row)

With the three rows in the sample table:

| Call | Position after call | Result |
|---|---|---|
| `rs.absolute(1)` | Row 1 (An) | `true` |
| `rs.absolute(2)` | Row 2 (Bình) | `true` |
| `rs.absolute(3)` | Row 3 (Chi) | `true` |
| `rs.absolute(-1)` | Last row: row 3 (Chi) | `true` |
| `rs.absolute(-2)` | Second-to-last row: row 2 (Bình) | `true` |
| `rs.absolute(-3)` | First row: row 1 (An) | `true` |
| `rs.absolute(0)` | Before-first | `false` |
| `rs.absolute(4)` | After-last | `false` |
| `rs.absolute(-4)` | Before-first | `false` |

In particular, **`absolute(-1)` is not "previous row"**; it is the **last row**. If you want to step back one row from the current position, use `previous()` or `relative(-1)`.

```java
if (rs.absolute(-2)) {
    System.out.printf(
            "Second from end: row=%d, id=%d%n",
            rs.getRow(),
            rs.getLong("id")
    );
}
```

If the set has fewer than two rows, `absolute(-2)` returns `false`; the code must handle that case rather than assuming a second-to-last row always exists.

### 4.6. Relative Movement with relative(rows)

`relative(n)` moves from the **current row**. For example:

```java
if (rs.absolute(3)) {               // at row 3 (Chi)
    if (rs.relative(-2)) {          // back to row 1 (An)
        System.out.println(rs.getString("full_name"));
    }
}
```

With a 3-row set, calling `relative(1)` from row 2 moves to row 3; calling `relative(1)` from row 3 moves past the end and returns `false`. Calling `relative(0)` on a valid row keeps the position unchanged.

Do not call `relative(...)` arbitrarily when the cursor is not on a current row, such as right after an `absolute(99)` call returned `false`. In some states/drivers, relative movement from an outside-row position may throw `SQLException`. When resetting position from any state, `absolute(n)`, `first()`, or `beforeFirst()` is usually easier to reason about.

## 5. Empty Sets, Single-Row Sets, and Out-of-Range States

### 5.1. Empty Result Set

For example, querying for `department_id = 999` which matches no rows. With a scrollable ResultSet:

```java
boolean hasFirst = rs.first(); // false
boolean hasLast  = rs.last();  // false
int rowNumber = rs.getRow();   // 0 because there is no current row
```

Both `rs.isBeforeFirst()` and `rs.isAfterLast()` typically return `false` if the ResultSet has no rows. Therefore, to know whether data exists, check the boolean return value of a navigation operation such as `rs.first()`, or `rs.next()` after `beforeFirst()`.

**Do not call getters** like `getLong("id")` after `first()` returns `false`. Most drivers will throw `SQLException` because the cursor is not positioned on a valid row.

### 5.2. Only One Row

When the result set has exactly one row:

- `first()` and `last()` both succeed and point to row 1.
- `isFirst()` and `isLast()` can both be `true` on that row.
- `previous()` from the only row returns `false` and moves the cursor before the first row.
- `absolute(-1)` returns `true`, whereas `absolute(-2)` returns `false`.
- `getRow()` equals `1` when the cursor is on the valid row; equals `0` when there is no current row.

This is an important test case because code that "gets the second-to-last row" must not assume a result is always present.

### 5.3. Continuing to Read After Failed Movement Is a Common Bug

```java
// Wrong: absolute(5) may return false if the set has < 5 rows.
rs.absolute(5);
String name = rs.getString("full_name");
```

Fix it to:

```java
if (rs.absolute(5)) {
    String name = rs.getString("full_name");
    // Process name on valid row.
} else {
    // No 5th row exists.
}
```

Similarly, `getRow() == 0` indicates there is no current row, **not** row 0 of the result set.

## 6. Complete Example: Reading First, Last, Second-to-Last, and a Specific Position

### 6.1. Sample SQL Data

Suppose there is a table:

```sql
CREATE TABLE employees (
    id            BIGINT PRIMARY KEY,
    full_name     VARCHAR(150) NOT NULL,
    department_id BIGINT NOT NULL
);

INSERT INTO employees (id, full_name, department_id)
VALUES (101, 'An', 7),
       (105, 'Bình', 7),
       (109, 'Chi', 7),
       (201, 'Dung', 8);
```

This DDL/DML is illustrative; multi-row `INSERT` syntax support depends on the SQL dialect, though it is supported by many common DBMSs. Application query:

```sql
SELECT id, full_name
FROM employees
WHERE department_id = ?
ORDER BY id
```

**Why must `ORDER BY id` be included?** "First," "last," or "second" positions only have meaning if the application defines an order. A `SELECT` **without `ORDER BY` does not guarantee order**, even if results appear to be returned by primary key. `ORDER BY id` uses a unique key to prevent duplicate sort keys from producing an unstable order.

### 6.2. Java 17+ Repository Using DataSource and PreparedStatement

The example below uses a `TYPE_SCROLL_INSENSITIVE` `ResultSet` and returns DTOs independent of the connection lifecycle:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Objects;
import java.util.Optional;

public final class EmployeeNavigator {
    public record Employee(long id, String fullName) {}

    public record Snapshot(
            Optional<Employee> first,
            Optional<Employee> last,
            Optional<Employee> previousFromLast,
            Optional<Employee> second,
            int secondRowNumber,
            Optional<Employee> secondFromEnd
    ) {}

    private static final String SQL = """
            SELECT id, full_name
            FROM employees
            WHERE department_id = ?
            ORDER BY id
            """;

    private final DataSource dataSource;

    public EmployeeNavigator(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Snapshot inspect(long departmentId) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(
                     SQL,
                     ResultSet.TYPE_SCROLL_INSENSITIVE,
                     ResultSet.CONCUR_READ_ONLY)) {

            ps.setLong(1, departmentId);

            try (ResultSet rs = ps.executeQuery()) {
                // Some drivers may change the requested type.
                if (rs.getType() == ResultSet.TYPE_FORWARD_ONLY) {
                    throw new SQLFeatureNotSupportedException(
                            "Driver did not provide a scrollable ResultSet");
                }

                Optional<Employee> first = readAt(rs.first(), rs);

                boolean positionedLast = rs.last();
                Optional<Employee> last =
                        readAt(positionedLast, rs);

                // Move from the last row to the row right before it.
                Optional<Employee> previousFromLast =
                        positionedLast
                                ? readAt(rs.previous(), rs)
                                : Optional.empty();

                boolean positionedSecond = rs.absolute(2);
                Optional<Employee> second =
                        readAt(positionedSecond, rs);
                int secondRowNumber =
                        positionedSecond ? rs.getRow() : 0;

                // -2 is the second-to-last position, counting from the end.
                Optional<Employee> secondFromEnd =
                        readAt(rs.absolute(-2), rs);

                return new Snapshot(
                        first,
                        last,
                        previousFromLast,
                        second,
                        secondRowNumber,
                        secondFromEnd);
            }
        }
    }

    private static Optional<Employee> readAt(
            boolean positioned, ResultSet rs
    ) throws SQLException {
        if (!positioned) {
            return Optional.empty();
        }

        long id = rs.getLong("id");
        if (rs.wasNull()) {
            throw new SQLException("id must not be NULL");
        }
        String name = rs.getString("full_name");
        if (name == null) {
            throw new SQLException("full_name must not be NULL");
        }

        return Optional.of(new Employee(id, name));
    }
}
```

This code follows several important practices:

1. `DataSource` provides the `Connection`; `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` properly within their lifecycle.
2. `PreparedStatement` uses a `?` placeholder for `department_id`, avoiding direct parameter concatenation into SQL.
3. Requests `TYPE_SCROLL_INSENSITIVE` and `CONCUR_READ_ONLY` before execution. After obtaining the result, checks `getType()` to detect cases where only `TYPE_FORWARD_ONLY` was granted.
4. Each positioning operation `first()`, `last()`, `previous()`, `absolute()` reads columns only if it returned `true`.
5. `previousFromLast` calls `previous()` only when `last()` succeeded; therefore it does not read an invalid state on an empty set.
6. `secondRowNumber` is `0` when there is no 2nd row, per the example's DTO contract.
7. The `Employee` DTO uses `long` and `String`. `rs.wasNull()` is called immediately after `getLong()` to check for SQL NULL on the key, even though the schema declares the key as `NOT NULL`.

The example does not assume a `ResultSet` can be retained after the connection is closed: the returned objects are already mapped while the JDBC resources are still open.

### 6.3. Expected Results

If you run `inspect(7)` with the sample data, the fields of `Snapshot` are:

| Field | Result |
|---|---|
| `first` | `Employee(101, "An")` |
| `last` | `Employee(109, "Chi")` |
| `previousFromLast` | `Employee(105, "Bình")` |
| `second` | `Employee(105, "Bình")` |
| `secondRowNumber` | `2` |
| `secondFromEnd` | `Employee(105, "Bình")` |

With `inspect(8)` (one employee), both `first` and `last` are employee 201, while `previousFromLast`, `second`, and `secondFromEnd` are all empty. With `inspect(999)` (no rows), all `Optional<Employee>` fields are empty and `secondRowNumber = 0`.

**Do not treat this as guidance that every query needs to capture all six positions:** the example intentionally illustrates the differences among the operations. In real business logic, fetch only the rows needed.

## 7. Returning to the Start, Going After the End, and Reverse Iteration

### 7.1. Iterating from the Start After Reading the End

Suppose the cursor just called `last()`. To iterate sequentially again:

```java
rs.beforeFirst();

while (rs.next()) {
    System.out.printf(
            "row=%d id=%d%n",
            rs.getRow(),
            rs.getLong("id")
    );
}
```

`beforeFirst()` does not return a boolean and **does not stand on row 1**: after calling it, `next()` is required to step onto the first row. If you write `rs.beforeFirst(); rs.getLong("id")`, the code attempts to read a column when there is no current row.

### 7.2. Iterating from the End to the Start

```java
rs.afterLast();

while (rs.previous()) {
    System.out.printf(
            "row=%d name=%s%n",
            rs.getRow(),
            rs.getString("full_name")
    );
}
```

`afterLast()` moves the cursor past the last row; each `previous()` steps toward the start of the result set. With three rows, the output order is **Chi → Bình → An**. If the result set is empty, the loop does not execute.

### 7.3. Stepping by a Fixed Interval

To read rows 1, 3, 5, ... in a scrollable ResultSet, you can use:

```java
if (rs.first()) {
    do {
        System.out.println(rs.getLong("id"));
    } while (rs.relative(2));
}
```

This pattern assumes `relative(2)` from a valid row advances by 2 positions. However, "skipping some rows" in this manner **does not guarantee corresponding I/O savings**: the driver may have already read/cached those rows. If you truly only need a subset, filter in SQL rather than trying to optimize with cursor navigation.

## 8. Checking Driver Support Before Use

### 8.1. Metadata for ResultSet Type and Concurrency Support

JDBC provides `DatabaseMetaData`:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

static boolean canUseScrollableReadOnly(Connection connection)
        throws SQLException {
    DatabaseMetaData meta = connection.getMetaData();

    return meta.supportsResultSetType(
                    ResultSet.TYPE_SCROLL_INSENSITIVE)
            && meta.supportsResultSetConcurrency(
                    ResultSet.TYPE_SCROLL_INSENSITIVE,
                    ResultSet.CONCUR_READ_ONLY);
}
```

You can call this function before creating the `PreparedStatement` to take a fallback path if the driver reports unsupported. However, metadata results only reflect what the **driver advertises**; you should still verify after executing the query:

```java
int actualType = rs.getType();
int actualConcurrency = rs.getConcurrency();

if (actualType == ResultSet.TYPE_FORWARD_ONLY) {
    throw new SQLFeatureNotSupportedException(
            "Requested scrollable but driver returned forward-only");
}
```

For read-only queries, you can additionally check `actualConcurrency == ResultSet.CONCUR_READ_ONLY` if the repository contract is strict. Some drivers may not support the exact requested combination, adjust the ResultSet type, or throw `SQLFeatureNotSupportedException`/`SQLException`. Alternative behavior choices must be tested against the actual DB and driver.

### 8.2. Checking SQLWarning When the Driver Alters Options

`Statement.getWarnings()` or `ResultSet.getWarnings()` may provide additional warnings if the driver emits them:

```java
SQLWarning warning = ps.getWarnings();
while (warning != null) {
    System.out.printf(
            "SQLWarning state=%s code=%d%n",
            warning.getSQLState(),
            warning.getErrorCode()
    );
    warning = warning.getNextWarning();
}
```

This snippet assumes `ps` is an open `PreparedStatement` and requires importing `java.sql.SQLWarning`. You should not rely **solely** on warnings because not every driver emits a warning for a feature downgrade; checking `rs.getType()` remains clearer.

### 8.3. Fallbacks When Only TYPE_FORWARD_ONLY Is Available

Several alternatives:

- **Only need the first row:** write `ORDER BY ...` and use `next()`; no scrollable ResultSet is needed.
- **Only need the last row:** reverse the SQL ordering and take the first row, e.g., `ORDER BY id DESC` then `next()`; ensure the business sorting criteria are properly specified.
- **Need a row at a specific position:** use SQL pagination per dialect, such as `LIMIT/OFFSET` or `OFFSET ... FETCH`, or query by key; keep in mind large-OFFSET cost and ordering stability.
- **Need to revisit a small set independently of the connection:** map rows into a `List<DTO>` and access by Java index, accepting memory cost proportional to row count/data size.
- **Need to process a very large set sequentially:** keep `TYPE_FORWARD_ONLY` and process row by row instead of trying to scroll or exhaust memory.

Choose the approach based on **business goals and result scale**, rather than assuming scrollable is "more advanced and therefore better."

## 9. Performance and Impact of Scrolling on Large Datasets

A scrollable ResultSet may need the ability to revisit earlier rows. Depending on the JDBC driver and DB, this can consume:

- JVM memory to cache multiple rows.
- Server-side cursors or storage structures.
- Transaction/session resources held longer than in one-way reading.
- Additional network round-trips to fetch unread positions or move the cursor.
- Resources for evaluating relative positions, especially with `last()` or `absolute(-1)`.

Do not infer that every driver buffers in JVM memory or that every `last()` must read all rows; those details are implementation-dependent. However, when results are large, **measure** rather than unconditionally choosing scrollable.

### 9.1. last() Is Not the Best Way to Count Rows

A pattern sometimes suggested:

```java
rs.last();
int total = rs.getRow();
rs.beforeFirst();
```

With a scrollable ResultSet, `getRow()` after `last()` gives the last row's position and thus can reflect the row count. However, this way of counting may force the driver to process the entire dataset and hold large resources. It is not a default solution for counting millions of records or for pagination.

If you need to **count rows matching a condition**, consider an appropriate `SELECT COUNT(*) FROM ... WHERE ...` query with consistent conditions and transaction isolation as required. If you only need to check whether any row exists, `rs.next()` may suffice. If you need the last row according to an ordering, an `ORDER BY ... DESC` query combined with a DB row limit is usually more efficient than creating a large ResultSet and calling `last()`.

### 9.2. setFetchSize Is Not a Cursor Movement Command

`PreparedStatement.setFetchSize(int)` or `ResultSet.setFetchSize(int)` provides a **hint** for how many rows to retrieve in a batch. It does not make a forward-only ResultSet scrollable and does not represent a cursor position.

```java
ps.setFetchSize(200); // Fetch hint, not absolute(200).
```

Some DBs/drivers only enable server-side cursors or streaming when specific transaction/fetch-size settings are configured. Check your driver documentation before assuming that calling `setFetchSize` reduces RAM or round-trips.

### 9.3. Do Not Use a Scrollable ResultSet Instead of API Pagination

If an endpoint returns a paginated list of employees, creating a `ResultSet` containing every employee, calling `absolute(offset + 1)`, and reading 20 rows can waste DB I/O and memory. Moving the cursor of an open result set is not equivalent to a stable pagination mechanism.

For multi-user APIs, consider SQL pagination, preferring a unique ordering and **keyset pagination** for large sets when appropriate. If using `OFFSET`, data changes between requests may cause records to appear duplicated or skipped, depending on isolation and sort order.

## 10. Transactions, Change Visibility, and Holdability

### 10.1. Scroll-Sensitive Does Not Mean Immediate Synchronization

`TYPE_SCROLL_SENSITIVE` is designed to be able to reflect changes to underlying data while the ResultSet remains open. However, do not assume that:

- Every change from another transaction appears immediately.
- Newly inserted rows always appear in the already open set.
- Repeated calls to `absolute(2)` always return the exact same record when underlying data is modified.
- The same ResultSet type on two drivers has identical change-observation semantics.

Isolation level, DB cursor implementation, transaction state, and driver documentation determine exactly which changes are visible. If the business logic requires a **consistent snapshot**, use appropriate transaction boundaries/isolation levels and test with concurrent transactions; selecting a ResultSet type alone is not enough.

### 10.2. Commit Can Affect an Open ResultSet

JDBC has two common holdability modes:

- `ResultSet.HOLD_CURSORS_OVER_COMMIT`: keeps cursors open across commit if supported by the DB/driver.
- `ResultSet.CLOSE_CURSORS_AT_COMMIT`: closes the corresponding cursors on commit.

You can query `connection.getHoldability()`, `rs.getHoldability()`, and `connection.getMetaData().supportsResultSetHoldability(...)`; some `prepareStatement(...)` overloads also accept a holdability parameter.

Even if a scrollable type is chosen, the ResultSet may become unusable after `commit()` depending on holdability, the driver, and the DB. Therefore, do not commit in the middle of a navigation loop and assume `previous()` will definitely continue working.

To keep code maintainable, it is usually best to finish reading/mapping data while the ResultSet is open, and only then complete the transaction in the layer that owns the `Connection`.

### 10.3. Do Not Share a Scrolling ResultSet Across Multiple Threads

`ResultSet` holds mutable cursor state. If two threads call `next()` and `absolute(1)` on the same object, they can break each other's assumptions about the current row. Do not share a `ResultSet` or `Connection` freely as a shared resource across parallel tasks. Maintain clear ownership and lifecycle boundaries.

## 11. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Calling `previous()` on a forward-only ResultSet | May throw `SQLException` as unsupported | Request scrollable type and check metadata/getType |
| Calling `getString()` after `absolute(999) == false` | No current row | Read only when the positioning operation returns `true` |
| Confusing `absolute(0)` with the first row | Cursor is placed at before-first | Use `absolute(1)` or `first()` |
| Confusing `absolute(-1)` with "back one row" | Jumps to the last row, not the immediately preceding row | Use `previous()` or `relative(-1)` |
| Using `getRow()` as a 0-based array index | Off-by-one position error | JDBC is 1-based; Java `List` indices are 0-based |
| Omitting `ORDER BY` | "First/last row" can vary between runs | Choose a stable SQL ordering, adding a tie-breaker key |
| Treating `isBeforeFirst() == false` as having data | An empty result set can also return false | Check `first()` or `next()` |
| Using `last()` to count large row sets | May fetch/cache many rows, increasing latency | Consider `COUNT(*)` as needed |
| Confusing scrollable with updatable | Choosing the wrong concurrency or failing due to driver restrictions | Use `CONCUR_READ_ONLY` when only reading |
| Driver downgrades the requested type | Code uses scroll methods on forward-only | Check `rs.getType()`, prepare a fallback |
| Returning `ResultSet` after closing connection | Closed-resource errors | Map to DTOs inside the `try-with-resources` scope |
| Committing while still using the cursor | Cursor may be closed | Check holdability and structure transactions |
| Multiple threads moving the cursor simultaneously | Current row changes unexpectedly | Keep ResultSet within a single synchronized execution flow |

When catching JDBC errors, preserve `SQLException.getSQLState()`, `getErrorCode()`, and cause for observability, without logging passwords or sensitive parameters. If the driver does not support a feature, provide an alternative; do not catch every `SQLException` and blindly retry write queries.

## 12. Navigation Integration Testing

Test against a **real database and JDBC driver** close to your deployment environment; a mocked ResultSet can test basic navigation logic, but cannot verify cursor type support, downgrades, or driver holdability.

### 12.1. Test Matrix

| Scenario | Operation | Expectation |
|---|---|---|
| 3 sorted rows | `first()` | Row 1, `getRow() == 1` |
| 3 sorted rows | `last()` | Row 3, `getRow() == 3` |
| From last row | `previous()` | Row 2, returns `true` |
| From row 3 | `relative(-2)` | Row 1, returns `true` |
| From any position | `absolute(2)` | Row 2, returns `true` |
| 3 rows | `absolute(-1)` | Last row |
| 3 rows | `absolute(-2)` | Second-to-last row |
| 3 rows | `absolute(0)` | Returns `false`, cursor before-first |
| 3 rows | `absolute(4)` | Returns `false`, cursor after-last |
| 3 rows | `absolute(-4)` | Returns `false`, cursor before-first |
| From after-last | `previous()` | Moves to last row if non-empty |
| From before-first | `next()` | Moves to first row if non-empty |
| Empty set | `first()` and `last()` | Both `false`; do not call getters |
| Single row | `isFirst()` and `isLast()` | Both `true` when on the single row |
| Single row | `absolute(-2)` | Returns `false` |
| Forward-only-only driver | `previous()` or `absolute()` | No support guarantee; receive error or use fallback |
| Concurrent data changes | Scroll-insensitive/sensitive | Record actual semantics under the chosen isolation level |
| Commit while cursor open | Per configured holdability | Verify cursor stays open or closes per DB contract |

### 12.2. Practice Exercises

1. Create the `employees` table and the four records as in Section 6.
2. Write `EmployeeNavigator.inspect(7)` using `TYPE_SCROLL_INSENSITIVE` and verify the full `Snapshot`.
3. Try replacing `TYPE_SCROLL_INSENSITIVE` with `TYPE_FORWARD_ONLY` while keeping `first()/last()/absolute()`. Observe the actual exception or driver restriction; do not assume a single exception type.
4. Add a method to fetch the employee at position `n`, returning `Optional<Employee>` when absent and rejecting `n == 0` if business indexing starts at 1.
5. Use `beforeFirst()`/`next()` to iterate forward and then `afterLast()`/`previous()` to iterate backward, checking the ID order.
6. Test with **0-row** and **1-row** results, confirming no columns are read when a positioning call returns `false`.
7. Remove `ORDER BY` and run the query multiple times; explain why the DB does not guarantee order even if test results appear unchanged.
8. Measure time and memory when calling `last()` on 100, 10,000, and over 100,000 rows, comparing with a SQL query that retrieves the last row in the same environment.

## 13. Key Takeaways

- **`TYPE_FORWARD_ONLY` primarily uses `next()`; to use `first()`, `last()`, `previous()`, and `absolute()`, request a scrollable ResultSet** and check driver support.
- **JDBC row indices start at 1.** `absolute(1)` is the first row; `absolute(0)` is before-first; `absolute(-1)` is the last row.
- **`previous()` and `relative(-1)` step backward relatively; `absolute(-1)` jumps directly to the end.**
- **Always check the boolean return value** before reading column values; outside the valid row range there is no current row.
- **`ORDER BY` is required for "first/last/nth position" to have consistent meaning**; use unique sort criteria when fully deterministic order is needed.
- **Scrollable does not mean cheaper**: it may cost memory, server cursors, or extra I/O; for large datasets, consider SQL pagination, top/last-row queries, or forward-only processing.
- **Cursor type, visibility, holdability, and transactions depend on the DB/driver**, requiring testing and proper lifecycle management for `ResultSet`, `PreparedStatement`, and `Connection`.
