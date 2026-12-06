# Binding IN Parameters and Registering OUT Parameters

## 1. Why Do Stored Procedures Need Two Ways to Handle Parameters?

In **JDBC**, a Java application can access a relational database using `Connection`, send SQL commands with `PreparedStatement`, and read data from `ResultSet`. When the database provides a **stored procedure**, the application can also invoke the procedure through `CallableStatement`.

Unlike a `SELECT` statement that returns multiple rows, a procedure can accept input data, execute multiple statements on the database side, and return results through **output parameters**. Therefore, when calling a procedure, we must clearly distinguish:

- **IN:** the application **binds a value** before calling. In JDBC, use methods such as `setLong()`, `setString()`, `setBigDecimal()`, `setNull()`, or `setObject()`.
- **OUT:** the procedure **assigns the return value**. The application must call `registerOutParameter()` with the **corresponding JDBC type before execution**, and then read it using `getString()`, `getBigDecimal()`, `getLong()`, or the appropriate getter method.
- **INOUT:** the same parameter position both receives an input value and returns an output value. The application must perform **both actions**: bind via `setXxx()` and register via `registerOutParameter()`.

Business example: an account-debiting procedure takes an **account ID and an amount** (IN), and returns the **balance after debit** and a **result code** (OUT). The application needs to read the result code to know whether the debit succeeded without guessing from output values.

After this lesson, you will be able to construct `{call ...}` calls, bind IN parameters at the right positions, register OUT parameters using `java.sql.Types`, handle `NULL`, read results after `execute()`, use INOUT, and distinguish OUT parameters from `ResultSet`. You will also know the differences to check across database management systems.

## 2. Three Parameter Modes and the Lifecycle of a Call

Suppose a procedure is declared with four parameters:

```sql
-- Illustrative signature (CREATE PROCEDURE syntax varies by DBMS):
debit_account(
    IN  p_account_id      BIGINT,
    IN  p_amount          DECIMAL(15,2),
    OUT p_balance_after   DECIMAL(15,2),
    OUT p_result_code     VARCHAR(24)
)
```

Parameter positions in JDBC start at **1**, not 0:

| Position | Name in Procedure | Mode | SQL Type | JDBC Operation |
|---|---|---|---|---|
| 1 | `p_account_id` | IN | `BIGINT` | `setLong(1, accountId)` |
| 2 | `p_amount` | IN | `DECIMAL(15,2)` | `setBigDecimal(2, amount)` |
| 3 | `p_balance_after` | OUT | `DECIMAL(15,2)` | `registerOutParameter(3, Types.DECIMAL)`; read with `getBigDecimal(3)` after call |
| 4 | `p_result_code` | OUT | `VARCHAR(24)` | `registerOutParameter(4, Types.VARCHAR)`; read with `getString(4)` after call |

Typical flow:

```mermaid
flowchart TD
    A["DataSource → Connection"] --> B["prepareCall('{call debit_account(?, ?, ?, ?)}')"]
    B --> C["Bind IN: setLong(1), setBigDecimal(2)"]
    C --> D["Register OUT: registerOutParameter(3, 4)"]
    D --> E["CallableStatement.execute()"]
    E --> F["Read OUT: getBigDecimal(3), getString(4)"]
    F --> G["Evaluate result and complete transaction"]
```

The order of calling `setXxx()` and `registerOutParameter()` can vary, as long as both are performed **before `execute()`**. More importantly, the parameter mode, ordinal position, and declared SQL type must match the procedure signature.

`CallableStatement` extends `PreparedStatement`, so it still uses `?` parameters instead of concatenating values directly into SQL. Parameterizing **values** does not allow passing arbitrary procedure names, table names, or SQL structures from user input.

## 3. Creating an Illustrative Stored Procedure on MySQL

To provide a runnable example, this section uses **MySQL 8.0**. Procedure declaration syntax differs across PostgreSQL, SQL Server, and Oracle; the Java code uses **standard JDBC** and must be verified against the driver in use.

