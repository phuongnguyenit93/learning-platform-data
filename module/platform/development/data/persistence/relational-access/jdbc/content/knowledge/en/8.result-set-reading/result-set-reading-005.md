# Choosing `getXxx` vs. `getObject` Based on the Expected Type in JDBC

## 1. Reading Data from `ResultSet`: SQL Types and Java Types

In the **ResultSet Reading** chapter, a common decision is whether to use `getString()`, `getInt()`, `getBigDecimal()`, `getDate()`, or `getObject()` when retrieving a column's value. **JDBC (Java Database Connectivity)** is the Java API for accessing relational databases; after executing a query, `java.sql.ResultSet` lets you retrieve SQL values and convert them into Java values.

Suppose a product table has columns `id BIGINT`, `name VARCHAR`, `price DECIMAL`, `discount_percent INTEGER`, and `listed_on DATE`. When reading a row, you usually want to receive:

| SQL column | Desired Java type | Typically suitable read method |
| --- | --- | --- |
| `id BIGINT NOT NULL` | `long` | `rs.getLong("id")` |
| `name VARCHAR NOT NULL` | `String` | `rs.getString("name")` |
| `price DECIMAL(12, 2) NOT NULL` | `BigDecimal` | `rs.getBigDecimal("price")` |
| `discount_percent INTEGER NULL` | `Integer` (nullable) | `rs.getObject("discount_percent", Integer.class)` when driver supports it |
| `listed_on DATE NULL` | `LocalDate` (nullable) | `rs.getObject("listed_on", LocalDate.class)` with a compliant JDBC 4.2 driver |

**There is no single best getter for every column.** The right choice depends on the SQL type, the Java type the business layer expects, whether the column can contain `NULL`, and the JDBC driver's conversion support.

After this lesson, you will know when to choose a specialized `getXxx` getter, when to choose `getObject` with or without specifying a target class, how to detect SQL `NULL`, and how to map safely to a DTO/record without keeping `ResultSet` open.

## 2. Getter Forms: `getXxx` and `getObject`

A `ResultSet` provides several groups of getters:

~~~java
// Specialized getters returning the Java type specified in the method name.
String name = rs.getString("name");
long id = rs.getLong("id");
BigDecimal price = rs.getBigDecimal("price");

// General getter: the concrete Java type depends on SQL/driver mapping.
Object raw = rs.getObject("price");

// Typed getter using Class<T> to request a specific Java type.
BigDecimal typed = rs.getObject("price", BigDecimal.class);
~~~

| Read method | Declared Java return type | Strengths | Things to watch out for |
| --- | --- | --- | --- |
| `getInt()`, `getLong()`, `getBoolean()` | Primitive types like `int`, `long`, `boolean` | Concise for columns guaranteed non-`NULL` | SQL `NULL` is returned as a default value; requires `wasNull()` if nullable. |
| `getString()`, `getBigDecimal()` | Specific object types | Readable; returns `null` when SQL column is `NULL` | Choose a getter compatible with the SQL type to avoid losing meaning. |
| `getDate()`, `getTimestamp()` | `java.sql.Date`, `java.sql.Timestamp` | Widely supported across drivers; convertible to `java.time` | Requires manual type conversion and clear time zone semantics. |
| `getObject(column)` | `Object` | Useful for dynamic handling when column type is unknown | Runtime type is decided by JDBC mapping/driver; blind casting fails easily. |
| `getObject(column, Class<T>)` | `T`, e.g., `Integer`, `LocalDate` | Expresses expected Java type clearly; preserves `null` for reference types | Use only when the driver supports the requested conversion. |

`getXxx` may perform conversions supported by JDBC/the driver; for instance, some drivers allow `getString()` on numeric columns. However, **being convertible does not always make it the right choice**: reading monetary amounts as `double` can lose precision, and reading timestamps as `String` often ties code to driver formatting.

## 3. Read the Right Row and Identify the Right Column

After `executeQuery()`, the `ResultSet` cursor is **before the first row**. Only when `next()` returns `true` is the cursor positioned on a valid row for calling getters:

