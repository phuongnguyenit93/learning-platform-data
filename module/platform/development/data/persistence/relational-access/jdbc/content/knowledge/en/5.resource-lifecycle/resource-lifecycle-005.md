# Managing `ResultSet` When `Statement` Is Re-Executed or Closed

## 1. The Problem: Reading Results When the Result Suddenly Closes

In a Java application accessing a relational database via **JDBC (Java Database Connectivity)**, a `SELECT` query typically returns a `ResultSet`. Developers call `next()` to iterate through rows and use `getLong()`, `getString()`, or other getter methods to extract data. When executing just one query and then closing all resources, the lifecycle is relatively straightforward. However, when the application **re-executes the same `Statement`** or closes it while still holding a `ResultSet`, subsequent read operations can fail.

For example, a program is iterating over a list of products. After reading the first product, the program uses that exact same `Statement` to run another `SELECT` query. Upon returning to the first result, calling `resultSet.next()` can throw a `SQLException` because **the old result was automatically closed**. This is behavior defined by the JDBC contract, not necessarily a bug in the driver or database.

This lesson focuses on three questions: **who owns `ResultSet`?**, **which operations invalidate it?**, and **how to structure code safely when executing multiple queries or handling transactions**. This knowledge is especially useful in repositories, services, batch jobs, and applications with connection pools.

## 2. Resource Ownership Relationship: `Connection` -> `Statement` -> `ResultSet`

In JDBC, three fundamental objects are typically used in order:

```mermaid
flowchart TD
    DS[DataSource or DriverManager] -->|Allocates| C[Connection]
    C -->|createStatement / prepareStatement| S[Statement or PreparedStatement]
    S -->|executeQuery / getResultSet| R[ResultSet]
    R -->|next and getXXX| D[Java values]
```

| Resource | Role | Who is normally responsible for closing? |
| --- | --- | --- |
| `Connection` | JDBC session and transaction boundary. | The component that acquired the connection, or the transaction manager/framework if delegated. |
| `Statement` / `PreparedStatement` | Executes SQL and produces results. | The component that created the statement from `Connection`. |
| `ResultSet` | Cursor and dataset returned by the statement. | The component that receives the result and consumes it. |

A `ResultSet` is **not** an independent copy of the entire query result. The driver may have pre-fetched multiple rows, fetched in batches, or maintained a server-side cursor. Thus, the data and ability to access results still depend on the lifecycle of the JDBC statement and sometimes on the corresponding transaction or connection.

In principle, **close `ResultSet` as early as possible**, **close `Statement` after finishing with its results**, and then **close `Connection` when the work or transaction finishes**. Java supports enforcing this exact order via `try-with-resources`.

## 3. Events That Cause a `ResultSet` to Close

An open `ResultSet` can transition to the closed state through several paths:

| Event | What happens to `ResultSet` | Implication for Java code |
| --- | --- | --- |
| Calling `resultSet.close()` | Explicitly closes `ResultSet`. | Do not call `next()` or `getXXX()` afterward. |
| Calling `statement.close()` | Closes the statement's current `ResultSet`; dependent results should not continue to be used. | Close the statement only after finishing processing results. |
| **Re-executing the same statement** via `executeQuery()`, `executeUpdate()`, `execute()`, or other execution methods | By default rules, the statement closes the current `ResultSet` before processing the new result. | Do not interleave reading two `ResultSet`s by reusing the same statement. |
| Moving to the next result via default `getMoreResults()` | Closes the current `ResultSet` when advancing to the next result. | Process or copy data you need to keep before advancing. |
| Closing the `Connection` that created the statement | The connection and all JDBC resources attached to it become unusable. | Do not return `ResultSet` outside the connection's lifetime. |
| `commit()` | May close the cursor depending on `ResultSet`/connection **holdability**. | Do not assume every cursor survives across commit. |

The situations above differ from **reading to the end of the result set**. When `next()` returns `false`, there are no more rows, but the result is not necessarily closed automatically. You must still call `close()` or ensure a `try-with-resources` block closes it. Nor should you infer that once a `ResultSet` has no more rows, the statement or connection has automatically released all resources.

