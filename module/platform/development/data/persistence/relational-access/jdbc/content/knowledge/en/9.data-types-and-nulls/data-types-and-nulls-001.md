# Relationship Between Java Types, SQL Types, and DBMS-Specific Types

When a Java application works with a relational database through **JDBC (Java Database Connectivity)**, a value must pass through three type systems:

1. **Java types** describe the values manipulated by the program, such as `long`, `String`, `BigDecimal`, `LocalDateTime`, or `UUID`.
2. **SQL/JDBC types** describe the meaning of data when transmitted across the JDBC interface: `INTEGER`, `DECIMAL`, `VARCHAR`, `TIMESTAMP`, `BLOB`… Standard type codes are defined in `java.sql.Types`; since JDBC 4.2, there is also `java.sql.JDBCType`, which implements the `SQLType` interface.
3. **Database Management System (DBMS)-specific types** are the actual column types and storage rules, such as `uuid` and `jsonb` in PostgreSQL, `VARCHAR2` in Oracle, `uniqueidentifier` in SQL Server, or `UNSIGNED BIGINT` in MySQL.

These three layers **are related, but do not map one-to-one**. Two DBMSs may expose the same SQL type at the JDBC level yet have different length limits, precision, time zones, or conversion rules. JDBC provides a unified interface, while each DBMS's **JDBC driver** is responsible for converting between Java values and the actual SQL types.

## 1. How does a value pass through the three type layers?

```mermaid
flowchart LR
    A[Java Value\nBigDecimal / LocalDateTime / UUID] --> B[JDBC API\nPreparedStatement / ResultSet]
    B --> C[JDBC Driver\nType conversion rules]
    C --> D[DBMS\nDECIMAL / TIMESTAMP / vendor-specific type]
    D --> C
    C --> B
    B --> A
```

For example, with the monetary amount `new BigDecimal("125000.50")`:

- **Java:** the variable has type `BigDecimal`, preserving an exact decimal value.
- **JDBC:** `PreparedStatement#setBigDecimal(...)` is called; the driver handles the parameter as an appropriate SQL decimal.
- **DBMS:** the column may be `DECIMAL(15,2)`, `NUMERIC(15,2)`, or `NUMBER(15,2)`, depending on the product.
- **When reading:** `ResultSet#getBigDecimal(...)` returns a `BigDecimal`, though the data may have been rounded or rejected if it did not fit the column's precision and scale.

Key point: **the column's declared type determines the storable value domain; the Java type and JDBC method determine how the value is sent/received**. A `setXxx()` call succeeding does not mean every value of that Java type can be stored in the column.

## 2. Common mappings

The following table lists **common choices**, not a guarantee that every driver returns that exact Java type when calling `getObject()` without a target type.

| Business data | Common Java type | Corresponding SQL/JDBC type | Notes |
|---|---|---|---|
| Small integer | `byte`, `short` | `TINYINT`, `SMALLINT` | `TINYINT` is not supported identically across all DBMSs; check the value range. |
| Integer | `int`, `Integer` | `INTEGER` | Primitive Java types cannot represent `NULL`. |
| Large integer | `long`, `Long` | `BIGINT` | `BIGINT UNSIGNED` in MySQL can exceed the signed `long` range. |
| Money, exact decimal | `BigDecimal` | `DECIMAL(p,s)`, `NUMERIC(p,s)` | `p` is total digits; `s` is digits after the decimal point. |
| Approximate floating-point | `float`, `Float`, `double`, `Double` | `REAL`, `FLOAT`, `DOUBLE PRECISION` | Has representation error; the size of `FLOAT` depends on the DBMS. |
| Boolean | `boolean`, `Boolean` | `BOOLEAN`, `BIT` | Some DBMSs emulate boolean via numeric types or `BIT`; `Boolean` can hold `null`. |
| Short/medium string | `String` | `CHAR`, `VARCHAR`, `NCHAR`, `NVARCHAR` | Distinguish fixed/variable-length strings and the DBMS's Unicode rules. |
| Long text | `String`, `Reader`, `Clob` | `CLOB`, `NCLOB`, vendor-specific text types | For large data, consider streams/LOBs instead of loading everything into RAM. |
| Binary data | `byte[]`, `InputStream`, `Blob` | `BINARY`, `VARBINARY`, `BLOB` | Size limits and LOB APIs vary by driver. |
| Date | `LocalDate` | `DATE` | Only suitable if the column truly represents a date without a time component. |
| Time without time zone | `LocalTime` | `TIME` | Neither a date nor a time zone can be inferred from a time value alone. |
| Date–time without time zone | `LocalDateTime` | `TIMESTAMP` | Does not represent a global instant in time when time zone information is missing. |
| Time with UTC offset | `OffsetTime` | `TIME WITH TIME ZONE` | Support depends on the DBMS/driver. |
| Date–time with UTC offset | `OffsetDateTime` | `TIMESTAMP WITH TIME ZONE` | May be normalized by the DBMS and **not preserve the original offset**. |
| SQL array | `java.sql.Array` | `ARRAY` | Many DBMSs do not support standard SQL arrays in the same way. |
| SQL struct | `java.sql.Struct` | `STRUCT` | Typically used for DBMS-defined object types. |
| XML | `java.sql.SQLXML` | `SQLXML` | Check whether the DBMS has a corresponding XML type or only stores text. |

