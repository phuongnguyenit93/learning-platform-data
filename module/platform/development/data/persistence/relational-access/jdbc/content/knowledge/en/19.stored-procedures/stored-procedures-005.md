# Choosing the SQL Type When Registering Output Parameters

## 1. Why Does `CallableStatement` Need to Know Output Parameter Types?

In **JDBC**, a Java application does not only run `SELECT`, `INSERT`, `UPDATE`, or `DELETE` statements via `PreparedStatement`. When it needs to invoke a **stored procedure**, the application can use `CallableStatement` to pass input parameters (`IN`), receive output parameters (`OUT`), or pass and receive on the same parameter (`INOUT`).

A procedure can compute order statistics and return an **order count** and a **total amount**. These two results do not have to appear inside a `ResultSet`: they can be returned directly through `OUT` parameters. Before execution, JDBC must be informed of the **expected SQL type of each OUT parameter**:

```java
try (CallableStatement call =
         connection.prepareCall("{call read_paid_summary(?, ?, ?, ?)}")) {
    call.setLong(1, customerId);                  // IN BIGINT
    call.registerOutParameter(2, Types.BIGINT);   // OUT BIGINT
    call.registerOutParameter(3, Types.DECIMAL);  // OUT DECIMAL
    call.registerOutParameter(4, Types.BIGINT);   // OUT BIGINT nullable

    call.execute();

    long count = call.getLong(2);
    BigDecimal total = call.getBigDecimal(3);
    long lastId = call.getLong(4);
    Long lastOrderId = call.wasNull() ? null : lastId;
}
```

The illustrative snippet assumes `connection`, `customerId`, and relevant `import` statements are present; a complete example appears in Section 5.

**Core point:** the second argument must be registered with the SQL type matching the **procedure declaration**, not the type a developer wants to display in the UI. On some drivers, choosing the wrong type can cause conversion errors, loss of fractional digits, numeric overflow, or unexpected returned data.

## 2. Distinguishing Parameter Modes and Operations

Suppose a procedure has the signature:

```sql
-- Illustrative signature; CREATE PROCEDURE syntax varies by DBMS.
read_paid_summary(
    IN  p_customer_id BIGINT,
    OUT p_order_count BIGINT,
    OUT p_total DECIMAL(18, 2),
    OUT p_last_order_id BIGINT
)
```

Each `?` placeholder in `{call ...}` corresponds to a **1-based parameter position**. With `CallableStatement`:

| Mode | Before Execution | After Execution |
| --- | --- | --- |
| `IN` | Bind value with `setLong`, `setString`, `setBigDecimal`, ... | Usually not read back via OUT getters |
| `OUT` | Register type with `registerOutParameter` | Read with `getLong`, `getBigDecimal`, `getString`, ... |
| `INOUT` | **Both bind** input value **and register** output type | Read the new value from the same registered position |
| Function return value via JDBC escape | Register the first position in `{? = call ...}` | Read the return value at position 1 |

For example, an `IN` parameter of type `BIGINT` uses `setLong(1, id)`. An `OUT` parameter of type `DECIMAL(18,2)` uses `registerOutParameter(3, Types.DECIMAL)`. If it is `INOUT`, **both** `setXxx` and `registerOutParameter` must be called before `execute()`.

Notes:

- **Do not call `getXxx` to read OUT before `execute()`.**
- **Do not use `setNull` instead of `registerOutParameter`.** `setNull` passes a `NULL` input; registering OUT is a separate operation.
- **Do not guess OUT types from display column names.** Check the actual procedure signature or the DBMS contract documentation.
- `CallableStatement` extends `PreparedStatement`, yet regular `SELECT` queries do not need `registerOutParameter`.

## 3. Choosing `java.sql.Types` or `java.sql.JDBCType`?

JDBC offers two common ways to represent standard SQL types:

