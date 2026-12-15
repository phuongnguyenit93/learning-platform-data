# JDBC: Typed getObject by Class and Type Conversions Supported by the JDBC Driver

## 1. Goal: Retrieving SQL Data as the Desired Java Type

When reading a row from a **ResultSet**, the application needs to convert a SQL column value into a strongly typed Java value. JDBC provides two common call styles:

~~~java
Object raw = resultSet.getObject("amount");                // Java type chosen by the driver.
BigDecimal amount = resultSet.getObject("amount", BigDecimal.class);
LocalDate date = resultSet.getObject("event_date", LocalDate.class);
~~~

This is an **illustrative snippet** inside a code block that already has a **ResultSet resultSet** pointing to a valid row, not a standalone program.

- **getObject(column)** without a Class argument returns an **Object** according to the driver/JDBC default mapping; using another type may require type checks and casting.
- **getObject(column, Class<T>)** asks the driver to return the value as **T** and attempt to convert the SQL value to the requested Java type **if that conversion is supported**.
- The **Class<T>** parameter makes the return type explicit at compile time; it **does not guarantee** that every SQL type → Java class pair works on every driver.
- **getObject** only reads and converts data. It **does not modify data**, **does not change the SQL type stored in the table**, and is not the same as server-side SQL casting via **CAST/CONVERT**.

For example: a **DECIMAL(12,2)** column should be read with **BigDecimal.class** to preserve exact decimal precision; **DATE** fits **LocalDate.class**; a **UUID** column may be read with **UUID.class** on a driver that supports the UUID type (such as H2). Do not assume every driver automatically converts arbitrary JSON strings, UUIDs, or timestamps into any Java class.

**Right mindset:** Choose the Java type by **data semantics**, verify the **SQL column type**, and then check the **conversion capabilities of the JDBC driver version in use**.

## 2. JDBC Overloads and Usage

**ResultSet** defines two typed overloads:

~~~java
<T> T getObject(int columnIndex, Class<T> type) throws SQLException;
<T> T getObject(String columnLabel, Class<T> type) throws SQLException;
~~~

- **columnIndex** is **1**-based according to the column position in the query result, not the column ordinal in the underlying table.
- **columnLabel** is the column label in the ResultSet. With **SELECT price AS amount**, the label is **amount**; use distinct, non-duplicate labels to avoid reading the wrong column in a JOIN.
- **type** is a non-null **Class<T>** object, e.g., **Integer.class**, **String.class**, **BigDecimal.class**, **LocalDate.class**, **OffsetDateTime.class**.
- If the SQL cell contains **NULL**, getObject returns **null**, even with the Class overload; therefore use wrappers like **Integer**, **Long**, **Boolean** instead of unboxing directly to a primitive.
- **resultSet.next()** must be called successfully before reading; reading a wrong label/index, a closed ResultSet, or an unsupported conversion can cause a **SQLException**.
- If the overload itself is unsupported by the driver, the driver throws **SQLFeatureNotSupportedException** (a subclass of SQLException). An unsupported SQL → Java conversion pair **can also throw a plain SQLException**; do not catch only SQLFeatureNotSupportedException and assume all other conversions are supported.

**CallableStatement** has similar overloads for stored procedure **OUT parameters**:

~~~java
<T> T getObject(int parameterIndex, Class<T> type) throws SQLException;
<T> T getObject(String parameterName, Class<T> type) throws SQLException;
~~~

That API is used after registering an OUT parameter and executing the procedure call. Support for data types, parameter names, and stored procedures varies by database/driver. This article focuses on **ResultSet** to analyze type conversion when reading query rows.

### What Do Generics Provide?

~~~java
Integer count = resultSet.getObject("quantity", Integer.class);
~~~

The **count** variable has type **Integer** at compile time. There is no need for a manual cast **(Integer) resultSet.getObject("quantity")**. However, the compiler only checks the Java generic relationship; **the driver decides at runtime** whether it can convert the current SQL type into Integer. A conversion can fail due to incompatible SQL types, out-of-range numeric data, or differing driver support.