**JDBC 4.2 and `java.time`:** compliant drivers can accept `LocalDate`, `LocalTime`, `LocalDateTime`, `OffsetTime`, and `OffsetDateTime` via `setObject(...)` and return them via `getObject(..., SomeClass.class)` for the corresponding SQL types. `java.sql.Date`, `Time`, and `Timestamp` may still appear in legacy code. Do not assume `java.time.Instant` or `ZonedDateTime` are target types directly supported by every JDBC driver: verify the driver and choose an explicit time-storage strategy.

### Why can one Java type correspond to multiple SQL types?

`String` can be stored in `CHAR(2)`, `VARCHAR(255)`, `CLOB`, or a `JSON`/`XML` column of a DBMS. However, they carry different meanings:

- `CHAR(n)` is typically for fixed-length codes and may be space-padded.
- `VARCHAR(n)` is for variable-length strings within a limit.
- `CLOB` is for very large text content.
- JSON/XML have their own syntax, validation checks, and query operators, even if a driver can send or receive them as `String`.

Therefore, **choose the SQL data type based on business semantics and constraints first**, then choose the appropriate Java type and JDBC method; do not pick a column type merely because a `setString()` call currently works.

## 3. Where does JDBC convert data?

### 3.1. When writing: `PreparedStatement`

`PreparedStatement` parameters are numbered **starting from 1**. Methods like `setLong()`, `setString()`, and `setBigDecimal()` express the Java value type provided by the application. The driver converts this type into a form accepted by the column and DBMS protocol.

```java
String sql = "INSERT INTO invoices (invoice_no, total_amount, issued_on) "
           + "VALUES (?, ?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "HD-2026-001");
    ps.setBigDecimal(2, new BigDecimal("125000.50"));
    ps.setObject(3, LocalDate.of(2026, 11, 16)); // JDBC 4.2, SQL DATE
    ps.executeUpdate();
}
```

The example assumes `connection` is an open `java.sql.Connection`, the `total_amount` column is a `DECIMAL`/`NUMERIC` type capable of holding the value, and `issued_on` has `DATE` semantics. Exact table-creation syntax may differ across DBMSs.

`setObject(index, value)` lets the driver determine how to convert; some APIs also allow specifying the target type with `Types` or `SQLType`/`JDBCType`. When compatibility matters, **prefer `setXxx()` that expresses the exact semantics** or supply an explicit target SQL type if the driver requires it. `PreparedStatement` also separates data parameters from the SQL statement.

### 3.2. When reading: `ResultSet`

When querying, the driver converts returned data into a Java type according to the accessor method:

```java
String sql = "SELECT total_amount, issued_on FROM invoices WHERE invoice_no = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "HD-2026-001");
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            BigDecimal total = rs.getBigDecimal("total_amount");
            LocalDate issued = rs.getObject("issued_on", LocalDate.class);
            System.out.println(total + " / " + issued);
        }
    }
}
```

`getObject("issued_on", LocalDate.class)` requests a specific Java type; `getObject("issued_on")` without a target type may return a different class, depending on the column type and driver. If you use a read method incompatible with the data/column, the driver may throw `SQLException` or convert according to its own rules. Do not rely on arbitrary casts from `Object`.

### 3.3. `Types`, `JDBCType`, and column types are not the same thing

```java
int sqlTypeCode = java.sql.Types.DECIMAL;      // JDBC type code as int
java.sql.JDBCType sqlType = JDBCType.DECIMAL; // Enum describing standard SQL type
```

`Types.DECIMAL` or `JDBCType.DECIMAL` is only a **type identifier at the JDBC API layer**; it does not declare that columns across all DBMSs share the same storage representation. For instance, an Oracle `NUMBER(12,2)` column may be reported by the driver to the JDBC layer as a compatible decimal type. Conversely, DBMS types without a corresponding standard code are often reported as `Types.OTHER` or a driver-supported code. Do not infer a physical type name solely from a `Types` code.

## 4. How do DBMS-specific types affect JDBC?