1. **`java.sql.Types`**: a set of `int` constants such as `Types.INTEGER`, `Types.VARCHAR`, `Types.DECIMAL`, `Types.TIMESTAMP`.
2. **`java.sql.JDBCType`**: an enum implementing the `SQLType` interface, such as `JDBCType.INTEGER`, `JDBCType.DECIMAL`, `JDBCType.REF_CURSOR` (JDBC 4.2+).

The two corresponding registration forms:

```java
import java.sql.CallableStatement;
import java.sql.JDBCType;
import java.sql.Types;

// Variable call represents a prepared CallableStatement.
call.registerOutParameter(2, Types.BIGINT);

// JDBC 4.2+ variant: driver must support the SQLType overload.
call.registerOutParameter(3, JDBCType.DECIMAL);
```

Important `registerOutParameter` overloads:

| Method | When to Use |
| --- | --- |
| `registerOutParameter(int index, int sqlType)` | Most common, uses `Types` constants |
| `registerOutParameter(int index, int sqlType, int scale)` | Adds scale for decimal types such as `DECIMAL`/`NUMERIC` |
| `registerOutParameter(int index, int sqlType, String typeName)` | User/DBMS-defined SQL types requiring a type name |
| `registerOutParameter(int index, SQLType sqlType)` | Uses `JDBCType` or custom `SQLType`, depending on driver support |
| `SQLType` variants with `scale`/`typeName` | Analogous to the `int` overloads when supported by the driver |
| `registerOutParameter(String name, ...)` | Registers by parameter name, dependent on DBMS/driver |

In multi-DBMS projects or when older drivers must be supported, `Types` is a more practically compatible choice. The presence of the `JDBCType` enum in the JDK **does not guarantee** that a driver implements the `SQLType` overloads; some drivers throw `SQLFeatureNotSupportedException`. Test on the exact driver version being deployed.

Each `sqlType` here represents the **SQL type of the OUT parameter**, not `java.sql.Types.JAVA_OBJECT` merely because Java wants to read it with `getObject()`.

## 4. Type Selection Table for Common OUT Results

The registered type should follow the stored procedure's actual declaration. The table below offers a starting point and does not replace checking the dialect and driver:

| OUT Type Declared in DBMS | Typical `Types` Constant | Common Getter | What to Watch For |
| --- | --- | --- | --- |
| `SMALLINT` | `Types.SMALLINT` | `getShort` / `getObject` | Can be `NULL`; avoid overflowing `short` |
| `INTEGER` / `INT` | `Types.INTEGER` | `getInt` | Do not use for values that may exceed `int` |
| `BIGINT` | `Types.BIGINT` | `getLong` | Large `COUNT` values and IDs should use `long` when schema allows |
| `DECIMAL(p,s)` / `NUMERIC(p,s)` | `Types.DECIMAL` / `Types.NUMERIC` | `getBigDecimal` | Preserves appropriate precision and scale |
| `REAL` / `FLOAT` / `DOUBLE` | `Types.REAL` / `Types.FLOAT` / `Types.DOUBLE` | `getFloat` / `getDouble` | Approximate values; unsuitable for exact currency |
| `CHAR(n)` / `VARCHAR(n)` | `Types.CHAR` / `Types.VARCHAR` | `getString` | Verify Unicode, charset, and length |
| `NCHAR` / `NVARCHAR` | `Types.NCHAR` / `Types.NVARCHAR` | `getNString` / `getString` | Requires DBMS/driver support for national character types |
| `BOOLEAN` | `Types.BOOLEAN` | `getBoolean` / `getObject` | Some DBMSs replace boolean with `BIT` or numeric types |
| `DATE` | `Types.DATE` | `getDate` / `getObject` | Carries no time-of-day; align mapping conventions |
| `TIME` | `Types.TIME` | `getTime` / `getObject` | No timezone by default |
| `TIMESTAMP` | `Types.TIMESTAMP` | `getTimestamp` / `getObject` | Distinguish from timestamp with offset |
| `TIMESTAMP WITH TIME ZONE` | `Types.TIMESTAMP_WITH_TIMEZONE` | `getObject` with appropriate time type | Support and semantics depend on DBMS/driver |
| `VARBINARY` | `Types.VARBINARY` | `getBytes` | Binary data differs from encoded text |
| `BLOB` / `CLOB` | `Types.BLOB` / `Types.CLOB` | `getBlob` / `getClob` | Manage LOB resources when required by the driver |
| `ARRAY` | `Types.ARRAY` | `getArray` | Not supported by every DBMS |
| `SQLXML` | `Types.SQLXML` | `getSQLXML` | Handle and free the object properly |
| Cursor OUT | `Types.REF_CURSOR` | `getObject`, sometimes cast to `ResultSet` | Only when DBMS/driver supports JDBC REF CURSOR |
| DBMS-proprietary SQL type | Possibly `Types.STRUCT`, `Types.OTHER`, or vendor type | `getObject`/driver API | Requires DBMS docs, type name, and conversion rules |