~~~java
String sql = "SELECT id, name, price FROM product ORDER BY id";
try (PreparedStatement ps = connection.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {
    while (rs.next()) {
        long id = rs.getLong("id");
        String name = rs.getString("name");
        BigDecimal price = rs.getBigDecimal("price");
        System.out.println(id + " | " + name + " | " + price);
    }
}
~~~

Getters accept either a **column position** or a **column label**:

~~~java
long idByIndex = rs.getLong(1);     // First result column.
long idByLabel = rs.getLong("id");  // Column with label "id".
~~~

Column indices in `ResultSet` start at **1**, which is unrelated to `?` parameter indices in `PreparedStatement`. When SQL uses an alias, label-based getters must use that alias:

~~~sql
SELECT p.price AS unit_price FROM product p
~~~

~~~java
BigDecimal price = rs.getBigDecimal("unit_price");
~~~

Label-based getters make code easier to understand when column order in `SELECT` changes. If a query joins multiple tables with duplicate column names, assign distinct aliases instead of reading by an ambiguous label.

## 4. `NULL`: The Most Important Difference Between Primitive and Object Getters

SQL `NULL` means there is no defined value. With object-returning getters such as `getString()` or `getBigDecimal()`, SQL `NULL` is normally returned as Java `null`.

Conversely, primitive getters **cannot return Java `null`**:

| Getter | When SQL has a value | When SQL is `NULL` |
| --- | --- | --- |
| `getInt()` | Converted `int` value | `0` |
| `getLong()` | Converted `long` value | `0L` |
| `getBoolean()` | `true` or `false` | `false` |
| `getDouble()` | `double` value | `0.0` |
| `getString()` | `String` | `null` |
| `getBigDecimal()` | `BigDecimal` | `null` |
| `getObject()` | Appropriate object | `null` |

Therefore, if `discount_percent INTEGER` can be `NULL`, the following loses information:

~~~java
int discount = rs.getInt("discount_percent");
// discount == 0 could be an actual 0 or SQL NULL.
~~~

### 4.1. Approach One: `getInt()` Combined with `wasNull()`

`ResultSet.wasNull()` reports whether **the most recently read column getter** encountered SQL `NULL`:

~~~java
int value = rs.getInt("discount_percent");
Integer discountPercent = rs.wasNull() ? null : value;
~~~

Call `wasNull()` **immediately after** the getter being checked. The following does not do what was intended:

~~~java
int discount = rs.getInt("discount_percent");
String name = rs.getString("name");
boolean missingDiscount = rs.wasNull(); // Checks "name", no longer "discount".
~~~

If `name` is not `NULL`, `missingDiscount` will be `false` even when `discount_percent` is SQL `NULL`.

### 4.2. Approach Two: `getObject(..., Integer.class)`

When the driver supports it, you can request an `Integer` object directly:

~~~java
Integer discountPercent =
        rs.getObject("discount_percent", Integer.class);
// SQL NULL -> Java null; SQL 0 -> Integer.valueOf(0).
~~~

This avoids the `wasNull()` check and expresses the nullable semantics of the property directly. If the driver does not support converting to `Integer.class`, choose a supported getter and use `wasNull()`.

Similarly, a `BOOLEAN NULL` column can be read with `Boolean flag = rs.getObject("flag", Boolean.class)` when supported by the driver. Only use `boolean flag = rs.getBoolean("flag")` if the column is guaranteed non-`NULL`, or when you have explicitly decided to treat `NULL` as `false`.

## 5. Choosing Getters by Data Type Group

### 5.1. Integers: `getInt`, `getLong`, or `getObject`?

For `INTEGER NOT NULL`, `getInt()` fits well. For `BIGINT NOT NULL`, `getLong()` preserves the full range better than `getInt()`. For `INTEGER NULL`, use `getObject(..., Integer.class)` when available, or `getInt()` followed by `wasNull()`.

~~~java
long orderId = rs.getLong("id");                  // BIGINT NOT NULL.
Integer rating = rs.getObject("rating", Integer.class); // INTEGER NULL.
~~~

Avoid narrowing a `BIGINT` to `int` when values may exceed the range. Some conversions may throw `SQLException` or behave differently across drivers; do not rely on out-of-range numeric conversions.

### 5.2. Money and Exact Decimals: `getBigDecimal()`

For `DECIMAL` or `NUMERIC` used for money, loyalty points, or measurements requiring decimal precision, prefer:

~~~java
BigDecimal total = rs.getBigDecimal("total_amount");
~~~

`BigDecimal` represents decimal numbers accurately by value and scale. `getDouble()` returns binary floating-point numbers, which can introduce representation errors in monetary calculations:

~~~java
// Avoid using double by default for money:
double total = rs.getDouble("total_amount");

// Prefer:
BigDecimal exactTotal = rs.getBigDecimal("total_amount");
~~~

`getObject("total_amount")` also commonly returns `BigDecimal` for `DECIMAL/NUMERIC`, though the exact type must be verified per driver. When type clarity is needed, you can use `getObject("total_amount", BigDecimal.class)` if supported by the driver, or `getBigDecimal()` directly.

### 5.3. Strings, Binary, and Large Types

For `CHAR`, `VARCHAR`, and `TEXT`, `getString()` is usually the clearest choice. For small binary data, `getBytes()` returns `byte[]`:

~~~java
String title = rs.getString("title");
byte[] thumbnail = rs.getBytes("thumbnail");
~~~

For `BLOB`, `CLOB`, or large payloads, consider `getBinaryStream()`, `getCharacterStream()`, `getBlob()`, or `getClob()` depending on driver support and reading requirements. Loading the entire payload via `getBytes()` or `getString()` can consume excessive memory.

Streams or `Blob/Clob` objects may depend on the lifecycle of the `ResultSet`/`Connection`; read them while resources remain open and release them according to the API contract. Do not return streams or LOB handles to callers after the connection is closed unless the driver documentation explicitly guarantees it.

### 5.4. Dates and Times: `java.sql` vs. `java.time`

Traditional JDBC provides `getDate()`, `getTime()`, and `getTimestamp()` returning `java.sql.Date`, `java.sql.Time`, and `java.sql.Timestamp`. In modern Java applications, `LocalDate`, `LocalTime`, `LocalDateTime`, or `OffsetDateTime` are usually preferred.

| SQL type | Appropriate Java type | How to read |
| --- | --- | --- |
| `DATE` | `LocalDate` | `getObject("day", LocalDate.class)` when driver supports JDBC 4.2 |
| `TIME` without time zone | `LocalTime` | `getObject("start_time", LocalTime.class)` when supported |
| `TIMESTAMP` without time zone | `LocalDateTime` | `getObject("created_at", LocalDateTime.class)` when supported |
| `TIMESTAMP WITH TIME ZONE` | `OffsetDateTime` | `getObject("event_time", OffsetDateTime.class)` when supported by driver/DBMS |

Example:

~~~java
LocalDate listedOn = rs.getObject("listed_on", LocalDate.class);
LocalDateTime createdAt = rs.getObject("created_at", LocalDateTime.class);
~~~

If the driver does not support direct mapping for `DATE`, convert using the traditional approach:

~~~java
java.sql.Date date = rs.getDate("listed_on");
LocalDate listedOn = date == null ? null : date.toLocalDate();
~~~

For `TIMESTAMP` without a time zone, a common fallback is:

~~~java
java.sql.Timestamp timestamp = rs.getTimestamp("created_at");
LocalDateTime createdAt =
        timestamp == null ? null : timestamp.toLocalDateTime();
~~~

**Pay attention to time semantics:** `LocalDateTime` carries no time zone or offset. It does not by itself represent an absolute instant. For data requiring a global instant, understand the exact SQL type, session time zone, and DBMS/driver conversion rules; do not arbitrarily attach `ZoneId.systemDefault()` and assume the value is correct.

### 5.5. DBMS-Specific Types

Some DBMSs support `UUID`, `JSON`, `ARRAY`, geometric types, or user-defined types. `getObject()` may return driver-specific objects; some drivers support `getObject("id", UUID.class)`, while others require reading `String` or using dedicated APIs.

Do not assume `getObject("payload")` always returns `Map<String, Object>` for JSON columns or `getObject("tags")` always returns `String[]` for ARRAY columns. For ARRAY, JDBC provides the `java.sql.Array` interface; that object also needs to be released with `free()` when no longer in use.

## 6. How Does `getObject(column)` Differ from `getObject(column, Class<T>)`?

The two overloads serve different purposes:

~~~java
Object raw = rs.getObject("value");            // Driver decides actual type.
Integer n = rs.getObject("value", Integer.class); // Application requests Integer.
~~~

### 6.1. `getObject(column)`: Useful for Dynamic Data Readers

When building a reporting tool whose schema is not known ahead of time, you can read each column as `Object`:

~~~java
ResultSetMetaData meta = rs.getMetaData();
int columnCount = meta.getColumnCount();

while (rs.next()) {
    for (int column = 1; column <= columnCount; column++) {
        String label = meta.getColumnLabel(column);
        Object value = rs.getObject(column);
        System.out.println(label + " = " + value);
    }
}
~~~

Here, `meta.getColumnLabel(column)` retrieves the display label (including alias if present), while `getObject(column)` receives a value whose runtime type is determined by JDBC and driver mapping. For dynamic reading, `meta.getColumnType(column)`, `meta.getColumnTypeName(column)`, or `getColumnClassName(column)` can clarify the data type.

Do not cast by guesswork:

~~~java
// Risks ClassCastException if the driver does not return Long.
Long value = (Long) rs.getObject("some_number");
~~~

When the schema is fixed and you know the desired type, use an appropriate getter or `getObject(..., Class<T>)` to make intent explicit.

### 6.2. `getObject(column, Class<T>)`: Clear Output Contract

The `getObject(int/String, Class<T>)` overload was introduced in JDBC 4.1. You pass a specific **reference type**:

~~~java
Integer quantity = rs.getObject("quantity", Integer.class);
BigDecimal price = rs.getObject("price", BigDecimal.class);
LocalDate listedOn = rs.getObject("listed_on", LocalDate.class);
~~~

When the column is SQL `NULL`, the result is Java `null`. If the driver does not support the target type or conversion, the call may throw `SQLException` (including `SQLFeatureNotSupportedException`). Passing `LocalDate.class` requires appropriate driver mapping support; not all driver versions provide the same level of JDBC 4.2 support.

**Do not use `int.class` as the target type expecting to receive `null`**: choose `Integer.class` or a compatible reference type. Even when using typed getters, the application must still verify SQL data compatibility and value ranges.

## 7. Complete Example: Mapping a Row to a Java Record

Suppose the `product` table is defined as:

~~~sql
CREATE TABLE product (
    id               BIGINT PRIMARY KEY,
    name             VARCHAR(200) NOT NULL,
    price            DECIMAL(12, 2) NOT NULL,
    discount_percent INTEGER NULL,
    active           BOOLEAN NOT NULL,
    listed_on        DATE NULL,
    created_at       TIMESTAMP NOT NULL
);

INSERT INTO product
    (id, name, price, discount_percent, active, listed_on, created_at)
VALUES
    (42, 'Bàn phím cơ', 890000.00, NULL, TRUE,
     DATE '2026-11-16', TIMESTAMP '2026-11-16 09:30:00');
~~~

The SQL uses a `BOOLEAN` type and common date/time literal syntax; support and declaration details may vary by DBMS. In Java, define a record to clearly reflect which columns are nullable:

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;

public record Product(
        long id,
        String name,
        BigDecimal price,
        Integer discountPercent,
        boolean active,
        LocalDate listedOn,
        LocalDateTime createdAt) {}
~~~

The repository chooses getters according to the **type expected in the record**, while accounting for SQL constraints and JDBC driver capabilities:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class ProductRepository {
    private final DataSource dataSource;

    public ProductRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<Product> findById(long productId) throws SQLException {
        String sql = """
                SELECT id, name, price, discount_percent,
                       active, listed_on, created_at
                FROM product
                WHERE id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, productId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                Product product = new Product(
                        rs.getLong("id"),
                        rs.getString("name"),
                        rs.getBigDecimal("price"),
                        rs.getObject("discount_percent", Integer.class),
                        rs.getBoolean("active"),
                        rs.getObject("listed_on", LocalDate.class),
                        rs.getObject("created_at", LocalDateTime.class));

                return Optional.of(product);
            }
        }
    }
}
~~~

The example uses Java 17 or newer for `record` and text blocks, and a JDBC driver supporting `LocalDate`/`LocalDateTime` mapping via `getObject(Class<T>)`. `DataSource` must be configured beforehand. `findById()` closes `ResultSet`, `PreparedStatement`, and `Connection` before returning `Product`, so the object no longer depends on the cursor.

Explanation of each choice:

1. `id BIGINT PRIMARY KEY` is guaranteed non-`NULL`: use `getLong()`.
2. `name VARCHAR NOT NULL`: use `getString()`.
3. `price DECIMAL NOT NULL`: use `getBigDecimal()` to preserve precision.
4. `discount_percent INTEGER NULL`: use `getObject(..., Integer.class)` to distinguish **0** from **`null`**.
5. `active BOOLEAN NOT NULL`: use `getBoolean()` and receive `boolean`.
6. `listed_on DATE NULL`: use `getObject(..., LocalDate.class)`, receiving `null` when no date is present.
7. `created_at TIMESTAMP NOT NULL`: use `getObject(..., LocalDateTime.class)` if the driver is compatible.

If working with a driver that does not support `getObject(..., Integer.class)` or `java.time` mappings, replace the corresponding lines with `getInt()` + `wasNull()`, `getDate()` + `toLocalDate()`, and `getTimestamp()` + `toLocalDateTime()`. Always test against the actual DBMS and driver version.

## 8. Avoiding Silent Type Conversions and Data Loss

Some getter choices may **execute without error** yet produce unexpected data:

| Choice | Risk | Better choice |
| --- | --- | --- |
| `getDouble("price")` for monetary `DECIMAL` | Binary floating-point error when representing decimals | `getBigDecimal("price")` |
| `getInt("id")` for `BIGINT` | Value may overflow `int` range | `getLong("id")` |
| `getInt("nullable_count")` treating `0` as an actual count | Fails to distinguish SQL `NULL` from 0 | `getObject(..., Integer.class)` or `getInt()` + `wasNull()` |
| `getBoolean("optional_flag")` defaulting to `false` | Fails to distinguish SQL `NULL` from `false` | `getObject(..., Boolean.class)` when supported |
| `getString("created_at")` for time handling | Must parse string; depends on format and time zone | Appropriate temporal getter |
| `(Long) getObject("some_number")` | May receive a runtime type other than `Long` | `getLong()` or `getObject(..., Long.class)` |
| `getBytes()` for very large BLOB columns | Loads entire payload into memory | Driver-appropriate stream/LOB |

**An invalid conversion may throw `SQLException`.** Do not assume getters will truncate decimals, cast, or round identically across drivers. For precision-sensitive data, decide SQL and Java types right in the data model.

### When a Java Enum Type Is Needed

For a `status VARCHAR` column, read the string and convert it to an enum according to application rules:

~~~java
enum OrderStatus { NEW, PAID, CANCELLED }

String rawStatus = rs.getString("status");
OrderStatus status =
        rawStatus == null ? null : OrderStatus.valueOf(rawStatus);
~~~

Converting to an enum can throw `IllegalArgumentException` if the DB contains a value outside the allowed set. That is a mapping/application-rule error that needs explicit handling, not an automatic capability of `getObject(..., OrderStatus.class)`.

## 9. Common Errors and Diagnostics

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `SQLException` when calling a getter | Wrong column label, column missing from `SELECT`, or unsupported type conversion | Check aliases, SQL type, and getter kind. |
| `ClassCastException` when casting `getObject()` result | Actual Java type differs from guessed type | Check metadata or use an appropriate `getObject(column, Class<T>)`. |
| `0` appears for a nullable column | Used primitive getter without calling `wasNull()` | Use a wrapper or call `wasNull()` immediately after the getter. |
| `wasNull()` gives confusing results | Another getter was called before `wasNull()` | Place `wasNull()` immediately after the getter being checked. |
| `SQLFeatureNotSupportedException` with `getObject(Class<T>)` | Driver does not support target type conversion | Use traditional getters and convert manually. |
| Date/time shifted unexpectedly | Confused zoned vs. unzoned types or DBMS-specific mapping | Check SQL type, session time zone, and driver. |
| Unexpected fractional digits in monetary data | Read via `double` instead of exact decimal | Use `BigDecimal`. |
| `ResultSet is closed` or resource error | Accessed getter after closing `ResultSet`/`Statement`/`Connection` | Map all needed data inside `try-with-resources`. |
| Missing rows when reading a list | Used `if (rs.next())` instead of `while` | Use `while (rs.next())` when multiple rows need to be read. |

When checking mappings during development, `ResultSetMetaData` helps inspect column details:

~~~java
ResultSetMetaData meta = rs.getMetaData();
int column = 1;
System.out.println(meta.getColumnLabel(column));
System.out.println(meta.getColumnTypeName(column));
System.out.println(meta.getColumnClassName(column));
~~~

`getColumnClassName()` reports the Java class name that the driver metadata associates with default `getObject()` reads; it is not a guarantee that every `getObject(column, AnyClass.class)` call will succeed. Metadata output and available conversions should be verified against the actual driver.

## 10. Practice: Choosing a Getter for Each Case

**Exercise 1 — Distinguish 0 from SQL NULL.** The `inventory` table has `reserved_quantity INTEGER NULL`. Read it as `Integer` to represent both `0` and `null`. Two valid answers when the driver supports it:

~~~java
Integer reserved = rs.getObject("reserved_quantity", Integer.class);

// Or:
int raw = rs.getInt("reserved_quantity");
Integer reservedAlternative = rs.wasNull() ? null : raw;
~~~

**Exercise 2 — Preserve precision.** Should `unit_price DECIMAL(10,2)` be read as `BigDecimal` or `double` if used to compute line totals? The right choice is **`BigDecimal`**, because it preserves exact decimal value and scale.

**Exercise 3 — Reading a nullable date.** `completed_on DATE NULL` must become `LocalDate`. Use `getObject("completed_on", LocalDate.class)` if the driver supports it; otherwise, use `getDate()`, check for `null`, and call `toLocalDate()`.

**Exercise 4 — Spot the bug.**

~~~java
int quantity = rs.getInt("quantity");
String description = rs.getString("description");
boolean missingQuantity = rs.wasNull();
~~~

The bug is that `wasNull()` checks **`description`**, because that was the most recent getter. Call `wasNull()` immediately after `getInt("quantity")`.

**Exercise 5 — Dynamic data model.** When writing a tool to display an arbitrary table whose column types are unknown, use `ResultSetMetaData` to read column labels/types, then call `getObject(column)` while accounting for runtime types and special LOB/ARRAY values.

## 11. Getter Decision Checklist

- Determine the column's SQL type and the Java type the method needs to return, rather than picking the easiest getter to type.
- For **`NOT NULL`** columns of compatible primitive types, `getInt()`, `getLong()`, and `getBoolean()` are usually appropriate.
- For nullable columns where default values and SQL `NULL` must be distinguished, choose `getObject(..., Wrapper.class)` when supported, or use a primitive getter followed immediately by `wasNull()`.
- For `DECIMAL/NUMERIC` requiring accuracy, use `BigDecimal`; for `VARCHAR` use `String`.
- For `DATE/TIME/TIMESTAMP`, evaluate `java.time` and JDBC 4.2 support while clearly defining time zone semantics.
- For unknown types, `getObject(column)` and `ResultSetMetaData` are helpful; never cast blindly.
- Read columns by **clear label/alias**, call getters while the cursor is on a valid row, and map to DTO/record before closing `ResultSet`.
- Test against the exact DBMS and JDBC driver used in the project, as extended conversions can differ.

**Key takeaway:** choose **`getXxx` when you know the SQL type and the expected Java type**; choose **`getObject(column, Class<T>)` when you want to specify the target type—especially nullable reference types or `java.time`—and the driver supports that conversion**. `getObject(column)` is useful for dynamic reading, provided you inspect the returned type. Whichever approach you pick, handle SQL `NULL` accurately, preserve data precision, and close JDBC resources properly.
