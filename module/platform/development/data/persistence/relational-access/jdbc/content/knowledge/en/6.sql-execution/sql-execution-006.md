# Using `executeLargeUpdate()` When Large Counts Are Needed in JDBC

## 1. The Problem: Affected Row Count Exceeds the `int` Limit

In **JDBC (Java Database Connectivity)**, Java applications access relational databases through APIs such as `Connection`, `Statement`, and `PreparedStatement`. When executing `INSERT`, `UPDATE`, or `DELETE`, an application often needs to know **how many rows were affected** to record outcomes, gather statistics, or verify business conditions.

The familiar API is `Statement.executeUpdate(...)` or `PreparedStatement.executeUpdate()`, which returns an `int`. Java's `int` type has a maximum value of:

```text
Integer.MAX_VALUE = 2_147_483_647
```

If a large-scale maintenance or data-import operation can affect more than **2,147,483,647 rows**, the `int` type lacks the range to represent the count. JDBC provides a group of APIs using `long`, notably **`executeLargeUpdate()`**, so applications can receive large counts without being constrained by the `int` limit.

For instance, a job archiving billions of records might need to mark old events as archived:

```sql
UPDATE audit_event
   SET archived = TRUE
 WHERE event_date < DATE '2025-01-01'
   AND archived = FALSE;
```

If the DBMS actually processes over two billion rows and the driver supports reporting large counts, the application should store the result as a `long`. Even when current data is still small, long-lived statistics-tracking systems should avoid designs that force counts into `int`.

> **Scope of this lesson:** `executeLargeUpdate()` only addresses the **data type representing the JDBC update count**. It does not speed up SQL on its own, split a statement into smaller parts, reduce lock holding time, or replace transaction design and resource control.

## 2. Comparing `executeUpdate()` and `executeLargeUpdate()`

| Aspect | `executeUpdate` | `executeLargeUpdate` |
| --- | --- | --- |
| Return type | `int` | `long` |
| Maximum range of Java type | `2_147_483_647` | `9_223_372_036_854_775_807` |
| How to call with `Statement` | `executeUpdate(sql)` | `executeLargeUpdate(sql)` |
| How to call with `PreparedStatement` | `executeUpdate()` | `executeLargeUpdate()` |
| Purpose | Retrieve affected row count or `0` for non-count statements | Same purpose, received as `long` |
| Automatically splits a large SQL statement? | No | No |
| Returns rows of a `SELECT`? | No | No |

The `long`-count API group was introduced in **JDBC 4.2 (Java 8)**. When developing on a JDK supporting this API, also check the **actual JDBC driver**: not all older drivers fully implement retrieving update counts beyond 32 bits. Some drivers may throw `SQLFeatureNotSupportedException` or have their own limits; nor should you assume every driver accurately reports a count exceeding `Integer.MAX_VALUE` just because Java code uses `long`.

Semantically, a successful `executeLargeUpdate()` result for a DML statement is the **number of rows JDBC/the driver reports as affected**; SQL statements that do not return an update count, such as some supported DDL statements, usually return `0`. If the SQL produces a `ResultSet`, choose the corresponding query-result API instead.

### Seeing the Issue Clearly with a Numeric Example

```java
long affectedRows = 3_000_000_000L;

System.out.println(affectedRows);         // 3000000000
System.out.println(Integer.MAX_VALUE);     // 2147483647

// Wrong if the exact value must be preserved:
int truncated = (int) affectedRows;
System.out.println(truncated);             // Value other than 3000000000

// Checked conversion instead of silently corrupting statistics:
// int exact = Math.toIntExact(affectedRows);
// The line above throws ArithmeticException because it exceeds int range.
```

This only illustrates Java type limits, **not a result from a specific database**. The `(int)` cast discards the upper bits of the `long` value and can produce an incorrect (even negative) number. If the system receives large counts, preserve `long` across processing layers and when storing statistics.

## 3. Usage with `Statement`

For SQL statements that do not need dynamic value binding, call `executeLargeUpdate(String sql)` on `Statement`:

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import javax.sql.DataSource;