### Common mistakes that cause bugs

- If a procedure declares `OUT p_count BIGINT`, even if Java only needs to display a small number, register `Types.BIGINT` and read `getLong`; **do not pick `Types.INTEGER` based on UI needs**.
- `DECIMAL(18,2)` is exact decimal; do not register it as `Types.DOUBLE` just because `double` is convenient for arithmetic.
- `VARCHAR` can store Unicode if the charset/collation allows. `NVARCHAR` is not simply "the Unicode type for all DBMSs"; in SQL Server, `VARCHAR`/`NVARCHAR` have distinct semantics depending on collation.
- `Types.DATE`, `Types.TIMESTAMP`, and `Types.TIMESTAMP_WITH_TIMEZONE` are not interchangeable. Choose the right type to avoid losing time or offset information.
- `Types.NULL` is not how you "register a nullable OUT parameter." Register the **actual SQL type** (e.g., `Types.BIGINT`) and check for `NULL` **after reading**.

## 5. Complete Example: Two Aggregates and a Nullable OUT

The following example uses **MySQL 8.x with InnoDB tables** and a compatible MySQL JDBC driver (such as Connector/J). The goal is to calculate a customer's paid order count, total paid amount, and the last paid order ID by ID order.

### 5.1. Creating the table and procedure

```sql
CREATE TABLE paid_orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    payment_status VARCHAR(12) NOT NULL,
    amount DECIMAL(18, 2) NOT NULL
) ENGINE = InnoDB;

INSERT INTO paid_orders (
    order_id, customer_id, payment_status, amount
) VALUES
    (1, 101, 'PAID', 120.50),
    (2, 101, 'PAID', 79.25),
    (3, 101, 'CANCELLED', 50.00),
    (4, 102, 'PAID', 25.00);

DELIMITER //

CREATE PROCEDURE read_paid_summary(
    IN  p_customer_id BIGINT,
    OUT p_order_count BIGINT,
    OUT p_paid_total DECIMAL(18, 2),
    OUT p_last_order_id BIGINT
)
BEGIN
    SELECT
        COUNT(*),
        COALESCE(SUM(amount), 0),
        MAX(order_id)
    INTO
        p_order_count,
        p_paid_total,
        p_last_order_id
    FROM paid_orders
    WHERE customer_id = p_customer_id
      AND payment_status = 'PAID';
END //

DELIMITER ;
```

`DELIMITER` is a **MySQL command-line client directive** used to enter statements containing multiple semicolons, not SQL sent directly over JDBC. When deploying via a migration tool or `Statement.execute(...)`, send the `CREATE PROCEDURE ... BEGIN ... END` portion in the way the tool supports, and **do not** send `DELIMITER` as a SQL statement to the DBMS.

In this procedure, `SELECT ... INTO` assigns three results to OUT parameters; it **does not return a separate SELECT result set** to Java. This keeps the example focused on `registerOutParameter`.

With `customer_id = 101`, expected results:

| OUT | SQL Type | Value |
| --- | --- | --- |
| `p_order_count` | `BIGINT` | `2` |
| `p_paid_total` | `DECIMAL(18,2)` | `199.75` |
| `p_last_order_id` | `BIGINT` | `2` |

