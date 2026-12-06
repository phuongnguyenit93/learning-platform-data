# Distinguishing Positional Parameters and Named Parameters in JDBC

## 1. The Problem to Solve

In JDBC, a Java application can invoke a **stored procedure** through `CallableStatement`. A procedure may have input (`IN`), output (`OUT`), or input-output (`INOUT`) parameters. When binding and reading these parameters, Java offers two main ways to reference them:

- **Positional parameters:** specifying parameter order with an integer, such as `setLong(1, customerId)`, `registerOutParameter(3, Types.INTEGER)`, and `getInt(3)`.
- **Named parameters:** specifying the parameter name declared by the procedure, such as `setLong("p_customer_id", customerId)`, `registerOutParameter("p_rows_changed", Types.INTEGER)`, and `getInt("p_rows_changed")`, **when supported by the driver and database**.

Both express the same intent: associating a Java value with a **formal parameter** of the procedure in the database. The differences lie in how parameters are identified, driver compatibility, coupling to the procedure signature, and error diagnostics.

This lesson belongs to the **Stored Procedures** chapter of the **JDBC** module, covering drivers, `DataSource`, `PreparedStatement`, `CallableStatement`, `ResultSet`, parameterized SQL, CRUD, connection management, transactions, and error handling. After this lesson, you will be able to:

1. Write procedure calls with `CallableStatement` using both **indices** and **names**.
2. Map `IN`, `OUT`, `INOUT`, and function return values correctly.
3. Distinguish **named parameters in the JDBC API** from **DBMS-specific SQL named arguments** and `?` placeholders.
4. Identify drivers that do not support named access, especially when targeting multiple DBMSs.
5. Choose an appropriate parameter-passing approach, preserve transactions, and write integration tests.

## 2. Practical Example: Customer Status Update Procedure

Suppose an application needs to call a procedure that updates a customer's status and returns the number of updated rows. The procedure has three parameters:

| Declaration Order | Name in DB | Mode | SQL Type | Meaning |
|---:|---|---|---|---|
| 1 | `p_customer_id` | `IN` | `BIGINT` | Customer key to update |
| 2 | `p_new_status` | `IN` | `VARCHAR(20)` | New status |
| 3 | `p_rows_changed` | `OUT` | `INTEGER` | Number of updated rows |

To provide a runnable example on a concrete DBMS, we use **MySQL** syntax below. Procedure definition syntax differs across PostgreSQL, Oracle, SQL Server, and MySQL; never copy this DDL verbatim to another DB assuming compatibility.

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL
);

INSERT INTO customers (id, status)
VALUES (101, 'PENDING'), (102, 'ACTIVE');
```

In a tool that supports changing the statement delimiter, such as the MySQL CLI, create the procedure:

```sql
DELIMITER //

CREATE PROCEDURE change_customer_status(
    IN p_customer_id BIGINT,
    IN p_new_status VARCHAR(20),
    OUT p_rows_changed INT
)
BEGIN
    UPDATE customers
    SET status = p_new_status
    WHERE id = p_customer_id;

    SET p_rows_changed = ROW_COUNT();
END //

DELIMITER ;
```

`DELIMITER` is a **MySQL client tool command**, not a SQL statement sent over JDBC. When running migrations via another tool, use the statement-splitting mechanism supported by that tool.

Call via JDBC escape syntax:

```sql
{call change_customer_status(?, ?, ?)}
```

The three `?` marks correspond to **three positions** in the procedure signature. Even when the application chooses `setXxx(String parameterName, ...)` overloads, the escape call string above still contains `?`; parameter names are passed through the **`CallableStatement` API**, not by manually replacing `?` with `:p_customer_id`.

## 3. Approach A: Positional Parameters

### 3.1. Indexing rules

For the procedure `change_customer_status(IN, IN, OUT)`, the position order is:

```text
Java CallableStatement:
{call change_customer_status( ?,               ?,             ? )}
                               1                2              3
                               |                |              |
                         p_customer_id     p_new_status    p_rows_changed
                               IN               IN            OUT
