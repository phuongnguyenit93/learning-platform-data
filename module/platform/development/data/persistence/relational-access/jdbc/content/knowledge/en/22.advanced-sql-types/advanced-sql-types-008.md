# Distinguishing JDBC Standard Types from Driver-Returned Object Classes

When using JDBC, column names like `JSONB`, `UUID`, `DECIMAL`, or `TIMESTAMP` often lead learners to assume each SQL type always corresponds to **a single Java class**. In practice, this is not true. The JDBC specification defines **SQL type codes** (`java.sql.Types`, `java.sql.JDBCType`) as well as various value-reading methods, yet some database types fall outside the standard type set or are mapped by drivers under proprietary rules.

Consequently, `ResultSet.getObject(...)` may return a Java SE class, a JDBC interface such as `java.sql.Array`, or a driver vendor's proprietary class. Seeing an unfamiliar class name **does not mean the data is wrong**, and conversely, a familiar class name does not prove the conversion preserved full data semantics.

This lesson belongs to the **Advanced SQL Types** chapter of the **JDBC** module. It uses `DataSource`, `PreparedStatement`, `ResultSet`, metadata, and standard APIs to write data-access code with minimal driver coupling while still addressing DBMS-specific needs.

After this lesson, you will be able to:

- Distinguish **SQL type code**, **DBMS-declared type name**, **driver-returned Java class**, and **application-desired Java type**.
- Use `ResultSetMetaData` to inspect type information without confusing metadata with runtime values.
- Choose between `getXxx`, `getObject(column)`, and `getObject(column, Class<T>)` based on driver support.
- Recognize cases involving `Types.OTHER`, `ARRAY`, `STRUCT`, `SQLXML`, `BLOB`, `CLOB`, and DBMS extension types.
- Design mapping boundaries: avoid blind casts, avoid unnecessary driver class dependencies, and provide fallbacks where appropriate.
- Test compatibility and manage memory, errors, and sensitive data.

## 1. Four Layers of Information About the Same Column

Suppose a database has a column storing JSON with the `jsonb` type (characteristic of PostgreSQL). Distinguish:

| Layer | Example | Meaning |
| --- | --- | --- |
| **DBMS declared type** | `jsonb` | Type name provided by PostgreSQL's SQL dialect |
| **JDBC type code** | `Types.OTHER` | Standard code a driver may use to classify a type lacking a direct JDBC mapping |
| **Runtime class of the value** | `org.postgresql.util.PGobject` | Concrete class a pgJDBC version may return from an untyped `getObject` call |
| **Application target type** | DTO such as `OrderPayload`, or JSON `String` to parse | How the application chooses to represent its own data |

These four layers **are not identical**. For example, one driver may read a `UUID` directly as `java.util.UUID`, while another returns a string or proprietary class. A SQL `DECIMAL` column normally maps to `BigDecimal`, yet code can deliberately call `getDouble` and trade away precision.

~~~mermaid
flowchart LR
    A["SQL column: DBMS type name"] --> B["JDBC metadata: type code + type name"]
    A --> C["Driver decodes data"]
    C --> D["getObject(): runtime class"]
    C --> E["getXxx() / getObject(Class): requested type"]
    D --> F["Application Adapter / Mapper"]
    E --> F
    F --> G["DTO / Domain model"]
~~~

**Principle:** Use metadata to understand the column and use the **business contract** to choose the right Java type. Never let a JDBC driver's internal class automatically become part of your domain layer's public API.

## 2. Are `java.sql.Types` and `JDBCType` Data Classes?

No. `java.sql.Types` consists of **integer constants**, such as `Types.INTEGER`, `Types.DECIMAL`, `Types.TIMESTAMP`, `Types.ARRAY`, `Types.STRUCT`, and `Types.OTHER`. They describe **SQL type classifications** used in JDBC metadata, parameter binding, or registering OUT parameters.

`java.sql.JDBCType` (since JDBC 4.2) is an enum implementing the `SQLType` interface for the corresponding standard codes:

~~~java
import java.sql.JDBCType;
import java.sql.Types;

int typeCode = Types.DECIMAL;
JDBCType standardType = JDBCType.DECIMAL;

System.out.println(typeCode == standardType.getVendorTypeNumber());
// true
~~~

Both mechanisms have typical uses:

