# Binding SQL NULL with the Appropriate Data Type in JDBC

## 1. Why does `NULL` need to be bound with the right type?

In **JDBC (Java Database Connectivity)**, Java applications send queries to a relational database through APIs such as `Connection` and `PreparedStatement`. An SQL statement can contain `?` placeholders; before execution, the application must pass **a value or SQL `NULL`** for each parameter.

SQL `NULL` represents a **missing or unknown value** in SQL semantics. It is not the number `0`, the empty string `""`, `false`, or a Java `null` keyword automatically understood as a single universal SQL type.

For example, the following columns may all accept `NULL` yet have very different types:

```sql
-- Illustrative schema; actual syntax may vary by DBMS.
CREATE TABLE employees (
    id BIGINT PRIMARY KEY,
    nickname VARCHAR(120),
    manager_id BIGINT,
    bonus_amount DECIMAL(12, 2),
    leave_date DATE
);
```

When an employee has no nickname, manager, bonus, or leave date yet, the application may want to store `NULL` in those columns. **The SQL type that the driver must use to bind `NULL` still needs to match the type of the target column or expression.**

This is the job of `PreparedStatement.setNull(parameterIndex, sqlType)`. The method provides both the parameter **position** and the **SQL data type code**, letting the driver know how to transmit the absent value.

```mermaid
flowchart LR
    A["Java application<br/>nickname = null"] --> B["PreparedStatement"]
    C["1: parameter position"] --> B
    D["Types.VARCHAR: SQL type"] --> B
    B --> E["JDBC driver<br/>encodes typed NULL"]
    E --> F[("DBMS<br/>VARCHAR column receives SQL NULL")]
```

**Guiding principle:** choose the type for `setNull` based on the **SQL type that the parameter represents**, not on the Java type of the null variable, because a Java `null` variable on its own conveys no SQL type.

## 2. Distinguishing three easily confused concepts

| Concept | Example | Meaning |
| --- | --- | --- |
| Java `null` | `String nickname = null;` | A Java reference variable not pointing to any object |
| SQL `NULL` | `UPDATE employees SET nickname = NULL` | An unknown or absent value in the SQL model |
| SQL type of a `NULL` parameter | `setNull(1, Types.VARCHAR)` | Tells the driver/DBMS which type the empty parameter belongs to |

With JDBC, avoid writing:

```java
// Not how JDBC parameters are bound:
statement.setString(1, "NULL");  // Sends the four-character string N-U-L-L.
statement.setString(1, "");      // Sends an empty string, not SQL NULL.
```

Storing an empty string may have DBMS-specific semantics: for instance, some DBMSs treat an empty character string as `NULL` for certain data types. Therefore, the application must distinguish a **business empty value** from **no value**, then use the binding method appropriate for the target DBMS.

## 3. Standard method: `PreparedStatement.setNull`

The primary signature:

```java
void setNull(int parameterIndex, int sqlType) throws SQLException;
```

- `parameterIndex` is the **`?` position**, counted from **1**, in order of appearance in the SQL statement.
- `sqlType` is a JDBC type code from `java.sql.Types`, such as `Types.VARCHAR`, `Types.BIGINT`, `Types.DECIMAL`, or `Types.DATE`.
- The method may throw `SQLException` if the index is invalid, the statement state is unsuitable, or the driver encounters an error binding the type.

Example updating a nickname to SQL `NULL`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;