| DBMS | Example vendor-specific types or implementations | Consequences when writing JDBC |
|---|---|---|
| **PostgreSQL** | `uuid`, `jsonb`, `bytea`, `timestamptz`, array types, `enum` | `uuid` usually works with `UUID` via the PostgreSQL driver; JSONB may require SQL cast syntax or driver-specific objects/settings. `timestamptz` stores an instant, not preserving the original named time zone/offset. |
| **MySQL** | `TINYINT(1)`, `BIGINT UNSIGNED`, `JSON`, `DATETIME`, `TIMESTAMP`, `ENUM` | `TINYINT(1)` may be treated as boolean by the driver depending on configuration. `BIGINT UNSIGNED` may not fit in `long`; `DATETIME` and `TIMESTAMP` have different time zone semantics. |
| **SQL Server** | `uniqueidentifier`, `datetimeoffset`, `nvarchar`, `varbinary(max)`, `rowversion` | UUIDs, Unicode strings, and date–times with offset require mappings matching the Microsoft JDBC Driver. `rowversion` is a binary version stamp, **not** a date–time despite its legacy type name `timestamp`. |
| **Oracle Database** | `NUMBER(p,s)`, `VARCHAR2`, `NVARCHAR2`, `RAW`, `CLOB`, `TIMESTAMP WITH TIME ZONE` | Do not assume `NUMBER` is always `int`/`long`; use `BigDecimal` when precision is needed. Oracle `DATE` includes hour–minute–second components, so avoid assuming it behaves like date-only `DATE` in other DBMSs. |

The examples above only illustrate design differences; **actual conversion behavior also depends on the server version, JDBC driver, and connection configuration**.

### Example: the same UUID, multiple ways to store it

Suppose Java uses:

```java
UUID orderId = UUID.fromString("123e4567-e89b-12d3-a456-426614174000");
```

With PostgreSQL, an application can usually use a `uuid` column and the corresponding driver:

```java
// Example for PostgreSQL with a uuid column id.
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT id FROM orders WHERE id = ?")) {
    ps.setObject(1, orderId);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            UUID value = rs.getObject("id", UUID.class);
        }
    }
}
```

With other systems, the storage model might use `uniqueidentifier`, `CHAR(36)`, `BINARY(16)`, or an equivalent type. Converting a UUID to a standard 36-character `String` is a simple way to pass it to a **text column**, but you cannot take those 36 characters and bind them directly into a `BINARY(16)` column: you must decide on a consistent byte order and encoding. **Do not treat `UUID`, SQL `CHAR(36)`, and 16 binary bytes as the same type.**

### Example: JSON does not automatically become a standard Java type

A JSON string in Java is a `String`, but a PostgreSQL `jsonb` column, MySQL `JSON`, or JSON data in another DBMS have different storage types and validation rules. Depending on the driver, `setString()` may not be directly compatible with a parameter the server expects to be a JSON type; you may need `CAST(? AS ...)`, vendor-specific cast syntax, or a driver API. Likewise, `getObject()` is not guaranteed to return the same Java class for JSON across all DBMSs. Establish clear conventions for **serialization/deserialization**, JSON validation, and content-based querying.

## 5. Preserving data meaning during type conversion

### Decimals, precision, and range

- **Money, quantities requiring exactness:** prefer `BigDecimal` and `DECIMAL(p,s)`/`NUMERIC(p,s)`. Avoid converting monetary values to `double` in intermediate steps because binary representation can lose decimal precision.
- **Exact numeric domain:** SQL `DECIMAL(10,2)` has at most 10 total digits, of which 2 are fractional; overly large values may be rejected. `BigDecimal` in Java is not automatically constrained by the column's `p,s`.
- **Signed integers:** Java `long` ranges from `-2^63` to `2^63 - 1`; an unsigned 64-bit column can store values larger than this limit. A different mapping strategy and bounds check before writing are needed.
- **Approximate floating-point numbers:** `FLOAT` and `DOUBLE` are more appropriate for calculations that tolerate rounding error; exact bit widths and SQL type naming may vary.

### Date–time and time zones

`LocalDateTime` only has calendar date and wall-clock time; it **does not indicate which instant on the UTC timeline the value represents**. `OffsetDateTime` carries an offset from UTC, but a DBMS may only store the normalized instant; when read back, the original offset may disappear. `ZonedDateTime` also contains region time zone rules (such as `Asia/Ho_Chi_Minh`), which `TIMESTAMP WITH TIME ZONE` in all DBMSs is not guaranteed to preserve.

When storing event timestamps, choose a clear convention: you can store the **UTC instant** using a suitable DBMS temporal type and store the **time zone ID** in a separate column if the business logic needs to restore the original time zone. Avoid manually adding/subtracting offsets based on the default time zone of the machine running the application. Verify both the connection session time zone and the driver's JDBC 4.2 support.

### `NULL` is a state of a value, not a Java type