| API | Role | Example |
| --- | --- | --- |
| `Types.DECIMAL` | `int` code for a standard SQL type | `ps.setNull(1, Types.DECIMAL)` |
| `JDBCType.DECIMAL` | `SQLType` enum describing the standard code | `ps.setObject(1, value, JDBCType.DECIMAL)` |
| `ResultSetMetaData.getColumnType(i)` | Returns driver-reported `int` type code | `Types.OTHER` |
| `ResultSetMetaData.getColumnTypeName(i)` | Returns driver/DBMS-reported type name | `jsonb`, `DECIMAL` |
| `ResultSetMetaData.getColumnClassName(i)` | **Expected** Java class name of `getObject` per metadata | `java.math.BigDecimal` or a driver class |
| `ResultSet.getObject(i)` | Reads actual value as `Object` | May be `BigDecimal`, `UUID`, `PGobject`, etc. |
| `ResultSet.getObject(i, Target.class)` | Asks the driver to convert the value to a target Java type | `LocalDateTime.class` or compatible type |

`JDBCType.valueOf(int)` can convert recognized standard codes into the enum, yet **that does not mean every vendor-returned code can be converted**. If a code is unrecognized, the call may throw `IllegalArgumentException`. When building metadata-inspection tools, always include a fallback.

### `Types.OTHER` Is Not the Answer to "What Is the Java Value?"

`Types.OTHER` means the SQL data type is not specifically described by a common standard code, or the driver chose a generic classification. It **does not** mean:

- The value is always `String`.
- The value is always `byte[]`.
- The value is always a `java.sql.Struct`.
- The driver always returns a fixed Java class across all versions.
- `setObject(index, value, Types.OTHER)` works identically across every DBMS.

With `OTHER`, inspect the **DBMS type name**, driver documentation, and integration test results before designing a converter.

## 3. Common JDBC Mappings

The table below describes **typical** mappings, not a promise that `getObject()` always returns the listed class on every driver.

| SQL/JDBC Type | `Types` Code | Common Java Value | Reading Approach to Consider |
| --- | --- | --- | --- |
| `INTEGER` | `Types.INTEGER` | `Integer` | `getInt` + `wasNull` or `getObject(..., Integer.class)` when supported |
| `BIGINT` | `Types.BIGINT` | `Long` | `getLong` + `wasNull` |
| `DECIMAL`/`NUMERIC` | `Types.DECIMAL`/`NUMERIC` | `BigDecimal` | `getBigDecimal` to preserve decimal precision |
| `VARCHAR` | `Types.VARCHAR` | `String` | `getString` |
| `BOOLEAN` | `Types.BOOLEAN`/`BIT` | `Boolean` | `getBoolean` + `wasNull` |
| `DATE` | `Types.DATE` | `java.sql.Date`; drivers supporting Java Time can convert to `LocalDate` | `getObject(..., LocalDate.class)` when supported, or `getDate` |
| `TIME` | `Types.TIME` | `java.sql.Time`; convertible to `LocalTime` | `getObject(..., LocalTime.class)` when supported, or `getTime` |
| `TIMESTAMP` without time zone | `Types.TIMESTAMP` | `java.sql.Timestamp`; convertible to `LocalDateTime` | `getObject(..., LocalDateTime.class)` when compatible |
| `TIMESTAMP WITH TIME ZONE` | `Types.TIMESTAMP_WITH_TIMEZONE` when reported accurately | `OffsetDateTime` in JDBC 4.2 mapping | `getObject(..., OffsetDateTime.class)` when supported |
| `ARRAY` | `Types.ARRAY` | `java.sql.Array` or driver representation | `getArray`, then read elements |
| `STRUCT` | `Types.STRUCT` | `java.sql.Struct` or type-map mapped class | `getObject` and process via `Struct` if available |
| `BLOB` | `Types.BLOB` | `java.sql.Blob` | `getBlob`/`getBinaryStream` |
| `CLOB`/`NCLOB` | `Types.CLOB`/`NCLOB` | `Clob`/`NClob` | `getClob`/`getNClob` or character stream |
| `SQLXML` | `Types.SQLXML` | `java.sql.SQLXML` | `getSQLXML` |
| `ROWID` | `Types.ROWID` | `java.sql.RowId` | `getRowId` if supported by the DBMS |
| DBMS-specific type | Often `Types.OTHER` or vendor code | `Object`/`String`/`UUID`/driver class | Rely on driver docs and column contract |

**Two special notes:**

1. `java.sql.Timestamp` and `LocalDateTime` do not imply UTC on their own. Inspect the SQL column and time-zone settings. `OffsetDateTime` is not equivalent to `ZonedDateTime` with a full `ZoneId`.
2. LOB/array/struct types may hold driver resources or references to large data; never materialize all of them just to check their runtime class.

## 4. Inspecting Metadata and Runtime Classes Safely

`ResultSetMetaData` answers three distinct questions about a column:

- `getColumnType(i)` — **which JDBC type code** did the driver assign?
- `getColumnTypeName(i)` — **which SQL type name** does the driver report?
- `getColumnClassName(i)` — which Java class name does the driver **expect** to return from `getObject`?