Passing **Object.class** or **String.class** for every column does not automatically produce a universal canonical format. Choose meaningful types, use explicit application converters when needed, and avoid relying on hard-to-control implicit conversions.

## 3. Common SQL → Java Mappings in Modern JDBC

The table below shows **sensible type choices**, not a guarantee that every driver supports every conversion. Core mappings are part of JDBC; **java.time** was introduced in JDBC 4.2 and is supported by many current drivers.

| SQL Column Type | Common Java Type with getObject(..., Class) | Notes |
| --- | --- | --- |
| INTEGER | **Integer.class** | SQL NULL → null; check numeric range |
| BIGINT | **Long.class** | Avoid reading as Integer if overflow is possible |
| BOOLEAN | **Boolean.class** | SQL boolean representation varies by DB |
| DECIMAL / NUMERIC | **BigDecimal.class** | Preserves precision and scale; avoid Double for money |
| CHAR / VARCHAR | **String.class** | Conversion from string to number/date depends on driver and format |
| DATE | **LocalDate.class** | Calendar date without time or time zone |
| TIME (without time zone) | **LocalTime.class** | Local time without implying an absolute instant |
| TIMESTAMP (without time zone) | **LocalDateTime.class** | Date-time without offset or zone |
| TIME WITH TIME ZONE | **OffsetTime.class** | Only when database/driver supports this SQL type and mapping |
| TIMESTAMP WITH TIME ZONE | **OffsetDateTime.class** | DB offset/timezone storage policy must be understood |
| BINARY/VARBINARY | **byte[].class** if supported by driver | Consider streams and memory management for large data |
| Database UUID | **UUID.class** if supported by driver | **Not** a universal mapping across all JDBC drivers |
| JSON/JSONB, ARRAY, GEOMETRY, vendor types | **Per driver documentation** | May return String, byte[], java.sql.Array, or vendor classes; do not guess Class |

For **DATE / TIME / TIMESTAMP**, **java.time** types reflect the semantics better than forcing every temporal value into **java.util.Date**. For instance, do not demand **Instant.class** for every TIMESTAMP column: **TIMESTAMP WITHOUT TIME ZONE** lacks zone/offset information to uniquely identify an instant. If the business logic needs an instant, specify the time zone/offset or use an appropriate timezone-aware temporal type, and verify how the DB stores it.

**Distinguish mapping from conversion:**

- **Natural mapping**: DATE → LocalDate; DECIMAL → BigDecimal; VARCHAR → String; the driver directly understands the column data.
- **Additional conversion**: VARCHAR → Integer, NUMERIC → Boolean, VARCHAR → UUID, or TIMESTAMP → OffsetDateTime. Depending on the value, database, and driver, some are supported, some are rejected, or semantics may differ.
- **Vendor-specific**: DBMS-specific types like UUID, JSONB, and enums may require specific Java types or manual parsing. **getObject("status", MyEnum.class)** does not automatically turn a VARCHAR into an application enum.
- **Null data**: NULL remains null; it is not turned into 0, false, an empty string, or a default LocalDate.

The JDBC specification describes minimum required conversions while allowing drivers to support extra conversions. A type pair that works in H2 is not guaranteed to behave identically on PostgreSQL, MySQL, or SQL Server. Test with the actual driver and database version.

## 4. Compilable and Runnable Java 17+ Example Using H2

The example uses **standard JDBC in java.sql**, connecting to an in-memory H2 database. H2 is the driver used for practice; **UUID.class** is a case supported by H2, not a portability guarantee. Values are fixed so stdout can be compared.

Save file **TypedGetObjectDemo.java**:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Types;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.UUID;

