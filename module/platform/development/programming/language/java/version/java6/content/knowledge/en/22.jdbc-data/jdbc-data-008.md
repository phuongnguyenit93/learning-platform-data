# Array, Struct, and Structured Data Types in JDBC

## 1. The right mindset: SQL ARRAY/STRUCT is not a Java array or Java record

In Java, a `String[]`, `int[]`, or `record Address(...)` is an in-memory application value. In a database, a column or parameter can hold a **SQL ARRAY** (a collection of elements of the same SQL type) or a **SQL structured type** (a value consisting of multiple attributes of a database-defined type). JDBC provides interfaces to map these two kinds of values, yet **the existence of a JDBC interface does not guarantee every database supports the corresponding SQL syntax or factory**.

- `java.sql.Array` is the abstraction of a **SQL ARRAY value**; it is neither `java.lang.reflect.Array` nor `java.util.ArrayList`.
- `java.sql.Struct` is the abstraction of a **SQL structured type value**; it is not a Java `record`, `Map`, or ordinary domain object.
- `Connection.createArrayOf(elementSqlTypeName, elements)` is the standard factory to ask the JDBC driver to create a SQL ARRAY if supported by the driver/DB.
- `Connection.createStruct(sqlTypeName, attributes)` is the standard factory to create a value of a SQL structured type recognized by the database.
- `PreparedStatement.setArray(...)`, `setObject(...)`, and `ResultSet.getArray(...)`/`getObject(...)` carry those values across the Java–SQL boundary.
- `java.sql.SQLData`, `SQLInput`, and `SQLOutput` enable custom mapping between a SQL user-defined type (UDT) and a Java class.

This lesson targets **Java 17+**, uses currently supported JDBC APIs, and distinguishes the **general contract** from the **specific capabilities of PostgreSQL, Oracle Database, and other drivers**. One complete self-running example uses dynamic proxies to simulate JDBC interfaces without a DB; another optional example for pgJDBC illustrates testing arrays against a real database.

### 1.1. Mapping layers map

~~~text
Java application
  |
  +--> String[] / Integer[] / Java record / POJO
  |            |
  |            v
  +--> java.sql.Array / java.sql.Struct / SQLData
               |
               v
         JDBC driver
               |
               +--> SQL ARRAY parameter/column
               +--> SQL named structured type / object type
               +--> Vendor-specific collection/composite mapping
               |
               v
         Database schema / SQL dialect
~~~

**Do not confuse:** `connection.createArrayOf("VARCHAR", ...)` is only valid if the driver recognizes and understands that element type name and corresponding ARRAY type; and `connection.createStruct("APP.ADDRESS_T", ...)` only works when the struct type is supported by the DB/driver and properly defined.

## 2. JDBC types to know

| JDBC type / API | Meaning | Java representation | Notes |
| --- | --- | --- | --- |
| `Types.ARRAY` / `JDBCType.ARRAY` | SQL array value | `java.sql.Array` | Elements have a base SQL type |
| `Types.STRUCT` / `JDBCType.STRUCT` | SQL structured type | `java.sql.Struct` | Attributes are ordered per UDT definition |
| `Types.DISTINCT` | SQL distinct user-defined type | Custom `SQLData` or driver's default mapping | Not synonymous with a multi-attribute struct |
| `Types.REF` | SQL reference to a structured UDT value | `java.sql.Ref` | Different from JDBC `ResultSet` |
| `Types.JAVA_OBJECT` | SQL value corresponding to a Java object | `Object` or driver type mapping | DB/driver support varies |
| `java.sql.SQLData` | Custom Java class ↔ SQL UDT mapping | Class implementing `SQLData` | `readSQL/writeSQL` invoked by driver |
| `SQLInput` / `SQLOutput` | Streams of UDT attribute values | JDBC interfaces | Read/write **in exact order** of SQL attributes |

JDBC also has `Blob`, `Clob`, `NClob`, `SQLXML`, and `RowId`, which serve their own purposes and **are not `STRUCT`**. A DB JSON or JSONB column may store complex objects, yet **does not default to `java.sql.Struct`**.

### 2.1. SQL ARRAY is not a set of SELECT rows

When a query returns multiple rows, JDBC uses `ResultSet`. A SQL ARRAY is **a single value**, which can reside inside **one cell** of a result row or serve as a SQL parameter. You can convert the Array's contents into an `Object` representing a Java array, or obtain a **ResultSet of elements** via `Array.getResultSet()`; those are two ways to read **the same SQL ARRAY value**, not an independent multi-row query.

### 2.2. STRUCT differs from a convenient Java tuple

A SQL structured type has a **DB-side type name** and **attributes in exact SQL definition order**. Java data like:

~~~text
name = "Ha Noi"
postcode = 10000
~~~

is not enough to build a valid SQL Struct if the DB lacks the corresponding type (or the driver lacks support). Attribute order, SQL type name, schema privileges, conversions, and nested fields are all part of the contract.

## 3. Current Java `java.sql.Array` API

`java.sql.Array` represents a SQL ARRAY. It may hold a locator/reference to database data rather than copying the entire value. Javadoc requires releasing resources with `free()` once finished.

Methods:

| API | Role |
| --- | --- |
| `getBaseTypeName()` | SQL type name of elements, e.g., `VARCHAR`/`text` per driver |
| `getBaseType()` | `java.sql.Types` code of the element type |
| `getArray()` | Materializes the entire SQL ARRAY content as an **`Object`** holding a Java array |
| `getArray(Map<String,Class<?>>)` | Accepts a type map for UDT elements |
| `getArray(long index, int count)` | Retrieves a slice starting at **1-based SQL index** |
| `getResultSet()` | Accesses elements as a two-column ResultSet: index and value |
| `getResultSet(long index, int count)` | Accesses a range of elements via ResultSet |
| `free()` | Releases resources held by the SQL ARRAY |

**Version difference to note:** Java 17 defines `Array` as an interface with `free()`, **not yet** extending `AutoCloseable`; Java SE 26 now has `Array extends AutoCloseable` and a default `close()`. For an example that runs reliably on **Java 17+**, use `try/finally` with `array.free()`, and **do not** place `Array` in `try-with-resources` in sources built with `--release 17`.

### 3.1. `getArray()` returns `Object`, not always `Object[]`

Example:

~~~java
Object raw = sqlArray.getArray();
~~~

This is a snippet assuming `sqlArray` is a valid `java.sql.Array`. Depending on the base type and specific driver, `raw` may be `String[]`, `Integer[]`, a primitive array, or whatever representation the driver returns per JDBC mapping.

**Do not cast unconditionally:**

~~~java
Object[] values = (Object[]) sqlArray.getArray();
~~~

If the driver returns `int[]`, that cast causes `ClassCastException`. Check the actual runtime type or write conversion for a verified base SQL type. With a driver known to return `String[]`, casting `(String[])` may be valid; otherwise inspect `java.lang.reflect.Array` or a checked converter.

Another call:

~~~java
Object subset = sqlArray.getArray(2, 3);
~~~

