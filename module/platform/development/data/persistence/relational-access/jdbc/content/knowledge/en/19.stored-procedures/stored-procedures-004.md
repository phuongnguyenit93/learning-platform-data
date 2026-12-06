# Handling INOUT Parameters and Return Values in JDBC

In JDBC, `CallableStatement` is the interface that enables Java applications to invoke **stored procedures** or **stored functions** supported by the database. Unlike a regular `SELECT` query, a routine call can simultaneously **accept inputs**, **modify a parameter's value**, and **return a function's own return value**. Without clearly distinguishing these mechanisms, an application can easily misplace parameter indices, read values too early, miss `NULL`, or confuse execution results with business outcomes.

This lesson belongs to the **Stored Procedures** chapter of the **JDBC** module. The goal is to use the standard APIs `Connection.prepareCall(...)`, `CallableStatement.setXxx(...)`, `registerOutParameter(...)`, `execute()`, and `getXxx(...)` to properly handle `INOUT` parameters and return values. We will also combine `DataSource`, transactions, `ResultSet`, error handling, and driver compatibility checks.

## 1. Distinguishing IN, OUT, INOUT, and RETURN Values

Stored routine parameters describe the **direction of data** between the application and the DBMS.

| Form | Does Java Pass Data In? | Does Java Read Data Out? | Typical Use |
|---|---|---|---|
| `IN` | Yes, via `setXxx(index, value)` | Not read as an output parameter | Customer ID, quantity to process, lookup criteria |
| `OUT` | No input value required; output type must be declared | Yes, via `registerOutParameter(...)` then `getXxx(...)` | Status message, computed total, newly generated ID |
| `INOUT` | **Yes**, input must be bound | **Yes**, output must be registered and read back | Points to adjust, counter, or updated state |
| `RETURN` value of a **function** | Usually paired with the function's own `IN` parameters | Yes, via the return slot in function call syntax or a DBMS-specific mechanism | Computed value, derived status/label |

**`INOUT` is not two separate parameters.** It is **a single parameter position** that holds a value before the call and holds a value after the routine runs. Therefore, for an `INOUT` at position 2, the application must:

1. Register the output type at **position 2** with `registerOutParameter(2, ...)`.
2. Bind the input **also at position 2** with `setXxx(2, value)`.
3. Execute the routine.
4. Read the result back with `getXxx(2)`.

The `RETURN` value of a stored function is a different concept: in JDBC's escape call syntax, it typically occupies **position 1**, and the function's actual parameters are numbered starting from **2**.

> **Be careful with the word "return":** the `boolean` value returned by `CallableStatement.execute()` is **not** the result of a stored function and is not a business-success flag. It only indicates **whether the first result is a `ResultSet`**. Stored routines can also return update counts and multiple result sets, separate from `INOUT`, `OUT`, or function return values.

## 2. Data Model Flowing Through a Call

Suppose a routine has the following contract:

```text
adjust_points(
    IN    p_customer_id BIGINT,
    INOUT p_points      INTEGER,
    OUT   p_message     VARCHAR
)
```

Java passes `p_customer_id = 42` and `p_points = 80`. The routine adds 10 to `p_points`, returns `p_points = 90`, and sets `p_message = "Customer 42 updated"`.

```mermaid
sequenceDiagram
    participant Java as Java Application
    participant JDBC as CallableStatement
    participant DB as Stored procedure
    Java->>JDBC: registerOutParameter(2, INTEGER)
    Java->>JDBC: registerOutParameter(3, VARCHAR)
    Java->>JDBC: setLong(1, 42)
    Java->>JDBC: setInt(2, 80)
    Java->>JDBC: execute()
    JDBC->>DB: CALL adjust_points(42, 80, OUT)
    DB-->>JDBC: INOUT=90; OUT=message
    Java->>JDBC: getInt(2); getString(3)
    JDBC-->>Java: 90; "Customer 42 updated"
```

The Java method does **not** directly receive `90` via the return value of `execute()`. Results are read through the registered parameters after the call finishes.

## 3. Preparing an Illustrative Stored Procedure

