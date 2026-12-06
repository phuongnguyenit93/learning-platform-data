# Calling Stored Procedures with IN, OUT, and Multiple Results

When a business operation needs to **send inputs into the database, receive computed scalar outputs back, and read multiple result sets**, a plain `SELECT` statement is not always the best interface. A stored procedure can accept **IN** parameters, return **OUT** parameters, perform `INSERT`/`UPDATE` statements, and send one or more `ResultSet`s back to the application. In **JDBC**, the central API for this is `java.sql.CallableStatement`.

This topic belongs to the **Integrated Practice** chapter of the **JDBC** module: using drivers and `DataSource` to acquire a `Connection`; binding SQL parameters safely; reading results via `ResultSet`; managing CRUD, transactions, and multiple results; handling errors/timeouts; and releasing resources using standard APIs. The hardest part is usually not writing `{call ...}`, but **draining the result sequence properly**: the first result may be a result set, an update count, or nothing at all; subsequent results must be retrieved with `getMoreResults()`; and `OUT` parameters may become available only after all results have been consumed.

This lesson uses an end-to-end lab on **Microsoft SQL Server** (T-SQL and the Microsoft JDBC Driver). Java APIs such as `CallableStatement`, `Types`, `Statement`, and `ResultSet` are standard JDBC, yet **procedure creation syntax, `OUT` parameter syntax, result ordering and counts, and multi-result-set support depend on the specific DB, driver, and version**. Do not copy SQL Server DDL verbatim onto PostgreSQL, Oracle, or MySQL without adapting it.

## 1. Expected outcomes after this lab

Once finished, you will be able to:

1. Distinguish `IN`, `OUT`, and `INOUT` parameters from result sets, update counts, and procedure return statuses.
2. Write a `CallableStatement` using JDBC escape syntax `{call ...}`, bind inputs with `setXxx()`, and declare `OUT`s with `registerOutParameter()`.
3. Use `execute()` to fetch the first result, then loop with `getResultSet()`, `getUpdateCount()`, and `getMoreResults()` until exhausted.
4. Read one or more `ResultSet`s with dedicated mappers, validate column counts/shapes, handle `NULL`, and close each result immediately.
5. Read `OUT` parameters **after all results have been consumed**, check `wasNull()`, and keep the statement open until then.
6. Wrap the call in clear transaction boundaries with proper `commit()/rollback()` and `try-with-resources` for `Connection`, `CallableStatement`, and `ResultSet`.
7. Classify common failure modes: unsupported stored procedures, wrong parameter position/order, mismatched OUT type, unexpected extra result sets, fetch errors, timeouts, or ambiguous commit outcomes.

**Lab deliverable:** a Java method returning a pure Java `CustomerReport` record containing the list of orders, status summaries, matched order count from an `OUT` parameter, and driver-reported update counts. Once the method returns, zero `ResultSet`s or `Connection`s from the call remain open.

## 2. Five concepts that are easily confused

| Concept | Purpose | Corresponding JDBC API |
| --- | --- | --- |
| `IN` | Pass a Java value into the procedure | `setLong(index, value)`, `setBigDecimal(...)`, `setString(...)` |
| `OUT` | Receive a scalar/SQL-typed value written by the procedure | `registerOutParameter(index, Types.X)` then `getXxx(index)` |
| `INOUT` | Single position both supplies initial input and returns new output | **Same index**: `setXxx()` and `registerOutParameter()` |
| `ResultSet` | Tabular set of rows/columns returned by the procedure | `execute()`, `getResultSet()`, `ResultSet.next()/getXxx()` |
| **Update count** | Affected row count reported by the driver after a DML statement | `getUpdateCount()` or `getLargeUpdateCount()` |

Additionally, a **function return value** or a **procedure return status code** (in some DBs) is not a named procedure `OUT` parameter. Escape syntax for a function typically looks like:

```java
// Function returning one value; the first ? is the return position.
String functionCall = "{? = call calculate_tax(?)}";

// Procedure with 3 parameter positions; no leading ? return.
String procedureCall = "{call dbo.usp_customer_report(?, ?, ?)}";
```

In SQL Server, receiving a stored procedure's **return status** can also use `? = call ...`, yet that is a **separate return-status contract**, not the `OUT` parameter example in this lesson. Never conflate these three mechanisms and misnumber parameter indexes.

## 3. Lab scenario: customer order report

The application needs a report of orders for a given customer meeting a minimum total:

- **IN #1 — `customer_id`:** customer ID, `BIGINT`.
- **IN #2 — `min_total`:** minimum total threshold, `DECIMAL(18,2)`.
- **OUT #3 — `matched_count`:** total matching orders, `BIGINT`.
- **First result set:** details of matching orders.
- **Update count:** the procedure inserts a row into `report_requests` to demonstrate DML inside a procedure.
- **Second result set:** order count and total amount grouped by `status`.

Data and flow diagram:

```mermaid
flowchart LR
    APP[Java app] -->|IN customerId, minTotal| CS[CallableStatement]
    CS --> SP[SQL Server stored procedure]
    SP --> R1[ResultSet 1: orders]
    SP --> UC[Update count: report_requests]
    SP --> R2[ResultSet 2: status totals]
    SP --> OUT[OUT matched_count]
    R1 --> CS
    UC --> CS
    R2 --> CS
    OUT --> CS
    CS --> DTO[CustomerReport record]
```

**Practical note:** inserting into `report_requests` here illustrates update counts. A read-only reporting system might skip this write step, returning only result sets and `OUT`s. In production, any DB-logged audit/report request must be designed with appropriate access control, retention, and idempotency.

## 4. Preparing schema and data on SQL Server

The statements below are **T-SQL for SQL Server**, not portable SQL. Run them on a **test** database under a role authorized to create tables and procedures.