```

**Parameter indices in JDBC start at 1**, not 0. The index here is the **parameter position in the call**, not a Java array index.

Basic steps:

1. Create `CallableStatement` with `Connection.prepareCall(...)`.
2. Register each `OUT` or `INOUT` parameter via `registerOutParameter(index, sqlType)` before execution.
3. Bind `IN` parameters or the input side of `INOUT` via `setXxx(index, value)`.
4. Execute with `execute()` when the procedure can produce different result kinds.
5. Read `OUT` parameters after execution, checking `wasNull()` immediately after primitive getters if needed.

### 3.2. Complete Java example using DataSource

The Java 17+ code below calls the procedure defined above:

```java
import javax.sql.DataSource;
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;
import java.util.Objects;

public final class CustomerProcedureGateway {
    private static final String CALL_SQL =
            "{call change_customer_status(?, ?, ?)}";

    private final DataSource dataSource;

    public CustomerProcedureGateway(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public int changeStatusByPosition(
            long customerId, String newStatus
    ) throws SQLException {
        if (newStatus == null
                || newStatus.isBlank()
                || newStatus.length() > 20) {
            throw new IllegalArgumentException("newStatus is invalid");
        }

        try (Connection connection = dataSource.getConnection();
             CallableStatement call =
                     connection.prepareCall(CALL_SQL)) {
            call.registerOutParameter(3, Types.INTEGER);
            call.setLong(1, customerId);
            call.setString(2, newStatus);

            call.execute();

            int changed = call.getInt(3);
            if (call.wasNull()) {
                throw new SQLException(
                        "Procedure returned p_rows_changed = NULL");
            }
            return changed;
        }
    }
}
```

The example assumes `DataSource` is configured for a DB containing the procedure above. The method may return `0` if no customer matches the ID; `0` is **not** `NULL`. The application must decide whether finding no matching customer is a valid result or should trigger a business error.

`execute()` returns a `boolean` indicating whether the **first result** is a `ResultSet`. That `boolean` is **not** the value of `p_rows_changed`; to read the `OUT` result, you still must call `getInt(3)` after execution.

For procedures returning `ResultSet`s or multiple results as well, some drivers require processing/closing those results before reading `OUT` parameters. Check your driver contract; the example above only uses an update procedure with an `OUT` parameter.

### 3.3. Advantages and risks of positional indexing

The positional approach is usually direct, easy to understand, and practically well-supported across many JDBC drivers. It also avoids asking the driver to map **formal parameter names** to positions.

However, the code depends on parameter **order**:

```java
call.setLong(1, customerId);   // 1st IN
call.setString(2, newStatus);  // 2nd IN
call.registerOutParameter(3, Types.INTEGER); // 3rd OUT
```

If the DB changes the signature to `change_customer_status(IN p_new_status VARCHAR(20), IN p_customer_id BIGINT, OUT ...)`, the indices must be updated. If two swapped parameters share the same type such as `String`, the driver may not report an immediate error and the procedure receives swapped values. Therefore, treat the procedure signature as an **API contract** between Java and the database, backed by integration tests.

## 4. Approach B: Named Parameters

### 4.1. CallableStatement overloads

JDBC defines parameter-name-based methods:

```java
call.setLong("p_customer_id", customerId);
call.setString("p_new_status", newStatus);
call.registerOutParameter("p_rows_changed", Types.INTEGER);

// After execute():
int changed = call.getInt("p_rows_changed");
```

The name strings must correspond to the parameter names declared by the procedure (or the form recognized by the driver). For example, `p_customer_id` is the **IN parameter** name in the procedure signature, not a `ResultSet` column name.

**A very important caveat:** even though overloads taking `String parameterName` are part of the JDBC interface, some drivers **do not support** accessing procedure parameters by name or have restrictions on name resolution, case sensitivity, schemas, overloads, and metadata. Drivers may throw `SQLFeatureNotSupportedException` or another `SQLException`. Never promise that named-parameter code will run on every DB simply because the Java code compiles.

### 4.2. Named-parameter Java example

For direct comparison, keep the call string `{call change_customer_status(?, ?, ?)}` unchanged and replace positional calls with named calls:

```java
import javax.sql.DataSource;
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;

public final class NamedCustomerProcedureGateway {
    private final DataSource dataSource;