Routine creation syntax **is not uniform across DBMSs**. For a concrete example, this section uses **MySQL** with a simple procedure that only assigns parameters without modifying any table data. On PostgreSQL, Oracle, SQL Server, or H2, you must rewrite the DDL according to the corresponding syntax, `OUT/INOUT` rules, and driver.

In the MySQL command-line client, you can create the procedure with a delimiter change as follows:

```sql
-- DELIMITER is a MySQL CLI command, not standard SQL,
-- and must not be sent as a block through Statement.execute(...).
DELIMITER $$

CREATE PROCEDURE adjust_points(
    IN p_customer_id BIGINT,
    INOUT p_points INT,
    OUT p_message VARCHAR(80)
)
BEGIN
    SET p_points = COALESCE(p_points, 0) + 10;
    SET p_message = CONCAT('Customer ', p_customer_id, ' updated');
END$$

DELIMITER ;
```

If running DDL through a database administration tool, use that tool's script execution mechanism. With `Statement.execute(...)` directly from JDBC, send only a **valid `CREATE PROCEDURE` statement** per the driver/DBMS; do not send `DELIMITER` as a SQL statement. Routine creation privileges and access rules depend on server configuration.

**Example contract:**

| Position | Name | Direction | SQL Type | Meaning |
|---|---|---|---|---|
| 1 | `p_customer_id` | `IN` | `BIGINT` | Identifier passed in |
| 2 | `p_points` | `INOUT` | `INT` | Initial points, then receives updated points |
| 3 | `p_message` | `OUT` | `VARCHAR(80)` | Returned message |

Because the illustrative procedure only performs arithmetic and variable assignment, **there are no table changes to commit**. Another procedure containing `INSERT`, `UPDATE`, or `DELETE` will have data effects and require an appropriate transaction policy; a later section covers that separately.

## 4. Calling the Procedure Using `CallableStatement`

`Connection.prepareCall(...)` creates a statement to invoke a routine. JDBC provides an **escape** syntax of the form:

```java
String callSql = "{call adjust_points(?, ?, ?)}";
```

The `?` marks are parameter placeholders. This resembles parameter binding in `PreparedStatement`, except `CallableStatement` also supports **registering and reading output parameters**.

Complete example with an application-configured `DataSource`:

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;
import javax.sql.DataSource;

public final class PointsProcedureCaller {
    private PointsProcedureCaller() {
    }

    public static void runExample(DataSource dataSource)
            throws SQLException {
        String callSql = "{call adjust_points(?, ?, ?)}";

        try (Connection connection = dataSource.getConnection();
             CallableStatement call =
                     connection.prepareCall(callSql)) {

            // Position 2 is used in both directions.
            call.registerOutParameter(2, Types.INTEGER);
            call.registerOutParameter(3, Types.VARCHAR);

            // Data sent into the procedure:
            call.setLong(1, 42L); // IN p_customer_id
            call.setInt(2, 80);   // INOUT p_points: initial value

            call.execute();

            // Data received back after the procedure has executed:
            int updatedPoints = call.getInt(2);
            String message = call.getString(3);

            System.out.println(updatedPoints); // 90
            System.out.println(message);       // Customer 42 updated
        }
    }
}
```

When using a driver that supports this routine contract properly, the example yields the output above. Some drivers/DBMSs have specific requirements regarding output retrieval, routine invocation, or metadata access; verify against the **exact version** you are deploying.

### Recommended implementation sequence

1. **Determine the routine contract**: name, directions (`IN/OUT/INOUT`), positions, and actual SQL types.
2. **Create `CallableStatement`** from a valid `Connection`.
3. **Register** all `OUT` and `INOUT` parameters with `registerOutParameter(...)` before execution.
4. **Bind inputs** for all `IN` and `INOUT` parameters with `setXxx(...)`.
5. **Execute** with `execute()` (typically appropriate if the routine may produce multiple result types).
6. **Process any result sets and update counts** before reading output parameters to maximize compatibility.
7. **Read** `OUT/INOUT` positions using `getXxx(...)`, checking for `NULL` where applicable.
8. **Close** `CallableStatement` and `Connection` via `try-with-resources`; commit/roll back if the routine modifies data and the transaction is managed by the application.

Both output registration and input binding must occur **before `execute()`**; output values are only known after the routine runs. In the example, `registerOutParameter(2, ...)` and `setInt(2, ...)` share index `2` because it is an **INOUT** parameter.

## 5. Return Value of a Stored Function: Position `1`

Suppose you want to compute a membership tier from points; a reasonable routine is a **function** returning a `VARCHAR`. In MySQL, an expression-style DDL example:

```sql
CREATE FUNCTION points_tier(p_points INT)
RETURNS VARCHAR(20)
DETERMINISTIC
RETURN IF(p_points >= 100, 'GOLD', 'STANDARD');
```

Note that `CREATE FUNCTION` syntax, privilege requirements, and routine restrictions differ across DBMSs; the sample above is **MySQL-specific**, not a universal DDL statement usable verbatim across all drivers.

Per JDBC escape syntax, a stored function can be called via `CallableStatement` as follows **if the driver supports this function-return form**:

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;
import javax.sql.DataSource;

public final class PointsFunctionCaller {
    private PointsFunctionCaller() {
    }

    public static String getTier(DataSource dataSource, int points)
            throws SQLException {
        String callSql = "{? = call points_tier(?)}";

        try (Connection connection = dataSource.getConnection();
             CallableStatement call =
                     connection.prepareCall(callSql)) {

            // The first ? is reserved for the function's RETURN value.
            call.registerOutParameter(1, Types.VARCHAR);

            // The function's p_points parameter is at the second position.
            call.setInt(2, points);

            call.execute();
            return call.getString(1);
        }
    }
}
```