retrieves up to three elements starting at **SQL array position 2**. This index is **1-based**, not Java array index `1`; mind arrays containing SQL NULLs.

### 3.2. `Array.getResultSet()`: two columns, index and value

~~~java
try (ResultSet items = sqlArray.getResultSet()) {
    while (items.next()) {
        long position = items.getLong(1);
        Object value = items.getObject(2);
        // Use position and value per driver mapping.
    }
}
~~~

This is a snippet with an existing `sqlArray`; `ResultSet` is `AutoCloseable` and must be closed in proper scope. Column **1** holds the SQL ARRAY position (1-based per JDBC contract), and column **2** holds the element value. `items.next()` is the standard cursor advancement.

This reading pattern is useful for large arrays or arrays of UDT elements; however, **do not automatically assume real driver streaming**. Some implementations may materialize/buffer elements on the client, so benchmark the real driver if the Array is large.

### 3.3. Lifetime and freeing

~~~java
Array tags = connection.createArrayOf(
        "VARCHAR", new String[] {"java", "jdbc"});
try {
    // Pass tags to PreparedStatement or read it while still valid.
} finally {
    tags.free();
}
~~~

This is an illustrative snippet; `createArrayOf("VARCHAR", ...)` is not guaranteed to work on every database. In a Java 17 environment, `free()` is called explicitly even if a `SQLException` occurs.

Notes:

- A SQL ARRAY often has **transaction-duration lifetime/locator semantics**; do not keep references longer than the transaction/connection.
- If `getArray()` materialized an independent Java array, calling `free()` on the SQL Array does not mean those copied Java values vanish.
- After `free()`, continuing to access the SQL Array object may throw `SQLException`.
- Reading an array via `ResultSet.getArray(...)` may allocate resources needing `free` after use.
- When bound to a statement, do not free the object **before** the driver has consumed the parameter during `executeUpdate()/executeQuery()`.

## 4. Creating a SQL ARRAY: `Connection.createArrayOf`

Signature:

~~~java
Array createArrayOf(String typeName, Object[] elements)
        throws SQLException;
~~~

`typeName` is the **SQL type name of each element**, **not** the Java component class name, nor an arbitrarily chosen SQL ARRAY name. For example, on PostgreSQL with `text[]`:

~~~java
Array tags = connection.createArrayOf(
        "text", new String[] {"java", "jdbc", "sql"});
~~~

This is a snippet for a driver/database supporting `createArrayOf("text", ...)`; PostgreSQL JDBC explicitly documents this usage.

For primitive values, note: the signature takes `Object[]`, not `int[]` because a primitive array **is not an `Object[]`**. Use wrapper arrays:

~~~java
Array ids = connection.createArrayOf(
        "integer", new Integer[] {10, 20, 30});
~~~

This example uses PostgreSQL SQL type names. Some drivers offer extensions for primitive arrays or support `setObject` directly with typed Java arrays, but you should not generalize that into a universal contract for `Connection.createArrayOf`.

### 4.1. Distinguishing SQL array type from SQL element type

- PostgreSQL has `text[]` syntax and the standard `createArrayOf("text", ...)` method supported by pgJDBC.
- Oracle Database uses **named collection types** for VARRAY/nested tables and does not support **anonymous SQL ARRAYs** the way the standard JDBC factory expects. Current Oracle JDBC docs state `Connection.createArrayOf(...)` may **throw an error**; instead use Oracle-specific `OracleConnection.createOracleArray(namedArrayType, elements)`.
- A DB lacking native SQL ARRAYs may not support `createArrayOf(...)`. With SQL Server, **table-valued parameters (TVP)** and relational child tables are alternative solutions, **not automatically equated with `java.sql.Array`**.

**Portability rule:** write code against JDBC interfaces in common layers, while providing **DB-specific adapters** for creation/binding when needed, backed by integration tests. Do not force every driver into the same DDL or `typeName`.

## 5. Binding ARRAY safely with `PreparedStatement`

Once you have a valid `Array`:

~~~java
String sql = "UPDATE articles SET tags = ? WHERE id = ?";
Array tags = connection.createArrayOf(
        "text", new String[] {"java", "jdbc"});
try {
    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setArray(1, tags);
        ps.setLong(2, 42L);
        ps.executeUpdate();
    }
} finally {
    tags.free();
}
~~~

This is an **integration snippet**, assuming a PostgreSQL table `articles(id, tags text[])`, JDBC driver, and `Connection`. `PreparedStatement` parameter indices start **at 1**. `setArray(1, tags)` is the standard method; the driver transmits the SQL Array value to the corresponding parameter.

Advantages of parameter binding:

- Avoids manually concatenating SQL strings with brackets, quotes, escapes, or per-element commas.
- Preserves the distinction between `NULL`, an empty array, and an array with a `NULL` element.
- Reduces SQL injection risk from user data.
- Lets the driver handle wire formatting and type mapping.

**Do not replace it with** `ps.setString(1, "['java','jdbc']")` hoping the DB treats JSON/list text as a SQL ARRAY. If the system needs a JSON array, that is a different data type with a different contract.

### 5.1. SQL NULL, empty array, and NULL element

Three distinct values:

| Case | Meaning |
| --- | --- |
| SQL `NULL` in column `tags` | Absence of any SQL ARRAY value |
| SQL `ARRAY[]` / empty array per DB | A SQL ARRAY exists, with zero elements |
| SQL ARRAY `[null]` | One element exists, and that element is SQL NULL |

Binding SQL NULL by target type can use:

~~~java
ps.setNull(1, Types.ARRAY);
~~~

This is a snippet (with `ps`), though some DBs/drivers with UDT/named array types may need the `setNull(index, sqlType, typeName)` overload to specify the named type explicitly. Behavior of `createArrayOf(type, new Object[0])` or `createArrayOf(type, new Object[] {null})` must be tested with the driver so it constructs the proper element type and preserves SQL NULL semantics.

Do not infer that `getArray() == null` means an empty array: `ResultSet.getArray(...)` returns **`null` when the column is SQL NULL**, whereas an empty Array returns a valid `Array` object per driver.

## 6. Reading Array from `ResultSet`

Suppose the DB has an ARRAY column:

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT tags FROM articles WHERE id = ?")) {
    ps.setLong(1, 42L);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            Array tags = rs.getArray("tags");
            if (tags != null) {
                try {
                    Object rawElements = tags.getArray();
                    // Safely convert based on base SQL type/driver.
                } finally {
                    tags.free();
                }
            }
        }
    }
}
~~~

This is an integration snippet with a specific table/driver. **The getter returns null for SQL NULL.** JDBC objects should be used while the `ResultSet` and transaction remain valid.

If instead of materializing everything, you need to iterate:

~~~java
Array tags = rs.getArray("tags");
if (tags != null) {
    try {
        try (ResultSet elements = tags.getResultSet()) {
            while (elements.next()) {
                long sqlIndex = elements.getLong(1);
                Object element = elements.getObject(2);
                // Process one element at a time.
            }
        }
    } finally {
        tags.free();
    }
}
~~~

