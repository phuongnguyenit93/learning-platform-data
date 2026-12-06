# Working with Returned Cursors When Supported by the Driver in JDBC

When calling a **stored procedure** or function in a database, a Java application may need to receive **multiple rows of data** rather than just a single `OUT` value such as an integer or string. Some DBMSs allow a routine to open a **cursor** and pass a cursor reference back to the caller. In JDBC, the application typically receives that cursor as a `ResultSet` via `CallableStatement`.

For example, the routine `find_customer_orders` takes a customer ID, runs a query to find orders, and returns a cursor so Java can read each row. Exact usage depends on the **DBMS, routine type, JDBC driver version**, and cursor mechanism supported by the driver. This differs significantly from a regular `SELECT` statement, where `PreparedStatement.executeQuery()` returns a `ResultSet` directly.

This lesson belongs to the **Stored Procedures** chapter in the JDBC module. You will learn how to register an output cursor parameter, invoke the routine, read and close the `ResultSet` safely; distinguish Oracle `SYS_REFCURSOR` from PostgreSQL `refcursor`; and manage transactions, connections, and driver-related errors.

## 1. What Is a Returned Cursor?

A **cursor** is a database-side mechanism representing a query's result or a traversal position over results. When a routine returns a cursor reference, the caller can use that reference to fetch rows. In Java, a compatible driver typically maps this result to `java.sql.ResultSet`, providing the familiar `next()` and `getXxx(...)` methods.

Three concepts must be distinguished:

| Concept | Where It Lives | Role |
|---|---|---|
| Database-side cursor | Database session/connection, depending on DBMS | Reference or traversal state of a query opened by the routine |
| `REF_CURSOR` / `SYS_REFCURSOR` / `refcursor` | DBMS data type and declaration style | Allows a routine to return a cursor via a supported mechanism |
| `ResultSet` | Java-side JDBC API object | Interface for the application to read columns and iterate rows from the driver |

`ResultSet` is a **JDBC interface**, not synonymous in every case with an open server-side cursor. A driver may fetch rows in batches or prefetch many rows into memory. Do not assume that because SQL returns a `refcursor`, every `ResultSet.next()` triggers a network fetch to the database.

Typical flow:

```text
Java application
     |
     |  CallableStatement.prepareCall("{call ...}")
     |  setXxx(IN), registerOutParameter(OUT, ...)
     v
Routine in DBMS
     |
     |  OPEN cursor FOR SELECT ...
     v
Cursor / results managed by DB
     |
     |  CallableStatement.execute()
     |  CallableStatement.getObject(OUT)
     v
ResultSet in JDBC
     |
     |  rs.next(), rs.getLong(), rs.getString()...
     v
Data mapped into application objects
```

Note that **Java code usually must read all needed data while the statement and connection remain valid**. Returning a `ResultSet` directly from a DAO after closing the connection can cause the caller's reads to fail.

## 2. When Should You Use an Output Cursor?

A routine might use a returned cursor when:

- Complex query logic is encapsulated in the database, yet the result contains **multiple rows** and multiple columns.
- **Two or more row sets** need to be returned via multiple output cursor parameters, if supported by the DBMS/driver.
- The system already uses PL/SQL procedures or packages with `SYS_REFCURSOR` parameters.
- The application must integrate with an existing database API rather than modifying the schema or replacing routines with direct SQL.

Conventional example:

```text
find_customer_orders(
    p_customer_id  IN  NUMBER,
    p_orders       OUT SYS_REFCURSOR
)
```

Java passes `p_customer_id`, registers `p_orders` as an `OUT` parameter, and then reads the rows from the `ResultSet`.

However, **not every multi-row query needs a stored procedure/cursor**. If the goal is simply fetching data from tables, `PreparedStatement.executeQuery()` is usually simpler and clearer. Pushing logic into routines may fit security policies, data governance, or integration requirements, yet it also couples code to DBMS-specific features.

## 3. Relevant JDBC APIs