`getTier(dataSource, 120)` is expected to return `"GOLD"`; `getTier(dataSource, 80)` returns `"STANDARD"` according to the sample function logic.

### Three easily confused items

| Expression | What Result Is This? | How to Read |
|---|---|---|
| `call.execute()` | `boolean` indicating whether the first result is a `ResultSet`. | Not a business return value. |
| `call.getString(1)` after calling `{? = call points_tier(?)}` | The function's return value registered as `OUT` at position 1. | Read like a JDBC output parameter. |
| `call.getInt(2)` after calling `{call adjust_points(?, ?, ?)}` | The new value of the `INOUT` parameter at position 2. | Read at the same position where input was bound. |

Some DBMSs clearly separate procedures and functions at the SQL language level; some drivers require calling functions via `SELECT function_name(?)` instead of the JDBC function escape. Some products also support a separate **return status** for procedures, which is not synonymous with `OUT` or a function `RETURN`. Therefore, verify the routine specification and driver documentation before inferring behavior from the name.

## 6. Parameter Indices, Data Types, and Compatibility

A common error is miscounting positions by confusing the function return slot with an input parameter. Every `?` in the call string corresponds to a JDBC position, numbered **starting from 1**.

```text
{call adjust_points(?, ?, ?)}
                    1  2  3
  1 = IN customerId
  2 = INOUT points
  3 = OUT message

{? = call points_tier(?)}
 1                    2
  1 = function RETURN
  2 = IN points
```

When calling the API:

```java
call.registerOutParameter(2, java.sql.Types.INTEGER);
call.setInt(2, 80);
```

`java.sql.Types.INTEGER` describes the **SQL type** of the output parameter. `setInt` describes the Java value passed in for the corresponding type. Choosing `getInt`, `getLong`, `getBigDecimal`, or `getString` must match the type declared by the DBMS and may be constrained by conversions supported by the driver.

| Common SQL Output Type | Output Registration | Common Getter Method | Notes |
|---|---|---|---|
| `INTEGER` / `INT` | `Types.INTEGER` | `getInt(index)` or `getObject(...)` | `getInt` returns 0 on SQL `NULL`; requires `wasNull()`. |
| `BIGINT` | `Types.BIGINT` | `getLong(index)` | Do not narrow values beyond `int` range. |
| `VARCHAR` | `Types.VARCHAR` | `getString(index)` | May return `null`. |
| `DECIMAL` / `NUMERIC` | `Types.DECIMAL` / `Types.NUMERIC` | `getBigDecimal(index)` | Suitable for money/decimals; check precision/scale. |
| `DATE` | `Types.DATE` | `getDate(index)` or `getObject` with `LocalDate` when supported | Modern Java time types depend on driver/JDBC. |
| `TIMESTAMP` | `Types.TIMESTAMP` | `getTimestamp(index)` or appropriate `java.time` type | Clarify timezone semantics explicitly. |