An `INTEGER NULL` column can return an integer or SQL `NULL`. If `getInt()` is called, JDBC returns `0` when the SQL value is `NULL`; to distinguish it from a real zero, **you must call `wasNull()` immediately after the corresponding read**:

```java
int value = rs.getInt("optional_score");
Integer score = rs.wasNull() ? null : value;
```

For reference types, `getString()`, `getBigDecimal()`, or `getObject()` typically return Java `null` for SQL `NULL`. When writing an absent value, use `setNull(index, Types.INTEGER)` (or the appropriate SQL type), rather than trying to send `null` through an API that takes a primitive type:

```java
if (score == null) {
    ps.setNull(1, Types.INTEGER);
} else {
    ps.setInt(1, score);
}
```

For vendor-specific types such as PostgreSQL `uuid`/`jsonb`, specifying `NULL` may require a SQL type or cast recognized by the driver. `NOT NULL`, `CHECK`, primary key, and foreign key constraints are enforced by the DBMS independently of whether the Java type allows `null`.

## 6. Using metadata to see which type the driver actually recognizes

When a SQL type causes conversion errors or the application runs on multiple DBMSs, inspect the **metadata reported by the driver**, instead of relying solely on column names in DDL:

```java
String sql = "SELECT id, total_amount, issued_on FROM invoices WHERE 1 = 0";

try (PreparedStatement ps = connection.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {
    ResultSetMetaData meta = rs.getMetaData();

    for (int i = 1; i <= meta.getColumnCount(); i++) {
        System.out.printf(
            "%s | JDBC type=%d | DB type=%s | precision=%d | scale=%d%n",
            meta.getColumnLabel(i),
            meta.getColumnType(i),       // java.sql.Types code
            meta.getColumnTypeName(i),   // Type name reported by the driver
            meta.getPrecision(i),
            meta.getScale(i)
        );
    }
}
```

`ResultSetMetaData#getColumnType()` returns the JDBC code (`Types.INTEGER`, `Types.DECIMAL`, `Types.OTHER`…), while `getColumnTypeName()` returns the type name reported by the driver. `getPrecision()` and `getScale()` help evaluate numeric bounds, though their exact meaning depends on the type and driver. You can also use `DatabaseMetaData#getTypeInfo()` to discover types advertised by the driver, or `DatabaseMetaData#getColumns()` to inspect column structure.

Metadata is **information provided by the driver**; it does not replace read/write tests with boundary values, and not every DBMS reports full details for vendor-specific types.

## 7. A safe process for choosing data types

When designing or modifying a column accessed by Java through JDBC:

1. **Identify business semantics:** exact money or approximate measurement; calendar date or instant; free-form string or fixed code; whether missing values are allowed.
2. **Choose the DBMS column type:** determine value range, `p/s`, length, Unicode, time zone, LOB limits, and `NULL`/`NOT NULL`.
3. **Choose a Java type that expresses the exact meaning:** e.g., `BigDecimal` for `DECIMAL`, `LocalDate` for date, `OffsetDateTime` for supported date–time with offset, `UUID` for UUID identifiers if supported by the driver.
4. **Choose a strongly typed JDBC API:** `setBigDecimal()`, intentional `setObject()`, `getObject(column, TargetClass.class)`, or a driver-specific API when the DBMS type is not standardized.
5. **Test both write and read directions:** check zero and SQL `NULL`, numeric boundaries, maximum length, Unicode characters, decimal precision, day boundaries, and time zone configuration differences.
6. **Check metadata and driver versions:** especially when migrating DBMSs, upgrading the JDBC driver, or using vendor-specific types like UUID, JSON, ARRAY, and offset temporal types.

### Self-check scenarios

**Scenario 1:** The `price DECIMAL(12,2)` column is currently read by the application using `getDouble()`. What can happen? → The decimal value is converted to an approximate binary floating-point number. If exact monetary calculations are needed, read with `getBigDecimal()` and keep `BigDecimal` in subsequent steps.

**Scenario 2:** A SQL `BIGINT` column allows `NULL`, and Java uses `long`. Can an unset value be distinguished from `0`? → No. Use `Long`/a nullable object; when using `getLong()`, check `wasNull()` immediately afterward.

**Scenario 3:** The application migrates from PostgreSQL `uuid` to MySQL `BINARY(16)`. Can `setObject(index, uuid)` be kept unchanged without checking? → No. You must determine the JDBC mapping and 16-byte conversion rule for the target column, then test UUID round-trip.

**Scenario 4:** A record is saved at `2026-11-16T09:00` using `LocalDateTime`. Can the exact UTC instant be known for certain? → No. Time zone context or a predefined time-storage convention is required.

**Key takeaway:** JDBC unifies **how an application exchanges data**, not eliminating differences between Java, SQL, and individual DBMS type systems. Good design starts with data meaning, followed by column type, JDBC methods, and verification of conversions in both directions.