With `customer_id = 999` having no paid orders: `COUNT(*) = 0`, total after `COALESCE` is `0.00`, and `MAX(order_id)` is **`NULL`**. This is why the Java type for the last parameter must allow a missing value.

### 5.2. Mapping OUT to a Java record

In Java 17+, you can create a record for the aggregated result **without** turning it into an entity of the `paid_orders` table:

```java
import java.math.BigDecimal;

public record PaidOrderSummary(
        long orderCount,
        BigDecimal paidTotal,
        Long lastOrderId
) {}
```

The `lastOrderId` field uses `Long` (not `long`) to represent SQL `NULL`.

### 5.3. Using `CallableStatement` with the right types

```java
import java.math.BigDecimal;
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;
import javax.sql.DataSource;

public final class PaidOrderSummaryRepository {
    private final DataSource dataSource;

    public PaidOrderSummaryRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public PaidOrderSummary loadForCustomer(long customerId)
            throws SQLException {
        String sql = "{call read_paid_summary(?, ?, ?, ?)}";

        try (Connection connection = dataSource.getConnection();
             CallableStatement call = connection.prepareCall(sql)) {
            // Position 1: IN BIGINT.
            call.setLong(1, customerId);

            // Positions 2, 3, 4: OUT matching SQL declaration.
            call.registerOutParameter(2, Types.BIGINT);
            call.registerOutParameter(3, Types.DECIMAL, 2);
            call.registerOutParameter(4, Types.BIGINT);

            call.execute();

            long count = call.getLong(2);
            BigDecimal total = call.getBigDecimal(3);

            long rawLastOrderId = call.getLong(4);
            Long lastOrderId =
                    call.wasNull() ? null : rawLastOrderId;

            return new PaidOrderSummary(
                    count, total, lastOrderId);
        }
    }
}
```

Example call:

```java
PaidOrderSummaryRepository repository =
        new PaidOrderSummaryRepository(dataSource);

PaidOrderSummary active = repository.loadForCustomer(101L);
System.out.println(active);
// PaidOrderSummary[orderCount=2, paidTotal=199.75, lastOrderId=2]

PaidOrderSummary empty = repository.loadForCustomer(999L);
System.out.println(empty);
// orderCount=0; paidTotal=0.00 (scale display may depend on driver);
// lastOrderId=null
```

**Technical points to note:**

1. `prepareCall` takes the escape syntax `{call ...}`. The driver translates it into a MySQL procedure call as supported; some DBMSs use different syntax.
2. JDBC parameters **are counted from 1**, in the exact order they appear in the call.
3. The `IN` parameter is bound with `setLong(1, customerId)`; the three `OUT` parameters are registered **before `execute()`**.
4. `Types.BIGINT` and `Types.DECIMAL` match the procedure's `BIGINT` and `DECIMAL(18,2)` declarations. Do not register `p_paid_total` as `INTEGER` or `DOUBLE`.
5. `registerOutParameter(3, Types.DECIMAL, 2)` specifies a **desired scale** of 2 decimal digits. Precision 18 and actual scale remain governed by the procedure/DBMS; do not treat JDBC's scale parameter as a tool to fix a wrong schema or guarantee no rounding across every driver.
6. `getLong(4)` returns 0 when OUT is `NULL`, so you must call `wasNull()` **immediately after that getter**. `getBigDecimal` normally returns `null` if OUT is SQL `NULL`, so `wasNull` is not needed to distinguish it in this case.
7. `try-with-resources` ensures `CallableStatement` is closed and `Connection` is returned to the pool (if pooled), even when a `SQLException` occurs.

For a **read-only** procedure like this example, a single call usually does not need a manual transaction. If a procedure modifies multiple tables and the application needs to coordinate additional DML outside the procedure, put all operations in an appropriate transaction on the **same `Connection`**, use explicit `commit`/`rollback`, and verify the procedure does not terminate the transaction contrary to contract.

## 6. `DECIMAL`, `NUMERIC`: Precision, Scale, and Reading