public class EmployeeNickname {
    public static int clearNickname(Connection connection, long employeeId)
            throws SQLException {
        String sql = "UPDATE employees SET nickname = ? WHERE id = ?";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setNull(1, Types.VARCHAR);
            statement.setLong(2, employeeId);
            return statement.executeUpdate();
        }
    }
}
```

Here, the first `?` represents the `nickname VARCHAR(120)` column so `Types.VARCHAR` is used; the second is the ID so it is bound with `setLong`. The return value of `executeUpdate()` is the number of affected rows reported by the DBMS.

Do not use `Types.NULL` as a default choice for **every** column. That constant does not specify the actual type of the target parameter, and driver/DBMS type inference inside an arbitrary expression may not work as expected.

## 4. Table of common `java.sql.Types` mappings

| SQL Column / Expression Type | Commonly Suitable JDBC Type Code | Java Value When Present |
| --- | --- | --- |
| `CHAR`, `VARCHAR` | `Types.CHAR`, `Types.VARCHAR` | `String` |
| `NCHAR`, `NVARCHAR` | `Types.NCHAR`, `Types.NVARCHAR` | `String` |
| `BIGINT` | `Types.BIGINT` | `Long` / `long` |
| `INTEGER` / `INT` | `Types.INTEGER` | `Integer` / `int` |
| `SMALLINT` | `Types.SMALLINT` | `Short` / `short` |
| `DECIMAL(p,s)`, `NUMERIC(p,s)` | `Types.DECIMAL`, `Types.NUMERIC` | `BigDecimal` |
| `REAL`, `DOUBLE PRECISION` | `Types.REAL`, `Types.DOUBLE` | `Float`, `Double` |
| `BOOLEAN` or corresponding boolean type | `Types.BOOLEAN` / `Types.BIT` depending on schema | `Boolean` |
| `DATE` | `Types.DATE` | `LocalDate` or `java.sql.Date` |
| `TIME` | `Types.TIME` | `LocalTime` or `java.sql.Time` |
| `TIMESTAMP` | `Types.TIMESTAMP` | `LocalDateTime`, `Timestamp` per semantics |
| `TIMESTAMP WITH TIME ZONE` | `Types.TIMESTAMP_WITH_TIMEZONE` when supported | Usually `OffsetDateTime` |
| `BINARY`, `VARBINARY` | `Types.BINARY`, `Types.VARBINARY` | `byte[]` |
| `BLOB`, `CLOB` | `Types.BLOB`, `Types.CLOB` | Large binary/character data |
| `ARRAY`, `STRUCT`, DBMS-specific type | `Types.ARRAY`, `Types.STRUCT`, possibly `Types.OTHER` | Depends on SQL type and driver |

These mapping pairs are **guidelines for selecting types**, not a guarantee that every DBMS supports every JDBC code completely. In particular, `BOOLEAN`, timezone-aware temporal types, arrays, JSON/JSONB, UUID, enums, or user-defined structures must be checked against the schema, driver documentation, and target DBMS.

Concrete example:

```java
statement.setNull(1, Types.VARCHAR);  // nickname VARCHAR
statement.setNull(2, Types.BIGINT);   // manager_id BIGINT
statement.setNull(3, Types.DECIMAL);  // bonus_amount DECIMAL
statement.setNull(4, Types.DATE);     // leave_date DATE
```

This snippet assumes a `PreparedStatement` with at least four parameter positions matching the column order. You cannot bind by column name with this API: `PreparedStatement` uses `?` positions.

## 5. Binding both normal values and `NULL` in the same SQL statement

In real applications, a field may have a value in one request and be `null` in another. **Both branches** must be handled consistently.

Example updating employee information in the table declared in Section 1:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.time.LocalDate;

public final class EmployeeUpdater {
    public static int update(
            Connection connection,
            long employeeId,
            String nickname,
            Long managerId,
            BigDecimal bonusAmount,
            LocalDate leaveDate) throws SQLException {

        String sql = """
            UPDATE employees
            SET nickname = ?,
                manager_id = ?,
                bonus_amount = ?,
                leave_date = ?
            WHERE id = ?
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            if (nickname == null) {
                ps.setNull(1, Types.VARCHAR);
            } else {
                ps.setString(1, nickname);
            }

            if (managerId == null) {
                ps.setNull(2, Types.BIGINT);
            } else {
                ps.setLong(2, managerId);
            }

            if (bonusAmount == null) {
                ps.setNull(3, Types.DECIMAL);
            } else {
                ps.setBigDecimal(3, bonusAmount);
            }

            if (leaveDate == null) {
                ps.setNull(4, Types.DATE);
            } else {
                ps.setDate(4, Date.valueOf(leaveDate));
            }

            ps.setLong(5, employeeId);
            return ps.executeUpdate();
        }
    }
}
```