This is a snippet in scope with `ResultSet rs` positioned on a valid row. Note that **`ResultSet` here is the elements result set**, not the original query's result set. `getArray(index, count)` or `getResultSet(index, count)` can provide partial access when the driver supports those semantics.

### 6.1. Arrays of SQL structured types

If the base SQL type is a UDT (e.g., `APP.ADDRESS_T`), the elements of `Array` may require custom mapping:

~~~java
Map<String, Class<?>> map = connection.getTypeMap();
map.put("APP.ADDRESS_T", AddressValue.class);
connection.setTypeMap(map);
Object raw = sqlArray.getArray(map);
~~~

This is a snippet with `AddressValue` being a valid class implementing `SQLData` and `APP.ADDRESS_T` being the database SQL type name. `getArray(map)` lets the driver convert UDT elements into Java classes per the mapping. Check whether the driver supports arrays of UDTs and custom type maps; many DBMSs and JDBC drivers do not implement this entire feature.

**Avoid modifying a connection type map shared across multiple threads.** If using a pooled connection, manage scope and reset configuration before returning the connection to the pool per pool contract.

## 7. `java.sql.Struct`: SQL value with ordered attributes

`Struct` describes a value of a SQL structured type (usually a UDT defined with `CREATE TYPE`). It lacks named attribute getters like `getCity()` or `getPostalCode()`; the standard interface has:

~~~java
String getSQLTypeName() throws SQLException;
Object[] getAttributes() throws SQLException;
Object[] getAttributes(Map<String, Class<?>> map)
        throws SQLException;
~~~

**Notes:**

- `getSQLTypeName()` is the SQL type name, usually schema-qualified.
- `getAttributes()` returns values **in the exact order of SQL type attributes**, not by guessing Java field ordering.
- `getAttributes(map)` applies a type map when attributes contain nested UDTs.
- Attribute values may be `null`, Java scalar types, `Struct`, `Array`, or vendor-specific mappings.
- `Struct` **has no `free()`** in the standard interface (unlike `Array`); however, nested values or the connection/transaction have their own lifecycles.

### 7.1. Named SQL type and attribute positions

If the database supports a type:

~~~sql
CREATE TYPE ADDRESS_T AS OBJECT (
    city VARCHAR2(100),
    postal_code NUMBER(10)
);
~~~

This is **illustrative Oracle Database DDL**, not portable SQL. When creating a struct with attributes:

~~~java
Struct address = connection.createStruct(
        "ADDRESS_T", new Object[] {"Ha Noi", 10000});
~~~

first is `city`, then `postal_code`. Swapping the order to `{10000, "Ha Noi"}` can make the DB/driver throw a type conversion error or produce wrong values; the application cannot rely on Java reflection to order attributes instead of the schema.

**Do not treat the type name as arbitrary.** In a real DB, watch schema qualification, `EXECUTE`/usage privileges on the type, and driver name/case normalization. `createStruct` can throw `SQLFeatureNotSupportedException` when unsupported.

### 7.2. Retrieving Struct via `ResultSet.getObject`

For a column holding a SQL structured UDT without custom mapping:

~~~java
Object value = rs.getObject("address");
if (value instanceof Struct address) {
    System.out.println(address.getSQLTypeName());
    Object[] attributes = address.getAttributes();
    // Convert per tested contract.
}
~~~

This is a snippet when `ResultSet rs` is on a row. **The driver may return a vendor-specific mapping instead of `Struct`** depending on the UDT and type map configuration. Check metadata and test on the real driver. Use `instanceof` and verify the type name before casting attributes.

SQL NULL may return `null`, which differs from a valid Struct whose attributes are null.

### 7.3. Binding Struct and `setObject`

~~~java
Struct address = connection.createStruct(
        "APP.ADDRESS_T", new Object[] {"Ha Noi", 10000});

try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO customers(id, address) VALUES (?, ?)")) {
    ps.setLong(1, 42L);
    ps.setObject(2, address);
    ps.executeUpdate();
}
~~~

This is an integration snippet: **the table and UDT are hypothetical** and must be adapted to the real vendor/schema. Per the JDBC contract, `PreparedStatement.setObject(...)` can accept an object implementing `Struct`; the driver must convert it to the corresponding SQL type if supported. A driver might require an overload with `targetSqlType` or a vendor-specific API in special cases.

Do not pass a Java `record Address(String city, int postal)` straight into `setObject` and assume the driver automatically turns it into a SQL UDT. For custom Java class mapping, you need `SQLData`, a driver extension, or a serializer with an explicit contract.

## 8. `SQLData`: mapping a UDT to a meaningful Java class

`java.sql.SQLData` is the standard interface for **custom mapping** of SQL UDTs. It defines:

~~~java
String getSQLTypeName() throws SQLException;
void readSQL(SQLInput stream, String typeName) throws SQLException;
void writeSQL(SQLOutput stream) throws SQLException;
~~~

A Java class can have fields `city` and `postalCode` matching the SQL attributes. When the driver maps a UDT to the Java class, it calls `readSQL` supplying a `SQLInput`. When the Java object is bound back to the DB, the driver uses `writeSQL` and `SQLOutput`.

### 8.1. Read/write order must match the schema

Suppose SQL type `APP.ADDRESS_T` defines in order:

1. `city VARCHAR(...)`.
2. `postal_code INTEGER`.

A simple implementation:

~~~java
public final class AddressValue implements SQLData {
    private String city;
    private int postalCode;

    public AddressValue() {}

    @Override
    public String getSQLTypeName() {
        return "APP.ADDRESS_T";
    }

    @Override
    public void readSQL(SQLInput in, String typeName)
            throws SQLException {
        city = in.readString();
        postalCode = in.readInt();
    }

    @Override
    public void writeSQL(SQLOutput out) throws SQLException {
        out.writeString(city);
        out.writeInt(postalCode);
    }
}
~~~

This is an **illustrative class snippet**, requiring imports `java.sql.SQLData`, `SQLInput`, `SQLOutput`, `SQLException`. There is no DB/UDT or convenience getters/constructor in this snippet; the full standalone example appears in section 10.

Easy-to-miss pitfalls:

- `readSQL` must call `readString` before `readInt` **if that is the SQL attribute order**.
- `writeSQL` must write in **the same SQL schema order**, not an arbitrary field order.
- If a numeric attribute can be SQL NULL, `readInt` returns `0` and you must call `in.wasNull()` immediately afterward to distinguish NULL from 0; use `Integer` if NULL must be preserved.
- With nested SQL UDTs, type maps/`readObject`/`readArray` can be complex; do not cast blindly without checking the mapping.
- The JDBC driver expects the mapped class to have an accessible no-arg constructor per the provider contract.
- When the UDT schema changes attribute order/types, the Java mapping must also be updated and retested.

### 8.2. Configuring the connection type map

~~~java
Map<String, Class<?>> types =
        new HashMap<>(connection.getTypeMap());
types.put("APP.ADDRESS_T", AddressValue.class);
connection.setTypeMap(types);
~~~