| API | Effect |
|---|---|
| `Connection.prepareCall(sql)` | Creates a `CallableStatement` to invoke a procedure/function |
| `CallableStatement.setLong(...)`, `setString(...)` | Passes `IN` or `INOUT` parameters |
| `CallableStatement.registerOutParameter(index, sqlType)` | Declares the SQL type of an `OUT` parameter or return value |
| `CallableStatement.execute()` | Executes the routine; returns a boolean indicating whether the **first direct result** is a `ResultSet` |
| `CallableStatement.getObject(index)` | Retrieves the `OUT` value; for supported cursors this may be a `ResultSet` |
| `CallableStatement.getResultSet()` | Retrieves the current direct result if `execute()` or `getMoreResults()` indicates a `ResultSet` |
| `CallableStatement.getMoreResults()` | Advances to the next direct result of the statement |
| `ResultSet.next()` / `getXxx(...)` | Iterates rows and reads column values |
| `ResultSet.close()` | Closes the result object; frees associated resources per driver |

In JDBC 4.2, `java.sql.Types.REF_CURSOR` is the standard SQL type constant for reference cursors. However, **the presence of the constant in the JDK does not guarantee that a driver and DBMS support it**. Depending on the product, `Types.OTHER` or a driver-specific constant may be needed.

```java
import java.sql.Types;

// When the driver supports the standard REF_CURSOR type:
call.registerOutParameter(2, Types.REF_CURSOR);
```

The snippet above is a single statement inside a method that already has `CallableStatement call`. Use it only when the second parameter is actually defined as an `OUT` cursor and the driver supports it.

You can check stored procedure capability via `DatabaseMetaData.supportsStoredProcedures()`, yet **a `true` result does not prove `REF_CURSOR` support**, nor does it indicate what type a specific routine returns. Consult the documentation and test with the exact driver version.

## 4. Standard Workflow with `CallableStatement`

The typical workflow for handling an `OUT` cursor parameter is:

1. Obtain a `Connection` from a `DataSource` configured with the database driver.
2. Create a `CallableStatement` using `prepareCall("{call routine(?, ?)}")` or the appropriate **function** call syntax.
3. Pass all `IN` parameters using `setXxx(...)`.
4. Call `registerOutParameter(...)` for the `OUT` parameter before execution.
5. Call `execute()`; read the cursor via `getObject(index)`.
6. Check the object's type, cast to `ResultSet` if the driver returns a compatible object; iterate and map columns.
7. Close `ResultSet`, then `CallableStatement`, then finish the transaction/close `Connection` in the proper order and policy.
8. If the routine modifies data, manage `commit()` and `rollback()` like normal JDBC transactions, unless the routine/DBMS has special semantics that must be checked.

Two easily confused situations:

- `execute()` returning `false` **does not mean the routine returned no cursor through an `OUT` parameter**. That boolean describes the **first direct result** of the statement, not the presence of `OUT` parameters.
- `getResultSet()` and `getObject(outIndex)` serve **two different result channels**. If the cursor is an `OUT` parameter, read it via `getObject(outIndex)` per driver contract. Do not assume `getResultSet()` automatically accesses that cursor.

## 5. Oracle Example: Procedure with `OUT SYS_REFCURSOR`

Oracle supports `SYS_REFCURSOR` in PL/SQL. The example below uses an orders table and a procedure returning a customer's orders.

### 5.1. Defining the table and procedure

Oracle syntax:

```sql
CREATE TABLE shop_orders (
    order_id      NUMBER(19) PRIMARY KEY,
    customer_id   NUMBER(19) NOT NULL,
    total_amount  NUMBER(18, 2) NOT NULL,
    status        VARCHAR2(20) NOT NULL
);

INSERT INTO shop_orders
    (order_id, customer_id, total_amount, status)
VALUES (1001, 51, 125000, 'PAID');

INSERT INTO shop_orders
    (order_id, customer_id, total_amount, status)
VALUES (1002, 51, 89000, 'NEW');

COMMIT;

CREATE OR REPLACE PROCEDURE find_customer_orders (
    p_customer_id IN NUMBER,
    p_orders      OUT SYS_REFCURSOR
)
AS
BEGIN
    OPEN p_orders FOR
        SELECT order_id, total_amount, status
        FROM shop_orders
        WHERE customer_id = p_customer_id
        ORDER BY order_id;
END;
/
```

The `/` after `END;` is a command used by Oracle script runners such as SQL*Plus/SQLcl; it is not PL/SQL content to pass directly into a `PreparedStatement`. Depending on the tool creating the routine, DDL submission may differ.

In the routine above, `OPEN p_orders FOR SELECT ...` creates a cursor returning rows; **there are no separate OUT parameters for each column**. Java will use `ResultSet.getLong`, `getBigDecimal`, and `getString` to read the columns.