The following experiment requires no JSON library or driver-specific classes:

~~~java
import java.sql.Connection;
import java.sql.JDBCType;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class SqlTypeInspector {
    private final DataSource dataSource;

    public SqlTypeInspector(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void inspectOne(long id) throws SQLException {
        String sql = "SELECT amount, attributes, created_at "
                   + "FROM orders WHERE id = ?";

        try (Connection con = dataSource.getConnection();
             PreparedStatement ps = con.prepareStatement(sql)) {

            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                ResultSetMetaData md = rs.getMetaData();

                for (int i = 1; i <= md.getColumnCount(); i++) {
                    int code = md.getColumnType(i);
                    String typeLabel;

                    try {
                        typeLabel = JDBCType.valueOf(code).getName();
                    } catch (IllegalArgumentException unknownCode) {
                        typeLabel = "VENDOR_TYPE_" + code;
                    }

                    System.out.println(
                            "column=" + md.getColumnLabel(i)
                          + " jdbcCode=" + code
                          + " jdbcType=" + typeLabel
                          + " dbTypeName=" + md.getColumnTypeName(i)
                          + " expectedClass=" + md.getColumnClassName(i));
                }

                if (rs.next()) {
                    for (int i = 1; i <= md.getColumnCount(); i++) {
                        Object value = rs.getObject(i);

                        // Print only class name; NEVER print value contents.
                        String runtimeClass = value == null
                                ? "<SQL NULL>"
                                : value.getClass().getName();

                        System.out.println(
                                "columnIndex=" + i
                              + " runtimeClass=" + runtimeClass);
                    }
                }
            }
        }
    }
}
~~~

Assume the `orders` table has `amount`, `attributes`, and `created_at` columns; `attributes` may be a DBMS-defined JSON/JSONB type. This example is an **investigative tool for test environments**; never run it broadly in production to log entire schemas or values. For LOBs, `SQLXML`, or very large payloads, `getObject` may trigger materializing data or creating resource-holding objects; if you only need metadata, **do not call `getObject` on large values**.

### Metadata Is Not a Promise About Runtime Classes

`getColumnClassName(i)` describes the Java class the driver expects `getObject` to produce. Actual results may differ depending on:

- SQL `NULL` values: `rs.getObject(i)` returns `null`, not an instance of any class.
- Driver/version/configuration changes altering mapping behavior or proprietary classes.
- DBMS UDTs or `OTHER` types handled differently per case.
- Application calling `getObject(i, Target.class)` instead of `getObject(i)`: the **requested target type** may differ from the default `getObject` class.

Never build business logic solely on `getColumnClassName` strings. Metadata is well suited for **contract verification** and diagnostics, while the mapping layer must enforce explicitly defined conversion rules.

## 5. Untyped `getObject` vs. Typed `getObject`

### 5.1. Reading Default `Object`

~~~java
Object raw = rs.getObject("amount");

if (raw == null) {
    // SQL NULL
} else if (raw instanceof java.math.BigDecimal) {
    java.math.BigDecimal amount = (java.math.BigDecimal) raw;
    // ...
} else {
    throw new SQLException(
            "Unable to map amount column from current runtime type");
}
~~~

This approach is needed when discovering types dynamically or handling a mixed group of types. However, if business code **already knows `amount` is `DECIMAL`**, calling `getBigDecimal` is simpler and more stable. Untyped `getObject` followed by casting to `BigDecimal` adds two steps where one standard getter suffices.

### 5.2. Requesting a Java Type with `getObject(column, Class<T>)`

JDBC 4.1/4.2 includes overloads to read objects into a specific target class when supported by the driver:

~~~java
import java.time.LocalDate;
import java.time.LocalDateTime;

LocalDate deliveryDate =
        rs.getObject("delivery_date", LocalDate.class);

LocalDateTime createdLocal =
        rs.getObject("created_local", LocalDateTime.class);
~~~

This method asks **the driver to convert the data** into the target type. It **is not simply a cast**. If the column type or driver does not support the conversion, JDBC may throw `SQLException` or `SQLFeatureNotSupportedException`; never assume any arbitrary Java class can be passed in.

For instance, the following is not a standard API to turn JSON automatically into a domain object:

~~~java
// No JDBC guarantee that the driver understands this application class.
OrderPayload payload =
        rs.getObject("attributes", OrderPayload.class);
~~~

To convert JSON into `OrderPayload`, the application needs a parsing/validation step using an appropriate library or dedicated converter after retrieving the SQL data via a driver-supported mechanism.

### 5.3. Choosing Getters by Data Semantics

