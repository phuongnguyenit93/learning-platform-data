# JDBC Syntax for Calling Procedures and Functions

In JDBC, a Java application can send parameterized SQL using `PreparedStatement` or call **routines defined in the database**: *stored procedures* and *functions*. The primary API for calling routines is `CallableStatement`, an extension of `PreparedStatement` capable of registering output parameters and receiving return values.

The most important difference at the syntax level is that **a procedure is called via `{call ...}`**, whereas **a function with a scalar return value can be called via `{? = call ...}`** if supported by the driver and DBMS. The first `?` in the function syntax is reserved for the return value; consequently, the function's input parameters are shifted by one position relative to its logical signature.

This lesson belongs to the **Stored Procedures** chapter of the **JDBC** module, tying into the standard `DataSource`, `Connection`, `CallableStatement`, `ResultSet`, parameterized SQL, and transaction APIs.

After this lesson, you will be able to:

- Distinguish procedures, functions, and routine result types.
- Write the appropriate JDBC escape syntax and count parameter positions accurately starting from **1**.
- Use `setXxx`, `registerOutParameter`, `execute`, and `getXxx` for `IN`, `OUT`, and `INOUT`.
- Handle `NULL`, `BigDecimal`, and date/time parameters.
- Iterate over result sets, update counts, and OUT parameters when a routine returns multiple results.
- Identify transaction boundaries, control errors, and recognize differences across DBMSs and drivers.

## 1. Procedures and Functions: Purpose and Contract

A **stored procedure** is a named operation in the database; it can execute DML and return information via `OUT`, `INOUT` parameters, result sets, or DBMS-specific mechanisms. A **stored function** has a declared return value; depending on the DBMS, a function is used in SQL expressions, inside `SELECT`, or through dedicated function call syntax.

| Criterion | Procedure | Function |
| --- | --- | --- |
| Typical JDBC escape syntax | `{call name(?, ?)}` | `{? = call name(?, ?)}` |
| Mandatory return slot in escape syntax | None | **Index 1** |
| Providing input parameters | `setXxx` for `IN`/`INOUT` | `setXxx` for input arguments |
| Receiving output values | `OUT`/`INOUT`, result set, or update count | Return value; sometimes other result types depending on DBMS |
| Can it modify data? | Often yes, depending on routine/DBMS | May be strictly restricted depending on DBMS |
| Transaction boundary | Depends on DBMS and calling context | Depends on DBMS and calling context |

Do not assume every procedure has OUT parameters, every function is side-effect-free, or every routine returns a `ResultSet`. **The routine signature and result contract** are the authoritative source determining how Java must call it.

`CREATE PROCEDURE` and `CREATE FUNCTION` syntax varies among PostgreSQL, MySQL, SQL Server, and Oracle. The signatures described below represent **logical contracts** to explain JDBC; they are not universal DDL statements across all DBMSs.

## 2. JDBC Escape Syntax

JDBC defines an escape form instructing the driver to translate the call into the DBMS's native syntax:

~~~sql
{call schema.procedure_name(?, ?)}
{? = call schema.function_name(?, ?)}
~~~

Common cases:

| Scenario | Escape String | JDBC Parameters |
| --- | --- | --- |
| Procedure with no parameters | `{call system.ping()}` | No `?` |
| Procedure with one parameter | `{call inventory.refresh(?)}` | Position 1 |
| Procedure with `IN` and `OUT` | `{call report.count_items(?, ?)}` | Positions 1 and 2 |
| Function with no parameters | `{? = call system.next_value()}` | Return at position 1 |
| Function with one parameter | `{? = call billing.tax_rate(?)}` | Return 1, input 2 |
| Function with two parameters | `{? = call math.add_values(?, ?)}` | Return 1, inputs 2 and 3 |

These indices **start at 1** per JDBC convention. Do not use index 0. For functions, remember to count the `?` for the return value.

General call flow:

~~~mermaid
flowchart LR
    A["DataSource.getConnection"] --> B["Connection.prepareCall"]
    B --> C["setXxx for IN/INOUT"]
    C --> D["registerOutParameter for OUT/INOUT/return"]
    D --> E["execute"]
    E --> F["Process ResultSet / update count if any"]
    F --> G["getXxx to read OUT / return"]
    G --> H["Close statement and connection"]
~~~

`CallableStatement` inherits `PreparedStatement` operations: `setInt`, `setLong`, `setString`, `setBigDecimal`, `setObject`, `setNull`. It adds `registerOutParameter` and the ability to read output values.

~~~java
try (Connection connection = dataSource.getConnection();
     CallableStatement call =
             connection.prepareCall("{call inventory.refresh(?)}")) {

    call.setLong(1, 101L);
    call.execute();
}
~~~

This snippet illustrates code inside a method that already has a `dataSource` variable. The `inventory.refresh` routine must exist, have exactly one input parameter, and grant execution permission to the connection account.

## 3. Example: Calling a Procedure with `IN` and `OUT`

Suppose the database implements a procedure with the contract:

~~~text
report.count_open_orders(
    IN  p_customer_id BIGINT,
    OUT p_count       INTEGER
)
~~~

The application passes a customer ID and receives the count of open orders.

~~~java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;
import java.util.Objects;
import javax.sql.DataSource;

public final class OrderReportRepository {
    private final DataSource dataSource;

    public OrderReportRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public int countOpenOrders(long customerId) throws SQLException {
        String sql = "{call report.count_open_orders(?, ?)}";

        try (Connection connection = dataSource.getConnection();
             CallableStatement call = connection.prepareCall(sql)) {

            call.setLong(1, customerId);              // IN
            call.registerOutParameter(2, Types.INTEGER); // OUT

            call.execute();

            int count = call.getInt(2);
            if (call.wasNull()) {
                throw new SQLException("OUT p_count is NULL");
            }
            if (count < 0) {
                throw new SQLException("OUT p_count is invalid");
            }
            return count;
        }
    }
}
~~~

Points to note:

1. `connection.prepareCall(sql)` creates a `CallableStatement`, not a regular `PreparedStatement`.
2. `call.setLong(1, customerId)` passes the **IN** parameter at position 1.
3. `registerOutParameter(2, Types.INTEGER)` registers the **OUT** parameter before `execute()`.
4. `getInt(2)` reads the OUT value after the routine runs; `wasNull()` distinguishes `NULL` from an actual 0.
5. `try-with-resources` closes `CallableStatement` and `Connection` even if a `SQLException` occurs.
6. Some drivers require consuming all `ResultSet` objects and update counts before reading OUT parameters. This example assumes the routine does not produce additional results to process; Section 7 covers the general case.

Do not take the updated row count from `executeUpdate()` and treat it as an OUT parameter: **update counts and OUT parameters are two distinct result mechanisms**.

## 4. Example: Calling a Function with a Return Value

Suppose a logical function:

~~~text
math.add_values(
    IN p_left  INTEGER,
    IN p_right INTEGER
) RETURNS INTEGER
~~~

The JDBC escape form is:

~~~sql
{? = call math.add_values(?, ?)}
~~~

**Index 1 is reserved for the return value**; the two arguments `p_left` and `p_right` correspond to indices 2 and 3.

~~~java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;
import java.util.Objects;
import javax.sql.DataSource;

public final class MathRepository {
    private final DataSource dataSource;

    public MathRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public int add(int left, int right) throws SQLException {
        String sql = "{? = call math.add_values(?, ?)}";

        try (Connection connection = dataSource.getConnection();
             CallableStatement call = connection.prepareCall(sql)) {

            call.registerOutParameter(1, Types.INTEGER);
            call.setInt(2, left);
            call.setInt(3, right);

            call.execute();

            int result = call.getInt(1);
            if (call.wasNull()) {
                throw new SQLException("Function returned NULL");
            }
            return result;
        }
    }
}
~~~

When the database actually defines `math.add_values` with the contract above and the driver supports function escape syntax:

~~~java
MathRepository repository = new MathRepository(dataSource);
System.out.println(repository.add(7, 5)); // Expected: 12
~~~