public final class LargeUpdateWithStatement {
    public static long archiveAllOldEvents(DataSource dataSource)
            throws SQLException {
        String sql = """
                UPDATE audit_event
                   SET archived = TRUE
                 WHERE event_date < DATE '2025-01-01'
                   AND archived = FALSE
                """;

        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {

            long affectedRows = statement.executeLargeUpdate(sql);
            System.out.println("Rows reported by JDBC: " + affectedRows);
            return affectedRows;
        }
    }
}
```

This code uses **Java 17+** to write SQL as a text block. The example assumes the `audit_event` table has `event_date` and `archived` columns, the DBMS accepts the SQL syntax `DATE 'yyyy-mm-dd'`, and the driver supports the API. For products with different date syntax, adjust the SQL accordingly.

Execution flow:

1. `DataSource` provides a `Connection`.
2. `Connection.createStatement()` creates a `Statement`.
3. `executeLargeUpdate(sql)` sends SQL to the driver for execution and returns `long`.
4. `try-with-resources` closes `Statement`, then closes/returns `Connection`.

`Statement` is only suitable when the structure and **values in the SQL are determined by the program**. If the cutoff date, customer ID, or filter info comes from input, **do not concatenate input strings into SQL**. Use `PreparedStatement` to prevent SQL injection and pass properly typed parameters.

## 4. Usage with `PreparedStatement`: The Common Choice

With dynamic parameters, the recommended style is to prepare SQL with `?` placeholders, bind parameters via `setXxx(...)`, and then call the **no-argument `PreparedStatement.executeLargeUpdate()`**.

```java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.Objects;
import javax.sql.DataSource;

public final class AuditEventRepository {
    private final DataSource dataSource;