This is standard Java using JDBC; the snippet assumes `connection` is already open and the caller owns its lifecycle. `PreparedStatement` is closed via `try-with-resources`, while `Connection` is **not closed inside the helper** because it was passed in from outside.

Notable points:

1. The type passed to `setNull` matches the **SQL column type**; do not choose `VARCHAR` for everything just because data comes from a JSON request.
2. `Long`, `BigDecimal`, and `LocalDate` are reference types that can be Java `null`; primitive `long` cannot hold `null`.
3. When a value is present, use `setLong`, `setBigDecimal`, `setDate`, or the corresponding method to preserve data-type semantics.
4. `employeeId` is required, so it is bound directly with `setLong`.
5. The SQL has five `?` marks, so all **five parameters** must be set before execution.

**Update API semantics:** the example above treats Java `null` as a request to **write SQL `NULL` into the column**. If you are implementing HTTP PATCH, you must distinguish "property omitted" from "property sent with value null"; those two states cannot be represented by a single plain nullable variable.

## 6. Binding `NULL` via typed `setObject`

Besides `setNull`, JDBC provides `setObject` overloads that accept a target SQL type:

```java
// Using an int type code from java.sql.Types.
statement.setObject(1, null, Types.VARCHAR);

// JDBC 4.2: using the java.sql.JDBCType (SQLType) enum.
statement.setObject(2, null, java.sql.JDBCType.DECIMAL);
```

`JDBCType` is an implementation of `java.sql.SQLType`; overloads accepting `SQLType` were introduced in JDBC 4.2. Actual support depends on the JDK version and driver. For the simple task of **binding SQL `NULL`**, `setNull(index, Types.X)` is usually the most readable option.

Comparison:

| Call | Assessment |
| --- | --- |
| `setNull(1, Types.VARCHAR)` | Clear intent to bind a `VARCHAR` SQL `NULL` |
| `setObject(1, null, Types.VARCHAR)` | Has explicit SQL type; usable |
| `setObject(1, null, JDBCType.VARCHAR)` | Has explicit SQL type per JDBC 4.2; depends on driver support |
| `setObject(1, null)` | Missing specified SQL type; inference varies by driver/context, do not rely on it |
| `setString(1, null)` | Some drivers treat it as a string NULL; `setNull` expresses intent more clearly when explicitly setting NULL |
| `setString(1, "NULL")` | **Wrong intent:** stores the literal string `NULL` |

In certain SQL expressions, such as comparisons or functions taking parameters without clear type context, the DBMS may be unable to infer the type of `?`. Specifying an explicit SQL type tells the driver what to send, though the SQL must still satisfy the DBMS's type inference rules; sometimes an explicit SQL cast appropriate for the DBMS is also required.

## 7. `setNull` with `typeName` for specialized types

JDBC also defines:

```java
void setNull(int parameterIndex, int sqlType, String typeName)
        throws SQLException;
```

`typeName` supplies the SQL type name when distinguishing a **user-defined or DBMS-defined type**, such as a structured type, specialized type, or named type. Usage of type names and `Types` codes is driver-dependent; there is no single `typeName` value portable across all DBMSs.

Syntax illustration (not a built-in type name in every DBMS):

```java
// Only meaningful if the DBMS defines address_type
// and the driver supports binding NULL for that STRUCT type.
statement.setNull(1, Types.STRUCT, "address_type");
```

For types like PostgreSQL `uuid` / `jsonb`, named arrays, or custom types, verify the exact column type and binding method supported by your driver. Do not assume every custom type can use `Types.OTHER` or an arbitrary type name. If standard JDBC does not cover it, some drivers provide custom objects or APIs; consult the driver documentation.

## 8. SQL `NULL` in `WHERE`: `= ?` does not mean `IS NULL`

A common mistake is binding `NULL` to a parameter in `column = ?` and expecting rows where that column is `NULL`:

```sql
-- If ? is bound to SQL NULL, this condition will not select NULL rows.
SELECT id
FROM employees
WHERE manager_id = ?;
```

In SQL, `NULL` follows **three-valued logic**: `TRUE`, `FALSE`, and `UNKNOWN`. Comparing `manager_id = NULL` evaluates to `UNKNOWN`, even when the row's `manager_id` is also `NULL`. The `WHERE` clause only keeps rows where the condition evaluates to `TRUE`.

To find rows without a manager, use:

```sql
SELECT id
FROM employees
WHERE manager_id IS NULL;
```

To find rows that **have** a manager, use `IS NOT NULL`. Likewise, `NULL <> NULL` does not evaluate to `TRUE`; `COUNT(column)` ignores NULL values whereas `COUNT(*)` counts rows.

### 8.1. Choosing SQL based on filter input

If a filter parameter `managerId` means "when null, find employees with no manager", select **one of two SQL statements**:

```java
public static long countEmployees(
        Connection connection, Long managerId) throws SQLException {
    String sql = managerId == null
            ? "SELECT COUNT(*) FROM employees WHERE manager_id IS NULL"
            : "SELECT COUNT(*) FROM employees WHERE manager_id = ?";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        if (managerId != null) {
            ps.setLong(1, managerId);
        }
        try (ResultSet rs = ps.executeQuery()) {
            rs.next();
            return rs.getLong(1);
        }
    }
}
```

This example uses two **fixed SQL statements controlled by the application**, without concatenating input into SQL strings. Add imports for `java.sql.Connection`, `PreparedStatement`, `ResultSet`, and `SQLException` when placing it in a standalone file.

### 8.2. Do not confuse `NULL` as an assigned value with `NULL` in a condition

```sql
-- Valid if you want to set a column to NULL:
UPDATE employees SET manager_id = ? WHERE id = ?;

-- Not meaningful for finding rows with NULL manager_id via = comparison:
SELECT id FROM employees WHERE manager_id = ?;
```

In the first `UPDATE` statement, `setNull(1, Types.BIGINT)` has a clear purpose: **write NULL** to the column. In the second `SELECT` statement, binding NULL to `?` cannot replace `IS NULL`. The semantics of the **SQL position containing the parameter** determine the result, not just the bound type.

## 9. Default values, `NOT NULL`, and three-state updates

`setNull` only binds an SQL `NULL` value; it **does not omit the column** and **does not tell the DBMS to use DEFAULT**. For example:

```sql
CREATE TABLE notification_settings (
    account_id BIGINT PRIMARY KEY,
    locale VARCHAR(10) DEFAULT 'vi',
    email_opt_in BOOLEAN NOT NULL
);
```

With `INSERT INTO notification_settings(account_id, locale, email_opt_in) VALUES (?, ?, ?)`:

- Passing `setNull(2, Types.VARCHAR)` instructs the database to **store NULL** in `locale`, provided constraints allow it.
- **Omitting `locale` from the INSERT** lets the DBMS apply the column's DEFAULT definition.
- For `email_opt_in BOOLEAN NOT NULL`, `setNull(3, Types.BOOLEAN)` will be rejected by the DBMS if the constraint is enforced.

A partial-update API must distinguish:

| Request State | Typical Business Intent | Appropriate SQL Behavior |
| --- | --- | --- |
| Property not present | Keep existing value | Do not update that column |
| Property present with `null` | Clear value, if schema allows | `SET column = NULL` or `setNull` on parameter |
| Property present with a value | Write new value | Bind value with `setXxx` |

Do not assume a single nullable variable suffices to represent both "field not sent" and "field sent as null". Use a DTO with presence flags, a dedicated patch model, or a structure that preserves whether the field appeared.

## 10. Binding `NULL` for date/time, decimal, and special types

### 10.1. Date and time

Distinguish `DATE` (date), `TIME` (time), and `TIMESTAMP` (date-time) when selecting a `NULL` type:

```java
ps.setNull(1, Types.DATE);       // leave_date DATE
ps.setNull(2, Types.TIME);       // shift_start TIME
ps.setNull(3, Types.TIMESTAMP);  // scheduled_at TIMESTAMP
```