If you mistakenly write `setInt(1, left)`, you are using the return slot for an input. This is the most common mistake when switching from `{call procedure(...)}` to `{? = call function(...)}`.

Not all drivers execute scalar function calls via escape syntax in the same way. When a DBMS recommends calling functions inside `SELECT`, use `PreparedStatement` with the DBMS's SQL syntax and binding mechanism as shown in Section 8.

## 5. `IN`, `OUT`, and `INOUT`

| Direction | What Java Does Before `execute()` | What Java Does After `execute()` |
| --- | --- | --- |
| `IN` | `setXxx(index, value)` | No OUT to read |
| `OUT` | `registerOutParameter(index, sqlType)` | `getXxx(index)` |
| `INOUT` | **Both** `setXxx` and `registerOutParameter` on the same index | `getXxx` at that same index |
| Function return | `registerOutParameter(1, sqlType)` | `getXxx(1)` |

### Practicing `INOUT`

Suppose a procedure is logically declared as:

~~~text
inventory.increase_quota(
    INOUT p_remaining INTEGER,
    IN    p_delta     INTEGER
)
~~~

Java:

~~~java
String sql = "{call inventory.increase_quota(?, ?)}";

try (Connection connection = dataSource.getConnection();
     CallableStatement call = connection.prepareCall(sql)) {

    call.setInt(1, 10);                        // IN at position 1
    call.registerOutParameter(1, Types.INTEGER); // OUT also at position 1
    call.setInt(2, 3);                         // IN at position 2

    call.execute();

    int remaining = call.getInt(1);
    if (call.wasNull()) {
        throw new SQLException("INOUT p_remaining returned NULL");
    }

    System.out.println(remaining); // Expected: 13 if the routine adds 3
}
~~~

`INOUT` does **not** consume two `?` placeholders. It has a single position used for both input and output. All `setXxx` and `registerOutParameter` calls must complete **before** `execute()`.

Do not assume that omitted parameters will automatically use DBMS-defined default values. Syntax for omitting parameters, default values, and routine overloading is dialect-dependent.

## 6. Declaring the Right SQL Type and Handling `NULL`

### 6.1. Choosing `Types` to match the routine contract

`registerOutParameter` needs to know the SQL data type of the output parameter:

| Type Declared in DB | Common Registration | Reading Back |
| --- | --- | --- |
| `INTEGER` | `Types.INTEGER` | `getInt` |
| `BIGINT` | `Types.BIGINT` | `getLong` |
| `DECIMAL/NUMERIC` | `Types.DECIMAL` or `Types.NUMERIC` | `getBigDecimal` |
| `VARCHAR` | `Types.VARCHAR` | `getString` |
| `NVARCHAR` | `Types.NVARCHAR` | `getNString`, depending on support |
| `BOOLEAN` | `Types.BOOLEAN` | `getBoolean` |
| `DATE` | `Types.DATE` | `getDate` or driver-supported Java time type |
| `TIMESTAMP` | `Types.TIMESTAMP` | `getTimestamp` or driver-supported Java time type |

Complex types such as cursor, array, struct, or DBMS-specific types may require a type name, driver constants, or specialized mapping. Do not assume `Types.OTHER` or `Types.REF_CURSOR` behaves uniformly across all DBMSs.

JDBC 4.2 includes overloads taking `SQLType`, such as `JDBCType.DECIMAL`, though support varies by driver. Using `int`-based `Types` remains useful when broad compatibility is required.

### 6.2. Reading an OUT parameter that may be `NULL`

With an object getter:

~~~java
call.registerOutParameter(2, Types.DECIMAL);
call.execute();

BigDecimal amount = call.getBigDecimal(2);
if (amount == null) {
    // The OUT value is SQL NULL.
}
~~~

With a primitive getter:

~~~java
int count = call.getInt(2);
if (call.wasNull()) {
    // Cannot treat count == 0 as an actual zero.
}
~~~

`wasNull()` reflects the **most recently read OUT value**. Call it immediately after the getter you want to check, before reading another OUT parameter.

### 6.3. Passing `NULL` to an `IN` parameter