Create the table and test data:

```sql
CREATE TABLE bank_accounts (
    id      BIGINT PRIMARY KEY,
    balance DECIMAL(15, 2) NOT NULL
);

INSERT INTO bank_accounts (id, balance)
VALUES (1001, 500.00);
```

The following procedure takes an account ID and an amount, deducting only when the amount is positive and the balance is sufficient. Both OUT parameters are always assigned values across execution branches.

```sql
-- MySQL CLI / mysql client; DELIMITER is a client tool directive,
-- not SQL sent through JDBC.
DELIMITER //

CREATE PROCEDURE debit_account(
    IN  p_account_id BIGINT,
    IN  p_amount DECIMAL(15, 2),
    OUT p_balance_after DECIMAL(15, 2),
    OUT p_result_code VARCHAR(24)
)
BEGIN
    SET p_balance_after = NULL;
    SET p_result_code = 'NOT_APPLIED';

    IF p_amount IS NULL OR p_amount <= 0 THEN
        SET p_result_code = 'INVALID_AMOUNT';
    ELSE
        UPDATE bank_accounts
        SET balance = balance - p_amount
        WHERE id = p_account_id
          AND balance >= p_amount;

        IF ROW_COUNT() = 1 THEN
            SELECT balance
            INTO p_balance_after
            FROM bank_accounts
            WHERE id = p_account_id;

            SET p_result_code = 'OK';
        END IF;
    END IF;
END //

DELIMITER ;
```

Purpose of each part:

1. `p_account_id` and `p_amount` are **IN**: the procedure uses them to identify the row to update and the amount to subtract.
2. `p_balance_after` and `p_result_code` are **OUT**: the procedure assigns results before returning.
3. `UPDATE ... WHERE balance >= p_amount` combines the balance check and deduction in **the same statement**, avoiding a separate read-then-write based on stale data.
4. `ROW_COUNT()` here is a MySQL function called immediately after `UPDATE` to check whether the statement affected exactly one row. Other procedures or DBMSs may use their own update-count mechanism.
5. `SELECT ... INTO p_balance_after` assigns an OUT variable inside the procedure; it is **not** a result set requiring Java to loop with `ResultSet.next()` to obtain the balance.
6. The procedure **does not `COMMIT` or `ROLLBACK` itself**, allowing the calling connection to decide transaction outcome per application policy.

Expected results on the initial data:

| Call | OUT Code `p_result_code` | OUT Balance `p_balance_after` | Data Effect |
|---|---|---:|---|
| Debit `120.00` from account `1001` | `OK` | `380.00` | Balance drops from `500.00` to `380.00` |
| Debit `600.00` when balance is only `380.00` | `NOT_APPLIED` | `NULL` | Balance unchanged |
| Debit negative amount or `NULL` | `INVALID_AMOUNT` | `NULL` | Balance unchanged |
| Account does not exist | `NOT_APPLIED` | `NULL` | No rows affected |

This table describes **sequential calls** on the test data. Actual values also depend on concurrent transactions, permissions, constraints, and data state at runtime.

## 4. Using `CallableStatement` to Bind IN and Register OUT

Java 17+ repository example using an application-configured `DataSource` and standard `java.sql` APIs:

```java
import java.math.BigDecimal;
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;
import java.util.Objects;
import javax.sql.DataSource;

public final class AccountRepository {
    private static final String DEBIT_CALL =
            "{call debit_account(?, ?, ?, ?)}";

    private final DataSource dataSource;

    public AccountRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public record DebitResult(String resultCode, BigDecimal balanceAfter) {}

    public DebitResult debit(long accountId, BigDecimal amount)
            throws SQLException {
        if (accountId <= 0) {
            throw new IllegalArgumentException("accountId must be positive");
        }

        try (Connection connection = dataSource.getConnection();
             CallableStatement call = connection.prepareCall(DEBIT_CALL)) {

            // IN: pass data at the exact position and SQL type.
            call.setLong(1, accountId);
            if (amount == null) {
                call.setNull(2, Types.DECIMAL);
            } else {
                call.setBigDecimal(2, amount);
            }

            // OUT: declare types beforehand so the driver prepares to read outputs.
            call.registerOutParameter(3, Types.DECIMAL);
            call.registerOutParameter(4, Types.VARCHAR);

            // Do not use execute()'s boolean result as a business status code.
            call.execute();

            // Only read OUT after executing the call.
            BigDecimal balanceAfter = call.getBigDecimal(3);
            String resultCode = call.getString(4);

            if (resultCode == null) {
                throw new SQLException("Procedure returned no result code");
            }
            switch (resultCode) {
                case "OK":
                    if (balanceAfter == null) {
                        throw new SQLException(
                                "Missing balance for successful debit");
                    }
                    break;
                case "NOT_APPLIED":
                case "INVALID_AMOUNT":
                    if (balanceAfter != null) {
                        throw new SQLException(
                                "Unexpected balance for rejected debit");
                    }
                    break;
                default:
                    throw new SQLException("Unknown procedure result code");
            }

            return new DebitResult(resultCode, balanceAfter);
        }
    }
}
```

Key takeaways:

- `connection.prepareCall(...)` returns a `CallableStatement`; the JDBC escape syntax `{call ...}` expresses a procedure call in JDBC and is translated by the driver to an appropriate syntax when supported.
- Parameter indices are **1, 2, 3, 4** according to their order in the call, not necessarily matching Java variable names.
- `setLong(1, ...)` and `setBigDecimal(2, ...)` bind the two IN parameters. `setNull(2, Types.DECIMAL)` passes SQL `NULL` with an explicit type when needed.
- `registerOutParameter(3, Types.DECIMAL)` and `registerOutParameter(4, Types.VARCHAR)` inform the driver that positions 3 and 4 provide outputs of those respective types.
- `execute()` runs the procedure. Its `boolean` return value indicates **whether the first result is a `ResultSet`**, not whether the procedure succeeded from a business perspective.
- `getBigDecimal(3)` and `getString(4)` read the OUT parameters **after** the call. Since `BigDecimal` and `String` are reference types, getters may return `null` if the OUT parameter is SQL `NULL`.
- The `try-with-resources` pattern closes both `CallableStatement` and `Connection`. With a pool, closing the connection typically returns it to the pool under the `DataSource` contract.

This example focuses on **binding and reading parameters**. To interpret results across a multi-step transaction, you must establish who owns commit/rollback. If the connection is obtained in default auto-commit mode and the procedure does not manage transactions itself, the statement may be committed upon completion according to DB/driver rules. Section 8 covers explicit transaction control.

## 5. JDBC Type Must Match SQL Type

`registerOutParameter(index, sqlType)` takes a type constant from `java.sql.Types`. This is the **SQL type of the OUT parameter**, not the Java type of the receiving variable.

| SQL Type in Procedure | Common IN Setter | OUT Registration | Reading OUT |
|---|---|---|---|
| `INTEGER` | `setInt(i, value)` | `Types.INTEGER` | `getInt(i)` |
| `BIGINT` | `setLong(i, value)` | `Types.BIGINT` | `getLong(i)` |
| `VARCHAR` | `setString(i, value)` | `Types.VARCHAR` | `getString(i)` |
| `DECIMAL(p,s)` | `setBigDecimal(i, value)` | `Types.DECIMAL` | `getBigDecimal(i)` |
| `BOOLEAN` | `setBoolean(i, value)` | `Types.BOOLEAN` | `getBoolean(i)` |
| `DATE` | `setDate(i, value)` | `Types.DATE` | `getDate(i)` |
| `TIMESTAMP` | `setTimestamp(i, value)` | `Types.TIMESTAMP` | `getTimestamp(i)` |
| `BLOB` | `setBlob(i, value)` if appropriate | `Types.BLOB` | `getBlob(i)` |