public class TypedGetObjectDemo {
    public static void main(String[] args) throws SQLException {
        String url = "jdbc:h2:mem:typed_object_demo;DB_CLOSE_DELAY=-1";

        try (Connection connection = DriverManager.getConnection(url)) {
            try (Statement ddl = connection.createStatement()) {
                ddl.executeUpdate(
                    "CREATE TABLE event (" +
                    "id INTEGER PRIMARY KEY, " +
                    "event_date DATE NOT NULL, " +
                    "starts_at TIMESTAMP NOT NULL, " +
                    "price DECIMAL(12, 2) NOT NULL, " +
                    "external_id UUID NOT NULL, " +
                    "note VARCHAR(100))");
            }

            String insertSql = "INSERT INTO event " +
                    "(id, event_date, starts_at, price, external_id, note) " +
                    "VALUES (?, ?, ?, ?, ?, ?)";

            try (PreparedStatement insert = connection.prepareStatement(insertSql)) {
                insert.setInt(1, 7);
                insert.setObject(2, LocalDate.of(2026, 11, 4));
                insert.setObject(3, LocalDateTime.of(2026, 11, 4, 9, 30));
                insert.setBigDecimal(4, new BigDecimal("125.50"));
                insert.setObject(
                    5, UUID.fromString("123e4567-e89b-12d3-a456-426614174000"));
                insert.setNull(6, Types.VARCHAR);
                insert.executeUpdate();
            }

            String querySql =
                    "SELECT id, event_date AS day_date, starts_at, " +
                    "price, external_id, note FROM event WHERE id = ?";

            try (PreparedStatement query = connection.prepareStatement(querySql)) {
                query.setInt(1, 7);

                try (ResultSet rs = query.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException("Event id=7 not found");
                    }

                    Integer id = rs.getObject(1, Integer.class);
                    LocalDate day = rs.getObject("day_date", LocalDate.class);
                    LocalDateTime start = rs.getObject(
                            "starts_at", LocalDateTime.class);
                    BigDecimal price = rs.getObject("price", BigDecimal.class);
                    UUID externalId = rs.getObject("external_id", UUID.class);
                    String note = rs.getObject("note", String.class);

                    System.out.println("id=" + id);
                    System.out.println("day=" + day);
                    System.out.println("start=" + start);
                    System.out.println("price=" + price.toPlainString());
                    System.out.println("uuid=" + externalId);
                    System.out.println("noteIsNull=" + (note == null));
                }
            }
        }
    }
}
~~~

**How to run:** Download a maintained **H2 Database** JAR from Maven Central, place it next to the Java file, and name the JAR file **h2.jar**. The following commands use **JDK 17+**:

~~~bash
javac TypedGetObjectDemo.java
java -cp ".;h2.jar" TypedGetObjectDemo
~~~

The **;** separator in the classpath applies to Windows. On Linux/macOS replace the run line with **java -cp ".:h2.jar" TypedGetObjectDemo**. Compilation only needs the JDK because the code imports no H2-specific classes; at runtime the JDBC driver JAR must be on the classpath so **DriverManager** discovers the driver via service loading.

**Expected output with H2 supporting these mappings:**

~~~text
id=7
day=2026-11-04
start=2026-11-04T09:30
price=125.50
uuid=123e4567-e89b-12d3-a456-426614174000
noteIsNull=true
~~~

**Why does this example illustrate the lesson's point?**

1. **Integer.class** reads the INTEGER column via its 1-based index (**1**).
2. **LocalDate.class** reads DATE using the **day_date** label aliased via SQL **AS**.
3. **LocalDateTime.class** receives a timezone-less TIMESTAMP without fabricating a timezone.
4. **BigDecimal.class** preserves **125.50** and scale; **toPlainString()** formats output readably.
5. **UUID.class** succeeds because **H2 supports** SQL UUID ↔ java.util.UUID. With another DB, column type and driver must be verified.
6. **String.class** on a SQL **NULL** column returns **null**, so **note == null** prints **true**.
7. **PreparedStatement** and **ResultSet** are closed with try-with-resources. This is resource management independent of type conversion.

This is a **concrete H2 execution** example, not a test suite certifying every driver's conversion capabilities. In real projects, use the actual URL/driver, create data via migrations or suitable fixtures, and test mappings in integration tests.

## 5. Reading NULL Properly: Avoiding Accidental Unboxing

Consider a **discount_percent INTEGER NULL** column.

~~~java
// This snippet assumes ResultSet rs is positioned on a row.
Integer discount = rs.getObject("discount_percent", Integer.class);
if (discount == null) {
    System.out.println("No discount");
} else {
    System.out.println("Discount: " + discount);
}
~~~