    public NamedCustomerProcedureGateway(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public int changeStatusByName(
            long customerId, String newStatus
    ) throws SQLException {
        String sql = "{call change_customer_status(?, ?, ?)}";

        try (Connection connection = dataSource.getConnection();
             CallableStatement call = connection.prepareCall(sql)) {
            call.registerOutParameter(
                    "p_rows_changed", Types.INTEGER);
            call.setLong("p_customer_id", customerId);
            call.setString("p_new_status", newStatus);

            call.execute();

            int changed = call.getInt("p_rows_changed");
            if (call.wasNull()) {
                throw new SQLException(
                        "Procedure returned p_rows_changed = NULL");
            }
            return changed;
        }
    }
}
```

This is an **example of using the JDBC API when the driver supports named access**, not a guarantee for all MySQL driver releases or other DBs. Before deploying in production, test with your exact JDBC driver version, metadata permission configuration, and target DB version.

Parameter names make code more self-documenting and can prevent positional mix-ups in well-supported environments. Yet they create coupling to **formal parameter names**: if a DBA renames `p_rows_changed` to `p_updated_count`, named Java code must be updated even though parameter order did not change.

### 4.3. Do not casually mix names and indices

Conceptually, a `CallableStatement` has overloads for both names and positions; however, interoperability, identification rules, and mapping overhead can depend on the driver. To make code easy to verify and maintain, **choose one consistent strategy** per call:

- By index: `setXxx(1, ...)`, `registerOutParameter(3, ...)`, `getXxx(3)`.
- By name: `setXxx("p_customer_id", ...)`, `registerOutParameter("p_rows_changed", ...)`, `getXxx("p_rows_changed")`.

Do not hardcode part by name and part by number just to "save typing," especially when a procedure's signature is evolving and every parameter must clearly reference the right slot.

## 5. Three Concepts Easily Confused

### 5.1. CallableStatement named parameters are not SQL `:name`

In standard JDBC, `PreparedStatement` normally binds values using **`?` and indices**:

```java
String sql = "SELECT * FROM customers WHERE id = ?";
PreparedStatement ps = connection.prepareStatement(sql);
ps.setLong(1, customerId);
```

The SQL string below is **not standard JDBC PreparedStatement named-placeholder syntax**:

```sql
SELECT * FROM customers WHERE id = :customerId
```

Some frameworks and libraries like Spring support named placeholders and translate them to JDBC, but that is a **library mechanism**, not a sign that `PreparedStatement.setLong("customerId", ...)` exists in the standard JDBC API.

`CallableStatement` is an interface **specific to procedures/functions**; it defines additional `setXxx(String parameterName, ...)` and `registerOutParameter(String parameterName, ...)` overloads. Do not infer from this that all plain SQL queries support named binding.

### 5.2. CallableStatement named parameters differ from SQL named arguments

Some DBs allow writing **named arguments** directly in SQL, such as the illustrative syntax:

```sql
-- Example of PostgreSQL named notation syntax for a function call.
SELECT some_function(
    arg_name => 123,
    flag => TRUE
);
```

This is **SQL dialect syntax**, where the server resolves argument names. It **does not automatically equate** to Java calling `CallableStatement.setInt("arg_name", 123)`.

If you write `SELECT some_function(arg_name => ?, flag => ?)` on a driver supporting that SQL form, the `?` placeholders are still bound by **`PreparedStatement` index**. Meanwhile, `setInt(String parameterName, ...)` is a `CallableStatement` mechanism that requires independent driver support.

Do not confuse a DB's named-argument syntax with a framework's `:arg` syntax. These three layers resolve parameter names in different places:

| Mechanism | Who Resolves the Name? | Example |
|---|---|---|
| `CallableStatement.setXxx("p_id", ...)` | JDBC driver and procedure metadata/execution | `call.setLong("p_customer_id", 101)` |
| Dialect SQL named argument | Database's SQL parser | `arg_name => ?` on supporting DBs |
| Framework named placeholder | Java-side library before sending SQL via JDBC | `:customerId` in a framework's supporting API |

### 5.3. OUT parameter names differ from ResultSet column names

`CallableStatement`'s `getInt("p_rows_changed")` retrieves an **OUT parameter**; `ResultSet`'s `rs.getInt("rows_changed")` retrieves a **column in a result row**. Although both take a `String`, the two operations differ in where values live, lifecycle, and SQL contract.

A procedure can return multiple `ResultSet`s and `OUT` parameters simultaneously. To read a column from a `ResultSet`, you must use the returned result set itself; you cannot substitute `CallableStatement.getXxx("column_name")` unless it is actually an OUT parameter name.

## 6. IN, OUT, and INOUT: Differences in Binding and Reading

| Parameter Mode | What Java Does Before `execute()` | What Java Does After `execute()` |
|---|---|---|
| `IN` | `setXxx(index/name, value)` | Usually not read back via `CallableStatement.getXxx(...)` |
| `OUT` | `registerOutParameter(index/name, sqlType)` | `getXxx(index/name)`; check null if needed |
| `INOUT` | **Both** `setXxx(...)` **and** `registerOutParameter(...)` for the same parameter | `getXxx(...)` reads the final value provided by the procedure |
| Function return value | `registerOutParameter` for the return slot per escape syntax | Read the return value after execution per driver-supported mechanism |

### 6.1. Positional INOUT example

Suppose a procedure `increase_value(INOUT p_current INTEGER, IN p_step INTEGER)` is defined in the DB using the appropriate dialect. After the call, `p_current` holds the sum of the initial value and `p_step`.

```java
try (CallableStatement call = connection.prepareCall(
        "{call increase_value(?, ?)}")) {
    call.registerOutParameter(1, Types.INTEGER);  // INOUT
    call.setInt(1, 10);                           // IN value of INOUT
    call.setInt(2, 5);                            // IN

    call.execute();

    int updated = call.getInt(1);                  // expected 15
    if (call.wasNull()) {
        throw new SQLException("p_current is NULL");
    }
}
```

`connection` is a `Connection` supplied by the caller; the example needs imports for `java.sql.CallableStatement`, `java.sql.Types`, and `java.sql.SQLException`. With the named approach on a supporting driver, the corresponding calls are `registerOutParameter("p_current", Types.INTEGER)`, `setInt("p_current", 10)`, `setInt("p_step", 5)`, and `getInt("p_current")`.

**Common error:** calling only `setInt` for an `INOUT` parameter while forgetting `registerOutParameter`, or registering `OUT` without binding an input value for `INOUT`.

### 6.2. SQL NULL and primitive getters

`CallableStatement.getInt(...)` returns `0` if the OUT value is SQL `NULL`; `getLong(...)` also returns `0` in the same situation. To distinguish `NULL` from a valid 0:

```java
int result = call.getInt(3);
if (call.wasNull()) {
    // The OUT parameter just read is SQL NULL.
}
```

`wasNull()` must be called immediately after the getter you want to check. For reference types such as `BigDecimal`, `String`, and `Date`, the getter can return `null` directly.

For SQL `NULL` input parameters, use `setNull(index, sqlType)` or `setNull(parameterName, sqlType)` if named access is supported. Do not arbitrarily substitute null with `0`, an empty string, or a default value if that alters business semantics.

### 6.3. Registering the right SQL type

`registerOutParameter(..., Types.INTEGER)` is not a promise that the driver will safely convert any value to `Integer`. Choose the `java.sql.Types` constant matching the OUT type declared by the procedure:

- `INTEGER` → `Types.INTEGER`, read via `getInt` or `getObject` with supported conversion.
- `BIGINT` → `Types.BIGINT`, read via `getLong`.
- `DECIMAL`/`NUMERIC` → `Types.DECIMAL`/`Types.NUMERIC`, read via `getBigDecimal` when decimal precision is needed.
- `VARCHAR` → `Types.VARCHAR`, read via `getString`.
- `DATE` → `Types.DATE`, convert to `LocalDate` per driver capability.

For types with scale, `registerOutParameter(..., sqlType, scale)` overloads may apply as required by the type/driver. Some DB-specific types, cursors, or complex structures may require dedicated APIs or type names.

## 7. Function Return Value Shifts Indices

In standard escape syntax for functions, the form is typically:

```sql
{? = call calculate_total(?)}
```

When using this form:

```text
{ ?      = call calculate_total( ? ) }
  |                              |
  1                              2
  |                              |
Return value                   IN argument
```

**Position 1 is the function's return value**, while the function's first input parameter sits at position 2 of `CallableStatement`. Do not confuse "the first input parameter" with "the first placeholder" in a function call.

```java
try (CallableStatement call = connection.prepareCall(
        "{? = call calculate_total(?)}")) {
    call.registerOutParameter(1, Types.DECIMAL); // return value
    call.setLong(2, orderId);                     // IN argument

    call.execute();

    BigDecimal total = call.getBigDecimal(1);
    if (total == null) {
        throw new SQLException("Function returned NULL");
    }
}
```

This snippet assumes `calculate_total` is a DB-compatible function already created beforehand, and `connection` and `orderId` exist; import `java.sql.*` and `java.math.BigDecimal`. Some DBs distinguish procedures and functions, using different call syntax and escape-support policies. For example, a driver may require a specific mode to translate `{call ...}` into `CALL` or `SELECT`. Test explicitly against the target DBMS.

For function returns, named access for the **return value itself** does not always have a formal name like `IN`/`OUT` parameters. Registering and reading the return value at **position 1** is usually clearer and more compatible; do not guess a name like `"returnValue"` if the driver does not document it.

## 8. Detailed Comparison of the Two Approaches

| Criterion | Positional | Named |
|---|---|---|
| Bind syntax | `setLong(1, id)` | `setLong("p_customer_id", id)` |
| OUT syntax | `registerOutParameter(3, Types.INTEGER)` | `registerOutParameter("p_rows_changed", Types.INTEGER)` |
| Code readability | Must inspect signature/constants to know what 1, 2, 3 mean | Expresses parameter meaning directly at the call site |
| Reordering parameters in signature | Easily requires updating Java indices | May be easier to maintain **if** the driver resolves names accurately and supports the new call |
| Renaming a parameter in DB | May be unaffected if indices/types/contract stay unchanged | Can break the call because the old name no longer exists |
| Actual driver support | Usually broader | Uneven; must be verified individually |
| Metadata dependency | Can bind by index even if parameter names are unpublished | May require the driver to look up name/mapping from DB or metadata |
| Fit for stored function return | Index 1 for return in common escape syntax | Return value may lack a reliable name |
| Performance cost | No caller-side name resolution step | May incur name lookup depending on driver; measure performance |
| Error risks | Index shift, type mismatch, missed OUT | Typo in name, case mismatch, unsupported driver, duplicate/ambiguous name |

**There is no absolute rule that named is always safer:** clear names improve readability, yet if the production driver does not support them, the call fails at runtime. **Nor is positional always easier to maintain:** signature changes can introduce subtle bugs if two parameters of the same type are swapped.

### 8.1. Practices to reduce order dependency

If you choose positional indices, define meaningfully named constants for positions:

```java
private static final int CUSTOMER_ID = 1;
private static final int NEW_STATUS = 2;
private static final int ROWS_CHANGED = 3;

// ...
call.setLong(CUSTOMER_ID, customerId);
call.setString(NEW_STATUS, newStatus);
call.registerOutParameter(ROWS_CHANGED, Types.INTEGER);
```

This is an excerpt inside a Java class, not global variables. Constants do not automatically fix bugs when the DB changes a signature, but they make code review and updates easier.

If using named access, centralize names into `String` constants and align them with the procedure-creation migration. Avoid hardcoding divergent names across multiple repositories.

## 9. Inspecting Signatures via Metadata: Useful Yet Limited

### 9.1. DatabaseMetaData.getProcedureColumns

JDBC provides `DatabaseMetaData.getProcedureColumns(catalog, schemaPattern, procedureNamePattern, columnNamePattern)` to query the DB about procedure parameters. The results may include columns such as `COLUMN_NAME`, `COLUMN_TYPE`, `DATA_TYPE`, `TYPE_NAME`, and `ORDINAL_POSITION`:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

static void printProcedureSignature(Connection connection)
        throws SQLException {
    DatabaseMetaData meta = connection.getMetaData();

    try (ResultSet columns = meta.getProcedureColumns(
            null, null, "change_customer_status", "%")) {
        while (columns.next()) {
            String name = columns.getString("COLUMN_NAME");
            int mode = columns.getInt("COLUMN_TYPE");
            int sqlType = columns.getInt("DATA_TYPE");
            int position = columns.getInt("ORDINAL_POSITION");

            System.out.printf(
                    "position=%d name=%s mode=%d sqlType=%d%n",
                    position, name, mode, sqlType);
        }
    }
}
```

Mode values are standardized via constants such as `DatabaseMetaData.procedureColumnIn`, `procedureColumnOut`, `procedureColumnInOut`, `procedureColumnReturn`, and `procedureColumnResult`. For functions, `getFunctionColumns(...)` provides a corresponding set of constants.

**Limitations to understand:**

- Databases and drivers may have different requirements for `catalog`, schema, metadata privileges, or case-sensitivity rules; the two `null` values in the example are not universally right for every environment.
- Some drivers do not publish complete parameters or are inconsistent about `ORDINAL_POSITION` for function returns, overloaded procedures, or special parameter types.
- Having name metadata **does not guarantee** the driver supports `CallableStatement.setXxx("name", ...)`.
- `CallableStatement.getParameterMetaData()` provides `ParameterMetaData` to query parameter count, mode, and types when supported; this API **has no standard method to retrieve parameter names**. Do not confuse it with `DatabaseMetaData.getProcedureColumns()`.

You can use metadata results to verify compatibility between Java and procedures at startup or in integration tests, while avoiding querying metadata on **every call** unnecessarily, as that adds round trips and driver overhead.

### 9.2. Verifying support on the real driver

`DatabaseMetaData` can report many SQL or DB capabilities, yet JDBC has no single standard flag proving that **all named-parameter overloads for a specific procedure will work**. The surest way is to run a minimal call:

1. Install the exact DB/driver version the application will run.
2. Create a test procedure with appropriate `IN`, `OUT`, and `INOUT` parameters.
3. Call by index and verify results with an independent `SELECT` query.
4. Call by name, testing `setXxx(String)`, `registerOutParameter(String)`, and `getXxx(String)`.
5. Test `NULL`, letter casing, schema, privileges, and behavior after a signature change.
6. Check the exception thrown if the driver does not support or cannot resolve a name.

If named access does not work, **falling back to index** should only be designed after confirming the same procedure has a clear positional contract. Never catch any `SQLException` and silently retry another way: the error could come from procedure logic that already partially executed or an indeterminate commit outcome.

## 10. Procedure Results and Transaction Ownership

### 10.1. A call can return multiple result types

`CallableStatement.execute()` can yield `ResultSet`s, update counts, multiple sequential results, and `OUT` parameters, depending on the procedure/driver. When a procedure produces multiple results, handle them with `getResultSet()`, `getUpdateCount()`, `getMoreResults()`, and driver rules.

Result-traversal skeleton (not tied to a specific procedure):

```java
boolean hasResultSet = call.execute();

while (true) {
    if (hasResultSet) {
        try (ResultSet rs = call.getResultSet()) {
            while (rs.next()) {
                // Read columns from this ResultSet.
            }
        }
    } else {
        int updated = call.getUpdateCount();
        if (updated == -1) {
            break; // no more results
        }
        // Handle update count per contract.
    }
    hasResultSet = call.getMoreResults();
}

// Read OUT parameters at the time permitted by the driver,
// after processing required results.
```

The snippet assumes `call` is a `CallableStatement` with bound/registered parameters, importing `java.sql.ResultSet`. Drivers and DBs vary widely in how procedure results are represented; do not infer that `execute() == false` means the procedure failed. It only says the **first result** is not a `ResultSet`.

**Result-column semantics and OUT parameters are independent.** `ResultSet` rows are read via `rs.getXxx(columnLabel)`; OUT parameters are read via `call.getXxx(index/name)`.

### 10.2. Stored procedures do not automatically guarantee an atomic transaction

If a procedure modifies data, whether called by index or by name, it runs within the transaction scope of the active **`Connection`**. Some procedures have internal transaction control or restrict calling inside a transaction, depending on the DB. Thus, when a caller needs to combine a procedure call with regular CRUD, check DB rules and share the same connection when allowed by the contract.

Example of a repository that only **borrows** a connection:

```java
public int changeStatus(
        Connection connection, long customerId, String status
) throws SQLException {
    try (CallableStatement call = connection.prepareCall(
            "{call change_customer_status(?, ?, ?)}")) {
        call.registerOutParameter(3, Types.INTEGER);
        call.setLong(1, customerId);
        call.setString(2, status);
        call.execute();

        int updated = call.getInt(3);
        if (call.wasNull()) {
            throw new SQLException("No updated row count");
        }
        return updated;
    }
}
```

This is an example method inside a declared repository class using imports `Connection`, `CallableStatement`, `SQLException`, `Types`. The method does not call `connection.commit()`, `rollback()`, or `close()`; the business layer owning the connection decides when to end the transaction.

If a procedure name is chosen dynamically, never concatenate untrusted input into SQL. The `?` placeholder only binds **parameter values**, not procedure names or SQL identifiers. Restrict procedure names via an allowlist or fixed configuration; also check execution privileges and the risk of unparameterized dynamic SQL **inside** the procedure.

## 11. Common Errors and How to Detect Them

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Binding parameter with index 0 | JDBC uses 1-based indexing | Use indices 1, 2, 3 matching call order |
| `getXxx(3)` does not return expected value | Missing `registerOutParameter`, wrong SQL type, or wrong order | Register OUT/INOUT before `execute()`, check signature |
| Reordering parameters breaks business logic | Java still binds by old indices | Update procedure and Java together, backed by integration tests |
| `setXxx("p_name", ...)` is rejected | Driver does not support named access or name cannot be resolved | Check driver support, metadata permissions, formal name; use index when appropriate |
| SQL containing `:param` fails | Confusing framework syntax with standard JDBC | Use `?` in JDBC SQL or the framework's dedicated API |
| Reading OUT via `ResultSet.getXxx` | Confusing OUT parameter with a result set column | Use `CallableStatement.getXxx` for OUT |
| Reading function return value at index 2 | Forgot the leading return placeholder in `{? = call ...}` | Register/read return at index 1 |
| `getInt` returns 0 when OUT is actually SQL NULL | Did not check `wasNull()` | Call `wasNull()` right after primitive getter |
| Procedure returns data yet `execute() == false` | First result is an update count | Check `getUpdateCount()` and `getMoreResults()` |
| Call fails after schema change | Signature/types/names/overloads or privileges changed | Sync migrations, metadata, and code; test on target DB |
| No Java error yet wrong data | Two `VARCHAR` parameters of the same type were swapped | Use constants, supported named access, validation, and behavioral tests |
| Retrying procedure causes duplicate updates | Connection drop occurred after DB may have executed | Design idempotency, transactions, and reconciliation instead of blind retries |

Do not catch `SQLException` and turn every failure into "invalid parameter." The driver can also return connection errors (SQLState class `08`), syntax/access rule errors (`42`), constraint errors (`23`), data errors (`22`), or DB-specific codes. When reporting errors, log a stable operation name, `SQLState`, vendor code, and root cause, avoiding leaking passwords or sensitive parameters in logs.

## 12. Testing and Practice

### 12.1. Mandatory test matrix

| Case | Action | Expected |
|---|---|---|
| Valid `IN` | Call procedure for an existing ID | DB updates the right row and OUT reports `1` |
| No matching record | Non-existent ID | OUT reports `0`; not confused with SQL NULL |
| Positional call | `setLong(1)`, `setString(2)`, `getInt(3)` | Result matches defined contract |
| Named call | `setLong("p_customer_id")` and named access APIs | Same result as positional **if driver supports it** |
| Typo in parameter name | `setLong("p_customerr_id", ...)` | Error is caught, no silent misbinding |
| Out-of-bounds index | `setLong(0, ...)` or index exceeding placeholder count | Driver reports invalid parameter error |
| Forgot to register OUT | Omit `registerOutParameter` | Error or contract-violating outcome; must be detected |
| OUT returns SQL NULL | Test procedure allows nullable OUT | `wasNull()` check works accurately |
| INOUT | Bind initial value then read final result | Output reflects modification accurately |
| Function return | Use `{? = call ...}` | Return at index 1, first IN at index 2 |
| Migration swaps parameter order | Swap two same-type parameters in test copy | Behavioral test detects misbound values |
| Different driver or missing metadata | Run same procedure on target driver/DB | Document supported features and fallback strategy |
| Procedure returns multiple results | Test procedure with mixed results | Properly traverses result sets/update counts and OUT |
| Called inside transaction | Same Connection for procedure and subsequent CRUD | Later step failure triggers rollback per DB rules |

Use a **test database** and the exact JDBC driver version planned for deployment rather than only mocking `CallableStatement`: mocks cannot validate real metadata, parameter names, call escape syntax, or `OUT` semantics.

### 12.2. Hands-on practice exercises

1. Create `change_customer_status` per Section 2 in a test DB; run `changeStatusByPosition(101, "ACTIVE")` and inspect `SELECT status FROM customers WHERE id = 101`.
2. Implement `changeStatusByName` using `p_customer_id`, `p_new_status`, `p_rows_changed`. If the driver does not support it, record the `SQLException` type and select positional fallback.
3. Change the procedure signature in the test environment: swap the order of the two IN parameters. Observe what happens to positional code vs. named code, noting that the SQL call string might also need changes depending on driver resolution.
4. Add a small procedure with `INOUT` and inspect before/after values. Try passing and receiving SQL `NULL` if allowed by the contract.
5. Run `DatabaseMetaData.getProcedureColumns(...)` to print parameter names, modes, and positions; compare with the actual signature and note any missing metadata.
6. Put the procedure call in a transaction with an `INSERT audit_log` on the same `Connection`, intentionally trigger an insert failure, and inspect data after rollback from an independent connection, per the DB's transaction capabilities.

## 13. Key Takeaways

- **Positional:** uses 1-based indices in `setXxx`, `registerOutParameter`, and `getXxx`; depends on parameter order in the procedure signature.
- **Named:** uses `CallableStatement.*(String parameterName, ...)` overloads; more readable yet depends on formal parameter names and **JDBC driver support**.
- **`IN` needs set**, **`OUT` needs register and get**, **`INOUT` needs set, register, and get**; use appropriate `java.sql.Types` and handle SQL NULL.
- **Function return** in `{? = call ...}` typically occupies position 1; the first IN parameter starts at position 2.
- **`CallableStatement` named parameters, SQL dialect named arguments, and framework named placeholders are three separate mechanisms.**
- **Metadata does not guarantee named access will run**; test directly against the exact DB, driver, schema, and privileges.
- **Transaction boundaries belong to `Connection`**, not to named or positional parameter methods; always maintain proper commit/rollback and reconciliation mechanisms.