    public AuditEventRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public long archiveBefore(LocalDate cutoff) throws SQLException {
        Objects.requireNonNull(cutoff, "cutoff");

        String sql = """
                UPDATE audit_event
                   SET archived = ?
                 WHERE event_date < ?
                   AND archived = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setBoolean(1, true);
            statement.setDate(2, Date.valueOf(cutoff));
            statement.setBoolean(3, false);

            return statement.executeLargeUpdate();
        }
    }
}
```

In the method above:

- `setBoolean(1, true)` is the new value of `archived`.
- `setDate(2, Date.valueOf(cutoff))` is the cutoff date.
- `setBoolean(3, false)` selects only rows not yet archived.
- `executeLargeUpdate()` sends the bound SQL and returns a `long` count.

To run, the schema and driver must support the corresponding column types. Boolean syntax and date representation may differ across DBMSs. The example uses an application-configured `DataSource` and does not set up its own transaction, because transaction policy may live in the service layer.

**Do not pass an SQL string into `PreparedStatement.executeLargeUpdate(...)`.** With `PreparedStatement`, the SQL is supplied when calling `connection.prepareStatement(sql)`; the execution method to use is the **no-parameter** overload. By contrast, `Statement.executeLargeUpdate(sql)` requires SQL at the call itself.

### Why Return `long` from the Repository Layer?

Suppose the repository properly calls `executeLargeUpdate()` but declares:

```java
// Poor design for business logic that might exceed int:
public int archiveBefore(LocalDate cutoff) throws SQLException {
    long affectedRows = /* call executeLargeUpdate() */;
    return (int) affectedRows;
}
```

This method still silently loses the ability to represent large counts. Instead, propagate **`long` from the repository through services, DTOs, logs, metrics, messages/events, and reporting storage**. If an external API only supports `int`, define an overflow-handling policy (for example, rejecting with a clear error or splitting the work) instead of an unchecked cast.

## 5. What Does the Count Returned by the Driver Actually Mean?

Do not confuse **affected row count** with **records matched by a query condition**, **modified columns**, **generated keys**, or **records successfully processed in business terms**.

Example:

```sql
UPDATE account
   SET status = 'ACTIVE'
 WHERE status = 'ACTIVE';
```

Different DBMSs/drivers can be configured differently regarding whether they report **matched rows** versus **rows whose values actually changed**. Therefore, **the detailed meaning of an update count can depend on the product, driver, and SQL statement**. Do not use the count as a business condition requiring strict cross-DBMS equivalence without verification.

Common scenarios:

| Result | Cautious Interpretation |
| --- | --- |
| `0L` from an `UPDATE` | The driver reports no rows affected under its semantics |
| `1L` | The driver reports one row affected; can verify a single-record update in a validated model |
| `2_500_000_000L` | A valid large count in the `long` range, if actually reported by driver and DB |
| `0L` from a supported DDL | No update count to report; does not mean "DDL had no effect" |
| `SQLException` | Operation did not complete along the success path; handle error and transaction state |

`executeLargeUpdate()` does not return individual rows or a list of primary keys. If you need row data after an update, depending on the SQL and driver you may need `executeQuery()`, a `RETURNING` feature, or another supported API. If you need generated keys, you must request and read `getGeneratedKeys()` per the JDBC and driver contract.

Example retrieving generated keys when supported by the driver:

```java
String sql = "INSERT INTO audit_job(job_name) VALUES (?)";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             sql, Statement.RETURN_GENERATED_KEYS)) {

    statement.setString(1, "archive-events");
    long inserted = statement.executeLargeUpdate();

    try (java.sql.ResultSet keys = statement.getGeneratedKeys()) {
        if (inserted > 0 && keys.next()) {
            long jobId = keys.getLong(1);
            System.out.println("New job ID: " + jobId);
        }
    }
}
```

This snippet assumes the key column is configured by the DB as **auto-generated** and the driver supports `getGeneratedKeys()`. `inserted` is the reported row count, while `jobId` is the generated key value: **the two values cannot substitute for each other**. `Statement` here is `java.sql.Statement` and must be imported accordingly.

## 6. Distinguishing `executeLargeUpdate()` from Other Count APIs

`Statement` has several APIs related to update results. Choosing the right method depends on whether the SQL returns data rows, a row count, or multiple results:

| API | Returns | Use When |
| --- | --- | --- |
| `executeQuery(sql)` / `PreparedStatement.executeQuery()` | `ResultSet` | SQL statement returns a data table such as `SELECT` |
| `executeUpdate(sql)` / `PreparedStatement.executeUpdate()` | `int` | Standard DML/DDL when `int` range is sufficient |
| `executeLargeUpdate(sql)` / `PreparedStatement.executeLargeUpdate()` | `long` | DML/DDL requiring a `long`-range count |
| `execute(sql)` / `PreparedStatement.execute()` | `boolean` | A statement may return `ResultSet`, an update count, or multiple results |
| `getUpdateCount()` | `int` | Reading the current update count after `execute(...)` |
| `getLargeUpdateCount()` | `long` | Reading the current update count in `long` range after `execute(...)` |
| `executeBatch()` | `int[]` | Executing a batch and receiving `int` counts |
| `executeLargeBatch()` | `long[]` | Executing a batch and receiving `long` counts |

When you only need the count from a single `UPDATE`, **calling `executeLargeUpdate()` directly is the clearest approach**. There is no need to call `execute()` and then ask `getLargeUpdateCount()` unless you must handle multiple result types.

### `getLargeUpdateCount()` When Using `execute()`

For SQL statements that may produce multiple results (especially certain stored procedures or driver-specific SQL forms), `execute()` returns `true` if the **first result is a `ResultSet`**; `false` if the first result is an update count or there is no result. It **is not a success/failure boolean**.

A mixed-result reading pattern:

```java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public static void consumeAllResults(Statement statement, String sql)
        throws SQLException {
    boolean hasResultSet = statement.execute(sql);

    while (true) {
        if (hasResultSet) {
            try (ResultSet rs = statement.getResultSet()) {
                while (rs.next()) {
                    // Process data of the current ResultSet.
                }
            }
        } else {
            long updateCount = statement.getLargeUpdateCount();
            if (updateCount == -1L) {
                break; // No more results to process.
            }
            System.out.println("Update count: " + updateCount);
        }

        hasResultSet = statement.getMoreResults();
    }
}
```

The snippet illustrates a static method placed inside a class and receiving an open `Statement` managed by the caller. When using `getLargeUpdateCount()`, **`-1L` is the sentinel indicating "no current update count"**, distinct from an actual affected row count. Distinguish this sentinel from a successful `executeLargeUpdate()` result (a non-negative count or `0`).

`getMoreResults()` by default advances to the next result and closes the current `ResultSet`. Explicitly closing `ResultSet` with `try-with-resources` still makes the resource lifecycle clear. Support for multiple results and stored procedure interaction depend on the driver and DBMS.

## 7. When Executing Batches: `executeLargeBatch()` and `long[]`

If the program uses `addBatch()` to group multiple update statements, the corresponding large-count method is **`executeLargeBatch()`**, which returns a **`long[]` array**. This is a different API from `executeLargeUpdate()`:

```mermaid
flowchart TD
    A[Application needs to update data] --> B{Single statement or multiple in a batch?}
    B -->|Single statement| C[PreparedStatement.executeLargeUpdate]
    C --> D[long: statement count]
    B -->|Multiple statements| E[PreparedStatement.addBatch multiple times]
    E --> F[executeLargeBatch]
    F --> G["long[]: count/status for each batch item"]
```

Example updating the status of multiple customers. This is a batch of small statements to illustrate the API; billions of records are not required to use it:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

public final class BatchArchive {
    public static long[] archiveCustomers(
            DataSource dataSource, List<Long> customerIds)
            throws SQLException {

        String sql = "UPDATE customer SET archived = ? WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            for (Long customerId : customerIds) {
                if (customerId == null) {
                    throw new IllegalArgumentException(
                            "customerIds must not contain null");
                }
                statement.setBoolean(1, true);
                statement.setLong(2, customerId);
                statement.addBatch();
            }

            return customerIds.isEmpty()
                    ? new long[0]
                    : statement.executeLargeBatch();
        }
    }
}
```

Each element of `long[]` corresponds to one statement in the batch per the JDBC contract, but **not every element is necessarily a non-negative count**. JDBC uses several special constants:

| Value | Constant Name | Meaning |
| --- | --- | --- |
| `>= 0` | Specific count | Number of affected rows reported by the driver for that item |
| `Statement.SUCCESS_NO_INFO` (`-2`) | Succeeded, no exact count | Number of affected rows is unknown |
| `Statement.EXECUTE_FAILED` (`-3`) | A statement in the batch failed | Usually appears in error results from drivers that continue processing batches |

Therefore, **do not sum all elements with `sum()` and treat the result as an exact total**. The two negative values represent statuses, not negative row counts.

### Summing a Batch When Full Data Is Available

```java
import java.sql.Statement;
import java.util.OptionalLong;

public static OptionalLong exactBatchTotal(long[] counts) {
    long total = 0L;
    for (long count : counts) {
        if (count == Statement.SUCCESS_NO_INFO) {
            return OptionalLong.empty(); // Insufficient exact counts.
        }
        if (count == Statement.EXECUTE_FAILED) {
            throw new IllegalStateException(
                    "Batch has a failed command");
        }
        if (count < 0L) {
            throw new IllegalArgumentException(
                    "Unexpected update count: " + count);
        }
        total = Math.addExact(total, count);
    }
    return OptionalLong.of(total);
}
```

The method above considers the total exact only when **every element is a non-negative count**. `Math.addExact(long, long)` throws `ArithmeticException` if addition overflows `long`; this can matter when summing counts across many jobs, even if individual results fit within range.

### Batch Errors and `BatchUpdateException`

When a batch encounters an error, the driver may stop immediately or continue processing remaining statements depending on its capabilities and policy. `BatchUpdateException` lets you inspect the update counts provided by the driver:

```java
import java.sql.BatchUpdateException;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Arrays;

public static long[] runLargeBatch(PreparedStatement statement)
        throws SQLException {
    try {
        return statement.executeLargeBatch();
    } catch (BatchUpdateException error) {
        long[] reported = error.getLargeUpdateCounts();
        System.err.println(
                "Reported batch counts: " + Arrays.toString(reported));
        throw error;
    }
}
```

This snippet only shows how to read error details; the caller must decide on rollback, logging, and subsequent handling. **Update counts do not implicitly state which commands committed**: that also depends on auto-commit, transactions, and driver behavior. Avoid automatically re-running the entire batch without knowing whether earlier changes were already committed.

## 8. Transactions and Statement Scale Are Separate Concerns

Suppose an `UPDATE` touches several billion rows. Switching from `executeUpdate()` to `executeLargeUpdate()` **does not make the SQL run faster** and does not reduce database cost:

- The DBMS still has to locate and update the matching rows; it may hold locks or generate massive amounts of transaction log.
- A huge transaction can pressure memory, log storage, replicas, and recovery mechanisms.
- If the connection drops during commit, the client may **not know for sure whether the transaction was persisted**.
- A valid `long` count does not guarantee the SQL satisfied the intended business semantics; `WHERE` conditions and impact scope still need verification.

For very large update commands, consider **chunking by key range, timestamp, or batches** at the business design layer to control transactions and resources. Each batch can use `executeLargeUpdate()` and then sum the counts using `long`/`Math.addExact(...)`. However, the sum across batches is accurate only when the partitioning neither double-counts nor skips rows and safely handles concurrent data changes.

### Example of a Transaction Wrapping an Update Statement

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.time.LocalDate;
import javax.sql.DataSource;

public static long archiveInOwnTransaction(
        DataSource dataSource, LocalDate cutoff) throws SQLException {

    String sql = """
            UPDATE audit_event
               SET archived = TRUE
             WHERE event_date < ? AND archived = FALSE
            """;

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            long count;
            try (PreparedStatement statement =
                         connection.prepareStatement(sql)) {
                statement.setDate(
                        1, java.sql.Date.valueOf(cutoff));
                count = statement.executeLargeUpdate();
            }

            connection.commit();
            return count;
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
```

This example assumes a connection that the method **owns itself**; applications using a transaction manager must let the transaction management layer coordinate commit/rollback and must not change `autoCommit` themselves. When `commit()` fails due to a network error, `rollback()` may also fail or fail to prove the data was not committed. Therefore, do not blindly retry high-impact statements; consider checkpoints/idempotency keys or state reconciliation before re-running.

## 9. Checking Driver Capabilities and JDBC Compatibility

Having the API present in the JDK **is not enough to claim the running driver accurately reports large counts**. When migrating an application to `executeLargeUpdate()`:

1. **Verify JDK and driver:** use a JDK with JDBC 4.2+ and a compatible driver supported by the project.
2. **Test on the target database:** run small `UPDATE` statements with known counts to verify the method works and SQL returns the right semantics.
3. **Read driver limitations:** some older drivers may not fully implement large update counts, may report unsupported, or may remain constrained by the `int` API's limits.
4. **Keep `long` end-to-end:** parameters, variables, DTOs, serialization, metrics, and reporting storage must all be able to represent large numbers.
5. **Design realistic data scenarios:** if the application truly can affect billions of rows, test in a suitable environment; testing a few rows proves API syntax works, **not that the driver accurately handles counts beyond the `int` limit**.

`DatabaseMetaData` has related capability methods such as `supportsBatchUpdates()` to check whether the driver/DB declares batch support. However, **there is no basis to treat the batch-support flag as a guarantee that large update counts are reported accurately**. Evaluate the driver version and actual capabilities of `executeLargeUpdate()`/`executeLargeBatch()`.

### Should You Fall Back to `executeUpdate()` If `executeLargeUpdate()` Fails?

Do not automatically call `executeUpdate()` **immediately after `executeLargeUpdate()` fails** without analyzing the cause. If the earlier call already sent SQL and the outcome is unclear, executing it again could **apply duplicate updates** or cause business errors.

If a driver genuinely does not support large update counts, an alternative strategy must be decided **before executing the statement** (such as configuring a different driver version or splitting the operation into batches with small counts without double-counting). Never build a fallback mechanism that can re-execute the exact SQL statement that just failed midway.

## 10. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Using `long` lets the database update more rows" | Only changes the returned count range; database capacity does not change |
| "A huge update always needs one huge transaction" | Choose transaction boundaries by business needs; chunking may be necessary |
| "Every JDBC driver accurately returns large numbers" | Driver capabilities and versions must be checked |
| "`executeLargeUpdate()` automatically paginates SQL" | The method does not split statements |
| "A count of `0` means SQL didn't run" | The statement may have run and affected zero rows, or be a DDL with no update count |
| "`getLargeUpdateCount()` is equivalent to `executeLargeUpdate()`" | One executes SQL, the other reads the current update count after `execute()` |
| "`executeLargeBatch()` returns the total row count" | Returns a `long[]` array for each batch item |
| "Every element of `long[]` is a row count" | May contain `SUCCESS_NO_INFO` or `EXECUTE_FAILED` constants |
| "You can cast `long` to `int` for compatibility" | Casting can corrupt numbers; use `Math.toIntExact` if checking is truly needed |
| "Seeing `SQLException` guarantees no updates occurred" | Execution/commit outcome may be uncertain on connection errors |
| "`setLargeMaxRows()` increases the update count" | It relates to limiting `ResultSet` rows, not increasing DML row-counting ability |

## 11. Example Using the Count in a Service Layer

When an API returns a count for a background job, model it as `long`:

```java
import java.sql.SQLException;
import java.time.LocalDate;

public final class ArchiveService {
    private final AuditEventRepository repository;

    public ArchiveService(AuditEventRepository repository) {
        this.repository = repository;
    }

    public String archiveBefore(LocalDate cutoff) throws SQLException {
        long rows = repository.archiveBefore(cutoff);
        return "Archived rows reported by JDBC: " + rows;
    }
}
```

`AuditEventRepository` is the class defined in Section 4. In a real application, returning a string is illustrative only; you can record metrics, return a DTO with a `long affectedRows` field, or update a progress record. If a job has multiple steps, distinguish **processed rows**, **affected rows**, **failed rows**, and **committed rows** to avoid misleading reports.

When serializing counts to JSON, using a 64-bit integer in Java does not guarantee every client preserves full numeric precision. For instance, some JavaScript environments represent JSON integers using `Number` and only guarantee precision up to `Number.MAX_SAFE_INTEGER` (`9_007_199_254_740_991`). For large integers exceeding the client's safe threshold, consider representing them as decimal strings per the API contract; this is an API data-serialization concern, not a limitation of `executeLargeUpdate()`.

## 12. Practice Exercises and Self-Check Questions

**Exercise 1 – Converting an existing method.** Given a repository currently using:

```java
public int deleteExpired(Connection connection, java.sql.Date cutoff)
        throws SQLException {
    String sql = "DELETE FROM audit_event WHERE event_date < ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setDate(1, cutoff);
        return statement.executeUpdate();
    }
}
```

Convert it to use `executeLargeUpdate()` and return `long`. Explain why **only changing the receiving variable type to `long` while still calling `executeUpdate()`** fails to solve the `int` update count limit.

**Exercise 2 – Analyzing counts.** A statistic across three batches yields `1_500_000_000L`, `1_200_000_000L`, and `900_000_000L`. Compute the total using `long`. If you cast the sum to `int`, what happens? Use `Math.addExact` to add them and `Math.toIntExact` to explicitly detect values that cannot be represented as `int`.

**Exercise 3 – Batch with unknown status.** Suppose `executeLargeBatch()` returns:

```java
long[] counts = {2L, Statement.SUCCESS_NO_INFO, 5L};
```

Can you conclude the exact total updated rows is `7`? Why or why not? Use `exactBatchTotal(...)` from Section 7 to verify.

**Exercise 4 – Mid-way error.** An `UPDATE` statement is sent successfully, but the connection drops before the application receives the result. Should you automatically re-run the same statement when catching `SQLException`? Propose how to use transaction boundaries, checkpoints, or idempotency mechanisms to avoid duplicate effects.

**Exercise 5 – Choosing the right API.** For each scenario, choose the JDBC method and result data type: (a) `SELECT` a list of 10 rows; (b) `UPDATE` that may touch billions of rows; (c) batch of many `UPDATE` statements with large counts; (d) stored procedure that may return multiple result types; (e) `INSERT` needing to read newly generated keys.

### Takeaways

`executeLargeUpdate()` is the JDBC method for **executing an update SQL statement and returning a `long` count** when the number of affected rows may exceed the `int` range. With `Statement`, call `executeLargeUpdate(sql)`; with `PreparedStatement`, bind parameters and call `executeLargeUpdate()`. When using batches, switch to `executeLargeBatch()` and handle each value/status in `long[]`. Always keep `long` end-to-end across the system, verify driver capabilities, and place transaction management, retry safety, and SQL performance where they belong.
