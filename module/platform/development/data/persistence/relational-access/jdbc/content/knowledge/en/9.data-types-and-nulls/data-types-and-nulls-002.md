# Roles of Types, JDBCType, and SQLType

In **JDBC (Java Database Connectivity)**, Java exchanges data with relational databases using typed values: integers, strings, decimals, dates, times, binary data, and many others. When using `PreparedStatement` or reading a `ResultSet`, the driver needs to know the **target SQL type** to convert Java values properly.

JDBC provides three easily confused names:

- **`java.sql.Types`**: a class holding **`int` constants** representing SQL/JDBC type codes.
- **`java.sql.JDBCType`**: an **`enum`** representing standard JDBC types, with human-readable names that can be converted back to `int` type codes.
- **`java.sql.SQLType`**: an **interface** representing a SQL type; `JDBCType` implements this interface, and driver vendors can also provide custom types.

This lesson belongs to the **Data Types and NULLs** chapter. Its goal is to understand when to use `Types.INTEGER`, `JDBCType.INTEGER`, or an `SQLType` variable; use the right `PreparedStatement` overloads; handle SQL `NULL`; and inspect column types via metadata without assuming all drivers behave identically.

## 1. The three-component model

~~~text
                   JDBC API
                       │
          ┌────────────┴──────────────┐
          │                           │
   java.sql.Types             java.sql.SQLType
   class with int constants    interface describing SQL types
          │                           ▲
          │                           │ implements
          │                    java.sql.JDBCType
          │                    enum of standard JDBC types
          │                           │
          └───────────┬───────────────┘
                      ▼
            JDBC driver understands type
                      │
                      ▼
                 Value in DB
~~~

Example of three ways to represent the decimal type:

~~~java
// Approach 1: int per traditional JDBC API
int legacyCode = java.sql.Types.DECIMAL;

// Approach 2: named enum per JDBC 4.2
java.sql.JDBCType standardType = java.sql.JDBCType.DECIMAL;

// Approach 3: referenced through the common interface
java.sql.SQLType sqlType = java.sql.JDBCType.DECIMAL;

// Convert the standard enum to an int type code
Integer vendorCode = standardType.getVendorTypeNumber();
System.out.println(legacyCode == vendorCode); // true
~~~

In this snippet, `vendorCode` is actually the standard type code for `JDBCType.DECIMAL`; the method is named `getVendorTypeNumber()` because the `SQLType` interface also serves vendor-defined types. **Which Java type a variable holds** and **which SQL type the statement expects** are two things that must be distinguished.

## 2. `java.sql.Types`: integer SQL type codes

`Types` is a class containing static constants such as `Types.INTEGER`, `Types.VARCHAR`, and `Types.TIMESTAMP`. Each constant has a JDBC `int` value:

~~~java
import java.sql.Types;

int integerCode = Types.INTEGER;
int varcharCode = Types.VARCHAR;
int decimalCode = Types.DECIMAL;
int dateCode = Types.DATE;
~~~

Methods originating from older JDBC versions typically accept an `int` type code:

~~~java
// SQL type for a NULL value
statement.setNull(1, Types.VARCHAR);

// SQL type requested when converting a value
statement.setObject(2, new java.math.BigDecimal("19.95"),
                    Types.DECIMAL);
~~~

*In the example, `statement` is an already-created `PreparedStatement`, and indices `1`, `2` correspond to the `?` positions in the SQL.*

`Types` is useful when working with:

- `PreparedStatement.setNull(int parameterIndex, int sqlType)`;
- `PreparedStatement.setObject(int parameterIndex, Object value, int targetSqlType)`;
- `ResultSetMetaData.getColumnType(int column)` and `ParameterMetaData.getParameterType(int parameter)`;
- driver APIs, libraries, and legacy code that use integer type codes.

### Commonly encountered type codes