The difference between **precision** and **scale** easily causes confusion when registering OUT parameters:

- `DECIMAL(18,2)`: maximum precision of **18 decimal digits** per the SQL type definition, of which scale is **2 digits to the right of the decimal point**.
- `registerOutParameter(index, Types.DECIMAL, 2)`: supplies **the scale of the OUT result** to the JDBC driver; it **does not pass precision 18**, nor does it alter the `DECIMAL(18,2)` declaration on the server.
- `getBigDecimal(index)`: receives the exact decimal value as a `BigDecimal`. This is usually the most suitable getter for monetary amounts.

Example:

```java
call.registerOutParameter(3, Types.DECIMAL, 2);
call.execute();

BigDecimal total = call.getBigDecimal(3);
if (total != null) {
    System.out.println(total.toPlainString());
}
```

If the DBMS declares OUT as `NUMERIC(20,4)`, register `Types.NUMERIC` (or a driver-compatible type) with the matching scale; **do not pick scale 2 merely because Java displays two digits**. UI rounding must be a business decision made after receiving the exact value.

When computing `AVG` over `DECIMAL(18,2)` values, the result may need more than 2 fractional digits. Define the OUT type and scale clearly per requirements, avoiding silent rounding of averages or casting to `double`.

## 7. `INOUT`: One Parameter Needs Both `set` and `register`

In MySQL, you can write a simple procedure that adds to a variable:

```sql
DELIMITER //

CREATE PROCEDURE increment_counter(
    INOUT p_counter BIGINT,
    IN p_increment BIGINT
)
BEGIN
    SET p_counter = p_counter + p_increment;
END //

DELIMITER ;
```

Java side:

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.Types;

try (Connection c = dataSource.getConnection();
     CallableStatement call =
             c.prepareCall("{call increment_counter(?, ?)}")) {
    call.registerOutParameter(1, Types.BIGINT); // INOUT must be registered.
    call.setLong(1, 10L);                       // INOUT must be set.
    call.setLong(2, 5L);                        // IN.

    call.execute();
    long updated = call.getLong(1);
    System.out.println(updated); // 15
}
```

If `p_counter` is a `BIGINT` that can receive `NULL`, then `NULL + 5` remains `NULL`, and `getLong(1)` returns 0; call `wasNull()` if the application must distinguish `NULL` from an actual 0.

You cannot register OUT while omitting `set` for `INOUT`, because the DBMS still needs the input value. Conversely, calling only `setLong` without `registerOutParameter` leaves JDBC without the contract to read the output value.

## 8. Function Return Differs from Procedure OUT

Some DBMSs have **stored functions** returning a value via `RETURN` and **stored procedures** with `OUT` parameters. JDBC escape syntax for a function places a **return slot at the beginning**:

```java
// Assume DBMS/driver supports JDBC function escape and the function returns BIGINT.
try (CallableStatement call =
         connection.prepareCall("{? = call calculate_rank(?)}")) {
    call.registerOutParameter(1, Types.BIGINT); // RETURN
    call.setLong(2, customerId);                // IN

    call.execute();
    long rank = call.getLong(1);
}
```

In `{? = call calculate_rank(?)}`, position 1 is the **return value** and position 2 is the input; they **do not** match the numbering of `{call read_paid_summary(?, ?, ?, ?)}`.

**Do not assume procedures and functions work the same across DBMSs:**

- **MySQL:** procedures can have `OUT`/`INOUT`; functions normally return results via `RETURN`.
- **SQL Server:** stored procedures have output parameters and a separate integer return status; do not treat the return status as the data type of another OUT parameter.
- **PostgreSQL:** functions, procedures, `OUT` parameters, and `refcursor` have distinct calling rules; pgJDBC also has settings governing whether JDBC escape calls a function or procedure.
- **Oracle:** functions have a return value, procedures have `OUT` parameters, and cursor types vary by driver.

For multi-DBMS projects, verify procedure/function syntax and driver behavior rather than copying a `prepareCall` string verbatim.

## 9. Nullable OUT, Data Types, and Java-Side Conversion

Distinguishing an **absent value** from **zero/empty** is critical when mapping data:

```java
call.registerOutParameter(2, Types.INTEGER);
call.execute();