On JDBC 4.2+ drivers, overloads accepting `SQLType` or `getObject(index, Class<T>)` can be helpful, though support is not uniform. For portable code, starting with `java.sql.Types` and driver-documented getters is easy to verify.

### `OUT` and `INOUT` carrying `NULL`

Not every getter returns a nullable reference type. With `getInt` and `getLong`, if the SQL value is `NULL`, JDBC returns the primitive default, e.g. `0`; you must call **`wasNull()` immediately after the getter** to distinguish it.

```java
call.execute();

int points = call.getInt(2);
boolean pointsIsNull = call.wasNull();

String message = call.getString(3);
boolean messageIsNull = call.wasNull();

if (pointsIsNull) {
    System.out.println("Procedure returned points = SQL NULL");
} else {
    System.out.println("Points = " + points);
}

if (messageIsNull) {
    System.out.println("Message = SQL NULL");
} else {
    System.out.println(message);
}
```

`wasNull()` reflects the **most recently read value** by a getter; if you invoke multiple getters consecutively and check once afterward, you may end up checking the wrong parameter. For `String`, `getString` returns `null` on SQL `NULL`, though checking `wasNull()` still illustrates the general rule.

If an `INOUT` input must carry `NULL`, the application can bind it as follows:

```java
call.registerOutParameter(2, Types.INTEGER);
call.setNull(2, Types.INTEGER);  // Initial IN value is SQL NULL.
call.execute();
int result = call.getInt(2);
boolean resultIsNull = call.wasNull();
```

The sample procedure `adjust_points` uses `COALESCE(p_points, 0)`, so it accepts `NULL` and returns `10`. In another routine, `NULL` might remain `NULL` or trigger an error depending on internal logic. **Do not substitute `NULL` with 0 in Java** if the business logic distinguishes "no points yet" from "zero points."

### Decimal outputs and `scale`

Some routines have `INOUT` parameters of type `DECIMAL(12, 2)`. When declaring the number of fractional digits, JDBC provides the overload:

```java
call.registerOutParameter(2, Types.DECIMAL, 2);
call.setBigDecimal(2, new java.math.BigDecimal("145.75"));
call.execute();
java.math.BigDecimal adjusted = call.getBigDecimal(2);
```

`scale = 2` means two digits after the decimal point in the context of an appropriate numeric SQL type. Check the routine's precision, scale, and the driver's actual conversion behavior; never use `double` for monetary values requiring decimal precision.

## 7. Procedures Returning Multiple Result Types: Process Before Reading INOUT

A stored procedure can execute a `SELECT` statement to emit a **`ResultSet`**, while also running `UPDATE` to produce an update count and setting `OUT/INOUT` parameters. In that case:

- `CallableStatement.execute()` may return `true` if the first result is a `ResultSet`.
- `CallableStatement.getResultSet()` reads the current result when that result is a result set.
- `CallableStatement.getUpdateCount()` returns the row count of the current update result, or `-1` when there is no current update count.
- `CallableStatement.getMoreResults()` moves to the next result.
- **For maximum compatibility, process result sets and update counts before reading output parameters**, following JDBC's result-ordering rules.

The general pattern below is for routines that **may** return multiple results. It only demonstrates result set handling; the application must choose column names and reading rules matching the actual routine:

```java
import java.sql.CallableStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

// call has already been prepared, registered, and bound beforehand:
boolean hasResultSet = call.execute();

while (true) {
    if (hasResultSet) {
        try (ResultSet rs = call.getResultSet()) {
            while (rs.next()) {
                // Read exact columns published by the routine.
                // Example: System.out.println(rs.getObject(1));
            }
        }
    } else {
        int updateCount = call.getUpdateCount();
        if (updateCount == -1) {
            // No more ResultSet or update count.
            break;
        }
        // If needed, record updateCount per business logic.
    }

    hasResultSet = call.getMoreResults();
}

// After processing intermediate results:
int finalPoints = call.getInt(2);
boolean pointsIsNull = call.wasNull();
String finalMessage = call.getString(3);
```