| `Types` constant | Common SQL meaning | Common Java type |
| --- | --- | --- |
| `INTEGER` | 32-bit integer | `Integer` / `int` |
| `BIGINT` | Large-range integer | `Long` / `long` |
| `DECIMAL`, `NUMERIC` | Exact decimal number | `BigDecimal` |
| `VARCHAR`, `CHAR` | Character, string | `String` |
| `BOOLEAN`, `BIT` | Logical/bit value | `Boolean` / `boolean` |
| `DATE` | Date | `LocalDate` or `java.sql.Date` |
| `TIME` | Time | `LocalTime` or `java.sql.Time` |
| `TIMESTAMP` | Date and time, does not represent a time zone on its own | `LocalDateTime` or `java.sql.Timestamp` |
| `TIMESTAMP_WITH_TIMEZONE` | Date and time with time zone/offset information per corresponding SQL type | `OffsetDateTime` when supported by the driver |
| `VARBINARY`, `BINARY` | Binary data | `byte[]` |
| `BLOB`, `CLOB` | Binary/character large object | `Blob`, `Clob`, or stream via appropriate API |
| `ARRAY` | SQL array | `java.sql.Array` |
| `OTHER` | Type outside standard groups, usually DB-dependent | Driver-dependent |

The table above is a common mapping guide, **not a guarantee that every driver accepts every Java/SQL pair**. For example, a DB may not support a standalone `BOOLEAN` type or may map `TIMESTAMP_WITH_TIMEZONE` using its own rules. When precision is required, consult the driver documentation and the real schema.

`Types` type codes are **identifiers**, not byte lengths, digit counts, bit widths, or precedence orders. Do not compare them with `>` or `<` to conclude one type is “wider” than another.

## 3. `java.sql.JDBCType`: enum for standard JDBC types

`JDBCType` is an enum introduced alongside `SQLType`-based APIs in JDBC 4.2 (Java 8). This enum provides a named representation that is convenient when passing a SQL type:

~~~java
import java.sql.JDBCType;
import java.sql.SQLType;

SQLType type = JDBCType.VARCHAR;

System.out.println(type.getName());             // VARCHAR
System.out.println(type.getVendorTypeNumber()); // Corresponding standard int code
~~~

`JDBCType` **implements `SQLType`**, so you can pass `JDBCType.DECIMAL` to a method accepting `SQLType`:

~~~java
statement.setObject(
        1,
        new java.math.BigDecimal("125.40"),
        JDBCType.DECIMAL
);
~~~

This is an overload accepting `SQLType`; if the driver supports it, it clearly expresses the request to convert to SQL type `DECIMAL`.

You can also convert a standard integer code to the enum:

~~~java
import java.sql.JDBCType;
import java.sql.Types;

JDBCType type = JDBCType.valueOf(Types.INTEGER);
System.out.println(type); // INTEGER
~~~

`JDBCType.valueOf(int)` only looks up values present in the standard enum. If passed a code that does not correspond to a `JDBCType`, the method throws `IllegalArgumentException`; do not use it to force **every DB-specific code** into a standard JDBC type.

### Not every API accepts JDBCType directly

The following two calls illustrate the difference in method signatures:

~~~java
// setNull takes an int code:
statement.setNull(1, Types.INTEGER);

// setObject has an overload taking SQLType:
statement.setObject(2, Integer.valueOf(10), JDBCType.INTEGER);
~~~

Do not write `statement.setNull(1, JDBCType.INTEGER)`: `setNull` in `PreparedStatement` takes `int` at the SQL type position; there is no standard `setNull(int, SQLType)` overload. If code holds an `SQLType` variable, you must consider retrieving `getVendorTypeNumber()` and the driver's level of support before passing it to an `int`-based API.

## 4. `java.sql.SQLType`: common interface for SQL types

`SQLType` defines three methods describing a type:

~~~java
public interface SQLType {
    String getName();
    String getVendor();
    Integer getVendorTypeNumber();
}
~~~

Meaning:

| Method | Meaning |
| --- | --- |
| `getName()` | Name of the SQL type described by the object |
| `getVendor()` | Name of the vendor or system defining the type |
| `getVendorTypeNumber()` | Numeric code identifying the type within the vendor scope; per the interface, may be `null` |