These examples show common types; some DBMSs store booleans as another type or have custom JSON, array, cursor, or structured types. Support depends on the driver.

### Numeric OUT parameters and `NULL`

Getters returning primitives such as `getInt()` or `getLong()` return `0` if the SQL value is `NULL`. To distinguish `NULL` from `0`, call `wasNull()` **immediately after that read**:

```java
call.registerOutParameter(3, Types.BIGINT);
call.execute();

long rawCount = call.getLong(3);
Long optionalCount = call.wasNull() ? null : rawCount;
```

Do not call another getter between `getLong(3)` and `wasNull()`, because `wasNull()` reflects the **most recently read** value.

With the reference type `BigDecimal`:

```java
BigDecimal balance = call.getBigDecimal(3);
if (balance == null) {
    // The third OUT parameter returned SQL NULL.
}
```

Do not use `double` to map money from `DECIMAL` because of floating-point precision error risks.

### Registering `DECIMAL` with scale

JDBC supports the overload:

```java
call.registerOutParameter(3, Types.DECIMAL, 2);
```

The third argument in this overload is **scale** (number of fractional digits), not precision (total number of digits). For `DECIMAL(15,2)`, the scale is `2`. Support and how scale is applied depend on the driver/DB; the application still needs to define rounding rules and validate output data when financial accuracy matters.

Recent JDBC versions include overloads accepting `SQLType` such as `JDBCType.DECIMAL`, though when broad compatibility with older drivers is required, `java.sql.Types` is the recognizable choice.

### Temporal OUT parameters

```java
call.registerOutParameter(4, Types.TIMESTAMP);
call.execute();
java.sql.Timestamp updatedAt = call.getTimestamp(4);
java.time.LocalDateTime time = updatedAt == null
        ? null : updatedAt.toLocalDateTime();
```

`LocalDateTime` carries no timezone. If the column represents an "absolute point in time," establish a consistent timezone/offset convention across DB, driver, and Java; do not infer a timezone from a `Timestamp` alone.

## 6. INOUT Parameters: Both `setXxx` and `registerOutParameter`

To clearly distinguish the three modes, consider a procedure that transforms a calculated value **without writing data to any table**:

```sql
-- MySQL CLI:
DELIMITER //

CREATE PROCEDURE subtract_fee(
    INOUT p_balance DECIMAL(15, 2),
    IN p_fee DECIMAL(15, 2)
)
BEGIN
    SET p_balance = p_balance - p_fee;
END //

DELIMITER ;
```

With `INOUT p_balance` at position 1, Java must **bind the initial value** and **register the output type** at the same position:

```java
import java.math.BigDecimal;
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.Types;

try (Connection connection = dataSource.getConnection();
     CallableStatement call =
             connection.prepareCall("{call subtract_fee(?, ?)}")) {

    BigDecimal balanceBefore = new BigDecimal("100.00");
    BigDecimal fee = new BigDecimal("3.50");

    call.setBigDecimal(1, balanceBefore);         // IN side of the INOUT parameter
    call.registerOutParameter(1, Types.DECIMAL);  // OUT side at the same position
    call.setBigDecimal(2, fee);                   // Pure IN

    call.execute();
    BigDecimal balanceAfter = call.getBigDecimal(1); // 96.50
}
```

If you only call `setBigDecimal(1, ...)`, the driver lacks the OUT declaration needed to retrieve output under the JDBC protocol. If you only call `registerOutParameter(1, ...)` without binding IN, the procedure will not receive the desired input value. INOUT must satisfy **both contracts**.

Do not use this sample procedure for real monetary calculations without validating `NULL`, negative numbers, scale, and balance limits. It only illustrates two-way parameter passing.

## 7. Distinguishing Procedure OUT from Function Return Values