~~~java
if (customerId == null) {
    call.setNull(1, Types.BIGINT);
} else {
    call.setLong(1, customerId.longValue());
}
~~~

Use an explicit SQL type when passing `NULL` to avoid ambiguity when the DBMS has overloaded routines with the same name. Do not use dummy values like 0 or an empty string unless the contract states they are equivalent to `NULL`.

### 6.4. Money and date/time

For currency or decimal numbers requiring precision, use `setBigDecimal`/`getBigDecimal`; avoid going through `double`. Precision and scale are governed by the routine signature, SQL engine, and business rules, and are not guaranteed by `BigDecimal` alone.

For `LocalDate`, `LocalTime`, and `LocalDateTime`, `setObject` can pass values into the corresponding SQL date/time types if supported by a JDBC 4.2 driver. For OUT parameters, register `Types.DATE/TIME/TIMESTAMP` and use the corresponding getter or `getObject(index, LocalDate.class)` when supported. `LocalDateTime` contains no timezone information; clarify the SQL parameter's semantics before converting to `Instant`.

## 7. `execute` and Multiple Procedure Results

A procedure can return:

- `OUT/INOUT` parameters;
- One or more `ResultSet` objects;
- One or more update counts from DML statements;
- A combination of the above, depending on the DBMS/driver.

The three execution methods differ:

| API | Purpose | Return Value |
| --- | --- | --- |
| `execute()` | General-purpose for routines with multiple result types | `boolean`: `true` when the **first result** is a `ResultSet` |
| `executeQuery()` | When certain the routine returns a single result set matching driver contract | `ResultSet` |
| `executeUpdate()` | When the statement primarily returns an update count or no result set | `int` updated row count / result depending on driver |

**`execute() == false` is not an error.** It simply indicates that the first result is not a `ResultSet`; it may be an update count or no query-style result.

### 7.1. Iterating through all result sets and update counts

To avoid missing any results, use:

~~~java
import java.sql.CallableStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void drainResults(CallableStatement call)
        throws SQLException {

    boolean hasResultSet = call.execute();

    while (true) {
        if (hasResultSet) {
            try (ResultSet rs = call.getResultSet()) {
                while (rs.next()) {
                    // Map each row according to the routine's contract.
                    // Do not blindly log the entire row contents.
                }
            }
        } else {
            int updateCount = call.getUpdateCount();

            if (updateCount == -1) {
                break; // No more results.
            }

            // updateCount may be 0; this is still a valid result.
        }

        hasResultSet = call.getMoreResults();
    }
}
~~~

This loop checks **both** the return value of `getMoreResults()` **and** `getUpdateCount()`. Do not terminate the loop just because `getMoreResults()` returns `false`: `false` can also mean the current result is an update count, not necessarily that all results are exhausted.

For drivers that only allow reading OUT parameters **after all result sets and update counts have been consumed**, finish this loop before reading OUT values:

~~~java
try (Connection connection = dataSource.getConnection();
     CallableStatement call = connection.prepareCall(
             "{call report.fetch_open_invoices(?, ?)}")) {

    call.setLong(1, customerId);
    call.registerOutParameter(2, Types.INTEGER);

    drainResults(call); // This helper calls execute() exactly once.

    int total = call.getInt(2);
    if (call.wasNull()) {
        throw new SQLException("Procedure returned NULL total");
    }
}
~~~

The assumed contract of `report.fetch_open_invoices` is `IN customerId` and `OUT total` along with one or more SQL results that may be emitted. **Do not call `call.execute()` again before or after `drainResults`**, otherwise the procedure may execute twice and cause duplicate side effects.

When calling `getMoreResults()`, the current result set may be closed per JDBC mechanics. Process and close the `ResultSet` before advancing. For procedures returning multiple result sets with **different column structures**, the mapper must follow each result's specific contract rather than forcing all row sets into the same DTO.

### 7.2. Why not always use `executeQuery`?

A procedure may emit an update count before returning a result set, or return both. `executeQuery` is not a general-purpose result-traversal method and may fail or miss results depending on the driver. When you know from tested contracts that a routine **returns only a single result set**, `executeQuery` can be simpler.