For standard types, `JDBCType` provides the corresponding implementation. For a DB-specific type — such as an application-created enum in the database, a spatial type, or a proprietary JSON type — a driver **may** provide a custom `SQLType` object. How that type is handled depends on the driver.

Example of programming against the interface:

~~~java
import java.sql.JDBCType;
import java.sql.SQLType;

public static void printSqlType(SQLType type) {
    System.out.println("Name: " + type.getName());
    System.out.println("Vendor: " + type.getVendor());
    System.out.println("Code: " + type.getVendorTypeNumber());
}

printSqlType(JDBCType.VARCHAR);
~~~

This method can accept any `SQLType` implementation, but **passing an `SQLType` object to a driver does not guarantee the driver understands that type**. The interface only provides a contract for describing types. For vendor-specific types, follow the current driver's binding and conversion guidelines.

### Relationship between the three APIs

| Criterion | `Types` | `JDBCType` | `SQLType` |
| --- | --- | --- | --- |
| Java kind | Class with constants | Enum | Interface |
| Representation | `int` | `JDBCType` | Object implementing the interface |
| Standard JDBC types | Yes | Yes | Yes, via `JDBCType` |
| Driver-specific types | May have codes published by the driver | Enum cannot dynamically add new constants | Can be implemented by the driver |
| Used directly by | `setNull`, `setObject(..., int)`, and metadata APIs | APIs accepting `SQLType` | APIs accepting `SQLType` |
| Primary purpose | Compatibility with numeric-code APIs | Named, self-documenting standard types | Extensible type description |

**Key takeaway:** `Types.DECIMAL` and `JDBCType.DECIMAL` describe the same standard JDBC type, but they **do not have the same Java type**. `SQLType` is not a third enum; it is the interface implemented by `JDBCType`.

## 5. Why specify the type explicitly when binding parameters?

`PreparedStatement` allows passing values in several ways:

~~~java
// The driver usually infers the type from the setter:
statement.setInt(1, 42);
statement.setString(2, "Keyboard");

// Explicitly specify legacy SQL type code:
statement.setObject(3, new java.math.BigDecimal("49.95"),
                    java.sql.Types.DECIMAL);

// Explicitly specify modern SQLType:
statement.setObject(4, java.time.LocalDate.of(2026, 1, 15),
                    java.sql.JDBCType.DATE);
~~~

These forms are not always interchangeable:

- `setInt`, `setString`, and `setBigDecimal` state the Java value type explicitly; the driver usually maps it to a SQL type matching the column.
- `setObject(index, value)` asks the driver to infer the mapping from the Java object; inference can be ambiguous when a Java type matches multiple SQL types.
- `setObject(index, value, targetSqlType)` instructs the driver to convert toward the target SQL type. `targetSqlType` can be an `int` code or `SQLType` depending on the overload.
- `setObject(index, value, targetSqlType, scaleOrLength)` also accepts precision/scale or length per the data type's contract. This API must be checked carefully against the driver.

Setting a target SQL type does not mean every conversion is valid. For example, the string `"abc"` cannot be implicitly converted to `INTEGER`. The driver or DB may throw `SQLException`/`SQLDataException` when data is invalid, overflows, or the conversion is unsupported.

## 6. SQL NULL differs from Java null and from column type

In SQL, `NULL` represents **no value** or **unknown** under SQL semantics. It is **not** the number `0`, empty string `""`, or Boolean value `false`. A `DECIMAL` column can hold numeric values or `NULL` depending on schema constraints, yet that column still has **data type DECIMAL**.

Example:

~~~sql
CREATE TABLE products (
    id           BIGINT PRIMARY KEY,
    name         VARCHAR(100) NOT NULL,
    price        DECIMAL(12, 2) NOT NULL,
    available_on DATE,
    description  VARCHAR(500)
);
~~~

`description` can be `NULL`; the column type remains `VARCHAR(500)`. When using JDBC, Java `null` must be bound explicitly for the corresponding column type:

~~~java
String description = null;

if (description == null) {
    statement.setNull(5, java.sql.Types.VARCHAR);
} else {
    statement.setString(5, description);
}
~~~

`Types.VARCHAR` tells the driver the expected SQL type of the parameter marker at position `5`. For complex types such as user-defined types, some drivers require the overload with `typeName`:

~~~java
// Only use when the driver/DB requires a specific SQL type name:
statement.setNull(parameterIndex,
                  java.sql.Types.STRUCT,
                  sqlTypeName);
~~~

In this example, `parameterIndex` and `sqlTypeName` are values determined from the schema/driver. Type name syntax and `STRUCT` support vary by DBMS.

### Should `Types.NULL` be used for every null value?

`Types.NULL` is **a special JDBC type code**, not a substitute for the column's actual SQL type when you already know the schema. A more reliable approach is to call `setNull(index, Types.VARCHAR)` for a `VARCHAR` column, `setNull(index, Types.INTEGER)` for an `INTEGER` column, `setNull(index, Types.DATE)` for a `DATE` column, etc.

Many drivers can infer the marker type in `setObject(index, null)`, but **do not rely on that capability across all DBs/drivers**, especially when the SQL contains expressions that do not permit type inference such as `? IS NULL`. If you know the target type, pass it explicitly.

### Which syntax compares SQL NULL?

~~~sql
-- Correct: find products without a description
SELECT id FROM products WHERE description IS NULL;

-- Semantically wrong: the result of "= NULL" is not TRUE
SELECT id FROM products WHERE description = NULL;
~~~

When you want to let users choose between “do not filter by description”, “only find NULL descriptions”, and “find descriptions equal to a string”, the program must have three distinct modes. A single Java `null` value is not enough to describe all three intentions.

## 7. Complete example: inserting data with NULL and a date type

The following snippet illustrates combining `Types`, `JDBCType`, and common setters. The example uses Java 17 or later; it assumes `DataSource`, the `products` table, and the JDBC driver are configured.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.JDBCType;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.time.LocalDate;
import javax.sql.DataSource;

public final class ProductWriter {

    private final DataSource dataSource;