| Scenario | Preferred Approach |
| --- | --- |
| `DECIMAL(19,2)` used for money | `getBigDecimal`, avoiding `getDouble` |
| Mandatory `BIGINT` | `getLong` plus `wasNull()` when distinguishing SQL NULL |
| `VARCHAR` | `getString` |
| `DATE` | `getObject(..., LocalDate.class)` if supported; fallback `getDate` |
| `TIMESTAMP` without time zone | `getObject(..., LocalDateTime.class)` if supported |
| SQL `ARRAY` | `getArray` instead of casting directly to `List<?>` |
| Large `BLOB` | `getBinaryStream` instead of `getBytes` loading the entire value |
| DBMS-specific JSON/UUID/INTERVAL | Driver-documented type, then convert to domain object |

Never pick an unsuitable getter based solely on a SQL column name. For large `NUMERIC`, `getLong` can overflow or drop fractional digits; for timestamps, converting through `java.util.Date` can obscure time-zone semantics.

## 6. Repository Example: Mapping by Contract Instead of Runtime Class

Suppose a SQL table has the following logical structure with standard types:

~~~sql
CREATE TABLE order_summary (
    id BIGINT PRIMARY KEY,
    total DECIMAL(19, 2) NOT NULL,
    posted_at_local TIMESTAMP NOT NULL,
    approved BOOLEAN
);
~~~

Syntax and `BOOLEAN`/`TIMESTAMP` support vary across DBMSs. The example assumes `posted_at_local` is a date-time **without a time zone**, and `approved` is nullable.

### 6.1. Driver-Independent Domain Object

~~~java
import java.math.BigDecimal;
import java.time.LocalDateTime;

public final class OrderSummary {
    private final long id;
    private final BigDecimal total;
    private final LocalDateTime postedAtLocal;
    private final Boolean approved;

    public OrderSummary(
            long id, BigDecimal total,
            LocalDateTime postedAtLocal, Boolean approved) {
        this.id = id;
        this.total = total;
        this.postedAtLocal = postedAtLocal;
        this.approved = approved;
    }

    public long id() { return id; }
    public BigDecimal total() { return total; }
    public LocalDateTime postedAtLocal() { return postedAtLocal; }
    public Boolean approved() { return approved; }
}
~~~

### 6.2. Mapper and JDBC Query

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDateTime;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class OrderSummaryRepository {
    private final DataSource dataSource;

    public OrderSummaryRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<OrderSummary> findById(long id)
            throws SQLException {

        String sql = "SELECT id, total, posted_at_local, approved "
                   + "FROM order_summary WHERE id = ?";

        try (Connection con = dataSource.getConnection();
             PreparedStatement ps = con.prepareStatement(sql)) {

            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                long orderId = rs.getLong("id");
                if (rs.wasNull()) {
                    throw new SQLException("Mandatory id must not be NULL");
                }

                BigDecimal total = rs.getBigDecimal("total");
                if (total == null) {
                    throw new SQLException("Mandatory total must not be NULL");
                }

                LocalDateTime postedAt =
                        rs.getObject("posted_at_local",
                                     LocalDateTime.class);
                if (postedAt == null) {
                    throw new SQLException(
                            "Mandatory posted_at_local must not be NULL");
                }

                boolean approvedValue = rs.getBoolean("approved");
                Boolean approved = rs.wasNull()
                        ? null
                        : Boolean.valueOf(approvedValue);

                return Optional.of(new OrderSummary(
                        orderId, total, postedAt, approved));
            }
        }
    }
}
~~~

Here, the code **does not ask what runtime class `getObject` returns**, because the schema and business domain already specify the target Java types. Each field is retrieved with an explicit, meaningful getter. If a driver lacks `getObject(..., LocalDateTime.class)` support, the application can write a controlled fallback adapter after testing.

### 6.3. Fallback for JDBC Drivers Not Yet Supporting `LocalDateTime`

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.LocalDateTime;

static LocalDateTime readLocalTimestamp(
        ResultSet rs, String column) throws SQLException {

    // Use when driver and column type have been tested with
    // TIMESTAMP without time zone.
    Timestamp value = rs.getTimestamp(column);
    return value == null ? null : value.toLocalDateTime();
}
~~~

This is an **intentional compatibility path**, not proof that all `TIMESTAMP` and time-zone cases convert accurately. If a column stores an absolute instant or `TIMESTAMP WITH TIME ZONE`, establish an explicit temporal contract and test the driver configuration.

**Never catch `SQLException` and silently try multiple converters on arbitrary columns.** A SQL error could indicate a dropped connection or a misspelled column name; catching it generically and treating it as "unsupported type" hides the root cause. Fallbacks should be selected based on verified driver capability/configuration or by catching unsupported-feature exceptions specifically.

## 7. DBMS-Specific Types: JSON, UUID, and INTERVAL