## 8. Using `PreparedStatement` for Functions When Appropriate

JDBC escape `{? = call function(...)}` is supported and translated differently across drivers. Many DBMSs allow calling scalar functions inside a `SELECT` expression; in such cases, a regular `PreparedStatement` can be used:

~~~java
String sql = "SELECT math.add_values(?, ?) AS result";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {

    ps.setInt(1, 7);
    ps.setInt(2, 5);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            int result = rs.getInt("result");
            if (rs.wasNull()) {
                throw new SQLException("Function returned NULL");
            }
            System.out.println(result);
        }
    }
}
~~~

This is **DBMS SQL**, not a JDBC escape; the `SELECT schema.function(...)` syntax and aliasing depend on the dialect. The difference in Java is: **there is no `?` for the return value** in `SELECT`, because the function value is returned as the `result` column of the `ResultSet`.

| Using `CallableStatement` | Using `PreparedStatement` |
| --- | --- |
| `{? = call math.add_values(?, ?)}` | `SELECT math.add_values(?, ?) AS result` |
| Return at `registerOutParameter(1, ...)` | Return is a `ResultSet` column |
| Inputs at indices 2, 3 | Inputs at indices 1, 2 |
| Use `execute` + `getInt(1)` | Use `executeQuery` + `rs.getInt("result")` |

Choose the approach **documented as supported by your driver and DBMS**, and do not switch arbitrarily if the function returns a table, cursor, or specialized data type.

## 9. Differences Across PostgreSQL, MySQL, SQL Server, and Oracle

| DBMS | Notes When Calling Routines |
| --- | --- |
| **PostgreSQL** | SQL `CALL` is used for procedures; functions are typically called via `SELECT function(...)`. The pgJDBC driver has an `escapeSyntaxCallMode` setting that affects how `{call ...}` is translated to `SELECT` or `CALL`; verify against the exact routine kind. |
| **MySQL** | Procedures are called with `CALL` and can use `IN/OUT/INOUT`. Functions are normally used in SQL expressions. Parameter metadata access and multiple result handling depend on the connector version. |
| **SQL Server** | Procedures have `OUTPUT` parameters and an integer return status. **A procedure's return status** is not the same as a scalar function's value; do not equate `{? = call proc(...)}` on the driver with a generic function. Scalar functions are typically used inside `SELECT`. |
| **Oracle Database** | PL/SQL procedures/functions have many proprietary data types, including cursors. The driver may require specific type codes or cursor registration/retrieval mechanisms; consult Oracle JDBC documentation. |

Simply having a driver support `CallableStatement` does not guarantee uniform behavior for every routine type, overload, OUT type, or transaction control. If a call fails even though the routine exists, check **the schema, EXECUTE privilege, signature, driver escape configuration, and SQL type of each parameter**.

### Parameter metadata and overloading

`CallableStatement.getParameterMetaData()` can help inspect parameter counts and types, but not all drivers return complete metadata for overloaded procedures/functions, DBMS-specific types, or OUT parameters. Maintain a **versioned routine contract** in code and integration tests.

If a DBMS has multiple overloads with the same name, `NULL` parameters or ambiguous types may cause it to resolve the wrong routine. Use `setNull(index, Types.XXX)` and appropriate `setXxx`/`setObject` calls; consider clear routine names and explicit SQL types at the Java boundary.

### Named parameters

Some JDBC API overloads allow operating on OUT parameters by parameter name. Support by name depends on the driver and database procedure/function semantics. When portability across DBMSs is a goal, **identifying parameters by index** and documenting the ordered signature is safer and easier to verify.

## 10. Transactions When Calling Procedures with Write Effects

Many procedures modify multiple tables. In JDBC, transactions are managed through `Connection`. For a routine participating in the connection's transaction, you can coordinate it alongside other Java SQL:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        try (CallableStatement call = connection.prepareCall(
                "{call billing.apply_payment(?, ?)}")) {

            call.setLong(1, invoiceId);
            call.setBigDecimal(2, paymentAmount);
            call.execute();
        }

        // Other SQL statements can be run on the same connection.
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