If you write **int discount = rs.getObject("discount_percent", Integer.class);** and the SQL cell is NULL, Java will attempt to unbox **null** and throw **NullPointerException**. **getObject(..., Integer.class)** does not turn NULL into 0.

Conversely, primitive getters like **rs.getInt("discount_percent")** return **0** when the SQL column is NULL, so you must call **rs.wasNull()** immediately after reading if you need to distinguish NULL from 0. With overloads returning wrappers, checking **== null** is usually more direct:

~~~java
int raw = rs.getInt("discount_percent");
boolean isSqlNull = rs.wasNull();  // Queries the status of the immediately preceding column read.
Integer nullable = isSqlNull ? null : raw;
~~~

Do not pass **Optional.class** as the requested Class to getObject expecting the driver to create an Optional. If the application API should return an Optional, convert **after** reading the value: **Optional.ofNullable(rs.getObject("discount_percent", Integer.class))**.

## 6. Conditional Type Conversion: The Driver May Refuse

**getObject(..., Class<T>)** is a type conversion request sent to the JDBC driver. The process depends on at least four factors:

1. **Actual SQL type** of the column: VARCHAR, DECIMAL, TIMESTAMP WITH TIME ZONE, UUID, JSONB...
2. **Requested Java Class**: String, Integer, BigDecimal, LocalDate, OffsetDateTime, UUID...
3. **Specific value**: the string "12" may parse as a number, while "abc" cannot; a large DECIMAL may overflow Integer's range.
4. **Driver and database**: driver version, standard mappings it implements, proprietary extensions, and server-supported data types.

Some examples that **should not be assumed portable**:

~~~java
// The following lines only illustrate conversion requests; they may throw SQLException.
// rs.getObject("price", Double.class);     // Can lose monetary precision.
// rs.getObject("text_id", UUID.class);      // VARCHAR -> UUID depends on driver.
// rs.getObject("created_at", java.time.Instant.class); // Not supported by default.
// rs.getObject("json_payload", MyRecord.class);       // Does not auto-parse JSON.
~~~

**SQL NULL** is a special case: when the conversion is supported, a NULL cell returns **null**. If the driver does not support the method itself or the requested type pair, **an exception occurs at runtime even if the code compiles**.

**Design principle:** Create DTO/domain mappings based on intentional SQL types; do not probe a list of Java Classes as a guessing algorithm. When complex conversions are needed (JSON, UUID stored as VARCHAR, enums, UTC instants), choose a tested conversion path and test against the driver.

### Why Can't Metadata Alone Tell You Every Conversion?

~~~java
var meta = rs.getMetaData();
int index = rs.findColumn("price");

System.out.println(meta.getColumnType(index));       // java.sql.Types constant.
System.out.println(meta.getColumnTypeName(index));   // DB SQL type name.
System.out.println(meta.getColumnClassName(index));  // Default Java type.
~~~

This is an illustrative snippet within an open **ResultSet rs** scope. **getColumnClassName** indicates the expected Java class of **getObject(column)** without a Class parameter under default mapping. It **does not** list every Class usable in **getObject(column, Class<T>)**.

**DatabaseMetaData.supportsConvert(...)** describes driver-reported conversion capabilities between **SQL types**; it is not a sufficient check to confirm that **DECIMAL → LocalDate.class** or **JSONB → CustomPojo.class** is supported by ResultSet. For critical type conversions, consult the JDBC driver documentation and run integration tests against a real DB.

## 7. Exception Handling and Appropriate Conversion Alternatives

One way to handle **when a conversion is unsupported** is not to assume 0 on error or substitute a default value. Log sufficient context about the column and desired type, then choose an alternative conversion path defined in the application contract.

~~~java
// Illustrative snippet in a method receiving ResultSet rs.
try {
    LocalDate date = rs.getObject("event_date", LocalDate.class);
    // Use date; date may be null if SQL is NULL.
} catch (java.sql.SQLFeatureNotSupportedException unsupportedMethod) {
    // Driver does not support the invoked API/capability.
    throw new SQLException(
            "Driver does not support reading event_date as LocalDate",
            unsupportedMethod);
} catch (SQLException conversionOrReadError) {
    // Both unsupported conversions and other SQL errors may reach this branch.
    // Inspect SQLState, message, cause, and driver documentation before deciding.
    throw conversionOrReadError;
}
~~~