```sql
CREATE TABLE dbo.customers (
    customer_id BIGINT NOT NULL PRIMARY KEY,
    full_name NVARCHAR(120) NOT NULL
);

CREATE TABLE dbo.orders (
    order_id BIGINT NOT NULL PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT fk_orders_customers
        FOREIGN KEY (customer_id)
        REFERENCES dbo.customers(customer_id),
    CONSTRAINT chk_orders_total
        CHECK (total_amount >= 0)
);

CREATE INDEX ix_orders_customer_id
    ON dbo.orders(customer_id, order_id);

CREATE TABLE dbo.report_requests (
    report_request_id BIGINT IDENTITY(1, 1) PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES dbo.customers(customer_id),
    requested_at DATETIME2 NOT NULL
        DEFAULT SYSUTCDATETIME()
);

INSERT INTO dbo.customers (customer_id, full_name)
VALUES (101, N'Test customer'), (102, N'Other customer');

INSERT INTO dbo.orders
        (order_id, customer_id, total_amount, status)
VALUES
        (1001, 101, 150.00, 'PAID'),
        (1002, 101, 250.00, 'PENDING'),
        (1003, 101, 25.00, 'PAID'),
        (1004, 102, 500.00, 'PAID');
```

Testing customer `101` with threshold `100.00` should return **two matching orders** (`1001` and `1002`), grouped across two statuses (`PAID` and `PENDING`). Never place real customer data in logs or test fixtures.

Table/column names and constraints are kept minimal to stay focused on JDBC. Real systems may require extra indexes, authorization checks, chosen isolation levels, and handling for data modified between queries.

## 5. Creating the stored procedure with IN, OUT, and multiple results

Illustrative procedure:

```sql
CREATE OR ALTER PROCEDURE dbo.usp_customer_report
    @customer_id BIGINT,
    @min_total DECIMAL(18, 2),
    @matched_count BIGINT OUTPUT
AS
BEGIN
    SET NOCOUNT OFF; -- Demonstrate update count for INSERT.

    IF @min_total < 0
        THROW 50001, 'min_total must be nonnegative', 1;

    IF NOT EXISTS (
        SELECT 1 FROM dbo.customers WHERE customer_id = @customer_id
    )
        THROW 50002, 'customer not found', 1;

    -- ResultSet #1: list of orders.
    SELECT order_id, total_amount, status
    FROM dbo.orders
    WHERE customer_id = @customer_id
      AND total_amount >= @min_total
    ORDER BY order_id;

    -- Write side effect: can produce an update count.
    INSERT INTO dbo.report_requests (customer_id)
    VALUES (@customer_id);

    -- ResultSet #2: totals grouped by status.
    SELECT status,
           COUNT_BIG(*) AS order_count,
           SUM(total_amount) AS total_by_status
    FROM dbo.orders
    WHERE customer_id = @customer_id
      AND total_amount >= @min_total
    GROUP BY status
    ORDER BY status;

    -- OUT parameter (does not produce an extra SELECT result set).
    SELECT @matched_count = COUNT_BIG(*)
    FROM dbo.orders
    WHERE customer_id = @customer_id
      AND total_amount >= @min_total;
END;
```

In SQL Server Management Studio or T-SQL batch tools, you may need `GO` **on its own line before and/or after `CREATE OR ALTER PROCEDURE`**. `GO` is a batch separator for SQL Server client tools, **not a T-SQL command sent directly through `PreparedStatement`**. For migrations, use the batch syntax your migration tool expects.

Key details to note:

- The two `SELECT` statements return **two result sets**; `SELECT @matched_count = ...` assigns a variable and does not return a third result set.
- `INSERT` may generate an **update count** because `SET NOCOUNT OFF` is set. The number and placement of update counts observed by JDBC can vary by **driver and configuration**, so Java **must never assume there is always exactly one update count sitting between the two result sets**.
- `@matched_count BIGINT OUTPUT` is `BIGINT`; JDBC must call `registerOutParameter(3, Types.BIGINT)` before `execute()`.
- `THROW` raises errors for invalid inputs or missing customers; the application must never silently turn those errors into “no orders found.”
- The report runs multiple `SELECT` statements. Under default isolation, those queries can see different data states if another transaction commits concurrently. If a **strict consistent snapshot** is needed, design appropriate SQL Server isolation/snapshot settings and test thoroughly.

## 6. JDBC CALL syntax and parameter binding order

`Connection.prepareCall(...)` creates a `CallableStatement`:

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.Types;
import java.math.BigDecimal;

String callSql = "{call dbo.usp_customer_report(?, ?, ?)}";

try (CallableStatement call = con.prepareCall(callSql)) {
    call.setLong(1, 101L);                    // IN customer_id
    call.setBigDecimal(2, new BigDecimal("100.00")); // IN min_total
    call.registerOutParameter(3, Types.BIGINT);     // OUT matched_count
    call.setQueryTimeout(30);

    boolean firstIsResultSet = call.execute();
    // Must drain all result sets/update counts; do not read OUT prematurely.
}
```

This assumes an enclosing scope with a valid `Connection con` managed by a transaction owner. Do not run just the snippet above and skip draining results when a procedure returns multiple results.

**JDBC parameter indexes start at 1**, not 0. Adding a return status via `{? = call ...}` shifts every subsequent parameter index. Nor can `?` bind the **procedure name**; procedure names must come from a trusted allowlist/configuration, never concatenated from user input.

Type considerations:

- Prefer `setBigDecimal()` over `setDouble()` for money/`DECIMAL` to avoid binary floating-point approximation.
- The registered `OUT` type must match the SQL type—e.g., `Types.BIGINT`, `Types.INTEGER`, `Types.DECIMAL`, `Types.VARCHAR`, `Types.TIMESTAMP`.
- For `OUT DECIMAL` with scale, some drivers require `registerOutParameter(index, sqlType, scale)`; check driver docs.
- `setNull(index, Types.X)` suits SQL `NULL` inputs; passing raw `null` to some overloads or wrong SQL types may be rejected by drivers.
- An `INOUT` parameter requires **both binding input and registering output at the same index**. Never add two separate `?` placeholders just because it is bidirectional.

## 7. Why use `execute()` instead of only `executeQuery()`?

`CallableStatement` extends `PreparedStatement` and `Statement`. When a procedure returns **multiple results**, the right general method is `execute()`:

```java
boolean hasResultSet = call.execute();
```

Return value:

- `true`: **the first result** is a `ResultSet`; retrieve it with `call.getResultSet()`.
- `false`: the first result is **not a `ResultSet`**. It may be an **update count** or **no result at all**; call `call.getUpdateCount()` to distinguish.

Never write:

```java
if (!call.execute()) {
    throw new SQLException("Procedure failed"); // WRONG.
}
```

`execute() == false` is not an error signal. It simply means the first result is not a result set. A valid procedure might begin with `INSERT`/`UPDATE` or only set `OUT` parameters.

Likewise, `executeQuery()` fits queries expected to return **one** result set, and `executeUpdate()` fits DML returning only an update count. For a procedure yielding **multiple result sets, update counts, and OUT parameters**, `execute()` plus a result-draining loop is far cleaner and avoids guessing which result the driver surfaces first.

## 8. Algorithm to drain all results

General JDBC loop:

```text
hasResultSet = callable.execute()

