# The Cursor Model and the Before-First Position

## 1. What Does `ResultSet` Represent?

In **JDBC (Java Database Connectivity)**, the API used to access relational databases from Java, `java.sql.ResultSet` represents the tabular result of an SQL query. Each row is a record, and each column holds a value that can be read using methods such as `getLong`, `getString`, or `getTimestamp`.

The most important point: **`ResultSet` has a cursor pointing to the current row position**. When you call a `getXxx(...)` method, JDBC reads the value at the **row where the cursor is currently positioned**. `ResultSet` does not work like a `List` where you can directly access the first row using index `0`.

Immediately after `executeQuery()` returns a new `ResultSet`, the cursor is positioned **before the first row** (*before first*), regardless of whether the query returns any rows. Therefore, `next()` must be called successfully before reading row data.

## 2. Visualizing Cursor Positions

Suppose the query `SELECT id, full_name FROM customers ORDER BY id` returns three rows:

```text
                    ResultSet (3 rows)

  BEFORE FIRST      Row 1        Row 2        Row 3       AFTER LAST
       ●       ---> [id=11] ---> [id=12] ---> [id=13] --->     ●
   (initial)           ^
                       |
                 1st call to next()
```

`BEFORE FIRST` and `AFTER LAST` are **two boundary positions**, not two data rows. There are no valid column values to retrieve at these positions.

| Position | Is there a current row to read? | Result of the next operation |
|---|---|---|
| Before the first row (*before first*) | No | `next()` returns `true` and moves to row 1, if one exists |
| At a valid row | Yes | `getXxx(...)` reads column values of that row; `next()` attempts to move to the next row |
| After the last row (*after last*) | No | The `next()` call that moves the cursor past the last row returns `false` |

Distinguish between **row number** and **column index**: both the row position of `getRow()` (when on a valid row) and the column index of `getXxx(int columnIndex)` start at **1**. A value of `0` from `getRow()` indicates that there is no current row number, such as when positioned before the first row or after the last row.

## 3. `next()` Moves the Cursor to a Readable Row

The `boolean next()` method attempts to move the cursor **forward one row**:

- Returns `true`: reached a valid data row; `getXxx(...)` can now be called.
- Returns `false`: no more rows remain; you must not continue reading columns as if still positioned on the previously traversed row.
- May throw `SQLException` if a data access error occurs.

For a three-row result, the calls work as follows:

| Call | Return value | Position after call | Can call `getString("full_name")`? |
|---|---|---|---|
| Before calling `next()` | — | Before row 1 | No |
| 1st `next()` | `true` | Row 1 | Yes |
| 2nd `next()` | `true` | Row 2 | Yes |
| 3rd `next()` | `true` | Row 3 | Yes |
| 4th `next()` | `false` | After the last row | No |

Do not call `getString`, `getInt`, or other getters before `next()` returns `true`. The following example is wrong because the cursor is **not yet positioned on a data row**:

```java
try (ResultSet rs = statement.executeQuery()) {
    // WRONG: rs is still positioned before the first row.
    String name = rs.getString("full_name");
}
```

A compliant JDBC driver will throw `SQLException` when attempting to read a column at an invalid cursor position. The correct way is to check the result of `next()` first:

```java
try (ResultSet rs = statement.executeQuery()) {
    if (rs.next()) {
        String name = rs.getString("full_name");
        System.out.println(name);
    } else {
        System.out.println("The query returned no records.");
    }
}
```

In both examples, `statement` is assumed to be a previously created and still-open `PreparedStatement`.

## 4. Iterating All Rows with `while (rs.next())`