**Note:** The snippet above assumes a routine with `INOUT` at 2 and `OUT` at 3 like `adjust_points`, though that routine **does not emit a ResultSet** in the sample DDL. To verify multiple result sets in practice, create a separate procedure that actually contains `SELECT`. Not all DBMSs/drivers allow a procedure to emit every kind of result simultaneously in the same manner.

Do not treat `execute() == false` as an error: `false` only means the first result is **not** a `ResultSet`; it could be an update count or no such result. Similarly, do not confuse `getUpdateCount()` with an `OUT` parameter named "affected_rows."

## 8. How Do Procedure Return Values Differ from Function Return Values?

Some DBMSs have a vendor-specific mechanism for procedures to return a **status code**. For example, SQL Server supports an integer `RETURN` in stored procedures; how to call and register that value is defined by SQL Server and its JDBC driver conventions. Meanwhile, many DBMSs only use `OUT` parameters to return values from procedures.

Summary table:

| Mechanism | Concept | Retrieval from Java |
|---|---|---|
| Procedure `OUT` | A parameter that only returns data | `registerOutParameter(index, sqlType)`, then `getXxx(index)` |
| Procedure `INOUT` | Parameter that both receives input and returns output | `registerOutParameter` and `setXxx` at the **same index**, then `getXxx` |
| Stored function `RETURN` | The return value of the function | Usually `{? = call function(?)}`, registered at position 1 if driver supports it; or `SELECT function(?)` per DBMS |
| Vendor-specific procedure return status | DBMS-defined mechanism, not universal across procedures | Consult JDBC driver documentation; do not infer from `INOUT` |
| Result set from `SELECT` in routine | Row set with metadata and cursor | `execute()`, `getResultSet()`, `ResultSet.next()` |
| Update count from routine | Row count affected by a SQL operation as reported by the driver | `getUpdateCount()` or corresponding update-count mechanism |

If the business logic requires an **error code readable across any DBMS**, design the routine to use an `OUT p_status_code INTEGER` parameter with an explicit contract. Do not assume procedures in every DBMS have a return code or share the same `RETURN` semantics.

## 9. Controlling Transactions When a Routine Modifies Data

`CallableStatement` still runs on a JDBC `Connection`. If a routine modifies data with `INSERT`/`UPDATE`/`DELETE`, those changes must be evaluated under the **connection's transaction**, routine syntax, and DBMS rules.

Suppose a procedure `update_customer_points(?, ?, ?)` is defined by the application/DBA to **both update a points table** and return `INOUT` and `OUT`. This case has data side effects, unlike `adjust_points` in Section 3.

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;