loop:
    if hasResultSet:
        rs = callable.getResultSet()
        consume rs completely (or stop deliberately and close rs)
    else:
        updateCount = callable.getUpdateCount()
        if updateCount == -1:
            break      // No more result sets and no more update counts.
        record(updateCount)

    hasResultSet = callable.getMoreResults(CLOSE_CURRENT_RESULT)

// After draining all results while CallableStatement stays open:
outValue = callable.getLong(outIndex)
if callable.wasNull(): handle SQL NULL
```

Decision flowchart:

```mermaid
flowchart TD
    A[CallableStatement.execute] --> B{Returns ResultSet?}
    B -->|Yes| C[getResultSet, read and close]
    B -->|No| D[getUpdateCount]
    D --> E{count == -1?}
    E -->|Yes| OUT[Read OUT once drained]
    E -->|No| F[Record update count]
    C --> G[getMoreResults CLOSE_CURRENT_RESULT]
    F --> G
    G --> B
    OUT --> H[Close CallableStatement]
```

**Crucial point:** `getMoreResults()` returning `false` **does not prove all results are finished**. After `false`, always check `getUpdateCount()`; if non-negative, it is an update count, and further result sets may follow. Stop only when **there is no current result set AND `getUpdateCount() == -1`**.

`Statement.CLOSE_CURRENT_RESULT` asks the driver to close the current result set before advancing (where supported). Zero-argument `getMoreResults()` also closes the current result per the JDBC spec. `KEEP_CURRENT_RESULT` exists when multiple result sets must stay open simultaneously, though not all drivers support it and it holds extra DB resources; most apps should **read and close each result set immediately**.

## 9. Complete Java pattern: calling the procedure and returning pure DTOs

This Java 17+ class wraps the call using `DataSource`, `CallableStatement`, mappers, and a transaction. It:

- Validates inputs **before** borrowing a connection.
- Binds both `IN` parameters and registers `OUT`.
- Drains both result sets and any update counts **without assuming update counts appear at a fixed position**.
- Closes each `ResultSet` with `try-with-resources` before advancing.
- Reads `OUT` **after draining all results**, yet **before closing the callable**.
- Commits when everything succeeds; rolls back on failure; preserves cleanup errors.
- Returns pure Java records/lists detached from the connection.

```java
import java.math.BigDecimal;
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Types;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class CustomerReportDao {
    private static final String CALL =
            "{call dbo.usp_customer_report(?, ?, ?)}";

    public record OrderLine(
            long orderId, BigDecimal totalAmount, String status) {}

    public record StatusTotal(
            String status, long orderCount, BigDecimal totalAmount) {}

    public record CustomerReport(
            List<OrderLine> orders,
            List<StatusTotal> byStatus,
            long matchedCount,
            List<Integer> updateCounts) {}

    public static final class CommitOutcomeUnknown
            extends RuntimeException {
        public CommitOutcomeUnknown(SQLException cause) {
            super("Procedure commit outcome is unknown", cause);
        }
    }

    private final DataSource source;

    public CustomerReportDao(DataSource source) {
        this.source = Objects.requireNonNull(source);
    }

    public CustomerReport run(long customerId, BigDecimal minTotal)
            throws SQLException {

        Objects.requireNonNull(minTotal, "minTotal");
        if (customerId <= 0 || minTotal.signum() < 0) {
            throw new IllegalArgumentException(
                    "customerId must be positive and minTotal non-negative");
        }

        try (Connection con = source.getConnection()) {
            boolean oldAutoCommit = con.getAutoCommit();
            boolean txStarted = false;
            boolean txEnded = false;
            Throwable primaryFailure = null;

            try {
                con.setAutoCommit(false);
                txStarted = true;

                CustomerReport report;
                try (CallableStatement call = con.prepareCall(CALL)) {
                    call.setLong(1, customerId);
                    call.setBigDecimal(2, minTotal);
                    call.registerOutParameter(3, Types.BIGINT);
                    call.setQueryTimeout(30);

                    report = readAllResults(call);
                }

                try {
                    con.commit();
                    txEnded = true;
                } catch (SQLException commitFailure) {
                    // Commit may already have completed on the server.
                    throw new CommitOutcomeUnknown(commitFailure);
                }
                return report;

            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;
                if (txStarted && !txEnded) {
                    try {
                        con.rollback();
                        txEnded = true;
                    } catch (SQLException | RuntimeException | Error rollbackFailure) {
                        if (rollbackFailure != failure) {
                            failure.addSuppressed(rollbackFailure);
                        }
                    }
                }
                throw failure;
            } finally {
                // Never force autoCommit=true if rollback failed.
                if (txStarted && txEnded) {
                    try {
                        con.setAutoCommit(oldAutoCommit);
                    } catch (SQLException | RuntimeException | Error resetFailure) {
                        if (primaryFailure != null) {
                            if (resetFailure != primaryFailure) {
                                primaryFailure.addSuppressed(resetFailure);
                            }
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }
    }

    private static CustomerReport readAllResults(CallableStatement call)
            throws SQLException {

        List<OrderLine> orders = new ArrayList<>();
        List<StatusTotal> totals = new ArrayList<>();
        List<Integer> counts = new ArrayList<>();

        int resultSetIndex = 0;
        boolean hasResultSet = call.execute();

        while (true) {
            if (hasResultSet) {
                ResultSet current = call.getResultSet();
                if (current == null) {
                    throw new SQLException(
                            "Driver signaled ResultSet but returned null");
                }

                try (ResultSet rs = current) {
                    switch (resultSetIndex) {
                        case 0 -> readOrderLines(rs, orders);
                        case 1 -> readStatusTotals(rs, totals);
                        default -> throw new SQLException(
                                "Procedure returned extra ResultSet beyond contract");
                    }
                }
                resultSetIndex++;
            } else {
                int count = call.getUpdateCount();
                if (count == -1) {
                    break;
                }
                counts.add(count);
            }

            hasResultSet =
                    call.getMoreResults(Statement.CLOSE_CURRENT_RESULT);
        }

        if (resultSetIndex != 2) {
            throw new SQLException(
                    "Expected exactly two ResultSets; got " + resultSetIndex);
        }

        // SQL Server: read OUT after draining all results.
        long matchedCount = call.getLong(3);
        if (call.wasNull()) {
            throw new SQLException("matched_count OUT was unexpectedly NULL");
        }
        if (matchedCount < 0) {
            throw new SQLException("Invalid matched_count OUT");
        }
        return new CustomerReport(
                List.copyOf(orders),
                List.copyOf(totals),
                matchedCount,
                List.copyOf(counts));
    }

    private static void readOrderLines(
            ResultSet rs, List<OrderLine> target) throws SQLException {
        while (rs.next()) {
            long id = rs.getLong("order_id");
            if (rs.wasNull()) {
                throw new SQLException("order_id unexpectedly NULL");
            }
            BigDecimal amount = rs.getBigDecimal("total_amount");
            String status = rs.getString("status");
            if (amount == null || status == null) {
                throw new SQLException("Order row missing NOT NULL column");
            }
            target.add(new OrderLine(id, amount, status));
        }
    }

    private static void readStatusTotals(
            ResultSet rs, List<StatusTotal> target) throws SQLException {
        while (rs.next()) {
            String status = rs.getString("status");
            long count = rs.getLong("order_count");
            if (rs.wasNull()) {
                throw new SQLException("order_count unexpectedly NULL");
            }
            BigDecimal amount = rs.getBigDecimal("total_by_status");
            if (status == null || amount == null) {
                throw new SQLException("Status summary missing data");
            }
            target.add(new StatusTotal(status, count, amount));
        }
    }
}
```

### Calling from the service layer

```java
import java.math.BigDecimal;

CustomerReportDao dao = new CustomerReportDao(dataSource);
CustomerReportDao.CustomerReport report =
        dao.run(101L, new BigDecimal("100.00"));

System.out.println("OUT matchedCount = " + report.matchedCount());
System.out.println("Order count = " + report.orders().size());
System.out.println("Status group count = " + report.byStatus().size());
System.out.println("Reported update counts = "
        + report.updateCounts().size());
```

`dataSource` is a configured `javax.sql.DataSource` passed from application bootstrap/DI, not a pool instantiated per call. With the stable sample data from Section 4, `matchedCount = 2`, `orders.size() = 2`, and `byStatus.size() = 2`; never hardcode the number of `updateCounts`, as drivers and settings affect it.

This teaching pattern collects rows into `List`s. For huge reports with millions of orders, loading all rows into memory still risks high heap usage; consider pagination, synchronous streaming callbacks inside JDBC scope, or server-side aggregation while keeping the same per-result-set closing rules.

## 10. Walking through the loop in `readAllResults`

The most error-prone lines are these:

```java
boolean hasResultSet = call.execute();
while (true) {
    if (hasResultSet) {
        try (ResultSet rs = call.getResultSet()) {
            // Consume ResultSet per schema.
        }
    } else {
        int count = call.getUpdateCount();
        if (count == -1) {
            break;
        }
        // count is driver-reported affected rows; may be 0.
    }
    hasResultSet = call.getMoreResults(Statement.CLOSE_CURRENT_RESULT);
}
```

**Three invariants to keep:**

1. **An update count of `0` is still a valid result.** Never write `if (count <= 0) break;`. Only `-1` (when no current result set exists) marks the end of the result stream.
2. `getMoreResults() == false` **is not enough to stop**; the next result might be an update count. Loop back to inspect `getUpdateCount()`.
3. `call.getResultSet()` returns a JDBC resource that must be closed. Close a result set only **after finishing reading it** (or intentionally aborting and discarding remaining rows). Never call `getMoreResults()` and then try calling `next()` on the now-closed previous result set.

Example result sequence a caller might observe:

```text
execute()                      -> true   -> ResultSet #1
getMoreResults()               -> false  -> getUpdateCount() = 1
getMoreResults()               -> true   -> ResultSet #2
getMoreResults()               -> false  -> getUpdateCount() = -1
getLong(OUT index 3)           -> matched_count = 2
```

**This is one illustrative sequence**, not a guaranteed order across all drivers. SQL Server can emit extra update counts or suppress them depending on configuration; never index into result sets by counting total results (since update counts appear in between).

## 11. OUT parameters, SQL NULL, and when to read values

In JDBC, registering `OUT` parameters is required for positional output values:

```java
call.registerOutParameter(3, Types.BIGINT);
call.execute();
// ... consume all result sets and update counts ...
long matchedCount = call.getLong(3);
boolean outWasNull = call.wasNull();
```

`getLong()` returns primitive `long`; when SQL produces `NULL` it can return 0, so **call `wasNull()` immediately after the getter** whenever you need to distinguish `NULL` from a valid 0. For `OUT VARCHAR`, `getString()` returns `null` directly; for `DECIMAL`, `getBigDecimal()` returns `BigDecimal` or `null`.

Some drivers and procedures require callers to **consume every result set and update count before fetching OUT parameters**. This example follows that rule to avoid truncating results or hitting driver errors rather than relying on a specific driver allowing early OUT reads. **Keep `CallableStatement` open** until `getLong(3)` runs, then close it via `try-with-resources`.

If a procedure might leave `@matched_count` unassigned, specify explicitly whether `NULL` is valid. Here, the matched count must always be non-negative, so the mapper throws when `OUT IS NULL`. Never silently coerce `NULL` to 0 without verifying the business semantics.

## 12. INOUT: one parameter going in and coming back at the same index

Besides `IN` and `OUT`, many DBMSs support **INOUT** parameters. Separate SQL Server example: pass an amount and receive back the amount after a 10% discount.

```sql
CREATE OR ALTER PROCEDURE dbo.usp_apply_discount
    @amount DECIMAL(18, 2) OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET @amount = CAST(
        ROUND(@amount * CAST(0.90 AS DECIMAL(3, 2)), 2)
        AS DECIMAL(18, 2));
END;
```

In SQL Server syntax, a parameter declared `OUTPUT` can act as **both initial input and output** when the caller passes a variable using `OUTPUT`. JDBC:

```java
import java.math.BigDecimal;
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.Types;

try (Connection con = dataSource.getConnection();
     CallableStatement call =
             con.prepareCall("{call dbo.usp_apply_discount(?)}")) {

    call.setBigDecimal(1, new BigDecimal("150.00"));  // IN
    call.registerOutParameter(1, Types.DECIMAL, 2);  // OUT same index
    call.execute();

    BigDecimal discounted = call.getBigDecimal(1);
    if (discounted == null) {
        throw new SQLException("amount INOUT unexpectedly NULL");
    }
    System.out.println(discounted); // 135.00 for sample input.
}
```

Add `import java.sql.SQLException;` as needed. This procedure **does not intentionally return multiple result sets**; for procedures emitting additional results, keep looping with `getMoreResults()/getUpdateCount()` before reading OUT as in the main lab.

**Distinction:** both directions of `INOUT` share the **same parameter index**, never “IN #1 and OUT #2.” Some DBs declare `IN OUT` in SQL while others use `OUTPUT`; adjust SQL per vendor while keeping the JDBC rule `setXxx + registerOutParameter`.

## 13. Transactions: a multi-result read may still write data

Because `usp_customer_report` runs `INSERT report_requests`, the call is **not read-only**, even though its two main outputs are `SELECT`s.

If run under driver/DB default `autoCommit=true`, never assume “if Java fails reading the second result set, earlier statements automatically roll back.” In Section 9, the caller:

1. Borrows a `Connection` from `DataSource`.
2. Sets `autoCommit=false` and holds one transaction across the entire call.
3. Executes the procedure and reads all result sets, update counts, and `OUT` parameters.
4. Closes `CallableStatement`, calling `commit()` only after everything succeeds.
5. On failure before commit completes, attempts `rollback()`, cleans up, and returns the logical connection to the pool.

If `commit()` throws a disconnect error, **the transaction outcome may be unknown**: the database may have committed without the client receiving confirmation. The sample throws `CommitOutcomeUnknown` so callers do not blindly retry and insert duplicate `report_requests` rows. Any safely retryable design needs a **stable request ID / idempotency key**, matching constraints, and a reconciliation path.

### Limitations of the transaction helper in this example

- If `rollback()` fails, never re-enable `autoCommit=true`, as doing so can affect an unfinished transaction. Configure and test pool eviction of suspect physical connections.
- If `setAutoCommit(false)` fails mid-way after the driver altered partial state, `txStarted` might still be false on a tainted connection; rely on pool/driver policies and test under faults.
- If `commit()` succeeded yet `setAutoCommit(oldAutoCommit)` or `Connection.close()` fails, the caller still sees an exception despite committed data. Never equate “exception thrown = DB definitely did not write.”
- `try-with-resources` ensures Java attempts to close initialized resources. It does not guarantee the DB frees every cursor instantaneously or that the session remains healthy after a network drop.
- A framework transaction manager can replace this manual block, **provided all adapters share the transaction-bound connection** rather than borrowing separate connections for one atomic operation.

## 14. When results deviate from the contract

A stored procedure is an **interface** between Java and the DB. Guard against silent drift:

| Symptom | Possible cause | Handling |
| --- | --- | --- |
| Missing ResultSet #1 | Procedure changed, driver unsupported, or SQL branch skipped | Flag contract error; never return a fake empty list |
| Unexpected ResultSet #3 | Someone left a debug `SELECT` inside the procedure | Inspect interface and add regression tests |
| ResultSet #1 lacks `order_id` | Renamed column/alias or altered projection | Add contract check with `ResultSetMetaData` |
| `getUpdateCount() == 0` | Valid DML affecting 0 rows | Never treat 0 as end-of-results |
| `getUpdateCount() == -1` and no ResultSet | End of results reached | Now exit the loop |
| `getMoreResults() == false` | Next item may be an update count | Always inspect `getUpdateCount()` |
| `OUT` returns SQL NULL | Procedure left output unassigned or permits NULL | Call `wasNull()`; handle per contract |
| Incompatible OUT type | Wrong `Types` in `registerOutParameter`, or DDL changed | Sync Java/SQL and test driver |
| `SQLException` mid-fetch | Network/cursor/query/DB failure | Close resources, roll back if needed, propagate error |
| Procedure wrote DML then failed in later result | Transaction holds uncommitted writes | Roll back/reconcile; never swallow error |

**Never leave `SELECT 'debug' AS message` in a production procedure** without updating the contract. Since `CallableStatement` reads result sets positionally, an extra `SELECT` shifts indexes and can cause Java to map details as summaries. When interfaces must evolve, version procedures or preserve backward compatibility with drift-detection tests.

### Using `ResultSetMetaData` to guard the contract

`ResultSetMetaData` exposes column count, labels/types, and other attributes:

```java
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;

public static void requireColumns(
        ResultSet rs, String... requiredLabels) throws SQLException {

    ResultSetMetaData meta = rs.getMetaData();
    java.util.Set<String> available = new java.util.HashSet<>();
    for (int i = 1; i <= meta.getColumnCount(); i++) {
        available.add(meta.getColumnLabel(i)
                .toLowerCase(java.util.Locale.ROOT));
    }
    for (String label : requiredLabels) {
        if (!available.contains(
                label.toLowerCase(java.util.Locale.ROOT))) {
            throw new SQLException(
                    "ResultSet missing required contract column");
        }
    }
}
```

Place this helper as a `static` method in a utility class and call it before `readOrderLines(...)` or `readStatusTotals(...)` to catch projection drift early. This checks **column names**, not SQL types, nullability, or order; for stricter contracts, extend checks using `meta.getColumnType(i)` and sample data.

Avoid logging raw table/column names returned by the DB when schema metadata may be sensitive. Log the query ID and “schema contract failed” for investigation.

## 15. Updating data via procedures: don't equate update counts with commits

Inside the loop, `getUpdateCount()` returns the affected rows reported by the driver for **one DML result**. Possible values:

- `0`: a DML statement ran and modified zero rows.
- Positive integer: affected row count per driver.
- `-1`: no pending update count when the current item is not a result set.
- For very large counts, use `getLargeUpdateCount()` to avoid `int` overflow if supported by your driver/version.

Never sum every update count claiming that is the number of “committed rows.” A procedure can execute multiple `INSERT/UPDATE/DELETE`s across tables, emit trigger counts, hide counts via `NOCOUNT`, or roll back afterward. `updateCounts` in `CustomerReport` is **diagnostic information**, not proof of committed data state.

If business logic needs to know the exact count affected by a specific statement, define a dedicated **`OUT` parameter** for that count or return a fixed-schema result set, and confirm the transaction commits. Never rely on “the second update count,” because drivers may alter which auxiliary counts appear.

## 16. Timeouts, cancellation, and long-lived resources

Stored procedure calls can run slowly or return huge result sets:

- `call.setQueryTimeout(30)` sets execution timeout in **seconds** per driver support. Never assume it caps all `rs.next()` fetches, row callbacks, and response serialization.
- `Statement.cancel()` requests cancellation; it does not guarantee SQL stops instantly or that the transaction auto-rolls back. In designs with a separate cancellation thread, establish clear ownership of `Connection` and `CallableStatement` before permitting `cancel()`.
- `call.setFetchSize(n)` is a driver hint; it does not guarantee only `n` rows are fetched or limit server-side result sets.
- `Connection.setNetworkTimeout(...)` and driver socket timeouts cover different layers than query timeout; configure per driver/pool and restore state cleanly when pooled.
- For large datasets where callers need only a slice, change the **procedure contract**: pass a limit or keyset checkpoint as `IN` and paginate inside the DB. Reading 10 rows and `break`ing in Java can still leave the driver/DB computing or buffering many more rows.

When streaming records to HTTP, never stash a result set inside an object outliving the JDBC scope. If the client disconnects, the worker must stop reading and close `ResultSet`/`CallableStatement`/`Connection` rather than halting network writes while continuing to drain rows endlessly.

In Section 9, results accumulate in `List`s, fitting **this lab and bounded result sizes**. In production with millions of orders, measure memory and connection hold times; consider pagination or a synchronous visitor callback per result set while maintaining transaction boundaries.

## 17. Warnings and errors: capturing diagnostic codes without leaking data

JDBC exposes `SQLWarning`, `SQLException`, `getSQLState()`, `getErrorCode()`, `getNextException()`, and `getSuppressed()`. When a procedure fails, these help distinguish type errors, connection drops, constraint violations, and timeouts.

```java
import java.sql.SQLException;
import java.util.logging.Level;
import java.util.logging.Logger;

public static void recordError(
        Logger log, String queryId, SQLException failure) {
    String state = failure.getSQLState();
    if (state == null || !state.matches("[A-Za-z0-9]{5}")) {
        state = "UNKNOWN";
    }
    log.log(Level.WARNING,
            "event=jdbc.call.failed query_id={0} sql_state={1} "
                    + "vendor_code={2}",
            new Object[] {queryId, state, failure.getErrorCode()});
}
```

Put this in a utility class; `queryId` should be a code constant like `customer-report.v1`, **never raw SQL or free-form user input**. Never automatically write `CallableStatement.toString()`, raw `SQLException.getMessage()`, or full exception chains to public logs: some drivers include bound parameter values and sensitive data in them.

Keep the exception flowing in control flow so the transaction owner rolls back and authorized diagnostics can inspect `getNextException()`, causes, and suppressed errors. **Logging an error never justifies swallowing it and returning an empty report.**

For warnings, read `call.getWarnings()` while the statement is open, iterate with `getNextWarning()`/`getNextException()` with a loop cap. Warnings do not automatically fail procedures, yet can reveal data truncation or downgraded driver features. **Collect them promptly**, as subsequent commands or closing the statement can clear warnings.

## 18. Portability across DBMSs

The `CallableStatement` API is standard, yet stored procedures vary substantially across engines:

| DBMS | Details to verify |
| --- | --- |
| **SQL Server** | T-SQL `OUTPUT`, `SET NOCOUNT`, multiple `SELECT`/DML counts, return statuses, and driver properties affecting update counts |
| **PostgreSQL** | `CALL`, procedures vs. functions and output parameters have distinct semantics; refcursors and result sets depend on PostgreSQL JDBC driver version capabilities |
| **Oracle** | PL/SQL procedures, `OUT` and `REF CURSOR`, implicit results via vendor mechanisms; `Types.REF_CURSOR` when supported by driver |
| **MySQL / MariaDB** | `CALL`, `IN/OUT/INOUT`, multiple result sets, and syntax/results depend on driver/config |
| **H2 or embedded DBs** | Useful for testing parts of the API, but do not prove multi-result and OUT contracts match production DBs |

`DatabaseMetaData` offers capability checks:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;

try (Connection con = dataSource.getConnection()) {
    DatabaseMetaData meta = con.getMetaData();
    boolean supportsProcs = meta.supportsStoredProcedures();
    boolean supportsMultiple = meta.supportsMultipleResultSets();
    boolean supportsKeptOpen = meta.supportsMultipleOpenResults();
    // Record capabilities/config; does not guarantee every procedure works.
}
```

These flags are **hints**, not guarantees that the driver supports every `OUT` type, result set, return status, or `CALL` syntax. Testing a minimal procedure **against the exact target DB and driver** remains essential.

### `REF_CURSOR` differs from two sequential result sets

An `OUT REF_CURSOR` (when supported by DB/driver) is an **output parameter returning a cursor handle/value**. It differs from a procedure emitting two `SELECT`s consumed via `getMoreResults()`. Illustrative pattern:

```java
// Applicable only when DB/driver supports JDBC REF_CURSOR.
call.registerOutParameter(2, Types.REF_CURSOR);
call.execute();
// Consume ordinary results first if the procedure emits any.
Object cursor = call.getObject(2);
if (cursor instanceof ResultSet rs) {
    try (rs) {
        while (rs.next()) {
            // Read cursor per vendor contract.
        }
    }
}
```

Never substitute `Types.REF` for `Types.REF_CURSOR`: SQL `REF` refers to a structured UDT reference, not a cursor. Some drivers/DBs require specific registration/retrieval calls, and the connection must stay open while consuming the cursor. **Do not treat this snippet as runnable on every DB.**

## 19. Integration testing each procedure state

For multi-result procedures, **mocked unit tests cannot** verify result ordering or driver `OUT` behavior. Run integration tests against a test SQL Server instance, Microsoft JDBC Driver, and production-like `DataSource`/pool settings.

| Test case | Expected behavior |
| --- | --- |
| Customer `101`, threshold `100.00` | Two `OrderLine`s, two status groups, `OUT matchedCount=2` |
| Customer `101`, threshold `9999` | Empty ResultSet #1, empty #2, `OUT=0`; **still receives both ResultSets** |
| Missing customer | Procedure throws; Java rolls back and returns no fake report |
| `minTotal < 0` | Java fails fast without borrowing connection; DB also blocks via THROW if called directly |
| `OUT` returns `NULL` or wrong type in test proc | Mapper catches it; never confuses `NULL` with 0 |
| Procedure altered to add a 3rd `SELECT` | Contract test fails instead of mis-mapping |
| `SET NOCOUNT OFF` | Observe actual driver update counts; never hardcode count |
| `SET NOCOUNT ON` test variant | Both result sets and OUT still read properly despite missing DML counts |
| Error reading second ResultSet | ResultSet/statement/connection close; transaction rolls back per policy |
| `CallableStatement.close()` error | Writes are not committed; cleanup failure preserved |
| `commit()` fails after server processed | Reports unknown outcome; never blindly retries `INSERT` |
| Two concurrent calls | Each request has its own `CallableStatement`/connection; isolated properly |
| Pool hits limit under failing calls | Connections returned/evicted cleanly; pool does not exhaust |
| Driver upgrade | `IN/OUT`/multi-resultset contract still passes; benchmarks refreshed |

### Testing sensitivity to `NOCOUNT`

On SQL Server, test setting `SET NOCOUNT ON` in a test procedure variant. Many DML counts disappear. If Java mistakenly stopped looping as soon as `getMoreResults() == false`, it would drop the second result set under `NOCOUNT OFF` or break when settings change. By contrast, the proper loop in Section 9 reads result sets in sequence independently of update count emissions.

**Never test by breaking a production database.** Use an isolated test schema/DB, synthetic fixtures, rolled-back test transactions, or per-case resets. Because the procedure inserts into `report_requests`, isolate or check row increments so prior tests do not pollute later tests.

### Minimum contract test with JUnit 5

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class CustomerReportDaoIT {
    private final CustomerReportDao dao =
            new CustomerReportDao(TestDataSources.sqlServer());

    @Test
    void readsInOutAndTwoResultSets() throws Exception {
        var report = dao.run(101L, new BigDecimal("100.00"));

        assertEquals(2L, report.matchedCount());
        assertEquals(2, report.orders().size());
        assertEquals(2, report.byStatus().size());
        assertEquals(1001L, report.orders().get(0).orderId());
        assertEquals(new BigDecimal("150.00"),
                report.orders().get(0).totalAmount());
        // Do not assert exact update count size: driver-dependent.
    }
}
```

`TestDataSources.sqlServer()` is a **fixture placeholder your test project must implement**, not a JDK class. The test requires a SQL Server test DB seeded with Section 4's schema/data and Section 5's procedure, with proper test isolation. This illustrates required assertions—not standalone runnable code before configuring test infrastructure.

To verify resource cleanup, add tests with a real pooled datasource: after DAO calls or intentional SQL faults, observe borrowed connection counts dropping and verify new connections can still be borrowed. For hard-to-reproduce `ResultSet.next()`/`close()` failures, complement with mock/proxy unit tests confirming `try-with-resources` closes all resources and preserves primary/suppressed exceptions.

## 20. Common anti-patterns when calling procedures

| Anti-pattern | Why wrong or risky | Fix |
| --- | --- | --- |
| Calling `executeQuery()` on multi-result + DML proc | May see only one result or error depending on driver | Use `execute()` and drain all results |
| `if (!call.execute()) throw ...` | `false` can mean an update count, not failure | Inspect `getUpdateCount()` |
| Breaking when `getMoreResults() == false` | More update counts or result sets may follow | Stop only when `getUpdateCount() == -1` |
| Ignoring update count `0` | `0` is a valid DML result | Distinguish `0` from `-1` |
| Calling `getLong(OUT)` before draining | Some drivers require draining result streams first | Read OUT after the loop |
| Forgetting `registerOutParameter()` | Driver lacks OUT type/direction metadata | Register before `execute()` |
| Using index 0 or miscounting return status | JDBC indexes are 1-based; return status takes position 1 | Verify call signature |
| Treating `OUT=0` as `NULL` | Primitive getters return 0 on SQL NULL | Call `wasNull()` |
| Returning a `ResultSet` inside a DTO | Cursor outlives scope; leaks connections | Map into pure Java records/lists |
| Not closing each `ResultSet` | Holds server cursors/resources unnecessarily | Wrap every `ResultSet` in `try-with-resources` |
| Assuming fixed update counts regardless of NOCOUNT/driver | Breaks indexing and counts | Treat counts as driver-dependent diagnostics |
| Leaving debug `SELECT`s in procedures | Breaks positional ResultSet contracts | Log safely on server, version interfaces |
| Letting DAO open multiple connections per procedure | Loses atomicity | Single connection/transaction owner |
| Retrying after `commit()` timeout | Can duplicate audit rows/side effects | Idempotency key and reconciliation |
| Treating SQL Server syntax as portable SQL | Other DBs differ on CALL/OUT/REF_CURSOR | Write DB-specific adapters and tests |
| Logging full SQL, `call.toString()`, or inputs | Can leak PII/secrets | Log query ID, SQLState, duration |
| Using `KEEP_CURRENT_RESULT` needlessly | Holds multiple open cursors, straining pool/memory | Read and close each result set sequentially |

## 21. Extended practice exercises

**Exercise 1 — Complete the missing loop.** A procedure returns: update count 0 → ResultSet A → update count 2 → ResultSet B → OUT. Write the full `execute/getUpdateCount/getMoreResults` loop; explain why neither the initial `false` nor update count `0` may stop the loop.

**Exercise 2 — IN, OUT, INOUT.** Write a stored procedure accepting `@product_id` (IN), `@discount_percent` (INOUT), and `@final_price` (OUT). In JDBC, register/bind parameters at the right indexes and handle `NULL` with the appropriate getters.

**Exercise 3 — Changing ResultSet schema.** Modify the report procedure to add `currency` or rename `total_by_status`. Write a contract test with `ResultSetMetaData` that catches the change. Discuss procedure versioning to avoid breaking old callers.

**Exercise 4 — Failure in the second ResultSet.** Simulate `rs.next()` throwing `SQLException` after reading the first result set and executing `INSERT`. Prove the transaction rolls back and all resources close; if `close()` also throws, which exception is primary and which is suppressed?

**Exercise 5 — NOCOUNT and update counts.** On test SQL Server, toggle `SET NOCOUNT ON`/`OFF` in the procedure and observe `updateCounts`. Explain why `updateCounts.get(0)` must never be used as an authoritative business row count across drivers.

**Exercise 6 — Ref cursor.** On a DB/driver supporting `Types.REF_CURSOR`, build a procedure with an OUT cursor and read its `ResultSet`. Compare opening/closing an OUT cursor against consuming two sequential result sets via `getMoreResults()`.

**Exercise 7 — Timeout and idempotency.** A client invokes an audit-writing procedure and `commit()` throws a connection error. Design a unique DB request ID and result lookup API; never retry with a new request ID. Ensure logs/metrics omit bind parameters.

**Exercise 8 — Performance.** Seed many orders on a test DB and measure procedure execution time, per-result-set consumption time, connection hold duration, memory, and result set counts. Propose pagination/server aggregation for customers with millions of orders.

## 22. Pre-production checklist for `CallableStatement`

- [ ] Confirmed exact DB, driver/version, procedure syntax, and `IN/OUT/INOUT` parameter order?
- [ ] Using `{call ...}` or driver-supported syntax without confusing return status with OUT parameters?
- [ ] Binding `IN` with `setXxx()` and registering `OUT` with `registerOutParameter()` **before `execute()`**?
- [ ] For `INOUT`, using the same index for both set and register?
- [ ] Using `execute()` for multi-result procedures, never treating `false` as failure?
- [ ] Looping over `getResultSet()/getUpdateCount()/getMoreResults()` until **neither ResultSets nor update counts remain**?
- [ ] Distinguishing `getUpdateCount() == 0` from `-1` without relying on a fixed update-count count?
- [ ] Closing each `ResultSet` before advancing while keeping `CallableStatement` open until `OUT` is read?
- [ ] Calling typed `getXxx(OUT)` and `wasNull()` whenever primitive getters could hide SQL NULL?
- [ ] Enforcing mapper/schema contract tests for **each** `ResultSet`, especially against projection changes?
- [ ] Managing every statement, result set, and connection with `try-with-resources` under clear ownership?
- [ ] Wrapping DML-emitting procedures in transaction boundaries with commit/rollback and ambiguous-commit handling?
- [ ] Never automatically retrying write procedures without idempotency keys and reconciliation?
- [ ] Applying query timeouts, safe cancellation, and pagination/streaming strategies for large results?
- [ ] Keeping bind values/PII, `CallableStatement.toString()`, and raw exception messages out of logs?
- [ ] Tested against real DB/driver including empty results, multiple result sets, NOCOUNT, NULL OUTs, errors, and timeouts?
- [ ] Pool owned by the application/container rather than shut down inside individual DAOs?

**Conclusion:** `CallableStatement` lets Java interact with stored procedures via `IN`, `OUT`, and `INOUT` parameters while consuming **multiple result sets and update counts**. The decisive lesson of this lab is **never to stop when `execute()` or `getMoreResults()` returns `false`**, but instead inspect `getUpdateCount()` and terminate only once the result stream is truly exhausted. Only then read `OUT` parameters, check `NULL`, commit or roll back, and close all JDBC resources. Paired with contract tests against the real DB and driver, stored procedure integrations stay reliable even as procedures grow complex.