### 5.2. Calling the procedure via JDBC

Example using JDBC 4.2 with an Oracle driver **that supports `Types.REF_CURSOR`**. The application collects a list of IDs, reads, and closes the cursor before exiting the method.

```java
import javax.sql.DataSource;
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.util.ArrayList;
import java.util.List;

public final class OracleOrderCursorDao {
    private OracleOrderCursorDao() {
    }

    public static List<Long> findOrderIds(
            DataSource dataSource, long customerId) throws SQLException {

        String callSql = "{call find_customer_orders(?, ?)}";
        List<Long> orderIds = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             CallableStatement call = connection.prepareCall(callSql)) {

            call.setLong(1, customerId);                   // IN
            call.registerOutParameter(2, Types.REF_CURSOR); // OUT
            call.execute();

            Object cursor = call.getObject(2);
            if (!(cursor instanceof ResultSet)) {
                throw new SQLException(
                        "Driver did not return OUT cursor as ResultSet");
            }

            try (ResultSet rs = (ResultSet) cursor) {
                while (rs.next()) {
                    long orderId = rs.getLong("order_id");
                    // Additional columns can be read:
                    // BigDecimal total = rs.getBigDecimal("total_amount");
                    // String status = rs.getString("status");
                    orderIds.add(orderId);
                }
            }
        }

        return orderIds;
    }
}
```

Expected result for customer `51` is the list `[1001, 1002]`. If there are no orders, a valid cursor may still be returned, `rs.next()` returns `false` on the first call, and an empty list is a normal business result.

Because the example only **reads data**, it does not explicitly open a transaction with `setAutoCommit(false)`. If the procedure actually writes data or the driver requires keeping a transaction open for the cursor, design explicit transaction boundaries and test. Oracle also has vendor-specific driver APIs for registering cursors in certain versions, yet you should not use vendor constants unnecessarily when your current driver supports `Types.REF_CURSOR`.

### 5.3. Limits to verify on Oracle

- Use the exact schema/package name, `EXECUTE` privileges, and procedure parameters; `find_customer_orders` here is only an example.
- When using a package, the call string may include a qualified name such as `{call shop_pkg.find_customer_orders(?, ?)}`.
- Parameter order in `CallableStatement` starts at **1**. Input is at position 1 and cursor is at position 2.
- `ResultSet` still depends on the state of the connection/statement. Process it within the scope where those resources remain open.
- Some drivers provide cursors via vendor-specific types; consult the documentation for the version in use rather than assuming a single universal mapping.

## 6. PostgreSQL Example: Function Returning `refcursor`

PostgreSQL has the `refcursor` type. Calling it from JDBC differs from the Oracle example in two critical ways:

1. PostgreSQL commonly declares a **function `RETURNS refcursor`**, rather than a procedure with an `OUT SYS_REFCURSOR` parameter like Oracle.
2. With pgJDBC using the widely supported `refcursor` path, the return parameter is typically registered with **`Types.OTHER`**, and `getObject(...)` then returns a `ResultSet`. This is a **PostgreSQL driver convention**, not a reason to change all JDBC cursors to `Types.OTHER`.

### 6.1. Creating the table and cursor-returning function

PostgreSQL SQL:

```sql
CREATE TABLE shop_orders (
    order_id      BIGINT PRIMARY KEY,
    customer_id   BIGINT NOT NULL,
    total_amount  NUMERIC(18, 2) NOT NULL,
    status        VARCHAR(20) NOT NULL
);

INSERT INTO shop_orders
    (order_id, customer_id, total_amount, status)
VALUES
    (1001, 51, 125000.00, 'PAID'),
    (1002, 51, 89000.00, 'NEW');

CREATE OR REPLACE FUNCTION find_customer_orders(
    p_customer_id BIGINT
) RETURNS refcursor
LANGUAGE plpgsql
AS $$
DECLARE
    result_cursor refcursor;
BEGIN
    OPEN result_cursor FOR
        SELECT order_id, total_amount, status
        FROM shop_orders
        WHERE customer_id = p_customer_id
        ORDER BY order_id;

    RETURN result_cursor;
END;
$$;
```

An easily missed detail: standard PostgreSQL cursors are bound to a **transaction**. Once the transaction ends, the cursor may no longer be valid for fetching rows. Therefore, when using `refcursor` from JDBC, disable auto-commit and read the cursor **before committing or rolling back**.