int result = call.getInt(2);
if (call.wasNull()) {
    System.out.println("OUT is SQL NULL");
} else {
    System.out.println("OUT has value: " + result);
}
```

`wasNull()` reflects the **most recently invoked getter**. If you want to check `getLong(4)`, do not interleave `getBigDecimal(3)` before calling `wasNull()`, because the `NULL` flag would then belong to the other read.

Reference-type getters can make handling `NULL` easier. The following snippet assumes **another procedure** with a `VARCHAR` OUT at position 2 and `DECIMAL` at position 3, already registered and executed:

```java
String note = call.getString(2);      // SQL NULL -> Java null.
BigDecimal amount = call.getBigDecimal(3);
```

Do not pick an arbitrary convenient Java type and hope the driver converts without data loss:

- A `BIGINT` exceeding `int` may overflow or fail with `getInt` depending on the driver.
- Reading `DECIMAL` as `double` can lose precision.
- Reading `TIMESTAMP WITH TIME ZONE` as a time without offset can discard timezone semantics.
- A `BLOB` or cursor OUT should not be assumed to be a `String`.

Choose `registerOutParameter` according to the SQL type, **read with the matching getter**, and then convert to your application DTO/record if needed.

## 10. Special Types: `REF_CURSOR`, `STRUCT`, and `OTHER`

Some procedures return complex results through OUT parameters rather than numbers or strings.

### 10.1. REF CURSOR

JDBC 4.2 includes `Types.REF_CURSOR` for DBMSs and drivers that support cursors returned via OUT:

```java
import java.sql.ResultSet;
import java.sql.Types;

// Assume the real procedure has an OUT REF CURSOR at position 1.
call.registerOutParameter(1, Types.REF_CURSOR);
call.execute();

Object returned = call.getObject(1);
if (returned instanceof ResultSet cursor) {
    try (ResultSet rs = cursor) {
        while (rs.next()) {
            System.out.println(rs.getString(1));
        }
    }
}
```

This is an **illustrative pattern**, not guaranteed to work verbatim on every DBMS. For PostgreSQL and Oracle, cursor types have specific rules regarding call syntax, JDBC type mapping, keeping transactions open, and closing resources. Some older drivers use vendor-specific type constants or `Types.OTHER` and require casting according to their API.

Cursors may depend on **transaction lifetime**; if you commit or close the connection too early, the application can no longer read rows from the cursor. Always check specific driver documentation when using OUT cursors.

### 10.2. User-defined SQL types

If a procedure declares OUT as a DBMS-defined SQL structured type, some drivers require the type name:

```java
// Illustrates API syntax; "APP.ADDRESS_TYPE" must actually exist
// and be supported by the driver/DBMS as a SQL structured type.
call.registerOutParameter(
        2, Types.STRUCT, "APP.ADDRESS_TYPE");
```

This overload does not mean every DBMS supports `STRUCT` identically. Likewise, `Types.OTHER` may be used by drivers for proprietary types such as certain UUID/JSON/enum forms, yet it is **not** a default choice when the SQL type is unknown. When registering `OTHER` or `STRUCT`, test with real data and confirm what object `getObject` returns.

### 10.3. Date/time data and timezones

`TIMESTAMP` and `TIMESTAMP WITH TIME ZONE` OUT types have different semantics. Where the driver supports JDBC 4.2:

```java
import java.sql.Types;
import java.time.OffsetDateTime;

call.registerOutParameter(2, Types.TIMESTAMP_WITH_TIMEZONE);
call.execute();

OffsetDateTime when =
        call.getObject(2, OffsetDateTime.class);