A **stored function** has its own return value, distinct from a procedure's OUT parameter. Common JDBC escape syntax:

```java
// Conceptual example: assume DB has function calculate_fee(amount).
try (Connection connection = dataSource.getConnection();
     CallableStatement call = connection.prepareCall(
             "{? = call calculate_fee(?)}")) {

    call.registerOutParameter(1, Types.DECIMAL); // Return value
    call.setBigDecimal(2, new BigDecimal("200.00")); // IN
    call.execute();

    BigDecimal fee = call.getBigDecimal(1);
}
```

In this function syntax, **position 1 is the return value**, so the first IN parameter is at position 2. When using `{call procedure(?, ...)}`, there is no return slot before `call`, and numbering follows the parameter list directly.

Databases have their own rules regarding functions, procedures, parameter names, and calling via `CallableStatement`. Some systems like PostgreSQL distinguish sharply between `CALL` for procedures and `SELECT function(...)` for functions; JDBC drivers may also have specific escape syntax configurations. Check the calling mechanism supported by your driver rather than assuming all DBs work like the example.

### Named parameters

The `CallableStatement` interface also defines overloads such as:

```java
call.setBigDecimal("p_amount", amount);
call.registerOutParameter("p_balance_after", Types.DECIMAL);
```

This is an API example and **is not guaranteed to run on every driver or every procedure form**. Some drivers do not support named parameter calls, or the parameter name recognized by JDBC differs from the database's name. For applications needing portability, binding and registering **by index** as in the earlier examples is usually easier to control.

## 8. OUT and Transactions: When Is Work Considered Complete?

OUT is data returned by a procedure after execution; receiving `p_result_code = 'OK'` does not by itself prove that all changes have been **committed**. If the business flow involves multiple JDBC steps, you need to coordinate the transaction on the same `Connection`.

Suppose you want to call the procedure inside an application-managed transaction rather than auto-committing as soon as OUT is received. The following structure demonstrates **committing on OK** and **rolling back when the procedure rejects**:

```java
import java.math.BigDecimal;
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;

// Sketch of a service method body; dataSource is already configured.
try (Connection connection = dataSource.getConnection()) {
    boolean originalAutoCommit = connection.getAutoCommit();
    if (!originalAutoCommit) {
        throw new SQLException("Example expects a new auto-commit connection");
    }
    connection.setAutoCommit(false);
    boolean transactionEnded = false;

    try {
        String code;
        try (CallableStatement call = connection.prepareCall(
                "{call debit_account(?, ?, ?, ?)}")) {

            call.setLong(1, accountId);
            call.setBigDecimal(2, amount);
            call.registerOutParameter(3, Types.DECIMAL);
            call.registerOutParameter(4, Types.VARCHAR);
            call.execute();
            code = call.getString(4);
        }

        if ("OK".equals(code)) {
            connection.commit();
        } else if ("NOT_APPLIED".equals(code)
                || "INVALID_AMOUNT".equals(code)) {
            connection.rollback();
        } else {
            throw new SQLException("Unexpected procedure result");
        }
        transactionEnded = true;

    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
            transactionEnded = true;
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    } finally {
        if (transactionEnded) {
            connection.setAutoCommit(originalAutoCommit);
        }
    }
}
```

In a real system, this code should reside inside a method with validated inputs, explicit handling of OUT values, and reconciliation if `commit()` fails. The snippet assumes the connection is not inside a framework-managed transaction and the procedure does not commit itself.

If `commit()` throws an error due to a lost connection, **the commit state may be indeterminate**; calling rollback in the catch block does not guarantee undoing a commit that already completed on the server. For financial transactions, use an operation identifier, duplicate-execution prevention constraints, and reconciliation rather than unconditional retries.

If `rollback()` fails, do not blindly re-enable auto-commit on a connection that might still hold an unfinished transaction, because some drivers commit when switching auto-commit back on. Let the transaction manager or connection pool handle unhealthy connections according to their contract.