Some older drivers or specialized environments do not support **LocalDate.class** yet still provide **ResultSet.getDate()**. In such a verified case, you can use the explicit compatibility path **java.sql.Date sqlDate = rs.getDate("event_date"); LocalDate date = sqlDate == null ? null : sqlDate.toLocalDate();**. This is a **compatibility fallback when needed**, not the preferred choice for well-supported JDBC 4.2. Do not silently try a fallback on every SQLException: the error might be a connection issue, access permission failure, or bad data; a blanket fallback would mask the real error.

**Things to monitor and test:**

- **SQLState** and message to distinguish unsupported type errors, query errors, invalid data, or connection errors; exact encoding depends on the driver.
- **getCause()** when a conversion error has an underlying cause.
- **Integration tests** with the real driver/DB: **normal values**, **SQL NULL**, **numeric bounds**, **decimal precision**, **date/time**, **offset/timezone**, invalid data, and vendor types.
- **JDBC driver version changes**: check release notes and rerun conversion tests before treating a new type as supported.

Do not use **catch (Exception)** to turn all errors into empty strings or null. When a conversion is unsupported, the application must decide explicitly: change the SQL type, use a supported specialized getter, perform controlled conversion in Java, or drop the feature depending on that mapping.

## 8. Using the Right Temporal, Numeric, and Custom Types

### LocalDate, LocalDateTime, and OffsetDateTime

- **DATE → LocalDate**: calendar value without time.
- **TIMESTAMP WITHOUT TIME ZONE → LocalDateTime**: has date-time, **does not uniquely identify an instant on the UTC timeline**. Do not attach the system time zone and treat that as JDBC behavior.
- **TIMESTAMP WITH TIME ZONE → OffsetDateTime**: a mapping present in JDBC 4.2, though some DBs normalize offsets or do not preserve zone names. Verify the exact semantics with the specific DB/driver.
- **Instant** requires an absolute point in time; if you have **OffsetDateTime**, the application can explicitly call **toInstant()** after confirming how the DB stores the timestamp.

Explicit mapping example in business code:

~~~java
OffsetDateTime stored = rs.getObject(
        "created_with_offset", OffsetDateTime.class);
java.time.Instant instant =
        stored == null ? null : stored.toInstant();
~~~

The snippet above assumes the column has a compatible SQL type and JDBC driver; it is not a standalone program.

### Decimal and Numeric Conversions

**BigDecimal** is suitable for money/numbers requiring precision; **Double/Float** use binary floating-point and can lose fractional decimal precision. When integers are needed, choose **Integer** or **Long** matching the value range. Do not request **Integer.class** on a large DECIMAL expecting the driver to round by business rules; check range, scale, and convert explicitly in Java if required.

### UUID, JSON, and Enum

- If the DB has a **UUID** type and the driver returns **UUID**, you can use **getObject("id", UUID.class)**. For UUIDs stored as **VARCHAR**, you can read a String and call **UUID.fromString(string)** after validating the data; direct VARCHAR-to-UUID conversion depends on the driver.
- For **JSON/JSONB**, the driver may return String, byte[], vendor objects, or other forms. Choose the driver-documented API and an appropriate JSON library; do not expect **getObject("payload", MyDto.class)** to deserialize arbitrarily.
- For **enums** stored as VARCHAR, read **String.class**, then map/validate against supported values. Do not force **getObject("status", OrderStatus.class)** without a verified mapper.

These conversions belong to the **application data contract**. Driver support for extra convenience conversions does not replace domain validity checks.

## 9. Common Mistakes