### 7.1. PostgreSQL `json`/`jsonb`

PostgreSQL provides `json` and `jsonb` types. Some pgJDBC versions return `org.postgresql.util.PGobject` from `getObject("attributes")`; this is a **driver-specific class**, not part of Java SE or the standard JDBC API.

~~~java
Object value = rs.getObject("attributes");

// Do not assume:
// String json = (String) value;

// Nor scatter casts to PGobject
// across all services and domain objects.
~~~

Possible strategies:

1. **Dedicated PostgreSQL adapter:** in the infrastructure layer, recognize/configure the `PGobject` used by your driver version, extract its content via driver APIs, and parse JSON; keep the dependency isolated in one place.
2. **Fetch text representation via SQL dialect:** when permitted by PostgreSQL, select `attributes::text AS attributes_json`, call `getString("attributes_json")`, and parse JSON.
3. **Driver-compatible text getter:** some drivers support `getString` on JSON/JSONB; verify on the actual driver rather than treating it as a universal rule for SQL `OTHER`.

PostgreSQL-specific example:

~~~sql
SELECT id, attributes::text AS attributes_json
FROM orders
WHERE id = ?;
~~~

~~~java
String jsonText = rs.getString("attributes_json");
if (jsonText != null) {
    // Parse/validate with the application's JSON library.
    // Do not treat raw JSON as a validated domain object.
}
~~~

Casting in SQL can fit small-to-medium payloads. For very large JSON values, `getString` still loads an entire value into a `String`; enforce size limits or adopt another handling design.

When **writing** JSONB, binding a `String` parameter may require a PostgreSQL-specific SQL cast:

~~~sql
INSERT INTO orders (id, attributes)
VALUES (?, CAST(? AS jsonb));
~~~

~~~java
ps.setLong(1, orderId);
ps.setString(2, jsonText); // JSON content is a parameter, not concatenated.
ps.executeUpdate();
~~~

JSON data must still be validated against business schemas; SQL casting does not replace checking required fields, size bounds, access rights, and data limits.

### 7.2. UUID

Many DBMSs support UUID or GUID in different ways. PostgreSQL has `uuid`, SQL Server has `uniqueidentifier`, while other systems store UUIDs as `CHAR(36)` or `BINARY(16)`.

One driver may return `java.util.UUID` directly, while another returns a string or byte array. Therefore:

~~~java
Object rawId = rs.getObject("external_id");

// If the application expects UUID, do not cast blindly:
if (rawId instanceof java.util.UUID) {
    java.util.UUID id = (java.util.UUID) rawId;
} else {
    // Use a converter tested for the active driver and SQL type,
    // instead of guessing every rawId is a String.
}
~~~

Some drivers support `rs.getObject("external_id", UUID.class)` or `ps.setObject(index, uuid)`, yet **never assume** this support exists on every DBMS. If the column is `CHAR(36)`, parse a format-checked string with `UUID.fromString` and handle `IllegalArgumentException` in the mapper layer without leaking sensitive values into public error messages.

### 7.3. INTERVAL, ENUM, Spatial, and Other Types

Types like PostgreSQL `interval`, `inet`, `jsonb`, DBMS-defined ENUMs, PostGIS geometry, or Oracle object types generally lack a single common Java type across all drivers. Some drivers return `String`, some return proprietary classes, and some require vendor extension APIs.

Never use a generic `String.valueOf(rs.getObject(i))` converter for all special types: a vendor object's `toString()` may not be a stable data representation, may expose unwanted info, and does not replace a parser or validator.

## 8. `ARRAY` Type and `java.sql.Array`

For a SQL array column, JDBC provides `java.sql.Array`. It **is not** `java.util.List` and **is not necessarily** `String[]`.

~~~java
import java.sql.Array;
import java.sql.ResultSet;
import java.sql.SQLException;

static long countArrayElements(ResultSet rs, String column)
        throws SQLException {

    Array array = rs.getArray(column);
    if (array == null) {
        return 0L; // Here business logic intentionally treats NULL as 0.
    }

    try {
        long count = 0L;

        try (ResultSet elements = array.getResultSet()) {
            // JDBC SQL ARRAY typically exposes elements through
            // two columns: INDEX at position 1 and VALUE at position 2.
            while (elements.next()) {
                long position = elements.getLong(1);
                Object element = elements.getObject(2);

                // Process element; avoid buffering everything into a List.
                count++;
            }
        }

        return count;
    } finally {
        array.free();
    }
}
~~~

`Array.getArray()` may return an in-memory materialized Java array; for large arrays, `Array.getResultSet()` may fit better if supported by the driver, though **there is no guarantee every driver streams** elements. For `NULL`, `getArray` returns `null`; an empty array is a **distinct** value from SQL `NULL`.