### 6.2. Calling the function from `CallableStatement`

```java
import javax.sql.DataSource;
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.util.ArrayList;
import java.util.List;

public final class PostgresOrderCursorDao {
    private PostgresOrderCursorDao() {
    }

    public static List<Long> findOrderIds(
            DataSource dataSource, long customerId) throws SQLException {

        String callSql = "{? = call find_customer_orders(?)}";
        List<Long> orderIds = new ArrayList<>();

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (CallableStatement call =
                             connection.prepareCall(callSql)) {

                    // Parameter 1 is the function's return value.
                    call.registerOutParameter(1, Types.OTHER);
                    call.setLong(2, customerId);
                    call.execute();

                    Object cursor = call.getObject(1);
                    if (!(cursor instanceof ResultSet)) {
                        throw new SQLException(
                                "pgJDBC did not return refcursor as ResultSet");
                    }

                    try (ResultSet rs = (ResultSet) cursor) {
                        while (rs.next()) {
                            orderIds.add(rs.getLong("order_id"));
                        }
                    }
                }

                // Cursor has been read/closed before the transaction ends.
                connection.commit();

            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }

        return orderIds;
    }
}
```

With pgJDBC, the escape syntax for a **function** is typically `{? = call ...}`. The driver has options governing how routine call syntax is interpreted, such as `escapeSyntaxCallMode`; actual behavior should be verified when switching between functions and procedures, especially on PostgreSQL versions supporting `CALL`. This example intentionally uses a **function returning a `refcursor`**.

`Types.OTHER` here only reflects how pgJDBC maps the `refcursor` type on supported versions; if your project's driver maps it differently or does not return a `ResultSet`, follow that driver's contract. Never write code that automatically tries a series of OUT types assuming they are equivalent.

### 6.3. A performance note on pgJDBC

In some pgJDBC versions, when reading a `refcursor` via `CallableStatement.getObject(...)`, the driver may **fetch the entire cursor's data into the client**, meaning `setFetchSize(...)` does not necessarily stream rows in batches as in a regular `PreparedStatement.executeQuery()`. This behavior should be verified against your driver version and project benchmarks.

If a routine returns millions of rows, do not assume a returned cursor always saves RAM. Consider:

- Parameterized direct queries via `PreparedStatement` with appropriate fetching.
- Keyset pagination or business-filtered queries.
- Limiting returned rows inside the routine itself.
- Measuring JVM memory usage, transaction hold time, and fetch round trips.

## 7. Two OUT Cursors and Multiple Result Sets

Some procedures return **multiple OUT cursors**, such as `p_orders` and `p_payments`. Each parameter is registered and retrieved individually:

```java
String callSql = "{call fetch_customer_report(?, ?, ?)}";

try (CallableStatement call = connection.prepareCall(callSql)) {
    call.setLong(1, customerId);
    call.registerOutParameter(2, Types.REF_CURSOR);
    call.registerOutParameter(3, Types.REF_CURSOR);

    call.execute();

    try (ResultSet orders = (ResultSet) call.getObject(2)) {
        while (orders != null && orders.next()) {
            System.out.println("Order: " + orders.getLong("order_id"));
        }
    }

    try (ResultSet payments = (ResultSet) call.getObject(3)) {
        while (payments != null && payments.next()) {
            System.out.println("Payment: " +
                    payments.getLong("payment_id"));
        }
    }
}
```

This example **illustrates the reading pattern**: the `fetch_customer_report` routine and column structure must be created properly in a supporting DBMS. Do not deploy this name verbatim to production without the matching routine.

Do not confuse **two `OUT REF_CURSOR` parameters** with a routine returning **multiple direct results**. When a procedure emits direct result sets and update counts, JDBC uses the `execute()`, `getResultSet()`, `getUpdateCount()`, and `getMoreResults()` sequence. That mechanism is separate from retrieving cursors via `getObject(outIndex)`.

A loop traversing direct results can be written as:

```java
boolean hasResultSet = call.execute();

while (true) {
    if (hasResultSet) {
        try (ResultSet rs = call.getResultSet()) {
            while (rs.next()) {
                // Read current ResultSet.
            }
        }
    } else {
        int updateCount = call.getUpdateCount();
        if (updateCount == -1) {
            break; // No more direct results.
        }
        // Handle row count of an UPDATE result if needed.
    }

    hasResultSet = call.getMoreResults();
}
```