```mermaid
stateDiagram-v2
    [*] --> Open: Statement executes query
    Open --> Open: next / getXXX while valid
    Open --> Closed: ResultSet.close()
    Open --> Closed: Statement.close()
    Open --> Closed: Re-execute Statement
    Open --> Closed: Default getMoreResults()
    Open --> Closed: Connection closed or holdability event
    Closed --> [*]
```

This diagram illustrates the common lifecycle and does not cover every special option of multi-result APIs. After `ResultSet` has closed, the developer must treat it as **no longer usable**.

## 4. What Does Re-Executing the Same `Statement` Do to the Old Result?

According to default JDBC rules, **each `Statement` can keep only one current `ResultSet` open at a time**. Therefore, execution methods on the same `Statement` normally **implicitly close the current result** before creating the next one.

Suppose there is a table `products(id, name, price)` with matching rows. The following snippet illustrates the bug:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import javax.sql.DataSource;

public final class IncorrectResultSetReuse {
    public static void run(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {

            try (ResultSet first = statement.executeQuery(
                    "SELECT id, name FROM products ORDER BY id")) {
                if (first.next()) {
                    System.out.println(first.getString("name"));
                }

                // Same Statement: this call implicitly closes ResultSet `first`.
                try (ResultSet second = statement.executeQuery(
                        "SELECT COUNT(*) AS total FROM products")) {
                    if (second.next()) {
                        System.out.println("So san pham: " + second.getLong("total"));
                    }
                }

                // Wrong: `first` is already closed, so this will throw SQLException.
                first.next();
            }
        }
    }
}
```

Pay attention to the execution order. Before the product count query, `first` is still valid. As soon as `statement.executeQuery(...)` runs a second time, the statement no longer keeps the first result. Closing `second` **does not restore** `first`. The outer `try-with-resources` may call `first.close()` again at the end, but closing an already-closed `ResultSet` does not reopen it.

This applies equally to `PreparedStatement`. If you bind new parameters and call `preparedStatement.executeQuery()` again, the `ResultSet` from the previous execution **cannot be used further**. Scrollable cursor modes like `TYPE_SCROLL_INSENSITIVE` also do not protect the old result when the statement is re-executed.

## 5. The Right Way When Processing Results Sequentially

If you only need to read the first result and then run the second, the simplest approach is to **finish and close the first result before re-executing the statement**:

```java
try (Connection connection = dataSource.getConnection();
     Statement statement = connection.createStatement()) {

    try (ResultSet products = statement.executeQuery(
            "SELECT id, name FROM products ORDER BY id")) {
        while (products.next()) {
            System.out.println(products.getLong("id") + ": "
                    + products.getString("name"));
        }
    } // `products` closes here.

    try (ResultSet totals = statement.executeQuery(
            "SELECT COUNT(*) AS total FROM products")) {
        if (totals.next()) {
            System.out.println("Tong: " + totals.getLong("total"));
        }
    }
}
```

If you need to keep data from the first result to compare with the second, you can **copy the required values into Java variables or objects** while the first result is still open. Then close the first `ResultSet`, run the next query, and process the saved data.

```java
long productId;
String productName;

try (ResultSet product = statement.executeQuery(
        "SELECT id, name FROM products WHERE id = 1")) {
    if (!product.next()) {
        throw new SQLException("Khong tim thay san pham");
    }
    productId = product.getLong("id");
    productName = product.getString("name");
}