If the schema uses `TIMESTAMP WITH TIME ZONE` and the driver supports the corresponding JDBC 4.2 mapping, `Types.TIMESTAMP_WITH_TIMEZONE` may be required. Do not assume all timestamp types handle timezones identically across every DBMS.

### 10.2. Decimal numbers

For money or taxes, `DECIMAL(p,s)` is typically appropriate for data requiring exact decimal precision. When there is no bonus yet:

```java
ps.setNull(1, Types.DECIMAL);
```

When a value exists:

```java
ps.setBigDecimal(1, new java.math.BigDecimal("1250.75"));
```

`setNull` does not dictate column precision/scale. Those constraints are enforced by the data type and DBMS rules; the application still needs to validate ranges and business rules.

### 10.3. Array, JSON, UUID, and DBMS-defined data

Types such as `ARRAY`, `UUID`, JSON/JSONB, or enums may require specialized APIs and data types. For example, a DBMS might represent UUIDs with a dedicated type rather than `VARCHAR`; choosing `Types.VARCHAR` for a nullable parameter there may cause the driver or DBMS to reject it or require a cast.

The right approach is to identify the actual type in the schema, verify which `Types` codes and overloads the driver supports, and write a dedicated adapter if vendor-specific types must be handled. Do not blindly "try `Types.OTHER`" for everything.

## 11. Reading `SQL NULL` from `ResultSet` also must be done right

Binding `NULL` when **writing** and receiving `NULL` when **reading** are two separate tasks. JDBC has an important difference between primitive getters and object-returning getters:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT manager_id, bonus_amount FROM employees WHERE id = ?")) {
    ps.setLong(1, employeeId);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            long managerId = rs.getLong("manager_id");
            boolean managerIsNull = rs.wasNull();

            java.math.BigDecimal bonus =
                    rs.getBigDecimal("bonus_amount");

            System.out.println(managerIsNull
                    ? "No manager assigned"
                    : "Manager ID: " + managerId);
            System.out.println("Bonus: " + bonus);
        }
    }
}
```

If `manager_id` is SQL `NULL`, `getLong(...)` returns `0`; **only** `rs.wasNull()` immediately after that read distinguishes "missing value" from "actual value 0". `wasNull()` refers to the **most recently read column**, which is why in the example it is called before `getBigDecimal`.

For object getters like `getBigDecimal` or `getString`, SQL `NULL` is generally returned as Java `null`. JDBC also supports `getObject(..., Class<T>)` for certain types and drivers; check support if you want direct mapping to `Long`, `LocalDate`, or specialized types.

## 12. Common errors and root-cause diagnosis

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Driver reports unknown type for NULL parameter | Using `setObject(index, null)` or SQL lacks type context | Use `setNull(index, Types.X)`; check SQL type and add cast if needed |
| Type conversion error or `SQLException` during bind | `Types` code mismatches column or driver | Check schema, driver, and actual SQL type code |
| Column stores the string `"NULL"` | Passed string instead of SQL NULL | Use `setNull`, distinguish strings from missing values |
| Query returns no rows when matching NULL column | Used `WHERE column = ?` with a NULL parameter | Use `IS NULL` or SQL with the right semantics |
| `NOT NULL` violation | Attempted to bind NULL into a non-nullable column | Check inputs, schema, and business rules |
| DEFAULT value is not used | Explicitly bound NULL in INSERT | Omit the column or use `DEFAULT` per DBMS syntax |
| First parameter not bound as intended | Counted `?` from 0 or wrong order | Count from 1, bind all parameters before execute |
| Reading nullable column gives confusing 0 | Used `getInt/getLong` without `wasNull` | Call `wasNull()` immediately after that getter |
| Vendor types like UUID/JSONB reject `VARCHAR` | Custom type needs DBMS-specific binding/cast | Follow driver docs and actual schema |
| PATCH clears fields unintentionally | Confused "omitted" with "present as null" | Explicitly model three-state updates |

When JDBC throws a `SQLException`, inspect `getSQLState()`, `getErrorCode()`, and `getMessage()`, and log the **SQL type and parameter position** at a safe logging level. Avoid logging sensitive values or database credentials. Exact SQLState and error codes depend on the driver and DBMS.

## 13. A reliable workflow for binding nullable parameters

Before writing a `setNull` call, follow these steps in order:

1. **Determine the business meaning of null.** Is the field absent, cleared, or left unchanged?
2. **Check the column schema or SQL expression type.** For example, `BIGINT`, `DECIMAL`, `DATE`, or a custom DBMS type.
3. **Choose the matching `java.sql.Types` code.** Prefer `Types.BIGINT` for BIGINT, `Types.DECIMAL` for DECIMAL, `Types.DATE` for DATE.
4. **If the Java value is null, call `setNull`; otherwise call the matching `setXxx`.** Do not arbitrarily convert values to strings.
5. **Review `?` positions and SQL conditions.** Especially avoid `= ?` to match SQL NULL.
6. **Verify constraints and driver behavior with real scenarios.** Include NOT NULL, DEFAULT, vendor-specific types, and date/time values.

To keep code concise while keeping types explicit, you can write small helpers for common cases:

```java
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;