Although `element` is typed as `Object`, the runtime class of each element depends on the **SQL base type**, driver, and JDBC mapping. For instance, a numeric array holds numeric objects, yet never cast to `Integer[]` merely because the column is named `integers`. Use `Array.getBaseType()` and `getBaseTypeName()` to inspect element type metadata.

When writing arrays, a common approach is `Connection.createArrayOf(typeName, Object[])` followed by `PreparedStatement.setArray(index, array)`. However, not every DBMS supports SQL arrays, and `typeName` must match the driver's type definitions. Example:

~~~java
java.sql.Array tags = connection.createArrayOf(
        "varchar", new String[] {"new", "priority"});

try {
    ps.setArray(2, tags);
    ps.executeUpdate();
} finally {
    tags.free();
}
~~~

Here `"varchar"` is an illustrative element type name; check which names your specific driver accepts. Never pass user-supplied type or schema names into uncontrolled dynamic SQL.

## 9. `STRUCT`, UDTs, and Type Maps

A SQL `STRUCT` can represent a DBMS-defined structured type. JDBC provides `java.sql.Struct`, for example:

~~~java
import java.sql.Struct;

Object raw = rs.getObject("shipping_address");

if (raw instanceof Struct) {
    Struct structure = (Struct) raw;

    String sqlTypeName = structure.getSQLTypeName();
    Object[] attributes = structure.getAttributes();

    // Map each attribute strictly per the UDT definition.
}
~~~

`Struct.getAttributes()` materializes the attribute array in Java. For large or nested structures, watch memory usage and check nullability, child types, attribute order, and UDT versioning.

JDBC also provides `SQLData` and type maps linking UDT names to application-defined Java classes (e.g., via `Connection.getTypeMap()` and `setTypeMap()`). Still, UDT support and behavior **are not uniform across DBMSs and drivers**. Some drivers return proprietary objects rather than standard `Struct`.

**Do not conflate `STRUCT` with Java `record`.** `record` is a Java language feature, while `java.sql.Struct` is an interface representing a SQL structured type; an explicit mapper is needed to convert between them.

## 10. `BLOB`, `CLOB`, `SQLXML`, and Large-Data Resources

Some SQL types return Java values that **hold driver resources** or require access while `ResultSet`/`Connection` are open. The difference is not just the class, but also the **usage lifecycle**.

| SQL Type | Typical Reading API | Notes |
| --- | --- | --- |
| `BLOB` | `getBlob`, `getBinaryStream` | `getBytes` can allocate a very large byte array |
| `CLOB` | `getClob`, `getCharacterStream` | `getString` can materialize the entire content |
| `NCLOB` | `getNClob`, `getNCharacterStream` | Support varies by DBMS/driver |
| `SQLXML` | `getSQLXML`, then stream or `getString` | Must control XML parser and `SQLXML` lifecycle |
| `ARRAY` | `getArray`, `Array.getResultSet` | May materialize full array or hold DB resources |
| `STRUCT` | `getObject`/`Struct` | May have nested attributes and vendor classes |

Example processing a BLOB in chunks without loading everything into RAM:

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.sql.Blob;
import java.sql.ResultSet;
import java.sql.SQLException;

static long copyBlob(ResultSet rs, String column,
        OutputStream destination) throws Exception {

    Blob blob = rs.getBlob(column);
    if (blob == null) {
        return 0L; // NULL policy must be defined by business logic.
    }

    try {
        long totalBytes = 0L;

        try (InputStream input = blob.getBinaryStream()) {
            byte[] buffer = new byte[64 * 1024];
            int count;

            while ((count = input.read(buffer)) != -1) {
                destination.write(buffer, 0, count);
                totalBytes += count;
            }
        }

        return totalBytes;
    } finally {
        blob.free();
    }
}
~~~

Read the stream **before closing `ResultSet`, statement, or connection**. When a driver returns a LOB locator, closing resources early can break further reading. `free()` releases LOB resources at the JDBC API level; the caller owns `destination` (`OutputStream`), so this method does not close it.

For `SQLXML`, you can write:

~~~java
import java.sql.SQLXML;
import java.sql.ResultSet;

SQLXML xml = rs.getSQLXML("xml_payload");

if (xml != null) {
    try {
        // Small-data example: materialize XML into String.
        String value = xml.getString();

        // Parse XML with a parser configured against XXE/DTD
        // if payload comes from an untrusted source.
    } finally {
        xml.free();
    }
}
~~~

For large XML, prefer streams when supported by the driver instead of `getString`. When parsing untrusted XML, disable external entity resolution and XXE-prone features in the parser; **this is a separate security requirement** that `SQLXML` alone does not solve.

## 11. Writing Data: Does `setObject` Automatically Understand Every Type?