try (ResultSet count = statement.executeQuery(
        "SELECT COUNT(*) AS total FROM products")) {
    if (count.next()) {
        System.out.printf("San pham %d (%s), tong=%d%n",
                productId, productName, count.getLong("total"));
    }
}
```

This is an illustrative snippet inside a method that already has a valid `Statement statement`. When copying data, consider size: storing a few fields or a list of IDs is simple, whereas **loading millions of rows into memory just to avoid using two statements is not a good solution**.

## 6. What If You Need to Keep Two `ResultSet`s Open Simultaneously?

In DBMSs and drivers that support this usage properly, if you need to interleave reading two independent results, create **two separate `Statement` objects** instead of re-executing one statement:

```java
try (Connection connection = dataSource.getConnection();
     Statement firstStatement = connection.createStatement();
     Statement secondStatement = connection.createStatement()) {

    try (ResultSet first = firstStatement.executeQuery(
                    "SELECT id FROM products ORDER BY id");
         ResultSet second = secondStatement.executeQuery(
                    "SELECT id FROM categories ORDER BY id")) {

        if (first.next()) {
            System.out.println("Product: " + first.getLong("id"));
        }
        if (second.next()) {
            System.out.println("Category: " + second.getLong("id"));
        }
        if (first.next()) {
            System.out.println("Next product: " + first.getLong("id"));
        }
    }
}
```

This example assumes tables `products` and `categories` exist; the goal is to illustrate **two statements owning two separate results**. Re-executing `secondStatement` will not trigger the JDBC rule that automatically closes `firstStatement`'s current result.

However, **not every driver or fetch mode supports interleaved queries identically on the same physical connection**. A driver may be streaming data row by row, using a server-side cursor, or have protocol limitations. Some DBMSs/drivers require completely reading or closing one result stream before sending another command, even with two `Statement`s. Test the exact driver/DBMS configuration or process sequentially, or use separate connections if truly independent queries are needed.

When both queries must belong to **the same transaction**, do not arbitrarily move each query onto a separate `Connection` to work around result restrictions: two connections normally mean two separate transaction sessions. When consistency is required, choose a mechanism supported by the DBMS and design transaction boundaries deliberately.

## 7. `PreparedStatement` Is Reusable—What About `ResultSet`?

One benefit of `PreparedStatement` is that it lets you prepare a parameterized SQL statement and execute it multiple times with different values without creating a new prepared statement each time. However, **each new execution still ends the lifecycle of the previous current result**.

Example reading each product's name from a list of IDs:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

public final class ProductLookup {
    private final DataSource dataSource;

    public ProductLookup(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void printNames(List<Long> ids) throws SQLException {
        String sql = "SELECT name FROM products WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            for (Long id : ids) {
                statement.setLong(1, id);

                try (ResultSet result = statement.executeQuery()) {
                    if (result.next()) {
                        System.out.println(result.getString("name"));
                    }
                } // Closes result before the next executeQuery.
            }
        }
    }
}
```

The code above assumes a valid ID list and table. If `null` can appear in the list, check before passing to `setLong`. Querying ID by ID works well to **illustrate resource lifecycle**; for large ID lists, consider querying multiple IDs at once, `JOIN`, or batching as supported by the DBMS to reduce network round-trips.

You do not need to close `PreparedStatement` after each `executeQuery` if you still want to reuse it for the next query. Close **the result of each execution**, and then close the prepared statement when all work is finished.

## 8. How `Statement.close()` and `Connection.close()` Affect Results

A `ResultSet` is attached to the statement that created it. When closing `Statement`, JDBC also closes its current `ResultSet` if present. Therefore, you cannot write a method that creates a local statement, closes the statement, and **returns the `ResultSet` to the caller for later use**.

Incorrect design example:

```java
// Wrong: Returned ResultSet depends on an already-closed Statement.
public ResultSet fetchRows(Connection connection) throws SQLException {
    try (Statement statement = connection.createStatement()) {
        return statement.executeQuery("SELECT id FROM products");
    }
}
```

When `fetchRows` exits, the `try-with-resources` block closes the statement, causing the returned result to already be closed. If `Connection` is also closed inside the method, the result is even less usable.