This is a snippet requiring imports `java.util.Map`, `java.util.HashMap`, and the `AddressValue` class. The SQL UDT name usually needs **exact qualification**. A Connection has a type map holding installed application mappings; `setTypeMap` may not be fully supported by every driver. If using a connection pool, do not let one request alter the mapping and leak into subsequent requests.

With a properly configured type map, `ResultSet.getObject(...)` may return `AddressValue` instead of a generic `Struct`. Some getter overloads accept the map directly:

~~~java
Object mapped = rs.getObject("address", types);
~~~

This is a snippet with `ResultSet rs`; drivers do not necessarily support all forms of UDTs, yet this is a standard API to know.

### 8.3. Why shouldn't `SQLInput/SQLOutput` be called manually in normal apps?

Per Javadoc, `SQLInput` and `SQLOutput` are data streams supplied/dispatched by the **JDBC driver** during custom mapping. Business code normally calls `getObject` and `setObject`, rather than instantiating those streams directly.

In the self-running example in section 10, we use `javax.sql.rowset.serial.SQLInputImpl` and `SQLOutputImpl` to **illustrate pure in-memory mapping**. That is a **test fixture**, not a driver; manually creating these objects **does not prove** the DB already has a matching SQL UDT.

## 9. DBMS-specific details: portability to understand clearly

### 9.1. PostgreSQL and pgJDBC

PostgreSQL has real array types, such as `text[]` and `integer[]`, and pgJDBC officially documents:

~~~java
Array tags = connection.createArrayOf(
        "text", new String[] {"java", "sql"});
~~~

`PreparedStatement.setArray` and `ResultSet.getArray` are common paths with PostgreSQL JDBC.

PostgreSQL also has **composite types**, but **do not assume the driver transfers them via `Connection.createStruct/getAttributes` like Oracle named object types**. Per pgJDBC's implementation, custom `Connection.setTypeMap` for general UDT `SQLData` mapping has unimplemented limitations. Check your specific driver/version; a composite value may be returned as a pgJDBC-specific object (`PGobject`) or text representation.

**Do not assume** that "PostgreSQL has `CREATE TYPE ... AS (...)`, so Java `createStruct` will automatically work." Those are two different contracts: DB capability and JDBC driver mapping.

A valid PostgreSQL schema for testing arrays:

~~~sql
CREATE TABLE article_tags (
    id BIGINT PRIMARY KEY,
    tags TEXT[] NOT NULL
);
~~~

For a PostgreSQL composite type:

~~~sql
CREATE TYPE address_t AS (
    city TEXT,
    postal_code INTEGER
);
~~~

This is illustrative PostgreSQL DDL; if using composite types in columns, driver mapping must be verified separately rather than copying Oracle's `createStruct` snippet.

### 9.2. Oracle Database: named objects and named collections

Oracle Database supports SQL object types and collections like VARRAY/nested tables. Example:

~~~sql
CREATE TYPE ADDRESS_T AS OBJECT (
    CITY VARCHAR2(100),
    POSTAL_CODE NUMBER(10)
);
/

CREATE TYPE TAG_LIST_T AS VARRAY(20) OF VARCHAR2(100);
/
~~~

This is SQL/SQL*Plus-style DDL illustrating Oracle, and cannot run verbatim on PostgreSQL/SQL Server.

For **named Oracle array types**, current Oracle JDBC docs note **`Connection.createArrayOf(...)` is unsuitable** because this SQL array type is named, not an anonymous array created by the standard JDBC factory. The proper route is the Oracle-specific factory:

~~~java
oracle.jdbc.OracleConnection oracle =
        connection.unwrap(oracle.jdbc.OracleConnection.class);
Array tags = oracle.createOracleArray(
        "TAG_LIST_T", new String[] {"java", "jdbc"});
~~~

This snippet **depends on the Oracle JDBC driver JAR and an already created Oracle SQL type**, and is not part of the pure Java SE demo. `createOracleArray` takes the **SQL collection type name**, whereas `createArrayOf` takes the **element type name**—that difference is crucial. Do not use deprecated `oracle.sql.ARRAY` / old constructors as the default choice in new code.

Oracle JDBC also supports standard `Struct`/custom `SQLData` mapping and its own extensions; prefer the `java.sql.Struct` interface when supported by the driver and use controlled Oracle extensions when the standard factory is insufficient.

### 9.3. SQL Server and DBs without standard SQL ARRAYs

Some DBMSs use:

- Relational child tables with foreign keys for one-to-many relationships.
- JSON/JSONB for semi-structured data when schema/engine fit.
- Table-valued parameters (TVP) via vendor-specific APIs.
- User-defined table/record types in stored procedures.

These technologies solve the "multi-value" problem, yet **not all of them map to `java.sql.Array` or `Struct`**. Do not use `setArray` for SQL Server TVPs if the driver requires `SQLServerDataTable`/`setStructured` or another vendor-specific API.

Portability in real projects usually comes from **adapter/repository interfaces** with per-DBMS implementations, not merely from avoiding vendor class imports across the codebase.

## 10. Complete Java 17+ example: Array, Struct, and SQLData (no database needed)

### 10.1. Scope and honesty of the demo

The JDK includes JDBC interfaces, yet **does not ship every database server/driver**. So you can run and test immediately on Java 17+, `JdbcStructuredDemo.java` below uses dynamic proxies as an **in-memory test double**:

1. Proxy `Connection` returns simulated `Array`/`Struct` on `createArrayOf`/`createStruct`.
2. `DemoArray` implements `Array`, supporting `getBaseTypeName`, `getArray`, slicing, `getResultSet`, and `free`.
3. `DemoStruct` implements `Struct` and returns attributes in order.
4. Proxy `PreparedStatement` records `setArray` and `setObject`; **executes no SQL**.
5. `AddressValue implements SQLData` reads and writes via rowset serial helpers `SQLInputImpl`/`SQLOutputImpl`.
6. All checks produce deterministic stdout and require no dependencies outside Java SE.

**This is a unit/demo test of API usage, NOT a JDBC driver capable of executing queries.** The proxies implement only the methods used in the lesson; other methods throw `SQLFeatureNotSupportedException`. `Array.getResultSet` is also just an in-memory simulated ResultSet.

### 10.2. Complete source: `JdbcStructuredDemo.java`

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.sql.Array;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLData;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLInput;
import java.sql.SQLOutput;
import java.sql.Struct;
import java.sql.Types;
import java.util.Arrays;
import java.util.Map;
import java.util.Vector;
import javax.sql.rowset.serial.SQLInputImpl;
import javax.sql.rowset.serial.SQLOutputImpl;

public class JdbcStructuredDemo {
    static final class DemoArray implements Array {
        private final String baseName;
        private final Object[] values;
        private boolean freed;

        DemoArray(String baseName, Object[] values) {
            this.baseName = baseName;
            this.values = values.clone();
        }

        private void ensureOpen() throws SQLException {
            if (freed) throw new SQLException("Array is freed");
        }

        @Override public String getBaseTypeName() throws SQLException {
            ensureOpen();
            return baseName;
        }

        @Override public int getBaseType() throws SQLException {
            ensureOpen();
            return Types.VARCHAR;
        }