```

Not all DBMSs declare or store timezones in the same way; some normalize instants to the session timezone, while others use offset-less types and drivers apply conversion rules. Always choose the type according to the **OUT parameter in the procedure**, your system's timezone convention, and driver capabilities.

## 11. Multiple `ResultSet`s and Update Counts Do Not Replace OUT

A procedure can perform `UPDATE` and run one or more `SELECT` statements in addition to setting OUT parameters. Thus `CallableStatement.execute()` returns a `boolean` indicating **whether the first result is a `ResultSet`**, not whether "the procedure succeeded or failed."

For a procedure returning multiple results, JDBC can iterate as follows:

```java
boolean hasResultSet = call.execute();

while (true) {
    if (hasResultSet) {
        try (ResultSet rs = call.getResultSet()) {
            while (rs.next()) {
                // Map rows of this ResultSet.
            }
        }
    } else {
        int updateCount = call.getUpdateCount();
        if (updateCount == -1) {
            break; // No more ResultSet or update count.
        }
        // Handle update count if the procedure contract requires it.
    }

    hasResultSet = call.getMoreResults();
}

// Read registered OUT values per the driver contract.
```

The snippets above assume `CallableStatement` remains open; when using procedure cursors or result sets, note that they may close when advancing to the next result. Some drivers only make OUT values available after intermediate results have been processed. Therefore, **never assume every procedure only returns OUT**, and check the driver contract for procedures with multiple results.

In the `read_paid_summary` example in Section 5, `SELECT ... INTO` does not produce a `ResultSet` for the user to traverse. Simply call `execute()` and retrieve the OUT values.

## 12. Determining the Right OUT Type from Metadata and Schema

When working with a system that has many stored procedures, you can query metadata:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ProcedureMetadataInspector {
    private ProcedureMetadataInspector() {}

    public static void showParameters(DataSource source)
            throws SQLException {
        try (Connection connection = source.getConnection()) {
            DatabaseMetaData metadata = connection.getMetaData();

            try (ResultSet columns = metadata.getProcedureColumns(
                    connection.getCatalog(),
                    null,
                    "read_paid_summary",
                    "%")) {
                while (columns.next()) {
                    System.out.printf(
                            "%s: mode=%d, jdbcType=%d, typeName=%s%n",
                            columns.getString("COLUMN_NAME"),
                            columns.getShort("COLUMN_TYPE"),
                            columns.getInt("DATA_TYPE"),
                            columns.getString("TYPE_NAME"));
                }
            }
        }
    }
}
```

In `DatabaseMetaData.getProcedureColumns(...)`:

- `COLUMN_TYPE` classifies input, output, or input/output parameters (values compared against constants `DatabaseMetaData.procedureColumnIn`, `procedureColumnOut`, `procedureColumnInOut`).
- `DATA_TYPE` is the JDBC SQL type code from `java.sql.Types`; `TYPE_NAME` is the DBMS's type name.
- `PRECISION`, `LENGTH`, `SCALE`, and other fields can help understand decimal or text parameters, though completeness depends on the driver.

Metadata availability varies by permissions, DBMS, catalog/schema names, driver, procedure declaration style, and overloading. `CallableStatement.getParameterMetaData()` may also fail to accurately report all OUT/INOUT types.

Therefore, procedure declaration documentation and schema/migration files **remain the primary contract source**. If metadata is incomplete, do not guess types by trying `Types.INTEGER`, `Types.VARCHAR` sequentially and picking whichever "happens to run."