// dataSource is already configured by the application.
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        int updatedPoints;
        String message;

        try (CallableStatement call = connection.prepareCall(
                "{call update_customer_points(?, ?, ?)}")) {

            call.registerOutParameter(2, Types.INTEGER);
            call.registerOutParameter(3, Types.VARCHAR);

            call.setLong(1, 42L);
            call.setInt(2, 80);

            call.execute();

            // If the routine returns a ResultSet/update count, handle per Section 7.
            updatedPoints = call.getInt(2);
            if (call.wasNull()) {
                throw new SQLException("Procedure did not return new points");
            }

            message = call.getString(3);
            if (message == null) {
                throw new SQLException("Procedure did not return a message");
            }

            // Validate business invariants before committing.
            if (updatedPoints < 0) {
                throw new SQLException("Invalid points value");
            }
        }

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
```

The example above **does not provide DDL** for `update_customer_points`; it demonstrates how to call a deployed routine whose contract allows modifying data. When used on a real DBMS, verify that the routine does not unexpectedly terminate the transaction and supports participating in the `Connection`'s transaction as expected.

**Important considerations:**

- By default, auto-commit may be enabled on a new connection per JDBC. To combine a routine call with other SQL statements in an atomic unit, disable auto-commit before the first write operation, if supported by the DBMS/driver.
- Having an `INOUT` parameter does **not** imply the routine modifies tables. A routine may only compute and return variables, as in `adjust_points`.
- If a routine executes DDL, commits, rolls back, or follows special transaction rules, the scope that the application can roll back depends on the DBMS. Do not assume `Connection.rollback()` always undoes everything done by the routine.
- `execute()` succeeding means the JDBC-level call completed normally; an `OUT p_status` message may still indicate a **business rejection**. The application must inspect the business status code before committing.
- If `commit()` throws a `SQLException` due to a lost connection, the commit outcome may be **indeterminate**. Use unique request keys, idempotency, and reconciliation if business logic requires retries; never automatically assume no changes were persisted.

## 10. Common Mistakes When Handling INOUT and RETURN

| Mistake | Consequence | How to Fix |
|---|---|---|
| Calling only `setInt(2, 80)` for an `INOUT` parameter | JDBC has no output declaration; getter may fail or yield no result. | Register `registerOutParameter(2, Types.INTEGER)` before `execute()`. |
| Calling only `registerOutParameter(2, ...)` without binding `INOUT` input | Routine does not receive required input value or driver reports missing parameter. | Bind input via `setXxx(2, value)` or `setNull(2, sqlType)`. |
| Using index 1 for a function return while still binding input at index 1 | Wrong positions; parameter values or types mismatch. | For `{? = call f(?)}`, output is at 1 and inputs start at 2. |
| Treating `execute() == false` as "routine failed" | A call returning no `ResultSet` can succeed completely. | Check exceptions, outputs, and business status instead of the boolean. |
| Calling `getInt` and treating 0 as a guaranteed value | SQL `NULL` is represented as 0. | Call `wasNull()` immediately after the getter. |
| Confusing output parameters with `ResultSet` | Missing row sets or reading OUT in the wrong order on order-sensitive drivers. | Use `getResultSet()/getMoreResults()` when the routine has intermediate results. |
| Registering `Types.VARCHAR` for an output that is actually `DECIMAL` | Driver may perform unpredictable conversions or throw an error. | Check the defined SQL type and use the matching `Types` constant. |
| Concatenating user input into the `CALL` string | SQL injection or syntax errors. | Only bind **values** via `?` placeholders and `setXxx`. |
| Treating a good procedure status as a committed transaction | OUT status and transaction state are two separate mechanisms. | With manual transactions, still call `commit()` after validation. |
| Immediately retrying after a connection-loss commit error | Risk of executing the business operation twice. | Design for idempotency, unique request IDs, and reconciliation. |
| Sharing a single `CallableStatement` across multiple threads | Bound values and outputs from concurrent calls collide; JDBC statements are generally not designed for concurrent sharing. | Each business thread should use its own statement and connection per pool/driver rules. |

### DBMS errors vs. business errors

Distinguish three categories:

1. **Technical errors:** `SQLException` caused by a missing routine, wrong signature, missing execution privilege, mismatched parameter type, broken connection, or constraint violation.
2. **Business errors:** the procedure executes cleanly from a technical standpoint but returns `OUT p_status_code = 2` meaning "insufficient points" per the defined contract.
3. **Transaction-state errors:** the routine or SQL ran, but `commit()` failed or its response was lost; do not assume a rollback occurred.

With `SQLException`, you can inspect `getSQLState()`, `getErrorCode()`, and the chained exceptions to diagnose the cause. Specific error codes depend on the driver/DBMS. Do not catch all `SQLException`s and return a generic "failed" status while forgetting to roll back when managing a transaction.

## 11. Safety Rules with Routines and Placeholders

`CallableStatement` retains the benefits of parameterized SQL for **values**:

```java
String sql = "{call adjust_points(?, ?, ?)}";