        @Override public Object getArray() throws SQLException {
            ensureOpen();
            return values.clone();
        }

        @Override public Object getArray(Map<String, Class<?>> map)
                throws SQLException {
            return getArray();
        }

        @Override public Object getArray(long index, int count)
                throws SQLException {
            ensureOpen();
            if (index < 1 || count < 0 || index > values.length + 1L
                    || count > values.length - (index - 1L)) {
                throw new SQLException("Invalid SQL array slice");
            }
            int start = (int) index - 1;
            return Arrays.copyOfRange(values, start, start + count);
        }

        @Override public Object getArray(long index, int count,
                Map<String, Class<?>> map) throws SQLException {
            return getArray(index, count);
        }

        private ResultSet rows(long index, int count) throws SQLException {
            Object[] selected = (Object[]) getArray(index, count);
            long[] position = {-1L};
            boolean[] closed = {false};
            InvocationHandler handler = (proxy, method, args) -> {
                if ("close".equals(method.getName())) {
                    closed[0] = true;
                    return null;
                }
                if ("isClosed".equals(method.getName())) return closed[0];
                if (closed[0]) throw new SQLException("ResultSet closed");
                return switch (method.getName()) {
                    case "next" -> ++position[0] < selected.length;
                    case "getLong" -> index + position[0];
                    case "getObject" -> selected[(int) position[0]];
                    default -> throw new SQLFeatureNotSupportedException(
                            method.getName());
                };
            };
            return (ResultSet) Proxy.newProxyInstance(
                    ResultSet.class.getClassLoader(),
                    new Class<?>[] {ResultSet.class}, handler);
        }

        @Override public ResultSet getResultSet() throws SQLException {
            return rows(1, values.length);
        }

        @Override public ResultSet getResultSet(
                Map<String, Class<?>> map) throws SQLException {
            return getResultSet();
        }

        @Override public ResultSet getResultSet(long index, int count)
                throws SQLException {
            return rows(index, count);
        }

        @Override public ResultSet getResultSet(long index, int count,
                Map<String, Class<?>> map) throws SQLException {
            return rows(index, count);
        }

        @Override public void free() {
            freed = true;
        }
    }

    static final class DemoStruct implements Struct {
        private final String typeName;
        private final Object[] attributes;

        DemoStruct(String typeName, Object[] attributes) {
            this.typeName = typeName;
            this.attributes = attributes.clone();
        }

        @Override public String getSQLTypeName() {
            return typeName;
        }

        @Override public Object[] getAttributes() {
            return attributes.clone();
        }

        @Override public Object[] getAttributes(
                Map<String, Class<?>> map) {
            return getAttributes();
        }
    }

    static final class AddressValue implements SQLData {
        String city;
        int code;

        AddressValue() {}

        @Override public String getSQLTypeName() {
            return "DEMO.ADDRESS_T";
        }

        @Override public void readSQL(SQLInput stream, String typeName)
                throws SQLException {
            if (!getSQLTypeName().equals(typeName)) {
                throw new SQLException("Unexpected SQL type: " + typeName);
            }
            city = stream.readString();
            code = stream.readInt();
        }

        @Override public void writeSQL(SQLOutput stream)
                throws SQLException {
            stream.writeString(city);
            stream.writeInt(code);
        }
    }

    static Connection connection() {
        boolean[] closed = {false};
        InvocationHandler handler = (proxy, method, args) -> {
            if ("close".equals(method.getName())) {
                closed[0] = true;
                return null;
            }
            if ("isClosed".equals(method.getName())) return closed[0];
            if (closed[0]) throw new SQLException("Connection closed");
            return switch (method.getName()) {
                case "createArrayOf" -> new DemoArray(
                        (String) args[0], (Object[]) args[1]);
                case "createStruct" -> new DemoStruct(
                        (String) args[0], (Object[]) args[1]);
                default -> throw new SQLFeatureNotSupportedException(
                        method.getName());
            };
        };
        return (Connection) Proxy.newProxyInstance(
                Connection.class.getClassLoader(),
                new Class<?>[] {Connection.class}, handler);
    }

    static PreparedStatement statement(Object[] bound) {
        InvocationHandler handler = (proxy, method, args) -> {
            return switch (method.getName()) {
                case "setArray", "setObject" -> {
                    bound[(Integer) args[0] - 1] = args[1];
                    yield null;
                }
                case "close" -> null;
                default -> throw new SQLFeatureNotSupportedException(
                        method.getName());
            };
        };
        return (PreparedStatement) Proxy.newProxyInstance(
                PreparedStatement.class.getClassLoader(),
                new Class<?>[] {PreparedStatement.class}, handler);
    }

    public static void main(String[] args) throws Exception {
        try (Connection db = connection()) {
            Array tags = db.createArrayOf(
                    "VARCHAR", new String[] {"alpha", "beta", "gamma"});
            try {
                System.out.println("Array base type: " + tags.getBaseTypeName()
                        + "/" + tags.getBaseType());
                System.out.println("Array values: "
                        + Arrays.toString((Object[]) tags.getArray()));
                System.out.println("Array slice (SQL index 2): "
                        + Arrays.toString((Object[]) tags.getArray(2, 2)));

                StringBuilder items = new StringBuilder();
                try (ResultSet rows = tags.getResultSet()) {
                    while (rows.next()) {
                        if (items.length() > 0) items.append(", ");
                        items.append(rows.getLong(1)).append("=")
                                .append(rows.getObject(2));
                    }
                }
                System.out.println("Array ResultSet: " + items);

                Struct address = db.createStruct("DEMO.ADDRESS_T",
                        new Object[] {"Ha Noi", 10000});
                System.out.println("Struct type: "
                        + address.getSQLTypeName());
                Object[] attrs = address.getAttributes();
                System.out.println("Struct attributes: "
                        + Arrays.toString(attrs));

                Object[] bound = new Object[2];
                try (PreparedStatement ps = statement(bound)) {
                    ps.setArray(1, tags);
                    ps.setObject(2, address);
                }
                System.out.println("Bound JDBC types: "
                        + (bound[0] instanceof Array) + ","
                        + (bound[1] instanceof Struct));

                AddressValue value = new AddressValue();
                value.readSQL(new SQLInputImpl(
                        new Object[] {"Da Nang", 550000}, Map.of()),
                        "DEMO.ADDRESS_T");
                System.out.println("SQLData read: "
                        + value.city + "/" + value.code);
                Vector<Object> out = new Vector<>();
                value.writeSQL(new SQLOutputImpl(out, Map.of()));
                System.out.println("SQLData write: " + out);
                System.out.println("SQLData mapping: "
                        + Map.of("DEMO.ADDRESS_T", AddressValue.class)
                                .containsKey(value.getSQLTypeName()));
            } finally {
                tags.free();
            }
            try {
                Array invalid = db.createArrayOf(
                        "VARCHAR", new String[] {"x"});
                invalid.free();
                invalid.getArray();
                throw new AssertionError("Freed array should fail");
            } catch (SQLException expected) {
                System.out.println("Freed Array rejected: true");
            }
            System.out.println("Fake driver calls only: true");
        }
    }
}
~~~