**Rule:** OUT parameters describe the procedure's result; the service layer determines **business success** based on OUT values, business rules, and the transaction outcome.

## 9. When a Procedure Also Returns a `ResultSet` or Update Count

Not every stored procedure has only OUT parameters. A procedure may return rows from `SELECT`, update counts, or multiple consecutive result sets. `CallableStatement.execute()` can still be used, but you must distinguish the result channels:

| Channel | How to Retrieve in JDBC | Meaning |
|---|---|---|
| IN | `setXxx(index, value)` before execute | Data passed into the procedure |
| OUT/INOUT | `registerOutParameter()` before execute; `getXxx(index)` after execute | Data returned via parameters |
| `ResultSet` | `getResultSet()` and `rs.next()` | Rows returned from a query inside the procedure |
| Update count | `getUpdateCount()` | Row count reported by the driver for an update result |
| Next result | `getMoreResults()` | Advances to the next result set/update count |

The following result-traversal snippet can be placed after binding IN, registering OUT, and preparing `CallableStatement`:

```java
import java.sql.ResultSet;
import java.sql.SQLException;

boolean hasResultSet = call.execute();

while (true) {
    if (hasResultSet) {
        try (ResultSet rs = call.getResultSet()) {
            while (rs.next()) {
                // Read columns, map each row to a Java object.
            }
        }
    } else {
        int count = call.getUpdateCount();
        if (count == -1) {
            break; // No more update counts or result sets.
        }
        // Handle update count according to business rules.
    }
    hasResultSet = call.getMoreResults();
}

// After processing all results, read the registered OUT parameters.
String code = call.getString(4);
```

Many drivers allow reading OUT immediately after `execute()`; some environments require consuming or closing all `ResultSet` objects before accessing OUT parameters. Reading OUT after draining all results is a prudent choice when a procedure has multiple outputs. The `debit_account` procedure in the main example only uses `SELECT ... INTO` and does not actively return a row set to Java.

Be sure not to confuse `execute() == false` with "procedure failed": `false` only indicates that the first result is **not a `ResultSet`**. If the procedure returns an update count or no result set, `false` can still accompany valid OUT parameters.

## 10. Common Mistakes When Binding IN and Reading OUT

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Unbound parameter error | Missing `setXxx()` for IN or the IN side of INOUT | Check all positions and bind order |
| Cannot read OUT | Forgot `registerOutParameter()` | Register correct position/type before `execute()` |
| Reads wrong value | Mistakenly used 0-based index or missed function return slot | Compare against procedure signature and call syntax |
| Type-related `SQLException` | `registerOutParameter` mismatches SQL type or driver lacks conversion | Use appropriate `Types`; check driver docs |
| `NullPointerException` or lost null distinction | OUT returned `NULL` but code assumed a value | Check null; call `wasNull()` for primitive getters |
| Reading OUT before calling | Procedure has not executed yet | Read OUT only after `execute()` or appropriate `executeUpdate()` |
| Mistaking `execute() == false` for an error | `boolean` only indicates the first result's kind | Read OUT or result sets/update counts with the right API |
| Missing results when procedure has multiple `SELECT`s | Read only one `ResultSet` and ignored the rest | Loop using `getMoreResults()` and `getUpdateCount()` |
| Incompatibility across DBs | Procedure syntax, types, parameter names, and escape calls differ | Check DB/driver docs and test on target environment |
| Procedure reports `OK` but another app does not see data | Transaction not committed or different isolation level | Check commit/rollback boundaries and isolation |
| Monetary OUT value is inaccurate | Used `double` or inconsistent rounding | Use `BigDecimal` and specify scale clearly |
| Errors hidden or data leaked | Logged raw SQL, IN values, or sensitive exception messages | Log operation code, SQLState, and validated parameter types; never log secrets |

### Handling `SQLException` safely