The loop above illustrates handling **direct results**, assuming an open `CallableStatement call` in scope. For `OUT` cursor parameters, retrieve them via `getObject(...)` per the driver rather than assuming `getMoreResults()` cycles through those cursor parameters.

## 8. Lifecycle of Cursors, ResultSet, Statement, and Connection

A returned cursor can hold DBMS-side resources: result state, memory, snapshots, locks, or required handles. Exact acquisition and release timing depend on the DBMS and cursor type.

A generally safe processing order:

```text
Open Connection
  └── create CallableStatement
        ├── bind IN and register OUT
        ├── execute()
        └── retrieve ResultSet from OUT cursor
              ├── rs.next() / map data
              └── close ResultSet
        └── close CallableStatement
  └── commit/rollback if the transaction is application-managed
Close/return Connection to pool
```

**Do not return a `ResultSet` out of a `try-with-resources` scope where the connection or statement has already been closed inside.** A DAO method should return `List<OrderDto>`, domain objects, or materialized result structures so the caller does not have to hold onto the connection.

An example **to avoid**:

```java
// Wrong: ResultSet still depends on closed resources!
public ResultSet queryCursor(DataSource source) throws SQLException {
    try (Connection connection = source.getConnection();
         CallableStatement call =
                 connection.prepareCall("{call find_customer_orders(?, ?)}")) {
        call.setLong(1, 51L);
        call.registerOutParameter(2, Types.REF_CURSOR);
        call.execute();
        return (ResultSet) call.getObject(2);
    }
}
```

In specialized streaming designs, you can keep a connection open inside an abstraction with explicit resource management, though that is a different contract and the caller must close it properly. For typical query flows, materializing results inside the DAO is easier to maintain.

### 8.1. Auto-commit and transactions

- With PostgreSQL `refcursor`, you typically need `setAutoCommit(false)` and to keep the transaction open while fetching; auto-commit can render the cursor unusable.
- With Oracle `SYS_REFCURSOR`, lifecycle semantics and survivability across commits depend on cursor/driver characteristics; do not extrapolate from PostgreSQL to Oracle.
- If a routine **writes data**, the transaction wrapping the call and updates must be managed strictly. `ResultSet.close()` does not equal `commit()` or `rollback()`.
- `Connection.close()` is not a guaranteed rollback mechanism for unfinished transactions; behavior depends on the driver and pool. When managing transactions manually, terminate them explicitly.

### 8.2. Does holdability solve everything?

JDBC provides `ResultSet.HOLD_CURSORS_OVER_COMMIT` and `ResultSet.CLOSE_CURSORS_AT_COMMIT`, along with `Connection.getHoldability()`. However, these are **not a universal guarantee** that an `OUT refcursor` parameter on every DBMS stays readable after commit. Cursor types, PL/SQL mechanisms, drivers, and DBMSs may enforce separate rules. The simplest approach is to maintain an appropriate transaction boundary and complete reading the cursor while it remains valid.

## 9. Reading Data Accurately and Safely

### 9.1. Data types and NULL

With a `ResultSet` obtained from a cursor, use the familiar reading APIs:

```java
while (rs.next()) {
    long id = rs.getLong("order_id");
    java.math.BigDecimal amount =
            rs.getBigDecimal("total_amount");
    String status = rs.getString("status");

    // Check for null if the column allows NULL.
    System.out.printf("%d | %s | %s%n", id, amount, status);
}
```

`getLong(...)` returns `0` when the SQL column is `NULL`; if you need to distinguish an actual NULL, call `rs.wasNull()` immediately after the read or use `getObject(..., Long.class)` when supported by the driver. `BigDecimal` is appropriate for `DECIMAL`/`NUMERIC` currency columns.

### 9.2. Parameterized SQL in routine calls

`CallableStatement` uses `?` placeholders for parameters. Never construct a procedure call string by concatenating customer IDs or order IDs into SQL:

```java
// Preferred:
CallableStatement call =
        connection.prepareCall("{call find_customer_orders(?, ?)}");
call.setLong(1, customerId);
call.registerOutParameter(2, Types.REF_CURSOR);
```

Note: calling a procedure via `CallableStatement` **does not automatically eliminate all SQL injection vulnerabilities**. If the routine itself builds dynamic SQL from untrusted input by string concatenation, proper parameter binding or identifier quoting is still required inside the DBMS. `EXECUTE` privileges and data-read permissions must also follow least-privilege principles.