This example assumes the `billing.apply_payment` procedure takes two inputs and produces no additional result sets/update counts to handle. The code runs inside a method that already has `dataSource`, `invoiceId`, and `paymentAmount`.

Important points:

- **The service/transaction layer** owns `commit()` and `rollback()` for the entire atomic unit of work, while child mappers/repositories do not commit when given the caller's connection.
- When `autoCommit=true`, each statement has its own commit semantics per JDBC/DBMS. Do not assume a procedure is inherently an independent transaction.
- Some DBMSs allow routines to perform transaction control or have *autonomous transaction* mechanisms; others restrict `COMMIT` inside a procedure, especially when called within an outer transaction. Check the routine contract.
- If `execute()` fails, evaluate whether the transaction can still proceed. When the error cannot be safely classified, the safe approach is usually to roll back the entire transaction and report the error.
- If the connection drops right during `commit()`, the outcome may be indeterminate. Never blindly retry a money-transfer/payment operation; use idempotency and reconciliation.
- Side effects outside the database (HTTP, email, messaging) are not automatically rolled back with a JDBC transaction.

If using a connection pool, the connection management layer must restore appropriate auto-commit/isolation settings when returning the connection. Never change auto-commit on an active transaction without understanding JDBC's implicit commit consequences.

## 11. Security and Error Handling

`CallableStatement` uses `?` placeholders to bind parameter **values**, reducing SQL injection risks compared to string concatenation:

~~~java
String sql = "{call security.find_user(?, ?)}";

try (CallableStatement call = connection.prepareCall(sql)) {
    call.setString(1, userInput);
    call.registerOutParameter(2, Types.INTEGER);
    call.execute();
}
~~~

Do not write:

~~~java
// Wrong: inserting request data directly into the SQL string.
String unsafe = "{call security.find_user('" + userInput + "', ?)}";
~~~

**You cannot use `?` to bind a procedure name, schema name, or column name.** If the application must select a routine dynamically, map the choice to a fixed set of names declared in code instead of concatenating arbitrary names from the request.

Routines must still be audited for internal dynamic SQL, access permissions, and side effects. The database account should only have privileges appropriate to the business logic; pay attention to owner/definer/invoker execution privileges in each DBMS.

When logging, include **the operation code, allowed logical routine name, trace ID, SQLState, and error category**. Avoid logging parameter values, `CallableStatement.toString()`, entire rows, driver messages containing sensitive data, or connection strings with passwords. Detailed SQL errors can be handled in controlled internal channels but never exposed verbatim to clients.

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Wrong parameter position | Starting from 0 or forgetting the return `?` | Count all `?`, apply 1-based indexing |
| Error saying OUT not registered | Missing `registerOutParameter` | Register OUT/return before execute |
| Error saying input not set | Missing `setXxx` for IN/INOUT | Bind correct type and position |
| `execute()` returns false | First result is not a result set | Check update count and OUT parameters |
| Cannot read OUT | Result sets not yet consumed, driver has ordering rule | Read all results before OUT |
| Numeric getter returns 0 instead of NULL | Forgot `wasNull()` | Call immediately after primitive getter |
| Function fails via escape syntax | Driver/dialect does not support that form | Check driver docs; consider parameterized `SELECT` |
| Procedure not found | Wrong schema, privilege, signature, or overload | Check schema/search path, EXECUTE privilege, and parameter types |
| Decimal loses digits | Used double or incompatible scale | Use BigDecimal and check SQL contract |
| ResultSet closes prematurely | Called `getMoreResults` before finishing reads | Consume/close ResultSet before advancing |

## 12. Integration Testing and Checklist

Because routines reside in the database, **integration tests with a real driver and DBMS** are required. Mocking `CallableStatement` cannot fully reflect escape translation, overloads, OUT parameters, cursors, or how result sets/update counts are emitted.