**Proper design:** return independent data objects, or pass a callback/mapper to **read `ResultSet` while the statement remains open**. Example mapping to a `List`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class ProductIdRepository {
    private final DataSource dataSource;

    public ProductIdRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<Long> findIdsWithStock() throws SQLException {
        String sql = "SELECT id FROM products WHERE stock > 0 ORDER BY id";
        List<Long> ids = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql);
             ResultSet result = statement.executeQuery()) {

            while (result.next()) {
                ids.add(result.getLong("id"));
            }
        }

        return ids; // Java data, independent of closed ResultSet.
    }
}
```

This example is suitable if the number of IDs is within a manageable size. For large data, return paginated data, a cursor with a clearly managed lifecycle, or a streaming mechanism **that binds resource closing to the consumer's lifecycle**. Do not return a lazy `Stream` backed by a `ResultSet` that is closed before the stream is consumed.

When using a connection pool, `Connection.close()` may return the handle to the pool rather than immediately closing the physical connection. Even so, application code **must not continue using** a `Statement` or `ResultSet` attached to the closed handle; the result does not become independent just because the physical connection may be reused.

## 9. Why Is `try-with-resources` the Preferred Management Approach?

`Connection`, `Statement`, and `ResultSet` all implement `AutoCloseable`, so Java can close them automatically when exiting the `try` block, even if an exception or `return` occurs. Resources are closed in **the reverse order of declaration**.

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql);
     ResultSet result = statement.executeQuery()) {
    while (result.next()) {
        // Process each row.
    }
} // Closes ResultSet, then PreparedStatement, finally Connection.
```

In practice, closing `Statement` already closes the current result, yet **declaring `ResultSet` explicitly** still helps express resource ownership, close earlier when needed, and control multi-result cases easily. Closing an already-closed resource does not mean that resource can be reused.

In `try-with-resources`, if processing throws a `SQLException` and a `close()` operation also throws an error, the close exception is typically recorded as a **suppressed exception** on the primary error. You can inspect it via `Throwable.getSuppressed()` for diagnostics; avoid careless `finally` blocks where a close error masks the original query error.

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, productId);
    try (ResultSet result = statement.executeQuery()) {
        // Can process and return right here; resources are still closed.
    }
}
```

In the snippets above, assume variables `dataSource`, `sql`, and `productId` are already declared in an appropriate scope. What matters is ensuring `ResultSet` **does not outlive the statement or connection** it depends on.

## 10. Special Case: One SQL Command Returning Multiple Results

Some drivers and DBMSs can return multiple results from a single `Statement.execute(...)` call, such as consecutive result sets and update counts from a stored procedure or DBMS-supported command. In that case, the application can use `getResultSet()`, `getUpdateCount()`, and `getMoreResults()` to iterate through each result.

**By default, `getMoreResults()` closes the current `ResultSet`**. The sequential loop below explicitly closes each `ResultSet` before moving to the next result:

```java
boolean hasResultSet = statement.execute(sql);

while (true) {
    if (hasResultSet) {
        try (ResultSet result = statement.getResultSet()) {
            while (result.next()) {
                // Process one ResultSet from this execute call.
            }
        }
    } else {
        int updateCount = statement.getUpdateCount();
        if (updateCount == -1) {
            break; // No more results or update counts.
        }
        System.out.println("So hang anh huong: " + updateCount);
    }

    hasResultSet = statement.getMoreResults();
}
```

This snippet is placed in a context with a valid `Statement statement` and `String sql`. `getMoreResults()` returning `false` **does not necessarily** mean there are no more results: the next result could be an **update count**. That is why the loop also checks `getUpdateCount() == -1` to conclude all results are exhausted.

### Can multiple `ResultSet`s from a single `execute()` be kept open?

JDBC also has an overload:

```java
statement.getMoreResults(Statement.KEEP_CURRENT_RESULT);
```

with control constants such as:

| Constant | Meaning when moving to the next result |
| --- | --- |
| `Statement.CLOSE_CURRENT_RESULT` | Close the current result. |
| `Statement.KEEP_CURRENT_RESULT` | Request keeping the current result open. |
| `Statement.CLOSE_ALL_RESULTS` | Close all open results of the statement. |

**Support for keeping multiple results open simultaneously depends on the driver/DBMS.** Check `DatabaseMetaData.supportsMultipleOpenResults()` before designing around this style, and you must still manage closing every kept result. `KEEP_CURRENT_RESULT` is a special case for **a sequence of multiple results from one execution**, and should not be used arbitrarily to keep a result open after calling `executeQuery()` again with a new SQL statement.

## 11. What Is `closeOnCompletion()`?

Since JDBC 4.1, `Statement` has a mechanism to **close the statement once all dependent `ResultSet`s have been closed**, via:

```java
statement.closeOnCompletion();
```

This is an **opt-in** choice. It is useful in certain designs that hand off `ResultSet` reading rights: once the consumer closes all dependent results, the statement can close itself without needing a separate `close()` call at an exact location. However, once this mode is enabled, closing the result can make **the statement unusable for the next execution**. Therefore, if the goal is to reuse a `PreparedStatement` in a loop, manage the statement with normal `try-with-resources` and **do not enable `closeOnCompletion()` without accounting for that lifecycle**.

You can check an object's state via `statement.isClosed()` or `resultSet.isClosed()` when the driver supports the respective APIs. However, checking `isClosed() == false` at one moment **does not replace resource ownership and closing order**: a subsequent statement or another thread can still invalidate the result. Application code should also not share `Statement` or `ResultSet` across threads without explicitly designed guarantees and synchronization.

## 12. `commit()` and Holdability: Different from Re-Executing a Statement

JDBC has the concept of **result set holdability**: whether a result can be kept open across `commit()` or must be closed on commit. Two related constants are:

| Holdability | Meaning |
| --- | --- |
| `ResultSet.HOLD_CURSORS_OVER_COMMIT` | Results may remain open across commit if the DBMS/driver supports that mode. |
| `ResultSet.CLOSE_CURSORS_AT_COMMIT` | Results are closed when the transaction commits. |

You can check driver support via `DatabaseMetaData.supportsResultSetHoldability(...)` and the current state via `connection.getHoldability()`. Some statement-creation methods also allow specifying holdability at creation time, if supported by the implementation.

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class HoldabilityInspector {
    public static void inspect(Connection connection) throws SQLException {
        int current = connection.getHoldability();
        System.out.println(current == ResultSet.HOLD_CURSORS_OVER_COMMIT
                ? "Cursor co the duoc giu qua commit"
                : "Cursor dong khi commit theo holdability hien tai");

        boolean supported = connection.getMetaData().supportsResultSetHoldability(
                ResultSet.HOLD_CURSORS_OVER_COMMIT);
        System.out.println("Ho tro HOLD_CURSORS_OVER_COMMIT: " + supported);
    }
}
```