### 9.3. Column names and column order

A routine may change its column list as the schema or SQL logic evolves. To reduce errors when reading a cursor, declare explicit columns with stable aliases:

```sql
SELECT order_id,
       total_amount AS amount,
       status
FROM shop_orders
WHERE customer_id = p_customer_id;
```

In Java, read the alias `amount` when SQL returns that alias. If a routine uses `SELECT *`, schema changes can inadvertently alter columns that Java depends on. For long-lived APIs, treat the routine's result structure as part of the contract between DB and application.

## 10. Common Errors and Diagnostic Approaches

| Symptom | Likely Cause | How to Handle |
|---|---|---|
| `SQLFeatureNotSupportedException` when registering `Types.REF_CURSOR` | Driver does not yet support standard OUT cursor type | Check driver/version; apply vendor-documented mapping if available |
| `SQLException` when calling `prepareCall/execute` | Routine missing, wrong schema/package, wrong privileges, wrong signature | Check routine name, `EXECUTE` privilege, parameter order, and count |
| `getObject(outIndex)` returns an object that is not a `ResultSet` | Driver returns a proprietary type, cursor name, or incompatible mapping | Check driver API and mechanics; do not cast blindly |
| `ClassCastException` when casting to `ResultSet` | Expectation mismatches actual result type | Use `instanceof`/null checks before casting |
| PostgreSQL cursor becomes invalid | Transaction already committed/rolled back or auto-commit is on | Call `setAutoCommit(false)`, read and close cursor before ending transaction |
| `ResultSet.next()` fails after DAO returns | Statement/connection closed too early | Materialize results in DAO or manage streaming scope explicitly |
| `execute()` returns `false` even though routine has data | Data is returned via OUT parameter, not a direct result set | Read `call.getObject(index)` instead of inferring from the boolean |
| Large data causes high memory usage | Driver prefetches entire cursor or result set is huge | Limit/paginate, measure memory, verify driver fetch behavior |
| Error when reading columns | Column name/alias or data type differs from contract | Inspect `ResultSetMetaData` and routine SQL |
| Reading multiple cursors but forgetting to close one | Cursor/session resources are not released promptly | Use `try-with-resources` for each `ResultSet` |
| Works on Oracle but fails on PostgreSQL | Routine language and OUT cursor mapping differ | Write DBMS-specific adapters and verify driver contracts |

### 10.1. Inspecting column types via `ResultSetMetaData`

When you receive a `ResultSet` whose actual structure is unclear, inspect metadata instead of guessing:

```java
import java.sql.ResultSetMetaData;

ResultSetMetaData meta = rs.getMetaData();
for (int i = 1; i <= meta.getColumnCount(); i++) {
    System.out.println(
            meta.getColumnLabel(i) + " : " +
            meta.getColumnTypeName(i));
}
```

This snippet runs within a scope holding `ResultSet rs`. The output reflects the **columns of the current cursor**; it does not prove the driver supports `REF_CURSOR` if parameter registration has not yet succeeded.

### 10.2. Preserving full `SQLException` details

```java
catch (SQLException error) {
    for (SQLException current = error;
         current != null;
         current = current.getNextException()) {

        System.err.println("SQLState=" + current.getSQLState()
                + ", vendorCode=" + current.getErrorCode()
                + ", message=" + current.getMessage());
    }
    throw error;
}
```

The code above is an illustrative `catch` block that belongs inside a method with a matching `try` block. In production systems, never write sensitive data such as passwords or customer data into logs. If the routine has side effects, ensure the transaction is committed/rolled back according to business boundaries rather than treating logging as complete error handling.

## 11. Comparing Approaches for Returning Multiple Rows

| Return Approach | JDBC Used | Typically Suitable For |
|---|---|---|
| Direct parameterized `SELECT` | `PreparedStatement.executeQuery()` returning `ResultSet` | Standard queries where Java controls the SQL |
| Procedure returning `OUT REF_CURSOR` | `CallableStatement.registerOutParameter()` + `getObject()` | Routine APIs needing to return one or more cursors |
| PostgreSQL function returning `refcursor` | `CallableStatement` per pgJDBC convention or DB mechanism | PostgreSQL systems using functions/cursors |
| Procedure returning direct/implicit result sets | `CallableStatement.execute()` + `getResultSet()`/`getMoreResults()` | Drivers/DBMSs returning multiple results directly without OUT cursors |
| Returning JSON/XML/LOB containing a list | `getString()`, `getBlob()`/`getClob()` and parsing | When API contracts favor a single aggregated payload |