try (CallableStatement call = connection.prepareCall(sql)) {
    call.registerOutParameter(2, Types.INTEGER);
    call.registerOutParameter(3, Types.VARCHAR);
    call.setLong(1, customerId); // Do not concatenate customerId into the SQL string.
    call.setInt(2, currentPoints);
    call.execute();
}
```

However, `?` placeholders **cannot represent a procedure name or schema name**. If the application lets users choose a routine dynamically, use an **allowlist** of permitted routine names instead of concatenating arbitrary names from the request into SQL.

Stored routines execute under the DBMS's privilege rules. Beyond the `EXECUTE` privilege, evaluate data access privileges inside the routine, definer/invoker semantics, and protection of returned data per DBMS. Placing SQL inside a stored procedure does not automatically make all inputs inside the procedure safe; a routine that concatenates dynamic SQL itself can still be vulnerable.

## 12. Compatibility Across Database Systems

JDBC standardizes the Java-side API, but **stored routine definitions, invocation forms, and results** vary across database management systems.

| DBMS | What to Verify Before Deployment |
|---|---|
| **MySQL** | `CREATE PROCEDURE` syntax with `IN/OUT/INOUT`, `CREATE FUNCTION`, routine execution privilege metadata, how the driver handles OUT and function returns. |
| **PostgreSQL** | Difference between `CALL` procedures and `SELECT` functions; output/INOUT parameter mapping depending on PostgreSQL JDBC version, escape call mode, and routine signatures. |
| **SQL Server** | Procedures may have `OUTPUT` parameters and a return status; the driver must be called with compatible syntax, and multiple update counts/result sets can appear together. |
| **Oracle Database** | Procedures/functions in schemas or packages, `OUT/IN OUT` parameters, `REF CURSOR`, and proprietary data types; the driver may require special mappings. |
| **Other drivers** | Support for `CallableStatement`, named vs. positional output parameters, SQL types, multiple result sets, and routine metadata may differ. |

Some drivers support `registerOutParameter("p_points", Types.INTEGER)` and `getInt("p_points")`, but access by **name** is not uniformly supported. Using **positional indices** based on the routine contract is generally easier to verify when running across multiple drivers.

If unsure about signature details, consult DBMS documentation, read the routine definition provided by the DBA, or use `DatabaseMetaData.getProcedureColumns(...)` / `getFunctionColumns(...)` if supported by the driver. Metadata is not always complete or accurate, especially with overloaded names, packages, access privileges, or custom types.

**Do not assume** a `{call ...}` string works identically on every DBMS. It is a JDBC escape syntax; the driver is responsible for interpreting the call, and some systems have configuration options affecting how procedures/functions are translated.

## 13. Step-by-Step Practice

Work against a test database using simple routines with clear contracts. Procedure creation must be performed by an account granted the appropriate privileges.

### Exercise 1 — Reading INOUT after binding input

Create `adjust_points` following the MySQL example in Section 3, and call it with `customerId = 42` and `points = 80`. Expect the `INOUT` parameter to return `90` and the `OUT` parameter to return the message.

Try changing `setInt(2, 80)` to `setInt(2, 95)`; if the routine adds 10, the corresponding `INOUT` result must be `105`. Then intentionally omit `registerOutParameter(2, ...)`, note the error/driver behavior, and restore the correct code.

### Exercise 2 — Function return value

Create `points_tier` and call it via `{? = call points_tier(?)}`. Test `p_points = 99` and `p_points = 100`; expect `STANDARD` and `GOLD`.

Review the two placeholder positions: why must you call `registerOutParameter(1, Types.VARCHAR)` and `setInt(2, points)`? If your driver does not support function escape syntax, check how `SELECT points_tier(?)` works per your DBMS docs, and compare reading the result via `ResultSet`.

### Exercise 3 — Distinguishing `NULL` from 0

Call the procedure with `INOUT p_points = NULL` using `setNull(2, Types.INTEGER)`. Because the sample procedure uses `COALESCE`, it is expected to return `10`. Then replace the test routine with one that intentionally returns `NULL`, and read it using `getInt` and `wasNull` to see why checking `points == 0` alone is insufficient.

### Exercise 4 — A procedure with multiple results

Create a test procedure that emits a `SELECT`, updates a record in a test table, and sets an `OUT` parameter. Run `execute()`, loop through `getResultSet()`, `getUpdateCount()`, and `getMoreResults()` as in Section 7, and then read `OUT`. Note the order of result sets/update counts and any differences when switching drivers.

### Exercise 5 — Transactions and errors

Create a procedure that writes to a test table and returns a status. Call it over a connection with `setAutoCommit(false)`; test rolling back instead of committing and verify whether the table reverts to its previous state on your DBMS. Test the case where the procedure returns a business-rejection status without throwing `SQLException`, verifying that application logic **does not** commit by mistake.

### Exercise 6 — Verifying signatures and drivers

Using metadata, documentation, or the routine definition, build a table listing parameter names, positions, directions, SQL types, and bind/read calls. Intentionally use the wrong `Types` constant or wrong index in a test environment to recognize the errors. Never guess an `INOUT` type solely from a variable name or the expected return value.

## 14. Self-Check Questions

**1. For an `INOUT` parameter at position 2, why are both `setInt(2, ...)` and `registerOutParameter(2, Types.INTEGER)` needed?**

Because it is **a bidirectional parameter**: the routine needs an input value to process, and JDBC needs to know the output type so the application can read the result after execution.

**2. Why can't you rely on `execute() == true` to conclude that a procedure succeeded?**

`execute()` returns `true` when the first result is a `ResultSet`, which does not reflect business status. A call returning `false` can still have run successfully. Check exceptions, output status, and transaction state per the routine contract.

**3. In `{? = call points_tier(?)}`, where is the RETURN value positioned?**

Position **1**. The function's `IN` parameter is at position **2**.

**4. If `getInt(2)` returns 0, is it certain that the stored procedure returned the number 0?**

No. A SQL `NULL` value is also represented by 0 in primitive getters. You must call `wasNull()` immediately after `getInt(2)`.

**5. How do an OUT parameter and a `ResultSet` differ?**

`OUT` is the value of a registered parameter; `ResultSet` is a row set produced by a query result from the routine. They have separate APIs and lifecycles.

**6. If a procedure updates a table and returns status "OK", do you still need to call `commit()`?**

If the application disabled auto-commit and the DBMS lets the routine participate in the connection's transaction, you still must commit after checking all conditions. A routine status does not replace `Connection.commit()`.

**7. If `commit()` fails due to a network drop, can you immediately re-invoke the point-adding routine?**

Do not automatically retry before knowing whether the transaction was already persisted. An idempotency/reconciliation mechanism is needed to avoid adding points twice.

## 15. Checklist for Use in DAOs/Repositories

Before placing a routine call into a data-access layer, verify:

- **Routine contract:** do you know whether it is a procedure or function, along with every `IN/OUT/INOUT` parameter, its order, SQL type, and `NULL` behavior?
- **Bidirectional inputs:** is every `INOUT` both **bound as input** and **registered as output** at the same index before `execute()`?
- **Function return:** is the `RETURN` value registered at the right position (usually `1` in function escape syntax) and called in a driver-supported way?
- **Auxiliary results:** if the routine emits a `ResultSet` or update count, are they consumed before reading outputs for maximum compatibility?
- **Data types:** are the proper `Types`, `setXxx`, and `getXxx` used, and are primitive outputs checked with `wasNull()` when needed?
- **Security:** are data values bound with `?`, any dynamic routine names allowlisted, and execution privileges and internal dynamic SQL reviewed?
- **Transactions:** does the routine modify data or implicitly commit, how is business status handled, and which layer owns `Connection.commit()/rollback()`?
- **Compatibility:** has it been tested against the actual target DBMS, JDBC driver, and version rather than relying on a signature from another system?

**Key Takeaways:** `INOUT` both accepts an initial value and returns a new value **at the same parameter position**. With JDBC, call `registerOutParameter(index, sqlType)`, `setXxx(index, input)`, execute via `CallableStatement`, and then call `getXxx(index)` while checking for `NULL`. A function's `RETURN` value is a separate result and is usually read through the return slot in `{? = call ...}`; `ResultSet`, update counts, and `execute()` have distinct semantics. Everything must still respect SQL types, the routine contract, driver capabilities, and the `Connection`'s transaction boundaries.