| Scenario | Outcome to Verify |
| --- | --- |
| Procedure with IN only | Receives correct values, performs correct action |
| Procedure with OUT INTEGER | Registers type and retrieves OUT properly |
| Procedure with INOUT | Binds input and registers OUT at the same position |
| Scalar function | Return at index 1, inputs starting at index 2 |
| OUT/return is NULL | Object getter or `wasNull()` handles it properly |
| OUT DECIMAL | BigDecimal preserves precision and appropriate scale |
| Procedure with result set | Reads all rows, closes resources |
| Procedure with multiple result sets/update counts | `getMoreResults` loop misses no results |
| Wrong routine name or missing privilege | Fails cleanly without leaking sensitive parameters |
| Procedure writing data in a transaction | Commits and rolls back properly per DBMS |
| Routine signature changes | Test detects parameter order/type mismatch |
| Driver or DBMS version upgrade | Re-verify escape syntax, OUT, metadata, and errors |

Review checklist before deploying code to production:

1. Determine whether the routine is a **procedure** or **function** and whether special escape syntax is needed.
2. Document the schema, name, count, direction, and SQL type of each parameter.
3. For a function, reserve index 1 for the return value and start inputs at index 2.
4. Register all OUT/INOUT/return parameters before `execute()`.
5. Use `setNull` with an explicit SQL type when passing `NULL`.
6. Know whether the routine returns a result set, update count, OUT parameter, or a combination of result types.
7. Consume all results before reading OUT parameters if required by the driver.
8. Manage `Connection`, `CallableStatement`, and `ResultSet` with try-with-resources and clear transaction ownership.
9. Use parameterization, least-privilege permissions, and never log sensitive data.
10. Have integration tests running against the exact deployed database/driver.

## 13. Practice Exercises

### Exercise 1 — Choosing syntax

Given two logical routines:

~~~text
shipping.create_label(IN order_id BIGINT, OUT label_id BIGINT)
pricing.discounted_price(IN original DECIMAL, IN rate DECIMAL)
    RETURNS DECIMAL
~~~

Write the corresponding JDBC escape strings and list the return/input positions.

**Hint:** The procedure is `{call shipping.create_label(?, ?)}` with OUT at 2. The function is `{? = call pricing.discounted_price(?, ?)}`, return at 1, inputs at 2 and 3.

### Exercise 2 — Fixing indices

~~~java
CallableStatement call =
        connection.prepareCall("{? = call math.add_values(?, ?)}");
call.setInt(1, 7);
call.setInt(2, 5);
call.registerOutParameter(3, Types.INTEGER);
call.execute();
~~~

Fix the three parameter calls so the sum can be returned.

**Hint:** `registerOutParameter(1, Types.INTEGER)`; `setInt(2, 7)`; `setInt(3, 5)`; after execute, read `getInt(1)`.

### Exercise 3 — Checking `INOUT`

A procedure takes `INOUT quantity INTEGER`. If Java only calls `setInt(1, 10)` and then `getInt(1)`, what is missing?

**Hint:** `registerOutParameter(1, Types.INTEGER)` is needed before execute. If the result can be NULL, call `wasNull()` after `getInt(1)`.

### Exercise 4 — Distinguishing OUT and result sets

A procedure uses `SELECT` to return multiple invoice rows while also returning `OUT total INTEGER`. On a driver that requires consuming all results before reading OUT, what is the right sequence?

**Hint:** `execute()`, iterate through all result sets and update counts via `getMoreResults()`/`getUpdateCount()`, and only then read `getInt`/`wasNull` for the OUT parameter.

### Exercise 5 — Transactions

A service must call a procedure to record a payment and then insert a reconciliation record. Why can having two repositories open separate connections and commit independently break business invariants?

**Hint:** Two independently committed transactions do not guarantee atomicity. When the DBMS/routine allows, the service owns a single connection, disables auto-commit, executes both operations, and commits once or rolls back everything on failure.

---

**Key Takeaways:** In JDBC, procedures typically use `{call name(...)}`, while functions with a scalar return can use `{? = call name(...)}` with the return at **index 1**. `CallableStatement` handles `IN/OUT/INOUT` and various result types; however, routine creation syntax, function mapping, multiple result sets, and transaction boundaries must be verified against the **actual DBMS and driver**.