These approaches **are not equivalent in memory, protocol, transactions, or portability**. For instance, serializing many rows to JSON can be convenient for some APIs while sacrificing direct JDBC column iteration; OUT cursors require careful resource-lifetime handling.

When choosing, start from the business contract and available driver. Do not convert queries en masse to cursors just in hopes of better performance: real gains must be measured against your DB, data, and application fetching behavior.

## 12. Integration Testing with a Real Driver

Because `REF_CURSOR` behavior depends heavily on the driver and DBMS, verify it in a production-like environment.

1. **Data-present case:** routine returns 2–3 rows; confirm exact columns, Java types, and expected order.
2. **Empty case:** valid procedure/function returns a cursor with zero rows; code returns an empty list rather than treating it as an error.
3. **Parameter signature:** test wrong OUT index or wrong registration type to ensure tests catch configuration mistakes.
4. **Driver support:** test `Types.REF_CURSOR` with your target driver; if using PostgreSQL's `Types.OTHER` mapping, verify a `ResultSet` is returned.
5. **Resource closing:** confirm `ResultSet` is never returned out of scope; track that connection, statement, and cursor close promptly.
6. **PostgreSQL transactions:** test with auto-commit on vs. off; confirm cursor is fetched before the transaction ends.
7. **Large datasets:** test thousands/hundreds of thousands of rows, measuring memory, fetch time, and connection hold time; do not guess fetch size without measuring.
8. **Multiple cursors:** for routines returning two OUT cursors, verify both result sets are read and closed independently.
9. **Mid-read error:** simulate connection drop or `SQLException` during `rs.next()`; verify resource cleanup and rollback if code manages the transaction.
10. **Routine changes:** alter an alias/column in a test environment to verify consumers detect data-contract drift.

Record the **DBMS version, JDBC driver version, routine definition SQL, call SQL, auto-commit mode, and `SQLException` details**. An example running cleanly on Oracle or PostgreSQL is not enough to prove code is portable across all relational databases.

## 13. Application Checklist

- Is the routine a **procedure** or **function**? Does `prepareCall` syntax match the routine kind and driver?
- Have `IN`, `OUT` parameter order/positions and DBMS cursor types been accurately verified?
- Does the driver support `Types.REF_CURSOR`, or does it require a specific mapping like `Types.OTHER`?
- Are `execute()`, `getObject(outIndex)`, and `ResultSet.next()` each used in their proper roles?
- Is all needed data read before closing `ResultSet`/`CallableStatement`/`Connection`?
- Is the transaction kept open as required by the cursor, especially for PostgreSQL `refcursor`?
- If the routine updates data, are transactions and error/rollback handling placed in the rightful business-owning layer?
- Have performance, memory, and actual fetch behavior been measured on the real driver?
- Have permissions, SQL injection inside the routine, and non-logging of sensitive data been reviewed?

## Key Takeaways

- **`XA` is unrelated here**: an `OUT` cursor is a routine result-return mechanism on a JDBC connection; distributed transactions are not required just because cursors are used.
- **`CallableStatement`** calls the routine, passes `IN` parameters, and registers `OUT` parameters.
- **`Types.REF_CURSOR`** is the standard SQL type constant in JDBC 4.2, yet **actual driver support** is required; PostgreSQL typically uses `Types.OTHER` for `RETURNS refcursor` functions under pgJDBC.
- **`getObject(outIndex)`** retrieves an `OUT` cursor value, typically a `ResultSet`; `getResultSet()`/`getMoreResults()` handle direct results.
- **Close `ResultSet`, `CallableStatement`, and `Connection` within the right scope** to avoid resource leaks.
- **Cursor lifetime depends on the DBMS and transaction**; with PostgreSQL, disable auto-commit and read before committing.
- **Do not assume `REF_CURSOR` automatically streams row-by-row**; verify driver capabilities and performance with real tests.

Mastering returned cursors lets JDBC applications integrate with complex stored procedures while retaining familiar `ResultSet` data reading, clear resource control, and avoidance of false assumptions about driver support.