**Details to understand before applying to a real driver:**

- `DemoArray.getBaseType()` hardcodes `Types.VARCHAR` because the fixture only supports string arrays. A real driver must return the exact base type matching the SQL schema.
- `DemoArray.getArray()` returns a clone of the array to simulate materialization. It does not read from a DB.
- `getArray(2,2)` retrieves the second and third elements, demonstrating 1-based SQL indexing.
- The proxy `ResultSet` returns index in column 1 and value in column 2; other methods are rejected to avoid faking unimplemented JDBC behavior.
- `DemoStruct` holds the SQL type name and ordered attributes without querying any schema.
- The proxy `PreparedStatement` only records `setArray`/`setObject`, **never calls execute**, and executes no transactions.
- `AddressValue` uses `SQLInputImpl`/`SQLOutputImpl` from the JDK's `java.sql.rowset` module. This is an in-memory mapping simulation tool; a real driver creates its own `SQLInput/SQLOutput`.
- `Array.free()` is called in `finally`. `Array` is not `AutoCloseable` when building with `--release 17`.
- `AddressValue.readSQL/writeSQL` uses the exact order **city before code**.

### 10.3. Compiling and running

Save the source as **`JdbcStructuredDemo.java`** and run:

~~~sh
javac --release 17 JdbcStructuredDemo.java
java JdbcStructuredDemo
~~~

This is a **standalone program** requiring only JDK 17+, with no JDBC driver JAR or database needed. `SQLInputImpl` and `SQLOutputImpl` belong to the JDK's `java.sql.rowset` module.

**Exact stdout** verified on JDK 24 with `javac --release 17`:

~~~text
Array base type: VARCHAR/12
Array values: [alpha, beta, gamma]
Array slice (SQL index 2): [beta, gamma]
Array ResultSet: 1=alpha, 2=beta, 3=gamma
Struct type: DEMO.ADDRESS_T
Struct attributes: [Ha Noi, 10000]
Bound JDBC types: true,true
SQLData read: Da Nang/550000
SQLData write: [Da Nang, 550000]
SQLData mapping: true
Freed Array rejected: true
Fake driver calls only: true
~~~

Specifically, `Array base type: VARCHAR/12` is returned by the **test double**, where `Types.VARCHAR == 12`; no SQL catalog metadata was read from a database. `Freed Array rejected: true` simulates a `SQLException` when accessing a freed Array.

### 10.4. From demo to real implementation

When using a real driver:

- **Remove** all `DemoArray`, `DemoStruct`, `connection()`, and `statement()` classes/proxies.
- Obtain `Connection` from a `DataSource`/pool or `DriverManager`.
- Call factory methods on the real connection according to vendor support.
- Use a real `PreparedStatement` to execute SQL and a real `ResultSet` to read.
- Test transactions/rollbacks, nullable attributes and array elements, resource lifetimes, SQL type names, and exception semantics.

Do not ship the demo's dynamic proxies to production; they provide no data integrity, schema validation, or network I/O.

## 11. PostgreSQL integration example: real Array via pgJDBC

### 11.1. Environment setup

To run against PostgreSQL:

- An accessible PostgreSQL server.
- A database and account with privilege to execute `SELECT`.
- A Java 17+-compatible PostgreSQL JDBC driver JAR on the classpath.
- `JDBC_URL`, `JDBC_USER`, and `JDBC_PASSWORD` matching your environment.

Example JDBC URL:

~~~text
jdbc:postgresql://localhost:5432/appdb
~~~

This is a **URL format example**, not an available server provided in the lesson. Do not put credentials in source code.

### 11.2. Program `PgArrayLiveProbe.java`

~~~java
import java.sql.Array;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Arrays;
import java.util.Properties;

public class PgArrayLiveProbe {
    public static void main(String[] args) throws SQLException {
        String url = System.getenv("JDBC_URL");
        if (url == null || url.isBlank()) {
            System.out.println(
                    "Set JDBC_URL and install a PostgreSQL JDBC driver.");
            return;
        }
        Properties props = new Properties();
        String user = System.getenv("JDBC_USER");
        String password = System.getenv("JDBC_PASSWORD");
        if (user != null) props.setProperty("user", user);
        if (password != null) props.setProperty("password", password);

        try (Connection connection =
                     DriverManager.getConnection(url, props)) {
            Array tags = connection.createArrayOf(
                    "text", new String[] {"java", "jdbc", "sql"});
            try {
                try (PreparedStatement ps = connection.prepareStatement(
                        "SELECT ?::text[] AS tags")) {
                    ps.setArray(1, tags);
                    try (ResultSet rs = ps.executeQuery()) {
                        if (rs.next()) {
                            Array result = rs.getArray("tags");
                            if (result != null) {
                                try {
                                    System.out.println(Arrays.toString(
                                            (Object[]) result.getArray()));
                                } finally {
                                    result.free();
                                }
                            }
                        }
                    }
                }
            } finally {
                tags.free();
            }
        }
    }
}
~~~

**Code consistency checks:**

- `createArrayOf("text", ...)` uses the PostgreSQL base SQL element type, not `"text[]"`.
- SQL `?::text[]` is PostgreSQL cast syntax, not portable to Oracle or SQL Server.
- `PreparedStatement.setArray(1, tags)` passes a parameter rather than concatenating literals containing user input.
- `rs.getArray("tags")` returns an `Array` or null; the returned value is freed after materializing.
- `tags.free()` runs after the PreparedStatement completes.
- `Array.getArray()` may return different types depending on the driver/SQL type. In the pgJDBC example with `text[]`, verify the `Object[]` cast on your exact driver version.
- `try-with-resources` closes statement/resultset/connection, while `Array` uses `free` for Java 17.

### 11.3. Compile and run commands

`javac` needs only the Java SE API:

~~~sh
javac --release 17 PgArrayLiveProbe.java
~~~

Compiled successfully on JDK 24. When **`JDBC_URL` is not set**, running:

~~~sh
java PgArrayLiveProbe
~~~

Prints the **exact stdout**:

~~~text
Set JDBC_URL and install a PostgreSQL JDBC driver.
~~~

This defensive branch was executed successfully; **no real SQL/database was executed** because no server/driver/credentials were supplied.

When supplied with a PostgreSQL JDBC driver JAR, example run on Linux/macOS (replace the driver path with the real file):

~~~sh
java -cp ".:/path/to/postgresql.jar" PgArrayLiveProbe
~~~

On Windows use `;` as the classpath separator:

~~~text
java -cp ".;C:\drivers\postgresql.jar" PgArrayLiveProbe
~~~

If the DB/driver satisfies the example, the expected output line is:

~~~text
[java, jdbc, sql]
~~~

This is a **conditional expected result**, not a claim of verification against a real PostgreSQL instance. If no driver is present, `DriverManager.getConnection` may throw `SQLException` with a no-suitable-driver error.

## 12. Schema design techniques: when to use ARRAY or STRUCT?