`CallableStatement` can throw `SQLException` when the signature is wrong, parameter types mismatch, `EXECUTE` privilege is missing, constraints are violated, or an error occurs inside the DB. For diagnostics:

```java
try {
    call.execute();
} catch (SQLException error) {
    String sqlState = error.getSQLState();
    int vendorCode = error.getErrorCode();
    // Log controlled details: fixed operationId, SQLState,
    // vendorCode, and parameter types. Do not write bound values or
    // verbatim error.getMessage() to shared logs.
    throw error;
}
```

`SQLState` and vendor error codes help classify failures, though they are not enough to automatically retry every case. If an error occurs inside a transaction, the caller must manage rollback; never swallow the exception and return a success status.

### Parameter typing is not access control

Even though `CallableStatement` uses `?`, you must still verify that the user is authorized to act on the selected account or data. A procedure running in the DB may execute under privileges different from the caller's, depending on `DEFINER`/`INVOKER` configuration or the DBMS's equivalent mechanism. Never pass an arbitrary ID assuming parameterized statements automatically enforce authorization.

## 11. Verification Exercises

Use a test MySQL instance and compatible JDBC driver to perform the following:

1. **Successful debit.** Insert account `1001` with balance `500.00`. Call `debit(1001, new BigDecimal("120.00"))`; verify `resultCode = "OK"`, `balanceAfter = 380.00`, and the DB balance is updated after commit.
2. **Insufficient balance.** Next, debit `600.00`. Verify OUT is `NOT_APPLIED` and `NULL`, and the balance remains `380.00`. A call can execute validly even when no row matches the condition.
3. **Invalid input.** Call with `amount = null` or a negative number. Confirm the IN parameter is bound with the proper type and the procedure returns `INVALID_AMOUNT`.
4. **Non-existent account.** Call with a type-valid ID that has no matching row. Evaluate why `NOT_APPLIED` occurs instead of assuming "insufficient balance."
5. **Forgetting to register OUT.** In a test environment, omit `registerOutParameter(3, Types.DECIMAL)` and try reading position 3; observe the error or driver behavior, then restore the correct code.
6. **Wrong order.** Intentionally swap setter positions or register the wrong type to see why the parameter mapping table must match the procedure signature.
7. **INOUT.** Call `subtract_fee` with `100.00` and `3.50`. Confirm `getBigDecimal(1)` returns `96.50` after both setting and registering position 1.
8. **Transaction control.** Run the debit call on a connection with `autoCommit = false`, read OUT, and call `rollback()` instead of `commit()`. Confirm the balance reverts to its pre-call state, provided the procedure and DB support rollback as in the example.
9. **Driver testing.** If switching to another DBMS, write the equivalent procedure in native syntax and test `prepareCall()`, `registerOutParameter()`, `NULL` values, `DECIMAL` scale, named parameter support, and additional result sets.

### Self-Assessment Questions

- Why must the two OUT parameters at positions 3 and 4 be type-registered before calling `execute()`?
- For an INOUT parameter, why is calling only `setBigDecimal()` insufficient?
- Does `execute()` returning `false` prove that the procedure failed?
- When an integer OUT parameter returns SQL `NULL`, how do you distinguish it from `0`?
- Why might a `{? = call ...}` function start binding IN parameters at position 2?
- If a procedure returns `OK` but the transaction is rolled back, is the data persisted permanently?

### Key Takeaways

In JDBC, **IN is bound with `setXxx()`, OUT is declared with `registerOutParameter()`, and INOUT requires both operations on the same parameter position**. After `CallableStatement.execute()`, read OUT using the appropriate getter and handle `NULL` properly. Number parameters starting from 1, choose `Types` matching the DB signature, distinguish OUT from `ResultSet` and function return values, and control transactions before considering business work complete. Combine these steps with `DataSource`, parameterized SQL, result validation, and `SQLException` handling to call stored procedures cleanly, safely, and verifiably with JDBC.