This is the most common pattern for reading a `ResultSet` and fits forward-only result sets. The example below assumes the program already has a `javax.sql.DataSource` object named `dataSource` and a `customers(id, full_name)` table:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public class CustomerReader {
    private final DataSource dataSource;

    public CustomerReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void printCustomers() throws SQLException {
        String sql = "SELECT id, full_name FROM customers ORDER BY id";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql);
             ResultSet rs = statement.executeQuery()) {

            while (rs.next()) {
                long id = rs.getLong("id");
                String name = rs.getString("full_name");
                System.out.println(id + " - " + name);
            }
        }
    }
}
```

With sample data `(11, "An")`, `(12, "Bình")`, `(13, "Chi")`, the output is:

```text
11 - An
12 - Bình
13 - Chi
```

How each iteration proceeds:

1. **The `rs.next()` condition runs before the loop body.** On the first call, it moves the cursor from *before first* to row 1.
2. When `next()` returns `true`, the loop body reads the columns of that exact current row.
3. The loop continues: `next()` moves to row 2, then row 3.
4. When no rows remain, `next()` returns `false`; the loop body no longer runs.

In the example, `ORDER BY id` determines the output order. **The cursor sequentially reads in the order returned by the SQL result**; if `ORDER BY` is omitted, do not assume the database will always return rows ordered by `id`.

`try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` when leaving the block, even if an exception occurs. Closing resources is important because `ResultSet` is typically tied to the statement and driver/database resources.

## 5. Empty Results: A Valid Row Never Appears

Suppose a query has a `WHERE id = ?` condition, but no customer matches `id`:

```java
String sql = "SELECT id, full_name FROM customers WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, -1L);

    try (ResultSet rs = statement.executeQuery()) {
        if (!rs.next()) {
            System.out.println("Customer not found.");
        }
    }
}
```

With an empty `ResultSet`, **the first call to `next()` returns `false`**. There is never any point at which getters are allowed to read a row. This is why you should use the boolean return value of `next()` directly to decide whether data exists, rather than trying to read a column and catching an exception.

Two boundary-checking methods have an easily misunderstood detail:

| Result state | `isBeforeFirst()` | `isAfterLast()` |
|---|---|---|
| At least one row; cursor just initialized | `true` | `false` |
| At least one row; `next()` called until returning `false` | `false` | `true` |
| **No rows** | **`false`** | **`false`** |

Thus, **`isBeforeFirst() == false` does not prove that the first row was read**, and **`isAfterLast() == false` does not prove that the result has data**. `getRow() == 0` also does not tell whether the result is empty or the cursor is simply outside valid rows. Furthermore, support for position-checking operations on a `TYPE_FORWARD_ONLY` `ResultSet` may depend on the driver; the `next()` loop pattern does not need to rely on them.

## 6. Reading One Row or Multiple Rows: Choosing the Right Construct

If you only need the **first row** (for example, finding a record by primary key), use `if (rs.next())`:

```java
try (ResultSet rs = statement.executeQuery()) {
    if (rs.next()) {
        System.out.println("First customer: " + rs.getString("full_name"));
    }
}
```

If you need **all rows**, use `while (rs.next())`. A common mistake is calling `next()` to check first, then opening a `while (rs.next())` loop:

```java
try (ResultSet rs = statement.executeQuery()) {
    if (rs.next()) {
        // At this point the cursor is ALREADY on row 1.
        while (rs.next()) {
            // WRONG: starts from row 2, skipping row 1.
            System.out.println(rs.getString("full_name"));
        }
    }
}
```

If you must both check whether data exists and process **all** rows, you can use `do ... while` after the first `next()`:

```java
try (ResultSet rs = statement.executeQuery()) {
    if (rs.next()) {
        do {
            System.out.println(rs.getString("full_name"));
        } while (rs.next());
    } else {
        System.out.println("The list is empty.");
    }
}
```

In most cases, `while (rs.next())` is simpler and less error-prone.

## 7. `TYPE_FORWARD_ONLY` and Returning to *before first*

With standard `Statement`/`PreparedStatement` creation, the default `ResultSet` type is `ResultSet.TYPE_FORWARD_ONLY`: the cursor advances forward with `next()`. **Do not assume you can go back to the first row or iterate a second time** after reading through the end.

JDBC also defines *scrollable* types, such as `TYPE_SCROLL_INSENSITIVE` and `TYPE_SCROLL_SENSITIVE`. On a `ResultSet` that supports scrolling, `beforeFirst()` can move the cursor back to **before the first row** to begin iterating again:

```java
String sql = "SELECT id, full_name FROM customers ORDER BY id";

try (PreparedStatement statement = connection.prepareStatement(
        sql,
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY);
     ResultSet rs = statement.executeQuery()) {

    while (rs.next()) {
        System.out.println(rs.getString("full_name"));
    }

    rs.beforeFirst(); // Valid on a scrollable ResultSet that supports this operation.

    while (rs.next()) {
        System.out.println("Re-reading: " + rs.getString("full_name"));
    }
}
```

**Compatibility note:** not every driver/database supports all scroll types. You can check `connection.getMetaData().supportsResultSetType(ResultSet.TYPE_SCROLL_INSENSITIVE)` before requesting it. The `beforeFirst()` method must not be used to rewind a `TYPE_FORWARD_ONLY` result set; if the result is empty, calling `beforeFirst()` on a scrollable result set also produces no data rows.

Only choose a scrollable result set when you genuinely need to jump back and forth. Re-executing the query or holding the read data in a Java structure is sometimes more appropriate, depending on data volume and application requirements.

## 8. Misconceptions That Easily Lead to Bugs

| Misconception | Consequence | Correct approach |
|---|---|---|
| `executeQuery()` automatically places the cursor on row 1 | Calling a getter too early, hitting `SQLException` | Call `next()` and check for `true` before reading |
| `next()` only *checks*, without moving | Checking twice skips rows | Remember that every successful `next()` advances one row |
| The first row has number `0` | Misusing `getRow()` / column index | JDBC row/column indices start at `1` |
| `next() == false` still leaves a current row to read | Trying to read after passing the last row | Only read inside the `true` branch or inside the `while` body |
| `isBeforeFirst() == false` means the query has rows | Drawing the wrong conclusion on an empty `ResultSet` | Use `next()` to check for row existence |
| `beforeFirst()` can be called on any `ResultSet` | Error when using a forward-only result | Only use backward navigation when scrollable type was requested and is supported |
| Row order always matches insertion order | Result changes when the DB optimizes the query | Use `ORDER BY` if business logic requires a stable order |

## 9. Self-Check by Tracing the Cursor

Consider a result consisting of two rows in order `An`, `Bình`:

```java
try (ResultSet rs = statement.executeQuery()) {
    System.out.println(rs.next());
    System.out.println(rs.getString("full_name"));
    System.out.println(rs.next());
    System.out.println(rs.getString("full_name"));
    System.out.println(rs.next());
}
```

If the query actually returns exactly two rows in that order, the output is:

```text
true
An
true
Bình
false
```

After the `false` line, the cursor is no longer positioned on a valid row. If the result is **empty**, the first `rs.next()` line already returns `false`, and the following `getString(...)` line will fail because there is no current row. The example above intentionally illustrates cursor progression when you **know for certain** there are two rows; in real application code, always use `if` or `while` to guard read operations.

**Key takeaway:** the initial state of a `ResultSet` is **before the first row**; `next()` both **moves the cursor** and **returns whether a valid row was reached**. This is the foundational principle for properly reading relational query results via JDBC, whether the result has one row, multiple rows, or no rows at all.