### 12.1. When is ARRAY appropriate?

An ARRAY column can be useful when:

- A small list has a moderate number of elements and **is typically read/written alongside the row**.
- Data has a uniform type and the DB provides suitable array operators/indexing.
- Certain function/procedure parameters need to pass multiple values as an array.
- Telemetry, tag, or computational data has strong native SQL array support.

However, a multi-row child table may still be better if:

- You need indexes/searches/foreign keys on **individual elements**.
- You need to enforce uniqueness/constraints on individual elements.
- The number of elements may grow large, requiring pagination and per-item updates.
- The application must be portable across multiple DBMSs without uniform ARRAY support.

### 12.2. When is STRUCT appropriate?

Structured types are useful when:

- The database is designed with **named UDT/object types** reused across tables and procedures.
- A stored procedure accepts/returns a multi-attribute value per a SQL type contract.
- The schema has nested objects/collections requiring tight UDT mapping.
- Both DB and driver have verified mapping support.

However, do not create a SQL UDT just to replace ordinary table columns when schema and tooling do not need it. For many CRUD applications, regular rows with `city`/`postal_code` columns or JSON/JSONB are simpler and easier to migrate across DBMSs.

**Base the decision on query needs, constraints, schema migrations, and vendor support**, not merely on Java having a `Struct` interface.

## 13. Type maps, nested structures, and attribute ordering

### 13.1. Type map by SQL name

Java provides `Map<String, Class<?>>` on `Connection` to map UDTs; keys are usually qualified SQL type names, e.g., `APP.ADDRESS_T` or `SCHEMA.PERSON_T` depending on the DB. Check catalog/schema/case-folding per driver because SQL identifiers have varying casing and quoting rules.

A type map does not **create** a UDT in the database. It only tells the JDBC driver, when reading a valid SQL UDT, which Java class to use to represent the value if mapping is supported.

### 13.2. Nested Array/Struct

If `PERSON_T` has an `ADDRESS_T` field and a `tags ARRAY`, then `Struct.getAttributes()` may return attribute values that are a `Struct` and an `Array`. You must:

- Check null on every attribute.
- Provide custom type maps for nested UDTs where appropriate.
- Use `Array.free()` within the proper lifetime.
- Read attributes in SQL declaration order.
- Avoid materializing a huge nested graph into memory if streaming is available.
- Bound depth/size to prevent unexpected resource consumption.

Do not assume `getAttributes()` turns nested data into a `Map<String,Object>` with field names. Standard JDBC `Struct` returns an **ordered array**, not a JSON object.

### 13.3. SQL NULL on numeric attributes

If a SQL STRUCT has a nullable `postal_code INTEGER`, using a primitive `int` in `SQLData` easily loses the distinction between NULL and 0. Example:

~~~java
int value = input.readInt();
Integer postalCode = input.wasNull() ? null : value;
~~~

This is a snippet inside `SQLData.readSQL`, right after reading **the exact** numeric attribute. `wasNull()` refers to the **most recently read value**, so it must be called immediately after the getter in question. When writing, if an attribute can be null, use `writeObject`/the method matching the driver and SQL schema; avoid turning null into 0 automatically.

## 14. Metadata: do not guess driver support

An application can inspect:

~~~java
ResultSetMetaData meta = rs.getMetaData();
int jdbcType = meta.getColumnType(1);
String sqlTypeName = meta.getColumnTypeName(1);
~~~

This is a snippet in scope with `ResultSet rs`. For an array column, metadata may report `Types.ARRAY` or a vendor-specific mapping. For a structured UDT, it may report `Types.STRUCT` or the vendor's SQL type name.

`DatabaseMetaData.getUDTs(...)` assists in discovering UDTs on some DBMSs; `getTypeInfo()` lists data types reported as supported by the DB/driver. Yet **metadata is only as good as the driver's implementation**, and an entry existing does not mean `createArrayOf/createStruct` works for every type.

When verifying support:

1. Record the DBMS and JDBC driver versions.
2. Create the exact DDL/schema and SQL types used by production.
3. Exercise `createArrayOf` / `createStruct` in an integration test.
4. Bind via `setArray`/`setObject` and execute SQL.
5. Read back with `getArray`/`getObject`/`getAttributes`.
6. Verify null elements, nested types, indices, SQL type names, lengths, and conversions.
7. Check exception semantics when a type is unsupported.
8. Verify resource free/close inside real transactions.

Do not call **`getMetaData().supports...`** when no JDBC method is specifically designed for that capability and infer blanket support across all structured types.

## 15. Error handling and resource ownership

Common errors:

| Situation | Impact | Resolution |
| --- | --- | --- |
| `createArrayOf` with wrong SQL element name | `SQLException` | Look up the driver/DB SQL type name |
| Driver lacks factory support | `SQLFeatureNotSupportedException` or `SQLException` per driver | Use vendor-specific adapter or change schema |
| Confusing `typeName` with Java class name | Array/struct creation fails | Use the SQL element/UDT name |
| Calling `getArray()` after `free()` | `SQLException` | Maintain ownership, free after use |
| Casting `Array.getArray()` to `Object[]` when driver returns primitive array | `ClassCastException` | Check representation / type-specific converter |
| Using SQL index 0 in `getArray(index,count)` | Index error | SQL ARRAY indices start at **1** |
| Forgetting `Array.free()` | Holds driver/DB locator/resources | Use `finally` in Java 17 |
| Trying `try (Array x = ...)` with `--release 17` | Won't compile: Array is not AutoCloseable in API 17 | `try/finally` + `free()` |
| Creating `Struct` with attributes in wrong order | Conversion error or wrong data | Match SQL UDT declaration |
| `getObject` returns vendor-specific object | Invalid cast to `Struct` | Check `instanceof`, metadata, and mapping |
| `SQLData.readSQL` reads attributes out of order | Corrupted object data | Sync SQL type and Java mapping |
| SQL NULL converted to primitive 0 | Loses NULL information | `SQLInput.wasNull()` and wrapper type |
| Sharing type map carelessly on pooled connection | Config leaks across requests | Configure per-connection and reset per pool |
| Holding SQL Array locator past transaction | Becomes invalid / DB exception | Consume in transaction and free |
| Concatenating SQL array literal from user input | SQL injection, wrong quoting | `PreparedStatement.setArray` or vendor API |
| Assuming PostgreSQL composite auto-maps to Struct | Unsupported mapping | Check actual pgJDBC UDT support |
| Copying Oracle `createOracleArray` into PostgreSQL | Vendor API does not exist | Adapter per database |

## 16. Security and data consistency

### 16.1. Parameter binding instead of SQL string concatenation

Do not manually concatenate user data into SQL literals:

~~~java
String sql = "SELECT id FROM articles WHERE tags = '{" +
        userTag + "}'";
~~~

This is an **illustrative anti-pattern**, non-portable SQL, and risks SQL injection if data is not properly bound.

With a driver supporting ARRAY:

~~~java
Array one = connection.createArrayOf(
        "text", new String[] {userTag});