public final class NullableBindings {
    private NullableBindings() {}

    public static void setNullableLong(
            PreparedStatement statement, int index, Long value)
            throws SQLException {
        if (value == null) {
            statement.setNull(index, Types.BIGINT);
        } else {
            statement.setLong(index, value);
        }
    }

    public static void setNullableString(
            PreparedStatement statement, int index, String value)
            throws SQLException {
        if (value == null) {
            statement.setNull(index, Types.VARCHAR);
        } else {
            statement.setString(index, value);
        }
    }
}
```

The helper name reiterates the SQL type being bound. However, do not use `setNullableLong` for an `INTEGER` column just because Java holds the ID in a `Long`: **the SQL schema remains the source of truth for the parameter's data type**.

## 14. Self-check questions

**Question 1.** Column `manager_id BIGINT` is nullable; Java variable `Long managerId` is `null`. How should it be bound?

**Answer:** Call `statement.setNull(index, Types.BIGINT)` at the exact parameter position; if non-null, use `setLong(index, managerId)`.

**Question 2.** Does `setString(index, "NULL")` write SQL NULL?

**Answer:** No. That is a four-character string, distinct from SQL NULL. Use `setNull(index, Types.VARCHAR)` if the intent is a missing value.

**Question 3.** Why does `WHERE manager_id = ?` with an SQL NULL parameter fail to return rows where `manager_id IS NULL`?

**Answer:** Equality comparison with NULL yields `UNKNOWN` in SQL three-valued logic; use `IS NULL` to filter rows missing a value.

**Question 4.** A column has `DEFAULT 'vi'`. If an `INSERT` explicitly binds NULL, does the DBMS automatically apply DEFAULT?

**Answer:** Not by default. Binding NULL requests storing NULL. To use the default, omit the column from the insert column list or use appropriate `DEFAULT` syntax.

**Question 5.** Can `setObject(index, null)` be used for all data types?

**Answer:** Do not assume so. Lacking a target type can hinder type inference; prefer `setNull(index, Types.X)` or a `setObject` overload with an explicit SQL type.

**Question 6.** `rs.getInt("bonus_count")` returns 0. How do you tell whether it was SQL NULL or an actual 0?

**Answer:** Call `rs.wasNull()` immediately after that `getInt` call. It returns `true` if the column just read was SQL NULL.

## 15. Takeaway

**SQL NULL does not carry explicit data-type information from a Java `null` variable on its own.** In JDBC parameterized queries, `PreparedStatement.setNull(index, Types.X)` accurately conveys both the **empty value** and the **target SQL type**. Choose `Types` codes from the schema, use `setXxx` when a value is present, distinguish `IS NULL` from `= ?`, and verify DBMS constraints and `DEFAULT` behavior. These habits keep relational data access code accurate, readable, and less dependent on implicit driver type inference.