No. `PreparedStatement.setObject(index, value)` relies on JDBC mappings supported by the driver. For vendor types, the Java class alone may not identify which SQL type the DBMS expects.

Options:

| Data | Preferred API | Notes |
| --- | --- | --- |
| `BigDecimal` → `DECIMAL` | `setBigDecimal` | Preserves numeric representation; check precision/scale |
| `LocalDate` → `DATE` | `setObject` with JDBC 4.2 driver | Test support |
| Typed `NULL` | `setNull(index, Types.XXX)` | Avoids parameter ambiguity |
| SQL `ARRAY` | `createArrayOf` + `setArray` | Support depends on DBMS |
| `SQLXML` | `createSQLXML` + `setSQLXML` | Manage `free()` and ownership |
| Large LOB | `setBinaryStream`/`setCharacterStream` | Avoid holding entire payloads in `byte[]`/`String` |
| PostgreSQL JSONB | Bind string with `CAST(? AS jsonb)` or pgJDBC adapter | Dialect-specific SQL; does not replace validation |
| UDT/vendor | `setObject` with right type or driver API | Never assume `Types.OTHER` solves every case |

The overload `setObject(index, value, JDBCType.OTHER)` is merely a **request for the driver to convert the value** toward that target type; it does not standardize how every database interprets custom Java objects. Without a mapping, the driver may throw `SQLException` or `SQLFeatureNotSupportedException`.

For instance, a JSON string **does not automatically become a JSONB column value** merely because the app sends a `String`. With PostgreSQL, parameterized SQL casts can declare the type explicitly, though you must still handle syntax errors and size limits.

## 12. Errors and Portability: Never Cast Blindly

Code like the following invites runtime risks:

~~~java
// Wrong: SQL OTHER is not guaranteed to return String.
String rawJson = (String) rs.getObject("attributes");

// Wrong: a SQL ARRAY is not guaranteed to be a List.
java.util.List<?> tags =
        (java.util.List<?>) rs.getObject("tags");

// Wrong: DECIMAL should not be forced through double if exactness is needed.
double money = rs.getDouble("total");

// Wrong: logging arbitrary values may leak customer data.
System.out.println(rs.getObject("private_payload"));
~~~

The mapper layer should follow these principles:

1. **Document column contracts.** E.g., `total: DECIMAL(19,2) → BigDecimal`, `attributes: jsonb → validated JSON/DTO`.
2. **Prefer typed getters when the schema is known.** Tested `getBigDecimal`, `getString`, `getBlob`, `getArray`, `getObject(..., Class)`.
3. **Isolate vendor adapters.** Classes like `PGobject` must not appear across domain/service layers; confine them to tested infrastructure classes.
4. **Check `NULL` explicitly.** Primitive getters like `getLong` return default values on SQL NULL; call `wasNull()` right afterward.
5. **Never rely on `toString()` of vendor objects to parse data.** Not every driver guarantees it produces a round-trip format.
6. **Never catch `SQLException` and silently try another converter.** A SQL error may reflect connection, permission, or schema issues rather than an unsupported mapping.
7. **Keep error messages safe.** Log fixed query codes, allowlisted field names, controlled SQLStates, and error categories; never log entire rows, SQL parameters, or JSON payloads.
8. **Control memory.** For LOB/ARRAY/STRUCT, avoid materializing huge objects unnecessarily.

### Mapping Errors Differ from Database Access Errors

For example, `ClassCastException` typically indicates the application made a false assumption about the runtime class. `SQLException` in `getObject(index, SomeClass.class)` may mean the driver lacks conversion support, or may stem from connection or data errors. Never lump every failure into "driver bug" and discard context.

When using `SQLException.getSQLState()` and `getErrorCode()` for investigation, log them to internal diagnostic channels per policy rather than exposing raw SQL or unvetted driver messages in HTTP responses.

## 13. Workflow for Investigating a New SQL Type

When a project introduces a `jsonb`, vector, spatial, or UDT column, follow this sequence:

~~~mermaid
flowchart TD
    A["1. Read column/routine definition"] --> B["2. Record driver + DBMS + version"]
    B --> C["3. Inspect getColumnType/TypeName/ClassName"]
    C --> D["4. Test reading representative non-NULL and NULL values"]
    D --> E["5. Test supported getXxx/getObject(Class) methods"]
    E --> F["6. Write adapter converting to domain type"]
    F --> G["7. Test round-trips and failure cases"]
    G --> H["8. Measure memory/resources on large data"]
~~~

Do not immediately pull in driver-specific dependencies if standard JDBC APIs or parameterized SQL queries with explicit output types suffice. Conversely, when specialized data needs efficient handling, an **isolated, tested vendor adapter** beats a chain of uncontracted casts.