try {
    try (PreparedStatement ps =
            connection.prepareStatement("SELECT ?::text[]")) {
        ps.setArray(1, one);
        // Execute and read result per PostgreSQL SQL syntax.
    }
} finally {
    one.free();
}
~~~

This is a snippet with `connection`/`userTag` and PostgreSQL. For structured UDTs, similarly use `PreparedStatement.setObject`/`Struct` per driver rather than concatenating fields into SQL.

### 16.2. Do not confuse a multi-value Array with authorization scope

If a request supplies an array of tenant IDs, binding it as a SQL array **does not perform authorization checks automatically**. The application must still validate each ID and enforce row-level permissions/tenant isolation in SQL/service code.

With a Struct containing sensitive fields (address, birth date, personal info), do not dump all of `getAttributes()` into logs. Log type names, lengths/sizes, or redacted diagnostics per policy instead.

### 16.3. Size limits

An array or nested struct may contain very many elements/attributes. Before materializing:

- Limit element count, per-element size, and nesting depth per business policy.
- Monitor memory usage and response size.
- Use partial access/`ResultSet` when supported efficiently by the driver.
- Leverage relational queries to filter data on the database side rather than pulling whole arrays into Java.
- Set timeouts/budgets on JDBC operations so one large UDT cannot tie up a thread/pool slot indefinitely.

## 17. Self-check questions

**Question 1.** How does `java.sql.Array` differ from `String[]`?

**Answer:** `Array` is the JDBC representation of a SQL ARRAY value, which may hold a locator/transaction resource. `String[]` is an ordinary Java array; `Array.getArray()` converts to a Java array per driver mapping.

**Question 2.** What type name does `Connection.createArrayOf("text", values)` take?

**Answer:** It takes the **SQL element type name** (`text` in PostgreSQL), not the SQL ARRAY name `text[]` or a Java class name.

**Question 3.** In `Array.getArray(2,2)`, is index `2` Java-based or SQL-based?

**Answer:** SQL ARRAY-based, **starting at 1**, so it means the second and third elements (if they exist).

**Question 4.** Which columns does the ResultSet returned by `Array.getResultSet()` have?

**Answer:** Column 1 is the SQL index of the element; column 2 is the element value. `ResultSet.next()` iterates through each element.

**Question 5.** Under `javac --release 17`, can `java.sql.Array` be placed directly in `try-with-resources`?

**Answer:** No. In Java 17, `Array` does not yet extend `AutoCloseable`. Use `try/finally` and `free()`. Java SE 26 adds `Array.close()` due to current API updates, but this demo prioritizes Java 17+ compatibility.

**Question 6.** What does `Struct.getAttributes()` return?

**Answer:** It returns an `Object[]` containing attribute values **in the definition order of the SQL structured type**, not a map keyed by Java field names.

**Question 7.** Does `Struct` have `free()` like `Array`?

**Answer:** There is no `free()` in the standard `Struct` interface. You must still manage connection/transaction resources and lifecycles along with any nested Array/LOB values.

**Question 8.** What happens if `SQLData.readSQL` reads `city` then `postal_code` while the SQL type declares them in reverse order?

**Answer:** Mismatched mapping; the driver may fail conversion or assign corrupted values. The `readSQL/writeSQL` order must match the SQL UDT's attribute order.

**Question 9.** Why is `SQLInput.wasNull()` important after `readInt()`?

**Answer:** Because `readInt` returns primitive `0` for SQL NULL; call `wasNull()` immediately after reading to distinguish NULL from a real 0 value.

**Question 10.** Why shouldn't Oracle Database use `Connection.createArrayOf(...)` like the PostgreSQL example?

**Answer:** Oracle uses **named collection types**, whereas standard JDBC `createArrayOf` is designed for anonymous arrays given an element type name. Oracle docs recommend `OracleConnection.createOracleArray(namedTypeName, elements)`.

**Question 11.** If PostgreSQL has `CREATE TYPE address_t AS (...)`, is `createStruct("address_t", ...)` guaranteed to be supported by pgJDBC?

**Answer:** No. SQL composite capability and standard JDBC Struct mapping are two separate layers. Check exactly which APIs pgJDBC supports for composite UDTs and write integration tests.

**Question 12.** Does `PreparedStatement.setArray` replace relational child tables in every case?

**Answer:** No. Arrays help for certain multi-valued attributes, while one-to-many relationships needing per-item indexes/constraints/updates usually fit join tables better. It depends on the SQL dialect and query requirements.

**Question 13.** Which database did `JdbcStructuredDemo` prove?

**Answer:** No real database. It uses dynamic proxies and `SQLInputImpl/SQLOutputImpl` helpers to test API semantics in memory. DB/driver behavior requires separate integration tests.

**Question 14.** How do you verify a driver actually binds a UDT in practice?

**Answer:** Create the SQL type/schema, use a real connection, call the factory, bind with `PreparedStatement`, execute, read back, verify type metadata/attributes/NULL, and clean up. Do not infer support just because Java interfaces compile.

**Key takeaway:** `java.sql.Array` represents a **SQL ARRAY value**, and `java.sql.Struct` represents a **SQL structured UDT value**. Read Arrays via `getArray` or `getResultSet`, remembering **1-based SQL indexing** and `free()`. Read Structs via `getSQLTypeName` and `getAttributes` in **SQL attribute order**. `SQLData/SQLInput/SQLOutput` support custom UDT mapping when implemented by the driver. Neither arrays nor structs are **universally portable across DBMSs**: design schemas, JDBC adapters, and integration tests for the real driver/version, and keep a clear boundary between pure-Java test doubles and real database queries.

### Official, current references

- [Oracle Java SE 26 — java.sql.Array](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Array.html): `getArray`, `getResultSet`, `free`, and `close`.
- [Oracle Java SE 17 — java.sql.Array](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Array.html): `--release 17` compatible API and `free()`.
- [Oracle Java SE 26 — java.sql.Struct](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Struct.html): type name and ordered attributes.
- [Oracle Java SE 26 — Connection](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `createArrayOf`, `createStruct`, type map.
- [Oracle Java SE 26 — PreparedStatement](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): `setArray`/`setObject`.
- [Oracle Java SE 26 — ResultSet](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): `getArray`, `getObject`.
- [Oracle Java SE 26 — SQLData](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLData.html): custom UDT mapping; `readSQL/writeSQL`.
- [Oracle Java SE 26 — SQLInput/SQLOutput](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLInput.html): ordered attributes; see also [SQLOutput](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLOutput.html).
- [pgJDBC — PostgreSQL Arrays](https://jdbc.postgresql.org/documentation/server-prepare/): `createArrayOf` and `setArray` in PostgreSQL JDBC.
- [Oracle Database 26 — Working with Oracle Collections](https://docs.oracle.com/en/database/oracle/oracle-database/26/jjdbc/Oracle-collections.html): named collections and Oracle JDBC mapping.
- [Oracle Database JDBC — ARRAY API](https://docs.oracle.com/en/database/oracle/oracle-database/26/jajdb/oracle/sql/ARRAY.html): `createOracleArray` for named Oracle array types.