## 13. Common Errors and How to Fix Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Error "output parameter not registered" | Forgot `registerOutParameter` or registered at the wrong position | Check full signature and count starting at 1 |
| OUT `DECIMAL` returns wrong value or loses fraction | Registered/read with `INTEGER`, `DOUBLE`, or wrong scale | Declare `Types.DECIMAL`/`NUMERIC` and `getBigDecimal` |
| `OUT BIGINT` overflows on read | Used `getInt` or `int` | Read `getLong` and verify domain range rules |
| OUT `NULL` becomes 0 | `getLong`/`getInt` return 0 for SQL NULL | Call `wasNull()` immediately after getter; use boxed type if needed |
| `INOUT` fails or does not update | Only called `set` without `register` or vice versa | Do both before `execute` |
| `JDBCType` registration fails to run | Driver does not support `SQLType` overload | Use `Types` with compatible driver or upgrade driver |
| Procedure/function not found | Wrong catalog/schema, name, call mode, or `EXECUTE` privilege | Verify qualified name, permissions, and dialect |
| Cursor OUT cannot be read | Wrong `REF_CURSOR`/custom type or transaction already ended | Verify driver, type, and cursor lifetime |
| Mixing up `ResultSet` with OUT | Procedure returns `SELECT` and OUT simultaneously | Process result chain via `getMoreResults` and read OUT at the right time |
| Driver returns unexpected type via `getObject` | Proprietary DBMS type lacks standard mapping | Read driver docs, map explicitly, test on real DBMS |

**Security:** Parameter `?` syntax only substitutes `IN` **values**; do not use it to replace procedure names, schemas, or parameter names. Choose procedure names from trusted configuration or an allowlist, never concatenating user-supplied strings directly. `EXECUTE` privilege on a procedure must also be scoped to the business role; stored procedures do not automatically make every calling code safe.

## 14. Testing OUT Registration Against the Real Contract

For the MySQL procedure in Section 5, test cases should include:

| Case | Input | Expected Result |
| --- | --- | --- |
| Multiple paid orders | Customer `101` | `orderCount=2`, `paidTotal=199.75`, `lastOrderId=2` |
| One paid order | Customer `102` | `orderCount=1`, `paidTotal=25.00`, `lastOrderId=4` |
| No orders | Customer `999` | `orderCount=0`, `paidTotal=0.00`, `lastOrderId=null` |
| Cancelled order | Customer `101` also has `CANCELLED` | Cancelled order excluded from count and sum |
| Monetary values near precision limit | `DECIMAL(18,2)` test data | No overflow, no data loss outside SQL rules |
| `INOUT` | Counter `10`, increment `5` | OUT at position 1 is `15` |
| Wrong registered type/position | OUT registered mismatching signature | Error caught cleanly; do not proceed on bad data |
| Multiple results | Dedicated procedure with `SELECT` and OUT | Read all required results, retrieve OUT successfully |

JDBC integration tests must run against the **same DBMS and driver version** expected in production. A test that only mocks `CallableStatement` cannot verify `DECIMAL` conversion, cursors, metadata, or `SQLType` overload support.

If the procedure modifies data, also test rollback/commit and SQL failure cases; do not treat `execute()` returning `false` as a failure, nor assume `execute()` returning `true` means overall business success.

## 15. SQL Type Selection Checklist

Before writing `registerOutParameter`:

1. **Read the procedure/function signature** to know parameter order, `IN/OUT/INOUT` mode, and actual SQL type name.
2. **Register the right SQL type** using `Types` or `JDBCType`, never deciding based on UI types or the habit of reading `String`.
3. **Verify scale and precision** when using `DECIMAL`/`NUMERIC`; use `BigDecimal` when precision is required.
4. **Bind all IN/INOUT parameters** using `setXxx` or `setNull` appropriately.
5. **Register all OUT/INOUT before `execute`** and read with compatible getters; handle SQL `NULL`.
6. **Check dialect rules** when using function returns, named parameters, `REF_CURSOR`, proprietary DBMS types, and multi-result procedures.
7. **Manage Connection/transactions** per business rules, especially if the procedure updates multiple tables or opens cursors.
8. **Test on a real driver**, including large numbers, Unicode characters, NULL values, numeric scale, schema errors, and procedure privileges.

**Key Takeaways:** When calling a stored procedure with JDBC, `registerOutParameter` is a declaration of the **SQL type and position of an output parameter** to the driver, not an operation that creates results. Choose `Types`/`JDBCType` according to the stored procedure signature, use `setXxx` for IN/INOUT, `execute()` to run, `getXxx` to read OUT, handle `NULL`, and verify special features against your DBMS/driver. Doing so ensures aggregates, monetary amounts, and return values are mapped accurately, testably, and maintainably.