## 14. Integration Testing for Standard and Vendor-Specific Mappings

Tests using only a mocked `ResultSet` verify that your mapper invokes a getter, yet **do not prove** which runtime class the real driver returns. Testing must use the actual database and driver.

| Case | Objective |
| --- | --- |
| `DECIMAL(19,2)` containing `123.45` | Reads exact `BigDecimal`, without going through `double` |
| `BIGINT` with `NULL` in nullable column | `getLong` + `wasNull` distinguishes SQL NULL from 0 |
| `DATE`, `TIMESTAMP` | Reads into Java Time with accurate date/time semantics and time-zone checks |
| `JSONB` with object/array/null | Metadata and runtime class match driver; adapter parses cleanly |
| Structurally invalid business JSON | Converter throws contract error without logging raw payload |
| UUID in native type or `CHAR(36)` | Converter produces `UUID`; also test malformed inputs |
| SQL `ARRAY` empty/NULL/populated | Reads elements accurately; calls `free()`; distinguishes NULL from empty array |
| Multi-level `STRUCT` | Handles attribute order and nulls per DBMS |
| Large `BLOB` | Streams in chunks without loading everything into RAM |
| `SQLXML` | Reads and parses securely; cleans up via `free()` |
| Driver version change | Detects shifts in `getColumnClassName`/`getObject` if any |
| `getObject(..., Target.class)` unsupported | Adapter falls back cleanly without masking other errors |
| Re-writing read values (round-trip) | Verifies precision, time zone, schema, and parameter binding |

Key tests should explicitly record **driver version, DBMS version, schema, column type, and expected values**. Results on one JDBC driver do not prove portability to another.

### Code Review Checklist

- [ ] I distinguish `Types` codes, SQL type names, and Java runtime classes.
- [ ] I verify the column contract before choosing getters and DTOs.
- [ ] I do not treat `Types.OTHER` as a specific Java type.
- [ ] I do not cast `getObject` results to classes not guaranteed by the driver.
- [ ] I prefer `getBigDecimal` for decimals without sacrificing precision.
- [ ] I check SQL NULL properly, including `wasNull()` with primitives.
- [ ] I keep vendor adapters isolated from domain and public APIs.
- [ ] I manage `Blob`/`Clob`/`SQLXML`/`Array` lifecycles when present.
- [ ] I have tested metadata, runtime types, nulls, and round-trips against a real DBMS.
- [ ] I never log sensitive values or unvetted driver messages.

## 15. Self-Practice Exercises

**Exercise 1 — Distinguishing three results.** A PostgreSQL column is declared `jsonb`; `getColumnType` returns `Types.OTHER`, `getColumnTypeName` returns `jsonb`, and `getObject` returns `PGobject`. Explain why these three results do not contradict one another.

**Exercise 2 — Fixing a cast.** The following code breaks on some drivers:

~~~java
String payload = (String) rs.getObject("attributes");
~~~

Propose a reading approach based on a dedicated pgJDBC adapter or a PostgreSQL SQL query returning a typed text representation, followed by JSON parsing/validation.

**Exercise 3 — Checking `NULL`.** Column `approved BOOLEAN` allows nulls. How do you return a three-state `Boolean` (`true`, `false`, and `null`) when the driver supports `getBoolean`?

**Exercise 4 — SQL arrays.** Why is `(List<?>) rs.getObject("tags")` an unsafe assumption? Which APIs work with SQL ARRAY and how are resources released?

**Exercise 5 — UUID/JSON/INTERVAL.** A new driver release changes the runtime class of `getObject("vendor_value")`. How many domain classes should require edits in a well-designed application? Explain how to isolate the change in an adapter.

**Exercise 6 — Temporal types.** Should a `TIMESTAMP WITHOUT TIME ZONE` column always map to `Instant`? What information is missing when you only have `LocalDateTime`?

**Answer hints:** (1) Each result describes a different layer: JDBC code, DBMS type name, and runtime class; (2) read via an adapter or `attributes::text` in a parameterized query; (3) `boolean value = rs.getBoolean(...)` followed immediately by `rs.wasNull()`; (4) use `getArray`/`Array.getResultSet` or `getArray()`, and call `free()`; (5) ideally only the adapter + tests; (6) no, `LocalDateTime` lacks `ZoneId`/offset and requires an explicit time-zone policy and column type.

---

**Remember:** `Types` and `JDBCType` define **SQL type codes in the JDBC protocol**, whereas `ResultSet.getObject` returns **driver-mapped Java values**. These two concepts are related yet distinct. For resilient systems, select getters from schema contracts, inspect metadata when needed, isolate vendor dependencies, and verify runtime types against the **real DBMS and driver**.