    public ProductWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public int addProduct(
            long id,
            String name,
            BigDecimal price,
            LocalDate availableOn,
            String description) throws SQLException {

        String sql = """
                INSERT INTO products
                    (id, name, price, available_on, description)
                VALUES (?, ?, ?, ?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, id);
            statement.setString(2, name);

            // JDBC 4.2: SQLType via the JDBCType enum
            statement.setObject(3, price, JDBCType.DECIMAL);

            if (availableOn == null) {
                statement.setNull(4, Types.DATE);
            } else {
                // java.time mapping is supported by JDBC 4.2;
                // verify the driver version in practice.
                statement.setObject(4, availableOn, JDBCType.DATE);
            }

            if (description == null) {
                statement.setNull(5, Types.VARCHAR);
            } else {
                statement.setString(5, description);
            }

            return statement.executeUpdate();
        }
    }
}
~~~

Parameter-by-parameter explanation:

| Marker | SQL column | Java data | How to bind |
| --- | --- | --- | --- |
| `1` | `id BIGINT` | `long` | `setLong(1, id)` |
| `2` | `name VARCHAR` | `String` | `setString(2, name)` |
| `3` | `price DECIMAL` | `BigDecimal` | `setObject(3, price, JDBCType.DECIMAL)` |
| `4` | `available_on DATE` | `LocalDate` or `null` | `setObject(..., JDBCType.DATE)` or `setNull(..., Types.DATE)` |
| `5` | `description VARCHAR` | `String` or `null` | `setString(...)` or `setNull(..., Types.VARCHAR)` |

At the JDBC 4.2 level, `LocalDate` corresponds to SQL type `DATE`; however, environments that only support older drivers may need to convert with `java.sql.Date.valueOf(availableOn)` and call `setDate(...)`. For `BigDecimal`, `setBigDecimal(3, price)` is also a clear and generally portable choice.

`executeUpdate()` returns the row count reported by the driver as inserted/affected; it does not return a `ResultSet`. Its return value does not replace managing `commit()/rollback()` when operations run inside an explicit transaction.

**The `price` value is required according to the example schema.** In production code, validate required parameters at the application layer—for example, disallowing `price == null` and empty names—instead of simply waiting for the DB to reject them.

## 8. Reading NULL from ResultSet: avoid turning NULL into 0 or false

When calling a getter that returns a primitive type, JDBC cannot return Java `null`. For example:

~~~java
int stock = rows.getInt("stock");
boolean active = rows.getBoolean("active");
~~~

If the column's SQL value is `NULL`, `getInt(...)` returns `0` and `getBoolean(...)` returns `false`. To distinguish them from real values, use `ResultSet.wasNull()` **immediately after the corresponding getter**:

~~~java
int stockValue = rows.getInt("stock");
Integer stock = rows.wasNull() ? null : stockValue;

boolean activeValue = rows.getBoolean("active");
Boolean active = rows.wasNull() ? null : activeValue;
~~~

`wasNull()` checks **the most recently read column value**. Therefore, call it immediately after the getter you want to check, without another getter call in between.

Another approach is calling a getter that returns an object:

~~~java
String description = rows.getString("description");
BigDecimal price = rows.getBigDecimal("price");

// With these getters, SQL NULL normally becomes Java null.
~~~

With `java.time` and JDBC 4.2, many drivers support:

~~~java
java.time.LocalDate availableOn =
        rows.getObject("available_on", java.time.LocalDate.class);
~~~

If the column is SQL `NULL`, the object getter can return Java `null`. Support for `getObject(column, Class<T>)` and `java.time` mappings should be verified on the actual driver version. For drivers without support, use `getDate(...)` and convert to `LocalDate` after checking for null.

## 9. Reading the actual SQL type via metadata

When unsure what column type the DB/driver reports, `ResultSetMetaData` provides useful information:

~~~java
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.JDBCType;
import java.sql.SQLException;

public static void describeColumns(ResultSet rows)
        throws SQLException {

    ResultSetMetaData meta = rows.getMetaData();

    for (int column = 1; column <= meta.getColumnCount(); column++) {
        int typeCode = meta.getColumnType(column);
        String typeName = meta.getColumnTypeName(column);
        String label = meta.getColumnLabel(column);

        System.out.println(
                label + " -> code=" + typeCode + ", name=" + typeName
        );

        try {
            // Only convert if this is a code in the standard enum.
            JDBCType type = JDBCType.valueOf(typeCode);
            System.out.println("JDBC standard type: " + type);
        } catch (IllegalArgumentException unknown) {
            System.out.println("Driver-specific/unknown JDBC code");
        }
    }
}
~~~

Distinction:

- `getColumnType(int)` returns an **`int` code** in the `java.sql.Types` code system, or another code advertised by the driver when appropriate.
- `getColumnTypeName(int)` returns the **type name reported by the DB/driver**, such as a vendor-specific SQL name.
- `getColumnLabel(int)` is the column label in the result, which may be an alias from `SELECT ... AS ...`.
- `getColumnClassName(int)`, if needed, indicates the Java class name the driver expects to use for `getObject()`.

**Do not confuse the column type in metadata with the type of the current value.** A `DECIMAL` column can contain `NULL`; `getColumnType` still describes `DECIMAL`. At the same time, metadata of SQL expressions such as `CAST(...)`, `COUNT(*)`, or arithmetic operations may reflect the **expression's return type**, differing from the underlying column's type.

### What are the limitations of parameter metadata?

`ParameterMetaData` has `getParameterType(int)` returning an `int` code, but not every driver can fully infer the type of every `?` marker prior to execution. In complex statements, a marker without clear context may be reported by the driver as a generic type or fail to support metadata.

Therefore, **do not rely on metadata as the sole way to infer parameter types** when the schema and business constraints are already known. Typed setters remain a more verifiable way to pass data.

## 10. Vendor data types and the Types.OTHER code

DBs provide extended types such as JSON/JSONB, UUID, enum, spatial types, or user-defined types. JDBC provides `Types.OTHER` for cases where a type does not map directly to a suitable standard type; drivers may map different extended types in their own ways.

For example, a driver may report:

~~~text
getColumnType(...)     -> Types.OTHER
getColumnTypeName(...) -> database-specific type name
~~~

How to bind a value for such a type depends on the driver; for example, it may require:

- A Java object provided by the driver;
- `setObject(..., Types.OTHER)` or a custom `SQLType` object;
- `CAST(? AS ...)` syntax with a type name from trusted configuration code;
- A vendor-specific API or framework type handler.

**Do not assume `setObject(index, value, JDBCType.OTHER)` is a universal way to write every JSON/UUID/enum type across all DBs.** `OTHER` is merely a generic label, while the data format, target SQL type, and conversion rules are decided by the driver/DB. If using a driver-provided `SQLType`, ensure that driver actually recognizes and supports that object.

For SQL columns with user-defined type names, do not inject type names from untrusted input into SQL via string concatenation. A type name is **SQL structure**, not a value replaceable by a `?` marker; select from an application-defined allowlist.

## 11. Notes on precision, date/time, and type conversion

Choosing the right type code is necessary but not sufficient to protect data.

| Scenario | Risk | Practice |
| --- | --- | --- |
| Storing money in `double` then binding to `DECIMAL` | Binary rounding error may occur before writing to DB | Use `BigDecimal` and define scale/rounding explicitly |
| Storing a Java number exceeding the SQL type range | Overflow or conversion exception | Check column bounds and setter type |
| Storing `LocalDateTime` into `TIMESTAMP` | Does not carry time zone information on its own | Define timezone/offset explicitly per business design |
| Storing `OffsetDateTime` | Support/mapping depends on driver and DB type | Pick suitable SQL type, verify JDBC 4.2 and driver behavior |
| Binding `null` with an incompatible SQL type | DB cannot infer or rejects the type | Use `setNull` with a type code matching the schema |
| Using `getInt` to read a nullable column | SQL NULL easily mistaken for 0 | Use `wasNull()` or an appropriate object API |
| Using `getString` for all types | Can lose type semantics, depends on driver formatting | Pick the corresponding typed getter |
| Using `Types.OTHER` for all unknown types | Driver may fail to convert properly | Identify schema, check metadata and driver docs |

In particular, for `DECIMAL(p,s)`, `p` is the total digit precision and `s` is the number of decimal digits according to SQL type rules. `JDBCType.DECIMAL` **does not automatically supply** the column's `p` and `s` values; that information belongs to the schema/metadata or business requirements.

## 12. When to choose Types, JDBCType, or SQLType?

You can choose based on API signatures and compatibility:

1. **API requires `int`**: use `Types.X`. For example, `setNull(index, Types.VARCHAR)`, or when comparing against `ResultSetMetaData.getColumnType(...)`.
2. **API accepts `SQLType` and uses standard types**: use `JDBCType.X`. For example, `setObject(index, amount, JDBCType.DECIMAL)`.
3. **Writing a function that accepts multiple driver types**: take an `SQLType` parameter, but verify the driver supports that type and vendor code.
4. **Only binding ordinary Java values**: prefer strongly typed setters like `setLong`, `setString`, `setBigDecimal`, or `setDate`; you do not always need to call `setObject`.
5. **Passing SQL NULL**: use `setNull` with the column's actual type code; do not treat `Types.NULL` or Java `null` as a one-size-fits-all answer for every data type.

Example of choosing consistently:

~~~java
// Legacy code and setNull:
statement.setNull(1, java.sql.Types.DATE);

// JDBC 4.2 API accepting SQLType:
statement.setObject(2, java.time.LocalDate.of(2026, 11, 16),
                    java.sql.JDBCType.DATE);

// Strongly typed setter, no SQLType needed:
statement.setBigDecimal(3, new java.math.BigDecimal("15.75"));
~~~

If a driver does not support the `setObject(..., SQLType)` overload, you may need the `int` overload or the corresponding dedicated setter. Choosing an API must be based on **the deployed driver and database versions**, not solely on the JDK version.

## 13. Common misconceptions

| Misconception | Correction |
| --- | --- |
| “`Types` is an enum.” | `Types` is a class of `int` constants; `JDBCType` is the enum. |
| “`SQLType` is an integer constant.” | `SQLType` is an interface, an object with `getName()`, `getVendor()`, and `getVendorTypeNumber()`. |
| “`JDBCType` and `SQLType` are two different enums.” | `JDBCType implements SQLType`. |
| “`setNull(1, JDBCType.INTEGER)` is the standard overload.” | Use `setNull(1, Types.INTEGER)`; the `setNull` API takes an `int` code. |
| “Having JDBCType means the driver supports every type.” | The enum describes types; actual support is determined by the driver and DB. |
| “SQL NULL means the column no longer has a data type.” | The column still has a SQL type; NULL is merely a value state. |
| “SQL NULL can always be read by `getInt` as Java null.” | Primitive getters return a default value; call `wasNull()` to check. |
| “`Types.OTHER` automatically understands every custom type.” | Vendor-specific mappings require documentation, metadata, and an appropriate binding method. |
| “`getColumnTypeName()` is the column's Java class name.” | That is the SQL type name; check `getColumnClassName()` for the Java class name. |
| “`DECIMAL` and `double` always preserve monetary data.” | Use `BigDecimal` to avoid unintended binary rounding errors. |

## 14. Self-check exercises

**Question 1.** How do `Types.INTEGER`, `JDBCType.INTEGER`, and `SQLType` differ?

`Types.INTEGER` is an `int` value; `JDBCType.INTEGER` is an enum constant; `SQLType` is the interface that enum constant implements. All three relate to the **SQL INTEGER type**, but have different Java representations.

**Question 2.** The `description VARCHAR(500)` column allows NULL. When the Java value is `null`, what should be called?

`statement.setNull(index, Types.VARCHAR)`, using the right marker index and the column's SQL type. Do not turn the SQL into the string `'NULL'`; that is a character string, not a NULL value.

**Question 3.** `rows.getInt("stock")` returns `0`. Is that sufficient basis to say the column contains 0?

No. SQL NULL also causes primitive getters to return 0; `rows.wasNull()` must be called immediately after `getInt(...)`.

**Question 4.** Where can `statement.setObject(1, amount, JDBCType.DECIMAL)` be called?

In JDBC 4.2's `PreparedStatement.setObject(int, Object, SQLType)` overload, if supported by the driver. `amount` should be an appropriate Java value such as `BigDecimal`.

**Question 5.** `ResultSetMetaData.getColumnType(...)` returns `Types.OTHER`. Can you conclude the column value must be read as `String`?

No. `OTHER` does not specify a single Java class. Check `getColumnTypeName(...)`, other metadata, and the driver's guide for that vendor-specific type.

**Question 6.** When needing to accept a driver-defined SQL type, should the method signature use `SQLType` or `JDBCType`?

`SQLType` is more flexible because it can accept both `JDBCType` and vendor-specific implementations. However, the driver must actually support that type during binding; merely satisfying the interface is not enough.

## 15. Key takeaways

In JDBC, **`Types` provides numeric SQL type codes, `JDBCType` provides standard type names as an enum, and `SQLType` is the common interface for representing SQL types**. When an API requires `int`, use `Types.X`; when an API accepts `SQLType` and a standard type is needed, use `JDBCType.X`. For DB-specific types, check the driver documentation and do not treat `OTHER` as an automatic conversion.

When encountering **SQL NULL** values, distinguish the column's type from the absent-value state, bind with `setNull(index, Types.X)` when the target type is known, and check `wasNull()` immediately after primitive getters. Combining data-type APIs, metadata, and proper `PreparedStatement`/`ResultSet` management helps JDBC applications exchange data accurately and maintainably.