**Holdability only describes behavior related to `commit()`; it does not mean a `ResultSet` survives `Statement.close()` or re-executing the same statement.** Even in hold-cursors-over-commit mode, you must still close the result after finishing processing. Exact behavior may depend on the DBMS, driver, and `ResultSet` type.

Do not rely on cursors spanning multiple transactions unless business requirements genuinely demand it. Long-lived cursors and transactions can hold server resources, hinder data cleanup, or cause issues when connections drop. For large datasets, design explicit pagination or streaming reads.

## 13. Large Results, Streaming, and Connection Pools

For queries returning many rows, some drivers can fetch data incrementally instead of loading the entire result into Java memory. APIs like `Statement.setFetchSize(...)` are **hints** for the driver to adjust how many rows to fetch per round-trip, though effectiveness and conditions for enabling streaming depend on the driver/DBMS. In some configurations, the driver requires a transaction or specific cursor type to stream.

In such cases, **re-executing the statement or closing the statement** before finishing reading the result can render the streaming data inaccessible. An open result can also hold network resources, cursors, and pool connections longer than expected.

Example of row-by-row processing within a managed connection scope:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ReportExporter {
    public static void export(DataSource dataSource) throws SQLException {
        String sql = "SELECT id, name FROM products ORDER BY id";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setFetchSize(500); // Hint; behavior depends on driver.

            try (ResultSet result = statement.executeQuery()) {
                while (result.next()) {
                    long id = result.getLong("id");
                    String name = result.getString("name");
                    // Write id/name to sink row by row, do not keep ResultSet outside try.
                }
            }
        }
    }
}
```

The example does not assume the driver will necessarily stream 500 rows at a time. If writing to a file or slow network inside the loop, the connection may be held for a very long time; measure actual load and consider batching, pagination with a stable sort key, or a dedicated export pipeline. Even with a connection pool, **timely `close()` remains the most important responsibility**.

## 14. Diagnosing Errors and Avoiding Resource Leaks

When using a closed `ResultSet`, many drivers throw a `SQLException` with a message such as `ResultSet is closed`. The message text, SQLState, and error code are implementation-dependent, so business logic should not rely on matching a specific message string.

Points to check in order:

1. Was `ResultSet` created from the **same `Statement`** that was just re-executed?
2. Did a `statement.close()` call or `try-with-resources` block end **before the consumer finished reading**?
3. Did a method return a `ResultSet` outside the lifetime of `Statement`/`Connection`?
4. Was `getMoreResults()` called and inadvertently closed the current result?
5. Did a transaction `commit()` while holdability required closing the cursor?
6. Did a framework or pool close the connection according to its own lifecycle?

| Design mistake | Symptom | How to fix |
| --- | --- | --- |
| Reusing `Statement` mid-iteration | `next()` or `getXXX()` on the old result fails. | Finish processing the old result first, or use another statement if the driver allows. |
| Returning `ResultSet` from a method that closed the statement | Caller receives an invalid result. | Map data directly inside scope, return DTO/List, or use a callback. |
| Forgetting `ResultSet.close()` | Cursor/DB resources may be held too long. | Declare `ResultSet` in `try-with-resources`. |
| Forgetting `Connection.close()` | Pool may exhaust because connections are not returned. | Close connection or let framework manage it under a clear contract. |
| Enabling `closeOnCompletion()` then trying to re-execute | Statement closes when the last result closes. | Use normal `try-with-resources` if statement reuse is needed. |
| Holding a cursor across an inappropriate transaction | Result closes on commit or holds resources too long. | Check holdability, transaction boundaries, and data reading design. |

**Do not automatically recover by catching `SQLException` and re-executing the query.** If data has changed or the transaction is in a different state, the new result may differ from the old data. Fix the actual resource lifecycle issue and decide explicitly when re-querying is appropriate.

## 15. Exercises and Self-Check Questions

### Exercise 1: Find and fix the re-execution bug

The following snippet has a lifecycle bug:

```java
ResultSet users = statement.executeQuery("SELECT id FROM users");
while (users.next()) {
    long userId = users.getLong("id");
    ResultSet orders = statement.executeQuery(
            "SELECT id FROM orders WHERE user_id = " + userId);
    // Iterate orders...
}
```

Explain why the outer loop breaks after the second execution, then fix it in two ways: (1) use two separate `PreparedStatement`s and bind `userId` with `?`, if the driver allows two open results concurrently; (2) finish reading user IDs into a bounded-size list and query orders after closing the user result. For very large data, consider a `JOIN` instead of querying per user.

### Exercise 2: Check whether results remain open

Write a test program on your own database with two simple SQL queries. Create a `Statement`, call `executeQuery()` the first time, save the `ResultSet`, then call `executeQuery()` a second time. Observe `first.isClosed()` and calling `first.next()` inside a `try/catch` block for `SQLException`. Then fix the program to close the first result before querying again and use `try-with-resources` for all resources.

### Self-Check Questions

1. **Can one `Statement` keep two independent `ResultSet`s open by default after two `executeQuery()` calls?** No. A new execution closes the statement's current result per default rules.
2. **If `ResultSet.next()` returns `false`, has the result automatically closed?** Do not assume so. You must still close the result properly.
3. **Is it valid to close `Statement` and then return `ResultSet` to the caller?** No, because `ResultSet` depends on the already-closed statement.
4. **When using a connection pool, does closing the logical connection make the result independent?** No. JDBC resources belonging to that connection lose valid usability per the handle's lifecycle.
5. **Does `getMoreResults()` returning `false` guarantee there are no more results?** Not necessarily: you must check `getUpdateCount()`, because the next result could be an update count.
6. **Does `HOLD_CURSORS_OVER_COMMIT` keep `ResultSet` alive across `statement.close()`?** No. Holdability relates to `commit()`, and does not override statement closing rules.
7. **Should you enable `closeOnCompletion()` when you want to reuse a `PreparedStatement` across multiple iterations?** Normally no. That mechanism can close the statement once all dependent results are closed, causing subsequent executions to fail.

The core takeaway of JDBC lifecycle is: **`ResultSet` is tied to the statement that created it; re-executing or closing the statement makes the current result unusable**. Keep opening, reading, and closing results within a clear scope, avoid passing `ResultSet` outside the connection's scope, and choose a multi-result handling approach suitable for your actual driver.