| Situation | Problem | How to Handle |
| --- | --- | --- |
| **(Integer) rs.getObject("n")** | Depends on the default Java class returned by the driver; risks ClassCastException | Use **getObject("n", Integer.class)** with an appropriate SQL type |
| **getObject("n", Integer.class)** on an arbitrary VARCHAR column | May be unsupported or unparseable data | Choose numeric SQL or explicit String conversion |
| **int n = rs.getObject("n", Integer.class)** | SQL NULL causes unboxing NullPointerException | Use Integer and check for null |
| **getObject("paid", Double.class)** | Money can lose precision | Use BigDecimal with appropriate scale |
| **getObject("created_at", Instant.class)** unconditionally | TIMESTAMP may lack offset; driver may not support it | Design SQL type/time zone and mapping explicitly |
| **getObject("uuid_text", UUID.class)** on every DB | VARCHAR → UUID is not portable | Use native UUID with driver support or parse String |
| **getObject("json", Dto.class)** | JDBC driver is not a general-purpose JSON mapper | Use vendor mapping + JSON serializer/deserializer |
| Passing **null** as Class | No valid target type | Choose a concrete Class, handle NULL via return value |
| Calling getObject before next or after ResultSet is closed | Cursor/ResultSet is in an invalid state | Check next(), keep ResultSet alive in try-with-resources |
| Confusing table column name with columnLabel/AS | Column not found or wrong column read in JOIN | Use clear, unique SELECT labels |
| Catching every SQLException and returning null | Hides connection, query, and conversion errors | Classify errors, log SQLState, do not swallow |
| Treating metadata class name as a conversion list | Metadata only describes default mapping | Read driver docs and verify with tests |
| Running on H2 and claiming all DBs behave identically | Drivers/databases differ on custom types and conversions | Test on the DB and driver used in production |

## 10. Project Application Checklist

1. **Design SQL schema first:** columns use INTEGER/DECIMAL/DATE/TIMESTAMP/UUID according to semantics and required portability.
2. **Choose Class intentionally:** Integer, Long, BigDecimal, LocalDate, LocalDateTime, OffsetDateTime, String; only use UUID and vendor types if verified.
3. **Check for NULL:** use reference types and explicit branches; do not unbox before checking.
4. **Read using stable SELECT labels:** unique aliases for JOIN columns; use 1-based indices when appropriate.
5. **Manage JDBC resources:** try-with-resources for ResultSet/Statement/Connection; do not retain resources after closing.
6. **Protect precision:** BigDecimal scale, numeric ranges, and locale/timezone policies must be explicit.
7. **Verify the driver:** release version, mapping docs, SQLState, valid fallback mechanisms.
8. **Integration tests:** at least one normal record, one NULL, boundary/invalid values, and temporal/UUID cases if used.

### Self-Check Questions

1. **How do `getObject("price")` and `getObject("price", BigDecimal.class)` differ?** → The first returns Object per default mapping; the second requests BigDecimal if supported by the driver.
2. **What does `getObject("birthday", LocalDate.class)` return when the DATE column is SQL NULL?** → null, not a default date.
3. **Is `getObject("created", Instant.class)` always suitable for a timezone-less TIMESTAMP?** → No. A timezone policy and verified driver mapping are required.
4. **Does `getColumnClassName()` confirm that `LocalDate.class` is supported?** → No; that is the default Java mapping.
5. **Does H2 supporting `getObject("uuid", UUID.class)` guarantee SQL Server or MySQL supports it the same way?** → No; UUID requires checking the driver/database.
6. **What error does an unsupported conversion throw?** → SQLException; if the overload/capability is unsupported it may be SQLFeatureNotSupportedException.

**Key takeaway:** **getObject(column, Class<T>)** provides a strongly typed Java result, but the **JDBC driver** performs and limits the conversion. Choose Java classes by SQL type and data semantics, check for SQL NULL, prefer **java.time** / **BigDecimal** when appropriate, and verify every driver-dependent mapping with integration tests.

**Current Reference Documentation:**

- [Java SE 17 — ResultSet.getObject(int/String, Class<T>)](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/ResultSet.html)
- [Java SE 26 — CallableStatement.getObject(int/String, Class<T>)](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/CallableStatement.html)
- [H2 — JDBC ResultSet implementation](https://h2database.github.io/javadoc/org/h2/jdbc/JdbcResultSet.html)
- [H2 — Data Types](https://h2database.com/html/datatypes.html)
